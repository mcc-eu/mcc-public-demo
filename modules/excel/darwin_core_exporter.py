# Copyright (c) 2026 Metadata Command Center (MCC). All rights reserved.
# Proprietary and confidential. Use, copying or distribution without written permission is prohibited. See NOTICE.
# Module: modules/excel/darwin_core_exporter.py
# Version: 1.0.0
# Date: 2026-11-24
# Purpose: Public demo. Darwin Core Archive export for occurrence (herbarium) tables:
#          occurrence.csv + meta.xml + eml.xml in a deterministic ZIP, plus a
#          per-cell provenance report (direct / script / derived / config / missing).
#          Pure standard library + Pydantic, no network. All rules (columns, constants,
#          country codes, Lithuanian month stems, license) live in config/darwin_core_export.json.

from __future__ import annotations

import csv
import io
import json
import logging
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from datetime import date
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

MODULE_VERSION = "1.0.0"
CONFIG_NAME = "darwin_core_export"
EML_NS = "eml://ecoinformatics.org/eml-2.1.1"
DWC_TEXT_NS = "http://rs.tdwg.org/dwc/text/"

# Provenance labels (the three-participant story: script step vs untouched source)
PROV_DIRECT = "direct"
PROV_SCRIPT = "script"
PROV_DERIVED = "derived"
PROV_CONFIG = "config"
PROV_MISSING = "missing"


# -----------------------------------------------------------------------------
# Data models (Pydantic v2)
# -----------------------------------------------------------------------------

class DwcRecord(BaseModel):
    """One accepted occurrence: DwC term -> value, provenance per term and review flags."""

    occurrence_id: str
    values: Dict[str, str] = Field(default_factory=dict)
    provenance: Dict[str, str] = Field(default_factory=dict)
    flags: List[str] = Field(default_factory=list)


class DwcRejected(BaseModel):
    """One row that did not enter the archive and the reason."""

    row_index: int
    occurrence_id: str = ""
    reason: str


class DwcResult(BaseModel):
    """Build result: accepted records and rejected rows."""

    records: List[DwcRecord] = Field(default_factory=list)
    rejected: List[DwcRejected] = Field(default_factory=list)


# -----------------------------------------------------------------------------
# Config
# -----------------------------------------------------------------------------

def load_dwc_config() -> Dict[str, Any]:
    """Return the Darwin Core export config (empty dict when it cannot be loaded)."""
    try:
        from modules.core.prompt_loader import load_json_config

        cfg = load_json_config(CONFIG_NAME) or {}
        return cfg if isinstance(cfg, dict) else {}
    except Exception:
        logger.exception("Darwin Core config load failed")
        return {}


# -----------------------------------------------------------------------------
# Value helpers
# -----------------------------------------------------------------------------

def _clean(value: Any) -> str:
    """Scalar -> trimmed string (None and NaN-like become empty)."""
    if value is None:
        return ""
    text = str(value).strip()
    return "" if text.lower() == "nan" else text


def _fold(text: str) -> str:
    """Lowercase ASCII fold: Lithuanian diacritics removed for stem matching."""
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _is_placeholder(text: str, cfg: Dict[str, Any]) -> bool:
    """True for empty or configured placeholder values."""
    folded = _fold(text).strip()
    return folded in {_fold(str(item)).strip() for item in (cfg.get("placeholders") or [""])}


def _valid_iso(year: int, month: Optional[int], day: Optional[int]) -> bool:
    """Calendar validity of year / year-month / year-month-day."""
    try:
        date(year, month or 1, day or 1)
        return True
    except ValueError:
        return False


