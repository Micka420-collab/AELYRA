"""Du dossier cuit au paquet, puis du paquet à la séquence, contre le faux éditeur.

    python -m unittest tests.scenes.test_emballer
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RACINE / "tools" / "scenes"), str(Path(__file__).resolve().parent)]
import emballer  # noqa: E402
import faux_unreal  # noqa: E402
import gst  # noqa: E402
import sons  # noqa: E402

FICHE = RACINE / "design" / "scenes" / "arrivee_voile.json"
MATIERES = RACINE / "design" / "scenes" / "arrivee_matieres.json"
OS = [["root", None, [0, 0, 0]], ["pelvis", "root", [0, 0, 96.]], ["hand_r", "pelvis", [10., 20., 130.]]]


class Paquet(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.cuit, self.son = self.d / "cuit", self.d / "son"
        for s in ("gestes", "maillages", "images"):
            (self.cuit / s).mkdir(parents=True)
        self.son.mkdir()
        n = 61
        q = np.tile([0., 0, 0, 1], (n, 3, 1))
        q[:, 1, 2], q[:, 1, 3] = np.sin(np.linspace(0, .4, n)), np.cos(np.linspace(0, .4, n))
        g = gst.ecrire(self.cuit / "gestes" / "hote.gst", [o[0] for o in OS], q, {"root": np.tile([-130., 4., 0], (n, 1))})
        for nom, m in (("corps_a", "S_peau"), ("decor_mat", "S_bois")):
            (self.cuit / "maillages" / f"{nom}_0.fbx").write_bytes(nom.encode())
            (self.cuit / "maillages" / f"{nom}.json").write_text(json.dumps([{"fichier": f"maillages/{nom}_0.fbx", "octets": len(nom), "sha256": hashlib.sha256(nom.encode()).hexdigest(), "points": 4, "triangles": 2, "matieres": [m], "taille": [1, 1, 1], "mimiques": []}]), "utf-8")
        for nom in ("T_Scene_Voile", "T_Scene_Yeux"):
            (self.cuit / "images" / f"{nom}.png").write_bytes(nom.encode())
        cle = [[-13000., 400., 160., 0., 90., 35., 300.]]
        self.cuisson = {"schema_version": 1, "scene": "arrivee_voile", "ips": 30, "images": n - 1, "origine": [0, 0, 7800.], "capteur": [24.89, 10.42], "fautes": [], "maillages": {"corps_a": {"genre": "corps", "os": OS}}, "gestes": [{"id": "hote", "maillage": "corps_a", **g}],
                        "cameras": [{"id": "s01a", "de": 0, "a": n - 1, "ouverture": 4., "cles": cle * (n - 1)}], "lumieres": []}
        self.ecrire()
        silence = np.zeros((4800, 2))
        for nom in ("musique", *(f"bruits_{k}" for k in ("eau", "foule", "amarre", "lanternes", "cordages", "mains"))):
            sons.ecrire(self.son / f"arrivee_voile_{nom}.wav", silence + (.9 if nom in ("bruits_cordages", "bruits_mains") else .01))
        (self.son / "CREDITS.md").write_text("# Crédits des bruits\n", "utf-8")
        (self.son / "CREDITS-MUSIQUE.md").write_text("# Crédits de la musique\n", "utf-8")

    def ecrire(self):
        (self.cuit / "cuisson.json").write_text(json.dumps(self.cuisson), "utf-8")

    def emballer(self):
        return emballer.emballer(FICHE, MATIERES, self.cuit, self.son, self.d / "paquet")

    def test_le_paquet_se_monte(self):
        s = self.emballer()
        self.assertEqual(set(s["matieres"]), {"peau", "bois"}, "seules les matières employées partent")
        for f in [x for m in s["maillages"].values() for x in m["fichiers"]] + s["gestes"] + s["images_source"] + s["sons"]:
            self.assertEqual(emballer.empreinte(self.d / "paquet" / f["fichier"]), f["sha256"])
        self.assertTrue(all((self.d / "paquet" / f).exists() for f in ("construire_scene.py", "capturer_scene.py", "LISEZMOI.md", "CREDITS.md", "etat.json")))
        self.assertLessEqual(np.abs(sons.lire(self.d / "paquet" / "sons" / "S_Scene_arrivee_voile_gestes.wav")).max(), 10 ** (-1 / 20) + 1e-3)
        marques = {m[0]: m[1:] for m in s["marques"]}
        self.assertIn("héros à 0 s", marques)
        self.assertGreater(sum(m.startswith("héros") for m in marques), 10, "le trajet du héros est mesuré, pas seulement ses arrêts")
        b = self.construire(s, self.d / "paquet", "tout")
        self.assertEqual((b["erreurs"], b["avertissements"], b["termine"]), ([], [], True), b.get("trace"))
        self.assertLess(b["mesures"]["os_cm"], .01)

    def construire(self, s, paquet, mode):
        fbx = {Path(f["fichier"]).name: {"os": m.get("os"), "matieres": f["matieres"]} for m in s["maillages"].values() for f in m["fichiers"]}
        u = faux_unreal.monter(fbx)
        u.saved = str(self.d)
        for n in ("Musique", "Ambiance", "Effets"):
            u.ranger(u.SoundSubmix(), "/Game/Aelyra/Musique/Reglages/SMX_" + n)
        sp = importlib.util.spec_from_file_location("construire_scene", paquet / "construire_scene.py")
        m = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(m)
        return m.construire(str(paquet), mode)

    def test_orea_part_avec_ses_matieres(self):
        """Ses maillages sont à un autre fil : le paquet n'emporte que leurs places, les matières de la scène, et ce que le niveau doit cacher."""
        fiche = json.loads(FICHE.read_text("utf-8"))
        self.cuisson["titan"] = [{"nom": n, "maillage": fiche["titan"]["dossier"] + "SM_Oree_Arrivee_" + n, "matiere": m, "cles": [[0, 0, 0, 0, 0, 0, 0]]} for n, m in fiche["titan"]["pieces"].items()]
        self.ecrire()
        s = self.emballer()
        self.assertEqual({m for m in s["matieres"] if m.startswith("titan_")}, set(fiche["titan"]["pieces"].values()))
        self.assertEqual(s["cacher"], fiche["cacher"]["noms"])
        self.assertEqual(len(s["titan"]), 7)
        cou, tete = s["matieres"]["titan_cou"], s["matieres"]["titan_tete"]
        self.assertEqual(cou["sorties"], tete["sorties"])
        self.assertIn("_Cou_", cou["images"]["Couleur"])
        self.assertNotIn("comme", cou)
        prefixe = fiche["titan"]["dossier"]
        self.assertTrue(all(i.startswith(prefixe) for m in s["matieres"].values() for i in m.get("images", {}).values()), "les images viennent du dossier que la fiche nomme")

    def test_la_sonde_tient_dans_une_archive(self):
        s = self.emballer()
        s["sonde"] = [s["gestes"][0]["id"]]
        (self.d / "paquet" / "scene.json").write_text(json.dumps(s), "utf-8")
        with zipfile.ZipFile(emballer.sonder(self.d / "paquet")) as z:
            self.assertFalse([n for n in z.namelist() if n.startswith("sons/")], "la sonde n'emporte aucun son")
            z.extractall(self.d / "seule")
        b = self.construire(s, self.d / "seule", "sonde")
        self.assertEqual((b["erreurs"], b["avertissements"], b["termine"]), ([], [], True), b.get("trace"))

    def test_ce_qui_arrete_l_emballage(self):
        (self.cuit / "gestes" / "hote.gst").write_bytes(b"x")
        self.assertRaisesRegex(ValueError, "a changé", self.emballer)
        self.cuisson["fautes"] = ["Vadrille est dans le cadre à l'arrêt"]
        self.ecrire()
        self.assertRaisesRegex(ValueError, "dans le cadre", self.emballer)
        self.cuisson["fautes"] = []
        self.cuisson["maillages"]["corps_b"] = {"genre": "corps", "os": OS}
        self.ecrire()
        self.assertRaises((FileNotFoundError, ValueError), self.emballer)

    def test_un_son_compose_credite_chaque_couche(self):
        """Une acclamation faite de trois enregistrements a trois auteurs, et les trois ont droit à leur ligne."""
        d = self.d / "banque" / "foule"
        d.mkdir(parents=True)
        couche = lambda n, l="CC BY 4.0": {"titre": f"prise {n}", "auteur": f"personne {n}", "licence": l, "page": f"https://exemple.org/{n}"}
        licences = [next(iter(sons.LICENCES)), *list(sons.LICENCES)[1:2]]
        ecrire = lambda *c: (d / "catalogue.json").write_text(json.dumps({"sons": [{"fichier": "cri_01.wav", **couche(1, licences[0]), "couches": list(c)}]}), "utf-8")
        ecrire(couche(2, licences[0]), couche(3, licences[-1]), couche(2, licences[0]))
        r = sons.Banque(self.d / "banque").origines(d / "cri_01.wav")
        self.assertEqual([q[1] for q in r], ["personne 1", "personne 2", "personne 3"])
        ecrire(couche(2, licences[0]), {**couche(3), "licence": ""})
        self.assertRaisesRegex(ValueError, "licence inconnue", sons.Banque(self.d / "banque").origines, d / "cri_01.wav")
        self.assertRaisesRegex(ValueError, "licence inconnue", sons.Banque(self.d / "banque").origines, d / "jamais_vu.wav")

    def test_les_credits_partent_en_entier(self):
        t = "- « MuseScore General et Fluid (R3) GM SoundFont », MIT ; joindre l'avis de licence entier.\n"
        (self.son / "CREDITS-MUSIQUE.md").write_text("# Crédits de la musique\n\n" + t, "utf-8")
        self.emballer()
        c = (self.d / "paquet" / "CREDITS.md").read_text("utf-8")
        for m in ("# Crédits des bruits", "# Crédits de la musique", "Permission is hereby granted", "S. Christian Collins"):
            self.assertIn(m, c)
        (self.son / "CREDITS-MUSIQUE.md").write_text(t.replace("MuseScore", "Inconnue"), "utf-8")
        self.assertRaisesRegex(ValueError, "avis de licence", self.emballer)
        (self.son / "CREDITS-MUSIQUE.md").unlink()
        self.assertRaises(FileNotFoundError, self.emballer)

    def test_les_archives_rendent_tout(self):
        self.emballer()
        (self.d / "paquet" / "gros.bin").write_bytes(np.random.default_rng(1).bytes(300000))
        l = emballer.ranger(self.d / "paquet", .32)
        self.assertGreater(len(l), 1)
        self.assertTrue(all(z.stat().st_size < 330000 for z in l))
        vus = {}
        for z in l:
            with zipfile.ZipFile(z) as f:
                vus |= {n: f.read(n) for n in f.namelist()}
        self.assertEqual(vus, {f.relative_to(self.d / "paquet").as_posix(): f.read_bytes() for f in (self.d / "paquet").rglob("*") if f.is_file()})


if __name__ == "__main__":
    unittest.main()
