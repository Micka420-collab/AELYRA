"""La Trame : chaque point tient sa promesse, le serveur refuse le reste, et sans arbre rien ne change."""
import copy
import json
import math
import random
import re
import unittest

from tests.combat.test_combat import REF, armed, kinds, run, stage, striker
from tools.combat import traces, trame
from tools.combat.bots import build
from tools.combat.check import Report, check_ability
from tools.combat.engine import Combat
from tools.combat.reference import Reference, RuleError
from tools.combat.talents import DEEDS, FIGHT, MOMENTS, SHEET, SIDES, STATS, WHENS, Trame

LOOM = REF.trame
CLASSES = tuple(REF.classes)
SPOT = {"type": "zone", "to": "other", "radius_m": 1, "duration_s": 9, "tick_s": 9, "damage_pct": 0, "heal_pct": 0}     # se pose là où est la personne d'en face
GAUGE = {"type": "gauge", "value": 1}


def knot(*do, **row):
    """Un point fait pour l'essai."""
    return {"id": "essai", "ability": None, "when": None, "status": None, "each": 1, "every_s": 1, "do": list(do), **row}


def sew(unit, stats=None, on=None, **sides):
    """Donne à une unité les points de l'essai, sans passer par un arbre."""
    unit.trame = {"stats": stats or {}, "dealt": [], "taken": [], "mended": [], "on": {k: v if type(v) is list else [v] for k, v in (on or {}).items()}, **sides}
    return unit


def bonus(value=.1, when=None, status=None):
    return {"when": when, "status": status, "value": value}


def own():
    """Les mêmes données, avec des arbres que l'essai peut abîmer."""
    return Reference({**REF.raw, "talents": copy.deepcopy(REF.raw["talents"])}, REF.combat)


def tree_with(*effects, rank=1, level=10, cls="blade"):
    """Fiche d'un personnage dont le premier point de l'arbre donne ces effets."""
    ref = own()
    ref.trame.trees[cls]["nodes"][0]["effects"] = list(effects)
    return ref.character(cls, level=level, talents=str(rank))


def friend(f, cls="blade", at=(0, 3), level=10):
    return f.add_player(REF.character(cls, level=level), *at)


def still(f):
    """Ni hasard ni coup critique : deux combats se comparent au dernier chiffre."""
    f.rng.next = lambda: .5
    return f


class PatternTest(unittest.TestCase):
    """Un patron vient d'un client : rien de ce qu'il dit n'est cru sur parole."""

    def refused(self, why, cls="blade", level=24, code=""):
        with self.assertRaises(RuleError) as caught:
            REF.character(cls, level=level, talents=code)
        self.assertEqual(str(caught.exception), why)

    def test_only_plain_digits_are_read(self):
        for bad in ("x", "1 ", "-1", "1.0", "²", "٣", "１", "1\n", "\x00", "0" * 34, 1, 1.5, True, [1], ["1"], b"1", {"a": 1}):
            self.refused("Patron illisible", code=bad)
        for code in ("4", "9", "002", "0" * 9 + "2", "0" * 30 + "2"):
            self.refused("Rang trop haut", code=code)
        self.assertEqual(LOOM.decode("blade", ""), [0] * 33)
        self.assertEqual(LOOM.decode("blade", "0" * 33), [0] * 33)

    def test_each_refusal_says_why(self):
        self.refused("Points insuffisants", level=1, code="1")
        self.refused("Points insuffisants", level=3, code="3")
        self.refused("Un seul maître-point à la fois", code="0" * 9 + "1" + "0" * 9 + "1")
        self.refused("Ce point s’ouvre au niveau 6", level=5, code="301")
        self.refused("Il faut d’abord 3 points dans cette branche", code="111")
        self.refused("Il faut d’abord 3 points dans cette branche", code="0010000000" + "33")           # les points d'à côté ne comptent pas
        self.refused("Ce point s’ouvre au niveau 20", level=19, code="3313131011")
        self.refused("Il faut d’abord 16 points dans cette branche", code="3313131001")
        self.refused("Ce point s’ouvre au niveau 13", level=12, code="32" + "0" * 8 + "32" + "0" * 18 + "1")
        self.refused("Il faut d’abord 5 points dans chacune des deux branches", code="33" + "0" * 8 + "31" + "0" * 18 + "1")
        self.refused("Il faut d’abord 5 points dans chacune des deux branches", code="33" + "0" * 8 + "32" + "0" * 18 + "01")
        with self.assertRaises(RuleError) as caught:
            LOOM.encode("blade", {"axe_husk_1": 1})
        self.assertEqual(str(caught.exception), "Point d’une autre classe")
        for cls in ("paladin", "", None):
            with self.assertRaises(RuleError):
                LOOM.decode(cls, "")

    def test_a_stratum_never_opens_itself(self):
        """Neuf points posés au quatrième étage n'y comptent pas : il faut ceux des trois premiers."""
        self.refused("Il faut d’abord 9 points dans cette branche", code="331" + "0000" + "3")
        REF.character("blade", level=24, talents="33111003")

    def test_the_last_level_of_each_gate(self):
        for code, level in (("1", 2), ("301", 6), ("33101", 10), ("3312101", 13), ("331213001", 16), ("3313131011", 20), ("32" + "0" * 8 + "32" + "0" * 18 + "1", 13)):
            REF.character("blade", level=level, talents=code)
            with self.assertRaises(RuleError, msg=code):
                REF.character("blade", level=level - 1, talents=code)

    def test_points_come_from_the_level_alone(self):
        self.assertEqual([LOOM.points(n) for n in (1, 2, 24, 60)], [0, 1, 23, 59])
        for cls in CLASSES:
            for level in (1, 2, 13, 24, 60):
                for seed in range(6):
                    code = traces.scatter(REF, cls, level, random.Random(seed))
                    ranks = LOOM.decode(cls, code)
                    self.assertLessEqual(sum(ranks), level - 1)
                    self.assertEqual(LOOM.encode(cls, ranks), code)
                    self.assertEqual(LOOM.encode(cls, {n["id"]: r for n, r in zip(LOOM.tree(cls)["nodes"], ranks)}), code)
                    self.assertEqual(sum(LOOM.spent(cls, ranks).values()) + sum(r for n, r in zip(LOOM.tree(cls)["nodes"], ranks) if n["kind"] == "seam"), sum(ranks))

    def test_any_text_gives_a_sheet_or_a_known_refusal(self):
        rng, seen = random.Random(4), set()
        for _ in range(600):
            cls, level = rng.choice(CLASSES), rng.randint(1, 30)
            code = traces.forge(REF, cls, level, traces.scatter(REF, cls, level, rng), rng)
            try:
                sheet = REF.character(cls, level=level, talents=code)
                self.assertTrue(all(math.isfinite(sheet[k]) and sheet[k] > 0 for k in SHEET))
                self.assertLessEqual(sum(int(c) for c in code), level - 1)
                seen.add("permis")
            except RuleError as why:
                seen.add(re.sub(r"\d+", "N", str(why)))
        self.assertEqual(seen, {"permis", "Patron illisible", "Rang trop haut", "Points insuffisants", "Un seul maître-point à la fois", "Ce point s’ouvre au niveau N",
                                "Il faut d’abord N points dans cette branche", "Il faut d’abord N points dans chacune des deux branches"})

    def test_recommended_trees_hold_at_every_level(self):
        for cls in CLASSES:
            for p in LOOM.tree(cls)["patterns"]:
                for level in range(1, 25):
                    code = LOOM.follow(cls, p["id"], level)
                    self.assertEqual(sum(LOOM.decode(cls, code)), level - 1, p["id"])
                    REF.character(cls, level=level, talents=code)
                self.assertEqual(LOOM.follow(cls, p["id"], 60), LOOM.follow(cls, p["id"], 24))
        with self.assertRaises(RuleError):
            LOOM.follow("blade", "axe_husk", 10)

    def test_an_old_pattern_never_costs_a_point(self):
        """Quand la sauvegarde existera : un patron qui ne tient plus rend tous ses points, il ne bloque personne."""
        version, code = LOOM.tree("blade")["version"], "331"
        self.assertEqual(LOOM.restore("blade", 10, version, code), (code, False))
        self.assertEqual(LOOM.restore("blade", 10, version, code + "000"), (code, False))
        for level, v, text in ((10, version + 1, code), (5, version, code), (2, version, code), (10, version, "9"), (10, version, "pas un patron"), (10, version, 331), (10, None, code)):
            self.assertEqual(LOOM.restore("blade", level, v, text), ("", True))
        self.assertEqual(LOOM.restore("blade", 10, version + 1, ""), ("", False))

    def test_one_tree_per_class(self):
        twice = copy.deepcopy(REF.raw["talents"])
        twice["records"].append(twice["records"][0])
        with self.assertRaises(RuleError):
            Trame(twice)


