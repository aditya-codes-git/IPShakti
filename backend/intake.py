"""Structured navigation on the existing owned clarification channel."""
import re
from uuid import uuid4

from fastapi import HTTPException
from .assessment import assess
from .conversation_memory import compatible_rows
from .review_language import COPY
from .models import ChatResponse, ClarificationQuestion, Classification, IssueCoverage, ProductFacts

OPTIONS = {
    'intended_use': ('medicine','food','cosmetic','research'),
    'formulation_basis': ('authoritative_unchanged','authoritative_modified','purified_fraction','new'),
    'actor': ('cultivator','company','researcher','practitioner'),
    'control': ('domestic','foreign','mixed'),
    'resource': ('plant','animal','microbial','mixed'),
    'source': ('cultivated','wild','mixed'),
    'ip_stage': ('none','filing','granted','commercialisation'),
    'recipient': ('domestic','foreign'),
    'food_type': ('recipe','supplement','other'),
    'asset': ('invention','brand','packaging','other'),
}
for key in ('method_changed','ingredient_substitution','new_indication','listed_ingredients',
            'therapeutic_claims','commercial_use','community_knowledge','transfer','origin_certificate',
            'prior_disclosure','collaborators','traditional_basis','standardised','ingredient_review'):
    OPTIONS[key]=('yes','no')

PROMPTS = {
    'intended_use':'What is the main purpose of the product?',
    'therapeutic_claims':'Do you plan to claim treatment or prevention of a disease?',
    'formulation_basis':'How does the preparation compare with an authoritative recipe?',
    'method_changed':'Did the preparation method change?',
    'ingredient_substitution':'Did you substitute any ingredient?',
    'new_indication':'Is the intended use different from the text?',
    'text_edition':'Which book and edition describe this formula?',
    'listed_ingredients':'Are all ingredients listed in the relevant authoritative texts?',
    'innovation':'What changed in broad terms, without revealing confidential details?',
    'administration':'How will the product be administered?',
    'safety_evidence':'What safety and effectiveness evidence is available?',
    'standardised':'Is the extract a purified, standardised fraction?',
    'constituents':'How many constituents have been identified and quantified?',
    'food_type':'How do you plan to present the food?',
    'recipe_source':'Which recipe or schedule are you relying on?',
    'function':'What effect will the product claim?',
    'presentation':'What form will the product take?',
    'ingredient_review':'Have the ingredients been checked against the proposed use?',
    'research_purpose':'What is the research objective?',
    'actor':'Who obtains the resource?',
    'control':'Who controls the organisation accessing the resource?',
    'resource':'Which type of biological resource is involved?',
    'origin':'Where did the resource originate?',
    'source':'How was the resource sourced?',
    'community_knowledge':'Is community knowledge involved?',
    'access_date':'When was the resource first accessed?',
    'use':'What will the resource be used for?',
    'commercial_use':'Is commercial use planned?',
    'transfer':'Will material or research results be transferred?',
    'recipient':'Where is the recipient based?',
    'ip_stage':'What stage has the IP application reached?',
    'origin_certificate':'Do you have documentation certifying cultivated origin?',
    'asset':'What do you want to protect? For other assets, type a short description.',
    'prior_disclosure':'Has the work been publicly disclosed?',
    'collaborators':'Did other people or organisations contribute?',
    'traditional_basis':'Does the work rely on traditional knowledge?',
    'proposed_wording':'What claim are you considering for the label or advertisement?',
    'confirmed_label':'Which words are already printed on the label?',
}
TITLES = {'product':'Product route','ip':'IP and traditional knowledge','abs':'Access and benefit sharing',
          'marketing':'Labelling and advertising'}
