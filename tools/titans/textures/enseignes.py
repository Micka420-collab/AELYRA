"""L'atlas des enseignes : seize dessins au trait, inventés pour AELYRA. Laque indigo, or, ivoire, bord de laiton.

Chaque case se peint à quatre fois sa taille, en aplats numérotés : le dernier posé couvre les autres. On en tire ensuite la
couleur, le métal, la rugosité et un relief biseauté (l'or est en légère saillie, comme une feuille posée sur un trait de pâte).
Repère d'une case : x de -1 à 1 vers la droite, y de -1 à 1 vers le HAUT. Le bord visible s'arrête à 0,97.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from scipy import ndimage

from ..commun.kit import ENSEIGNES
from .socle import F, Toile, lin, lisse, livrer, mele

POLICES = Path("/mnt/project-files/unreal-claude/interface/polices")
CINZEL, GRAS, MOYEN, ITALIQUE = "Cinzel-SemiBold.ttf", "Alegreya-Bold.ttf", "Alegreya-Medium.ttf", "Alegreya-Italic.ttf"
COTE, SUR = 512, 4

# numéro : (couleur, métal, rugosité, saillie en mm, groupe de relief)
LAQUE, OR, IVOIRE, OR_SOMBRE, OR_CLAIR, LAITON, LAQUE_CLAIRE, EMAIL, ARDOISE, JADE, BRAISE, VIOLET, ROSE, INDIGO, NACRE, CIRE, ENCRE, CUIR, LUEUR, BLEU = range(20)
ENCRES = {
    LAQUE: ("#1E2A44", 0.0, 0.34, 0.0, 0), LAQUE_CLAIRE: ("#2B3C60", 0.0, 0.36, 0.0, 0), BLEU: ("#2C5470", 0.0, 0.40, 0.0, 0),
    OR: ("#DDAE55", 1.0, 0.30, 1.1, 1), OR_SOMBRE: ("#A87432", 1.0, 0.36, 1.1, 1), OR_CLAIR: ("#F0CF8A", 1.0, 0.26, 1.1, 1), LAITON: ("#B98A3E", 1.0, 0.36, 2.6, 2),
    IVOIRE: ("#EFE4CB", 0.0, 0.46, 0.5, 3), EMAIL: ("#ECE3CE", 0.0, 0.18, 0.0, 0), ARDOISE: ("#23272F", 0.0, 0.74, 0.0, 0), ENCRE: ("#1B2338", 0.0, 0.40, 0.0, 0),
    JADE: ("#48B79A", 0.0, 0.24, 0.7, 4), BRAISE: ("#B9502C", 0.0, 0.34, 0.3, 5), VIOLET: ("#5F4688", 0.0, 0.34, 0.3, 5), ROSE: ("#C67C8C", 0.0, 0.34, 0.3, 5), INDIGO: ("#3C4B80", 0.0, 0.34, 0.3, 5),
    NACRE: ("#A9C7C6", 0.0, 0.28, 0.4, 3), CIRE: ("#8E2F2A", 0.0, 0.42, 0.9, 6), CUIR: ("#7A4527", 0.0, 0.58, 0.6, 7), LUEUR: ("#FFD58C", 0.0, 0.34, 0.6, 3),
}


def courbe(p, n=60, fermee=False):
    """Courbe souple qui passe par tous les points (Catmull-Rom), ouverte ou fermée. `n` : nombre de points rendus."""
    p = np.asarray(p, float)
    if fermee:
        a, b, c, d = np.roll(p, 1, 0), p, np.roll(p, -1, 0), np.roll(p, -2, 0)
    else:
        q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
        a, b, c, d = q[:-3], q[1:-2], q[2:-1], q[3:]
    m = max(3, math.ceil(n / len(b)))
    t = np.linspace(0, 1, m, endpoint=False)[:, None, None]
    r = (0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)).transpose(1, 0, 2).reshape(-1, 2)
    return r if fermee else np.vstack([r, p[-1:]])


def reglee(p, n):
    """La même ligne, avec n points à pas égaux."""
    p = np.asarray(p, float)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    u = np.linspace(0, s[-1], n)
    return np.stack([np.interp(u, s, p[:, 0]), np.interp(u, s, p[:, 1])], 1)


class Case:
    def __init__(self, fond=LAQUE):
        from PIL import Image, ImageDraw
        self.S = COTE * SUR
        self.im = Image.new("L", (self.S, self.S), fond)
        self.d = ImageDraw.Draw(self.im)

    # ---- gestes
    def _p(self, pts):
        p = np.asarray(pts, float).reshape(-1, 2)
        return [((x + 1) / 2 * self.S, (1 - y) / 2 * self.S) for x, y in p]

    def aire(self, pts, encre, doux=0):
        """Une surface pleine. `doux` : nombre de points de la courbe fermée qui passe par les sommets."""
        self.d.polygon(self._p(courbe(pts, doux, True) if doux else pts), fill=encre)

    def rogner(self, pts, encre=LAQUE):
        """Repeint tout ce qui dépasse d'un contour."""
        from PIL import Image, ImageDraw
        m = Image.new("L", self.im.size, 255)
        ImageDraw.Draw(m).polygon(self._p(pts), fill=0)
        self.im.paste(encre, (0, 0), m)

    def trait(self, pts, largeur, encre, doux=0, bouts=True):
        """Un trait de pinceau. `largeur` : nombre, ou liste répartie le long du trait. `doux` : points de la courbe."""
        p = np.asarray(pts, float)
        if doux:
            p = courbe(p, doux)
        la = np.atleast_1d(np.asarray(largeur, float))
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        w = np.interp(s / max(s[-1], 1e-9), np.linspace(0, 1, len(la)), la) / 2 if len(la) > 1 else np.full(len(p), la[0] / 2)
        for a, b, wa, wb in zip(p[:-1], p[1:], w[:-1], w[1:]):
            u = b - a
            l = math.hypot(*u)
            if l < 1e-9:
                continue
            n = np.array([-u[1], u[0]]) / l
            self.d.polygon(self._p([a + n * wa, b + n * wb, b - n * wb, a - n * wa]), fill=encre)
        for k, (a, wa) in enumerate(zip(p, w)):
            if bouts or 0 < k < len(p) - 1:
                self.disque(a, wa, encre)

    def ferme(self, pts, largeur, encre, doux=0):
        p = courbe(pts, doux, True) if doux else np.asarray(pts, float)
        self.trait(np.vstack([p, p[:1]]), largeur, encre)

    def disque(self, c, r, encre, ry=None):
        (x, y), r, ry = self._p([c])[0], r / 2 * self.S, (r if ry is None else ry) / 2 * self.S
        if r > 0.2:
            self.d.ellipse((x - r, y - ry, x + r, y + ry), fill=encre)

    def anneau(self, c, r, largeur, encre, a0=0.0, a1=360.0):
        n = max(8, int(abs(a1 - a0) / 1.5))
        t = np.radians(np.linspace(a0, a1, n + 1))
        r0, r1 = r - largeur / 2, r + largeur / 2
        e = np.stack([np.cos(t), np.sin(t)], 1)
        self.d.polygon(self._p(np.vstack([np.asarray(c) + e * r1, np.asarray(c) + e[::-1] * r0])), fill=encre)

    def texte(self, s, c, h, encre, police=CINZEL, angle=0.0, espace=0.0, ancre="m"):
        """`h` : hauteur d'une capitale. `ancre` : 'm' centré, 'l' à gauche, 'r' à droite. Rend la largeur."""
        from PIL import Image, ImageDraw, ImageFont
        f = ImageFont.truetype(str(POLICES / police), 400)
        cap = f.getbbox("H", anchor="ls")
        f = ImageFont.truetype(str(POLICES / police), max(8, round(400 * h / 2 * self.S / (cap[3] - cap[1]))))
        esp = espace * self.S / 2
        l = sum(f.getlength(q) for q in s) + esp * (len(s) - 1) if espace else f.getlength(s)
        H = h / 2 * self.S
        m = int(H)
        im = Image.new("L", (int(l) + 2 * m, int(H) + 2 * m), 0)
        d = ImageDraw.Draw(im)
        if espace:
            x = m
            for q in s:
                d.text((x, m + H), q, fill=255, font=f, anchor="ls")
                x += f.getlength(q) + esp
        else:
            d.text((m, m + H), s, fill=255, font=f, anchor="ls")
        if angle:
            im = im.rotate(angle, expand=True, resample=Image.BICUBIC)
        x, y = self._p([c])[0]
        x += {"m": 0, "l": l / 2, "r": -l / 2}[ancre]
        self.im.paste(encre, (round(x - im.width / 2), round(y - im.height / 2)), im.point(lambda v: 255 if v > 127 else 0))
        return l * 2 / self.S

    def texte_arc(self, s, c, r, milieu, h, encre, police=CINZEL, espace=0.0, dedans=False):
        """Un mot posé sur un cercle ; `milieu` : son angle en degrés. `dedans` : lu depuis le bas."""
        from PIL import ImageFont
        f = ImageFont.truetype(str(POLICES / police), 400)
        cap = f.getbbox("H", anchor="ls")
        k = h / (cap[3] - cap[1])
        larg = [f.getlength(q) * k + espace for q in s]
        a = np.cumsum([0] + larg)
        pos_ = (a[:-1] + np.array(larg) / 2 - a[-1] / 2) / r
        for q, t in zip(s, pos_):
            an = math.radians(milieu) + (t if dedans else -t)
            p = np.asarray(c) + r * np.array([math.cos(an), math.sin(an)])
            self.texte(q, p, h, encre, police, angle=math.degrees(an) + (90 if dedans else -90))

    def masques(self):
        """Part de chaque encre dans chaque pixel final."""
        a = np.asarray(self.im)
        return {k: (a == k).reshape(COTE, SUR, COTE, SUR).mean((1, 3)).astype(F) for k in np.unique(a)}


