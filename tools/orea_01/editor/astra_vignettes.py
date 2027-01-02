"""Astra • planches d'images des gestes candidats, pour choisir à l'œil ceux des habitants du quai.

Dans Unreal, L_Quai ouverte et hors jeu :
    import astra_vignettes as v
    v.relever()        # fiche technique de chaque clip, dans Saved/Automation/Gestes-releve.json
    v.lancer()         # joue seul, environ trois minutes : six poses par clip, dans Saved/Screenshots/gestes/

Hors d'Unreal, avec Pillow :
    python astra_vignettes.py DOSSIER_DES_CAPTURES      # une planche par corps, planche-<corps>.jpg
    python astra_vignettes.py DOSSIER 13 404 3053 1907  # la même, réduite à la vue du jeu dans l'éditeur

Rien n'est enregistré : ni carte, ni asset. Les poses sont prises dans la partie, sur les deux gardes du quai. Les images
montrent des personnages Epic : elles restent sur le poste et n'entrent pas dans le dépôt public.
"""
import json
import math
from pathlib import Path
import sys

NIVEAU = '/Game/Orea/L_Quai'
PROJETS = ('AelyraOrea-Claude', 'AelyraOrea-Astra')
SERIE = 'gestes'
POSES = 6
POSTES = {'Kwang': 'Lame', 'Yin': 'Courant'}
# Le premier clip est le repos, repère de cadrage et de comparaison. Les autres sont tous ceux du pack qui
# peuvent convenir à un habitant, retenus ou non dans orea_habitants.CLIPS.
CANDIDATS = {
    'Kwang': ('Idle', 'Emote_DeepBreath', 'Emote_RallyUp', 'Emote_SwordPoint_M1', 'Emote_Laugh', 'Idle_Noise',
              'Idle_TravelMode', 'LevelStart', 'Turn_Left_90', 'Turn_Right_90'),
    'Yin': ('Idle_Combat', 'Emote_Waiting', 'Emote_WannaPlay', 'Emote_SquashBug', 'Emote_WhipCrack', 'Emote_Indie',
            'Level_Start', 'Yin_PortraitPose1', 'Idle_90_Turn_Left', 'Idle_90_Turn_Right'),
}


def instants(duree, n=POSES):
    """Du début à la fin, sans la toute dernière image, que certains clips laissent vide."""
    return [duree*(.02+.96*i/(n-1)) for i in range(n)]


def avis(fiche):
    """Ce qui empêche un clip de servir à un habitant, puis ce qu'il faut regarder. Listes vides si tout va bien."""
    if fiche.get('absent'):
        return ['absent du projet'], []
    refus = [motif for cle, motif in (('squelette', 'autre squelette'), ('additif', 'clip additif')) if fiche[cle]]
    reserves = []
    if fiche['duree'] < .8 or fiche['duree'] > 14.:
        reserves.append(f"durée {fiche['duree']:.1f} s")
    if fiche['racine']:
        reserves.append('déplacement de racine, ignoré en jeu')
    for cle, limite, texte in (('depart_cm', 8., 'pieds au départ à {:.0f} cm du repos'),
                               ('arrivee_cm', 8., 'pieds à la fin à {:.0f} cm du repos'),
                               ('trajet_cm', 25., 'pieds parcourant {:.0f} cm')):
        if fiche.get(cle, 0.) > limite:
            reserves.append(texte.format(fiche[cle]))
    return refus, reserves


def voisins():
    """Rend importables les scripts posés à côté de celui-ci."""
    ici = str(Path(__file__).resolve().parent)
    if ici not in sys.path:
        sys.path.insert(0, ici)


def garde(u):
    """Une des deux copies de travail, sur L_Quai, hors jeu. L'original n'est jamais ouvert ici."""
    rep = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
    if rep not in [(Path.home()/'projects'/p).resolve() for p in PROJETS] or not (rep/'AelyraOrea.uproject').is_file():
        raise RuntimeError('Ce projet n’est pas une copie de travail')
    monde = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor() or not monde:
        raise RuntimeError('Éditeur hors jeu requis')
    if monde.get_path_name().split('.')[0] != NIVEAU:
        raise RuntimeError('Ouvrir ' + NIVEAU)
    return rep


def pieds(u, clip, instant, options):
    """Position des deux pieds, en cm, par rapport à la racine."""
    outils, espace = u.AnimPoseExtensions, u.AnimPoseSpaces.WORLD
    pose = clip.get_anim_pose_at_time(instant, options)
    noms = {str(n).lower(): str(n) for n in outils.get_bone_names(pose)}
    racine = outils.get_bone_pose(pose, noms['root'], espace).translation
    points = []
    for os in ('foot_l', 'foot_r'):
        v = outils.get_bone_pose(pose, noms[os], espace).translation
        points.append((v.x-racine.x, v.y-racine.y, v.z-racine.z))
    return points


