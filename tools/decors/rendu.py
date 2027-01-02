# SPDX-License-Identifier: GPL-3.0-or-later
"""Rendus Cycles des décors avec leurs textures finales. Ce sont des images d'atelier, pas des captures du jeu."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from .formes import BORD, DEPOT, MATIERES, Maille
from .cuisson import luit
from .grain import TUILES
from .matieres import planches
from .usure import (BIAIS, BOIT, BOSSES, BOUT, BU, BUE, COUPE, CUVETTE, ECART, FILM, FLOU, GRAIN, GRAIN_SANS, GRAS, GRAS_GARDE, GRAS_TON, HALO, HUMIDE, MONTEE, MOUILLE, MOUSSU, NIVEAU, ONDES, PIED, PLEIN_JARDIN, POINTE, POLI,
                    RIVE, ROUILLE, ROUILLE_COUVRE, SEL, SEL_COUVRE, SEL_TON, TEMPS, VERT_C, VERT_S, classes, ecart_ondes, feu, noms_zones, zones)

MENTION = "rendu Blender, pas une capture du jeu"
GRAIN_CLAIR, GRAIN_RUG = 1.5, 0.8        # ce que le grain fin change au plus à la couleur (facteur) et à la rugosité
TRAVERSE = (1.45, 1.30, 0.80)            # la lumière qui sort d'une feuille, à côté de celle qu'elle renvoie
FIBRE = (12.0, 84.0)                     # cellules de bruit par tour de la planche de bois, le long du fil et en travers


def neuf():
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def _regle(n, **k):
    for a, b in k.items():
        setattr(n, a, b)
    return n


def _image(chemin, couleur):
    import bpy
    i = bpy.data.images.load(str(chemin), check_existing=True)
    i.colorspace_settings.name = "sRGB" if couleur else "Non-Color"
    i.alpha_mode = "CHANNEL_PACKED"
    return i


def materiau(nom, dossier, lueur=1.35, prefixe="T_Decor_", averse=0.0, trace=False, eau=None):
    """Le calcul que fera la matière maîtresse d'Unreal : trois textures partagées et les masques des sommets.

    Dans l'ordre : teinte de la pièce, patine, usure des arêtes, ombre des creux, terre au pied, mousse, eau. `trace` : la
    même planche en décalcomanie, avec une opacité progressive. `eau` : hauteur de la mer, ce qu'elle touche reste mouillé.
    """
    import bpy
    m = bpy.data.materials.new(f"M_Decor_{nom}" + ("_Trace" if trace else ""))
    m.use_nodes = True
    g = m.node_tree
    g.nodes.clear()
    N = lambda t, **k: _regle(g.nodes.new(t), **k)
    L = lambda a, b: g.links.new(a, b)
    def calc(op, a, b=None, c=None, borne=False):
        n = N("ShaderNodeMath", operation=op, use_clamp=borne)
        for i, x in enumerate((a, b, c)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                L(x, n.inputs[i])
        return n.outputs[0]
    def mele(f, a, b, mode="MIX"):
        n = N("ShaderNodeMix", data_type="RGBA", blend_type=mode)
        for i, x in ((0, f), (6, a), (7, b)):
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            elif isinstance(x, tuple):
                n.inputs[i].default_value = (*x, 1)
            else:
                L(x, n.inputs[i])
        return n.outputs[2]
    sortie, bsdf = N("ShaderNodeOutputMaterial"), N("ShaderNodeBsdfPrincipled")
    d = Path(dossier)
    bc, no, orm = (N("ShaderNodeTexImage", image=_image(d / f"{prefixe}{nom}_{k}.png", k == "Couleur")) for k in ("Couleur", "Normale", "ORM"))
    so, sn, sm = N("ShaderNodeSeparateColor"), N("ShaderNodeSeparateColor"), N("ShaderNodeSeparateColor")
    F = lambda n: N("ShaderNodeAttribute", attribute_name=n).outputs["Fac"]
    C = lambda n: N("ShaderNodeAttribute", attribute_name=n).outputs["Color"]
    # le grain fin : la même UV, répétée un nombre entier de fois sur la planche
    fins = [k for k, (p, _) in TUILES.items() if p == {"Jardin": "Terre"}.get(nom, nom) and (d / f"{prefixe}Grain_{k}.png").exists()] if not trace else []
    force_grain = pente_x = pente_y = grain_c = grain_r = None
    if fins:
        uv0 = N("ShaderNodeUVMap", uv_map="UV")
        tg = []
        for k in fins:
            ech = N("ShaderNodeVectorMath", operation="SCALE")
            L(uv0.outputs[0], ech.inputs[0]); ech.inputs["Scale"].default_value = round(planches()[nom].cote / TUILES[k][1])
            im, sp = N("ShaderNodeTexImage", image=_image(d / f"{prefixe}Grain_{k}.png", False)), N("ShaderNodeSeparateColor")
            L(ech.outputs[0], im.inputs[0]); L(im.outputs[0], sp.inputs[0])
            tg.append((*sp.outputs[:3], im.outputs[1]))
        pente_x, pente_y, grain_c, grain_r = (glisse(calc, F("tresse"), a, b) for a, b in zip(*tg)) if len(tg) == 2 else tg[0]
        force_grain = F("grain")
    att = N("ShaderNodeAttribute", attribute_name="masques")
    L(orm.outputs[0], so.inputs[0]); L(no.outputs[0], sn.inputs[0]); L(att.outputs[0], sm.inputs[0])
    ao, mousse, teinte = sm.outputs[0], sm.outputs[1], sm.outputs[2]
    co = N("ShaderNodeCombineColor")
    nx, ny = sn.outputs[0], sn.outputs[1]
    if fins:                                               # les deux pentes s'ajoutent, la planche garde la hauteur
        nx, ny = (calc("ADD", a, calc("MULTIPLY", calc("SUBTRACT", b, 0.5), force_grain)) for a, b in ((nx, pente_x), (ny, pente_y)))
    L(nx, co.inputs[0]); L(calc("SUBTRACT", 1.0, ny), co.inputs[1]); L(sn.outputs[2], co.inputs[2])
    nm = N("ShaderNodeNormalMap", uv_map="UV")
    L(co.outputs[0], nm.inputs["Color"])
    if not trace:
        poli = calc("MULTIPLY", F("depot"), -POLI[0], borne=True)
        relief = calc("MULTIPLY_ADD", poli, -POLI[1], 1.0)
        L(relief, nm.inputs["Strength"])
    # teinte de la pièce : clarté ±22 %, chaleur ±5 %
    val = calc("MULTIPLY_ADD", teinte, 0.44, 0.78)
    chaud = N("ShaderNodeCombineColor")
    L(calc("MULTIPLY", val, calc("MULTIPLY_ADD", teinte, -0.10, 1.05)), chaud.inputs[0]); L(val, chaud.inputs[1]); L(calc("MULTIPLY", val, calc("MULTIPLY_ADD", teinte, 0.10, 0.95)), chaud.inputs[2])
    c = mele(1.0, bc.outputs[0], chaud.outputs[0], "MULTIPLY")
    rug, met = so.outputs[1], so.outputs[2]
    if fins:
        c = mele(1.0, c, clarte(N, L, calc("MULTIPLY_ADD", calc("MULTIPLY", calc("SUBTRACT", grain_c, 0.5), force_grain), GRAIN_CLAIR, 1.0)), "MULTIPLY")
        rug = calc("MULTIPLY_ADD", calc("MULTIPLY", calc("SUBTRACT", grain_r, 0.5), force_grain), GRAIN_RUG, rug, borne=True)
    # trois bruits dans l'espace de l'objet : taches, plaques, grain
    co3 = N("ShaderNodeTexCoord")
    b0, b1, b2 = (N("ShaderNodeTexNoise") for _ in range(3))
    for b, s in ((b0, 3.0), (b1, 11.0), (b2, 90.0)):
        L(co3.outputs["Object"], b.inputs["Vector"]); b.inputs["Scale"].default_value = s; b.inputs["Detail"].default_value = 5.0
    e0, e1, e2 = (calc("DIVIDE", calc("SUBTRACT", b.outputs[0], 0.5), ECART) for b in (b0, b1, b2))
    somme = lambda *q: _somme(calc, q)
    def pas(x, a, b):                                      # montée douce de a à b
        t = calc("DIVIDE", calc("SUBTRACT", x, a), b - a, borne=True)
        return calc("MULTIPLY", calc("MULTIPLY", t, t), calc("MULTIPLY_ADD", t, -2.0, 3.0))
    if not trace:
        # patine : vert-de-gris, rouille, bois lavé ; elle part des creux et suit un bruit propre à l'objet
        tache = ((e0, 0.62), (e1, 0.40), (e2, 0.20))
        file = somme((e1, 0.30), (e2, 0.22))
        if nom == "Bois":                                  # le bois grise le long de ses fibres, pas par taches rondes
            uvb, etire, bf = N("ShaderNodeUVMap", uv_map="UV"), N("ShaderNodeVectorMath", operation="MULTIPLY"), N("ShaderNodeTexNoise")
            L(uvb.outputs[0], etire.inputs[0]); etire.inputs[1].default_value = (*FIBRE, 1.0)
            L(etire.outputs[0], bf.inputs["Vector"]); bf.inputs["Scale"].default_value = 1.0; bf.inputs["Detail"].default_value = 5.0
            brin = calc("DIVIDE", calc("SUBTRACT", bf.outputs[0], 0.5), ECART)
            file = glisse(calc, F("debout"), somme((brin, 0.48), (e1, 0.16)), file)
            fil = somme((brin, 0.66), (e0, 0.24), (e1, 0.12), (e2, 0.10))
            tache = ((glisse(calc, F("debout"), fil, somme(*tache)), 1.0),)                                        # le bout d'un tronc n'a pas de fil
        x = somme(*tache, (calc("SUBTRACT", 0.80, ao), 2.0), (calc("SUBTRACT", 1.0, so.outputs[0]), 1.4))
        x = calc("SUBTRACT", x, calc("MULTIPLY", calc("SUBTRACT", 0.5, F("patine")), 3.2))
        p = calc("MULTIPLY", pas(x, -0.30, 0.80), F("couvre"))
        lisere = calc("MULTIPLY", calc("MULTIPLY", p, calc("SUBTRACT", 1.0, p)), 1.4)
        ton = calc("ADD", calc("MULTIPLY_ADD", e2, 0.16, 0.40), calc("MULTIPLY", calc("SUBTRACT", so.outputs[0], 0.6), 0.5), borne=True)
        c = mele(lisere, c, (0.020, 0.014, 0.010))
        c = mele(p, c, mele(ton, C("patine_s"), C("patine_c")))
        rug, met = glisse(calc, p, rug, F("patine_mat")), calc("MULTIPLY", met, calc("SUBTRACT", 1.0, p))
        # usure : une bande irrégulière le long des arêtes vives, plus large sur les pièces claires
        lar = calc("MULTIPLY", F("largeur"), calc("MULTIPLY_ADD", teinte, 0.8, 0.6))
        u = somme((1.0, 1.10 - 0.95 * BOSSES[0]), (calc("DIVIDE", F("bord"), lar), -1.0), (e1, 0.42), (e2, 0.26), (e0, 0.22), (so.outputs[0], BOSSES[0]))
        if fins:
            u = calc("MULTIPLY_ADD", calc("MULTIPLY", calc("SUBTRACT", grain_c, 0.5), force_grain), BOSSES[1], u)
        w = calc("MULTIPLY", pas(u, *MONTEE), F("force"))
        w = calc("MULTIPLY", w, glisse(calc, F("usure_metal"), 1.0, pas(somme((e1, 1.0), (e2, 0.45)), *COUPE)))       # le fil brillant d'un métal s'interrompt
        nu = mele(1.0, C("usure"), clarte(N, L, calc("MULTIPLY_ADD", e2, 0.10, 1.0)), "MULTIPLY")
        nu = mele(F("garde"), nu, mele(1.0, c, (1.5, 1.5, 1.5), "MULTIPLY"))
        c = mele(w, c, nu)
        rug, met = glisse(calc, w, rug, F("usure_rug")), glisse(calc, w, met, F("usure_metal"))
        # ce que l'usage a laissé : gras des mains et graisse noire, ou sel dans les creux (`matiere.DEPOTS`)
        j = F("depot")
        gras = pas(calc("MULTIPLY", j, -1.0), *GRAS)
        creuse = calc("MULTIPLY", calc("SUBTRACT", 0.5, grain_c), 0.38) if fins else 0.0
        sel = calc("MULTIPLY", pas(calc("ADD", calc("MULTIPLY", j, calc("ADD", 1.0, file)), creuse), *SEL), calc("GREATER_THAN", j, 0.02))
        sale = mele(1.0, c, (GRAS_GARDE,) * 3, "MULTIPLY")
        c = mele(gras, c, mele(1.0, sale, GRAS_TON, "ADD"))
        roux = mele(1.0, ROUILLE, clarte(N, L, somme((1.0, 1.0), (e2, 0.30), (e1, 0.25))), "MULTIPLY")
        c = mele(calc("MULTIPLY", sel, glisse(calc, F("ferreux"), SEL_COUVRE, ROUILLE_COUVRE)), c, mele(F("ferreux"), SEL_TON, roux))
        rug = glisse(calc, calc("MULTIPLY", sel, 0.8), glisse(calc, calc("MULTIPLY", poli, POLI[3]), rug, POLI[2]), 0.93)
        met = calc("MULTIPLY", met, calc("MULTIPLY", calc("MULTIPLY_ADD", gras, -0.85, 1.0), calc("SUBTRACT", 1.0, sel)))
    ombre = calc("MULTIPLY_ADD", ao, 0.55, 0.45)
    c = mele(1.0, c, clarte(N, L, ombre), "MULTIPLY")
    if not trace:
        # terre et éclaboussures au pied de ce qui touche le sol
        z = N("ShaderNodeSeparateXYZ"); L(co3.outputs["Object"], z.inputs[0])
        t = calc("DIVIDE", calc("SUBTRACT", somme((1.0, 0.052), (e1, 0.022), (e2, 0.012)), z.outputs[2]), 0.055, borne=True)
        t = calc("MULTIPLY", t, calc("MULTIPLY", F("sol"), 0.66))
        c = mele(t, c, mele(calc("MULTIPLY_ADD", e2, 0.2, 0.5, borne=True), (0.026, 0.020, 0.014), (0.085, 0.070, 0.050)))
        rug, met = glisse(calc, t, rug, 0.95), calc("MULTIPLY", met, calc("SUBTRACT", 1.0, t))
    # mousse : elle prend d'abord dans les creux de la matière, puis gagne les reliefs
    h = calc("ADD", calc("MULTIPLY", mousse, 1.55), calc("MULTIPLY_ADD", b1.outputs[0], 1.9, -0.95))
    h = calc("ADD", h, calc("MULTIPLY", calc("SUBTRACT", 1.0, so.outputs[0]), 1.0))
    h = calc("MULTIPLY_ADD", e2, MOUSSU[0], h)
    pointe = calc("MULTIPLY_ADD", e2, 0.14, 0.42)
    if fins:
        grenu = calc("MULTIPLY", calc("SUBTRACT", grain_c, 0.5), force_grain)
        h, pointe = calc("MULTIPLY_ADD", grenu, MOUSSU[1], h), calc("MULTIPLY_ADD", grenu, 2.2, pointe)
    f = calc("MULTIPLY", calc("SUBTRACT", h, 0.62), 2.6, borne=True)
    f = calc("MULTIPLY", f, calc("GREATER_THAN", mousse, 0.02))
    vert = mele(calc("MULTIPLY", pointe, 1.0, borne=True), VERT_S, VERT_C)
    c = mele(f, c, mele(1.0, vert, clarte(N, L, ombre), "MULTIPLY"))
    rug, met = glisse(calc, f, rug, 0.95), calc("MULTIPLY", met, calc("SUBTRACT", 1.0, f))
    flaque = None
    if averse and not trace:                               # `matiere.EAU` : le bois boit et reste mat, l'eau remplit le creux d'une lame, à plat, et renvoie le ciel
        g4 = N("ShaderNodeNewGeometry"); nz = N("ShaderNodeSeparateXYZ"); L(g4.outputs["Normal"], nz.inputs[0])
        sol_ = N("ShaderNodeSeparateXYZ"); L(g4.outputs["Position"], sol_.inputs[0])
        q = calc("DIVIDE", calc("ROUND", calc("MULTIPLY", calc("MULTIPLY_ADD", teinte, 0.94, 0.03), 32.0)), 32.0)     # la pièce : chacune a gauchi à sa façon
        px, py = (calc("MULTIPLY_ADD", calc("FRACT", calc("MULTIPLY", q, k)), 20.0, sol_.outputs[i]) for i, k in ((0, 7.31), (1, 3.77)))
        ondes = somme(*((calc("SINE", calc("ADD", calc("MULTIPLY_ADD", px, a, calc("MULTIPLY", py, b)), ph)), w / ecart_ondes()) for a, b, ph, w in ONDES))
        creux = calc("SUBTRACT", 1.0, calc("DIVIDE", F("bord"), CUVETTE[2], borne=True))
        h = somme((ondes, 1.0), (calc("FRACT", calc("MULTIPLY_ADD", q, 5.13, 0.37)), CUVETTE[0]), (calc("MULTIPLY", creux, creux), -CUVETTE[1]), (so.outputs[0], -CUVETTE[3]))
        if fins:
            h = calc("MULTIPLY_ADD", calc("MULTIPLY", calc("SUBTRACT", grain_c, 0.5), force_grain), -CUVETTE[4], h)
        h = calc("ADD", h, CUVETTE[3] - 0.5 * CUVETTE[0] + NIVEAU[0] * math.sqrt(averse) - NIVEAU[1] - 4.0 * max(0.0, 1.0 - 20.0 * averse))
        flaque = calc("MULTIPLY", calc("MULTIPLY", pas(h, 0.0, RIVE), pas(nz.outputs[2], 0.90, 0.97)), calc("MULTIPLY", pas(F("bord"), 0.006, 0.011), calc("SUBTRACT", 1.0, so.outputs[2])))
        flaque = calc("MULTIPLY", calc("MULTIPLY", flaque, calc("MULTIPLY_ADD", f, -1.0, 1.0)), calc("MULTIPLY", calc("SUBTRACT", BOIT[0], so.outputs[1]), BOIT[1], borne=True))
        pluie = calc("MULTIPLY", calc("MULTIPLY_ADD", calc("MAXIMUM", nz.outputs[2], 0.0), 0.45 * averse, 0.55 * averse), somme((1.0, 1.0), (e0, 0.16), (e1, 0.08)))
        bu = calc("MULTIPLY", somme((pas(h, -BUE, -HALO), BU[0]), (pas(h, -HALO, 0.0), BU[1])), calc("MULTIPLY_ADD", nz.outputs[2], 4.0, -2.6, borne=True))
        k = min(1.0, max(0.0, (averse - FILM[0]) / (FILM[1] - FILM[0])))
        film = calc("MULTIPLY", calc("MAXIMUM", nz.outputs[2], 0.0), k * k * (3 - 2 * k))
        humide = glisse(calc, film, calc("MAXIMUM", pas(pluie, 0.03, 0.91), bu), 1.0 + FILM[2])
        humide = calc("MULTIPLY", glisse(calc, flaque, humide, 2.0), calc("MULTIPLY_ADD", f, -0.6, 1.0))
        trempe, flaque = calc("ADD", humide, 0.0, borne=True), calc("SUBTRACT", humide, 1.0, borne=True)               # au-delà de 1, l'eau couvre la matière
        c = mele(1.0, c, mele(calc("MULTIPLY", trempe, calc("SUBTRACT", 1.0, met)), (1.0, 1.0, 1.0), MOUILLE), "MULTIPLY")
        c = mele(1.0, c, clarte(N, L, calc("MULTIPLY_ADD", flaque, -0.25, 1.0)), "MULTIPLY")
        rug = glisse(calc, flaque, glisse(calc, trempe, rug, calc("MINIMUM", rug, calc("MULTIPLY_ADD", so.outputs[1], HUMIDE[1], HUMIDE[0]))), 0.03)
        L(calc("MULTIPLY", relief, calc("MULTIPLY_ADD", trempe, -0.15, 1.0)), nm.inputs["Strength"])
    if eau is not None and not trace:                      # la marée monte et descend : une bande sombre et brillante, au bord brisé
        g3 = N("ShaderNodeNewGeometry"); zm = N("ShaderNodeSeparateXYZ"); L(g3.outputs["Position"], zm.inputs[0])
        t = calc("DIVIDE", calc("SUBTRACT", somme((1.0, eau + 0.095), (e1, 0.020), (e0, 0.020)), zm.outputs[2]), 0.035, borne=True)
        c = mele(calc("MULTIPLY", t, 0.62), c, mele(1.0, c, (0.34, 0.34, 0.32), "MULTIPLY"))
        rug = glisse(calc, t, rug, 0.16)
    bo = N("ShaderNodeBump")
    bo.inputs["Distance"].default_value = 0.006
    L(b2.outputs[0], bo.inputs["Height"]); L(f, bo.inputs["Strength"]); L(nm.outputs[0], bo.inputs["Normal"])
    plan = bo.outputs[0]
    if flaque is not None:                                 # l'eau est à plat, quel que soit le bois dessous
        v = N("ShaderNodeMix", data_type="VECTOR")
        L(calc("MULTIPLY", flaque, 0.97), v.inputs[0]); L(plan, v.inputs[4]); v.inputs[5].default_value = (0.0, 0.0, 1.0)
        plan = v.outputs[1]
    L(plan, bsdf.inputs["Normal"])
    L(c, bsdf.inputs["Base Color"]); L(rug, bsdf.inputs["Roughness"]); L(met, bsdf.inputs["Metallic"])
    if trace:
        tr, me = N("ShaderNodeBsdfTransparent"), N("ShaderNodeMixShader")
        L(bc.outputs[1], me.inputs[0]); L(tr.outputs[0], me.inputs[1]); L(bsdf.outputs[0], me.inputs[2]); L(me.outputs[0], sortie.inputs[0])
    elif nom in ("Etoffe", "Vivant"):
        tr, tl, m1, m2 = N("ShaderNodeBsdfTransparent"), N("ShaderNodeBsdfTranslucent"), N("ShaderNodeMixShader"), N("ShaderNodeMixShader")
        L(c, tl.inputs[0]); L(bo.outputs[0], tl.inputs["Normal"])
        m1.inputs[0].default_value = 0.30
        L(bsdf.outputs[0], m1.inputs[1]); L(tl.outputs[0], m1.inputs[2])
        L(calc("GREATER_THAN", bc.outputs[1], 0.33), m2.inputs[0]); L(tr.outputs[0], m2.inputs[1]); L(m1.outputs[0], m2.inputs[2])
        L(m2.outputs[0], sortie.inputs[0])
    elif nom == "Jardin":                                  # une feuille à contre-jour s'allume : l'alpha dit ce qu'elle laisse passer
        tl, me = N("ShaderNodeBsdfTranslucent"), N("ShaderNodeMixShader")
        L(mele(1.0, c, TRAVERSE, "MULTIPLY"), tl.inputs[0]); L(bo.outputs[0], tl.inputs["Normal"])
        L(calc("MULTIPLY", bc.outputs[1], 0.62), me.inputs[0]); L(bsdf.outputs[0], me.inputs[1]); L(tl.outputs[0], me.inputs[2]); L(me.outputs[0], sortie.inputs[0])
    else:
        # ce qui luit ne reçoit presque plus la lumière des autres : sinon la flamme délave sa propre vitre
        braise = calc("MULTIPLY", bc.outputs[1], 40.0, borne=True)
        L(mele(braise, c, (0.0, 0.0, 0.0)), bsdf.inputs["Base Color"])
        L(calc("MULTIPLY", calc("SUBTRACT", 1.0, braise), 0.5), bsdf.inputs["Specular IOR Level"])
        # un regard qui passe de biais traverse plus de verre ou de feu : la couleur se multiplie par elle-même (loi de Beer-Lambert).
        # Le bord d'une flamme en devient roux et son cœur reste clair, sans rien dessiner.
        geo, face, gam = N("ShaderNodeNewGeometry"), N("ShaderNodeVectorMath", operation="DOT_PRODUCT"), N("ShaderNodeGamma")
        L(geo.outputs["Normal"], face.inputs[0]); L(geo.outputs["Incoming"], face.inputs[1])
        L(bc.outputs[0], gam.inputs[0]); L(calc("DIVIDE", 1.0, calc("MAXIMUM", calc("ABSOLUTE", face.outputs["Value"]), BIAIS)), gam.inputs[1])
        L(gam.outputs[0], bsdf.inputs["Emission Color"])
        vive = calc("MULTIPLY_ADD", calc("POWER", bc.outputs[1], 4.0), 1.6, 1.0)          # le cœur d'une flamme éblouit, une braise non
        L(calc("MULTIPLY", calc("MULTIPLY", calc("MULTIPLY", bc.outputs[1], vive), ao), lueur), bsdf.inputs["Emission Strength"])
        if nom == "Terre":
            # une vitre ne montre que sa face du dedans, comme dans le jeu, et ce qui luit n'arrête pas la lumière
            vu, passe = N("ShaderNodeNewGeometry").outputs["Backfacing"], N("ShaderNodeLightPath").outputs["Is Shadow Ray"]
            tr, me = N("ShaderNodeBsdfTransparent"), N("ShaderNodeMixShader")
            # le bord d'une flamme se fond dans l'air, son pied bleu se devine à peine
            from .matiere import etendue_flamme
            bas, haut = etendue_flamme()
            uvf = N("ShaderNodeSeparateXYZ"); L(N("ShaderNodeUVMap", uv_map="UV").outputs[0], uvf.inputs[0])
            monte = calc("DIVIDE", calc("SUBTRACT", uvf.outputs[1], 1.0 - bas), haut, borne=True)
            fondu = calc("MULTIPLY", pas(calc("ABSOLUTE", face.outputs["Value"]), *FLOU), calc("MULTIPLY_ADD", monte, PIED[1], PIED[0], borne=True))
            fondu = calc("MULTIPLY", fondu, calc("SUBTRACT", 1.0, calc("MULTIPLY", pas(monte, POINTE[0], POINTE[1]), POINTE[2])))
            creux = calc("MULTIPLY", F("flamme"), calc("SUBTRACT", 1.0, fondu))
            L(calc("MAXIMUM", calc("MULTIPLY", F("feu"), calc("MAXIMUM", vu, passe)), creux), me.inputs[0]); L(bsdf.outputs[0], me.inputs[1]); L(tr.outputs[0], me.inputs[2])
            L(me.outputs[0], sortie.inputs[0])
        else:
            L(bsdf.outputs[0], sortie.inputs[0])
    return m


def _somme(calc, termes):
    """Somme de termes (valeur, poids)."""
    r = None
    for x, p in termes:
        r = calc("MULTIPLY", x, p) if r is None else calc("MULTIPLY_ADD", x, p, r)
    return r


def glisse(calc, f, a, b):
    """De a vers b, selon f."""
    return calc("ADD", calc("MULTIPLY", a, calc("SUBTRACT", 1.0, f)), calc("MULTIPLY", b, f))


def clarte(N, L, x):
    """Un gris fait d'une valeur."""
    n = N("ShaderNodeCombineColor")
    for i in range(3):
        L(x, n.inputs[i])
    return n.outputs[0]


