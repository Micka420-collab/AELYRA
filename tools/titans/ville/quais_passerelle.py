"""La Main : la passerelle articulée qu'une ville tend à l'autre.

Cinq pièces de neuf mètres, chacune une phalange : quatre `Segment`, puis la `Paume` et ses quatre doigts. Chaque pièce pivote
autour de l'axe X qui passe par son origine, au ras du plancher : les deux planchers se touchent donc toujours sur cette ligne,
quel que soit l'angle, et leurs dessous sont taillés en biais pour ne pas se heurter jusqu'à DEBATTEMENT degrés.

Relever d'un angle a, c'est tourner de -a autour de X. Les garde-corps, eux, se referment sur un éventail dont le moyeu est sur
l'axe : il glisse devant le poteau voisin comme un éventail que l'on ouvre.

Un squelette d'oiseau : une échine sous le plancher, des côtes fines qui le portent et montent jusqu'à la main courante, une
fourche à chaque bout comme un bréchet. Les tendons de câble passent sous l'échine : ce sont eux qui tiennent la main levée.

Les doigts. `DOIGTS` donne, pour chacun, l'axe de sa phalange dans la paume et son roulis autour de Y. Le doigt est modelé fermé ;
on l'ouvre en le tournant de +50 degrés autour de son X. La main d'en face est la même, tournée d'un demi-tour : ses doigts
tombent entre les nôtres.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import Forge, cercle, lineaire, rotation, unitaire
from .quais_outils import *  # noqa: F401,F403

VERTEBRES = (-1.125, -3.375, -5.625, -7.875)      # le même pas de 2,25 m d'une pièce à l'autre
CHARNIERE_Z = -0.25                                # l'axe visible des moyeux, sous le plancher
DOIGT_Y, PRISE_Y = -8.35, -7.55                    # la phalange, et la barre que serrent les doigts d'en face
DOIGTS = (((-2.74, DOIGT_Y, 0.44), 90.0), ((-1.5, DOIGT_Y, -0.62), 0.0), ((0.5, DOIGT_Y, -0.62), 0.0), ((2.74, DOIGT_Y, -0.30), -90.0))
AILE = 2.28                                        # demi-largeur des lattes


def _echine(y: float) -> float:
    """La hauteur de l'échine sous le plancher : un ventre de poisson, creux au milieu de la pièce."""
    return -0.66 - 0.36 * math.sin(PI * min(1, max(0, -y / SEGMENT)))


def _cote(y: float, s: int, zc: float, haut=1.0) -> Os:
    """Une côte : de l'échine au bord du plancher, puis jusqu'à la main courante."""
    pts = [(0.16, y, zc + 0.02), (0.95, y - 0.02, zc - 0.03), (1.92, y - 0.03, zc + 0.30), (2.47, y, -0.16), (2.66, y + 0.02, 0.42), (2.63, y + 0.02, 0.92), (2.50, y, 1.10 + 0.10 * haut)]
    return Os(np.array(pts) * (s, 1, 1), [0.125, 0.105, 0.095, 0.088, 0.068, 0.052, 0.034], 0.72, haut=(0, 1, 0), crete=0.10)


