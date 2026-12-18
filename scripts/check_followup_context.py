"""Small local comparison using fresh conversations, never the golden set."""
import json
import sys
from pathlib import Path
from time import monotonic
from uuid import uuid4

from backend.answering.corpus import ArchiveIndex
from backend.answering.inference import ProofInference
from backend.answering.pipeline import AnswerPipeline
from backend.answering.staging import StagingAnswerService, load_public_archive
from backend.config import Settings
from backend.conversations import SavedTurnRequest
from backend.embeddings import create_embedder

CASES = [
    ('patent', 'India', 'How long is an Indian patent normally valid?',
     'Does that start from filing or from grant?'),
    ('design', 'India', 'What is the initial protection period for a registered design in India?',
     'Can that period be extended, and by how much?'),
    ('assignment', 'India', 'What does Indian copyright law say about the duration of an assignment when the agreement is silent?',
     'And what geographical area does it cover if that is also left out?'),
]

def main():
    mode, destination = sys.argv[1:]
    settings = Settings(_env_file='D:/Projects/IPShakti/.env.staging',
                        groq_language_model='openai/gpt-oss-20b')
    passages, vectors = load_public_archive()
    index = ArchiveIndex(passages, create_embedder(settings), vectors)
    inference = ProofInference(settings)
    engine = AnswerPipeline(index, inference, proof_contract=True)
    service = StagingAnswerService(engine, 'local-frozen-archive')
    captured = {}
    original_call = inference.call
    def call(phase, instruction, data, schema, deadline, records):
        captured[phase] = {'input': data}
        result = original_call(phase, instruction, data, schema, deadline, records)
        captured[phase]['output'] = result.model_dump(mode='json')
        return result
    inference.call = call
    if mode in ('candidate', 'extra'):
        baseline = json.loads(Path(destination).with_name('baseline.json').read_text(encoding='utf-8'))
    results = []
    try:
        for n, (name, scope, first, followup) in enumerate(CASES):
            rows = [] if mode == 'baseline' else json.loads(json.dumps(baseline[n]['rows']))
            turns = [first, followup] if mode == 'baseline' else [followup]
            language = 'en'
            if mode == 'extra':
                if n == 0:
                    language = 'hi'
                    turns = ['क्या यह अवधि आवेदन की तारीख से गिनी जाती है या पेटेंट मिलने की तारीख से?']
                elif n == 1:
                    language = 'mr'
                    turns = ['तो कालावधी आणखी किती वर्षे वाढवता येतो?']
                else:
                    rows[0]['answer']['claims'] = [{'text': 'The assignment always lasts forever throughout the entire world.'}]
                    turns = ['So the agreement can leave out duration and territory and still last forever worldwide?']
            answers = []
            for question in turns:
                captured.clear()
                request = SavedTurnRequest(id=uuid4(), question=question, jurisdiction=scope, language=language)
                start = monotonic()
                answer, _, snapshot = service.respond(request, rows)
                answer.context = snapshot
                packet = answer.model_dump(mode='json')
                record = {'question': question, 'seconds': round(monotonic()-start, 2),
                          'answer': packet, 'calls': json.loads(json.dumps(captured))}
                answers.append(record)
                row = {'id': str(request.id), 'question': question, 'jurisdiction': scope,
                       'legal_as_of': None, 'input_type': 'text', 'input_context': {}, 'answer': packet}
                if question == first:
                    rows = [row]
                print(mode, name, answer.status, len(answer.claims), record['seconds'], flush=True)
            results.append({'name': name, 'rows': rows, 'turns': answers})
            Path(destination).parent.mkdir(parents=True, exist_ok=True)
            Path(destination).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    finally:
        service.close()

if __name__ == '__main__':
    main()
