# Copyright (c) 2026 Metadata Command Center (MCC). All rights reserved.
# Proprietary and confidential. Use, copying or distribution without written permission is prohibited. See NOTICE.
# Module: tools/build_demo_presets.py
# Version: 1.1.0
# Date: 2026-11-25
# Purpose: Public demo. Offline, deterministic generator of the demo presets
#          (preset_manuscript.json, preset_biodiversity.json, preset_audit.json) and the
#          export files, from SYNTHETIC sources in data/demo_presets/src. It calls the real MCC
#          code (text_rules, MCCDataQualityEngine, edm_exporter, darwin_core_exporter).
#          The AI step and the reviewer decisions are precomputed fixtures: no model, no
#          network, no clock. All settings live in config/demo_presets.json.
# Usage:   python tools/build_demo_presets.py [--out DIR]

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import logging
import os
import re
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("MCC_SKIP_TERM_LLM", "1")  # no model calls, ever

from pydantic import BaseModel, Field  # noqa: E402

from modules.excel import darwin_core_exporter as dwc  # noqa: E402
from modules.excel import edm_exporter  # noqa: E402
from modules.metadata import text_rules  # noqa: E402
from modules.metadata.data_quality_engine import MCCDataQualityEngine  # noqa: E402

logger = logging.getLogger("mcc.tools.build_demo_presets")

MODULE_VERSION = "1.1.0"
CONFIG_PATH = ROOT / "config" / "demo_presets.json"
AMOUNT_RE = re.compile(r"^\s*([\d\s\u00a0.,]+?)\s*(?:EUR|\u20ac)?\s*$", re.IGNORECASE)

LIGHT_GREEN, LIGHT_AMBER, LIGHT_RED, LIGHT_NEUTRAL = "green", "amber", "red", "neutral"
OPEN_LIGHTS = (LIGHT_AMBER, LIGHT_RED)


# -----------------------------------------------------------------------------
# Data models (Pydantic v2)
# -----------------------------------------------------------------------------

class ScriptOut(BaseModel):
    """Result of one deterministic rule."""

    rule: str
    ok: bool
    value: str = ""
    changed: bool = False
    ambiguous: bool = False
    note: str = ""


class AiOut(BaseModel):
    """Precomputed AI suggestion (fixture)."""

    value: str
    confidence: float


class FieldState(BaseModel):
    """One field of one record through AI -> SCRIPT -> HUMAN."""

    field: str
    label: str
    required: bool
    source: str = ""
    script: Optional[ScriptOut] = None
    ai: Optional[AiOut] = None
    proposed: str = ""
    proposed_by: str = ""
    light_before: str = LIGHT_RED
    reason: str = ""
    human: Optional[Dict[str, Any]] = None
    final_value: str = ""
    decided_by: str = ""
    light: str = LIGHT_RED


class RecordState(BaseModel):
    """All fields of one record."""

    record_id: str
    fields: List[FieldState] = Field(default_factory=list)


# -----------------------------------------------------------------------------
# Config and sources
# -----------------------------------------------------------------------------

def load_config(path: Path = CONFIG_PATH) -> Dict[str, Any]:
    """Load config/demo_presets.json (raises on failure: a build without config is meaningless)."""
    try:
        cfg = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        logger.exception("Cannot load %s", path)
        raise
    # Operatoriaus lokalus draudziamu sablonu sarasas (git nesekamas): realus pavadinimai
    # neturi atsidurti viesame repo. Jei failo nera, lieka tik bendri sablonai is konfigo.
    try:
        local_name = cfg.get("forbidden_local_file")
        if local_name:
            local_path = ROOT / str(local_name)
            if local_path.is_file():
                local = json.loads(local_path.read_text(encoding="utf-8"))
                extra = [str(p) for p in (local.get("patterns") or [])]
                cfg["forbidden_patterns"] = list(cfg.get("forbidden_patterns") or []) + extra
                logger.info("Loaded %d local forbidden patterns", len(extra))
    except Exception:
        logger.exception("Local forbidden patterns not loaded (continuing with config list)")
    return cfg


