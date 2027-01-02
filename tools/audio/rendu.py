"""Du papier au son : rend chaque pupitre, pose la salle, additionne par couche, referme les boucles."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
import hashlib
import multiprocessing
import os
from pathlib import Path
import tempfile
import time

import numpy as np

from .moteur.base import SR, db, filtre, filtrer, fondu
from .moteur.articule import articuler
from .moteur.espace import placer
from .moteur.instruments import banques
from .moteur.jeu import jouer
from .moteur.ligne import chanter
from .moteur.manieres import MANIERES, Articulee
from .moteur.mixage import compresser
from .moteur import rue
from .justesse import soigner
from .partition import Morceau, Pupitre

AVANT = 0.30   # marge avant le premier temps, pour les attaques qui anticipent
TRAINE = 7.0   # marge après la fin, pour la salle
SEC = 'sec'    # aucune salle : le son nu d'un musicien que le jeu placera lui-même dans la sienne


def _reserve() -> Path | None:
    """Dossier où garder les pupitres déjà rendus (variable AELYRA_RESERVE). Absent : tout est recalculé."""
    chemin = os.environ.get('AELYRA_RESERVE')
    return Path(chemin) if chemin else None


def empreinte(p: Pupitre) -> str:
    """Change dès que les notes, le jeu, la place, la durée ou le code du moteur changent."""
    m, h = p.morceau, hashlib.sha256()
    for source in ('base', 'sf2', 'instruments', 'synthese', 'jeu', 'espace'):
        h.update((Path(__file__).parent / 'moteur' / f'{source}.py').read_bytes())
    if p.jeu.instrument in MANIERES:   # une ligne dépend aussi de son moteur, de sa manière et des personnes enregistrées
        h.update((Path(__file__).parent / 'moteur' / 'ligne.py').read_bytes())
        if isinstance(MANIERES[p.jeu.instrument], Articulee):
            h.update((Path(__file__).parent / 'moteur' / 'articule.py').read_bytes())
        h.update(repr(MANIERES[p.jeu.instrument]).encode())
        h.update((banques() / MANIERES[p.jeu.instrument].famille / 'tenues.json').read_bytes())
    if p.jeu.instrument in rue.DE_LA_RUE:   # la rue se déclare à part : elle compte seulement pour ceux qui y jouent
        h.update((Path(__file__).parent / 'moteur' / 'rue.py').read_bytes())
    if (p.salle or m.salle) in rue.LIEUX:
        h.update(repr(rue.LIEUX[p.salle or m.salle]).encode())
    h.update(repr((AVANT, TRAINE)).encode())
    h.update(repr((m.nom, p.nom, m.duree, p.salle or m.salle, p.place, p.envoi, p.sec, p.largeur, p.gain, p.egal, p.jeu, p.notes())).encode())
    return h.hexdigest()


def _rendre_pupitre(p: Pupitre) -> np.ndarray:
    m = p.morceau
    longueur = m.duree + AVANT + TRAINE
    notes = p.notes()
    for n in notes:
        n.debut += AVANT
    maniere = MANIERES.get(p.jeu.instrument)
    x = (articuler if isinstance(maniere, Articulee) else chanter if maniere else jouer)(notes, p.jeu, longueur, f'{m.nom}/{p.nom}')
    if p.egal:
        x = filtrer(x, *[filtre(g, f, q, gain) for g, f, q, gain in p.egal])
    y = x if p.salle == SEC else placer(x, p.salle or m.salle, p.place, p.envoi, p.sec, p.largeur)
    return (y[:int(longueur * SR)] * float(db(p.gain))).astype(np.float32)


def _tache(args) -> str:
    p, dossier, rang = args
    reserve = _reserve()
    if reserve:
        famille = hashlib.sha256(f'{p.morceau.nom}/{p.nom}'.encode()).hexdigest()[:16]
        reserve.mkdir(parents=True, exist_ok=True)
        garde = reserve / f'{famille}-{empreinte(p)[:32]}.npy'
        if not garde.exists():
            provisoire = garde.with_name(f'{garde.stem}.{os.getpid()}.tmp.npy')
            np.save(provisoire, _rendre_pupitre(p))
            provisoire.replace(garde)
            for ancien in reserve.glob(f'{famille}-*.npy'):  # les versions d'avant s'en vont, sauf si un autre rendu peut encore les lire
                if ancien != garde and ancien.stat().st_mtime < time.time() - 1800:
                    ancien.unlink(missing_ok=True)
        return str(garde)
    chemin = os.path.join(dossier, f'{rang}.npy')
    np.save(chemin, _rendre_pupitre(p))
    return chemin


def _voix(m: Morceau, y: np.ndarray) -> np.ndarray:
    """Coupe ou referme une piste : une boucle reprend sa traîne au début, un morceau droit s'éteint."""
    n, a = int(round(m.duree * SR)), int(AVANT * SR)
    y = np.asarray(y, np.float64)
    if m.boucle:
        z = y[a:a + n].copy()
        traine = y[a + n:]
        while len(traine):  # une traîne plus longue que la boucle fait plusieurs tours
            k = min(len(traine), n)
            z[:k] += traine[:k]
            traine = traine[k:]
        z[-a:] += y[:a]
        return z
    y = y.copy()
    fin = int(1.5 * SR)
    y[-fin:] *= fondu(fin)[::-1][:, None]
    return y


