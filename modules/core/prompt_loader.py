# Copyright (c) 2026 Metadata Command Center (MCC). All rights reserved.
# Proprietary and confidential. Use, copying or distribution without written permission is prohibited. See NOTICE.
# MCC-PROMPT-LOADER-v1.0
# Standartinė biblioteka tik – jokių išorinių paketų.
import json
import logging
from pathlib import Path

# Sukuriame logerį su modulio pavadinimu.
logger = logging.getLogger(__name__)

# Nustatome pagrindinį projekto katalogą pagal šio failo vietą.
BASE_DIR = Path(__file__).resolve().parent.parent.parent
CONFIG_DIR = BASE_DIR / "config"


def load_json_config(name: str) -> dict:
    """
    Įkelia JSON konfigūracijos failą iš config/ aplanko.
    Grąžina tuščią žodyną, jei failas neegzistuoja arba yra sugadintas.
    """
    path = CONFIG_DIR / f"{name}.json"
    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
        logger.info("Sėkmingai įkeltas konfigas: %s", path)
        return data
    except FileNotFoundError:
        logger.error("Konfiguracijos failas nerastas: %s", path)
        return {}
    except json.JSONDecodeError as exc:
        logger.error("Neteisingas JSON faile %s: %s", path, exc)
        return {}
    except Exception as exc:
        logger.exception("Neplanuota klaida įkeliant %s: %s", path, exc)
        return {}


# Įkeliame promptus ir kintamuosius programos paleidimo metu.
PROMPTS = load_json_config("prompts")
VARIABLES = load_json_config("variables")


def get_prompt(key: str, **kwargs) -> str:
    """
    Grąžina prompto šabloną pagal raktą, pakeisdamas {} vietos rezervus.
    """
    try:
        template = PROMPTS.get(key, "")
        if not template:
            logger.warning("Promptas '%s' nerastas.", key)
            return ""
        return template.format(**kwargs)
    except KeyError as exc:
        logger.error("Prompte '%s' trūksta kintamojo: %s", key, exc)
        return ""
    except Exception as exc:
        logger.exception("Klaida formuojant promptą '%s': %s", key, exc)
        return ""


PROMPTS_DIR = BASE_DIR / "prompts"


def load_prompt_file(name: str, version: str = "v1") -> str:
    """Read prompts/<name>.<version>.txt exactly as stored (DEC-055).

    Raises FileNotFoundError when the file is missing: a missing prompt is a
    packaging error and must not silently send an empty prompt to a model.
    """
    path = PROMPTS_DIR / f"{name}.{version}.txt"
    try:
        # newline="" keeps the stored text byte-for-byte (no CRLF translation).
        with open(path, "r", encoding="utf-8", newline="") as handle:
            return handle.read()
    except FileNotFoundError:
        logger.error("Prompto failas nerastas: %s", path)
        raise


def render_prompt_file(name: str, version: str = "v1", **values) -> str:
    """Load a versioned prompt file and replace <<KEY>> placeholders with the given values.

    Only the supplied keys are replaced, so JSON braces and quotes in the prompt are
    never touched. A placeholder left unreplaced is logged as a warning.
    """
    text = load_prompt_file(name, version)
    for key, value in values.items():
        text = text.replace(f"<<{key}>>", str(value))
    if "<<" in text and ">>" in text:
        logger.warning("Prompte '%s' liko neužpildytų <<...>> vietų.", name)
    return text


def get_variable(key: str, default=None):
    """
    Grąžina sisteminio kintamojo reikšmę arba numatytąją reikšmę.
    """
    try:
        return VARIABLES.get(key, default)
    except Exception as exc:
        logger.exception("Klaida nuskaitant kintamąjį '%s': %s", key, exc)
        return default
    