def _schema_blocks() -> Dict[str, Any]:
    """Rule blocks from museum_schema_mapping.json, the same ones the real pipeline uses."""
    try:
        from modules.core.prompt_loader import load_json_config

        schema = load_json_config("museum_schema_mapping") or {}
    except Exception:
        logger.exception("museum_schema_mapping load failed")
        schema = {}
    return {
        "ndlb": schema.get("NDLB_CLEANUP") or {},
        "dimension": schema.get("DIMENSION_RULES") or {},
        "filter": schema.get("DETERMINISTIC_FILTER") or {},
        "confidence": schema.get("TERM_CONFIDENCE") or {},
    }


def thresholds(cfg: Dict[str, Any], blocks: Dict[str, Any]) -> Tuple[float, float]:
    """(auto_min, pending_min): from TERM_CONFIDENCE, fallback from demo config."""
    fallback = cfg.get("confidence_fallback") or {}
    conf = blocks.get("confidence") or {}
    return (
        float(conf.get("auto_min", fallback.get("auto_min", 1.0))),
        float(conf.get("pending_min", fallback.get("pending_min", 0.70))),
    )


def _read_csv(path: Path) -> List[Dict[str, str]]:
    """UTF-8 CSV as a list of dicts."""
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def load_source(spec: Dict[str, Any], src_dir: Path) -> Tuple[List[Dict[str, Any]], Dict[str, Any], Dict[str, str]]:
    """Return (records, human decisions, fusion map). A record is {record_id, raw, ai}."""
    source = spec.get("source") or {}
    kind = source.get("kind")
    if kind == "json_records":
        data = json.loads((src_dir / source["file"]).read_text(encoding="utf-8"))
        return list(data.get("records") or []), dict(data.get("human") or {}), {}
    if kind == "csv_records":
        rows = _read_csv(src_dir / source["file"])
        review = json.loads((src_dir / source["review_file"]).read_text(encoding="utf-8"))
        id_col = source["id_column"]
        records = [
            {"record_id": row[id_col], "raw": dict(row), "ai": (review.get("ai") or {}).get(row[id_col], {})}
            for row in rows
        ]
        fusion: Dict[str, str] = {}
        if source.get("fusion_file"):
            value_col = source.get("fusion_value_column", "scientificName")
            fusion = {r[id_col]: r[value_col] for r in _read_csv(src_dir / source["fusion_file"]) if r.get(value_col)}
        return records, dict(review.get("human") or {}), fusion
    raise ValueError("Unknown source kind: %r" % (kind,))


# -----------------------------------------------------------------------------
# Deterministic rules (SCRIPT)
# -----------------------------------------------------------------------------

class Ctx(BaseModel):
    """Everything a rule may use. Plain data, no behaviour."""

    model_config = {"arbitrary_types_allowed": True}

    blocks: Dict[str, Any]
    dwc_cfg: Dict[str, Any]
    enum_maps: Dict[str, Dict[str, str]]
    fusion: Dict[str, str] = Field(default_factory=dict)
    record_id: str = ""
    context_text: str = ""
    enum_name: str = ""


def _rule_trim(raw: str, ctx: Ctx) -> ScriptOut:
    """Collapse whitespace; ok when something is left."""
    value = re.sub(r"\s+", " ", raw).strip()
    return ScriptOut(rule="trim", ok=bool(value), value=value, changed=value != raw)


def _rule_iso_date(raw: str, ctx: Ctx) -> ScriptOut:
    """Text date to ISO 8601 (Lithuanian month names), then the DEC-055 year filter."""
    iso, changed = dwc.normalize_event_date(raw, ctx.dwc_cfg)
    ok = bool(iso) and text_rules.check_year(iso, ctx.blocks["filter"])
    return ScriptOut(rule="iso_date", ok=ok, value=iso if ok else "", changed=changed and ok,
                     note="" if ok or not raw.strip() else "date not parseable or not a real date")


def _rule_public_text(raw: str, ctx: Ctx) -> ScriptOut:
    """NDLB cleanup: bracket tags, formulas and box numbers removed from the public text."""
    value = text_rules.public_description(raw, ctx.blocks["ndlb"])
    return ScriptOut(rule="public_text", ok=bool(value), value=value, changed=value != raw.strip(),
                     note="internal tags, formulas and box numbers removed" if value != raw.strip() else "")


