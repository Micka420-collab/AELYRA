"""La peau du visage : relief, couleur et reflets, peints une seule fois pour tous les visages.

La tête moyenne sert de support. Les pores, les rides, les rougeurs et les ombres de barbe sont posés sur elle, puis
suivent n'importe quel visage par les coordonnées de texture. La couleur n'est pas une teinte fixe : c'est ce que la
mélanine et le sang absorbent en plus ou en moins. Le jeu la multiplie par la teinte choisie, du plus clair au plus sombre.

Images produites, par tuile (visage, crâne) :
  M    absorption relative, 0,5 = la teinte choisie telle quelle (linéaire)
  N    relief, convention DirectX
  NA   relief des rides de l'âge, à mélanger selon le curseur
  RCEO rugosité, creux (spéculaire), épaisseur (lumière à travers), occlusion
  Z    masques : rougeur, rousseur, barbe, hâle
"""
from __future__ import annotations

import numpy as np

from personnages import bruits

from .grain import piqures, sillons, taches
from .visage import REPERES, lisse



def fbm(p, frequence, octaves, graine):
    """Bruit lisse, `frequence` en motifs par centimètre."""
    return bruits.fbm(p, 1.0 / frequence, octaves, graine)


def cretes(p, frequence, octaves, graine):
    return bruits.cretes(p, 1.0 / frequence, octaves, graine)


# absorption par unité : le sang mange le vert et le bleu, la mélanine mange surtout le bleu
SANG = np.array([0.10, 0.60, 0.46])
MELANINE = np.array([0.42, 0.74, 1.05])


class Toile:
    """Une tuile de texture de la tête moyenne : position, normale et échelle de chaque pixel."""

    def __init__(self, v, quads, uvquads, vt, taille, tuile=0, debord=2.0):
        from personnages.cuisson import _balaye

        q, qu = np.asarray(quads), np.asarray(uvquads)
        tri = np.concatenate([q[:, [0, 1, 2]], q[q[:, 3] >= 0][:, [0, 2, 3]]])
        tru = np.concatenate([qu[:, [0, 1, 2]], qu[q[:, 3] >= 0][:, [0, 2, 3]]])
        cle, inv = np.unique(np.column_stack([tri.ravel(), tru.ravel()]), axis=0, return_inverse=True)
        t = inv.reshape(-1, 3)
        self.sommets, self.uv, self.t = cle[:, 0], vt[cle[:, 1]] - [tuile, 0], t
        p = v[self.sommets]
        # normales lissées sur les sommets d'origine, pour ne pas voir la couture
        n0 = np.zeros_like(v)
        c = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]])
        for k in range(3):
            np.add.at(n0, tri[:, k], c)
        n = n0[self.sommets]
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        # échelle locale : combien de centimètres pour une unité de u et de v
        a, b = p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]
        ua, ub = self.uv[t[:, 1]] - self.uv[t[:, 0]], self.uv[t[:, 2]] - self.uv[t[:, 0]]
        det = ua[:, 0] * ub[:, 1] - ua[:, 1] * ub[:, 0]
        det = np.where(np.abs(det) < 1e-12, 1e-12, det)
        du = (a * ub[:, 1:2] - b * ua[:, 1:2]) / det[:, None]
        dv = (b * ua[:, 0:1] - a * ub[:, 0:1]) / det[:, None]
        aire = np.linalg.norm(np.cross(a, b), axis=1)
        e = np.zeros((len(p), 2))
        s = np.zeros(len(p))
        for k in range(3):
            np.add.at(e, t[:, k], np.column_stack([np.linalg.norm(du, axis=1), np.linalg.norm(dv, axis=1)]) * aire[:, None])
            np.add.at(s, t[:, k], aire)
        e /= s[:, None]
        self.taille = taille
        tr = np.full((taille, taille), -1, np.int64)
        ba = np.zeros((taille, taille, 3))
        _balaye(self.uv.astype(float), t, taille, tr, ba, debord)
        self.plein = tr >= 0
        self.ij = np.nonzero(self.plein)
        k, w = tr[self.plein], ba[self.plein]
        self.k, self.w = k, w.astype(np.float32)
        self.P = self.porte(p).astype(np.float32)
        n = self.porte(n)
        self.N = (n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)).astype(np.float32)
        self.echelle = self.porte(e).astype(np.float32)
        self.UV = self.porte(self.uv).astype(np.float32)

    def porte(self, x):
        """Une valeur par sommet de la tuile, portée à chaque pixel."""
        x = np.asarray(x)
        y = x[self.t[self.k]]
        w = self.w if x.ndim == 1 else self.w[..., None]
        return (y * w).sum(1)

    def image(self, x, fond=0.0):
        x = np.asarray(x)
        im = np.full((self.taille, self.taille) + x.shape[1:], fond, np.float32)
        im[self.ij] = x
        return im

    def lit(self, im):
        return im[self.ij]

    def relief(self, h):
        """Normale en espace tangent (x vers +u, y vers +v) d'une hauteur en centimètres."""
        from personnages.cuisson import etale

        im = etale(self.image(h), self.plein, 6)
        gu = np.zeros_like(im)
        gv = np.zeros_like(im)
        gu[:, 1:-1] = (im[:, 2:] - im[:, :-2]) * 0.5 * self.taille
        gv[1:-1] = (im[2:] - im[:-2]) * 0.5 * self.taille
        e = np.maximum(self.echelle, 1e-3)
        n = np.column_stack([-self.lit(gu) / e[:, 0], -self.lit(gv) / e[:, 1], np.ones(len(e), np.float32)])
        return n / np.linalg.norm(n, axis=1, keepdims=True)


