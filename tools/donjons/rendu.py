# SPDX-License-Identifier: GPL-3.0-or-later
"""Rendus Cycles des mêmes maillages et des mêmes textures que ceux livrés à Unreal.

Ces images montrent les fichiers du donjon. Ce ne sont pas des captures du jeu.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from .matiere_maitresse import BRAISE, CASCADE, CRUE, EAU, JOUR, LAMPE, MICRO, MICRO_LOIN, NU, PATINES, SEVE, SUIE, VELOURS, VIEILLIR as K
from .matieres import ETOFFES, TUILE_M

LIGNE_EAU = None                            # hauteur de la crue dans le monde, en mètres ; à régler avant de créer les matières


def neuf():
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


class Noeuds:
    """Écriture courte d'une matière : chaque méthode crée un noeud et rend sa sortie."""

    def __init__(self, nom):
        import bpy
        self.m = bpy.data.materials.new(nom)
        self.m.use_nodes = True
        self.g = self.m.node_tree
        self.g.nodes.clear()

    def n(self, genre, *entrees, sortie=0, **props):
        x = self.g.nodes.new("ShaderNode" + genre)
        for k, v in props.items():
            setattr(x, k, v)
        for i, e in enumerate(entrees):
            if e is None:
                continue
            self.met(x.inputs[i], e)
        return x.outputs[sortie]

    def met(self, prise, e):
        import bpy
        if isinstance(e, bpy.types.NodeSocket):
            self.g.links.new(e, prise)
        else:
            prise.default_value = (*e, 1.0) if isinstance(e, (tuple, list)) and len(e) == 3 and prise.type == "RGBA" else e

    def calc(self, op, a, b=0.0, c=0.0):
        return self.n("Math", a, b, c, operation=op)

    def plus(self, a, b): return self.calc("ADD", a, b)
    def fois(self, a, b): return self.calc("MULTIPLY", a, b)
    def moins(self, a, b): return self.calc("SUBTRACT", a, b)
    def maxi(self, a, b): return self.calc("MAXIMUM", a, b)

    def lisse(self, x, a, b):
        return self.n("MapRange", x, a, b, 0.0, 1.0, interpolation_type="SMOOTHSTEP", clamp=True) if not isinstance(a, (int, float)) or a < b else self.moins(1.0, self.lisse(x, b, a))

    def mix(self, t, a, b, mode="MIX"):
        x = self.g.nodes.new("ShaderNodeMix")
        x.data_type, x.blend_type, x.clamp_factor = "RGBA", mode, True
        self.met(x.inputs["Factor"], t); self.met(x.inputs[6], a); self.met(x.inputs[7], b)
        return x.outputs[2]

    def mixf(self, t, a, b):
        x = self.g.nodes.new("ShaderNodeMix")
        x.data_type, x.clamp_factor = "FLOAT", True
        self.met(x.inputs[0], t); self.met(x.inputs[2], a); self.met(x.inputs[3], b)
        return x.outputs[0]

    def separe(self, c):
        x = self.g.nodes.new("ShaderNodeSeparateColor")
        self.met(x.inputs[0], c)
        return x.outputs

    def objet(self, nom):
        return self.n("Attribute", attribute_type="OBJECT", attribute_name=nom, sortie=2)

    def fin(self, bsdf, volume=None):
        s = self.g.nodes.new("ShaderNodeOutputMaterial")
        self.g.links.new(bsdf, s.inputs[0])
        if volume is not None:
            self.g.links.new(volume, s.inputs[1])
        return self.m


def image(chemin, couleur=False):
    import bpy
    i = bpy.data.images.load(str(chemin), check_existing=True)
    i.colorspace_settings.name = "sRGB" if couleur else "Non-Color"
    i.alpha_mode = "CHANNEL_PACKED"
    return i