# ------------------------------------------------------------------------------------------------ motifs communs
def polaire(r, a, c=(0, 0)):
    a = np.radians(a)
    return np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)], -1)


def etoile(k: Case, c, r, tour=0.0, court=0.60, creux=0.20, clair=OR, sombre=OR_SOMBRE):
    """L'étoile d'AELYRA : huit pointes inégales, chaque pointe à deux facettes."""
    for rang in (1, 0):                                         # les courtes d'abord, les longues par-dessus
        for i in range(4):
            a = 90 + tour + 90 * i + 45 * rang
            R = r * (court if rang else 1.0)
            b = r * creux
            tip, g, d = polaire(R, a, c), polaire(b, a + 45, c), polaire(b, a - 45, c)
            k.aire([c, g, tip], clair)
            k.aire([c, tip, d], sombre)


def volute(c, r0, r1, a0, tours, n=90):
    """Spirale qui se resserre, sens horaire si `tours` est positif."""
    t = np.linspace(0, 1, n)
    r = r0 * (r1 / r0) ** t
    return polaire(r, a0 - 360 * tours * t, c)


def houle(k: Case, c, e, encre=OR, corps=None, sens=1, flux=3, large=1.0, lignes=None, ecume=True, mer=True):
    """Une vague d'AELYRA : le dos monte, la lèvre s'enroule, et les filets d'eau vont tous mourir à sa pointe."""
    f = lambda p: np.asarray(p, float) * (e * sens, e) + np.asarray(c, float)
    u = np.linspace(0, 1, 70)
    th = np.radians(198 - 262 * u)
    R = 0.50 - 0.16 * u ** 1.3
    r = R - 0.21 * (1 - u) ** 0.85
    cercle = lambda q: np.stack([q * np.cos(th), q * np.sin(th)], 1)
    x0, x1 = (-1.75, 1.05) if mer else (-0.95, 0.62)
    dos = np.vstack([courbe([(x0, -0.62), (x0 * 0.72, -0.575), (-0.88, -0.44) if mer else (-0.66, -0.46), (-0.61, -0.26), cercle(R)[0]], 60)[:-1], cercle(R)])
    face = np.vstack([courbe([(x1, -0.62), (x1 * 0.55, -0.60), (0.12, -0.52), (-0.16, -0.37), (-0.27, -0.20), cercle(r)[0]], 60)[:-1], cercle(r)])
    dos, face = reglee(dos, 200), reglee(face, 200)
    if corps is not None:
        k.disque(f((0, 0)), 0.5 * e, LAQUE)
        k.aire(f(np.vstack([dos, face[::-1]])), corps)
    for q in range(flux):
        v = (q + 1) / (flux + 1)
        k.trait(f(dos * (1 - v) + face * v), np.array([0.006, 0.026, 0.034, 0.034, 0.028, 0.018, 0.005]) * e * large, encre if lignes is None else lignes)
    fin = cercle(R)[-1]
    boucle = volute((0, 0), np.hypot(*fin), 0.085, -64, 0.80, 60)
    k.trait(f(np.vstack([dos, boucle[1:]])), np.array([0.010, 0.050, 0.085, 0.100, 0.095, 0.080, 0.062, 0.045, 0.024]) * e * large, encre)
    k.trait(f(face), np.array([0.008, 0.040, 0.052, 0.050, 0.036, 0.020, 0.010]) * e * large, encre)
    if ecume:
        for a, d, q in ((72, 0.115, 0.024), (50, 0.150, 0.033), (30, 0.105, 0.022), (12, 0.165, 0.028), (-8, 0.115, 0.018), (92, 0.175, 0.016)):
            k.disque(f(polaire(0.47 + d, a)), q * e * 1.25, IVOIRE)


def postes(k: Case, c, e, n, encre, sens=1, large=1.0):
    """Une frise de vagues au trait : chaque boucle naît du pied de la précédente."""
    c = np.asarray(c, float)
    for i in range(n):
        x = 1.12 * (i - (n - 1) / 2)
        sp = volute((x, 0), 0.50, 0.10, 196, 1.45, 80)
        l = np.vstack([courbe([(x - 1.02, -0.50), (x - 0.80, -0.47), (x - 0.60, -0.33), sp[0]], 30)[:-1], sp])
        if i == n - 1:
            k.trait(c + courbe([(x + 0.02, -0.50), (x + 0.40, -0.47), (x + 0.80, -0.52)], 24) * (e * sens, e), np.array([0.10, 0.08, 0.02]) * e * large, encre)
        k.trait(c + l * (e * sens, e), np.array([0.03 if i == 0 else 0.10, 0.13, 0.15, 0.13, 0.11, 0.09, 0.05]) * e * large, encre)


def fond_vagues(k: Case, y=-0.62, encre=LAQUE_CLAIRE):
    """Des vagues ton sur ton gravées dans le bas de la laque."""
    for x, e, dy in ((-0.50, 0.30, 0.02), (0.06, 0.36, 0.0), (0.64, 0.30, 0.03)):
        houle(k, (x, y + dy + 0.10), e, encre, None, 1, 2, 0.9, ecume=False)