def normalize_event_date(value: Any, cfg: Dict[str, Any]) -> Tuple[str, bool]:
    """
    Return (iso8601, changed). ISO input is kept as is; Lithuanian text such as
    '2023 m. birzelis' or '2023 m. birzelio 15 d.' becomes '2023-06' / '2023-06-15'.
    Unparseable input returns ('', True) so the caller can flag it.
    """
    text = _clean(value)
    if not text:
        return "", False
    match = re.fullmatch(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?", text)
    if match:
        year = int(match.group(1))
        month = int(match.group(2)) if match.group(2) else None
        day = int(match.group(3)) if match.group(3) else None
        return (text, False) if _valid_iso(year, month, day) else ("", True)
    folded = _fold(text)
    year_match = re.search(r"\b(\d{4})\b", folded)
    if not year_match:
        return "", True
    year = int(year_match.group(1))
    month_num: Optional[int] = None
    for stem, number in (cfg.get("month_stems") or {}).items():
        if re.search(r"\b" + re.escape(_fold(str(stem))), folded):
            month_num = int(number)
            break
    if month_num is None:
        return "", True
    rest = folded.replace(year_match.group(1), " ", 1)
    day_match = re.search(r"\b(\d{1,2})\b", rest)
    day_num = int(day_match.group(1)) if day_match else None
    if not _valid_iso(year, month_num, day_num):
        return "", True
    iso = f"{year:04d}-{month_num:02d}" + (f"-{day_num:02d}" if day_num else "")
    return iso, True


def _has_authorship(name: str, cfg: Dict[str, Any]) -> bool:
    """Heuristic: binomial plus at least one more token means an authorship is present."""
    minimum = int((cfg.get("taxon") or {}).get("min_tokens_with_authorship", 3))
    return len(name.split()) >= minimum


# -----------------------------------------------------------------------------
# Record building
# -----------------------------------------------------------------------------

def _build_one(row: Dict[str, Any], cfg: Dict[str, Any]) -> Tuple[Optional[DwcRecord], str]:
    """Map one source row to a DwcRecord or return (None, rejection reason)."""
    sources = cfg.get("source_columns") or {}
    constants = cfg.get("constants") or {}
    values: Dict[str, str] = {}
    provenance: Dict[str, str] = {}
    flags: List[str] = []

    for term in cfg.get("columns") or []:
        if term in constants:
            values[term] = str(constants[term])
            provenance[term] = PROV_CONFIG
            continue
        source = sources.get(term)
        if not source:
            continue
        raw = _clean(row.get(source))
        if _is_placeholder(raw, cfg):
            values[term] = ""
            provenance[term] = PROV_MISSING
            continue
        if term == "eventDate":
            iso, changed = normalize_event_date(raw, cfg)
            if not iso:
                values[term] = ""
                provenance[term] = PROV_MISSING
                flags.append("eventDate_unparseable")
            else:
                values[term] = iso
                provenance[term] = PROV_SCRIPT if changed else PROV_DIRECT
            continue
        values[term] = raw
        provenance[term] = PROV_DIRECT

    country = values.get("country", "")
    if "countryCode" in (cfg.get("columns") or []):
        code = (cfg.get("country_codes") or {}).get(_fold(country), "") if country else ""
        values["countryCode"] = code
        if code:
            provenance["countryCode"] = PROV_DERIVED
        else:
            provenance["countryCode"] = PROV_MISSING
            if country:
                flags.append("countryCode_unknown")

    for term in cfg.get("required") or []:
        if not values.get(term):
            return None, f"missing_required:{term}"

    name = values.get("scientificName", "")
    if (cfg.get("taxon") or {}).get("flag_missing_authorship") and name and not _has_authorship(name, cfg):
        flags.append("scientificName_no_authorship")
    if "locality" in values and not values["locality"]:
        flags.append("locality_missing")

    id_column = str(cfg.get("id_column") or "occurrenceID")
    return DwcRecord(occurrence_id=values.get(id_column, ""), values=values,
                     provenance=provenance, flags=flags), ""


def build_records(rows: Optional[Iterable[Dict[str, Any]]], cfg: Dict[str, Any]) -> DwcResult:
    """Map all rows; rows without required fields or with a repeated id go to `rejected`."""
    result = DwcResult()
    seen: set = set()
    for index, row in enumerate(rows or [], start=1):
        row = row if isinstance(row, dict) else {}
        try:
            record, reason = _build_one(row, cfg)
        except Exception:
            logger.exception("Darwin Core row %s failed", index)
            result.rejected.append(DwcRejected(row_index=index, reason="build_error"))
            continue
        if record is None:
            result.rejected.append(DwcRejected(
                row_index=index, occurrence_id=_clean((row or {}).get("occurrenceID")), reason=reason))
            continue
        if record.occurrence_id in seen:
            result.rejected.append(DwcRejected(
                row_index=index, occurrence_id=record.occurrence_id, reason="duplicate_id"))
            continue
        seen.add(record.occurrence_id)
        result.records.append(record)
    return result


# -----------------------------------------------------------------------------
# Renderers
# -----------------------------------------------------------------------------

def render_occurrence_csv(records: List[DwcRecord], cfg: Dict[str, Any]) -> bytes:
    """occurrence.csv (UTF-8, comma, LF line ends, header row, columns from config)."""
    columns = list(cfg.get("columns") or [])
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=",", quotechar='"', lineterminator="\n")
    writer.writerow(columns)
    for record in records:
        writer.writerow([record.values.get(term, "") for term in columns])
    return buffer.getvalue().encode("utf-8")


