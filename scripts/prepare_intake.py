"""Bounded, hash-pinned extractions for independent review. No approval path."""
from bisect import bisect_right
from collections import Counter
import json
import re
import sqlite3
from bs4 import BeautifulSoup
from pypdf import PdfReader
from backend.domain_scope import INTERNATIONAL
from backend.knowledge_models import SourceCandidate, digest, identity, references
from scripts.review_library import INDEX, OUTPUT, ARCHIVE, REPORT, pages, read

OUT=OUTPUT.parent/'sih26045-intake'
# Page bounds omit indexes, scanned covers, non-English editions and annex tables.
# Keys identify editions, never user queries. Each row still requires visual review.
CATALOG={
 'marks-wipo':('trademark','WIPO Lex India','Trade Marks Act 1999','act',6,53),
 'gi-wipo':('gi','WIPO Lex India','Geographical Indications of Goods Act 1999','act',4,28),
 'gi-rules':('gi','IP India','Geographical Indications Rules 2002','rules',1,32),
 'designs':('design','IP India','Designs Act 2000','act',1,19),
 'copyright-wipo':('copyright','WIPO Lex India','Copyright Act 1957','act',5,45),
 'plant-variety-wipo':('plant_variety','WIPO Lex India','Protection of Plant Varieties and Farmers Rights Act 2001','act',5,34),
 'abs-act-wipo':('biodiversity','WIPO Lex India','Biological Diversity Act 2002','act',4,25),
 'trade-secrets-guidance':('trade_secret','WIPO','India trade secret systems overview','guidance',1,3),
 'cosmetics':('cosmetics','CDSCO','Cosmetics Rules 2020','rules',1,37),
 'drug-act':('ayush','CDSCO','Drugs and Cosmetics Act 1940','act',1,52),
 'new-drugs':('ayush','CDSCO','New Drugs and Clinical Trials Rules 2019','rules',1,84),
 'advertising-hp':('drug_advertising','Himachal Pradesh health department','Drugs and Magic Remedies Act 1954','act',1,8),
 'nutraceuticals':('nutraceutical','FSSAI','Health Supplements and Nutraceuticals Regulations 2016','regulations',72,83),
 'labelling':('food','FSSAI','Labelling and Display Regulations 2020','regulations',27,40),
 'patents-rules-c':('patent','IP India','Patents Amendment Rules March 2024','rules',22,24),
 'trips':('trips','WTO','TRIPS Agreement Annex 1C','treaty',4,31),
 'cbd-un':('cbd','CBD Secretariat','Convention on Biological Diversity 1992','treaty',5,30),
 'nagoya':('nagoya','CBD Secretariat','Nagoya Protocol','treaty',5,15),
 'pct-regs':('pct','WIPO','Regulations under the PCT January 2026 edition','rules',21,188),
 'gratk-text':('gratk','WIPO','WIPO Treaty on Intellectual Property, Genetic Resources and Associated Traditional Knowledge','treaty',1,1),
 'budapest':('budapest','WIPO','Budapest Treaty 1980 text','treaty',1,1),
 'hague':('hague','WIPO','Geneva Act of the Hague Agreement 1999','treaty',1,1),
 'madrid':('madrid','WIPO','Madrid Protocol 2007 text','treaty',1,1),
 'eu-traditional':('eu_herbal','EUR-Lex','Directive 2004/24/EC on traditional herbal medicinal products','notification',1,1),
 'us-botanical':('us_botanical','FDA','Botanical Drug Development Guidance for Industry 2016','guidance',5,34),
}


def originals():
    sources={}
    for report in [REPORT/(n+'.json') for n in ('candidates','alternates','records','pages','retry')]+[OUT/'acquired.json',OUT/'pct.json']:
        packet=read(report)
        for item in packet['sources']:
            if item.get('sha256'):
                sources[item['id']]=dict(item,capture=packet['checked_at'])
    return sources


def extraction(key,record):
    sha=record['sha256']
    if not re.fullmatch('[0-9a-f]{64}',sha):
        raise ValueError('Missing capture hash')
    path=ARCHIVE/sha
    if digest(path.read_bytes())!=sha or record['status']!='archived':
        raise ValueError('Capture failed integrity check: '+key)
    if record['media_type']=='text/html':
        html=BeautifulSoup(path.read_bytes(),'html.parser')
        # Keep paragraph boundaries and nested inline content in source order.
        return ['\n'.join(p.get_text(' ',strip=True) for p in html.select('p') if not p.find('p'))]
    if key=='nagoya':
        result=[]
        for page in PdfReader(path).pages:
            columns=[[],[]]
            def visit(text,cm,tm,font,size):
                columns[int(tm[4]>float(page.mediabox.width)/2)].append(text)
            page.extract_text(visitor_text=visit)
            result.append('\n'.join(''.join(col) for col in columns))
        return result
    texts=[]
    if INDEX.exists():
        with sqlite3.connect(INDEX.as_uri()+'?mode=ro',uri=True) as db:
            texts=[r[0] for r in db.execute('select body from candidates where sha=? and source=? order by page',(sha,key))]
    if not texts:
        texts=list(pages(path,record['media_type']))
    hashes=[digest(t) for t in texts]
    if digest(json.dumps(hashes))!=record['page_text_digest']:
        raise ValueError('Page extraction mismatch: '+key)
    return texts


