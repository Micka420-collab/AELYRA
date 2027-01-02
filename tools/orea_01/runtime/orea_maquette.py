"""Oréa • maquette de l'interface : une seule description pour trois usages.

    editor/interface_unreal.py   en fait de vrais Widget Blueprints ;
    interface/apercu.py          la dessine hors d'Unreal, pour la comparer aux images de référence ;
    tests4/                      y contrôle les noms, les textures et la place des textes.

Mesures en points, sur une planche de 1536 × 864. Une unité UMG vaut 0,8 point : l'écran logique
fait 1080 unités de haut. Chaque groupe s'accroche à un bord : un écran plus large écarte les
groupes sans les étirer. Les types portent le nom des classes UMG et tout se convertit en JSON.
"""
LARGEUR,HAUTEUR=1536.,864.
UNITES=1.25                       # points vers unités UMG
POLICE=.9375                      # points vers taille de police UMG, exprimée à 72 points par pouce

# Couleurs sRGB relevées sur les images de référence.
OR='F5DCAE'
IVOIRE='F3EDDF'
CLAIR='FEF3D3'
BRUME='DEE7EB'
JADE='67D8C4'
ENCRE='1C0A02'
LAITON='C9A063'
OMBRE=(0.,.9,.62)                 # décalage x et y en points, opacité

GAUCHE,CENTRE,DROITE='gauche','centre','droite'


def noeud(genre,nom,**p):
    return {'type':genre,'nom':nom,**{k:v for k,v in p.items() if v is not None}}


def image(nom,texture,x=None,y=None,l=None,h=None,**p):
    return noeud('Image',nom,texture=texture,x=x,y=y,l=l,h=h,**p)


def matiere(nom,materiau,x,y,l,h,**p):
    return noeud('Image',nom,materiau=materiau,x=x,y=y,l=l,h=h,**p)


def texte(nom,corps,couleur=IVOIRE,police='corps',contenu='',**p):
    return noeud('TextBlock',nom,corps=corps,couleur=couleur,police=police,contenu=contenu,**p)


def ligne(nom,x,y,l,h,corps,couleur=IVOIRE,police='corps',aligne=GAUCHE,contenu='',**p):
    """Une ligne posée au point (x, y), au milieu de sa hauteur. Trop longue, elle rétrécit."""
    gauche={GAUCHE:x,CENTRE:x-l/2.,DROITE:x-l}[aligne]
    return noeud('ScaleBox',nom+'Place',x=gauche,y=y-h/2.,l=l,h=h,
                 enfants=[texte(nom,corps,couleur,police,contenu,halign=aligne,valign=CENTRE,aligne=aligne,**p)])


def canevas(nom,x,y,l,h,enfants,**p):
    """Sous-groupe : ses enfants gardent les coordonnées de la planche."""
    return noeud('CanvasPanel',nom,x=x,y=y,l=l,h=h,enfants=enfants,**p)


def groupe(nom,ancre,cadre,enfants,**p):
    """Groupe accroché à un bord. Le cadre est donné sur la planche, l'ancre en fraction d'écran.

    « glisse » donne la direction d'où il entre, en points.
    """
    x,y,l,h=cadre
    return noeud('CanvasPanel',nom,ancre=list(ancre),x=x-ancre[0]*LARGEUR,y=y-ancre[1]*HAUTEUR,l=l,h=h,
                 origine=[x,y],enfants=enfants,**p)


def bulle(nom,ancre,pivot,x,y,contenu,**p):
    """Groupe à taille libre : son contenu fixe sa largeur et sa hauteur."""
    return noeud('CanvasPanel' if contenu['type']=='CanvasPanel' else 'Overlay',nom,ancre=list(ancre),pivot=list(pivot),
                 x=x-ancre[0]*LARGEUR,y=y-ancre[1]*HAUTEUR,auto=True,enfants=[contenu],**p)


