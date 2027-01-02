"""Oréa • les habitants du quai, dans le jeu.

orea_partition dit où chacun devrait être à toute heure. « Troupe » en fait des personnes : elles contournent le héros ou
lui cèdent le passage, rattrapent leur retard, le regardent, le saluent, clignent des yeux. Elle se lit et s'éprouve sans
Unreal. « Corps », « Bornes » et « Foule » parlent seuls au moteur, et n'y écrivent que ce qui change.

Repère de la troupe : x vers l'est, y vers le nord, z en haut, en mètres ; cap en degrés, 0 vers l'est, 90 vers le nord.
"""
import json
import math
import os
import random
import time

from orea_partition import JOUR,MARCHE,Partition,geste,mine,objet,proche,regard
from orea_vue import vivant

SAUT=180.                       # l'heure du ciel s'écarte plus que cela : on change de moment au lieu de rattraper
RATTRAPE=.12                    # qui a perdu du temps va un peu plus vite, sans que cela se voie
TARD=25.                        # au-delà de ce retard, on reprend le fil dès que personne ne regarde
HEROS,AISE=.36,.12              # épaules du héros, et ce qu'on laisse de plus entre lui et soi
DETOUR=.95                      # un pas de côté ne va jamais plus loin
PREVU=(0.,.35,.7,1.05,1.4)      # secondes de marche regardées devant soi
PAS_OREA,PLIE=8.,.35            # un pied d'Oréa toutes les huit secondes ; les gens d'ici plient les genoux un peu avant
# Debout, les mains libres : on peut saluer.
LIBRES={'attend','attend_b','bras_croises','hanches','mains_dos','calme','ecoute','leve_tete','berce'}
VISAGES={'calme':{},'ecoute':{'sourire':.12},'parle':{},'sourit':{'sourire':.75},'rit':{'rire':.85},'effort':{'effort':.75},'songe':{'souci':.16}}


def borne(a,b,c):
    return b if a<b else c if a>c else a


class Passant:
    """Une personne du quai, telle qu'elle est à cette image."""
    def __init__(s,rang,ident,rayon,fiche,clips,hasard):
        s.rang,s.id,s.rayon,s.clips=rang,ident,rayon,clips
        s.taille,s.oeil=fiche['taille'],fiche['oeil']*.01
        s.d,s.e,s.t=0.,1.,0.                            # son retard sur l'heure du quai, l'allure de son temps, son heure
        s.acte,s.k=None,-1
        s.x=s.y=s.z=s.cap=s.corps=s.v=0.
        s.vx=s.vy=0.
        s.l=s.vl=s.vise=0.                              # pas de côté : où il en est, sa vitesse, où il va
        s.arret,s.bloque,s.force=False,0.,0.
        s.montre=False
        s.geste,s.allure,s.depart,s.ecrit='attend',1.,0.,-9.
        s.relance=s.bouge=False
        s.bonjour=-99.                                  # fin du geste de salut
        s.cible,s.point,s.poids=None,(0.,0.,0.),0.
        s.coup,s.salut,s.sourit=-99.,-999.,-99.         # fin du coup d'œil au héros, dernier bonjour, fin du sourire
        s.repos=hasard.uniform(4.,20.)                  # avant le prochain coup d'œil
        s.mine,s.objet='calme',None
        s.cligne,s.face,s.voix=hasard.uniform(0.,4.),{},hasard.uniform(0.,9.)

    def regard_z(s):
        """Hauteur des yeux au-dessus du pont."""
        if s.geste.startswith('assis'):return s.clips.get(s.geste,{}).get('siege',0)*.01+.47*s.oeil
        return s.oeil


class Vue:
    """Ce que voit le joueur : un cône un peu plus large que l'écran."""
    def __init__(s,x,y,z,dx,dy,dz,demi):
        s.x,s.y,s.z,s.dx,s.dy,s.dz,s.cos=x,y,z,dx,dy,dz,math.cos(math.radians(min(demi+6.,89.)))

    def cadre(s,x,y,z):
        a,b,c=x-s.x,y-s.y,z+1.-s.z
        n=math.sqrt(a*a+b*b+c*c)
        return n<2. or a*s.dx+b*s.dy+c*s.dz>s.cos*n

    def cache(s,x,y,z):
        """Un mur cache-t-il ce point ? Sans le moteur, rien ne cache rien."""
        return False

    def voit(s,x,y,z):
        return s.cadre(x,y,z) and not s.cache(x,y,z)