def pierre(nom, dossier):
    """La matière maîtresse, noeud pour noeud comme dans Unreal."""
    d = Path(dossier)
    N = Noeuds("M_Donjon_" + nom)
    uv = N.n("UVMap", uv_map="UV")
    tex = lambda k, c=False, s=0: N.n("TexImage", uv, image=image(d / f"T_Donjon_{nom}_{k}.png", c), sortie=s)
    bc_n = N.g.nodes.new("ShaderNodeTexImage"); bc_n.image = image(d / f"T_Donjon_{nom}_BC.png", True); N.met(bc_n.inputs[0], uv)
    bc, h = bc_n.outputs[0], bc_n.outputs[1]
    orm = N.separe(tex("ORM"))
    ao, rug, met = orm[0], orm[1], orm[2]
    va = N.g.nodes.new("ShaderNodeAttribute"); va.attribute_name = "Usure"
    vc = N.separe(va.outputs[0])
    ton, creux, arete = vc[0], vc[1], vc[2]
    geo = N.g.nodes.new("ShaderNodeNewGeometry")
    ma_n = N.g.nodes.new("ShaderNodeTexImage")
    ma_n.image, ma_n.projection, ma_n.projection_blend = image(d / "T_Donjon_Masques.png"), "BOX", 0.35
    N.met(ma_n.inputs[0], N.n("VectorMath", geo.outputs["Position"], (1 / K["echelle_masques_m"],) * 3, operation="MULTIPLY"))
    ma = N.separe(ma_n.outputs[0])
    grand, grain = ma[0], ma_n.outputs[1]
    patine, humide, cendre = N.objet("patine"), N.objet("humide"), N.objet("cendre")
    haut = N.g.nodes.new("ShaderNodeSeparateXYZ"); N.met(haut.inputs[0], geo.outputs["Normal"])
    nz = haut.outputs[2]
    coule = N.mixf(N.lisse(N.calc("ABSOLUTE", nz), 0.35, 0.75), ma[2], grand)      # les coulures ne marquent que ce qui est debout
    # 1. ton du bloc, crasse des creux, arêtes usées
    f = N.plus(1.0, N.fois(N.fois(arete, N.lisse(h, 0.35, 0.75)), K["arete"]))
    c = N.mix(1.0, N.mix(ton, *K["ton"]), N.mix(creux, (1.0,) * 3, tuple(1 - x for x in K["crasse"])), "MULTIPLY")
    c = N.n("VectorMath", N.mix(1.0, bc, c, "MULTIPLY"), None, operation="SCALE")
    c.node.inputs["Scale"].default_value = 1.0
    N.met(c.node.inputs["Scale"], f)
    # 1 bis. l'usure : la matière du dessous, là où l'on frotte
    if nom in NU:
        u = NU[nom]
        val = N.plus(arete, N.plus(N.fois(N.moins(grain, 0.5), 0.55), N.fois(N.moins(h, 0.5), 0.35)))
        if "appret" in u:
            q = u["appret"]
            ap = N.lisse(val, u["seuil"] - q["avance"], u["seuil"] - q["avance"] + 0.03)
            c, rug = N.mix(ap, c, q["couleur"]), N.mixf(ap, rug, q["rugosite"])
        nu = N.lisse(val, u["seuil"], u["seuil"] + u["large"])
        c = N.mix(N.fois(nu, 0.90), c, N.mix(1.0, u["couleur"], N.n("CombineColor", *(N.plus(0.72, N.fois(h, 0.40)),) * 3), "MULTIPLY"))
        rug, met = N.mixf(nu, rug, u["rugosite"]), N.mixf(nu, met, u["metal"])
    if nom in ETOFFES:                                       # le duvet : les mêmes calculs que dans Unreal, sans modèle d'éclairage à part
        lw = N.g.nodes.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = 0.5
        f = N.plus(1.0, N.fois(N.calc("POWER", lw.outputs[1], 3.0), VELOURS))
        c = N.n("VectorMath", c, None, operation="SCALE")
        N.met(c.node.inputs["Scale"], f)
    # 1 ter. le grain de très près : une lecture de plus, qui s'efface avec la distance
    micro = None
    if nom in MICRO:
        u = MICRO[nom]
        mi_n = N.g.nodes.new("ShaderNodeTexImage"); mi_n.image = image(d / f"T_Donjon_Micro_{u['famille']}.png")
        N.met(mi_n.inputs[0], N.n("VectorMath", uv, (TUILE_M[nom] / u["metres"],) * 3, operation="MULTIPLY"))
        micro = N.separe(mi_n.outputs[0])
        pres = N.lisse(N.g.nodes.new("ShaderNodeCameraData").outputs["View Distance"], MICRO_LOIN[1], MICRO_LOIN[0])
        f = N.plus(1.0, N.fois(N.fois(N.moins(micro[2], 0.5), u["ton"]), pres))
        c = N.n("VectorMath", c, None, operation="SCALE")
        N.met(c.node.inputs["Scale"], f)
        rug = N.calc("MINIMUM", N.maxi(N.plus(rug, N.fois(N.fois(N.moins(mi_n.outputs[1], 0.5), u["rugosite"]), pres)), 0.06), 1.0)
    # 2. patine : elle part des creux et des coulures, et gagne avec la valeur de l'instance
    s = N.plus(N.plus(N.fois(grand, 0.46), N.fois(coule, 0.26)), N.plus(N.fois(creux, PATINES.get(nom, {}).get("creux", 0.30)), N.fois(N.moins(1.0, h), 0.22)))
    seuil = N.moins(1.05 - PATINES.get(nom, {}).get("avance", 0.0), N.fois(patine, 0.92))
    mp = N.fois(N.lisse(s, N.moins(seuil, 0.10), N.plus(seuil, 0.12)), 0.88)
    mo = N.lisse(N.plus(nz, N.fois(N.moins(grain, 0.5), 0.7)), 0.30, 0.80)            # debout : turquoise ; couché : mousse
    mp = N.fois(mp, N.mixf(mo, 1.0, K["mousse_part"].get(nom, 1.0)))
    pa = PATINES.get(nom) or dict(sombre=K["patine_sombre"], claire=K["patine_claire"], rugosite=K["patine_rugosite"])
    debout = N.mix(grain, pa["sombre"], pa["claire"])
    c = N.mix(mp, c, N.mix(mo, debout, N.mix(grain, K["mousse_sombre"], K["mousse_claire"])) if nom not in PATINES else debout)
    rug, met = N.mixf(mp, rug, pa["rugosite"]), N.mixf(mp, met, 0.0)
    # 3. cendre : elle tombe sur ce qui regarde le ciel
    mc = N.fois(N.lisse(N.plus(nz, N.fois(N.moins(grain, 0.5), 0.5)), 0.45, 0.95), N.lisse(N.plus(N.fois(cendre, 1.3), N.fois(N.moins(grand, 0.5), 0.8)), 0.25, 0.85))
    c = N.mix(mc, c, K["cendre"])
    rug, met = N.mixf(mc, rug, K["cendre_rugosite"]), N.mixf(mc, met, 0.0)
    # 3 bis. le dépôt des sommets : poussière sur ce qui regarde le ciel, suie sur le reste
    dep = va.outputs[3]
    dessus = N.lisse(nz, 0.25, 0.70)
    md = N.fois(N.fois(dep, dessus), N.plus(0.55, N.fois(grain, 0.60)))
    c, rug, met = N.mix(md, c, K["cendre"]), N.mixf(md, rug, K["cendre_rugosite"]), N.mixf(md, met, 0.0)
    ms = N.fois(N.fois(dep, N.moins(1.0, dessus)), N.plus(0.66, N.fois(grain, 0.50)))
    c, rug, met = N.mix(ms, c, SUIE["couleur"]), N.mixf(ms, rug, SUIE["rugosite"]), N.mixf(ms, met, 0.0)
    # 3 ter. la crue : sous la ligne l'algue, sur la ligne le sel
    if LIGNE_EAU is not None and nom in CRUE["matieres"]:
        pz = N.g.nodes.new("ShaderNodeSeparateXYZ"); N.met(pz.inputs[0], geo.outputs["Position"])
        y = N.plus(N.moins(pz.outputs[2], LIGNE_EAU), N.plus(N.fois(N.moins(grand, 0.5), 0.060), N.fois(N.moins(grain, 0.5), 0.022)))
        sous = N.lisse(y, 0.012, -0.018)                     # un bord net : l'eau est restée là des semaines
        part = N.mixf(N.lisse(y, -CRUE["sur"][0], -CRUE["sur"][1]), *CRUE["part"])
        c = N.mix(N.fois(N.fois(sous, part), N.plus(0.62, N.fois(grain, 0.60))), c, N.mix(1.0, c, CRUE["vase"], "MULTIPLY"))
        alg = N.fois(N.fois(sous, N.lisse(N.plus(N.fois(coule, 0.62), N.plus(N.fois(grand, 0.30), N.fois(creux, 0.34))), 0.46, 0.78)), CRUE["part_algue"])
        c, rug = N.mix(alg, c, CRUE["algue"]), N.mixf(alg, rug, 0.90)
        for bas, large, force in CRUE["lignes"]:
            x = N.calc("DIVIDE", N.plus(y, bas), large)
            ms = N.fois(N.fois(N.calc("EXPONENT", N.fois(N.fois(x, x), -1.0)), force), N.fois(N.plus(0.25, N.fois(grain, 0.95)), N.lisse(N.calc("ABSOLUTE", nz), 0.80, 0.55)))
            c, rug = N.mix(ms, c, CRUE["sel"]), N.mixf(ms, rug, 0.92)
    # 4. eau : la pierre fonce, puis les creux du sol se remplissent
    mh = N.fois(N.lisse(N.plus(humide, N.fois(N.moins(coule, 0.5), 0.9)), 0.30, 0.85), N.moins(1.0, N.fois(mc, 0.7)))
    niveau = N.plus(N.fois(h, 0.45), N.fois(grand, 0.75))
    fl = N.fois(N.fois(N.lisse(nz, 0.86, 0.97), N.lisse(niveau, N.fois(humide, 0.72), N.moins(N.fois(humide, 0.72), 0.09))), N.lisse(humide, 0.25, 0.45))
    c = N.mix(N.maxi(mh, fl), c, N.mix(1.0, c, (K["eau_assombrit"],) * 3, "MULTIPLY"))
    rug = N.mixf(fl, N.mixf(mh, rug, N.plus(N.fois(rug, 0.30), K["eau_rugosite"])), K["flaque_rugosite"])
    met = N.mixf(fl, met, 0.0)
    # normale DirectX : le vert est retourné pour Blender ; une flaque est plate
    no = N.separe(tex("N"))
    cc = N.g.nodes.new("ShaderNodeCombineColor")
    nx, ny = no[0], no[1]
    if micro is not None:
        k = N.fois(pres, MICRO[nom]["relief"])
        nx, ny = N.plus(nx, N.fois(N.moins(micro[0], 0.5), k)), N.plus(ny, N.fois(N.moins(micro[1], 0.5), k))
    N.met(cc.inputs[0], nx); N.met(cc.inputs[1], N.moins(1.0, ny)); N.met(cc.inputs[2], no[2])
    nm = N.g.nodes.new("ShaderNodeNormalMap"); nm.uv_map = "UV"
    N.met(nm.inputs["Color"], cc.outputs[0]); N.met(nm.inputs["Strength"], N.moins(1.0, N.fois(fl, 0.97)))
    b = N.g.nodes.new("ShaderNodeBsdfPrincipled")
    N.met(b.inputs["Base Color"], N.mix(0.55, c, N.mix(1.0, c, N.n("CombineColor", ao, ao, ao), "MULTIPLY")))
    N.met(b.inputs["Roughness"], rug); N.met(b.inputs["Metallic"], met); N.met(b.inputs["Normal"], nm.outputs[0])
    return N.fin(b.outputs[0])