def boundaries(text,key,kind):
    label={'act':'Section','rules':'Rule','treaty':'Article','regulations':'Regulation',
           'guidance':'Heading','notification':'Article'}[kind]
    pattern=r'^[ \t]*(\d{1,3}[A-Z]{0,2})[ \t]*\.[ \t]+(?=[A-Z(])'
    if label=='Article':
        pattern=r'^[ \t]*Article\s+(\d{1,3}(?:[a-i]|\s*(?:bis|ter|quater|quinquies|sexies|septies|octies|nonies|decies))?)\b'
    if key=='pct-regs':
        pattern=r'^[ \t]*Rule[ \t]+(\d+(?:bis|ter|quater|quinquies)?)\s*$'
    if key=='us-botanical':
        pattern=r'^[ \t]*([IVX]+(?:\.[A-Z])?)\.[ \t]+(?=[A-Z])'
    if key=='us-botanical':
        parent=''
        for match in re.finditer(r'^[ \t]*([IVX]+|[A-H])\.[ \t]+(?=[A-Z])',text,re.M):
            if match[1][0] in 'IVX':
                parent=match[1]
            yield match.start(),'Heading '+(parent if match[1]==parent else parent+'.'+match[1])
        return
    previous=0
    seen=set()
    for match in re.finditer(pattern,text,re.M):
        number=''.join(match[1].split())
        if number in seen:
            continue
        if number[0].isdigit():
            n=int(re.match(r'\d+',number)[0])
            if key=='patents-rules-c' and n!=previous+1:
                continue
            if n<previous or (n>previous+10 and not (key=='eu-traditional' and n==16)):
                continue
            previous=n
        seen.add(number)
        yield match.start(),label+' '+number


def units(key,raw):
    topic,authority,title,kind,start,end=CATALOG[key]
    segment=raw[start-1:end]
    offsets=[]
    size=0
    for page in segment:
        offsets.append(size)
        size+=len(page)+1
    text='\n'.join(segment)
    markers=list(boundaries(text,key,kind))
    # Only consecutive boundaries. Do not guess the end of a final provision.
    for (a,locator),(b,following) in zip(markers,markers[1:]):
        if key=='eu-traditional' and not (locator.startswith('Article 16') and following.startswith('Article 16')):
            continue
        body=text[a:b].rstrip()
        if not 40<=len(body)<=12000 or '\ufffd' in body:
            continue
        first=start+bisect_right(offsets,a)-1
        last=start+bisect_right(offsets,a+len(body)-1)-1
        if last-first>=8:
            continue
        yield dict(locator=locator,body=body,sha=digest(body),first=first,last=last,
                   start=a-offsets[first-start],stop=a+len(body)-offsets[last-start],
                   next_heading=following,links=references(body),
                   tables=bool(re.search(r'\btable\b|\bcolumn\s*\(',body,re.I)))


def prepare():
    records=originals()
    for key,(topic,authority,title,kind,_,_) in CATALOG.items():
        record=records[key]
        source=SourceCandidate(title=title,authority=authority,url=record['url'],document_type=kind,
            jurisdiction='International' if topic in INTERNATIONAL else 'India',topic=topic)
        doc=identity(authority,source.url,source.jurisdiction)
        snapshot=identity(doc,record['sha256'],'review-intake-v1')
        candidates=list(units(key,extraction(key,record)))
        if not candidates:
            raise ValueError('No bounded excerpts: '+key)
        for item in candidates:
            item['provision']=identity(doc,item['locator'].casefold())
            item['id']=identity(snapshot,item['provision'],item['sha'])
        yield dict(key=key,source=source.model_dump(mode='json'),document=doc,snapshot=snapshot,
                   hash=record['sha256'],capture=record['capture'],media=record['media_type'],units=candidates)


def manifest(batch):
    return [{**source,'units':[{k:v for k,v in unit.items() if k!='body'} for unit in source['units']]} for source in batch]


if __name__=='__main__':
    batch=[]
    for entry in prepare():
        print(entry['key'],len(entry['units']),entry['units'][0]['locator'],entry['units'][-1]['locator'],flush=True)
        batch.append(entry)
    (OUT/'intake.json').write_text(json.dumps(manifest(batch),ensure_ascii=False,indent=1)+'\n',encoding='utf8')
