"""Ce qui se passe entre personnes : tomber, troquer, appeler à l'aide, graver une première victoire, et ce que l'équipe décide."""
import unittest

from server.ledger.views import Watched
from tests.server.desk import RULES, Desk

A, B, C, D = "c:ada", "c:bao", "c:cleo", "c:dino"
ROOM, DOOR = "dg_memory_gallery", "memory_gallery"
ORE = "ore_fragment"


class Case(unittest.TestCase):
    def told(self, who=None, kind=None, clear=True):
        """Ce qui vient d'être dit à une personne, ou crié à tous si `who` est absent."""
        name = "tell" if who else "cry"
        out = [m["value"] for n, m in self.d.seen if n == name and m.get("who") == who and kind in (None, m["kind"])]
        if clear:
            self.d.seen.clear()
        return out

    def sound(self):
        self.assertEqual((self.d.w.audit(), self.d.b.stopped, self.d.b.count["errors"]), ([], "", 0))


class Fall(Case):
    def setUp(self):
        self.d = d = Desk()
        d.join(A, B, level=30, zone="seed_fold")
        for who in (A, B):
            d.w.grant(who, 100, [(ORE, 7)])

    def fall(self, who=A, spot=(10, 0, 20), **more):
        return self.d.good(self.d.fact(who, "fell", list(spot), **more))

    def seen_by(self, who, zone="seed_fold"):
        return self.d.good(self.d.fact(who, "zone", zone, True))["bundles"]

    def test_tomber_puis_revenir_le_prendre(self):
        d, number = self.d, self.d.id()
        got = self.fall(id=number)
        self.assertEqual((got["wake"], got["sealed"], got["others"]), ("orea_refuge", False, False))
        self.assertEqual(self.fall(id=number), got, "le même numéro rend la même réponse")
        self.assertEqual((d.w.count(A, ORE), d.w.gold[A], len(d.game.falls.bundles)), (0, 100, 1), "l'or reste, le reste attend sur place")
        d.good(d.fact(A, "zone", "orea_quay", True))
        page = d.good(d.ask(A, "falls", "seed_fold"))
        self.assertEqual([(w["id"], w["zone"], w["goods"][ORE], w["spot"]) for w in page["waiting"]], [(got["bundle"], "seed_fold", 7, [10, 0, 20])])
        row = {"id": got["bundle"], "mine": True, "others": False, "spot": [10, 0, 20], "until_ms": got["until_ms"]}
        self.assertEqual((self.seen_by(A), self.seen_by(B)), ([row], []), "en frontière, il n'est là que pour la personne qui est tombée")
        near, far = [11, 0, 21], [14, 0, 20]
        self.assertEqual(d.fact(A, "do", "fall.reach", [got["bundle"]], [], far)[2], "Approche-toi")
        self.assertEqual(d.fact(A, "do", "fall.reach", [got["bundle"]])[2], "Approche-toi", "sans endroit, pas de baluchon")
        d.good(d.fact(A, "do", "fall.reach", [got["bundle"]], [], near))
        d.wait(seconds=4)
        d.good(d.fact(A, "stirred"))
        d.wait(seconds=5)
        self.assertEqual(d.fact(A, "do", "fall.untie", [got["bundle"]], [], near)[2], "Commence par dénouer", "bouger lâche le nœud")
        d.good(d.fact(A, "do", "fall.reach", [got["bundle"]], [], near))
        d.wait(seconds=8)
        self.assertFalse(d.fact(B, "do", "fall.untie", [got["bundle"]], [], near)[0])
        d.good(d.fact(A, "do", "fall.untie", [got["bundle"]], [], near))
        self.assertEqual((d.w.count(A, ORE), self.seen_by(A), d.b.spot), (7, [], None))
        self.sound()

    def test_la_ou_l_on_se_bat_entre_joueurs_il_est_au_premier(self):
        d = self.d
        for who in (A, B):
            d.good(d.fact(who, "zone", "suture_border", True))
        got = self.fall()
        self.assertTrue(got["others"])
        self.assertEqual([(w["id"], w["mine"]) for w in self.seen_by(B, "suture_border")], [(got["bundle"], False)])
        d.good(d.fact(B, "do", "fall.reach", [got["bundle"]], [], [10, 0, 20]))
        d.wait(seconds=8)
        d.good(d.fact(B, "do", "fall.untie", [got["bundle"]], [], [10, 0, 20]))
        self.assertEqual((d.w.count(A, ORE), d.w.count(B, ORE)), (0, 14))
        self.sound()

    def test_le_temps_passe_et_le_noeud_cede(self):
        d, got = self.d, self.fall()
        d.wait(hours=RULES.falls["fall"]["zones"]["frontier_pve"]["keep_h"] + .1)
        self.assertEqual((d.game.falls.bundles, d.b.lying["seed_fold"], self.seen_by(A)), ({}, {}, []), got["bundle"])
        self.sound()

    def test_ce_que_l_on_risque_se_lit_avant(self):
        d = self.d
        page = lambda zone: d.good(d.ask(A, "falls", zone))
        self.assertEqual([(page(z)["loses"], page(z)["goods"], page(z)["others"]) for z in ("orea_quay", "seed_fold", "suture_border")], [(False, {}, False), (True, {ORE: 7}, False), (True, {ORE: 7}, True)])
        d.w.grant(A, 0, [("rebirth_seal", 1)])
        self.assertEqual(page("seed_fold")["seals"], 1)
        got = self.fall()
        self.assertEqual((got["sealed"], got["bundle"], got["until_ms"], d.w.count(A, ORE), d.w.count(A, "rebirth_seal")), (True, None, None, 7, 0), "le sceau se brise à sa place")
        d.good(d.fact(A, "zone", "orea_quay", True))
        self.assertEqual((self.fall()["bundle"], d.w.count(A, ORE)), (None, 7), "en ville, rien ne tombe")

    def test_les_siens_d_abord(self):
        d = self.d
        for who in (A, B):
            d.good(d.fact(who, "zone", "suture_border", True))
        mine, other = self.fall()["bundle"], self.fall(B)["bundle"]
        self.assertEqual([w["id"] for w in self.seen_by(A, "suture_border")], [mine, other])
        self.assertEqual([w["id"] for w in self.seen_by(B, "suture_border")], [other, mine])

    def test_trois_defaites_et_le_donjon_rejette(self):
        d = Desk()
        self.d = d
        d.join(A, B, level=40, zone=DOOR)
        for who in (A, B):
            d.w.grant(who, 0, [(ORE, 5)])
            d.tell("party", who=who, party=3)
        d.agree(ROOM, B)
        rid = d.good(d.fact(A, "do", "dungeon.enter", [ROOM, False]))
        for who in (A, B):
            d.place(who, "dungeon", rid)
        for n in range(RULES.falls["fall"]["dungeon_breaths"]):
            d.seen.clear()
            fight = d.good(d.fact(A, "fight", rid))["fight"]
            got = d.good(d.fact(A, "settle", rid, fight, False, 40.0, [A, B], {}, {A: [1, 0], B: [1, 2], "c:inconnue": [0, 0]}))
        self.assertEqual(got["over"], "lost")
        self.assertEqual([m for n, m in d.seen if n in ("run", "over")], [{"run": rid, "dungeon": ROOM, "members": [], "fresh": False}, {"run": rid}], "le Royaume reconduit tout le monde dehors")
        self.assertEqual((d.b.x.inside, d.b.member, d.w.count(A, ORE)), ({}, {}, 0))
        waiting = d.good(d.ask(A, "falls", DOOR))["waiting"]
        self.assertEqual([(w["room"], w["spot"], w["goods"]) for w in waiting], [(ROOM, 0, {ORE: 5})], "ses affaires attendent devant la salle")
        self.assertEqual(self.d.good(d.fact(A, "zone", DOOR, True))["bundles"], [], "rien à voir dehors")
        self.sound()

    def test_un_compte_incomplet_ne_retient_pas_l_issue(self):
        d = Desk()
        self.d = d
        d.join(A, B, level=40, zone=DOOR)
        for who in (A, B):
            d.tell("party", who=who, party=3)
        d.agree(ROOM, B)
        rid = d.good(d.fact(A, "do", "dungeon.enter", [ROOM, False]))
        kept = []
        settle = d.b.x.settle
        d.b.x.settle = lambda *a: kept.append(a[5]) or settle(*a)
        for tally in ({A: [0, 1]}, None, {A: [0, 1], B: [2, 0], C: [1, 1]}):
            fight = d.good(d.fact(A, "fight", rid))["fight"]
            d.good(d.fact(A, "settle", rid, fight, True, 40.0, [A, B], {}, *([tally] if tally else [])))
        self.assertEqual(kept, [None, None, {A: [0, 1], B: [2, 0]}])