def _vertebre(f: Forge, y: float, lanterne=0):
    """Une vertèbre : le corps en sablier, l'épine qui porte le plancher, la quille percée d'un oeil où passent les tendons, et sa paire de côtes."""
    d = f.detail
    zc = _echine(y)
    by = base_vers((0, 1, 0), (1, 0, 0))
    f.matiere(MAT_OS, OS)
    if d < 2:
        pr = [(0, -0.82), (0.21, -0.78), (0.265, -0.70), (0.25, -0.60), (0.165, -0.40), (0.125, -0.12), (0.125, 0.12), (0.165, 0.40), (0.25, 0.60), (0.265, 0.70), (0.21, 0.78), (0, 0.82)]
        f.tour(pr if d == 0 else [pr[0], pr[3], pr[5], pr[6], pr[8], pr[11]], 9 if d == 0 else 6, (0, y, zc), base=by, seuil=80)
        # L'épine du dos porte le plancher ; la quille, en dessous, tient les tendons. Toutes deux penchent vers la main.
        bx = np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]])
        h = -zc - 0.17
        dos = [(-0.40, 0.10), (0.34, 0.10), (0.16, h * 0.45), (0.04, h * 0.80), (0.06, h), (-0.44, h), (-0.34, h * 0.78), (-0.20, h * 0.45)]
        quille = [(0.36, -0.13), (-0.40, -0.13), (-0.36, -0.30), (-0.26, -0.47), (-0.12, -0.56), (0.03, -0.55), (0.10, -0.44), (0.16, -0.28)]
        if d:
            dos, quille = [dos[0], dos[1], dos[3], dos[4], dos[5], dos[7]], [quille[0], quille[1], quille[3], quille[4], quille[6]]
        for poly in (dos, quille):
            f.prisme(poly, -0.045, 0.045, 0.012, base=bx, centre=(0, y, zc))
    for s in (-1, 1):
        c = _cote(y, s, zc, 1.0 if lanterne != s else 2.0)
        c.poser(f, cotes=7 if d == 0 else 5, pas=0.36 if d < 2 else 0.30, bouts=False)
        if d == 0:
            # L'apophyse : un crochet qui recouvre la côte suivante, comme chez les oiseaux. Il porte la corde du milieu.
            p = c.en(c.a(2, 0.20))
            f.matiere(MAT_OS, OS)
            f.tube([p, p + (s * 0.03, -0.24, 0.16), p + (s * 0.0, -0.52, 0.30), (s * 2.64, y - 0.76, 0.585)], [0.050, 0.042, 0.030, 0.014], 5, lisse=5, bouts=False)
        if d < 2:
            c.collier(f, c.a(2, -0.04), 0.10, 0.016, 7, simple=True)
        if lanterne == s and d < 3:
            p = c.en(1.0)
            lampion(f, p + (-s * 0.04, 0, 0.21), 0.17, 0.36, "#FFDFAE", 8, "Lumiere")


def _plancher(f: Forge, y0=0.0, y1=-SEGMENT):
    """Lattes, longerons et lisses. Le dessous des bouts est taillé en biais pour laisser jouer l'articulation."""
    d, lo = f.detail, y0 - y1
    if d >= 2:
        f.matiere("bois_clair", "#D2D5D8")
        f.boite((0, (y0 + y1) / 2, -0.05), (2 * AILE, lo - 0.02, 0.10), 0, fil="x", sans=("-x", "+x"))
        f.matiere("bois_sombre", BOIS)                     # les lisses : le trait sombre qui borde le plancher, et qui en cache les bouts
        for s in (-1, 1):
            f.boite((s * 2.33, (y0 + y1) / 2, -0.02), (0.11, lo - 0.02, 0.17), 0, sans=() if d == 2 else ("-y", "+y"))
        return
    n = round(lo / (0.225 if d == 0 else 0.9))
    w = lo / n
    teintes = f.alea.uniform(0.80, 1.0, n) if d == 0 else np.full(n, 0.93)
    for k in range(n):
        c = lineaire("#D9DCDF") * teintes[k]
        f.matiere("bois_clair", c)
        y = y0 - w * (k + 0.5)
        e = AILE + (float(f.alea.uniform(0.002, 0.018)) if d == 0 else 0)          # les bouts entrent dans les lisses
        f.boite((0, y, -0.025), (2 * e, w - (0.022 if d == 0 else 0.0), 0.05), 0, fil="x", sans=() if d == 0 else ("-y", "+y"))
    f.matiere("bois_sombre", BOIS)
    for x in (-1.5, 0.0, 1.5):
        f.boite((x, (y0 + y1) / 2, -0.105), (0.09, lo - 0.54, 0.13), 0, sans=("-y", "+y"))          # un centimètre dans les lattes ; on en voit le dessus par les joints
    for s in (-1, 1):
        f.boite((s * 2.33, (y0 + y1) / 2, -0.02), (0.11, lo - 0.06, 0.17), 0.012 if d == 0 else 0)


