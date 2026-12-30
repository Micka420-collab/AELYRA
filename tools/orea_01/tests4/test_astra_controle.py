"""Choix du profil, preuve du lecteur mesuré et reprise de construction, sans Unreal.

Le moteur est remplacé par des doublures : ces essais prouvent la logique, pas le rendu ni les graphes.
"""
import copy
import importlib.util
import itertools
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import ModuleType, SimpleNamespace as Bloc
import unittest
from unittest.mock import MagicMock, patch

import orea_mouvement as mouvement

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

    def get_animation_mode(self):
        return self.mode

    def play_animation(self, clip, boucle):
        self.mode = 'séquence'

    def set_anim_instance_class(self, classe):
        self.mode, self.classe = 'blueprint', classe

    def get_anim_instance(self):
        return MagicMock()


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
                        self.assertEqual(animation.sol.call_args.args[-1], air or slot == 'DefaultSlot')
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

    def test_graphe_incompatible_rend_la_main(self):
        g = self.choisir('Kwang')
        self.assertTrue(self.image())
        g._astra.instance.set_editor_property.side_effect = RuntimeError('variable absente')
        self.assertFalse(mouvement.suivre(g, 1, Bloc(x=400., y=0., z=0.), False))
        self.assertFalse(self.image(1))
        self.assertTrue(g._astra_echec)
        self.assertEqual('séquence', g.actor.skeletal_mesh_component.mode)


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

    def passage(self, phase, incident=None, raccord=True):
        """Joue mesurer() en entier : horloge simulée, une image toutes les 10 ms."""
        m = editeur('astra_mesures')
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
        g.opened, g.special, g.active = True, 0., None
        g.select = lambda i: None
        g.commit = lambda: self.choisir('Kwang')
        g.cast = lambda slot: setattr(g, 'special', s.now+.7)
        jeu = ModuleType('orea_play')
        jeu._session, jeu._failed, jeu.install = s, None, lambda: None
        projet = self.contenu/'projet'
        (projet/'Saved/Logs').mkdir(parents=True, exist_ok=True)
        (projet/'Saved/Logs/AelyraOrea.log').write_text('LogInit: OS: Windows, GPU: Essai\n', 'utf8')
        def commande(monde, texte, pc):
            Path(texte.split('"')[1]).write_bytes(b'png')
        u.SystemLibrary.execute_console_command.side_effect = commande
        m.verifier = lambda _: (projet, MagicMock())
        numero = 0
        with patch.dict(sys.modules, orea_play=jeu), patch.object(m, 'time', Bloc(
                perf_counter=lambda: temps[0], strftime=lambda _: essai)):
            m.mesurer(phase)
            while 'mesure' in rappels:
                temps[0] += .01
                numero += 1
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
        self.assertEqual(set(m.comparer(avant, apres)), set(m.VUES))
        with self.assertRaises(ValueError):
            m.comparer(avant, dict(avant, phase='apres'))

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


class TestsRaccord(Heros):
    """La vraie galerie, raccord posé, avec ses propres commit() et follow()."""
    def galerie(self):
        source = (RACINE/'runtime/orea_choix.py').read_text('utf-8')
        if 'suivre_astra' not in source:
            if not shutil.which('git'):
                self.skipTest('git absent')
            copie = self.contenu/'raccord/tools/orea_01/runtime/orea_choix.py'
            copie.parent.mkdir(parents=True)
            copie.write_text(source, 'utf-8', newline='\n')
            patchs = (RACINE/'raccords/astra.patch').read_bytes().replace(b'\r\n', b'\n')
            fait = subprocess.run(['git', 'apply', '-'], input=patchs, cwd=self.contenu/'raccord',
                                  env=dict(os.environ, GIT_CEILING_DIRECTORIES=str(self.contenu)),
                                  capture_output=True)
            self.assertEqual(fait.returncode, 0, fait.stderr)
            source = copie.read_text('utf-8')
        module = ModuleType('orea_choix')
        exec(compile(source, 'orea_choix.py', 'exec'), module.__dict__)
        return module

    def test_vraies_selections(self):
        module = self.galerie()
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
            corps.set_play_rate = lambda _: None
        g = module.Galerie(s)
        g.wash, g.fov, g.cursor = MagicMock(), 90., False
        g.armer = g.visible = lambda *_: None
        lus = []
        for voie in ('Kwang', 'Voyageur', 'Yin', 'Voyageur', 'Kwang'):
            g.index = module.ROLES.index(voie)
            g.preview = g.roles[voie]
            g.commit()
            self.assertEqual(g.active, voie)
            for _ in range(5):
                s.now += .016
                g.follow()
            if g.actor is None:
                # Cette galerie laisse au Voyageur son propre Blueprint.
                self.assertEqual((voie, g._astra_actif, g._astra_echec), ('Voyageur', False, False))
                continue
            self.assertTrue(g._astra_actif, u.log_warning.call_args)
            self.assertEqual((g._astra.voie, g._astra.profil), (voie, mouvement.PROFILS[voie]))
            lus.append(voie)
        self.assertLessEqual({'Kwang', 'Yin'}, set(lus))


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
        self.graphe_refuse = False
        u.get_default_object.return_value.call_method.side_effect = lambda *_: self.etape(
            lambda: Bloc(warnings=['refus'] if self.graphe_refuse else [], revision=1))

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
        if self.disque(a.chemin).exists():
            raise AssertionError('Fichier réécrit ' + a.chemin)
        self.disque(a.chemin).write_text(json.dumps(a.marques), 'utf8')
        return True

    def charger(self, chemin):
        if not chemin.startswith(mouvement.RACINE):
            return MagicMock()
        if chemin not in self.memoire:
            self.memoire[chemin] = Bloc(chemin=chemin, marques=json.loads(self.disque(chemin).read_text('utf8')))
        return self.memoire[chemin]

    def construire(self):
        m = self.module
        releve = ModuleType('astra_releve')
        releve.COPIE, releve.garde = 'copie', lambda u, c: (self.dossier.parents[3], None, None)
        faux_os = Bloc(fsync=lambda d: self.etape(lambda: os.fsync(d)),
                       replace=lambda a, b: self.etape(lambda: os.replace(a, b)))
        mesures = lambda u, profil, modele: dict(
            squelette=profil, pieds=[dict(os='foot_l'), dict(os='foot_r')],
            clips={k: dict(asset='/P/'+k) for k in mouvement.sequences(profil)})
        with patch.dict(sys.modules, unreal=self.u, astra_releve=releve), \
                patch.object(m, 'os', faux_os), patch.object(m, 'mesurer', mesures):
            return m.construire()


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
            self.assertEqual(abp, {self.m.MARQUE: fiche['lot']})
            self.assertEqual((fiche['profil'], fiche['squelette']), (profil, profil))

    def test_construction_puis_relance(self):
        d = self.lieu('neuf')
        a = Atelier(d, self.m)
        self.assertEqual(a.construire(), dict(Kwang='neuf', Yin='neuf'))
        self.verifier_paires(d)
        avant = {p: p.read_bytes() for p in d.iterdir()}
        self.assertEqual(Atelier(d, self.m).construire(), dict(Kwang='complet', Yin='complet'))
        self.assertEqual({p: p.read_bytes() for p in d.iterdir()}, avant)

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