class SheetTest(unittest.TestCase):
    """Ce que l'arbre change sur la fiche et dans les techniques."""

    def test_without_a_point_nothing_changes(self):
        for cls in CLASSES:
            bare = REF.character(cls, level=24)
            self.assertEqual(REF.character(cls, level=24, talents=""), bare)
            self.assertEqual(REF.character(cls, level=24, talents="0" * 33), bare)
            self.assertNotIn("talents", bare)
            self.assertIsNone(LOOM.weave(cls, [0] * 33))

    def test_a_sheet_says_how_it_was_built(self):
        """Qui refait une fiche, par exemple pour retirer l'effet d'une arme, retrouve les rangs, les mutations et l'arbre sans deviner."""
        for cls in CLASSES:
            for p in LOOM.tree(cls)["patterns"]:
                for level, rarity in ((4, "common"), (24, "legendary")):
                    made = build(REF, cls, level, rarity, p["id"])
                    sheet = REF.character(**made)
                    self.assertEqual((sheet["learned"], sheet["talents"]["code"]), ({"ranks": made["ranks"], "mutations": made["mutations"]}, made["talents"]))
                    self.assertEqual(REF.character(**{**made, **sheet["learned"], "talents": sheet["talents"]["code"]}), sheet)

    def test_sheet_gains(self):
        bare = REF.character("blade", level=10)
        for stat in SHEET:
            for rank in (1, 3):
                sheet = tree_with({"type": "stat", "stat": stat, "value": .04}, rank=rank)
                want = bare[stat] + .04 * rank if stat in ("armor", "endurance_max") else bare[stat] * (1 + .04 * rank)
                self.assertAlmostEqual(sheet[stat], want)
                self.assertEqual({k: v for k, v in sheet.items() if k not in (stat, "talents")}, {k: v for k, v in bare.items() if k != stat})

    def test_two_points_add_up(self):
        nodes = LOOM.tree("blade")["nodes"]
        self.assertEqual((nodes[0]["effects"][0]["stat"], nodes[7]["effects"][1]["stat"]), ("hp", "hp"))
        code = "3312110" + "3"
        gain = 3 * nodes[0]["effects"][0]["value"] + 3 * nodes[7]["effects"][1]["value"]
        self.assertAlmostEqual(REF.character("blade", level=24, talents=code)["hp"], REF.character("blade", level=24)["hp"] * (1 + gain))

    def test_every_technique_of_the_class_follows(self):
        def gains(stat, cls):
            sheet, bare = tree_with({"type": "stat", "stat": stat, "value": .1}, rank=2, level=20, cls=cls), REF.character(cls, level=20)
            out = {}
            for aid, ab in bare["abilities"].items():
                new = sheet["abilities"][aid]
                out[aid, "poise"] = ab["poise"], new["poise"]
                for old, e in zip(ab["effects"], new["effects"]):
                    for k in ("pct", "heal_pct", "value", "damage_pct", "duration_s"):
                        if k in old:
                            out[aid, e["type"], e.get("status"), k] = old[k], e[k]
            return {k: v for k, v in out.items() if v[0]}
        wanted = {"healing": lambda k: k[1:] in ((("heal"), None, "pct"), ("group_heal", None, "pct"), ("zone", None, "heal_pct"), ("status", "regen", "value")),
                  "shielding": lambda k: k[1] == "shield" and k[-1] == "pct", "poise": lambda k: k[1] == "poise",
                  "lasting": lambda k: k[1] == "status" and k[2] in ("bleed", "rot", "burn") and k[-1] == "value"}
        for stat, mine in wanted.items():
            seen = 0
            for cls in CLASSES:
                for key, (old, new) in gains(stat, cls).items():
                    self.assertAlmostEqual(new, old * 1.2 if mine(key) else old, msg=(stat, key))
                    seen += mine(key)
            self.assertGreater(seen, 1, stat)

    def test_changes_to_one_technique(self):
        def sheet(op, value, path="power_pct", rank=2):
            return tree_with({"type": "mod", "ability": "ab_sword_1", "path": path, "op": op, "value": value}, rank=rank)["abilities"]
        bare = REF.character("blade", level=10)["abilities"]
        self.assertAlmostEqual(sheet("pct", .05)["ab_sword_1"]["power_pct"], bare["ab_sword_1"]["power_pct"] * 1.1)
        self.assertAlmostEqual(sheet("pct", -.05)["ab_sword_1"]["power_pct"], bare["ab_sword_1"]["power_pct"] * .9)
        self.assertAlmostEqual(sheet("add", -.1, "cooldown_s")["ab_sword_1"]["cooldown_s"], bare["ab_sword_1"]["cooldown_s"] - .2)
        row = {"type": "status", "status": "slow", "value": .1, "duration_s": 2, "on": "hit"}
        self.assertEqual(sheet("append", row, "effects")["ab_sword_1"]["effects"], bare["ab_sword_1"]["effects"] + [row])
        self.assertEqual({k: v for k, v in sheet("pct", .05).items() if k != "ab_sword_1"}, {k: v for k, v in bare.items() if k != "ab_sword_1"})
        again = REF.character("blade", level=10)["abilities"]
        self.assertEqual(again, bare, "les données communes ne bougent pas")

    def test_the_tree_comes_after_ranks_mutations_and_weapon(self):
        """Un pourcentage de la Trame compte sur la technique déjà montée, pas sur celle du niveau 1."""
        ranks, mutations = {"ab_sword_1": 5}, {"ab_sword_1": "ab_sword_1_a"}
        args = dict(level=24, ranks=ranks, mutations=mutations, gear={"weapon": "thirteenth_stitch"})
        full, sewn = REF.character("blade", **args), REF.character("blade", **args, talents="0" * 11 + "3")
        self.assertAlmostEqual(sewn["abilities"]["ab_sword_1"]["power_pct"], full["abilities"]["ab_sword_1"]["power_pct"] * 1.09)

    def test_creatures_answer_to_the_trees(self):
        rule = REF.combat["answer"]
        for level in (1, rule["after_level"]):
            self.assertEqual(REF.answer(level), (1, 1), "rien ne change pour les premiers niveaux")
        for level in (rule["after_level"] + 1, 24):
            hp, power = REF.answer(level)
            more = level - rule["after_level"]
            self.assertAlmostEqual(hp, 1 + more * rule["hp_per_level"])
            self.assertAlmostEqual(power, 1 + more * rule["power_per_level"])
            crab, row = REF.creature("keel_crab", level=level), REF.creature_combat["keel_crab"]
            self.assertAlmostEqual(crab["hp"], row["hp"] * REF.curve(level) * hp)
            self.assertAlmostEqual(crab["power"], row["power"] * REF.curve(level) * power)
            pearl, look = REF.creature("keel_crab", "pearl", level, 1.5, .8), next(v for v in row["variants"] if v["id"] == "pearl")
            self.assertAlmostEqual(pearl["hp"], crab["hp"] * look["hp_mult"] * 1.5, msg="la taille du groupe et la variante comptent toujours")
            self.assertAlmostEqual(pearl["power"], crab["power"] * look["power_mult"] * .8)