HINTS = {
    'classical':'Compare the formula and method with the cited edition.',
    'proprietary':'Check the listed ingredients and deviations. Patent ownership remains a separate question.',
    'new_drug':'Check the nature of the change and supporting safety and efficacy evidence.',
    'phytopharmaceutical':'Check the fraction, constituent profile and administration route.',
    'food':'Compare food, Ayurveda Aahara and supplement criteria.',
    'cosmetic':'Check the intended effect and wording against medicinal uses.',
    'research':'Separate research, transfer and future commercial activities.',
    'unresolved':'The supplied facts do not establish a single route. Review any conflicting claims or changes.',
}
HINT_BY_DOMAIN = {
    'ip':'Check prior art, traditional sources, disclosure dates, ownership and the specific asset.',
    'abs':'Check the authority, access date, transfers, origin documents, forms and benefit-sharing terms.',
    'marketing':'Check the proposed claim separately from the printed label and applicable advertising rules.',
}


BASIS_LABELS = {
    'authoritative_unchanged':'Unchanged formula and method from an authoritative text',
    'authoritative_modified':'Modified formula or method from an authoritative text',
    'purified_fraction':'Purified botanical fraction',
    'new':'New formulation',
}


def decode(key, text):
    clean = ' '.join(text.lower().split())
    if clean in ('unknown','unsure','not sure',"don't know",'i donâ€™t know',"i don't know"):
        return 'unknown'
    if key not in OPTIONS:
        return text.strip() or 'unknown'
    if key=='formulation_basis':
        for value,label in BASIS_LABELS.items():
            if clean==label.lower():
                return value
    for option in OPTIONS[key]:
        if clean==option.replace('_',' '):
            return option
    if key=='asset':
        for word in ('variety','geographical indication','gi','trade secret','copyright','design','know-how','trademark'):
            if clean==word:
                return word
        return 'other'
    return 'unknown'


def question(key, language='en'):
    if language in COPY:
        prompt, choices = COPY[language][key]
        return ClarificationQuestion(id='review_'+key, question=prompt,
            options=choices+[COPY[language]['unknown']] if choices else [])
    choices=[v.replace('_',' ').capitalize() for v in OPTIONS.get(key,())]
    if key=='formulation_basis':
        choices=list(BASIS_LABELS.values())
    return ClarificationQuestion(id='review_'+key,question=PROMPTS[key],
                                 options=choices+['Not sure'] if choices else [])


def short_reply(key, text, language):
    """Only consume complete, unambiguous responses to the pending field."""
    clean = ' '.join(text.casefold().replace('’', "'").split()).rstrip('.!।')
    if clean in ("i'm not sure", "i am not sure", "i don't know", "not sure", "unsure", "unknown",
                 COPY.get(language, {}).get('unknown','not sure').casefold()):
        return 'unknown'
    if key not in OPTIONS:
        if key=='proposed_wording':
            quote = re.fullmatch(r'(?:the label (?:says|will say) )?["“]([^"”]{1,300})["”]', text.strip(), re.I)
            if quote:
                return quote[1]
        return
    for lang in (language, 'en'):
        if lang in COPY and key not in COPY[lang]:
            continue
        for label, value in zip(question(key, lang).options, OPTIONS[key]):
            if label.casefold() == clean:
                return value
    if key == 'intended_use':
        use = re.fullmatch(r"(?:(?:it's|it is|(?:i|we) (?:(?:want|plan) to )?(?:sell|market) it as|as) )?(?:a )?(food|medicine|cosmetic|research)", clean)
        if use:
            return use[1]
    if key == 'therapeutic_claims':
        if re.fullmatch(r"(?:no,? )?(?:(?:i|we) make )?no (?:disease|medical|therapeutic|health) claims?", clean):
            return 'no'
        if clean in ('yes, we do','yes, i do'):
            return 'yes'
    if key == 'formulation_basis' and clean in ('new recipe','a new recipe','a new formulation'):
        return 'new'


