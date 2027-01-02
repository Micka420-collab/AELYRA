"""Cordes à trois torons : une seule bande modelée et cuite, posée ensuite le long de vrais trajets.

La bande est un anneau fermé : tout ce qu'on y cuit se raccorde bout à bout. Son dessin se répète aussi d'un toron à
l'autre, donc à chaque tiers de tour. Une corde posée en reprend des morceaux sans couture visible : un demi-tube le long
de ce qu'elle serre, un tube entier là où elle pend. Trente cordes ne coûtent pas un pixel de plus qu'une seule.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d, map_coordinates
from scipy.spatial import cKDTree

from .attaches import rayons_autour, repere_axe, tendu
from .bruits import cretes, fbm, lisse
from .maillage import Maillage, unitaire
from .organiques import Exemplaires
from .pieces import Leger, Miroir

GRAINE = 27000
RAYON = 0.70                        # corde modelée, en centimètres ; une autre grosseur en est l'agrandissement
TOURS = 9                           # tours complets des torons sur la bande
LONGUEUR = 40.0                     # elle doit rester un multiple exact du pas, sinon la bande ne se raccorde plus
PAS = LONGUEUR / TOURS
TIERS = 2 * math.pi / 3
OUVERT = math.radians(100)          # la bande cuite couvre le dessus de la corde, de -100 à 100 degrés
MARGE = 0.6                         # bande débordée à chaque bout, pour que ses images floues se raccordent aussi
CENTRE, TORON = 0.46, 0.54          # section : trois torons ronds un peu écrasés, en parts du rayon
CREUX = CENTRE / 2 + math.sqrt(TORON ** 2 - 0.75 * CENTRE ** 2)     # rayon au fond du sillon
FILS, BRINS = 11, 155               # fils sur un toron ; fils croisés le long de la bande (entier, pour se raccorder)


# ---- dessin de la corde, en (s, angle) -------------------------------------------------------------------------
def dans_toron(s, angle):
    """Angle depuis le milieu du toron, entre -60 et 60 degrés. Le même à un tiers de tour près."""
    return np.mod(np.asarray(angle) + 2 * math.pi * np.asarray(s) / PAS + TIERS / 2, TIERS) - TIERS / 2


def profil(delta):
    """Distance de l'axe à la surface d'un toron, en parts du rayon : 1 sur son dos, `CREUX` au fond du sillon."""
    return CENTRE * np.cos(delta) + np.sqrt(np.maximum(TORON ** 2 - (CENTRE * np.sin(delta)) ** 2, 0))


def relief_corde(p, n, att):
    """Relief de la bande. Tout y est fonction de (s, angle dans le toron) : rien ne trahit donc les raccords."""
    s, tour = att["long"], att["tour"]
    d = dans_toron(s, tour)
    r = profil(d)
    a = 2 * math.pi * s / LONGUEUR
    # position sur un anneau où les trois torons sont confondus : les bruits se referment sur eux-mêmes
    anneau = lambda serre, travers: np.column_stack([np.cos(a) * serre, np.sin(a) * serre, travers])
    long = LONGUEUR / (2 * math.pi)
    # les fils tournent à l'envers des torons : vus du dessus, ils courent presque dans l'axe de la corde
    autour = np.arctan2(r * np.sin(d), r * np.cos(d) - CENTRE)
    w = FILS * autour / (2 * math.pi) - BRINS * s / LONGUEUR
    w = w + 0.10 * fbm(anneau(long, RAYON * d), 0.9, 2, GRAINE)
    k = np.mod(np.floor(w), BRINS)
    x = w - np.floor(w) - 0.5
    fil = np.sqrt(np.maximum(1 - (2 * x) ** 2, 0))
    hasard = np.modf(np.abs(np.sin(k * 127.1 + 3.7) * 43758.5453))[0]
    fibre = fbm(anneau(long * 0.30, (k + x) * 0.34), 0.13, 3, GRAINE + 1)
    ample = fbm(anneau(long, RAYON * d), 5.0, 3, GRAINE + 2)
    use = fbm(anneau(long, RAYON * d), 1.7, 3, GRAINE + 3)
    # brins cassés, couchés de travers sur les torons
    poil = lisse(cretes(anneau(long * 0.55, RAYON * d + 0.25 * use), 0.42, 2, GRAINE + 4), 0.86, 0.97) * lisse(np.abs(d), 0.95, 0.75)
    dos = (r - CREUX) / (1 - CREUX)
    h = RAYON * (r - 1) * (1 + 0.10 * use) + (0.034 * fil + 0.012 * hasard) * lisse(dos, 0.02, 0.35)
    h = h + 0.010 * fibre + 0.022 * poil + 0.020 * use - 0.03
    m = {"toron": dos, "fil": fil, "hasard": hasard, "fibre": fibre, "ample": ample, "use": use, "poil": poil,
         "entre": lisse(np.abs(np.angle(np.exp(1j * tour))), math.radians(74), math.radians(99))}
    return h, m


# ---- balayage --------------------------------------------------------------------------------------------------
def cadre(c, dehors, ferme=False):
    """Tangente, dehors remis en travers, et côté. Le même ordre partout : le relief cuit garde alors son sens."""
    c = np.asarray(c, float)
    e = np.concatenate([c[-2:-1], c, c[1:2]]) if ferme else c
    t = unitaire(np.gradient(e, axis=0))
    t = t[1:-1] if ferme else t
    d = np.broadcast_to(np.asarray(dehors, float), c.shape)
    n = unitaire(d - (d * t).sum(1)[:, None] * t)
    return t, n, np.cross(t, n)


def balaie(c, n, b, angles, rayons):
    """Points (rangs, colonnes, 3) d'une section balayée, et leurs normales lisses."""
    e = np.cos(angles)[..., None] * n[:, None] + np.sin(angles)[..., None] * b[:, None]
    return c[:, None] + np.asarray(rayons)[..., None] * e, e