def seve(dossier):
    """Résine entre les écailles : sombre, éclairée par endroits (couleur de sommet A)."""
    N = Noeuds("M_Donjon_Seve")
    va = N.g.nodes.new("ShaderNodeAttribute"); va.attribute_name = "Usure"
    geo = N.g.nodes.new("ShaderNodeNewGeometry")
    ma = N.g.nodes.new("ShaderNodeTexImage")
    ma.image, ma.projection, ma.projection_blend = image(Path(dossier) / "T_Donjon_Masques.png"), "BOX", 0.35
    N.met(ma.inputs[0], N.n("VectorMath", geo.outputs["Position"], (1 / 3.0,) * 3, operation="MULTIPLY"))
    s = N.separe(ma.outputs[0])
    lueur = N.fois(va.outputs[3], N.plus(0.25, N.fois(N.lisse(s[0], 0.45, 0.85), 1.6)))
    b = N.g.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (*SEVE["sombre"], 1)
    b.inputs["Roughness"].default_value = 0.22
    N.met(b.inputs["Emission Color"], N.mix(lueur, (0.9, 0.22, 0.02), SEVE["couleur"]))
    N.met(b.inputs["Emission Strength"], N.fois(N.fois(lueur, N.objet("seve")), SEVE["force"]))
    return N.fin(b.outputs[0])


