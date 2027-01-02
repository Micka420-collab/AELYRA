"""Écrit recettes/lot-viele-et-cornemuse.json : un alto d'élève sans vibrato, et les notes tenues d'une cornemuse seule face à la mer.

Usage : python -I ecrire_viele_cornemuse.py
Les extraits de cornemuse sont recopiés échantillon par échantillon, sans traitement : l'original pèse 173 Mo.
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'outils'))
import numpy as np, soundfile as sf
from chemins import ATELIER, RAPPORTS, RECETTES
from hauteur_voix import nom, yin
from mesurer import lire
from notes_bourdon import SR, chant
from provenance import identifiant

F = []
ALTO = {'805512': '', '805524': '', '805528': '', '805534': '', '805542': '', '805545': '', '805549': '', '805550': '', '805554': '', '805516': 'd', '805525': 'd', '805521': 'd'}   # d : note décalée d'un demi-ton par l'auteur
for i, d in ALTO.items():
    p = ATELIER / f'brut/bsd/{i}.wav'; r = json.loads(p.with_suffix('.json').read_text(encoding='utf-8')); x, sr = sf.read(str(p), always_2d=True); m = x.mean(axis=1); h = sr // 100
    e = np.array([np.abs(m[k:k + h]).max() for k in range(0, len(m) - h, h)]); k = np.flatnonzero(e > e.max() * .25); a, b = int((k[0] * .01 + .15) * sr), int(k[-1] * .01 * sr); Y = yin(m[a:b], sr, bas=80, haut=1400, fen=.04)[:, 1]; Y = Y[~np.isnan(Y)]; hz = float(np.median(Y)); n, c = nom(hz); dev = 1200 * np.log2(Y / hz)
    F.append(dict(local=str(p), fichier=f"alto/alto_{n.replace('#', 'd').replace('é', 'e')}{'_decale' if d else ''}.wav", titre=r['titre'], auteur=r['auteur'], licence='CC0-1.0', licence_url=r['licence_url'], page=r['page'], archive=r['archive'], instrument="alto d'élève, à l'archet", note_decalee=bool(d),
                  duree_s=round(len(m) / sr, 2), frequence_hz=sr, canaux=x.shape[1], hz=round(hz, 1), note=n, cents=round(c), tenue_s=round((b - a) / sr, 2), ecart_type_cents=round(float(np.std(dev[np.abs(dev) < 100])), 1)))
r = json.loads((RAPPORTS / 'cornemuse.json').read_text(encoding='utf-8'))[0]; p = pathlib.Path(r['local']); p = p if p.is_absolute() else ATELIER / p; i = sf.info(str(p)); D = ATELIER / 'coupes/cornemuse'; D.mkdir(parents=True, exist_ok=True)
NOTES = [(20.25, 27.65), (569.55, 573.85), (605.75, 609.60), (473.85, 479.80), (527.05, 532.85), (574.05, 577.95), (738.30, 741.45), (841.50, 844.30), (516.15, 519.50)]
GESTES = [(409.0, 416.0, 'depart', 'le joueur gonfle la poche, les bourdons partent puis le chant'), (597.5, 603.0, 'reprise', 'une note seule, puis les bourdons entrent'), (582.0, 590.0, 'arret', 'dernière note, puis le son tombe')]
vus = {}
for a, b, *g in NOTES + GESTES:
    y, sr = sf.read(str(p), start=int(a * i.samplerate), stop=int(b * i.samplerate), always_2d=True, dtype='int32')
    if g: n, k = g[0], dict(passage=g[1])
    else:
        hz = chant(lire(p, a, b - a, SR, 1)[:, 0]); n0, c = nom(hz); vus[n0] = vus.get(n0, 0) + 1; n = f"{n0.replace('#', 'd').replace('é', 'e')}_{vus[n0]:02d}"; k = dict(hz=round(hz, 1), note=n0, cents=round(c), bourdon_hz=235.5, tenue_s=round(b - a, 2))
    q = D / f'cornemuse_{n}.wav'; sf.write(str(q), y, sr, subtype=i.subtype)
    F.append(dict(local=str(q), fichier=f'cornemuse/{q.name}', titre=r['titre'], auteur=r['auteur'], licence=r['licence'], licence_url=r['licence_url'], page=r['page'], url=r['url'], date=r['date'], instrument='cornemuse, bourdons et chant', extrait_s=[a, b], sha256_original_entier=r['sha256'], duree_s=round(b - a, 2), frequence_hz=sr, canaux=y.shape[1], **k))
for f in F: identifiant(f['licence_url'])
T = """Alto (fichiers alto/) : CC0 1.0, neix, sons de Freesound réunis dans BSD35k-CS, Zenodo 19187100.
Cornemuse (fichiers cornemuse/) : Public Domain Mark 1.0, maximelucas.leblanc, Radio Aporee ::: Maps, Internet Archive.

Aucun crédit n'est exigé ; nous citons quand même les auteurs.

À savoir pour la cornemuse : l'étiquette a été posée par la personne qui a enregistré. Elle ne dit rien du joueur, que la fiche
ne nomme pas. Nous ne gardons donc que des notes tenues et des bourdons, aucune mélodie.
"""
N = ["alto/ : un vrai alto d'élève, archet droit, sans vibrato, son brut qui rappelle une vièle. Enregistré sans accord sur le la 440 : voir « cents » (jusqu'à -42).",
     "alto/ : note_decalee = true quand l'auteur a décalé une note voisine d'un demi-ton ; les autres sont des prises d'origine.",
     "cornemuse/ : extraits recopiés sans traitement d'une prise de seize minutes, un joueur seul face à la mer. Bourdon ténor à 235,5 Hz (la#3 + 18 centièmes), chant mesuré dans ses harmoniques.",
     "cornemuse/ : du vent sous 100 Hz ; un coupe-bas vers 150 Hz garde les bourdons ténor et l'enlève.",
     "Vielle à roue : aucune prise libre en notes séparées. La seule trouvée, avec l'accord écrit de la joueuse (archive.org, aporee_71474_83386), est jouée dans un bar bondé.",
     "Mesurés, pas encore écoutés par une personne."]
json.dump(dict(lot='viele-et-cornemuse', titre="Alto d'élève et cornemuse, pour la fête du quai", pour='Créer la musique et les ambiances', licence_texte=T, notes=N, fiches=F), open(RECETTES / 'lot-viele-et-cornemuse.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for f in F: print(f"{f['fichier']:38} {f['duree_s']:5.1f} s {f.get('hz', 0):6.1f} Hz {f.get('note', '-'):>5} {f.get('cents', 0):+4d}  {f.get('passage', '')}")
