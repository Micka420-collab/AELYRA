"""L'état de production : les vraies fiches tiennent, et chaque règle voit la faute qu'elle est là pour voir."""
from __future__ import annotations

from dataclasses import replace
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest import mock

from tools.coordination import fiches, garde, pages, releve
from tools.coordination.fiches import BLOQUE, EN_COURS, LIMITE, RACINE, RIEN, SANS_ESSAI, VALIDE, Mission

VERT = {"resultat": "success", "essais": 12, "sautes": 1, "commit": "0123456789ab", "date": "2026-12-30T10:00:00Z", "lien": "https://exemple.test/1"}
RELEVE = {
    "date": "2027-01-02T09:05:00Z", "main": "0123456789ab",
    "controles": {"Essais": VERT, "Cassé": {**VERT, "resultat": "failure"}},
    "branches": {"lot": {"commit": "abcdefabcdef", "avance": 2, "retard": 0},
                 "fini": {"commit": "abcdefabcdef", "avance": 0, "retard": 3},
                 "pr": {"commit": "abcdefabcdef", "avance": 2, "retard": 7, "pr": 7, "fichiers": 3, "controles": "4 sur 5", "conflit": True}},
    "sans_fiche": [9],
}
CONTROLE, RELU = {"controle": "Essais"}, {"relecture": 5, "par": "Relecture"}
MOTEUR = {"moteur": "logs/orea/Quai-Maree.json", "le": "2026-12-30"}
SAINE = Mission("m", mission="Une mission", priorite=1, responsable="Fil", etat=LIMITE, preuves=[CONTROLE], limites=["Une limite."], suite=["Une suite."], dossiers=["tools"])


class VraiesFiches(unittest.TestCase):
    def setUp(self):
        self.toutes, self.fautes = fiches.missions()
        self.releve = fiches.table("releve.json")

    def test_toutes_tiennent(self):
        self.assertEqual(self.fautes + fiches.controle(self.toutes, self.releve, fiches.table("jalon.json")), [])

    def test_rien_de_prive_dans_le_dossier(self):
        for chemin in fiches.DOSSIER.rglob("*"):
            if chemin.is_file():
                self.assertEqual(list(fiches.prives(chemin.read_text(encoding="utf-8"))), [], chemin.name)

    def test_chaque_priorite_a_des_missions(self):
        self.assertEqual({m.priorite for m in self.toutes}, set(fiches.PRIORITES))