def braise(dossier):
    """Une braise sous sa croûte. A dit la chaleur ; les cellules de l'image de masques dessinent les fentes par où elle sort."""
    K_ = BRAISE
    N = Noeuds("M_Donjon_Braise")
    va = N.g.nodes.new("ShaderNodeAttribute"); va.attribute_name = "Usure"
    uv = N.n("UVMap", uv_map="UV")
    t = N.g.nodes.new("ShaderNodeTexImage"); t.image = image(Path(dossier) / "T_Donjon_Masques.png")
    N.met(t.inputs[0], N.n("VectorMath", uv, (1 / K_["fentes_m"],) * 3, operation="MULTIPLY"))
    ma, grain = N.separe(t.outputs[0]), t.outputs[1]
    fente = N.lisse(ma[1], 0.34, 0.03)
    chaleur = N.fois(N.fois(va.outputs[3], N.objet("seve")), N.plus(N.fois(N.lisse(grain, 0.35, 0.85), 0.42), N.plus(0.10, N.fois(fente, 0.95))))
    c = N.mix(N.lisse(chaleur, 0.62, 1.35), N.mix(N.lisse(chaleur, 0.04, 0.50), K_["froid"], K_["couleur"]), K_["chaud"])
    b = N.g.nodes.new("ShaderNodeBsdfPrincipled")
    N.met(b.inputs["Base Color"], N.mix(N.fois(N.lisse(grain, 0.50, 0.85), N.moins(1.0, N.lisse(chaleur, 0.05, 0.4))), K_["croute"], K_["cendre"]))
    b.inputs["Roughness"].default_value = 0.88
    N.met(b.inputs["Emission Color"], c)
    N.met(b.inputs["Emission Strength"], N.fois(N.calc("POWER", chaleur, 1.35), K_["force"]))
    return N.fin(b.outputs[0])


