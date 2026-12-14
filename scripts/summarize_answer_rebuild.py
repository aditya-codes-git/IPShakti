"""Summarize recorded engineering metrics without inferring legal quality from status."""
from collections import Counter
import json
import math
from pathlib import Path
from statistics import median
import sys


def summarize(records):
    seconds = sorted(row["seconds"] for row in records)
    packets = [row.get("packet", row) for row in records]
    calls = [entry for row in records for entry in row.get("calls", row.get("providers", []))]
    return {
        "turns": len(records),
        "statuses": dict(Counter(p["status"] for p in packets)),
        "languages": dict(Counter(p.get("language", "unknown") for p in packets)),
        "packet_passes": sum(row.get("valid") is True for row in records),
        "claims": sum(len(p.get("claims", [])) for p in packets),
        "response_median_seconds": round(median(seconds), 3),
        "response_p95_seconds": seconds[math.ceil(len(seconds) * .95) - 1],
        "inference_records": len(calls),
        "http": dict(Counter(str(c.get("http", c.get("http_status"))) for c in calls)),
        "reported_total_tokens": sum(
            (c["usage"].get("total_tokens") or 0) if isinstance(c.get("usage"), dict)
            else (c.get("prompt_tokens") or 0) + (c.get("completion_tokens") or 0)
            for c in calls),
    }


if __name__ == "__main__":
    for path in map(Path, sys.argv[1:]):
        records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        if records:
            print(path, json.dumps(summarize(records), sort_keys=True))