class MomentTest(unittest.TestCase):
    """Les seize moments : chacun arrive quand il doit, et connaît la personne d'en face."""

    def duel(self, **k):
        """Un adversaire qui frappe une fois, dans six dixièmes de seconde."""
        f, p, c = stage(at=3, **k)
        armed(f, c, striker("hit", .6))
        return f, p, c

    def scenes(self):
        def dodge():
            f, p, _ = stage()
            return f, p, None, lambda: f.dodge(p.uid, 0, 1)

        def evade():
            f, p, c = self.duel()
            return f, p, c, lambda: (run(f, .55), f.dodge(p.uid, 0, 1))

        def perfect():
            f, p, c = self.duel()
            return f, p, c, lambda: (run(f, .45), f.cast(p.uid, "ab_sword_3", None, (c.x, c.y)))

        def strike():
            f, p, c = stage()
            return f, p, c, lambda: f.cast(p.uid, "ab_sword_1", c.uid)

        def chain():
            f, p, c = stage("axe")
            return f, p, c, lambda: (p.history.update(ab_axe_2=f.now), setattr(p, "gauge", 5), f.cast(p.uid, "ab_axe_6", c.uid, (c.x, c.y)))

        def spend():
            f, p, _ = stage("staff", at=20)
            p.gauge = 5
            return f, p, None, lambda: f.cast(p.uid, "ab_staff_6", None, (2, 0))        # une zone posée dans le vide

        def interrupt():
            f, p, c = stage()
            armed(f, c, striker("spell", 3.0, shape={"type": "everyone"}, interruptible=True))
            return f, p, c, lambda: (run(f, .5), f.cast(p.uid, "ab_sword_5", c.uid))

        def stagger():
            f, p, c = stage()
            c.stats["poise_max"] = 1
            return f, p, c, lambda: f.cast(p.uid, "ab_sword_1", c.uid)

        def kill():
            f, p, c = stage()
            c.hp = .01
            return f, p, c, lambda: f.cast(p.uid, "ab_sword_1", c.uid)

        def crit():
            f, p, c = stage()
            p.trame["stats"] = {"crit_chance": 1}
            return f, p, c, lambda: f.cast(p.uid, "ab_sword_1", c.uid)

        def struck():
            f, p, c = self.duel()
            return f, p, c, lambda: None

        def low():
            f, p, c = self.duel()
            p.hp = .35 * p.hp_max
            return f, p, c, lambda: None

        def broken():
            f, p, c = self.duel()
            p.shield, p.shield_until = 1.0, 99
            return f, p, c, lambda: None

        def mend():
            f, p, _ = stage("staff", at=20)
            mate = friend(f)
            mate.hp = 1
            return f, p, mate, lambda: f.cast(p.uid, "ab_staff_2", mate.uid)

        def loss():
            f, p, _ = stage("necromancer", at=20)
            p.gauge = 5
            f.cast(p.uid, "ab_bell_3")
            run(f, 1)
            echo = next(u for u in f.units.values() if u.owner == p.uid)
            echo.stats["speed"] = 0
            return f, p, echo, lambda: f._die(echo, None)
        return {**locals(), "use": strike}

    def setUp(self):
        add, self.add = Combat.add_player, Combat.add_player

        def sewn(fight, *a, **k):
            u = add(fight, *a, **k)
            u.trame = {"stats": {}, "dealt": [], "taken": [], "mended": [], "on": {}}
            return u
        Combat.add_player = sewn

    def tearDown(self):
        Combat.add_player = self.add

    def test_each_moment_wakes_its_points(self):
        scenes = self.scenes()
        for moment in MOMENTS:
            with self.subTest(moment=moment):
                f, p, other, act = scenes[moment]()
                p.trame["on"] = {moment: [knot(SPOT, id="essai_" + moment)]}
                f.step()
                at = (other.x, other.y) if other else (p.x, p.y)
                act()
                events = run(f, 1.2)
                self.assertEqual([(e["uid"], e["node"]) for e in kinds(events, "stitch")][:1], [(p.uid, "essai_" + moment)])
                z = next(z for z in f.zones if z["e"] is SPOT)
                self.assertEqual((z["source"], z["x"], z["y"]), (p.uid, *at))

    def test_a_moment_wakes_nobody_else(self):
        """Le coup manqué ne blesse pas, la garde simple n'est pas parfaite, le soin d'un autre n'est pas le sien."""
        def woken(build, moment):
            f, p, c, act = build()
            still(f)
            p.trame["on"] = {moment: [knot(GAUGE)]}
            act()
            return kinds(run(f, 1.2), "stitch")
        scenes = self.scenes()
        for scene, moment in (("dodge", "evade"), ("evade", "struck"), ("perfect", "struck"), ("perfect", "evade"), ("strike", "chain"), ("strike", "spend"), ("strike", "kill"), ("strike", "crit"),
                              ("strike", "stagger"), ("strike", "interrupt"), ("struck", "low"), ("struck", "broken"), ("struck", "perfect"), ("mend", "strike"), ("loss", "kill"), ("spend", "strike")):
            with self.subTest(scene=scene, moment=moment):
                self.assertEqual(woken(scenes[scene], moment), [])

    def test_a_point_can_wait_for_one_technique(self):
        for ability, heard in (("ab_sword_1", 1), ("ab_sword_5", 0)):
            f, p, c = stage()
            sew(p, on={"use": knot(GAUGE, ability=ability)})
            f.cast(p.uid, "ab_sword_1", c.uid)
            self.assertEqual(len(kinds(run(f, .5), "stitch")), heard)

    def test_an_echo_works_for_its_master(self):
        """La victoire d'un écho compte pour qui l'a rappelé ; ses coups, non."""
        f, p, c = stage("necromancer", at=6)
        echo = f.add_creature(REF.creature("keel_crab"), 5, 0, team=p.team)
        echo.owner, echo.kind = p.uid, "summon"
        sew(p, on={"kill": knot(SPOT, id="kill"), "strike": knot(GAUGE, id="strike"), "struck": knot(GAUGE, id="struck")})
        c.hp = .01
        f._damage(echo, c, 50)
        self.assertEqual([e["node"] for e in kinds(f.step(), "stitch")], ["kill"])

    def test_low_comes_from_wounds_too_but_struck_does_not(self):
        f, p, c = stage()
        sew(p, on={"low": knot(GAUGE, id="low"), "struck": knot(GAUGE, id="struck")})
        p.hp = LOOM.rules["low"] * p.hp_max
        f._damage(c, p, 5, dot=True)
        self.assertEqual([e["node"] for e in kinds(f.step(), "stitch")], ["low"])
        p.hp = LOOM.rules["low"] * p.hp_max + 1000
        p.hp_max = p.hp
        f.tick += 100
        f._damage(c, p, 5)
        self.assertEqual([e["node"] for e in kinds(f.step(), "stitch")], ["struck"])

    def test_the_lightest_blow_counts_and_low_includes_its_limit(self):
        f, p, c = stage()
        sew(p, on={m: knot(GAUGE, id=m) for m in ("struck", "low", "strike")})
        p.hp = LOOM.rules["low"] * p.hp_max
        f._felt(c, p, .01, 0.0, False, False)
        f._after(p, {"id": "ab_sword_1", "chained": False, "ability": {"gauge_cost": 0}}, c, .01)
        self.assertEqual([e["node"] for e in kinds(f.step(), "stitch")], ["struck", "low", "strike"])

    def test_a_shielded_blow_does_not_wound(self):
        f, p, c = stage()
        sew(p, on={"struck": knot(GAUGE, id="struck"), "low": knot(GAUGE, id="low"), "broken": knot(GAUGE, id="broken")})
        p.hp, p.shield, p.shield_until = 1, 1000, 99
        f._damage(c, p, 5)
        self.assertEqual(kinds(f.step(), "stitch"), [])


