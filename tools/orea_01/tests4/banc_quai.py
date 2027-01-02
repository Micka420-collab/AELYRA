"""Banc du quai : une fausse carte L_Quai, un vrai service local et le vrai code du jeu, image par image."""
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).parent))
import moteur_quai as u
import orea_hud
import orea_service
from orea_rules import DROPS,HOUSES

MODULES=('orea_play','orea_choix','orea_collection','orea_deco','orea_interface')
HEROS=('Kwang','Yin','Voyageur')
VEILLEURS={'Lame':(-140.42,6.7),'Courant':(-137.68,6.7),'Guet':(-157.89,1.14),
           'Phare':(-169.35,2.95),'Sylve':(-151.66,1.6),'Sondeur':(-162.55,2.79)}


def charger():
    """Importe le jeu avec la doublure, sans toucher aux modules que les autres tests ont déjà chargés."""
    avant={k:sys.modules.pop(k,None) for k in (*MODULES,'unreal')}
    sys.modules['unreal']=u
    try:
        import orea_play
        return orea_play
    finally:
        for k,m in avant.items():
            sys.modules.pop(k,None)
            if m is not None:sys.modules[k]=m


jeu=charger()


def carte():
    """Les acteurs que le code cherche par leur étiquette, et eux seuls."""
    m=u.MONDE=u.World()
    a=[u.Actor(t) for t in ('Meuble_Camera','Meuble_Apercu','Collection_Montre','Collection_Camera',
                            'Collection_Fond','Vol_Goeland','Vol_Papillon','Averse_Pluie')]
    for k,(_,x,y,*_) in HOUSES.items():
        lampe=u.Actor('Ambiance_'+k)
        lampe.composants[u.PointLightComponent]=u.PointLightComponent(intensity=900.,light_color=None)
        a+=[u.Actor('Porte_'+k,x*100,-y*100,7810),u.Actor('Reserve_'+k),u.Actor('Maison_'+k),lampe]
        a+=[u.Actor(f'Meuble_{k}_{i}') for i in range(12)]
        a.append(u.Actor('Blason_'+k+'_Pignon'))
        a[-1].static_mesh_component.static_mesh=u.Asset('Blason_'+k)
    a+=[u.Actor('Butin_'+k,x*100,-y*100,7810) for k,(_,x,y,*_) in DROPS.items()]
    a+=[u.Actor('Veille_'+k,x*100,-y*100,7806) for k,(x,y) in VEILLEURS.items()]
    a.append(u.Actor('Indice_Cerclage',-15922,-132,7809))
    for k in ('Avatar_Arme',*('Avatar_'+k for k in HEROS)):
        a.append(u.Actor(k))
        a[-1].cache=True
    for nom,classe,valeurs in (
            ('Soleil',u.DirectionalLightComponent,dict(intensity=3.66,light_color=u.LinearColor(.8,.9,1.))),
            ('Ciel',u.SkyLightComponent,dict(intensity=2.,light_color=u.LinearColor(1.,1.,1.))),
            ('Brume',u.ExponentialHeightFogComponent,dict(fog_density=.0126,start_distance=1800.,
                                                          fog_inscattering_luminance=u.LinearColor(.28,.4,.56)))):
        a.append(u.Actor('Ciel_'+nom))
        a[-1].composants[classe]=classe(**valeurs)
    m.garde=u.Character('Duel_01',-14123,-218,7919,'BP_Rival_C',5.)
    u.PC=u.Joueur()
    u.HEROS=u.PC.camera=u.Character('Joueur',-14423,-218,7919)
    m.acteurs=[*a,m.garde,u.HEROS]
    return m


def poser_sons(test,sauf=()):
    """Pose dans le projet simulé un fichier par son et par atténuation, le temps d'un essai."""
    import orea_sons
    dossier=tempfile.TemporaryDirectory()
    test.addCleanup(dossier.cleanup)
    test.addCleanup(setattr,u,'CONTENU',u.CONTENU)
    u.CONTENU=dossier.name
    audio=Path(dossier.name)/orea_sons.RACINE.removeprefix('/Game/')
    audio.mkdir(parents=True)
    noms={orea_sons.asset(k,i) for k,n in orea_sons.BANQUE.items() for i in range(n)}
    for nom in noms|{orea_sons.attenuation(k) for k in orea_sons.BANQUE}:
        if not nom.startswith(tuple(sauf)):(audio/(nom+'.uasset')).touch()


# Processus qui prennent la place du service : l'un se tait, l'autre meurt en recevant la commande.
MUET='import time;time.sleep(60)'
MORT='import sys;sys.stdin.readline()'


