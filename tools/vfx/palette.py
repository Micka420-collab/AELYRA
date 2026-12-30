"""Vérifie que les couleurs des effets restent distinctes, y compris pour les personnes daltoniennes.

    python tools/vfx/palette.py [design/vfx/style.json]

Écart mesuré par CIEDE2000 (norme ISO/CIE 11664-6). Daltonisme simulé par les matrices de Machado, Oliveira
et Fernandes (2009), sévérité totale. Sans autre bibliothèque que Python.
"""
import json
import math
from pathlib import Path
import sys

VUES = {
    "normale": ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
    "protanopie": ((.152286, 1.052583, -.204868), (.114503, .786281, .099216), (-.003882, -.048116, 1.051998)),
    "deutéranopie": ((.367322, .860646, -.227968), (.280085, .672501, .047413), (-.011820, .042940, .968881)),
    "tritanopie": ((1.255528, -.076749, -.178779), (-.078411, .930809, .147602), (.004733, .691367, .303900)),
}


def lineaire(hexa):
    c = [int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]


def voir(rgb, vue):
    return [min(max(sum(m * x for m, x in zip(ligne, rgb)), 0), 1) for ligne in VUES[vue]]


def lab(rgb):
    r, g, b = rgb
    xyz = ((.4124564 * r + .3575761 * g + .1804375 * b) / .95047, .2126729 * r + .7151522 * g + .0721750 * b, (.0193339 * r + .1191920 * g + .9503041 * b) / 1.08883)
    f = [t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116 for t in xyz]
    return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])


def ecart(a, b):
    """CIEDE2000 entre deux couleurs L*a*b*."""
    (l1, a1, b1), (l2, a2, b2) = a, b
    cm = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    g = .5 * (1 - math.sqrt(cm**7 / (cm**7 + 25**7)))
    a1, a2 = a1 * (1 + g), a2 * (1 + g)
    c1, c2 = math.hypot(a1, b1), math.hypot(a2, b2)
    h1, h2 = (math.degrees(math.atan2(y, x)) % 360 if (x or y) else 0. for x, y in ((a1, b1), (a2, b2)))
    dl, dc = l2 - l1, c2 - c1
    dh = 0 if c1 * c2 == 0 else (h2 - h1 + 180) % 360 - 180
    dH = 2 * math.sqrt(c1 * c2) * math.sin(math.radians(dh / 2))
    lm, cm = (l1 + l2) / 2, (c1 + c2) / 2
    hm = h1 + h2 if c1 * c2 == 0 else ((h1 + h2) / 2 if abs(h1 - h2) <= 180 else ((h1 + h2 + 360) / 2 if h1 + h2 < 360 else (h1 + h2 - 360) / 2))
    r = math.radians
    t = 1 - .17 * math.cos(r(hm - 30)) + .24 * math.cos(r(2 * hm)) + .32 * math.cos(r(3 * hm + 6)) - .20 * math.cos(r(4 * hm - 63))
    sl, sc, sh = 1 + .015 * (lm - 50) ** 2 / math.sqrt(20 + (lm - 50) ** 2), 1 + .045 * cm, 1 + .015 * cm * t
    rt = -2 * math.sqrt(cm**7 / (cm**7 + 25**7)) * math.sin(r(60 * math.exp(-(((hm - 275) / 25) ** 2))))
    return math.sqrt((dl / sl) ** 2 + (dc / sc) ** 2 + (dH / sh) ** 2 + rt * dc / sc * dH / sh)


def verifier(style):
    """Rend la liste des écarts trop faibles, et le tableau complet."""
    seuil = style["seuils"]
    noms = {f"classe {k}": v["teinte"] for k, v in style["classes"].items()}
    danger = style["danger"]["teinte"]
    fautes, tableau = [], []
    for vue in VUES:
        q = {k: lab(voir(lineaire(c), vue)) for k, c in noms.items()}
        d = lab(voir(lineaire(danger), vue))
        cles = list(q)
        for i, a in enumerate(cles):
            e = ecart(q[a], d)
            tableau.append((vue, a, "danger", e))
            if e < seuil["classe_danger"]["normale" if vue == "normale" else "daltonien"]:
                fautes.append(f"{vue} : {a} et danger, écart {e:.1f}")
            for b in cles[i + 1:]:
                e = ecart(q[a], q[b])
                tableau.append((vue, a, b, e))
                if e < seuil["classe_classe"]["normale" if vue == "normale" else "daltonien"]:
                    fautes.append(f"{vue} : {a} et {b}, écart {e:.1f}")
    return fautes, tableau


def main():
    chemin = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "design/vfx/style.json")
    fautes, tableau = verifier(json.loads(chemin.read_text("utf-8")))
    for vue in VUES:
        q = sorted((e, a, b) for v, a, b, e in tableau if v == vue)
        print(f"{vue:13s} plus proches : " + " ; ".join(f"{a.replace('classe ', '')}/{b.replace('classe ', '')} {e:.0f}" for e, a, b in q[:4]))
    for f in fautes:
        print("TROP PROCHE", f)
    raise SystemExit(1 if fautes else 0)


if __name__ == "__main__":
    main()
