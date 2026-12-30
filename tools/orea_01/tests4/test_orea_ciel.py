"""Contrôles horaires et simulation du contrat des composants, sans lancer UE."""
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from orea_ciel import Ciel, Cadence, Horloge, HOLD, FADE, PROFILES, SPEED

DAY='/Game/Orea/UEDPIE_0_L_Quai.L_Quai'
EDIT='/Game/Orea/L_Quai.L_Quai'

class Color:
    def __init__(self,r,g,b,a=1.):
        self.r,self.g,self.b,self.a=r,g,b,a


class Component:
    def __init__(self,**values):
        self.values=values
        self.calls=[]
    def get_editor_property(self,k):
        return self.values[k]
    def __getattr__(self,k):
        if not k.startswith('set_'):
            raise AttributeError(k)
        prop=k[4:]
        if prop=='fog_inscattering_color':
            prop='fog_inscattering_luminance'
        if prop not in self.values:raise AttributeError(k)
        def store(value):
            self.values[prop]=value
            self.calls.append((prop,value))
        return store


class Actor:
    def __init__(self,world,**values):
        self.component=Component(**values)
        self.world=world
    def get_path_name(self):
        return self.world+':PersistentLevel.Test'
    def get_component_by_class(self,cls):
        return self.component


class Session:
    def __init__(self,world=DAY):
        self.world=SimpleNamespace(get_path_name=lambda:world)
        self.previous=set()
        self.messages=[]
        self.objects={
            'Ciel_Soleil':Actor(world,light_color=Color(201,235,255),intensity=3.66),
            'Ciel_Ciel':Actor(world,light_color=Color(255,255,255),intensity=2.07),
            'Ciel_Brume':Actor(world,fog_density=.0126,fog_inscattering_luminance=Color(.285,.406,.566),start_distance=1800.),
            'Ciel_Nuages':Actor(world,view_sample_count_scale=.85,shadow_view_sample_count_scale=.6),
        }
    def tell(self,msg):self.messages.append(msg)


