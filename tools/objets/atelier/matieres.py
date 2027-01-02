# SPDX-License-Identifier: GPL-3.0-or-later
"""Matières d'AELYRA pour Cycles. Chacune sort une couleur, une rugosité, un métal, un relief et une lueur.

Règles communes, reprises du garde de cendre validé par Micka : trois tailles de variation, crasse dans les creux,
usure sur les arêtes, poussière sur ce qui regarde le ciel, une seule lueur et jamais plus grande qu'il ne faut.
`occ` vaut 1 à l'air libre et 0 dans un creux ; `courb` vaut 0,5 à plat, plus sur une arête, moins dans un pli.
"""
from __future__ import annotations

from .noeuds import Graphe

REG: dict[str, dict] = {}
_CACHE: dict = {}

# valeurs linéaires partagées avec les personnages et le décor
CUIVRE = ((0.12, 0.052, 0.026), (0.42, 0.185, 0.082), (0.70, 0.37, 0.20))
VERDET = ((0.050, 0.135, 0.105), (0.165, 0.330, 0.255))
FER = ((0.050, 0.050, 0.054), (0.125, 0.121, 0.118))
BOIS = ((0.055, 0.028, 0.014), (0.17, 0.095, 0.045))
CORDE = ((0.115, 0.074, 0.036), (0.330, 0.235, 0.128))
INDIGO = ((0.021, 0.027, 0.052), (0.064, 0.080, 0.130))
LIN = ((0.20, 0.165, 0.115), (0.46, 0.40, 0.30))
AMBRE = ((0.55, 0.13, 0.010), (1.0, 0.42, 0.045))
IVOIRE = ((0.46, 0.38, 0.27), (0.80, 0.74, 0.62))


def matiere(nom, f, **p):
    """Crée (ou retrouve) la matière `nom` faite par la recette `f(g, **p)`."""
    import bpy
    cle = (nom, f.__name__, repr(sorted(p.items(), key=lambda x: x[0])))
    m = _CACHE.get(cle)
    if m is not None:
        try:
            return m
        except ReferenceError:
            pass
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    g = Graphe(m.node_tree)
    s = f(g, **p)
    _monte(m, g, s)
    _CACHE[cle] = m
    return m


def oublie():
    _CACHE.clear()
    REG.clear()


def _monte(m, g, s):
    sortie = g.noeud("ShaderNodeOutputMaterial")
    if s.get("verre"):  # verre et liquide : un seul lobe, plus rapide et sans perte
        b = g.noeud("ShaderNodeBsdfGlass")
        for k, v in (("Color", s["couleur"]), ("Roughness", s["rug"]), ("IOR", s.get("ior", 1.5))):
            g.pose(b.inputs[k], v)
        if s.get("relief") is not None:
            n = g.noeud("ShaderNodeBump")
            n.inputs["Strength"].default_value, n.inputs["Distance"].default_value = 1.0, 1.0
            g.pose(n.inputs["Height"], s["relief"])
            g.a.links.new(n.outputs[0], b.inputs["Normal"])
        g.a.links.new(b.outputs[0], sortie.inputs[0])
        _volume(g, s, sortie)
        REG[m.name] = dict(g=g, s=s, bsdf=b, sortie=sortie, normale=None)
        return
    b = g.noeud("ShaderNodeBsdfPrincipled")
    P = lambda n, v: v is not None and g.pose(b.inputs[n], v)
    P("Base Color", s.get("couleur", (0.5, 0.5, 0.5)))
    P("Roughness", s.get("rug", 0.5))
    P("Metallic", s.get("metal", 0.0))
    P("IOR", s.get("ior", 1.5))
    P("Transmission Weight", s.get("trans"))
    P("Alpha", s.get("alpha"))
    if "sss" in s:
        P("Subsurface Weight", s["sss"])
        P("Subsurface Radius", s.get("sss_teinte", (1.0, 0.45, 0.2)))
        P("Subsurface Scale", s.get("sss_rayon", 0.2))
    if "vernis" in s:
        P("Coat Weight", s["vernis"])
        P("Coat Roughness", s.get("vernis_rug", 0.08))
    if "voile" in s:
        P("Sheen Weight", s["voile"])
        P("Sheen Roughness", 0.45)
        P("Sheen Tint", s.get("voile_teinte", (1, 1, 1)))
    if "film" in s:
        P("Thin Film Thickness", s["film"])
        P("Thin Film IOR", 1.38)
    if "lueur" in s:
        P("Emission Color", s["lueur"])
        P("Emission Strength", s.get("force", 1.0))
    if s.get("relief") is not None:
        n = g.noeud("ShaderNodeBump")
        n.inputs["Strength"].default_value, n.inputs["Distance"].default_value = 1.0, 1.0
        g.pose(n.inputs["Height"], s["relief"])
        g.a.links.new(n.outputs[0], b.inputs["Normal"])
        if "vernis" in s:
            n2 = g.noeud("ShaderNodeBump")
            n2.inputs["Strength"].default_value, n2.inputs["Distance"].default_value = 0.35, 1.0
            g.pose(n2.inputs["Height"], s["relief"])
            g.a.links.new(n2.outputs[0], b.inputs["Coat Normal"])
    g.a.links.new(b.outputs[0], sortie.inputs[0])
    _volume(g, s, sortie)
    REG[m.name] = dict(g=g, s=s, bsdf=b, sortie=sortie, normale=b.inputs["Normal"].links[0].from_socket if b.inputs["Normal"].links else None)


