import copy
import random
import re
import unittest
from pathlib import Path

from tests.interface import parite
from tools.estate.game import COMMANDS
from tools.interface import fiche, reglages
from tools.interface.essais import reglages as essai

ROOT = Path(__file__).resolve().parents[2]
CODE = (ROOT / "native/interface/settings.cpp").read_text("utf-8")
HEAD = (ROOT / "native/interface/settings.h").read_text("utf-8")


class Reglages(unittest.TestCase):
    def setUp(self):
        self.table = reglages.load()

    def test_wrong_tables_are_refused(self):
        def row(t, key):
            return next(r for r in t["reglages"] if r["cle"] == key)

        def action(t, key):
            return next(a for a in t["actions"] if a["id"] == key)
        broken = {
            "version": lambda t: t.update(schema_version=2),
            "clé en double": lambda t: row(t, "ombres").update(cle="effets"),
            "valeur de départ": lambda t: row(t, "taille_texte").update(defaut="90"),
            "réglette hors de ses pas": lambda t: row(t, "echelle").update(defaut="101"),
            "groupe": lambda t: row(t, "ombres").update(groupe="rien"),
            "seule valeur sans raison": lambda t: row(t, "langue").pop("seul"),
            "dépendance": lambda t: row(t, "resolution")["depend"].update(cle="rien"),
            "touche donnée deux fois": lambda t: action(t, "carte").update(touche="J"),
            "touche inconnue": lambda t: action(t, "carte").update(touche="Ñ"),
            "bouton sur un stick": lambda t: action(t, "avancer").update(bouton="Gamepad_DPad_Up"),
            "Échap": lambda t: t["touches"]["clavier"].update(Escape="Échap"),
            "signe d'un AZERTY sans chiffre": lambda t: t["touches"]["azerty"].update(Ampersand="Onze"),
            "signe d'un AZERTY déjà nommé": lambda t: t["touches"]["azerty"].update(A="One"),
            "personnage": lambda t: t["exemple"].update(personnage="personne"),
        }
        for name, change in broken.items():
            t = copy.deepcopy(self.table)
            change(t)
            with self.subTest(name), self.assertRaises(reglages.TableError):
                reglages.check(t)

    def test_the_page_follows_the_same_rules(self):
        """Demandes au hasard, possibles ou non, sur les deux machines : même raison, mêmes valeurs en vigueur et gardées."""
        t, dice = self.table, random.Random(3)
        keys = {k: sorted(reglages.keys(t, k)) for k in ("touche", "bouton")}
        wild = ["", "5", "oui", "101", "007", "1920x1080", "800x600", "K", "Gamepad_LeftTrigger", "Gamepad_LeftTrigger+Gamepad_DPad_Up", "Escape"]

        def one():
            if dice.random() < 0.45:
                a, kind = dice.choice(t["actions"]), dice.choice(("touche", "bouton"))
                key, good = f"{kind}.{a['id']}", keys[kind]
            else:
                r = dice.choice([*t["reglages"], t["profil"]])
                key, good = r["cle"], essai.SCREENS if r.get("valeurs") == "machine" else list("01234") if r is t["profil"] else reglages.choices(t, r)
            if dice.random() < 0.04:
                key = dice.choice(("rien", "touche.rien", "autre.sauter"))
            return [dice.choice(("regler", "regler", "essayer")), key, dice.choice(wild if dice.random() < 0.3 else good)]
        operations = [one() for _ in range(1500)]
        host, refused = reglages.Hote(t, essai.machine("reference")), 0
        for step, ((verb, key, value), got) in enumerate(zip(operations, parite.replay("reglages", operations), strict=True)):
            reason = None                                      # une demande acceptée se voit à l'écran, sans message
            try:
                host.do(verb, key, value)
            except reglages.Refus as e:
                reason, refused = str(e), refused + 1
            self.assertEqual(reason, got["raison"], f"étape {step} : {verb} {key} {value}")
            self.assertEqual({"en_vigueur": host.live, "garde": host.kept}, got["etat"], f"étape {step} : {verb} {key} {value}")
        self.assertGreater(refused, 200)
        self.assertLess(refused, 700)

    def test_a_small_machine_starts_with_what_it_can_do(self):
        machine = essai.machine("modeste")
        values = reglages.defaults(self.table, machine)
        host = reglages.Hote(self.table, machine)
        for key, value in values.items():
            if value:                                          # vide : une action sans touche, ou commandée par le stick
                host.do("regler", key, value)
        with self.assertRaises(reglages.Refus):
            host.do("regler", "eclairage", "4")

    def test_a_closed_setting_keeps_its_first_value(self):
        """Fermé par le jeu, avec sa raison : il ne change pas, et une valeur gardée d'avant ne revient pas."""
        machine = essai.machine("reference")
        why = "Pas encore possible dans cette version du jeu : raison d’essai."
        machine["impossible"] = {**machine.get("impossible", {}), "son_musique": {"": why}, "touche.carte": {"": why}}
        host = reglages.Hote(self.table, machine, {"son_musique": "10", "touche.carte": "K", "contraste": "oui", "echelle": "101", "rien": "1"})
        self.assertEqual(host.live, {**reglages.defaults(self.table, machine), "contraste": "oui"})
        for key, value in (("son_musique", "20"), ("touche.carte", "K")):
            with self.assertRaises(reglages.Refus) as got:
                host.do("regler", key, value)
            self.assertEqual(str(got.exception), why)

    def test_nothing_goes_to_the_server(self):
        verbs = set(re.findall(r'ask\("([^"]+)"', CODE))
        self.assertEqual(verbs, {"regler", "essayer", "capturer"})
        self.assertFalse(verbs & set(COMMANDS))

    def test_profiles_promise_no_frame_rate(self):
        """Aucun profil n'a été mesuré : rien ne doit annoncer un nombre d'images par seconde."""
        t = self.table
        words = [n["texte"] for n in t["niveaux"]] + [p for r in t["reglages"] for p in r.get("precisions", {}).values()] + [r["aide"] for r in t["reglages"] if r["cle"] != "images_max"]
        for text in words:
            self.assertNotRegex(text.lower(), r"\d+\s*(images|fps|i/s)|fluide|garanti", text)

    def test_short_texts_hold_in_their_card(self):
        """Deux lignes au plus dans une carte, même en très grand texte : environ 42 signes par ligne."""
        t = self.table
        groups = {g["id"] for g in t["groupes"] if g["onglet"] not in ("image", "commandes")}
        for text in [n["texte"] for n in t["niveaux"]] + [r["aide"] for r in t["reglages"] if r["groupe"] in groups]:
            self.assertLessEqual(len(text), 84, text)

    def test_the_subtitle_sample_is_a_real_line(self):
        sample = self.table["exemple"]
        lines = "".join(p.read_text("utf-8") for p in (ROOT / "design/data/quest_scripts").rglob("*.json"))
        self.assertIn(sample["texte"], lines)

    def test_sliders_stay_on_their_bar(self):
        """La course écrite dans le C++ garde le losange dans la largeur de la fiche."""
        widths = {w.get("name"): w["slot"]["w"] for w, _ in fiche.walk(fiche.load("reglages")["root"]) if w.get("slider")}
        for bar, name in (("EcranBarre_00", "kRowRun"), ("OptionGBarre_00", "kCardRun"), ("OptionDBarre_00", "kCardRun")):
            self.assertEqual(int(re.search(rf"{name} = (\d+)", HEAD)[1]), widths[bar] - 24, bar)


if __name__ == "__main__":
    unittest.main()