class Regles(unittest.TestCase):
    def voit(self, morceau: str, **change):
        fautes = list(fiches.regles(replace(SAINE, **change), RELEVE))
        self.assertTrue(any(morceau in f for f in fautes), f"{change} : {fautes}")

    def passe(self, **change):
        self.assertEqual(list(fiches.regles(replace(SAINE, **change), RELEVE)), [])

    def test_une_fiche_saine_passe(self):
        self.passe()
        self.passe(etat=VALIDE, limites=[], suite=[], preuves=[CONTROLE, RELU])
        self.passe(etat=VALIDE, limites=[], suite=[], visible=True, preuves=[MOTEUR, RELU])
        self.passe(etat=SANS_ESSAI, visible=True)
        self.passe(etat=EN_COURS, preuves=[], dossiers=["pas/encore"], branche="lot")
        self.passe(etat=BLOQUE, bloque_par="Le serveur.")
        self.passe(etat=RIEN, preuves=[], dossiers=[])

    def test_etat_et_priorite_inconnus(self):
        self.voit("état inconnu", etat="Terminé")
        self.voit("priorité inconnue", priorite=7)

    def test_ce_qui_se_voit_ne_compte_que_dans_le_moteur(self):
        self.voit("sans journal du moteur", visible=True)
        self.voit("sans journal du moteur", visible=True, etat=VALIDE, limites=[], preuves=[CONTROLE, RELU])
        self.passe(visible=True, preuves=[MOTEUR])

    def test_teste_demande_un_essai(self):
        self.voit("testé, mais par quoi", preuves=[{"page": "AGENTS.md", "dit": "Règles des agents AELYRA"}])
        self.voit("aucun essai qui compte", etat=SANS_ESSAI)
        self.voit("nommer ses dossiers", etat=SANS_ESSAI, preuves=[], dossiers=[])

    def test_valide_demande_une_relecture_et_aucune_limite(self):
        self.voit("relecture de quelqu'un d'autre", etat=VALIDE, limites=[])
        self.voit("relecture de quelqu'un d'autre", etat=VALIDE, limites=[], preuves=[CONTROLE, {"relecture": 5, "par": "Fil"}])
        self.voit("limites ouvertes", etat=VALIDE, preuves=[CONTROLE, RELU])

    def test_limites_suite_et_blocage(self):
        self.voit("aucune n'est écrite", limites=[])
        self.voit("aucune prochaine action", suite=[])
        self.voit("bloque_par", etat=BLOQUE)
        self.voit("bloque_par", bloque_par="Le serveur.")

    def test_le_travail_a_une_adresse(self):
        self.voit("dire où est le travail", etat=EN_COURS)
        self.voit("déjà dans main", etat=EN_COURS, branche="fini")
        self.voit("n'est pas dans main", dossiers=["pas/encore"])
        self.voit("ni preuve ni branche", etat=RIEN)

    def test_une_preuve_est_rouverte(self):
        self.voit("est rouge", preuves=[{"controle": "Cassé"}])
        self.voit("n'a pas de passage", preuves=[{"controle": "Inventé"}])
        self.voit("ne dit pas, ou plus", preuves=[CONTROLE, {"page": "AGENTS.md", "dit": "Tout est fini."}])
        self.voit("ne dit pas, ou plus", preuves=[CONTROLE, {"page": "absente.md", "dit": "Oui."}])
        self.voit("absent ou illisible", preuves=[{"moteur": "logs/absent.json", "le": "2026-12-30"}])
        self.voit("forme inconnue", preuves=[CONTROLE, {"promis": "juré"}])
        self.voit("forme inconnue", preuves=[{**CONTROLE, "en_plus": 1}])

    def test_un_journal_qui_echoue_ne_prouve_rien(self):
        with tempfile.TemporaryDirectory() as racine:
            for journal, tient in (({"statut": "Réussi", "contrôles": ["a", "b"]}, True), ({"statut": "Échec", "contrôles": ["a"]}, False), ({"statut": "Réussi"}, False)):
                (Path(racine) / "j.json").write_text(json.dumps(journal), encoding="utf-8")
                self.assertEqual(fiches.preuve({"moteur": "j.json", "le": "2026-12-30"}, RELEVE, Path(racine))[1] == "", tient, journal)


class Fichiers(unittest.TestCase):
    def lis(self, contenu: str):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = Path(dossier) / "essai.json"
            chemin.write_text(contenu, encoding="utf-8")
            return fiches.lis(chemin)[1]

    def test_une_fiche_mal_ecrite_est_refusee(self):
        bonne = {"mission": "M", "priorite": 1, "responsable": "Fil", "etat": EN_COURS, "visible": False}
        self.assertEqual(self.lis(json.dumps(bonne)), [])
        for change, morceau in (({"etta": "x"}, "champ inconnu"), ({"visible": "oui"}, "bon type"), ({"priorite": True}, "bon type"), ({"mission": ""}, "est vide"),
                                ({"suite": [""]}, "des phrases"), ({"preuves": ["juré"]}, "objet JSON")):
            self.assertTrue(any(morceau in f for f in self.lis(json.dumps({**bonne, **change}))), change)
        del bonne["visible"]
        self.assertTrue(any("il manque" in f for f in self.lis(json.dumps(bonne))))
        self.assertTrue(any("illisible" in f for f in self.lis("{")))
        self.assertTrue(any("objet JSON" in f for f in self.lis("[]")))

    def test_un_dossier_n_a_qu_un_maitre_et_le_jalon_des_missions_reelles(self):
        deux = [SAINE, replace(SAINE, cle="n", dossiers=["tools/"])]
        self.assertTrue(any("appartient déjà à m" in f for f in fiches.controle(deux, RELEVE, {})))
        self.assertTrue(any("la mission x n'existe pas" in f for f in fiches.controle([SAINE], RELEVE, {"attendus": [{"attendu": "A", "missions": ["x"]}]})))

    def test_a_qui_est_ce_fichier(self):
        large, precis = SAINE, replace(SAINE, cle="n", dossiers=["tools/coordination"])
        self.assertEqual(fiches.qui("tools/coordination/fiches.py", [large, precis]).cle, "n")
        self.assertEqual(fiches.qui("tools/autre.py", [large, precis]).cle, "m")
        self.assertIsNone(fiches.qui("toolshed/x.py", [large, precis]))

    def test_le_prive_est_vu_et_lui_seul(self):
        cles = ["-----BEGIN OPENSSH " + "PRIVATE KEY-----", "ghp_" + "a" * 36, "mot de passe : " + "x", "192.168." + "77.7", "10.0." + "0.5", "100.100." + "1.2", "a@" + "b.fr",
                "C:\\Users\\" + "x", "/home/" + "x", "cmsg_" + "a" * 20]
        for cle in cles:
            self.assertTrue(list(fiches.prives(f"avant {cle} après")), cle)
        for sain in ("Unreal 5.9, Python 3.12, version 10.5.1", "actions/runs/53217642816", "le mot de passe se choisit à l'installation", "1 526 × 862", "127.0.0.1"):
            self.assertEqual(list(fiches.prives(sain)), [], sain)