def _volume(g, s, sortie):
    if "volume" not in s:
        return
    x = s["volume"]
    va = g.noeud("ShaderNodeVolumeAbsorption")
    g.pose(va.inputs["Color"], x["teinte"]), g.pose(va.inputs["Density"], x["absorbe"])
    vs = g.noeud("ShaderNodeVolumeScatter")
    g.pose(vs.inputs["Color"], x.get("diffuse_teinte", (1, 1, 1))), g.pose(vs.inputs["Density"], x["diffuse"])
    vs.inputs["Anisotropy"].default_value = x.get("anis", 0.35)
    ad = g.noeud("ShaderNodeAddShader")
    g.a.links.new(va.outputs[0], ad.inputs[0]), g.a.links.new(vs.outputs[0], ad.inputs[1])
    if "lueur" in x:
        e = g.noeud("ShaderNodeEmission")
        g.pose(e.inputs[0], x["lueur"][0]), g.pose(e.inputs[1], x["lueur"][1])
        a2 = g.noeud("ShaderNodeAddShader")
        g.a.links.new(ad.outputs[0], a2.inputs[0]), g.a.links.new(e.outputs[0], a2.inputs[1])
        ad = a2
    g.a.links.new(ad.outputs[0], sortie.inputs[1])


# ---- aides ------------------------------------------------------------------------------------------------
def patine(g, p, clair, sombre, graine=0, tailles=(3.0, 0.8, 0.22), force=1.0):
    """Trois tailles de variation entre deux couleurs."""
    a = g.bruit(p, tailles[0], 3, 0.5, 0.4, graine)
    b = g.bruit(p, tailles[1], 4, 0.6, 0.0, graine + 1)
    c = g.bruit(p, tailles[2], 3, 0.6, 0.0, graine + 2)
    t = (a * 0.5 + b * 0.32 + c * 0.18).borne(0.5 - 0.17 / force, 0.5 + 0.17 / force)
    return g.mel(sombre, clair, t)


def crasse(g, p, graine=0, seuil=0.55, larg=0.4):
    """Masque de saleté : fort dans les creux, irrégulier."""
    n = g.bruit(p, 0.5, 5, 0.65, 0.3, graine + 31)
    return (g.att("occ") + (n - 0.5) * 0.55).lisse(seuil + larg / 2, seuil - larg / 2)


def usure(g, p, graine=0, seuil=0.60, larg=0.16):
    """Masque d'usure : arêtes saillantes, mangées par le bruit."""
    n = g.bruit(p, 0.35, 5, 0.65, 0.2, graine + 47)
    return (g.att("courb") + (n - 0.5) * 0.35).lisse(seuil - larg / 2, seuil + larg / 2)


def poussiere(g, p, graine=0, force=0.5):
    n = g.bruit(p, 0.9, 5, 0.6, 0.0, graine + 61)
    return (g.normale().z * 0.6 + n * 0.8).lisse(0.72, 1.18) * force


class _Loupe:
    """Le même graphe, mais les longueurs y sont divisées : une matière d'objet de poche passe à la taille d'un manteau."""

    def __init__(s, g, e):
        s.__dict__.update(_g=g, _e=e)

    def __getattr__(s, k):
        return getattr(s._g, k)

    def pos(s):
        return s._g.pos() * (1 / s._e)

    def uv(s, nom="UV"):
        return s._g.uv(nom) * (1 / s._e) if nom == "UV" else s._g.uv(nom)


def agrandi(g, recette=None, echelle=3.0, **p):
    """Matière `recette`, grain agrandi `echelle` fois."""
    r = recette(_Loupe(g, echelle), **p)
    if r.get("relief") is not None:
        r["relief"] = r["relief"] * echelle
    if "sss_rayon" in r:
        r["sss_rayon"] = r["sss_rayon"] * echelle
    return r


# ---- verre et liquides --------------------------------------------------------------------------------------
def verre(g, teinte=(0.86, 0.95, 0.92), rug=0.02, onde=1.0, sale=0.6, graine=0, givre=0.0):
    p = g.pos()
    gras = g.bruit(p, 1.6, 5, 0.65, 0.6, graine + 5).lisse(0.50, 0.72) * sale
    fin = g.bruit(p, 0.12, 3, 0.6, 0.0, graine + 6)
    use = usure(g, p, graine, 0.66, 0.2) * sale
    r = (gras * (fin * 0.16 + 0.05) + use * 0.16 + rug + givre * 0.35)
    creux = g.att("occ").lisse(0.55, 0.15)
    c = g.mel(teinte, tuple(x * 0.62 for x in teinte), creux * 0.6 * sale)
    h = (g.bruit(p, 2.6, 2, 0.5, 0.3, graine) - 0.5) * (0.055 * onde) + (g.bruit(p, 0.55, 2, 0.5, 0, graine + 2) - 0.5) * (0.0045 * onde)
    # petites bulles prises dans la masse
    d = g.cellules(p, 0.42, alea=1.0)
    h = h + d.lisse(0.085, 0.03) * 0.004 * onde
    return dict(couleur=c, rug=r, trans=1.0, ior=1.5, relief=h, verre=True)