class Cycle(unittest.TestCase):
    def setUp(self):
        engine=SimpleNamespace(LinearColor=Color,DirectionalLightComponent=object,SkyLightComponent=object,
                               VolumetricCloudComponent=object,ExponentialHeightFogComponent=object)
        stub=patch.dict(sys.modules,{'unreal':engine})
        stub.start()
        self.addCleanup(stub.stop)
    def test_journee_et_meteo(self):
        t=Horloge()
        self.assertEqual(t.phase,'Jour')
        t.tick(HOLD)
        self.assertEqual(t.hour,12.)
        self.assertEqual(t.mist(),0.)
        t.tick(64.)
        self.assertEqual(t.mist(),1.)
        t.tick(56.)
        self.assertEqual(t.mist(),0.)
        t.tick(240.)
        self.assertEqual(t.phase,'Crépuscule')
        for phase in ('Nuit','Aube','Jour'):
            t.tick(360.)
            self.assertEqual(t.phase,phase)
        self.assertAlmostEqual(t.hour,12.)
    def test_appuis_repetes(self):
        """Chaque appui avance de six heures, même quand le fondu précédent passe minuit."""
        for debut in (0,6,12,18):
            for appuis in range(1,9):
                for ecart in (.05,.8,1.,1.2,1.64):
                    t=Horloge()
                    t.hour=float(debut)
                    total=0.
                    for i in range(appuis):
                        phase=t.advance()
                        for _ in range(round((ecart if i<appuis-1 else FADE+.1)*60)):
                            avant=t.hour
                            t.tick(1/60)
                            total+=(t.hour-avant+12)%24-12
                    self.assertAlmostEqual(total,6*appuis,msg=(debut,appuis,ecart))
                    self.assertAlmostEqual(t.hour,(debut+6*appuis)%24)
                    self.assertEqual(t.phase,phase)
    def test_phase_et_fondu(self):
        s=Session()
        c=Ciel(s)
        for _ in range(74*60):
            c.update(1./60,())
        self.assertEqual(c.changes,0)
        base=c.report()
        self.assertEqual(base['sun'],3.66)
        self.assertFalse(base['errors'])
        for phase in ('Crépuscule','Nuit','Aube','Jour'):
            c.update(.01,{'T'})
            count=c.changes
            for _ in range(100):
                c.update(1./60,())
            self.assertLess(c.changes-count,7*30)
            self.assertEqual(c.report()['phase'],phase)
            if phase=='Nuit':
                self.assertLess(c.report()['sun'],1.)
                self.assertLess(c.report()['sky'],1.)
                self.assertGreater(c.report()['fog'],.0126)
        self.assertAlmostEqual(c.report()['sun'],base['sun'])
        self.assertAlmostEqual(c.report()['sky'],base['sky'])
        self.assertAlmostEqual(c.report()['fog'],base['fog'])
        self.assertEqual(len(s.messages),4)
        self.assertFalse(c.report()['errors'])
    def test_deux_appuis_rapides(self):
        t=Horloge()
        self.assertEqual(t.advance(),'Crépuscule')
        t.tick(.30)
        self.assertEqual(t.advance(),'Nuit')
        t.tick(FADE+.01)
        self.assertEqual(t.phase,'Nuit')
        self.assertEqual(t.hour,0.)
    def test_acceleration(self):
        s=Session()
        s.previous={'LeftShift'}
        c=Ciel(s)
        c.update(1.,{'T'})
        self.assertEqual(c.report()['speed'],SPEED)
        for i in range(29):c.update(1.,())
        self.assertEqual(c.report()['phase'],'Crépuscule')
        c.update(.01,{'T'})
        self.assertEqual(c.report()['speed'],1)
        self.assertFalse(c.report()['errors'])
    def test_profils_et_restauration(self):
        s=Session()
        c=Ciel(s)
        grades=[]
        for p in PROFILES:
            c.update(.01,{'G'})
            self.assertEqual(c.report()['profile'],p)
            grades.append(c.report()['cloud'])
        self.assertEqual(grades,sorted(set(grades)))
        c.update(.01,{'G'})
        self.assertEqual(c.report()['profile'],'Origine')
        self.assertAlmostEqual(c.report()['cloud'],.85)
        c.update(FADE,{'G','T'})
        self.assertNotEqual(c.report()['sun'],3.66)
        c.close()
        self.assertEqual(c.report()['cloud'],.85)
        self.assertEqual(c.report()['sun'],3.66)
        self.assertAlmostEqual(s.objects['Ciel_Brume'].component.values['fog_density'],.0126)
        changes=c.changes
        c.close()
        c.update(2.,{'T','G'})
        self.assertEqual(changes,c.changes)
    def test_niveau_editeur_protege(self):
        s=Session(EDIT)
        c=Ciel(s)
        c.update(2.,{'G','T'})
        c.close()
        self.assertFalse(c.changes)
        s=Session()
        s.objects['Ciel_Soleil'].world=EDIT
        c=Ciel(s)
        c.update(2.,{'G','T'})
        self.assertFalse(s.objects['Ciel_Soleil'].component.calls)
        self.assertTrue(c.report()['errors'])
    def test_composant_indisponible(self):
        s=Session()
        del s.objects['Ciel_Nuages']
        del s.objects['Ciel_Brume']
        c=Ciel(s)
        c.update(2.,{'T','G'})
        self.assertLess(c.report()['sun'],3.)
        self.assertIsNone(c.report()['fog'])
        self.assertEqual(c.report()['profile'],'Origine')
        self.assertTrue(c.report()['errors'])
    def test_cloture_apres_destruction_du_monde(self):
        class ComposantDetruit:
            def __bool__(self):raise AssertionError('Référence expirée')
            def stop(self):raise AssertionError('Monde détruit')
        c=Ciel(Session())
        c.update(2.,{'T','G'})
        c.sound=ComposantDetruit()
        changes=c.changes
        c.close(world_ended=True)
        c.close()
        self.assertEqual(changes,c.changes)
        self.assertIsNone(c.sound)
        self.assertFalse(c.setters)
    def test_mesures(self):
        c=Cadence()
        self.assertEqual(c.report()['frames'],0)
        for t in (0.,.016,.032,.104):c.tick(t)
        out=c.report()
        self.assertEqual(out['frames'],3)
        self.assertEqual(out['p95_ms'],72.)
        self.assertEqual(out['mean_ms'],34.67)
        self.assertEqual(out['over_50ms'],1)
        self.assertEqual(out['fps'],28.85)
        for t in range(1,370):c.tick(t)
        self.assertEqual(c.report()['window'],360)
        self.assertEqual(c.report()['frames'],372)
    def test_mesure_du_temps_reel(self):
        c=Ciel(Session())
        with patch('orea_ciel.time.perf_counter',side_effect=[1.,1.4,1.42]):
            for d in (.01,.01,.01):c.update(d,())
        self.assertEqual(c.report()['max_ms'],400.)
        self.assertEqual(c.report()['over_50ms'],1)


if __name__=='__main__':unittest.main()