def pending_reply(request, rows, text):
    compatible = compatible_rows(request, rows)
    if request.jurisdiction != 'India' or not compatible or request.clarification_reply:
        return
    answer = compatible[0].get('answer') or {}
    plan = (answer.get('context') or {}).get('assessment_v2') or {}
    keys = plan.get('questions', [])
    if answer.get('status') == 'clarification' and plan.get('guided') and len(keys) == 1:
        if keys[0]=='proposed_wording' and text!=request.question:
            return  # Never replace a user's proposed wording with a translation.
        value = short_reply(keys[0], text, answer.get('language','en'))
        if value is not None:
            return {keys[0]:value}


def navigation(text, state):
    """Fast path for navigation only. Leave substantive or mixed questions to the planner."""
    clean = ' '.join(text.casefold().replace('’', "'").split()).rstrip('?.!')
    if state.get('guided'):
        for domain, topic in (
            ('ip', r'protecting (?:it|this product)|ip protection|intellectual property'),
            ('abs', r'abs|benefit[- ]sharing|sharing benefits(?: with growers)?'),
            ('marketing', r'(?:the )?wording on (?:my|our|the) label|advertising|labelling|marketing'),
        ):
            if re.fullmatch(r'(?:what|how) about (?:'+topic+r')', clean):
                return domain, {}
    product = r'(?:my|our|this) (?:(?:ayurvedic|herbal|herb|skin|hair|plant-based) ){0,3}(?:product|formulation|capsules?|tablets?|cream|oil|powder|drink|tea|syrup|tonic)'
    prefix = r'(?:(?:i|we) (?:sell|market) it as (?:a )?(food|medicine|cosmetic)\. )?'
    verb = r'(?:(?:can|could|would) you )?(?:please )?(?:help (?:me|us) (?:figure out how to )?)?classify'
    match = re.fullmatch(prefix + rf'(?:(?:{verb}|how (?:do|can) (?:i|we) classify) {product}|(?:which|what) category does {product} (?:belong to|fall (?:into|under)))', clean)
    if match:
        return 'product', {'intended_use':match[1]} if match[1] else {}


