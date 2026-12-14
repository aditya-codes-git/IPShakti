import re

from .models import Evidence, GeneratedAnswer, VerifiedClaim
from .telemetry import observed


LEGAL_CONCEPTS = (
    r'\b(?:deposits?|deposited|depositary|depository|depositing)\b',
    r'\b(?:novelty|anticipat\w*|prior art|previously published|new invention)\b',
    r'\b(?:inventive step|obvious\w*|non-obvious\w*)\b',
    r'\b(?:inclusion|includ\w* in (?:a |the )?list|request\w* to (?:add|include))\b',
)


_NUMBER_WORDS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
_DURATION = re.compile(
    r'\b(?:(within|earlier than|later than|at least|at most|more than|less than)\s+)?'
    r'((?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)[ -](?:one|two|three|four|five|six|seven|eight|nine)|'
    r'\d+(?:\.\d+)?|' + '|'.join(_NUMBER_WORDS) +
    r')[ -]+((?:working |business |calendar )?(?:hour|day|week|month|year))s?\b'
    r'(?:\s+(before|after|from|following|prior to)\b)?')


def unsupported_period(claim, quote):
    """A term in a proviso does not establish a different deadline in the main rule."""
    def periods(text):
        for bound,count,unit,relation in _DURATION.findall(text):
            value = str(_NUMBER_WORDS.index(count)) if count in _NUMBER_WORDS else count
            yield bound, value, unit, {'prior to':'before','following':'after'}.get(relation,relation)
    available = list(periods(quote))
    # Each duration needs its own basis. Order the most constrained matches
    # first so a general term cannot consume the only matching qualified one.
    for bound,value,unit,relation in sorted(periods(claim),
            key=lambda item: bool(item[0])+bool(item[3]),reverse=True):
        for i,(b,n,u,r) in enumerate(available):
            if value == n and unit == u and (not relation or relation == r) and (not bound or bound == b):
                available.pop(i)
                break
        else:
            return True
    return False


def unsupported_entitlement(claim, quote):
    """A downstream entitlement or silence cannot prove a right to obtain protection."""
    if re.search(r"\b(?:does not (?:limit|restrict|exclude|prohibit)|no (?:express )?(?:bar|restriction|prohibition)|silent on)\b", claim):
        if claim in quote:
            return False
        if not re.search(r"\b(?:without restriction|unrestricted|no restriction|shall not restrict|does not restrict)\b", quote):
            return True
    # A remedy or a holder's power presupposes a right. Neither establishes
    # that an individual asset qualifies for protection.
    outcome = r'\b(?:is|are|will be|automatically (?:is|are)) (?:automatically )?(?:protected|eligible|registrable|patentable|covered by|entitled to protection)\b'
    downstream = r'\b(?:infring\w*|remed(?:y|ies)|damages|exclusive rights?|registered proprietor|patentee)\b'
    if re.search(outcome,claim) and re.search(downstream,quote) and not re.search(outcome,quote):
        return True
    # A negative ground is not a sufficient condition for protection.
    if (re.search(r'\b(?:can|may|will|could) be (?:protected|registered|granted)\b',claim)
            and re.search(r'\b(?:refusal|shall not be registered|grounds for rejection)\b',quote)
            and not re.search(r'\b(?:may|shall|can) be (?:protected|registered|granted)\b',quote)):
        return True
    # A list of necessary tests is not affirmative support for an individual outcome.
    if re.search(r'\b(?:may|can|could|will|would)\s+(?:be\s+)?(?:patentable|registrable|eligible|qualify|obtain|secure)\b', claim):
        if not re.search(r'\b(?:patentable|registrable|eligible|qualifies for|obtain|secure|entitled)\b',quote):
            return True
    acquisition = r"\b(?:apply for|obtain|secure|qualif\w* for|eligible for|entitled to (?:apply|register)|can be (?:patented|registered))\b"
    granted = r"\b(?:patentee|registered (?:proprietor|holder|owner)|exclusive right|rights? conferred)\b"
    return bool(re.search(acquisition,claim) and re.search(granted,quote)
                and not re.search(acquisition,quote))