def preleve(im, uv):
    """Valeur d'une image (lignes comptées depuis le bas) aux coordonnées données, entre quatre pixels."""
    h, l = im.shape[:2]
    x, y = np.clip(uv[:, 0] * l - .5, 0, l - 1.001), np.clip(uv[:, 1] * h - .5, 0, h - 1.001)
    i, j = y.astype(np.int64), x.astype(np.int64)
    a, b = (y - i).astype(np.float32), (x - j).astype(np.float32)
    if im.ndim == 3:
        a, b = a[:, None], b[:, None]
    return (im[i, j] * (1 - b) + im[i, j + 1] * b) * (1 - a) + (im[i + 1, j] * (1 - b) + im[i + 1, j + 1] * b) * a


def courbe(points, pas=0.002):
    """Courbe lisse (Catmull-Rom) par des points (u, v)."""
    p = np.asarray(points, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    s = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1:i + 3]
        t = np.linspace(0, 1, max(4, int(np.linalg.norm(c - b) / pas)), endpoint=False)[:, None]
        s.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.vstack(s + [p[-2:-1]])


def miroir(c):
    return np.asarray(c, float) * [-1, 1] + [1, 0]


# ---- où courent les rides, en coordonnées de la tuile du visage (moitié gauche de l'image) ----------------
# (courbe, demi-largeur en cm, profondeur à trente ans, profondeur à soixante-dix ans, effilement des bouts)
RIDES = {
    "sillon_nez_bouche": ([(.418, .590), (.396, .552), (.376, .497), (.364, .447), (.363, .405)], .13, .011, .075, .25),
    "amertume": ([(.384, .433), (.375, .400), (.371, .362), (.374, .335)], .11, .003, .045, .35),
    "cerne": ([(.411, .700), (.386, .678), (.349, .666), (.312, .671)], .17, .010, .050, .35),
    "sous_oeil_1": ([(.396, .701), (.366, .697), (.332, .698), (.306, .706)], .035, .0035, .012, .4),
    "sous_oeil_2": ([(.390, .692), (.362, .686), (.330, .687), (.300, .697)], .04, .0025, .013, .4),
    "sous_oeil_3": ([(.380, .682), (.352, .675), (.322, .679)], .045, .0012, .012, .5),
    "patte_1": ([(.303, .727), (.276, .745), (.248, .768)], .042, .0022, .020, .55),
    "patte_2": ([(.300, .721), (.270, .730), (.236, .742)], .042, .0030, .024, .55),
    "patte_3": ([(.300, .714), (.268, .713), (.232, .712)], .042, .0032, .024, .55),
    "patte_4": ([(.303, .707), (.272, .696), (.240, .683)], .042, .0025, .020, .55),
    "patte_5": ([(.309, .699), (.283, .680), (.258, .660)], .042, .0012, .016, .6),
    "lion": ([(.476, .768), (.473, .790), (.478, .815)], .055, .0035, .030, .5),
    "pont": ([(.470, .750), (.5, .744), (.530, .750)], .055, .0020, .018, .5),
    "front_1": ([(.345, .846), (.40, .853), (.45, .848), (.5, .844), (.55, .848), (.60, .853), (.655, .846)], .065, .0030, .026, .25),
    "front_2": ([(.335, .868), (.40, .876), (.45, .871), (.5, .866), (.55, .871), (.60, .876), (.665, .868)], .07, .0035, .030, .25),
    "front_3": ([(.35, .892), (.41, .898), (.46, .893), (.5, .889), (.54, .893), (.59, .898), (.65, .892)], .07, .0025, .026, .3),
    "front_4": ([(.38, .915), (.44, .919), (.5, .912), (.56, .919), (.62, .915)], .07, .0012, .018, .4),
    "menton": ([(.452, .342), (.476, .334), (.5, .331), (.524, .334), (.548, .342)], .09, .006, .020, .4),
    "cou_1": ([(.20, .150), (.32, .122), (.42, .112), (.5, .109), (.58, .112), (.68, .122), (.80, .150)], .085, .0060, .030, .2),
    "cou_2": ([(.22, .088), (.34, .068), (.5, .060), (.66, .068), (.78, .088)], .085, .0040, .026, .25),
}
SEULES = {"pont", "front_1", "front_2", "front_3", "front_4", "menton", "cou_1", "cou_2"}  # déjà d'un bord à l'autre
POURTOUR = [(.440, .516), (.452, .522), (.466, .526), (.480, .528)]  # petites rides verticales au-dessus de la lèvre


