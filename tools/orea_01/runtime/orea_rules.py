"""Oréa | économie, équipement et cadastre sans dépendance au moteur."""
from contextlib import contextmanager
from pathlib import Path
import copy
import math
import os
import json
import tempfile

HOUSES = {
    # point devant le seuil, prix et emplacement du coffre privé
    'MaisonBrume': ('Maison de la Brume', -165.20, 10.32, 275, -162.05, 11.84),
    'MaisonBraise': ('Maison de la Braise', -153.70, 11.87, 135, -151.02, 13.38),
    'MaisonSauge': ('Maison de la Sauge', -125.72, 10.60, 195, -122.87, 12.08),
}
DROPS = {
    'escale': ('Cœur du quai', -143.8, .47, 110, 'Cristal'),
    'brume': ('Sceau du guet', -166.27, 3.80, 95, 'Sceau'),
    'jardin': ('Fiole de rosée', -123.22, -5.70, 100, 'Fiole'),
    'marin': ('Éclat des marins', -149.70, -9.60, 145, 'Cristal'),
    'coffre': ('Coffre du passeur', -136.90, -8.25, 160, 'Perle'),
}
ITEMS = tuple(dict.fromkeys(d[-1] for d in DROPS.values()))
CRESTS = {'Brume':'Lune des marées', 'Braise':'Oiseau de feu', 'Sauge':'Cerf de jade'}
DESKS = {'MaisonBrume':(-168.24,13.32), 'MaisonBraise':(-156.30,14.87), 'MaisonSauge':(-128.48,13.60)}
ARMES = {'aube':'Lame de l’Aube','marees':'Hache des marées','phenix':'Sabre du Phénix'}
SOURCES = {'aube':None,'marees':'escale','phenix':'coffre'}
SLOTS = 3

def hinge(tags, yaw=0.):
    """Gonds d'une porte : lacet fermé, angle d'ouverture, charnière en cm derrière le pivot.

    L'étiquette « Battant=degrés,cm » les donne ; sans elle, la porte est celle des trois premières maisons."""
    for tag in tags:
        if tag.startswith('Battant='):
            opening, back = (float(x) for x in tag[8:].split(','))
            if not abs(opening) <= 180. or not 0. <= back <= 100.:
                raise ValueError('Battant refusé : ' + tag)
            return yaw, opening, back
    return 0., -176., 37.

def swing_door(hinge, q):
    """Décalage x, y en cm et lacet d'une porte ouverte à la fraction q, freinée au départ et à l'arrivée."""
    closed, opening, back = hinge
    angle = opening*q*q*(3.-2.*q)
    a, c = math.radians(angle), math.radians(closed)
    x, y = -back*math.sin(a), -back*(1.-math.cos(a))
    return x*math.cos(c)-y*math.sin(c), x*math.sin(c)+y*math.cos(c), closed+angle

def available(taken, arme):
    return type(arme) is str and arme in SOURCES and (SOURCES[arme] is None or SOURCES[arme] in taken)

def default_layout():
    return {'items': [], 'style': 0, 'light': 1, 'grid': True, 'favorites': []}

def new_plans():
    return {'actif':0, 'configs':[default_layout() for _ in range(SLOTS)]}

def validate_layout(config,key):
    # La validation spatiale est identique dans l'aperçu et dans l'autorité.
    from orea_mobilier import validate
    validate(config,key)

def empty():
    return dict.fromkeys(('or',) + ITEMS, 0)
def initial():
    return dict(version=3, sac={**empty(), 'or':35}, banque=empty(), maisons={}, prises=[],
                blasons={}, arme='aube', plans={})

