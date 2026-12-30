"""La page d'accueil tient ses promesses.

Trois familles d'essais : la page telle qu'elle est, la même page abîmée exprès pour prouver que chaque
contrôle voit son défaut, et les lecteurs d'images sur des fichiers fabriqués ici.
"""
from __future__ import annotations

import contextlib
import copy
from datetime import datetime, timedelta, timezone
import io
import json
import os
from pathlib import Path
import re
import struct
import tempfile
import unittest
from unittest import mock
import zoneinfo

from tools.readme import __main__ as commande, faits, images
from tools.readme.page import CONTROLES, DOSSIER, LECTEURS, RACINE, SOMBRE, SOMBRE_COMPOSE, Lecteur, Page
from tools.world.ronde import Ronde


def page_du_jeu(donnees: faits.Donnees, retard: int = 0) -> Page:
    """La page du dépôt remise à jour, puis en retard d'autant sur chaque nombre qui n'a pas à être exact."""
    page = Page.lire()
    texte = faits.corrige(page, donnees)
    for n in faits.NOMBRES:
        if not n.exact and (ici := re.search(n.motif, texte)):
            texte = texte[:ici.start(1)] + n.ecrit(faits.lu(ici[1]) - retard, ici[1]) + texte[ici.end(1):]
    return Page(texte, RACINE, page.provenance)


class PageReelle(unittest.TestCase):
    """Le README du dépôt."""

    @classmethod
    def setUpClass(cls):
        cls.page = Page.lire()

    def test_page(self):
        for controle in CONTROLES:
            with self.subTest(controle.__name__):
                self.assertEqual([], controle(self.page))

    def test_faits(self):
        donnees, ronde = faits.Donnees(), Ronde.load()
        self.assertEqual([], faits.nombres(self.page, donnees), "`python -m tools.readme --corrige` remet les nombres à jour")
        self.assertEqual([], faits.citations(self.page, donnees))
        self.assertEqual([], faits.tableaux(self.page, donnees, ronde))
        self.assertEqual([], faits.rendez_vous(self.page, ronde))
        self.assertEqual([], faits.secrets(self.page, donnees, ronde))

    def test_corriger(self):
        """`--corrige` rend une page à jour, et n'y touche plus ensuite."""
        donnees = faits.Donnees()
        juste = page_du_jeu(donnees)
        self.assertEqual([], faits.nombres(juste, donnees))
        self.assertFalse([texte for _, texte in faits.retards(juste, donnees) if "la page dit" in texte])
        self.assertEqual(juste.texte, faits.corrige(juste, donnees))

    def test_la_bonne_minute_partout_sur_terre(self):
        """Des Marquises à Katmandou, un joueur qui lit une minute promise par la page trouve deux passerelles."""
        ronde, plages, pays = Ronde.load(), faits.plages(self.page), zoneinfo.available_timezones()
        if not pays:
            self.skipTest("ce système n'a pas la liste des fuseaux horaires")
        rencontres = ronde.meetings(0, 4 * 3600)
        poses = {minute for minute in range(60) if all(
            sum(m.start <= heure * 3600 + minute * 60 + s <= m.end for m in rencontres) == 2 for heure in range(4) for s in (0, 30, 59))}
        for saison in (datetime(2027, 1, 15, 12, tzinfo=timezone.utc), datetime(2027, 7, 15, 12, tzinfo=timezone.utc)):
            for nom in sorted(pays):
                decalage = int(saison.astimezone(zoneinfo.ZoneInfo(nom)).utcoffset() / timedelta(minutes=1)) % 60
                with self.subTest(nom):
                    debut, fin = plages[decalage]
                    self.assertLessEqual({(lue - decalage) % 60 for lue in range(debut, fin + 1)}, poses)

    def test_chacun_recoit_son_image(self):
        ville = self.page.images[0]
        attendu = {
            Lecteur(): "cite-jour.avif",
            Lecteur(sombre=True): "cite-nuit.avif",
            Lecteur(telephone=True): "cite-jour-telephone.avif",
            Lecteur(telephone=True, sombre=True): "cite-nuit-telephone.avif",
            Lecteur(reduit=True, sombre=True): "cite-nuit.webp",
            Lecteur(reduit=True, telephone=True): "cite-jour-telephone.webp",
            Lecteur(impose="dark"): "cite-nuit.avif",                   # système clair, GitHub sombre
            Lecteur(sombre=True, impose="light"): "cite-jour.avif",     # et l'inverse
        }
        for qui, fichier in attendu.items():
            with self.subTest(qui):
                self.assertEqual(f"{DOSSIER}/{fichier}", qui.recoit(ville))
        self.assertEqual(24, len(set(LECTEURS)))

    def test_developpeurs(self):
        """La page des développeurs garde ses liens, et tout ce que disait l'ancien README."""
        texte = (RACINE / "docs/DEVELOPPEURS.md").read_text(encoding="utf-8")
        page = Page(texte, RACINE / "docs", self.page.provenance)
        for lien, ligne in page.liens:
            chemin, _, signet = lien.partition("#")
            if not lien.startswith("https://"):
                with self.subTest(lien, ligne=ligne):
                    self.assertTrue(not chemin or (RACINE / "docs" / chemin).exists())
                    self.assertTrue(chemin or signet in page.ancres)
        for garde in ("GDD.md", "BACKLOG.md", "design/world_rules.json", "assets/README.md", "PUBLICATION.md", "GTX 1050 Ti", "PostgreSQL", "Git LFS",
                      "trois familles d'armes", "Tous droits réservés"):
            self.assertIn(garde, texte)