def quadrillage(rangs, colonnes):
    """Quadrilatères (rang, colonne) d'une nappe, tournés vers le dehors du balayage."""
    i = np.arange(rangs * colonnes).reshape(rangs, colonnes)
    return np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)


class Bande(Exemplaires):
    """La corde modelée, en anneau fermé. Elle ne se voit pas elle-même : les `Corde` en portent les pixels."""

    def __init__(self, nom="bande_corde", jeu="armure", densite=2.2):
        v, t, att = self._anneau(np.linspace(0, LONGUEUR, 641), np.linspace(-math.pi, math.pi, 73))
        bas, tb, ab = self._anneau(np.linspace(-MARGE, LONGUEUR + MARGE, 101), np.linspace(-OUVERT, OUVERT, 15))
        plan = np.column_stack([ab["long"], ab["tour"] * RAYON])
        super().__init__(nom, "corde", Maillage(v, t, att), bas, tb, plan[tb], relief_corde, jeu=jeu, densite=densite)

    @staticmethod
    def _anneau(s, w):
        a = 2 * math.pi * s / LONGUEUR
        n = np.column_stack([np.cos(a), np.sin(a), 0 * a])
        b = np.cross(np.column_stack([-np.sin(a), np.cos(a), 0 * a]), n)
        p, _ = balaie(LONGUEUR / (2 * math.pi) * n, n, b, np.broadcast_to(w, (len(s), len(w))), np.full((len(s), len(w)), RAYON))
        q = quadrillage(len(s), len(w))
        ss, ww = np.meshgrid(s, w, indexing="ij")
        return p.reshape(-1, 3), np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]), {"long": ss.ravel(), "tour": ww.ravel()}

    def leger(self, qualite=1.0) -> Leger:
        """Le patron garde ses centimètres exacts : les cordes posées y lisent leurs places."""
        v, t = self._v, self._t
        s, w = np.linspace(-MARGE, LONGUEUR + MARGE, 101), np.linspace(-OUVERT, OUVERT, 15)
        a = np.repeat(2 * math.pi * s / LONGUEUR, len(w))
        th = np.tile(w, len(s))
        n = np.column_stack([np.cos(th) * np.cos(a), np.cos(th) * np.sin(a), -np.sin(th)])
        plan = np.column_stack([np.repeat(s, len(w)), th * RAYON])
        self.indice_bas = np.arange(len(v))
        z = np.zeros(len(v), int)
        return Leger(v, n, t, plan, plan, z, z)

    def dense(self, pas=0.0) -> Maillage:
        return Maillage(np.zeros((0, 3)), np.zeros((0, 3), int))


