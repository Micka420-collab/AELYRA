"""Contrôle des données de combat, d'équipement, de butin et de donjon.

    python -m tools.combat.check
"""
from . import temper
from .engine import ALLY_SHAPES, ILLS
from .reference import Reference, RuleError, apply_mods

EFFECTS = {
    "status": {"status", "value", "duration_s", "on"}, "shield": {"pct", "duration_s", "on"}, "heal": {"pct"},
    "heal_max_hp": {"ratio"}, "group_heal": {"pct", "radius_m"}, "drain": {"ratio"}, "revive": {"hp_ratio"},
    "dash": {"distance_m"}, "leap": set(), "interrupt": set(), "knockback": {"distance_m"},
    "zone": {"radius_m", "duration_s", "tick_s", "damage_pct", "heal_pct", "at"},
    "summon": {"creature_id", "max", "duration_s", "corpse_range_m", "corpse_bonus"}, "detonate": {"pct", "radius_m"},
    "wound": {"duration_s", "close_at", "pct"},
}
SHAPES = {"target": set(), "self": set(), "ally": set(), "everyone": set(), "cone": {"angle_deg"}, "line": {"width_m"},
          "circle": {"radius_m"}, "around": {"radius_m"}, "allies_around": {"radius_m"}, "circle_each": {"radius_m"},
          "share": {"radius_m"}, "brunt": {"hold"}, "farthest": set()}
TEAM = ("share", "brunt", "farthest")      # formes qui n'ont de sens qu'à plusieurs
REQUIRES = {"recent_guard", "echo"}
MODS = {"path", "op", "value"}


class Report(list):
    def need(self, ok, text):
        if not ok:
            self.append(text)


def check_ability(ref, out, ab, label):
    shape = ab["shape"]
    out.need(shape["type"] in SHAPES and SHAPES[shape["type"]] <= set(shape), label + " : forme")
    out.need(ab["cooldown_s"] > 0 and min(ab["range_m"], ab["cast_s"], ab["power_pct"], ab["resource_cost"], ab["recover_s"], ab["poise"]) >= 0, label + " : bornes")
    out.need(ab.get("affinity") is None or ab["affinity"] in ref.combat["affinities"], label + " : affinité")
    out.need(ab.get("requires") in REQUIRES | {None}, label + " : condition " + str(ab.get("requires")))
    out.need((ab.get("requires") == "echo") == any(e["type"] == "detonate" for e in ab["effects"]), label + " : faire éclater ses échos demande d'en avoir")
    leaps = [e for e in ab["effects"] if "lands" in e]
    out.need(not leaps or shape["type"] in ("circle", "around") and len(leaps) == 1, label + " : un seul bond frappe à l'arrivée, autour de lui")
    for e in ab["effects"]:
        kind = e["type"]
        if "lands" in e:
            out.need(kind == "leap" and e["lands"] is True, label + " : seul un bond frappe à l'arrivée")
        if kind not in EFFECTS or not EFFECTS[kind] <= set(e):
            out.append(label + " : effet " + str(kind))
            continue
        if kind == "status" or "status" in e:
            out.need(e["status"] in ref.combat["statuses"], label + " : état " + str(e["status"]))
        if kind == "status":
            out.need(e["on"] in ("hit", "self", "ally") and e["duration_s"] > 0 and e["value"] > 0, label + " : état mal défini")
            out.need(e["on"] != "hit" or shape["type"] not in ALLY_SHAPES, label + " : état ennemi sur une forme alliée")
        if kind == "zone":
            out.need(e["at"] in ("self", "target", "follow") and e["tick_s"] >= .25, label + " : zone")
        if kind == "wound":
            out.need(shape["type"] == "farthest" and 6 <= e["duration_s"] <= 15 and .7 <= e["close_at"] <= .95 and 0 < e["pct"] <= 700, label + " : plaie hors bornes")
        if kind == "summon":
            out.need(e["creature_id"] in ref.creature_combat, label + " : invocation")


# Chance la plus haute d'un objet précis par créature vaincue. Au-delà, ce n'est plus rare : une faute de frappe se voit ici.
GEAR_MOST = {"uncommon": .1, "rare": .1, "epic": .04, "legendary": .005, "mythic": 0}
MOST = {"gear": GEAR_MOST, "mount_skin": {**GEAR_MOST, "legendary": .03}, "resource": {"epic": .04, "legendary": .005}, "material": {}, "ingredient": {}, "consumable": {"epic": .04}}
GOLD_MOST = 80