class PageAbimee(unittest.TestCase):
    """Chaque contrôle voit le défaut qu'il est là pour voir."""

    @classmethod
    def setUpClass(cls):
        cls.page = Page.lire()

    def abime(self, avant: str, apres: str, page: Page | None = None) -> Page:
        page = page or self.page
        self.assertIn(avant, page.texte, "l'essai doit abîmer quelque chose qui existe")
        return Page(page.texte.replace(avant, apres, 1), RACINE, page.provenance)

    def test_controles(self):
        cas = {
            Page.balises: ("<br>", "<script>alert(1)</script>"),
            Page.cibles: ("docs/readme/ronde.webp", "docs/readme/Ronde.webp"),
            Page.textes_des_images: ('alt="Un garde au visage de pierre fendue, les yeux en braise sous un casque de fer."', 'alt=""'),
            Page.cases: ('<td width="100" align="center"><img', '<td align="center"><img'),
            Page.choix: (f"(max-width: 600px) and {SOMBRE_COMPOSE}", f"(max-width: 600px) and {SOMBRE}"),
            Page.legendes: ("Image d’ambiance, pas une capture du jeu.", "Capture du jeu."),
            Page.cache: ("## Le quai\n", "Une ligne de plus.\n\n## Le quai\n"),
            Page.droits: ("<b>Tous droits réservés</b>", "<b>Licence MIT</b>"),
            Page.fichiers: ("docs/readme/objet-rib-bow.webp", "docs/readme/objet-echo-staff.webp"),
            Page.animations: (' type="image/avif" srcset="docs/readme/quai.avif"', ' srcset="docs/readme/quai.avif"'),
        }
        for controle, (avant, apres) in cas.items():
            with self.subTest(controle.__name__):
                self.assertNotEqual([], controle(self.abime(avant, apres)))

    def test_liens(self):
        for avant, apres in (('href="LICENSE"', 'href="LICENCE"'), ("](docs/DEVELOPPEURS.md)", "](docs/DEVELOPPEUR.md)"),
                             ('href="#le-quai"', 'href="#le-quay"'), ("DEVELOPPEURS.md#la-page-daccueil", "DEVELOPPEURS.md#la-page-d-accueil"),
                             ('src="docs/readme/capture-ponton.webp"', 'src="https://exemple.fr/capture-ponton.webp"')):
            with self.subTest(apres):
                self.assertNotEqual([], self.abime(avant, apres).cibles())

    def test_personnages_d_un_autre_jeu(self):
        """Ni dans le texte, ni dans le nom d'une capture."""
        for apres in ("docs/readme/capture-kwang.webp", "docs/readme/capture-yin.webp", "docs/readme/Paragon.webp"):
            with self.subTest(apres):
                self.assertEqual(1, len(self.abime("docs/readme/capture-ponton.webp", apres).droits()))

    def test_images_animees_refusees(self):
        """Sans leur image fixe, ceux qui coupent les animations en recevraient une."""
        for fixe in ("cite-jour", "quai-avant", "carte", "ronde", "lanternes"):
            avant = f'  <source media="(prefers-reduced-motion: reduce)" srcset="docs/readme/{fixe}.webp">\n'
            with self.subTest(fixe):
                self.assertNotEqual([], self.abime(avant, "").choix())

    def test_secret(self):
        for avant, apres in (("Ils étaient cinq.", "Ils étaient quatre."), ("Quatre personnes, cinq lanternes.", "Cinq personnes, cinq lanternes."),
                             ("  Un enfant. Une hotte.", "  Un enfant qui tient une lanterne, et une hotte."), ("Des gens la regardent monter.", "Les cinq personnes regardent.")):
            with self.subTest(apres):
                self.assertNotEqual([], self.abime(avant, apres).cache())

    def test_images_ecrasees(self):
        """Une image de tableau garde sa taille sur un téléphone, en Markdown comme en HTML."""
        avant = '<tr><td width="100" align="center"><img src="docs/readme/objet-rib-bow.webp" width="72" alt="Arc"></td>'
        for apres in (avant.replace("100", "72"), avant.replace("100", "20%"), avant.replace('<tr><td width="100" align="center">', "| ")):
            with self.subTest(apres):
                self.assertEqual(1, len(self.abime(avant, apres).cases()))

    def test_nombres(self):
        """Promettre plus que le jeu est refusé. En dire moins est seulement signalé, sauf pour un nombre exact."""
        donnees = faits.Donnees()
        juste = page_du_jeu(donnees)
        dits = len(faits.retards(juste, donnees))
        for n in faits.NOMBRES:
            ici = re.search(n.motif, juste.texte)
            for ecart in (1, -1):
                with self.subTest(n.motif, ecart=ecart):
                    mot = n.ecrit(faits.lu(ici[1]) + ecart, ici[1])
                    page = Page(juste.texte[:ici.start(1)] + mot + juste.texte[ici.end(1):], RACINE, self.page.provenance)
                    refuse = ecart > 0 or n.exact
                    self.assertEqual(int(refuse), len(faits.nombres(page, donnees)))
                    self.assertEqual(int(not refuse), len(faits.retards(page, donnees)) - dits)
                    self.assertEqual(juste.texte, faits.corrige(page, donnees))
        self.assertEqual(2, sum(n.exact for n in faits.NOMBRES), "les régions où l'on peut t'attaquer, et les villes qui marchent")
        for avant, apres in (("ruines**, et une pierre", "douzaines de ruines**, et une pierre"), ("## Au fait", "**12 montures**\n\n## Au fait")):
            with self.subTest(apres):
                self.assertEqual(1, len(faits.nombres(self.abime(avant, apres, juste), donnees)), "un nombre se dit une fois, sous une forme qui se compte")

    def test_paroles(self):
        donnees, ronde = faits.Donnees(), Ronde.load()
        self.assertNotEqual([], faits.citations(self.abime("Avant la musique, une question", "Avant la fête, une question"), donnees))
        self.assertNotEqual([], faits.citations(self.abime("saute deux fois plus haut", "saute trois fois plus haut"), donnees))
        self.assertNotEqual([], faits.tableaux(self.abime("Lent et massif", "Rapide et léger"), donnees, ronde))
        self.assertNotEqual([], faits.tableaux(self.abime("<b>Brise-Strate</b><br>", "<b>Brise-Strate</b> : "), donnees, ronde))
        self.assertNotEqual([], faits.tableaux(self.abime("On finit la phrase le lendemain.", "On finit la phrase."), donnees, ronde))

    def test_horloge(self):
        ronde = Ronde.load()
        for avant, apres in (("entre 1 et 10", "entre 0 et 10"), ("entre 1 et 10", "entre 1 et 12"), ("entre 31 et 40", "entre 30 et 40"),
                             ("Au Népal", "Au Tibet"), ("en quatre heures", "en trois heures"),
                             ("dix minutes et demie", "douze minutes"), ("six minutes dans le jeu", "dix minutes dans le jeu")):
            with self.subTest(apres):
                self.assertNotEqual([], faits.rendez_vous(self.abime(avant, apres), ronde))

    def test_personne_n_est_nomme(self):
        donnees, ronde = faits.Donnees(), Ronde.load()
        personnage = donnees.fiches("names")[0]["name"]
        cachee = next(t["name"] for t in donnees.fiches("titans") if t["name"] not in self.page.texte)
        for nom in (personnage, cachee):
            with self.subTest(nom):
                self.assertEqual([f"la page dévoile « {nom} »"], faits.secrets(self.abime("Des gens la regardent", f"{nom} la regarde"), donnees, ronde))
                self.assertEqual([f"la page dévoile « {nom} »"], faits.secrets(self.abime("docs/readme/carte.webp", f"docs/readme/{faits.adresse(nom)}.webp"), donnees, ronde))


