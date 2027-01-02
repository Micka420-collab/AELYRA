"""Pose les musiques d'AELYRA dans le projet Unreal, puis relit ce que l'éditeur en a gardé.

    Fenêtre « Output Log » de l'éditeur, en mode Python :
    py "C:/…/musiques.py" "C:/…/jeu"                           tout le lot, quelques minutes
    py "C:/…/musiques.py" "C:/…/jeu" orea_quai_calme mort     ces pièces seulement

Le dossier « jeu » est écrit par « python tools/audio/aelyra_son.py ranger ». Il est lu en entier avant que rien ne soit touché :
un fichier absent, coupé ou changé, et rien n'est importé. Tout va dans /Game/Aelyra/Musique/Jeu, un son par couche. Relancé, le
script ne refait que ce qui manque ou a changé. Il ne remplace jamais un son qu'il n'a pas posé, n'efface rien, n'ouvre aucune carte.

Aucun son ne boucle dans Unreal : ce sont les platines (native/audio/platines.h) qui les enchaînent, à l'échantillon près.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import shutil
import sys

import unreal

DOSSIER = '/Game/Aelyra/Musique/Jeu'
SORTIE = '/Game/Aelyra/Musique/Reglages/SMX_Musique'      # posée par reglages.py
MARQUE, VERSION = 'AelyraMusique', '1'                    # sur chaque son posé : la version de ces réglages et l'empreinte de son fichier
SR = 48000
RESTE = 15 * 2 ** 30                                      # ce que le disque du PC doit toujours garder de libre
LOT = 12                                                  # sons posés avant que l'éditeur ne rende leur mémoire
MOTS = ('posé', 'déjà là', 'différent', 'refusé', 'en trop')

REGLAGES = {
    'looping': False,
    'loading_behavior': 'SoundWaveLoadingBehavior.FORCE_INLINE',               # la couche entière en mémoire : jamais de trou à attendre le disque
    'sound_asset_compression_type': 'SoundAssetCompressionType.RAD_AUDIO',     # se reprend n'importe où, à l'échantillon près
    'compression_quality': 90,                                                 # 7 sur 9 : six couches s'additionnent, leurs défauts aussi
    'sample_rate_quality': 'SoundwaveSampleRateSettings.MAX',                  # jamais rééchantillonné : les platines comptent à 48 000
    'enable_base_submix': True,
}
# Une piste de scène animée, jouée par Sequencer : un fondu qui la met à zéro ne doit pas l'arrêter, elle reviendrait en retard.
SCENE = {'virtualization_mode': 'VirtualizationMode.PLAY_WHEN_SILENT'}


class Refuse(ValueError):
    """Le lot ne convient pas. Rien n'a été touché."""


# --- le lot, lu sans l'éditeur ---

def entete(o: bytes) -> dict:
    """Où commence le FLAC, et ce que dit son en-tête. Une étiquette ID3 peut le précéder : le dossier partagé y écrit d'où vient le fichier."""
    p = 0
    while o[p:p + 3] == b'ID3' and len(o) > p + 10:
        a, b, c, d = o[p + 6:p + 10]
        p += 10 + (a << 21 | b << 14 | c << 7 | d) + (10 if o[p + 5] & 16 else 0)
    if o[p:p + 4] != b'fLaC' or o[p + 4:p + 5] not in (b'\x00', b'\x80') or o[p + 5:p + 8] != b'\x00\x00\x22' or len(o) < p + 42:
        raise Refuse("ce n'est pas un FLAC")
    n = int.from_bytes(o[p + 18:p + 26], 'big')           # 20 bits de cadence, 3 de voies, 5 de finesse, 36 pour le nombre d'images
    return {'debut': p, 'cadence': n >> 44, 'voies': (n >> 41 & 7) + 1, 'bits': (n >> 36 & 31) + 1, 'images': n & (1 << 36) - 1, 'md5_son': o[p + 26:p + 42].hex()}


def examiner(fichier: Path, s: dict) -> str:
    """Ce qui ne va pas dans un fichier ; une phrase vide s'il est exactement celui que le lot annonce."""
    if not fichier.is_file():
        return 'absent'
    o = fichier.read_bytes()
    try:
        e = entete(o)
    except Refuse as r:
        return str(r)
    if hashlib.sha256(memoryview(o)[e['debut']:]).hexdigest() != s['sha256']:
        return "changé ou coupé depuis qu'il a été rangé"
    voulu = {'cadence': SR, 'voies': 2, 'bits': 16, 'images': s['images'] + 2 * s['marge'], 'md5_son': s['md5_son']}
    return ', '.join(f'{k} {e[k]} au lieu de {v}' for k, v in voulu.items() if e[k] != v)


