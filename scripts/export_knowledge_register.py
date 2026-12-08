"""Export non-secret review inventory and official-source watch targets."""
import json
from pathlib import Path
import sys
from fastapi.encoders import jsonable_encoder

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.config import Settings
from backend.repository import Repository
from backend.knowledge import KnowledgeStore


def main():
    settings=Settings(_env_file=ROOT/'.env.staging')
    if settings.app_env!='staging':raise ValueError('Isolated staging required.')
    repository=Repository(settings);store=KnowledgeStore(repository)
    try:
        rows=store.list()
        manifest=store.export_candidate()
        manifest['serving_release']=settings.corpus_release
        manifest['embedding_profile']={'model':settings.embedding_model,'revision':settings.embedding_revision,'dimensions':1024}
        targets={}
        for source in rows:
            if source['source_id'] or source['indexed_versions']:
                targets[source['official_url']]={'url':source['official_url'],'snapshot_id':source['id'],
                    'body_sha256':source['body_sha256'],'media_type':source['media_type']}
    finally:repository.close()
    output=ROOT/'planning/stage2';output.mkdir(exist_ok=True)
    (output/'source-register.json').write_text(json.dumps(jsonable_encoder({'sources':rows,'review':'No independent legal approval implied.'}),indent=2)+'\n',encoding='utf-8')
    (output/'candidate-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    (ROOT/'deployment/knowledge-watch.json').write_text(json.dumps({'sources':list(targets.values()),'mode':'report-only unless explicit staging store'},indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'sources':len(rows),'watch_targets':len(targets),'candidate_versions':len(manifest['versions']),'activated_by_export':0}))


if __name__=='__main__':main()