def liquide(g, teinte=(1.0, 0.45, 0.04), absorbe=0.35, diffuse=0.08, trouble=0.6, lueur=0.0, vif=None, graine=0, zmin=0.0, zmax=6.0, fond=0.0, taille=1.7, ior=1.34, col=None):
    """Liquide coloré dans la masse. `teinte` est ce qui traverse un centimètre, `diffuse` le trouble laiteux.

    `trouble` règle les volutes, `fond` assombrit le bas (dépôt), `lueur` ajoute une lumière propre très douce.
    `col` : (hauteur, facteur) renforce la couleur au-dessus d'une hauteur, là où le verre devient étroit.
    """
    p = g.pos()
    v = g.bruit(p, taille, 4, 0.55, 1.4, graine)
    f = g.bruit(p, taille * 0.32, 3, 0.55, 0.8, graine + 3)
    m = (v * 0.7 + f * 0.3).lisse(0.40, 0.62)
    bas = p.z.lisse(zmax * 0.55 + zmin * 0.45, zmin) * fond
    x = dict(teinte=teinte, absorbe=(m * (1.6 * trouble) + (1 - 0.6 * trouble) + bas) * absorbe, diffuse=(m * (2.2 * trouble) + (1 - 0.8 * trouble) + bas) * diffuse,
             diffuse_teinte=tuple(0.35 + 0.65 * c for c in teinte))
    k = 1.0
    if col:
        k = p.z.lisse(col[0] - 0.6, col[0] + 0.6, 1.0, col[1])
        x["absorbe"], x["diffuse"] = x["absorbe"] * k, x["diffuse"] * k
    if lueur:
        x["lueur"] = (vif or teinte, ((v * 0.6 + f * 0.4).lisse(0.46, 0.66) * 0.75 + 0.25) * lueur * k)
    return dict(couleur=(1, 1, 1), rug=0.0, trans=1.0, ior=ior, volume=x, verre=True)


def sirop(g, clair=(1.0, 0.52, 0.09), sombre=(0.42, 0.09, 0.008), graine=0, lueur=0.0, rug=0.06):
    """Sève ou miel vus en petite épaisseur : surface brillante, couleur dans la masse."""
    p = g.pos()
    v = g.bruit(p, 0.9, 4, 0.55, 0.8, graine)
    c = g.mel(sombre, clair, v.lisse(0.34, 0.68))
    return dict(couleur=c, rug=rug, sss=0.8, sss_rayon=0.35, sss_teinte=(1.0, 0.42, 0.10), vernis=1.0, vernis_rug=0.03, ior=1.46,
                relief=(g.bruit(p, 0.8, 2, 0.5, 0.2, graine + 1) - 0.5) * 0.02, lueur=g.mel(sombre, clair, 0.8), force=lueur)


def sceau(g, clair=(1.0, 0.46, 0.055), sombre=(0.30, 0.055, 0.004), graine=0, lueur=0.0):
    """Sève durcie, pressée d'une marque : claire sur le relief, sombre au fond, pour se lire en petit."""
    p = g.pos()
    t = (g.att("occ") * 0.75 + (g.att("courb") - 0.5) * 1.1 + (g.bruit(p, 0.4, 3, 0.6, 0.4, graine) - 0.5) * 0.35).lisse(0.42, 0.86)
    c = g.mel(sombre, clair, t)
    return dict(couleur=c, rug=0.20, sss=0.45, sss_rayon=0.10, sss_teinte=(1.0, 0.40, 0.10), vernis=0.9, vernis_rug=0.10,
                relief=(g.bruit(p, 0.22, 2, 0.5, 0, graine + 2) - 0.5) * 0.010, lueur=c, force=0.10 + lueur)


# ---- végétal ------------------------------------------------------------------------------------------------
def liege(g, graine=0):
    p = g.pos()
    c = patine(g, p, (0.46, 0.285, 0.145), (0.27, 0.150, 0.068), graine, (1.2, 0.30, 0.09))
    grain = g.cellules(p * (1, 1, 1.5), 0.10)
    trous = g.bruit(p, 0.24, 4, 0.7, 0.4, graine + 4).lisse(0.60, 0.70)
    lent = g.bruit(p * (1.0, 1.0, 4.5), 0.42, 3, 0.6, 0.5, graine + 9).lisse(0.62, 0.70)
    n = (trous + lent).min(1.0)
    c = g.mel(c, (0.075, 0.036, 0.016), n * 0.85)
    c = g.mel(c, (0.10, 0.052, 0.024), crasse(g, p, graine, 0.45, 0.5) * 0.7)
    h = grain * 0.010 - n * 0.045 + (g.bruit(p, 0.06, 3, 0.6, 0, graine) - 0.5) * 0.008
    return dict(couleur=c, rug=0.86, relief=h, sss=0.06, sss_rayon=0.08)


