"""Oréa • interface du jeu : pose dans les Widget Blueprints ce que orea_hud a composé.

    /Game/Orea/Interface/WBP_Exploration   HUD, inventaire, atelier, reliques et portrait
    /Game/Orea/Interface/WBP_ChoixVoie     menu des voies

La vue garde la dernière valeur de chaque élément et n'écrit que les différences : au repos, aucun
texte n'est mesuré et aucun cadre n'est redessiné. La vie, les recharges et la carte passent par des
paramètres de matière, donc par la carte graphique.
"""
import math
import time
import unreal as u
import orea_hud as hud
import orea_maquette as mq
from orea_voies import VOIES

DOSSIER='/Game/Orea/Interface/'
RELIQUES='/Game/Orea/Icones/ICO_'
VISIBLE=u.SlateVisibility.HIT_TEST_INVISIBLE
REPLIE=u.SlateVisibility.COLLAPSED
CACHE=u.SlateVisibility.HIDDEN
ABSENT=object()
PILOTES=hud.pilotes()


def point(x,y):
    return u.Vector2D(x=x,y=y)


class Planche:
    """Une instance de Widget Blueprint. Elle retrouve ses éléments par leur nom."""
    textures={}

    def __init__(self,pc,nom,ordre):
        arbre=mq.ECRANS[nom]
        self.vp=u.get_engine_subsystem(u.GameViewportSubsystem)
        self.fiches={n['nom']:n for n,_ in mq.parcourir(arbre)}
        self.elements={}
        self.valeurs={}
        self.matieres={}
        self.groupes={}
        self.taille=1.
        self.racine=None
        classe=u.load_class(None,f'{DOSSIER}{nom}.{nom}_C')
        if not classe:raise RuntimeError('Interface absente : '+nom)
        self.racine=u.new_object(classe,outer=pc)
        fente=u.GameViewportWidgetSlot()
        fente.set_editor_property('anchors',u.Anchors(minimum=point(0.,0.),maximum=point(1.,1.)))
        fente.set_editor_property('offsets',u.Margin(left=0.,top=0.,right=0.,bottom=0.))
        fente.set_editor_property('z_order',ordre)
        fente.set_editor_property('auto_remove_on_world_removed',True)
        if not self.vp.add_widget(self.racine,fente):raise RuntimeError('Interface refusée : '+nom)
        try:
            # Tout est retrouvé dès l'ouverture : un élément manquant se voit ici, pas en pleine partie.
            for n in PILOTES[nom]:self.element(n)
            self.racine.set_visibility(VISIBLE)
            for g in arbre['enfants']:
                w=self.element(g['nom'])
                w.set_render_transform_pivot(point(*g.get('pivot',(0.,0.))))
                w.set_visibility(REPLIE)
                self.groupes[g['nom']]=hud.Fondu(.22,.26)
        except Exception:
            self.fermer()
            raise

    def element(self,nom):
        w=self.elements.get(nom)
        if w is None:
            w=self.racine.get_editor_property(nom)
            if w is None:raise RuntimeError('Élément absent : '+nom)
            self.elements[nom]=w
        return w

    def fermer(self):
        if self.racine and u.SystemLibrary.is_valid(self.racine) and self.vp.is_widget_added(self.racine):
            self.vp.remove_widget(self.racine)
        self.racine=None
        self.elements.clear()
        self.matieres.clear()

    # Valeurs ----------------------------------------------------------------------------------
    def poser(self,etat):
        """N'écrit que ce qui diffère. L'affichage d'un groupe passe par son fondu."""
        for cle,v in etat.items():
            if self.valeurs.get(cle,ABSENT)==v:continue
            self.valeurs[cle]=v
            nom,quoi=cle
            if nom in self.groupes:self.groupes[nom].but=v
            else:getattr(self,'_'+quoi)(nom,self.element(nom),v)

    def _visible(self,nom,w,v):
        w.set_visibility(CACHE if v=='place' else VISIBLE if v else REPLIE)

    def _texte(self,nom,w,v):
        w.set_text(v)

    def _couleur(self,nom,w,v):
        w.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(*mq.lineaire(v))))

    def _teinte(self,nom,w,v):
        w.set_color_and_opacity(u.LinearColor(*v[:3],1.))

    def _image(self,nom,w,v):
        t=self.texture(v)
        if self.fiches[nom].get('materiau'):
            if t:self.matiere(nom).set_texture_parameter_value('Image',t)
        else:
            if t:w.set_brush_from_texture(t,False)
            w.set_visibility(VISIBLE if t else REPLIE)

    def texture(self,nom):
        """Texture de l'interface, ou icône d'objet si le nom est un chemin complet."""
        if nom not in self.textures:
            t=self.textures[nom]=u.load_asset(nom if nom[0]=='/' else f'{DOSSIER}Textures/T_UI_{nom}')
            if not t:u.log_warning('OREA image absente '+nom)
        return self.textures[nom]

    # Matières ---------------------------------------------------------------------------------
    def matiere(self,nom):
        m=self.matieres.get(nom)
        if m is None:m=self.matieres[nom]=self.element(nom).get_dynamic_material()
        return m

    def regler(self,nom,cle,v,pas=.002):
        """Paramètre continu. Les bornes 0 et 1 sont toujours atteintes exactement."""
        avant=self.valeurs.get((nom,cle))
        if avant==v or avant is not None and abs(avant-v)<pas and v not in (0.,1.):return
        self.valeurs[nom,cle]=v
        self.matiere(nom).set_scalar_parameter_value(cle,v)

    def pointer(self,nom,cle,v,pas=.0004):
        avant=self.valeurs.get((nom,cle))
        if avant and max(abs(a-b) for a,b in zip(avant,v))<pas:return
        self.valeurs[nom,cle]=v
        self.matiere(nom).set_vector_parameter_value(cle,u.LinearColor(*v))

    # Mouvements -------------------------------------------------------------------------------
    def dimensionner(self,largeur):
        """Largeur de l'écran en points : un écran étroit réduit les groupes sur leur ancre."""
        e=mq.echelle(largeur)
        if e==self.taille:return
        self.taille=e
        for nom,f in self.groupes.items():
            self.element(nom).set_render_scale(point(e,e))
            if f.v>0.:self.placer(nom,f)

    def placer(self,nom,f):
        g=self.fiches[nom]
        e,q=self.taille,1.-f.doux
        dx,dy=g.get('glisse',(0.,0.))
        self.element(nom).set_render_translation(point(((e-1.)*g['x']+e*q*dx)*mq.UNITES,((e-1.)*g['y']+e*q*dy)*mq.UNITES))

    def animer(self,dt):
        for nom,f in self.groupes.items():
            avant=f.v
            if not f.avancer(dt):continue
            w=self.element(nom)
            if f.v<=0.:
                w.set_visibility(REPLIE)
                continue
            if avant<=0.:w.set_visibility(VISIBLE)
            w.set_render_opacity(f.doux)
            self.placer(nom,f)

    @property
    def vide(self):
        return not any(f.v or f.but for f in self.groupes.values())


