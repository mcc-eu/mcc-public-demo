# MCC Public Demo

Reduced, history-free extract of the Metadata Command Center (MCC) platform. It contains
only what is needed to rebuild the public evaluation demo and to inspect the code behind it.

Live demo (access restricted to evaluators): https://metadatacenter.eu/demo/

## What the demo shows

- The three-participant rule: AI proposes, SCRIPT normalises with deterministic rules,
  HUMAN decides what neither could resolve. Results are shown as a traffic light
  (green, amber, red) and never by colour alone.
- A dataset passport. Its SHA-256 is recomputed in the visitor's browser.
- Exports: Europeana EDM (JSON-LD, RDF/XML), Darwin Core Archive, final CSV.
  LIDO and MARC21 are roadmap items and are not generated.
- Three synthetic datasets: historical manuscript, biodiversity (Excel fusion), enterprise audit.
- Interface languages: English and Lithuanian. Target: WCAG 2.1 AA.

The AI step and the reviewer decisions in the demo are precomputed fixtures. The demo has no
backend, calls no model and no external service, and uploads nothing.

## Rebuild

Requires Python 3.10+ and `pydantic>=2`.

    pip install -r requirements.txt
    python tools/build_demo_presets.py --site build

The upload folder is `build/demo`. It contains `MANIFEST.sha256` with the SHA-256 of every file.
The build is deterministic: no clock, no network.

## Tests

    python -m unittest discover tests -v

## Repository layout

- `modules/` : exporters (EDM, Darwin Core), text rules, data quality engine.
- `tools/build_demo_presets.py` : offline preset and site builder.
- `config/` : rule and export configuration (institution-neutral).
- `data/demo_presets/src/` : synthetic source data (CC BY 4.0).
- `demo_site/` : static page (HTML, CSS, one JavaScript file, `.htaccess` template).
- `tests/` : unittest suites.

## Data and licensing

All data in this repository is synthetic. Personal codes in the audit dataset are
deliberately invalid (checksum fails). Synthetic data and generated demo outputs: CC BY 4.0.
Source code: all rights reserved, for evaluation purposes only (see `NOTICE`). No licence to the
code is granted by access to this repository. Partner: VšĮ "3D Vilnius" (Vilnius, Lithuania), trial-project and cultural-heritage testing
partner. Contact for projects and cooperation: info@metadatacenter.eu
