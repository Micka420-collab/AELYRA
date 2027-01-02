"""Mélange les sons d'attaque d'une scène, pour la bande d'un aperçu filmé.

    node tools/vfx/filmer.mjs page.html film.json --sons evenements.json      les sons que l'image déclenche vraiment
    python tools/vfx/mixer.py sortie.wav evenements.json

La partition vient des fiches jouées par le moteur : aucun instant n'est recopié à la main, l'image et le son ne peuvent
pas se décaler. L'oreille est à la caméra de chaque plan.

Au ralenti rien n'est étiré après coup : chaque son est recalculé avec ses événements espacés, donc les attaques
restent nettes, et l'ensemble descend un peu. Le lieu répond : dix pierres dressées renvoient chacune un écho,
placé par sa distance. Avant chaque coup, les queues des sons précédents s'effacent.
"""
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np
from scipy import ndimage, signal

import sons
from sons import CELERITE, SR

# Les dix pierres dressées du décor de l'aperçu (apercu/scene.js, DECOR) : x, y, échelle.
PIERRES_DRESSEES = ((-5.2, -5.6, 1.05), (-1.6, -7.9, .9), (2.3, -7.2, 1.12), (6.2, -6.1, .95), (8.8, -2.6, 1.1), (9.6, 2.4, .8), (-8.8, -1.8, 1.15), (4.4, -10.5, 1.35), (-4.6, -10.8, 1.25), (11.6, -6.6, 1.3))
BANDES = ((20, 80), (80, 250), (250, 800), (800, 2500), (2500, 6000), (6000, 12000), (12000, 20000))
EQUILIBRE = (-3.6, -4.0, -13.2, -17.5, -14.7, -13.9, -18.8)  # parts visées, en dB sous le total
VOLUME, CRETE = -15.2, -1.  # LUFS et dBTP
ECRASE = -3.   # dB : au-delà, le limiteur aplatirait les grands coups ; le volume s'arrête avant


def lire_partition(chemin):
    """Traduit les événements exportés par filmer.mjs : place de chaque recette, coups qui effacent, silences voulus."""
    d, fiche = json.loads(Path(chemin).read_text("utf-8")), sons.lire_fiche()["sons"]
    inconnus = sorted({s[0] for s in d["sons"]} - set(fiche))
    if inconnus:
        raise SystemExit(f"Sons joués par la scène mais absents de design/vfx/sons.json : {inconnus}")
    joues, coups = [], []

    def lieu_de(acteur, t):
        """Où se tient un acteur à cet instant : les bonds et les percées le déplacent."""
        x, y, z, angle = d["acteurs"][acteur]
        trajet = d.get("trajets", {}).get(acteur)
        return [*(np.interp(t, *(np.array(trajet).T[[0, k]])) for k in (1, 2, 3)), angle] if trajet else [x, y, z, angle]

    for nom, quand, force, place in d["sons"]:
        f = fiche[nom]
        action = max((a for a in d["actions"] if a["t"] <= quand + 1e-6), key=lambda a: (nom.startswith(a["technique"] + "_"), a["t"]))
        qui, repere = lieu_de(action["qui"], quand), f.get("repere", "joueur")
        if repere == "cible":  # celui qui se tient là : un coup peut en toucher plusieurs
            autres = [lieu_de(a, quand) for a in d["acteurs"] if a != action["qui"]]
            ici = min(autres, key=lambda a: np.hypot(a[0] - place[0], a[1] - place[1])) if autres else qui
        else:
            ici = [*place, qui[3]] if repere == "contact" else qui
        joues.append([nom, quand, force, ici])
        if "garde" in f:
            coups.append([quand, f["garde"]])
    return {"plans": [[s["de"], s["a"], s["vitesse"], s["oreille"]] for s in d["segments"]], "sons": joues, "coups": coups, "vides": d.get("silences", []), "departs": [a["t"] for a in d["actions"]]}


