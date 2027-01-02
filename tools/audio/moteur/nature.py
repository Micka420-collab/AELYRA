"""La matière des lieux : vent, feuilles, eau, feu, bois, foule, bêtes. Tout est calculé, rien n'est enregistré.

Chaque fonction rend un son stéréo (n, 2) à 48 kHz, à niveau comparable (une valeur efficace proche de 0,1 pour un
lit continu). Les sons qui ont une hauteur prennent les notes du monde : une ambiance ne jure jamais avec la musique.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import sosfilt

from .base import SR, bruit_lent, db, filtre, fondu, frequence, njit
from .mesure import ponderation_k

CIBLE = 0.10


def _norme(x: np.ndarray, cible: float = CIBLE) -> np.ndarray:
    k = sosfilt(ponderation_k(), x, axis=0)
    return x * (cible / (np.sqrt((k ** 2).mean()) + 1e-9))


def _norme_crete(x: np.ndarray, bloc: float = 0.1, cible: float = CIBLE) -> np.ndarray:
    """Pour un son bref : même niveau sur son passage le plus fort."""
    k = (sosfilt(ponderation_k(), x, axis=0) ** 2).mean(1)
    n = min(len(k), int(bloc * SR))
    c = np.concatenate([[0.0], np.cumsum(k)])
    return x * (cible / (np.sqrt((c[n:] - c[:-n]).max() / n) + 1e-9))


def _bruit(n: int, rng: np.random.Generator, commun: float = 0.0) -> np.ndarray:
    """Bruit blanc stéréo, dont une part est commune aux deux oreilles."""
    x = rng.standard_normal((n, 2))
    if commun:
        x = (1 - commun) ** 0.5 * x + commun ** 0.5 * rng.standard_normal((n, 1))
    return x


def _bande(x: np.ndarray, bas: float | None, haut: float | None, ordre: int = 1) -> np.ndarray:
    c = ([filtre('haut', bas)] if bas else []) + ([filtre('bas', haut)] if haut else [])
    return sosfilt(np.vstack(c * ordre), x, axis=0)


def boucler(x: np.ndarray, fondu_s: float = 4.0) -> np.ndarray:
    """Referme un bruit sur lui-même : la fin fond dans le début, à puissance constante."""
    w = int(fondu_s * SR)
    n = len(x) - w
    y = x[:n].copy()
    a = np.sin(np.linspace(0, np.pi / 2, w))[:, None]
    y[:w] = x[:w] * a + x[n:] * np.cos(np.linspace(0, np.pi / 2, w))[:, None]
    return y


def rafales(n: int, rng: np.random.Generator, lenteur: float = 7.0, contraste: float = 1.0) -> np.ndarray:
    """Force du vent entre 0 et 1 : une houle lente, des risées, un frémissement."""
    a = 1.1 * bruit_lent(n, lenteur, rng) + 0.55 * bruit_lent(n, lenteur * 0.31, rng) + 0.22 * bruit_lent(n, lenteur * 0.07, rng)
    return 0.5 + 0.5 * np.tanh(contraste * a)


# -- Air --------------------------------------------------------------------------------------

@njit(cache=True, nogil=True, fastmath=True)
def _resonateur(x, f, q):
    """Filtre à variable d'état dont la fréquence suit un tableau."""
    y = np.empty(len(x))
    a = 0.0
    b = 0.0
    g = 0.0
    k = 1.0 / q
    for i in range(len(x)):
        if i % 16 == 0:
            g = np.tan(np.pi * min(f[i], 20000.0) / SR)
        v = (x[i] - (k + g) * a - b) / (1.0 + g * (g + k))
        u = g * v
        bande = u + a
        a = bande + u
        u = g * bande
        c = u + b
        b = c + u
        y[i] = bande * k
    return y


def vent(n: int, rng: np.random.Generator, *, force: np.ndarray | float = 0.5, grave: float = 1.0, aigu: float = 1.0) -> np.ndarray:
    """Vent dans l'espace : plus il souffle, plus son timbre s'ouvre."""
    e = np.broadcast_to(np.asarray(force, np.float64), (n,))
    y = np.zeros((n, 2))
    for k, (bas, haut, g) in enumerate(((35, 110, 1.6 * grave), (110, 260, 1.0 * grave), (260, 600, 0.62), (600, 1400, 0.36 * aigu), (1400, 3600, 0.17 * aigu))):
        z = _bande(_bruit(n, rng, 0.7 if k == 0 else 0.3 if k == 1 else 0.1), bas, haut)
        y += z * (g * e ** (0.7 + 0.45 * k) * (1 + 0.28 * bruit_lent(n, 0.5 - 0.06 * k, rng)))[:, None]
    return _norme(y)


def sifflement(n: int, rng: np.random.Generator, notes: tuple[str | float, ...], *, force: np.ndarray, qualite: float = 34.0) -> np.ndarray:
    """Le vent dans des cordages ou une fissure : des tons étroits qui montent avec lui, sur les notes données."""
    y = np.zeros((n, 2))
    for h in notes:
        f = float(frequence(h))
        e = np.clip(force + 0.25 * bruit_lent(n, 3.0, rng), 0, 1.2)
        s = _resonateur(rng.standard_normal(n), f * (0.988 + 0.024 * e), qualite)
        s += 0.35 * _resonateur(rng.standard_normal(n), f * 2 * (0.988 + 0.024 * e), qualite * 0.7)
        p = rng.uniform(0.15, 0.85) * np.pi / 2
        s *= e ** 2.6
        y += s[:, None] * np.array([np.cos(p), np.sin(p)])
    return _norme(y)


