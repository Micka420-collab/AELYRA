"""Ce que le grand livre tient de la voix : réglages, silences, signalements. Jamais un son, jamais qui a entendu qui."""
import json
import tempfile
import unittest
from pathlib import Path

from server.ledger.__main__ import Silences

from .desk import HOUR, RULES, Desk

A, B, C, D = "c:ada", "c:bao", "c:cleo", "c:dov"
LATELY = "Tu ne l’as pas entendue récemment"


def account(who):
    return "compte de " + who


class Case(unittest.TestCase):
    def desk(self, **more):
        """Douze inconnus, et Ada, qui a deux personnages."""
        d = self.d = Desk(**more)
        self.crowd = ["c:t%d" % n for n in range(12)]
        d.join(A, B, C, D, *self.crowd)
        d.known("c:ada2", account(A))
        d.w.levels["c:ada2"] = 30
        d.tell("online", who="c:ada2")
        d.seen.clear()
        return d

    def setUp(self):
        self.desk()

    def tearDown(self):
        self.assertEqual((self.d.w.audit(), self.d.b.count["errors"]), ([], 0))

    def shut(self, who):
        """La dernière chose dite au Royaume sur la voix de cette personne."""
        rows = [m for name, m in self.d.seen if name == "shut" and m["who"] == who]
        return rows[-1] if rows else None

    def told(self):
        """Ce que l'équipe vient d'apprendre : les voix signalées, et les alarmes."""
        rows = [(m["by"], m["who"], m["at_ms"], m["channel"]) for name, m in self.d.seen if name == "blame"]
        said = [m["text"] for name, m in self.d.seen if name == "alarm"]
        self.d.seen.clear()
        return rows, said

    def report(self, who, speaker=A, ago=10_000, channel="near", **more):
        return self.d.act(who, "voice.report", speaker, self.d.now - ago, channel, **more)

    def decide(self, who, hours):
        d = self.d
        d.n += 1
        return d.did(d.tell("order", n=d.n, command="voice.decide", args=[who, hours]))

    def delete(self, who):
        """Cette personne quitte le monde, puis supprime ce personnage."""
        self.d.place(who)
        name = self.d.b.roster.name(who)
        self.d.good(self.d.deed(self.d.b.roster.owner[who], "hero.delete", who, name))


