import importlib.util
import math
from pathlib import Path
import random
from types import SimpleNamespace
import unittest

from orea_mouvement import (AXES, BASSIN, Ancre, Cadence, Pilote, cadence, derive, direction, levee, manque,
                            mesurer_cycle, plancher, poids_ik, sequences, tournure)


def editeur(nom):
    chemin = Path(__file__).resolve().parents[1]/'editor'/(nom+'.py')
    spec = importlib.util.spec_from_file_location(nom, chemin)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def foulee(allure=510., duree=.72, porte=.3, n=432):
    """Un pied de course : pose freinée, appui irrégulier, talon qui se lève, retour en l'air."""
    piste, x = [], 0.
    for i in range(n+1):
        f = i/n
        if f <= porte:
            g = f/porte
            piste.append((x, 12.9+(0. if g < .75 else 3.*((g-.75)/.25)**2)))
            x -= allure*(1.+.1*math.sin(2*math.pi*g))*duree/n
            fin = x
        else:
            g = (f-porte)/(1.-porte)
            piste.append((fin*(.5+.5*math.cos(math.pi*g)), 12.9+3.*(1.-g)**2+34.*math.sin(math.pi*g)))
    return piste


def pas_complet(allure=510., duree=.6, porte=.39, n=360):
    """Cheville, talon et pointe d'un pied qui roule sans glisser : talon, à plat, pointe, retour en l'air."""
    PIED, poses = 17.5, []
    for i in range(n+1):
        f = i/n
        if f <= porte:
            g = f/porte
            angle = .35*(1.-g/.3) if g < .3 else 0. if g < .5 else -.6*((g-.5)/.5)**1.5
            sol = -allure*f*duree
            talon = [sol, 0.] if angle >= 0. else [sol+PIED*(1.-math.cos(angle)), -PIED*math.sin(angle)]
            fin = talon
        else:
            g = (f-porte)/(1.-porte)
            angle = -.6+.95*(.5-.5*math.cos(math.pi*g))
            talon = [fin[0]*(.5+.5*math.cos(math.pi*g)), fin[1]*(1.-g)+34.*math.sin(math.pi*g)]
        c, s = math.cos(angle), math.sin(angle)
        poses.append((talon[0]+5.*c-12.9*s, talon[1]+5.*s+12.9*c, *talon, talon[0]+PIED*c, talon[1]+PIED*s))
    return poses


def a_plat(x, montre=None, hauteur=0.):
    """Un pied à plat dont la cheville est en `x`, vu en `montre`."""
    vu = x if montre is None else montre
    return (x, 0., 12.), [((x-5., 0.), hauteur, (vu-5., 0.)), ((x+13., 0.), hauteur, (vu+13., 0.))]