def weakened_duty(claim, quote):
    """Check the same named actor, not an applicant's option versus an official's duty."""
    for actor,verb in re.findall(r'\b(?:the|an?) ([a-z]+(?: [a-z]+){0,2}?) may\b(?! not)(?: ([a-z]+))?',claim):
        explicit = r'\b(?:the|an?) ' + re.escape(actor)
        # A mandatory grant of an entitlement is not a duty to exercise it.
        # Only remove an affirmative grant to this actor for this exact verb.
        grant = (explicit + r' shall(?:, [^,.;]{1,160},)? be entitled to '
                 r'(?:(?:one|an?) opportunity to )?' + re.escape(verb) + r'\b')
        duties = re.sub(grant, '', quote) if verb else quote
        if (re.search(explicit + r' (?:must|shall)\b',duties)
                and not re.search(explicit + r' may\b',quote)):
            return True
    return False


def conflicting_branches(claim, quote):
    """Detect explicit alternative conditions whose distinct actions got combined."""
    # A positive alternative cannot be inserted into a negative-only condition.
    for verb in re.findall(r'\b(?:has|have|had|is|are|was|were) not (?:been |so |yet )*([a-z]+ed)\b',quote):
        affirmative = r'\b(?:is|are|was|were|(?:has|have|had) been) '+verb
        if re.search(affirmative+r'\s+or\b',claim) and not re.search(affirmative+r'\b',quote):
            return True
    # Repeated parallel headings establish separate scopes. An action occurring
    # only under a sibling heading cannot be assigned to the other branch.
    branches = re.split(r'\([a-z0-9]+\)\s+(?=where\b|if\b|when\b)',quote)
    if len(branches)<3:
        return False
    headings=[]
    for fragment in branches[1:]:
        match=re.match(r'((?:where|if|when) [^,;]{1,90}?\bis (?:a|an) )([a-z]+),',fragment)
        if not match:
            return False
        headings.append((match[1],match[2],fragment[match.end():]))
    if len({h[0] for h in headings})!=1:
        return False
    def actions(text):
        return set(re.findall(r'\b[a-z]{2,}ing\b',text))
    for _,subject,body in headings:
        if re.search(r'\b'+subject+r'\b',claim):
            other=set().union(*(actions(b) for _,s,b in headings if s!=subject))
            if (actions(claim) & other) - actions(body) - actions(branches[0]):
                return True
    return False


def misplaced_exception(claim, quote):
    """An exception referring back to a specific branch cannot qualify a different one."""
    premise, delimiter, _ = claim.partition(' unless ')
    if not delimiter:
        return False
    source, delimiter, condition = quote.partition(' unless such ')
    if not delimiter:
        return False
    # The exact repeated noun phrase identifies an antecedent. If ambiguous,
    # leave it to semantic review. Never infer extra exceptions from silence.
    words = re.findall(r'[a-z]+', condition)
    for length in range(min(5,len(words)),0,-1):
        phrase = r'\b' + ' '.join(words[:length]) + r'\b'
        antecedents = list(re.finditer(phrase,source))
        if len(antecedents)==1:
            return not re.search(phrase,premise) and bool(re.search(r'\bor\b',source[:antecedents[0].start()]))
        if antecedents:
            break
    return False


def independent_groups(answer, evidence, metadata):
    if answer.abstain:
        return []
    grouped={}
    allowed={item['id']:set(item['evidence_ids']) for item in metadata}
    for claim in answer.claims:
        ids=getattr(claim,'issue_ids',[])
        if len(ids)!=1 or ids[0] not in allowed:
            return []
        grouped.setdefault(ids[0],[]).append(claim)
    if len(grouped)<2:
        return []
    result=[]
    for issue,group in grouped.items():
        if all(set(c.evidence_ids)<=allowed[issue] for c in group):
            verified,_=verify(answer.model_copy(update={'claims':group}),evidence)
            result.extend(verified)
    return result


