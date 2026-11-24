# Copyright (c) 2026 Metadata Command Center (MCC). All rights reserved.
# Proprietary and confidential. Use, copying or distribution without written permission is prohibited. See NOTICE.
# Module: modules/excel/edm_exporter.py
# Version: 1.0.0
# Date: 2026-10-09
# Purpose: DEC-048. Extra EDM export for the Dossier records: export_edm.json
#          (JSON-LD) and export_edm.xml (RDF/XML, edm:ProvidedCHO + ore:Aggregation).
#          It is ADDITIONAL: MCC_EDM.json / MCC_EDM.xlsx are not touched and no new
#          EdmData field is created (DEC-006, EdmData = 36). All property lists,
#          namespaces, provider and default rights live in
#          config/museum_schema_mapping.json -> EDM_EXPORT.
#          dc:description is the public text: no NDLB tags, ditto, box numbers or
#          calculation formulas (modules.metadata.text_rules.public_description).

from __future__ import annotations

import json
import logging
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from pydantic import BaseModel, Field

from modules.metadata import text_rules

logger = logging.getLogger(__name__)

MODULE_VERSION = "1.0.0"
CONFIG_NAME = "museum_schema_mapping"
XML_NS = "http://www.w3.org/XML/1998/namespace"


# -----------------------------------------------------------------------------
# Data models (Pydantic v2)
# -----------------------------------------------------------------------------

class ExportProperty(BaseModel):
    """One EDM property of a resource: prefixed name, values, literal language or URI flag."""

    name: str
    values: List[str] = Field(default_factory=list)
    lang: Optional[str] = None
    is_uri: bool = False


class ExportItem(BaseModel):
    """One exhibit: its ProvidedCHO properties and its ore:Aggregation properties."""

    record_id: str
    cho_uri: str
    aggregation_uri: str
    cho: List[ExportProperty] = Field(default_factory=list)
    aggregation: List[ExportProperty] = Field(default_factory=list)


# -----------------------------------------------------------------------------
# Config
# -----------------------------------------------------------------------------

def load_export_config() -> Dict[str, Any]:
    """Return EDM_EXPORT (and NDLB_CLEANUP under key _cleanup) from the schema mapping config."""
    try:
        from modules.core.prompt_loader import load_json_config

        mapping = load_json_config(CONFIG_NAME) or {}
        block = mapping.get("EDM_EXPORT") if isinstance(mapping, dict) else None
        cfg = dict(block) if isinstance(block, dict) else {}
        cleanup = mapping.get("NDLB_CLEANUP") if isinstance(mapping, dict) else None
        cfg["_cleanup"] = cleanup if isinstance(cleanup, dict) else {}
        return cfg
    except Exception:
        logger.exception("EDM_EXPORT config load failed")
        return {}


# -----------------------------------------------------------------------------
# Value helpers
# -----------------------------------------------------------------------------

def _plain(value: Any) -> str:
    """LangString dict, list or scalar -> one plain string."""
    if value is None:
        return ""
    if isinstance(value, dict):
        return str(value.get("value") or value.get("@value") or "").strip()
    if isinstance(value, (list, tuple)):
        return ", ".join(_plain(item) for item in value if _plain(item))
    return str(value).strip()


def _lang_of(value: Any, default: str) -> str:
    """xml:lang of a LangString, otherwise the default language."""
    if isinstance(value, dict):
        return str(value.get("xml:lang") or value.get("lang") or default)
    return default


def _is_skipped(text: str, cfg: Dict[str, Any]) -> bool:
    """True for empty or configured placeholder values (unknown, Neirasyta, ...)."""
    folded = text.strip().casefold()
    if not folded:
        return True
    skip = {str(item).strip().casefold() for item in (cfg.get("skip_values") or [])}
    return folded in skip


def _values_of(raw: Any, spec: Dict[str, Any], cfg: Dict[str, Any]) -> List[str]:
    """Split and filter the values of one EdmData cell according to its field spec."""
    pieces: List[str] = []
    items = raw if isinstance(raw, (list, tuple)) else [raw]
    separator = str(spec.get("split") or "")
    for item in items:
        text = _plain(item)
        if not text:
            continue
        if separator and spec.get("kind") == "list":
            pieces.extend(part.strip() for part in text.split(separator))
        else:
            pieces.append(text)
    seen = set()
    result: List[str] = []
    for piece in pieces:
        if _is_skipped(piece, cfg) or piece.casefold() in seen:
            continue
        seen.add(piece.casefold())
        result.append(piece)
    return result


def _uri_part(record_id: str) -> str:
    """Record id made safe for a URI."""
    return re.sub(r"[^A-Za-z0-9._~-]+", "-", str(record_id or "").strip()).strip("-") or "record"


