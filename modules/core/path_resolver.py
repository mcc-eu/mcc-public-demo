# Copyright (c) 2026 Metadata Command Center (MCC). All rights reserved.
# Proprietary and confidential. Use, copying or distribution without written permission is prohibited. See NOTICE.
# -----------------------------------------------------------------------------
# MCC Module: modules/core/path_resolver.py
# Version: 1.1.0
# Date: 2026-12-04
# Purpose: Project-root path resolution and (NEXT-036) the per-organization,
#          per-run output folders: data/output/<ORG>/<YYYY-MM-DD_HHMM>_<name>/.
#          Folder names, organizations and the manifest name come from
#          config/organizations.json, not from code.
# Changelog: 1.1.0 - NEXT-036: organizations.json loader, create_run_dir,
#            list_run_dirs, latest_run_dir, write/read_run_manifest (Pydantic v2).
#            1.0.0 - project root and resolve_path.
# -----------------------------------------------------------------------------
import json
import logging
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

ORGANIZATIONS_CONFIG = "config/organizations.json"


def get_project_root(markers=("config/system_settings.json", "manifest.json")) -> Path:
    """
    Apsibrėžia projekto šaknį pagal žymeklio failą.
    Jei neranda – grįžta prie srcripto tėvinio katalogo.
    """
    try:
        current = Path(__file__).resolve().parent
        for parent in [current] + list(current.parents):
            for marker in markers:
                candidate = parent / marker
                if candidate.exists():
                    logger.debug(f"Project root resolved: {parent}")
                    return parent
        # Fallback: du lygiai aukščiau nuo modules/core/
        root = Path(__file__).resolve().parents[2]
        logger.warning(f"Markers not found; fallback root: {root}")
        return root
    except Exception as e:
        logger.exception("Failed to resolve project root")
        raise RuntimeError("Cannot resolve project root") from e


def resolve_path(relative_path: str | Path) -> Path:
    """
    Grąžina absoliutų kelią nuo projekto šaknies.
    Jei jau absoliutus – palieka nepakeistą.
    """
    try:
        rel = Path(relative_path)
        if rel.is_absolute():
            return rel
        return get_project_root() / rel
    except Exception as e:
        logger.exception(f"Failed to resolve path: {relative_path}")
        raise


def load_system_settings() -> dict:
    """Įkelia config/system_settings.json iš projekto šaknies."""
    path = resolve_path("config/system_settings.json")
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.exception(f"Failed to load system settings from {path}")
        raise


# --- NEXT-036: organization / run folders --------------------------------------

class Organization(BaseModel):
    """One organization that owns a folder under the output root."""

    id: str
    dir: str
    label: str = ""
    aliases: List[str] = Field(default_factory=list)


class RunManifest(BaseModel):
    """Small description written next to every run (paleidimas.json).

    Kept free of passwords and personal data: only names, counts, versions."""

    organization: str
    test_name: str
    run_folder: str
    created: str
    profile: str = ""
    inputs: List[str] = Field(default_factory=list)
    counts: Dict[str, Any] = Field(default_factory=dict)
    versions: Dict[str, str] = Field(default_factory=dict)
    note: str = ""


def _load_organizations_config(config_path: Optional[Path] = None) -> Dict[str, Any]:
    """Read config/organizations.json. Returns {} (and logs) when unreadable."""
    path = Path(config_path) if config_path else resolve_path(ORGANIZATIONS_CONFIG)
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except Exception:
        logger.exception("organizations.json nenuskaitytas: %s", path)
        return {}


def load_organizations(config_path: Optional[Path] = None) -> Dict[str, Organization]:
    """Organizations from the config, keyed by lower-case id."""
    found: Dict[str, Organization] = {}
    try:
        for item in _load_organizations_config(config_path).get("organizations") or []:
            if not isinstance(item, dict):
                continue
            org = Organization(**item)
            found[org.id.strip().casefold()] = org
    except Exception:
        logger.exception("organizations.json turinys netinkamas")
    return found


def _output_root(output_root: Optional[Path], cfg: Dict[str, Any]) -> Path:
    """Output root: explicit argument (tests) or config output_root."""
    if output_root is not None:
        return Path(output_root)
    return resolve_path(str(cfg.get("output_root") or "data/output"))


def slugify_test_name(name: str, max_len: int = 40, default: str = "bandymas") -> str:
    """Short ASCII folder-safe test name: 'Pirmas bandymas, ėą' -> 'pirmas-bandymas-ea'."""
    try:
        text = unicodedata.normalize("NFKD", str(name or ""))
        text = "".join(ch for ch in text if not unicodedata.combining(ch))
        text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
        text = text[: max(1, int(max_len))].strip("-")
        return text or default
    except Exception:
        logger.exception("slugify_test_name failed")
        return default


def _ascii_tokens(text: str) -> List[str]:
    """Lower-case ASCII words of a text ('Lietuvos nacionalinis kulturos centras' -> words)."""
    plain = unicodedata.normalize("NFKD", str(text or ""))
    plain = "".join(ch for ch in plain if not unicodedata.combining(ch))
    return re.findall(r"[a-z0-9]+", plain.lower())