def _rule_dimensions(raw: str, ctx: Ctx) -> ScriptOut:
    """Free-text dimensions to labelled axes; no axis cue and three numbers means ambiguous."""
    block = ctx.blocks["dimension"]
    parsed, meta = text_rules.parse_dimensions(raw, ctx.context_text, block)
    axes = block.get("axes") or {}
    parts: List[str] = []
    for axis_id in block.get("limis_output_order") or []:
        spec = axes.get(axis_id) or {}
        key = spec.get("key")
        if key in parsed:
            parts.append("%s %g %s" % (str(spec.get("label", axis_id)).lower(), parsed[key], spec.get("unit", "cm")))
    value = "; ".join(parts)
    ambiguous = bool(meta.get("ambiguous"))
    return ScriptOut(rule="dimensions", ok=bool(value), value=value, changed=bool(value), ambiguous=ambiguous,
                     note="axis order is a guess, needs confirmation" if ambiguous else "")


def _rule_mask_codes(raw: str, ctx: Ctx) -> ScriptOut:
    """Mask personal codes (DEC-055)."""
    masked, count = text_rules.mask_personal_codes(raw, ctx.blocks["filter"])
    value = masked.strip()
    return ScriptOut(rule="mask_codes", ok=bool(value), value=value, changed=count > 0,
                     note="%d personal code(s) masked" % count if count else "")


def _normalize_amount(raw: str) -> str:
    """'12 450,00 EUR' or '3.280,50' to '12450.00'. Empty string when not a plain amount."""
    match = AMOUNT_RE.match(raw or "")
    if not match:
        return ""
    text = re.sub(r"[\s\u00a0]", "", match.group(1))
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    elif "," in text:
        text = text.replace(",", ".")
    try:
        return "%.2f" % float(text)
    except ValueError:
        return ""


def _rule_amount(raw: str, ctx: Ctx) -> ScriptOut:
    """Amount to a plain decimal string."""
    value = _normalize_amount(raw)
    return ScriptOut(rule="amount", ok=bool(value), value=value, changed=bool(value) and value != raw.strip(),
                     note="" if value or not raw.strip() else "not a plain amount")


def _rule_enum_map(raw: str, ctx: Ctx) -> ScriptOut:
    """Map a synonym to its canonical value (config enum map)."""
    mapping = {text_rules.normalize_marker_text(k): v for k, v in (ctx.enum_maps.get(ctx.enum_name) or {}).items()}
    value = mapping.get(text_rules.normalize_marker_text(raw), "")
    return ScriptOut(rule="enum_map", ok=bool(value), value=value, changed=bool(value) and value != raw.strip(),
                     note="" if value or not raw.strip() else "unknown value")


def _rule_inventory_id(raw: str, ctx: Ctx) -> ScriptOut:
    """Identifier must satisfy the inventory pattern (DEC-055)."""
    value = raw.strip()
    ok = bool(value) and text_rules.check_inventory(value, ctx.blocks["filter"])
    return ScriptOut(rule="inventory_id", ok=ok, value=value if ok else "", changed=False)


def _rule_fusion(raw: str, ctx: Ctx) -> ScriptOut:
    """Keep the value; when empty, fill it from the second sheet (Excel fusion by record id)."""
    value = re.sub(r"\s+", " ", raw).strip()
    if value:
        return ScriptOut(rule="fusion", ok=True, value=value, changed=value != raw)
    filled = ctx.fusion.get(ctx.record_id, "")
    return ScriptOut(rule="fusion", ok=bool(filled), value=filled, changed=bool(filled),
                     note="filled from the second sheet" if filled else "")


RULES: Dict[str, Callable[[str, Ctx], ScriptOut]] = {
    "trim": _rule_trim,
    "iso_date": _rule_iso_date,
    "public_text": _rule_public_text,
    "dimensions": _rule_dimensions,
    "mask_codes": _rule_mask_codes,
    "amount": _rule_amount,
    "enum_map": _rule_enum_map,
    "inventory_id": _rule_inventory_id,
    "fusion": _rule_fusion,
}