def addresses_request(question, claims, evidence):
    """A nearby provision cannot stand in for the entire subject of a question."""
    used={ident for claim in claims for ident in claim.evidence_ids}
    text=normalize(' '.join(item.text for item in evidence if item.id in used))
    required=[pattern for pattern in LEGAL_CONCEPTS if re.search(pattern,normalize(question))]
    return not required or any(re.search(pattern,text) for pattern in required)


def normalize(text: str) -> str:
    return ' '.join(text.split()).casefold()


def reference_text(text: str) -> str:
    # A sub-section is not a standalone Section. PDF text may insert spaces
    # around the hyphen; normalize only this structural reference spelling.
    return re.sub(r'\bsub\s*[-\u2010-\u2015]?\s*(section|rule|regulation)\b', r'sub\1', normalize(text))


def source_quote(quote: str, text: str) -> str | None:
    """Resolve typography-equivalent quotes to a verbatim contiguous source span.

    Only existing whitespace/case tolerance and straight/curly quotation marks
    are equivalent. Words, numbers, negations, dashes and other punctuation stay
    significant. Returned text always comes from the original evidence.
    """
    typography = str.maketrans({'‘': "'", '’': "'", '“': '"', '”': '"'})
    chars, positions = [], []
    for index, char in enumerate(text):
        for folded in char.translate(typography).casefold():
            if folded.isspace():
                if not chars or chars[-1] == ' ':
                    continue
                folded = ' '
            chars.append(folded)
            positions.append(index)
    wanted = normalize(quote.translate(typography))
    offset = ''.join(chars).find(wanted) if wanted else -1
    if offset < 0:
        return None
    return text[positions[offset]:positions[offset + len(wanted) - 1] + 1]


def pinpoint_supported(locator: str, source: Evidence) -> bool:
    parent = re.match(r'(section|article|rule|regulation|guideline|recipe)\s+(\d+[a-z]*(?:\.\d+)?)', locator, re.I)
    source_parent = re.match(r'(section|article|rule|regulation|guideline|recipe)\s+(\d+[a-z]*(?:\.\d+)?)', source.locator, re.I)
    if not parent or not source_parent:
        return False
    if parent[1].lower()=='recipe':
        return (source_parent[1].lower()=='recipe'
                and bool(re.fullmatch(r'\d+(?:\.\d+)?',parent[2]))
                and bool(re.fullmatch(r'\d+(?:\.\d+)?',source_parent[2]))
                and tuple(map(int,parent[2].split('.')))==tuple(map(int,source_parent[2].split('.'))))
    same_parent = tuple(x.lower() for x in parent.groups()) == tuple(x.lower() for x in source_parent.groups())
    # Allow a cited article's actual numbered paragraphs without inventing a new
    # pinpoint. Structural existence still does not establish claim entailment.
    subparts = re.findall(r'\(([a-z0-9]+)\)', locator, re.I)
    text = reference_text(source.locator + ' ' + source.text)
    if not same_parent:
        # A rule can expressly refer to an Act section. Confirm the actual
        # cross-reference, not merely an unrelated parenthesized number.
        kind, number = parent.groups()
        root = r'\b' + re.escape(kind.lower()) + r'\s+' + re.escape(number.lower()) + r'(?![a-z0-9])'
        if not re.search(root, text):
            return False
        if subparts:
            direct = root + ''.join(r'\s*\(\s*' + re.escape(p.lower()) + r'\s*\)' for p in subparts)
            reverse = (r'\bsub' + re.escape(kind.lower()) + r'\s*\(?\s*' + re.escape(subparts[0].lower())
                       + r'\s*\)?\s+of\s+' + root)
            return bool(re.search(direct, text) or (len(subparts) == 1 and re.search(reverse, text)))
        return True
    return all(re.search(r'\(\s*' + re.escape(part.lower()) + r'\s*\)', text) for part in subparts)


