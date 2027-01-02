"""Une note doit s'entendre comme elle est écrite. Essais sur des sons calculés : aucune banque d'instruments n'est nécessaire."""
from __future__ import annotations

from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))

from audio.justesse import TEL_QUEL, etrangeres, faussees, soigner  # noqa: E402
from audio.moteur.base import SR  # noqa: E402
from audio.oeuvres.outils import Cadre  # noqa: E402

TIMBRE = (0.25, 0.15, 1.0, 0.1, 0.05)        # un « a » ouvert : la troisième harmonique passe devant toutes les autres


def morceau(nom='essai', couche='fond', texte='D4:2 B3:2 | G3:4 |'):
    m = Cadre(nom, 'Essai', 60, 'D5 | G', salle='nef')
    return m, m.voix('sa voix', 'soliste_homme', couche, 'chant').chante(1, texte, 0.6, phrase=0.0)


def chanter(p, timbre=TIMBRE, duree=8.0):
    """La même voix pour toutes les notes, tremblée comme un vrai chanteur."""
    t = np.arange(int(duree * SR)) / SR
    x = np.zeros(len(t))
    for e in p.evenements:
        dedans = (t >= e.debut) & (t < e.debut + e.duree)
        u = t[dedans] - e.debut
        f = 440 * 2 ** ((e.hauteur - 69) / 12)
        phase = 2 * np.pi * (f * u + 0.012 * f / 5.5 * np.sin(2 * np.pi * 5.5 * u) / (2 * np.pi))
        bord = np.minimum(1, np.minimum(u, e.duree - u) / 0.03)
        x[dedans] += bord * sum(a * np.sin((k + 1) * phase) for k, a in enumerate(timbre))
    return np.stack([x, x], 1).astype(np.float32) * 0.1


class Justesse(unittest.TestCase):
    def test_un_si_qui_siffle_est_entendu(self):
        """Ré, si, sol, chantés pareil : seule la troisième harmonique du si, un fa dièse, sort de la gamme."""
        m, p = morceau()
        trouvees = etrangeres(m, p, chanter(p))
        self.assertEqual([(n['ecrite'], n['entendue'], round(n['debut'])) for n in trouvees], [('B3', 'F#5', 2)])

    def test_le_soin_rend_la_note_et_ne_touche_que_elle(self):
        m, p = morceau()
        x = chanter(p)
        y = soigner(m, p, x)
        self.assertEqual(etrangeres(m, p, y), [])
        self.assertEqual(faussees(m, {'sa voix': y}), [])
        self.assertTrue(np.array_equal(x[:int(1.9 * SR)], y[:int(1.9 * SR)]), 'la note d\'avant a changé')
        self.assertTrue(np.array_equal(x[int(4.5 * SR):], y[int(4.5 * SR):]), 'la note d\'après a changé')
        saut = np.abs(np.diff(y[:, 0], 2)).max() / np.abs(np.diff(x[:, 0], 2)).max()
        self.assertLess(saut, 1.05, 'le soin claque')

    def test_une_voix_saine_ressort_au_bit_pres(self):
        m, p = morceau()
        x = chanter(p, (1.0, 0.5, 0.4, 0.2, 0.1))
        self.assertIs(soigner(m, p, x), x)

    def test_la_tierce_rendue_garde_son_fa_diese(self):
        """Après la semaine 43, le fa dièse est une note du monde : rien à corriger."""
        m, p = morceau(couche='tierce')
        self.assertEqual(etrangeres(m, p, chanter(p)), [])

    def test_un_accord_n_est_pas_une_fausse_note(self):
        """Dans un accord, les harmoniques de chaque note tombent sur celles des autres : on ne juge que les notes seules."""
        m = Cadre('essai', 'Essai', 60, 'G | G', salle='nef')
        p = m.voix('sa voix', 'soliste_homme', 'fond', 'nappe').tient(1, 4, ['G3', 'B3', 'D4'], 0.5)
        self.assertEqual(etrangeres(m, p, chanter(p)), [])

    def test_ce_qui_est_choisi_reste_tel_quel(self):
        for nom in TEL_QUEL:
            m, p = morceau(nom)
            x = chanter(p)
            self.assertIs(soigner(m, p, x), x)


if __name__ == '__main__':
    unittest.main()
