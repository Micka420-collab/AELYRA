# SPDX-License-Identifier: GPL-3.0-or-later
"""Oréa | Maison Sauge 07. Le passage vers Blender : maillages, matières, lumière d'essai, rendus et export FBX.

Seul fichier à appeler Blender ; `fabrique.py` et `essai.py` passent par lui. Tout le dessin est dans les autres."""
import json
from math import radians
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

ICI = Path(__file__).resolve().parent
TABLE = json.loads((ICI / "matieres.json").read_text("utf-8"))
COULEUR = "Usure"                                       # R : ombre de contact, V : arêtes ou vent, B : saleté, A : hasard de la pièce


def lineaire(c):
    c = np.asarray(c, float) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def lecture(matiere):
    """Échelle et quart de tour à appliquer aux lectures, d'après la matière."""
    jeu = TABLE["matieres"][matiere]["jeu"]
    fiche = TABLE["jeux"].get(jeu) or TABLE["peints"].get(jeu) or {"taille": [1, 1]}
    return fiche["taille"], bool(fiche.get("tourne"))


def table_rase():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.unit_settings.system, s.unit_settings.scale_length = "METRIC", 1
    return s


# -- matières ---------------------------------------------------------------------
class Matieres:
    """Construit les matières à la demande. Même recette que dans Unreal (voir unreal_matieres.py)."""

    def __init__(self, textures):
        self.dossier, self.faites, self.images = Path(textures), {}, {}

    def image(self, jeu, carte):
        cle = jeu, carte
        if cle not in self.images:
            f = self.dossier / f"T_Sauge07_{jeu}_{carte}"
            f = next((f.with_suffix(e) for e in (".jpg", ".png") if f.with_suffix(e).exists()), None)
            if f is None:
                raise FileNotFoundError(f"Texture absente : {jeu} {carte} dans {self.dossier}")
            im = bpy.data.images.load(str(f), check_existing=True)
            if carte != "Couleur":
                im.colorspace_settings.name = "Non-Color"
            self.images[cle] = im
        return self.images[cle]

    def __getitem__(self, nom):
        if nom not in self.faites:
            self.faites[nom] = self.fait(nom)
        return self.faites[nom]

    def fait(self, nom):
        r = TABLE["matieres"][nom]
        mat = bpy.data.materials.new("M_Sauge07_" + nom)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        nt_new, lien = nt.nodes.new, nt.links.new
        sortie, bsdf = nt_new("ShaderNodeOutputMaterial"), nt_new("ShaderNodeBsdfPrincipled")
        lien(bsdf.outputs[0], sortie.inputs[0])

        def val(x):
            n = nt_new("ShaderNodeValue")
            n.outputs[0].default_value = x
            return n.outputs[0]

        def rgb(c):
            n = nt_new("ShaderNodeRGB")
            n.outputs[0].default_value = (*map(float, c), 1)
            return n.outputs[0]

        def calc(op, a, b=None, c=None, borne=False):
            n = nt_new("ShaderNodeMath")
            n.operation, n.use_clamp = op, borne
            for i, x in enumerate((a, b, c)):
                if x is None:
                    continue
                if isinstance(x, (int, float)):
                    n.inputs[i].default_value = x
                else:
                    lien(x, n.inputs[i])
            return n.outputs[0]

        def mele(a, b, k, mode="MIX"):
            n = nt_new("ShaderNodeMix")
            n.data_type, n.blend_type, n.clamp_factor = "RGBA", mode, True
            for i, x in ((0, k), (6, a), (7, b)):
                if isinstance(x, (int, float)):
                    n.inputs[i].default_value = x
                else:
                    lien(x, n.inputs[i])
            return n.outputs[2]
        usure = nt_new("ShaderNodeVertexColor")
        usure.layer_name = COULEUR
        sep = nt_new("ShaderNodeSeparateColor")
        lien(usure.outputs[0], sep.inputs[0])
        ombre, arete, sale, hasard = *sep.outputs[:3], usure.outputs[1]
        teinte = lineaire(r["teinte"])
        genre = r["genre"]
        if genre == "fumee":
            vide = nt_new("ShaderNodeBsdfTransparent")
            lien(vide.outputs[0], sortie.inputs[0])
            return mat
        if genre == "feu":
            em = nt_new("ShaderNodeEmission")
            em.inputs[0].default_value, em.inputs[1].default_value = (*teinte, 1), r["lumiere"]
            if r["jeu"]:
                t = nt_new("ShaderNodeTexImage")
                t.image = self.image(r["jeu"], "Couleur")
                lien(calc("MULTIPLY", calc("POWER", t.outputs[0], 2.), r["lumiere"] * 6), em.inputs[1])
            lien(em.outputs[0], sortie.inputs[0])
            return mat
        rug0, rug1 = r["rugosite"]
        base, grain = rgb(teinte), None
        if r["jeu"]:
            t = nt_new("ShaderNodeTexImage")
            t.image = self.image(r["jeu"], "Couleur")
            if r.get("propre"):
                base = t.outputs[0]
            else:
                moyenne = (TABLE["jeux"].get(r["jeu"]) or TABLE["peints"][r["jeu"]])["moyenne"]
                relatif = mele(t.outputs[0], rgb([1 / m for m in moyenne]), 1, "MULTIPLY")
                base = mele(base, mele(rgb((1, 1, 1)), relatif, r["force"]), 1, "MULTIPLY")
            grain = calc("MULTIPLY", t.outputs[0], 1.)
            o = nt_new("ShaderNodeTexImage")
            o.image = self.image(r["jeu"], "ORM")
            orm = nt_new("ShaderNodeSeparateColor")
            lien(o.outputs[0], orm.inputs[0])
            rugueux = calc("MULTIPLY_ADD", orm.outputs[1], rug1 - rug0, rug0)
            nm, im = nt_new("ShaderNodeNormalMap"), nt_new("ShaderNodeTexImage")
            im.image = self.image(r["jeu"], "Normale")
            s2, c2 = nt_new("ShaderNodeSeparateColor"), nt_new("ShaderNodeCombineColor")
            lien(im.outputs[0], s2.inputs[0])
            lien(s2.outputs[0], c2.inputs[0]), lien(calc("SUBTRACT", 1, s2.outputs[1]), c2.inputs[1]), lien(s2.outputs[2], c2.inputs[2])
            nm.inputs[0].default_value = r["relief"]
            lien(c2.outputs[0], nm.inputs[1]), lien(nm.outputs[0], bsdf.inputs["Normal"])
        else:
            rugueux = val((rug0 + rug1) / 2)
        # Une pièce n'a jamais la clarté de sa voisine.
        v = r["variation"]
        clair = calc("MULTIPLY_ADD", hasard, 2 * v, 1 - v)
        gris = nt_new("ShaderNodeCombineColor")
        for i, k in enumerate((1., .985, .96)):
            lien(calc("MULTIPLY", clair, k), gris.inputs[i])
        base = mele(base, gris.outputs[0], 1, "MULTIPLY")
        if r.get("macro"):                             # de grandes taches pâles, que la pluie et le soleil laissent sur un mur
            tache, ou = nt_new("ShaderNodeTexNoise"), nt_new("ShaderNodeNewGeometry")
            lien(ou.outputs[0], tache.inputs[0])
            tache.inputs["Scale"].default_value, tache.inputs["Detail"].default_value = 1.1, 5
            k = nt_new("ShaderNodeCombineColor")
            for i in range(3):
                lien(calc("MULTIPLY_ADD", tache.outputs[0], r["macro"] * 4, 1 - r["macro"] * 2.1), k.inputs[i])
            base = mele(base, k.outputs[0], 1, "MULTIPLY")
        if "peinture" in r:                            # la peinture part d'abord aux arêtes, selon le masque du relevé
            p = nt_new("ShaderNodeTexImage")
            p.image = self.image(r["jeu"], "Masque")
            part = calc("SUBTRACT", calc("MULTIPLY_ADD", arete, 1.15, .06), p.outputs[0], borne=True)
            part = calc("MULTIPLY", calc("SUBTRACT", part, .3, borne=True), 3., borne=True)
            base = mele(base, rgb(lineaire(r["peinture"])), part)
        elif genre not in ("feuille", "verre", "cire"):
            k = calc("SUBTRACT", calc("MULTIPLY", arete, 1.35), .28, borne=True)
            if grain is not None:
                k = calc("MULTIPLY", k, calc("MULTIPLY_ADD", grain, 2.2, .35), borne=True)
            base = mele(base, rgb(lineaire(r["use"])), calc("MULTIPLY", k, .8))
            rugueux = calc("SUBTRACT", rugueux, calc("MULTIPLY", k, .14), borne=True)
        fond = calc("MULTIPLY", calc("SUBTRACT", 1, ombre, borne=True), .5 if genre not in ("feuille", "verre") else .2)
        crasse = calc("MAXIMUM", sale, fond) if genre != "verre" else calc("MULTIPLY", sale, .6)
        base = mele(base, rgb(lineaire(r["sale"])), calc("MULTIPLY", crasse, .9))
        lien(base, bsdf.inputs["Base Color"])
        rugueux = calc("ADD", rugueux, calc("MULTIPLY", crasse, .25), borne=True)
        lien(rugueux, bsdf.inputs["Roughness"])
        metal = calc("MULTIPLY", r["metal"], calc("SUBTRACT", 1, crasse, borne=True))
        lien(metal, bsdf.inputs["Metallic"])
        if genre == "verre":
            bsdf.inputs["Transmission Weight"].default_value = .92
            bsdf.inputs["IOR"].default_value = 1.2
            bsdf.inputs["Alpha"].default_value = .55
            if r.get("lumiere"):                       # le verre teinté garde la lampe de la pièce, là où le dessin l'a voulu
                lien(base, bsdf.inputs["Emission Color"])
                lien(calc("MULTIPLY", arete, r["lumiere"]), bsdf.inputs["Emission Strength"])
        if genre in ("feuille", "etoffe", "cire"):
            mix, tr = nt_new("ShaderNodeMixShader"), nt_new("ShaderNodeBsdfTranslucent")
            mix.inputs[0].default_value = {"feuille": .34, "etoffe": .14, "cire": .3}[genre]
            lien(base, tr.inputs[0]), lien(bsdf.outputs[0], mix.inputs[1]), lien(tr.outputs[0], mix.inputs[2]), lien(mix.outputs[0], sortie.inputs[0])
        return mat


