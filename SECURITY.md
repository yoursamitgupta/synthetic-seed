# Security Policy & Zero-Egress Guarantee

## Zero-Egress Guarantee

`synthetic-seed` is **100% local and deterministic**:

- **No Production Data Required:** Generates synthetic relational records purely from schema definitions (OpenAPI, JSON Schema, SQL DDL, Pydantic) without ever touching production databases.
- **No Telemetry or Outbound Calls:** `synthetic-seed` makes zero outbound network requests by default.

## Threat Model

| Threat Vector | Mitigation |
| :--- | :--- |
| Accidental execution of adversarial SQLi/XSS payloads | Adversarial payloads are generated strictly as inert JSON/dict test vectors for your test suite, never executed against a database by `synthetic-seed`. |
| SQL formatting injection in `--format sql` | String literals escape single quotes (`'` -> `''`) cleanly in generated `INSERT` statements. |

## Reporting a Vulnerability

Please email security reports privately to **32707843+yoursamitgupta@users.noreply.github.com** with reproduction details and `synthetic-seed --version`.
