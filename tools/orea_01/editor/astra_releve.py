"""Entrées manuelles dans l'éditeur d'une copie du jeu. Aucune opération à l'import."""
from pathlib import Path
import hashlib
import json
import math
import re
import time
import traceback

NIVEAU = '/Game/Orea/L_Quai'
COPIE = '/Game/Orea/Astra/L_Astra_L_Quai'
# Projets où ces scripts ont le droit de tourner, et la carte où chacun travaille. AelyraOrea-Claude a déjà le
# quai et les trois héros : ses essais se jouent sur L_Quai, que rien ici ne peut enregistrer.
CHANTIERS = {'AelyraOrea-Astra': COPIE, 'AelyraOrea-Claude': NIVEAU}


def carte_de(projet):
    """Carte de travail d'un projet, là où COPIE est demandée."""
    return CHANTIERS.get(projet.name, COPIE)


def garde(u, carte):
    rep = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
    nom = next((n for n in CHANTIERS if rep == (Path.home()/'projects'/n).resolve()), None)
    if not nom or not (rep/'AelyraOrea.uproject').is_file():
        raise RuntimeError('Ce projet ne correspond pas à la copie prévue')
    if nom == 'AelyraOrea-Astra':
        if not re.search(r'(?i)(?:^|\s)-ModelContextProtocolPort=8001(?:\s|$)', u.SystemLibrary.get_command_line()):
            raise RuntimeError('Port de la copie absent de la commande')
    elif carte != COPIE:
        # Demander l'original, c'est vouloir le dupliquer : cela ne se fait que dans la copie d'Astra.
        raise RuntimeError('Aucune carte ne se duplique dans ' + nom)
    if carte == COPIE:
        carte = CHANTIERS[nom]
    ed = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    lev = u.get_editor_subsystem(u.LevelEditorSubsystem)
    if lev.is_in_play_in_editor() or not ed.get_editor_world():
        raise RuntimeError('Éditeur hors jeu requis')
    if ed.get_editor_world().get_path_name().split('.')[0] != carte:
        raise RuntimeError('Carte attendue ' + carte)
    return rep, ed, lev


def dupliquer():
    import unreal as u
    rep, ed, _ = garde(u, NIVEAU)
    original = rep/'Content/Orea/L_Quai.umap'
    avant = hashlib.sha256(original.read_bytes()).digest()
    if u.EditorLoadingAndSavingUtils.get_dirty_map_packages():
        raise RuntimeError('Carte modifiée, interrompre la copie')
    if (rep/'Content/Orea/Astra/L_Astra_L_Quai.umap').exists() or u.EditorAssetLibrary.does_asset_exist(COPIE):
        raise RuntimeError('Copie déjà présente, ouvrir directement cette carte')
    if not u.EditorLoadingAndSavingUtils.save_map(ed.get_editor_world(), COPIE):
        raise RuntimeError('Échec de la duplication')
    if hashlib.sha256(original.read_bytes()).digest() != avant:
        raise RuntimeError('La source a changé, contrôler le fichier avant de poursuivre')
    # save_map peut sauvegarder sous le nouveau nom en gardant la source ouverte.
    if ed.get_editor_world().get_path_name().split('.')[0] == NIVEAU:
        if not u.get_editor_subsystem(u.LevelEditorSubsystem).load_level(COPIE):
            raise RuntimeError('La copie a été créée mais ne peut pas être ouverte')
    garde(u, COPIE)


def entrer(g, voie, delai=5.):
    """Valide la voie, puis rend la main jusqu'à ce que le héros soit en place.
    Selon la version du quai, le service répond dans l'appel ou à une image suivante.
    """
    g.commit()
    fin = time.perf_counter()+delai
    while g.opened or g.active != voie:
        if time.perf_counter() > fin:
            raise RuntimeError('Entrée refusée : '+voie)
        yield


