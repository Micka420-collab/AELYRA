"""Oréa • ce que montre l'interface, sans aucun appel au moteur.

Le jeu compose neuf lignes de texte. Ce module en tire des titres, des touches et leurs actions,
range le tout par écran, puis suit les recharges, la jauge de vie et la carte. La vue
(orea_interface.py) n'a plus qu'à poser le résultat : ces règles se testent hors d'Unreal et
passeront telles quelles en C++.
"""
import math
import re
from typing import NamedTuple

from orea_voies import VOIES
from orea_maquette import RANGEES,OR,IVOIRE,BRUME,JADE,UNITES,echelle

# Nom d'une touche dans les textes du jeu, puis gravure sur son cabochon.
TOUCHES={**{c:c for c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ123'},
         'Tab':'Tab','Maj':'Maj','Espace':'Espace','ZQSD':'ZQSD','Entrée':'Entrée','Flèches':'Flèches',
         'Molette':'Molette','Clic':'Clic','Gauche et droite':'← →','R / T':'R  T','Retour arrière':'Retour'}
SEPARATEURS={'·','•','/','+'}
NOMBRE=re.compile(r'[-+]?\d+(?:[.,]\d+)?')


class Commande(NamedTuple):
    """Une touche et son action. Sans touche, une simple mention à lire."""
    touche:str
    action:str


class Lecture(NamedTuple):
    mentions:tuple
    commandes:tuple

    @property
    def touches(self):
        return tuple(c for c in self.commandes if c.touche)

    @property
    def suites(self):
        return tuple(c.action for c in self.commandes if not c.touche)


class Fiche(NamedTuple):
    """Plaque du lieu, de l'objet ou de la personne à portée."""
    titre:str=''
    sous_titre:str=''
    texte:str=''
    rangs:tuple=()
    icone:str='Rose'


class Rangee(NamedTuple):
    """Ligne d'un panneau : une touche et un texte à gauche, une touche et un texte à droite."""
    touche:str=''
    texte:str=''
    touche2:str=''
    texte2:str=''
    style:str='texte'


class Panneau(NamedTuple):
    titre:str=''
    detail:str=''
    texte:str=''
    rangees:tuple=()
    icone:str=''


class Avis(NamedTuple):
    texte:str
    icone:str='Rose'
    teinte:tuple=(1.,1.,1.)
    touche:str=''


class Joueur(NamedTuple):
    nom:str
    points:str
    vie:float


class Ecran(NamedTuple):
    """Tout ce qui est visible, écran par écran. Une case vide cache son groupe."""
    mode:str
    joueur:Joueur|None=None
    ville:tuple=()
    avis:Avis|None=None
    barre:tuple=()
    fiche:Fiche|None=None
    gauche:Panneau|None=None
    droite:Panneau|None=None
    aide:tuple=()


# ---------------------------------------------------------------------------------------------
# Lecture des lignes du jeu
# ---------------------------------------------------------------------------------------------
def francais(texte):
    """Virgule décimale et signe moins typographique."""
    texte=re.sub(r'(?<=\d)\.(?=\d)',',',texte)
    return re.sub(r'(?<![\w-])-(?=\d)','−',texte)


def resserrer(texte):
    """« A E L Y R A » s'écrit AELYRA : l'espacement appartient à la police."""
    return re.sub(r'\b(?:\w ){2,}\w\b',lambda m:m.group().replace(' ',''),texte)


def morceaux(texte):
    return [m for m in re.split(r'\s{2,}',texte.strip()) if m]


def lire(texte):
    """Sépare les touches, leurs actions et les simples mentions d'une ligne."""
    mentions,commandes=[],[]
    attente=separe=False
    parties=morceaux(texte)
    for i,m in enumerate(parties):
        if m in SEPARATEURS:
            separe=True
            continue
        nom=m[1:-1] if m[0]=='[' and m[-1]==']' else m
        suite=parties[i+1] if i+1<len(parties) else ''
        # « X  1.25 » est une coordonnée : une touche annonce toujours un mot.
        if nom in TOUCHES and not attente and suite and suite not in SEPARATEURS and not (
                len(nom)==1 and nom.isalpha() and NOMBRE.fullmatch(suite)):
            commandes.append([TOUCHES[nom],''])
            attente=True
        elif attente:
            commandes[-1][1]=francais(m)
            attente=False
        elif commandes and separe and commandes[-1][1]=='Filtre':
            commandes[-1][1]+=' : '+m
        elif commandes:commandes.append(['',francais(m)])
        else:mentions.append(francais(m))
        separe=False
    return Lecture(tuple(mentions),tuple(Commande(*c) for c in commandes))


def propre(texte):
    """Une phrase d'avis : séparateurs unifiés, espaces de mise en page retirés."""
    sortie=''
    for m in morceaux(texte):
        if m in SEPARATEURS:sortie+=' + ' if m=='+' else ' · '
        elif not sortie or sortie.endswith((' · ',' + ')):sortie+=m
        else:sortie+=' '+m
    return francais(resserrer(sortie)).strip(' ·')


def capitale(texte):
    return texte[:1].upper()+texte[1:]


def rangs(commandes,largeur=4):
    """Répartit les touches sur une ligne, ou sur deux lignes équilibrées."""
    commandes=tuple(commandes)
    if len(commandes)<=largeur:return (commandes,) if commandes else ()
    moitie=(len(commandes)+1)//2
    return commandes[:moitie],commandes[moitie:]


ICONES={'indice':'Loupe','parler':'Parole','loot':'Butin','buy':'Maison','crest':'Blason','store':'Coffre'}


def fiche(titre,corps,cible=None,lieu=''):
    """Plaque du bas à partir du titre et du corps composés par le jeu."""
    if not titre and not corps:return None
    t,c=lire(titre),lire(corps)
    noms=[resserrer(m) for m in t.mentions]
    commandes=[*t.touches]
    suites=[*t.suites]
    texte=''
    if c.touches:
        commandes+=c.touches
        suites+=[*c.mentions,*c.suites]
    elif cible and cible[0] in ('parler','indice'):texte=francais(corps.strip())
    elif corps:suites.append(propre(corps))
    if not noms and cible and suites:noms=[suites.pop(0)]
    if not noms:noms=['Premiers pas'] if any(x.touche=='ZQSD' for x in commandes) else ['Inventaire']
    nom,details=noms[0],noms[1:]+suites
    if ', ' in nom and (texte or not details):
        nom,role=nom.split(', ',1)
        details.insert(0,capitale(role))
    action=cible[0] if cible else ''
    icone=ICONES.get(action) or {'seuil':'Maison','interieur':'Foyer','armurerie':'Enclume','sac':'Sac'}.get(lieu,'Rose')
    if cible==('store','banque'):icone='Pieces'
    return Fiche(nom,' · '.join(details),texte,rangs(commandes),icone)


# ---------------------------------------------------------------------------------------------
# Avis en haut de l'écran
# ---------------------------------------------------------------------------------------------
ACTIONS={n:v for v in VOIES.values() for n in (v.technique,v.frappe)}
MOTS_OR=re.compile(r'\bor\b|banque|vente|coffre|dépos|retir|transf',re.I)


def avis(texte):
    if not texte:return None
    l=lire(texte)
    if len(l.commandes)==1 and l.touches and not l.mentions:return Avis(l.touches[0].action,touche=l.touches[0].touche)
    texte=propre(texte)
    v=ACTIONS.get(texte)
    if v:return Avis(texte,'Souffle',v.teinte)
    if texte.startswith('Repère'):return Avis(texte)
    return Avis(texte,'Pieces' if MOTS_OR.search(texte) else 'Rose')


# ---------------------------------------------------------------------------------------------
# Panneaux de l'inventaire, de l'atelier et des reliques
# ---------------------------------------------------------------------------------------------
def rangee(ligne):
    """Une ligne de liste. Le style dit comment la poser."""
    nu=ligne.strip()
    if not nu:return Rangee(style='vide')
    choisi=nu.startswith('›')
    favori=nu.endswith('  *')
    equipe=nu.endswith('   •')
    if choisi or favori or (ligne.startswith('    ') and not ligne.startswith('      ')):
        return Rangee(texte=nu.strip('› *').strip(),texte2='favori' if favori else '',style='choix' if choisi else 'element')
    l=lire(nu.removesuffix('•'))
    if l.touches:
        a=l.touches[0]
        if len(l.touches)>1:
            b=l.touches[1]
            return Rangee(a.touche,a.action,b.touche,b.action,'touches')
        return Rangee(a.touche,a.action,texte2='équipée' if equipe else ' · '.join(l.suites),
                      style='choix' if equipe else 'touches')
    if ligne.startswith('      '):return Rangee(texte=propre(nu),style='discret')
    if len(l.mentions)==2:
        a,b=l.mentions
        if a.isdigit():return Rangee(texte=b,texte2='× '+str(int(a)),style='valeur')
        return Rangee(texte=a,texte2=b,style='valeur')
    # Coordonnées : chaque axe reste avec sa valeur, et les valeurs se détachent entre elles.
    if l.mentions[:1]==('X',):return Rangee(texte=re.sub(r' (?=Y|\S+°)','   ',' '.join(l.mentions)))
    return Rangee(texte=propre(nu))


def panneau(texte):
    """Première ligne en en-tête, les autres en rangées. Les lignes vides de fin disparaissent."""
    lignes=texte.split('\n')
    while lignes and not lignes[0].strip():lignes.pop(0)
    while lignes and not lignes[-1].strip():lignes.pop()
    if not lignes:return None
    tete=lire(resserrer(lignes[0]))
    corps=lignes[1:]
    while corps and not corps[0].strip():corps.pop(0)
    if tete.touches or not tete.mentions:return Panneau(rangees=tuple(map(rangee,lignes)))
    return Panneau(capitale(tete.mentions[0].lower() if tete.mentions[0].isupper() else tete.mentions[0]),
                   ' · '.join((*tete.mentions[1:],*tete.suites)),'',tuple(map(rangee,corps)))


def inventaire(lignes):
    gauche,droite=panneau(lignes[7])._replace(icone='Enclume'),panneau(lignes[8])._replace(icone='Sac')
    reste=lire(lignes[1])
    if reste.touches:return gauche,droite
    # La banque figure déjà dans le sac ; le compte des butins vient de la ligne du haut.
    m=reste.mentions
    plus=tuple(Rangee(texte=a,texte2=b,style='valeur') for a,b in zip(m[::2],m[1::2]) if a!='Banque')
    r=list(droite.rangees)
    place=next((i+1 for i,x in enumerate(r) if x.texte=='Banque'),len(r))
    return gauche,droite._replace(rangees=(*r[:place],*plus,*r[place:]))


def atelier(lignes):
    """L'atelier garde toutes ses commandes : le catalogue à gauche, l'objet en main à droite."""
    maison,compte,style=lire(lignes[4]),lire(lignes[0]),lire(lignes[1])
    gauche=panneau(lignes[7])
    droite=panneau(lignes[8])
    plan=maison.touches[0] if maison.touches else Commande('','')
    tete=[Rangee(plan.touche,plan.action,texte2=compte.mentions[0] if compte.mentions else '',style='touches'),Rangee(style='vide')]
    # Pendant une recherche, le mot saisi prend la place du filtre.
    if gauche.titre:tete+=[Rangee(texte=gauche.titre,texte2=gauche.detail,style='valeur'),Rangee(style='vide')]
    gauche=Panneau(maison.mentions[0] if maison.mentions else 'Atelier',' · '.join(maison.mentions[1:]),'',(*tete,*gauche.rangees),'Maison')
    r=list(droite.rangees)
    objet=r.pop(0).texte if r else ''
    reglage=tuple(Rangee(c.touche,c.action,style='touches') for c in style.touches)
    pas=Rangee(texte=' · '.join(compte.mentions[1:]),style='discret')
    droite=Panneau(objet,' · '.join(x for x in (droite.titre,droite.detail) if x),'',(*r,*reglage,pas) if pas.texte else (*r,*reglage),'Foyer')
    return gauche,droite


def reliques(lignes):
    """L'histoire de la pièce à gauche, son rang et sa provenance à droite."""
    nom,etat,_,_,galerie,piece=lignes[:6]
    recit=[p.strip() for p in lignes[7].split('\n\n') if p.strip()]
    g=[resserrer(m) for m in lire(galerie).mentions]
    p=[resserrer(m) for m in lire(resserrer(piece)).mentions]
    e=lire(etat)
    texte=' '.join(recit[1].split()) if len(recit)>1 else ''
    gauche=Panneau(recit[0] if recit else '',' · '.join((*(x for x in g if x!='AELYRA'),capitale(' '.join(p[:1]).lower())+' '+' / '.join(p[1:]))),texte,icone='Parole')
    d=[x for x in lignes[8].split('\n') if x.strip()]
    r=[Rangee(c.touche,c.action,style='touches') for c in e.touches]
    if len(d)>1:r.append(Rangee(texte=d[0].strip(),texte2=d[1].strip(),style='valeur'))
    r+=[rangee(x) for x in d[2:]]
    return gauche,Panneau(nom.strip(),' · '.join((*e.mentions,*e.suites)),'',tuple(r))


# ---------------------------------------------------------------------------------------------
# Composition d'un écran
# ---------------------------------------------------------------------------------------------
PV=re.compile(r'(.+?)\s{2,}(\S+) / (\S+) PV')


def joueur(nom,vie):
    m=PV.fullmatch(nom.strip())
    if not m:return None
    return Joueur(m[1],francais(f'{m[2]} / {m[3]} PV'),max(0.,min(1.,float(vie or 0.))))


def composer(mode,lignes,cible=None,lieu=''):
    """Range les lignes du jeu selon l'écran ouvert. Rien de ce qu'elles disent n'est perdu."""
    lignes=tuple(lignes)+('',)*(10-len(lignes))
    if mode in ('cache','voies') or not any(lignes):return Ecran(mode)
    if mode=='atelier':
        g,d=atelier(lignes)
        return Ecran(mode,avis=avis(lignes[5]),gauche=g,droite=d,
                     aide=tuple(lire(x).commandes or tuple(Commande('',m) for m in lire(x).mentions) for x in lignes[2:4] if x))
    if mode=='reliques':
        g,d=reliques(lignes)
        return Ecran(mode,gauche=g,droite=d,aide=tuple(lire(x).commandes for x in lignes[2:4] if x))
    if mode=='portrait':
        return Ecran(mode,avis=avis(lignes[4]),aide=tuple(lire(x).commandes for x in lignes[2:4] if x))
    tete=lire(lignes[0]).mentions
    sous=lire(lignes[1])
    g=d=None
    if mode=='inventaire':
        g,d=inventaire(lignes)
        lieu='sac'
    note=avis(lignes[4])
    if mode=='exploration' and not note and not sous.touches and lignes[1]:note=avis(lignes[1])
    return Ecran(mode,joueur(lignes[5],lignes[6]),tuple(tete),note,sous.touches,
                 fiche(lignes[2],lignes[3],cible,lieu),g,d)


# ---------------------------------------------------------------------------------------------
# De l'écran composé aux éléments de la maquette
# ---------------------------------------------------------------------------------------------
STYLES={'choix':OR,'element':IVOIRE,'touches':IVOIRE,'texte':IVOIRE,'valeur':IVOIRE,'discret':BRUME,'vide':IVOIRE}


class Etat(dict):
    """(élément, propriété) → valeur. La vue ne pose que ce qui a changé depuis la dernière fois."""
    def texte(self,nom,v,couleur=None):
        self[nom,'texte']=v
        if couleur:self[nom,'couleur']=couleur

    def visible(self,nom,v,reserver=False):
        """Un élément caché rend sa place, sauf si on la lui réserve pour garder l'alignement."""
        self[nom,'visible']='place' if reserver and not v else bool(v)
        return bool(v)

    def commandes(self,nom,liste,nombre):
        if not self.visible(nom,liste):return
        for i in range(nombre):
            c=liste[i] if i<len(liste) else None
            if self.visible(f'{nom}_{i}Bloc',c):
                if self.visible(f'{nom}_{i}Fond',c.touche):self.texte(f'{nom}_{i}',c.touche)
                self.texte(f'{nom}_{i}Mot',c.action)

    def panneau(self,nom,p,image=''):
        if not self.visible(nom,p):return
        self.texte(nom+'Titre',p.titre)
        if self.visible(nom+'Detail',p.detail):self.texte(nom+'Detail',p.detail)
        if self.visible(nom+'Texte',p.texte):self.texte(nom+'Texte',p.texte)
        if self.visible(nom+'Icone',image or p.icone):self[nom+'Icone','image']=image or 'ICO_'+p.icone
        for i in range(RANGEES):
            n=f'{nom}_{i:02d}'
            r=p.rangees[i] if i<len(p.rangees) else None
            if not self.visible(n+'Place',r):continue
            if self.visible(n+'ToucheFond',r.touche,r.style=='discret'):self.texte(n+'Touche',r.touche)
            if self.visible(n+'Touche2Fond',r.touche2):self.texte(n+'Touche2',r.touche2)
            self.visible(n+'Puce',r.style=='choix' and not r.touche,r.style=='element')
            self.texte(n,r.texte,STYLES[r.style])
            self.texte(n+'Fin',r.texte2,JADE if r.texte2=='équipée' else IVOIRE if r.touche2 else BRUME)


# Portrait de la plaque du joueur : le visage regarde vers sa jauge.
PORTRAITS={'Kwang':'Portrait_Kwang','Yin':'Buste_Yin','Voyageur':'Buste_Voyageur'}


def etat(e,image='',voie='Voyageur'):
    """Valeur de chaque élément du HUD pour un écran donné."""
    s=Etat()
    jeu=e.mode in ('exploration','inventaire')
    if s.visible('Joueur',e.joueur):
        s.texte('JoueurNom',e.joueur.nom+' · '+e.joueur.points)
        s['JoueurPortrait','image']=PORTRAITS[voie]
    if s.visible('Ville',e.ville):
        s.texte('VilleNom',e.ville[0])
        s.texte('VilleOr',e.ville[1] if len(e.ville)>1 else '')
        s.texte('VilleMaison',e.ville[2] if len(e.ville)>2 else '')
    s.visible('Boussole',jeu and e.ville)
    if s.visible('Avis',e.avis):
        s.texte('AvisTexte',e.avis.texte)
        if s.visible('AvisToucheFond',e.avis.touche):s.texte('AvisTouche',e.avis.touche)
        if s.visible('AvisIcone',not e.avis.touche):
            s['AvisIcone','image']='ICO_'+e.avis.icone
            s['AvisIcone','teinte']=tuple(e.avis.teinte)
    if s.visible('Techniques',len(e.barre)==3):
        for slot in 'XL':s['Tech'+slot+'Icone','image']=f'Sort_{voie}_{slot}'
        for nom,c in zip(('TechX','TechL','TechK'),e.barre):
            s.texte(nom if nom=='TechK' else nom+'Touche',c.touche)
            s.texte('TechKMot' if nom=='TechK' else nom+'Nom',c.action)
    f=e.fiche
    if s.visible('Contexte',f):
        long=len(f.titre)>26 and not f.sous_titre
        s['CtxIcone','image']='ICO_'+f.icone
        if s.visible('CtxTitreLong',long):s.texte('CtxTitreLong',f.titre)
        if s.visible('CtxTitrePlace',not long):s.texte('CtxTitre',f.titre)
        if s.visible('CtxSousPlace',f.sous_titre):s.texte('CtxSous',f.sous_titre)
        if s.visible('CtxTexte',f.texte):s.texte('CtxTexte',f.texte)
        s.commandes('CtxC',f.rangs[0] if f.texte and f.rangs else (),1)
        libres=() if f.texte else f.rangs
        s.commandes('CtxA',libres[0] if libres else (),4)
        s.commandes('CtxB',libres[1] if len(libres)>1 else (),4)
    s.panneau('Gauche',e.gauche)
    s.panneau('Droite',e.droite,image if e.mode=='reliques' else '')
    if s.visible('Aide',e.aide):
        s.commandes('AideA',e.aide[0],4)
        s.commandes('AideB',e.aide[1] if len(e.aide)>1 else (),5)
    return s


def etat_voies(choix,message=''):
    """Valeur de chaque élément de l'écran des voies pour la voie choisie."""
    s=Etat()
    for i,(cle,v) in enumerate(VOIES.items()):
        n=f'Carte{i}'
        s.texte(n+'Nom',v.nom+' —')
        s.texte(n+'Classe',v.classe)
        s[n+'Portrait','image']='Portrait_'+cle
    v=VOIES[choix]
    s.texte('PanneauNom',v.nom)
    s.texte('PanneauStyle',propre(v.style))
    for slot,nom,delai,effet in (('X',v.technique,v.delai,v.effet),
                                 ('L',v.frappe,v.recharge,f'{v.degats} dégâts · Portée {v.portee} m')):
        n='Voie'+slot
        s[n+'Icone','image']=f'Sort_{choix}_{slot}'
        s.texte(n+'Touche',slot)
        s.texte(n+'Nom',f'{nom} · {delai} s')
        s.texte(n+'Effet',effet)
    s.texte('EntrerMot',message or 'Entrer dans Oréa')
    return s


def pilotes():
    """Éléments que le jeu modifie. Eux seuls deviennent des variables du Widget Blueprint."""
    c=Commande('E','Agir')
    p=Panneau('Titre','Détail','Texte',(Rangee('E','Agir','F','Agir','choix'),)*RANGEES,'Sac')
    plein=Ecran('inventaire',Joueur('Nom','PV',1.),('Ville','or','maison'),Avis('Avis',touche='E'),(c,)*3,
                Fiche('Lieu','Détail','',((c,)*4,(c,)*4)),p,p,((c,)*4,(c,)*5))
    parle=plein._replace(avis=Avis('Avis'),fiche=Fiche('Le dernier fût de la treizième marée','','Texte',((c,),)))
    jeu={nom for e in (plein,parle) for nom,_ in etat(e)}|{'JoueurVie','BoussoleCarte'}
    menu={nom for nom,_ in etat_voies('Kwang')}|{'Titre','Cartes','Panneau','Entrer','AideVoies','PanneauCorps','EntrerFond','EntrerMotPlace'}
    menu|={f'Carte{i}'+x for i in range(len(VOIES)) for x in ('','Fond','Choisie')}
    return {'WBP_Exploration':jeu,'WBP_ChoixVoie':menu}


# ---------------------------------------------------------------------------------------------
# Éléments vivants
# ---------------------------------------------------------------------------------------------
def borne(v,a=0.,b=1.):
    return max(a,min(b,v))


def approche(v,but,dt,vitesse):
    """Rapprochement exponentiel, identique à 30 ou à 120 images par seconde."""
    return but+(v-but)*math.exp(-vitesse*max(0.,dt))


class Jauge:
    """La vie tombe d'un coup ; la perte reste visible un instant, puis s'efface."""
    RETENUE=.38
    VITESSE=.62

    def __init__(self):
        self.vie=self.traine=None
        self.attente=0.
        self.choc=self.soin=0.

    def avancer(self,dt,vie):
        vie=borne(vie)
        if self.vie is None:
            self.vie=self.traine=vie
        if vie<self.vie-1e-6:
            self.attente=self.RETENUE
            self.choc=1.
        elif vie>self.vie+1e-6:self.soin=1.
        self.vie=vie
        self.choc=max(0.,self.choc-dt/.45)
        self.soin=max(0.,self.soin-dt/.9)
        self.attente=max(0.,self.attente-dt)
        if self.attente<=0.:self.traine-=self.VITESSE*dt
        self.traine=max(self.vie,self.traine)
        return self.vie,self.traine

    @property
    def alerte(self):
        """0 au-dessus de 30 % de vie, puis montée jusqu'à 1."""
        return borne((.30-(self.vie or 0.))/.18) if self.vie is not None and self.vie>0. else 0.


class Recharges:
    """Part de recharge restante et éclat au retour de la technique."""
    ECLAT=.55

    def __init__(self):
        self.fins={}
        self.durees={}
        self.eclats={}

    def lire(self,touche,fin,maintenant):
        if fin!=self.fins.get(touche):
            self.fins[touche]=fin
            self.durees[touche]=max(.1,fin-maintenant)
        reste=fin-maintenant
        if reste>0.:
            self.eclats[touche]=True
            return borne(reste/self.durees[touche]),0.
        if not self.eclats.get(touche):return 0.,0.
        eclat=1.+reste/self.ECLAT
        if eclat<=0.:self.eclats[touche]=False
        return 0.,borne(eclat)


class Fondu:
    """Apparition et disparition d'un groupe, avec un léger glissement."""
    def __init__(self,entree=.18,sortie=.30):
        self.entree,self.sortie=entree,sortie
        self.v=0.
        self.but=False

    def avancer(self,dt,visible=None):
        """Vrai tant que quelque chose bouge : la vue n'écrit rien pour un groupe au repos."""
        if visible is not None:self.but=visible
        avant=self.v
        self.v=borne(self.v+(dt/self.entree if self.but else -dt/self.sortie))
        return self.v!=avant

    def rappeler(self,depuis=.45):
        """Le contenu change alors que le groupe est déjà là : une reprise brève attire l'œil."""
        self.v=min(self.v,depuis)

    @property
    def doux(self):
        return self.v*self.v*(3.-2.*self.v)


# Plan du quai : centre et côté en mètres, est vers la droite et nord vers le haut.
PLAN=(-143.,0.,102.4)
PORTEE=23.


def plan_uv(x,y):
    cx,cy,cote=PLAN
    return (x-cx)/cote+.5,(cy-y)/cote+.5


def gisement(lacet):
    """Angle de la boussole à partir du lacet d'Unreal : 0 au nord, sens horaire."""
    return (lacet+90.)%360.


def repere(x,y,px,py,portee=PORTEE):
    """Place d'un point sur la mini-carte, dans un disque de rayon 1. Au bord s'il est trop loin."""
    dx,dy=(px-x)/portee,(y-py)/portee
    d=math.hypot(dx,dy)
    limite=.86
    if d>limite:dx,dy=dx*limite/d,dy*limite/d
    return dx,dy,d>limite


# Zones cliquables de l'écran des voies, en points de maquette (voir orea_maquette.py).
CARTES_Y=(-128.,-2.,120.)
CARTE=(28.,366.,57.)
BOUTON=(222.,-139.,-55.)


def zone_menu(x,y,largeur,hauteur):
    """Voie ou bouton sous la souris. Coordonnées logiques UMG, échelle de l'écran comprise."""
    e=echelle(largeur/UNITES)*UNITES
    if CARTE[0]<=x/e<=CARTE[1]:
        for cle,c in zip(VOIES,CARTES_Y):
            if abs((y-hauteur/2.)/e-c)<=CARTE[2]:return cle
    if abs((x-largeur/2.)/e)<=BOUTON[0] and BOUTON[1]<=(y-hauteur)/e<=BOUTON[2]:return 'valider'
    return None
