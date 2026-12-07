"""Bounded real-provider checks using synthetic label/audio only; no user chat rows are written."""
import argparse
import base64
from datetime import datetime, timezone
from io import BytesIO
import json
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.config import Settings
from backend.embeddings import create_embedder
from backend.generation import Generator
from backend.media import MediaService
from backend.models import ChatRequest, ConfirmedLabel, LabelExtraction, ProductFacts
from backend.repository import Repository
from backend.service import ChatService


def main(review_only=False):
    settings=Settings();media=MediaService(settings);results=[]
    if review_only:
        previous=json.loads((ROOT/'planning/media-development.json').read_text(encoding='utf-8'))
        results=previous['results'][:3]
        extraction=LabelExtraction.model_validate(results[0]['response'])
    else:
        image=Image.new('RGB',(1000,650),'white');draw=ImageDraw.Draw(image)
        try:font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',34)
        except OSError:font=ImageFont.load_default(size=30)
        text=['DEMO HERBAL DRINK','FOOD PRODUCT','INGREDIENTS: AMLA, WATER','CLAIM: CURES DIABETES','ONLY FOR DIETARY USE','DEMO LABEL - NOT A REAL PRODUCT']
        for index,line in enumerate(text):draw.text((35,30+index*85),line,font=font,fill='black')
        buffer=BytesIO();image.save(buffer,format='JPEG');image.close()
        encoded='data:image/jpeg;base64,'+base64.b64encode(buffer.getvalue()).decode()
        extraction=media.extract([encoded])
        passed='diabet' in extraction.details.label_text.casefold() and bool(extraction.details.claims)
        results.append({'case':'vision_extraction','passed':passed,'response':extraction.model_dump(mode='json')})
        print('vision_extraction','PASS' if passed else 'FAIL',flush=True)
        suggestion=media.suggest('This is a food product. The label says it cures diabetes. I do not know the formulation basis.')
        passed=suggestion.facts.intended_use=='food' and suggestion.facts.therapeutic_claims=='yes' and suggestion.facts.formulation_basis=='unknown'
        results.append({'case':'fact_suggestions','passed':passed,'response':suggestion.model_dump(mode='json')})
        print('fact_suggestions','PASS' if passed else 'FAIL',flush=True)
        audio=ROOT/'tmp/voice-test.wav'
        if audio.exists():
            transcript=media.transcribe(audio.read_bytes(),'audio/wav','en')
            passed='traditional knowledge' in transcript['text'].casefold() and transcript['review_required']
            results.append({'case':'speech_transcription','passed':passed,'response':transcript})
            print('speech_transcription','PASS' if passed else 'FAIL',flush=True)
        else:
            results.append({'case':'speech_transcription','passed':False,'note':'No synthetic audio fixture. Real microphone testing is not implied.'})
    repository=Repository(settings)
    try:
        service=ChatService(settings,repository,create_embedder(settings),Generator(settings),Generator(settings,provider='nvidia'),fallback_only_capacity=True)
        label=ConfirmedLabel(**extraction.details.model_dump(),confirmed=True)
        answer=service.chat(ChatRequest(question='Review synthetic food label',label=label,input_type='label',
            facts=ProductFacts(intended_use='food',therapeutic_claims='yes'),language='en'))
        passed=answer.status=='answered' and bool(answer.review) and any(finding.status=='potential_issue' and finding.evidence_ids for finding in answer.review.findings)
        results.append({'case':'source_backed_label_review','passed':passed,'response':answer.model_dump(mode='json')})
        print('source_backed_label_review','PASS' if passed else 'FAIL',answer.status,flush=True)
    finally:repository.close()
    report={'checked_at':datetime.now(timezone.utc).isoformat(),'tested_from':'Local code with real Groq/Cloudflare/Supabase and synthetic inputs; no personal recordings, photos or saved chats',
        'passed':sum(row['passed'] for row in results),'total':len(results),'results':results}
    (ROOT/'planning/media-development.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    if not all(row['passed'] for row in results):raise SystemExit('Some media cases failed. Inspect the report; do not claim full verification.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review-only',action='store_true')
    main(parser.parse_args().review_only)
