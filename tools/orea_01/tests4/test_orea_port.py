"""Vie du port : ce qui la porte peut manquer ou casser, le quai s'ouvre, se joue et se ferme quand même."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType,SimpleNamespace as N
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).parent))
import moteur_quai as u
import orea_port
from banc_quai import Banc,jeu,poser_sons


def partie(classe,panne=(),sans=()):
    """Module d'essai : note chaque appel dans « vecu », et lève dans ceux que « panne » nomme."""
    vecu=[]
    def appel(nom):
        def f(self,*a):
            vecu.append((nom,*a))
            if nom in panne:raise RuntimeError(classe+' '+nom)
            return dict(vu=nom)
        return f
    def creer(self,s):
        if classe=='Sons':self.pas=N(echo=None)
        appel('creer')(self,s)
    corps={k:appel(k) for k in ('avancer','fermer','bilan') if k not in sans}
    if classe=='Effets' and 'pas' not in sans:corps['pas']=appel('pas')
    m=ModuleType(classe)
    setattr(m,classe,type(classe,(),{'__init__':creer,**corps}))
    return m,vecu


def avis():return [t for genre,t in u.journal if genre!='info']


class Essai(unittest.TestCase):
    def setUp(self):
        u.journal.clear()
        self.s=N(ciel=N(wet=.8,grade='Moyen',clock=N(mist=lambda:.3,phase='Jour')))

    def port(self,sons=(),effets=(),**modules):
        ms,self.sons=partie('Sons',*sons) if isinstance(sons,tuple) else (sons,[])
        me,self.effets=partie('Effets',*effets) if isinstance(effets,tuple) else (effets,[])
        p=patch.dict(sys.modules,{'unreal':u,'orea_sons':ms,'orea_ambiance':me})
        p.start()
        self.addCleanup(p.stop)
        return orea_port.Port(self.s)

    def noms(self,vecu):return [a[0] for a in vecu]

    def test_une_image(self):
        """Les deux parties lisent le même air, tiré du ciel, et le même profil."""
        p=self.port()
        p.avancer(.02)
        self.assertEqual(self.sons,[('creer',self.s),('avancer',.02,p.air,'Moyen')])
        self.assertEqual(self.effets,self.sons)
        self.assertEqual((p.air.pluie,p.air.brume,p.air.t),(.8,.3,.02))
        self.assertGreater(p.air.mouille,0.)
        self.assertEqual(p.bilan(),dict(sons=dict(vu='bilan'),effets=dict(vu='bilan')))
        self.assertEqual(avis(),[])

    def test_pas_et_effets(self):
        p=self.port()
        p.parties['sons'].pas.echo('ici','Bois',.5,.2)
        self.assertEqual(self.effets[-1],('pas','ici','Bois',.5,.2))

    def test_partie_absente(self):
        for nom,autre in (('sons','effets'),('effets','sons')):
            with self.subTest(nom):
                self.setUp()
                p=self.port(**{nom:None})
                p.avancer(.02)
                p.fermer()
                self.assertEqual(self.noms(getattr(self,autre)),['creer','avancer','fermer'])
                self.assertEqual(len(avis()),1)
                self.assertIn(nom+' absents du quai',avis()[0])

    def test_partie_illisible(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'orea_sons.py').write_text('class Sons\n',encoding='utf-8')
            m,vecu=partie('Effets')
            with patch.dict(sys.modules,{'unreal':u,'orea_ambiance':m}),patch.object(sys,'path',[d,*sys.path]):
                sys.modules.pop('orea_sons',None)
                p=orea_port.Port(self.s)
        p.avancer(.02)
        self.assertEqual(list(p.parties),['effets'])
        self.assertIn('SyntaxError',avis()[0])
        self.assertEqual(self.noms(vecu),['creer','avancer'])

    def test_partie_incomplete(self):
        for nom,manque in (('sons','avancer'),('sons','fermer'),('effets','pas'),('effets','avancer'),('effets','fermer')):
            with self.subTest(nom=nom,manque=manque):
                self.setUp()
                p=self.port(**{nom:((),(manque,))})
                self.assertNotIn(nom,p.parties)
                self.assertEqual(len(p.parties),1)
                self.assertEqual(len(avis()),1)
                self.assertIn('sans '+manque,avis()[0])
                p.avancer(.02)
                p.fermer()

    def test_panne_a_la_creation(self):
        for nom,autre in (('sons','effets'),('effets','sons')):
            self.setUp()
            p=self.port(**{nom:(('creer',),)})
            p.avancer(.02)
            self.assertEqual(list(p.parties),[autre])
            self.assertEqual(len(avis()),1)

    def test_panne_en_jeu(self):
        """Seule la partie en panne s'arrête, elle est fermée, et le journal le dit une fois."""
        for nom,autre in (('sons','effets'),('effets','sons')):
            with self.subTest(nom):
                self.setUp()
                p=self.port(**{nom:(('avancer',),)})
                for _ in range(5):p.avancer(.02)
                self.assertEqual(self.noms(getattr(self,nom)),['creer','avancer','fermer'])
                self.assertEqual(getattr(self,nom)[-1],('fermer',False))
                self.assertEqual(self.noms(getattr(self,autre)),['creer']+['avancer']*5)
                self.assertEqual(len(avis()),1)
                self.assertIn(nom+' arrêtés',avis()[0])

    def test_panne_d_un_pas(self):
        """Une poussière qui casse ne coupe pas le bruit des pas."""
        p=self.port(effets=(('pas',),))
        for _ in range(3):p.parties['sons'].pas.echo('ici','Pierre',.5,0.)
        self.assertEqual(self.noms(self.effets),['creer','pas','fermer'])
        self.assertEqual(list(p.parties),['sons'])
        self.assertEqual(len(avis()),1)

    def test_fermeture(self):
        for fini in (False,True):
            for panne in ((),('fermer',)):
                self.setUp()
                p=self.port(sons=(panne,))
                p.fermer(fini)
                p.fermer(fini)
                p.avancer(.02)
                self.assertEqual(self.sons[1:],[('fermer',fini)])
                self.assertEqual(self.effets[1:],[('fermer',fini)])
                self.assertEqual(len(avis()),len(panne))

    def test_tout_en_panne(self):
        p=self.port(sons=(('avancer','fermer','bilan'),),effets=(('avancer','fermer'),))
        self.assertIn('Sons bilan',p.bilan()['sons'])
        for _ in range(3):p.avancer(.02)
        self.assertEqual((p.parties,p.bilan()),({},{}))
        self.assertEqual(len(avis()),4)

    def test_ciel_illisible(self):
        p=self.port()
        del self.s.ciel.grade
        for _ in range(3):p.avancer(.02)
        self.assertEqual(self.noms(self.sons),['creer','fermer'])
        self.assertEqual(self.noms(self.effets),['creer','fermer'])
        self.assertEqual(len(avis()),1)