class Corde(Miroir):
    """Une corde posée. Comme une copie en miroir, elle n'a pas de pixels à elle ; mais ses sommets lui sont propres.

    `c` : axe de la corde, en points serrés. `dehors` : ce que voit le dos de la corde en chaque point. `appui` : point de
    la peau ou de l'étoffe sous la corde, dont elle suivra les os ; l'axe lui-même par défaut.
    """

    def __init__(self, nom, bande: Bande, c, dehors, rayon=RAYON, depart=0.0, appui=None):
        super(Miroir, self).__init__(nom, bande.matiere, bande.jeu, bande.densite)
        self.source, self.rayon, self.depart = bande, float(rayon), float(depart)
        self.c = np.asarray(c, float)
        _, self.n, self.b = cadre(self.c, dehors)
        self.s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(self.c, axis=0), axis=1))])
        self._appui = self.c if appui is None else np.asarray(appui, float)
        self.nappes: list[tuple] = []
        self.appui = np.zeros((0, 3))

    @property
    def longueur(self) -> float:
        return float(self.s[-1])

    def _a(self, s):
        """Axe, dehors, côté et appui à des abscisses quelconques."""
        lit = lambda x: np.column_stack([np.interp(s, self.s, x[:, k]) for k in range(3)])
        t = unitaire(lit(np.gradient(self.c, self.s, axis=0)))
        n = lit(self.n)
        n = unitaire(n - (n * t).sum(1)[:, None] * t)
        return lit(self.c), n, np.cross(t, n), lit(self._appui)

    def u(self, s):
        """Abscisse dans la bande, non repliée : une corde plus grosse l'agrandit sans l'étirer."""
        return self.depart + np.asarray(s, float) * RAYON / self.rayon

    # ---- les deux façons de la mailler ---------------------------------------------------------------------------
    def rang(self, s):
        """Abscisse du rang permis le plus proche ; les deux bouts de la corde restent exacts.

        Sur ces rangs les six arêtes du tube tombent toujours aux mêmes angles, de 60 en 60 degrés à partir de 30 : deux
        tronçons maillés autrement s'y raccordent sommet à sommet, et chaque face tient dans la bande.
        """
        if s <= 0 or s >= self.longueur:
            return float(np.clip(s, 0, self.longueur))
        k = np.round((self.u(s) - PAS / 12) / (PAS / 6))
        return float((PAS / 12 + k * PAS / 6 - self.depart) * self.rayon / RAYON)

    def posee(self, debut=0.0, fin=None, angles=(-OUVERT, -OUVERT / 3, OUVERT / 3, OUVERT), angle=24.0, pas=3.2):
        """Nappe ouverte, le long de ce que la corde touche. `angles` : ceux des colonnes, ou une fonction de l'abscisse.

        Un rang de sommets tous les `angle` degrés de courbure, et au moins tous les `pas` centimètres. Deux colonnes au
        même angle ne donnent pas de face : un volet s'ouvre ainsi au bord d'un paquet, là où l'on voit sous la corde.
        """
        fin = self.longueur if fin is None else fin
        x = np.linspace(debut, fin, max(8, int((fin - debut) / 0.1)))
        c = self._a(x)[0]
        t = unitaire(gaussian_filter1d(np.gradient(c, axis=0), 5, axis=0, mode="nearest"))
        vire = np.degrees(np.arccos(np.clip((t[1:] * t[:-1]).sum(1), -1, 1)))
        w = np.concatenate([[0], np.cumsum(np.maximum(gaussian_filter1d(vire, 4, mode="nearest") / angle, np.diff(x) / pas))])
        s = np.interp(np.linspace(0, w[-1], max(2, int(math.ceil(w[-1])) + 1)), w, x)
        # un rang tombe toujours juste au raccord de la bande
        for k in range(math.ceil(self.u(debut) / LONGUEUR), math.floor(self.u(fin) / LONGUEUR) + 1):
            j = (k * LONGUEUR - self.depart) * self.rayon / RAYON
            i = int(np.argmin(np.abs(s - j)))
            if 0 < i < len(s) - 1:
                s[i] = j
            elif debut < j < fin:
                s = np.sort(np.append(s, j))
        th = np.asarray(angles(s) if callable(angles) else np.broadcast_to(angles, (len(s), len(angles))), float)
        # la corde inscrite dans son virage paraîtrait plus maigre : on rend la moitié de la flèche
        cs = self._a(s)[0]
        fleche = np.concatenate([[0], np.linalg.norm(cs[1:-1] - 0.5 * (cs[:-2] + cs[2:]), axis=1) / 4, [0]]) if len(s) > 2 else np.zeros(len(s))
        self.nappes.append((s, th, np.full(th.shape, self.rayon) + 0.5 * fleche[:, None], math.pi))
        return self

    def libre(self, debut=0.0, fin=None, cache=math.pi, maigre=None, creux=None):
        """Tube entier dont les arêtes suivent les torons : trois dos, trois sillons, visibles jusque dans la silhouette.

        `cache` : angle au-delà duquel une face regarde l'appui et ne se dessine pas. `maigre(s)` : part du rayon.
        `creux(s)` : part de la profondeur des sillons, nulle pour finir en tube rond.
        """
        debut, fin = self.rang(debut), self.rang(self.longueur if fin is None else fin)
        pas = PAS / 6 * self.rayon / RAYON
        k = np.arange(math.ceil((self.u(debut) - PAS / 12) / (PAS / 6)), math.floor((self.u(fin) - PAS / 12) / (PAS / 6)) + 1)
        s = (PAS / 12 + k * PAS / 6 - self.depart) * self.rayon / RAYON
        s = np.concatenate([[debut], s[(s > debut + 0.15 * pas) & (s < fin - 0.15 * pas)], [fin]])
        th = -2 * math.pi * self.u(s)[:, None] / PAS + np.arange(7) * math.pi / 3
        fond = 1 - (1 - 0.5 * (CREUX + 0.72)) * (1.0 if creux is None else np.asarray(creux(s), float)[:, None])
        r = np.where(np.arange(7) % 2 == 0, 1.0, fond) * self.rayon * (1.0 if maigre is None else np.asarray(maigre(s), float)[:, None])
        self.nappes.append((s, th, np.broadcast_to(r, th.shape), cache))
        return self

    def effile(self, fin=True, sur=0.5, reste=0.72):
        """Resserre le bout de la dernière nappe (ou de la première) sur les mèches qui en sortent, voir `Bouts`."""
        k = -1 if fin else 0
        s, th, r, cache = self.nappes[k]
        s, th, r = (x if fin else x[::-1] for x in (s, th, np.array(r, float)))
        if abs(s[-1] - s[-2]) > 1.6 * sur:                    # un rang de plus, juste avant
            t = 1 - sur / abs(s[-1] - s[-2])
            s, th, r = (np.insert(x, -1, x[-2] + t * (x[-1] - x[-2]), axis=0) for x in (s, th, r))
        r[-1] *= reste
        self.nappes[k] = (*(x if fin else x[::-1] for x in (s, th, r)), cache)
        return self

    # ---- contrat des pièces ----------------------------------------------------------------------------------------
    def applique(self, l: Leger | None = None) -> Leger:
        v, n, t, plan, app, k = [], [], [], [], [], 0
        for s, th, r, cache in self.nappes:
            c, nn, b, a = self._a(s)
            p, e = balaie(c, nn, b, th, r)
            q = quadrillage(*th.shape)
            u, w = np.broadcast_to(self.u(s)[:, None], th.shape).ravel(), th.ravel()
            milieu = np.angle(np.exp(1j * w[q].mean(1)))
            q = q[np.abs(milieu) < cache + 1e-9]
            # une face trop de côté pour la bande y lit le même dessin, un tiers de tour plus tôt
            centre = 0.5 * (w[q].max(1) + w[q].min(1))
            saut = np.where(np.abs(w[q]).max(1) > OUVERT + 1e-9, np.round(centre / TIERS), 0)
            tour = np.floor(u[q].mean(1) / LONGUEUR + 1e-9)
            pl = np.stack([u[q] - tour[:, None] * LONGUEUR, (w[q] - saut[:, None] * TIERS) * RAYON], -1)
            if pl[..., 0].min() < -MARGE - 1e-6 or pl[..., 0].max() > LONGUEUR + MARGE + 1e-6 or np.abs(pl[..., 1]).max() > OUVERT * RAYON + 1e-6:
                raise ValueError(f"{self.nom} : la corde sort de la bande cuite")
            # la diagonale la plus courte : elle suit les torons au lieu de les couper
            pv = p.reshape(-1, 3)[q]
            court = np.linalg.norm(pv[:, 0] - pv[:, 2], axis=1) <= np.linalg.norm(pv[:, 1] - pv[:, 3], axis=1)
            coins = np.where(court[:, None], [[0, 1, 2, 0, 2, 3]], [[0, 1, 3, 1, 2, 3]]).reshape(-1, 3)
            lig = np.repeat(np.arange(len(q)), 2)[:, None]
            qi, pi = q[lig, coins], pl[lig, coins]
            tri = p.reshape(-1, 3)[qi]
            plein = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1) > 1e-6
            qi, pi = qi[plein], pi[plein]
            cle = np.column_stack([qi.ravel(), np.round(pi.reshape(-1, 2) * 2000).astype(np.int64)])
            un, premier, inv = np.unique(cle, axis=0, return_index=True, return_inverse=True)
            i = un[:, 0]
            v.append(p.reshape(-1, 3)[i]); n.append(e.reshape(-1, 3)[i]); t.append(inv.reshape(-1, 3) + k); plan.append(pi.reshape(-1, 2)[premier])
            app.append(np.repeat(a, th.shape[1], 0)[i])
            k += len(i)
        v, n, t, plan, self.appui = map(np.concatenate, (v, n, t, plan, app))
        z = np.zeros(len(v), int)
        return Leger(v, n, t, plan, plan, z, z)

    def leger(self, qualite=1.0) -> Leger:
        return self.applique()

    def dense(self, pas=0.15, cotes=24) -> Maillage:
        """La corde entière avec ses torons : son ombre au creux des tours et sur ce qu'elle serre."""
        s = np.linspace(0, self.longueur, max(4, int(self.longueur / max(pas, 0.12))))
        c, n, b, _ = self._a(s)
        w = np.broadcast_to(np.linspace(-math.pi, math.pi, cotes + 1), (len(s), cotes + 1))
        p, _ = balaie(c, n, b, w, self.rayon * profil(dans_toron(self.u(s)[:, None], w)))
        q = quadrillage(*w.shape)
        return Maillage(p.reshape(-1, 3), np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]))

    def bout(self, fin=True):
        """Repère du bout de la corde pour y poser une mèche : x vers le vide, y vers le dehors."""
        c, n, b, _ = self._a(np.array([self.longueur if fin else 0.0]))
        x = np.cross(n[0], b[0]) * (1.0 if fin else -1.0)
        return np.column_stack([x, n[0], np.cross(x, n[0])]), c[0]