def validate_value(rule: str, value: str, ctx: Ctx) -> bool:
    """Deterministic filter for values that did NOT come from the rule itself (AI and HUMAN)."""
    text = (value or "").strip()
    if not text:
        return False
    if rule == "iso_date":
        return text_rules.check_year(text, ctx.blocks["filter"])
    if rule == "amount":
        return bool(_normalize_amount(text))
    if rule == "enum_map":
        return text in set((ctx.enum_maps.get(ctx.enum_name) or {}).values())
    if rule == "inventory_id":
        return text_rules.check_inventory(text, ctx.blocks["filter"])
    return True


# -----------------------------------------------------------------------------
# AI -> SCRIPT -> HUMAN resolution
# -----------------------------------------------------------------------------

def resolve_field(
    spec: Dict[str, Any], raw: str, ai: Optional[AiOut], human: Optional[Dict[str, Any]],
    ctx: Ctx, auto_min: float, pending_min: float, ai_auto_accept: bool = True,
) -> FieldState:
    """Run SCRIPT, weigh the AI fixture, apply the HUMAN fixture and return the field state.

    ai_auto_accept=False (the public demo): an AI proposal is never accepted without a person,
    even at full confidence. A proposal that passed the filter becomes amber (reason ai_confident).
    """
    rule = str(spec["rule"])
    state = FieldState(field=spec["id"], label=spec.get("label", spec["id"]),
                       required=bool(spec.get("required", True)), source=raw, ai=ai)
    out = RULES[rule](raw, ctx)
    state.script = out if (raw.strip() or out.ok) else None

    if out.ok:
        state.proposed, state.proposed_by = out.value, "script"
        if out.ambiguous:
            state.light_before, state.reason = LIGHT_AMBER, "script_ambiguous"
        elif ai and ai.value.strip() and ai.value.strip() != out.value:
            state.light_before, state.reason = LIGHT_AMBER, "ai_conflict"
        else:
            state.light_before, state.reason = LIGHT_GREEN, "script_ok"
    elif not raw.strip() and not state.required and not ai:
        state.light_before, state.reason = LIGHT_NEUTRAL, "optional_empty"
    elif ai and ai.value.strip():
        state.proposed, state.proposed_by = ai.value.strip(), "ai"
        if not validate_value(rule, ai.value, ctx):
            state.light_before, state.reason = LIGHT_RED, "ai_failed_filter"
        elif ai.confidence >= auto_min and ai_auto_accept:
            state.light_before, state.reason = LIGHT_GREEN, "ai_full_confidence"
        elif ai.confidence >= auto_min:
            state.light_before, state.reason = LIGHT_AMBER, "ai_confident"
        elif ai.confidence >= pending_min:
            state.light_before, state.reason = LIGHT_AMBER, "ai_pending"
        else:
            state.light_before, state.reason = LIGHT_RED, "ai_low_confidence"
    else:
        state.light_before, state.reason = LIGHT_RED, "no_value"

    # Final value and light after the HUMAN step
    if state.light_before in (LIGHT_GREEN, LIGHT_NEUTRAL):
        state.final_value = state.proposed
        state.decided_by = state.proposed_by
        state.light = state.light_before
        return state
    state.light = state.light_before
    if human:
        value = state.proposed if human.get("accept") else str(human.get("value", ""))
        if not value.strip() or not validate_value(rule, value, ctx):
            raise ValueError("Reviewer fixture fails the deterministic filter: %s|%s" % (ctx.record_id, spec["id"]))
        state.human = {"action": "accept" if human.get("accept") else "edit", "value": value,
                       "note": str(human.get("note", ""))}
        state.final_value, state.decided_by, state.light = value, "human", LIGHT_GREEN
    return state


