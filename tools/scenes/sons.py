"""Les bruits d'une scène : du papier à l'oreille.

    python tools/scenes/sons.py <fiche des sons> <dossier des sons> <sortie> [--corps <dossier>] [--musique <dossier>]

La fiche dit quel geste sonne, quand, où et à quel niveau. L'outil en tire :
  - une piste WAV par famille de gestes, à poser au même instant zéro que la musique (ce que le jeu charge) ;
    avec --corps, ces pistes sont entendues depuis les caméras de la scène, sinon tout est à un mètre de l'oreille ;
  - evenements.json, la liste de chaque son joué, avec sa prise, sa place et son niveau ;
  - CREDITS.md et credits.json : d'où vient chaque enregistrement. Un son sans licence connue arrête tout ;
  - avec --musique, le mélange de l'aperçu.

Un « coup » est un geste. Une « volée » est une foule de petits gestes : nombre, durée, et la loi qui les range.
Le niveau est celui des cent millisecondes les plus fortes, à un mètre. Le hasard part d'une graine : deux calculs donnent le même son.
"""
import argparse
import json
import math
import sys
import zlib
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

FE = 48000
SILENCE = 1e-9
LICENCES = {"CC0-1.0": "CC0 1.0", "PDM-1.0": "domaine public", "CC-BY-3.0": "CC BY 3.0", "CC-BY-4.0": "CC BY 4.0"}      # les seules admises


def db(x):
    return 10 ** (x / 20)


def lire(chemin):
    fe, x = wavfile.read(chemin)
    if fe != FE:
        raise ValueError(f"{chemin} : {fe} Hz, attendu {FE}")
    x = x.astype(np.float64) / (1 << 31 if x.dtype == np.int32 else 1 << 15 if x.dtype == np.int16 else 1)
    return x if x.ndim == 2 else x[:, None]


def ponderer(x):
    """Ce que l'oreille retient : pondération K de la norme BS.1770."""
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1., -1.69065929318241, .73248077421585]
    b2, a2 = [1., -2., 1.], [1., -1.99004745483398, .99007225036621]
    return signal.lfilter(b2, a2, signal.lfilter(b1, a1, x, axis=0), axis=0)


def niveau(x, duree=.1):
    """Le niveau des « duree » secondes les plus fortes, en dB."""
    y = (ponderer(x) ** 2).mean(1)
    n = min(int(duree * FE), len(y))
    s = np.concatenate([[0], np.cumsum(y)])
    return 10 * math.log10(max((s[n:] - s[:-n]).max() / n, SILENCE ** 2))


def sonie(x):
    """Sonie intégrée, avec les deux portes de la norme."""
    y = (ponderer(x) ** 2).sum(1)
    n, p = int(.4 * FE), int(.1 * FE)
    s = np.concatenate([[0], np.cumsum(y)])
    b = (s[n::p] - s[:-n:p]) / n if len(y) >= n else np.array([y.mean()])
    b = b[b > 10 ** ((-70 + .691) / 10)]
    if not len(b):
        return -70.
    b = b[b > b.mean() * .1]
    return -.691 + 10 * math.log10(b.mean())


def crete(x):
    return 20 * math.log10(max(np.abs(signal.resample_poly(x, 4, 1, axis=0)).max(), SILENCE))


