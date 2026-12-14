"""Deterministic relational dataset generator and adversarial edge-case suite."""

from __future__ import annotations

import csv
import io
import json
import random
import uuid
from typing import Any

from synthetic_seed.parsers import FieldSpec, ModelSpec, SchemaGraph

_LOCALES: dict[str, dict[str, tuple[str, ...]]] = {
    "en_IN": {
        "first_names": ("Aarav", "Priya", "Rohan", "Ananya", "Vikram", "Neha", "Karthik", "Meera"),
        "last_names": ("Sharma", "Patel", "Iyer", "Verma", "Nair", "Gupta", "Reddy", "Kulkarni"),
        "cities": ("Bengaluru", "Mumbai", "Hyderabad", "Pune", "Chennai", "Gurugram"),
        "upi_handles": ("okicici", "oksbi", "okaxis", "okhdfcbank", "ybl"),
        "phone_prefix": ("+91-98", "+91-97", "+91-99", "+91-80"),
        "currency": ("INR",),
    },
    "en_US": {
        "first_names": ("Liam", "Emma", "Noah", "Olivia", "Ethan", "Sophia", "Lucas", "Mia"),
        "last_names": ("Miller", "Davis", "Wilson", "Taylor", "Anderson", "Thomas", "Moore"),
        "cities": ("San Francisco", "New York", "Austin", "Seattle", "Boston"),
        "upi_handles": ("example.com",),
        "phone_prefix": ("+1-415-", "+1-212-", "+1-512-", "+1-206-"),
        "currency": ("USD",),
    },
}

_ADVERSARIAL_STRINGS: tuple[tuple[str, str], ...] = (
    ("sqli_tautology", "' OR 1=1 --"),
    ("xss_script", "<script>alert(1)</script>"),
    ("empty_string", ""),
    ("whitespace_only", "   \t\n  "),
    ("unicode_indic_hindi", "राजेश कुमार — मुंबई 400001 🙏"),
    ("long_overflow", "A" * 512),
)


class SeedGenerator:
    """Generates referentially intact relational records from a SchemaGraph."""

    def __init__(self, graph: SchemaGraph, *, seed: int = 42, locale: str = "en_IN") -> None:
        self.graph = graph
        self.seed = seed
        self.locale = locale if locale in _LOCALES else "en_IN"
        self._rng = random.Random(seed)
        self._loc = _LOCALES[self.locale]

    def _gen_string(self, field: FieldSpec, idx: int) -> str:
        name = field.name.lower()
        if field.enum:
            return str(self._rng.choice(field.enum))
        if "upi" in name:
            fn = self._rng.choice(self._loc["first_names"]).lower()
            handle = self._rng.choice(self._loc["upi_handles"])
            return f"{fn}.{idx}@{handle}"
        if field.fmt == "uuid" or name == "id" or name.endswith("_id"):
            return str(uuid.UUID(int=self._rng.getrandbits(128), version=4))
        if field.fmt == "email" or "email" in name:
            fn = self._rng.choice(self._loc["first_names"]).lower()
            ln = self._rng.choice(self._loc["last_names"]).lower()
            domain = "example.in" if self.locale == "en_IN" else "example.com"
            return f"{fn}.{ln}{idx}@{domain}"
        if "phone" in name or "mobile" in name:
            prefix = self._rng.choice(self._loc["phone_prefix"])
            suffix = "".join(str(self._rng.randint(0, 9)) for _ in range(8))
            return f"{prefix}{suffix}"
        if "name" in name:
            return (
                f"{self._rng.choice(self._loc['first_names'])} "
                f"{self._rng.choice(self._loc['last_names'])}"
            )
        if "city" in name:
            return self._rng.choice(self._loc["cities"])
        if "currency" in name:
            return self._rng.choice(self._loc["currency"])
        if field.fmt in ("date-time", "datetime"):
            day = self._rng.randint(1, 28)
            return f"2026-11-{day:02d}T10:30:00Z"
        if field.fmt == "date":
            day = self._rng.randint(1, 28)
            return f"2026-11-{day:02d}"
        if "status" in name:
            return self._rng.choice(("pending", "paid", "shipped"))
        return f"{field.name}_{idx}"

    def _gen_value(self, field: FieldSpec, idx: int, pool: dict[str, list[dict[str, Any]]]) -> Any:
        if field.foreign_key is not None:
            target_model, target_col = field.foreign_key
            parent_rows = pool.get(target_model, [])
            if parent_rows:
                chosen = self._rng.choice(parent_rows)
                if target_col in chosen:
                    return chosen[target_col]

        if field.enum:
            return self._rng.choice(field.enum)

        ftype = field.field_type
        if ftype == "integer":
            lo = int(field.minimum) if field.minimum is not None else 1
            hi = int(field.maximum) if field.maximum is not None else 1000
            return idx if field.primary_key else self._rng.randint(lo, max(lo, hi))
        if ftype == "number":
            lo = float(field.minimum) if field.minimum is not None else 10.0
            hi = float(field.maximum) if field.maximum is not None else 9999.0
            return round(self._rng.uniform(lo, max(lo, hi)), 2)
        if ftype == "boolean":
            return self._rng.choice((True, False))
        if ftype == "array":
            return [f"item_{idx}_1", f"item_{idx}_2"]
        if ftype == "object":
            return {"source": "synthetic-seed", "seq": idx}
        return self._gen_string(field, idx)

    def generate(self, count: int = 10) -> dict[str, list[dict[str, Any]]]:
        """Generate `count` referentially intact rows per model in topological order."""
        pool: dict[str, list[dict[str, Any]]] = {}
        for model_name in self.graph.topological_order():
            model = self.graph.models[model_name]
            rows: list[dict[str, Any]] = []
            for idx in range(1, count + 1):
                row = {f.name: self._gen_value(f, idx, pool) for f in model.fields}
                rows.append(row)
            pool[model_name] = rows
        return pool


