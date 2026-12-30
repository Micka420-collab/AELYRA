"""La page d'accueil tient ses promesses.

Trois familles d'essais : la page telle qu'elle est, la même page abîmée exprès pour prouver que chaque
contrôle voit son défaut, et les lecteurs d'images sur des fichiers fabriqués ici.
"""
from __future__ import annotations

import json
from pathlib import Path
import struct
import tempfile
import unittest

from tools.readme import faits, images
from tools.readme.page import CONTROLES, DOSSIER, LECTEURS, RACINE, SOMBRE, SOMBRE_COMPOSE, Lecteur, Page
from tools.world.ronde import Ronde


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

    def test_corriger_une_page_juste_ne_change_rien(self):
        self.assertEqual(self.page.texte, faits.corrige(self.page, faits.Donnees()))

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

    def abime(self, avant: str, apres: str, fois: int = 1) -> Page:
        self.assertIn(avant, self.page.texte, "l'essai doit abîmer quelque chose qui existe")
        return Page(self.page.texte.replace(avant, apres, fois), RACINE, self.page.provenance)

    def test_controles(self):
        cas = {
            Page.balises: ("<br>", "<script>alert(1)</script>"),
            Page.cibles: ("docs/readme/ronde.webp", "docs/readme/Ronde.webp"),
            Page.textes_des_images: ('alt="Un garde au visage de pierre fendue, les yeux en braise sous un casque de fer."', 'alt=""'),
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
                             ('src="docs/readme/capture-etal.webp"', 'src="https://exemple.fr/capture-etal.webp"')):
            with self.subTest(apres):
                self.assertNotEqual([], self.abime(avant, apres).cibles())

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

    def test_nombres(self):
        """Un nombre faux est vu, et `--corrige` remet le bon."""
        donnees = faits.Donnees()
        for avant, apres in (("**36 ruines**", "**40 ruines**"), ("Onze te laissent", "Douze te laissent"), ("## Quatre villes marchent", "## Cinq villes marchent"),
                             ("**21 robes", "**96 robes"), ("93 missions", "120 missions"), ("que dans trois", "que dans deux")):
            with self.subTest(apres):
                page = self.abime(avant, apres)
                self.assertEqual(1, len(faits.nombres(page, donnees)))
                self.assertEqual(self.page.texte, faits.corrige(page, donnees))

    def test_paroles(self):
        donnees, ronde = faits.Donnees(), Ronde.load()
        self.assertNotEqual([], faits.citations(self.abime("Avant la musique, une question", "Avant la fête, une question"), donnees))
        self.assertNotEqual([], faits.citations(self.abime("saute deux fois plus haut", "saute trois fois plus haut"), donnees))
        self.assertNotEqual([], faits.tableaux(self.abime("Lent et massif", "Rapide et léger"), donnees, ronde))
        self.assertNotEqual([], faits.tableaux(self.abime("On finit la phrase le lendemain.", "On finit la phrase."), donnees, ronde))

    def test_horloge(self):
        ronde = Ronde.load()
        for avant, apres in (("entre 1 et 10", "entre 0 et 10"), ("entre 1 et 10", "entre 1 et 12"), ("en quatre heures", "en trois heures"),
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