class DelayTest(unittest.TestCase):
    def test_a_point_waits_between_two_awakenings(self):
        f, p, c = stage()
        sew(p, on={"strike": knot(GAUGE, every_s=5)})
        woken = []
        for _ in range(20 * 11):
            f.cast(p.uid, "ab_sword_1", c.uid)
            woken += [round(e["t"] if "t" in e else f.now, 2) for e in kinds(f.step(), "stitch")]
        self.assertEqual(len(woken), 3)

    def test_it_comes_back_exactly_on_time(self):
        f, p, _ = stage()
        sew(p, on={"dodge": knot(GAUGE, every_s=2)})
        f._fire(p, "dodge")
        for tick, heard in ((39, 1), (40, 2)):
            f.tick = tick
            f._fire(p, "dodge")
            self.assertEqual(len(kinds(f.events, "stitch")), heard)

    def test_a_point_can_count(self):
        f, p, c = stage()
        sew(p, on={"strike": knot(GAUGE, each=3)})
        heard = []
        for _ in range(7):
            f.tick += 40
            f._fire(p, "strike", c)
            heard.append(len(kinds(f.events, "stitch")))
        self.assertEqual(heard, [0, 0, 1, 1, 1, 2, 2])

    def test_a_blow_during_the_wait_does_not_count(self):
        f, p, c = stage()
        sew(p, on={"strike": knot(GAUGE, each=2, every_s=10)})
        for _ in range(6):
            f._fire(p, "strike", c)
        f.tick = 200
        f._fire(p, "strike", c)
        self.assertEqual(len(kinds(f.events, "stitch")), 1)
        f._fire(p, "strike", c)
        self.assertEqual(len(kinds(f.events, "stitch")), 2)

    def test_the_wait_is_a_cooldown_like_any_other(self):
        """Gardé avec les recharges : reprendre son point, changer de classe ou revenir ne l'efface pas. Aucun point ne l'abrège."""
        f, p, _ = stage()
        sew(p, on={"dodge": [knot(GAUGE, id="long", every_s=30), knot({"type": "cooldown", "ability": None, "seconds": 2}, id="court")]})
        f._fire(p, "dodge")
        self.assertEqual((p.cooldowns["long"], p.cooldowns["court"]), (30, 1))
        sew(p, on={"dodge": knot(GAUGE, id="long", every_s=30)})
        f.tick = 20 * 29
        f._fire(p, "dodge")
        self.assertEqual(len(kinds(f.events, "stitch")), 2)

    def test_no_point_wakes_another(self):
        """Le coup d'un point peut blesser, achever ou être critique : il ne réveille personne, ni chez soi ni en face."""
        f = still(Combat(REF, 1))
        a, b = f.add_player(REF.character("blade", level=10), 0, 0), friend(f, at=(1, 0))
        f.versus = lambda x, y: True
        burst = {"type": "damage", "to": "other", "pct": 9999}
        every = {m: knot(burst, id=m) for m in ("crit", "kill", "strike", "struck", "low")}
        sew(a, {"crit_chance": 1}, {**every, "use": knot(burst, id="use")})
        sew(b, on=every)
        f._fire(a, "use", b)
        self.assertEqual([e["node"] for e in kinds(f.events, "stitch")], ["use"])
        self.assertFalse(b.alive)
        f._fire(a, "strike", b)
        self.assertEqual(len(kinds(f.events, "stitch")), 2, "le suivant se réveille de nouveau")

    def test_the_fallen_wake_nothing_and_stop_midway(self):
        f, p, c = stage()
        fall = knot({"type": "damage", "to": "other", "pct": 10}, GAUGE)
        sew(p, on={"strike": fall})
        hit = f._damage
        f._damage = lambda *a, **k: (hit(*a, **k), f._die(p, c))        # un coup rendu, comme un futur boss pourrait le faire
        f._fire(p, "strike", c)
        self.assertEqual((p.alive, p.gauge), (False, 0))
        f.tick += 100
        f._fire(p, "strike", c)
        self.assertEqual(len(kinds(f.events, "stitch")), 1)


