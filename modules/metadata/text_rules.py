# Copyright (c) 2026 Metadata Command Center (MCC). All rights reserved.
# Proprietary and confidential. Use, copying or distribution without written permission is prohibited. See NOTICE.
# -----------------------------------------------------------------------------
# MCC Module: metadata.text_rules
# Version: 1.1.3
# Date: 2026-12-02
# Changelog: 1.1.3 - Tuščias sąrašas nebeišima bevardžių eilučių. Jos lieka apraše.
#            1.1.2 - [Unnamed: N: ...] eilutės išeina iš aprašo ir grąžinamos atskirai.
#            1.1.1 - public_description tidies the punctuation left behind when a box number is
#                    removed ('Dėžė 3.' no longer leaves a lone full stop).
#            1.1.0 - DEC-055 deterministic filter for model output (year, inventory
#                    number, personal code masking + checksum), DETERMINISTIC_FILTER block.
# Purpose: Museum text rules, all driven by config/museum_schema_mapping.json
#          blocks (DITTO_RESOLUTION, NDLB_CLEANUP, DIMENSION_RULES, DETERMINISTIC_FILTER).
#          Pure functions, no file IO. Used by MCCMetadataTransformer and by
#          modules/excel/edm_exporter.py so the clean description rule lives
#          in one place (DEC-048).
#          1. Ditto resolution (forward fill inside one source file).
#          2. NDLB description cleanup (formulas, placeholder noise, tag lines).
#          3. Dimension axis parsing (planar vs volumetric objects).
# -----------------------------------------------------------------------------

"""Config-driven text rules for museum LIMIS / EDM output."""

from __future__ import annotations

import logging
import re
from functools import lru_cache
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

logger = logging.getLogger("mcc.metadata.text_rules")
MODULE_VERSION = "1.1.3"

# Fallbacks only when the JSON block is missing. Real values live in config.
_FALLBACK_DASH_CHARS = "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe58\ufe63\uff0d"
_FALLBACK_SLASH_CHARS = "\u2044\u2215\uff0f"
_FALLBACK_DITTO_WORDS = ("ditto", "dito")
_FALLBACK_PLACEHOLDERS = ("null", "nan", "none", "nėra", "nera", "-")
_FALLBACK_TAG_LABEL = r"[^\[\]:\n]{1,40}"


@lru_cache(maxsize=256)
def _compiled(pattern: str, flags: int = 0) -> Optional["re.Pattern[str]"]:
    """Compile a config regex once. A bad pattern is logged and skipped."""
    try:
        return re.compile(pattern, flags)
    except re.error:
        logger.exception("text_rules: invalid regex in config: %s", pattern)
        return None


def _block(cfg: Any) -> Dict[str, Any]:
    """Config block as a dict (empty when missing or wrong type)."""
    return cfg if isinstance(cfg, dict) else {}


# -----------------------------------------------------------------------------
# 1. Ditto resolution
# -----------------------------------------------------------------------------

def normalize_marker_text(text: Any, cfg: Any = None) -> str:
    """Unify dashes, fraction slashes and spaces so inventory marks compare equal."""
    try:
        block = _block(cfg)
        dash_chars = str(block.get("dash_chars") or _FALLBACK_DASH_CHARS)
        slash_chars = str(block.get("slash_chars") or _FALLBACK_SLASH_CHARS)
        value = str(text if text is not None else "").replace("\u00a0", " ").strip()
        value = re.sub("[" + re.escape(dash_chars) + "]", "-", value)
        value = re.sub("[" + re.escape(slash_chars) + "]", "/", value)
        return re.sub(r"\s+", " ", value).strip()
    except Exception:
        logger.exception("normalize_marker_text failed")
        return ""


def is_ditto_marker(text: Any, cfg: Any = None) -> bool:
    """True for a ditto cell: dash/slash only, or a configured word (ditto, dito)."""
    try:
        value = normalize_marker_text(text, cfg)
        if not value:
            return False
        words = _block(cfg).get("marker_words") or _FALLBACK_DITTO_WORDS
        folded = value.casefold().strip(" .:;,")
        if folded in {str(item).casefold() for item in words}:
            return True
        if re.search(r"[0-9A-Za-zĄ-ž]", value):
            return False
        return bool(re.fullmatch(r"[\s\-/.\\|]+", value))
    except Exception:
        logger.exception("is_ditto_marker failed")
        return False


