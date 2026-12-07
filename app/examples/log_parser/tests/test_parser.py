from parser import parse_latencies


def test_parses_valid_lines():
    logs = [
        "INFO path=/health ms=12.5",
        "INFO path=/predict ms=37.5",
    ]
    assert parse_latencies(logs) == {"count": 2, "avg_ms": 25.0, "max_ms": 37.5}


def test_handles_empty_and_malformed_lines():
    logs = [
        "",
        "WARN disconnected without timing",
        "ERROR ms=not_a_number",
    ]
    assert parse_latencies(logs) == {"count": 0, "avg_ms": 0.0, "max_ms": 0.0}
