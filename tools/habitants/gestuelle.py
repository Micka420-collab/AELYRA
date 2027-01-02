"""Ce que chacun fait de ses mains, de ses yeux et de son visage, pendant la journée écrite par `journee.py`.

Trois pistes par personne, chacune à son rythme : les gestes (un seul à la fois), le regard (une personne, un endroit, ou rien),
l'humeur (ce que dit le visage). Une conversation a un tour de parole : un seul parle, les autres l'écoutent et le regardent, et
quand l'histoire est drôle, tout le monde rit. Celui qui est seul suit des yeux les gens qui passent devant lui.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

import numpy as np

from .journee import DEBUT, DT, JOUR, Acte, Journee, ecart
from .portees import PAS, Portees

# un geste qui n'est pas encore fabriqué est remplacé par son plus proche parent
SECOURS = {"s_assoit": None, "se_leve": None, "ramasse": None, "depose": None, "louche": "attend", "tape_mains": "attend_b", "flute": "attend_b", "violon": "assis", "luth": "attend", "cadre": "attend_b", "caisse": "attend",
           "hale": "attend", "essuie": "attend_b", "jette": "montre"}
REPOS = ["attend", "attend_b", "calme", "hanches", "bras_croises", "mains_dos"]
PARLE = {"parle": 5, "explique": 2, "raconte": 2, "mime": 1}
ASSIS = ("assis", "assis_songe", "assis_boit", "assis_parle", "assis_ramende")
# ce qu'on fait à la place d'un geste trop ample pour la place qu'on a ; le premier qui ne touche personne est pris
CALME = {**{g: ("ecoute", "hanches", "calme", "mains_dos") for g in ("parle", "explique", "raconte", "mime", "rit", "montre", "s_etire", "salue", "salue_b", "leve_tete", "tape_mains", "gambade", "sautille")},
         **{g: ("hanches", "mains_dos", "bras_croises", "calme", "ecoute") for g in ("attend", "attend_b", "ecoute", "hanches", "bras_croises", "mains_dos", "calme")},
         "vieux": ("calme", "mains_dos", "hanches"), "parle_assis": ("assis",), "assis_songe": ("assis", "assis_parle"), "assis_parle": ("assis_parle", "assis"), "assis_boit": ("assis",), "assis": ("assis",)}


@dataclass
class Jeu:
    """Un acte et ce qui s'y passe. Les heures sont celles de la journée, en secondes."""
    acte: Acte
    gestes: list = field(default_factory=list)          # (t, nom, allure, départ de 0 à 1)
    regards: list = field(default_factory=list)         # (t, None | ("p", rang) | ("l", x, y, z))
    humeurs: list = field(default_factory=list)         # (t, nom)
    objets: list = field(default_factory=list)          # (t, nom | None) : ce que tient la main


