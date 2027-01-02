"""Écrit recit.json : huit courtes scènes du livret, montées avec les sons rangés, à écouter les yeux fermés.

Ce ne sont pas des sons du jeu : là, c'est le moteur qui joue chaque son. Elles servent à juger si un moment tient debout.
Les pas d'Oréa viennent du fil de la musique ; les sons rangés dont ils sont faits sont cités (d_apres).
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'outils'))
from chemins import RECETTES
H, M, P, A = 'sons/histoire/', 'musique/arrivee/pas/', 'sons/port/', 'sons/arrivee/'; L = []
PAS = ['sons/effets/grave_03.wav', 'sons/effets/grave_04.wav', 'sons/scenes/masse_gemit_01.wav', 'sons/scenes/masse_gemit_02.wav', 'sons/scenes/masse_gemit_06.wav']
def s(son, a, fort, place=0., **k): return {'son': son if '/' in son else f'{H}{son}.wav', 'a': a, 'fort': fort, 'place': place, **k}
def pas(n, a, fort, place=0.): return s(f'{M}arrivee_pas_dorea_0{n}.wav', a, fort, place, d_apres=PAS)
def scene(nom, geste, duree_s, *pistes): L.append({'nom': f'recit_{nom}', 'geste': geste, 'duree_s': duree_s, 'pistes': sorted(pistes, key=lambda p: p['a'])})

scene('premier_pas', 'Le premier pas : la vaisselle, les vitres, les cloches ; un coup sourd, des oiseaux, et la mer qui retombe', 34.,
      s(P + 'S_Astra_Ressac_Ponton.wav', 0, -44, tenir=34, monte=1.5, baisse=4), s('ville_tinte_01', .8, -27), pas(1, 13.9, -10), s('vaisselle_tremble_02', 14.3, -31, -.3), s('nuee_envol_01', 15., -23, monte=.5), s('mer_retombe_01', 17.4, -23), pas(2, 21.9, -13))
scene('deux_titans', 'Deux Titans se cherchent : Oréa à gauche, Cindre à droite, une toux de la taille d’une ville, puis un seul souffle', 54.,
      s('sons/ambiances/vent_cimes.wav', 0, -46, tenir=54, monte=3, baisse=4, loin_hz=900),
      s('cindre_inspire_01', 1., -22, .7), s('orea_inspire_01', 2.8, -20, -.6), s('cindre_expire_01', 5.2, -21, .7), s('orea_expire_01', 6.6, -19, -.6), s('cindre_toux_01', 12., -14, .6),
      s('orea_inspire_02', 18.8, -20, -.6), s('cindre_inspire_02', 20.6, -22, .7), s('orea_expire_02', 22.7, -19, -.6), s('cindre_expire_02', 25.1, -21, .7), s('tasses_ensemble_01', 29.6, -27),
      s('orea_inspire_03', 31.6, -19, -.5), s('cindre_inspire_03', 31.9, -21, .5), s('orea_expire_03', 35.9, -18, -.5), s('cindre_expire_03', 36.1, -20, .5),
      s('orea_inspire_01', 42.6, -18, -.35), s('cindre_inspire_01', 42.6, -19, .35), s('orea_expire_01', 46.7, -17, -.35), s('cindre_expire_01', 46.7, -18, .35))
scene('halmyre', 'Le seuil de Halmyre : tes pas, puis plus rien ; un souffle si lent qu’on le croit arrêté ; quelqu’un reprend le sien', 36.,
      *[s(f'{P}S_Astra_Pas_Pierre_{n:02d}.wav', a, f) for n, a, f in ((1, .6, -22), (2, 1.22, -23), (3, 1.86, -22), (4, 2.55, -23), (5, 3.28, -24), (6, 4.15, -26))],
      s('halmyre_inspire_01', 9.6, -20), s('halmyre_expire_01', 18.3, -19), s('souffle_repris_01', 30.2, -18, .1))
scene('sept_sieges', 'Sept sièges, et un blanc : la pierre qui sonne creux, le siège que l’on tire, les sept dalles dans l’ordre du Serment, et le tonnerre d’abord', 33.,
      s('sons/ambiances/vent_cimes.wav', 0, -45, tenir=33, monte=2, baisse=3, loin_hz=700), s('dalle_creuse_01', .9, -21), s('siege_pierre_racle_01', 2., -25), *[s(f'dalle_pleine_{v}_01', round(7.4 + 1.75 * k, 2), -17, x) for k, v, x in ((0, 'orea', -.7), (2, 'ostrelle', -.35), (3, 'tessane', -.1), (4, 'cindre', .15), (5, 'vesperine', .35), (6, 'ileane', .55), (7, 'aumelin', .75))], s('tonnerre_devant_01', 22.8, -14))
scene('derriere_la_porte', 'Derrière la porte : on s’assoit, un petit coup attend, le coup grandit ; une main plus douce, des gens qui respirent, une bougie', 41.5,
      s('sons/ambiances/vent_cimes.wav', 0, -48, tenir=39.6, monte=2, baisse=.2, loin_hz=350), s('assise_veilleuse_01', .6, -28), s('petit_coup_porte_01', 9.5, -26, .2), s('petit_coup_porte_02', 15.5, -25, .2), s('coup_qui_grandit_01', 19., -15), s('petit_coup_douce_main_01', 28.6, -29, .2), s('souffles_derriere_porte_01', 29.9, -29, tenir=9.6, monte=1.4, baisse=.3), s('bougie_soufflee_01', 39.6, -26))
scene('quai_compte', 'Tout le quai compte : trois voix, puis sept, puis tout le monde tire la toile ; personne ne respire ; un coup, les verres, la réponse ; quelqu’un court, pieds nus', 46.,
      s(P + 'S_Astra_Ressac_Ponton.wav', 0, -45, tenir=21, monte=1.5, baisse=1.5), s('quai_compte_monte_01', .6, -20),
      *[s(f'{A}hisser_0{n}.wav', round(4.15 + 4.7 * k + d, 2), f, x, loin_hz=2600) for k, n, d, f, x in ((0, 2, 0, -37, -.3), (1, 4, 0, -35, .3), (1, 1, .06, -37, -.4), (2, 3, 0, -32, .2), (2, 5, .05, -33, -.5), (3, 6, 0, -29, -.2), (3, 2, .07, -30, .4))],
      *[s(f'{P}S_Astra_Bois_Corde_{n:02d}.wav', round(4.35 + 4.7 * k, 2), f, x) for k, n, f, x in ((0, 1, -36, .5), (1, 3, -34, .5), (2, 5, -32, .4), (3, 7, -30, .4))],
      s('meches_brulent_01', 20.8, -36, tenir=6.6, monte=.6, baisse=.3), pas(3, 27.8, -14), s('verres_entre_deux_coups_01', 27.9, -22), pas(4, 35.9, -18), s(P + 'S_Astra_Ressac_Ponton.wav', 36.5, -44, tenir=9.5, de=22, monte=3, baisse=1.5), s('pieds_nus_courent_01', 40.6, -27))
scene('ville_tousse', 'La ville tousse : un grondement qui monte par les semelles, des braises qui rebondissent, une toux, puis toutes', 30.,
      s('sons/ambiances/foule_marche_01.wav', 0, -41, tenir=9, monte=1.5, baisse=4, loin_hz=1500), s('cindre_quinte_rue_01', 1.3, -15), s('braises_tole_01', 6.2, -27, monte=.3, baisse=3), *[s(f'braise_rebond_0{n}', a, f, x) for n, a, f, x in ((1, 6.3, -23, -.6), (3, 7.9, -25, .5), (2, 9.4, -24, .8), (5, 11.2, -26, -.3), (4, 13.1, -28, .2))], s('foule_se_tait_01', 15., -43, tenir=15, monte=1.5, baisse=1.5), s('toux_seule_01', 16.4, -23, -.2), s('salle_tousse_01', 18., -21))
scene('cour_ecole', 'Une phrase à cloche-pied : l’école au loin, une enfant saute de pierre en pierre, une pomme, la cour se tait, et le ballon roule encore', 28.,
      s('sons/ambiances/feuillages_01.wav', 0, -46, tenir=28, monte=2, baisse=2, loin_hz=2500), s('ecole_loin_01', .6, -24), s('enfant_saute_pierres_01', 6.8, -28, .1), s('pomme_croque_01', 13.8, -25), s('cour_se_tait_01', 15.8, -27), s('ballon_roule_mur_01', 23.9, -26, .4))
(RECETTES / 'recit.json').write_text(json.dumps(L, ensure_ascii=False, indent=1), encoding='utf-8'); print(len(L), 'scènes,', round(sum(x['duree_s'] for x in L) / 60, 1), 'min')