def appuis(voie, lecteur='astra'):
    """Séquence latérale à vitesse stabilisée, un fichier JSON par passage, aucune sauvegarde de joueur.

    Un pied porte quand sa semelle est à moins de 2,5 cm de sa hauteur au repos, mesurée sur le sol qu'elle
    touche, et qu'il s'est arrêté : moins du tiers de l'allure du héros. La glisse est l'écart maximal, à
    plat, entre deux images d'un même appui. `lecteur='base'` mesure l'animation d'origine, pour comparer.
    """
    import unreal as u
    import orea_play as jeu
    import orea_mouvement as mouvement
    rep, ed, lev = garde(u, COPIE)
    if voie not in mouvement.PROFILS or lecteur not in ('astra', 'base'):
        raise ValueError((voie, lecteur))
    sortie = rep/'Saved/Automation'/('Appuis-'+voie+('-base-' if lecteur == 'base' else '-')+time.strftime('%Y%m%d-%H%M%S'))
    sortie.mkdir(parents=True, exist_ok=False)
    rapport = dict(voie=voie, lecteur=lecteur, statut='en cours', appuis=[], images=0, trace=[])
    debut = time.perf_counter()
    reglages = u.get_default_object(u.load_class(None, '/Script/UnrealEd.EditorPerformanceSettings'))
    option = 'bThrottleCPUWhenNotForeground'
    ancien = reglages.get_editor_property(option)

    def epreuve():
        while not jeu._session or not jeu._session.pawn:
            yield
        s = jeu._session
        if not s.galerie.opened or s.game.path is not None:
            raise RuntimeError('Menu requis et session en mémoire uniquement')
        s.galerie.select(tuple(s.galerie.roles).index(voie))
        yield from entrer(s.galerie, voie)
        p = s.pawn
        rot = u.Rotator(yaw=180., pitch=0., roll=0.)
        p.set_actor_location(u.Vector(-14300, -218, 7919), False, True)
        p.set_actor_rotation(rot, False)
        s.pc.set_control_rotation(rot)
        s.hidden = True
        s.refresh = 0.
        s.ciel.target = 0.
        s.ciel.front = 0.
        s.ciel.clock.hold = 60.
        cam = s.collection.camera
        s.pc.set_view_target_with_blend(cam, 0.)
        def lateral():
            v = p.get_actor_location()
            cam.set_actor_location_and_rotation(v + u.Vector(0, 320, -18.),
                u.Rotator(yaw=-90., pitch=-4., roll=0.), False, True)
        while time.perf_counter()-debut < 5. or p.character_movement.is_falling():
            lateral()
            yield
        g = s.galerie
        if not getattr(g, '_astra_actif', False):
            raise RuntimeError('Le lecteur de base est actif')
        pieds = g._astra.pieds
        c = g.actor.skeletal_mesh_component
        if lecteur == 'base':
            g.astra_interdit = True
            fin_attente = time.perf_counter()+1.
            while time.perf_counter() < fin_attente:
                lateral()
                yield

        def conduit():
            return bool(getattr(g, '_astra_actif', False)) == (lecteur == 'astra')

        def semelle(f):
            """Le repère du pied et sa hauteur sur le sol qu'il survole."""
            pied = c.get_socket_location(f['os'])
            hit = u.SystemLibrary.line_trace_single_by_profile(
                s.world, u.Vector(pied.x, pied.y, pied.z+60.), u.Vector(pied.x, pied.y, pied.z-90.),
                'Pawn', False, [p, g.actor], u.DrawDebugTrace.NONE, True)
            if not hit:
                raise RuntimeError('Aucun sol sous ' + f['os'])
            return pied, pied.z-hit.to_tuple()[4].z
        # Au repos, les deux semelles sont posées : leur repère dit où est le zéro.
        zeros = [semelle(f)[1] for f in pieds]
        rapport['repos_cm'] = [round(z, 2) for z in zeros]
        traces, avant = [[], []], [None, None]
        def terminer(i):
            trace = traces[i]
            if len(trace) >= 3 and trace[-1][0]-trace[0][0] >= .055:
                rapport['appuis'].append(dict(os=pieds[i]['os'], points=trace,
                                              derive_cm=mouvement.derive([pt[1:] for pt in trace])))
            traces[i] = []
        def passage(photos):
            """Dix mètres de course. Une capture fige le jeu : les photos ont donc leur propre passage."""
            p.character_movement.stop_movement_immediately()
            p.set_actor_location(depart, False, True)
            t0, image = time.perf_counter(), 0
            while depart.x-p.get_actor_location().x < 1000:
                t = time.perf_counter()-t0
                if t > (12. if photos else 6.) or s.pawn != p or not conduit():
                    raise RuntimeError('Parcours interrompu ou obstacle sur le quai')
                lateral()
                p.add_movement_input(u.Vector(-1, 0, 0), 1., False)
                pos = g.actor.get_actor_location()
                v = p.get_velocity()
                stable = (abs(v.x+s.base_speed) <= 5. and abs(v.y) < 5
                          and not p.character_movement.is_falling())
                if photos:
                    if stable and image < 5 and t > .55+.16*image:
                        fichier = (sortie/('Profil'+str(image)+'.png')).as_posix()
                        u.SystemLibrary.execute_console_command(s.world, 'Shot filename="'+fichier+'"', s.pc)
                        image += 1
                else:
                    ligne = [round(t, 4), round(pos.x, 2)]
                    for i, f in enumerate(pieds):
                        pied, hauteur = semelle(f)
                        hauteur -= zeros[i]
                        ligne += [round(pied.x, 2), round(pied.y, 2), round(hauteur, 2)]
                        ancien, avant[i] = avant[i], (t, pied.x, pied.y, hauteur)
                        arrete = (ancien is not None and t > ancien[0]
                                  and math.hypot(pied.x-ancien[1], pied.y-ancien[2])/(t-ancien[0]) < s.base_speed/3)
                        if stable and arrete and hauteur < 2.5:
                            if not traces[i] and ancien[3] < 2.5:
                                traces[i].append(list(ancien[:3]))
                            traces[i].append([t, pied.x, pied.y])
                        else:
                            terminer(i)
                    rapport['trace'].append(ligne)
                    rapport['images'] += 1
                yield
        depart = p.get_actor_location()
        yield from passage(False)
        for i in range(2):
            terminer(i)
        rapport['vitesse_cm_s'] = s.base_speed
        rapport['portee'] = round(sum(a['points'][-1][0]-a['points'][0][0] for a in rapport['appuis']), 3)
        if len(rapport['appuis']) < 4 or len({a['os'] for a in rapport['appuis']}) < 2:
            raise RuntimeError('Nombre insuffisant d’appuis mesurables')
        rapport['maximum_cm'] = max(a['derive_cm'] for a in rapport['appuis'])
        rapport['moyenne_cm'] = sum(a['derive_cm'] for a in rapport['appuis'])/len(rapport['appuis'])
        rapport['objectif'] = rapport['maximum_cm'] <= 3.
        yield from passage(True)
        if len(list(sortie.glob('Profil*.png'))) < 5:
            raise RuntimeError('Captures incomplètes')

    def fin():
        u.unregister_slate_post_tick_callback(handle)
        reglages.set_editor_property(option, ancien)
        (sortie/'mesure.json').write_text(json.dumps(rapport, ensure_ascii=False, indent=2), encoding='utf8')
        if lev.is_in_play_in_editor():
            lev.editor_request_end_play()

    def tick(dt):
        try:
            if jeu._failed or time.perf_counter()-debut > 35:
                raise RuntimeError(jeu._failed or 'Délai dépassé')
            next(actions)
        except StopIteration:
            rapport['statut'] = 'mesuré'
            fin()
        except Exception:
            rapport.update(statut='échec', erreur=traceback.format_exc())
            u.log_error(rapport['erreur'])
            fin()

    jeu.install()
    actions = epreuve()
    handle = u.register_slate_post_tick_callback(tick)
    try:
        reglages.set_editor_property(option, False)
        lev.editor_request_begin_play()
    except Exception:
        rapport['statut'] = 'lancement refusé'
        fin()
        raise
