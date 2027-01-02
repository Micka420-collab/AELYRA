"""Construction locale des deux Blueprints Astra et calibration des cycles.

Un profil est une paire : un Blueprint et ses foulées, liés par un même numéro de lot.
Un carnet est posé avant toute création et retiré une fois la paire publiée. Une panne laisse
donc de quoi reprendre, et rien de ce qui existe déjà n'est réécrit. Seule exception : un Blueprint
fait par une version plus ancienne reçoit le nouveau graphe, après copie de son fichier dans Saved.
"""
import json
import math
import os
import shutil
import uuid

from orea_mouvement import AXES, RACINE, REPOS, mesurer_cycle, sequences, transition

MODELES = {
    'Kwang': '/Game/ParagonKwang/Characters/Heroes/Kwang/Meshes/KwangRosewood',
    'Yin': '/Game/ParagonYin/Characters/Heroes/Yin/Skins/WindGauntlet/Meshes/Yin_WindGauntlet',
}

# Étiquette posée sur un Blueprint une fois son graphe contrôlé, avant son enregistrement.
MARQUE = 'AstraLot'
# Version du graphe, posée à côté. Sans elle, un Blueprint date d'avant le tour des pieds.
# 2 : tour des pieds. 3 : descente du bassin.
MARQUE_GRAPHE, GRAPHE = 'AstraGraphe', '3'
# Recul du point de contact du talon, en part de la distance entre la cheville et la base des orteils.
TALON = .35
# Ce que orea_mouvement écrit à chaque image sur l'instance.
VARIABLES = ('AstraIndice', 'AstraCadence', 'AstraPied0', 'AstraPoids0', 'AstraTour0',
             'AstraPied1', 'AstraPoids1', 'AstraTour1', 'AstraBassin')
REFAIT = 'full-rebuild path'
# Les variables que chaque version du graphe a ajoutées, avec leur type.
AJOUTS = {'2': (('AstraTour0', 'Rotator'), ('AstraTour1', 'Rotator')), '3': (('AstraBassin', 'Vector'),)}


def graphe(profil, clips, pieds):
    """Un lecteur par état, puis la pose résolue une seule fois pour les deux branches."""
    lignes = ['(animgraph `AnimGraph`']
    poses, temps = [], []
    for index, nom in enumerate(sequences(profil)):
        entree, boucle = transition(nom)
        chemin = clips[nom]['asset']
        if not chemin.startswith('/') or any(c in chemin for c in '"\n\r'):
            raise ValueError('Chemin de séquence incorrect')
        # Le repos suit aussi la cadence : 1 pour les héros, l'allure du poste pour les habitants.
        rythme = boucle and (nom.startswith('Jog_') or nom == REPOS[profil])
        cadence = ' :`PlayRate` (`self.AstraCadence`)' if rythme else ''
        lignes.append(f'  (bind Pas{index} (`SequencePlayer` :`Sequence` "{chemin}" '
                      f':`bLoopAnimation` {str(boucle).lower()}{cadence}))')
        poses.append(f':`BlendPose_{index}` Pas{index}')
        temps.append(str(entree))
    # ChildUpateMode est l'orthographe du champ réfléchi de la 5.9.
    lignes += [
        '  (bind Base (`BlendListByInt` :`ActiveChildIndex` (`self.AstraIndice`) '
        + ' '.join(poses) + ' :`BlendTime` [' + ' '.join(temps) + '] '
        ':`ChildUpateMode` ResetChildOnActivate :`BlendType` HermiteCubic))',
        '  (bind Composant (`LocalToComponentSpace` :`LocalPose` Base))']
    # Le bassin descend avant les jambes : elles replacent ensuite les pieds, et seul le corps s'abaisse.
    lignes.append('  (bind Bassin (`ModifyBone` :`ComponentPose` Composant :`BoneToModify` (struct :`BoneName` "pelvis") '
                  ':`TranslationMode` BMM_Additive :`TranslationSpace` BCS_ComponentSpace '
                  ':`Translation` (`self.AstraBassin`) :`LODThreshold` 2))')
    precedent = 'Bassin'
    for i, pied in enumerate(pieds):
        os = pied['os']
        if not os.replace('_', '').isalnum():
            raise ValueError('Identifiant osseux')
        lignes.append(
            f'  (bind Jambe{i} (`TwoBoneIK` :`ComponentPose` {precedent} '
            f':`IKBone` (struct :`BoneName` "{os}") '
            ':`EffectorLocationSpace` BCS_WorldSpace :`JointTargetLocationSpace` BCS_ComponentSpace '
            f':`JointTargetLocation` (struct :`X` {-25 if i else 25} :`Y` 100 :`Z` 50) '
            f':`EffectorLocation` (`self.AstraPied{i}`) :`Alpha` (`self.AstraPoids{i}`) '
            ':`LODThreshold` 2))')
        # La jambe ne place que la cheville. Un pied posé garde son cap pendant que le corps tourne.
        lignes.append(
            f'  (bind Pied{i} (`ModifyBone` :`ComponentPose` Jambe{i} '
            f':`BoneToModify` (struct :`BoneName` "{os}") '
            f':`RotationMode` BMM_Additive :`RotationSpace` BCS_ComponentSpace :`Rotation` (`self.AstraTour{i}`) '
            ':`LODThreshold` 2))')
        precedent = 'Pied'+str(i)
    lignes += [f'  (bind Local (`ComponentToLocalSpace` :`ComponentPose` {precedent}))',
               '  (bind Sol (`SaveCachedPose` :`Pose` Local :`CacheName` "AstraSol"))',
               '  (bind Appuis (`UseCachedPose` :`Cache` "AstraSol"))',
               '  (bind Source (`UseCachedPose` :`Cache` "AstraSol"))',
               '  (bind Haut (`Slot` :`Source` Source :`SlotName` "UpperBody" :`bAlwaysUpdateSourcePose` true))',
               '  (bind Dos (`LayeredBoneBlend` :`BasePose` Appuis :`BlendPoses_0` Haut '
               ':`LayerSetup` [(struct :`BranchFilters` [(struct :`BoneName` "spine_02" :`BlendDepth` 1)])] '
               ':`BlendWeights` [1.0] :`bMeshSpaceRotationBlend` true))',
               '  (bind Corps (`Slot` :`Source` Dos :`SlotName` "DefaultSlot" :`bAlwaysUpdateSourcePose` true))',
               '  (bind Output (`Root` :`Result` Corps)))']
    return '\n'.join(lignes)


