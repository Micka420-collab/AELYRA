"""Le script d'import des bêtes, essayé sur un faux éditeur. Il reste à lancer dans Unreal : ces essais n'y remplacent rien.

Aucune dépendance pour l'essentiel, comme dans l'éditeur. La dernière classe demande l'atelier complet : elle fabrique une
vraie petite bête, la fait lire par le faux éditeur depuis ses vrais fichiers FBX, et suit ses points d'accroche.
"""
import importlib.util
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI), str(ICI.parents[1])]

import faux_unreal_creatures  # noqa: E402
from personnages.empreintes import empreinte  # noqa: E402

try:
    import numpy as np
    ATELIER = all(importlib.util.find_spec(n) for n in ("bpy", "cv2", "scipy", "meshoptimizer"))
except ImportError:
    np, ATELIER = None, False

SCRIPT = ICI.parent / "unreal" / "importe_creature.py"
RACINE = "/Game/Aelyra/Creatures"
AGES = ("Young", "Adult", "Elder")
TAILLES = dict(zip(AGES, (0.6, 1.0, 1.4)))
DROIT = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]
QUART = [[0, 1, 0], [-1, 0, 0], [0, 0, 1]]                # un quart de tour vers la droite : X part vers Y
LIVREES = {"base": dict(nom="Sarcelle", flanc=[[0.02, 0.08, 0.08], [0.10, 0.30, 0.28]], dessous=[[0.2, 0.15, 0.1], [0.6, 0.5, 0.35]], corne=[[0.05, 0.03, 0.02], [0.3, 0.2, 0.12]]),
           "garance": dict(nom="Garance", flanc=[[0.10, 0.01, 0.01], [0.45, 0.06, 0.04]], dessous=[[0.2, 0.15, 0.1], [0.6, 0.5, 0.35]], corne=[[0.05, 0.03, 0.02], [0.3, 0.2, 0.12]])}


def png(cote, canaux, valeur):
    morceau = lambda nom, corps: struct.pack(">I", len(corps)) + nom + corps + struct.pack(">I", zlib.crc32(nom + corps))
    lignes = bytes([0] + [valeur] * (cote * canaux)) * cote
    return b"\x89PNG\r\n\x1a\n" + morceau(b"IHDR", struct.pack(">IIBBBBB", cote, cote, 8, 6 if canaux == 4 else 2, 0, 0, 0)) + morceau(b"IDAT", zlib.compress(lignes)) + morceau(b"IEND", b"")


def ecrit_rapport(d, r):
    r["sha256"] = {f.name: empreinte(f) for f in sorted(d.iterdir()) if f.name != "rapport.json"}
    (d / "rapport.json").write_text(json.dumps(r), encoding="utf-8")


def communs(d):
    d.mkdir()
    r = dict(version=1, cote=8, trames={}, vide=dict(fichier="T_Trame_Vide_M.png", pixels=8, srgb=False))
    (d / "T_Trame_Vide_M.png").write_bytes(png(8, 4, 1))
    for t, cm in (("Grain", 9.0), ("Nacre", 24.0), ("Mousse", 18.0)):
        genres = ("N",) if t == "Grain" else ("BC", "N", "ORM")
        r["trames"][t] = dict(echelle_cm=cm, textures={g: dict(fichier=f"T_Trame_{t}_{g}.png", pixels=8, srgb=g == "BC") for g in genres})
        for g in genres:
            (d / f"T_Trame_{t}_{g}.png").write_bytes(png(8, 4 if g == "BC" else 3, 90))
    ecrit_rapport(d, r)


