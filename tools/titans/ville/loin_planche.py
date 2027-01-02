"""La planche d'une ville vue de loin : huit bandes de matière sur une seule image, pour qu'une seule matière habille tout.

    python -m tools.titans.ville.loin_planche          -> build/titans/lointain/ville/T_AEL_Loin_Ville_{BC,N,ORM}.png

Une bande couvre 16 m de haut et 128 m de long, à 16 texels par mètre ; elle se répète en longueur. Sept bandes sur huit sont
découpées en huit cases de 16 m : autant de teintes. Le bas d'une bande est le pied du mur, le haut sa corniche ou son faîte :
l'humidité monte, les coulures descendent. Couleur en sRVB, relief en convention DirectX, ORM : ombre, rugosité, métal.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[3]
SOURCES, SORTIE = RACINE / "build/titans/textures", RACINE / "build/titans/lointain/ville"
COTE, TEXELS, CASE, LONG = 2048, 16, 16.0, 128.0                         # texels, texels par mètre, mètres, mètres
BANDES = {n: k for k, n in enumerate(("muraille", "pierre", "crepi", "colombage", "ardoise", "bois", "sol", "lumiere"))}
SOLS = {n: k for k, n in enumerate(("pave", "mousse", "ecaille", "erable", "erable_or", "pin", "liane", "toile"))}
AIGUILLES = ((0.50, 0.052), (0.76, 0.034))                                # longueur et demi-largeur, en parts du rayon : heures, minutes
LUMIERES = {n: k for k, n in enumerate(("carreaux", "vantaux", "haute", "verriere", "cadran", "eteinte", "lanterne", "laiton"))}
TEINTES = {"pierre": ("#8A8478", "#827D72", "#948D7F", "#78756E", "#8B8171", "#7E7B74", "#989184", "#74716A"),
           "crepi": ("#B9AE95", "#B5A17C", "#A59E91", "#B2967B", "#8F9088", "#A19D85", "#BFB6A2", "#AB9B7F"),
           "colombage": ("#BBAF96", "#B39E7A", "#ABA395", "#B0947A", "#A1A198", "#BEB4A0", "#AA9A7E", "#9F9A84"),
           "ardoise": ("#485462", "#515D6B", "#404C5A", "#505862", "#495663", "#3D4857", "#5A6571", "#4B5660"),
           "bois": ("#4A3E33", "#3F342B", "#524538", "#362C27", "#5A4D40", "#484039", "#4E3D31", "#423A34")}


def _periodique(h, l, mailles, graine, octaves=4):
    """Bruit qui se répète en longueur ; `mailles` : (texels par maille en hauteur, en longueur), la seconde divise COTE."""
    from scipy import ndimage
    r, t, a = np.zeros((h, l), np.float32), 0.0, 1.0
    alea = np.random.default_rng(graine)
    for _ in range(octaves):
        my, mx = max(1, int(round(h / mailles[0]))) + 3, max(1, int(round(l / mailles[1])))
        g = np.pad(alea.normal(size=(my, mx)).astype(np.float32), ((0, 0), (4, 4)), mode="wrap")
        y, x = np.linspace(1, my - 2, h), np.arange(l) * mx / l + 4
        r += a * ndimage.map_coordinates(g, np.meshgrid(y, x, indexing="ij"), order=3, mode="nearest")
        t, a, mailles = t + a * a, a * 0.55, (max(1.5, mailles[0] / 2), max(1.5, mailles[1] / 2))
    return r / math.sqrt(t)


def pas(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def teinte(h):
    return np.array([int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


def _source(nom, metres, h=256, l=COTE):
    """Une texture de l'atelier à l'échelle de la planche, répétée : couleur, relief et ORM en réels de 0 à 1."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    c = max(8, int(round(metres * TEXELS)))
    c = COTE // max(1, round(COTE / c))                                  # un nombre entier de répétitions en longueur
    out = []
    for k in ("BC", "N", "ORM"):
        im = np.asarray(Image.open(SOURCES / f"T_AEL_{nom}_{k}.png").convert("RGB").resize((c, c), Image.LANCZOS), np.float32) / 255
        out.append(np.tile(im, (h // c + 2, l // c + 1, 1))[-h:, :l] if c < h else np.tile(im, (1, l // c + 1, 1))[-h:, :l])
    return out


def _peindre(bc, couleur, force=1.0):
    """Garde le dessin d'une texture, remplace sa couleur moyenne."""
    gris = bc.mean(-1, keepdims=True)
    return np.clip(couleur * (gris / max(1e-3, float(gris.mean()))) ** force, 0, 1)


def _cadran(c, heure=None):
    """Un cadran de c texels : émail doré, minuterie, douze chiffres ; (couleur, éclat de 0 à 1). Sans `heure`, pas d'aiguilles : le jeu les trace."""
    from PIL import Image, ImageDraw
    k = 4
    n = c * k
    im = Image.new("RGB", (n, n), (52, 44, 34))
    d = ImageDraw.Draw(im)
    o, r = n / 2, n * 0.49
    rond = lambda q, coul: d.ellipse([o - r * q, o - r * q, o + r * q, o + r * q], fill=coul)
    rond(1.0, (74, 58, 36)), rond(0.94, (150, 112, 56)), rond(0.90, (58, 46, 32)), rond(0.88, (255, 206, 128))
    for i in range(60):
        a = math.tau * i / 60
        q0, q1, e = (0.80, 0.87, 0.016) if i % 5 == 0 else (0.83, 0.87, 0.006)
        s, co = math.sin(a), -math.cos(a)
        d.line([o + r * q0 * s, o + r * q0 * co, o + r * q1 * s, o + r * q1 * co], fill=(40, 30, 22), width=max(1, int(r * e * 2)))
    d.ellipse([o - r * .78, o - r * .78, o + r * .78, o + r * .78], outline=(96, 74, 42), width=max(1, int(r * .012)))
    # chiffres romains tracés au trait : I, V et X sur une ligne
    ht, traits = r * 0.085, {"I": (0.5, ((0, 1, 0, -1),)), "V": (1.0, ((-.42, -1, 0, 1), (.42, -1, 0, 1))), "X": (1.0, ((-.42, -1, .42, 1), (.42, -1, -.42, 1)))}
    for i, t in enumerate("XII I II III IV V VI VII VIII IX X XI".split()):
        a, l = math.tau * i / 12, sum(traits[q][0] for q in t)
        s, co, x = math.sin(a), math.cos(a), -l / 2
        for q in t:
            x += traits[q][0] / 2
            for x0, y0, x1, y1 in traits[q][1]:
                p = [(o + s * r * .67 + ((x + u) * co - v * s) * ht, o - co * r * .67 + ((x + u) * s + v * co) * ht) for u, v in ((x0, y0), (x1, y1))]
                d.line([*p[0], *p[1]], fill=(34, 26, 20), width=max(1, int(r * (0.030 if q == "I" or x0 < x1 or x0 < 0 else 0.016))))
            x += traits[q][0] / 2
    for h in range(16):                                                  # la rose au centre, seize rais
        a = math.tau * h / 16
        d.line([o + r * .10 * math.sin(a), o - r * .10 * math.cos(a), o + r * .46 * math.sin(a), o - r * .46 * math.cos(a)], fill=(206, 150, 78), width=max(1, int(r * .010)))
    for a, lo, e in () if heure is None else ((math.tau * (heure % 12) / 12, *AIGUILLES[0]), (math.tau * (heure % 1), *AIGUILLES[1])):
        s, co = math.sin(a), -math.cos(a)
        t = np.array([(-e, 0), (-e * .7, lo * .7), (0, lo), (e * .7, lo * .7), (e, 0), (e * .5, -.14), (-e * .5, -.14)]) * r
        d.polygon([(o + x * -co + y * s, o + x * s + y * co) for x, y in t], fill=(30, 24, 20))
    rond(0.055, (150, 112, 56))
    im = np.asarray(im.resize((c, c), Image.LANCZOS), np.float32) / 255
    y, x = np.mgrid[:c, :c] + 0.5 - c / 2
    return im, pas(0.45, 0.42, np.hypot(x, y) / c) * (0.55 + 0.45 * im.mean(-1))


def _ecaille(c, graine=77):
    """Une écaille entière de la vieille carapace, du pied au sommet : une grande plaque lisse, quatre anneaux de pousse à peine marqués, des
    fentes, des coulures, et un large joint de mousse aux bords déchirés. Couleur, relief et ORM d'une case."""
    y, x = np.mgrid[:c, :c] + 0.5
    u, v = np.clip((x / c * CASE - .6) / 14.8, 0, 1), np.clip(((1 - y / c) * CASE - 1) / 14, 0, 1)
    large, moyen, menu = (_periodique(c, c, (m, m), graine + i, 4) for i, m in enumerate((64, 21, 6)))
    creux = np.minimum(u, 1 - u) * 2                                     # 0 au sillon, 1 au milieu de l'écaille
    s = ((np.abs(u - .5) * 2) ** 2.6 + (np.abs(v - .40) / .60) ** 2.6) ** (1 / 2.6) + .050 * large + .012 * moyen
    marche = (s * 4.2) % 1                                               # chaque anneau monte doucement puis casse net
    casse = pas(.86, .97, marche) * pas(1.0, .985, marche) * pas(-.2, 1.0, moyen)
    fente = pas(.045, .0, np.abs(_periodique(c, c, (90, 26), graine + 7, 4)) / 2) * pas(-.2, .7, large)
    coule = np.clip(_periodique(c, c, (120, 8), graine + 9, 3), 0, 2) * pas(.05, .45, v)
    herbe = pas(-.06, .10, .24 - creux * (.72 + .5 * v) + .075 * large + .060 * moyen + .035 * menu + 6.0 * np.clip(v - .82, 0, 1) + .20 * pas(.9, 1.7, _periodique(c, c, (40, 40), graine + 13, 3)))
    haut = .14 * marche ** 2 + .34 * large + .12 * moyen + .05 * menu - .7 * fente + herbe * (.7 + .26 * menu)
    dy, dx = np.gradient(haut)
    n = np.stack([-dx, -dy, np.full_like(dx, .22)], -1)                  # relief à la façon de DirectX
    roche = teinte("#686357") * (1 - pas(-1, 1.2, large)[..., None]) + teinte("#857D6C") * pas(-1, 1.2, large)[..., None]
    roche = roche * (1 + .10 * moyen + .07 * menu - .16 * np.clip(coule, 0, 1.4) - .10 * casse - .38 * fente + .05 * pas(.45, .80, marche) * (1 - casse))[..., None]
    vert = (teinte("#454E31") * (1 + .20 * menu + .16 * moyen)[..., None]) + np.clip(menu, 0, 2)[..., None] * (.030, .032, .008)
    couleur = np.clip(roche * (1 - herbe[..., None]) + vert * herbe[..., None], 0, 1)
    ocre = pas(.9, 1.7, _periodique(c, c, (17, 17), graine + 11, 3))[..., None] * .35 * (1 - herbe[..., None])
    couleur = couleur * (1 - ocre) + teinte("#A59A72") * ocre
    orm = np.stack([np.clip(1 - .45 * fente - .10 * casse - .18 * pas(.25, 0, creux), 0, 1), np.clip(.80 + .14 * herbe + .05 * menu, 0, 1), np.zeros_like(u)], -1)
    return couleur, n / np.linalg.norm(n, axis=-1, keepdims=True) * .5 + .5, orm


def _vitrage(l, h, colonnes, rangs, ogive, couleur=(255, 190, 112), graine=0, plomb=0.07):
    """Une fenêtre éclairée qui remplit sa case : carreaux inégaux, menuiserie sombre ; (couleur, éclat)."""
    alea = np.random.default_rng(graine)
    y, x = (np.mgrid[:h, :l] + 0.5).astype(np.float32)
    u, v = x / l, 1 - y / h
    cu, cv = np.minimum((u * colonnes).astype(int), colonnes - 1), np.minimum((v * rangs).astype(int), rangs - 1)
    verre = alea.uniform(0.62, 1.0, (rangs, colonnes))[cv, cu]
    bord = np.minimum(np.abs((u * colonnes + .5) % 1 - .5) / colonnes, np.abs((v * rangs + .5) % 1 - .5) / rangs * h / l)
    bois = pas(plomb * .62, plomb * .38, bord)
    chaud = np.clip(0.50 + 0.65 * np.exp(-((u - .5) ** 2 / .09 + (v - .34) ** 2 / .12)), 0, 1)                       # la lampe est posée bas
    e = verre * chaud * (1 - bois)
    c = np.stack([np.full_like(e, k / 255) for k in couleur], -1) * (0.45 + 0.55 * (verre * chaud)[..., None])
    c = c * (1 - bois[..., None]) + teinte("#3A2A1E") * bois[..., None]
    if ogive:
        mur = np.hypot((u - .5) * 2, np.maximum(0, v - .62) / .38) > 1
        c[mur], e[mur] = teinte("#4A3A2C"), 0
    return c, e


def _sombre(c):
    """Une fenêtre où personne ne veille : verre sombre et froid, un peu de ciel en haut, petits plombs."""
    v, _ = _vitrage(c, c, 3, 4, False, (255, 255, 255), graine=13)
    y = np.linspace(1, 0, c, dtype=np.float32)[:, None, None]
    verre = teinte("#2E3640") * (1 - y) + teinte("#5B6670") * y
    gris = v.mean(-1, keepdims=True)
    return np.where(gris > .36, verre * (.70 + .45 * gris), teinte("#2A2320")).astype(np.float32)


def construire(heure=None) -> dict:
    """{"BC", "N", "ORM"} en uint8, plus "eclat" (uint8), ce que la bande des lumières a de lumineux."""
    BC, N, ORM = (np.zeros((COTE, COTE, 3), np.float32) for _ in range(3))
    eclat = np.zeros((COTE, COTE), np.float32)
    h = COTE // 8
    haut = np.repeat(((np.arange(h)[::-1] + 0.5) / TEXELS)[:, None], COTE, 1).astype(np.float32)                  # mètres au-dessus du pied
    case = np.arange(COTE) // (COTE // 8)
    lin = lambda k: slice(h * k, h * (k + 1))
    teintes = lambda nom: np.stack([teinte(t) for t in TEINTES[nom]])[case][None]

    def user(c, graine, pied=0.55, coule=0.35, sale=0.22, mousse=0.0):
        """Le temps sur un mur : taches larges, coulures depuis la corniche, pied sombre et verdi."""
        tache = _periodique(h, COTE, (96, 128), graine)
        fil = 0.55 * _periodique(h, COTE, (300, 5), graine + 1, 3) + 0.75 * _periodique(h, COTE, (300, 34), graine + 2, 3)
        c = c * (1 + sale * np.clip(tache, -1.6, 1.6))[..., None]
        c = c * (1 - coule * pas(-0.6, 2.4, fil) * pas(1.0, 13.0, haut + 3 * fil))[..., None]
        bas = pas(4.6, 0.0, haut + 1.3 * _periodique(h, COTE, (40, 32), graine + 3))
        c = c * (1 - pied * bas * 0.55)[..., None]
        v = np.clip(bas * mousse + 0.6 * mousse * pas(0.9, 1.8, tache + 0.5 * fil), 0, 1)[..., None]
        return c * (1 - v) + teinte("#4A5330") * v * (0.75 + 0.5 * c.mean(-1, keepdims=True))

    # 0 muraille : grand appareil, deux grandeurs de pierre mêlées
    a, na, oa = _source("calcaire_taille", 8)
    b, _, _ = _source("calcaire_taille", 4)
    c = _peindre(0.72 * a + 0.28 * b, teinte("#7B766B"), 1.20)
    BC[lin(0)], N[lin(0)], ORM[lin(0)] = user(c, 11, 0.55, 0.20, 0.15, 0.50), na, oa
    # 1 pierre de taille, huit teintes
    a, na, oa = _source("calcaire_taille", 4)
    BC[lin(1)], N[lin(1)], ORM[lin(1)] = user(_peindre(a, teintes("pierre"), 1.2), 23, 0.5, 0.34, 0.14, 0.18), na, oa
    # 2 enduit à la chaux
    a, na, oa = _source("crepi", 4)
    BC[lin(2)], N[lin(2)], ORM[lin(2)] = user(_peindre(a, teintes("crepi"), 1.3), 37, 0.5, 0.36, 0.12, 0.10), na, oa
    # 3 colombage : poteaux, sablières tous les trois mètres, écharpes ; un dessin par case
    c, bois = user(_peindre(a, teintes("colombage"), 1.3), 41, 0.35, 0.30, 0.12, 0.05), _source("bois_sombre", 2)
    x, trait = (np.arange(COTE) + 0.5)[None] / TEXELS, np.zeros((h, COTE), np.float32)
    xl, et = x % CASE, haut % 3.0
    trait = np.maximum(trait, (et < 0.26) | (et > 2.86))
    pas_poteau = np.array([1.5, 2.0, 1.25, 1.5, 2.0, 1.0, 1.5, 1.25])[case][None]
    trait = np.maximum(trait, np.abs((xl + pas_poteau / 2) % pas_poteau - pas_poteau / 2) < 0.13)
    sens = np.where((np.floor(xl / pas_poteau) % 2) < 1, 1, -1)
    ech = np.abs(((xl % pas_poteau) - pas_poteau / 2) * sens - (et - 1.5) * pas_poteau / 3.4) < 0.11
    trait = np.maximum(trait, ech & np.isin(case, (0, 2, 3, 5, 6))[None] & (np.floor(haut / 3) % 2 < 1))
    t3 = trait[..., None].astype(np.float32)
    BC[lin(3)] = c * (1 - t3) + _peindre(bois[0], teinte("#4A382B"), 1.0) * t3
    N[lin(3)], ORM[lin(3)] = na * (1 - t3) + bois[1] * t3, oa * (1 - t3) + bois[2] * t3
    # 4 ardoise : un rang tous les demi-mètres, chaque écaille a sa nuance, la mousse tient l'égout
    a, na, oa = _source("tuile_rang", 3)
    c = _peindre(a, teintes("ardoise"), 1.5)
    alea = np.random.default_rng(5)
    nuance = alea.uniform(-1, 1, (h // 8, COTE // 6 + 1))
    yy, xx = np.arange(h) // 8, np.arange(COTE)
    c = c * (1 + 0.20 * nuance[yy[:, None], ((xx[None] + 3 * (yy[:, None] % 2)) % COTE) // 6])[..., None]
    c = c * (1 + 0.11 * np.clip(_periodique(h, COTE, (80, 64), 51), -1.5, 1.5))[..., None]
    v = (0.75 * pas(1.0, 2.0, _periodique(h, COTE, (48, 32), 53) + 0.9 * pas(3.5, 0.0, haut)))[..., None]
    BC[lin(4)], N[lin(4)], ORM[lin(4)] = c * (1 - v) + teinte("#55603A") * v, na, np.clip(oa * (1, 1.15, 1), 0, 1)
    # 5 bois
    a, na, oa = _source("bois_clair", 2)
    BC[lin(5)], N[lin(5)], ORM[lin(5)] = user(_peindre(a, teintes("bois"), 1.1), 61, 0.3, 0.25, 0.15, 0.06), na, oa
    # 6 sols et feuillages
    for nom, k in SOLS.items():
        s = slice(k * h, (k + 1) * h)
        if nom == "ecaille":
            BC[lin(6), s], N[lin(6), s], ORM[lin(6), s] = _ecaille(h)
            continue
        a, na, oa = _source({"pave": "pave", "toile": "toile"}.get(nom, "herbe"), 4, l=COTE)
        a, na, oa = a[:, s], na[:, s], oa[:, s]
        cible = {"pave": "#8C8474", "mousse": "#4C5435", "erable": "#98392A", "erable_or": "#A85C30", "pin": "#323E2B", "liane": "#3F4E2C", "toile": "#8A352B"}[nom]
        c = _peindre(a, teinte(cible), 1.0)
        if nom in ("erable", "erable_or", "pin", "liane"):               # des paquets de feuilles : clairs au soleil, sombres dedans
            g = _periodique(h, h, (9, 8), 70 + k, 3)
            c = np.clip(c * (1 + 0.36 * np.clip(g, -1.5, 1.6))[..., None] + np.maximum(g, 0)[..., None] * (0.03, 0.015, 0.0), 0, 1)
        BC[lin(6), s], N[lin(6), s], ORM[lin(6), s] = c, na, oa
    # 7 lumières
    N[lin(7)], ORM[lin(7)] = (0.5, 0.5, 1.0), (1.0, 0.30, 0.0)
    grilles = {"carreaux": (6, 8), "vantaux": (6, 6), "haute": (4, 12), "verriere": (16, 10), "lanterne": (4, 4), "eteinte": (6, 8)}
    dessins = {"carreaux": _vitrage(h, h, 3, 4, False, graine=3), "vantaux": _vitrage(h, h, 2, 3, False, (255, 178, 96), 5), "haute": _vitrage(h, h, 2, 6, True, (255, 196, 124), 7),
               "verriere": _vitrage(h, h, 8, 5, False, (255, 200, 130), 9, 0.022), "cadran": _cadran(h, heure), "eteinte": (_sombre(h), np.zeros((h, h), np.float32)), "lanterne": _vitrage(h, h, 1, 1, False, (255, 170, 84), 11, 0.10)}
    for nom, k in LUMIERES.items():
        s = slice(k * h, (k + 1) * h)
        if nom == "laiton":
            a, na, oa = _source("laiton", 2)
            BC[lin(7), s], N[lin(7), s], ORM[lin(7), s] = _peindre(a[:, :h], teinte("#8C6A36"), 1.0), na[:, :h], oa[:, :h]
        else:
            BC[lin(7), s], eclat[lin(7), s] = dessins[nom]
            if nom in grilles:                                           # aucun carreau n'est tout à fait d'aplomb : le soleil n'y éclate pas d'un bloc
                (nx, ny), al = grilles[nom], np.random.default_rng(90 + k)
                d = al.normal(0, 0.075, (ny, nx, 2))[np.arange(h) * ny // h][:, np.arange(h) * nx // h]
                n = np.concatenate([d, np.ones((h, h, 1))], -1)
                N[lin(7), s] = n / np.linalg.norm(n, axis=-1, keepdims=True) * 0.5 + 0.5
    octet = lambda im: np.clip(im * 255 + 0.5, 0, 255).astype(np.uint8)
    return {"BC": octet(BC), "N": octet(N), "ORM": octet(ORM), "eclat": octet(eclat)}


def uv(bande: str, x, z):
    """Mètres dans une bande vers UV : x le long du mur, z au-dessus du pied (de 0 à 14)."""
    return np.asarray(x) / LONG, 1 - (16 * (BANDES[bande] + 1) - 1 - np.asarray(z)) / LONG


def ecrire() -> Path:
    from PIL import Image
    SORTIE.mkdir(parents=True, exist_ok=True)
    for k, im in construire().items():
        Image.fromarray(im).save(SORTIE / f"T_AEL_Loin_Ville_{k}.png", compress_level=6)
    return SORTIE


if __name__ == "__main__":
    print(ecrire())