def is_placeholder(text: Any, cfg: Any = None) -> bool:
    """True for empty, ditto, null/NaN/Nėra style noise or punctuation only."""
    try:
        if text is None:
            return True
        value = normalize_marker_text(text, cfg)
        if not value:
            return True
        if is_ditto_marker(value, cfg):
            return True
        listed = _block(cfg).get("placeholder_values") or _FALLBACK_PLACEHOLDERS
        if value.casefold().strip(" .:;,") in {str(item).casefold() for item in listed}:
            return True
        return not re.search(r"[0-9A-Za-zĄ-ž]", value)
    except Exception:
        logger.exception("is_placeholder failed")
        return False


def strip_ditto_segments(value: Any, cfg: Any = None) -> str:
    """Drop '| ditto' segments of a pipe list. Real text segments stay."""
    try:
        text = str(value if value is not None else "").strip()
        if not text:
            return ""
        parts = [part.strip() for part in re.split(r"\s*\|\s*", text) if part.strip()]
        return " | ".join(part for part in parts if not is_ditto_marker(part, cfg))
    except Exception:
        logger.exception("strip_ditto_segments failed")
        return ""


def forward_fill_ditto(
    rows: Sequence[Dict[str, Any]],
    keys: Sequence[str],
    cfg: Any = None,
    group_of: Optional[Callable[[Dict[str, Any]], str]] = None,
    on_fill: Optional[Callable[[Dict[str, Any], str, Dict[str, Any]], None]] = None,
) -> int:
    """Replace ditto cells with the last real value of the same column.

    rows must already be in source order. The carry resets when group_of(row)
    changes (one source file = one context). A ditto with nothing to copy, or a
    null/NaN placeholder, becomes None so no empty bracket block is built later.
    on_fill(row, key, source_row) is called for every filled cell so the caller can
    record provenance (DEC-054); it is CMS-only and never changes the values.
    Returns the number of filled cells. Rows are changed in place.
    """
    filled = 0
    try:
        previous: Dict[str, str] = {}
        origin: Dict[str, Dict[str, Any]] = {}
        current_group: Optional[str] = None
        for row in rows:
            if not isinstance(row, dict):
                continue
            group = group_of(row) if group_of else ""
            if group != current_group:
                previous = {}
                origin = {}
                current_group = group
            for key in keys:
                if key not in row:
                    continue
                raw = row.get(key)
                if raw is None:
                    continue
                text = str(raw).strip()
                if is_ditto_marker(text, cfg):
                    if previous.get(key):
                        row[key] = previous[key]
                        filled += 1
                        if on_fill is not None and key in origin:
                            try:
                                on_fill(row, key, origin[key])
                            except Exception:
                                logger.exception("forward_fill_ditto on_fill failed")
                    else:
                        row[key] = None
                    continue
                if is_placeholder(text, cfg):
                    row[key] = None
                    continue
                kept = strip_ditto_segments(text, cfg) or text
                previous[key] = kept
                origin[key] = row
        return filled
    except Exception:
        logger.exception("forward_fill_ditto failed")
        return filled


# -----------------------------------------------------------------------------
# 2. NDLB description cleanup
# -----------------------------------------------------------------------------

def _tag_label_pattern(cfg: Any) -> str:
    return str(_block(cfg).get("tag_label_pattern") or _FALLBACK_TAG_LABEL)