def interieur(e=0.815, r=0.155):
    """Le contour du filet : un carré aux angles rentrants."""
    pts = []
    for sx, sy, a0 in ((1, 1, 270), (-1, 1, 360), (-1, -1, 90), (1, -1, 180)):
        pts += list(polaire(r, np.linspace(a0, a0 - 90, 14), (sx * e, sy * e)))
    return np.array(pts)


def cadre(k: Case, filet=OR, fond=LAQUE):
    """Bord de laiton, filet d'or aux angles rentrants, losanges : la même main sur toutes les enseignes."""
    e, pts = 0.815, interieur()
    k.rogner(pts, fond)
    for a, b in (((-1.01, 0.895), (1.01, 1.01)), ((-1.01, -1.01), (1.01, -0.895)), ((-1.01, -1.01), (-0.895, 1.01)), ((0.895, -1.01), (1.01, 1.01))):
        k.aire([a, (b[0], a[1]), b, (a[0], b[1])], LAITON)
    for sx in (-1, 1):
        for sy in (-1, 1):
            k.aire([(sx * 0.90, sy * 0.90), (sx * 0.90, sy * 0.80), (sx * 0.80, sy * 0.90)], LAITON)
    k.ferme(pts, 0.016, filet)
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = np.array([sx * (e - 0.028), sy * (e - 0.028)])
            k.aire([c + (0, 0.040), c + (0.040, 0), c - (0, 0.040), c - (0.040, 0)], filet)
    for s in (-1, 1):
        for c in (np.array([s * e, 0.0]), np.array([0.0, s * e])):
            k.aire([c + (0, 0.030), c + (0.030, 0), c - (0, 0.030), c - (0.030, 0)], filet)


