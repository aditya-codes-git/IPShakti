"""Read-only checks of recorded staging turns. See README for semantic grades."""
import json
from collections import Counter
from statistics import median
from math import ceil
from pathlib import Path
from psycopg.conninfo import make_conninfo
from backend.config import Settings
from backend.repository import Repository, evidence_scope
from backend.verification import source_quote

root = Path(__file__).parent
cases = json.loads((root / "cases.json").read_bytes())
expected = Counter((case, scope, q) for case, scope, *questions in cases for q in questions)
settings = Settings(_env_file=".env.staging")
assert settings.app_env == "staging"
settings.database_url = make_conninfo(settings.database_url, options="-c default_transaction_read_only=on")
repo = Repository(settings)
predicate, params = evidence_scope(repo)
with repo.pool.connection() as conn:
    records = conn.execute(f"""select c.id,c.locator,c.content from ipshakti.chunks c
        join ipshakti.sources s on c.source_id=s.id where {predicate}""", params)
    chunks = {row["id"]: row for row in records}
repo.close()

for run in ("live", "post"):
    rows = [json.loads(line) for line in (root / (run + ".jsonl")).read_bytes().splitlines()]
    assert Counter((x["case"], x["scope"], x["question"]) for x in rows) == expected
    print(run, Counter(x["status"] for x in rows))
    for status in (None, "answered", "abstained"):
        times = sorted(x["seconds"] for x in rows if status is None or x["status"] == status)
        if times:
            print(status or "all", median(times), times[ceil(.95 * len(times)) - 1])
    count = 0
    for x in rows:
        assert x["claims"] == [c["text"] for c in x["citations"]]
        for cite in x["citations"]:
            evidence = [chunks[k] for k in cite["evidence_ids"]]
            assert all(e["locator"] in x["sources"] for e in evidence)
            assert any(source_quote(cite["supporting_quote"], e["content"]) for e in evidence)
            count += 1
    print("claims with matching quote and locator", count)
