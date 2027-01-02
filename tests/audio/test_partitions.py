"""Les partitions d'AELYRA, relues sans ouvrir un seul enregistrement : la règle du monde, les couches, les liens avec le jeu, le MIDI.

    pip install numpy scipy
    python -m unittest discover -s tests/audio
"""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / 'tools'))
from audio import aelyra_son  # noqa: E402
from audio.oeuvres import donjons, zones  # noqa: E402
from audio.partition import FauteDePartition, Morceau  # noqa: E402
from audio.produire import A_PART, ORDRE  # noqa: E402
from audio.repertoire import ETATS, GENRES, pieces  # noqa: E402


def donnees(nom: str) -> dict[str, dict]:
    return {e['id']: e for e in json.loads((RACINE / 'design/data' / f'{nom}.json').read_text('utf-8'))['records']}


class Repertoire(unittest.TestCase):
    def test_chaque_piece_suit_la_regle_du_monde(self):
        """Aucune note de Halmyre avant la révélation, aucune note étrangère, aucun frottement que personne n'a voulu."""
        for p in pieces().values():
            with self.subTest(p.id):
                self.assertEqual(aelyra_son.relire(p), [])

    def test_chaque_piece_dit_ce_qu_elle_est(self):
        for p in pieces().values():
            with self.subTest(p.id):
                self.assertIn(p.etat, ETATS)
                self.assertIn(p.genre, GENRES)
                self.assertTrue(p.titre and p.usage)

    def test_les_couches_sont_celles_que_le_jeu_sait_ouvrir(self):
        for p in pieces().values():
            if p.genre in ORDRE:
                with self.subTest(p.id):
                    m = p.ecrire()
                    self.assertTrue(m.boucle)
                    self.assertLessEqual(set(m.couches()), {*ORDRE[p.genre], *A_PART})
                    self.assertIn(ORDRE[p.genre][0], m.couches(), 'la première couche porte la musique à elle seule')

    def test_une_boucle_dure_un_nombre_entier_d_echantillons(self):
        """Sinon elle glisse d'un échantillon par tour, et deux boucles lancées ensemble se séparent."""
        for p in pieces().values():
            if p.genre in ORDRE and p.etat != 'a_refaire':
                with self.subTest(p.id):
                    n = p.ecrire().duree * 48000
                    self.assertLess(abs(n - round(n)), 0.51)


class Jeu(unittest.TestCase):
    def test_les_zones_existent(self):
        connues = donnees('zones')
        for z in zones.toutes().values():
            with self.subTest(z.nom):
                self.assertTrue(z.zones and set(z.zones) <= set(connues), z.zones)
                self.assertGreater(z.pied(), 1.0)

    def test_les_donjons_et_leurs_gardiens_existent(self):
        lieux, combats = donnees('dungeons'), donnees('creature_combat')
        for d in donjons.tous().values():
            self.assertIn(d.donjon, lieux)
            for g in d.gardiens:
                with self.subTest(g.nom):
                    self.assertIn(g.creature, {c.get('creature', i) for i, c in combats.items()} | set(combats))
                    self.assertEqual(set(ORDRE['boss']) & set(g.boucle().couches()), set(ORDRE['boss']), "phase1, phase2, phase3 et l'équipe")


class Regle(unittest.TestCase):
    def morceau(self, **k) -> Morceau:
        return Morceau('essai', 'Essai', 120, 2, boucle=True, **k)

    def test_la_note_de_halmyre_est_refusee(self):
        m = self.morceau()
        m.pupitre('flûte', 'flute', 'chant').chante(1, 'D4:2 F#4:2 |')
        self.assertEqual(len(m.fautes()), 1)

    def test_la_note_de_halmyre_revient_apres_la_revelation(self):
        for couche, revelee in (('tierce', False), ('chant', True)):
            m = self.morceau(revelee=revelee)
            m.pupitre('flûte', 'flute', couche).chante(1, 'D4:2 F#4:2 |')
            self.assertEqual(m.fautes(), [])

    def test_une_mesure_incomplete_est_refusee(self):
        with self.assertRaises(FauteDePartition):
            self.morceau().pupitre('flûte', 'flute', 'chant').chante(1, 'D4:2 E4:1 |')

    def test_un_frottement_tenu_est_vu(self):
        m = self.morceau()
        m.pupitre('un', 'flute', 'fond').tient(1, 2, ['B4'])
        m.pupitre('deux', 'flute', 'fond').tient(1, 2, ['C5'])
        self.assertEqual(len(m.frottements(0.9)), 1)


class Outil(unittest.TestCase):
    def lancer(self, *ordre: str) -> tuple[int, str]:
        sortie = io.StringIO()
        with contextlib.redirect_stdout(sortie):
            code = aelyra_son.main(list(ordre))
        return code, sortie.getvalue()

    def test_verifier(self):
        code, dit = self.lancer('verifier')
        self.assertEqual(code, 0, dit)
        self.assertIn(f'{len(pieces())} pièces relues', dit)

    def test_liste(self):
        code, dit = self.lancer('liste', 'le_serment')
        self.assertEqual((code, len(dit.splitlines())), (0, 1))
        self.assertIn('validee', dit)

    def test_une_piece_inconnue_est_nommee(self):
        with self.assertRaisesRegex(SystemExit, 'pas_ecrite'):
            self.lancer('verifier', 'pas_ecrite')

    def test_midi(self):
        """Un fichier que n'importe quel logiciel de musique ouvre : une piste de tempo, puis une par pupitre, chaque note éteinte."""
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.lancer('midi', 'le_serment', '--vers', d)[0], 0)
            brut = (Path(d) / 'serment.mid').read_bytes()
        genre, nombre, _ = struct.unpack('>HHH', brut[8:14])
        self.assertEqual((brut[:4], genre, nombre), (b'MThd', 1, 1 + len(pieces()['le_serment'].ecrire().pupitres)))
        i, lus = 14, 0
        while i < len(brut):
            self.assertEqual(brut[i:i + 4], b'MTrk')
            i += 8 + struct.unpack('>I', brut[i + 4:i + 8])[0]
            self.assertEqual(brut[i - 3:i], b'\xff\x2f\x00')
            lus += 1
        self.assertEqual((i, lus), (len(brut), nombre))


if __name__ == '__main__':
    unittest.main()