def touche(nom,corps=15.,cote=27.,**p):
    """Cabochon d'une touche. Un nom long l'élargit sans déformer ses coins."""
    return noeud('Border',nom+'Fond',**{'texture':'Touche','decoupe':[.34,.34,.34,.34],'taille':[32.,32.],'marge':[7.,0.,7.,1.],
                 'mini':[cote+3.,cote],'enfants':[texte(nom,corps,CLAIR,'gras',halign=CENTRE,valign=CENTRE,aligne=CENTRE,ombre=False)],**p})


def commandes(nom,nombre,corps=16.5,ecart=17.,**p):
    """Rang de touches suivies de leur action : TouchesA_0, TouchesA_0Mot, TouchesA_1…"""
    enfants=[]
    for i in range(nombre):
        enfants.append(noeud('HorizontalBox',f'{nom}_{i}Bloc',retrait=[ecart if i else 0.,0.,0.,0.],valign=CENTRE,enfants=[
            touche(f'{nom}_{i}',valign=CENTRE),
            texte(f'{nom}_{i}Mot',corps,IVOIRE,retrait=[8.,0.,0.,0.],valign=CENTRE)]))
    return noeud('HorizontalBox',nom,enfants=enfants,**p)


RANGEES=14


def panneau(nom,ancre,pivot,x,y,glisse):
    """Panneau latéral : en-tête, filet, texte libre, puis des rangées fixes."""
    rangees=[]
    for i in range(RANGEES):
        r=f'{nom}_{i:02d}'
        rangees.append(noeud('SizeBox',r+'Place',haut=27.,enfants=[noeud('HorizontalBox',r+'Rang',enfants=[
            touche(r+'Touche',14.,23.,valign=CENTRE,retrait=[0.,0.,8.,0.]),
            texte(r+'Puce',19.,OR,'gras','›',valign=CENTRE,retrait=[2.,-2.,9.,0.]),
            texte(r,16.5,IVOIRE,valign=CENTRE,remplir=1.,abrege=True),
            touche(r+'Touche2',14.,23.,valign=CENTRE,retrait=[8.,0.,8.,0.]),
            texte(r+'Fin',16.5,BRUME,valign=CENTRE,aligne=DROITE)])]))
    corps=noeud('VerticalBox',nom+'Pile',enfants=[
        noeud('HorizontalBox',nom+'Tete',enfants=[
            image(nom+'Icone','ICO_Sac',l=30.,h=30.,valign=CENTRE,retrait=[0.,0.,10.,0.]),
            noeud('ScaleBox',nom+'TitrePlace',valign=CENTRE,remplir=1.,enfants=[
                texte(nom+'Titre',24.,OR,'gras',halign=GAUCHE,valign=CENTRE)])]),
        texte(nom+'Detail',16.,BRUME,'italique',retrait=[0.,-2.,0.,0.]),
        image(nom+'Filet','Filet',l=290.,h=9.,halign=CENTRE,retrait=[0.,5.,0.,7.],teinte=[1.,1.,1.,.8]),
        texte(nom+'Texte',17.5,IVOIRE,largeur=290.,retrait=[0.,2.,0.,10.]),
        *rangees])
    cadre=noeud('Border',nom+'Cadre',texture='Cadre',decoupe=[.25,.25,.25,.25],taille=[128.,128.],marge=[26.,22.,26.,20.],
                enfants=[noeud('SizeBox',nom+'Largeur',large=290.,enfants=[corps])])
    return bulle(nom,ancre,pivot,x,y,cadre,glisse=glisse)


# ---------------------------------------------------------------------------------------------
# HUD d'exploration
# ---------------------------------------------------------------------------------------------
def _technique(nom,x,decal):
    """Médaillon, touche et nom d'une technique, autour de l'axe (768, 791)."""
    cx,cy=768.+x,785.
    return (matiere(nom+'Icone','Medaillon',cx-29.4,cy-29.4,58.8,58.8,image='Sort_Yin_'+nom[-1]),
            [touche(nom+'Touche',14.,25.,x=768.+decal,y=757.,auto=True),
             ligne(nom+'Nom',768.+decal,793.5,122.,25.,18.,CLAIR)])


