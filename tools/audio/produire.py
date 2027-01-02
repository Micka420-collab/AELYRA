"""La chaîne de fabrication : une partition devient des fichiers prêts pour le jeu, avec leur fiche de mesures.

Une boucle sort couche par couche. Toutes ses couches reçoivent la même correction et le même gain, jamais de limiteur :
leur somme est exactement le mélange réglé, quelles que soient celles que le jeu fait entendre.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path

import numpy as np

from . import droits
from .moteur.base import SR, db, filtre, filtrer, fondu
from .moteur.mesure import clics, correlation, crete_vraie, etendue, perte_mono, raccord, resonances, sonie, sonie_courte, spectre_octaves
from .moteur.mixage import cellules_spectre, filtrer_boucle, finir, limiter
from .justesse import faussees
from .partition import Morceau
from .rendu import AVANT, additionner, ecrire, melanger, pistes, regler

NIVEAUX = {'exploration': -28.0, 'ville': -28.0, 'combat': -23.0, 'boss': -20.0, 'passage': -19.0, 'fete': -23.0, 'choix': -18.0}   # sonie du fichier, toutes couches ouvertes
CRETE = -1.0
FORT = {'entree': -12.0, 'leve': -14.0, 'mue': -13.0, 'fin': -14.0, 'salut': -19.0, 'depart': -14.0}      # sonie des 400 ms les plus fortes, par moment
MAITRE = {'salut': -24.0}                                  # un coup bref passe le limiteur de plus bas : il garde son attaque
# Du plus calme au plus fort : l'ordre dans lequel le jeu ouvre les couches.
ORDRE = {'boss': ('phase1', 'phase2', 'phase3', 'chant'), 'combat': ('pouls', 'combat', 'chant', 'peril'),
         'exploration': ('fond', 'vie', 'chant', 'ombre'), 'ville': ('fond', 'vie', 'chant', 'ombre'),
         'fete': ('luth', 'cadre', 'caisse', 'flute', 'violon', 'foule', 'orchestre', 'choeur'),
         'choix': ('fond', 'blade', 'axe', 'staff', 'necromancer', 'bow')}
# Deux couches ne jouent pas avec toutes les autres : « nuit » remplace « vie » et « chant », « tierce » s'ajoute après la semaine 43.
A_PART = ('nuit', 'tierce')


@dataclass
class Boucle:
    nom: str
    titre: str
    genre: str
    couches: dict[str, np.ndarray]
    gains: dict[str, float]
    audible: dict[str, float]
    mesures: dict = field(default_factory=dict)
    credits: list = field(default_factory=list)

    def jusqua(self, *noms: str) -> np.ndarray:
        """Le mélange de ces couches, comme le jeu le fait entendre."""
        return melanger({k: v for k, v in self.couches.items() if k in noms})

    def tout(self) -> np.ndarray:
        return self.jusqua(*[k for k in self.couches if k not in A_PART])


def boucler(m: Morceau, genre: str, processus: int | None = None) -> Boucle:
    """Rend une boucle, règle ses pupitres, puis lui donne une seule correction et un seul gain."""
    rendues = pistes(m, processus)
    couche = {p.nom: p.couche for p in m.pupitres}
    gains, audible = regler(m, {k: v for k, v in rendues.items() if couche[k] not in A_PART})
    if 'nuit' in couche.values():
        # La nuit se règle à part, contre le fond seul, sans toucher au fond : le jour et la nuit se croisent dans le jeu.
        seuls = {k: v for k, v in rendues.items() if couche[k] in ('fond', 'nuit')}
        nuit, entendue = regler(m, seuls)
        ecart = float(np.mean([gains[k] - nuit[k] for k in seuls if couche[k] == 'fond']))
        for k in seuls:
            if couche[k] == 'nuit':
                gains[k], audible[k] = round(nuit[k] + ecart, 2), entendue[k]
    couches = additionner(m, rendues, gains)
    b = Boucle(m.nom, m.titre, genre, couches, gains, audible, credits=droits.credits(droits.des_instruments(p.jeu.instrument for p in m.pupitres)))
    cellules = [filtre('haut', 28, 0.7), *cellules_spectre(b.tout())]
    couches = {k: filtrer_boucle(v, *cellules) for k, v in couches.items()}
    b.couches = couches
    g = NIVEAUX[genre] - sonie(b.tout())
    crete = crete_vraie(b.tout())
    if crete + g > CRETE:
        raise ValueError(f'{m.nom} : crête à {crete + g:.1f} dBTP pour {NIVEAUX[genre]} LUFS, à calmer dans la partition')
    b.couches = {k: (v * float(db(g))).astype(np.float32) for k, v in couches.items()}
    b.mesures = mesurer_boucle(b, m) | {'notes_faussees': faussees(m, rendues, gains)}
    return b


def mesurer_boucle(b: Boucle, m: Morceau) -> dict:
    x = b.tout()
    ouvertes, montee = [], {}
    for k in ORDRE[b.genre]:
        if k in b.couches:
            ouvertes.append(k)
            montee[k] = round(sonie(b.jusqua(*ouvertes)), 1)
    r = {k: raccord(v) for k, v in {'tout': x, **b.couches}.items()}
    return {
        'duree_s': round(len(x) / SR, 3), 'echantillons': len(x), 'mesures': m.mesures, 'temps_par_mesure': m.mesure, 'tempo': m.tempo[0][1],
        'sonie_lufs': round(sonie(x), 2), 'etendue_lu': round(etendue(x), 2), 'crete_dbtp': round(crete_vraie(x), 2),
        'correlation': round(correlation(x), 3), 'perte_mono_lu': round(perte_mono(x), 2),
        **({'nuit_lufs': round(sonie(b.jusqua('fond', 'nuit')), 1)} if 'nuit' in b.couches else {}),
        'montee_lufs': montee, 'couches_lufs': {k: round(sonie(v), 1) for k, v in b.couches.items()},
        'raccord_saut': {k: round(v['saut'], 2) for k, v in r.items()}, 'raccord_niveau_db': round(r['tout']['ecart_niveau_db'], 1),
        'octaves_db': {str(int(k)): round(v, 1) for k, v in spectre_octaves(x).items()},
        'resonances': [(round(f), round(e, 1)) for f, e in resonances(x)], 'clics': clics(x)[:12],
        'masques': sorted(k for k, v in b.audible.items() if v < -16),
    }


def signaler(s, processus: int | None = None) -> tuple[np.ndarray, dict]:
    """Rend un signal court : la musique, puis les bruits du lieu, au niveau voulu. Le premier son est à l'instant zéro."""
    m = s.morceau
    rendues = pistes(m, processus)
    gains, audible = regler(m, rendues)
    x = melanger(additionner(m, rendues, gains))
    x = filtrer(x, filtre('haut', 26, 0.7), *cellules_spectre(x, 0.5, 3.0))
    repere = float(sonie_courte(x, SR, 0.4, 0.05).max())
    for i, (t, niveau, son) in enumerate(s.bruits):
        y = np.asarray(son(np.random.default_rng([sum(map(ord, m.nom)), i])), np.float64)
        y = np.stack([y, y], 1) if y.ndim == 1 else y
        y = y * float(db(repere + niveau - float(sonie_courte(y, SR, 0.4, 0.05).max())))
        bord = min(int(0.4 * SR), len(y) // 3)
        y[-bord:] *= fondu(bord)[::-1][:, None]
        a = int((AVANT + t) * SR)
        if a + len(y) > len(x):
            x = np.pad(x, ((0, a + len(y) - len(x)), (0, 0)))
        x[a:a + len(y)] += y
    x = x * float(db(s.sonie - float(sonie_courte(x, SR, 0.4, 0.05).max())))
    if crete_vraie(x) > CRETE:
        x = limiter(x, CRETE)
    # Ni silence devant, ni longue traîne inaudible derrière.
    fort = np.abs(x).max(1)
    audibles = np.flatnonzero(fort > float(db(-66)))
    debut = max(0, int(audibles[0]) - 64) if len(audibles) else 0
    fin = min(len(x), int(audibles[-1]) + SR // 5) if len(audibles) else len(x)
    x = x[debut:fin].copy()
    bord = min(SR // 5, len(x) // 4)
    x[:64] *= fondu(64)[:, None]
    x[-bord:] *= fondu(bord)[::-1][:, None]
    c = sonie_courte(x, SR, 0.4, 0.05)
    return x, {'duree_s': round(len(x) / SR, 3), 'depart_s': round(AVANT - debut / SR, 3), 'fort_lufs': round(float(c.max()), 2),
               'sonie_lufs': round(sonie(x), 2), 'crete_dbtp': round(crete_vraie(x), 2), 'plus_fort_a_s': round(float(np.argmax(c)) * 0.05 + 0.2, 2),
               'correlation': round(correlation(x), 3), 'clics': len(clics(x)), 'masques': sorted(k for k, v in audible.items() if v < -16)}


def _fiche(dossier: Path, fiche: dict) -> dict:
    (dossier / f"{fiche['id']}.json").write_text(json.dumps(fiche, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return fiche


def _credits(m: Morceau, marque: int) -> list:
    """Ceux à qui l'on doit les instruments de la partition, et les prises ouvertes depuis `marque`."""
    return droits.credits(droits.des_instruments(p.jeu.instrument for p in m.pupitres) | set(droits.ouverts(marque)))


def poser_signal(s, nom: str, dossier: Path, processus: int | None = None) -> dict:
    """Écrit un signal court (quête, niveau, victoire) et sa fiche."""
    marque = droits.marque()
    x, mesures = signaler(s, processus)
    ecrire(dossier / f'{nom}.flac', x, 24)
    return _fiche(dossier, {'id': nom, 'titre': s.morceau.titre, 'genre': 'signal', 'usage': s.usage, 'fichier': f'{nom}.flac', **mesures, 'credits': _credits(s.morceau, marque)})


def poser_theme(m: Morceau, nom: str, dossier: Path, processus: int | None = None) -> dict:
    """Le thème de l'écran titre, d'une seule pièce. Le réglage est celui du maître que Micka a validé : ne rien y changer."""
    marque = droits.marque()
    rendues = pistes(m, processus)
    x = finir(melanger(additionner(m, rendues, regler(m, rendues)[0])), m.sonie, CRETE)
    ecrire(dossier / f'{nom}.flac', x, 24)
    return _fiche(dossier, {'id': nom, 'titre': m.titre, 'genre': 'theme', 'fichier': f'{nom}.flac', 'duree_s': round(len(x) / SR, 3), 'sonie_lufs': round(sonie(x), 2), 'etendue_lu': round(etendue(x), 2),
                            'crete_dbtp': round(crete_vraie(x), 2), 'correlation': round(correlation(x), 3), 'credits': _credits(m, marque)})


def gain_au_plus_fort(x: np.ndarray, fort: float) -> float:
    """Le gain qui amène les 400 ms les plus fortes à cette sonie."""
    return float(db(fort - float(sonie_courte(x, SR, 0.4, 0.05).max())))


def sceller(s, dossier: Path, fort: float = -13.0, *, force: float = 0.30, extinction: float = 1.6, maitre: float = -16.0, **fiche_en_plus) -> dict:
    """Écrit une scène courte (annonce, réveil d'un gardien, fin) en un seul fichier. `fort` : sonie de ses 400 ms les plus fortes.

    `maitre` : sonie à laquelle la scène passe par le limiteur ; plus bas, un coup bref garde toute son attaque."""
    x = s.finir(maitre, CRETE, naissance=0.004, extinction=extinction, force=force)
    x = x * gain_au_plus_fort(x, fort)
    if crete_vraie(x) > CRETE:
        x = limiter(x, CRETE)
    ecrire(dossier / f'{s.nom}.flac', x, 24)
    c = sonie_courte(x, SR, 0.4, 0.05)
    fiche = {'id': s.nom, 'titre': s.titre, 'genre': 'scene', 'fichier': f'{s.nom}.flac', 'duree_s': round(len(x) / SR, 3), 'sonie_lufs': round(sonie(x), 2), 'fort_lufs': round(float(c.max()), 2),
             'plus_fort_a_s': round(float(np.argmax(c)) * 0.05 + 0.2, 2), 'crete_dbtp': round(crete_vraie(x), 2), 'correlation': round(correlation(x), 3), 'clics': len(clics(x)),
             'octaves_db': {str(int(k)): round(v, 1) for k, v in spectre_octaves(x).items()}, 'resonances': [(round(f), round(e, 1)) for f, e in resonances(x)],
             'bus_lufs': {k: round(sonie(v), 1) for k, v in s.bus.items()}, 'courbe_lufs': [round(float(v), 1) for v in sonie_courte(x, SR, 0.4, 0.5)],
             'credits': s.credits(), 'sources': s.sources, **fiche_en_plus}
    return _fiche(dossier, fiche)


def decouper(s, groupes: dict[str, tuple[str, ...]], dossier: Path, prefixe: str, cible: float, *, bits: int = 24, forme: str = 'flac', **fin) -> dict:
    """Écrit une longue scène en pistes séparées, toutes depuis l'instant zéro : on les additionne sans rien régler, et on retrouve le mélange."""
    pistes_ = s.couches(groupes, cible, CRETE, **fin)
    x = melanger(pistes_)
    fichiers = {}
    for k, v in pistes_.items():
        ecrire(dossier / f'{prefixe}_{k}.{forme}', v, bits)
        fichiers[k] = f'{prefixe}_{k}.{forme}'
    c = sonie_courte(x, SR, 0.4, 0.1)
    fiche = {'id': prefixe, 'titre': s.titre, 'genre': 'scene', 'fichiers': fichiers, 'duree_s': round(len(x) / SR, 3), 'sonie_lufs': round(sonie(x), 2), 'crete_dbtp': round(crete_vraie(x), 2),
             'fort_lufs': round(float(c.max()), 1), 'plus_fort_a_s': round(float(np.argmax(c)) * 0.1 + 0.2, 1), 'correlation': round(correlation(x), 3), 'pistes_lufs': {k: round(sonie(v), 1) for k, v in pistes_.items()},
             'courbe_lufs': [round(float(v), 1) for v in sonie_courte(x, SR, 0.4, 1.0)], 'clics': clics(x)[:12],
             'credits': s.credits(), 'sources': s.sources}
    return fiche | {'melange': x}


def poser(b: Boucle, dossier: Path) -> dict:
    """Écrit une boucle en FLAC 24 bits, une couche par fichier, et rend sa fiche."""
    fichiers = {}
    for k, v in b.couches.items():
        chemin = dossier / b.nom / f'{b.nom}_{k}.flac'
        ecrire(chemin, v, 24)
        fichiers[k] = f'{b.nom}/{chemin.name}'
    fiche = {'id': b.nom, 'titre': b.titre, 'genre': b.genre, 'fichiers': fichiers, 'gains_db': b.gains, **b.mesures, 'credits': b.credits}
    return _fiche(dossier / b.nom, fiche)


def passer(zone, dossier: Path, processus: int | None = None) -> dict:
    """Rend le grand moment d'une zone : la version d'écoute, et ses couches pour le jeu, dont la somme est cette version au bit près."""
    s = zone.passage(processus or 2)
    # Réglée au niveau d'écoute, puis baissée d'un bloc : le jeu fait entendre exactement ce qui a été écouté et choisi.
    baisse = float(db(NIVEAUX['passage'] + 16.0))
    couches = {k: v * baisse for k, v in s.couches(zone.couches, -16.0, CRETE, **zone.fin).items()}
    x = melanger(couches)
    d = dossier / f'{zone.nom}_passage'
    fichiers = {}
    for k, v in couches.items():
        ecrire(d / f'{zone.nom}_passage_{k}.flac', v, 24)
        fichiers[k] = f'{d.name}/{zone.nom}_passage_{k}.flac'
    c = sonie_courte(x, SR, 3.0, 0.1)
    pied = zone.pied()
    fiche = {'id': f'{zone.nom}_passage', 'titre': s.titre, 'genre': 'passage', 'fichiers': fichiers, 'duree_s': round(len(x) / SR, 3), 'pied_s': round(pied, 3),
             'sonie_lufs': round(sonie(x), 2), 'etendue_lu': round(etendue(x), 2), 'crete_dbtp': round(crete_vraie(x), 2), 'fort_lufs': round(float(c.max()), 1), 'plus_fort_a_s': round(float(np.argmax(c)) * 0.1 + 1.5, 1),
             'correlation': round(correlation(x), 3), 'couches_lufs': {k: round(sonie(v), 1) for k, v in couches.items()}, 'clics': clics(x)[:12],
             'octaves_db': {str(int(k)): round(v, 1) for k, v in spectre_octaves(x).items()}, 'resonances': [(round(f), round(e, 1)) for f, e in resonances(x)],
             'credits': s.credits(), 'sources': s.sources}
    return _fiche(d, fiche)