def check(d):
    def require(ok):
        if not ok:
            raise ValueError('Sauvegarde Oréa incohérente. Aucune écriture.')
    require(isinstance(d, dict) and type(d.get('version')) is int)
    # Migration en mémoire. L'ancien fichier reste intact jusqu'à la prochaine transaction.
    v2_keys=set(initial())-{'plans','arme'}
    if d['version']==1:
        require(set(d)==v2_keys-{'blasons'})
        d={**d,'blasons':{},'version':2}
    if d['version']==2:
        require(set(d)==v2_keys)
        d={**d,'plans':{},'arme':'aube','version':3}
    require(set(d)==set(initial()) and d['version']==3)
    homes, taken = d['maisons'], d['prises']
    require(isinstance(homes, dict) and set(homes)<=set(HOUSES))
    require(isinstance(d['blasons'], dict) and set(d['blasons'])<=set(homes))
    require(all(type(v)==str and v in CRESTS for v in d['blasons'].values()))
    require(isinstance(taken, list) and all(type(k)==str and k in DROPS for k in taken) and len(set(taken))==len(taken))
    require(available(taken,d['arme']))
    require(type(d['plans']) is dict and set(d['plans'])<=set(homes))
    from orea_mobilier import reprise
    for key,plans in list(d['plans'].items()):
        require(type(plans) is dict and set(plans)=={'actif','configs'})
        require(type(plans['actif']) is int and plans['actif'] in range(SLOTS))
        require(type(plans['configs']) is list and len(plans['configs'])==SLOTS)
        configs=[reprise(config,key) for config in plans['configs']]         # en mémoire : le fichier reste intact
        if any(a is not b for a,b in zip(configs,plans['configs'])):
            d={**d,'plans':{**d['plans'],key:{**plans,'configs':configs}}}
        for config in configs:
            validate_layout(config,key)
    expected = initial()['sac']
    for k in taken:
        row = DROPS[k]
        expected['or'] += row[3]
        expected[row[4]] += 1
    expected['or'] -= sum(HOUSES[k][3] for k in homes)
    for bag in [d['sac'], d['banque'], *homes.values()]:
        require(isinstance(bag,dict) and set(bag)==set(expected))
        for k,v in bag.items():
            require(type(v)==int and v>=0)
            expected[k] -= v
    require(all(v==0 for v in expected.values()))
    return d

def summary(bag):
    parts = [str(bag['or'])+' or']
    plurals={'Cristal':'cristaux','Sceau':'sceaux','Fiole':'fioles','Perle':'perles'}
    parts += [str(bag[k])+' '+(k.lower() if bag[k]==1 else plurals[k]) for k in ITEMS if bag[k]]
    return '  ·  '.join(parts)

class Lecture:
    """Consultation d'un état confirmé, utilisable côté client comme côté serveur."""
    def unlocked(self,arme):
        return available(self.data['prises'],arme)
    def crest(self,key):
        return self.data['blasons'].get(key,key.removeprefix('Maison'))
    def active(self,key):
        p=self.data['plans'].get(key)
        return p['actif'] if p else 0
    def layout(self,key):
        p=self.data['plans'].get(key)
        return copy.deepcopy(p['configs'][p['actif']]) if p else default_layout()

