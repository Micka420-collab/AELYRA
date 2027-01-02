"""Le Titan sous la ville : plaques de carapace, arêtes d'os et cernes de croissance qui percent le pavé.

Rien ne dépasse six centimètres : le relief se lit à la lumière rasante et à la couleur, jamais au pied. Chaque
affleurement est une petite nappe posée sur le sol, cernée d'un joint sombre, et la rue s'y adapte : un rang de pavés de
pierre bleue le borde et tourne avec lui. Quatre visages : la trace d'une côte, une écaille à strates, une file de vertèbres,
un anneau de croissance scié à fleur de rue. Celle de la Place de l'Heure est sertie de laiton.
"""
from __future__ import annotations

from functools import lru_cache
import math

import numpy as np

from ..commun.forge import lineaire, unitaire
from .rue_outils import IVOIRE, OS
from .sol_plan import PLACE_R, PLAQUES, R_PLAQUE, TAU, VOIES, plan

HAUT_MAX = 0.052
PAVE_BLEU, PAVE_FIN = "#93B0D2", 1.25          # le rang qui borde le Titan : la pierre bleue des bordures, taillée plus petit
CARAPACE_M = 48.0                              # ce que couvre la texture de carapace, en mètres
PLAFOND = 0.057                                # rien, nulle part, ne dépasse six centimètres : au-delà de quatre, le relief se tasse


# ------------------------------------------------------------------------------------------------ où
@lru_cache(maxsize=1)
def emplacements() -> tuple:
    """(genre, centre, angle, taille) : assez pour qu'on en croise toujours un, jamais devant une porte ni sous un lampadaire."""
    from .sol import AFFLEURE_PLACE, releve
    p, jardin = plan(), releve()
    a = np.random.default_rng(4111)
    seuils = np.array([h.seuil + h.devant * 0.6 for h in p.maisons])
    centres = np.array([c for c, _, _ in p.carrefours])
    cotes = np.array([c for _, c, _ in p.cotes()])
    rampes = [(q, l) for q, _, l, _ in p.rampes] + [(b, l) for _, b, l, _ in p.rampes]
    c, da, db, t = AFFLEURE_PLACE
    out = [("plaque", np.asarray(c, float), t, (da, db))]
    bornes = np.array([(x, 0.0) for x in range(40, 200, 20)] + [(-40.0, 0.0)] + [(0.0, -y) for y in range(40, 150, 20)])

    def libre(q, r, genre, angle=0.0):
        q = np.asarray(q, float)
        if np.hypot(*(p.lampes - q).T).min() < r + 0.5 or np.hypot(*(seuils - q).T).min() < r + 1.1:
            return False
        if np.hypot(*(centres - q).T).min() < r + 2.6 or np.hypot(*(cotes - q).T).min() < r + 2.0 or np.hypot(*(bornes - q).T).min() < r + 1.2:
            return False
        if any(np.hypot(*(np.asarray(k) - q)) < r + l / 2 + 2 for k, l in rampes):
            return False
        if min(g.distance(q[None])[0] for g in p.guichets + p.terrains) < r + 0.8:
            return False
        if np.hypot(*q) < PLACE_R + r + 1.5 or any(np.hypot(*(q - k)) < 0.93 * rr + r for _, k, rr in p.places[1:]):
            return False
        if any(np.hypot(*(q - o[1])) < 17 + r for o in out):
            return False
        if abs(q[1]) < 8 and q[0] > -74 and abs(q[1]) < 4.35 + r:                                  # les voies et la règle passent, le Titan attend
            return False
        if abs(q[0]) < 8 and q[1] < 0 and abs(q[0]) < 4.35 + r:
            return False
        if min(np.hypot(*(q - np.array(k))) for k in ((187.0, 0.0), (-69.8, 0.0))) < 5.5 + r:
            return False
        tour = np.array([[math.cos(u), math.sin(u)] for u in np.arange(12) / 12 * TAU])
        bord = q + r * tour
        if not p.dans_ville(bord).all() or p.dans_rampe(bord, 2.0).any() or len(set(p.en_haut(bord).tolist())) > 1:
            return False
        if genre == "coeur":                                                    # au milieu des jardins, hors des potagers et des sentiers
            if jardin.en(jardin.carre, bord).min() < 0.35 or jardin.en(jardin.pas_sentier, bord).min() < 0.45 or jardin.en(jardin.arbres, bord).min() < 0.3:
                return False
            return bool(p.trottoir(bord).min() > 0.3 and min(h.distance(q[None])[0] for h in p.maisons) > r + 0.2 and p.rive(q[None])[0] > 3.4 + r)
        large = 0.80 if genre == "arete" else r + 0.40                          # une échine est longue et mince
        return bool(p.chaussee(_place(q, angle, (r + 0.55 if genre == "arete" else large) * tour[:, 0], large * tour[:, 1])).max() < 0.0)      # le rang de pavés tient dans la rue
    # Dans les rues : une plaque, une arête ou un cerne tous les quarante mètres environ.
    for essai in range(9000):
        r = p.rues[int(a.integers(0, len(p.rues)))]
        s = r.segments()
        u, v = s[int(a.integers(0, len(s)))]
        d = unitaire(v - u)
        q = u + d * a.uniform(0, np.hypot(*(v - u))) + np.array([-d[1], d[0]]) * a.uniform(-r.demi, r.demi) * 0.8
        k = ("plaque", "arete", "plaque", "cerne")[len(out) % 4]                # chacun son tour : on cherche jusqu'à trouver sa place
        t = (a.uniform(0.9, 1.7), a.uniform(0.55, 0.95)) if k == "plaque" else (a.uniform(1.5, 2.1), 0.36) if k == "arete" else (a.uniform(0.9, 1.6),) * 2
        g = math.atan2(d[1], d[0]) + (a.uniform(-0.9, 0.9) if k == "arete" else a.uniform(0, TAU))
        if libre(q, t[0], k, g):
            out.append((k, q, g, t))
        if len(out) > 34:
            break
    # Dans les cœurs d'îlot : des plaques plus grandes, que personne n'a eu à contourner.
    n = len(out)
    for essai in range(6000):
        q = np.array([a.uniform(-200, 200), a.uniform(-130, 130)])
        t = (a.uniform(1.3, 2.4), a.uniform(0.9, 1.6))
        if libre(q, t[0], "coeur"):
            out.append(("roche", q, a.uniform(0, TAU), t))
        if len(out) - n >= 20:
            break
    return tuple(out)


