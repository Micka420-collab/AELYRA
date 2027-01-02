"""Fabrique les sons d'attaque : des prises de sons réels et des couches calculées, posées aux instants de l'image.

    pip install numpy scipy
    python tools/vfx/sons.py dossier              écrit tous les sons de design/vfx/sons.json, en WAV stéréo 48 kHz
    python tools/vfx/sons.py dossier nom nom      n'écrit que ceux-là
    python tools/vfx/sons.py --fiche              remet à jour les durées de design/vfx/sons.json (demande les prises)
    python tools/vfx/sons.py --verifier           échoue si la fiche et les recettes ne vont plus ensemble

Ici : les briques, l'épée et les corps touchés. La hache est dans sons_hache.py.

Les prises (bois fendu, pierres, acier, étoffe) sont libres de droits : design/vfx/prises.json donne pour chacune sa
source, son auteur, sa licence et son empreinte. Les fichiers eux-mêmes ne sont pas dans le dépôt : AELYRA_SONS
donne leur dossier. Sans lui, les mêmes recettes sortent avec leurs seules couches calculées.

Trois idées tiennent l'ensemble :
- l'air de la lame vient du vrai trajet de l'arme (gestes.py) : douze sources le long de l'acier, chacune avec sa
  vitesse, son tourbillon (fréquence = 0,2 × vitesse ÷ épaisseur), sa distance, son retard et son effet Doppler ;
- les pierres sonnent à l'instant où l'image les pose, car leur chute suit la même loi que matieres/formes.hlsl ;
- la signature d'AELYRA est la couture : ciseaux de tailleur, toile qui cède fibre par fibre, aiguille, fil d'acier.

Repère : le héros est à l'origine et regarde X, Y à droite, Z en haut, en mètres. L'instant zéro d'un son est celui
de l'événement qui le lance. Mêmes nombres à chaque fois : le hasard dépend du nom et de la variation, rien d'autre.
"""
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import sys
import wave
import zlib

import numpy as np
from scipy import signal

import gestes

SR = 48000
CELERITE = 343.
FICHE, PRISES = gestes.RACINE / "design/vfx/sons.json", gestes.RACINE / "design/vfx/prises.json"
BANQUE = os.environ.get("AELYRA_SONS")
DERRIERE = ((-3.4, 0., 2.3), (1.6, 0., 1.1))  # la caméra du jeu : place de l'oreille, point regardé
HAUTEUR_LENTE = .84  # au ralenti, les sons descendent d'environ trois demi-tons
LAMES = {"epee": ((.0032, 1., .42), (.046, .85, .75)), "hache": ((.011, .7, .55), (.042, 1., .85))}  # épaisseur en m (fil, plat), part, largeur en octaves


# ---- outils
def temps(duree):
    return np.arange(max(int(duree * SR), 1)) / SR


def courbe(t, *points):
    x, y = zip(*points)
    return np.interp(t, x, y)


def plein(x):
    return x / (np.abs(x).max() + 1e-9)


def filtre(x, bas=None, haut=None, ordre=2):
    if bas:
        x = signal.sosfilt(signal.butter(ordre, bas, "high", fs=SR, output="sos"), x, axis=0)
    if haut:
        x = signal.sosfilt(signal.butter(ordre, min(haut, 23000), "low", fs=SR, output="sos"), x, axis=0)
    return x


def lire_wav(chemin):
    """Un WAV 16 ou 24 bits, ramené à une seule voie entre -1 et 1, avec l'empreinte de ses échantillons."""
    with wave.open(str(chemin)) as f:
        voies, octets, cadence, brut = f.getnchannels(), f.getsampwidth(), f.getframerate(), f.readframes(f.getnframes())
    if cadence != SR or octets not in (2, 3):
        raise SystemExit(f"{chemin} : il faut un WAV de {SR} Hz en 16 ou 24 bits")
    b = np.frombuffer(brut, np.uint8).reshape(-1, octets)
    x = np.zeros(len(b), np.int32)
    for i in range(octets):
        x |= b[:, i].astype(np.int32) << (8 * (4 - octets + i))
    return (x / 2 ** 31).reshape(-1, voies).mean(1), hashlib.sha256(brut).hexdigest()


@lru_cache(maxsize=1)
def lire_prises():
    """Les prises autorisées, par famille. Un fichier qui n'est pas exactement celui de la fiche est refusé."""
    familles = json.loads(PRISES.read_text("utf-8"))["prises"] if BANQUE else {}
    rendu = {}
    for nom, f in familles.items():
        x, empreinte = lire_wav(Path(BANQUE) / f"{nom}.wav")
        if empreinte != f["empreinte"]:
            raise SystemExit(f"{nom}.wav n'est pas la prise décrite dans design/vfx/prises.json")
        rendu.setdefault(f["famille"], []).append(x)
    return rendu


class Oreille:
    def __init__(self, place, regard):
        self.p = np.array(place, float)
        d = np.array(regard, float) - self.p
        self.droite = np.array([-d[1], d[0], 0]) / (np.hypot(d[0], d[1]) + 1e-9)
        self.recul = np.linalg.norm(d)  # distance de référence : là, un son garde son niveau

    def ecouter(self, p):
        """Distance et côté (-1 à gauche, 1 à droite) d'un ou plusieurs points."""
        e = np.asarray(p, float) - self.p
        r = np.linalg.norm(e, axis=-1)
        return r, np.clip((e @ self.droite) / np.maximum(r, .3), -1, 1)


