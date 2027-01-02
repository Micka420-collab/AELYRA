"""Cartes peintes des lieux d'AELYRA : une carte d'atlas par zone et la grande carte d'Oréa.

    python3 tools/interface/art/cartes_zones.py --monde EXPORT --travail DOSSIER --sortie DOSSIER [--seul id,id]
    python3 tools/interface/art/cartes_zones.py --tampons planche.png

EXPORT est une copie du dépôt qui contient le générateur de monde (native/world, tools/world, design/data/world,
et design/data/world/ronde.json, présent à partir du commit 666c86e de la branche claude/project-thread-c3fkcv) :
    git archive origin/claude/project-thread-c3fkcv | tar -x -C EXPORT
Il sort T_UI_Carte_<zone>.png (512 x 512), T_UI_Carte_monde.png (2048 x 2048) et cartes.json ; --seul (zones ou
« monde ») ne refait que ces cartes et met cartes.json à jour. La grande carte demande environ 3 Go de mémoire.

Le script compile le générateur, le lance une fois dans --travail, puis peint à partir du vrai relief : hauteurs,
zones, sols, chemins, rivières, lieux, ruines, donjons, arches et arbres. Les lieux que le générateur ne connaît pas
sont peints d'après leur description et marqués "releve": false dans cartes.json.

Il ne faut que numpy et Pillow. Création originale, procédurale, sans ressource tierce : chaque arbre, mont, toit,
ruine ou portail est dessiné ici, trait par trait.
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

RACINE = Path(__file__).resolve().parents[3]
ENCRE = (42, 24, 14)
PARCHEMIN = np.array([236, 217, 184], np.float32) / 255
CREME = np.array([255, 244, 214], np.float32) / 255
SEPIA = np.array([120, 84, 52], np.float32) / 255
LANCZOS, BICUBIQUE = Image.Resampling.LANCZOS, Image.Resampling.BICUBIC


# ---------------------------------------------------------------- calcul

def mel(a, b, t):
    return a + (b - a) * t


def seuil(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def hexa(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255


def teinte(c, clair=0.0, sat=1.0):
    """Éclaircit (ou assombrit) une couleur 0-255 et règle sa saturation."""
    c = np.asarray(c, np.float32)
    g = c @ np.array([.3, .59, .11], np.float32)
    c = g + (c - g) * sat
    c = c + (np.array([255, 243, 212], np.float32) - c) * clair if clair > 0 else c + (np.array([34, 22, 34], np.float32) - c) * -clair
    return tuple(int(v) for v in np.clip(c, 0, 255))


def redim(a, taille, mode=BICUBIQUE):
    if a.ndim == 3:
        return np.stack([redim(a[..., i], taille, mode) for i in range(a.shape[2])], -1)
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize(taille, mode))


def _noyau(a, s):
    r = max(1, int(s * 2.6 + .5))
    k = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2)
    k = (k / k.sum()).astype(np.float32)
    for axe in (0, 1):
        p = np.pad(a, [(r, r) if i == axe else (0, 0) for i in range(a.ndim)], mode="edge")
        n = a.shape[axe]
        a = sum(k[i] * (p[i:i + n] if axe == 0 else p[:, i:i + n]) for i in range(2 * r + 1))
    return a


def flou(a, s):
    """Flou gaussien ; les grands rayons passent par une image réduite."""
    a = a.astype(np.float32)
    if s < .3:
        return a
    f = int(s / 2.2)
    if f < 2:
        return _noyau(a, s)
    h, w = a.shape[:2]
    petit = redim(a, (max(4, w // f), max(4, h // f)), Image.Resampling.BOX)
    return redim(_noyau(petit, s / f), (w, h))


def bruit(rng, forme, maille, octaves=1):
    """Bruit lisse, à peu près entre -1 et 1. `maille` en pixels."""
    h, w = forme
    total, amp, somme = np.zeros(forme, np.float32), 1.0, 0.0
    for _ in range(octaves):
        g = rng.uniform(-1, 1, (int(h / maille) + 4, int(w / maille) + 4)).astype(np.float32)
        grand = redim(g, (int(g.shape[1] * maille) + 1, int(g.shape[0] * maille) + 1))
        o = int(maille)
        total += amp * grand[o:o + h, o:o + w]
        somme += amp
        amp, maille = amp * .5, max(1.0, maille / 2)
    return total * 1.5 / somme


def distance(masque, portee):
    """Distance (pixels) au masque, exacte jusqu'à `portee`."""
    grand = np.float32((portee + 1) ** 2)
    f = np.where(masque, np.float32(0), grand)
    for axe in (0, 1):
        r = f.copy()
        for k in range(1, portee + 1):
            c = np.float32(k * k)
            if axe == 0:
                np.minimum(r[k:], f[:-k] + c, out=r[k:])
                np.minimum(r[:-k], f[k:] + c, out=r[:-k])
            else:
                np.minimum(r[:, k:], f[:, :-k] + c, out=r[:, k:])
                np.minimum(r[:, :-k], f[:, k:] + c, out=r[:, :-k])
        f = r
    return np.sqrt(f)


def touches(img, r):
    """Filtre de Kuwahara : aplats bordés nets, comme des touches de gouache."""
    h, w = img.shape[:2]
    if h > 1000:                                                           # par bandes, pour ménager la mémoire
        sortie = np.empty((h, w, 3), np.float32)
        for y in range(0, h, 512):
            a, b = max(0, y - 2 * r - 1), min(h, y + 512 + 2 * r + 1)
            sortie[y:y + 512] = touches(img[a:b], r)[y - a:y - a + 512]
        return sortie
    lum = img @ np.array([.3, .59, .11], np.float32)
    pile = np.concatenate([img, lum[..., None], (lum * lum)[..., None]], -1)
    p = np.pad(pile, ((r + 1, r), (r + 1, r), (0, 0)), mode="edge").astype(np.float64)
    c = p.cumsum(0).cumsum(1)
    n = r + 1
    boite = (c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]) / (n * n)
    mieux, sortie = np.full((h, w), 1e9), np.zeros((h, w, 3), np.float32)
    for oy in (0, r):
        for ox in (0, r):
            b = boite[oy:oy + h, ox:ox + w]
            var = b[..., 4] - b[..., 3] ** 2
            m = var < mieux
            mieux = np.where(m, var, mieux)
            sortie[m] = b[..., :3][m]
    return sortie


