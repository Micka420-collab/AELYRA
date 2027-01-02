"""Choix du profil, preuve du lecteur mesuré et reprise de construction, sans Unreal.

Le moteur est remplacé par des doublures : ces essais prouvent la logique, pas le rendu ni les graphes.
"""
import copy
import importlib.util
import itertools
import json
import math
import os
import re
from pathlib import Path
import sys
import tempfile
from types import ModuleType, SimpleNamespace as Bloc
import unittest
from unittest.mock import MagicMock, patch

import orea_mouvement as mouvement
from orea_mouvement import Pivot

RACINE = Path(__file__).resolve().parents[1]
PASSAGES = itertools.count(1)


def editeur(nom):
    spec = importlib.util.spec_from_file_location(nom, RACINE/'editor'/(nom+'.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def objet(nom, **valeurs):
    return Bloc(get_name=lambda: nom.rsplit('/', 1)[-1], get_path_name=lambda: nom,
                get_editor_property=valeurs.__getitem__)


class Corps:
    """Composant du héros : retient le mode d'animation comme le fait Unreal."""
    def __init__(self, squelette):
        self.skeletal_mesh_asset = objet('Modele', skeleton=objet(squelette))
        self.mode = 'séquence'
        self.classe = None
        self.absolu = False

    def set_absolute(self, lieu, cap, echelle):
        assert not lieu and not echelle
        self.absolu = cap

    def get_animation_mode(self):
        return self.mode

    def play_animation(self, clip, boucle):
        self.mode = 'séquence'

    def set_anim_instance_class(self, classe):
        self.mode, self.classe = 'blueprint', classe

    def get_anim_instance(self):
        return MagicMock()

    def add_tick_prerequisite_component(self, composant):
        self.avant = composant

    def remove_tick_prerequisite_component(self, composant):
        assert self.avant is composant
        self.avant = None


def moteur(contenu):
    u = MagicMock()
    u.AnimationMode = Bloc(ANIMATION_BLUEPRINT='blueprint', ANIMATION_SINGLE_NODE='séquence')
    u.Paths.convert_relative_path_to_full.return_value = str(contenu)
    u.load_asset.side_effect = lambda chemin: Bloc(generated_class=lambda: chemin, get_name=lambda: chemin)
    # Caméra à 30 m : les appuis au sol sont coupés, ils ont leurs propres essais.
    camera = u.GameplayStatics.get_player_camera_manager.return_value.get_camera_location.return_value
    camera.__sub__.return_value.length.return_value = 3000.
    return u


class Ciel(Bloc):
    """La pluie demandée tombe aussitôt."""
    wet = property(lambda self: self.target)


class Heros(unittest.TestCase):
    SQUELETTES = {'Kwang': '/P/Kwang_Skeleton', 'Yin': '/P/Yin_Skeleton', 'Voyageur': '/P/Kwang_Skeleton'}

    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.contenu = Path(dossier.name)
        self.anim = self.contenu/'Orea/Astra/Anim'
        self.anim.mkdir(parents=True)
        for profil in ('Kwang', 'Yin'):
            clips = {k: dict(asset='/P/'+k, duree=.6, distance=240.) for k in mouvement.sequences(profil)}
            (self.anim/('Foulees_'+profil+'.json')).write_text(json.dumps(
                dict(squelette=self.SQUELETTES[profil], pieds=[], clips=clips)), 'utf8')
        self.u = moteur(self.contenu)
        actif = patch.dict(sys.modules, unreal=self.u)
        actif.start()
        self.addCleanup(actif.stop)
        self.g = Bloc(s=MagicMock(now=1.), anim={k: [objet('/P/Attaque')]*8 for k in self.SQUELETTES})
        self.g.s.pawn.get_actor_rotation.return_value.yaw = 0.

    def choisir(self, voie, squelette=None):
        """Ce que fait commit(), une fois le raccord posé."""
        g = self.g
        g.active, g.last = voie, ''
        g._astra, g._astra_actif, g._astra_echec = None, False, False
        g.actor = MagicMock()
        g.actor.skeletal_mesh_component = Corps(squelette or self.SQUELETTES.get(voie, '/P/Autre'))
        return g

    def image(self, i=0):
        self.g.s.now += .016
        conduit = mouvement.suivre(self.g, i, Bloc(x=0., y=0., z=0.), False)
        if not conduit and self.g.last != i:
            self.g.actor.skeletal_mesh_component.play_animation(None, True)
            self.g.last = i
        return conduit


class TestsEmplacements(Heros):
    """Les gestes sont des doublures, aucun asset du pack dans ces essais."""
    def test_jambes_independantes_du_geste(self):
        for voie in self.SQUELETTES:
            for slot in ('UpperBody', 'DefaultSlot'):
                with self.subTest(voie=voie, slot=slot):
                    g = self.choisir(voie)
                    self.assertTrue(self.image())
                    animation = g._astra
                    inst = animation.instance
                    inst.is_slot_active.side_effect = lambda s: s == slot
                    animation.sol = MagicMock()
                    for i, (x, y, z, air, attendu) in enumerate((
                        (0., 0., 0., False, animation.pilote.repos),
                        (360., 0., 0., False, 'Jog_Fwd_Start'),
                        (360., 0., 0., False, 'Jog_Fwd'),
                        (0., 360., 0., False, 'Jog_Right'),
                        (0., 360., 400., True, 'Jump_Start'),
                        (0., 360., -40., True, 'Jump_Apex'),
                        (0., 360., 0., False, 'Jump_Land'),
                    )):
                        g.s.now += .25
                        g.last = '' if i == 2 else g.last
                        self.assertTrue(mouvement.suivre(g, 7 if i == 2 else 5, Bloc(x=x, y=y, z=z), air))
                        self.assertIs(g._astra, animation)
                        self.assertEqual(animation.derniere_pose, attendu)
                        self.assertEqual(animation.sol.call_args.args[2:], (
                            air or slot == 'DefaultSlot', attendu.startswith('Jog_'), attendu == animation.pilote.repos))
                        inst.set_editor_property.assert_any_call('AstraIndice', animation.indices[attendu])
                    inst.is_slot_active.side_effect = lambda _: False
                    self.assertTrue(self.image(5))
                    inst.play_slot_animation_as_dynamic_montage.assert_not_called()
                    inst.montage_stop.assert_not_called()
                    inst.montage_set_play_rate.assert_not_called()

    def test_geste_existant_une_seule_fois(self):
        g = self.choisir('Yin')
        self.assertTrue(self.image(1))
        inst = g._astra.instance
        inst.is_slot_active.return_value = False
        for index, slot in ((5, 'UpperBody'), (6, 'UpperBody'), (7, 'DefaultSlot')):
            for _ in range(3):
                self.assertTrue(self.image(index))
            inst.play_slot_animation_as_dynamic_montage.assert_called_once_with(
                g.anim[g.active][index], slot, .065, .15, 1., 1)
            inst.reset_mock()

    def test_geste_entier_en_course(self):
        """Un geste de tout le corps figerait les jambes d'un héros qui court : il passe au haut du corps."""
        g = self.choisir('Kwang')
        self.assertTrue(self.image())
        inst, actif = g._astra.instance, [None]
        inst.is_slot_active.side_effect = lambda s: s == actif[0]
        jouer = inst.play_slot_animation_as_dynamic_montage
        jouer.side_effect = lambda clip, slot, *_: actif.__setitem__(0, slot) or True
        def image(vx, i=7):
            g.s.now += .1
            self.assertTrue(mouvement.suivre(g, i, Bloc(x=vx, y=0., z=0.), False))
        clip = g.anim[g.active][7]
        # Lancé en courant.
        for _ in range(3):
            image(400.)
        jouer.assert_called_once_with(clip, 'UpperBody', .065, .15, 1., 1)
        # Lancé à l'arrêt, puis la course part : le geste continue d'où il en était.
        actif[0] = None
        image(0., 0)
        jouer.reset_mock()
        image(0.)
        image(60.)
        jouer.assert_called_once_with(clip, 'DefaultSlot', .065, .15, 1., 1)
        image(400.)
        image(400.)
        self.assertEqual(jouer.call_count, 2)
        self.assertEqual(jouer.call_args.args[:7], (clip, 'UpperBody', .065, .15, 1., 1, -1.))
        self.assertAlmostEqual(jouer.call_args.args[7], .2)
        # Le geste d'un autre système n'est jamais repris.
        image(0., 0)
        jouer.reset_mock()
        actif[0] = 'DefaultSlot'
        image(0.)
        image(400.)
        jouer.assert_not_called()

    def test_graphe_incompatible_rend_la_main(self):
        g = self.choisir('Kwang')
        self.assertTrue(self.image())
        g._astra.instance.set_editor_property.side_effect = RuntimeError('variable absente')
        self.assertFalse(mouvement.suivre(g, 1, Bloc(x=400., y=0., z=0.), False))
        self.assertFalse(self.image(1))
        self.assertTrue(g._astra_echec)
        self.assertEqual('séquence', g.actor.skeletal_mesh_component.mode)


def tourner_comme_unreal(r, v):
    """Le vecteur tourné par un Rotator : mêmes signes que le moteur, dont le tangage lève l'avant."""
    (sp, cp), (sy, cy), (sr, cr) = ((math.sin(math.radians(t)), math.cos(math.radians(t))) for t in (r.pitch, r.yaw, r.roll))
    axes = ((cp*cy, cp*sy, sp), (sr*sp*cy-cr*sy, sr*sp*sy+cr*cy, -sr*cp), (-(cr*sp*cy+sr*sy), cy*sr-cr*sp*sy, cr*cp))
    return tuple(sum(v[k]*axes[k][j] for k in range(3)) for j in range(3))


class TestsAncrage(Heros):
    """Le corps suit la capsule dans la même image, et redevient libre au menu."""
    def test_attache_puis_detache(self):
        g = self.choisir('Kwang')
        g.actor.get_attach_parent_actor.return_value = g.s.pawn
        self.assertTrue(self.image())
        g.actor.attach_to_component.assert_called_once()
        self.assertIs(g.actor.attach_to_component.call_args.args[0], g.s.pawn.capsule_component)
        corps = g.actor.skeletal_mesh_component
        self.assertIs(corps.avant, g.s.pawn.character_movement)
        self.assertTrue(all(a.attache for a in g._astra.ancres))
        g._astra.detacher(g.actor)
        g.actor.detach_from_actor.assert_called_once()
        self.assertIsNone(corps.avant)

    def test_attache_refusee(self):
        """Sans attache, le mouvement continue et la cible compense l'image de retard."""
        g = self.choisir('Kwang')
        g.actor.get_attach_parent_actor.return_value = None
        self.assertTrue(self.image())
        self.assertFalse(any(a.attache for a in g._astra.ancres))

    def test_libere_quand_le_lecteur_de_base_reprend(self):
        """Mesure de référence, panne en jeu, attache coupée en route : la capsule rend toujours le héros."""
        def interdire(g):
            g.astra_interdit = True
        def casser(g):
            g._astra.sol = MagicMock(side_effect=RuntimeError('panne'))
        for cas in (interdire, casser):
            with self.subTest(cas=cas.__name__):
                g = self.choisir('Kwang')
                g.astra_interdit = False
                self.assertTrue(self.image())
                corps, liberer = g.actor.skeletal_mesh_component, g.actor.detach_from_actor
                liberer.reset_mock()
                cas(g)
                self.assertFalse(self.image())
                liberer.assert_called_once()
                self.assertIsNone(corps.avant)
                self.assertEqual((g._astra, g._astra_actif), (None, False))
                self.assertEqual(g._astra_echec, cas is casser)
                self.assertFalse(self.image())
                liberer.assert_called_once()
        g = self.choisir('Kwang')
        g.actor.detach_from_actor.reset_mock()
        g.actor.get_attach_parent_actor.side_effect = RuntimeError('coupé')
        self.assertFalse(self.image())
        g.actor.detach_from_actor.assert_called_once()
        self.assertIsNone(g.actor.skeletal_mesh_component.avant)

    def test_joueur_remplace(self):
        g = self.choisir('Kwang')
        self.assertTrue(self.image())
        premier, g.s.pawn = g._astra, MagicMock()
        g.s.pawn.get_actor_rotation.return_value.yaw = 0.
        self.assertTrue(self.image())
        self.assertIsNot(g._astra, premier)
        self.assertIs(g._astra.porteur, g.s.pawn)

    def test_pied_tenu_pendant_la_course(self):
        """La boucle entière de sol() : le pied posé garde le même point quand le corps avance."""
        g = self.choisir('Kwang')
        g.actor.get_attach_parent_actor.return_value = g.s.pawn
        self.assertTrue(self.image())
        a, u = g._astra, self.u
        u.Vector = Vecteur
        lieu, pied = Vecteur(), Vecteur(0., 0., 12.)
        g.actor.get_actor_location.side_effect = lambda: lieu+Vecteur()
        g.actor.skeletal_mesh_component.get_socket_location = lambda _: pied+Vecteur()
        def affiche(os):
            """Ce que montre l'image : l'animation tirée vers la cible de l'image d'avant."""
            cible, p = a.cibles[0], a.poids[0]
            vu = pied+Vecteur() if cible is None else Vecteur(*(
                getattr(pied, k)+p*(getattr(cible, k)-getattr(pied, k)) for k in 'xyz'))
            return vu+(Vecteur(13., 0., -10.) if os == 'ball_l' else Vecteur())
        g.actor.skeletal_mesh_component.transform_from_bone_space = lambda os, v, _: (affiche(os)+v, None)
        camera = u.GameplayStatics.get_player_camera_manager.return_value
        camera.get_camera_location.return_value = MagicMock()
        camera.get_camera_location.return_value.__sub__.return_value.length.return_value = 400.
        u.SystemLibrary.sphere_trace_single_by_profile.side_effect = lambda *_: Bloc(
            to_tuple=lambda: [None]*4+[Vecteur(z=3.)])
        a.attente = 0.
        a.pieds = [dict(os='foot_l', sonde='ik_foot_l', hauteur=12., talon=[-5., 0., -12.],
                        pointe='ball_l', hauteur_pointe=2.)]
        cibles = []
        for n in range(12):
            lieu.x += 8.
            pied.x += .6    # l'animation laisse filer le pied de 0,6 cm par image
            a.sol(g, .02, False, True)
            cibles.append(a.cibles[0])
        tenus = {round(c.x, 6) for c in cibles[1:]}
        self.assertEqual(len(tenus), 1)
        self.assertTrue(.6 <= tenus.pop() <= 1.2)
        self.assertEqual({c.z for c in cibles}, {12.})
        # À l'arrêt, rien n'est tenu : le pied rejoint l'animation sans à-coup.
        ecarts = []
        for n in range(20):
            a.sol(g, .02, False, False)
            ecarts.append(pied.x-a.cibles[0].x)
        self.assertLess(max(abs(q-p) for p, q in zip(ecarts, ecarts[1:])), 2.)
        self.assertLess(abs(ecarts[-1]), .05)
        # En l'air, le point est oublié.
        a.sol(g, .02, True, True)
        self.assertEqual((a.poids[0], a.ancres[0].point, a.ancres[0].cheville), (0., None, None))


    def test_corps_tourne_vers_sa_course(self):
        """En diagonale, le corps s'oriente vers la course. Un geste, un saut ou l'arrêt le rendent à la visée."""
        g, u = self.choisir('Kwang'), self.u
        u.Rotator = lambda **k: Bloc(**k)
        g.s.pawn.get_actor_rotation.return_value.yaw = 30.
        self.assertTrue(self.image())
        actif = [None]
        g._astra.instance.is_slot_active.side_effect = lambda s: s == actif[0]
        def courir(angle, n=60, air=False):
            a = math.radians(30.+angle)
            for _ in range(n):
                g.s.now += .016
                self.assertTrue(mouvement.suivre(g, 1, Bloc(x=400.*math.cos(a), y=400.*math.sin(a), z=0.), air))
            return g._astra.tour
        tourner = g.actor.set_actor_rotation
        self.assertAlmostEqual(courir(0.), 0., places=3)
        tourner.assert_not_called()
        self.assertAlmostEqual(courir(40.), 40., delta=.1)
        # Le modèle regarde à -90 degrés de la capsule.
        self.assertAlmostEqual(tourner.call_args.args[0].yaw, 30.-90.+40., delta=.1)
        # Le tour se prend en douceur : moins de 15 degrés d'une image à l'autre, même en changeant de côté.
        avant, ecarts = g._astra.tour, []
        for _ in range(40):
            ecarts.append(abs(courir(-40., 1)-avant))
            avant = g._astra.tour
        self.assertLess(max(ecarts), 15.1)
        self.assertAlmostEqual(avant, -40., delta=.1)
        for cas in (dict(slot='UpperBody'), dict(slot='DefaultSlot'), dict(air=True)):
            with self.subTest(cas):
                actif[0] = None
                self.assertAlmostEqual(courir(40.), 40., delta=.1)
                actif[0] = cas.get('slot')
                self.assertAlmostEqual(courir(40., air=cas.get('air', False)), 0., delta=.1)
        # À l'arrêt, le corps reste comme la course l'a laissé : il ne pivote pas pour si peu.
        actif[0] = None
        courir(40.)
        for _ in range(60):
            self.image(0)
        self.assertAlmostEqual(g._astra.tour, 40., delta=.1)

    def pantin(self):
        """Un héros réduit à deux jambes : son animation, et ce que le Blueprint en montre vraiment.

        `marche[0](i)` donne la place d'une cheville dans l'animation, avant, côté et hauteur, et `relief[0]` le sol.
        """
        g, u = self.choisir('Yin'), self.u
        u.Rotator, u.Vector = lambda **k: Bloc(**k), Vecteur
        g.actor.get_attach_parent_actor.return_value = g.s.pawn
        self.assertTrue(self.image())
        a, montre, valeurs = g._astra, [0.], {}
        marche, relief = [lambda i: (0., 15. if i else -15., 0.)], [lambda x: 0.]
        a.instance.is_slot_active.side_effect = lambda _: False
        a.instance.set_editor_property.side_effect = lambda nom, v: valeurs.__setitem__(nom, v)
        g.actor.set_actor_rotation.side_effect = lambda r, _: montre.__setitem__(0, r.yaw+90.)
        g.actor.get_actor_location.side_effect = lambda: Vecteur()
        def place(x, y, z):
            c = math.radians(montre[0])
            return Vecteur(x*math.cos(c)-y*math.sin(c), x*math.sin(c)+y*math.cos(c), z)
        def sonde(nom):
            x, y, z = marche[0](int(nom.endswith('_r')))
            return place(x, y, 12.+z)
        def affiche(nom, v=Vecteur()):
            """La cheville va vers sa cible selon son poids, et le pied est tordu de AstraTour, pointe 14 cm devant.
            La hanche est à 90 cm du sol, moins la descente du bassin, et le genou plié 15 cm en avant."""
            i = nom[-1] == 'r' and '1' or '0'
            if 'thigh' in nom or 'calf' in nom:
                bassin = valeurs.get('AstraBassin')
                haut = place(0., 15. if i == '1' else -15., 90.+(bassin.z if bassin else 0.))
                return haut if 'thigh' in nom else haut+Vecteur(15., 0., -40.)
            libre, cible, poids = sonde(nom), valeurs.get('AstraPied'+i), valeurs.get('AstraPoids'+i, 0.)
            lieu = [q+((getattr(cible, k)-q)*poids if cible else 0.) for k in 'xyz' for q in [getattr(libre, k)]]
            # Repère du corps, qui regarde vers +Y.
            local = -v.y, v.x+14.*('ball' in nom), v.z-10.*('ball' in nom)
            if valeurs.get('AstraTour'+i):
                local = tourner_comme_unreal(valeurs['AstraTour'+i], local)
            return Vecteur(*lieu)+place(local[1], -local[0], local[2])
        g.actor.skeletal_mesh_component.get_socket_location = sonde
        g.actor.skeletal_mesh_component.transform_from_bone_space = lambda s, v, _: (affiche(s, v), None)
        camera = u.GameplayStatics.get_player_camera_manager.return_value
        camera.get_camera_location.return_value = MagicMock()
        camera.get_camera_location.return_value.__sub__.return_value.length.return_value = 400.
        u.SystemLibrary.sphere_trace_single_by_profile.side_effect = lambda _, haut, *__: Bloc(
            to_tuple=lambda: [None]*4+[Vecteur(z=relief[0](haut.x)+3.)])
        a.attente = 0.
        a.pieds = [dict(os='foot'+c, sonde='ik_foot'+c, hauteur=12., talon=[-5., 0., -12.], pointe='ball'+c,
                        hauteur_pointe=2.) for c in ('_l', '_r')]
        return g, g.s.pawn.get_actor_rotation.return_value, montre, affiche, marche, relief

    @staticmethod
    def semelles(affiche):
        """Le talon puis la pointe de chaque pied, avec leur hauteur au-dessus de leur place au repos."""
        return [[(v.x, v.y, v.z-bas) for v, bas in (
            (affiche('foot'+c, Vecteur(-5., 0., -12.)), 0.), (affiche('ball'+c), 2.))] for c in ('_l', '_r')]

    def glisse(self, suite):
        """Le plus grand pas d'un point qui porte, entre deux images."""
        return max([math.dist(p[:2], q[:2]) for avant, apres in zip(suite, suite[1:]) for i in (0, 1)
                    for p, q in zip(avant[i], apres[i]) if max(p[2], q[2]) < .05] or [0.])

    def test_arret_sans_glissade(self):
        """La capsule s'arrête, l'animation ramène encore ses pieds de 54 cm au ras du sol : il fait deux vrais pas."""
        g, _, _, affiche, marche, _ = self.pantin()
        temps = [0.]
        def ramene(i):
            # Le relevé de Yin dans Unreal : le pied droit file en un huitième de seconde, l'autre traîne.
            part = min(1., temps[0]/(.13 if i else .2))
            return ((-54. if i else 20.)*(1.-part), 15. if i else -15., 0.)
        marche[0] = ramene
        self.assertTrue(self.image())
        suite = []
        for _ in range(60):
            temps[0] += .016
            self.assertTrue(self.image())
            suite.append(self.semelles(affiche))
        self.assertLess(self.glisse(suite), .5)
        leves = [[min(v[2] for v in p) > .05 for p in pieds] for pieds in suite]
        self.assertFalse(any(all(l) for l in leves[3:]))
        for i in (0, 1):
            self.assertTrue(any(l[i] for l in leves), 'chaque pied fait son pas')
            # À la fin, chacun est à sa place et plus rien ne bouge.
            self.assertLess(abs(suite[-1][i][1][0]-14.), g._astra.recalage.ECART)
            self.assertLess(math.dist(suite[-1][i][1], suite[-20][i][1]), .01)
        # Sans ce recalage, le même arrêt glisse : l'essai voit bien le défaut.
        g, _, _, affiche, marche, _ = self.pantin()
        g._astra._recaler = lambda dt, i, pas, *_: pas or (*_[0][1][0], 0., 0., 0.)
        marche[0], temps[0], suite = ramene, 0., []
        for _ in range(20):
            temps[0] += .016
            self.image()
            suite.append(self.semelles(affiche))
        self.assertGreater(self.glisse(suite), 3.)

    def test_depart_pendant_un_pas(self):
        """Il repart en courant au milieu d'un pas : le pied rejoint l'animation sans saut."""
        g, _, _, affiche, marche, _ = self.pantin()
        marche[0] = lambda i: (-30. if i else 0., 15. if i else -15., 0.)
        for _ in range(4):
            self.assertTrue(self.image())
        marche[0] = lambda i: (0., 15. if i else -15., 0.)
        for _ in range(5):
            self.assertTrue(self.image())
        suite = [self.semelles(affiche)]
        self.assertGreater(suite[0][1][1][2], 1.)
        for n in range(25):
            g.s.now += .016
            # La foulée lève ce pied.
            marche[0] = lambda i: (0., 15. if i else -15., min(8., 1.5*n))
            self.assertTrue(mouvement.suivre(g, 1, Bloc(x=300., y=0., z=0.), False))
            suite.append(self.semelles(affiche))
        self.assertIsNone(g._astra.recalage.tenus[1])
        self.assertLess(max(math.dist(p[1][1], q[1][1]) for p, q in zip(suite, suite[1:])), 9.)
        self.assertLess(abs(suite[-1][1][1][0]-14.), 1.)

    def test_marches_sous_un_pied_leve(self):
        """Dans une descente, le pied de derrière passe au-dessus des marches au lieu de s'y enfoncer."""
        g, _, _, affiche, marche, relief = self.pantin()
        a = g._astra
        def courir(x, leve, sol, n=12):
            marche[0], relief[0] = (lambda i: (x, 15. if i else -15., leve)), sol
            for _ in range(n):
                a.sol(g, .016, False, True)
            return min(v[2] for v in self.semelles(affiche)[0])
        # À 30 cm de haut au-dessus d'un sol plat, l'animation est seule.
        self.assertAlmostEqual(courir(0., 30., lambda x: 0.), 30.)
        self.assertLess(a.poids[0], .01)
        # Une marche plus haute que lui : il passe juste au-dessus. Plus basse : il ne change rien.
        self.assertAlmostEqual(courir(0., 30., lambda x: 44.), 44.+mouvement.GARDE, delta=.1)
        self.assertAlmostEqual(courir(0., 30., lambda x: 16.), 30., delta=.1)
        # Posé sur la marche de derrière, à 46 cm au-dessus du corps, il y reste.
        self.assertAlmostEqual(courir(-70., 0., lambda x: 46.), 46., delta=.1)
        # Trop haut pour une marche : ce n'est plus un sol pour lui.
        courir(0., 0., lambda x: mouvement.HAUT+1.)
        self.assertEqual(a.poids[0], 0.)

    def test_bassin_dans_un_escalier(self):
        """Le corps monte d'une marche à l'autre : le bassin descend juste ce qu'il faut pour garder le pied de derrière."""
        g, _, _, affiche, marche, relief = self.pantin()
        a, lire = g._astra, lambda: a.bassin
        def tenir(x, sol, n=40):
            marche[0], relief[0] = (lambda i: (x if i else 0., 15. if i else -15., 0.)), sol
            for _ in range(n):
                a.sol(g, .016, False, True)
            return -lire()
        # Sol plat : le bassin reste celui de l'animation.
        self.assertEqual(tenir(0., lambda x: 0.), 0.)
        self.assertEqual(tenir(-20., lambda x: 0.), 0.)
        # Une marche plus bas derrière : la jambe, de 84 cm, ne l'atteindrait pas.
        bas = tenir(-20., lambda x: -16. if x < 0. else 0.)
        self.assertAlmostEqual(bas, 14.2, delta=.3)
        hanche, cheville = affiche('thigh_r'), affiche('foot_r')
        self.assertLess(math.dist((hanche.x, hanche.y, hanche.z), (cheville.x, cheville.y, cheville.z)), a.jambes[1])
        self.assertAlmostEqual(cheville.z, 12.-16., delta=.1)
        # Il remonte sans à-coup, et jamais il ne descend plus que permis.
        self.assertLess(bas-tenir(-20., lambda x: 0., 1), 3.)
        self.assertEqual(tenir(-20., lambda x: 0., 90), 0.)
        self.assertAlmostEqual(tenir(-40., lambda x: -43. if x < 0. else 0.), mouvement.BASSIN, delta=.1)

    def test_pied_pose_quand_la_capsule_saute(self):
        """La capsule avale une marche d'un coup : le pied déjà posé ne suit pas ce saut de 16 cm."""
        ancre = mouvement.Ancre(True)
        pose = lambda base: ((0., 0., base+12.), [((-5., 0.), 0., (-5., 0.)), ((13., 0.), 0., (13., 0.))], (0., 0., base))
        ancre.avancer(.016, *pose(0.), True)
        self.assertEqual(ancre.avancer(.016, *pose(0.), True)[2], 12.)
        # L'animation, elle, monte avec le corps : la levée calculée sur le sol la ramène à sa marche.
        self.assertEqual(ancre.avancer(.016, *pose(16.), True)[2], 28.)
        self.assertEqual(ancre.prevues, [0., 0.])
        retard = mouvement.Ancre(False)
        retard.avancer(.016, *pose(0.), True)
        self.assertEqual(retard.avancer(.016, *pose(16.), True)[2], 12., 'un corps replacé après coup monte encore')

    def test_le_pied_monte_avant_la_marche(self):
        """Le pied qui avance voit la marche où il arrive et la dépasse déjà quand sa pointe l'atteint."""
        g, _, _, affiche, marche, relief = self.pantin()
        a, x = g._astra, [-90.]
        relief[0] = lambda x: 20. if x > 0. else 0.
        marche[0] = lambda i: (x[0] if i else 0., 15. if i else -15., 13.)
        for _ in range(8):
            a.sol(g, .016, False, True)
        plus_bas = []
        while x[0] < 20.:
            a.sol(g, .016, False, True)
            x[0] += 800*.016
            pointe = affiche('ball_r')
            if pointe.x > 0.:
                plus_bas.append(pointe.z-2.-20.)
        self.assertGreater(min(plus_bas), -1.)

    def test_blueprint_sans_tour_des_pieds(self):
        """Un Blueprint d'avant garde son héros : les pieds sont placés, mais rien ne lui demande de les tordre."""
        with patch.object(Corps, 'get_anim_instance', lambda c: MagicMock(
                get_editor_property=MagicMock(side_effect=Exception('inconnue')), is_slot_active=lambda _: False)):
            g, visee, _, _, _, _ = self.pantin()
            self.assertIsNone(g._astra.torsions)
            visee.yaw = 170.
            for _ in range(80):
                self.assertTrue(self.image())
            noms = {c.args[0] for c in g._astra.instance.set_editor_property.call_args_list}
            self.assertIn('AstraPied1', noms)
            self.assertFalse({n for n in noms if n.startswith('AstraTour')})

    def test_demi_tour_sur_place(self):
        """La visée fait un demi-tour : le héros la rejoint en deux pas, sans qu'un pied posé ne glisse."""
        g, visee, montre, affiche, _, _ = self.pantin()
        self.assertTrue(self.image())
        a = g._astra
        a.instance.is_slot_active.side_effect = lambda s: s == geste[0]
        geste = [None]
        def tourner(vers, duree, n=150):
            depart, suite = visee.yaw, []
            for k in range(n):
                visee.yaw = depart+(vers-depart)*min(1., (k+1)*.016/duree)
                # Le quai remet le corps face à la visée avant chaque appel.
                montre[0] = visee.yaw
                self.assertTrue(self.image())
                self.assertTrue(g.actor.skeletal_mesh_component.absolu)
                suite.append((montre[0], self.semelles(affiche)))
            return suite
        self.assertTrue(self.image())
        # Un regard de côté ne déplace rien.
        calme = tourner(40., .3)
        self.assertEqual({round(cap, 6) for cap, _ in calme}, {0.})
        self.assertLess(max(math.dist(p[i][k], calme[0][1][i][k]) for _, p in calme for i in (0, 1) for k in (0, 1)), 1e-6)
        for vers, premier in ((180., 1), (20., 0), (-300., 0), (-220., 1)):
            with self.subTest(vers):
                suite = tourner(vers, .2)
                self.assertAlmostEqual(suite[-1][0], vers, delta=Pivot.SEUIL)
                # Jamais les deux pieds en l'air.
                leves = [[min(v[2] for v in p[i]) > .05 for i in (0, 1)] for _, p in suite]
                self.assertFalse(any(all(l) for l in leves))
                self.assertEqual(next(l for l in leves if any(l)).index(True), premier)
                talons = [max(0., p[i][0][2]) for (_, p), l in zip(suite, leves) for i in (0, 1) if not l[i]]
                for (_, avant), (_, apres), l in zip(suite, suite[1:], leves[1:]):
                    for i in (0, 1):
                        # Le point qui porte ne glisse pas : ni le talon posé, ni la pointe quand il se lève.
                        for k in (0, 1):
                            if max(avant[i][k][2], apres[i][k][2]) < .05:
                                self.assertLess(math.dist(avant[i][k][:2], apres[i][k][:2]), .6, (i, k, avant[i], apres[i]))
                        # Le corps n'emporte aucun pied d'un coup.
                        self.assertLess(math.dist(avant[i][1][:2], apres[i][1][:2]), 14.)
                self.assertGreater(max(min(v[2] for v in p[i]) for _, p in suite for i in (0, 1)), 5.)
                # Un demi-tour fait pivoter un pied sur sa pointe, talon levé, puis tout redevient droit.
                self.assertLess(max(talons), 6.)
                if abs(vers-suite[0][0]) > 130.:
                    self.assertGreater(max(talons), 2.)
                self.assertLess(max(abs(v) for t in a.torsions for v in t), 1.)
        # Un geste ramène le corps face à la visée, même pour un petit écart.
        visee.yaw = montre[0] = 0.
        a.pivot.oublier()
        a.tour = 0.
        self.assertTrue(self.image())
        self.assertAlmostEqual(tourner(40., .1)[-1][0], 0., places=6)
        geste[0] = 'UpperBody'
        self.assertAlmostEqual(tourner(40., .1, 25)[-1][0], 40., delta=.1)
        # En course, le corps est rendu à la capsule.
        geste[0] = None
        g.s.now += .016
        self.assertTrue(mouvement.suivre(g, 1, Bloc(x=400., y=0., z=0.), False))
        self.assertFalse(g.actor.skeletal_mesh_component.absolu)
        self.assertIsNone(a.pivot.cap)

    def test_pied_sur_un_sol_inegal(self):
        """Talon sur un joint et pointe sur un pavé : la jambe se règle sur le point qui toucherait le premier."""
        g = self.choisir('Kwang')
        g.actor.get_attach_parent_actor.return_value = g.s.pawn
        self.assertTrue(self.image())
        a, u = g._astra, self.u
        u.Vector = Vecteur
        g.actor.get_actor_location.side_effect = lambda: Vecteur()
        haut = [0.]     # de combien l'animation lève le pied
        g.actor.skeletal_mesh_component.get_socket_location = lambda _: Vecteur(0., 0., 12.+haut[0])
        g.actor.skeletal_mesh_component.transform_from_bone_space = lambda os, v, _: (
            Vecteur(0., 0., 12.+haut[0])+(Vecteur(13., 0., -10.) if os == 'ball_l' else Vecteur())+v, None)
        camera = u.GameplayStatics.get_player_camera_manager.return_value
        camera.get_camera_location.return_value = MagicMock()
        camera.get_camera_location.return_value.__sub__.return_value.length.return_value = 400.
        relief = [lambda x: 0.]
        u.SystemLibrary.sphere_trace_single_by_profile.side_effect = lambda _, haut, *__: (
            None if relief[0](haut.x) is None else Bloc(to_tuple=lambda: [None]*4+[Vecteur(z=relief[0](haut.x)+3.)]))
        a.attente = 0.
        a.pieds = [dict(os='foot_l', sonde='ik_foot_l', hauteur=12., talon=[-5., 0., -12.],
                        pointe='ball_l', hauteur_pointe=2.)]
        for cas, sol, attendu in (('plat', lambda x: 0., 12.), ('joint sous le talon', lambda x: -2.5 if x < 0. else 0., 12.),
                                  ('pavé plus haut sous la pointe', lambda x: 0. if x < 0. else 2.5, 14.5),
                                  ('marche', lambda x: 15., 27.)):
            with self.subTest(cas):
                relief[0] = sol
                for _ in range(3):
                    a.sol(g, .02, False, True)
                self.assertAlmostEqual(a.cibles[0].z, attendu)
                self.assertGreater(a.poids[0], .7)
        # La jambe est prise avant le contact : à 12 cm du sol, la cible compte déjà entièrement.
        relief[0], haut[0] = (lambda x: 0.), 12.
        for _ in range(8):
            a.sol(g, .02, False, True)
        self.assertGreater(a.poids[0], .95)
        self.assertAlmostEqual(a.cibles[0].z, 24., msg='un pied en l’air reste à sa hauteur')
        for cas, sol in (('vide sous la pointe', lambda x: 0. if x < 0. else None), ('trop haut', lambda x: 51.)):
            with self.subTest(cas):
                relief[0] = sol
                a.sol(g, .02, False, True)
                self.assertEqual((a.poids[0], a.ancres[0].point), (0., None))


class TestsProfils(Heros):
    def test_selections_successives(self):
        for voie, profil in [('Kwang', 'Kwang'), ('Voyageur', 'Kwang'), ('Yin', 'Yin'),
                             ('Voyageur', 'Kwang'), ('Kwang', 'Kwang')]:
            g = self.choisir(voie)
            for _ in range(3):
                self.assertTrue(self.image(), voie)
            self.assertFalse(g._astra_echec)
            self.assertEqual((g._astra.voie, g._astra.profil), (voie, profil))
            self.assertEqual(g.actor.skeletal_mesh_component.classe, mouvement.RACINE+'ABP_Astra_'+profil)
        self.assertEqual(self.g._astra_pas, 15)

    def test_squelette_etranger(self):
        g = self.choisir('Voyageur', '/P/Autre_Skeleton')
        self.assertFalse(self.image())
        self.assertTrue(g._astra_echec)
        # Refusé avant toute modification du corps : le lecteur de base repart d'un composant intact.
        self.assertIsNone(g.actor.skeletal_mesh_component.classe)

    def test_profil_sans_squelette_note(self):
        fiche = self.anim/'Foulees_Kwang.json'
        donnees = json.loads(fichier_sans(fiche, 'squelette'))
        self.assertNotIn('squelette', donnees)
        self.choisir('Kwang')
        self.assertFalse(self.image())

    def test_voie_sans_profil(self):
        g = self.choisir('Cinquieme')
        self.assertFalse(self.image())
        self.assertFalse(g._astra_echec)
        self.u.log_warning.assert_not_called()

    def test_reference_imposee(self):
        g = self.choisir('Kwang')
        self.assertTrue(self.image())
        g.astra_interdit = True
        self.assertFalse(self.image())
        # Le lecteur de base relance sa séquence au lieu de garder le Blueprint d'Astra.
        self.assertEqual(g.actor.skeletal_mesh_component.mode, 'séquence')
        self.assertFalse(g._astra_actif or g._astra_echec)

    def test_familles_accordees(self):
        """Quand la galerie déclare ses familles, les deux tables doivent dire la même chose."""
        import ast
        arbre = ast.parse((RACINE/'runtime/orea_choix.py').read_text('utf-8'))
        for n in arbre.body:
            if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'FAMILLE':
                self.assertEqual(ast.literal_eval(n.value), mouvement.PROFILS)

    def test_profils_construits(self):
        self.assertEqual(set(mouvement.PROFILS.values()), set(mouvement.REPOS))
        self.assertEqual(set(editeur('astra_animation').MODELES), set(mouvement.REPOS))


def fichier_sans(chemin, cle):
    donnees = json.loads(chemin.read_text('utf8'))
    del donnees[cle]
    chemin.write_text(json.dumps(donnees), 'utf8')
    return chemin.read_text('utf8')


class TestsLecteur(Heros):
    def test_lecteur(self):
        m = editeur('astra_mesures')
        g = self.choisir('Kwang')
        g.astra_interdit = True
        self.image()
        self.assertEqual(m.lecteur(self.u, g), 'base')
        g = self.choisir('Kwang')
        g.astra_interdit = False
        self.image()
        self.assertEqual(m.lecteur(self.u, g), 'astra')
        # Un drapeau qui ment ne suffit pas.
        g.actor.skeletal_mesh_component.mode = 'séquence'
        self.assertEqual(m.lecteur(self.u, g), 'indéterminé')
        g._astra_echec = True
        self.assertEqual(m.lecteur(self.u, g), 'repli')

    def test_images_conduites(self):
        m = editeur('astra_mesures')
        for bon in [('avant', 'base', 480, 0), ('apres', 'astra', 480, 480), ('apres', 'astra', 480, 479)]:
            m.controler_lecteur(*bon)
        for faux in [('avant', 'astra', 480, 480), ('avant', 'base', 480, 1), ('avant', 'repli', 480, 0),
                     ('apres', 'base', 480, 0), ('apres', 'astra', 480, 0), ('apres', 'astra', 480, 300),
                     ('apres', 'indéterminé', 480, 480)]:
            with self.assertRaises(RuntimeError):
                m.controler_lecteur(*faux)

    def test_comparaison(self):
        m = editeur('astra_mesures')
        def rapport(phase, lecteur):
            vue = dict(conditions=['quai'], **m.bilan([15.]*100))
            if lecteur:
                vue['lecteur'] = lecteur
            return dict(phase=phase, statut='réussi', vues={k: copy.deepcopy(vue) for k in m.VUES})
        m.comparer(rapport('avant', 'base'), rapport('apres', 'astra'))
        for a, b in [('astra', 'astra'), ('base', 'base'), ('astra', 'base'), ('repli', 'astra'), (None, None)]:
            with self.assertRaisesRegex(ValueError, 'lecteurs'):
                m.comparer(rapport('avant', a), rapport('apres', b))
        # Une seule vue fautive suffit.
        apres = rapport('apres', 'astra')
        apres['vues']['duel']['lecteur'] = 'base'
        with self.assertRaisesRegex(ValueError, 'duel'):
            m.comparer(rapport('avant', 'base'), apres)

    def passage(self, phase, incident=None, raccord=True, retard=0, muet=(), projet='projet'):
        """Joue mesurer() en entier : horloge simulée, une image toutes les 10 ms.
        `retard` est le nombre d'images avant la réponse du service. `muet` nomme ce qui reste sans
        réponse : 'technique' pour toutes, 'technique 1' pour la première seulement.
        """
        m = editeur('astra_mesures')
        releve = editeur('astra_releve')
        attente, demandes = [], []
        def demander(quoi, effet):
            demandes.append(quoi)
            if quoi in muet or f'{quoi} {demandes.count(quoi)}' in muet:
                return
            if retard:
                attente.append([retard, effet])
            else:
                effet()
        essai = f'essai{next(PASSAGES)}'
        temps = [0.]
        rappels = {}
        u, g, s = self.u, self.g, self.g.s
        u.register_slate_post_tick_callback.side_effect = lambda f: rappels.setdefault('mesure', f) and 'mesure'
        u.unregister_slate_post_tick_callback.side_effect = rappels.pop
        lieu = MagicMock()
        lieu.x = lieu.y = lieu.z = 0.
        lieu.__sub__.return_value.length.return_value = 0.
        s.pawn.get_actor_location.return_value = lieu
        s.pc.get_viewport_size.return_value = (1920, 1080)
        s.ciel = Ciel(clock=Bloc(hold=0., hour=9), target=0., front=0., grade='haut')
        s.game.path = None
        s.galerie = g
        g.opened, g.special, g.active, g.last = True, 0., None, ''
        g.select = lambda i: None
        def confirmer():
            self.choisir('Kwang')
            g.opened = False
        g.commit = lambda: demander('voie', confirmer)
        g.cast = lambda slot: demander('technique', lambda: setattr(g, 'special', s.now+.7))
        jeu = ModuleType('orea_play')
        jeu._session, jeu._failed, jeu.install = s, None, lambda: None
        projet = self.contenu/projet
        (projet/'Saved/Logs').mkdir(parents=True, exist_ok=True)
        (projet/'Saved/Logs/AelyraOrea.log').write_text('LogInit: OS: Windows, GPU: Essai\n', 'utf8')
        def commande(monde, texte, pc):
            Path(texte.split('"')[1]).write_bytes(b'png')
        u.SystemLibrary.execute_console_command.side_effect = commande
        self.rival = MagicMock()
        self.rival.get_actor_label.return_value = 'Duel_01'
        self.passant = MagicMock()
        self.passant.get_actor_label.return_value = 'Veille_Lame'
        u.GameplayStatics.get_all_actors_of_class.return_value = [self.rival, self.passant]
        m.verifier = lambda _: (projet, MagicMock())
        numero = 0
        horloge = Bloc(perf_counter=lambda: temps[0], strftime=lambda _: essai)
        with patch.dict(sys.modules, orea_play=jeu, astra_releve=releve), \
                patch.object(m, 'time', horloge), patch.object(releve, 'time', horloge):
            m.mesurer(phase)
            while 'mesure' in rappels:
                temps[0] += .01
                numero += 1
                for demande in list(attente):
                    demande[0] -= 1
                    if not demande[0]:
                        attente.remove(demande)
                        demande[1]()
                if g.active:
                    if incident:
                        incident(g, numero)
                    if raccord:
                        self.image()
                    elif g.last == '':
                        g.actor.skeletal_mesh_component.play_animation(None, True)
                        g.last = 0
                rappels['mesure'](.01)
        mesures = projet/'Saved/Automation'/f'Astra-{phase}-{essai}'/'mesures.json'
        return m, json.loads(mesures.read_text('utf8'))

    def test_passages_complets(self):
        m, avant = self.passage('avant')
        self.assertEqual(avant['statut'], 'réussi', avant.get('erreur'))
        _, nu = self.passage('avant', raccord=False)
        self.assertEqual(nu['statut'], 'réussi', nu.get('erreur'))
        _, apres = self.passage('apres')
        self.assertEqual(apres['statut'], 'réussi', apres.get('erreur'))
        for nom in m.VUES:
            self.assertEqual((avant['vues'][nom]['lecteur'], avant['vues'][nom]['pas_astra']), ('base', 0))
            self.assertEqual(apres['vues'][nom]['lecteur'], 'astra')
            self.assertLessEqual(abs(apres['vues'][nom]['pas_astra']-apres['vues'][nom]['n']), 1)
        # Le garde de cendre reste devant le héros, et lui seul est arrêté.
        self.rival.character_movement.disable_movement.assert_called_once()
        self.passant.character_movement.disable_movement.assert_not_called()
        self.assertEqual([v['conditions']['rivaux_immobiles'] for v in apres['vues'].values()], [0, 0, 1])
        self.assertEqual(set(m.comparer(avant, apres)), set(m.VUES))
        with self.assertRaises(ValueError):
            m.comparer(avant, dict(avant, phase='apres'))

    def test_carte_mesuree(self):
        """Le rapport nomme la carte du projet où il est pris : deux copies ne se comparent pas."""
        releve = editeur('astra_releve')
        m, chez_astra = self.passage('avant', projet='AelyraOrea-Astra')
        _, chez_nous = self.passage('apres', projet='AelyraOrea-Claude')
        for r, carte in ((chez_astra, releve.COPIE), (chez_nous, releve.NIVEAU)):
            self.assertEqual({v['conditions']['carte'] for v in r['vues'].values()}, {carte}, r.get('erreur'))
        with self.assertRaisesRegex(ValueError, 'Conditions différentes'):
            m.comparer(chez_astra, chez_nous)

    def test_service_differe(self):
        """Le service peut répondre quelques images après la demande : le passage attend, sans rien fausser."""
        m, avant = self.passage('avant', retard=4)
        _, apres = self.passage('apres', retard=4)
        for r in (avant, apres):
            self.assertEqual(r['statut'], 'réussi', r.get('erreur'))
            self.assertEqual(r['vues']['duel']['coups'], 2)
        self.assertEqual(set(m.comparer(avant, apres)), set(m.VUES))

    def test_service_muet(self):
        for quoi, motif, vues in [('voie', 'Entrée refusée : Kwang', []),
                                  ('technique 1', 'Cible perdue en duel', ['quai', 'pluie']),
                                  ('technique 2', 'Cible perdue en duel', ['quai', 'pluie'])]:
            _, r = self.passage('avant', muet=(quoi,))
            self.assertEqual(r['statut'], 'échec')
            self.assertIn(motif, r['erreur'])
            self.assertEqual(list(r['vues']), vues)

    def test_passages_refuses(self):
        def tomber(g, n):
            if n == 700:
                g._astra_echec, g._astra_actif = True, False
        def activer(g, n):
            if n == 700:
                g.astra_interdit = False
        for phase, incident, raccord, motif in [
                ('apres', tomber, True, 'repli'), ('avant', activer, True, 'astra'), ('apres', None, False, 'base')]:
            _, r = self.passage(phase, incident, raccord)
            self.assertEqual(r['statut'], 'échec')
            self.assertIn('Lecteur changé pendant la mesure : ' + motif, r['erreur'])


class Vecteur:
    def __init__(self, x=0., y=0., z=0.):
        self.x, self.y, self.z = x, y, z

    def __add__(self, v):
        return Vecteur(self.x+v.x, self.y+v.y, self.z+v.z)


class TestsAppuis(Heros):
    def relever(self, retard=0, muet=False, glisse=0., raccord=True, terrain='quai', geste=None):
        """Joue appuis() en entier : 100 images par seconde, course à 400 cm/s, un pied posé à la fois.
        Chaque pied posé recule de `glisse` cm entre le début et la fin de son appui.
        """
        m = editeur('astra_releve')
        u, g, s = self.u, self.g, self.g.s
        u.Vector = Vecteur
        temps, rappels = [0.], {}
        u.register_slate_post_tick_callback.side_effect = lambda f: rappels.setdefault('releve', f) and 'releve'
        u.unregister_slate_post_tick_callback.side_effect = rappels.pop
        reglages = u.get_default_object.return_value
        option = reglages.get_editor_property.return_value = object()

        # Le héros avance à l'image qui suit une demande de déplacement.
        lieu, allure = Vecteur(), Vecteur()
        def placer(v, *_):
            lieu.x, lieu.y, lieu.z = v.x, v.y, v.z
        def pousser(sens, *_):
            allure.x, allure.y = 400.*sens.x, 400.*sens.y
        s.pawn.set_actor_location.side_effect = placer
        s.pawn.add_movement_input.side_effect = pousser
        s.pawn.get_actor_location.side_effect = lambda: lieu+Vecteur()
        s.pawn.get_velocity.side_effect = lambda: allure+Vecteur()
        # Un saut et un élan décollent à l'image suivante et durent une demi-seconde.
        envol = [None]
        s.pawn.jump.side_effect = lambda: envol.__setitem__(0, temps[0])
        s.pawn.launch_character.side_effect = lambda *_: envol.__setitem__(0, temps[0])
        s.pawn.character_movement.is_falling.side_effect = lambda: (
            envol[0] is not None and 0. < temps[0]-envol[0] < .5)
        s.base_speed, s.game.path, s.galerie = 400., None, g

        demandes, vues, poses = [], [], {}
        s.pc.set_view_target_with_blend.side_effect = lambda acteur, _: vues.append(acteur)
        g.opened, g.active, g.roles = True, None, dict.fromkeys(self.SQUELETTES)
        g.select = lambda i: setattr(g, 'index', i)
        def confirmer():
            """Comme la galerie : la vue et l'affichage reviennent au joueur."""
            self.choisir(tuple(g.roles)[g.index])
            g.actor.get_actor_location.side_effect = lambda: lieu+Vecteur()
            g.actor.skeletal_mesh_component.get_socket_location = pied
            g.actor.skeletal_mesh_component.transform_from_bone_space = lambda os, v, _: (
                pied('foot'+os[-2:])+(Vecteur(13., 0., -2.) if 'ball' in os else Vecteur())+v, None)
            s.hidden, g.opened = False, False
            vues.append(s.pawn)
        def pied(os):
            if not (allure.x or allure.y):
                return lieu+Vecteur(z=3.)
            phase = (temps[0]+(.3 if os == 'foot_r' else 0.)) % .6
            if phase > .25:
                poses.pop(os, None)
                return lieu+Vecteur(z=20.)
            debut, x, y = poses.setdefault(os, (temps[0], lieu.x, lieu.y))
            return Vecteur(x+glisse*(temps[0]-debut)/.25, y, lieu.z+3.)
        u.SystemLibrary.sphere_trace_single_by_profile.side_effect = lambda *_: Bloc(
            to_tuple=lambda: [None]*4+[lieu+Vecteur(z=3.)])
        g.commit = lambda: demandes.append(retard)
        for profil in ('Kwang', 'Yin'):
            fiche = self.anim/('Foulees_'+profil+'.json')
            fiche.write_text(json.dumps(dict(json.loads(fiche.read_text('utf8')), pieds=[
                dict(os='foot'+c, sonde='foot'+c, hauteur=3., talon=[-5., 0., -3.], pointe='ball'+c,
                     hauteur_pointe=1.) for c in ('_l', '_r')])), 'utf8')

        jeu = ModuleType('orea_play')
        jeu._session, jeu._failed, jeu.install = s, None, lambda: None
        projet = self.contenu/'projet'
        m.garde = lambda _, carte: (projet, None, MagicMock())
        m.nos_blocs = lambda _: m.parcours()
        # À chaque photo : ce que regarde la caméra, et si l'affichage est masqué.
        photos = []
        def commande(monde, texte, pc):
            photos.append((vues[-1], s.hidden))
            Path(texte.split('"')[1]).write_bytes(b'png')
        u.SystemLibrary.execute_console_command.side_effect = commande
        essai = f'essai{next(PASSAGES)}'
        horloge = Bloc(perf_counter=lambda: temps[0], strftime=lambda _: essai)
        poussees = 0
        with patch.dict(sys.modules, orea_play=jeu), patch.object(m, 'time', horloge):
            m.appuis('Voyageur', terrain=terrain, geste=geste)
            while 'releve' in rappels:
                temps[0] += .01
                poussees, allure_avant = s.pawn.add_movement_input.call_count, poussees
                if allure_avant == poussees:
                    # Personne ne pousse plus le héros.
                    allure.x = allure.y = 0.
                lieu.x += allure.x*.01
                lieu.y += allure.y*.01
                if demandes and not muet:
                    demandes[0] -= 1
                    if demandes[0] < 0:
                        demandes.pop()
                        confirmer()
                if g.active and raccord:
                    self.image()
                rappels['releve'](.01)
        # Quel que soit le résultat, l'éditeur retrouve son réglage.
        self.assertEqual(reglages.set_editor_property.call_args.args, ('bThrottleCPUWhenNotForeground', option))
        rapport = projet/'Saved/Automation'/('Appuis-Voyageur-'+('' if terrain == 'quai' else terrain+'-')+(geste+'-' if geste else '')+essai)/'mesure.json'
        return json.loads(rapport.read_text('utf8')), photos

    def test_releve_complet(self):
        """La glisse connue est retrouvée, que le service réponde tout de suite ou plus tard."""
        for retard, glisse in [(0, 0.), (4, 2.), (40, 5.)]:
            r, photos = self.relever(retard, glisse=glisse)
            self.assertEqual(r['statut'], 'mesuré', r.get('erreur'))
            # Un appui dure 250 ms, relevé toutes les 10 ms : l'écart peut manquer d'une image.
            self.assertAlmostEqual(r['maximum_cm'], glisse, delta=.05*glisse+.001)
            self.assertEqual(r['objectif'], glisse <= 3.)
            self.assertEqual({a['os'] for a in r['appuis']}, {'foot_l', 'foot_r'})
            # Une mise en place faite avant la réponse serait annulée par l'entrée dans le quai.
            self.assertEqual(photos, [(self.g.s.collection.camera, True)]*5, retard)

    def test_toutes_les_directions(self):
        """De côté, à reculons, en biais et en tournant : la course va où elle doit et la même glisse est lue."""
        u, vus = self.u, []
        u.Rotator = lambda **k: Bloc(**k)
        self.g.s.pc.set_control_rotation.side_effect = vus.append
        m = editeur('astra_releve')
        for terrain, (lieu, cap, regard, longueur) in m.TERRAINS.items():
            with self.subTest(terrain):
                vus.clear()
                r, photos = self.relever(glisse=2., terrain=terrain)
                self.assertEqual((r['statut'], r['terrain']), ('mesuré', terrain), r.get('erreur'))
                self.assertAlmostEqual(r['maximum_cm'], 2., delta=.1)
                self.assertEqual(len(photos), 5)
                # Le regard est tenu à chaque image : une souris qui bouge ne tourne pas le héros.
                self.assertEqual({v.yaw for v in vus}, {cap+regard})
                self.assertGreater(len(vus), r['images'])
                self.assertGreater(r['images'], 100)
        with self.assertRaises(ValueError):
            m.garde = lambda *_: (self.contenu, None, MagicMock())
            with patch.dict(sys.modules, orea_play=ModuleType('orea_play')):
                m.appuis('Voyageur', terrain='plafond')

    def test_gestes_en_course(self):
        """Chaque geste est demandé une fois par passage, au milieu de la course, et ses appuis sont comptés à part."""
        u, vus, m = self.u, [], editeur('astra_releve')
        u.Rotator = lambda **k: Bloc(**k)
        p = self.g.s.pawn
        p.get_actor_forward_vector.return_value = Bloc(x=-1., y=0.)
        self.g.s.pc.set_control_rotation.side_effect = vus.append
        for geste in m.GESTES:
            with self.subTest(geste):
                vus.clear()
                p.jump.reset_mock()
                p.add_movement_input.reset_mock()
                p.launch_character.reset_mock()
                self.g.special = 0.
                r, photos = self.relever(glisse=2., geste=geste)
                self.assertEqual((r['statut'], r['geste'], len(photos)), ('mesuré', geste, 5), r.get('erreur'))
                self.assertIn(geste, r['phases'])
                self.assertEqual('course' in r['phases'], geste != 'pivot')
                self.assertEqual(p.jump.call_count, 2*(geste == 'saut'))
                self.assertEqual(p.launch_character.call_count, 2*(geste == 'elan'))
                self.assertEqual(self.g.special > 0., geste == 'grand')
                self.assertEqual({v.yaw for v in vus} != {180.}, geste == 'pivot')
                if geste == 'pivot':
                    self.assertEqual(max(v.yaw for v in vus), 360.)
                    p.add_movement_input.assert_not_called()
                else:
                    self.assertAlmostEqual(r['phases']['course']['pire_cm'], 2., delta=.15)
        with self.assertRaises(ValueError):
            m.garde = lambda *_: (self.contenu, None, MagicMock())
            with patch.dict(sys.modules, orea_play=ModuleType('orea_play')):
                m.appuis('Voyageur', geste='roulade')

    def test_parcours(self):
        """L'escalier et la rampe se suivent sans trou ni ressaut, et le départ de chaque course est dessus."""
        m = editeur('astra_releve')
        def dessus(x, y):
            hauts = []
            for (cx, cy, cz), (lx, ly, lz), tangage in m.parcours():
                a = math.radians(tangage)
                if abs(y-cy) > ly/2.:
                    continue
                # Le dessus du bloc, droite de pente `a` passant par son milieu.
                mx, mz = cx-math.sin(a)*lz/2., cz+math.cos(a)*lz/2.
                if abs(x-mx) <= math.cos(a)*lx/2.+1e-6:
                    hauts.append(mz+(x-mx)*math.tan(a))
            return max(hauts) if hauts else None
        x0, y0, z0 = m.ESSAI
        for y, pas in ((y0, m.HAUTEUR), (y0+m.COTE, .3)):
            profil = [dessus(x0+x, y) for x in range(-150, 2000)]
            self.assertNotIn(None, profil)
            ecarts = [b-a for a, b in zip(profil, profil[1:])]
            self.assertTrue(all(-1e-6 <= e <= pas+1e-6 for e in ecarts), (min(ecarts), max(ecarts)))
            self.assertEqual(profil[0], z0)
            self.assertGreater(profil[-1]-z0, 200.)
        for nom in m.SUR_PARCOURS:
            (x, y, z), cap, _, longueur = m.TERRAINS[nom]
            self.assertAlmostEqual(z-dessus(x, y), 92., msg=nom)
            sens = math.cos(math.radians(cap))
            arrivee = dessus(x+sens*longueur, y)
            self.assertAlmostEqual(abs(arrivee-(z-92.)), m.MARCHES*m.HAUTEUR if y == y0 else m.CRETE,
                                   delta=m.HAUTEUR, msg=nom)
            self.assertIsNotNone(dessus(x+sens*(longueur+200.), y), 'de quoi s’arrêter')
            r, photos = self.relever(glisse=2., terrain=nom)
            self.assertEqual((r['statut'], len(photos)), ('mesuré', 5), r.get('erreur'))
            self.assertAlmostEqual(r['maximum_cm'], 2., delta=.15)
        m.garde, m.nos_blocs = lambda *_: (self.contenu, None, MagicMock()), lambda _: []
        with patch.dict(sys.modules, orea_play=ModuleType('orea_play')), self.assertRaisesRegex(RuntimeError, 'poser'):
            m.appuis('Voyageur', terrain='montee')

    def test_parcours_pose_et_retire(self):
        m, u = editeur('astra_releve'), self.u
        m.garde = lambda *_: None
        carte = [Bloc(tags=['Autre'])]
        outils = u.get_editor_subsystem.return_value
        outils.get_all_level_actors.side_effect = lambda: list(carte)
        outils.spawn_actor_from_class.side_effect = lambda *_: carte.append(MagicMock(tags=[])) or carte[-1]
        outils.destroy_actor.side_effect = lambda a: carte.remove(a) or True
        self.assertEqual(m.poser_parcours(), len(m.parcours()))
        with self.assertRaisesRegex(RuntimeError, 'déjà posé'):
            m.poser_parcours()
        self.assertEqual(m.retirer_parcours(), len(m.parcours()))
        self.assertEqual([a.tags for a in carte], [['Autre']])
        u.EditorLoadingAndSavingUtils.save_map.assert_not_called()

    def test_semelles(self):
        """Un pied qui patine vite n'est pas un appui, mais son chemin au sol se voit."""
        m = editeur('astra_releve')
        loin = [(0., 0., 20.), (0., 0., 20.)]
        for allure, appuis, chemin in ((0., 1, 0.), (20., 1, 4.), (300., 0, 60.)):
            s = m.Semelles(['foot_l', 'foot_r'], 400., mouvement.derive)
            for n in range(31):
                # Le pied droit ne touche jamais. Le gauche touche entre la 5e et la 25e image.
                x, h = allure*(n-5)*.01, 0. if 5 <= n <= 25 else 20.
                s.image(n*.01, [[(x, 0., h), (x+14., 0., h+1.)], loin], phase='essai')
            s.clore()
            self.assertEqual((len(s.appuis), len(s.trainees)), (appuis, 1))
            self.assertAlmostEqual(s.trainees[0]['chemin_cm'], chemin)
            r = m.resume(s)['essai']
            self.assertEqual((r['appuis'], r['trainee_cm']), (appuis, chemin))
        self.assertAlmostEqual(m.secousse([0., 1., 2., 3.]), 0.)
        self.assertAlmostEqual(m.secousse([0., 0., 16., 16.]), 16.)

    def test_releve_sans_reponse(self):
        r, photos = self.relever(muet=True)
        self.assertEqual(r['statut'], 'échec')
        self.assertIn('Entrée refusée : Voyageur', r['erreur'])
        self.assertEqual((photos, r['images']), ([], 0))
        self.g.s.pawn.set_actor_location.assert_not_called()

    def test_releve_du_lecteur_de_base(self):
        r, photos = self.relever(raccord=False)
        self.assertEqual((r['statut'], r['images'], photos), ('échec', 0, []))
        self.assertIn('Le lecteur de base est actif', r['erreur'])

    def test_entree(self):
        """L'entrée demande les deux : le menu fermé et la bonne voie en place."""
        m = editeur('astra_releve')
        for ouvert, active, prete in [(True, None, False), (True, 'Yin', False), (False, 'Kwang', False),
                                      (False, 'Yin', True)]:
            temps = [0.]
            g = Bloc(opened=ouvert, active=active, commit=MagicMock())
            with patch.object(m, 'time', Bloc(perf_counter=lambda: temps[0])):
                attente = m.entrer(g, 'Yin', delai=1.)
                if prete:
                    self.assertEqual(list(attente), [])
                else:
                    next(attente)
                    temps[0] = 1.01
                    with self.assertRaisesRegex(RuntimeError, 'Entrée refusée : Yin'):
                        next(attente)
            g.commit.assert_called_once_with()


class TestsRaccord(Heros):
    """La vraie galerie, avec ses propres commit() et follow()."""
    def galerie(self):
        source = (RACINE/'runtime/orea_choix.py').read_text('utf-8')
        module = ModuleType('orea_choix')
        exec(compile(source, 'orea_choix.py', 'exec'), module.__dict__)
        return module

    def quai(self, module):
        """Une galerie ouverte sur les trois héros, et la file des réponses du service."""
        u, s = self.u, self.g.s
        def charger(chemin):
            famille = 'Yin' if 'ParagonYin' in chemin else 'Kwang'
            return MagicMock(get_name=lambda: chemin.rsplit('/', 1)[-1],
                             get_editor_property=lambda _: self.os[famille],
                             generated_class=lambda: chemin)
        u.load_asset.side_effect = charger
        self.os = {k: objet(self.SQUELETTES[k]) for k in ('Kwang', 'Yin')}
        s.objects, s.now, s.base_speed, s.collection.worn = {}, 1., 400., 'lame'
        s.atelier.enabled = s.collection.enabled = s.portrait = False
        s.game.voie.return_value = (True, '')
        # Depuis la PR 19, la galerie dépose sa demande et la réponse arrive à une image suivante.
        reponses = []
        s.demander = lambda op, *args, suite: reponses.append(suite)
        s.pawn.get_velocity.return_value = Bloc(x=300., y=0., z=0.)
        s.pawn.character_movement.is_falling.return_value = False
        s.pawn.mesh.get_anim_instance.return_value = None
        s.pawn.get_actor_location.return_value = MagicMock(z=100.)
        s.pawn.capsule_component.get_scaled_capsule_half_height.return_value = 90.
        for voie in module.ROLES:
            acteur = s.objects['Avatar_'+voie] = MagicMock()
            corps = acteur.skeletal_mesh_component = Corps('')
            corps.skeletal_mesh_asset = Bloc(get_editor_property=lambda _, v=voie: self.os[
                'Yin' if v == 'Yin' else 'Kwang'])
            corps.rythmes = []      # seul le lecteur de base règle un rythme de lecture
            corps.set_play_rate = corps.rythmes.append
        g = module.Galerie(s)
        g.fov, g.cursor = 90., False
        g.armer = g.visible = lambda *_: None
        return g, reponses

    def entrer(self, module, g, reponses, voie):
        g.index = module.ROLES.index(voie)
        g.preview = g.roles[voie]
        g.opened, g.wash = True, MagicMock()
        g.commit()
        while reponses:
            g.follow()
            reponses.pop()(True, '')
        self.assertFalse(g.opened)
        self.assertEqual(g.active, voie)
        for _ in range(5):
            g.s.now += .016
            g.follow()

    def test_vraies_selections(self):
        module = self.galerie()
        u, (g, reponses) = self.u, self.quai(module)
        lus, lecteurs = [], []
        for voie in ('Kwang', 'Voyageur', 'Yin', 'Voyageur', 'Kwang', 'Kwang'):
            # Un repli subi avec la voie précédente ne condamne pas la suivante.
            g._astra_echec = True
            self.entrer(module, g, reponses, voie)
            if g.actor is None:
                # Cette galerie laisse au Voyageur son propre Blueprint.
                self.assertEqual((voie, g._astra_actif, g._astra_echec), ('Voyageur', False, False))
                continue
            self.assertTrue(g._astra_actif, u.log_warning.call_args)
            self.assertEqual(g.actor.skeletal_mesh_component.rythmes, [], 'le lecteur de base joue par-dessus')
            self.assertEqual((g._astra.voie, g._astra.profil), (voie, mouvement.PROFILS[voie]))
            lus.append(voie)
            lecteurs.append(g._astra)
        self.assertLessEqual({'Kwang', 'Yin'}, set(lus))
        # Reprendre la même voie repart aussi d'un lecteur neuf.
        self.assertEqual(len({id(a) for a in lecteurs}), len(lecteurs))

    def test_module_en_panne(self):
        """Absent, illisible, en erreur ou incomplet : le quai s'ouvre et garde son lecteur."""
        for n, contenu in enumerate((None, 'def (', "raise RuntimeError('panne')", 'autre = 1')):
            dossier = self.contenu/f'panne{n}'
            dossier.mkdir()
            self.u.log_warning.reset_mock()
            with self.subTest(contenu=contenu), patch.dict(sys.modules), \
                    patch.object(sys, 'path', [str(dossier), *sys.path]):
                del sys.modules['orea_mouvement']
                if contenu is None:
                    sys.modules['orea_mouvement'] = None
                else:
                    (dossier/'orea_mouvement.py').write_text(contenu, 'utf8')
                module = self.galerie()
                self.assertIsNone(module.suivre_astra)
                self.u.log_warning.assert_called_once()
                g, reponses = self.quai(module)
                for voie in ('Kwang', 'Yin'):
                    lecture = g.roles[voie].skeletal_mesh_component.play_animation = MagicMock()
                    self.entrer(module, g, reponses, voie)
                    lecture.assert_called_with(g.anim[voie][1], True)
                    self.assertEqual((g._astra, g._astra_actif), (None, False))


class TestsGarde(unittest.TestCase):
    """Où les scripts d'essai ont le droit de tourner, et ce qu'ils ne peuvent jamais enregistrer."""
    PORT = 'UnrealEditor AelyraOrea.uproject -ModelContextProtocolPort=8001'

    def setUp(self):
        self.m = editeur('astra_releve')

    def lancer(self, projet, carte, commande='', carte_ouverte=None, appel=None, jeu=False):
        u = MagicMock()
        u.Paths.convert_relative_path_to_full.return_value = str(Path.home()/'projects'/projet)
        u.SystemLibrary.get_command_line.return_value = commande
        sous = u.get_editor_subsystem.return_value
        sous.is_in_play_in_editor.return_value = jeu
        ouverte = carte_ouverte or carte
        sous.get_editor_world.return_value.get_path_name.return_value = ouverte+'.'+ouverte.rsplit('/', 1)[-1]
        try:
            with patch.object(Path, 'is_file', return_value=True), patch.dict(sys.modules, unreal=u):
                return u, (appel or (lambda: self.m.garde(u, carte)))()
        except RuntimeError as exc:
            return u, str(exc)

    def test_deux_copies(self):
        m = self.m
        _, (rep, _, _) = self.lancer('AelyraOrea-Astra', m.COPIE, self.PORT)
        self.assertEqual((rep.name, m.carte_de(rep)), ('AelyraOrea-Astra', m.COPIE))
        # Dans l'autre copie, la carte de travail est le quai lui-même, sans port imposé.
        _, (rep, _, _) = self.lancer('AelyraOrea-Claude', m.COPIE, carte_ouverte=m.NIVEAU)
        self.assertEqual((rep.name, m.carte_de(rep)), ('AelyraOrea-Claude', m.NIVEAU))

    def test_refus(self):
        m = self.m
        for projet, carte, commande, ouverte, jeu, motif in (
                ('AelyraOrea', m.COPIE, self.PORT, None, False, 'copie prévue'),
                ('AelyraCpp', m.COPIE, self.PORT, m.NIVEAU, False, 'copie prévue'),
                ('AelyraOrea-Claude-outils', m.COPIE, self.PORT, m.NIVEAU, False, 'copie prévue'),
                ('AelyraOrea-Astra', m.COPIE, '', None, False, 'Port de la copie'),
                ('AelyraOrea-Astra', m.COPIE, self.PORT, m.NIVEAU, False, 'Carte attendue '+m.COPIE),
                ('AelyraOrea-Claude', m.COPIE, '', m.COPIE, False, 'Carte attendue '+m.NIVEAU),
                ('AelyraOrea-Claude', m.COPIE, '', '/Game/Autre', False, 'Carte attendue '+m.NIVEAU),
                ('AelyraOrea-Claude', m.COPIE, '', m.NIVEAU, True, 'hors jeu')):
            with self.subTest(projet=projet, ouverte=ouverte, jeu=jeu):
                _, recu = self.lancer(projet, carte, commande, ouverte, jeu=jeu)
                self.assertIn(motif, recu)

    def test_mesures_gardees(self):
        """Les mesures passent par la même garde."""
        m = editeur('astra_mesures')
        def verifier():
            with patch.dict(sys.modules, astra_releve=self.m):
                return m.verifier(sys.modules['unreal'])
        _, recu = self.lancer('AelyraOrea', self.m.COPIE, self.PORT, appel=verifier)
        self.assertIn('copie prévue', recu)
        _, (rep, _) = self.lancer('AelyraOrea-Claude', self.m.COPIE, carte_ouverte=self.m.NIVEAU, appel=verifier)
        self.assertEqual(rep.name, 'AelyraOrea-Claude')

    def test_quai_jamais_enregistre(self):
        """La duplication est le seul enregistrement de carte, et l'autre copie du jeu la refuse d'entrée."""
        for commande in ('', self.PORT):
            u, recu = self.lancer('AelyraOrea-Claude', self.m.NIVEAU, commande, appel=self.m.dupliquer)
            self.assertIn('Aucune carte ne se duplique', recu)
            u.EditorLoadingAndSavingUtils.save_map.assert_not_called()
        ecritures = ('save_map', 'save_current_level', 'save_all_dirty_levels', 'save_dirty_packages', 'save_packages')
        for chemin in sorted((RACINE/'editor').glob('astra_*.py')):
            source = chemin.read_text('utf-8')
            if chemin.name == 'astra_releve.py':
                debut = source.index('def dupliquer'); fin = source.index('\ndef ', debut)
                self.assertEqual(source[debut:fin].count('save_map('), 1)
                self.assertLess(source.index('garde(u, NIVEAU)', debut), source.index('save_map(', debut))
                source = source[:debut]+source[fin:]
            self.assertFalse([e for e in ecritures if e+'(' in source], chemin.name)


class Panne(BaseException):
    """Arrêt brutal : rien ne le rattrape, comme une fermeture de l'éditeur."""


class Atelier:
    """Éditeur simulé. Les Blueprints vivent en mémoire, puis sur disque après enregistrement.
    Chaque opération visible est un point de panne, avant et après son effet.
    """
    def __init__(self, dossier, module, panne=None):
        self.dossier, self.module, self.panne = dossier, module, panne
        self.points = 0
        self.memoire = {}
        u = self.u = MagicMock()
        ed = u.EditorAssetLibrary
        ed.does_asset_exist.side_effect = lambda c: c in self.memoire or self.disque(c).exists()
        ed.set_metadata_tag.side_effect = lambda a, k, v: self.etape(lambda: a.marques.__setitem__(k, v))
        ed.get_metadata_tag.side_effect = lambda a, k: a.marques.get(k, '')
        ed.save_loaded_asset.side_effect = lambda a, _: self.etape(lambda: self.enregistrer(a))
        u.load_asset.side_effect = self.charger
        u.AssetToolsHelpers.get_asset_tools.return_value.create_asset.side_effect = (
            lambda nom, *_: self.etape(lambda: self.creer(nom)))
        self.graphe_refuse = self.graphe_refait = self.remplacer = False
        u.get_default_object.return_value.call_method.side_effect = lambda *_: self.etape(
            lambda: Bloc(warnings=['refus']*self.graphe_refuse+[
                'edit took the full-rebuild path: structural order changed']*self.graphe_refait, revision=1))

    def etape(self, effet):
        for apres in (False, True):
            if apres:
                resultat = effet()
            self.points += 1
            if self.points == self.panne:
                raise Panne
        return resultat

    def disque(self, chemin):
        return self.dossier/(chemin.rsplit('/', 1)[-1]+'.uasset')

    def creer(self, nom):
        chemin = mouvement.RACINE+nom
        if chemin in self.memoire or self.disque(chemin).exists():
            raise AssertionError('Blueprint écrasé ' + nom)
        a = self.memoire[chemin] = Bloc(chemin=chemin, marques={}, get_path_name=lambda: chemin)
        return a

    def enregistrer(self, a):
        if self.disque(a.chemin).exists() and not self.remplacer:
            raise AssertionError('Fichier réécrit ' + a.chemin)
        self.disque(a.chemin).write_text(json.dumps(a.marques), 'utf8')
        return True

    def charger(self, chemin):
        if not chemin.startswith(mouvement.RACINE):
            return MagicMock()
        if chemin not in self.memoire:
            self.memoire[chemin] = Bloc(chemin=chemin, marques=json.loads(self.disque(chemin).read_text('utf8')),
                                        get_path_name=lambda: chemin)
        return self.memoire[chemin]

    def construire(self, appel='construire', distance=None, squelette=None):
        m = self.module
        releve = ModuleType('astra_releve')
        releve.COPIE, releve.garde = 'copie', lambda u, c: (self.dossier.parents[3], None, None)
        faux_os = Bloc(fsync=lambda d: self.etape(lambda: os.fsync(d)),
                       replace=lambda a, b: self.etape(lambda: os.replace(a, b)))
        mesures = lambda u, profil, modele: dict(
            squelette=squelette or profil, pieds=[dict(os='foot_l'), dict(os='foot_r')],
            clips={k: dict(asset='/P/'+k, **({'distance': distance} if distance and k == 'Jog_Fwd' else {}))
                   for k in mouvement.sequences(profil)})
        with patch.dict(sys.modules, unreal=self.u, astra_releve=releve), \
                patch.object(m, 'os', faux_os), patch.object(m, 'mesurer', mesures):
            return getattr(m, appel)()


class TestsReprise(unittest.TestCase):
    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.base = Path(dossier.name)
        self.m = editeur('astra_animation')

    def lieu(self, nom):
        d = self.base/nom/'Content/Orea/Astra/Anim'
        d.mkdir(parents=True)
        return d

    def verifier_paires(self, d):
        self.assertEqual({p.name for p in d.iterdir()}, {
            'ABP_Astra_Kwang.uasset', 'ABP_Astra_Yin.uasset', 'Foulees_Kwang.json', 'Foulees_Yin.json'})
        for profil in self.m.MODELES:
            fiche = json.loads((d/('Foulees_'+profil+'.json')).read_text('utf8'))
            abp = json.loads((d/('ABP_Astra_'+profil+'.uasset')).read_text('utf8'))
            self.assertEqual(abp, {self.m.MARQUE: fiche['lot'], self.m.MARQUE_GRAPHE: self.m.GRAPHE})
            self.assertEqual((fiche['profil'], fiche['squelette']), (profil, profil))

    def test_construction_puis_relance(self):
        d = self.lieu('neuf')
        a = Atelier(d, self.m)
        self.assertEqual(a.construire(), dict(Kwang='neuf', Yin='neuf'))
        self.verifier_paires(d)
        avant = {p: p.read_bytes() for p in d.iterdir()}
        self.assertEqual(Atelier(d, self.m).construire(), dict(Kwang='complet', Yin='complet'))
        self.assertEqual({p: p.read_bytes() for p in d.iterdir()}, avant)

    def test_recalibrage(self):
        """Seules les distances changent : même lot, mêmes Blueprints, rien d'écrit si une paire ne va pas."""
        d = self.lieu('recalibrer')
        with self.assertRaisesRegex(RuntimeError, 'Paire à construire'):
            Atelier(d, self.m).construire('recalibrer', 900.)
        Atelier(d, self.m).construire(distance=830.)
        avant = {p.name: p.read_bytes() for p in d.iterdir()}
        with self.assertRaisesRegex(RuntimeError, 'squelette a changé'):
            Atelier(d, self.m).construire('recalibrer', 900., 'Autre')
        self.assertEqual({p.name: p.read_bytes() for p in d.iterdir()}, avant)
        bilan = Atelier(d, self.m).construire('recalibrer', 900.)
        self.assertEqual(bilan, {p: {'Jog_Fwd': (830., 900.)} for p in self.m.MODELES})
        self.verifier_paires(d)
        for p in d.glob('*.uasset'):
            self.assertEqual(p.read_bytes(), avant[p.name])
        for profil in self.m.MODELES:
            self.assertEqual(json.loads((d/('Foulees_'+profil+'.json')).read_text('utf8'))['clips']['Jog_Fwd']['distance'], 900.)
        self.assertEqual(Atelier(d, self.m).construire(), dict(Kwang='complet', Yin='complet'))

    def test_variables_ouvertes_au_jeu(self):
        # Une variable privée se refuse sur l'instance : le héros retombait sur le lecteur de base, sans autre signe.
        a = Atelier(self.lieu('neuf'), self.m)
        a.construire()
        bp = a.u.BlueprintEditorLibrary
        for abp in a.memoire.values():
            nees = {c.args[1] for c in bp.add_member_variable.call_args_list if c.args[0] is abp}
            ouvertes = {c.args[1] for c in bp.set_blueprint_variable_instance_editable.call_args_list
                        if c.args[0] is abp and c.args[2] is True}
            self.assertEqual(nees, ouvertes)
            self.assertEqual(nees, set(self.m.VARIABLES))
        noms = ''.join((RACINE/'runtime'/f).read_text('utf-8') for f in ('orea_mouvement.py', 'orea_habitants.py'))
        for nom in re.findall(r"'(Astra(?:Indice|Cadence|Pied|Poids)\d?)'", noms):
            self.assertTrue(any(v.startswith(nom) for v in self.m.VARIABLES), nom)

    def test_panne_partout(self):
        """Coupe à chaque point, avant et après l'effet, rouvre l'éditeur et relance."""
        temoin = Atelier(self.lieu('temoin'), self.m)
        temoin.construire()
        self.assertGreater(temoin.points, 30)
        vus = set()
        for k in range(1, temoin.points+1):
            d = self.lieu(str(k))
            with self.assertRaises(Panne):
                Atelier(d, self.m, k).construire()
            finis = {p: p.read_bytes() for p in d.iterdir() if p.suffix == '.uasset'}
            vus |= set(Atelier(d, self.m).construire().values())
            self.verifier_paires(d)
            # Un Blueprint déjà enregistré avant la panne est gardé tel quel.
            for p, octets in finis.items():
                self.assertEqual(p.read_bytes(), octets, (k, p.name))
        self.assertEqual(vus, {'neuf', 'repris', 'publier', 'complet'})

    def test_deux_pannes_de_suite(self):
        n = Atelier(self.lieu('mesure'), self.m)
        n.construire()
        for k in range(1, n.points+1, 3):
            for j in range(1, n.points+1, 5):
                d = self.lieu(f'{k}-{j}')
                for panne in (k, j):
                    try:
                        Atelier(d, self.m, panne).construire()
                    except Panne:
                        pass
                Atelier(d, self.m).construire()
                self.verifier_paires(d)

    def test_echec_ecriture_sans_fermer(self):
        """Le cas de la revue : Blueprint enregistré, foulées refusées, relance dans la même session."""
        d = self.lieu('disque')
        a = Atelier(d, self.m)
        vrai = self.m.ecrire
        def plein(chemin, contenu):
            if chemin.name == 'Foulees_Kwang.json':
                raise OSError('Disque plein')
            vrai(chemin, contenu)
        with patch.object(self.m, 'ecrire', plein), self.assertRaises(OSError):
            a.construire()
        self.assertTrue((d/'ABP_Astra_Kwang.uasset').exists())
        self.assertEqual(a.construire(), dict(Kwang='publier', Yin='neuf'))
        self.verifier_paires(d)

    def test_ancien_graphe(self):
        """Un Blueprint d'avant reçoit le nouveau graphe. Son fichier est copié, et un refus n'écrit rien."""
        d = self.lieu('ancien')
        Atelier(d, self.m).construire()
        for p in d.glob('*.uasset'):
            p.write_text(json.dumps({k: v for k, v in json.loads(p.read_text('utf8')).items() if k == self.m.MARQUE}), 'utf8')
        avant = {p.name: p.read_bytes() for p in d.iterdir()}
        a = Atelier(d, self.m)
        a.graphe_refuse = True
        with self.assertRaisesRegex(RuntimeError, 'sans l’enregistrer'):
            a.construire()
        self.assertEqual({p.name: p.read_bytes() for p in d.iterdir()}, avant)
        a = Atelier(d, self.m)
        a.remplacer = True
        self.assertEqual(a.construire(), dict(Kwang='ancien', Yin='ancien'))
        self.verifier_paires(d)
        poses = lambda a: {c.args[1] for c in a.u.BlueprintEditorLibrary.add_member_variable.call_args_list}
        self.assertEqual(poses(a), {'AstraTour0', 'AstraTour1', 'AstraBassin'})
        gardes = {p.read_bytes() for p in (d.parents[3]/'Saved/Astra-avant').iterdir()}
        self.assertEqual(gardes, {v for k, v in avant.items() if k.endswith('.uasset')})
        for nom in ('Foulees_Kwang.json', 'Foulees_Yin.json'):
            self.assertEqual((d/nom).read_bytes(), avant[nom])
        self.assertEqual(Atelier(d, self.m).construire(), dict(Kwang='complet', Yin='complet'))
        # Depuis la version 2, seul le bassin manque, et sa copie ne remplace pas celle d'avant.
        for p in d.glob('*.uasset'):
            p.write_text(json.dumps({**json.loads(p.read_text('utf8')), self.m.MARQUE_GRAPHE: '2'}), 'utf8')
        a = Atelier(d, self.m)
        a.remplacer = a.graphe_refait = True
        self.assertEqual(a.construire(), dict(Kwang='ancien', Yin='ancien'))
        self.assertEqual(poses(a), {'AstraBassin'})
        self.assertEqual(len(list((d.parents[3]/'Saved/Astra-avant').iterdir())), 4)
        self.verifier_paires(d)

    def test_graphe_refuse(self):
        d = self.lieu('graphe')
        a = Atelier(d, self.m)
        a.graphe_refuse = True
        with self.assertRaisesRegex(RuntimeError, 'Contrôler le graphe'):
            a.construire()
        a.graphe_refuse = False
        with self.assertRaisesRegex(RuntimeError, 'essai refusé'):
            a.construire()
        # L'essai n'a jamais été enregistré : rouvrir l'éditeur suffit.
        self.assertEqual(Atelier(d, self.m).construire(), dict(Kwang='repris', Yin='neuf'))
        self.verifier_paires(d)

    def test_travail_manuel_intact(self):
        blueprint, foulees = 'ABP_Astra_Yin.uasset', 'Foulees_Yin.json'
        cas = [{blueprint: '{}'}, {foulees: '{}'}, {foulees: 'illisible'},
               {blueprint: '{}', foulees: '{"lot": "a"}'},
               {blueprint: '{"AstraLot": "a"}', foulees: '{"lot": "b"}'},
               {blueprint: '{}', 'Foulees_Yin.encours.json': '{"lot": "a"}'},
               {blueprint: '{"AstraLot": "a"}', 'Foulees_Yin.encours.json': 'coupé'}]
        for n, contenu in enumerate(cas):
            d = self.lieu(f'manuel-{n}')
            for nom, texte in contenu.items():
                (d/nom).write_text(texte, 'utf8')
            with self.assertRaisesRegex(RuntimeError, 'ABP_Astra_Yin', msg=contenu):
                Atelier(d, self.m).construire()
            # Rien n'est créé non plus pour l'autre profil.
            self.assertEqual({p.name: p.read_text('utf8') for p in d.iterdir()}, contenu)

    def test_mesure_impossible(self):
        d = self.lieu('nan')
        with self.assertRaises(ValueError):
            self.m.ecrire(d/'x.json', dict(distance=float('nan')))
        self.assertFalse((d/'x.json').exists())
        self.m.ecrire(d/'x.json', dict(distance=1.))
        with self.assertRaises(FileExistsError):
            self.m.ecrire(d/'x.json', dict(distance=2.))


if __name__ == '__main__':
    unittest.main()