class Troupe:
    def __init__(self,partition,fiche,T,hasard=None):
        self.p=partition
        self.T,self.temps=T%JOUR,0.
        self.hasard=hasard or random.Random(7)
        self.gens=[]
        for i,ident in enumerate(partition.ids):
            f=fiche['personnes'][ident]
            clips=fiche['carrures'][f['carrure']]['gestes']
            self.gens.append(Passant(i,ident,partition.rayons[i],f,clips,self.hasard))
        self.tour=0
        self.impose={}                                  # regards voulus par une scène : rang -> point (x, y, z)
        self.compte=dict(saluts=0,coups_oeil=0,detours=0,attentes=0,reprises=0)
        for p in self.gens:self._saute(p)

    # ---- l'heure
    def avancer(self,dt,T,heros=None,vue=None,rendu=None):
        """Une image. « heros » : (x, y, z des yeux, vx, vy). « rendu » : rangs des gens dessinés à l'écran il y a un instant."""
        self.temps+=dt
        ecart=(T-self.T-dt+JOUR/2)%JOUR-JOUR/2
        self.T=T%JOUR
        if abs(ecart)>SAUT:
            for p in self.gens:p.d=(p.d-ecart+JOUR/2)%JOUR-JOUR/2
        self.decales=[q for q in self.gens if q.montre and (abs(q.d)>.3 or abs(q.l)>.12)]
        for p in self.gens:self._vit(p,dt,heros,vue)
        self._reprend(heros,vue,rendu)
        for p in self.gens:
            if p.montre:self._regarde(p,dt,heros)

    def _reprend(self,heros,vue,rendu):
        """Qui a trop de retard reprend le fil de la journée quand ni l'endroit qu'il quitte ni celui où il arrive ne se voient."""
        n=len(self.gens)
        for _ in range(n):
            p=self.gens[self.tour%n]
            self.tour+=1
            if abs(p.d)>TARD:break
        else:return
        if p.montre and ((rendu is None or p.rang in rendu) and vue is not None and vue.cadre(p.x,p.y,p.z) or heros and math.hypot(p.x-heros[0],p.y-heros[1])<5.):return
        t=self.p.heure(self.T)
        a=self.p.acte(p.rang,t)
        if a is not None and not self._libre(p,*a.lieu(t)[:3],heros,vue):return
        p.d=0.
        self.compte['reprises']+=1
        self._saute(p)

    def _libre(self,p,x,y,z,heros,vue):
        """Peut-on paraître ici sans être vu et sans heurter personne ?"""
        if heros and math.hypot(x-heros[0],y-heros[1])<5.:return False
        if any(q is not p and q.montre and math.hypot(x-q.x,y-q.y)<p.rayon+q.rayon+.1 for q in self.gens):return False
        return vue is None or not vue.voit(x,y,z)

    def _saute(self,p):
        """Pose la personne à son heure, sans transition."""
        p.t=t=self.p.heure(self.T+p.d)
        p.acte,p.k=self.p.acte(p.rang,t),-1
        p.l=p.vl=p.vise=p.bloque=p.v=0.
        p.e,p.arret=1.,False
        p.montre=p.acte is not None
        if p.montre:
            p.x,p.y,p.z,p.cap,p.v=p.acte.lieu(t)
            p.corps=p.cap
            p.poids=0.
            p.relance=p.bouge=True
            self._joue(p,t,True)

    # ---- une personne, une image
    def _vit(self,p,dt,heros,vue):
        vise=0. if p.arret else 1.+borne(-p.d*.5,-RATTRAPE,RATTRAPE) if abs(p.d)<SAUT else 1.
        p.e+=borne(vise-p.e,-3.5*dt,3.5*dt)
        p.d+=(p.e-1.)*dt
        if abs(p.d)<.01 and not p.arret:p.d,p.e=0.,1.
        p.t=t=self.p.heure(self.T+p.d)
        a=p.acte
        if a is None or not a.t0<=t<a.t1:
            b=self.p.acte(p.rang,t)
            if b is None:
                # Partie chez elle : elle ne disparaît que si personne ne la voit. Sinon elle attend au bout du quai.
                p.v=p.vx=p.vy=0.
                if p.montre:
                    if vue is None or not vue.voit(p.x,p.y,p.z):p.montre=False
                    else:self._geste(p,'attend',1.,0.,0.)
                p.acte=None
                return
            if not p.montre:
                if not self._libre(p,*b.lieu(t)[:3],heros,vue):
                    p.d-=dt
                    return
                self._saute(p)
                return
            if b is not a:p.acte,p.k=b,-1
            a=b
        if a.genre==MARCHE:
            x,y,z,c,v=a.lieu(t)
            self._contourne(p,a,t,x,y,c,dt,heros)
        elif p.k<0 or p.l or p.vl:
            x,y,z,c,v=a.lieu(t)
            p.vise,p.arret=0.,False
        else:
            p.v=p.vx=p.vy=0.
            self._joue(p,t)
            return
        if p.l or p.vl or p.vise:
            p.vl=borne(p.vl+(25.*(p.vise-p.l)-10.*p.vl)*dt,-.9,.9)
            p.l+=p.vl*dt
            if abs(p.l)+abs(p.vl)+abs(p.vise)<.004:p.l=p.vl=0.
        r=math.radians(c)
        co,si=math.cos(r),math.sin(r)
        X,Y=x-si*p.l,y+co*p.l
        p.v=v*p.e
        p.vx,p.vy=co*p.v-si*p.vl,si*p.v+co*p.vl
        biais=.7*math.degrees(math.atan2(p.vl,max(p.v,.5))) if abs(p.vl)>.03 else 0.
        corps=c+biais
        p.bouge=p.bouge or abs(X-p.x)+abs(Y-p.y)+abs(z-p.z)>.0005 or abs(corps-p.corps)>.05
        p.x,p.y,p.z,p.cap,p.corps=X,Y,z,c,corps
        self._joue(p,t)

    def _contourne(self,p,a,t,x,y,c,dt,heros):
        """Où passer, devant qui n'était pas prévu : le héros, ou quelqu'un qui n'est plus à son heure. À défaut, s'arrêter."""
        L=[]
        if heros and abs(heros[0]-x)+abs(heros[1]-y)<6.:
            n=max(1.,math.hypot(heros[3],heros[4])/3.)
            L.append((heros[0],heros[1],heros[3]/n,heros[4]/n,p.rayon+HEROS+AISE,True))
        if p.force<=0.:
            ici=abs(p.d)>.3 or abs(p.l)>.12
            for q in self.gens if ici else self.decales:
                if q is not p and q.montre and abs(q.x-x)+abs(q.y-y)<3.4 and (abs(q.d-p.d)>.3 or abs(q.l)>.12 or abs(p.l)>.12):
                    L.append((q.x,q.y,q.vx,q.vy,p.rayon+q.rayon+.04,q.acte is None or q.acte.genre!=MARCHE))
        else:p.force-=dt
        if not L:
            p.vise,p.arret,p.bloque=0.,False,0.
            return
        P=[(x,y,c) if not u else a.lieu(t+u)[:2]+(a.lieu(t+u)[3],) for u in PREVU]
        interdits,fixe=[],False
        for ox,oy,vx,vy,D,pose in L:
            for u,(qx,qy,qc) in zip(PREVU,P):
                r=math.radians(qc)
                co,si=math.cos(r),math.sin(r)
                ex,ey=ox+vx*u-qx,oy+vy*u-qy
                f,s=ex*co+ey*si,ey*co-ex*si
                if abs(f)<D and (f>-.1 or u):
                    w=math.sqrt(D*D-f*f)
                    interdits.append((s-w,s+w))
                    fixe=fixe or pose
        if not interdits:
            p.vise,p.arret,p.bloque=0.,False,0.
            return
        # Les derniers pas mènent à une place précise : on ne s'assoit pas à côté de son banc.
        essais=[0.] if a.t1-t<1.3 else sorted([0.]+[b for i in interdits for b in (i[0]-.01,i[1]+.01) if abs(b)<=DETOUR],key=lambda b:abs(b)+.5*abs(b-p.vise))
        for b in essais:
            if any(i<b<j for i,j in interdits):continue
            if b and any(self.p.place_libre(qx-math.sin(math.radians(qc))*b,qy+math.cos(math.radians(qc))*b)<.05 for qx,qy,qc in P[1:]):continue
            if b and not p.vise:self.compte['detours']+=1
            p.vise,p.arret,p.bloque=b,False,0.
            return
        if not p.arret:self.compte['attentes']+=1
        p.vise,p.arret=p.l,True
        p.bloque+=dt
        if p.bloque>2.+.4*(p.rang%7) and not fixe:
            p.force,p.bloque=3.,0.                      # deux marcheurs se cèdent le passage sans fin : l'un finit par passer

    # ---- les gestes
    def _joue(self,p,t,net=False):
        a=p.acte
        k,(tg,n,al,dep)=geste(a,t)
        nom=self.p.gestes[n]
        if a.genre==MARCHE:
            if p.arret and p.v<.25:nom,al,dep,tg='attend',1.,0.,t
            else:
                vitesse=p.clips[nom].get('vitesse') or 100.
                al=borne(p.v/(vitesse*.01*p.taille),.25,1.7)
        elif self.temps<p.bonjour:nom,al,dep,tg='salue',1.,0.,t
        if k!=p.k:
            p.k=k
            p.mine=self.p.mines[m] if (m:=mine(a,t)) is not None else 'calme'
            o=objet(a,t)
            p.objet=self.p.objets[o] if o is not None and o>=0 else None
        self._geste(p,nom,al,dep,t-tg,net)

    def _geste(self,p,nom,allure,depart,ecoule,net=False):
        if nom!=p.geste or net:
            f=p.clips[nom]
            s=depart+max(ecoule,0.)*allure
            p.geste,p.allure,p.relance,p.ecrit=nom,allure,True,self.temps
            p.depart=s%f['duree'] if f['boucle'] else min(s,f['duree']-.02)
        elif abs(allure-p.allure)>.05*p.allure and self.temps-p.ecrit>.12:
            p.allure,p.ecrit=allure,self.temps
            p.relance=True

    # ---- les yeux et le visage
    def _regarde(self,p,dt,heros):
        a=p.acte
        r=regard(a,p.t) if a is not None else None
        if a is not None and a.mines:
            m=mine(a,p.t)
            if m is not None:p.mine=self.p.mines[m]
        if heros is not None:
            dx,dy=heros[0]-p.x,heros[1]-p.y
            d=math.hypot(dx,dy)
            p.repos-=dt
            if d<4.5 and self.temps>p.coup and (p.repos<0. or d<1.3 and p.repos<6.):
                face=abs(proche(math.degrees(math.atan2(dy,dx))-p.corps))
                if face<85.:
                    p.coup=self.temps+self.hasard.uniform(.9,2.3)
                    p.repos=self.hasard.uniform(14.,40.)
                    self.compte['coups_oeil']+=1
                    if d<2.6 and face<60. and math.hypot(heros[3],heros[4])<1.6 and self.temps-p.salut>240. and p.mine not in ('rit','effort'):
                        p.salut,p.sourit=self.temps,self.temps+2.6
                        p.coup=self.temps+2.8
                        if p.geste in LIBRES and p.acte is not None and p.acte.genre!=MARCHE and p.acte.t1-p.t>3.:p.bonjour=self.temps+p.clips['salue']['duree']-.3
                        self.compte['saluts']+=1
            if self.temps<p.coup or p.arret and d<2.5:r='h'
        q=self.impose.get(p.rang)
        if q is not None:pass
        elif r=='h':q=(heros[0],heros[1],heros[2])
        elif isinstance(r,int):
            o=self.gens[r]
            if o.montre:q=(o.x,o.y,o.z+o.regard_z())
        elif r is not None:q=r
        poids=0.
        if q is not None:
            f=abs(proche(math.degrees(math.atan2(q[1]-p.y,q[0]-p.x))-p.corps))
            poids=borne((115.-f)/25.,0.,1.)             # personne ne tourne la tête derrière soi
            if p.poids<.03:p.point=q
            else:
                w=1.-math.exp(-dt/.16)
                p.point=tuple(u+(v-u)*w for u,v in zip(p.point,q))
        p.poids+=borne(poids-p.poids,-2.6*dt,2.6*dt)

    def visage(self,p,dt):
        """Ce que le visage montre à cette image : expression et force. À ne demander que pour ceux qu'on voit de près."""
        vise=dict(VISAGES.get(p.mine,{}))
        if self.temps<p.sourit:vise['sourire']=max(vise.get('sourire',0.),.7)
        p.voix+=dt
        u=p.voix
        if p.mine=='rit':vise['rire']=.72+.2*math.sin(27.*u)
        for k in set(p.face)|set(vise):
            a=p.face.get(k,0.)
            if k not in ('clignement','parole','rond'):p.face[k]=a+borne(vise.get(k,0.)-a,-dt/.3,dt/.22)
        s=0.
        if p.mine=='parle':
            # Des syllabes, environ cinq par seconde, et des souffles entre les phrases.
            s=max(0.,math.sin(29.*u+1.4*math.sin(5.3*u)))*(.55+.45*math.sin(2.1*u+p.rang))*(1. if math.sin(.9*u+p.rang)>-.72 else 0.)
        p.face['parole']=.8*s
        p.face['rond']=.45*s*max(0.,math.sin(7.7*u+1.))
        p.cligne-=dt
        c=-p.cligne
        p.face['clignement']=0. if c<0. else c/.07 if c<.07 else max(0.,1.-(c-.07)/.15)
        if c>.22:p.cligne=.12 if self.hasard.random()<.12 else self.hasard.uniform(1.8,6.5)
        return p.face


