# synthetic-seed

**Schema-Driven Deterministic Local Test Data & Adversarial Edge-Case Generator.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](pyproject.toml)

`synthetic-seed` parses OpenAPI / Swagger YAML/JSON, JSON Schema, SQL DDL, or Pydantic models deterministically to generate **referentially intact relational datasets** (JSON, CSV, SQL `INSERT`) plus **Adversarial & Localization Edge-Case Suites** (SQLi, XSS, null/empty traps, boundary numbers, malformed dates, Hindi/Indic Unicode).

## 60-Second Quickstart

```bash
pip install synthetic-seed
synthetic-seed demo
```

Generate relational + adversarial payloads from your own schema:

```bash
synthetic-seed generate --schema openapi.yaml --count 25 --format json --adversarial --seed 42
```

## Pytest Fixture

`synthetic-seed` registers a `pytest11` plugin automatically:

```python
def test_checkout_edge_cases(synthetic_seed_data):
    bundle = synthetic_seed_data("openapi.yaml", count=10, locale="en_IN")
    assert len(bundle["records"]["Order"]) == 10
    assert len(bundle["adversarial"]) > 0
```

## Benchmarks

Measured locally with `python benchmarks/bench_seed.py` (30 iterations per size, Python 3.12 on Apple Silicon):

| Rows / Model | Total Relational Rows | Adversarial Vectors | Generate Median (ms) | Adversarial Median (ms) |
| ---: | ---: | ---: | ---: | ---: |
| 10 | 20 | 52 | 0.040 | 0.019 |
| 100 | 200 | 52 | 0.345 | 0.019 |
| 500 | 1000 | 52 | 1.700 | 0.020 |

## Governance & Security

- [Security Policy & Zero-Egress Guarantee](SECURITY.md)
- [Architecture Diagram](ARCHITECTURE.md)
- [Launch Blog Draft](docs/LAUNCH_BLOG_DRAFT.md)
- [MIT License](LICENSE)