@observed('citation_verification')
def verify(answer: GeneratedAnswer, evidence: list[Evidence]) -> tuple[list[VerifiedClaim], list[str]]:
    """Citation and quote integrity, NOT proof that the claim logically follows."""
    if answer.abstain:
        return [], ['The model reported insufficient evidence.']
    packet = {e.id: e for e in evidence}
    verified, errors = [], []
    for claim_index,claim in enumerate(answer.claims,1):
        ids = list(dict.fromkeys(claim.evidence_ids))
        if not ids or any(i not in packet for i in ids):
            errors.append('An answer referenced a source outside the retrieved evidence.'); continue
        spans = [source_quote(claim.supporting_quote, packet[i].text) for i in ids]
        if not all(spans):
            errors.append('A supporting quote could not be matched to its cited passage.'); continue
        matched_quote = spans[0]
        # Quotation marks around a statement promise verbatim support. A
        # different subsection in the same document cannot supply that quote.
        literal_spans = re.findall(r'["“]([^"“”\n]+)["”]', claim.text)
        if any(len(span.split()) >= 5 and source_quote(span, matched_quote) is None
               for span in literal_spans):
            errors.append('A direct quotation is absent from the selected passage span. '
                          'Quote it exactly from the supporting span or omit it.')
            continue
        if re.search(r'https?://', claim.text):
            errors.append('Unverified links were removed from the answer.'); continue
        # A real quote must not be used to strengthen a discretionary action into
        # a mandatory one, or call an expressly required inclusion request optional.
        quote_normalized=normalize(matched_quote)
        claim_normalized=normalize(claim.text)
        # Operational references and quantitative thresholds must travel with
        # the selected span. A neighbouring clause may govern a different party.
        detail_pattern = (r'\b(?:forms?|annexure|appendix|table)\s+(?:no\.?\s*)?\d+[a-z]?\b'
                          r'|\b\d+(?:\.\d+)?\s*(?:%|percent\b|per cent\b)')
        def details(value):
            return {re.sub(r'\s+|no\.?', '', term).replace('percent','%').replace('forms','form')
                    for term in re.findall(detail_pattern,value)}
        if details(claim_normalized)-details(quote_normalized):
            # A partial quotation may end before the identifier in its own
            # sentence. Expand only a unique contiguous match, never siblings.
            matches=[span for span in re.split(r'(?<=[.!?;])\s+',packet[ids[0]].text)
                     if matched_quote in span] if len(ids)==1 else []
            if (len(matches)!=1 or len(matches[0])>1400
                    or details(claim_normalized)-details(normalize(matches[0]))):
                errors.append('An operational identifier or percentage is missing from its selected quotation. Cite the exact branch or omit that detail.')
                continue
            matched_quote=matches[0]
            quote_normalized=normalize(matched_quote)
        cited_text = normalize(' '.join(packet[i].text for i in ids))
        if (re.search(r'\b(?:fees?|surcharges?|fines?|penalties|penalty)\b',claim_normalized)
                and not re.search(r'\b(?:fees?|surcharges?|fines?|penalties|penalty)\b',quote_normalized)):
            errors.append('The selected quote does not establish a fee or financial sanction. Select its operative clause or omit the assertion.')
            continue
        if unsupported_period(claim_normalized,quote_normalized):
            errors.append('The duration or its timing relative to an event is not stated in the selected quote. Preserve the source wording and omit inferred deadlines.')
            continue
        if conflicting_branches(claim_normalized,quote_normalized):
            errors.append('Separate alternatives. Preserve each negative condition and only the actions in its own branch. Use a single narrow point.')
            continue
        if misplaced_exception(claim_normalized,quote_normalized):
            errors.append('Keep the exception attached to its own named subject or omit the unrelated branch.')
            continue
        if unsupported_entitlement(claim_normalized, quote_normalized):
            errors.append('The quotation does not establish this entry condition or absence of restrictions. Cite an affirmative rule or omit the inference.')
            continue
        # Legal concepts in a claim need a basis in its own citation. A different
        # passage elsewhere in the answer cannot supply the missing premise.
        if any(re.search(pattern,claim_normalized) and not re.search(pattern,cited_text)
               for pattern in LEGAL_CONCEPTS):
            errors.append('A claim introduces a legal concept absent from its own citation. Omit the unsupported conclusion or cite a passage establishing it.')
            continue
        # An approval pathway for health claims is not a blanket prohibition.
        blanket_health_ban = bool(re.search(r'\bhealth claims?\b[^.;]{0,100}\b(?:prohibited|banned|forbidden|not allowed)\b',claim_normalized))
        if (blanket_health_ban and not re.search(r'\b(?:unless|except|unapproved|certain|specific|not prohibited|not banned|not forbidden)\b',claim_normalized)
                and not re.search(r'\bhealth claims?\b[^.;]{0,100}\b(?:prohibited|banned|forbidden|not allowed)\b',quote_normalized)):
            errors.append('The explanation broadened a disease-claim restriction into a blanket health-claim prohibition. Preserve the source distinction and conditions.'); continue
        # Category A listing material cannot make Category A the only route for
        # all Ayurveda Aahara, nor stand in for missing Schedule B criteria.
        all_category_a = bool(re.search(r'\b(?:product|ayurveda aahara)\b.{0,50}\b(?:must|shall|has to)\b.{0,100}\bcategory a\b',claim_normalized))
        first_clause=re.split(r'[.;]',claim_normalized,maxsplit=1)[0]
        if all_category_a and not (re.search(r'^(?:for|if|when|under)\b',claim_normalized) or re.search(r'\b(?:if|when)\b',first_clause)):
            errors.append('The explanation treated a Category A listing as a mandatory route for all products. Keep the category scope and any inclusion procedure separate.'); continue
        if re.search(r'\bschedule\s+b\b',claim_normalized) and not re.search(r'\bschedule\s+b\b',re.sub(r'''["“”‘’'-]''','',cited_text)):
            errors.append('The cited passage does not establish the asserted Schedule B requirement. Do not conflate category criteria and a recipe-list inclusion procedure.'); continue
        # A drug definition cannot establish a different product category whose
        # governing criteria are absent. This catches a live cosmetic inference;
        # category-word presence is only a necessary check, never entailment.
        # A statute title names its jurisdiction, not a cosmetic product claim.
        # Strip only the exact title; separate cosmetic assertions still count.
        category_claim = re.sub(r'\bdrugs? and cosmetics act\b', '', claim_normalized)
        missing_categories = [name for name,pattern in (
            ('cosmetic',r'\bcosmetics?\b'),('phytopharmaceutical',r'\bphytopharmaceuticals?\b'),('nutraceutical',r'\bnutraceuticals?\b'))
            if re.search(pattern,category_claim) and not re.search(pattern,cited_text)]
        ignores_use = ('regardless of intended use' in claim_normalized or
                       'regardless of intended use for' in claim_normalized or
                       'regardless of intended use' in claim_normalized.replace('its ', ''))
        if missing_categories:
            errors.append(f'Claim {claim_index} mentions '+', '.join(missing_categories)+' but its cited passages do not discuss that category. Use the appropriate source, split the comparison into separately cited rules, or omit the unsupported assertion.'); continue
        if ignores_use and 'regardless of intended use' not in cited_text:
            errors.append(f'Claim {claim_index} removed the intended-use condition without cited support. Preserve that condition.'); continue
        discretionary=[verb for verb in re.findall(r'\bmay\s+([a-z]+)\b',quote_normalized)
                       if verb not in ('not','be','have','need')]
        if (weakened_duty(claim_normalized,quote_normalized)
                or any(re.search(r'\b(?:must|shall|is required to)\s+'+re.escape(verb)+r'\b',claim_normalized) for verb in discretionary)
                or ('optional' in claim_normalized and 'optional' not in quote_normalized
                    and re.search(r'\bshall\s+(?:request|apply|submit)\b',quote_normalized))):
            errors.append('The explanation changed permission into an obligation, or a required request into an option. Preserve the source modal and conditions.'); continue
        # Prevent a model from attaching a real quote to an invented statutory locator.
        references = reference_text(claim.text)
        locators = re.findall(r'\b(?:section|article|rule|regulation|guideline|recipe)\s+\d+[a-z]*(?:\.\d+)?(?:\s*\([a-z0-9]+\))*', references, re.I)
        # A long provision may list multiple sibling tests. If the selected
        # excerpt names a sibling explicitly, that branch must be cited.
        branch = r'\b(section|article|rule|regulation)\s+(\d+[a-z]*)\s*\(([a-z0-9]+)\)'
        # Cross-references elsewhere in the section do not support a new
        # authority in this claim. Permit the cited parent or an explicit
        # reference within the exact span and still run the pinpoint checks.
        def names_parent(loc):
            parent=re.match(r'[a-z]+\s+\d+[a-z]*(?:\.\d+)?',loc)[0]
            pattern=r'\b'+re.escape(parent)+r'(?![a-z0-9]|\.\d)'
            return (any(re.search(pattern,reference_text(packet[i].locator)) for i in ids)
                    or re.search(pattern,reference_text(matched_quote)))
        if not all(names_parent(loc) for loc in locators):
            errors.append('A cross-reference appears outside the selected quotation. Omit it or select its exact supporting span.')
            continue
        cited_branches = re.findall(branch,reference_text(matched_quote))
        if any(any((kind,num)==(k,n) for k,n,_ in cited_branches)
               and (kind,num,part) not in cited_branches
               and not any((kind,num,part) in re.findall(branch,reference_text(packet[i].locator)) for i in ids)
               for kind,num,part in re.findall(branch,references)):
            errors.append('The quoted branch differs from the cited sub-provision.')
            continue
        if any(not any(pinpoint_supported(loc, packet[i]) for i in ids) for loc in locators):
            errors.append('A legal pinpoint did not match the cited passage.'); continue
        # A numbered paragraph must be attached to the cited text. A nearby
        # paragraph in a different part of the same instrument is insufficient.
        paragraphs = re.findall(r'\b(?:paragraph|para\.?)\s+(\d+[a-z]*)\b',references)
        if any(not re.search(r'(?:\b(?:paragraph|para\.?)\s+|\(|(?:^|\n)\s*)'+re.escape(n)+r'(?:\)|\.|\b(?!\w))',
                             (packet[ids[0]].locator+'\n'+packet[ids[0]].text).casefold()) for n in paragraphs):
            errors.append('The cited paragraph number is missing from the evidence.')
            continue
        children = re.findall(r'\bsub(section|rule|regulation)\s*\(?\s*(\d+[a-z]*)\s*\)?', references)
        def child_supported(kind, number, source):
            body = reference_text(source.text)
            explicit = r'\bsub' + kind + r'\s*\(?\s*' + re.escape(number) + r'\s*\)?(?![a-z0-9])'
            own_parent = re.match(kind + r'\s+\d+', source.locator, re.I)
            return bool(re.search(explicit, body) or (own_parent and re.search(r'\(\s*' + re.escape(number) + r'\s*\)', body)))
        if any(not any(child_supported(kind, number, packet[i]) for i in ids) for kind, number in children):
            errors.append('A legal sub-provision did not match the cited passage.'); continue
        verified.append(VerifiedClaim(text=claim.text, evidence_ids=ids, supporting_quote=matched_quote))
    # Fail the entire answer if any material claim fails rather than silently showing an incomplete answer.
    return ([], errors) if errors else (verified, [])
