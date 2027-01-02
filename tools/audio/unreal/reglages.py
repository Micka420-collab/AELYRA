"""Pose dans le projet Unreal les réglages communs du son : sorties, bus de volume, mélanges, distances d'écoute.

    Fenêtre « Output Log » de l'éditeur, en mode Python :
    py "C:/…/reglages.py"

Tout va dans /Game/Aelyra/Musique/Reglages. Le script peut être relancé : ce qui existe déjà est comparé, jamais écrasé.
Il lui faut l'extension « Audio Modulation » (Edit > Plugins), éteinte d'origine ; sans elle, il pose le reste et le dit.
Il ne touche ni aux réglages du projet, ni aux sons, ni aux niveaux.
"""
from __future__ import annotations

import unreal

DOSSIER = '/Game/Aelyra/Musique/Reglages'
MARQUE, VERSION = 'AelyraReglages', '2'
PARAMETRE = 'MP_Volume'                    # dit aux bus qu'ils parlent en décibels

BUS = {
    'CB_Maitre': 'tout le jeu',
    'CB_Musique': 'les musiques',
    'CB_Ambiance': "la nature, les villes, le port, le pas des Titans",
    'CB_Effets': 'les pas, les coups, les objets',
    'CB_Interface': "les sons des écrans",
    'CB_Voix': 'les paroles des personnages et des joueurs',
}

# Une sortie sans parent va droit au mélangeur principal du moteur. Chacune obéit à son bus et au bus maître.
SORTIES = {'SMX_Musique': 'CB_Musique', 'SMX_Ambiance': 'CB_Ambiance', 'SMX_Effets': 'CB_Effets', 'SMX_Interface': 'CB_Interface', 'SMX_Voix': 'CB_Voix'}

# nom: (décibels par bus, secondes pour s'installer, secondes pour repartir, durée ; -1 = jusqu'à ce qu'on l'arrête)
MELANGES = {
    'CBM_Combat': ({'CB_Ambiance': -4.0}, 0.8, 4.0, -1.0),                       # les pas du héros restent : on s'y repère
    'CBM_Parole': ({'CB_Musique': -6.0, 'CB_Ambiance': -3.0}, 0.25, 1.5, -1.0),  # un personnage ou un joueur parle
    'CBM_Pas_de_Titan': ({'CB_Musique': -6.0}, 0.35, 1.6, 1.0),                  # la musique laisse passer un vrai pas tout proche
}


def _metres(plein, loin, aigus, reverbe, plat, regard=True):
    """Une distance d'écoute : niveau plein jusqu'à `plein` mètres, silence à `loin` mètres ; l'air mange les aigus en route."""
    return {
        'attenuate': True, 'spatialize': True,
        'distance_algorithm': 'AttenuationDistanceModel.NATURAL_SOUND', 'd_b_attenuation_at_max': -60.0,
        'attenuation_shape': 'AttenuationShape.SPHERE', 'attenuation_shape_extents': (plein * 100.0, 0.0, 0.0), 'falloff_distance': (loin - plein) * 100.0,
        'attenuate_with_lpf': True, 'absorption_method': 'AirAbsorptionMethod.LINEAR', 'enable_log_frequency_scaling': True,
        'lpf_radius_min': plein * 100.0, 'lpf_radius_max': loin * 100.0, 'lpf_frequency_at_min': 20000.0, 'lpf_frequency_at_max': aigus,
        'enable_reverb_send': True, 'reverb_send_method': 'ReverbSendMethod.LINEAR',
        'reverb_distance_min': plein * 100.0, 'reverb_distance_max': loin * 60.0, 'reverb_wet_level_min': reverbe[0], 'reverb_wet_level_max': reverbe[1],
        'non_spatialized_radius_start': plat * 100.0, 'non_spatialized_radius_end': plat * 25.0,      # contre l'oreille, le son ne saute pas d'un côté à l'autre
        'enable_priority_attenuation': True, 'priority_attenuation_method': 'PriorityAttenuationMethod.LINEAR',   # le plus loin se tait d'abord
        'priority_attenuation_distance_min': plein * 100.0, 'priority_attenuation_distance_max': loin * 100.0,
        'priority_attenuation_min': 1.0, 'priority_attenuation_max': 0.3,
        # Ce que l'on regarde s'entend un peu mieux que ce qu'on a dans le dos.
        **({'enable_listener_focus': True, 'enable_focus_interpolation': True, 'focus_azimuth': 35.0, 'non_focus_azimuth': 80.0,
            'focus_volume_attenuation': 1.0, 'non_focus_volume_attenuation': 0.85} if regard else {}),
        # Pas d'occlusion ici : une source posée dans un mur ou sous un quai s'étoufferait toute seule. Elle se règle son par son.
        'enable_occlusion': False,
    }


