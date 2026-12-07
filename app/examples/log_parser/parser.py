"""Structured log line latency aggregator."""
from __future__ import annotations


def parse_latencies(lines: list[str]) -> dict[str, float]:
    """Return {'count': N, 'avg_ms': avg, 'max_ms': max} from 'LEVEL key=val' lines."""
    values: list[float] = []
    for line in lines:
        parts = line.strip().split()
        for token in parts:
            if token.startswith("ms="):
                values.append(float(token.split("=")[1]))
    # BUG: crashes with ZeroDivisionError on empty/malformed input and doesn't skip invalid ms= values
    return {
        "count": len(values),
        "avg_ms": round(sum(values) / len(values), 2),
        "max_ms": max(values),
    }
