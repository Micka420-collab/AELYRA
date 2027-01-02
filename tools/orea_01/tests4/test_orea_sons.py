"""Pas, sons du port, cloche et Primordial, avec une foulée simulée et la doublure du moteur.

Ces essais prouvent la logique : nombre de pas, moment, matière, volumes, arrêt. Personne n'y écoute rien.
"""
import math
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as N
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).parent))
import moteur_quai as u
import orea_sons as o
from orea_ciel import mouiller
from banc_quai import poser_sons

# Hauteur de cheville au-dessus de sa pose, en cm, selon la part du cycle. Le contact est à 0, le talon touche.
COURSE=dict(duree=.62,appui=.36,cles=((0.,2.5),(.06,0.),(.20,0.),(.30,4.),(.36,12.),(.52,44.),(.68,34.),(.84,16.),(.93,8.)))
MARCHE=dict(duree=1.05,appui=.62,cles=((0.,3.),(.07,0.),(.35,0.),(.50,4.),(.62,13.),(.72,17.),(.84,8.),(.92,5.)))
CHEVILLE=9.
DEMI=96.                      # demi-hauteur de la capsule de la doublure


def hauteur(allure,phase):
    """Courbe périodique sans dépassement entre les clés."""
    c,n=allure['cles'],len(allure['cles'])
    phase%=1.
    i=max(k for k in range(n) if c[k][0]<=phase)
    def cle(k):
        tours,r=divmod(k,n)
        return c[r][0]+tours,c[r][1]
    def pente(k):
        (x0,y0),(x1,y1),(x2,y2)=cle(k-1),cle(k),cle(k+1)
        g,d=(y1-y0)/(x1-x0),(y2-y1)/(x2-x1)
        return 0. if g*d<=0. else 2.*g*d/(g+d)
    (xa,a),(xb,b)=cle(i),cle(i+1)
    h=xb-xa
    t=(phase-xa)/h
    return (2*t**3-3*t*t+1)*a+(t**3-2*t*t+t)*h*pente(i)+(3*t*t-2*t**3)*b+(t**3-t*t)*h*pente(i+1)


PLAT=lambda x:0.
MONTER=lambda x:16.*math.floor(x/34.)
DESCENDRE=lambda x:-16.*math.floor(x/34.)
def pente(degres):return lambda x:x*math.tan(math.radians(degres))


class Scene(unittest.TestCase):
    """Un héros sur le quai, sans service ni interface."""
    def setUp(self):
        for liste in (u.journal,u.SONS,u.BREFS,u.TRACES):liste.clear()
        u.ABSENTS.clear()
        u.MONDE=u.World()
        p=patch.dict(sys.modules,{'unreal':u})
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(setattr,u,'SOL',None)
        poser_sons(self)
        self.heros=u.Character('Joueur',-14400.,-218.,7919.)
        self.role=u.Actor('Avatar_Kwang')
        self.horloge=N(phase='Jour')
        self.s=N(world=u.MONDE,pawn=self.heros,indoor=None,first=False,portrait=False,
                 atelier=N(enabled=False),collection=N(enabled=False),ciel=N(clock=self.horloge),
                 galerie=N(active='Kwang',actor=self.role,opened=False))
        self.sons=o.Sons(self.s)
        self.air=o.Air()
        self.t=0.
        self.fins=[]
        self.echos=[]
        self.sons.pas.echo=lambda lieu,sol,force,mouille:self.echos.append((self.t,lieu,sol,force,mouille))

    def pieds(self,gauche,droit):
        self.role.skeletal_mesh_component.os={'foot_l':gauche,'foot_r':droit}

    def pas(self,dt,**k):
        self.sons.pas.avancer(dt,**k)
        self.t+=dt

    def courir(self,allure,v,ips,duree=5.,sol=PLAT,ik=False,glisse=0.):
        """Avance vers les x croissants. Rend les vrais contacts, (instant, pied), et remplit « echos ».

        Sans IK, les pieds suivent la capsule. Avec IK, un pied posé reste à la hauteur du sol sous lui.
        « glisse » est la part de la vitesse à laquelle un pied posé dérape.
        """
        T,A=allure['duree'],allure['appui']
        foulee=v*T
        depart,debut=self.heros.lieu.x,self.t
        dt=1./ips
        for i in range(round(duree*ips)):
            t=self.t-debut
            x=v*t
            base=sol(x)
            pieds=[]
            for k in (0,1):
                phase=t/T+.5*k+.4
                c=math.floor(phase)
                f=phase-c
                pose=v*(c-.5*k-.4)*T+foulee*A/2.
                derape=glisse*v*T
                if f<A:px,sous=pose+derape*f,sol(pose)
                else:
                    q=(f-A)/(1.-A)
                    q=q*q*(3.-2.*q)
                    px=pose+derape*A+(foulee-derape*A)*q
                    sous=sol(pose)*(1.-q)+sol(pose+foulee)*q
                h=hauteur(allure,f)
                z=max(sous+h,sol(px)) if ik else base+h
                pieds.append(u.Vector(depart+px,-218.+(12. if k else -12.),7919.-DEMI+z+CHEVILLE))
            self.heros.lieu=u.Vector(depart+x,-218.,7919.+base)
            self.heros.vitesse=u.Vector(v,0.,0.)
            self.pieds(*pieds)
            self.pas(dt)
        return sorted((debut+(c-.5*k-.4)*T,k) for k in (0,1) for c in range(int(duree/T)+3))

    def entendus(self):
        return [(t,0 if lieu.y<-218. else 1) for t,lieu,*_ in self.echos]

    def juger(self,vrais,debut,fin):
        """Chaque vrai contact de la fenêtre s'entend une seule fois, du bon pied. Rend les retards en ms."""
        entendus=self.entendus()
        retards=[]
        for t,pied in vrais:
            if not debut<=t<=fin:continue
            proches=[(e-t)*1000. for e,p in entendus if p==pied and abs(e-t)<.2]
            self.assertEqual(len(proches),1,(round(t,3),pied,proches))
            retards+=proches
        self.assertGreater(len(retards),4)
        cotes=[p for t,p in entendus if debut<=t<=fin]
        self.assertTrue(all(a!=b for a,b in zip(cotes,cotes[1:])),cotes)
        self.assertLessEqual(abs(len(cotes)-len(retards)),1)
        return retards


