"""Jusqu'où vont les bras : la place que prend un corps, geste par geste, dans vingt-quatre directions.

Deux personnes qui se parlent à un mètre ne se touchent pas tant qu'elles se tiennent droites ; qu'une main s'ouvre, et elle
entre dans l'épaule d'en face. Pour chaque geste et chaque demi-seconde, `portees.json` garde la distance la plus grande atteinte
par le corps (mains, coudes, genoux, habits compris) dans chaque direction. C'est une enveloppe : on n'en retrouve pas le
mouvement d'origine. La journée s'en sert pour qu'aucun geste ne touche un voisin.

    python -m tools.habitants.portees --clips DOSSIER --repos DOSSIER      (refait le fichier ; demande les gestes fabriqués)
"""
from __future__ import annotations

import argparse
import base64
import json
import zlib
from pathlib import Path

import numpy as np

ICI = Path(__file__).resolve().parent
FICHIER = ICI / "portees.json"
SECTEURS, PAS = 24, 0.5
# ce qui dépasse du squelette : (os, os, rayon en cm, étoffe comprise)
CORPS = [("pelvis", "spine_03", 17), ("spine_03", "neck_01", 15), ("neck_01", "head", 8), ("upperarm", "lowerarm", 6.5), ("lowerarm", "hand", 5.5), ("hand", "middle_03", 3.5),
         ("thigh", "calf", 9), ("calf", "foot", 6.5), ("foot", "ball", 5)]


def mesure(P: np.ndarray, noms: list, ips: float, recul=0.0) -> np.ndarray:
    """`P` (images, os, 3), la personne regarde vers −y, sa gauche vers +x, en cm. Renvoie (tranches, SECTEURS) en cm."""
    k = {n: i for i, n in enumerate(noms)}
    paires = [(k[a], k[b], r) for a, b, r in CORPS if a in k] + [(k[f"{a}_{c}"], k[f"{b}_{c}"], r) for a, b, r in CORPS if f"{a}_l" in k for c in "lr"]
    u = np.linspace(0, 1, 5)[:, None]
    X = np.concatenate([P[:, a, None] * (1 - u) + P[:, b, None] * u for a, b, _ in paires], 1)
    R = np.repeat([r for *_, r in paires], len(u)).astype(float)
    avant, gauche = -(X[..., 1] + recul), X[..., 0]
    d = np.hypot(avant, gauche)
    th = np.degrees(np.arctan2(gauche, avant))
    demi = np.where(d > R, np.degrees(np.arcsin(np.clip(R / np.maximum(d, 1e-6), 0, 1))), 180.0)
    c = (np.arange(SECTEURS) + 0.5) * 360 / SECTEURS - 180
    ecart = np.abs((th[..., None] - c + 180) % 360 - 180)
    touche = ecart <= demi[..., None] + 180 / SECTEURS
    porte = np.where(touche, (d + R)[..., None], 0.0).max(1)                     # (images, SECTEURS)
    n = max(int(np.ceil(len(P) / ips / PAS)), 1)
    T = np.zeros((n, SECTEURS))
    for s in range(n):
        a, b = int((s * PAS - 0.2) * ips), int(np.ceil(((s + 1) * PAS + 0.2) * ips))
        T[s] = porte[np.arange(a, b + 1) % len(P)].max(0)
    return np.ceil(T).clip(0, 255).astype(np.uint8)


class Portees:
    """Le fichier relu. Les rangées de tous les gestes sont bout à bout : une seule table à lire, même pour une journée entière."""

    def __init__(self, d=None):
        d = d or json.loads(FICHIER.read_text(encoding="utf-8"))
        if d["secteurs"] != SECTEURS or d["pas"] != PAS:
            raise ValueError("portées d'un autre format")
        L, self.debut, self.tranches, n = [], {}, {}, 0
        for car, G in d["carrures"].items():
            for g, t in G.items():
                q = np.frombuffer(zlib.decompress(base64.b64decode(t)), np.uint8).reshape(-1, SECTEURS)
                self.debut[car, g], self.tranches[car, g], n = n, len(q), n + len(q)
                L.append(q)
        self.table = np.concatenate(L).astype(np.float32) / 100.0

    def __contains__(self, cle):
        return cle in self.debut

    def rangees(self, carrure, geste, secondes, boucle=True):
        """Ligne de la table pour chaque instant du geste (secondes depuis son début, à son allure normale)."""
        k = np.floor(np.asarray(secondes, float) / PAS).astype(int)
        n = self.tranches[carrure, geste]
        return self.debut[carrure, geste] + (k % n if boucle else np.clip(k, 0, n - 1))

    def vers(self, rangees, angle):
        """Portée (m, pour une taille de 1) dans la direction `angle`, en degrés depuis le regard, la gauche positive."""
        s = np.floor(((np.asarray(angle, float) + 180) % 360) * SECTEURS / 360).astype(int) % SECTEURS
        return self.table[rangees, s]


def fabrique(clips, repos) -> dict:
    """Mesure tous les gestes fabriqués : `clips` = dossier de {carrure}_{geste}.pkl, `repos` = {carrure: Ossature}."""
    import pickle
    from .gestes import IPS
    from .squelette import NOMS
    mes = json.loads((ICI / "mesures_gestes.json").read_text(encoding="utf-8"))
    r = {}
    for f in sorted(Path(clips).glob("*.pkl")):
        car, g = f.stem.split("_", 1)
        c = pickle.loads(f.read_bytes())
        P = np.stack([repos[car].place(c.rot[k], c.bassin[k], None) for k in range(len(c.rot))])
        t = mesure(P, list(NOMS), IPS, mes[car].get(g, {}).get("pieds", 0.0))
        r.setdefault(car, {})[g] = base64.b64encode(zlib.compress(t.tobytes(), 9)).decode()
    return {"note": "Portée du corps en cm : 24 directions, une ligne par demi-seconde. Refait par tools/habitants/portees.py.", "secteurs": SECTEURS, "pas": PAS, "carrures": r}


def main(argv=None):
    import pickle
    from .squelette import Ossature
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--clips", required=True)
    a.add_argument("--repos", required=True, help="dossier d'habitants fabriqués (.pkl), un par carrure suffit")
    o = a.parse_args(argv)
    repos = {}
    for f in sorted(Path(o.repos).glob("*.pkl")):
        if len(repos) == 3:
            break
        h = pickle.loads(f.read_bytes())
        repos.setdefault(h.carrure.nom, Ossature(h.carrure.repos))
    FICHIER.write_text(json.dumps(fabrique(o.clips, repos), ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    p = Portees()
    print(len(p.debut), "gestes,", len(p.table), "tranches,", FICHIER.stat().st_size // 1024, "Ko")


if __name__ == "__main__":
    main()
