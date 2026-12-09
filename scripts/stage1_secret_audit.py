"""Audit known private values and credential patterns without emitting matches.

Public Supabase URL/publishable keys are intentionally not treated as secrets.
This is a local check, not a substitute for provider rotation or a full scanner.
"""
import json
from pathlib import Path
import re
import subprocess
from datetime import datetime, timezone

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ('DATABASE_URL','GROQ_API_KEY','NVIDIA_API_KEY','GEMINI_API_KEY',
           'CLOUDFLARE_API_TOKEN','STAGING_ACCESS_TOKEN','RENDER_API_KEY','GROQ_LANGUAGE_API_KEY')
PATTERNS = {'groq_key':re.compile(r'gsk_[A-Za-z0-9]{35,}'),
            'nvidia_key':re.compile(r'nvapi-[A-Za-z0-9_-]{40,}'),
            'google_key':re.compile(r'AIza[A-Za-z0-9_-]{30,}'),
            'private_key':re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----')}


def main():
    known = {}
    for filename in ('.env','.env.staging','.env.render'):
        for key,value in dotenv_values(ROOT/filename).items():
            if key in PRIVATE and value and len(value) >= 20:
                known.setdefault(key,set()).add(value)
    def reasons(text):
        return [key for key,values in known.items() if any(value in text for value in values)] + [name for name,pattern in PATTERNS.items() if pattern.search(text)]
    paths = subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard'],cwd=ROOT,text=True).splitlines()
    matches = []
    for name in sorted(set(paths)):
        path = ROOT/name
        if path.is_file():
            found = reasons(path.read_bytes().decode('utf-8',errors='replace'))
            if found:
                matches.append({'file':name,'categories':found})
    history = subprocess.check_output(['git','log','--all','-p','--no-textconv','--no-ext-diff','--format='],cwd=ROOT)
    history_categories = reasons(history.decode('utf-8',errors='replace'))
    report = {'created_at':datetime.now(timezone.utc).isoformat(),
        'current_files_scanned':len(set(paths)), 'current_matches':matches,
        'history_categories':history_categories,
        'limitations':'Pattern and known-value scan only; no secret values emitted. Chat-disclosed keys still require provider-owner rotation. No rotation performed.'}
    output = ROOT/'planning/stage1/secret-audit.json'
    output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'report':str(output),'current_files_with_matches':len(matches),'history_categories':history_categories}))
    return 1 if matches or history_categories else 0


if __name__ == '__main__':
    raise SystemExit(main())
