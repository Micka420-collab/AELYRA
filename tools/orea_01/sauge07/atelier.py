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
PATINE = TABLE["patine"]["taille"]
COULEUR = "Usure"                                       # R : ombre de contact, V : arêtes ou vent, B : saleté, A : hasard de la pièce


def lineaire(c):
    c = np.asarray(c, float) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def lecture(matiere):
    """Échelle et quart de tour à appliquer aux lectures, d'après la matière."""
    jeu = TABLE["matieres"][matiere]["jeu"]
    fiche = TABLE["jeux"].get(jeu) or TABLE["peints"].get(jeu) or {"taille": [1, 1]}
    return fiche["taille"], bool(fiche.get("tourne"))


def etendue(matiere):
    """Mètres que couvre une lecture entière de la matière, et si son fil est couché."""
    fiche = TABLE["matieres"][matiere]
    (tu, tv), tourne_ = lecture(matiere)
    return fiche.get("etendue") or [tu, tv], tourne_


def table_rase():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.unit_settings.system, s.unit_settings.scale_length = "METRIC", 1
    return s


# -- matières ---------------------------------------------------------------------
POUSSIERE, MOUSSE, LICHEN = (168, 158, 142), ((40, 50, 20), (116, 124, 54)), (176, 180, 158)


class Fil:
    """Une valeur du graphe de Blender, que l'on calcule comme un nombre : les formules se lisent comme celles d'Unreal."""

    def __init__(self, nt, prise):
        self.nt, self.prise = nt, prise

    def _calc(self, op, *autres, borne=False):
        n = self.nt.nodes.new("ShaderNodeMath")
        n.operation, n.use_clamp = op, borne
        for i, x in enumerate((self, *autres)):
            if isinstance(x, Fil):
                self.nt.links.new(x.prise, n.inputs[i])
            else:
                n.inputs[i].default_value = x
        return Fil(self.nt, n.outputs[0])

    __add__ = __radd__ = lambda s, x: s._calc("ADD", x)
    __mul__ = __rmul__ = lambda s, x: s._calc("MULTIPLY", x)
    __sub__ = lambda s, x: s._calc("SUBTRACT", x)
    __rsub__ = lambda s, x: (s * -1) + x
    __neg__ = lambda s: s * -1
    __truediv__ = lambda s, x: s._calc("DIVIDE", x)
    abs = lambda s: s._calc("ABSOLUTE")
    sin = lambda s: s._calc("SINE")
    reste = lambda s: s._calc("FRACT")
    max = lambda s, x: s._calc("MAXIMUM", x)
    sous = lambda s, x: s._calc("LESS_THAN", x)
    borne = lambda s: s._calc("ADD", 0., borne=True)

    def lisse(self, a, b):
        """smoothstep(a, b, valeur)"""
        n = self.nt.nodes.new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        for i, x in enumerate((self, a, b)):
            if isinstance(x, Fil):
                self.nt.links.new(x.prise, n.inputs[i])
            else:
                n.inputs[i].default_value = x
        return Fil(self.nt, n.outputs[0])