# -- maillages ----------------------------------------------------------------------
def objet(toile, matieres, collection=None, ombre=None):
    """Toile vers objet Blender. Les lectures reçoivent ici l'échelle et le sens de leur matière."""
    P, F, T, M, C, G = toile.tout()
    noms = list(dict.fromkeys(M))
    rang = {n: i for i, n in enumerate(noms)}
    indice = np.array([rang[m] for m in M], np.int32)
    T = T.copy()
    for n, i in rang.items():
        (tu, tv), tourne = lecture(n)
        ici = indice == i
        t = T[ici]
        T[ici] = np.stack([t[..., 1] / tu, -t[..., 0] / tv], -1) if tourne else t / np.array([tu, tv])
    garde = F >= 0
    total = garde.sum(1).astype(np.int32)
    debut = np.concatenate([[0], np.cumsum(total)[:-1]]).astype(np.int32)
    me = bpy.data.meshes.new("SM_Sauge07_" + toile.nom)
    me.vertices.add(len(P))
    me.vertices.foreach_set("co", P.astype(np.float32).ravel())
    me.loops.add(int(total.sum()))
    me.loops.foreach_set("vertex_index", F[garde].astype(np.int32))
    me.polygons.add(len(F))
    me.polygons.foreach_set("loop_start", debut)
    me.polygons.foreach_set("material_index", indice)
    me.update(calc_edges=True)
    me.uv_layers.new(name="Lecture").data.foreach_set("uv", T[garde].astype(np.float32).ravel())
    a = np.ones(len(P)) if ombre is None else ombre
    me.color_attributes.new(COULEUR, "FLOAT_COLOR", "POINT").data.foreach_set("color", np.stack([a, C[:, 0], C[:, 1], C[:, 2]], 1).astype(np.float32).ravel())
    me.color_attributes.active_color_name = COULEUR
    me.set_sharp_from_angle(angle=radians(46))
    dur = me.attributes.get("sharp_face") or me.attributes.new("sharp_face", "BOOLEAN", "FACE")
    dur.data.foreach_set("value", ~G)
    for n in noms:
        me.materials.append(matieres[n])
    me.validate()
    ob = bpy.data.objects.new(me.name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


def sol_essai(z=0., teinte=(.3, .29, .27)):
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, z))
    m = bpy.data.materials.new("Sol")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*teinte, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .9
    bpy.context.object.data.materials.append(m)
    return bpy.context.object


