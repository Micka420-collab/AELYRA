"""Oréa • import des sons dans Unreal. À lancer hors jeu, dans une copie de travail : construire(DOSSIER).

DOSSIER contient les WAV et Sons.json, écrits par astra_synthese.py. Rien n'est touché avant que tout le lot soit
vérifié. Le script se relance sans risque : un son dont l'empreinte n'a pas changé reste tel quel. Il n'écrit que
sous /Game/Orea/Astra/Audio et n'ouvre ni n'enregistre aucune carte.
"""
import json
from pathlib import Path

from astra_synthese import SR, controler, empreinte, plan
from orea_sons import BOUCLES, FAMILLE, PORTEES, RACINE

COPIES=('AelyraOrea-Claude','AelyraOrea-Astra')
MARQUE='AstraSon'                       # étiquette : empreinte du son importé
COMMUNS='/Game/Aelyra/Musique/Reglages/'
# Réglages du fil de la musique, repris quand ils existent. Seuls ceux de même portée remplacent les nôtres.
ATTENUATIONS={'Lieu':'ATT_Lieu','Horizon':'ATT_Horizon'}
SORTIES={'Pas':'SMX_Effets'}            # tout le reste du port va à l'ambiance


def garde(u):
    projet=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
    if projet.name not in COPIES or not list(projet.glob('*.uproject')):
        raise RuntimeError('Copie de travail attendue, pas '+projet.name)
    if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():
        raise RuntimeError('Arrêter la partie avant d’importer')
    return projet


def verifier(dossier):
    """Le lot entier, avant tout import : présence, empreinte et format. Rend nom d'asset → fichier et empreinte."""
    dossier=Path(dossier)
    empreintes=json.loads((dossier/'Sons.json').read_text(encoding='utf-8'))
    lot,fautes={},[]
    for nom,_,fichier in plan():
        cle,chemin=fichier[:-4],dossier/fichier
        if cle not in empreintes or not chemin.is_file():
            fautes.append(fichier+' absent')
            continue
        if empreinte(chemin)!=empreintes[cle]:
            fautes.append(fichier+' modifié')
            continue
        voies,octets,cadence,duree=controler(chemin)
        if (voies,octets,cadence)!=(1,2,SR):fautes.append(fichier+' : format inattendu')
        lot[cle]=dict(nom=nom,chemin=chemin,empreinte=empreintes[cle],duree=duree)
    if fautes:raise ValueError('Lot refusé : '+', '.join(fautes[:8]))
    return lot


def distances(famille):
    """Atténuation d'une famille de sons, en centimètres. Les noms sont ceux des champs d'Unreal."""
    portee,mur=PORTEES[famille]
    pres={'Pas':300.,'Detail':150.,'Lieu':300.,'Horizon':1500.}[famille]
    loin=portee*100.
    return dict(bAttenuate=True,bSpatialize=True,FalloffDistance=loin-pres,
                # Les grands sons portent : ils ne tombent pas au silence au bord de leur zone.
                dBAttenuationAtMax=-40. if famille=='Horizon' else -60.,
                bAttenuateWithLPF=True,LPFRadiusMin=pres,LPFRadiusMax=loin,LPFFrequencyAtMin=20000.,
                LPFFrequencyAtMax=2500. if famille=='Horizon' else 5000.,
                bEnableOcclusion=mur,bUseComplexCollisionForOcclusion=False,OcclusionLowPassFilterFrequency=2400.,
                OcclusionVolumeAttenuation=.6,OcclusionInterpolationTime=.35),pres


def poser(o,champs):
    for k,v in champs.items():o.set_editor_property(k,v)


def commun(u,nom):
    chemin=COMMUNS+nom
    return u.load_asset(chemin) if u.EditorAssetLibrary.does_asset_exist(chemin) else None


def enregistrer(u,a):
    if not u.EditorAssetLibrary.save_loaded_asset(a,False):raise RuntimeError('Enregistrement refusé : '+a.get_name())


def attenuer(u):
    """Une atténuation par famille. Rend famille → origine des réglages."""
    ed,origines=u.EditorAssetLibrary,{}
    for famille in PORTEES:
        nom='ATT_Astra_'+famille
        a=u.load_asset(RACINE+nom) if ed.does_asset_exist(RACINE+nom) else \
          u.AssetToolsHelpers.get_asset_tools().create_asset(nom,RACINE.rstrip('/'),u.SoundAttenuation,u.SoundAttenuationFactory())
        if not a:raise RuntimeError('Atténuation refusée : '+nom)
        source=commun(u,ATTENUATIONS[famille]) if famille in ATTENUATIONS else None
        if source:reglages=source.get_editor_property('Attenuation')
        else:
            reglages=a.get_editor_property('Attenuation')
            champs,pres=distances(famille)
            poser(reglages,champs)
            poser(reglages,dict(DistanceAlgorithm=u.AttenuationDistanceModel.NATURAL_SOUND,
                                AttenuationShape=u.AttenuationShape.SPHERE,AttenuationShapeExtents=u.Vector(pres,0.,0.),
                                OcclusionTraceChannel=u.CollisionChannel.ECC_VISIBILITY))
        a.set_editor_property('Attenuation',reglages)
        enregistrer(u,a)
        origines[famille]=ATTENUATIONS[famille] if source else 'Astra'
    return origines