class Trade(Case):
    def setUp(self):
        self.d = d = Desk()
        d.join(A, B, C, gold=5000)
        for who in (A, B):
            d.w.grant(who, 0, [(ORE, 50)])
        d.seen.clear()

    def seat(self):
        d = self.d
        d.good(d.act(A, "barter.invite", B))
        self.assertEqual(self.told(B, "barter", False)[0]["asks"][0]["who"], A)
        self.assertEqual(self.told(A, "barter")[0]["asked"], B)
        d.good(d.act(B, "barter.accept", A))

    def test_face_a_face(self):
        d = self.d
        self.seat()
        self.assertEqual([self.told(who, "barter", False)[-1]["table"]["who"] for who in (A, B)], [B, A], "chacun voit la table s'ouvrir")
        d.seen.clear()
        version = d.good(d.act(A, "barter.offer", [[ORE, 5]], 0))
        row = self.told(B, "barter")[0]
        self.assertEqual((row["table"]["version"], row["table"]["theirs"], row["table"]["mine"]["goods"], row["done"]), (version, {"goods": {ORE: 5}, "gold": 0, "yes": False}, {}, False))
        self.assertFalse(d.good(d.act(B, "barter.agree", version)))
        self.assertTrue(self.told(A, "barter")[0]["table"]["theirs"]["yes"])
        self.assertFalse(d.act(A, "barter.agree", version - 1)[0])
        self.assertEqual(self.told(B), [], "un refus ne dit rien à personne")
        self.assertTrue(d.good(d.act(A, "barter.agree", version)))
        self.assertEqual([self.told(who, "barter", False) for who in (A, B)], [[{"table": None, "asks": [], "asked": None, "done": True}]] * 2)
        self.assertEqual((d.w.count(A, ORE), d.w.count(B, ORE)), (45, 55))
        self.sound()

    def test_quitter_la_ville_ou_le_monde_rompt_le_troc(self):
        d = self.d
        for leave in (lambda: d.place(A), lambda: d.fact(A, "zone", "seed_fold", True), lambda: d.act(B, "barter.leave"), lambda: d.wait(seconds=700)):
            d.place(A, "orea")
            d.good(d.fact(A, "zone", "orea_quay", True))
            self.seat()
            d.good(d.act(A, "barter.offer", [[ORE, 5]], 0))
            d.seen.clear()
            leave()
            self.assertEqual(self.told(B, "barter")[-1], {"table": None, "asks": [], "asked": None, "done": False})
            self.assertEqual((d.w.count(A, ORE), d.game.barter.tables), (50, {}))
        self.sound()

    def test_le_tableau(self):
        d = self.d
        other = next(i for i, row in RULES.items.items() if row["tradable"] and i != ORE)
        d.w.grant(C, 0, [(other, 9)])
        first, second, third = (d.good(d.act(A, "barter.post", ORE, 2, other, n)) for n in (1, 2, 3))
        page = d.good(d.ask(C, "swaps"))
        self.assertEqual([r["id"] for r in page["rows"]], [third, second, first])
        self.assertEqual((page["rows"][0]["give"], page["rows"][0]["want"], page["rows"][0]["seller"], page["rows"][0]["mine"], page["rows"][0]["courier"]), ([ORE, 2], [other, 3], "Ada", False, 0))
        d.seen.clear()
        d.good(d.act(C, "barter.take", third))
        self.assertEqual(self.told(A, "swap"), [{"id": third, "give": [ORE, 2], "want": [other, 3], "done": True}])
        d.good(d.act(A, "barter.cancel", second))
        self.assertEqual(self.told(A, "swap")[0]["done"], False)
        for item, count in ((ORE, 1), (other, 1), ("ash_maw", 0)):
            self.assertEqual(len(d.good(d.ask(C, "swaps", 0, item))["rows"]), count, item)
        self.assertEqual((d.good(d.ask(A, "swaps"))["posted"], d.ask(A, "swaps", 50)[0]), (1, False))
        for who, shown in ((A, 1), (B, 1)):        # bloquer quelqu'un cache ses propositions, dans les deux sens
            d.good(d.act(C, "voice.block", who, True))
            self.assertEqual(len(d.good(d.ask(C, "swaps"))["rows"]), shown if who == B else 0)
            d.good(d.act(C, "voice.block", who, False))
        self.assertEqual(len(d.good(d.ask(C, "swaps"))["rows"]), 1)
        d.wait(hours=24 * RULES.economy["barter"]["board_days"])
        self.assertEqual((self.told(A, "swap")[0]["done"], d.game.barter.board, d.w.count(A, ORE)), (False, {}, 48))
        self.sound()

    def test_une_vente_se_dit_a_qui_a_vendu(self):
        d = self.d
        lid = d.good(d.act(A, "market.sell_item", ORE, 4, 40))
        d.seen.clear()
        d.good(d.act(B, "market.buy", lid, 40, 0))
        self.assertEqual(self.told(A, "sold"), [{"id": lid, "kind": ORE, "price": 40}])
        self.assertEqual(d.b.board.known.get(lid), None)
        self.assertIsNone(d.good(d.ask(A, "market", ORE))["course"], "une seule vente ne fait pas un prix")

    def test_le_marchand_du_port(self):
        """Le prix lu est le prix payé, pour une pièce comme pour dix."""
        d = self.d
        port = d.good(d.ask(A, "port"))
        item = next(iter(port["shop"]))
        one, ten = (d.good(d.ask(A, "price", item, n))["shop"] for n in (1, 10))
        self.assertEqual((one, port["city"]), (port["shop"][item], "city_orea"))
        gold = d.w.gold[A]
        d.good(d.act(A, "market.shop", item, 10, ten))
        self.assertEqual((gold - d.w.gold[A], d.w.count(A, item) >= 10), (ten, True))
        self.assertEqual(set(port["buyback"]), {ORE}, "il ne parle que de ce que l'on a dans son sac")
        back = d.good(d.ask(A, "price", ORE, 2))["buyback"]
        self.assertEqual(d.good(d.act(A, "market.buyback", ORE, 2, back)), back)
        self.assertEqual(d.good(d.ask(A, "price", "heart_orea", 1)), {"shop": None, "buyback": None}, "le rare n'a pas de prix chez lui")
        d.good(d.fact(A, "zone", "seed_fold", True))
        self.assertFalse(d.ask(A, "port")[0], "il faut être en ville")

    def test_une_table_suivie(self):
        """Ce qui revient en arrière n'a jamais bougé ; ce qui change deux fois ne se dit qu'une fois, depuis le début."""
        row, t = (1,), Watched({"a": (0,)})
        t["b"] = row
        self.assertEqual(t.drain(), [("b", None, row)])
        t["b"] = (2,)
        t["b"] = row
        t.pop("a")
        t["c"] = (3,)
        t.pop("c")
        t.pop("rien", None)
        self.assertEqual((t.drain(), t.drain(), dict(t)), ([("a", (0,), None)], [], {"b": row}))


