"""Oréa • mesures PIE dans une copie du jeu exclusivement, hors sauvegarde des joueurs."""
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
# Le lecteur que chaque passage doit exercer du début à la fin.
LECTEURS = {'avant': 'base', 'apres': 'astra'}
# Temps laissé au service du quai pour répondre à une technique, en secondes.
REPONSE = .5
# La première vue charge encore ses textures et ses ombres : sans attente, elle paraît plus lente qu'elle n'est.
CHAUFFE = 12.


def bilan(intervalles):
    """Durées en ms. Rang supérieur pour le 95e centile, pauses comprises."""
    if len(intervalles) < 60 or any(not math.isfinite(x) or x <= 0 for x in intervalles):
        raise ValueError('Échantillon incomplet')
    n = len(intervalles)
    return dict(n=n, moyenne=statistics.fmean(intervalles),
                p95=sorted(intervalles)[math.ceil(.95*n)-1],
                maximum=max(intervalles), sup50=sum(x > 50 for x in intervalles))


def lecteur(u, g):
    """Le lecteur qui anime vraiment le héros : l'état annoncé doit s'accorder avec le mode du composant."""
    if getattr(g, '_astra_echec', False):
        return 'repli'
    actif = bool(getattr(g, '_astra_actif', False))
    mode = g.actor.skeletal_mesh_component.get_animation_mode()
    if mode == (u.AnimationMode.ANIMATION_BLUEPRINT if actif else u.AnimationMode.ANIMATION_SINGLE_NODE):
        return 'astra' if actif else 'base'
    return 'indéterminé'


def controler_lecteur(phase, nom, images, pas):
    """`pas` compte les images conduites par Astra. Une image d'écart vient de l'ordre des rappels."""
    if nom != LECTEURS[phase]:
        raise RuntimeError(f'Passage {phase} joué par le lecteur {nom}, attendu {LECTEURS[phase]}')
    if (pas != 0) if phase == 'avant' else abs(images-pas) > 1:
        raise RuntimeError(f'Passage {phase} : {pas} images conduites par Astra sur {images}')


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
        if (a.get('lecteur'), b.get('lecteur')) != (LECTEURS['avant'], LECTEURS['apres']):
            raise ValueError(f"{nom} : lecteurs {a.get('lecteur')} puis {b.get('lecteur')}, rien à comparer")
        resultat[nom] = {k: 100*(b[k]/a[k]-1) for k in ('moyenne', 'p95')}
    return resultat


def verifier(u):
    from astra_releve import garde
    projet, _, level = garde(u, CARTE)
    return projet, level


def tenir_rivaux(u, s):
    """Le garde de cendre tourne autour du joueur et sort de sa vue avant la mesure : il reste ici à sa place."""
    rivaux = [a for a in u.GameplayStatics.get_all_actors_of_class(s.world, u.Character)
              if a.get_actor_label().startswith('Duel_')]
    for a in rivaux:
        a.character_movement.stop_movement_immediately()
        a.character_movement.disable_movement()
    return len(rivaux)


def mesurer(phase):
    import unreal as u
    import orea_play as jeu
    from astra_releve import entrer, carte_de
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
        # La référence reste mesurable quand le raccord est déjà posé.
        s.galerie.astra_interdit = phase == 'avant'
        yield from entrer(s.galerie, 'Kwang')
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
            tenus = tenir_rivaux(u, s) if nom == 'duel' else 0
            yield from attendre(4. if rapport['vues'] else CHAUFFE)
            if s.ciel.wet != float(pluie):
                raise RuntimeError('État météo incorrect')
            # Sol trempé sous la pluie, sec sinon : un sol qui sèche changerait l'image d'une mesure à l'autre.
            s.ciel.mouille = float(pluie)
            vue = s.pc.get_viewport_size()
            pos = p.get_actor_location()
            conditions = dict(carte=carte_de(projet), position=[round(v, 1) for v in (pos.x, pos.y, pos.z)],
                              yaw=yaw, pluie=pluie, profil=s.ciel.grade, taille=list(vue),
                              gpu=gpu, heure=s.ciel.clock.hour, rivaux_immobiles=tenus)
            mesures = []
            coups, tir = 0, None
            attendu = LECTEURS[phase]
            pas = getattr(s.galerie, '_astra_pas', 0)
            depart = precedent = time.perf_counter()
            while precedent - depart < 8.:
                if nom == 'duel' and coups < 2 and precedent - depart >= (.2, 7.4)[coups]:
                    s.galerie.cast('L')
                    coups, tir = coups+1, precedent
                if tir is not None:
                    if s.galerie.special > s.now:
                        tir = None
                    elif precedent-tir > REPONSE:
                        raise RuntimeError('Cible perdue en duel')
                yield
                maintenant = time.perf_counter()
                mesures.append(1000.*(maintenant-precedent))
                precedent = maintenant
                if s.pawn != p or s.pc.get_viewport_size() != vue or s.ciel.wet != float(pluie):
                    raise RuntimeError('Conditions de test instables')
                if lecteur(u, s.galerie) != attendu:
                    raise RuntimeError('Lecteur changé pendant la mesure : ' + lecteur(u, s.galerie))
            if tir is not None:
                raise RuntimeError('Cible perdue en duel')
            if (p.get_actor_location()-pos).length() > 5.:
                raise RuntimeError('Le personnage a quitté le repère')
            joue = lecteur(u, s.galerie)
            pas = getattr(s.galerie, '_astra_pas', 0)-pas
            controler_lecteur(phase, joue, len(mesures), pas)
            rapport['vues'][nom] = dict(conditions=conditions, coups=coups, lecteur=joue, pas_astra=pas,
                                        **bilan(mesures))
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