# ---- une main qui tire dessus --------------------------------------------------------------------------------------
def serre(c, rayon, hors, fixe=None, retient=None, tours=140, tension=0.25, contact=0.94):
    """Tire une corde jusqu'à ce qu'elle soit serrée, sans qu'elle traverse rien : ni ce qu'elle entoure, ni elle-même.

    `c` : axe de départ, noué comme il faut, en points à peu près réguliers. `hors(p)` : déplacement qui remet des points hors de
    l'obstacle. `fixe` : points tenus, qui ne bougent ni ne poussent (un départ caché sous un tour). `retient(p, p0)` :
    frottement, ce qui ramène un peu la corde là où on l'avait posée. `contact` : distance de deux passages qui se touchent,
    en diamètres ; un peu moins d'un, le chanvre s'écrase.
    """
    c = np.array(c, float)
    fixe = np.zeros(len(c), bool) if fixe is None else np.asarray(fixe, bool)
    depart, d0 = c.copy(), 2 * rayon * contact
    libre = np.nonzero(~fixe)[0]
    pas = float(np.linalg.norm(np.diff(c, axis=0), axis=1).mean())
    loin = int(math.ceil(3.4 * rayon / pas))                 # deux points voisins sur la corde ne se repoussent pas
    for k in range(tours):
        d = np.zeros_like(c)
        d[1:-1] = 0.5 * (c[2:] + c[:-2]) - c[1:-1]
        # elle se raccourcit, de moins en moins ; à la fin il ne reste que les contacts
        d *= tension * max(1 - 1.15 * k / tours, 0.0)
        if retient is not None:
            d += retient(c, depart)
        c[libre] += d[libre]
        p = libre[cKDTree(c[libre]).query_pairs(d0, output_type="ndarray")]
        p = p[np.abs(p[:, 0] - p[:, 1]) > loin]
        if len(p):
            e = c[p[:, 0]] - c[p[:, 1]]
            l = np.maximum(np.linalg.norm(e, axis=1), 1e-6)
            manque = d0 - l
            pousse, poids = np.zeros_like(c), np.full(len(c), 1e-9)
            for i, sens in ((0, 0.5), (1, -0.5)):
                np.add.at(pousse, p[:, i], (sens * manque ** 2 / l)[:, None] * e)
                np.add.at(poids, p[:, i], manque)
            c += pousse / poids[:, None]                     # moyenne pondérée : les plus enfoncés parlent le plus fort
        c[libre] += hors(c[libre])
    return c


