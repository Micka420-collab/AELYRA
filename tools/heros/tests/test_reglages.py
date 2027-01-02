"""Réglages d'apparence : chaque promesse du contrat, et chaque faute qu'on peut y mettre."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from heros import reglages  # noqa: E402

D, ECOLES = reglages.charge(), reglages.ecoles()
# Rangs déjà donnés : un personnage créé hier les porte. On en ajoute, on n'en change aucun.
RANGS_DONNES = """body height muscle weight shoulders hips neck face age head_width forehead brow_height brow_angle
brow_ridge eye_size eye_spacing eye_angle eyelid nose_length nose_width nose_bridge nose_tip nostrils cheekbones cheeks
mouth_width upper_lip lower_lip mouth_corners jaw_width jaw_angle chin_length chin_forward chin_width ears asymmetry skin
sun freckles eyes eye_left hair hair_color hair_grey brows beard scar paint paint_color cut hood cloth cord metal ear_item
neck_item belt_item""".split()


class Contrat(unittest.TestCase):
    def test_le_fichier_tient_ses_promesses(self):
        self.assertEqual(reglages.controle(D, ECOLES), [])

    def test_les_rangs_donnes_ne_bougent_pas(self):
        vus = {s["place"]: s["id"] for s in D["settings"]}
        self.assertEqual([vus[i] for i in range(1, len(RANGS_DONNES) + 1)], RANGS_DONNES)

    def test_chaque_faute_est_vue(self):
        r = {s["id"]: i for i, s in enumerate(D["settings"])}
        fautes = {
            "rang réattribué": lambda d: d["settings"][1].update(place=1),
            "rang trop grand": lambda d: d["settings"][1].update(place=63),
            "identifiant en double": lambda d: d["settings"][1].update(id="body"),
            "page inconnue": lambda d: d["settings"][1].update(page="ailleurs"),
            "plan inconnu": lambda d: d["pages"][0].update(shot="lune"),
            "plan de réglage inconnu": lambda d: d["settings"][r["ears"]].update(shot="lune"),
            "groupe oublié": lambda d: d["settings"][r["ears"]].pop("group"),
            "page sans règle": lambda d: d["pages"][0].update(follows="rien"),
            "plus de 3 % de taille": lambda d: d["settings"][r["height"]]["does"].update(max=1.1),
            "curseur à l'envers": lambda d: d["settings"][r["muscle"]]["does"].update(min=2),
            "couleur mal écrite": lambda d: d["settings"][r["skin"]]["values"][0].update(color="rose"),
            "valeur en double": lambda d: d["settings"][r["hair"]]["values"][1].update(id="none"),
            "genre inventé": lambda d: d["settings"][0].update(kind="wheel"),
            "cible inventée": lambda d: d["settings"][r["muscle"]].update(does={"magie": 1, "min": 0, "max": 1}),
            "état oublié": lambda d: d["settings"][0].pop("ready"),
            "héros manquant": lambda d: d["heroes"].pop("bow"),
            "départ impossible": lambda d: d["heroes"]["blade"]["default"].update(muscle=42),
            "départ booléen": lambda d: d["heroes"]["blade"]["default"].update(muscle=True),
            "teinte d'une autre école": lambda d: d["heroes"]["blade"]["default"].update(cloth="mousse"),
            "réglage de départ inconnu": lambda d: d["heroes"]["blade"]["default"].update(aile=1),
            "permission inventée": lambda d: d["heroes"]["blade"]["only"].update(hair=["casque"]),
            "lien vers rien": lambda d: d["settings"][r["eye_left"]].update(like="iris"),
            "lien vers un autre genre": lambda d: d["settings"][r["eye_left"]].update(like="ears"),
            "lien vers d'autres valeurs": lambda d: d["settings"][r["eye_left"]]["values"].pop(),
            "sauvegarde activée": lambda d: d["rules"].update(persistent_save=True),
        }
        for nom, casse in fautes.items():
            with self.subTest(nom):
                d = copy.deepcopy(D)
                casse(d)
                self.assertTrue(reglages.controle(d, ECOLES))

    def test_les_crans(self):
        m = next(s for s in D["settings"] if s["id"] == "muscle")
        self.assertEqual([reglages.valeur(m, c) for c in (1, 21, 41)], [-1.0, 0.0, 1.0])
        for c in (0, 42):
            with self.assertRaises(ValueError):
                reglages.valeur(m, c)

    def test_les_cinq_departs_se_distinguent(self):
        d = [tuple(sorted((k, str(v)) for k, v in reglages.depart(D, h).items())) for h in ECOLES]
        self.assertEqual(len(set(d)), 5)
        self.assertEqual({reglages.depart(D, h)["cloth"] for h in ECOLES}, {"vermillon", "ocre", "turquoise", "violet", "mousse"})


if __name__ == "__main__":
    unittest.main()