class Lists(Case):
    def test_reglages_dits_au_royaume(self):
        d = self.d
        d.good(d.act(A, "voice.set", True, True))
        d.good(d.act(A, "voice.mute", B, True))
        d.good(d.act(A, "voice.block", C, True))
        want = {"who": A, "muted": [account(B)], "blocked": [account(C)], "voice": True, "foes": True, "silent_ms": 0}
        self.assertEqual(self.shut(A), want)
        d.seen.clear()
        d.tell("online", who=A)
        self.assertEqual(self.shut(A), want, "redit à chaque arrivée")
        d.good(d.act(A, "voice.set", False, True))
        self.assertEqual(self.shut(A), want | {"voice": False, "foes": False}, "fermer la voix retire aussi l’accord donné aux adversaires")
        self.assertEqual(self.shut(B), None, "la personne coupée n’en sait rien")

    def test_dit_avant_la_reponse(self):
        """Qui lit « bloqué » n'entend déjà plus l'autre."""
        d = self.d
        for command, args in (("voice.set", (True, False)), ("voice.mute", (B, True)), ("voice.block", (C, True)), ("voice.block", (C, False))):
            d.seen.clear()
            d.good(d.act(A, command, *args))
            names = [name for name, m in d.seen if name == "did" or name == "shut" and m["who"] == A]
            self.assertEqual(names, ["shut", "did"], command)

    def test_couper_et_bloquer_valent_de_compte_a_compte(self):
        d, pair, page = self.d, (A, "c:ada2"), lambda who: d.good(d.ask(who, "voice"))
        d.good(d.act(B, "voice.mute", A, True))
        self.assertEqual((self.shut(B)["muted"], page(B)["muted"]), ([account(A)], [[A, "Ada"]]), "le Royaume reçoit le compte, B ne voit que le personnage désigné")
        d.good(d.act(B, "voice.mute", "c:ada2", True))
        self.assertEqual(self.shut(B)["muted"], [account(A)], "deux personnages, un seul compte")
        d.good(d.act("c:ada2", "voice.block", C, True))
        for who in pair:
            self.assertEqual((self.shut(who)["blocked"], page(who)["blocked"]), ([account(C)], [[C, "Cleo"]]), who)
        self.assertEqual([d.game.voice.blocks(*two) for who in pair for two in ((who, C), (C, who), (who, B))], [True, True, False] * 2)
        d.good(d.act(A, "voice.block", C, False))
        self.assertEqual([self.shut(who)["blocked"] for who in pair], [[], []], "l’un défait ce que l’autre a fait")
        self.assertEqual(d.act(A, "voice.mute", "c:ada2", True), (False, None, "Personne inconnue"), "personne ne se coupe soi-même")

    def test_un_compte_encore_inconnu_est_bloque_des_qu_on_l_apprend(self):
        """Le Royaume vient de redémarrer : il connaît ce personnage, pas encore son compte."""
        d = self.d
        d.good(d.act(B, "voice.block", "c:tard", True))
        self.assertEqual(self.shut(B)["blocked"], [])
        d.known("c:tard", "")
        d.tell("online", who="c:tard")
        self.assertEqual(self.shut(B)["blocked"], [])
        d.seen.clear()
        d.known("c:tard", "a son compte")
        self.assertEqual(self.shut(B)["blocked"], ["a son compte"])
        d.seen.clear()
        d.known("c:tard", "a son compte")
        self.assertIsNone(self.shut(B), "rien de neuf, rien à redire")

    def test_le_compte_appris_rapporte_ses_propres_listes(self):
        """Le personnage est déjà dans le monde quand son jeu revient et dit son compte : ce que ce compte avait réglé vaut aussitôt."""
        d = self.d
        d.good(d.act(A, "voice.mute", B, True))
        d.known("c:ada3", "")
        d.tell("online", who="c:ada3")
        d.place("c:ada3", "orea")
        self.assertEqual(self.shut("c:ada3")["muted"], [])
        d.known("c:ada3", account(A))
        self.assertEqual(self.shut("c:ada3")["muted"], [account(B)])
        d.good(d.act("c:ada3", "voice.mute", D, True))
        self.assertEqual([self.shut(who)["muted"] for who in (A, "c:ada2", "c:ada3")], [[account(B), account(D)]] * 3)

    def test_ma_page_de_voix_ne_montre_que_moi(self):
        d = self.d
        empty = {"on": False, "foes": False, "level": RULES.voice["rules"]["new_character_level"], "muted": [], "blocked": [], "silent_ms": 0}
        self.assertEqual(d.good(d.ask(A, "voice")), empty, "coupée par défaut")
        d.good(d.act(A, "voice.set", True, False))
        d.good(d.act(A, "voice.mute", B, True))
        d.good(d.act(A, "voice.block", C, True))
        self.assertEqual(d.good(d.ask(A, "voice")), empty | {"on": True, "muted": [[B, "Bao"]], "blocked": [[C, "Cleo"]]})
        self.assertEqual([d.good(d.ask(who, "voice")) for who in (B, C)], [empty] * 2, "ni la personne coupée ni la personne bloquée ne l’apprend")
        d.good(self.decide(A, 2))
        self.assertEqual(d.good(d.ask(A, "voice"))["silent_ms"], d.now + 2 * HOUR)
        d.wait(hours=3)
        self.assertEqual(d.good(d.ask(A, "voice"))["silent_ms"], 0)