class Call(Case):
    def setUp(self):
        self.d = d = Desk()
        d.join(A, level=40, zone=DOOR)
        d.join(B, C, level=40, zone="orea_quay")
        d.w.grant(A, 0, [("sun_flare", 2), ("distress_flare", 1)])
        d.seen.clear()

    def test_des_renforts_arrivent(self):
        d = self.d
        qid = d.good(d.act(A, "flare.fire", "sun_flare", ROOM))
        cry = self.told()[0]
        self.assertEqual((cry["id"], cry["dungeon"], cry["zone"], cry["carries"], cry["seen"]), (qid, ROOM, DOOR, True, "all"))
        self.assertNotIn("ada", str(cry).lower(), "l'annonce ne nomme personne")
        sky = d.good(d.ask(B, "sky"))
        self.assertEqual([(f["id"], f["name"], f["barred"]) for f in sky["flares"]], [(qid, "Ada", False)])
        for who in (B, C):
            d.good(d.act(who, "flare.answer", qid))
            self.assertEqual(self.told(A, "flare")[0]["answers"][-1], {"who": who, "name": who[2:].title(), "level": 40, "class": "blade"})
        self.assertEqual(d.good(d.ask(B, "sky"))["said"], qid)
        d.act(A, "flare.welcome", B)
        self.assertIn(("join", {"who": B, "with": A}), d.seen)
        self.assertEqual(self.told(B, "welcome", False)[0]["id"], qid)
        self.assertEqual([p["who"] for p in self.told(A, "flare")[0]["friends"]], [B])
        door = d.good(d.ask(A, "door", ROOM))
        self.assertEqual([(p["who"], p["name"], p["ready"]) for p in door["party"]], [(A, "Ada", True), (B, "Bao", False)])
        self.assertEqual((door["dungeon"], door["risk"]["loses"], door["risk"]["goods"], door["stone"]["teams"]), (ROOM, True, {"sun_flare": 1, "distress_flare": 1}, []))
        d.join(D, level=40)
        for who in (D,):
            d.good(d.act(who, "flare.answer", qid))
            d.seen.clear()
            d.good(d.act(A, "flare.welcome", who))
        self.assertEqual([m["who"] for n, m in d.seen if n == "join"], [D], "chaque renfort ne se dit qu'une fois")
        self.assertEqual((self.told(B, clear=False), len(self.told(D, "welcome"))), ([], 1))
        self.assertEqual(d.fact(C, "do", "flare.come", [])[2], "On ne t’attend pas encore")
        self.assertEqual(d.good(d.fact(B, "do", "flare.come", [])), DOOR, "où le Royaume le pose")
        d.seen.clear()
        d.wait(seconds=60 * RULES.falls["flare"]["minutes"] + 61)
        self.assertEqual(self.told(None, "sky", False), [{"id": qid, "until_ms": 0}])
        self.assertEqual(self.told(A, "flare"), [None])
        self.assertEqual((d.game.flares.calls, d.w.count(A, "sun_flare")), ({}, 1), "brûlée : quelqu'un est venu")
        self.sound()

    def test_s_en_aller_eteint_la_fusee(self):
        d = self.d
        d.good(d.act(A, "flare.fire", "distress_flare", ROOM))
        self.told()
        d.place(A)
        self.assertEqual((self.told(None, "sky")[0]["until_ms"], d.w.count(A, "distress_flare")), (0, 1), "personne n'est venu : elle revient")
        self.sound()

    def test_une_absence_retire_la_reponse(self):
        d = self.d
        qid = d.good(d.act(A, "flare.fire", "sun_flare", ROOM))
        d.good(d.act(B, "flare.answer", qid))
        self.told()
        d.place(B, "", "", out=True)
        self.assertEqual(self.told(A), [], "sortir d'un donjon n'est pas s'absenter")
        d.place(B)
        self.assertEqual(self.told(A, "flare")[0]["answers"], [])


