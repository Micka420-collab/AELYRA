"""Le Bretteur des Plis, habillé couche par couche : chaque couche tombe sur celles d'en dessous, aucune ne les traverse.

Ordre : corps, bottes, pantalon, tunique, protections, cape, chaperon. Ceinture, objets et cordon se posent ensuite.
"""
from __future__ import annotations

import hashlib
import pickle
from pathlib import Path

import numpy as np

from .couture import Obstacle

BAS, HAUT, PAS = np.array([-62.0, -34, -7]), np.array([62.0, 34, 192]), .9
ICI = Path(__file__).resolve().parent


class Memoire:
    """Garde le résultat d'une étape lourde tant que son code et ce dont elle dépend n'ont pas changé."""

    def __init__(self, dossier):
        self.dossier = Path(dossier)
        self.dossier.mkdir(parents=True, exist_ok=True)
        self.cles = {}

    def __call__(self, nom, modules, apres, calcul, extra=""):
        h = hashlib.sha1(extra.encode())
        for m in modules:
            h.update((ICI / f"{m}.py").read_bytes())
        for a in apres:
            h.update(self.cles[a].encode())
        self.cles[nom] = cle = h.hexdigest()[:16]
        f = self.dossier / f"{nom}_{cle}.pkl"
        if f.exists():
            return pickle.loads(f.read_bytes())
        r = calcul()
        for vieux in self.dossier.glob(f"{nom}_*.pkl"):
            vieux.unlink()
        f.write_bytes(pickle.dumps(r, protocol=4))
        return r


def champ(v, f, ouvert=True):
    return Obstacle([(v, f)], PAS, bas=BAS, haut=HAUT, ouvert=ouvert)


