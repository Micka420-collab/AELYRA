"""Un faux module `unreal`, juste assez strict pour essayer les scripts d'éditeur sans l'éditeur.

Chaque classe ne connaît que les propriétés écrites dans la documentation Python d'Unreal (lue le 2026-12-30) : un nom faux, une
propriété en lecture seule ou un mauvais type lèvent une exception, comme dans l'éditeur. Il ne prouve rien sur le vrai moteur.
"""
from __future__ import annotations

import types


class Enumeration:
    def __init__(self, famille, nom):
        self.famille, self.nom = famille, nom

    def __repr__(self):
        return f'<{self.famille}.{self.nom}>'


def enumeration(famille, *noms):
    return type(famille, (), {n: Enumeration(famille, n) for n in noms})


class Vector:
    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.x, self.y, self.z = x, y, z


class Objet:
    PROPRIETES: dict = {}
    LECTURE: tuple = ()

    def __init__(self):
        self._v = {k: d() if isinstance(d, type) or callable(d) else d for k, d in self._toutes().items()}
        self._nom, self._marques = 'None', {}

    @classmethod
    def _toutes(cls):
        t = {}
        for c in reversed(cls.__mro__):
            t.update(getattr(c, 'PROPRIETES', {}) if 'PROPRIETES' in c.__dict__ else {})
        return t

    def get_name(self):
        return self._nom

    def get_editor_property(self, cle):
        if cle not in self._v:
            raise Exception(f"{type(self).__name__}: Failed to find property '{cle}' for attribute '{cle}'")
        v = self._v[cle]
        return v.copie() if isinstance(v, Structure) else list(v) if isinstance(v, list) else v

    def set_editor_property(self, cle, valeur):
        if cle not in self._v:
            raise Exception(f"{type(self).__name__}: Failed to find property '{cle}' for attribute '{cle}'")
        if cle in self.LECTURE:
            raise Exception(f"{type(self).__name__}: Property '{cle}' is read-only and cannot be set")
        avant = self._v[cle]
        if isinstance(avant, bool) != isinstance(valeur, bool) or isinstance(avant, float) and not isinstance(valeur, (int, float)) \
                or isinstance(avant, Enumeration) and getattr(valeur, 'famille', None) != avant.famille \
                or isinstance(avant, Vector) and not isinstance(valeur, Vector) or isinstance(avant, list) and not isinstance(valeur, (list, set)):
            raise Exception(f"{type(self).__name__}: Cannot nativize '{type(valeur).__name__}' for '{cle}'")
        self._v[cle] = list(valeur) if isinstance(avant, list) else valeur.copie() if isinstance(valeur, Structure) else valeur
        self.change(cle)

    def change(self, cle):
        pass


class Structure(Objet):
    def copie(self):
        c = type(self)()
        c._v = {k: v.copie() if isinstance(v, Structure) else list(v) if isinstance(v, list) else v for k, v in self._v.items()}
        return c