# -- Grains : tout ce qui est fait de mille petits chocs --------------------------------------

@njit(cache=True, nogil=True)
def _semer(sortie, instants, lequel, gauche, droite, noyaux, longueurs):
    n = len(sortie)
    for i in range(len(instants)):
        k = lequel[i]
        a = instants[i]
        for j in range(min(longueurs[k], n - a)):
            v = noyaux[k, j]
            sortie[a + j, 0] += v * gauche[i]
            sortie[a + j, 1] += v * droite[i]


def semer(n: int, rng: np.random.Generator, densite: np.ndarray | float, noyaux: list[np.ndarray], *, contraste: float = 0.8,
          ouverture: float = 0.9) -> np.ndarray:
    """Sème des grains au hasard, selon une densité par seconde qui peut varier."""
    if np.isscalar(densite):
        total, cumul = float(densite) * n / SR, None
    else:
        pas = densite[::64]
        cumul = np.cumsum(pas)
        total = float(cumul[-1]) * 64 / SR
    m = int(rng.poisson(total))
    y = np.zeros((n, 2))
    if not m:
        return y
    if cumul is None:
        t = rng.integers(0, n, m)
    else:
        t = np.minimum((np.interp(rng.random(m) * cumul[-1], cumul, np.arange(len(cumul))) * 64 + rng.integers(0, 64, m)).astype(int), n - 1)
    longueurs = np.array([len(k) for k in noyaux])
    table = np.zeros((len(noyaux), int(longueurs.max())))
    for i, k in enumerate(noyaux):
        table[i, :len(k)] = k
    a = np.exp(rng.normal(0, contraste, m))
    p = (0.5 + ouverture * (rng.random(m) - 0.5)) * np.pi / 2
    _semer(y, t.astype(np.int64), rng.integers(0, len(noyaux), m), a * np.cos(p), a * np.sin(p), table, longueurs)
    return y


def _noyaux_froissement(rng: np.random.Generator, bas: float, haut: float, duree: tuple[float, float], nombre: int = 40) -> list[np.ndarray]:
    """Grains de feuille : un souffle très bref, coloré, qui s'éteint vite."""
    sortie = []
    for _ in range(nombre):
        d = np.exp(rng.uniform(np.log(duree[0]), np.log(duree[1])))
        n = int(d * 6 * SR)
        t = np.arange(n) / SR
        f = np.exp(rng.uniform(np.log(bas), np.log(haut)))
        x = sosfilt(np.vstack([filtre('bande', f, rng.uniform(0.6, 2.2)), filtre('haut', bas * 0.5)]), rng.standard_normal(n + 64))[64:]
        x *= np.minimum(1, t / (d * 0.25)) * np.exp(-t / d)
        x[-32:] *= fondu(32)[::-1]
        sortie.append(x / (np.sqrt((x ** 2).sum()) + 1e-9))
    return sortie


def feuillage(n: int, rng: np.random.Generator, *, force: np.ndarray, seches: float = 0.4, densite: float = 420.0) -> np.ndarray:
    """Arbres dans le vent : feuilles souples au fond, feuilles sèches devant, et le corps du houppier."""
    souples = semer(n, rng, densite * (0.12 + 1.5 * force ** 1.6), _noyaux_froissement(rng, 1500, 5200, (0.004, 0.016)), contraste=0.7)
    dures = semer(n, rng, densite * 0.22 * (0.05 + 1.9 * force ** 2.4), _noyaux_froissement(rng, 2600, 9000, (0.0012, 0.006)), contraste=1.0)
    corps = _bande(_bruit(n, rng, 0.15), 420, 2300) * (force ** 1.7 * (1 + 0.4 * bruit_lent(n, 0.23, rng)))[:, None]
    return _norme(_norme(souples) + seches * _norme(dures) + 0.55 * _norme(corps))


def herbes(n: int, rng: np.random.Generator, *, force: np.ndarray) -> np.ndarray:
    """Herbes hautes : un frottement fin, par vagues."""
    y = semer(n, rng, 700 * (0.05 + 1.6 * force ** 2), _noyaux_froissement(rng, 3200, 11000, (0.003, 0.012)), contraste=0.5)
    return _norme(y + 0.02 * _bande(_bruit(n, rng), 3500, 9500) * (force ** 2)[:, None])


def pages(n: int, rng: np.random.Generator, *, force: np.ndarray) -> np.ndarray:
    """Arbres à pages : du papier qui tremble, plus grave et plus lent que des feuilles."""
    y = semer(n, rng, 60 * (0.05 + 2.0 * force ** 2.2), _noyaux_froissement(rng, 700, 3400, (0.008, 0.035)), contraste=0.8)
    battement = semer(n, rng, 9 * force ** 3, [np.concatenate([k * 0.8 ** j for j, k in enumerate(np.array_split(g, 1) * 5)])
                                                for g in _noyaux_froissement(rng, 500, 1800, (0.004, 0.009), 12)], contraste=0.6)
    return _norme(y + 0.6 * battement)