def _eventail(f: Forge, s: int, r=1.17, ouvert=39.0):
    """La joue de l'articulation : un éventail d'os et de toile, moyeu sur l'axe, qui ferme le garde-corps à tous les angles."""
    d = f.detail
    a = math.radians(ouvert)
    x = s * 2.50
    if d >= 3:
        return
    m = 6
    f.matiere("toile")
    if d == 2:                                             # ses six rayures, chacune d'un seul triangle
        for k in range(m):
            f._teinte = lineaire(INDIGO if k % 2 else CREME)
            q = [(x, 0.0, 0.0)] + [(x, math.sin(t) * r, math.cos(t) * r) for t in (-a + 2 * a * k / m, -a + 2 * a * (k + 1) / m)]
            f.polygone(q if s < 0 else q[::-1])
        return
    for k in range(m):
        f._teinte = lineaire(INDIGO if k % 2 else CREME)
        a0, a1 = -a + 2 * a * k / m, -a + 2 * a * (k + 1) / m

        def gore(u, v, a0=a0, a1=a1):
            t = a0 + (a1 - a0) * u
            q = (0.13 + (r - 0.13) * v) * (1 - 0.035 * np.sin(PI * u) * v)
            return x + s * 0.05 * np.sin(PI * u) * v, np.sin(t) * q, np.cos(t) * q
        f.nappe(gore, 2 if d == 0 else 1, 2 if d == 0 else 1, recto_verso=True)
    f.matiere(MAT_OS, OS)
    for k in range(m + 1):
        t = -a + 2 * a * k / m
        if d == 0 or k in (0, m // 2, m):
            f.tube([(x, np.sin(t) * 0.10, np.cos(t) * 0.10), (x, np.sin(t) * (r + 0.03), np.cos(t) * (r + 0.03))], [0.022, 0.030], 4)
    f.matiere("laiton", LAITON)
    bx = base_vers((s, 0, 0), (0, 1, 0))
    f.tour([(0, -0.07), (0.135, -0.05), (0.135, 0.03), (0.07, 0.07), (0, 0.08)], 10 if d == 0 else 6, (x, 0, 0), base=bx)


def _fourche(f: Forge, y: float, sens: int, zv: float, yv: float, ecarts):
    """Le bréchet qui relie l'échine à une charnière : une branche par palier."""
    if f.detail >= 3:
        return
    for x in ecarts:
        ligne, r = [(0, yv, zv), (x * 0.45, yv + (y - yv) * 0.45, zv * 0.86), (x, y + sens * 0.155, CHARNIERE_Z)], [0.19, 0.13, 0.115]
        if f.detail == 2:                                  # vu de dessous, c'est ce qui dessine la main : on le garde, à trois pans
            f.matiere(MAT_OS, OS)
            f.tube(ligne, r, 3, bouts=False)
        else:
            Os(ligne, r, 0.8, haut=(0, 0, 1), crete=0.08).poser(f, cotes=7, pas=0.32, bouts=False)


def _charnieres(f: Forge, entree=True, sortie=True):
    """À l'entrée, deux fusées de laiton ; à la sortie, trois joues rondes qui les prennent. Les unes tombent entre les autres."""
    d = f.detail
    if d >= 3:
        return
    bx = base_vers((1, 0, 0), (0, 1, 0))
    n = 12 if d == 0 else 7
    f.matiere("laiton", LAITON)
    if entree:
        for a, b in ((-1.64, -0.24), (0.24, 1.64)):
            f.tour([(0, a), (0.13, a), (0.13, a + 0.22), (0.10, a + 0.30), (0.10, b - 0.30), (0.13, b - 0.22), (0.13, b), (0, b)] if d == 0 else [(0, a), (0.12, a), (0.12, b), (0, b)], n, (0, 0, CHARNIERE_Z), base=bx)
        f.tube([(-1.93, 0, CHARNIERE_Z), (1.93, 0, CHARNIERE_Z)], 0.055, 6, bouts=False)          # l'axe, qui se perd dans les joues
        # Le jonc : il ferme la ligne entre les deux planchers. Il est sur l'axe même du pivot, il ne bouge donc jamais.
        f.tube([(-AILE, 0, -0.008), (AILE, 0, -0.008)], 0.008, 6, bouts=False)
    if sortie:
        for x, e in ((-2.08, 0.12), (0.0, 0.14), (2.08, 0.12)):
            f.tour([(0, -e), (0.17, -e), (0.19, -e * 0.6), (0.19, e * 0.6), (0.17, e), (0, e)] if d == 0 else [(0, -e), (0.18, -e), (0.18, e), (0, e)], n, (x, -SEGMENT, CHARNIERE_Z), base=bx)


def _cordage(f: Forge, appuis, fin: float):
    """Main courante, corde de milieu et filet. Les cordes se nouent à la dernière baleine de l'éventail d'entrée, passent sur
    chaque côte (`appuis`, en y) et finissent sur le poteau de sortie, à y = `fin`."""
    d = f.detail
    if d >= 2:
        # De loin, le garde-corps n'est plus que deux bandes claires, puis une seule.
        f.matiere("toile", "#A08C6A")
        for s in (-1, 1):
            for z, h in ((0.98, 0.16),) if d == 3 else ((0.55, 0.10), (1.03, 0.10)):
                f.nappe(lambda u, v, s=s, z=z, h=h: (np.full_like(u, s * 2.60), -0.62 + (fin + 0.62) * u, z + h * v), 2, 1, recto_verso=True)
        return
    for s in (-1, 1):
        for z, r, fl, depart in ((1.13, 0.028, 0.055, (-0.745, 0.925)), (0.60, 0.017, 0.05, (-0.475, 0.587))):
            f.matiere("corde", "#F2E3C4")
            x = s * (2.545 if z > 1 else 2.64)
            pts, ys = [(s * 2.52, *depart)], [*appuis, fin]
            for a, b in zip(ys[:-1], ys[1:]):
                for t in (0.0, 0.5) if d == 0 else (0.0,):
                    pts.append((x, a + (b - a) * t, z - fl * 4 * t * (1 - t) * (abs(b - a) / 2.25)))
            pts.append((s * 2.62, ys[-1], z))                 # le dernier brin passe au dehors de l'éventail voisin
            f.tube(pts, r, 4 if d else 5, bouts=False)
        if d == 0:
            f.matiere("corde", "#CDB68E")
            ys = [-0.78, *appuis, fin]
            for a, b in zip(ys[:-1], ys[1:]):
                m = max(1, round(abs(b - a) / 0.75))
                for k in range(m):
                    y0, y1 = a + (b - a) * k / m, a + (b - a) * (k + 1) / m
                    for u, w in ((y0, y1), (y1, y0)):
                        h = 1.09 if w < -0.9 else 0.94
                        x0, x1 = (2.44, 2.545) if b != fin or fin > -8.0 else (2.61, 2.61)
                        f.tube([(s * x0, u, 0.05 if x0 < 2.6 else 0.12), (s * x1, w, h)], 0.009, 3, bouts=False)
            if fin < -8.0:
                f.tube([(s * 2.56, appuis[-1], 0.12), (s * 2.62, fin, 0.12)], 0.012, 3, bouts=False)


def _tendons(f: Forge, ys, sortie=True):
    """Deux câbles sous l'échine, d'une charnière à l'autre : la corde de l'arc."""
    if f.detail >= 2:
        return
    f.matiere("laiton", BRONZE)
    for s in (-1, 1):
        pts = [(s * 0.62, -0.10, -0.36)] + [(s * 0.075, y, _echine(y) - 0.50) for y in ys] + ([(s * 0.62, -SEGMENT + 0.10, -0.36)] if sortie else [])
        with etire(f):
            f.tube(pts, 0.026, 5 if f.detail == 0 else 3, bouts=False)


def segment(d: int) -> Forge:
    f = Forge("SM_AEL_OST_Passerelle_Segment", d, 71)
    _plancher(f)
    for k, y in enumerate(VERTEBRES):
        if d < 3 and (d < 2 or k in (0, 1, 2, 3)):
            _vertebre(f, y, {1: -1, 2: 1}.get(k, 0))
    if d < 2:
        f.matiere("laiton", BRONZE)
        by = base_vers((0, 1, 0), (1, 0, 0))
        for y in (-2.25, -4.5, -6.75):
            f.tour([(0.10, -0.38), (0.19, -0.22), (0.21, 0), (0.19, 0.22), (0.10, 0.38)], 8, (0, y, _echine(y)), base=by, seuil=70)
    else:
        _os_de_loin(f, VERTEBRES, -SEGMENT + 0.5)
    _fourche(f, 0.0, -1, _echine(-1.0), -0.95, (-1.05, 1.05))
    _fourche(f, -SEGMENT, 1, _echine(-8.0), -8.05, (-2.05, 0.0, 2.05))
    _charnieres(f)
    for s in (-1, 1):
        _eventail(f, s)
        if d < 2:
            # Le dernier poteau : l'éventail de la pièce suivante passe devant lui.
            f.matiere(MAT_OS, OS)
            f.tube([(s * 2.36, -8.62, -0.08), (s * 2.62, -8.58, 0.10), (s * 2.655, -8.55, 0.7), (s * 2.62, -8.55, 1.20)], [0.05, 0.05, 0.042, 0.03], 5, lisse=6)
    _cordage(f, VERTEBRES, -8.55)
    _tendons(f, VERTEBRES)
    f.prise("Suite", (0, -SEGMENT, 0))
    for s, n in ((-1, "G"), (1, "D")):
        f.prise(f"Hauban_{n}", (s * 2.64, VERTEBRES[2], 0.5))
    _lampions_de_loin(f)
    _volumes(f)
    return finir(f)


def _os_de_loin(f: Forge, ys, bout: float, branches=()):
    """L'échine en un seul fuseau. Au dernier niveau, chaque côte n'est plus qu'un pli d'os, de l'échine à la lisse : de dessous, la main reste un squelette."""
    f.matiere(MAT_OS, melange(MAT_OS, (0.72, MAT_OS, OS), (0.28, "laiton", BRONZE)))          # les vertèbres et leurs manchons, ensemble
    f.tube([(0, y, _echine(y)) for y in np.linspace(-0.5, bout, 5 if f.detail == 2 else 3)], 0.27, 5)
    if f.detail < 3:
        return
    f.matiere(MAT_OS, OS)
    for y in ys:
        for s in (-1, 1):
            f.polygone([(0, y + s * 0.10, _echine(y)), (s * 2.47, y + s * 0.10, -0.16), (s * 2.47, y - s * 0.10, -0.16), (0, y - s * 0.10, _echine(y))])
    for p in branches:                                     # les métacarpiens : sans eux, les doigts ne tiendraient à rien
        f.tube([(0, bout, _echine(bout)), *([(p[0], p[1] + 0.6, -0.34)] if p[2] > 0 else []), p], 0.17, 3, bouts=False)          # celui du haut contourne la lisse


def _lampions_de_loin(f: Forge):
    """Au dernier niveau il ne reste des côtes que leurs lanternes : c'est par elles qu'on suit la passerelle la nuit."""
    if f.detail == 3:
        for s, y in ((-1, VERTEBRES[1]), (1, VERTEBRES[2])):
            lampion(f, (s * 2.46, y, 1.42), 0.17, 0.36, "#FFDFAE", 8)


def _volumes(f: Forge):
    f.volume((0, -SEGMENT / 2, -0.15), (5.0, SEGMENT, 0.30))
    for s in (-1, 1):
        f.volume((s * 2.58, -SEGMENT / 2, 0.55), (0.12, SEGMENT, 1.1))


def _aile(f: Forge, s: int, h=1.12, l=1.37):
    """Le tranchant de la main : cinq plumes d'os en éventail gardent le dernier mètre et demi. Avec l'aile d'en face, elles font une coquille."""
    d = f.detail
    bx = np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]])
    c = (s * 2.38, PRISE_Y - 0.07, 0.0)
    r = lambda a: ((math.cos(a) / h) ** 5 + (math.sin(a) / l) ** 5) ** -0.2      # un rectangle aux coins ronds, vu de son angle
    m = 5 if d < 2 else 1
    f.matiere(MAT_OS, OS)
    for k in range(m):
        a0, a1 = PI / 2 * (k / m + 0.012), PI / 2 * ((k + 1) / m - 0.012)
        n = (5, 3, 6, 3)[d]
        q = [(0.10 if d < 2 else 0.0, a0), *[(r(a) * (0.955 + 0.05 * math.sin(PI * i / (n - 1)) if d < 2 else 1.0), a) for i, a in enumerate(np.linspace(a0, a1, n))], (0.10 if d < 2 else 0.0, a1)]
        if d >= 2:
            q = q[:-1]
        f.prisme([(-x * math.sin(a), x * math.cos(a)) for x, a in q], -0.032, 0.032, 0.012, base=bx, centre=np.add(c, (0, 0, 0)), sans=() if d < 3 else ("cotes",))
    if d < 2:
        f.matiere("laiton", LAITON)
        f.tour([(0, -0.06), (0.15, -0.05), (0.15, 0.05), (0, 0.06)], 10 if d == 0 else 6, c, base=base_vers((1, 0, 0), (0, 1, 0)))
        if d == 0:
            t = np.linspace(0.02, PI / 2 - 0.02, 9)
            for part in (0.52, 0.80):                              # deux fils de laiton cousent les plumes
                f.tube([np.add(c, (-s * 0.034, -part * r(a) * math.sin(a), part * r(a) * math.cos(a))) for a in t], 0.012, 4, bouts=False)