DISTANCES = {
    'ATT_Proche': _metres(1.0, 15.0, 6000.0, (0.05, 0.30), 0.6),                 # un détail : goutte, lanterne, corde
    'ATT_Lieu': _metres(4.0, 60.0, 4000.0, (0.10, 0.45), 1.5),                   # un lieu : ressac, foyer, étal
    'ATT_Horizon': _metres(25.0, 400.0, 1200.0, (0.25, 0.75), 8.0, regard=False),  # ce qui vient de loin : cloche, orage, Titan
}

journal = {'posé': [], 'déjà là': [], 'différent': [], 'refusé': []}


def valeur(v):
    """Les énumérations et les vecteurs du tableau, en objets Unreal."""
    if isinstance(v, str):
        famille, nom = v.split('.')
        return getattr(getattr(unreal, famille), nom)
    return unreal.Vector(*v) if isinstance(v, tuple) else v


def pareil(a, b):
    if isinstance(b, unreal.Vector):
        return all(abs(getattr(a, k) - getattr(b, k)) < 1e-2 for k in 'xyz')
    return abs(a - b) < 1e-3 if isinstance(b, float) else a == b


def poser(objet, nom, table, *, ecrire=True):
    """Écrit chaque réglage, puis le relit. Un nom que le moteur ne connaît pas est noté, il n'arrête pas les autres."""
    for cle, v in table.items():
        try:
            voulu = valeur(v)
            if ecrire:
                objet.set_editor_property(cle, voulu)
            lu = objet.get_editor_property(cle)
            if not pareil(lu, voulu):
                journal['différent'].append(f'{nom}.{cle} : {lu} au lieu de {voulu}')
        except Exception as e:
            journal['refusé'].append(f'{nom}.{cle} : {str(e).splitlines()[0][:140]}')


def relire_le_dossier():
    """Un éditeur lancé sans fenêtre n'a pas fini de lire le disque quand le script démarre : sans cela, tout y paraît neuf."""
    registre = unreal.AssetRegistryHelpers.get_asset_registry()
    registre.scan_paths_synchronous([DOSSIER], True)


def deja_la(chemin):
    """L'objet rangé à ce chemin, ou rien. Le registre peut se tromper, le disque non : on essaie les deux."""
    biblio = unreal.EditorAssetLibrary
    if biblio.does_asset_exist(chemin):
        return biblio.load_asset(chemin)
    nom = chemin.rsplit('/', 1)[1]
    try:
        return unreal.load_object(None, f'{chemin}.{nom}')
    except Exception:
        return None


def ouvrir(nom, classe, fabrique=None):
    """Rend (objet, neuf). Un nom déjà pris par autre chose est laissé tranquille."""
    chemin = f'{DOSSIER}/{nom}'
    objet = deja_la(chemin)
    if objet is not None:
        if isinstance(objet, classe):
            journal['déjà là'].append(nom)
            return objet, False
        journal['refusé'].append(f'{nom} : le nom est pris par {type(objet).__name__}, je n\'y touche pas')
        return None, False
    outils = unreal.AssetToolsHelpers.get_asset_tools()
    for f in ((fabrique(),) if fabrique else ()) + (None,):          # d'abord la fabrique de l'éditeur, puis l'objet nu
        try:
            objet = outils.create_asset(nom, DOSSIER, classe, f)
        except Exception as e:
            journal['refusé'].append(f'{nom} : {str(e).splitlines()[0][:140]}')
            continue
        if isinstance(objet, classe):
            journal['posé'].append(nom)
            return objet, True
    journal['refusé'].append(f'{nom} : le moteur ne l\'a pas créé')
    return None, False


def garder(objet, neuf):
    if neuf:
        unreal.EditorAssetLibrary.set_metadata_tag(objet, MARQUE, VERSION)
        unreal.EditorAssetLibrary.save_loaded_asset(objet)


def lineaire(db):
    return 10.0 ** (db / 20.0)


def etage(bus, db, attaque, retour):
    """Une ligne de mélange. La valeur rangée va de 0 à 1 ; le moteur la montre en décibels grâce au paramètre du bus."""
    v = unreal.SoundModulationMixValue()
    for cle, x in (('target_value', lineaire(db)), ('attack_time', attaque), ('release_time', retour)):
        v.set_editor_property(cle, x)
    e = unreal.SoundControlBusMixStage()
    e.set_editor_property('bus', bus)
    e.set_editor_property('value', v)
    return e