class JeuQuiGrandit(unittest.TestCase):
    """Les autres missions ajoutent du contenu sans toucher à la page. Elle ne les bloque que si elle devient fausse.

    Ces essais partent d'une page à jour, et non de celle du dépôt : le retard qu'elle a pris n'y change rien.
    """
    RETARD = 0

    def setUp(self):
        self.donnees, self.ronde = faits.Donnees(), Ronde.load()
        self.page = page_du_jeu(self.donnees, self.RETARD)

    def ajoute(self, table: str, **change) -> None:
        """Une fiche de plus dans une copie des données, faite à partir de la première."""
        copie = copy.deepcopy(self.donnees[table])
        copie["records"].append({**copie["records"][0], **change})
        self.donnees._lues[table] = copie

    def test_une_recette_de_plus(self):
        for _ in range(3):
            self.ajoute("recipes", id="recipe_essai")
        self.assertEqual([], faits.controles(self.page, self.donnees))
        recettes = [r for r in faits.retards(self.page, self.donnees) if "recettes" in r[1]]
        self.assertEqual(1, len(recettes))
        self.assertIn("recettes", self.page.texte.split("\n")[recettes[0][0] - 1])
        self.assertIn(f"**{len(self.donnees.fiches('recipes'))} recettes**", faits.corrige(self.page, self.donnees))

    def test_chaque_table_peut_grandir(self):
        """Une fiche de plus dans chaque table que la page compte ou surveille."""
        for table in ("ruins", "mounts", "zones", "estate_plots", "recipes", "dungeons", "classes", "quests", "missions", "server_choices",
                      "npcs", "names", "titans"):
            self.ajoute(table, id=f"{table}_essai", name="Nom d’essai")
        self.assertEqual([], faits.controles(self.page, self.donnees))

    def test_une_region_dangereuse_de_plus(self):
        """Taire un endroit où l'on peut être attaqué serait un mensonge."""
        self.ajoute("zones", id="zone_essai", risk="opt_in_pvp")
        self.assertEqual(1, len(faits.nombres(self.page, self.donnees)))

    def test_une_classe_de_plus_ou_renommee(self):
        self.ajoute("classes", id="class_essai", name="Classe d’essai", description="Lance. Pique.")
        self.assertEqual([], faits.controles(self.page, self.donnees))
        self.assertTrue(any("Classe d’essai" in texte for _, texte in faits.retards(self.page, self.donnees)))
        self.donnees["classes"]["records"][0]["name"] = "Autre nom"
        self.assertEqual(1, len(faits.tableaux(self.page, self.donnees, self.ronde)))

    def test_un_personnage_au_nom_de_couleur(self):
        """La page parle d'un manteau ocre : un personnage nommé « Ocre » ne la rend pas fautive."""
        self.assertIn("ocre", self.page.texte)
        self.ajoute("npcs", id="npc_essai", name="Ocre")
        self.assertEqual([], faits.secrets(self.page, self.donnees, self.ronde))

    def test_la_commande_signale_sans_echouer(self):
        """Dans une PR, chaque remarque se pose sur sa ligne, et le contrôle reste vert."""
        self.ajoute("recipes", id="recipe_essai")
        retards = faits.retards(self.page, self.donnees)
        self.assertTrue(retards)
        for github, debut in (("true", "::notice file=README.md,line={},"), ("", "~ ligne {} : ")):
            sortie = io.StringIO()
            with self.subTest(debut), mock.patch.object(commande.faits, "Donnees", return_value=self.donnees), \
                    mock.patch.object(commande.Page, "lire", return_value=self.page), mock.patch("sys.argv", ["readme"]), \
                    mock.patch.dict(os.environ, {"GITHUB_ACTIONS": github}), contextlib.redirect_stdout(sortie):
                self.assertEqual(0, commande.main())
            *remarques, conclusion = sortie.getvalue().splitlines()
            self.assertEqual(len(retards), len(remarques))
            for (ligne, _), remarque in zip(retards, remarques):
                self.assertTrue(remarque.startswith(debut.format(ligne)), remarque)
            self.assertTrue(conclusion.startswith("Page d'accueil en ordre"))


