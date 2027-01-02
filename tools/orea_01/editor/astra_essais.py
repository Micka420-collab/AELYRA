"""Oréa • essais en jeu des emplacements d'animation, du quai vivant et de ses profils graphiques.

Dans Unreal, L_Quai ouverte et hors jeu :
    import astra_essais as e
    e.emplacements()   # un geste dans « UpperBody » puis « DefaultSlot », au repos, en course, en tournant, en l'air
    e.port()           # effets et sons du port à chaque heure et sous chaque profil, puis fermeture en pleine partie

Chaque essai joue seul et écrit Saved/Automation/Essai-<nom>.json, avec ses captures dans Saved/Screenshots/astra/.
Aucune sauvegarde de joueur, aucune carte ni aucun asset enregistré.
"""
from pathlib import Path
import json
import math
import time
import traceback

from astra_releve import COPIE, entrer, garde

DEPART = (-14300., -218., 7919.)
# Un geste du haut du corps laisse aux jambes au moins cette part de leur course.
JAMBES = .75
OS = ('foot_l', 'foot_r', 'hand_r', 'head')
RECUL = (-500., -80., 20.)       # place de la caméra autour du héros, en cm


def etendue(points):
    """Plus grand écart entre deux positions, en cm."""
    return max((math.dist(a, b) for i, a in enumerate(points) for b in points[i+1:]), default=0.)