# ---- ce que la corde serre ----------------------------------------------------------------------------------------
class Membre:
    """Tour d'un membre relevé au lancer de rayons, puis tendu : une corde passe droit d'une bosse à l'autre.

    `rayon` : grosseur de la corde. `enfonce` : ce dont elle mord dans l'étoffe ou la peau. `loin` : départ des rayons,
    à garder plus court que la distance du membre voisin.
    """

    ANGLES, PAS_Z = 120, 0.2

    def __init__(self, tireur, origine, axe, devant, bas, haut, rayon, enfonce=0.10, loin=11.0):
        self.o, self.rayon = np.asarray(origine, float), float(rayon)
        self.a, self.d, self.c = repere_axe(axe, devant)
        self.z0 = bas - 3 * rayon
        z = np.arange(self.z0, haut + 3 * rayon + self.PAS_Z, self.PAS_Z)
        nu = rayons_autour(tireur, self.o, axe, devant, np.tile(z, (self.ANGLES, 1)), loin)
        self.peau = np.stack([tendu(x) if (x > 0).sum() > 3 else x for x in nu.T], 1)
        # une corde ronde repose sur ce qui dépasse le plus sous elle, même un peu de côté
        k = int(rayon / self.PAS_Z)
        large = np.pad(self.peau, ((0, 0), (k, k)), mode="edge")
        dz = np.arange(-k, k + 1) * self.PAS_Z
        self.axe = np.max([large[:, i:i + len(z)] + math.sqrt(max(rayon ** 2 - e ** 2, 0)) for i, e in enumerate(dz)], 0) - enfonce
        self.axe = gaussian_filter1d(gaussian_filter1d(self.axe, 1.5, axis=0, mode="wrap"), 1.5, axis=1, mode="nearest")

    def lit(self, table, phi, z):
        i = np.mod(np.asarray(phi) / (2 * math.pi), 1.0) * self.ANGLES
        t = np.concatenate([table, table[:1]])
        return map_coordinates(t, np.stack([i, (np.asarray(z) - self.z0) / self.PAS_Z]), order=1, mode="nearest")

    def dehors(self, phi):
        return np.cos(phi)[:, None] * self.d + np.sin(phi)[:, None] * self.c

    def places(self, p):
        """Angle, hauteur et rayon de points quelconques : l'inverse de `point`."""
        q = np.asarray(p, float) - self.o
        x, y = q @ self.d, q @ self.c
        return np.arctan2(y, x), q @ self.a, np.hypot(x, y)

    def hors(self, p):
        """Ce qui manque à des points pour qu'une corde posée là ne s'enfonce pas dans le membre."""
        phi, z, r = self.places(p)
        return np.maximum(self.lit(self.axe, phi, z) - r, 0)[:, None] * self.dehors(phi)

    def point(self, phi, z, r):
        return self.o + np.asarray(z)[:, None] * self.a + np.asarray(r)[:, None] * self.dehors(phi)


