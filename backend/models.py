from typing import Annotated, Literal
from datetime import date
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Jurisdiction = Literal['India', 'International']
AnswerLanguage = Literal['auto', 'en', 'hi', 'hi-Latn', 'mr']


class ProductFacts(BaseModel):
    model_config = ConfigDict(extra='forbid')
    intended_use: Literal['unknown', 'medicine', 'food', 'cosmetic', 'research'] = 'unknown'
    formulation_basis: Literal['unknown', 'authoritative_unchanged', 'authoritative_modified', 'new', 'purified_fraction'] = 'unknown'
    therapeutic_claims: Literal['unknown', 'yes', 'no'] = 'unknown'


class ClarificationQuestion(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    id: str = Field(min_length=1, max_length=40, pattern=r'^[a-zA-Z0-9_-]+$')
    question: str = Field(min_length=5, max_length=160)
    options: list[Annotated[str, Field(min_length=1, max_length=100)]] = Field(default_factory=list, max_length=5)

    @model_validator(mode='after')
    def unique_choices(self):
        if len({value.casefold() for value in self.options}) != len(self.options):
            raise ValueError('Question choices must be distinct.')
        return self


class ClarificationAnswer(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    question_id: str = Field(min_length=1, max_length=40)
    answer: str = Field(min_length=1, max_length=250)


class ClarificationReply(BaseModel):
    model_config = ConfigDict(extra='forbid')
    turn_id: UUID
    answers: list[ClarificationAnswer] = Field(min_length=1, max_length=4)

    @model_validator(mode='after')
    def unique_answers(self):
        if len({item.question_id for item in self.answers}) != len(self.answers):
            raise ValueError('Answer each question once.')
        return self


class LabelRegion(BaseModel):
    model_config=ConfigDict(extra='forbid')
    id:str=Field(default='',max_length=24)
    image_index:int=Field(ge=0,le=1)
    text:str=Field(default='',max_length=500)
    readability:Literal['clear','uncertain','unreadable']='uncertain'
    x:float=Field(ge=0,le=1);y:float=Field(ge=0,le=1)
    width:float=Field(gt=0,le=1);height:float=Field(gt=0,le=1)

    @model_validator(mode='after')
    def inside_image(self):
        if self.x+self.width>1.001 or self.y+self.height>1.001:
            raise ValueError('Region must stay inside the image.')
        return self


class LabelDetails(BaseModel):
    model_config = ConfigDict(extra='forbid')
    product_name: str = Field(default='', max_length=160)
    label_text: str = Field(min_length=5, max_length=8000)
    ingredients: list[Annotated[str, Field(max_length=160)]] = Field(default_factory=list, max_length=40)
    claims: list[Annotated[str, Field(max_length=500)]] = Field(default_factory=list, max_length=8)
    warnings: list[Annotated[str, Field(max_length=500)]] = Field(default_factory=list, max_length=8)
    uncertain_fields: list[Annotated[str, Field(max_length=300)]] = Field(default_factory=list, max_length=12)
    language: AnswerLanguage = 'auto'
    regions:list[LabelRegion]=Field(default_factory=list,max_length=24)

    @model_validator(mode='after')
    def region_text_is_observed(self):
        ids=[region.id for region in self.regions]
        if len(ids)!=len(set(ids)) or any(not ident for ident in ids):
            raise ValueError('Photo regions need unique IDs.')
        text=' '.join(self.label_text.split()).casefold()
        for region in self.regions:
            if region.readability!='unreadable' and (not region.text.strip() or ' '.join(region.text.split()).casefold() not in text):
                raise ValueError('Readable region text must occur in the confirmed label text.')
        return self


class ConfirmedLabel(LabelDetails):
    confirmed: Literal[True]


class FactSuggestions(BaseModel):
    model_config = ConfigDict(extra='forbid')
    facts: ProductFacts = Field(default_factory=ProductFacts)
    supporting_text: dict[str, str] = Field(default_factory=dict)


class LabelExtraction(BaseModel):
    model_config = ConfigDict(extra='forbid')
    details: LabelDetails
    suggestions: FactSuggestions = Field(default_factory=FactSuggestions)


class LabelFinding(BaseModel):
    observation: str
    status: Literal['potential_issue', 'needs_information', 'observed', 'not_checked']
    explanation: str
    evidence_ids: list[str] = Field(default_factory=list)
    observed_text:str=''
    observation_source:Literal['user_confirmed_text','user_reported_facts','not_observed']='not_observed'
    rule_locators:list[str]=Field(default_factory=list)
    region_ids:list[str]=Field(default_factory=list)
    missing_evidence:list[str]=Field(default_factory=list)


class LabelReview(BaseModel):
    product_name: str
    scope: str
    findings: list[LabelFinding] = Field(default_factory=list)
    rule_pack_status:Literal['source_guidance','reviewer_approved']='source_guidance'


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    question: str = Field(min_length=1, max_length=3000, pattern=r'\S')
    jurisdiction: Jurisdiction = 'India'
    facts: ProductFacts = Field(default_factory=ProductFacts)
    language: AnswerLanguage = 'auto'
    input_type: Literal['text', 'voice', 'label'] = 'text'
    label: ConfirmedLabel | None = None
    legal_as_of: date | None = None
    clarification_reply: ClarificationReply | None = None

    @model_validator(mode='after')
    def clarification_is_text(self):
        if self.clarification_reply is not None and (self.label is not None or self.input_type == 'label'):
            raise ValueError('Submit product answers separately from a label review.')
        return self


class Classification(BaseModel):
    category: str
    provisional: bool = True
    rationale: str
    missing_fields: list[str] = Field(default_factory=list)


class Evidence(BaseModel):
    id: str
    title: str
    locator: str
    text: str
    url: str
    jurisdiction: Jurisdiction
    version: str
    checked_on: str
    review_status: str = 'technical_checked'
    score: float = 0
    provenance: dict = Field(default_factory=dict)


class GeneratedClaim(BaseModel):
    text: str = Field(min_length=5, max_length=1600)
    evidence_ids: list[str] = Field(min_length=1, max_length=4)
    supporting_quote: str = Field(min_length=15, max_length=1600)


class GeneratedAnswer(BaseModel):
    claims: list[GeneratedClaim] = Field(default_factory=list, max_length=5)
    limitations: list[str] = Field(default_factory=list, max_length=5)
    abstain: bool = False


class PlannedGeneratedClaim(GeneratedClaim):
    issue_ids: list[str] = Field(min_length=1, max_length=2)


class PlannedGeneratedAnswer(GeneratedAnswer):
    claims: list[PlannedGeneratedClaim] = Field(default_factory=list, max_length=8)


class IssueCoverage(BaseModel):
    id: str
    title: str
    status: Literal['supported_points', 'partial', 'needs_information', 'coverage_gap', 'not_answered', 'conflicting_authority', 'service_failure']
    note: str
    claim_indices: list[int] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)


class SupportCheck(BaseModel):
    # Separate vetoes supplement the mandatory exhaustive support partition.
    irrelevant_indices: list[int] = Field(default_factory=list)
    scope_error_indices: list[int] = Field(default_factory=list)
    supported_claim_indices: list[int]
    unsupported_claim_indices: list[int]


class TranslationSupportCheck(SupportCheck):
    translations_faithful: bool
    language_correct: bool


class VerifiedClaim(BaseModel):
    text: str
    evidence_ids: list[str]
    supporting_quote: str
    # New candidates cite exact spans per source. Legacy packets retain one quote.
    citation_spans: dict[str, list[str]] | None = Field(default=None, exclude_if=lambda value: value is None)


class NextStep(BaseModel):
    label: str
    url: str


class ChatResponse(BaseModel):
    clarification_questions: list[ClarificationQuestion] = Field(default_factory=list, max_length=4)
    context: dict = Field(default_factory=dict)
    coverage: list[IssueCoverage] = Field(default_factory=list)
    facts_used: ProductFacts | None = None
    fact_notes: list[str] = Field(default_factory=list)
    review: LabelReview | None = None
    language: Literal['en', 'hi', 'hi-Latn', 'mr'] = 'en'
    language_status: str = 'original'
    routing: dict = Field(default_factory=dict)
    status: Literal['answered', 'clarification', 'abstained', 'unavailable']
    message: str
    jurisdiction: Jurisdiction
    classification: Classification
    claims: list[VerifiedClaim] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    next_steps: list[NextStep] = Field(default_factory=list)
    evidence_status: str = 'Insufficient'
    corpus_release: str
    request_id: str
    retrieval: dict = Field(default_factory=dict)
    disclaimer: str = 'Information for orientation, not legal advice. Classification is provisional; the indexed sources are limited and have not received independent legal review.'