def plume(k: Case, a, b, larg, encre=IVOIRE, bord=OR, courbe=0.10):
    """Une plume de a (pointe) à b (bout), avec son axe d'or."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    u = b - a
    n = np.array([-u[1], u[0]])
    t = np.linspace(0, 1, 26)
    axe = a + np.outer(t, u) + np.outer(np.sin(t * math.pi) * courbe, n)
    w = larg * np.sin(np.clip(t * 1.03, 0, 1) ** 0.75 * math.pi) ** 0.75
    nn = n / np.linalg.norm(n)
    for m, e in ((0.012, bord), (0.0, encre)):
        k.aire(np.vstack([axe + np.outer(w + m, nn), (axe - np.outer(w * 0.8 + m, nn))[::-1]]), e)
    k.trait(axe, [0.012, 0.012, 0.004], bord)


# ------------------------------------------------------------------------------------------------ les seize cases
def cadran(ronde=False):
    k = Case(LAQUE)
    k.disque((0, 0), 1.0, EMAIL)
    if not ronde:
        k.anneau((0, 0), 0.905, 0.012, ENCRE)
        k.anneau((0, 0), 0.835, 0.012, ENCRE)
        for m in range(60):
            a = 90 - 6 * m
            if m % 5:
                k.trait([polaire(0.842, a), polaire(0.898, a)], 0.009, ENCRE)
            else:
                p = polaire(0.870, a)
                e, f = polaire(0.040, a), polaire(0.022, a + 90)
                k.aire([p + e, p + f, p - e, p - f], OR)
        for h, s in enumerate(("XII", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI")):
            a = 90 - 30 * h
            k.texte(s, polaire(0.690, a), 0.158, ENCRE, CINZEL, angle=a - 90)
        k.anneau((0, 0), 0.555, 0.010, ENCRE)
        k.anneau((0, 0), 0.535, 0.006, OR)
        for i in range(24):                                      # une houle fine court autour de l'étoile
            a = 15 * i
            t = np.linspace(0, 1, 14)
            k.trait(polaire(0.478 + 0.022 * np.sin(t * 2 * math.pi), a + 15 * t), 0.010, INDIGO)
        k.anneau((0, 0), 0.425, 0.008, ENCRE)
        k.disque((0, 0), 0.415, INDIGO)
        k.disque((0, 0), 0.400, ENCRE)
        etoile(k, (0, 0), 0.40, court=0.66)
        k.disque((0, 0), 0.050, OR_CLAIR)
    else:
        parts = ((90, INDIGO, "OSTRELLE"), (0, BRAISE, "CINDRE"), (270, VIOLET, "VESPERINE"), (180, ROSE, "AUMELIN"))
        k.anneau((0, 0), 0.930, 0.014, ENCRE)
        for a, e, nom in parts:
            k.anneau((0, 0), 0.765, 0.250, e, a - 45, a + 45)
            k.texte_arc(nom, (0, 0), 0.765, a, 0.098, IVOIRE, CINZEL, 0.018, dedans=a == 270)
        for r in (0.905, 0.625):
            k.anneau((0, 0), r, 0.022, OR)
        for a in (45, 135, 225, 315):
            k.trait([polaire(0.625, a), polaire(0.905, a)], 0.026, OR)
            p = polaire(0.765, a)
            e, f = polaire(0.060, a), polaire(0.044, a + 90)
            k.aire([p + e, p + f, p - e, p - f], OR_CLAIR)
        for m in range(96):                                      # quart d'heure par quart d'heure
            a = 90 - 3.75 * m
            k.trait([polaire(0.560 if m % 4 else 0.535, a), polaire(0.595, a)], 0.012 if m % 4 == 0 else 0.007, ENCRE)
        k.anneau((0, 0), 0.500, 0.008, ENCRE)
        for i, (a, e, _) in enumerate(parts):                    # quatre pas : chaque Titan a son empreinte
            for j in range(3):
                q = polaire(0.415, a + (j - 1) * 17)
                k.disque(q, 0.030 - 0.006 * abs(j - 1), e)
        k.disque((0, 0), 0.330, ENCRE)
        k.anneau((0, 0), 0.330, 0.012, OR)
        etoile(k, (0, 0), 0.315, court=0.66)
        k.disque((0, 0), 0.040, OR_CLAIR)
    return k


def case_etoile():
    k = Case()
    k.anneau((0, 0), 0.50, 0.022, OR)
    k.anneau((0, 0), 0.44, 0.008, OR)
    for i in range(32):
        k.disque(polaire(0.47, i * 11.25), 0.0085, OR_CLAIR)
    k.disque((0, 0), 0.43, LAQUE_CLAIRE)
    for i in range(8):
        a = 22.5 + 45 * i
        k.trait([polaire(0.17, a), polaire(0.39, a)], [0.004, 0.012, 0.004], OR)
        k.disque(polaire(0.565, a), 0.016, OR)
    etoile(k, (0, 0), 0.76, court=0.56, creux=0.17)
    k.disque((0, 0), 0.055, OR_CLAIR)
    cadre(k)
    return k


def case_vague():
    k = Case()
    etoile(k, (-0.50, 0.50), 0.17, creux=0.2)
    for a, q, r in ((38, 0.30, 0.010), (15, 0.36, 0.014), (-12, 0.31, 0.009), (62, 0.27, 0.008)):
        k.disque(polaire(q, a, (-0.50, 0.50)), r, IVOIRE)
    houle(k, (0.56, -0.13), 0.40, OR, BLEU, 1, 3, 1.05)
    houle(k, (-0.08, 0.10), 0.70, OR, BLEU, 1, 4, 1.0, lignes=IVOIRE)
    k.aire([(-0.90, -0.34), (0.90, -0.34), (0.90, -0.90), (-0.90, -0.90)], LAQUE)
    for y, p, e in ((-0.345, 0.4, OR), (-0.44, 1.7, IVOIRE), (-0.535, 2.9, OR), (-0.63, 4.2, IVOIRE), (-0.715, 5.3, OR)):
        x = np.linspace(-0.86, 0.86, 90)
        k.trait(np.stack([x, y + 0.020 * np.sin(x * 9 + p) + 0.006 * np.sin(x * 23 + p)], 1), np.array([0.010, 0.024, 0.014, 0.026, 0.012, 0.024, 0.010]), e)
    cadre(k)
    return k


def case_auberge():
    k = Case()
    fond_vagues(k)
    # Un quart de cadran, dans l'angle : l'heure du thé.
    c = (-0.80, 0.80)
    k.anneau(c, 0.62, 0.018, OR, 270, 360)
    k.anneau(c, 0.52, 0.010, OR, 270, 360)
    for i in range(1, 15):
        a = 270 + 6 * i
        k.trait([polaire(0.535, a, c), polaire(0.605, a, c)], 0.016 if i % 5 == 0 else 0.008, OR)
    k.trait([polaire(0.22, 318, c), polaire(0.49, 318, c)], [0.05, 0.022, 0.004], IVOIRE)
    # La théière : ventre rond, bec en col d'oiseau, anse de rotin par-dessus.
    o = np.array([-0.06, -0.06])
    corps = np.array([(-0.40, -0.20), (-0.35, 0.02), (-0.18, 0.13), (0.0, 0.155), (0.18, 0.13), (0.35, 0.02), (0.40, -0.20), (0.32, -0.39), (0.15, -0.48), (-0.15, -0.48), (-0.32, -0.39)])
    k.trait(o + [(-0.30, 0.05), (-0.345, 0.26), (-0.22, 0.47), (0.0, 0.545), (0.22, 0.47), (0.345, 0.26), (0.30, 0.05)], [0.034, 0.050, 0.058, 0.058, 0.058, 0.050, 0.034], OR, 90)
    for i in range(9):
        a = 40 + 12.5 * i
        k.trait([o + (0.305 * math.cos(math.radians(a)), 0.250 + 0.262 * math.sin(math.radians(a))), o + (0.355 * math.cos(math.radians(a + 6)), 0.250 + 0.325 * math.sin(math.radians(a + 6)))], 0.010, OR_SOMBRE)
    bec = np.vstack([courbe([(0.30, -0.33), (0.47, -0.27), (0.555, -0.08), (0.63, 0.10), (0.735, 0.155)], 40), courbe([(0.695, 0.215), (0.555, 0.165), (0.47, 0.06), (0.40, 0.00), (0.30, 0.01)], 40)])
    k.aire(o + bec, OR)
    k.aire(o + corps, OR, 160)
    k.aire(o + (corps + (0, 0.17)) * (0.905, 0.885) - (0, 0.17), IVOIRE, 160)
    k.trait(o + [(-0.335, 0.005), (-0.16, 0.052), (0.0, 0.062), (0.16, 0.052), (0.335, 0.005)], 0.016, OR, 40)
    postes(k, o + (0.0, -0.170), 0.170, 3, INDIGO)
    k.trait(o + [(-0.355, -0.290), (-0.16, -0.318), (0.0, -0.322), (0.16, -0.318), (0.355, -0.290)], 0.012, INDIGO, 40)
    k.trait(o + [(-0.17, 0.145), (0, 0.205), (0.17, 0.145)], [0.03, 0.06, 0.03], OR, 30)
    k.disque(o + (0, 0.262), 0.044, OR_CLAIR)
    k.trait(o + [(-0.20, -0.505), (0.20, -0.505)], 0.046, OR)
    # La vapeur s'enroule comme une vague.
    k.trait(np.vstack([courbe([(0.655, 0.20), (0.60, 0.30), (0.665, 0.42)], 30)[:-1], volute((0.545, 0.485), 0.135, 0.024, -28, -1.35, 60)]), [0.006, 0.030, 0.040, 0.034, 0.024, 0.012], IVOIRE)
    k.trait([(0.52, 0.17), (0.475, 0.245), (0.525, 0.31)], [0.004, 0.022, 0.004], IVOIRE, 30)
    cadre(k)
    return k


def ammonite(k: Case, c, R, tours=2.7, a0=-62):
    """La coquille-monnaie d'AELYRA : une ammonite à côtes, vue de face."""
    c = np.asarray(c, float)
    pas = 1 / 2.05                                                              # ce que perd le rayon à chaque tour
    ray = lambda q: R * pas ** q
    ou = lambda q, m=1.0: c + np.stack([ray(q) * m * np.cos(np.radians(a0 + 360 * q)), ray(q) * m * np.sin(np.radians(a0 + 360 * q))], -1)
    q = np.linspace(0, tours, 420)
    un = q <= 1
    k.aire(np.vstack([ou(q[un], 1.055), ou(np.array([1.0]), 1.0)]), OR)
    k.aire(ou(q[un]), IVOIRE)
    k.aire(np.vstack([ou(np.linspace(0, 0.055, 12), 1.0), ou(np.linspace(1.055, 1.0, 12), 1.0)]), OR_CLAIR)      # l'ouverture
    n = 24
    for i in range(int(tours * n)):
        b = 0.075 + i / n
        if b > tours - 0.15:
            break
        m = np.linspace(0.04, 0.96, 8)
        g = b - 0.030 * np.sin(m * math.pi)                                      # la côte se cintre vers l'avant
        r = ray(g + 1) + (ray(g) - ray(g + 1)) * m
        an = np.radians(a0 + 360 * g)
        k.trait(c + np.stack([r * np.cos(an), r * np.sin(an)], 1), np.array([0.010, 0.030, 0.040, 0.012]) * R * 1.3 * pas ** (b * 0.8), ENCRE if i % 2 else BLEU)
    k.trait(ou(q), np.array([0.062, 0.055, 0.046, 0.036, 0.026, 0.018]) * R, OR)
    k.disque(c, 0.035 * R, OR)


def case_banque():
    k = Case()
    c = (0, 0.13)
    k.disque(c, 0.575, OR)
    k.disque(c, 0.530, LAQUE)
    for i in range(48):
        k.disque(polaire(0.495, i * 7.5, c), 0.0125, OR_CLAIR)
    k.anneau(c, 0.460, 0.010, OR)
    ammonite(k, (0.015, 0.145), 0.395)
    houle(k, (0.36, -0.42), 0.34, OR, BLEU, 1, 2, 1.15, ecume=False)
    houle(k, (-0.24, -0.40), 0.40, OR, BLEU, 1, 3, 1.1, lignes=IVOIRE, ecume=False)
    for s in (-1, 1):
        etoile(k, (s * 0.62, 0.60), 0.10)
    cadre(k)
    return k