def paume(d: int) -> Forge:
    """La dernière pièce : trois vertèbres, un carpe, et quatre métacarpiens qui portent les doigts."""
    f = Forge("SM_AEL_OST_Passerelle_Paume", d, 72)
    ys = VERTEBRES[:3]
    _plancher(f, 0.0, -SEGMENT)
    if d < 3:
        for k, y in enumerate(ys):
            _vertebre(f, y, {1: -1, 2: 1}.get(k, 0))
    if d < 2:
        by = base_vers((0, 1, 0), (1, 0, 0))
        f.matiere("laiton", BRONZE)
        for y in (-2.25, -4.5):
            f.tour([(0.10, -0.38), (0.19, -0.22), (0.21, 0), (0.19, 0.22), (0.10, 0.38)], 8, (0, y, _echine(y)), base=by, seuil=70)
    else:
        _os_de_loin(f, ys, -6.6, [p for p, _ in DOIGTS])
    _fourche(f, 0.0, -1, _echine(-1.0), -0.95, (-1.05, 1.05))
    _charnieres(f, sortie=False)
    zc = _echine(-6.5)
    # Le carpe, puis les métacarpiens : chacun va de l'échine à sa phalange.
    f.matiere(MAT_OS, OS)
    if d < 3:
        f.tour([(0, -0.62), (0.30, -0.56), (0.46, -0.20), (0.48, 0.12), (0.34, 0.46), (0, 0.56)], 10 if d == 0 else 6, (0, -6.62, zc), base=base_vers((0, 1, 0), (1.0, 0, 0)), seuil=80)
        for (x, y, z), _ in DOIGTS:
            dehors = abs(x) > 2
            pts = [(x * 0.10, -6.7, zc), (x * (0.62 if dehors else 0.55), -7.25, zc + (0.06 if dehors else -0.10)), (x * (0.98 if dehors else 0.96), -7.85, z - (0.34 if z > 0 else 0.08)), (x, y + 0.02, z)]
            r = 1.0 if dehors else 1.12
            o = Os(pts, [0.25 * r, 0.165 * r, 0.155 * r, 0.232 if dehors else 0.21 * r], 0.86, haut=(0, 0, 1), crete=0.10)
            o.poser(f, cotes=9 if d == 0 else 6, pas=0.26)
            if d < 2:
                o.collier(f, 0.52, 0.12, 0.022, 9, simple=True)
                # La poulie de la phalange, où tourne le doigt.
                f.matiere("laiton", LAITON)
                axe = (0, 0, 1.0) if dehors else (1.0, 0, 0)
                b = base_vers(axe, (0, 1, 0))
                for k in (-1, 1):
                    f.tour([(0.06, -0.035), (0.20, -0.035), (0.20, 0.035), (0.06, 0.035)] if d == 0 else [(0, -0.03), (0.20, -0.03), (0.20, 0.03), (0, 0.03)], 12 if d == 0 else 6, np.array([x, y, z]) + np.array(axe) * 0.21 * k, base=b, seuil=20)
                f.matiere(MAT_OS, OS)
    # Le cadre de prise : la barre et les deux montants que serrent les doigts de l'autre ville.
    if d < 2:
        f.matiere("laiton", LAITON)
        q = [(-2.50, PRISE_Y, 1.16), (-2.52, PRISE_Y, 0.3), (-2.50, PRISE_Y, -0.22), (-2.30, PRISE_Y, -0.44), (0, PRISE_Y, -0.45), (2.30, PRISE_Y, -0.44), (2.50, PRISE_Y, -0.22), (2.52, PRISE_Y, 0.3), (2.50, PRISE_Y, 1.16)]
        f.tube(q, 0.075, 8 if d == 0 else 5, haut=(0, 1, 0))
        for s in (-1, 1):
            bouton(f, (s * 2.50, PRISE_Y, 1.15), 0.11)
    for s in (-1, 1):
        _aile(f, s)
        _eventail(f, s)
    if d < 3:
        _demi_etoile(f)
    _cordage(f, ys, PRISE_Y)
    _tendons(f, ys, sortie=False)
    f.matiere("laiton", LAITON)
    if d < 2:
        f.boite((0, -SEGMENT + 0.05, -0.0315), (2 * AILE, 0.095, 0.075), 0)
    f.prise("Suite", (0, -SEGMENT, 0))
    f.prise("Barre", (0, PRISE_Y, -0.45))
    for k, (p, _) in enumerate(DOIGTS):
        f.prise(f"Doigt_{k + 1}", p)
    for s, n in ((-1, "G"), (1, "D")):
        f.prise(f"Hauban_{n}", (s * 2.64, VERTEBRES[2], 0.5))
    _lampions_de_loin(f)
    _volumes(f)
    return finir(f)