class Menu:
    """Écran des voies : trois cartes, le panneau de la voie choisie et l'entrée dans Oréa."""
    ANNONCE=2.6

    def __init__(self,pc):
        self.p=Planche(pc,'WBP_ChoixVoie',72)
        self.cartes={k:[0.,0.] for k in VOIES}
        self.corps=hud.Fondu(.28,.01)
        self.entrer=0.
        self.choix=None
        self.vise=None
        self.annonce=0.
        self.temps=0.
        for i,k in enumerate(VOIES):
            self.p.element(f'Carte{i}Choisie').set_render_opacity(0.)
            self.p.regler(f'Carte{i}Portrait','Gris',1.)

    def choisir(self,cle):
        if cle!=self.choix:
            self.corps.v,self.corps.but=0.,True
            self.p.regler(f'Carte{list(VOIES).index(cle)}Portrait','Eclat',1.)
        self.choix=cle
        self.annonce=0.
        self.p.poser(hud.etat_voies(cle))

    def survoler(self,cible):
        self.vise=cible

    def annoncer(self,texte):
        """Un refus s'écrit sur le bouton, puis l'invitation revient."""
        self.annonce=self.ANNONCE
        self.p.poser({('EntrerMot','texte'):texte})

    def avancer(self,dt,ouvert):
        p=self.p
        for f in p.groupes.values():f.but=ouvert
        if p.vide:return
        p.animer(dt)
        self.temps+=dt
        if self.annonce>0.:
            self.annonce-=dt
            if self.annonce<=0.:p.poser({('EntrerMot','texte'):'Entrer dans Oréa'})
        for i,(k,etat) in enumerate(self.cartes.items()):
            but=(float(k==self.choix),float(k==self.vise))
            if max(abs(a-b) for a,b in zip(etat,but))>.002:
                etat[:]=[hud.approche(a,b,dt,12.) for a,b in zip(etat,but)]
                c,s=(b if abs(a-b)<=.002 else a for a,b in zip(etat,but))
                n=f'Carte{i}'
                p.element(n).set_render_translation(point((8.*c+5.*s)*mq.UNITES,0.))
                p.element(n+'Choisie').set_render_opacity(c)
                p.element(n+'Fond').set_render_opacity(min(1.,2.5*(1.-c)))
                p.regler(n+'Portrait','Gris',(1.-c)*(1.-.75*s))
            eclat=p.valeurs.get((f'Carte{i}Portrait','Eclat'),0.)
            if eclat>0.:p.regler(f'Carte{i}Portrait','Eclat',max(0.,eclat-dt/.55))
        if self.corps.avancer(dt):
            w=p.element('PanneauCorps')
            w.set_render_opacity(self.corps.doux)
            w.set_render_translation(point((1.-self.corps.doux)*14.*mq.UNITES,0.))
        but=float(self.vise=='valider')
        if abs(but-self.entrer)>.002:
            self.entrer=hud.approche(self.entrer,but,dt,14.)
            e=1.+.028*self.entrer
            for nom in ('EntrerFond','EntrerMotPlace'):p.element(nom).set_render_scale(point(e,e))
            c=1.+.22*self.entrer
            p.element('EntrerFond').set_color_and_opacity(u.LinearColor(c,c,c,1.))