def bois(g, clair=BOIS[1], sombre=BOIS[0], sens="z", cerne=0.32, graine=0, use=0.7, huile=0.0, veine=1.0, noeuds=0.6, fentes=0.8, grise=0.0, droit=False):
    """Bois débité : cernes étirés dans le fil, nœuds que le fil contourne, fentes de séchage, pores, coups et taches d'eau.

    `grise` : bois flotté. Le soleil et le sel l'ont argenté, le tendre est creusé, seuls les cernes durs restent en relief.
    `droit` : bois cintré. La place dans la planche d'avant se lit dans les attributs fx, fy et fz du maillage."""
    p = g.xyz(g.att("fx"), g.att("fy"), g.att("fz")) if droit else g.pos()
    e = {"x": (0.09, 1, 1), "y": (1, 0.09, 1), "z": (1, 1, 0.09)}[sens]
    fil = lambda k: tuple(k if x < 1 else 1.0 for x in e)
    k = oeil = 0.0
    q = p * e + g.bruit3(p * fil(0.16), 2.6, 2, graine) * 0.75
    d, d2 = (q.y if sens != "y" else q.x), (q.z if sens != "z" else q.x)
    onde = (d * 0.85 + d2 * 0.5 + g.bruit(q, 1.5, 2, 0.5, 0, graine) * 1.5) / cerne
    if noeuds:                                       # un nœud est une branche morte : un œil sombre, et le fil qui s'écarte autour
        k = g.cellules(p * fil(0.42) + g.bruit3(p, 2.0, 2, graine + 9) * 0.35, 4.6).lisse(0.34, 0.03)
        onde = onde + k * k * 3.2 * noeuds
        oeil = k.lisse(0.70, 0.90) * noeuds
    cer = onde.frac()
    dur = cer.lisse(0.42, 0.90) * cer.lisse(1.0, 0.955)                                       # bois d'été : mince, sombre et dur
    fibre = g.bruit(p * fil(0.045), 0.060, 3, 0.68, 0, graine + 3)
    tache = g.bruit(p * fil(0.5), 2.6, 4, 0.55, 0.3, graine + 5)
    t = (0.92 - dur * 0.62 * veine + (fibre - 0.5) * 0.85 + (tache - 0.5) * 0.95)
    c = g.mel(sombre, clair, t.borne(0.05, 0.98))
    c = g.mel(c, c * (1.16, 0.90, 0.70), g.bruit(p * fil(0.3), 1.5, 3, 0.5, 0.2, graine + 6).lisse(0.48, 0.66) * 0.75)     # un fil plus roux
    pores = g.bruit(p * fil(0.06), 0.040, 2, 0.6, 0, graine + 8).lisse(0.61, 0.70)
    c = g.mel(c, tuple(x * 0.40 for x in sombre), pores * 0.65)
    creux = dur * -0.012 * veine * (1 + 3.0 * grise)
    if noeuds:
        anneau = (k * 26.0).sin() * 0.5 + 0.5
        c = g.mel(c, tuple(x * 0.55 for x in sombre), (k.lisse(0.30, 0.72) * 0.50 * noeuds).borne(0, 1))
        c = g.mel(c, g.mel(tuple(x * 0.22 for x in sombre), tuple(x * 0.95 for x in sombre), anneau), oeil * 0.92)
        creux = creux + oeil * 0.030
    if fentes:                                       # la fente suit le fil, s'ouvre et se referme
        f = (g.bruit(p * fil(0.040) + g.bruit3(p, 1.3, 2, graine + 2) * 0.05, 0.42, 1, 0.4, 0, graine + 10) - 0.5).abs()
        f = f.lisse(0.020, 0.005) * g.bruit(p * fil(0.30), 2.0, 2, 0.5, 0, graine + 11).lisse(0.50, 0.60) * fentes
        c = g.mel(c, tuple(x * 0.10 for x in sombre), f * 0.95)
        creux = creux + f * 0.085
    if grise:
        gr = g.mel((0.155, 0.140, 0.122), (0.430, 0.405, 0.365), (0.80 - dur * 0.55 + (fibre - 0.5) * 1.1 + (tache - 0.5) * 0.8).borne(0.05, 0.95))
        c = g.mel(c, gr, grise * (1 - (oeil + 0.0 if not noeuds else oeil) * 0.5) * (0.72 + (tache - 0.5) * 1.2).borne(0.35, 1.0) if noeuds else grise)
    u = usure(g, p, graine, 0.60, 0.16) * use
    c = g.mel(c, tuple(min(1, x * 1.45 + 0.02) for x in clair), u * 0.60 * (1 - grise * 0.6))
    sa = crasse(g, p, graine, 0.45, 0.5)
    c = g.mel(c, tuple(x * 0.30 for x in sombre), sa * 0.8)
    m0 = g.bruit(p, 3.2, 4, 0.55, 0.5, graine + 12)                                            # plaques humides, bordées d'un liseré de tanin
    mouille, lisere = m0.lisse(0.52, 0.57), m0.lisse(0.515, 0.535) * m0.lisse(0.580, 0.545)
    c = g.mel(c, c * (0.60, 0.56, 0.53), mouille * 0.55 + lisere * 0.35)
    h = fibre * 0.016 - pores * 0.022 - creux
    return dict(couleur=c, rug=(fibre * 0.20 + 0.52 + grise * 0.18 - huile * 0.22 + sa * 0.12 - u * 0.12 - mouille * 0.17), relief=h)


def mousse(g, graine=0, clair=(0.165, 0.225, 0.045), sombre=(0.018, 0.033, 0.008)):
    """Mousse vivante : sombre au cœur, jaune-vert au bout des brins, sèche par endroits."""
    p = g.pos()
    n, f = g.bruit(p, 0.9, 4, 0.6, 0.3, graine), g.bruit(p, 0.10, 3, 0.7, 0, graine + 2)
    c = g.mel(sombre, clair, (f * 0.9 + n * 0.5 - 0.22 + g.att("bout") * 0.45).borne(0.03, 0.97))
    c = g.mel(c, (0.210, 0.150, 0.060), g.bruit(p, 1.6, 3, 0.6, 0.4, graine + 4).lisse(0.56, 0.70) * 0.6)
    return dict(couleur=c, rug=0.94, relief=f * 0.05, voile=0.6, voile_teinte=(0.55, 0.65, 0.25))