def guided(request, rows, parent, release, normalized=None, language=None, *, semantic=False):
    if request.jurisdiction!='India':
        return
    text = normalized or request.question
    compatible=compatible_rows(request,rows)
    previous=compatible[0] if compatible else None
    prior=((previous or {}).get('answer') or {}).get('context') or {}
    state=prior.get('assessment_v2',{})
    start=re.fullmatch(r'(?:please )?(?:assess|review|check|classify) (?:my |our |this )?(product|formulation|abs|ip|marketing)(?: risks?| obligations?| checklist)?[.? !]*',request.question.strip(),re.I)
    correction=re.fullmatch(r'(?:correct|change|update) ([a-z _]+?)(?: to |: )(.+)',request.question.strip(),re.I)
    updates={}
    from .conversation_context import corrections
    natural=corrections(text) if state.get('guided') and '?' not in text else {}
    reply=pending_reply(request,rows,text)
    compact=state.get('compact',False)
    language=language or request.language
    if language=='auto':
        language=((previous or {}).get('answer') or {}).get('language','en') if state else 'en'
    if parent:
        saved=(parent['answer'].get('context') or {}).get('assessment_v2',{})
        if not saved.get('guided'):
            return
        if not previous or previous['id']!=parent['id']:
            raise HTTPException(409,'Use the latest product questions to avoid overwriting a correction.')
        focus=saved['focus']
        for item in request.clarification_reply.answers:
            key=item.question_id.removeprefix('review_')
            value=short_reply(key,item.answer,parent['answer'].get('language','en'))
            updates[key]=value if value is not None else decode(key,item.answer)
    elif reply:
        focus=state['focus']
        updates=reply
    elif natural:
        updates=natural
        focus=state["focus"]
    elif correction and state.get('guided'):
        key=correction[1].lower().replace(' ','_')
        if key not in PROMPTS:
            return
        updates[key]=decode(key,correction[2])
        focus=state['focus']
    elif start:
        compact=False
        focus=start[1].lower().replace('formulation','product')
        if focus=='product' and 'this' not in request.question.lower():
            previous=None
            state={}
    else:
        intent=('product',{}) if semantic else navigation(text,state)
        if not intent:
            return
        focus,updates=intent
        compact=True
        if focus=='product' and 'this ' not in text.lower():
            previous=None
            state={}
    supplied=dict(state.get('facts',{}))
    if not parent:
        # The composer can retain a previous form after a correction in chat.
        for key,value in request.facts.model_dump().items():
            if not state and compatible and value==(compatible[0].get('facts') or {}).get(key):
                continue
            if value!='unknown' and key not in supplied:
                supplied[key]=value
    if 'intended_use' in updates and supplied.get('intended_use') not in (None,updates['intended_use']):
        # Preserve the physical recipe, discard interpretations tied to prior positioning.
        for key in ('new_indication','function','food_type','therapeutic_claims','proposed_wording'):
            if key not in updates:
                supplied.pop(key,None)
    if 'formulation_basis' in updates and supplied.get('formulation_basis') not in (None,updates['formulation_basis']):
        from .assessment import ROUTES
        for key in ROUTES[state.get('route','unresolved')]:
            supplied.pop(key,None)
    for parent_key,dependent in [('transfer','recipient'),('source','origin_certificate'),('actor','control')]:
        if parent_key in updates and parent_key in supplied and updates[parent_key]!=supplied[parent_key]:
            supplied.pop(dependent,None)
    supplied.update(updates)
    legacy=ProductFacts(**{k:v for k,v in supplied.items() if k in ProductFacts.model_fields})
    plan=assess(legacy,supplied,focus)
    plan['guided']=True
    plan['compact']=compact or language in COPY
    plan['revision']=state.get('revision',0)+1
    plan['updated']=sorted(updates)
    plan['invalidated']=sorted(set(state.get('facts',{}))-set(supplied))
    # Collect a single independent batch. A second batch is justified only by
    # a newly selected branch. Never keep asking while authority is missing.
    batch=plan['questions']
    if focus!='abs' and parent and not set(updates).intersection({'intended_use','formulation_basis','therapeutic_claims'}):
        batch=[]
    if correction or natural:
        batch=[key for key in batch if key in ProductFacts.model_fields]
    if plan['compact']:
        decisive={'product':set(ProductFacts.model_fields), 'ip':{'asset'}, 'abs':{'actor'},
                  'marketing':{'proposed_wording'}}
        batch=[key for key in batch if key in decisive[focus]][:1]
    plan['questions']=batch
    questions=[question(k,language) for k in batch]
    hint=HINTS[plan['route']]
    check=HINT_BY_DOMAIN.get(focus,hint)
    if batch==['intended_use']:
        check='Start with the intended use so I can narrow the product route.'
    elif batch==['formulation_basis']:
        check='The relationship to an authoritative formula determines which comparison to make.'
    elif batch==['therapeutic_claims']:
        check='Disease claims can conflict with the proposed use.'
    message=(check+' These details narrow the review. Choose Not sure if needed. Omit confidential formulas.'
             if questions else check+' I cannot verify a decision from the reviewed sources available. '
             'Take the open checks to an IP or regulatory facilitator.')
    if questions and plan['compact']:
        message='Answer in your own words or choose an option. Leave out confidential details.'
    if not questions and plan['compact'] and focus=='product' and plan['route']!='unresolved':
        route={'classical':'classical medicine', 'proprietary':'proprietary medicine',
               'new_drug':'new drug', 'phytopharmaceutical':'phytopharmaceutical',
               'food':'food', 'cosmetic':'cosmetic', 'research':'research'}[plan['route']]
        message=f'A starting point for review is the {route} category. '+message
    answer=ChatResponse(status='clarification' if questions else 'abstained',message=message,
        jurisdiction='India',language=language,classification=Classification(category='Product review',rationale=hint),
        facts_used=legacy,request_id=str(uuid4()),corpus_release=release,clarification_questions=questions,
        routing={'question_intent':'guided_assessment'},retrieval={'mode':'not_run'})
    if not questions:
        from .service import PORTALS
        portals={'abs':['biodiversity'],'ip':['patent'],'marketing':['food' if plan['route']=='food' else 'ayush']}
        if plan['compact']:
            portals['product']={'food':['food'],'classical':['ayush'],'proprietary':['ayush']}.get(plan['route'],[])
            if supplied.get('asset')!='invention':
                portals['ip']=[]
        for portal in portals.get(focus,['patent','biodiversity']):
            answer.next_steps.extend(PORTALS[portal])
    return answer,plan,previous if state else None