class Barres:
    """Barres de vie des gardes : visibles de près, et seulement si rien ne les cache."""
    PRES,LOIN=20.,24.
    RYTHME=.2

    def __init__(self,s):
        self.s=s
        self.attente=0.
        self.gardes=[]
        for a in u.GameplayStatics.get_all_actors_of_class(s.world,u.Character):
            if a.get_actor_label().startswith('Duel_'):
                self.gardes.append([a,a.get_components_by_class(u.WidgetComponent),None])

    def avancer(self,dt):
        self.attente-=dt
        if self.attente>0.:return
        self.attente=self.RYTHME
        o=self.s.pawn.get_actor_location()
        for g in self.gardes:
            a,barres,vue=g
            if not u.SystemLibrary.is_valid(a):continue
            v=a.get_actor_location()
            d=math.dist((v.x,v.y,v.z),(o.x,o.y,o.z))*.01
            voir=d<(self.LOIN if vue else self.PRES) and self.s.pc.line_of_sight_to(a)
            if voir==vue:continue
            g[2]=voir
            for b in barres:b.set_visibility(voir)


def mode(s):
    """Écran ouvert, dans l'ordre où le jeu les traite."""
    if s.galerie.opened:return 'voies'
    if s.atelier.enabled:return 'atelier'
    if s.collection.enabled:return 'reliques'
    if s.portrait:return 'portrait'
    if s.hidden:return 'cache'
    return 'inventaire' if s.overview else 'exploration'


