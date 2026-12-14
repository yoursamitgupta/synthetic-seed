"""Schema parsers for OpenAPI YAML/JSON, JSON Schema, SQL DDL, and Pydantic models."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel


@dataclass(frozen=True, slots=True)
class FieldSpec:
    """Normalized field definition across OpenAPI, JSON Schema, SQL DDL, and Pydantic."""

    name: str
    field_type: str  # string | integer | number | boolean | array | object
    required: bool = True
    fmt: str | None = None
    enum: tuple[Any, ...] = ()
    minimum: float | None = None
    maximum: float | None = None
    foreign_key: tuple[str, str] | None = None  # (target_model, target_field)
    primary_key: bool = False


@dataclass(slots=True)
class ModelSpec:
    """Normalized table/model definition."""

    name: str
    fields: list[FieldSpec] = field(default_factory=list)


@dataclass(slots=True)
class SchemaGraph:
    """Collection of models with topological ordering for referential integrity."""

    models: dict[str, ModelSpec]

    def topological_order(self) -> list[str]:
        """Return model names ordered so parents precede children."""
        deps: dict[str, set[str]] = {name: set() for name in self.models}
        for name, model in self.models.items():
            for f in model.fields:
                if f.foreign_key is not None:
                    target_model = f.foreign_key[0]
                    if target_model in self.models and target_model != name:
                        deps[name].add(target_model)

        ordered: list[str] = []
        visited: set[str] = set()

        def visit(node: str) -> None:
            if node in visited:
                return
            visited.add(node)
            for dep in sorted(deps.get(node, ())):
                visit(dep)
            ordered.append(node)

        for name in self.models:
            visit(name)
        return ordered


def _parse_json_schema_model(
    name: str, schema: dict[str, Any], known_models: set[str]
) -> ModelSpec:
    props = schema.get("properties", {})
    required_set = set(schema.get("required", []))
    fields: list[FieldSpec] = []

    for fname, fdef in props.items():
        if not isinstance(fdef, dict):
            continue
        fk: tuple[str, str] | None = None
        if isinstance(fdef.get("x-foreign-key"), str) and "." in fdef["x-foreign-key"]:
            t_model, t_col = fdef["x-foreign-key"].split(".", 1)
            fk = (t_model, t_col)
        elif "$ref" in fdef:
            ref_name = str(fdef["$ref"]).rsplit("/", 1)[-1]
            if ref_name in known_models:
                fk = (ref_name, "id")
        elif fname.endswith("_id"):
            stem = fname[:-3]
            for candidate in (stem, stem.capitalize(), f"{stem.capitalize()}s", f"{stem}s"):
                if candidate in known_models:
                    fk = (candidate, "id")
                    break

        ftype = str(fdef.get("type", "string"))
        if ftype == "array" and fk is None and isinstance(fdef.get("items"), dict):
            ftype = "array"
        elif fk is not None and ftype == "object":
            ftype = "string"

        fields.append(
            FieldSpec(
                name=fname,
                field_type=ftype,
                required=fname in required_set,
                fmt=fdef.get("format"),
                enum=tuple(fdef.get("enum", ())),
                minimum=fdef.get("minimum"),
                maximum=fdef.get("maximum"),
                foreign_key=fk,
                primary_key=(fname == "id"),
            )
        )
    return ModelSpec(name=name, fields=fields)


def parse_openapi_or_json_schema(raw: dict[str, Any]) -> SchemaGraph:
    """Parse an OpenAPI 3.x/Swagger 2.0 or JSON Schema dictionary."""
    schemas: dict[str, Any] = {}
    if "components" in raw and isinstance(raw["components"], dict):
        schemas = raw["components"].get("schemas", {}) or {}
    elif "definitions" in raw and isinstance(raw["definitions"], dict):
        schemas = raw["definitions"]
    elif "$defs" in raw and isinstance(raw["$defs"], dict):
        schemas = raw["$defs"]
    elif "properties" in raw:
        title = str(raw.get("title", "RootModel"))
        schemas = {title: raw}

    known = set(schemas.keys())
    models = {
        name: _parse_json_schema_model(name, definition, known)
        for name, definition in schemas.items()
        if isinstance(definition, dict)
    }
    return SchemaGraph(models=models)


_CREATE_TABLE_RE = re.compile(
    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"\[]?(\w+)[`\"\]]?\s*\((.*?)\)\s*;",
    re.IGNORECASE | re.DOTALL,
)
_REF_RE = re.compile(r"REFERENCES\s+[`\"\[]?(\w+)[`\"\]]?\s*\(\s*[`\"\[]?(\w+)[`\"\]]?\s*\)", re.I)


def _sql_type_to_field_type(sql_type: str) -> str:
    upper = sql_type.upper()
    if any(k in upper for k in ("INT", "SERIAL")):
        return "integer"
    if any(k in upper for k in ("DECIMAL", "NUMERIC", "FLOAT", "DOUBLE", "REAL")):
        return "number"
    if "BOOL" in upper:
        return "boolean"
    return "string"


def parse_sql_ddl(ddl_text: str) -> SchemaGraph:
    """Parse SQL CREATE TABLE statements into a SchemaGraph with foreign keys."""
    models: dict[str, ModelSpec] = {}
    for match in _CREATE_TABLE_RE.finditer(ddl_text):
        table_name = match.group(1)
        body = match.group(2)
        fields: list[FieldSpec] = []
        for raw_line in body.split(","):
            line = raw_line.strip()
            if not line or line.upper().startswith(
                ("PRIMARY KEY", "FOREIGN KEY", "CONSTRAINT", "UNIQUE")
            ):
                continue
            tokens = line.split()
            if len(tokens) < 2:
                continue
            col_name = tokens[0].strip("`\"[]")
            col_type = _sql_type_to_field_type(tokens[1])
            ref_m = _REF_RE.search(line)
            fk = (ref_m.group(1), ref_m.group(2)) if ref_m else None
            is_pk = "PRIMARY KEY" in line.upper()
            is_req = "NOT NULL" in line.upper() or is_pk
            fmt = "date-time" if "TIMESTAMP" in tokens[1].upper() else None
            fields.append(
                FieldSpec(
                    name=col_name,
                    field_type=col_type,
                    required=is_req,
                    fmt=fmt,
                    foreign_key=fk,
                    primary_key=is_pk,
                )
            )
        models[table_name] = ModelSpec(name=table_name, fields=fields)
    return SchemaGraph(models=models)


def parse_pydantic_models(model_classes: list[type[BaseModel]]) -> SchemaGraph:
    """Convert a list of Pydantic v2 BaseModel classes into a SchemaGraph."""
    schemas: dict[str, Any] = {}
    for cls in model_classes:
        schemas[cls.__name__] = cls.model_json_schema()
    known = set(schemas.keys())
    models = {
        name: _parse_json_schema_model(name, definition, known)
        for name, definition in schemas.items()
    }
    return SchemaGraph(models=models)


def load_schema(path: str | Path) -> SchemaGraph:
    """Load a schema file (.yaml, .yml, .json, or .sql) into a SchemaGraph."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Schema file not found: {p}")
    text = p.read_text(encoding="utf-8")
    ext = p.suffix.lower()
    if ext == ".sql":
        return parse_sql_ddl(text)
    if ext == ".json":
        return parse_openapi_or_json_schema(json.loads(text))
    data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise ValueError(f"Expected mapping in schema file: {p}")
    return parse_openapi_or_json_schema(data)