class Pieds(Scene):
    def test_foulees_sur_le_plat(self):
        """Marche, course et course rapide : un son par contact, moins de deux images après et jamais 25 ms avant."""
        for nom,allure,v in (('marche',MARCHE,160.),('course',COURSE,436.),('rapide',COURSE,600.)):
            for ips,tot,tard in ((20,-10.,50.),(60,-25.,6.),(144,-20.,-3.)):
                for glisse in (0.,.35):
                    with self.subTest(allure=nom,ips=ips,glisse=glisse):
                        self.setUp()
                        r=self.juger(self.courir(allure,v,ips,glisse=glisse),1.,4.7)
                        self.assertGreaterEqual(min(r),tot)
                        self.assertLessEqual(max(r),tard)

    def test_marches_et_pentes(self):
        for terrain,sol in (('montée',MONTER),('descente',DESCENDRE),('+15°',pente(15)),('-15°',pente(-15)),('-25°',pente(-25))):
            for allure,v in ((MARCHE,160.),(COURSE,436.)):
                for ips,limite in ((20,130.),(60,75.),(144,75.)):
                    for ik in (False,True):
                        if ik and allure is MARCHE and terrain=='montée':continue
                        with self.subTest(terrain=terrain,v=v,ips=ips,ik=ik):
                            self.setUp()
                            r=self.juger(self.courir(allure,v,ips,sol=sol,ik=ik),1.,4.7)
                            self.assertLessEqual(max(map(abs,r)),limite)

    def test_escalier_monte_en_marchant(self):
        """Cas le moins précis, avec l'IK : le compte reste juste, le son peut tarder d'un quart de seconde."""
        for ips in (20,60,144):
            self.setUp()
            vrais=self.courir(MARCHE,160.,ips,sol=MONTER,ik=True)
            attendu=sum(1.<=t<=4.7 for t,_ in vrais)
            entendu=sum(1.<=t<=4.7 for t,_ in self.entendus())
            self.assertLessEqual(abs(attendu-entendu),1,ips)

    def immobile(self,ips,duree,gauche=0.,balance=0.):
        for i in range(round(duree*ips)):
            self.heros.vitesse=u.Vector()
            z=7919.-DEMI+CHEVILLE
            x=self.heros.lieu.x
            h=balance*math.sin(3.*self.t)
            self.pieds(u.Vector(x,-230.,z+gauche+h),u.Vector(x+20.,-206.,z-h))
            self.pas(1./ips)

    def test_arret_et_reprise(self):
        for ips in (20,60,144):
            with self.subTest(ips=ips):
                self.setUp()
                self.immobile(ips,1.,balance=1.5)
                self.assertEqual(self.echos,[],'le souffle ne fait pas de bruit')
                self.courir(COURSE,436.,ips,2.)
                n=len(self.echos)
                self.assertIn(n,(5,6,7))
                fin=self.t
                self.immobile(ips,2.,balance=1.5)
                # Les pieds encore en l'air se posent, puis plus rien.
                self.assertLessEqual(len(self.echos)-n,2)
                self.assertFalse([t for t,*_ in self.echos if t>fin+.25])

    def test_attaque_sur_place(self):
        """Trois appuis d'une attaque, sans déplacement du héros : pied levé de 14 cm, avancé ou non."""
        for ips in (20,60,144):
            for avance in (0.,45.):
                with self.subTest(ips=ips,avance=avance):
                    self.setUp()
                    self.immobile(ips,.5)
                    poses=[]
                    x0=self.heros.lieu.x
                    debut=self.t
                    for i in range(round(3.*ips)):
                        t=self.t-debut
                        n=min(2,int(t))
                        q=min(1.,max(0.,(t-n-.3)/.36))
                        x=x0+avance*(n+q*q*(3.-2.*q)-3.*(n==2 and t>=2.99))
                        z=7919.-DEMI+CHEVILLE
                        self.pieds(u.Vector(x,-230.,z+14.*math.sin(math.pi*q)),u.Vector(x0,-206.,z))
                        self.pas(1./ips)
                    poses=[debut+n+.66 for n in range(3)]
                    self.assertEqual([p for _,p in self.entendus()],[0,0,0])
                    for (t,_),vrai in zip(self.entendus(),poses):
                        self.assertLess(abs(t-vrai),.055 if ips==20 else .04)

    def suivre(self,hauteurs,dt=.01,lent=True):
        """Hauteurs successives d'un seul pied. Rend le numéro des images où il se pose."""
        pied=o.Appui()
        return [i for i,h in enumerate(hauteurs) if pied.lire(dt,h,0.,lent if isinstance(lent,bool) else lent(i)) is not None]

    def test_pied_qui_tremble(self):
        """Dix battements par seconde pendant une attaque ne font pas dix pas."""
        poses=self.suivre([8.*abs(math.sin(math.pi*i/10.)) for i in range(200)])
        self.assertTrue(poses)
        self.assertTrue(all(b-a>=17 for a,b in zip(poses,poses[1:])),poses)

    def test_pied_pose_doucement(self):
        """Un pied qui a volé puis descend droit à 1,5 m/s ne sonne qu'en bas."""
        h=[0.]*10+[24.]*20+[24.-1.5*i for i in range(1,17)]+[0.]*20
        poses=self.suivre(h,lent=lambda i:not 10<=i<30)
        self.assertEqual(len(poses),1)
        self.assertLess(h[poses[0]],6.)

    def test_repos_reappris(self):
        """Arrivé sur une marche, ou remonté d'un creux, un pied levé sur place s'entend de nouveau."""
        saut=[14.*math.sin(math.pi*i/30.) for i in range(31)]
        marche=[0.]*10+[24.]*10+[24.-i for i in range(9)]+[16.]*30+[16.+v for v in saut]+[16.]*10
        poses=self.suivre(marche,lent=lambda i:not 10<=i<20)
        self.assertEqual(len(poses),2,'la marche, puis le pas sur place')
        creux=[0.]*5+[-16.]*5+[0.]*900+saut+[0.]*10
        self.assertEqual(len([i for i in self.suivre(creux) if i>910]),1)

    def test_deux_pieds_ensemble(self):
        """Un bond d'attaque pose les deux pieds à la fois : un seul son."""
        self.immobile(60,.5)
        z=7919.-DEMI+CHEVILLE
        for i in range(31):
            h=z+14.*math.sin(math.pi*min(1.,i/24.))
            self.pieds(u.Vector(0.,-230.,h),u.Vector(0.,-206.,h))
            self.pas(1/60)
        self.assertEqual(len(self.echos),1)

    def test_pied_en_l_air_au_changement(self):
        """Changer de voie ou de vue pendant une foulée ne finit pas le pas de l'ancien corps."""
        z=7919.-DEMI+CHEVILLE
        def lever():
            self.setUp()
            self.immobile(60,.5)
            for i in range(12):
                self.pieds(u.Vector(0.,-230.,z+2.*i),u.Vector(0.,-206.,z))
                self.pas(1/60)
        lever()
        self.immobile(60,.5)
        self.assertEqual(len(self.echos),1,'sans changement, ce pied se pose')
        lever()
        self.role=self.s.galerie.actor=u.Actor('Avatar_Yin')
        self.s.galerie.active='Yin'
        self.immobile(60,.5)
        self.assertEqual(self.echos,[])
        lever()
        self.s.first=True
        self.immobile(60,.5)
        self.s.first=False
        self.immobile(60,.5)
        self.assertEqual(self.echos,[])

    def test_portrait(self):
        """Le portrait montre le corps : ses vrais pieds comptent, même si la partie se joue en vue subjective."""
        self.s.first=self.s.portrait=True
        self.juger(self.courir(COURSE,436.,60),1.,4.7)
        self.assertEqual({lieu.y for _,lieu,*_ in self.echos},{-230.,-206.})

    def test_huit_images_par_seconde(self):
        """Trop peu d'images pour suivre un pied : la cadence prend le relais, sans pas perdu ni doublé."""
        for allure,v,rythme in ((COURSE,436.,2.77),(MARCHE,160.,2.)):
            self.setUp()
            self.courir(allure,v,8.,6.)
            self.assertLessEqual(abs(len(self.echos)-6.*rythme),1)
            cotes=[c for _,c in self.entendus()]
            self.assertTrue(all(a!=b for a,b in zip(cotes,cotes[1:])))

    def test_pied_qui_traine(self):
        """Un glissement de 5 cm, sans vrai lever, reste muet."""
        self.immobile(60,.5)
        for i in range(180):
            z=7919.-DEMI+CHEVILLE
            self.pieds(u.Vector(self.heros.lieu.x+40.*math.sin(i*.1),-230.,z+5.*abs(math.sin(i*.1))),
                       u.Vector(self.heros.lieu.x,-206.,z))
            self.pas(1/60)
        self.assertEqual(self.echos,[])

    def test_vue_subjective(self):
        """La galerie ne mène plus le corps caché : il court sur place. Les pas suivent la vitesse, pas lui."""
        self.s.first=True
        for v,attendu in ((0.,0),(160.,2.),(436.,2.77),(600.,3.23)):
            self.echos.clear()
            for i in range(300):
                self.heros.vitesse=u.Vector(0.,v,0.)
                h=[7823.+CHEVILLE+hauteur(COURSE,i/60/.62+.5*k) for k in (0,1)]
                x=self.heros.lieu.x
                self.pieds(u.Vector(x,-230.,h[0]),u.Vector(x,-206.,h[1]))
                self.pas(1/60)
            self.assertLessEqual(abs(len(self.echos)-5.*attendu),1,v)
            cotes=[lieu.x-self.heros.lieu.x for _,lieu,*_ in self.echos]
            self.assertTrue(all(abs(abs(c)-13.)<.01 for c in cotes))
            self.assertTrue(all(a*b<0 for a,b in zip(cotes,cotes[1:])))
        # Le portrait remontre le corps : ses pieds comptent de nouveau, et ils sont immobiles.
        self.s.portrait=True
        self.echos.clear()
        self.immobile(60,2.)
        self.assertEqual(self.echos,[])

    def test_corps_fige_et_images_rares(self):
        z=7919.-DEMI+CHEVILLE
        for dt,nom in ((1/60,'pose non calculée'),(.12,'8 images par seconde')):
            with self.subTest(nom):
                self.setUp()
                duree=0.
                while duree<5.:
                    self.heros.vitesse=u.Vector(436.,0.,0.)
                    self.pieds(u.Vector(0.,-230.,z),u.Vector(0.,-206.,z))
                    self.pas(dt)
                    duree+=dt
                self.assertLessEqual(abs(len(self.echos)-5*2.77),1.5)

    def test_saut_et_reception(self):
        self.immobile(60,.5)
        chute=N(oui=False)
        self.heros.character_movement.is_falling=lambda:chute.oui
        def voler(vz,duree):
            chute.oui=True
            for _ in range(round(duree*60)):
                self.heros.vitesse=u.Vector(0.,0.,vz)
                self.pas(1/60)
                vz-=980./60
            chute.oui=False
            self.immobile(60,.5)
        voler(420.,.8)
        self.assertEqual([s.nom.rsplit('_',1)[0] for s in u.BREFS if 'Armure' not in s.nom],
                         ['S_Astra_Pas_Pierre','S_Astra_Reception_Pierre'])
        petit=self.echos[-1][3]
        # Quitter un muret sans élan : ni appel, ni bruit sous 150 cm/s. Une vraie chute sonne plus fort.
        n=len(self.echos)
        voler(0.,.1)
        self.assertEqual(len(self.echos),n)
        voler(0.,1.1)
        self.assertEqual(len(self.echos),n+1)
        self.assertGreater(self.echos[-1][3],petit)
        self.assertLessEqual(self.echos[-1][3],1.)
        # Les sons du saut partent du sol, quelle que soit la taille du personnage.
        self.assertTrue(all(e[1].z==7919.-DEMI for e in self.echos))

    def poser_apres(self,vz,images):
        """Un pied en l'air au départ d'une chute, posé « images » après l'arrivée."""
        z=7919.-DEMI+CHEVILLE
        chute=N(oui=False)
        self.heros.character_movement.is_falling=lambda:chute.oui
        self.immobile(60,.5)
        def image(h):
            self.pieds(u.Vector(0.,-230.,z+h),u.Vector(0.,-206.,z))
            self.pas(1/60)
        for i in range(10):image(2.*i)
        chute.oui=True
        self.heros.vitesse=u.Vector(0.,0.,vz)
        for _ in range(4):image(18.)
        chute.oui=False
        self.heros.vitesse=u.Vector()
        for i in range(images):image(18.*(1.-i/images))
        for _ in range(20):image(0.)
        return [e[3] for e in self.echos]

    def test_petit_ressaut(self):
        """Descendre un trottoir en courant ne mange pas le pas, et une vraie chute ne le double pas."""
        self.assertEqual(len(self.poser_apres(-60.,8)),1)
        for images in (8,14):
            self.setUp()
            self.assertEqual(len(self.poser_apres(-400.,images)),1)

    def test_jambes_en_l_air(self):
        """Pédaler pendant un saut ne fait aucun pas."""
        self.heros.character_movement.is_falling=lambda:True
        self.heros.vitesse=u.Vector(300.,0.,-50.)
        z=7919.-DEMI+CHEVILLE
        for i in range(120):
            self.pieds(*(u.Vector(0.,y,z+max(0.,20.*math.sin(i*.2+d))) for y,d in ((-230.,0.),(-206.,math.pi))))
            self.pas(1/60)
        self.assertEqual(self.echos,[])

    def test_pieds_ramenes_a_la_reception(self):
        """Les genoux amortissent : un pied relevé puis reposé dans la foulée de la chute reste muet."""
        z=7919.-DEMI+CHEVILLE
        self.poser_apres(-400.,1)
        self.setUp()
        chute=N(oui=True)
        self.heros.character_movement.is_falling=lambda:chute.oui
        self.heros.vitesse=u.Vector(0.,0.,-400.)
        self.pas(1/60)
        chute.oui=False
        self.heros.vitesse=u.Vector()
        for h in (0.,0.,8.,9.,4.,0.,0.,0.):
            self.pieds(u.Vector(0.,-230.,z+h),u.Vector(0.,-206.,z))
            self.pas(1/60)
        self.assertEqual(len(self.echos),1)

    def test_autre_voie(self):
        """Nouveau corps, nouveaux pieds : aucun pas fantôme, et chaque voie a son poids."""
        niveaux={}
        for voie in ('Kwang','Yin','Voyageur',None):
            self.setUp()
            self.s.galerie.active=voie
            if voie is None:self.role.skeletal_mesh_component=self.heros.mesh
            self.courir(COURSE,436.,60,2.)
            niveaux[voie]=max(e[3] for e in self.echos)
            self.assertEqual(any('Armure' in s.nom for s in u.BREFS),voie!='Yin')
        self.assertGreater(niveaux['Kwang'],niveaux['Voyageur'])
        self.assertGreater(niveaux['Voyageur'],niveaux['Yin'])
        self.assertAlmostEqual(niveaux[None],niveaux['Voyageur'],delta=.02)
        n=len(self.echos)
        autre=u.Actor('Avatar_Yin')
        autre.skeletal_mesh_component.os={'foot_l':u.Vector(0,0,8000.),'foot_r':u.Vector(0,0,7800.)}
        self.s.galerie.active,self.s.galerie.actor=('Yin',autre)
        self.heros.vitesse=u.Vector()
        for _ in range(30):self.pas(1/60)
        self.assertEqual(len(self.echos),n)

    def test_deplacement_force(self):
        """Un script ou un retour en jeu déplace le héros d'un coup : ce n'est pas un pas."""
        self.immobile(60,.5)
        self.heros.lieu=u.Vector(-11575.,1250.,7950.)
        self.immobile(60,.5)
        self.assertEqual(self.echos,[])