# ---- le moteur ---------------------------------------------------------------------------------------------------------
NIVEAU='/Game/Orea/Habitants/L_Habitants'
TITRE='Habitant_'                       # étiquette des corps posés dans la carte ou dans leur petit niveau
BORNE='HabitantBorne'                   # cylindres invisibles : on ne traverse pas quelqu'un
GRADES=('Faible','Moyen','Élevé','Épique','Cinématique')
PRES,VISAGE=26.,11.                     # mètres : au-delà, ni regard, ni visage
LOIN_OMBRE=34.
DOSSIER=os.path.dirname(os.path.abspath(__file__))


def fichier(grade,variante='fete'):
    nom={'Faible':'faible','Moyen':'moyen','Élevé':'eleve'}.get(GRADES[grade],'epique')
    return os.path.join(DOSSIER,f'orea_foule_{variante}_{nom}.json')


class Corps:
    """Une personne dans le moteur. Chaque écriture coûte : rien n'est réécrit sans raison."""
    def __init__(self,acteur,p,fiche):
        import unreal as u
        self.u,self.a,self.p=u,acteur,p
        self.c=acteur.get_component_by_class(u.SkeletalMeshComponent)
        if not self.c:raise RuntimeError('corps sans maillage, '+p.id)
        bp=u.load_asset(fiche['blueprint'])
        classe=bp and bp.generated_class()
        if not classe:raise RuntimeError('gestes absents, '+fiche['blueprint'])
        self.c.set_anim_instance_class(classe)
        self.i=self.c.get_anim_instance()
        if not self.i:raise RuntimeError('instance absente, '+p.id)
        self.i.set_root_motion_mode(u.RootMotionMode.IGNORE_ROOT_MOTION)
        self.rangs={n:x['rang'] for n,x in fiche['gestes'].items()}
        self.ajouts={n:u.load_asset(x['chemin']) for n,x in fiche['ajouts'].items()}
        # Hors de l'écran, le corps garde sa pose sans la calculer. Loin, il la calcule moins souvent.
        self.c.set_editor_property('visibility_based_anim_tick_option',u.VisibilityBasedAnimTickOption.ONLY_TICK_POSE_WHEN_RENDERED)
        self.c.set_editor_property('enable_update_rate_optimizations',True)
        self.c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        acteur.set_actor_scale3d(u.Vector(p.taille,p.taille,p.taille))
        self.visible,self.ombre=None,None
        self.ecrits,self.face,self.pas={},{},-1
        self.rendu=True

    def _ecrit(self,nom,v,pas=0.):
        a=self.ecrits.get(nom)
        if a is None or (abs(v-a)>pas if pas else v!=a):
            self.ecrits[nom]=v
            self.i.set_editor_property(nom,v)

    def avancer(self,troupe,dt,distance,pas):
        u,p=self.u,self.p
        if p.montre!=self.visible:
            self.visible=p.montre
            self.a.set_actor_hidden_in_game(not p.montre)
        if not p.montre:return
        if p.bouge:
            p.bouge=False
            self.a.set_actor_location_and_rotation(u.Vector(p.x*100.,-p.y*100.,p.z*100.),u.Rotator(roll=0.,pitch=0.,yaw=-p.corps-90.),False,True)
        if p.relance:
            p.relance=False
            self._ecrit('Allure',round(p.allure,3))
            self._ecrit('Depart',round(p.depart,3))
            self._ecrit('Geste',self.rangs[p.geste])
        if not self.rendu:return
        if pas!=self.pas and pas>=0:
            # Le pas d'Oréa : les genoux l'avalent sans y penser. Les enfants et les vieux marins pareil, chacun à sa place du quai.
            self.pas=pas
            clip=self.ajouts.get('absorbe')
            if clip and not self.i.is_slot_active('DefaultSlot'):
                self.i.play_slot_animation_as_dynamic_montage(clip,'DefaultSlot',.10,.25,1.,1)
        if distance<PRES:
            w=round(p.poids,2)
            self._ecrit('RegardPoids',w)
            self._ecrit('RegardCou',round(.55*w,2))
            if w>0.:
                x,y,z=p.point
                a=self.ecrits.get('Regard')
                if a is None or abs(a[0]-x)+abs(a[1]-y)+abs(a[2]-z)>.01*max(distance,1.):
                    self.ecrits['Regard']=p.point
                    self.i.set_editor_property('Regard',u.Vector(x*100.,-y*100.,z*100.))
        elif self.ecrits.get('RegardPoids'):
            self._ecrit('RegardPoids',0.)
            self._ecrit('RegardCou',0.)
        if distance<VISAGE:
            for k,v in troupe.visage(p,dt).items():
                v=round(v,2)
                if abs(v-self.face.get(k,0.))>.015 or (v==0.)!=(self.face.get(k,0.)==0.):
                    self.face[k]=v
                    self.c.set_morph_target(k,v)
        elif self.face:
            for k,v in self.face.items():
                if v:self.c.set_morph_target(k,0.)
            self.face={}
        ombre=distance<LOIN_OMBRE
        if ombre!=self.ombre:
            self.ombre=ombre
            self.c.set_cast_shadow(ombre)


