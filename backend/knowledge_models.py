"""Public-source metadata and review contracts; no user uploads enter this module."""
from datetime import date
import hashlib
import json
import re
from urllib.parse import urlsplit
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from typing import Literal

OFFICIAL_HOSTS = ('ipindia.gov.in','wipo.int','nbaindia.nic.in','fssai.gov.in',
    'ayush.gov.in','cdsco.gov.in','indiacode.nic.in','egazette.gov.in','wto.org',
    'cbd.int','ema.europa.eu','eur-lex.europa.eu','fda.gov','pcimh.gov.in','sci.gov.in','drugscontrol.py.gov.in',
    'dhsr.hp.gov.in','cari.gov.in','csir.res.in')


def official_url(value):
    parsed = urlsplit(value)
    if (parsed.scheme!='https' or parsed.username or parsed.password or parsed.port not in (None,443)
        or not any(parsed.hostname==h or (parsed.hostname or '').endswith('.'+h) for h in OFFICIAL_HOSTS)):
        raise ValueError('Only an allowlisted HTTPS official source is accepted.')
    return value


def digest(value):
    return hashlib.sha256(value.encode() if isinstance(value,str) else value).hexdigest()


def identity(*parts):
    return digest(json.dumps(parts,ensure_ascii=False,separators=(',',':')))


def canonical_locator(chunk):
    value = chunk.get('parent_provision') or chunk['locator'].split(' · ')[0]
    return ' '.join(value.split())


def references(text):
    """Proposed cross-references only. Their existence is not legal applicability."""
    return sorted(set(m.group(0) for m in re.finditer(
        r'\b(?:Section|Article|Rule|Regulation|Schedule)\s+(?:\d+[A-Z]*(?:\.\d+)*|[A-Z](?:[-–][A-Z0-9]+)?)(?:\([a-z0-9]+\))*(?![a-z0-9])',text,re.I) if len(m.group(0).split())>1))[:100]


class SourceCandidate(BaseModel):
    model_config=ConfigDict(extra='forbid')
    title:str=Field(min_length=5,max_length=400)
    authority:str=Field(min_length=2,max_length=120)
    url:str=Field(max_length=1500)
    document_type:Literal['act','rules','regulations','guidance','treaty','faq','notification','other']='other'
    topic:Literal['patent','pct','ayush','food','biodiversity','gi','trademark','copyright','design','trade_secret','plant_variety','cosmetics','advertising','pharmacopoeia','trips','cbd','nagoya','gratk','madrid','hague','budapest','market_access','eu_herbal','us_botanical','nutraceutical','drug_advertising']
    jurisdiction:Literal['India','International']='India'
    language:Literal['en','hi','mr']='en'
    notification_date:date|None=None
    document_id:str|None=Field(default=None,min_length=64,max_length=64)
    _url=field_validator('url')(official_url)


class ReferenceDecision(BaseModel):
    model_config=ConfigDict(extra='forbid')
    source_version:str=Field(pattern='^[a-f0-9]{64}$')
    target_version:str=Field(pattern='^[a-f0-9]{64}$')
    notes:str=Field(min_length=12,max_length=2000)


class ReviewDecision(BaseModel):
    model_config=ConfigDict(extra='forbid')
    action:Literal['technical_approve','legal_approve','activate','quarantine','supersede']
    revision:int=Field(ge=0)
    notes:str=Field(min_length=12,max_length=2000)
    effective_from:date|None=None
    effective_until:date|None=None
    dates_verified:bool=False
    successor_id:str|None=Field(default=None,min_length=64,max_length=64)
    @model_validator(mode='after')
    def dates(self):
        if self.effective_until and (not self.effective_from or self.effective_until<=self.effective_from):
            raise ValueError('Effective interval must be nonempty and increasing.')
        if self.action=='legal_approve' and (not self.dates_verified or not self.effective_from):
            raise ValueError('Legal approval needs independently checked effective dates.')
        if self.action=='supersede' and (not self.successor_id or not self.effective_until):
            raise ValueError('Supersession requires a reviewed successor and effective end date.')
        return self


class Cell(BaseModel):
    model_config=ConfigDict(extra='forbid')
    row:int=Field(ge=0)
    column:int=Field(ge=0)
    text:str=Field(max_length=8000)
    bbox:tuple[float,float,float,float]
    row_span:int=Field(default=1,ge=1)
    column_span:int=Field(default=1,ge=1)
    @field_validator('bbox')
    @classmethod
    def bounds(cls,value):
        import math
        if not all(math.isfinite(v) and v>=0 for v in value) or value[2]<value[0] or value[3]<value[1]:
            raise ValueError('Invalid page coordinates.')
        return value


class StructuredTable(BaseModel):
    model_config=ConfigDict(extra='forbid')
    page:int=Field(gt=0)
    bbox:tuple[float,float,float,float]
    cells:list[Cell]=Field(max_length=2000)
    headers:list[str]=Field(default_factory=list,max_length=50)
    units:list[str]=Field(default_factory=list,max_length=50)
    footnotes:list[str]=Field(default_factory=list,max_length=100)
    extraction_method:str=Field(max_length=120)
    review_required:Literal[True]=True
    @field_validator('bbox')
    @classmethod
    def bounds(cls,value):
        return Cell.bounds(value)


class TableReview(BaseModel):
    model_config=ConfigDict(extra='forbid')
    action:Literal['legal_approve','quarantine']
    notes:str=Field(min_length=12,max_length=2000)
    cells_units_footnotes_checked:bool=False
    @model_validator(mode='after')
    def review(self):
        if self.action=='legal_approve' and not self.cells_units_footnotes_checked:
            raise ValueError('Table cells, units, spans and footnotes require explicit review.')
        return self


class SnapshotDecision(BaseModel):
    model_config=ConfigDict(extra='forbid')
    action:Literal['technical_approve','quarantine']
    expected_state:Literal['discovered','extracted','technical_checked','quarantined']
    notes:str=Field(min_length=12,max_length=2000)
