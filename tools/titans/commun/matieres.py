# SPDX-License-Identifier: GPL-3.0-or-later
"""Les matières partagées par les quatre villes et les quatre corps.

Une seule table : la forge y lit la taille d'une texture en mètres, Blender en tire un matériau, et le manifeste la
transmet à Unreal, où un seul matériau maître suffit. Peu de matières, beaucoup d'objets : c'est ce qui tient dans la
mémoire graphique.

Chaque jeu de textures compte trois images : couleur (BC, sRVB), relief (N, convention DirectX comme Unreal) et ORM
(ombre, rugosité, métal). Tant que les images manquent, la couleur de secours sert d'aperçu.
"""
from __future__ import annotations

import os
from pathlib import Path

TEXTURES = Path(os.environ.get("AELYRA_TEXTURES", Path(__file__).resolve().parents[3] / "build/titans/textures"))

# taille_m : ce qu'une répétition couvre dans le monde. secours : couleur sRVB moyenne visée.
MATIERES: dict[str, dict] = {
    # Pierre et enduits
    "calcaire_taille": {"taille_m": 4.0, "secours": "#CDBF9F", "rugosite": 0.82, "note": "murs en blocs d'ivoire, joints creux, arêtes usées"},
    "calcaire_lisse": {"taille_m": 3.0, "secours": "#D6CAB0", "rugosite": 0.74, "note": "moulures, marches, sculptures : grain fin, veines, coquilles prises dans la pierre"},
    "pave": {"taille_m": 4.0, "secours": "#A99E8A", "rugosite": 0.78, "note": "rues : pavés bombés, irréguliers, joints de sable et de mousse"},
    "dalle": {"taille_m": 6.0, "secours": "#C6BAA0", "rugosite": 0.66, "note": "places : grandes dalles en écailles, ajustées, polies par les pas"},
    "crepi": {"taille_m": 4.0, "secours": "#E4D8BE", "rugosite": 0.88, "note": "enduit à la chaux, traces de taloche, coulures légères"},
    # Bois
    "bois_sombre": {"taille_m": 2.0, "secours": "#54341F", "rugosite": 0.62, "note": "charpente brun-rouge huilée, fil selon U"},
    "bois_clair": {"taille_m": 2.0, "secours": "#8F6E4C", "rugosite": 0.76, "note": "planches et ponts blanchis par le vent, fil selon U"},
    # Toits
    "tuile": {"taille_m": 2.0, "secours": "#D8DCDD", "rugosite": 0.38, "note": "écaille émaillée presque blanche : la teinte vient du sommet ; stries de croissance"},
    "tuile_rang": {"taille_m": 3.0, "secours": "#C9CED0", "rugosite": 0.44, "note": "rangs d'écailles vus de loin, presque blancs ; un rang tous les 0,5 m selon V"},
    # Métaux
    "laiton": {"taille_m": 1.0, "secours": "#B98A3E", "rugosite": 0.34, "metal": 1.0, "note": "laiton patiné, creux bruns, arêtes brillantes"},
    "cuivre_patine": {"taille_m": 2.0, "secours": "#5F9382", "rugosite": 0.58, "metal": 0.35, "note": "cuivre oxydé vert sauge, coulures plus claires"},
    "fer_noir": {"taille_m": 1.0, "secours": "#2C2B2E", "rugosite": 0.52, "metal": 0.9, "note": "fer forgé martelé"},
    # Souple
    "toile": {"taille_m": 1.0, "deux_faces": True, "secours": "#E9E3D6", "rugosite": 0.92, "note": "toile tissée presque blanche : la teinte vient du sommet"},
    "corde": {"taille_m": 0.5, "secours": "#A48A5E", "rugosite": 0.9, "note": "chanvre toronné, fil selon U"},
    # Lumière
    "verre_chaud": {"taille_m": 1.0, "secours": "#FFC27A", "rugosite": 0.25, "emission": 3.0, "note": "carreaux éclairés, papier huilé et nacre"},
    "verre_froid": {"taille_m": 1.0, "secours": "#7C9AA6", "rugosite": 0.12, "note": "vitres et verrières au jour"},
    "jade": {"taille_m": 1.0, "secours": "#4FD6B4", "rugosite": 0.18, "emission": 2.2, "note": "cristal des arches et des sceaux"},
    "ambre": {"taille_m": 1.0, "secours": "#FF9E3D", "rugosite": 0.2, "emission": 4.0, "note": "flammes, sève vive, braises"},
    # Atlas : les UV y sont données en cases, de 0 à 1
    "enseignes": {"taille_m": 1.0, "secours": "#2F4663", "rugosite": 0.6, "atlas": True, "note": "enseignes, cadrans, rose des vents, tableaux d'horaires"},
    "feuillage": {"taille_m": 1.0, "deux_faces": True, "secours": "#5E7A3A", "rugosite": 0.7, "atlas": True, "decoupe": True, "translucide": 0.35, "note": "feuilles, rameaux, lianes, fleurs, herbes"},
    # Sol vivant
    "herbe": {"taille_m": 6.0, "secours": "#6F8446", "rugosite": 0.92, "note": "mousse épaisse et herbe rase"},
    "terre": {"taille_m": 5.0, "secours": "#6B543A", "rugosite": 0.95, "note": "terre battue, racines, graviers"},
    "ecorce": {"taille_m": 2.0, "secours": "#5A4636", "rugosite": 0.9, "note": "écorce fendue, fil selon U"},
    "eau": {"taille_m": 8.0, "secours": "#2F6E72", "rugosite": 0.06, "eau": True, "note": "canaux et bassins"},
    # Corps des Titans
    "carapace": {"taille_m": 48.0, "secours": "#B9AC90", "rugosite": 0.7, "note": "plaque de Titan : strates de croissance, fibres, éraflures"},
    "peau": {"taille_m": 40.0, "secours": "#6C6A66", "rugosite": 0.8, "note": "cuir plissé, polygones, pores"},
    "corne": {"taille_m": 24.0, "secours": "#8C7B5E", "rugosite": 0.46, "note": "griffes, cornes, lames : stries en long selon U"},
    "seve": {"taille_m": 16.0, "secours": "#FF9A2E", "rugosite": 0.25, "emission": 3.5, "note": "sève ambre qui luit dans les coutures"},
}