def pistes(m: Morceau, processus: int | None = None, seulement: set[str] | None = None) -> dict[str, np.ndarray]:
    """Rend chaque pupitre à part, salle comprise, à la longueur exacte du morceau."""
    fautes = m.fautes()
    if fautes:
        raise ValueError(f'{m.nom} : ' + ' ; '.join(fautes[:6]))
    pupitres = [p for p in m.pupitres if p.evenements and (seulement is None or p.nom in seulement)]
    processus = processus or min(4, os.cpu_count() or 1)
    sortie: dict[str, np.ndarray] = {}
    with tempfile.TemporaryDirectory(prefix='aelyra-') as dossier:
        # Les pupitres les plus chargés d'abord : les processus finissent ensemble.
        ordre = sorted(range(len(pupitres)), key=lambda i: -sum(e.duree + 2 for e in pupitres[i].evenements) * pupitres[i].jeu.effectif)
        taches = [(pupitres[i], dossier, i) for i in ordre]
        if processus == 1:
            chemins = list(map(_tache, taches))
        else:
            # Sous Windows, « fork » n'existe pas : chaque processus relit alors le moteur, un peu plus lentement.
            facon = 'fork' if 'fork' in multiprocessing.get_all_start_methods() else 'spawn'
            with ProcessPoolExecutor(processus, mp_context=multiprocessing.get_context(facon)) as bassin:
                chemins = list(bassin.map(_tache, taches))
        for (p, _, _), chemin in zip(taches, chemins):
            sortie[p.nom] = soigner(m, p, _voix(m, np.load(chemin)).astype(np.float32), 0.0 if m.boucle else AVANT)
    return {p.nom: sortie[p.nom] for p in pupitres}


def additionner(m: Morceau, rendues: dict[str, np.ndarray], gains: dict[str, float] | None = None) -> dict[str, np.ndarray]:
    """Additionne les pupitres en couches : les mêmes que celles que le jeu fait entrer et sortir."""
    couches: dict[str, np.ndarray] = {}
    for p in m.pupitres:
        if p.nom in rendues:
            y = rendues[p.nom].astype(np.float64) * float(db((gains or {}).get(p.nom, 0.0)))
            couches[p.couche] = couches[p.couche] + y if p.couche in couches else y
    return couches


def regler(m: Morceau, rendues: dict[str, np.ndarray]) -> tuple[dict[str, float], dict[str, float]]:
    """Cherche les niveaux qui donnent à chaque pupitre la place de son rôle. Rend (gains, audibilité obtenue)."""
    from .moteur.equilibre import audibilite, energies, equilibrer
    en = {k: energies(v) for k, v in rendues.items()}
    gains = equilibrer(en, {p.nom: p.role for p in m.pupitres if p.role is not None and p.nom in en})
    return gains, audibilite(en, gains)


def rendre(m: Morceau, processus: int | None = None, gains: dict[str, float] | None = None) -> dict[str, np.ndarray]:
    return additionner(m, pistes(m, processus), gains)


def melanger(couches: dict[str, np.ndarray], niveaux: dict[str, float] | None = None) -> np.ndarray:
    total = None
    for nom, y in couches.items():
        g = float(db((niveaux or {}).get(nom, 0.0)))
        total = y * g if total is None else total + y * g
    return total


def ecrire(chemin: str | Path, x: np.ndarray, bits: int = 24) -> None:
    """Écrit un WAV ou un FLAC à 48 kHz, avec un bruit de dispersion triangulaire en 16 bits."""
    import soundfile as sf
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    y = np.asarray(x, np.float64)
    if bits == 16:
        rng = np.random.default_rng(1)
        y = y + (rng.random(y.shape) - rng.random(y.shape)) / 32768
    sf.write(str(chemin), np.clip(y, -1, 1 - 2 ** -(bits - 1)), SR, subtype=f'PCM_{bits}')


__all__ = ['rendre', 'melanger', 'ecrire', 'compresser']
