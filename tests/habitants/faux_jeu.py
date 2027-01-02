"""Faux Unreal en cours de partie, pour éprouver les habitants du quai sans le PC.

Mêmes règles que `faux_unreal` : un nom, un argument ou un type qu'Epic ne publie pas échoue ici. En plus :
- lancer une partie recopie les acteurs de la carte, et la partie ne connaît que ses copies ;
- une variable de Blueprint ne s'écrit que sur l'instance, avec son type ;
- le temps est celui du test : `m.horloge` avance de `dt` à chaque image.
Aucune image n'est dessinée, aucune pose calculée : seuls les appels et leurs effets visibles sont suivis.
"""
from __future__ import annotations

import math
import types

import faux_unreal as F
from faux_unreal import Refus, fait

VARIABLES = {"Geste": int, "Allure": float, "Depart": float, "Regard": "Vector", "RegardPoids": float, "RegardCou": float}
_AVANT = dict(F.FAIT)                # l'éditeur reste celui de faux_unreal pour les autres essais
EXPRESSIONS = {"clignement", "parole", "rond", "sourire", "rire", "surprise", "souci", "effort"}


def _acteur(m, classe, lieu, cap=None):
    a = classe()
    a.__dict__.update(_lieu=(lieu.x, lieu.y, lieu.z), _cap=cap.yaw if cap else 0.0, _echelle=1.0, _cache=False, _comps=[], _monde="editeur")
    for nom in {"SkeletalMeshActor": ["SkeletalMeshComponent"], "StaticMeshActor": ["StaticMeshComponent"], "CameraActor": ["CameraComponent"]}.get(classe._classe, []):
        c = getattr(m, nom)()
        c.__dict__.update(_acteur=a, _maille=None, _classe_anim=None, _instance=None, _formes={}, _ecrits=0, _collision=None, _ombre=True, _champ=90.0)
        a._comps.append(c)
    return a


# ---- l'éditeur
@fait("EditorActorSubsystem")
def spawn_actor_from_class(m, _, actor_class, location, rotation=None, transient=False):
    if m.partie:
        raise Refus("on ne pose pas d'acteur d'éditeur pendant une partie")
    a = _acteur(m, actor_class, location, rotation)
    m.carte.append(a)
    return a


@fait("EditorActorSubsystem")
def destroy_actor(m, _, actor_to_destroy):
    if m.partie:
        raise Refus("on n'enlève pas un acteur de la carte pendant une partie")
    m.carte.remove(actor_to_destroy)
    return True


@fait("LevelEditorSubsystem")
def editor_request_begin_play(m, _):
    m.demande = True


@fait("LevelEditorSubsystem")
def editor_request_end_play(m, _):
    m.demande = False


@fait("LevelEditorSubsystem")
def is_in_play_in_editor(m, _):
    return m.partie


@fait("UnrealEditorSubsystem")
def get_editor_world(m, _):
    return types.SimpleNamespace(get_path_name=lambda: "/Game/Orea/L_Quai.L_Quai")


# ---- la partie
def _commence(m):
    m.partie, m.joues = True, []
    for a in m.carte:
        b = _acteur(m, type(a), m.Vector(*a._lieu))
        b.__dict__.update(_nom=a._nom, _cap=a._cap, _echelle=a._echelle, _monde="partie")
        b._p.update(a._p)
        for x, y in zip(a._comps, b._comps):
            y.__dict__["_maille"] = x._maille
        m.joues.append(b)


@fait("GameplayStatics")
def get_all_actors_with_tag(m, _, world_context_object, tag):
    assert world_context_object == "monde du jeu", "pendant une partie, seul le monde du jeu répond"
    return [a for a in m.joues if tag in a._p.get("tags", [])]


@fait("GameplayStatics")
def get_player_camera_manager(m, _, world_context_object, player_index):
    return m.oeil


@fait("PlayerCameraManager")
def get_camera_location(m, moi):
    return m.Vector(*m.vue._lieu)


@fait("PlayerCameraManager")
def get_camera_rotation(m, moi):
    return m.Rotator(0.0, 0.0, m.vue._cap)


@fait("PlayerCameraManager")
def get_fov_angle(m, moi):
    return 90.0


@fait("LevelStreamingDynamic")
def load_level_instance(m, _, world_context_object, level_name, location, rotation, **reste):
    bon = level_name in m.niveaux
    if bon:
        m.joues += [_recopie(m, a) for a in m.niveaux[level_name]]
    return m.flux, bon


def _recopie(m, a):
    a.__dict__["_monde"] = "partie"
    return a


@fait("LevelStreaming")
def is_level_visible(m, moi):
    m.attente_niveau -= 1
    return m.attente_niveau < 0


@fait("LevelStreaming")
def set_is_requesting_unload_and_removal(m, moi, is_requesting_unload_and_removal):
    m.note("niveau rendu")


# ---- les acteurs et leurs composants
def _ici(moi):
    if moi._monde == "partie" and not moi._m.partie:
        raise Refus("acteur d'une partie finie")


