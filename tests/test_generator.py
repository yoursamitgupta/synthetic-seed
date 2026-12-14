"""Unit tests for deterministic relational generation and adversarial edge-case vectors."""

from __future__ import annotations

from synthetic_seed.generator import SeedGenerator, adversarial_vectors, format_output
from synthetic_seed.parsers import parse_sql_ddl


def test_referential_integrity_and_determinism() -> None:
    ddl = """
    CREATE TABLE users (
        id INTEGER PRIMARY KEY,
        full_name TEXT NOT NULL,
        email TEXT NOT NULL,
        upi_id TEXT NOT NULL
    );
    CREATE TABLE payments (
        id INTEGER PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id),
        amount NUMERIC NOT NULL
    );
    """
    graph = parse_sql_ddl(ddl)
    data1 = SeedGenerator(graph, seed=99, locale="en_IN").generate(count=5)
    data2 = SeedGenerator(graph, seed=99, locale="en_IN").generate(count=5)
    assert data1 == data2

    user_ids = {u["id"] for u in data1["users"]}
    assert all(p["user_id"] in user_ids for p in data1["payments"])
    assert all("@ok" in u["upi_id"] or "@ybl" in u["upi_id"] for u in data1["users"])

    sql_out = format_output(data1, fmt="sql")
    assert "INSERT INTO users" in sql_out
    assert "INSERT INTO payments" in sql_out

    csv_out = format_output(data1, fmt="csv")
    assert "# users" in csv_out


def test_adversarial_vectors_cover_sqli_xss_indic_and_boundaries() -> None:
    ddl = """
    CREATE TABLE accounts (
        id INTEGER PRIMARY KEY,
        username TEXT NOT NULL,
        balance NUMERIC NOT NULL,
        created_at TIMESTAMP NOT NULL
    );
    """
    graph = parse_sql_ddl(ddl)
    vectors = adversarial_vectors(graph, seed=42)
    categories = {v["category"] for v in vectors}
    assert {
        "missing_required",
        "null_trap",
        "sqli_tautology",
        "xss_script",
        "unicode_indic_hindi",
        "malformed_date_feb30",
        "negative",
    }.issubset(categories)