def strip_formulas(text: Any, cfg: Any = None) -> Tuple[str, List[str]]:
    """Remove price/area formulas such as 30*(3+4+7+0+0):3. Returns (clean, removed)."""
    removed: List[str] = []
    try:
        value = str(text if text is not None else "")
        if not value.strip():
            return "", removed
        for pattern in _block(cfg).get("formula_patterns") or []:
            compiled = _compiled(str(pattern), re.IGNORECASE)
            if compiled is None:
                continue
            for match in compiled.finditer(value):
                found = match.group(0).strip()
                if found and found not in removed:
                    removed.append(found)
            value = compiled.sub(" ", value)
        lines = []
        for line in value.split("\n"):
            line = re.sub(r"[ \t]{2,}", " ", line)
            line = re.sub(r"(?:\s*\|\s*){2,}", " | ", line)
            line = re.sub(r"^[\s|;,:]+|[\s|;,:]+$", "", line)
            lines.append(line)
        return "\n".join(lines).strip(), removed
    except Exception:
        logger.exception("strip_formulas failed")
        return str(text or ""), removed


def drop_noise_tags(text: Any, cfg: Any = None) -> Tuple[str, List[str]]:
    """Delete '[Label: value]' blocks whose value is empty, ditto or noise."""
    removed: List[str] = []
    try:
        value = str(text if text is not None else "")
        pattern = _compiled(r"\[(" + _tag_label_pattern(cfg) + r"):([^\[\]]*)\]")
        if pattern is None:
            return value, removed

        def _replace(match: "re.Match[str]") -> str:
            if is_placeholder(match.group(2), cfg):
                removed.append(match.group(0))
                return ""
            return match.group(0)

        return pattern.sub(_replace, value), removed
    except Exception:
        logger.exception("drop_noise_tags failed")
        return str(text or ""), removed


def normalize_tag_separators(text: Any, cfg: Any = None) -> str:
    """Put each '[Label: value]' tag on its own line. A ';' or ',' before a tag is dropped."""
    try:
        value = str(text if text is not None else "")
        label = _tag_label_pattern(cfg)
        joiner = _compiled(r"(?<=[^\n])[ \t]*[;,]?[ \t]*(?=\[" + label + r":)")
        if joiner is not None:
            value = joiner.sub("\n", value)
        value = re.sub(r"[ \t]+\n", "\n", value)
        return re.sub(r"\n{2,}", "\n", value).strip()
    except Exception:
        logger.exception("normalize_tag_separators failed")
        return str(text or "")


def sanitize_description(text: Any, cfg: Any = None) -> Tuple[str, List[str]]:
    """Full NDLB cleanup. Returns (clean multi-line text, removed fragments).

    Order: formulas, noise tags, ditto-only body lines, tag line separation.
    The removed list is audit data only. It is never written to LIMIS or EDM.
    """
    removed: List[str] = []
    try:
        value = str(text if text is not None else "")
        value, formulas = strip_formulas(value, cfg)
        removed.extend(formulas)
        value, tags = drop_noise_tags(value, cfg)
        removed.extend(tags)
        value = normalize_tag_separators(value, cfg)
        kept = []
        for line in value.split("\n"):
            stripped = strip_ditto_segments(line, cfg) if "|" in line else line.strip()
            if not stripped or is_placeholder(stripped, cfg):
                continue
            kept.append(stripped)
        return "\n".join(kept).strip(), removed
    except Exception:
        logger.exception("sanitize_description failed")
        return str(text or ""), removed


def _tidy_punctuation(line: str) -> str:
    """Remove punctuation debris left after a fragment was cut out of a sentence.

    A space before , . ; : is dropped and a repeated sentence end ('. .') becomes one mark.
    Pure text clean-up, no wording is changed.
    """
    value = re.sub(r"\s+([,.;:])", r"\1", line)
    value = re.sub(r"([.!?])(?:\s*\.)+", r"\1", value)
    return value.strip(" |;,")


def pull_held_column_lines(text: Any, prefixes: Any = None) -> tuple:
    """Take [Unnamed: N: value] lines out of a description.

    Returns the text a person should read, and the held pairs
    {"column", "value"}. The values are not dropped; the caller keeps them.
    """
    try:
        raw = str(text or "")
        if prefixes is None:
            heads = ["Unnamed:"]
        else:
            heads = [str(item).strip() for item in prefixes if str(item).strip()]
        if not raw.strip() or not heads:
            return raw.strip(), []
        kept = []
        held = []
        for line in raw.split("\n"):
            stripped = line.strip()
            pair = _held_column_pair(stripped, heads)
            if pair is None:
                kept.append(line)
            else:
                held.append(pair)
        return "\n".join(kept).strip(), held
    except Exception:
        logger.exception("pull_held_column_lines failed")
        return str(text or "").strip(), []


