"""Chaque objet du jeu a son dessin, ou quelqu'un de nommé pour le faire ; chaque dessin a son objet."""
import json
import unittest
from pathlib import Path

from tools.objets import images

DEPOT = Path(__file__).resolve().parents[3]
lit = lambda f: json.loads((DEPOT / f).read_text("utf-8"))


class Donnees(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        c.recettes = images.charge()
        c.jeu = {x["id"]: x for x in lit("design/data/items.json")["records"]}
        c.attente = {x["id"]: x for x in lit("design/objets/attente.json")["records"]}
        c.sans = [(g, i) for g in lit("design/objets/sans_modele.json")["groupes"] for i in g["ids"]]

    def test_aucun_objet_oublie(s):
        oublies = set(s.jeu) - set(s.recettes) - {i for _, i in s.sans}
        s.assertEqual(oublies, set(), "ni dessin, ni ligne dans design/objets/sans_modele.json")

    def test_la_liste_de_ce_qui_manque_est_a_jour(s):
        ids = [i for _, i in s.sans]
        s.assertEqual(len(ids), len(set(ids)), "un objet est confié deux fois")
        s.assertEqual(set(ids) & set(s.recettes), set(), "dessinés depuis : à retirer de sans_modele.json")
        s.assertEqual(set(ids) - set(s.jeu), set(), "inconnus des données du jeu")
        s.assertTrue(all(g["qui"].strip() and g["etat"].strip() for g, _ in s.sans))

    def test_l_attente_ne_double_pas_les_donnees(s):
        s.assertEqual(set(s.attente) & set(s.jeu), set(), "arrivés dans items.json : à retirer de attente.json, qui ne fait plus foi")

    def test_aucun_dessin_sans_objet(s):
        s.assertEqual(set(s.recettes) - set(s.jeu) - set(s.attente), set())


if __name__ == "__main__":
    unittest.main()