def bete(d, age, **change):
    """Une bête d'essai : une pince à droite, qui part vers la droite d'un quart de tour quand elle frappe."""
    d.mkdir()
    k, nom = TAILLES[age], f"Essai_{age}"
    for g, canaux in (("BC", 4), ("N", 3), ("ORM", 3), ("M", 4)):
        (d / f"T_{nom}_{g}.png").write_bytes(png(16, canaux, 128))
    os_ = ["racine", "corps", "pince", "patte_a", "patte_b"]
    boite = lambda haut: [[-10 * k, -20 * k, 0.0], [40 * k, 30 * k, haut * k]]        # repère d'Unreal : la pince, à droite, va plus loin
    for i, n in enumerate((900, 400, 200, 80)):
        (d / f"SK_{nom}_LOD{i}.fbx").write_text(json.dumps(dict(bornes=boite(50), sommets=n, emplacements=["M_Essai"], os=os_)), encoding="utf-8")
    fixe = lambda p: {o: [*DROIT, [x * k for x in p.get(o, (0, 0, 0))]] for o in os_}
    repos, frappe = fixe({"pince": (30, 10, 20)}), {**fixe({}), "pince": [*QUART, [35 * k, 12 * k, 8 * k]]}
    gestes = {
        "attente": dict(poses=[repos] * 31, cadence=30, boucle=True, pas=[], lueur=[]),
        "marche": dict(poses=[repos] * 37, cadence=60, boucle=True, pas=[dict(instant_s=0.1, os="patte_a"), dict(instant_s=0.3, os="patte_b"), dict(instant_s=0.5, os="patte_b")], lueur=[]),
        "course": dict(poses=[repos] * 19, cadence=60, boucle=True, pas=[dict(instant_s=0.05, os="patte_a"), dict(instant_s=0.2, os="patte_b")], lueur=[]),
        "coup": dict(poses=[repos] * 6 + [frappe] * 7, cadence=60, boucle=False, pas=[], lueur=[[0.0, 1.0], [0.1, 3.0], [0.2, 1.0]])}
    animations, fiches = [], {}
    for g, x in gestes.items():
        n, f = len(x["poses"]), f"A_{nom}_{g}.fbx"
        (d / f).write_text(json.dumps(dict(cadence=x["cadence"], poses=x["poses"])), encoding="utf-8")
        duree = round((n - 1) / x["cadence"], 6)
        animations.append(dict(fichier=f, geste=g, boucle=x["boucle"], cadence=x["cadence"], cles=n, duree_s=duree))
        fiches[g] = dict(nom=g, boucle=x["boucle"], cadence=x["cadence"], images=n - x["boucle"], duree_s=duree, pas=x["pas"], lueur=x["lueur"])
    # le bout de la pince est 5 cm devant elle et regarde vers le haut ; le dos ne bouge pas
    fiches["coup"].update(contacts=[dict(instant_s=0.1)], sens={"bout": [[0, 0, 1]] * 13},
                          positions_cm={"bout": [[35 * k, 10 * k, 20 * k]] * 6 + [[35 * k, 17 * k, 8 * k]] * 7, "dos": [[0, 0, 30 * k]] * 13})
    (d / f"G_{nom}.json").write_text(json.dumps(dict(version=1, gestes=fiches)), encoding="utf-8")
    atelier = lambda b: [[b[0][0], -b[1][1], b[0][2]], [b[1][0], -b[0][1], b[1][2]]]        # le rapport compte Y vers la gauche
    r = dict(
        version=1, bete=dict(id="essai", nom="Essai", fichier="Essai"), age=dict(id=age.lower(), nom=age, taille=k), maillage=f"SK_{nom}", matiere="M_Essai", lueur=5.0, grain=0.6,
        ages=[f"SK_Essai_{a}" for a in AGES], regles=dict(texture_jeu_px=8), texels_par_cm=0.005,
        textures={g: dict(fichier=f"T_{nom}_{g}.png", pixels=16, srgb=g == "BC") for g in ("BC", "N", "ORM", "M")},
        maillages=[dict(fichier=f"SK_{nom}_LOD{i}.fbx") for i in range(4)], ecrans=[1.0, 0.4, 0.18, 0.06], animations=animations, gestes=f"G_{nom}.json",
        prises=[dict(nom="bout", os="pince", position_cm=[5 * k, 0, 0], rotation_deg=dict(roulis=0, tangage=90, lacet=0), role=""),
                dict(nom="dos", os="corps", position_cm=[0, 0, 30 * k], rotation_deg=dict(roulis=0, tangage=0, lacet=0), role="")],
        bornes_cm=dict(repos=atelier(boite(50)), gestes=dict(attente=atelier(boite(50)), coup=atelier([[-10 * k, -22 * k, -3 * k], [65 * k, 45 * k, 58 * k]]))),
        livrees=LIVREES, surcouches=dict(pearl=dict(nom="nacré", trame="Nacre", seuil=0.45, fondu=0.12, force=1.0, irise=0.35)), manque=[], complet=True)
    r.update(change)
    ecrit_rapport(d, r)


def lance_script(faux, arguments):
    """Le script comme l'éditeur le lance : un module neuf à chaque fois, avec le faux `unreal`."""
    with mock.patch.dict(sys.modules, unreal=faux):
        spec = importlib.util.spec_from_file_location("importe_creature", SCRIPT)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        m.lance(arguments)
    return m


