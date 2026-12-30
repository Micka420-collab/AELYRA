"""Guet de la rade. Les personnages sont ancrés par leurs tags et non par leur apparence."""
import math
from collections import deque
from orea_rules import DROPS
from orea_rythmes import Rythme
from orea_vue import vivant


NOMS={'Lame':'Seuillan, garde du seuil','Courant':'Perluise, garde du registre',
      'Guet':'Digueval, veilleur des écluses','Phare':'Lampyrelle, gardienne du feu',
      'Sylve':'Racinore des Hauts-Fonds','Sondeur':'Toisefond, sondeur de la rade'}
# Rôle tenu sans silhouette : la personne répond, et le quai ne montre aucun modèle provisoire.
VOIX={'Phare':('Lampyrelle, à la fenêtre du phare','Lampyrelle, à la fenêtre')}
CAPS=('Devant','À droite','Derrière','À gauche')


def cap_joueur(x,y,yaw,dest):
    dx,dy=dest[0]-x,y-dest[1]
    distance=math.hypot(dx,dy)
    if distance<1.6:return 'Ici'
    angle=math.degrees(math.atan2(dy,dx))-yaw
    return CAPS[int((angle+45.)%360.//90)]+'   ·   '+str(round(distance))+' m'


def repliques(role,prises,heure):
    nuit=heure>=18 or heure<6
    if role=='Lame':
        if 'brume' in prises:
            return ('Ce sceau porte la marque de Lampyrelle. Elle t’attend au phare.',
                    'Garde-le sur toi jusque-là.',
                    'Le dernier à le mettre au coffre cherchait encore la clé à marée basse.')
        return ('Un contrebandier a gravé un phare sur un fût du marché.',
                'Longe les arcades vers le couchant. Cherche le cuivre.')
    if role=='Courant':
        return ('La chambre forte reste ouverte la nuit.' if nuit else
                'Derrière moi, la banque des Marées garde tes dépôts.',
                'Entre. E dépose ton butin, F te le rend.',
                'Cette escale est temporaire. Tout repart à zéro en quittant.')
    if role=='Sylve':
        if 'brume' in prises:
            return ('Ce cuivre sent la sève amère. Lampyrelle saura le déchiffrer.',
                    'Quand le Titan plongera, garde le sceau au sec.')
        return ('Écoute les racines. Elles chuchotent sous les dalles.' if nuit else
                'Vois ces feuilles rouges ? Elles poussent là où le Titan s’est blessé.',
                'Sous la dernière arche, le cuivre du guet étouffe mes racines.',
                'Rapporte le sceau à Lampyrelle. Le phare retrouvera sa voix.')
    if role=='Sondeur':
        if 'brume' in prises:
            return ('Treize coups, treize noms. Tu en as sauvé un.',
                    'Au levant, méfie-toi du casque rouge. Personne ne sait plus son nom.')
        return ('Ma sonde a touché le fond. Le Titan marche dans son sommeil.' if nuit else
                'À marée basse, je mesure le pas du Titan avec cette chaîne.',
                'À la treizième cloche, mon ancre a remonté un ruban du guet.',
                'La chaîne file vers les érables. Va voir sous la dernière arche.')
    if role=='Guet':
        if 'brume' not in prises:
            return ('La cloche a sonné treize coups. Le guet a oublié son nom.',
                    'Cherche le sceau sous la dernière arche, côté maisons.',
                    'Montre ta trouvaille à Lampyrelle, au pied du phare.')
        return ('Tu as retrouvé le sceau. Lampyrelle pourra lire ses marques.',
                'Les gardes de cendre t’attendent sur le chemin du levant.')
    if 'brume' not in prises:
        return ('Le phare s’éteint chaque fois que la cité oublie un nom.',
                'Cherche le sceau du guet sous les érables.')
    return ('Ce nom gravé dans le cuivre… C’est le mien. Merci.',
            'À la nuit, les feux de la rade guident les égarés.' if heure>=18 or heure<6
            else 'Depuis l’aube, les gardes de cendre ont repris la route.',
            'Suis le chemin du levant pour les affronter.')


def habiter(guet):
    """Gestes d'Astra, ou False : chaque habitant garde alors sa boucle d'origine."""
    try:
        from orea_habitants import Habitants
        return Habitants(guet.s,guet.pnj,guet.voix)
    except Exception as exc:
        import unreal as u
        u.log_warning('Astra • gestes des habitants absents • '+str(exc)[:120])
        return False


class Guet:
    def __init__(self,session):
        self.s=session
        self.habitants=None
        self.pnj={}
        self.voix=set()
        self.rythmes={k:Rythme(k) for k in NOMS}
        self.piste=False
        self.dernier=None
        self.index=0
        self.memoire=deque(maxlen=3)
        self.etape=None
        self.alva_remerciee=False
        self.parole=''
        self.fin=0.
        self.tour=0.
        self.trace_fin=0.
        self.rire=None
        self.prochain_rire=0.
        self.retour=0.
        for k in NOMS:
            a=session.objects.get('Veille_'+k)
            if a:
                v=a.get_actor_location()
                self.pnj[k]=(a,v.x*.01,-v.y*.01,a.get_actor_rotation().yaw)
                if k in VOIX and not hasattr(a,'skeletal_mesh_component'):self.voix.add(k)

    def salut(self):
        if 'Lame' not in self.pnj or self.s.now<self.prochain_rire:return
        import unreal as u
        base='/Game/ParagonKwang/Characters/Heroes/Kwang/'
        c=self.pnj['Lame'][0].skeletal_mesh_component
        emote=u.load_asset(base+'Animations/Emote_Laugh')
        if not emote or emote.get_editor_property('skeleton')!=c.skeletal_mesh_asset.get_editor_property('skeleton'):return
        self.prochain_rire=self.s.now+30.
        if not (self.habitants and self.habitants.moment('Lame',emote)):
            self.repos=c.get_editor_property('animation_data').get_editor_property('anim_to_play')
            c.play_animation(emote,False)
            c.set_play_rate(1.)
            self.retour=self.s.now+emote.get_play_length()
        son=u.load_asset(base+'Sounds/SoundWaves/Kwang_Effort_Laugh_01')
        if son:
            self.rire=u.GameplayStatics.spawn_sound_at_location(self.s.world,son,self.pnj['Lame'][0].get_actor_location(),volume_multiplier=.25)

    def approche(self,x,y,dt):
        # La pose d'attente tourne à vitesse bornée vers le joueur le plus proche.
        self.tour+=dt
        if self.tour<.05:return
        import unreal as u
        dt=self.tour
        self.tour=0.
        ciel=self.s.ciel
        phase,brume=ciel.clock.phase,ciel.clock.mist()
        if self.habitants is None:self.habitants=habiter(self)
        for k,(a,cx,cy,origine) in self.pnj.items():
            if not vivant(a):continue
            dx,dy=x-cx,cy-y
            rythme=self.rythmes[k]
            dialogue=k==self.dernier and self.s.now<self.fin
            vitesse=rythme.avance(phase,ciel.wet,brume,math.hypot(dx,dy),dialogue,dt)
            if k in self.voix:continue
            if k=='Lame' and self.retour:
                if self.s.now<self.retour:continue
                a.skeletal_mesh_component.play_animation(self.repos,True)
                self.retour=0.
                self.rire=None
                vitesse=rythme.vitesse
            if self.habitants and self.habitants.avancer(k,dt,rythme,vitesse,phase):pass
            elif vitesse is not None:a.skeletal_mesh_component.set_play_rate(vitesse)
            yaw=rythme.cap(origine,a.get_actor_rotation().yaw,dx,dy,dt)
            if yaw is not None:
                a.set_actor_rotation(u.Rotator(yaw=yaw,pitch=0,roll=0),False)

    def fermer(self,monde_fini=False):
        """Rend chaque habitant à sa boucle d'origine. Le guet ne les reprend plus ensuite."""
        habitants,self.habitants=self.habitants,False
        if habitants:habitants.fermer(monde_fini)

    def parle(self,k):
        prises,heure=self.s.game.data['prises'],self.s.ciel.clock.hour
        phrases=repliques(k,prises,heure)+(self.rythmes[k].service.phrase,)
        etape=('brume' in prises,heure>=18 or heure<6)
        if k!=self.dernier or self.s.now>self.fin or etape!=self.etape:self.index=0
        self.etape=etape
        if k=='Phare' and etape[0]:self.alva_remerciee=True
        self.dernier=k
        self.parole=phrases[self.index%len(phrases)]
        self.memoire.append((k,self.parole))
        self.index+=1
        self.fin=self.s.now+6.
        if k=='Lame' and etape[0] and self.index==3:self.salut()

    def examiner(self):
        self.trace_fin=self.s.now+6.
        self.piste=True

    def trace(self):
        titre='Le dernier fût de la treizième marée'
        if self.s.now>=self.trace_fin:
            return titre,'E   Examiner le cerclage      F   '+('Retirer le repère' if self.piste else 'Suivre la piste')
        if 'brume' not in self.s.game.data['prises']:
            texte='Des traces de cuivre mènent à la dernière arche.'
        elif not self.alva_remerciee:
            texte='Sur le sceau et sur le fût, le même phare.'
        else:
            texte='Lampyrelle a reconnu la marque des gardes de cendre.'
        return titre,texte

    def cible(self):
        if 'brume' not in self.s.game.data['prises']:
            return 'Sceau du guet',DROPS['brume'][1:3]
        if not self.alva_remerciee and 'Phare' in self.pnj:
            return 'Lampyrelle',self.pnj['Phare'][1:3]
        return 'Gardes de cendre',(-112.4,-12.5)

    def suivre(self,k):
        self.piste=not self.piste
        self.s.tell('Repère activé' if self.piste else 'Repère retiré',1.25)

    def ligne(self,x,y):
        if not self.piste:return ''
        nom,point=self.cible()
        return nom+'    •    '+cap_joueur(x,y,self.s.pc.get_control_rotation().yaw,point)

    def options(self,k):
        titre,court=VOIX[k] if k in self.voix else (NOMS[k],NOMS[k].partition(',')[0])
        if self.dernier==k and self.s.now<self.fin:
            return titre+'    ·    E   Suite',self.parole
        titre=court+'    ·    '+self.rythmes[k].service.tache
        return titre,'E   Parler      F   '+('Retirer le repère' if self.piste else 'Suivre la piste')