def modulation():
    """Les bus, puis les mélanges. Rend les bus par nom."""
    volume, neuf = ouvrir(PARAMETRE, unreal.SoundModulationParameterVolume)
    garder(volume, neuf)
    bus = {}
    for nom, quoi in BUS.items():
        b, neuf = ouvrir(nom, unreal.SoundControlBus, unreal.SoundControlBusFactory)
        if b is None:
            continue
        bus[nom] = b
        if neuf:
            poser_objet(b, nom, {'parameter': volume, 'description': f'Volume : {quoi}'})
        garder(b, neuf)
    for nom, (niveaux, attaque, retour, duree) in MELANGES.items():
        if not all(k in bus for k in niveaux):
            journal['refusé'].append(f'{nom} : il lui manque un bus')
            continue
        m, neuf = ouvrir(nom, unreal.SoundControlBusMix, unreal.SoundControlBusMixFactory)
        if m is None:
            continue
        if neuf:
            poser_objet(m, nom, {'mix_stages': [etage(bus[k], db, attaque, retour) for k, db in niveaux.items()], 'duration': duree})
        garder(m, neuf)
        for e in m.get_editor_property('mix_stages'):
            b, v = e.get_editor_property('bus'), e.get_editor_property('value')
            unreal.log(f"  {nom} : {b.get_name() if b else '?'} rangé à {v.get_editor_property('target_value'):.3f}, "
                       f"montré à {v.get_editor_property('target_unit_value'):.2f} dB")
    return bus


def poser_objet(objet, nom, table):
    """Comme `poser`, pour des objets et des listes que l'on ne compare pas."""
    for cle, v in table.items():
        try:
            objet.set_editor_property(cle, v)
        except Exception as e:
            journal['refusé'].append(f'{nom}.{cle} : {str(e).splitlines()[0][:140]}')


def sorties(bus):
    for nom, du in SORTIES.items():
        s, neuf = ouvrir(nom, unreal.SoundSubmix, unreal.SoundSubmixFactory)
        if s is None:
            continue
        r = s.get_editor_property('output_volume_modulation')
        branches = [m for m in r.get_editor_property('modulators') if m]
        voulus = [bus[k] for k in ('CB_Maitre', du) if k in bus]
        if voulus and not branches:                                   # une sortie posée avant l'extension reçoit ses bus au second passage
            poser_objet(r, nom, {'enable_modulation': True, 'modulators': voulus})
            poser_objet(s, nom, {'output_volume_modulation': r})
            neuf = True
        garder(s, neuf)
        lus = sorted(m.get_name() for m in s.get_editor_property('output_volume_modulation').get_editor_property('modulators') if m)
        unreal.log(f"  {nom} : obéit à {', '.join(lus) or 'aucun bus'}")


def distances():
    for nom, table in DISTANCES.items():
        a, neuf = ouvrir(nom, unreal.SoundAttenuation, unreal.SoundAttenuationFactory)
        if a is None:
            continue
        r = a.get_editor_property('attenuation')
        poser(r, nom, table, ecrire=neuf)
        if neuf:
            a.set_editor_property('attenuation', r)
            poser(a.get_editor_property('attenuation'), nom, table, ecrire=False)      # relu dans l'objet, pas dans la copie
        garder(a, neuf)


def main():
    for liste in journal.values():
        liste.clear()
    unreal.EditorAssetLibrary.make_directory(DOSSIER)
    relire_le_dossier()
    avec = hasattr(unreal, 'SoundControlBus')
    unreal.log(f"AELYRA, réglages du son, version {VERSION}, moteur {unreal.SystemLibrary.get_engine_version()}")
    bus = modulation() if avec else {}
    sorties(bus)
    distances()
    if not avec:
        unreal.log_warning("L'extension « Audio Modulation » est éteinte : ni bus ni mélange. Edit > Plugins, coche-la, redémarre, puis relance ce script.")
    for ligne in journal['différent']:
        unreal.log_warning(f'  différent : {ligne}')
    for ligne in journal['refusé']:
        unreal.log_error(f'  refusé : {ligne}')
    unreal.log('RÉGLAGES DU SON : ' + ', '.join(f'{len(l)} {mot}' for mot, l in journal.items()) + (' | TOUT Y EST' if avec and not journal['refusé'] else ' | INCOMPLET'))
    return journal


if __name__ == '__main__':
    main()
