"""Pytest plugin providing zero-boilerplate synthetic & adversarial test fixtures."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from synthetic_seed.generator import SeedGenerator, adversarial_vectors
from synthetic_seed.parsers import load_schema


@pytest.fixture
def synthetic_seed_data() -> Callable[..., dict[str, Any]]:
    """Return a factory that loads a schema and produces valid rows + adversarial vectors."""

    def _build(
        schema_path: str | Path,
        *,
        count: int = 5,
        seed: int = 42,
        locale: str = "en_IN",
        include_adversarial: bool = True,
    ) -> dict[str, Any]:
        graph = load_schema(schema_path)
        records = SeedGenerator(graph, seed=seed, locale=locale).generate(count=count)
        vectors = (
            adversarial_vectors(graph, seed=seed, locale=locale) if include_adversarial else []
        )
        return {"records": records, "adversarial": vectors}

    return _build
