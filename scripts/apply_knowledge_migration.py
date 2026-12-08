"""Apply only the Stage 2 additive expansion to the confirmed staging database."""
import hashlib
import json
from pathlib import Path
import sys
import psycopg
from psycopg.types.json import Jsonb

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.config import Settings


def main():
    settings=Settings(_env_file=ROOT/'.env.staging')
    if settings.app_env!='staging' or settings.staging_project_ref!='raduqtmoskgtedxikbgp':
        raise ValueError('Only the confirmed staging project is authorized.')
    units=[]
    for suffix,canonical in [('stage2_knowledge_registry','knowledge.sql'),('stage2_knowledge_publication','knowledge_publication.sql')]:
        migration=next((ROOT/'supabase/migrations').glob('*_'+suffix+'.sql'))
        sql=migration.read_bytes()
        if sql!=(ROOT/'database'/canonical).read_bytes():
            raise ValueError('Canonical schema and CLI-created migration differ.')
        units.append((migration,sql,hashlib.sha256(sql).hexdigest()))
    with psycopg.connect(settings.database_url,sslmode='require',connect_timeout=15) as conn:
        conn.execute("select pg_advisory_xact_lock(hashtext('ipshakti stage2 migration'))")
        before=conn.execute("select count(*),md5(string_agg(id||md5(content||embedding::text),'' order by id)) from ipshakti.chunks").fetchone()
        chats=conn.execute('select (select count(*) from ipshakti.conversations),(select count(*) from ipshakti.chat_turns)').fetchone()
        for migration,sql,sha in units:
            known=None
            if conn.execute("select to_regclass('ipshakti.knowledge_events')").fetchone()[0]:
                known=conn.execute("select details->>'sha256' from ipshakti.knowledge_events where entity_type='schema' and entity_id=%s and action='applied'",(migration.name,)).fetchone()
            if known and known[0]!=sha:
                raise ValueError('Applied migration changed; create a new forward migration.')
            if not known:
                conn.execute(sql.decode('utf-8'))
                conn.execute("insert into ipshakti.knowledge_events(entity_type,entity_id,action,details) values ('schema',%s,'applied',%s)",
                    (migration.name,Jsonb({'sha256':sha,'kind':'additive expansion; old application remains compatible'})))
        after=conn.execute("select count(*),md5(string_agg(id||md5(content||embedding::text),'' order by id)) from ipshakti.chunks").fetchone()
        after_chats=conn.execute('select (select count(*) from ipshakti.conversations),(select count(*) from ipshakti.chat_turns)').fetchone()
        if before!=after or chats!=after_chats:
            raise ValueError('Existing corpus/chat preservation failed; transaction rolls back.')
        security=conn.execute("""select relname,relrowsecurity,has_table_privilege('anon',c.oid,'SELECT'),has_table_privilege('authenticated',c.oid,'SELECT')
          from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='ipshakti' and relname like 'knowledge_%' and relkind='r' order by relname""").fetchall()
        if len(security)!=7 or any(not r[1] or r[2] or r[3] for r in security):
            raise ValueError('Knowledge table access boundary is not private.')
    output=ROOT/'planning/stage2'
    output.mkdir(exist_ok=True)
    report={'project_ref':settings.staging_project_ref,'migrations':[{'file':m.name,'sha256':h} for m,_,h in units],
        'legacy_corpus_and_chat_counts_preserved':True,'knowledge_private_tables':len(security),
        'rollback':'Disable KNOWLEDGE_ENABLED and deploy the previous application. Preserve new tables and audit; no destructive down migration.'}
    (output/'migration.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__':
    try:
        main()
    except Exception as error:
        print('Stage 2 migration stopped safely:',type(error).__name__)
        raise SystemExit(1) from None