def mesurer(u, voie, modele):
    dossier = f'/Game/Paragon{voie}/Characters/Heroes/{voie}/Animations/'
    squelette = modele.get_editor_property('skeleton')
    opts = u.AnimPoseEvaluationOptions()
    opts.set_editor_property('optional_skeletal_mesh', modele)
    extensions = u.AnimPoseExtensions
    espace = u.AnimPoseSpaces.WORLD
    entree = u.load_asset(dossier+REPOS[voie])
    pose = entree.get_anim_pose_at_time(0., opts)
    noms = {str(n).lower(): str(n) for n in extensions.get_bone_names(pose)}
    pieds = []
    for cote in ('l', 'r'):
        os = noms['foot_'+cote]
        sonde = noms.get('ik_foot_'+cote, os)
        repos = extensions.get_ref_bone_pose(pose, os, espace)
        cheville = repos.translation
        hauteur = cheville.z
        if not 0 < hauteur < 38:
            raise ValueError('Hauteur de cheville à contrôler sur ' + voie)
        pointe = noms['ball_'+cote]
        bout = extensions.get_ref_bone_pose(pose, pointe, espace).translation
        hauteur_pointe = bout.z
        if not 0 < hauteur_pointe < hauteur:
            raise ValueError('Hauteur de pointe à contrôler sur ' + voie)
        # Le talon touche le sol en arrière de la cheville. Il est noté dans le repère du pied, qui l'emporte.
        talon = u.MathLibrary.inverse_transform_location(repos, u.Vector(
            cheville.x-TALON*(bout.x-cheville.x), cheville.y-TALON*(bout.y-cheville.y), 0.))
        pieds.append(dict(os=os, sonde=sonde, hauteur=hauteur, talon=[talon.x, talon.y, talon.z],
                          pointe=pointe, hauteur_pointe=hauteur_pointe))
    clips = {}
    for nom in sequences(voie):
        c = u.load_asset(dossier+nom)
        if not c or c.get_editor_property('skeleton') != squelette:
            raise ValueError('Séquence incompatible ' + nom)
        duree = c.get_play_length()
        fiche = clips[nom] = dict(asset=c.get_path_name(), duree=duree)
        if not nom.startswith('Jog_') or nom[4:] not in AXES:
            continue
        avant, droite = AXES[nom[4:]]
        pistes = [[], []]
        n = max(60, math.ceil(duree*120))
        for index in range(n+1):
            pose = c.get_anim_pose_at_time(duree*index/n, opts)
            racine = extensions.get_bone_pose(pose, noms['root'], espace).translation
            for j, pied in enumerate(pieds):
                # La pointe porte pendant presque tout l'appui. La cheville, elle, ralentit dès que le talon se lève.
                v = extensions.get_bone_pose(pose, pied['pointe'], espace).translation-racine
                # Le modèle est orienté à -90 degrés sur la capsule.
                pistes[j].append((avant*v.y-droite*v.x, v.z))
        fiche['distance'] = mesurer_cycle(duree, pistes)
        u.log(f"Astra • {voie} {nom} • {fiche['distance']:.2f} cm par cycle")
    return dict(squelette=squelette.get_path_name(), pieds=pieds, clips=clips)


