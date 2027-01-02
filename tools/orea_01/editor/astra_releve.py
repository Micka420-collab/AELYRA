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


# Départ, cap de la course, écart entre le regard et la course, longueur : en centimètres et en degrés.
# Le héros regarde où vise la caméra, donc il court aussi de côté et à reculons. Un virage tourne autour du départ.
RUE, PARVIS = (-14300., -218., 7919.), (-14660., -35., 7919.)
TERRAINS = {'quai': (RUE, 180., 0., 1000.), 'droite': (RUE, 180., -90., 1000.), 'arriere': (RUE, 180., 180., 1000.),
            'gauche': (RUE, 180., 90., 1000.), 'diagonale': (RUE, 180., -40., 1000.), 'virage': (PARVIS, 180., 0., 1500.)}
RAYON = 260.

# Un escalier et une rampe d'essai, loin au-dessus du quai : la carte n'a pas de marches mesurables, et un décor
# qui change ferait changer la mesure. Ils sont posés hors jeu par `poser_parcours()`, jamais enregistrés.
ESSAI = (-14300., 6000., 12000.)
ELAN, MARCHES, HAUTEUR, GIRON, PENTE = 500., 30, 16., 30., 15.
LARGEUR, COTE, PALIER = 400., 900., 700.
MONTEE = MARCHES*GIRON
CRETE = COTE*math.tan(math.radians(PENTE))
TERRAINS.update(
    montee=((ESSAI[0], ESSAI[1], ESSAI[2]+92.), 0., 0., ELAN+MONTEE),
    descente=((ESSAI[0]+2.*ELAN+MONTEE, ESSAI[1], ESSAI[2]+MARCHES*HAUTEUR+92.), 180., 0., ELAN+MONTEE),
    cote=((ESSAI[0], ESSAI[1]+COTE, ESSAI[2]+92.), 0., 0., ELAN+COTE),
    pente=((ESSAI[0]+2.*ELAN+COTE, ESSAI[1]+COTE, ESSAI[2]+CRETE+92.), 180., 0., ELAN+COTE))
SUR_PARCOURS = ('montee', 'descente', 'cote', 'pente')
MARQUE_ESSAI = 'Astra_Parcours'
# Ce que fait le héros pendant sa course, et combien de temps la mesure le suit ensuite, en secondes.
GESTES = {'saut': 1.6, 'elan': 1.4, 'frappe': 1.1, 'grand': 1.2, 'arret': .9, 'pivot': 2.2}


def parcours():
    """Les blocs de l'escalier et de la rampe : centre, dimensions et tangage, en centimètres et en degrés."""
    x0, y0, z0 = ESSAI
    blocs = []
    def bloc(debut, fin, haut, y):
        epais = haut+100.
        blocs.append(((x0+(debut+fin)/2., y, z0+haut-epais/2.), (fin-debut, LARGEUR, epais), 0.))
    for y, longueur, haut in ((y0, MONTEE, MARCHES*HAUTEUR), (y0+COTE, COTE, CRETE)):
        bloc(-200., ELAN, 0., y)
        bloc(ELAN+longueur, ELAN+longueur+PALIER, haut, y)
    for n in range(MARCHES):
        bloc(ELAN+n*GIRON, ELAN+(n+1)*GIRON, (n+1)*HAUTEUR, y0)
    # La rampe : une dalle de 40 cm dont le dessus joint les deux paliers.
    a, epais = math.radians(PENTE), 40.
    blocs.append(((x0+ELAN+COTE/2.+math.sin(a)*epais/2., y0+COTE, z0+CRETE/2.-math.cos(a)*epais/2.),
                  (COTE/math.cos(a), LARGEUR, epais), PENTE))
    return blocs


def nos_blocs(u):
    return [a for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
            if MARQUE_ESSAI in [str(t) for t in a.tags]]


def poser_parcours():
    """Pose l'escalier et la rampe dans la carte ouverte, sans l'enregistrer. `retirer_parcours()` les enlève."""
    import unreal as u
    garde(u, COPIE)
    if nos_blocs(u):
        raise RuntimeError('Parcours déjà posé, lancer retirer_parcours()')
    acteurs, cube = u.get_editor_subsystem(u.EditorActorSubsystem), u.load_asset('/Engine/BasicShapes/Cube')
    if not cube:
        raise RuntimeError('Cube du moteur introuvable')
    for n, (centre, dims, tangage) in enumerate(parcours()):
        a = acteurs.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*centre), u.Rotator(pitch=tangage))
        # L'étiquette d'abord : un bloc posé à moitié doit pouvoir être retiré.
        a.tags = [MARQUE_ESSAI]
        a.set_actor_label(MARQUE_ESSAI+str(n))
        a.static_mesh_component.set_static_mesh(cube)
        a.static_mesh_component.set_collision_profile_name('BlockAll')
        a.set_actor_scale3d(u.Vector(*(d/100. for d in dims)))
    return n+1


