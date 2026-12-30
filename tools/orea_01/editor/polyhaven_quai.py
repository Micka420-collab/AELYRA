"""Oréa • quatre sources Poly Haven CC0. Les originaux restent hors du dépôt.

Le dépôt garde l'empreinte SHA-256 de chaque fichier relu. Un fichier qui ne la respecte pas est refusé,
même si le site annonce une empreinte MD5 cohérente avec lui.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
from urllib.request import Request, urlopen
from urllib.parse import urlparse
from bibliotheque import ROOT, read

CHOIX = {
    'wooden_bucket_02':('Seau', 'Housing & Furniture'),
    'wine_barrel_01':('Fut', 'Housing & Furniture'),
    'rock_01':('Roche', 'Textures & Materials'),
    'rough_wood':('Bois', 'Textures & Materials')
}
RAYONS = ('Textures & Materials','Characters & NPCs','Animals & Creatures','Weapons & Armor',
          'Buildings & Architecture','Housing & Furniture','Nature & Vegetation','Animations',
          'Magic & VFX','Audio & Music','Plugins & Tools','Licenses & Credits')
MAPS={'Albedo':'Diffuse','Normal':'nor_dx','ORM':'arm'}
LABEL='AelyraOrea/1.0 (Unreal game asset preparation, Poly Haven)'
def attendus(key):
    """Taille et SHA-256 de chaque fichier de cette source, tels que relus et notés dans le dépôt."""
    for recu in read(ROOT/'sources-quai.json'):
        if recu['id']==key:return {f['name']:(f['bytes'],f['sha256']) for f in recu['files']}
    raise ValueError('Source sans reçu dans le dépôt : '+key)
def obtain(url,limit,api=False):
    def trusted(link):
        u=urlparse(link)
        if u.scheme!='https' or u.netloc not in (('api.polyhaven.com',) if api else ('dl.polyhaven.org','dl.polyhaven.com')):raise ValueError('Hôte hors liste : '+link)
    trusted(url)
    for i in range(3):
        try:
            with urlopen(Request(url,headers={'User-Agent':LABEL}),timeout=38) as stream:
                trusted(stream.url)
                data=stream.read(limit+1)
            if len(data)>limit:raise ValueError('Taille dépassée')
            return data
        except OSError:
            if i>=2:raise
            time.sleep(2**i)
def record(path,data):
    if path.exists():
        if path.read_bytes()!=data:raise FileExistsError('Conflit '+path.name)
        return
    stage=path.with_suffix(path.suffix+'.part')
    stage.write_bytes(data)
    os.replace(stage,path)
def fichier(path,spec,recu):
    if path.name not in recu:raise ValueError('Fichier absent du reçu : '+path.name)
    length,sha256=recu[path.name]
    if int(spec['size'])!=length:raise ValueError('Taille différente du reçu : '+path.name)
    if length>48*1024*1024:raise ValueError('Hors budget')
    buf=path.read_bytes() if path.exists() else obtain(spec['url'],length)
    if len(buf)!=length or hashlib.md5(buf,usedforsecurity=False).hexdigest()!=spec['md5']:
        raise ValueError('Empreinte de livraison invalide : '+path.name)
    if hashlib.sha256(buf).hexdigest()!=sha256:raise ValueError('Empreinte différente du reçu : '+path.name)
    record(path,buf)
    entry=dict(name=path.name,url=spec['url'],bytes=length,sha256=sha256)
    if path.suffix=='.jpg':
        import PIL.Image
        with PIL.Image.open(path) as im:
            im.load()
            if im.size!=(2048,2048) or im.mode!='RGB':raise ValueError(str(im.size)+' '+im.mode)
            entry['pixels']=im.size
    return entry
def prepare(root,key):
    name,cat=CHOIX[key]
    recu=attendus(key)
    base=root/cat/key
    base.mkdir(exist_ok=True,parents=True)
    spec=base/'polyhaven.json'
    if not spec.exists():
        record(spec,obtain('https://api.polyhaven.com/files/'+key,1048576,True))
    data=json.loads(spec.read_bytes())
    print(key,list(data),flush=True)
    entries=[]
    if name in ('Seau','Fut'):
        geo=data['gltf']['2k']['gltf']
        entries.append(fichier(base/(name+'.gltf'),geo,recu))
        doc=json.loads((base/(name+'.gltf')).read_bytes())
        if len(doc['buffers'])!=1:raise ValueError('Maillage multiple')
        path=doc['buffers'][0]['uri']
        if not re.fullmatch('[a-z0-9_]+[.]bin',path):raise ValueError(path)
        entries.append(fichier(base/path,geo['include'][path],recu))
        # Géométrie seule pour Blender, matériaux construits ensuite dans Unreal avec normales DirectX.
        for k in ('images','textures','materials','samplers','animations','cameras'):doc.pop(k,None)
        for mesh in doc['meshes']:
            for prim in mesh['primitives']:
                prim.pop('material',None)
        record(base/(name+'_geo.gltf'),json.dumps(doc,separators=(',',':')).encode())
    for label,channel in MAPS.items():
        spec=data[channel]['2k']['jpg']
        entries.append(fichier(base/('T_Maree_'+name+'_'+label+'.jpg'),spec,recu))
    receipt=dict(id=key,credit='Poly Haven',license='CC0-1.0',source='https://polyhaven.com/a/'+key,
                 terms='https://polyhaven.com/license',category=cat,files=entries)
    record(base/'source.json',json.dumps(receipt,indent=2).encode())
    print('OK',name,sum(x['bytes'] for x in entries),flush=True)
    return receipt
def main(root):
    print('Ressources fournies par Poly Haven • https://polyhaven.com/ • CC0',flush=True)
    for cat in RAYONS:(root/cat).mkdir(exist_ok=True,parents=True)
    allfiles=[]
    for key in CHOIX:
        try:allfiles.append(prepare(root,key))
        except Exception as e:print('ÉCHEC',key,type(e).__name__,e,flush=True)
    if len(allfiles)!=len(CHOIX):raise SystemExit(2)
    record(root/'Licenses & Credits'/'sources-quai.json',json.dumps(allfiles,indent=2).encode())
    print('Octets utiles',sum(f['bytes'] for x in allfiles for f in x['files']))
if __name__=='__main__':main(Path(sys.argv[1]).resolve())