class Releve(unittest.TestCase):
    def test_le_compte_des_essais_est_lu_dans_le_journal(self):
        journal = "\n".join((
            "2027-01-01T00:00:00Z ##[group]Run python -m unittest discover -s tests/a -t .",
            "2027-01-01T00:00:00Z \x1b[36;1mpython -m unittest discover -s tests/a -t .\x1b[0m",
            "2027-01-01T00:00:00Z \x1b[36;1mpython -m unittest tests/a/test_b.py\x1b[0m",
            "2027-01-01T00:00:01Z Ran 131 tests in 1.0s", "2027-01-01T00:00:01Z OK (skipped=3)",
            "2027-01-01T00:00:02Z Ran 1 test in 0.1s", "2027-01-01T00:00:02Z OK"))
        comptes = releve.essais(journal)
        self.assertEqual(comptes, {"tests/a": (131, 3), "tests/a/test_b.py": (1, 0)})
        self.assertEqual(releve.additionne(comptes), (131, 3))

    def test_un_journal_sans_essai(self):
        self.assertEqual(releve.additionne(releve.essais("rien")), (0, 0))

    def test_une_copie_ne_prend_pas_la_place_de_notre_branche(self):
        pr = lambda numero, depot: {"number": numero, "head": {"ref": "lot", "repo": depot and {"full_name": depot}}}
        reponses = {"branches/main": {"commit": {"sha": "0" * 64}}, "pulls?state=open&per_page=100": [pr(5, releve.DEPOT.lower()), pr(6, "intruse/AELYRA"), pr(7, None)]}
        with mock.patch.object(releve, "gh", reponses.__getitem__), mock.patch.object(releve, "controles", dict), \
                mock.patch.object(releve, "branche", lambda nom, ouvertes: ouvertes[nom]["number"]):
            lu = releve.releve({"lot"})
        self.assertEqual((lu["branches"], lu["sans_fiche"]), ({"lot": 5}, [6, 7]))

    def test_une_panne_n_est_pas_une_branche_absente(self):
        for message, attendu in ((b"gh: Branch not found (HTTP 404)", None), (b"error connecting to api.github.com", subprocess.CalledProcessError)):
            with mock.patch.object(releve, "gh", side_effect=subprocess.CalledProcessError(1, "gh", stderr=message)):
                if attendu:
                    self.assertRaises(attendu, releve.branche, "lot", {})
                else:
                    self.assertIsNone(releve.branche("lot", {}))

    def test_un_passage_annule_ne_dit_rien(self):
        passage = lambda numero, fin: {"id": numero, "conclusion": fin, "head_sha": "a" * 64, "created_at": "2027-01-01T00:00:00Z", "html_url": str(numero)}
        reponses = {"actions/workflows?per_page=100": {"workflows": [{"id": 1, "name": "Vif", "state": "active"}, {"id": 2, "name": "Éteint", "state": "disabled_manually"}]},
                    "actions/workflows/1/runs?branch=main&event=push&status=completed&per_page=20": {"workflow_runs": [passage(9, "cancelled"), passage(8, "success")]},
                    "actions/workflows/2/runs?branch=main&event=push&status=completed&per_page=20": {"workflow_runs": [passage(7, "success")]},
                    "actions/runs/8/jobs?per_page=100": {"jobs": [{"id": 80, "conclusion": "success"}, {"id": 81, "conclusion": "skipped"}]}, "actions/jobs/80/logs": "rien"}
        with mock.patch.object(releve, "gh", reponses.__getitem__):
            self.assertEqual({nom: c["lien"] for nom, c in releve.controles().items()}, {"Vif": "8"})