# -- Eau --------------------------------------------------------------------------------------

@njit(cache=True, nogil=True)
def _bulles(sortie, instants, f, amort, monte, gauche, droite):
    n = len(sortie)
    for i in range(len(instants)):
        a = instants[i]
        d = amort[i]
        m = min(int(6.9 / d * SR) + 1, n - a)
        ph = 0.0
        e = 1.0
        q = np.exp(-d / SR)
        for j in range(m):
            ph += 2 * np.pi * f[i] * (1.0 + monte[i] * j / SR) / SR
            v = e * np.sin(ph)
            if j < 24:
                v *= j / 24.0
            e *= q
            sortie[a + j, 0] += v * gauche[i]
            sortie[a + j, 1] += v * droite[i]


def bulles(n: int, rng: np.random.Generator, densite: float, grave: float = 350, aigu: float = 3600, monte: float = 0.10,
           ouverture: float = 0.9) -> np.ndarray:
    """Eau vive : des bulles, chacune avec la fréquence et l'amortissement d'une vraie bulle d'air (loi de Minnaert)."""
    m = int(rng.poisson(densite * n / SR))
    y = np.zeros((n, 2))
    if not m:
        return y
    f = np.exp(rng.uniform(np.log(grave), np.log(aigu), m))
    r = 3.0 / f                                # rayon en mètres
    d = 0.13 / r + 0.0072 * r ** -1.5          # amortissement par seconde (van den Doel, 2005)
    a = (r / r.max()) ** 1.1 * rng.random(m) ** 2.2
    p = (0.5 + ouverture * (rng.random(m) - 0.5)) * np.pi / 2
    _bulles(y, rng.integers(0, n, m), f, d, monte * d * rng.random(m), a * np.cos(p), a * np.sin(p))
    return y


def ruisseau(n: int, rng: np.random.Generator, *, debit: float = 0.5, profond: float = 0.4) -> np.ndarray:
    """Canal ou petit cours d'eau : clapotis, filet, et le roulement sourd du courant."""
    vie = 1 + 0.3 * bruit_lent(n, 1.7, rng) + 0.2 * bruit_lent(n, 0.31, rng)
    y = _norme(bulles(n, rng, 260 + 900 * debit, 420, 4200)) * vie[:, None]
    y += 0.55 * _norme(bulles(n, rng, 26 + 60 * debit, 170, 700, 0.05)) * (1 + 0.5 * bruit_lent(n, 0.6, rng))[:, None]
    y += (0.30 + 0.5 * profond) * _norme(_bande(_bruit(n, rng, 0.2), 90, 520)) * (1 + 0.25 * bruit_lent(n, 0.9, rng))[:, None]
    y += 0.22 * debit * _norme(_bande(_bruit(n, rng), 1800, 7500))
    return _norme(y)


def ressac(n: int, rng: np.random.Generator, *, periode: float = 9.0, galets: float = 0.0, loin: float = 0.4) -> np.ndarray:
    """Vagues sur une grève : la lame monte, casse, puis se retire en grésillant."""
    monte, casse, retire = np.zeros(n), np.zeros(n), np.zeros(n)
    t0 = -periode * rng.random()
    while t0 < n / SR:
        a = rng.uniform(0.55, 1.0)
        t = np.arange(max(0, int(t0 * SR)), min(n, int((t0 + periode * 2.2) * SR))) / SR - t0
        if len(t):
            i = np.arange(max(0, int(t0 * SR)), max(0, int(t0 * SR)) + len(t))
            c = periode * rng.uniform(0.34, 0.44)
            monte[i] += a * np.exp(-((t - c) / (0.20 * periode)) ** 2)
            casse[i] += a * np.where(t > c, np.exp(-(t - c) / (0.10 * periode)), np.exp((t - c) / 0.18))
            retire[i] += a * np.where(t > c + 0.6, (1 - np.exp(-(t - c - 0.6) / 0.7)) * np.exp(-(t - c - 0.6) / (0.26 * periode)), 0)
        t0 += periode * rng.uniform(0.75, 1.3)
    y = 1.4 * _bande(_bruit(n, rng, 0.5), 45, 300) * monte[:, None]
    y += 1.0 * _bande(_bruit(n, rng, 0.15), 250, 3800 * (1 - 0.6 * loin)) * casse[:, None]
    y += 0.42 * (1 - 0.7 * loin) * _bande(_bruit(n, rng), 2200, 9000) * retire[:, None]
    if galets:
        y += galets * 2.0 * semer(n, rng, 900 * retire ** 1.5, [_petit_choc(rng, rng.uniform(1400, 4200), 0.004) for _ in range(24)], contraste=0.9)
    return _norme(y)


def goutte(rng: np.random.Generator, grave: float = 620, aigu: float = 1700) -> np.ndarray:
    """Une goutte dans une flaque : le choc, puis la bulle qui chante en montant."""
    n = int(0.35 * SR)
    y = np.zeros((n, 2))
    k = int(rng.integers(1, 3))
    f = np.exp(rng.uniform(np.log(grave), np.log(aigu), k))
    _bulles(y, (rng.uniform(0.004, 0.05, k) * SR).astype(np.int64), f, rng.uniform(16, 46, k), rng.uniform(1.5, 5, k), np.ones(k), np.ones(k) * 0.96)
    c = _bande(rng.standard_normal((n, 1)), 2500, 9000) * np.exp(-np.arange(n) / SR / 0.0016)[:, None] * 0.25
    return _norme_crete(y + c, 0.05)