def bois_flotte(g, graine=0, clair=(0.27, 0.175, 0.100), sombre=(0.070, 0.038, 0.020), **k):
    """Bois roulé par la mer : argenté au soleil, brun là où la corde l'a protégé."""
    return bois(g, clair, sombre, graine=graine, **{**dict(grise=0.85, veine=1.2, fentes=1.0, noeuds=0.9, use=0.5), **k})


def corde(g, clair=CORDE[1], sombre=CORDE[0], graine=0, fil=26.0, sale=0.6):
    """Brins filés : fibres en hélice sur chaque toron."""
    p = g.pos()
    u = g.uv()
    a = u.x * fil + u.y * fil * 0.55
    w = ((a * 1.0).sin() * 0.5 + 0.5)
    n = g.bruit(p, 0.10, 3, 0.65, 0, graine)
    v = g.bruit(p, 0.9, 3, 0.55, 0, graine + 2)
    c = g.mel(sombre, clair, (w * 0.30 + n * 0.45 + v * 0.40).borne(0.28, 0.82))
    k = g.att("occ").lisse(0.72, 0.25)
    c = g.mel(c, tuple(x * 0.32 for x in sombre), k * (0.55 + sale * 0.4))
    return dict(couleur=c, rug=0.88, relief=w * 0.010 + n * 0.014, voile=0.35, voile_teinte=clair)


def bois_sale(g, lignes=(), graine=0, **k):
    """Bois flotté où la mer est montée plusieurs fois : une ligne de sel blanc à chaque hauteur."""
    r = bois_flotte(g, graine, **k)
    p = g.pos()
    n = (g.bruit(p, 1.6, 4, 0.6, 0.3, graine + 71) - 0.5) * 1.5
    grain = g.bruit(p, 0.13, 3, 0.7, 0, graine + 72)
    t = 0.0
    for j, z in enumerate(lignes):
        e = p.z + n - z
        t = e.lisse(-0.10, 0.02) * e.lisse(1.6 + 0.5 * j, 0.0) * (1.0 - 0.18 * j) + t        # net dessous, fondu dessus
    t = (t * (grain * 1.5 - 0.15)).borne(0, 0.9)
    r["couleur"] = g.mel(r["couleur"], (0.60, 0.59, 0.56), t * 0.85)
    r["rug"] = g.mel(r["rug"], 0.95, t)
    r["relief"] = r["relief"] + t * grain * 0.025
    return r


def soie(g, clair=(0.640, 0.585, 0.490), sombre=(0.250, 0.205, 0.150), graine=0, sale=0.8, reflet=0.5):
    """Cordon de nacre : soie pâle tordue serré, un peu lustrée, grise là où la main passe."""
    p = g.pos()
    u = g.uv()
    w = ((u.x * 34.0 + u.y * 17.0).sin() * 0.5 + 0.5)
    n = g.bruit(p, 0.11, 3, 0.65, 0, graine)
    v = g.bruit(p, 1.3, 4, 0.55, 0, graine + 2)
    c = g.mel(sombre, clair, (w * 0.22 + n * 0.30 + v * 0.55).borne(0.25, 0.70))
    c = g.mel(c, c * (0.90, 1.02, 1.08), g.bruit(p, 0.7, 2, 0.5, 0, graine + 4).lisse(0.45, 0.65) * reflet)
    k = g.att("occ").lisse(0.72, 0.28)
    c = g.mel(c, tuple(x * 0.28 for x in sombre), k * (0.45 + sale * 0.45))
    c = g.mel(c, c * (0.62, 0.55, 0.47), g.bruit(p, 2.2, 4, 0.6, 0.4, graine + 5).lisse(0.50, 0.66) * sale * 0.55)
    return dict(couleur=c, rug=0.48 + n * 0.16 + k * 0.2, relief=w * 0.008 + n * 0.008, voile=0.30, voile_teinte=(0.92, 0.95, 1.0))


def feuille(g, clair=(0.22, 0.34, 0.055), sombre=(0.050, 0.115, 0.020), graine=0, sec=0.0, luisant=0.0):
    p = g.pos()
    u, v = g.att("u"), g.att("v")
    m = (v - 0.5).abs() * 2
    nerv = m.lisse(0.10, 0.0)
    sec_ = (((u * 1.0 + m * 0.42) * 8.0).frac() - 0.5).abs().lisse(0.40, 0.50) * m.lisse(0.0, 0.15) * m.lisse(1.0, 0.8)
    t = g.bruit(p, 0.7, 4, 0.6, 0.2, graine)
    c = g.mel(sombre, clair, (t * 0.7 + u * 0.35).borne(0.25, 0.85))
    c = g.mel(c, tuple(min(1, x * 1.5 + 0.05) for x in clair), (nerv * 0.85 + sec_ * 0.45).min(1.0))
    if sec:
        c = g.mel(c, (0.26, 0.13, 0.035), (g.bruit(p, 0.5, 4, 0.6, 0.4, graine + 3) + m * 0.35).lisse(0.62, 0.95) * sec)
    h = nerv * 0.030 + sec_ * 0.012 + (g.bruit(p, 0.10, 2, 0.5, 0, graine) - 0.5) * 0.006
    return dict(couleur=c, rug=0.46 - 0.2 * luisant, relief=h, sss=0.35, sss_rayon=0.10, sss_teinte=(0.5, 1.0, 0.15), vernis=0.25 * (1 + luisant), vernis_rug=0.25)