def ecrire(chemin, contenu, remplacer=False):
    """Pose un fichier entier ou rien, sans remplacer un fichier présent, sauf demande."""
    if chemin.exists() and not remplacer:
        raise FileExistsError(chemin)
    brouillon = chemin.with_name(chemin.name+'.tmp')
    with brouillon.open('w', encoding='utf8') as flux:
        json.dump(contenu, flux, ensure_ascii=False, indent=2, allow_nan=False)
        flux.flush()
        os.fsync(flux.fileno())
    os.replace(brouillon, chemin)


def fichiers(dossier, profil):
    return (dossier/('Foulees_'+profil+'.json'), dossier/('Foulees_'+profil+'.encours.json'),
            dossier/('ABP_Astra_'+profil+'.uasset'))


def lire(chemin):
    """Le contenu, None s'il manque, un dictionnaire vide s'il est illisible."""
    if not chemin.exists():
        return None
    try:
        contenu = json.loads(chemin.read_text(encoding='utf8'))
    except (OSError, ValueError):
        return {}
    return contenu if isinstance(contenu, dict) else {}


def etat(u, dossier, profil):
    """Où en est une paire, sans rien modifier.

    neuf, repris : aucun Blueprint, il reste à construire.
    publier : notre Blueprint est contrôlé, il manque ses foulées.
    complet : la paire est là et porte le même lot.
    ancien : complet aussi, mais son graphe date d'une version plus ancienne.
    brouillon : un essai refusé reste ouvert dans l'éditeur, jamais enregistré.
    inconnu : fait à la main ou abîmé, à regarder avant toute chose.
    """
    foulees, carnet, disque = fichiers(dossier, profil)
    fiche, notes = lire(foulees), lire(carnet)
    if u.EditorAssetLibrary.does_asset_exist(RACINE+'ABP_Astra_'+profil):
        abp = u.load_asset(RACINE+'ABP_Astra_'+profil)
        lot = abp and u.EditorAssetLibrary.get_metadata_tag(abp, MARQUE)
        if (lot and fiche and fiche.get('lot') == lot and disque.exists()
                and (notes is None or notes.get('lot') == lot)):
            return 'complet' if u.EditorAssetLibrary.get_metadata_tag(abp, MARQUE_GRAPHE) == GRAPHE else 'ancien'
        if lot and fiche is None and notes and notes.get('lot') == lot:
            return 'publier'
        return 'brouillon' if abp and not lot and fiche is None and notes and not disque.exists() else 'inconnu'
    if disque.exists() or fiche is not None:
        return 'inconnu'
    return 'neuf' if notes is None else 'repris'