def case_courrier():
    k = Case()
    fond_vagues(k)
    for s in (-1, 1):
        for i, (an, lo) in enumerate(((62, 0.40), (45, 0.50), (28, 0.55), (11, 0.50), (-6, 0.40))):
            a = np.array([s * (0.25 + 0.012 * i), 0.10 - 0.055 * i])
            an = math.radians(an if s > 0 else 180 - an)
            b = a + lo * np.array([math.cos(an), math.sin(an)])
            plume(k, a, b, 0.060, IVOIRE, OR, 0.13 * s)
    p = np.array([(-0.40, 0.17), (0.40, 0.17), (0.40, -0.40), (-0.40, -0.40)])
    k.aire(p * (1.045, 1.0) + ((0, .02), (0, .02), (0, -.02), (0, -.02)), OR)
    k.aire(p, IVOIRE)
    k.trait([(-0.40, -0.40), (-0.06, -0.10)], 0.014, OR)
    k.trait([(0.40, -0.40), (0.06, -0.10)], 0.014, OR)
    k.trait([(-0.40, 0.165), (-0.03, -0.155), (0.03, -0.155), (0.40, 0.165)], 0.024, OR)
    k.disque((0, -0.125), 0.118, CIRE)
    k.anneau((0, -0.125), 0.092, 0.008, OR)
    etoile(k, (0, -0.125), 0.080, clair=OR_CLAIR, sombre=OR)
    cadre(k)
    return k


def case_guilde():
    k = Case()
    # Trois brins tressés en anneau : aucun ne tient sans les deux autres.
    n, tours, c = 1440, 6, np.array([0.0, 0.0])
    encres = (OR, IVOIRE, NACRE)
    filets = {OR: OR_SOMBRE, IVOIRE: OR, NACRE: BLEU}

    def brin(j, a, b):
        th = np.linspace(a, b, max(4, int(abs(b - a) / (2 * math.pi) * n)))
        ph = tours * th + 2 * math.pi * j / 3
        r = 0.500 + 0.112 * np.sin(ph)
        an = math.pi / 2 - th
        return c + np.stack([r * np.cos(an), r * np.sin(an)], 1)

    def passe(j, a, b, marge):
        p = brin(j, a, b)
        k.trait(p, 0.122, LAQUE, bouts=False)
        p = brin(j, a - marge, b + marge)
        k.trait(p, 0.084, encres[j], bouts=False)
        for d in (-0.024, 0.0, 0.024):                                          # les fils de chaque brin
            u = np.gradient(p, axis=0)
            nn = np.stack([-u[:, 1], u[:, 0]], 1) / np.hypot(*u.T)[:, None]
            k.trait(p + nn * d, 0.0085 if d else 0.012, filets[encres[j]], bouts=False)
    for j in range(3):
        passe(j, 0, 2 * math.pi, 0.0)
    for j in range(3):                                                           # puis chaque passage du dessus, sur ses voisins
        for m in range(2 * tours):
            deb = (math.pi * m - 2 * math.pi * j / 3) / tours
            passe(j, deb + 0.030, deb + math.pi / 2 / tours - 0.030, 0.030)
    k.anneau(c, 0.315, 0.010, OR)
    for i in range(24):
        k.disque(polaire(0.285, 15 * i, c), 0.0075, OR_CLAIR)
    etoile(k, c, 0.255, court=0.62)
    k.disque(c, 0.026, OR_CLAIR)
    cadre(k)
    return k


def case_logement():
    k = Case()
    fond_vagues(k)
    # L'anneau de la clé est une maison au toit relevé.
    toit = [(-0.50, 0.30), (-0.36, 0.34), (-0.18, 0.52), (0.0, 0.72), (0.18, 0.52), (0.36, 0.34), (0.50, 0.30), (0.40, 0.235), (0.0, 0.52), (-0.40, 0.235)]
    k.aire([(-0.31, 0.36), (0.31, 0.36), (0.31, -0.02), (0.20, -0.09), (-0.20, -0.09), (-0.31, -0.02)], OR)
    k.aire([(-0.245, 0.37), (0.0, 0.565), (0.245, 0.37), (0.245, 0.01), (0.17, -0.035), (-0.17, -0.035), (-0.245, 0.01)], LAQUE)
    k.aire(toit[:7] + [(0.40, 0.24), (0.20, 0.40), (0.0, 0.575), (-0.20, 0.40), (-0.40, 0.24)], OR)
    k.disque((0, 0.17), 0.155, LUEUR)
    k.anneau((0, 0.17), 0.155, 0.026, OR)
    k.trait([(-0.15, 0.17), (0.15, 0.17)], 0.018, OR)
    k.trait([(0, 0.02), (0, 0.32)], 0.018, OR)
    k.trait([(0, -0.08), (0, -0.66)], 0.070, OR)
    for y, r in ((-0.125, 0.075), (-0.185, 0.055), (-0.64, 0.050)):
        k.trait([(-r, y), (r, y)], 0.036, OR_CLAIR if y > -0.15 else OR)
    # Le panneton : des marches d'escalier et une vague.
    k.aire([(0.02, -0.34), (0.27, -0.34), (0.27, -0.42), (0.20, -0.42), (0.20, -0.47), (0.27, -0.47), (0.27, -0.60), (0.18, -0.60), (0.18, -0.54), (0.11, -0.54), (0.11, -0.60), (0.02, -0.60)], OR)
    etoile(k, (-0.55, -0.12), 0.11)
    etoile(k, (0.55, -0.12), 0.11)
    cadre(k)
    return k


def case_marche():
    k = Case()
    fond_vagues(k)
    k.trait([(0, -0.56), (0, 0.44)], [0.060, 0.040, 0.034, 0.050], OR)
    k.aire([(-0.24, -0.60), (0.24, -0.60), (0.15, -0.53), (0.05, -0.50), (-0.05, -0.50), (-0.15, -0.53)], OR)
    k.trait([(-0.30, -0.615), (0.30, -0.615)], 0.034, OR)
    gb, db = np.array([-0.52, 0.27]), np.array([0.52, 0.37])                    # le fléau penche un peu
    k.trait([gb, (-0.27, 0.40), (0, 0.38), (0.27, 0.46), db], [0.020, 0.040, 0.052, 0.040, 0.020], OR, 90)
    for q in (gb, db):
        k.disque(q, 0.030, OR_CLAIR)
        bas = q + (0, -0.42)
        for x in (-0.20, 0, 0.20):
            k.trait([q, bas + (x, 0)], 0.009, OR)
        t = np.linspace(180, 360, 30)
        k.aire(np.stack([bas[0] + 0.245 * np.cos(np.radians(t)), bas[1] + 0.125 * np.sin(np.radians(t))], 1), OR)
        k.trait([bas - (0.26, 0), bas + (0.26, 0)], 0.026, OR_CLAIR)
    g, d = gb + (0, -0.42), db + (0, -0.42)
    for x, m in ((-0.125, 2), (0.125, 3), (0.0, 5)):                             # trois piles de pièces
        for i in range(m):
            q = g + (x + 0.006 * (-1) ** i, 0.034 + 0.044 * i)
            k.trait([q - (0.048, 0), q + (0.048, 0)], 0.044, OR_SOMBRE)
            k.trait([q - (0.048, -0.004), q + (0.048, 0.004)], 0.032, OR_CLAIR if i % 2 else OR)
    k.aire(d + np.array([(-0.10, 0.02), (-0.135, 0.10), (-0.08, 0.19), (-0.045, 0.225), (0.045, 0.225), (0.08, 0.19), (0.135, 0.10), (0.10, 0.02)]), JADE, 60)   # un pot de thé
    k.trait([d + (-0.055, 0.232), d + (0.055, 0.232)], 0.024, OR)
    k.disque(d + (0, 0.262), 0.020, OR)
    postes(k, d + (0.004, 0.105), 0.068, 2, IVOIRE)
    etoile(k, (0, 0.55), 0.17)
    cadre(k)
    return k


