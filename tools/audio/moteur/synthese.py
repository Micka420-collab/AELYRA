"""Les instruments propres à AELYRA, calculés de toutes pièces.

- le filament : une corde pincée dont la résonance s'allume après l'attaque ;
- la cloche sans tierce : depuis la disparition de Halmyre, aucune cloche du monde ne sonne sa tierce ;
- le verre frotté, le souffle du titan, le coup sous l'eau, le chœur, la peau, le métal frotté.

Chaque fonction rend un son stéréo (n, 2) à 48 kHz et reçoit son propre hasard : même demande, même son.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import sosfilt

from .base import SR, bruit_lent, courbe, db, filtre, fondu, frequence, njit, passe_bas_variable


def _stereo(g: np.ndarray, d: np.ndarray) -> np.ndarray:
    return np.stack([g, d], 1)


# -- Corde pincée -----------------------------------------------------------------------------

@njit(cache=True, nogil=True)
def _corde(excitation, n, longueur, ap, perte, b):
    """Guide d'onde : une ligne à retard, un passe-tout pour la fraction, un passe-bas pour les pertes."""
    ligne = np.zeros(longueur)
    y = np.zeros(n)
    p = 0
    x1 = 0.0
    y1 = 0.0
    f = 0.0
    m = len(excitation)
    for i in range(n):
        s = ligne[p]
        z = ap * s + x1 - ap * y1   # passe-tout du premier ordre
        x1 = s
        y1 = z
        f = (1.0 - b) * z + b * f
        v = perte * f
        if i < m:
            v += excitation[i]
        ligne[p] = v
        y[i] = v
        p += 1
        if p == longueur:
            p = 0
    return y


def corde(hauteur: float, duree: float, nuance: float, rng: np.random.Generator, *, tenue: float = 3.0,
          position: float = 0.18, douceur: float = 0.35, centiemes: float = 0.0) -> np.ndarray:
    """Une corde idéale, pincée à `position` de sa longueur. `douceur` va de l'ongle (0) à la pulpe (1)."""
    f = float(frequence(hauteur + centiemes / 100))
    n = int(duree * SR)
    periode = SR / f
    b = float(np.clip(0.10 + 0.42 * douceur + 0.10 * (1 - nuance) - 0.10 * (hauteur - 60) / 36, 0.03, 0.7))
    w = 2 * np.pi * f / SR
    retard_filtre = float(np.arctan2(b * np.sin(w), 1 - b * np.cos(w)) / w)
    reste = periode - retard_filtre
    longueur = int(np.floor(reste - 0.3))
    if longueur < 2:
        return np.zeros(n)
    frac = reste - longueur
    ap = float(np.sin((1 - frac) * w / 2) / np.sin((1 + frac) * w / 2))
    # La perte compense aussi l'atténuation du filtre au fondamental.
    gain_filtre = (1 - b) / np.sqrt(1 - 2 * b * np.cos(w) + b * b)
    perte = min(0.99995, 10 ** (-3 * periode / SR / tenue) / gain_filtre)
    m = max(8, int(periode))
    e = rng.standard_normal(m * 2)
    e = sosfilt(filtre('bas', 900 + 9000 * nuance * (1 - 0.7 * douceur)), e)[m:] * np.hanning(m) ** 0.5
    k = max(1, int(position * periode))
    peigne = np.concatenate([e, np.zeros(k)]) - np.concatenate([np.zeros(k), e])
    peigne -= peigne.mean()
    return _corde(peigne / np.sqrt((peigne ** 2).mean()), n, longueur, ap, perte, b)


def _corps(x: np.ndarray, rng: np.random.Generator, bas: float = 95, haut: float = 3600, modes: int = 34) -> np.ndarray:
    """Résonances d'une caisse : une quarantaine de modes brefs."""
    f = np.geomspace(bas, haut, modes) * np.exp(rng.normal(0, 0.05, modes))
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    ir = np.zeros(n)
    for fk in f:
        ir += np.sin(2 * np.pi * fk * t + rng.uniform(0, 6.28)) * np.exp(-t / (0.010 + 1.6 / fk)) * rng.uniform(0.4, 1) / modes ** 0.5
    from scipy.signal import oaconvolve
    return oaconvolve(x, ir)[:len(x)] * 0.09