class Banque:
    """Les prises rangées par famille : « dossier/nom » donne nom_01.wav, nom_02.wav… ou nom.wav."""

    def __init__(self, racine):
        self.racine = Path(racine)

    @lru_cache(None)
    def prises(self, famille):
        dossier, nom = famille.rsplit("/", 1)
        if not all(c.isalnum() or c in "_-" for c in nom) or ".." in dossier:
            raise ValueError(f"famille illisible : {famille}")
        r = sorted((self.racine / dossier).glob(nom + "_[0-9]*.wav")) or sorted((self.racine / dossier).glob(nom + ".wav"))
        if not r:
            raise FileNotFoundError(f"aucune prise pour {famille} dans {self.racine}")
        return r

    @lru_cache(None)
    def catalogue(self, dossier):
        return {x["fichier"]: x for x in json.loads((self.racine / dossier / "catalogue.json").read_text("utf-8"))["sons"]}

    def origines(self, chemin):
        """(titre, auteur, licence, page) de chaque enregistrement dont vient une prise : un son composé en a plusieurs, chacun a son auteur."""
        x = self.catalogue(str(chemin.parent.relative_to(self.racine))).get(chemin.name) or {}
        r = []
        for c in [x, *(x.get("couches") or [])]:
            if c.get("licence") not in LICENCES or not all(c.get(k) for k in ("titre", "auteur", "page")):
                raise ValueError(f"{chemin.name} : origine ou licence inconnue, ce son ne peut pas servir")
            r.append((c["titre"], c["auteur"], c["licence"], c["page"]))
        return list(dict.fromkeys(r))

    @lru_cache(256)
    def son(self, chemin, vitesse, grave, aigu, debut, garde, monte, tombe):
        x = lire(chemin)
        x = x[int(debut * FE):]
        if garde:
            x = x[:int((garde + tombe) * FE)]
        if abs(vitesse - 1) > .004:
            x = signal.resample_poly(x, 200, max(1, round(200 * vitesse)), axis=0)
        if grave:
            x = signal.sosfilt(signal.butter(2, min(grave, FE * .45), fs=FE, output="sos"), x, axis=0)
        if aigu:
            x = signal.sosfilt(signal.butter(2, aigu, "high", fs=FE, output="sos"), x, axis=0)
        e = np.ones(len(x))
        m, d = min(int(monte * FE), len(x)), min(int(tombe * FE), len(x))
        if m:
            e[:m] *= np.linspace(0, 1, m) ** 2
        if d:
            e[-d:] *= np.linspace(1, 0, d) ** 2
        x = x * e[:, None]
        return x / db(niveau(x)) if len(x) else x


LOIS = {
    "egal": lambda u: u,
    "debut": lambda u: u ** 2.2,            # serré au départ, puis de plus en plus rare
    "fin": lambda u: 1 - (1 - u) ** 2.2,
    "milieu": lambda u: .5 + .5 * np.sign(u - .5) * np.abs(2 * u - 1) ** 1.8,
}


def deplier(fiche, banque):
    """Chaque geste et chaque volée deviennent une suite de sons : [{t, piste, son, prise, niveau, vitesse, lieu…}]."""
    out = []
    commun = ("grave", "aigu", "debut", "garde", "monte", "tombe")
    for rang, c in enumerate(fiche["gestes"]):
        g = np.random.default_rng(zlib.crc32(f"{fiche['id']}:{rang}:{c['son']}".encode()))
        instants = []
        if "quand" in c:
            instants = list(c["quand"]) if isinstance(c["quand"], list) else [c["quand"]]
        places = c.get("places")                # [[instant, x, y, z], …] : chaque son a le sien
        if places:
            instants = [p[0] for p in places]
        if "rythme" in c:                       # [début, fin, période]
            a, b, p = c["rythme"]
            instants += [a + k * p for k in range(int(math.floor((b - a) / p + 1e-6)) + 1)]
        n, dans = c.get("nombre", 1), c.get("dans", 0.)
        prises = banque.prises(c["son"])
        avant = -1
        for j, t0 in enumerate(instants):
            u = np.sort(LOIS[c.get("loi", "egal")]((np.arange(n) + g.random(n)) / n)) if dans else np.zeros(n)
            for k in range(n):
                i = int(c["prise"]) - 1 if "prise" in c else int(g.integers(len(prises)))
                if i == avant and len(prises) > 1 and "prise" not in c:
                    i = (i + 1) % len(prises)          # jamais deux fois la même prise de suite
                avant = i
                v = c.get("vitesse", 1.)
                v = v if not isinstance(v, list) else v[0] + (v[1] - v[0]) * g.random()
                e = {"t": round(float(t0 + u[k] * dans + c.get("flou", 0.) * (g.random() - .5)), 4), "piste": c["piste"], "son": c["son"], "prise": i + 1,
                     "niveau": round(float(c["niveau"] + c.get("pente", 0.) * u[k] + c.get("jeu", 2.) * (g.random() - .5)), 2), "vitesse": round(float(v), 2), "lieu": c.get("lieu")}
                e.update({q: c[q] for q in commun if q in c})
                if places:
                    e["place"] = places[j][1:]
                if "autour" in c:
                    a = g.random() * 2 * math.pi
                    d = c["autour"] * math.sqrt(g.random())
                    e["ecart"] = [round(d * math.cos(a), 2), round(d * math.sin(a), 2), 0.]
                out.append(e)
    out.sort(key=lambda e: (e["t"], e["piste"]))
    return out