# -- Feu, bois, pierre, métal -----------------------------------------------------------------

def _petit_choc(rng: np.random.Generator, f: float, tenue: float, modes: tuple[float, ...] = (1.0, 2.76, 5.40)) -> np.ndarray:
    n = int(tenue * 7 * SR) + 32
    t = np.arange(n) / SR
    y = np.zeros(n)
    for i, r in enumerate(modes):
        if f * r < 18000:
            y += np.sin(2 * np.pi * f * r * (1 + rng.normal(0, 0.01)) * t + rng.uniform(0, 1)) * np.exp(-t / (tenue / (1 + 0.8 * i))) / (1 + i)
    y[:16] *= fondu(16)
    y[-32:] *= fondu(32)[::-1]
    return y / (np.sqrt((y ** 2).sum()) + 1e-9)


def feu(n: int, rng: np.random.Generator, *, vif: float = 0.5) -> np.ndarray:
    """Foyer ou braises : craquements par grappes, souffle sourd, sifflement de sève."""
    noyaux = [_petit_choc(rng, np.exp(rng.uniform(np.log(900), np.log(6500))), rng.uniform(0.0006, 0.0035), (1.0, 1.7, 2.9)) for _ in range(48)]
    activite = np.clip(0.35 + 0.8 * bruit_lent(n, 0.55, rng) + 0.5 * bruit_lent(n, 2.4, rng), 0.02, 2) ** 2
    y = 1.0 * _norme(semer(n, rng, (9 + 34 * vif) * activite, noyaux, contraste=1.25), 0.05)
    gros = [_petit_choc(rng, np.exp(rng.uniform(np.log(260), np.log(900))), rng.uniform(0.004, 0.012), (1.0, 1.9, 3.3)) for _ in range(16)]
    y += 0.7 * _norme(semer(n, rng, 0.8 + 2.2 * vif, gros, contraste=0.9), 0.035)
    langue = 1 + 0.55 * bruit_lent(n, 0.13, rng) + 0.35 * bruit_lent(n, 0.6, rng)
    y += (0.35 + 0.75 * vif) * _norme(_bande(_bruit(n, rng, 0.5), 45, 230)) * np.clip(langue, 0.05, None)[:, None]
    y += 0.16 * _norme(_bande(_bruit(n, rng), 2500, 8000)) * np.clip(1 + 0.5 * bruit_lent(n, 0.4, rng), 0, None)[:, None]
    return _norme(y)


@njit(cache=True, nogil=True)
def _collage(cadence, irregulier):
    """Frottement par à-coups : une suite d'impulsions, de plus en plus serrée quand la vitesse monte."""
    y = np.zeros(len(cadence))
    p = 0.0
    k = 0
    seuil = 1.0
    for i in range(len(cadence)):
        p += cadence[i] / SR
        if p >= seuil:
            p -= seuil
            y[i] = 1.0 + 0.6 * irregulier[k % len(irregulier)]
            k += 1
            seuil = 1.0 + 0.35 * irregulier[(k * 7) % len(irregulier)]
    return y


def grincement(rng: np.random.Generator, duree: float = 1.4, *, grave: float = 210.0, lent: float = 26.0, vite: float = 95.0,
               matiere: str = 'bois') -> np.ndarray:
    """Bois, corde ou métal qui travaille : ça colle, ça lâche."""
    n = int((duree + 0.6) * SR)
    u = np.arange(n) / SR / duree
    geste = np.clip(np.sin(np.pi * np.clip(u, 0, 1)) ** 0.7 * (0.75 + 0.35 * bruit_lent(n, duree / 4, rng)), 0, None)
    e = _collage(lent + (vite - lent) * geste, rng.uniform(-1, 1, 997)) * (geste > 0.02) * (0.3 + geste)
    rapports = {'bois': (1.0, 1.83, 2.71, 4.3, 6.1, 9.2), 'corde': (1.0, 1.4, 2.2, 3.1, 4.9), 'metal': (1.0, 2.76, 5.4, 8.93, 13.3)}[matiere]
    q = {'bois': 9.0, 'corde': 4.0, 'metal': 60.0}[matiere]
    y = np.zeros(n)
    for i, r in enumerate(rapports):
        f = grave * r * rng.uniform(0.94, 1.06)
        if f < 15000:
            y += sosfilt(filtre('bande', f, q * rng.uniform(0.8, 1.3)), e) * (1 - 0.09 * i)
    y += 0.05 * sosfilt(filtre('bande', grave * 9, 1.0), rng.standard_normal(n)) * geste ** 2
    y[-2400:] *= fondu(2400)[::-1]
    p = rng.uniform(0.35, 0.65) * np.pi / 2
    return _norme_crete(np.stack([y * np.cos(p), y * np.sin(p)], 1), 0.2)


