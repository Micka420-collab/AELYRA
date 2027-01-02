"""La voix de bout en bout : Royaume, grand livre, zone, relais, et des joueurs qui parlent et qui écoutent pour de vrai.

Chaque programme est celui qui servira en ligne, sauf l'hôte de zone, qui tourne sans Unreal, et les micros, qui sont de synthèse.
Ce qu'on vérifie est ce qu'une personne entendrait dans son casque : on y mesure le son, on ne lit pas seulement un nom affiché.
Rien n'est construit ici : voir docs/production/VOIX.md.
"""
from contextlib import suppress
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

from tests.server.rig import BIN, ROOT, free_port, name
from tests.voice.rig import MISSING, Rig, now
from tools.estate.world import Rules

RULES = Rules.load().voice["rules"]
MODES = {m["id"]: m for m in RULES["modes"]}
FULL = .127                                       # force de la voyelle une fois codée puis décodée, sans aucune baisse


def loud(mode, far, risk="safe", walls=0):
    """Volume dû à la distance, écrit une seconde fois, d'après design/data/voice.json seulement."""
    m, mult = MODES[mode], RULES["zone_mult"][risk]
    full, reach = m["full_m"] * mult, m["range_m"] * mult
    if far >= reach:
        return 0
    return (1 if far <= full else ((reach - far) / (reach - full)) ** 2) * RULES["wall_mult"] ** walls


BUILT = unittest.skipIf(MISSING, "à construire d'abord, voir docs/production/VOIX.md : " + ", ".join(MISSING))


class Bench(unittest.TestCase):
    """Un monde neuf pour chaque essai, et de quoi mesurer ce qu'on y entend."""
    zones, change = {"z1": {}}, ()

    def setUp(self):
        self.zones = dict(self.zones)
        self.rig = r = Rig(change=self.change)
        self.addCleanup(r.close)
        self.talkers = []
        r.add_ledger(program="tests.server.till", args=[20])      # la voix s'ouvre au niveau 5
        r.add_voice()
        for name, how in self.zones.items():
            r.add_zone(name, **{"beasts": 0, **how})
        r.start("realm", "livre", "voix", *self.zones)
        r.until(lambda: r.health() == "ouvert" and r.voice_page("/sante") == "ouvert\n")

    def tearDown(self):
        for t in self.talkers:
            self.assertEqual(t.close(), 0)
        for name in [n for n in ("voix", *self.zones, "livre", "realm") if n in self.rig.running]:
            self.assertEqual(self.rig.stop(name), 0, name + " ne s'arrête pas proprement : " + self.rig.log(name)[-800:])
        for z in self.zones:
            self.assertEqual(self.rig.rows(z, "défaut"), [])

    def join(self, n, at=(0, 0), hertz=None, **how):
        """Une personne entre dans le monde, à cet endroit, et ouvre sa voix. Son micro reste fermé."""
        p = self.rig.player(n)
        p.enter()
        self.walk(p, *at)
        t = p.talker = self.rig.talker(p, n, hertz=hertz or 100 + 23 * n, **how)
        self.talkers.append(t)
        return p

    def walk(self, p, x, y=0):
        p.game.walk_to(x, y, .3)
        time.sleep(.7)                            # le temps que la zone redise sa place au relais
        p.game.pump()

    def apart(self, a, b):
        a.game.pump(), b.game.pump()
        return math.hypot(a.game.state["x"] - b.game.state["x"], a.game.state["y"] - b.game.state["y"])

    def hears(self, listener, speaker, want, say):
        """Le son, dans le casque, a la force attendue, et l'écran la même."""
        s = listener.talker.fresh(.7)
        sound = s["heard"]["%g" % speaker.talker.hertz] / FULL
        self.assertAlmostEqual(sound, want, delta=.03 + .12 * want, msg="%s : le son" % say)
        row = listener.talker.speaker(speaker.who, s)
        if want > .01:
            self.assertTrue(row and row["talking"], say)
            self.assertGreater(s["voices"], 0, say)
            self.assertAlmostEqual(row["force"], want, delta=.03, msg="%s : l'affichage" % say)
        else:
            self.assertFalse(row and row["talking"], say)
        return s

    def quiet(self, listener, say, seconds=.5):
        """Rien dans le casque, et rien sur le réseau : le relais n'envoie pas ce qu'on n'a pas le droit d'entendre."""
        a = listener.talker.fresh(.6)
        b = listener.talker.fresh(seconds)
        self.assertEqual((b["power"] < .001, listener.talker.talking(b)), (True, set()), say)
        self.assertEqual(b["voices"], a["voices"], say + " : une voix ou un nom arrivent quand même")
        self.assertLessEqual(b["got"] - a["got"], 3, say + " : trop de paquets")   # un pouls, la question qui prouve l'adresse, la réponse

    def befriend(self, a, b):
        a.party("invite", b.who)
        b.hear("invited", who=a.who)
        b.party("accept", a.who)
        for p in (a, b):
            while len(p.hear("party")["members"]) < 2:
                pass
        time.sleep(.1)                            # le relais l'apprend du Royaume au même instant que le jeu


