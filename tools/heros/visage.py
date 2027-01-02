"""Le visage des héros : une tête moyenne mesurée sur de vrais visages, et ce qui la fait varier.

Source : ICT Face Model Light (USC Institute for Creative Technologies), licence MIT, qui demande de garder
son avis de droits dans le jeu. On le clone à part, rien de ses données n'entre dans le dépôt (voir README.md).
Cent modes de forme tirés de relevés en lumière contrôlée, et 53 expressions nommées comme ARKit.

Un curseur n'est pas une bosse poussée à la main. C'est le plus petit déplacement, parmi les visages mesurés, qui
change une mesure (la largeur du nez, l'avancée du menton) sans toucher aux autres, et qui reste près de la zone
visée. Un mélange de curseurs reste donc un visage possible.

Repère de ce module : celui de l'atelier (centimètres, Z vers le haut, regard vers -Y, gauche du personnage en +X).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

# tranches du modèle : premiers et derniers sommets, puis faces (README du modèle)
PARTIES = {
    "visage": ((0, 9409), (0, 9230)), "crane": ((9409, 11248), (9230, 11144)), "bouche": ((11248, 13294), (11144, 13226)),
    "orbite_g": ((13294, 13678), (13226, 13630)), "orbite_d": ((13678, 14062), (13630, 14034)),
    "gencives": ((14062, 17039), (14034, 17006)), "dents": ((17039, 21451), (17006, 21496)),
    "oeil_g": ((21451, 23021), (21496, 23094)), "oeil_d": ((23021, 24591), (23094, 24692)),
    "larme_g": ((24591, 24795), (24692, 24855)), "larme_d": ((24795, 24999), (24855, 25018)),
    "lisiere_g": ((24999, 25023), (25018, 25033)), "lisiere_d": ((25023, 25047), (25033, 25048)),
    "ombre_g": ((25047, 25199), (25048, 25176)), "ombre_d": ((25199, 25351), (25176, 25304)),
    "cils_g": ((25351, 26035), (25304, 25844)), "cils_d": ((26035, 26719), (25844, 26384)),
}
NB_PEAU = 11248  # visage et crâne : ce que les mesures regardent

# 68 repères du visage, dans l'ordre Multi-PIE (README du modèle)
REPERES = np.array([
    1225, 1888, 1052, 367, 1719, 1722, 2199, 1447, 966, 3661, 4390, 3927, 3924, 2608, 3272, 4088, 3443, 268, 493, 1914,
    2044, 1401, 3615, 4240, 4114, 2734, 2509, 978, 4527, 4942, 4857, 1140, 2075, 1147, 4269, 3360, 1507, 1542, 1537, 1528,
    1518, 1511, 3742, 3751, 3756, 3721, 3725, 3732, 5708, 5695, 2081, 0, 4275, 6200, 6213, 6346, 6461, 5518, 5957, 5841,
    5702, 5711, 5533, 6216, 6207, 6470, 5517, 5966])


@dataclass(frozen=True)
class Mesure:
    """Une somme de coordonnées : (sommet, axe, poids). Linéaire, donc exacte pour tout mélange de modes."""

    termes: tuple[tuple[int, int, float], ...]
    centres: tuple[int, ...]  # où le curseur agit
    plein: float  # rayon d'effet entier, en cm
    nul: float  # au-delà, plus rien ne bouge
    course: float = 2.2  # écarts-types au dernier cran

    def de(self, v: np.ndarray):
        return sum(v[..., i, a] * p for i, a, p in self.termes)


def lisse(x, a, b):
    t = np.clip((np.asarray(x, dtype=np.float64) - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


class Visage:
    def __init__(self, dossier: str | Path, cache: str | Path | None = None):
        self.dossier = Path(dossier)
        licence = (self.dossier / "LICENSE").read_text(encoding="utf-8")
        if "MIT License" not in licence or "USC Institute for Creative Technologies" not in licence:
            raise RuntimeError("la licence MIT du modèle de visage n'est pas à côté des données : on s'arrête")
        cache = Path(cache) if cache else None
        if cache and cache.exists():
            with np.load(cache, allow_pickle=False) as d:
                self.__dict__.update({k: d[k] for k in d.files})
        else:
            self._lit()
            if cache:
                np.savez(cache, **{k: getattr(self, k) for k in ("v0", "vt", "f", "fuv", "modes", "formes", "noms_formes")})
        self.noms = [str(n) for n in self.noms_formes]
        self._mesures()

    # ---- lecture ---------------------------------------------------------------------------
    @staticmethod
    def _sommets(chemin: Path) -> np.ndarray:
        v = np.array([li.split()[1:4] for li in chemin.read_text().splitlines() if li.startswith("v ")], dtype=np.float64)
        return np.column_stack([v[:, 0], -v[:, 2], v[:, 1]])

    def _lit(self) -> None:
        d = self.dossier / "FaceXModel"
        vt, f, fuv = [], [], []
        for ligne in (d / "generic_neutral_mesh.obj").read_text().splitlines():
            t = ligne.split()
            if not t:
                continue
            if t[0] == "vt":
                vt.append([float(x) for x in t[1:3]])
            elif t[0] == "f":
                c = [s.split("/") for s in t[1:]]
                f.append([int(s[0]) - 1 for s in c] + [-1] * (4 - len(c)))
                fuv.append([int(s[1]) - 1 for s in c] + [-1] * (4 - len(c)))
        self.v0 = self._sommets(d / "generic_neutral_mesh.obj")
        self.vt, self.f, self.fuv = np.array(vt), np.array(f, dtype=np.int32), np.array(fuv, dtype=np.int32)
        self.modes = np.stack([self._sommets(p) - self.v0 for p in sorted(d.glob("identity*.obj"))]).astype(np.float32)
        formes = [p for p in sorted(d.glob("*.obj")) if not p.stem.startswith("identity") and p.stem != "generic_neutral_mesh"]
        self.formes = np.stack([self._sommets(p) - self.v0 for p in formes]).astype(np.float32)
        self.noms_formes = np.array([p.stem for p in formes])

    # ---- symétrie --------------------------------------------------------------------------
    def _miroir(self) -> np.ndarray:
        """Le sommet d'en face, partie par partie : des bords coïncident entre deux parties."""
        from scipy.spatial import cKDTree

        paire = {"orbite_g": "orbite_d", "oeil_g": "oeil_d", "larme_g": "larme_d", "lisiere_g": "lisiere_d", "ombre_g": "ombre_d", "cils_g": "cils_d"}
        paire |= {b: a for a, b in paire.items()}
        m = np.empty(len(self.v0), dtype=np.int64)
        for nom, ((a, b), _) in PARTIES.items():
            c, d = PARTIES[paire.get(nom, nom)][0]
            _, i = cKDTree(self.v0[c:d]).query(self.v0[a:b] * [-1, 1, 1])
            m[a:b] = i + c
        return m

    # ---- mesures ---------------------------------------------------------------------------
    def _pres(self, x, y, z) -> int:
        return int(np.argmin(np.linalg.norm(self.v0[:9409] - [x, y, z], axis=1)))

    def _mesures(self) -> None:
        self.miroir = self._miroir()
        m = self.modes
        anti = np.linalg.norm(m + m[:, self.miroir] * [-1, 1, 1], axis=(1, 2)) < 1e-2 * np.linalg.norm(m, axis=(1, 2)) + 1e-9
        self.symetriques = np.flatnonzero(~anti)
        self.de_travers = np.flatnonzero(anti)
        L, v = REPERES, self.v0

        def paire(g, d, axe, poids=1.0):  # écart entre deux sommets opposés
            return ((int(L[g]), axe, poids), (int(L[d]), axe, -poids))

        def moy(ids, axe, poids):
            return tuple((int(i), axe, poids / len(ids)) for i in ids)

        X, Y, Z = 0, 1, 2  # Y pointe vers l'arrière : « en avant » compte en -Y
        peau = v[:9409]
        joue = np.flatnonzero((peau[:, 2] > -0.5) & (peau[:, 2] < 1.5) & (peau[:, 1] < -3.5) & (peau[:, 1] > -7.0))
        zyg = int(joue[np.argmax(peau[joue, 0])])
        gon = int(L[12])
        creux = self._pres(5.2, -6.6, -2.6)  # le creux de la joue, sous la pommette
        tempe = self._pres(6.8, -5.0, 6.5)
        front = self._pres(0.0, -9.3, 9.6)
        oreille = int(np.argmax(np.where(peau[:, 1] > -3.5, peau[:, 0], -99)))
        o = lambda *i: tuple(int(self.miroir[k]) for k in i)  # noqa: E731
        M = {
            "head_width": Mesure(((zyg, X, .5), (tempe, X, .5)), (zyg, tempe, creux), 3.0, 10.0, 1.7),
            "forehead": Mesure(((front, Z, 1.0),) + moy(L[19:25], Z, -1.0), (front,), 3.5, 8.0),
            "brow_height": Mesure(moy(L[17:27], Z, 1.0) + moy(np.r_[L[36], L[39], L[42], L[45]], Z, -1.0), tuple(L[17:27]), 1.0, 3.2),
            "brow_angle": Mesure(moy(L[[17, 18, 25, 26]], Z, 1.0) + moy(L[20:24], Z, -1.0), tuple(L[17:27]), 1.0, 3.2),
            "brow_ridge": Mesure(moy(L[19:25], Y, -1.0) + ((front, Y, .5),) + moy(L[[38, 43]], Y, .5), tuple(L[17:27]), 1.0, 3.4),
            "eye_size": Mesure(moy(L[[37, 38, 43, 44]], Z, 1.0) + moy(L[[40, 41, 46, 47]], Z, -1.0), tuple(L[36:48]), 0.9, 2.2),
            "eye_spacing": Mesure(paire(42, 39, X), tuple(L[36:48]), 1.6, 4.0),
            "eye_angle": Mesure(moy(L[[36, 45]], Z, 1.0) + moy(L[[39, 42]], Z, -1.0), tuple(L[36:48]), 1.0, 2.6),
            "nose_length": Mesure(paire(27, 33, Z), tuple(L[27:36]), 1.4, 3.6, 1.5),
            "nose_width": Mesure(paire(35, 31, X), tuple(L[31:36]), 1.1, 2.6),
            "nose_bridge": Mesure(moy(L[[28, 29]], Y, -1.0) + moy(L[[27, 30]], Y, 1.0), tuple(L[27:30]), 0.9, 2.6),
            "nostrils": Mesure(paire(35, 31, X) + paire(32, 34, X) + moy(L[[32, 34]], Z, -1.0) + ((int(L[30]), Z, 1.0),), tuple(L[31:36]), 0.8, 1.9, 1.8),
            "nose_tip": Mesure(((int(L[30]), Z, 1.0), (int(L[33]), Z, -1.0)), (int(L[30]), int(L[33])), 0.9, 2.2),
            "cheekbones": Mesure(((zyg, X, .4), (zyg, Y, -.6), (creux, X, -.5), (creux, Y, .5)), (zyg,), 1.6, 4.2),
            "cheeks": Mesure(((creux, X, .7), (creux, Y, -.7)), (creux,), 1.6, 4.8, 1.7),
            "mouth_width": Mesure(paire(54, 48, X), tuple(L[48:68]), 0.9, 2.8),
            "upper_lip": Mesure(((int(L[51]), Z, 1.0), (int(L[62]), Z, -1.0)), tuple(L[49:54]), 0.7, 1.9),
            "lower_lip": Mesure(((int(L[66]), Z, 1.0), (int(L[57]), Z, -1.0)), tuple(L[55:60]), 0.7, 1.9),
            "mouth_corners": Mesure(moy(L[[48, 54]], Z, 1.0) + moy(L[[62, 66]], Z, -1.0), tuple(L[[48, 54]]), 0.8, 2.2),
            "jaw_width": Mesure(((gon, X, 1.0),), tuple(L[[3, 4, 5, 11, 12, 13]]), 2.2, 8.5, 1.8),
            "jaw_angle": Mesure(((gon, Z, -1.0), (gon, Y, 1.0)), tuple(L[[3, 4, 5, 11, 12, 13]]), 2.0, 8.0, 1.4),
            "chin_length": Mesure(paire(57, 8, Z), tuple(L[6:11]), 2.0, 5.0),
            "chin_forward": Mesure(((int(L[8]), Y, -1.0), (int(L[57]), Y, 1.0)), tuple(L[6:11]), 1.8, 5.5, 1.8),
            "chin_width": Mesure(paire(10, 6, X), tuple(L[6:11]), 1.6, 4.0),
            "ears": Mesure(((oreille, X, 1.0), (self._pres(7.36, -3.7, 3.7), X, -1.0)), (oreille,), 2.6, 5.0),
        }
        self.mesures = {k: Mesure(m_.termes, m_.centres + o(*m_.centres), m_.plein, m_.nul, m_.course) for k, m_ in M.items()}
        self.points = {"zyg": zyg, "gon": gon, "creux": creux, "tempe": tempe, "front": front, "oreille": oreille}
        sym = self.modes[self.symetriques].astype(np.float64)
        J = np.stack([m_.de(sym) for m_ in self.mesures.values()])
        self.ecart_type = dict(zip(self.mesures, np.linalg.norm(J, axis=1)))
        self._J = J

    def releve(self, v: np.ndarray) -> dict[str, float]:
        """Les mesures d'un visage, en écarts-types autour de la tête moyenne."""
        return {k: float((m.de(v) - m.de(self.v0)) / self.ecart_type[k]) for k, m in self.mesures.items()}

    # ---- visages et curseurs ---------------------------------------------------------------
    def visage(self, coefs: np.ndarray) -> np.ndarray:
        return self.v0 + np.tensordot(np.asarray(coefs, dtype=np.float64), self.modes, 1)

    def resout(self, voulu: dict[str, float], graine: int | None = None, caractere: float = 0.6, travers: float = 0.5) -> np.ndarray:
        """Coefficients du visage le plus courant qui a les mesures voulues (en écarts-types).

        `graine` lui donne un caractère : un tirage dans ce que les mesures ne fixent pas, et un peu de travers.
        """
        noms = list(self.mesures)
        k = [noms.index(n) for n in voulu]
        J = self._J[k] / np.array([self.ecart_type[n] for n in voulu])[:, None]
        c = np.zeros(self._J.shape[1])
        sortie = np.zeros(len(self.modes))
        if graine is not None:
            r = np.random.default_rng(graine)
            c = r.normal(size=len(c)) * caractere
            sortie[self.de_travers] = r.normal(size=len(self.de_travers)) * travers
        ecart = np.array([voulu[noms[i]] for i in k]) - J @ c
        c = c + J.T @ np.linalg.solve(J @ J.T + 1e-3 * np.eye(len(k)), ecart)
        sortie[self.symetriques] = c
        return sortie

    def masque(self, centres, plein, nul) -> np.ndarray:
        from scipy.spatial import cKDTree

        d, _ = cKDTree(self.v0[list(centres)]).query(self.v0)
        return 1.0 - lisse(d, plein, nul)

    def curseur(self, nom: str) -> np.ndarray:
        """Le déplacement de chaque sommet au cran le plus haut : `course` écarts-types de la mesure."""
        m = self.mesures[nom]
        course = m.course
        noms = list(self.mesures)
        w = self.masque(m.centres, m.plein, m.nul)
        pas = slice(0, NB_PEAU, 3)
        B = self.modes[self.symetriques][:, pas].astype(np.float64)
        dehors = (1.0 - w[pas])[None, :, None]
        Bw = (B * dehors).reshape(len(B), -1)
        H = np.eye(len(B)) * 0.15 + Bw @ Bw.T / 40.0
        s = np.array([self.ecart_type[n] for n in noms])
        J = self._J / s[:, None]
        # la mesure visée est imposée ; les autres, presque
        poids = np.where(np.array(noms) == nom, 1e-6, 0.08)
        Hi = np.linalg.solve(H, J.T)
        e = np.zeros(len(noms))
        e[noms.index(nom)] = course
        c = Hi @ np.linalg.solve(J @ Hi + np.diag(poids), e)
        d = np.tensordot(c, self.modes[self.symetriques].astype(np.float64), 1) * w[:, None]
        # le masque a rogné la mesure : on la rend
        gagne = m.de(d) / self.ecart_type[nom]
        return d * (course / gagne)

    def expression(self, poids: dict[str, float]) -> np.ndarray:
        d = np.zeros_like(self.v0)
        for n, p in poids.items():
            d += self.formes[self.noms.index(n)] * float(p)
        return d