class Stone(Case):
    def setUp(self):
        self.d = d = Desk()
        d.join(A, B, level=40, zone=DOOR)
        for who in (A, B):
            d.tell("party", who=who, party=3)
        d.good(d.act(A, "guild.create", "Les Veilleurs") if d.w.gold[A] else (True, None, ""))

    def clear(self):
        d = self.d
        for who in (A, B):
            d.good(d.fact(who, "zone", DOOR, True))
        d.agree(ROOM, B)
        rid = d.good(d.fact(A, "do", "dungeon.enter", [ROOM, False]))
        over = None
        while over is None:
            fight = d.good(d.fact(A, "fight", rid))["fight"]
            over = d.good(d.fact(A, "settle", rid, fight, True, 40.0, [A, B]))["over"]
        self.assertEqual(over, "cleared")
        return rid

    def test_premiere_victoire_annoncee_puis_gravee(self):
        d, rid = self.d, self.clear()
        cry = self.told(None, "first")
        self.assertEqual([(c["dungeon"], c["names"], c["sure"], c["guild"]) for c in cry], [(ROOM, ["Ada", "Bao"], False, "")])
        self.assertEqual([row["runs"] for kind, row in d.logs if kind == "première victoire"], [[rid]], "l'équipe sait quoi annuler")
        stone = d.good(d.ask(A, "door", ROOM))["stone"]
        self.assertEqual((stone["sure"], stone["teams"][0]["names"], stone["alone"]), (False, ["Ada", "Bao"], None))
        d.seen.clear()
        d.wait(hours=d.b.x.firsts.r["dry_h"] + .1)
        self.assertEqual([c["sure"] for c in self.told(None, "first")], [True])
        self.assertEqual(d.good(d.ask(B, "me"))["honors"], [ROOM])
        d.wait(hours=1)
        self.assertEqual(self.told(None, "first"), [], "une seule fois")
        self.sound()

    def order(self, command, *args):
        self.d.n += 1
        return self.d.did(self.d.tell("order", n=self.d.n, command=command, args=list(args)))

    def test_l_equipe_annule_une_victoire(self):
        d, rid = self.d, self.clear()
        self.assertEqual(self.order("first.annul", ROOM, "r999", "triche")[2], "Cette victoire n’est plus en attente")
        self.assertFalse(self.order("first.annul", ROOM, rid, "")[0], "il faut une raison")
        d.good(self.order("first.annul", ROOM, rid, "partie refaite par l'équipe"))
        d.seen.clear()
        d.wait(hours=d.b.x.firsts.r["dry_h"] + .1)
        self.assertEqual((self.told(None, "first"), d.b.x.firsts.stones, d.good(d.ask(A, "me"))["honors"]), ([], {}, []))
        self.assertEqual([(row["command"], row["ok"]) for kind, row in d.logs if kind == "ordre"], [("first.annul", False)] * 2 + [("first.annul", True)])

    def test_l_equipe_renomme_un_personnage(self):
        d = self.d
        self.assertEqual(self.order("hero.rename", A, "Bao")[2], "Ce nom est déjà porté, ou trop proche d’un autre.")
        self.assertEqual(self.order("hero.rename", "c:inconnue", "Orwen")[2], "Ce personnage n’existe plus.")
        d.seen.clear()
        d.good(self.order("hero.rename", A, "Orwen"))
        self.assertEqual([m["hero"]["name"] for n, m in d.seen if n == "hero"], ["Orwen"], "le Royaume le dit à la zone")
        self.assertEqual(self.told(A, "hero")[0]["name"], "Orwen")
        self.assertEqual(d.b.name(A), "Orwen")
        self.assertFalse(self.order("hero.rename", B, "Ada")[0], "l'ancien nom n'est plus à personne")
        self.assertFalse(self.order("hero.rename", B, "Orwen")[0], "le nouveau est à lui")
        d.good(self.order("hero.rename", A, "orwen"))

    def test_un_ordre_absurde_ne_fait_rien(self):
        for command, *args in (("world.grant", A, 5), ("first.annul",), ("first.annul", ROOM, "r1", 3), ("hero.rename", "bao", "Orwen"), ("hero.rename", A, None), ("", ), ("__class__", A)):
            self.assertFalse(self.order(command, *args)[0], command)
        self.d.b.stopped = "essai"
        self.assertFalse(self.order("hero.rename", A, "Orwen")[0])
        self.assertEqual((self.d.b.name(A), self.d.b.count["errors"]), ("Ada", 0))


if __name__ == "__main__":
    unittest.main()