@BUILT
class Whole(Bench):
    # -- ce qu'on entend ------------------------------------------------------------------------
    def test_la_distance(self):
        a, b = self.join(1), self.join(2, (2, 0), seek=[123])
        self.quiet(b, "personne n'a appuyé")
        self.assertLessEqual(a.talker.state["sent"], 4, "micro fermé, le jeu n'envoie que son pouls")
        self.assertFalse(a.talker.state["open"])
        start = now()
        a.talker.press()
        self.hears(b, a, 1, "à deux mètres")
        first = next(s["at"] for s in b.talker.sounds if not s["mine"] and s["on"])
        print("\n      de la bouche à l'oreille : %.0f ms" % (first - start))
        self.assertLess(first - start, 150)
        for x in (5, 7.5, 10):
            self.walk(b, x)
            self.hears(b, a, loud("speech", self.apart(a, b)), "à %.1f mètres" % self.apart(a, b))
        self.walk(b, 13)
        self.quiet(b, "à treize mètres, dans un lieu sûr, une parole ne porte plus")
        self.walk(b, 1)
        self.hears(b, a, 1, "et l'on revient")
        a.talker.say("release")
        over = now()
        self.quiet(b, "touche levée")
        self.assertLess(b.talker.sounds[-1]["at"] - over, 250, "la voix traîne après la touche")
        a.talker.press(mode="whisper")
        self.walk(b, 2)
        self.hears(b, a, loud("whisper", self.apart(a, b), ), "un murmure")
        a.talker.press(mode="shout")
        a.talker.until(lambda s: s["held"] == "place" and not s["open"])
        self.quiet(b, "on ne crie pas dans un lieu sûr")

    def test_groupe_et_curieux(self):
        """Deux amis loin l'un de l'autre, et quelqu'un juste à côté du premier."""
        a, b, c = self.join(1), self.join(2, (40, 0), seek=[123, 169]), self.join(3, (1.5, 0), seek=[123])
        a.talker.press("party")
        a.talker.until(lambda s: s["held"] == "alone" and not s["open"])
        self.befriend(a, b)
        a.talker.press("party")
        self.hears(b, a, 1, "un ami à quarante mètres")
        self.assertEqual(b.talker.speaker(a.who)["channel"], "party")
        self.quiet(c, "un curieux à côté de lui")
        a.talker.press("near")
        self.hears(c, a, 1, "la même voix, dite autour de soi")
        self.quiet(b, "l'ami est trop loin pour cela")
        # Il quitte le groupe au milieu d'une phrase : elle s'arrête pour l'autre.
        a.talker.press("party")
        self.hears(b, a, 1, "de nouveau entre amis")
        start = now()
        b.party("leave", b.who)
        b.talker.until(lambda s: not b.talker.talking(s))
        self.quiet(b, "parti du groupe")
        self.assertLess(b.talker.sounds[-1]["at"] - start, 400)

    # -- se protéger ----------------------------------------------------------------------------
    def test_couper_bloquer(self):
        a, b, c = self.join(1), self.join(2, (2, 0), seek=[123]), self.join(3, (0, 2), seek=[123, 146])
        b.talker.say("seek", hertz=[123, 169])
        for verb in ("voice.mute", "voice.block"):
            a.talker.press()
            self.hears(b, a, 1, "avant " + verb)
            start = now()
            self.assertTrue(b.act(verb, a.who, True)[0])
            b.talker.until(lambda s: not b.talker.talking(s))
            self.quiet(b, verb)
            print("\n      %s : silence en %.0f ms" % (verb, b.talker.sounds[-1]["at"] - start))
            self.assertLess(b.talker.sounds[-1]["at"] - start, 400, "la phrase en cours continue")
            self.hears(c, a, 1, "les autres l'entendent toujours")
            a.talker.say("release")
            # Couper ne change rien pour l'autre ; bloquer vaut dans les deux sens.
            a.talker.say("seek", hertz=[146])
            b.talker.press()
            (self.hears(a, b, 1, "il m'entend encore") if verb == "voice.mute" else self.quiet(a, "il ne m'entend plus"))
            b.talker.say("release")
            self.assertTrue(b.act(verb, a.who, False)[0])
            time.sleep(.5)
        a.talker.press()
        self.hears(b, a, 1, "pardonné")
        b.talker.say("listen", channels=0)
        self.quiet(b, "n'entendre personne")

    def test_signaler(self):
        a, b, c = self.join(1), self.join(2, (2, 0)), self.join(3, (0, 2))
        who, never = a.who, "Tu ne l’as pas entendue récemment"
        self.assertEqual(b.act("voice.report", who, 0, "near", "00" * 16)[2], never)
        a.talker.press()
        for p in (b, c):
            p.talker.until(lambda s: p.talker.speaker(who, s))
        a.talker.say("release")
        time.sleep(.3)
        mine, other = (p.talker.speaker(who) for p in (b, c))
        proof = lambda row: (row["at_ms"], row["channel"], row["proof"])
        self.assertEqual(b.act("voice.report", who, *proof(other))[2], never, "le reçu d'une autre personne")
        self.assertEqual(b.act("voice.report", c.who, *proof(mine))[2], never, "un reçu montré pour accuser quelqu'un d'autre")
        self.assertEqual(b.act("voice.report", who, mine["at_ms"] + 60000, mine["channel"], mine["proof"])[2], never, "une heure retouchée")
        self.assertEqual(b.act("voice.report", who, *proof(mine)), (True, None, ""))
        self.assertEqual(b.act("voice.report", who, *proof(mine))[2], "Tu l’as déjà signalée")
        self.assertEqual(c.act("voice.report", who, *proof(other)), (True, None, ""))

    def decide(self, who, hours):
        """Une personne de l'équipe tranche, par la porte d'administration du Royaume."""
        said = self.rig.http("/ordre", {"command": "voice.decide", "args": [who, hours]})
        self.assertEqual(said, "fait\n")

    def test_l_equipe_decide(self):
        """Un signalement s'écrit pour l'équipe. Elle coupe cette voix autour d'elle, et un redémarrage du grand livre ne la rend pas."""
        a, b = self.join(1), self.join(2, (2, 0), seek=[123])
        a.talker.press()
        self.hears(b, a, 1, "avant la décision")
        row = b.talker.speaker(a.who)
        self.assertEqual(b.act("voice.report", a.who, row["at_ms"], row["channel"], row["proof"]), (True, None, ""))
        files = list((self.rig.dir / "data").rglob("signalements-*.jsonl"))
        lines = [json.loads(line) for f in files for line in f.read_text("utf-8").splitlines()]
        self.assertEqual([(x["by"], x["who"], x["blame"], x["heard"]) for x in lines], [(b.who, a.who, "voice", [[row["at_ms"], "near"]])])
        self.decide(a.who, 24)
        a.talker.until(lambda s: s["held"] == "silenced" and not s["open"])
        self.quiet(b, "coupée au milieu de sa phrase")
        self.befriend(a, b)
        a.talker.press("party")
        self.hears(b, a, 1, "entre amis, rien ne change")
        a.talker.say("release")
        self.rig.kill("livre")
        self.rig.start("livre")
        for n, p in ((1, a), (2, b)):
            self.assertEqual(p.hear("voiceless")["why"], "off", "les réglages sont perdus : chaque voix se ferme")
            p.talker.say("close")
            ok, _, why = p.act("voice.set", True, False)
            self.assertTrue(ok, why)
            p.talker.open(p.hear("voice"))
        a.talker.press()
        a.talker.until(lambda s: s["held"] == "silenced" and not s["open"])
        self.quiet(b, "toujours coupée après le redémarrage")
        self.decide(a.who, 0)
        a.talker.press()
        self.hears(b, a, 1, "rendue")

    def test_permis(self):
        """Avant quinze ans, sans accord d'un parent : aucune voix. Avec un accord pour les amis seulement : eux seuls."""
        a, b = self.join(1, seek=[146]), self.join(2, (2, 0), seek=[123])
        child = self.rig.player(3)
        child.enter()
        self.assertTrue(child.act("voice.set", True, False)[0])
        child.send("voice", permit=self.rig.permit(3, "aucun"))
        self.assertEqual(child.hear("voiceless")["why"], "closed")
        child.send("voice", permit=self.rig.permit(1))                       # le permis de quelqu'un d'autre
        self.assertEqual(child.hear("voiceless")["why"], "closed")
        t = self.rig.talker(hertz=169, seek=[123])
        self.talkers.append(t)
        t.open(self.rig.seat(child, 3, "party"))
        child.talker = t
        self.walk(child, 0, 2)
        a.talker.press()
        self.hears(b, a, 1, "un adulte entend")
        self.quiet(child, "la voix d'un inconnu")
        t.press()
        t.until(lambda s: s["held"] == "closed" and not s["open"])
        self.befriend(child, a)
        t.press("party")
        a.talker.say("seek", hertz=[169])
        self.hears(a, child, 1, "un ami du groupe")

    # -- quand tout va mal ------------------------------------------------------------------------
    def test_pannes(self):
        a, b = self.join(1), self.join(2, (2, 0), seek=[123])
        a.talker.press()
        self.hears(b, a, 1, "avant la panne")
        self.rig.kill("voix")
        self.quiet(b, "relais mort")
        self.rig.start("voix")
        for p in (a, b):
            p.talker.open(p.hear("voice"))                                   # une place neuve, avec une clé neuve
        self.assertFalse(a.talker.fresh(.2)["open"], "le micro ne se rouvre jamais tout seul")
        time.sleep(1)
        a.talker.press()
        self.hears(b, a, 1, "relais relancé")
        # Le serveur du jeu meurt : plus personne ne peut dire qui bloque qui, donc tout se tait.
        self.rig.kill("realm")
        self.quiet(b, "Royaume mort")
        self.rig.start("realm")
        for p in (a, b):
            p.back(self.rig)
            p.hear("playing")                                                # la voix est celle d'un personnage : il en faut un
            p.send("voice", permit=self.rig.permit(1 if p is a else 2))
            p.talker.open(p.hear("voice"))
        time.sleep(1)
        a.talker.press()
        self.hears(b, a, 1, "Royaume relancé")
        self.rig.kill("z1")
        del self.zones["z1"]
        b.talker.until(lambda s: not b.talker.talking(s))
        self.quiet(b, "zone morte : plus personne n'est nulle part")

    def test_reseau_difficile(self):
        """Cent millisecondes d'aller-retour et deux pour cent de pertes, dans les deux sens : ce que demande le GDD."""
        bad = {"delay": 50, "jitter": 5, "loss": .02}
        a, b = self.join(1, network={**bad, "seed": 1}), self.join(2, (2, 0), seek=[123], network={**bad, "seed": 2})
        start = now()
        a.talker.press()
        b.talker.until(lambda s: b.talker.talking(s))
        time.sleep(12)
        first = next(s["at"] for s in b.talker.sounds if s["on"])
        rows = [s for s in b.talker.states.copy() if s["at"] > first + 1500]
        end = rows[-1]
        weak = sum(s["heard"]["123"] < FULL * .8 for s in rows) / len(rows)
        print("\n      de la bouche à l'oreille %.0f ms ; %d tranches, %d refaites d'après la copie, %d devinées ; pertes vues %.1f %%" % (
            first - start, end["played"], end["rescued"], end["guessed"], 100 * end["lost_down"]))
        self.assertLess(first - start, 330)
        self.assertLess(weak, .03)
        self.assertLess(end["guessed"], .03 * end["played"])
        self.assertEqual(sum(not s["mine"] and not s["on"] for s in b.talker.sounds), 0, "la voix s'est coupée")

    def test_rien_ne_reste(self):
        """Le relais n'écrit rien : ni son, ni nom, ni adresse. Une panne n'écrit pas sa mémoire, et il s'arrête vite."""
        a, b = self.join(1), self.join(2, (2, 0), seek=[123])
        a.talker.press()
        self.hears(b, a, 1, "une conversation")
        pid = self.rig.running["voix"].pid
        with suppress(PermissionError):           # seul root voit ses fichiers ouverts : voir Alone
            files = {os.readlink("/proc/%d/fd/%s" % (pid, fd)) for fd in os.listdir("/proc/%d/fd" % pid)}
            self.assertEqual({f for f in files if f.startswith("/") and not f.startswith("/dev/")}, {str(self.rig.dir / "voix.log")})
        with open("/proc/%d/limits" % pid) as f:
            core = next(line for line in f if line.startswith("Max core file size")).split()
        self.assertEqual(core[4:6], ["0", "0"], "une panne écrirait la mémoire sur le disque")
        page = self.rig.voice_page("/mesures")
        self.assertIn("aelyra_voice_talking 1", page)
        start = time.monotonic()
        self.assertEqual(self.rig.stop("voix"), 0)
        self.assertLess(time.monotonic() - start, 2)
        text = self.rig.log("voix") + page
        for secret in (a.who, b.who, name(1), name(2), "compte-1", b.talker.speaker(a.who)["proof"]):
            self.assertNotIn(secret, text)


