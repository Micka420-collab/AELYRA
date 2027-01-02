"""Ce qui est plein sur le vrai quai : personne n'y marche, aucune corde ne le traverse, aucune caméra n'y entre.

La carte (design/scenes/quai_releve.json) vient des modèles mêmes du quai, posés comme dans le niveau : les treuils, les haubans,
les auvents et les arbres y sont, alors qu'ils n'ont pas de collision dans Unreal. Elle est faite de cases : dix centimètres là
où l'on marche, vingt au-dessus. Une case pleine veut dire « il y a quelque chose ici », jamais « c'est vide à côté ».

Repère des gestes : mètres, x est, y sud, z en haut, zéro sur les planches. Numpy seul.
"""
import base64
import json
from pathlib import Path
import zlib

import numpy as np

RELEVE = Path(__file__).resolve().parents[2] / "design/scenes/quai_releve.json"


class Lieu:
    def __init__(self, releve=RELEVE):
        self.d = json.loads(Path(releve).read_text("utf-8"))
        self.etages = []
        for e in self.d["etages"]:
            n = e["taille"]
            dur, feuilles = (np.unpackbits(np.frombuffer(zlib.decompress(base64.b64decode("".join(e[c]))), np.uint8), count=int(np.prod(n))).reshape(n).astype(bool) for c in ("dur", "feuilles"))
            self.etages.append((np.array(e["origine"]), np.array(e["pas"]), np.array(n), dur, feuilles))
        self.boites = [(o[0], np.array(o[1:4]), np.array(o[4:7])) for o in self.d["objets"]]
        b = self.d["bord"]
        self.rambarde, self.dessus, self.fin = b["rambarde"], b["dessus"], b["fin_des_planches"]
        self._pave = next((s["nord_de"], s["z"]) for s in self.d["sols"] if "nord_de" in s)

    def sol(self, y):
        """Hauteur de ce que l'on a sous le pied : les planches, ou le dallage, trois centimètres et demi plus haut, côté rue."""
        nord, z = self._pave
        return z * np.clip((nord + .05 - np.asarray(y, float)) / .10, 0, 1)

    def plein(self, p, feuilles=False):
        """Pour chaque point, vrai s'il tombe dans une case pleine."""
        p = np.atleast_2d(np.asarray(p, float))
        r = np.zeros(len(p), bool)
        for o, pas, n, dur, mou in self.etages:
            i = np.floor((p - o) / pas).astype(int)
            bon = ((i >= 0) & (i < n)).all(1)
            q = i[bon].T
            r[bon] |= dur[tuple(q)] | (feuilles & mou[tuple(q)])
        return r

    def touche(self, p, rayon, feuilles=False):
        """Pour chaque point, vrai si une boule de ce rayon mord sur une case pleine (à une demi-case près)."""
        p = np.atleast_2d(np.asarray(p, float))
        k = np.linspace(-rayon, rayon, max(3, 2 * int(np.ceil(rayon / .1)) + 1))
        b = np.stack(np.meshgrid(k, k, k, indexing="ij"), -1).reshape(-1, 3)
        b = b[np.linalg.norm(b, axis=1) <= rayon * 1.001]
        return self.plein((p[:, None] + b).reshape(-1, 3), feuilles).reshape(len(p), -1).any(1)

    def segments(self, a, b, feuilles=True, pas=.07):
        """Pour chaque segment a→b, la part parcourue avant le premier plein (1 : rien en travers)."""
        a, b = (np.atleast_2d(np.asarray(q, float)) for q in (a, b))
        a, b = np.broadcast_arrays(a, b)
        n = max(2, int(np.ceil(np.linalg.norm(b - a, axis=1).max() / pas)))
        u = (np.arange(n) + .5) / n
        d = self.plein((a[:, None] + (b - a)[:, None] * u[:, None]).reshape(-1, 3), feuilles).reshape(len(a), n)
        return np.where(d.any(1), u[d.argmax(1)], 1.)

    def quoi(self, p, marge=.25):
        """Le nom de l'objet le plus petit dont la boîte contient ce point."""
        p = np.asarray(p, float)
        l = [(np.prod(b - a + .1), nom) for nom, a, b in self.boites if (p > a - marge).all() and (p < b + marge).all()]
        return min(l)[1] if l else "?"