class Matieres:
    """Construit les matières à la demande. Même recette que dans Unreal (voir unreal_matieres.py).

    `lieu` : "Bati" (sec dans la maison, à la pluie dehors), "Dehors", "Dedans" ou "Mobile" (à l'abri, et qui peut bouger)."""

    def __init__(self, textures, lieu="Bati"):
        self.dossier, self.faites, self.images, self.lieu = Path(textures), {}, {}, lieu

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
            return Fil(nt, n.outputs[0])

        def rgb(c):
            n = nt_new("ShaderNodeRGB")
            n.outputs[0].default_value = (*map(float, c), 1)
            return n.outputs[0]

        def branche(x, prise):
            if isinstance(x, (int, float)):
                prise.default_value = x
            else:
                lien(x.prise if isinstance(x, Fil) else x, prise)

        def mele(a, b, k, mode="MIX"):
            n = nt_new("ShaderNodeMix")
            n.data_type, n.blend_type, n.clamp_factor = "RGBA", mode, True
            branche(k, n.inputs[0]), branche(a, n.inputs[6]), branche(b, n.inputs[7])
            return n.outputs[2]

        def fois(a, k):
            """Une couleur multipliée par un nombre."""
            n = nt_new("ShaderNodeVectorMath")
            n.operation = "SCALE"
            lien(a, n.inputs[0]), branche(k, n.inputs[3])
            return n.outputs[0]

        def separe(prise, genre="Color"):
            n = nt_new("ShaderNodeSeparate" + genre)
            lien(prise, n.inputs[0])
            return [Fil(nt, s) for s in n.outputs[:3]]

        def lit(jeu, carte, ou=None):
            n = nt_new("ShaderNodeTexImage")
            n.image = self.image(jeu, carte)
            if ou is not None:
                lien(ou, n.inputs[0])
            return n.outputs[0]

        def assemble(x, y, z=0.):
            n = nt_new("ShaderNodeCombineXYZ")
            for i, v in enumerate((x, y, z)):
                branche(v, n.inputs[i])
            return n.outputs[0]
        usure = nt_new("ShaderNodeVertexColor")
        usure.layer_name = COULEUR
        ombre, arete, sale = separe(usure.outputs[0])
        hasard = Fil(nt, usure.outputs[1])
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
                g = separe(lit(r["jeu"], "Couleur"))[0]
                branche(g * g * (r["lumiere"] * 6), em.inputs[1])
            lien(em.outputs[0], sortie.inputs[0])
            return mat
        rug0, rug1 = r["rugosite"]
        base, grain, relief = rgb(teinte), None, None
        if r["jeu"]:
            image = lit(r["jeu"], "Couleur")
            if r.get("propre"):
                base = image
            else:
                moyenne = (TABLE["jeux"].get(r["jeu"]) or TABLE["peints"][r["jeu"]])["moyenne"]
                relatif = mele(image, rgb([1 / m for m in moyenne]), 1, "MULTIPLY")
                base = mele(base, mele(rgb((1, 1, 1)), relatif, r["force"]), 1, "MULTIPLY")
            gris = nt_new("ShaderNodeRGBToBW")
            lien(image, gris.inputs[0])
            grain = Fil(nt, gris.outputs[0])
            rugueux = separe(lit(r["jeu"], "ORM"))[1] * (rug1 - rug0) + rug0
            relief = [x * 2 - 1 for x in separe(lit(r["jeu"], "Normale"))]
        else:
            rugueux = val((rug0 + rug1) / 2)
        # Une pièce n'a jamais la clarté de sa voisine.
        v = r["variation"]
        clair = hasard * (2 * v) + (1 - v)
        base = mele(base, assemble(clair, clair * .985, clair * .96), 1, "MULTIPLY")
        lieu = nt_new("ShaderNodeNewGeometry")
        x, y, z = separe(lieu.outputs["Position"], "XYZ")
        nx, ny, nz = separe(lieu.outputs["Normal"], "XYZ")
        metal = val(r["metal"])
        if genre == "verre":
            crasse = sale * .6
            base = mele(base, rgb(lineaire(r["sale"])), crasse * .9)
            rugueux = (rugueux + crasse * .25).borne()
            bsdf.inputs["Transmission Weight"].default_value = .92
            bsdf.inputs["IOR"].default_value = 1.2
            bsdf.inputs["Alpha"].default_value = .55
            if r.get("lumiere"):                       # le verre teinté garde la lampe de la pièce, là où le dessin l'a voulu
                lien(rgb(lineaire(r["use"])), bsdf.inputs["Emission Color"])
                branche(arete * r["lumiere"], bsdf.inputs["Emission Strength"])
        elif genre != "cire":
            vieux = TABLE["vieux"][r["vieux"]]
            (rayure, poudre, trace), (coulure, mousse, lichen), (bosse, clarte) = vieux["patine"], vieux["temps"], vieux["grain"]
            # Patine et menu se lisent en mètres, chacun à son échelle, le fil du bois de haut en bas quelle que soit l'image dessous.
            (tu, tv), couche = etendue(nom)
            uv = nt_new("ShaderNodeUVMap")
            u_, v_, _ = separe(uv.outputs[0], "XYZ")
            mx, my = u_ * tu, v_ * -tv
            mx, my = (my * -1, mx) if couche else (mx, my)
            redresse = lambda n: (n[1], n[0] * -1) if couche else n[:2]
            im = nt_new("ShaderNodeTexImage")
            im.image = self.image("patine", "Usure")
            im.image.alpha_mode = "CHANNEL_PACKED"
            lien(assemble(mx / PATINE, my / -PATINE), im.inputs[0])
            *pn, eclat = separe(im.outputs[0])
            tache = Fil(nt, im.outputs[1])
            pn = [c * 2 - 1 for c in pn]
            taille = TABLE["menus"][vieux["menu"]]["taille"]
            *mn, menu = separe(lit(vieux["menu"], "Menu", assemble(mx / taille, my / -taille)))
            mn = [c * 2 - 1 for c in mn]
            pn = redresse(pn)
            if self.lieu == "Mobile":                  # ce qui bouge garde ses taches : elles se lisent dans son propre repère
                x, y, z = separe(nt_new("ShaderNodeTexCoord").outputs["Object"], "XYZ")
            au_mur = nx.abs()._calc("GREATER_THAN", ny.abs())
            s = (y * -au_mur + x * (1 - au_mur)) * 100
            filet = ((s * .31 + (s * .083).sin() * 3 + (z * 1.1 + s * .05).sin() * 1.2).sin() * (s * .137 + (s * .41).sin() * 1.7).sin() * .5 + .5 + (eclat - .5) * .35).borne()
            if self.lieu == "Bati":
                dehors = 1 - x.abs().sous(4.82) * (y - 3.85).abs().sous(3.80)
            else:
                dehors = val(float(self.lieu == "Dehors"))
            q = [c * 2.2222 * s_ + hasard * 7 for c, s_ in ((x, 1), (y, -1), (z, 1))] if self.lieu == "Mobile" else (x / 1.7, y / -1.7, z / 1.7)
            macro = ((q[0] * 2.1 + (q[1] * 1.3 + q[2]).sin() * 1.7).sin() * (q[1] * 1.9 + (q[2] * 1.7 + q[0]).sin() * 1.3).sin()) * .5 + .5
            ray = (pn[0] * pn[0] + pn[1] * pn[1])._calc("SQRT").lisse(.08, .42) * (macro.lisse(.3, .75) * .8 + .2)
            doux = val(0.)
            base = fois(base, macro * (2 * r.get("macro", .06)) + (1 - r.get("macro", .06)))
            peint = "peinture" in r
            if peint:                                  # la peinture part d'abord aux arêtes, selon le masque du relevé
                part = (arete * 1.15 + .06 - separe(lit(r["jeu"], "Masque"))[0] - eclat * .12 - .24).borne() * 8
                base = mele(base, rgb(lineaire(r["peinture"])), part.borne())
            if genre != "feuille":
                doux = arete.sous(sale) * arete + (1 - arete.sous(sale)) * sale                 # usé et sale ensemble : le poli sombre de la main
                doux = doux.lisse(.35, .8) * vieux.get("gras", 1)
                coupe = ((x * 8.3 - y * 7.1 + z * 6.7 + (x * 3.1 + y * 2.7 + z * 4.3 + hasard * 19).sin() * 2).sin() * .5 + .5).lisse(.3, .62) * .6 + .4
                k = (arete * coupe * 1.3 - .3).lisse(eclat - .2, eclat + .2) * (grain * 1.4 + .55).borne() * (1 - doux)
                nu = rgb(lineaire(r["peinture"] if peint else r["use"]))
                if not peint:
                    base = mele(base, nu, k * .8)
                    rugueux = rugueux - k * vieux["poli"]
                base = mele(base, nu, ray * (rayure * .7))
                rugueux = rugueux + ray * (rayure * (-.2 if r["metal"] else .15)) + (tache - .5) * (trace * .22)
                base = fois(base, 1 - tache.lisse(.60, .92) * (trace * .35))
                base, rugueux = mele(base, assemble(1 - doux * .34, 1 - doux * .40, 1 - doux * .46), 1, "MULTIPLY"), rugueux - doux * .34
            else:
                k = val(0.)
            base = fois(base, (menu - .5) * (2 * clarte) + 1)
            fente, flanc = val(0.), val(0.)
            if vieux.get("fente"):                     # de longues fentes au fil du bois, qui s'ouvrent et se referment
                fu, fv = (mx + hasard * 3.7) / .045, my * -1 + hasard * 3.7
                fh = ((fu - fu.reste()) * 12.9898 + hasard * 61.7).sin()._calc("MULTIPLY", 43758.5).reste()
                fh = (fh + 1).reste()
                fy = fv * (fh + 1.1) + fh * 40
                ouvre = ((fy * 3.1 + (fy * 1.7).sin() * 1.3).sin() * .5 + .5).lisse(.58, .95) * (1 - fh.sous(.4)) * vieux["fente"]
                fx = (fu + 1000).reste() - .5 - (fh - .7) * .5 - (fv * 9 + fh * 30).sin() * .10 - (fv * 31 + fh * 9).sin() * .04
                fente = ouvre * (1 - (fx.abs() / ouvre.max(.25)).lisse(.015, .055))
                flanc = fx._calc("SIGN") * fente * (1 - fente) * 3
                base, rugueux = fois(base, 1 - fente * .78), rugueux + fente * .2
            rugueux = rugueux + (.5 - menu) * (.25 * clarte)
            if vieux.get("delave"):                    # le soleil a pâli la crête des plis, pas leur creux
                base = mele(base, rgb(lineaire(r["use"])), ombre.lisse(.72, 1.) * (tache * .6 + eclat * .4).lisse(.25, .8) * vieux["delave"] * .6)
            crasse = (sale * (1 - doux * .8)).max((1 - ombre).borne() * (.5 if genre != "feuille" else .2)) * (eclat * .5 + .75)
            base = mele(base, rgb(lineaire(r["sale"])), crasse * .9)
            rugueux, metal = rugueux + crasse * .25, metal * (1 - crasse).borne()
            if coulure:
                file = dehors * (1 - nz.abs().lisse(.2, .7)) * (filet * .75 + sale * .6 + (1 - ombre) * .2).lisse(.45, .95) * coulure
                base = mele(base, rgb(lineaire(r["sale"])), file * .6)
            if lichen:
                plaque = dehors * (eclat * .75 + tache * .25).lisse(.84, .88) * macro.lisse(.35, .7) * lichen
                base, rugueux = mele(base, rgb(lineaire(LICHEN)), plaque * .7), rugueux + plaque * .2
            vert = val(0.)
            if mousse:
                vert = dehors * (eclat * .36 + tache * .2 + macro * .18 + (1 - ombre) * .6 + nz.borne() * .12 + sale * .34).lisse(.62, .96) * mousse
                base, rugueux = mele(base, mele(rgb(lineaire(MOUSSE[0])), rgb(lineaire(MOUSSE[1])), eclat * ombre), vert.borne()), rugueux + vert * .4
            if poudre:
                gris = (1 - dehors) * nz.lisse(.55, .95) * (tache * .7 + (1 - ombre) * .9).lisse(.35, .9) * (1 - k * .8) * poudre
                base, rugueux = mele(base, rgb(lineaire(POUSSIERE)), gris * .5), rugueux + gris * .5
            plat = val(1.)
            if r.get("flaque"):                        # l'eau qui reste sur les planches, entre deux pluies
                eau = dehors * (((x * 1.9 + (y * 2.3).sin()).sin() * (y * 2.9 + (x * 1.3).sin() * 2).sin()) * .5 + eclat * .22).lisse(.18, .30) * nz.lisse(.9, .985) * r["flaque"]
                base, rugueux, plat = fois(base, 1 - eau * .5), rugueux * (1 - eau) + eau * .045, 1 - eau * .9
            if r.get("mouille"):                       # et le film d'eau de la dernière averse
                film = dehors * (nz.lisse(.05, .6) * .65 + .35) * r["mouille"]
                base, rugueux, plat = fois(base, 1 - film * .48), rugueux * (1 - film * .85) + film * .07, plat * (1 - film * nz.lisse(.7, .97) * .8)
            mn = redresse([mn[0] + flanc, mn[1]])
            force = val(r["relief"]) * (1 - vert * .6).borne() * plat * (1 - doux * .6)
            coup, pore = (vert * .5 + rayure) * plat, (vert * 1.2 + bosse) * plat * (1 - doux * .6)
            nm = nt_new("ShaderNodeNormalMap")
            ou = assemble((relief[0] * force + pn[0] * coup + mn[0] * pore) * .5 + .5, (relief[1] * force + pn[1] * coup + mn[1] * pore) * -.5 + .5, relief[2] * .5 + .5)
            lien(ou, nm.inputs[1]), lien(nm.outputs[0], bsdf.inputs["Normal"])
            rugueux = rugueux.borne().max(.04)
        else:
            base = mele(base, rgb(lineaire(r["sale"])), sale.max((1 - ombre).borne() * .5) * .9)
        lien(base, bsdf.inputs["Base Color"])
        branche(rugueux, bsdf.inputs["Roughness"]), branche(metal, bsdf.inputs["Metallic"])
        bsdf.inputs["Specular IOR Level"].default_value = r.get("reflet", TABLE["vieux"].get(r.get("vieux"), {}).get("reflet", .5))
        if genre in ("feuille", "etoffe", "cire"):
            mix, tr = nt_new("ShaderNodeMixShader"), nt_new("ShaderNodeBsdfTranslucent")
            mix.inputs[0].default_value = {"feuille": .34, "etoffe": .5 * r.get("lueur", .28), "cire": .3}[genre]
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