def courbe(cles, n):
    k = np.array(cles, float)
    return np.interp(np.arange(n) / FE, k[:, 0], k[:, 1])


def boucle(x, n, fondu=1.5):
    """Étire un fond sonore jusqu'à n échantillons, chaque reprise fondue dans la précédente."""
    f = min(int(fondu * FE), len(x) // 3)
    r = np.zeros((n + len(x), x.shape[1]))
    a, d = np.sin(np.linspace(0, math.pi / 2, f))[:, None], np.cos(np.linspace(0, math.pi / 2, f))[:, None]
    i = 0
    while i < n:
        y = x.copy()
        if i:
            y[:f] *= a
        y[-f:] *= d
        r[i:i + len(y)] += y
        i += len(y) - f
    return r[:n]


def quai(graine=813, duree=2.2):
    """La réponse du quai : les façades renvoient deux ou trois claquements, puis l'air se referme. Rien d'autre qu'un calcul."""
    g = np.random.default_rng(graine)
    n = int(duree * FE)
    t = np.arange(n) / FE
    r = np.zeros((n, 2))
    for cote in (0, 1):
        q = g.standard_normal(n) * np.exp(-t * 6.91 / 1.5) * (1 - np.exp(-t / .03))
        q = signal.sosfilt(signal.butter(1, [180, 3800], "band", fs=FE, output="sos"), q)
        r[:, cote] += q * .05
    for ms, force, pan in ((23, .32, .3), (41, .24, -.5), (67, .30, .7), (96, .20, -.2), (131, .17, .5), (188, .11, -.6), (262, .08, .2)):
        k = int(ms * FE / 1000)
        for cote, p in ((0, (1 - pan) / 2), (1, (1 + pan) / 2)):
            r[k:k + 96, cote] += force * math.sqrt(p) * np.hanning(96) * .12
    return r / math.sqrt((r ** 2).sum() / 2)


class Oreille:
    """Ce que la caméra entend : plus loin, plus doux et plus sourd ; à gauche, à gauche."""

    def __init__(self, fiche_scene, corps):
        sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent / "apercu")]
        import arrivee
        import cameras
        from acteur import Acteur
        self.sc = arrivee.Scene(fiche_scene)

        @lru_cache(None)
        def charge(nom):
            q = np.load(Path(corps) / f"{nom.replace(' ', '_')}.npz", allow_pickle=False)
            return Acteur({str(o): v.astype(float) for o, v in zip(q["os"], q["j"])})
        self.cad = cameras.Cadreur(self.sc, charge)

    def lieu(self, nom, t):
        if nom == "voile":
            return self.sc.voile(t)
        return np.asarray(self.cad.ancre(nom, t)[0], float)

    def entendre(self, p, t):
        """(gain gauche, gain droite, coupure en Hz) d'un son placé en p à l'instant t."""
        o, v, _ = self.cad(t)
        d = p - o
        r = float(np.linalg.norm(d))
        av = (v - o) * [1, 1, 0]
        av /= np.linalg.norm(av) + 1e-9
        dr = np.array([-av[1], av[0], 0])           # y vers le sud : la droite de qui regarde l'est est au sud
        pan = .75 * float(d @ dr) / (r + .6)
        k = db(-20 * .62 * math.log10(max(r, .8)))
        a = (pan + 1) * math.pi / 4
        return k * math.cos(a) * 1.414, k * math.sin(a) * 1.414, 17000 / (1 + r / 22)


