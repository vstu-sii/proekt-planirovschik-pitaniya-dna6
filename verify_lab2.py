import json,re
from pathlib import Path
p=Path(__file__).parent/'docs/quality/golden-dataset'
a=[json.loads(x) for x in (p/'v1.jsonl').read_text(encoding='utf-8').splitlines()]
b=json.loads((p/'v1.json').read_text(encoding='utf-8'))
assert len(a)==b['record_count']==50 and a==b['cases']
assert len({x['id'] for x in a})==50
assert len({x['input'] for x in a})==50
assert {int(re.search(r'use-case-(\d+)',x['source_reference']).group(1)) for x in a}==set(range(1,10))
assert all(x['source_type']=='edge_case' for x in a[44:])
assert all(x['human_review_status']=='pending' for x in a[44:])
assert all(all(x.get(k) for k in ('reference_answer','must_contain','must_not_contain','constraints')) for x in a)
print('PASS: 50 records, JSON parity, unique IDs and inputs, 9 UC references, 6 new edge cases; human review not verified')
