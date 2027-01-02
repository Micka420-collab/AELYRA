"""L'établi jouable : ses règles en JavaScript rendent-elles exactement ce que rend le serveur de référence ?

Python joue des centaines de demandes au hasard, note les tirages du serveur, puis Node rejoue les mêmes demandes avec les
mêmes tirages dans tools/estate/etabli/regles.js. Refus, réponses et état doivent être identiques à chaque pas.
"""
from collections import Counter
import json
from pathlib import Path
from random import Random
import shutil
import subprocess
import unittest

from tests.estate.test_estate import RULES
from tools.combat import temper
from tools.estate.etabli.donnees import rules_for_js, world
from tools.estate.game import Game
from tools.estate.world import Refused

JS = Path(__file__).resolve().parents[2] / "tools" / "estate" / "etabli"
ME = "c:moi"
CLIENTS = {"c:client%d" % i: level for i, level in enumerate((3, 9, 12, 20, 20, 22, 24, 30))}
ZONES = {"city_orea": "orea_quay", "city_ostrelle": "ostrelle", "city_vesperine": "vesperine", "city_cindre": "cindre", "city_aumelin": "aumelin", None: "ash_ravine"}
COMMANDS = ("forge.temper", "forge.undo", "craft.make", "work.start", "work.play", "work.finish", "stall.swap", "stall.gift", "lost.try", "lost.learn",
            "order.seek", "order.make", "order.fill", "order.take", "order.cancel")
REPLAY = r"""
const { Atelier, Refused } = require(process.argv[1] + "/regles.js");
const { data, steps, answers } = JSON.parse(require("fs").readFileSync(0, "utf8"));
let draws = [], stalls = {};
const game = new Atelier(data, { next: () => draws.shift(), today: city => stalls[city], answer: id => answers[id], takes: who => who === "c:client7" });
const out = [], names = {};
for (const s of steps) {
  for (const [k, v] of Object.entries(s.set || {})) game.s[k] = v;
  for (const [i, n] of Object.entries(s.give || {})) game.put(i, n);
  if (s.post) game.s.orders[s.post.id] = s.post;
  if (s.arrive) game.arrive(names[s.arrive[0]], s.arrive[1]);
  draws = s.draws || []; stalls = s.stalls || stalls;
  let said = null;
  if (s.command) {
    const args = s.args.map(a => a !== null && typeof a === "object" && "mine" in a ? names[a.mine] || a.mine : a);
    try { const got = game.do(s.command, ...args); if (s.names) names[s.names] = got; said = { ok: s.names ? true : got === undefined ? null : got }; }
    catch (e) { if (!(e instanceof Refused)) throw e; said = { no: e.message }; }
  }
  const x = game.s, mine = Object.fromEntries(Object.entries(names).filter(([, v]) => x.mine[v]).map(([k, v]) => { const r = x.mine[v]; return [k, [r.qty, r.gold, game.arrived(r)]]; }));
  const bag = Object.fromEntries(Object.entries(x.bag).sort());
  out.push(JSON.stringify({ said, left: draws.length, state: { gold: x.gold, bag, made: x.made, open: x.open, works: game.left(), fame: x.fame, firsts: Object.keys(x.firsts).filter(f => x.firsts[f][0] === "moi").sort(), esteem: x.esteem, swaps: x.city ? game.swaps(x.city) : null,
    known: Object.keys(x.known).sort(), tries: game.triesLeft(), notes: x.notes, people: x.people, hung: x.hung, fee: game.feeBps(), board: Object.fromEntries(Object.values(x.orders).map(r => [r.id, [r.qty, game.why(r)]])), mine } }));
}
process.stdout.write("[" + out + "]");
"""


