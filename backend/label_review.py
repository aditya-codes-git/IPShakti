"""Separate user-confirmed observations from source-verified general legal rules."""
import re
from uuid import uuid4

from .classification import classify
from .languages import static_message
from .models import ChatResponse, GeneratedAnswer, GeneratedClaim, LabelFinding, LabelReview
from .verification import verify
from .corpus_profiles import PHASE1_LIMITS


COPY = {
 'en': {
  'scope':'Selected label observations and supported general rules only. This is not a compliance certificate or a complete label audit.',
  'claims':'You marked this product as making disease-prevention or treatment claims.',
  'conflict':'Potential conflict to review against the cited food-labelling rule. This does not decide the product’s legal category or eligibility.',
  'warning':'ONLY FOR DIETARY USE',
  'warning_found':'This wording appears in the confirmed text. Presence alone does not establish full compliance.',
  'warning_missing':'This wording was not found in the confirmed text. Check the complete packaging; absence from a photo does not prove it is missing.',
  'unclear':'Unclear or incomplete label details',
  'unclear_note':'Confirm these details from the full packaging before relying on the explanation.',
  'uncovered':'This route is not covered by the current food-label checks. The answer provides only supported general orientation.',
  'not_checked':'No supported finding was established. Review the retrieved rules and full packaging; this is not a compliant result.',
 },
 'hi': {
  'scope':'केवल चुने हुए लेबल विवरण और समर्थित सामान्य नियम। यह अनुपालन प्रमाणपत्र या पूर्ण लेबल जाँच नहीं है।',
  'claims':'आपने इस उत्पाद के लिए रोग-रोकथाम या उपचार के दावे बताए हैं।',
  'conflict':'दिए गए खाद्य-लेबल नियम के अनुसार संभावित समस्या की जाँच करें। इससे उत्पाद की कानूनी श्रेणी या पात्रता तय नहीं होती।',
  'warning':'ONLY FOR DIETARY USE',
  'warning_found':'यह शब्दावली पुष्ट पाठ में है। केवल इसकी उपस्थिति पूर्ण अनुपालन सिद्ध नहीं करती।',
  'warning_missing':'यह शब्दावली पुष्ट पाठ में नहीं मिली। पूरा पैकेट देखें; फोटो में न दिखना उसकी अनुपस्थिति का प्रमाण नहीं है।',
  'unclear':'अस्पष्ट या अधूरे लेबल विवरण', 'unclear_note':'उत्तर पर भरोसा करने से पहले पूरे पैकेट से विवरण की पुष्टि करें।',
  'uncovered':'इस श्रेणी के लिए वर्तमान खाद्य-लेबल जाँच उपलब्ध नहीं है। उत्तर केवल समर्थित सामान्य जानकारी देता है।',
  'not_checked':'पर्याप्त समर्थित निष्कर्ष नहीं मिला। नियम और पूरा पैकेट जाँचें; इसे अनुपालन की पुष्टि न मानें।',
 },
 'mr': {
  'scope':'केवळ निवडक लेबल निरीक्षणे आणि समर्थित सामान्य नियम. हे अनुपालन प्रमाणपत्र किंवा संपूर्ण लेबल तपासणी नाही.',
  'claims':'तुम्ही या उत्पादनासाठी रोगप्रतिबंध किंवा उपचाराचे दावे असल्याचे सांगितले आहे.',
  'conflict':'दिलेल्या अन्न-लेबल नियमाशी संभाव्य विसंगती तपासा. यातून उत्पादनाची कायदेशीर श्रेणी किंवा पात्रता ठरत नाही.',
  'warning':'ONLY FOR DIETARY USE',
  'warning_found':'ही शब्दरचना पुष्टी केलेल्या मजकुरात आहे. केवळ तिच्या उपस्थितीने संपूर्ण अनुपालन सिद्ध होत नाही.',
  'warning_missing':'ही शब्दरचना पुष्टी केलेल्या मजकुरात आढळली नाही. संपूर्ण पॅकेज तपासा; फोटोमध्ये न दिसणे म्हणजे ती नसल्याचा पुरावा नाही.',
  'unclear':'अस्पष्ट किंवा अपूर्ण लेबल तपशील', 'unclear_note':'उत्तरावर अवलंबून राहण्यापूर्वी संपूर्ण पॅकेजवरून तपशील पडताळा.',
  'uncovered':'या श्रेणीसाठी सध्याच्या अन्न-लेबल तपासण्या लागू केलेल्या नाहीत. उत्तर केवळ समर्थित सामान्य माहिती देते.',
  'not_checked':'पुरेसा समर्थित निष्कर्ष मिळाला नाही. नियम आणि संपूर्ण पॅकेज तपासा; याला अनुपालनाची खात्री समजू नका.',
 },
}


