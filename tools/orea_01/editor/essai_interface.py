"""Oréa • contrôle de l'interface en jeu, puis coût de l'ancienne et de la nouvelle au même endroit.

Dans Unreal, L_Quai ouverte et hors jeu :
    import essai_interface;essai_interface.lancer()
Le parcours joue seul. Il lit ce que les widgets affichent vraiment, et non ce que la vue croit
avoir posé, puis écrit Saved/Automation/Interface-controles.json et Mesure-interface.json, les
captures dans Saved/Screenshots/interface/ et les relevés du moteur dans Saved/Profiling/CSV/.
"""
import json
from pathlib import Path
import time

import mesure_quai as mesure
import orea_hud as hud
import orea_maquette as mq
from orea_voies import VOIES

JEU,MENU='WBP_Exploration','WBP_ChoixVoie'
ETROIT=.70                        # un texte ne descend jamais sous cette part de sa taille
RUE=mesure.RUE


class Controle:
    def __init__(self):
        self.faits=[]
        self.couts={}
        self.etroits={}
        self.chrono=self.nouvelle=self.garde=None

    def exiger(self,ok,nom):
        if not ok:raise RuntimeError('Interface • '+nom)
        self.faits.append(nom)

    # Lecture ----------------------------------------------------------------------------------
    @staticmethod
    def planche(s,ecran):
        return s.ui.jeu if ecran==JEU else s.ui.menu.p

    def texte(self,s,ecran,nom):
        return str(self.planche(s,ecran).element(nom).get_text())

    def ouverts(self,s,u,ecran):
        """Groupes réellement à l'écran."""
        p=self.planche(s,ecran)
        return {g['nom'] for g in mq.ECRANS[ecran]['enfants']
                if p.element(g['nom']).get_visibility()==u.SlateVisibility.HIT_TEST_INVISIBLE}

    def groupes(self,s,u,ecran,attendus,permis=()):
        ici=self.ouverts(s,u,ecran)
        self.exiger(set(attendus)<=ici<={*attendus,*permis},f'{ecran} montre {sorted(attendus) or "rien"}, trouvé {sorted(ici)}')

    @staticmethod
    def cadre(s,u,planche,nom):
        """Coin haut gauche et coin bas droit affichés, en unités logiques de l'écran."""
        g=planche.element(nom).get_cached_geometry()
        t=u.SlateLibrary.get_local_size(g)
        a,b=(u.SlateLibrary.local_to_viewport(s.world,g,u.Vector2D(x=x,y=y))[1] for x,y in ((0.,0.),(t.x,t.y)))
        return a.x,a.y,b.x,b.y

    @staticmethod
    def ecran(s,u):
        e=u.WidgetLayoutLibrary.get_viewport_scale(s.world)
        v=u.WidgetLayoutLibrary.get_viewport_size(s.world)
        return v.x/e,v.y/e

    def serrer(self,s,u,ecran):
        """Chaque texte garde une taille lisible et chaque panneau tient dans l'écran."""
        p=self.planche(s,ecran)
        ici=self.ouverts(s,u,ecran)
        def visiter(n):
            for e in n.get('enfants',()):
                if n['type']=='ScaleBox' and e['type']=='TextBlock' and n.get('l') and e['nom'] in hud.pilotes()[ecran]:
                    large=p.element(e['nom']).get_desired_size().x/mq.UNITES
                    k=min(1.,n['l']/max(1.,large))
                    if k<.995:self.etroits[self.texte(s,ecran,e['nom'])]=round(k,2)
                    if k<ETROIT:self.exiger(False,f"{e['nom']} réduit à {k:.2f}")
                visiter(e)
        for g in mq.ECRANS[ecran]['enfants']:
            if g['nom'] in ici:visiter(g)
        l,h=self.ecran(s,u)
        for nom in ici&{'Gauche','Droite','Aide','AideVoies'}:
            x0,y0,x1,y1=self.cadre(s,u,p,nom)
            self.exiger(-1.<=x0 and -1.<=y0 and x1<=l+1. and y1<=h+1.,f'{nom} entier dans l’écran')

    # Coût sur le processeur ---------------------------------------------------------------------
    def chronometrer(self,nom):
        """Durée de l'interface à chaque image, textes du jeu compris, en microsecondes."""
        def debut(s,u):
            durees,image=[],[0.]
            def suivre(f,fin):
                def g(*a):
                    t=time.perf_counter()
                    f(*a)
                    image[0]+=(time.perf_counter()-t)*1e6
                    if fin:
                        durees.append(image[0])
                        image[0]=0.
                return g
            s.ui.render,s.ui.vivre=suivre(s.ui.render,False),suivre(s.ui.vivre,True)
            self.chrono=durees
        def fin(s,u):
            for a in ('render','vivre'):s.ui.__dict__.pop(a,None)
            d=sorted(self.chrono)
            self.couts[nom]=dict(images=len(d),moyenne_us=round(sum(d)/len(d),1),mediane_us=round(d[len(d)//2],1),
                                 p99_us=round(d[int(.99*(len(d)-1))],1))
        return ('faire',debut),('attendre',4.),('faire',fin)


def parcours(c):
    COMPLET=('Joueur','Ville','Boussole','Techniques','Contexte')
    F=lambda f:('faire',f)
    A=lambda t:('attendre',t)
    valeur=lambda s,nom,cle:c.planche(s,JEU).valeurs[nom,cle]

    def ouverture(s,u):
        c.exiger(type(s.ui).__name__=='Vue','nouvelle interface ouverte, sans repli')
        c.groupes(s,u,MENU,('Titre','Cartes','Panneau','Entrer','AideVoies'))
        c.groupes(s,u,JEU,())
        c.exiger([c.texte(s,MENU,f'Carte{i}Nom') for i in range(3)]==[k+' —' for k in VOIES],'trois cartes à leur nom')
        voie('Kwang')(s,u)
        # La souris doit viser ce que l'œil voit : on part du portrait et des mots affichés.
        l,h=c.ecran(s,u)
        p=c.planche(s,MENU)
        def dessous(nom):
            x0,y0,x1,y1=c.cadre(s,u,p,nom)
            return hud.zone_menu((x0+x1)/2.,(y0+y1)/2.,l,h)
        for i,k in enumerate(VOIES):
            c.exiger({dessous(f'Carte{i}{x}') for x in ('Portrait','Nom','Classe')}=={k},'souris sur la carte '+k)
        c.exiger(dessous('EntrerMot')=='valider' and dessous('PanneauNom') is None,'souris sur « Entrer dans Oréa »')

    def voie(nom):
        def f(s,u):
            c.exiger(c.texte(s,MENU,'PanneauNom')==nom,'panneau de '+nom)
            c.exiger(c.planche(s,MENU).element('PanneauCorps').get_render_opacity()>.98,'panneau entier après le fondu')
            c.serrer(s,u,MENU)
        return F(f)

    def exploration(s,u):
        c.groupes(s,u,MENU,())
        c.groupes(s,u,JEU,COMPLET,('Avis',))
        c.exiger(c.texte(s,JEU,'VilleOr').endswith(' or') and [c.texte(s,JEU,f'Tech{x}Touche') for x in 'XL']==['X','L'],
                 'or et touches écrits')
        c.exiger(valeur(s,'BoussoleCarte','Repere')[2]==0.,'mini-carte sans piste')
        x,y=hud.plan_uv(RUE[0],RUE[1])
        c.exiger(max(abs(a-b) for a,b in zip(valeur(s,'BoussoleCarte','Centre'),(x,y)))<.002,'mini-carte centrée sur le joueur')
        c.serrer(s,u,JEU)

    def blesser(s,u):
        s.pawn.apply_damage(8.,s.pawn,s.pawn.get_actor_location(),u.Vector(0,0,0))

    def blesse(s,u):
        c.exiger(valeur(s,'JoueurVie','Vie')<.25<.9<valeur(s,'JoueurVie','Traine'),'la perte de vie reste visible un instant')
        c.exiger(valeur(s,'JoueurVie','Alerte')>.4 and '2 / 10 PV' in c.texte(s,JEU,'JoueurNom'),'alerte à 2 points de vie')

    def recharge(s,u):
        c.garde=valeur(s,'TechXIcone','Recharge')
        c.exiger(.9<c.garde<1. and valeur(s,'JoueurVie','Soin')>0.,'soin visible et recharge lancée')

    def recharge_suite(s,u):
        c.exiger(valeur(s,'TechXIcone','Recharge')<c.garde-.05,'la recharge avance')

    def piste(s,u):
        c.exiger(valeur(s,'BoussoleCarte','Repere')[2]>0. and 'Avis' in c.ouverts(s,u,JEU),'piste sur la mini-carte et en haut de l’écran')

    def ecran(*groupes,permis=()):
        def f(s,u):
            c.groupes(s,u,JEU,groupes,permis)
            c.serrer(s,u,JEU)
        return F(f)

    def plaque(attendu,nom='CtxTitre'):
        def f(s,u):
            c.exiger(attendu in c.texte(s,JEU,nom) and 'Contexte' in c.ouverts(s,u,JEU),'plaque « '+attendu+' »')
            c.serrer(s,u,JEU)
        return F(f)

    def montrer(oui):
        def f(s,u):
            for p in (s.ui.jeu,s.ui.menu.p):p.racine.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE if oui else u.SlateVisibility.COLLAPSED)
        return f

    def ancienne(s,u):
        montrer(False)(s,u)
        c.nouvelle=s.ui
        s.secourir()
        c.exiger(type(s.ui).__name__=='Interface','interface de secours prête')

    def retour(s,u):
        s.ui.clear()
        s.ui=c.nouvelle
        montrer(True)(s,u)

    def fin(s,u):
        c.exiger(type(s.ui).__name__=='Vue','interface encore debout à la fin')

    M,N=mesure.MIDI,mesure.NUIT
    capture=lambda nom:('capture',nom)
    T=lambda k:('touche',k)
    return (
        A(4.),F(ouverture),capture('01-voie-kwang'),
        T('Right'),A(1.2),voie('Yin'),capture('02-voie-yin'),
        T('Right'),A(1.2),voie('Voyageur'),capture('03-voie-voyageur'),
        T('Right'),A(.8),T('Enter'),A(1.2),
        ('placer',*RUE),('temps',M,0.),A(4.),F(exploration),capture('04-rue-jour'),
        ('mesure','nouvelle'),*c.chronometrer('nouvelle'),
        F(montrer(False)),A(.6),('mesure','sans'),F(montrer(True)),A(.4),
        F(ancienne),A(1.),('mesure','ancienne'),*c.chronometrer('ancienne'),capture('04b-ancienne-interface'),F(retour),A(.6),
        F(blesser),A(.25),F(blesse),capture('07a-coup-recu'),A(1.),
        T('X'),A(.4),F(recharge),capture('07-technique-x'),A(1.4),F(recharge_suite),
        ('placer',-140.42,5.25,-90,0),A(1.3),plaque('Kaël'),capture('08-garde'),
        T('E'),A(.8),plaque('Kaël'),capture('09-dialogue'),
        T('F'),A(2.),('placer',*RUE),A(1.6),F(piste),capture('10-piste'),
        ('placer',-144.23,2.18,180,0),A(1.3),capture('11-butin'),T('E'),A(.6),capture('12-butin-pris'),
        ('placer',-139.05,11,0,0),A(1.3),plaque('Banque'),capture('13-banque'),
        ('placer',-153.70,10.18,-90,0),A(1.3),capture('14-maison'),
        F(lambda s,u:s.game.data['sac'].update({'or':500})),T('E'),A(.6),T('E'),A(1.2),
        ('placer',-153.7,12.55,-90,0),A(1.6),T('M'),A(1.6),ecran('Gauche','Droite','Aide',permis=('Avis',)),capture('14b-atelier'),T('M'),A(1.2),
        ('placer',*RUE),A(1.4),
        T('I'),A(.8),ecran('Joueur','Ville','Boussole','Contexte','Gauche','Droite',permis=('Avis',)),capture('15-inventaire'),T('I'),A(.7),
        T('C'),A(1.2),ecran('Aide','Avis'),capture('16-portrait'),T('C'),A(1.),
        T('O'),A(1.6),ecran('Gauche','Droite','Aide'),capture('17-reliques'),T('O'),A(1.),
        T('H'),A(.8),ecran(),T('H'),A(.8),
        ('temps',N,0.),A(4.),capture('18-rue-nuit'),F(fin),
    )


def lancer(suite=None):
    import unreal as u
    c=Controle()
    f=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()))/'Automation'/'Interface-controles.json'
    def ecrire():
        f.write_text(json.dumps(dict(controles=c.faits,cout=c.couts,textes_resserres=c.etroits),ensure_ascii=False,indent=1),encoding='utf-8')
        if suite:suite()
    mesure.lancer('interface',parcours(c),ecrire)
