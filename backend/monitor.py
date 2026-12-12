"""Change discovery and evidence expiry. Only explicit staging operators record observations."""
from html.parser import HTMLParser
from urllib.parse import urljoin, urldefrag, urlsplit

from .knowledge_models import official_url, digest


def classify(baseline, observed):
    if not observed:
        return 'fetch_failed'
    if not baseline:
        return 'missing_baseline'
    return 'unchanged' if baseline == observed else 'changed'


def discover(url, body):
    links = set()

    class Notices(HTMLParser):
        def handle_starttag(self, tag, attrs):
            href = dict(attrs).get('href')
            if tag != 'a' or not href:
                return
            try:
                absolute = official_url(urldefrag(urljoin(url,href)).url)
                parsed = urlsplit(absolute)
            except ValueError:
                return
            if parsed.path.lower().endswith('.pdf') and not parsed.query:
                links.add(absolute)

    Notices().feed(body.decode('utf8',errors='replace'))
    return sorted(links)


def observe(conn, snapshot_id, *, fetch=None):
    from .source_watch import fetch_official
    snapshot = conn.execute('''select official_url,body_sha256,media_type from ipshakti.knowledge_snapshots
        where id=%s''',(snapshot_id,)).fetchone()
    if not snapshot:
        raise ValueError('Unknown snapshot.')
    try:
        body, _, _ = (fetch or fetch_official)(snapshot['official_url'],snapshot['media_type']=='application/pdf')
        sha = digest(body)
    except Exception:
        sha = None
    outcome = classify(snapshot['body_sha256'],sha)
    conn.execute('''insert into ipshakti.review_observations(snapshot_id,observed_sha256,outcome)
        values (%s,%s,%s)''',(snapshot_id,sha,outcome))
    return outcome


def resolve(conn, settings, actor, snapshot_id, notes):
    from .release_gate import authorize
    authorize(settings,actor)
    if len(notes.strip()) < 12:
        raise ValueError('Document the reason for clearing the alert.')
    # A resolution cannot make a mismatching document current.
    row = conn.execute('''insert into ipshakti.review_observations(snapshot_id,observed_sha256,outcome,actor,notes)
        select snapshot_id,observed_sha256,'resolved',%s,%s from (
          select * from ipshakti.review_observations where snapshot_id=%s order by sequence desc limit 1
        ) latest where outcome='unchanged' and observed_at>now()-interval '1 hour' returning sequence''',
        (actor,notes,snapshot_id)).fetchone()
    if not row:
        raise ValueError('Recheck the official source first.')
