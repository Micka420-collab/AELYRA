"""Importe un envoi de décors dans Unreal 5.9, puis, sur demande, échange les anciens objets de la carte ouverte.

À lancer dans l'éditeur, hors jeu, avec le dossier d'un envoi (celui qui contient manifeste.json) :

    py "C:/chemin/importe_decors.py" "C:/chemin/envoi-1"                 importe tout, vérifie, enregistre les assets
    py "C:/chemin/importe_decors.py" "C:/chemin/envoi-1" --objet treuil  un seul objet et ses matières
    py "C:/chemin/importe_decors.py" "C:/chemin/envoi-1" --poser         échange et ajoute les objets de plan.json
    py "C:/chemin/importe_decors.py" "C:/chemin/envoi-1" --poser --avec treuils    aussi ceux qui attendaient le départ des anciens treuils
    py "C:/chemin/importe_decors.py" "C:/chemin/envoi-1" --retirer       remet la carte comme avant --poser

Tout est créé sous /Game/Orea/Decors, rien d'autre n'est enregistré : --poser et --retirer changent la carte ouverte mais
ne la sauvegardent jamais. Une vérification ratée arrête tout avant l'enregistrement. Relancer le script met à jour ses
propres assets sans casser les références. Bilan : Saved/Decors/import.json.

Structure, contrôle des empreintes et réglages d'import repris de tools/personnages/unreal/importe_garde.py, collisions et
niveaux de détail de tools/orea_01/editor/maree.py.
"""
import hashlib
import json
import os
import struct
import sys

import unreal as u

RACINE = "/Game/Orea/Decors"
INTERCHANGE = "Interchange.FeatureFlags.Import.FBX"
CONSTRUCTION = dict(recompute_normals=False, compute_weighted_normals=False, recompute_tangents=True, use_mikk_t_space=True,
                    remove_degenerates=False, generate_lightmap_u_vs=False, use_full_precision_u_vs=True)
MARQUE = "Decor_AELYRA"                    # étiquette posée sur chaque acteur ajouté ou échangé : --retirer ne touche qu'eux
VENT_AU_PLUS = 3500                        # centimètres : plus loin, herbes et fleurs ne bougent plus
RESERVES = ("Indice_",)                    # un acteur dont une étiquette commence ainsi sert à une quête : jamais échangé

bilan = {"termine": False, "erreurs": [], "avertissements": [], "etapes": [], "modeles": {}}


def note(texte):
    bilan["etapes"].append(texte)
    u.log("[decors] " + texte)


def averti(texte):
    bilan["avertissements"].append(texte)
    u.log_warning("[decors] " + texte)


def refuse(texte):
    bilan["erreurs"].append(texte)
    u.log_error("[decors] " + texte)