class DeedTest(unittest.TestCase):
    """Ce qu'un point fait : à qui, combien, et jamais plus."""

    def do(self, f, p, other, *do):
        f._deed(p, other, *do, "essai")

    def test_gauge_and_endurance_stop_at_the_top(self):
        f, p, c = stage()
        self.do(f, p, c, {"type": "gauge", "value": 2})
        self.assertEqual(p.gauge, 2)
        self.do(f, p, c, {"type": "gauge", "value": 9})
        self.assertEqual(p.gauge, p.stats["gauge_max"])
        p.endurance = 50.0
        self.do(f, p, c, {"type": "endurance", "value": 20})
        self.assertEqual(p.endurance, 70)
        p.stats["endurance_max"] = 80
        self.do(f, p, c, {"type": "endurance", "value": 20})
        self.assertEqual(p.endurance, 80)

    def test_cooldowns_shrink_but_never_below_now(self):
        f, p, c = stage()
        f.tick = 100
        p.cooldowns = {"ab_sword_1": 5.5, "ab_sword_2": 9, "ab_sword_3": 4, "dodge": 9, "autre": 9}
        self.do(f, p, c, {"type": "cooldown", "ability": None, "seconds": 1})
        self.assertEqual(p.cooldowns, {"ab_sword_1": 5, "ab_sword_2": 8, "ab_sword_3": 4, "dodge": 9, "autre": 9})
        self.do(f, p, c, {"type": "cooldown", "ability": "ab_sword_2", "seconds": 99})
        self.assertEqual(p.cooldowns, {"ab_sword_1": 5, "ab_sword_2": 5, "ab_sword_3": 4, "dodge": 9, "autre": 9})

    def test_who_receives(self):
        f, p, c = stage(at=3)
        near, far, hurt = friend(f, at=(0, 5)), friend(f, at=(0, 11)), friend(f, at=(0, -4))
        echo = f.add_creature(REF.creature("keel_crab"), 0, 1, team=p.team)
        beside, away = f.add_creature(REF.creature("keel_crab"), 5, 0), f.add_creature(REF.creature("keel_crab"), 9, 0)
        hurt.hp = 1
        def to(spot, other=c, **k):
            return [u.uid for u in f._whom(p, other, {"to": spot, **k})]
        self.assertEqual(to("self"), [p.uid])
        self.assertEqual(to("other"), [c.uid])
        self.assertEqual(to("other", None), [])
        self.assertEqual(to("allies", radius_m=8), [p.uid, near.uid, hurt.uid])
        self.assertEqual(to("weakest", radius_m=8), [hurt.uid])
        self.assertEqual(to("weakest", radius_m=3), [p.uid])
        self.assertEqual(to("foes", radius_m=3 - c.radius), [c.uid])
        self.assertEqual(to("foes", radius_m=3 - c.radius - .01), [])
        self.assertEqual(to("around", radius_m=2), [c.uid, beside.uid])
        self.assertEqual(to("around", None, radius_m=2), [])
        self.assertNotIn(echo.uid, to("allies", radius_m=20))
        self.assertNotIn(away.uid, to("around", radius_m=2))
        self.assertNotIn(far.uid, to("allies", radius_m=8))
        f._die(c, None)
        self.assertEqual(to("other"), [])
        self.assertEqual(to("around", radius_m=2), [beside.uid], "on frappe encore autour de qui vient de tomber")
        f.reaches = lambda x, y, a, b: False
        self.assertEqual(to("foes", radius_m=20) + to("around", radius_m=20), [], "un mur arrête aussi la Trame")
        self.assertEqual(to("allies", radius_m=8), [p.uid, near.uid, hurt.uid])

    def test_damage_heal_and_poise(self):
        f, p, c = stage()
        still(f)
        self.do(f, p, c, {"type": "damage", "to": "other", "pct": 50})
        blow = kinds(f.events, "damage")[0]
        self.assertEqual((blow["uid"], blow["source"], blow["via"], blow["crit"]), (c.uid, p.uid, "essai", False))
        self.assertAlmostEqual(blow["amount"], p.power * .5 * 100 / (100 + c.stats["armor"]), places=2)
        c.stats["affinity_taken"] = {"echo": 2}
        self.do(f, p, c, {"type": "damage", "to": "other", "pct": 50, "affinity": "echo"})
        self.assertAlmostEqual(kinds(f.events, "damage")[1]["amount"], 2 * blow["amount"], places=1)
        p.hp = 1
        self.do(f, p, c, {"type": "heal", "to": "self", "pct": 30})
        self.assertAlmostEqual(p.hp, 1 + p.power * .3)
        poise = c.poise
        self.do(f, p, c, {"type": "poise", "to": "other", "value": 7})
        self.assertEqual(c.poise, poise + 7)

    def test_a_weaker_shield_never_replaces_a_stronger_one(self):
        f, p, c = stage()
        def shield(pct, seconds):
            self.do(f, p, c, {"type": "shield", "to": "self", "pct": pct, "duration_s": seconds})
            return round(p.shield / p.power * 100, 6), p.shield_until - f.now
        self.assertEqual(shield(50, 4), (50, 4))
        self.assertEqual(shield(20, 9), (50, 4))
        self.assertEqual(shield(60, 1), (60, 1))
        self.assertEqual(shield(60, 2), (60, 2), "le même bouclier se renouvelle")
        f.tick += 40
        self.assertEqual(shield(20, 9), (20, 9), "une fois fini, le plus fort ne gêne plus")

    def test_states_and_ground(self):
        f, p, c = stage()
        self.do(f, p, c, {"type": "status", "to": "other", "status": "slow", "value": .2, "duration_s": 3})
        self.assertEqual((c.value("slow"), c.statuses["slow"].until, c.statuses["slow"].source), (.2, 3, p.uid))
        ground = {"type": "zone", "to": "other", "radius_m": 2, "duration_s": 2, "tick_s": .5, "damage_pct": 10, "heal_pct": 0, "status": "slow", "status_value": .3, "status_duration_s": 1}
        c.hp = c.hp_max = 1e6
        self.do(f, p, c, ground)
        events = run(f, 3)
        self.assertEqual(len(kinds(events, "damage")), 4)
        self.assertEqual(f.zones, [])
        self.assertEqual(p.hp, p.hp_max)
        self.do(f, p, c, {**ground, "to": "self"})
        self.assertEqual((f.zones[0]["x"], f.zones[0]["y"]), (p.x, p.y))

    def test_a_ground_can_sow_others(self):
        """Un sol dont les coups en posent d'autres : même compte que dans native/combat/trace_test.cpp."""
        f, p, c = stage("staff", at=3)
        c.hp = c.hp_max = 1e9
        ground = {"type": "zone", "to": "other", "radius_m": 2, "duration_s": 3, "tick_s": .5, "damage_pct": 1, "heal_pct": 0}
        sew(p, {"crit_chance": 1}, {"crit": knot(ground, every_s=.05)})
        f.zones.append({"x": 3, "y": 0, "r": 2, "until": 10, "next": .5, "source": p.uid, "follow": False, "e": ground, "affinity": None})
        self.assertEqual(len(kinds(run(f, 5), "stitch")), 10)
        self.assertEqual(len(f.zones), 7)

    def test_between_players_a_gift_counts_for_half(self):
        """Dans un duel, soins, boucliers et états donnés par un point sont partagés ; contre les créatures, jamais."""
        half = LOOM.rules["versus_share"]
        for duel, share in ((-99.0, 1), (0.0, half)):
            f, p, c = stage()
            p.duel_since = p.duel_last = duel
            p.hp = 1
            self.do(f, p, c, {"type": "heal", "to": "self", "pct": 10})
            self.do(f, p, c, {"type": "shield", "to": "self", "pct": 10, "duration_s": 5})
            self.do(f, p, c, {"type": "status", "to": "self", "status": "empower", "value": .4, "duration_s": 5})
            self.assertAlmostEqual(p.hp, 1 + p.power * .1 * share)
            self.assertAlmostEqual(p.shield, p.power * .1 * share)
            self.assertAlmostEqual(p.value("empower"), .4 * share)
            f.tick = int(REF.combat["versus"]["recovery"]["forget_s"] * 20) + 1
            self.assertEqual(f._fair(p), 1)
        f, p, c = stage()
        p.duel_since, p.duel_last = -REF.combat["versus"]["recovery"]["after_s"] - 10.0, 0.0
        self.assertLess(f._recovery(p), 1)
        self.do(f, p, c, {"type": "shield", "to": "self", "pct": 10, "duration_s": 5})
        self.assertAlmostEqual(p.shield, p.power * .1 * half * f._recovery(p), msg="un duel qui dure use aussi les boucliers des points")


