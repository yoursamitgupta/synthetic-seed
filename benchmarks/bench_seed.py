"""Reproducible throughput benchmark for synthetic-seed."""

from __future__ import annotations

import json
import statistics
import time
from pathlib import Path

from synthetic_seed.cli import SAMPLE_FINTECH_OPENAPI
from synthetic_seed.generator import SeedGenerator, adversarial_vectors
from synthetic_seed.parsers import parse_openapi_or_json_schema
from synthetic_seed.telemetry import build_report


def bench_count(count: int, iterations: int = 30) -> dict[str, float | int]:
    graph = parse_openapi_or_json_schema(SAMPLE_FINTECH_OPENAPI)
    gen_times: list[float] = []
    adv_times: list[float] = []
    adv_count = 0

    for _ in range(iterations):
        t0 = time.perf_counter()
        _ = SeedGenerator(graph, seed=42, locale="en_IN").generate(count=count)
        t1 = time.perf_counter()
        vecs = adversarial_vectors(graph, seed=42, locale="en_IN")
        t2 = time.perf_counter()
        adv_count = len(vecs)
        gen_times.append((t1 - t0) * 1000.0)
        adv_times.append((t2 - t1) * 1000.0)

    return {
        "rows_per_model": count,
        "total_rows": count * len(graph.models),
        "adversarial_vectors": adv_count,
        "generate_median_ms": round(statistics.median(gen_times), 3),
        "adversarial_median_ms": round(statistics.median(adv_times), 3),
    }


def main() -> None:
    t0 = time.perf_counter()
    results = [bench_count(n) for n in (10, 100, 500)]
    duration_ms = (time.perf_counter() - t0) * 1000.0

    lines = [
        "| Rows / Model | Total Relational Rows | Adversarial Vectors | "
        "Generate Median (ms) | Adversarial Median (ms) |",
        "| ---: | ---: | ---: | ---: | ---: |",
    ]
    for r in results:
        lines.append(
            f"| {r['rows_per_model']} | {r['total_rows']} | {r['adversarial_vectors']} | "
            f"{r['generate_median_ms']:.3f} | {r['adversarial_median_ms']:.3f} |"
        )
    print("\n".join(lines))

    out_path = Path(__file__).parent / "results.json"
    out_path.write_text(
        json.dumps(build_report({"benchmarks": results}, duration_ms=duration_ms), indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