class Banc(unittest.TestCase):
    """Une partie prête à jouer. « planches » choisit l'interface du jeu ou celle de secours."""
    planches=True
    DELAI=.6     # d'un service en panne simulée ; le vrai garde de la marge sur une machine chargée

    def setUp(self):
        for liste in (u.journal,u.VUE.poses,u.SONS,u.BREFS,u.TRACES,u.AFFICHES):liste.clear()
        u.SOL=None
        u.ABSENTS.clear()
        u.PLANCHES=orea_hud.pilotes() if self.planches else {}
        u.EN_JEU=True
        for p in (patch.dict(sys.modules,{'unreal':u}),patch.object(orea_service,'DELAI',5.)):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(jeu.uninstall)
        self.monde=carte()
        self.initial=self.prets()
        self.plus_long=0.
        jeu.install()
        self.image(3)

    @property
    def s(self):return jeu._session

    @property
    def data(self):return self.s.game.data

    def image(self,n=1,tenues=(),dt=1/60,attendre=True):
        """Passe n images. Entre deux, laisse au service le temps qu'il aurait vraiment eu."""
        for _ in range(n):
            u.PC.tenues=u.PC.frappees=set(tenues)
            t=time.perf_counter()
            jeu.tick(dt)
            self.plus_long=max(self.plus_long,time.perf_counter()-t)
            if attendre:self.attendre_reponse()

    def attendre_reponse(self):
        s=self.s
        fin=time.monotonic()+10.
        while s and s.game.occupe and s.game._lien.reponses.empty():
            s.game._lien.surveiller()
            self.assertLess(time.monotonic(),fin,'le service ne répond plus')
            time.sleep(.0005)

    def touche(self,*noms):
        """Un appui, puis le relâchement."""
        for k in noms:
            self.image(1,{k})
            self.image(1)

    def aller(self,x,y,z=79.19):
        u.HEROS.lieu=u.Vector(x*100,-y*100,z*100)
        self.image(2)

    def entrer(self,voie='One'):
        self.touche(voie,'Enter')
        self.assertFalse(self.s.galerie.opened)

    def acheter_braise(self):
        self.aller(-143.8,.47)
        self.touche('E')
        self.aller(-153.70,10.18)
        self.touche('E','E')
        self.assertIn('MaisonBraise',self.data['maisons'])
        self.image(80)

    def ouvrir_atelier(self):
        self.acheter_braise()
        self.aller(-153.70,12.55)
        self.touche('M')
        self.assertTrue(self.s.atelier.enabled)

    def remplacer_service(self,code):
        """Le vrai service cède la place à un processus qui ne répondra jamais."""
        lien=self.s.game._lien
        fin=time.monotonic()+5.
        while not lien.pret and time.monotonic()<fin:time.sleep(.001)
        faux=subprocess.Popen([sys.executable,'-c',code],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        with lien.verrou:vrai,lien.proc=lien.proc,faux
        orea_service.DELAI=self.DELAI
        vrai.kill()
        vrai.stdin.close()
        vrai.stdout.close()
        vrai.wait()
        return faux

    def prets(self):
        """Tout ce que la partie emprunte au joueur et à la carte."""
        p,pc=u.HEROS,u.PC
        bras,lentille=(p.get_component_by_class(c) for c in (u.SpringArmComponent,u.CameraComponent))
        acteurs={a.tag:a for a in self.monde.acteurs}
        return dict(deplacement=pc.deplacement,regard=pc.regard,camera=pc.camera.tag,curseur=pc.show_mouse_cursor,
                    mode=pc.mode,saisie=p.saisie,corps=(p.mesh.cache,p.mesh.visible),
                    vie=(p.barre.cache,p.barre.visible),vitesse=p.character_movement.max_walk_speed,
                    recul=bras.target_arm_length,epaule=tuple(bras.socket_offset),champ=lentille.field_of_view,
                    menu=acteurs['Collection_Camera'].get_component_by_class(u.CameraComponent).field_of_view,
                    heros=[acteurs['Avatar_'+k].cache for k in (*HEROS,'Arme')],widgets=len(u.VUE.poses),
                    portes=[tuple(acteurs['Porte_'+k].lieu) for k in HOUSES],
                    butins=[tuple(acteurs['Butin_'+k].lieu) for k in DROPS],
                    blasons=[acteurs['Blason_'+k+'_Pignon'].static_mesh_component.static_mesh.get_name() for k in HOUSES])
