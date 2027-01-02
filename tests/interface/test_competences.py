import json
import random
import re
import unittest
from pathlib import Path

from tests.interface import parite
from tools.combat.reference import RuleError
from tools.interface import catalogue, fiche, trame
from tools.interface.ecrans import competences as ecran
from tools.interface.essais import competences as essai

ROOT = Path(__file__).resolve().parents[2]
RULES = essai.rules()
TREES = RULES.trees
ZONE = (ROOT / "native" / "zone" / "realm.cpp").read_text("utf-8")
SHEET = {w["name"]: w for w, _ in fiche.walk(fiche.load("competences")["root"]) if "name" in w}

FORM, OTHER, SEALED, SAME, DOWN, BUSY = ("Demande mal formée", "Cet arbre est celui d’une autre école", "La Trame ne se recoud pas ici", "Ton arbre est déjà ainsi",
                                         "Tu es à terre", "Impossible en combat")


class Zone:
    """Ce que le serveur de zone sait d'une personne, et ce qu'il répond : Realm::weave, avec les règles de tools/combat/talents.py."""

    def __init__(self, state):
        self.state = json.loads(json.dumps(state))
        self.terre = self.combat = self.sceller = False

    def weave(self, *args):
        if len(args) != 2 or any(len(a.encode("utf-8")) > essai.read("realm")["requests"]["arg_bytes_max"] for a in args):
            return FORM
        class_id, code = args
        mine, tidy = self.state["arbres"], code.rstrip("0")
        for why, stops in ((OTHER, class_id != self.state["classe"]), (SEALED, self.sceller), (SAME, tidy == mine.get(class_id, "")), (DOWN, self.terre), (BUSY, self.combat)):
            if stops:
                return why
        try:
            RULES.check(class_id, self.state["niveau"], RULES.decode(class_id, code))
        except RuleError as e:
            return str(e)
        mine.pop(class_id, None)
        if tidy:
            mine[class_id] = tidy
        return ""

    def play(self, verb, *args):
        """Un fait que le serveur constate ne répond rien ; une demande a toujours sa réponse."""
        if verb == "weave":
            return self.weave(*args)
        if verb in ("niveau", "ecole"):
            self.state[{"ecole": "classe"}.get(verb, verb)] = args[0]
        else:
            setattr(self, verb, args[0])
        return None


def grown(dice, class_id, level, aim):
    """Un arbre permis, posé point après point là où les règles le veulent bien."""
    ranks = [0] * trame.POINTS
    for _ in range(aim * 12):
        i = dice.randrange(trame.POINTS)
        ranks[i] += 1
        try:
            RULES.check(class_id, level, RULES.decode(class_id, "".join(map(str, ranks))))
        except RuleError:
            ranks[i] -= 1
        if sum(ranks) == aim:
            break
    return "".join(map(str, ranks))


def asked(dice, zone):
    """Une demande : souvent un bel arbre, parfois le même, abîmé d'un chiffre, ou n'importe quoi."""
    mine, level = zone.state["classe"], zone.state["niveau"]
    kind = dice.random()
    if kind < .06:
        return dice.choice(((), (mine,), (mine, "1", "1"), (mine, "0" * 81), ("é" * 41, "1"), (mine, "é" * 41), (mine, "1" * 80)))
    if kind < .16:
        return mine, dice.choice(("3 ", "x", "-1", "1e1", "٣", "３", "3" * 34, "0" * 34, "é" * 40, "4", "2" * 10, "0" * 9 + "2", "0" * 30 + "2"))
    if kind < .22:
        return dice.choice([c for c in TREES if c != mine] + ["", "lance"]), "1"
    if kind < .30:
        return mine, zone.state["arbres"].get(mine, "") + "0" * dice.choice((0, 0, 1, 40))
    code = grown(dice, mine, level, dice.randint(0, min(40, RULES.points(level))))
    if kind < .62:
        spot = dice.randrange(trame.POINTS)
        code = code[:spot] + dice.choice("0123") + code[spot + 1:]
    elif kind < .68:
        code = code[:trame.PAR_BRANCHE - 1] + "1" + code[trame.PAR_BRANCHE:2 * trame.PAR_BRANCHE - 1] + "1" + code[2 * trame.PAR_BRANCHE:]
    return mine, code.rstrip("0") if dice.random() < .5 else code