class Base(unittest.TestCase):
    ages = ("Adult",)

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dossier, self.saved = Path(t.name) / "livraison", Path(t.name) / "Saved"
        self.dossier.mkdir()
        self.saved.mkdir()
        communs(self.dossier / "Communs")
        for a in self.ages:
            bete(self.dossier / f"Essai_{a}", a)
        self.u = faux_unreal_creatures.module(self.saved, lambda f: json.loads(Path(f).read_text(encoding="utf-8")))

    def lance(self, *arguments):
        return lance_script(self.u, [str(a) for a in arguments] or [str(self.dossier)])

    def bilan(self):
        return json.loads((self.saved / "Creatures" / "import-creature.json").read_text(encoding="utf-8"))

    def enregistre(self):
        return [x[1] for x in self.u.journal if x[0] == "enregistre"]

    def asset(self, nom, dossier="Essai"):
        return self.u.assets[f"{RACINE}/{dossier}/{nom}"]

    def change(self, f, **valeurs):
        """Modifie le rapport d'une livraison sans casser ses empreintes."""
        r = json.loads((f / "rapport.json").read_text(encoding="utf-8"))
        r.update(valeurs)
        ecrit_rapport(f, r)


class ImportComplet(Base):
    def test_une_bete_entiere(self):
        self.lance()
        b = self.bilan()
        self.assertEqual((b["termine"], b["erreurs"], b["avertissements"]), (True, [], []))
        x = b["betes"]["SK_Essai_Adult"]
        self.assertEqual((x["sommets"], x["peaux"], x["ecart_prises_cm"]), ([900, 400, 200, 80], ["base", "garance", "pearl"], 0.0))
        self.assertEqual(x["durees_s"], dict(attente=1.0, marche=0.6, course=0.3, coup=0.2))
        self.assertEqual(self.enregistre(), [RACINE + "/Commun", RACINE + "/Essai"])

    def test_le_maillage(self):
        self.lance()
        m = self.asset("SK_Essai_Adult")
        self.assertEqual([x._p["screen_size"]._p["default"] for x in m._p["lod_info"]], [1.0, 0.4, 0.18, 0.06])
        self.assertIs(m._p["physics_asset"], self.asset("SK_Essai_Adult_PhysicsAsset"))
        self.assertIs(m._p["materials"][0]._p["material_interface"], self.asset("MI_Essai_Adult"))
        for c in m.constructions:
            self.assertFalse(c._p["recompute_normals"] or c._p["compute_weighted_normals"] or c._p["remove_degenerates"])
        self.assertEqual({s._p["socket_name"]: s._p["bone_name"] for s in m.sockets}, dict(bout="pince", dos="corps"))
        # le bond sort de la boîte du repos : vers l'avant, à droite, à gauche, en haut et un peu en bas
        plus, moins = m._p["positive_bounds_extension"], m._p["negative_bounds_extension"]
        for v, attendu in ((plus, (25, 15, 8)), (moins, (0, 2, 3))):
            for a, b in zip((v.x, v.y, v.z), attendu):
                self.assertAlmostEqual(a, b)

    def test_textures_reglees_selon_leur_genre(self):
        self.lance()
        p = {g: self.asset(f"T_Essai_Adult_{g}")._p for g in ("BC", "N", "ORM", "M")}
        self.assertEqual([p[g]["srgb"] for g in p], [True, False, False, False])
        self.assertEqual([p[g]["compression_settings"].split(".")[1] for g in p], ["TC_BC7", "TC_NORMALMAP", "TC_MASKS", "TC_BC7"])
        self.assertFalse(p["N"]["flip_green_channel"])
        # l'image livrée a deux fois le côté permis en jeu : le niveau de trop ne sert qu'aux cinématiques
        self.assertEqual({p[g]["num_cinematic_mip_levels"] for g in p}, {1})
        self.assertEqual(self.asset("T_Trame_Nacre_BC", "Commun")._p["num_cinematic_mip_levels"], 0)

    def test_les_deux_matieres_compilent_et_servent(self):
        """Le faux éditeur refuse une image lue avec le mauvais type, une entrée non reliée ou une largeur fausse."""
        self.lance()
        for nom, images in (("M_Creature", 5), ("M_Creature_Rare", 8)):
            m = self.asset(nom, "Commun")
            self.assertEqual(set(m.sorties), {"MP_BASE_COLOR", "MP_NORMAL", "MP_ROUGHNESS", "MP_METALLIC", "MP_AMBIENT_OCCLUSION", "MP_EMISSIVE_COLOR"})
            self.assertEqual(self.bilan()["matieres"][nom]["num_samplers"], images)
            self.assertFalse(m._p["two_sided"])
            self.assertTrue(m._p["used_with_skeletal_mesh"])

    def test_le_grain_s_efface_au_reglage_le_plus_bas(self):
        self.lance()
        n, _ = self.asset("M_Creature", "Commun").sorties["MP_NORMAL"]
        self.assertEqual(type(n).__name__, "MaterialExpressionQualitySwitch")
        self.assertEqual(n.liens["Low"][0]._p["parameter_name"], "N")
        self.assertEqual(type(n.liens["Default"][0]).__name__, "MaterialExpressionCustom")

    def test_une_peau_par_livree_et_par_apparence(self):
        self.lance()
        base, garance, nacre = (self.asset(f"MI_Essai_Adult{x}") for x in ("", "_Garance", "_Pearl"))
        c = lambda mi, n: (lambda v: [v.r, v.g, v.b])(mi.parametres[n])
        self.assertEqual(c(base, "Flanc_T1"), c(base, "Flanc_B1"))
        self.assertEqual((c(garance, "Flanc_B1"), c(garance, "Flanc_T1")), (LIVREES["base"]["flanc"][1], LIVREES["garance"]["flanc"][1]))
        self.assertIs(base.parent, garance.parent)
        self.assertIs(nacre.parent, self.asset("M_Creature_Rare", "Commun"))
        self.assertIs(nacre.parametres["Sur_BC"], self.asset("T_Trame_Nacre_BC", "Commun"))
        # 24 cm par image de nacre, 200 cm pour toute la largeur de la peau
        self.assertAlmostEqual(nacre.parametres["Sur_Repetition"], 200 / 24)
        self.assertAlmostEqual(base.parametres["Grain_Repetition"], 200 / 9)
        self.assertEqual((nacre.parametres["Sur_Irise"], base.parametres["Eclat"], base.parametres["Grain_Force"]), (0.35, 5.0, 0.6))

    def test_les_gestes(self):
        self.lance()
        squelette = self.asset("SK_Essai_Adult")._p["skeleton"]
        for g, boucle in (("attente", True), ("marche", True), ("course", True), ("coup", False)):
            s = self.asset(f"A_Essai_Adult_{g}")
            self.assertEqual((s._p["loop"], s._p["enable_root_motion"], s._p["skeleton"] is squelette, s.a_jour), (boucle, False, True, True), g)
            self.assertIs(s.source, self.asset("SK_Essai_Adult"))
        self.assertIs(squelette.apercu, self.asset("SK_Essai_Adult"))

    def test_la_lueur_pilote_la_matiere(self):
        self.lance()
        self.assertEqual(self.asset("SK_Essai_Adult")._p["skeleton"].courbes, {"Lueur": True})
        self.assertEqual(self.asset("A_Essai_Adult_coup").courbes["Lueur"], [(0.0, 1.0), (0.1, 3.0), (0.2, 1.0)])
        # un geste sans lueur porte la courbe au repos : un fondu entre deux gestes ne fait pas baisser la lumière
        self.assertEqual(self.asset("A_Essai_Adult_marche").courbes["Lueur"], [(0.0, 1.0), (0.6, 1.0)])
        self.assertIn("Lueur", [n._p.get("parameter_name") for n in self.asset("M_Creature", "Commun").noeuds])

    def test_marche_et_course_posent_le_meme_pied_ensemble(self):
        """Le pied choisi ne se pose qu'une fois par tour dans les deux allures ; l'autre se pose deux fois en marchant."""
        self.lance()
        self.assertEqual([self.asset(f"A_Essai_Adult_{g}").marqueurs for g in ("marche", "course", "attente", "coup")], [[("pas", 0.1, "pas")], [("pas", 0.05, "pas")], [], []])

    def test_rien_ne_sort_du_dossier(self):
        avant = set(self.u.assets)
        self.lance()
        self.assertTrue(all(c.startswith(RACINE + "/") for c in set(self.u.assets) - avant))

    def test_relancer_garde_les_memes_objets(self):
        self.lance()
        avant = {k: id(v) for k, v in self.u.assets.items()}
        self.lance()
        self.assertEqual({k: id(v) for k, v in self.u.assets.items()}, avant)
        self.assertEqual(len(self.asset("SK_Essai_Adult").sockets), 2)
        self.assertEqual(self.asset("A_Essai_Adult_marche").marqueurs, [("pas", 0.1, "pas")])
        self.assertEqual((self.bilan()["termine"], self.bilan()["avertissements"]), (True, []))

    def test_un_point_d_accroche_change_d_os(self):
        self.lance()
        f = self.dossier / "Essai_Adult"
        r = json.loads((f / "rapport.json").read_text(encoding="utf-8"))
        r["prises"][1]["os"] = "racine"
        self.change(f, prises=r["prises"])
        self.lance()
        self.assertEqual({s._p["socket_name"]: s._p["bone_name"] for s in self.asset("SK_Essai_Adult").sockets}, dict(bout="pince", dos="racine"))

    def test_sans_livree_la_peau_reste_celle_de_la_peinture(self):
        self.change(self.dossier / "Essai_Adult", livrees={})
        self.lance()
        p = self.asset("MI_Essai_Adult").parametres
        for z in ("Flanc", "Dessous", "Corne"):
            for k in "01":
                self.assertEqual(*((lambda v: (v.r, v.g, v.b))(p[f"{z}_{x}{k}"]) for x in "BT"))

    def test_interchange_retrouve_son_reglage(self):
        for valeur in (1, 0):
            self.u.cvars[faux_unreal_creatures.INTERCHANGE] = valeur
            self.lance()
            self.assertEqual(self.u.cvars[faux_unreal_creatures.INTERCHANGE], valeur)

    def test_ce_que_l_editeur_ne_permet_pas_est_signale(self):
        self.u.pannes.update(physique=True, meta=True, entrees_inconnues=("Low",))
        self.lance()
        b = self.bilan()
        self.assertTrue(b["termine"])
        self.assertEqual(len(b["avertissements"]), 3)
        n, _ = self.asset("M_Creature", "Commun").sorties["MP_NORMAL"]
        self.assertEqual(type(n).__name__, "MaterialExpressionCustom")