# ---- fichiers -----------------------------------------------------------------------------------------------
def empreinte(chemin):
    """SHA-256 du fichier ou, pour un PNG, de ses seuls morceaux d'image : le partage de fichiers leur ajoute une origine."""
    with open(chemin, "rb") as f:
        b = f.read()
    h, i, dernier = hashlib.sha256(), 8, b""
    if b[:8] != b"\x89PNG\r\n\x1a\n":
        h.update(b)
        return h.hexdigest()
    while i + 12 <= len(b):
        n = struct.unpack(">I", b[i:i + 4])[0]
        dernier = b[i + 4:i + 8]
        if i + 12 + n > len(b):
            return "tronqué"
        if dernier in (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"):
            h.update(b[i + 4:i + 8 + n])
        i += 12 + n
    return h.hexdigest() if dernier == b"IEND" else "tronqué"


def lit_envoi(dossier):
    """Le manifeste, une fois chaque fichier retrouvé intact : un envoi tronqué s'arrête ici, avant l'éditeur."""
    with open(os.path.join(dossier, "manifeste.json"), encoding="utf-8") as f:
        r = json.load(f)
    if r.get("schema") != 2:
        raise ValueError(f"manifeste d'une autre version : {r.get('schema')}")
    for nom, attendu in r["sha256"].items():
        morceaux = nom.split("/")
        if len(morceaux) != 2 or any(x in ("", ".", "..") or "\\" in x or ":" in x for x in morceaux):
            raise ValueError(f"nom de fichier refusé : {nom}")
        if empreinte(os.path.join(dossier, *morceaux)) != attendu:
            raise ValueError(f"{nom} est incomplet ou modifié")
    return r


def importe(dossier, fichier, nom, sous, options=None, fabrique=None):
    if fichier not in bilan["verifies"]:
        raise ValueError(f"{fichier} n'a pas d'empreinte au manifeste")
    t = u.AssetImportTask()
    for k, v in dict(filename=os.path.join(dossier, *fichier.split("/")), destination_path=f"{RACINE}/{sous}", destination_name=nom, automated=True,
                     replace_existing=True, replace_existing_settings=True, save=False, options=options, factory=fabrique).items():
        if v is not None:
            t.set_editor_property(k, v)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    a = u.load_asset(f"{RACINE}/{sous}/{nom}")
    if a is None:
        raise RuntimeError(f"{nom} n'a pas été importé")
    return a


def existant_ou(nom, sous, classe, fabrique):
    """L'asset d'un essai précédent, ou un neuf : les références de la carte restent valables."""
    chemin = f"{RACINE}/{sous}/{nom}"
    a = u.load_asset(chemin) if u.EditorAssetLibrary.does_asset_exist(chemin) else None
    if a is None:
        a = u.AssetToolsHelpers.get_asset_tools().create_asset(nom, f"{RACINE}/{sous}", classe, fabrique)
    if not isinstance(a, classe):
        raise RuntimeError(f"{chemin} existe déjà et n'est pas du bon type")
    return a


# ---- textures et matières -----------------------------------------------------------------------------------
def textures(dossier, r, utiles):
    tx = {}
    for nom, q in r["textures"].items():
        if nom not in utiles:
            continue
        t = importe(dossier, q["fichier"], nom, "Textures")
        t.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, q["compression"]))
        t.set_editor_property("srgb", q["srgb"])                         # après la compression, qui peut le changer
        t.set_editor_property("lod_group", getattr(u.TextureGroup, q["groupe"]))
        if q["compression"] == "TC_NORMALMAP":
            t.set_editor_property("flip_green_channel", False)            # déjà en convention DirectX
        tx[nom] = t
    note(f"{len(tx)} textures importées")
    return tx


def collection(q):
    """Les réglages communs à tout le lot. Une valeur déjà réglée dans l'éditeur n'est jamais écrasée."""
    c = existant_ou(q["nom"], "Matieres", u.MaterialParameterCollection, u.MaterialParameterCollectionFactoryNew())
    for propriete, classe, valeurs in (("scalar_parameters", u.CollectionScalarParameter, q["scalaires"]), ("vector_parameters", u.CollectionVectorParameter, q["vecteurs"])):
        liste = list(c.get_editor_property(propriete))
        connus = {str(x.get_editor_property("parameter_name")) for x in liste}
        for nom, v in valeurs.items():
            if nom not in connus:
                x = classe()
                x.set_editor_property("parameter_name", nom)
                x.set_editor_property("default_value", u.LinearColor(*v) if isinstance(v, list) else v)
                liste.append(x)
        c.set_editor_property(propriete, liste)
    return c


def valeur(v, tx, parametres):
    """Une valeur de la description : nombre, texte, ou référence « genre:nom »."""
    if not isinstance(v, str) or ":" not in v:
        return v
    genre, _, nom = v.partition(":")
    if genre == "enum":
        classe, _, membre = nom.partition(".")
        return getattr(getattr(u, classe), membre)
    if genre == "texture":
        return tx[nom]
    if genre == "couleur":
        return u.LinearColor(*(float(x) for x in nom.split(",")))
    if genre == "collection":
        return parametres
    return v