class Matieres(Scene):
    def test_noms_du_quai(self):
        for materiau,maille,attendu in (
                ('M_Quai_gneiss_Maree','SolDesNoms','Pierre'),('MI_Maree_limestone','Parvis','Pierre'),
                ('MI_Relief_plank2','EstacadeNord','Bois'),('MI_Relief_oak','Halle','Bois'),
                ('MI_Rive_LattesBraise','MaisonBraise','Bois'),('MI_Rive_MoellonBrume','MaisonBrume','Pierre'),
                ('MI_fur','MaisonBraise','Bois'),('MI_Prairie_terre','CiteHaute','Terre'),
                ('MI_Detail_grass','Prairie','Terre'),('MI_Detail_grass','Parvis','Terre'),('MI_chemin','Bassin','Terre'),
                # Sous la pluie, le ciel remplace le matériau de la rue par une copie sans nom utile.
                ('MaterialInstanceDynamic_3','SolDesNoms','Pierre'),('','EstacadeNord','Bois'),('','','Pierre'),
                (None,None,'Pierre')):
            self.assertEqual(o.surface(materiau,maille),attendu,(materiau,maille))

    def test_trace_sous_le_pied(self):
        """La matière vient du triangle touché, avec la collision détaillée, sans voir le héros lui-même."""
        zones=[(-1e9,'SolDesNoms','M_Quai_gneiss_Maree'),(-13800.,'EstacadeNord','MI_Relief_plank'),
               (-13200.,'Prairie','MI_Detail_grass'),(-12600.,None,None)]
        def sol(x,y,haut,bas):
            maille,materiau=[z[1:] for z in zones if x>=z[0]][-1]
            return u.HitResult(7823.,maille,materiau) if maille and bas<7823.<haut else None
        u.SOL=sol
        self.courir(COURSE,436.,60,5.5)
        entendus={}
        for _,lieu,matiere,*_ in self.echos:entendus.setdefault([z[1] for z in zones if lieu.x>=z[0]][-1],set()).add(matiere)
        self.assertEqual(entendus,{'SolDesNoms':{'Pierre'},'EstacadeNord':{'Bois'},'Prairie':{'Terre'},None:{'Pierre'}})
        haut,bas,canal,complexe,ignores=u.TRACES[0]
        self.assertTrue(complexe)
        self.assertEqual(ignores,(self.heros,self.role))
        self.assertEqual(len(u.TRACES),len(self.echos),'un tracé par pas, pas un par image')

    def test_sans_triangle(self):
        """Un objet qui ne donne pas de triangle garde le nom de son modèle."""
        u.SOL=lambda *a:u.HitResult(7823.,'EstacadeNord','MI_Detail_grass',-1)
        self.assertEqual(self.sons.pas.sol(u.Vector()),'Bois')

    def test_sol_mouille(self):
        for mouille,sol,attendu in ((0.,'SolDesNoms',0),(1.,'SolDesNoms',1),(1.,'Prairie',1)):
            self.setUp()
            u.SOL=lambda *a:u.HitResult(7823.,sol,'')
            self.sons.pas.poser(u.Vector(),.8,'Yin',mouille=mouille)
            eau=[s.volume for s in u.BREFS if 'Mouille' in s.nom]
            self.assertEqual(len(eau),attendu)
            # À puissance égale : le pas mouillé remplace le pas sec, il ne s'y ajoute pas.
            self.assertAlmostEqual(math.hypot(*(s.volume for s in u.BREFS)),.8)
            if eau:self.assertAlmostEqual(eau[0],.8*math.sin(o.EAU['Terre' if sol=='Prairie' else 'Pierre']*math.pi/2))

    def test_profil_faible_sans_armure(self):
        self.sons.pas.poser(u.Vector(),.8,'Kwang',armure=False)
        self.assertEqual(len(u.BREFS),1)