class Reports(Case):
    def test_cinq_inconnus_coupent_une_heure_et_l_equipe_l_apprend(self):
        d = self.d
        for who in self.crowd[:4]:
            self.assertEqual(self.report(who), (True, None, ""))
            self.assertEqual((self.told(), d.game.voice.silenced), (([(who, A, d.now - 10_000, "near")], []), {}))
        self.assertEqual(self.report(self.crowd[4], channel="party", key="0:cinq"), (True, None, ""), "le cinquième n’apprend pas qu’il est le cinquième")
        for who in (A, "c:ada2"):
            self.assertEqual(self.shut(who)["silent_ms"], d.now + HOUR, "tous les personnages du compte")
        order = [name for name, m in d.seen if name in ("blame", "alarm", "did")]
        self.assertEqual(order, ["blame", "alarm", "did"], "l’équipe d’abord : « c’est signalé » ne se dit pas avant que ce soit vrai")
        rows, said = self.told()
        self.assertEqual((rows, len(said)), ([(self.crowd[4], A, d.now - 10_000, "party")], 1))
        self.assertIn("Une personne doit relire", said[0])
        self.assertFalse(any(who in said[0] for who in self.crowd), "l’alarme ne dit pas qui a signalé")
        for raw in (False, True):                  # renvoyée telle quelle, ou avec un reçu que plus personne ne sait lire
            more = (d.now - 10_000, "party", "00" * 16) if raw else (d.now - 10_000, "party")
            again = d.act(self.crowd[4], "voice.report", A, *more, key="0:cinq", recall=raw)
            self.assertEqual((again, self.told()), ((True, None, ""), ([], [])), "la même demande renvoyée ne compte pas deux fois")
        self.assertEqual(d.game.voice.heard, {}, "personne ne garde la liste de qui a entendu qui")

    def test_une_guilde_ne_compte_qu_une_fois_meme_sous_ses_autres_personnages(self):
        d = self.d
        for who in self.crowd[:5]:
            main = who.replace("c:", "c:main-")
            d.known(main, account(who))
            d.game.guilds.of[main] = "g1"
            self.assertEqual(self.report(who), (True, None, ""))
        self.assertEqual((d.game.voice.silenced, self.told()[1]), ({}, []))

    def test_sans_recu_valable_rien_ne_compte(self):
        d, far = self.d, (False, None, LATELY)
        self.assertEqual(self.report(B, recall=True, key="0:faux"), far, "le Royaume n’a pas reconnu le reçu")
        self.assertEqual(self.report(B, key="0:faux"), far, "un refus ne change plus")
        self.assertEqual(self.report(B, ago=121_000), far, "deux minutes, pas plus")
        self.assertEqual(self.told(), ([], []))
        self.assertEqual(self.report(B, ago=-3_000), (True, None, ""), "l’heure du relais avance un peu sur la nôtre : ce n’est pas une fraude")
        self.told()
        for args in [(), (A,), (A, d.now), (A, d.now, "tout"), (A, d.now, None), (None, 0, "near"), (A, "hier", "near"), (A, True, "near"), (A, 1.5, "near"), (A, -1, "near"), (A, -2 ** 62, "near"),
                     ("personne", d.now, "near"), ("c:inconnue", d.now, "near"), ("", d.now, "near"), ([], d.now, "near")]:
            ok, _, why = d.act(C, "voice.report", *args)
            self.assertTrue(not ok and why and "Erreur interne" not in why, (args, why))
        self.assertEqual((d.game.voice.heard, d.game.voice.silenced, self.told()), ({}, {}, ([], [])))

    def test_une_personne_de_l_equipe_decide(self):
        d = self.d
        for who in self.crowd[:5]:
            self.report(who)
        self.told()
        self.assertEqual(self.decide(A, 0), (True, None, ""))
        self.assertEqual([name for name, _ in d.seen], ["shut", "shut", "did"], "« c’est fait » se dit quand c’est vrai")
        self.assertEqual([self.shut(who)["silent_ms"] for who in (A, "c:ada2")], [0, 0])
        self.told()
        self.assertEqual(self.report(self.crowd[5]), (True, None, ""))
        self.assertEqual((d.game.voice.silenced, self.told()[1]), ({}, []), "les signalements relus ne recoupent pas la voix qu’on vient de rendre")
        for who in self.crowd[:5]:
            self.assertEqual(self.report(who), (False, None, "Tu l’as déjà signalée"), "et les mêmes personnes ne recommencent pas")
        d.good(self.decide("c:ada2", 48))
        self.assertEqual([self.shut(who)["silent_ms"] for who in (A, "c:ada2")], [d.now + 48 * HOUR] * 2)
        for who, hours, why in ((A, 9999, "hors des limites"), (A, -1, "hors des limites"), (A, True, "mal formée"), (A, "24", "mal formée"), ("c:inconnue", 1, "n’existe plus"), ("", 1, "mal formée"), (None, 1, "mal formée")):
            ok, _, said = self.decide(who, hours)
            self.assertTrue(not ok and why in said, (who, hours, said))
        self.assertEqual(list(d.game.voice.silenced.values()), [d.w.now + 48], "rien n’a changé")
        self.assertIn(("ordre", {"command": "voice.decide", "args": ["c:ada2", 48], "ok": True, "why": ""}), d.logs, "chaque décision s’écrit")

    def test_les_signalements_s_effacent_d_eux_memes(self):
        d, v = self.d, self.d.game.voice
        for who in self.crowd[:5]:
            self.report(who)
        self.assertEqual((len(v.reports), len(v.filed), len(v.silenced), [len(rows) for rows in d.b.voices.blames.values()], len(d.b.voices.cuts)), (1, 5, 1, [5], 1))
        for _ in range(3):
            d.wait(hours=24)
        self.assertEqual((v.reports, v.filed, v.silenced, d.b.voices.blames, d.b.voices.cuts), ({}, {}, {}, {}, {}))