class ConditionTest(unittest.TestCase):
    def test_each_condition_both_ways(self):
        f, p, c = stage("necromancer", at=5)
        rules = LOOM.rules

        def holds(when, other=c, status=None):
            return f._holds(p, other, bonus(when=when, status=status))
        self.assertTrue(holds(None, None))
        self.assertFalse(holds("shielded"))
        p.shield, p.shield_until = 5, 1
        self.assertTrue(holds("shielded"))
        f.tick = 20
        self.assertFalse(holds("shielded"), "un bouclier fini ne couvre plus")
        p.gauge = p.stats["gauge_max"] - 1
        self.assertFalse(holds("full"))
        p.gauge += 1
        self.assertTrue(holds("full"))
        self.assertFalse(holds("echo"))
        echo = f.add_creature(REF.creature("keel_crab"), 0, 1, team=p.team)
        echo.owner = p.uid + 1
        self.assertFalse(holds("echo"), "l'écho d'un autre")
        echo.owner = p.uid
        self.assertTrue(holds("echo"))
        echo.alive = False
        self.assertFalse(holds("echo"))
        c.hp = rules["low"] * c.hp_max
        self.assertTrue(holds("other_low"))
        c.hp += .01
        self.assertFalse(holds("other_low"))
        for x, far in ((rules["far_m"], True), (rules["far_m"] - .01, False)):
            c.x = x
            self.assertEqual(holds("other_far"), far)
        self.assertFalse(holds("other_status", status="slow"))
        f._status(p, c, "slow", .2, 5)
        self.assertTrue(holds("other_status", status="slow"))
        self.assertFalse(holds("other_status", status="rot"))
        for when in ("other_low", "other_far", "other_status"):
            self.assertFalse(holds(when, None, "slow"), "personne en face")
        self.assertEqual(set(WHENS), {"shielded", "full", "echo", "other_low", "other_far", "other_status"})

    def test_a_condition_can_hold_a_point_back(self):
        for low in (True, False):
            f, p, c = stage()
            c.hp = c.hp_max * (.2 if low else .9)
            sew(p, on={"strike": knot(GAUGE, when="other_low")})
            f._fire(p, "strike", c)
            self.assertEqual(len(kinds(f.events, "stitch")), low)
            self.assertEqual("essai" in p.cooldowns, low)

    def blow(self, versus=False, mine=(), his=()):
        f = still(Combat(REF, 1))
        a, b = f.add_player(REF.character("blade", level=10), 0, 0), friend(f, at=(1, 0))
        foe = b
        if versus:
            f.versus = lambda x, y: True
        else:
            foe = f.add_creature(REF.creature("keel_crab"), 1, 0)
        sew(a, dealt=list(mine))
        sew(foe, taken=list(his))
        return f._damage(a, foe, 10)

    def test_gains_add_up_then_stop_at_the_cap(self):
        caps, half = LOOM.rules["caps"], LOOM.rules["versus_share"]
        for versus, share in ((False, 1), (True, half)):
            bare = self.blow(versus)
            self.assertAlmostEqual(self.blow(versus, [bonus(.05), bonus(.1)]), bare * (1 + .15 * share))
            self.assertAlmostEqual(self.blow(versus, [bonus(.05), bonus(.1, "other_low")]), bare * (1 + .05 * share))
            self.assertAlmostEqual(self.blow(versus, [bonus(.2)] * 3), bare * (1 + caps["dealt"] * share))
            self.assertAlmostEqual(self.blow(versus, [], [bonus(.1)]), bare * (1 - .1 * share))
            self.assertAlmostEqual(self.blow(versus, [], [bonus(.2)] * 3), bare * (1 - caps["taken"] * share))

    def test_healing_gains(self):
        for hurt, gain in ((.2, .1), (.5, 0)):
            f, p, _ = stage("staff", at=20)
            mate = friend(f)
            mate.hp = mate.hp_max * hurt
            sew(p, mended=[bonus(.1, "other_low")])
            f._heal(p, mate, 10)
            self.assertAlmostEqual(mate.hp, mate.hp_max * hurt + 10 * (1 + gain))
        sew(p, mended=[bonus(.2)] * 3)
        mate.hp = 1
        f._heal(p, mate, 10)
        self.assertAlmostEqual(mate.hp, 1 + 10 * (1 + LOOM.rules["caps"]["mended"]))


class FightStatTest(unittest.TestCase):
    """Les gains lus pendant le combat : avec, sans, et seulement là où ils sont écrits."""

    def test_endurance(self):
        f, p, _ = stage()
        sew(p, {"endurance_regen": .5})
        p.endurance = 50.0
        f.step()
        rule = REF.combat["endurance"]
        self.assertAlmostEqual(p.endurance, 50 + rule["regen_per_s"] * 1.5 / 20)
        p.stats["endurance_max"] = 112.0
        run(f, 5)
        self.assertEqual(p.endurance, 112)
        sheet = tree_with({"type": "stat", "stat": "endurance_max", "value": 5}, rank=3)
        self.assertEqual(f.add_player(sheet, 5, 5).endurance, 115)

    def test_dodge(self):
        cost, safe = REF.combat["dodge"]["cost"], REF.combat["dodge"]["invulnerable_s"]
        for stats, want, until in (({}, cost, safe), ({"dodge_cost": -4.5, "dodge_window": .1}, cost - 4.5, safe + .1)):
            f, p, _ = stage()
            sew(p, stats)
            p.endurance = want - .01
            self.assertEqual(f.dodge(p.uid, 0, 1), (False, "endurance"))
            p.endurance = float(want)
            self.assertTrue(f.dodge(p.uid, 0, 1)[0])
            self.assertAlmostEqual(p.endurance, 0)
            self.assertAlmostEqual(p.statuses["invulnerable"].until, until)

    def test_critical_blows(self):
        rule = REF.combat["crit"]
        for draw, chance, hit in ((.06, 0, False), (.06, .02, True), (.08, .02, False)):
            f, p, c = stage()
            f.rng.next = lambda: draw
            sew(p, {"crit_chance": chance, "crit_power": .25})
            f._damage(p, c, 10)
            self.assertEqual(kinds(f.events, "damage")[0]["crit"], hit, (draw, chance))
        def dealt(stats):
            f, p, c = stage()
            f.rng.next = lambda: 0.0
            sew(p, stats)
            return f._damage(p, c, 10)
        self.assertAlmostEqual(dealt({"crit_power": .25}) / dealt({}), (rule["mult"] + .25) / rule["mult"])

    def test_perfect_guard(self):
        window = REF.combat["guard"]["perfect_window_s"]
        for stats, late, perfect in (({}, 0, True), ({}, .05, False), ({"perfect_window": .05}, .05, True), ({"perfect_window": .05}, .1, False)):
            f, p, c = stage()
            sew(p, stats)
            f._status(p, p, "guard", .7, 5)
            f.tick = round((window + late) * 20)
            f._strike(c, p, striker("hit"), 1)
            self.assertEqual(kinds(f.events, "guard")[0]["perfect"], perfect)

    def test_threat_control_and_accords(self):
        f, p, c = stage()
        still(f)
        lost = f._damage(p, c, 10)
        before = c.threat[p.uid]
        sew(p, {"threat": .5})
        f._damage(p, c, 10)
        self.assertAlmostEqual(c.threat[p.uid] - before, before * 1.5)
        self.assertGreater(lost, 0)
        c.shield, c.shield_until = lost / 2, 9
        f._damage(p, c, 10)
        self.assertAlmostEqual(c.threat[p.uid], before * 4, msg="un coup retenu par un bouclier attire autant")
        for stats, kept in (({}, 1), ({"control_taken": .25}, .75)):
            g, hero, foe = stage()
            sew(hero, stats)
            g._status(foe, hero, "stun", 1, 2)
            self.assertAlmostEqual(hero.statuses["stun"].until, 2 * kept)
            g._status(foe, hero, "slow", .2, 2)
            self.assertAlmostEqual(hero.statuses["slow"].until, 2, msg="un ralentissement n'est pas une entrave")

    def test_accords(self):
        def chord(rule, more):
            f, p, c = stage("staff", at=2)
            still(f)
            mate, beside = friend(f), f.add_creature(REF.creature("keel_crab"), 3, 0)
            mate.hp = 1
            c.stats["poise_max"] = 1000
            f._status(mate, c, rule["status"], .2, 5)
            sew(p, {"accord": more})
            f._accord(p, c, {"affinity": rule["affinity"]})
            return (c.hp_max - c.hp) + (beside.hp_max - beside.hp) + (mate.hp - 1) + c.poise
        for rule in REF.combat["accords"]:
            self.assertGreater(chord(rule, 0), 0)
            self.assertAlmostEqual(chord(rule, .3), chord(rule, 0) * 1.3, msg=rule["id"])

    def test_healing_too_much_becomes_a_shield(self):
        rule = LOOM.rules["overflow"]
        for stats, over, want in (({}, 10, 0), ({"overflow": .4}, 10, 4), ({"overflow": .4}, .5, .2), ({"overflow": .4}, 1e6, None)):
            f, p, _ = stage("staff", at=20)
            mate = friend(f)
            mate.hp -= 5
            sew(p, stats)
            f._heal(p, mate, 5 + over)
            self.assertAlmostEqual(mate.shield, rule["cap"] * mate.hp_max if want is None else want)
            self.assertAlmostEqual(mate.hp, mate.hp_max)
            self.assertEqual(mate.shield_until, rule["duration_s"] if stats else 0)
        echo = f.add_creature(REF.creature("keel_crab"), 0, 1, team=p.team)
        f._heal(p, echo, 50)
        self.assertEqual(echo.shield, 0, "un écho n'en profite pas")
        self.assertEqual(set(FIGHT), {"endurance_regen", "dodge_cost", "dodge_window", "crit_chance", "crit_power", "perfect_window", "threat", "control_taken", "accord", "overflow"})

    def test_who_staggers_gets_the_moment(self):
        """Parade parfaite, coupure, repousse et contrôle ébranlent aussi : c'est leur auteur qui en profite."""
        def staggered(act):
            f, p, c = stage()
            boss = f.add_creature(REF.creature("forget_watcher"), 2, 1)
            boss.stats["neutral"], boss.poise = True, boss.stats["poise_max"] - 1
            sew(p, on={"stagger": knot(GAUGE)})
            act(f, p, boss)
            return len(kinds(f.events, "stitch"))
        self.assertEqual(staggered(lambda f, p, b: f._status(p, b, "stun", 1, 1)), 1)
        self.assertEqual(staggered(lambda f, p, b: f._on_hit(p, b, {"effects": [{"type": "knockback", "distance_m": 2}]})), 1)
        self.assertEqual(staggered(lambda f, p, b: (f._status(p, p, "guard", .7, 5), f._strike(b, p, striker("hit"), 1))), 1)
        self.assertEqual(staggered(lambda f, p, b: f._poise(b, 50)), 0, "personne n'a donné ce coup")

        def cut(f, p, b):
            ab = striker("spell", 9, interruptible=True)
            b.action = {"id": "spell", "ability": ab, "end": 9, "start": 0, "target": None, "point": None, "chained": False}
            f._on_hit(p, b, {"effects": [{"type": "interrupt"}]})
        self.assertEqual(staggered(cut), 1)

        def rampart(f, p, b):
            b.action = {"id": "spell", "ability": striker("spell", 9, ward=.1), "end": 9, "start": 0, "target": None, "point": None, "chained": False}
            b.shield, b.shield_until = 1, math.inf
            f._damage(p, b, 50)
            self.assertEqual(len(kinds(f.events, "ward_broken")), 1)
        self.assertEqual(staggered(rampart), 1)
        self.assertEqual(staggered(lambda f, p, b: (f._status(friend(f), b, "vulnerable", .1, 5), f._accord(p, b, {"affinity": "stone"}))), 1)