def _held_column_pair(line: str, prefixes: list) -> dict | None:
    """Parse one [Prefix …: value] line. None when the line is ordinary text."""
    if len(line) < 4 or not line.startswith("[") or not line.endswith("]"):
        return None
    inner = line[1:-1]
    folded = inner.casefold()
    for prefix in prefixes:
        head = prefix.casefold()
        if not folded.startswith(head):
            continue
        rest = inner[len(prefix):]
        sep = rest.find(":")
        if sep < 0:
            return None
        column = (prefix + rest[:sep]).strip()
        value = rest[sep + 1:].strip()
        if not column or not value:
            return None
        return {"column": column, "value": value}
    return None


def public_description(text: Any, cfg: Any = None) -> str:
    """Public EDM text: no bracket tags, no ditto, no formulas, no box numbers.

    Removes every '[Label: value]' block, then collapses to one clean paragraph.
    box_patterns (config) removes inventory box mentions such as 'Dėžė 3'.
    """
    try:
        value, _removed = sanitize_description(text, cfg)
        pattern = _compiled(r"\[" + _tag_label_pattern(cfg) + r":[^\[\]]*\]")
        if pattern is not None:
            value = pattern.sub(" ", value)
        for box in _block(cfg).get("box_patterns") or []:
            compiled = _compiled(str(box), re.IGNORECASE)
            if compiled is not None:
                value = compiled.sub(" ", value)
        lines = [_tidy_punctuation(re.sub(r"\s{2,}", " ", line).strip(" |;,")) for line in value.split("\n")]
        lines = [line for line in lines if line and not is_placeholder(line, cfg)]
        return " ".join(lines).strip()
    except Exception:
        logger.exception("public_description failed")
        return str(text or "")


# -----------------------------------------------------------------------------
# 3. Dimension axis parsing
# -----------------------------------------------------------------------------

def _axes(cfg: Any) -> Dict[str, Dict[str, Any]]:
    raw = _block(cfg).get("axes")
    return raw if isinstance(raw, dict) else {}


def _number(value: str) -> float:
    return float(str(value).replace(",", "."))


def _number_re(cfg: Any) -> str:
    return str(_block(cfg).get("number_pattern") or r"\d+(?:[.,]\d+)?")


def _sep_re(cfg: Any) -> str:
    return str(_block(cfg).get("separator_pattern") or r"\s*[x×]\s*")


def _unit_re(cfg: Any) -> str:
    return str(_block(cfg).get("unit_pattern") or r"\s*cm")


def detect_object_kind(context: Any, cfg: Any = None) -> Tuple[str, str]:
    """Return (kind, source). kind is planar or volumetric. source is cue or default."""
    try:
        block = _block(cfg)
        default_kind = str(block.get("default_kind") or "planar")
        cues = block.get("kind_cues") if isinstance(block.get("kind_cues"), dict) else {}
        folded = str(context or "").casefold()
        scores: Dict[str, int] = {}
        for kind, needles in cues.items():
            hits = 0
            for needle in needles or []:
                pattern = _compiled(r"(?<!\w)" + re.escape(str(needle).casefold()))
                if pattern is not None and pattern.search(folded):
                    hits += 1
            scores[kind] = hits
        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        if ranked and ranked[0][1] > 0 and (len(ranked) == 1 or ranked[0][1] > ranked[1][1]):
            return ranked[0][0], "cue"
        return default_kind, "default"
    except Exception:
        logger.exception("detect_object_kind failed")
        return "planar", "default"