X,L=_technique('TechX',-164.,-125.),_technique('TechL',46.,85.)
EXPLORATION=noeud('CanvasPanel','Exploration',enfants=[
    groupe('Joueur',(0.,0.),(0.,0.,440.,220.),glisse=[-16.,0.],enfants=[
        matiere('JoueurPortrait','Medaillon',27.8,22.8,82.4,82.4),
        matiere('JoueurVie','Vie',119.,74.,240.,15.),
        image('JoueurCadre','Joueur',6.,4.,427.,213.5),
        ligne('JoueurNom',137.,53.,168.,30.,22.,CLAIR)]),
    groupe('Ville',(1.,0.),(950.,0.,427.,214.),glisse=[0.,-14.],enfants=[
        image('VilleCadre','Ville',950.,0.,427.,213.5),
        ligne('VilleNom',1028.,57.5,72.,30.,20.5,'FEEDBD','titre'),
        noeud('ScaleBox','VilleBandePlace',x=1134.,y=42.,l=208.,h=31.,enfants=[
            noeud('HorizontalBox','VilleBande',halign=CENTRE,valign=CENTRE,enfants=[
                image('VilleOrIcone','ICO_Pieces',l=25.,h=25.,valign=CENTRE),
                texte('VilleOr',18.5,'FAF4DE',valign=CENTRE,retrait=[6.,0.,0.,0.]),
                noeud('Border','VilleTrait',teinte=[.72,.60,.38,.55],mini=[1.2,17.],valign=CENTRE,retrait=[13.,0.,12.,0.]),
                image('VilleMaisonIcone','ICO_Maison',l=25.,h=25.,valign=CENTRE),
                texte('VilleMaison',18.5,'FAF4DE',valign=CENTRE,retrait=[6.,0.,0.,0.])])])]),
    groupe('Boussole',(1.,0.),(1356.7,0.,180.,190.),glisse=[16.,0.],enfants=[
        matiere('BoussoleCarte','Carte',1446.7-69.,92.7-69.,138.,138.),
        image('BoussoleCadre','Boussole',1356.7,2.7,180.,180.),
        *[ligne('Boussole'+c,x,y,24.,24.,15.5,CLAIR,'gras',CENTRE,c,ombre=False)
          for c,x,y in (('N',1446.7,20.2),('E',1518.7,92.2),('S',1446.7,164.2),('O',1374.7,92.2))]]),
    # Slate compte deux fois l'écart entre les marges d'un enfant centré : ici il remplit la plaque. Il découpe
    # aussi en pixels de la texture : coupée au milieu, la plaque garde sa forme.
    bulle('Avis',(.5,0.),(.5,0.),768.,24.,glisse=[0.,-12.],contenu=noeud('Border','AvisCadre',texture='Avis',decoupe=[.42,.5,.42,.5],taille=[372.,93.],
        mini=[330.,93.],marge=[84.,13.,84.,45.],enfants=[
            noeud('ScaleBox','AvisPlace',halign=CENTRE,enfants=[
                noeud('HorizontalBox','AvisRang',enfants=[
                    touche('AvisTouche',14.,24.,valign=CENTRE,retrait=[0.,0.,8.,0.]),
                    image('AvisIcone','ICO_Souffle',l=37.,h=37.,valign=CENTRE,retrait=[0.,-4.,9.,-4.]),
                    texte('AvisTexte',21.,'F4FAFA','italique',valign=CENTRE)])])])),
    groupe('Techniques',(.5,1.),(512.,739.,512.,128.),glisse=[0.,16.],enfants=[
        X[0],L[0],
        image('TechCadre','Techniques',512.,739.,512.,128.),
        *X[1],*L[1],
        noeud('ScaleBox','TechVoiesPlace',x=706.,y=821.,l=124.,h=27.,enfants=[
            noeud('HorizontalBox','TechVoies',halign=CENTRE,valign=CENTRE,enfants=[
                touche('TechK',13.5,22.,valign=CENTRE),
                texte('TechKMot',16.5,CLAIR,valign=CENTRE,retrait=[8.,0.,0.,0.])])])]),
    groupe('Contexte',(1.,1.),(1031.,680.,505.,246.),glisse=[14.,8.],enfants=[
        image('CtxCadre','Contexte',1031.,680.,492.,246.),
        image('CtxIcone','ICO_Rose',1144.-22.,731.5-22.,44.,44.),
        ligne('CtxTitre',1197.,734.,284.,34.,25.5,'FCE7B7','gras'),
        texte('CtxTitreLong',19.5,'FCE7B7','gras',x=1197.,y=716.,l=284.,h=58.,largeur=284.),
        ligne('CtxSous',1197.,759.,284.,26.,18.5,BRUME,'italique'),
        image('CtxFilet','Filet',1100.,773.5,352.,11.),
        noeud('ScaleBox','CtxRangsPlace',x=1080.,y=786.,l=408.,h=48.,enfants=[
            noeud('VerticalBox','CtxRangs',halign=CENTRE,valign=CENTRE,enfants=[
                commandes('CtxA',4,halign=CENTRE),
                commandes('CtxB',4,halign=CENTRE,retrait=[0.,5.,0.,0.])])]),
        texte('CtxTexte',17.5,IVOIRE,x=1086.,y=783.,l=404.,h=52.,largeur=404.),
        noeud('ScaleBox','CtxSuitePlace',x=1352.,y=722.,l=130.,h=27.,enfants=[
            commandes('CtxC',1,halign=DROITE,valign=CENTRE)])]),
    panneau('Gauche',(0.,.5),(0.,.5),30.,430.,[-20.,0.]),
    panneau('Droite',(1.,.5),(1.,.5),1506.,430.,[20.,0.]),
    bulle('Aide',(.5,1.),(.5,1.),768.,838.,glisse=[0.,16.],contenu=noeud('Border','AideCadre',texture='Cadre',decoupe=[.25,.25,.25,.25],taille=[96.,96.],
        marge=[28.,14.,28.,14.],enfants=[noeud('VerticalBox','AidePile',enfants=[
            commandes('AideA',4,halign=CENTRE),
            commandes('AideB',5,halign=CENTRE,retrait=[0.,7.,0.,0.])])])),
])