def importer(u,lot):
    """Importe ce qui manque ou a changé. Refuse de remplacer un asset que ce script n'a pas créé."""
    ed=u.EditorAssetLibrary
    faits=[]
    for cle,s in lot.items():
        chemin=RACINE+cle
        if ed.does_asset_exist(chemin):
            marque=ed.get_metadata_tag(u.load_asset(chemin),MARQUE)
            if not marque:raise RuntimeError('Asset d’une autre origine : '+chemin)
            if marque==s['empreinte']:continue
        fabrique=u.SoundFactory()
        fabrique.set_editor_property('bAutoCreateCue',False)
        t=u.AssetImportTask()
        poser(t,dict(filename=str(s['chemin']),destination_path=RACINE.rstrip('/'),destination_name=cle,automated=True,
                     save=False,replace_existing=True,factory=fabrique))
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        son=u.load_asset(chemin)
        if not isinstance(son,u.SoundWave):raise RuntimeError('Import refusé : '+cle)
        son.set_editor_property('bLooping',s['nom'] in BOUCLES)
        # L'étiquette vient en dernier : un import interrompu sera refait.
        ed.set_metadata_tag(son,MARQUE,s['empreinte'])
        enregistrer(u,son)
        faits.append(cle)
    return faits


def brancher_sorties(u,lot):
    """Dirige chaque son vers le mélange commun, quand il existe. Rend les mélanges trouvés."""
    trouves={}
    for cle,s in lot.items():
        famille=FAMILLE[s['nom'].partition('_')[0]]
        nom=SORTIES.get(famille,'SMX_Ambiance')
        if nom not in trouves:trouves[nom]=commun(u,nom)
        if not trouves[nom]:continue
        son=u.load_asset(RACINE+cle)
        # Le mélange choisi reste sans effet tant que cette case n'est pas cochée.
        if son.get_editor_property('SoundSubmixObject')!=trouves[nom] or not son.get_editor_property('bEnableBaseSubmix'):
            son.set_editor_property('bEnableBaseSubmix',True)
            son.set_editor_property('SoundSubmixObject',trouves[nom])
            enregistrer(u,son)
    return sorted(n for n,v in trouves.items() if v)


def relire(u,lot):
    """Ce qu'Unreal a vraiment retenu. Rend la liste des écarts, vide si tout est juste."""
    ed,ecarts=u.EditorAssetLibrary,[]
    for cle,s in lot.items():
        son=u.load_asset(RACINE+cle)
        if not isinstance(son,u.SoundWave):
            ecarts.append(cle+' absent')
            continue
        lu=lambda k:son.get_editor_property(k)
        if ed.get_metadata_tag(son,MARQUE)!=s['empreinte']:ecarts.append(cle+' : empreinte')
        if bool(lu('bLooping'))!=(s['nom'] in BOUCLES):ecarts.append(cle+' : boucle')
        if lu('NumChannels')!=1:ecarts.append(cle+' : canaux')
        if abs(lu('Duration')-s['duree'])>.01+.002*s['duree']:ecarts.append(cle+' : durée')
    for famille in PORTEES:
        if not ed.does_asset_exist(RACINE+'ATT_Astra_'+famille):ecarts.append('ATT_Astra_'+famille+' absent')
    return ecarts


def construire(dossier):
    """Tout le travail, puis un relevé dans Saved/Automation/Astra-Sons.json."""
    import unreal as u
    projet=garde(u)
    lot=verifier(dossier)
    sales=lambda:{str(p.get_name()) for p in (*u.EditorLoadingAndSavingUtils.get_dirty_content_packages(),
                                            *u.EditorLoadingAndSavingUtils.get_dirty_map_packages())}
    avant=sales()
    bilan=dict(attenuations=attenuer(u),importes=importer(u,lot),melanges=brancher_sorties(u,lot))
    bilan.update(sons=len(lot),ecarts=relire(u,lot),paquets_salis=sorted(sales()-avant))
    sortie=projet/'Saved/Automation/Astra-Sons.json'
    sortie.parent.mkdir(parents=True,exist_ok=True)
    sortie.write_text(json.dumps(bilan,ensure_ascii=False,indent=1),encoding='utf-8')
    if bilan['ecarts'] or bilan['paquets_salis']:
        raise RuntimeError('Import à revoir, lire '+str(sortie))
    u.log('Astra • sons '+str(len(lot))+', importés '+str(len(bilan['importes'])))
    return bilan