def paquet(m: Membre, depuis, vers, tours, noeud, travers=1.6, reste=2.4, sens=1, graine=0, tremble=0.10):
    """Tours serrés de `depuis` à `vers`, puis un tour qui repasse en travers et se glisse sous le premier.

    Mesures en centimètres le long du membre et en radians autour. `noeud` : angle où la corde quitte le dernier tour,
    `travers` : angle qu'elle parcourt pour revenir au bord de départ, `reste` : bout libre laissé après.
    Elle commence cachée sous le deuxième tour.
    Renvoie un dictionnaire : axe `c`, `dehors`, `appui`, et `rang`, le nombre de tours faits en chaque point (au-delà de
    `tours`, la corde repasse en travers).
    """
    r, e = m.rayon, math.copysign(1.0, vers - depuis)
    n = 180                                                       # points par tour
    w = np.arange(int(round(tours * n)) + 1) / n
    rng = np.random.default_rng(GRAINE + graine)
    phases, gigue = rng.uniform(0, 2 * math.pi, 4), rng.uniform(0.7, 1.3, 4)
    z = depuis + (vers - depuis) * w / w[-1]
    z = z + e * tremble * sum(k * np.sin(2 * math.pi * f * w + p) for k, f, p in zip(0.45 * gigue, (0.37, 0.71, 1.23, 2.31), phases))
    depart = noeud - sens * 2 * math.pi * w[-1]
    phi = depart + sens * 2 * math.pi * w
    # le tour du noeud quitte le dernier tour, monte sur les autres et redescend au bord de départ
    sort = -1.05 * r * e                                           # le premier tour s'écarte d'autant pour le laisser passer
    vise = depuis + sort
    t = np.linspace(0, 1, 160)[1:]
    pente = 1.5 * (vise - z[-1])
    queue = np.arange(1, 90) / 160
    phi_n = phi[-1] + sens * travers * np.concatenate([t, 1 + queue * 0.55])
    z_n = np.concatenate([z[-1] + (vise - z[-1]) * (1.5 * t ** 2 - 0.5 * t ** 3), vise + pente * queue])
    sous = np.mod(sens * (phi_n[158] - depart), 2 * math.pi) / (2 * math.pi)       # où le premier tour croise le bout
    arc = lambda x: (x - sous) * 2 * math.pi * float(m.lit(m.axe, phi_n[158:159], np.array([depuis]))[0])
    ecart = np.exp(-(arc(w) / 1.7) ** 2) * (w < 1)
    # deux tours voisins se touchent : ni trou, ni corde qui en traverse une autre
    for i in range(n, len(z)):
        z[i] = z[i - n] + e * np.clip(e * (z[i] - z[i - n]), 1.80 * r, 1.97 * r)
    z = z + sort * ecart
    leve = 1.90 * r * np.exp(-(arc(w) / 1.75) ** 2) * (w < 1)
    # départ caché sous le deuxième tour
    cache = lisse(w, 0.20, 0.03)
    z, leve = z + e * 1.9 * r * cache, leve - 1.25 * r * cache
    # par-dessus les tours déjà faits : la hauteur exacte d'un rond qui roule sur des ronds
    tour_de = [np.interp(np.mod(sens * (phi_n - depart), 2 * math.pi) / (2 * math.pi) + k, w, z, right=np.nan) for k in range(int(tours) + 1)]
    monte = np.zeros(len(phi_n))
    for k, zk in enumerate(tour_de):
        if k == 0:
            continue                                              # le premier passe par-dessus
        monte = np.fmax(monte, np.sqrt(np.maximum(4 * r * r - np.nan_to_num(z_n - zk, nan=9 * r) ** 2, 0)))
    monte[:3] = np.minimum(monte[:3], leve[-1] + 0.3 * r)
    monte = gaussian_filter1d(np.concatenate([np.zeros(40), monte]), 7, mode="nearest")[40:]
    monte = monte + 0.45 * r * lisse(np.arange(len(monte)) / 160, 1.10, 1.5)       # le bout libre se décolle un peu
    phi, z, leve = np.concatenate([phi, phi_n]), np.concatenate([z, z_n]), np.concatenate([leve, monte])
    rang = np.concatenate([w, w[-1] + np.arange(1, len(phi_n) + 1) / n])
    c = m.point(phi, z, m.lit(m.axe, phi, z) + leve)
    # rééchantillonnée à pas constant, puis serrée pour de bon : la corde trouve seule comment passer sous son premier tour
    l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    noue = float(np.interp(tours + 160 / n, rang, l))
    s = np.arange(0, min(l[-1], noue + reste), 0.36 * r)
    c, rang = np.column_stack([np.interp(s, l, c[:, k]) for k in range(3)]), np.interp(s, l, rang)
    c = serre(c, r, m.hors, rang < 0.20, lambda p, p0: 0.12 * ((p0 - p) @ m.a)[:, None] * m.a)
    l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    s = np.arange(0, l[-1], 0.1)
    c, rang = CubicSpline(l, c)(s), np.interp(s, l, rang)
    c = gaussian_filter1d(c, 2.0, axis=0, mode="nearest")
    phi, z, _ = m.places(c)
    return {"c": c, "dehors": m.dehors(phi), "appui": m.point(phi, z, m.lit(m.peau, phi, z)), "rang": rang, "tours": float(tours), "vers": e}