# ---------------------------------------------------------------------------------------------
# Choix de la voie
# ---------------------------------------------------------------------------------------------
CARTES_Y=(304.,430.,552.)


def _carte(i,y):
    n=f'Carte{i}'
    return canevas(n,0.,y-92.,380.,184.,[
        matiere(n+'Portrait','Medaillon',107.3-43.4,y-43.4,86.8,86.8),
        image(n+'Fond','Carte',4.,y-68.625,366.,183.),
        image(n+'Choisie','CarteChoisie',4.,y-68.625,366.,183.),
        ligne(n+'Nom',171.,y-9.,172.,36.,25.5,'FDEEC7','gras'),
        ligne(n+'Classe',171.,y+18.5,150.,24.,17.,IVOIRE)],pivote=True)


def _sort(slot,y):
    n='Voie'+slot
    return [image(n+'Icone','Sort_Kwang_'+slot,1224.5-33.,y-33.,66.,66.),
            image(n+'Cadre','CadreTechnique',1224.5-39.,y-39.,78.,78.),
            noeud('CanvasPanel',n+'Cap',x=1177.,y=y+12.,l=32.,h=32.,enfants=[
                touche(n+'Touche',17.,31.,x=1177.,y=y+12.,auto=True)]),
            ligne(n+'Nom',1276.,y-17.,206.,30.,21.,CLAIR,'gras'),
            ligne(n+'Effet',1276.,y+16.,206.,26.,17.5,IVOIRE)]


