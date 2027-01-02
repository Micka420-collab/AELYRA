"""Les coutures de l'écran « Atelier » sont celles que les armes portent : même point, mêmes mesures, même couleur, dans le même ordre."""
import json
import os
import sys
import types
import unittest
from pathlib import Path

try:
    import numpy as np
except ImportError:
    np = None
try:
    import numba  # noqa: F401
except ImportError:                                          # il ne sert ici qu'à accélérer des bruits que l'essai ne lit pas
    sys.modules["numba"] = types.SimpleNamespace(njit=lambda *a, **k: a[0] if a and callable(a[0]) else lambda f: f, prange=range)

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools/interface/art")]
import coutures as ecran  # noqa: E402
if np:
    from tools.objets.atelier import couture as arme  # noqa: E402


def distance(palier, x, t):
    """Distance au bord du fil, positive dedans, d'après les courbes de l'écran. Les points voisins comptent : un chevron déborde chez eux."""
    best = np.full(x.shape, -np.inf)
    brins, perles = ecran.point(palier)
    for d in (-ecran.PAS, 0, ecran.PAS):
        for courbe, r in brins:
            for (x0, y0), (x1, y1) in zip(courbe, courbe[1:]):
                u, v = x1 - x0, y1 - y0
                k = np.clip(((x - d - x0) * u + (t - y0) * v) / (u * u + v * v), 0, 1)
                best = np.maximum(best, r - np.hypot(x - d - x0 - k * u, t - y0 - k * v))
        for cx, cy, r in perles:
            best = np.maximum(best, r - np.hypot(x - d - cx, t - cy))
    return best


@unittest.skipIf(np is None and not os.environ.get("CI"), "numpy manque ici ; GitHub l'installe et joue cet essai")
class Seams(unittest.TestCase):
    def test_same_stitch_as_on_the_weapon(self):
        """Chaque point, au dixième de millimètre près. La matière approche la broderie : là, un demi-millimètre."""
        x, t = np.meshgrid(np.linspace(-ecran.PAS / 2, ecran.PAS / 2, 241), np.linspace(-arme.LARGE - .2, arme.LARGE + .2, 221))
        for palier, (nom, point, *_) in enumerate(ecran.PALIERS, 1):
            ici, la = distance(palier, x, t), arme.dessin(x, t, palier)
            pres = np.abs(la) < .06                          # au bord du fil, là où se joue sa forme
            self.assertTrue(pres.any(), nom)
            self.assertLess(float(np.abs(ici - la)[pres].max()), .05 if palier == 5 else .01, f"{nom} : {point}")
            self.assertLess(float(((ici > 0) != (la > 0)).mean()), .03 if palier == 5 else .004, nom)

    def test_same_order_names_and_colours(self):
        self.assertEqual(ecran.PAS, arme.PAS)
        self.assertEqual(ecran.RUBAN, arme.RUBAN)
        self.assertEqual([(p, c, s) for _, p, c, s in ecran.PALIERS], [(p["point"], p["couleur"], p["seconde"]) for p in arme.PALIERS])
        tiers = json.loads((ROOT / "design/data/crafts.json").read_text("utf-8"))["temper"]["tiers"]
        self.assertEqual(len(tiers), len(ecran.PALIERS))
        layout = (ROOT / "design/interface/Atelier.json").read_text("utf-8")
        seen = [layout.index(f'"UI/Couture_{nom}"') for nom in ecran.FILS]
        self.assertEqual(seen, sorted(seen), "les villes se suivent comme les paliers")

    def test_each_stitch_reads_without_its_colour(self):
        """Deux points ne se confondent pas : leurs silhouettes diffèrent sur au moins un dixième de la bande."""
        x, t = np.meshgrid(np.linspace(-ecran.PAS / 2, ecran.PAS / 2, 121), np.linspace(-arme.LARGE, arme.LARGE, 101))
        forms = [distance(p, x, t) > 0 for p in range(1, 6)]
        for i, a in enumerate(forms):
            for b in forms[i + 1:]:
                self.assertGreater(float((a != b).mean()), .1)


if __name__ == "__main__":
    unittest.main()