def frappe(rng: np.random.Generator, f: float, *, tenue: float = 0.5, matiere: str = 'metal', dur: float = 0.6) -> np.ndarray:
    """Un choc : enclume, pierre, bois, verre d'ambre."""
    rapports = {'metal': (1.0, 1.52, 2.33, 2.76, 4.07, 5.40, 6.63, 8.93), 'bois': (1.0, 2.57, 4.9, 7.6), 'pierre': (1.0, 1.31, 1.97, 2.86, 4.4, 6.2),
                'ambre': (1.0, 2.71, 5.18, 8.4), 'os': (1.0, 1.9, 3.2, 5.1)}[matiere]
    perte = {'metal': 0.35, 'bois': 1.4, 'pierre': 1.1, 'ambre': 0.8, 'os': 1.2}[matiere]
    n = int(tenue * 5 * SR) + 2400
    t = np.arange(n) / SR
    y = np.zeros((n, 2))
    for i, r in enumerate(rapports):
        fr = f * r * (1 + rng.normal(0, 0.006))
        if fr > 16000:
            continue
        ph, pan = rng.uniform(0, 6.28), rng.uniform(0.3, 0.7) * np.pi / 2
        for c, g in ((0, np.cos(pan)), (1, np.sin(pan))):
            y[:, c] += g * np.sin(2 * np.pi * fr * (1 + (c - 0.5) * 0.0005) * t + ph) * np.exp(-t / (tenue / (1 + perte * i))) * dur ** (0.4 * i)
    b = _bande(rng.standard_normal((n, 2)), 600, 3000 + 9000 * dur) * np.exp(-t / 0.004)[:, None]
    y += b * 0.8 * dur
    y[:24] *= fondu(24)[:, None]
    y[-2400:] *= fondu(2400)[::-1][:, None]
    return _norme_crete(y, 0.1)


# -- Vivants ----------------------------------------------------------------------------------

def ailes(rng: np.random.Generator, duree: float = 2.6, cadence: float = 21.0, corps: float = 320.0) -> np.ndarray:
    """Un papillon lourd qui passe : le battement, l'air qu'il pousse, et son passage d'une oreille à l'autre."""
    n = int(duree * SR)
    t = np.arange(n) / SR
    c = cadence * (1 + 0.16 * bruit_lent(n, 0.5, rng))
    ph = np.cumsum(c) / SR
    bat = np.clip(np.sin(2 * np.pi * ph), 0, None) ** 2.2 + 0.45 * np.clip(np.sin(2 * np.pi * ph + 2.6), 0, None) ** 3
    x = sosfilt(np.vstack([filtre('bande', corps, 0.9)]), rng.standard_normal(n)) + 0.35 * sosfilt(filtre('bande', corps * 5, 1.2), rng.standard_normal(n))
    x = x * bat + 0.06 * np.sin(2 * np.pi * ph * 2) * bat
    e = np.sin(np.pi * np.clip(t / duree, 0, 1)) ** 1.5
    p = (0.5 + rng.choice([-1, 1]) * 0.38 * np.cos(np.pi * t / duree)) * np.pi / 2
    x = x * e
    return _norme_crete(np.stack([x * np.cos(p), x * np.sin(p)], 1), 0.3)


def glissade(rng: np.random.Generator, notes=(74, 79, 81, 83, 86), duree: float = 1.1) -> np.ndarray:
    """Le Patineur d'Ambre : trois appuis secs, puis il file, et la résine chante sous lui."""
    n = int((duree + 1.3) * SR)
    y = np.zeros((n, 2))
    t0 = 0.02
    for _ in range(int(rng.integers(2, 5))):
        f = float(frequence(rng.choice(notes) + 12))
        k = _petit_choc(rng, f, 0.011, (1.0, 2.71, 5.18))
        a = int(t0 * SR)
        y[a:a + len(k)] += (k * rng.uniform(0.5, 1.0) * 1.6)[:, None]
        t0 += rng.uniform(0.07, 0.13)
    m = int(duree * SR)
    u = np.arange(m) / m
    a = int(t0 * SR)
    m = min(m, n - a - int(0.3 * SR))
    u = u[:m]
    h0 = float(rng.choice(notes))
    h = h0 + 5 * u ** 0.6 * rng.choice([1, 1, -1]) + 0.15 * bruit_lent(m, 0.12, rng)
    s = _resonateur(rng.standard_normal(m), frequence(h), 40.0) + 0.5 * _resonateur(rng.standard_normal(m), frequence(h) * 2.71, 34.0)
    frott = sosfilt(filtre('bande', 5200, 0.8), rng.standard_normal(m)) * 0.10
    e = np.minimum(1, u / 0.06) * (1 - u) ** 1.6
    x = (s / (np.abs(s).max() + 1e-9) + frott) * e
    p = (0.5 + rng.choice([-1, 1]) * (0.35 * u - 0.1)) * np.pi / 2
    y[a:a + m, 0] += x * np.cos(p)
    y[a:a + m, 1] += x * np.sin(p)
    return _norme_crete(y, 0.12)