def jour(soleil=3.6, hauteur=24, azimut=222, ciel=.55, chaud=(1., .82, .6)):
    """Lumière d'essai : soleil bas du sud-ouest (azimut 0 au nord, sens horaire), ciel doux."""
    s = bpy.data.lights.new("Soleil", "SUN")
    s.energy, s.angle, s.color = soleil, radians(1.2), chaud
    o = bpy.data.objects.new("Soleil", s)
    bpy.context.scene.collection.objects.link(o)
    a, h = radians(azimut), radians(hauteur)
    d = Vector((np.sin(a) * np.cos(h), np.cos(a) * np.cos(h), np.sin(h)))
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    monde = bpy.data.worlds.new("Ciel")
    monde.use_nodes = True
    f = monde.node_tree.nodes["Background"]
    f.inputs[0].default_value, f.inputs[1].default_value = (.50, .66, .9, 1), ciel
    bpy.context.scene.world = monde
    return o


def lampe(p, watts=20, rayon=.03, teinte=(1, .58, .26), nom="Lampe"):
    l = bpy.data.lights.new(nom, "POINT")
    l.energy, l.shadow_soft_size, l.color = watts, rayon, teinte
    o = bpy.data.objects.new(nom, l)
    o.location = p
    o.visible_camera = o.visible_transmission = False                             # la lampe éclaire sans montrer son ampoule
    bpy.context.scene.collection.objects.link(o)
    return o