class Links(Case):
    """Le lien casse, le Royaume ou le grand livre redémarre : rien de ce que l'équipe doit savoir ne se perd."""

    def test_ce_que_personne_n_a_relu_se_redit_a_chaque_lien(self):
        d = self.d
        for who in self.crowd[:5]:
            self.report(who)
        self.report(self.crowd[5], speaker=B)
        rows, said = self.told()
        d.hello()
        self.assertEqual(self.told(), (rows, said))
        d.good(self.decide(A, 24))                 # relu : il n'y a plus que Bao à relire
        d.seen.clear()
        d.hello()
        self.assertEqual(self.told(), (rows[5:], []))
        d.now += 25 * HOUR                         # le lien reste coupé tout ce temps
        d.hello()
        self.assertEqual(self.told(), ([], []), "un jour plus tard, cela ne compte plus")

    def test_une_coupure_finie_ne_se_redit_plus(self):
        for who in self.crowd[:5]:
            self.report(who)
        self.told()
        self.d.wait(hours=1.01)
        self.told()
        self.d.hello()
        rows, said = self.told()
        self.assertEqual((len(rows), said), (5, []))

    def test_le_livre_ferme_coupe_et_signale_encore(self):
        """Un compte d'or faux arrête le comptoir. Il ne laisse personne sans défense."""
        d = self.d
        d.b.stopped = "essai"
        closed = (False, None, "Le comptoir est fermé un moment, pour vérification.")
        self.assertEqual([d.act(A, *x) for x in (("bank.deposit", 1), ("guild.create", "Brumes"))], [closed] * 2)
        for command, args in (("voice.set", (True, False)), ("voice.mute", (B, True)), ("voice.block", (C, True))):
            d.good(d.act(A, command, *args))
        self.assertEqual(self.shut(A), {"who": A, "muted": [account(B)], "blocked": [account(C)], "voice": True, "foes": False, "silent_ms": 0})
        d.good(self.report(B))
        d.good(self.decide(A, 5))
        self.assertEqual(self.shut("c:ada2")["silent_ms"], d.now + 5 * HOUR)
        d.n += 1
        ok, _, why = d.did(d.tell("order", n=d.n, command="hero.rename", args=[A, "Autre"]))
        self.assertEqual((ok, why), (False, "Le grand livre ne s’écrit plus : essai"))


