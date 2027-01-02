"""Un moteur feint : de quoi faire courir l'import de la maison sans Unreal.

Il ne dessine rien et ne juge rien de ce qui se voit. Il tient le compte de ce que le script crée, règle, efface et importe, et attrape ainsi
une faute de logique avant le créneau du PC. Un nom que le vrai moteur ne connaît pas lui échappe : `seance.py api` s'en charge."""
import sys
import types

ACTIFS, EFFACES, IMPORTS, ETIQUETTES, KIT = {}, [], [], {}, {}
DOSSIER = "/Game/Orea/Maisons/Sauge07"


def table_rase(kit, racine):
    for x in (ACTIFS, EFFACES, IMPORTS, ETIQUETTES, KIT):
        x.clear()
    KIT.update(kit, racine=str(racine))


class Meta(type):
    def __getattr__(c, n):
        if n.startswith("__"):
            raise AttributeError(n)
        if n.split("_")[0].isupper():                                        # une valeur d'énumération
            return f"{c.__name__}.{n}"
        return lambda *a, **k: Objet(f"{c.__name__}.{n}()")


class Objet(metaclass=Meta):
    def __init__(self, *a, **k):
        self.__dict__.update(_a=a, _p=dict(k))

    def __getattr__(self, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return self._p[n] if n in self._p else Objet(n)

    def __call__(self, *a, **k):
        return Objet()

    def set_editor_property(self, k, v):
        self._p[k] = v

    def get_editor_property(self, k):
        return self._p.get(k, [] if k in ("scalar_parameters", "component_tags") else Objet(k))

    def get_name(self):
        return str(self)

    def __iter__(self):
        return iter(())

    def __str__(self):
        return str(self._a[0]) if self._a else type(self).__name__


class Vector(Objet):
    def __init__(self, x=0, y=0, z=0):
        super().__init__()
        self.__dict__.update(x=x, y=y, z=z)


class Object(Objet): pass
class Class(Objet): pass
class Material(Object): pass
class MaterialInstanceConstant(Object): pass
class Blueprint(Object): pass
class SceneComponent(Objet): pass
class StaticMeshComponent(SceneComponent): pass
class LightComponent(SceneComponent): pass
class PointLightComponent(LightComponent): pass
class SpotLightComponent(PointLightComponent): pass


class Maille(Object):
    """Un modèle importé. Comme le vrai moteur, un réimport garde le nom et l'ordre des matières qu'il avait."""

    def lit(self, m):
        anciennes = [x.material_slot_name for x in self._p.get("static_materials", [])]
        neuves = ["M_Sauge07_" + x for x in m["matieres"]]
        if sorted(anciennes) != sorted(neuves):
            anciennes = neuves
        self._p["static_materials"] = [types.SimpleNamespace(material_slot_name=x, material_interface=None) for x in anciennes]
        self.__dict__["fiche"] = m

    def set_material(self, i, mi): self._p["static_materials"][i].material_interface = mi
    def get_num_triangles(self, i): return self.fiche["triangles"]
    def get_num_nanite_triangles(self): return self.fiche["triangles"]

    def get_bounding_box(self):
        (ax, ay, az), (bx, by, bz) = self.fiche["bas_cm"], self.fiche["haut_cm"]
        return types.SimpleNamespace(min=Vector(ax, -by, az), max=Vector(bx, -ay, bz))


class Texture(Object):
    blueprint_get_size_x = blueprint_get_size_y = lambda self: 2048


class EditorAssetLibrary(Objet):
    does_asset_exist = staticmethod(lambda p: p in ACTIFS)
    save_loaded_asset = save_asset = staticmethod(lambda *a: True)
    set_metadata_tag = staticmethod(lambda o, n, v: ETIQUETTES.__setitem__((str(o), n), v))
    get_metadata_tag = staticmethod(lambda o, n: ETIQUETTES.get((str(o), n), ""))

    @staticmethod
    def delete_asset(p):
        EFFACES.append(p.rsplit("/", 1)[1])
        ETIQUETTES.pop((EFFACES[-1], "Sauge07_Source"), None)
        return ACTIFS.pop(p, None) is not None


def load_asset(p):
    return ACTIFS.get(p) or (None if p.startswith(DOSSIER) else Objet(p.rsplit("/", 1)[1]))


class _Outils:
    def create_asset(self, nom, dossier, classe, fabrique):
        o = ACTIFS[f"{dossier}/{nom}"] = classe(nom)
        return o

    def import_asset_tasks(self, taches):
        for t in taches:
            p, nom = t._p, t._p["destination_name"]
            IMPORTS.append(nom)
            chemin = f"{p['destination_path']}/{nom}"
            if nom.startswith("SM_"):
                ACTIFS.setdefault(chemin, Maille(nom)).lit(KIT["modeles"][nom.removeprefix("SM_Sauge07_")])
            else:
                ACTIFS[chemin] = Texture(nom)


class AssetToolsHelpers(Objet):
    get_asset_tools = staticmethod(_Outils)


class MaterialEditingLibrary(Objet):
    """Les nœuds d'une matière et les réglages d'une instance restent sur l'objet : `noeuds`, `reglages`, `mere`."""
    connect_material_expressions = connect_material_property = staticmethod(lambda *a: True)
    recompile_material = staticmethod(lambda m: [])

    @staticmethod
    def create_material_expression(m, classe, x, y):
        n = classe()
        m.__dict__.setdefault("noeuds", []).append(n)
        return n

    @staticmethod
    def delete_all_material_expressions(m): m.__dict__["noeuds"] = []

    @staticmethod
    def set_material_instance_parent(mi, mere): mi.__dict__.update(mere=mere, reglages=mi.__dict__.get("reglages", {}))

    @staticmethod
    def set_material_instance_scalar_parameter_value(mi, n, v): mi.reglages[n] = v

    set_material_instance_vector_parameter_value = set_material_instance_scalar_parameter_value

    @staticmethod
    def set_material_instance_texture_parameter_value(mi, n, t):
        if t is None:
            raise RuntimeError("texture vide")
        mi.reglages[n] = t


class Paths(Objet):
    project_dir = staticmethod(lambda: KIT["racine"] + "/AelyraOrea-Claude")
    project_saved_dir = staticmethod(lambda: KIT["racine"] + "/Saved")
    convert_relative_path_to_full = staticmethod(lambda p: p)


class SystemLibrary(Objet):
    get_console_variable_bool_value = staticmethod(lambda n: True)


class EditorLoadingAndSavingUtils(Objet):
    get_dirty_map_packages = get_dirty_content_packages = staticmethod(lambda: [])


class _Mailles(Objet):
    def get_convex_collision_count(self, m): return m.fiche["collisions"]


class _Niveaux(Objet):
    def is_in_play_in_editor(self): return False
    def new_level(self, p): return True
    def save_current_level(self): return True


class LevelEditorSubsystem(Objet): pass
class StaticMeshEditorSubsystem(Objet): pass


def get_editor_subsystem(c):
    return {"StaticMeshEditorSubsystem": _Mailles, "LevelEditorSubsystem": _Niveaux}.get(c.__name__, Objet)()


class _Sous(Objet):
    """Les composants d'un blueprint, gardés sur lui dans `composants`."""

    def k2_gather_subobject_data_for_blueprint(self, bp):
        return [("racine", bp.__dict__.setdefault("racine", SceneComponent("Racine")))] + [("h", o) for o in bp.__dict__.get("composants", [])]

    def delete_subobjects(self, racine, vieux, bp):
        partis = {id(o) for _, o in vieux}
        bp.composants[:] = [o for o in bp.composants if id(o) not in partis]

    def add_new_subobject(self, p):
        o = p._p["new_class"]()
        p._p["blueprint_context"].__dict__.setdefault("composants", []).append(o)
        return ("h", o), ""


class SubobjectDataBlueprintFunctionLibrary(Objet):
    get_data = staticmethod(lambda h: h)
    get_object_for_blueprint = staticmethod(lambda h, bp: h[1])


def get_engine_subsystem(c): return _Sous()
def log(t): pass
def log_error(t): pass


AVERTIS = []
log_warning = AVERTIS.append


def __getattr__(n):
    """Toute autre classe du moteur : présente, muette."""
    if n.startswith("__"):
        raise AttributeError(n)
    c = globals()[n] = Meta(n, (Objet,), {})
    return c


sys.modules["unreal"] = sys.modules[__name__]