IMAGES = ("BC", "N", "ORM")


def fichier(nom: str, image: str) -> Path:
    return TEXTURES / f"T_AEL_{nom}_{image}.png"


def _image(chemin: Path, couleur: bool):
    import bpy
    im = bpy.data.images.get(chemin.name) or bpy.data.images.load(str(chemin))
    im.colorspace_settings.name = "sRGB" if couleur else "Non-Color"
    return im


def materiau(nom: str):
    """Le matériau Blender d'une matière : même calcul que le matériau maître prévu dans Unreal."""
    import bpy
    m = bpy.data.materials.get(f"M_AEL_{nom}")
    if m:
        return m
    d = MATIERES[nom]
    m = bpy.data.materials.new(f"M_AEL_{nom}")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    n = lambda t, **k: _noeud(nt, t, **k)
    sortie, bsdf = n("ShaderNodeOutputMaterial"), n("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], sortie.inputs["Surface"])
    col = n("ShaderNodeVertexColor", layer_name="Col")
    srvb = d["secours"].lstrip("#")
    from .forge import lineaire
    base = (*lineaire(srvb), 1.0)
    bc, nrm, orm = (fichier(nom, i) for i in IMAGES)
    if bc.exists():
        tex = n("ShaderNodeTexImage", image=_image(bc, True))
        source, alpha = tex.outputs["Color"], tex.outputs["Alpha"]
    else:
        rvb = n("ShaderNodeRGB")
        rvb.outputs[0].default_value = base
        source, alpha = rvb.outputs[0], None
    teinte = n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    teinte.inputs[0].default_value = 1.0
    nt.links.new(source, teinte.inputs[6])
    nt.links.new(col.outputs["Color"], teinte.inputs[7])
    couleur = teinte.outputs[2]
    # Mousse et salissure : le canal A du sommet, plus fort sur ce qui regarde le ciel.
    if not d.get("emission") and not d.get("atlas") and not d.get("eau"):
        geo, sep = n("ShaderNodeNewGeometry"), n("ShaderNodeSeparateXYZ")
        nt.links.new(geo.outputs["Normal"], sep.inputs[0])
        bruit = n("ShaderNodeTexNoise")
        bruit.inputs["Scale"].default_value = 1.4
        bruit.inputs["Detail"].default_value = 5
        tc = n("ShaderNodeTexCoord")
        nt.links.new(tc.outputs["Object"], bruit.inputs["Vector"])
        ciel = n("ShaderNodeMapRange")
        ciel.inputs[1].default_value, ciel.inputs[2].default_value = -0.2, 0.9
        nt.links.new(sep.outputs["Z"], ciel.inputs[0])
        a1 = n("ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(col.outputs["Alpha"], a1.inputs[0])
        nt.links.new(ciel.outputs[0], a1.inputs[1])
        a2 = n("ShaderNodeMath", operation="MULTIPLY_ADD")
        nt.links.new(a1.outputs[0], a2.inputs[0])
        a2.inputs[1].default_value = 1.8
        nt.links.new(bruit.outputs[0], a2.inputs[2])
        seuil = n("ShaderNodeMapRange")
        seuil.inputs[1].default_value, seuil.inputs[2].default_value = 0.78, 1.05
        nt.links.new(a2.outputs[0], seuil.inputs[0])
        garde = n("ShaderNodeMath", operation="MULTIPLY")
        nt.links.new(seuil.outputs[0], garde.inputs[0])
        pas = n("ShaderNodeMath", operation="GREATER_THAN")
        nt.links.new(col.outputs["Alpha"], pas.inputs[0])
        pas.inputs[1].default_value = 0.01
        nt.links.new(pas.outputs[0], garde.inputs[1])
        mousse = n("ShaderNodeMix", data_type="RGBA")
        nt.links.new(garde.outputs[0], mousse.inputs[0])
        nt.links.new(couleur, mousse.inputs[6])
        mousse.inputs[7].default_value = (*lineaire("#5E7238"), 1)
        couleur = mousse.outputs[2]
    nt.links.new(couleur, bsdf.inputs["Base Color"])
    if orm.exists():
        tex = n("ShaderNodeTexImage", image=_image(orm, False))
        sep = n("ShaderNodeSeparateColor")
        nt.links.new(tex.outputs["Color"], sep.inputs[0])
        nt.links.new(sep.outputs[1], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs[2], bsdf.inputs["Metallic"])
    else:
        bsdf.inputs["Roughness"].default_value = d["rugosite"]
        bsdf.inputs["Metallic"].default_value = d.get("metal", 0.0)
    if nrm.exists():
        # DirectX vers OpenGL : on retourne le vert.
        tex, sep, comb, inv = n("ShaderNodeTexImage", image=_image(nrm, False)), n("ShaderNodeSeparateColor"), n("ShaderNodeCombineColor"), n("ShaderNodeMath", operation="SUBTRACT")
        nt.links.new(tex.outputs["Color"], sep.inputs[0])
        nt.links.new(sep.outputs[0], comb.inputs[0])
        inv.inputs[0].default_value = 1.0
        nt.links.new(sep.outputs[1], inv.inputs[1])
        nt.links.new(inv.outputs[0], comb.inputs[1])
        nt.links.new(sep.outputs[2], comb.inputs[2])
        carte = n("ShaderNodeNormalMap", uv_map="UVMap")
        nt.links.new(comb.outputs[0], carte.inputs["Color"])
        nt.links.new(carte.outputs[0], bsdf.inputs["Normal"])
    if d.get("emission"):
        nt.links.new(couleur, bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = d["emission"]
    if d.get("translucide"):
        bsdf.inputs["Subsurface Weight"].default_value = 0.0
        tr, mix = n("ShaderNodeBsdfTranslucent"), n("ShaderNodeMixShader")
        nt.links.new(couleur, tr.inputs["Color"])
        mix.inputs[0].default_value = d["translucide"]
        nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
        nt.links.new(tr.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], sortie.inputs["Surface"])
        fin = mix.outputs[0]
    else:
        fin = bsdf.outputs["BSDF"]
    if d.get("decoupe") and alpha is not None:
        vide, mix = n("ShaderNodeBsdfTransparent"), n("ShaderNodeMixShader")
        coupe = n("ShaderNodeMath", operation="GREATER_THAN")
        coupe.inputs[1].default_value = 0.4
        nt.links.new(alpha, coupe.inputs[0])
        nt.links.new(coupe.outputs[0], mix.inputs[0])
        nt.links.new(vide.outputs[0], mix.inputs[1])
        nt.links.new(fin, mix.inputs[2])
        nt.links.new(mix.outputs[0], sortie.inputs["Surface"])
    if d.get("eau"):
        bsdf.inputs["Roughness"].default_value = 0.05
        bsdf.inputs["IOR"].default_value = 1.33
        bosse, onde = n("ShaderNodeBump"), n("ShaderNodeTexNoise")
        onde.inputs["Scale"].default_value = 0.8
        onde.inputs["Detail"].default_value = 4
        tc = n("ShaderNodeTexCoord")
        nt.links.new(tc.outputs["Object"], onde.inputs["Vector"])
        bosse.inputs["Strength"].default_value = 0.12
        nt.links.new(onde.outputs[0], bosse.inputs["Height"])
        nt.links.new(bosse.outputs[0], bsdf.inputs["Normal"])
    return m


def _noeud(nt, genre, **attributs):
    x = nt.nodes.new(genre)
    for k, v in attributs.items():
        setattr(x, k, v)
    return x