# ------------------------------------------------------------------------------------------------ la pose
def poser_affleurements(v):
    """`v` est le `Paveur` de sol.py."""
    a = np.random.default_rng(5150)
    for nom, c, angle in v.p.cotes():
        trace(v, c, angle, nom.endswith("Avenue"), a)
    for genre, c, angle, taille in emplacements():
        {"plaque": plaque, "roche": plaque, "arete": arete, "cerne": cerne}[genre](v, c, angle, taille, a, *(() if genre != "roche" else (True,)))
    v.nb_affleurements = len(emplacements())


def _nappe(v, P, N, uv, teintes, matiere, mousse=0.0, cache=None):
    """Une grille de sommets (i, j) posée telle quelle. P[n, m, 3], sens direct vu d'en haut quand i tourne et j sort ; `cache` : les rangs i enfouis."""
    v.f.matiere(matiere, mousse=mousse)
    pointe = P.shape[1] > 1 and np.ptp(P[:, 0], axis=0).max() < 1e-6                        # le premier rang tient en un point : un éventail le ferme
    i = np.arange(P.shape[0] - 1)
    if cache is not None:
        i = i[~(cache[:-1] & cache[1:])]
        if not len(i):
            return
    faces = [lambda A: np.stack([A[i, 0], A[i + 1, 1], A[i, 1]], 1)] if pointe else []
    j0 = 1 if pointe else 0
    if P.shape[1] - 1 > j0:
        ii, jj = (k.ravel() for k in np.meshgrid(i, np.arange(j0, P.shape[1] - 1), indexing="ij"))
        faces.append(lambda A: np.stack([A[ii, jj], A[ii + 1, jj], A[ii + 1, jj + 1], A[ii, jj + 1]], 1))
    for q in faces:
        Q, NN, U, T = q(P), q(N), q(uv), q(teintes)
        s = sum(np.cross(Q[:, k] - Q[:, 0], Q[:, k + 1] - Q[:, 0])[:, 2] for k in range(1, Q.shape[1] - 1)) < 0
        for A in (Q, NN, U, T):
            A[s] = A[s][:, ::-1]
        v.f.poser(Q, NN, U, teinte=np.clip(T, 0, 1))
    v.f.matiere(matiere, mousse=0.0)