def maitre(nom, d, tx, parametres):
    """Pose les noeuds d'une description. Un noeud, un lien ou une sortie refusés arrêtent tout."""
    lib = u.MaterialEditingLibrary
    m = existant_ou(nom, "Matieres", u.Material, u.MaterialFactoryNew())
    lib.delete_all_material_expressions(m)
    for k, v in d["proprietes"].items():
        m.set_editor_property(k, valeur(v, tx, parametres))
    faits = {}
    for i, q in enumerate(d["noeuds"]):
        n = lib.create_material_expression(m, getattr(u, q["classe"]), -2200 + 360 * (i % 6), -900 + 260 * (i // 6))
        if n is None:
            raise RuntimeError(f"{nom} : noeud refusé, {q['nom']}")
        for k, v in q["p"].items():
            if k == "inputs":
                entrees = []
                for x in v:
                    e = u.CustomInput()
                    e.set_editor_property("input_name", x)
                    entrees.append(e)
                n.set_editor_property("inputs", entrees)
            else:
                n.set_editor_property(k, v if k in ("code", "description") else valeur(v, tx, parametres))
        faits[q["nom"]] = n
    for de, sortie, vers, entree in d["liens"]:
        if not lib.connect_material_expressions(faits[de], sortie, faits[vers], entree):
            raise RuntimeError(f"{nom} : lien refusé, {de}.{sortie} vers {vers}.{entree}")
    for de, sortie, propriete in d["sorties"]:
        if not lib.connect_material_property(faits[de], sortie, getattr(u.MaterialProperty, propriete)):
            raise RuntimeError(f"{nom} : sortie refusée, {propriete}")
    rendu = lib.recompile_material(m)                                    # la liste des erreurs selon la version, sinon rien
    if rendu:
        raise RuntimeError(f"{nom} ne compile pas : {'; '.join(str(x) for x in rendu)}")
    return m


def matieres(r, tx, utiles):
    d, lib = r["matiere"], u.MaterialEditingLibrary
    parametres = collection(d["collection"])
    parents = {d["instances"][k]["parent"] for k in utiles}
    maitres = {nom: maitre(nom, q, tx, parametres) for nom, q in d["maitres"].items() if nom in parents}
    faites = {}
    for nom in sorted(utiles):
        q = d["instances"][nom]
        mi = existant_ou(nom, "Matieres", u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        lib.set_material_instance_parent(mi, maitres[q["parent"]])
        for k, v in q["textures"].items():
            lib.set_material_instance_texture_parameter_value(mi, k, tx[v])
        for k, v in q["scalaires"].items():
            lib.set_material_instance_scalar_parameter_value(mi, k, v)
        lib.update_material_instance(mi)
        faites[nom] = mi
    note(f"{len(maitres)} matières maîtresses, {len(faites)} instances")
    return faites


# ---- maillages ----------------------------------------------------------------------------------------------
def options_fbx():
    o = u.FbxImportUI()
    for k, v in dict(import_mesh=True, import_as_skeletal=False, mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH, import_materials=False,
                     import_textures=False, import_animations=False, automated_import_should_detect_type=False).items():
        o.set_editor_property(k, v)
    d = o.get_editor_property("static_mesh_import_data")
    for k, v in dict(combine_meshes=True, auto_generate_collision=False, one_convex_hull_per_ucx=True, generate_lightmap_u_vs=False, build_nanite=False,
                     remove_degenerates=False, transform_vertex_to_absolute=True, convert_scene=True, convert_scene_unit=True,
                     normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS, normal_generation_method=u.FBXNormalGenerationMethod.MIKK_T_SPACE,
                     vertex_color_import_option=u.VertexColorImportOption.REPLACE, reorder_material_to_fbx_order=True).items():
        d.set_editor_property(k, v)
    return o


def construit(sous, m, niveau):
    """Quel que soit l'importateur, le niveau est construit avec les normales du fichier et des UV en pleine précision."""
    b = sous.get_lod_build_settings(m, niveau)
    ecarts = [k for k, v in CONSTRUCTION.items() if b.get_editor_property(k) != v]
    for k in ecarts:
        b.set_editor_property(k, CONSTRUCTION[k])
    if ecarts:
        sous.set_lod_build_settings(m, niveau, b)


def emplacements(m):
    return [str(x.get_editor_property("material_slot_name")) for x in m.get_editor_property("static_materials")]


def collisions(sous, m, q):
    """Les volumes UCX_ du fichier. S'ils se sont perdus à l'import, des boîtes calculées sur les mêmes volumes les remplacent."""
    vus = sous.get_convex_collision_count(m)
    if vus == q["collisions"]:
        return True
    corps = m.get_editor_property("body_setup")
    if corps is None:
        return q["collisions"] == 0
    sous.remove_collisions(m)
    g, boites = corps.get_editor_property("agg_geom"), []
    for centre, cap, cotes in q["boites_cm"]:
        b = u.KBoxElem()
        for k, v in dict(center=u.Vector(*centre), rotation=u.Rotator(pitch=0.0, yaw=cap, roll=0.0), x=cotes[0], y=cotes[1], z=cotes[2]).items():
            b.set_editor_property(k, v)
        boites.append(b)
    g.set_editor_property("box_elems", boites)
    corps.set_editor_property("agg_geom", g)
    averti(f"{q['id']} : {vus} volume(s) lus sur {q['collisions']}, remplacés par {len(boites)} boîte(s)")
    return len(boites) == q["collisions"]


def proche(a, b, marge):
    return all(abs(x - y) <= marge for x, y in zip(a, b))


def bornes(m):
    b = m.get_bounds()
    o, e = b.origin, b.box_extent
    return (o.x - e.x, o.y - e.y, o.z - e.z), (o.x + e.x, o.y + e.y, o.z + e.z)


def mire(dossier, r):
    """Le modèle d'essai, dont tout est connu : axes, échelle, seconde texture et collision sont vérifiés avant le reste."""
    sous, q = u.get_editor_subsystem(u.StaticMeshEditorSubsystem), r["mire"]
    m = importe(dossier, q["fbx"], "SM_Decor_Mire", "Essai", options_fbx(), u.FbxFactory())
    construit(sous, m, 0)
    bas, haut = bornes(m)
    if not proche(bas, q["bornes_cm"][0], 0.2) or not proche(haut, q["bornes_cm"][1], 0.2):
        raise RuntimeError(f"mire : axes ou échelle faux, de {bas} à {haut} au lieu de {q['bornes_cm']}")
    if sous.get_num_uv_channels(m, 0) < 2 or not sous.has_vertex_colors(m):
        raise RuntimeError("mire : la seconde UV ou les couleurs de sommet manquent")
    d, fautes = m.get_static_mesh_description(0), 0
    for i in range(d.get_vertex_instance_count()):
        coin = u.VertexInstanceID(i)
        if not d.is_vertex_instance_valid(coin):
            continue
        x = d.get_vertex_position(d.get_vertex_instance_vertex(coin)).x
        t = d.get_vertex_instance_uv(coin, 1)
        attendu = q["uv1"][min(int((x + 0.5) // 10), len(q["uv1"]) - 1)]
        fautes += not proche((t.x, t.y), attendu, 0.01)
    if fautes:
        raise RuntimeError(f"mire : {fautes} sommets dont la seconde UV a changé à l'import")
    if sous.get_convex_collision_count(m) != q["collisions"]:
        averti("mire : les volumes UCX_ ne sont pas lus, des boîtes les remplaceront")
    note("mire relue : axes, échelle, seconde UV et couleurs comme prévu")


def modele(dossier, q, mats, instances):
    sous, nom = u.get_editor_subsystem(u.StaticMeshEditorSubsystem), q["id"]
    m = importe(dossier, q["niveaux"][0]["fbx"], nom, "Modeles", options_fbx(), u.FbxFactory())
    if not isinstance(m, u.StaticMesh):
        raise RuntimeError(f"{nom} n'est pas un maillage statique : {type(m).__name__}")
    reglage = m.get_editor_property("nanite_settings")
    if reglage.get_editor_property("enabled"):                           # un essai précédent : on compte les vrais triangles d'abord
        reglage.set_editor_property("enabled", False)
        sous.set_nanite_settings(m, reglage, apply_changes=True)
    for i, n in enumerate(q["niveaux"][1:], 1):
        if sous.import_lod(m, i, os.path.join(dossier, *n["fbx"].split("/"))) != i:
            raise RuntimeError(f"{nom} : niveau de détail {i} refusé")
    for i in range(len(q["niveaux"])):
        construit(sous, m, i)
    if not sous.set_lod_screen_sizes(m, [n["ecran"] for n in q["niveaux"]]):
        raise RuntimeError(f"{nom} : tailles d'écran refusées")
    noms = emplacements(m)
    voulu = {"M_Decor_" + k: v for k, v in instances(q).items()}
    if sorted(noms) != sorted(voulu):
        raise RuntimeError(f"{nom} : emplacements de matière inattendus, {noms}")
    for i, x in enumerate(noms):
        m.set_material(i, mats[voulu[x]])
    bas, haut = bornes(m)
    vus = [m.get_num_triangles(i) for i in range(sous.get_lod_count(m))]
    attendus = [n["triangles"] for n in q["niveaux"]]
    if not proche(bas, q["bornes_cm"][0], 1.0) or not proche(haut, q["bornes_cm"][1], 1.0):
        refuse(f"{nom} : de {bas} à {haut}, attendu {q['bornes_cm']}")
    if len(vus) != len(attendus) or any(abs(a - b) > 0.02 * b + 2 for a, b in zip(vus, attendus)):
        refuse(f"{nom} : triangles {vus}, attendus {attendus}")
    if not collisions(sous, m, q):
        refuse(f"{nom} : collisions absentes")
    m.set_editor_property("allow_cpu_access", False)
    if q["nanite"]:
        reglage = m.get_editor_property("nanite_settings")
        for k, v in dict(enabled=True, fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES, fallback_percent_triangles=q["secours"]).items():
            reglage.set_editor_property(k, v)
        if q["ajoure"]:                                                  # filets et vanneries : sans cela, leurs fils fondent avec la distance
            reglage.set_editor_property("shape_preservation", u.NaniteShapePreservation.PRESERVE_AREA)
        sous.set_nanite_settings(m, reglage, apply_changes=True)
    try:
        for s in q["prises"]:
            if m.find_socket(s["nom"]) is None:
                p = u.new_object(u.StaticMeshSocket, outer=m, name=s["nom"])
                p.set_editor_property("socket_name", s["nom"])
                m.add_socket(p)
            m.find_socket(s["nom"]).set_editor_property("relative_location", u.Vector(*s["cm"]))
    except Exception as e:                                               # selon la version, le nom d'une prise est en lecture seule
        averti(f"{nom} : prises non posées ({e}) ; leurs places sont dans manifeste.json")
    bilan["modeles"][nom] = {"chemin": f"{RACINE}/Modeles/{nom}", "triangles": vus, "nanite": q["nanite"], "bornes_cm": [list(bas), list(haut)]}
    return m


def importe_tout(dossier, r, objets):
    liste = [q for q in r["modeles"] if not objets or q["objet"] in objets or q["id"] in objets]
    if not liste:
        raise ValueError(f"aucun objet de ce nom : {objets}")
    instances = lambda q: {s: f"MI_Decor_{s}" + ("_Vent" if s in q["au_vent"] and f"MI_Decor_{s}_Vent" in r["matiere"]["instances"] else "") for s in q["matieres"]}
    voulues = {n for q in liste for n in instances(q).values()}
    parents = {r["matiere"]["instances"][n]["parent"] for n in voulues}
    utiles = {t for n in voulues for t in r["matiere"]["instances"][n]["textures"].values()}
    utiles |= {v[8:] for p in parents for n in r["matiere"]["maitres"][p]["noeuds"] for v in n["p"].values() if isinstance(v, str) and v.startswith("texture:")}
    monde = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    ancien = u.SystemLibrary.get_console_variable_int_value(INTERCHANGE)
    # l'importateur FBX classique garde les normales et les collisions du fichier : c'est la voie éprouvée dans ce projet
    u.SystemLibrary.execute_console_command(monde, INTERCHANGE + " 0")
    try:
        mire(dossier, r)
        mats = matieres(r, textures(dossier, r, utiles), voulues)
        for q in liste:
            modele(dossier, q, mats, instances)
        note(f"{len(liste)} modèles importés")
    finally:
        u.SystemLibrary.execute_console_command(monde, f"{INTERCHANGE} {ancien}")
    if bilan["erreurs"]:
        u.log_error("[decors] rien n'est enregistré : corrige d'abord les erreurs ci-dessus")
        return
    u.EditorAssetLibrary.save_directory(RACINE, only_if_is_dirty=False, recursive=True)
    bilan["termine"] = True
    note("tout est enregistré sous " + RACINE)


# ---- pose dans la carte ouverte -----------------------------------------------------------------------------
def dossier_bilan():
    d = os.path.join(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()), "Decors")
    os.makedirs(d, exist_ok=True)
    return d


def etat(a):
    """Ce qu'il faut pour remettre un acteur comme avant."""
    c, p, r, s = a.static_mesh_component, a.get_actor_location(), a.get_actor_rotation(), a.get_actor_scale3d()
    return {"maillage": c.get_editor_property("static_mesh").get_path_name(), "lieu": [p.x, p.y, p.z], "tours": [r.pitch, r.yaw, r.roll], "echelle": [s.x, s.y, s.z],
            "matieres": [x.get_path_name() if x else None for x in c.get_editor_property("override_materials")]}


def place(a, lieu, cap, echelle=(1.0, 1.0, 1.0), pitch=0.0, roll=0.0):
    a.set_actor_location_and_rotation(u.Vector(*lieu), u.Rotator(pitch=pitch, yaw=cap, roll=roll), False, True)
    a.set_actor_scale3d(u.Vector(*echelle))


def etiquete(a):
    t = [str(x) for x in a.get_editor_property("tags")]
    if MARQUE not in t:
        a.set_editor_property("tags", t + [MARQUE])


def carte(plan):
    monde = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if monde is None or monde.get_path_name() != plan["carte"]:
        raise RuntimeError(f"ouvre d'abord la carte {plan['carte']}")
    return u.get_editor_subsystem(u.EditorActorSubsystem)


def transformation(x, y, z, cap, echelle=1.0, roulis=0.0):
    return u.Transform(location=u.Vector(x, y, z), rotation=u.Rotator(roll=roulis, pitch=0.0, yaw=cap), scale=u.Vector(echelle, echelle, echelle))


def garnit(a, q, modeles, souples):
    """Accroche à un acteur ses petits voisins, lames d'un pont ou touffes d'une jardinière : un composant d'instances par
    maillage, dans le repère de l'acteur. Le déplacer les emmène, le retirer les retire. Rejoué, il ne double rien."""
    classe, sous = u.InstancedStaticMeshComponent, u.get_engine_subsystem(u.SubobjectDataSubsystem)
    connus = list(a.get_components_by_class(classe))
    par_maillage = {c.get_editor_property("static_mesh"): c for c in connus}
    for nom, places in sorted(q["garnit"].items()):
        c = par_maillage.get(modeles[nom])
        if c is None:
            racine = sous.k2_gather_subobject_data_for_instance(a)[0]
            _, raison = sous.add_new_subobject(u.AddNewSubobjectParams(parent_handle=racine, new_class=classe))
            neufs = [x for x in a.get_components_by_class(classe) if x not in connus]
            if len(neufs) != 1:
                raise RuntimeError(f"{a.get_actor_label()} : composant d'instances refusé ({raison})")
            c = neufs[0]
            connus.append(c)
            c.set_mobility(u.ComponentMobility.STATIC)                 # sans cela, chaque image referait ses ombres
            c.set_static_mesh(modeles[nom])
        c.clear_instances()
        c.add_instances([transformation(*p) for p in places], False, False)
        if not q.get("collision", True):
            c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        if nom in souples:                                               # au loin le vent ne se voit plus : les ombres gardent leur cache
            c.set_world_position_offset_disable_distance(VENT_AU_PLUS)
        if c.get_instance_count() != len(places):
            raise RuntimeError(f"{a.get_actor_label()} : {c.get_instance_count()} {nom} au lieu de {len(places)}")
    return sum(map(len, q["garnit"].values()))


def pose(dossier, plan, r, avec=()):
    """Échange le maillage des acteurs nommés et ajoute les nouveaux. L'état d'avant est écrit avant le premier geste.

    Un objet qui prend la place d'un ancien encore fondu dans un grand maillage porte « apres » : il attend, et n'est posé
    que si l'on nomme ce qui a été enlevé (`avec`)."""
    attentes = sorted({q["apres"] for q in plan["ajoute"] if "apres" in q})
    if set(avec) - set(attentes):
        raise ValueError(f"rien n'attend {sorted(set(avec) - set(attentes))} ; ce qui attend : {attentes}")
    ajoute = [q for q in plan["ajoute"] if q.get("apres") in (None, *avec)]
    acteurs = carte(plan)
    noms = {}
    for a in acteurs.get_all_level_actors():
        noms.setdefault(a.get_actor_label(), []).append(a)
    modeles = {}
    for m in {q["modele"] for q in plan["remplace"] + ajoute} | {m for q in ajoute for m in q.get("garnit", ())}:
        modeles[m] = u.load_asset(f"{RACINE}/Modeles/{m}")
    manquent = sorted(k for k, v in modeles.items() if v is None)
    if manquent:
        raise RuntimeError(f"importe d'abord : {manquent}")
    memoire = os.path.join(dossier_bilan(), "avant-pose.json")
    avant = {}
    if os.path.exists(memoire):
        with open(memoire, encoding="utf-8") as f:
            avant = json.load(f)
    prets = []
    for q in plan["remplace"]:
        trouves = noms.get(q["acteur"], [])
        if len(trouves) != 1 or not isinstance(trouves[0], u.StaticMeshActor):
            averti(f"{q['acteur']} : {len(trouves)} acteur(s) de ce nom, laissé tel quel")
            continue
        a = trouves[0]
        if any(str(t).startswith(RESERVES) for t in a.get_editor_property("tags")):
            averti(f"{q['acteur']} sert à une quête : laissé tel quel")
            continue
        if q["acteur"] not in avant:
            e = etat(a)
            if q.get("ancien") and not e["maillage"].startswith(q["ancien"]):
                averti(f"{q['acteur']} porte {e['maillage']} et non {q['ancien']} : laissé tel quel")
                continue
            avant[q["acteur"]] = e
        prets.append((a, q))
    with open(memoire, "w", encoding="utf-8") as f:
        json.dump(avant, f, ensure_ascii=False, indent=1)
    for a, q in prets:
        a.modify()
        c, e = a.static_mesh_component, avant[q["acteur"]]
        c.set_editor_property("override_materials", [])
        c.set_static_mesh(modeles[q["modele"]])
        place(a, [x + y for x, y in zip(e["lieu"], q.get("decale_cm", (0, 0, 0)))], e["tours"][1] + q.get("cap", 0.0), [q.get("echelle", 1.0)] * 3)
        etiquete(a)
    voisins, souples = 0, {q["id"] for q in r["modeles"] if q["au_vent"]}
    for q in ajoute:
        nom = "Decor_" + q["nom"]
        a = noms[nom][0] if nom in noms else acteurs.spawn_actor_from_object(modeles[q["modele"]], u.Vector(*q["cm"]), u.Rotator(pitch=0.0, yaw=q["cap"], roll=0.0))
        if a is None:
            raise RuntimeError(f"{nom} n'a pas pu être posé")
        a.set_actor_label(nom)
        a.set_folder_path("Decors")
        place(a, q["cm"], q["cap"], [q.get("echelle", 1.0)] * 3)
        etiquete(a)
        if not q.get("collision", True):
            a.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        if q.get("garnit"):
            voisins += garnit(a, q, modeles, souples)
    note(f"{len(prets)} acteurs échangés, {len(ajoute)} ajoutés avec {voisins} instances ; la carte n'est pas enregistrée")
    for x in attentes:
        if x not in avec:
            note(f"{sum(q.get('apres') == x for q in plan['ajoute'])} objets attendent que les anciens s'en aillent : --poser --avec {x}")
    bilan["termine"] = True


def retire(plan):
    """Remet chaque acteur échangé dans son état d'avant et enlève ceux que --poser avait ajoutés."""
    acteurs = carte(plan)
    memoire = os.path.join(dossier_bilan(), "avant-pose.json")
    if not os.path.exists(memoire):
        raise RuntimeError("rien à retirer : --poser n'a pas encore servi ici")
    with open(memoire, encoding="utf-8") as f:
        avant = json.load(f)
    remis = otes = 0
    for a in acteurs.get_all_level_actors():
        nom, t = a.get_actor_label(), [str(x) for x in a.get_editor_property("tags")]
        if MARQUE not in t:
            continue
        if nom in avant:
            e, c = avant[nom], a.static_mesh_component
            ancien = u.load_asset(e["maillage"])
            if ancien is None:
                raise RuntimeError(f"{nom} : l'ancien maillage {e['maillage']} n'existe plus")
            a.modify()
            c.set_static_mesh(ancien)
            c.set_editor_property("override_materials", [u.load_asset(x) if x else None for x in e["matieres"]])
            place(a, e["lieu"], e["tours"][1], e["echelle"], e["tours"][0], e["tours"][2])
            a.set_editor_property("tags", [x for x in t if x != MARQUE])
            remis += 1
        elif nom.startswith("Decor_"):
            acteurs.destroy_actor(a)
            otes += 1
    os.remove(memoire)
    note(f"{remis} acteurs remis comme avant, {otes} retirés ; la carte n'est pas enregistrée")
    bilan["termine"] = True


def main(dossier, objets=(), geste="importe", avec=()):
    if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():
        raise RuntimeError("une partie est en cours : arrête-la d'abord")
    r = lit_envoi(dossier)
    bilan["verifies"] = sorted(r["sha256"])
    note(f"{len(r['sha256'])} fichiers intacts, envoi « {r['lot']} »")
    if geste == "importe":
        return importe_tout(dossier, r, objets)
    with open(os.path.join(dossier, "plan.json"), encoding="utf-8") as f:
        plan = json.load(f)
    return pose(dossier, plan, r, avec) if geste == "poser" else retire(plan)


def lance(arguments):
    usage = 'usage : py "…/importe_decors.py" "…/dossier de l\'envoi" [--objet nom] [--poser [--avec nom] | --retirer]'
    objets, gestes, avec, reste, i = [], [], [], [], 0
    while i < len(arguments):
        x = arguments[i]
        if x in ("--objet", "--avec") and i + 1 < len(arguments):
            (objets if x == "--objet" else avec).append(arguments[i + 1])
            i += 1
        elif x in ("--poser", "--retirer"):
            gestes.append(x[2:])
        else:
            reste.append(x)
        i += 1
    if len(reste) != 1 or len(gestes) > 1 or (gestes and objets) or (avec and gestes != ["poser"]) or not os.path.isdir(reste[0]):
        raise SystemExit(usage)
    try:
        main(reste[0], objets, gestes[0] if gestes else "importe", avec)
    except Exception as e:
        refuse(f"{type(e).__name__} : {e}")
        raise
    finally:
        with open(os.path.join(dossier_bilan(), "import.json"), "w", encoding="utf-8") as f:
            json.dump(bilan, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    lance(sys.argv[1:])