class JeuDejaPlusGrand(JeuQuiGrandit):
    """Les mêmes essais quand la page a déjà du retard partout, son état normal entre deux mises à jour."""
    RETARD = 1


class Fichiers(unittest.TestCase):
    """Les lecteurs d'images, et ce que la provenance surveille."""

    def dossier(self) -> Path:
        temporaire = tempfile.TemporaryDirectory()
        self.addCleanup(temporaire.cleanup)
        copie = Path(temporaire.name)
        for source in [RACINE / "README.md", *(RACINE / DOSSIER).iterdir()]:
            cible = copie / source.relative_to(RACINE)
            cible.parent.mkdir(parents=True, exist_ok=True)
            cible.write_bytes(source.read_bytes())
        return copie

    def test_une_image_retouchee_est_vue(self):
        copie = self.dossier()
        with (copie / DOSSIER / "carte.webp").open("ab") as image:
            image.write(b"\0")
        (copie / DOSSIER / "brouillon.png").write_bytes(b"x")
        self.assertEqual(["brouillon.png n'a pas de provenance", "brouillon.png ne sert pas sur la page", "carte.webp a changé depuis sa provenance"],
                         Page.lire(copie).fichiers())

    def test_une_animation_illisible_est_vue(self):
        """Le défaut déjà rencontré : ffmpeg relit le fichier, un navigateur le refuse."""
        copie = self.dossier()
        chemin = copie / DOSSIER / "carte.avif"
        donnees = bytearray(chemin.read_bytes())
        for nom, debut, fin in list(images.boites(bytes(donnees))):
            if nom == b"av1C":
                donnees[debut:fin] = bytes(fin - debut)
        chemin.write_bytes(donnees)
        self.assertTrue(any("carte.avif" in p and "description" in p for p in Page.lire(copie).animations()))

    def test_un_quai_qui_recommence_est_vu(self):
        """S'il reprenait en boucle, la cinquième personne reviendrait."""
        copie = self.dossier()
        chemin = copie / DOSSIER / "quai.avif"
        donnees = bytearray(chemin.read_bytes())
        debut = next(d for nom, d, _ in images.boites(bytes(donnees)) if nom == b"elst")
        donnees[debut + 3] |= 1
        chemin.write_bytes(donnees)
        self.assertTrue(any("quai.avif" in p and "s'arrêter" in p for p in Page.lire(copie).animations()))

    def test_animations(self):
        dossier = RACINE / DOSSIER
        for nom, taille in (("cite-jour", (1680, 560)), ("cite-nuit-telephone", (832, 1034)), ("quai", (1680, 770)), ("carte", (1200, 960))):
            with self.subTest(nom):
                film = images.avif((dossier / f"{nom}.avif").read_bytes())
                self.assertAlmostEqual(taille[0] / taille[1], film.largeur / film.hauteur, places=2)
                self.assertGreater(len(film.durees), 60)
        quai = images.avif((dossier / "quai.avif").read_bytes())
        self.assertLess(sum(quai.durees[:-1]), 15, "la scène doit tenir dans l'attention d'un passant")
        self.assertEqual(36000, quai.durees[-1])

    def test_conteneurs_abimes(self):
        with self.assertRaises(ValueError):
            images.avif(b"RIFF")
        with self.assertRaises(ValueError):
            images.webp(b"\0" * 32)
        with self.assertRaises(ValueError):
            list(images.boites(struct.pack(">I4s", 400, b"moov")))
        with self.assertRaises(ValueError):
            list(images.boites(struct.pack(">I4s", 4, b"moov")))

    def test_webp(self):
        entete = b"RIFF\0\0\0\0WEBP"
        self.assertEqual((1200, 960), images.webp(entete + b"VP8X" + b"\0" * 8 + (1199).to_bytes(3, "little") + (959).to_bytes(3, "little")))
        self.assertEqual((160, 90), images.webp(entete + b"VP8L" + b"\0" * 5 + (159 | 89 << 14).to_bytes(4, "little")))
        self.assertEqual((832, 1034), images.webp(entete + b"VP8 " + b"\0" * 10 + struct.pack("<HH", 832, 1034)))

    def test_dessin_dangereux(self):
        dessin = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9">{}</svg>'
        for contenu in ("<title>t</title><script/>", '<title>t</title><g onload="x()"/>', '<title>t</title><image href="https://exemple.fr/pixel.png"/>',
                        '<title>t</title><g style="fill:url(https://exemple.fr)"/>', "<g/>"):
            with self.subTest(contenu):
                self.assertEqual(1, len(images.svg(dessin.format(contenu))[1]))
        self.assertEqual(((9, 9), []), images.svg(dessin.format('<title>t</title><use href="#a"/><image href="data:image/webp;base64,"/>')))

    def test_provenance(self):
        provenance = json.loads((RACINE / DOSSIER / "provenance.json").read_text(encoding="utf-8"))
        self.assertEqual(0, provenance["budget_eur"])
        self.assertEqual(len(provenance["fichiers"]), len({f["id"] for f in provenance["fichiers"].values()}))
        self.assertEqual(set(provenance["familles"]), {f["famille"] for f in provenance["fichiers"].values()})
        for nom, famille in provenance["familles"].items():
            with self.subTest(nom):
                self.assertTrue(all(famille[cle] for cle in ("nature", "origine", "licence", "outil")))
                if famille["outil"].startswith("tools/"):
                    self.assertTrue((RACINE / famille["outil"]).exists(), famille["outil"])


if __name__ == "__main__":
    unittest.main()