def resolve_dataset(spec: Dict[str, Any], records: List[Dict[str, Any]], human: Dict[str, Any],
                    fusion: Dict[str, str], cfg: Dict[str, Any], blocks: Dict[str, Any]) -> List[RecordState]:
    """Resolve every field of every record. Unused reviewer fixtures are an error."""
    auto_min, pending_min = thresholds(cfg, blocks)
    dwc_cfg = dwc.load_dwc_config()
    used: set = set()
    states: List[RecordState] = []
    for record in records:
        rid = str(record["record_id"])
        raw_row = record.get("raw") or {}
        rec = RecordState(record_id=rid)
        for field in spec["fields"]:
            ctx = Ctx(blocks=blocks, dwc_cfg=dwc_cfg, enum_maps=cfg.get("enum_maps") or {}, fusion=fusion,
                      record_id=rid, context_text=str(raw_row.get("title", "")),
                      enum_name=str(field.get("enum_map", "")))
            ai_raw = (record.get("ai") or {}).get(field["id"])
            ai = AiOut(**ai_raw) if ai_raw else None
            key = "%s|%s" % (rid, field["id"])
            state = resolve_field(field, str(raw_row.get(field["id"], "") or ""), ai, human.get(key), ctx,
                                  auto_min, pending_min, bool(cfg.get("ai_auto_accept", True)))
            if state.human:
                used.add(key)
            rec.fields.append(state)
        states.append(rec)
    unused = sorted(set(human) - used)
    if unused:
        raise ValueError("Reviewer fixtures without an open item: %s" % ", ".join(unused))
    return states


# -----------------------------------------------------------------------------
# Passport, summary, review queue
# -----------------------------------------------------------------------------

def _counts(states: List[RecordState], attr: str) -> Dict[str, int]:
    """Count lights by attribute name ('light_before' or 'light')."""
    result = {LIGHT_GREEN: 0, LIGHT_AMBER: 0, LIGHT_RED: 0, LIGHT_NEUTRAL: 0}
    for rec in states:
        for field in rec.fields:
            result[getattr(field, attr)] += 1
    return result


def _contribution(states: List[RecordState]) -> Dict[str, int]:
    """Number of final values decided by each participant, plus AI proposals a person accepted.

    ai_proposals_accepted counts the HUMAN values that equal the AI proposal (the person said yes);
    those values are still counted under human, never under ai.
    """
    result = {"ai": 0, "script": 0, "human": 0, "ai_proposals_accepted": 0}
    for rec in states:
        for field in rec.fields:
            if field.light != LIGHT_NEUTRAL and field.decided_by in result:
                result[field.decided_by] += 1
            if field.decided_by == "human" and field.human and field.human.get("action") == "accept" \
                    and field.proposed_by == "ai":
                result["ai_proposals_accepted"] += 1
    return result


def _final_matrix(states: List[RecordState]) -> List[List[Any]]:
    """Canonical final values, input of the integrity hash."""
    return [[rec.record_id, {f.field: f.final_value for f in rec.fields}] for rec in states]


def _sha256_text(payload: Any) -> str:
    """SHA-256 of canonical JSON."""
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_passport(spec: Dict[str, Any], states: List[RecordState], cfg: Dict[str, Any],
                   after_human: bool, extras: Dict[str, Any]) -> Dict[str, Any]:
    """Dataset passport (demonstration format). Without the HUMAN step: pending, no id."""
    attr = "light" if after_human else "light_before"
    counts = _counts(states, attr)
    open_items = counts[LIGHT_AMBER] + counts[LIGHT_RED]
    required_total = filled = 0
    rule_of = {f["id"]: f["rule"] for f in spec["fields"]}
    rules: Dict[str, int] = {}
    for rec in states:
        for field in rec.fields:
            rule = rule_of[field.field]
            rules[rule] = rules.get(rule, 0) + 1
            if field.required:
                required_total += 1
                if after_human and field.final_value.strip():
                    filled += 1
                elif not after_human and field.light_before == LIGHT_GREEN:
                    filled += 1
    status = "certified" if open_items == 0 and after_human else "pending_review"
    content_hash = _sha256_text(_final_matrix(states)) if after_human else None
    passport: Dict[str, Any] = {
        "format": "mcc-asset-passport",
        "format_version": cfg.get("schema_version", "1.0"),
        "preset_id": spec["id"],
        "asset": spec["title"],
        "status": status,
        "passport_id": ("MCC-DEMO-" + content_hash[:12].upper()) if (content_hash and status == "certified") else None,
        "issued_on": cfg.get("issued_on") if status == "certified" else None,
        "records": len(states),
        "fields_checked": sum(counts.values()) - counts[LIGHT_NEUTRAL],
        "lights": counts,
        "open_items": open_items,
        "required_completeness_pct": round(100.0 * filled / required_total, 1) if required_total else 0.0,
        "contribution": _contribution(states) if after_human else None,
        "rules_applied": dict(sorted(rules.items())),
        "integrity": {"algorithm": "sha256", "content_sha256": content_hash},
        "versions": {
            "builder": MODULE_VERSION, "text_rules": text_rules.MODULE_VERSION,
            "darwin_core_exporter": dwc.MODULE_VERSION, "edm_exporter": edm_exporter.MODULE_VERSION,
            "demo_config": cfg.get("version"),
        },
        "disclaimer": cfg.get("disclaimer", ""),
    }
    passport.update(extras)
    return passport


