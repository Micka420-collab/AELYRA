"""Un faux module `unreal`, juste assez strict pour essayer les scripts d'éditeur sans l'éditeur.

Chaque classe ne connaît que les propriétés écrites dans la documentation Python d'Unreal (lue le 2026-12-30 ; les sons, le
2027-01-02) : un nom faux, une propriété en lecture seule ou un mauvais type lèvent une exception, comme dans l'éditeur. Il ne
prouve rien sur le vrai moteur.
"""
from __future__ import annotations

import copy
import io
import types

import soundfile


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
        self._nom, self._marques, self._chemin, self._sale = 'None', {}, '', False

    @classmethod
    def _toutes(cls):
        t = {}
        for c in reversed(cls.__mro__):
            t.update(getattr(c, 'PROPRIETES', {}) if 'PROPRIETES' in c.__dict__ else {})
        return t

    def get_name(self):
        return self._nom

    def get_outermost(self):
        return Paquet(self)

    def get_editor_property(self, cle):
        if self._v is None:
            raise Exception(f'{type(self).__name__}: instance is null, l\'éditeur a oublié cet objet')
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
        self._sale = True


class Paquet:
    def __init__(self, objet):
        self.objet = objet

    def get_name(self):
        return self.objet._chemin


class Structure(Objet):
    def copie(self):
        c = type(self)()
        c._v = {k: v.copie() if isinstance(v, Structure) else list(v) if isinstance(v, list) else v for k, v in self._v.items()}
        return c