# ---- cire, papier, toile, cuir ---------------------------------------------------------------------------------
def cire(g, clair=(0.36, 0.030, 0.020), sombre=(0.135, 0.010, 0.010), graine=0, rug=0.30):
    p = g.pos()
    c = patine(g, p, clair, sombre, graine, (1.6, 0.5, 0.16), 1.2)
    k = crasse(g, p, graine, 0.42, 0.5)
    c = g.mel(c, tuple(x * 0.4 for x in sombre), k * 0.6)
    u = usure(g, p, graine, 0.62, 0.2)
    c = g.mel(c, tuple(min(1, x * 1.45 + 0.03) for x in clair), u * 0.5)
    h = (g.bruit(p, 0.35, 3, 0.55, 0.3, graine) - 0.5) * 0.022
    return dict(couleur=c, rug=g.bruit(p, 0.4, 3, 0.6, 0, graine + 3) * 0.22 + rug - 0.08, relief=h, sss=0.35, sss_rayon=0.12, sss_teinte=(1.0, 0.25, 0.12), vernis=0.35, vernis_rug=0.22)


def papier(g, image=None, clair=(0.66, 0.54, 0.36), sombre=(0.36, 0.25, 0.13), encre=(0.045, 0.030, 0.026), graine=0, vieux=0.7):
    """Papier chiffon. `image` : dessin à l'encre, posé sur les UV « dessin » entre 0 et 1."""
    p = g.pos()
    c = patine(g, p, clair, sombre, graine, (2.2, 0.6, 0.12), 0.8)
    u = g.att("u")
    v = g.att("v")
    bord = ((u - 0.5).abs() * 2).max((v - 0.5).abs() * 2)
    b = (bord + (g.bruit(p, 0.55, 5, 0.65, 0.3, graine + 2) - 0.5) * 0.7).lisse(0.72, 1.12)
    c = g.mel(c, tuple(x * 0.42 for x in sombre), b * vieux)
    aur = (g.bruit(p, 1.1, 2, 0.5, 0.6, graine + 8) - 0.55).abs().lisse(0.05, 0.0) * g.bruit(p, 2.0, 2, 0.5, 0, graine + 9).lisse(0.5, 0.65)
    c = g.mel(c, sombre, aur * 0.5 * vieux)
    fib = g.bruit(p, 0.035, 3, 0.7, 0, graine)
    h = (fib - 0.5) * 0.010
    if image is not None:
        t, _ = g.image(image, g.uv("dessin"), "CLIP")
        e = (t.gris() * 1.0)
        mang = g.bruit(p, 0.05, 3, 0.7, 0, graine + 4).lisse(0.26, 0.46)
        c = g.mel(c, encre, e * mang * 0.93)
    k = crasse(g, p, graine, 0.35, 0.5)
    c = g.mel(c, tuple(x * 0.4 for x in sombre), k * 0.6)
    return dict(couleur=c, rug=0.80, relief=h, sss=0.10, sss_rayon=0.04)


def toile(g, clair=LIN[1], sombre=LIN[0], maille=0.075, graine=0, sale=0.6, rayures=None, voile=0.4):
    """Toile tissée, avec ses fils, ses plis salis et ses arêtes blanchies. `rayures` : (couleur, pas, largeur)."""
    p = g.pos()
    u = g.uv()
    n = g.bruit3(p, 1.1, 2, graine) * (maille * 1.2)
    a, b = (u.x + n.x) / maille, (u.y + n.y) / maille
    da, db = a.frac() - 0.5, b.frac() - 0.5
    dam = ((a.plancher() + b.plancher()) % 2.0)
    fa, fb = (0.25 - da * da) * 4, (0.25 - db * db) * 4
    h = g.mel(fa * 0.6 + fb * 0.18, fb * 0.6 + fa * 0.18, dam)
    fil = g.bruit(p, maille * 0.8, 2, 0.6, 0, graine + 1)
    base = patine(g, p, clair, sombre, graine, (3.0, 0.9, 0.25), 0.8)
    if rayures:
        col, pas, larg = rayures
        rx = ((u.x / pas).frac() - 0.5).abs().lisse(larg / 2 + 0.02, larg / 2 - 0.02)
        ry = ((u.y / pas).frac() - 0.5).abs().lisse(larg / 2 + 0.02, larg / 2 - 0.02)
        base = g.mel(base, col, (rx * 0.62 + ry * 0.62).min(1.0) * (fil * 0.5 + 0.62).min(1.0))
    c = g.mel(base * 0.52, base * 1.12, (h * 0.8 + fil * 0.35).borne(0.15, 0.95))
    k = crasse(g, p, graine, 0.50, 0.55)
    c = g.mel(c, tuple(x * 0.30 for x in sombre), k * sale)
    w = usure(g, p, graine, 0.62, 0.22)
    c = g.mel(c, tuple(min(1, x * 1.35 + 0.02) for x in clair), w * 0.4)
    return dict(couleur=c, rug=0.90, relief=h * maille * 0.30 + (fil - 0.5) * maille * 0.10, voile=voile, voile_teinte=clair)