def verifier(dossier: Path, pieces: list[str]) -> dict[str, dict]:
    """Le lot demandé, en entier. Rend nom du son → son fichier, sa forme et la marque à lui laisser."""
    table = dossier / 'Musiques.json'
    if not table.is_file():
        raise Refuse(f'pas de Musiques.json dans « {dossier.name} »')
    lot = json.loads(table.read_text(encoding='utf-8'))
    if lot.get('schema_version') != 1 or lot.get('echantillons_par_seconde') != SR:
        raise Refuse("Musiques.json n'est pas de cette version : prends le script et le dossier au même endroit")
    inconnues = sorted(set(pieces) - set(lot['pieces']))
    if inconnues:
        raise Refuse('pièces inconnues : ' + ', '.join(inconnues))
    sons = {n: s for n, s in lot['sons'].items() if not pieces or s['piece'] in pieces}
    fautes = [f'{n} : nom impossible' for n in sons if not re.fullmatch(r'[a-z][a-z0-9_]{0,63}', n)]
    fautes = fautes or [f'{n} : {f}' for n, s in sons.items() if (f := examiner(dossier / 'Sons' / f'{n}.flac', s))]
    if fautes:
        raise Refuse('\n'.join(fautes))
    return {n: s | {'fichier': dossier / 'Sons' / f'{n}.flac', 'marque': f"{VERSION}:{s['sha256']}"} for n, s in sons.items()}


# --- dans l'éditeur ---

def valeur(v):
    """Une énumération du tableau, en objet Unreal."""
    if isinstance(v, str):
        famille, nom = v.split('.')
        return getattr(getattr(unreal, famille), nom)
    return v


def deja_la(chemin):
    """L'objet rangé à ce chemin, ou rien. Le registre d'un éditeur qui démarre peut se tromper, le disque non : on essaie les deux."""
    biblio = unreal.EditorAssetLibrary
    if biblio.does_asset_exist(chemin):
        return biblio.load_asset(chemin)
    try:
        return unreal.load_object(None, f"{chemin}.{chemin.rsplit('/', 1)[1]}")
    except Exception:
        return None


def voulus(s):
    """Tous les réglages d'un son, ceux de sa sorte compris."""
    return REGLAGES | ({} if s['marge'] else SCENE)


def ecarts(son, s, sortie) -> list[str]:
    """Ce que l'éditeur a gardé d'autre que ce qui était demandé."""
    r = []
    for cle, v in (voulus(s) | ({'sound_submix_object': sortie} if sortie else {})).items():
        lu, v = son.get_editor_property(cle), valeur(v)
        if lu != v:
            r.append(f'{cle} : {lu} au lieu de {v}')
    if son.get_editor_property('num_channels') != 2:
        r.append(f"{son.get_editor_property('num_channels')} voies au lieu de 2")
    duree, lue = (s['images'] + 2 * s['marge']) / SR, son.get_editor_property('duration')
    if abs(lue - duree) > 0.002:                          # la moitié d'une marge couvre vingt fois cet écart
        r.append(f'{lue:.3f} s au lieu de {duree:.3f}')
    return r


def importer(nom, s, sortie):
    """Un son, de bout en bout. Sa vraie marque vient en dernier : un import interrompu sera refait."""
    fabrique = unreal.SoundFactory()
    fabrique.set_editor_property('auto_create_cue', False)
    t = unreal.AssetImportTask()
    for cle, v in {'filename': str(s['fichier']), 'destination_path': DOSSIER, 'destination_name': nom, 'automated': True, 'save': False, 'replace_existing': True,
                   'factory': fabrique}.items():
        t.set_editor_property(cle, v)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    son = deja_la(f'{DOSSIER}/{nom}')
    if not isinstance(son, unreal.SoundWave):
        return None, ["l'éditeur ne l'a pas importé"]
    biblio = unreal.EditorAssetLibrary
    biblio.set_metadata_tag(son, MARQUE, 'à refaire')
    fautes = []
    for cle, v in (voulus(s) | ({'sound_submix_object': sortie} if sortie else {})).items():
        try:
            son.set_editor_property(cle, valeur(v))
        except Exception as e:
            fautes.append(f'{cle} : {str(e).splitlines()[0][:140]}')
    fautes = fautes or ecarts(son, s, sortie)
    if not fautes:
        biblio.set_metadata_tag(son, MARQUE, s['marque'])
    if not biblio.save_loaded_asset(son):                 # même raté, il est enregistré : un son laissé ouvert empêche l'éditeur de se fermer
        fautes.append("l'éditeur ne l'a pas enregistré")
    return son, fautes


def place(octets):
    """Refuse un import qui ne laisserait pas au disque ce que les autres travaux attendent."""
    libre = shutil.disk_usage(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())).free
    if octets and libre - octets < RESTE:
        raise Refuse(f'il faut {octets / 2 ** 30:.1f} Go, et le disque doit en garder {RESTE / 2 ** 30:.0f} ; il en reste {libre / 2 ** 30:.1f}')