def fabriquer(*, extension=True, fabriques=True, disque=None, registre='lent', projet='.', partie=False, rate=()):
    """Le module, neuf à chaque essai. `extension` : Audio Modulation est-elle allumée ? `fabriques` : les fabriques rendent-elles un objet ?

    `disque` : ce qu'un passage précédent a laissé. `registre` : 'lent', il ne voit ces fichiers qu'après une relecture demandée, comme
    un éditeur lancé sans fenêtre ; 'aveugle', il ne les voit jamais. `projet` : son dossier. `partie` : une partie est en cours.
    `rate` : les noms que l'éditeur refuse d'enregistrer.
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

    u.SoundWaveLoadingBehavior = enumeration('SoundWaveLoadingBehavior', 'INHERITED', 'RETAIN_ON_LOAD', 'PRIME_ON_LOAD', 'LOAD_ON_DEMAND', 'FORCE_INLINE')
    u.SoundAssetCompressionType = enumeration('SoundAssetCompressionType', 'BINK_AUDIO', 'ADPCM', 'PCM', 'OPUS', 'PLATFORM_SPECIFIC', 'PROJECT_DEFINED', 'RAD_AUDIO')
    u.SoundwaveSampleRateSettings = enumeration('SoundwaveSampleRateSettings', 'MAX', 'HIGH', 'MEDIUM', 'LOW', 'MIN', 'MATCH_DEVICE')
    u.VirtualizationMode = enumeration('VirtualizationMode', 'DISABLED', 'PLAY_WHEN_SILENT', 'RESTART', 'SEEK_RESTART')

    class SoundWave(Objet):
        PROPRIETES = {
            'looping': False, 'loading_behavior': u.SoundWaveLoadingBehavior.INHERITED, 'sound_asset_compression_type': u.SoundAssetCompressionType.PROJECT_DEFINED,
            'compression_quality': 40, 'sample_rate_quality': u.SoundwaveSampleRateSettings.HIGH, 'sound_submix_object': None, 'enable_base_submix': True,
            'virtualization_mode': u.VirtualizationMode.DISABLED, 'num_channels': 0, 'duration': 0.0, 'sample_rate': 0, 'total_samples': 0.0,
        }
        LECTURE = ('num_channels', 'duration', 'sample_rate', 'total_samples')

    class SoundFactory(Objet):
        PROPRIETES = {'auto_create_cue': True}

    class AssetImportTask(Objet):
        PROPRIETES = {'filename': '', 'destination_path': '', 'destination_name': '', 'automated': False, 'save': False, 'replace_existing': False,
                      'replace_existing_settings': False, 'factory': None, 'options': None, 'imported_object_paths': list}

    for c in (SoundModulationDestinationSettings, SoundAttenuationSettings, SoundAttenuation, SoundSubmix, SoundWave, SoundFactory, AssetImportTask):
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
        list_assets = staticmethod(lambda d, recursive=True, include_folder=False: [f"{c}.{c.rsplit('/', 1)[1]}" for c in sorted(connus) if c.startswith(d + '/')])

        @staticmethod
        def set_metadata_tag(o, k, v):
            o._marques[k] = v
            o._sale = True

        @staticmethod
        def save_loaded_asset(o, only_if_is_dirty=True):
            if o._nom in rate:
                return False
            u.enregistres.append(o._nom)
            o._sale = False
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
            return ranger(o, chemin)

        @staticmethod
        def import_asset_tasks(taches):
            """Comme l'éditeur : le fichier passe par libsndfile, et un son remplacé garde ses réglages et ses marques."""
            for t in taches:
                nom, chemin = t.get_editor_property('destination_name'), f"{t.get_editor_property('destination_path')}/{t.get_editor_property('destination_name')}"
                if not t.get_editor_property('automated'):
                    raise Exception('une fenêtre attend une réponse')
                ancien = disque.get(chemin)
                if ancien is not None and not (t.get_editor_property('replace_existing') and isinstance(ancien, u.SoundWave)):
                    continue
                with open(t.get_editor_property('filename'), 'rb') as f:
                    son = soundfile.info(io.BytesIO(f.read()))
                o = ancien or u.SoundWave()
                o._v |= {'num_channels': son.channels, 'sample_rate': son.samplerate, 'duration': son.frames / son.samplerate, 'total_samples': float(son.frames)}
                ranger(o, chemin)
                u.importes.append(nom)
                if t.get_editor_property('factory').get_editor_property('auto_create_cue'):
                    ranger(Objet(), chemin + '_Cue')
                t.set_editor_property('imported_object_paths', [f'{chemin}.{nom}'])

    def ranger(o, chemin):
        o._nom, o._chemin, o._sale = chemin.rsplit('/', 1)[1], chemin, True
        disque[chemin] = o
        connus.add(chemin)
        return o

    class EditorLoadingAndSavingUtils:
        get_dirty_content_packages = staticmethod(lambda: [Paquet(o) for c, o in disque.items() if c in connus and o._sale])

        @staticmethod
        def unload_packages(paquets):
            """L'éditeur oublie ces objets. Un script qui s'en sert encore tombe ; le disque, lui, les garde."""
            for p in paquets:
                o = p.objet
                if o._sale:
                    raise Exception(f'{o._nom} has unsaved changes')
                neuf = copy.copy(o)
                disque[o._chemin], o._v = neuf, None
            u.oublies.append(len(paquets))

    class ScopedSlowTask:
        def __init__(self, travail, titre=''):
            self.reste = travail

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        make_dialog = staticmethod(lambda annulable=False: None)
        should_cancel = staticmethod(lambda: u.annule())

        def enter_progress_frame(self, pas=1, texte=''):
            self.reste -= pas
            assert self.reste >= 0, 'plus de pas que de travail annoncé'

    class Registre:
        @staticmethod
        def scan_paths_synchronous(chemins, force_rescan=False, ignore_deny_list_scan_filters=False):
            if registre == 'lent':
                connus.update(c for c in disque if any(c.startswith(d.rstrip('/') + '/') for d in chemins))

    def load_object(dehors, chemin):
        paquet, _, objet = chemin.partition('.')
        return disque.get(paquet) if objet == paquet.rsplit('/', 1)[1] else None

    u.enregistres, u.importes, u.oublies, u.annule = [], [], [], lambda: False
    u.EditorAssetLibrary, u.EditorLoadingAndSavingUtils, u.ScopedSlowTask = EditorAssetLibrary, EditorLoadingAndSavingUtils, ScopedSlowTask
    u.LevelEditorSubsystem = type('LevelEditorSubsystem', (), {'is_in_play_in_editor': staticmethod(lambda: partie)})
    u.get_editor_subsystem = lambda classe: classe()
    u.Paths = type('Paths', (), {'project_dir': staticmethod(lambda: str(projet)), 'convert_relative_path_to_full': staticmethod(lambda c: str(c))})
    u.load_object = load_object
    u.AssetRegistryHelpers = type('AssetRegistryHelpers', (), {'get_asset_registry': staticmethod(lambda: Registre)})
    u.AssetToolsHelpers = type('AssetToolsHelpers', (), {'get_asset_tools': staticmethod(lambda: Outils)})
    u.SystemLibrary = type('SystemLibrary', (), {'get_engine_version': staticmethod(lambda: 'faux moteur')})
    return u