def monter(fiche, racine, oreille=None):
    """Rend (pistes : nom → stéréo, événements). Sans oreille : des pistes neutres pour le jeu ; avec : le point de vue de la caméra."""
    banque = Banque(racine)
    n = int(fiche["duree"] * FE)
    pistes = {p: np.zeros((n, 2)) for p in fiche["pistes"]}
    ev = deplier(fiche, banque)
    for e in ev:
        x = banque.son(banque.prises(e["son"])[e["prise"] - 1], e["vitesse"], e.get("grave", 0), e.get("aigu", 0), e.get("debut", 0.), e.get("garde", 0.), e.get("monte", 0.), e.get("tombe", .02))
        i = int(e["t"] * FE)
        if i < 0 or i >= n or not len(x):
            continue
        g, d = 1., 1.
        y = x if x.shape[1] == 2 else np.repeat(x, 2, 1)
        if oreille and (e.get("lieu") or "place" in e):
            p = np.array(e["place"]) if "place" in e else oreille.lieu(e["lieu"], e["t"]) + np.array(e.get("ecart", [0, 0, 0]))
            g, d, fc = oreille.entendre(p, e["t"])
            y = np.repeat(x.mean(1, keepdims=True), 2, 1)
            if fc < 15000:
                y = signal.sosfilt(signal.butter(1, fc, fs=FE, output="sos"), y, axis=0)
        m = min(len(y), n - i)
        pistes[e["piste"]][i:i + m] += y[:m] * [g * db(e["niveau"]), d * db(e["niveau"])]
    for b in fiche["fonds"]:
        x = lire(banque.prises(b["son"])[b.get("prise", 1) - 1])
        x = x if x.shape[1] == 2 else np.repeat(x, 2, 1)
        x = np.roll(x, -int(b.get("debut", 0) * FE), 0)
        if b.get("vitesse", 1) != 1:
            x = signal.resample_poly(x, 200, round(200 * b["vitesse"]), axis=0)
        for cle, sens in (("grave", "low"), ("aigu", "high")):
            if b.get(cle):
                x = signal.sosfiltfilt(signal.butter(2, b[cle], sens, fs=FE, output="sos"), x, axis=0)
        x = x / db(sonie(x))
        pistes[b["piste"]] += boucle(x, n) * db(courbe(b["niveau"], n))[:, None]
    ir = quai()
    for nom, p in fiche["pistes"].items():
        if p.get("quai"):
            x = pistes[nom]
            w = np.stack([signal.fftconvolve(x[:, c], ir[:, c])[:n] for c in (0, 1)], 1)
            pistes[nom] = x + w * db(p["quai"])
    return pistes, ev


def credits(fiche, ev, banque):
    """Chaque enregistrement une fois, avec les sons qu'on en a tirés."""
    d = {}
    for famille, prise in {(e["son"], e["prise"]) for e in ev} | {(b["son"], b.get("prise", 1)) for b in fiche["fonds"]}:
        c = banque.prises(famille)[prise - 1]
        for q in banque.origines(c):
            d.setdefault(q, set()).add(c.stem)
    return [dict(titre=t, auteur=a, licence=LICENCES[l], page=p, obligatoire=l.startswith("CC-BY"), sons=sorted(s)) for (t, a, l, p), s in sorted(d.items(), key=lambda x: (not x[0][2].startswith("CC-BY"), x[0][1].lower(), x[0][3]))]


def limiter(x, plafond=-1.):
    """Retient les crêtes sans les casser : le gain baisse avant qu'elles arrivent."""
    c = db(plafond)
    pic = np.abs(signal.resample_poly(x, 4, 1, axis=0)).max(1)
    pic = pic[:len(x) * 4].reshape(-1, 4).max(1)
    g = np.minimum(1, c / np.maximum(pic, SILENCE))
    f = int(.004 * FE)
    from scipy.ndimage import minimum_filter1d
    g = minimum_filter1d(g, 2 * f + 1)
    g = np.convolve(np.pad(g, (f, f), mode="edge"), np.hanning(2 * f + 1) / np.hanning(2 * f + 1).sum(), "valid")
    return x * g[:, None]


def ecrire(chemin, x):
    g = np.random.default_rng(1)
    y = x * 32767 + g.random(x.shape) - g.random(x.shape)
    wavfile.write(chemin, FE, np.clip(np.round(y), -32768, 32767).astype(np.int16))


def controler(fiche, scene, ev):
    """Ce que l'histoire interdit d'entendre. Rend la liste des fautes."""
    fin = scene["arret"]
    fautes = []
    for a, b, quoi in fiche.get("silences", []):
        for e in ev:
            if a <= e["t"] < b and e["piste"] not in quoi:
                fautes.append(f"{e['son']} sonne à {e['t']} s, dans le silence de {a} à {b} s")
    for e in ev:
        if fin - fiche["sans_annonce"] <= e["t"] < fin and e.get("annonce"):
            fautes.append(f"{e['son']} annonce le treizième coup à {e['t']} s")
    return fautes