class Espece(Base):
    ages = ("Young", "Adult", "Elder")

    def test_tous_les_ages_sur_un_seul_squelette(self):
        self.lance()
        b = self.bilan()
        self.assertEqual((b["termine"], list(b["betes"])), (True, ["SK_Essai_Adult", "SK_Essai_Young", "SK_Essai_Elder"]), "l'adulte passe d'abord : il donne son squelette")
        s = {a: self.asset(f"SK_Essai_{a}")._p["skeleton"] for a in AGES}
        self.assertTrue(s["Young"] is s["Adult"] is s["Elder"])
        self.assertEqual([c for c in self.u.assets if c.endswith("_Skeleton")], [f"{RACINE}/Essai/SK_Essai_Adult_Skeleton"])
        self.assertIs(self.asset("A_Essai_Young_coup").source, self.asset("SK_Essai_Young"), "ses gestes sont faits pour ses proportions")
        self.assertIs(s["Adult"].apercu, self.asset("SK_Essai_Adult"))

    def test_un_age_seul_attend_l_adulte(self):
        with self.assertRaisesRegex(RuntimeError, "SK_Essai_Young : importe d'abord SK_Essai_Adult"):
            self.lance(self.dossier / "Essai_Young")
        self.assertEqual(self.enregistre(), [])
        self.lance(self.dossier / "Essai_Adult")
        self.lance(self.dossier / "Essai_Young")
        self.assertTrue(self.bilan()["termine"])
        self.assertIs(self.asset("SK_Essai_Young")._p["skeleton"], self.asset("SK_Essai_Adult")._p["skeleton"])


