"""La répétition générale : elle joue les séries comme GitHub, et voit ce que deux pull requests vertes cassent ensemble."""
from __future__ import annotations

import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

from tools.coordination import garde, repetition
from tools.coordination.fiches import RACINE
from tools.coordination.repetition import INCOMPLET, ROUGE, VERT, Inconnu, Travail

SERIE = """\
name: Prix
on:
  pull_request:
    paths: ['*.txt', .github/workflows/prix.yml]
env: { PLAFOND: 20 }
jobs:
  garde:
    name: Tout est vert
    runs-on: ubuntu-24.04
    steps: [{ run: exit 1 }]
  total:
    strategy:
      matrix:
        include:
          - { name: taxe, avec: taxe.txt }
          - { name: remise, avec: remise.txt }
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v7
      - name: Le prix tient sous le plafond
        run: |
          test $(( $(cat prix.txt) + $(cat ${{ matrix.avec }} 2>/dev/null || echo 0) )) -le "$PLAFOND"
"""


def etapes(*textes, minutes: int = 5, env: dict | None = None) -> Travail:
    return Travail("serie", "travail", {}, tuple(t if isinstance(t, dict) else {"run": t} for t in textes), env or {}, minutes)


class Chez(unittest.TestCase):
    """Chaque essai garde ses paquets et ses journaux dans son propre dossier."""

    def setUp(self):
        self.ici = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(mock.patch.object(repetition, "GARDE", self.ici / "garde"))

    def parti(self, note: str) -> bool:
        """Le programme dont le numéro est écrit là ne tourne plus."""
        etat = Path(f"/proc/{(self.ici / note).read_text().strip()}/stat")
        return not etat.exists() or etat.read_text().split(")")[1].split()[0] == "Z"


class Lecture(Chez):
    def test_les_vraies_series_savent_toutes_etre_rejouees(self):
        prevus = repetition.travaux(RACINE)
        self.assertGreater(len(prevus), 20)
        self.assertEqual(len({t.nom for t in prevus}), len(prevus), "deux travaux de même nom")
        self.assertIn(garde.NOM, (RACINE / ".github/workflows/world-validation.yml").read_text(encoding="utf-8"))
        self.assertNotIn("world-validation:garde", {t.nom for t in prevus})
        connus = dict.fromkeys(("runner.temp", "runner.os", "github.run_number", "github.workspace"), "x")
        for t in prevus:
            for e in t.etapes:
                with self.subTest(t.nom, etape=e.get("name")):
                    repetition.vrai(e.get("if", ""), t.cas, RACINE)
                    for texte in (e.get("run", ""), *(e.get("env") or {}).values(), *t.env.values()):
                        repetition.remplace(texte, t.cas, connus)

    def test_un_changement_ne_lance_que_ce_qui_le_regarde(self):
        for motifs, fichier, attendu in ((["tools/vfx/**"], "tools/vfx/a/b.py", True), (["tools/vfx/**"], "tools/vfxx/b.py", False), (["tools/*.py"], "tools/a.py", True),
                                         (["tools/*.py"], "tools/a/b.py", False), (["**", "!docs/**"], "docs/a.md", False), (["**", "!docs/**", "docs/a.md"], "docs/a.md", True)):
            self.assertEqual(repetition.touche(motifs, {fichier}), attendu, (motifs, fichier))
        noms = {t.nom for t in repetition.travaux(RACINE, {"tools/personnages/assemblage.py"})}
        self.assertIn("personnages:atelier", noms)
        self.assertNotIn("orea-tests:orea", noms)

    def test_conditions(self):
        (self.ici / "a.txt").touch()
        for condition, attendu in (("", True), ("runner.environment == 'github-hosted'", False), ("matrix.mode == 'normal'", True), ("matrix.mode != 'normal'", False), ("${{ always() && matrix.mode == 'autre' }}", False),
                                   ("hashFiles('*.txt') != ''", True), ("hashFiles('*.py') != ''", False), ("failure()", False)):
            self.assertEqual(repetition.vrai(condition, {"mode": "normal"}, self.ici), attendu, condition)

    def test_ce_qu_elle_ne_sait_pas_jouer_est_dit(self):
        for essai in (lambda: repetition.vrai("github.actor == 'x'", {}, self.ici), lambda: repetition.remplace("${{ secrets.CLE }}", {}, {}), lambda: repetition.touche(["a?.py"], {"a.py"})):
            self.assertRaises(Inconnu, essai)
        self.assertEqual(repetition.joue(etapes("echo ${{ secrets.CLE }}"), self.ici)[0], INCOMPLET)