def rendu(fichier, oeil, vise, focale=35, taille=(960, 540), passes=32, expose=0., bruit=True, gris=False):
    """Une vue en Cycles. `gris` : même vue sans matière, pour juger la forme seule."""
    s = bpy.context.scene
    cam = bpy.data.objects.get("Camera") or bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    if cam.name not in s.collection.objects:
        s.collection.objects.link(cam)
    cam.data.lens, cam.data.clip_start = focale, .02
    cam.location = oeil
    cam.rotation_euler = (Vector(vise) - Vector(oeil)).to_track_quat("-Z", "Y").to_euler()
    s.camera = cam
    s.render.engine = "CYCLES"
    s.cycles.device, s.cycles.samples, s.cycles.use_denoising = "CPU", passes, bruit
    s.cycles.use_adaptive_sampling, s.cycles.adaptive_threshold = True, .03
    s.cycles.max_bounces, s.cycles.diffuse_bounces, s.cycles.transparent_max_bounces = 6, 3, 8
    s.cycles.sample_clamp_indirect = 6
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = *taille, 100
    s.render.use_persistent_data = True
    s.view_settings.view_transform, s.view_settings.look, s.view_settings.exposure = "AgX", "AgX - Medium High Contrast", expose
    if gris:
        m = bpy.data.materials.get("Platre") or bpy.data.materials.new("Platre")
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.5, .5, .5, 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .8
    s.view_layers[0].material_override = bpy.data.materials["Platre"] if gris else None
    fichier = Path(fichier)
    s.render.image_settings.file_format = "JPEG" if fichier.suffix == ".jpg" else "PNG"
    s.render.image_settings.quality = 92
    s.render.filepath = str(fichier)
    bpy.ops.render.render(write_still=True)
    return fichier


