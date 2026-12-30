"""Importe les images des écrans dans le projet Unreal. À lancer dans l'éditeur, jamais dans le jeu.

    Fenêtre « Output Log », en mode Python :
    py "C:/…/AELYRA/tools/interface/unreal/importer.py" "C:/…/interface"

Le dossier donné contient `textures/` et `icones/`, comme /mnt/project-files/interface. La liste des images, leur nom de texture
et leur usage viennent de design/interface/images.json. Le script peut être relancé : une image inchangée n'est pas réimportée.
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal

SHEET = Path(__file__).resolve().parents[3] / "design" / "interface" / "images.json"
FOLDER = "/Game/Aelyra/Interface"          # le même que UAelyraEcranSettings::ArtRoot
MARK = "AelyraSource"                      # empreinte du fichier importé et des réglages, gardée dans la texture
SETTINGS = "2"                             # à changer quand set_up change : tout est alors réimporté


def source(root, key):
    group, name = key.split("/", 1)
    if group == "Icones":
        return root / "icones" / f"{name}.png"
    return root / "textures" / f"T_UI_{'Carte_' if group == 'Cartes' else ''}{name}.png"


def is_square_power(texture):
    """Unreal ne fabrique de réductions que pour des côtés en puissance de deux."""
    return all(n & (n - 1) == 0 for n in (texture.blueprint_get_size_x(), texture.blueprint_get_size_y()))


def set_up(texture):
    texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)      # quatre fois moins de mémoire que l'image brute
    texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_UI)
    texture.set_editor_property("srgb", True)
    texture.set_editor_property("never_stream", True)              # un écran s'ouvre net, jamais flou puis net
    texture.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
    texture.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    # Les images sont livrées pour la 4K : sans réductions, leurs traits fins scintilleraient en 1080p.
    small = is_square_power(texture)
    texture.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE if small else unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    texture.set_editor_property("filter", unreal.TextureFilter.TF_TRILINEAR if small else unreal.TextureFilter.TF_BILINEAR)


def main(root):
    rows = json.loads(SHEET.read_text("utf-8"))["images"]
    library, tools = unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
    missing, failed, done, kept = [], [], 0, 0
    with unreal.ScopedSlowTask(len(rows), "Images des écrans d'AELYRA") as bar:
        bar.make_dialog(True)
        for key, row in rows.items():
            if bar.should_cancel():
                break
            bar.enter_progress_frame(1, key)
            path, asset = source(root, key), f"{FOLDER}/{row['asset']}"
            if not path.exists():
                missing.append(key)
                continue
            mark = SETTINGS + ":" + hashlib.sha256(path.read_bytes()).hexdigest()
            if library.does_asset_exist(asset) and library.get_metadata_tag(library.load_asset(asset), MARK) == mark:
                kept += 1
                continue
            task = unreal.AssetImportTask()
            for name, value in (("filename", str(path)), ("destination_path", FOLDER), ("destination_name", row["asset"]),
                                ("automated", True), ("replace_existing", True), ("save", False)):
                task.set_editor_property(name, value)
            tools.import_asset_tasks([task])
            texture = library.load_asset(asset)
            if not isinstance(texture, unreal.Texture2D):
                failed.append(key)
                continue
            set_up(texture)
            library.set_metadata_tag(texture, MARK, mark)
            library.save_loaded_asset(texture)
            done += 1
    unreal.log(f"Écrans d'AELYRA : {done} images importées, {kept} déjà à jour, {len(missing)} absentes, {len(failed)} refusées")
    for word, keys in (("absente", missing), ("refusée", failed)):
        for key in keys:
            unreal.log_warning(f"Image {word} : {key} ({source(root, key)})")
    return not missing and not failed


if __name__ == "__main__":
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_dir():
        unreal.log_error("Donner le dossier des images : celui qui contient textures/ et icones/")
    else:
        main(Path(sys.argv[1]))