class Bornes:
    """Quelques cylindres invisibles, tenus sur les personnes les plus proches du héros : il bute contre elles au lieu de les traverser."""
    def __init__(self,acteurs):
        import unreal as u
        self.u,self.L=u,acteurs
        for a in acteurs:
            c=a.get_component_by_class(u.StaticMeshComponent)
            c.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
            c.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
            c.set_collision_response_to_channel(u.CollisionChannel.ECC_PAWN,u.CollisionResponseType.ECR_BLOCK)
            a.set_actor_hidden_in_game(True)
        self.sur=[None]*len(acteurs)

    def avancer(self,gens,heros):
        """Les plus proches d'abord. Un cylindre ne vient jamais sur le héros : la personne s'arrête avant."""
        if not self.L:return
        x,y=heros[0],heros[1]
        L=sorted((math.hypot(p.x-x,p.y-y),p.rang,p) for p in gens if p.montre and abs(p.x-x)<7. and abs(p.y-y)<7.)[:len(self.L)]
        pris={r for _,r,_ in L}
        libres=[k for k,q in enumerate(self.sur) if q is None or q[0] not in pris]
        tenus={q[0]:k for k,q in enumerate(self.sur) if q is not None}
        for d,r,p in L:
            k=tenus[r] if r in tenus else libres.pop()
            ou=(round(p.x,2),round(p.y,2),round(p.z,2))
            if self.sur[k]!=(r,ou) and d>p.rayon+.34:
                self.sur[k]=(r,ou)
                self.L[k].set_actor_location(self.u.Vector(p.x*100.,-p.y*100.,p.z*100.+92.),False,True)