def materiaux(dossier, **k):
    import bpy
    return [bpy.data.materials.get(f"M_Decor_{n}") or materiau(n, dossier, **k) for n in MATIERES]


def _temps(me, m: Maille, pose):
    """Attributs de patine et d'usure : le jeu lit la même table dans sa matière, à partir de la classe du sommet."""
    k = np.full(len(m.v), -1)
    z = zones(m)
    k[m.t.ravel()] = np.repeat(classes(m, z), 3)
    noms = noms_zones()
    corde = np.array([p == "Etoffe" and n.startswith(("corde", "filin", "bout_corde", "filet")) for p, n in noms])
    plante = np.array([p == "Jardin" and not n.startswith(PLEIN_JARDIN) for p, n in noms])
    fort = np.array([GRAIN_SANS["Filet" if n == "filet1" else "Cordage" if c else "Feuillage" if f else p] for (p, n), c, f in zip(noms, corde, plante)])
    gr, tr = np.zeros(len(m.v), np.float32), np.zeros(len(m.v), np.float32)
    gr[m.t.ravel()], tr[m.t.ravel()] = np.repeat(fort[z], 3), np.repeat(corde[z], 3)
    gr = np.where(k >= 0, np.array(GRAIN, np.float32)[np.maximum(k, 0)], gr)
    for nom, q in (("grain", gr), ("tresse", tr)):
        me.attributes.new(nom, "FLOAT", "POINT").data.foreach_set("value", q.astype(np.float32))
    r = np.where(k >= 0, k, 0)
    def nombre(nom, f, nul=0.0):
        me.attributes.new(nom, "FLOAT", "POINT").data.foreach_set("value", np.where(k >= 0, np.array([f(t) for t in TEMPS])[r], nul).astype(np.float32))
    def teinte(nom, f):
        me.attributes.new(nom, "FLOAT_COLOR", "POINT").data.foreach_set("color", np.column_stack([np.array([f(t) for t in TEMPS])[r], np.ones(len(r))]).astype(np.float32).ravel())
    nombre("largeur", lambda t: t.largeur, 1.0); nombre("garde", lambda t: t.garde); nombre("force", lambda t: t.force)
    nombre("usure_rug", lambda t: t.rugosite); nombre("usure_metal", lambda t: t.metal); nombre("ferreux", lambda t: float(t.nom == "fer"))
    nombre("patine", lambda t: t.patine); nombre("couvre", lambda t: t.couvre if t.patine else 0.0); nombre("patine_mat", lambda t: t.mat)
    teinte("usure", lambda t: t.couleur); teinte("patine_s", lambda t: t.sombre); teinte("patine_c", lambda t: t.clair)
    me.attributes.new("bord", "FLOAT", "POINT").data.foreach_set("value", m.c[:, BORD].astype(np.float32))
    me.attributes.new("depot", "FLOAT", "POINT").data.foreach_set("value", m.c[:, DEPOT].astype(np.float32))
    me.attributes.new("debout", "FLOAT", "POINT").data.foreach_set("value", (k == BOUT).astype(np.float32))
    vif = np.zeros(len(m.v), np.float32)
    vif[m.t[luit(m)]] = 1.0
    me.attributes.new("feu", "FLOAT", "POINT").data.foreach_set("value", vif)
    vif = np.zeros(len(m.v), np.float32)
    vif[m.t[feu(m, z)]] = 1.0
    me.attributes.new("flamme", "FLOAT", "POINT").data.foreach_set("value", vif)
    me.attributes.new("sol", "FLOAT", "POINT").data.foreach_set("value", np.where((k >= 0) & pose, 1.0, 0.0).astype(np.float32))


