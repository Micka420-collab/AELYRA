"""L'importateur d'Unreal joué contre un faux moteur : rien ne s'enregistre si un fichier, une taille ou une matière ne va pas.

    python -m unittest tests.titans.test_importe

Le faux moteur n'accepte que les noms de réglages relevés dans la documentation Python d'Unreal 5 : une faute de frappe échoue ici. Il
ne prouve pas que l'import marche dans l'éditeur.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
import tempfile
import types
import unittest
import zlib

SCRIPT = Path(__file__).resolve().parents[2] / "tools/titans/unreal/importe_lointain.py"
REGLAGES = {
    "AssetImportTask": "automated destination_name destination_path factory filename options replace_existing replace_existing_settings save",
    "FbxImportUI": "automated_import_should_detect_type import_animations import_as_skeletal import_materials import_mesh import_textures mesh_type_to_import static_mesh_import_data",
    "FbxStaticMeshImportData": "auto_generate_collision build_nanite combine_meshes convert_scene convert_scene_unit generate_lightmap_u_vs normal_generation_method "
                               "normal_import_method remove_degenerates transform_vertex_to_absolute vertex_color_import_option",
    "MeshNaniteSettings": "enabled", "StaticMaterial": "material_slot_name", "StaticMesh": "nanite_settings static_materials generate_mesh_distance_field",
    "Texture2D": "compression_settings srgb flip_green_channel filter mip_gen_settings",
}


class Objet:
    def __init__(self, genre, **v):
        self.genre, self.v = genre, v

    def set_editor_property(self, k, x):
        if k not in REGLAGES[self.genre].split():
            raise Exception(f"{self.genre} : Failed to find property '{k}'")
        self.v[k] = x

    def get_editor_property(self, k):
        return self.v[k]

    def get_name(self):
        return self.v["nom"]

    def get_bounding_box(self):
        p = lambda q: types.SimpleNamespace(x=q[0], y=q[1], z=q[2])
        return types.SimpleNamespace(min=p(self.v["bornes"][0]), max=p(self.v["bornes"][1]))


class Enum:
    def __init__(self, *noms):
        for n in noms:
            setattr(self, n, n)


def faux_moteur(saved, bornes, matieres, interchange=True):
    """Le strict nécessaire du module `unreal`. bornes, matieres : ce que l'éditeur lirait dans chaque FBX."""
    m, m.ranges, m.enregistres, m.commandes, m.erreurs = types.ModuleType("unreal"), {}, [], [], []
    m.AssetImportTask, m.FbxFactory = lambda: Objet("AssetImportTask"), lambda: "usine"
    m.FbxImportUI = lambda: Objet("FbxImportUI", static_mesh_import_data=Objet("FbxStaticMeshImportData"))
    m.FBXImportType, m.FBXNormalImportMethod = Enum("FBXIT_STATIC_MESH"), Enum("FBXNIM_IMPORT_NORMALS")
    m.FBXNormalGenerationMethod, m.VertexColorImportOption = Enum("MIKK_T_SPACE"), Enum("REPLACE")
    m.TextureCompressionSettings = Enum("TC_NORMALMAP", "TC_BC7", "TC_MASKS")
    m.TextureFilter, m.TextureMipGenSettings = Enum("TF_NEAREST"), Enum("TMGS_NO_MIPMAPS")

    def importer(taches):
        for t in taches:
            n = t.v["destination_name"]
            o = Objet("Texture2D", nom=n) if t.v["filename"].endswith(".png") else Objet(
                "StaticMesh", nom=n, bornes=bornes[n], nanite_settings=Objet("MeshNaniteSettings"), tache=t, static_materials=[Objet("StaticMaterial", material_slot_name=x) for x in matieres[n]])
            m.ranges[f"{t.v['destination_path']}/{n}"] = o
    m.AssetToolsHelpers = types.SimpleNamespace(get_asset_tools=lambda: types.SimpleNamespace(import_asset_tasks=importer))
    m.load_asset = m.ranges.get
    m.EditorAssetLibrary = types.SimpleNamespace(save_loaded_asset=lambda a: m.enregistres.append(a.get_name()) or True)
    m.SystemLibrary = types.SimpleNamespace(get_console_variable_bool_value=lambda n: interchange, execute_console_command=lambda w, c: m.commandes.append(c))
    m.Paths = types.SimpleNamespace(project_saved_dir=lambda: str(saved))
    m.log, m.log_error = lambda t: None, m.erreurs.append
    return m


def png(ajout=b""):
    bloc = lambda g, d: struct.pack(">I", len(d)) + g + d + struct.pack(">I", zlib.crc32(g + d))
    return b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">2I5B", 1, 1, 8, 2, 0, 0, 0)) + (bloc(b"caBX", ajout) if ajout else b"") + bloc(b"IDAT", zlib.compress(b"\0\1\2\3")) + bloc(b"IEND", b"")