def lampe_de_seve(dossier):
    """La goutte de sève. Couleur de sommet : R hauteur dans la goutte, V au-dessus du niveau, B col du verre, A force."""
    K_ = LAMPE
    N = Noeuds("M_Donjon_Lampe")
    va = N.g.nodes.new("ShaderNodeAttribute"); va.attribute_name = "Usure"
    vc = N.separe(va.outputs[0])
    geo = N.g.nodes.new("ShaderNodeNewGeometry")
    def lit(m):
        t = N.g.nodes.new("ShaderNodeTexImage")
        t.image, t.projection, t.projection_blend = image(Path(dossier) / "T_Donjon_Masques.png"), "BOX", 0.35
        N.met(t.inputs[0], N.n("VectorMath", geo.outputs["Position"], (1 / m,) * 3, operation="MULTIPLY"))
        return N.separe(t.outputs[0])
    veines, bulles = lit(K_["veines_m"]), lit(K_["bulles_m"] * 8)
    lw = N.g.nodes.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = 0.42
    face = N.moins(1.0, lw.outputs[1])
    fil = N.lisse(N.calc("ABSOLUTE", N.moins(veines[0], 0.5)), 0.075, 0.0)                       # des veines fines, plus claires, là où la résine a coulé en deux fois
    vif = N.fois(N.fois(face, N.plus(0.74, N.fois(fil, 0.42))), N.plus(0.55, N.fois(vc[0], 0.75)))      # la lie, au fond, retient la lumière
    vif = N.plus(vif, N.fois(N.fois(N.lisse(bulles[1], 0.72, 0.90), face), 0.34))                                        # des bulles prises dans la résine
    c = N.mix(N.lisse(vif, 0.10, 0.45), K_["fond"], N.mix(N.lisse(vif, 0.40, 1.0), K_["bord"], K_["coeur"]))
    force = N.mixf(vc[1], N.plus(0.20, vif), N.fois(lw.outputs[1], K_["vide_lueur"] * 3))
    b = N.g.nodes.new("ShaderNodeBsdfPrincipled")
    N.met(b.inputs["Base Color"], N.mix(vc[1], K_["corps"], K_["vide"]))
    b.inputs["Roughness"].default_value = K_["rugosite"]
    N.met(b.inputs["Emission Color"], c)
    N.met(b.inputs["Emission Strength"], N.fois(N.fois(N.fois(force, va.outputs[3]), N.objet("seve")), K_["force"]))
    # la source est dans le verre : il ne doit pas l'enfermer. Seule la cage de cuivre porte ombre (dans Unreal, le verre est une pièce à part, sans ombre portée)
    passe, clair, choix = N.g.nodes.new("ShaderNodeLightPath"), N.g.nodes.new("ShaderNodeBsdfTransparent"), N.g.nodes.new("ShaderNodeMixShader")
    for i, x in enumerate((passe.outputs["Is Shadow Ray"], b.outputs[0], clair.outputs[0])):
        N.g.links.new(x, choix.inputs[i])
    return N.fin(choix.outputs[0])


