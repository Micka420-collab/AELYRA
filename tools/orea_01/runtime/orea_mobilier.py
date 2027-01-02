"""Oréa | catalogue et contraintes du décor, partagés par le jeu et le service local.

Origine au seuil de chaque maison. +Y vers la cheminée, X vers le coffre,
mètres, angle Unreal en degrés. Le pivot du meuble est au centre de son socle.
L'axe z est compté depuis le parquet, sans les irrégularités du tapis tissé.
"""
from math import cos, sin, radians, isfinite
from typing import NamedTuple
from unicodedata import normalize

class Fiche(NamedTuple):
    asset: str
    nom: str
    famille: str
    largeur: float
    profondeur: float
    hauteur: float

CATALOG = {
    'table': Fiche('TableCorail','Table de corail','Salon',1.04,.62,.56),
    'siege': Fiche('FauteuilAstre','Fauteuil astral','Salon',.70,.69,1.08),
    'bahut': Fiche('BahutPhare','Bahut du phare','Salon',.93,.43,.84),
    'livres': Fiche('BibliothequeSel','Bibliothèque de sel','Salon',1.04,.40,1.87),
    'tapis': Fiche('TapisSoleil','Tapis solaire','Textiles',1.55,1.10,.026),
    'trophee': Fiche('TropheeCerf','Cerf des cimes','Collection',.49,.32,.71),
    'iris': Fiche('JardiniereIris','Iris des marais','Collection',.62,.38,.72),
    'bougie': Fiche('BougeoirRoy','Bougeoir royal','Lumière',.24,.21,.38),
    'repas': Fiche('SouperMarin','Souper du marin','Collection',.35,.31,.21),
    'harpe': Fiche('HarpeMarees','Harpe des marées','Collection',.59,.38,1.22),
    'atlas': Fiche('AtlasOuvert','Atlas du quai','Collection',.40,.28,.09),
    'banniere': Fiche('BanniereRoyale','Bannière royale','Textiles',.80,.10,1.40),
    'lustre': Fiche('LustreRoy','Lustre royal','Lumière',.50,.50,.60),
}
FAMILLES = ('Tout', 'Favoris', *dict.fromkeys(f.famille for f in CATALOG.values()))
STYLES = ('Origine', 'Aurore', 'Crépuscule')
LIGHTS = ('Éteinte', 'Ambre', 'Clair de lune')
MAX_ITEMS = 12
# Largeur, profondeur et position locale du coffre (ruedunord.py / orea_rules.py).
ROOM = {'MaisonBraise': (9.077,7.535,2.68,1.51),
        'MaisonBrume': (10.632,8.107,3.15,1.52),
        'MaisonSauge': (9.648,7.628,2.85,1.48)}
# Le bâti de chaque maison décide des obstacles, des lustres et du tapis de salon. La Maison de la Sauge
# passera à 'sauge07' (tools/orea_01/sauge07) dans la même fusion que sa nouvelle carte : le jeu et le service lisent ceci.
BATI = {'MaisonBraise':'origine','MaisonBrume':'origine','MaisonSauge':'origine'}
SUPPORT = ('table','bahut')
SMALL = ('bougie','repas','atlas','trophee','iris')
EPS = .00001

def fold(word):
    return normalize('NFKD',word.lower()).encode('ascii','ignore').decode()

def search(name='', family='Tout', favorites=()):
    # L'atelier ne lit que des lettres : « tabledecorail » doit trouver la table de corail.
    voulu=fold(name).replace(' ','')
    return [k for k,f in CATALOG.items() if voulu in fold(f.nom).replace(' ','')
            and (family=='Tout' or family==f.famille or family=='Favoris' and k in favorites)]

def _axes(degrees):
    a=radians(degrees)
    return (cos(a),-sin(a)),(sin(a),cos(a))

def _point(x,y,angle):
    u,v=_axes(angle)
    return x*u[0]+y*v[0],x*u[1]+y*v[1]