def format_output(data: dict[str, list[dict[str, Any]]], fmt: str = "json") -> str:
    """Render generated relational data as JSON, CSV, or SQL INSERT statements."""
    if fmt == "json":
        return json.dumps(data, indent=2, ensure_ascii=False)

    if fmt == "csv":
        chunks: list[str] = []
        for model_name, rows in data.items():
            if not rows:
                continue
            buf = io.StringIO()
            writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
            chunks.append(f"# {model_name}\n{buf.getvalue().strip()}")
        return "\n\n".join(chunks)

    if fmt == "sql":
        stmts: list[str] = []
        for model_name, rows in data.items():
            for row in rows:
                cols = ", ".join(row.keys())
                vals: list[str] = []
                for v in row.values():
                    if v is None:
                        vals.append("NULL")
                    elif isinstance(v, bool):
                        vals.append("TRUE" if v else "FALSE")
                    elif isinstance(v, (int, float)):
                        vals.append(str(v))
                    else:
                        escaped = str(v).replace("'", "''")
                        vals.append(f"'{escaped}'")
                stmts.append(f"INSERT INTO {model_name} ({cols}) VALUES ({', '.join(vals)});")
        return "\n".join(stmts)

    raise ValueError(f"Unsupported format '{fmt}'; expected json, csv, or sql")


def _adversarial_for_model(model: ModelSpec, base_record: dict[str, Any]) -> list[dict[str, Any]]:
    vectors: list[dict[str, Any]] = []
    for f in model.fields:
        if f.primary_key:
            continue
        if f.required:
            missing = dict(base_record)
            missing.pop(f.name, None)
            vectors.append(
                {
                    "model": model.name,
                    "field": f.name,
                    "category": "missing_required",
                    "payload": missing,
                }
            )
            null_case = dict(base_record)
            null_case[f.name] = None
            vectors.append(
                {
                    "model": model.name,
                    "field": f.name,
                    "category": "null_trap",
                    "payload": null_case,
                }
            )

        if f.field_type == "string":
            if f.fmt in ("date", "date-time", "datetime"):
                for cat, bad_date in (
                    ("malformed_date_feb30", "2026-02-30"),
                    ("malformed_date_text", "not-a-date"),
                ):
                    mutated = dict(base_record)
                    mutated[f.name] = bad_date
                    vectors.append(
                        {"model": model.name, "field": f.name, "category": cat, "payload": mutated}
                    )
            else:
                for cat, val in _ADVERSARIAL_STRINGS:
                    mutated = dict(base_record)
                    mutated[f.name] = val
                    vectors.append(
                        {"model": model.name, "field": f.name, "category": cat, "payload": mutated}
                    )
        elif f.field_type in ("integer", "number"):
            boundary_vals: list[tuple[str, Any]] = [
                ("zero", 0),
                ("negative", -1),
                ("type_confusion_str", "not-a-number"),
            ]
            if f.minimum is not None:
                boundary_vals.append(("below_minimum", f.minimum - 1))
            if f.maximum is not None:
                boundary_vals.append(("above_maximum", f.maximum + 1))
            for cat, val in boundary_vals:
                mutated = dict(base_record)
                mutated[f.name] = val
                vectors.append(
                    {"model": model.name, "field": f.name, "category": cat, "payload": mutated}
                )
    return vectors


def adversarial_vectors(
    graph: SchemaGraph, *, seed: int = 42, locale: str = "en_IN"
) -> list[dict[str, Any]]:
    """Generate targeted adversarial, boundary, and Indic/Unicode edge-case payloads."""
    baseline = SeedGenerator(graph, seed=seed, locale=locale).generate(count=1)
    all_vectors: list[dict[str, Any]] = []
    for model_name in graph.topological_order():
        rows = baseline.get(model_name, [])
        if not rows:
            continue
        all_vectors.extend(_adversarial_for_model(graph.models[model_name], rows[0]))
    return all_vectors
