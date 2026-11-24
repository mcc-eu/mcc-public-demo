# Copyright (c) 2026 Metadata Command Center (MCC). All rights reserved.
# Proprietary and confidential. Use, copying or distribution without written permission is prohibited. See NOTICE.
# Module: tests/test_darwin_core_exporter.py
# Version: 1.0.0
# Date: 2026-11-24
# Purpose: Tests for modules/excel/darwin_core_exporter.py: date normalization, country code,
#          rejection rules, meta.xml / CSV consistency, ZIP content, determinism, no network.

import csv
import io
import json
import logging
import socket
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from unittest import mock

from modules.excel import darwin_core_exporter as dwc

logging.disable(logging.CRITICAL)

# Sintetinis pavyzdys (identiska kopija yra data/demo_input/synthetic/herbarium_sample_parsed.csv)
SAMPLE_CSV = Path(__file__).resolve().parents[1] / "data" / "demo_presets" / "src" / "herbarium_catalog.csv"


def _cfg():
    """Real config from config/darwin_core_export.json."""
    cfg = dwc.load_dwc_config()
    assert cfg, "config/darwin_core_export.json missing"
    return cfg


def _row(**kw):
    """One valid source row with overrides."""
    base = {
        "occurrenceID": "OCC-1", "scientificName": "Pinus sylvestris L.", "eventDate": "2023-06-15",
        "country": "Lietuva", "locality": "Vilnius", "recordedBy": "A. B.", "habitat": "parkas",
    }
    base.update(kw)
    return base


class NormalizeDateTests(unittest.TestCase):
    """eventDate to ISO 8601."""

    def setUp(self):
        self.cfg = _cfg()

    def test_iso_full_kept(self):
        self.assertEqual(dwc.normalize_event_date("2023-06-15", self.cfg), ("2023-06-15", False))

    def test_iso_month_and_year_kept(self):
        self.assertEqual(dwc.normalize_event_date("2023-06", self.cfg), ("2023-06", False))
        self.assertEqual(dwc.normalize_event_date("2023", self.cfg), ("2023", False))

    def test_lithuanian_month_text(self):
        self.assertEqual(dwc.normalize_event_date("2023 m. bir\u017eelis", self.cfg), ("2023-06", True))

    def test_lithuanian_genitive_with_day(self):
        self.assertEqual(dwc.normalize_event_date("2023 m. bir\u017eelio 15 d.", self.cfg), ("2023-06-15", True))

    def test_empty_and_garbage(self):
        self.assertEqual(dwc.normalize_event_date("", self.cfg), ("", False))
        self.assertEqual(dwc.normalize_event_date("kazkada", self.cfg), ("", True))
        self.assertEqual(dwc.normalize_event_date("2023-13-40", self.cfg), ("", True))


class BuildRecordsTests(unittest.TestCase):
    """Mapping, flags and rejection rules."""

    def setUp(self):
        self.cfg = _cfg()

    def test_country_code_and_constants(self):
        rec = dwc.build_records([_row()], self.cfg).records[0]
        self.assertEqual(rec.values["countryCode"], "LT")
        self.assertEqual(rec.provenance["countryCode"], dwc.PROV_DERIVED)
        self.assertEqual(rec.values["basisOfRecord"], "PreservedSpecimen")
        self.assertEqual(rec.provenance["institutionCode"], dwc.PROV_CONFIG)

    def test_unknown_country_flagged(self):
        rec = dwc.build_records([_row(country="Atlantida")], self.cfg).records[0]
        self.assertEqual(rec.values["countryCode"], "")
        self.assertIn("countryCode_unknown", rec.flags)

    def test_missing_locality_flagged_and_marked(self):
        rec = dwc.build_records([_row(locality="")], self.cfg).records[0]
        self.assertIn("locality_missing", rec.flags)
        self.assertEqual(rec.provenance["locality"], dwc.PROV_MISSING)

    def test_no_authorship_flagged(self):
        rec = dwc.build_records([_row(scientificName="Pinus sylvestris")], self.cfg).records[0]
        self.assertIn("scientificName_no_authorship", rec.flags)
        ok = dwc.build_records([_row()], self.cfg).records[0]
        self.assertNotIn("scientificName_no_authorship", ok.flags)

    def test_script_provenance_on_normalized_date(self):
        rec = dwc.build_records([_row(eventDate="2023 m. bir\u017eelis")], self.cfg).records[0]
        self.assertEqual(rec.values["eventDate"], "2023-06")
        self.assertEqual(rec.provenance["eventDate"], dwc.PROV_SCRIPT)

    def test_rejects_missing_name_and_duplicate_id(self):
        rows = [_row(), _row(occurrenceID="OCC-2", scientificName=""), _row()]
        result = dwc.build_records(rows, self.cfg)
        self.assertEqual(len(result.records), 1)
        reasons = sorted(item.reason for item in result.rejected)
        self.assertEqual(reasons, ["duplicate_id", "missing_required:scientificName"])

    def test_non_dict_row_does_not_crash(self):
        result = dwc.build_records([None, "x"], self.cfg)
        self.assertEqual(len(result.records), 0)
        self.assertEqual(len(result.rejected), 2)