@fait("Actor")
def get_component_by_class(m, moi, component_class=None):
    return next((c for c in moi._comps if isinstance(c, component_class)), None)


@fait("Actor")
def set_actor_label(m, moi, new_actor_label, mark_dirty=True):
    moi.__dict__["_nom"] = new_actor_label


@fait("Actor")
def set_actor_scale3d(m, moi, new_scale3d):
    moi.__dict__["_echelle"] = new_scale3d.z


@fait("Actor")
def set_actor_hidden_in_game(m, moi, new_hidden):
    _ici(moi)
    assert isinstance(new_hidden, bool)
    moi.__dict__["_cache"] = new_hidden


@fait("Actor")
def set_actor_location_and_rotation(m, moi, new_location, new_rotation, sweep, teleport):
    _ici(moi)
    moi.__dict__.update(_lieu=(new_location.x, new_location.y, new_location.z), _cap=new_rotation.yaw)
    m.compte("deplacer")


@fait("Actor")
def set_actor_location(m, moi, new_location, sweep, teleport):
    _ici(moi)
    moi.__dict__["_lieu"] = (new_location.x, new_location.y, new_location.z)
    m.compte("deplacer")


@fait("Actor")
def set_actor_rotation(m, moi, new_rotation, teleport_physics):
    moi.__dict__["_cap"] = new_rotation.yaw


@fait("Actor")
def get_actor_location(m, moi):
    return m.Vector(*moi._lieu)


@fait("Actor")
def get_velocity(m, moi):
    return m.Vector(*moi.__dict__.get("_vitesse", (0.0, 0.0, 0.0)))


@fait("Pawn")
def add_movement_input(m, moi, world_direction, scale_value=1.0, force=False):
    """Le héros avance à 3 m/s et bute contre les cylindres qui arrêtent les joueurs."""
    n = math.hypot(world_direction.x, world_direction.y) or 1.0
    x, y, z = moi._lieu
    x, y = x + world_direction.x / n * 300 * m.dt, y + world_direction.y / n * 300 * m.dt
    for a in m.joues:
        if a._classe == "StaticMeshActor" and a._comps[0]._collision == "joueur" and math.hypot(a._lieu[0] - x, a._lieu[1] - y) < 29 + 35:
            return
    moi.__dict__["_lieu"] = (x, y, z)


@fait("MovementComponent")
def stop_movement_immediately(m, moi):
    pass


@fait("Controller")
def set_control_rotation(m, moi, new_rotation):
    pass


@fait("PlayerController")
def set_view_target_with_blend(m, moi, new_view_target, blend_time=0.0, **reste):
    m.vue = new_view_target


@fait("CameraComponent")
def set_field_of_view(m, moi, field_of_view):
    moi.__dict__["_champ"] = field_of_view


@fait("SceneComponent")
def set_mobility(m, moi, new_mobility):
    pass


@fait("SceneComponent")
def get_socket_location(m, moi, socket_name):
    x, y, z = moi._acteur._lieu
    return m.Vector(x, y, z + 3.0)


@fait("StaticMeshComponent")
def set_static_mesh(m, moi, new_mesh):
    moi.__dict__["_maille"] = new_mesh
    return True


@fait("SkeletalMeshComponent")
def set_skeletal_mesh_asset(m, moi, new_mesh):
    assert new_mesh is not None, "maillage absent"
    moi.__dict__["_maille"] = new_mesh


@fait("SkeletalMeshComponent")
def set_anim_instance_class(m, moi, new_class):
    assert new_class[0] == "classe", "il faut la classe du Blueprint, pas le Blueprint"
    i = m.AnimInstance()
    i.__dict__.update(_v={}, _montages=[], _geste=None)

    def ecrit(nom, v, notify_mode=None):
        genre = VARIABLES.get(nom)
        if genre is None:
            raise Refus(f"variable inconnue du Blueprint : {nom}")
        if genre == "Vector" and not isinstance(v, m.Vector) or genre is float and not isinstance(v, (int, float)) or genre is int and (not isinstance(v, int) or isinstance(v, bool)):
            raise TypeError(f"{nom} attend {genre}, reçu {v!r}")
        i._v[nom] = v
        m.compte("ecrire")
    i.__dict__["set_editor_property"] = ecrit
    moi.__dict__.update(_classe_anim=new_class[1], _instance=i)


@fait("SkeletalMeshComponent")
def get_anim_instance(m, moi):
    return moi._instance


@fait("SkeletalMeshComponent")
def set_morph_target(m, moi, morph_target_name, value, remove_zero_weight=True):
    if morph_target_name not in EXPRESSIONS:
        raise Refus(f"expression absente du visage : {morph_target_name}")
    assert -1e-6 <= value <= 1.0, value
    moi._formes[morph_target_name] = value
    m.compte("visage")


@fait("PrimitiveComponent")
def was_recently_rendered(m, moi, tolerance=0.2):
    return True


