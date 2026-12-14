"""CLI and pytest_plugin fixture tests for synthetic-seed."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from synthetic_seed.cli import app

runner = CliRunner()


def test_cli_version_and_demo_json() -> None:
    ver = runner.invoke(app, ["--version"])
    assert ver.exit_code == 0
    assert "synthetic-seed" in ver.stdout

    demo_res = runner.invoke(app, ["demo", "--json"])
    assert demo_res.exit_code == 0
    data = json.loads(demo_res.stdout)
    assert data["schema_version"] == "1.0"
    assert data["tool"] == "synthetic-seed"
    assert data["metrics"]["records_generated"] == 6
    assert data["metrics"]["adversarial_vectors"] > 20


def test_cli_generate_and_pytest_fixture(tmp_path: Path, synthetic_seed_data) -> None:
    schema_file = tmp_path / "schema.sql"
    schema_file.write_text(
        "CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT NOT NULL);",
        encoding="utf-8",
    )

    gen_res = runner.invoke(
        app, ["generate", "--schema", str(schema_file), "--count", "3", "--format", "sql"]
    )
    assert gen_res.exit_code == 0
    assert gen_res.stdout.count("INSERT INTO items") == 3

    bundle = synthetic_seed_data(schema_file, count=4)
    assert len(bundle["records"]["items"]) == 4
    assert len(bundle["adversarial"]) > 0