def chant_de_plaque(rng: np.random.Generator, *, loin: float = 1.0, grave: float = 85.0, aigu: float = 1500.0, renvois: int = 7) -> np.ndarray:
    """Une grande nappe d'ambre qui travaille chante comme un lac gelé : un cri qui descend, puis ses échos.

    Dans une plaque, une onde de flexion court d'autant plus vite qu'elle est aiguë. Un craquement sec, entendu de
    loin, s'étire donc : l'aigu arrive d'abord, le grave ensuite. `loin` allonge la descente.
    """
    n = 1 << 18
    f = np.fft.rfftfreq(n, 1 / SR)
    g = np.maximum(f, 45.0)
    # La source : quelques craquements serrés, pas un clic.
    source = sum(rng.uniform(0.3, 1.0) * np.exp(-2j * np.pi * f * t) for t in np.sort(rng.uniform(0, 0.05, 5)))
    corps = (g / grave) ** 2 / (1 + (g / grave) ** 2) / (1 + (g / aigu) ** 2) ** 1.5
    y = np.zeros((n, 2))
    trajet = 0.0
    for k in range(renvois):
        trajet += 0.17 * loin * rng.uniform(0.75, 1.25)     # secondes mises par le 400 Hz
        ton = np.exp(-4j * np.pi * trajet * np.sqrt(400 * g)) * corps * np.exp(-g / aigu * 0.45 * k) * 0.66 ** k
        p = rng.uniform(0.2, 0.8) * np.pi / 2
        for c, a in ((0, np.cos(p)), (1, np.sin(p))):
            ecart = np.exp(-2j * np.pi * f * (c - 0.5) * rng.uniform(-3e-4, 3e-4))
            y[:, c] += a * np.fft.irfft(source * ton * ecart, n)
    y[:240] *= fondu(240)[:, None]
    y[-24000:] *= fondu(24000)[::-1][:, None]
    return _norme_crete(y, 0.15)


def rafale_passante(rng: np.random.Generator, duree: float = 9.0, *, sens: int = 1, seches: float = 0.25) -> np.ndarray:
    """Une grande risée qui traverse : elle naît d'un côté, passe dans les cheveux, s'en va de l'autre."""
    n = int(duree * SR)
    u = np.arange(n) / n
    force = np.sin(np.pi * u ** 0.75) ** 1.7
    x = 1.0 * feuillage(n, rng, force=0.02 + 0.98 * force, seches=seches, densite=620) + 0.8 * vent(n, rng, force=0.04 + 0.9 * force, grave=0.5, aigu=1.2)
    # Le frisson : un souffle tout près, dont la couleur s'ouvre quand il passe.
    pres = _resonateur(rng.standard_normal(n), 900 + 5200 * force, 0.9) * force ** 2.2
    a = np.pi / 4 * (1 + sens * np.clip(1.15 * (2 * u - 1), -1, 1) * 0.92)
    m = x.mean(1)
    y = 0.35 * x + 0.9 * np.stack([m * np.cos(a), m * np.sin(a)], 1) + 0.10 * np.stack([pres * np.cos(a), pres * np.sin(a)], 1)
    return _norme_crete(y, 0.4)


def chant_des_troncs(rng: np.random.Generator, suite=(((48, 55, 60, 64, 67), 4.5), ((50, 57, 62, 64, 69), 7.5)), *, bas: int = 12) -> np.ndarray:
    """Quand le vent entre dans les grands troncs creux, ils chantent : un chœur sans personne.

    `suite` : des accords (notes, secondes) ; chaque voix glisse vers la suivante et l'ensemble enfle jusqu'au dernier.
    """
    from .synthese import choeur
    total = sum(d for _, d in suite)
    n = int((total + 4.0) * SR)
    y = np.zeros((n, 2))
    t0 = 0.0
    for k, (notes, d) in enumerate(suite):
        dernier = k == len(suite) - 1
        for i, h in enumerate(notes):
            v = choeur(h, d + (0.0 if dernier else 0.8), 0.45 + 0.25 * k / max(1, len(suite) - 1), rng, voyelle='ou', vers='a' if dernier else 'o', effectif=5,
                       attaque=1.6, relache=3.4 if dernier else 1.6, souffle=1.3, vibrato=0.7)
            v = v / (np.sqrt((v ** 2).mean()) + 1e-9) * (1.0, 0.85, 0.8, 0.75, 0.8, 0.6)[min(i, 5)]
            a = int((t0 + 0.10 * i) * SR)
            m = min(len(v), n - a)
            y[a:a + m] += v[:m]
        # La terre sous le chant : la basse une octave plus bas, presque un tremblement.
        m = min(int((d + 1.5) * SR), n - int(t0 * SR))
        u = np.arange(m) / SR
        f = float(frequence(notes[0] - bas))
        e = np.sin(np.pi * np.clip(u / (d + 1.5), 0, 1)) ** 1.2
        for c in (0, 1):
            y[int(t0 * SR):int(t0 * SR) + m, c] += e * (1.1 * np.sin(2 * np.pi * f * u) + 0.5 * np.sin(4 * np.pi * f * u + 0.4 * c)) * (1 + 0.12 * bruit_lent(m, 0.4, rng))
        t0 += d
    t = np.arange(n) / SR
    monte = np.interp(t, [0, 0.55 * total, 0.72 * total, total, total + 4], [0.10, 0.55, 1.0, 0.72, 0.0]) ** 1.3
    y *= monte[:, None]
    return _norme_crete(y, 0.8)


