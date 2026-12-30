"""La page d'accueil vue par une machine : liens, images, thèmes, commentaire caché, provenance.

Chaque contrôle rend la liste de ce qui ne va pas, en clair. `python -m tools.readme` les lance tous.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
from html.parser import HTMLParser
import itertools
import json
from pathlib import Path
import re
from urllib.parse import unquote

from . import images

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = "docs/readme"

# Ce que GitHub garde dans un README, réduit à ce dont la page a besoin.
BALISES = {
    "p": {"align"}, "h1": {"align"}, "a": {"href"}, "b": set(), "br": set(), "sub": set(),
    "picture": set(), "source": {"media", "type", "srcset"}, "img": {"src", "width", "alt"},
    "details": {"name"}, "summary": set(),
    "table": set(), "tr": set(), "th": {"align", "scope"}, "td": {"align", "width"},
}
MOUVEMENT, TELEPHONE = "(prefers-reduced-motion: reduce)", "(max-width: 600px)"
# GitHub réécrit la première forme quand le lecteur impose un thème. Il ne voit pas la seconde.
SOMBRE, SOMBRE_COMPOSE = "(prefers-color-scheme: dark)", "(prefers-color-scheme:dark)"

POIDS_FICHIER = 1_300_000
POIDS_PAGE = {"ordinateur": 4_200_000, "téléphone": 2_400_000}
LIGNE_CACHEE = 40       # un téléphone montre environ 42 signes de source par ligne
MARGE_CASE = 28         # ce que GitHub ajoute autour du contenu d'une case de tableau : marges et bordure


@dataclass(frozen=True)
class Image:
    src: str
    alt: str | None
    ligne: int
    fin: int                                        # position dans le texte, juste après la balise
    sources: tuple[dict[str, str], ...] = ()
    largeur: str = ""                               # telle qu'elle est écrite : « 72 » ou « 100% »
    case: str | None = None                         # largeur écrite sur la case de tableau qui la contient

    def fichiers(self) -> list[str]:
        return [s["srcset"] for s in self.sources] + [self.src]


@dataclass(frozen=True)
class Lecteur:
    """Une personne qui ouvre la page."""
    telephone: bool = False
    sombre: bool = False                            # réglage du système
    reduit: bool = False                            # animations coupées
    impose: str | None = None                       # thème choisi à la main sur GitHub : « light » ou « dark »

    def voit(self, media: str) -> bool:
        if self.impose and SOMBRE in media:         # GitHub remplace alors toute la condition
            return self.impose == "dark"
        vrai = {MOUVEMENT: self.reduit, TELEPHONE: self.telephone, SOMBRE: self.sombre, SOMBRE_COMPOSE: self.sombre}
        return all(vrai[c] for c in media.split(" and ")) if media else True

    def recoit(self, image: Image) -> str:
        """Le fichier que le navigateur choisit : la première source qui convient."""
        return next((s["srcset"] for s in image.sources if self.voit(s.get("media", ""))), image.src)


LECTEURS = [Lecteur(*choix) for choix in itertools.product((False, True), (False, True), (False, True), (None, "light", "dark"))]


class _Balises(HTMLParser):
    def __init__(self, texte: str):
        super().__init__(convert_charrefs=True)
        self.debuts = [0]
        for ligne in texte.split("\n"):
            self.debuts.append(self.debuts[-1] + len(ligne) + 1)
        self.images: list[Image] = []
        self.liens: list[tuple[str, int]] = []
        self.commentaires: list[tuple[int, int, str]] = []
        self.inconnues: list[str] = []
        self._sources: list[dict[str, str]] | None = None
        self._case: str | None = None
        self.feed(texte)

    def handle_starttag(self, tag, attrs):
        ligne, colonne = self.getpos()
        attributs = {cle: valeur or "" for cle, valeur in attrs}
        if tag not in BALISES:
            self.inconnues.append(f"ligne {ligne} : GitHub retirerait <{tag}>, ou la page n'en a pas besoin")
        elif trop := set(attributs) - BALISES[tag]:
            self.inconnues.append(f"ligne {ligne} : attribut {', '.join(sorted(trop))} inattendu sur <{tag}>")
        if tag == "picture":
            self._sources = []
        elif tag == "source" and self._sources is not None:
            self._sources.append(attributs)
        elif tag == "td":
            self._case = attributs.get("width", "")
        elif tag == "img":
            fin = self.debuts[ligne - 1] + colonne + len(self.get_starttag_text())
            self.images.append(Image(attributs.get("src", ""), attributs.get("alt"), ligne, fin, tuple(self._sources or ()),
                                     attributs.get("width", ""), self._case))
        elif tag == "a":
            self.liens.append((attributs.get("href", ""), ligne))

    def handle_endtag(self, tag):
        if tag == "picture":
            self._sources = None
        elif tag == "td":
            self._case = None

    def handle_comment(self, data):
        ligne, _ = self.getpos()
        self.commentaires.append((ligne, ligne + data.count("\n"), data))


def ancre(titre: str) -> str:
    """Le nom que GitHub donne à un titre."""
    return re.sub(r"[^\w\- ]", "", re.sub(r"<[^>]+>|[*`]", "", titre).strip().lower()).replace(" ", "-")


@dataclass
class Page:
    texte: str
    racine: Path = RACINE
    provenance: dict = field(default_factory=dict)

    def __post_init__(self):
        if not self.provenance:
            self.provenance = json.loads((self.racine / DOSSIER / "provenance.json").read_text(encoding="utf-8"))
        lues = _Balises(self.texte)
        self.images, self.inconnues, self.commentaires = lues.images, lues.inconnues, lues.commentaires
        sans = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group().count("\n"), self.texte, flags=re.S)
        self.liens = lues.liens + [(m[1], sans.count("\n", 0, m.start()) + 1)
                                   for m in re.finditer(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)", sans)]
        self.visible = sans                                                 # ce que la page affiche
        self.ancres = {ancre(t) for t in re.findall(r"^#+ (.+)$", sans, flags=re.M)}

    @classmethod
    def lire(cls, racine: Path = RACINE) -> "Page":
        return cls((racine / "README.md").read_text(encoding="utf-8"), racine)

    def ligne(self, position: int) -> int:
        return self.texte.count("\n", 0, position) + 1

    def mots(self, debut: int = 0, fin: int | None = None) -> str:
        """Le texte sans balises, espaces insécables ramenées à des espaces simples."""
        return re.sub(r"[ \n\u00a0\u202f]+", " ", re.sub(r"<!--.*?-->|<[^>]*>", " ", self.texte[debut:fin], flags=re.S))

    def famille(self, fichier: str) -> dict:
        return self.provenance["familles"][self.provenance["fichiers"][Path(fichier).name]["famille"]]

    # ---- la page

    def balises(self) -> list[str]:
        return list(self.inconnues)

    def cibles(self) -> list[str]:
        """Chaque lien mène quelque part, et aucune image ne vient d'ailleurs : personne n'est pisté."""
        out = []
        for image in self.images:
            for fichier in image.fichiers():
                if not self._existe(fichier) or not fichier.startswith(DOSSIER + "/"):
                    out.append(f"ligne {image.ligne} : image introuvable dans {DOSSIER} : {fichier}")
        for lien, ligne in self.liens:
            chemin, _, signet = unquote(lien).partition("#")
            chemin, _, _ = chemin.partition("?")
            if lien.startswith("https://"):
                continue
            if chemin and not self._existe(chemin):
                out.append(f"ligne {ligne} : lien cassé vers {chemin}")
            elif signet and not re.fullmatch(r"L\d+(-L\d+)?", signet):
                ancres = self.ancres
                if chemin:
                    ancres = {ancre(t) for t in re.findall(r"^#+ (.+)$", (self.racine / chemin).read_text(encoding="utf-8"), flags=re.M)}
                if signet not in ancres:
                    out.append(f"ligne {ligne} : aucun titre ne répond à #{signet}")
        return out

    def _existe(self, chemin: str) -> bool:
        """Vrai si le fichier est dans le dépôt, à la majuscule près : GitHub la distingue, Windows non."""
        ici = self.racine
        for morceau in Path(chemin).parts:
            if morceau == ".." or not ici.is_dir() or morceau not in {p.name for p in ici.iterdir()}:
                return False
            ici /= morceau
        return True

    def textes_des_images(self) -> list[str]:
        return [f"ligne {i.ligne} : {i.src} n'a pas de description pour ceux qui ne la voient pas"
                for i in self.images if i.alt is None or (not i.alt.strip() and self.famille(i.src)["nature"] != "objet")]

    def cases(self) -> list[str]:
        """Sur un téléphone, GitHub écrase une image de tableau dont la case n'a pas de largeur : jusqu'à 7 pixels."""
        out, lignes = [], self.texte.split("\n")
        for image in self.images:
            if lignes[image.ligne - 1].lstrip().startswith("|"):
                out.append(f"ligne {image.ligne} : {image.src} est dans un tableau Markdown, qui ne sait pas donner de largeur à une case")
            elif image.case is not None and not (image.case.isdecimal() and image.largeur.isdecimal()
                                                 and int(image.case) >= int(image.largeur) + MARGE_CASE):
                out.append(f"ligne {image.ligne} : la case de {image.src} doit avoir une largeur, celle de l'image plus {MARGE_CASE}")
        return out

    def choix(self) -> list[str]:
        """Chaque lecteur reçoit la bonne image : jour ou nuit, grande ou petite, animée ou fixe."""
        out = []
        for image, qui in itertools.product(self.images, LECTEURS):
            fichier, tous = qui.recoit(image), image.fichiers()
            defaut = None
            if qui.reduit and self._bouge(fichier):
                defaut = "reçoit une image animée alors qu'il les refuse"
            elif not qui.reduit and any(map(self._bouge, tous)) and not self._bouge(fichier):
                defaut = "reçoit une image fixe"
            elif qui.telephone != ("-telephone" in fichier) and any("-telephone" in f for f in tous) \
                    and not (qui.reduit and all("-telephone" not in f for f in tous if not self._bouge(f))):
                defaut = "reçoit le mauvais cadrage"
            elif any("nuit" in f for f in tous):
                # Sur un téléphone ou sans animation, un thème imposé sur GitHub ne peut pas être vu.
                suit = qui.impose if qui.impose and not qui.telephone and not qui.reduit else None
                if ("nuit" in fichier) != (suit == "dark" if suit else qui.sombre):
                    defaut = "reçoit le jour à la place de la nuit, ou l'inverse"
            if defaut:
                out.append(f"ligne {image.ligne} : {qui} {defaut} ({fichier})")
        return out

    def _bouge(self, fichier: str) -> bool:
        return fichier.endswith((".avif", ".svg"))

    def legendes(self) -> list[str]:
        """Une image d'ambiance, un rendu et une capture disent ce qu'ils sont, dès leur première apparition."""
        out, vues = [], set()
        for image in self.images:
            famille = self.provenance["fichiers"].get(Path(image.src).name, {}).get("famille")
            mention = self.provenance["familles"].get(famille, {}).get("mention")
            if mention and famille not in vues:
                suite = self.texte.find("\n## ", image.fin)
                if mention not in self.mots(image.fin, None if suite < 0 else suite):
                    out.append(f"ligne {image.ligne} : la légende de {image.src} doit dire « {mention} »")
            vues.add(famille)
        return out

    # ---- le commentaire caché

    def secret(self) -> tuple[int, int, str] | None:
        return next((c for c in self.commentaires if "Ils étaient cinq." in c[2]), None)

    def cache(self) -> list[str]:
        """La page dit quatre, sa source dit cinq, et la réponse « Cinq » mène à la source."""
        cache = self.secret()
        if cache is None:
            return ["le commentaire caché a disparu : c'est le seul endroit où il est écrit qu'ils étaient cinq"]
        out = []
        voulu = f"README.md?plain=1#L{cache[0]}-L{cache[1]}"
        liens = [lien for lien, _ in self.liens if "plain=1" in lien]
        if liens != [voulu]:
            out.append(f"le lien vers la source doit être {voulu}, il est {liens}")
        out += [f"ligne trop longue pour un téléphone dans le commentaire caché : {l.strip()}"
                for l in cache[2].split("\n") if len(l) > LIGNE_CACHEE]
        quai = self.visible[self.visible.index("## Le quai"):self.visible.index("## La première question")]
        if "Quatre personnes, cinq lanternes." not in re.sub(r"\s", " ", quai):
            out.append("la légende du quai doit dire « Quatre personnes, cinq lanternes. »")
        if re.search(r"cinq (personnes|gens)", re.sub(r"<[^>]*>", " ", quai)):
            out.append("la page affichée ne doit pas dire qu'ils étaient cinq")
        return out

    def droits(self) -> list[str]:
        out = [f"la page doit dire ou lier « {m} »" for m in ("Tous droits réservés", 'href="LICENSE"', 'href="assets/library/CREDITS.md"') if m not in self.texte]
        interdits = {"MIT": 0, "Kwang": re.I, "Yin": re.I, "Paragon": re.I}         # « mit » est aussi un verbe
        return out + [f"la page ne doit pas citer {m}" for m, casse in interdits.items() if re.search(rf"\b{m}\b", self.texte, casse)]

    # ---- les fichiers

    def fichiers(self) -> list[str]:
        """La provenance décrit chaque fichier, au bit près, et rien ne traîne."""
        dossier = self.racine / DOSSIER
        presents = {p.name for p in dossier.iterdir()} - {"provenance.json"}
        decrits, montres = set(self.provenance["fichiers"]), {Path(f).name for i in self.images for f in i.fichiers()}
        out = [f"{f} n'a pas de provenance" for f in sorted(presents - decrits)]
        out += [f"{f} a une provenance mais n'existe plus" for f in sorted(decrits - presents)]
        out += [f"{f} ne sert pas sur la page" for f in sorted(presents - montres)]
        for nom in sorted(presents & decrits):
            donnees, fiche = (dossier / nom).read_bytes(), self.provenance["fichiers"][nom]
            if (len(donnees), hashlib.sha256(donnees).hexdigest()) != (fiche["octets"], fiche["sha256"]):
                out.append(f"{nom} a changé depuis sa provenance")
            if len(donnees) > POIDS_FICHIER:
                out.append(f"{nom} pèse {len(donnees)} octets, le plafond est {POIDS_FICHIER}")
        return out

    def animations(self) -> list[str]:
        """Les images animées s'ouvrent dans un navigateur, gardent leur cadre, et le quai ne joue qu'une fois."""
        out = []
        for image in self.images:
            for source in image.sources:
                fichier = self.racine / source["srcset"]
                if fichier.suffix != ".avif":
                    continue
                if source.get("type") != "image/avif":
                    out.append(f"{fichier.name} : sans son type, un vieux navigateur le téléchargerait pour rien")
                film = images.avif(fichier.read_bytes())
                if not film.lisible:
                    out.append(f"{fichier.name} : description du flux absente, un navigateur refuserait ce fichier")
                if fichier.name.startswith("quai"):
                    if film.boucle or film.durees[-1] < 3600:
                        out.append(f"{fichier.name} : la scène doit s'arrêter sur ses quatre personnes")
                elif not film.boucle or max(film.durees) > 1:
                    out.append(f"{fichier.name} : la scène doit reprendre sans fin")
        for image in self.images:
            for telephone in (False, True):
                tailles = [images.taille(self.racine / f) for f in image.fichiers() if ("-telephone" in f) == telephone]
                rapports = [largeur / hauteur for largeur, hauteur in tailles]
                if rapports and max(rapports) / min(rapports) > 1.01:
                    out.append(f"ligne {image.ligne} : l'image fixe et l'image animée n'ont pas le même cadre")
        return out

    def dessins(self) -> list[str]:
        return [f"{p.name} : {probleme}" for p in sorted((self.racine / DOSSIER).glob("*.svg"))
                for probleme in images.svg(p.read_text(encoding="utf-8"))[1]]

    def poids(self, telephone: bool, sombre: bool = False) -> int:
        """Octets d'images que télécharge un lecteur qui ouvre tout."""
        qui = Lecteur(telephone=telephone, sombre=sombre)
        return sum((self.racine / f).stat().st_size for f in {qui.recoit(i) for i in self.images})

    def legerete(self) -> list[str]:
        out = []
        for nom, telephone in (("ordinateur", False), ("téléphone", True)):
            pire = max(self.poids(telephone, sombre) for sombre in (False, True))
            if pire > POIDS_PAGE[nom]:
                out.append(f"la page pèse {pire} octets sur {nom}, le plafond est {POIDS_PAGE[nom]}")
        return out


CONTROLES = (Page.balises, Page.cibles, Page.textes_des_images, Page.cases, Page.choix, Page.legendes, Page.cache, Page.droits,
             Page.fichiers, Page.animations, Page.dessins, Page.legerete)