def fabriquer(u, profil, modele, data):
    """Crée le Blueprint en mémoire et ne l'étiquette qu'une fois son graphe accepté."""
    bp = u.BlueprintEditorLibrary
    ed = u.EditorAssetLibrary
    fab = u.AnimBlueprintFactory()
    fab.set_editor_property('target_skeleton', modele.get_editor_property('skeleton'))
    fab.set_editor_property('preview_skeletal_mesh', modele)
    abp = u.AssetToolsHelpers.get_asset_tools().create_asset(
        'ABP_Astra_'+profil, RACINE.rstrip('/'), u.AnimBlueprint, fab)
    if not abp:
        raise RuntimeError('Création du Blueprint refusée')
    for nom, type_bp in (('AstraIndice', 'int'), ('AstraCadence', 'float')):
        if not bp.add_member_variable(abp, nom, bp.get_basic_type_by_name(type_bp)):
            raise RuntimeError('Variable absente ' + nom)
    for i in range(2):
        for prefixe, t in [('AstraPied', bp.get_struct_type(u.Vector.static_struct())),
                           ('AstraPoids', bp.get_basic_type_by_name('float'))]:
            if not bp.add_member_variable(abp, prefixe+str(i), t):
                raise RuntimeError('Variable absente ' + prefixe)
    ajouter(u, abp, '')
    for nom in VARIABLES:
        bp.set_blueprint_variable_instance_editable(abp, nom, True)
    ecrire_graphe(u, abp, profil, data)
    ed.set_metadata_tag(abp, MARQUE, data['lot'])
    if ed.get_metadata_tag(abp, MARQUE) != data['lot']:
        raise RuntimeError('Étiquette de lot refusée')


def ajouter(u, abp, version):
    """Les variables arrivées depuis cette version du graphe. Vide : le tout premier, sans numéro."""
    bp = u.BlueprintEditorLibrary
    for nom, genre in [v for n, variables in AJOUTS.items() if int(n) > int(version or 1) for v in variables]:
        if not bp.add_member_variable(abp, nom, bp.get_struct_type(getattr(u, genre).static_struct())):
            raise RuntimeError('Variable absente ' + nom)
        # Une variable de Blueprint naît privée : sans cette autorisation, le jeu ne peut pas l'écrire sur l'instance.
        bp.set_blueprint_variable_instance_editable(abp, nom, True)


def ecrire_graphe(u, abp, profil, data):
    bp = u.BlueprintEditorLibrary
    if not bp.compile_blueprint(abp):
        raise RuntimeError('Variables non compilées')
    texte = graphe(profil, data['clips'], data['pieds'])
    dsl = u.get_default_object(u.AnimBlueprintDslToolset)
    resultat = dsl.call_method('Write', (abp.get_path_name(), texte, 'AnimGraph'))
    # Un nœud ajouté au milieu fait refaire le graphe en entier : l'outil le signale, et c'est bien ce qui est voulu.
    refus = [w for w in resultat.warnings if REFAIT not in str(w)]
    if refus or not resultat.revision or not bp.compile_blueprint(abp):
        raise RuntimeError('Contrôler le graphe avant enregistrement ' + str(refus))
    u.EditorAssetLibrary.set_metadata_tag(abp, MARQUE_GRAPHE, GRAPHE)
    if u.EditorAssetLibrary.get_metadata_tag(abp, MARQUE_GRAPHE) != GRAPHE:
        raise RuntimeError('Étiquette de version refusée')


def moderniser(u, dossier, profil, garde):
    """Donne le graphe d'aujourd'hui à un Blueprint plus ancien. Son fichier d'avant reste dans `garde`.

    Rien n'est écrit sur le disque avant le contrôle du graphe : en cas de refus, fermer l'éditeur sans
    enregistrer rend l'ancien Blueprint. Les foulées, le lot et les séquences ne changent pas.
    """
    foulees, _, disque = fichiers(dossier, profil)
    fiche = lire(foulees)
    garde.mkdir(parents=True, exist_ok=True)
    abp = u.load_asset(RACINE+'ABP_Astra_'+profil)
    version = u.EditorAssetLibrary.get_metadata_tag(abp, MARQUE_GRAPHE)
    copie = garde/(disque.stem+'-'+fiche['lot']+('-g'+version if version else '')+disque.suffix)
    if not copie.exists():
        shutil.copy2(disque, copie)
    try:
        ajouter(u, abp, version)
        ecrire_graphe(u, abp, profil, fiche)
    except RuntimeError as exc:
        raise RuntimeError(f'ABP_Astra_{profil} refuse son nouveau graphe. Rien n’est enregistré : fermer '
                           'l’éditeur sans l’enregistrer, puis relancer. '+str(exc)) from exc
    if not u.EditorAssetLibrary.save_loaded_asset(abp, False):
        raise RuntimeError('Enregistrement impossible')


