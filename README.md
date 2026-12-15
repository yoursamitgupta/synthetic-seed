# synthetic-seed

**Schema-Driven Deterministic Local Test Data & Adversarial Edge-Case Generator.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](pyproject.toml)

Stop hand-crafting brittle `test_users.json` fixtures—or worse, dumping anonymized-ish production data onto developer laptops—just to watch CI pass on happy paths and explode in prod on a null field or an Indic Unicode name.

## The Problem

Writing realistic relational test data is tedious, so teams cut corners: three hardcoded rows, broken foreign keys, zero boundary values, and ASCII-only strings. Then production sends a `0.00` amount, a malformed ISO timestamp, a SQLi payload in a search box, or a Devanagari customer name, and your API falls over.

Asking an LLM to generate fixtures on the fly is slow, non-deterministic across CI runs, and sends your internal schemas over the wire.

`synthetic-seed` parses your **OpenAPI / Swagger YAML/JSON, JSON Schema, SQL DDL, or Pydantic models** locally and deterministically to emit:
- **100% referentially intact relational datasets** in JSON, CSV, or SQL `INSERT` (parent rows always generated before child foreign keys).
- **Adversarial & Localization Edge-Case Suites** (SQLi, XSS, null/empty traps, boundary numbers, malformed dates, and Hindi/Indic Unicode).
- **Zero-egress, seed-locked reproducibility** (`--seed 42` gives the exact same output on your laptop and in GitHub Actions).

## Benchmarks

Measured locally with `python benchmarks/bench_seed.py` (30 iterations per size, Python 3.12 on Apple Silicon):

| Rows / Model | Total Relational Rows | Adversarial Vectors | Generate Median (ms) | Adversarial Median (ms) |
| ---: | ---: | ---: | ---: | ---: |
| 10 | 20 | 52 | 0.040 | 0.019 |
| 100 | 200 | 52 | 0.345 | 0.019 |
| 500 | 1000 | 52 | 1.700 | 0.020 |

## 60-Second Quickstart

```bash
pip install synthetic-seed
synthetic-seed demo
```

`demo` ingests a built-in fintech OpenAPI spec (`Customer` + `Order` with `x-foreign-key: Customer.id`), prints referentially intact `en_IN` relational rows, and lists sample adversarial vectors.

Generate relational + adversarial payloads from your own schema:

```bash
synthetic-seed generate \
  --schema openapi.yaml \
  --count 25 \
  --format json \
  --locale en_IN \
  --adversarial \
  --seed 42
```

Supported output formats: `--format json`, `--format csv`, or `--format sql`. Pass `--json` to wrap results in a machine-readable telemetry envelope.

### Built-In Pytest Fixture

`synthetic-seed` registers a `pytest11` plugin automatically—no boilerplate fixtures required:

```python
def test_checkout_edge_cases(synthetic_seed_data):
    bundle = synthetic_seed_data("openapi.yaml", count=10, locale="en_IN")
    assert len(bundle["records"]["Order"]) == 10
    assert len(bundle["adversarial"]) > 0
```

## How It Works

1. **Unified `SchemaGraph` Parser:** Normalizes OpenAPI YAML/JSON, JSON Schema, SQL DDL, and Pydantic models into a single typed graph.
2. **Topological FK Ordering:** Sorts models parent-first so every generated child foreign key points to a real parent primary key.
3. **Deterministic PRNG (`random.Random(seed)`):** Produces locale-aware (`en_IN`, `en_US`) records and adversarial mutation vectors in single-digit milliseconds with zero network calls.

## Governance & Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — System flow & deterministic boundaries
- [SECURITY.md](SECURITY.md) — Security policy & Zero-Egress guarantee
- [CONTRIBUTING.md](CONTRIBUTING.md) — How to contribute
- [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) — Community standards
- [docs/LAUNCH_BLOG_DRAFT.md](docs/LAUNCH_BLOG_DRAFT.md) — Background & launch notes
- [LICENSE](LICENSE) — MIT License
