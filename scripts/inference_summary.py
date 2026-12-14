"""Aggregate response-boundary measurements without treating rejected calls as billed tokens."""
import csv
import json
import sys
from pathlib import Path


def rows(path):
    for line in path.read_bytes().splitlines():
        result = json.loads(line)
        events = [p for p in result.get('providers', [])
                  if p['operation']=='response_headers' and 'phase' in p]
        def total(key):
            return sum(e.get(key, 0) for e in events)
        yield [path.name.split('.')[0], result['case'], result['status'], result.get('language_status'),
               result['seconds'], len(events), len(result.get('transport_errors',[])) if 'transport_errors' in result else '',
               sum(e['http_status']==429 for e in events),
               total('prompt_tokens'), total('completion_tokens'), total('reasoning_tokens'),
               sum('prompt_tokens' not in e for e in events),
               ' | '.join(f"{e['model']} {e['phase']} {e['http_status']}" for e in events)]


if __name__=='__main__':
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['run','case','status','language_status','seconds','responses','transport_errors','429',
                     'reported_input','reported_output','reasoning_in_output','usage_missing','calls'])
    for arg in sys.argv[1:]:
        writer.writerows(rows(Path(arg)))