def build_review_queue(states: List[RecordState]) -> List[Dict[str, Any]]:
    """Every amber and red item with the options a reviewer would see."""
    queue: List[Dict[str, Any]] = []
    for rec in states:
        for field in rec.fields:
            if field.light_before not in OPEN_LIGHTS:
                continue
            options: List[Dict[str, str]] = []
            if field.script and field.script.ok:
                options.append({"origin": "script", "value": field.script.value})
            if field.ai and field.ai.value.strip() and field.ai.value.strip() != (field.script.value if field.script else ""):
                options.append({"origin": "ai", "value": field.ai.value.strip()})
            queue.append({
                "record_id": rec.record_id, "field": field.field, "light_before": field.light_before,
                "reason": field.reason, "proposed": field.proposed, "proposed_by": field.proposed_by,
                "options": options, "fixture_decision": field.human,
            })
    return queue


# -----------------------------------------------------------------------------
# Exports
# -----------------------------------------------------------------------------

def _edm_records(spec: Dict[str, Any], states: List[RecordState]) -> List[Dict[str, Any]]:
    """Final values as Dossier-style records for modules.excel.edm_exporter."""
    edm = spec.get("edm") or {}
    mapping, lang_keys, lang = edm.get("map") or {}, set(edm.get("lang_keys") or []), edm.get("language_tag", "lit")
    records: List[Dict[str, Any]] = []
    for rec in states:
        data: Dict[str, Any] = {"dc:identifier": rec.record_id, "xml:lang": lang}
        if edm.get("edm_type"):
            data["edm:type"] = edm["edm_type"]
        for field in rec.fields:
            key = mapping.get(field.field)
            if key and field.final_value.strip():
                data[key] = {"xml:lang": lang, "value": field.final_value} if key in lang_keys else field.final_value
        records.append({"record_id": rec.record_id, "museum_output": {"edm_data": data}})
    return records