class WholeTest(unittest.TestCase):
    """Les vrais arbres, dans de vrais combats."""

    def test_an_empty_weave_changes_nothing(self):
        """Traverser tous les crochets du moteur sans aucun gain rend le même combat, au dernier chiffre."""
        case = next(c for c in traces.CASES if c["id"] == "quay_starters")
        bare = traces.record(REF, {**case, "seconds": 12})
        add = Combat.add_player
        try:
            Combat.add_player = lambda f, *a, **k: sew(add(f, *a, **k))
            self.assertEqual(traces.replay(REF, bare), bare["states"])
        finally:
            Combat.add_player = add

    def test_recorded_fights_wake_every_point(self):
        """Les combats que le C++ doit rejouer passent par chaque point qui attend un moment, chaque condition et chaque gain."""
        rows = [n for t in LOOM.trees.values() for n in t["nodes"]]
        effects = [e for n in rows for e in n["effects"]]
        told = [traces.shown(REF, t) for t in json.loads(traces.FILE.read_text(encoding="utf-8"))["traces"] if "sewn" in t]
        self.assertEqual(traces.owed(REF) - set().union(*told), set(), "« python -m tools.combat.traces --seek » propose d'autres graines")
        # Rien dans le moteur qui ne serve à un arbre : ni moment, ni action, ni condition, ni gain oublié.
        self.assertEqual({m for e in effects if e["type"] == "on" for m in e["moments"]}, set(MOMENTS))
        self.assertEqual({d["type"] for e in effects if e["type"] == "on" for d in e["do"]}, set(DEEDS))
        self.assertEqual({e["when"] for e in effects if e.get("when")}, set(WHENS))
        self.assertEqual({e["stat"] for e in effects if e["type"] == "stat"}, set(STATS))
        self.assertEqual({e["type"] for e in effects} - {"stat", "mod", "on"}, set(SIDES))

    def test_falling_costs_no_point(self):
        """Tomber, puis se relever : mêmes points, même fiche, mêmes attentes."""
        sheet = REF.character("blade", level=24, talents=traces.DEEP[0])
        f, _, c = stage()
        p = f.add_player(sheet, 1, 1)
        woven, kept = copy.deepcopy(p.trame), dict(p.cooldowns, blade_ward_9=60)
        p.cooldowns = dict(kept)
        f._die(p, c)
        self.assertEqual((p.trame, p.cooldowns, p.falls), (woven, kept, 1))
        f._raise(p, p, .5)
        self.assertTrue(p.alive)
        self.assertEqual((p.trame, p.cooldowns, p.hp_max), (woven, kept, sheet["hp"]))

    def test_a_leap_wakes_its_point_where_it_lands(self):
        """« Le Pas du Titan » enracine autour de l'endroit où l'on se pose, à cet instant, et jamais si le bond est coupé en l'air."""
        for cut in (False, True):
            f, p, c = stage("axe", level=24, at=7, talents=traces.DEEP[2])
            near = f.add_creature(REF.creature("ash_maw"), 7, 3)        # à portée de l'arrivée, et loin du départ
            behind = f.add_creature(REF.creature("ash_maw"), -2, 0)     # à portée du départ seulement
            for beast in (near, behind):
                beast.stats["abilities"], beast.stats["speed"] = {}, 0
            self.assertEqual(f.cast(p.uid, "ab_axe_4", c.uid), (True, "ok"))
            while not p.landing:
                f.step()
            self.assertEqual((kinds(f.events, "stitch"), c.has("root"), p.shield), ([], False, 0), "rien avant d'être retombé")
            if cut:
                f._status(c, p, "stun", 1, 1)
            out = run(f, .5)
            woken = [e["node"] for e in kinds(out, "stitch")]
            self.assertEqual("axe_slide_10" in woken, not cut)
            self.assertEqual([b.has("root") for b in (c, near, behind)], [not cut, not cut, False])
            self.assertEqual(p.shield > 0, not cut)
            self.assertEqual("axe_slide_10" in p.cooldowns, not cut, "un bond coupé ne met pas le point en attente")

    def test_an_offering_without_an_echo_heals_nobody(self):
        """« Veillée » soigne quand on offre ses échos : sans écho, la technique est refusée, et le point se tait."""
        f, p, c = stage("necromancer", level=24, at=9, talents=traces.DEEP[2])
        p.hp = 1.0
        self.assertEqual(f.cast(p.uid, "ab_bell_7"), (False, "aucun écho"))
        run(f, 1)
        self.assertEqual((p.hp, kinds(f.events, "stitch")), (1.0, []))
        f._summon(p, next(e for a in p.stats["abilities"].values() for e in a["effects"] if e["type"] == "summon"))
        self.assertEqual(f.cast(p.uid, "ab_bell_7"), (True, "ok"))
        out = run(f, 1)
        self.assertIn("necromancer_seam_3", [e["node"] for e in kinds(out, "stitch")])
        self.assertGreater(p.hp, 1)

    def test_disorderly_clients_with_random_trees(self):
        """Chaque arbre tiré au hasard tient dans un combat en désordre : ni erreur, ni nombre impossible."""
        rows = traces.drawn(REF, 8, 12)
        self.assertGreater(sum("talents" in b for t in rows for b in t["builds"]), 10)
        for t in rows:
            for state in t["states"]:
                self.assertTrue(all(math.isfinite(v) for row in state[:-1] for v in row))