def retirer_parcours():
    import unreal as u
    garde(u, COPIE)
    acteurs, blocs = u.get_editor_subsystem(u.EditorActorSubsystem), nos_blocs(u)
    for a in blocs:
        if not acteurs.destroy_actor(a):
            raise RuntimeError('Bloc impossible à retirer')
    return len(blocs)


class Semelles:
    """Ce que font les deux pieds, image après image. Aucune dépendance à Unreal.

    `appuis` : le pied s'est arrêté au sol, et la glisse est l'écart le plus grand entre deux de ses images.
    `trainees` : le chemin parcouru par un pied qui touche le sol, arrêté ou non. Un pied qui patine trop vite
    pour compter comme un appui ne se voit que là.
    """
    SOL = 2.5

    def __init__(self, noms, allure, derive):
        self.noms, self.allure, self.derive = noms, allure, derive
        self.avant, self.traces, self.contact = [None]*len(noms), [[] for _ in noms], [None]*len(noms)
        self.appuis, self.trainees = [], []

    def image(self, t, pieds, compte=True, phase='course'):
        """`pieds` : pour chaque pied, le talon puis la pointe, chacun en x, y et hauteur sur son sol."""
        for i, vus in enumerate(pieds):
            ancien, self.avant[i] = self.avant[i], (t, vus)
            k = min((0, 1), key=lambda n: vus[n][2])
            x, y, hauteur = vus[k]
            if ancien is None or t <= ancien[0]:
                self.terminer(i)
                continue
            t1, (x1, y1, h1) = ancien[0], ancien[1][k]
            pas, trace = math.hypot(x-x1, y-y1), self.traces[i]
            if compte and hauteur < self.SOL and pas/(t-t1) < self.allure/3:
                # L'image d'avant compte aussi, pour le contact qui commence.
                if h1 < self.SOL and (not trace or trace[-1][3] != k):
                    trace.append([t1, x1, y1, k])
                trace.append([t, x, y, k])
                self.phase = phase
            else:
                self.terminer(i)
            if compte and hauteur < self.SOL:
                c = self.contact[i] = self.contact[i] or dict(os=self.noms[i], debut=t, phase=phase, chemin_cm=0.)
                c['chemin_cm'] += pas if h1 < self.SOL else 0.
                c['fin'] = t
            elif self.contact[i]:
                self.trainees.append(self.contact[i])
                self.contact[i] = None

    def terminer(self, i):
        """Chaque point vaut (instant, x, y, contact) : 0 pour le talon, 1 pour la pointe."""
        trace = self.traces[i]
        if len(trace) >= 3 and trace[-1][0]-trace[0][0] >= .055:
            parts = [[pt[1:3] for pt in trace if pt[3] == k] for k in (0, 1)]
            parts = [self.derive(part) if len(part) > 1 else 0. for part in parts]
            self.appuis.append(dict(os=self.noms[i], points=trace, talon_pointe_cm=parts, derive_cm=sum(parts),
                                    phase=self.phase))
        self.traces[i] = []

    def clore(self):
        for i in range(len(self.noms)):
            self.terminer(i)
            if self.contact[i]:
                self.trainees.append(self.contact[i])
                self.contact[i] = None


def resume(semelles):
    """Par phase : glisse moyenne et pire des appuis, plus long chemin d'un pied au sol."""
    rendu = {}
    for phase in sorted({a['phase'] for a in semelles.appuis+semelles.trainees}):
        glisses = [a['derive_cm'] for a in semelles.appuis if a['phase'] == phase]
        chemins = [c['chemin_cm'] for c in semelles.trainees if c['phase'] == phase]
        rendu[phase] = dict(appuis=len(glisses), moyenne_cm=round(sum(glisses)/len(glisses), 2) if glisses else None,
                            pire_cm=round(max(glisses), 2) if glisses else None,
                            trainee_cm=round(max(chemins), 2) if chemins else None)
    return rendu


def secousse(hauteurs):
    """Plus grand à-coup vertical du bassin, en cm : l'écart d'une image à la ligne droite des deux précédentes."""
    return max((abs(c-2.*b+a) for a, b, c in zip(hauteurs, hauteurs[1:], hauteurs[2:])), default=0.)