# Le plus fort qu'une fiole puisse donner. Au-delà, les donjons ont été réglés pour rien.
SIPS = {"heal": {"ratio": .6}, "regen": {"ratio": .4, "duration_s": 20}, "share": {"ratio": .3, "alone": .3, "radius_m": 8}, "shield": {"ratio": .3, "duration_s": 20},
        "status": {"value": 1, "duration_s": 20}, "cleanse": {}, "revive": {"ratio": .5, "range_m": 5}}
BOONS = {"empower": 1, "haste": .2, "speed": .2}


def check_belt(ref, need):
    p = ref.combat["potion"]
    rows = {r["id"]: r for r in p["belt"]}
    need(len(rows) == len(p["belt"]), "ceinture : identifiant en double")
    for r in p["belt"]:
        need(ref.items.get(r["id"], {}).get("category") == "consumable" and r["slot"] in ("flask", "remedy") and r["effects"], r["id"] + " : fiole sans objet ou sans emplacement")
        for e in r["effects"]:
            most = SIPS.get(e["type"])
            need(most is not None and all(0 < e.get(k, 0) <= v for k, v in most.items()), r["id"] + " : effet inconnu ou trop fort")
            if e["type"] == "status":
                need(e["value"] <= BOONS.get(e["status"], 0), r["id"] + " : état interdit ou trop fort")
            need(set(e.get("statuses", ())) <= set(ILLS), r["id"] + " : ce mal ne se soigne pas")
            need(r["slot"] == "flask" or e["type"] == "cleanse", r["id"] + " : un remède ne fait que soigner un mal")
    plain = rows.get(p["item_id"], {"effects": []})["effects"]
    need(plain == [{"type": "heal", "ratio": p["heal_ratio"]}] and p["remedies_per_encounter"] == 1, "ceinture : la fiole ordinaire ne correspond plus")
    ward = p["wards"]
    need(sorted(ward["items"].values()) == sorted(ref.combat["affinities"]) and all(k == "ward_" + v and k in ref.items for k, v in ward["items"].items()), "gardes : une par affinité")
    need(.9 <= ward["taken"] < 1 and 0 < ward["minutes"] <= 60, "gardes : trop fortes ou trop longues")
    need(set(p["once"]) == {"titan_tear", "sela_dose"} <= set(rows) and not ref.items["sela_dose"]["tradable"], "les deux fioles limitées doivent le rester")
    need(all(k in ref.items for k in p["travel"]), "objet de route inconnu")


def check_salute(a, label, need):
    """Un salut retient un geste simple, ou répond à un boss qui le demande. Il ne remplace jamais un coup d'équipe."""
    want = a.get("salute")
    if want is None:
        return
    need("team_min" not in a and "ward" not in a, label + " : un salut ne défait pas un coup d'équipe")
    if "beside_m" in want:
        need(set(want) == {"beside_m"} and a["interruptible"] and a["cast_s"] >= 2 and 1 <= want["beside_m"] <= 5, label + " : relève hors bornes")
    else:
        need(set(want) == {"window_s", "hold_s"} and .3 <= want["window_s"] <= a["cast_s"] and 0 < want["hold_s"] <= 1.5, label + " : salut hors bornes")


WHEN = {"type", "first_s", "period_s", "warn_s"}
ROOMS = {"hush": {"type", "loud_s", "quiet_s", "grace_s", "steps_m", "calls"}, "lamp": {"type", "at", "reach_m", "calm_m", "wake_s", "soften", "burn_s"},
         "sweep": WHEN | {"width_m", "angles_deg", "player_hp", "creature_hp", "boss_poise"},
         "haven": WHEN | {"spots", "radius_m", "holds", "open", "player_hp"}, "gather": WHEN | {"modes", "radius_m", "player_hp"},
         "posts": WHEN | {"spots", "radius_m", "player_hp", "boss_poise"}, "call": WHEN | {"who", "sleep", "player_hp", "heal_hp"},
         "replay": WHEN | {"ago_s", "radius_m", "player_hp"}, "tide": {"type", "slack_s", "flow_s", "speed_mps", "angles_deg", "brace", "edge_m", "edge_hp"},
         "shrink": {"type", "feeders", "to_m", "rate_mps", "wake_s", "pinch_hp"}, "tremor": {"type", "calm_s", "breath_s", "blows", "player_hp"},
         "chase": {"type", "at", "speed_mps", "radius_m", "player_hp", "creature_hp"}, "refrain": {"type", "times", "rest_s", "ratio", "most_hp"}}