class Played:
    """Une partie jouée par le serveur de référence, notée pas à pas."""

    def __init__(self, seed):
        self.rng, self.g, self.steps, self.want = Random(seed), Game(RULES, seed=seed), [], []
        self.w, self.n, self.mine = self.g.world, 0, {}
        draw = self.w.rng.next
        self.draws = []
        self.w.rng.next = lambda: self.draws.append(draw()) or self.draws[-1]
        self.w.levels.update({ME: 20, **CLIENTS})
        for who in CLIENTS:
            self.g.truces.enter(who, "orea_quay")
            self.w.grant(who, 10 ** 6, [(i, 400) for i, r in RULES.items.items() if r["category"] != "quest" and i != RULES.rarities["tide"]["item_id"]])
            self.g.workshop.made.update({(who, t): 500 for t in ("forge", "woodwork", "alchemy", "cooking")})
        self.move("city_orea")
        self.grant(900, {})
        self.do(None)

    def note(self, **step):
        self.steps.append(step)

    def move(self, city):
        self.city = city
        self.g.truces.enter(ME, ZONES[city], confirmed=True)
        self.note(set={"city": city})
        self.want.append(None)

    def grant(self, gold, items):
        self.w.grant(ME, gold, list(items.items()))
        self.note(set={"gold": self.w.gold[ME]}, give=items)
        self.want.append(None)

    def advance(self, hours):
        self.w.advance(hours)
        self.note(set={"now": self.w.now}, stalls={c: list(self.g.stalls.today(c)) for c in RULES.crafts["stalls"]["cities"]})
        self.want.append(None)

    def trades(self, levels):
        made = {t: 5 * (n - 1) ** 2 for t, n in levels.items()}
        self.g.workshop.made.update({(ME, t): n for t, n in made.items()})
        self.note(set={"made": {k[1]: n for k, n in self.g.workshop.made.items() if k[0] == ME}})
        self.want.append(None)

    def known_here(self, esteem, found):
        """Une habitude prise aux comptoirs, et des procédés déjà retrouvés par quelqu'un d'autre : {procédé: heure}."""
        self.g.stalls.esteem.update({(ME, city): n for city, n in esteem.items()})
        self.g.workshop.firsts.update({"lost:" + p: ("c:client1", at) for p, at in found.items()})
        self.note(set={"esteem": esteem, "firsts": {"lost:" + p: ["Ondine", at] for p, at in found.items()}})
        self.want.append(None)

    def post(self, who, command, *args):
        """Quelqu'un d'autre passe commande : pour tous, pour soi, ou pour une autre personne."""
        try:
            oid = self.ask(who, command, *args)
        except Refused:
            return
        row = self.g.orders.open[oid]
        self.note(post={**{k: row[k] for k in ("item", "recipe", "qty", "price", "city", "until", "alone") if k in row}, "id": oid, "owner": who, "level": CLIENTS[who], "yours": row.get("to") == ME})
        self.want.append(None)

    def ask(self, who, command, *args):
        self.n += 1
        return self.g.do("%d:e%d" % (self.w.now // 24, self.n), who, command, *args)

    def deliver(self):
        """Quelqu'un livre une commande du joueur : un fait du monde pour la page."""
        names = [k for k, oid in self.mine.items() if oid in self.g.orders.open and self.g.orders.open[oid]["qty"]]
        if names:
            k = self.rng.choice(names)
            row = self.g.orders.open[self.mine[k]]
            try:
                self.g.truces.enter("c:client7", ZONES[row["city"]])
                self.ask("c:client7", "order.fill", self.mine[k], 1, row["price"])
            except Refused:
                return
            self.note(arrive=[k, 1])
            self.want.append(None)

    def do(self, command, *args):
        self.draws.clear()
        said, step = None, {}
        if command:
            step = {"command": command, "args": list(args)}
            args = [self.mine.get(a["mine"], a["mine"]) if type(a) is dict else a for a in args]
            try:
                got = self.ask(ME, command, *args)
                if command in ("order.seek", "order.make"):
                    step["names"] = "o%d" % len(self.steps)
                    self.mine[step["names"]], got = got, True
                elif isinstance(got, dict):
                    got = {k: v for k, v in got.items() if k != "id"}
                said = {"ok": got}
            except Refused as no:
                said = {"no": str(no)}
        self.note(**step, draws=list(self.draws))
        self.want.append({"said": said, "left": 0, "state": self.state()})

    def state(self):
        g, w = self.g, self.w
        mine = lambda table: {k[1]: v for k, v in table.items() if k[0] == ME}
        row = g.careful.open.get(ME)
        return json.loads(json.dumps({
            "gold": w.gold[ME], "bag": dict(sorted((i, n) for (who, i), n in w.items.items() if who == ME and n)), "made": mine(g.workshop.made), "open": row and {k: v for k, v in row.items() if k != "id"}, "works": g.careful.left(ME),
            "fame": mine(g.careful.fame), "firsts": sorted(f for f, (who, _) in g.workshop.firsts.items() if who == ME), "esteem": mine(g.stalls.esteem), "swaps": self.city and g.stalls.left(ME, self.city),
            "known": sorted(mine(g.lost.known)), "tries": g.lost.left(ME), "notes": mine(g.lost.notes), "people": g.signs.people.get(ME, 0), "hung": g.signs.hung.get(ME), "fee": g.market.fee_bps(ME),
            "board": {oid: [r["qty"], self.why(r)] for oid, r in g.orders.open.items() if r["owner"] != ME}, "mine": {k: [r["qty"], w.gold["o:" + oid], w.count("o:" + oid, self.out(r))] for k, oid in self.mine.items() if (r := g.orders.open.get(oid))}}))

    def why(self, row):
        try:
            self.g.orders._allowed(ME, row)
            return ""
        except Refused as no:
            return str(no)

    @staticmethod
    def out(row):
        return row["item"] if "item" in row else RULES.recipes[row["recipe"]]["output_item"]


class EtabliTest(unittest.TestCase):
    """Sans Node, rien à comparer : la CI l'a toujours."""

    def replay(self, game):
        answers = {p: game.g.lost._answer(p) for p in game.g.lost.rows}
        run = subprocess.run([shutil.which("node"), "-e", REPLAY, str(JS)], input=json.dumps({"data": rules_for_js(RULES), "steps": game.steps, "answers": answers}), capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode, 0, run.stderr[-2000:])
        for n, (got, want) in enumerate(zip(json.loads(run.stdout), game.want, strict=True)):
            if want is not None:
                self.assertEqual(got, want, "pas %d : %s" % (n, {k: v for k, v in game.steps[n].items() if k != "stalls"}))

    def random_game(self, seed, steps, done):
        p, rng, c = Played(seed), Random(seed + 1000), RULES.crafts
        p.advance(24 * c["lost"]["teach_after_days"] + .5)
        goods = sorted({i["item_id"] for r in RULES.recipes.values() for i in r["inputs"]} | {i for v in c["stalls"]["cities"].values() for x in (*v["offers"], *v["requests"]) for i in x["ask"]} | {b["item"] for b in c["temper"]["beats"]} | {t["component"] for t in c["temper"]["tiers"]})
        gear = [e["id"] for e in RULES.equipment["records"] if e["id"] in RULES.items]
        easy = [r["id"] for r in RULES.recipes.values() if r["min_skill"] <= 3]
        p.grant(4000, {i: 60 for i in goods if i != RULES.rarities["tide"]["item_id"]} | {"loose_thread": 90} | {i: 2 for i in gear})
        p.trades({"forge": 4, "woodwork": 3, "alchemy": 3, "cooking": 5})
        found = list(p.g.lost.rows)
        p.known_here({"city_orea": 400, "city_ostrelle": 160, "city_cindre": 399, "city_aumelin": 410}, {found[0]: 0, found[2]: 0, found[3]: p.w.now - 1})
        for step in range(steps):
            x = rng.random()
            if x < .05:
                p.advance(rng.choice((.5, 3, 9, 24, 60)))
            elif x < .09:
                p.move(rng.choice([*c["stalls"]["cities"], *c["stalls"]["cities"], None]))
            elif x < .14:
                who = rng.choice(list(CLIENTS))
                p.g.truces.enter(who, ZONES[rng.choice([k for k in ZONES if k])])
                item = rng.choice([t["component"] for t in c["temper"]["tiers"]] + ["heal_draught", "ore_fragment", "phoenix_saber_t1", "last_name"])
                if rng.random() < .6:
                    p.post(who, "order.seek", item, rng.choice((1, 3)), min(p.g.orders.dearest(item), rng.choice((5, 20, 260))), rng.choice((None, None, ME, "c:client1")))
                else:
                    r = RULES.recipes[rng.choice(easy)]
                    p.post(who, "order.make", r["id"], 1, min(20, p.g.orders.dearest_craft(r)), rng.choice((None, None, ME, "c:client1")))
            elif x < .17:
                p.deliver()
            elif x < .2:
                p.grant(rng.choice((0, 50, 400)), {rng.choice(goods[:-1]): 9, "loose_thread": 5, rng.choice(gear): 1})
            else:
                p.do(*self.demand(rng, p, goods, gear, easy))
                done.update([(p.steps[-1]["command"], "ok" in p.want[-1]["said"])])
        return p

    @staticmethod
    def demand(rng, p, goods, gear, easy):
        g, c, at = p.g, RULES.crafts, p.city or "city_orea"
        have = [i for (who, i), n in p.w.items.items() if who == ME and n and temper.split(i)[0] in g.forge.gear] or ["tide_axe"]
        if ME in g.careful.open and rng.random() < .7:
            return ("work.play", rng.choice(("shape", "shape", "polish", "polish", "rest", "sign", "rien"))) if rng.random() < .95 else ("work.finish",)
        command = rng.choice(COMMANDS)
        if command == "work.finish":
            return (command,)
        if command == "work.play":
            return command, "shape"
        if command == "forge.temper":
            item = rng.choice([i for i in have if temper.split(i)[1] < 5 and c["temper"]["tiers"][temper.split(i)[1]]["city"] == at] or have)
            try:
                return command, item, g.forge.step(ME, item)["fee"] + (rng.random() < .1)
            except Refused:
                return command, item, 1
        if command == "forge.undo":
            return command, rng.choice(have + ["ore_fragment"]), rng.choice((1, 1, 2))
        if command in ("craft.make", "work.start"):
            return command, rng.choice(easy + list(RULES.recipes)), rng.choice((1, 1, 2, 5))
        if command == "stall.swap":
            return command, rng.choice(list(g.stalls.today(at))), rng.choice((1, 1, 2, 3))
        if command == "stall.gift":
            return command, at
        if command == "lost.try":
            pid = rng.choice([p_ for p_, row in g.lost.rows.items() if row["city"] == at])
            return command, pid, rng.sample(g.lost.rows[pid]["among"], 4) if rng.random() < .8 else g.lost._answer(pid)
        if command == "lost.learn":
            pid = rng.choice(list(g.lost.rows))
            return command, pid, g.lost.rows[pid]["fee_gold"]
        if command == "order.seek":
            return command, rng.choice(goods + gear), rng.choice((1, 2, 4)), rng.choice((1, 8, 40, 9000)), rng.choice((None, None, "c:client7", "c:personne"))
        if command == "order.make":
            return command, rng.choice(easy), rng.choice((1, 2)), rng.choice((0, 3, 900)), rng.choice((None, "c:client7"))
        if command == "order.fill":
            rows = [(oid, r) for oid, r in g.orders.open.items() if r["owner"] != ME]
            oid, row = rng.choice(rows or [("rien", {"qty": 1, "price": 1})])
            return command, oid, min(max(1, row["qty"]), rng.choice((1, 3))), row["price"] + (rng.random() < .05), rng.choice((4, 4, 0))
        names = [k for k, oid in p.mine.items() if oid in g.orders.open] or list(p.mine)
        return command, {"mine": rng.choice(names or ["rien"])}, rng.choice((4, 4, 0))

    def test_the_page_plays_by_the_servers_rules(self):
        done = Counter()
        for seed in (1, 2, 3, 4):
            game = self.random_game(seed, 700, done)
            self.assertEqual(game.w.audit(), [])
            with self.subTest(graine=seed):
                self.replay(game)
        never = [c for c in COMMANDS if not done[(c, True)] or not done[(c, False)]]
        self.assertEqual(never, [], "chaque demande doit avoir réussi et échoué au moins une fois : %s" % dict(done))

    def test_reputation_reaches_its_last_rank_the_same_way(self):
        """Soixante-dix clients différents, puis un coursier qui ne compte plus le chemin."""
        p = Played(9)
        p.trades({"forge": 3, "woodwork": 3, "alchemy": 3, "cooking": 3})
        p.grant(0, {"tide_bath": 99})
        for n in range(RULES.crafts["signs"]["ranks"][-1]["people"] + 1):
            who = "c:nouveau%d" % n
            CLIENTS[who] = p.w.levels[who] = 20
            p.g.truces.enter(who, "orea_quay")
            p.w.grant(who, 500)
            p.post(who, "order.seek", "tide_bath", 1, 14)
            del CLIENTS[who]
            if n == RULES.crafts["signs"]["ranks"][-1]["people"]:
                p.move("city_cindre")
            p.do("order.fill", list(p.g.orders.open)[-1], 1, 14)
            self.assertIn("ok", p.want[-1]["said"])
        self.assertEqual(p.want[-1]["state"]["works"], RULES.crafts["work"]["per_day"] + 1)
        self.replay(p)

    def test_every_hunt_of_the_page_comes_from_the_loot_tables(self):
        places = world(RULES)
        left = {r["creature_id"] for r in RULES.raw["loot_tables"]["records"]}
        self.assertEqual(sum(len(h["beasts"]) for h in places["hunts"]), len(left))
        self.assertEqual({h["boss"] for h in places["hunts"] if h["id"] in RULES.zones}, {False})
        self.assertTrue(all(i in RULES.items for h in places["hunts"] for b in h["beasts"] for _, rows in b["rolls"] for i, *_ in rows))


if __name__ == "__main__":
    unittest.main()