def _explicit_axis_order(window: str, cfg: Any, count: int) -> List[str]:
    """Axis ids named next to the numbers, e.g. 'aukštis x plotis x gylis'."""
    try:
        axes = _axes(cfg)
        stems: List[Tuple[str, str]] = []
        for axis_id, spec in axes.items():
            if not isinstance(spec, dict) or axis_id == "svoris":
                continue
            for stem in spec.get("stems") or []:
                stems.append((str(stem).casefold(), axis_id))
        stems.sort(key=lambda item: len(item[0]), reverse=True)
        order: List[Tuple[int, str]] = []
        folded = window.casefold()
        for stem, axis_id in stems:
            # Word start only: "stor" must not fire inside "istorinis".
            for match in re.finditer(r"(?<!\w)" + re.escape(stem), folded):
                order.append((match.start(), axis_id))
        order.sort()
        seen: List[str] = []
        for _pos, axis_id in order:
            if axis_id not in seen:
                seen.append(axis_id)
        return seen if len(seen) == count else []
    except Exception:
        logger.exception("_explicit_axis_order failed")
        return []


def parse_dimensions(
    text: Any, context: Any = "", cfg: Any = None
) -> Tuple[Dict[str, float], Dict[str, Any]]:
    """Parse cm values from free text into LIMIS matmenys keys.

    Priority: explicit axis words near the numbers, then object kind cues
    (planar: ilgis x plotis x storis; volumetric: aukstis x plotis x gylis),
    then default_kind. meta reports kind, source and ambiguous so the caller
    can queue the record for review instead of guessing silently.
    """
    parsed: Dict[str, float] = {}
    meta: Dict[str, Any] = {"kind": None, "source": None, "ambiguous": False, "axes": []}
    try:
        block = _block(cfg)
        if block.get("enabled", True) is False:
            return parsed, meta
        desc = str(text or "")
        if not desc.strip():
            return parsed, meta
        axes = _axes(cfg)
        number, sep, unit = _number_re(cfg), _sep_re(cfg), _unit_re(cfg)
        flags = re.IGNORECASE | re.DOTALL
        thick_stem = str((axes.get("storis") or {}).get("stems", ["stor"])[0])

        thick = _compiled(
            "(" + number + ")" + sep + "(" + number + ")" + unit + r".*?(" + number + ")" + unit + r"\s*" + thick_stem,
            flags,
        )
        xyz = _compiled("(" + number + ")" + sep + "(" + number + ")" + sep + "(" + number + ")" + unit, flags)
        xy = _compiled("(" + number + ")" + sep + "(" + number + ")" + unit, flags)

        kind_axes = block.get("kind_axes") if isinstance(block.get("kind_axes"), dict) else {}
        two_axis = block.get("two_axis") if isinstance(block.get("two_axis"), dict) else {}

        def _key(axis_id: str) -> str:
            return str((axes.get(axis_id) or {}).get("key") or axis_id + "_cm")

        match_thick = thick.search(desc) if thick else None
        match_xyz = xyz.search(desc) if xyz else None
        match_xy = xy.search(desc) if xy else None
        if match_thick:
            parsed[_key("ilgis")] = _number(match_thick.group(1))
            parsed[_key("plotis")] = _number(match_thick.group(2))
            parsed[_key("storis")] = _number(match_thick.group(3))
            meta.update(kind="planar", source="explicit", axes=["ilgis", "plotis", "storis"])
        elif match_xyz:
            window = desc[max(0, match_xyz.start() - 80): match_xyz.end() + 80]
            explicit = _explicit_axis_order(window, cfg, 3)
            if explicit:
                chosen, source, kind = explicit, "explicit", "explicit"
            else:
                kind, source = detect_object_kind(str(context or "") + " " + desc, cfg)
                chosen = list(kind_axes.get(kind) or ["ilgis", "plotis", "storis"])
                if source == "default":
                    meta["ambiguous"] = bool(block.get("ambiguous_to_review", True))
            for index, axis_id in enumerate(chosen[:3]):
                parsed[_key(axis_id)] = _number(match_xyz.group(index + 1))
            meta.update(kind=kind, source=source, axes=list(chosen[:3]))
        elif match_xy:
            window = desc[max(0, match_xy.start() - 80): match_xy.end() + 80]
            explicit = _explicit_axis_order(window, cfg, 2)
            if explicit:
                chosen = explicit
                meta.update(kind="explicit", source="explicit")
            else:
                kind, source = detect_object_kind(str(context or "") + " " + desc, cfg)
                chosen = list(two_axis.get(kind) or two_axis.get("default") or ["ilgis", "plotis"])
                meta.update(kind=kind, source=source)
            for index, axis_id in enumerate(chosen[:2]):
                parsed[_key(axis_id)] = _number(match_xy.group(index + 1))
            meta["axes"] = list(chosen[:2])

        for axis_id, spec in axes.items():
            if not isinstance(spec, dict):
                continue
            key = _key(axis_id)
            if key in parsed:
                continue
            gap = int(spec.get("label_gap") or block.get("label_gap") or 12)
            for stem in spec.get("stems") or []:
                pattern = _compiled(re.escape(str(stem)) + r"[^\d]{0," + str(gap) + r"}(" + number + ")", re.IGNORECASE)
                found = pattern.search(desc) if pattern else None
                if found:
                    parsed[key] = _number(found.group(1))
                    break
        return parsed, meta
    except Exception:
        logger.exception("parse_dimensions failed")
        return parsed, meta