def cascade(dossier):
    """L'eau qui tombe : deux lectures étirées de l'image de masques ; dans Unreal elles défilent vers le bas."""
    import bpy
    N = Noeuds("M_Donjon_Cascade")
    uv = N.n("UVMap", uv_map="UV")
    va = N.g.nodes.new("ShaderNodeAttribute"); va.attribute_name = "Usure"
    vc = N.separe(va.outputs[0])
    def lit(ex, ey):
        t = N.g.nodes.new("ShaderNodeTexImage"); t.image = image(Path(dossier) / "T_Donjon_Masques.png")
        N.met(t.inputs[0], N.n("VectorMath", uv, (ex, ey, 1.0), operation="MULTIPLY"))
        return t.outputs[1], N.separe(t.outputs[0])[0]
    (g1, l1), (g2, l2), (g3, l3) = lit(0.42, 0.030), lit(0.95, 0.075), lit(0.13, 0.052)
    paquet = N.fois(N.lisse(g3, 0.40, 0.66), N.lisse(va.outputs[3], 0.25, 0.9))                       # l'eau ne tombe pas d'un trait : elle arrive par paquets, surtout dans la lame la plus vive
    fil = N.lisse(N.plus(N.plus(N.plus(N.fois(g1, 0.50), N.fois(g2, 0.34)), N.fois(vc[0], 0.34)), N.fois(paquet, 0.20)), *CASCADE["fil"])
    ec = N.mix(fil, CASCADE["profond"], CASCADE["ecume"])
    b = N.g.nodes.new("ShaderNodeBsdfPrincipled")
    N.met(b.inputs["Base Color"], ec)
    b.inputs["Roughness"].default_value = CASCADE["rugosite"]
    N.met(b.inputs["Emission Color"], ec)
    N.met(b.inputs["Emission Strength"], N.fois(N.objet("seve"), CASCADE["lueur"]))
    dechire = N.lisse(N.plus(N.moins(1.0, vc[1]), N.fois(N.moins(g2, 0.5), 0.9)), 0.12, 0.62)       # le bord s'effiloche
    op = N.fois(N.fois(N.mixf(fil, *CASCADE["opacite"]), dechire), N.plus(0.55, N.fois(va.outputs[3], 0.45)))
    lw = N.g.nodes.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = 0.5
    flou = N.fois(N.fois(N.lisse(N.moins(1.0, lw.outputs[1]), 0.15, 1.0), 0.17), va.outputs[3])       # une bouffée d'embruns : pleine au milieu, rien au bord
    op = N.mixf(vc[2], op, flou)
    x = N.g.nodes.new("ShaderNodeMixShader")
    N.met(x.inputs[0], op)
    N.g.links.new(N.g.nodes.new("ShaderNodeBsdfTransparent").outputs[0], x.inputs[1])
    N.g.links.new(b.outputs[0], x.inputs[2])
    return N.fin(x.outputs[0])


def jour():
    N = Noeuds("M_Donjon_Jour")
    e = N.g.nodes.new("ShaderNodeEmission")
    N.met(e.inputs[0], N.n("CombineColor", N.objet("patine"), N.objet("humide"), N.objet("cendre")))
    N.met(e.inputs[1], N.fois(N.objet("seve"), JOUR["force"]))
    return N.fin(e.outputs[0])


def eau(dossier):
    N = Noeuds("M_Donjon_Eau")
    geo = N.g.nodes.new("ShaderNodeNewGeometry")
    v = N.n("VectorMath", geo.outputs["Position"], (0.9, 0.9, 0.9), operation="MULTIPLY")
    o1 = N.n("TexNoise", v)
    o1.node.inputs["Scale"].default_value, o1.node.inputs["Detail"].default_value = 1.6, 4
    bu = N.g.nodes.new("ShaderNodeBump"); bu.inputs["Strength"].default_value, bu.inputs["Distance"].default_value = 0.20, 0.06
    N.met(bu.inputs["Height"], o1)
    b = N.g.nodes.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (*EAU["couleur"], 1)
    b.inputs["Roughness"].default_value = EAU["rugosite"]
    b.inputs["Emission Color"].default_value = (*EAU["lueur"], 1)
    N.met(b.inputs["Emission Strength"], N.fois(N.objet("seve"), 0.30))
    N.met(b.inputs["Normal"], bu.outputs[0])
    return N.fin(b.outputs[0])


_FAITES = {}


def matiere(nom, dossier):
    import bpy
    cle = "M_Donjon_" + nom
    if cle in bpy.data.materials:
        return bpy.data.materials[cle]
    if nom == "Seve":
        return seve(dossier)
    if nom == "Eau":
        return eau(dossier)
    if nom == "Cascade":
        return cascade(dossier)
    if nom == "Jour":
        return jour()
    if nom == "Braise":
        return braise(dossier)
    if nom == "Lampe":
        return lampe_de_seve(dossier)
    return pierre(nom, dossier)