def relever():
    """Écrit et rend la fiche de chaque clip : squelette, additif, racine, durée, écart des pieds avec le repos."""
    import unreal as u
    from orea_habitants import CLIPS, DOSSIERS
    rep = garde(u)
    voisins()
    from astra_animation import MODELES
    rapport = {}
    for corps, noms in CANDIDATS.items():
        modele = u.load_asset(MODELES[corps])
        squelette = modele.get_editor_property('skeleton')
        options = u.AnimPoseEvaluationOptions()
        options.set_editor_property('optional_skeletal_mesh', modele)
        repos = pieds(u, u.load_asset(DOSSIERS[corps]+noms[0]), 0., options)
        ecart = lambda points, autres=repos: max(math.dist(a, b) for a, b in zip(points, autres))
        for nom in noms:
            clip = u.load_asset(DOSSIERS[corps]+nom)
            fiche = rapport[corps+' '+nom] = dict(retenu=nom in CLIPS[corps].values(), absent=not clip)
            if clip:
                fiche.update(duree=round(clip.get_play_length(), 3),
                             squelette=clip.get_editor_property('skeleton') != squelette,
                             additif=clip.get_editor_property('additive_anim_type') != u.AdditiveAnimationType.AAT_NONE,
                             racine=bool(clip.get_editor_property('enable_root_motion')))
                if not (fiche['squelette'] or fiche['additif']):
                    suite = [pieds(u, clip, t, options) for t in instants(fiche['duree'], 13)]
                    fiche.update(depart_cm=round(ecart(suite[0]), 1), arrivee_cm=round(ecart(suite[-1]), 1),
                                 trajet_cm=round(max(ecart(p, suite[0]) for p in suite), 1))
            fiche['refus'], fiche['reserves'] = avis(fiche)
            remarques = ', '.join(fiche['refus']+fiche['reserves']) or 'convient'
            u.log('Astra • geste ' + corps + ' ' + nom + ' • ' + remarques)
    sortie = rep/'Saved/Automation/Gestes-releve.json'
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(json.dumps(rapport, ensure_ascii=False, indent=2), encoding='utf-8')
    return rapport


def poser(corps, nom, rang):
    """Fige l'habitant sur une image du clip. Un clip absent laisse le repos et s'annonce au journal."""
    def faire(s, u):
        from orea_habitants import DOSSIERS
        # Le guet lâche ses habitants : sans cela, il les tournerait vers le joueur et relancerait leur boucle.
        if s.guet.pnj:
            s.guet.fermer()
            s.guet.pnj.clear()
        c = s.objects['Veille_'+POSTES[corps]].skeletal_mesh_component
        clip = u.load_asset(DOSSIERS[corps]+nom)
        if not clip:
            u.log_warning('Astra • clip absent ' + nom)
            return
        c.play_animation(clip, False)
        c.set_play_rate(0.)
        c.set_position(instants(clip.get_play_length())[rang], False)
    return faire


def parcours(corps=tuple(CANDIDATS)):
    import mesure_quai
    from personnages import cadrer
    pas = [('attendre', 3.), ('touche', 'Enter'), ('attendre', 1.), ('touche', 'H'), ('attendre', .4),
           ('sans-heros',), ('temps', mesure_quai.MIDI, 0.), ('attendre', 2.5)]
    for k in corps:
        # Un seul cadre par corps, pris au repos et assez large pour une arme levée.
        cadre = cadrer('Veille_'+POSTES[k], 25., 620., 1.3)
        pas += [('faire', poser(k, CANDIDATS[k][0], 0)), ('attendre', .5), ('faire', cadre), ('attendre', 1.7),
                ('faire', cadre), ('attendre', .5)]
        for nom in CANDIDATS[k]:
            for i in range(POSES):
                pas += [('faire', poser(k, nom, i)), ('attendre', .45), ('capture', f'{k}-{nom}-{i+1}')]
    return tuple(pas)


def lancer(corps=tuple(CANDIDATS), suite=None):
    import unreal as u
    garde(u)
    voisins()
    import mesure_quai
    mesure_quai.lancer(SERIE, parcours(corps), suite)


def assembler(dossier, zone=None, hauteur=300):
    """Une ligne par clip, de gauche à droite dans le temps. Une case grise signale une capture absente.

    « zone » (gauche, haut, droite, bas, en pixels) isole la vue du jeu quand la capture montre tout l'éditeur.
    """
    from PIL import Image, ImageDraw
    dossier = Path(dossier)
    largeur, marge = round(hauteur*.9), 26
    faites = []
    for corps, noms in CANDIDATS.items():
        if not any(dossier.glob(corps+'-*.png')):
            continue
        planche = Image.new('RGB', (largeur*POSES, (hauteur+marge)*len(noms)), (18, 20, 26))
        trait = ImageDraw.Draw(planche)
        for ligne, nom in enumerate(noms):
            y = ligne*(hauteur+marge)
            trait.text((8, y+7), nom, fill=(236, 214, 168))
            for i in range(POSES):
                case = (i*largeur, y+marge)
                fichier = dossier/f'{corps}-{nom}-{i+1}.png'
                if not fichier.is_file():
                    trait.rectangle((*case, case[0]+largeur-2, case[1]+hauteur-1), fill=(70, 70, 74))
                    continue
                with Image.open(fichier) as image:
                    vue = image.convert('RGB').crop(zone or (0, 0, *image.size))
                    # Le personnage est au centre : on garde la hauteur entière et la même proportion partout.
                    demi = min(vue.width, vue.height*largeur/hauteur)/2
                    vue = vue.crop((round(vue.width/2-demi), 0, round(vue.width/2+demi), vue.height))
                    planche.paste(vue.resize((largeur-2, hauteur)), case)
        chemin = dossier/f'planche-{corps}.jpg'
        planche.save(chemin, quality=86)
        faites.append(chemin)
    if not faites:
        raise FileNotFoundError('Aucune capture de geste dans ' + str(dossier))
    return faites


if __name__ == '__main__':
    print(*assembler(sys.argv[1], tuple(map(int, sys.argv[2:6])) or None), sep='\n')