@BUILT
class Walls(Bench):
    """La même zone, avec deux murs en travers."""
    zones = {"z1": {"walls": [4, 6]}}

    def test_les_murs(self):
        a, b = self.join(1, (2, 0)), self.join(2, (3, 0), seek=[123])
        a.talker.press()
        self.hears(b, a, 1, "du même côté")
        for x, walls in ((5, 1), (8, 2)):
            self.walk(b, x)
            self.hears(b, a, loud("speech", self.apart(a, b), walls=walls), "derrière %d mur(s)" % walls)


def handed(path, uid):
    """Un secret remis comme le fait systemd (LoadCredential) : lisible par ce seul compte, par une liste d'accès."""
    path.chmod(0o400)
    everyone = 0xffffffff
    rows = ((1, 4, everyone), (2, 4, uid), (4, 0, everyone), (16, 4, everyone), (32, 0, everyone))      # moi, lui, mon groupe, masque, autres
    os.setxattr(path, "system.posix_acl_access", struct.pack("<I", 2) + b"".join(struct.pack("<HHI", *r) for r in rows))


@BUILT
class Alone(unittest.TestCase):
    """Le relais seul, sans Royaume, sous un compte ordinaire, avec la clé que lui remet systemd : comme sur sa machine."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="aelyra-seul-")
        self.addCleanup(folder.cleanup)
        self.home, self.watch = Path(folder.name), free_port()
        # Root lit tout : lancé par lui, l'essai prend un autre compte.
        self.who = {"user": 65534, "group": 65534, "extra_groups": []} if os.getuid() == 0 else {}
        shutil.copy(BIN / "aelyra-voiced", self.home)
        for name in ("voice", "zones", "estate"):
            shutil.copy(ROOT / "design" / "data" / (name + ".json"), self.home)
        self.key = self.home / "voice-voix.key"
        self.key.write_text("5a" * 32)
        (self.home / "voix.json").write_text(json.dumps({
            "realm": "127.0.0.1:%d" % free_port(), "name": "localhost", "id": "voix", "keys": ".", "design": ".",
            "listen": "127.0.0.1:0", "address": "127.0.0.1:7100", "admin": "127.0.0.1:%d" % self.watch}))
        for p in (self.home, *self.home.iterdir()):
            p.chmod(0o755)
        handed(self.key, self.who.get("user", os.getuid()))

    def run_(self, *command, wait=True, **env):
        p = subprocess.Popen(list(map(str, command)), cwd="/", stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, env={**os.environ, **env}, **self.who)
        if not wait:
            self.addCleanup(p.stderr.close)
            self.addCleanup(p.wait, 10)
            self.addCleanup(p.terminate)
            return p
        said = p.communicate(timeout=10)[1]
        return p.returncode, said

    def test_un_voisin_ne_lit_ni_sa_memoire_ni_sa_cle(self):
        """Sa mémoire contient des voix : même un programme du même compte ne la lit pas."""
        def reads(pid, what):
            code, said = self.run_(sys.executable, "-c", "import sys; open('/proc/%s/%s' % (sys.argv[1], sys.argv[2]), 'rb').read(1)", pid, what)
            self.assertTrue(code == 0 or "PermissionError" in said, said)
            return code == 0

        self.assertEqual(self.key.stat().st_mode & 0o777, 0o440, "le mode que montre une liste d'accès")
        relay = (self.home / "aelyra-voiced", self.home / "voix.json")
        code, said = self.run_(*relay)
        self.assertEqual((code, "lisible par d’autres comptes" in said), (1, True), "un droit de groupe ne vient de systemd que s'il le dit")
        plain, relay = self.run_("sleep", 60, wait=False), self.run_(*relay, wait=False, CREDENTIALS_DIRECTORY=str(self.home))
        for _ in range(100):
            try:
                urlopen("http://127.0.0.1:%d/sante" % self.watch, timeout=2)
            except HTTPError as e:
                e.close()
                self.assertEqual(e.code, 503, "sans Royaume, il se dit fermé")
                break
            except OSError:
                self.assertIsNone(relay.poll())
                time.sleep(.05)
        else:
            self.fail("il n'a pas démarré")
        self.assertTrue(reads(plain.pid, "environ"), "le témoin : un programme ordinaire du même compte se lit")
        for what in ("environ", "mem", "maps"):
            self.assertFalse(reads(relay.pid, what), what)
        relay.terminate()
        self.assertEqual(relay.wait(10), 0)
