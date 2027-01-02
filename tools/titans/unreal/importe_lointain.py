"""Importe un Titan lointain dans Unreal 5.9 : textures et maillages Nanite, vérifiés avant d'être enregistrés.

À lancer dans l'éditeur, hors jeu, avec le dossier déposé (celui qui contient corps.json et ville.json, pont-coupe.json ou arrivee.json) :

    py "C:/chemin/importe_lointain.py" "C:/chemin/ostrelle-lointaine"

Tout va sous /Game/Titans/<titan>/Lointain, ou sous la vue que nomme le manifeste (Oréa : /Game/Titans/Oree/PontCoupe). Le script ne crée aucune matière, n'ouvre aucune carte et ne supprime rien. Un
fichier incomplet, une taille ou une place fausse : rien n'est enregistré. Le bilan va dans Saved/Titans/import-lointain.json.
"""
import hashlib
import json
import os
import struct
import sys

import unreal as u

INTERCHANGE = "Interchange.FeatureFlags.Import.FBX"
TOLERANCE_CM = 5.0
bilan = {"termine": False, "erreurs": [], "avertissements": [], "assets": []}


def empreinte(chemin):
    """SHA-256 du fichier ; pour un PNG, de ses morceaux d'image seuls : le partage ajoute un manifeste d'origine aux PNG."""
    with open(chemin, "rb") as f:
        b = f.read()
    if b[:8] != b"\x89PNG\r\n\x1a\n":
        return hashlib.sha256(b).hexdigest()
    h, i, genre = hashlib.sha256(), 8, b""
    while i + 12 <= len(b):
        n = struct.unpack(">I", b[i:i + 4])[0]
        genre = b[i + 4:i + 8]
        if i + 12 + n > len(b):
            return "tronqué"
        if genre in (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"):
            h.update(b[i + 4:i + 8 + n])
        i += 12 + n
    return h.hexdigest() if genre == b"IEND" else "tronqué"


def regle(objet, ferme=True, **valeurs):
    for k, v in valeurs.items():
        try:
            objet.set_editor_property(k, v)
        except Exception as e:
            if ferme:
                raise
            bilan["avertissements"].append(f"réglage à faire à la main : {k} ({e})")
    return objet


def importer(fichier, nom, ou, options=None):
    t = regle(u.AssetImportTask(), filename=fichier, destination_path=ou, destination_name=nom, automated=True, replace_existing=True,
              replace_existing_settings=True, save=False)
    if options is not None:
        regle(t, options=options, factory=u.FbxFactory())
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    a = u.load_asset(f"{ou}/{nom}")
    if a is None:
        raise RuntimeError(f"{nom} n'a pas été importé")
    return a


def texture(fichier, fiche, ou):
    a = importer(fichier, os.path.splitext(fiche["fichier"])[0], ou)
    C = u.TextureCompressionSettings
    regle(a, compression_settings=C.TC_NORMALMAP if fiche.get("normale") else C.TC_BC7 if fiche.get("srvb") else C.TC_MASKS)
    regle(a, srgb=bool(fiche.get("srvb")))                               # après la compression, qui peut le changer
    if fiche.get("normale"):
        regle(a, flip_green_channel=False)                               # le relief est déjà en convention DirectX
    if fiche.get("palette"):                                             # de petites cases de couleur : ni mélange ni réduction
        regle(a, filter=u.TextureFilter.TF_NEAREST, mip_gen_settings=u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    return a


def options_fbx():
    o = regle(u.FbxImportUI(), import_mesh=True, import_as_skeletal=False, mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH, import_materials=False,
              import_textures=False, import_animations=False, automated_import_should_detect_type=False)
    regle(o.get_editor_property("static_mesh_import_data"), normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
          normal_generation_method=u.FBXNormalGenerationMethod.MIKK_T_SPACE, vertex_color_import_option=u.VertexColorImportOption.REPLACE, combine_meshes=True,
          auto_generate_collision=False, generate_lightmap_u_vs=False, build_nanite=True, remove_degenerates=False, transform_vertex_to_absolute=True,
          convert_scene=True, convert_scene_unit=True)
    return o


def maillage(fichier, fiche, ou):
    a = importer(fichier, os.path.splitext(fiche["fichier"])[0], ou, options_fbx())
    b = a.get_bounding_box()
    for lu, attendu, bout in ((b.min, fiche["min_cm"], "min"), (b.max, fiche["max_cm"], "max")):
        ecart = max(abs(x - y) for x, y in zip((lu.x, lu.y, lu.z), attendu))
        if ecart > TOLERANCE_CM:
            raise RuntimeError(f"{fiche['fichier']} : coin {bout} à {ecart:.0f} cm de sa place ({lu.x:.0f}, {lu.y:.0f}, {lu.z:.0f} lu, {attendu} attendu)")
    noms = [str(m.get_editor_property("material_slot_name")) for m in a.get_editor_property("static_materials")]
    if sorted(noms) != sorted(fiche["matieres"]):
        raise RuntimeError(f"{fiche['fichier']} : emplacements de matière inattendus, {noms}")
    n = a.get_editor_property("nanite_settings")
    regle(n, enabled=True)
    regle(a, nanite_settings=n)
    regle(a, ferme=False, generate_mesh_distance_field=False)            # à plus d'un kilomètre, il coûte sans rien montrer
    return a


def principal(dossier):
    interchange = u.SystemLibrary.get_console_variable_bool_value(INTERCHANGE)
    u.SystemLibrary.execute_console_command(None, f"{INTERCHANGE} False")       # Interchange recalcule les normales ; l'importateur FBX garde les nôtres
    faits = []
    try:
        fiches, titan, vue = [], None, "Lointain"
        for nom in ("corps.json", "corps_pas.json", "ville.json", "pont-coupe.json", "arrivee.json"):
            if os.path.exists(os.path.join(dossier, nom)):
                with open(os.path.join(dossier, nom), encoding="utf-8") as f:
                    m = json.load(f)
                titan, vue, fiches = m["titan"], m.get("vue", vue), fiches + m["fichiers"]
        if not fiches or not titan.isalnum() or not vue.isalnum():
            raise ValueError("aucun manifeste lisible dans ce dossier")
        for x in fiches:                                                 # tout est relu avant le premier import
            if os.path.basename(x["fichier"]) != x["fichier"] or empreinte(os.path.join(dossier, x["fichier"])) != x["sha256"]:
                raise ValueError(f"{x['fichier']} est incomplet ou modifié")
        ou = f"/Game/Titans/{titan.capitalize()}/{vue}"
        for x in fiches:
            faits.append((maillage if x["fichier"].endswith(".fbx") else texture)(os.path.join(dossier, x["fichier"]), x, ou))
            bilan["assets"].append(x["fichier"])
        for a in faits:
            if not u.EditorAssetLibrary.save_loaded_asset(a):
                raise RuntimeError(f"{a.get_name()} n'a pas pu être enregistré")
        bilan["termine"] = True
        u.log(f"[titan] {len(faits)} assets importés et vérifiés dans {ou}")
    except Exception as e:
        bilan["erreurs"].append(str(e))
        u.log_error(f"[titan] {e}")
    finally:
        u.SystemLibrary.execute_console_command(None, f"{INTERCHANGE} {bool(interchange)}")
        sortie = os.path.join(u.Paths.project_saved_dir(), "Titans")
        os.makedirs(sortie, exist_ok=True)
        with open(os.path.join(sortie, "import-lointain.json"), "w", encoding="utf-8") as f:
            json.dump(bilan, f, ensure_ascii=False, indent=1)
    return bilan


if __name__ == "__main__":
    principal(sys.argv[1])