class Refus(Base):
    def refuse(self, motif, erreur=Exception, *arguments):
        with self.assertRaisesRegex(erreur, motif):
            self.lance(*arguments)
        self.assertEqual(self.enregistre(), [])
        self.assertEqual(self.u.cvars[faux_unreal_creatures.INTERCHANGE], 1)
        b = self.bilan()
        self.assertFalse(b["termine"])
        self.assertTrue(b["erreurs"])

    def setUp(self):
        super().setUp()
        self.f = self.dossier / "Essai_Adult"

    def test_livraison_abimee(self):
        g = self.f / "SK_Essai_Adult_LOD2.fbx"
        entier = g.read_bytes()
        g.write_bytes(entier[:-1])
        self.refuse("LOD2.fbx est absent, incomplet ou modifié", ValueError)
        g.unlink()
        self.refuse("LOD2.fbx est absent", ValueError)
        g.write_bytes(entier)
        (self.dossier / "Communs" / "T_Trame_Grain_N.png").write_bytes(png(8, 3, 91))
        self.refuse("T_Trame_Grain_N.png est absent, incomplet ou modifié", ValueError)
        self.assertEqual(len(self.u.assets), 1)

    def test_livraison_inachevee(self):
        self.change(self.f, manque=["étape animer", "masque des livrées (M)"])
        self.refuse("Essai_Adult n'est pas fini, il manque : étape animer, masque", ValueError)
        self.change(self.f, manque=[], version=2)
        self.refuse("version de rapport inconnue", ValueError)

    def test_sans_trames_ni_bete(self):
        (self.dossier / "Communs" / "rapport.json").unlink()
        self.refuse("pas de rapport dans .*Communs", ValueError)
        vide = self.dossier.parent / "vide"
        vide.mkdir()
        self.refuse("aucune bête dans", ValueError, vide)

    def test_noms_qui_sortent_du_dossier(self):
        self.change(self.f, bete=dict(id="essai", nom="Essai", fichier="../Autre"))
        self.refuse("nom refusé", ValueError)
        self.change(self.f, bete=dict(id="essai", nom="Essai", fichier="Commun"))
        self.refuse("ne peut pas s'appeler Commun", ValueError)
        r = json.loads((self.f / "rapport.json").read_text(encoding="utf-8"))
        r["sha256"]["../secret.png"] = "0" * 64
        (self.f / "rapport.json").write_text(json.dumps(r), encoding="utf-8")
        self.refuse("nom refusé", ValueError)

    def test_partie_en_cours(self):
        self.u.pannes["partie"] = True
        self.refuse("partie est en cours")

    def test_import_silencieusement_rate(self):
        for nom in ("T_Essai_Adult_M", "SK_Essai_Adult", "A_Essai_Adult_coup"):
            self.u.pannes["import"] = nom
            self.refuse(f"{nom} n'a pas été importé")

    def test_pannes_de_l_editeur(self):
        for panne, valeur, motif in (("lod", 2, "niveau de détail 2 refusé"), ("compilation", ["erreur HLSL"], "ne compile pas"), ("emplacements", ["lambert1"], "emplacements de matière inattendus"),
                                     ("socket", True, "point d'accroche bout n'a pas pu être posé"), ("courbe", True, "la lueur n'a pas été gardée")):
            with self.subTest(panne):
                u = faux_unreal_creatures.module(self.saved, lambda f: json.loads(Path(f).read_text(encoding="utf-8")))
                self.u = u
                u.pannes[panne] = valeur
                self.refuse(motif)

    def test_une_matiere_mal_reliee_ne_passe_pas(self):
        """L'essai du faux compilateur lui-même : sans lui, les essais de matière ne prouveraient rien."""
        self.lance()
        m = self.asset("M_Creature_Rare", "Commun")
        juste = self.u.MaterialEditingLibrary.recompile_material
        self.assertEqual(juste(m), [])
        orm = next(n for n in m.noeuds if n._p.get("parameter_name") == "ORM")
        avant = orm._p["sampler_type"]
        orm._p["sampler_type"] = "MaterialSamplerType.SAMPLERTYPE_COLOR"
        self.assertIn("ORM est lue comme", juste(m)[0])
        orm._p["sampler_type"] = avant
        m.sorties["MP_ROUGHNESS"] = m.sorties["MP_BASE_COLOR"]
        self.assertIn("MP_ROUGHNESS reçoit 3 valeurs", juste(m)[0])
        code = next(n for n in m.noeuds if n._p.get("description") == "Livrée")
        code._p["code"] += " + Inconnu"
        del code.liens["M"]
        self.assertTrue(any("noms inconnus, ['Inconnu']" in x for x in juste(m)) and any("non reliées, ['M']" in x for x in juste(m)))