class Etapes(Chez):
    def joue(self, *textes, **options):
        return repetition.joue(etapes(*textes, **options), self.ici)

    def test_comme_sur_github(self):
        self.assertEqual(self.joue("true", 'test "$CI$NOM" = trueici && test -d "$RUNNER_TEMP" && python -c "import sys"', env={"NOM": "ici"}), (VERT, []))
        self.assertEqual(self.joue("false\ntrue")[0], ROUGE, "une ligne qui échoue arrête l'étape")
        self.assertEqual(self.joue("false | true")[0], VERT)
        self.assertEqual(self.joue({"run": "false | true", "shell": "bash"})[0], ROUGE, "shell: bash ajoute pipefail")
        self.assertEqual(self.joue({"run": "false", "if": "matrix.mode == 'autre'"}, "true")[0], VERT, "une étape dont la condition est fausse n'est pas jouée")
        self.assertEqual(self.joue('echo "SUITE=a=b" >> "$GITHUB_ENV"', 'test "$SUITE" = a=b')[0], VERT)

    def test_aucun_secret_ne_passe_aux_essais(self):
        with mock.patch.dict(os.environ, {"GH_TOKEN": "x", "GITHUB_TOKEN": "x", "PYTHONPATH": "x", "UNE_CLE": "x", "HTTPS_PROXY": "relais"}):
            self.assertEqual(self.joue('test "${GH_TOKEN-}${GITHUB_TOKEN-}${PYTHONPATH-}${UNE_CLE-}$HTTPS_PROXY" = relais')[0], VERT)

    def test_un_rouge_montre_la_faute_et_garde_le_journal(self):
        avis, detail = self.joue("echo avant; echo 'ValueError: trop cher'; exit 3")
        self.assertEqual(avis, ROUGE)
        self.assertIn("ValueError: trop cher", detail)
        self.assertIn("avant", Path(detail[-1].removeprefix("journal : ")).read_text(encoding="utf-8"))

    def test_ce_qui_manque_ici_n_est_pas_un_rouge(self):
        avis, detail = self.joue("un-outil-absent --version")
        self.assertEqual(avis, INCOMPLET)
        self.assertIn("un-outil-absent n'est pas installé ici", detail[-1])
        self.assertEqual(self.joue("sudo apt-get install -y rien", "true")[0], INCOMPLET)
        self.assertEqual(self.joue("sudo apt-get install -y rien", "false")[0], ROUGE, "le reste du travail est joué quand même")

    def test_une_etape_sans_fin_est_arretee_avec_ses_enfants(self):
        debut = time.monotonic()
        avis, detail = self.joue(f"sleep 20 & echo $! > {self.ici}/enfant; wait", minutes=0.005)
        self.assertEqual(avis, ROUGE)
        self.assertLess(time.monotonic() - debut, 10, "un enfant oublié garde la sortie ouverte jusqu'à sa propre fin")
        self.assertIn("Trop long : arrêté.", detail)
        self.assertTrue(self.parti("enfant"))

    def test_apres_un_arret_rien_ne_se_prepare_plus(self):
        with mock.patch.object(repetition.ARRET, "is_set", return_value=True), mock.patch.object(repetition, "python", side_effect=AssertionError("préparé")):
            self.assertEqual(self.joue("true"), (INCOMPLET, ["arrêtée avant lui"]))

    def test_un_essai_saute_se_dit(self):
        """Un outil absent saute des essais sans rien casser : vert, oui, mais pas entièrement joué."""
        self.assertEqual(self.joue("echo 'OK (skipped=2)'; echo 'OK'", "echo 'OK (expected failures=1, skipped=3)' >&2"), (VERT, ["5 essais sautés ici : voir pourquoi avant de compter dessus"]))

    def test_un_rouge_du_au_voisinage_est_rejoue_seul(self):
        une_fois = etapes(f"test -e {self.ici}/vu || {{ touch {self.ici}/vu; exit 1; }}")
        with contextlib.redirect_stdout(io.StringIO()) as dit:
            self.assertEqual(repetition.verdict([une_fois], self.ici, 2), 0)
        self.assertIn("vert  serie:travail, rejoué seul", dit.getvalue())


