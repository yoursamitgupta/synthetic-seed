"""Unit tests for OpenAPI, JSON Schema, SQL DDL, and Pydantic schema parsers."""

from __future__ import annotations

from pydantic import BaseModel

from synthetic_seed.parsers import (
    parse_openapi_or_json_schema,
    parse_pydantic_models,
    parse_sql_ddl,
)


def test_parse_sql_ddl_topological_order() -> None:
    ddl = """
    CREATE TABLE orders (
        id INTEGER PRIMARY KEY,
        customer_id INTEGER NOT NULL REFERENCES customers(id),
        total NUMERIC NOT NULL,
        created_at TIMESTAMP NOT NULL
    );
    CREATE TABLE customers (
        id INTEGER PRIMARY KEY,
        email TEXT NOT NULL
    );
    """
    graph = parse_sql_ddl(ddl)
    order = graph.topological_order()
    assert order.index("customers") < order.index("orders")
    fk = [f for f in graph.models["orders"].fields if f.name == "customer_id"][0].foreign_key
    assert fk == ("customers", "id")


def test_parse_pydantic_models() -> None:
    class User(BaseModel):
        id: int
        email: str

    class Invoice(BaseModel):
        id: int
        user_id: int
        amount: float

    graph = parse_pydantic_models([Invoice, User])
    order = graph.topological_order()
    assert order.index("User") < order.index("Invoice")


def test_parse_json_schema_single_model() -> None:
    schema = {
        "title": "Payment",
        "type": "object",
        "required": ["id", "amount"],
        "properties": {
            "id": {"type": "integer"},
            "amount": {"type": "number", "minimum": 10},
        },
    }
    graph = parse_openapi_or_json_schema(schema)
    assert "Payment" in graph.models
    assert len(graph.models["Payment"].fields) == 2