def filament(hauteur: float, duree: float, nuance: float, rng: np.random.Generator, *, halo: float = 1.0,
             douceur: float = 0.45) -> np.ndarray:
    """L'instrument d'AELYRA : on pince, et la lumière vient ensuite."""
    tenue = float(np.clip(5.2 - (hauteur - 50) * 0.055, 1.2, 6.0))
    total = max(duree + 1.2, min(tenue * 1.1, duree + 3.5))
    n = int(total * SR)
    t = np.arange(n) / SR
    # La corde est au centre, avec son battement ; l'image large vient seulement de la lumière qui suit.
    a = corde(hauteur, total, nuance, rng, tenue=tenue, douceur=douceur)
    c = corde(hauteur, total, nuance, rng, tenue=tenue * 0.45, position=0.31, douceur=douceur * 0.6, centiemes=1.9)
    s = a + 0.5 * c
    s = s + 0.9 * _corps(s, rng)
    d = corde(hauteur, total, nuance, rng, tenue=tenue * 0.7, position=0.12, douceur=douceur, centiemes=-1.4)
    y = _stereo(s + 0.22 * d, s - 0.22 * d) * 0.12
    f = float(frequence(hauteur))
    lumiere = np.zeros((n, 2))
    for rang, poids in ((1, 0.9), (2, 1.0), (3, 0.8), (4, 0.55), (6, 0.42), (8, 0.26), (9, 0.16), (12, 0.10)):
        fr = f * rang * 2 ** (rng.normal(0, 1.5) / 1200)
        if fr > 9000:
            continue
        monte = 0.16 + 0.42 * rng.random() + 0.05 * rang
        env = (1 - np.exp(-t / monte)) * np.exp(-t / (tenue * (0.62 - 0.03 * rang)))
        for c in (0, 1):
            d = fr * 2 ** ((c - 0.5) * rng.uniform(1, 4) / 1200)
            scint = 1 + 0.35 * bruit_lent(n, 0.35 + 0.3 * rng.random(), rng)
            lumiere[:, c] += poids * env * scint * np.sin(2 * np.pi * d * t + rng.uniform(0, 6.28))
    y += lumiere * 0.020 * halo
    y *= float(db(-20 * (1 - nuance)))
    fin = int(min(1.5, total * 0.35) * SR)
    y[-fin:] *= fondu(fin)[::-1][:, None]
    y[:32] *= fondu(32)[:, None]
    return y


# -- Cloches ----------------------------------------------------------------------------------

# Rapports au son de frappe. Une cloche d'Occident porte une tierce mineure (1,2). Celles d'AELYRA portent
# une quarte à sa place : personne n'a remplacé la tierce depuis huit cents ans.
SANS_TIERCE = ((0.5, 0.75, 1.00), (1.0, 1.0, 0.62), (1.335, 0.62, 0.45), (1.5, 0.42, 0.36), (2.0, 0.95, 0.30),
               (2.67, 0.42, 0.17), (3.0, 0.40, 0.15), (4.05, 0.36, 0.10), (5.3, 0.22, 0.07), (6.7, 0.14, 0.05), (8.2, 0.09, 0.035))
TIERCE_RENDUE = tuple((1.25 if r == 1.335 else r, a, d) for r, a, d in SANS_TIERCE)