def _render_uri(template: str, part: str) -> str:
    """Fill {gek_id} / {id} in a persistent URI template with the URI-safe record id (DEC-054)."""
    return template.replace("{gek_id}", part).replace("{id}", part)


# -----------------------------------------------------------------------------
# Record -> ExportItem
# -----------------------------------------------------------------------------

def build_item(record: Dict[str, Any], cfg: Dict[str, Any]) -> Optional[ExportItem]:
    """Map one Dossier record onto an ExportItem. Returns None when it has no EDM data."""
    try:
        museum = record.get("museum_output") if isinstance(record.get("museum_output"), dict) else {}
        edm = museum.get("edm_data") if isinstance(museum.get("edm_data"), dict) else {}
        if not edm:
            return None
        record_id = str(record.get("record_id") or edm.get("dc:identifier") or "").strip()
        part = _uri_part(record_id)
        language = str(cfg.get("default_language") or "lit")
        cleanup = cfg.get("_cleanup") or {}
        cho: List[ExportProperty] = []
        for spec in cfg.get("cho_fields") or []:
            name = str(spec.get("edm") or "").strip()
            if not name:
                continue
            raw = edm.get(name)
            if spec.get("clean") == "public_description":
                text = text_rules.public_description(_plain(raw), cleanup)
                values = [] if _is_skipped(text, cfg) else [text]
            else:
                values = _values_of(raw, spec, cfg)
            if not values:
                continue
            lang = _lang_of(raw, language) if spec.get("kind") == "lang" else None
            cho.append(ExportProperty(name=name, values=values, lang=lang))

        # edm:type: keep a valid value from the record, otherwise the configured default.
        valid = {str(item).upper() for item in (cfg.get("valid_edm_types") or [])}
        edm_type = _plain(edm.get("edm:type")).upper()
        if edm_type not in valid:
            edm_type = str(cfg.get("default_edm_type") or "").upper()
        if edm_type:
            cho.append(ExportProperty(name="edm:type", values=[edm_type]))

        aggregation: List[ExportProperty] = []
        provider = str(cfg.get("data_provider") or _plain(edm.get("edm:dataProvider")) or "").strip()
        if provider:
            aggregation.append(ExportProperty(name="edm:dataProvider", values=[provider]))
        rights = _plain(edm.get("edm:rights")) or str(cfg.get("default_rights") or "")
        if rights:
            aggregation.append(ExportProperty(name="edm:rights", values=[rights], is_uri=True))
        for spec in cfg.get("aggregation_fields") or []:
            name = str(spec.get("edm") or "").strip()
            values = _values_of(edm.get(name), spec, cfg) if name else []
            if values:
                aggregation.append(
                    ExportProperty(name=name, values=values, is_uri=spec.get("kind") == "uri")
                )

        return ExportItem(
            record_id=record_id,
            cho_uri=_render_uri(
                str(cfg.get("edm_id_uri_template") or cfg.get("cho_uri_template") or "urn:mcc:cho:{id}"),
                part,
            ),
            aggregation_uri=_render_uri(
                str(
                    cfg.get("edm_aggregation_uri_template")
                    or cfg.get("aggregation_uri_template")
                    or "urn:mcc:aggregation:{id}"
                ),
                part,
            ),
            cho=cho,
            aggregation=aggregation,
        )
    except Exception:
        logger.exception("EDM export: record %s skipped", record.get("record_id") if isinstance(record, dict) else "")
        return None


def build_items(records: Optional[Iterable[Dict[str, Any]]], cfg: Dict[str, Any]) -> List[ExportItem]:
    """All exportable records as ExportItem objects, in input order."""
    items: List[ExportItem] = []
    for record in records or []:
        if not isinstance(record, dict):
            continue
        item = build_item(record, cfg)
        if item is not None:
            items.append(item)
    return items


# -----------------------------------------------------------------------------
# Serializers
# -----------------------------------------------------------------------------

def _jsonld_value(prop: ExportProperty, value: str) -> Any:
    """One JSON-LD value node for a property value."""
    if prop.is_uri:
        return {"@id": value}
    if prop.lang:
        return {"@language": prop.lang, "@value": value}
    return value


def _jsonld_node(uri: str, rdf_type: str, props: List[ExportProperty], extra: Dict[str, Any]) -> Dict[str, Any]:
    """JSON-LD node object for a resource."""
    node: Dict[str, Any] = {"@id": uri, "@type": rdf_type}
    node.update(extra)
    for prop in props:
        nodes = [_jsonld_value(prop, value) for value in prop.values]
        node[prop.name] = nodes[0] if len(nodes) == 1 else nodes
    return node


