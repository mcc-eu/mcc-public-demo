# Copyright (c) 2026 Metadata Command Center (MCC). All rights reserved.
# Proprietary and confidential. Use, copying or distribution without written permission is prohibited. See NOTICE.
# -----------------------------------------------------------------------------
# MCC Module: modules.metadata.data_quality_engine
# Version: 1.0.0
# Date: 2026-08-31
# Purpose: Europeana metadata tier evaluation engine.
# No AI prompts - purely deterministic rules.
# -----------------------------------------------------------------------------

import json
import logging
from pathlib import Path
from typing import Any, Dict, List

from pydantic import BaseModel

logger = logging.getLogger("mcc.metadata.data_quality_engine")

MODULE_VERSION = "1.0.0"


class MCCDataQualityEngine:
    """
    Vertina EDM įrašų kokybę pagal Europeana EDM tier logiką.
    """

    def __init__(self, config_path: str = "config/museum_quality_rules.json"):
        self.config_path = self._resolve_path(config_path)
        self.config = self._load_config()
        self.missing_values = self._build_missing_values_set()

        logger.info(f"[DataQualityEngine v{MODULE_VERSION}] inicializuotas")

    # -------------------------------------------------------------------------
    def _resolve_path(self, path: str) -> Path:
        """Nustato absoliutų kelią projekto šaknies atžvilgiu."""
        p = Path(path)
        if p.is_absolute():
            return p
        # modules/metadata/data_quality_engine.py -> project root = 3 lygiai aukščiau
        root = Path(__file__).resolve().parents[2]
        return root / path

    def _load_config(self) -> Dict[str, Any]:
        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            logger.warning(f"Konfigūracija nerasta: {self.config_path}. Naudojami numatyti nustatymai.")
            return {}
        except Exception as e:
            logger.error(f"Klaida įkeliant kokybės taisykles: {e}")
            raise

    def _build_missing_values_set(self) -> set:
        base = {"n/a", "na", "none", "unknown", ""}
        user_values = self.config.get("missing_values", [])
        base.update(str(v).lower().strip() for v in user_values if v is not None)
        return base

    # -------------------------------------------------------------------------
    def is_low_quality(self, value: Any) -> bool:
        """Patikrina, ar reikšmė yra tuščia / prastos kokybės."""
        if value is None:
            return True

        if isinstance(value, BaseModel):
            return self.is_low_quality(value.model_dump())

        if isinstance(value, dict):
            if "value" in value:
                return self.is_low_quality(value["value"])
            return len(value) == 0

        if isinstance(value, (list, tuple)):
            return len(value) == 0 or all(self.is_low_quality(v) for v in value)

        if isinstance(value, str):
            return value.strip().lower() in self.missing_values

        return False

    # -------------------------------------------------------------------------
    def get_value_by_path(self, data: Dict[str, Any], path: str) -> Any:
        """Ištraukia reikšmę pagal tašku atskirtą kelią (dc:title.value)."""
        try:
            current = data
            for part in path.split("."):
                if isinstance(current, dict):
                    current = current.get(part)
                else:
                    return None
            return current
        except Exception as e:
            logger.error(f"Klaida vertinant kelią '{path}': {e}")
            return None

    # -------------------------------------------------------------------------
    def evaluate_edm(self, edm_dict: Dict[str, Any]) -> Dict[str, Any]:
        """Pagrindinis vertinimo metodas."""
        try:
            critical = self.config.get("critical_edm_fields", [])
            tier3_required = self.config.get("required_for_tier3", [])
            tier4_required = self.config.get("required_for_tier4", [])
            content = self.config.get("content_fields", [])

            metadata_missing = [
                f for f in critical
                if self.is_low_quality(self.get_value_by_path(edm_dict, f))
            ]

            content_missing = [
                f for f in content
                if self.is_low_quality(self.get_value_by_path(edm_dict, f))
            ]

            total = len(critical) if critical else 1
            metadata_tier = self._compute_metadata_tier(len(metadata_missing), total)
            content_tier = self._compute_content_tier(content_missing)

            tier3_ok = all(
                not self.is_low_quality(self.get_value_by_path(edm_dict, f))
                for f in tier3_required
            )
            tier4_ok = tier3_ok and all(
                not self.is_low_quality(self.get_value_by_path(edm_dict, f))
                for f in tier4_required
            )

            if tier4_ok:
                status = "TIER_4"
            elif tier3_ok:
                status = "TIER_3"
            else:
                status = "NEEDS_IMPROVEMENT"

            overall = metadata_tier + content_tier
            max_score = 8

            return {
                "version": MODULE_VERSION,
                "metadata_tier": metadata_tier,
                "content_tier": content_tier,
                "overall_score": overall,
                "max_possible_score": max_score,
                "score_percentage": round((overall / max_score) * 100, 1) if max_score else 0,
                "metadata_missing": metadata_missing,
                "content_missing": content_missing,
                "tier_status": status,
                "health_label": self._health_label(status),
                "critical_total": total,
                "critical_filled": total - len(metadata_missing),
            }

        except Exception as e:
            logger.error(f"Klaida vertinant EDM kokybę: {e}")
            raise

    # -------------------------------------------------------------------------
    def _compute_metadata_tier(self, missing: int, total: int) -> int:
        if total == 0:
            return 0
        ratio = (total - missing) / total
        if ratio >= 0.9:
            return 4
        elif ratio >= 0.7:
            return 3
        elif ratio >= 0.5:
            return 2
        elif ratio > 0:
            return 1
        return 0

    def _compute_content_tier(self, missing: List[str]) -> int:
        if not missing:
            return 4
        if len(missing) == 1:
            return 3
        if len(missing) <= 2:
            return 2
        if len(missing) <= 3:
            return 1
        return 0

    def _health_label(self, status: str) -> str:
        return {
            "TIER_4": "Puiki būklė",
            "TIER_3": "Gera būklė",
            "NEEDS_IMPROVEMENT": "Reikia papildymo",
        }.get(status, "Nežinoma")