def cuir(g, clair=(0.215, 0.105, 0.048), sombre=(0.062, 0.028, 0.014), graine=0, use=0.8, cire_=0.3):
    p = g.pos()
    c = patine(g, p, clair, sombre, graine, (2.8, 0.8, 0.2), 1.0)
    d = g.cellules(p, 0.11, "DISTANCE_TO_EDGE")
    pli = d.lisse(0.0, 0.12)
    rid = g.bruit(p, 0.9, 5, 0.6, 1.2, graine + 5)
    rides = (rid - 0.5).abs().lisse(0.0, 0.035)
    u = usure(g, p, graine, 0.59, 0.18) * use
    c = g.mel(c, tuple(min(1, x * 1.9 + 0.02) for x in clair), u * 0.75)
    k = crasse(g, p, graine, 0.48, 0.5)
    c = g.mel(c, tuple(x * 0.35 for x in sombre), k * 0.85)
    c = g.mel(tuple(x * 0.6 for x in sombre), c, pli * 0.35 + 0.65)
    h = pli * 0.008 + rides * 0.010 + (g.bruit(p, 0.5, 3, 0.5, 0, graine) - 0.5) * 0.02
    return dict(couleur=c, rug=(g.bruit(p, 0.5, 4, 0.6, 0, graine + 2) * 0.30 + 0.42 - cire_ * 0.12 + k * 0.15), relief=h, vernis=0.15)


# ---- métaux -----------------------------------------------------------------------------------------------------
def metal(g, sombre, moyen, poli, oxyde=None, graine=0, martele=0.0, use=0.8, oxy=0.6, rug=0.42, raye=0.5):
    """Métal travaillé : creux sales, arêtes polies, oxydation qui coule depuis les plis."""
    p = g.pos()
    c = patine(g, p, moyen, sombre, graine, (2.4, 0.6, 0.15), 1.1)
    m, r = 1.0, g.bruit(p, 0.35, 5, 0.65, 0.2, graine + 3) * 0.34 + rug - 0.17
    u = usure(g, p, graine, 0.575, 0.15) * use
    c = g.mel(c, poli, u)
    r = r - u * 0.16
    h = (g.bruit(p, 0.9, 3, 0.5, 0, graine + 4) - 0.5) * 0.025
    if martele:
        d = g.cellules(p, martele, "SMOOTH_F1")
        h = h + d * d * (martele * 0.10)
    if raye:
        q = p * (1.0, 0.06, 1.0) + g.bruit3(p, 1.0, 1, graine) * 0.1
        ry = g.bruit(q, 0.05, 2, 0.6, 0, graine + 7).lisse(0.66, 0.72) * g.bruit(p, 1.2, 2, 0.5, 0, graine + 8).lisse(0.45, 0.65)
        h = h - ry * 0.004 * raye
        r = r + ry * 0.12 * raye
    if oxyde:
        n = g.bruit(p, 0.7, 6, 0.62, 0.5, graine + 11)
        o = (g.att("occ") * 0.62 + n * 0.75 + (u * 0.5)).lisse(1.06 + 0.14 * oxy, 0.62 + 0.24 * oxy) * oxy
        t = g.bruit(p, 0.16, 4, 0.7, 0, graine + 12)
        co = g.mel(oxyde[0], oxyde[1], t.borne(0.3, 0.7))
        c = g.mel(c, co, o)
        m = g.mel(1.0, 0.12, o)
        r = g.mel(r, 0.86, o)
        h = h + o * (t * 0.020 + 0.004)
    k = crasse(g, p, graine, 0.34, 0.40)
    c = g.mel(c, tuple(x * 0.25 for x in sombre), k * 0.85)
    r = g.mel(r, 0.85, k * 0.7)
    return dict(couleur=c, rug=r, metal=m, relief=h)


def cuivre(g, graine=0, oxy=0.6, martele=0.0, use=0.8, rug=0.40):
    return metal(g, *CUIVRE, VERDET, graine, martele, use, oxy, rug)


def fer(g, graine=0, martele=0.0, rouille=0.35, use=0.8, rug=0.46):
    return metal(g, FER[0], FER[1], (0.36, 0.35, 0.34), ((0.10, 0.032, 0.012), (0.27, 0.095, 0.030)), graine, martele, use, rouille, rug)


def bronze(g, graine=0, oxy=0.45, martele=0.0):
    return metal(g, (0.105, 0.062, 0.022), (0.36, 0.225, 0.080), (0.74, 0.52, 0.24), VERDET, graine, martele, 0.85, oxy, 0.38)


def laiton(g, graine=0, oxy=0.35, martele=0.0, use=0.9):
    """Laiton de quincaillier : bruni par la main et le sel, doré seulement là où quelque chose le frotte."""
    r = metal(g, (0.060, 0.034, 0.012), (0.255, 0.150, 0.048), (0.70, 0.48, 0.195), VERDET, graine, martele, use, oxy, 0.46, 0.8)
    p = g.pos()
    br = g.bruit(p, 1.1, 5, 0.62, 0.6, graine + 51).lisse(0.44, 0.60)                            # le bruni s'en va par plaques
    r["couleur"] = g.mel(r["couleur"], r["couleur"] * (0.46, 0.38, 0.34), br * 0.75 * (1 - usure(g, p, graine, 0.58, 0.18)))
    r["rug"] = r["rug"] + br * 0.12
    pi = g.cellules(p + g.bruit3(p, 0.3, 2, graine) * 0.12, 0.26).lisse(0.16, 0.08) * g.bruit(p, 1.3, 3, 0.6, 0.2, graine + 52).lisse(0.50, 0.62)
    r["couleur"] = g.mel(r["couleur"], (0.030, 0.022, 0.014), pi * 0.8)
    r["relief"] = r["relief"] - pi * 0.020
    return r