class Scene:
    """Un son en cours : son hasard, l'oreille qui écoute, la place de la source, la dilatation du temps (ralenti)."""

    def __init__(self, nom, variation=0, oreille=DERRIERE, place=(0, 0, 0, 0), lent=1.):
        self.rng = np.random.default_rng([zlib.crc32(nom.encode()), variation])
        self.tirage = np.random.default_rng([zlib.crc32(nom.encode()), variation, 1])  # à part : les couches calculées ne bougent pas
        self.oreille, self.k = Oreille(*oreille), lent * (HAUTEUR_LENTE if lent > 1 else 1)
        self.ton = 2 ** (self.rng.uniform(-1.1, 1.1) / 12) if variation else 1.
        self.origine, a = np.array(place[:3], float), np.radians(place[3] if len(place) > 3 else 0)
        self.tour = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
        self.x = np.zeros((SR, 2))

    def monde(self, p):
        return np.asarray(p, float) @ self.tour.T + self.origine

    def ajouter(self, x, quand=0., gain=1.):
        k = max(int(round(quand * self.k * SR)), 0)
        if k + len(x) > len(self.x):
            self.x = np.concatenate([self.x, np.zeros((k + len(x) - len(self.x) + SR // 2, 2))])
        self.x[k:k + len(x)] += x * gain

    def poser(self, x, quand=0., gain=1., lieu=(1.8, 0, 1.2), ouvert=.75):
        """Pose un son mono en un lieu : niveau selon la distance, côté selon l'angle, écart entre les oreilles."""
        r, c = self.oreille.ecouter(self.monde(lieu))
        g = gain * np.clip(self.oreille.recul / max(r, .5), .35, 1.8)
        a, retard = (c * ouvert + 1) * np.pi / 4, int(abs(c) * .0005 * SR)
        y = np.zeros((len(x) + retard, 2))
        y[retard * (c > 0):, 0][:len(x)] = x * np.cos(a) * 1.414
        y[retard * (c < 0):, 1][:len(x)] = x * np.sin(a) * 1.414
        self.ajouter(y, quand, g)


    def prise(self, famille, quand=0., gain=1., lieu=(1.8, 0, 1.2), ton=1., bas=None, haut=None, duree=None, numero=None, calee=True, envers=False, ouvert=.75, de=0., enveloppe=None):
        """Pose un vrai son. ton : vitesse de lecture (0,5 = une octave plus bas). numero : une prise, ou plusieurs où tirer.
        calee : son attaque tombe pile sur l'instant demandé ; « pic » : c'est son sommet, et sa montée reste avant. de : seconde
        où entrer dans la prise. envers : joué à l'envers, il enfle et s'arrête net. enveloppe : niveau par points (seconde après
        l'instant demandé, gain). Au ralenti, il descend comme le reste."""
        choix = lire_prises().get(famille)
        if not choix:
            return
        if numero is None:
            numero = self.tirage.integers(len(choix))
        elif isinstance(numero, tuple):
            numero = numero[self.tirage.integers(len(numero))]
        x = choix[numero][int(de * SR):]
        if calee and calee != "pic":
            force = np.sqrt(np.maximum(signal.fftconvolve(x * x, np.ones(96) / 96, "same"), 0))
            x = x[max(int(np.argmax(force > force.max() * (.5 if calee == "fort" else .16))) - 48, 0):]
        if self.k > 1:
            ton = ton * 21 / 25
        if envers:
            x = x[::-1]
        if abs(ton - 1) > .004:
            x = signal.resample_poly(x, 240, max(int(round(240 * ton)), 1))
        x = filtre(x, bas or 45, haut)
        if duree:
            n, f = int(duree * self.k * SR), int(min(duree * .45, .12) * SR)
            x = x[-n:].copy() if envers else x[:n].copy()
            if envers:
                x[:f] *= np.linspace(0, 1, len(x[:f]))
            else:
                x[-f:] *= np.linspace(1, 0, len(x[-f:])) ** 1.5
        debut, voulu = 48, quand
        if calee == "pic":
            quand -= np.argmax(signal.fftconvolve(x * x, np.ones(480), "same")) / SR / self.k
            if quand < 0:
                x, quand, debut = x[int(-quand * self.k * SR):].copy(), 0., 480
        x[:debut] *= np.linspace(0, 1, len(x[:debut]))
        x = plein(x)
        if enveloppe:
            x = x * courbe(temps(len(x) / SR + 1)[:len(x)] / self.k + quand - voulu, *enveloppe)
        self.poser(x, quand, gain, lieu, ouvert)


# ---- briques. Chacune rend un son à pleine échelle ; tau est le temps en secondes où le niveau tombe à 37 %.
def clic(f=6500, tau=.00022):
    """Moins de deux millisecondes : le bord d'attaque d'un choc."""
    t = temps(.0018)
    return plein(np.cos(2 * np.pi * f * t) * np.exp(-t / tau))


def rafale(rng, duree, bas, haut, tau, montee=.0003):
    t = temps(duree)
    return plein(filtre(rng.standard_normal(len(t)), bas, haut) * np.exp(-t / tau) * np.minimum(t / montee, 1))


def craquer(rng, bas, haut, eclats=((0, 1, .005), (.006, .7, .006), (.014, .55, .008), (.027, .32, .012))):
    """Craquement sec : quelques cassures serrées plutôt qu'un seul souffle."""
    x = np.zeros(int(.09 * SR))
    for d, g, tau in eclats:
        k = int(d * rng.uniform(.8, 1.2) * SR)
        y = rafale(rng, .055, bas, haut, tau)
        x[k:k + len(y)] += y[:len(x) - k] * g
    return plein(x)


def frappe(f0, f1, tau, chute=.018, serre=1.6, duree=None):
    """Coup de poitrine : une note qui tombe de f0 à f1, un peu saturée pour rester audible sur un petit haut-parleur."""
    t = temps(duree or tau * 7)
    f = f1 + (f0 - f1) * np.exp(-t / chute)
    x = np.tanh(np.sin(2 * np.pi * np.cumsum(f) / SR) * serre * np.exp(-t / tau)) * np.exp(-t / tau / 2)
    return plein(x * np.minimum(t / .0008, 1) * np.minimum((t[-1] - t) / .01, 1))


def modes(rng, frequences, amplitudes, taus, duree):
    t = temps(duree)
    x = np.zeros_like(t)
    for f, a, tau in zip(frequences, amplitudes, taus):
        if 30 < f < 19000:
            x += np.sin(2 * np.pi * f * t + rng.uniform(0, .6)) * a * np.exp(-t / tau)
    return plein(x * np.minimum(t / .00012, 1))


def plaque(rng, f, tau, n=18, durete=9000):
    """Plaque d'armure portée : modes d'une tôle bombée, étouffés par le corps, plusieurs contacts."""
    b = rng.uniform(.55, .92)
    m = np.sort([i * i + (j / b) ** 2 for i in range(1, 7) for j in range(1, 6)])[:n]
    fk = f * (m / m[0]) ** .82 * rng.normal(1, .018, n)
    x = modes(rng, fk, rng.uniform(.35, 1, n) * np.exp(-(fk / durete) ** 2) + .02, tau / (1 + .5 * np.sqrt(np.maximum(fk / f - .9, 0))), tau * 6)
    y = np.zeros(len(x) + int(.03 * SR))
    for d, g in ((0, 1), (rng.uniform(.005, .011), .45), (rng.uniform(.014, .026), .22)):
        k = int(d * SR)
        y[k:k + len(x)] += x * g
    return plein(y)


def acier(rng, f, tau, duree=None):
    """Lame qui chante : modes d'une barre libre, chacun dédoublé, les aigus d'abord éteints."""
    m = np.array((1, 2.756, 5.404, 8.933, 13.34))
    fk = np.concatenate([f * m, f * m * (1 + rng.uniform(.002, .007, 5))])
    return modes(rng, fk, np.tile(1 / (1 + .5 * np.arange(5)), 2), np.tile(tau / (1 + .6 * np.arange(5)), 2), duree or tau * 5)


def corde(rng, f, tau, raideur=.0011, eclat=.80, n=20):
    """Fil d'acier pincé : partiels de plus en plus hauts que la gamme, vite étouffés."""
    i = np.arange(1, n + 1)
    return modes(rng, f * i * np.sqrt(1 + raideur * i * i), eclat ** i * np.abs(np.sin(np.pi * i * .17)), tau / (1 + .30 * i), tau * 5)


def craquements(rng, duree, rythme, volume, centre, etendue=1., chute=.0008, queue=1.7, k=1., sec=0.):
    """Fibres, mailles ou graviers : de petites cassures tirées au sort, peu nombreuses à être fortes.
    rythme (par seconde), volume et centre (Hz) sont donnés par points (instant, valeur) ; sec ajoute le claquement nu."""
    n = len(temps(duree * k))
    u = np.arange(n) / SR / k
    q = np.flatnonzero(rng.random(n) < courbe(u, *rythme) / k / SR)
    force = np.minimum(rng.pareto(queue, len(q)) + .35, 7) * courbe(q / SR / k, *volume) * rng.choice((-1., 1.), len(q))
    noyaux = np.linspace(np.log2(170), np.log2(15500), 26) + rng.uniform(-.12, .12, 26)
    rang = np.abs(np.log2(courbe(q / SR / k, *centre))[:, None] + rng.normal(0, etendue / 2, (len(q), 1)) - noyaux).argmin(1)
    x = np.zeros(n + 4096)
    for i, f in enumerate(2 ** noyaux):
        m = rang == i
        if m.any():
            tau = chute * (4000 / f) ** .6
            t = temps(min(tau * 8, .08))
            train = np.zeros(n)
            np.add.at(train, q[m], force[m])
            y = signal.fftconvolve(train, np.sin(2 * np.pi * f * t + .4) * np.exp(-t / tau))
            x[:len(y)] += y[:len(x)]
    if sec:
        nu = np.zeros(n)
        np.add.at(nu, q, force)
        x[:n] += filtre(nu, 1800, None, 1) * sec
    return plein(x)


def sculpter(rng, duree, masque, n=1024, pas=128, lien=.55):
    """Bruit stéréo dont chaque case temps-fréquence reçoit la puissance rendue par masque(f, t)."""
    long = int(duree * SR)
    f, t, z = signal.stft(rng.standard_normal((3, long + n)), SR, nperseg=n, noverlap=n - pas)
    g, d = masque(f, t)
    s = np.sqrt(1 - lien * lien)
    _, x = signal.istft(np.stack([(z[0] * lien + z[1] * s) * np.sqrt(g), (z[0] * lien + z[2] * s) * np.sqrt(d)]), SR, nperseg=n, noverlap=n - pas)
    return x[:, :long].T


def balayer(rng, duree, centre, largeur, volume, k=1., lien=.55, n=1024):
    """Souffle dont la bande glisse : centre en Hz, largeur en octaves, par points."""
    def masque(f, t):
        u = t / k
        c, l, v = np.log2(courbe(u, *centre)), courbe(u, *largeur), courbe(u, *volume)
        m = np.exp(-2 * ((np.log2(np.maximum(f, 15))[:, None] - c) / l) ** 2) / (l * 2 ** c) * v * v
        return m, m
    return plein(sculpter(rng, duree * k, masque, n, n // 8, lien))


def etirer(rng, duree, f, rythme, volume, k=1.):
    """Fil qu'on tend : il accroche et glisse par à-coups de plus en plus serrés, et sa note monte.
    f et rythme (à-coups par seconde) par points."""
    n = len(temps(duree * k))
    u = np.arange(n) / SR / k
    a = np.cumsum(courbe(u, *rythme) * np.maximum(1 + .6 * signal.lfilter([.05], [1, -.999], rng.standard_normal(n)), .2)) / SR
    train = np.diff(np.floor(a), prepend=0) * rng.uniform(.4, 1, n) + rng.standard_normal(n) * .012
    q, t, z = signal.stft(train, SR, nperseg=1024, noverlap=896)
    c = courbe(t / k, *f)
    m = sum(g * np.exp(-((q[:, None] / (c * p) - 1) / .045) ** 2) for p, g in ((1, .5), (2.31, .8), (3.87, 1), (6.1, .9), (8.7, .7))) + .16 * (q[:, None] > 2500)
    _, x = signal.istft(z * m, SR, nperseg=1024, noverlap=896)
    x = x[:n] if len(x) >= n else np.pad(x, (0, n - len(x)))
    return plein(plein(x) * courbe(u, *volume))


def traine(s, duree, gain):
    """Queue large et sombre, presque sans lien entre les deux oreilles : elle donne la taille du coup."""
    s.ajouter(balayer(s.rng, duree, ((0, 2200), (duree, 380)), ((0, 1.8), (duree, 1.4)), ((0, 0), (.014, 1), (duree * .3, .4), (duree, 0)), s.k, .1), .006, gain)


def ciseaux(rng, duree=.05, k=1.):
    """Deux lames de tailleur qui se croisent : frottement strié qui monte, puis elles claquent."""
    n = len(temps(duree * k))
    u = np.arange(n) / n
    stries = np.abs(np.sin(np.pi * np.cumsum(380 + 900 * u) / SR)) ** 6
    x = filtre(rng.standard_normal(n) * stries, 2600) * u ** 1.4
    y = plein(sum(filtre(x, p * .96, p * 1.04, 1) * g for p, g in ((3300, .7), (4900, 1), (7300, 1), (10400, .8))) + x * .15)
    fin = plaque(rng, 2900, .010, 12, 13000)
    z = np.zeros(n + len(fin))
    z[:n] += y * .55
    z[n - 1:n - 1 + len(fin)] += fin
    return plein(z)


def piqure(rng, f=1.):
    """L'aiguille perce la toile : la peau du tissu cède, puis l'acier tinte à peine."""
    x = modes(rng, np.array([1250, 2700, 6900, 11800]) * f, (.5, .6, 1, .7), (.0016, .0014, .0011, .0008), .012)
    y = modes(rng, np.array([4150, 7720, 11450]) * f, (.8, 1, .6), (.016, .012, .008), .07) * .24
    y[:len(x)] += x
    return plein(y)


def passage(rng, duree=.034, f0=3200, f1=7800, k=1.):
    """Le fil traverse la trame : un « zip » très court, strié par les fibres."""
    return craquements(rng, duree, ((0, 900), (duree, 2600)), ((0, .2), (duree * .7, 1), (duree, 0)), ((0, f0), (duree, f1)), .7, .0005, 2.4, k, .8)


def casse(rng, f=1.):
    """Un fil d'acier rompt : claquement sec, puis le brin fouette l'air et vibre à peine."""
    x = np.zeros(int(.075 * SR))
    fouet = balayer(rng, .05, ((0, 9000 * f), (.018, 4200 * f), (.05, 2600 * f)), ((0, 1.6), (.05, 1.1)), ((0, 1), (.012, .5), (.05, 0)), n=256).mean(1)
    for y, g in ((clic(7600), 1.), (rafale(rng, .03, 3000, None, .0032), .8), (fouet, .30), (corde(rng, 820 * f, .010, .004), .16)):
        x[:len(y)] += y[:len(x)] * g
    return plein(x)


def toile(rng, duree, k=1., f0=6500, f1=1900):
    """Étoffe épaisse qui se déchire : la vitesse retombe, donc les fibres cèdent de moins en moins vite."""
    a = craquements(rng, duree, ((0, 4200), (duree * .3, 2300), (duree, 260)), ((0, .7), (duree * .12, 1), (duree * .6, .5), (duree, .04)), ((0, f0), (duree, f1)), 1.5, .0006, 1.5, k, 1.)
    b = craquements(rng, duree, ((0, 260), (duree, 40)), ((0, 1), (duree, .1)), ((0, 1500), (duree, 900)), .8, .0016, 1.6, k)
    return plein(a + b * .35)


def caillou(rng, taille):
    """Une pierre qui touche le sol : plus elle est grosse, plus le contact est long et la hauteur basse."""
    f = np.clip(150 / taille, 180, 9000) * rng.uniform(.85, 1.18)
    tau = .011 * (900 / f) ** .45
    r = np.array((1, 1.44, 1.97, 2.52, 3.3, 4.4)) * rng.normal(1, .05, 6)
    x = modes(rng, f * r, rng.uniform(.4, 1, 6) / (1 + .25 * np.arange(6)), tau / (1 + .35 * np.arange(6)), max(tau * 8, .02))
    g = rafale(rng, .016, 2600, 14000, .0024)
    x *= .62
    x[:len(g)] += g
    y = np.zeros(len(x) + int(.012 * SR))
    for d, a in ((0, 1), (rng.uniform(.0018, .004), .5), (rng.uniform(.005, .011), .24)):  # une pierre ne touche jamais une seule fois
        k = int(d * SR)
        y[k:k + len(x)] += x * a
    return plein(y)


def verre(rng, f):
    r = np.array((1, 1.83, 2.71, 3.4)) * rng.normal(1, .03, 4)
    return modes(rng, f * r, (.8, 1, .7, .4), np.array((.030, .022, .014, .009)), .14)


# ---- le corps et le sol
def pas(s, quand, force, lieu, poids=1.):
    """Une botte qui se pose sur la pierre et le gravier."""
    r = s.rng
    s.poser(frappe(150 * s.ton, 62, .030, .012, 1.4), quand, .55 * force * poids, lieu)
    s.poser(rafale(r, .03, 500, 2600, .006), quand, .16 * force, lieu)
    s.poser(craquements(r, .075, ((0, 1500), (.075, 200)), ((0, 1), (.02, .6), (.075, 0)), ((0, 4800), (.075, 7500)), 1.3, .0006), quand, .34 * force, lieu)


def armure(s, quand, force, lieu, pieces=4, dure=.09, aigu=1.):
    """Plaques qui s'entrechoquent et mailles qui suivent."""
    r = s.rng
    for i in range(pieces):
        d = 0 if i == 0 else r.uniform(.006, dure)
        s.poser(plaque(r, r.uniform(1900, 3600) * s.ton * aigu, r.uniform(.010, .024)), quand + d, force * r.uniform(.35, 1) * (1 if i == 0 else .55), np.array(lieu) + r.normal(0, .25, 3))
    s.poser(craquements(r, dure * 1.5, ((0, 700), (dure, 260), (dure * 1.5, 40)), ((0, .8), (dure * .3, 1), (dure * 1.5, .1)), ((0, 8200), (dure, 9800)), 1., .0026, 2.6, s.k), quand + .004, force * .42, lieu)


def racler(s, quand, duree, vitesse, force, lieu):
    """Métal et cuir traînés sur la pierre : le rythme des grains suit la vitesse (0 à 1, par points)."""
    r = s.rng
    s.poser(craquements(r, duree, [(t, 60 + 1500 * v) for t, v in vitesse], [(t, v ** .7) for t, v in vitesse], ((0, 3800), (duree, 2600)), 2.2, .0009, 1.8, s.k), quand, force, lieu)
    s.poser(craquements(r, duree, [(t, 6 + 60 * v) for t, v in vitesse], vitesse, ((0, 420), (duree, 260)), 1.6, .0012, 2., s.k), quand, force * .26, lieu)


# ---- l'air de la lame
@lru_cache(maxsize=64)
def trajet(nom, cadence=240):
    """Prise, direction et longueur de l'arme, pieds : relus sur la fiche du geste, en partant de la garde."""
    fiches, sq = gestes.lire_fiches(), gestes.lire_squelette()
    f = fiches[nom]
    corps, arme = gestes.Corps(sq["repos"]), sq["armes"][f.get("arme", "epee")]
    liste = ([{"geste": f["garde"], "t": 0}] if f.get("garde") else []) + [{"geste": nom, "t": 1.}]
    pistes = gestes.melanger(gestes.enchainer(liste, fiches))
    t = np.arange(-.02, f["cles"][-1]["t"] + .02, 1 / cadence)
    prise, lame, pieds = [], [], []
    for i in t:
        p = gestes.lire(pistes, 1. + i)
        _, _, a, b, _, _ = corps.poser(p, arme)
        prise.append(a)
        lame.append(b)
        pieds.append([p["pied_d"][:3], p["pied_g"][:3]])
    return t, np.array(prise), np.array(lame), np.array(pieds) * corps.e, arme["longueur"] * corps.e


def air(s, nom, duree, lames=LAMES["epee"], gain=1.):
    """Douze sources le long de l'acier. Une lame rapide siffle haut (fil) et souffle bas (plat) : puissance en v⁶."""
    t, prise, lame, _, longueur = trajet(nom)
    p = prise[:, None] + lame[:, None] * (np.linspace(.15, 1, 12) * longueur)[None, :, None]
    v = np.gradient(p, t, axis=0)
    v = np.linalg.norm(v - lame[:, None] * (v * lame[:, None]).sum(-1, keepdims=True), axis=2)
    r, cote = s.oreille.ecouter(s.monde(p))
    doppler = 1 / (1 + np.gradient(r, t, axis=0) / CELERITE)
    arrivee = t[:, None] + (r - s.oreille.recul) / CELERITE
    rendu = np.zeros((int(duree * s.k * SR), 2))
    for ep, part, l in lames:
        n = 512 if ep < .02 else 1024
        remous = signal.sosfiltfilt(signal.butter(2, 110, fs=750, output="sos"), s.rng.standard_normal((12, 4000)), axis=1) * 1.4

        def masque(f, tt, ep=ep, l=l, remous=remous):
            u, lf, g, d = tt / s.k, np.log2(np.maximum(f, 20))[:, None], 0., 0.
            for i in range(12):
                vi, ri, ci, di = (np.interp(u, arrivee[:, i], q[:, i]) for q in (v, r, cote, doppler))
                w = (vi / 60) ** 6 * (s.oreille.recul / ri) ** 2 * np.clip(1 + remous[i][np.minimum((tt * 750).astype(int), 3999)], .15, 3)
                f0 = np.maximum(.2 * vi * di / ep, 40)
                e = (lf - np.log2(f0)) / l
                m = (np.exp(-2 * e * e) + .10 * np.where(e > 0, 2. ** (-1.8 * e * l), 2. ** (2.2 * e * l))) / (f0 * l) * w
                a = (ci * .85 + 1) * np.pi / 4
                g, d = g + m * np.cos(a) ** 2, d + m * np.sin(a) ** 2
            return g, d
        rendu += sculpter(s.rng, duree * s.k, masque, n, n // 8, .5) * part
    s.ajouter(plein(rendu), 0, gain)


def appuis(s, nom, force=1.):
    """Les pas du geste, relus sur la fiche : un pied se pose quand sa hauteur retombe à zéro."""
    t, _, _, pieds, _ = trajet(nom)
    for c in (0, 1):
        z = pieds[:, c, 2]
        for i in np.flatnonzero((z[1:] <= .008) & (z[:-1] > .008)) + 1:
            haut = z[max(i - 40, 0):i].max()
            if haut > .015:
                pas(s, max(t[i], 0), force * min(.45 + haut * 3, 1.3), [*pieds[i, c, :2], 0])


# ---- recettes de l'épée
def geste_entaille(s):
    """L'acier sort de la hanche : ciseaux qui se croisent, puis l'air fendu."""
    air(s, "ab_sword_1", .34, gain=1.)
    s.poser(ciseaux(s.rng, .046, s.k), .020, .30, (1., 0, 1.2))
    s.poser(craquements(s.rng, .10, ((0, 900), (.1, 200)), ((0, .2), (.03, 1), (.1, 0)), ((0, 2600), (.1, 1500)), 1.5, .001, 2., s.k), .015, .16, (.1, .1, 1.1))
    s.prise("cape", .030, .34, (0, .1, 1.), .9, bas=120, duree=.16, calee="fort")
    appuis(s, "ab_sword_1", .34)


def geste_ourlet(s):
    """Un tour et demi : la lame passe deux fois devant l'oreille, les pans du manteau suivent."""
    air(s, "ab_sword_6", .56, gain=1.)
    s.poser(ciseaux(s.rng, .055, s.k), .140, .24, (1.1, 0, 1.))
    for d, g in ((.13, .5), (.27, .8), (.41, 1)):  # pans d'étoffe
        s.poser(rafale(s.rng, .07, 90, 520, .018, .004), d, .22 * g, (0, 0, .7))
        s.poser(craquements(s.rng, .05, ((0, 1500), (.05, 300)), ((0, .4), (.012, 1), (.05, 0)), ((0, 3600), (.05, 2400)), 1.4, .0007, 2., s.k), d + .008, .14 * g, (-.1, 0, .7))
        s.prise("cape", d, .42 * g, (0, 0, .8), .82, bas=90, duree=.16, calee="fort")
    appuis(s, "ab_sword_6", .36)


def touche(s, poids, toucher=1.):
    """Un coup porté, par couches : clic, craquement, frappe, grave, plaques, mailles, toile, court chant d'acier."""
    r, l = s.rng, (0, 0, 0)
    s.poser(clic(6800 * s.ton), 0, 1., l)
    s.poser(craquer(r, 2200, 15000), 0, 1. * toucher, l)
    s.poser(rafale(r, .035, 7500, None, .0065), .0005, .62 * toucher, l)
    s.poser(frappe(215 * s.ton, 88 / poids ** .4, .042 * poids, .016, 2.), 0, .80 * poids, l)
    s.poser(frappe(105, 47 / poids ** .3, .070 * poids, .030, 1.5), .002, .58 * poids, l)
    for d, f, g in ((.0008, 2150, .55), (.009, 3050, .42), (.021, 2500, .30)):
        s.poser(plaque(r, f * s.ton, .016 * poids), d, g, (r.normal(0, .15), r.normal(0, .3), 0))
    s.poser(craquements(r, .13 * poids, ((0, 1100), (.05, 420), (.13, 60)), ((0, .6), (.02, 1), (.13, .1)), ((0, 8800), (.13, 10500)), 1., .0016, 2.6, s.k, .3), .006, .40, l)
    s.poser(toile(r, .11 * poids, s.k, 7800, 2600), .003, .85, l)
    s.poser(acier(r, 2050 * s.ton, .040 * poids), .001, .05, l)
    # Ce que le calcul imite mal : une matière qui se fend, une tôle qu'on cabosse, une toile qui cède, des mailles.
    s.prise("bois_fend", 0, .85 * toucher, l, .84 / poids ** .5, bas=100, haut=8000, duree=.17 * poids)
    s.prise("armure_chute", .003, .36, l, .78 / poids ** .3, bas=350, duree=.13 * poids)
    s.prise("etoffe_dechire", .002, .80, l, 1.05 / poids ** .3, bas=260, duree=.17 * poids)
    s.prise("maille", .022, .15, (0, .2, -.2), .78, duree=.15, calee="fort")


def impact_entaille(s):
    touche(s, .85)
    traine(s, .30, .07)
    s.poser(piqure(s.rng, .9), .052, .22, (0, 0, 0))


def impact_ourlet(s):
    touche(s, 1.2)
    traine(s, .42, .09)
    s.poser(craquer(s.rng, 1700, 7000), .034, .40, (0, .4, 0))  # la lame ressort de l'autre côté
    s.poser(plaque(s.rng, 1750, .030), .036, .28, (0, .5, -.1))
    armure(s, .06, .22, (0, .3, -.2), 3, .12)


def points_cousus(s, instants, lieux, f0=1., f1=1.45, force=1., fond=.5):
    """Des points qui se ferment l'un après l'autre, comme une fermeture : aiguille, fil tiré, petit choc de la maille."""
    n = len(instants)
    for i, (t, l) in enumerate(zip(instants, lieux)):
        k, g = f0 * (f1 / f0) ** (i / max(n - 1, 1)), force * s.rng.uniform(.8, 1.1)
        s.poser(piqure(s.rng, .70 * k * s.rng.uniform(.96, 1.04)), t, .50 * g, l)  # grave et sec : une suite de tintements ferait triangle
        s.poser(passage(s.rng, .026, 2500 * k, 6400 * k), t + .006, .48 * g, l)
        s.poser(frappe(210 * k, 110 * k, .013, .006, 1.4), t + .001, fond * .8 * g, l)


def arc_du_geste(nom, n, de=0., a=1.):
    """n places le long du croissant que la lame vient de tracer (design/vfx/coupes.json)."""
    c = json.loads(gestes.COUPES.read_text("utf-8"))["gestes"][nom][0]
    x, y, z, w = c["tour"]
    ax = np.array([1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w)])
    ay = np.array([2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w)])
    ang = c["angle"] + c["ouverture"] * np.linspace(de, a, n)
    return np.array(c["centre"]) + 2.1 * (np.cos(ang)[:, None] * ax + np.sin(ang)[:, None] * ay)


def couture_entaille(s):
    """La coupe se referme : dix points, le fil se tend, puis casse."""
    l = arc_du_geste("ab_sword_1", 10, .05, .97)
    points_cousus(s, .255 * np.linspace(0, 1, 10), l, 1., 1.5, 1., .30)
    s.poser(etirer(s.rng, .13, ((0, 900), (.13, 1500)), ((0, 60), (.13, 420)), ((0, .1), (.11, 1), (.13, 0)), s.k), .165, .42, l[5])
    for i, d in enumerate((.30, .335, .36, .40, .44)):
        s.poser(casse(s.rng, (1, 1.2, .9, 1.35, 1.1)[i]), d, (.95, .5, .6, .35, .25)[i], l[(5, 7, 3, 9, 1)[i]])
    s.poser(corde(s.rng, 270 * s.ton, .055), .302, .18, l[5])
    s.prise("etoffe_dechire", .300, .34, l[5], 1.5, bas=500, duree=.10)


def couture_ourlet(s):
    """Un ourlet de quatorze points fait le tour du héros, se resserre et claque."""
    a = np.linspace(-2.4, 3.6, 14)
    l = np.stack([.25 + 2.7 * np.cos(a), 2.7 * np.sin(a), 0 * a], 1)
    points_cousus(s, .26 * np.linspace(0, 1, 14) ** .9, l, .85, 1.35, 1., .42)
    s.poser(etirer(s.rng, .18, ((0, 620), (.18, 1250)), ((0, 45), (.18, 380)), ((0, .1), (.15, 1), (.18, 0)), s.k), .29, .46, (1., 0, .3))
    for i, d in enumerate((.52, .55, .575, .61, .64, .68, .72)):
        s.poser(casse(s.rng, (1, .85, 1.2, 1.05, 1.4, .95, 1.25)[i]), d, (1, .6, .75, .45, .4, .28, .2)[i], l[(4, 9, 1, 12, 6, 2, 10)[i]])
    s.poser(corde(s.rng, 205 * s.ton, .07), .522, .22, l[4])
    s.prise("etoffe_dechire", .518, .42, l[4], 1.25, bas=400, duree=.14)


GAMME = (0, 2.05, 3.16, 4.98, 7.02, 8.14, 9.69, 12, 14.05, 15.16, 16.98, 19.02)  # demi-tons, hors du tempérament


def point(s, k):
    """Une des douze aiguilles se plante : un choc sourd, d'acier et de trame, de plus en plus lourd. Aucune note :
    douze tintements qui montent feraient un carillon, pas une menace. La dernière reste nue, avant le vide."""
    a, r, u = np.radians(k * 60 + 205), 1.10 - .012 * k, k / 11
    l = (2.55 + np.cos(a) * r, np.sin(a) * r, .34 + .178 * k)
    if k == 11:
        s.poser(piqure(s.rng, .66), 0, 1., l)
        return
    s.poser(piqure(s.rng, .50 + .12 * u), 0, .70, l)
    s.poser(rafale(s.rng, .014, 3000, 12500, .0030), 0, .62, l)
    s.poser(frappe(140 + 60 * u, 58, .020, .008, 1.8), 0, .50 + .45 * u, l)
    s.prise("bois_fend", 0, .55, l, .95 + .25 * u, bas=140, duree=.06, numero=k % 4)
    s.prise("armure_chute", 0, .30 + .16 * u, l, .58 + .05 * (k % 3), bas=280, duree=.055, numero=1 + k % 3)
    s.poser(passage(s.rng, .030, 2200 + 1200 * u, 5600 + 1600 * u, s.k), .007, .40, l)


def appel(s):
    """L'air est aspiré vers la lame, un fil d'acier se tend, puis tout est coupé net."""
    r, fin = s.rng, .53
    pente = [(t, np.exp((t - fin) / .15)) for t in np.linspace(0, fin, 24)]
    t = temps(fin * s.k) / s.k
    bat = 1 - .62 * (.5 + .5 * np.cos(2 * np.pi * (7 * t + 26 * t ** 3 / fin ** 2 / 3))) ** 2 * np.clip((fin - t) / .06, 0, 1)
    s.ajouter(balayer(r, fin, ((0, 260), (.3, 900), (fin, 5200)), ((0, 1.2), (fin, 1.6)), pente, s.k)[:len(t)] * bat[:, None], 0, .80)
    s.ajouter(balayer(r, fin, ((0, 6000), (fin, 11500)), ((0, .8), (fin, .9)), [(t, v ** 1.4) for t, v in pente], s.k, n=512), 0, .55)
    s.poser(etirer(r, fin, ((0, 300), (.25, 420), (fin, 1080)), ((0, 14), (.3, 60), (fin, 330)), [(t, v ** .8) for t, v in pente], s.k), 0, .46, (1.4, 0, 1.6))
    s.poser(plein(np.tanh(np.sin(2 * np.pi * np.cumsum(38 + 40 * (t / fin) ** 2) / SR) * 1.6) * np.exp((t - fin) / .13)), 0, .26, (1., 0, 1.))
    s.prise("enclume", fin - .50, .62, (1.6, 0, 1.6), .46, bas=70, haut=6500, duree=.50, numero=0, envers=True)  # l'acier géant approche : il enfle, puis plus rien
    s.poser(rafale(r, .09, 80, 460, .024, .006), .215, .34, (0, 0, .4))  # l'étoffe quitte le sol
    s.prise("cape", .215, .50, (0, 0, .8), .75, bas=80, duree=.2, calee="fort")
    s.poser(craquements(r, .07, ((0, 1700), (.07, 300)), ((0, .3), (.015, 1), (.07, 0)), ((0, 4200), (.07, 2600)), 1.4, .0007, 2., s.k), .225, .20, (0, 0, .8))
    pas(s, .195, .75, (0, 0, 0))
    n, f = int(fin * s.k * SR), int(.004 * SR)
    s.x[n - f:n] *= np.linspace(1, 0, f)[:, None]
    s.x[n:] = 0


def plante():
    """Où la pointe touche le sol, en fin de Treizième Point."""
    t, prise, lame, _, longueur = trajet("ab_sword_8")
    i = int(np.argmin(np.abs(t - .62)))
    p = prise[i] + lame[i] * longueur
    return np.array([p[0], p[1], 0.])


def impact_treizieme(s):
    """Une aiguille de deux mètres dans la pierre : clic, cassures, poids, acier, étoffe du monde qui s'ouvre."""
    r, l = s.rng, plante()
    s.poser(clic(5200, .0003), 0, 1., l)
    s.poser(rafale(r, .06, 5500, None, .011), 0, .95, l)
    s.poser(craquer(r, 1500, 16000, ((0, 1, .009), (.009, .85, .010), (.021, .75, .012), (.040, .5, .016))), 0, 1.25, l)
    s.poser(frappe(190, 78, .10, .024, 2.6), 0, 1.15, l)
    s.poser(frappe(118, 41, .22, .050, 2.2, 1.4), .001, .72, l)
    s.poser(frappe(62, 34, .30, .12, 1.3, 1.6), .060, .30, l)
    for d, taille, g in ((0, .55, .60), (.012, .30, .50), (.026, .42, .46), (.047, .22, .40), (.074, .34, .36), (.112, .17, .28), (.165, .26, .22)):  # le dallage cède
        s.poser(caillou(r, taille), d * r.uniform(.9, 1.1), g, l + r.normal(0, .5, 3) * (1, 1, 0))
        s.poser(craquer(r, 1800, 14000), d, g * 1.1, l + r.normal(0, .8, 3) * (1, 1, 0))
    for c, d in ((-1, .014), (1, .022)):  # la couture s'ouvre des deux côtés
        s.poser(toile(r, .36, s.k, 8600, 2500), d, 1.05, l + (.6, 1.5 * c, .2))
    s.ajouter(balayer(r, .42, ((0, 8500), (.08, 1500), (.42, 150)), ((0, 2.4), (.42, 1.4)), ((0, 0), (.004, 1), (.10, .36), (.42, 0)), s.k), 0, .60)
    traine(s, .95, .15)
    s.poser(acier(r, 930, .07, .4), .002, .12, l)
    s.poser(acier(r, 2480, .045, .3), .001, .10, l)
    s.prise("pierre_chute", 0, 1., l, .52, bas=32, duree=.95, numero=1)  # la dalle, à moitié vitesse : une pierre de dix kilos en pèse mille
    s.prise("pierre_chute", .030, .62, l + (.8, 1.3, 0), .74, bas=55, duree=.60, numero=7)
    s.prise("pierre_chute", .058, .62, l + (.8, -1.3, 0), .66, bas=55, duree=.60, numero=0)
    s.prise("bois_fend", 0, .95, l, .48, bas=80, duree=.32, numero=1)
    s.prise("enclume", 0, .40, l, .34, bas=110, haut=5000, duree=1.05, numero=1)  # l'aiguille de deux mètres sonne sous le choc
    for c, d in ((-1, .014), (1, .024)):
        s.prise("etoffe_dechire", d, .85, l + (.6, 1.5 * c, .2), .60, bas=170, duree=.55, numero=3 + (c > 0))
    for k in range(12):  # les douze fils cassent en éventail
        a = np.radians(k * 141 + 35)
        s.poser(casse(r, .8 + .06 * k), .010 + .0062 * k, .26, l + (1.4 * np.cos(a), 1.4 * np.sin(a), 1.))


# Groupes de pierres : [vitesse mini, maxi, ouverture, départ], pesanteur, taille, étalement, nombre, graine, décalage en X.
# Mêmes nombres que les couches « eclats » de l'image : à garder d'accord avec design/vfx/fiches.
PIERRES = (((2.5, 9.5, .95, .7), 12., .17, .05, 40, .6, 0.), ((2., 5.4, .75, 1.1), 11., .40, .06, 13, .15, .4), ((3., 12., 1.2, .4), 12., .06, .05, 40, .93, 0.))


def hasard3(p):
    """vfx_h3 de commun.hlsl, en simple précision et dans le même ordre. Ce tirage amplifie les arrondis : d'une carte
    graphique à l'autre, une pierre peut donc tomber une ou deux images plus tôt ou plus tard que son bruit."""
    p = np.asarray(p, np.float32)
    q = np.stack([np.mod(p * np.float32(c), np.float32(1)) for c in (.1031, .1030, .0973)], -1)
    d = q * (q[..., [1, 2, 0]] + np.float32(33.33))
    q = q + (d[..., :1] + d[..., 1:2] + d[..., 2:])
    return np.mod((q[..., [0, 0, 1]] + q[..., [1, 2, 2]]) * q[..., [2, 1, 0]], np.float32(1))


def chutes(groupes=PIERRES):
    """Instant, place, taille et vitesse de chaque contact au sol, d'après forme_eclat (formes.hlsl)."""
    rendu = []
    for (v0, v1, ouvre, depart), poids, grosseur, etale, n, graine, dx in groupes:
        i = np.arange(n, dtype=np.float32)
        s, r = np.float32(graine), np.float32
        h, g = hasard3(i * r(7.31) + s * r(113.)), hasard3(i * r(3.77) + s * r(57.) + r(19.))
        tour, ecart = h[:, 2] * 6.2831, ouvre * np.sqrt(.12 + .88 * h[:, 1])
        v = v0 + (v1 - v0) * g[:, 1]
        vz, taille = np.maximum(np.cos(ecart) * v, .2), grosseur * (.25 + .75 * g[:, 2] ** 2)
        t1 = 2 * vz / poids
        for rang, (t, force) in enumerate(((t1, vz), (t1 * 1.42, vz * .42))):
            rayon = depart * np.sqrt(h[:, 1]) + np.sin(ecart) * v * (1 - np.exp(-1.1 * t)) / 1.1
            for k in range(n):
                rendu.append((float(t[k] + h[k, 0] * etale), (float(np.cos(tour[k]) * rayon[k]) + dx, float(np.sin(tour[k]) * rayon[k]), 0.), float(taille[k]), float(force[k]), rang))
    return sorted(rendu)


def gravats(s):
    """Chaque pierre visible sonne quand elle touche, à une hauteur qui suit sa taille. Quelques éclats de grenat tintent."""
    r, l = s.rng, plante()
    for i, (t, p, taille, v, rang) in enumerate(chutes()):
        g = min((taille / .16) ** .9 * (v / 5) ** 1.1, 1.6)
        lieu = l + p
        s.poser(caillou(r, taille), t, .80 * g, lieu)
        if taille > .12 and rang == 0:
            s.poser(frappe(150 * (.2 / taille) ** .4, 58, .024, .012, 1.4), t, .34 * g, lieu)
            s.poser(craquements(r, .06, ((0, 900), (.06, 100)), ((0, 1), (.06, 0)), ((0, 4200), (.06, 6500)), 1.4, .0007, sec=.6), t + .002, .45 * g, lieu)
        if taille > .10 and rang == 0:
            s.prise("pierre_chute", t, 1.05 * g, lieu, np.clip((.30 / taille) ** .45, .75, 1.7), bas=60, duree=.12 + .6 * taille)
        if taille < .035 and i % 5 == 0:
            s.poser(verre(r, r.uniform(3600, 6400)), t, .20, lieu)
    s.poser(craquements(r, 2.2, ((0, 0), (.25, 0), (.5, 90), (1.1, 55), (2.2, 4)), ((0, .4), (.6, 1), (2.2, .2)), ((0, 5200), (2.2, 7800)), 1.6, .0009, 1.9, s.k), 0, .30, l)


def fils(s):
    """Douze fils tendus de la garde aux douze aiguilles : ils vibrent au choc, puis lâchent l'un après l'autre."""
    r, l = s.rng, plante()
    for i in range(12):
        a, rayon = np.deg2rad(i * 150 + 20), 1.62 + .24 * np.sin(i * 1.7)
        bout, note = l + (rayon * np.cos(a), rayon * np.sin(a), .35), 2 ** (GAMME[i] / 12)
        s.poser(corde(r, 125 * note, .040), .010 + .0035 * i, .22, bout)
        t = .435 + .018 * i + r.uniform(-.004, .004)   # au plus vite de sa chute (couche « douze fils tendus »)
        s.poser(casse(r, .95 + .045 * i), t, .85 * r.uniform(.75, 1.1), bout)
        s.poser(corde(r, 190 * note, .022), t + .001, .16, bout)


def recoudre(s):
    """Le fil referme la plaie : treize points sautent aux instants de l'image, un noeud, puis le fil casse."""
    r, l = s.rng, plante()
    x = np.linspace(0, 1, 13)
    lieu = lambda a: l + (-3.9 + 7.8 * a, 0, 0)  # noqa: E731
    points_cousus(s, .081 + .0365 * np.arange(13), [lieu(a) for a in x], .72, 1.30, 1., .60)
    s.ajouter(balayer(r, .17, ((0, 2600), (.17, 7200)), ((0, .7), (.17, .5)), ((0, 0), (.03, .6), (.12, 1), (.17, 0)), s.k, .8, 512), .0, .16)  # la lame sort de la pierre
    s.poser(acier(r, 1760, .05, .25), .15, .08, l + (0, 0, .6))
    s.poser(craquements(r, .60, ((0, 40), (.3, 620), (.6, 40)), ((0, .2), (.3, 1), (.6, .15)), ((0, 5200), (.6, 8800)), .8, .0007, 2.4, s.k), 0, .24, lieu(.5))
    s.poser(etirer(r, .12, ((0, 520), (.12, 900)), ((0, 70), (.12, 360)), ((0, .1), (.1, 1), (.12, 0)), s.k), .56, .34, lieu(.95))
    s.poser(clic(4200, .0004), .68, .55, lieu(.95))
    s.poser(frappe(170, 66, .050, .016, 1.8), .68, .75, lieu(.95))
    s.poser(modes(r, (410, 655, 1130, 1880, 3300), (1, .8, .5, .4, .4), (.020, .016, .011, .008, .005), .1), .68, .40, lieu(.95))
    s.poser(corde(r, 233, .10), .682, .12, lieu(.9))
    s.prise("bois_fend", .68, .80, lieu(.95), .66, bas=90, duree=.20, numero=3)  # la plaie se ferme : le sol claque
    s.prise("pierre_chute", .682, .70, lieu(.95), .82, bas=50, duree=.45, numero=4)
    for i in range(9):  # le fil casse d'un bout à l'autre
        a = i / 8
        s.poser(casse(r, 1.5 - .6 * a + r.uniform(-.1, .1)), 1.13 + .45 * a ** .8, .62 * (1 - .75 * a), lieu(1 - a))


# ---- le corps touché. Repère du corps : il regarde X, donc il recule vers les X négatifs.
def recule_leger(s):
    armure(s, .012, .50, (0, 0, 1.2), 3, .08, 1.1)
    racler(s, .03, .16, ((0, .2), (.05, .7), (.16, 0)), .30, (-.1, 0, 0))
    pas(s, .095, .80, (-.2, .13, 0))
    armure(s, .245, .20, (-.15, 0, 1.), 2, .05, 1.2)
    s.prise("maille", .040, .30, (0, 0, 1.1), .82, duree=.22, calee="fort")
    s.prise("cape", .060, .40, (-.1, 0, .9), .85, bas=110, duree=.18, calee="fort")


def recule_lourd(s):
    armure(s, .010, .70, (-.1, 0, 1.2), 5, .11)
    racler(s, .02, .33, ((0, .3), (.06, 1), (.2, .5), (.33, 0)), .50, (-.4, 0, 0))
    pas(s, .10, 1.0, (-.4, .1, 0), 1.2)
    pas(s, .335, .8, (-.7, -.2, 0))
    armure(s, .345, .30, (-.6, 0, .9), 3, .07)
    s.prise("armure_chute", .012, .50, (-.1, 0, 1.1), .72, bas=260, duree=.22, numero=3)
    s.prise("maille", .050, .36, (-.2, 0, 1.1), .76, duree=.26, calee="fort")
    s.prise("cape", .075, .45, (-.3, 0, .9), .75, bas=90, duree=.22, calee="fort")


def chute(s):
    """Le corps soufflé retombe sur un genou à 0,52 s, puis glisse jusqu'à 1,10 s (projete.json)."""
    armure(s, .015, .45, (-.6, 0, 1.2), 4, .10)
    s.ajouter(balayer(s.rng, .36, ((0, 420), (.12, 900), (.36, 300)), ((0, 1.4), (.36, 1.4)), ((0, 0), (.08, 1), (.36, 0)), s.k), .06, .16)
    l = (-2.62, 0, 0)
    s.poser(frappe(150, 54, .070, .020, 2.0), .52, .80, l)
    s.poser(craquer(s.rng, 900, 11000), .52, .60, l)
    s.poser(clic(3800, .0004), .52, .5, l)
    armure(s, .521, .95, (-2.62, 0, .4), 6, .10, .9)
    pas(s, .56, .9, (-2.4, .16, 0), 1.1)
    racler(s, .53, .57, ((0, 1), (.12, .75), (.35, .3), (.57, 0)), .62, (-2.85, 0, 0))
    armure(s, .74, .30, (-2.9, 0, .4), 3, .10, 1.1)
    armure(s, 1.04, .16, (-3.0, 0, .5), 2, .05, 1.2)
    s.prise("cape", .16, .45, (-1.2, 0, 1.2), .7, bas=80, duree=.25, calee="fort")
    s.prise("armure_chute", .52, .95, l, .70, bas=220, duree=.50, numero=0)
    s.prise("armure_chute", .585, .50, l, .84, bas=260, duree=.30, numero=1)
    s.prise("pierre_chute", .52, .55, l, .95, bas=55, duree=.30, numero=5)
    s.prise("maille", .60, .34, l, .72, duree=.32, calee="fort")


RECETTES = {
    "ab_sword_1_geste": geste_entaille, "ab_sword_1_impact": impact_entaille, "ab_sword_1_couture": couture_entaille,
    "ab_sword_6_geste": geste_ourlet, "ab_sword_6_impact": impact_ourlet, "ab_sword_6_couture": couture_ourlet,
    "ab_sword_8_appel": appel, "ab_sword_8_impact": impact_treizieme, "ab_sword_8_gravats": gravats, "ab_sword_8_recoudre": recoudre,
    "ab_sword_8_fils": fils,
    "corps_recule_leger": recule_leger, "corps_recule_lourd": recule_lourd, "corps_chute": chute,
} | {f"ab_sword_8_point_{k + 1:02d}": (lambda s, k=k: point(s, k)) for k in range(12)}
SUFFIXES = ("", "_b", "_c", "_d")


# ---- sortie
def finir(x, crete=.89, brut=False):
    """Coupe l'inaudible et le silence de fin, arrondit les crêtes les plus folles, met à l'échelle."""
    x = filtre(x, 28)
    fort = np.flatnonzero(np.abs(x).max(1) > np.abs(x).max() * 10 ** (-62 / 20))
    x = x[:fort[-1] + 1 if len(fort) else 1].copy()
    f = min(int(.012 * SR), len(x))
    x[-f:] *= np.linspace(1, 0, f)[:, None]
    if brut:
        return x
    y = signal.resample_poly(x, 4, 1, axis=0)
    seuil = np.abs(y).max() * .72
    y = np.where(np.abs(y) > seuil, np.sign(y) * (seuil + (1 - np.exp(-(np.abs(y) - seuil) / (.28 * seuil))) * .28 * seuil), y)
    y = signal.resample_poly(y, 1, 4, axis=0)[:len(x)]
    return y / np.abs(signal.resample_poly(y, 4, 1, axis=0)).max() * crete


def fabriquer(nom, variation=0, brut=False, **ecoute):
    """Un son prêt à écrire. ecoute : oreille, place [x, y, z, angle], lent (dilatation du temps, 1 = vitesse réelle)."""
    s = Scene(nom, variation, **ecoute)
    RECETTES[nom](s)
    if ecoute.get("lent", 1) > 1:
        s.x = signal.resample_poly(s.x, 25, 21, axis=0)
    return finir(s.x, brut=brut)


def lire_fiche():
    return json.loads(FICHE.read_text("utf-8"))


def ecrire(chemin, x):
    with wave.open(str(chemin), "wb") as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def main(dossier, noms=()):
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    fiche = lire_fiche()["sons"]
    for nom in noms or fiche:
        for v in range(fiche[nom]["variations"]):
            x = fabriquer(nom, v)
            ecrire(dossier / f"{nom}{SUFFIXES[v]}.wav", x)
            print(f"{nom + SUFFIXES[v]:26s} {len(x) / SR:5.2f} s, crête {20 * np.log10(np.abs(x).max()):5.1f} dB, moyenne {20 * np.log10(np.sqrt((x * x).mean()) + 1e-9):6.1f} dB")


def tient(calcule, duree):
    """Sans les prises, un son est plus court : ses couches calculées couvrent au moins le tiers de la durée écrite, sans la dépasser."""
    return .35 * duree <= calcule <= 1.25 * duree + .05


def ecrire_fiche(verifier=False):
    """Les durées de la fiche sont celles des sons complets, prises comprises : elles ne s'écrivent jamais sans la banque."""
    if not verifier and not BANQUE:
        raise SystemExit("Les durées se mesurent sur les sons complets : donner le dossier des prises avec AELYRA_SONS")
    d = lire_fiche()
    if set(d["sons"]) != set(RECETTES):
        raise SystemExit(f"Sons sans recette ou recettes sans fiche : {sorted(set(d['sons']) ^ set(RECETTES))}")
    for nom, f in d["sons"].items():
        duree = len(fabriquer(nom)) / SR
        if BANQUE:
            f["duree"] = round(duree, 2)
        elif not tient(duree, f["duree"]):
            raise SystemExit(f"{nom} : {duree:.2f} s de couches calculées pour {f['duree']} s écrites dans design/vfx/sons.json")
    lignes = ",\n".join(f"    {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in d["sons"].items())
    texte = '{\n  "sens": ' + json.dumps(d["sens"], ensure_ascii=False) + ',\n  "sons": {\n' + lignes + "\n  }\n}\n"
    if not verifier:
        FICHE.write_text(texte, "utf-8")
    elif FICHE.read_text("utf-8") != texte:
        raise SystemExit("design/vfx/sons.json n'est plus à jour : relancer python tools/vfx/sons.py --fiche")
    else:
        print(f"{len(RECETTES)} sons, fiche à jour" + ("" if BANQUE else " (prises absentes : durées vérifiées de loin)"))


def commande(mots):
    if mots in (["--fiche"], ["--verifier"]):
        ecrire_fiche("--verifier" in mots)
    elif mots and not mots[0].startswith("-"):
        main(mots[0], mots[1:])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    import sons  # sous son vrai nom : les fichiers des autres armes se servent de ce module-là
    sons.commande(sys.argv[1:])
else:
    import sons_hache  # noqa: E402  chaque autre arme a son fichier, bâti avec les briques ci-dessus
    RECETTES |= sons_hache.RECETTES