class Quai(Banc):
    """Le vrai jeu, les vrais sons et les vrais effets, dans la doublure du moteur."""
    def setUp(self):
        poser_sons(self)
        super().setUp()

    def plaintes(self):
        """Avis du port, des sons ou des effets. Les clips d'Astra, absents de la doublure, ont les leurs."""
        mots=('port','du quai','arrêtés','mal fermés','son ','sons ','effet')
        return [t for t in avis() if any(m in t for m in mots)]

    def a_moi(self):
        return [s for s in u.SONS if s.nom.startswith('S_Astra_')]

    def test_une_partie(self):
        """Le port vit derrière le menu, les pas viennent avec la marche, et rien ne survit à la fermeture."""
        p=self.s.port
        self.assertEqual(list(p.parties),['sons','effets'])
        self.image(150)
        self.assertTrue(self.s.galerie.opened)
        self.assertTrue(self.a_moi())
        self.assertEqual(u.BREFS,[])
        self.entrer()
        u.HEROS.vitesse=u.Vector(436.,0.,0.)
        self.image(180)
        pas=p.bilan()['sons']['pas']
        self.assertTrue(6<=pas<=9,pas)
        self.assertEqual(p.bilan()['effets']['pas'],pas)
        self.assertEqual(self.plaintes(),[])
        jeu.uninstall()
        self.assertTrue(all(s.arrete for s in u.SONS))
        self.assertEqual(self.plaintes(),[])
        self.assertEqual(self.prets()['heros'],self.initial['heros'])

    def test_changer_de_voie(self):
        """Les boucles restent les mêmes d'une voie à l'autre : ni double, ni reste."""
        self.entrer()
        self.image(120)
        n=self.s.port.bilan()['sons']['boucles']
        self.assertGreater(n,3)
        for voie in ('Two','Three','One'):
            self.touche('C')
            self.entrer(voie)
            self.image(20)
        self.assertEqual(self.s.port.bilan()['sons']['boucles'],n)
        self.assertEqual(self.plaintes(),[])

    def test_sans_interface(self):
        self.entrer()
        self.s.ui=None
        t=self.s.port.air.t
        self.image(30)
        self.assertAlmostEqual(self.s.port.air.t-t,.5,delta=.01)

    def test_pause_et_image_longue(self):
        self.entrer()
        t=self.s.port.air.t
        with patch.object(u.GameplayStatics,'is_game_paused',staticmethod(lambda w:True)):self.image(10)
        self.assertEqual(self.s.port.air.t,t)
        self.image(1,dt=9.)
        self.assertAlmostEqual(self.s.port.air.t-t,.25)

    def test_sons_repris_par_le_moteur(self):
        """Un son fini, dont le moteur a repris la mémoire, ne fait pas taire le port. Les boucles perdues repartent."""
        self.entrer()
        self.image(60)
        port,avant=self.s.port,self.a_moi()
        self.assertTrue(avant)
        for s in avant:s.valide=None
        self.image(150)
        self.assertIn('sons',port.parties)
        self.assertTrue([s for s in self.a_moi() if s not in avant],'une boucle reprise est relancée')
        self.assertEqual(self.plaintes(),[])

    def test_fin_de_jeu(self):
        """Le monde est déjà détruit : ses composants ne sont plus touchés."""
        self.image(60)
        port=self.s.port
        for s in self.a_moi():s.valide=False
        vus=[]
        port.clore=lambda nom,partie,fini:(vus.append((nom,fini)),partie.fermer(fini))
        u.EN_JEU=False
        self.image()
        self.assertIsNone(self.s)
        self.assertEqual(vus,[('sons',True),('effets',True)])
        self.assertEqual(self.plaintes(),[])

    def test_changer_de_carte(self):
        self.image(60)
        vus=[]
        self.s.port.clore=lambda nom,partie,fini:(vus.append((nom,fini)),partie.fermer(fini))
        for s in self.a_moi():s.valide=False
        ancien,u.MONDE=u.MONDE,u.World('/Game/Autre/UEDPIE_0_L_Autre.L_Autre')
        ancien.valide=False
        self.image()
        self.assertEqual(vus,[('sons',True),('effets',True)])
        self.assertEqual(self.plaintes(),[])

    def test_habitants_rendus(self):
        """Le guet rend ses habitants quand le joueur part, et n'y touche plus si le monde est détruit."""
        for fin in (False,True):
            jeu.uninstall()
            jeu.install()
            self.image(3)
            vus=[]
            self.s.guet.fermer=vus.append
            if fin:
                u.EN_JEU=False
                self.image()
                u.EN_JEU=True
            else:jeu.uninstall()
            self.assertEqual(vus,[fin])

    def test_panne_du_port(self):
        """Une panne que le port n'a pas rattrapée l'arrête, une seule fois, et il se ferme encore."""
        self.image(60)
        port,appels=self.s.port,[]
        def casse(dt):
            appels.append(dt)
            raise RuntimeError('port cassé')
        port.avancer=casse
        self.image(5)
        self.assertEqual(len(appels),1)
        self.assertEqual(sum('OREA port arrêté' in t for t in avis()),1)
        self.entrer()
        jeu.uninstall()
        self.assertTrue(all(s.arrete for s in self.a_moi()))

    def test_sans_port(self):
        """Module absent, illisible, incomplet ou en erreur : le quai s'ouvre, se joue et se ferme."""
        def leve(s):raise RuntimeError('port en erreur')
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'orea_port.py').write_text('class Port(\n',encoding='utf-8')
            for nom,remplacant in (('absent',None),('illisible',d),('incomplet',ModuleType('orea_port')),('erreur',N(Port=leve))):
                with self.subTest(nom):
                    jeu.uninstall()
                    u.journal.clear()
                    chemins=[d,*sys.path] if remplacant is d else sys.path
                    with patch.dict(sys.modules),patch.object(sys,'path',chemins):
                        if remplacant is d:sys.modules.pop('orea_port',None)
                        else:sys.modules['orea_port']=remplacant
                        jeu.install()
                        self.image(3)
                        self.assertIsNone(self.s.port)
                        self.entrer()
                        self.image(30)
                    self.assertIsNone(jeu._failed)
                    self.assertEqual(sum('OREA port silencieux' in t for t in avis()),1)
                    jeu.uninstall()
                    self.assertEqual(self.prets(),self.initial)
                    self.assertFalse([t for t in avis() if 'fermeture' in t])

    def test_fermeture_du_port_en_panne(self):
        """Un port qui casse en se fermant ne retient ni le service ni les commandes du joueur."""
        self.entrer()
        proc=self.s.game._lien.proc
        def casse(fini):raise RuntimeError('fermeture')
        self.s.port.fermer=casse
        jeu.uninstall()
        self.assertIsNotNone(proc.poll())
        self.assertEqual(self.prets(),self.initial)
        self.assertTrue(any('fermeture, port' in t for t in avis()))


if __name__=='__main__':unittest.main()