class RenderTests(unittest.TestCase):
    """meta.xml, CSV, EML and ZIP."""

    def setUp(self):
        self.cfg = _cfg()
        self.records = dwc.build_records([_row(), _row(occurrenceID="OCC-2", locality="")], self.cfg).records

    def test_meta_matches_csv_header(self):
        header = next(csv.reader(io.StringIO(dwc.render_occurrence_csv(self.records, self.cfg).decode("utf-8"))))
        root = ET.fromstring(dwc.render_meta_xml(self.cfg))
        ns = {"d": dwc.DWC_TEXT_NS}
        core = root.find("d:core", ns)
        self.assertEqual(header[int(core.find("d:id", ns).get("index"))], "occurrenceID")
        for field in core.findall("d:field", ns):
            term = field.get("term").rsplit("/", 1)[-1]
            self.assertEqual(header[int(field.get("index"))], term)

    def test_eml_is_well_formed_with_license(self):
        root = ET.fromstring(dwc.render_eml_xml(self.cfg))
        text = ET.tostring(root, encoding="unicode")
        self.assertIn("creativecommons.org/licenses/by/4.0", text)

    def test_archive_has_three_members(self):
        data = dwc.build_archive(self.records, self.cfg)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            self.assertEqual(archive.namelist(), ["occurrence.csv", "meta.xml", "eml.xml"])

    def test_archive_is_deterministic(self):
        self.assertEqual(dwc.build_archive(self.records, self.cfg), dwc.build_archive(self.records, self.cfg))


class SampleExportTests(unittest.TestCase):
    """The synthetic herbarium sample through the whole export."""

    def _rows(self):
        with open(SAMPLE_CSV, encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))

    def test_full_sample_accepts_and_rejects(self):
        # The sample intentionally has rows without scientificName: they go to the HUMAN queue.
        rows = self._rows()
        self.assertEqual(len(rows), 50)
        with tempfile.TemporaryDirectory() as tmp:
            paths = dwc.export_dwc_files(rows, Path(tmp))
            report = json.loads(paths["provenance"].read_text(encoding="utf-8"))
            self.assertEqual(report["accepted"] + len(report["rejected"]), 50)
            self.assertGreater(report["accepted"], 0)
            self.assertGreater(len(report["rejected"]), 0)
            self.assertEqual({r["reason"] for r in report["rejected"]}, {"missing_required:scientificName"})
            self.assertGreater(report["provenance_counts"].get("script", 0), 0)
            self.assertGreater(report["provenance_counts"].get("missing", 0), 0)
            for term_date in (r["provenance"].get("eventDate") for r in report["records"]):
                self.assertIn(term_date, ("direct", "script", "missing"))

    def test_two_runs_are_identical(self):
        rows = self._rows()
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            pa = dwc.export_dwc_files(rows, Path(a))
            pb = dwc.export_dwc_files(rows, Path(b))
            for key in ("occurrence", "archive", "provenance"):
                self.assertEqual(pa[key].read_bytes(), pb[key].read_bytes())

    def test_no_network_used(self):
        with mock.patch.object(socket, "socket", side_effect=AssertionError("network used")):
            with tempfile.TemporaryDirectory() as tmp:
                dwc.export_dwc_files(self._rows(), Path(tmp))


if __name__ == "__main__":
    unittest.main()