class Verifications(Base):
    """Le fichier se laisse importer, mais la bête n'est pas la bonne : rien n'est enregistré."""

    def fausse(self, motif, change, fichier="SK_Essai_Adult_LOD0.fbx"):
        f = self.dossier / "Essai_Adult"
        x = json.loads((f / fichier).read_text(encoding="utf-8"))
        change(x)
        (f / fichier).write_text(json.dumps(x), encoding="utf-8")
        self.change(f)
        self.lance()
        b = self.bilan()
        self.assertEqual((b["termine"], self.enregistre()), (False, []))
        self.assertRegex(" ; ".join(b["erreurs"]), motif)
        return b

    def test_mauvaise_echelle(self):
        self.fausse("échelle ou sens faux", lambda x: x.update(bornes=[[v / 100 for v in p] for p in x["bornes"]]))

    def test_bete_refletee(self):
        """La grosse pince passe à gauche : même taille, mais ce n'est plus la même bête."""
        self.fausse("échelle ou sens faux", lambda x: x.update(bornes=[[-10, -30, 0], [40, 20, 50]]))

    def test_niveau_de_detail_plus_lourd(self):
        self.fausse("niveaux de détail inattendus", lambda x: x.update(sommets=950), "SK_Essai_Adult_LOD2.fbx")

    def test_geste_trop_court(self):
        self.fausse("A_Essai_Adult_coup : 0.183 s et 12 images, attendu 0.200 s et 13", lambda x: x["poses"].pop(), "A_Essai_Adult_coup.fbx")

    def test_le_coup_ne_tombe_pas_ou_il_faut(self):
        def bouge(x):
            for p in x["poses"][6:]:
                p["pince"][3][0] += 2
        b = self.fausse(r"A_Essai_Adult_coup à 0\.10 s : bout en \(37\.0, 17\.0, 8\.0\), attendu en \(35\.0, 17\.0, 8\.0\)", bouge, "A_Essai_Adult_coup.fbx")
        self.assertEqual(b["betes"]["SK_Essai_Adult"]["ecart_prises_cm"], 2.0)

    def test_un_point_d_accroche_mal_tourne(self):
        """Bonne place, mauvais sens : les éclats partiraient dans la bête."""
        self.u.pannes["rotation"] = True
        self.lance()
        self.assertEqual(self.enregistre(), [])
        self.assertRegex(self.bilan()["erreurs"][0], r"bout regarde vers \(1\.00, 0\.00, 0\.00\), attendu vers \[0, 0, 1\]")

    def test_dossier_absent(self):
        with self.assertRaises(SystemExit):
            self.lance(self.dossier / "nulle part")