def _demi_etoile(f: Forge, r=1.75):
    """La moitié d'une étoile à huit pointes, au bord du plancher. L'autre moitié est dans la main d'en face."""
    c = np.array([0, -SEGMENT, 0.018])
    clair, sombre = [], []
    m = 12 if f.detail == 0 else 6
    t = np.linspace(0, PI, m + 1)
    f.matiere("bois_sombre", "#8D8A9C")
    f.polygone(np.stack([np.cos(t) * r * 1.02, np.sin(t) * r * 1.02 - SEGMENT, 0 * t + 0.012], 1))
    if f.detail >= 2:                                      # de loin, huit triangles, du laiton et de l'os mêlés
        f.matiere("laiton", melange("laiton", (0.5, "laiton", LAITON), (0.5, MAT_OS, OS)))
        e = [c + (r * (1.0, 0.32, 0.60, 0.32)[k % 4] * math.cos(PI * k / 8), r * (1.0, 0.32, 0.60, 0.32)[k % 4] * math.sin(PI * k / 8), 0) for k in range(9)]
        P = np.array([(c, a, b) for a, b in zip(e[:-1], e[1:])])
        f.poser(P, np.tile((0, 0, 1.0), P.shape[:2] + (1,)), P[..., :2])
        return
    for k in range(5):
        a, q = PI * k / 4, r if k % 2 == 0 else r * 0.60
        for s in (-1, 1):
            b = a + s * PI / 8
            if b < -1e-6 or b > PI + 1e-6:
                continue
            t = [c, c + (q * math.cos(a), q * math.sin(a), 0), c + (r * 0.32 * math.cos(b), r * 0.32 * math.sin(b), 0)]
            (clair if s > 0 else sombre).append(t if s > 0 else [t[0], t[2], t[1]])
    for liste, m, teinte in ((clair, "laiton", LAITON), (sombre, MAT_OS, OS)):
        f.matiere(m, teinte)
        P = np.array(liste)
        f.poser(P, np.tile((0, 0, 1.0), P.shape[:2] + (1,)), P[..., :2])
    f.matiere("laiton", BRONZE)
    n = 14 if f.detail == 0 else 7
    t = np.linspace(0, PI, n + 1)
    e = np.stack([np.cos(t), np.sin(t), 0 * t], 1) * r
    P = np.stack([c + e[:-1] * 1.01, c + e[:-1] * 1.06, c + e[1:] * 1.06, c + e[1:] * 1.01], 1)
    f.poser(P, np.tile((0, 0, 1.0), P.shape[:2] + (1,)), P[..., :2])