def match_organization(institution: str, config_path: Optional[Path] = None) -> str:
    """Organization id for the Pult institution text, or "" when nothing matches.

    An alias matches only as whole words, so a short alias never matches inside a longer word. The
    longest matching alias wins; ties go to the first organization in the config."""
    words = _ascii_tokens(institution)
    best_id, best_len = "", 0
    if not words:
        return ""
    for org in load_organizations(config_path).values():
        for alias in org.aliases:
            alias_words = _ascii_tokens(alias)
            size = len(alias_words)
            if not size or size > len(words):
                continue
            for start in range(len(words) - size + 1):
                if words[start:start + size] == alias_words:
                    candidate = sum(len(w) for w in alias_words)
                    if candidate > best_len:
                        best_id, best_len = org.id.strip().casefold(), candidate
                    break
    return best_id


def organization_dir(org_id: str, output_root: Optional[Path] = None,
                     config_path: Optional[Path] = None) -> Path:
    """data/output/<ORG>. An empty id means the unassigned folder from the config.
    Raises KeyError for a non-empty organization that is not in the config."""
    cfg = _load_organizations_config(config_path)
    orgs = load_organizations(config_path)
    key = str(org_id or "").strip().casefold()
    if not key:
        return _output_root(output_root, cfg) / str(cfg.get("unassigned_dir") or "_NEPRISKIRTA")
    if key not in orgs:
        raise KeyError(f"Nezinoma organizacija: {org_id!r}")
    return _output_root(output_root, cfg) / orgs[key].dir


def create_run_dir(org_id: str, test_name: str = "", output_root: Optional[Path] = None,
                   config_path: Optional[Path] = None,
                   now: Optional[datetime] = None) -> Path:
    """Create data/output/<ORG>/<stamp>_<slug>/ and return it.

    A second run in the same minute with the same name gets a -2, -3 ... suffix,
    so an existing run is never overwritten."""
    cfg = _load_organizations_config(config_path)
    run_cfg = cfg.get("run_folder") if isinstance(cfg.get("run_folder"), dict) else {}
    stamp = (now or datetime.now()).strftime(str(run_cfg.get("stamp_format") or "%Y-%m-%d_%H%M"))
    slug = slugify_test_name(
        test_name,
        int(run_cfg.get("name_max_len") or 40),
        str(run_cfg.get("default_test_name") or "bandymas"),
    )
    base = organization_dir(org_id, output_root, config_path)
    candidate = base / f"{stamp}_{slug}"
    counter = 2
    while candidate.exists():
        candidate = base / f"{stamp}_{slug}-{counter}"
        counter += 1
    candidate.mkdir(parents=True, exist_ok=False)
    logger.info("Sukurtas paleidimo aplankas: %s", candidate)
    return candidate


_RUN_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{4}_")


def list_run_dirs(org_id: str, output_root: Optional[Path] = None,
                  config_path: Optional[Path] = None) -> List[Path]:
    """Run folders of one organization, newest first. Other folders are ignored."""
    try:
        base = organization_dir(org_id, output_root, config_path)
        if not base.is_dir():
            return []
        runs = [p for p in base.iterdir() if p.is_dir() and _RUN_NAME.match(p.name)]
        return sorted(runs, key=lambda p: p.name, reverse=True)
    except KeyError:
        raise
    except Exception:
        logger.exception("list_run_dirs failed")
        return []


def latest_run_dir(org_id: str, output_root: Optional[Path] = None,
                   config_path: Optional[Path] = None) -> Optional[Path]:
    """Newest run folder of an organization, or None when it has no runs yet."""
    runs = list_run_dirs(org_id, output_root, config_path)
    return runs[0] if runs else None


def write_run_manifest(run_dir: Path, organization: str, test_name: str,
                       config_path: Optional[Path] = None, **fields: Any) -> Path:
    """Write paleidimas.json into a run folder and return its path."""
    cfg = _load_organizations_config(config_path)
    run_cfg = cfg.get("run_folder") if isinstance(cfg.get("run_folder"), dict) else {}
    name = str(run_cfg.get("manifest_file") or "paleidimas.json")
    manifest = RunManifest(
        organization=str(organization),
        test_name=str(test_name or ""),
        run_folder=Path(run_dir).name,
        created=datetime.now().isoformat(timespec="seconds"),
        **fields,
    )
    path = Path(run_dir) / name
    path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
    return path


def read_run_manifest(run_dir: Path, config_path: Optional[Path] = None) -> Optional[RunManifest]:
    """Read paleidimas.json of a run folder; None when missing or unreadable."""
    cfg = _load_organizations_config(config_path)
    run_cfg = cfg.get("run_folder") if isinstance(cfg.get("run_folder"), dict) else {}
    path = Path(run_dir) / str(run_cfg.get("manifest_file") or "paleidimas.json")
    try:
        return RunManifest.model_validate_json(path.read_text(encoding="utf-8"))
    except Exception:
        logger.warning("paleidimas.json nenuskaitytas: %s", path)
        return None