def display_checks(answer,plan):
    for domain,item in plan['checks'].items():
        note=HINTS[plan['route']] if domain=='product' else HINT_BY_DOMAIN[domain]
        if domain=='ip':
            asset=plan['facts'].get('asset')
            if asset in ('gi','geographical indication'):
                note='Check geographical origin, product specifications and authorised user records.'
            elif asset in ('trade secret','know-how'):
                note='Check confidentiality safeguards and prior disclosure of know-how.'
            elif asset=='variety':
                note='Check variety identity, breeder contributions and registration records.'
            elif asset in ('design','copyright'):
                note='Distinguish original expression, visual appearance and functional features.'
            elif asset=='trademark':
                asset='brand'
            note={'brand':'Check the proposed name, logo and similar marks.',
                  'packaging':'Separate package appearance, original artwork and brand elements.',
                  'invention':'Compare the claimed change with prior art and traditional sources.'}.get(asset,note)
        if domain=='abs':
            if plan['facts'].get('recipient')=='foreign' or plan['facts'].get('control')=='foreign':
                note+=' Review foreign control and recipient details before any transfer.'
            if plan['facts'].get('ip_stage')=='filing':
                note+=' Check filing and grant dates separately.'
        if item['missing']:
            missing=item['missing']
            note+=' Still unknown: '+', '.join(k.replace('_',' ') for k in missing[:3])
            note+=f' and {len(missing)-3} more.' if len(missing)>3 else '.'
        answer.coverage.append(IssueCoverage(id='review_'+domain,title=TITLES[domain],
                                             status='coverage_gap',note=note))


def attach_reviewed(repo, request, answer, plan):
    from .release_gate import ReviewedClause
    from .repository import evidence_from_row
    from .models import VerifiedClaim
    if plan['route']=='unresolved' or request.jurisdiction!='India':
        return
    matches=[]
    try:
        for row in repo.reviewed_clauses(request.legal_as_of,plan['route']):
            clause=ReviewedClause.model_validate(row['rule'])
            clause.validate_source(dict(row,original_text=row['text']))
            if clause.route!=plan['route'] or not all(plan['facts'].get(k)==v for k,v in clause.when.items()):
                continue
            matches.append((clause,evidence_from_row(row)))
    except Exception:
        answer.message='The reviewed sources could not be checked. Please retry.'
        answer.status='unavailable'
        return
    if not matches:
        return
    manifests={e.provenance.get('manifest') for _,e in matches}
    if len(manifests)!=1 or None in manifests or len(matches)>8:
        answer.message='The source selection changed or requires a narrower review.'
        return
    answer.retrieval.update(mode='reviewed_clauses',manifest=manifests.pop())
    answer.message='These excerpts match your reported details. A facilitator still needs to check applicability.'
    answer.status='answered'
    answer.evidence_status='Reviewed excerpts only'
    for clause,evidence in matches:
        issue=next(i for i in answer.coverage if i.id=='review_'+clause.domain)
        issue.status='partial'
        issue.claim_indices.append(len(answer.claims))
        issue.evidence_ids.append(evidence.id)
        plan['checks'][clause.domain]['status']='partial'
        if evidence.id not in {e.id for e in answer.evidence}:
            answer.evidence.append(evidence)
        answer.claims.append(VerifiedClaim(text=clause.quote,supporting_quote=clause.quote,evidence_ids=[evidence.id]))