class TestsAncre(unittest.TestCase):
    """La boucle du jeu rejouée : images irrégulières, cible posée après l'évaluation de la pose."""
    def courir(self, piste, duree, vitesse, distance, tenir, attache, graine=1):
        def lire(phase):
            f = phase % 1*(len(piste)-1)
            i = min(int(f), len(piste)-2)
            return [a*(1-f+i)+b*(f-i) for a, b in zip(piste[i], piste[i+1])]
        hasard, base, temps = random.Random(graine), 0., 0.
        phases, poids, cibles = [0., .5], [0., 0.], [None, None]
        ancres = [Ancre(attache), Ancre(attache)]
        vus, self.etirement = [[], []], 0.
        rythme = Cadence()
        while temps < 6.:
            dt = .0195*hasard.uniform(.88, 1.12)
            part = rythme.part(dt)
            temps += dt
            arrivee = base+vitesse*dt
            for i in (0, 1):
                phases[i] += cadence(distance, duree, vitesse)*dt/duree
                x, z, *points = lire(phases[i])
                dx = dz = 0.
                if cibles[i] is not None:
                    dx = poids[i]*(cibles[i][0]-(arrivee if attache else base)-x)
                    dz = poids[i]*(cibles[i][1]-z)
                contacts = [((arrivee+a, 0.), h, (arrivee+a+dx, 0.)) for a, h in (points[:2], points[2:])]
                vus[i].append((temps, [(c[2][0], c[1]+dz) for c in contacts]))
                self.etirement = max(self.etirement, math.hypot(dx, dz))
                hauteur = min(c[1] for c in contacts)
                a, _, b = ancres[i].avancer(dt, (arrivee+x, 0., z), contacts, (arrivee, 0., 0.), tenir, part)
                facteur = max(0., min(1., (13.-hauteur)/8.))
                cibles[i] = (a, max(12.9, b)) if facteur else cibles[i]
                poids[i] = 0. if not facteur else poids[i]+(facteur-poids[i])*(1.-math.exp(-32.*dt))
            base = arrivee
        # Même définition que le relevé dans Unreal : le contact le plus bas, arrêté, et la somme des deux glisses.
        glisses = []
        for vu in vus:
            suite, nombre = [[], []], 0
            for (t, avant), (s, apres) in zip(vu, vu[1:]):
                k = min((0, 1), key=lambda n: apres[n][1])
                if apres[k][1] < 2.5 and abs(apres[k][0]-avant[k][0])/(s-t) < vitesse/3:
                    if not suite[k] and avant[k][1] < 2.5:
                        suite[k].append(avant[k][0])
                    suite[k].append(apres[k][0])
                    nombre += 1
                    continue
                if nombre >= 3:
                    glisses.append(sum(max(p)-min(p) for p in suite if p))
                suite, nombre = [[], []], 0
        return glisses

    def test_allure_retrouvee(self):
        p = foulee()
        q = p[len(p)//2:]+p[1:len(p)//2+1]
        self.assertAlmostEqual(mesurer_cycle(.72, [p, q])/.72, 510., delta=8.)

    def test_image_qui_accroche(self):
        """Une image trois fois plus longue : la cible vise l'image suivante, pas un élan trois fois trop grand."""
        for attache in (True, False):
            with self.subTest(attache=attache):
                ancre, rythme, x = Ancre(attache), Cadence(), 0.
                for dt in [.016]*9+[.048]:
                    x += 600.*dt
                    vise = ancre.avancer(dt, *a_plat(x, hauteur=20.), (x, 0., 0.), True, rythme.part(dt))[0]
                # Attaché, le corps avance avant la pose. Sinon le script le replace après, d'autant.
                self.assertAlmostEqual(vise, x+(600.*.016 if attache else 0.))
        # Posé à 8 cm de l'animation, il tient encore : l'élan de l'image longue l'aurait arraché à 10 cm.
        ancre, rythme, x = Ancre(True), Cadence(), 0.
        for dt in [.016]*5+[.048]:
            x += 60.*dt
            cible = ancre.avancer(dt, *a_plat(x, 0.), (x, 0., 0.), True, rythme.part(dt))[0]
        self.assertAlmostEqual(cible, 0.)

    def test_cadence(self):
        c = Cadence()
        self.assertEqual(c.part(0.), 1.)
        for _ in range(9):
            self.assertEqual(c.part(.016), 1.)
        self.assertAlmostEqual(c.part(.048), 1./3.)
        self.assertAlmostEqual(c.part(.008), 2.)
        for _ in range(9):
            lent = c.part(.03)
        self.assertEqual(lent, 1., 'une machine plus lente reste prévue trop vite')

    def test_pied_pose_immobile(self):
        """Une cadence fausse de 8 % ferait glisser chaque appui de 8 à 9 cm. Tenu, il en garde moins de la moitié."""
        p = pas_complet()
        for graine, vitesse in enumerate((400., 460.)):
            for erreur in (.92, 1.08):
                with self.subTest(vitesse=vitesse, erreur=erreur):
                    libres = self.courir(p, .6, vitesse, 510*.6*erreur, False, True, graine)
                    tenus = self.courir(p, .6, vitesse, 510*.6*erreur, True, True, graine)
                    self.assertGreater(min(len(libres), len(tenus)), 8)
                    self.assertGreater(sum(libres)/len(libres), 7.)
                    self.assertLess(sum(tenus)/len(tenus), 3.5)
                    # Prédiction comprise, la jambe ne s'étire jamais de plus de deux fois l'écart permis.
                    self.assertLess(self.etirement, 2*Ancre.ECART)

    def test_teleportation(self):
        a = Ancre(True)
        for n in range(5):
            a.avancer(.02, *a_plat(n*.1), (n*8., 0., 0.), True)
        self.assertIsNotNone(a.point)
        self.assertEqual(a.avancer(.02, *a_plat(5000.), (5000., 0., 0.), True), (5000., 0., 12.))
        self.assertIsNone(a.point)

    def test_demi_tour_libere(self):
        """Un pied trop loin de l'animation est rendu avant que la jambe ne s'étire."""
        a, vu = Ancre(True), 0.
        for n in range(30):
            x = .6*n
            vu = a.avancer(.02, *a_plat(x, vu), (4.*n, 0., 0.), True)[0]
            self.assertLess(abs(vu-x), Ancre.ECART+1.)

    def test_longue_pause(self):
        a = Ancre(True)
        a.avancer(.02, *a_plat(0.), (0., 0., 0.), True)
        self.assertEqual(a.avancer(.5, *a_plat(3.), (2., 0., 0.), True), (3., 0., 12.))

    def test_prise_sans_saut(self):
        """Le pied est tenu là où il est affiché, même si l'animation est déjà ailleurs."""
        a = Ancre(True)
        a.avancer(.02, *a_plat(0.), (0., 0., 0.), True)
        self.assertAlmostEqual(a.avancer(.02, *a_plat(1., 3.), (8., 0., 0.), True)[0], 3.)
        self.assertAlmostEqual(a.avancer(.02, *a_plat(2., 3.), (16., 0., 0.), True)[0], 3.)

    def test_hauteurs_prevues(self):
        """La cible sert une image plus tard : les hauteurs du talon et de la pointe sont prolongées comme elle."""
        ancre = Ancre(True)
        ancre.avancer(.02, *a_plat(0., hauteur=9.), (0., 0., 0.), True)
        self.assertEqual(ancre.prevues, [9., 9.])
        ancre.avancer(.02, *a_plat(-8., hauteur=6.), (8., 0., 0.), True)
        self.assertEqual(ancre.prevues, [3., 3.])
        ancre.avancer(.5, *a_plat(-16., hauteur=4.), (16., 0., 0.), True)
        self.assertEqual(ancre.prevues, [4., 4.], 'après une pause, aucune vitesse connue')

    def test_bascule_sur_la_pointe(self):
        """Le talon se lève : la cheville monte et avance autour de la pointe, qui ne bouge pas."""
        a, pointe = Ancre(True), 13.
        a.avancer(.02, *a_plat(0.), (0., 0., 0.), True)
        a.avancer(.02, *a_plat(0.), (8., 0., 0.), True)
        self.assertEqual(a.porteur, 0)
        for n in range(1, 8):
            angle = .1*n
            recul, haut = 13.*math.cos(angle)+10.*math.sin(angle), 13.*math.sin(angle)+10.*math.cos(angle)
            cheville = (pointe-recul, 0., haut+2.)
            talon = (pointe-18.*math.cos(angle), 0.)
            x, _, z = a.avancer(.02, cheville, [(talon, 18.*math.sin(angle), talon),
                                                ((pointe, 0.), 0., (pointe, 0.))], (8.+8.*n, 0., 0.), True)
        self.assertEqual((a.porteur, a.point), (1, (pointe, 0.)))
        angle += .1
        self.assertAlmostEqual(x, pointe-13.*math.cos(angle)-10.*math.sin(angle), delta=.3)
        self.assertAlmostEqual(z, 2.+13.*math.sin(angle)+10.*math.cos(angle), delta=.3)


class TestsSol(unittest.TestCase):
    """Le sol est cherché sous le talon et sous la pointe, au centimètre."""
    def test_levee(self):
        for cas, sols, hauteurs, attendu in (
                ('à plat', (0., 0.), (0., 0.), 0.),
                ('talon sur un joint, pointe sur le pavé', (-2.5, 0.), (0., 0.), 0.),
                ('pointe sur un pavé plus haut', (0., 2.5), (0., 0.), 2.5),
                ('marche de 15 cm', (15., 15.), (0., 0.), 15.),
                ('creux', (-4., -4.), (0., 0.), -4.),
                ('la pointe pousse sous le sol', (0., 0.), (9., -3.), 3.),
                ('pied en l’air', (0., 0.), (20., 12.), 0.),
                ('pied en l’air au-dessus d’une marche', (10., 10.), (20., 12.), 10.)):
            with self.subTest(cas):
                self.assertAlmostEqual(levee(sols, hauteurs), attendu)
                # Après correction, aucun des deux points ne traverse son sol.
                self.assertGreaterEqual(min(h+levee(sols, hauteurs)-s for h, s in zip(hauteurs, sols)), -1e-9)

    def test_plancher(self):
        """Une bille lancée de haut en bas : sa hauteur d'arrêt moins son rayon donne le sol."""
        appels = []
        def tracer(monde, haut, bas, rayon, profil, complexe, ignores, *_):
            appels.append((monde, haut, bas, rayon, profil, complexe, ignores))
            return touche
        u = SimpleNamespace(Vector=lambda *p: p, DrawDebugTrace=SimpleNamespace(NONE=0),
                            SystemLibrary=SimpleNamespace(sphere_trace_single_by_profile=tracer))
        touche = SimpleNamespace(to_tuple=lambda: (0, 0, 0, 0, SimpleNamespace(z=7811.9)))
        self.assertAlmostEqual(plancher(u, 'monde', 1., 2., 7808., ['héros']), 7808.9)
        self.assertEqual(appels[0], ('monde', (1., 2., 7847.), (1., 2., 7770.), 3., 'Pawn', False, ['héros']))
        touche = None
        self.assertIsNone(plancher(u, 'monde', 1., 2., 7808., []))


class TestsTournure(unittest.TestCase):
    def test_axes(self):
        """Dans une direction que l'animation connaît, le corps reste face à la visée."""
        for yaw in (-170., 0., 37., 180., 300.):
            for cap, (avant, droite) in AXES.items():
                a = math.radians(yaw)
                vx = 400.*(avant*math.cos(a)-droite*math.sin(a))
                vy = 400.*(avant*math.sin(a)+droite*math.cos(a))
                self.assertAlmostEqual(tournure(vx, vy, yaw, cap), 0., places=6)

    def test_diagonales(self):
        """Partout ailleurs, il tourne du reste : jamais plus de 60 degrés, le seuil que suivre() accepte."""
        for yaw in (0., 120., -95.):
            cap = 'Fwd'
            for pas in range(0, 1080, 3):
                a = math.radians(yaw+pas)
                vx, vy = 400.*math.cos(a), 400.*math.sin(a)
                cap = direction(vx, vy, yaw, cap)
                angle = tournure(vx, vy, yaw, cap)
                self.assertLess(abs(angle), 60., (yaw, pas, cap))
                # Une fois tourné, l'axe de l'animation est exactement celui de la course.
                avant, droite = AXES[cap]
                b = math.radians(yaw+angle)
                self.assertAlmostEqual(avant*math.cos(b)-droite*math.sin(b), math.cos(a), places=6)
                self.assertAlmostEqual(avant*math.sin(b)+droite*math.cos(b), math.sin(a), places=6)


class TestsPas(unittest.TestCase):
    def setUp(self):
        self.m = {k: {'duree': .64, 'distance': 256} for k in sequences('Kwang')}
        self.m['Jog_Right']['distance'] = 192
        self.p = Pilote('Kwang', self.m)

    def test_repere(self):
        for cap, (x, y) in AXES.items():
            self.assertEqual(direction(x, y, 0, None), cap)
            self.assertEqual(direction(-y, x, 90, None), cap)
        self.assertEqual(direction(95, 100, 0, 'Fwd'), 'Fwd')
        self.assertEqual(direction(95, 100, 0, 'Right'), 'Right')
        self.assertEqual(direction(50, 100, 0, 'Fwd'), 'Right')

    def test_cycle(self):
        p = [(160-4*i, 9.) for i in range(25)] + [(160-i, 19.) for i in range(25, 61)]
        self.assertAlmostEqual(mesurer_cycle(.6, [p, p]), 240.)
        for pts in ([], [p], [p[:5], p], [p, [(0, 0)]*50]):
            with self.assertRaises(ValueError):
                mesurer_cycle(.6, pts)

    def test_cadence(self):
        self.assertAlmostEqual(cadence(256, .64, 400), 1)
        self.assertAlmostEqual(cadence(192, .64, 400), 4/3)
        for valeur in (0, math.nan, -1):
            with self.assertRaises(ValueError):
                cadence(valeur, 1, 200)

    def test_petits_pas(self):
        for v in (0., 8., 20., 60., 250.):
            self.assertAlmostEqual(400*cadence(256, .64, v), v)

    def test_departs_arrets(self):
        for cap, (x, y) in AXES.items():
            p = Pilote('Yin', self.m)
            jouer = lambda vx, vy: p.avancer(.1, vx, vy, 0, 0, False)
            self.assertEqual(jouer(0, 0).nom, 'Idle_Combat')
            self.assertEqual(jouer(x*240, y*240).nom, 'Jog_'+cap+'_Start')
            for _ in range(4):
                pas = jouer(x*400, y*400)
            self.assertEqual(pas.nom, 'Jog_'+cap)
            self.assertTrue(pas.boucle)
            self.assertGreater(pas.fondu, 0)
            self.assertAlmostEqual(pas.vitesse, 4/3 if cap == 'Right' else 1)
            self.assertEqual(jouer(0, 0).nom, 'Jog_'+cap+'_Stop')
            for _ in range(5):
                pas = jouer(0, 0)
            self.assertEqual(pas.nom, 'Idle_Combat')

    def test_saut(self):
        def pas(vz, air):
            return self.p.avancer(.08, 0, 0, vz, 0, air).nom
        self.assertEqual(pas(400, True), 'Jump_Start')
        self.assertEqual(pas(-22, True), 'Jump_Apex')
        self.assertEqual(pas(0, False), 'Jump_Land')
        self.assertEqual(pas(0, False), 'Jump_Land')
        self.assertEqual(pas(0, False), 'Idle')

    def test_repos_des_heros_a_l_allure_du_clip(self):
        # Le graphe lit la cadence au repos aussi : elle doit y valoir 1, même juste après une course.
        for vitesse in (0, 250, 600, 0, 0, 900, 0):
            for _ in range(12):
                pas = self.p.avancer(.05, vitesse, 0, 0, 0, False)
                if pas.nom == 'Idle':
                    self.assertEqual(pas.vitesse, 1.)
        self.assertEqual(pas.nom, 'Idle')

    def test_interruption(self):
        self.assertEqual(self.p.avancer(.02, 20, 0, 0, 0, False, 'Attaque').nom, 'Attaque')
        self.assertEqual(self.p.avancer(.02, 0, 0, 0, 0, False).nom, 'Jog_Fwd_Stop')

    def test_appui(self):
        self.assertEqual(derive([(0, 1), (3, 5), (0, 1)]), 5.)
        with self.assertRaises(ValueError):
            derive([(0, 0)])
        self.assertEqual(poids_ik(0, True), 0)
        self.assertEqual(poids_ik(450, False), 1)
        self.assertEqual(poids_ik(1375, False), .5)
        self.assertEqual(poids_ik(2000, False), 0)

    def test_bassin_utile_seulement(self):
        """Jambe de 80 cm, hanche à 90 : la cible à 12 cm du sol est atteinte, une marche plus bas ne l'est pas."""
        hanche = 0., 0., 90.
        self.assertEqual(manque(hanche, (0., 0., 12.), 80., 12.), 0.)
        # Un pavé creux de 2 cm, jambe déjà tendue : le bassin n'a pas à trembler pour si peu.
        self.assertEqual(manque(hanche, (20., 0., 10.), 80., 12.), 0.)
        # Une marche de 16 cm plus bas : la hanche descend de ce que la jambe n'atteint pas, pas davantage.
        self.assertAlmostEqual(manque(hanche, (0., 0., -4.), 80., 12.), 94.-.985*80.)
        self.assertLess(manque(hanche, (0., 0., -4.), 80., 12.), manque(hanche, (25., 0., -4.), 80., 12.))
        # Un trou de 60 cm ne fait pas s'asseoir le héros.
        self.assertEqual(manque(hanche, (0., 0., -48.), 80., 12.), BASSIN)

    def test_construction(self):
        clips = {k: {'asset': '/Game/'+k} for k in sequences('Kwang')}
        texte = editeur('astra_animation').graphe('Kwang', clips, [{'os': 'foot_l'}, {'os': 'foot_r'}])
        self.assertEqual(texte.count('SequencePlayer'), len(clips))
        # Les quatre courses et le repos suivent la cadence, jamais le saut ni les départs.
        self.assertEqual(texte.count('self.AstraCadence'), 5)
        cadences = {k: 'AstraCadence' in ligne for k, ligne in zip(sequences('Kwang'), texte.splitlines()[1:])}
        self.assertEqual({k for k, suit in cadences.items() if suit}, {'Idle', *('Jog_'+d for d in AXES)})
        self.assertEqual(texte.count('bAlwaysUpdateSourcePose'), 2)
        self.assertEqual(texte.count('UseCachedPose'), 2)
        self.assertIn('ResetChildOnActivate', texte)
        self.assertIn('spine_02', texte)
        self.assertIn('bMeshSpaceRotationBlend` true', texte)
        for i, nom in enumerate(sequences('Kwang')):
            self.assertIn(f'`BlendPose_{i}` Pas{i} ', texte)
            self.assertIn(f'Pas{i} (`SequencePlayer` :`Sequence` "/Game/{nom}"', texte)
        self.assertLess(texte.index('TwoBoneIK'), texte.index('UpperBody'))
        self.assertLess(texte.index('UpperBody'), texte.index('LayeredBoneBlend'))
        self.assertLess(texte.index('LayeredBoneBlend'), texte.index('DefaultSlot'))
        self.assertEqual(texte.count('TwoBoneIK'), 2)
        # Le bassin descend avant les deux jambes : elles se replient ensuite vers leurs marches.
        ligne, = [l for l in texte.splitlines() if 'bind Bassin ' in l]
        for morceau in (':`ComponentPose` Composant ', '"pelvis"', 'BMM_Additive', 'BCS_ComponentSpace', 'self.AstraBassin'):
            self.assertIn(morceau, ligne)
        jambe, = [l for l in texte.splitlines() if 'bind Jambe0 ' in l]
        self.assertIn(':`ComponentPose` Bassin ', jambe)
        # Chaque pied garde son cap juste après sa jambe, avant les gestes.
        for i, pied in enumerate(('foot_l', 'foot_r')):
            ligne, = [l for l in texte.splitlines() if f'bind Pied{i} ' in l]
            for morceau in (f':`ComponentPose` Jambe{i} ', f'"{pied}"', 'BMM_Additive', 'BCS_ComponentSpace', f'self.AstraTour{i}'):
                self.assertIn(morceau, ligne)
        self.assertIn(':`ComponentPose` Pied0 ', texte)
        self.assertIn('`ComponentToLocalSpace` :`ComponentPose` Pied1', texte)
        self.assertEqual(texte.count('('), texte.count(')'))
        self.assertIn('DefaultSlot', texte)
        self.assertIn('AstraPoids1', texte)

    def test_mesures(self):
        m = editeur('astra_mesures')
        self.assertEqual(m.bilan(range(1, 101))['p95'], 95)
        with self.assertRaises(ValueError):
            m.bilan([1]*59)
        def rapport(phase, pluie):
            return dict(phase=phase, statut='réussi', vues={
                k: dict(conditions=[pluie], lecteur=m.LECTEURS[phase], **m.bilan([15.]*100)) for k in m.VUES})
        avant = rapport('avant', True)
        self.assertEqual(m.comparer(avant, rapport('apres', True))['duel']['moyenne'], 0.)
        with self.assertRaises(ValueError):
            m.comparer(avant, rapport('apres', False))

    def test_interdit_original(self):
        from unittest.mock import Mock, patch
        script = editeur('astra_releve')
        u = Mock()
        u.Paths.convert_relative_path_to_full.return_value = str(Path.home()/'projects/AelyraOrea')
        with self.assertRaises(RuntimeError):
            script.garde(u, script.NIVEAU)
        u.get_editor_subsystem.assert_not_called()
        u.EditorLoadingAndSavingUtils.save_map.assert_not_called()
        u.Paths.convert_relative_path_to_full.return_value = str(Path.home()/'projects/AelyraOrea-Astra')
        with patch.object(Path, 'is_file', return_value=True):
            for commande in ('', '-ModelContextProtocolPort=8000', '-ModelContextProtocolPort=80010'):
                u.SystemLibrary.get_command_line.return_value = commande
                with self.assertRaises(RuntimeError):
                    script.garde(u, script.NIVEAU)
        u.get_editor_subsystem.assert_not_called()

    def test_temps_non_physiques(self):
        m = editeur('astra_mesures')
        for dernier in (float('nan'), -4., 0., math.inf):
            with self.assertRaises(ValueError):
                m.bilan([16.]*61+[dernier])
        self.assertEqual(m.bilan([12.]*100+[90.])['sup50'], 1)