@fait("PrimitiveComponent")
def set_cast_shadow(m, moi, new_cast_shadow):
    moi.__dict__["_ombre"] = new_cast_shadow


@fait("PrimitiveComponent")
def set_collision_enabled(m, moi, new_type):
    pass


@fait("PrimitiveComponent")
def set_collision_response_to_all_channels(m, moi, new_response):
    moi.__dict__["_collision"] = None


@fait("PrimitiveComponent")
def set_collision_response_to_channel(m, moi, channel, new_response):
    if channel == m.CollisionChannel.ECC_PAWN and new_response == m.CollisionResponseType.ECR_BLOCK:
        moi.__dict__["_collision"] = "joueur"


@fait("AnimInstance")
def set_root_motion_mode(m, moi, value):
    pass


@fait("AnimInstance")
def is_slot_active(m, moi, slot_node_name):
    return any(f > m.horloge for f in moi._montages)


@fait("AnimInstance")
def play_slot_animation_as_dynamic_montage(m, moi, asset, slot_node_name, blend_in_time=0.25, blend_out_time=0.25, play_rate=1.0, loop_count=1, **reste):
    assert slot_node_name == "DefaultSlot" and asset is not None
    moi._montages.append(m.horloge + 1.0667)
    m.note("montage", asset._nom)
    return m.AnimMontage()


@fait("Blueprint")
def generated_class(m, moi):
    return ("classe", moi._nom)


# ---- ce qui reste
@fait("SystemLibrary")
def is_valid(m, _, object):
    return object is not None


@fait("SystemLibrary")
def line_trace_single(m, _, world_context_object, start, end, trace_channel, trace_complex, actors_to_ignore, draw_debug_type, ignore_self=True, **reste):
    return None


@fait("SystemLibrary")
def execute_console_command(m, _, world_context_object, command, specific_player=None):
    m.note("console", command)


_JEU = dict(F.FAIT)
F.FAIT.clear()
F.FAIT.update(_AVANT)


def jeu(saved, content, assets=()):
    """Un Unreal prêt à jouer. `m.image(dt)` fait passer une image ; `m.orea_play` remplace le module du jeu."""
    F.FAIT.update(_JEU)
    try:
        m = F.module(saved, content)
    finally:
        F.FAIT.clear()
        F.FAIT.update(_AVANT)
    m.carte, m.joues, m.partie, m.demande, m.dt, m.horloge = [], [], False, False, 0.02, 1000.0
    m.niveaux, m.attente_niveau, m.comptes, m.rappels = {}, 3, {}, {}
    m.compte = lambda k: m.comptes.__setitem__(k, m.comptes.get(k, 0) + 1)
    m.oeil, m.flux = m.PlayerCameraManager(), m.LevelStreamingDynamic()
    for chemin, classe in assets:
        m.range(getattr(m, classe)(), chemin)
    m.load_asset = lambda nom, **k: m.assets.get(nom)
    m.load_class = lambda outer, nom, **k: nom
    m.get_default_object = lambda c: types.SimpleNamespace(get_editor_property=lambda n: True, set_editor_property=lambda n, v: m.note("reglage", n, v))
    m.sphere_sol = 0.0
    m.touche = lambda a, b, r, d: types.SimpleNamespace(to_tuple=lambda: (True, None, None, None, types.SimpleNamespace(z=m.sphere_sol if m.sphere_sol else (a.z + b.z) / 2 + 15)))
    m.register_slate_post_tick_callback = lambda f: (m.rappels.__setitem__(len(m.rappels) + 1, f), len(m.rappels))[1]
    m.unregister_slate_post_tick_callback = lambda h: m.rappels.pop(h)
    pion = _acteur(m, m.Character, m.Vector(-14660.0, -35.0, 7925.0))
    pion.__dict__.update(_monde="partie", character_movement=m.CharacterMovementComponent(), _vitesse=(0.0, 0.0, 0.0))
    camera = _acteur(m, m.CameraActor, m.Vector(-14660.0, -35.0, 7960.0))
    camera.__dict__["_monde"] = "partie"
    m.vue = pion
    horloge = types.SimpleNamespace(hour=12.0, transition=None, weather=0.0, hold=75.0, fast=False)
    seance = types.SimpleNamespace(world="monde du jeu", pc=m.PlayerController(), pawn=pion, ciel=types.SimpleNamespace(clock=horloge, wet=0.0, grade=3), collection=types.SimpleNamespace(camera=camera), port=None)
    m.seance = seance
    m.orea_play = types.SimpleNamespace(_failed=None, _session=None, install=lambda: None)

    def image(dt=0.02):
        m.dt = dt
        m.horloge += dt
        if m.demande != m.partie:
            if m.demande:
                _commence(m)
                m.orea_play._session = seance
            else:
                m.partie, m.orea_play._session = False, None
        for f in list(m.rappels.values()):
            f(dt)
    m.image = image
    return m