def fabriquer(*, extension=True, fabriques=True, disque=None, registre='lent'):
    """Le module, neuf à chaque essai. `extension` : Audio Modulation est-elle allumée ? `fabriques` : les fabriques rendent-elles un objet ?

    `disque` : ce qu'un passage précédent a laissé. `registre` : 'lent', il ne voit ces fichiers qu'après une relecture demandée, comme
    un éditeur lancé sans fenêtre ; 'aveugle', il ne les voit jamais.
    """
    u = types.ModuleType('unreal')
    disque = {} if disque is None else disque
    connus: set[str] = set()
    u.disque, u.sorti = disque, []
    u.log = lambda t: u.sorti.append(('log', t))
    u.log_warning = lambda t: u.sorti.append(('avis', t))
    u.log_error = lambda t: u.sorti.append(('erreur', t))
    u.Vector = Vector
    u.AttenuationDistanceModel = enumeration('AttenuationDistanceModel', 'LINEAR', 'LOGARITHMIC', 'INVERSE', 'LOG_REVERSE', 'NATURAL_SOUND', 'CUSTOM')
    u.AttenuationShape = enumeration('AttenuationShape', 'SPHERE', 'CAPSULE', 'BOX', 'CONE')
    for f in ('AirAbsorptionMethod',):
        setattr(u, f, enumeration(f, 'LINEAR', 'CUSTOM_CURVE'))
    for f in ('ReverbSendMethod', 'PriorityAttenuationMethod'):
        setattr(u, f, enumeration(f, 'LINEAR', 'CUSTOM_CURVE', 'MANUAL'))

    class SoundModulationDestinationSettings(Structure):
        PROPRIETES = {'enable_modulation': False, 'modulators': list, 'value': 0.0}

    class SoundAttenuationSettings(Structure):
        PROPRIETES = {
            **{k: False for k in ('attenuate', 'spatialize', 'attenuate_with_lpf', 'enable_log_frequency_scaling', 'enable_reverb_send', 'enable_priority_attenuation',
                                  'enable_listener_focus', 'enable_focus_interpolation', 'enable_occlusion', 'enable_submix_sends')},
            **{k: 0.0 for k in ('d_b_attenuation_at_max', 'falloff_distance', 'lpf_radius_min', 'lpf_radius_max', 'lpf_frequency_at_min', 'lpf_frequency_at_max',
                                'reverb_distance_min', 'reverb_distance_max', 'reverb_wet_level_min', 'reverb_wet_level_max', 'non_spatialized_radius_start',
                                'non_spatialized_radius_end', 'priority_attenuation_distance_min', 'priority_attenuation_distance_max', 'priority_attenuation_min',
                                'priority_attenuation_max', 'focus_azimuth', 'non_focus_azimuth', 'focus_volume_attenuation', 'non_focus_volume_attenuation')},
            'distance_algorithm': u.AttenuationDistanceModel.LINEAR, 'attenuation_shape': u.AttenuationShape.SPHERE, 'attenuation_shape_extents': Vector,
            'absorption_method': u.AirAbsorptionMethod.LINEAR, 'reverb_send_method': u.ReverbSendMethod.LINEAR,
            'priority_attenuation_method': u.PriorityAttenuationMethod.LINEAR,
        }

    class SoundAttenuation(Objet):
        PROPRIETES = {'attenuation': SoundAttenuationSettings}

    class SoundSubmix(Objet):
        PROPRIETES = {'parent_submix': None, 'child_submixes': list, 'output_volume_modulation': SoundModulationDestinationSettings, 'mute_when_backgrounded': False}
        LECTURE = ('parent_submix', 'child_submixes')

    for c in (SoundModulationDestinationSettings, SoundAttenuationSettings, SoundAttenuation, SoundSubmix):
        setattr(u, c.__name__, c)
    for f in ('SoundSubmixFactory', 'SoundAttenuationFactory'):
        setattr(u, f, type(f, (), {}))
    if extension:
        class SoundModulationParameterVolume(Objet):
            PROPRIETES = {'min_volume': -60.0, 'volume_limit': 0.0}

        class SoundModulationMixValue(Structure):
            PROPRIETES = {'target_value': 1.0, 'target_unit_value': 1.0, 'attack_time': 0.1, 'release_time': 0.1}

        class SoundControlBusMixStage(Structure):
            PROPRIETES = {'bus': None, 'value': SoundModulationMixValue}

        class SoundControlBus(Objet):
            PROPRIETES = {'address': '', 'bypass': False, 'description': '', 'override_address': False, 'parameter': None}

        class SoundControlBusMix(Objet):
            PROPRIETES = {'mix_stages': list, 'duration': -1.0, 'profile_index': 0, 'retrigger_on_activation': False}

        for c in (SoundModulationParameterVolume, SoundModulationMixValue, SoundControlBusMixStage, SoundControlBus, SoundControlBusMix):
            setattr(u, c.__name__, c)
        for f in ('SoundControlBusFactory', 'SoundControlBusMixFactory'):
            setattr(u, f, type(f, (), {}))

    class EditorAssetLibrary:
        enregistres: list = []
        does_asset_exist = staticmethod(lambda c: c in connus)
        load_asset = staticmethod(lambda c: disque.get(c) if c in connus else None)
        make_directory = staticmethod(lambda c: True)
        get_metadata_tag = staticmethod(lambda o, k: o._marques.get(k, ''))

        @staticmethod
        def set_metadata_tag(o, k, v):
            o._marques[k] = v

        @staticmethod
        def save_loaded_asset(o, only_if_is_dirty=True):
            u.enregistres.append(o._nom)
            return True

    class Outils:
        @staticmethod
        def create_asset(nom, dossier, classe, fabrique):
            if fabrique is not None and not fabriques:
                return None
            chemin = f'{dossier}/{nom}'
            if chemin in connus:
                raise Exception('An asset already exists at this location')
            o = classe()                    # un registre qui n'a pas relu le disque laisse écraser : c'est le piège du vrai éditeur
            o._nom = nom
            disque[chemin] = o
            connus.add(chemin)
            return o

    class Registre:
        @staticmethod
        def scan_paths_synchronous(chemins, force_rescan=False, ignore_deny_list_scan_filters=False):
            if registre == 'lent':
                connus.update(c for c in disque if any(c.startswith(d.rstrip('/') + '/') for d in chemins))

    def load_object(dehors, chemin):
        paquet, _, objet = chemin.partition('.')
        return disque.get(paquet) if objet == paquet.rsplit('/', 1)[1] else None

    u.enregistres = []
    u.EditorAssetLibrary = EditorAssetLibrary
    u.load_object = load_object
    u.AssetRegistryHelpers = type('AssetRegistryHelpers', (), {'get_asset_registry': staticmethod(lambda: Registre)})
    u.AssetToolsHelpers = type('AssetToolsHelpers', (), {'get_asset_tools': staticmethod(lambda: Outils)})
    u.SystemLibrary = type('SystemLibrary', (), {'get_engine_version': staticmethod(lambda: 'faux moteur')})
    return u