class Peau:
    def __init__(self, visage, graine=11):
        self.V = visage
        self.graine = graine
        v = visage.v0
        self.petite = Toile(v, visage.f[:9230], visage.fuv[:9230], visage.vt, 1024, 0)
        self.im_P = self.petite.image(self.petite.P)

    def sur(self, uv):
        """Le point de la surface sous une coordonnée de la tuile du visage."""
        return preleve(self.im_P, np.asarray(uv, float)).astype(float)

    # ---- zones -----------------------------------------------------------------------------
    @staticmethod
    def boule(P, centre, r0, r1, deux=True, aplati=(1, 1, 1)):
        a = np.asarray(aplati)
        d = np.linalg.norm((P - centre) * a, axis=1)
        if deux:
            d = np.minimum(d, np.linalg.norm((P - np.asarray(centre) * [-1, 1, 1]) * a, axis=1))
        return (1 - lisse(d, r0, r1)).astype(np.float32)

    def pres(self, P, points, r0, r1):
        """1 sur la courbe, 0 au-delà de r1."""
        from scipy.spatial import cKDTree

        d, _ = cKDTree(points).query(P, distance_upper_bound=r1 * 1.02, workers=-1)
        return (1 - lisse(np.minimum(d, r1), r0, r1)).astype(np.float32)

    def dans(self, toile, contour, doux_cm):
        """Intérieur d'un contour dessiné sur la tuile du visage, bord adouci (en cm)."""
        import cv2

        if not self._visage:
            return np.zeros(len(toile.UV), np.float32)
        n = 2048
        im = np.zeros((n, n), np.uint8)
        for c in contour:
            cv2.fillPoly(im, [np.round(np.asarray(c) * n * 16 - 8).astype(np.int32)], 255, lineType=cv2.LINE_AA, shift=4)
        f = im.astype(np.float32) / 255
        s = doux_cm * 138.5 / 4096 * n
        if s > 0.3:
            f = cv2.GaussianBlur(f, (0, 0), s)
        return preleve(f, toile.UV).astype(np.float32)

    def zones(self, T, visage=True):
        self._visage = visage
        P = T.P
        x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
        g = self.graine
        q = P + 0.35 * np.column_stack([fbm(P, 0.45, 2, g + k) for k in range(3)])  # des frontières qui ondulent
        b = self.boule
        Z = {}
        Z["front"] = (lisse(q[:, 2], 6.0, 7.2) * (1 - lisse(q[:, 2], 11.0, 13.0)) * (1 - lisse(np.abs(q[:, 0]), 5.2, 6.8)) * (1 - lisse(y, -6.5, -3.5))).astype(np.float32)
        nez = np.maximum.reduce([b(q, (0, -12.5, .6), .9, 1.9), b(q, (0, -11.6, 2.0), .7, 1.5, aplati=(1, 1, .7)), b(q, (1.15, -11.3, -.5), .6, 1.15)])
        Z["nez"] = nez
        Z["aile"] = b(q, (1.35, -11.1, -.55), .25, .75)
        Z["joue"] = b(q, (3.7, -9.6, -.1), 1.0, 2.9) * (1 - .6 * nez)
        Z["pommette"] = b(q, (4.6, -9.0, 1.4), .8, 2.6)
        Z["menton"] = b(q, (0, -11.1, -6.3), .9, 2.2)
        Z["oreille"] = (lisse(x, 7.1, 7.6) * lisse(z, -3.0, -2.0) * (1 - lisse(z, 4.6, 5.6)) * lisse(y, -4.6, -3.6)).astype(np.float32)
        Z["cou"] = (1 - lisse(z + .42 * (y + 10.0), -9.2, -7.6)).astype(np.float32)
        Z["cou"] = np.where(z < -9.5, 1.0, Z["cou"] * lisse(y, -9.8, -6.5)).astype(np.float32)
        Z["paupiere_h"] = self.dans(T, [self._paupiere(haut=True), miroir(self._paupiere(haut=True))], .10)
        Z["paupiere_b"] = self.dans(T, [self._paupiere(haut=False), miroir(self._paupiere(haut=False))], .16)
        Z["levre"] = self.dans(T, [self._levres()], .035)
        Z["levre_large"] = self.dans(T, [self._levres(1.18)], .22)
        bord = np.vstack([self._bord_oeil(), miroir(self._bord_oeil())])
        Z["cil"] = self.pres(P, self.sur(bord), .03, .17) if visage else np.zeros(len(P), np.float32)
        Z["coin"] = b(P, self.sur([(.404, .7145)])[0], .06, .30)
        Z["barbe"] = self._barbe(T, q)
        Z["sourcil"] = self.dans(T, [self._sourcil(), miroir(self._sourcil())], .12)
        Z["narine"] = b(P, (.75, -11.2, -1.15), .12, .5)
        return Z

    def _bord_oeil(self):
        return courbe([(.404, .7145), (.385, .7205), (.368, .7235), (.345, .7235), (.326, .7215), (.313, .7185), (.326, .7125), (.345, .7105), (.368, .7105), (.385, .7115), (.404, .7145)])

    def _paupiere(self, haut):
        if haut:
            return courbe([(.408, .716), (.385, .722), (.355, .725), (.325, .722), (.306, .717), (.300, .728), (.318, .742), (.350, .749), (.385, .744), (.408, .731), (.408, .716)])
        return courbe([(.410, .713), (.385, .710), (.355, .709), (.325, .711), (.306, .716), (.300, .704), (.318, .688), (.350, .678), (.388, .682), (.413, .700), (.410, .713)])

    def _levres(self, grand=1.0):
        # le contour extérieur : arc de Cupidon en haut, plein en bas
        g = np.array([(.388, .443), (.405, .470), (.424, .4905), (.447, .5035), (.469, .5125), (.485, .5125), (.5, .5085)])
        d = np.array([(.5, .358), (.472, .360), (.444, .3655), (.420, .379), (.402, .405), (.388, .443)])
        h = np.vstack([g, miroir(g)[::-1][1:]])
        bas = np.vstack([miroir(d)[::-1], d[1:]])
        c = np.vstack([courbe(h), courbe(bas)])
        m = np.array([.5, .440])
        return m + (c - m) * grand

    def _sourcil(self):
        return courbe([(.462, .795), (.430, .812), (.380, .826), (.325, .823), (.285, .806), (.262, .789), (.290, .799), (.335, .808), (.385, .807), (.430, .795), (.458, .786), (.462, .795)])

    def _barbe(self, T, q):
        """Là où la barbe pousse, dessinée sur la tuile : pattes, mâchoire, moustache, menton, haut du cou."""
        j = [(.150, .665), (.186, .665), (.205, .600), (.235, .548), (.290, .508), (.345, .490), (.372, .505), (.392, .532), (.425, .543), (.470, .535), (.5, .528)]
        bas = [(.5, .105), (.42, .115), (.32, .145), (.22, .215), (.165, .33), (.150, .47), (.150, .665)]
        g = np.vstack([courbe(j), courbe(bas)])
        d = miroir(g)[::-1]
        b = self.dans(T, [g, d], .28)
        creux = self.dans(T, [[(.452, .352), (.5, .344), (.548, .352), (.53, .318), (.5, .311), (.47, .318)]], .18)  # sous la lèvre
        cote = self.dans(T, [[(.395, .365), (.435, .345), (.440, .315), (.405, .320)], miroir([(.395, .365), (.435, .345), (.440, .315), (.405, .320)])], .16)
        b = b * (1 - .10 * creux) * (1 - .35 * cote)
        return (b * (1 - self.dans(T, [self._levres(1.06)], .06))).astype(np.float32)

    # ---- rides -------------------------------------------------------------------------------
    def rides(self, T, profondeur):
        """Hauteur (cm) des rides ; `profondeur` choisit la colonne : 0 à trente ans, 1 à soixante-dix."""
        from scipy.spatial import cKDTree

        P = T.P.astype(float)
        g = self.graine
        h = np.zeros(len(P), np.float32)
        tremble = 0.05 * np.column_stack([fbm(P, 1.6, 3, g + 50 + k) for k in range(3)])
        vif = 0.62 + 0.55 * fbm(P, 1.1, 3, g + 60)
        liste = []
        for nom, (pts, l, d30, d70, effile) in RIDES.items():
            liste.append((pts, l, (d30, d70)[profondeur], effile))
            if nom not in SEULES:
                liste.append((miroir(pts), l, (d30, d70)[profondeur] * (.86 if g % 2 else 1.1), effile))
        for u, w in POURTOUR:
            for s in (1, -1):
                a = .5 + s * (u - .5)
                liste.append(([(a, w - .004), (a + s * -.0015, w + .018), (a + s * -.004, w + .036)], .03, (.0006, .013)[profondeur], .6))
        for pts, l, d, effile in liste:
            c = self.sur(courbe(pts))
            if not np.isfinite(c).all() or d <= 0:
                continue
            e, i = cKDTree(c).query(P + tremble, distance_upper_bound=l * 5, workers=-1)
            m = np.isfinite(e)
            if not m.any():
                continue
            s = i[m] / (len(c) - 1)
            bout = lisse(s, 0, effile) * lisse(1 - s, 0, effile)
            t = e[m] / l
            # un sillon en V adouci, et un bourrelet de chaque côté
            forme = -np.exp(-np.sqrt(t * t + .04) * 1.9) * 1.25 + .30 * np.exp(-((t - 1.9) / .95) ** 2)
            h[m] += (d * forme * bout * np.clip(vif[m], .15, 1.3)).astype(np.float32)
        return h

    # ---- orientation des sillons fins ----------------------------------------------------------
    def _sens(self, T, Z):
        """Direction des lignes de la peau : horizontale au front et au cou, oblique sur la joue, en rayons au coin de l'œil."""
        P = T.P
        s = np.sign(P[:, 0])
        D = np.zeros_like(P)
        D[:, 0] = 1.0
        joue = np.maximum(Z["joue"], Z["pommette"])[:, None]
        D = D * (1 - joue) + joue * np.column_stack([.55 * s, .2 * np.ones(len(P)), -.8 * np.ones(len(P))])
        oeil = self.sur([(.313, .7185)])[0]
        r = P - oeil * np.column_stack([-s, np.ones(len(P)), np.ones(len(P))])
        r /= np.maximum(np.linalg.norm(r, axis=1, keepdims=True), .05)
        w = self.boule(P, oeil, .5, 1.9)[:, None]
        D = D * (1 - w) + w * r
        D -= (D * T.N).sum(1, keepdims=True) * T.N
        return (D / np.maximum(np.linalg.norm(D, axis=1, keepdims=True), 1e-4)).astype(np.float32)

    # ---- tout ensemble ---------------------------------------------------------------------------
    def peint(self, taille=2048, tuile="visage", occlusion=None):
        V = self.V
        (fa, fb), t = {"visage": ((0, 9230), 0), "crane": ((9230, 14034), 1)}[tuile]
        T = Toile(V.v0, V.f[fa:fb], V.fuv[fa:fb], V.vt, taille, t)
        P, N, g = T.P, T.N, self.graine
        Z = self.zones(T, tuile == "visage")
        un = np.ones(len(P), np.float32)
        mouille = np.zeros(len(P), np.float32)
        if tuile == "crane":  # bouche et orbites : muqueuse, pas de grain
            k = T.k
            nbt = np.concatenate([np.arange(fa, fb), np.arange(fa, fb)[V.f[fa:fb, 3] >= 0]])
            mouille = (nbt[k] >= 11144).astype(np.float32)
        peau = (1 - Z["levre"]) * (1 - mouille)

        def zone(**k):
            r = np.full(len(P), k.pop("sinon", 0.0), np.float32)
            for n, x in k.items():
                r = r * (1 - Z[n]) + x * Z[n]
            return r

        # -- relief
        dens = zone(sinon=.34, cou=.28, front=.55, pommette=.5, joue=.72, menton=.66, nez=.88, aile=.95, oreille=.10, paupiere_h=.0, paupiere_b=.05, levre=0.) * peau
        ray = zone(sinon=.0085, cou=.0095, front=.0095, pommette=.0105, joue=.0130, menton=.0125, nez=.0150, aile=.0185, oreille=.008)
        prof = zone(sinon=.0036, cou=.0036, front=.0046, pommette=.0058, joue=.0080, menton=.0070, nez=.0088, aile=.0110, oreille=.0015)
        pore = np.maximum(piqures(P, N, .070, dens, ray, g + 1), .8 * piqures(P, N, .046, dens * .6, ray * .62, g + 2))
        D = self._sens(T, Z)
        tire = zone(sinon=1.5, cou=2.1, front=2.0, pommette=1.7, paupiere_h=2.6, paupiere_b=2.4, nez=1.05)
        fin = sillons(P, N, D, .052, tire, g + 3)
        moyen = sillons(P, N, D, .125, tire, g + 4)
        f_fin = zone(sinon=.0022, cou=.0026, front=.0024, pommette=.0024, joue=.0022, nez=.0010, oreille=.0008, paupiere_h=.0024, paupiere_b=.0024) * peau
        f_moy = zone(sinon=.0016, cou=.0032, front=.0018, pommette=.0020, joue=.0014, nez=.0003, oreille=.0004, paupiere_h=.0028, paupiere_b=.0024, menton=.0012) * peau
        h = -prof * pore * peau
        h += f_fin * (np.minimum(fin, .5) * 2 - 1) + f_moy * (np.minimum(moyen, .45) / .45 - 1)
        h += .0010 * fbm(P, 22.0, 3, g + 5) * peau + .0055 * fbm(P, 1.9, 3, g + 6) * (1 - Z["levre"]) + .0026 * fbm(P, 5.5, 2, g + 7) * peau
        # follicules : sur la barbe, chaque poil soulève un peu la peau
        h += .0022 * piqures(P, N, .085, .55 * Z["barbe"], .016 * un, g + 8) * peau
        # lèvres : plis verticaux, serrés au milieu, qui fourchent
        if tuile == "visage":
            a = np.column_stack([P[:, 0] * 1.0, P[:, 1] * .22, P[:, 2] * .13]) + .05 * np.column_stack([fbm(P, 3.0, 2, g + 9), un * 0, un * 0])
            pli = cretes(a, 7.5, 3, g + 10)
            pli2 = cretes(a, 15.0, 2, g + 11)
            h += Z["levre"] * (.0200 * (pli - .5) + .0090 * (pli2 - .5) + .0016 * fbm(P, 30.0, 2, g + 12))
            # le liseré des lèvres : une arête fine et pâle
            ourlet = np.clip(Z["levre"] * (1 - Z["levre"]) * 4, 0, 1)
            h += .010 * ourlet
        h30 = h + self.rides(T, 0)
        h70 = self.rides(T, 1) + .010 * (np.minimum(moyen, .45) / .45 - 1) * zone(sinon=.25, cou=.9, joue=.5, pommette=.6, paupiere_b=.7, front=.35) * peau
        NB, NA = T.relief(h30), T.relief(h70)

        # -- couleur : ce que le sang et la mélanine absorbent en plus
        sang = zone(sinon=0., front=-.03, pommette=.09, joue=.12, menton=.07, nez=.17, aile=.30, oreille=.26, cou=-.05, paupiere_h=.10, paupiere_b=.09)
        sang += .55 * Z["cil"] + .8 * Z["coin"] + .5 * Z["narine"] + .10 * Z["levre_large"] * (1 - Z["levre"])
        sang += (.34 * fbm(P, .9, 3, g + 20) + .26 * fbm(P, 3.5, 3, g + 21) + .12 * fbm(P, 12.0, 2, g + 22)) * peau * (1 + Z["joue"] + Z["nez"])
        mel = zone(sinon=0., front=.05, joue=-.02, nez=.0, cou=.03, oreille=-.03, paupiere_h=.15, paupiere_b=.12, menton=.03)
        mel += (.24 * fbm(P, .5, 3, g + 23) + .17 * fbm(P, 2.4, 3, g + 24) + .08 * fbm(P, 9.0, 2, g + 25)) * peau
        grain = taches(P, N, 1.55, .10 * un * peau * (1 - Z["nez"]), .035, .085, g + 26, .3)
        mel += 1.15 * grain
        # le fond des pores retient l'ombre ; sur le nez, un point de sébum
        mel += pore * zone(sinon=.14, joue=.24, nez=.42, aile=.55, menton=.28, front=.16) * peau
        sang += pore * .12 * peau
        if tuile == "visage":
            sang += Z["levre"] * (.52 + .26 * (1 - pli) + .10 * fbm(P, 2.5, 2, g + 27))
            mel += Z["levre"] * (.08 + .14 * (1 - pli))
            sang -= .25 * ourlet
            mel -= .14 * ourlet
        # petites veines éclatées près des ailes du nez
        veine = np.clip(1 - np.abs(fbm(P, 3.4, 4, g + 28)) * 16, 0, 1) * Z["aile"]
        sang += .22 * veine
        sang += 1.15 * mouille
        M = np.exp(-(sang[:, None] * SANG + mel[:, None] * MELANINE)).astype(np.float32)

        # -- reflets
        rug = zone(sinon=.50, cou=.55, front=.41, pommette=.47, joue=.50, menton=.45, nez=.36, aile=.35, oreille=.50, paupiere_h=.43, paupiere_b=.45, levre=.33)
        rug += .05 * fbm(P, 2.2, 3, g + 30) + .03 * fbm(P, 9.0, 2, g + 31) + .12 * pore * peau + .05 * (1 - np.minimum(fin, .5) * 2) * peau
        rug = rug * (1 - .45 * Z["cil"]) * (1 - .5 * Z["coin"])
        rug = np.where(mouille > 0, .22, rug)
        creux = 1 - .65 * pore * peau - .22 * (1 - np.minimum(moyen, .45) / .45) * peau
        if tuile == "visage":
            creux -= Z["levre"] * .35 * (1 - pli)
        creux = np.clip(creux * (1 - .7 * Z["narine"]), 0, 1)
        ep = zone(sinon=.08, oreille=.95, aile=.35, nez=.18, paupiere_h=.45, paupiere_b=.3, levre=.35)
        ao = un if occlusion is None else occlusion(T)
        RCEO = np.column_stack([np.clip(rug, .05, 1), creux, ep, ao]).astype(np.float32)
        rousseur = np.maximum(taches(P, N, .30, zone(sinon=.15, nez=.62, pommette=.66, joue=.50, front=.28, cou=.05, levre=0., paupiere_h=.1) * peau, .018, .062, g + 40),
                              .7 * taches(P, N, .17, zone(sinon=.1, nez=.5, pommette=.5, joue=.35) * peau, .010, .030, g + 41))
        hale = zone(sinon=.30, front=.9, nez=1., pommette=.95, joue=.55, menton=.4, oreille=.7, cou=.05, paupiere_h=.2, paupiere_b=.35)
        hale = np.clip(hale + .15 * fbm(P, 1.0, 3, g + 42), 0, 1) * peau
        rouge = np.clip(zone(sinon=.05, nez=.8, aile=1., joue=.75, pommette=.55, oreille=.8, menton=.3, front=.12, cou=.1) + .25 * fbm(P, 2.0, 3, g + 43), 0, 1) * peau
        ZM = np.column_stack([rouge, rousseur, Z["barbe"] * peau, hale]).astype(np.float32)
        self.derniere = {"T": T, "Z": Z, "pore": pore, "h": h30}
        return {"M": M, "N": NB, "NA": NA, "RCEO": RCEO, "Z": ZM}, T


def images(maps, T, marge=16):
    """Octets prêts à écrire, lignes du haut vers le bas."""
    from personnages.cuisson import etale, octets

    def im(x):
        return octets(etale(T.image(x), T.plein, marge))[::-1]

    dx = lambda n: np.column_stack([n[:, 0], -n[:, 1], n[:, 2]]) * .5 + .5  # noqa: E731  vert vers le bas
    return {"M": im(maps["M"] * .5), "N": im(dx(maps["N"])), "NA": im(dx(maps["NA"])), "RCEO": im(maps["RCEO"]), "Z": im(maps["Z"])}


__all__ = ["Peau", "Toile", "images", "REPERES", "SANG", "MELANINE"]