def passage(serie, evenement="pull_request", conclusion="success", numero=1, essai=1):
    return {"path": f".github/workflows/{serie}.yml", "name": serie, "event": evenement, "run_number": numero, "run_attempt": essai,
            "status": "completed" if conclusion else "in_progress", "conclusion": conclusion, "html_url": "lien"}


class Garde(unittest.TestCase):
    ICI, ATTENDUES = ".github/workflows/monde.yml", {".github/workflows/combat.yml", ".github/workflows/zone.yml"}
    VERTS = [passage("combat"), passage("combat", "push"), passage("zone"), passage("zone", "push"), passage("vfx", conclusion="skipped")]

    def couleur(self, *passages):
        return garde.verdict(list(passages), self.ICI, self.ATTENDUES)[0]

    def test_les_series_lancees_pour_toute_pull_request(self):
        for texte, attendu in {
            "on:\n  push:\n  pull_request:\npermissions:\n  contents: read\n": True,
            "on:\n  pull_request:\n    types: [opened, synchronize]\njobs:\n": True,
            "on: [push, pull_request]\njobs:\n": True,
            "'on':\n  pull_request:\n  push:\n    paths: ['a/**']\njobs:\n": True,
            "on:\n  push:\n  pull_request:\n    # seulement ces dossiers\n\n    paths:\n      - a/**\njobs:\n": False,
            "on:\n  pull_request:\n    paths-ignore: ['a/**']\njobs:\n": False,
            "\"on\":\n  pull_request:\n    paths: ['a/**']\njobs:\n": False,
            "on:\n  pull_request:\n    branches: [main]\njobs:\n": False,
            "on:\n  push:\njobs:\n  pull_request:\n": False,
            "on: push\njobs:\n": False,
        }.items():
            with self.subTest(texte):
                self.assertEqual(garde.sans_filtre(texte), attendu)
        ici, autres = garde.series()
        self.assertLessEqual({".github/workflows/combat-validation.yml", ".github/workflows/zone-validation.yml"}, autres)
        self.assertFalse({ici, ".github/workflows/coordination.yml"} & autres)

    def test_il_vient_apres_tous_les_travaux_de_sa_serie(self):
        texte = (RACINE / garde.series()[0]).read_text(encoding="utf-8")
        travaux = re.findall(r"^  ([\w-]+):$", texte[texte.index("\njobs:\n"):], re.M)
        lui = texte[texte.index(f"\n  {travaux[-1]}:\n"):]
        self.assertIn(f"\n    name: {garde.NOM}\n", lui)
        self.assertIn(f"\n    needs: [{', '.join(travaux[:-1])}]\n", lui)
        self.assertIn("\n    if: ${{ always() && github.event_name == 'pull_request' }}\n", lui)     # annulé, il serait sauté, et GitHub compte sauté comme réussi

    def test_vert_seulement_si_tout_est_vert(self):
        self.assertEqual(self.couleur(*self.VERTS), "vert")
        for i, bon in enumerate(self.VERTS):
            for conclusion in ("failure", "cancelled", "timed_out", "startup_failure", "action_required"):
                with self.subTest(bon["name"], conclusion=conclusion):
                    self.assertEqual(self.couleur(*self.VERTS[:i], {**bon, "conclusion": conclusion}, *self.VERTS[i + 1:]), "rouge")

    def test_attend_ce_qui_manque(self):
        self.assertEqual(self.couleur(*self.VERTS[:-1], passage("vfx", conclusion=None)), "attente")
        self.assertEqual(self.couleur(passage("combat"), passage("zone", "push")), "attente")       # zone n'a pas tourné avec main
        self.assertEqual(self.couleur(), "attente")
        self.assertEqual(self.couleur(passage("combat", conclusion="failure"), passage("zone", conclusion=None)), "rouge")

    def test_relance_un_passage_remplace_le_precedent(self):
        casse = passage("zone", conclusion="failure", numero=7)
        self.assertEqual(self.couleur(*self.VERTS[:2], passage("zone", numero=7, essai=2), casse), "vert")
        self.assertEqual(self.couleur(*self.VERTS[:2], passage("zone", numero=6, essai=9), casse), "rouge")

    def test_ne_s_attend_pas_lui_meme_et_ignore_les_autres_lancements(self):
        self.assertEqual(self.couleur(*self.VERTS, passage("monde", conclusion=None), passage("nuit", "schedule", "failure")), "vert")
        self.assertEqual(self.couleur(*self.VERTS, passage("monde", "push", "failure")), "rouge")

    def test_le_code_de_sortie_dit_la_couleur(self):
        commit = "a" * 64
        for suite, reponse, code in (([commit], "vert", 0), ([commit, "success", "skipped"], "vert", 0), ([commit], "rouge", 1),
                                     ([commit, "success", "failure"], "vert", 1), ([commit, "cancelled"], "vert", 1),
                                     ([], "vert", 2), (["main"], "vert", 2), ([commit + "; echo"], "vert", 2)):
            with self.subTest(suite=suite, reponse=reponse), mock.patch.object(garde.sys, "argv", ["garde", *suite]), \
                    mock.patch.object(garde, "surveille", return_value=(reponse, ["ligne"])), mock.patch("builtins.print"):
                self.assertEqual(garde.main(), code)

    def test_la_patience_a_une_fin(self):
        en_cours = {"workflow_runs": [passage("combat", conclusion=None)]}
        for reponses, patience, attendu in (([en_cours] * 3, 2, "rouge"), ([en_cours, {"workflow_runs": self.VERTS}], 9, "vert"),
                                            ([subprocess.TimeoutExpired("gh", 1), {"workflow_runs": self.VERTS}], 9, "vert"),
                                            ([subprocess.TimeoutExpired("gh", 1)] * 3, 2, "rouge")):
            with self.subTest(attendu), mock.patch.object(garde, "gh", side_effect=reponses), mock.patch.object(garde.time, "sleep"), \
                    mock.patch.object(garde.time, "monotonic", side_effect=range(20)), mock.patch("builtins.print"):
                self.assertEqual(garde.surveille("a" * 64, self.ICI, self.ATTENDUES, patience)[0], attendu)

    def test_la_regle_de_main_exige_ce_controle_sans_exception(self):
        regle = json.loads((fiches.DOSSIER / "protection-main.json").read_text(encoding="utf-8"))
        regles = {r["type"]: r.get("parameters") for r in regle["rules"]}
        self.assertEqual([c["context"] for c in regles["required_status_checks"]["required_status_checks"]], [garde.NOM])
        self.assertLessEqual({"deletion", "non_fast_forward"}, set(regles))
        self.assertEqual((regle["enforcement"], regle["bypass_actors"], regle["conditions"]["ref_name"]["include"]), ("active", [], ["~DEFAULT_BRANCH"]))


