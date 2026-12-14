"""Bounded persistence for user statements in the staging answer pipeline."""
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.followups import new_product
from backend.models import ProductFacts

FactField = Literal["product", "intended_use", "label_claims", "manufacturing", "formulation_basis"]
UNCERTAIN = re.compile(
    r"\b(?:if|unless|suppose|hypothetical\w*|imagine|assum\w*|could|might|may|would|maybe|"
    r"perhaps|probably|possibly|considering|thinking about|unsure|uncertain|not sure|don't know|"
    r"do not know|either|whether|or|either way|e\.g\.|for example|for instance|"
    r"i (?:think|guess|believe|heard|read)|we (?:think|guess|believe|heard|read)|"
    r"they say|someone said|reportedly|allegedly)\b"
    r"|(?:शायद|अगर|मान लीजिए|पता नहीं|कदाचित|समजा|माहीत नाही|तर काय|असल्यास)", re.I)
DECLARATION = re.compile(
    r"^(?:actually[, ]+|to clarify[, ]+|correction[:, ]+)?"
    r"(?:i(?:['’]m|['’]ll|\s)|we(?:['’]re|['’]ll|\s)|my\s|our\s|it\s|"
    r"the (?:product|label|packaging|formulation|manufacturer|oil|cream|drink)\s|"
    r"मी\s|आम्ही\s|माझ[ेाी]\s|आमच[ेाी]\s|मैं\s|हम\s|मेर[ेाी]\s|हमार[ेाी]\s)", re.I)
SENTENCE = re.compile(r"[^.!?।\n]+(?:[.!?।]|$)")
EXPLICIT_FIELDS = {
    "intended_use": r"\b(?:i|we)\s+(?:use|apply|take|consume|sell|make|market)\b.+\b(?:for|on)\s+\w+|\b(?:intended use|intended purpose)\s+is\b",
    "label_claims": r"\b(?:my|our|the)\s+(?:label|packaging)\s+(?:(?:now|currently)\s+)?(?:says?|states?|claims?|reads?|will say|will state|will claim)\b",
    "manufacturing": r"\b(?:i|we)\s+(?:manufacture|outsource|will manufacture|will outsource)\b|\b(?:a third party|our manufacturer|our contractor)\s+(?:makes?|manufactures?|will make|will manufacture)\b",
}


class UserStatement(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    field: FactField
    quote: str = Field(min_length=2, max_length=300)
    kind: Literal["explicit", "hypothetical", "ambiguous", "inferred"]


def explicit_statement(message, proposal, *, direct_reply=False):
    """Store the literal declaration, including qualifiers and negation."""
    if proposal.kind != "explicit" or proposal.quote not in message or UNCERTAIN.search(message):
        return None
    for match in SENTENCE.finditer(message):
        statement = match.group().strip()
        if proposal.quote not in statement:
            continue
        if statement.endswith("?") or len(statement) > 300 or any(c in statement for c in '“”"`'):
            continue
        if not direct_reply and not DECLARATION.match(statement) and not (
                proposal.field == "manufacturing" and re.match(EXPLICIT_FIELDS["manufacturing"], statement, re.I)):
            continue
        if not any(ch.isalpha() for ch in statement):
            continue
        if statement.strip(".!। ").casefold() in {
            "no", "yes", "not sure", "unknown", "none", "okay", "ok", "no idea", "नहीं", "नाही", "हो", "हाँ",
        }:
            continue
        return statement
    return None


def stated_proposals(message):
    """Recognize explicit field declarations and keep their original wording."""
    for match in SENTENCE.finditer(message):
        sentence = match.group().strip()
        if not 2 <= len(sentence) <= 300:
            continue
        for field, pattern in EXPLICIT_FIELDS.items():
            if re.search(pattern, sentence, re.I):
                yield UserStatement(field=field, quote=sentence, kind="explicit")


class ConversationContext:
    def __init__(self, request, previous, pending, reply):
        self.request = request
        self.previous = previous
        self.pending = pending
        self.reply = reply
        self.same = False
        self.product_id = str(getattr(request, "id", "") or "")
        self.statements = {}
        self.facts = request.facts.model_dump()
        self.fact_provenance = {}
        self.new_subject = new_product(request.question)

    def planner_context(self):
        if self.new_subject or not self.previous.get("product_id"):
            return None
        return {key: self.previous.get(key) for key in ("subject_question", "user_statements", "facts")}

    def apply(self, plan):
        previous_id = self.previous.get("product_id")
        self.same = bool(previous_id and not self.new_subject and (plan.kind == "greeting"
                         or self.reply or plan.continuity in ("same_subject", "answers_clarification")))
        previous_facts = self.previous.get("facts") or {}
        if self.same:
            self.product_id = previous_id
            self.statements = dict(self.previous.get("user_statements") or {})
            self.fact_provenance = dict(self.previous.get("fact_provenance") or {})
        current = self.request.facts.model_dump()
        self.facts = dict(previous_facts) if self.same else ProductFacts().model_dump()
        for key, value in current.items():
            if value == "unknown" or (not self.same and value == previous_facts.get(key)):
                continue
            if value != self.facts.get(key):
                self.fact_provenance[key] = {"turn_id": str(getattr(self.request, "id", "")), "source": "confirmed_form"}
            self.facts[key] = value
        direct = bool(self.pending and (self.reply or (plan.continuity == "answers_clarification" and not self.new_subject)))
        proposals = {}
        for proposal in [*stated_proposals(self.request.question), *plan.user_statements]:
            quote = explicit_statement(self.request.question, proposal, direct_reply=direct)
            if quote:
                proposals.setdefault(proposal.field, set()).add(quote)
        for field, statements in proposals.items():
            if len(statements) == 1:
                self.statements[field] = {"quote": next(iter(statements)),
                                          "turn_id": str(getattr(self.request, "id", ""))}
                if field in ("intended_use", "label_claims", "formulation_basis"):
                    key = "therapeutic_claims" if field == "label_claims" else field
                    # A newer literal declaration supersedes an inherited form value.
                    if self.same and current.get(key) == previous_facts.get(key):
                        self.facts[key] = "unknown"
                        self.fact_provenance.pop(key, None)
        return ProductFacts.model_validate(self.facts)

    def snapshot(self):
        return {"product_id": self.product_id, "facts": self.facts,
                "fact_provenance": self.fact_provenance, "user_statements": self.statements,
                "subject_question": (self.previous.get("subject_question") or self.request.question)[:1000]
                if self.same else self.request.question[:1000]}