def orfevre(g, graine=0):
    """Or pâle, réservé aux pièces légendaires."""
    return metal(g, (0.30, 0.165, 0.045), (0.78, 0.50, 0.19), (1.0, 0.78, 0.42), None, graine, 0.0, 0.9, 0.0, 0.26, 0.3)


# ---- terre, pierre, os ------------------------------------------------------------------------------------------
def gres(g, email=(0.045, 0.110, 0.120), clair=None, terre=(0.235, 0.120, 0.065), limite=None, graine=0, craquele=0.6, moucheté=0.4):
    """Grès émaillé : la terre nue reste visible sous une ligne d'émail irrégulière à la hauteur `limite`."""
    p = g.pos()
    clair = clair or tuple(min(1, x * 2.3 + 0.02) for x in email)
    c = patine(g, p, clair, email, graine, (2.6, 0.7, 0.12), 0.9)
    fin_ = usure(g, p, graine, 0.60, 0.22)
    c = g.mel(c, terre, fin_ * 0.75)  # l'émail s'amincit sur les arêtes
    if moucheté:
        s = g.cellules(p, 0.28).lisse(0.14, 0.05) * g.bruit(p, 0.9, 2, 0.5, 0, graine + 3).lisse(0.42, 0.6)
        c = g.mel(c, (0.045, 0.024, 0.014), s * moucheté)
    cr = g.cellules(p + g.bruit3(p, 0.8, 2, graine) * 0.35, 0.62, "DISTANCE_TO_EDGE").lisse(0.022, 0.0) * craquele
    c = g.mel(c, tuple(x * 0.3 for x in email), cr * 0.55)
    r, v = 0.13, 1.0
    h = (g.bruit(p, 1.3, 2, 0.5, 0, graine) - 0.5) * 0.030 - cr * 0.004
    if limite is not None:
        l = (p.z + (g.bruit(p * (1, 1, 0.15), 0.9, 3, 0.55, 0.4, graine + 6) - 0.5) * 1.5)
        nu = l.lisse(limite + 0.03, limite - 0.03)
        t = patine(g, p, tuple(x * 1.25 for x in terre), tuple(x * 0.62 for x in terre), graine + 20, (1.6, 0.4, 0.08), 1.0)
        c = g.mel(c, t, nu)
        lev = l.lisse(limite - 0.02, limite + 0.10) * l.lisse(limite + 0.32, limite + 0.08)
        h = g.mel(h + lev * 0.035 + 0.030, (g.bruit(p, 0.07, 3, 0.7, 0, graine) - 0.5) * 0.022, nu)
        r = g.mel(r, 0.82, nu)
        v = g.mel(1.0, 0.0, nu)
    k = crasse(g, p, graine, 0.35, 0.45)
    c = g.mel(c, (0.035, 0.024, 0.016), k * 0.6)
    return dict(couleur=c, rug=r, relief=h, vernis=v, vernis_rug=0.07)


def ivoire(g, graine=0, clair=IVOIRE[1], sombre=IVOIRE[0], lignes=1.0):
    p = g.pos()
    c = patine(g, p, clair, sombre, graine, (2.4, 0.7, 0.2), 0.9)
    st = ((p.z * 1.0 + g.bruit(p, 1.8, 3, 0.5, 0, graine) * 0.9) / 0.16).sin() * 0.5 + 0.5
    c = g.mel(c, sombre, st * 0.30 * lignes)
    k = crasse(g, p, graine, 0.52, 0.55)
    c = g.mel(c, (0.115, 0.062, 0.028), k * 0.85)
    u = usure(g, p, graine, 0.62, 0.2)
    c = g.mel(c, (0.90, 0.86, 0.76), u * 0.5)
    fi = g.cellules(p * (1, 1, 0.35), 0.8, "DISTANCE_TO_EDGE").lisse(0.012, 0.0) * g.bruit(p, 1.5, 2, 0.5, 0, graine + 7).lisse(0.5, 0.6)
    c = g.mel(c, (0.10, 0.05, 0.022), fi * 0.7)
    return dict(couleur=c, rug=0.34, relief=st * 0.004 * lignes - fi * 0.012, sss=0.25, sss_rayon=0.18, vernis=0.4, vernis_rug=0.18)


def lumiere(g, couleur=AMBRE[1], force=2.0, coeur=None):
    """Petite source : le cœur est plus clair que le bord, sans jamais virer au blanc."""
    r = g.rasant()
    return dict(couleur=(0, 0, 0), rug=1.0, lueur=g.mel(coeur or tuple(min(1, x * 0.75 + 0.18) for x in couleur), couleur, r.lisse(0.05, 0.65)), force=force)


def feu(g, couleur=AMBRE[1], coeur=AMBRE[0], force=1.0):
    """Lumière vive et colorée : le bord garde la teinte franche, le cœur monte d'un cran. Le halo est posé à l'image, ou par le moteur."""
    r = g.rasant().lisse(0.02, 0.60)
    return dict(couleur=tuple(x * 0.05 for x in couleur), rug=0.6, lueur=g.mel(coeur, couleur, r), force=(1.0 - r) * force * 0.95 + force * 0.85)


def uni(g, couleur=(0.5, 0.5, 0.5), rug=0.5, metal=0.0):
    return dict(couleur=couleur, rug=rug, metal=metal)
