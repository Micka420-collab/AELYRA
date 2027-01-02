"""Les yeux : une seule coque avec sa cornée bombée, un iris peint en relief, un blanc qui n'est pas blanc.

L'iris est peint sans couleur : le jeu le teinte. Tout est en polaire autour de l'axe du regard.
"""
from __future__ import annotations

import numpy as np

from .peau import cretes, fbm
from .visage import lisse

RAYON_IRIS = 0.60  # cm sur l'œil du modèle, dont la coque fait 1,52 cm de rayon
PUPILLE = 0.34  # part du rayon de l'iris en lumière moyenne


def iris(taille=1024, graine=5):
    """(motif, relief, pupille) de l'iris dans un carré dont le cercle inscrit est le bord de l'iris."""
    y, x = np.mgrid[0:taille, 0:taille]
    x, y = (x + .5) / taille * 2 - 1, (y + .5) / taille * 2 - 1
    r, a = np.hypot(x, y).ravel(), np.arctan2(y, x).ravel()
    dans = r < 1.02
    # le rayon commence à la pupille : les fibres s'étirent quand elle bouge
    s = np.clip((r - PUPILLE) / (1 - PUPILLE), 0, 1)
    onde = .10 * fbm(np.column_stack([np.cos(a), np.sin(a), s * .6]), 2.2, 3, graine)
    # bruit replié sur un cylindre : pas de couture à l'angle zéro
    def polaire(tours, le_long, octaves, g, f=cretes):
        c = tours / (2 * np.pi)
        return f(np.column_stack([np.cos(a + onde) * c, np.sin(a + onde) * c, s * le_long]), 1.0, octaves, g)

    fibres = .55 * polaire(46, 1.3, 3, graine + 1) + .45 * polaire(92, 1.8, 2, graine + 2)
    bouquets = polaire(17, 1.1, 2, graine + 3)
    collerette = .30 + .035 * polaire(9, .2, 2, graine + 4, fbm) + .02 * polaire(40, .3, 2, graine + 5, fbm)
    anneau = np.exp(-((s - collerette) / .045) ** 2)
    interieur = 1 - lisse(s, collerette - .03, collerette + .05)
    # cryptes : losanges sombres juste au-delà de la collerette
    crypte = np.clip(polaire(13, 2.6, 2, graine + 6, fbm) * 2.4 - .25, 0, 1) * lisse(s, collerette, collerette + .08) * (1 - lisse(s, .62, .80))
    sillon = np.clip(1 - np.abs(np.sin((s + .03 * polaire(6, .2, 2, graine + 7, fbm)) * 21)) * 5, 0, 1) * lisse(s, .55, .75) * .35
    motif = .46 + .62 * (fibres - .5) + .22 * (bouquets - .5) + .30 * anneau - .42 * crypte - .16 * sillon
    motif = motif * (1 - .30 * interieur) * (1 + .22 * lisse(s, .32, .6) * (1 - lisse(s, .75, .95)))
    limbe = lisse(s, .78, 1.0)
    motif = np.clip(motif * (1 - .82 * limbe), .015, 1.25)
    relief = np.clip(.5 + .5 * (fibres - .5) + .30 * anneau - .45 * crypte, 0, 1)
    chaud = np.clip(interieur * .8 + .5 * anneau + .25 * (polaire(8, .8, 2, graine + 8, fbm) + .1), 0, 1)  # anneau plus brun près de la pupille
    noir = 1 - lisse(r, PUPILLE - .012 + .008 * polaire(30, 0, 2, graine + 9, fbm), PUPILLE + .020)
    f = lambda q: np.where(dans, q, 0).reshape(taille, taille).astype(np.float32)  # noqa: E731
    return {"motif": f(motif), "relief": f(relief), "chaud": f(chaud), "pupille": f(noir), "bord": f(1 - lisse(r, .93, 1.0))}


def blanc(taille=1024, graine=9, limbe=.24):
    """Le blanc de l'œil, en polaire : le centre est le pôle avant, le bord l'arrière. Couleur linéaire."""
    y, x = np.mgrid[0:taille, 0:taille]
    x, y = (x + .5) / taille * 2 - 1, (y + .5) / taille * 2 - 1
    r = np.hypot(x, y).ravel()
    p = np.column_stack([x.ravel(), y.ravel(), np.zeros(taille * taille)])
    c = np.array([.70, .600, .525]) * (1 + .05 * fbm(p, 3.0, 3, graine))[:, None]
    c = c * (1 - lisse(r, .30, .95)[:, None] * np.array([.10, .30, .34]))  # rosé vers l'arrière
    im = np.ones((taille, taille), np.float32)
    im = _veines(im, taille, graine, limbe)
    v = (1 - im).ravel()
    c = c * np.exp(-v[:, None] * np.array([.18, 1.05, .95]))
    jaune = np.clip(fbm(p, 1.6, 3, graine + 3) + .1, 0, 1) * lisse(r, limbe, .5)
    c = c * np.exp(-jaune[:, None] * np.array([.02, .07, .22]))
    c = c * (1 - .25 * (1 - lisse(r, limbe, limbe + .05)))[:, None]
    return c.reshape(taille, taille, 3).astype(np.float32), v.reshape(taille, taille)


def _veines(im, n, graine, limbe):
    """Veines fines qui viennent des coins et se divisent avant l'iris."""
    import cv2

    rng = np.random.default_rng(graine)
    noir = np.zeros((n, n), np.float32)

    def branche(x, y, cap, large, force, reste):
        nonlocal noir
        pts = [(x, y)]
        pas = .010
        courbure = 0.0
        for _ in range(int(reste / pas)):
            courbure = .86 * courbure + rng.normal(0, .16)
            but = np.arctan2(-y, -x)
            cap += courbure * .55 + .05 * np.sin(but - cap)
            x, y = x + pas * np.cos(cap), y + pas * np.sin(cap)
            if np.hypot(x, y) < limbe * 1.10 or np.hypot(x, y) > .98:
                break
            pts.append((x, y))
            if rng.random() < .045 and large > .5 and reste > .12:
                branche(x, y, cap + rng.choice([-1, 1]) * rng.uniform(.35, .8), large * .68, force * .8, reste * rng.uniform(.3, .55))
        if len(pts) > 2:
            q = np.round((np.array(pts) * .5 + .5) * n * 16).astype(np.int32)
            t = np.zeros((n, n), np.uint8)
            cv2.polylines(t, [q], False, 255, max(1, int(round(large * n / 1024))), cv2.LINE_AA, 4)
            noir = np.maximum(noir, t.astype(np.float32) / 255 * force)

    for _ in range(34):
        cote = rng.choice([0, np.pi], p=[.5, .5]) + rng.normal(0, .42)
        r = rng.uniform(.55, .95)
        branche(r * np.cos(cote), r * np.sin(cote), cote + np.pi + rng.normal(0, .35), rng.uniform(.6, 2.2), rng.uniform(.25, .85), rng.uniform(.2, .6))
    noir = cv2.GaussianBlur(noir, (0, 0), .7 * n / 1024) * .75 + cv2.GaussianBlur(noir, (0, 0), 3.5 * n / 1024) * .55
    return 1 - np.clip(noir, 0, 1)
