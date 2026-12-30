"""Oréa • mesures PIE dans la copie Astra exclusivement, hors sauvegarde des joueurs."""
from pathlib import Path
import math
import statistics
import time
import json
import traceback

VUES = {
    'quai': (-14423., -218., 7919., 180., False),
    'pluie': (-14423., -218., 7919., 180., True),
    'duel': (-11575., 1250., 7916., 0., False),
}
CARTE = '/Game/Orea/Astra/L_Astra_L_Quai'


def bilan(intervalles):
    """Durées en ms. Rang supérieur pour le 95e centile, pauses comprises."""
    if len(intervalles) < 60 or any(not math.isfinite(x) or x <= 0 for x in intervalles):
        raise ValueError('Échantillon incomplet')
    n = len(intervalles)
    return dict(n=n, moyenne=statistics.fmean(intervalles),
                p95=sorted(intervalles)[math.ceil(.95*n)-1],
                maximum=max(intervalles), sup50=sum(x > 50 for x in intervalles))


def comparer(avant, apres):
    if any(r['statut'] != 'réussi' for r in (avant, apres)):
        raise ValueError('Passage incomplet')
    if avant['phase'] != 'avant' or apres['phase'] != 'apres':
        raise ValueError('Ordre des mesures')
    resultat = {}
    for nom in VUES:
        a, b = avant['vues'][nom], apres['vues'][nom]
        if a['conditions'] != b['conditions']:
            raise ValueError('Conditions différentes pour ' + nom)
        resultat[nom] = {k: 100*(b[k]/a[k]-1) for k in ('moyenne', 'p95')}
    return resultat


def verifier(u):
    projet = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
    attendu = (Path.home() / 'projects' / 'AelyraOrea-Astra').resolve()
    if projet != attendu or not (projet/'AelyraOrea.uproject').is_file():
        raise RuntimeError('Projet Astra requis')
    level = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if level.is_in_play_in_editor():
        raise RuntimeError('Terminer le jeu avant le test')
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if world.get_path_name().split('.')[0] != CARTE:
        raise RuntimeError('Ouvrir la copie L_Astra_L_Quai')
    return projet, level


def mesurer(phase):
    import unreal as u
    import orea_play as jeu
    projet, level = verifier(u)
    if phase not in ('avant', 'apres'):
        raise ValueError(phase)
    dossier = projet / 'Saved' / 'Automation' / ('Astra-' + phase + '-' + time.strftime('%Y%m%d-%H%M%S'))
    dossier.mkdir(parents=True, exist_ok=False)
    rapport = {'phase': phase, 'vues': {}, 'statut': 'en cours'}
    config = u.get_default_object(u.load_class(None, '/Script/UnrealEd.EditorPerformanceSettings'))
    option = 'bThrottleCPUWhenNotForeground'
    ancien = config.get_editor_property(option)
    with (projet/'Saved/Logs/AelyraOrea.log').open(encoding='utf-8-sig', errors='replace') as journal:
        gpu = next(line.rpartition('GPU: ')[2].strip() for line in journal
                   if 'LogInit: OS:' in line and 'GPU: ' in line)
    debut = time.perf_counter()

    def clore():
        u.unregister_slate_post_tick_callback(handle)
        config.set_editor_property(option, ancien)
        (dossier/'mesures.json').write_text(json.dumps(rapport, ensure_ascii=False, indent=2), encoding='utf8')
        if level.is_in_play_in_editor():
            level.editor_request_end_play()
        u.log('Astra • ' + rapport['statut'] + ' • ' + dossier.name)

    def attendre(secondes):
        fin = time.perf_counter() + secondes
        while time.perf_counter() < fin:
            yield

    def parcours():
        while not jeu._session or not jeu._session.pawn:
            yield
        s = jeu._session
        if not s.galerie.opened or s.game.path is not None:
            raise RuntimeError('Session temporaire et sélection requises')
        s.galerie.select(0)
        s.galerie.commit()
        if s.galerie.active != 'Kwang':
            raise RuntimeError('Entrée de Kwang refusée')
        s.ciel.clock.hold = 300.
        p = s.pawn
        for nom, (x, y, z, yaw, pluie) in VUES.items():
            r = u.Rotator(yaw=yaw, pitch=0., roll=0.)
            p.character_movement.stop_movement_immediately()
            p.set_actor_location(u.Vector(x, y, z), False, True)
            p.set_actor_rotation(r, False)
            s.pc.set_control_rotation(r)
            s.ciel.target = float(pluie)
            s.ciel.front = 0.
            s.zoom = 344.
            yield from attendre(4.)
            if s.ciel.wet != float(pluie):
                raise RuntimeError('État météo incorrect')
            vue = s.pc.get_viewport_size()
            pos = p.get_actor_location()
            conditions = dict(carte=CARTE, position=[round(v, 1) for v in (pos.x, pos.y, pos.z)],
                              yaw=yaw, pluie=pluie, profil=s.ciel.grade, taille=list(vue),
                              gpu=gpu, heure=s.ciel.clock.hour)
            mesures = []
            coups = 0
            depart = precedent = time.perf_counter()
            while precedent - depart < 8.:
                if nom == 'duel' and coups < 2 and precedent - depart >= (.2, 7.4)[coups]:
                    s.galerie.cast('L')
                    if s.galerie.special <= s.now:
                        raise RuntimeError('Cible perdue en duel')
                    coups += 1
                yield
                maintenant = time.perf_counter()
                mesures.append(1000.*(maintenant-precedent))
                precedent = maintenant
                if s.pawn != p or s.pc.get_viewport_size() != vue or s.ciel.wet != float(pluie):
                    raise RuntimeError('Conditions de test instables')
            if (p.get_actor_location()-pos).length() > 5.:
                raise RuntimeError('Le personnage a quitté le repère')
            if phase == 'apres' and not getattr(s.galerie, '_astra_actif', False):
                raise RuntimeError('Repli sur le contrôleur initial')
            rapport['vues'][nom] = dict(conditions=conditions, coups=coups, **bilan(mesures))
            u.SystemLibrary.execute_console_command(s.world, 'Shot filename="' +
                                                    (dossier/(nom+'.png')).as_posix()+'"', s.pc)
            yield from attendre(1.)
            if not any(dossier.glob(nom+'*.png')):
                raise RuntimeError('Capture absente pour ' + nom)

    def tick(dt):
        try:
            if jeu._failed or time.perf_counter()-debut > 100:
                raise RuntimeError(jeu._failed or 'Délai dépassé')
            next(actions)
        except StopIteration:
            rapport['statut'] = 'réussi'
            clore()
        except Exception:
            rapport.update(statut='échec', erreur=traceback.format_exc())
            u.log_error(rapport['erreur'])
            clore()

    jeu.install()
    actions = parcours()
    handle = u.register_slate_post_tick_callback(tick)
    try:
        config.set_editor_property(option, False)
        level.editor_request_begin_play()
    except Exception:
        rapport['statut'] = 'lancement refusé'
        clore()
        raise