def lieu(place, oreille):
    """Réponse du lieu pour une source : un écho par pierre dressée, puis une queue courte et sombre."""
    o, p = sons.Oreille(*oreille), np.array(place[:3], float) + (0, 0, .4)
    direct = np.linalg.norm(p - o.p)
    h = np.zeros((int(.95 * SR), 2))
    for x, y, e in PIERRES_DRESSEES:
        q = np.array([x, y, 1.1 * e])
        d1, (d2, cote) = np.linalg.norm(p - q), o.ecouter(q)
        k, a = int((d1 + d2 - direct) / CELERITE * SR), (cote * .9 + 1) * np.pi / 4
        g = 1.15 * e * direct / (d1 * d2)
        for i, (d, f) in enumerate(((0, 1), (31, -.5), (77, .35), (140, -.25))):  # face rugueuse : l'écho s'étale
            h[k + d + 7 * i] += np.array([np.cos(a), np.sin(a)]) * g * f
    h = sons.filtre(h, 240, 5200, 1)
    t = np.arange(len(h)) / SR
    r = np.random.default_rng(7)
    q = sons.filtre(r.standard_normal((len(h), 2)), 260, 2600, 1) * (np.exp(-t / .11) * np.minimum(np.maximum(t - .022, 0) / .03, 1))[:, None]
    return h + q / np.sqrt((q * q).sum(0)) * .045


def fondu(n, points):
    """Enveloppe par points (seconde, gain), lisse."""
    t = np.arange(n) / SR
    return np.interp(t, *zip(*points))


def monter(p):
    fiche, total = sons.lire_fiche()["sons"], []
    for de, a, vitesse, oreille in p["plans"]:
        duree, lent = (a - de) / vitesse, 1 / vitesse
        bus, joues = np.zeros((int(round(duree * SR)), 2)), Counter()
        en_cours = max((t for t in p["departs"] if t <= de), default=de)  # un plan qui s'ouvre au milieu d'une attaque l'entend depuis là
        for nom, quand, force, place in p["sons"]:
            if quand < min(de - .06, en_cours) or quand >= a:
                continue
            variation = joues[nom] % fiche[nom]["variations"]  # trois corps touchés ne sonnent pas trois fois pareil
            joues[nom] += 1
            x = sons.fabriquer(nom, variation, oreille=oreille, place=place, lent=lent) * force
            if vitesse < 1 and fiche[nom]["famille"] in ("geste", "matiere"):
                x = x * .8
            echo = lieu(place if any(place[:3]) else (1., 0, .6), oreille)
            x = np.concatenate([x, np.zeros((len(echo), 2))])
            x += np.stack([signal.fftconvolve(x.mean(1), echo[:, c])[:len(x)] for c in (0, 1)], 1)
            k = int(round((quand - de) * lent * SR))
            if k < 0:
                x, k = x[-k:].copy(), 0
                x[:480] *= np.linspace(0, 1, 480)[:, None]
            x = x[:len(bus) - k]
            t0 = k / SR
            for coup, garde in p["coups"]:
                c = (coup - de) * lent
                if coup > quand + .02 and c > t0:
                    x = x * fondu(len(x), [(-1, 1), (c - t0 - .030, 1), (c - t0 - .004, garde * .5), (c - t0 + .03, garde * .5), (c - t0 + .22, garde)])[:, None]
            for v0, v1, reste in p["vides"]:  # silence voulu : seuls les sons nés pendant ce silence passent
                v0, v1 = ((v - de) * lent - t0 for v in (v0, v1))
                if v0 > 0:
                    x = x * fondu(len(x), [(-1, 1), (v0, 1), (v0 + .006, reste), (max(v1, v0 + .007), reste)])[:, None]
            bus[k:k + len(x)] += x
        bus[-2400:] *= np.linspace(1, 0, 2400)[:, None]
        total.append(bus)
    return np.concatenate(total)


# ---- finition
def parts(x):
    f, p = signal.welch(x.mean(1), SR, nperseg=8192)
    return np.array([10 * np.log10(p[(f >= a) & (f < b)].sum() / p.sum() + 1e-12) for a, b in BANDES])