class Bretteur:
    """Tout ce que porte le premier héros, dans l'ordre où il s'habille."""

    def __init__(self, corps, visage, tete, memoire: Memoire, dit=print):
        """`tete` : sommets du visage posés sur le corps (CorpsHeros.pose_tete)."""
        tete = corps.raccorde(visage, tete)
        self.corps, self.visage, self.tete, self.m, self.dit = corps, visage, tete, memoire, dit
        empreinte = hashlib.sha1(np.round(corps.v, 3).tobytes() + np.round(tete, 3).tobytes()).hexdigest()
        self.nu = self.m("nu", [], [], self._nu, empreinte)

    def _nu(self):
        c = self.corps
        cz = c.v[c.f].mean(1)
        o = champ(c.v, c.f[~((cz[:, 2] > 159) & (np.abs(cz[:, 0]) < 12))], False)
        t = champ(self.tete, self.visage.f[:11144], False)
        z = t.bas[2] + np.arange(t.n[2]) * t.pas
        t.d[:, :, z < 157.5] = 1e3
        return o.union(t)

    def habille(self, jusque="chaperon"):
        """Simule les vêtements dans l'ordre et garde, pour chacun, maillage et champ de tout ce qui est dessous."""
        from personnages.maillage import fusionne

        from . import bottes, cape, pantalon, protections, tunique
        from .patrons import Bras, Jambe

        m = self.m
        self.bottes = m("bottes", ["bottes"], ["nu"], lambda: [fusionne([p.dense(.3) for p in bottes.Botte(self.corps, c).pieces()]) for c in "lr"])
        b = fusionne(self.bottes)
        self.sur_bottes = m("champ_bottes", [], ["bottes"], lambda: self.nu.union(champ(b.v, b.t, False)))

        def fait(nom, mod, apres, dessous, calcul):
            def go():
                v = calcul()
                d = dessous.lit(v.x)[0]
                self.dit(f"{nom} : {len(v.x)} sommets, {int((d < .05).sum())} dedans, étirement au pire {np.max(np.linalg.norm(v.x[v.aretes[:, 0]] - v.x[v.aretes[:, 1]], axis=1) / v.repos):.2f}")
                return v
            v = m(nom, mod, apres, go)
            o = m("champ_" + nom, ["couture"], [nom], lambda: dessous.union(champ(v.x, v.f)))
            return v, o

        self.pantalon, self.sur_pantalon = fait("pantalon", ["couture", "patrons", "pantalon"], ["champ_bottes"], self.sur_bottes,
                                                lambda: pantalon.tombe(pantalon.taille(self.corps), self.sur_bottes))
        if jusque == "pantalon":
            return self
        self.tunique, self.sur_tunique = fait("tunique", ["couture", "patrons", "tunique"], ["champ_pantalon"], self.sur_pantalon,
                                              lambda: tunique.tombe(tunique.taille(self.corps, 1.5), self.sur_pantalon))
        if jusque == "tunique":
            return self
        tx, tf = self.tunique.x, self.tunique.f
        self.bras, self.jambe = {c: Bras(self.corps, c) for c in "lr"}, {c: Jambe(self.corps, c) for c in "lr"}
        self.spaliere, _ = protections.spaliere(self.bras["l"], tx, tf)
        self.brassard, self.manchon_l, self.liens_bras = protections.brassard(self.bras["l"], tx, tf)
        self.bandelettes, self.manchon_r = protections.bandelettes(self.bras["r"], tx, tf)
        self.jambiere, self.manchon_j, self.liens_jambe = protections.jambiere(self.jambe["l"], self.bottes[0].v, self.bottes[0].t)
        if jusque == "protections":
            return self
        rig = m("rigides", ["protections"], ["tunique"], lambda: fusionne([p.dense(.35) for p in [*self.spaliere, self.brassard]]))
        self.sur_rigides = m("champ_rigides", [], ["rigides", "champ_tunique"], lambda: self.sur_tunique.union(champ(rig.v, rig.t, False)))
        self.cape, self.sur_cape = fait("cape", ["couture", "cape"], ["champ_rigides"], self.sur_rigides,
                                        lambda: cape.tombe(cape.manteau(self.sur_rigides, 1.9), self.sur_rigides))
        if jusque == "cape":
            return self
        self.chaperon, self.sur_chaperon = fait("chaperon", ["couture", "cape"], ["champ_cape"], self.sur_cape,
                                                lambda: cape.rabat(cape.chaperon(self.sur_cape), self.sur_cape))
        return self

    # ---- ce qui se pose, sans tomber ------------------------------------------------------------------------------------
    TAILLE, LARGE = 103.6, 4.0  # milieu et largeur de la ceinture
    DE_DROITE, A_GAUCHE = (-9.4, 148.0), (14.6, 112.5)  # le cordon : agrafe à droite, hanche à gauche

    def pare(self):
        """Ceinture, outils, fibules et cordon de nacre, relevés sur les vêtements déjà tombés."""
        from personnages.maillage import Maillage, fusionne, unitaire
        from personnages.rayons import Tireur

        from . import ceinture as C
        from . import teintures
        from .protections import baudrier

        tx, tf = self.tunique.x, self.tunique.f
        L = self.LARGE
        T = self.tour = C.Tour(tx, tf, self.TAILLE, devant=-.8)
        a0 = np.radians(13)
        u0 = float(T.abscisse(a0))
        fin = u0 + T.total
        leve = lambda u: .40 * C.lisse(u, fin - 3.0, fin - .6)
        self.ceinture = C.bande("ceinture", T, a0 - np.radians(4), a0 + 2 * np.pi + .30, L, teintures.cuir_revers,
                                C.relief_ceinture(L, [fin + x for x in (1.8, 3.4, 5.0)]), leve=leve)
        O = C.objets_couseur()
        self.objets = {}

        def repere(a, dz=0.0, e=0.0, h=None):
            """Repère posé sur la ceinture : x le long, y vers le haut, z vers le dehors."""
            p = T.point(np.array([a]), np.array([dz]), np.array([e]))[0]
            q = T.point(np.array([a - .02, a + .02]), np.zeros(2), np.zeros(2))
            x = unitaire(q[1] - q[0])
            z = np.cross(x, [0, 0, 1.0])
            z = z if z @ (p - [0, 0, p[2]]) > 0 else -z
            y = np.cross(z, x)
            return np.column_stack([x, y, z]), p

        R, p = repere(a0, 0, .62)
        self.objets["boucle"] = C.Pose(C.boucle_carree(L), R, p)
        # le bout qui pend, pointe ferrée de laiton
        self.objets.update(C.bout_pendant((tx, tf), T, a0 + .30, L))
        # la bobine, à droite devant ; l'étui, à gauche ; chacun pend d'une patte de cuir
        for nom, a, bas in (("bobine", np.radians(-31), 7.4), ("etui", np.radians(42), 8.6)):
            self.objets.update(C.pendu(nom, O, T, a, bas, (tx, tf)))
        # le dé, sur le pouce droit
        o, d = self.corps.sq["thumb_03_r"], unitaire(self.corps.sq["thumb_03_r"] - self.corps.sq["thumb_02_r"])
        x = unitaire(np.cross(d, [0, 0, 1.0]))
        self.objets["de"] = C.Pose(O["de"], np.column_stack([x, np.cross(d, x), d]), o + d * self._pouce(o, d))
        # les deux fibules reposent sur l'étoffe, à plat
        tout = fusionne([Maillage(self.tunique.x, self.tunique.f), Maillage(self.cape.x, self.cape.f), Maillage(self.chaperon.x, self.chaperon.f)])
        tir = Tireur(tout.v, tout.t)
        for nom, x, z, r in (("fibule_g", 11.4, 143.6, 2.7), ("fibule_d", self.DE_DROITE[0], self.DE_DROITE[1], 1.9)):
            R, p = self._a_plat(tir, x, z, r * .8)
            self.objets[nom] = C.Pose(C.fibule("fibule_" + nom[-1], r), R, p)
        # le cordon : devant par-dessus tout, derrière sous la cape
        kx, kz = self.DE_DROITE
        p, o, _ = baudrier(tout.v, tout.t, (kx, self.objets["fibule_d"].o[1], kz), (self.A_GAUCHE[0], 0, self.A_GAUCHE[1]), rayon=.58, dos=(tx, tf))
        self.cordon = self._cordon(p, o)
        return self

    def _pouce(self, o, d):
        """Le dé coiffe le bout du pouce : sa base se place deux centimètres avant l'extrémité de la peau."""
        v = self.corps.v
        q = v - o
        s = q @ d
        loin = np.linalg.norm(q - s[:, None] * d, axis=1)
        return float(s[(loin < 1.3) & (s > 0) & (s < 6)].max()) - 2.1

    @staticmethod
    def _a_plat(tir, x, z, r):
        """Pose un disque sur ce qui dépasse le plus : trois appuis, normale vers l'avant."""
        from personnages.maillage import unitaire

        a = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        o = np.column_stack([x + np.r_[0, r * np.cos(a)], np.full(25, -60.0), z + np.r_[0, r * np.sin(a)]])
        i, _, q = tir.tire(o, np.tile([0, 1.0, 0], (25, 1)))
        y = -60 + np.where(i < 0, 60, q)
        A = np.column_stack([o[:, 0] - x, o[:, 2] - z, np.ones(25)])
        k = np.linalg.lstsq(A, y, rcond=None)[0]
        n = unitaire(np.array([k[0], -1.0, k[1]]))
        e = (y - A @ k).min()  # le point le plus en avant touche
        ex = unitaire(np.cross([0, 0, 1.0], n) * -1)
        return np.column_stack([ex, np.cross(n, ex), n]), np.array([x, k[2] + e, z])

    @staticmethod
    def _cordon(p, o):
        """Garde la boucle de l'agrafe de droite à la hanche, puis jusque sous la cape."""
        k = np.flatnonzero((p[:, 1] > 8.5) & (np.arange(len(p)) > len(p) // 4))
        fin = int(k[0]) if len(k) else len(p) // 2
        return p[:fin], o[:fin]

    # ---- cordes et sangles -----------------------------------------------------------------------------------------------
    def lie(self):
        """Lace les bottes, serre brassard, bandelettes et jambière, passe le cordon de nacre."""
        from personnages.maillage import fusionne, unitaire
        from personnages.poids import Peau

        from . import bottes as Bo
        from . import ceinture as C
        from . import liens, teintures
        from .protections import Manchon, axe_bras, axe_jambe, sangle_bras

        peau = self.peau = Peau(self.corps)
        os_de = lambda p: {k: float(x[0]) for k, x in peau.pres_de(np.asarray(p, float)[None]).items()}
        lin = self.lin = liens.Attirail("lin", teintures.corde_lin)
        nac = self.nacre = liens.Attirail("nacre", teintures.nacre, noeud=False)
        sol = self.sur_bottes
        # laçage : trois tours au mollet, une diagonale, la cheville, sous la cambrure
        for c in "lr":
            B = Bo.Botte(self.corps, c)
            p = B.trajet
            o = B.dehors(p)
            lin.corde(f"lacet_{c}", p, o, B.RAYON, p - o * B.RAYON, None, angle=27.0, pas=3.6)
            for k, (i, q) in enumerate(((2, (4.6, 5.8)), (len(p) - 3, (2.6, 3.4)))):
                t = p[min(i + 2, len(p) - 1)] - p[max(i - 2, 0)]
                lin.noue(f"lacet_{c}_{k + 1}", p[i], t, o[i], B.RAYON, sol, os_de(p[i]), q)
        # avant-bras gauche : deux liens passent par-dessus la coque
        rg = .21
        bl, mg = self.bras["l"], fusionne([self._maille(self.tunique), self.brassard.dense(.3)])
        t0, t1 = self.liens_bras[0], self.liens_bras[-1]
        M = Manchon(axe_bras(bl), mg.v, mg.t, t0 - 4, t1 + 4, lissage=(1.2, 1.5), porte=(3, 1))
        raide = dict(lowerarm_twist_01_l=.5, lowerarm_twist_02_l=.5)
        for k, (t, n, dep) in enumerate(((t0 + 1.9, 2.15, 1.9), (t1 - 2.0, 2.15, 1.7))):
            p, o, q = liens.tours(M, t, n, rg, dep, graine=k)
            lin.corde(f"lien_brassard_{k + 1}", p, o, rg, q, raide)
            lin.noue(f"lien_brassard_{k + 1}", p[3], p[6] - p[0], o[3], rg, self.sur_rigides, raide, (2.8, 3.6))
        # avant-bras droit : la corde tient les bandelettes, au poignet et sous le coude
        br, md = self.bras["r"], fusionne([self._maille(self.tunique), self.bandelettes.dense(.3)])
        M = Manchon(axe_bras(br), md.v, md.t, br.poignet - 24, br.poignet + 2, lissage=(1.2, 1.5))
        for k, (t, n, dep) in enumerate(((br.poignet - 5.2, 3.15, 1.2), (br.poignet - 17.4, 2.15, 1.5))):
            p, o, q = liens.tours(M, t, n, rg, dep, graine=7 + k)
            w = os_de(q[3])
            lin.corde(f"lien_bandelettes_{k + 1}", p, o, rg, q)
            lin.noue(f"lien_bandelettes_{k + 1}", p[3], p[6] - p[0], o[3], rg, self.sur_rigides, w, (3.0, 4.0))
        # tibia gauche
        J, mj = self.jambe["l"], fusionne([*self.bottes[:1], self.jambiere.dense(.3)])
        M = Manchon(axe_jambe(J), mj.v, mj.t, 13, 38, lissage=(1.2, 1.5), porte=(3, 1))
        raide = dict(calf_l=.5, calf_twist_01_l=.5)
        for k, (z, n, dep) in enumerate(((32.2, 2.15, 1.75), (18.6, 1.15, 1.95))):
            p, o, q = liens.tours(M, z, n, B.RAYON, dep, graine=11 + k)
            lin.corde(f"lien_jambiere_{k + 1}", p, o, B.RAYON, q, raide)
            lin.noue(f"lien_jambiere_{k + 1}", p[3], p[6] - p[0], o[3], B.RAYON, None, raide, (3.4, 4.4))
        # épaule : une sangle bouclée sous le bras
        self.sangle = sangle_bras(bl, self.tunique.x, self.tunique.f)
        # le cordon de nacre, son coulant à la hanche, huit centimètres de bout libre : aucun nœud au premier jour
        p, o = self.cordon
        r = .58
        nac.corde("cordon", p, o, r, p - o * r, None, angle=22.0, pas=4.0)
        i = int(np.argmin(np.abs(p[: len(p) * 2 // 3, 2] - 117.5)))
        t = unitaire(p[i + 3] - p[i - 3])
        x = unitaire(np.cross(o[i], t))
        self.objets["coulant"] = C.Pose(liens.coulant("coulant", r), np.column_stack([x, np.cross(t, x), t]), p[i] + o[i] * .05)
        s = np.linspace(0, 8.0, 33)
        g = np.array([0, 0, -1.0])
        lat = unitaire(np.cross(t, o[i]))
        lat = lat if lat[2] < 0 else -lat
        d = unitaire(lat * .8 + o[i] * .45)
        w = np.clip(s / 3.2, 0, 1)[:, None]
        v = d * (1 - w) + g * w
        v /= np.linalg.norm(v, axis=1, keepdims=True)
        c = p[i] + o[i] * .25 + np.vstack([np.zeros(3), np.cumsum(.5 * (v[1:] + v[:-1]) * .25, axis=0)])
        for _ in range(14):
            dist, n = self.sur_tunique.lit(c)
            c += n * np.clip(r * 1.05 - dist, 0, .6)[:, None]
        q = nac.corde("cordon_bout", c, np.broadcast_to(o[i], c.shape), r, None, os_de(c[0]), libre=True)
        rot, oo = q.bout(True)
        nac.bouts.ajoute(rot, oo, os_de(c[0]), r / liens.RAYON)
        return self

    @staticmethod
    def _maille(v):
        from personnages.maillage import Maillage

        return Maillage(v.x, v.f)


__all__ = ["Bretteur", "Memoire", "champ"]