def case_ecurie():
    k = Case()
    # La longe fait le tour, la selle est au milieu.
    t = np.linspace(118, -205, 150)
    r = 0.60 + 0.012 * np.sin(np.radians(t * 3))
    p = np.stack([r * np.cos(np.radians(t)), r * np.sin(np.radians(t)) * 0.98], 1)
    k.trait(p, 0.074, OR)
    for i in range(0, 148, 3):
        a, b = p[i], p[i + 2]
        u = (b - a) / np.linalg.norm(b - a)
        n = np.array([-u[1], u[0]])
        m = (a + b) / 2
        k.trait([m - n * 0.036 - u * 0.020, m + n * 0.036 + u * 0.020], 0.012, OR_SOMBRE)
    k.trait(np.vstack([p[-1:], [(-0.47, 0.42), (-0.36, 0.56)]]), 0.05, OR, 30)
    k.anneau((-0.325, 0.60), 0.052, 0.026, OR_CLAIR)
    k.trait([p[0], p[0] + (-0.06, 0.055)], [0.09, 0.05], OR_CLAIR)
    quartier = [(-0.27, 0.10), (-0.05, 0.05), (0.20, 0.08), (0.27, -0.04), (0.23, -0.27), (0.08, -0.38), (-0.10, -0.36), (-0.21, -0.20)]
    siege = [(-0.44, 0.33), (-0.38, 0.35), (-0.27, 0.24), (-0.05, 0.17), (0.14, 0.21), (0.25, 0.34), (0.30, 0.43), (0.37, 0.42), (0.385, 0.33), (0.33, 0.17), (0.28, 0.07), (0.05, 0.03), (-0.20, 0.05), (-0.36, 0.13)]
    k.trait([(0.015, -0.30), (0.015, -0.42)], 0.040, OR_SOMBRE)
    k.aire(np.array(quartier) * 1.07 + (0, 0.004), OR, 70)
    k.aire(quartier, CUIR, 70)
    k.aire((np.array(quartier) + (0, 0.14)) * (0.74, 0.74) - (0, 0.14), OR, 70)
    k.aire((np.array(quartier) + (0, 0.14)) * (0.69, 0.69) - (0, 0.14), CUIR, 70)
    k.aire(np.array(siege) * 1.0, OR, 90)
    k.aire((np.array(siege) - (0, 0.18)) * (0.915, 0.80) + (0, 0.18), CUIR, 90)
    etoile(k, (0.0, -0.13), 0.105, clair=OR_CLAIR, sombre=OR)
    k.anneau((0.015, -0.485), 0.072, 0.026, OR_CLAIR, -20, 200)
    k.trait([(-0.075, -0.515), (0.105, -0.515)], 0.034, OR_CLAIR)
    cadre(k)
    return k


def lanterne(k: Case, c, h):
    """Une lanterne à pans, vue de face. h : hauteur."""
    x, y = c
    k.trait([(x, y + 0.50 * h), (x, y + 0.70 * h)], 0.05 * h, OR)
    k.aire([(x - 0.30 * h, y + 0.32 * h), (x + 0.30 * h, y + 0.32 * h), (x + 0.36 * h, y), (x + 0.28 * h, y - 0.36 * h), (x - 0.28 * h, y - 0.36 * h), (x - 0.36 * h, y)], OR)
    k.aire([(x - 0.24 * h, y + 0.28 * h), (x + 0.24 * h, y + 0.28 * h), (x + 0.295 * h, y), (x + 0.23 * h, y - 0.32 * h), (x - 0.23 * h, y - 0.32 * h), (x - 0.295 * h, y)], LUEUR)
    k.trait([(x - 0.10 * h, y + 0.28 * h), (x - 0.125 * h, y), (x - 0.10 * h, y - 0.32 * h)], 0.035 * h, OR)
    k.trait([(x + 0.10 * h, y + 0.28 * h), (x + 0.125 * h, y), (x + 0.10 * h, y - 0.32 * h)], 0.035 * h, OR)
    k.aire([(x - 0.42 * h, y + 0.30 * h), (x + 0.42 * h, y + 0.30 * h), (x + 0.16 * h, y + 0.50 * h), (x - 0.16 * h, y + 0.50 * h)], OR)
    k.trait([(x, y - 0.38 * h), (x, y - 0.56 * h)], [0.07 * h, 0.02 * h], JADE)


def case_reviens_vite():
    k = Case()
    # Une barque dont les voiles sont des rangées de lanternes.
    k.trait([(0.02, -0.26), (0.02, 0.70)], [0.036, 0.018], OR)
    for y, l, m in ((0.565, 0.17, 2), (0.335, 0.33, 3), (0.085, 0.49, 4)):
        x = np.linspace(-l, l, 24)
        k.trait(np.stack([0.02 + x, y + 0.060 - 0.085 * (x / l) ** 2], 1), [0.012, 0.030, 0.012], OR)
        for i in range(m):
            q = -l + l * (2 * i + 1) / m
            lanterne(k, (0.02 + q, y - 0.055 - 0.085 * (q / l) ** 2), 0.150)
    k.trait([(0.02, 0.68), (0.14, 0.66), (0.26, 0.69)], [0.045, 0.035, 0.004], BRAISE, 24)
    coque = [(-0.56, -0.17), (-0.40, -0.245), (0.0, -0.270), (0.40, -0.235), (0.60, -0.10), (0.50, -0.32), (0.30, -0.44), (-0.26, -0.44), (-0.45, -0.34)]
    k.aire(np.array(coque), OR, 90)
    k.aire((np.array(coque) + (0, 0.33)) * (0.90, 0.62) - (0, 0.355), CUIR, 90)
    k.trait(np.vstack([[(0.42, -0.27), (0.54, -0.17)], volute((0.585, -0.045), 0.085, 0.018, -70, -1.2, 50)]), [0.03, 0.04, 0.03, 0.012], OR_CLAIR, 70)
    for y, p in ((-0.47, 0.0), (-0.545, 1.6)):
        x = np.linspace(-0.70, 0.70, 70)
        k.trait(np.stack([x, y + 0.020 * np.sin(x * 14 + p)], 1), [0.004, 0.024, 0.026, 0.024, 0.004], IVOIRE if p == 0 else OR)
    k.texte("REVIENS-VITE", (0, -0.665), 0.092, OR_CLAIR, CINZEL, espace=0.016)
    cadre(k)
    return k


def case_horaires():
    k = Case(ARDOISE)
    cadre(k, fond=ARDOISE)
    for sx in (-1, 1):
        etoile(k, (sx * 0.610, 0.640), 0.075)
    k.texte("LA RONDE", (0, 0.640), 0.110, OR, CINZEL, espace=0.022)
    k.trait([(-0.70, 0.520), (0.70, 0.520)], [0.004, 0.014, 0.004], OR)
    lignes = (("CINDRE", "10 h 24", "à l'heure", IVOIRE), ("VESPERINE", "11 h 24", "retard 3 min", OR_CLAIR), ("AUMELIN", "12 h 24", "quai 1", IVOIRE),
              ("CINDRE", "13 h 24", "à l'heure", IVOIRE), ("VESPERINE", "14 h 24", "à l'heure", IVOIRE))
    for i, (ville, heure, note, e) in enumerate(lignes):
        y = 0.392 - 0.196 * i
        k.texte(ville, (-0.730, y), 0.061, IVOIRE, GRAS, ancre="l", espace=0.004)
        k.texte(heure, (0.020, y), 0.066, OR_CLAIR, GRAS)
        k.texte(note, (0.730, y), 0.060, e, MOYEN, ancre="r")
        if i < 4:
            k.trait([(-0.70, y - 0.098), (0.70, y - 0.098)], 0.006, OR_SOMBRE)
    k.trait([(-0.70, -0.515), (0.70, -0.515)], [0.004, 0.012, 0.004], OR)
    k.texte("On descend quand la cloche le dit.", (0, -0.635), 0.070, IVOIRE, ITALIQUE)
    return k