def dimension_columns(matmenys: Any, cfg: Any = None) -> Tuple[str, str, str]:
    """LIMIS 'Matmenys' columns (tipas, dydis, mato vienetas) in config order."""
    try:
        if not isinstance(matmenys, dict):
            return "", "", ""
        axes = _axes(cfg)
        order = _block(cfg).get("limis_output_order") or list(axes.keys())
        types: List[str] = []
        sizes: List[str] = []
        units: List[str] = []
        for axis_id in order:
            spec = axes.get(axis_id) if isinstance(axes.get(axis_id), dict) else None
            if not spec:
                continue
            value = matmenys.get(spec.get("key"))
            if value in (None, "", 0, 0.0):
                continue
            types.append(str(spec.get("label") or axis_id))
            sizes.append(str(value))
            units.append(str(spec.get("unit") or "cm"))
        return "; ".join(types), "; ".join(sizes), "; ".join(units)
    except Exception:
        logger.exception("dimension_columns failed")
        return "", "", ""


# -----------------------------------------------------------------------------
# 4. Deterministic filter for model output (DEC-055)
# -----------------------------------------------------------------------------

_LT_CODE_WEIGHTS_A = (1, 2, 3, 4, 5, 6, 7, 8, 9, 1)
_LT_CODE_WEIGHTS_B = (3, 4, 5, 6, 7, 8, 9, 1, 2, 3)
_DEFAULT_CODE_CANDIDATE = r"(?<!\d)[1-6]\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{4}(?!\d)"


def lt_personal_code_is_valid(code: Any) -> bool:
    """True when the value is an 11-digit Lithuanian personal code with a valid control digit."""
    text = str(code or "").strip()
    if not re.fullmatch(r"[1-6]\d{10}", text):
        return False
    digits = [int(char) for char in text]
    control = sum(w * d for w, d in zip(_LT_CODE_WEIGHTS_A, digits[:10])) % 11
    if control == 10:
        control = sum(w * d for w, d in zip(_LT_CODE_WEIGHTS_B, digits[:10])) % 11
        if control == 10:
            control = 0
    return control == digits[10]


def mask_personal_codes(text: Any, cfg: Any = None) -> Tuple[str, int]:
    """Replace personal codes in free text with the configured token. Returns (text, count).

    cfg is the DETERMINISTIC_FILTER block. With require_checksum=true only codes with a
    valid control digit are masked; otherwise every plausible 11-digit candidate is.
    """
    value = "" if text is None else str(text)
    try:
        block = _block(cfg).get("personal_code") or {}
        if not block.get("enabled", True):
            return value, 0
        pattern = _compiled(str(block.get("candidate_regex") or _DEFAULT_CODE_CANDIDATE))
        if pattern is None:
            return value, 0
        replacement = str(block.get("replacement") or "[PERSONAL_CODE]")
        need_checksum = bool(block.get("require_checksum", False))
        count = 0

        def _swap(match: "re.Match[str]") -> str:
            nonlocal count
            if need_checksum and not lt_personal_code_is_valid(match.group(0)):
                return match.group(0)
            count += 1
            return replacement

        return pattern.sub(_swap, value), count
    except Exception:
        logger.exception("mask_personal_codes failed")
        return value, 0