def lisser(pts, n=8):
    """Courbe de Catmull-Rom passant par les points."""
    p = [pts[0], *pts, pts[-1]]
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = (np.asarray(q, float) for q in p[i - 1:i + 3])
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(tuple(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    return out + [tuple(pts[-1])]


# ---------------------------------------------------------------- tampons

class Plume:
    """Petite feuille transparente dessinée en grand puis réduite. L'origine (0, 0) est le pied du sujet."""

    def __init__(self, gauche, haut, droite, bas, q=4):
        self.q, self.ox, self.oy = q, gauche, haut
        self.img = Image.new("RGBA", (int((gauche + droite) * q) + 1, int((haut + bas) * q) + 1), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def p(self, pts):
        return [((x + self.ox) * self.q, (y + self.oy) * self.q) for x, y in pts]

    def ligne(self, pts, c=ENCRE, e=1.0):
        P, w = self.p(pts), max(1, int(e * self.q + .5))
        self.d.line(P, fill=self._c(c), width=w, joint="curve")
        if w > 3:
            for x, y in (P[0], P[-1]):
                self.d.ellipse([x - w / 2 + .5, y - w / 2 + .5, x + w / 2 - .5, y + w / 2 - .5], fill=self._c(c))

    def fuseau(self, pts, c=ENCRE, e=1.0, fin=.15):
        """Trait qui s'amincit vers son bout, comme une plume qui se lève."""
        P = np.asarray(self.p(pts), float)
        t = np.gradient(P, axis=0)
        n = np.stack([-t[:, 1], t[:, 0]], 1) / (np.linalg.norm(t, axis=1, keepdims=True) + 1e-6)
        l = np.linspace(1, fin, len(P))[:, None] * e * self.q / 2
        self.d.polygon([tuple(v) for v in np.concatenate([P + n * l, (P - n * l)[::-1]])], fill=self._c(c))

    def forme(self, pts, c, trait=1.0, encre=ENCRE):
        P = self.p(pts)
        self.d.polygon(P, fill=self._c(c))
        if trait:
            self.d.line(P + P[:2], fill=self._c(encre), width=max(1, int(trait * self.q + .5)), joint="curve")

    def ovale(self, x, y, rx, ry, c, trait=0.0, encre=ENCRE):
        (a, b), (e, f) = self.p([(x - rx, y - ry), (x + rx, y + ry)])
        self.d.ellipse([a, b, e, f], fill=self._c(c) if c is not None else None,
                       outline=self._c(encre) if trait else None, width=max(1, int(trait * self.q + .5)))

    def voile(self, pts, c):
        """Aplat translucide, mêlé à ce qui est dessous et limité à ce qui est déjà peint."""
        v = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        ImageDraw.Draw(v).polygon(self.p(pts), fill=c)
        a = np.minimum(np.asarray(v.getchannel("A")), np.asarray(self.img.getchannel("A")))
        v.putalpha(Image.fromarray(a))
        self.img.alpha_composite(v)

    def halo(self, x, y, r, c, force=1.0):
        h, w = self.img.size[1], self.img.size[0]
        (cx, cy), = self.p([(x, y)])
        yy, xx = np.mgrid[0:h, 0:w]
        a = np.clip(1 - np.hypot(xx - cx, yy - cy) / (r * self.q), 0, 1) ** 2 * force * 255
        v = np.zeros((h, w, 4), np.uint8)
        v[..., :3], v[..., 3] = c, a
        self.img.alpha_composite(Image.fromarray(v))
        self.d = ImageDraw.Draw(self.img)

    @staticmethod
    def _c(c):
        return tuple(int(v) for v in c) if len(c) == 4 else (*(int(v) for v in c), 255)

    def fin(self, miroir=False, pied=0.0):
        """Rend (image RGBA en 0-1, x du pied, y du pied)."""
        w, h = self.img.size
        petit = self.img.resize((max(1, w // self.q), max(1, h // self.q)), LANCZOS)
        ox = self.ox + pied
        if miroir:
            petit = petit.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            ox = petit.size[0] - ox
        a = np.asarray(petit, np.float32) / 255
        return a, ox, self.oy


def feuillu(rng, x, y, rx, ry, dents=9, creux=.16):
    """Contour festonné d'une touffe de feuilles."""
    ph, t = rng.uniform(0, 7), np.linspace(0, 2 * math.pi, dents * 5, endpoint=False)
    r = 1 - creux * (1 - np.abs(np.sin(t * dents / 2 + ph))) + rng.uniform(-.04, .04, t.size)
    return [(x + rx * a * math.cos(b), y + ry * a * math.sin(b)) for a, b in zip(r, t)]


def touffes(f, rng, blobs, tons, cx, cy, t, trait):
    for x, y, r in blobs:
        f.forme(feuillu(rng, x, y, r + trait, r * .9 + trait), ENCRE, 0)
    for x, y, r in sorted(blobs, key=lambda b: b[1] + b[0] * .4, reverse=True):
        l = .5 - ((x - cx) * .8 + (y - cy) * 1.1) / t + rng.uniform(-.12, .12)
        f.forme(feuillu(rng, x, y, r, r * .9), tons[0] if l < .32 else tons[1] if l < .62 else tons[2], 0)
        f.forme(feuillu(rng, x - r * .22, y - r * .26, r * .56, r * .46, 6), tons[1] if l < .32 else tons[2] if l < .62 else teinte(tons[2], .28), 0)
        a = np.linspace(.15, 1.35, 6)
        f.ligne([(x + r * .82 * math.cos(v), y + r * .74 * math.sin(v)) for v in a], teinte(tons[0], -.35), trait * .55)


def ombre_pied(f, t, rx=.44, ry=.12, dx=.16, a=95):
    f.ovale(dx * t, .01 * t, rx * t, ry * t, (44, 32, 48, a))


def arbre(rng, forme, tons, t):
    f = Plume(t * .82, t * 1.18, t * .82, t * .22)
    e = max(.9, t * .035)
    ombre_pied(f, t)
    tronc = teinte((104, 74, 50), rng.uniform(-.15, .1))

    def fut(h, l=.05, pli=0.0):
        g = [(-l * t, 0), (-l * .6 * t + pli * t * .5, -h * .5 * t), (-l * .5 * t + pli * t, -h * t)]
        d = [(l * .5 * t + pli * t, -h * t), (l * .6 * t + pli * t * .5, -h * .5 * t), (l * 1.1 * t, 0)]
        f.forme(g + d, tronc, e)

    if forme in ("dome", "weep", "fan", "umbrella"):
        pli = rng.uniform(-.05, .05)
        fut(.42, .055, pli)
        n = {"dome": 8, "weep": 7, "fan": 8, "umbrella": 9}[forme]
        larg, haut, cy = {"dome": (.27, .22, -.64), "weep": (.30, .16, -.70), "fan": (.36, .16, -.66), "umbrella": (.40, .075, -.68)}[forme]
        blobs = [(pli * t, cy * t, .24 * t if forme != "umbrella" else .16 * t)]
        for i in range(n):
            a = i / n * 2 * math.pi + rng.uniform(-.25, .25)
            blobs.append((pli * t + larg * t * math.cos(a), cy * t + haut * t * math.sin(a), rng.uniform(.135, .18) * t * (.85 if forme == "umbrella" else 1)))
        if forme == "umbrella":
            blobs += [(pli * t + dx * t, (cy - .13) * t, .15 * t) for dx in (-.16, .02, .18)]
            for s in (-1, 1):
                f.fuseau([(0, -.34 * t), (s * .14 * t, -.52 * t), (s * .28 * t, -.62 * t)], teinte(tronc, -.4), .05 * t, .4)
        if forme == "weep":
            for i in range(11):
                x = (-.5 + i / 10) * .92 * t
                b = (-.30 + .20 * abs(i / 5 - 1) + rng.uniform(-.06, .06)) * t
                c = tons[0] if i > 6 else tons[1] if i > 2 else tons[2]
                f.fuseau([(x * .8, -.72 * t), (x, -.5 * t), (x * 1.04, b)], teinte(tons[0], -.55), .15 * t, .45)
                f.fuseau([(x * .8, -.72 * t), (x, -.5 * t), (x * 1.04, b)], c, .115 * t, .35)
        touffes(f, rng, blobs, tons, pli * t, cy * t, t * .9, e)
        if forme == "fan":
            for s in (-.26, -.08, .12, .28):
                f.fuseau([(pli * t, -.42 * t), (s * .6 * t, -.62 * t), (s * t, -.80 * t)], teinte(tons[0], -.3), .03 * t, .3)
    elif forme == "flag":
        fut(.80, .045, .17)
        for i, (y, l) in enumerate(((-.26, .30), (-.42, .30), (-.58, .26), (-.74, .21), (-.90, .14))):
            v = .05 + .05 * i
            pts = [((v - l * .75) * t, (y + .05) * t), ((v - l * .2) * t, (y - .09) * t), ((v + .02) * t, (y - .15) * t), ((v + l * .55) * t, (y - .06) * t), ((v + l * 1.35) * t, (y + .02) * t), ((v + l * .5) * t, (y + .075) * t), ((v - l * .2) * t, (y + .06) * t)]
            f.forme(lisser(pts + pts[:1], 5), tons[1] if i % 2 else tons[0], e)
            f.fuseau([((v - l * .55) * t, (y + .02) * t), (v * t, (y - .075) * t), ((v + l * .6) * t, (y - .015) * t)], tons[2], .05 * t, .2)
    elif forme == "sapin":
        fut(.2, .04)
        for i, (y, l) in enumerate(((-.10, .30), (-.33, .24), (-.56, .17))):
            g, d, s = (-l * t, y * t), (l * t, y * t), (0, (y - .42) * t)
            bas = [(d[0] * u, y * t + (.045 if k % 2 else 0) * t) for k, u in enumerate(np.linspace(1, -1, 7))]
            f.forme([g, (-.10 * t * (1 - i * .2), (y - .2) * t), s, (.10 * t * (1 - i * .2), (y - .2) * t), d, *bas], tons[1], e)
            f.voile([s, (.10 * t * (1 - i * .2), (y - .2) * t), d, (.03 * t, y * t)], (*teinte(tons[0], -.3), 170))
            f.fuseau([(-.01 * t, (y - .36) * t), (-.08 * t, (y - .2) * t), (-l * .7 * t, (y - .03) * t)], tons[2], .045 * t, .2)
    elif forme in ("mort", "corail"):
        base = teinte((92, 78, 72), -.1) if forme == "mort" else tons[1]
        traits = []

        def pousse(x, y, a, l, w, n):
            m = (x + l * .5 * math.cos(a + .12), y + l * .5 * math.sin(a + .12))
            b = (x + l * math.cos(a), y + l * math.sin(a))
            traits.append(([(x, y), m, b], w))
            if n:
                for s in ((-1, 1) if rng.random() < .75 or n > 2 else (rng.choice((-1, 1)),)):
                    pousse(*b, a + s * rng.uniform(.35, .72), l * rng.uniform(.62, .8), w * .66, n - 1)
        pousse(0, 0, -math.pi / 2 + rng.uniform(-.1, .1), .34 * t, .11 * t if forme == "corail" else .085 * t, 3)
        for p, w in traits:
            f.fuseau(p, ENCRE, w + e * 1.7, .75)
        for p, w in traits:
            f.fuseau(p, base, w, .7)
        for p, w in traits:
            f.fuseau([(x - w * .2, y) for x, y in p], tons[2] if forme == "corail" else (150, 132, 120), w * .35, .5)
        if forme == "corail":
            for p, w in traits:
                if w < .06 * t:
                    f.ovale(*p[-1], .035 * t, .035 * t, tons[2], e * .6)
    elif forme == "column":
        fut(.3, .045)
        f.forme([(x * t, y * t) for x, y in lisser([(0, -1.05), (.17, -.82), (.2, -.5), (.13, -.24), (-.13, -.24), (-.2, -.5), (-.17, -.82), (0, -1.05)], 6)], tons[1], e)
        for _ in range(26):
            y = rng.uniform(-.98, -.27)
            l = .17 * math.sin(min(1, max(.15, (-y - .2) / .82)) * math.pi) ** .6
            x, a, c = rng.uniform(-l, l), rng.uniform(-.7, .7), (tons[2], tons[2], tons[0], teinte(tons[2], .5))[rng.integers(4)]
            q = [(-.05, -.035), (.05, -.035), (.05, .035), (-.05, .035)]
            f.forme([((x + u * math.cos(a) - v * math.sin(a)) * t, (y + u * math.sin(a) + v * math.cos(a)) * t) for u, v in q], c, e * .5, (110, 88, 66))
    elif forme == "ronce":
        for i in range(5):
            s, l, h = rng.choice((-1, 1)), rng.uniform(.25, .62), rng.uniform(.35, .85)
            x0 = rng.uniform(-.18, .18)
            arc = [((x0 + s * l * u) * t, -h * math.sin(u * math.pi * .94) * t) for u in np.linspace(0, 1, 11)]
            f.fuseau(arc, ENCRE, .075 * t + e, .5)
            f.fuseau(arc, tons[i % 3], .06 * t, .4)
            for k in range(2, 10, 2):
                (x, y), (x2, y2) = arc[k], arc[k + 1]
                nx, ny = (y2 - y), -(x2 - x)
                n = math.hypot(nx, ny) + 1e-6
                f.fuseau([(x, y), (x - s * nx / n * .1 * t, y - s * ny / n * .1 * t)], ENCRE, .05 * t, .1)
    elif forme == "cierge":
        f.halo(0, -.6 * t, .62 * t, (170, 205, 250), .55)
        for x, h, l in ((-.17, .55, .06), (.18, .48, .055), (0, .95, .085)):
            f.forme([(q * t + x * t, w * t) for q, w in lisser([(-l, 0), (-l * 1.15, -h * .5), (0, -h), (l * 1.15, -h * .5), (l, 0)], 6)], tons[0], e)
            f.voile([((x - l * .9) * t, -.02 * t), ((x - l * .95) * t, -h * .5 * t), (x * t, -h * .93 * t), (x * t, 0)], (*tons[2], 220))
            f.ovale(x * t, -h * t, .05 * t, .075 * t, (244, 250, 255), e * .5, (90, 120, 170))
    return f.fin(bool(rng.integers(2)))


def mont(rng, w, h, roche, neige=False):
    """Une montagne à l'encre : face éclairée à gauche, face hachurée à droite, pied fondu dans le lavis."""
    f = Plume(w * .62, h * 1.12, w * .62, h * .12, 3)
    e = max(1.0, h * .022)
    cx = rng.uniform(-.10, .06) * w

    def flanc(x0, y0, x1, y1, n=5):
        out = [(x0, y0)]
        for i in range(1, n + 1):
            u = i / n
            out.append((mel(x0, x1, u ** .92) + rng.uniform(-.018, .018) * w, mel(y0, y1, u) + rng.uniform(-.02, .02) * h))
        return out

    def pic(px, py, g, d, clair):
        G, D = flanc(px, py, g, 0, 6), flanc(px, py, d, 0, 6)
        A = [(px, py)]
        n = 7
        for i in range(1, n + 1):
            u = i / n
            A.append((mel(px, mel(g, d, .58), u) + (.05 if i % 2 else -.035) * w * (.35 + u * .6), py * (1 - u)))
        lum, omb = teinte(roche, .30 * clair), teinte(roche, -.40)
        f.forme(G + A[::-1], lum, 0)
        f.forme(A + D[::-1], omb, 0)
        for i in range(1, 5):          # plis sur la face claire
            u = i / 5.2
            x, y = mel(G[3][0], A[3][0], u), mel(G[3][1], A[3][1], u)
            f.fuseau([(x, y), (x - .03 * w, y + .16 * h), (x - .05 * w, y + rng.uniform(.24, .36) * h)], teinte(roche, -.12), e * 1.3, .1)
        for i in range(9):             # hachures sur la face sombre
            u = (i + .6) / 9.5
            k = int(u * 6)
            x, y = mel(D[k][0], D[min(6, k + 1)][0], u * 6 - k), mel(D[k][1], D[min(6, k + 1)][1], u * 6 - k)
            l = (.10 + .16 * u) * w
            f.fuseau([(x - e, y), (x - l * .55, y + l * .18), (x - l, y + l * .42)], teinte(roche, -.68), e * .9, .1)
        if neige:
            f.forme([(px, py), G[1], mel(np.array(G[1]), np.array(A[2]), .45) + np.array([0, .05 * h]), A[1], mel(np.array(A[1]), np.array(D[1]), .6) + np.array([0, .06 * h]), D[1]], (247, 245, 236), 0)
        f.ligne(A[:5], teinte(roche, -.62), e * .7)
        f.ligne(G, ENCRE, e * 1.15)
        f.ligne(D, ENCRE, e * 1.5)

    if rng.random() < .8:
        s = rng.choice((-1, 1))
        pic(cx + s * .24 * w, -h * rng.uniform(.55, .72), cx + s * .24 * w - .27 * w, cx + s * .24 * w + .27 * w, .7)
    pic(cx, -h, cx - .45 * w, cx + .47 * w, 1)
    if rng.random() < .55:
        s = rng.choice((-1, 1))
        pic(cx + s * .17 * w, -h * rng.uniform(.30, .42), cx + s * .17 * w - .22 * w, cx + s * .17 * w + .24 * w, .85)
    a, ox, oy = f.fin()
    a = a.copy()
    y = np.arange(a.shape[0]) - oy
    a[..., 3] *= (1 - seuil(y, -h * .30, h * .02))[:, None]
    return a, ox, oy


ARDOISE = dict(toit=(62, 80, 100), mur=(196, 168, 132), arete=(192, 164, 122), bois=(92, 60, 40))
STYLES = {
    "orea": ARDOISE,
    "ambre": dict(ARDOISE, toit=(84, 76, 84)),
    "lauze": dict(toit=(134, 118, 98), mur=(216, 196, 160), arete=(176, 156, 124), bois=(98, 70, 48)),
    "ostrelle": dict(toit=(146, 78, 54), mur=(222, 198, 160), arete=(214, 178, 118), bois=(88, 58, 44)),
    "cindre": dict(toit=(74, 60, 62), mur=(142, 112, 96), arete=(152, 100, 70), bois=(58, 42, 38)),
    "halmyre": dict(toit=(74, 132, 122), mur=(178, 178, 160), arete=(178, 200, 176), bois=(66, 70, 66)),
    "vesperine": dict(toit=(92, 76, 112), mur=(204, 184, 170), arete=(190, 160, 140), bois=(84, 58, 52)),
    "tessane": dict(toit=(104, 124, 116), mur=(222, 210, 186), arete=(196, 188, 156), bois=(104, 84, 66)),
}


def _corps(f, w, dx, dy, hm, y0, s, e, rng, lampes=True):
    """Façade et pignon ; (0, y0) est le bas gauche de la façade."""
    mur, bois = s["mur"], s["bois"]
    f.forme([(w, y0), (w + dx, y0 + dy), (w + dx, y0 + dy - hm), (w, y0 - hm)], teinte(mur, -.42), e)
    f.forme([(0, y0), (w, y0), (w, y0 - hm), (0, y0 - hm)], mur, e)
    f.voile([(0, y0 - hm), (w, y0 - hm), (w, y0 - hm * .62), (0, y0 - hm * .62)], (60, 34, 34, 90))
    n = max(2, int(w / (hm * .72)))
    for i in range(n):
        x = (i + .5) / n * w
        l = w / n * .27
        f.ligne([(i / n * w, y0), (i / n * w, y0 - hm)], bois, e * .9)
        if lampes and rng.random() < .7:
            f.forme([(x - l, y0 - hm * .2), (x + l, y0 - hm * .2), (x + l, y0 - hm * .68), (x - l, y0 - hm * .68)], (255, 196, 104), e * .7, bois)
        else:
            f.forme([(x - l, y0), (x + l, y0), (x + l, y0 - hm * .66), (x - l, y0 - hm * .66)], teinte(bois, -.35), e * .5)


def _toit(f, w, dx, dy, ht, y0, s, e, deb):
    """Toit à deux pans, avant-toit relevé. y0 est le haut du mur."""
    toit = s["toit"]
    R0, R1 = (dx * .5 + w * .03, y0 + dy * .5 - ht), (w + dx * .5 - w * .03, y0 + dy * .5 - ht)
    f.forme([(w, y0), (w + dx, y0 + dy), (R1[0], R1[1])], teinte(s["mur"], -.5), e)          # pignon
    f.ligne([R1, (mel(R1[0], w + dx, .6), mel(R1[1], y0 + dy, .5)), (w + dx + deb * .7, y0 + dy + deb * .05)], teinte(toit, -.4), e * 3.2)
    eg = lambda u: (mel(-deb, w + deb, u), y0 + deb * .42 - deb * .95 * abs(2 * u - 1) ** 3.2)

    def fil(u, n=5):
        a, b = (mel(R0[0], R1[0], u), R0[1]), eg(u)
        return [(mel(a[0], b[0], t ** 1.25), mel(a[1], b[1], t) + ht * .13 * math.sin(t * math.pi)) for t in np.linspace(0, 1, n)]
    pan = fil(0, 7) + [eg(u) for u in np.linspace(0, 1, 13)] + fil(1, 7)[::-1]
    f.forme(pan, toit, 0)
    f.voile([R0, R1, fil(1)[2], fil(0)[2]], (*teinte(toit, .32), 130))
    f.voile([fil(0)[2], fil(0)[4], fil(.42)[4], fil(.42)[2]], (*teinte(toit, .25), 70))
    n = max(5, int(w / (e * 3.0)))
    for i in range(1, n):
        f.ligne(fil(i / n), teinte(toit, -.45 if i % 2 else .16), e * (.75 if i % 2 else .5))
    f.ligne([eg(u) for u in np.linspace(0, 1, 13)], s["arete"], e * 1.5)
    f.ligne([(x, y + e * 1.1) for x, y in (eg(u) for u in np.linspace(0, 1, 13))], ENCRE, e)
    for u in (0, 1):
        f.ligne(fil(u, 7), ENCRE, e * 2.3)
        f.ligne(fil(u, 7), s["arete"], e * 1.0)
    fa = [(R0[0] - w * .05, R0[1] - e * 1.6), (R0[0] + w * .06, R0[1] - e * .2), (R1[0] - w * .06, R1[1] - e * .2), (R1[0] + w * .05, R1[1] - e * 1.6)]
    f.ligne(fa, ENCRE, e * 3.3)
    f.ligne(fa, s["arete"], e * 1.5)


def maison(rng, w, style="orea", etages=1, auvent=False, miroir=None, tourne=0.0):
    s = dict(STYLES[style])
    s["toit"] = teinte(s["toit"], rng.uniform(-.14, .12))
    hm, ht, dx, dy, deb = w * .32, w * .40, w * .36, -w * .20, w * .13
    H = etages * (hm + ht * .42) + ht + w * .5
    f = Plume(w * .35, H, w * 1.95, w * .3)
    e = max(.85, w * .024)
    f.forme([(-w * .02, 0), (w * 1.02, 0), (w + dx * 1.35, dy + w * .02), (w + dx * 1.75, dy + w * .16), (w * 1.18, w * .13), (w * .16, w * .10)], (44, 30, 44, 100), 0)
    y = 0
    for k in range(etages):
        z = 1 - .13 * k
        _corps(f, w * z, dx * z, dy * z, hm, y, s, e, rng)
        if k == etages - 1:
            _toit(f, w * z, dx * z, dy * z, ht * z, y - hm, s, e, deb)
        else:
            _toit(f, w * z, dx * z, dy * z, ht * .42, y - hm, s, e, deb)
            y -= hm + ht * .30
    if auvent:
        n, c = 6, ((178, 54, 48), (240, 226, 204))
        for i in range(n):
            a, b = i / n, (i + 1) / n
            f.forme([(w * mel(.08, .72, a), -hm * .92), (w * mel(.08, .72, b), -hm * .92), (w * mel(-.02, .70, b), -hm * .30), (w * mel(-.02, .70, a), -hm * .30)], c[i % 2], 0)
        f.ligne([(w * .08, -hm * .92), (w * .72, -hm * .92), (w * .70, -hm * .30), (-w * .02, -hm * .30), (w * .08, -hm * .92)], ENCRE, e * .9)
    if tourne:
        c = (f.ox * f.q, f.oy * f.q)
        f.img = f.img.rotate(tourne, BICUBIQUE, center=c)
    return f.fin(bool(rng.integers(2)) if miroir is None else miroir, (w + dx) / 2)


PIERRE, MOUSSE, JADE, CUIVRE = (196, 180, 150), (122, 134, 84), (103, 216, 196), (92, 150, 136)


def bloc(f, x, y, l, h, c, e, p=.35):
    """Pilier ou bloc vu de trois quarts : face claire, côté sombre."""
    d = l * p
    f.forme([(x + l / 2, y), (x + l / 2 + d, y - d * .6), (x + l / 2 + d, y - h - d * .6), (x + l / 2, y - h)], teinte(c, -.42), e)
    f.forme([(x - l / 2, y), (x + l / 2, y), (x + l / 2, y - h), (x - l / 2, y - h)], c, e)
    f.forme([(x - l / 2, y - h), (x + l / 2, y - h), (x + l / 2 + d, y - h - d * .6), (x - l / 2 + d, y - h - d * .6)], teinte(c, .35), e)


def cassee(f, rng, x, y, l, h, c, e):
    """Pilier au sommet brisé."""
    d = l * .35
    f.forme([(x + l / 2, y), (x + l / 2 + d, y - d * .6), (x + l / 2 + d, y - h * .8), (x + l / 2, y - h * .86)], teinte(c, -.42), e)
    f.forme([(x - l / 2, y), (x + l / 2, y), (x + l / 2, y - h * .86), (x + l * .1, y - h * rng.uniform(.88, .96)), (x - l * .15, y - h * .82), (x - l / 2, y - h)], c, e)


def mousses(f, rng, n, w, t):
    for _ in range(n):
        x = rng.uniform(-w, w)
        r = rng.uniform(.05, .10) * t
        f.forme(feuillu(rng, x, 0, r * 1.5, r * .7, 7), ENCRE, 0)
        f.forme(feuillu(rng, x, -r * .1, r * 1.3, r * .55, 7), teinte(MOUSSE, rng.uniform(-.2, .2)), 0)


def ruine(rng, genre, t, pierre=PIERRE):
    f = Plume(t * .85, t * 1.1, t * .95, t * .25)
    e = max(.9, t * .032)
    c = teinte(pierre, rng.uniform(-.06, .08))
    f.ovale(.1 * t, .02 * t, .62 * t, .14 * t, (44, 32, 48, 90))
    if genre in ("court", "hall"):
        f.ovale(0, -.02 * t, .56 * t, .17 * t, teinte(c, -.1), e)
        f.ovale(0, -.03 * t, .40 * t, .11 * t, teinte(c, .12), e * .6)
        for x, y, h in ((-.40, -.10, .50), (-.14, -.16, .62), (.16, -.16, .34), (.42, -.09, .56)):
            (bloc if h > .55 else lambda *a: cassee(a[0], rng, *a[1:]))(f, x * t, y * t, .11 * t, h * t, c, e)
        if genre == "hall":
            bloc(f, -.27 * t, -.62 * t, .40 * t, .09 * t, c, e, .2)
        for x, h in ((-.26, .26), (.28, .42)):
            cassee(f, rng, x * t, .03 * t, .12 * t, h * t, c, e)
    elif genre in ("relay", "archive"):
        bloc(f, -.32 * t, 0, .16 * t, .62 * t, c, e)
        cassee(f, rng, .34 * t, 0, .16 * t, .46 * t, c, e)
        ext = [(.42 * math.cos(a) * t - .02 * t, (-.58 - .34 * math.sin(a)) * t) for a in np.linspace(math.pi, math.pi * .32, 9)]
        inn = [(.27 * math.cos(a) * t - .02 * t, (-.58 - .20 * math.sin(a)) * t) for a in np.linspace(math.pi * .36, math.pi, 9)]
        f.forme(ext + inn, teinte(c, .1), e)
        for k in range(1, 8, 2):
            f.ligne([ext[k], inn[8 - k]], ENCRE, e * .6)
        if genre == "archive":
            for i in range(3):
                f.forme([(-.13 * t + i * .1 * t, -.02 * t), (-.05 * t + i * .1 * t, -.02 * t), (-.05 * t + i * .1 * t, -(.2 + .06 * (i % 2)) * t), (-.13 * t + i * .1 * t, -(.2 + .06 * (i % 2)) * t)], ((150, 84, 62), (222, 206, 170), (84, 104, 108))[i], e * .7)
    elif genre == "beacon":
        f.forme([(-.20 * t, 0), (.20 * t, 0), (.14 * t, -.66 * t), (.05 * t, -.60 * t), (.02 * t, -.78 * t), (-.08 * t, -.70 * t), (-.14 * t, -.92 * t)], c, e)
        f.voile([(.02 * t, 0), (.2 * t, 0), (.14 * t, -.66 * t), (.05 * t, -.60 * t)], (*teinte(c, -.7), 150))
        for y in (.18, .36, .54):
            f.ligne([(-.18 * t, -y * t), (.0, -(y - .03) * t), (.16 * t, -y * t)], teinte(c, -.5), e * .6)
        f.forme([(-.05 * t, 0), (.05 * t, 0), (.05 * t, -.14 * t), (0, -.2 * t), (-.05 * t, -.14 * t)], (50, 36, 34), e * .6)
        bloc(f, .40 * t, .02 * t, .16 * t, .10 * t, c, e)
    elif genre == "shrine":
        bloc(f, 0, .04 * t, .72 * t, .08 * t, teinte(c, -.05), e, .22)
        bloc(f, .02 * t, -.05 * t, .46 * t, .08 * t, c, e, .22)
        f.ovale(.03 * t, -.47 * t, .27 * t, .31 * t, ENCRE)
        f.ovale(.03 * t, -.47 * t, .27 * t - e, .31 * t - e, teinte(c, .1))
        f.ovale(.03 * t, -.47 * t, .16 * t + e, .20 * t + e, ENCRE)
        f.ovale(.03 * t, -.47 * t, .16 * t, .20 * t, (120, 190, 176))
        f.halo(.03 * t, -.47 * t, .2 * t, (225, 255, 240), .7)
    elif genre == "forge":
        f.forme([(-.34 * t, 0), (.34 * t, 0), (.20 * t, -.46 * t), (.12 * t, -.90 * t), (-.10 * t, -.84 * t), (-.20 * t, -.46 * t)], c, e)
        f.voile([(.06 * t, 0), (.34 * t, 0), (.20 * t, -.46 * t), (.12 * t, -.90 * t), (.02 * t, -.86 * t)], (*teinte(c, -.7), 150))
        f.forme([(-.14 * t, 0), (.14 * t, 0), (.14 * t, -.18 * t), (0, -.30 * t), (-.14 * t, -.18 * t)], (64, 30, 24), e)
        f.halo(0, -.08 * t, .22 * t, (255, 150, 60), 1)
        for y in (.34, .5, .68):
            f.ligne([(-.2 * t, -y * t), (.18 * t, -(y + .02) * t)], teinte(c, -.5), e * .6)
    elif genre == "aqueduct":
        for i, x in enumerate((-.52, -.12, .28)):
            bloc(f, x * t, 0, .12 * t, (.52 if i < 2 else .36) * t, c, e)
        for x in (-.32, .08):
            out = [((x + .27 * math.cos(a)) * t, (-.44 - .18 * math.sin(a)) * t) for a in np.linspace(math.pi, 0, 9)]
            f.forme([((x - .27) * t, -.72 * t), *[(px, py) for px, py in out], ((x + .27) * t, -.72 * t)] if x < 0 else [((x - .27) * t, -.72 * t), *out[:6], ((x + .06) * t, -.70 * t)], teinte(c, .05), e)
        f.ligne([(-.60 * t, -.70 * t), (-.04 * t, -.70 * t)], (110, 170, 172), e * 2)
    elif genre == "bastion":
        f.forme([(-.55 * t, 0), (.30 * t, 0), (.30 * t, -.30 * t), (.20 * t, -.36 * t), (.12 * t, -.30 * t), (.02 * t, -.46 * t), (-.10 * t, -.46 * t), (-.10 * t, -.36 * t), (-.2 * t, -.36 * t), (-.2 * t, -.46 * t), (-.30 * t, -.46 * t)], c, e)
        f.voile([(-.55 * t, -.18 * t), (.30 * t, -.18 * t), (.3 * t, 0), (-.55 * t, 0)], (*teinte(c, -.6), 90))
        bloc(f, -.46 * t, .02 * t, .26 * t, .66 * t, c, e)
        for dx in (-.09, .0, .09):
            bloc(f, (-.46 + dx) * t, -.66 * t, .05 * t, .07 * t, c, e * .8)
        cassee(f, rng, .46 * t, .03 * t, .2 * t, .42 * t, c, e)
        f.forme([(-.12 * t, 0), (.05 * t, 0), (.05 * t, -.16 * t), (-.035 * t, -.24 * t), (-.12 * t, -.16 * t)], (50, 36, 34), e * .7)
    elif genre == "dome":
        f.ovale(0, .0, .60 * t, .16 * t, (196, 220, 208, 130))
        f.forme([(-.40 * t, 0), (.40 * t, 0), (.40 * t, -.16 * t), (-.40 * t, -.16 * t)], c, e)
        d = [(.44 * math.cos(a) * t, (-.16 - .46 * math.sin(a)) * t) for a in np.linspace(math.pi, 0, 17)]
        f.forme(d, CUIVRE, e)
        f.voile([(.08 * t, -.16 * t), *d[8:]], (*teinte(CUIVRE, -.7), 140))
        for u in (-.24, -.08, .10, .26):
            f.ligne([(u * t * 1.1, -.16 * t), (u * .9 * t, -.44 * t), (u * .15 * t, -.61 * t)], teinte(CUIVRE, -.5), e * .7)
        f.forme(lisser([(-.30 * t, -.30 * t), (-.22 * t, -.46 * t), (-.10 * t, -.52 * t), (-.18 * t, -.40 * t), (-.24 * t, -.26 * t), (-.30 * t, -.30 * t)], 4), teinte(CUIVRE, .4), 0)
        f.forme([(.10 * t, -.48 * t), (.24 * t, -.42 * t), (.28 * t, -.28 * t), (.16 * t, -.26 * t), (.12 * t, -.36 * t)], (40, 52, 54), e * .8)
        f.ligne([(0, -.62 * t), (0, -.80 * t)], ENCRE, e * 1.6)
        f.ovale(0, -.80 * t, .035 * t, .035 * t, (222, 186, 104), e * .7)
    if genre != "dome":
        mousses(f, rng, 4, .55 * t, t)
    return f.fin(bool(rng.integers(2)))


def arche_soeur(rng, t):
    """Portail : anneau de pierre dorée, lumière de jade."""
    f = Plume(t * .7, t * 1.25, t * .7, t * .25)
    e = max(1.0, t * .034)
    f.ovale(.1 * t, .02 * t, .46 * t, .12 * t, (44, 32, 48, 100))
    f.halo(0, -.5 * t, .66 * t, JADE, .75)
    f.ovale(0, -.52 * t, .30 * t, .42 * t, (24, 110, 104))
    f.halo(0, -.46 * t, .36 * t, (214, 255, 240), 1)
    for a in (0.4, 2.2, 4.1):
        f.fuseau([(.2 * t * math.cos(a + u) * (1 - u * .28), -.5 * t + .3 * t * math.sin(a + u) * (1 - u * .28)) for u in np.linspace(0, 1.9, 9)], (232, 255, 246), .045 * t, .1)
    g = np.linspace(-.62, math.pi + .62, 25)
    ext = [(.42 * t * math.cos(a), -.52 * t - .56 * t * math.sin(a)) for a in g]
    inn = [(.29 * t * math.cos(a), -.52 * t - .41 * t * math.sin(a)) for a in g]
    f.forme(ext + inn[::-1], (206, 172, 110), e)
    f.voile(ext[:11] + inn[:11][::-1], (96, 58, 40, 110))
    f.ligne([(x * .97, y * .985) for x, y in ext[14:22]], (255, 236, 184), e * 1.3)
    for k in range(3, 23, 3):
        f.ligne([ext[k], inn[k]], (110, 72, 44), e * .7)
    f.forme([(-.09 * t, -1.03 * t), (0, -1.20 * t), (.09 * t, -1.03 * t), (0, -.93 * t)], JADE, e)
    for s in (-1, 1):
        bloc(f, s * .37 * t, .06 * t, .22 * t, .16 * t, (190, 166, 124), e, .2)
    return f.fin()


def porte_donjon(rng, t, lueur=(255, 168, 84)):
    f = Plume(t * .75, t * 1.2, t * .85, t * .25)
    e = max(1.0, t * .034)
    c = (124, 112, 110)
    f.ovale(.1 * t, .03 * t, .60 * t, .13 * t, (44, 32, 48, 110))
    f.forme(lisser([(-.60 * t, 0), (-.52 * t, -.42 * t), (-.30 * t, -.86 * t), (.02 * t, -1.02 * t), (.36 * t, -.84 * t), (.58 * t, -.40 * t), (.66 * t, 0)], 5), teinte(c, -.12), e)
    f.voile(lisser([(.12 * t, 0), (.18 * t, -.9 * t), (.36 * t, -.84 * t), (.58 * t, -.40 * t), (.66 * t, 0)], 4), (40, 28, 44, 130))
    for x, y in ((-.44, -.3), (-.32, -.62), (-.05, -.86), (.3, -.72), (.46, -.4)):
        f.fuseau([(x * t, y * t), ((x + .05) * t, (y + .1) * t), ((x + .03) * t, (y + .2) * t)], teinte(c, -.65), e * 1.2, .1)
    for s in (-1, 1):
        bloc(f, s * .29 * t, 0, .13 * t, .58 * t, (178, 160, 134), e)
    bloc(f, -.01 * t, -.56 * t, .78 * t, .13 * t, (190, 172, 142), e, .12)
    f.forme([(-.22 * t, 0), (.22 * t, 0), (.22 * t, -.54 * t), (-.22 * t, -.54 * t)], (22, 16, 24), e)
    f.halo(0, -.10 * t, .34 * t, lueur, .95)
    for i in range(3):
        y = .02 + i * .045
        f.forme([(-(.24 + .05 * i) * t, y * t), ((.24 + .05 * i) * t, y * t), ((.27 + .05 * i) * t, (y + .045) * t), (-(.27 + .05 * i) * t, (y + .045) * t)], teinte((178, 160, 134), -.1 * i), e * .7)
    f.forme([(-.07 * t, -.625 * t), (0, -.70 * t), (.07 * t, -.625 * t), (0, -.55 * t)], (214, 176, 96), e * .8)
    return f.fin()


def seuil_pvp(rng, t, c=(176, 44, 46), croix=True):
    """Seuil d'une zone entre joueurs : deux mâts et leurs bannières rouges. En bleu et sans croix : l'Arche des mâts."""
    f = Plume(t * .8, t * 1.25, t * .8, t * .25)
    e = max(1.0, t * .034)
    f.ovale(.08 * t, .02 * t, .52 * t, .11 * t, (44, 32, 48, 90))
    f.ligne([(-.36 * t, -.86 * t), (0, -.80 * t), (.36 * t, -.86 * t)], (84, 58, 44), .05 * t)
    for s in (-1, 1):
        x = s * .36 * t
        f.ligne([(x, 0), (x, -1.06 * t)], ENCRE, .075 * t + e)
        f.ligne([(x, 0), (x, -1.06 * t)], (120, 84, 58), .06 * t)
        f.forme([(x - .02 * t, -1.0 * t), (x + .27 * t, -.95 * t), (x + .23 * t, -.66 * t), (x + .30 * t, -.38 * t), (x + .14 * t, -.46 * t), (x - .02 * t, -.36 * t)], c, e)
        f.voile([(x + .16 * t, -.98 * t), (x + .27 * t, -.95 * t), (x + .23 * t, -.66 * t), (x + .30 * t, -.38 * t), (x + .18 * t, -.46 * t)], (*teinte(c, -.7), 120))
        if croix:
            f.ligne([(x + .06 * t, -.80 * t), (x + .17 * t, -.62 * t)], (246, 220, 170), e * 1.3)
            f.ligne([(x + .17 * t, -.80 * t), (x + .06 * t, -.62 * t)], (246, 220, 170), e * 1.3)
        else:
            f.forme([(x + .11 * t, -.84 * t), (x + .18 * t, -.70 * t), (x + .11 * t, -.56 * t), (x + .04 * t, -.70 * t)], (246, 220, 170), e * .6)
        f.ovale(x, -1.09 * t, .05 * t, .05 * t, (222, 180, 98), e)
    return f.fin()


def tente(rng, t, c=(206, 176, 122)):
    f = Plume(t * .8, t * .95, t * .9, t * .22)
    e = max(.9, t * .034)
    f.ovale(.12 * t, .02 * t, .60 * t, .13 * t, (44, 32, 48, 95))
    f.forme([(.02 * t, -.72 * t), (.62 * t, -.06 * t), (.20 * t, .02 * t)], teinte(c, -.38), e)
    f.forme([(.02 * t, -.72 * t), (-.46 * t, .0), (.20 * t, .02 * t)], c, e)
    f.forme([(.02 * t, -.72 * t), (-.24 * t, .01 * t), (.02 * t, .02 * t)], (66, 42, 38), e * .8)
    f.forme([(.02 * t, -.72 * t), (-.31 * t, .0), (-.22 * t, .01 * t)], teinte(c, .3), e * .6)
    f.ligne([(.02 * t, -.72 * t), (.05 * t, -.86 * t)], ENCRE, e * 1.4)
    f.forme([(.05 * t, -.88 * t), (.24 * t, -.82 * t), (.05 * t, -.76 * t)], (178, 66, 50), e * .7)
    f.halo(-.46 * t, .02 * t, .26 * t, (255, 160, 70), 1)
    f.forme([(-.53 * t, .06 * t), (-.52 * t, -.05 * t), (-.46 * t, -.17 * t), (-.41 * t, -.05 * t), (-.39 * t, .06 * t)], (250, 164, 62), e * .7, (150, 50, 24))
    return f.fin(bool(rng.integers(2)))


def phare(rng, t):
    f = Plume(t * .6, t * 1.2, t * .75, t * .2)
    e = max(1.0, t * .022)
    c = (222, 206, 176)
    f.ovale(.12 * t, .01 * t, .30 * t, .08 * t, (44, 32, 48, 100))
    f.halo(0, -.90 * t, .50 * t, (255, 206, 110), .9)
    bloc(f, 0, .02 * t, .42 * t, .10 * t, (176, 158, 130), e, .25)
    f.forme([(-.15 * t, -.08 * t), (.15 * t, -.08 * t), (.095 * t, -.74 * t), (-.095 * t, -.74 * t)], c, e)
    f.voile([(.03 * t, -.08 * t), (.15 * t, -.08 * t), (.095 * t, -.74 * t), (.02 * t, -.74 * t)], (74, 48, 60, 130))
    for y in (.24, .44, .62):
        f.ligne([(-.13 * t, -y * t), (0, -(y - .02) * t), (.13 * t, -y * t)], (62, 80, 100), e * 2.4)
    for y in (.33, .52):
        f.forme([(-.03 * t, -y * t), (.03 * t, -y * t), (.03 * t, -(y + .07) * t), (-.03 * t, -(y + .07) * t)], (255, 200, 110), e * .8)
    f.forme([(-.15 * t, -.74 * t), (.15 * t, -.74 * t), (.13 * t, -.79 * t), (-.13 * t, -.79 * t)], (150, 116, 84), e)
    f.forme([(-.08 * t, -.79 * t), (.08 * t, -.79 * t), (.08 * t, -.95 * t), (-.08 * t, -.95 * t)], (255, 226, 150), e)
    f.halo(0, -.87 * t, .16 * t, (255, 250, 224), 1)
    f.forme(lisser([(-.17 * t, -.93 * t), (-.07 * t, -1.0 * t), (0, -1.14 * t), (.07 * t, -1.0 * t), (.17 * t, -.93 * t)], 4), (62, 80, 100), e)
    f.ligne([(-.08 * t, -.79 * t), (-.08 * t, -.95 * t)], ENCRE, e)
    f.ligne([(.08 * t, -.79 * t), (.08 * t, -.95 * t)], ENCRE, e)
    return f.fin()


def tour(rng, w, style="orea", etages=3, horloge=False, cheminee=False):
    """Pagode, beffroi à horloge ou haut fourneau."""
    s = STYLES[style]
    f = Plume(w * .95, w * (1.0 + etages * .62), w * 1.0, w * .28)
    e = max(.9, w * .032)
    f.ovale(.16 * w, .02 * w, .70 * w, .17 * w, (44, 32, 48, 100))
    y = 0
    for k in range(etages):
        l = .42 * w * (1 - .17 * k)
        h = .40 * w * (1 - .06 * k)
        f.forme([(-l, y), (l * .35, y), (l * .35, y - h), (-l, y - h)], s["mur"], e)
        f.forme([(l * .35, y), (l, y - .07 * w), (l, y - h - .03 * w), (l * .35, y - h)], teinte(s["mur"], -.42), e)
        if horloge and k == etages - 1:
            f.ovale(-l * .33, y - h * .52, .15 * w, .15 * w, (250, 240, 212), e * 1.4, (190, 140, 70))
            f.ligne([(-l * .33, y - h * .52), (-l * .33, y - h * .52 - .10 * w)], ENCRE, e)
            f.ligne([(-l * .33, y - h * .52), (-l * .33 + .07 * w, y - h * .46)], ENCRE, e)
        else:
            for x in (-.7, -.05):
                f.forme([(l * x - .05 * w, y - h * .18), (l * x + .05 * w, y - h * .18), (l * x + .05 * w, y - h * .66), (l * x - .05 * w, y - h * .66)], (255, 196, 104), e * .7)
        y -= h
        r, ht = l + .17 * w, (.20 if k < etages - 1 else .46) * w
        haut = l * .62 if k < etages - 1 else .02 * w
        av = [(-r, y + .0 * w), (-r * .8, y + .055 * w), (0, y + .075 * w), (r * .75, y + .02 * w), (r, y - .07 * w)]
        g = [(-r, y), (-r * .72, y - ht * .34), (-haut, y - ht)]
        d = [(haut, y - ht), (r * .74, y - ht * .42), (r, y - .07 * w)]
        f.forme(g + d + av[::-1], s["toit"], e)
        f.voile([(l * .3, y + .06 * w), (haut * .4, y - ht), (haut, y - ht), (r * .74, y - ht * .42), (r, y - .07 * w)], (*teinte(s["toit"], -.6), 150))
        for u in np.linspace(-.85, .8, 8):
            f.ligne([(haut * u, y - ht * .96), (r * .62 * u, y - ht * .38), (r * .9 * u, y + .03 * w)], teinte(s["toit"], -.45), e * .55)
        f.ligne(av, s["arete"], e * 1.3)
        f.ligne([(a, b + e) for a, b in av], ENCRE, e * .8)
        f.ligne(g, s["arete"], e)
        y -= ht * .72
    f.ligne([(0, y - .10 * w), (0, y - .36 * w)], ENCRE, e * 1.5)
    f.ovale(0, y - .36 * w, .05 * w, .05 * w, (226, 184, 96), e)
    return f.fin(bool(rng.integers(2)))


def cheminee(rng, t, fumee=True, feu=True):
    f = Plume(t * .75, t * 1.75, t * .95, t * .2)
    e = max(.9, t * .03)
    c = teinte((122, 88, 78), rng.uniform(-.15, .1))
    f.ovale(.14 * t, .02 * t, .36 * t, .10 * t, (44, 32, 48, 110))
    if fumee:
        for i in range(7):
            u = i / 6
            r = (.09 + .15 * u) * t
            x, y = (.02 + .55 * u ** 1.5) * t, (-1.0 - .62 * u) * t
            f.d.ellipse([v for q in f.p([(x - r, y - r * .8), (x + r, y + r * .8)]) for v in q], fill=(214 - int(70 * u), 200 - int(70 * u), 190 - int(62 * u), int(205 * (1 - u * .72))))
    f.forme([(-.20 * t, 0), (.20 * t, 0), (.115 * t, -.98 * t), (-.115 * t, -.98 * t)], c, e)
    f.voile([(.03 * t, 0), (.20 * t, 0), (.115 * t, -.98 * t), (.02 * t, -.98 * t)], (40, 20, 34, 150))
    for y in (.2, .42, .62, .80):
        l = (.19 - .08 * y) * t
        f.ligne([(-l, -y * t), (0, -(y - .02) * t), (l, -y * t)], (64, 44, 42), e * 1.4)
    f.ovale(0, -.98 * t, .135 * t, .045 * t, (60, 40, 40), e)
    if feu:
        f.halo(0, -.99 * t, .24 * t, (255, 140, 50), 1)
        f.forme([(-.07 * t, 0), (.07 * t, 0), (.07 * t, -.12 * t), (0, -.18 * t), (-.07 * t, -.12 * t)], (255, 150, 60), e * .8)
        f.halo(0, -.06 * t, .2 * t, (255, 160, 70), .9)
    return f.fin()


def observatoire(rng, t):
    f = Plume(t * .85, t * 1.15, t * .95, t * .2)
    e = max(1.0, t * .022)
    f.ovale(.12 * t, .02 * t, .62 * t, .13 * t, (44, 32, 48, 100))
    bloc(f, 0, .05 * t, 1.1 * t, .08 * t, (186, 168, 140), e, .12)
    f.forme([(-.34 * t, -.04 * t), (.34 * t, -.04 * t), (.34 * t, -.34 * t), (-.34 * t, -.34 * t)], (222, 206, 178), e)
    f.voile([(.08 * t, -.04 * t), (.34 * t, -.04 * t), (.34 * t, -.34 * t), (.08 * t, -.34 * t)], (74, 48, 60, 120))
    for x in (-.24, -.08, .08, .24):
        f.forme([((x - .04) * t, -.04 * t), ((x + .04) * t, -.04 * t), ((x + .04) * t, -.20 * t), (x * t, -.26 * t), ((x - .04) * t, -.20 * t)], (255, 204, 118), e * .8)
    d = [(.38 * t * math.cos(a), (-.34 - .40 * math.sin(a)) * t) for a in np.linspace(math.pi, 0, 17)]
    f.forme(d, (62, 96, 112), e)
    f.voile(d[9:] + [(.08 * t, -.34 * t)], (20, 26, 50, 140))
    f.ligne(d[1:7], (170, 204, 204), e * 1.4)
    f.ligne([(-.38 * t, -.34 * t), (.38 * t, -.34 * t)], (214, 176, 98), e * 2.6)
    f.forme([(-.05 * t, -.36 * t), (.09 * t, -.36 * t), (.07 * t, -.72 * t), (-.02 * t, -.73 * t)], (30, 30, 48), e * .8)
    f.ligne([(.0, -.5 * t), (.34 * t, -.94 * t)], ENCRE, .10 * t + e)
    f.ligne([(.0, -.5 * t), (.34 * t, -.94 * t)], (212, 172, 92), .085 * t)
    f.ligne([(.32 * t, -.98 * t), (.39 * t, -.93 * t)], (250, 222, 150), .03 * t)
    f.ovale(-.50 * t, -.22 * t, .11 * t, .13 * t, None, e * 1.6, (190, 142, 66))
    f.ligne([(-.60 * t, -.14 * t), (-.40 * t, -.30 * t)], (190, 142, 66), e * 1.6)
    f.ligne([(-.50 * t, -.09 * t), (-.50 * t, .02 * t)], ENCRE, e * 1.8)
    return f.fin()


def voilier(rng, t, voile=(240, 224, 192), coque=(122, 78, 50), miroir=None):
    f = Plume(t * .75, t * 1.12, t * .75, t * .25)
    e = max(.9, t * .028)
    f.ovale(.04 * t, .05 * t, .56 * t, .09 * t, (18, 48, 60, 120))
    for x, h, l in ((-.02, 1.0, .40), (.26, .66, .24)):
        f.ligne([(x * t, -.1 * t), (x * t, -h * t)], ENCRE, e * 1.8)
        b = [(x * t, -h * .98 * t), ((x - l * .55) * t, -h * .78 * t), ((x - l) * t, -h * .42 * t), ((x - l * .92) * t, -.18 * t), ((x + .0) * t, -.16 * t)]
        f.forme(lisser(b, 5), voile, e)
        f.voile(lisser([(x * t, -h * .9 * t), ((x - l * .2) * t, -h * .55 * t), ((x - l * .24) * t, -.17 * t), (x * t, -.16 * t)], 4), (150, 104, 84, 110))
        for u in (.32, .5, .68):
            f.ligne([(x * t, -h * (1 - u * .8) * t), ((x - l * (.5 + u * .5)) * t, -h * (.98 - u * .84) * t)], teinte(voile, -.42), e * .6)
    f.forme(lisser([(-.52 * t, -.17 * t), (-.40 * t, .03 * t), (-.1 * t, .09 * t), (.26 * t, .07 * t), (.46 * t, -.04 * t), (.58 * t, -.22 * t)], 5) + [(.36 * t, -.12 * t), (0, -.08 * t), (-.34 * t, -.10 * t)], coque, e)
    f.fuseau([(-.44 * t, -.06 * t), (0, .02 * t), (.48 * t, -.10 * t)], teinte(coque, .35), e * 1.4, .5)
    f.ovale(.52 * t, -.26 * t, .035 * t, .045 * t, (255, 196, 96), e * .6)
    for x in (-.5, -.16, .3):
        f.fuseau([(x * t, .11 * t), ((x + .12) * t, .09 * t), ((x + .26) * t, .12 * t)], (220, 236, 226), e * 1.1, .2)
    return f.fin(bool(rng.integers(2)) if miroir is None else miroir)


def lanterne(rng, t, c=(255, 190, 96)):
    f = Plume(t * .5, t * 1.15, t * .5, t * .15)
    e = max(.8, t * .05)
    f.halo(0, -.82 * t, .48 * t, c, .85)
    f.ligne([(0, 0), (0, -.7 * t)], ENCRE, .09 * t)
    f.forme([(-.11 * t, -.66 * t), (.11 * t, -.66 * t), (.13 * t, -.94 * t), (-.13 * t, -.94 * t)], c, e)
    f.halo(0, -.8 * t, .13 * t, (255, 250, 220), 1)
    f.forme([(-.19 * t, -.93 * t), (0, -1.1 * t), (.19 * t, -.93 * t)], (70, 54, 52), e * .7)
    return f.fin()


def enclos(rng, w, betes=0, culture=False):
    """Clôture vue de trois quarts, avec labours ou bêtes."""
    f = Plume(w * .75, w * .62, w * .75, w * .30)
    e = max(.8, w * .022)
    C = [(-.55 * w, .02 * w), (.12 * w, .20 * w), (.60 * w, -.06 * w), (-.06 * w, -.26 * w)]
    f.forme(C, (176, 158, 92) if culture else (166, 178, 100), 0)
    if culture:
        for i in range(1, 8):
            u = i / 8
            a, b = mel(np.array(C[0]), np.array(C[3]), u), mel(np.array(C[1]), np.array(C[2]), u)
            f.ligne([tuple(a), tuple(b)], (112, 82, 50) if i % 2 else (134, 156, 74), e * 2.2)
    for _ in range(betes):
        u, v = rng.uniform(.2, .8, 2)
        x, y = mel(mel(np.array(C[0]), np.array(C[1]), u), mel(np.array(C[3]), np.array(C[2]), u), v)
        bete(f, x, y, w * .10, rng)
    ordre = [(C[3], C[0]), (C[3], C[2]), (C[0], C[1]), (C[1], C[2])]
    for a, b in ordre:
        a, b = np.array(a), np.array(b)
        n = 5
        for z in (.05, .10):
            f.ligne([tuple(a - [0, z * w]), tuple(b - [0, z * w])], (128, 88, 56), e * 1.3)
        for i in range(n + 1):
            x, y = mel(a, b, i / n)
            f.ligne([(x, y), (x, y - .14 * w)], ENCRE, e * 2.4)
            f.ligne([(x, y), (x, y - .13 * w)], (166, 120, 78), e * 1.2)
    return f.fin(bool(rng.integers(2)))


def bete(f, x, y, t, rng, c=None):
    c = c or ((232, 216, 188), (150, 106, 72), (196, 160, 116))[rng.integers(3)]
    e = max(.7, t * .09)
    s = rng.choice((-1, 1))
    for dx in (-.3, -.16, .18, .3):
        f.ligne([(x + dx * t, y), (x + dx * t, y - .3 * t)], ENCRE, e * 1.5)
    f.ovale(x, y - .48 * t, .46 * t, .27 * t, c, e)
    f.ovale(x + s * .48 * t, y - .72 * t, .18 * t, .15 * t, teinte(c, -.15), e)
    f.fuseau([(x + s * .44 * t, y - .84 * t), (x + s * .40 * t, y - 1.02 * t), (x + s * .54 * t, y - 1.12 * t)], ENCRE, e * 1.4, .3)


def troupeau(rng, t, n=3, c=None):
    f = Plume(t * 1.5, t * 1.4, t * 1.5, t * .5)
    for i in range(n):
        bete(f, (i - (n - 1) / 2) * t * .95 + rng.uniform(-.1, .1) * t, rng.uniform(-.35, .3) * t, t * rng.uniform(.75, .95), rng, c)
    return f.fin()


def rocher(rng, t, c=(168, 154, 130)):
    f = Plume(t * .75, t * .85, t * .85, t * .2)
    e = max(.8, t * .05)
    f.ovale(.12 * t, .02 * t, .5 * t, .12 * t, (44, 32, 48, 90))
    p = [(-.45, 0), (-.40, -.32), (-.18, -.62), (.08, -.58), (.30, -.36), (.44, 0)]
    p = [((x + rng.uniform(-.05, .05)) * t, (y + rng.uniform(-.06, .06) * (y < 0)) * t) for x, y in p]
    f.forme(p, c, e)
    m = (rng.uniform(-.06, .06) * t, -.30 * t)
    f.voile([p[3], p[4], p[5], (.02 * t, 0), m], (*teinte(c, -.75), 170))
    f.voile([p[1], p[2], p[3], m], (*teinte(c, .6), 150))
    f.ligne([p[3], m, (.02 * t, 0)], teinte(c, -.6), e * .7)
    f.ligne([p[1], m], teinte(c, -.4), e * .6)
    return f.fin(bool(rng.integers(2)))


def ecaille(rng, t):
    """Plaque de mue dressée comme un auvent."""
    f = Plume(t * .85, t * 1.1, t * .85, t * .2)
    e = max(.9, t * .03)
    c = teinte((206, 190, 158), rng.uniform(-.1, .1))
    f.ovale(.08 * t, .02 * t, .60 * t, .13 * t, (44, 32, 48, 100))
    dos = lisser([(-.58 * t, .0), (-.52 * t, -.42 * t), (-.22 * t, -.82 * t), (.22 * t, -.86 * t), (.56 * t, -.52 * t), (.66 * t, -.08 * t)], 6)
    f.forme(dos + lisser([(.66 * t, -.08 * t), (.34 * t, -.40 * t), (.0, -.46 * t), (-.34 * t, -.26 * t), (-.58 * t, 0)], 5), c, e)
    f.forme(lisser([(.60 * t, -.06 * t), (.34 * t, -.40 * t), (.0, -.46 * t), (-.34 * t, -.26 * t), (-.52 * t, 0)], 5), (72, 54, 56), e)
    for k in (.84, .68):
        f.ligne([(x * k + .02 * t, y * (k + .08) - .02 * t) for x, y in dos[4:-5]], teinte(c, -.35), e * .8)
    f.ligne([(x * .95, y * .96) for x, y in dos[6:15]], teinte(c, .6), e * 1.3)
    return f.fin(bool(rng.integers(2)))


def ancre(rng, t):
    """L'Ancre : fer rouillé planté dans le corps du Titan, avec sa chaîne."""
    f = Plume(t * .8, t * 1.3, t * .9, t * .3)
    e = max(1.0, t * .024)
    c = (150, 84, 56)
    f.halo(0, 0, .62 * t, (255, 110, 60), .6)
    for i in range(7):
        f.ovale((.16 + .09 * i) * t, (-.98 + .055 * i * i * .5) * t, .065 * t, .04 * t, None, e * 2.2, (92, 66, 56))
    f.ovale(0, -1.10 * t, .11 * t, .11 * t, None, .06 * t, ENCRE)
    f.ovale(0, -1.10 * t, .10 * t, .10 * t, None, .035 * t, c)
    f.forme([(-.07 * t, -1.0 * t), (.07 * t, -1.0 * t), (.09 * t, -.05 * t), (-.09 * t, -.05 * t)], c, e)
    f.voile([(.01 * t, -1.0 * t), (.07 * t, -1.0 * t), (.09 * t, -.05 * t), (.01 * t, -.05 * t)], (50, 20, 30, 150))
    f.forme([(-.34 * t, -.88 * t), (.34 * t, -.88 * t), (.34 * t, -.78 * t), (-.34 * t, -.78 * t)], teinte(c, .12), e)
    ar = [(.55 * t * math.cos(a), -.28 * t + .36 * t * math.sin(a)) for a in np.linspace(math.pi, 0, 15)]
    br = [(.40 * t * math.cos(a), -.30 * t + .22 * t * math.sin(a)) for a in np.linspace(0, math.pi, 15)]
    f.forme(ar + br, c, e)
    f.voile(ar[8:] + br[:7], (50, 20, 30, 140))
    for s in (-1, 1):
        f.forme([(s * .62 * t, -.20 * t), (s * .52 * t, -.52 * t), (s * .34 * t, -.24 * t)], teinte(c, .1 if s < 0 else -.3), e)
    for _ in range(9):
        x, y = rng.uniform(-.08, .06) * t, rng.uniform(-.95, -.1) * t
        f.ovale(x, y, .02 * t, .03 * t, (206, 122, 66))
    return f.fin()


def fontaine(rng, t):
    f = Plume(t * .7, t * .95, t * .7, t * .25)
    e = max(.9, t * .034)
    f.ovale(.06 * t, .03 * t, .56 * t, .18 * t, (44, 32, 48, 90))
    f.ovale(0, .0, .50 * t, .17 * t, (172, 156, 130), e)
    f.ovale(0, -.06 * t, .50 * t, .17 * t, (214, 198, 166), e)
    f.ovale(0, -.06 * t, .39 * t, .12 * t, (86, 156, 158), e * .8)
    f.forme([(-.06 * t, -.08 * t), (.06 * t, -.08 * t), (.045 * t, -.46 * t), (-.045 * t, -.46 * t)], (206, 190, 158), e)
    f.ovale(0, -.46 * t, .19 * t, .065 * t, (214, 198, 166), e)
    for s in (-1, 1):
        f.fuseau([(0, -.66 * t), (s * .15 * t, -.60 * t), (s * .22 * t, -.36 * t), (s * .25 * t, -.10 * t)], (216, 240, 236), .04 * t, .3)
    return f.fin()


def etal(rng, t):
    """Étal de marché sous sa toile rayée."""
    f = Plume(t * .75, t * .95, t * .75, t * .2)
    e = max(.8, t * .035)
    c = ((186, 70, 56), (66, 128, 128), (206, 148, 70))[rng.integers(3)]
    f.ovale(.06 * t, .02 * t, .52 * t, .11 * t, (44, 32, 48, 90))
    for x in (-.40, .40):
        f.ligne([(x * t, 0), (x * t, -.52 * t)], (92, 60, 42), e * 2)
    f.forme([(-.42 * t, -.02 * t), (.42 * t, -.02 * t), (.42 * t, -.22 * t), (-.42 * t, -.22 * t)], (164, 112, 72), e)
    for i in range(4):
        f.ovale((-.28 + .19 * i) * t, -.25 * t, .07 * t, .05 * t, ((222, 178, 96), (196, 82, 60), (130, 160, 96), (232, 214, 176))[(i + int(rng.integers(4))) % 4], e * .6)
    f.forme([(-.56 * t, -.44 * t), (.56 * t, -.44 * t), (.40 * t, -.74 * t), (-.40 * t, -.74 * t)], (238, 224, 196), e)
    for i in range(3):
        a, b = -.56 + .373 * i, -.40 + .267 * i
        f.forme([(a * t, -.44 * t), ((a + .187) * t, -.44 * t), ((b + .133) * t, -.74 * t), (b * t, -.74 * t)], c, 0)
    f.ligne([(-.56 * t, -.44 * t), (.56 * t, -.44 * t)], ENCRE, e)
    return f.fin(bool(rng.integers(2)))


def echelle(rng, h, a=0.0):
    f = Plume(h * .5, h * 1.1, h * .5, h * .1)
    e = max(.8, h * .03)
    d = math.tan(a) * h
    for s in (-1, 1):
        f.ligne([(s * .1 * h, 0), (s * .1 * h + d, -h)], ENCRE, e * 2.4)
        f.ligne([(s * .1 * h, 0), (s * .1 * h + d, -h)], (176, 128, 80), e * 1.1)
    for u in np.linspace(.1, .92, 7):
        f.ligne([(-.1 * h + d * u, -h * u), (.1 * h + d * u, -h * u)], (120, 82, 52), e * 1.4)
    return f.fin()


def touffe(rng, genre, t):
    """Petites herbes, fougères, roseaux, fleurs-lampes ou braises."""
    f = Plume(t * .8, t * 1.1, t * .8, t * .25)
    c = {"herbe": (92, 116, 58), "fougere": (72, 108, 60), "roseau": (150, 142, 84), "fleur": (96, 118, 66), "epine": (128, 62, 62), "braise": (112, 60, 48), "page": (206, 192, 156)}[genre]
    c = teinte(c, rng.uniform(-.2, .15))
    n = 5 if genre != "braise" else 4
    for i in range(n):
        a = (i - (n - 1) / 2) * .34 + rng.uniform(-.1, .1)
        l = t * rng.uniform(.6, .95) * (1.15 if genre == "roseau" else .9)
        q = [(0, 0), (l * .5 * math.sin(a * .7), -l * .55), (l * math.sin(a), -l * math.cos(a) * (.75 if genre == "fougere" else 1))]
        f.fuseau(q, teinte(c, -.55), t * .20, .2)
        f.fuseau(q, c, t * .11, .2)
        if genre in ("fleur", "braise", "roseau") and i % 2 == 0:
            k = {"fleur": (250, 184, 76), "braise": (240, 104, 48), "roseau": (134, 92, 56)}[genre]
            f.ovale(*q[-1], t * .13, t * (.13 if genre != "roseau" else .24), k, t * .05)
    return f.fin()


# ---------------------------------------------------------------- monde

class Monde:
    """Le monde produit par le générateur C++ : grilles, objets et plantes."""

    def __init__(self, export, travail):
        gen = Path(travail) / "gen"
        gen.mkdir(parents=True, exist_ok=True)
        binaire, tables, sortie = gen / "aelyra-world", gen / "tables.json", gen / "orea"
        if not (sortie / "plants.csv").exists():
            sortie.mkdir(exist_ok=True)
            for quoi, ou in (("native", binaire), ("tables", tables)):
                subprocess.run([sys.executable, "-m", "tools.world.build", quoi, str(ou)], cwd=export, check=True)
            subprocess.run([str(binaire), str(tables), "--out", str(sortie), "--step", "2", "--quiet"], check=True)
        self.w = json.loads((sortie / "world.json").read_text("utf-8"))
        meta = json.loads((sortie / "layers.json").read_text("utf-8"))
        n = meta["size"]
        self.h = ((np.fromfile(sortie / "height.r16", np.uint16).reshape(n, n).astype(np.float32)) - 32768) / 128 * meta["z_scale"] / 100
        self.sol = np.fromfile(sortie / "surface.rgba8x2", np.uint8).reshape(n, n, 8).astype(np.float32) / 255
        self.zone = np.fromfile(sortie / "zones.r8", np.uint8).reshape(505, 505)
        self.marche = np.fromfile(sortie / "walk.r8", np.uint8).reshape(1009, 1009)
        t = json.loads(tables.read_text("utf-8"))
        self.index = {z["id"]: i for i, z in enumerate(self.w["zones"])}
        self.especes = {e["id"]: e for e in t["flora"]["species"]}
        self.plantes = []
        for ligne in (sortie / "plants.csv").read_text("utf-8").splitlines()[1:]:
            c = ligne.split(",")
            self.plantes.append((c[1], float(c[3]) / 100, float(c[4]) / 100, float(c[7]), float(c[8])))
        # Teintes de chaque milieu, étalées hors des zones pour que rien ne reste sans couleur.
        biomes = {b["id"]: b for b in t["biomes"]["biomes"]}
        connu = (self.zone != 255).astype(np.float32)
        self.pal = {}
        for quoi in ("grass", "earth", "rock", "sand"):
            c = np.zeros((505, 505, 3), np.float32)
            for i, z in enumerate(self.w["zones"]):
                c[self.zone == i] = hexa(biomes[z["biome"]][quoi])
            out, poids = flou(c, 1.6), flou(connu, 1.6)
            for s in (5, 18, 60, 160):
                a, b = flou(c, s), flou(connu, s)
                m = seuil(poids, .02, .35)[..., None]
                out = np.where(poids[..., None] > 1e-3, out / np.maximum(poids, 1e-3)[..., None], 0)
                out = mel(a / np.maximum(b, 1e-4)[..., None], out, m)
                poids = np.maximum(poids, np.minimum(1, b * 30))
            self.pal[quoi] = np.clip(out, 0, 1)
        self.ash = np.isin(self.zone, [self.index["ash_ravine"]]).astype(np.float32)


class Carte:
    """Une feuille : son cadrage et ses pixels de travail (suréchantillonnés `S` fois)."""

    def __init__(self, ident, k, cx, cy, W=512, S=3, utile=(19, 0, 493, 512)):
        self.id, self.k, self.W, self.S, self.N, self.K = ident, k, W, S, W * S, k * S
        self.x0, self.y0, self.utile = cx - W / 2 / k, cy - W / 2 / k, utile
        self.rng = np.random.default_rng([ord(c) for c in ident])
        self.objets, self.pris = [], []

    def px(self, x, y):
        return (x - self.x0) * self.K, (y - self.y0) * self.K

    def grille(self, g, pas, org=-2016.0, vide=None):
        """Prélève une grille du monde (n x n, un nœud tous les `pas` mètres) au pas de la feuille."""
        if g.ndim == 3:
            return np.stack([self.grille(g[..., i], pas, org, vide) for i in range(g.shape[2])], -1)
        a = 1 / (self.K * pas)
        bord = float(g[0, 0]) if vide is None else vide
        im = Image.fromarray(g.astype(np.float32))
        return np.asarray(im.transform((self.N, self.N), Image.Transform.AFFINE, (a, 0, (self.x0 - org) / pas + .5, 0, a, (self.y0 - org) / pas + .5), BICUBIQUE, fillcolor=bord))

    def cadre(self):
        """Distance au bord utile, en pixels de sortie."""
        N, S = self.N, self.S
        x, y = np.arange(N, dtype=np.float32) / S, np.arange(N, dtype=np.float32) / S
        a, b, c, d = self.utile
        dx, dy = np.minimum(x - a, c - x), np.minimum(y - b, d - y)
        return np.minimum(dx[None, :], dy[:, None])

    def affine(self):
        k = self.k
        return {"px_par_m": round(k, 6), "matrice": [[round(k, 6), 0, round(-self.x0 * k, 4)], [0, round(k, 6), round(-self.y0 * k, 4)]]}


# ---------------------------------------------------------------- peinture

def parchemin(rng, N, S, base=PARCHEMIN):
    t = bruit(rng, (N, N), 90 * S, 4) * .045 + bruit(rng, (N, N), 14 * S, 3) * .018 + bruit(rng, (N, N), 1.6 * S, 2) * .016
    img = base[None, None] * (1 + t[..., None] * np.array([.8, 1.0, 1.25], np.float32))
    taches = seuil(bruit(rng, (N, N), 40 * S, 3), .55, 1.0)
    return np.clip(img * (1 - taches[..., None] * np.array([.03, .06, .10], np.float32)), 0, 1).astype(np.float32)


def lavis(img, couleur, densite):
    """Pose un pigment transparent : la densité creuse la couleur, le parchemin reste dessous."""
    t = np.clip(np.asarray(couleur, np.float32) / PARCHEMIN, .015, 1.12)
    img *= t ** np.asarray(densite, np.float32)[..., None]
    return img


def gris_sepia(c, part):
    l = (c @ np.array([.3, .59, .11], np.float32))[..., None]
    return mel(c, np.clip(SEPIA * .55 + l * np.array([.62, .55, .44], np.float32), 0, 1), part)


def peindre_fond(ca, f):
    """Lavis du sol et de l'eau, ombres du relief, contours à l'encre.

    f : H (hauteur en m), coul (couleur du sol), eau (0-1), dedans (0-1), et au choix lac, vide, estran, pente_ref.
    """
    N, S, rng = ca.N, ca.S, ca.rng
    H, eau, dedans = f["H"], f["eau"], f["dedans"]
    vide = f.get("vide", np.zeros_like(H))
    cad = ca.cadre() + bruit(rng, (N, N), 26 * S, 3) * 13
    fondu = seuil(cad, 0, 34)
    img = parchemin(rng, N, S)
    grain = bruit(rng, (N, N), 1.1 * S, 2)
    nuage = bruit(rng, (N, N), 34 * S, 4)
    ref = f.get("pente_ref", 1.0)

    # Relief : deux échelles d'ombre, lumière en haut à gauche.
    h1, h2 = flou(H, 1.0 * S), flou(H, 4.5 * S)
    def pente(h):
        gy, gx = np.gradient(h)
        return gx * ca.K, gy * ca.K
    gx1, gy1 = pente(h1)
    gx2, gy2 = pente(h2)
    ombre = np.tanh((gx1 + gy1) * .62 / ref) * .55 + np.tanh((gx2 + gy2) * .80 / ref) * .60
    ombre += nuage * .06
    pas = 3.2
    q = ombre * pas + bruit(rng, (N, N), 5 * S, 2) * .30
    marche = (np.floor(q) + seuil(q - np.floor(q), .30, .70)) / pas      # lavis superposés plutôt que dégradé
    ombre = mel(ombre, marche, .55)
    raide = np.hypot(gx1, gy1) / ref
    gx1, gy1, gx2, gy2 = (v.astype(np.float16) for v in (gx1, gy1, gx2, gy2))
    del h1, h2, q, marche

    # Sol.
    terre = 1 - np.maximum(eau, vide)
    fort = dedans + (1 - dedans) * .42 * fondu
    lisiere = 4 * dedans * (1 - dedans)
    coul = f.pop("coul") * (1 + nuage[..., None] * np.array([.10, .07, .03], np.float32))
    coul = mel(gris_sepia(coul, .72), coul, dedans[..., None])
    dens = fort * (1.02 + nuage * .16 + grain * .07) + lisiere * .30
    sol = np.ones((N, N, 3), np.float32) * PARCHEMIN
    lavis(sol, coul, dens)
    o = np.clip(-ombre, 0, 1.2) * fort
    lavis(sol, np.array([.46, .40, .50], np.float32), o * 1.05)
    l = np.clip(ombre, 0, 1.1)[..., None] * (.18 + .26 * fort[..., None])
    sol = sol + (CREME - sol) * l
    del coul, dens, lisiere, o, l
    sol = touches(np.clip(sol, 0, 1), max(1, int(round(S * .8))))

    # Eau : clair au bord, profond au large.
    d_terre = distance(eau < .5, int(34 * S)) / S if eau.any() else np.full((N, N), 99, np.float32)
    d_eau = distance(eau >= .5, int(6 * S)) / S if eau.any() else np.full((N, N), 99, np.float32)
    prof = seuil(d_terre + nuage * 5, 0, 26)
    mer = np.empty((N, N, 3), np.float32)
    ce, cp = f.get("teintes_eau", (np.array([.56, .72, .67], np.float32), np.array([.155, .345, .395], np.float32)))
    mer[:] = mel(ce, cp, prof[..., None])
    large = np.clip(flou(dedans, 22 * S) * 2.2, 0, 1)
    dm = (.40 + .60 * np.maximum(large, f.get("mer_partout", 0))) * seuil(cad, -4, 60) * (1 + nuage * .16 + grain * .05)
    eau_img = np.ones((N, N, 3), np.float32) * PARCHEMIN
    lavis(eau_img, mer, dm)
    del mer, prof, large
    if "estran" in f:
        e = f["estran"][..., None] * seuil(cad, 0, 40)[..., None]
        eau_img += (np.array([.80, .80, .66], np.float32) * (1 + nuage[..., None] * .06) - eau_img) * e * .72
    eau_img = touches(np.clip(eau_img, 0, 1), max(1, int(round(S * .8))))
    # Ondes parallèles à la côte.
    fil = bruit(rng, (N, N), 9 * S, 2)
    for i, (d, a) in enumerate(((3.2, .60), (6.6, .42), (11.2, .28), (17.5, .18))):
        l = np.exp(-((d_terre - d - fil * 1.1) / (.50 + .05 * i)) ** 2) * seuil(fil + bruit(rng, (N, N), 17 * S, 1) * .8, -.45 + .16 * i, .1 + .16 * i)
        eau_img += (np.array([.90, .96, .90], np.float32) - eau_img) * (l * a * np.minimum(1, dm * 1.3))[..., None]
    b = np.exp(-(d_terre / 2.0) ** 2) * dm * .30                             # l'ombre de la rive sur l'eau
    lavis(eau_img, np.array([.30, .42, .46], np.float32), b * eau)

    m = seuil(eau, .35, .65)[..., None]
    peint = sol * (1 - m) + eau_img * m
    del sol, eau_img, b, l, fil, grain, m
    # Gouffres : violet sombre et lueur rouge au fond.
    if vide.any():
        dv = distance(vide < .5, int(10 * S)) / S
        c = mel(np.array([.40, .20, .22], np.float32), np.array([.10, .055, .12], np.float32), seuil(dv + nuage, .4, 4.2)[..., None])
        v = (seuil(vide, .3, .7) * np.maximum(fort, .62 * fondu))[..., None]
        peint = peint * (1 - v) + c * v
    img *= peint / PARCHEMIN
    del peint
    ca.fondu, ca.fort, ca.raide, ca.d_terre, ca.dedans, ca.eau, ca.vide = fondu, fort, raide, d_terre, dedans, eau, vide

    # Encre : côte, plis du relief, hachures.
    encre = np.zeros((N, N), np.float32)
    trait = 1 + bruit(rng, (N, N), 12 * S, 2) * .45
    cote = np.where(eau >= .5, d_terre, d_eau)
    encre = np.maximum(encre, seuil(trait * .95 - cote, -.25, .45) * np.maximum(.85 * seuil(cad, 4, 40), dedans) * .92)
    if "contour" in f:
        g = f["contour"]
        cg = np.where(g >= .5, distance(g < .5, 4 * S), distance(g >= .5, 4 * S)) / S
        encre = np.maximum(encre, seuil(trait * 1.1 - cg, -.25, .45) * np.maximum(.8 * fondu, dedans) * .94)
    if vide.any():
        cv = np.where(vide >= .5, dv, distance(vide >= .5, 4 * S) / S)
        encre = np.maximum(encre, seuil(trait * .9 - cv, -.25, .45) * np.maximum(.7 * fondu, dedans))
    pli = (flou(H, 1.2 * S) - flou(H, 3.4 * S)) / (3.4 / ca.k * .16 * ref)
    encre = np.maximum(encre, seuil(-pli, .55, 1.7) * .50 * terre * fort * (.75 + .5 * trait - .4))
    cl = seuil(pli, .5, 1.6) * .38 * terre * fort
    img += (CREME - img) * cl[..., None]
    lignes = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(lignes)
    n = int(ca.W * ca.W / 26)
    X, Y = rng.integers(2, N - 2, n), rng.integers(2, N - 2, n)
    r, om = raide[Y, X], ombre[Y, X]
    bon = (terre[Y, X] > .9) & (rng.random(n) < seuil(r, .42, 1.3) * (.30 + .75 * np.clip(-om, 0, 1))) & (rng.random(n) < .12 + fort[Y, X])
    for x, y in zip(X[bon], Y[bon]):
        lg = S * rng.uniform(4.0, 9.5)
        gx, gy = -gx2[y, x] - .5 * gx1[y, x], -gy2[y, x] - .5 * gy1[y, x]
        g = math.hypot(gx, gy) + 1e-6
        ux, uy = gx / g, gy / g
        w = S * rng.uniform(.30, .52)
        p = [(x + ux * lg * u - uy * lg * .10 * math.sin(u * 3), y + uy * lg * u + ux * lg * .10 * math.sin(u * 3)) for u in (0, .33, .66, 1)]
        a = [(px - uy * w * (1 - u * .85), py + ux * w * (1 - u * .85)) for (px, py), u in zip(p, (0, .33, .66, 1))]
        b = [(px + uy * w * (1 - u * .85), py - ux * w * (1 - u * .85)) for (px, py), u in zip(p, (0, .33, .66, 1))]
        d.polygon(a + b[::-1], fill=int(150 + 60 * rng.random()))
    encre = np.maximum(encre, np.asarray(lignes, np.float32) / 255 * (terre > .5) * (.30 + .55 * fort) * .80)
    ca.img = np.clip(img, 0, 1)
    poser_encre(ca, encre)


def poser_encre(ca, a, c=ENCRE):
    ca.img += (np.array(c, np.float32) / 255 - ca.img) * np.clip(a, 0, 1)[..., None]


def vagues(ca, densite=1.0):
    """Vaguelettes à la plume, posées sur l'eau."""
    N, S, rng = ca.N, ca.S, ca.rng
    clair, sombre = Image.new("L", (N, N), 0), Image.new("L", (N, N), 0)
    dc, ds = ImageDraw.Draw(clair), ImageDraw.Draw(sombre)
    gen = Semis(13 * S)
    for _ in range(int(ca.W * ca.W / 230 * densite)):
        x, y = rng.uniform(0, N, 2)
        if ca.eau[int(y), int(x)] < .9 or ca.d_terre[int(y), int(x)] < 9 or not gen.libre(x, y, 11 * S * rng.uniform(.8, 1.5)):
            continue
        gen.ajoute(x, y, 0)
        l = S * rng.uniform(2.4, 4.2)
        for k in range(rng.integers(1, 4)):
            ox, oy = x + (k - 1) * l * 1.9, y + rng.uniform(-.6, .6) * S
            arc = [(ox + l * u, oy - l * .42 * math.sin(math.pi * (u + 1) / 2)) for u in np.linspace(-1, 1, 9)]
            dc.line(arc, fill=170, width=max(1, int(S * .62)))
            ds.line([(a, b + S * .85) for a, b in arc[1:-1]], fill=130, width=max(1, int(S * .55)))
    f = seuil(ca.cadre(), 2, 40)
    ca.img += (np.array([.88, .95, .90], np.float32) - ca.img) * (np.asarray(clair, np.float32) / 255 * f)[..., None]
    poser_encre(ca, np.asarray(sombre, np.float32) / 255 * f, (16, 44, 56))


class Semis:
    """Refuse deux objets trop proches."""

    def __init__(self, maille):
        self.m, self.c = maille, {}

    def libre(self, x, y, r):
        n = int(r / self.m) + 1
        i, j = int(x // self.m), int(y // self.m)
        for a in range(i - n, i + n + 1):
            for b in range(j - n, j + n + 1):
                for u, v, q in self.c.get((a, b), ()):
                    if (u - x) ** 2 + (v - y) ** 2 < max(r, q) ** 2:
                        return False
        return True

    def ajoute(self, x, y, r):
        self.c.setdefault((int(x // self.m), int(y // self.m)), []).append((x, y, r))


def trace(ca, pts, largeur, couleur, bord=None, pointille=None, force=1.0, eau=True):
    """Ligne souple : bord à l'encre, remplissage, ou perles espacées. Largeurs en pixels de sortie."""
    N, S = ca.N, ca.S
    P = np.array([ca.px(x, y) for x, y in pts], float)
    m = (P[:, 0] > -60) & (P[:, 0] < N + 60) & (P[:, 1] > -60) & (P[:, 1] < N + 60)
    if m.sum() < 2:
        return
    a = np.zeros(1) if len(P) < 2 else np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    dedans, dehors = Image.new("L", (N, N), 0), Image.new("L", (N, N), 0)
    d1, d2 = ImageDraw.Draw(dedans), ImageDraw.Draw(dehors)
    w, b = largeur * S, (largeur + 1.5) * S
    if pointille:
        pas = pointille * S
        for s in np.arange(pas * .5, a[-1], pas):
            x, y = np.interp(s, a, P[:, 0]), np.interp(s, a, P[:, 1])
            d2.ellipse([x - b / 2, y - b / 2, x + b / 2, y + b / 2], fill=255)
            d1.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=255)
    else:
        L = [tuple(v) for v in P]
        d2.line(L, fill=255, width=int(b + .5), joint="curve")
        d1.line(L, fill=255, width=int(w + .5), joint="curve")
    v = force * (.30 + .70 * ca.fort) * seuil(ca.cadre(), 0, 26)
    if bord is not None:
        poser_encre(ca, np.asarray(dehors, np.float32) / 255 * v * .85, bord)
    ca.img += (np.array(couleur, np.float32) / 255 - ca.img) * (np.asarray(dedans, np.float32) / 255 * v)[..., None]


def objet(ca, tampon, x, y, force=1.0, fantome=None, rang=0):
    """Range un tampon, pied posé en (x, y) pixels de travail. Hors zone, il devient un simple dessin sépia."""
    N = ca.N
    if fantome is None:
        i, j = int(min(N - 1, max(0, y))), int(min(N - 1, max(0, x)))
        fantome = ca.dedans[i, j] < .5
        if fantome:
            force *= .54 * float(ca.fondu[i, j])
    if force > .03:
        ca.objets.append((y + rang, tampon, x, y, force, fantome))


def poser_objets(ca):
    N, rng = ca.N, ca.rng
    grain = 1 + bruit(rng, (N, N), 2.2 * ca.S, 2) * .10 + bruit(rng, (N, N), 9 * ca.S, 2) * .07
    for _, (a, ox, oy), x, y, force, fantome in sorted(ca.objets, key=lambda o: o[0]):
        i, j = int(round(y - oy)), int(round(x - ox))
        h, w = a.shape[:2]
        i0, j0, i1, j1 = max(0, i), max(0, j), min(N, i + h), min(N, j + w)
        if i0 >= i1 or j0 >= j1:
            continue
        t = a[i0 - i:i1 - i, j0 - j:j1 - j]
        z = ca.img[i0:i1, j0:j1]
        c = t[..., :3]
        if fantome:
            l = (c @ np.array([.3, .59, .11], np.float32))[..., None]
            c = np.clip(np.array(ENCRE, np.float32) / 255 + l * np.array([.86, .80, .70], np.float32), 0, 1)
        else:
            c = c * grain[i0:i1, j0:j1, None]
        z += (c - z) * t[..., 3:] * force
    ca.objets = []


def finir(ca, chemin=None):
    """Grain du papier sur toute la feuille, réduction et léger piqué."""
    N, S, rng = ca.N, ca.S, ca.rng
    img = ca.img
    fibre = bruit(rng, (N, N), 1.0 * S, 1) * .020 + bruit(rng, (N, N), 3.4 * S, 2) * .022
    img = np.clip(img * (1 + fibre[..., None]), 0, 1)
    bord = 1 - seuil(ca.cadre() + bruit(rng, (N, N), 18 * S, 2) * 5, -6, 20)
    img = img * (1 - bord[..., None] * np.array([.07, .12, .19], np.float32))
    petit = redim(img, (ca.W, ca.W), LANCZOS)
    petit = petit + (petit - flou(petit, 1.0)) * .30
    out = np.dstack([np.clip(petit, 0, 1), np.ones((ca.W, ca.W), np.float32)])
    im = Image.fromarray((out * 255 + .5).astype(np.uint8), "RGBA")
    if chemin:
        im.save(chemin, optimize=True)
    return im


# ---------------------------------------------------------------- zones relevées

# Teintes des couronnes : sombre, moyen, clair.
FEUILLES = {
    "tide_maple": ("dome", ((112, 34, 44), (166, 56, 58), (210, 100, 86))), "rib_tree": ("fan", ((78, 104, 58), (118, 146, 78), (164, 186, 108))),
    "amber_tree": ("umbrella", ((146, 90, 34), (194, 136, 54), (226, 184, 98))), "sage_willow": ("weep", ((96, 122, 92), (136, 162, 122), (182, 200, 152))),
    "pod_tree": ("dome", ((86, 112, 54), (130, 156, 74), (180, 196, 106))), "shell_pine": ("flag", ((48, 78, 72), (72, 106, 90), (120, 152, 118))),
    "ash_wood": ("mort", ((60, 54, 54), (90, 80, 78), (150, 132, 120))), "folio": ("column", ((196, 178, 142), (226, 214, 184), (248, 240, 216))),
    "coral_tree": ("corail", ((158, 88, 78), (204, 134, 116), (238, 188, 164))), "suture_bramble": ("ronce", ((104, 34, 48), (150, 52, 58), (182, 84, 72))),
    "star_candle": ("cierge", ((108, 142, 196), (146, 178, 226), (208, 226, 252))),
    "vert": ("dome", ((70, 98, 54), (108, 138, 72), (160, 182, 104))), "sapin": ("sapin", ((44, 74, 66), (68, 102, 84), (118, 150, 112))),
}
BROUSSE = {"wing_fern": "fougere", "stitch_thorn": "epine", "tide_reed": "roseau", "ember_moss": "braise", "lamp_flower": "fleur", "page_grass": "page"}
ROUX = ("dome", ((134, 66, 34), (186, 108, 56), (222, 158, 92)))
PIERRES = {"leaf_stone": (178, 164, 138), "shell_shard": (160, 150, 130), "slag_stone": (92, 82, 80)}
CACHE = {}


def tampon(cle, faire, variantes=6):
    """Quelques variantes par sujet, dessinées une seule fois."""
    if cle not in CACHE:
        CACHE[cle] = []
    v = CACHE[cle]
    r = np.random.default_rng([abs(hash_stable(str(cle))), len(v)])
    if len(v) < variantes:
        v.append(faire(r))
        return v[-1]
    return v[tampon.rng.integers(len(v))]


tampon.rng = np.random.default_rng(5)


def hash_stable(s):
    h = 2166136261
    for c in s.encode():
        h = (h ^ c) * 16777619 & 0xFFFFFFFF
    return h


def champs(m, ca, ident=None):
    """Les champs du vrai monde, au cadrage de la feuille."""
    N, S, rng = ca.N, ca.S, ca.rng
    H = ca.grille(m.h, 2)
    H = flou(H, .5 * S)
    lac = seuil(ca.grille(((m.marche & 64) > 0).astype(np.float32), 4, vide=0), .3, .7)
    vide = seuil(ca.grille(((m.marche & 8) > 0).astype(np.float32), 4, vide=0), .3, .7)
    ond = bruit(rng, (N, N), 5 * S, 2) * .35
    mer = seuil(-.45 - H + ond * .6, -.35, .35) * (vide < .2)
    eau = np.maximum(mer, lac)
    estran = seuil(H + ond, -3.4, -1.9) * (lac < .5)
    if ident:
        g = (m.zone == m.index[ident]).astype(np.float32)
        d = ca.grille(flou(g, .9), 8, vide=0) + bruit(rng, (N, N), 9 * S, 3) * .16
        dedans = seuil(flou(d, 1.2 * S), .34, .66)
    else:
        dedans = np.ones((N, N), np.float32)
    # Une couche de sol à la fois : la grande carte tient ainsi en peu de mémoire.
    uni = lambda *c: np.array(c, np.float32)
    piles = (("grass", 1.0, (0,)), ("earth", 1.0, (1,)), ("rock", 1.0, (2,)), ("rock", uni(.90, .86, .84), (3,)), ("sand", 1.0, (4,)), ("earth", .82, (5,)), (None, uni(.30, .27, .27), (6,)), ("rock", 1.12, (7,)))
    total, coul = np.zeros((N, N), np.float32), np.zeros((N, N, 3), np.float32)
    for quoi in ("grass", "earth", "rock", "sand", None):
        P = ca.grille(m.pal[quoi], 8) if quoi else None
        for q, gain, (i,) in piles:
            if q == quoi:
                poids = np.clip(flou(ca.grille(m.sol[..., i], 2, vide=0), .9 * S), 0, 1)
                total += poids
                coul += (P * gain if quoi else gain) * poids[..., None]
    del P, poids
    coul /= np.maximum(total, .05)[..., None]
    g = (coul @ np.array([.3, .59, .11], np.float32))[..., None]
    coul = np.clip(g + (coul - g) * 1.22, 0, 1) * np.array([1.0, .95, .90], np.float32)
    vert = np.clip((coul[..., 1] - np.maximum(coul[..., 0], coul[..., 2])) * 5, 0, 1)[..., None]
    coul = coul * (1 - vert * (1 - np.array([1.03, .90, .95], np.float32)))
    return {"H": H, "coul": coul, "eau": eau, "lac": lac, "vide": vide, "estran": estran, "dedans": dedans}


def arene(rng, t):
    """Cercle de combat vu de haut et de biais : gradins, sable, bannières."""
    f = Plume(t * 1.1, t * .95, t * 1.1, t * .65)
    e = max(1.0, t * .018)
    c = (208, 190, 156)
    f.ovale(.06 * t, .04 * t, 1.02 * t, .54 * t, (44, 32, 48, 100))
    for i, (r, z) in enumerate(((1.0, .16), (.86, .11), (.72, .06))):
        f.ovale(0, 0, r * t, r * .52 * t, teinte(c, -.38), e)
        f.ovale(0, -z * t * .55, r * t, r * .52 * t, teinte(c, .16 * i - .05), e)
    f.ovale(0, 0, .56 * t, .29 * t, teinte(c, -.5), e)
    f.ovale(0, .02 * t, .55 * t, .275 * t, (226, 196, 138), e)
    f.ovale(0, .02 * t, .33 * t, .165 * t, None, e * 1.3, (170, 120, 74))
    f.ovale(0, .02 * t, .12 * t, .06 * t, (103, 216, 196), e)
    for a in np.linspace(0, 2 * math.pi, 14, endpoint=False):
        x, y = math.cos(a), math.sin(a) * .52
        f.ligne([(x * .60 * t, y * .60 * t), (x * .97 * t, y * .97 * t - .05 * t)], teinte(c, -.45), e * .8)
    for a in (2.6, 3.5, 4.3, 5.1, 5.9, .55):
        x, y = .93 * t * math.cos(a), .93 * .52 * t * math.sin(a) - .08 * t
        f.ligne([(x, y), (x, y - .40 * t)], ENCRE, e * 1.6)
        f.forme([(x, y - .40 * t), (x + .20 * t, y - .34 * t), (x, y - .20 * t)], (142, 88, 160), e)
    return f.fin()


def eraflure(rng, t):
    """Trois griffures dans la carapace."""
    f = Plume(t * .8, t * .8, t * .8, t * .5)
    for i, dx in enumerate((-.32, 0, .30)):
        p = [((dx + .24) * t, (-.62 + .05 * i) * t), ((dx + .02) * t, -.12 * t), ((dx - .20) * t, (.34 - .05 * i) * t)]
        f.fuseau(p, (40, 24, 28), .17 * t, .15)
        f.fuseau([(x + .02 * t, y) for x, y in p], (132, 60, 48), .08 * t, .1)
        f.fuseau([(x - .07 * t, y) for x, y in p], (224, 206, 172), .03 * t, .2)
    return f.fin()


def interdire(ca, x, y, r):
    """Réserve un disque (pixels de travail) : rien de secondaire n'y pousse."""
    ca.pris.append((x, y, r))
    ca.bloc.ellipse([x - r, y - r * .8, x + r, y + r * .8], fill=255)


def libre(ca, x, y):
    N = ca.N
    return 0 <= x < N and 0 <= y < N and not ca.masque.getpixel((int(x), int(y)))


def preparer_objets(ca):
    ca.masque = Image.new("L", (ca.N, ca.N), 0)
    ca.bloc = ImageDraw.Draw(ca.masque)


def bourg(ca, m, ville, style, w):
    """Les maisons d'un lieu habité, éclaircies pour rester lisibles."""
    S = ca.S
    semis = Semis(w)
    pieces = [p for p in ville["pieces"] if p[0] == 16]
    cx, cy = ca.px(*ville["p"][:2])
    pieces.sort(key=lambda p: math.hypot(p[2] - ville["p"][0], p[3] - ville["p"][1]))
    r = max(ville["r"] * ca.K, w * 1.8)
    for i, p in enumerate(pieces):
        x, y = ca.px(p[2], p[3])
        x, y = cx + (x - cx) * 1.12, cy + (y - cy) * 1.12
        if not semis.libre(x, y, w * 1.10):
            continue
        semis.ajoute(x, y, 0)
        et = 2 if p[8] > 5 and i % 3 else 1
        objet(ca, tampon(("maison", style, int(w), et, i % 4 == 1), lambda r: maison(r, w, style, et, i % 4 == 1), 4), x, y + w * .1)
        interdire(ca, x, y - w * .2, w * .62)
    for p in ville["pieces"]:
        x, y = ca.px(p[2], p[3])
        if p[0] == 18 and semis.libre(x, y, w * 1.3):
            semis.ajoute(x, y, 0)
            objet(ca, tampon(("voile", int(w)), lambda r: voilier(r, w * 1.15), 3), x, y)
    if r > w * 2.4:                                       # une place assez grande : puits, étals et lampes à leur vraie position
        for genre, cle, faire, ecart in ((24, "puits", lambda q: fontaine(q, w * 1.5), 1.6), (17, "etal", lambda q: etal(q, w * .92), 1.12), (20, "lampe", lambda q: lanterne(q, w * .85), 1.2)):
            for p in ville["pieces"]:
                x, y = ca.px(p[2], p[3])
                x, y = cx + (x - cx) * 1.12, cy + (y - cy) * 1.12
                if p[0] == genre and semis.libre(x, y, w * ecart):
                    semis.ajoute(x, y, 0)
                    objet(ca, tampon((cle, int(w)), faire, 5), x, y + w * .1)
    ca.bloc.ellipse([cx - r * .5, cy - r * .4, cx + r * .5, cy + r * .4], fill=255)


def sommets(ca, m, ident, w):
    """Monts dessinés sur les vraies bosses du relief (vertèbres, nervures, pics)."""
    g = m.h[::4, ::4]
    moy, doux = flou(g, 14), flou(g, 1.5)
    out = []
    n = g.shape[0]
    r = 7
    c = doux[r:n - r, r:n - r]
    pic = np.ones_like(c, bool)
    for dy in range(-r, r + 1, 2):
        for dx in range(-r, r + 1, 2):
            if dx or dy:
                pic &= c >= doux[r + dy:n - r + dy, r + dx:n - r + dx]
    for j, i in zip(*np.nonzero(pic)):
        j, i = j + r, i + r
        out.append((float(doux[j, i] - moy[j, i]), i * 8 - 2016, j * 8 - 2016, float(g[j, i])))
    out.sort(reverse=True)
    semis = Semis(w)
    for pro, x, y, h in out:
        if pro < 17:
            break
        X, Y = ca.px(x, y)
        z = m.zone[min(504, max(0, int(round((y + 2016) / 8)))), min(504, max(0, int(round((x + 2016) / 8))))]
        if not (0 < X < ca.N and 0 < Y < ca.N) or z == 255 or not semis.libre(X, Y, w * .78) or not libre(ca, X, Y) or not libre(ca, X, min(ca.N - 1, Y + w * .30)):
            continue
        semis.ajoute(X, Y, 0)
        l = w * float(np.clip(.55 + pro / 60, .62, 1.25))
        roche = m.pal["rock"][int(round((y + 2016) / 8)), int(round((x + 2016) / 8))] * 235
        cle = ("mont", int(l / 4), tuple(int(v / 12) for v in roche))
        objet(ca, tampon(cle, lambda r: mont(r, l, l * .86, roche, h > 395), 5), X, Y + l * .34)
        interdire(ca, X, Y, l * .42)


def semer(m, ca, ident, t):
    """Pose tout ce que le générateur connaît dans le cadre, du plus important au plus menu. Rend les lieux nommés."""
    W, S, N = m.w, ca.S, ca.N
    t *= S
    zones = {z["id"]: z for z in W["zones"]}
    lieux = []

    def vu(p, marge=0):
        x, y = ca.px(p[0], p[1])
        a, b, c, d = (v * S for v in ca.utile)
        return a - marge < x < c + marge and b - marge < y < d + marge

    def note(ident_, nom, genre, p, zone, **plus):
        if vu(p):
            x, y = ca.px(p[0], p[1])
            lieux.append({"id": ident_, "nom": nom, "type": genre, "zone": zone, "m": [round(p[0], 1), round(p[1], 1)], "px": [round(x / S, 1), round(y / S, 1)], **plus})

    # Rivières, puis chemins.
    for r in W["rivers"]:
        pts = [(r[i], r[i + 1]) for i in range(0, len(r), 4)]
        l = float(np.mean(r[3::4]))
        if len(pts) > 6:
            trace(ca, lisser(pts[::3] + [pts[-1]], 4), max(1.3, min(5, l * ca.k * .75)), (104, 160, 160), (34, 62, 70))
    for quoi in (False, True):
        for c in W["paths"]:
            if c["main"] != quoi or c["inside_pvp"]:
                continue
            P = c["pts"]
            pts = [(P[i], P[i + 1]) for i in range(0, len(P), 3)]
            if quoi:
                trace(ca, pts, 2.6 * t / S / 16, (234, 212, 166), (84, 52, 32))
            else:
                trace(ca, pts, 2.0 * t / S / 16, (246, 228, 184), (78, 46, 28), pointille=5.4 * t / S / 16)
            ca.bloc.line([ca.px(*q) for q in pts], fill=255, width=int(t * .55))
    for c in W["paths"]:
        if c["inside_pvp"]:
            P = c["pts"]
            trace(ca, [(P[i], P[i + 1]) for i in range(0, len(P), 3)], 2.0 * t / S / 16, (240, 168, 140), (92, 26, 30), pointille=5.4 * t / S / 16)

    style = {"amber_paths": "ambre", "orea_refuge": "lauze"}
    gros = t * 1.75
    for d in W["doors"]:
        x, y = ca.px(*d["p"][:2])
        g = {"halmyre": (120, 230, 210), "gallery": (200, 176, 255), "beacon": (150, 200, 255)}.get(d["theme"], (255, 168, 84))
        nom = next(q["name"] for q in W["dungeons"] if q["id"] == d["id"])
        if vu(d["p"], 40):
            objet(ca, tampon(("donjon", d["theme"], int(gros)), lambda r: porte_donjon(r, gros, g), 1), x, y, rang=1)
            interdire(ca, x, y - gros * .3, gros * .72)
        note(d["id"], nom, "donjon", d["p"], d["zone"])
    for p in W["places"]:
        x, y = ca.px(*p["p"][:2])
        proche = vu(p["p"], 60)
        if p["id"] == "lighthouse" and proche:
            objet(ca, tampon("phare%d" % gros, lambda r: phare(r, gros * 1.7), 1), x, y, rang=1)
            interdire(ca, x, y - gros * .5, gros * .7)
        elif p["id"] == "crown_terrace" and proche:
            objet(ca, tampon("observatoire%d" % gros, lambda r: observatoire(r, gros * 1.75), 1), x, y + gros * .3, rang=1)
            interdire(ca, x, y - gros * .2, gros * 1.15)
        elif p["id"] == "flank_scrape" and proche:
            objet(ca, tampon("eraflure%d" % gros, lambda r: eraflure(r, gros * 1.15), 1), x, y)
            interdire(ca, x, y, gros * .8)
        elif p["id"] == "sunken_dome" and proche:
            objet(ca, tampon("coupole%d" % gros, lambda r: ruine(r, "dome", gros * 1.9), 1), x, y + gros * .4)
            interdire(ca, x, y - gros * .2, gros * 1.2)
        elif p["kind"] == "arena" and proche:
            l = max(gros * .9, p["r"] * ca.K * .95)
            objet(ca, tampon("arene%d" % l, lambda r: arene(r, l), 1), x, y)
            interdire(ca, x, y, l * 1.2)
        elif p["kind"] == "camp" and proche:
            objet(ca, tampon("tente%d" % gros, lambda r: tente(r, gros * .85), 3), x, y, rang=1)
            interdire(ca, x, y - gros * .2, gros * .7)
        if not p.get("dungeon") or p["kind"] == "town" or p["id"] in ("sluice_square", "sunken_dome"):
            genre = {"town": "bourg", "camp": "bivouac", "landmark": "repere", "arena": "arene", "dungeon": "bourg"}[p["kind"]]
            note(p["id"], p["name"], genre, p["p"], p["zone"])
    for a in W["arches"]:
        for q, o in (("a", "b"), ("b", "a")):
            p = a[q]
            if vu(p, 40):
                x, y = ca.px(*p[:2])
                objet(ca, tampon("arche%d" % gros, lambda r: arche_soeur(r, gros * .92), 1), x, y, rang=1)
                interdire(ca, x, y - gros * .3, gros * .55)
            note(a["id"] + "_" + q, "Arche-sœur vers " + zones[a["zone_" + o]]["name"], "portail", p, a["zone_" + q], vers=a["zone_" + o])
    for g in W["gates"]:
        if vu(g["sill"], 40):
            x, y = ca.px(*g["sill"][:2])
            trace(ca, [g["outside"][:2], g["inside"][:2]], 4.2 * t / S / 16, (178, 132, 88), (58, 34, 24))
            objet(ca, tampon("seuil%d" % gros, lambda r: seuil_pvp(r, gros * .85), 1), x, y, rang=1)
            interdire(ca, x, y - gros * .3, gros * .6)
        note(g["id"], "Seuil de " + zones[g["zone"]]["name"], "seuil_pvp", g["sill"], g["zone"])
    if any(p["id"] == "mast_arch" and vu(p["p"], 40) for p in W["places"]):
        x, y = ca.px(830, 165)
        objet(ca, tampon("mats%d" % gros, lambda r: seuil_pvp(r, gros * 1.25, (54, 92, 122), False), 1), x, y + gros * .2, rang=2)
        interdire(ca, x, y - gros * .4, gros * .8)
    for r in W["ruins"]:
        if vu(r["p"], 40):
            x, y = ca.px(*r["p"][:2])
            objet(ca, tampon(("ruine", r["kind"], int(gros)), lambda q: ruine(q, r["kind"], gros * (.9 if r["kind"] != "dome" else 1.05)), 2), x, y, rang=1)
            interdire(ca, x, y - gros * .2, gros * .72)
        note(r["id"], r["name"], "ruine", r["p"], r["zone"])
    for v in W["towns"]:
        if any(p[0] == 16 for p in v["pieces"]) and vu(v["p"], 80):
            bourg(ca, m, v, style.get(v["zone"], "orea"), max(t * 1.05, min(8.5 * ca.K, t * 1.5)))
    types = {"house": "terrain_maison", "pen": "enclos", "guild_hq": "terrain_guilde", "guild_house": "terrain_guilde"}
    noms = {"house": "Terrain de maison", "pen": "Terrain d'enclos", "guild_hq": "Quartier de guilde", "guild_house": "Maison de guilde"}
    for i, q in enumerate(W["plots"]):
        if vu(q["p"], 40):
            x, y = ca.px(*q["p"][:2])
            l = max(t * 1.35, q["w"] * ca.K * 1.05)
            if libre(ca, x, y) and q["type"] != "house":
                objet(ca, tampon(("enclos", q["type"], int(l)), lambda r: enclos(r, l, 3 if q["type"] == "pen" else 0, False), 2), x, y)
                interdire(ca, x, y, l * .62)
        note(q["id"], noms[q["type"]], types[q["type"]], q["p"], q["zone"])
    if ident == "flank_pastures":                     # herbages et cultures autour du hameau
        semis = Semis(t * 3)
        for _ in range(400):
            x, y = ca.rng.uniform(0, N, 2)
            l = t * 2.1
            if ca.dedans[int(y), int(x)] > .95 and ca.raide[int(y), int(x)] < .45 and all(libre(ca, x + dx * l * .6, y + dy * l * .35) for dx in (-1, 0, 1) for dy in (-1, 0, 1)) and semis.libre(x, y, t * 3.2) and ca.eau[int(y), int(x)] < .1:
                semis.ajoute(x, y, 0)
                c = bool(ca.rng.random() < .6)
                objet(ca, tampon(("champ", c, int(l)), lambda r: enclos(r, l, 0 if c else 4, c), 3), x, y)
                interdire(ca, x, y, l * .66)
                if len(semis.c) > 9:
                    break
    for a in W["subareas"]:
        note(a["id"], a["name"], "lieu_dit", a["p"], a["zone"], forme=a["feature"])

    sommets(ca, m, ident, t * 3.1)
    # Arbres : l'ordre du générateur (rang) décide lesquels restent quand on éclaircit.
    semis, sous = Semis(t), Image.new("L", (N, N), 0)
    ds = ImageDraw.Draw(sous)
    esp = m.especes
    clair = seuil(bruit(ca.rng, (N, N), 30 * S, 2), .02, .55)              # clairières
    bois = [p for p in m.plantes if esp[p[0]]["layer"] == "tree"]
    for e, x, y, ech, _ in sorted(bois, key=lambda p: p[4]):
        X, Y = ca.px(x, y)
        if not (0 < X < N and 0 < Y < N) or not libre(ca, X, Y) or ca.eau[int(Y), int(X)] > .4 or ca.vide[int(Y), int(X)] > .3:
            continue
        i, j = int(Y), int(X)
        dans = ca.dedans[i, j] > .5
        forme, tons = FEUILLES[e]
        if e == "tide_maple" and (h := hash_stable(f"{x:.0f}{y:.0f}") % 100) > 26:
            e, (forme, tons) = ("erable_roux", ROUX) if h < 40 else ("erable_vert", FEUILLES["vert"])
        l = t * (.80 + .22 * min(1.3, ech)) * (1.12 if forme in ("flag", "column", "cierge") else 1) * (1 if forme != "ronce" else .8)
        if not semis.libre(X, Y, l * ((.62 + .55 * float(clair[i, j])) if dans else 1.35)):
            continue
        semis.ajoute(X, Y, 0)
        if dans and forme not in ("mort", "corail", "cierge", "ronce"):
            ds.ellipse([X - l * .55, Y - l * .30, X + l * .62, Y + l * .30], fill=200)
        cran = int(l / (1.5 * S))
        objet(ca, tampon((e, cran), lambda r: arbre(r, forme, tons, (cran + .5) * 1.5 * S), 7), X, Y)
    s = flou(np.asarray(sous, np.float32) / 255, 1.6 * S)
    lavis(ca.img, np.array([.42, .47, .30], np.float32), s * .55)
    # Pierres et brousse.
    for p in sorted((p for p in m.plantes if p[0] in PIERRES or p[0] in BROUSSE), key=lambda p: p[4]):
        e = p[0]
        X, Y = ca.px(p[1], p[2])
        if not (0 < X < N and 0 < Y < N) or not libre(ca, X, Y) or ca.eau[int(Y), int(X)] > .4 or ca.vide[int(Y), int(X)] > .3 or ca.dedans[int(Y), int(X)] < .5:
            continue
        pierre = e in PIERRES
        if not semis.libre(X, Y, t * (.95 if pierre else .62)):
            continue
        semis.ajoute(X, Y, 0)
        if pierre:
            if ca.rng.random() < .45:
                gr = e == "shell_shard" and ident == "molt_shore" and ca.rng.random() < .5
                objet(ca, tampon((e, gr, int(t)), lambda r: ecaille(r, t * 1.5) if gr else rocher(r, t * .55, PIERRES[e]), 5), X, Y)
        else:
            objet(ca, tampon((e, int(t)), lambda r: touffe(r, BROUSSE[e], t * .42), 6), X, Y)
    # Bêtes paisibles et voiles au large.
    paisible = {e["id"] for e in W["species"] if e["disposition"] == "passive"}
    for h in W["herds"]:
        X, Y = ca.px(*h["graze"])
        if h["species"] in paisible and (h["zone"] == ident or ident is None) and libre(ca, X, Y) and semis.libre(X, Y, t * .8) and ca.eau[min(N - 1, max(0, int(Y))), min(N - 1, max(0, int(X)))] < .3:
            semis.ajoute(X, Y, 0)
            objet(ca, tampon(("troupeau", int(t)), lambda r: troupeau(r, t * .40, int(r.integers(2, 4))), 5), X, Y)
    return lieux


def voiles(ca, n, t, marge=30):
    """Quelques voiliers au large, là où l'eau est profonde."""
    semis, k = Semis(t * 4), 0
    a, b, c, d = (v * ca.S for v in ca.utile)
    for _ in range(4000):
        if k >= n:
            break
        x, y = ca.rng.uniform(a + marge * ca.S, c - marge * ca.S), ca.rng.uniform(b + marge * ca.S, d - marge * ca.S)
        i, j = int(y), int(x)
        if ca.eau[i, j] > .95 and ca.d_terre[i, j] > min(30, t / ca.S * 1.1) and ca.d_terre[int(max(0, y - t)), j] > 8 and libre(ca, x, y) and semis.libre(x, y, t * 7):
            semis.ajoute(x, y, 0)
            k += 1
            objet(ca, tampon(("large", int(t)), lambda r: voilier(r, t), 4), x, y, force=float(seuil(ca.cadre()[i, j], 10, 40)), fantome=False)


def carte_zone(m, ident, S=3):
    g = m.zone == m.index[ident]
    ys, xs = np.nonzero(g)
    b = [np.percentile(xs, .5), np.percentile(xs, 99.5), np.percentile(ys, .5), np.percentile(ys, 99.5)]
    x0, x1, y0, y1 = (v * 8 - 2016 for v in b)
    k = min(474 / ((x1 - x0) * 1.13), 512 / ((y1 - y0) * 1.13))
    ca = Carte(ident, k, (x0 + x1) / 2, (y0 + y1) / 2, S=S)
    f = champs(m, ca, ident)
    if ident in ("halmyre_roofs", "low_sluices"):
        f["mer_partout"] = .75
    peindre_fond(ca, f)
    vagues(ca)
    preparer_objets(ca)
    lieux = semer(m, ca, ident, float(np.clip(12 + 9 * k, 14.5, 22)))
    voiles(ca, 3 if (f["eau"] > .9).mean() > .22 else 1, 26 * S)
    poser_objets(ca)
    return ca, lieux


def rose(rng, t):
    """Rose des vents sans lettres : huit branches, le nord marqué d'une flamme de jade."""
    f = Plume(t * 1.1, t * 1.25, t * 1.1, t * 1.1)
    e = max(1.0, t * .012)
    f.ovale(0, 0, .80 * t, .80 * t, None, e * 1.6, (236, 222, 182))
    f.ovale(0, 0, .74 * t, .74 * t, None, e * .9, (236, 222, 182))
    for i in range(32):
        a = i * math.pi / 16
        f.ligne([(math.sin(a) * .74 * t, -math.cos(a) * .74 * t), (math.sin(a) * .80 * t, -math.cos(a) * .80 * t)], (236, 222, 182), e * (1.6 if i % 4 == 0 else .8))
    for tour_, long, large in ((math.pi / 4, .60, .13), (0, 1.0, .17)):
        for i in range(4):
            a = i * math.pi / 2 + tour_
            u, v = (math.sin(a), -math.cos(a)), (math.cos(a), math.sin(a))
            bout = (u[0] * long * t, u[1] * long * t)
            for s, c in ((-1, (236, 216, 172)), (1, (150, 84, 58) if tour_ == 0 else (92, 120, 116))):
                q = large * .75
                f.forme([(0, 0), ((u[0] * q + s * v[0] * q) * t, (u[1] * q + s * v[1] * q) * t), bout], c, e)
    f.ovale(0, 0, .11 * t, .11 * t, (214, 168, 92), e)
    f.ovale(0, 0, .05 * t, .05 * t, (103, 216, 196), e * .8)
    f.forme(lisser([(0, -1.20 * t), (.055 * t, -1.06 * t), (0, -.99 * t), (-.055 * t, -1.06 * t), (0, -1.20 * t)], 5), (103, 216, 196), e)
    return f.fin()


def carte_monde(m, W=2048, S=2, t=13.0):
    """La grande carte : Oréa entière, 4032 m, couchée dans sa mer."""
    ca = Carte("monde", W / 4032, 0, 0, W=W, S=S, utile=(0, 0, W, W))
    e = W / 2048
    f = champs(m, ca)
    f["mer_partout"] = 1.0
    peindre_fond(ca, f)
    vagues(ca, .8)
    # Rhumbs : les lignes de vent partent de la rose, à peine visibles, sur l'eau seulement.
    cx, cy = 934 * e, 1752 * e
    q = np.arange(ca.N, dtype=np.float32) / S
    X, Y = q[None, :] - cx, q[:, None] - cy
    pas = math.pi / 16
    u = (np.arctan2(Y, X) / pas + .5) % 1 - .5
    l = np.exp(-(np.hypot(X, Y) * np.sin(u * pas) / (.62 * e)) ** 2) * ca.eau * seuil(ca.d_terre, 6, 24) * seuil(ca.cadre(), 8, 60)
    del X, Y, u
    ca.img += (np.array([.88, .92, .82], np.float32) - ca.img) * (l * .34)[..., None]
    preparer_objets(ca)
    interdire(ca, cx * S, cy * S, 190 * e * S)
    lieux = semer(m, ca, None, t * e)
    voiles(ca, 9, 34 * e * S, 60)
    objet(ca, tampon("rose", lambda r: rose(r, 128 * e * S), 1), cx * S, cy * S, fantome=False)
    poser_objets(ca)
    return ca, lieux


# ---------------------------------------------------------------- plans de donjon

def voronoi(rng, N, maille, alea=.8):
    """Distance à la frontière des cellules (pixels) et teinte au hasard par cellule : dalles, écailles."""
    n = int(N / maille) + 4
    jx, jy, v = rng.uniform(.5 - alea / 2, .5 + alea / 2, (n, n)), rng.uniform(.5 - alea / 2, .5 + alea / 2, (n, n)), rng.uniform(-1, 1, (n, n))
    q = (np.arange(N) / maille + 1).astype(np.float32)
    ci = q.astype(int)
    X, Y = q[None, :], q[:, None]
    d1, d2, c = np.full((N, N), 9e9, np.float32), np.full((N, N), 9e9, np.float32), np.zeros((N, N), np.float32)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            J, I = (ci + a)[:, None], (ci + b)[None, :]
            d = np.hypot(I + jx[J, I] - X, J + jy[J, I] - Y).astype(np.float32)
            m = d < d1
            d2 = np.where(m, d1, np.minimum(d2, d))
            c = np.where(m, v[J, I], c)
            d1 = np.minimum(d1, d)
    return (d2 - d1) * maille / 2, c.astype(np.float32)


def peindre_plan(ca, sol, prof, teinte_sol, teinte_roche, eau=None, dalle=9.0, ecaille_=26.0, portee=64, lointain=0.0):
    """Galeries vues de dessus : roche au lavis, hachures croisées contre les murs, dalles et ombre portée."""
    N, S, rng = ca.N, ca.S, ca.rng
    cad = ca.cadre()
    fondu = seuil(cad + bruit(rng, (N, N), 22 * S, 3) * 10, 0, 30)
    img = parchemin(rng, N, S)
    nuage, grain = bruit(rng, (N, N), 34 * S, 4), bruit(rng, (N, N), 1.1 * S, 2)
    plein = sol >= .5
    d = distance(plein, int(portee * S / 2)) / S if portee * S / 2 < 120 else distance(plein, 120) / S
    lim = min(portee / 2, 120 / S)
    loin = seuil(d + nuage * 9, lim * 1.0, lim * .30)
    loin = np.maximum(loin, lointain * seuil(cad + nuage * 22, 14, 70))    # la masse du Titan continue, plus pâle
    b, c = voronoi(rng, N, ecaille_ * S, .9)
    roche = np.asarray(teinte_roche, np.float32)[None, None] * (1 + (c * .07 + nuage * .10)[..., None])
    bombe = np.clip(b / (ecaille_ * S * .30), 0, 1)
    lavis(img, roche * (.84 + .22 * bombe[..., None]), loin * fondu * (.92 + grain * .08))
    img = touches(np.clip(img, 0, 1), max(1, int(S * .8)))
    ca.img, ca.fondu, ca.fort, ca.dedans = img, fondu, fondu * loin, np.ones((N, N), np.float32)
    poser_encre(ca, seuil(.75 * S - b, -.3 * S, .5 * S) * loin * fondu * .38)
    # Hachures croisées.
    im = Image.new("L", (N, N), 0)
    dr = ImageDraw.Draw(im)
    pas = 5.2 * S
    for j in range(int(N / pas) + 1):
        for i in range(int(N / pas) + 1):
            x, y = (i + rng.uniform(0, 1)) * pas, (j + rng.uniform(0, 1)) * pas
            if not (0 <= x < N and 0 <= y < N):
                continue
            q = d[int(y), int(x)]
            if q < .4 or q > 7.5 + 3.5 * nuage[int(y), int(x)]:
                continue
            a = rng.uniform(0, math.pi)
            for k in (-1, 0, 1):
                ox, oy = -math.sin(a) * k * 1.7 * S, math.cos(a) * k * 1.7 * S
                l = S * rng.uniform(2.2, 3.4)
                dr.line([x + ox - math.cos(a) * l, y + oy - math.sin(a) * l, x + ox + math.cos(a) * l, y + oy + math.sin(a) * l], fill=int(rng.uniform(150, 220)), width=max(1, int(S * .5)))
    poser_encre(ca, np.asarray(im, np.float32) / 255 * (~plein) * fondu * .72)
    # Sol.
    b2, c2 = voronoi(rng, N, dalle * S, .62)
    ts = np.asarray(teinte_sol, np.float32)
    froid = np.array([.62, .66, .72], np.float32)
    base = ts[None, None] * (1 + (c2 * .085 + nuage * .06)[..., None])
    base = base * mel(np.ones(3, np.float32), froid, np.clip(prof, 0, 1)[..., None] * .42)
    dedans_ = parchemin(rng, N, S)
    lavis(dedans_, base, 1.05 + grain * .08)
    dedans_ = touches(np.clip(dedans_, 0, 1), max(1, int(S * .8)))
    if eau is not None:
        dedans_ = mel(dedans_, np.array([.24, .47, .50], np.float32) * (1 + nuage[..., None] * .12), seuil(eau, .3, .7)[..., None] * .92)
    m = seuil(sol, .42, .58)[..., None]
    ca.img = np.clip(mel(ca.img, dedans_, m), 0, 1)
    joint = seuil(.42 * S - b2, -.25 * S, .4 * S) * m[..., 0] * .42
    if eau is not None:
        joint *= 1 - seuil(eau, .3, .7)
    poser_encre(ca, joint)
    dm = distance(~plein, int(12 * S)) / S
    o = int(3.2 * S)
    dec = np.roll(np.roll(sol, o, 0), int(o * .7), 1)
    lavis(ca.img, np.array([.40, .34, .46], np.float32), m[..., 0] * (flou(1 - dec, 1.0 * S) * 1.15 + np.exp(-(dm / 3.0) ** 2) * .35))
    trait = 1 + bruit(rng, (N, N), 8 * S, 2) * .5
    mur = np.where(plein, dm, d)
    poser_encre(ca, seuil(trait * 1.25 - mur, -.3, .5) * .96 * np.maximum(fondu, m[..., 0]))
    ca.eau = eau if eau is not None else np.zeros((N, N), np.float32)
    ca.d_terre, ca.raide = np.zeros((N, N), np.float32), np.zeros((N, N), np.float32)


def coffre(rng, t):
    f = Plume(t * .7, t * .8, t * .8, t * .2)
    e = max(.9, t * .05)
    f.ovale(.08 * t, .02 * t, .5 * t, .12 * t, (30, 20, 34, 110))
    f.forme([(-.4 * t, 0), (.4 * t, 0), (.4 * t, -.34 * t), (-.4 * t, -.34 * t)], (140, 84, 48), e)
    f.forme(lisser([(-.4 * t, -.34 * t), (-.38 * t, -.52 * t), (0, -.62 * t), (.38 * t, -.52 * t), (.4 * t, -.34 * t)], 5), (166, 104, 60), e)
    for x in (-.26, .26):
        f.ligne([(x * t, 0), (x * t, -.56 * t)], (222, 180, 98), e * 1.5)
    f.forme([(-.07 * t, -.24 * t), (.07 * t, -.24 * t), (.07 * t, -.42 * t), (-.07 * t, -.42 * t)], (236, 196, 110), e * .7)
    return f.fin()


def marches(ca, x, y, dx, dy, l, n=5, c=(214, 196, 162)):
    """Volée de marches entre deux niveaux, au centre (x, y), dans la direction (dx, dy). Pixels de travail."""
    im = Image.new("RGBA", (ca.N, ca.N), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    S = ca.S
    nx, ny = -dy, dx
    for i in range(n):
        u, r = (i - (n - 1) / 2) * 2.3 * S, l * (1 - .05 * i)
        a = (x + dx * u, y + dy * u)
        q = [(a[0] + nx * r + dx * S * .95, a[1] + ny * r + dy * S * .95), (a[0] - nx * r + dx * S * .95, a[1] - ny * r + dy * S * .95), (a[0] - nx * r - dx * S * .95, a[1] - ny * r - dy * S * .95), (a[0] + nx * r - dx * S * .95, a[1] + ny * r - dy * S * .95)]
        d.polygon(q, fill=(*teinte(c, .15 - .13 * i), 255), outline=(*ENCRE, 255), width=max(1, int(S * .5)))
    a = np.asarray(im, np.float32) / 255
    ca.img += (a[..., :3] - ca.img) * a[..., 3:] * .92


THEMES = {
    "underways": (np.array([.90, .80, .60], np.float32), np.array([.50, .42, .36], np.float32), (255, 176, 90)),
    "halmyre": (np.array([.66, .76, .70], np.float32), np.array([.22, .40, .42], np.float32), (255, 212, 130)),
}


def carte_donjon(m, ident, did, recits, S=3):
    """Plan peint d'un donjon du générateur. Les salles secrètes restent secrètes."""
    dj = next(d for d in m.w["dungeons"] if d["id"] == did)
    pas = dj["cell_m"]
    ouvertes = {i for i, r in enumerate(dj["rooms"]) if r["kind"] != "secret"}
    c = [(r["at"][0], r["at"][1], r["at"][0] + r["at"][2], r["at"][1] + r["at"][3]) for i, r in enumerate(dj["rooms"]) if i in ouvertes]
    x0, y0, x1, y1 = min(q[0] for q in c), min(q[1] for q in c), max(q[2] for q in c), max(q[3] for q in c)
    k = min(474 / ((x1 - x0 + 6) * pas), 512 / ((y1 - y0 + 6) * pas))
    ca = Carte(ident, k, (x0 + x1) / 2 * pas, (y0 + y1) / 2 * pas, S=S)
    N, rng = ca.N, ca.rng
    im, zs = Image.new("L", (N, N), 0), Image.new("F", (N, N), 0)
    d, dz = ImageDraw.Draw(im), ImageDraw.Draw(zs)
    zmin = min(r["z"] for r in dj["rooms"]) - 1e-6
    couloir = lambda q: [ca.px(q[0] * pas, q[1] * pas), ca.px((q[0] + 1) * pas, (q[1] + 1) * pas)]
    niv = lambda i: dj["rooms"][i]["z"] / zmin
    for l in dj["links"]:
        if l["a"] in ouvertes and l["b"] in ouvertes and l["path"]:
            P = l["path"]
            n = len(P) // 2
            for i in range(n):
                a, b = couloir((P[2 * i], P[2 * i + 1]))
                g = 1.1 * pas * ca.K
                d.rectangle([a[0] - g * .2, a[1] - g * .2, b[0] + g * .2, b[1] + g * .2], fill=255)
                dz.rectangle([*a, *b], fill=mel(niv(l["a"]), niv(l["b"]), (i + 1) / (n + 1)))
    for i in ouvertes:
        r = dj["rooms"][i]
        x, y, w, h = r["at"]
        a, b = ca.px(x * pas, y * pas), ca.px((x + w) * pas, (y + h) * pas)
        if r["kind"] in ("arena", "boss"):
            d.ellipse([a[0] - 4, a[1] - 4, b[0] + 4, b[1] + 4], fill=255)
        else:
            d.rounded_rectangle([*a, *b], radius=.9 * pas * ca.K, fill=255, outline=255, width=1)
        dz.rectangle([*a, *b], fill=niv(i))
    ond = lambda: bruit(rng, (N, N), 9 * S, 2) * 2.3 * S
    base = flou(np.asarray(im, np.float32) / 255, 1.8 * S)
    gx, gy = ond(), ond()                                            # murs taillés à la main
    J, I = np.mgrid[0:N, 0:N]
    sol = base[np.clip(J + gy, 0, N - 1).astype(int), np.clip(I + gx, 0, N - 1).astype(int)]
    ts, tr, lueur = THEMES[dj["theme"]]
    peindre_plan(ca, sol, flou(np.asarray(zs, np.float32), 6 * S), ts, tr, portee=76, lointain=.46)
    preparer_objets(ca)
    t = 2.3 * pas * ca.K
    lieux = []

    def centre(i):
        x, y, w, h = dj["rooms"][i]["at"]
        return (x + w / 2) * pas, (y + h / 2) * pas

    def note(cle, nom, genre, i):
        x, y = centre(i)
        X, Y = ca.px(x, y)
        lieux.append({"id": cle, "nom": nom, "type": genre, "zone": ident, "m": [round(x, 1), round(y, 1)], "z": dj["rooms"][i]["z"], "px": [round(X / S, 1), round(Y / S, 1)]})
    for l in dj["links"]:
        if l["a"] in ouvertes and l["b"] in ouvertes and len(l["path"]) >= 2:
            P = l["path"]
            n = len(P) // 2
            q = n // 2
            dzl = abs(dj["rooms"][l["a"]]["z"] - dj["rooms"][l["b"]]["z"])
            a, b = centre(l["a"]), centre(l["b"])
            if n > 1:
                a, b = (P[2 * max(0, q - 1)], P[2 * max(0, q - 1) + 1]), (P[2 * q], P[2 * q + 1])
            vx, vy = b[0] - a[0], b[1] - a[1]
            if n == 1:
                vx, vy = (np.sign(vx), 0) if abs(vx) > abs(vy) else (0, np.sign(vy))
            g = math.hypot(vx, vy) or 1
            X, Y = ca.px((P[2 * q] + .5) * pas, (P[2 * q + 1] + .5) * pas)
            if dzl > 1.5 and l["kind"] != "drop":
                marches(ca, X, Y, vx / g, vy / g, .42 * pas * ca.K, 5 if n > 1 else 3)
    for i in sorted(ouvertes):
        r = dj["rooms"][i]
        X, Y = ca.px(*centre(i))
        R = min(r["at"][2], r["at"][3]) / 2 * pas * ca.K
        if r["kind"] in ("arena", "boss"):
            im2 = Image.new("L", (N, N), 0)
            q = ImageDraw.Draw(im2)
            for f_, w_ in ((.80, .9), (.72, .5), (.34, .7)):
                q.ellipse([X - R * f_, Y - R * f_, X + R * f_, Y + R * f_], outline=255, width=max(1, int(w_ * S)))
            for a in np.linspace(0, 2 * math.pi, 8, endpoint=False):
                q.line([X + math.cos(a) * R * .34, Y + math.sin(a) * R * .34, X + math.cos(a) * R * .72, Y + math.sin(a) * R * .72], fill=200, width=max(1, int(.5 * S)))
            poser_encre(ca, np.asarray(im2, np.float32) / 255 * .60)
            for a in (.7, 2.45, 3.85, 5.6):
                objet(ca, tampon(("lampe", dj["theme"], int(t)), lambda g_: lanterne(g_, t * .72, lueur), 2), X + math.cos(a) * R * .82, Y + math.sin(a) * R * .82, fantome=False)
            nom = recits["rencontres"].get(r.get("fight"), "Salle de combat")
            if r["kind"] == "boss":
                eclairer(ca, [(X, Y - R * .05)], (255, 226, 170), R / S * .62, .62)
                faire = (lambda g_: ancre(g_, t * 1.7)) if dj["theme"] == "underways" else (lambda g_: portail_veille(g_, t * 1.7))
                objet(ca, tampon(("coeur", dj["theme"]), faire, 1), X, Y + R * .42, fantome=False)
                nom = dj["keeper"]
            else:
                objet(ca, tampon(("chaine", dj["theme"], i), lambda g_: (maillons if dj["theme"] == "underways" else gisants)(g_, t * 1.1), 1), X, Y + R * .22, fantome=False)
            note(r.get("fight", f"salle_{i}"), nom, "gardien" if r["kind"] == "boss" else "rencontre", i)
        elif r["kind"] == "entrance":
            marches(ca, X, Y - R * .2, 0, 1, R * .62, 6)
            objet(ca, tampon(("lampe", dj["theme"], int(t)), lambda g_: lanterne(g_, t * .72, lueur), 2), X - R * .85, Y + R * .7, fantome=False)
            note("entree", r.get("scene_name", "Entrée"), "entree", i)
        else:
            if r.get("checkpoint"):
                objet(ca, tampon(("lampe", dj["theme"], int(t)), lambda g_: lanterne(g_, t * .72, lueur), 2), X, Y + R * .4, fantome=False)
                note(f"halte_{i}", "Halte", "point_de_reprise", i)
            elif r["kind"] == "cache":
                objet(ca, tampon(("coffre", int(t)), lambda g_: coffre(g_, t * .62), 1), X, Y + R * .3, fantome=False)
            elif r["kind"] in ("key", "lever"):
                objet(ca, tampon(("socle", int(t)), lambda g_: ruine(g_, "shrine", t * .62), 1), X, Y + R * .4, fantome=False)
            elif r["kind"] in ("hub", "lore"):
                objet(ca, tampon(("table", dj["theme"], int(t)), lambda g_: tablee(g_, t * .9), 1), X, Y + R * .3, fantome=False)
            if r.get("scene_name"):
                note(r["scene"], r["scene_name"], "lieu", i)
    poser_objets(ca)
    if dj["theme"] == "halmyre":                                      # quarante mille lampes aux murs
        points = lampions(ca, (sol > .5), 1.6, 5.0, 900)
        eclairer(ca, points, lueur, 5.0, .85)
    return ca, lieux


def portail_veille(rng, t):
    """La porte du fond : deux battants fermés, un trait de lumière entre eux."""
    f = Plume(t * .6, t * 1.15, t * .6, t * .2)
    e = max(1.0, t * .024)
    c = (112, 150, 142)
    f.ovale(.04 * t, .02 * t, .52 * t, .12 * t, (20, 30, 40, 120))
    arc = [(.46 * t * math.cos(a), (-.52 - .46 * math.sin(a)) * t) for a in np.linspace(math.pi, 0, 17)]
    f.forme([(-.46 * t, 0), *arc, (.46 * t, 0)], teinte(c, .25), e * 1.3)
    i2 = [(x * .80, y * .93 + .02 * t) for x, y in arc]
    f.forme([(-.37 * t, 0), *i2, (.37 * t, 0)], teinte(c, -.35), e)
    for s in (-1, 1):
        for y in (.18, .42, .66):
            f.ligne([(s * .05 * t, -y * t), (s * .33 * t, -y * t)], (206, 172, 102), e * 1.6)
        f.ovale(s * .10 * t, -.44 * t, .045 * t, .045 * t, (232, 196, 116), e)
    f.ligne([(0, 0), (0, -.92 * t)], (255, 244, 206), e * 2.0)
    f.halo(0, -.45 * t, .50 * t, (255, 236, 180), .85)
    return f.fin()


def maillons(rng, t):
    """Trois maillons de la chaîne des ancriers."""
    f = Plume(t * .8, t * .8, t * .8, t * .3)
    e = max(1.0, t * .03)
    for i in range(3):
        x, y = (i - 1) * .42 * t, (-.2 + .06 * (i % 2)) * t
        rx, ry = (.27, .14) if i % 2 == 0 else (.25, .06)
        f.ovale(x + .04 * t, y + .07 * t, rx * t, ry * t, (30, 20, 30, 90))
        f.ovale(x, y, rx * t, ry * t, None, .105 * t, ENCRE)
        f.ovale(x, y, (rx - .02) * t, (ry - .02) * t, None, .065 * t, (156, 104, 70) if i != 1 else (126, 80, 58))
    return f.fin()


def gisants(rng, t):
    """Deux empreintes devant chaque pilier : piliers de veille."""
    f = Plume(t * .8, t * .9, t * .8, t * .3)
    e = max(.9, t * .03)
    for x, y in ((-.42, -.12), (.40, -.16), (0, .06)):
        bloc(f, x * t, y * t, .16 * t, .46 * t, (164, 186, 172), e)
        f.halo(x * t + .03 * t, (y - .56) * t, .16 * t, (255, 220, 140), 1)
        for s in (-1, 1):
            f.ovale((x + s * .055) * t, (y + .10) * t, .03 * t, .055 * t, (62, 84, 86))
    return f.fin()


def tablee(rng, t, n=4, l=1.0):
    """Une longue table dressée, bancs, lampes et gâteau."""
    f = Plume(t * (.55 + .5 * l), t * .75, t * (.6 + .5 * l), t * .35)
    e = max(.8, t * .035)
    L = .5 * l
    f.ovale(.06 * t, .08 * t, (L + .1) * t, .16 * t, (40, 28, 40, 80))
    f.forme([(-L * t, -.30 * t), (L * t, -.30 * t), (L * t, -.22 * t), (-L * t, -.22 * t)], (120, 80, 52), e * .8)
    for x in (-L * .85, L * .85):
        f.ligne([(x * t, .02 * t), (x * t, -.2 * t)], (92, 60, 42), e * 2)
    f.forme([(-L * t, -.04 * t), (L * t, -.04 * t), ((L - .06) * t, -.24 * t), ((-L + .06) * t, -.24 * t)], (238, 226, 200), e)
    f.forme([(-L * t, -.04 * t), (L * t, -.04 * t), (L * t, .04 * t), (-L * t, .04 * t)], (196, 172, 146), e * .8)
    for i in range(n):
        x = mel(-L * .78, L * .78, i / max(1, n - 1))
        f.ovale(x * t, -.13 * t, .055 * t, .035 * t, ((176, 66, 56), (222, 178, 96), (108, 146, 128))[i % 3], e * .6)
    f.halo(0, -.20 * t, .3 * t, (255, 214, 140), .8)
    f.forme([(-L * t, .14 * t), (L * t, .14 * t), (L * t, .20 * t), (-L * t, .20 * t)], (138, 94, 60), e * .8)
    return f.fin()


def lampions(ca, zone, d0, d1, n):
    """Points au hasard au bord intérieur d'une zone."""
    d = distance(~zone, int(d1 * ca.S) + 1) / ca.S
    ys, xs = np.nonzero(zone & (d > d0) & (d < d1))
    if not len(xs):
        return []
    q = ca.rng.permutation(len(xs))
    semis, out = Semis(4 * ca.S), []
    for i in q[:n * 30]:
        if semis.libre(xs[i], ys[i], 6.5 * ca.S):
            semis.ajoute(xs[i], ys[i], 0)
            out.append((float(xs[i]), float(ys[i])))
            if len(out) >= n:
                break
    return out


def eclairer(ca, points, c, r, force):
    """Petites lampes et leur halo, ajoutés en lumière."""
    N, S = ca.N, ca.S
    a = np.zeros((N, N), np.float32)
    R = int(r * S)
    yy, xx = np.mgrid[-R:R + 1, -R:R + 1]
    h = np.clip(1 - np.hypot(xx, yy) / R, 0, 1) ** 2 * .62 + (np.hypot(xx, yy) < .85 * S) * 1.0
    for x, y in points:
        i, j = int(y) - R, int(x) - R
        if i < 0 or j < 0 or i + 2 * R + 1 > N or j + 2 * R + 1 > N:
            continue
        a[i:i + 2 * R + 1, j:j + 2 * R + 1] = np.maximum(a[i:i + 2 * R + 1, j:j + 2 * R + 1], h)
    ca.img += (np.array(teinte(c, .25), np.float32) / 255 - ca.img) * np.clip(a * force, 0, 1)[..., None]


# ---------------------------------------------------------------- lieux sans relevé, peints d'après leur description

def nuage(rng, t, c=(236, 238, 226)):
    """Nuage à volutes, comme sur les vieilles soies."""
    f = Plume(t * 1.1, t * .75, t * 1.1, t * .3)
    e = max(.8, t * .018)
    bosses = [(-.72, -.10, .22), (-.42, -.24, .30), (-.02, -.32, .36), (.40, -.22, .28), (.72, -.08, .20)]
    bosses = [(x + rng.uniform(-.05, .05), y, r * rng.uniform(.88, 1.1)) for x, y, r in bosses]
    trait = (96, 108, 112)
    for g, col in ((e, trait), (0, c)):
        for x, y, r in bosses:
            f.ovale(x * t, y * t, r * t + g, r * t * .82 + g, col)
        f.forme(lisser([(-.98 * t - g, .04 * t), (-.6 * t, -.10 * t - g), (.6 * t, -.10 * t - g), (.98 * t + g, .04 * t), (.55 * t, .10 * t + g), (-.55 * t, .10 * t + g), (-.98 * t - g, .04 * t)], 5), col, 0)
    for x, y, r in bosses[1:4]:
        sens = 1 if x < .1 else -1
        vol = [(x * t + sens * r * t * (1 - u * .26) * math.cos(a) * .80, y * t + .02 * t - r * t * .72 * (1 - u * .26) * math.sin(a)) for u, a in zip(np.linspace(0, 3, 22), np.linspace(-.2, 6.4, 22))]
        f.fuseau(vol, teinte(trait, .25), e * 1.5, .3)
    f.voile([(-.98 * t, .0), (.98 * t, .0), (.6 * t, .12 * t), (-.6 * t, .12 * t)], (150, 172, 176, 120))
    return f.fin(bool(rng.integers(2)))


def feuille(ident, k, S=3):
    ca = Carte(ident, k, 0, 0, S=S)
    q = (np.arange(ca.N, dtype=np.float32) + .5) / S
    preparer_objets(ca)
    return ca, np.broadcast_to(q[None, :], (ca.N, ca.N)), np.broadcast_to(q[:, None], (ca.N, ca.N))


class Ville:
    """Rues, places et maisons en pixels de sortie (0 à 512), sur une feuille déjà peinte."""

    def __init__(self, ca, style, w, pave=(.78, .68, .55)):
        self.ca, self.style, self.w, self.pave = ca, style, w, np.array(pave, np.float32)
        self.semis, self.rues, self.lieux = Semis(w * ca.S), [], []
        self.m = Image.new("L", (ca.N, ca.N), 0)
        self.d = ImageDraw.Draw(self.m)
        self.ech = 1.0                                                     # agrandit le bourg autour du centre de la carte

    def z(self, pts):
        return [(256 + (x - 256) * self.ech, 256 + (y - 256) * self.ech) for x, y in pts]

    def rue(self, pts, l=7.0, courbe=True):
        S = self.ca.S
        pts = self.z(pts)
        P = lisser(pts, 8) if courbe and len(pts) > 2 else pts
        Q = [(x * S, y * S) for x, y in P]
        for d in (self.d, self.ca.bloc):
            d.line(Q, fill=255, width=int(l * S), joint="curve")
            for x, y in (Q[0], Q[-1]):
                r = l * S / 2
                d.ellipse([x - r, y - r, x + r, y + r], fill=255)
        self.rues.append((P, l))
        return P

    def place(self, x, y, rx, ry=None):
        S, ry = self.ca.S, ry or rx * .72
        (x, y), = self.z([(x, y)])
        for d in (self.d, self.ca.bloc):
            d.ellipse([(x - rx) * S, (y - ry) * S, (x + rx) * S, (y + ry) * S], fill=255)

    def paver(self, dalle=4.6, force=.88):
        ca, S, rng = self.ca, self.ca.S, self.ca.rng
        m = flou(np.asarray(self.m, np.float32) / 255, .8 * S)
        m = seuil(m + bruit(rng, (ca.N, ca.N), 4 * S, 2) * .10, .42, .58)
        b, c = voronoi(rng, ca.N, dalle * S, .7)
        col = self.pave[None, None] * (1 + (c * .10 + bruit(rng, (ca.N, ca.N), 26 * S, 2) * .08)[..., None])
        v = m * force * np.maximum(ca.fort, .3)
        ca.img += (col - ca.img) * v[..., None]
        poser_encre(ca, seuil(.36 * S - b, -.25 * S, .35 * S) * v * .36)
        bord = distance(m >= .5, 3 * S) / S
        poser_encre(ca, seuil(1.0 - np.where(m >= .5, 9, bord), -.1, .5) * .62 * np.maximum(ca.fort, .3))
        ds = np.roll(m, (int(1.2 * S), int(.8 * S)), (0, 1))
        lavis(ca.img, np.array([.62, .55, .60], np.float32), np.clip(m - ds, 0, 1) * .5 * ca.fort)
        self.masque = m

    def maison(self, x, y, *a, **plus):
        (x, y), = self.z([(x, y)])
        return self._maison(x, y, *a, **plus)

    def _maison(self, x, y, etages=None, auvent=None, w=None, tourne=0.0, style=None, force=True, pas=1.02):
        S, rng = self.ca.S, self.ca.rng
        w = w or self.w * float(rng.uniform(.90, 1.10))
        X, Y = x * S, y * S
        if not self.semis.libre(X, Y, w * pas * S) or self.ca.masque.getpixel((int(min(self.ca.N - 1, max(0, X))), int(min(self.ca.N - 1, max(0, Y - w * S * .15))))):
            return False
        self.semis.ajoute(X, Y, 0)
        et = etages or (2 if rng.random() < .34 else 1)
        au = bool(rng.random() < .16) if auvent is None else auvent
        st = style or self.style
        cr = round(w)
        objet(self.ca, tampon((st, cr, et, au, round(tourne / 6)), lambda r: maison(r, cr * S, st, et, au, None, tourne), 4 if not tourne else 2), X, Y, fantome=None if force else True)
        return True

    def border(self, pts, l=7.0, ecart=1.16, cotes=(-1, 1), chance=1.0, dedans=None, **plus):
        """Aligne des maisons de part et d'autre d'une rue."""
        P = np.array(pts, float)
        a = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
        w, rng = self.w, self.ca.rng
        for c in cotes:
            for s in np.arange(w * .7, a[-1], w * ecart):
                if rng.random() > chance:
                    continue
                x, y = np.interp(s, a, P[:, 0]), np.interp(s, a, P[:, 1])
                x2, y2 = np.interp(s + 1, a, P[:, 0]), np.interp(s + 1, a, P[:, 1])
                g = math.hypot(x2 - x, y2 - y) or 1
                nx, ny = -(y2 - y) / g * c, (x2 - x) / g * c
                ex = l / 2 + w * (.62 if abs(nx) > .5 else .16 if ny < 0 else .86)
                px_, py_ = x + nx * ex, y + ny * ex + (w * .30 if abs(nx) > .5 else 0)
                if dedans is None or dedans(px_, py_):
                    self._maison(px_, py_, **plus)

    def pose(self, cle, faire, x, y, r=0.0, rang=0, force=1.0, n=1):
        """Un tampon unique ; `r` réserve la place autour."""
        S = self.ca.S
        (x, y), = self.z([(x, y)])
        objet(self.ca, tampon((self.ca.id, cle), faire, n), x * S, y * S, force, False, rang)
        if r:
            interdire(self.ca, x * S, (y - r * .3) * S, r * S)
            self.semis.ajoute(x * S, y * S, r * S)

    def note(self, ident, nom, genre, x, y, **plus):
        ca = self.ca
        (x, y), = self.z([(x, y)])
        self.lieux.append({"id": ident, "nom": nom, "type": genre, "zone": ca.id, "m": [round((x - 256) / ca.k, 1), round((y - 256) / ca.k, 1)], "px": [round(x, 1), round(y, 1)], **plus})

    def lampes(self, pts, pas=26, t=11, c=(255, 200, 110), cote=0.0):
        P = np.array(pts, float)
        a = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
        S = self.ca.S
        for s in np.arange(pas * .5, a[-1], pas):
            x, y = np.interp(s, a, P[:, 0]), np.interp(s, a, P[:, 1])
            objet(self.ca, tampon(("lampe", t, c), lambda r: lanterne(r, t * S, c), 2), (x + cote) * S, y * S, fantome=False)


def bosquet(ca, especes, n, espace, t, ou, semis=None):
    """Sème des arbres là où `ou(i, j)` le permet (indices de travail)."""
    S, N, rng = ca.S, ca.N, ca.rng
    semis = semis or Semis(t * S)
    for _ in range(n):
        x, y = rng.uniform(0, N, 2)
        i, j = int(y), int(x)
        if not libre(ca, x, y) or not ou(i, j) or not semis.libre(x, y, espace * S):
            continue
        semis.ajoute(x, y, 0)
        e = especes[rng.integers(len(especes))]
        forme, tons = FEUILLES[e] if isinstance(e, str) else e
        l = int(t * rng.uniform(.82, 1.15) / 1.5)
        objet(ca, tampon((str(e), l), lambda r: arbre(r, forme, tons, l * 1.5 * S), 6), x, y)
    return semis


def ecailles(ca, masque, maille, force=.5, relief=.5):
    """Plaques de carapace : joints à l'encre et léger bombé."""
    b, c = voronoi(ca.rng, ca.N, maille * ca.S, .62)
    lavis(ca.img, np.array([.60, .52, .50], np.float32), masque * (np.exp(-(b / (2.4 * ca.S)) ** 2) * relief + np.clip(-c, 0, 1) * .16))
    ca.img += (CREME - ca.img) * (masque * np.clip(c, 0, 1) * .16)[..., None]
    poser_encre(ca, seuil(.62 * ca.S - b, -.3 * ca.S, .45 * ca.S) * masque * force)


def ciel(ca, corps, n=26, t=38, teintes=((236, 238, 226), (222, 230, 224))):
    """Autour d'une ville en marche : l'ombre du Titan très loin en dessous, puis des nuages."""
    S, N, rng = ca.S, ca.N, ca.rng
    o = np.roll(np.roll(flou(corps, 5 * S), int(17 * S), 0), int(12 * S), 1)
    lavis(ca.img, np.array([.50, .52, .60], np.float32), np.clip(o - corps, 0, 1) * .55)
    semis = Semis(t * S)
    f = seuil(ca.cadre(), 6, 40)
    d = distance(corps > .5, int(30 * S)) / S
    k = 0
    b = RONDE["ferries"]["berth_m"]
    bx, by, bas = 256 + b[0] * ca.k, 256 + b[1] * ca.k, 256 + (RONDE["pier"]["reach_m"] + 20) * ca.k
    for _ in range(5000):
        x, y = rng.uniform(0, N, 2)
        i, j = int(y), int(x)
        if abs(x / S - 256) < 42 and 256 < y / S < bas + 22 or abs(x / S - bx) < 44 and by - 44 < y / S < by + 26:
            continue                                                       # le ponton et les passeurs restent dégagés
        if corps[i, j] < .02 and d[i, j] > 9 and semis.libre(x, y, t * S * 1.15):
            semis.ajoute(x, y, 0)
            l = t * rng.uniform(.6, 1.05)
            a = tampon(("nuage", int(l / 5)), lambda r: nuage(r, int(l / 5) * 5 * S, teintes[int(r.integers(2))]), 4)
            objet(ca, a, x, y, .85 * float(f[i, j]), False)
            k += 1
            if k >= n:
                break


def carene(ca, U, V, demi_m, sol, ecaille_, dome=52, tete=1.0, queue=.8):
    """Dos d'un Titan en marche, tête à l'est. `demi_m` : demi-largeur de sa carapace, en mètres."""
    S, N, rng = ca.S, ca.N, ca.rng
    hw = demi_m * ca.k
    x = U - 256
    large = hw * (1 - (.34 * tete) * seuil(x, 130, 250) - (.34 * queue) * seuil(-x, 130, 250)) * (1 - .055 * np.abs(np.sin(x * math.pi / 58)) ** .7)
    f = large - np.abs(V - 256) + bruit(rng, (N, N), 16 * S, 2) * 2.2
    corps = seuil(f, -1, 1)
    H = dome * np.sqrt(np.clip(1 - np.clip(np.abs(V - 256) / (large + 1), 0, 1) ** 2, 0, 1)) + bruit(rng, (N, N), 40 * S, 3) * 5
    centre = seuil(f + bruit(rng, (N, N), 12 * S, 2) * 4, hw * .16, hw * .30)
    coul = mel(np.array(ecaille_, np.float32), np.array(sol, np.float32), centre[..., None])
    coul = mel(np.array([.80, .86, .85], np.float32), coul, corps[..., None])
    c = {"H": H * corps - 40 * (1 - corps), "coul": coul, "eau": np.zeros((N, N), np.float32), "dedans": corps, "contour": corps, "pente_ref": .85}
    c["H"] = H
    peindre_fond(ca, c)
    ecailles(ca, corps * (1 - centre), 21)
    return corps, centre, f


def marche(ident):
    """Dimensions d'un Titan en marche, lues dans la table de la Ronde."""
    return next(w for w in RONDE["walkers"] if w["zone"] == ident)


RONDE = {}


def quai_volant(v, xp=256, c=(.70, .56, .42)):
    """Le ponton de droite, d'où descendent les nacelles, et le mouillage des passeurs à gauche (données de la Ronde)."""
    ca, S, ech = v.ca, v.ca.S, v.ech
    v.ech = 1.0
    w = marche(ca.id)
    p = RONDE["pier"]
    y0, y1, l = 256 + (w["half_width_m"] - 26) * ca.k, 256 + p["reach_m"] * ca.k, p["width_m"] * ca.k
    im = Image.new("L", (ca.N, ca.N), 0)
    ImageDraw.Draw(im).rectangle([(xp - l / 2) * S, y0 * S, (xp + l / 2) * S, y1 * S], fill=255)
    m = np.asarray(im, np.float32) / 255
    lavis(ca.img, np.array([.45, .42, .50], np.float32), np.clip(np.roll(m, (int(5 * S), int(5 * S)), (0, 1)) - m, 0, 1) * .5)
    y = (np.arange(ca.N) / S)[:, None]
    planches = np.where((y % 4.2) < .75, .62, 1.0) * (1 + .06 * np.sin(np.floor(y / 4.2) * 7.7))
    ca.img += (np.array(c, np.float32) * planches[..., None] - ca.img) * m[..., None]
    b = np.where(m > .5, distance(m < .5, 3 * S), distance(m > .5, 3 * S)) / S
    poser_encre(ca, seuil(1.1 - b, -.2, .5) * .95)
    ImageDraw.Draw(ca.masque).rectangle([(xp - l) * S, y0 * S, (xp + l) * S, y1 * S], fill=255)
    for s in (-1, 1):
        v.lampes([(xp + s * l / 2, y0), (xp + s * l / 2, y1 + 2)], 22, 10)
    v.note("ponton", "Ponton des nacelles", "quai", xp, y1 - 4)
    b = RONDE["ferries"]["berth_m"]
    x, y = 256 + b[0] * ca.k, 256 + b[1] * ca.k
    v.pose("passeur", lambda r: passeur(r, 30 * S), x, y + 4, 16)
    v.note("passeur", "Mouillage des passeurs", "quai", x, y)
    v.ech = ech


def passeur(rng, t):
    """Barque volante sous une voile de lanternes."""
    f = Plume(t * .8, t * 1.25, t * .8, t * .2)
    e = max(.9, t * .028)
    f.halo(0, -.75 * t, .62 * t, (255, 206, 120), .7)
    f.forme(lisser([(-.52 * t, -.62 * t), (-.34 * t, -1.0 * t), (.06 * t, -1.12 * t), (.44 * t, -.94 * t), (.56 * t, -.60 * t), (.02 * t, -.70 * t), (-.52 * t, -.62 * t)], 5), (232, 186, 110), e)
    for x in (-.26, .02, .30):
        f.fuseau([(x * .4 * t, -1.08 * t), (x * t, -.86 * t), (x * 1.2 * t, -.66 * t)], (176, 104, 58), e * 1.2, .5)
    for x in (-.40, 0, .42):
        f.ligne([(x * t, -.64 * t), (x * .8 * t, -.14 * t)], ENCRE, e)
        f.ovale(x * t, -.58 * t, .055 * t, .07 * t, (255, 232, 168), e * .8)
    f.forme(lisser([(-.50 * t, -.20 * t), (-.30 * t, .04 * t), (.24 * t, .05 * t), (.54 * t, -.24 * t)], 6) + [(.30 * t, -.12 * t), (-.3 * t, -.11 * t)], (124, 78, 52), e)
    f.fuseau([(-.40 * t, -.08 * t), (0, 0), (.44 * t, -.12 * t)], (190, 134, 86), e * 1.3, .5)
    return f.fin()


def lieu_ostrelle(R):
    """Ville d'horaires, de quais et de caravanes : rues d'équerre, maisons au cordeau, beffroi à horloge."""
    ca, U, V = feuille("ostrelle", .86)
    corps, centre, f = carene(ca, U, V, 180, (.74, .66, .48), (.62, .50, .40))
    ciel(ca, corps)
    v = Ville(ca, "ostrelle", 20.5)
    v.ech = 1.13
    ys, xs = (182, 219, 256, 293, 330), (110, 183, 329, 402)
    for y in ys:
        v.rue([(66, y), (446, y)] if y == 256 else [(88, y), (418, y)], 9 if y == 256 else 5.5, False)
    for x in xs:
        v.rue([(x, 172), (x, 340)], 5.5, False)
    v.rue([(256, 172), (256, 410)], 10, False)
    v.place(256, 256, 34, 26)
    v.paver(4.0)
    quai_volant(v)
    v.pose("beffroi", lambda r: tour(r, 34 * ca.S, "ostrelle", 4, True), 256, 268, 24, 1)
    v.note("beffroi", "Beffroi des départs", "repere", 256, 262, invente=True)
    for i, x in enumerate((80, 98)):                                       # la halte des caravanes
        v.pose(f"tente{i}", lambda r: tente(r, 20 * ca.S, (208, 158, 104)), x, 236 + 44 * i, 12)
    v.pose("betes", lambda r: troupeau(r, 9 * ca.S, 3, (196, 160, 116)), 92, 262, 8)
    v.note("halte", "Halte des caravanes", "bivouac", 88, 256)
    v.pose("greffe", lambda r: porte_donjon(r, 32 * ca.S), 452, 250, 24, 1)
    v.note("greffe", "Porte du Greffe des Serments", "donjon", 452, 246, vers="oath_registry")
    for y in ys:
        for x in np.arange(122, 412, 20.5):
            v.maison(x, y - 6, 2 if y in (219, 256) and int(x) % 3 == 0 else 1, y == 256 and int(x) % 4 == 0, 20.5, pas=1.0)
    v.lampes(v.z([(110, 262), (402, 262)]), 36, 11)
    bosquet(ca, ["amber_tree", "sapin", "vert"], 1400, 13, 12, lambda i, j: f[i, j] > 5 and (centre[i, j] < .95 or U[i, j] < 100 or U[i, j] > 415))
    poser_objets(ca)
    return ca, v.lieux


def lieu_vesperine(R):
    """L'arrière-garde : un grand mur que toute la ville tient, étais, cordes, et le feu toujours allumé."""
    ca, U, V = feuille("vesperine", .88)
    corps, centre, f = carene(ca, U, V, 170, (.74, .67, .52), (.58, .49, .47), dome=58, queue=1.1)
    lavis(ca.img, np.array([.94, .78, .74], np.float32), np.full(U.shape, .40, np.float32) * ca.fondu)
    ciel(ca, corps, teintes=((238, 222, 222), (220, 212, 226)))
    v = Ville(ca, "vesperine", 20.5, (.80, .70, .60))
    v.ech = 1.13
    mur = [(150, 146), (118, 190), (106, 256), (120, 322), (154, 364)]
    m = lisser(v.z(mur), 10)
    r1 = v.rue([(134, 256), (210, 250), (292, 262), (376, 254), (440, 258)], 9)
    r2 = v.rue([(172, 170), (232, 196), (300, 190), (372, 204)], 6)
    r3 = v.rue([(174, 344), (236, 322), (306, 330), (380, 312)], 6)
    v.rue([(150, 200), (150, 310)], 6)
    v.rue([(232, 196), (226, 250), (236, 322)], 6)
    v.rue([(256, 256), (256, 400)], 9, False)
    v.rue([(330, 192), (322, 258), (334, 324)], 6)
    v.place(238, 256, 26, 20)
    v.paver(4.2)
    quai_volant(v)
    im = Image.new("RGBA", (ca.N, ca.N), (0, 0, 0, 0))
    d, S = ImageDraw.Draw(im), ca.S
    P = [(x * S, y * S) for x, y in m]
    for dz, c, l in ((0, (*ENCRE, 255), 15), (0, (128, 108, 106, 255), 12.4), (-5, (*ENCRE, 255), 9.6), (-5, (208, 188, 168, 255), 7.4)):
        d.line([(x + dz * S * .25, y + dz * S * .5) for x, y in P], fill=c, width=int(l * S), joint="curve")
    for i in range(0, len(P) - 1, 3):
        x, y = P[i]
        d.line([(x - 5 * S, y - 3 * S), (x + 3 * S, y - 2 * S)], fill=(*ENCRE, 255), width=S)
    for i in range(3, len(P) - 2, 5):                                    # étais et cordes, côté ville
        x, y = P[i]
        for w_, c in ((3.0, (*ENCRE, 255)), (1.7, (176, 126, 86, 255))):
            d.line([(x + 3 * S, y - 1 * S), (x + 21 * S, y + 8 * S)], fill=c, width=int(w_ * S))
        d.line([(x + 1 * S, y - 3 * S), (x + 30 * S, y + 1 * S)], fill=(230, 214, 180, 255), width=max(1, int(.7 * S)))
    a = np.asarray(im.resize((ca.N, ca.N)), np.float32) / 255
    ca.img += (a[..., :3] - ca.img) * a[..., 3:]
    for x, y in m:
        interdire(ca, x * S, y * S, 13 * S)
    v.note("mur", "Le grand mur", "repere", 112, 256, invente=True)
    v.pose("feu", lambda r: phare(r, 58 * S), 424, 250, 17, 1)
    v.note("feu", "Le feu de Vesperine", "repere", 424, 244)
    v.pose("ecole", lambda r: tour(r, 24 * S, "vesperine", 2), 238, 262, 14, 1)
    v.note("place", "Place des Demandes", "bourg", 238, 256, invente=True)
    v.note("pont", "Pont du capitaine", "repere", 378, 256, invente=True)
    for r, l in ((r1, 9), (r2, 6), (r3, 6)):
        v.border(r, l, 1.10)
    v.border(v.z([(150, 200), (150, 310)]), 6, 1.2, (-1,))
    v.border(v.z([(330, 192), (322, 258), (334, 324)]), 6, 1.2)
    v.border(v.z([(226, 200), (226, 316)]), 6, 1.2)
    v.lampes(r1, 30, 11)
    bosquet(ca, ["sapin", "tide_maple"], 1300, 13, 12, lambda i, j: f[i, j] > 5 and U[i, j] > 100 and (centre[i, j] < .9 or U[i, j] > 400))
    poser_objets(ca)
    return ca, v.lieux


def lieu_cindre(R):
    """Cité des forges : la plaie au milieu, qu'on contourne, et les cheminées tout autour."""
    ca, U, V = feuille("cindre", .82)
    S, N, rng = ca.S, ca.N, ca.rng
    corps, centre, f = carene(ca, U, V, 200, (.60, .51, .43), (.47, .37, .33), dome=54)
    ciel(ca, corps, teintes=((206, 192, 184), (186, 176, 176)))
    v = Ville(ca, "cindre", 20.5, (.72, .61, .52))
    v.ech = 1.13
    cx, cy = 246, 254
    anneau = [(cx + 52 * math.cos(a), cy + 40 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 25)]
    v.rue(anneau, 9)
    r1 = v.rue([(cx - 50, cy), (150, 240), (92, 256)], 7)
    r2 = v.rue([(cx + 50, cy), (350, 262), (424, 250)], 7)
    r3 = v.rue([(cx - 30, cy - 34), (196, 182), (140, 172)], 6)
    r4 = v.rue([(cx + 30, cy - 34), (316, 178), (384, 188)], 6)
    r5 = v.rue([(cx - 34, cy + 32), (190, 330), (128, 326)], 6)
    r6 = v.rue([(cx + 34, cy + 32), (322, 334), (392, 318)], 6)
    v.rue([(256, cy + 38), (256, 410)], 9, False)
    v.paver(4.2)
    # La plaie : puits de cendre, lueur rouge au fond.
    (cx, cy), = v.z([(cx, cy)])
    r = np.hypot((U - cx) / 41, (V - cy) / 31) + bruit(rng, (N, N), 9 * S, 2) * .05
    puits = seuil(-r, -1.02, -.96)
    fond = mel(np.array([1.0, .62, .28], np.float32), np.array([.30, .11, .10], np.float32), seuil(r + bruit(rng, (N, N), 6 * S, 2) * .10, .20, .92)[..., None])
    ca.img += (fond - ca.img) * puits[..., None]
    for q in (.98, .74, .50):
        poser_encre(ca, np.exp(-((r - q) / .028) ** 2) * .8)
    interdire(ca, cx * S, cy * S, 45 * S)
    v.ech = 1.0
    v.pose("ancre", lambda r: ancre(r, 34 * S), cx, cy + 12, 0, 1)
    v.note("plaie", "Plaie de Cindre", "donjon", cx, cy, vers="cindre_wound")
    v.ech = 1.13
    quai_volant(v)
    v.pose("fourneau", lambda r: cheminee(r, 52 * S), 424, 248, 22, 1)
    v.pose("porte", lambda r: porte_donjon(r, 24 * S, (255, 130, 60)), 444, 262, 16, 1)
    v.note("fourneau", "Haut-Fourneau muet", "donjon", 440, 254, vers="cindre_forges")
    for i, (x, y) in enumerate(((176, 214), (212, 176), (296, 172), (330, 222), (170, 296), (222, 344), (310, 304), (366, 214), (118, 214), (112, 292), (372, 296), (276, 196))):
        v.pose(f"chem{i}", lambda r: cheminee(r, (24 + 4 * (i % 3)) * S, True, i % 2 == 0), x, y, 9, 1)
    v.note("forges", "Les forges", "bourg", 312, 216)
    v.pose("dispensaire", lambda r: maison(r, 25 * S, "cindre", 2, False), 150, 262, 15)
    v.note("dispensaire", "Dispensaire", "repere", 150, 256)
    v.note("terrasse", "Terrasse que personne n’a balayée", "lieu_dit", 352, 356)
    for r_, l in ((r1, 7), (r2, 7), (r3, 6), (r4, 6), (r5, 6), (r6, 6), (anneau, 9)):
        v.border(v.z(r_) if r_ is anneau else r_, l, 1.08, auvent=None)
    g = seuil(1 - np.hypot((U - 364) / 34, (V - 364) / 15), 0, .5)          # du vert sous la cendre
    lavis(ca.img, np.array([.46, .60, .30], np.float32), g * .8)
    for x, y in ((338, 354), (350, 350), (362, 356), (356, 361)):
        v.pose("pousse", lambda r: touffe(r, "fougere", 8 * S), x, y, 0)
    bosquet(ca, ["ash_wood"], 700, 17, 13, lambda i, j: f[i, j] > 6 and centre[i, j] < .9)
    braises(ca, corps, 220)
    poser_objets(ca)
    return ca, v.lieux


def braises(ca, ou, n):
    ys, xs = np.nonzero(ou > .9)
    if len(xs):
        q = ca.rng.integers(0, len(xs), n)
        eclairer(ca, [(float(xs[i]), float(ys[i])) for i in q], (255, 132, 50), 2.6, .8)


def lieu_aumelin(R):
    """La cité des paires : deux moitiés qui se répondent, maisons mitoyennes, arbres et tours par deux."""
    ca, U, V = feuille("aumelin", .80)
    corps, centre, f = carene(ca, U, V, 205, (.64, .68, .46), (.66, .56, .44), dome=50)
    ciel(ca, corps)
    S = ca.S
    v = Ville(ca, "orea", 18.5)
    v.ech = 1.12
    r = []
    for s in (-1, 1):                                                    # deux boucles jumelles qui se touchent
        r.append(v.rue([(256 + s * (74 + 66 * math.cos(a)), 256 + 54 * math.sin(a)) for a in np.linspace(math.pi, 3 * math.pi, 29)], 7))
        r.append(v.rue([(256 + s * 140, 256), (256 + s * 188, 256)], 6, False))
        r.append(v.rue([(256 + s * 74, 202), (256 + s * 80, 158)], 5.5, False))
        r.append(v.rue([(256 + s * 74, 310), (256 + s * 80, 352)], 5.5, False))
    v.rue([(256, 256), (256, 410)], 9, False)
    v.place(256, 256, 24, 19)
    for s in (-1, 1):
        v.place(256 + s * 74, 256, 24, 18)
    v.paver(4.2)
    quai_volant(v)
    im = Image.new("RGBA", (ca.N, ca.N), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    arc = [((256 + 19 * u) * S, (232 - 7 * (1 - u * u)) * S) for u in np.linspace(-1, 1, 15)]
    for l, c in ((5.2, ENCRE), (3.4, (196, 150, 100))):
        d.line(arc, fill=(*c, 255), width=int(l * S), joint="curve")
    a = np.asarray(im, np.float32) / 255
    for s in (-1, 1):
        v.pose(f"tour{s}", lambda r_: tour(r_, 21 * S, "orea", 3), 256 + s * 20, 253, 12, 1)
    v.pose("main", lambda r_: tablee(r_, 16 * S, 2, .8), 256, 266, 10, 2)
    v.note("tours", "Les deux tours", "repere", 256, 246, invente=True)
    v.note("place", "Place des bancs à deux places", "bourg", 256, 258)
    for s in (-1, 1):
        v.pose(f"fontaine{s}", lambda r_: fontaine(r_, 20 * S), 256 + s * 74, 261, 12)
    v.note("marche", "Marché par deux", "bourg", 182, 256, invente=True)
    v.note("jardin", "Jardins jumeaux", "lieu_dit", 330, 256, invente=True)
    # Maisons par paires : un mur en commun.
    def paire(x, y, et, au):
        w = v.w
        (x, y), = v.z([(x, y)])
        if not v.semis.libre(x * S, y * S, w * 1.75 * S) or any(not libre(ca, (x + q) * S, (y - 3) * S) for q in (-14, 0, 14)):
            return
        v.semis.ajoute(x * S, y * S, 0)
        for q, mi in ((-1, True), (1, False)):
            objet(ca, tampon(("paire", mi, et, au), lambda r_: maison(r_, w * S, "orea" if et == 1 else "ambre", et, au, mi), 3), (x + q * w * .70) * S, y * S)
    for s in (-1, 1):
        for a_, k_ in [(q, 1.42) for q in np.linspace(.35, 2.8, 5)] + [(q, 1.42) for q in np.linspace(3.5, 5.95, 5)]:
            paire(256 + s * (74 + 66 * 1.36 * math.cos(a_)), 256 + 8 + 54 * k_ * math.sin(a_), 1 + int(a_ * 7) % 2, int(a_ * 5) % 3 == 0)
        for y in (190, 330):
            paire(256 + s * 156, y, 1, False)
        for y in (242, 280):
            paire(256 + s * 172, y, 1, y == 280)
        paire(256 + s * 74, 234, 1, False)
        paire(256 + s * 74, 290, 1, True)
    ca.objets = ca.objets
    semis = Semis(12 * S)
    for _ in range(1500):                                                  # arbres par deux
        x, y = ca.rng.uniform(0, ca.N / 2), ca.rng.uniform(0, ca.N)
        i, j, j2 = int(y), int(x), int(ca.N - 1 - x)
        if f[i, j] > 6 and f[i, j2] > 6 and (centre[i, j] < .9 or ca.rng.random() < .06) and libre(ca, x, y) and libre(ca, j2, y) and semis.libre(x, y, 21 * S):
            semis.ajoute(x, y, 0)
            e = ("vert", "rib_tree", "tide_maple")[ca.rng.integers(3)]
            forme, tons = FEUILLES[e]
            for q in (x, j2):
                for dx in (-3.4, 3.4):
                    objet(ca, tampon((e, "duo"), lambda r_: arbre(r_, forme, tons, 12.5 * S), 5), q + dx * S, y + dx * .3 * S)
    poser_objets(ca)
    return ca, v.lieux


def lieu_lauze(R):
    """Vallée de Lauze : prés, village de pierre, tables de noce, et le pied d'Oréa au-dessus."""
    ca, U, V = feuille("lauze_valley", .55)
    S, N, rng = ca.S, ca.N, ca.rng
    axe = 250 + 44 * np.sin(V / 96 + .4)
    q = (U - axe) / 210
    H = 135 * np.abs(q) ** 2.1 + bruit(rng, (N, N), 62 * S, 4) * 26 * np.clip(np.abs(q) * 1.6, .1, 1) + (512 - V) * .05
    ondes = [(70, -8), (92, 70), (142, 150), (132, 226), (164, 300), (236, 372), (262, 440), (322, 520)]
    P = np.array(lisser(ondes, 60))
    d = np.full((N // S, N // S), 9e9, np.float32)
    yy, xx = np.mgrid[0:N // S, 0:N // S]
    for x, y in P:
        d = np.minimum(d, np.hypot(xx - x, yy - y))
    d = redim(d, (N, N))
    H -= 16 * np.exp(-(d / 16) ** 2)
    eau = seuil(4.4 + bruit(rng, (N, N), 14 * S, 2) * 1.6 - d, -.7, .7)
    bord = np.minimum(np.minimum(U - 19, 493 - U), np.minimum(V + 20, 512 - V)) + bruit(rng, (N, N), 40 * S, 3) * 16
    dedans = seuil(bord, 10, 24)
    haut = seuil(np.abs(q), .62, 1.0)[..., None]
    coul = mel(np.array([.69, .68, .43], np.float32), np.array([.66, .60, .46], np.float32), haut)
    coul = mel(coul, np.array([.74, .70, .42], np.float32), seuil(bruit(rng, (N, N), 44 * S, 2), .1, .8)[..., None] * .5)
    peindre_fond(ca, {"H": H, "coul": coul, "eau": eau, "dedans": dedans})
    # L'ombre du Titan, puis son pied.
    def patte(ex, ey, dx, dy, griffes=True):
        im = Image.new("L", (N, N), 0)
        dr = ImageDraw.Draw(im)
        c = lisser([(208, -20), (196, 34), (176, 70), (172, 104), (204, 128), (254, 134), (306, 128), (338, 102), (332, 68), (312, 34), (302, -20)], 8)
        t = lambda p: [((256 + (x - 256) * ex + dx) * S, ((y + 20) * ey - 20 + dy) * S) for x, y in p]
        dr.polygon(t(c), fill=255)
        for gx, gy, a in ((186, 116, -.42), (232, 130, -.12), (282, 130, .14), (326, 114, .46)):
            g = [(gx - 11 * math.cos(a), gy - 11 * math.sin(a)), (gx + 34 * math.sin(a) - 5, gy + 26 * math.cos(a)), (gx + 42 * math.sin(a), gy + 38 * math.cos(a)), (gx + 34 * math.sin(a) + 7, gy + 24 * math.cos(a)), (gx + 11 * math.cos(a), gy + 11 * math.sin(a))]
            dr.polygon(t(lisser(g, 5)), fill=255)
        return np.asarray(im, np.float32) / 255
    omb = flou(patte(1.32, 2.12, 14, 0), 4 * S)
    lavis(ca.img, np.array([.44, .42, .56], np.float32), omb * .82 * ca.fort)
    v = Ville(ca, "lauze", 19, (.80, .71, .55))
    v.place(272, 296, 31, 24)
    r1 = v.rue([(480, 452), (412, 420), (352, 366), (306, 322), (272, 296)], 6)
    r2 = v.rue([(272, 296), (216, 270), (178, 232)], 5)
    r3 = v.rue([(272, 296), (322, 262), (376, 248), (430, 214)], 5)
    r4 = v.rue([(272, 296), (268, 236), (260, 176)], 5)
    r5 = v.rue([(272, 296), (228, 326), (196, 336)], 5)
    v.paver(4.6)
    v.pose("tables", lambda r: tablee(r, 26 * S, 5, 1.3), 272, 296, 20, 1)
    v.pose("tables2", lambda r: tablee(r, 21 * S, 4, 1.0), 262, 311, 0, 1)
    v.note("noce", "Tables du mariage", "repere", 272, 296)
    v.note("village", "Lauze", "bourg", 286, 316)
    v.pose("clocher", lambda r: tour(r, 25 * S, "lauze", 2), 316, 298, 13, 1)
    for x, y, l, c in ((388, 306, 46, True), (432, 330, 42, True), (412, 268, 40, False), (112, 300, 44, True), (90, 350, 44, False), (148, 372, 42, True), (378, 214, 38, True), (300, 402, 40, False), (344, 446, 42, True)):
        v.pose(f"champ{x}", lambda r: enclos(r, l * S, 0 if c else 5, c), x, y, l * .62)
    for r, l in ((r1, 6), (r2, 5), (r3, 5), (r4, 5), (r5, 5)):
        v.border(r, l, 1.35, chance=.86)
    v.maison(300, 340); v.maison(240, 288); v.maison(246, 346)
    m = patte(1, 1, 0, 0)
    corps = seuil(flou(m, 1.2 * S), .4, .6)
    bombe = np.clip(distance(m < .5, int(30 * S)) / S / 30, 0, 1)
    b, c = voronoi(rng, N, 15 * S, .7)
    peau = np.array([.56, .47, .38], np.float32) * (1 + (c * .14 + bruit(rng, (N, N), 9 * S, 3) * .12)[..., None])
    gy, gx = np.gradient(flou(bombe, 3 * S))
    peau = peau * (1 + np.clip((gx + gy) * S * 9, -.55, .42)[..., None]) * (.72 + .36 * bombe[..., None])
    lavis(ca.img, np.array([.36, .33, .44], np.float32), np.clip(flou(np.roll(m, (int(9 * S), int(7 * S)), (0, 1)), 3 * S) - corps, 0, 1) * 1.1)
    f = corps * seuil(ca.cadre(), -14, 6)
    ca.img += (peau - ca.img) * f[..., None]
    poser_encre(ca, seuil(.7 * S - b, -.3 * S, .5 * S) * f * .60)
    e = np.where(corps > .5, distance(corps < .5, 3 * S), distance(corps > .5, 3 * S)) / S
    poser_encre(ca, seuil(1.5 - e, -.2, .5))
    interdire(ca, 256 * S, 70 * S, 105 * S)
    v.pose("balancoire", lambda r: balancoire(r, 20 * S), 352, 150, 10)
    v.note("pied", "Pied d’Oréa", "repere", 256, 86)
    v.note("balancoire", "Balançoire à l’écaille", "lieu_dit", 352, 146)
    v.pose("pancarte", lambda r: pancarte(r, 15 * S), 432, 418, 8)
    v.note("entree", "Pancarte de Lauze", "lieu_dit", 432, 414)
    semis = bosquet(ca, ["vert", "pod_tree", "vert", "rib_tree"], 900, 17, 15, lambda i, j: eau[i, j] < .05 and dedans[i, j] > .5 and .22 < abs((U[i, j] - axe[i, j]) / 210) < .95)
    bosquet(ca, ["sapin"], 1100, 13, 15, lambda i, j: abs((U[i, j] - axe[i, j]) / 210) > .8 and dedans[i, j] > .3, semis)
    for _ in range(60):
        x, y = rng.uniform(40, 470), rng.uniform(170, 480)
        if libre(ca, x * S, y * S) and semis.libre(x * S, y * S, 24 * S) and ca.eau[int(y * S), int(x * S)] < .05 and abs((x - axe[int(y * S), int(x * S)]) / 210) < .75:
            semis.ajoute(x * S, y * S, 0)
            objet(ca, tampon("moutons", lambda r: troupeau(r, 6.5 * S, 3, (240, 230, 208)), 5), x * S, y * S)
    poser_objets(ca)
    return ca, v.lieux


def balancoire(rng, t):
    f = Plume(t * .7, t * 1.3, t * .7, t * .2)
    e = max(.9, t * .04)
    f.forme(lisser([(-.6 * t, -1.2 * t), (0, -1.02 * t), (.6 * t, -1.18 * t), (.3 * t, -1.28 * t), (-.6 * t, -1.2 * t)], 5), (146, 120, 96), e)
    for s in (-1, 1):
        f.ligne([(s * .2 * t, -1.06 * t), (s * .22 * t + .08 * t, -.22 * t)], (222, 200, 160), e * 1.2)
    f.forme([(-.2 * t, -.24 * t), (.36 * t, -.24 * t), (.36 * t, -.15 * t), (-.2 * t, -.15 * t)], (172, 120, 76), e)
    return f.fin()


def pancarte(rng, t):
    f = Plume(t * .8, t * 1.2, t * .8, t * .2)
    e = max(.9, t * .05)
    for x in (-.3, .3):
        f.ligne([(x * t, 0), (x * t, -.9 * t)], ENCRE, e * 3)
        f.ligne([(x * t, 0), (x * t, -.9 * t)], (150, 106, 70), e * 1.6)
    f.forme([(-.62 * t, -.45 * t), (.62 * t, -.50 * t), (.62 * t, -1.0 * t), (-.62 * t, -.96 * t)], (212, 178, 122), e)
    for y in (.60, .72, .84):
        f.ligne([(-.44 * t, -y * t), (.40 * t, -(y + .03) * t)], (112, 74, 48), e * .8)
    return f.fin()


def lieu_silent_city(R):
    """Tessane, la cité couchée : les rues montent aux murs et ramènent toutes à la même table."""
    ca, U, V = feuille("silent_city", .95)
    S, N, rng = ca.S, ca.N, ca.rng
    cx, cy = 256, 262
    r = np.hypot((U - cx) / 1.0, (V - cy) / .92)
    n1 = bruit(rng, (N, N), 46 * S, 3)
    dedans = seuil(214 + n1 * 26 - r, -4, 6)
    H = 62 * (r / 190) ** 1.6 + n1 * 9 + 26 * seuil(-(V - cy) - .25 * (U - cx), 60, 190)
    coul = mel(np.array([.70, .70, .56], np.float32), np.array([.70, .64, .62], np.float32), seuil(r + n1 * 30, 110, 200)[..., None])
    peindre_fond(ca, {"H": H, "coul": coul, "eau": np.zeros((N, N), np.float32), "dedans": dedans, "pente_ref": .8})
    ecailles(ca, dedans * seuil(r + n1 * 26, 150, 178), 30, .42)
    v = Ville(ca, "tessane", 17.5, (.82, .76, .64))
    spi = [(cx + (26 + a * 9.0) * math.cos(a + .5), cy + (22 + a * 8.0) * math.sin(a + .5)) for a in np.linspace(0, 17.6, 64)]
    rue = v.rue(spi, 7.5)
    v.place(cx, cy, 34, 26)
    for a in (.2, 1.5, 2.75, 4.0, 5.25):
        v.rue([(cx + 30 * math.cos(a), cy + 24 * math.sin(a)), (cx + 100 * math.cos(a + .30), cy + 86 * math.sin(a + .30)), (cx + 186 * math.cos(a + .5), cy + 168 * math.sin(a + .5))], 4.6)
    v.paver(4.4)
    v.pose("table", lambda q: tablee(q, 34 * S, 7, 1.6), cx, cy + 5, 26, 1)
    v.note("table", "La grande table", "repere", cx, cy)
    v.pose("maison", lambda q: maison(q, 32 * S, "tessane", 2, False), 330, 214, 22)
    v.note("dg_absent_house", "La Maison de l’hôte", "donjon", 330, 206)
    v.pose("fontaine", lambda q: fontaine(q, 26 * S), 178, 226, 15)
    v.note("fontaine", "Fontaine", "repere", 178, 222)
    v.pose("banc", lambda q: banc(q, 17 * S), 322, 330, 10)
    v.note("banc", "Dernier banc", "repere", 322, 326)
    P = np.array(rue)
    a = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    for c_ in (-1, 1):
        for s in np.arange(60, a[-1], 20.5):
            x, y = np.interp(s, a, P[:, 0]), np.interp(s, a, P[:, 1])
            g = math.atan2(y - cy, x - cx)
            e_ = 13 if c_ > 0 else -12
            X, Y = x + e_ * math.cos(g), y + e_ * math.sin(g) + 6
            d = math.hypot(X - cx, Y - cy)
            # La ville est couchée : plus on s'éloigne, plus les maisons penchent, puis elles s'effacent.
            pente = (math.degrees(-(g + math.pi / 2)) + 180) % 360 - 180
            inc = float(np.clip(pente, -90, 90)) * float(seuil(np.float32(d), 84, 168)) * .72
            v.maison(X, Y, None, None, None, round(inc / 6) * 6 if abs(inc) > 8 else 0.0, force=d < 186 + 14 * rng.uniform(-1, 1))
    for i, (x, y, h, b) in enumerate(((132, 176, 26, .25), (214, 122, 26, .1), (330, 140, 28, -.2), (398, 232, 26, -.3), (390, 330, 24, -.2), (118, 312, 24, .3), (226, 402, 24, .0), (262, 172, 20, .1))):
        v.pose(f"ech{i}", lambda q: echelle(q, h * S, b), x, y, 6, 3)
        v.pose(f"pot{i}", lambda q: touffe(q, "fleur", 8 * S), x + 6, y + 1, 0, 3)
    v.note("echelles", "Rues aux échelles", "lieu_dit", 214, 118)
    bosquet(ca, ["sage_willow", "vert"], 900, 21, 15, lambda i, j: dedans[i, j] > .9 and r[i, j] > 60)
    brume(ca, (.93, .91, .92), seuil(r + n1 * 34, 158, 214) * .62 * ca.fondu)
    poser_objets(ca)
    brume(ca, (.93, .91, .90), seuil(r + bruit(rng, (N, N), 30 * S, 3) * 26, 176, 226) * .55 * ca.fondu)
    return ca, v.lieux


def brume(ca, c, a):
    ca.img += (np.array(c, np.float32) - ca.img) * np.clip(a, 0, 1)[..., None]


def banc(rng, t):
    f = Plume(t * .8, t * .8, t * .8, t * .25)
    e = max(.9, t * .05)
    f.ovale(.05 * t, .03 * t, .6 * t, .12 * t, (44, 32, 48, 90))
    for x in (-.42, .42):
        f.ligne([(x * t, 0), (x * t, -.55 * t)], ENCRE, e * 2.6)
    for y in (.24, .42, .56):
        f.forme([(-.55 * t, -(y - .04) * t), (.55 * t, -(y - .04) * t), (.55 * t, -(y + .06) * t), (-.55 * t, -(y + .06) * t)], (182, 132, 84), e * .8)
    return f.fin()


def lieu_halmyre(R):
    """La huitième cité, au fond de l'eau : la grand-rue sous les lampes, et le Titan couché en travers de la porte."""
    ca, U, V = feuille("halmyre", .90)
    S, N, rng = ca.S, ca.N, ca.rng
    n1 = bruit(rng, (N, N), 52 * S, 4)
    bord = np.minimum(np.minimum(U - 19, 493 - U), np.minimum(V, 512 - V)) + n1 * 22
    dedans = seuil(bord, 8, 26)
    H = 34 * (np.abs(V - 256) / 200) ** 2 + n1 * 10
    coul = mel(np.array([.40, .58, .56], np.float32), np.array([.20, .38, .43], np.float32), seuil(np.abs(V - 256) + n1 * 40, 90, 220)[..., None])
    peindre_fond(ca, {"H": H, "coul": coul, "eau": np.zeros((N, N), np.float32), "dedans": dedans, "pente_ref": .8})
    lavis(ca.img, np.array([.44, .66, .68], np.float32), dedans * .55)
    # Rais de lumière venus de la surface.
    x = (U - V * .42) / 512
    rais = np.clip(np.sin(x * 23 + 1.3) * np.sin(x * 9.1) + .1, 0, 1) * seuil(-V, -300, -10)
    brume(ca, (.78, .92, .86), rais * dedans * .26)
    # Le huitième Titan, couché.
    dos = 424 + 9 * np.sin(V / 34) + 14 * np.sin(V / 118 + .5)
    larg = 34 * np.sqrt(np.clip(1 - ((V - 256) / 214) ** 2, 0, 1)) + bruit(rng, (N, N), 12 * S, 2) * 1.6
    q = larg - np.abs(U - dos)
    m = seuil(q, -1, 1)
    bombe = np.clip(q / 26, 0, 1)
    b, c = voronoi(rng, N, 13 * S, .6)
    peau = np.array([.44, .56, .54], np.float32) * (1 + (c * .13)[..., None]) * (.60 + .55 * bombe[..., None])
    peau = peau * (1 + np.clip((dos - U) / 60, -.45, .32)[..., None])
    lavis(ca.img, np.array([.30, .40, .52], np.float32), np.clip(flou(np.roll(m, (int(8 * S), int(9 * S)), (0, 1)), 3 * S) - m, 0, 1) * 1.0)
    ca.img += (peau - ca.img) * m[..., None]
    poser_encre(ca, seuil(.6 * S - b, -.3 * S, .45 * S) * m * .55)
    poser_encre(ca, seuil(1.5 - np.abs(q), -.2, .6) * .95 * seuil(larg, 1.5, 6))
    d = ImageDraw.Draw(ca.masque)
    d.polygon([((x_) * S, y_ * S) for x_, y_ in [(380, 40), (470, 40), (470, 470), (380, 470)]], fill=255)
    v = Ville(ca, "halmyre", 18, (.62, .74, .66))
    g = v.rue([(70, 262), (180, 256), (300, 258), (392, 256)], 12)
    r1 = v.rue([(126, 256), (134, 190), (190, 150), (262, 142)], 6)
    r2 = v.rue([(262, 142), (330, 156), (356, 206), (352, 256)], 6)
    r3 = v.rue([(126, 262), (138, 330), (198, 372), (268, 380)], 6)
    r4 = v.rue([(268, 380), (332, 362), (356, 310), (352, 258)], 6)
    r5 = v.rue([(238, 142), (234, 256), (240, 380)], 6)
    v.place(234, 256, 27, 20)
    v.paver(4.4)
    v.pose("oeil", lambda r: oeil(r, 22 * S), 408, 196, 0, 5)
    v.note("titan", "La huitième, couchée", "repere", 424, 200)
    v.pose("escalier", lambda r: escalier(r, 46 * S), 62, 268, 26, 1)
    v.note("escalier", "Escalier de la surface", "entree", 62, 256)
    v.pose("porte", lambda r: portail_veille(r, 34 * S), 470, 272, 14, 6)
    v.note("porte", "Couloir de la porte", "donjon", 470, 262, vers="halmyre_gate")
    v.pose("coupole", lambda r: ruine(r, "dome", 40 * S), 234, 262, 20, 1)
    v.note("place", "Place des chaises sorties", "bourg", 234, 258, invente=True)
    v.note("rue", "Grand-rue", "lieu_dit", 306, 258)
    for r, l in ((g, 12), (r1, 6), (r2, 6), (r3, 6), (r4, 6), (r5, 6)):
        v.border(r, l, 1.12, dedans=lambda x_, y_: x_ < 384 and y_ > 60)
    v.lampes(g, 17, 13, (255, 214, 128), 0)
    for r in (r1, r2, r3, r4, r5):
        v.lampes(r, 22, 11, (255, 214, 128))
    algue = ("weep", ((30, 84, 78), (48, 116, 98), (92, 158, 126)))
    corail = ("corail", ((150, 84, 86), (196, 122, 116), (232, 176, 156)))
    bosquet(ca, [algue, algue, corail], 900, 18, 16, lambda i, j: dedans[i, j] > .9 and U[i, j] < 380 and abs(V[i, j] - 256) > 60)
    im = Image.new("L", (N, N), 0)
    dr = ImageDraw.Draw(im)
    for _ in range(26):                                                    # bulles
        x0, y0 = rng.uniform(40, 470), rng.uniform(40, 470)
        for k in range(int(rng.integers(2, 5))):
            t = rng.uniform(.8, 2.0)
            X, Y = (x0 + rng.uniform(-3, 3)) * S, (y0 - k * 6) * S
            dr.ellipse([X - t * S, Y - t * S, X + t * S, Y + t * S], outline=210, width=max(1, int(.6 * S)))
    bulles = np.asarray(im, np.float32) / 255 * dedans
    poser_objets(ca)
    brume(ca, (.88, .97, .92), bulles * .8)
    for k in range(7):                                                     # poissons
        x_, y_ = rng.uniform(60, 370), rng.choice((rng.uniform(40, 120), rng.uniform(400, 470)))
        objet(ca, tampon("banc_poissons", lambda r: poissons(r, 15 * S), 4), x_ * S, y_ * S, .9, False)
    poser_objets(ca)
    pts = [(x_ * S, y_ * S) for x_, y_ in g[::3]] + lampions(ca, m > .5, 3, 14, 26)
    eclairer(ca, pts, (255, 214, 130), 9, .42)
    return ca, v.lieux


def oeil(rng, t):
    """Un œil entrouvert dans la carapace."""
    f = Plume(t * .9, t * .7, t * .9, t * .7)
    e = max(1.0, t * .05)
    f.halo(0, 0, .8 * t, JADE, .7)
    am = lisser([(-.6 * t, .02 * t), (-.1 * t, -.24 * t), (.6 * t, .0), (.05 * t, .17 * t), (-.6 * t, .02 * t)], 7)
    f.forme(am, (214, 246, 226), e * 1.3)
    f.ovale(.02 * t, -.02 * t, .17 * t, .17 * t, (42, 150, 134), e)
    f.ovale(.02 * t, -.02 * t, .05 * t, .16 * t, (12, 26, 30))
    f.ligne(lisser([(-.72 * t, -.08 * t), (-.1 * t, -.40 * t), (.70 * t, -.12 * t)], 6), ENCRE, e * 1.8)
    return f.fin()


def escalier(rng, t):
    """Le grand escalier qui descend de la surface, dans un puits de lumière."""
    f = Plume(t * .7, t * 1.1, t * .8, t * .3)
    e = max(.9, t * .022)
    f.halo(0, -.6 * t, .85 * t, (222, 246, 230), .85)
    for i in range(9):
        u = i / 8
        l, y = mel(.20, .44, u), mel(-.92, .06, u)
        x = mel(.10, 0, u)
        f.forme([((x - l) * t, y * t), ((x + l) * t, y * t), ((x + l) * t, (y + .115) * t), ((x - l) * t, (y + .115) * t)], teinte((196, 204, 178), .3 - .45 * u), e)
        f.ligne([((x - l) * t, (y + .075) * t), ((x + l) * t, (y + .075) * t)], (92, 116, 108), e * .8)
    return f.fin()


def poissons(rng, t):
    f = Plume(t * 1.1, t * .7, t * 1.1, t * .6)
    e = max(.8, t * .04)
    s = rng.choice((-1, 1))
    for x, y, l in ((-.5, -.2, .34), (.1, .05, .40), (.55, -.26, .30), (-.2, .30, .28)):
        c = ((226, 178, 110), (214, 122, 92))[rng.integers(2)]
        f.forme([((x - s * l * .8) * t, y * t), ((x - s * l * 1.35) * t, (y - l * .32) * t), ((x - s * l * 1.35) * t, (y + l * .32) * t)], c, e)
        f.ovale(x * t, y * t, l * t, l * .40 * t, c, e)
        f.ovale((x + s * l * .6) * t, (y - l * .06) * t, .03 * t, .03 * t, ENCRE)
    return f.fin()


def lieu_breach(R):
    """Bord du monde : la chaussée des huit seuils, la fente qui respire, et la porte d'en face."""
    ca, U, V = feuille("breach", 1.5)
    S, N, rng = ca.S, ca.N, ca.rng
    n1, n2 = bruit(rng, (N, N), 46 * S, 4), bruit(rng, (N, N), 13 * S, 3)
    b, c = voronoi(rng, N, 30 * S, .95)
    ax = 268 + 15 * np.sin(V / 37) + 8 * np.sin(V / 15.5 + 1)
    loin = np.abs(U - ax)
    # La terre se défait en morceaux à l'approche de la fente.
    joint = seuil(150 - loin + n1 * 26, 0, 150) * 13
    garde = np.maximum(seuil(17 + n2 * 2 - np.abs(V - 256 - 4 * np.sin(U / 40)), 0, 5) * seuil(loin, 18, 26), 0)
    sol = seuil(b / S - joint - 8 * seuil(66 - loin + c * 40, 0, 40), -.8, 1.0)
    sol = np.maximum(sol, garde)
    dedans = seuil(np.minimum(np.minimum(U - 19, 493 - U), np.minimum(V, 512 - V)) + n1 * 20, 8, 28)
    H = 9 * n1 + 8 * c * (joint > 1) + 22 * seuil(loin + n1 * 30, 120, 230)
    cote = seuil(U - ax, -20, 20)[..., None]
    coul = mel(np.array([.56, .60, .52], np.float32), np.array([.60, .54, .62], np.float32), cote)
    peindre_fond(ca, {"H": H, "coul": coul, "eau": np.zeros((N, N), np.float32), "dedans": dedans, "vide": np.zeros((N, N), np.float32), "pente_ref": .9})
    vide = (1 - sol) * dedans
    prof = mel(np.array([.24, .30, .42], np.float32), np.array([.075, .085, .17], np.float32), seuil(loin + n1 * 30, 190, 30)[..., None])
    prof = prof * (1 + (n2 * .10 + n1 * .15)[..., None])
    ca.img += (prof - ca.img) * vide[..., None]
    for k in range(1, 9):                                                  # l'air respire : ondes de part et d'autre
        l = np.exp(-((loin - k * 15 - n2 * 1.6 - n1 * 3) / 1.1) ** 2) * (1 - k / 10)
        brume(ca, (.62, .90, .86), l * vide * .55)
    g = np.where(sol > .5, distance(sol < .5, 4 * S), distance(sol >= .5, 6 * S)) / S
    poser_encre(ca, seuil(1.3 - np.where(sol > .5, g, g), -.2, .5) * dedans * .95)
    tr = np.where(sol > .5, 0, seuil(5.5 - distance(np.roll(sol, (int(3.4 * S), 0), (0, 1)) >= .5, 6 * S) / S, 0, 5)) * dedans   # tranche des morceaux
    ca.img += (np.array([.36, .30, .33], np.float32) - ca.img) * (tr * (sol < .5) * np.roll(sol, (int(4 * S), 0), (0, 1)) * .75)[..., None]
    v = Ville(ca, "halmyre", 18, (.76, .74, .66))
    v.rue([(70, 256), (110, 258), (160, 252), (206, 256), (244, 257)], 13)
    v.rue([(292, 256), (336, 259), (386, 253), (440, 256)], 13)
    v.paver(5.2, .95)
    # La fente.
    l = np.exp(-(loin / (3.0 + 2.2 * np.sin(V / 29) ** 2)) ** 2) * dedans * seuil(np.abs(V - 256), 244, 190)
    brume(ca, (.55, .95, .86), np.exp(-(loin / 24) ** 2) * dedans * seuil(np.abs(V - 256), 246, 150) * .55)
    brume(ca, (.96, 1.0, .95), l * 1.1)
    v.pose("porte1", lambda r: portail_veille(r, 58 * S), 66, 276, 30, 1)
    v.pose("porte2", lambda r: portail_veille(r, 58 * S), 446, 276, 30, 1)
    v.note("porte", "La porte tenue", "entree", 66, 256)
    v.note("porte_en_face", "La porte d’en face", "repere", 446, 256)
    v.note("fente", "La Fracture", "repere", 268, 256)
    for i, x in enumerate((104, 132, 160, 190, 316, 346, 376, 406)):          # huit seuils
        v.pose(f"seuil{i}", lambda r: ruine(r, "relay" if i % 3 else "court", 25 * S, (190, 196, 184)), x, 247 + 3 * (i % 2), 0)
    v.note("huit_seuils", "Huit seuils", "rencontre", 361, 250)
    v.note("battants", "Les battants sans maison", "rencontre", 118, 250)
    v.note("retiennent", "Ceux qui se retiennent", "rencontre", 190, 254)
    v.note("dg_breach", "Le Couloir d’en face", "donjon", 268, 262)
    v.lampes([(80, 268), (242, 266)], 20, 13, (255, 220, 150))
    v.lampes([(296, 266), (440, 268)], 20, 13, (190, 240, 230))
    for x, y in ((110, 160), (152, 366), (90, 390), (400, 150), (380, 372), (436, 350), (70, 120), (450, 100)):
        i, j = int(y * S), int(x * S)
        if sol[i, j] > .5:
            v.pose(f"battant{x}", lambda r: battant(r, 26 * S), x, y, 12)
    bosquet(ca, ["ash_wood", "star_candle"], 600, 34, 16, lambda i, j: sol[i, j] > .95 and loin[i, j] > 90 and dedans[i, j] > .9 and g[i, j] > 3.5)
    poser_objets(ca)
    return ca, v.lieux


def battant(rng, t):
    """Une porte debout, sans maison autour."""
    f = Plume(t * .6, t * 1.1, t * .6, t * .2)
    e = max(.9, t * .035)
    f.ovale(.06 * t, .02 * t, .42 * t, .10 * t, (24, 20, 40, 110))
    f.forme([(-.30 * t, 0), (.30 * t, 0), (.30 * t, -.95 * t), (-.30 * t, -.95 * t)], (170, 150, 122), e)
    f.forme([(-.22 * t, 0), (.22 * t, 0), (.22 * t, -.86 * t), (-.22 * t, -.86 * t)], (34, 30, 52), e)
    f.halo(0, -.4 * t, .3 * t, (160, 240, 226), .6)
    f.forme([(-.22 * t, 0), (.06 * t, .08 * t), (.06 * t, -.78 * t), (-.22 * t, -.86 * t)], (124, 82, 58), e)
    f.ovale(0, -.36 * t, .03 * t, .03 * t, (232, 190, 104), e * .7)
    return f.fin()


def rayonnage(rng, l, h):
    """Étagère d'archives vue de face."""
    f = Plume(l * .6, h * 1.15, l * .6, h * .25)
    e = max(.8, h * .045)
    f.ovale(.04 * l, .04 * h, .55 * l, .14 * h, (40, 26, 32, 100))
    f.forme([(-.5 * l, 0), (.5 * l, 0), (.5 * l, -h), (-.5 * l, -h)], (92, 60, 42), e)
    for r in range(3):
        y = -h * (.06 + .31 * r)
        x = -.46 * l
        while x < .42 * l:
            w = rng.uniform(.035, .07) * l
            k = rng.uniform(.18, .26) * h
            f.forme([(x, y), (x + w, y), (x + w, y - k), (x, y - k)], ((206, 184, 144), (150, 74, 58), (226, 210, 176), (92, 112, 112), (176, 132, 78))[rng.integers(5)], e * .45)
            x += w * 1.02
        f.ligne([(-.48 * l, y), (.48 * l, y)], (150, 104, 68), e * 1.2)
    f.forme([(-.54 * l, -h), (.54 * l, -h), (.50 * l, -1.09 * h), (-.50 * l, -1.09 * h)], (132, 90, 60), e)
    return f.fin()


def lieu_oath_registry(R):
    """Le Greffe : des salles d'archives taillées dans la nuque du Titan. Plan imaginé d'après les quatre salles écrites."""
    ca, U, V = feuille("oath_registry", 3.2)
    S, N, rng = ca.S, ca.N, ca.rng
    im = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(im)
    R_ = lambda a, b, c_, e_, r=5: d.rounded_rectangle([a * S, b * S, c_ * S, e_ * S], radius=r * S, fill=255)
    R_(206, 440, 306, 492)                                                  # parvis de la porte
    R_(247, 404, 265, 446, 2)
    R_(108, 306, 404, 408)                                                  # les trois copies : nef et alcôves
    for x in (146, 256, 366):
        d.ellipse([(x - 25) * S, 280 * S, (x + 25) * S, 330 * S], fill=255)
    R_(388, 338, 446, 356, 2)
    R_(430, 150, 462, 356, 3)                                               # la marge : longue et étroite
    R_(330, 150, 462, 170, 3)
    R_(50, 330, 112, 348, 2)
    R_(50, 196, 70, 348, 3)
    R_(50, 176, 186, 196, 3)
    R_(82, 214, 186, 272); R_(94, 190, 106, 220, 2)                         # réserves
    R_(330, 200, 414, 268); R_(410, 226, 436, 240, 2)
    R_(249, 236, 263, 300, 2)
    d.ellipse([(256 - 76) * S, 62 * S, (256 + 76) * S, 214 * S], fill=255)   # la salle du Greffier
    R_(180, 176, 200, 196, 2); R_(249, 200, 263, 250, 2)
    J, I = np.mgrid[0:N, 0:N]
    b0 = flou(np.asarray(im, np.float32) / 255, 1.2 * S)
    sol = b0[np.clip(J + bruit(rng, (N, N), 10 * S, 2) * 1.5 * S, 0, N - 1).astype(int), np.clip(I + bruit(rng, (N, N), 10 * S, 2) * 1.5 * S, 0, N - 1).astype(int)]
    peindre_plan(ca, sol, np.clip((420 - V) / 420, 0, 1) * .35, (.82, .72, .56), (.52, .38, .33), dalle=11, ecaille_=34)
    # Taches et ratures.
    t = seuil(bruit(rng, (N, N), 11 * S, 3), .52, .80) * (sol > .5) * seuil(-np.hypot(U - 256, V - 138), -84, -30)
    poser_encre(ca, t * .82, (30, 24, 40))
    preparer_objets(ca)
    v = Ville(ca, "ostrelle", 18)
    marches(ca, 256 * S, 480 * S, 0, 1, 34 * S, 6)
    v.pose("porte", lambda r: porte_huit(r, 46 * S), 256, 447, 0, 1)
    v.note("entree", "La porte qui veut tout", "rencontre", 256, 446)
    for x in (146, 256, 366):
        v.pose(f"copie{x}", lambda r: pupitre(r, 27 * S), x, 318, 0, 1)
    v.note("copies", "Les trois copies", "rencontre", 256, 352)
    v.note("marge", "La marge", "rencontre", 446, 252)
    v.note("greffier", "Le Greffier", "gardien", 256, 138)
    for x in (134, 172, 210, 302, 340, 378):
        for y in (366, 396):
            v.pose(f"ray{(x + y) % 3}", lambda r: rayonnage(r, 31 * S, 21 * S), x, y, 0)
    for x in (108, 134, 160):
        for y in (242, 265):
            v.pose(f"ra{(x + y) % 3}", lambda r: rayonnage(r, 23 * S, 19 * S), x, y, 0)
    for x in (352, 380):
        for y in (232, 260):
            v.pose(f"rb{(x + y) % 3}", lambda r: rayonnage(r, 24 * S, 20 * S), x + 6, y, 0)
    for y in range(180, 340, 26):
        v.pose(f"rc{y % 3}", lambda r: rayonnage(r, 14 * S, 17 * S), 454, y, 0)
    for a in np.linspace(math.pi * 1.12, math.pi * 1.88, 6):
        v.pose(f"rd{a:.1f}", lambda r: rayonnage(r, 25 * S, 24 * S), 256 + 60 * math.cos(a), 146 + 58 * math.sin(a), 0)
    v.pose("bureau", lambda r: pupitre(r, 46 * S, True), 256, 158, 0, 1)
    for x, y in ((186, 130), (326, 130), (220, 196), (292, 196), (120, 344), (392, 344), (222, 402), (290, 402), (60, 260), (446, 200), (446, 300), (222, 470), (290, 470)):
        v.pose("lampe", lambda r: lanterne(r, 18 * S), x, y, 0)
    poser_objets(ca)
    return ca, v.lieux


def porte_huit(rng, t):
    """La porte aux huit trous, un par cité."""
    f = Plume(t * .8, t * .9, t * .8, t * .2)
    e = max(1.0, t * .026)
    f.forme([(-.62 * t, 0), (.62 * t, 0), (.62 * t, -.70 * t), (-.62 * t, -.70 * t)], (170, 150, 124), e * 1.2)
    f.forme([(-.68 * t, -.70 * t), (.68 * t, -.70 * t), (.60 * t, -.82 * t), (-.60 * t, -.82 * t)], (196, 176, 146), e)
    f.forme([(-.24 * t, 0), (.24 * t, 0), (.24 * t, -.40 * t), (0, -.54 * t), (-.24 * t, -.40 * t)], (92, 60, 46), e)
    f.ligne([(0, 0), (0, -.53 * t)], ENCRE, e)
    for i in range(8):
        x = (-.525 + .15 * i) * t
        f.ovale(x, -.61 * t, .045 * t, .045 * t, (34, 24, 26) if i != 1 else (232, 224, 206), e * .8)
    for s in (-1, 1):
        f.halo(s * .43 * t, -.30 * t, .2 * t, (255, 200, 110), .9)
        f.ovale(s * .43 * t, -.30 * t, .05 * t, .07 * t, (255, 226, 150), e * .8)
    return f.fin()


def pupitre(rng, t, grand=False):
    f = Plume(t * .8, t * .9, t * .8, t * .25)
    e = max(.9, t * .032)
    f.ovale(.04 * t, .03 * t, .5 * t, .12 * t, (40, 26, 32, 100))
    l = .52 if grand else .34
    f.forme([(-l * t, 0), (l * t, 0), (l * t, -.30 * t), (-l * t, -.30 * t)], (116, 74, 50), e)
    f.forme([(-(l + .06) * t, -.28 * t), ((l + .06) * t, -.28 * t), (l * .9 * t, -.52 * t), (-l * .9 * t, -.52 * t)], (150, 102, 66), e)
    f.forme([(-.20 * t, -.31 * t), (.0, -.35 * t), (.20 * t, -.31 * t), (.17 * t, -.50 * t), (0, -.53 * t), (-.17 * t, -.50 * t)], (246, 236, 208), e * .8)
    for y in (.38, .43, .47):
        f.ligne([(-.14 * t, -y * t), (-.03 * t, -(y + .02) * t)], (90, 70, 60), e * .5)
        f.ligne([(.03 * t, -(y + .02) * t), (.14 * t, -y * t)], (90, 70, 60), e * .5)
    f.halo(l * .75 * t, -.62 * t, .3 * t, (255, 206, 120), .95)
    f.ovale(l * .75 * t, -.60 * t, .05 * t, .08 * t, (255, 232, 160), e * .8)
    f.fuseau([(-l * .7 * t, -.46 * t), (-l * .85 * t, -.70 * t), (-l * .6 * t, -.86 * t)], (240, 234, 222), .07 * t, .2)
    return f.fin()


def lieu_cindre_wound(R):
    """La plaie : terrasses de cendre en cercles, chair rouge au fond, l'Ancre rouillée au centre."""
    ca, U, V = feuille("cindre_wound", 2.4)
    S, N, rng = ca.S, ca.N, ca.rng
    n1, n2 = bruit(rng, (N, N), 40 * S, 4), bruit(rng, (N, N), 11 * S, 3)
    cx, cy = 256, 262
    r = np.hypot((U - cx) / 1.02, (V - cy) / .90) + n1 * 9 + n2 * 2.4
    niveaux = [(196, 0), (168, -9), (140, -19), (112, -30), (82, -42), (54, -52)]
    H = np.zeros((N, N), np.float32)
    for q, z in niveaux:
        H = np.where(r < q + 3, mel(H, z, seuil(-r, -q - 3, -q + 3)), H)
    H += n2 * 1.2
    dedans = seuil(np.minimum(np.minimum(U - 19, 493 - U), np.minimum(V, 512 - V)) + n1 * 18, 8, 28)
    coul = mel(np.array([.46, .40, .38], np.float32), np.array([.34, .28, .29], np.float32), seuil(-r, -200, -110)[..., None])
    coul = mel(coul, np.array([.66, .24, .20], np.float32), seuil(-r + n2 * 14, -112, -74)[..., None])
    peindre_fond(ca, {"H": H, "coul": coul, "eau": np.zeros((N, N), np.float32), "dedans": dedans, "pente_ref": 1.0})
    for q, _ in niveaux:
        poser_encre(ca, np.exp(-((r - q) / 1.3) ** 2) * dedans * .85)
        brume(ca, (.94, .82, .68), np.exp(-((r - q - 2.8) / 1.0) ** 2) * dedans * .5)
    b, c = voronoi(rng, N, 12 * S, .9)                                      # veines de la chair
    chair = seuil(-r + n2 * 8, -98, -74)
    brume(ca, (.96, .42, .24), np.exp(-(b / (1.3 * S)) ** 2) * chair * .75)
    brume(ca, (1.0, .56, .30), np.exp(-(r / 40) ** 2) * .55)
    v = Ville(ca, "cindre", 24, (.60, .50, .43))
    rampe = [(cx + (196 - 7.6 * a) * 1.02 * math.cos(a * 1.0 + 1.9), cy + (196 - 7.6 * a) * .90 * math.sin(a * 1.0 + 1.9)) for a in np.linspace(0, 17.4, 90)]
    v.rue(rampe[:4], 9)
    x = Image.new("L", (N, N), 0)
    ImageDraw.Draw(x).line([(a * S, b_ * S) for a, b_ in rampe], fill=255, width=int(6.4 * S), joint="curve")
    m = flou(np.asarray(x, np.float32) / 255, .8 * S)
    ca.img += (np.array([.70, .58, .48], np.float32) * (1 + n2[..., None] * .1) - ca.img) * (seuil(m, .4, .6) * .72)[..., None]
    poser_encre(ca, np.exp(-((m - .5) / .16) ** 2) * .55)
    ca.bloc.line([(a * S, b_ * S) for a, b_ in rampe], fill=255, width=int(8 * S))
    v.pose("ancre", lambda q: ancre(q, 92 * S), cx, cy + 26, 44, 1)
    v.note("noeud", "Le Nœud de rouille", "gardien", cx, cy)
    v.note("croute", "La croûte", "rencontre", 322, 262)
    v.pose("mur", lambda q: mur_noms(q, 50 * S), 150, 214, 26, 1)
    v.note("mur", "Le mur des tours", "rencontre", 150, 206)
    v.note("puits", "Le puits", "rencontre", *[round(q, 1) for q in rampe[3]])
    v.pose("treuil", lambda q: treuil(q, 42 * S), 198, 452, 22, 1)
    v.note("bord", "Bord du puits", "entree", 198, 446)
    ang = np.linspace(0, 2 * math.pi, 13)[:-1]
    for i, a in enumerate(ang):                                              # douze gardes de cendre, douze feux
        v.pose("garde", lambda q: lanterne(q, 19 * S, (255, 150, 70)), cx + 70 * math.cos(a + .2), cy + 6 + 60 * math.sin(a + .2), 0, 1)
    for i in range(70):
        a = rng.uniform(0, 2 * math.pi)
        q = rng.uniform(214, 246)
        X, Y = cx + q * 1.02 * math.cos(a), cy + q * .98 * math.sin(a)
        if 34 < X < 478 and 34 < Y < 490:
            v.maison(X, Y, pas=1.05)
    for i, (X, Y) in enumerate(((62, 96), (446, 84), (462, 430), (54, 440), (420, 470))):
        v.pose(f"ch{i}", lambda q: cheminee(q, 40 * S), X, Y, 12, 1)
    braises(ca, seuil(-r, -190, -180), 260)
    poser_objets(ca)
    return ca, v.lieux


def mur_noms(rng, t):
    f = Plume(t * .7, t * .8, t * .8, t * .2)
    e = max(1.0, t * .024)
    f.ovale(.08 * t, .03 * t, .62 * t, .12 * t, (30, 20, 30, 120))
    f.forme([(-.56 * t, 0), (.56 * t, 0), (.56 * t, -.52 * t), (.40 * t, -.62 * t), (-.44 * t, -.60 * t), (-.56 * t, -.50 * t)], (150, 134, 122), e * 1.2)
    f.forme([(.56 * t, 0), (.66 * t, -.06 * t), (.66 * t, -.54 * t), (.56 * t, -.52 * t)], (96, 80, 78), e)
    for i in range(7):
        y = (-.10 - .062 * i) * t
        for j in range(4):
            x = (-.48 + .26 * j) * t
            f.ligne([(x, y), (x + rng.uniform(.12, .20) * t, y)], (72, 54, 52), e * .8)
    return f.fin()


def treuil(rng, t):
    f = Plume(t * .7, t * 1.1, t * .7, t * .2)
    e = max(1.0, t * .03)
    f.ovale(.06 * t, .02 * t, .5 * t, .11 * t, (30, 20, 30, 120))
    for s in (-1, 1):
        f.ligne([(s * .40 * t, 0), (s * .08 * t, -.92 * t)], ENCRE, e * 4)
        f.ligne([(s * .40 * t, 0), (s * .08 * t, -.92 * t)], (138, 94, 64), e * 2.4)
    f.ligne([(-.27 * t, -.36 * t), (.27 * t, -.36 * t)], (112, 74, 52), e * 3.4)
    f.ovale(0, -.36 * t, .13 * t, .13 * t, (176, 118, 72), e)
    f.ligne([(0, -.92 * t), (0, -.12 * t)], (222, 200, 160), e * 1.1)
    f.forme([(-.12 * t, -.14 * t), (.12 * t, -.14 * t), (.09 * t, .05 * t), (-.09 * t, .05 * t)], (150, 104, 68), e)
    return f.fin()


def grand_fourneau(rng, t):
    """Le Haut-Fourneau muet : cuve cerclée, gueule rouge, tuyaux."""
    f = Plume(t * .75, t * 1.2, t * .8, t * .2)
    e = max(1.0, t * .014)
    c = (112, 92, 88)
    f.ovale(.08 * t, .02 * t, .60 * t, .12 * t, (24, 14, 22, 140))
    f.halo(0, -1.0 * t, .42 * t, (255, 130, 50), .9)
    f.forme([(-.46 * t, 0), (.46 * t, 0), (.44 * t, -.20 * t), (.30 * t, -.34 * t), (.36 * t, -.58 * t), (.22 * t, -.96 * t), (-.22 * t, -.96 * t), (-.36 * t, -.58 * t), (-.30 * t, -.34 * t), (-.44 * t, -.20 * t)], c, e * 1.4)
    f.voile([(.10 * t, 0), (.46 * t, 0), (.44 * t, -.20 * t), (.30 * t, -.34 * t), (.36 * t, -.58 * t), (.22 * t, -.96 * t), (.06 * t, -.96 * t)], (34, 16, 34, 150))
    f.voile([(-.42 * t, -.02 * t), (-.40 * t, -.20 * t), (-.27 * t, -.34 * t), (-.32 * t, -.58 * t), (-.19 * t, -.94 * t), (-.11 * t, -.94 * t), (-.2 * t, -.5 * t), (-.24 * t, 0)], (220, 180, 150, 90))
    for y, l in ((.10, .455), (.27, .37), (.42, .325), (.60, .352), (.76, .30), (.90, .24)):
        f.ligne([(-l * t, -y * t), (0, -(y - .025) * t), (l * t, -y * t)], ENCRE, e * 4)
        f.ligne([(-l * t, -y * t), (0, -(y - .025) * t), (l * t, -y * t)], (176, 120, 76), e * 2.2)
        for q in np.linspace(-.8, .8, 7):
            f.ovale(q * l * t, -(y - .022 * (1 - abs(q))) * t, e * 1.1, e * 1.1, (232, 186, 120), e * .3)
    f.ovale(0, -.96 * t, .235 * t, .055 * t, (255, 170, 80), e * 1.3)
    f.forme(lisser([(-.17 * t, 0), (-.17 * t, -.14 * t), (0, -.27 * t), (.17 * t, -.14 * t), (.17 * t, 0)], 5), (252, 150, 60), e * 1.4)
    f.halo(0, -.09 * t, .30 * t, (255, 226, 140), 1)
    for x in (-.10, -.03, .04, .11):
        f.ligne([(x * t, 0), (x * t, -.20 * t)], (60, 34, 32), e * 1.3)
    for s in (-1, 1):
        f.ovale(s * .20 * t, -.47 * t, .05 * t, .05 * t, (255, 186, 96), e)
    return f.fin()


def lieu_cindre_forges(R):
    """Le Haut-Fourneau muet : la grille, les tuyaux plantés dans la peau brûlante, la salle des moules, la fosse."""
    ca, U, V = feuille("cindre_forges", 2.2)
    S, N, rng = ca.S, ca.N, ca.rng
    n1, n2 = bruit(rng, (N, N), 44 * S, 4), bruit(rng, (N, N), 11 * S, 3)
    dedans = seuil(np.minimum(np.minimum(U - 19, 493 - U), np.minimum(V, 512 - V)) + n1 * 18, 8, 28)
    peau = seuil(-np.hypot((U - 400) / 1.0, (V - 150) / 1.15) + n1 * 16, -112, -92)
    fosse = np.hypot((U - 200) / 1.25, (V - 392) / .86) + n2 * 2
    H = n1 * 5 + 11 * peau * np.clip(1 - np.hypot(U - 400, V - 150) / 150, 0, 1) - 26 * seuil(-fosse, -62, -50)
    coul = mel(np.array([.48, .42, .39], np.float32), np.array([.78, .34, .24], np.float32), peau[..., None])
    peindre_fond(ca, {"H": H, "coul": coul, "eau": np.zeros((N, N), np.float32), "dedans": dedans, "pente_ref": .9})
    b, c = voronoi(rng, N, 25 * S, .8)
    ecailles(ca, dedans * (1 - peau) * seuil(np.abs(U - 220) + n1 * 60, 120, 200), 34, .36)
    poser_encre(ca, seuil(.8 * S - b, -.3 * S, .5 * S) * peau * .7)
    brume(ca, (1.0, .60, .30), np.exp(-(b / (3.4 * S)) ** 2) * peau * .75)
    brume(ca, (1.0, .72, .40), seuil(-np.hypot(U - 400, V - 150), -70, -10) * peau * .34)
    fonte = seuil(-fosse, -46, -42)
    f = mel(np.array([1.0, .86, .46], np.float32), np.array([.86, .30, .12], np.float32), seuil(fosse + n2 * 16, 4, 44)[..., None])
    ca.img += (f - ca.img) * fonte[..., None]
    for q in (43, 53, 62):
        poser_encre(ca, np.exp(-((fosse - q) / 1.2) ** 2) * .9)
    brume(ca, (1.0, .60, .28), np.exp(-(np.maximum(fosse - 44, 0) / 26) ** 2) * .32 * dedans)
    v = Ville(ca, "cindre", 24, (.62, .52, .46))
    r1 = v.rue([(62, 470), (96, 420), (112, 350), (150, 296), (214, 268)], 11)
    v.rue([(214, 268), (290, 300), (352, 372), (402, 398)], 9)
    v.place(222, 270, 60, 26)
    v.paver(6.5)
    # Les tuyaux.
    im = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, P in enumerate(([(238, 176), (300, 128), (352, 108), (392, 116)], [(246, 206), (310, 188), (360, 176), (412, 158)], [(246, 236), (312, 238), (366, 226), (404, 204)], [(200, 246), (196, 300), (190, 344), (196, 372)])):
        Q = [(x * S, y * S) for x, y in lisser(P, 10)]
        for l, c_, o in ((13, ENCRE, 0), (10.4, (150, 96, 66), 0), (4.0, (214, 154, 104), -2.2), (2.2, (98, 56, 46), 3.4)):
            d.line([(x + o * S * .3, y + o * S) for x, y in Q], fill=(*c_, 255), width=int(l * S), joint="curve")
        for j in range(4, len(Q) - 2, 6):
            (x, y), (x2, y2) = Q[j], Q[j + 1]
            g = math.hypot(x2 - x, y2 - y) or 1
            nx, ny = -(y2 - y) / g * 8 * S, (x2 - x) / g * 8 * S
            d.line([(x - nx, y - ny), (x + nx, y + ny)], fill=(*ENCRE, 255), width=int(5 * S))
            d.line([(x - nx * .85, y - ny * .85), (x + nx * .85, y + ny * .85)], fill=(196, 138, 90, 255), width=int(2.8 * S))
        x, y = Q[-1]
        d.ellipse([x - 9 * S, y - 7 * S, x + 9 * S, y + 7 * S], fill=(255, 190, 100, 255), outline=(*ENCRE, 255), width=int(1.6 * S))
    a = np.asarray(im, np.float32) / 255
    lavis(ca.img, np.array([.40, .32, .40], np.float32), np.clip(np.roll(a[..., 3], (int(5 * S), int(4 * S)), (0, 1)) - a[..., 3], 0, 1) * .8)
    ca.img += (a[..., :3] - ca.img) * a[..., 3:]
    ca.masque.paste(255, mask=im.getchannel("A"))
    v.pose("fourneau", lambda r: grand_fourneau(r, 150 * S), 196, 262, 66, 1)
    v.note("fourneau", "Haut-Fourneau muet", "repere", 196, 210)
    v.note("tuyaux", "Les tuyaux", "rencontre", 330, 180)
    v.note("fosse", "La fosse", "gardien", 200, 392)
    v.pose("grille", lambda r: grille(r, 58 * S), 84, 452, 30, 1)
    v.note("grille", "La grille", "rencontre", 84, 440)
    for i in range(4):
        for j in range(3):
            v.pose("moule", lambda r: moule(r, 23 * S), 352 + i * 30, 352 + j * 26, 11, n=2)
    v.note("moules", "La salle des moules", "rencontre", 396, 376)
    for i, (x, y, t) in enumerate(((88, 190, 58), (116, 160, 48), (70, 260, 46), (290, 78, 44), (452, 300, 50), (300, 470, 46), (444, 470, 44))):
        v.pose(f"ch{i}", lambda r: cheminee(r, t * S), x, y, 14, 1)
    for x, y in ((60, 340), (120, 100), (330, 440), (140, 470), (240, 480), (462, 380), (150, 118), (60, 130)):
        v.maison(x, y)
    bosquet(ca, ["ash_wood"], 500, 30, 18, lambda i, j: dedans[i, j] > .9 and peau[i, j] < .02 and fosse[i, j] > 74)
    braises(ca, dedans * seuil(-fosse, -110, -60), 90)
    braises(ca, peau, 110)
    poser_objets(ca)
    return ca, v.lieux


def grille(rng, t):
    f = Plume(t * .75, t * .95, t * .75, t * .2)
    e = max(1.0, t * .022)
    f.ovale(.05 * t, .02 * t, .62 * t, .11 * t, (24, 14, 22, 130))
    for s in (-1, 1):
        bloc(f, s * .50 * t, 0, .18 * t, .70 * t, (138, 116, 108), e, .25)
        f.halo(s * .50 * t, -.80 * t, .18 * t, (255, 150, 70), 1)
    for x in np.linspace(-.36, .36, 9):
        f.ligne([(x * t, 0), (x * t, -(.60 + .10 * math.cos(x * 4)) * t)], ENCRE, e * 2.4)
        f.forme([((x - .025) * t, -(.60 + .10 * math.cos(x * 4)) * t), (x * t, -(.70 + .10 * math.cos(x * 4)) * t), ((x + .025) * t, -(.60 + .10 * math.cos(x * 4)) * t)], (196, 138, 90), e * .6)
    for y in (.14, .46):
        f.ligne([(-.40 * t, -y * t), (.40 * t, -y * t)], (112, 76, 62), e * 2.6)
    return f.fin()


def moule(rng, t):
    f = Plume(t * .7, t * .6, t * .7, t * .3)
    e = max(.9, t * .04)
    f.ovale(.05 * t, .06 * t, .56 * t, .2 * t, (24, 14, 22, 110))
    f.forme([(-.5 * t, .06 * t), (.36 * t, .06 * t), (.54 * t, -.16 * t), (-.32 * t, -.16 * t)], (120, 100, 92), e)
    f.forme([(-.5 * t, .06 * t), (.36 * t, .06 * t), (.36 * t, .18 * t), (-.5 * t, .18 * t)], (78, 62, 62), e)
    chaud = rng.random() < .55
    f.forme([(-.34 * t, .0), (.28 * t, .0), (.40 * t, -.11 * t), (-.23 * t, -.11 * t)], (255, 176, 82) if chaud else (58, 44, 46), e * .8)
    if chaud:
        f.halo(.02 * t, -.05 * t, .34 * t, (255, 190, 100), .7)
    return f.fin()


def lieu_titan_furrow(R):
    """Le Sillon : la Ronde des Titans autour de la Fracture. Anneau, arrêts et empreintes viennent de ronde.json."""
    k = 474 / RONDE["map"]["size_m"]
    ca, U, V = feuille("titan_furrow", k)
    S, N, rng = ca.S, ca.N, ca.rng
    sys.path.insert(0, str(R["export"]))
    from tools.world.ronde import Ronde, curve
    ronde = Ronde.load(Path(R["export"]) / "design/data/world/ronde.json")
    th = np.arctan2(V - 256, U - 256) % (2 * math.pi)
    rayon = np.hypot(U - 256, V - 256) / k
    a = np.linspace(0, 2 * math.pi, 721)
    tab = {q: np.array([curve(RONDE["ring"][q], x)[0] for x in a], np.float32) for q in ("radius_m", "half_gap_m", "ground_m")}
    lire = lambda q: np.interp(th, a, tab[q]).astype(np.float32)
    rm, gap, alt = lire("radius_m"), lire("half_gap_m"), lire("ground_m")
    n1, n2 = bruit(rng, (N, N), 60 * S, 4), bruit(rng, (N, N), 20 * S, 3)
    piste = np.abs(rayon - rm) - gap                                        # mètres hors des deux ornières
    # Les terres : hautes au nord, noyées au sud et à l'est ; la mer de la Fracture au milieu.
    dehors = seuil(rayon - rm, -1500, 900)
    H = alt * 5.0 + n1 * 150 + n2 * 46 - 70
    H = mel(H, -150 + n1 * 60, seuil(-(rayon - rm), 700, 2300))
    H = np.maximum(H, (alt * 5 + 22) * seuil(-piste, -900, -200) + -400 * seuil(piste, 200, 900))
    H += 210 * seuil(-np.abs(rayon - rm - np.sign(rayon - rm) * 1150), -700, -60) * seuil(alt, 26, 50) * (1 + n2 * .5)
    # Oréa, arrêtée : son vrai relief, réduit.
    m = R["monde"]
    ox, oy = RONDE["map"]["orea_at_m"]
    g = 1 / (ca.K * 2)
    src = Image.fromarray(m.h)
    orea = np.asarray(src.transform((N, N), Image.Transform.AFFINE, (g, 0, (ca.x0 - ox + 2016) / 2 + .5, 0, g, (ca.y0 - oy + 2016) / 2 + .5), Image.Resampling.BILINEAR, fillcolor=-50))
    orea = flou(orea, .8 * S)
    ile = seuil(orea, -1, 3)
    H = np.where(orea > -2, np.maximum(orea * 1.6, H * (1 - ile)), H)
    eau = seuil(-H + n2 * 10, -7, 7) * (1 - ile)
    bord = np.minimum(np.minimum(U - 19, 493 - U), np.minimum(V, 512 - V)) + n1 * 14
    dedans = seuil(bord, 2, 16)
    coul = mel(np.array([.72, .66, .46], np.float32), np.array([.60, .64, .44], np.float32), seuil(n1, -.4, .5)[..., None])
    coul = mel(coul, np.array([.66, .60, .52], np.float32), seuil(alt + n2 * 9, 24, 48)[..., None])
    coul = mel(coul, np.array([.60, .47, .35], np.float32), seuil(-piste, -260, 40)[..., None] * .85)
    coul = mel(coul, np.array([.60, .62, .40], np.float32), ile[..., None])
    peindre_fond(ca, {"H": H, "coul": coul, "eau": eau, "dedans": dedans, "pente_ref": .34, "mer_partout": 1})
    vagues(ca, .8)
    # La Fracture : la fente au centre de la Ronde.
    v = Ville(ca, "lauze", 13)
    axe = 256 + 5 * np.sin(V / 11) + 3 * np.sin(V / 4.7)
    l = np.abs(U - axe) / (1 + 2.6 * np.clip(1 - np.abs(V - 256) / 46, 0, 1))
    env = seuil(-np.abs(V - 256), -52, -34)
    lavis(ca.img, np.array([.22, .22, .42], np.float32), np.exp(-(np.hypot(U - 256, (V - 256) * .7) / 30) ** 2) * .9)
    brume(ca, (.50, .92, .84), np.exp(-(np.abs(U - axe) / 11) ** 2) * env * .55)
    brume(ca, (.95, 1.0, .94), np.exp(-(l / .9) ** 2) * env)
    interdire(ca, 256 * S, 256 * S, 58 * S)
    v.note("fracture", "La Fracture", "repere", 256, 256)
    # Deux ornières et les empreintes devenues lacs.
    dessin = Image.new("L", (N, N), 0)
    lacs = Image.new("L", (N, N), 0)
    d1, d2 = ImageDraw.Draw(dessin), ImageDraw.Draw(lacs)
    for w in ronde.walkers:
        P = []
        n = 240
        for i in range(n + 1):
            p, z, sens = w.lane.at(w.lane.length * i / n)
            P.append((p.real, p.imag))
        d1.line([ca.px(*q) for q in P], fill=255, width=int(2.0 * S), joint="curve")
    for w in ronde.walkers:
        pas = w.lane.length / 96
        for t in w.data["tracks"]:
            for i in range(96):
                p, z, sens = w.lane.at((i + t["offset"]) * pas)
                q = p + sens * 1j * (t["lateral_m"] * 1.25)
                x, y = ca.px(q.real, q.imag)
                r = 1.5 * S
                an = math.atan2(sens.imag, sens.real)
                pol = [(x + 1.35 * r * math.cos(u) * math.cos(an) - r * math.sin(u) * math.sin(an), y + 1.35 * r * math.cos(u) * math.sin(an) + r * math.sin(u) * math.cos(an)) for u in np.linspace(0, 6.2, 12)]
                d2.polygon(pol, fill=255)
    o = np.asarray(dessin, np.float32) / 255
    lavis(ca.img, np.array([.52, .40, .30], np.float32), flou(o, 2.2 * S) * 1.3 * dedans)
    e = seuil(flou(np.asarray(lacs, np.float32) / 255, .4 * S), .3, .7) * (1 - eau * .6)
    bordl = seuil(flou(np.asarray(lacs, np.float32) / 255, 1.0 * S), .12, .4)
    poser_encre(ca, bordl * .75 * (1 - eau * .5))
    ca.img += (np.array([.34, .58, .60], np.float32) - ca.img) * e[..., None]
    ca.bloc.line([ca.px(*q) for q in P], fill=255, width=1)
    ca.masque.paste(255, mask=Image.fromarray(((piste < 120) * 255).astype(np.uint8)))
    for i, s_ in enumerate(ronde.stops):
        lane = None if s_.crossing else next(w.lane for w in ronde.walkers if (w.data["lane"] == "inner") == (i >= 8))
        if s_.crossing:
            q = curve(RONDE["ring"]["radius_m"], s_.angle)[0] * complex(math.cos(s_.angle), math.sin(s_.angle))
        else:
            q = lane.at(lane.abscissa(s_.angle))[0]
        x, y = (c_ / S for c_ in ca.px(q.real, q.imag))
        if s_.crossing:
            v.pose("station", lambda r: tour(r, 19 * S, "ostrelle", 2, True), x, y + 6, 13, 3)
        else:
            v.pose("halte", lambda r: tente(r, 14 * S), x, y + 3, 9, 3)
        v.note(s_.id, s_.name, "croisement" if s_.crossing else "halte", x, y)
    b = RONDE["ferries"]["quay_m"]
    x, y = (c_ / S for c_ in ca.px(ox + b[0], oy + b[1]))
    v.note("orea", "Oréa", "titan", *(c_ / S for c_ in ca.px(ox, oy)), vers="orea_quay")
    v.note("embarcadere", "Embarcadère d’Oréa", "quai", x, y)
    # Cols, bois, voiles.
    semis = Semis(20 * S)
    for _ in range(3000):
        x, y = rng.uniform(0, N, 2)
        i, j = int(y), int(x)
        if alt[i, j] > 26 and eau[i, j] < .02 and libre(ca, x, y) and piste[i, j] > 260 and dedans[i, j] > .5 and semis.libre(x, y, 25 * S):
            semis.ajoute(x, y, 0)
            t = rng.uniform(28, 42) * S
            objet(ca, tampon(("corne", int(t / 12)), lambda r: mont(r, t, t * .9, (164, 152, 138), t > 34 * S), 5), x, y + t * .3)
            interdire(ca, x, y, t * .36)
    bosquet(ca, ["sapin", "sapin", "vert", "shell_pine"], 5000, 9.5, 12, lambda i, j: eau[i, j] < .02 and ile[i, j] < .02 and dedans[i, j] > .5 and piste[i, j] > 170 and alt[i, j] > 5 and n2[i, j] > -.1)
    bosquet(ca, ["sage_willow", "vert"], 1500, 13, 11, lambda i, j: eau[i, j] < .02 and ile[i, j] < .02 and dedans[i, j] > .5 and piste[i, j] > 170 and alt[i, j] <= 5)
    voiles(ca, 5, 19 * S, 30)
    poser_objets(ca)
    return ca, v.lieux


INVENTES = {
    "ostrelle": lieu_ostrelle, "vesperine": lieu_vesperine, "cindre": lieu_cindre, "aumelin": lieu_aumelin, "lauze_valley": lieu_lauze,
    "silent_city": lieu_silent_city, "halmyre": lieu_halmyre, "breach": lieu_breach, "oath_registry": lieu_oath_registry,
    "cindre_wound": lieu_cindre_wound, "cindre_forges": lieu_cindre_forges, "titan_furrow": lieu_titan_furrow,
}


def planche(chemin):
    """Tous les tampons côte à côte, pour l'œil."""
    rng = np.random.default_rng(3)
    F = {"dome": ((92, 118, 62), (134, 158, 84), (176, 192, 112)), "flag": ((56, 84, 72), (76, 108, 86), (116, 146, 112)), "ronce": ((110, 40, 52), (148, 58, 62), (176, 84, 72))}
    V, R = F["dome"], ((130, 34, 44), (184, 56, 54), (226, 104, 78))
    t = 72
    lignes = [
        [arbre(rng, "dome", V, t), arbre(rng, "dome", R, t), arbre(rng, "fan", V, t), arbre(rng, "umbrella", ((150, 100, 32), (200, 150, 54), (232, 194, 92)), t), arbre(rng, "weep", ((112, 134, 98), (150, 172, 128), (188, 202, 156)), t), arbre(rng, "flag", F["flag"], t), arbre(rng, "sapin", F["flag"], t), arbre(rng, "mort", V, t), arbre(rng, "corail", ((160, 92, 80), (200, 140, 122), (232, 184, 162)), t), arbre(rng, "column", ((196, 178, 142), (226, 214, 184), (246, 238, 214)), t), arbre(rng, "ronce", F["ronce"], t), arbre(rng, "cierge", ((116, 148, 196), (150, 180, 224), (206, 224, 250)), t)],
        [mont(rng, 150, 130, (168, 158, 142)), mont(rng, 190, 160, (150, 148, 152), True), mont(rng, 120, 90, (120, 96, 88)), mont(rng, 150, 110, (176, 160, 130)), rocher(rng, 60), ecaille(rng, 100), ancre(rng, 120), fontaine(rng, 70), echelle(rng, 70)],
        [maison(rng, 66, s, 1 + i % 2, i % 3 == 0) for i, s in enumerate(STYLES)],
        [tour(rng, 60, "orea"), tour(rng, 60, "ostrelle", 3, True), cheminee(rng, 100), phare(rng, 130), observatoire(rng, 130), voilier(rng, 90), lanterne(rng, 40), enclos(rng, 110, 3), enclos(rng, 110, 0, True), troupeau(rng, 34)],
        [ruine(rng, g, 84) for g in ("relay", "court", "beacon", "shrine", "archive", "hall", "forge", "aqueduct", "bastion", "dome")],
        [arche_soeur(rng, 90), porte_donjon(rng, 90), porte_donjon(rng, 90, (120, 230, 210)), seuil_pvp(rng, 90), tente(rng, 80)],
    ]
    W, H = 1500, 1330
    img = np.ones((H, W, 3), np.float32) * np.array([.70, .69, .50], np.float32)
    y = 0
    for l in lignes:
        haut = max(s[0].shape[0] for s in l)
        x = 10
        y += haut + 8
        for a, ox, oy in l:
            h, w = a.shape[:2]
            if x + w > W:
                break
            z = img[y - h:y, x:x + w]
            z += (a[..., :3] - z) * a[..., 3:]
            x += w + 6
    Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save(chemin)


# ---------------------------------------------------------------- sortie

DONJONS = {"orea_underways": "dg_underways", "halmyre_gate": "dg_halmyre_gate"}
RISQUES = {"safe": "Lieu sûr", "frontier_pve": "Terres sauvages", "opt_in_pvp": "Combat entre joueurs consenti", "arena": "Arène"}
TYPES = {
    "bourg": "Bourg", "bivouac": "Bivouac", "repere": "Repère", "lieu_dit": "Lieu-dit", "arene": "Arène", "donjon": "Donjon", "ruine": "Ruine",
    "portail": "Arche-sœur", "seuil_pvp": "Seuil de la Lisière", "terrain_maison": "Terrain de maison", "terrain_guilde": "Terrain de guilde", "enclos": "Enclos",
    "quai": "Quai", "titan": "Titan", "croisement": "Croisement de la Ronde", "halte": "Halte de la Ronde", "entree": "Entrée", "point_de_reprise": "Halte de donjon",
    "rencontre": "Rencontre", "gardien": "Gardien", "lieu": "Salle",
}
NOTES = {
    "ville": "Plan inventé d'après la description de la zone. Vrais, tirés de ronde.json : la largeur du Titan, le ponton et le mouillage des passeurs.",
    "sillon": "Paysage inventé. Vrais, tirés de ronde.json : l'anneau, les ornières, les empreintes, les haltes, les croisements et la place d'Oréa.",
    "seul": "Plan entièrement inventé d'après la description de la zone et le récit ; ses distances ne valent que pour cette image.",
    "donjon": "Plan du générateur. Les salles secrètes ne sont ni peintes ni citées.",
}


def simplifier(P, e):
    """Douglas-Peucker sur une ligne ouverte."""
    garde, pile = {0, len(P) - 1}, [(0, len(P) - 1)]
    while pile:
        a, b = pile.pop()
        if b - a < 2:
            continue
        u = P[b] - P[a]
        q = P[a + 1:b] - P[a]
        n = math.hypot(*u)
        d = np.abs(u[0] * q[:, 1] - u[1] * q[:, 0]) / n if n > 1e-9 else np.hypot(*q.T)
        i = int(d.argmax())
        if d[i] > e:
            garde.add(a + 1 + i)
            pile += [(a, a + 1 + i), (a + 1 + i, b)]
    return P[sorted(garde)]


def contours(g, pas=8.0, org=-2020.0, mini=6, e=7.0):
    """Tours extérieurs d'un masque, en mètres du monde. `org` est le coin de la première case."""
    n, m = g.shape
    G = np.pad(g.astype(bool), 1)
    suite = {}
    for j, i in zip(*np.nonzero(G)):
        for (dj, di), a, b in (((-1, 0), (i, j), (i + 1, j)), ((0, 1), (i + 1, j), (i + 1, j + 1)), ((1, 0), (i + 1, j + 1), (i, j + 1)), ((0, -1), (i, j + 1), (i, j))):
            if not G[j + dj, i + di]:
                suite.setdefault(a, []).append(b)
    out = []
    while suite:
        a = next(iter(suite))
        tour_ = [a]
        while a in suite:
            b = suite[a].pop()
            if not suite[a]:
                del suite[a]
            tour_.append(b)
            a = b
            if a == tour_[0]:
                break
        P = np.array(tour_, float)
        aire = .5 * float(np.sum(P[:-1, 0] * P[1:, 1] - P[1:, 0] * P[:-1, 1]))
        if aire >= mini:                                                   # les trous tournent dans l'autre sens
            Q = P[:-1]
            Q = (Q + np.roll(Q, 1, 0) + np.roll(Q, -1, 0)) / 3              # efface les marches d'escalier
            Q = np.vstack([Q, Q[:1]])
            mi = len(Q) // 2
            Q = np.vstack([simplifier(Q[:mi + 1], e / pas), simplifier(Q[mi:], e / pas)[1:]])[:-1]
            out.append((aire, (Q - 1) * pas + org))
    return [q for _, q in sorted(out, key=lambda v: -v[0])]


def en_px(ca, P):
    return [[round(float(x - ca.x0) * ca.k, 1), round(float(y - ca.y0) * ca.k, 1)] for x, y in P]


def fiche(m, ca, z, lieux, releve, repere, note=None):
    a, b, c, d = ca.utile
    f = {
        "fichier": f"T_UI_Carte_{ca.id}.png", "nom": z["name"] if z else "Oréa", "releve": releve, "taille": [ca.W, ca.W], "utile": list(ca.utile),
        "repere": repere, "transformation": ca.affine(),
        "echelle": {"m_par_px": round(1 / ca.k, 4), "largeur_utile_m": round((c - a) / ca.k, 1), "hauteur_utile_m": round((d - b) / ca.k, 1)},
    }
    if z:
        f["risque"] = {"code": z["risk"], "nom": RISQUES[z["risk"]], "avertir_a_l_entree": bool(z.get("entry_warning")), "consentement": bool(z.get("pvp_consent"))}
        f["niveaux"] = [z["min_level"], z["max_level"]]
        f["description"] = z["description"]
        if z["id"] in m.index:
            f["contours_px"] = [en_px(ca, P) for P in contours(m.zone == m.index[z["id"]])]
    if note:
        f["note"] = note
    f["lieux"] = lieux
    return f


def peindre(ident, m, zones, R, recits):
    """Peint une carte et rend (feuille, fiche)."""
    CACHE.clear()                                                          # chaque carte se refait seule, au pixel près
    tampon.rng = np.random.default_rng(hash_stable(ident))
    monde = {"nom": "monde", "unite": "m", "origine": "centre d'Oréa", "axes": "x vers l'est, y vers le sud"}
    if ident == "monde":
        ca, lieux = carte_monde(m)
        f = fiche(m, ca, None, lieux, True, monde)
        f["zones"] = []
        for q, i in m.index.items():
            g = m.zone == i
            ys, xs = np.nonzero(g)
            z = zones[q]
            f["zones"].append({"id": q, "nom": z["name"], "risque": z["risk"], "niveaux": [z["min_level"], z["max_level"]],
                               "centre_px": en_px(ca, [(np.median(xs) * 8 - 2016, np.median(ys) * 8 - 2016)])[0], "contours_px": [en_px(ca, P) for P in contours(g)]})
        return ca, f
    z = zones[ident]
    if ident in m.index:
        ca, lieux = carte_zone(m, ident)
        return ca, fiche(m, ca, z, lieux, True, monde)
    if ident in DONJONS:
        ca, lieux = carte_donjon(m, ident, DONJONS[ident], recits)
        return ca, fiche(m, ca, z, lieux, True, {"nom": "donjon:" + DONJONS[ident], "unite": "m", "origine": "coin nord-ouest de la grille du donjon", "axes": "x vers l'est, y vers le sud"}, NOTES["donjon"])
    ca, lieux = INVENTES[ident](R)
    if ident == "titan_furrow":
        rep = {"nom": "ronde", "unite": "m", "origine": "la Fracture, centre de la Ronde", "axes": "x vers l'est, y vers le sud", "orea_a_m": RONDE["map"]["orea_at_m"]}
        return ca, fiche(m, ca, z, lieux, False, rep, NOTES["sillon"])
    ville = any(w["zone"] == ident for w in RONDE["walkers"])
    rep = {"nom": "titan:" + ident if ville else "local", "unite": "m", "origine": "centre de la ville, sur le dos du Titan" if ville else "centre de l'image", "axes": "x vers la tête du Titan, y vers son flanc droit" if ville else "x vers la droite, y vers le bas"}
    return ca, fiche(m, ca, z, lieux, False, rep, NOTES["ville" if ville else "seul"])


def main():
    a = argparse.ArgumentParser(description="Cartes peintes des lieux d'AELYRA.")
    a.add_argument("--monde", default=os.environ.get("AELYRA_MONDE"), help="copie du dépôt qui contient le générateur de monde")
    a.add_argument("--travail", help="dossier de travail : générateur compilé, relief, planche")
    a.add_argument("--sortie", help="dossier des images et de cartes.json")
    a.add_argument("--seul", default="", help="zones à refaire, séparées par des virgules (et « monde »)")
    a.add_argument("--tampons", help="dessine seulement la planche des tampons")
    o = a.parse_args()
    if o.tampons:
        return planche(o.tampons)
    if not (o.monde and o.travail and o.sortie):
        a.error("--monde, --travail et --sortie sont nécessaires")
    export, travail, sortie = Path(o.monde).resolve(), Path(o.travail).resolve(), Path(o.sortie).resolve()
    table = export / "design/data/world/ronde.json"
    if not table.exists():
        sys.exit("ronde.json manque dans --monde : prendre la branche au commit 666c86e ou plus récent")
    RONDE.update(json.loads(table.read_text("utf-8")))
    zones = {z["id"]: z for z in json.loads((RACINE / "design/data/zones.json").read_text("utf-8"))["records"]}
    donjons = json.loads((RACINE / "design/data/dungeons.json").read_text("utf-8"))["records"]
    recits = {"rencontres": {e["id"]: e["name"] for d in donjons for e in d["encounters"]}}
    tout = [z for z in zones if z != "orea_quay"] + ["monde"]
    voulu = o.seul.split(",") if o.seul else tout
    inconnu = [z for z in voulu if z not in tout]
    if inconnu:
        sys.exit("zones inconnues : " + ", ".join(inconnu))
    m = Monde(export, travail)
    R = {"export": export, "monde": m}
    sortie.mkdir(parents=True, exist_ok=True)
    index = sortie / "cartes.json"
    cartes = json.loads(index.read_text("utf-8"))["cartes"] if o.seul and index.exists() else {}
    for z in voulu:
        ca, f = peindre(z, m, zones, R, recits)
        finir(ca, sortie / f["fichier"])
        cartes[z] = f
        print(f"{z} : {len(f['lieux'])} lieux, {f['echelle']['m_par_px']} m par pixel", flush=True)
    doc = {
        "schema_version": 1,
        "provenance": "Création originale, procédurale, sans ressource tierce : tools/interface/art/cartes_zones.py",
        "monde": {"graine": m.w["seed"], "empreinte": m.w["fingerprint"], "taille_m": m.w["size_m"]},
        "lecture": "px = matrice x [x_m, y_m, 1], en pixels depuis le coin haut gauche de l'image. `m` est dans le repère de la carte, `px` dans l'image. Un lieu dont `zone` n'est pas celle de la carte est peint en sépia, hors zone. `invente` marque un nom ou une place créés pour la carte.",
        "types": TYPES, "risques": RISQUES, "cartes": {z: cartes[z] for z in tout if z in cartes},
    }
    index.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    main()
