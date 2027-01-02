# SPDX-License-Identifier: GPL-3.0-or-later
"""Le diamant d'AELYRA : taillé plan par plan comme une vraie pierre, puis rendu par Cycles.

    python tools/diamonds/art/diamant.py --sortie DOSSIER                      # les deux icônes, puis l'image des deux pierres
    python tools/diamonds/art/diamant.py --sortie DOSSIER --seule gagne --taille 200 --rayons 32      # un essai rapide

Une parole tenue durcit : le diamant gagné garde en son cœur un anneau d'ambre qui ne se
referme pas, la parole figée. Le diamant acheté a la même taille et le même prix, mais il est vide.

Sept côtés, des marches comme des strates dont l'une s'interrompt, une pointe qui n'est pas au
centre, et une face laissée brute : aucune taille de joaillerie connue n'est copiée.
Provenance : création originale, procédurale, sans ressource tierce. Dépendances : bpy 5.x, Pillow.
"""
import argparse
from math import cos, radians, sin, tan
from pathlib import Path
import random
import sys

import bpy                                 # en premier : c'est lui qui apporte bmesh et mathutils
import bmesh
from mathutils import Euler, Vector

COTES = (-94, -41, 9, 58, 112, 163, 213)           # sept côtés inégaux, en degrés ; le premier fait face
ROMPUE = 2                                         # côté où les marches s'interrompent
BRUTE = 6                                          # côté laissé brut, tel que la pierre est née
POINTE = Vector((.09, -.05))                       # la pointe n'est pas au centre
MARCHES = ((1.0, 50), (.865, 39), (.71, 27))       # rayon où commence la marche, et sa pente
TABLE = .50                                        # rayon de la table


def plan(azimut, pente, rayon, hauteur, bas=False):
    """Un coup de meule : facette de cette pente, qui passe par ce rayon à cette hauteur."""
    a, p = radians(azimut), radians(pente)
    n = Vector((sin(p) * cos(a), sin(p) * sin(a), -cos(p) if bas else cos(p)))
    return Vector((rayon * cos(a), rayon * sin(a), hauteur)), n


def milieux():
    for i, a in enumerate(COTES):
        b = COTES[(i + 1) % len(COTES)] + (360 if i == len(COTES) - 1 else 0)
        yield (a + b) / 2, (b - a) / 2


def coups():
    """Tous les plans, du rondiste à la table, puis la culasse."""
    for a in COTES:                                # rondiste
        yield plan(a, 90, 1.0, 0)
    for a, demi in milieux():
        yield plan(a, 90, 1.0 / cos(radians(demi)) * .955, 0)
    for i, a in enumerate(COTES):                  # couronne : des marches, comme des strates
        z = .035
        for k, (rayon, pente) in enumerate(MARCHES):
            if i != ROMPUE or k == 0:
                yield plan(a, pente if i != ROMPUE else 41, rayon, z)
            suivant = MARCHES[k + 1][0] if k + 1 < len(MARCHES) else TABLE
            z += (rayon - suivant) * tan(radians(pente))
    for a, demi in milieux():                      # coins abattus
        yield plan(a, 43, 1.0 / cos(radians(demi)) * .94, .05)
    yield Vector((0, 0, z)), Vector((.035, -.02, 1))
    for i, a in enumerate(COTES):                  # culasse : sept grandes facettes et quatorze petites, décalées vers la pointe
        for ecart, pente, rayon in ((0, 50, 1.0), (-13, 53, 1.012), (13, 53, 1.012)):
            co, n = plan(a + ecart, pente, rayon, -.035, bas=True)
            yield co + Vector((*POINTE, 0)) * .9 * (1 if n.dot(Vector((*POINTE, 0))) > 0 else .55), n


def pierre(nom, graine=7):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=6)
    for co, n in coups():
        tout = bm.verts[:] + bm.edges[:] + bm.faces[:]
        coupe = bmesh.ops.bisect_plane(bm, geom=tout, plane_co=co, plane_no=n, clear_outer=True, dist=1e-5)["geom_cut"]
        aretes = [x for x in coupe if isinstance(x, bmesh.types.BMEdge)]
        if len(aretes) > 2:
            bmesh.ops.contextual_create(bm, geom=aretes)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=2e-3)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=2e-3)
    # La face brute : le côté du rondiste qui regarde vers BRUTE, un peu rentré, criblé de petites marches de croissance.
    co, n = plan(COTES[BRUTE] + 8, 74, .93, .0, bas=True)
    coupe = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=co, plane_no=n, clear_outer=True, dist=1e-5)["geom_cut"]
    face = bmesh.ops.contextual_create(bm, geom=[x for x in coupe if isinstance(x, bmesh.types.BMEdge)])["faces"]
    for f in bm.faces:
        f.material_index = int(f in face)
        f.smooth = False
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(nom)
    bm.to_mesh(me)
    bm.free()
    return me