def check_year(value: Any, cfg: Any = None) -> bool:
    """True when value matches a configured year/date pattern and is a real, in-range date."""
    try:
        block = _block(cfg).get("year") or {}
        text = str(value or "").strip()
        patterns = block.get("patterns") or [r"\d{4}", r"\d{4}-\d{2}-\d{2}"]
        if not any(_compiled(str(p)) and _compiled(str(p)).fullmatch(text) for p in patterns):
            return False
        low, high = int(block.get("year_min", 1000)), int(block.get("year_max", 2100))
        if any(not (low <= int(year) <= high) for year in re.findall(r"\d{4}", text)):
            return False
        if block.get("validate_calendar", True):
            parts = re.fullmatch(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?", text)
            if parts:
                year, month, day = parts.group(1), parts.group(2), parts.group(3)
                if month and not 1 <= int(month) <= 12:
                    return False
                if day:
                    import datetime

                    datetime.date(int(year), int(month), int(day))
        return True
    except ValueError:
        return False
    except Exception:
        logger.exception("check_year failed")
        return False


def check_inventory(value: Any, cfg: Any = None) -> bool:
    """True when value looks like an inventory / accounting number (pattern and length from config)."""
    try:
        block = _block(cfg).get("inventory") or {}
        text = str(value or "").strip()
        if not text or len(text) > int(block.get("max_length", 120)):
            return False
        pattern = _compiled(str(block.get("pattern") or r"(?=.*\d)[\w .,;:/()-]+"))
        return bool(pattern and pattern.fullmatch(text))
    except Exception:
        logger.exception("check_inventory failed")
        return False


def _mask_strings(node: Any, path: str, cfg: Any, flags: List[Dict[str, Any]]) -> None:
    """Mask personal codes in every string of a nested dict/list, in place."""
    if isinstance(node, dict):
        for key in list(node):
            child = node[key]
            child_path = f"{path}.{key}" if path else str(key)
            if isinstance(child, str):
                masked, count = mask_personal_codes(child, cfg)
                if count:
                    node[key] = masked
                    flags.append({"path": child_path, "rule": "personal_code", "action": "masked", "count": count})
            else:
                _mask_strings(child, child_path, cfg, flags)
    elif isinstance(node, list):
        for index, child in enumerate(node):
            child_path = f"{path}[{index}]"
            if isinstance(child, str):
                masked, count = mask_personal_codes(child, cfg)
                if count:
                    node[index] = masked
                    flags.append({"path": child_path, "rule": "personal_code", "action": "masked", "count": count})
            else:
                _mask_strings(child, child_path, cfg, flags)


def apply_deterministic_filter(data: Any, cfg: Any = None) -> List[Dict[str, Any]]:
    """Filter model output in place and return a list of flags (DEC-055).

    1. Personal codes in any string are masked (never rejected).
    2. Configured critical fields (year / inventory rules) that do not match are
       rejected: the value is set to None so source-data safeguards can refill it.
    The model value is never injected when it fails the pattern. No personal code
    is stored in the flags.
    """
    flags: List[Dict[str, Any]] = []
    try:
        block = _block(cfg)
        if not block or not block.get("enabled", True) or not isinstance(data, dict):
            return flags
        _mask_strings(data, "", cfg, flags)
        checks = {"year": check_year, "inventory": check_inventory}
        for spec in block.get("fields") or []:
            path, rule = str(spec.get("path") or ""), str(spec.get("rule") or "")
            check = checks.get(rule)
            if not path or check is None:
                continue
            *parents, key = path.split(".")
            node: Any = data
            for part in parents:
                node = node.get(part) if isinstance(node, dict) else None
            if not isinstance(node, dict):
                continue
            value = node.get(key)
            if not isinstance(value, str) or not value.strip():
                continue
            if not check(value, block):
                node[key] = None
                flags.append(
                    {"path": path, "rule": rule, "action": "rejected", "value": value.strip()[:80]}
                )
        return flags
    except Exception:
        logger.exception("apply_deterministic_filter failed")
        return flags