class Gestuelle:
    def __init__(self, J: Journee, graine=77):
        self.J, self.h = J, random.Random(graine)
        self.gens = J.gens
        self.jeux: list[list[Jeu]] = [[Jeu(a) for a in L] for L in J.actes]
        self.manies = []                                # chacun a ses poses à lui
        for p in self.gens:
            r = random.Random("pose " + p.id)
            L = r.sample(REPOS, 3)
            self.manies.append((["vieux"] + L[:1] if p.ancien else L) + ["attend"])
        self.parts = self._cadre()

    def duree(self, i, nom):
        return self.J.mes[self.gens[i].carrure][nom]["duree"]

    def _nom(self, i, nom):
        m = self.J.mes[self.gens[i].carrure]
        while nom is not None and nom not in m:
            nom = SECOURS.get(nom)
        return nom

    def _met(self, j: Jeu, i, t, nom, allure=None, depart=None):
        """Change de geste à l'heure dite ; rend la durée du geste, ou 0 s'il n'existe pas encore."""
        nom = self._nom(i, nom)
        if nom is None:
            return 0.0
        m = self.J.mes[self.gens[i].carrure][nom]
        allure = allure or self.h.uniform(0.92, 1.08)
        if j.gestes and abs(j.gestes[-1][0] - t) < 0.05:
            j.gestes.pop()
        if j.gestes and j.gestes[-1][1] == nom and m["boucle"]:
            return m["duree"] / allure
        j.gestes.append((t, nom, round(allure, 2), round(self.h.random(), 2) if depart is None and m["boucle"] else depart or 0.0))
        return m["duree"] / allure

    def _regarde(self, j: Jeu, t, cible):
        if j.regards and j.regards[-1][1] == cible:
            return
        if j.regards and abs(j.regards[-1][0] - t) < 0.05:
            j.regards.pop()
        j.regards.append((t, cible))

    def _mine(self, j: Jeu, t, nom):
        if not j.humeurs or j.humeurs[-1][1] != nom:
            j.humeurs.append((t, nom))

    # ---- qui est là, dans chaque groupe
    def _cadre(self):
        r = {}
        for i, L in enumerate(self.jeux):
            for j in L:
                a = j.acte
                if a.quoi == "reste" and a.groupe is not None:
                    r.setdefault(a.groupe, []).append((i, j))
        return r

    def joue(self):
        for g, G in self.J.groupes.items():
            L = self.parts.get(g, [])
            if G["type"] in ("causer", "conte"):
                self._conversation(G, L)
            elif G["type"] == "danser":
                self._danse(G, L)
            elif G["type"] == "jouer":
                self._jeu(G, L)
        self._etals()
        for i, L in enumerate(self.jeux):
            for k, j in enumerate(L):
                a = j.acte
                if a.quoi == "marche":
                    self._marche(i, j, L[k + 1] if k + 1 < len(L) else None)
                elif not j.gestes:
                    self._seul(i, j, a.t0, a.t1)
                if a.quoi == "reste" and a.place.siege is not None:
                    self._assise(i, j)
        self._coups_d_oeil()
        for i, L in enumerate(self.jeux):
            for j in L:
                self._nettoie(i, j)
        self.contacts = self._ecarte_les_bras()
        return self

    # ---- la place qu'il faut à chaque geste
    def _ecarte_les_bras(self, tours=10, marge=0.03):
        """Aucun bras n'entre dans le voisin : de deux gestes trop proches, le plus ample cède la place à un plus calme.

        Renvoie ce qui reste serré : (heure, qui, qui, geste, geste, mètres en trop)."""
        pt, n = Portees(), len(self.gens)
        T = np.arange(DEBUT, DEBUT + JOUR, PAS)
        pos = self.J.pos[np.minimum(np.rint((T - DEBUT) / DT).astype(int), self.J.N - 1), :n]
        cap = np.full((len(T), n), np.nan)
        lignes, seg = np.full((len(T), n), -1), np.full((len(T), n), -1)
        taille, liste = np.array([p.taille for p in self.gens]), []

        def rangee(i, nom, allure, depart, t):
            m = self.J.mes[self.gens[i].carrure][nom]
            return pt.rangees(self.gens[i].carrure, nom, depart * m["duree"] + (t - t[0] if len(t) else t) * allure, m["boucle"])

        for i, L in enumerate(self.jeux):
            for j in L:
                a = j.acte
                k0, k1 = np.searchsorted(T, [a.t0, a.t1])
                if a.quoi == "marche":
                    M = a.trace
                    cap[k0:k1, i] = np.degrees(np.interp(T[k0:k1], M[:, 0], np.unwrap(np.radians(M[:, 3]))))
                else:
                    cap[k0:k1, i] = a.place.cap
                for g, (t, nom, allure, depart) in enumerate(j.gestes):
                    q0, q1 = np.searchsorted(T, [t, j.gestes[g + 1][0] if g + 1 < len(j.gestes) else a.t1])
                    if q1 > q0:
                        lignes[q0:q1, i], seg[q0:q1, i] = rangee(i, nom, allure, depart, T[q0:q1]), len(liste)
                        liste.append((i, j, g, q0, q1))
        K, A, B = [], [], []
        for i in range(n):
            for j in range(i + 1, n):
                k = np.flatnonzero((np.hypot(pos[:, i, 0] - pos[:, j, 0], pos[:, i, 1] - pos[:, j, 1]) < 2.4) & (lignes[:, i] >= 0) & (lignes[:, j] >= 0))
                K.append(k), A.append(np.full(len(k), i)), B.append(np.full(len(k), j))
        if not K or not sum(map(len, K)):
            return []
        K, A, B = map(np.concatenate, (K, A, B))
        v = pos[K, B] - pos[K, A]
        d, th = np.hypot(v[:, 0], v[:, 1]), np.degrees(np.arctan2(v[:, 1], v[:, 0]))
        va, vb = th - cap[K, A], th + 180 - cap[K, B]
        ordre = np.argsort(K, kind="stable")
        K, A, B, d, va, vb = (x[ordre] for x in (K, A, B, d, va, vb))
        debuts = np.searchsorted(K, np.arange(len(T) + 1))

        def serre(z):
            """Mètres en trop pour ces rencontres, et la portée de chacun."""
            ra, rb = pt.vers(lignes[K[z], A[z]], va[z]) * taille[A[z]], pt.vers(lignes[K[z], B[z]], vb[z]) * taille[B[z]]
            return ra + rb + marge - d[z], ra, rb

        tout, fige = np.arange(len(K)), set()
        for _ in range(tours):
            e, ra, rb = serre(tout)
            z = np.flatnonzero(e > 0)
            pire = {}
            for q in z[np.argsort(-e[z])]:
                paire = [(ra[q], A[q]), (rb[q], B[q])]
                for _, i in sorted(paire, key=lambda x: (-x[0], x[1])):           # le plus ample d'abord
                    s = int(seg[K[q], i])
                    _, j, g, _, _ = liste[s]
                    if s not in fige and j.gestes[g][1] in CALME:
                        pire.setdefault(s, float(e[q]))
                        break
            if not pire:
                break
            for s in sorted(pire, key=lambda s: (-pire[s], s)):
                i, j, g, q0, q1 = liste[s]
                t, nom, allure, depart = j.gestes[g]
                z = np.arange(debuts[q0], debuts[q1])
                z = z[(A[z] == i) | (B[z] == i)]
                avant = lignes[q0:q1, i].copy()
                mieux, choix = float(np.clip(serre(z)[0], 0, None).sum()), None
                if mieux <= 0:
                    continue
                for c in CALME[nom]:
                    c = self._nom(i, c)
                    if c is None or (self.gens[i].carrure, c) not in pt:
                        continue
                    for dep in (0.0, 0.35, 0.7):
                        lignes[q0:q1, i] = rangee(i, c, 1.0, dep, T[q0:q1])
                        x = float(np.clip(serre(z)[0], 0, None).sum())
                        if x < mieux - 1e-6:
                            mieux, choix = x, (t, c, 1.0, dep)
                        if mieux <= 0:
                            break
                    if mieux <= 0:
                        break
                if choix is None:
                    lignes[q0:q1, i] = avant
                    fige.add(s)
                else:
                    j.gestes[g] = choix
                    lignes[q0:q1, i] = rangee(i, *choix[1:], T[q0:q1])
        e, _, _ = serre(tout)
        reste = {}
        for q in np.flatnonzero(e > 0):
            c = (int(seg[K[q], A[q]]), int(seg[K[q], B[q]]))
            if e[q] > reste.get(c, (0,))[0]:
                reste[c] = (float(e[q]), float(T[K[q]]))
        nom = lambda s: liste[s][1].gestes[liste[s][2]][1]
        return sorted(((round(t, 1), self.gens[liste[a][0]].id, self.gens[liste[b][0]].id, nom(a), nom(b), round(x, 2)) for (a, b), (x, t) in reste.items()), key=lambda r: -r[-1])

    def _nettoie(self, i, j: Jeu):
        """Rien avant ni après l'acte, aucun geste avorté, et jamais quelqu'un de figé au bout d'un geste qui ne boucle pas."""
        a, m = j.acte, self.J.mes[self.gens[i].carrure]
        G = []
        for g in sorted((g for g in j.gestes if g[0] < a.t1 - 0.5), key=lambda g: g[0]):
            t = max(g[0], a.t0)
            if G:
                u = G[-1]
                fin = u[0] + m[u[1]]["duree"] / u[2]
                if not m[u[1]]["boucle"] and t < fin - 0.1 and a.t1 - fin > 1.5:
                    t = fin                                   # on laisse finir un salut ou une main tendue
                if t - u[0] < 0.9:
                    t = u[0]
                    G.pop()
            if G and G[-1][1] == g[1] and m[g[1]]["boucle"]:
                continue
            G.append((t, *g[1:]))
        r = []
        for k, g in enumerate(G):
            r.append(g)
            fin, suite = g[0] + m[g[1]]["duree"] / g[2], G[k + 1][0] if k + 1 < len(G) else a.t1
            if not m[g[1]]["boucle"] and suite - fin > 0.25:
                r.append((fin, "attend" if not self.gens[i].ancien else "vieux", 1.0, 0.0))
        if r and r[0][0] > a.t0:
            r[0] = (a.t0, *r[0][1:])
        j.gestes = r or [(a.t0, "attend", 1.0, 0.0)]
        for nom in ("regards", "humeurs", "objets"):
            P = []
            for x in sorted(getattr(j, nom), key=lambda x: x[0]):
                x = (min(max(x[0], a.t0), a.t1), x[1])
                if P and (P[-1][1] == x[1] or x[0] - P[-1][0] < 0.12):
                    if P[-1][1] != x[1]:
                        P[-1] = (P[-1][0], x[1])
                    continue
                P.append(x)
            setattr(j, nom, P)

    # ---- seul
    def _repos(self, i, j, t, t1, choix=None):
        """Passe d'une pose à l'autre, sans hâte, jusqu'à t1."""
        choix = choix or self.manies[i]
        while t < t1 - 1.5:
            nom = self.h.choice(choix)
            d = self._met(j, i, t, nom) or 3.0
            m = self.J.mes[self.gens[i].carrure][self._nom(i, nom) or "attend"]
            t += d if not m["boucle"] else max(4.0, d * self.h.choice((0.5, 0.75, 1.0, 1.0, 1.5)))
            if not m["boucle"] and t < t1:
                self._met(j, i, t, "attend")
                t += self.h.uniform(2.5, 6.0)

    def _seul(self, i, j: Jeu, t, t1):
        a, e, p = j.acte, j.acte.envie, self.gens[i]
        lieu, _, arg = a.place.lieu.partition(":")
        x, y = a.place.x, a.place.y
        devant = lambda d, z: ("l", round(x + d * math.cos(math.radians(a.place.cap)), 2), round(y + d * math.sin(math.radians(a.place.cap)), 2), z)
        if a.place.siege is not None:
            return                                          # traité avec les sièges
        if lieu == "lisse":                                 # la mer, et le géant au loin
            self._repos(i, j, t, t1, ["calme", "mains_dos", "hanches", "bras_croises", "leve_tete", *self.manies[i][:1]])
            while t < t1 - 3:
                self._regarde(j, t, ("l", round(x + self.h.uniform(-30, 30), 1), round(y - 60.0, 1), self.h.uniform(76, 92)) if self.h.random() < 0.7 else None)
                t += self.h.uniform(4, 9)
        elif e == "soupe" and a.role == "mange":
            self._repos(i, j, t, t1, ["boit", "boit", "boit", "attend_b"])
            j.objets.append((t, "ecuelle"))
            j.objets.append((t1 - 0.4, None))
        elif e == "soupe":
            self._regarde(j, t, ("l", -146.5, -10.4, 79.2))
            self._repos(i, j, t, t1, ["attend", "attend_b", "bras_croises", "hanches"] if a.role == "queue" else ["attend_b", "ecoute"])
        elif lieu == "vitrine" or e == "vitrine":
            self._regarde(j, t, devant(1.6, 79.2 + self.h.uniform(-0.3, 0.3)))
            self._repos(i, j, t, t1, ["attend_b", "calme", "mains_dos", "hanches"])
            if t1 - t > 9 and self.h.random() < 0.5:
                self._intercale(i, j, t + self.h.uniform(3, 5), "montre")
        elif lieu == "ronde" and arg == "lanternes":        # elle allume les lanternes des arches, une à une
            self._met(j, i, t + 0.3, "accroche")
            self._regarde(j, t, devant(0.5, 80.3))
        elif lieu == "ronde":
            self._repos(i, j, t, t1, ["hanches", "mains_dos", "calme"])
        elif lieu == "pile":
            self._caisse(i, j, t, t1)
        elif lieu == "poste" or lieu == "etal":
            self._metier(i, j, t, t1, arg, devant)
        elif lieu == "arc":                                 # devant les musiciens : on bat la mesure, on sourit
            self._repos(i, j, t, t1, ["tape_mains", "attend_b", "calme", "hanches", "bras_croises"] if p.carrure != "enfant" else ["tape_mains", "sautille", "attend_b"])
            self._mine(j, t, "sourit")
            while t < t1 - 2:
                self._regarde(j, t, ("l", -128.5, round(self.h.uniform(-8.4, -3.7), 1), 79.4))
                t += self.h.uniform(5, 12)
        else:
            self._repos(i, j, t, t1)

    def _intercale(self, i, j, t, nom):
        """Glisse un geste bref au milieu d'une pose, puis revient à la pose."""
        d = self.J.mes[self.gens[i].carrure].get(self._nom(i, nom) or "", {}).get("duree")
        if not d or t + d > j.acte.t1 - 0.6 or not j.gestes:
            return 0.0
        avant = [g for g in j.gestes if g[0] <= t]
        apres = [g for g in j.gestes if g[0] > t + d]
        if not avant:
            return 0.0
        retour = avant[-1] if not [g for g in j.gestes if t < g[0] <= t + d] else [g for g in j.gestes if g[0] <= t + d][-1]
        j.gestes[:] = avant + [(t, self._nom(i, nom), 1.0, 0.0)] + ([(t + d, retour[1], retour[2], round(self.h.random(), 2))] if not apres or apres[0][0] > t + d + 0.8 else []) + apres
        return d

    def _metier(self, i, j, t, t1, arg, devant):
        """Ceux qui travaillent : on range, on appelle, on note, on surveille ; puis on souffle."""
        G = {"maree": ["marchande", "hanches", "montre", "attend_b"], "etoffes": ["attend_b", "montre", "hanches", "explique", "mains_dos"], "beignets": ["louche", "louche", "attend_b", "hanches"],
             "lanternes": ["accroche", "attend_b", "hanches", "accroche_b"], "marmite": ["louche", "louche", "louche", "hanches", "s_etire"], "registre": ["ecrit", "ecrit", "attend_b", "mains_dos", "leve_tete"],
             "comptoir_chope": ["essuie", "essuie", "hanches", "attend_b"], "voile": ["attend_b", "hanches", "ecoute", "calme"], "quart": ["hanches", "montre", "mains_dos", "bras_croises", "leve_tete"],
             "jardin": ["attend_b", "hanches", "s_etire", "calme"], "phare": ["leve_tete", "hanches", "montre", "calme", "bras_croises"], "cordages": ["hanches", "calme", "attend_b", "leve_tete"],
             "garde_gauche": ["attend", "mains_dos", "attend", "hanches"], "garde_droite": ["attend", "mains_dos", "attend", "bras_croises"],
             "musique_flute": ["flute"], "musique_luth": ["luth"], "musique_cadre": ["cadre"], "musique_caisse": ["caisse"]}.get(arg)
        if arg.startswith("musique"):
            self._met(j, i, t, G[0], 1.0, 0.0)
            self._mine(j, t, "sourit" if self.h.random() < 0.5 else "songe")
            return
        self._repos(i, j, t, t1, G or self.manies[i])
        if arg in ("marmite", "registre", "voile", "beignets", "comptoir_chope"):      # les yeux vont de l'ouvrage aux gens
            while t < t1 - 3:
                self._regarde(j, t, devant(0.6, 78.9))
                t += self.h.uniform(5, 10)
                self._regarde(j, t, None)
                t += self.h.uniform(2, 5)

    def _caisse(self, i, j, t, t1):
        a = j.acte
        nom = "ramasse" if a.role == "prend" else "depose"
        if not self._met(j, i, t, nom, 1.0, 0.0):
            self._met(j, i, t, "attend_b" if a.role == "prend" else "s_etire", 1.0, 0.0)
        self._mine(j, t, "effort")
        j.objets.append((t + 1.3, "caisse" if a.role == "prend" else None))

    def _marche(self, i, j: Jeu, suite):
        a, p = j.acte, self.gens[i]
        m = self.J.mes[p.carrure][a.allure]
        j.gestes.append((a.t0, a.allure, round(a.vitesse / (m["vitesse"] / 100 * p.taille), 3), round(self.h.random(), 2)))
        if a.objet:
            j.objets.append((a.t0, a.objet))
        if a.objet == "caisse":
            self._mine(j, a.t0, "effort")
        elif a.allure in ("court", "court_vite"):
            self._mine(j, a.t0, "rit")
        if suite is not None and a.t1 - a.t0 > 5 and a.groupe is not None:          # en arrivant, on regarde déjà ceux qu'on rejoint
            autres = [(k, q) for k, q in self.parts.get(a.groupe, []) if k != i and q.acte.t0 < a.t1]
            if autres:
                k = min(autres, key=lambda o: math.hypot(o[1].acte.place.x - a.place.x, o[1].acte.place.y - a.place.y))[0]
                self._regarde(j, a.t1 - 2.6, ("p", k))
                self._mine(j, a.t1 - 1.8, "sourit")

    # ---- assis
    def _assise(self, i, j: Jeu):
        """S'assoit, fait ce qu'on fait assis, se relève avant de repartir."""
        a, p = j.acte, self.gens[i]
        haut = a.place.siege > 55
        d0 = self.duree(i, "s_assoit") if not haut and self._nom(i, "s_assoit") else 0.0
        d1 = self.duree(i, "se_leve") if not haut and self._nom(i, "se_leve") else 0.0
        j.gestes.clear()
        if d0:
            self._met(j, i, a.t0, "s_assoit", 1.0, 0.0)
        t, t1 = a.t0 + d0, a.t1 - d1
        lieu = a.place.lieu.partition(":")[2]
        if haut:
            L = ["assis_parle"]
        elif lieu == "tabouret_pecheur":
            L = ["assis_ramende"]
        elif lieu == "tabouret_violon":
            L = ["violon"]
        elif lieu == "tabouret_registre":
            L = ["assis", "assis_songe", "assis"]
        elif a.envie == "soupe":
            L = ["assis_boit", "assis_boit", "assis"]
            j.objets += [(a.t0, "ecuelle"), (t1, None)]
        else:
            L = ["assis", "assis_songe", "assis", "assis_ramende"] if p.ancien else ["assis", "assis_songe", "assis"]
            L = [x for x in L if x != "assis_ramende"]
        while t < t1 - 2:
            self._met(j, i, t, self.h.choice(L))
            t += self.h.uniform(9, 24)
        if d1:
            self._met(j, i, t1, "se_leve", 1.0, 0.0)
        voisins = [q.rang for q in self.gens if q.rang != i and any(k.acte.quoi == "reste" and k.acte.place.lieu == a.place.lieu and k.acte.t0 < a.t1 - 8 and k.acte.t1 > a.t0 + 8 for k in self.jeux[q.rang])]
        if voisins and not haut:                              # à deux sur un banc, on se parle
            v = voisins[0]
            b = next(k.acte for k in self.jeux[v] if k.acte.quoi == "reste" and k.acte.place.lieu == a.place.lieu and k.acte.t0 < a.t1 - 8 and k.acte.t1 > a.t0 + 8)
            t, fin = max(a.t0, b.t0) + 3, min(a.t1, b.t1) - 2
            tour = i < v
            while t < fin:                                    # l'un après l'autre, sur la même horloge
                self._regarde(j, t, ("p", v))
                self._mine(j, t, "parle" if tour else "ecoute")
                tour = not tour
                t += 6.0
            self._regarde(j, fin, None)
            self._mine(j, fin, "calme")

    # ---- à plusieurs
    def _conversation(self, G, L):
        if len(L) < 2:
            return
        conte = G["type"] == "conte"
        la = {i: (j.acte.t0, j.acte.t1) for i, j in L}
        J = dict(L)
        centre = (G["x"], G["y"])
        for i, j in L:                                        # en attendant les autres, puis le bonjour
            t0 = la[i][0]
            autres = sorted((la[k][0], k) for k in la if k != i)
            if conte and i != L[0][0]:
                self._met(j, i, t0 + 0.2, "assis_sol")
                continue
            self._met(j, i, t0, self.manies[i][0])
            deja = [k for s, k in autres if s < t0]
            if deja:
                self._regarde(j, t0, ("p", deja[-1]))
                if self.h.random() < 0.75:
                    d = self._met(j, i, t0 + 0.25, "salue_b", 1.0, 0.0)
                    self._met(j, i, t0 + 0.25 + (d or 1.7), self.manies[i][0])
                self._mine(j, t0, "sourit")
            for s, k in autres:
                if s > t0 + 0.5 and s < G["debut"] + 30:
                    self._regarde(j, s - 2.5, ("p", k))
                    self._mine(j, s - 1.5, "sourit")
        t, dernier = G["debut"] + 1.6, None
        while t < G["fin"] - 3.5:
            presents = [i for i, (a, b) in la.items() if a <= t and b > t + 4]
            if len(presents) < 2:
                t += 2.0
                continue
            C = [i for i in presents if i != dernier] or presents
            if conte:
                qui = L[0][0] if L[0][0] in presents and (dernier != L[0][0] or self.h.random() < 0.75) else self.h.choice(C)
            else:
                qui = self.h.choices(C, [0.5 if self.gens[i].carrure == "enfant" else 1.0 for i in C])[0]
            enfant_assis = conte and qui != L[0][0]
            style = "assis_sol" if enfant_assis else self.h.choices(list(PARLE), PARLE.values())[0] if not conte else self.h.choice(("raconte", "explique", "mime"))
            d = 3.0 if enfant_assis else self.duree(qui, style)
            d = min(d * self.h.choice((0.6, 1.0, 1.0)) if d > 8 else d, la[qui][1] - t - 1.0, G["fin"] - t)
            if d < 2.5:
                t += 2.0
                continue
            self._met(J[qui], qui, t, style, None, 0.0)
            self._mine(J[qui], t, "parle")
            s = t
            while s < t + d - 0.8:                            # celui qui parle va de l'un à l'autre
                self._regarde(J[qui], s, ("p", self.h.choice([i for i in presents if i != qui])))
                s += self.h.uniform(2.2, 4.5)
            for i in presents:
                if i == qui:
                    continue
                r = t + self.h.uniform(0.15, 0.7)             # chacun met son temps à tourner la tête
                self._regarde(J[i], r, ("p", qui))
                self._mine(J[i], r, "ecoute")
                if not (conte and i != L[0][0]) and self.h.random() < 0.55:
                    self._met(J[i], i, r + self.h.uniform(0, 1.5), self.h.choice([*self.manies[i], "ecoute", "ecoute"]))
            t += d
            drole = style in ("raconte", "mime") and self.h.random() < 0.6 or self.h.random() < 0.12
            if drole and t < G["fin"] - 5:
                e = self.h.uniform(2.8, 4.6)
                for i in presents:
                    r = t - self.h.uniform(-0.5, 0.3)
                    if not (conte and i != L[0][0]):
                        self._met(J[i], i, r, "rit")
                    self._mine(J[i], r, "rit")
                t += e
                for i in presents:
                    if not (conte and i != L[0][0]):
                        self._met(J[i], i, t + self.h.uniform(0, 0.6), self.h.choice(self.manies[i]))
                    self._mine(J[i], t, "sourit")
            else:
                self._met(J[qui], qui, t, self.h.choice(self.manies[qui])) if not enfant_assis else None
                self._mine(J[qui], t, "calme")
            dernier = qui
            t += self.h.uniform(0.2, 1.1)
        for i, j in L:                                        # on se quitte
            fin = la[i][1]
            self._mine(j, max(G["fin"] - 1.0, la[i][0]), "sourit")
            if not (conte and i != L[0][0]) and self.h.random() < 0.6 and fin - G["fin"] > 1.9:
                self._met(j, i, fin - 1.9, "salue_b", 1.0, 0.0)
            self._regarde(j, max(fin - 0.3, la[i][0] + 0.1), None)
        del centre

    def _danse(self, G, L):
        for i, j in L:
            self._met(j, i, j.acte.t0, "attend_b")
            self._met(j, i, G["debut"] + 0.4, "danse", 1.0, 0.0)
            self._mine(j, j.acte.t0, "sourit")
            for k, _ in L:
                if k != i:
                    self._regarde(j, j.acte.t0, ("p", k))

    def _jeu(self, G, L):
        for i, j in L:
            a = j.acte
            if a.role == "rassemble":
                self._met(j, i, a.t0, self.h.choice(("sautille", "attend_b")))
                self._mine(j, a.t0, "sourit")
            else:                                             # hors d'haleine, et hilare
                self._met(j, i, a.t0, self.h.choice(("rit", "hanches")))
                self._mine(j, a.t0, "rit")
                if a.t1 - a.t0 > 8:
                    self._met(j, i, a.t0 + 5, self.h.choice(("hanches", "rit", "sautille")))
            k = min((q for q, _ in L if q != i), default=None)
            if k is not None:
                self._regarde(j, a.t0, ("p", k))

    # ---- acheter et vendre
    def _etals(self):
        ventes = {}
        for i, L in enumerate(self.jeux):
            for j in L:
                a = j.acte
                if a.quoi == "reste" and a.place.lieu.startswith("client:"):
                    ventes.setdefault(a.place.lieu[7:], []).append((a.t0, a.t1, i, j))
        for n, V in ventes.items():
            etal = self.J.lieux.etals[n]["tient"]
            tenu = [(j.acte.t0, j.acte.t1, i, j) for i, L in enumerate(self.jeux) for j in L if j.acte.quoi == "reste" and j.acte.place.lieu == "etal:" + n]
            occupe = []                                       # le marchand ne sert qu'une personne à la fois
            for t0, t1, i, j in sorted(V, key=lambda v: v[:3]):
                marchand = next((m for a, b, m, k in tenu if a <= t0 + 4 and b > t0 + 2), None)
                s = max([t0, *[b for b in occupe if b > t0]])
                if marchand is None or t1 - s < 9:
                    self._regarde(j, t0, ("l", round(etal.x, 2), round(etal.y + 1.2, 2), 79.0))
                    self._repos(i, j, t0, t1, ["attend_b", "calme", "montre", "hanches"])
                    continue
                if s > t0 + 1:                                # quelqu'un est avant : on regarde l'étal
                    self._regarde(j, t0, ("l", round(etal.x, 2), round(etal.y + 1.2, 2), 79.0))
                    self._repos(i, j, t0, s, ["attend_b", "calme", "hanches"])
                occupe.append(t1)
                self._vente(i, j, marchand, s, t1)

    def _a(self, i, t):
        """Le jeu en cours de quelqu'un à cette heure."""
        return next((j for j in self.jeux[i] if j.acte.t0 <= t < j.acte.t1 and j.acte.quoi == "reste"), None)

    def _vente(self, i, j, m, s, t1):
        """Bonjour, on montre, on discute le prix, on paie."""
        def fait(qui, t, nom, **k):
            q = j if qui == i else self._a(m, t)
            if q is not None:
                self._ajoute(qui, q, t, nom, **k)
        def voit(qui, t, cible, mine=None):
            q = j if qui == i else self._a(m, t)
            if q is not None:
                self._glisse(q.regards, (t, cible))
                if mine:
                    self._glisse(q.humeurs, (t, mine))
        voit(i, s, ("p", m), "sourit")
        voit(m, s - 0.8 if self._a(m, s - 0.8) is self._a(m, s) else s, ("p", i), "sourit")
        fait(m, s, "salue_b", depart=0.0)
        fait(i, s, "attend_b")
        fait(m, s + 1.8, self.h.choice(("attend", "hanches")))
        t = s + self.h.uniform(2.0, 3.2)
        fait(i, t, "montre", depart=0.0)
        voit(i, t, ("l", round(j.acte.place.x + self.h.uniform(-.6, .6), 2), round(j.acte.place.y - 1.3, 2), 79.0), "parle")
        t += 3.6
        fait(i, t, "ecoute")
        voit(i, t, ("p", m), "ecoute")
        paie = t1 - min(self.duree(i, "paie"), (t1 - t) * 0.55)
        while t < paie - 1:                                   # chacun son tour, puis l'affaire est faite
            fait(m, t, self.h.choice(("marchande", "parle", "explique")), depart=0.0)
            voit(m, t, ("p", i), "parle")
            d = min(self.h.uniform(3.5, 6.0), paie - t)
            t += d
            if t < paie - 3:
                fait(m, t, "attend_b")
                voit(m, t, ("p", i), "ecoute")
                fait(i, t, self.h.choice(("parle", "marchande")), depart=0.0)
                voit(i, t, ("p", m), "parle")
                t += self.h.uniform(2.8, 4.5)
                fait(i, t, "ecoute")
                voit(i, t, ("p", m), "ecoute")
        fait(i, paie, "paie", depart=0.0)
        voit(i, paie, None, "calme")
        voit(i, t1 - 2.0, ("p", m), "sourit")
        fait(m, paie, self.h.choice(("attend_b", "ecoute")))
        fait(m, t1, self.h.choice(self.manies[m]))
        voit(m, t1 + 0.5, None, "calme")

    def _ajoute(self, i, j, t, nom, allure=None, depart=None):
        """Comme `_met`, mais à sa place dans une piste déjà commencée."""
        nom = self._nom(i, nom)
        if nom is None or not j.acte.t0 - 0.01 <= t < j.acte.t1:
            return
        m = self.J.mes[self.gens[i].carrure][nom]
        g = (t, nom, round(allure or self.h.uniform(0.94, 1.06), 2), depart if depart is not None else round(self.h.random(), 2) if m["boucle"] else 0.0)
        if not j.gestes and t > j.acte.t0 + 0.05:
            self._seul_avant(i, j, t)
        j.gestes[:] = sorted([x for x in j.gestes if abs(x[0] - t) > 0.05] + [g], key=lambda x: x[0])

    def _seul_avant(self, i, j, t):
        """Un marchand a sa vie avant le premier client."""
        vrai = j.acte.t1
        self._seul(i, j, j.acte.t0, t)
        j.acte.t1 = vrai

    @staticmethod
    def _glisse(piste, x):
        piste[:] = sorted([y for y in piste if abs(y[0] - x[0]) > 0.05] + [x], key=lambda y: y[0])

    # ---- suivre des yeux
    def _coups_d_oeil(self):
        """Celui qui n'a personne à qui parler regarde passer les autres, et salue ses amis."""
        K = int(JOUR / DT)
        Q = self.J.pos[:K, :self.J.n]
        V = np.zeros(Q.shape[:2])
        V[1:] = np.hypot(*np.moveaxis(np.diff(Q, axis=0), 2, 0)) / DT
        for i, L in enumerate(self.jeux):
            p = self.gens[i]
            for j in L:
                a = j.acte
                if a.quoi != "reste" or a.groupe is not None or a.t1 - a.t0 < 5 or a.place.lieu.startswith(("client", "pile", "arc")) or a.role == "servi":
                    continue
                k0, k1 = int((a.t0 + 1.5 - DEBUT) / DT), min(int((a.t1 - 2.5 - DEBUT) / DT), K - 1)
                if k1 <= k0:
                    continue
                dx, dy = Q[k0:k1, :, 0] - a.place.x, Q[k0:k1, :, 1] - a.place.y
                with np.errstate(invalid="ignore"):
                    pres = (np.hypot(dx, dy) < 4.6) & (np.abs(ecart(np.degrees(np.arctan2(dy, dx)) - a.place.cap)) < 72) & (V[k0:k1] > 0.4)
                pres[:, i] = False
                t = a.t0 + 1.5
                while t < a.t1 - 2.5:
                    k = int((t - DEBUT) / DT) - k0
                    if not 0 <= k < len(pres):
                        break
                    qui = np.flatnonzero(pres[k])
                    if not len(qui):
                        suite = np.flatnonzero(pres[k:].any(1))
                        if not len(suite):
                            break
                        t += max(suite[0] * DT, DT)
                        continue
                    q = int(self.h.choice(list(qui)))
                    d = self.h.uniform(1.3, 3.2)
                    if self.h.random() < 0.7:
                        fin = min(t + d, a.t1 - 0.4)
                        avant = [r for r in j.regards if r[0] <= t]
                        j.regards[:] = avant + [(t, ("p", q))] + [(fin, avant[-1][1] if avant else None)] + [r for r in j.regards if r[0] > fin + 0.05]
                        ami = self.gens[q].id in p.amis or p.id in self.gens[q].amis
                        if ami and a.place.siege is None and self.h.random() < 0.6:
                            if self._intercale(i, j, t + 0.3, "salue_b"):
                                self._glisse(j.humeurs, (t, "sourit"))
                                self._glisse(j.humeurs, (fin + 1.0, "calme"))
                    t += d + self.h.uniform(2.0, 7.0)


def noms_de_gestes(jeux) -> set:
    return {g[1] for L in jeux for j in L for g in j.gestes}


__all__ = ["Gestuelle", "Jeu", "noms_de_gestes", "ASSIS"]