def rendre(sons):
    """L'éditeur garde en entier, en mémoire, chaque son qu'il importe. Ceux-ci sont sur le disque : il peut les oublier."""
    paquets = [s.get_outermost() for s in sons]
    sons.clear()
    try:
        unreal.EditorLoadingAndSavingUtils.unload_packages(paquets)
    except Exception as e:
        unreal.log_warning(f'  mémoire gardée : {str(e).splitlines()[0][:140]}')


def sales():
    return {str(p.get_name()) for p in unreal.EditorLoadingAndSavingUtils.get_dirty_content_packages()}


def poser(lot, journal):
    """Tout le lot. Ce qui va déjà n'est que relu ; un nom pris par autre chose est laissé tranquille."""
    biblio = unreal.EditorAssetLibrary
    sortie = deja_la(SORTIE)
    if not isinstance(sortie, unreal.SoundSubmix):
        sortie = None
        journal['refusé'].append('SMX_Musique : absente, lance d\'abord reglages.py ; les musiques iront au mélangeur principal')
    a_faire = {}
    for nom, s in lot.items():
        son = deja_la(f'{DOSSIER}/{nom}')
        marque = biblio.get_metadata_tag(son, MARQUE) if isinstance(son, unreal.SoundWave) else ''
        if son is not None and not marque:
            journal['refusé'].append(f"{nom} : le nom est pris par autre chose, je n'y touche pas")
        elif marque == s['marque']:
            journal['déjà là'].append(nom)
            journal['différent'] += [f'{nom} : {e}' for e in ecarts(son, s, sortie)]
        else:
            a_faire[nom] = s
    place(sum((s['images'] + 2 * s['marge']) * 5 for s in a_faire.values()))          # quatre octets par image, et la version compressée
    ouverts = []
    with unreal.ScopedSlowTask(len(a_faire), "Musiques d'AELYRA") as tache:
        tache.make_dialog(True)
        for nom, s in a_faire.items():
            if tache.should_cancel():
                journal['refusé'].append(f'arrêté avant {nom} : relance, il reprendra là')
                break
            tache.enter_progress_frame(1, nom)
            son, fautes = importer(nom, s, sortie)
            if fautes:
                journal['refusé'].append(f"{nom} : {' ; '.join(fautes)}")
            else:
                journal['posé'].append(nom)
            if son is not None:
                ouverts.append(son)
            son = None
            if len(ouverts) >= LOT:
                rendre(ouverts)
    if ouverts:
        rendre(ouverts)


def en_trop(lot):
    """Les sons que ce script a posés un jour et que le lot n'a plus. Il les nomme, il ne les efface pas."""
    biblio = unreal.EditorAssetLibrary
    noms = {str(c).split('.')[0].rsplit('/', 1)[1] for c in biblio.list_assets(DOSSIER, recursive=False)}
    return [n for n in sorted(noms - set(lot)) if biblio.get_metadata_tag(biblio.load_asset(f'{DOSSIER}/{n}'), MARQUE)]


def main(arguments=None):
    arguments = list(sys.argv[1:] if arguments is None else arguments)
    journal = {mot: [] for mot in MOTS}
    try:
        if not arguments:
            raise Refuse('dis-moi où est le dossier « jeu » : py "…/musiques.py" "…/jeu"')
        niveau = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
        if niveau and niveau.is_in_play_in_editor():
            raise Refuse('une partie est en cours : arrête-la, puis relance')
        lot = verifier(Path(arguments[0]), arguments[1:])
        unreal.log(f"AELYRA, {len(lot)} sons de musique vérifiés, moteur {unreal.SystemLibrary.get_engine_version()}")
        unreal.EditorAssetLibrary.make_directory(DOSSIER)
        unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([DOSSIER, SORTIE.rsplit('/', 1)[0]], True)
        avant = sales()
        poser(lot, journal)
        journal['refusé'] += [f'{p} : laissé ouvert, à enregistrer à la main' for p in sorted(sales() - avant)]
        if not arguments[1:]:
            journal['en trop'] = en_trop(lot)
    except Refuse as r:
        journal['refusé'] += [f'RIEN N\'A ÉTÉ IMPORTÉ. {ligne}' if i == 0 else ligne for i, ligne in enumerate(str(r).splitlines())]
    for mot, dire in (('différent', unreal.log_warning), ('en trop', unreal.log_warning), ('refusé', unreal.log_error)):
        for ligne in journal[mot]:
            dire(f'  {mot} : {ligne}')
    rapport = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())) / 'Saved' / 'Automation' / 'Aelyra-Musiques.json'
    rapport.parent.mkdir(parents=True, exist_ok=True)
    rapport.write_text(json.dumps(journal, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    unreal.log('MUSIQUES : ' + ', '.join(f'{len(journal[mot])} {mot}' for mot in MOTS) + (' | INCOMPLET' if journal['refusé'] or journal['différent'] else ' | TOUT Y EST'))
    return journal


if __name__ == '__main__':
    main()