def en_blender(nom, maille, dossier):
    """Maillage Blender avec les normales, UV et couleurs livrées."""
    import bpy
    t = maille.tableaux() if not isinstance(maille, dict) else maille
    me = bpy.data.meshes.new(nom)
    me.from_pydata(t["p"].tolist(), [], t["t"].tolist())
    uv = me.uv_layers.new(name="UV")
    uv.data.foreach_set("uv", t["uv"][t["t"].ravel()].astype(np.float32).ravel())
    c = me.color_attributes.new("Usure", "FLOAT_COLOR", "POINT")
    c.data.foreach_set("color", t["c"].astype(np.float32).ravel())
    for k in t["matieres"]:
        me.materials.append(matiere(k, dossier) if dossier else bpy.data.materials.get("M_Donjon_" + k) or bpy.data.materials.new("M_Donjon_" + k))
    me.polygons.foreach_set("material_index", t["m"].astype(np.int32))
    me.normals_split_custom_set_from_vertices(t["n"].astype(float).tolist())
    return me


def objet(nom, me, m=None, patine=0.3, humide=0.2, cendre=0.0, seve_=1.0):
    import bpy
    from mathutils import Matrix
    o = bpy.data.objects.new(nom, me)
    if m is not None:
        o.matrix_world = Matrix(np.asarray(m).tolist())
    o["patine"], o["humide"], o["cendre"], o["seve"] = float(patine), float(humide), float(cendre), float(seve_)
    bpy.context.scene.collection.objects.link(o)
    return o


