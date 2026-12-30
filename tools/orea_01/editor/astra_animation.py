"""Construction locale des deux Blueprints Astra et calibration des cycles."""
from pathlib import Path
import json
import math

from orea_mouvement import AXES, RACINE, REPOS, mesurer_cycle, sequences

MODELES = {
    'Kwang': '/Game/ParagonKwang/Characters/Heroes/Kwang/Meshes/KwangRosewood',
    'Yin': '/Game/ParagonYin/Characters/Heroes/Yin/Skins/WindGauntlet/Meshes/Yin_WindGauntlet',
}


def graphe(repos, pieds):
    lignes = ['(animgraph `AnimGraph`',
              f'  (bind Base (`SequencePlayer` :`Sequence` "{repos}" :`bLoopAnimation` true))',
              '  (bind Corps (`Slot` :`Source` Base :`SlotName` "DefaultSlot"))',
              '  (bind Composant (`LocalToComponentSpace` :`LocalPose` Corps))']
    precedent = 'Composant'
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
        precedent = 'Jambe'+str(i)
    lignes += [f'  (bind Local (`ComponentToLocalSpace` :`ComponentPose` {precedent}))',
               '  (bind Output (`Root` :`Result` Local)))']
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
        hauteur = extensions.get_ref_bone_pose(pose, os, espace).translation.z
        if not 0 < hauteur < 38:
            raise ValueError('Hauteur de cheville à contrôler sur ' + voie)
        pieds.append(dict(os=os, sonde=sonde, hauteur=hauteur))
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
                v = extensions.get_bone_pose(pose, pied['os'], espace).translation-racine
                # Le modèle est orienté à -90 degrés sur la capsule.
                pistes[j].append((avant*v.y-droite*v.x, v.z))
        fiche['distance'] = mesurer_cycle(duree, pistes)
        u.log(f"Astra • {voie} {nom} • {fiche['distance']:.2f} cm par cycle")
    return dict(pieds=pieds, clips=clips)


def construire():
    import unreal as u
    projet = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
    if projet != (Path.home()/'projects/AelyraOrea-Astra').resolve():
        raise RuntimeError('Copie de projet requise')
    if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():
        raise RuntimeError('Terminer le jeu')
    outils = u.AssetToolsHelpers.get_asset_tools()
    ed = u.EditorAssetLibrary
    bp = u.BlueprintEditorLibrary
    dsl = u.get_default_object(u.AnimBlueprintDslToolset)
    dossier = projet/'Content/Orea/Astra/Anim'
    lots = {}
    for voie, chemin in MODELES.items():
        nom = 'ABP_Astra_'+voie
        if ed.does_asset_exist(RACINE+nom) or (dossier/('Foulees_'+voie+'.json')).exists():
            raise RuntimeError('Construction déjà présente, conserver ' + nom)
        modele = u.load_asset(chemin)
        lots[voie] = (modele, mesurer(u, voie, modele))
    dossier.mkdir(parents=True, exist_ok=True)
    a_sauver = []
    for voie, (modele, data) in lots.items():
        fab = u.AnimBlueprintFactory()
        fab.set_editor_property('target_skeleton', modele.get_editor_property('skeleton'))
        fab.set_editor_property('preview_skeletal_mesh', modele)
        abp = outils.create_asset('ABP_Astra_'+voie, RACINE.rstrip('/'), u.AnimBlueprint, fab)
        if not abp:
            raise RuntimeError('Création du Blueprint refusée')
        for i in range(2):
            for prefixe, t in [('AstraPied', bp.get_struct_type(u.Vector.static_struct())),
                               ('AstraPoids', bp.get_basic_type_by_name('float'))]:
                if not bp.add_member_variable(abp, prefixe+str(i), t):
                    raise RuntimeError('Variable absente ' + prefixe)
        if not bp.compile_blueprint(abp):
            raise RuntimeError('Variables non compilées')
        texte = graphe(data['clips'][REPOS[voie]]['asset'], data['pieds'])
        resultat = dsl.call_method('Write', (abp.get_path_name(), texte, 'AnimGraph'))
        if resultat.warnings or not resultat.revision or not bp.compile_blueprint(abp):
            raise RuntimeError('Contrôler le graphe avant enregistrement ' + str(resultat.warnings))
        a_sauver.append((voie, abp, data))
    for voie, abp, data in a_sauver:
        if not ed.save_loaded_asset(abp, False):
            raise RuntimeError('Enregistrement impossible')
        with (dossier/('Foulees_'+voie+'.json')).open('x', encoding='utf8') as flux:
            json.dump(data, flux, ensure_ascii=False, indent=2)