def render_meta_xml(cfg: Dict[str, Any]) -> bytes:
    """meta.xml describing occurrence.csv; the id column is index 0 and not repeated as a field."""
    columns = list(cfg.get("columns") or [])
    id_column = str(cfg.get("id_column") or "occurrenceID")
    files = cfg.get("files") or {}
    base = str(cfg.get("term_base") or "http://rs.tdwg.org/dwc/terms/")
    archive = ET.Element("archive", {"xmlns": DWC_TEXT_NS, "metadata": str(files.get("eml", "eml.xml"))})
    core = ET.SubElement(archive, "core", {
        "encoding": "UTF-8", "fieldsTerminatedBy": ",", "linesTerminatedBy": "\\n",
        "fieldsEnclosedBy": '"', "ignoreHeaderLines": "1",
        "rowType": str(cfg.get("row_type") or base + "Occurrence"),
    })
    ET.SubElement(ET.SubElement(core, "files"), "location").text = str(files.get("occurrence", "occurrence.csv"))
    ET.SubElement(core, "id", {"index": str(columns.index(id_column)) if id_column in columns else "0"})
    for index, term in enumerate(columns):
        if term == id_column:
            continue
        ET.SubElement(core, "field", {"index": str(index), "term": base + term})
    return ET.tostring(archive, encoding="utf-8", xml_declaration=True)


def render_eml_xml(cfg: Dict[str, Any]) -> bytes:
    """Minimal EML 2.1.1 dataset metadata taken from config (fixed pubDate, deterministic)."""
    meta = cfg.get("dataset") or {}
    ET.register_namespace("eml", EML_NS)
    root = ET.Element(f"{{{EML_NS}}}eml", {
        "packageId": str(meta.get("package_id", "mcc-demo")), "system": "mcc-demo"})
    dataset = ET.SubElement(root, "dataset")
    ET.SubElement(dataset, "title").text = str(meta.get("title", ""))
    creator = ET.SubElement(dataset, "creator")
    ET.SubElement(creator, "organizationName").text = str(meta.get("organization", ""))
    ET.SubElement(dataset, "pubDate").text = str(meta.get("pub_date", ""))
    ET.SubElement(dataset, "language").text = str(meta.get("language", "en"))
    ET.SubElement(ET.SubElement(dataset, "abstract"), "para").text = str(meta.get("abstract", ""))
    rights = ET.SubElement(dataset, "intellectualRights")
    para = ET.SubElement(rights, "para")
    para.text = str(meta.get("license_name", "")) + " "
    ET.SubElement(para, "ulink", {"url": str(meta.get("license_url", ""))}).text = str(meta.get("license_url", ""))
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def build_archive(records: List[DwcRecord], cfg: Dict[str, Any]) -> bytes:
    """Deterministic Darwin Core Archive ZIP (fixed timestamps, fixed member order)."""
    files = cfg.get("files") or {}
    members = [
        (str(files.get("occurrence", "occurrence.csv")), render_occurrence_csv(records, cfg)),
        (str(files.get("meta", "meta.xml")), render_meta_xml(cfg)),
        (str(files.get("eml", "eml.xml")), render_eml_xml(cfg)),
    ]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, payload in members:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            archive.writestr(info, payload)
    return buffer.getvalue()


def provenance_report(result: DwcResult) -> Dict[str, Any]:
    """JSON-ready report: per-record provenance and flags, rejected rows, counters."""
    counts: Dict[str, int] = {}
    for record in result.records:
        for label in record.provenance.values():
            counts[label] = counts.get(label, 0) + 1
    return {
        "module_version": MODULE_VERSION,
        "accepted": len(result.records),
        "rejected": [item.model_dump() for item in result.rejected],
        "provenance_counts": dict(sorted(counts.items())),
        "records": [
            {"occurrenceID": r.occurrence_id, "provenance": r.provenance, "flags": r.flags}
            for r in result.records
        ],
    }


def export_dwc_files(
    rows: Optional[Iterable[Dict[str, Any]]],
    out_dir: Path,
    cfg: Optional[Dict[str, Any]] = None,
) -> Dict[str, Path]:
    """Write occurrence.csv, dwc_archive.zip and dwc_provenance.json into out_dir; return paths."""
    cfg = cfg if cfg else load_dwc_config()
    files = cfg.get("files") or {}
    result = build_records(rows, cfg)
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    paths = {
        "occurrence": target / str(files.get("occurrence", "occurrence.csv")),
        "archive": target / str(files.get("archive", "dwc_archive.zip")),
        "provenance": target / str(files.get("provenance", "dwc_provenance.json")),
    }
    try:
        paths["occurrence"].write_bytes(render_occurrence_csv(result.records, cfg))
        paths["archive"].write_bytes(build_archive(result.records, cfg))
        paths["provenance"].write_text(
            json.dumps(provenance_report(result), ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    except Exception:
        logger.exception("Darwin Core export write failed: %s", target)
        raise
    logger.info("Darwin Core export: %s accepted, %s rejected", len(result.records), len(result.rejected))
    return paths