def arbre(nom):
    m = bpy.data.materials.new(nom)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    return m, m.node_tree.nodes, m.node_tree.links


def degrade(n, arrets):
    """Un dégradé : (position, couleur) à chaque arrêt."""
    noeud = n.new("ShaderNodeValToRGB")
    r = noeud.color_ramp
    while len(r.elements) < len(arrets):
        r.elements.new(.5)
    for e, (at, v) in zip(r.elements, arrets):
        e.position, e.color = at, (*v, 1)
    return noeud


def matiere_diamant(gagne, brut=False):
    """Un diamant sépare les couleurs : trois verres, un par couleur, d'indices voisins. Leur somme reste blanche.

    `gagne` : l'ambre monte de la pointe, comme un thé qui infuse. `brut` : la face que personne n'a polie."""
    m, n, l = arbre("brut" if brut else "poli")
    teinte = None
    if gagne:
        ou, xyz, rampe, part = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeValToRGB"), n.new("ShaderNodeSeparateColor")
        place = n.new("ShaderNodeMapRange")
        place.inputs["From Min"].default_value, place.inputs["From Max"].default_value = -1.15, .30
        for e, (at, v) in zip((rampe.color_ramp.elements[0], rampe.color_ramp.elements.new(.45), rampe.color_ramp.elements[-1]), ((0, (1, .60, .22)), (.45, (1, .86, .62)), (1, (1, 1, 1)))):
            e.position, e.color = at, (*v, 1)
        l.new(ou.outputs["Object"], xyz.inputs[0])
        l.new(xyz.outputs["Z"], place.inputs["Value"])
        l.new(place.outputs["Result"], rampe.inputs["Fac"])
        l.new(rampe.outputs["Color"], part.inputs["Color"])
        teinte = part
    somme = None
    for canal, indice in (("Red", 2.37), ("Green", 2.417), ("Blue", 2.48)):
        g, c = n.new("ShaderNodeBsdfGlass"), n.new("ShaderNodeCombineColor")
        for autre in ("Red", "Green", "Blue"):
            c.inputs[autre].default_value = float(autre == canal)
        if teinte:
            l.new(teinte.outputs[canal], c.inputs[canal])
        l.new(c.outputs["Color"], g.inputs["Color"])
        g.inputs["IOR"].default_value, g.inputs["Roughness"].default_value = indice, .22 if brut else 0
        if brut:                                   # petites marches de croissance, en triangles
            v, b = n.new("ShaderNodeTexVoronoi"), n.new("ShaderNodeBump")
            v.distance, v.inputs["Scale"].default_value = "MINKOWSKI", 15
            v.inputs["Exponent"].default_value = .8
            b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = .55, .05
            l.new(v.outputs["Distance"], b.inputs["Height"])
            l.new(b.outputs["Normal"], g.inputs["Normal"])
        if somme is None:
            somme = g
        else:
            a = n.new("ShaderNodeAddShader")
            l.new(somme.outputs[0], a.inputs[0])
            l.new(g.outputs[0], a.inputs[1])
            somme = a
    l.new(somme.outputs[0], n.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def matiere_lueur(nom, couleur, force, doux=False):
    """De la lumière. `doux` : plus vive au centre qu'aux bords, comme un vrai écran tendu devant une lampe ; une facette qui la reflète n'est alors jamais un aplat."""
    m, n, l = arbre(nom)
    e = n.new("ShaderNodeEmission")
    e.inputs["Color"].default_value, e.inputs["Strength"].default_value = (*couleur, 1), force
    if doux:
        ou, centre, loin, tombe = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeVectorMath"), n.new("ShaderNodeVectorMath"), n.new("ShaderNodeMapRange")
        centre.operation, centre.inputs[1].default_value, loin.operation = "SUBTRACT", (.5, .5, 0), "LENGTH"
        tombe.interpolation_type = "SMOOTHSTEP"
        tombe.inputs["From Min"].default_value, tombe.inputs["From Max"].default_value = 0, .62
        tombe.inputs["To Min"].default_value, tombe.inputs["To Max"].default_value = 1.7 * force, .12 * force
        l.new(ou.outputs["Generated"], centre.inputs[0])
        l.new(centre.outputs[0], loin.inputs[0])
        l.new(loin.outputs["Value"], tombe.inputs["Value"])
        l.new(tombe.outputs["Result"], e.inputs["Strength"])
    l.new(e.outputs[0], n.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def matiere_ambre(force):
    """Un fil d'or roux, qui luit un peu de lui-même : il brille comme un métal là où il reflète, et garde sa couleur dans l'ombre."""
    m, n, l = arbre("ambre")
    p = n.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value, p.inputs["Metallic"].default_value, p.inputs["Roughness"].default_value = (1, .47, .10, 1), 1, .22
    p.inputs["Emission Color"].default_value, p.inputs["Emission Strength"].default_value = (1, .22, .012, 1), force
    l.new(p.outputs[0], n.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def matiere_seve(force):
    """Une goutte d'ambre. Aucune lumière ne l'atteint au fond de la pierre : son modelé est donc peint, cœur de miel, bord presque brun, et un seul éclat."""
    m, n, l = arbre("sève")
    bord, ou, vers, eclat, teinte, e = (n.new("ShaderNode" + x) for x in ("LayerWeight", "NewGeometry", "VectorMath", "MapRange", "Mix", "Emission"))
    miel = degrade(n, ((0, (1, .44, .07)), (.32, (.95, .27, .02)), (.66, (.46, .085, .004)), (1, (.14, .020, .002))))
    bord.inputs["Blend"].default_value = .5
    vers.operation, vers.inputs[1].default_value = "DOT_PRODUCT", Vector((-.45, -.62, .64)).normalized()
    eclat.interpolation_type = "SMOOTHSTEP"
    eclat.inputs["From Min"].default_value, eclat.inputs["From Max"].default_value = .93, .985
    teinte.data_type, teinte.inputs["B"].default_value = "RGBA", (1.9, 1.5, .95, 1)
    l.new(bord.outputs["Facing"], miel.inputs["Fac"])
    l.new(ou.outputs["Normal"], vers.inputs[0])
    l.new(vers.outputs["Value"], eclat.inputs["Value"])
    l.new(eclat.outputs["Result"], teinte.inputs["Factor"])
    l.new(miel.outputs["Color"], teinte.inputs["A"])
    l.new(teinte.outputs["Result"], e.inputs["Color"])
    e.inputs["Strength"].default_value = force
    l.new(e.outputs[0], n.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def parole(parent, force=.45, goutte=.8):
    """La parole figée : deux anneaux d'ambre qui ne se referment pas, et dont le fil tremble comme une voix.

    Ils sont près de la pointe : là, une seule goutte de couleur se reflète dans toutes les facettes et teinte la pierre entière."""
    c = bpy.data.curves.new("parole", "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.resolution_u = "3D", .024, 4, 8
    for rayon, debut, fin, z in ((.31, 20, 300, -.40), (.17, 200, 455, -.66)):
        s = c.splines.new("NURBS")
        pas = int((fin - debut) / 9)
        s.points.add(pas)
        for k in range(pas + 1):
            a = radians(debut + (fin - debut) * k / pas)
            r = rayon * (1 + .06 * sin(4 * a))
            s.points[k].co = (r * cos(a) + POINTE.x * .7, r * sin(a) + POINTE.y * .7, z + .03 * sin(3 * a + rayon * 9), 1)
            s.points[k].radius = .25 + .75 * sin(3.14159 * k / pas)       # le fil s'effile aux deux bouts
        s.use_endpoint_u, s.order_u = True, 4
    o = bpy.data.objects.new("parole", c)
    c.materials.append(matiere_ambre(force))
    bpy.context.collection.objects.link(o)
    o.parent = parent
    bm, me = bmesh.new(), bpy.data.meshes.new("goutte")
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=.085)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = True
    me.materials.append(matiere_seve(goutte))
    g = bpy.data.objects.new("goutte", me)
    g.location, g.scale, g.parent = (POINTE.x * .95, POINTE.y * .95, -.93), (1, 1, 1.5), parent
    bpy.context.collection.objects.link(g)
    return o


def diamant(gagne, place=(0, 0, 0), tourne=(0, 0, 0), echelle=1.0):
    me = pierre("diamant gagné" if gagne else "diamant acheté")
    o = bpy.data.objects.new(me.name, me)
    me.materials.append(matiere_diamant(gagne))
    me.materials.append(matiere_diamant(gagne, brut=True))
    bpy.context.collection.objects.link(o)
    o.location, o.rotation_euler, o.scale = place, Euler(map(radians, tourne)), (echelle,) * 3
    if gagne:
        parole(o)
    return o


def ecran(place, vers, taille, couleur, force):
    """Un écran de lumière que la pierre reflète, et que l'on ne voit pas."""
    me = bpy.data.meshes.new("écran")
    w, h = taille[0] / 2, taille[1] / 2
    me.from_pydata([(-w, -h, 0), (w, -h, 0), (w, h, 0), (-w, h, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(matiere_lueur("écran", couleur, force, doux=True))
    o = bpy.data.objects.new("écran", me)
    o.location = place
    o.rotation_euler = (Vector(vers) - Vector(place)).to_track_quat("-Z", "Y").to_euler()
    o.visible_camera = False
    bpy.context.collection.objects.link(o)
    return o


def studio(force=1.0):
    """Des écrans clairs et du noir entre eux : sans noir à refléter, un diamant ressemble à du verre."""
    blanc, froid, chaud, sauge = (1, .97, .92), (.55, .66, 1), (1, .62, .28), (.62, .9, .74)
    for place, taille, couleur, f in (((0, -1.5, 6), (3.2, 2.2), blanc, 9), ((-5, -3.5, 2.6), (1.1, 4.5), froid, 11), ((5, -2.5, 1.6), (.9, 4.5), chaud, 12), ((-2.5, 5, 3.2), (4, 1.1), blanc, 8), ((3.5, 4, 4.5), (1.1, 2.4), sauge, 7),
                                      ((1.5, -6.5, 3.6), (1.3, 1.3), blanc, 16), ((-1.4, -6, -2.2), (2.4, .5), froid, 4), ((2.6, -4.5, -3), (1.6, .6), chaud, 5)):
        ecran(place, (0, 0, 0), taille, couleur, f * force)
    monde()


def monde(force=1.0, nuit=None):
    """Ce que la pierre voit tout autour d'elle : une mosaïque de panneaux clairs et noirs, pour que deux facettes voisines ne montrent jamais la même chose.

    `nuit` : la couleur que voit l'œil à la place, quand le fond n'est pas transparent. La mosaïque n'existe que dans les reflets."""
    m = bpy.data.worlds.new("atelier")
    bpy.context.scene.world = m
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    fond, ou, cases, part = n["Background"], n.new("ShaderNodeTexCoord"), n.new("ShaderNodeTexVoronoi"), n.new("ShaderNodeSeparateColor")
    cases.inputs["Scale"].default_value = 2.6
    clair, teinte, mixe = n.new("ShaderNodeValToRGB"), n.new("ShaderNodeValToRGB"), n.new("ShaderNodeMix")
    for rampe, stops in ((clair, ((0, .02), (.27, .30), (.54, 1.05), (.80, 4.2))), (teinte, ((0, (.60, .72, 1)), (.30, (1, .98, .95)), (.72, (1, .80, .55)), (.90, (.72, .93, .80))))):
        r = rampe.color_ramp
        r.interpolation = "CONSTANT"
        while len(r.elements) < len(stops):
            r.elements.new(.5)
        for e, (at, v) in zip(r.elements, stops):
            e.position, e.color = at, (v, v, v, 1) if type(v) in (int, float) else (*v, 1)
    l.new(ou.outputs["Generated"], cases.inputs["Vector"])
    l.new(cases.outputs["Color"], part.inputs["Color"])
    l.new(part.outputs["Red"], clair.inputs["Fac"])
    l.new(part.outputs["Green"], teinte.inputs["Fac"])
    mixe.data_type, mixe.blend_type, mixe.inputs["Factor"].default_value = "RGBA", "MULTIPLY", 1
    l.new(clair.outputs["Color"], mixe.inputs["A"])
    l.new(teinte.outputs["Color"], mixe.inputs["B"])
    l.new(mixe.outputs["Result"], fond.inputs["Color"])
    doux = n.new("ShaderNodeMapRange")             # chaque panneau est plus vif en son centre, comme une vraie boîte à lumière
    doux.inputs["From Min"].default_value, doux.inputs["From Max"].default_value = 0, .55
    doux.inputs["To Min"].default_value, doux.inputs["To Max"].default_value = 1.35 * force, .35 * force
    l.new(cases.outputs["Distance"], doux.inputs["Value"])
    l.new(doux.outputs["Result"], fond.inputs["Strength"])
    if nuit:
        oeil, noir, choix = n.new("ShaderNodeLightPath"), n.new("ShaderNodeBackground"), n.new("ShaderNodeMixShader")
        noir.inputs["Color"].default_value = (*nuit, 1)
        l.new(oeil.outputs["Is Camera Ray"], choix.inputs[0])
        l.new(fond.outputs[0], choix.inputs[1])
        l.new(noir.outputs[0], choix.inputs[2])
        l.new(choix.outputs[0], n["World Output"].inputs["Surface"])


def camera(place, vers, focale=85, net=None, ouverture=4, decale=(0, 0)):
    c = bpy.data.cameras.new("œil")
    c.lens, (c.shift_x, c.shift_y) = focale, decale
    o = bpy.data.objects.new("œil", c)
    o.location = place
    o.rotation_euler = (Vector(vers) - Vector(place)).to_track_quat("-Z", "Y").to_euler()
    if net is not None:
        c.dof.use_dof, c.dof.focus_distance, c.dof.aperture_fstop = True, (Vector(net) - Vector(place)).length, ouverture
    bpy.context.collection.objects.link(o)
    bpy.context.scene.camera = o


def matiere_pierre():
    """La table du lapidaire : une ardoise en strates, polie par les années, que traversent quelques fils d'ambre."""
    m, n, l = arbre("strates")
    ou, tord, place, ondes, fines, grain, fil, ecart, p, relief = (n.new("ShaderNode" + x) for x in ("TexCoord", "TexNoise", "VectorMath", "TexWave", "TexWave", "TexNoise", "TexNoise", "Math", "BsdfPrincipled", "Bump"))
    tord.inputs["Scale"].default_value, tord.inputs["Detail"].default_value = .42, 6
    place.operation, place.inputs[1].default_value = "MULTIPLY_ADD", (1.9, 1.9, 1.9)
    for o, echelle, torsion in ((ondes, .34, 3.0), (fines, 1.9, 1.6)):
        o.bands_direction, o.inputs["Scale"].default_value, o.inputs["Distortion"].default_value, o.inputs["Detail"].default_value = "DIAGONAL", echelle, torsion, 8
    grain.inputs["Scale"].default_value, grain.inputs["Detail"].default_value = 42, 9
    fil.inputs["Scale"].default_value, fil.inputs["Detail"].default_value, fil.inputs["Roughness"].default_value = .30, 7, .46
    teinte = degrade(n, ((0, (.018, .026, .046)), (.30, (.052, .070, .112)), (.46, (.025, .035, .064)), (.63, (.092, .112, .152)), (.80, (.032, .044, .080)), (1, (.064, .082, .124))))
    lits = degrade(n, ((0, (.55, .55, .55)), (.42, (1, 1, 1)), (.58, (.72, .72, .72)), (1, (1.25, 1.25, 1.25))))
    veine = degrade(n, ((0, (1, 1, 1)), (.0035, (.75, .75, .75)), (.0085, (0, 0, 0))))
    couches, mixe = n.new("ShaderNodeMix"), n.new("ShaderNodeMix")
    couches.data_type, couches.blend_type, couches.inputs["Factor"].default_value, mixe.data_type = "RGBA", "MULTIPLY", 1, "RGBA"
    mixe.inputs["B"].default_value = (.50, .20, .035, 1)
    l.new(ou.outputs["Object"], tord.inputs["Vector"])
    l.new(tord.outputs["Color"], place.inputs[0])
    l.new(ou.outputs["Object"], place.inputs[2])
    for o in (ondes, fines, fil):
        l.new(place.outputs[0], o.inputs["Vector"])
    l.new(ou.outputs["Object"], grain.inputs["Vector"])
    ecart.operation, ecart.inputs[1].default_value, loin = "SUBTRACT", .5, n.new("ShaderNodeMath")
    loin.operation = "ABSOLUTE"
    l.new(fil.outputs["Fac"], ecart.inputs[0])     # un fil d'ambre passe là où le bruit vaut exactement la moitié
    l.new(ecart.outputs[0], loin.inputs[0])
    l.new(loin.outputs[0], veine.inputs["Fac"])
    l.new(ondes.outputs["Fac"], teinte.inputs["Fac"])
    l.new(fines.outputs["Fac"], lits.inputs["Fac"])
    l.new(teinte.outputs["Color"], couches.inputs["A"])
    l.new(lits.outputs["Color"], couches.inputs["B"])
    l.new(couches.outputs["Result"], mixe.inputs["A"])
    l.new(veine.outputs["Color"], mixe.inputs["Factor"])
    l.new(mixe.outputs["Result"], p.inputs["Base Color"])
    rugueux = n.new("ShaderNodeMapRange")
    rugueux.inputs["To Min"].default_value, rugueux.inputs["To Max"].default_value = .10, .38
    l.new(grain.outputs["Fac"], rugueux.inputs["Value"])
    l.new(rugueux.outputs["Result"], p.inputs["Roughness"])
    relief.inputs["Strength"].default_value, relief.inputs["Distance"].default_value = .16, .02
    l.new(grain.outputs["Fac"], relief.inputs["Height"])
    l.new(relief.outputs["Normal"], p.inputs["Normal"])
    l.new(p.outputs[0], n.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def matiere_laiton():
    m, n, l = arbre("laiton")
    p, g, r = n.new("ShaderNodeBsdfPrincipled"), n.new("ShaderNodeTexNoise"), n.new("ShaderNodeMapRange")
    p.inputs["Base Color"].default_value, p.inputs["Metallic"].default_value = (.78, .49, .17, 1), 1
    g.inputs["Scale"].default_value, g.inputs["Detail"].default_value = 9, 7
    r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = .14, .44
    l.new(g.outputs["Fac"], r.inputs["Value"])
    l.new(r.outputs["Result"], p.inputs["Roughness"])
    l.new(p.outputs[0], n.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def courbe(nom, lignes, epaisseur, matiere, fermes=False):
    c = bpy.data.curves.new(nom, "CURVE")
    c.dimensions, c.bevel_depth, c.bevel_resolution, c.resolution_u, c.use_fill_caps = "3D", epaisseur, 6, 10, True
    for ligne in lignes:
        s = c.splines.new("NURBS")
        s.points.add(len(ligne) - 1)
        for p, co in zip(s.points, ligne):
            p.co = (*co, 1)
        s.use_endpoint_u, s.order_u, s.use_cyclic_u = not fermes, 4, fermes
    c.materials.append(matiere)
    o = bpy.data.objects.new(nom, c)
    bpy.context.collection.objects.link(o)
    return o


def griffe(centre, rayon, hauteur, debut, fin):
    """Le support : un anneau de laiton qui ne se referme pas, sur trois pieds inégaux. Le même signe que la parole."""
    lignes = [[(centre[0] + rayon * cos(radians(a)), centre[1] + rayon * sin(radians(a)), hauteur) for a in range(debut, fin + 1, 8)]]
    for a in (debut + 14, (debut + fin) // 2 + 9, fin - 20):
        x, y = cos(radians(a)), sin(radians(a))
        lignes.append([(centre[0] + r * x, centre[1] + r * y, z) for r, z in ((rayon, hauteur), (rayon * 1.05, hauteur * .8), (rayon * 1.16, hauteur * .4), (rayon * 1.34, .03))])
    return courbe("support", lignes, .034, matiere_laiton())


def piece(nom, remplir, matiere, place=(0, 0, 0), tourne=(0, 0, 0)):
    """Un maillage de plus dans la scène ; `remplir` reçoit le bmesh vide."""
    bm, me = bmesh.new(), bpy.data.meshes.new(nom)
    remplir(bm)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(matiere)
    o = bpy.data.objects.new(nom, me)
    o.location, o.rotation_euler = place, tourne
    bpy.context.collection.objects.link(o)
    return o


def matiere_meule():
    """Une meule qui a servi : du grès rayé en cercles, plus sombre là où l'eau coule."""
    m, n, l = arbre("meule")
    ou, rond, grain, p, relief = (n.new("ShaderNode" + x) for x in ("TexCoord", "TexWave", "TexNoise", "BsdfPrincipled", "Bump"))
    rond.wave_type, rond.rings_direction = "RINGS", "Z"
    rond.inputs["Scale"].default_value, rond.inputs["Distortion"].default_value, rond.inputs["Detail"].default_value = 5, .7, 6
    grain.inputs["Scale"].default_value, grain.inputs["Detail"].default_value = 11, 9
    teinte = degrade(n, ((.25, (.055, .048, .042)), (.55, (.150, .128, .104)), (.80, (.235, .205, .168))))
    for noeud in (rond, grain):
        l.new(ou.outputs["Object"], noeud.inputs["Vector"])
    l.new(grain.outputs["Fac"], teinte.inputs["Fac"])
    l.new(teinte.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = .72
    relief.inputs["Strength"].default_value, relief.inputs["Distance"].default_value = .5, .03
    l.new(rond.outputs["Fac"], relief.inputs["Height"])
    l.new(relief.outputs["Normal"], p.inputs["Normal"])
    l.new(p.outputs[0], n.new("ShaderNodeOutputMaterial").inputs["Surface"])
    return m


def scene(chemin, largeur, rayons):
    """Les deux pierres sur la table du lapidaire : debout, celle qu'une parole a fait naître ; couchée, celle qui s'achète."""
    vide()
    hasard = random.Random(11)

    def boite(*taille):
        def remplir(bm):
            bmesh.ops.create_cube(bm, size=1)
            bmesh.ops.scale(bm, vec=taille, verts=bm.verts[:])
        return remplir

    def rouleau(rayon, epais, biseau):
        def remplir(bm):
            bmesh.ops.create_cone(bm, cap_ends=True, segments=128, radius1=rayon, radius2=rayon, depth=epais)
            bords = [e for e in bm.edges if len(e.link_faces) == 2 and any(len(f.verts) > 4 for f in e.link_faces)]
            bmesh.ops.bevel(bm, geom=bords, offset=biseau, segments=4, profile=.6, affect="EDGES")
            for f in bm.faces:
                f.smooth = len(f.verts) == 4
        return remplir

    piece("table", boite(40, 26, 1), matiere_pierre(), (0, 7, -.5))
    diamant(True, (-.95, .15, 1.215), (3, -5, 8))
    griffe((-.87, .10), .70, .745, 205, 505)
    diamant(False, (1.62, .55, .70), (0, 46, -28), .80)
    # Derrière, la meule du lapidaire et son axe de laiton ; elle est posée, personne ne travaille.
    laiton = matiere_laiton()
    piece("meule", rouleau(1.55, .5, .05), matiere_meule(), (4.9, 7.4, 1.54), (radians(90), 0, radians(-30)))
    piece("axe", rouleau(.16, 1.4, .03), laiton, (4.9, 7.4, 1.54), (radians(90), 0, radians(-30)))
    # Sa lanterne : un verre ambré dans une cage de laiton. C'est elle qui éclaire la meule et le dos des pierres.
    for rayon, epais, z, m in ((.27, .78, .62, matiere_lueur("flamme", (1, .34, .06), 2.2)), (.37, .09, .14, laiton), (.37, .09, 1.10, laiton), (.20, .16, 1.22, laiton)):
        piece("lanterne posée", rouleau(rayon, epais, .02), m, (2.95, 6.6, z))
    for k in range(5):
        a = radians(72 * k + 20)
        piece("montant", rouleau(.022, 1, .004), laiton, (2.95 + .34 * cos(a), 6.6 + .34 * sin(a), .62))
    for k in range(90):                            # poussière et éclats de taille, autour des pierres
        r, a = hasard.uniform(.9, 4.6), hasard.uniform(0, 6.283)

        def eclat(bm):
            bmesh.ops.create_cube(bm, size=hasard.choice((.015, .02, .03, .05, .07)))
            for v in bm.verts:
                v.co *= hasard.uniform(.35, 1.3)
        piece("éclat", eclat, bpy.data.materials["poli"], (r * cos(a) + .2, r * sin(a) * .8, .012), [hasard.uniform(0, 3) for _ in range(3)])
    for y, x0, z0, x1, z1, combien in ((26, -.36, .020, .04, .010, 11), (34, -.16, .012, .36, .019, 13), (47, -.34, -.016, -.02, -.006, 9), (60, -.06, -.020, .30, -.010, 11)):
        for k in range(combien):                   # au loin, les guirlandes de lanternes de Vesperine
            t = (k + hasard.uniform(-.16, .16)) / (combien - 1)
            couleur, force = hasard.choice((((1, .36, .08), 11), ((1, .44, .14), 8), ((1, .40, .10), 5), ((1, .36, .08), 9), ((.30, .45, 1), 3.5), ((.42, .80, .55), 3)))
            piece("lanterne", lambda bm: bmesh.ops.create_icosphere(bm, subdivisions=2, radius=.0042 * y * hasard.uniform(.7, 1.3)), matiere_lueur("lanterne", couleur, force * hasard.uniform(.45, 1.3)),
                  ((x0 + (x1 - x0) * t) * y, y, (z0 + (z1 - z0) * t - .07 * t * (1 - t)) * (y + 8.6) + 2.35))
    for place, taille, couleur, f in (((-6.5, 4.5, 4.2), (1.6, 3.2), (1, .58, .24), 24), ((6.5, 6.0, 5.0), (1.6, 4.2), (.48, .62, 1), 17), ((-1.5, 2.0, 8.0), (2.4, 1.6), (1, .93, .84), 10),
                                      ((-4.5, -6.5, 3.4), (1.0, 2.6), (.60, .70, 1), 7), ((3.2, -6.0, 2.2), (.8, 2.0), (1, .66, .34), 6),
                                      ((-3.4, 5.4, 4.6), (.55, .55), (1, .90, .76), 260), ((2.9, 6.2, 4.4), (.5, .5), (.86, .92, 1), 200)):      # les deux derniers, petits et vifs : ce sont eux qui font courir des couleurs sur la table
        ecran(place, (.2, .2, .8), taille, couleur, f)
    ecran((2.5, 4.9, 1.9), (4.9, 7.2, 1.5), (.5, .9), (1, .50, .18), 30)      # la lueur de la lanterne sur la meule
    monde(.17, nuit=(.0035, .0045, .010))
    camera((.35, -8.6, 2.35), (.30, 0, 1.02), 62, net=(-.95, -.62, 1.1), ouverture=.42)
    rendre(chemin, largeur, largeur * 10 // 16, rayons, False, .45)


def rendre(chemin, largeur, hauteur, rayons, transparent, pose=0.0):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device, s.cycles.samples, s.cycles.use_denoising, s.cycles.seed = "CPU", rayons, True, 1
    s.cycles.use_adaptive_sampling, s.cycles.adaptive_threshold = True, .01
    s.cycles.max_bounces = s.cycles.transmission_bounces = s.cycles.glossy_bounces = 28
    s.cycles.caustics_reflective = s.cycles.caustics_refractive = True
    s.cycles.blur_glossy, s.cycles.sample_clamp_indirect = .2, 12 if transparent else 60
    s.render.film_transparent = transparent
    s.view_settings.view_transform, s.view_settings.look, s.view_settings.exposure = "AgX", "AgX - Medium High Contrast", pose
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = largeur, hauteur, 100
    s.render.image_settings.file_format, s.render.image_settings.color_mode, s.render.image_settings.color_depth = "PNG", "RGBA" if transparent else "RGB", "16"
    s.render.filepath = str(chemin)
    bpy.ops.render.render(write_still=True)


def vide():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def icone(gagne, chemin, taille, rayons):
    vide()
    diamant(gagne, tourne=(4, -13, 0))
    studio()
    camera((0, -9.4, 1.9), (-.03, 0, -.33), 153, decale=(.0214, .0219))      # la pierre remplit l'image
    rendre(chemin, taille, taille, rayons, True)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--sortie", type=Path, required=True)
    a.add_argument("--seule", choices=("gagne", "achete", "scene"))
    a.add_argument("--taille", type=int, default=1024)
    a.add_argument("--rayons", type=int, default=400)
    a = a.parse_args(sys.argv[1:])
    a.sortie.mkdir(parents=True, exist_ok=True)
    for nom in ("gagne", "achete"):
        if a.seule in (None, nom):
            icone(nom == "gagne", a.sortie / ("diamant_%s.png" % nom), a.taille, a.rayons)
    if a.seule in (None, "scene"):
        scene(a.sortie / "diamants.png", a.taille, a.rayons)
