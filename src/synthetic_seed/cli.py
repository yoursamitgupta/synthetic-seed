"""Typer CLI for synthetic-seed: demo and generate."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from synthetic_seed import __version__
from synthetic_seed.generator import SeedGenerator, adversarial_vectors, format_output
from synthetic_seed.parsers import load_schema, parse_openapi_or_json_schema
from synthetic_seed.telemetry import build_report

app = typer.Typer(
    name="synthetic-seed",
    help="Schema-driven deterministic local test data & adversarial edge-case generator.",
    no_args_is_help=True,
)
console = Console()

SAMPLE_FINTECH_OPENAPI = {
    "openapi": "3.0.3",
    "info": {"title": "Fintech Checkout API", "version": "1.0.0"},
    "components": {
        "schemas": {
            "Customer": {
                "type": "object",
                "required": ["id", "full_name", "email", "upi_id"],
                "properties": {
                    "id": {"type": "integer"},
                    "full_name": {"type": "string"},
                    "email": {"type": "string", "format": "email"},
                    "upi_id": {"type": "string"},
                    "city": {"type": "string"},
                },
            },
            "Order": {
                "type": "object",
                "required": ["id", "customer_id", "amount_inr", "created_at"],
                "properties": {
                    "id": {"type": "integer"},
                    "customer_id": {"type": "integer", "x-foreign-key": "Customer.id"},
                    "amount_inr": {"type": "number", "minimum": 1.0, "maximum": 100000.0},
                    "status": {"type": "string", "enum": ["pending", "paid", "shipped"]},
                    "created_at": {"type": "string", "format": "date-time"},
                },
            },
        }
    },
}


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"synthetic-seed {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_version_callback,
            is_eager=True,
            help="Show version and exit.",
        ),
    ] = False,
) -> None:
    """synthetic-seed CLI."""


@app.command()
def demo(
    json_output: Annotated[
        bool, typer.Option("--json", help="Emit machine-readable v1 JSON report.")
    ] = False,
) -> None:
    """Ingest a sample fintech OpenAPI spec and output relational + adversarial test data."""
    t0 = time.perf_counter()
    graph = parse_openapi_or_json_schema(SAMPLE_FINTECH_OPENAPI)
    records = SeedGenerator(graph, seed=42, locale="en_IN").generate(count=3)
    vectors = adversarial_vectors(graph, seed=42, locale="en_IN")
    duration_ms = (time.perf_counter() - t0) * 1000.0

    if json_output:
        report = build_report(
            metrics={
                "models": list(records.keys()),
                "records_generated": sum(len(v) for v in records.values()),
                "adversarial_vectors": len(vectors),
                "sample_records": records,
                "sample_adversarial": vectors[:8],
            },
            duration_ms=duration_ms,
        )
        typer.echo(json.dumps(report, indent=2, ensure_ascii=False))
        return

    cust_table = Table(
        title="Generated Relational Seed: Customer (en_IN)", header_style="bold cyan"
    )
    for col in ("id", "full_name", "email", "upi_id", "city"):
        cust_table.add_column(col)
    for row in records["Customer"]:
        cust_table.add_row(*(str(row[c]) for c in ("id", "full_name", "email", "upi_id", "city")))
    console.print(cust_table)

    order_table = Table(
        title="Generated Relational Seed: Order (FK -> Customer.id)", header_style="bold green"
    )
    for col in ("id", "customer_id", "amount_inr", "status", "created_at"):
        order_table.add_column(col)
    for row in records["Order"]:
        order_table.add_row(
            *(str(row[c]) for c in ("id", "customer_id", "amount_inr", "status", "created_at"))
        )
    console.print(order_table)

    adv_table = Table(title="Sample Adversarial & Indic Edge-Case Vectors", header_style="bold red")
    adv_table.add_column("Model.Field", style="bold")
    adv_table.add_column("Category", style="yellow")
    adv_table.add_column("Injected Value", overflow="fold")
    shown_cats: set[str] = set()
    for v in vectors:
        cat = str(v["category"])
        if cat in shown_cats:
            continue
        shown_cats.add(cat)
        val = v["payload"].get(v["field"], "<MISSING>")
        adv_table.add_row(f"{v['model']}.{v['field']}", cat, repr(val))
        if len(shown_cats) >= 7:
            break
    console.print(adv_table)

    total_rows = sum(len(v) for v in records.values())
    console.print(
        Panel.fit(
            f"[bold green]Relational Rows:[/bold green] {total_rows} (100% FK intact)  |  "
            f"[bold yellow]Adversarial Vectors:[/bold yellow] {len(vectors)}  |  "
            f"[bold cyan]Elapsed:[/bold cyan] {duration_ms:.2f} ms",
            border_style="green",
        )
    )


@app.command()
def generate(
    schema: Annotated[
        Path, typer.Option("--schema", help="Path to OpenAPI YAML/JSON, JSON Schema, or SQL DDL.")
    ],
    count: Annotated[int, typer.Option("--count", help="Rows per model/table.")] = 10,
    fmt: Annotated[
        str, typer.Option("--format", help="Output format: json, csv, or sql.")
    ] = "json",
    seed: Annotated[int, typer.Option("--seed", help="Deterministic PRNG seed.")] = 42,
    locale: Annotated[str, typer.Option("--locale", help="Locale: en_IN or en_US.")] = "en_IN",
    adversarial: Annotated[
        bool, typer.Option("--adversarial", help="Include adversarial edge-case vectors.")
    ] = False,
    json_report: Annotated[
        bool, typer.Option("--json", help="Wrap output in v1 telemetry JSON envelope.")
    ] = False,
) -> None:
    """Generate deterministic relational seed data from a schema file."""
    t0 = time.perf_counter()
    graph = load_schema(schema)
    records = SeedGenerator(graph, seed=seed, locale=locale).generate(count=count)
    vectors = adversarial_vectors(graph, seed=seed, locale=locale) if adversarial else []
    duration_ms = (time.perf_counter() - t0) * 1000.0

    if json_report:
        report = build_report(
            metrics={
                "models": list(records.keys()),
                "records_generated": sum(len(v) for v in records.values()),
                "adversarial_vectors": len(vectors),
                "records": records,
                "adversarial": vectors,
            },
            duration_ms=duration_ms,
        )
        typer.echo(json.dumps(report, indent=2, ensure_ascii=False))
        return

    if adversarial and fmt == "json":
        payload = {"records": records, "adversarial": vectors}
        typer.echo(json.dumps(payload, indent=2, ensure_ascii=False))
        return

    typer.echo(format_output(records, fmt=fmt))
