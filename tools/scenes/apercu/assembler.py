"""Assemble l'aperçu d'une scène : images, son, textes, générique.

    python tools/scenes/apercu/assembler.py <fiche.json> <textes.json> <images> <melange.wav> <polices> <sortie.mp4> [--de 0 --a 120]

Un récit s'écrit en italique ; une parole porte le nom de qui la dit.
La mention « aperçu hors d'Unreal » reste à l'écran du début à la fin.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

L, H, IPS = 1280, 720, 24
MENTION = "aperçu de mise en scène, hors d'Unreal : corps, décor et lumière d'essai"
CREME, AMBRE, GRIS = (234, 227, 212), (224, 170, 92), (112, 108, 100)


class Textes:
    def __init__(self, polices):
        p = Path(polices)
        self.f = {n: ImageFont.truetype(str(p / f"alegreya-latin-{f}-{s}.ttf"), t) for n, f, s, t in (("parole", 400, "normal", 30), ("recit", 400, "italic", 30), ("nom", 500, "normal", 24), ("petit", 400, "normal", 17), ("titre", 400, "normal", 68), ("carte", 400, "normal", 25))}

    def couper(self, d, texte, police, large):
        lignes, l = [], ""
        for m in texte.split():
            q = (l + " " + m).strip()
            if d.textlength(q, font=self.f[police]) > large and l:
                lignes.append(l)
                l = m
            else:
                l = q
        return lignes + [l]

    def bande(self, texte, nom=None):
        """Le texte du bas, sur une ou deux lignes."""
        i = Image.new("RGBA", (L, 92), (0, 0, 0, 0))
        d = ImageDraw.Draw(i)
        police = "parole" if nom else "recit"
        marge = d.textlength(nom + "  ", font=self.f["nom"]) if nom else 0
        ls = self.couper(d, texte, police, 1060 - marge)
        y = 46 - 18 * len(ls)
        for k, l in enumerate(ls):
            w = d.textlength(l, font=self.f[police])
            x = (L - w + marge) / 2
            d.text((x, y + 36 * k), l, font=self.f[police], fill=CREME)
            if nom and k == 0:
                d.text((x - marge, y + 5), nom, font=self.f["nom"], fill=AMBRE)
        return i


def texte_a(fiche, textes, t, voie):
    """(texte, nom) à l'instant t, ou None."""
    for l in reversed(fiche["lignes"]):
        if l.get("si", {}).get("voie", voie) != voie:
            continue
        ph = textes[l["ligne"]]["phrases"]
        vus = [ph[k] for k, (a, b) in enumerate(l["phrases"]) if a <= t < b and k < len(ph)]
        if vus:
            return (" ".join(vus), textes[l["ligne"]].get("nom"))
    return None


def main():
    q = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    q.add_argument("fiche")
    q.add_argument("textes")
    q.add_argument("images")
    q.add_argument("son")
    q.add_argument("polices")
    q.add_argument("sortie")
    q.add_argument("--de", type=float, default=0.)
    q.add_argument("--a", type=float)
    q.add_argument("--voie", default="kwang")
    q.add_argument("--qualite", type=int, default=19)
    a = q.parse_args()
    fiche = json.loads(Path(a.fiche).read_text("utf-8")) | json.loads(Path(a.textes).read_text("utf-8"))
    fin = a.a or fiche["duree"]
    entier = a.a is None
    tx = Textes(a.polices)
    textes = fiche["textes"]
    queue, carte = (2., 7.) if entier else (0., 0.)
    total = fin - a.de + queue + carte
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{L}x{H}", "-r", str(IPS), "-i", "-", "-ss", str(a.de), "-t", str(total), "-i", a.son,
           "-map", "0:v", "-map", "1:a", "-af", f"apad,atrim=0:{total}", "-c:v", "libx264", "-preset", "slow", "-crf", str(a.qualite), "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "224k", "-movflags", "+faststart",
           "-metadata", "comment=" + MENTION, a.sortie]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    cache, manque, dernier = {}, 0, None
    mention = Image.new("RGBA", (L, 30), (0, 0, 0, 0))
    d = ImageDraw.Draw(mention)
    d.text((L - 22 - d.textlength(MENTION, font=tx.f["petit"]), 2), MENTION, font=tx.f["petit"], fill=GRIS)
    titre = Image.new("RGBA", (L, 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(titre)
    d.text(((L - d.textlength(fiche["titre"], font=tx.f["titre"])) / 2, 10), fiche["titre"], font=tx.f["titre"], fill=(240, 232, 214))
    generique = Image.new("RGB", (L, H))
    d = ImageDraw.Draw(generique)
    bruits = Path(a.son).with_name("credits.json")
    lignes = list(fiche["generique"])
    if bruits.exists():
        lignes += [f"Bruit : « {c['titre']} », {c['auteur']}, {c['licence']}, son transformé." for c in json.loads(bruits.read_text("utf-8"))["bruits"] if c["obligatoire"]]
    y = 110
    for l in lignes:
        for k in tx.couper(d, l, "carte", 1040) if l else [""]:
            d.text(((L - d.textlength(k, font=tx.f["carte"])) / 2, y), k, font=tx.f["carte"], fill=CREME)
            y += 34
    for n in range(round(a.de * IPS), round((a.de + total) * IPS)):
        t = n / IPS
        page = Image.new("RGB", (L, H))
        if t < fin + queue:
            f = Path(a.images) / f"{min(n, round(fin * IPS) - 1):05d}.jpg"
            if f.exists():
                dernier = Image.open(f).convert("RGB")
                if dernier.size[0] != L:
                    dernier = dernier.resize((L, round(dernier.size[1] * L / dernier.size[0])), Image.LANCZOS)
            else:
                manque += 1
            if dernier:
                vue = dernier
                if t > fin:
                    vue = Image.fromarray((np.asarray(vue) * max(0, 1 - (t - fin) / 1.4)).astype(np.uint8))
                page.paste(vue, (0, (H - vue.size[1]) // 2))
            g = fiche["titre_a"]
            k = min(1, max(0, (t - g[0]) / 1.2)) * min(1, max(0, (g[1] - t) / .8))
            if k > 0:
                m = titre.copy()
                m.putalpha(m.getchannel("A").point(lambda v: int(v * k)))
                page.paste(m, (0, 430), m)
            page.paste(mention, (0, 34), mention)
            s = texte_a(fiche, textes, t, a.voie)
            if s:
                if s not in cache:
                    cache[s] = tx.bande(*s)
                page.paste(cache[s], (0, H - 92), cache[s])
        elif entier:
            k = min(1, (t - fin - queue) / .8) * min(1, max(0, (fin + queue + carte - t) / .8))
            page = Image.fromarray((np.asarray(generique) * k).astype(np.uint8))
        ff.stdin.write(np.asarray(page).tobytes())
    ff.stdin.close()
    r = ff.wait()
    print(f"{a.sortie} : {total:.1f} s, {manque} images absentes")
    return r


if __name__ == "__main__":
    sys.exit(main())