def _plafonner(v, P):
    """Le relief d'un affleurement, là où le sol qu'il soulève est déjà haut, s'écrase doucement sous le plafond."""
    z = v.p.z(P[..., :2])
    h, s = P[..., 2] - z, 0.040
    P[..., 2] = z + np.where(h > s, s + (PLAFOND - s) * np.tanh((h - s) / (PLAFOND - s)), h)
    return P


def _normales(P):
    ferme = np.abs(P[0] - P[-1]).max() < 1e-9
    n = np.cross(np.gradient(np.concatenate([P[-2:-1], P, P[1:2]]), axis=0)[1:-1] if ferme else np.gradient(P, axis=0), np.gradient(P, axis=1))
    n = unitaire(np.where(n[..., 2:] < 0, -n, n) + np.array([0, 0, 1e-12]))
    return np.where(n[..., 2:] < 0.6, np.array([0, 0, 1.0]), n)                             # le relief est minime : une normale couchée vient d'une maille écrasée


def _bordure(v, L, dehors, large=0.36):
    """Le rang de pavés bleus dont les paveurs bordent le Titan : il tourne avec lui, et le dessin de la rue s'arrête là."""
    d = v.d
    if d == 2:
        return
    o, h, t = ((0.0, large, large + 0.045), (0.004, 0.013, -0.010), (0.40, 1.0, 0.36)) if d == 0 else ((0.0, large + 0.02), (0.008, 0.008), (0.76, 0.76))
    o, h, t = map(np.array, (o, h, t))
    P2 = L[:, None] + dehors[:, None] * o[None, :, None]
    z = _sol(v, P2) + h
    bas = v.p.chaussee(P2.reshape(-1, 2)).reshape(z.shape) > -0.02
    z = np.where(bas, v.p.z(P2) - 0.055, z)                                                 # au caniveau, le rang s'enfonce
    P = np.concatenate([P2, z[..., None]], -1)
    x = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P2[:, len(o) // 2], axis=0).T))])
    uv = np.stack(np.broadcast_arrays(x[:, None], o[None]), -1) * PAVE_FIN + (3.1 * L[0, 0] % 4, 1.7 * L[0, 1] % 4)
    var = 1 + 0.10 * np.sin(x * 2.3 + L[0, 0])[:, None, None]
    _nappe(v, P, np.broadcast_to((0.0, 0.0, 1.0), P.shape), uv, lineaire(PAVE_BLEU) * t[None, :, None] * var, "pave", 0.10, bas.all(1))


def _tour(Q):
    """Les normales, vers le dehors, d'un contour fermé dont le dernier point répète le premier."""
    q = Q[:-1]
    t = np.roll(q, -1, 0) - np.roll(q, 1, 0)
    n = unitaire(np.stack([t[:, 1], -t[:, 0]], 1))
    if np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]) < 0:
        n = -n
    return np.vstack([n, n[:1]])


def _place(c, angle, x, y):
    ca, sa = math.cos(angle), math.sin(angle)
    return np.stack([c[0] + x * ca - y * sa, c[1] + x * sa + y * ca], -1)


def _cernes(th, rho, taille, serre, dec):
    """La texture de carapace a des strates couchées : enroulée une seule fois autour du centre, elle fait de vrais cernes."""
    return np.stack(np.broadcast_arrays(th[:, None] / TAU * CARAPACE_M, rho[None] * (taille[0] + taille[1]) / 2 / serre * CARAPACE_M + dec), -1)