class Importe(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dossier, self.saved = Path(d.name) / "lot", Path(d.name) / "Saved"
        self.dossier.mkdir()
        (self.dossier / "SM_A.fbx").write_bytes(b"un maillage")
        for n in ("T_A_BC", "T_A_N"):
            (self.dossier / f"{n}.png").write_bytes(png())
        pur = hashlib.sha256(b"".join(g + d for g, d in self.morceaux(png()))).hexdigest()
        self.fiches = [{"fichier": "SM_A.fbx", "sha256": hashlib.sha256(b"un maillage").hexdigest(), "min_cm": [-100, -50, 0], "max_cm": [100, 20, 300], "matieres": ["M_Peau"]},
                       {"fichier": "T_A_BC.png", "sha256": pur, "srvb": True, "normale": False}, {"fichier": "T_A_N.png", "sha256": pur, "srvb": False, "normale": True}]
        self.bornes = {"SM_A": ([-100.2, -49.9, 0.0], [100.1, 20.0, 299.9])}

    @staticmethod
    def morceaux(b):
        i = 8
        while i < len(b):
            n = struct.unpack(">I", b[i:i + 4])[0]
            yield b[i + 4:i + 8], b[i + 8:i + 8 + n]
            i += 12 + n

    def jouer(self, matieres=("M_Peau",), manifeste=None, **k):
        (self.dossier / "arrivee.json").write_text(json.dumps(manifeste or {"titan": "Oree", "vue": "Arrivee", "fichiers": self.fiches}), encoding="utf-8")
        moteur = faux_moteur(self.saved, self.bornes, {"SM_A": list(matieres)}, **k)
        ancien = sys.modules.get("unreal")
        sys.modules["unreal"] = moteur
        try:
            s = importlib.util.spec_from_file_location("importe_lointain_essai", SCRIPT)
            m = importlib.util.module_from_spec(s)
            s.loader.exec_module(m)
            bilan = m.principal(str(self.dossier))
        finally:
            sys.modules.pop("unreal") if ancien is None else sys.modules.__setitem__("unreal", ancien)
        self.assertEqual(json.loads((self.saved / "Titans/import-lointain.json").read_text(encoding="utf-8")), bilan)
        return moteur, bilan

    def refuse(self, motif, importe=True, **k):
        moteur, bilan = self.jouer(**k)
        self.assertFalse(bilan["termine"])
        self.assertRegex(bilan["erreurs"][0], motif)
        self.assertEqual(moteur.enregistres, [])
        self.assertEqual(bool(moteur.ranges), importe)
        self.assertEqual(moteur.commandes[-1], "Interchange.FeatureFlags.Import.FBX True")                    # le réglage de l'éditeur revient, même après un refus

    def test_tout_va_bien(self):
        for avant in (True, False):
            moteur, bilan = self.jouer(interchange=avant)
            self.assertEqual((bilan["termine"], bilan["erreurs"], bilan["avertissements"]), (True, [], []))
            self.assertEqual(sorted(moteur.enregistres), ["SM_A", "T_A_BC", "T_A_N"])
            self.assertEqual(moteur.commandes, ["Interchange.FeatureFlags.Import.FBX False", f"Interchange.FeatureFlags.Import.FBX {avant}"])
        r = {k.rsplit("/", 1)[1]: v for k, v in moteur.ranges.items()}
        self.assertEqual({k.rsplit("/", 1)[0] for k in moteur.ranges}, {"/Game/Titans/Oree/Arrivee"})
        self.assertTrue(r["SM_A"].v["nanite_settings"].v["enabled"])
        o = r["SM_A"].v["tache"].v["options"].v
        self.assertEqual((o["static_mesh_import_data"].v["normal_import_method"], o["static_mesh_import_data"].v["remove_degenerates"]), ("FBXNIM_IMPORT_NORMALS", False))
        self.assertEqual((r["T_A_BC"].v["srgb"], r["T_A_BC"].v["compression_settings"]), (True, "TC_BC7"))
        self.assertEqual((r["T_A_N"].v["srgb"], r["T_A_N"].v["compression_settings"], r["T_A_N"].v["flip_green_channel"]), (False, "TC_NORMALMAP", False))

    def test_le_partage_peut_ajouter_un_bloc_aux_images(self):
        (self.dossier / "T_A_BC.png").write_bytes(png(b"origine"))
        self.assertTrue(self.jouer()[1]["termine"])

    def test_un_fichier_tronque_arrete_avant_l_import(self):
        (self.dossier / "T_A_N.png").write_bytes(png()[:-9])
        self.refuse("T_A_N.png est incomplet", importe=False)

    def test_un_maillage_change_arrete_avant_l_import(self):
        (self.dossier / "SM_A.fbx").write_bytes(b"un autre")
        self.refuse("SM_A.fbx est incomplet", importe=False)

    def test_un_miroir_oublie_se_voit(self):
        self.bornes["SM_A"] = ([-100, -20, 0], [100, 50, 300])           # y non retourné
        self.refuse("coin min à 30 cm de sa place")

    def test_une_matiere_en_trop(self):
        self.refuse("emplacements de matière", matieres=("M_Peau", "M_Intrus"))

    def test_un_manifeste_ne_sort_pas_de_son_dossier(self):
        for nom in ("../SM_A.fbx", "/etc/hostname"):
            self.refuse("incomplet ou modifié", importe=False, manifeste={"titan": "Oree", "vue": "Arrivee", "fichiers": [{**self.fiches[0], "fichier": nom}]})
        self.refuse("aucun manifeste", importe=False, manifeste={"titan": "Oree/../..", "vue": "Arrivee", "fichiers": self.fiches})


if __name__ == "__main__":
    unittest.main()
