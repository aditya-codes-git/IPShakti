"""Expand production schema and import frozen public-source metadata.

Default is a full transaction rollback rehearsal. --apply commits only after
corpus, account-chat preservation and private table checks pass. No vectors,
source activation, legal approval or user content are copied from staging.
"""
import argparse
import json
from pathlib import Path
import sys
from urllib.parse import urlparse

import psycopg
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.seed_knowledge import prepare
from backend.knowledge import eligibility_sql


def fingerprint(conn, chat_columns):
    return {
        'corpus': conn.execute("select count(*),md5(string_agg(id||md5(content||embedding::text),'' order by id)) from ipshakti.chunks").fetchone(),
        'chats': conn.execute("select count(*),md5(string_agg(md5(row_to_json(t)::text),'' order by id)) from (select " + chat_columns + " from ipshakti.chat_turns) t").fetchone(),
        # New defaulted columns may change row JSON; preserve existing account data explicitly.
        'conversations': conn.execute("select count(*),md5(string_agg(id::text||user_id::text||title||title_status||created_at::text||updated_at::text,'' order by id)) from ipshakti.conversations").fetchone(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    url = dotenv_values(ROOT / '.env')['DATABASE_URL']
    target = urlparse(url)
    ref = 'xommarllszldagpeeija'
    if not (target.hostname == f'db.{ref}.supabase.co' or
            (target.hostname or '').endswith('.pooler.supabase.com') and target.username == f'postgres.{ref}'):
        raise ValueError('Expected the existing IPShakti production project.')
    corpus, docs, snapshots, provisions, versions, links = prepare()
    with psycopg.connect(url, sslmode='require', connect_timeout=15) as conn:
        conn.execute("set local lock_timeout='5s'")
        conn.execute("set local statement_timeout='60s'")
        conn.execute("select pg_advisory_xact_lock(hashtext('ipshakti production expansion'))")
        # Block concurrent chat writes only during this short transaction, without discarding them.
        conn.execute('lock table ipshakti.conversations,ipshakti.chat_turns in share row exclusive mode')
        from psycopg import sql
        columns = [r[0] for r in conn.execute("select column_name from information_schema.columns where table_schema='ipshakti' and table_name='chat_turns' order by ordinal_position")]
        chat_columns = sql.SQL(',').join(map(sql.Identifier, columns)).as_string(conn)
        before = fingerprint(conn, chat_columns)
        rows = dict(conn.execute('select id,content from ipshakti.chunks where release=%s', (corpus['release'],)))
        if len(rows) != len(corpus['chunks']) or any(rows.get(c['id']) != c['text'] for c in corpus['chunks']):
            raise ValueError('Production serving release differs from frozen manifest.')
        if conn.execute('select pg_database_size(current_database())').fetchone()[0] + sum(len(s[6] or b'') for s in snapshots) > 450_000_000:
            raise ValueError('Insufficient storage margin.')
        for filename in ('chat_history.sql', 'chat_tools.sql', 'hinglish.sql', 'knowledge.sql', 'knowledge_publication.sql'):
            conn.execute((ROOT / 'database' / filename).read_text(encoding='utf-8'))
        with conn.cursor() as cur:
            cur.executemany('insert into ipshakti.knowledge_documents(id,title,authority,document_type,jurisdiction,language,topic,canonical_url) values (%s,%s,%s,%s,%s,%s,%s,%s) on conflict do nothing', docs)
            cur.executemany("insert into ipshakti.knowledge_snapshots(id,document_id,source_id,official_url,declared_hash,hash_kind,body,body_sha256,media_type,metadata,state) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'technical_checked') on conflict do nothing", snapshots)
            cur.executemany('insert into ipshakti.knowledge_provisions(id,document_id,locator) values (%s,%s,%s) on conflict do nothing', provisions)
            cur.executemany("insert into ipshakti.knowledge_versions(id,provision_id,snapshot_id,chunk_id,legacy_release,original_text,text_sha256,page_start,page_end,extraction_method,state) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,'frozen technical extraction; not legally reviewed','technical_checked') on conflict do nothing", versions)
            cur.executemany('insert into ipshakti.knowledge_links(id,from_version,target_provision,target_locator,kind,source_text) values (%s,%s,%s,%s,%s,%s) on conflict do nothing', links)
        after = fingerprint(conn, chat_columns)
        # Additive columns change JSON shape, so compare the original chat rows through
        # their original keys instead of accepting counts alone.
        if before != after:
            raise ValueError('Existing data preservation failed.')
        eligible = conn.execute('select count(*) from ipshakti.chunks c join ipshakti.sources s on s.id=c.source_id where c.release=%s and s.active ' + eligibility_sql(None), (corpus['release'],)).fetchone()[0]
        if eligible != len(corpus['chunks']):
            raise ValueError('Eligibility count changed.')
        private = conn.execute("select bool_and(relrowsecurity and not has_table_privilege('anon',c.oid,'SELECT,INSERT,UPDATE,DELETE') and not has_table_privilege('authenticated',c.oid,'SELECT,INSERT,UPDATE,DELETE')) from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='ipshakti' and c.relkind='r' and c.relname like 'knowledge_%'").fetchone()[0]
        if not private:
            raise ValueError('Registry access boundary failed.')
        report = {'mode': 'applied' if args.apply else 'rehearsal_rolled_back', 'stored_passages': before['corpus'][0], 'eligible_passages': eligible, 'conversation_count': before['conversations'][0], 'turn_count': before['chats'][0], 'vectors_preserved': True, 'registry_private': private, 'legal_approval': False, 'rollback': 'Restore previous app commit and prior environment; retain expanded schema and data.'}
        if args.apply:
            conn.commit()
        else:
            conn.rollback()
    destination = ROOT / 'planning/stage8'
    destination.mkdir(exist_ok=True)
    (destination / ('production-migration.json' if args.apply else 'production-rehearsal.json')).write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('Production preparation stopped:', type(error).__name__)
        raise SystemExit(1) from None
