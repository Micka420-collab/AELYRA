"""Planches de présentation : les icônes dans leur cadre de rareté, rangées par usage, avec leur nom."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import icone as I

FOND, FOND2 = (17, 22, 29), (26, 33, 43)
TEXTE, DOUX = (232, 224, 205), (158, 160, 160)
RARETES = {"common": (188, 198, 202), "uncommon": (92, 224, 116), "rare": (86, 164, 255), "epic": (186, 112, 255), "legendary": (255, 170, 62), "mythic": (250, 58, 74)}
NOMS = {"common": "commun", "uncommon": "peu commun", "rare": "rare", "epic": "épique", "legendary": "légendaire", "mythic": "mythique"}


def police(dossier, graisse, taille):
    p = Path(dossier or "") / f"Alegreya-{graisse}.ttf"
    if p.exists():
        return ImageFont.truetype(str(p), taille)
    return ImageFont.truetype("DejaVuSerif-Bold.ttf" if graisse == "Bold" else "DejaVuSerif.ttf", int(taille * 0.86))


def _image(a):
    a = np.clip(a, 0, 1)
    return Image.fromarray((a * 255 + 0.5).astype(np.uint8), "RGBA" if a.shape[-1] == 4 else "RGB")


def case(icones, cadres, id, rarete, cote):
    """Une case : cadre de rareté, puis l'icône un peu en retrait."""
    f = Image.new("RGBA", (cote, cote), (0, 0, 0, 0))
    c = Path(cadres or "") / f"T_UI_Rarete_{rarete}.png"
    if c.exists():
        f.alpha_composite(Image.open(c).convert("RGBA").resize((cote, cote), Image.LANCZOS))
    else:
        ImageDraw.Draw(f).rounded_rectangle((2, 2, cote - 3, cote - 3), cote // 9, fill=FOND2 + (255,), outline=RARETES[rarete] + (255,), width=max(2, cote // 60))
    k = int(cote * 0.86)
    p = Path(icones) / f"{id}.png"
    if p.exists():
        f.alpha_composite(_image(I.reduit(I.lit(p), k)), ((cote - k) // 2, (cote - k) // 2))
    return f


def _coupe(d, texte, po, larg):
    """Passe un nom long sur deux lignes."""
    if d.textlength(texte, font=po) <= larg:
        return [texte]
    m = texte.split(" ")
    b = min(range(1, len(m)), key=lambda i: max(d.textlength(" ".join(m[:i]), font=po), d.textlength(" ".join(m[i:]), font=po))) if len(m) > 1 else 1
    return [" ".join(m[:b]), " ".join(m[b:])] if len(m) > 1 else [texte]


def planche(titre, sous_titre, sections, icones, sortie, cadres=None, polices=None, colonnes=8, cote=212, marge=46, bande=(), note=""):
    """`sections` : liste de (titre, phrase, [(id, nom, rareté), …]). `bande` : identifiants montrés en très petit."""
    ec, hn = 18, 62
    W = marge * 2 + colonnes * cote + (colonnes - 1) * ec
    pt, ps, pn, pr = police(polices, "Bold", 58), police(polices, "Bold", 34), police(polices, "Medium", 25), police(polices, "Italic", 25)
    H = marge + 118
    for _, _, l in sections:
        H += 62 + ((len(l) + colonnes - 1) // colonnes) * (cote + hn + ec)
    par_rang = (W - 2 * marge + 8) // 62
    H += (88 + 62 * -(-len(bande) // par_rang) if bande else 0) + marge
    im = Image.new("RGB", (W, H), FOND)
    d = ImageDraw.Draw(im)
    for y in range(H):
        t = y / H
        d.line((0, y, W, y), fill=tuple(int(a + (b - a) * (1 - abs(2 * t - 0.6))) for a, b in zip(FOND, FOND2)))
    d.text((marge, marge - 14), titre, font=pt, fill=TEXTE)
    d.text((marge, marge + 56), sous_titre, font=pr, fill=DOUX)
    y = marge + 118
    for t, ph, l in sections:
        d.text((marge, y), t, font=ps, fill=(233, 176, 92))
        x = marge + d.textlength(t, font=ps) + 18
        d.text((x, y + 8), ph, font=pr, fill=DOUX)
        y += 56
        for k, (id, nom, r) in enumerate(l):
            cx, cy = marge + (k % colonnes) * (cote + ec), y + (k // colonnes) * (cote + hn + ec)
            c = case(icones, cadres, id, r, cote)
            im.paste(c, (cx, cy), c)
            for j, li in enumerate(_coupe(d, nom, pn, cote + 8)):
                d.text((cx + cote / 2, cy + cote + 4 + 25 * j), li, font=pn, fill=RARETES[r] if r != "common" else TEXTE, anchor="ma")
        y += ((len(l) + colonnes - 1) // colonnes) * (cote + hn + ec) + 6
    if bande:
        d.text((marge, y + 6), "En petit", font=ps, fill=(233, 176, 92))
        d.text((marge + d.textlength("En petit", font=ps) + 18, y + 14), note, font=pr, fill=DOUX)
        for k, (id, r) in enumerate(bande):
            c = case(icones, cadres, id, r, 54)
            im.paste(c, (marge + 62 * (k % par_rang), y + 60 + 62 * (k // par_rang)), c)
    im.save(sortie, quality=93)
    return im.size