def publier(u, dossier, profil):
    """Enregistre le Blueprint s'il ne l'est pas encore, puis pose ses foulées à côté."""
    foulees, carnet, disque = fichiers(dossier, profil)
    if not disque.exists():
        abp = u.load_asset(RACINE+'ABP_Astra_'+profil)
        if not u.EditorAssetLibrary.save_loaded_asset(abp, False) or not disque.exists():
            raise RuntimeError('Enregistrement impossible')
    ecrire(foulees, lire(carnet))


def construire():
    """Construit ce qui manque et rend l'état trouvé pour chaque profil. Peut être relancé après une panne."""
    import unreal as u
    from astra_releve import garde, COPIE
    projet, _, _ = garde(u, COPIE)
    dossier = projet/'Content/Orea/Astra/Anim'
    etats = {profil: etat(u, dossier, profil) for profil in MODELES}
    for profil, vu in etats.items():
        if vu == 'inconnu':
            raise RuntimeError('ABP_Astra_' + profil + ' ou ses foulées ne viennent pas de cette construction. '
                               'Rien n’a été modifié : les mettre de côté, puis relancer.')
        if vu == 'brouillon':
            raise RuntimeError('Un essai refusé de ABP_Astra_' + profil + ' reste ouvert. L’examiner, fermer '
                               'l’éditeur sans l’enregistrer, puis relancer.')
    # Toutes les mesures passent avant la première création.
    lots = {}
    for profil, vu in etats.items():
        if vu in ('neuf', 'repris'):
            modele = u.load_asset(MODELES[profil])
            lots[profil] = modele, dict(lot=uuid.uuid4().hex, profil=profil, **mesurer(u, profil, modele))
    dossier.mkdir(parents=True, exist_ok=True)
    for profil, vu in etats.items():
        carnet = fichiers(dossier, profil)[1]
        if profil in lots:
            # Un carnet sans Blueprint ne décrit rien : ses mesures sont refaites, le script a pu changer.
            carnet.unlink(missing_ok=True)
            ecrire(carnet, lots[profil][1])
            fabriquer(u, profil, *lots[profil])
        if vu == 'ancien':
            moderniser(u, dossier, profil, projet/'Saved/Astra-avant')
        elif vu != 'complet':
            publier(u, dossier, profil)
        carnet.unlink(missing_ok=True)
        u.log('Astra • ' + profil + ' • ' + vu)
    return etats


def recalibrer():
    """Remesure les foulées des paires complètes. Le graphe n'en dépend pas : les Blueprints ne changent pas.

    Rend, par profil et par clip, la distance d'un cycle avant et après.
    """
    import unreal as u
    from astra_releve import garde, COPIE
    projet, _, _ = garde(u, COPIE)
    dossier = projet/'Content/Orea/Astra/Anim'
    for profil in MODELES:
        vu = etat(u, dossier, profil)
        if vu != 'complet':
            raise RuntimeError('Paire à construire avant de la recalibrer : ' + profil + ', ' + vu)
    neuves, bilan = {}, {}
    for profil, chemin in MODELES.items():
        ancienne = lire(fichiers(dossier, profil)[0])
        neuve = mesurer(u, profil, u.load_asset(chemin))
        # Un autre squelette ou d'autres séquences demandent un nouveau Blueprint, pas une nouvelle mesure.
        if neuve['squelette'] != ancienne['squelette']:
            raise RuntimeError(profil + ' : squelette a changé, reconstruire la paire')
        if [p['os'] for p in neuve['pieds']] != [p['os'] for p in ancienne['pieds']]:
            raise RuntimeError(profil + ' : os des pieds changés, reconstruire la paire')
        if {k: c['asset'] for k, c in neuve['clips'].items()} != {k: c['asset'] for k, c in ancienne['clips'].items()}:
            raise RuntimeError(profil + ' : séquences changées, reconstruire la paire')
        neuves[profil] = {**ancienne, 'pieds': neuve['pieds'], 'clips': neuve['clips']}
        bilan[profil] = {k: (ancienne['clips'][k].get('distance'), c['distance'])
                         for k, c in neuve['clips'].items() if 'distance' in c}
    for profil, fiche in neuves.items():
        ecrire(fichiers(dossier, profil)[0], fiche, remplacer=True)
    return bilan