class Box(NamedTuple):
    x: float
    y: float
    w: float
    d: float
    yaw: float=0
    z: float=0
    h: float=4

def box(item):
    f=CATALOG[item['kind']]
    return Box(item['x'],item['y'],f.largeur,f.profondeur,item['yaw'],item['z'],f.hauteur)

def _radius(rect, axis):
    u,v=_axes(rect.yaw)
    return (rect.w*abs(u[0]*axis[0]+u[1]*axis[1])+rect.d*abs(v[0]*axis[0]+v[1]*axis[1]))*.5

def overlaps(a,b,margin=.012):
    """Séparation sur les axes des deux empreintes et en hauteur."""
    if a.z+a.h <= b.z+EPS or b.z+b.h <= a.z+EPS:
        return False
    for axis in (*_axes(a.yaw),*_axes(b.yaw)):
        dist=abs((a.x-b.x)*axis[0]+(a.y-b.y)*axis[1])
        if dist+EPS >= _radius(a,axis)+_radius(b,axis)+margin:
            return False
    return True

def _contains(outer,inner,margin=.009):
    for axis,limit in zip(_axes(outer.yaw),(outer.w/2,outer.d/2)):
        gap=abs((outer.x-inner.x)*axis[0]+(outer.y-inner.y)*axis[1])
        if gap+_radius(inner,axis)+margin>limit+EPS:
            return False
    return True

def _sauge07(w,d,cx,cy):
    """La Maison Sauge 07 : deux foyers, l'escalier de la mezzanine et un pupitre. Le reste du sol est libre."""
    return (('entrée',Box(0,1.28,2.38,2.56,0,0,2.8)),
            ('accès au coffre',Box(cx*.5,1.62,cx,1.04,0,0,2.1)),
            ('coffre',Box(cx,cy,1.42,1.19,0,0,1.45)),
            ('cheminée',Box(-1.86,6.82,2.34,1.61)),
            ('poêle',Box(-3.2,1.78,1.24,1.03)),
            ('escalier',Box(-4.347,3.11,.954,2.98)),
            ('escalier',Box(-2.56,4.125,2.62,.95)),
            ('poteau',Box(1.45,4.71,.28,.28)),
            ('pupitre',Box(-2.35,2.72,.66,.56,0,0,1.3)),
            ('accès au pupitre',Box(-1.55,2.72,.90,.90,0,0,1.9)),
            ('poutre',Box(0,2.62,w,.29,0,2.57,.29)),
            ('lanterne',Box(1.45,4.50,.30,.30,0,1.55,.95)),               # au poteau, puis au coude du poêle : elles restent après l'achat
            ('lanterne',Box(-3.54,1.03,.30,.30,0,1.58,.95)),
            ('mezzanine',Box(0,(4.6+d)/2,w,d-4.6,0,2.49,1.1)),
            *(('fenêtre',Box(s*w/3,.2,1.344,.40,0,.84,1.65)) for s in (-1,1)))

def _murs(key):
    """Retraits d'une maison : (cloison de côté, rue, fond) pour accrocher, puis (largeur, profondeur) gardées libres le long des murs.

    Les maisons d'origine ont des murs épais en dedans de leur mesure ; la Sauge 07 se mesure à la face même de l'enduit, et ses poutres en sortent de 6 cm."""
    return ((.11,.11,.11),(.12,.12)) if BATI[key]=='sauge07' else ((.38,.26,.26),(.66,.40))

def plafond(key,y):
    """Hauteur libre au-dessus d'un point du sol, pour la caméra de l'atelier : sous les solives, ou sous le plancher de la mezzanine."""
    return 2.30 if BATI[key]=='sauge07' and y>4.35 else 3.41

