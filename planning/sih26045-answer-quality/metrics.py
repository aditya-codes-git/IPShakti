"""Summarize archived traces. A valid packet is a structural check only."""
from collections import Counter
import json
from math import ceil
from pathlib import Path
from statistics import median

root = Path(__file__).parent
for path in sorted(root.glob("*.jsonl")):
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    experimental = path.name.endswith(".unverified.jsonl")
    prompts = ("language.json" if len(rows)==3 else "fresh.json" if len(rows)==17
               else "../sih26045-approval-audit/cases.json")
    expected = Counter((name,scope,q) for name,scope,*questions in json.loads((root/prompts).read_bytes())
                       for q in questions)
    assert expected == Counter((row["case"],row["scope"],row["question"]) for row in rows)
    times = sorted(row["seconds"] for row in rows)
    claims = 0
    experimental_hits = 0
    for row in rows:
        assert bool(row.get("unverified")) == experimental
        assert row["valid"] and row["claims"] == [c["text"] for c in row["citations"]]
        if experimental:
            assert row["message"].startswith("UNVERIFIED DEVELOPMENT TEST ONLY")
        claims += len(row["citations"])
        cited = {e for c in row["citations"] for e in c["evidence_ids"] if e.startswith("unverified-")}
        assert cited <= {e["id"] for e in row.get("experimental_sources",[])}
        experimental_hits += bool(cited)
    print(path.name,dict(Counter(r["status"] for r in rows)),
          "p50/p95",round(median(times),3),times[ceil(.95*len(times))-1],
          "claims",claims,"turns citing experimental material",experimental_hits)