def objet(nom, m: Maille, mats, lieu=(0, 0, 0), cap=0.0, echelle=1.0, pose=True):
    """Objet Blender avec les normales et les masques livrés. Le maillage est partagé entre les copies. `pose` : il touche le sol."""
    import bpy
    me = bpy.data.meshes.get(nom)
    if me is None:
        me = bpy.data.meshes.new(nom)
        n, t = len(m.v), len(m.t)
        me.vertices.add(n); me.vertices.foreach_set("co", m.v.astype(np.float32).ravel())
        me.loops.add(3 * t); me.loops.foreach_set("vertex_index", m.t.astype(np.int32).ravel())
        me.polygons.add(t); me.polygons.foreach_set("loop_start", np.arange(0, 3 * t, 3, dtype=np.int32))
        for x in mats:
            me.materials.append(x)
        me.polygons.foreach_set("material_index", m.m.astype(np.int32))
        me.uv_layers.new(name="UV").data.foreach_set("uv", m.uv[m.t].astype(np.float32).ravel())
        me.color_attributes.new("masques", "FLOAT_COLOR", "POINT").data.foreach_set("color", m.c[:, :4].astype(np.float32).ravel())
        _temps(me, m, pose)
        me.update(calc_edges=True)
        me.normals_split_custom_set_from_vertices(m.n.astype(float).tolist())
    o = bpy.data.objects.new(nom, me)
    o.location, o.rotation_euler, o.scale = lieu, (0, 0, math.radians(cap)), (echelle,) * 3
    bpy.context.scene.collection.objects.link(o)
    return o