def fixed(key):
    """Décors déjà sculptés et dégagements de la porte, du coffre et du bureau."""
    w,d,cx,cy=ROOM[key]
    if BATI[key]=='sauge07':return _sauge07(w,d,cx,cy)
    return (('entrée',Box(0,1.28,2.38,2.56,0,0,2.8)),
            ('accès au coffre',Box(cx*.5,1.62,cx,1.04,0,0,2.1)),
            ('coffre',Box(cx,cy,1.42,1.19,0,0,1.45)),
            ('bibliothèque',Box(.412*w-.074,2.68,.78,2.43,0,0,1.48)),
            ('lit',Box(w*.292,d-1.85,2.39,3.13,0,0,2.16)),
            ('cheminée',Box(-w*.194,d-.96,2.32,1.93)),
            ('bureau',Box(-.286*w,3.,1.82,1.20,0,0,1.85)),
            ('accès au bureau',Box(-.155*w,2.29,w*.249,1.,0,0,2.1)),
            ('suspension',Box(0,3.57,1.49,1.49,0,2.48,1.5)),
            ('écusson',Box(0,d-.41,1.34,.40,0,1.45,2.2)),
            ('poutre',Box(0,.27,2.58,.33,0,2.3,1.56)),
            *(('lanterne',Box(s*(w/2-.53),d-.60,.71,.96,0,1.75,1.8)) for s in (-1,1)))

def child_of(child, parent):
    return (parent['kind'] in SUPPORT and child['kind'] in SMALL and
            abs(child['z']-CATALOG[parent['kind']].hauteur)<EPS and
            _contains(box(parent),box(child)))

def _wall(key,x,y):
    w,d,*_=ROOM[key]
    (cote,rue,fond),_=_murs(key)
    side,back=w*.5-cote,d-fond
    # Face +Y orientée vers la pièce. La hauteur suit la cimaise au-dessus des boiseries.
    wall=min(((abs(-side-x),-side,y,90),(abs(side-x),side,y,270),
              (abs(y-rue),x,rue,0),(abs(back-y),x,back,180)),key=lambda a:a[0])
    return tuple(round(v,4) for v in wall[1:])

def candidate(key,kind,x,y,yaw,items=(),grid=True):
    """Applique aimantation, accrochage et grille au brouillon, avant validate."""
    if grid:
        x,y=round(4*x)/4,round(4*y)/4
    z=0.
    if kind=='banniere':
        x,y,yaw=_wall(key,x,y)
        z=1.38
    elif kind=='lustre':
        step=ROOM[key][0]/9
        x=round(x/step)*step
        z=2.935
        if BATI[key]=='sauge07':            # pendu à l'entrait, la seule poutre au milieu du volume
            y,z=2.62,1.97
    elif grid:
        for i in items:
            if abs(x-i['x'])<.08:x=i['x']
            if abs(y-i['y'])<.08:y=i['y']
    item=dict(kind=kind,x=round(x,4),y=round(y,4),z=z,yaw=round(yaw,3)%360)
    if kind in SMALL:
        for i in items:
            if i['kind'] not in SUPPORT:continue
            base=box(i)
            if _contains(base,box(item)):
                item['z']=base.h
                break
            if grid and abs(x-i['x'])<=.145 and abs(y-i['y'])<=.145:
                center={**item,'x':i['x'],'y':i['y'],'z':base.h}
                if _contains(base,box(center)):
                    return center
    return item

def revised(items,idx,draft):
    """Déplace également les objets posés sur le meuble, sans altérer la sauvegarde."""
    if idx is None:return items+[draft]
    if draft is None:return items[:idx]+items[idx+1:]
    old=items[idx]
    new=list(items)
    new[idx]=draft
    for j,obj in enumerate(items):
        if not child_of(obj,old):continue
        angle=draft['yaw']-old['yaw']
        a,b=_point(obj['x']-old['x'],obj['y']-old['y'],angle)
        new[j]={**obj,'x':round(draft['x']+a,6),'y':round(draft['y']+b,6),'yaw':(obj['yaw']+angle)%360}
    return new