# -- ombre de contact ------------------------------------------------------------------
def ombres(toiles, pas=.05):
    """Ombre de contact par point, lue dans un volume : peu coûteuse, et la même partout.

    `toiles` : [(toile, matrice 3×3, place)]. Rend une liste de tableaux entre 0 (fond d'un creux) et 1 (à l'air)."""
    nuages, normes = [], []
    for t, R, p in toiles:
        P, F, *_ = t.tout()
        P = P @ np.asarray(R).T + np.asarray(p)
        q = np.where(F < 0, F[:, :1], F)
        n = np.cross(P[q[:, 1]] - P[q[:, 0]], P[q[:, 2]] - P[q[:, 0]])
        N = np.zeros_like(P)
        for i in range(4):
            np.add.at(N, q[:, i], n)
        nuages.append((P, q))
        normes.append(N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12))
    bas = np.min([P.min(0) for P, _ in nuages], 0) - 8 * pas
    haut = np.max([P.max(0) for P, _ in nuages], 0) + 8 * pas
    dim = np.ceil((haut - bas) / pas).astype(int) + 1
    plein = np.zeros(dim, np.float32)
    for P, q in nuages:                                # points semés sur chaque face, selon sa taille
        A, B, C_, D = (P[q[:, i]] for i in range(4))
        long = np.maximum(np.linalg.norm(B - A, axis=1), np.linalg.norm(D - A, axis=1))
        for k in np.unique(np.clip(np.ceil(long / pas), 1, 40)).astype(int):
            ici = np.clip(np.ceil(long / pas), 1, 40) == k
            s = (np.arange(k) + .5) / k
            for u in s:
                for v in s:
                    X = (A[ici] * (1 - u) + B[ici] * u) * (1 - v) + (D[ici] * (1 - u) + C_[ici] * u) * v
                    i = ((X - bas) / pas).astype(int)
                    plein[i[:, 0], i[:, 1], i[:, 2]] = 1

    def flou(V, r):
        for a in range(3):
            c = np.cumsum(np.concatenate([np.zeros_like(V.take([0], a)), V], a), a)
            n = V.shape[a]
            h, b = np.minimum(np.arange(n) + r + 1, n), np.maximum(np.arange(n) - r, 0)
            V = (c.take(h, a) - c.take(b, a)) / (2 * r + 1)
        return V
    out = [np.ones(len(P)) for P, _ in nuages]
    for r, loin, force in ((1, 1.7, .55), (3, 3.6, .7), (8, 8.5, .8)):
        V = flou(plein, r)
        for k, ((P, _), N) in enumerate(zip(nuages, normes)):
            x = np.clip((P + N * loin * pas - bas) / pas - .5, 0, np.array(dim) - 1.001)
            i = x.astype(int)
            f = x - i
            v = 0
            for dx in (0, 1):
                for dy in (0, 1):
                    for dz in (0, 1):
                        w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                        v = v + w * V[i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz]
            out[k] *= np.clip(1 - force * np.clip(v * (1.5 if r == 1 else 3.2 if r == 3 else 4.5) - .12, 0, 1), 0, 1)
    return [np.clip(o, 0, 1) for o in out]


# -- export -------------------------------------------------------------------------------
def collisions(toile, nom):
    """Boîtes UCX_, comprises par Unreal à l'import."""
    faits = []
    for i, (c, s, lacet, tangage, roulis) in enumerate(toile.creux):
        bpy.ops.mesh.primitive_cube_add(size=1)
        o = bpy.context.object
        o.name = f"UCX_{nom}_{i:02d}"
        o.data.transform(Matrix.Translation(c) @ Matrix.Rotation(lacet, 4, "Z") @ Matrix.Rotation(tangage, 4, "Y") @ Matrix.Rotation(roulis, 4, "X") @ Matrix.Diagonal((*s, 1)))
        faits.append(o)
    return faits


def exporte(ob, toile, dossier):
    """Un FBX par pièce, centimètres et axes d'Unreal, couleurs linéaires, tangentes laissées au moteur."""
    bpy.ops.object.select_all(action="DESELECT")
    creux = collisions(toile, ob.name)
    for o in [ob, *creux]:
        o.select_set(True)
    bpy.context.view_layer.objects.active = ob
    chemin = Path(dossier) / (ob.name + ".fbx")
    bpy.ops.export_scene.fbx(filepath=str(chemin), use_selection=True, object_types={"MESH"}, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                             axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE", use_mesh_modifiers=False, colors_type="LINEAR", path_mode="STRIP",
                             bake_anim=False, add_leaf_bones=False, use_triangles=False)
    for o in creux:
        bpy.data.objects.remove(o, do_unlink=True)
    return chemin