def doigt(d: int) -> Forge:
    """Un doigt fermé : trois phalanges d'os, deux charnières de laiton, un ongle. Il pivote autour de X à l'origine."""
    f = Forge("SM_AEL_OST_Passerelle_Doigt", d, 73)
    ligne = np.array([(0, 0.02, 0), (0, -0.55, -0.20), (0, -1.12, -0.33), (0, -1.62, -0.28), (0, -2.02, -0.10), (0, -2.24, 0.16), (0, -2.26, 0.44)])
    o = Os(ligne, [0.20, 0.155, 0.150, 0.128, 0.110, 0.085, 0.03], 0.82, haut=(0, 0, 1), crete=0.10)
    o.noeuds = ((o.a(1, -0.92), 0.22, 0.16), (o.a(1, -1.72), 0.22, 0.13), (0.0, 0.12, 0.2))
    fin = o.a(1, -2.20)
    o.poser(f, 0, fin, 10, 0.20 if d < 2 else 0.18, bouts=True)
    if d < 3:
        f.matiere("laiton", LAITON)
        q = np.linspace(fin - 0.02, 1.0, 5 if d == 0 else 3)
        r = np.interp(q, [fin - 0.02, 1.0], [0.108, 0.018])
        f.tube(o.en(q), np.stack([r * 0.8, r], 1), 8 if d == 0 else 5)
    if d < 2:
        bx = base_vers((1, 0, 0), (0, 1, 0))
        f.tour([(0, -0.17), (0.19, -0.17), (0.215, -0.11), (0.215, 0.11), (0.19, 0.17), (0, 0.17)] if d == 0 else [(0, -0.17), (0.2, -0.17), (0.2, 0.17), (0, 0.17)], 14 if d == 0 else 7, (0, 0, 0), base=bx)
        for y in (-0.92, -1.72):
            p, r = o.en(o.a(1, y)), 0.13 if y > -1 else 0.105
            f.tour([(0, -0.165), (r, -0.165), (r, -0.12), (r * 0.62, -0.10), (r * 0.62, 0.10), (r, 0.12), (r, 0.165), (0, 0.165)] if d == 0 else [(0, -0.15), (r, -0.15), (r, 0.15), (0, 0.15)], 10 if d == 0 else 6, p, base=bx)
    if d == 0:
        # Le tendon court sur le dos du doigt, dans trois passants.
        f.matiere("laiton", BRONZE)
        dos = [o.en(t) - np.cross((1.0, 0, 0), o.vers(t)) * -1 * (float(o.rayon(t)) + 0.035) for t in np.linspace(0.03, fin, 9)]
        with etire(f):
            f.tube(dos, 0.018, 4, bouts=False)
        for t in (0.20, 0.52, 0.80):
            o.collier(f, t * fin, 0.07, 0.018, 9, simple=True)
    f.prise("Phalange", (0, 0, 0))
    f.prise("Ongle", o.en(1.0))
    f.volume((0, -1.15, -0.12), (0.36, 2.5, 0.75))
    return finir(f)