class Gone(Case):
    """Supprimer son personnage ne fait échapper à rien : ce que les autres ont décidé vaut pour le compte."""

    def test_rester_bloque_et_coupe(self):
        d = self.d
        d.good(d.act(B, "voice.block", "c:ada2", True))
        d.good(d.act(C, "voice.mute", "c:ada2", True))
        self.delete("c:ada2")
        self.assertEqual(d.good(d.ask(B, "voice"))["blocked"], [["c:ada2", ""]], "la ligne reste, sans nom : B peut encore la retirer")
        self.assertTrue(d.game.voice.blocks(A, B) and d.game.voice.blocks(B, A))
        for _ in range(4):                         # même quand plus personne d'autre ne se souvient du personnage supprimé
            d.wait(hours=24)
        self.assertNotIn("c:ada2", d.b.roster.gone)
        d.seen.clear()
        for who in (B, C):
            d.tell("online", who=who)
        self.assertEqual((self.shut(B)["blocked"], self.shut(C)["muted"]), ([account(A)], [account(A)]))
        d.good(d.act(B, "voice.block", "c:ada2", False))
        self.assertEqual((self.shut(B)["blocked"], d.game.voice.blocks(A, B)), ([], False))
        d.good(d.act(C, "voice.mute", "c:ada2", False))
        d.wait(hours=24)
        self.assertEqual(d.b.voices.buried, {}, "plus personne ne le nomme : oublié")

    def test_ses_reglages_partent_avec_lui(self):
        d = self.d
        d.good(d.act("c:ada2", "voice.set", True, True))
        self.delete("c:ada2")
        self.assertEqual((d.game.voice.on, d.game.voice.foes), ({}, {}))
        self.assertNotIn(("shut", "c:ada2"), [(name, m.get("who")) for name, m in d.seen[-3:]])

    def test_rester_signale(self):
        d = self.d
        for who in self.crowd[:4]:
            d.good(self.report(who, speaker="c:ada2"))
        self.delete("c:ada2")
        d.good(self.report(self.crowd[4], speaker="c:ada2"))      # entendu juste avant
        self.assertEqual(self.shut(A)["silent_ms"], d.now + HOUR)
        self.assertEqual(self.report(self.crowd[4], speaker=A)[2], "Tu l’as déjà signalée", "c’est le même compte")
        d.good(self.decide("c:ada2", 24))
        self.assertEqual(self.shut(A)["silent_ms"], d.now + 24 * HOUR, "l’équipe peut encore nommer le personnage supprimé")
        self.assertEqual((d.b.voices.blames, d.b.voices.cuts), ({}, {}))

    def test_une_suppression_refusee_n_enterre_personne(self):
        d = self.d
        d.place("c:ada2")
        ok, _, why = d.deed(account(A), "hero.delete", "c:ada2", "Pas son nom")
        self.assertEqual((ok, d.b.voices.buried), (False, {}), why)


