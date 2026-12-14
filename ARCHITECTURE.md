# Architecture — `synthetic-seed`

## Overview

`synthetic-seed` parses OpenAPI YAML/JSON, JSON Schema, SQL DDL, or Pydantic models into a unified `SchemaGraph`, topologically orders models by foreign keys, and deterministically generates referentially intact records plus adversarial edge-case suites.

## System Flow

```mermaid
flowchart LR
    Inputs["OpenAPI / JSON Schema / SQL DDL / Pydantic"] --> Parser["Unified SchemaGraph Parser"]
    Parser --> Topo["Topological Sort (Parent -> Child FKs)"]
    Topo --> Gen["Deterministic SeedGenerator (PRNG + Locale)"]
    Topo --> Adv["Adversarial & Indic Edge-Case Generator"]
    Gen --> Out["JSON / CSV / SQL INSERT / Pytest Fixture"]
    Adv --> Out
```

## Deterministic vs. Probabilistic Boundaries

| Component | Boundary | Rationale |
| :--- | :--- | :--- |
| **Schema Parsing & FK Ordering** (`parsers.py`) | **100% Deterministic** | Guarantees parent rows exist before child foreign keys are sampled. |
| **Seed & Adversarial Generation** (`generator.py`) | **100% Deterministic** (`random.Random(seed)`) | Reproducible CI runs across developer laptops and GitHub Actions. |

## Latency Budget

- **Typical Multi-Table Seed + Adversarial Suite:** `< 10 ms` for 100–500 rows.