def edm_quality(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Real MCCDataQualityEngine over the final EDM data of every record."""
    engine = MCCDataQualityEngine()
    results = [engine.evaluate_edm(r["museum_output"]["edm_data"]) for r in records]
    statuses: Dict[str, int] = {}
    for item in results:
        statuses[item["tier_status"]] = statuses.get(item["tier_status"], 0) + 1
    count = len(results) or 1
    return {
        "engine": "MCCDataQualityEngine",
        "average_metadata_tier": round(sum(r["metadata_tier"] for r in results) / count, 2),
        "average_content_tier": round(sum(r["content_tier"] for r in results) / count, 2),
        "tier_status": dict(sorted(statuses.items())),
    }


def _csv_bytes(columns: List[str], rows: List[Dict[str, str]]) -> bytes:
    """Deterministic CSV (UTF-8, LF)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(columns)
    for row in rows:
        writer.writerow([row.get(c, "") for c in columns])
    return buffer.getvalue().encode("utf-8")


def _write(path: Path, payload: bytes) -> Dict[str, Any]:
    """Write bytes, return {bytes, sha256}."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def write_exports(spec: Dict[str, Any], states: List[RecordState], passport: Dict[str, Any],
                  out_dir: Path) -> List[Dict[str, Any]]:
    """Write the configured exports; return their descriptors for the preset JSON."""
    entries: List[Dict[str, Any]] = []
    base = out_dir / "exports" / spec["id"]

    def _entry(fmt: str, label: str, path: Path) -> Dict[str, Any]:
        payload = path.read_bytes()
        info = {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
        return {"format": fmt, "label": label, "status": "generated",
                "file": path.relative_to(out_dir).as_posix(), **info}

    for item in spec.get("exports") or []:
        kind = item.get("type")
        if kind == "edm":
            # Demo overrides replace the production provider name and URI templates
            edm_cfg = dict(edm_exporter.load_export_config())
            edm_cfg.update((spec.get("edm") or {}).get("overrides") or {})
            payloads = edm_exporter.render_exports(_edm_records(spec, states), edm_cfg)
            for name, data in sorted(payloads.items()):
                _write(base / name, data)
                entries.append(_entry("EDM", "Europeana EDM (%s)" % Path(name).suffix.lstrip(".").upper(), base / name))
        elif kind == "dwc":
            rows = [{f.field: f.final_value for f in rec.fields} | {"occurrenceID": rec.record_id} for rec in states]
            paths = dwc.export_dwc_files(rows, base)
            entries.append(_entry("DwC-A", "Darwin Core Archive (ZIP)", paths["archive"]))
            entries.append(_entry("DwC", "Darwin Core occurrence table (CSV)", paths["occurrence"]))
            entries.append(_entry("DwC-provenance", "Per-cell provenance report (JSON)", paths["provenance"]))
        elif kind == "csv_final":
            columns = [f["id"] for f in spec["fields"]]
            rows = [{f.field: f.final_value for f in rec.fields} for rec in states]
            _write(base / "final_records.csv", _csv_bytes(["record_id"] + columns,
                   [dict(r, record_id=rec.record_id) for r, rec in zip(rows, states)]))
            entries.append(_entry("CSV", "Final records (CSV)", base / "final_records.csv"))
        elif kind == "passport":
            text = json.dumps(passport, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
            _write(base / "passport.json", text.encode("utf-8"))
            entries.append(_entry("Passport", "Dataset passport (JSON)", base / "passport.json"))
        elif kind == "roadmap":
            entries.append({"format": item.get("format"), "label": "%s (roadmap)" % item.get("format"),
                            "status": "roadmap", "file": None,
                            "note": "Planned export. Not generated in this demo."})
    return entries


# -----------------------------------------------------------------------------
# Build
# -----------------------------------------------------------------------------

def build_preset(spec: Dict[str, Any], cfg: Dict[str, Any], blocks: Dict[str, Any], out_dir: Path) -> Dict[str, Any]:
    """Build one preset: resolve, passports, exports; write the preset JSON."""
    src_dir = ROOT / cfg.get("src_dir", "data/demo_presets/src")
    records, human, fusion = load_source(spec, src_dir)
    states = resolve_dataset(spec, records, human, fusion, cfg, blocks)

    extras: Dict[str, Any] = {}
    if spec.get("edm"):
        extras["quality"] = edm_quality(_edm_records(spec, states))
    passport = build_passport(spec, states, cfg, True, extras)
    passport_before = build_passport(spec, states, cfg, False, {})
    exports = write_exports(spec, states, passport, out_dir)

    preset = {
        "schema_version": cfg.get("schema_version", "1.0"),
        "builder_version": MODULE_VERSION,
        "preset_id": spec["id"],
        "title": spec["title"],
        "description": spec.get("description", ""),
        "disclaimer": cfg.get("disclaimer", ""),
        "participants": cfg.get("participants") or [],
        "lights": cfg.get("lights") or {},
        "fields": [{"id": f["id"], "label": f.get("label", f["id"]), "rule": f["rule"],
                    "required": bool(f.get("required", True))} for f in spec["fields"]],
        "records": [rec.model_dump() for rec in states],
        "review_queue": build_review_queue(states),
        "summary": {
            "records": len(states),
            "before_human": _counts(states, "light_before"),
            "after_human": _counts(states, "light"),
            "contribution": _contribution(states),
        },
        "passport_before_human": passport_before,
        "passport": passport,
        "exports": exports,
    }
    target = out_dir / "presets" / spec["file"]
    _write(target, (json.dumps(preset, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    logger.info("Preset %s: %d records, %d exports", spec["id"], len(states), len(exports))
    return preset


def hygiene_scan(out_dir: Path, cfg: Dict[str, Any]) -> List[str]:
    """Scan every generated text file for forbidden patterns (institution names, paths, emails)."""
    patterns = [re.compile(p) for p in cfg.get("forbidden_patterns") or []]
    hits: List[str] = []
    for path in sorted(out_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".json", ".xml", ".csv", ".html", ".css", ".js", ".sha256"}:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for pattern in patterns:
            if pattern.search(text):
                hits.append("%s: %s" % (path.relative_to(out_dir).as_posix(), pattern.pattern))
    return hits


def write_index(specs: List[Dict[str, Any]], out_dir: Path) -> None:
    """presets/index.json: the list the static page loads first."""
    entries = [{"id": s["id"], "file": s["file"], "title": s["title"]} for s in specs]
    _write(out_dir / "presets" / "index.json",
           (json.dumps({"presets": entries}, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def assemble_site(build_dir: Path, site_dir: Path, cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Copy demo_site/ plus the built presets and exports into site_dir/demo, write the manifest, run checks.

    Checks: no external reference in html/css/js, forbidden patterns in every text file.
    """
    import shutil

    site_cfg = cfg.get("site") or {}
    src = ROOT / site_cfg.get("src_dir", "demo_site")
    target = Path(site_dir) / "demo"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(src, target)
    for sub in ("presets", "exports"):
        shutil.copytree(Path(build_dir) / sub, target / sub)
    manifest_name = str(site_cfg.get("manifest", "MANIFEST.sha256"))
    lines = []
    for path in sorted(target.rglob("*")):
        if path.is_file() and path.name != manifest_name:
            lines.append("%s  %s" % (hashlib.sha256(path.read_bytes()).hexdigest(), path.relative_to(target).as_posix()))
    (target / manifest_name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    external = [re.compile(p) for p in site_cfg.get("external_ref_patterns") or []]
    problems: List[str] = []
    for path in sorted(target.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".html", ".css", ".js"}:
            text = path.read_text(encoding="utf-8")
            for pattern in external:
                if pattern.search(text):
                    problems.append("%s: external reference %s" % (path.relative_to(target).as_posix(), pattern.pattern))
    problems += ["hygiene: " + hit for hit in hygiene_scan(target, cfg)]
    return {"site_dir": str(target), "files": len(lines), "problems": problems}


def build_all(out_dir: Optional[Path] = None, config_path: Path = CONFIG_PATH) -> Dict[str, Any]:
    """Build all presets into out_dir (default from config). Returns {presets, hygiene_hits}."""
    cfg = load_config(config_path)
    target = Path(out_dir) if out_dir else ROOT / cfg.get("output_dir", "data/demo_output/public_demo")
    blocks = _schema_blocks()
    presets = [build_preset(spec, cfg, blocks, target) for spec in cfg.get("presets") or []]
    write_index(cfg.get("presets") or [], target)
    return {"out_dir": str(target), "presets": [p["preset_id"] for p in presets], "hygiene_hits": hygiene_scan(target, cfg)}


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry point. Exit code 1 when the hygiene scan finds anything."""
    parser = argparse.ArgumentParser(description="Build the public demo presets (offline, deterministic).")
    parser.add_argument("--out", default=None, help="output directory (default: config output_dir)")
    parser.add_argument("--site", default=None, help="also assemble the upload folder <SITE>/demo")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        result = build_all(Path(args.out) if args.out else None)
    except Exception:
        logger.exception("Build failed")
        return 2
    for hit in result["hygiene_hits"]:
        logger.error("Hygiene hit: %s", hit)
    logger.info("Built presets %s into %s", ", ".join(result["presets"]), result["out_dir"])
    failed = bool(result["hygiene_hits"])
    if args.site:
        try:
            site = assemble_site(Path(result["out_dir"]), Path(args.site), load_config())
        except Exception:
            logger.exception("Site assembly failed")
            return 2
        for problem in site["problems"]:
            logger.error("Site check: %s", problem)
        logger.info("Site assembled: %s (%d files)", site["site_dir"], site["files"])
        failed = failed or bool(site["problems"])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