class Vue:
    """Même contrat que l'ancienne interface : rows, render, badge et clear. S'y ajoute vivre."""
    rows=(None,)*10

    def __init__(self,s):
        self.s=s
        self.menu=None
        self.jeu=Planche(s.pc,'WBP_Exploration',51)
        try:self.menu=Menu(s.pc)
        except Exception:
            self.clear()
            raise
        self.recu=('',())
        self.vu=None
        self.ecran=hud.Ecran('cache')
        self.icone=None
        self.jauge=hud.Jauge()
        self.recharges=hud.Recharges()
        self.barres=Barres(s)
        self.annonce=0.
        self.mesure=0.

    def badge(self,nom,teinte=None):
        self.icone=nom

    def render(self,lignes):
        """Les lignes gardent l'écran qui les a écrites : aucune ne s'affiche dans un autre."""
        self.recu=(mode(self.s),tuple(lignes))

    def clear(self):
        for p in (self.jeu,self.menu and self.menu.p):
            if p:p.fermer()

    def vivre(self,dt):
        s=self.s
        m=mode(s)
        self.mesure-=dt
        if self.mesure<=0.:
            self.mesure=.5
            points=u.WidgetLayoutLibrary.get_viewport_size(s.world).x/max(.01,u.WidgetLayoutLibrary.get_viewport_scale(s.world))/mq.UNITES
            self.jeu.dimensionner(points)
            self.menu.p.dimensionner(points)
        lignes=self.recu[1] if self.recu[0]==m else ()
        voie=s.galerie.active or 'Voyageur'
        vu=(m,lignes,s.contexte,voie,self.icone)
        if vu!=self.vu:
            self.vu=vu
            self.ecran=hud.composer(m,lignes,*s.contexte)
            self.jeu.poser(hud.etat(self.ecran,RELIQUES+self.icone if self.icone else '',voie))
        # Une nouvelle annonce se remarque, même si la précédente est encore là.
        if s.until!=self.annonce:
            self.annonce=s.until
            self.jeu.groupes['Avis'].rappeler()
        if self.ecran.joueur:
            self.vitalite(dt)
            self.techniques()
            self.carte()
            self.barres.avancer(dt)
        self.jeu.animer(dt)
        self.menu.avancer(dt,m=='voies')

    def vitalite(self,dt):
        j=self.jauge
        vie,traine=j.avancer(dt,self.ecran.joueur.vie)
        for cle,v in (('Vie',vie),('Traine',traine),('Alerte',j.alerte),('Choc',j.choc),('Soin',j.soin)):
            self.jeu.regler('JoueurVie',cle,v)

    def techniques(self):
        maintenant=time.monotonic()
        for slot in 'XL':
            reste,eclat=self.recharges.lire(slot,self.s.galerie.actions.get(slot,0.),maintenant)
            self.jeu.regler('Tech'+slot+'Icone','Recharge',reste)
            self.jeu.regler('Tech'+slot+'Icone','Eclat',eclat)

    def carte(self):
        s=self.s
        v=s.pawn.get_actor_location()
        x,y=v.x*.01,-v.y*.01
        p=self.jeu
        p.pointer('BoussoleCarte','Centre',(*hud.plan_uv(x,y),hud.PORTEE/hud.PLAN[2],0.),.00002)
        p.pointer('BoussoleCarte','Caps',(hud.gisement(s.pawn.get_actor_rotation().yaw)/360.,
                                          hud.gisement(s.pc.get_control_rotation().yaw)/360.,0.,0.))
        dx=dy=etat=0.
        if s.guet.piste:
            dx,dy,loin=hud.repere(x,y,*s.guet.cible()[1])
            etat=2. if loin else 1.
        p.pointer('BoussoleCarte','Repere',(dx,dy,etat,0.),.002)