def appuis(voie, lecteur='astra', terrain='quai', geste=None):
    """Séquence latérale à vitesse stabilisée, un fichier JSON par passage, aucune sauvegarde de joueur.

    `geste` demande un saut, un élan, une frappe, un grand geste, un arrêt ou un demi-tour sur place au milieu de
    la course : `phases` compare alors avant et après. `terrain` en SUR_PARCOURS demande `poser_parcours()`.

    Un pied porte sur le plus bas de ses deux points de contact, talon ou pointe, quand ce point est à moins
    de 2,5 cm de sa hauteur au repos, mesurée sur le sol qu'il touche, et qu'il s'est arrêté : moins du tiers
    de l'allure du héros. La glisse d'un appui est l'écart maximal, à plat, entre deux images d'un même point ;
    celles du talon et de la pointe s'ajoutent. `lecteur='base'` mesure l'animation d'origine, pour comparer.
    `enfoncement_cm` est la plus grande profondeur d'un de ces points sous le sol, sur toutes les images.
    """
    import unreal as u
    import orea_play as jeu
    import orea_mouvement as mouvement
    rep, ed, lev = garde(u, COPIE)
    if (voie not in mouvement.PROFILS or lecteur not in ('astra', 'base') or terrain not in TERRAINS
            or geste not in (None, *GESTES)):
        raise ValueError((voie, lecteur, terrain, geste))
    if terrain in SUR_PARCOURS and len(nos_blocs(u)) != len(parcours()):
        raise RuntimeError('Lancer poser_parcours() avant cette mesure')
    lieu, cap, regard, longueur = TERRAINS[terrain]
    sens = math.cos(math.radians(cap)), math.sin(math.radians(cap))
    nom = '-'.join(['Appuis', voie]+['base']*(lecteur == 'base')+[terrain]*(terrain != 'quai')
                   +[geste]*(geste is not None))
    sortie = rep/'Saved/Automation'/(nom+'-'+time.strftime('%Y%m%d-%H%M%S'))
    sortie.mkdir(parents=True, exist_ok=False)
    rapport = dict(voie=voie, lecteur=lecteur, terrain=terrain, geste=geste, statut='en cours', appuis=[], images=0, trace=[])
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
        rot = u.Rotator(yaw=cap+regard, pitch=0., roll=0.)
        p.set_actor_location(u.Vector(*lieu), False, True)
        p.set_actor_rotation(rot, False)
        s.pc.set_control_rotation(rot)
        s.hidden = True
        s.refresh = 0.
        s.ciel.target = 0.
        s.ciel.front = 0.
        s.ciel.clock.hold = 60.
        cam = s.collection.camera
        s.pc.set_view_target_with_blend(cam, 0.)
        regard_voulu = [rot]
        def lateral():
            v = p.get_actor_location()
            # À hauteur de genou et tout près : plus loin, les poteaux de l'auvent passent devant les pieds.
            cam.set_actor_location_and_rotation(v + u.Vector(sens[1]*150., -sens[0]*150., -30.),
                u.Rotator(yaw=cap+90., pitch=-12., roll=0.), False, True)
            # Le héros suit la visée : une souris qui bouge pendant la mesure le ferait pivoter.
            s.pc.set_control_rotation(regard_voulu[0])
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
            """Le talon puis la pointe : place affichée et hauteur sur le sol survolé, zéro quand ils sont posés."""
            vus = []
            for point, repos in zip(mouvement.contacts(u, c, f)[1:], (0., f['hauteur_pointe'])):
                # Dans un escalier, le pied qui revient passe à plus d'un mètre au-dessus des marches d'en bas.
                sol = mouvement.plancher(u, s.world, point.x, point.y, point.z, [p, g.actor], 60., 220.)
                if sol is None:
                    raise RuntimeError('Aucun sol sous ' + f['os'])
                vus.append((point.x, point.y, point.z-sol-repos))
            return vus

        def chemin(v):
            """Distance parcourue et direction à prendre. Le virage est un tour de rayon constant."""
            if terrain != 'virage':
                return (v.x-depart.x)*sens[0]+(v.y-depart.y)*sens[1], sens
            x, y = v.x-depart.x, v.y-depart.y
            loin = math.hypot(x, y)
            # Le cercle se rejoint depuis son centre, puis se tient : vers le dehors quand on est trop près.
            if loin < 1.:
                return 0., sens
            vers = max(-1., min(1., (RAYON-loin)/120.))
            a, b = x/loin, y/loin
            bord = math.sqrt(1.-.9*vers*vers)
            dx, dy = a*vers-b*bord, b*vers+a*bord
            n = math.hypot(dx, dy)
            return couru[0], (dx/n, dy/n)
        rapport['repos_cm'] = [[round(v[2], 2) for v in semelle(f)] for f in pieds]
        rapport['attache'] = lecteur == 'astra' and all(a.attache for a in g._astra.ancres)
        semelles = Semelles([f['os'] for f in pieds], s.base_speed, mouvement.derive)
        bassin = []
        def lancer():
            """Le même appel que le jeu pour chaque geste. Le clip d'attaque passe par l'emplacement du lecteur."""
            if geste == 'saut':
                p.jump()
            elif geste == 'elan':
                # L'élan de Yin, touche X.
                f = p.get_actor_forward_vector()
                p.launch_character(u.Vector(f.x*1130., f.y*1130., 165.), True, True)
            elif geste == 'frappe':
                if not g._astra.instance.play_slot_animation_as_dynamic_montage(
                        g.anim[voie][5], 'UpperBody', .065, mouvement.REPRISE, 1., 1):
                    raise RuntimeError('Frappe refusée')
            elif geste == 'grand':
                # La galerie lit cette échéance pour jouer le geste de la touche L.
                g.special = s.now+.71
        def passage(photos):
            """Dix mètres de course. Une capture fige le jeu : les photos ont donc leur propre passage."""
            p.character_movement.stop_movement_immediately()
            p.set_actor_location(depart, False, True)
            t0, image, lance = time.perf_counter(), 0, None
            couru[0], dernier = 0., depart
            regard_voulu[0] = rot
            while True:
                ici = p.get_actor_location()
                couru[0] += math.hypot(ici.x-dernier.x, ici.y-dernier.y)
                dernier = ici
                fait, vers = chemin(ici)
                t = time.perf_counter()-t0
                if geste is None and fait >= longueur or lance is not None and t-lance > GESTES[geste]+photos:
                    break
                if t > (12. if photos else 6.) or s.pawn != p or not conduit():
                    raise RuntimeError('Parcours interrompu ou obstacle sur le quai')
                if geste and lance is None and (t > .5 if geste == 'pivot' else fait >= 400.):
                    lance = t
                    lancer()
                if geste == 'pivot' and lance is not None:
                    # Un demi-tour de la visée en une demi-seconde, comme à la souris.
                    regard_voulu[0] = u.Rotator(yaw=cap+regard+180.*min(1., (t-lance)/.5), pitch=0., roll=0.)
                lateral()
                if geste != 'pivot' and not (geste == 'arret' and lance is not None):
                    p.add_movement_input(u.Vector(vers[0], vers[1], 0), 1., False)
                pos = g.actor.get_actor_location()
                v = p.get_velocity()
                # Lancé, et dans la direction demandée. Les marches ralentissent un peu le héros.
                marge = 15.*(terrain == 'virage')+60.*(terrain in SUR_PARCOURS)
                stable = (abs(v.x*vers[0]+v.y*vers[1]-s.base_speed) <= 5.+marge
                          and not p.character_movement.is_falling())
                if terrain in SUR_PARCOURS:
                    stable = stable and ELAN <= fait
                elif lance is not None:
                    stable = not p.character_movement.is_falling()
                if photos:
                    if (stable or lance is not None) and image < 5 and (
                            t > .55+.16*image if geste is None else lance is not None and t > lance+.05+.16*image):
                        fichier = (sortie/('Profil'+str(image)+'.png')).as_posix()
                        u.SystemLibrary.execute_console_command(s.world, 'Shot filename="'+fichier+'"', s.pc)
                        image += 1
                else:
                    ligne, releves = [round(t, 4), round(pos.x, 2)], []
                    en_l_air = p.character_movement.is_falling()
                    for i, f in enumerate(pieds):
                        # En l'air, le sol peut être hors de portée : le pied ne touche rien.
                        vus = [(0., 0., 99.)]*2 if en_l_air else semelle(f)
                        releves.append(vus)
                        ligne += [round(v, 2) for vu in vus for v in vu]
                        rapport['enfoncement_cm'] = max(rapport['enfoncement_cm'], *(-vu[2] for vu in vus))
                        if lecteur == 'astra':
                            # Ce que fait l'ancrage : poids donné à la cible, et point tenu ou non.
                            ligne += [round(g._astra.poids[i], 2), g._astra.ancres[i].porteur
                                      if g._astra.ancres[i].point else None]
                    semelles.image(t, releves, stable, 'course' if lance is None else geste)
                    if stable:
                        bassin.append(c.get_socket_location('pelvis').z)
                    rapport['trace'].append(ligne)
                    rapport['images'] += 1
                yield
        depart, couru = p.get_actor_location(), [0.]
        rapport['enfoncement_cm'] = 0.
        yield from passage(False)
        semelles.clore()
        rapport.update(appuis=semelles.appuis, trainees=semelles.trainees, phases=resume(semelles),
                       secousse_cm=round(secousse(bassin), 2), images_au_sol=len(bassin))
        rapport['vitesse_cm_s'] = s.base_speed
        rapport['portee'] = round(sum(a['points'][-1][0]-a['points'][0][0] for a in rapport['appuis']), 3)
        if geste is None and len(rapport['appuis']) < 4 or not rapport['appuis'] or len({a['os'] for a in rapport['appuis']}) < 2:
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