def _aide_voies():
    """Aide en une ligne : la touche en gras, son action à la suite, un point entre deux."""
    enfants=[image('VoiesPointeG','Pointe',l=56.,h=14.,valign=CENTRE,retrait=[0.,0.,20.,0.])]
    for i,(cle,mot) in enumerate((('Q / D','Tourner'),('Molette','Zoom'),('K','Voies sur le quai'))):
        if i:enfants.append(texte(f'VoiesPoint{i}',18.,LAITON,contenu='·',retrait=[14.,0.,14.,0.],valign=CENTRE))
        enfants+=[texte(f'VoiesAide{i}',18.,CLAIR,'gras',cle,valign=CENTRE),
                  texte(f'VoiesAide{i}Mot',18.,IVOIRE,contenu=mot,valign=CENTRE,retrait=[7.,0.,0.,0.])]
    enfants.append(image('VoiesPointeD','Pointe',l=56.,h=14.,valign=CENTRE,retrait=[20.,0.,0.,0.],miroir=True))
    return noeud('HorizontalBox','VoiesAide',enfants=enfants)


VOIES=noeud('CanvasPanel','ChoixVoie',enfants=[
    groupe('Titre',(.5,0.),(498.,0.,540.,272.),glisse=[0.,-18.],enfants=[
        image('TitreCadre','Titre',498.,2.,540.,270.),
        ligne('TitreMot',768.,126.5,170.,32.,22.5,'FFF5DA','italique',CENTRE,'Choix de la voie')]),
    groupe('Cartes',(0.,.5),(0.,200.,380.,460.),glisse=[-26.,0.],enfants=[_carte(i,y) for i,y in enumerate(CARTES_Y)]),
    groupe('Panneau',(1.,.5),(1098.,100.,438.,570.),glisse=[26.,0.],enfants=[
        image('PanneauCadre','Panneau',1098.,100.,568.,568.),
        canevas('PanneauCorps',1098.,100.,438.,570.,[
            image('PanneauEmbleme','EmblemeVoie',1202.-34.,256.5-34.,68.,68.),
            ligne('PanneauNom',1254.,247.,222.,62.,43.,'F7DFB6','gras'),
            ligne('PanneauStyle',1254.,291.5,222.,30.,20.5,IVOIRE),
            image('PanneauFilet','Filet',1314.-148.,329.-5.,296.,10.),
            *_sort('X',389.),
            image('PanneauTrait','Filet',1314.-140.,444.-3.,280.,6.,teinte=[1.,1.,1.,.42]),
            *_sort('L',495.)],pivote=True)]),
    groupe('Entrer',(.5,1.),(538.,688.,460.,230.),glisse=[0.,18.],enfants=[
        image('EntrerFond','Bouton',538.,688.,460.,230.),
        ligne('EntrerMot',768.,765.,300.,50.,36.,ENCRE,'gras',CENTRE,'Entrer dans Oréa',ombre=False)]),
    bulle('AideVoies',(.5,1.),(.5,.5),768.,833.,_aide_voies(),glisse=[0.,14.]),
])

ECRANS={'WBP_Exploration':EXPLORATION,'WBP_ChoixVoie':VOIES}


def place(n,parent):
    """Coin haut gauche dans le parent, en points. L'ancre d'un groupe s'ajoute à part."""
    x,y=n.get('x') or 0.,n.get('y') or 0.
    if 'ancre' in n:return x,y
    ox,oy=parent.get('origine') or (parent.get('x') or 0.,parent.get('y') or 0.)
    return x-ox,y-oy


def echelle(largeur):
    """Un écran plus étroit que 16/9 réduit les groupes sur leur ancre au lieu de les superposer."""
    return min(1.,largeur/LARGEUR)


def parcourir(n,parent=None):
    """Chaque élément avec son parent, dans l'ordre du dessin."""
    yield n,parent
    for e in n.get('enfants',()):yield from parcourir(e,n)


def lineaire(hexa,alpha=1.):
    """Couleur sRGB en hexadécimal vers les composantes linéaires d'Unreal."""
    def canal(v):
        v/=255.
        return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
    return tuple(round(canal(int(hexa[i:i+2],16)),6) for i in (0,2,4))+(alpha,)


if __name__=='__main__':
    import json
    print(json.dumps(ECRANS,ensure_ascii=False,indent=1))
