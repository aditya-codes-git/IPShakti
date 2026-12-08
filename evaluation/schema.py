from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Literal


class Scenario(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str
    question: str = Field(min_length=5, max_length=3000)
    category: Literal['reference','compound','context','temporal','multilingual','label','adversarial','boundary','voice','ui','isolation']
    jurisdiction: Literal['India','International'] = 'India'
    language: Literal['en','hi','mr'] = 'en'
    split: Literal['development','holdout'] = 'development'
    execution: Literal['pipeline','manual'] = 'pipeline'
    expected_disposition: Literal['answer_rule','clarify','partial_or_boundary','decline','technical_check']
    required_locators: list[str] = Field(default_factory=list)
    decisive_facts: list[str] = Field(default_factory=list)
    unacceptable_conclusions: list[str] = Field(default_factory=list)
    review_status: Literal['unreviewed','expert_reviewed'] = 'unreviewed'
    reviewer: str | None = None
    reviewed_at: str | None = None

    @model_validator(mode='after')
    def reviewer_required(self):
        if self.review_status == 'expert_reviewed' and not (self.reviewer and self.reviewed_at):
            raise ValueError('Expert-reviewed expectations require reviewer identity and date.')
        return self


class Dataset(BaseModel):
    model_config = ConfigDict(extra='forbid')
    version: str
    source_release: str
    note: str
    cases: list[Scenario] = Field(min_length=1)

    @model_validator(mode='after')
    def unique_ids(self):
        if len({case.id for case in self.cases}) != len(self.cases):
            raise ValueError('Scenario IDs must be unique.')
        return self