def lift(item,items,key='MaisonBraise'):
    """Compense les reliefs du tapis fixe du salon et des tapis ajoutés."""
    if item['z'] and item['kind'] in SMALL:
        parent=next((i for i in items if child_of(item,i)),None)
        if parent:return lift(parent,items,key)
    if item['z']:return 0.
    shape=box(item)
    cm=0.
    if BATI[key]=='origine' and overlaps(shape,Box(0,3.57,3.68,4.42),0):
        cm=.081 if overlaps(shape,Box(0,3.55,.91,.91,45),0) else .043
    for i in items:
        if i['kind']=='tapis' and item['kind']!='tapis' and overlaps(shape,box(i),0):
            return max(cm,lift(i,items,key)+CATALOG['tapis'].hauteur)
    return cm

def reprise(config,key):
    """Un plan dessiné pour d'anciens murs : chaque meuble que les nouveaux gênent retourne à l'atelier, les autres ne bougent pas.

    Les murs d'origine rendent le plan tel quel : une sauvegarde abîmée reste refusée."""
    if BATI.get(key)=='origine' or type(config) is not dict or type(config.get('items')) is not list or len(config['items'])>MAX_ITEMS:
        return config
    gardes=[]
    for item in sorted(config['items'],key=lambda i:bool(type(i) is dict and i.get('z'))):       # les supports avant ce qu'ils portent
        try:validate({**config,'items':gardes+[item]},key)
        except ValueError as e:
            if str(e) in ('Plan non valide','Meuble inconnu'):return config                          # abîmé, et non mal placé
            if type(item) is dict and item.get('kind') in ('banniere','lustre'):
                item=candidate(key,item['kind'],item['x'],item['y'],item['yaw'],grid=False)           # un lustre reprend la poutre d'ici
                try:validate({**config,'items':gardes+[item]},key)
                except ValueError:continue
            else:continue
        gardes.append(item)
    return config if len(gardes)==len(config['items']) and all(i in config['items'] for i in gardes) else {**config,'items':gardes}

def validate(config,key='MaisonBraise'):
    """Refuse une configuration entière en cas d'erreur, sans la modifier."""
    def need(cond,msg='Plan non valide'):
        if not cond:raise ValueError(msg)
    need(type(key) is str and key in ROOM,'Propriété inconnue')
    need(type(config) is dict and set(config)=={'items','style','light','grid','favorites'})
    for field in ('style','light'):
        need(type(config[field]) is int and 0<=config[field]<3)
    need(type(config['grid']) is bool)
    fav=config['favorites']
    need(type(fav) is list and len(fav)<=len(CATALOG) and all(type(k) is str and k in CATALOG for k in fav))
    need(len(fav)==len(set(fav)))
    items=config['items']
    need(type(items) is list and len(items)<=MAX_ITEMS,'12 meubles maximum')
    for item in items:
        need(type(item) is dict and set(item)=={'kind','x','y','z','yaw'})
        need(type(item['kind']) is str and item['kind'] in CATALOG,'Meuble inconnu')
        need(all(type(item[p]) in (int,float) and -360<=item[p]<=360 and isfinite(item[p])
                 for p in ('x','y','z','yaw')))
        need(0<=item['yaw']<360 and 0<=item['z']<3.6)
    w,d,*_=ROOM[key]
    _,(large,long)=_murs(key)
    room=Box(0,d/2,w-large,d-long)
    obstacles=fixed(key)
    for n,item in enumerate(items):
        k=item['kind']
        rect=box(item)
        need(_contains(room,rect,0),'Hors des murs')
        if k in ('banniere','lustre'):
            goal=candidate(key,k,rect.x,rect.y,rect.yaw,grid=False)
            need(all(abs(item[p]-goal[p])<EPS for p in ('x','y','yaw','z')),'Ancrage incorrect')
        elif rect.z!=0:
            need(any(child_of(item,p) for p in items),'Retire les objets posés')
        for label,solid in obstacles:
            need(not overlaps(rect,solid),'Obstacle • '+label)
        for other in items[:n]:
            if (k=='tapis') != (other['kind']=='tapis'):continue
            need(not overlaps(rect,box(other)),'Obstacle • '+CATALOG[other['kind']].nom)