def _plaques(c, demi):
    """Les plaques tournantes que toucherait un os posé en travers de l'avenue."""
    return [q for q in PLAQUES if np.hypot(*(q - c)) < R_PLAQUE and demi > R_PLAQUE]


def trace(v, c, angle, avenue, a):
    """Au pied d'une paire de côtes, l'os traverse la rue sous le pavé : bombé près des trottoirs, usé et poli au milieu."""
    d = v.d
    demi = 8.05 if avenue else 4.45
    nu = (34, 12, 4)[d] if avenue else (16, 7, 3)[d]
    t = np.array(((0, 0.13, 0.5, 0.87, 1), (0, 0.5, 1), (0, 1))[d], float)
    x = np.linspace(-demi, demi, nu + 1)
    s = np.abs(x) / demi
    larg = (0.27 + 0.24 * s ** 2.4) * (1 if avenue else 0.72)
    phase = a.uniform(0, 9, 4)
    ondes = lambda k: 0.050 * np.sin(x * 1.9 + phase[k]) + (0.030 * np.sin(x * 4.3 + phase[k + 1]) if avenue else 0)
    w0, w1 = -larg - (ondes(0) if d == 0 else 0), larg + (ondes(2) if d == 0 else 0)
    y = w0[:, None] + (w1 - w0)[:, None] * t
    y = y + (0.16 * np.sin(x * 0.42 + phase[0]))[:, None] * (1 - s[:, None] ** 2)           # l'os n'est pas tiré au cordeau
    haut = 0.010 + 0.034 * s ** 2.0
    if avenue:                                                                              # les rails passent dedans, pas dessus
        for q in VOIES:
            haut = np.where(np.abs(x - q) < 0.95, np.minimum(haut, 0.0065), haut)
    X = np.repeat(x[:, None], y.shape[1], 1)
    enfoui = np.zeros(len(x), bool)
    for q in _plaques(c, demi) if avenue else ():                                           # il s'arrête net au cercle d'une plaque tournante, et repart de l'autre côté
        ex, ey = (q - c) @ (math.cos(angle), math.sin(angle)), (q - c) @ (-math.sin(angle), math.cos(angle))
        bord = np.sqrt(R_PLAQUE ** 2 - (y - ey) ** 2)
        bouts = []
        for k in (-1, 1):
            i = int(np.argmin(np.abs(x - ex - k * bord.mean())))
            X[i], X[i - k] = ex + k * bord[i], ex + k * (bord[i - k] - 0.16)
            haut[i] = min(haut[i], 0.009)
            bouts.append(i)
        enfoui[bouts[0] + 1:bouts[1]] = True
    P2 = _place(c, angle, X, y)
    if d == 0:                                                                              # le bord est un joint sombre, au ras des pavés
        prof = np.array([0.0, 0.80, 1.0, 0.80, 0.0])
        z = 0.004 + (haut[:, None] - 0.004) * prof
        ton = np.array([0.30, 0.86, 1.0, 0.90, 0.30]) * (0.90 + 0.10 * (1 - s))[:, None] * (1 + 0.07 * np.sin(x * 7.0 + phase[1]))[:, None]
    else:
        z = haut[:, None] * (np.array([0.5, 1.0, 0.5]) if d == 1 else 1.0) + (0.004 if d == 2 else 0.0)
        ton = np.broadcast_to(np.array([0.66, 0.94, 0.66]) if d == 1 else 0.80, y.shape)
    P = _plafonner(v, np.concatenate([P2, (_sol(v, P2) + z)[..., None]], -1))
    P[enfoui, :, 2] = v.p.z(P2[enfoui]) - 0.03
    N = _normales(P * (1, 1, 2.4 if d == 0 else 1.0))
    N[enfoui] = (0.0, 0.0, 1.0)
    _nappe(v, P, N, np.stack([X, y], -1) * 1.4, lineaire(IVOIRE) * np.clip(ton, 0, 1)[..., None], OS, 0.05, enfoui)
    # Un rang de pavés de chaque côté, coupé net aux voies, au cercle d'une plaque tournante et au caniveau.
    n, t = np.array([-math.sin(angle), math.cos(angle)]), np.array([math.cos(angle), math.sin(angle)])
    voisines = _plaques(c, demi) if avenue else ()
    for j, cote in ((0, -1.0), (-1, 1.0)):
        def interdit(q):
            f = [v.p.chaussee(q) + 0.05]
            if avenue:
                f.append(0.90 - np.abs(np.abs((q - c) @ t) - VOIES[1]))
            f += [R_PLAQUE + 0.12 - np.hypot(*(q + n * cote * e - o).T) for o in voisines for e in (0.0, 0.4)]
            return np.max(f, 0)
        for m in _troncons(P2[:, j], interdit):
            if np.hypot(*(m[-1] - m[0])) > 0.35:
                _bordure(v, m, np.tile(n * cote, (len(m), 1)))