def brame(rng: np.random.Generator, notes: tuple[float, ...], durees: tuple[float, ...], *, reponse: float = 4.0) -> np.ndarray:
    """Un appel immense, puis un autre qui répond de bien plus loin, plus bas."""
    def voix(h, d, sombre):
        a = appel(rng, h, d, corps=1.9, souffle=0.55, rugueux=0.30, glisse=0.16)
        b = appel(rng, tuple(x - 12 for x in h), d, corps=2.4, souffle=0.3, rugueux=0.4, glisse=0.2)
        m = min(len(a), len(b))
        return sosfilt(filtre('bas', sombre), a[:m] + 0.7 * b[:m], axis=0)
    un = voix(notes, durees, 1500)
    deux = voix(tuple(h - 5 for h in notes[::-1]), tuple(1.2 * d for d in durees), 480) * 0.40
    n = max(len(un), int(reponse * SR) + len(deux)) + 2400
    y = np.zeros((n, 2))
    y[:len(un)] += un
    y[int(reponse * SR):int(reponse * SR) + len(deux)] += deux
    y[-2400:] *= fondu(2400)[::-1][:, None]
    return _norme_crete(y, 0.3)


def appel(rng: np.random.Generator, notes: tuple[float, ...], durees: tuple[float, ...], *, corps: float = 1.0, souffle: float = 0.25,
          rugueux: float = 0.0, glisse: float = 0.09) -> np.ndarray:
    """Un appel de bête : une gorge simple, qui glisse entre des notes du monde, dans un corps plus ou moins grand."""
    total = sum(durees) + 0.8
    n = int(total * SR)
    t = np.arange(n) / SR
    h = np.full(n, float(notes[0]))
    t0 = 0.0
    for a, b, d in zip(notes, notes[1:], durees):
        t0 += d
        u = np.clip((t - t0 + glisse) / (2 * glisse), 0, 1)
        h += (b - a) * u * u * (3 - 2 * u)
    fin = sum(durees)
    f = frequence(h + 0.22 * bruit_lent(n, 0.35, rng) - 1.6 * np.exp(-t / 0.05) - 2.0 * np.clip((t - fin + 0.15) / 0.4, 0, 1))
    ph = 2 * np.pi * np.cumsum(f) / SR
    e = np.minimum(1, t / 0.09) * np.where(t > fin, np.exp(-(t - fin) / 0.12), 1) * (0.85 + 0.15 * bruit_lent(n, 0.2, rng))
    s = np.sin(ph + 0.9 * np.sin(ph) * e) + 0.45 * np.sin(2 * ph + 0.6 * np.sin(ph)) + 0.18 * np.sin(3 * ph)
    if rugueux:
        s *= 1 + rugueux * np.sin(2 * np.pi * np.cumsum(27 + 9 * bruit_lent(n, 0.3, rng)) / SR)
    s += souffle * _resonateur(rng.standard_normal(n), f * 1.0, 3.0) * 2.2 + 0.3 * souffle * sosfilt(filtre('bande', 1400, 0.8), rng.standard_normal(n))
    y = np.zeros(n)
    for fr, g, q in ((230, 1.0, 2.2), (620, 0.7, 2.6), (1250, 0.35, 3.0), (2400, 0.14, 3.0)):
        y += g * sosfilt(filtre('bande', fr / corps, q), s * e)
    y = 0.5 * s * e * 0.5 + y
    y[-2400:] *= fondu(2400)[::-1]
    return _norme_crete(np.stack([y, y], 1), 0.3)


def stridulation(n: int, rng: np.random.Generator, notes=(98, 105, 107), *, nombre: int = 5) -> np.ndarray:
    """Insectes de nuit inventés : chacun tient une note du monde et sa propre cadence."""
    y = np.zeros((n, 2))
    t = np.arange(n) / SR
    for _ in range(nombre):
        f = float(frequence(rng.choice(notes) + rng.normal(0, 0.05)))
        cadence, serie = rng.uniform(26, 44), rng.uniform(0.55, 1.6)
        ph = (t / serie + rng.random()) % 1.0
        porte = np.clip(np.sin(np.pi * np.clip(ph / rng.uniform(0.25, 0.6), 0, 1)), 0, 1) ** 0.6
        trille = np.clip(np.sin(2 * np.pi * cadence * t + rng.uniform(0, 6)), 0, 1) ** 1.6
        vie = np.clip(0.5 + 0.9 * bruit_lent(n, 5.0, rng), 0, 1)
        s = np.sin(2 * np.pi * f * t + 0.3 * np.sin(2 * np.pi * cadence * t)) * porte * trille * vie * rng.uniform(0.25, 1.0)
        p = rng.uniform(0.05, 0.95) * np.pi / 2
        y += s[:, None] * np.array([np.cos(p), np.sin(p)])
    return _norme(y)


def bourdon(n: int, rng: np.random.Generator, notes: tuple[float, ...], *, souffle: float = 0.15) -> np.ndarray:
    """Le chant bas des Fleurs-lampes et des vieilles pierres : des notes qui battent lentement, presque une lumière."""
    t = np.arange(n) / SR
    y = np.zeros((n, 2))
    for h in notes:
        f = float(frequence(h))
        for r, a in ((1, 1.0), (2, 0.4), (3, 0.16)):
            d, ph = f * r * (1 + rng.uniform(-0.0009, 0.0009)), rng.uniform(0, 6.28)
            vie = np.clip(0.55 + 0.5 * bruit_lent(n, 3.4, rng), 0, None)
            for c in (0, 1):   # la phase des deux oreilles ne s'écarte que d'un quart de tour : rien ne s'annule en mono
                y[:, c] += a * vie * np.sin(2 * np.pi * d * t + ph + (c - 0.5) * 1.5 * bruit_lent(n, 4.0, rng))
    if souffle:
        y += souffle * _norme(_bande(_bruit(n, rng, 0.3), 300, 1400), 1.0)
    return _norme(y)