def check_room(ref, d, e, need):
    """Règle de salle : lisible, évitable, et jamais mortelle d'un seul coup."""
    r, label, edge = e.get("rule"), e["id"] + " : ", d["arena_radius_m"]
    foes = [s["creature_id"] for s in e["spawn"]]
    beasts = [c for c in foes if c in ref.creature_combat and not ref.creature_combat[c]["boss"]]
    need(e.get("hp_mult", 1) == 1 or beasts == foes and 1 < e["hp_mult"] <= 6, label + "vie des créatures hors bornes, ou boss retouché")
    if r is None:
        return
    need(type(r) is dict and set(r) == ROOMS.get(r.get("type")), label + "règle de salle inconnue ou incomplète")
    if type(r) is not dict or set(r) != ROOMS.get(r.get("type")):
        return
    kind, far = r["type"], lambda at: (at[0] ** 2 + at[1] ** 2) ** .5
    slowest = min(c["speed_mps"] for c in ref.classes.values())
    if "player_hp" in r:
        need(0 < r["player_hp"] <= (.15 if kind == "chase" else .4), label + "le lieu frappe trop fort")
    if "warn_s" in r:
        need(r["warn_s"] >= 1.5 and r["first_s"] >= r["warn_s"] + 1 and r["period_s"] >= r["warn_s"] + 2, label + "rendez-vous annoncé trop tard")
    if "spots" in r:
        spots = r["spots"]
        need(spots and all(len(at) == 2 and far(at) + r["radius_m"] <= edge for at in spots), label + "place hors de la salle")
        need(all(far((a[0] - b[0], a[1] - b[1])) > 2 * r["radius_m"] for i, a in enumerate(spots) for b in spots[:i]), label + "deux places se touchent")
        # Marcher sans courir jusqu'à la place la plus proche doit suffire, d'où qu'on parte près du centre.
        need(min(map(far, spots), default=0) - r["radius_m"] <= slowest * (r["warn_s"] - .5), label + "place trop loin pour le temps donné")
    if kind == "hush":
        need(3 <= r["loud_s"] <= 20 and .5 <= r["grace_s"] and r["grace_s"] + 1 <= r["quiet_s"] <= 6 and 1 <= r["steps_m"] <= 6, label + "silence hors bornes")
        calls = r["calls"]
        need(calls["creature_id"] in beasts and 1 <= calls["max"] <= 3, label + "renfort hors bornes")
        need(len(calls["at"]) == 2 and far(calls["at"]) <= edge, label + "renfort hors de la salle")
    elif kind == "lamp":
        need(len(r["at"]) == 2 and far(r["at"]) <= edge + r["reach_m"] - .8 and 1.5 <= r["reach_m"] <= 3, label + "lampe hors d'atteinte")
        need(4 <= r["calm_m"] <= 10 and 1 <= r["wake_s"] <= 6 and 0 < r["soften"] <= .6 and 10 <= r["burn_s"] <= 60, label + "lampe hors bornes")
        need(bool(beasts), label + "personne que la lampe puisse calmer")
    elif kind == "sweep":
        need(2 <= r["width_m"] <= edge / 2 and len(r["angles_deg"]) >= 1 and 0 < r["creature_hp"] <= .5 and 0 < r["boss_poise"] <= 120, label + "chaîne trop forte")
    elif kind == "haven":
        need(1 <= r["open"] <= len(r["spots"]) and r["holds"] >= 1 and 1.5 <= r["radius_m"] <= 4, label + "abris hors bornes")
        need(r["open"] * r["holds"] >= d["group_max"], label + "pas assez d'abris pour un groupe complet")
    elif kind == "gather":
        need(r["modes"] and set(r["modes"]) <= {"near", "apart"} and 2 <= r["radius_m"] <= 7, label + "rassemblement hors bornes")
        # Chacun au bord de la salle, écarté des autres : la place ne doit pas manquer.
        need("apart" not in r["modes"] or 2 * 3.1416 * (edge - 2) >= d["group_max"] * (r["radius_m"] + 1.5), label + "pas la place de s'écarter")
    elif kind == "posts":
        need(1 <= len(r["spots"]) <= max(3, d["group_target"]) and 1 <= r["radius_m"] <= 3 and 0 < r["boss_poise"] <= 120, label + "places à tenir hors bornes")
    elif kind == "call":
        need(r["who"] in ("other", "self") and type(r["sleep"]) is bool and not (r["sleep"] and r["who"] == "self") and 0 <= r["heal_hp"] <= .15, label + "appel hors bornes")
        need(r["warn_s"] >= 2.5 and r["period_s"] >= ref.combat["salute"]["cooldown_s"], label + "personne n'aurait le temps de répondre")
    elif kind == "replay":
        need(3 <= r["ago_s"] <= 8 and r["first_s"] - r["warn_s"] >= r["ago_s"] and 1.5 <= r["radius_m"] <= 4, label + "souvenir hors bornes")
        need(slowest * (r["warn_s"] - .5) >= r["radius_m"], label + "pas le temps de sortir d'un souvenir")
    elif kind == "tide":
        need(r["slack_s"] >= 4 and 2 <= r["flow_s"] <= 8 and r["angles_deg"] and .5 <= r["edge_m"] <= 3 and 0 < r["edge_hp"] <= .15, label + "courant hors bornes")
        need(0 < r["speed_mps"] < .8 * slowest and 0 <= r["brace"] < 1, label + "un courant qu'on ne peut pas remonter")
    elif kind == "shrink":
        need(r["feeders"] and set(r["feeders"]) <= set(beasts), label + "qui écrit doit être là, et ne pas être un boss")
        need(6 <= r["to_m"] < edge and .1 <= r["rate_mps"] <= 1 and 1 <= r["wake_s"] <= 6 and 0 < r["pinch_hp"] <= .15, label + "murs hors bornes")
    elif kind == "tremor":
        need(r["calm_s"] >= 4 and 2 <= r["breath_s"] <= 6 and 1 <= r["blows"] <= 6, label + "respiration hors bornes")
    elif kind == "chase":
        need(len(r["at"]) == 2 and far(r["at"]) <= edge and 0 < r["speed_mps"] < .8 * slowest and 1 <= r["radius_m"] <= 3 and 0 <= r["creature_hp"] <= .1, label + "coulée hors bornes")
    elif kind == "refrain":
        need(type(r["times"]) is int and 3 <= r["times"] <= 6 and 1 <= r["rest_s"] <= 4 and 0 < r["ratio"] <= 1 and 0 < r["most_hp"] <= .2, label + "refrain hors bornes")