class Oeil(Vue):
    """La vue du joueur, avec les murs : un tracé dit si l'endroit est caché."""
    def __init__(self,monde,camera):
        import unreal as u
        self.u,self.monde=u,monde
        p,r=camera.get_camera_location(),camera.get_camera_rotation()
        a,b=math.radians(r.yaw),math.radians(r.pitch)
        super().__init__(p.x*.01,-p.y*.01,p.z*.01,math.cos(a)*math.cos(b),-math.sin(a)*math.cos(b),math.sin(b),camera.get_fov_angle()*.5)

    def cache(self,x,y,z):
        u=self.u
        for h in (.35,1.55):
            r=u.SystemLibrary.line_trace_single(self.monde,u.Vector(self.x*100.,-self.y*100.,self.z*100.),u.Vector(x*100.,-y*100.,(z+h)*100.),
                                                u.TraceTypeQuery.TRACE_TYPE_QUERY1,False,[],u.DrawDebugTrace.NONE,True)
            if r is None or not r.to_tuple()[0]:return False
        return True


class Foule:
    """Partie « foule » du port : voir orea_port.PARTIES."""
    def __init__(self,s):
        import unreal as u
        self.u,self.s=u,s
        racine=u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir())
        with open(os.path.join(racine,'Orea','Habitants','Habitants.json'),encoding='utf-8') as f:self.fiche=json.load(f)
        self.flux=None
        self.troupe=self.bornes=None
        self.corps,self.grade,self.manquent=[],None,[]
        self.T=self.pas=0.
        self.tour,self.couts=0,[]
        self.images=0
        if not self._acteurs():
            self.flux,bon=u.LevelStreamingDynamic.load_level_instance(s.world,NIVEAU,u.Vector(0.,0.,0.),u.Rotator(0.,0.,0.))
            if not bon or not self.flux:raise RuntimeError('ni habitants dans la carte, ni niveau '+NIVEAU)

    def _acteurs(self):
        """Les corps présents dans la partie, par nom d'habitant."""
        r={}
        for a in self.u.GameplayStatics.get_all_actors_with_tag(self.s.world,'Habitant'):
            nom=next((str(t)[len(TITRE):] for t in a.get_editor_property('tags') if str(t).startswith(TITRE)),None)
            if nom:r[nom]=a
        return r

    def _ouvre(self,grade):
        """Distribue les rôles : la journée écrite pour ce profil, jouée par les corps présents."""
        u,P=self.u,Partition.lit(fichier(grade))
        la=self._acteurs()
        T=self.s.ciel.clock.hour*60. if self.troupe is None else self.T
        fiche=dict(self.fiche)
        absents=[i for i in P.ids if i not in fiche['personnes'] or i not in la]
        if absents:P=seulement(P,[i for i in P.ids if i not in absents])
        self.manquent=absents
        for c in self.corps:
            if c.p.id not in P.ids:c.a.set_actor_hidden_in_game(True)
        self.T,self.troupe,self.corps=T,Troupe(P,fiche,T),[]
        for p in self.troupe.gens:
            self.corps.append(Corps(la[p.id],p,fiche['carrures'][fiche['personnes'][p.id]['carrure']]))
        for nom,a in la.items():
            if nom not in P.ids:a.set_actor_hidden_in_game(True)
        if self.bornes is None:self.bornes=Bornes(list(u.GameplayStatics.get_all_actors_with_tag(self.s.world,BORNE)))
        self.grade=grade
        u.log(f'Oréa • {len(P.ids)} habitants sur le quai, {len(absents)} absents, {len(self.bornes.L)} bornes')

    def avancer(self,dt,air,grade):
        if self.flux is not None and not self.flux.is_level_visible():return
        if grade!=self.grade:self._ouvre(grade)
        t0=time.perf_counter()
        s=self.s
        # L'heure du quai suit celle du ciel, un peu plus vite ou un peu moins. Un saut du ciel est un saut du quai.
        ciel=s.ciel.clock.hour*60.
        e=(ciel-self.T+JOUR/2)%JOUR-JOUR/2
        self.T=ciel if abs(e)>SAUT else (self.T+dt*(1.+borne(e*.01,-.04,.04)))%JOUR
        self.pas+=dt
        heros=None
        if s.pawn:
            p,v=s.pawn.get_actor_location(),s.pawn.get_velocity()
            heros=(p.x*.01,-p.y*.01,p.z*.01+.72,v.x*.01,-v.y*.01)
        vue=Oeil(s.world,self.u.GameplayStatics.get_player_camera_manager(s.world,0))
        # Un sixième des corps dit à chaque image s'il vient d'être dessiné.
        for c in self.corps[self.tour%6::6]:c.rendu=bool(c.p.montre and c.c.was_recently_rendered(.4))
        self.tour+=1
        self.troupe.avancer(dt,self.T,heros,vue,{c.p.rang for c in self.corps if c.rendu})
        t1=time.perf_counter()
        for c in self.corps:
            p=c.p
            u=self.pas+PLIE-(p.x+175.)/90.
            c.avancer(self.troupe,dt,math.hypot(p.x-vue.x,p.y-vue.y),int(u//PAS_OREA))
        if heros:self.bornes.avancer(self.troupe.gens,heros)
        self.images+=1
        self.couts.append((t1-t0,time.perf_counter()-t1))
        if len(self.couts)>600:del self.couts[:300]

    def bilan(self):
        L=self.couts or [(0.,0.)]
        g=self.troupe.gens if self.troupe else []
        return dict(images=self.images,heure=round(self.T/60.,2),personnes=len(g),presentes=sum(p.montre for p in g),dessinees=sum(c.rendu for c in self.corps),marchent=sum(p.montre and p.v>.3 for p in g),
                    absents=self.manquent,calcul_ms=round(1000*sum(a for a,_ in L)/len(L),3),moteur_ms=round(1000*sum(b for _,b in L)/len(L),3),pire_ms=round(1000*max(a+b for a,b in L),2),
                    **(self.troupe.compte if self.troupe else {}))

    def fermer(self,monde_fini=False):
        if monde_fini:return
        for c in self.corps:
            if vivant(c.a):c.a.set_actor_hidden_in_game(True)
        if self.flux is not None and vivant(self.flux):self.flux.set_is_requesting_unload_and_removal(True)


def seulement(P,ids):
    """La même journée avec moins de monde. Ceux qui restent regardent encore là où se tenaient les absents."""
    garde=[P.ids.index(i) for i in ids]
    nouveau={a:k for k,a in enumerate(garde)}
    for i in garde:
        for a in P.actes[i]:
            a.regards=[(t,None if isinstance(r,int) and r not in nouveau else nouveau[r] if isinstance(r,int) else r) for t,r in a.regards]
    P.caisses=[[(t,nouveau.get(q,-2) if q>=0 else q,p) for t,q,p in c] for c in P.caisses]     # -2 : portée par un absent, donc pas montrée
    P.ids,P.actes,P.debuts,P.rayons=([L[i] for i in garde] for L in (P.ids,P.actes,P.debuts,P.rayons))
    return P
