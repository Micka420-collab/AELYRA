"""AELYRA data v0.3: structural validation only, Python standard library."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def load(path):
    return json.loads((ROOT/path).read_text(encoding="utf-8"))
def check(ok, msg):
    if not ok:
        raise ValueError(msg)
def table(name):
    data=load("design/data/"+name+".json")
    check(data["schema_version"]==1, name+": schema")
    rows=data["records"]
    out={x["id"]:x for x in rows}
    check(len(out)==len(rows), name+": duplicate id")
    return out
def refs(ids, valid, label):
    check(set(ids)<=set(valid), label+": unresolved "+str(set(ids)-set(valid)))
def acyclic(graph,label):
    visiting=set()
    done=set()
    def visit(n):
        check(n not in visiting,label+": cycle at "+n)
        if n in done: return
        visiting.add(n)
        for dep in graph[n]: visit(dep)
        visiting.remove(n)
        done.add(n)
    for n in graph: visit(n)
assets={x["id"] for x in load("assets/catalogue-v02.json")["assets"]}
world=load("design/world_rules.json")
arcs={x["id"]:x for x in world["arcs"]}
risk={x["id"]:x for x in world["zones"]}
items,zones,creatures,npcs,quests,recipes,events,abilities=[table(n) for n in ("items","zones","creatures","npcs","quests","recipes","events","abilities")]
for i in items.values():
    check(i["stack_limit"]>=1 and i["min_level"]>=1,"item bounds")
    check(i["npc_reference_gold"] is None or i["npc_reference_gold"]>=0,"item price")
    if i["asset_id"]: refs([i["asset_id"]],assets,i["id"])
    if i["rarity"] in ("legendary","mythic"): check(i["npc_reference_gold"] is None,"rare npc price")
for z in zones.values():
    refs([z["risk"]],risk,z["id"])
    refs(z["asset_ids"],assets,z["id"])
    check(z["min_level"]<=z["max_level"],"zone level")
    check(not risk[z["risk"]]["full_loot"] or z["entry_warning"],"risk warning")
    check(not risk[z["risk"]]["pvp"] or z["pvp_consent"],"pvp consent")
for c in creatures.values():
    refs([c["zone_id"]],zones,c["id"])
    refs(c["loot_ids"],items,c["id"])
    if c["asset_id"]: refs([c["asset_id"]],assets,c["id"])
    check(1<=c["group_min"]<=c["group_target"] and c["triangle_budget"]>0,"creature bounds")
    if c["disposition"]=="passive": check(c["loot_policy"]=="nonlethal_collection_only","passive collection")
for n in npcs.values(): refs([n["zone_id"]],zones,n["id"])
for q in quests.values():
    refs([q["zone_id"]],zones,q["id"])
    refs([q["npc_id"]],npcs,q["id"])
    refs(q["requires"],quests,q["id"])
    refs(q["reward_items"],items,q["id"])
    check(q["reward_gold"]>=0 and q["group_min"]>=1,"quest bounds")
    check(not q["mandatory"] or q["group_min"]==1,"mandatory group quest")
    check("heart_orea" not in q["reward_items"],"mythic ordinary reward")
acyclic({k:v["requires"] for k,v in quests.items()},"quests")
def ancestors(q):
    result=set()
    for dep in quests[q]["requires"]:
        result.add(dep)
        result.update(ancestors(dep))
    return result
for q in quests.values():
    if q["mandatory"]:
        check(all(quests[d]["group_min"]==1 for d in ancestors(q["id"])),"mandatory path blocked by raid")
check(len({q["reward_key"] for q in quests.values()})==len(quests),"duplicate reward key")
for r in recipes.values():
    refs([r["output_item"]],items,r["id"])
    refs([i["item_id"] for i in r["inputs"]],items,r["id"])
    check(r["output_qty"]>0 and r["fee_gold"]>=0 and all(i["qty"]>0 for i in r["inputs"]),"recipe quantities")
    check(r["output_item"] not in ("heart_orea","rebirth_seal"),"rare crafted without approval")
    check(r["output_item"] not in [i["item_id"] for i in r["inputs"]],"self recipe")
by_zone={}
for e in events.values():
    refs([e["zone_id"]],zones,e["id"])
    refs([e["arc_id"]],arcs,e["id"])
    refs(e["quest_ids"],quests,e["id"])
    check(1<=e["start_day"]<=e["end_day"]<=world["year_days"],"event date")
    check(e["start_day"]>=arcs[e["arc_id"]]["earliest_day"],"event before arc")
    check(not e["critical_services_affected"],"critical service event")
    for start,end in by_zone.setdefault(e["zone_id"],[]):
        check(e["end_day"]<start or e["start_day"]>end,"overlapping region events")
    by_zone[e["zone_id"]].append((e["start_day"],e["end_day"]))
check({e["month"] for e in events.values()}==set(range(1,13)),"calendar coverage")
for a in abilities.values():
    refs([a["weapon_item"]],items,a["id"])
    check(items[a["weapon_item"]]["category"]=="weapon","ability weapon")
    check(a["cooldown_s"]>0 and min(a["resource_cost"],a["range_m"],a["cast_s"],a["power_pct"])>=0,"ability bounds")
eco=load("design/data/economy.json")
check(0<=eco["market_fee_bps"]<=10000,"fee")
check(all(eco["hard_rules"][k] for k in ("nonnegative_balance","atomic_trade","unique_item_location","ledger_append_only")) and not eco["hard_rules"]["npc_mythic_sales"],"economy invariants")
print("OK: 8 data tables, economy contract, references, quest DAG, zones and 12-month calendar; structure only.")