def build_jsonld(items: List[ExportItem], cfg: Dict[str, Any]) -> Dict[str, Any]:
    """JSON-LD document: @context from config namespaces, one CHO + one Aggregation per item."""
    graph: List[Dict[str, Any]] = []
    for item in items:
        graph.append(_jsonld_node(item.cho_uri, "edm:ProvidedCHO", item.cho, {}))
        graph.append(
            _jsonld_node(
                item.aggregation_uri,
                "ore:Aggregation",
                item.aggregation,
                {"edm:aggregatedCHO": {"@id": item.cho_uri}},
            )
        )
    return {"@context": dict(cfg.get("namespaces") or {}), "@graph": graph}


def _qname(name: str, namespaces: Dict[str, str]) -> str:
    """'dc:title' -> '{namespace}title' for ElementTree."""
    prefix, _, local = name.partition(":")
    uri = namespaces.get(prefix)
    if not uri or not local:
        raise ValueError("Unknown namespace prefix in property name: " + name)
    return "{" + uri + "}" + local


def build_rdfxml(items: List[ExportItem], cfg: Dict[str, Any]) -> bytes:
    """RDF/XML (UTF-8) with edm:ProvidedCHO and ore:Aggregation per item."""
    namespaces = dict(cfg.get("namespaces") or {})
    for prefix, uri in namespaces.items():
        ET.register_namespace(prefix, uri)
    rdf_about = _qname("rdf:about", namespaces)
    rdf_resource = _qname("rdf:resource", namespaces)
    root = ET.Element(_qname("rdf:RDF", namespaces))

    def _append(parent: ET.Element, prop: ExportProperty) -> None:
        for value in prop.values:
            child = ET.SubElement(parent, _qname(prop.name, namespaces))
            if prop.is_uri:
                child.set(rdf_resource, value)
                continue
            child.text = value
            if prop.lang:
                child.set("{" + XML_NS + "}lang", prop.lang)

    for item in items:
        cho = ET.SubElement(root, _qname("edm:ProvidedCHO", namespaces))
        cho.set(rdf_about, item.cho_uri)
        for prop in item.cho:
            _append(cho, prop)
        aggregation = ET.SubElement(root, _qname("ore:Aggregation", namespaces))
        aggregation.set(rdf_about, item.aggregation_uri)
        link = ET.SubElement(aggregation, _qname("edm:aggregatedCHO", namespaces))
        link.set(rdf_resource, item.cho_uri)
        for prop in item.aggregation:
            _append(aggregation, prop)

    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


# -----------------------------------------------------------------------------
# Public entry points
# -----------------------------------------------------------------------------

def render_exports(
    records: Optional[Iterable[Dict[str, Any]]], cfg: Optional[Dict[str, Any]] = None
) -> Dict[str, bytes]:
    """Render both files in memory. Keys are the configured filenames."""
    cfg = cfg if isinstance(cfg, dict) and cfg else load_export_config()
    items = build_items(records, cfg)
    json_name = str(cfg.get("json_filename") or "export_edm.json")
    xml_name = str(cfg.get("xml_filename") or "export_edm.xml")
    jsonld = json.dumps(build_jsonld(items, cfg), indent=2, ensure_ascii=False).encode("utf-8")
    return {json_name: jsonld, xml_name: build_rdfxml(items, cfg)}


def export_edm_files(
    records: Optional[Iterable[Dict[str, Any]]],
    output_dir: Optional[Path] = None,
    cfg: Optional[Dict[str, Any]] = None,
) -> Dict[str, str]:
    """Write export_edm.json and export_edm.xml. Returns {} when disabled or on error.

    output_dir defaults to EDM_EXPORT.export_dir. Never raises: the caller is an
    additive step of the final export and must not break MCC_EDM / MCC_LIMIS.
    """
    try:
        cfg = cfg if isinstance(cfg, dict) and cfg else load_export_config()
        if not cfg or cfg.get("enabled", True) is False:
            return {}
        target = Path(output_dir) if output_dir else None
        if target is None:
            from modules.core.path_resolver import resolve_path

            target = resolve_path(str(cfg.get("export_dir") or "data/output"))
        target.mkdir(parents=True, exist_ok=True)
        rendered = render_exports(records, cfg)
        written: Dict[str, str] = {}
        for name, payload in rendered.items():
            (target / name).write_bytes(payload)
            written[name] = str(target / name)
        logger.info("[SAVE] EDM JSON-LD / RDF-XML: %s", ", ".join(rendered))
        return written
    except Exception:
        logger.exception("EDM JSON-LD / RDF-XML export failed")
        return {}
