"""Contrôle hors moteur, sans installation de Blender. Python 3.11+."""
from pathlib import Path
import hashlib
import json
import struct
import argparse

MODELES=('Ressac','Estran','Nymphe','Brisequille')
LIMITES=(50000,26000,9000,2000)

def controle(root,actualiser=False):
    base=root/'FBX'/'Veilleurs'
    textures=root/'Finitions'/'Cartes'
    mesures=json.loads((textures/'patine.json').read_text(encoding='utf-8-sig'))
    verif={}
    for serie in ('Corroyage','Forge','Coutil'):
        for canal in ('Albedo','Normal','ORM'):
            cle='T_'+serie+'_'+canal+'.png'
            contenu=(textures/cle).read_bytes()
            if cle not in mesures['textures'] or contenu[:8]!=b'\x89PNG\r\n\x1a\n':
                raise ValueError(cle)
            taille=struct.unpack('>II',contenu[16:24])
            if taille!=(2048,2048):
                raise ValueError((cle,taille))
            verif[cle]=hashlib.sha256(contenu).hexdigest()
    lot={}
    refs={}
    for nom in MODELES:
        tris=[]
        for i,budget in enumerate(LIMITES):
            key='SK_'+nom+('_L'+str(i) if i else '')
            f=base/(key+'.fbx')
            meta=f.with_suffix('.json')
            j=json.loads(meta.read_text(encoding='utf-8-sig'))
            if hashlib.sha256(f.read_bytes()).hexdigest()!=j['sha256']:
                raise ValueError(key+' • empreinte')
            if j['lod']!=i or not (0<j['triangles']<=budget) or not j['weights_verified']:
                raise ValueError(key+' • budget ou poids')
            if j['uv']['proof']['overlaps']!=0 or j['uv']['atlas_index']!=1:
                raise ValueError(key+' • atlas')
            if tris and tris[-1]<=j['triangles']:
                raise ValueError(key+' • ordre des LOD')
            tris.append(j['triangles'])
            if actualiser:
                j['deps']=[s for s in j['deps'] if s!='OrSalin']
                j['collision']='capsule de duel' if nom=='Estran' else 'volume cylindrique du poste de garde'
                refs[meta]=j
        lot[nom]=tris
    accessoire=base/'AncreAbysse.fbx'
    if hashlib.sha256(accessoire.read_bytes()).hexdigest()!=json.loads(accessoire.with_suffix('.json').read_text(encoding='utf-8-sig'))['sha256']:
        raise ValueError('Ancre')
    for f,j in refs.items():
        f.write_text(json.dumps(j,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return {'triangles':lot,'textures_2k':len(verif),'fbx':17,'atlas':16}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--racine',type=Path,default=Path(__file__).resolve().parents[3]/'assets'/'blender'/'orea_01')
    parser.add_argument('--actualiser',action='store_true',help='Réconcilier la dépendance de patine et le libellé de collision des anciens exports.')
    args=parser.parse_args()
    print(json.dumps(controle(args.racine,args.actualiser),ensure_ascii=False,indent=2))