def case_quai():
    k = Case(LAITON)
    r = 0.12
    rond = lambda e, q: np.vstack([polaire(q, np.linspace(a, a + 90, 12), (sx * (e - q), sy * (e - q))) for sx, sy, a in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270))])
    k.aire(rond(0.905, r), IVOIRE)
    k.aire(rond(0.850, r * 0.8), LAQUE)
    k.ferme(rond(0.775, 0.085), 0.018, IVOIRE)
    k.texte("QUAI", (0, 0.470), 0.300, IVOIRE, CINZEL, espace=0.034)
    k.trait([(-0.56, 0.150), (-0.13, 0.150)], [0.004, 0.018], IVOIRE)
    k.trait([(0.13, 0.150), (0.56, 0.150)], [0.018, 0.004], IVOIRE)
    etoile(k, (0, 0.150), 0.095)
    k.texte("1", (0, -0.325), 0.640, IVOIRE, CINZEL)
    for s in (-1, 1):
        postes(k, (s * 0.420, -0.44), 0.175, 2, OR, -s)
        for q in (-1, 1):
            k.disque((s * 0.665, q * 0.665), 0.034, OR_SOMBRE)
            k.disque((s * 0.665, q * 0.665), 0.026, OR)
            k.trait([(s * 0.665 - 0.016, q * 0.665 - 0.012), (s * 0.665 + 0.016, q * 0.665 + 0.012)], 0.008, OR_SOMBRE)
    return k


def case_greffe():
    k = Case()
    fond_vagues(k)
    # La voix sort de la bouche, la plume la couche en lignes.
    o = np.array([-0.33, 0.27])
    g, d = (-0.385, 0.0), (0.385, 0.0)
    haut = np.vstack([courbe([g, (-0.24, 0.105), (-0.085, 0.185), (0.0, 0.140), (0.085, 0.185), (0.24, 0.105), d], 90), courbe([d, (0.20, 0.060), (0.0, 0.052), (-0.20, 0.060), g], 60)])
    bas = np.vstack([courbe([g, (-0.20, -0.030), (0.0, -0.045), (0.20, -0.030), d], 60), courbe([d, (0.24, -0.130), (0.09, -0.205), (0.0, -0.212), (-0.09, -0.205), (-0.24, -0.130), g], 90)])
    k.aire(o + np.vstack([haut[:91], bas[61:]]), ENCRE)
    for q in (haut, bas):
        k.aire(o + q, LAQUE_CLAIRE)
        k.ferme(o + q, 0.024, OR)
    for v in (0.35, 0.62, 0.84):                                                 # le modelé au trait, comme une gravure
        k.trait(o + courbe([(-0.23 * v - 0.05, -0.075 - 0.075 * v), (0, -0.085 - 0.095 * v), (0.23 * v + 0.05, -0.075 - 0.075 * v)], 30), [0.003, 0.010, 0.003], OR)
    for sx in (-1, 1):
        k.trait(o + courbe([(sx * 0.255, 0.085), (sx * 0.125, 0.128), (sx * 0.045, 0.108)], 24), [0.003, 0.010, 0.003], OR)
    # Trois filets de voix qui se rejoignent à la pointe de la plume.
    pointe = np.array([0.345, -0.245])
    t = np.linspace(0, 1, 90)
    fil = reglee(courbe([o + (0.02, 0.004), o + (0.34, 0.010), (0.235, 0.245), (0.285, 0.050), (0.175, -0.110), pointe], 120), 90)
    u = np.gradient(fil, axis=0)
    nn = np.stack([-u[:, 1], u[:, 0]], 1) / np.hypot(*u.T)[:, None]
    for q, e in ((-1, OR), (1, OR), (0, IVOIRE)):
        ec = 0.046 * q * np.sin(math.pi * np.clip(t * 1.02, 0, 1)) ** 0.8 * (1 - 0.45 * t) + 0.010 * np.sin(t * 22 + q) * np.sin(math.pi * t)
        k.trait(fil + nn * ec[:, None], [0.006, 0.018, 0.020, 0.018, 0.008] if q == 0 else [0.004, 0.012, 0.014, 0.012, 0.006], e)
    for i, (y, l) in enumerate(((-0.300, 0.98), (-0.400, 0.80), (-0.500, 0.55))):
        q = np.linspace(-0.62, -0.62 + l, int(150 * l))
        mots = 0.45 + 0.55 * (np.sin(q * 13 + 2.1 * i) > -0.72)
        k.trait(np.stack([q, y + 0.016 * np.sin(q * 62 + i) * mots + 0.006 * np.sin(q * 23)], 1), [0.010, 0.017, 0.013, 0.017, 0.010], IVOIRE)
    plume(k, pointe, (0.62, 0.70), 0.150, IVOIRE, OR, -0.10)
    k.trait([pointe + (0.012, 0.045), pointe, pointe - (0.022, 0.062)], [0.030, 0.026, 0.003], OR_CLAIR)
    ax = np.array([0.62, 0.70]) - pointe
    nn = np.array([-ax[1], ax[0]])
    for v in np.linspace(0.16, 0.80, 13):
        q = pointe + v * ax + math.sin(v * math.pi) * -0.10 * nn
        v2 = v + 0.085
        q2 = pointe + v2 * ax + math.sin(v2 * math.pi) * -0.10 * nn
        w = 0.150 * math.sin(min(1.0, v2 * 1.03) ** 0.75 * math.pi) ** 0.75
        for sx, m in ((-1, 0.70), (1, 0.88)):
            k.trait([q, q2 + sx * w * m * nn / np.linalg.norm(nn)], [0.007, 0.003], OR)
    cadre(k)
    return k


def roue(k: Case, c, r, tour=0.0):
    """Une roue à huit rais, comme l'étoile."""
    k.disque(c, r * 1.10, LAQUE)
    k.anneau(c, r * 0.92, r * 0.22, OR)
    k.anneau(c, r * 0.92, r * 0.04, OR_SOMBRE)
    for i in range(8):
        a = tour + 45 * i
        k.trait([polaire(r * 0.20, a, c), polaire(r * 0.84, a, c)], np.array([0.17, 0.09, 0.13]) * r, OR)
        k.disque(polaire(r * 0.92, a + 22.5, c), r * 0.045, OR_CLAIR)
    k.disque(c, r * 0.28, OR)
    k.disque(c, r * 0.17, OR_SOMBRE)
    k.disque(c, r * 0.09, OR_CLAIR)


