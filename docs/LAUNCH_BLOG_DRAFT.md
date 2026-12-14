# Stop Copying Production Databases: Schema-Driven Relational & Adversarial Test Data in <1ms

## The Real Production Bottleneck

QA engineers and backend developers need realistic relational datasets and negative/edge-case payloads for API and Playwright tests—without copying sensitive production databases or maintaining brittle Faker scripts.

## Why Existing Approaches Fail

1. **Production DB dumps:** Violate DPDP/GDPR privacy rules and require heavy anonymization pipelines.
2. **Ad-hoc Faker scripts:** Break foreign-key referential integrity and rarely test SQLi, XSS, null traps, malformed dates, or Indic/Unicode strings systematically.

## The Deterministic Architecture: `synthetic-seed`

`synthetic-seed` is an MIT-licensed Python CLI and `pytest` plugin:

1. **Unified Schema Graph:** Parses OpenAPI YAML/JSON, JSON Schema, SQL DDL, or Pydantic models and topologically sorts tables by foreign keys.
2. **Deterministic Relational Seeds:** Generates 100% FK-intact JSON, CSV, or SQL `INSERT` datasets from a fixed seed (`--seed 42`).
3. **Adversarial & Localization Suite:** Automatically emits SQLi, XSS, null/empty, boundary number, malformed date, and Hindi/Indic Unicode test vectors.

## 60-Second Copy-Paste Quickstart

```bash
pip install synthetic-seed
synthetic-seed demo
```