class Banque(Scene):
    def test_table(self):
        self.assertEqual(o.asset('Pas_Pierre',0),'S_Astra_Pas_Pierre_01')
        self.assertEqual(o.asset('Foyer'),'S_Astra_Foyer')
        self.assertEqual({o.attenuation(k) for k in o.BANQUE},{'ATT_Astra_'+k for k in o.PORTEES})
        self.assertTrue(set(o.BOUCLES)<=set(o.BANQUE))
        self.assertEqual({l.son for l in o.LITS},set(o.BOUCLES))
        for m in o.SEMIS:self.assertLess(m.portee,o.PORTEES[o.FAMILLE[m.son.partition('_')[0]]][0],m.son)
        for sol in {s for s,_ in o.MATIERES}|{s for _,s in o.MAILLAGES}:
            self.assertIn('Pas_'+sol,o.BANQUE)
            self.assertIn('Reception_'+sol,o.BANQUE)

    def test_tirage(self):
        t=o.Tirage(3)
        for n in (2,3,12):
            suite=[t.tirer(n,n) for _ in range(40*n)]
            self.assertTrue(all(a!=b for a,b in zip(suite,suite[1:])))
            self.assertTrue(all(sorted(suite[i:i+n])==list(range(n)) for i in range(0,len(suite),n)))
        self.assertEqual({t.tirer('seul',1) for _ in range(5)},{0})
        sacs=[tuple(t.tirer('Pas',12) for _ in range(12)) for _ in range(5)]
        self.assertEqual(len(set(sacs)),5,'aucun ordre ne revient')

    def test_chargement_par_image(self):
        """Un son par image. Tout est prêt en deux secondes, avant la sortie du menu."""
        self.assertEqual(len(self.sons.sortie.sons),0)
        self.sons.sortie.preparer()
        self.assertEqual(len(self.sons.sortie.sons),1)
        for _ in range(sum(o.BANQUE.values())+5):self.sons.sortie.preparer()
        self.assertEqual(len(self.sons.sortie.sons),sum(o.BANQUE.values()))
        self.assertLess(sum(o.BANQUE.values())/60.,2.)
        self.assertEqual(u.journal,[])

    def vivre(self,duree,dt=1/30,grade='Épique',pluie=0.,brume=0.):
        """Fait vivre le port. Comme le moteur, la doublure rend un son isolé au bout de quelques secondes."""
        for _ in range(round(duree/dt)):
            n=len(u.SONS)
            self.air.avancer(dt,pluie,brume,mouiller(self.air.mouille,pluie,dt))
            self.sons.avancer(dt,self.air,grade)
            self.t+=dt
            self.fins+=[(self.t+6.,s) for s in u.SONS[n:] if s.nom.removeprefix('S_Astra_') not in o.BOUCLES]
            while self.fins and self.fins[0][0]<self.t:self.fins.pop(0)[1].finir()

    def test_sons_absents(self):
        """Sans les fichiers, le port se tait, le dit une fois et n'interroge jamais l'éditeur."""
        self.addCleanup(setattr,u,'CONTENU',u.CONTENU)
        u.CONTENU='/nulle/part'
        self.sons=o.Sons(self.s)
        self.vivre(6.,pluie=1.)
        self.sons.pas.poser(u.Vector(),1.,'Kwang',mouille=1.)
        self.assertEqual((u.SONS,u.BREFS),([],[]))
        self.assertEqual([t for t,_ in u.journal],['avis'])
        self.assertIn('Pas_Pierre',u.journal[0][1])
        self.sons.fermer()

    def test_sans_attenuation(self):
        """Un son sans atténuation s'entendrait sur toute la carte : il se tait."""
        poser_sons(self,sauf=('ATT_',))
        self.sons=o.Sons(self.s)
        self.vivre(8.,pluie=1.)
        self.assertEqual((u.SONS,u.BREFS),([],[]))
        self.assertIn('ATT_Astra_Lieu',self.sons.bilan()['absents'])

    def en_boucle(self):
        return [s for s in u.SONS if s.nom.removeprefix('S_Astra_') in o.BOUCLES and not s.arrete]

    def test_boucles_par_profil(self):
        for grade,(_,nombre,_) in o.ECOUTE.items():
            self.setUp()
            self.vivre(4.,grade=grade,pluie=1.)
            actives=self.en_boucle()
            self.assertLessEqual(len(actives),nombre)
            self.assertGreaterEqual(len(actives),min(nombre,5),grade)
            self.assertTrue(all(s.reglage and s.seul for s in actives))
            memes=[s.debut for s in actives if s.nom.endswith('Ressac_Ponton')]
            self.assertEqual(len(set(memes)),len(memes),'deux ressacs à l’unisson')
        # Un grade inconnu, dont « Origine », vaut le profil Épique.
        self.setUp()
        self.vivre(4.,grade='Origine',pluie=1.)
        self.assertEqual(self.sons.bilan()['boucles'],len(self.en_boucle()))

    def test_boucle_suit_le_heros(self):
        self.vivre(4.)
        foyer=lambda:[s for s in self.en_boucle() if s.nom.endswith('Foyer')]
        ressac=lambda:max(s.volume for s in self.en_boucle() if s.nom.endswith('Ressac_Ponton'))
        dehors=ressac()
        self.assertTrue(foyer())
        # Le repère du jeu : y vers le nord, y d'Unreal vers le sud.
        self.assertTrue(all(s.lieu.y>0 for s in self.en_boucle() if s.nom.endswith('Ressac_Ponton')))
        self.assertTrue(all(s.lieu.y<0 for s in foyer()))
        self.s.indoor='MaisonBraise'
        self.heros.lieu=u.Vector(-15370.,-1255.,7919.)
        self.vivre(4.)
        self.assertAlmostEqual(ressac(),.6*dehors,delta=.12)
        self.assertAlmostEqual(max(s.volume for s in foyer()),.85,delta=.01)
        # Loin du port, tout se tait et rien ne reste ouvert.
        self.s.indoor=None
        self.heros.lieu=u.Vector(9000.,4000.,7919.)
        self.vivre(8.)
        self.assertEqual((self.en_boucle(),self.sons.boucles),([],{}))
        self.heros.lieu=u.Vector(-15000.,-218.,7919.)
        self.vivre(3.)
        self.assertGreater(len(self.en_boucle()),3)

    def test_volume_progressif(self):
        """Aucun saut de volume, et aucun envoi inutile quand rien ne change."""
        self.vivre(1/60,dt=1/60)
        son=next(s for s in u.SONS if s.nom.endswith('Ressac_Ponton'))
        niveaux=[]
        for _ in range(240):
            self.vivre(1/60,dt=1/60)
            niveaux.append(son.volume)
        self.assertLess(max(b-a for a,b in zip(niveaux,niveaux[1:])),.06)
        self.assertLess(niveaux[0],.1)
        self.assertGreater(niveaux[-1],.6)

    def test_boucle_reprise_par_le_moteur(self):
        self.vivre(3.)
        n=len(self.en_boucle())
        perdu=self.en_boucle()[0]
        perdu.finir()
        total=len(u.SONS)
        self.vivre(.5)
        self.assertEqual(len(self.en_boucle()),n-1,'pas de relance à chaque image')
        self.vivre(3.)
        self.assertEqual(len(self.en_boucle()),n)
        self.assertEqual([t for t,_ in u.journal if t!='info'],[])

    def test_moteur_qui_refuse(self):
        """Un son refusé par le moteur n'est pas redemandé à chaque image."""
        demandes=[]
        with patch.object(u.GameplayStatics,'spawn_sound_at_location',staticmethod(lambda *a:demandes.append(a))):
            self.vivre(4.)
        self.assertLess(sum(a[1].get_name().endswith('Foyer') for a in demandes),12)

    def test_bruits_isoles(self):
        """Dix minutes au milieu du quai : des bruits espacés, à portée, jamais deux fois du même endroit de suite."""
        self.heros.lieu=u.Vector(-15260.,-218.,7919.)
        self.vivre(600.,dt=.1)
        isoles=[s for s in u.SONS if s.nom.removeprefix('S_Astra_').rsplit('_',1)[0] in ('Bois_Corde','Amarre','Lanterne')]
        for nom,mini,maxi in (('Bois_Corde',35,110),('Amarre',20,70),('Lanterne',5,75)):
            suite=[s for s in isoles if nom in s.nom]
            self.assertTrue(mini<len(suite)<maxi,(nom,len(suite)))
            self.assertTrue(all(a.nom!=b.nom for a,b in zip(suite,suite[1:])),nom)
            self.assertTrue(all(tuple(a.lieu)!=tuple(b.lieu) for a,b in zip(suite,suite[1:])),nom)
            portee=o.PORTEES[o.FAMILLE[nom.partition('_')[0]]][0]
            self.assertTrue(all(math.dist(s.lieu,self.heros.lieu)<portee*100. for s in suite))
        self.assertFalse([s for s in u.SONS if 'Goutte' in s.nom],'aucune goutte par temps sec')
        self.assertFalse([s for s in u.SONS if 'Primordial' in s.nom],'ce moment appartient à l’histoire')
        self.assertLess(self.sons.bilan()['tenus'],12)

    def test_gouttieres(self):
        self.heros.lieu=u.Vector(-15700.,-600.,7919.)
        self.vivre(20.,pluie=1.)
        n=sum('Goutte' in s.nom for s in u.SONS)
        self.assertGreater(n,10)
        self.vivre(60.)
        milieu=sum('Goutte' in s.nom for s in u.SONS)
        self.assertGreater(milieu,n+5,'les toits s’égouttent encore après la pluie')
        self.vivre(30.)
        self.assertEqual(sum('Goutte' in s.nom for s in u.SONS),milieu)

    def cloches(self):
        return [s for s in u.SONS if 'Cloche' in s.nom]

    def test_cloche(self):
        self.vivre(12.)
        for phase,attendu in (('Crépuscule',1),('Nuit',1),('Aube',2),('Jour',2)):
            self.horloge.phase=phase
            self.vivre(12.)
            self.assertEqual(len(self.cloches()),attendu,phase)
        self.vivre(12.,brume=.4)
        self.assertEqual(len(self.cloches()),2)
        self.vivre(2.,brume=.6)
        self.assertEqual(len(self.cloches()),3)
        self.vivre(12.,brume=.9)
        self.assertEqual(len(self.cloches()),4,'deux coups pour entrer')
        self.vivre(12.,brume=.3)
        self.assertEqual(len(self.cloches()),4,'la brume hésite sans que la cloche sonne')
        self.vivre(12.,brume=.1)
        self.assertEqual(len(self.cloches()),7,'trois pour repartir')
        # Le phare est à l'ouest du héros, en hauteur.
        self.assertEqual(tuple(self.cloches()[0].lieu),(-17520.,-270.,9050.))

    def test_cloche_espacee(self):
        c=o.Cloche()
        coups=[]
        t=0.
        for i in range(20000):
            t+=.02
            if c.avancer(.02,'Jour',.5+.5*math.sin(t/3.)):coups.append(t)
        ecarts=[b-a for a,b in zip(coups,coups[1:])]
        self.assertGreater(min(ecarts),o.ESPACE-.05)
        suites,n=[],1
        for e in ecarts:
            if e<o.ESPACE+.1:n+=1
            else:suites.append(n);n=1
        self.assertLessEqual(max(suites),3,'le treizième coup appartient à l’histoire')

    def test_primordial(self):
        self.vivre(3.)
        ressac=next(s for s in u.SONS if s.nom.endswith('Ressac_Ponton'))
        plein=ressac.volume
        self.assertIn('Primordial_Pas',self.sons.primordial().nom)
        self.vivre(2.)
        self.assertAlmostEqual(ressac.volume,plein,delta=.1)
        self.assertEqual(self.sons.primordial(arret=True).nom,'S_Astra_Primordial_Arret')
        self.vivre(5.)
        self.assertLess(ressac.volume,.2*plein)
        self.vivre(12.)
        self.assertAlmostEqual(ressac.volume,plein,delta=.15)

    def test_a_l_abri(self):
        """Dans une maison, sous l'averse, les pas restent secs et le ressac recule."""
        self.heros.vitesse=u.Vector(436.,0.,0.)
        self.s.first=True
        self.vivre(6.,pluie=1.)
        self.assertTrue([s for s in u.BREFS if 'Mouille' in s.nom])
        u.BREFS.clear()
        self.s.indoor='MaisonBraise'
        self.vivre(3.,pluie=1.)
        self.assertTrue(u.BREFS)
        self.assertFalse([s for s in u.BREFS if 'Mouille' in s.nom])

    def test_ouverture_a_l_aube(self):
        self.horloge.phase='Aube'
        self.vivre(30.)
        self.assertEqual(self.cloches(),[],'la cloche sonne le passage à l’aube, pas l’arrivée du joueur')

    def test_menu_ouvert(self):
        """Le port vit derrière le menu des voies, mais personne n'y marche."""
        self.s.galerie.opened=True
        self.heros.vitesse=u.Vector(436.,0.,0.)
        self.vivre(3.)
        self.assertTrue(self.en_boucle())
        self.assertEqual(u.BREFS,[])

    def test_fermeture(self):
        self.vivre(20.,pluie=1.)
        self.sons.primordial()
        self.assertTrue(self.sons.sortie.tenus and self.sons.boucles)
        # Un son que le moteur a déjà repris n'empêche pas de couper les autres.
        self.sons.sortie.tenus[0].finir()
        self.sons.fermer()
        self.assertTrue(all(s.arrete for s in u.SONS))
        n=len(u.SONS)
        self.vivre(5.,pluie=1.)
        self.sons.fermer()
        self.assertEqual(len(u.SONS),n)
        self.assertEqual([t for t,_ in u.journal if t!='info'],[])

    def test_monde_deja_detruit(self):
        """Plus aucun appel aux composants d'un monde détruit, même si l'un d'eux semble encore valide."""
        self.vivre(5.)
        touches=[]
        with patch.object(u.Son,'stop',lambda s:touches.append(s)):self.sons.fermer(True)
        self.assertEqual(touches,[])
        self.assertEqual((self.sons.boucles,self.sons.sortie.tenus,u.journal),({},[],[]))