@contextmanager
def transaction(path):
    # Le verrou survit au renommage atomique du JSON. Deux processus qui ouvrent
    # le même profil ne peuvent pas tous deux écrire à partir du même état lu.
    with path.with_name('.'+path.name+'.lock').open('a+b') as handle:
        try:
            if os.name=='nt':
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(handle,fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise OSError('Profil occupé par une autre session.') from exc
        yield  # La fermeture du descripteur libère le verrou même sur erreur.

class Partie(Lecture):
    """Partie en mémoire. Seul un chemin de test explicite active la fixture sur disque."""
    def __init__(self, path):
        self.path = Path(path) if path is not None else None
        self.data = self._read() if self.path is not None else initial()
    def _read(self):
        try:
            return check(json.loads(self.path.read_text(encoding='utf-8-sig')))
        except FileNotFoundError:
            return initial()
    def commit(self,d,msg):
        d=check(d)
        if self.path is None:
            self.data=d
            return True,msg
        self.path.parent.mkdir(exist_ok=True,parents=True)
        with transaction(self.path):
            if self._read() != self.data:
                raise ValueError('Profil modifié dans une autre session. Relance la partie.')
            self._write(d)
        self.data=d
        return True,msg
    def _write(self,d):
        temp=None
        try:
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=self.path.parent,
                                             delete=False, prefix='.orea-',suffix='.tmp') as f:
                temp=Path(f.name)
                json.dump(d,f,ensure_ascii=False,indent=2,allow_nan=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp,self.path)
        finally:
            if temp is not None and temp.exists():
                temp.unlink()
    def loot(self,key):
        if type(key) is not str or key not in DROPS:
            return False,'Butin introuvable'
        row=DROPS[key]
        d=copy.deepcopy(self.data)
        if key in d['prises']:
            return False,'Butin déjà ramassé'
        d['prises'].append(key)
        d['sac']['or']+=row[3]
        d['sac'][row[4]]+=1
        name=next((ARMES[k] for k,source in SOURCES.items() if source==key),None)
        extra='   •   '+name if name else ''
        return self.commit(d,f'+{row[3]} or   •   {row[4]} obtenu'+extra)
    def equip(self,arme):
        if not self.unlocked(arme):
            return False,'Arme verrouillée'
        if arme==self.data['arme']:
            return False,'Arme déjà équipée'
        return self.commit({**self.data,'arme':arme},'Équipée   •   '+ARMES[arme])
    def buy(self,key):
        if type(key) is not str or key not in HOUSES:
            return False,'Maison introuvable'
        name,_,_,price,*_=HOUSES[key]
        d=copy.deepcopy(self.data)
        if key in d['maisons']:
            return False,'Tu possèdes déjà cette maison'
        if d['sac']['or']<price:
            return False,f"Il manque {price-d['sac']['or']} or dans ton sac"
        d['sac']['or']-=price
        d['maisons'][key]=empty()
        return self.commit(d,f'{name} acquise   •   −{price} or')
    def sell(self,key):
        if type(key) is not str or key not in self.data['maisons']:
            return False,'Maison verrouillée'
        d=copy.deepcopy(self.data)
        price=HOUSES[key][3]
        for k,v in d['maisons'].pop(key).items():
            d['sac'][k]+=v
        d['sac']['or']+=price
        d['blasons'].pop(key,None)
        d['plans'].pop(key,None)
        return self.commit(d,f'Vente   •   +{price} or et contenu du coffre rendu')
    def furnish(self,key,config):
        if type(key) is not str or key not in self.data['maisons']:
            return False,'Maison verrouillée'
        try:
            validate_layout(config,key)
        except ValueError as exc:
            return False,str(exc)
        if self.layout(key)==config:
            return False,'Plan inchangé'
        d=copy.deepcopy(self.data)
        plans=d['plans'].setdefault(key,new_plans())
        plans['configs'][plans['actif']]=copy.deepcopy(config)
        return self.commit(d,'Aménagement enregistré')
    def activate(self,key,index):
        if type(key) is not str or key not in self.data['maisons']:
            return False,'Maison verrouillée'
        if type(index) is not int or index not in range(SLOTS):
            return False,'Plan inconnu'
        if self.active(key)==index:
            return False,'Plan déjà actif'
        d=copy.deepcopy(self.data)
        d['plans'].setdefault(key,new_plans())['actif']=index
        return self.commit(d,f'Plan {index+1} actif')
    def decorate(self,key,delta=1):
        if type(key) is not str or key not in self.data['maisons']:
            return False,'Maison verrouillée'
        if type(delta) is not int or delta not in (-1,1):
            return False,'Direction inconnue'
        options=tuple(CRESTS)
        name=options[(options.index(self.crest(key))+delta)%len(options)]
        d=copy.deepcopy(self.data)
        d['blasons'][key]=name
        return self.commit(d,'Blason installé    •    '+CRESTS[name])
    def transfer(self,key,deposit,mode='tout'):
        if type(key) is not str or type(deposit) is not bool:
            return False,'Transfert invalide'
        d=copy.deepcopy(self.data)
        store=d['banque'] if key=='banque' else d['maisons'].get(key)
        if store is None:
            return False,'Maison verrouillée'
        src,dest=(d['sac'],store) if deposit else (store,d['sac'])
        moved=empty()
        if mode not in ('tout','objets','or'):
            raise ValueError(mode)
        for k,v in src.items():
            if mode=='objets' and k=='or' or mode=='or' and k!='or':
                continue
            src[k]=0
            moved[k]=v
            dest[k]+=v
        if not sum(moved.values()):
            return False,'Rien à transférer'
        return self.commit(d,('Dépôt   •   ' if deposit else 'Retrait   •   ')+summary(moved))
