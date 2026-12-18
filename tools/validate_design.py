"""Validate the initial design contract and fallback progression; not a game engine."""
import json
from pathlib import Path
p = Path(__file__).resolve().parents[1] / 'design/world_rules.json'
rules = json.loads(p.read_text(encoding='utf-8'))
assert rules['schema_version'] == 1
arcs = rules['arcs']
ids = {a['id'] for a in arcs}
assert len(ids) == len(arcs)
for a in arcs:
    assert 1 <= a['earliest_day'] <= a['fallback_day'] <= rules['year_days']
    assert set(a['requires']) <= ids - {a['id']}
completed = set()
for day in range(1, rules['year_days'] + 1):
    for a in arcs:
        if a['fallback_day'] <= day and set(a['requires']) <= completed:
            completed.add(a['id'])
assert completed == ids, 'Fallback year cannot unlock all arcs'
assert set(rules['death']['retain']).isdisjoint(rules['death']['risk'])
assert rules['death']['consumable']
assert not next(z for z in rules['zones'] if z['id']=='safe')['pvp']
assert rules['mythic']['initial_world_supply'] >= 1
print('OK: design contract, four arc fallbacks over 365 days, risk and safe zone invariants.')