# ------------------------------------------------------------------------------------------------ la pose
def chaine(angles, depart=(0.0, -LONGUEUR, 0.0), tour=0.0, etire=1.0):
    """Les cinq pièces bout à bout. `angles` : le relevé de chaque articulation, en degrés, ajouté au précédent.
    Rend [(nom, position, base 3 x 3)] ; la dernière est la paume. `tour` : 180 pour la main d'en face. `etire` : l'échelle de chaque pièce selon son Y."""
    m = rotation("z", math.radians(tour))
    p, a, out = np.asarray(depart, float), 0.0, []
    for k, angle in enumerate(angles):
        a += angle
        r = m @ rotation("x", -math.radians(a))
        out.append(("SM_AEL_OST_Passerelle_Paume" if k == len(angles) - 1 else "SM_AEL_OST_Passerelle_Segment", p, r))
        p = p + r @ np.array([0, -SEGMENT * etire, 0])
    return out


def doigts(position, base, ouverture=0.0, etire=1.0):
    """La place des quatre doigts d'une paume déjà posée, étirée de `etire` selon Y ; eux ne le sont pas. `ouverture` : degrés, 0 = fermés, 50 = ouverts."""
    return [("SM_AEL_OST_Passerelle_Doigt", np.asarray(position) + base @ (np.asarray(p, float) * (1, etire, 1)), base @ rotation("y", math.radians(r)) @ rotation("x", math.radians(ouverture))) for p, r in DOIGTS]


POSES = {
    "repliee": (78.0, 16.0, 16.0, 16.0, 16.0),       # la main levée, enroulée au-dessus du quai
    "tendue": (0.0, 0.0, 0.0, 0.0, 0.0),
}


def pose_denivele(h: float, vide=90.0):
    """(relevés, étirement) d'une main qui monte de h / 2 en franchissant la moitié de `vide`. La courbe est un arc : elle quitte le quai presque
    à plat et finit en pente au milieu, où l'autre main arrive par la courbe inverse. De biais, le chemin passe quarante-cinq mètres : chaque pièce
    s'étire selon Y, de 1,1 % à douze mètres de dénivelé, de 3,6 % à vingt-deux."""
    n, monte = SEGMENTS, abs(h) / 2
    pente = math.atan2(monte, vide / 2)                # celle de la corde ; les n pentes, régulières, l'ont pour moyenne
    pas = 2 * pente / (n + 1)
    corde = SEGMENT * sum(math.cos(pas * (k + 1) - pente) for k in range(n))
    return (math.copysign(math.degrees(pas), h),) * n, math.hypot(monte, vide / 2) / corde