def main():
    q = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    q.add_argument("fiche")
    q.add_argument("sons")
    q.add_argument("sortie")
    q.add_argument("--musique")
    q.add_argument("--corps")
    q.add_argument("--gain", type=float, default=4., help="dB ajoutés au mélange de l'aperçu")
    a = q.parse_args()
    fiche = json.loads(Path(a.fiche).read_text("utf-8"))
    for c in fiche["gestes"]:
        if "source" in c:                       # un fichier voisin donne l'instant et la place de chaque son
            fichier, cle = c["source"]
            c["places"] = json.loads(Path(a.fiche).with_name(fichier).read_text("utf-8"))[cle]
    chemin_scene = Path(a.fiche).with_name(fiche["scene"] + ".json")
    scene = json.loads(chemin_scene.read_text("utf-8"))
    s = Path(a.sortie)
    s.mkdir(parents=True, exist_ok=True)
    pistes, ev = monter(fiche, a.sons, Oreille(scene, a.corps) if a.corps else None)
    fautes = controler(fiche, scene, ev)
    for f in fautes:
        print("FAUTE", f)
    (s / "evenements.json").write_text(json.dumps({"schema_version": 1, "scene": fiche["scene"], "evenements": ev}, ensure_ascii=False, indent=0) + "\n", "utf-8")
    cr = credits(fiche, ev, Banque(a.sons))
    (s / "credits.json").write_text(json.dumps({"schema_version": 1, "scene": fiche["scene"], "bruits": cr}, ensure_ascii=False, indent=1) + "\n", "utf-8")
    (s / "CREDITS.md").write_text("# Crédits des bruits\n\n" + "".join(f"- « {c['titre']} », {c['auteur']}, {c['licence']}, {c['page']}." + (" Crédit obligatoire ; son transformé (coupé, filtré, ralenti ou mixé)." if c["obligatoire"] else "") + "\n" for c in cr), "utf-8")
    print(f"{len(ev)} sons joués, {len(cr)} enregistrements, {sum(c['obligatoire'] for c in cr)} à créditer")
    for nom in pistes:
        pistes[nom] = pistes[nom] * db(fiche["pistes"][nom].get("gain", 0.))
        x = limiter(pistes[nom])
        ecrire(s / f"{scene['id']}_bruits_{nom}.wav", x)
        print(f"{nom:10s} {sonie(x):6.1f} LUFS  crête {crete(pistes[nom]):5.1f} dBTP, écrite à {crete(x):5.1f}")
    if fautes or not a.musique:
        return 1 if fautes else 0
    n = int(fiche["duree"] * FE)
    bruits = sum(pistes.values())
    # la musique a ses propres crédits, à côté d'elle ou dans le dossier du dessus : sans eux, elle ne part pas
    c = next((d / "CREDITS.md" for d in (Path(a.musique), Path(a.musique).parent) if (d / "CREDITS.md").exists()), None)
    if c is None:
        raise FileNotFoundError(f"{a.musique} : pas de CREDITS.md pour la musique")
    (s / "CREDITS-MUSIQUE.md").write_text(c.read_text("utf-8").replace("# Crédits\n", "# Crédits de la musique\n", 1), "utf-8")
    musique = np.zeros((n, 2))
    for f in sorted(Path(a.musique).glob("*.wav")):
        x = lire(f)
        m = min(n, len(x))
        y = x[:m] if x.shape[1] == 2 else np.repeat(x[:m], 2, 1)
        c = fiche.get("musique", {}).get(f.stem.rsplit("_", 1)[-1])
        musique[:m] += y * db(courbe(c, n))[:m, None] if c else y
    print(f"bruits {sonie(bruits):.1f} LUFS, musique {sonie(musique):.1f} LUFS")
    ecrire(s / f"{scene['id']}_musique.wav", limiter(musique))
    x = limiter((bruits + musique) * db(a.gain))
    ecrire(s / "melange.wav", x)
    print(f"mélange {sonie(x):.1f} LUFS, crête {crete(x):.1f} dBTP")
    for t0, t1, nom in ((0, 8, "ouverture"), (32, 48, "au large"), (72, 80, "avant le treizième"), (80, 81, "treizième"), (86, 88, "silence"), (88, 89, "le saut"), (106, 114, "flûte seule")):
        y = x[int(t0 * FE):int(t1 * FE)]
        print(f"  {nom:20s} {10 * math.log10(max((ponderer(y) ** 2).sum(1).mean(), 1e-12)) - .691:6.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
