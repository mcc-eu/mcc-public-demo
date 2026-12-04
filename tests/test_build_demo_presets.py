# Copyright (c) 2026 Metadata Command Center (MCC). All rights reserved.
# Proprietary and confidential. Use, copying or distribution without written permission is prohibited. See NOTICE.
# Module: tests/test_build_demo_presets.py
# Version: 1.0.0
# Date: 2026-11-24
# Purpose: Tests for tools/build_demo_presets.py: light logic, filters on AI and HUMAN values,
#          deterministic output, roadmap exports, privacy masking, hygiene scan, no network.

import hashlib
import json
import logging
import socket
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from modules.excel import darwin_core_exporter as dwc
from modules.metadata import text_rules
from tools import build_demo_presets as bdp

logging.disable(logging.CRITICAL)


def _read(path):
    """JSON file as dict."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _field(preset, record_id, field_id):
    """One field state from a built preset."""
    for rec in preset["records"]:
        if rec["record_id"] == record_id:
            for item in rec["fields"]:
                if item["field"] == field_id:
                    return item
    raise KeyError((record_id, field_id))


def _ctx(enum_name=""):
    """Rule context with the real blocks."""
    cfg = bdp.load_config()
    return bdp.Ctx(blocks=bdp._schema_blocks(), dwc_cfg=dwc.load_dwc_config(),
                   enum_maps=cfg.get("enum_maps") or {}, record_id="R-1", enum_name=enum_name), cfg


class BuiltOutputTests(unittest.TestCase):
    """One real build shared by the tests of this class."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls._tmp.name)
        cls.result = bdp.build_all(cls.out)
        cls.presets = {p: _read(cls.out / "presets" / ("preset_%s.json" % p))
                       for p in ("manuscript", "biodiversity", "audit")}

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_three_presets_and_hygiene(self):
        self.assertEqual(self.result["presets"], ["manuscript", "biodiversity", "audit"])
        self.assertEqual(self.result["hygiene_hits"], [])

    def test_every_preset_certified_after_human_and_pending_before(self):
        for preset in self.presets.values():
            self.assertEqual(preset["passport"]["status"], "certified")
            self.assertEqual(preset["passport"]["open_items"], 0)
            self.assertEqual(preset["passport_before_human"]["status"], "pending_review")
            self.assertIsNone(preset["passport_before_human"]["passport_id"])
            self.assertGreater(preset["passport_before_human"]["open_items"], 0)

    def test_passport_hash_matches_final_values(self):
        for preset in self.presets.values():
            matrix = [[r["record_id"], {f["field"]: f["final_value"] for f in r["fields"]}]
                      for r in preset["records"]]
            self.assertEqual(preset["passport"]["integrity"]["content_sha256"], bdp._sha256_text(matrix))
            self.assertTrue(preset["passport"]["passport_id"].startswith("MCC-DEMO-"))

    def test_review_queue_matches_before_counts(self):
        for preset in self.presets.values():
            before = preset["summary"]["before_human"]
            self.assertEqual(len(preset["review_queue"]), before["amber"] + before["red"])
            for item in preset["review_queue"]:
                self.assertIsNotNone(item["fixture_decision"])

    def test_manuscript_light_cases(self):
        ms = self.presets["manuscript"]
        date = _field(ms, "MS-DEMO-001", "date")
        self.assertEqual((date["final_value"], date["light_before"], date["decided_by"]), ("1743-03-05", "green", "script"))
        auto = _field(ms, "MS-DEMO-003", "creator")
        # An AI proposal is never accepted without a person, not even at full confidence.
        self.assertEqual((auto["light_before"], auto["decided_by"], auto["reason"]), ("amber", "human", "ai_confident"))
        low = _field(ms, "MS-DEMO-002", "date")
        self.assertEqual((low["light_before"], low["reason"], low["decided_by"]), ("red", "ai_low_confidence", "human"))
        amb = _field(ms, "MS-DEMO-005", "extent")
        self.assertEqual((amb["light_before"], amb["reason"]), ("amber", "script_ambiguous"))
        desc = _field(ms, "MS-DEMO-001", "description")
        self.assertNotIn("[", desc["final_value"])
        self.assertNotIn("30*", desc["final_value"])

    def test_ai_never_decides_a_final_value(self):
        """The demo promises that AI is never final: no field is settled by AI, in any dataset."""
        for name, preset in self.presets.items():
            self.assertEqual(preset["passport"]["contribution"]["ai"], 0, name)
            for rec in preset["records"]:
                for field in rec["fields"]:
                    self.assertNotEqual(field["decided_by"], "ai", (name, rec["record_id"], field["field"]))
            self.assertNotIn("ai_full_confidence", {f["reason"] for r in preset["records"] for f in r["fields"]})
        accepted = self.presets["manuscript"]["passport"]["contribution"]["ai_proposals_accepted"]
        self.assertGreaterEqual(accepted, 1)

    def test_manuscript_keeps_lithuanian_letters_and_rules_work_on_them(self):
        """Source text keeps its spelling; the box number rule must match the real word and leave no debris."""
        ms = self.presets["manuscript"]
        title = _field(ms, "MS-DEMO-001", "title")
        self.assertEqual(title["source"], title["final_value"])
        self.assertTrue(any(ch in title["source"] for ch in "ąčęėįšųūž"))
        desc = _field(ms, "MS-DEMO-001", "description")
        self.assertIn("Dėžė 3", desc["source"])
        self.assertNotIn("Dėžė", desc["final_value"])
        self.assertEqual(desc["final_value"], "Laiškas dėl javų pristatymo į klėtį.")
        extent = _field(ms, "MS-DEMO-001", "extent")
        self.assertEqual(extent["final_value"], "ilgis 21 cm; plotis 33 cm")
        for rec in ms["records"]:
            for field in rec["fields"]:
                if field["field"] == "title":
                    self.assertNotRegex(field["source"], r"\b(Laiskas|Ukio|ukvedz|Kaimo mokesciu)")

    def test_manuscript_edm_and_roadmap(self):
        ms = self.presets["manuscript"]
        formats = {(e["format"], e["status"]) for e in ms["exports"]}
        self.assertIn(("LIDO", "roadmap"), formats)
        self.assertIn(("MARC21", "roadmap"), formats)
        self.assertTrue(all(e["file"] is None for e in ms["exports"] if e["status"] == "roadmap"))
        self.assertTrue((self.out / "exports" / "manuscript" / "export_edm.json").exists())
        self.assertTrue((self.out / "exports" / "manuscript" / "export_edm.xml").exists())
        self.assertEqual(ms["passport"]["quality"]["engine"], "MCCDataQualityEngine")
        for name in ("export_edm.json", "export_edm.xml"):
            text = (self.out / "exports" / "manuscript" / name).read_text(encoding="utf-8")
            self.assertIn("MCC Demo Museum", text)
            # Realios EDM_EXPORT reiksmes (provider, URN prefiksai) turi buti perrasytos demo reiksmemis.
            # Palyginimas vyksta pagal konfiguracija, todel testas nelaiko jokiu tikru pavadinimu.
            from modules.core.prompt_loader import load_json_config

            edm_cfg = (load_json_config("museum_schema_mapping") or {}).get("EDM_EXPORT") or {}
            provider = str(edm_cfg.get("data_provider") or "")
            if provider and provider != "MCC Demo Museum":
                self.assertNotIn(provider, text)
            for key in ("edm_id_uri_template", "edm_aggregation_uri_template"):
                prefix = str(edm_cfg.get(key) or "").split("{")[0]
                if prefix and not prefix.startswith("urn:mcc-demo"):
                    self.assertNotIn(prefix, text)
            self.assertIn("TEXT", text)

    def test_biodiversity_fusion_and_dwc(self):
        bio = self.presets["biodiversity"]
        fused = _field(bio, "OCC-0005", "scientificName")
        self.assertEqual((fused["decided_by"], fused["reason"]), ("script", "script_ok"))
        self.assertTrue(fused["script"]["changed"])
        human = _field(bio, "OCC-0046", "scientificName")
        self.assertEqual((human["decided_by"], human["light_before"]), ("human", "red"))
        report = _read(self.out / "exports" / "biodiversity" / "dwc_provenance.json")
        self.assertEqual(report["accepted"], 50)
        self.assertEqual(report["rejected"], [])

    def test_audit_masks_personal_codes_everywhere(self):
        for path in (self.out / "exports" / "audit").iterdir():
            text = path.read_text(encoding="utf-8")
            for code in ("30001010001", "40205150002", "35507200003"):
                self.assertNotIn(code, text)
        summary = _field(self.presets["audit"], "AUD-001", "summary")
        self.assertIn("[PERSONAL_CODE]", summary["final_value"])
        self.assertEqual(_field(self.presets["audit"], "AUD-001", "amount")["final_value"], "12450.00")

    def test_no_pending_decision_left_unused(self):
        # build_all would have raised on unused reviewer fixtures
        self.assertTrue(self.presets)


