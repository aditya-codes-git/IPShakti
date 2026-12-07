"""Exercise a fresh local HTTP backend on a temporary port, then stop that process."""
import json
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.corpus_profiles import PHASE1_RELEASE


def main():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    process = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'backend.main:app', '--host', '127.0.0.1', '--port', str(port)],
                               cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        with httpx.Client(base_url=f'http://127.0.0.1:{port}', timeout=90) as client:
            for _ in range(30):
                try:
                    health = client.get('/api/health').raise_for_status().json()
                    break
                except httpx.ConnectError:
                    if process.poll() is not None:
                        raise RuntimeError('Temporary backend failed to start')
                    time.sleep(.3)
            else:
                raise RuntimeError('Temporary backend did not become available')
            sources = client.get('/api/sources').raise_for_status().json()
            assert health['corpus_release'] == sources['release'] == PHASE1_RELEASE
            assert sources['indexed_passages'] == 342 and len(sources['sources']) == 13
            answer = client.post('/api/chat', json={'question': 'What does FSSAI regulation 8 say about Ayurveda Aahara disease claims?', 'jurisdiction': 'India'}).raise_for_status().json()
            readiness = client.get('/api/readiness').raise_for_status().json()
            report = {'tested_from': 'fresh temporary local HTTP server, with real Cloudflare/Supabase/answer providers; not Render',
                      'release': health['corpus_release'], 'source_records': len(sources['sources']),
                      'passages': sources['indexed_passages'], 'answer_status': answer['status'],
                      'retrieval': answer['retrieval'], 'readiness': readiness,
                      'temporary_backend_stopped_after_check': True}
            (ROOT / 'planning/phase1-http-report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
            assert answer['status'] == 'answered' and answer['retrieval']['mode'] == 'cloudflare_hybrid'
            assert readiness['ready'] and readiness['indexed_chunks'] == 342
            print('Fresh HTTP backend passed: selected release, 342 passages, source inventory, real hybrid answer and readiness.')
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


if __name__ == '__main__':
    main()
