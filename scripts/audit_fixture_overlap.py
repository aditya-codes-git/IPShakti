"""Check literal overlap. Does not rule out semantic or regex overfitting."""
import ast
import json
from pathlib import Path
import re
from scripts.evaluate_conversations import CASES, MANUAL, UNSEEN
from scripts.review_library import OUTPUT

ROOT=Path(__file__).resolve().parents[1]


def normalize(text):
    return ' '.join(re.findall(r'\w+',text.casefold()))


def audit():
    sources={p.name:normalize(p.read_text(encoding='utf8')) for p in (ROOT/'backend').rglob('*.py')}
    counts={}
    for path in (ROOT/'backend').rglob('*.py'):
        tree=ast.parse(path.read_bytes())
        counts[path.name]=sum(isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute)
            and isinstance(node.func.value,ast.Name) and node.func.value.id=='re'
            and node.func.attr in ('compile','search','match','fullmatch','findall','finditer')
            for node in ast.walk(tree))
    groups={}
    for name,cases in [('development',CASES+MANUAL+UNSEEN),('transfer',json.loads((OUTPUT/'transfer.json').read_bytes()))]:
        queries={normalize(q) for case in cases for q in case[2:] if len(normalize(q).split())>=5}
        groups[name]=queries
    return dict(regex_sites=sum(counts.values()),largest=sorted(counts.items(),key=lambda x:(-x[1],x[0]))[:12],
        exact_overlap=sorted(groups['development']&groups['transfer']),
        questions={name:len(queries) for name,queries in groups.items()},
        runtime_literals={name:{q:[k for k,s in sources.items() if q in s] for q in sorted(queries)
            if any(q in s for s in sources.values())} for name,queries in groups.items()})


if __name__=='__main__':
    report=audit()
    print(report)
    (OUTPUT/'fixture-overlap.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
