# Copyright (c) 2026 Metadata Command Center (MCC). All rights reserved.
# Proprietary and confidential. Use, copying or distribution without written permission is prohibited. See NOTICE.
# modules/core/path_resolver.py
# v1.0.0 (2026-02-07)
import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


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