class DataTest(unittest.TestCase):
    """Un arbre mal écrit ne passe pas le contrôle."""

    def faults(self, change):
        ref = own()
        change(ref, {n["id"]: n for t in ref.trame.trees.values() for n in t["nodes"]})
        out = Report()
        trame.check(ref, out, check_ability)
        return out

    def test_texts_say_what_the_points_do(self):
        self.assertEqual(self.faults(lambda r, n: None), [])
        self.assertEqual(trame.dump(REF.raw["talents"]), trame.FILE.read_text(encoding="utf-8"), "le fichier garde la forme de --write")
        one = trame.describe
        nodes = {n["id"]: one(n, LOOM.rules, REF.abilities) for t in LOOM.trees.values() for n in t["nodes"]}
        self.assertEqual(nodes["blade_ward_1"], "Vitalité +2 / 4 / 6\u00a0%.")
        self.assertIn("À chaque parade parfaite : +15 d’endurance. Au plus une fois toutes les 2\u00a0s.", nodes["blade_ward_3"])
        for text in nodes.values():
            self.assertNotRegex(text, r"'|\u202f|\d\.\d|%\(|None|  ", "typographie")

    def test_check_catches_faults(self):
        on = lambda node: next(e for e in node["effects"] if e["type"] == "on")
        do = lambda node, i=0: on(node)["do"][i]
        cases = {
            "rangs": lambda r, n: r.trame.rules["ranks"].update(stitch=0),
            "un point par niveau": lambda r, n: r.trame.rules.update(points_per_level=2),
            "un seul maître-point": lambda r, n: r.trame.rules.update(masters_max=2),
            "étages": lambda r, n: r.trame.rules["strata"][1].update(level=2),
            "étage 6 hors d'atteinte": lambda r, n: r.trame.rules["strata"][5].update(spent=20),
            "couture hors d'atteinte": lambda r, n: r.trame.rules["seam"].update(spent=6),
            "bornes": lambda r, n: r.trame.rules.update(low=.6),
            "plafonds": lambda r, n: r.trame.rules["caps"].update(dealt=.5),
            "soins en trop": lambda r, n: r.trame.rules["overflow"].update(cap=.5),
            "un arbre par classe": lambda r, n: r.trame.trees.pop("bow"),
            "action inconnue": lambda r, n: do(n["blade_ward_3"]).update(type="teleport"),
            "affinité": lambda r, n: do(n["staff_echo_3"]).update(affinity="feu"),
            "état de la zone": lambda r, n: do(n["axe_slide_9"]).update(status="stun"),
            "champs de shield": lambda r, n: do(n["blade_ward_5"]).pop("duration_s"),
            "champs de heal": lambda r, n: do(n["staff_sap_10"]).pop("radius_m"),
            "destinataire": lambda r, n: do(n["staff_sap_10"]).update(radius_m=40),
            "personne en face": lambda r, n: on(n["blade_ward_10"]).update(moments=["dodge"]),
            "recharge": lambda r, n: do(n["blade_feint_10"]).update(seconds=9),
            "zone hors bornes": lambda r, n: do(n["axe_slide_9"]).update(damage_pct=90),
            "état hors bornes": lambda r, n: do(n["blade_feint_5"]).update(value=3),
            "gauge hors bornes": lambda r, n: do(n["blade_feint_3"]).update(value=5),
            "damage hors bornes": lambda r, n: do(n["blade_edge_10"]).update(pct=900),
            "aucun effet": lambda r, n: n["blade_ward_1"].update(effects=[]),
            "qu'un délai": lambda r, n: n["blade_ward_5"]["effects"].append(copy.deepcopy(on(n["blade_ward_5"]))),
            "gain hors bornes": lambda r, n: n["blade_ward_1"]["effects"][0].update(value=.05),
            "une perte": lambda r, n: n["blade_ward_1"]["effects"][0].update(value=-.01),
            "champs": lambda r, n: n["blade_edge_6"]["effects"][0].pop("status"),
            "condition": lambda r, n: n["blade_edge_9"]["effects"][0].update(when="low"),
            "technique pas encore apprise": lambda r, n: n["blade_edge_2"]["effects"][0].update(ability="ab_sword_8"),
            "moment": lambda r, n: on(n["blade_ward_5"]).update(moments=["naissance"]),
            "délai trop court": lambda r, n: on(n["blade_ward_5"]).update(every_s=.2),
            "technique attendue": lambda r, n: on(n["blade_edge_10"]).pop("ability"),
            "compte": lambda r, n: on(n["blade_edge_7"]).update(each=1),
            "effet inconnu": lambda r, n: n["blade_ward_1"]["effects"].append({"type": "chance", "value": .1}),
            "blade : arbre": lambda r, n: r.trame.trees["blade"].update(version=0),
            "blade : branches": lambda r, n: r.trame.trees["blade"]["branches"][0].update(role="roi"),
            "ordre des points": lambda r, n: r.trame.trees["blade"]["nodes"].insert(0, r.trame.trees["blade"]["nodes"].pop(1)),
            "blade : coutures": lambda r, n: n["blade_seam_1"].update(between=["edge", "ward"]),
            "texte à réécrire": lambda r, n: n["blade_ward_1"].update(text="Vitalité +90 %."),
            "marque visible": lambda r, n: n["blade_ward_10"].pop("mark"),
            "six arbres conseillés": lambda r, n: r.trame.trees["blade"]["patterns"].pop(),
            "chemin": lambda r, n: r.trame.trees["blade"]["patterns"][0]["path"].pop(),
            "au niveau": lambda r, n: r.trame.trees["blade"]["patterns"][0]["path"].reverse(),
            "est déjà un nom dans": lambda r, n: n["blade_ward_1"].update(name="Point d’arrêt"),
            # Le fil de l'histoire a trouvé ces deux-là à la lecture : seul l'article les séparait d'une technique et d'une jauge.
            "« Le Contretemps » est déjà un nom dans abilities.json": lambda r, n: r.trame.trees["blade"]["branches"][2].update(name="Le Contretemps"),
            "« La Faille » est déjà un nom dans classes.json": lambda r, n: r.trame.trees["axe"]["branches"][1].update(name="La Faille"),
            "est déjà le nom de": lambda r, n: n["blade_ward_1"].update(name=n["axe_husk_1"]["name"]),
            "aucun mot pour": lambda r, n: n["blade_edge_2"]["effects"][0].update(path="power_pct.absent"),
            "avec la Trame": lambda r, n: n["blade_edge_2"]["effects"][0].update(path="effects.rot.value"),
            # Les mêmes règles, quand seul le produit de deux nombres les dépasse, ou quand une moitié seulement de la phrase est fausse.
            "blade_edge_6 : condition": lambda r, n: n["blade_edge_6"]["effects"][0].update(value=.15),
            "axe_slide_9 : zone hors bornes": lambda r, n: do(n["axe_slide_9"]).update(tick_s=.25),
            "axe_slide_10 : état hors bornes": lambda r, n: do(n["axe_slide_10"]).update(duration_s=1.5),
            "staff_sap_9 : condition": lambda r, n: on(n["staff_sap_9"]).update(when="other_status"),
            "aucun mot pour zone.bleed.duration_s": lambda r, n: n["blade_edge_2"]["effects"][0].update(path="zone.bleed.duration_s"),
            "blade_edge_2 : technique pas encore apprise": lambda r, n: n["blade_edge_2"]["effects"][0].update(ability="ab_sword_4"),
            "axe_slide_4 : technique pas encore apprise": lambda r, n: n["axe_slide_4"]["effects"][0].update(ability="ab_axe_7"),
        }
        for said, change in cases.items():
            with self.subTest(said):
                found = self.faults(change)
                self.assertTrue(any(said in line for line in found), found[:3])


if __name__ == "__main__":
    unittest.main()