def corde_de(nom, bande: Bande, m: Membre, p: dict, depart=0.0, angle=24.0) -> Corde:
    """Maille un paquet : trois faces sur les tours et un volet de chaque côté, tube entier où la corde passe par-dessus et pend.

    Les volets que cachent les tours voisins sont retirés plus tard, voir `garde_objets.oublie_le_cache`.
    """
    k = Corde(nom, bande, p["c"], p["dehors"], m.rayon, depart, p["appui"])
    coupe = float(np.interp(p["tours"], p["rang"], k.s))
    volet = OUVERT + math.radians(42)
    k.posee(0.0, coupe, (-volet, -OUVERT, -OUVERT / 3, OUVERT / 3, OUVERT, volet), angle, 6.5)
    return k.posee(coupe, None, np.linspace(-math.pi, math.pi, 7), 30.0, 2.2).effile()


# ---- bout effiloché ------------------------------------------------------------------------------------------------
class Bouts(Exemplaires):
    """Bout de corde tranché : les torons se détordent, s'ouvrent et finissent en fils. Un seul modelé pour tous."""

    TORONS = ((0.4, 1.55, 0.34), (2.6, 2.25, 0.62), (4.75, 1.90, 0.48))              # angle, longueur, ouverture
    FILS = ((0.1, 2.35, 0.95, 0.35), (1.3, 1.75, 1.00, 0.05), (2.3, 3.00, 0.75, 0.55), (3.6, 2.05, 1.10, 0.30), (4.4, 2.70, 0.55, 0.20), (5.6, 2.30, 0.90, 0.60))

    def __init__(self, nom="cordage_bouts", jeu="armure", densite=2.0):
        fin, bas = self._forme(18, 40), self._forme(3, 0)
        super().__init__(nom, "corde", Maillage(fin[0], fin[1], fin[3]), bas[0], bas[1], bas[2][bas[1]], self._relief, jeu=jeu, densite=densite)

    @classmethod
    def _forme(cls, cotes, rangs):
        """Torons et fils : tubes effilés. `rangs` nul : la version légère, trois faces par brin."""
        v, t, uv, long, tour, sorte, k, y = [], [], [], [], [], [], 0, 0.0
        for j, x in enumerate(cls.TORONS + cls.FILS):
            toron = j < len(cls.TORONS)
            a, l, ouvre = x[:3]
            q = np.linspace(0, 1, rangs) if rangs else (np.array([0.0, 0.60, 1.0]) if toron else np.array([0.0, 1.0]))
            base = -0.35 if toron else 0.55
            xs = base + q * (l - base)
            vrille = a - 2 * math.pi * xs / PAS * (0.75 if toron else 0.3)
            plus = np.maximum(xs - (0.0 if toron else 0.2), 0)
            loin = RAYON * CENTRE * 0.95 + ouvre * plus ** 1.35 * 0.55
            axe = np.column_stack([xs, loin * np.cos(vrille), loin * np.sin(vrille)])
            if toron:
                gros = RAYON * TORON * np.interp(q, [0, 0.35, 0.6, 0.85, 1.0], [0.92, 1.0, 0.86, 0.50, 0.14])
            else:
                axe[:, 1:] += x[3] * 0.25 * np.column_stack([np.sin(q * 3 + a), np.cos(q * 2 + a)]) * q[:, None]
                gros = np.interp(q, [0, 0.6, 1.0], [0.115, 0.085, 0.02])
            dehors = np.column_stack([0 * xs, np.cos(vrille), np.sin(vrille)])
            _, n, b = cadre(axe, dehors)
            w = np.linspace(-math.pi, math.pi, cotes + 1)
            p, _ = balaie(axe, n, b, np.broadcast_to(w, (len(xs), cotes + 1)), np.repeat(gros[:, None], cotes + 1, 1) * (1.0 if rangs else 1.22))
            f = quadrillage(len(xs), cotes + 1)
            ff = np.concatenate([f[:, [0, 1, 2]], f[:, [0, 2, 3]]])
            m = p.reshape(-1, 3)
            if not rangs:                     # la pointe est un seul point
                m[-(cotes + 1):] = axe[-1]
                ff = ff[np.linalg.norm(np.cross(m[ff[:, 1]] - m[ff[:, 0]], m[ff[:, 2]] - m[ff[:, 0]]), axis=1) > 1e-9]
            ss, ww = np.meshgrid(xs, w, indexing="ij")
            large = float(gros.max()) * 2 * math.pi
            uv.append(np.column_stack([ss.ravel() - base, (ww.ravel() / (2 * math.pi) + 0.5) * large + y]))
            v.append(m); t.append(ff + k); long.append(ss.ravel()); tour.append(ww.ravel()); sorte.append(np.full(len(m), float(toron)))
            k += len(m); y += large + 0.12
        return np.concatenate(v), np.concatenate(t), np.concatenate(uv), {"long": np.concatenate(long), "tour": np.concatenate(tour), "sorte": np.concatenate(sorte)}

    @staticmethod
    def _relief(p, n, att):
        s, w, toron = att["long"], att["tour"], att["sorte"]
        k = np.where(toron > 0.5, 9.0, 4.0)
        x = k * w / (2 * math.pi) + 0.35 * s + 0.25 * fbm(p, 0.8, 2, GRAINE + 11)
        fil = np.sqrt(np.maximum(1 - (2 * (x - np.floor(x) - 0.5)) ** 2, 0))
        fibre = fbm(np.column_stack([s * 0.25, np.cos(w) * 0.5, np.sin(w) * 0.5]) + p * [0.0, 0.7, 0.7], 0.14, 3, GRAINE + 12)
        ouvert = lisse(s, 0.1, 1.3)
        h = (0.030 * fil + 0.012 * fibre) * (0.35 + 0.65 * toron) - 0.02
        un = np.ones(len(p))
        return h, {"toron": 0.75 * un + 0.25 * fil, "fil": fil, "hasard": 0.5 + 0.5 * fibre, "fibre": fibre, "ample": 0.35 * ouvert - 0.1, "use": 0.4 * fibre,
                   "poil": 0.35 * ouvert * lisse(fibre, 0.1, 0.5), "entre": 0.85 * lisse(s, 0.25, -0.15)}

    def pose(self, corde: Corde, peau, fin=True):
        """Au bout d'une corde, avec les os de ce bout."""
        rot, o = corde.bout(fin)
        a = corde._appui[-1 if fin else 0][None]
        w = {k: float(x[0]) for k, x in (peau(a) if callable(peau) else {k: np.array([x]) for k, x in peau.items()}).items()}
        self.ajoute(rot, o, w, corde.rayon / RAYON)


__all__ = ["Bande", "Bouts", "Corde", "Membre", "RAYON", "PAS", "LONGUEUR", "balaie", "cadre", "corde_de", "dans_toron", "paquet", "profil", "relief_corde", "serre"]