# Une pièce trempée à fond ne vaut jamais plus d'un dixième de plus : les donjons sont réglés sur le butin, pas sur la forge.
TEMPER_MOST = .1


def check_temper(ref, need):
    eq = ref.raw["equipment"]
    rules, order = eq["temper"], [r for r in eq["rarity_mult"] if r != "mythic"]
    tiers = [rules["max_tier"].get(r, 0) for r in order]
    need(set(rules["max_tier"]) == set(order) and all(type(t) is int and 0 < t <= 9 for t in tiers) and tiers == sorted(tiers), "trempe : un palier par rareté, qui ne baisse jamais")
    need(0 < rules["per_tier"] and rules["per_tier"] * max(tiers) <= TEMPER_MOST + 1e-9, "trempe : trop forte pour les donjons")
    gold = rules["gold_per_level"]
    need(len(gold) == max(tiers) and all(type(g) is int and g > 0 for g in gold) and gold == sorted(gold), "trempe : un prix par palier, qui ne baisse jamais")
    need(not [i for i in ref.items if temper.split(i)[1]], "trempe : aucun objet écrit à la main ne finit par « _t » et un chiffre")
    ladder = {}
    for e in ref.equipment.values():
        item = ref.items.get(e["id"])
        if item is not None and item["rarity"] in order:
            plain = ref.curve(e["item_level"]) * eq["rarity_mult"][item["rarity"]]
            ladder.setdefault((e["class_id"], e["slot"]), []).append((item["min_level"], order.index(item["rarity"]), plain, plain * temper.gain(rules, temper.most(rules, item)), e["id"]))
    for rows in ladder.values():
        for low in rows:
            for high in rows:
                if low[0] < high[0]:
                    need(low[3] <= high[3], low[4] + " trempée à fond : plus forte que " + high[4] + " trempée à fond")
                    need(low[1] > high[1] or low[3] <= high[2], low[4] + " trempée à fond : plus forte que " + high[4] + " toute neuve")