def lampe(genre, position, puissance, couleur=(1, 0.62, 0.30), rayon=0.12, vers=None, angle=60, fondu=0.6, appoint=False, reflet=1.0):
    """Puissance en watts Blender. genre : POINT, SPOT ou AREA. `appoint` : ne fait ni reflet ni ombre, il débouche."""
    import bpy
    from mathutils import Vector
    l = bpy.data.lights.new("lumiere", genre)
    l.energy, l.color = puissance, couleur
    if genre == "AREA":
        l.size = rayon
    else:
        l.shadow_soft_size = rayon
    if genre == "SPOT":
        l.spot_size, l.spot_blend = math.radians(angle), fondu
    l.specular_factor = 0.0 if appoint else reflet
    if appoint:
        l.use_shadow = False
    o = bpy.data.objects.new("lumiere", l)
    o.location = position
    if vers is not None:
        o.rotation_euler = (Vector(vers) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    return o


def camera(position, vers, focale=28, ouverture=None, ortho=None):
    import bpy
    from mathutils import Vector
    c = bpy.data.cameras.new("cam")
    c.lens, c.sensor_width, c.clip_end = focale, 36, 2000
    if ortho:
        c.type, c.ortho_scale = "ORTHO", ortho
    if ouverture:
        c.dof.use_dof, c.dof.aperture_fstop = True, ouverture
        c.dof.focus_distance = (Vector(vers) - Vector(position)).length
    o = bpy.data.objects.new("cam", c)
    o.location = position
    o.rotation_euler = (Vector(vers) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    bpy.context.scene.camera = o
    return o


def ciel(couleur=(0.010, 0.022, 0.028), force=1.0, brume=0.0, brume_couleur=(0.55, 0.80, 0.82), anisotropie=0.35):
    """Lumière d'ambiance et brume. La brume est un vrai volume : elle fait les rais de lumière."""
    import bpy
    sc = bpy.context.scene
    w = bpy.data.worlds.new("monde")
    sc.world = w
    w.use_nodes = True
    f = w.node_tree.nodes["Background"]
    f.inputs[0].default_value, f.inputs[1].default_value = (*couleur, 1), force
    return w


def brume(centre, taille, densite=0.03, couleur=(0.55, 0.80, 0.82), anisotropie=0.45):
    """Boîte de brume : un volume homogène, borné à la pièce pour rester rapide."""
    import bpy
    N = Noeuds("brume")
    v = N.g.nodes.new("ShaderNodeVolumeScatter")
    v.inputs["Color"].default_value, v.inputs["Density"].default_value, v.inputs["Anisotropy"].default_value = (*couleur, 1), densite, anisotropie
    s = N.g.nodes.new("ShaderNodeOutputMaterial")
    N.g.links.new(v.outputs[0], s.inputs["Volume"])
    a, b, c = np.asarray(taille) / 2
    p = [(x, y, z) for x in (-a, a) for y in (-b, b) for z in (-c, c)]
    t = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me = bpy.data.meshes.new("brume")
    me.from_pydata(p, [], t)
    me.materials.append(N.m)
    o = bpy.data.objects.new("brume", me)
    o.location = centre
    o.visible_shadow = False
    bpy.context.scene.collection.objects.link(o)
    return o


def nappe_de_brume(centre, rayon, haut=1.5, densite=0.05, couleur=(0.62, 0.82, 0.84), trou=0.0, maille=3.2, graine=0.0):
    """Une nappe couchée au ras du sol, déchirée, plus dense en bas. `trou` : rayon laissé clair autour du centre. Dans Unreal, des volumes de brume locaux tiennent ce rôle."""
    import bpy
    N = Noeuds("nappe")
    p = N.g.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    q = N.g.nodes.new("ShaderNodeSeparateXYZ")
    N.met(q.inputs[0], N.n("VectorMath", p, tuple(-np.asarray(centre, float)), operation="ADD"))
    br = N.g.nodes.new("ShaderNodeTexNoise"); br.noise_dimensions = "3D"
    N.met(br.inputs["Vector"], N.n("VectorMath", p, (1 / maille, 1 / maille, 1 / (0.45 * maille)), operation="MULTIPLY"))
    br.inputs["Scale"].default_value, br.inputs["Detail"].default_value = 1.0, 3.0
    loin = N.calc("SQRT", N.plus(N.fois(q.outputs[0], q.outputs[0]), N.fois(q.outputs[1], q.outputs[1])))
    forme = N.fois(N.fois(N.lisse(br.outputs[0], 0.40, 0.72), N.calc("EXPONENT", N.fois(q.outputs[2], -2.6 / haut))), N.fois(N.lisse(loin, rayon, 0.72 * rayon), N.lisse(loin, trou, trou + 3.0) if trou else 1.0))
    v = N.g.nodes.new("ShaderNodeVolumeScatter")
    v.inputs["Color"].default_value, v.inputs["Anisotropy"].default_value = (*couleur, 1), 0.35
    N.met(v.inputs["Density"], N.fois(forme, densite))
    s = N.g.nodes.new("ShaderNodeOutputMaterial")
    N.g.links.new(v.outputs[0], s.inputs["Volume"])
    me = bpy.data.meshes.new("nappe")
    me.from_pydata([(x, y, z) for x in (-rayon, rayon) for y in (-rayon, rayon) for z in (0.0, haut)], [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    me.materials.append(N.m)
    o = bpy.data.objects.new("nappe", me)
    o.location, o.visible_shadow = tuple(centre), False
    bpy.context.scene.collection.objects.link(o)
    return o


def tire(chemin, taille=(1600, 900), echantillons=64, exposition=0.0, seuil=0.03, rebonds=5, contraste="AgX - Medium High Contrast", volume=False, transparent=False):
    import bpy
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device, c.samples, c.use_denoising, c.use_adaptive_sampling, c.adaptive_threshold = "CPU", echantillons, True, True, seuil
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.volume_bounces = rebonds, 3, 3, 0
    c.sample_clamp_indirect, c.sample_clamp_direct = 3.0, 0.0
    c.caustics_reflective = c.caustics_refractive = False
    c.use_light_tree = True
    sc.render.film_transparent = transparent
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = taille[0], taille[1], 100
    c.filter_width = 1.15                                    # le filtre d'origine (1,5 pixel) adoucit ce que le grain vient d'apporter
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = contraste
    sc.view_settings.exposure = exposition
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = str(chemin)
    bpy.ops.render.render(write_still=True)


def halo(chemin, force=0.35, seuil=0.72):
    """Halo doux autour des sources, comme le « bloom » du jeu."""
    import cv2
    im = cv2.imread(str(chemin)).astype(np.float32) / 255
    vif = np.clip(im.max(-1, keepdims=True) - seuil, 0, 1) / (1 - seuil) * im
    k = im.shape[0] / 900
    f = sum(cv2.GaussianBlur(vif, (0, 0), s * k) * p for s, p in ((4, 0.5), (14, 0.35), (44, 0.30)))
    cv2.imwrite(str(chemin), (np.clip(1 - (1 - im) * (1 - np.clip(force * f, 0, 1)), 0, 1) * 255 + 0.5).astype(np.uint8))