class DeuxPullRequests(Chez):
    """La 1 monte le prix, la 2 ajoute une taxe. Chacune tient sous le plafond ; ensemble, non."""

    def setUp(self):
        super().setUp()
        self.github, self.clone = self.ici / "github", self.ici / "clone"
        signe = {f"GIT_{qui}_{quoi}": "essai@invalid" for qui in ("AUTHOR", "COMMITTER") for quoi in ("NAME", "EMAIL")}
        self.enterContext(mock.patch.dict(os.environ, {**signe, "GIT_CONFIG_GLOBAL": os.devnull}))
        self.git("init", "-q", "-b", "main", str(self.github), ou=self.ici)
        self.enregistre({"prix.txt": "10", ".github/workflows/prix.yml": SERIE, "notes.md": "rien"})
        for numero, fichiers in ((1, {"prix.txt": "20"}), (2, {"taxe.txt": "5"}), (3, {"prix.txt": "12"}), (4, {"notes.md": "mieux"})):
            self.git("checkout", "-q", "--detach", "main")
            self.enregistre(fichiers)
            self.git("update-ref", f"refs/pull/{numero}/head", "HEAD")
            self.git("update-ref", f"refs/heads/branche-{numero}", "HEAD")
        self.git("checkout", "-q", "main")
        self.git("clone", "-q", str(self.github), str(self.clone), ou=self.ici)
        self.enterContext(mock.patch.object(repetition, "RACINE", self.clone))

    def git(self, *demande, ou: Path | None = None) -> str:
        return subprocess.run(["git", *demande], cwd=ou or self.github, check=True, capture_output=True, text=True).stdout

    def enregistre(self, fichiers: dict) -> None:
        for nom, texte in fichiers.items():
            (self.github / nom).parent.mkdir(parents=True, exist_ok=True)
            (self.github / nom).write_text(texte, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "essai")

    def repete(self, *demande: str) -> tuple[int, str]:
        with contextlib.redirect_stdout(io.StringIO()) as dit:
            return repetition.main(list(demande)), dit.getvalue()

    def test_vertes_seules_rouges_ensemble(self):
        for demande, code in ((["--avec", "1"], 0), (["--avec", "2"], 0), (["--avec", "1", "2"], 1)):
            rendu, dit = self.repete(*demande)
            self.assertEqual(rendu, code, dit)
        self.assertIn("ROUGE  prix:total (taxe), rejoué seul", dit)
        self.assertIn("vert  prix:total (remise)", dit)

    def test_ton_dernier_commit_est_reuni_aussi(self):
        self.git("fetch", "-q", "origin", "refs/pull/2/head", ou=self.clone)
        self.git("checkout", "-q", "--detach", "FETCH_HEAD", ou=self.clone)
        self.assertEqual([self.repete()[0], self.repete("--avec", "1")[0]], [0, 1])

    def test_rien_ne_bouge_et_rien_ne_reste(self):
        avant = self.git("for-each-ref", "refs/heads", ou=self.clone), self.git("for-each-ref")
        self.repete("--avec", "1", "2")
        self.assertEqual((self.git("for-each-ref", "refs/heads", ou=self.clone), self.git("for-each-ref")), avant)
        self.assertEqual(len(self.git("worktree", "list", ou=self.clone).splitlines()), 1)

    def test_un_conflit_nomme_la_pull_request_et_le_fichier(self):
        with self.assertRaisesRegex(SystemExit, r"En conflit avec la PR 3 : prix\.txt"):
            self.repete("--avec", "1", "3")

    def test_le_code_d_une_copie_du_depot_n_est_jamais_execute(self):
        self.git("checkout", "-q", "--detach", "main")
        self.enregistre({"prix.txt": "1"})
        self.git("update-ref", "refs/pull/5/head", "HEAD")
        with mock.patch.object(repetition, "joue", side_effect=AssertionError("exécuté")), self.assertRaisesRegex(SystemExit, "PR 5 : sa tête n'est celle d'aucune branche"):
            self.repete("--avec", "1", "5")

    def test_ce_qu_un_travail_laisse_derriere_lui_se_dit(self):
        with mock.patch.object(repetition, "joue", side_effect=lambda t, racine: ((racine / "restes.bin").touch(), (VERT, []))[1]):
            self.assertIn("Laissé dans le dossier commun", dit := self.repete("--avec", "1")[1])
        self.assertIn("?? restes.bin", dit)
        self.assertNotIn("Laissé", self.repete("--avec", "1")[1])

    def test_arretee_elle_emporte_tout_ce_qu_elle_a_lance(self):
        self.enregistre({".github/workflows/prix.yml": SERIE + f"          sleep 60 & echo $! > {self.ici}/${{{{ matrix.name }}}}; wait\n"})
        ici = f"import runpy, sys; from pathlib import Path; from tools.coordination import fiches; fiches.RACINE = Path({str(self.clone)!r}); sys.argv = ['repetition', '--tout', '-j', '1']; runpy.run_module('tools.coordination.repetition', run_name='__main__')"
        p = subprocess.Popen([sys.executable, "-c", ici], cwd=RACINE, env={**os.environ, "TMPDIR": str(self.ici)}, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        fin = time.monotonic() + 60
        while not (self.ici / "taxe").exists() and time.monotonic() < fin:
            time.sleep(0.05)
        p.terminate()
        self.assertIn("Arrêtée", p.communicate(timeout=30)[0])
        self.assertTrue(self.parti("taxe"))
        self.assertFalse((self.ici / "remise").exists(), "le travail suivant n'a pas commencé")
        self.assertEqual(len(self.git("worktree", "list", ou=self.clone).splitlines()), 1)

    def test_rien_a_rejouer_quand_rien_ne_regarde_les_series(self):
        self.assertIn(": 0 travaux", self.repete("--avec", "4")[1])
        self.assertIn(": 2 travaux", self.repete("--avec", "4", "--tout", "--liste")[1])

    def test_ce_qui_n_est_dans_aucun_commit_est_signale(self):
        (self.clone / "oublie.txt").touch()
        self.assertIn("hors de tout commit, donc invisible pour GitHub comme pour cet essai :\n?? oublie.txt", self.repete("--liste")[1])


if __name__ == "__main__":
    unittest.main()