def check(ref):
    out, need = Report(), None
    need = out.need
    caps, rules = ref.combat["caps"], ref.combat["ranks"]
    need(ref.combat["tick_hz"] == 20, "cadence différente de world_rules")
    need(len(rules["point_cost"]) == len(rules["gold_cost"]) == rules["max"], "coût des rangs")

    check_belt(ref, need)
    check_temper(ref, need)

    duel = ref.combat["versus"]
    need(set(duel["classes"]) == set(ref.classes), "duels : un réglage par classe")
    need(all(.5 <= row[k] <= 1.5 for row in duel["classes"].values() for k in ("dealt", "taken")), "duels : réglage hors de 0,5 à 1,5")

    wear = duel["recovery"]
    need(0 < wear["min"] <= 1 and wear["loss_per_s"] >= 0 and wear["after_s"] >= 0 and wear["forget_s"] > 0, "duels : usure des soins")

    for name, rows in ref.combat["group_scaling"].items():
        steps = [(r["size"], r["hp"], r["power"]) for r in rows]
        need(all(a[0] < b[0] and a[1] <= b[1] and a[2] <= b[2] for a, b in zip(steps, steps[1:])), name + " : un groupe plus grand ne doit jamais être plus facile")
        need(steps[0][1:] == (1, 1), name + " : le plus petit groupe garde les créatures d'origine")

    owned = set()
    for cls in ref.classes.values():
        cid = cls["id"]
        need(len(cls["abilities"]) == 8, cid + " : huit techniques attendues")
        need(ref.equipment.get(cls["starter_weapon"], {}).get("class_id") == cid, cid + " : arme de départ")
        need(ref.items[cls["starter_weapon"]]["min_level"] == 1, cid + " : arme de départ trop haute")
        owned.update(cls["abilities"])
        for slot, aid in enumerate(cls["abilities"], 1):
            ab = ref.abilities.get(aid)
            if ab is None:
                out.append(cid + " : technique absente " + aid)
                continue
            need(ab["class_id"] == cid and ab["slot"] == slot, aid + " : classe ou emplacement")
            need(ref.equipment.get(ab["weapon_item"], {}).get("class_id") == cid, aid + " : arme d'une autre classe")
            need(ab["gauge_cost"] <= cls["gauge"]["max"], aid + " : jauge inatteignable")
            need(ab["shape"]["type"] not in TEAM and not {"ward", "team_min"} & set(ab), aid + " : une forme de boss")
            check_ability(ref, out, ab, aid)
            need(len(ab["mutations"]) == 2, aid + " : deux mutations attendues")
            for m in ab["mutations"]:
                for rank in (3, rules["max"]):
                    try:
                        check_ability(ref, out, ref.ability(aid, rank, m["id"]), m["id"])
                    except (RuleError, KeyError, TypeError) as exc:
                        out.append(f"{m['id']} : {exc}")
            if "combo" in ab:
                need(set(ab["combo"]["after"]) <= set(cls["abilities"]) and aid not in ab["combo"]["after"], aid + " : enchaînement")
                need(ab["combo"]["window_s"] > 0, aid + " : fenêtre d'enchaînement")
                try:
                    check_ability(ref, out, apply_mods(ab, ab["combo"]["mods"]), aid + " (enchaînement)")
                except (RuleError, KeyError) as exc:
                    out.append(f"{aid} : {exc}")
    need(owned == set(ref.abilities), "techniques sans classe : " + str(sorted(set(ref.abilities) - owned)))
    for v in ref.voies.values():
        for key in ("x", "l"):
            check_ability(ref, out, v[key], v[key]["id"])

    waiting = {"sap_dagger"}  # la classe à dagues n'existe pas encore
    for item in ref.items.values():
        if item["category"] in ("weapon", "armor"):
            need(item["id"] in ref.equipment or item["id"] in waiting, item["id"] + " : équipement sans statistiques")
    ladder = {}
    for e in ref.equipment.values():
        item = ref.items.get(e["id"])
        if item is None:
            out.append(e["id"] + " : objet inconnu")
            continue
        need((e["slot"] == "weapon") == (item["category"] == "weapon"), e["id"] + " : emplacement")
        need(item["rarity"] != "mythic", e["id"] + " : un mythique ne donne pas de puissance")
        need(1 <= e["item_level"] <= item["min_level"] + 1, e["id"] + " : niveau d'objet au-dessus de son niveau requis")
        ladder.setdefault((e["class_id"], e["slot"]), []).append((item["min_level"], ref.curve(e["item_level"]) * ref.raw["equipment"]["rarity_mult"][item["rarity"]]))
        if "legendary_effect" in e:
            fx = e["legendary_effect"]
            need(item["rarity"] == "legendary", e["id"] + " : effet légendaire")
            need(ref.abilities[fx["ability_id"]]["class_id"] == e["class_id"], e["id"] + " : effet d'une autre classe")
            for m in [None] + [m["id"] for m in ref.abilities[fx["ability_id"]]["mutations"]]:
                try:
                    check_ability(ref, out, ref.ability(fx["ability_id"], 3, m, fx["mods"]), e["id"])
                except (RuleError, KeyError) as exc:
                    out.append(f"{e['id']} avec {m} : {exc}")
    for key, rows in ladder.items():
        rows.sort()
        need(all(a[1] <= b[1] for a, b in zip(rows, rows[1:])), f"{key} : puissance qui baisse quand le niveau monte")

    for cid, row in ref.creature_combat.items():
        if cid not in ref.creatures:
            out.append(cid + " : créature inconnue")
            continue
        need(ref.creatures[cid]["disposition"] != "passive", cid + " : une créature passive ne se combat pas")
        need(row["attacks"] and any(a["priority"] == 1 for a in row["attacks"]), cid + " : attaque de base")
        need(row["hp"] > 0 and row["power"] > 0 and row["poise_max"] > 0, cid + " : statistiques")
        for a in row["attacks"]:
            check_ability(ref, out, a, a["id"])
            need(bool(a["telegraph"]), a["id"] + " : annonce absente")
            need(a["cast_s"] >= .4, a["id"] + " : annonce trop brève")
            check_salute(a, a["id"], need)
            need(a["power_pct"] < 150 or a["cast_s"] >= .9, a["id"] + " : coup lourd annoncé trop tard")
            ward, team = a.get("ward"), a["shape"]["type"] in TEAM or "ward" in a
            need(a["shape"]["type"] != "everyone" or (a["interruptible"] and a["cast_s"] >= 2) or (ward and a["cast_s"] >= 5), a["id"] + " : inévitable sans parade")
            # Un coup d'équipe ne tombe jamais sur une personne seule, et laisse le temps de se le dire.
            need(team == ("team_min" in a) and (not team or (row["boss"] and a["team_min"] >= 2 and a["cooldown_s"] >= 15 and a["cast_s"] >= 1.5)), a["id"] + " : coup d'équipe mal réservé")
            need(ward is None or (a["shape"]["type"] == "everyone" and 0 < ward <= .05), a["id"] + " : rempart hors bornes")
            need(a["shape"]["type"] != "share" or (a["cast_s"] >= 2.5 and 3 <= a["shape"]["radius_m"] <= 6), a["id"] + " : on n'a pas le temps de se rejoindre")
            need(a["shape"]["type"] != "brunt" or (a["cast_s"] >= 2 and .3 <= a["shape"]["hold"] < 1), a["id"] + " : coup à encaisser hors bornes")
        trait = row.get("trait")
        if trait:
            need(row["boss"] and trait["type"] in ("echo", "door", "links", "canon"), cid + " : trait inconnu")
            if trait["type"] == "echo":
                need(0 < trait["ratio"] <= 1 and 0 < trait["same_cast_s"] < 1, cid + " : écho hors bornes")
            elif trait["type"] == "links":
                need(type(trait["links"]) is int and 1 <= trait["links"] <= 12 and 0 < trait["guard"] * trait["links"] <= .6, cid + " : chaîne hors bornes")
                need(any(a["interruptible"] for a in row["attacks"]), cid + " : aucun maillon ne peut tomber")
            elif trait["type"] == "canon":
                need(0 < trait["repeat"] <= .5 and .5 <= trait["delay_s"] <= 3 and 1.5 <= trait["silence_s"] <= 5 and trait["every_s"] >= 15, cid + " : canon hors bornes")
            else:
                need(3 <= trait["answers"] <= 12 and 1 < trait["anger_per_hit"] < 1.1 and 1 < trait["anger_max"] <= 3 and 0 <= trait["answer_heal"] <= .4, cid + " : colère hors bornes")
                need(sum(a["interruptible"] for a in row["attacks"]) >= 2, cid + " : il faut de quoi répondre")
        last = 1
        for ph in row["phases"]:
            need(0 < ph["hp_below"] < last, cid + " : ordre des phases")
            last = ph["hp_below"]
            need(all(s["creature_id"] in ref.creature_combat for s in ph["summon"]), cid + " : renfort inconnu")
        if row["variants"]:
            need(row["variants"][0]["id"] == "base" and all(v["weight"] > 0 for v in row["variants"]), cid + " : variantes")
        for v in row["variants"]:
            need(max(v["hp_mult"], v["power_mult"]) <= 2, cid + " : variante hors bornes")
    old = list(ref.ages.values())
    need([a["size"] for a in old] == sorted({a["size"] for a in old}) and [a["hp_mult"] for a in old] == sorted({a["hp_mult"] for a in old}), "âges : la taille et la vie montent ensemble")
    adult = ref.ages.get("adult")
    need(adult is not None and adult["level"] == 0 and all(adult[k] == 1 for k in adult if k.endswith("_mult") or k == "size"), "âges : l’adulte est la mesure de tout")
    for a in old:
        need(a["name"].count("{name}") == 1 and a["weight"] > 0 and .4 <= a["size"] <= 2.5 and .3 <= a["power_mult"] <= 3 and a["cast_mult"] >= 1 and abs(a["level"]) <= 3 and a["hostile_from_level"] >= 1, a["id"] + " : âge hors bornes")
        need(a["loot_mult"] <= a["hp_mult"] or a["hp_mult"] < 1, a["id"] + " : rapporte plus que l’effort demandé")
    for c in ref.creatures.values():
        if c["disposition"] in ("hostile", "boss"):
            need(c["id"] in ref.creature_combat, c["id"] + " : fiche de combat absente")

    forbidden = ref.raw["loot_tables"]["rules"]["forbidden_rarities"]
    for t in ref.loot_tables.values():
        need(t["creature_id"] in ref.creature_combat, t["id"] + " : créature")
        need(0 <= t["gold_min"] <= t["gold_max"] <= GOLD_MOST, t["id"] + " : or")
        seen = set()
        for roll in t["rolls"]:
            need(0 < roll["chance"] <= 1 and roll["entries"], t["id"] + " : tirage " + roll["id"])
            for e in roll["entries"]:
                item = ref.items.get(e["item_id"])
                if item is None:
                    out.append(t["id"] + " : objet inconnu " + e["item_id"])
                    continue
                seen.add(e["item_id"])
                need(item["rarity"] not in forbidden, t["id"] + " : mythique dans un butin ordinaire")
                part = roll["chance"] * e["weight"] / sum(x["weight"] for x in roll["entries"])
                need(part <= MOST.get(item["category"], MOST["gear"]).get(item["rarity"], 1), t["id"] + " : trop fréquent, " + e["item_id"])
                need(e["weight"] > 0 and 1 <= e["min_qty"] <= e["max_qty"] <= item["stack_limit"], t["id"] + " : quantité")
        if "pity" in t:
            need(t["pity"]["roll_id"] in {r["id"] for r in t["rolls"]} and t["pity"]["after_failures"] > 0, t["id"] + " : garantie")
        need(set(ref.creatures[t["creature_id"]]["loot_ids"]) <= seen, t["id"] + " : loot_ids absent de la table")

    hail = ref.combat["salute"]
    need(2 <= hail["range_m"] <= 15 and hail["busy_s"] >= 0 and hail["cooldown_s"] >= 2, "salut hors bornes")

    for d in ref.dungeons.values():
        need(1 <= d["group_min"] <= d["group_target"] <= d["group_max"], d["id"] + " : taille du groupe")
        raid = d["group_min"] > 1
        need(d["scaling"] == {"table": "raid" if raid else "dungeon", "below_target": "none"}, d["id"] + " : réglage de groupe")
        need(d["solo_policy"] == ("refused_raid" if raid else "allowed_unscaled"), d["id"] + " : entrée seul")
        need(d["loot_lock_h"] >= (160 if raid else 20), d["id"] + " : butin trop fréquent")
        need(d["entrance_zone_ids"] and d["entrance_zone_ids"][0] == d["zone_id"], d["id"] + " : entrée")
        door, herald = d["door"], d["herald"]
        need(door["kind"] == "open" and set(door) == {"kind"} or door["kind"] == "sealed" and set(door) == {"kind", "min_level"}
             and d["recommended_level"] - 2 <= door["min_level"] <= d["recommended_level"], d["id"] + " : porte")
        need(len(herald["lines"]) == 2 and all(0 < len(x) <= 90 for x in (*herald["lines"], herald["last"])), d["id"] + " : annonce")
        prize = ref.items.get(d["first"]["item_id"])
        need(prize is not None and (prize["category"], prize["rarity"], prize["stack_limit"]) == ("relic", "mythic", 1) and prize["npc_reference_gold"] is None and prize["tradable"] and bool(d["first"]["look"]), d["id"] + " : relique")
        story = d["story_mode"]
        need(story is None or (story["reward"] == "quest_only" and 0 < story["hp_mult"] < 1 and 0 < story["power_mult"] < 1
                               and story["after_failures"] >= 1 and story["max_players"] == 1 and not raid), d["id"] + " : version récit")
        ways, paid = ref.versions(d["id"]), []
        need(len(ways) == len(d.get("versions", {}).get("others", {})) + 1, d["id"] + " : version en double")
        need(len({e["id"] for v in ways.values() for e in v["encounters"]}) == sum(len(v["encounters"]) for v in ways.values()), d["id"] + " : rencontres en double")
        for v in ways.values():
            last = v["encounters"][-1]["spawn"][0]["creature_id"]
            need(ref.creature_combat[last]["boss"], d["id"] + " : le dernier combat n'est pas un boss")
            need(v["boss_outcome"] in ("falls", "yields") and (v["boss_outcome"] == "falls" or bool(v["boss_outcome_text"])), d["id"] + " : fin du boss")
            for e in v["encounters"]:
                check_room(ref, d, e, need)
                for s in e["spawn"]:
                    need(s["count"] > 0 and s["creature_id"] in ref.creature_combat, e["id"] + " : apparition")
                    need(ref.creatures[s["creature_id"]]["zone_id"] == d["zone_id"], e["id"] + " : créature d'une autre zone")
            table = next(t for t in ref.loot_tables.values() if t["creature_id"] == last)
            paid.append((table["gold_min"], table["gold_max"], sorted((r["id"], r["chance"]) for r in table["rolls"]), ref.creatures[last]["level"]))
        need(all(p == paid[0] for p in paid), d["id"] + " : le vote de la ville changerait le butin")

    first = ref.raw["dungeons"]["first_rules"]
    prizes = {d["first"]["item_id"] for d in ref.dungeons.values()}
    need(len(prizes) == len(ref.dungeons) and not prizes & set(ref.equipment), "une relique par donjon, sans aucune statistique")
    need(not prizes & {e["item_id"] for t in ref.loot_tables.values() for r in t["rolls"] for e in r["entries"]} and not prizes & {r["output_item"] for r in ref.recipes.values()}, "une relique de première victoire ne se trouve nulle part ailleurs")
    need(0 < first["tie_s"] <= 30 and 24 <= first["dry_h"] <= 168 and 1 <= first["per_account"] < len(ref.dungeons) and 0 <= first["level_margin"] <= 3 and first["keep"] >= 5, "premières victoires hors bornes")

    import json
    from pathlib import Path
    eco = json.loads((Path(__file__).resolve().parents[2] / "design/data/economy.json").read_text(encoding="utf-8"))
    for r in ref.recipes.values():
        price = ref.items[r["output_item"]]["npc_reference_gold"]
        inputs = [(ref.items[i["item_id"]]["npc_reference_gold"], i["qty"]) for i in r["inputs"]]
        if price is not None and all(p is not None for p, _ in inputs):
            gain = price * r["output_qty"] * eco["supply"]["npc_buyback_max_fraction"]
            need(gain <= sum(p * q for p, q in inputs) + r["fee_gold"], r["id"] + " : or infini par rachat")
    need(caps["damage_reduction"] < 1 and caps["slow"] < 1, "plafonds")
    return out


def main():
    ref = Reference.load()
    problems = check(ref)
    for p in problems:
        print("ERREUR", p)
    if problems:
        raise SystemExit(1)
    print("OK : %d classes, %d techniques, %d mutations, %d équipements, %d fiches de combat, %d tables de butin, %d donjons."
          % (len(ref.classes), len(ref.abilities), sum(len(a["mutations"]) for a in ref.abilities.values()),
             len(ref.equipment), len(ref.creature_combat), len(ref.loot_tables), len(ref.dungeons)))


if __name__ == "__main__":
    main()