class DeterminismTests(unittest.TestCase):
    """Same input, same bytes. No network."""

    @staticmethod
    def _digest(root):
        return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(Path(root).rglob("*")) if p.is_file()}

    def test_two_builds_are_identical(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            bdp.build_all(Path(a))
            bdp.build_all(Path(b))
            self.assertEqual(self._digest(a), self._digest(b))

    def test_build_uses_no_network(self):
        with mock.patch.object(socket, "socket", side_effect=AssertionError("network used")):
            with tempfile.TemporaryDirectory() as tmp:
                bdp.build_all(Path(tmp))


class ResolveFieldTests(unittest.TestCase):
    """Light logic and filters on AI and HUMAN values."""

    def test_ai_full_confidence_still_filtered(self):
        ctx, _cfg = _ctx()
        spec = {"id": "date", "label": "Date", "rule": "iso_date", "required": True}
        state = bdp.resolve_field(spec, "", bdp.AiOut(value="2026-13-01", confidence=1.0), None, ctx, 1.0, 0.7)
        self.assertEqual((state.light_before, state.reason), ("red", "ai_failed_filter"))

    def test_ai_conflict_with_valid_script_is_amber(self):
        ctx, _cfg = _ctx()
        spec = {"id": "date", "label": "Date", "rule": "iso_date", "required": True}
        state = bdp.resolve_field(spec, "2023-06-15", bdp.AiOut(value="2023-06-16", confidence=0.9), None, ctx, 1.0, 0.7)
        self.assertEqual((state.light_before, state.reason, state.proposed_by), ("amber", "ai_conflict", "script"))

    def test_optional_empty_is_neutral(self):
        ctx, _cfg = _ctx()
        spec = {"id": "locality", "label": "Locality", "rule": "trim", "required": False}
        state = bdp.resolve_field(spec, "", None, None, ctx, 1.0, 0.7)
        self.assertEqual(state.light, "neutral")

    def test_human_value_must_pass_filter(self):
        ctx, _cfg = _ctx()
        spec = {"id": "date", "label": "Date", "rule": "iso_date", "required": True}
        with self.assertRaises(ValueError):
            bdp.resolve_field(spec, "kazkada", None, {"value": "2023-99-99"}, ctx, 1.0, 0.7)

    def test_unused_human_fixture_raises(self):
        cfg = bdp.load_config()
        spec = next(p for p in cfg["presets"] if p["id"] == "audit")
        records, human, fusion = bdp.load_source(spec, bdp.ROOT / cfg["src_dir"])
        human = dict(human, **{"AUD-001|date": {"accept": True}})
        with self.assertRaises(ValueError):
            bdp.resolve_dataset(spec, records, human, fusion, cfg, bdp._schema_blocks())

    def test_normalize_amount(self):
        self.assertEqual(bdp._normalize_amount("12 450,00 EUR"), "12450.00")
        self.assertEqual(bdp._normalize_amount("3.280,50 \u20ac"), "3280.50")
        self.assertEqual(bdp._normalize_amount("840,00"), "840.00")
        self.assertEqual(bdp._normalize_amount("apie 3 t\u016bkst."), "")


class SiteAssemblyTests(unittest.TestCase):
    """The static upload folder: content, manifest, CSP-friendly code, no external references."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        root = Path(cls._tmp.name)
        cfg = bdp.load_config()
        cls.build = root / "build"
        bdp.build_all(cls.build)
        cls.info = bdp.assemble_site(cls.build, root / "site", cfg)
        cls.demo = root / "site" / "demo"

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_no_problems_and_expected_files(self):
        self.assertEqual(self.info["problems"], [])
        for rel in ("index.html", "assets/style.css", "assets/demo.js", ".htaccess",
                    "presets/index.json", "presets/preset_manuscript.json",
                    "exports/biodiversity/dwc_archive.zip", "MANIFEST.sha256"):
            self.assertTrue((self.demo / rel).exists(), rel)

    def test_manifest_matches_files(self):
        for line in (self.demo / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines():
            digest, rel = line.split("  ", 1)
            self.assertEqual(hashlib.sha256((self.demo / rel).read_bytes()).hexdigest(), digest, rel)

    def test_page_code_is_csp_and_privacy_friendly(self):
        js = (self.demo / "assets" / "demo.js").read_text(encoding="utf-8")
        for banned in ("innerHTML", "eval(", "new Function", "localStorage", "sessionStorage", "document.cookie",
                       "XMLHttpRequest", "WebSocket", "sendBeacon"):
            self.assertNotIn(banned, js)
        html = (self.demo / "index.html").read_text(encoding="utf-8")
        for banned in ("onclick=", "onload=", "style=", "<form", 'type="file"'):
            self.assertNotIn(banned, html)
        self.assertIn("noindex", html)
        # Same-origin requests only (the demo is open; no login)
        self.assertIn('credentials: "same-origin"', js)
        self.assertNotIn('credentials: "omit"', js)

    def test_one_short_flow_and_the_stage_buttons_carry_no_typed_numbers(self):
        """Redesign 2.0.0: intro, steps, one record, result (hidden until the HUMAN step). No numbered sections or lists."""
        html = (self.demo / "index.html").read_text(encoding="utf-8")
        order = [html.index(marker) for marker in
                 ('id="h-intro"', 'id="h-steps"', 'id="h-records"', 'id="h-result"')]
        self.assertEqual(order, sorted(order))
        self.assertNotIn("<ol", html)
        self.assertRegex(html, r'<section class="result" id="result"[^>]*hidden')
        self.assertIn('id="decide-bar"', html)
        # Approve-all / start-over bar sits below the record table, before the result with the download button
        self.assertLess(html.index('id="detail"'), html.index('id="decide-bar"'))
        self.assertLess(html.index('id="decide-bar"'), html.index('id="h-result"'))
        self.assertIn('id="stage-nav"', html)
        js = (self.demo / "assets" / "demo.js").read_text(encoding="utf-8")
        self.assertIn("stage: 1,", js)
        for lang in ("en", "lt"):
            block = js.split("// BEGIN " + lang)[1].split("// END")[0]
            for stage in (1, 2, 3, 4):
                label = __import__("re").search(r'"stage%d":\s*"([^"]*)"' % stage, block).group(1)
                self.assertNotRegex(label, r"^\d")

    def test_htaccess_has_strict_csp(self):
        text = (self.demo / ".htaccess").read_text(encoding="utf-8")
        self.assertIn("default-src 'none'", text)
        self.assertIn("Options -Indexes", text)
        self.assertNotIn("AuthUserFile /home", text)

    def test_index_lists_three_presets(self):
        index = _read(self.demo / "presets" / "index.json")
        self.assertEqual([p["id"] for p in index["presets"]], ["manuscript", "biodiversity", "audit"])


SITE_SRC = Path(__file__).resolve().parents[1] / "demo_site"


def _luminance(hex_color):
    """WCAG relative luminance of #rrggbb."""
    value = hex_color.lstrip("#")
    channels = [int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(a, b):
    """WCAG contrast ratio of two #rrggbb colours."""
    la, lb = _luminance(a), _luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


class BilingualAccessibleUiTests(unittest.TestCase):
    """LT / EN dictionary integrity and WCAG 2.1 AA oriented checks on the static page."""

    @classmethod
    def setUpClass(cls):
        import re
        cls.re = re
        cls.js = (SITE_SRC / "assets" / "demo.js").read_text(encoding="utf-8")
        cls.html = (SITE_SRC / "index.html").read_text(encoding="utf-8")
        cls.css = (SITE_SRC / "assets" / "style.css").read_text(encoding="utf-8")
        cls.dict = {lang: cls._block(lang) for lang in ("en", "lt")}

    @classmethod
    def _block(cls, lang):
        """Key -> text of one language block (one dictionary entry per line)."""
        start = cls.js.index("// BEGIN %s" % lang)
        end = cls.js.index("// END %s" % lang)
        entries = cls.re.findall(r'^\s+"([^"]+)":\s*"(.*)",?\s*$', cls.js[start:end], flags=cls.re.MULTILINE)
        return {key: text for key, text in entries}

    def test_dictionaries_have_identical_keys_and_placeholders(self):
        en, lt = self.dict["en"], self.dict["lt"]
        self.assertGreater(len(en), 100)
        self.assertEqual(sorted(en), sorted(lt))
        for key in en:
            self.assertEqual(sorted(self.re.findall(r"\{\d+\}", en[key])),
                             sorted(self.re.findall(r"\{\d+\}", lt[key])), key)

    def test_lt_is_really_translated(self):
        en, lt = self.dict["en"], self.dict["lt"]
        same = [k for k in en if en[k] == lt[k]]
        # product terms and file formats may be equal; prose must differ
        self.assertLess(len(same), len(en) * 0.2, same)
        self.assertTrue(any(ord(ch) > 127 for text in lt.values() for ch in text))

    def test_every_used_key_exists(self):
        used = set(self.re.findall(r'\bt\("([^"]+)"\s*[,)]', self.js))
        used |= set(self.re.findall(r'data-i18n(?:-label)?="([^"]+)"', self.html))
        used |= set(self.re.findall(r'\btx\("([^"]+)"', self.js)) - {"preset.", "field.", "participant.", "export.", "val.", "origin."}
        missing = sorted(k for k in used if k not in self.dict["en"] or k not in self.dict["lt"])
        self.assertEqual(missing, [])

    def test_dynamic_key_families_are_complete(self):
        en = self.dict["en"]
        for stage in (1, 2, 3, 4):
            self.assertIn("stage%d" % stage, en)
            self.assertIn("stage%d_text" % stage, en)
        cfg = bdp.load_config()
        for preset in cfg["presets"]:
            self.assertIn("preset.%s.title" % preset["id"], en)
            self.assertIn("preset.%s.desc" % preset["id"], en)
            for field in preset["fields"]:
                self.assertIn("field.%s" % field["id"], en)
        for participant in cfg["participants"]:
            self.assertIn("participant.%s.name" % participant["id"], en)
            self.assertIn("origin.%s" % participant["id"], en)
        for reason in ("script_ok", "script_ambiguous", "ai_conflict", "ai_confident", "ai_pending",
                       "ai_low_confidence", "ai_failed_filter", "no_value", "optional_empty"):
            self.assertIn("reason." + reason, en)
        for light in ("green", "green_human", "amber", "red", "neutral", "record_ok"):
            self.assertIn("light." + light, en)

    def test_lt_labels_use_lithuanian_words_for_the_person_and_source(self):
        """The Lithuanian page says ŽMOGUS, not HUMAN, and names the source column as unchanged."""
        lt = self.dict["lt"]
        self.assertTrue(lt["stage4"].startswith("ŽMOGUS"))
        self.assertEqual(lt["participant.human.name"], "ŽMOGUS")
        self.assertIn("nekeičiam", lt["col.source"])
        self.assertEqual(lt["val.lit"], "lietuvių (lit)")
        self.assertNotIn("HUMAN", lt["pp.contrib_value"])
        self.assertIn("planuojama", lt["lang_review"])

    def test_assets_carry_the_page_version_so_old_caches_are_not_reused(self):
        """Visitors saw an old script and style for days (host cache 7 days): every asset address has ?v=<page version>."""
        version = self.re.search(r"Version (\d+\.\d+\.\d+)", self.html).group(1)
        for name in ("theme.js", "style.css", "demo.js"):
            self.assertIn("assets/%s?v=%s" % (name, version), self.html)
        htaccess = (SITE_SRC / ".htaccess").read_text(encoding="utf-8")
        self.assertIn('Header always set Cache-Control "no-cache"', htaccess)

    def test_content_width_matches_the_main_site(self):
        """Demo uses the same page width and gutter as the public site (1360px / 40px), not the older 1100px rail."""
        self.assertIn("--page-width: 1360px", self.css)
        self.assertIn("--gutter: 40px", self.css)
        self.assertIn("max-width: var(--page-width)", self.css)
        self.assertIn("padding: 0 var(--gutter)", self.css)
        container = self.re.search(r"\.container\s*\{([^}]*)\}", self.css)
        self.assertIsNotNone(container)
        self.assertNotIn("1100px", container.group(1))

    def test_footer_settings_match_main_site_label_style(self):
        """Settings heading is the same small uppercase mono label as the main site; content stays left-aligned."""
        self.assertIn(".foot-settings .foot-h", self.css)
        self.assertIn("text-transform: uppercase", self.css)
        self.assertIn("letter-spacing: 0.06em", self.css)
        self.assertNotIn("justify-self: end", self.css)
        self.assertNotIn("text-align: right", self.css)

    def test_phone_layout_stacks_the_record_table_and_list(self):
        """At 480px the record list is one column and the detail table stacks so columns are not clipped."""
        self.assertIn("@media (max-width: 480px)", self.css)
        self.assertIn("#reclist { grid-template-columns: 1fr; }", self.css)
        self.assertIn("display: block", self.css)
        self.assertIn("data-label", (SITE_SRC / "assets" / "demo.js").read_text(encoding="utf-8"))

    def test_one_glossary_with_the_main_site(self):
        """Lithuanian prose says DI, SKRIPTAS, ŽMOGUS; the passport is the dataset passport; no leftover old names."""
        lt, en = self.dict["lt"], self.dict["en"]
        for key, text in lt.items():
            self.assertIsNone(self.re.search(r"\b(AI|SCRIPT|HUMAN)\b", text), (key, text))
            self.assertNotRegex(text, r"(?i)sertifikuot|turto pas|recenzent|peržiūrėtoj")
        self.assertEqual(lt["participant.ai.name"], "DI")
        self.assertEqual(lt["participant.script.name"], "SKRIPTAS")
        self.assertEqual(lt["result_done"], "Rinkinio pasas užantspauduotas.")
        self.assertEqual(en["result_done"], "The dataset passport is sealed.")
        for text in en.values():
            self.assertNotRegex(text, r"(?i)certified asset|reviewer")
        self.assertNotRegex(self.html, r"(?i)certified asset")

    def test_header_home_icon_and_footer_language(self):
        """Header keeps a home control as icon only; EN/LT live in the footer like the main site."""
        self.assertIn('id="brand-link"', self.html)
        self.assertIn('id="back-site"', self.html)
        self.assertIn("btn-home", self.html)
        self.assertIn("home-ico", self.html)
        self.assertIn('data-i18n-label="back_site"', self.html)
        self.assertNotRegex(self.html, r'id="back-site"[^>]*>[^<]*Back')
        self.assertNotRegex(self.html, r'id="back-site"[^>]*>[^<]*Atgal')
        self.assertEqual(self.dict["lt"]["back_site"], "Atgal į svetainę")
        self.assertLess(self.html.index("<footer"), self.html.index('data-lang="en"'))
        self.assertIn('"/lt/" : "/"', self.js)
        self.assertNotIn("http", self.html.split("<body>", 1)[1])

    def test_footer_has_site_info_and_language_matched_guide_pdf(self):
        """Footer: User Guide PDF, public info@ mailbox, EN/LT settings like the main site."""
        self.assertIn('id="guide-pdf"', self.html)
        self.assertIn('href="/MCC_Evaluator_Guide_EN.pdf"', self.html)
        self.assertIn("MCC_Evaluator_Guide_LT.pdf", self.js)
        self.assertIn('id="pilot-link"', self.html)
        self.assertIn('href="/pilot/"', self.html)
        self.assertIn('"/lt/bandomasis-projektas/"', self.js)
        self.assertEqual(self.dict["lt"]["foot_pilot"], "Bandomasis projektas ir pasiūlymas")
        self.assertEqual(self.dict["en"]["foot_pilot"], "Trial project and offer")
        self.assertIn("foot-inner", self.html)
        self.assertIn("foot-settings", self.html)
        self.assertIn("lang-switch", self.html)
        self.assertIn('mailto:info@metadatacenter.eu', self.html)
        self.assertLess(self.html.index("<footer"), self.html.index('data-lang="en"'))
        for lang in ("en", "lt"):
            for key in ("foot_version", "foot_rights", "foot_partner", "foot_guides_h",
                        "foot_guides_p", "foot_guide", "foot_contact_h", "foot_settings"):
                self.assertTrue(self.dict[lang][key].strip(), (lang, key))
            self.assertNotIn("foot_mail_prefix", self.dict[lang])
        self.assertEqual(self.dict["lt"]["foot_guides_h"], "Naudotojo gidas")
        self.assertEqual(self.dict["lt"]["foot_guide"], "Atsisiųsti (PDF)")
        self.assertNotRegex(self.dict["lt"]["foot_guide"], r"(?i)\bfail")
        self.assertIn('class="foot-h" data-i18n="foot_contact_h"', self.html)
        self.assertIn('mailto:info@metadatacenter.eu', self.html)
        self.assertNotIn("el.p.", self.html)
        self.assertIn("minmax(0, 1.5fr) repeat(3, minmax(0, 1fr))", self.css)
        self.assertIn("white-space: nowrap", self.css)
        self.assertIn('id="theme-toggle"', self.html)
        self.assertIn("theme-toggle", self.css)
        self.assertEqual(self.dict["lt"]["theme_aria"], "Tamsusis režimas")

    def test_every_visible_text_is_a_defined_key_and_old_blocks_are_gone(self):
        """No raw key can reach the page (guide_text, access_note, back_site were seen as plain text by visitors)."""
        used = set(self.re.findall(r'data-i18n(?:-label)?="([^"]+)"', self.html))
        for lang in ("en", "lt"):
            for key in used:
                self.assertTrue(self.dict[lang].get(key, "").strip(), (lang, key))
        for gone in ("guide_text", "access_note", "only-open", "apply-fixtures", 'id="queue"', 'id="pipeline"'):
            self.assertNotIn(gone, self.html)

    def test_walkthrough_has_one_primary_button_and_one_download(self):
        """The visitor sees one primary Next button per step and one Download button; other formats sit behind a details block."""
        self.assertIn('cls: "primary"', self.js)
        self.assertIn('"btn btn-primary"', self.js)
        self.assertIn('<details class="more">', self.html)
        self.assertLess(self.html.index('<details class="more">'), self.html.index('id="exports"'))
        self.assertLess(self.html.index('<details class="more">'), self.html.index('id="passport"'))

    def test_language_switch_and_html_lang(self):
        self.assertIn('<html lang="en">', self.html)
        self.assertIn('data-lang="en"', self.html)
        self.assertIn('data-lang="lt"', self.html)
        self.assertIn('documentElement.setAttribute("lang"', self.js)
        self.assertIn('aria-pressed', self.js)

    def test_live_region_skip_link_and_landmarks(self):
        self.assertRegex(self.html, r'id="status"[^>]*role="status"[^>]*aria-live="polite"')
        self.assertIn('href="#main"', self.html)
        self.assertIn('<main id="main" tabindex="-1">', self.html)
        self.assertIn("aria-labelledby", self.html)

    def test_status_never_colour_alone(self):
        for symbol in ("\\u2713", "\\u2715"):
            self.assertIn(symbol, self.js)
        self.assertIn('"!"', self.js)
        self.assertIn('setAttribute("aria-hidden", "true")', self.js)
        for key in ("light.green", "light.amber", "light.red"):
            self.assertTrue(self.dict["en"][key].strip())

    def _palettes(self):
        """Colour tokens of both themes: the light default (:root) and the dark block (:root[data-theme="dark"])."""
        marker = ':root[data-theme="dark"]'
        light_css, dark_css = self.css.split(marker, 1)
        dark_css = dark_css.split("}", 1)[0]
        pattern = r"--([\w-]+):\s*(#[0-9a-fA-F]{6});"
        return {"light": dict(self.re.findall(pattern, light_css)), "dark": dict(self.re.findall(pattern, dark_css))}

    def test_light_is_the_default_and_dark_toggle_matches_the_main_site(self):
        """Light by default; ?theme= from the main site; footer toggle uses the shared mcc-theme localStorage key."""
        self.assertIn('color-scheme: light', self.css)
        self.assertNotIn("prefers-color-scheme", self.css)
        theme_js = (SITE_SRC / "assets" / "theme.js").read_text(encoding="utf-8")
        self.assertIn('get("theme")', theme_js)
        self.assertIn('localStorage', theme_js)
        self.assertIn('"mcc-theme"', theme_js)
        self.assertIn("theme-toggle", theme_js)
        for banned in ("sessionStorage", "document.cookie", "eval(", "fetch("):
            self.assertNotIn(banned, theme_js)
        self.assertIn('<script src="assets/theme.js?v=', self.html)
        self.assertLess(self.html.index("assets/theme.js"), self.html.index("assets/style.css"))
        self.assertIn('id="theme-toggle"', self.html)

    def test_text_contrast_is_at_least_4_5(self):
        for theme, colours in self._palettes().items():
            surfaces = [colours[k] for k in ("bg", "panel", "panel-2", "hover", "pressed")]
            for name in ("text", "muted", "ok", "warn", "err", "link"):
                for surface in surfaces:
                    self.assertGreaterEqual(_contrast(colours[name], surface), 4.5, (theme, name, surface))

    def test_control_border_and_focus_contrast_at_least_3(self):
        for theme, colours in self._palettes().items():
            for surface in (colours["panel"], colours["panel-2"], colours["hover"], colours["bg"]):
                self.assertGreaterEqual(_contrast(colours["ctl"], surface), 3.0, (theme, surface))
                self.assertGreaterEqual(_contrast(colours["focus"], surface), 3.0, (theme, surface))

    def test_no_gradient_in_demo_style(self):
        self.assertNotIn("gradient", self.css)

    def test_focus_ring_is_never_removed(self):
        self.assertIn(":focus-visible", self.css)
        for banned in ("outline: none", "outline:none", "outline: 0", "outline:0"):
            self.assertNotIn(banned, self.css)

    def test_label_in_name(self):
        """WCAG 2.5.3: accessible names must start with the visible text of the control."""
        import re
        for lang in ("en", "lt"):
            block = self.js.split("// BEGIN " + lang)[1].split("// END")[0]
            opt = re.search(r'"opt_aria":\s*"([^"\\]*(?:\\.[^"\\]*)*)"', block).group(1)
            rec = re.search(r'"rec_aria":\s*"([^"\\]*(?:\\.[^"\\]*)*)"', block).group(1)
            self.assertTrue(opt.startswith("{2}: {3}"), opt)   # visible: "ORIGIN: value"
            self.assertTrue(rec.startswith("{0} {2}"), rec)    # visible: "record-id STATUS"
        self.assertRegex(self.html, r'data-lang="en"[^>]*aria-label="EN[ ,]')
        self.assertRegex(self.html, r'data-lang="lt"[^>]*aria-label="LT[ ,]')

    def test_favicon_logo_and_description(self):
        """Own favicon and logo (text SVG, no script, no external reference); decorative logo has empty alt."""
        self.assertIn('<link rel="icon" href="assets/favicon.png?v=2" type="image/png" media="(prefers-color-scheme: light)">', self.html)
        self.assertIn('<link rel="icon" href="assets/favicon-dark.png?v=2" type="image/png" media="(prefers-color-scheme: dark)">', self.html)
        # One logo only: the same inline mark as the main site, coloured by CSS variables in both themes
        self.assertEqual(self.html.count('<svg class="logo-svg"'), 1)
        self.assertIn('aria-hidden="true" focusable="false"', self.html)
        self.assertNotIn('<img class="logo', self.html)
        self.assertIn('<meta name="description"', self.html)
        for name in ("favicon.svg", "logo.svg", "logo-light.svg"):
            svg = (SITE_SRC / "assets" / name).read_text(encoding="utf-8")
            self.assertIn("<svg", svg)
            for banned in ("<script", "onload", "onclick", "href=\"http", "xlink:href=\"http", "<image", "@import", "url(http"):
                self.assertNotIn(banned, svg, name)
            self.assertIn("Version", svg)

    def test_no_emoji_in_page_files(self):
        allowed = {0x2713, 0x2715, 0x2013}  # check mark, multiplication x, en dash as text symbols
        for text in (self.js, self.html, self.css):
            for ch in text:
                code = ord(ch)
                self.assertFalse(code >= 0x1F000 or code == 0xFE0F, hex(code))
                if 0x2600 <= code <= 0x27BF:
                    self.assertIn(code, allowed, hex(code))


class SourceHygieneTests(unittest.TestCase):
    """Synthetic sources must not hold usable personal codes."""

    def test_source_personal_codes_fail_checksum(self):
        cfg = bdp.load_config()
        text = (bdp.ROOT / cfg["src_dir"] / "audit_findings.json").read_text(encoding="utf-8")
        import re
        codes = re.findall(r"(?<!\d)\d{11}(?!\d)", text)
        self.assertTrue(codes)
        for code in codes:
            self.assertFalse(text_rules.lt_personal_code_is_valid(code), code)


if __name__ == "__main__":
    unittest.main()