def life(seed, count, state):
    """Une vie au hasard : elle gagne des niveaux, change d'école, se bat, tombe, entre dans un donjon, et recoud son arbre au milieu de tout cela."""
    dice, zone, out = random.Random(seed), Zone(state), []
    for step in range(count):
        pick, held = dice.random(), [what for what in ("terre", "combat", "sceller") if getattr(zone, what)]
        if step == 0:
            operation = ("niveau", 1 + seed % 7)
        elif pick < .06:
            operation = ("niveau", zone.state["niveau"] + dice.choice((1, 1, 1, 2)))
        elif pick < .12:
            operation = ("ecole", dice.choice(list(TREES)))
        elif pick < .20:
            operation = (dice.choice(("terre", "combat", "sceller")), True)
        elif pick < .50 and held:
            operation = (dice.choice(held), False)
        else:
            operation = ("weave", *asked(dice, zone))
        out.append(operation)
        zone.play(*operation)
    return out


class Arbres(unittest.TestCase):
    def test_the_five_trees_have_the_shape_of_the_screen(self):
        """La place d'un point ne dépend que de son rang : les cinq arbres ont donc les mêmes sortes, aux mêmes étages, dans le même ordre."""
        self.assertEqual(len(TREES), ecran.ECOLES)
        self.assertEqual(len(RULES.rules["strata"]), len(trame.ETAGES))
        for class_id, tree in TREES.items():
            self.assertEqual((len(tree["nodes"]), len(tree["branches"]), len(tree["patterns"])), (trame.POINTS, ecran.BRANCHES, ecran.CONSEILS), class_id)
            names = [b["id"] for b in tree["branches"]]
            for i, n in enumerate(tree["nodes"]):
                at = f"{class_id} {i} {n['id']}"
                if i >= trame.PAR_BRANCHE * ecran.BRANCHES:
                    left, right, *_ = trame.LIENS[i - trame.PAR_BRANCHE * ecran.BRANCHES]
                    self.assertEqual((n["kind"], list(n["between"])), ("seam", [names[left], names[right]]), at)
                    continue
                branch, k = divmod(i, trame.PAR_BRANCHE)
                self.assertEqual((n["branch"], n["stratum"]), (names[branch], k // 2 + 1 if k < 8 else k - 3), at)
                self.assertEqual(n["kind"], "master" if k == 9 else "stitch" if k in (0, 1, 3, 5, 7) else "motif", at)

    def test_tabs_keep_the_order_and_the_names_of_the_schools(self):
        """Chaque onglet est taillé pour un nom : l'ordre des arbres, celui des noms en C++ et celui des largeurs n'en font qu'un."""
        named = re.findall(r'\{"(\w+)", "([^"]+)", "[^"]+"\}', re.search(r"kNames\[\] = \{(.*?)\};", (ROOT / "native/interface/loom.cpp").read_text("utf-8"), re.S).group(1))
        self.assertEqual([c for c, _ in named], list(TREES))
        places = [SHEET[f"Ecole_{i:02}"]["slot"] for i in range(ecran.ECOLES)]
        self.assertEqual([p["w"] for p in places], list(ecran.ONGLETS))
        self.assertEqual(min(range(5), key=lambda i: len(named[i][1])), ecran.ONGLETS.index(min(ecran.ONGLETS)), "le nom le plus court a l'onglet le plus étroit")
        for a, b in zip(places, places[1:]):
            self.assertLessEqual(a["x"] + a["w"], b["x"])

    def test_every_rank_says_what_it_gives(self):
        """Le premier rang se lit en entier, les suivants ne disent que ce qui change, et aucune valeur ne se perd."""
        for class_id, tree in catalogue.build()["talents"]["trees"].items():
            for shown, node in zip(tree["nodes"], TREES[class_id]["nodes"]):
                lines, found = shown["ranks"], catalogue.TRIPLE.findall(node["text"])
                at = f"{class_id} {node['id']} {lines}"
                self.assertEqual(len(lines), RULES.rules["ranks"][node["kind"]], at)
                if node["kind"] != "stitch":
                    self.assertEqual((lines, found), ([node["text"]], []), at)
                    continue
                self.assertTrue(found, at + " : un point à trois rangs donne trois valeurs")
                self.assertNotRegex("".join(lines), r"\d / \d", at)
                first = node["text"]
                for sign, a, b, c, unit in found:
                    first = first.replace(f"{sign}{a} / {b} / {c}{unit}", sign + a + unit, 1)
                self.assertEqual(lines[0], first, at)
                for k, line in enumerate(lines[1:], 1):
                    self.assertEqual(line, ", ".join(f[0] + f[1 + k] + f[4] for f in found), at)


class Places(unittest.TestCase):
    def test_points_hang_where_the_cords_end(self):
        """Chaque cordon part d'un point d'où l'on vient, ou du nom de la branche, et finit dans le point qu'il ouvre ; il a la couleur de sa branche."""
        for i in range(trame.POINTS):
            slot = SHEET[f"Point_{i:02}"]["slot"]
            x, y = trame.place(i)
            self.assertEqual((slot["x"] + slot["w"] / 2, slot["y"] + slot["h"] / 2), (x, y), i)
            reach = SHEET[f"Point_{i:02}_Fond"]["slot"]["w"] / 2
            cords = trame.cordons(i)
            self.assertEqual(len(cords), 2 if i >= 30 or i % 10 == 8 else 1, i)
            for form, ox, oy, branch in cords:
                line = [(ox + a, oy + b) for a, b in trame.courbe(form)]
                self.assertLess(((line[-1][0] - x) ** 2 + (line[-1][1] - y) ** 2) ** .5, reach * .6, f"{form} n'atteint pas le point {i}")
                own = range(branch * 10, branch * 10 + 10)
                if i < 30:
                    self.assertEqual(branch, i // 10)
                if i < 30 and i % 10 < 2:
                    label = SHEET[f"Branche_{branch:02}"]["slot"]
                    self.assertTrue(label["x"] < line[0][0] < label["x"] + label["w"] and label["y"] < line[0][1] < label["y"] + label["h"], f"{form} ne part pas du nom de la branche")
                    continue
                start = [k for k in own if trame.place(k) == tuple(round(v, 6) for v in line[0])]
                self.assertEqual(len(start), 1, f"{form} ne part d'aucun point")
                if i < 30:                                       # une couture, elle, peut pendre à un point plus bas qu'elle
                    self.assertLess(trame.place(start[0])[1], y)
                    self.assertEqual(TREES["blade"]["nodes"][start[0]]["stratum"] + 1, TREES["blade"]["nodes"][i]["stratum"], i)

    def test_a_cord_never_leaves_its_picture(self):
        """Le cadre d'un cordon le contient avec sa marge : ni la soie ni ses fibres ne sont coupées."""
        for form in trame.FORMES:
            x0, y0, w, h = trame.cadre(form)
            for x, y in trame.courbe(form, 200):
                self.assertTrue(x0 + trame.MARGE <= x <= x0 + w - trame.MARGE and y0 + trame.MARGE <= y <= y0 + h - trame.MARGE, form)

    def test_everything_one_can_touch_stays_apart(self):
        """Deux choses cliquables ne se recouvrent jamais : la souris et le doigt savent toujours ce qu'ils visent."""
        boxes = {n: w["slot"] for n, w in SHEET.items() if w.get("hit") and re.fullmatch(r"(Point|Branche|Ecole|Geste|Conseil|Valider|Pied)_\d\d", n)}
        self.assertEqual(len(boxes), trame.POINTS + 3 + 5 + 2 + 6 + 1 + 2)
        names = list(boxes)
        for k, a in enumerate(names):
            for b in names[k + 1:]:
                p, q = boxes[a], boxes[b]
                self.assertFalse(p["x"] < q["x"] + q["w"] and q["x"] < p["x"] + p["w"] and p["y"] < q["y"] + q["h"] and q["y"] < p["y"] + p["h"], f"{a} sur {b}")

    def test_every_composed_picture_exists(self):
        """Les noms que le C++ compose (médaillon et état, signe, perle, arme) ont tous leur image."""
        known = json.loads((ROOT / "design/interface/images.json").read_text("utf-8"))
        rows = known.get("images", known)
        self.assertEqual({n for n in trame.images(catalogue.build()["talents"]["trees"]) if n not in rows and n.replace("UI/", "UI/T_UI_") not in rows}, set())


class Serveur(unittest.TestCase):
    def test_moments_are_lives_one_can_have(self):
        """Les parties d'essai montrent des arbres que le jeu accepterait, et chaque bouton de la page a la sienne."""
        data = essai.build(None, "Yin")
        buttons = re.findall(r'data-partie="(\w+)"', (ROOT / "native/interface/preview/essais/competences.js").read_text("utf-8"))
        self.assertEqual(sorted(buttons), sorted(data["parties"]))
        for name, state in (("trame", data["trame"]), *data["parties"].items()):
            self.assertIn(state["classe"], TREES)
            for class_id, code in state["arbres"].items():
                self.assertTrue(code and code == code.rstrip("0"), name)
                RULES.check(class_id, state["niveau"], RULES.decode(class_id, code))

    def test_the_zone_refuses_in_this_order(self):
        """`Zone`, ici, et la page d'essai suivent l'ordre du vrai serveur, relu dans native/zone/realm.cpp."""
        body = lambda name: re.search(r"^Reply Realm::" + name + r"\(.*?^\}", ZONE, re.S | re.M).group(0)
        said = lambda name: re.findall(r'no\("([^"]+)"\)', body(name))
        self.assertEqual(said("weave"), [OTHER, SEALED, SAME])
        self.assertRegex(body("weave"), r"return refit\(hero, next, \{\}, \"weave\"\);\s*\}$")
        self.assertRegex(body("refit"), r"^[^\n]+\n\s*if \(Reply r = idle\(hero\); !r\.ok\) return r;")
        self.assertEqual(said("idle"), [DOWN, BUSY])
        self.assertIn('{"weave", 2, 2, &Realm::weave}', ZONE)

    def test_page_server_answers_like_the_zone(self):
        """Six vies au hasard : même réponse et même état à chaque pas, et toutes les raisons de refus y passent."""
        seen = set()
        for seed, voie in enumerate(("Yin", "Kwang", "Voyageur") * 2):
            state = essai.build(None, voie)["trame"]
            operations, zone = life(seed, 400, {**state, "arbres": {}}), Zone({**state, "arbres": {}})
            # Le premier niveau tiré est plus bas que celui de la partie d'essai : on y reprend d'abord tous ses points.
            clear = [("weave", state["classe"], "")]
            start = Zone(state)
            self.assertEqual(start.play(*clear[0]), "")
            zone.state["arbres"] = start.state["arbres"]
            answers = parite.replay("competences", [list(o) for o in (*clear, *operations)], voie)[1:]
            for step, (operation, got) in enumerate(zip(operations, answers, strict=True)):
                want = zone.play(*operation)
                self.assertEqual((want, zone.state), (got["raison"], got["etat"]), f"graine {seed}, étape {step} : {operation}")
                seen.add(re.sub(r"\d+", "N", want or ""))
        self.assertEqual(seen, {"", FORM, OTHER, SEALED, SAME, DOWN, BUSY, "Patron illisible", "Rang trop haut", "Points insuffisants", "Un seul maître-point à la fois",
                                "Ce point s’ouvre au niveau N", "Il faut d’abord N points dans cette branche", "Il faut d’abord N points dans chacune des deux branches"})


if __name__ == "__main__":
    unittest.main()