class Pages(unittest.TestCase):
    def test_un_attendu_vaut_sa_mission_la_plus_en_retard(self):
        toutes = [SAINE, replace(SAINE, cle="n", mission="L'autre", etat=EN_COURS, branche="pr", suite=["Finir."])]
        page = pages.etat(toutes, RELEVE, {"titre": "Jalon", "attendus": [{"attendu": "Le quai", "missions": ["m", "n"]}]})
        self.assertIn(f"| Le quai | {EN_COURS} | L'autre | Finir. |", page)
        self.assertIn("1 série de contrôles sur 2 au vert", page)

    def test_le_registre_dit_ou_est_le_travail(self):
        self.assertIn("[PR 9](", pages.registre([SAINE], RELEVE, {}))
        self.assertIn("2 commits d'avance, sans pull request", pages.registre([replace(SAINE, branche="lot")], RELEVE, {}))
        self.assertIn("contrôles 4 sur 5, 7 commits de retard sur main, **en conflit avec main**", pages.registre([replace(SAINE, branche="pr")], RELEVE, {}))

    def test_une_page_en_retard_se_dit(self):
        ecrit = lambda m: pages.pages([m], RELEVE, {"titre": "Jalon", "attendus": []}, {})
        with tempfile.TemporaryDirectory() as dossier:
            self.assertIn("PROJECT_STATE.md", pages.en_retard(ecrit(SAINE), Path(dossier)))
            pages.ecris(ecrit(SAINE), Path(dossier))
            self.assertEqual(pages.en_retard(ecrit(SAINE), Path(dossier)), [])
            self.assertEqual(pages.en_retard(ecrit(replace(SAINE, limites=["Une autre."])), Path(dossier)), ["KNOWN_ISSUES.md"])

    def test_les_liens_des_pages_menent_quelque_part(self):
        for page in fiches.DOSSIER.glob("*.md"):
            for cible in re.findall(r"\]\((?!https?:)([^)#]+)\)", page.read_text(encoding="utf-8")):
                self.assertTrue((page.parent / cible).exists(), f"{page.name} : {cible}")


if __name__ == "__main__":
    unittest.main()
