"""Legal topic coverage and navigation. Links never authorize generated claims."""
import json
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from .models import NextStep, IssueCoverage

INDEXED = {'food','patent','ayush','biodiversity','pct'}
INTERNATIONAL = {'pct','trips','cbd','nagoya','gratk','madrid','hague','budapest','eu_herbal','us_botanical'}
DIRECTORY = {
    'trademark':('Trade marks','marks'), 'design':('Industrial designs','designs'),
    'copyright':('Copyright','copyright'), 'gi':('Geographical indications','gi'),
    'plant_variety':('Plant variety protection','plant-variety'),
    'trade_secret':('Trade secrets (WIPO guidance)','trade-secrets-guidance'),
    'cosmetics':('Cosmetics','cosmetics'), 'drug_advertising':('Drug advertising','magic-remedies'),
    'nutraceutical':('Nutraceuticals','nutraceuticals'), 'trips':('TRIPS','trips'),
    'cbd':('Convention on Biological Diversity','cbd'), 'nagoya':('Nagoya Protocol','nagoya'),
    'gratk':('WIPO GRATK Treaty','gratk'), 'madrid':('Madrid System','madrid'),
    'hague':('Hague System','hague'), 'budapest':('Budapest Treaty','budapest'),
    'eu_herbal':('EU herbal products','eu-herbal'), 'us_botanical':('US botanical drugs','us-botanical'),
}


def named_domains(text):
    # Instrument names are scope constraints, independent of how the user asks.
    instruments = {
        'food':r'fssai|ayurveda aaha?ra',
        'drug_advertising':r'(?:drugs and )?magic remedies',
        'patent':r'patents act',
        'trademark':r'trade\s*marks? (?:act|rules)',
        'copyright':r'copyright (?:act|rules)',
        'design':r'designs (?:act|rules)',
        'gi':r'geographical indications (?:of goods )?(?:act|rules)',
        'plant_variety':r'ppv&fr|protection of plant varieties and farmers[’\x27]? rights act',
        'cosmetics':r'cosmetics rules',
        'ayush':r'drugs and cosmetics act|new drugs and clinical trials rules',
        'biodiversity':r'biological diversity act',
        'pct':r'pct|patent cooperation treaty',
        'madrid':r'madrid (?:system|protocol|agreement)',
        'budapest':r'budapest treaty',
        'hague':r'hague (?:system|agreement)',
        'nagoya':r'nagoya protocol',
        'cbd':r'convention on biological diversity',
        'trips':r'trips',
    }
    return [key for key,pattern in instruments.items()
            if re.search(r'\b(?:'+pattern+r')\b',text,re.I)]


@lru_cache(maxsize=1)
def directory():
    path = Path(__file__).resolve().parents[1] / 'deployment' / 'review-sources.json'
    if not path.is_file():
        return {}
    return {item['id']:item['url'] for item in json.loads(path.read_text(encoding='utf8'))
            if urlsplit(item['url']).scheme == 'https'}


# Preparation prompts, never assertions about applicable law.
PREPARATION = {
    'cosmetics': 'Write down the intended use, exact packaging claims and whether you will make, outsource or import the product. Ask the regulator which permissions and label checks apply before launch.',
    'trademark': 'List the proposed name, logo and goods. Check for similar marks before committing to packaging.',
    'gi': 'Identify the place, producer group and evidence connecting the goods to that place. Check the register for existing entries.',
    'trade_secret': 'Without sharing the formula, record who knows it, what has already been disclosed and which agreements cover each recipient.',
    'copyright': 'Keep dated drafts and check who created the work and what the commission or licence covers.',
    'design': 'Collect dated views of the appearance and note any public displays.',
    'plant_variety': 'Record breeding history, distinguishing traits and dates of any sales.',
}


def explain_gaps(answer, domains):
    links = directory()
    for domain in domains:
        title, key = DIRECTORY[domain]
        guidance=PREPARATION.get(domain,'') if answer.language=='en' else ''
        if answer.status=='abstained' and guidance:
            answer.message+=' '+guidance
        if answer.status=='answered':
            answer.coverage.append(IssueCoverage(id='missing_'+domain,title=title,status='coverage_gap',
                note=('I could not verify this part. '+guidance).strip()))
        if key in links:
            answer.next_steps.append(NextStep(label=title+' · '+urlsplit(links[key]).hostname,url=links[key]))