def _troncons(L, interdit):
    """Les morceaux d'une ligne où `interdit` est négatif, coupés à la limite."""
    f = interdit(L)
    out, m = [], []
    for k in range(len(L)):
        if k and (f[k] < 0) != (f[k - 1] < 0):
            a, b = (L[k - 1], L[k]) if f[k - 1] < 0 else (L[k], L[k - 1])                # du permis vers l'interdit
            for _ in range(14):
                o = (a + b) / 2
                a, b = (o, b) if interdit(o[None])[0] < 0 else (a, o)
            m.append(a)
            if f[k] >= 0:
                out.append(np.array(m))
                m = []
        if f[k] < 0:
            m.append(L[k])
    return [q for q in out + [np.array(m)] if len(q) > 1]


def _sol(v, P):
    """Hauteur du sol fini, rue, caniveau, trottoir ou jardin."""
    s = P.shape[:-1]
    q = P.reshape(-1, 2)
    dc, ds = v.p.chaussee(q), v.p.trottoir(q)
    from .sol import z_bord, z_chaussee
    z = np.where(dc < 0, z_chaussee(dc), z_bord(dc, ds)) + v.p.z(q)
    jardin = ds > 0
    if jardin.any():
        z[jardin] = v.zh(q[jardin])
    return z.reshape(s)