def case_caravane():
    k = Case()
    fond_vagues(k)
    etoile(k, (-0.56, 0.62), 0.095)
    # La bâche, tendue sur six arceaux ; elle se creuse entre deux.
    n, x0, x1, bas = 5, -0.60, 0.50, -0.075
    pied = np.linspace(x0, x1, n + 1)
    tete = np.linspace(x0 - 0.095, x1 + 0.120, n + 1)
    haut = 0.455 + 0.030 * np.cos(np.linspace(-1, 1, n + 1) * 2.2)

    def arceau(i, v):
        """Un point de l'arceau i, v de 0 (caisse) à 1 (faîte)."""
        b = math.sin(v * math.pi / 2)
        galbe = (tete[i] - pied[i]) * math.sin(min(1.0, v * 1.25) * math.pi / 2) * (1 - 0.55 * max(0.0, v - 0.55) / 0.45)
        return np.array([pied[i] + galbe, bas + (haut[i] - bas) * b])
    v = np.linspace(0, 1, 26)
    arcs = [np.array([arceau(i, q) for q in v]) for i in range(n + 1)]
    for i in range(n):
        a, b = arcs[i], arcs[i + 1]
        creux = courbe([a[-1], (a[-1] + b[-1]) / 2 - (0, 0.030), b[-1]], 16)
        k.aire(np.vstack([a, creux, b[::-1]]), IVOIRE if i % 2 == 0 else INDIGO)
        k.trait(creux, 0.024, OR)
        for f in (0.35, 0.68):                                                   # plis de la toile
            m = a * (1 - f) + b * f
            k.trait(m[5:22] - (0, 0.012), [0.002, 0.008, 0.002], OR_SOMBRE if i % 2 == 0 else BLEU)
    for a in arcs:
        k.trait(a, [0.026, 0.022, 0.026], OR)
    # La caisse, en planches, et son bord festonné.
    caisse = np.vstack([courbe([(-0.665, -0.075), (-0.640, -0.190), (-0.560, -0.300)], 16), courbe([(0.470, -0.300), (0.560, -0.190), (0.600, -0.060)], 16)])
    k.aire(caisse, CUIR)
    k.ferme(caisse, 0.024, OR)
    for y in (-0.150, -0.225):
        k.trait([(-0.625, y), (0.545, y)], 0.007, OR_SOMBRE)
    for i in range(11):
        x = -0.600 + 0.110 * i
        k.aire(np.array([x, -0.078]) + np.stack([0.053 * np.cos(np.radians(np.linspace(180, 360, 14))), 0.052 * np.sin(np.radians(np.linspace(180, 360, 14)))], 1), IVOIRE if i % 2 == 0 else INDIGO)
        k.anneau((x, -0.078), 0.053, 0.011, OR, 180, 360)
    k.trait([(-0.680, -0.075), (0.615, -0.062)], 0.030, OR)
    # Le timon et la lanterne de route.
    k.trait([(0.50, -0.280), (0.66, -0.330), (0.785, -0.345)], [0.036, 0.028, 0.020], OR, 20)
    k.trait([(0.585, -0.06), (0.640, 0.16), (0.700, 0.215)], [0.022, 0.020, 0.014], OR, 24)
    lanterne(k, (0.700, 0.060), 0.200)
    roue(k, (-0.345, -0.425), 0.240, 22.5)
    roue(k, (0.305, -0.465), 0.195, 10.0)
    x = np.linspace(-0.76, 0.76, 80)
    k.trait(np.stack([x, -0.690 + 0.010 * np.sin(x * 17)], 1), [0.004, 0.020, 0.012, 0.020, 0.004], OR)
    cadre(k)
    return k


DESSINS = {"cadran": cadran, "cadran_ronde": lambda: cadran(True), "etoile": case_etoile, "vague": case_vague, "auberge": case_auberge, "banque": case_banque,
           "courrier": case_courrier, "guilde": case_guilde, "logement": case_logement, "marche": case_marche, "ecurie": case_ecurie, "reviens_vite": case_reviens_vite,
           "horaires": case_horaires, "quai": case_quai, "greffe": case_greffe, "caravane": case_caravane}


def enseignes(n=None):
    t = Toile("enseignes", 2048)
    t.px = 0.80 / COTE                                                          # une case fait environ 80 cm dans la ville
    N = t.n
    col, met, rug, h = np.empty((N, N, 3), F), t.vide(), t.vide(), t.vide()
    or_, cadre_ = t.vide(), t.vide()
    for q, nom in enumerate(ENSEIGNES):
        m = DESSINS[nom]().masques()
        z = (slice(q // 4 * COTE, (q // 4 + 1) * COTE), slice(q % 4 * COTE, (q % 4 + 1) * COTE))
        c = sum(p[..., None] * lin(ENCRES[k][0]) for k, p in m.items())
        met[z] = sum(p * ENCRES[k][1] for k, p in m.items())
        rug[z] = sum(p * ENCRES[k][2] for k, p in m.items())
        rel = np.zeros((COTE, COTE), F)
        for g in {ENCRES[k][4] for k in m} - {0}:
            u = sum(p for k, p in m.items() if ENCRES[k][4] == g)
            s = max(ENCRES[k][3] for k in m if ENCRES[k][4] == g) * 1e-3
            larg = 9.0 if g == 2 else 5.0
            d = ndimage.distance_transform_edt(np.pad(u, 1, mode="edge") > 0.5)[1:-1, 1:-1]
            pr = np.clip((d - 0.5 + u) / larg, 0, 1)
            rel += (s * np.sqrt(1 - (1 - pr) ** 2) * lisse(0.0, 0.6, u)).astype(F)
        h[z], col[z] = ndimage.gaussian_filter(rel, 0.7), c
        or_[z] = sum((p for k, p in m.items() if ENCRES[k][1] > 0.5), np.zeros((COTE, COTE), F))
        cadre_[z] = m.get(LAITON, 0.0)
    # L'âge : l'or terni par plages, la laque un peu passée, de fines éraflures.
    from .metaux import rayures
    v = lambda metres: metres * t.m / (0.80 * 4)                                # mailles données en mètres de ville
    large, moy, fin = t.bruit(v(0.30), 4, 0.5, 1), t.bruit(v(0.07), 4, 0.55, 2), t.bruit(v(0.012), 3, 0.6, 3)
    ray = rayures(t, 520, 990, (v(0.02), v(0.16)), v(0.0011))
    k = 1 + (0.030 * large + 0.022 * moy + 0.018 * fin) * (1 + 0.6 * or_)
    col = col * k[..., None]
    brosse = np.where(np.abs(np.mod(t.x * 4, 1) - 0.5) > np.abs(np.mod(t.y * 4, 1) - 0.5), t.bruit((v(0.004), v(0.20)), 3, 0.55, 5), t.bruit((v(0.20), v(0.004)), 3, 0.55, 6))
    terni = or_ * lisse(-0.8, 2.6, 0.9 * large + 0.25 * moy)
    col = mele(col, "#946A32", 0.30 * terni)
    col = col * (1 + 0.010 * brosse * cadre_)[..., None]
    col = mele(col, "#6D7C98", 0.12 * ray * (1 - or_))
    rug = rug + 0.10 * ray + 0.12 * terni + 0.02 * moy + 0.025 * brosse * cadre_
    h = h + 0.00005 * moy + 0.00002 * fin
    occ = t.creux(h, (0.003, 0.008, 0.02), 1.2)
    return livrer(t, col, h, rug, metal=met, occ=occ, pas=(0, 0), brut=True, salir=0.4)


SERIE = {"enseignes": enseignes}
