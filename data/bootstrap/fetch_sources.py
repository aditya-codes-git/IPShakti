import json,hashlib,urllib.request
from pathlib import Path
root=Path(__file__).resolve().parent
manifest_path=root/"manifest.json"
rows=json.loads(manifest_path.read_text(encoding="utf-8"))
for row in rows:
    if row.get("status")=="downloaded": continue
    try:
        req=urllib.request.Request(row["url"],headers={"User-Agent":"Mozilla/5.0"})
        with urllib.request.urlopen(req,timeout=20) as response: body=response.read()
        if not body.startswith(b"%PDF"): raise ValueError("Response is not PDF")
        path=root/(row["id"]+".pdf"); path.write_bytes(body)
        row.update(status="downloaded",path=str(path),bytes=len(body),sha256=hashlib.sha256(body).hexdigest()); row.pop("error",None)
    except Exception as exc: row.update(status="download_failed",error=str(exc))
    manifest_path.write_text(json.dumps(rows,indent=2),encoding="utf-8")
    print(row["id"],row["status"],flush=True)
