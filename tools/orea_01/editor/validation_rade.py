"""Contrôle du niveau chargé, sans écriture sur les acteurs ni sur le profil joueur."""
import unreal as u
from pathlib import Path
import runpy

def verifier():
    dossier=Path(__file__).resolve().parent
    contexte=runpy.run_path(str(dossier/'guetteurs.py'))
    gestes=runpy.run_path(str(dossier/'gestes.py'))
    finitions=runpy.run_path(str(dossier/'finitions.py'))
    finitions['ensure']()
    infos={}
    acteurs=u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    def unique(label,classe):
        a,=[v for v in acteurs if v.get_actor_label()==label and isinstance(v,classe)]
        return a
    for role,config in contexte['GARDES'].items():
        a=unique('Veille_'+role,u.SkeletalMeshActor)
        c=a.skeletal_mesh_component
        m,idle=contexte['prefab'](config[0],config[1])
        anim=c.get_editor_property('animation_data')
        if c.skeletal_mesh_asset!=m or anim.get_editor_property('anim_to_play')!=idle or not anim.get_editor_property('saved_looping'):
            raise RuntimeError('Affectation '+role)
        if role in gestes['ROLES']:gestes['controle_boucle'](idle)
        vol=unique('Emprise_'+role,u.StaticMeshActor)
        collision=vol.static_mesh_component
        block=collision.get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN)
        if block!=u.CollisionResponseType.ECR_BLOCK or collision.get_collision_enabled()!=u.CollisionEnabled.QUERY_ONLY:
            raise RuntimeError('Collision '+role)
        if collision.get_collision_response_to_channel(u.CollisionChannel.ECC_CAMERA)!=u.CollisionResponseType.ECR_IGNORE:
            raise RuntimeError('Caméra bloquée '+role)
        delta=a.get_actor_location()-vol.get_actor_location()
        if abs(delta.x)>.1 or abs(delta.y)>.1:raise RuntimeError('Pied hors emprise '+role)
        infos[role]=[m.get_name(),idle.get_name(),round(idle.get_play_length(),2)]
    if unique('Duel_01',u.Character).mesh.skeletal_mesh_asset!=finitions['mesh']('Estran'):
        raise RuntimeError('Duelliste')
    sk=finitions['sk']
    for nom in finitions['SILHOUETTES']:
        m=finitions['mesh'](nom)
        if sk.get_lod_count(m)!=4 or not m.has_vertex_colors():raise RuntimeError('LOD '+nom)
        for s in m.get_editor_property('materials'):
            key=str(s.get_editor_property('material_slot_name'))
            mat=s.get_editor_property('material_interface')
            if mat!=finitions['teinte'](nom,key):raise RuntimeError(nom+' • '+key)
            if u.MaterialEditingLibrary.get_material_property_input_node(mat.get_base_material(),u.MaterialProperty.MP_WORLD_POSITION_OFFSET):
                raise RuntimeError('Déformation parasite '+nom+' '+key)
    for nom in finitions['VITRINE']:
        mesh=u.load_asset('/Game/Orea/Reliques/'+nom+'/'+nom)
        if not mesh or not any(s.get_editor_property('material_interface').get_name().startswith('MI_Rade_')
                               for s in mesh.get_editor_property('static_materials')):
            raise RuntimeError('Patine absente '+nom)
    return {'postes':infos,'duelliste':'Estran','reliques':len(finitions['VITRINE']),'LOD':4*len(finitions['SILHOUETTES'])}

if __name__=='__main__':u.log(str(verifier()))