class Kept(Case):
    """Un redémarrage du grand livre ne rend pas une voix que l'équipe a coupée."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.born()

    def born(self, hours=1.0):
        kept = Silences(self.folder)
        return self.desk(hours=hours, silent=kept.rows, keep=kept.write)

    def file(self):
        return json.loads((self.folder / "books.silences").read_text("ascii"))

    def test_la_coupure_survit_et_rien_d_autre(self):
        d = self.d
        d.good(d.act(B, "voice.set", True, True))
        d.good(d.act(B, "voice.block", C, True))
        d.good(self.report(C, speaker=B))
        self.assertFalse((self.folder / "books.silences").exists(), "rien à garder, rien d’écrit")
        d.good(self.decide(A, 48))
        for who in self.crowd[:5]:
            d.good(self.report(who, speaker=B))
        until = {d.b.pseudonym(A): d.now + 48 * HOUR, d.b.pseudonym(B): d.now + HOUR}
        self.assertEqual(self.file(), until)
        raw = (self.folder / "books.silences").read_text("ascii")
        self.assertFalse([word for word in (*d.b.roster.cards, *d.b.roster.of, "Ada", "Bao") if word in raw], "ni nom, ni personnage, ni compte")
        self.assertEqual([p.stat().st_mode & 0o777 for p in self.folder.iterdir()], [0o600], "un seul fichier, lisible par le serveur seul")
        d = self.born(hours=3)                     # un autre livre, deux heures plus tard
        self.assertEqual(dict(d.game.voice.silenced), {d.b.pseudonym(A): 49.0}, "celle de Bao est finie")
        for who in (A, B):
            d.tell("online", who=who)
        self.assertEqual([self.shut(who) for who in (A, B)], [{"who": A, "muted": [], "blocked": [], "voice": False, "foes": False, "silent_ms": until[d.b.pseudonym(A)]},
                                                             {"who": B, "muted": [], "blocked": [], "voice": False, "foes": False, "silent_ms": 0}])
        d.good(self.decide(A, 0))
        self.assertEqual((self.shut(A)["silent_ms"], self.file()), (0, {}), "rendue, pour de bon")
        d.hello()
        self.assertEqual(dict(d.game.voice.silenced), {}, "même quand le lien reprend")

    def test_un_livre_qui_attend_ne_s_y_trompe_pas(self):
        """Avant que la banque lui soit confiée, un livre peut voir passer plusieurs Royaumes : l'heure se recompte à chaque fois."""
        d = self.d
        d.good(self.decide(A, 48))
        until = d.now + 48 * HOUR
        kept = Silences(self.folder)
        d = self.d = Desk(hours=2, silent=kept.rows, keep=kept.write)
        for hours in (3, 4):
            d.b.trusted, d.now = False, d.now + hours * HOUR
            d.hello()
            self.assertEqual([d.b._ms(at) for at in d.game.voice.silenced.values()], [until])

    def test_le_disque_refuse_et_la_coupure_tient(self):
        d, path = self.d, self.folder / "books.silences"
        (self.folder / "books.silences.new").mkdir()      # de quoi empêcher toute écriture
        d.good(self.decide(A, 48))
        self.assertEqual((self.shut(A)["silent_ms"], path.exists()), (d.now + 48 * HOUR, False))
        _, said = self.told()
        self.assertEqual(len(said), 1)
        self.assertIn("ne s’écrivent plus", said[0])
        d.wait(seconds=1)
        d.good(self.decide(B, 1))
        self.assertEqual(self.told(), ([], []), "l’équipe le sait déjà")
        (self.folder / "books.silences.new").rmdir()
        d.wait(seconds=1)
        self.assertEqual(len(self.file()), 2, "le disque revient, tout s’écrit")
        self.assertEqual([row["why"] for kind, row in d.logs if kind == "disque"][1:], ["les voix coupées s’écrivent de nouveau"])

    def test_un_fichier_abime_n_empeche_pas_de_demarrer(self):
        for raw in ("", "{", "[]", '{"a:1": "demain"}', '{"a:1": true}', '{"a:1": 1e999}', "\u00e9"):
            (self.folder / "books.silences").write_text(raw, "utf-8")
            kept = Silences(self.folder)
            self.assertEqual((kept.rows, bool(kept.bad)), ({}, True), raw)
            self.assertEqual((self.folder / "books.silences.bad").read_text("utf-8"), raw, "gardé à côté, pour comprendre")
        (self.folder / "books.silences").write_text('{"a:1": 5}', "ascii")
        kept = Silences(self.folder)
        self.assertEqual((kept.rows, kept.bad), ({"a:1": 5}, ""))


if __name__ == "__main__":
    unittest.main()