def plaque(v, c, angle, taille, a, jardin=False):
    """Le dos d'une écaille de carapace : un hexagone adouci, des strates serrées d'un côté, un bord franc et l'autre qui s'enfonce."""
    d = v.d
    la, lb = taille
    sertie = la > 3.0                                                                       # celle de la Place de l'Heure
    rho = np.array(((0.0, 0.24, 0.44, 0.62, 0.79, 0.945, 1.0), (0.0, 0.55, 1.0), (0.0, 1.0))[d])
    if jardin and d == 0:
        rho = rho[[0, 2, 3, 4, 5, 6]]
    na = (24, 12, 8)[d]
    th = np.arange(na + 1) / na * TAU
    ph = a.uniform(0, TAU, 3)
    hexa = math.cos(TAU / 12) / np.cos(th % (TAU / 6) - TAU / 12)
    lobe = 0.66 * hexa + 0.38 * (1 + 0.13 * np.cos(2 * th + ph[0]) + 0.10 * np.cos(3 * th + ph[1]))
    lobe[-1] = lobe[0]
    glisse = 0.34 * (1 - rho)                                                               # le cœur des strates glisse vers le bord franc
    x = la * (rho[None] * (lobe * np.cos(th))[:, None] + glisse[None])
    y = lb * rho[None] * (lobe * np.sin(th))[:, None]
    P2 = _place(c, angle, x, y)
    base = _sol(v, P2)
    centre = _sol(v, np.asarray(c, float)[None])[0]
    haut = HAUT_MAX if jardin else 0.040
    franc = 0.5 + 0.5 * np.cos(th)[:, None]                                                 # 1 du côté franc, 0 où la plaque plonge
    pied = -0.012 if jardin else 0.011 if sertie else 0.004
    z = pied + (haut - pied) * (1 - rho[None] ** (2.2 + 4.0 * franc)) * (0.70 + 0.30 * franc)
    marche = np.zeros(len(rho))
    if d == 0:                                                                              # une marche par strate
        marche[1:-1] = np.where(np.arange(len(rho) - 2) % 2, 0.0035, -0.0035)
    t = rho[None] ** 3
    P = _plafonner(v, np.concatenate([P2, (centre * (1 - t) + base * t + z + marche)[..., None]], -1))
    ton = np.array(((1.0, 0.64, 1.0, 0.60, 0.97, 0.90, 0.28), (1.0, 0.86, 0.62), (0.90, 0.78))[d])       # une strate claire, une sombre
    if jardin and d == 0:
        ton = ton[[0, 2, 3, 4, 5, 6]]
    teinte = lineaire("#EAF6EF" if not jardin else "#E2EAD8") * (ton[None, :, None] * (0.93 + 0.07 * np.cos(th * 3 + ph[1]))[:, None, None])
    N = _normales(P * (1, 1, 3.0) + marche[None, :, None] * (0, 0, 9.0)) if d == 0 else _normales(P)      # quatre centimètres ne se liraient pas : la lumière les exagère
    _nappe(v, P, N, _cernes(th, rho, taille, 3.4 if not sertie else 5.0, a.uniform(0, 40)), teinte, "carapace", 0.30 if jardin else 0.05)
    if sertie:                                                                              # la ville l'a sertie comme une pierre
        v.filet(P2[:-1, -1], 0.10, 0.017 if d == 0 else 0.020, ferme=True)
    elif not jardin:
        _bordure(v, P2[:, -1], _tour(P2[:, -1]))


def arete(v, c, angle, taille, a):
    """L'échine : une file de vertèbres, à l'écart régulier, qui grandissent puis replongent sous le pavé."""
    d = v.d
    l, n = taille[0], 7
    courbe = a.uniform(-0.20, 0.20)
    axe = lambda x: courbe * l * (1 - (x / l) ** 2)
    # Le lit : une amande de terre et de mousse, que la rue contourne.
    na = (22, 12, 8)[d]
    th = np.arange(na + 1) / na * TAU
    x = np.array([0.0, 1.0]) * ((l + 0.18) * np.cos(th))[:, None]
    y = np.array([0.0, 1.0]) * (0.36 * np.sign(np.sin(th)) * np.abs(np.sin(th)) ** 0.8)[:, None] + axe(x)
    P2 = _place(c, angle, x, y)
    P = np.concatenate([P2, (_sol(v, P2) + (0.005 if d < 2 else 0.008))[..., None]], -1)
    _nappe(v, P, np.broadcast_to((0, 0, 1.0), P.shape), P2 * 1.3, np.broadcast_to(lineaire("#D8CDB4") * np.array([1.0, 0.62])[None, :, None], P.shape), "terre", 0.45)
    _bordure(v, P2[:, -1], _tour(P2[:, -1]), 0.30)
    if d == 2:
        return
    m = 8 if d == 0 else 4
    ta = np.arange(m + 1) / m * TAU
    # Chaque vertèbre : deux ailes en travers, une épaule, une crête en long qui penche vers la queue.
    creux = np.where(np.arange(m + 1) % 2, 0.60, 1.0) if d == 0 else np.ones(m + 1)
    ex, ey, ez = map(np.array, (((1.0, 0.62, 0.50), (1.0, 0.40, 0.0), (0.0, 0.76, 1.0)) if d == 0 else ((1.0, 0.5), (1.0, 0.0), (0.0, 1.0))))
    for k in range(n):
        u = (k + 0.5) / n * 2 - 1
        e = math.sqrt(1 - u * u) * (1 + 0.08 * math.sin(k * 2.3))
        lx, ly, h = 0.125 + 0.130 * e, 0.085 + 0.220 * e, 0.012 + 0.038 * e
        r = np.concatenate([creux[:, None], np.repeat(0.5 + 0.5 * creux[:, None], len(ex) - 1, 1)], 1)
        px = u * l + lx * (ex[None] * r * np.cos(ta)[:, None] - 0.40 * (1 - ex[None]))
        py = ly * ey[None] * r * np.sin(ta)[:, None]
        px = px - 0.16 * lx * np.abs(np.sin(ta))[:, None] * ey[None]                        # les ailes aussi
        Q2 = _place(c, angle, px, py + axe(u * l))
        P = _plafonner(v, np.concatenate([Q2, (_sol(v, Q2) + 0.002 + h * ez)[..., None]], -1))
        ton = np.array((0.36, 0.84, 1.0) if d == 0 else (0.60, 0.98))[None, :, None]
        _nappe(v, P, _normales(P * (1, 1, 1.6)), np.stack([px, py], -1) * 1.6, lineaire(IVOIRE) * np.broadcast_to(ton, (m + 1, len(ex), 1)), OS, 0.05)