def bilan(images):
    """Résumé d'une phase : amplitude de chaque os autour du héros, emplacements vus, appui au sol."""
    if len(images) < 8:
        raise ValueError('Phase trop courte')
    pas = max(1, len(images)//60)
    r = {os: round(etendue([i[os] for i in images[::pas]]), 1) for os in OS}
    r.update(images=len(images), vitesse=round(sum(i['vitesse'] for i in images)/len(images)),
             air=sum(i['air'] for i in images), poids=round(max(i['poids'] for i in images), 2),
             UpperBody=sum(i['UpperBody'] for i in images), DefaultSlot=sum(i['DefaultSlot'] for i in images),
             clips=sorted({i['clip'] for i in images}))
    return r


def juger(phases):
    """Ce qui ne va pas dans les phases d'un héros. Liste vide si tout est juste."""
    p, fautes = phases, []
    def exiger(ok, motif):
        if not ok:
            fautes.append(motif)
    jambes = lambda nom: min(p[nom]['foot_l'], p[nom]['foot_r'])
    exiger(jambes('course') > 40., 'les jambes ne courent pas')
    exiger(p['course']['UpperBody'] == p['course']['DefaultSlot'] == 0, 'geste resté actif avant l’essai')
    for nom in ('course + haut', 'virage + haut'):
        exiger(p[nom]['UpperBody'] > 5, nom + ' : geste non joué')
        exiger(jambes(nom) >= JAMBES*jambes(nom.replace(' + haut', '')), nom + ' : les jambes s’arrêtent')
    exiger(jambes('repos + haut') < 25., 'repos + haut : les pieds glissent')
    exiger(p['repos + haut']['hand_r'] > p['repos']['hand_r']+5., 'repos + haut : le bras ne bouge pas')
    exiger(p['saut + haut']['air'] > 5 and p['saut + haut']['UpperBody'] > 5, 'saut + haut : pas en même temps')
    exiger(any(c.startswith('Jump') for c in p['saut + haut']['clips']), 'saut + haut : pas de pose de saut')
    exiger(p['repos + corps']['DefaultSlot'] > 5, 'repos + corps : geste non joué')
    exiger(jambes('après') >= JAMBES*jambes('course') and p['après']['DefaultSlot'] == 0, 'la course ne reprend pas')
    return fautes


def manquants(vie):
    """Ce qui a manqué au port pendant une scène. Sans ses effets ou ses sons, une scène ne prouve rien."""
    vie = vie or {}
    fautes = [partie+' arrêtés' for partie in ('sons', 'effets') if partie not in vie]
    return fautes+[partie+' absents : '+', '.join(vie[partie]['absents']) for partie in ('sons', 'effets')
                   if vie.get(partie, {}).get('absents')]


def derouler(nom, epreuve, limite):
    """Lance une partie, conduit l'épreuve image par image, referme tout et écrit le rapport."""
    import unreal as u
    import orea_play as jeu
    rep, _, niveau = garde(u, COPIE)
    captures = rep/'Saved/Screenshots/astra'
    captures.mkdir(parents=True, exist_ok=True)
    fichier = rep/'Saved/Automation'/('Essai-'+nom+'.json')
    fichier.parent.mkdir(parents=True, exist_ok=True)
    rapport = dict(statut='En cours', captures=[])
    ecrire = lambda: fichier.write_text(json.dumps(rapport, ensure_ascii=False, indent=1), encoding='utf-8')
    reglages = u.get_default_object(u.load_class(None, '/Script/UnrealEd.EditorPerformanceSettings'))
    option = 'bThrottleCPUWhenNotForeground'
    ancien = reglages.get_editor_property(option)
    debut = time.perf_counter()

    def capturer(titre):
        f = captures/(titre+'.png')
        f.unlink(missing_ok=True)
        u.SystemLibrary.execute_console_command(jeu._session.world, 'Shot filename="'+f.as_posix()+'" -nosuffix',
                                                jeu._session.pc)
        rapport['captures'].append(f.name)

    def partie():
        while not jeu._session or not jeu._session.pawn:
            yield
        if not jeu._session.galerie.opened or jeu._session.game.path is not None:
            raise RuntimeError('Menu requis et session en mémoire uniquement')
        yield from epreuve(u, jeu, rapport, capturer)

    def finir(statut):
        u.unregister_slate_post_tick_callback(poignee)
        reglages.set_editor_property(option, ancien)
        rapport.update(statut=statut, duree_s=round(time.perf_counter()-debut, 1))
        ecrire()
        if niveau.is_in_play_in_editor():
            niveau.editor_request_end_play()

    def image(dt):
        try:
            if jeu._failed or time.perf_counter()-debut > limite:
                raise RuntimeError(jeu._failed or 'Délai dépassé')
            next(actions)
        except StopIteration:
            finir('Écarts' if rapport.get('fautes') else 'Réussi')
        except Exception:
            rapport['motif'] = traceback.format_exc()
            u.log_error(rapport['motif'])
            finir('Échec')

    ecrire()
    jeu.install()
    actions = partie()
    poignee = u.register_slate_post_tick_callback(image)
    try:
        reglages.set_editor_property(option, False)
        niveau.editor_request_begin_play()
    except Exception:
        finir('Échec')
        raise


def attendre(secondes):
    fin = time.perf_counter()+secondes
    while time.perf_counter() < fin:
        yield


def placer(u, s, lieu=DEPART, cap=180.):
    r = u.Rotator(yaw=cap, pitch=0., roll=0.)
    s.pawn.character_movement.stop_movement_immediately()
    s.pawn.set_actor_location(u.Vector(*lieu), False, True)
    s.pawn.set_actor_rotation(r, False)
    s.pc.set_control_rotation(r)


def releve(s):
    """Une image du héros : os autour de lui, vitesse, emplacements actifs."""
    g = s.galerie
    a, c = g._astra, g.actor.skeletal_mesh_component
    base, v = g.actor.get_actor_location(), s.pawn.get_velocity()
    def os(nom):
        p = c.get_socket_location(nom)
        return p.x-base.x, p.y-base.y, p.z-base.z
    return dict({nom: os(nom) for nom in OS}, vitesse=math.hypot(v.x, v.y), clip=a.pilote.clip,
                air=s.pawn.character_movement.is_falling(), poids=max(a.poids),
                UpperBody=a.instance.is_slot_active('UpperBody'), DefaultSlot=a.instance.is_slot_active('DefaultSlot'))


def emplacements(voies=('Kwang', 'Yin', 'Voyageur')):
    """Ce que l'attaque pourra faire : jouer un geste sans arrêter les jambes, ou prendre tout le corps."""
    def phase(u, s, duree, geste=None, marche=None, saut=False, avant=None, capture=None):
        """Images d'une phase. « marche » rend la direction voulue selon le temps écoulé."""
        g, images, joue, prise = s.galerie, [], False, False
        lancement = .55 if marche else .15
        t, avant_t = 0., time.perf_counter()
        while True:
            # Une capture fige le jeu un instant : ce temps-là ne compte pas dans la phase.
            maintenant = time.perf_counter()
            t, avant_t = t+min(maintenant-avant_t, .05), maintenant
            if t > lancement+duree:
                return images
            if marche:
                x, y = marche(t)
                s.pawn.add_movement_input(u.Vector(x, y, 0.), 1., False)
            if t > lancement and not joue:
                joue = True
                if saut:
                    s.pawn.launch_character(u.Vector(0., 0., 620.), False, True)
                if geste:
                    clip = g.anim[g.active][geste[1]]
                    if not g._astra.instance.play_slot_animation_as_dynamic_montage(clip, geste[0], .08, .15, 1., 1):
                        raise RuntimeError('Geste refusé : '+geste[0])
            if avant:
                avant()
            if capture and not prise and t > lancement+.4*duree:
                prise = True
                capture()
            yield
            if not g._astra_actif:
                raise RuntimeError('Le lecteur de base a repris la main')
            if t > lancement+.08:
                images.append(releve(s))

    def epreuve(u, jeu, rapport, capturer):
        s = jeu._session
        rapport.update(heros={}, fautes=[])
        cam = s.collection.camera
        def profil():
            v = s.pawn.get_actor_location()
            # De trois quarts face, devant lui dans la rue : aucun pilier ne passe entre la caméra et le héros.
            dx, dy, dz = RECUL
            cam.set_actor_location_and_rotation(v+u.Vector(dx, dy, dz), u.Rotator(
                yaw=math.degrees(math.atan2(-dy, -dx)), pitch=math.degrees(math.atan2(-dz, math.hypot(dx, dy))),
                roll=0.), False, True)
        tout_droit = lambda t: (-1., 0.)
        # Un tour en deux secondes : les quatre directions se suivent sans quitter le parvis.
        cercle = lambda t: (-math.cos(math.pi*t), -math.sin(math.pi*t))
        for voie in voies:
            if not s.galerie.opened:
                s.galerie.open()
                yield from attendre(.6)
            s.galerie.select(tuple(s.galerie.roles).index(voie))
            yield from entrer(s.galerie, voie)
            s.ciel.clock.hold, s.ciel.target, s.ciel.front = 120., 0., 0.
            s.hidden = True
            yield from attendre(1.5)
            s.pc.set_view_target_with_blend(cam, 0.)
            phases = {}
            suite = (('repos', 1.2, None, None, False), ('repos + haut', 1., ('UpperBody', 5), None, False),
                     ('course', 1.4, None, tout_droit, False), ('course + haut', 1.2, ('UpperBody', 5), tout_droit, False),
                     ('virage', 1.5, None, cercle, False), ('virage + haut', 1.5, ('UpperBody', 6), cercle, False),
                     ('saut + haut', .9, ('UpperBody', 5), None, True), ('repos + corps', 1., ('DefaultSlot', 7), None, False),
                     ('après', 1.4, None, tout_droit, False))
            for nom, duree, geste, marche, saut in suite:
                placer(u, s)
                yield from attendre(.7)
                titre = voie+'-'+nom.replace(' + ', '-').replace('è', 'e')
                images = yield from phase(u, s, duree, geste, marche, saut, profil,
                                          (lambda titre=titre: capturer(titre)) if '+' in nom or nom == 'course' else None)
                phases[nom] = bilan(images)
            rapport['heros'][voie] = phases
            rapport['fautes'] += [voie+' • '+f for f in juger(phases)]
            s.pc.set_view_target_with_blend(s.pawn, 0.)
            yield from attendre(.3)

    derouler('emplacements', epreuve, 150.)


# Nom, place, cap, heure, pluie et eau restée au sol : ce que chaque effet demande pour se montrer.
SCENES = (
    ('aube-ponton', (-14970., 750., 7919.), 90., 5.6, 0., 0.), ('jour-rue', (-14660., -35., 7919.), 180., 12., 0., 0.),
    ('pluie-rue', (-14660., -35., 7919.), 180., 12., 1., 1.), ('nuit-foyer', (-15370., -700., 7919.), -90., 0., 0., .9),
    ('apres-pluie', (-14660., -35., 7919.), 180., 13., 0., .9),
)


def port():
    """Le quai vivant : ce qui s'entend et se voit à chaque scène, puis ce qui reste après l'arrêt du port."""
    def epreuve(u, jeu, rapport, capturer):
        s = jeu._session
        rapport.update(scenes={}, fautes=[])
        yield from entrer(s.galerie, 'Kwang')
        s.hidden = True
        for nom, lieu, cap, heure, pluie, eau in SCENES:
            placer(u, s, lieu, cap)
            c = s.ciel
            c.clock.transition = None
            c.clock.hour, c.clock.weather, c.clock.hold, c.clock.fast = heure, 0., 900., False
            c.target, c.front, c.mouille = pluie, 0., eau
            # L'horloge arrêtée ne refait pas la lumière d'elle-même.
            c._light(True)
            yield from attendre(7.)
            capturer('port-'+nom)
            yield from attendre(.8)
            rapport['scenes'][nom] = s.port.bilan() if s.port else None
            rapport['fautes'] += [nom+' : '+f for f in manquants(rapport['scenes'][nom])]
        port, sortie = s.port, s.port.parties['sons'].sortie
        boucles = [*s.port.parties['sons'].boucles.values(), *sortie.tenus]
        port.fermer()
        yield from attendre(.5)
        reste = [c for c in boucles if sortie.vivant(c) and c.is_playing()]
        visibles = [a.get_actor_label() for a in u.GameplayStatics.get_all_actors_of_class(s.world, u.StaticMeshActor)
                    if any(str(t).startswith('Ambiance_Astra') for t in a.tags) and not a.get_editor_property('hidden')]
        rapport['apres_fermeture'] = dict(sons_coupes=len(boucles), sons_restants=len(reste), effets_visibles=visibles)
        if reste or visibles:
            rapport['fautes'].append('le port laisse quelque chose derrière lui')

    derouler('port', epreuve, 120.)