@unittest.skipUnless(np, "numpy n'est pas installé")
class Rendu(Base):
    """Les deux matières, calculées noeud par noeud, donnent la même chose que les formules de l'atelier."""

    def setUp(self):
        super().setUp()
        self.lance()
        a, n = np.random.default_rng(8), 500
        image = lambda: a.random((n, 4))
        droite = lambda: (lambda v: np.column_stack([v / np.linalg.norm(v, axis=1, keepdims=True), np.ones(n)]))(np.column_stack([a.normal(0, 0.3, (n, 2)), np.ones(n)]))
        self.images = dict(BC=image(), N=droite(), ORM=image(), M=image(), Grain_N=droite(), Sur_BC=image(), Sur_N=droite(), Sur_ORM=image())

    def rend(self, peau, **k):
        import hlsl
        mi = self.asset(f"MI_Essai_Adult{peau}")
        return hlsl.rend(mi.parent, mi.parametres, self.images, **k)

    def livree(self, i):
        from creatures.teinte import Livree
        return Livree(**LIVREES[i])

    def egal(self, a, b):
        np.testing.assert_allclose(np.broadcast_to(a, np.shape(b)), b, atol=1e-6)

    def test_une_livree(self):
        from creatures import teinte as T
        r, x = self.rend("_Garance"), self.images
        self.egal(r["MP_BASE_COLOR"], T.teinte(x["BC"][:, :3], x["M"], self.livree("base"), self.livree("garance")))
        self.egal(r["MP_NORMAL"], T.ajoute_normale(x["N"][:, :3], x["Grain_N"][:, :3], 0.6))
        self.egal(r["MP_EMISSIVE_COLOR"], T.eclat(x["BC"][:, :3], x["BC"][:, 3], 5.0))
        for k, s in enumerate(("MP_AMBIENT_OCCLUSION", "MP_ROUGHNESS", "MP_METALLIC")):
            self.egal(r[s], x["ORM"][:, [k]])
        self.egal(self.rend("")["MP_BASE_COLOR"], x["BC"][:, :3])
        self.egal(self.rend("", qualite="Low")["MP_NORMAL"], x["N"][:, :3])

    def test_la_lueur_s_eteint(self):
        from types import SimpleNamespace
        import hlsl
        mi = self.asset("MI_Essai_Adult")
        n = [SimpleNamespace(parametres=dict(mi.parametres, Lueur=v)) for v in (0.0, 1.0, 3.0)]
        eteint, repos, vif = (hlsl.rend(mi.parent, x.parametres, self.images)["MP_EMISSIVE_COLOR"] for x in n)
        self.assertEqual(eteint.max(), 0)
        self.egal(vif, 3 * repos)

    def test_une_apparence_rare(self):
        from creatures import teinte as T
        x = self.images
        r = self.rend("_Pearl", bord=0.7)
        w = T.poids_surcouche(x["M"][:, 3], x["Sur_BC"][:, 3], 0.45)[:, None]
        self.assertTrue((w == 0).any() and (w == 1).any())
        entre = lambda a, b: a + (b - a) * w
        self.egal(r["MP_BASE_COLOR"], entre(x["BC"][:, :3], T.irise(x["Sur_BC"][:, :3], x["Sur_BC"][:, 3], 0.7, 0.35)))
        self.egal(r["MP_ROUGHNESS"], entre(x["ORM"][:, [1]], x["Sur_ORM"][:, [1]]))
        self.egal(r["MP_METALLIC"], entre(x["ORM"][:, [2]], x["Sur_ORM"][:, [2]]))
        self.egal(r["MP_AMBIENT_OCCLUSION"], x["ORM"][:, [0]] * entre(1.0, x["Sur_ORM"][:, [0]]))
        self.egal(r["MP_NORMAL"], T.ajoute_normale(x["N"][:, :3], entre(x["Grain_N"][:, :3] * [0.6, 0.6, 1], x["Sur_N"][:, :3])))
        # la Sève luit encore sous la nacre
        self.egal(r["MP_EMISSIVE_COLOR"], T.eclat(x["BC"][:, :3], x["BC"][:, 3], 5.0))