def cerne(v, c, angle, taille, a):
    """Un anneau de croissance que les paveurs ont scié à fleur de rue et poli : un cœur d'os, des cernes décentrés, une écorce d'ivoire."""
    d = v.d
    r = taille[0]
    na = (24, 12, 8)[d]
    th = np.arange(na + 1) / na * TAU
    ph = a.uniform(0, TAU, 2)
    lobe = 1 + 0.06 * np.cos(2 * th + ph[0]) + 0.05 * np.cos(3 * th + ph[1])
    def anneau(rho):
        rho = np.asarray(rho, float)
        x = r * (rho[None] * (lobe * np.cos(th))[:, None] + 0.30 * (1 - rho[None]))
        y = r * 0.82 * rho[None] * (lobe * np.sin(th))[:, None]
        P2 = _place(c, angle, x, y)
        return rho, P2, np.concatenate([P2, (_sol(v, P2) + 0.005 + 0.009 * (1 - rho[None] ** 3))[..., None]], -1)
    haut = lambda P: np.broadcast_to((0.0, 0.0, 1.0), P.shape)
    if d == 2:                                                                              # de très loin, une pastille claire
        rho, P2, P = anneau((0.0, 1.0))
        return _nappe(v, P, haut(P), P2, np.broadcast_to(lineaire("#CFC3A6"), P.shape), OS)
    rho, P2, P = anneau((0.13, 0.38, 0.64, 0.86) if d == 0 else (0.13, 0.86))
    ton = np.array((0.70, 1.0, 0.70, 0.96) if d == 0 else (0.90, 0.86))[None, :, None]
    _nappe(v, P, haut(P), _cernes(th, rho, (r, r * 0.82), 2.0, a.uniform(0, 40)), lineaire("#FFF1D8") * np.broadcast_to(ton, P.shape[:2] + (1,)), "carapace")
    for rr, tt in (((0.0, 0.13), (1.0, 0.86)), ((0.86, 0.955, 1.0) if d == 0 else (0.86, 1.0), (0.84, 1.0, 0.30) if d == 0 else (0.90, 0.80))):
        rho, P2, P = anneau(rr)
        _nappe(v, P, haut(P), P2 * 1.3, lineaire(IVOIRE) * np.broadcast_to(np.array(tt)[None, :, None], P.shape[:2] + (1,)), OS)
    _bordure(v, P2[:, -1], _tour(P2[:, -1]))
    if d == 0:                                                                              # des fentes de séchage, du cœur vers l'écorce
        Q, H = [], []
        for k in range(4):
            i = int(a.integers(0, na))
            _, q2, q = anneau((0.17, a.uniform(0.55, 0.84)))
            u, w = q[i, 0], q[i, 1]
            n = unitaire(np.array([-(w - u)[1], (w - u)[0]])) * a.uniform(0.006, 0.012)
            Q.append(np.array([u[:2], w[:2] - n, w[:2] + n])), H.append(max(u[2], w[2]) + 0.002)
        v.plats(np.array(Q), np.array(H), lineaire("#4E4032"), leve=0.0)