class Meteo(unittest.TestCase):
    def test_air(self):
        a=o.Air()
        for i in range(60*60):
            a.avancer(1/60,1.,0.,.9)
            self.assertTrue(0.<=a.vent<=1.)
        self.assertEqual((a.mouille,a.gouttiere),(.9,1.),'le sol mouillé est celui du ciel')
        fort=a.vent
        for i in range(60*45):a.avancer(1/60,0.,0.,.5)
        self.assertEqual((a.mouille,a.gouttiere),(.5,0.))
        sec,averse=o.Air(),o.Air()
        sec.avancer(3.,0.,0.,0.)
        averse.avancer(3.,1.,0.,1.)
        self.assertGreater(averse.vent,sec.vent+.2,'l’averse amène du vent')
        vents=[]
        for i in range(6000):
            a.avancer(.1,0.,0.,0.)
            vents.append(a.vent)
        self.assertGreater(max(vents)-min(vents),.25,'le vent varie')
        self.assertLess(max(vents),fort+.3)

    def test_abri(self):
        s=N(indoor=None,atelier=N(enabled=False),collection=N(enabled=False))
        self.assertFalse(o.abrite(s,-144.,2.2,79.))
        self.assertTrue(o.abrite(s,-139.,11.,79.),'la banque')
        self.assertTrue(o.abrite(s,-144.,2.2,60.))
        self.assertTrue(o.abrite(N(indoor='MaisonBraise',atelier=s.atelier,collection=s.collection),-153.7,12.5,79.))


if __name__=='__main__':unittest.main()