def cloche(hauteur: float, duree: float, nuance: float, rng: np.random.Generator, *, tierce: bool = False,
           tenue: float = 9.0, rouille: float = 0.0) -> np.ndarray:
    """Cloche modale. `tierce=True` après la semaine 43 seulement. `rouille` étouffe et trouble."""
    f = float(frequence(hauteur))
    # Le bourdon s'éteint en `tenue` secondes (-60 dB) : on garde le son jusque-là, sans jamais le couper net.
    n = int(max(duree, tenue * 1.05) * SR)
    t = np.arange(n) / SR
    y = np.zeros((n, 2))
    for r, a, d in (TIERCE_RENDUE if tierce else SANS_TIERCE):
        fr = f * r * (1 + rouille * rng.normal(0, 0.006))
        if fr > 15000:
            continue
        td = tenue * d * (1 - 0.55 * rouille) * (220 / max(f, 60)) ** 0.18
        niveau = a * nuance ** (0.12 * r)
        for c in (0, 1):  # chaque mode est double : la cloche bat
            for j in (-1, 1):
                fd = fr * (1 + j * (0.0004 + 0.0007 * rng.random()))
                y[:, c] += 0.5 * niveau * np.exp(-t * 6.9078 / td) * np.sin(2 * np.pi * fd * t + rng.uniform(0, 6.28))
    frappe = rng.standard_normal((min(n, int(0.05 * SR)), 2))
    frappe = sosfilt(np.vstack([filtre('haut', f * 4), filtre('bas', min(14000, f * 22))]), frappe, axis=0)
    frappe *= np.exp(-np.arange(len(frappe)) / SR / 0.007)[:, None]
    y[:len(frappe)] += frappe * 0.30 * nuance * (1 - 0.6 * rouille)
    y[:48] *= fondu(48)[:, None]
    if rouille:
        y = sosfilt(filtre('bas', 6500 - 4300 * rouille), y, axis=0)
    fin = min(n // 3, int(1.2 * SR))
    y[-fin:] *= fondu(fin)[::-1][:, None]
    return y * 0.16 * float(db(-18 * (1 - nuance)))


# -- Sons tenus -------------------------------------------------------------------------------

def verre(hauteur: float, duree: float, nuance: float, rng: np.random.Generator, *, attaque: float = 0.5) -> np.ndarray:
    """Verre frotté : presque une sinusoïde, qui bat lentement."""
    f = float(frequence(hauteur))
    rel = 0.9
    n = int((duree + rel) * SR)
    t = np.arange(n) / SR
    env = np.minimum(1, t / max(attaque, 1e-3)) ** 1.5 * np.where(t > duree, np.exp(-(t - duree) / 0.28), 1.0)
    y = np.zeros((n, 2))
    for r, a in ((1, 1.0), (2.003, 0.16), (3.01, 0.07), (4.9, 0.025)):
        if f * r > 14000:
            continue
        for c in (0, 1):
            derive = 2 ** (1.6 * bruit_lent(n, 0.9, rng) / 1200)
            ph = 2 * np.pi * np.cumsum(f * r * derive * (1 + (c - 0.5) * 0.0005)) / SR
            y[:, c] += a * np.sin(ph + rng.uniform(0, 6.28)) * (1 + 0.22 * bruit_lent(n, 0.24, rng))
    frott = sosfilt(np.vstack([filtre('bande', f, 14), filtre('bande', f * 2, 9)]), rng.standard_normal((n, 2)), axis=0)
    y += frott * 1.5
    fin = int(0.2 * SR)
    y *= env[:, None]
    y[-fin:] *= fondu(fin)[::-1][:, None]
    return y * 0.11 * float(db(-20 * (1 - nuance)))


# Formants (fréquence Hz, niveau dB, largeur Hz) de voix chantées, valeurs usuelles de la littérature.
VOYELLES = {
    'grave': {'a': ((600, 0, 60), (1040, -7, 70), (2250, -9, 110), (2450, -9, 120), (2750, -20, 130)),
              'o': ((400, 0, 40), (750, -11, 80), (2400, -21, 100), (2600, -20, 120), (2900, -40, 120)),
              'ou': ((350, 0, 40), (600, -20, 80), (2400, -32, 100), (2675, -28, 120), (2950, -36, 120)),
              'e': ((400, 0, 40), (1620, -12, 80), (2400, -9, 100), (2800, -12, 120), (3100, -18, 120))},
    'aigu': {'a': ((800, 0, 80), (1150, -6, 90), (2900, -32, 120), (3900, -20, 130), (4950, -50, 140)),
             'o': ((450, 0, 70), (800, -11, 80), (2830, -22, 100), (3800, -22, 130), (4950, -50, 135)),
             'ou': ((325, 0, 50), (700, -16, 60), (2700, -35, 170), (3800, -40, 180), (4950, -60, 200)),
             'e': ((350, 0, 60), (2000, -20, 100), (2800, -15, 120), (3600, -40, 150), (4950, -56, 200))},
}


@njit(cache=True, nogil=True, fastmath=True)
def _chanteur(f, bruit, phase, bas, formants, gains, melange):
    """Un chanteur : onde glottique à bande limitée, adoucie, puis filtrée par les formants d'une bouche.

    `formants` a la forme (voyelles, résonances, 5) ; `melange` va de la première voyelle à la seconde.
    """
    n = len(f)
    voyelles, res, _ = formants.shape
    y = np.zeros(n)
    z = np.zeros((voyelles, res, 2))
    b1 = b2 = 0.0
    for i in range(n):
        pas = f[i] / SR
        phase += pas
        if phase >= 1.0:
            phase -= 1.0
        v = 2.0 * phase - 1.0
        if phase < pas:
            u = phase / pas
            v -= 2.0 * u - u * u - 1.0
        elif phase > 1.0 - pas:
            u = (phase - 1.0) / pas
            v -= u * u + 2.0 * u + 1.0
        x = bas[0] * v + b1
        b1 = bas[1] * v - bas[3] * x + b2
        b2 = bas[2] * v - bas[4] * x
        x += bruit[i]
        s = 0.0
        for k in range(voyelles):
            p = melange[i] if k else 1.0 - melange[i]
            q = 0.0
            for r in range(res):
                c = formants[k, r]
                o = c[0] * x + z[k, r, 0]
                z[k, r, 0] = c[1] * x - c[3] * o + z[k, r, 1]
                z[k, r, 1] = c[2] * x - c[4] * o
                q += gains[k, r] * o
            s += p * q
        y[i] = s
    return y


def choeur(hauteur: float, duree: float, nuance: float, rng: np.random.Generator, *, voyelle: str = 'a',
           vers: str | None = None, effectif: int = 10, attaque: float = 0.35, relache: float = 0.7,
           souffle: float = 0.5, vibrato: float = 1.0) -> np.ndarray:
    """Un pupitre de voix : chaque chanteur a sa hauteur, son vibrato, sa bouche et son retard."""
    registre = 'grave' if hauteur < 58 else 'aigu'
    f0 = float(frequence(hauteur))
    n = int((duree + relache) * SR)
    t = np.arange(n) / SR
    y = np.zeros((n, 2))
    voyelles = [VOYELLES[registre][v] for v in ((voyelle, vers) if vers else (voyelle,))]
    gains = np.array([[float(db(ga)) for _, ga, _ in v] for v in voyelles])
    melange = np.clip(t / max(duree, 0.1), 0, 1) if vers else np.zeros(n)
    bas = filtre('bas', 500 + 2600 * nuance, 0.6)[0][[0, 1, 2, 4, 5]]
    tenu = np.where(t > duree, np.exp(-(t - duree) / (relache * 0.28)), 1.0)
    attaque_vibrato = np.clip((t - 0.5) / 0.9, 0, 1)
    glisse = np.exp(-t / 0.07)
    for _ in range(effectif):
        retard = rng.uniform(0, 0.09)
        c = 13 * bruit_lent(n, 0.55, rng) + rng.normal(0, 7)
        vib = 22 * vibrato * attaque_vibrato * np.sin(2 * np.pi * rng.uniform(4.7, 5.9) * t + rng.uniform(0, 6.28))
        f = f0 * np.exp((c + vib - 55 * rng.random() * glisse) * (np.log(2) / 1200))
        taille = np.exp(rng.normal(0, 0.045))
        # Un chanteur aigu ouvre la bouche : le premier formant suit la note.
        formants = np.array([[filtre('bande', max(ff * taille, f0), max(ff * taille, f0) / (bw * 1.35))[0][[0, 1, 2, 4, 5]]
                              for ff, _, bw in v] for v in voyelles])
        m = _chanteur(f, souffle * 0.10 * rng.standard_normal(n), rng.random(), bas, formants, gains, melange)
        a = np.clip((t - retard) / (attaque * rng.uniform(0.8, 1.3)), 0, 1)
        m *= a * a * (3 - 2 * a) * tenu * (1 + 0.10 * bruit_lent(n, 0.8, rng))
        pan = rng.uniform(0.12, 0.88) * np.pi / 2
        y[:, 0] += m * np.cos(pan)
        y[:, 1] += m * np.sin(pan)
    fin = int(0.1 * SR)
    y[-fin:] *= fondu(fin)[::-1][:, None]
    return y / effectif ** 0.5 * 0.9 * float(db(-20 * (1 - nuance)))


def souffle_titan(hauteur: float, duree: float, nuance: float, rng: np.random.Generator, *, cycles: int = 1,
                  arrete: bool = False) -> np.ndarray:
    """La respiration d'un Primordial : on inspire clair, on expire sombre, et la terre bourdonne dessous."""
    n = int(duree * SR)
    t = np.arange(n) / SR
    u = (t / duree * cycles) % 1.0
    inspire = np.sin(np.pi * np.clip(u / 0.40, 0, 1)) ** 1.4
    expire = np.sin(np.pi * np.clip((u - 0.46) / 0.51, 0, 1) ** 0.62) ** 1.3
    y = np.zeros((n, 2))
    for c in (0, 1):
        b = rng.standard_normal(n)
        for env, centres, gains in ((inspire, (190, 420, 1150), (0.5, 0.42, 0.17)), (expire, (95, 210, 520), (0.95, 0.55, 0.16))):
            for f, g in zip(centres, gains):
                z = sosfilt(np.vstack([filtre('bande', f * rng.uniform(0.96, 1.04), 1.1), filtre('bas', f * 2.2)]), b)
                y[:, c] += z * env * g * (1 + 0.25 * bruit_lent(n, 0.3, rng))
    if not arrete:
        f = float(frequence(hauteur))
        for r, a in ((1, 1.0), (2, 0.55), (3, 0.20), (4, 0.07)):
            for c in (0, 1):
                y[:, c] += 0.10 * a * (0.55 + 0.45 * expire) * np.sin(2 * np.pi * f * r * (1 + (c - 0.5) * 0.0016) * t + rng.uniform(0, 6.28)) \
                    * (1 + 0.2 * bruit_lent(n, 1.3, rng))
    bord = min(n // 3, int(0.8 * SR))   # le bourdon naît et s'éteint, il ne s'allume pas
    y[:bord] *= fondu(bord)[:, None]
    y[-bord:] *= fondu(bord)[::-1][:, None]
    return y * 0.9 * float(db(-20 * (1 - nuance)))


# -- Chocs ------------------------------------------------------------------------------------

MEMBRANE = (1.0, 1.594, 2.136, 2.296, 2.653, 2.918, 3.156, 3.501, 3.600, 4.06)


def peau(hauteur: float, duree: float, nuance: float, rng: np.random.Generator, *, tenue: float = 0.9,
         claque: float = 0.5, chute: float = 0.10) -> np.ndarray:
    """Grand tambour : les modes d'une membrane, une hauteur qui retombe, la baguette."""
    f = float(frequence(hauteur))
    n = int(max(tenue * 2.2, 0.4) * SR)
    t = np.arange(n) / SR
    glisse = 1 + chute * nuance * np.exp(-t / 0.045)
    ph = 2 * np.pi * np.cumsum(f * glisse) / SR
    y = np.zeros((n, 2))
    for i, r in enumerate(MEMBRANE):
        a = (1.0 if i == 0 else 0.62 / (1 + 0.55 * i)) * nuance ** (0.10 * i)
        td = tenue / (1 + 0.75 * i)
        for c in (0, 1):
            y[:, c] += a * np.exp(-t * 4.2 / td) * np.sin(ph * r * (1 + rng.normal(0, 0.0015)) + rng.uniform(-0.4, 0.4))
    b = rng.standard_normal((n, 2))
    corps = sosfilt(np.vstack([filtre('bas', 500 + 2400 * nuance), filtre('haut', 70)]), b, axis=0) * np.exp(-t / 0.035)[:, None]
    coup = sosfilt(np.vstack([filtre('bande', 2600, 0.6)]), b, axis=0) * np.exp(-t / 0.006)[:, None]
    y += corps * 0.42 * claque + coup * 1.2 * claque * nuance
    y[:24] *= fondu(24)[:, None]
    fin = int(0.08 * SR)
    y[-fin:] *= fondu(fin)[::-1][:, None]
    return y * 0.55 * float(db(-24 * (1 - nuance)))


def coup_sous_l_eau(hauteur: float, duree: float, nuance: float, rng: np.random.Generator, *, profondeur: float = 0.6) -> np.ndarray:
    """Halmyre frappe : un choc de coque, vieux et lointain, avec la rouille qui répond."""
    f = float(frequence(hauteur))
    n = int(max(duree, 3.2) * SR)
    t = np.arange(n) / SR
    y = np.zeros((n, 2))
    ph = 2 * np.pi * np.cumsum(f * (1 + 0.16 * np.exp(-t / 0.06))) / SR
    for i, r in enumerate((1.0, 1.51, 2.32, 2.97, 4.1, 5.43)):
        for c in (0, 1):
            y[:, c] += (0.9 ** i) / (1 + 0.8 * i) * np.exp(-t / (0.62 / (1 + 0.42 * i))) * np.sin(ph * r * (1 + rng.normal(0, 0.003)) + rng.uniform(-0.3, 0.3))
    choc = sosfilt(filtre('bas', 420), rng.standard_normal((n, 2)), axis=0) * np.exp(-t / 0.045)[:, None]
    y += choc * 1.6
    for _ in range(7):  # tôles qui répondent
        fr = rng.uniform(210, 940)
        d = rng.uniform(0.04, 0.22)
        e = np.where(t > d, np.exp(-(t - d) / rng.uniform(0.25, 0.8)), 0) * (1 - np.exp(-np.maximum(t - d, 0) / 0.02))
        pan = rng.random()
        s = np.sin(2 * np.pi * fr * t * (1 + 0.004 * np.sin(2 * np.pi * rng.uniform(2, 5) * t))) * e * rng.uniform(0.02, 0.06)
        y += s[:, None] * np.array([1 - pan, pan]) * 2
    y = sosfilt(filtre('bas', 2600 - 2100 * profondeur), y, axis=0)
    y[:24] *= fondu(24)[:, None]
    fin = int(0.3 * SR)
    y[-fin:] *= fondu(fin)[::-1][:, None]
    return y * 0.5 * float(db(-20 * (1 - nuance)))


def fer(hauteur: float, duree: float, nuance: float, rng: np.random.Generator, *, tenue: float = 0.42, masse: float = 1.0) -> np.ndarray:
    """Du fer lourd : enclume, chaîne, tuyau. Un choc grave et court, qui pèse, sans le « ting » clair d'un triangle."""
    f = float(frequence(hauteur))
    n = int((tenue * 3.2 + 0.25) * SR)
    t = np.arange(n) / SR
    y = np.zeros((n, 2))
    for i, r in enumerate((1.0, 1.47, 2.09, 2.76, 3.41, 4.23, 5.40, 6.71)):
        fr = f * r * (1 + rng.normal(0, 0.012))
        if fr > 4600:
            break
        a, td, pan = 0.88 ** i / (1 + 0.30 * i), tenue / (1 + 0.60 * i), rng.uniform(0.3, 0.7) * np.pi / 2
        bat = np.sin(2 * np.pi * fr * t + rng.uniform(0, 6.28)) + 0.7 * np.sin(2 * np.pi * fr * (1 + rng.uniform(0.002, 0.007)) * t + rng.uniform(0, 6.28))
        y += (a * bat * np.exp(-t * 2.6 / td))[:, None] * np.array([np.cos(pan), np.sin(pan)])
    # Le billot sous l'enclume : c'est lui qui donne le poids.
    y += (masse * 2.2 * np.sin(2 * np.pi * np.cumsum(58 + 46 * np.exp(-t / 0.03)) / SR) * np.exp(-t / 0.085))[:, None]
    b = rng.standard_normal((n, 2))
    y += sosfilt(np.vstack([filtre('haut', 350), filtre('bas', 1500 + 2600 * nuance)]), b, axis=0) * np.exp(-t / 0.010)[:, None] * (0.8 + 0.8 * nuance)
    y[:24] *= fondu(24)[:, None]
    fin = int(0.1 * SR)
    y[-fin:] *= fondu(fin)[::-1][:, None]
    return y * 0.4 * float(db(-22 * (1 - nuance)))


def metal_frotte(hauteur: float, duree: float, nuance: float, rng: np.random.Generator, *, rudesse: float = 0.5) -> np.ndarray:
    """Plaque frottée à l'archet : tension sans mélodie."""
    f = float(frequence(hauteur))
    n = int((duree + 0.8) * SR)
    t = np.arange(n) / SR
    env = np.sin(np.pi * np.clip(t / (duree + 0.8), 0, 1)) ** 1.2
    y = np.zeros((n, 2))
    for r in (1.0, 1.41, 1.93, 2.62, 3.37, 4.55, 5.9):
        fr = f * r * (1 + rng.normal(0, 0.01))
        if fr > 12000:
            continue
        for c in (0, 1):
            mod = 1 + 0.7 * bruit_lent(n, 0.30, rng)
            y[:, c] += np.sin(2 * np.pi * fr * t * (1 + (c - 0.5) * 0.001) + 0.6 * rudesse * np.sin(2 * np.pi * rng.uniform(17, 31) * t)) * mod / r ** 0.8
    return y * env[:, None] * 0.05 * float(db(-20 * (1 - nuance)))


# Instruments calculés, appelés comme les autres : (fonction, réglages, s'éteint de lui-même, écart en dB du plus doux au plus fort)
CALCULES = {
    'filament': (filament, {}, True, 22),
    'filament_clair': (filament, {'halo': 1.7, 'douceur': 0.25}, True, 22),
    'cloche': (cloche, {}, True, 20),
    'cloche_rouillee': (cloche, {'rouille': 0.7, 'tenue': 6.0}, True, 20),
    'cloche_entiere': (cloche, {'tierce': True}, True, 20),
    'verre': (verre, {}, False, 22),
    'voix_a': (choeur, {'voyelle': 'a'}, False, 22),
    'voix_o': (choeur, {'voyelle': 'o'}, False, 22),
    'voix_ou': (choeur, {'voyelle': 'ou', 'souffle': 0.8}, False, 22),
    'voix_ou_a': (choeur, {'voyelle': 'ou', 'vers': 'a'}, False, 22),
    'voix_seule': (choeur, {'voyelle': 'ou', 'vers': 'a', 'effectif': 1, 'attaque': 0.16, 'relache': 0.35, 'souffle': 0.7, 'vibrato': 1.3}, False, 22),
    'souffle': (souffle_titan, {}, False, 22),
    'souffle_arrete': (souffle_titan, {'arrete': True}, False, 22),
    'peau': (peau, {}, True, 26),
    'grande_peau': (peau, {'tenue': 1.7, 'claque': 0.35, 'chute': 0.14}, True, 26),
    'petite_peau': (peau, {'tenue': 0.35, 'claque': 0.7}, True, 26),
    'coup': (coup_sous_l_eau, {}, True, 22),
    'metal': (metal_frotte, {}, False, 22),
    'fer': (fer, {}, True, 24),
}
