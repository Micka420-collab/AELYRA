"""Gestes des habitants, sans Unreal. Les doublures prouvent la logique, pas l'allure des gestes à l'écran."""
import importlib.util
import json
from pathlib import Path
import random
import sys
import tempfile
from types import SimpleNamespace as Bloc
import unittest
from unittest.mock import patch

import orea_habitants as h
from orea_mouvement import REPOS
from orea_rythmes import POSTES
from orea_veille import NOMS, Guet

EDITEUR = Path(__file__).resolve().parents[1]/'editor'


def editeur(nom):
    spec = importlib.util.spec_from_file_location(nom, EDITEUR/(nom+'.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Choix, sans moteur -------------------------------------------------------------------------------------------
class Seance:
    """Fait vivre un Choix : un geste demandé occupe le corps pendant `duree` secondes."""
    def __init__(self, role='Lame', graine=1, duree=3.):
        self.choix = h.Choix(role, h.CLIPS[h.CORPS[role]], random.Random(graine))
        self.duree, self.fin, self.t = duree, 0., 0.
        self.joues, self.coupes = [], []

    def passer(self, secondes, etat='poste', service='Jour', permis=True, pas=.05):
        for _ in range(round(secondes/pas)):
            self.t += pas
            ordre = self.choix.avancer(pas, etat, service, self.t < self.fin, permis)
            if ordre and ordre[0] == 'jouer':
                self.joues.append((self.t, self.choix.niveau, ordre[1]))
                self.fin = self.t+self.duree
            elif ordre:
                self.coupes.append(self.t)
                self.fin = 0.
        return self

    def jusque(self, niveau):
        """Avance au poste jusqu'au premier geste de ce niveau."""
        for _ in range(4000):
            self.passer(.05)
            if self.joues and self.joues[-1][1] == niveau and self.t < self.fin:
                return self
        raise AssertionError('aucun geste ' + niveau)


class TestsTables(unittest.TestCase):
    def test_les_six_postes_sont_prevus(self):
        self.assertEqual(set(h.METIERS), set(NOMS))
        self.assertEqual(set(h.USAGES), set(NOMS))
        for role, services in POSTES.items():
            self.assertEqual(set(h.METIERS[role]), set(services), role)
            for niveau in ('repos', 'métier', 'accueil', 'dialogue'):
                for service in services:
                    self.assertTrue(h.gestes(role, niveau, service), (role, niveau, service))

    def test_chaque_corps_sait_faire_ses_gestes(self):
        for role, corps in h.CORPS.items():
            demandes = {g for niveau in ('repos', 'métier', 'accueil', 'dialogue') for service in POSTES[role]
                        for g in h.gestes(role, niveau, service)}
            self.assertEqual(demandes, set(h.CLIPS[corps]))
            self.assertIn(corps, REPOS)
            self.assertNotIn(REPOS[corps], h.CLIPS[corps].values())

    def test_jamais_assis_devant_le_joueur(self):
        for niveau in ('repos', 'accueil', 'dialogue'):
            self.assertNotIn('méditer', h.gestes('Lame', niveau, 'Jour'), niveau)
        self.assertNotIn('méditer', h.gestes('Lame', 'métier', 'Pluie'))

    def test_fondus(self):
        self.assertEqual(h.fondus(3.), (h.ENTREE, h.SORTIE))
        for duree in (.2, .5, 1., 1.5, 8.):
            entree, sortie = h.fondus(duree)
            self.assertGreater(min(entree, sortie), 0.)
            self.assertLessEqual(entree+sortie, .5*duree+1e-9)


class TestsChoix(unittest.TestCase):
    def test_jamais_deux_fois_de_suite(self):
        """Deux heures par poste, joueur qui passe, parle et repart au hasard."""
        for role in h.CORPS:
            hasard, seance = random.Random(7), Seance(role)
            while seance.t < 7200.:
                service = hasard.choice(tuple(POSTES[role]))
                for etat in hasard.choice((('poste',), ('veille',), ('accueil',), ('accueil', 'dialogue', 'accueil'))):
                    seance.passer(hasard.uniform(1., 25.), etat, service)
            self.assertGreater(len(seance.joues), 200)
            for (avant, _, a), (apres, _, b) in zip(seance.joues, seance.joues[1:]):
                self.assertTrue(a != b or apres-avant >= h.Choix.REDITE-1e-6, (role, a, avant, apres))

    def test_un_poste_vit_sans_s_agiter(self):
        for role in h.CORPS:
            for service in POSTES[role]:
                joues = Seance(role).passer(1200., service=service).joues
                # Entre un geste par minute et un toutes les huit secondes.
                self.assertTrue(20 <= len(joues) <= 150, (role, service, len(joues)))
                self.assertLessEqual({g for _, _, g in joues},
                                     {*h.gestes(role, 'métier', service), *h.gestes(role, 'repos', service)})
                self.assertTrue(all(b-a >= 3. for (a, *_), (b, *_) in zip(joues, joues[1:])))

    def test_metier_avant_attente(self):
        seance = Seance('Courant')
        seance.choix.horloges = dict.fromkeys(seance.choix.horloges, 0.)
        seance.passer(.05)
        self.assertEqual(seance.joues[0][1], 'métier')
        # L'attente, elle aussi due, ne s'enchaîne pas aussitôt.
        seance.passer(3.5)
        self.assertEqual(len(seance.joues), 1)

    def test_accueil_coupe_le_metier(self):
        for niveau in ('métier', 'repos'):
            seance = Seance('Courant', duree=6.).jusque(niveau)
            seance.choix.libre['accueil'] = 0.
            seance.choix.dernier = 'claquer'
            n, t = len(seance.joues), seance.t
            seance.passer(.05, 'accueil')
            self.assertEqual(len(seance.coupes), 1)
            seance.passer(1., 'accueil')
            self.assertEqual(seance.joues[n][1:], ('accueil', 'inviter'))
            self.assertAlmostEqual(seance.joues[n][0]-t, h.Choix.DELAIS['accueil'], delta=.11)

    def test_dialogue_coupe_l_accueil_et_pas_l_inverse(self):
        seance = Seance(duree=6.).passer(1., 'accueil')
        self.assertEqual([n for _, n, _ in seance.joues], ['accueil'])
        salut = seance.joues[0][2]
        seance.passer(.5, 'dialogue')
        self.assertEqual(len(seance.coupes), 1)
        self.assertEqual(seance.joues[-1][1], 'dialogue')
        self.assertEqual({salut, seance.joues[-1][2]}, {'rallier', 'montrer'})
        # La parole retombe : le geste en cours va à son terme.
        seance.passer(8., 'accueil')
        self.assertEqual((len(seance.coupes), len(seance.joues)), (1, 2))
        # On ne salue pas quelqu'un à qui l'on vient de parler.
        seance = Seance().passer(8., 'dialogue').passer(8., 'accueil')
        self.assertEqual([n for _, n, _ in seance.joues], ['dialogue'])

    def test_un_moment_n_est_jamais_coupe(self):
        seance = Seance()
        seance.choix.niveau, seance.fin = 'moment', 5.
        for etat in ('accueil', 'dialogue', 'poste'):
            seance.passer(1., etat)
        self.assertEqual((seance.coupes, seance.joues), ([], []))

    def test_rien_au_metier_devant_le_joueur(self):
        seance = Seance().passer(400., 'accueil')
        self.assertEqual({n for _, n, _ in seance.joues}, {'accueil'})
        self.assertEqual(len(seance.joues), 1)
        # Le joueur parti, un moment de calme avant de reprendre.
        depart = seance.t
        seance.passer(60.)
        self.assertGreaterEqual(seance.joues[1][0]-depart, h.Choix.RETOUR-.1)

    def test_salut_non_repete(self):
        seance = Seance()
        for _ in range(4):
            seance.passer(5., 'accueil').passer(2.)
            # Même s'il a fait autre chose entre-temps.
            seance.choix.dernier = 'méditer'
        self.assertEqual([n for _, n, _ in seance.joues].count('accueil'), 1)
        seance.passer(h.Choix.SILENCES['accueil']).passer(5., 'accueil')
        self.assertEqual([n for _, n, _ in seance.joues].count('accueil'), 2)

    def test_salut_oublie_si_le_joueur_repart(self):
        seance = Seance().passer(.3, 'accueil').passer(2.)
        self.assertEqual(seance.joues, [])

    def test_voisins_l_un_apres_l_autre(self):
        seance = Seance()
        seance.choix.horloges = dict.fromkeys(seance.choix.horloges, 0.)
        self.assertEqual(seance.passer(3., permis=False).joues, [])
        self.assertEqual(len(seance.passer(.1).joues), 1)
        # Un salut retenu trop longtemps est abandonné, une réplique n'attend pas.
        seance = Seance().passer(2., 'accueil', permis=False)
        self.assertEqual(seance.joues, [])
        self.assertEqual(len(seance.passer(.1, 'accueil').joues), 1)
        seance = Seance().passer(5., 'accueil', permis=False).passer(3., 'accueil')
        self.assertEqual(seance.joues, [])
        self.assertEqual(len(Seance().passer(1., 'dialogue', permis=False).joues), 1)

    def test_geste_d_un_autre(self):
        """Un montage lancé ailleurs occupe le corps : rien n'est lancé ni coupé pendant ce temps."""
        seance = Seance(duree=1.).jusque('métier').passer(1.5)
        self.assertGreater(seance.t, seance.fin)
        joues = list(seance.joues)
        reste = {n: heure-seance.t for n, heure in seance.choix.horloges.items()}
        seance.fin = seance.t+200.
        seance.passer(199.)
        # Son temps ne compte pas : chacun reprend l'attente où il l'avait laissée.
        for n, heure in seance.choix.horloges.items():
            self.assertAlmostEqual(heure-seance.t, reste[n], places=3)
        seance.fin = seance.t+20.
        seance.passer(2., 'accueil').passer(1., 'dialogue').passer(10.)
        self.assertEqual((seance.joues, seance.coupes), (joues, []))

    def test_reproductible(self):
        self.assertEqual(Seance(graine=3).passer(600.).joues, Seance(graine=3).passer(600.).joues)
        self.assertNotEqual(Seance(graine=3).passer(600.).joues, Seance(graine=4).passer(600.).joues)


# Moteur -------------------------------------------------------------------------------------------------------
class Objet:
    def __init__(self, nom, **p):
        self.nom, self.p = nom, p

    def get_name(self):
        return self.nom.rsplit('/', 1)[-1]

    def get_path_name(self):
        return self.nom

    def get_editor_property(self, k):
        return self.p[k]

    def get_play_length(self):
        return self.p.get('duree', 3.)


class Instance:
    """Blueprint d'animation : une seule fente, un seul montage, comme le groupe d'Unreal."""
    def __init__(self, corps):
        self.corps, self.p, self.montage, self.racine, self.valide = corps, {}, None, None, True
        self.joues, self.arrets, self.cadences = [], [], []

    def set_editor_property(self, k, v):
        if k not in ('AstraIndice', 'AstraCadence', 'AstraPoids0', 'AstraPoids1'):
            raise RuntimeError('propriété inconnue ' + k)
        self.p[k] = v

    def set_root_motion_mode(self, v):
        self.racine = v

    def is_slot_active(self, fente):
        assert fente == 'DefaultSlot'
        return bool(self.montage and self.corps.u.t < self.montage.fin)

    def play_slot_animation_as_dynamic_montage(self, clip, fente, entree, sortie, allure, boucles):
        assert fente == 'DefaultSlot' and boucles == 1
        self.montage = Bloc(clip=clip.get_name(), fin=self.corps.u.t+clip.get_play_length()-sortie)
        self.joues.append((self.montage.clip, entree, sortie, allure))
        return self.montage

    def montage_stop(self, fondu, montage):
        assert montage is self.montage
        self.arrets.append((montage.clip, fondu))
        self.montage = None

    def montage_set_play_rate(self, montage, allure):
        assert montage is self.montage
        self.cadences.append((montage.clip, allure))


class Corps:
    def __init__(self, u, squelette, repos):
        self.u, self.instance, self.appels = u, None, []
        self.skeletal_mesh_asset = Objet('SK', skeleton=squelette)
        self.donnees = Objet('donnees', anim_to_play=repos)

    def get_editor_property(self, k):
        return {'animation_data': self.donnees}[k]

    def play_animation(self, clip, boucle):
        self.instance = None
        self.appels.append(('jouer', clip.get_name(), boucle))

    def set_play_rate(self, v):
        self.appels.append(('allure', round(v, 4)))

    def set_anim_instance_class(self, classe):
        self.appels.append(('blueprint', classe))
        self.instance = Instance(self)

    def get_anim_instance(self):
        return self.instance


class Acteur:
    def __init__(self, corps, x, y):
        self.skeletal_mesh_component = corps
        self.lieu, self.cap, self.caps = Bloc(x=x*100., y=-y*100., z=7806.), Bloc(yaw=0.), []

    def get_actor_location(self):
        return self.lieu

    def get_actor_rotation(self):
        return self.cap

    def set_actor_rotation(self, r, _):
        self.cap = r
        self.caps.append(round(r.yaw, 3))


class Moteur:
    AdditiveAnimationType = Bloc(AAT_NONE='aucun')
    RootMotionMode = Bloc(IGNORE_ROOT_MOTION='ignorée')

    def __init__(self, contenu):
        self.t, self.avis, self.sons = 0., [], []
        self.squelettes = {k: Objet('/P/'+k+'_Skeleton') for k in ('Kwang', 'Yin')}
        self.assets = {'/Game/Orea/Astra/Anim/ABP_Astra_'+k: Bloc(generated_class=lambda k=k: 'Classe_'+k)
                       for k in self.squelettes}
        for corps, dossier in h.DOSSIERS.items():
            for nom in (REPOS[corps], 'Emote_Laugh', *h.CLIPS[corps].values()):
                self.assets[dossier+nom] = Objet(dossier+nom, skeleton=self.squelettes[corps],
                                                 additive_anim_type='aucun')
        self.assets['/Game/ParagonKwang/Characters/Heroes/Kwang/Sounds/SoundWaves/Kwang_Effort_Laugh_01'] = 'rire'
        self.Paths = Bloc(project_content_dir=lambda: '../Content/',
                          convert_relative_path_to_full=lambda _: str(contenu))
        self.SystemLibrary = Bloc(is_valid=lambda a: a is not None)
        self.GameplayStatics = Bloc(spawn_sound_at_location=lambda *a, **k: self.sons.append(a[1]))
        self.load_asset = self.assets.get
        self.log_warning = self.avis.append

    @staticmethod
    def Rotator(yaw, pitch, roll):
        return Bloc(yaw=yaw)


class Quai(unittest.TestCase):
    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.contenu = Path(dossier.name)
        self.anim = self.contenu/'Orea/Astra/Anim'
        self.anim.mkdir(parents=True)
        for k in ('Kwang', 'Yin'):
            (self.anim/f'Foulees_{k}.json').write_text(json.dumps({'squelette': f'/P/{k}_Skeleton'}), 'utf8')

    def partie(self, module=h, graine=5):
        """Un vrai Guet devant Seuillan, Perluise, la voix d'Alva et un poste au corps provisoire."""
        u = self.u = Moteur(self.contenu)
        corps = lambda k: Corps(u, u.squelettes[k], u.assets[h.DOSSIERS[k]+REPOS[k]])
        self.kael, self.neria, self.soren = corps('Kwang'), corps('Yin'), corps('Kwang')
        self.acteurs = {'Veille_Lame': Acteur(self.kael, -140.42, 6.7),
                        'Veille_Courant': Acteur(self.neria, -137.68, 6.7),
                        'Veille_Guet': Acteur(self.soren, -157.89, 1.14)}
        alva = Acteur(None, -169.35, 2.95)
        del alva.skeletal_mesh_component
        self.s = Bloc(objects={**self.acteurs, 'Veille_Phare': alva}, now=0., world=None,
                      game=Bloc(data={'prises': ['brume']}),
                      ciel=Bloc(wet=0., clock=Bloc(phase='Jour', hour=10, mist=lambda: 0.)))
        actif = patch.dict(sys.modules, unreal=u, orea_habitants=module)
        actif.start()
        self.addCleanup(actif.stop)
        if module:
            graine_fixe = patch.object(h.random, 'Random', lambda _=None, R=random.Random: R(graine))
            graine_fixe.start()
            self.addCleanup(graine_fixe.stop)
        self.guet = Guet(self.s)
        return self.guet

    def passer(self, secondes, x=-160., y=-10., dt=1/60):
        for _ in range(round(secondes/dt)):
            self.s.now += dt
            self.u.t = self.s.now
            self.guet.approche(x, y, dt)

    def pres(self, secondes):
        self.passer(secondes, -141.6, 5.6)


class TestsHabitants(Quai):
    def test_pose_au_repos(self):
        self.partie()
        self.passer(.1)
        for corps, classe in ((self.kael, 'Classe_Kwang'), (self.neria, 'Classe_Yin')):
            self.assertEqual(corps.appels, [('blueprint', classe)])
            self.assertEqual({k: corps.instance.p[k] for k in ('AstraIndice', 'AstraPoids0', 'AstraPoids1')},
                             {'AstraIndice': 0, 'AstraPoids0': 0., 'AstraPoids1': 0.})
            self.assertEqual(corps.instance.racine, 'ignorée')
        # Un poste sans silhouette retenue garde son lecteur, sans avertissement.
        self.assertNotIn('blueprint', {a[0] for a in self.soren.appels})
        self.assertEqual(self.u.avis, [])

    def test_allure_connue_des_la_pose(self):
        """Une variable de Blueprint vaut 0 par défaut : sans réglage, l'habitant resterait figé."""
        self.partie()
        habitants = h.Habitants(self.s, self.guet.pnj, self.guet.voix)
        self.assertEqual({k: v.instance.p['AstraCadence'] for k, v in habitants.corps.items()},
                         {'Lame': 1., 'Courant': 1.})
        habitants.fermer()
        self.assertEqual(habitants.corps, {})

    def test_voix_sans_corps(self):
        self.partie()
        with patch.dict(h.CORPS, Phare='Kwang'):
            self.assertEqual(set(h.Habitants(self.s, self.guet.pnj, self.guet.voix).corps), {'Lame', 'Courant'})
        self.assertEqual(self.u.avis, [])

    def test_vie_du_poste(self):
        self.partie()
        self.passer(300.)
        for corps, role in ((self.kael, 'Lame'), (self.neria, 'Courant')):
            joues = corps.instance.joues
            self.assertGreater(len(joues), 8)
            permis = {h.CLIPS[h.CORPS[role]][g] for n in ('métier', 'repos') for g in h.gestes(role, n, 'Jour')}
            self.assertLessEqual({c for c, *_ in joues}, permis)
            self.assertTrue(all(entree >= .2 and sortie >= .2 for _, entree, sortie, _ in joues))
        self.assertEqual(self.u.avis, [])

    def test_allure_toujours_active(self):
        self.partie()
        self.passer(2.)
        jour = self.kael.instance.p['AstraCadence']
        self.assertAlmostEqual(jour, POSTES['Lame']['Jour'].allure, places=2)
        self.s.ciel.clock.phase = 'Nuit'
        self.passer(2.)
        self.assertAlmostEqual(self.kael.instance.p['AstraCadence'], POSTES['Lame']['Nuit'].allure, places=2)
        # Un geste commence à l'allure du moment et la suit.
        while not self.kael.instance.is_slot_active('DefaultSlot'):
            self.passer(.05)
        clip, *_, allure = self.kael.instance.joues[-1]
        self.assertAlmostEqual(allure, POSTES['Lame']['Nuit'].allure, places=2)
        self.s.ciel.clock.phase = 'Jour'
        self.passer(1.)
        self.assertEqual(self.kael.instance.cadences[-1][0], clip)
        self.assertGreater(self.kael.instance.cadences[-1][1], allure+.05)

    def test_service_du_temps(self):
        """La brume change le service : la passeuse fait claquer sa chaîne."""
        self.partie()
        self.s.ciel.clock.mist = lambda: 1.
        self.passer(300.)
        self.assertIn('Emote_WhipCrack', {c for c, *_ in self.neria.instance.joues})

    def test_approche_et_conversation(self):
        self.partie()
        self.passer(1.)
        self.pres(1.5)
        self.assertEqual(len(self.kael.instance.joues), 1)
        # Perluise salue à son tour, pas en même temps.
        self.assertEqual(self.neria.instance.joues, [])
        self.pres(2.5)
        self.assertEqual([c for c, *_ in self.neria.instance.joues], ['Emote_WannaPlay'])
        self.assertLess(abs(self.acteurs['Veille_Lame'].cap.yaw), 180.)
        self.assertTrue(self.acteurs['Veille_Lame'].caps)
        self.guet.parle('Lame')
        self.pres(1.)
        self.assertEqual({c for c, *_ in self.kael.instance.joues}, {'Emote_RallyUp', 'Emote_SwordPoint_M1'})

    def test_metier_interrompu_en_fondu(self):
        self.partie()
        self.passer(1.)
        while not self.kael.instance.is_slot_active('DefaultSlot'):
            self.passer(.05)
        clip = self.kael.instance.joues[-1][0]
        self.pres(.2)
        self.assertEqual(self.kael.instance.arrets, [(clip, h.CEDER)])

    def test_rire(self):
        """Le rire passe par-dessus l'attente : la boucle n'est ni coupée ni relancée."""
        self.partie()
        self.pres(6.)
        for _ in range(3):
            self.guet.parle('Lame')
        self.assertEqual((self.kael.instance.joues[-1][0], self.u.sons), ('Emote_Laugh', ['rire']))
        self.pres(10.)
        self.assertEqual(self.kael.appels, [('blueprint', 'Classe_Kwang')])
        self.assertNotIn('Emote_Laugh', {c for c, _ in self.kael.instance.arrets})
        self.assertEqual(self.guet.retour, 0.)
        # Il commence pendant le salut : la conversation qui suit ne le coupe pas.
        self.partie()
        self.pres(1.)
        self.assertTrue(self.kael.instance.is_slot_active('DefaultSlot'))
        for _ in range(3):
            self.guet.parle('Lame')
        self.pres(1.)
        self.assertEqual((self.kael.instance.montage.clip, self.kael.instance.arrets), ('Emote_Laugh', []))

    def test_fin_de_partie(self):
        self.partie()
        self.passer(20.)
        self.guet.fermer()
        for corps, repos in ((self.kael, 'Idle'), (self.neria, 'Idle_Combat')):
            self.assertEqual(corps.appels[1:], [('jouer', repos, True), ('allure', 1.)])
        # Une image tardive ne les reprend pas, et fermer deux fois ne change rien.
        self.passer(1.)
        self.guet.fermer()
        self.assertNotIn('blueprint', {a[0] for corps in (self.kael, self.neria) for a in corps.appels[1:]})
        self.partie()
        self.passer(1.)
        self.guet.fermer(True)
        self.assertEqual(len(self.kael.appels), 1)
        # Fermer avant la première image n'installe rien.
        self.partie()
        self.guet.fermer()
        self.passer(1.)
        self.assertNotIn('blueprint', {a[0] for a in self.kael.appels})


class TestsReplis(Quai):
    def journee(self):
        """Une promenade complète, avec approche, conversation et rire. Rend tout ce que le moteur a reçu."""
        self.passer(3.)
        self.pres(4.)
        for _ in range(3):
            self.guet.parle('Lame')
        self.pres(8.)
        self.s.ciel.clock.phase = 'Nuit'
        self.passer(5.)
        return {k: (a.skeletal_mesh_component.appels, a.caps) for k, a in self.acteurs.items()}

    def reference(self):
        self.partie(None)
        jour = self.journee()
        self.assertEqual(len(self.u.avis), 1)
        return jour

    def test_module_absent(self):
        jour = self.reference()
        self.assertIn(('jouer', 'Emote_Laugh', False), jour['Veille_Lame'][0])
        self.assertEqual([a for a in jour['Veille_Lame'][0] if a[0] == 'jouer'][-1], ('jouer', 'Idle', True))

    def test_rien_ne_change_si_quelque_chose_ne_convient_pas(self):
        reference = self.reference()
        yin, kwang = h.DOSSIERS['Yin'], h.DOSSIERS['Kwang']
        def sans(*noms):
            return lambda: [self.u.assets.pop(n) for n in noms]
        def regle(nom, cle, valeur):
            return lambda: self.u.assets[nom].p.__setitem__(cle, valeur)
        def fiche(texte):
            return lambda: [(self.anim/f'Foulees_{k}.json').write_text(texte, 'utf8') for k in ('Kwang', 'Yin')]
        deux = ('Lame', 'Courant')
        for nom, abime, touches in (
                ('blueprints', sans(*('/Game/Orea/Astra/Anim/ABP_Astra_'+k for k in ('Kwang', 'Yin'))), deux),
                ('un clip', sans(kwang+'Emote_RallyUp'), ('Lame',)),
                ('autre squelette', regle(yin+'Emote_Waiting', 'skeleton', Objet('/P/Autre')), ('Courant',)),
                ('additif', regle(kwang+'Emote_DeepBreath', 'additive_anim_type', 'espace local'), ('Lame',)),
                ('corps étranger', lambda: self.neria.skeletal_mesh_asset.p.update(skeleton=Objet('/P/X')),
                 ('Courant',)),
                ('autre boucle', lambda: self.kael.donnees.p.update(anim_to_play=Objet('/P/Danse')), ('Lame',)),
                ('autres foulées', fiche('{"squelette": "/P/Ancien_Skeleton"}'), deux),
                ('foulées illisibles', fiche('{'), deux)):
            with self.subTest(nom):
                self.setUp()
                self.partie()
                abime()
                jour = self.journee()
                for role in touches:
                    attendu = reference['Veille_'+role]
                    if nom == 'autre boucle':
                        attendu = ([tuple('Danse' if x == 'Idle' else x for x in a) for a in attendu[0]], attendu[1])
                    self.assertEqual(jour['Veille_'+role], attendu, role)
                for role in set(deux)-set(touches):
                    self.assertEqual(jour['Veille_'+role][0][0][0], 'blueprint')
                self.assertEqual(jour['Veille_Guet'], reference['Veille_Guet'])
                self.assertEqual(len(self.u.avis), 1, self.u.avis)
                for role in touches:
                    self.assertIn(role, self.u.avis[0])

    def test_pose_refusee(self):
        """Le Blueprint n'a pas les variables attendues : la boucle revient avant la fin de l'image."""
        self.partie()
        with patch.object(Instance, 'set_root_motion_mode', side_effect=RuntimeError('refus')):
            self.passer(.1)
        for corps in (self.kael, self.neria):
            self.assertEqual([a[0] for a in corps.appels][:3], ['blueprint', 'jouer', 'allure'])
        self.assertEqual(len(self.u.avis), 1)

    def test_panne_en_jeu(self):
        self.partie()
        self.s.ciel.clock.phase = 'Nuit'
        self.passer(3.)
        with patch.object(self.kael.instance, 'is_slot_active', side_effect=RuntimeError('perdu')):
            self.passer(.1)
        self.assertEqual(self.kael.appels[1:3], [('jouer', 'Idle', True), ('allure', POSTES['Lame']['Nuit'].allure)])
        self.assertEqual(len(self.u.avis), 1)
        # Seuillan retrouve le réglage d'allure de sa boucle, Perluise continue ses gestes.
        self.s.ciel.clock.phase = 'Jour'
        self.passer(60.)
        self.assertAlmostEqual(self.kael.appels[-1][1], POSTES['Lame']['Jour'].allure, places=2)
        self.assertGreater(len(self.neria.instance.joues), 0)
        self.assertEqual(len(self.u.avis), 1)

    def test_rire_refuse(self):
        self.partie()
        self.pres(6.)
        with patch.object(self.kael.instance, 'play_slot_animation_as_dynamic_montage', return_value=None):
            for _ in range(3):
                self.guet.parle('Lame')
        self.assertEqual(self.kael.appels[-2:], [('jouer', 'Emote_Laugh', False), ('allure', 1.)])
        self.assertEqual(len(self.u.sons), 1)
        self.pres(4.)
        self.assertIn(('jouer', 'Idle', True), self.kael.appels[-3:])


# Planches de choix ----------------------------------------------------------------------------------------------
class TestsVignettes(unittest.TestCase):
    def setUp(self):
        self.v = editeur('astra_vignettes')

    def test_tous_les_gestes_retenus_sont_a_voir(self):
        for corps, clips in h.CLIPS.items():
            self.assertLessEqual({*clips.values(), REPOS[corps]}, set(self.v.CANDIDATS[corps]))
            self.assertEqual(self.v.CANDIDATS[corps][0], REPOS[corps])
            self.assertEqual(h.CORPS[self.v.POSTES[corps]], corps)

    def test_instants(self):
        t = self.v.instants(4.)
        self.assertEqual(len(t), self.v.POSES)
        self.assertTrue(0. < t[0] < t[-1] < 4. and t == sorted(t))

    def test_avis(self):
        bon = dict(duree=3., squelette=False, additif=False, racine=False, depart_cm=2., arrivee_cm=3., trajet_cm=9.)
        self.assertEqual(self.v.avis(bon), ([], []))
        self.assertEqual(self.v.avis(dict(absent=True))[0], ['absent du projet'])
        self.assertEqual(len(self.v.avis(dict(bon, squelette=True, additif=True))[0]), 2)
        douteux = dict(bon, duree=20., racine=True, depart_cm=30., arrivee_cm=9., trajet_cm=80.)
        self.assertEqual((len(self.v.avis(douteux)[0]), len(self.v.avis(douteux)[1])), (0, 5))

    def test_garde(self):
        maison = Path(tempfile.mkdtemp())
        projets = maison/'projects'
        for nom in ('AelyraOrea', *self.v.PROJETS):
            (projets/nom).mkdir(parents=True)
            (projets/nom/'AelyraOrea.uproject').write_text('{}')
        def moteur(nom, carte='/Game/Orea/L_Quai.L_Quai', en_jeu=False):
            sous = {'E': Bloc(get_editor_world=lambda: Objet(carte)), 'L': Bloc(is_in_play_in_editor=lambda: en_jeu)}
            return Bloc(Paths=Bloc(project_dir=lambda: '', convert_relative_path_to_full=lambda _: str(projets/nom)),
                        UnrealEditorSubsystem='E', LevelEditorSubsystem='L', get_editor_subsystem=sous.get)
        with patch.object(Path, 'home', return_value=maison):
            for nom in self.v.PROJETS:
                self.assertEqual(self.v.garde(moteur(nom)), (projets/nom).resolve())
            for faux in (moteur('AelyraOrea'), moteur('AelyraOrea-Claude', '/Game/Autre.Autre'),
                         moteur('AelyraOrea-Claude', en_jeu=True)):
                with self.assertRaises(RuntimeError):
                    self.v.garde(faux)

    def test_releve(self):
        """Une fiche par clip, mesurée par rapport au repos, et rien d'autre d'écrit."""
        rep = Path(tempfile.mkdtemp())
        class Point(Bloc):
            def __sub__(self, v):
                return Point(x=self.x-v.x, y=self.y-v.y, z=self.z-v.z)
        def clip(nom, **p):
            c = Objet(nom, **dict(dict(skeleton='os', additive_anim_type='aucun', enable_root_motion=False), **p))
            # Un pied s'écarte de 40 cm au milieu de « RallyUp », les autres clips restent en place.
            c.get_anim_pose_at_time = lambda t, _: 40.*(1.-abs(t-1.5)/1.5) if 'RallyUp' in nom else 0.
            return c
        def os(pose, nom, _):
            return Bloc(translation=Point(x=5. if nom == 'root' else 5.+pose*(nom == 'foot_l'), y=0., z=0.))
        clips = {h.DOSSIERS[k]+n: clip(n) for k, noms in self.v.CANDIDATS.items() for n in noms if n != 'LevelStart'}
        clips[h.DOSSIERS['Kwang']+'Idle_Noise'].p['additive_anim_type'] = 'local'
        clips.update((m, Objet(m, skeleton='os')) for m in editeur('astra_animation').MODELES.values())
        u = Bloc(load_asset=clips.get, log=lambda _: None, AdditiveAnimationType=Bloc(AAT_NONE='aucun'),
                 AnimPoseEvaluationOptions=lambda: Bloc(set_editor_property=lambda *_: None),
                 AnimPoseSpaces=Bloc(WORLD='monde'),
                 AnimPoseExtensions=Bloc(get_bone_names=lambda _: ['root', 'foot_l', 'foot_r'], get_bone_pose=os))
        self.v.garde = lambda _: rep
        with patch.dict(sys.modules, unreal=u), patch.object(sys, 'path', list(sys.path)):
            rapport = self.v.relever()
        self.assertEqual(json.loads((rep/'Saved/Automation/Gestes-releve.json').read_text('utf8')), rapport)
        self.assertEqual(len([f for f in rep.rglob('*') if f.is_file()]), 1)
        self.assertEqual(rapport['Kwang LevelStart']['refus'], ['absent du projet'])
        self.assertEqual(rapport['Kwang Idle_Noise']['refus'], ['clip additif'])
        self.assertEqual((rapport['Kwang Idle']['refus'], rapport['Kwang Idle']['reserves']), ([], []))
        self.assertAlmostEqual(rapport['Kwang Emote_RallyUp']['trajet_cm'], 38.4, delta=1.)
        self.assertEqual({k for k, f in rapport.items() if f['retenu']},
                         {k+' '+n for k, noms in h.CLIPS.items() for n in noms.values()})

    def test_parcours(self):
        """Les poses passent par la partie en cours, chacune suivie de sa capture."""
        sys.path.insert(0, str(EDITEUR))
        self.addCleanup(sys.path.remove, str(EDITEUR))
        pas = self.v.parcours()
        captures = [a[1] for a in pas if a[0] == 'capture']
        self.assertEqual(len(captures), len(set(captures)))
        self.assertEqual(len(captures), self.v.POSES*sum(map(len, self.v.CANDIDATS.values())))
        self.assertEqual({a[0] for a in pas}, {'attendre', 'touche', 'sans-heros', 'temps', 'faire', 'capture'})
        # Le banc arrête une série au bout de 420 s.
        self.assertLess(sum(a[1] if a[0] == 'attendre' else .7 if a[0] == 'capture' else .1 for a in pas), 300.)

    def test_pose(self):
        appels = []
        c = Bloc(play_animation=lambda clip, b: appels.append((clip.get_name(), b)), set_play_rate=appels.append,
                 set_position=lambda t, n: appels.append(round(t, 2)))
        guet = Bloc(pnj={'Lame': 1}, fermer=lambda: appels.append('fermer'))
        s = Bloc(guet=guet, objects={'Veille_Lame': Bloc(skeletal_mesh_component=c)})
        avis = []
        u = Bloc(load_asset=lambda n: None if 'Absent' in n else Objet(n, duree=2.), log_warning=avis.append)
        self.v.poser('Kwang', 'Emote_RallyUp', 0)(s, u)
        self.v.poser('Kwang', 'Absent', 3)(s, u)
        self.assertEqual(appels, ['fermer', ('Emote_RallyUp', False), 0., .04])
        self.assertEqual((guet.pnj, len(avis)), ({}, 1))

    @unittest.skipUnless(importlib.util.find_spec('PIL'), 'Pillow absent')
    def test_planche(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as dossier:
            with self.assertRaises(FileNotFoundError):
                self.v.assembler(dossier)
            Image.new('RGB', (1920, 1080), (0, 200, 0)).save(Path(dossier)/'Yin-Idle_Combat-1.png')
            chemin, = self.v.assembler(dossier, hauteur=100)
            with Image.open(chemin) as planche:
                self.assertEqual(planche.size, (90*self.v.POSES, 126*len(self.v.CANDIDATS['Yin'])))
                vert, gris = planche.getpixel((45, 76)), planche.getpixel((135, 76))
            self.assertGreater(vert[1], vert[0]+100)
            self.assertLess(max(gris)-min(gris), 12)


if __name__ == '__main__':
    unittest.main()