@unittest.skipUnless(ATELIER, "l'atelier complet n'est pas installé")
class VraieLivraison(unittest.TestCase):
    """De la sculpture au point d'accroche dans le jeu, sans rien simuler que l'éditeur."""

    @classmethod
    def setUpClass(cls):
        import goutte
        from creatures import produire, reserve, trames
        t = tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        d = Path(t.name)
        (d / "reserve").mkdir()
        vraie = produire._cuit()

        def cuit(jeu, scenes, taille, sur, **k):
            r = vraie(jeu, scenes, taille, sur, **k)
            r.setdefault("M", np.dstack([np.full((taille, taille), x, np.uint8) for x in (255, 0, 0, 128)]))
            return r
        with mock.patch.object(reserve, "DOSSIER", d / "reserve"), mock.patch.object(produire, "_cuit", lambda: cuit):
            trames.ecrit(d / "livraison" / produire.COMMUNS, 128)
            cls.r = produire.produit(goutte.bete(), "adult", d / "livraison", taille=256, sur=1, rayons=8, processus=1, dire=lambda *_: None)
        cls.d = d

    def lecteur(self, chemin):
        """Ce qu'Unreal tire de ces fichiers : l'axe Y change de côté, rien d'autre."""
        from creatures import animations
        from personnages import fichier
        from personnages.squelette import MIROIR
        if Path(chemin).name.startswith("A_"):
            f = animations.lit_anim(chemin)
            place = lambda m: [*(MIROIR @ m[:3, :3] @ MIROIR).T.tolist(), (MIROIR @ m[:3, 3]).tolist()]
            return dict(cadence=round(1 / np.diff(f["instants"]).mean()), poses=[{n: place(m[i]) for n, (_, m) in f["os"].items()} for i in range(len(f["instants"]))])
        f = fichier.lit_fbx(chemin)
        v = f["v"] @ MIROIR
        return dict(bornes=[v.min(0).tolist(), v.max(0).tolist()], sommets=len(f["v"]), emplacements=f["matieres"], os=list(f["os"]))

    def test_du_fichier_au_jeu(self):
        saved = self.d / "Saved"
        saved.mkdir(exist_ok=True)
        u = faux_unreal_creatures.module(saved, self.lecteur)
        lance_script(u, [str(self.d / "livraison")])
        b = json.loads((saved / "Creatures" / "import-creature.json").read_text(encoding="utf-8"))
        self.assertEqual((b["termine"], b["erreurs"], b["avertissements"]), (True, [], []))
        x = b["betes"]["SK_Goutte_Adult"]
        self.assertLess(x["ecart_prises_cm"], 0.02)
        self.assertEqual(set(x["durees_s"]), {a["geste"] for a in self.r["animations"]})
        self.assertEqual(set(x["peaux"]), {"base", "pearl"})

    def test_les_formules_sont_celles_de_l_atelier(self):
        from creatures import teinte as T
        with mock.patch.dict(sys.modules, unreal=faux_unreal_creatures.module(self.d, self.lecteur)):
            spec = importlib.util.spec_from_file_location("importe_creature", SCRIPT)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
        self.assertEqual(m.LIVREE, T.hlsl())
        self.assertEqual((m.POIDS, m.IRISE, m.NORMALE, m.RELIEF, m.ECLAT), (T.HLSL_POIDS, T.HLSL_IRISE, T.HLSL_NORMALE, T.HLSL_RELIEF, T.HLSL_ECLAT))
        self.assertEqual([f"{z}_{k}" for z in m.ZONES for k in ("B0", "B1", "T0", "T1")], list(T.ENTREES))
        self.assertEqual([z.lower() for z in m.ZONES], list(T.ZONES))


if __name__ == "__main__":
    unittest.main()
