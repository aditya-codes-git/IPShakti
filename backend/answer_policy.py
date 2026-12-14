"""One scope per request. A model can propose topics but cannot grant access to another layer."""
from dataclasses import dataclass
import re
from uuid import uuid4

from .classification import classify
from .models import ChatResponse, Jurisdiction, ProductFacts
from .verification import source_quote


@dataclass(frozen=True)
class Scope:
    jurisdiction: Jurisdiction

    def permits(self, topic):
        from .domain_scope import INTERNATIONAL, INDEXED, DIRECTORY
        return (topic in INDEXED or topic in DIRECTORY) and ((topic in INTERNATIONAL) == (self.jurisdiction == 'International'))

    def conflict(self, text):
        international = re.search(
            r'\b(?:pct|patent cooperation|(?:international|worldwide|global) patent|trips|nagoya protocol|'
            r'budapest treaty|(?:madrid|hague) (?:system|agreement|protocol)|gratk|'
            r'convention on biological diversity)\b', text, re.I)
        domestic = re.search(
            r'\b(?:indian patents?|patents? act|section\s+\d|fssai|ayurveda aaha?ra?|'
            r'biological diversity act|ip india|nba|ayush rules?)\b', text, re.I)
        return bool(international if self.jurisdiction == 'India' else domestic)

    def switch(self, release, language='en'):
        other = 'International' if self.jurisdiction == 'India' else 'India'
        message = {'hi':f'उस प्रश्न के लिए {other} चुनें। दोनों क्षेत्रों के प्रश्न अलग-अलग पूछें।',
                   'mr':f'त्या प्रश्नासाठी {other} निवडा. प्रत्येक क्षेत्राबद्दल स्वतंत्र प्रश्न विचारा.',
                   'hi-Latn':f'Us sawaal ke liye {other} chunein. Dono kshetron ke sawaal alag poochhein.'}.get(
                       language, f'Choose {other} for that part of the question. Ask about each jurisdiction separately to keep the sources distinct.')
        return ChatResponse(status='abstained', jurisdiction=self.jurisdiction, language=language, message=message,
            classification=classify(ProductFacts()), request_id=str(uuid4()), corpus_release=release,
            retrieval={'mode':'not_run'}, routing={'question_intent':'scope_switch'})


def conversational_reply(question, language):
    """Never publish the interpreter's free-form response."""
    if re.fullmatch(r'\s*(?:hello|hi|hey|namaste|नमस्ते|नमस्कार|thanks?|thank you)[.!?\s]*',question,re.I):
        return {'hi':'नमस्ते! आप क्या जानना चाहते हैं?', 'mr':'नमस्कार! तुम्हाला काय जाणून घ्यायचे आहे?',
                'hi-Latn':'Namaste! Aap kya jaanna chahte hain?'}.get(language, 'Hello! What would you like to discuss?')
    if re.fullmatch(r'\s*(?:help|what can you do|how (?:do i|can i) use (?:this|ipshakti))[?.!\s]*',question,re.I):
        return {'hi':'क्षेत्र चुनें और आयुर्वेद से संबंधित प्रश्न पूछें।',
                'mr':'क्षेत्र निवडा आणि आयुर्वेदाशी संबंधित प्रश्न विचारा.',
                'hi-Latn':'Kshetra chunein aur Ayurveda se juda sawaal poochhein.'}.get(
                    language, 'Choose a jurisdiction and ask about Ayurveda, intellectual property or product rules.')
    # Preserve the existing harmless arithmetic shortcut without accepting model prose.
    product = re.fullmatch(r'\s*(?:what is )?(\d{1,9})\s*(?:multiplied by|times|[x*×])\s*(\d{1,9})[? .]*',question,re.I)
    if product:
        return str(int(product[1]) * int(product[2]))
    return None


def intake_only(question, options):
    """Reject declarative introductions, links and legal determinations in planner-supplied intake."""
    if not question.strip().endswith(('?', '？')):
        return False
    return not any(re.search(
        r'https?://|[.!?।]\s+\S|\b(?:must|shall|prohibited|mandatory|guaranteed|'
        r'(?:is|are|was|were)\s+(?:legally\s+)?(?:approved|permitted|eligible|required|exempt|illegal))\b',
        value, re.I) for value in [question,*options])


def valid_packet(data, jurisdiction):
    """Validate a serialized packet on reuse, including each source attached to each claim."""
    if data.get('jurisdiction', jurisdiction) != jurisdiction:
        return False
    rows = data.get('evidence', [])
    sources = {e['id']:e for e in rows}
    if len(rows) != len(sources) or any(e.get('jurisdiction') != jurisdiction for e in rows):
        return False
    if data.get('status') != 'answered' and data.get('claims'):
        return False
    for claim in data.get('claims', []):
        keys = claim.get('evidence_ids')
        if not isinstance(keys, list) or not keys or not all(isinstance(key, str) for key in keys):
            return False
        if not claim.get('supporting_quote'):
            return False
        citations = claim.get('citation_spans')
        if citations is not None:
            if not isinstance(citations, dict) or set(citations) != set(keys) or len(keys) != len(citations):
                return False
            for key in keys:
                quotes = citations[key]
                if (key not in sources or not isinstance(quotes, list) or not quotes
                        or any(not isinstance(q, str) or not q.strip() or q not in sources[key].get('text', '')
                               for q in quotes)):
                    return False
            if claim['supporting_quote'] != citations[keys[0]][0]:
                return False
            continue
        for key in keys:
            if key not in sources or not source_quote(claim['supporting_quote'], sources[key].get('text','')):
                return False
    return True


def reusable(data, jurisdiction):
    if not data or not valid_packet(data, jurisdiction):
        return False
    routing = data.get('routing') or {}
    if (routing.get('dialogue') or {}).get('kind') == 'general' and not routing.get('fixed_reply'):
        return False
    return True


def screen_history(row):
    """Keep the user's turn. Withhold an unsafe legacy answer without modifying the database."""
    if row.get('answer') and not reusable(row['answer'], row['jurisdiction']):
        row['answer'] = None
        row['status'] = 'failed'
        row['error'] = 'This earlier response failed the current source or jurisdiction checks. Please retry.'
    return row


def enforce_packet(answer, jurisdiction):
    if valid_packet(answer.model_dump(), jurisdiction):
        return answer
    return ChatResponse(status='abstained', jurisdiction=jurisdiction,
        classification=classify(ProductFacts()), request_id=answer.request_id, corpus_release=answer.corpus_release,
        message='The sources could not be verified for this jurisdiction. Please retry.',
        routing={'failure_stage':'evidence_boundary'})