def trace(zone, dossier, lieu, cap=0.0, echelle=1.0, normale=(0, 0, 1)):
    """Décalcomanie de la planche Vivant posée à deux millimètres de la surface. `cap` tourne autour de la normale."""
    from .formes import masques, unit
    from .matieres import planches
    import bpy
    z = planches()["Vivant"]
    c = z.zones[zone]
    n = unit(np.asarray(normale, float))
    h = np.array([0, 0, 1.0]) if abs(n[2]) < 0.9 else np.array([0, 1.0, 0])
    x = unit(np.cross(h, n))
    y = np.cross(n, x)
    a = math.radians(cap)
    x, y = math.cos(a) * x + math.sin(a) * y, -math.sin(a) * x + math.cos(a) * y
    l, k = c.l * echelle / 2, c.h * echelle / 2
    v = np.array([np.asarray(lieu, float) + n * 0.002 + i * l * x + j * k * y for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    m = Maille(v, np.tile(n, (4, 1)), z.uv(zone, [0, c.l, c.l, 0], [c.h, c.h, 0, 0]), masques(4), np.array([[0, 1, 2], [0, 2, 3]]), np.zeros(2, int), np.zeros(2, int))
    mat = bpy.data.materials.get("M_Decor_Vivant_Trace") or materiau("Vivant", dossier, trace=True)
    return objet(f"trace_{zone}_{len(bpy.data.meshes)}", m, [mat])


def lampe(position, vers, taille, puissance, couleur=(1, 1, 1)):
    import bpy
    from mathutils import Vector
    l = bpy.data.lights.new("lampe", "AREA")
    l.size, l.energy, l.color = taille, puissance, couleur
    o = bpy.data.objects.new("lampe", l)
    o.location = position
    o.rotation_euler = (Vector(vers) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    return o


def point(position, puissance, couleur=(1.0, 0.52, 0.18), rayon=0.05):
    import bpy
    l = bpy.data.lights.new("point", "POINT")
    l.energy, l.color, l.shadow_soft_size = puissance, couleur, rayon
    o = bpy.data.objects.new("point", l)
    o.location = position
    bpy.context.scene.collection.objects.link(o)
    return o


def soleil(hauteur, cap, force=4.0, couleur=(1.0, 0.86, 0.68), angle=0.8):
    import bpy
    l = bpy.data.lights.new("soleil", "SUN")
    l.energy, l.angle, l.color = force, math.radians(angle), couleur
    o = bpy.data.objects.new("soleil", l)
    o.rotation_euler = (math.radians(90 - hauteur), 0, math.radians(cap))
    bpy.context.scene.collection.objects.link(o)
    return o


def camera(position, vers, focale=70, ouverture=None, nette=None):
    import bpy
    from mathutils import Vector
    c = bpy.data.cameras.new("cam")
    c.lens, c.sensor_width, c.clip_end = focale, 36, 5000
    if ouverture:
        c.dof.use_dof, c.dof.aperture_fstop = True, ouverture
        c.dof.focus_distance = (Vector(nette or vers) - Vector(position)).length
    o = bpy.data.objects.new("cam", c)
    o.location = position
    o.rotation_euler = (Vector(vers) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    bpy.context.scene.camera = o
    return o


def ciel(bas=(0.95, 0.60, 0.36), milieu=(0.42, 0.52, 0.66), haut=(0.12, 0.22, 0.42), force=0.8):
    """Dégradé simple de l'horizon au zénith."""
    import bpy
    w = bpy.data.worlds.new("ciel")
    bpy.context.scene.world = w
    w.use_nodes = True
    g = w.node_tree
    f = g.nodes["Background"]
    t, s, r = g.nodes.new("ShaderNodeTexCoord"), g.nodes.new("ShaderNodeSeparateXYZ"), g.nodes.new("ShaderNodeValToRGB")
    g.links.new(t.outputs["Generated"], s.inputs[0]); g.links.new(s.outputs[2], r.inputs[0]); g.links.new(r.outputs[0], f.inputs[0])
    e = r.color_ramp.elements
    e[0].position, e[0].color = 0.0, (*bas, 1)
    e[1].position, e[1].color = 1.0, (*haut, 1)
    k = e.new(0.28); k.color = (*milieu, 1)
    f.inputs[1].default_value = force


def fond(couleur=(0.16, 0.165, 0.175), rug=0.8):
    import bpy
    me = bpy.data.meshes.new("sol")
    n, R = 24, 3.0           # sol et mur d'un seul tenant, sans ligne d'horizon
    p = [(-40, -40, 0), (40, -40, 0)] + [q for k in range(n + 1) for q in ((-40, 6 + R * math.sin(k / n * math.pi / 2), R * (1 - math.cos(k / n * math.pi / 2))), (40, 6 + R * math.sin(k / n * math.pi / 2), R * (1 - math.cos(k / n * math.pi / 2))))] + [(-40, 6 + R, 40), (40, 6 + R, 40)]
    me.from_pydata(p, [], [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(len(p) // 2 - 1)])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = bpy.data.objects.new("sol", me)
    bpy.context.scene.collection.objects.link(o)
    m = bpy.data.materials.new("sol")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (*couleur, 1), rug
    me.materials.append(m)
    return o


def studio(e=1.0):
    """Table d'examen : lumière chaude de côté, ciel froid, deux contre-jours. `e` : taille de l'objet en mètres."""
    ciel((0.40, 0.43, 0.48), (0.36, 0.40, 0.47), (0.30, 0.35, 0.44), 0.55)
    fond()
    k = e * e
    lampe((-2.2 * e, -2.6 * e, 2.8 * e), (0, 0, 0.45 * e), 1.1 * e, 210 * k, (1.0, 0.92, 0.80))
    lampe((2.6 * e, -2.0 * e, 1.5 * e), (0, 0, 0.45 * e), 1.8 * e, 55 * k, (0.78, 0.88, 1.0))
    lampe((1.4 * e, 2.6 * e, 2.4 * e), (0, 0, 0.6 * e), 0.9 * e, 190 * k, (1.0, 0.84, 0.62))
    lampe((-2.4 * e, 2.0 * e, 1.8 * e), (0, 0, 0.5 * e), 0.9 * e, 90 * k, (0.70, 0.84, 1.0))


def tire(chemin, taille=(900, 900), echantillons=48, exposition=0.0, look="AgX - Medium High Contrast", rebonds=5, net=False):
    """`net` : sans débruiteur, qui efface les fibres et le grain (contraste au pixel divisé par deux) ; compter 64 échantillons au moins."""
    import bpy
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device, c.samples, c.use_denoising, c.use_adaptive_sampling, c.adaptive_threshold = "CPU", echantillons, not net, True, 0.012 if net else 0.03
    c.filter_width = 1.0 if net else 1.5
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces = rebonds, 2, 3, 16
    c.sample_clamp_indirect = 4.0
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = taille[0], taille[1], 100
    sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure = "AgX", look, exposition
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = str(chemin)
    bpy.ops.render.render(write_still=True)


def halo(chemin, force=0.5):
    """Halo doux autour des lumières chaudes, comme l'œil ébloui le voit."""
    import cv2
    im = cv2.imread(str(chemin)).astype(np.float32) / 255
    vif = np.clip(im.max(-1) - 0.80, 0, 1)[..., None] * 3.0 * im
    f = sum(cv2.GaussianBlur(vif, (0, 0), s * im.shape[0] / 1200) * p for s, p in ((5, 0.5), (18, 0.45), (60, 0.35)))
    cv2.imwrite(str(chemin), (np.clip(1 - (1 - im) * (1 - np.clip(force * f, 0, 1)), 0, 1) * 255 + 0.5).astype(np.uint8))


def legende(source, sortie, texte=MENTION, qualite=92):
    """Écrit la mention dans l'image : elle reste lisible même quand l'image circule seule."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(source).convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    f = ImageFont.load_default(max(15, im.width // 90))
    x0, y0, x1, y1 = d.textbbox((0, 0), texte, font=f)
    l, h = x1 - x0, y1 - y0
    x, y = im.width - l - 24, im.height - h - 22
    d.rounded_rectangle((x - 11, y - 8, x + l + 11, y + h + 8), 7, fill=(0, 0, 0, 120))
    d.text((x - x0, y - y0), texte, font=f, fill=(235, 238, 242, 255))
    im.save(sortie, quality=qualite)