def corriger(x, ecart, limite=4.):
    """Applique une correction par bande (dB), douce et à phase minimale : ni retard, ni son avant l'attaque."""
    n, f = 8192, np.fft.rfftfreq(8192, 1 / SR)
    g = np.interp(np.log2(np.maximum(f, 10)), np.log2([np.sqrt(a * b) for a, b in BANDES]), np.clip(ecart, -limite, limite)) / 20 * np.log(10)
    c = np.fft.irfft(g, n)  # du module à la phase minimale, par le cepstre
    c[1:n // 2] *= 2
    c[n // 2 + 1:] = 0
    return signal.fftconvolve(x, np.fft.irfft(np.exp(np.fft.rfft(c)), n)[:, None], axes=0)[:len(x)]


def niveau(x):
    """Volume perçu intégré, en LUFS (recommandation UIT-R BS.1770-4)."""
    y = signal.lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], x, axis=0)
    y = signal.lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], y, axis=0)
    n, pas = int(.4 * SR), int(.1 * SR)
    e = np.array([(y[i:i + n] ** 2).mean(0).sum() for i in range(0, max(len(y) - n, 1), pas)])
    l = -.691 + 10 * np.log10(e + 1e-12)
    m = l > -70
    m &= l > -.691 + 10 * np.log10(e[m].mean()) - 10
    return -.691 + 10 * np.log10(e[m].mean())


def limiter(x, crete=CRETE, relache=.060, bloc=24):
    """Limiteur en crête vraie : mesure quatre fois plus fine, anticipe de 1,5 ms, puis relâche doucement."""
    seuil = 10 ** ((crete - .1) / 20)
    y = np.abs(signal.resample_poly(x, 4, 1, axis=0)).max(1)
    n = len(x) // bloc + 1
    y = np.pad(y, (0, n * bloc * 4 - len(y))).reshape(n, -1).max(1)
    voulu = np.minimum(1, seuil / np.maximum(y, 1e-9))
    voulu = ndimage.minimum_filter1d(voulu, 5)
    g, a, k = np.empty(n), 1., 1 - np.exp(-bloc / SR / relache)
    for i, v in enumerate(voulu):
        a = v if v < a else a + (v - a) * k
        g[i] = a
    g = ndimage.uniform_filter1d(ndimage.minimum_filter1d(g, 3), 3)
    return x * np.interp(np.arange(len(x)), (np.arange(n) + .5) * bloc, g)[:, None], float(20 * np.log10(g.min()))


def ecreter(x, seuil):
    """Arrondit les pointes au-dessus du seuil : quelques dixièmes de milliseconde, inaudible, mais il faut moins limiter."""
    y = signal.resample_poly(x, 4, 1, axis=0)
    a = np.abs(y)
    y = np.where(a > seuil, np.sign(y) * seuil * (1 + np.tanh((a / seuil - 1) * 1.4) / 1.4 * .5), y)
    return signal.resample_poly(y, 1, 4, axis=0)[:len(x)]


def tasser(x):
    """Resserre graves et aigus séparément : un grave fort ne vient jamais salir un craquement."""
    bas = signal.sosfiltfilt(signal.butter(2, 170, fs=SR, output="sos"), x, axis=0)
    grave, _ = limiter(bas, -3.6, .110)
    return grave + ecreter(x - bas, .66)


def finir(x):
    """Rapproche l'équilibre graves-aigus de la cible, mesuré après resserrage, puis amène au volume voulu sans écraser les coups."""
    x, gain, ecart = sons.filtre(x, 28), 1., np.zeros(len(BANDES))
    for tour in range(12):  # tout se tient : le volume dépend du limiteur, qui dépend de l'équilibre
        y, baisse = limiter(tasser(corriger(x, ecart) * gain))
        if tour == 11:
            break
        gain *= 10 ** (min(VOLUME - niveau(y), baisse - ECRASE) / 20 * .8)
        if tour < 7:
            ecart += (np.array(EQUILIBRE) - parts(y)) * .5
            ecart -= ecart[:2].mean()
    vraie = np.abs(signal.resample_poly(y, 4, 1, axis=0)).max()
    return y * min(1, 10 ** (CRETE / 20) / vraie), baisse


def main(sortie, partition):
    x, baisse = finir(monter(lire_partition(partition)))
    sons.ecrire(sortie, x)
    print(f"{sortie} : {len(x) / SR:.2f} s, {niveau(x):.1f} LUFS, limiteur au plus {baisse:.1f} dB, parts {[round(float(v), 1) for v in parts(x)]}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