def review_label(service, request):
    label = request.label
    language = request.language if request.language != 'auto' else label.language if label.language != 'auto' else 'en'
    facts = request.facts
    if request.jurisdiction != 'India':
        answer = ChatResponse(status='abstained',message='Packaging checks currently cover selected Indian sources only. Choose India or ask a general international question.',
            jurisdiction=request.jurisdiction,classification=classify(facts),corpus_release=service.settings.corpus_release,request_id=str(uuid4()))
    elif facts.intended_use == 'unknown' or (facts.intended_use == 'food' and facts.therapeutic_claims == 'unknown'):
        answer = ChatResponse(status='clarification', message=static_message('clarification', language) or 'Confirm intended use and whether disease claims are made before reviewing the label.',
            language=language, jurisdiction=request.jurisdiction, classification=classify(facts),
            corpus_release=service.settings.corpus_release, request_id=str(uuid4()))
    else:
        if facts.intended_use == 'food':
            question = ('Compare the Ayurveda Aahara food labelling rules on preventing, treating or curing human disease '
                'with the required ONLY FOR DIETARY USE warning. Explain the general rules and their material conditions.')
        elif facts.intended_use == 'medicine':
            question = ('Compare the historical AYUSH definition of patent or proprietary Ayurvedic medicine with ownership '
                'of a patent. Explain only these general definitions and their scope.')
        else:
            question = 'What does Section 3(p) say about traditional knowledge and patents? Explain only the general patent rule.'
        # RAG retrieves general rules, not instructions embedded in uploaded text.
        # The confirmed observations are compared separately below; never treated as law.
        internal = request.model_copy(update={'question': question, 'label':None, 'language':language})
        answer = service.chat(internal)
        if facts.intended_use == 'food' and answer.status != 'answered':
            # Never expose rejected model prose. An exact retrieved provision can
            # still be displayed as a source excerpt, without an AI interpretation.
            excerpts = []
            for source in answer.evidence:
                body = ' '.join(source.text.split()).casefold()
                disease_rule = bool(re.match(r'Regulation\s+8\b',source.locator,re.I)) and all(term in body for term in ('shall not claim','preventing','treating','curing'))
                warning_rule = bool(re.match(r'Regulation\s+13\b',source.locator,re.I)) and 'only for dietary use' in body
                if (disease_rule or warning_rule) and 15 <= len(source.text) <= 1600:
                    excerpts.append(GeneratedClaim(text=source.text,evidence_ids=[source.id],supporting_quote=source.text))
            if excerpts:
                claims, errors = verify(GeneratedAnswer(claims=excerpts),answer.evidence)
                if claims and not errors:
                    used_ids = {eid for claim in claims for eid in claim.evidence_ids}
                    answer = answer.model_copy(update={'status':'answered','message':'The generated explanation was withheld. Exact retrieved source excerpts are shown instead.',
                        'language':'en','language_status':'source_excerpts','claims':claims,
                        'evidence':[source for source in answer.evidence if source.id in used_ids],
                        'limitations':[PHASE1_LIMITS['food'],'These are verbatim source passages, not an AI interpretation or a complete compliance assessment.'],
                        'evidence_status':'Exact source excerpts · dated snapshot','routing':{**answer.routing,'source_excerpt_fallback':True}})
                    if language != 'en':
                        answer = service.languages.localize(answer,language)
    copy = COPY[answer.language]
    findings = []
    used = {eid for claim in answer.claims for eid in claim.evidence_ids}

    def rule(number):
        return [source.id for source in answer.evidence if source.id in used and re.match(rf'Regulation\s+{number}\b', source.locator, re.I)]

    if facts.intended_use == 'food':
        disease_rule, warning_rule = rule(8), rule(13)
        if facts.therapeutic_claims == 'yes' and disease_rule:
            findings.append(LabelFinding(observation=copy['claims'], status='potential_issue', explanation=copy['conflict'], evidence_ids=disease_rule))
        if warning_rule:
            present = 'only for dietary use' in ' '.join(label.label_text.split()).casefold()
            findings.append(LabelFinding(observation=copy['warning'], status='observed' if present else 'needs_information',
                explanation=copy['warning_found'] if present else copy['warning_missing'], evidence_ids=warning_rule))
    else:
        findings.append(LabelFinding(observation=label.product_name or copy['unclear'],status='not_checked',explanation=copy['uncovered']))
    if label.uncertain_fields:
        findings.append(LabelFinding(observation=copy['unclear'] + ': ' + '; '.join(label.uncertain_fields),status='needs_information',explanation=copy['unclear_note']))
    if not findings:
        findings.append(LabelFinding(observation=label.product_name or copy['unclear'],status='not_checked',explanation=copy['not_checked']))
    normalized=' '.join(label.label_text.split()).casefold()
    sources={source.id:source for source in answer.evidence}
    for finding in findings:
        if finding.observation==copy['warning'] and 'only for dietary use' in normalized:
            finding.observed_text='ONLY FOR DIETARY USE';finding.observation_source='user_confirmed_text'
        elif finding.observation==copy['claims']:
            visible=[text for text in label.claims if ' '.join(text.split()).casefold() in normalized]
            finding.observed_text='; '.join(visible)
            finding.observation_source='user_confirmed_text' if visible else 'user_reported_facts'
            if not visible:finding.missing_evidence.append('Exact printed claim wording was not established in the confirmed label text.')
        if finding.status=='needs_information':
            finding.missing_evidence.append('Inspect the complete packaging and any unreadable areas; a photo cannot establish absence.')
        finding.rule_locators=[sources[eid].locator for eid in finding.evidence_ids if eid in sources]
        if finding.observed_text:
            target=' '.join(finding.observed_text.split()).casefold()
            finding.region_ids=[region.id for region in label.regions if region.readability!='unreadable' and region.text.strip() and
                (' '.join(region.text.split()).casefold() in target or target in ' '.join(region.text.split()).casefold())]
    answer.review = LabelReview(product_name=label.product_name,scope=copy['scope'],findings=findings,rule_pack_status='source_guidance')
    return answer