# -- Foule ------------------------------------------------------------------------------------

def murmure(n: int, rng: np.random.Generator, *, voix: int = 22, aigues: float = 0.5, gaiete: float = 0.4) -> np.ndarray:
    """Une foule dont on ne comprend rien : des gens qui parlent avec leur bouche, leur débit et leurs silences."""
    from .synthese import VOYELLES, _chanteur
    y = np.zeros((n, 2))
    for _ in range(voix):
        haute = rng.random() < aigues
        f0 = rng.uniform(165, 255) if haute else rng.uniform(88, 150)
        table = VOYELLES['aigu' if haute else 'grave']
        # Une phrase est une suite de syllabes ; entre deux phrases, on écoute l'autre.
        instants, niveaux, hauteurs, melange = [0.0], [0.0], [0.0], [0.0]
        t = rng.uniform(-2.0, 1.5)
        while t < n / SR + 1:
            syllabes = int(rng.integers(4, 15))
            debit = rng.uniform(0.13, 0.21)
            pente = rng.uniform(-4.5, -1.0) + (3.5 if rng.random() < 0.25 + 0.3 * gaiete else 0.0)
            for s in range(syllabes):
                d = debit * rng.uniform(0.6, 1.5)
                force = rng.uniform(0.45, 1.0) * (1.25 if s == 0 else 1.0)
                instants += [t + 0.02, t + 0.30 * d, t + 0.85 * d]
                niveaux += [0.05, force, 0.25 * force]
                hauteurs += [pente * s / syllabes + rng.normal(0, 1.2 + 1.6 * gaiete)] * 3
                melange += [rng.random()] * 3
                t += d
            instants += [t + 0.06]
            niveaux += [0.0]
            hauteurs += [pente]
            melange += [0.5]
            t += rng.exponential(1.5) + 0.25
        x = np.arange(n) / SR
        ordre = np.argsort(instants, kind='stable')
        T = np.array(instants)[ordre]
        e = np.interp(x, T, np.array(niveaux)[ordre])
        f = f0 * 2 ** (np.interp(x, T, np.array(hauteurs)[ordre]) / 12) * (1 + 0.006 * bruit_lent(n, 0.05, rng))
        paire = rng.choice(['a', 'o', 'ou', 'e'], 2, replace=False)
        taille = np.exp(rng.normal(0, 0.07))
        formants = np.array([[filtre('bande', ff * taille, ff / (bw * 1.8))[0][[0, 1, 2, 4, 5]] for ff, _, bw in table[v]] for v in paire])
        gains = np.array([[float(db(g)) for _, g, _ in table[v]] for v in paire])
        consonnes = 0.25 * rng.standard_normal(n) * np.interp(x, T, np.roll(np.array(niveaux)[ordre], 1)) ** 2
        z = _chanteur(f, consonnes, rng.random(), filtre('bas', 4200, 0.6)[0][[0, 1, 2, 4, 5]], formants, gains, np.interp(x, T, np.array(melange)[ordre]))
        z = z * e
        z /= np.sqrt((z ** 2).mean()) + 1e-9
        proche = rng.uniform(0.25, 1.0) ** 1.5
        p = rng.uniform(0.05, 0.95) * np.pi / 2
        y += (z * proche)[:, None] * np.array([np.cos(p), np.sin(p)])
    y = sosfilt(np.vstack([filtre('haut', 130), filtre('plateau_haut', 900, 0.7, 9.0), filtre('bas', 7000)]), y, axis=0)
    return _norme(y)


# -- Le titan ---------------------------------------------------------------------------------

def pas_de_titan(rng: np.random.Generator, *, lourd: float = 1.0, loin: float = 0.6) -> np.ndarray:
    """Un pas à des kilomètres : la terre d'abord, puis l'air, puis ce qui tremble sur les étagères."""
    n = int(6.0 * SR)
    t = np.arange(n) / SR
    y = np.zeros((n, 2))
    f = 31.0 / lourd ** 0.3
    ph = 2 * np.pi * np.cumsum(f * (1 + 0.5 * np.exp(-t / 0.10))) / SR
    corps = np.minimum(1, t / 0.05) * np.exp(-t / 0.75)
    for c in (0, 1):
        y[:, c] += (np.sin(ph) + 0.6 * np.sin(1.51 * ph + 0.4) + 0.35 * np.sin(2.3 * ph + c * 0.3)) * corps
    y += 0.9 * _bande(_bruit(n, rng, 0.6), 28, 120) * (np.minimum(1, t / 0.12) * np.exp(-t / 1.1))[:, None] * 3
    y += 0.5 * (1 - loin) * _bande(_bruit(n, rng, 0.2), 120, 900) * (np.minimum(1, t / 0.03) * np.exp(-t / 0.35))[:, None] * 2
    y += 0.25 * _bande(_bruit(n, rng, 0.2), 60, 260) * (np.minimum(1, np.maximum(t - 0.5, 0) / 0.5) * np.exp(-np.maximum(t - 0.5, 0) / 1.4))[:, None] * 2
    y[-24000:] *= fondu(24000)[::-1][:, None]
    return _norme_crete(y, 0.4)
