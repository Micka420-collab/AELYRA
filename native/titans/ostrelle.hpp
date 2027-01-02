// Ostrelle, la ville-gare : 1 560 m de tortue, de pangolin et de vieux bœuf. Le champ de distance de ses trois pièces.
//
//   dos      carapace en dix bandes, collerette, crête, faîtières et lames : rigide
//   corps    la peau d'un seul tenant : ventre, cou, tête, six pattes, queue
//   plaques  casque, bec, cornes, colliers du cou, anneaux de queue, balancier, genouillères, griffes, yeux
//
// Repère : x vers la tête, y vers bâbord, z vers le haut, mètres, origine au sol sous la grand-place.
// `niveau` : 0 les masses, 1 le relief du maillage (jusqu'à 2 m), 2 le grain de la cuisson (jusqu'à 0,5 m).
#pragma once
#include "champ.hpp"

#include <string>

namespace titan::ostrelle {

enum Matiere : uint8_t { CARAPACE = 0, PEAU = 1, CORNE = 2, SEVE = 3, OEIL = 4 };

// Ce que le champ sait d'un point de la surface, pour la couleur et les masques.
struct Trait {
    Matiere matiere = CARAPACE;
    float creux = 0;        // 0 à 1 : fond de sillon, sous une lèvre
    float marche = 0;       // 0 à 1 : contremarche d'une strate
    float bord = 0;         // 0 à 1 : tranche ou lèvre
    float seve = 0;         // 0 à 1 : sève à nu
    float mousse = 0;       // 0 à 1 : replat où la terre se garde
    float teinte = 0;       // -1 à 1 : dérive de couleur propre à la plaque
    float bout = 0;         // 0 à la base, 1 à la pointe : corne et lames
    float ventre = 0;       // 0 à 1 : peau claire du dessous
    float use = 0;          // 0 à 1 : éraflure, casse
    float couche = 0;       // 0 à 1 : joint entre deux feuillets de la tranche
    float palier = 0;       // 0 à 1 : carapace usée à plat, les anneaux de pousse affleurent
    float anneau = 0;       // -1 à 1 : une bonne ou une mauvaise saison ; chaque strate a sa teinte
    int piece = 0;
};

// ================================================================ constantes de la ville et de la marche
constexpr float VILLE_A = 208, VILLE_B = 150, PONT = 407.5f, TERRASSE = 419.5f;

inline float puiss45(float x) { const float x2 = x * x, x4 = x2 * x2; return x4 * std::sqrt(x); }
inline float puiss35(float x) { const float x2 = x * x; return x2 * x * std::sqrt(x); }

// Distance signée au bord du plateau (superellipse d'exposant 4,5), au premier ordre.
inline float plateau(float x, float y) {
    const float a = std::fabs(x) / VILLE_A, b = std::fabs(y) / VILLE_B;
    const float s = puiss45(a) + puiss45(b);
    if (s < 1e-6f) return -VILLE_B;
    const float f = std::exp2(std::log2(s) * (1 / 4.5f));
    const float gx = puiss35(a / f) / VILLE_A, gy = puiss35(b / f) / VILLE_B;
    return (f - 1) / std::sqrt(gx * gx + gy * gy);
}
inline float plateau_x(float y) {   // abscisse du bord avant à cette ordonnée
    const float b = puiss45(std::min(1.f, std::fabs(y) / VILLE_B));
    return b >= 1 ? 0 : VILLE_A * std::pow(1 - b, 1 / 4.5f);
}

// ================================================================ la carapace
struct Lame { float x, haut, base, recul, devers, epais; int graine; bool brisee; };

class Dos {
  public:
    static constexpr int NB = 10;
    // Bord arrière de chaque bande sur l'axe, puis au bas du flanc. La bande k couvre de xr[k-1] à xr[k].
    const float haut_[NB] = {404, 306, 205, 106, 4, -99, -256, -344, -430, -512};
    const float flanc_[NB] = {386, 250, 176, 36, -88, -160, -292, -392, -452, -512};     // des plaques inégales au bord : de 60 à 140 mètres
    std::vector<Lame> lames;
    Courbe zt, vague, y0, taille, bas, rim, Lq, srim, pente_rim;

    Dos() {
        // Le dos sans ses vagues ; le relief y ajoute de quatre mètres (sillons) à treize (lèvres).
        zt = Courbe({{-560, 368}, {-512, 378}, {-470, 387}, {-433, 394}, {-390, 402}, {-345, 410}, {-310, 414}, {-285, 418}, {-262, 417}, {-240, 413}, {-222, 409.5f}, {-205, 409.5f}, {205, 409.5f},
                     {216, 411}, {236, 418}, {266, 430}, {300, 438}, {336, 440}, {372, 436}, {410, 426}, {446, 413}, {480, 401}, {505, 393}, {530, 387}});
        // Deux vagues : la collerette contre la ville, arquée, et la crête derrière la terrasse.
        vague = Courbe({{-300, 0}, {-287, 1.6f}, {-266, 4.8f}, {-245, 7.6f}, {-229, 8.8f}, {-219, 8}, {-212.5f, 0}, {202, 0}, {206, 17}, {212, 19.5f}, {222, 20}, {233, 18}, {247, 12.5f}, {264, 6}, {282, 2}, {302, 0}});
        y0 = Courbe({{-540, 18}, {-470, 34}, {-430, 42}, {-340, 40}, {-280, 44}, {-240, 56}, {-215, 70}, {-205, 84}, {-200, 101}, {-195, 112}, {-185, 125}, {-170, 135.5f}, {-150, 143}, {-120, 148}, {-90, 150}, {0, 151},
                     {90, 150}, {120, 148}, {150, 143}, {170, 135.5f}, {185, 125}, {195, 112}, {200, 101}, {205, 84}, {213, 44}, {236, 34}, {300, 36}, {433, 42}, {505, 26}, {530, 18}});
        taille = Courbe({{-560, 110}, {-520, 146}, {-490, 173}, {-433, 202}, {-370, 203}, {-300, 199}, {-216, 200}, {-100, 200}, {0, 206}, {100, 200}, {216, 200}, {300, 199}, {370, 204}, {433, 208}, {480, 195}, {512, 168}, {540, 130}});
        bas = Courbe({{-560, 306}, {-500, 304}, {-300, 300}, {300, 300}, {500, 310}, {540, 318}});
        // Le bord de la jupe retombe sur le haut des cuisses ; à peine relevé au-dessus de chacune.
        rim = Courbe::calculee(-560, 540, [](float x) {
            const auto arche = [&](float c, float l) { const float u = std::fabs(x - c) / l; return u >= 1 ? 0.f : std::pow(1 - u * u * u, 1.35f); };
            float z = 288 + 4.5f * std::sin(x * 0.017f + 0.6f);
            z += 32 * arche(6, 126);
            z += 32 * std::max(arche(424, 126), x > 424 ? 1.f : 0.f) + 14 * pas(440, 512, x);
            z += 32 * std::max(arche(-426, 128), x < -426 ? 1.f : 0.f) + 16 * pas(-440, -512, x);
            return z;
        }, 2200);
        Lq = Courbe::calculee(-560, 540, [&](float x) { return quart(x); }, 1100);
        srim = Courbe::calculee(-560, 540, [&](float x) {
            const float c = borne((rim(x) - bas(x)) / (zt(x) - bas(x)));
            return abscisse(x, std::acos(c));
        }, 2200);
        pente_rim = Courbe::calculee(-560, 540, [&](float x) { const float d = (srim(x + 2) - srim(x - 2)) / 4; return 1 / std::sqrt(1 + d * d); }, 2200);
        // Les douze Heures : dix sur le dos, les deux dernières sur la queue.
        lames = {{490, 34, 38, 25, 0.05f, 5.5f, 1, false}, {429, 54, 52, 38, -0.07f, 7.0f, 2, false}, {368, 68, 60, 47, 0.06f, 8.2f, 3, false}, {306, 52, 52, 36, -0.05f, 7.0f, 4, false}, {247, 34, 38, 22, 0.04f, 5.5f, 5, false},
                 {-236, 30, 36, 21, -0.05f, 5.2f, 6, false}, {-296, 46, 48, 34, 0.07f, 6.6f, 7, false}, {-357, 64, 58, 46, -0.06f, 8.0f, 8, false}, {-417, 76, 60, 52, 0.05f, 8.6f, 9, true}, {-471, 56, 50, 42, -0.08f, 7.0f, 10, false}};
        semer();
    }

    // ---- la peau de base : section plate au milieu, puis quart d'ellipse. Coordonnées propres.
    struct Lieu { float s, d, e, ec, y, L, xi; int cote; V3 n; };
    float quart(float x) const { const float a = taille(x) - y0(x), b = zt(x) - bas(x); return 0.5f * PI * std::sqrt((a * a + b * b) * 0.5f); }
    float abscisse(float x, float phi) const {
        const float a = taille(x) - y0(x), b = zt(x) - bas(x), L = 0.5f * PI * std::sqrt((a * a + b * b) * 0.5f), u = phi * (2 / PI), u2 = u * u, u3 = u2 * u;
        return y0(x) + a * 0.5f * PI * (u3 - 2 * u2 + u) + L * (3 * u2 - 2 * u3) + b * 0.5f * PI * (u3 - u2);
    }
    // Profil en travers des deux vagues : la collerette est une arche qui plonge aux coins de la ville, la crête un long rempart.
    static float arche(float x, float y) { return x > 0 ? carre(1 - borne(carre(y / 108))) * 0.55f + 0.45f * pas(108, 20, y) - 0.19f * cloche((y - 104) / 15) : pas(126, 68, y); }
    Lieu lire(V3 p) const {
        Lieu l;
        l.y = std::fabs(p.y); l.cote = p.y >= 0 ? 1 : -1;
        if (p.x > -300 && p.x < 302 && std::fabs(p.x) > 202) p.z -= vague(p.x) * arche(p.x, l.y);
        const float yy = y0(p.x), a = taille(p.x) - yy, zb = bas(p.x), b = zt(p.x) - zb;
        const float qx = std::max(l.y - yy, 0.f) / a, qz = std::max(p.z - zb, 0.f) / b, r = std::sqrt(qx * qx + qz * qz) + 1e-9f;
        const float gx = qx / (r * a), gz = qz / (r * b), g = std::sqrt(gx * gx + gz * gz) + 1e-9f;
        l.d = std::max(-90.f, (r - 1) / g);
        l.n = {0, l.cote * gx / g, gz / g};
        l.L = 0.5f * PI * std::sqrt((a * a + b * b) * 0.5f);
        if (qx <= 0) l.s = l.y;
        else {                                                       // l'abscisse se lit au pied de la perpendiculaire, pas sous le rayon : la jupe est épaisse, l'ellipse étroite
            const float c = borne(l.d, -8, 40), px = std::max(l.y - c * gx / g - yy, 0.f) / a, pz = std::max(p.z - c * gz / g - zb, 0.f) / b;
            const float u = std::atan2(px, pz) * (2 / PI), u2 = u * u, u3 = u2 * u;
            l.s = yy + a * 0.5f * PI * (u3 - 2 * u2 + u) + l.L * (3 * u2 - 2 * u3) + b * 0.5f * PI * (u3 - u2);
        }
        if (p.z < zb) l.s += zb - p.z;
        // Distance au bord : le bas de la jupe, l'ouverture du cou, celle de la queue.
        const float cote = (srim(p.x) - l.s) * pente_rim(p.x);
        const float av = avant(l.y) - p.x, ar = p.x - arriere(l.y);
        l.ec = cote;
        l.e = dmin(cote, dmin(av, ar, 6), 22);
        l.xi = 1e3f;
        return l;
    }
    static float avant(float y) { return 514 - 6 * carre(y / 150) - 30 * carre(carre(y / 215)); }
    static float arriere(float y) { return -522 + 9 * carre(y / 140) + 30 * carre(carre(y / 210)); }

    // ---- une bande : lèvre arrière relevée, scutelles, strates
    float bord_arriere(int k, float s, int cote, float y, float z) const {
        const float f = pas(110, 215, s);
        float x = haut_[k] + (flanc_[k] - haut_[k]) * f * (0.55f + 0.45f * f);
        x += 5.5f * bruit({s / 52, k * 7.31f + 0.5f, cote * 3.1f}, 11);
        if (k == 2) {                                                                 // la collerette finit au bord de la ville : une vague, creuse au pied
            const float mur = 1 - pas(98, 118, y), creux = pas(436, 408, z), porte = pas(16, 11, y) * pas(437, 429, z);
            const float m = plateau_x(y) + 2.0f + (5.8f * creux * std::sqrt(creux) + 1.1f * bruit({y * cote / 23, z / 60, 0.5f}, 12)) * (1 - porte) - 1.6f * porte;
            x = melange(x, m, mur);
        }
        return x;
    }

    // Où l'on est dans la mosaïque d'une bande : une scutelle du dos, une plaque marginale, ou la couture entre les deux.
    struct Case {
        float mg = 0;       // 0 scutelle, 1 marginale ; entre les deux sur trois mètres
        float g = 0;        // distance à la couture la plus proche (scutelle, puis marginale)
        float gm = 0;
        float f = 0.5f;     // marginale : 0 à son bout arrière, 1 devant
        float a = 0;        // marginale : distance aux coutures de devant et du haut, d'où partent les anneaux en équerre
        float dent = 0;     // de combien le bord de la jupe descend ici
        float casse = 0;    // 0 à 1 : plaque arrachée
        float sous = 0;     // marginale : distance à la couture du haut
        int scute = 0;
        float couture() const { return mg <= 0 ? g : mg >= 1 ? gm : std::min(g, gm); }
    };
    Case situer(int k, const Lieu& l, V3 p, float w) const {
        static const float RANG[NB][6] = {{0, 47, 96, 143, 176, 400}, {0, 56, 108, 158, 400, 400}, {0, 34, 72, 116, 164, 400}, {0, 118, 400, 400, 400, 400}, {0, 124, 400, 400, 400, 400},
                                          {0, 121, 400, 400, 400, 400}, {0, 58, 112, 160, 400, 400}, {0, 50, 101, 150, 400, 400}, {0, 55, 105, 149, 400, 400}, {0, 42, 88, 130, 400, 400}};
        const float derive = 4.5f * bruit({p.x / 44, k * 3.7f, l.cote * 5.3f + 0.3f}, 23) + (l.cote > 0 ? 2.5f : -2.f) * std::sin(k * 2.4f);
        const float s = l.s + derive, em = 56 + 6.f * std::sin(k * 1.9f + l.cote);
        Case c;
        int j = 0;
        while (j < 4 && s > RANG[k][j + 1]) ++j;
        const float gl = j == 0 ? 1e3f : s - RANG[k][j], gr = RANG[k][j + 1] - s;
        c.g = dmin(gl, gr, 7);
        c.scute = k * 100 + j + (l.cote > 0 ? 50 : 0);
        {
            // Marginales, tout autour : une dent par plaque, comme chez les vieilles tortues. On les compte le long du bord, qui tourne aux coins.
            const float per = p.x + std::max(0.f, l.ec - (avant(l.y) - p.x)) - std::max(0.f, l.ec - (p.x - arriere(l.y)));
            const bool bout = k == 0 || k == NB - 1;
            const float PM = bout ? 118.f : flanc_[k - 1] - flanc_[k];
            const float dessus = l.e + 1.5f * bruit({p.x / 21, 4.4f, l.cote * 2.f}, 5) - em;     // positif au-dessus de la couture marginale
            const float xm = bout ? (per + 0.30f * l.e) / PM + (l.cote > 0 ? 0.31f : 0.06f) + 0.30f * bruit({per / 190, 9.1f, l.cote * 1.7f}, 3) + 0.02f * bruit({per / 27, 2.1f, l.cote * 1.7f}, 4)
                                  : borne(w / PM, 0.f, 0.999f);
            const float f = xm - std::floor(xm);
            const uint32_t id = uint32_t(int(std::floor(xm)) * 2 + (l.cote > 0) + 4096 + 64 * k);
            c.mg = pas(1.6f, -1.6f, dessus);
            c.f = f;
            c.dent = (0.55f + 0.9f * alea(id, 21)) * 15.f * std::pow(1 - f, 1.35f) * pas(0.f, 0.035f, f) - 3.5f;
            c.g = dmin(c.g, std::max(0.f, dessus), 5);
            const float sous = std::max(0.f, -dessus), ar = f * PM, av = (1 - f) * PM;
            c.sous = sous;
            c.gm = std::max(0.f, dmin(dmin(ar, av, 7), sous, 5));
            c.a = std::max(0.f, dmin(dmin(av, sous, 7), 2.6f * ar, 5));                          // au bout arrière, la plaque retombe en trois mètres sur la suivante
            if (alea(id, 34) < 0.09f) { c.casse = pas(0.6f, 3.2f, c.gm + 0.6f * bruit(p * (1 / 6.f), 53)); c.dent -= 15 * c.casse; }
            if (c.mg > 0.5f) c.scute = k * 100 + 6 + int(id % 64u) + (l.cote > 0 ? 50 : 0);
        }
        c.g = std::max(0.f, c.g);
        return c;
    }

    // Éraflures : trois sillons parallèles laissés par un rocher, dans le repère (x, arc) d'un flanc.
    struct Griffe { int cote; float x0, s0, x1, s1, larg, prof; };
    static float griffes(const Lieu& l, float x, V3 p) {
        static const Griffe G[] = {{-1, 334, 132, 282, 206, 3.1f, 2.6f}, {-1, 324, 128, 276, 194, 2.4f, 2.0f}, {-1, 343, 140, 300, 208, 2.0f, 1.5f},
                                   {1, -300, 96, -372, 168, 3.4f, 2.8f}, {1, -292, 108, -350, 170, 2.2f, 1.8f}, {1, 90, 176, 40, 214, 2.6f, 2.0f}, {-1, -148, 172, -196, 216, 2.8f, 2.2f}};
        float h = 0;
        for (const Griffe& g : G) {
            if (g.cote != l.cote) continue;
            const float ax = g.x1 - g.x0, as = g.s1 - g.s0, u = borne(((x - g.x0) * ax + (l.s - g.s0) * as) / (ax * ax + as * as));
            const float e = std::sqrt(carre(x - g.x0 - ax * u) + carre(l.s - g.s0 - as * u));
            if (e > g.larg * 2.2f) continue;
            const float w = g.larg * std::sqrt(std::max(0.05f, 4 * u * (1 - u))) * (0.8f + 0.5f * bruit(p * (1 / 7.f), 55)), c = e / std::max(0.4f, w);
            h += -g.prof * std::max(0.f, 1 - c * c) + 0.28f * g.prof * cloche((c - 1.35f) / 0.35f);              // le bourrelet refoulé
        }
        return h;
    }

    // Relief d'une bande au-dessus de la peau de base. `w` : distance à son bord arrière.
    float relief(int k, const Lieu& l, const Case& q, V3 p, float w, int niveau, Trait* t) const {
        const float avantx = k == 0 ? 540.f : haut_[k - 1], longueur = std::max(60.f, avantx - haut_[k]);
        const float v = borne(1 - w / longueur), av = pas(0.0f, 0.24f, v);                       // le devant, caché sous la lèvre, reste bas
        const float g = q.couture();
        const bool grande = k >= 3 && k <= 5;                                                    // les longues plaques sous la ville
        const float gr = griffes(l, p.x, p);
        const float usure = std::max(grande ? 0.85f : 0.f, pas(-0.62f, 0.05f, bruit({p.x / 88, p.y / 88, p.z / 60 + 3.3f}, 41))) * (1 - 0.9f * pas(0.1f, 1.1f, -gr));     // par endroits, la carapace est polie
        const float n1 = bruit(p * (1 / 25.f), 31), n2 = bruit(p * (1 / 9.f), 32), n3 = bruit(p * (1 / 6.f), 33), n4 = bruit(p * (1 / 5.f), 35);
        float mrc = 0, bout = 0, saison = 0;
        // Une plaque : dôme en marches. Les anneaux de croissance suivent son bord et gondolent ; sur une marginale ils sont en équerre, serrés vers son coin libre.
        const auto plaque = [&](bool mg) {
            const float c = mg ? q.a + (1.5f * n1 + 0.9f * n2) * pas(0, 9, q.gm) : dmin(q.g, w + 3, 14) + ((grande ? 5.0f : 3.4f) * n1 + 1.3f * n2) * pas(0, 9, q.g);
            const float ampleur = mg ? 15.f : grande ? 14.f : 9.5f, portee = mg ? 22.f : grande ? 30.f : 19.f, m = mg ? 1.90f : grande ? 1.55f : 1.75f;
            const float creuse = std::exp(-std::max(0.f, c) / portee), dome = ampleur * (1 - creuse) * (0.4f + 0.6f * av), z = (dome + 0.34f * n3) / m, kz = std::floor(z), fz = z - kz;
            const float raide = borne(0.62f * ampleur / portee * creuse / m, 0.035f, 0.11f);     // contremarche d'un mètre de large, quelle que soit la pente
            float h = melange(dome, m * (kz + 0.14f * fz + 0.86f * pas(0.52f - raide, 0.52f + raide, fz)), (0.35f + 0.65f * usure) * (mg ? 0.55f : 1.f));
            // Lignes de pousse : longues, jamais à intervalle égal, effacées par endroits.
            const float ph = (c + 0.7f * n2 + 0.25f * n4) * 2.1f + 1.1f * std::sin(c * 0.61f + float(q.scute)), net = usure * (0.65f + 0.45f * n1);
            h += 0.17f * std::sin(ph) * net;
            if (niveau >= 2) h += 0.10f * std::sin(ph * 2.7f + 1.5f * n2) * net;
            if (!mg) h += 10.0f * std::pow(v, 2.1f) * (k == 2 ? 1 - 0.85f * pas(52, 100, l.y) : 1.f);   // la lèvre monte vers l'arrière ; celle de la collerette s'incline vers les coins de la ville
            else h += (5.0f * std::pow(v, 2.1f) + 10.f * std::pow(1 - q.f, 2.2f) * pas(0.f, 0.03f, q.f)) * (0.35f + 0.65f * pas(0, 26, q.sous)) + 2.2f * v * v - 1.2f;   // et chaque marginale sur la suivante
            const float poids = mg ? q.mg : 1 - q.mg;
            mrc = std::max(mrc, poids * (1 - pas(raide * 0.9f, raide * 1.7f + 0.02f, std::fabs(fz - 0.52f))) * (0.25f + 0.75f * usure));
            bout += poids * borne(dome / ampleur);
            if (t) saison += poids * (2 * alea(uint32_t(int(kz + (fz > 0.52f)) + 64 * q.scute + (mg ? 7 : 0)), 63) - 1);
            return h;
        };
        float h = q.mg <= 0 ? plaque(false) : q.mg >= 1 ? plaque(true) : (1 - q.mg) * plaque(false) + q.mg * plaque(true);
        h -= 0.5f;
        // Fibres couchées dans le sens de la pousse.
        h += 0.30f * bruit({p.x / 30, l.s / 2.9f, k * 1.3f}, 34) * (0.4f + 0.6f * usure);
        if (niveau >= 2) {
            h += 0.09f * bruit({p.x / 7, l.s / 0.9f, k * 1.3f}, 37);
            const Cellule pq = cellules(p * (1 / 2.3f), 0.95f, 38);
            h -= 0.22f * (1 - pas(0.10f, 0.36f, pq.f1)) * pas(0.05f, 0.45f, bruit(p * (1 / 33.f), 39));            // piqûres
        }
        // Sillon entre deux plaques, et la sève qui a suinté dedans par endroits.
        const float larg = 2.5f + 1.1f * bruit(p * (1 / 31.f), 43), sillon = cloche(g / larg);
        h -= 4.2f * sillon * (0.5f + 0.5f * av) * (1 - 0.40f * q.mg);
        const float suinte = pas(0.20f, 0.38f, bruit(p * (1 / 82.f), 47) + 0.25f * bruit(p * (1 / 17.f), 48)) * av * (1 - 0.8f * q.mg);
        const float perle = suinte * (1 - pas(0.9f, 2.0f, g + 0.4f * bruit(p * (1 / 5.f), 49)));
        h += 2.4f * perle;
        // Fentes de vieillesse : quelques lignes, jamais un réseau.
        const float ou = pas(0.16f, 0.36f, bruit(p * (1 / 120.f), 45)), fil = std::fabs(bruit(p * (1 / 52.f), 46) + 0.12f * bruit(p * (1 / 11.f), 44)) * 40;
        const float fente = ou * std::max(0.f, 1 - fil / 1.5f);
        h -= 2.6f * fente * av;
        h += gr;
        // Une plaque arrachée : on voit le lit de l'os, plus bas et râpeux.
        const float casse = q.casse * q.mg;
        if (casse > 0) h -= casse * (5.2f + 1.4f * bruit(p * (1 / 7.f), 56) + 0.8f * bruit(p * (1 / 2.8f), 57));
        // Balanes : par paquets, au bas des flancs que la brume mouille.
        const float mouille = pas(0.24f, 0.42f, bruit({p.x / 46, p.z / 40, l.cote * 4.f + 0.5f}, 58)) * pas(60, 30, l.e) * pas(3, 9, l.e);
        if (mouille > 0.02f) {
            const Cellule b = cellules(p * (1 / 4.4f), 0.75f, 59);
            const float cone = pas(0.50f, 0.24f, b.f1), trou = pas(0.17f, 0.08f, b.f1);
            if (alea(b.id, 4) > 0.45f) { h += mouille * (1.9f * cone - 1.3f * trou); if (t) { t->bord = std::max(t->bord, 0.9f * mouille * cone); t->creux = std::max(t->creux, mouille * trou); } }
        }
        if (t) {
            t->creux = std::max({t->creux, sillon * (1 - perle), 0.9f * fente, 0.7f * casse, borne(-0.35f * gr)});
            t->marche = std::max(t->marche, mrc);
            t->teinte = 2 * alea(uint32_t(q.scute + 1000 * k), 77) - 1;
            t->seve = perle;
            if (perle > 0.45f) t->matiere = SEVE;
            t->use = std::max(0.7f * (1 - usure), casse);
            t->bout = bout;
            t->anneau = saison;
            t->piece = 10000 + 1000 * k + q.scute - 100 * k;
        }
        return h;
    }

    float bande(int k, const Lieu& l, V3 p, float haut, int niveau, Trait* t) const {
        if (k < 0 || k >= NB) return 1e3f;
        float w = p.x - bord_arriere(k, l.s, l.cote, l.y, p.z);
        if (w < -26) return -w;
        const Case q = situer(k, l, p, std::max(0.f, w));
        const float leve = relief(k, l, q, p, std::max(0.f, w), niveau, t), gc = q.couture();
        // `mur` : la collerette, vue de la ville, est une falaise pleine et non une lèvre.
        const float mur = k == 2 ? 1 - pas(98, 118, l.y) : 0.f, plein = k == NB - 1 ? 1.f : mur;
        // Le bord suit les scutelles : ventre au milieu, encoche à la couture, éclats.
        const float ventre = 1 - std::exp(-gc / 13);
        w += (1 - plein) * (7.5f * ventre - 4.5f - 3.5f * cloche(gc / 3.0f) + 3.0f * std::max(0.f, bruit(p * (1 / 8.5f), 51) - 0.16f));
        const float levee = pavillon(l, p.x) + ourlet(l.e), h = leve * haut + levee;
        const float prof = h - l.d;                                                   // enfoncement sous la surface
        // Tranche feuilletée : les couches se lisent sur le bord, et sur le grand mur face à la ville. Sur le bord, elles suivent la peau de base et non le petit relief.
        float joint, fe = melange((levee + 8.5f * haut - l.d) / 2.4f, prof / 4.1f, mur) + (0.70f + 0.10f * mur) * bruit({p.x / 27, p.y / 27, p.z / 30}, 61);
        fe += 0.40f * (1 - mur) * std::sin(fe * 1.9f + float(k));                      // des couches épaisses, des couches minces
        const float ff = fe - std::floor(fe), rongee = tranche(fe, uint32_t(k), joint);
        const float porte = mur > 0 ? melange(1.f, std::max(pas(11, 17, l.y), pas(427, 434, p.z)), mur) : 1.f;                  // le seuil du Greffe reste plan
        float feuille = 1.5f * rongee;
        if (mur > 0) {
            const float f2 = fe * 3.1f + 0.5f * bruit(p * (1 / 9.f), 62), cn = p.y / 8.5f + 0.35f * bruit({p.y / 30, p.z / 18, 0.5f}, 63);
            const float franc = 0.45f + 0.55f * pas(-0.35f, 0.35f, bruit({p.y / 26, p.z / 15, 3.5f}, 64));             // les couches s'effacent par endroits
            const float fendu = 0.55f * pas(-0.05f, 0.35f, bruit({p.y / 37, p.z / 21, 7.5f}, 65));                         // quelques fentes debout, jamais une maçonnerie
            const float couches = niveau >= 2 ? 1.6f * franc * feuillet(ff) + 0.35f * feuillet(f2) : 0.8f * franc * (1 - std::cos(2 * PI * ff)) + 0.55f;     // le maillage ne sait rendre que l'onde
            feuille = melange(feuille, (couches + fendu * (feuillet(cn) - 0.8f) * pas(4, 18, prof) - 0.1f) * porte, mur);
        }
        float d = dmax(-prof, -(w + feuille - 0.4f), melange(2.4f, 5.f, mur));
        // Dessous de lèvre : l'air passe entre deux bandes sur une douzaine de mètres.
        if (plein < 0.99f) {
            const float dessous = prof - (5.6f + 1.15f * std::max(0.f, w - 10.f)) - 26 * (1 - haut) - 26 * plein;
            d = dmax(d, dessous * 0.72f, 1.4f);
        }
        // Bas de la jupe : une dent par plaque, une encoche à chaque couture.
        const float rebord = l.e + q.dent - 3.5f * cloche(gc / 3.5f) + 1.2f * bruit(p * (1 / 10.f), 52);
        d = dmax(d, -rebord - 1.6f * (rongee - 0.5f), 3.4f);
        if (t) { t->bord = std::max({t->bord, 1 - pas(0.5f, 3.5f, w), 1 - pas(0.5f, 4.f, rebord)}); t->couche = std::max(1 - pas(1.f, 3.f, w), 1 - pas(1.f, 3.f, rebord)) * melange(joint, 1 - pas(0.f, 0.40f, feuillet(ff)), mur) * (1 - 0.35f * mur); }
        return d;
    }
    // La jupe s'évase comme un pavillon : treize mètres sur un flanc debout, le tiers sur l'épaule presque plate, où elle ferait un mur.
    static float pavillon(const Lieu& l, float x) {
        const float u = std::max(0.f, 52 - l.e) / 52;
        if (u <= 0) return 0;
        const float flanc = pas(-14, 14, std::min(avant(l.y) - x, x - arriere(l.y)) - l.ec);
        return 15.0f * u * u * melange(1.25f, 0.30f + 0.70f * pas(0.45f, 0.90f, std::fabs(l.n.y)), flanc);
    }
    // Des feuillets inégaux, chacun plus ou moins rongé. `x` compte les feuillets ; rend la saillie, 0 à 1.
    static float tranche(float x, uint32_t g, float& joint) {
        const float n = std::floor(x), f = x - n, bord = std::min(f, 1 - f);
        joint = 1 - pas(0.f, 0.13f, bord);
        return (0.30f + 0.70f * alea(uint32_t(int(n) + 512), 90 + g)) * pas(0.f, 0.20f, bord) * (1 - 0.30f * f);
    }
    static float ourlet(float e) { return 5.0f * cloche((e - 3) / 11.f) - 4.2f * cloche((e - 51) / 8.f); }

    // ---- une lame dorsale : bord d'attaque épais et côtelé, bord de fuite mince et ébréché
    static float lame(const Lame& a, V3 q, int niveau, Trait* t) {
        // q : repère de la lame, x vers l'avant, z depuis son pied, déjà redressé.
        const float v = q.z / a.haut, vb = borne(v, -0.25f, 1.05f), vp = std::max(0.f, vb);
        const float av = a.base * 0.5f - a.recul * 1.42f * std::pow(vp, 1.55f) + 3.5f * std::max(0.f, 0.10f - vp) * 10;
        const float pointe = a.base * 0.5f - a.recul * 1.42f;
        float ar = -a.base * 0.5f + (pointe + a.base * 0.5f) * vp * vp * vp + 0.20f * a.base * vp * (1 - vp) * 2.4f - 5.f * std::max(0.f, 0.12f - vp) * 10;
        const float g = float(a.graine) * 13.7f;
        ar += (4.5f * std::max(0.f, bruit({q.z / 6.5f, g, 0.5f}, 71) - 0.06f) + 15 * std::max(0.f, bruit({q.z / 15.f, g + 3, 0.5f}, 72) - 0.18f)) * pas(0.10f, 0.28f, vp) * (1 - 0.6f * pas(0.75f, 1.f, vp));
        const float pa = 1 / std::sqrt(1 + carre(a.recul * 1.42f * 1.55f * std::pow(std::max(0.02f, vp), 0.55f) / a.haut));
        const float da = (q.x - av) * pa, dr = (ar - q.x) * 0.92f, corde = std::max(2.f, av - ar);
        const float c = borne((av - q.x) / corde);
        // Épaisseur : bourrelet d'attaque, puis fuite en biseau ; elle fond vers la pointe et s'élargit au pied.
        const float corps = melange(a.epais, 0.9f, std::pow(vp, 0.62f));
        float e = corps * (0.26f + 0.74f * std::pow(1 - c, 0.85f)) * std::min(1.f, 0.35f + 2.4f * std::sqrt(c + 0.004f));
        e += 5.5f * std::exp(-std::max(0.f, q.z) / 5.5f);
        // Côtes du bord d'attaque, puis cannelures qui s'ouvrent en éventail vers la fuite.
        const float eventail = q.z * 0.9f + (av - q.x) * 0.45f;
        const float cote = std::fabs(2 * (eventail / 5.2f + 0.3f * bruit({q.x / 17, q.z / 17, g}, 73) - std::floor(eventail / 5.2f + 0.3f * bruit({q.x / 17, q.z / 17, g}, 73))) - 1);
        e += (1.35f * std::sqrt(cote) - 0.75f) * (1 - pas(0.16f, 0.62f, c)) * (1 - 0.55f * vp);
        const float flute = bruit({(q.x * 0.55f + q.z * 0.25f) / 3.1f, (q.z * 0.9f - q.x * 0.3f) / 34.f, g + 7}, 74);
        e += 0.70f * flute * pas(0.12f, 0.45f, c) * (1 - 0.5f * vp);
        const float pousse_ = (ar - q.x) / 6.4f + 0.35f * bruit({q.x / 21, q.z / 21, g + 5}, 77);                 // lignes de pousse, parallèles à la fuite
        e -= 0.42f * cloche((pousse_ - std::floor(pousse_) - 0.5f) / 0.13f) * pas(0.2f, 0.5f, c) * (1 - 0.5f * vp);
        if (niveau >= 2) e += 0.12f * bruit({(q.x * 0.55f + q.z * 0.25f) / 0.9f, (q.z * 0.9f - q.x * 0.3f) / 11.f, g + 9}, 78);
        const float ondule = 1.3f * bruit({q.x / 26, q.z / 26, g + 1}, 75) * vp * 1.4f;
        const float dy = std::fabs(q.y - ondule) - e;
        float bord = dmax(da, dr, 1.5f);
        if (a.brisee) bord = dmax(bord, q.z - a.haut * 0.80f - 0.55f * (q.x + 14) - 5.5f * bruit({q.x / 6.5f, q.y / 9, g}, 76), 0.8f);
        else bord = dmax(bord, q.z - a.haut, 2.f);
        if (t && dy < 6 && bord < 6) {
            t->bout = borne(0.25f + 0.75f * vp + 0.25f * (c - 0.5f));
            t->marche = std::max({t->marche, (1 - pas(0.f, 0.5f, cote)) * (1 - pas(0.16f, 0.62f, c)) * 0.9f, 0.5f * cloche((pousse_ - std::floor(pousse_) - 0.5f) / 0.12f) * pas(0.2f, 0.5f, c)});
            t->bord = std::max(t->bord, pas(0.82f, 1.f, c));
            if (a.brisee && q.z > a.haut * 0.6f) t->use = std::max(t->use, 1 - pas(0.f, 3.f, std::fabs(q.z - a.haut * 0.80f - 0.55f * (q.x + 14))));
        }
        return dmax(dy, bord, std::min(2.4f, 0.6f + e * 0.8f));
    }

    // ---- faîtières : une plaque en selle au pied de chaque lame, comme une tuile de faîte sur l'autre
    float faitieres(const Lieu& l, V3 p, float haut_s, int niveau, Trait* t) const {
        float d = 1e3f;
        if (l.y > 60) return d;
        for (const Lame& a : lames) {
            const float dx = p.x - a.x;
            if (dx > 62 || dx < -78) continue;
            if (l.d < 26 && l.s < 50) {
                const float demi = 34 + 0.06f * a.haut, large = 17 + 0.13f * a.haut;
                const float u = dx / demi, f = u > 0 ? carre(carre(u)) : 0.62f * u * u + 0.38f * std::fabs(u);
                const float bord = (large * std::sqrt(std::max(0.02f, 1 - std::min(0.98f, f))) - l.s) * 0.9f, bout = std::min(demi - dx, demi + dx) * 0.8f;
                const float c = std::min(dmin(bord, bout, 6) + 1.6f * bruit(p * (1 / 12.f), 81), l.e - 2);
                const float dome = 3.6f + 7.0f * (1 - std::exp(-std::max(0.f, c) / 9)) + 3.0f * pas(0.2f, 1.f, -u);
                const float h = strates(dome, 1.5f, 0.2f) * 0.8f + dome * 0.2f;
                const float q = dmax(l.d - h - haut_s, -c, 2.6f);
                if (t && q < d) { t->teinte = 0.5f * (2 * alea(uint32_t(a.graine), 5) - 1); t->piece = 2000 + a.graine; const float z = dome / 1.5f; t->marche = 1 - pas(0.f, 0.24f, std::fabs(z - std::floor(z) - 0.5f)); t->anneau = 2 * alea(uint32_t(int(std::floor(z + 0.5f)) + 16 * a.graine), 64) - 1; t->bout = borne((dome - 3.6f) / 7); t->creux = 0; t->bord = 1 - pas(0.f, 2.5f, c); t->mousse = 0.3f; }
                d = std::min(d, q);
            }
            if (p.z > std::min(zt(a.x), zt(p.x)) - 10) {
                const V3 q = tourne_x(p - V3{a.x, 0, zt(a.x) + 7}, a.devers);
                if (q.z < a.haut + 6 && std::fabs(q.y) < 26) {
                    const float m = lame(a, q, niveau, nullptr);
                    if (t && m < d) { *t = Trait{}; t->matiere = CORNE; t->piece = 3000 + a.graine; lame(a, q, niveau, t); }
                    d = dmin(d, m, 3.5f);
                } else d = std::min(d, std::max(std::fabs(q.y) - 20, 4.f));
            } else d = std::min(d, 6.f);
        }
        return d;
    }

    // ---- cristaux : trois bouquets d'ambre, là où la sève a débordé et durci
    struct Cristal { V3 pied, axe, u, v; float haut, rayon; };
    std::vector<Cristal> cristaux;
    bool avec_cristaux = true;                                 // non pour le maillage : la version de jeu pose des prismes francs, la cuisson lit ceux-ci
    void semer() {
        static const float OU[3][3] = {{262, 58, 0.9f}, {-268, -73, 1.15f}, {392, -96, 0.8f}};
        std::vector<Cristal> c;
        for (int b = 0; b < 3; ++b) {
            float z = 470;
            while (z > 340 && (*this)({OU[b][0], OU[b][1], z}, 0) > 0.3f) z -= 0.5f;
            const V3 o{OU[b][0], OU[b][1], z};
            for (int i = 0; i < 8; ++i) {
                const float a = i * 2.39996f + b, r = 1.7f * std::sqrt(float(i)) * OU[b][2], pente = 0.12f + 0.16f * std::sqrt(float(i));
                Cristal q;
                q.axe = unite({std::cos(a) * pente, std::sin(a) * pente, 1});
                q.haut = OU[b][2] * (13.5f - 1.25f * i + 2.5f * alea(uint32_t(i + 9 * b), 8)); q.rayon = OU[b][2] * (1.9f - 0.13f * i + 0.5f * alea(uint32_t(i + 9 * b), 9));
                q.pied = o + V3{std::cos(a) * r, std::sin(a) * r, -3.5f};
                q.u = unite(cross(q.axe, V3{std::cos(a + 1.f), std::sin(a + 1.f), 0.2f})); q.v = cross(q.axe, q.u);
                c.push_back(q);
            }
        }
        cristaux = c;
    }
    float bouquets(V3 p, Trait* t) const {
        float d = 1e3f;
        for (const Cristal& c : cristaux) {
            const V3 q = p - c.pied;
            if (dot(q, q) > 900) continue;
            const float h = dot(q, c.axe), x = std::fabs(dot(q, c.u)), y = std::fabs(dot(q, c.v));
            const float hexa = std::max(x * 0.8660254f + y * 0.5f, y);                            // prisme à six pans, taillé en pointe
            const float e = std::max({hexa - c.rayon * (0.9f + 0.1f * h / c.haut), (hexa * 0.62f + h - c.haut) * 0.85f, -h});
            if (e < d) { d = e; if (t) { *t = Trait{}; t->matiere = SEVE; t->piece = 2100; t->seve = 0.45f; t->bout = borne(h / c.haut); } }
        }
        return d;
    }

    float operator()(V3 p, int niveau = 1, Trait* t = nullptr) const {
        static const Boite b{{-550, -262, 258}, {535, 262, 520}};
        const float loin = dehors(b, p);
        if (loin > 24) return loin;
        Lieu l = lire(p);
        if (l.d > 95) return l.d - 82 > 20 ? l.d - 82 : 20;
        // Près de la ville le relief s'efface : la vue reste dégagée.
        float haut = 1;
        if (std::fabs(p.x) < 330 && p.z > 380) {
            l.xi = plateau(p.x, p.y);
            haut = std::max(pas(1, 17, l.xi), l.xi > 0 ? pas(406, 394, p.z) : 0.f);           // sur la tranche du flanc, le relief revient tout de suite
            const float devant = pas(203, 212, std::fabs(p.x)) * (p.x > 0 ? 1 - pas(50, 112, l.y) : 1 - pas(80, 122, l.y));
            haut = std::max(haut, devant);
        }
        // Trois bandes au plus se superposent ici.
        const float f = pas(110, 215, l.s);
        int k = 0;
        while (k < NB - 1 && p.x < haut_[k] + (flanc_[k] - haut_[k]) * f * (0.55f + 0.45f * f)) ++k;
        float d = 1e3f;
        Trait essai;
        const bool loin_du_bord = l.d > 7.5f && l.e > 40 && p.x - bord_arriere(k, l.s, l.cote, l.y, p.z) > 46;                // la bande suivante est alors tout entière sous celle-ci
        for (int i = std::max(0, k - 1); i <= std::min(NB - 1, k + (loin_du_bord ? 0 : 1)); ++i) {
            essai = Trait{};
            const float q = bande(i, l, p, haut, niveau, t ? &essai : nullptr);
            if (q < d) { d = q; if (t) *t = essai; }
        }
        // La coque : au-dedans, c'est le corps. Une trentaine de mètres d'épaisseur au bord avec ses plaques, puis elle s'enfonce dans la chair.
        const float coque = pavillon(l, p.x) * 0.62f - (14.f + std::min(52.f, 0.80f * std::max(0.f, l.e - 12))) - l.d;
        d = dmax(d, coque * 0.62f, 3.f);
        // Faîtières et lames.
        if (std::fabs(p.x) > 205 && l.y < 60) {
            Trait f2;
            const float q = faitieres(l, p, 0, niveau, t ? &f2 : nullptr);
            if (t && q < d) *t = f2;
            d = std::min(d, q);
        }
        d = ville(d, l, p, t);
        if (avec_cristaux && !cristaux.empty() && l.d < 34) {
            Trait f3;
            const float q = bouquets(p, t ? &f3 : nullptr);
            if (t && q < d) *t = f3;
            d = std::min(d, q);
        }
        return d;
    }

    // ---- ce que la ville exige : plateau, terrasse, vue, porte, ponton, barque
    float ville(float d, const Lieu& l, V3 p, Trait* t) const {
        if (std::fabs(p.x) > 300 || p.z < 385) return d;
        const float xi = l.xi > 900 ? plateau(p.x, p.y) : l.xi;
        // La terrasse haute est pleine.
        const float terrasse = std::max({p.z - TERRASSE - 1, p.x + 106, l.y - 110, xi + 0.5f, 392 - p.z});
        d = std::min(d, terrasse);
        // Derrière, un replat la prolonge de quatre mètres ; la crête ne monte qu'ensuite, x < -212.
        if (p.x < -185) d = std::min(d, std::max({p.z - TERRASSE - 1, xi - 4.4f - 0.8f * std::max(0.f, TERRASSE - p.z), l.y - 109.5f, -213.2f - p.x, 392 - p.z}));
        float vide = std::max(xi - 0.8f, std::min(TERRASSE - p.z, std::max(PONT - p.z, -std::max(p.x + 106, l.y - 110))));      // l'emprise de la ville
        // Dégagement de la vue sur huit mètres, sauf devant (la collerette) et derrière (la crête).
        vide = std::min(vide, std::max({408.5f - p.z, xi - 8.6f, -xi, std::min(p.x - 196, 112 - l.y), std::min(-190 - p.x, 118 - l.y)}));
        if (p.x < -185) vide = std::min(vide, std::max({-212.2f - p.x, xi - 8.6f, std::min(TERRASSE - p.z, std::max(408.5f - p.z, 109.5f - l.y))}));
        const float loin = 70 * std::max({pas(196, 226, std::fabs(p.x)), pas(114, 96, l.y), pas(-174, -188, p.x)});
        if (loin < 40 && xi > -2) {                                                               // deux ou trois gradins où l'on marche, où des arbres tiennent
            const float r = 0.24f * std::max(0.f, xi - 8.2f) + 1.1f * bruit(p * (1 / 19.f), 91) * pas(8, 16, xi), n = r / 1.7f, kn = std::floor(n), fn = n - kn;
            const float gradin = p.z - 408.2f - loin + 1.7f * (kn + 0.18f * fn + 0.82f * pas(0.62f, 0.86f, fn)) + 0.18f * bruit(p * (1 / 3.7f), 92);
            if (t && gradin > d - 0.8f && xi > 0) { t->palier = pas(-1.0f, 0.5f, gradin - d); t->mousse = 0.7f * t->palier; t->marche = std::max(t->marche * (1 - t->palier), t->palier * (1 - pas(0.06f, 0.16f, std::fabs(fn - 0.74f)))); }
            d = dmax(d, 0.92f * gradin, 1.6f);
        }
        d = std::max(d, -vide);
        // La porte du Greffe : une paroi plane.
        if (p.x > 190 && p.x < 226 && l.y < 16) d = std::max(d, -std::max({p.x - 209.2f, l.y - 10.5f, 404 - p.z, p.z - 427.5f}));
        // Le ponton à tribord, la barque à bâbord : la carapace se creuse.
        if (p.y < -146 && std::fabs(p.x) < 40) d = dmax(d, -dmax(std::fabs(p.x) - 17.5f, dmax(402.8f - p.z, p.y + 149.6f, 0.5f), 5), 3);
        if (p.y > 146 && p.x < 0 && p.x > -62) d = dmax(d, -dmax(std::fabs(p.x + 30) - 11.5f, dmax(402.8f - p.z, 149.6f - p.y, 0.5f), 5), 3);
        if (t && vide > -1.5f && xi < 0) { t->matiere = CARAPACE; t->marche = t->seve = t->creux = 0; }
        return d;
    }
};

// ================================================================ plis et cuir
// Union de deux chairs avec des plis de peau de part et d'autre du creux qui les sépare.
inline float union_plis(float a, float b, float k, float largeur, float ampleur, float portee, V3 p, uint32_t graine) {
    const float d = dmin(a, b, k), q = std::fabs(a - b);
    if (q > portee * 2.2f || d > 40 || d < -40) return d;
    const float m = cloche(q / portee) * pas(1.f, 5.f, q + 2);
    const float x = q / largeur + 0.55f * bruit(p * (1 / (largeur * 3.2f)), graine) + 0.5f;
    return d - ampleur * m * (bourrelet(x) - 0.75f);
}

// Le cuir : rides en travers du membre, puis mailles, puis grain. Rend un relief en mètres, négatif dans les creux.
inline float cuir(V3 p, V3 axe, float t, int niveau, float force = 1) {
    const float u = dot(p, axe);
    const V3 q = (p - axe * u) * (1 / (3.1f * t)) + axe * (u / t);
    const float g = 0.55f * bruit(p * (1 / (2.7f * t)), 101);
    float h = 0.17f * t * (std::sqrt(ride(q + V3{g, g, g}, 102)) - 0.8f);
    const V3 q2 = (p - axe * u) * (1 / (1.5f * t)) + axe * (u / (0.52f * t));
    h += 0.065f * t * (std::sqrt(ride(q2 + V3{g, -g, g} * 1.4f, 103)) - 0.8f);
    if (niveau >= 2) {
        const Cellule c = cellules(p * (1 / 2.6f) + V3{g, g, g}, 0.95f, 104);
        h += 0.16f * (pas(0.0f, 0.28f, c.f2 - c.f1) - 0.8f);
        h += 0.10f * bruit(p * (1 / 1.1f), 105);
    }
    return h * force;
}

// ================================================================ la tête : une coulée de sections, repère a vers le bec, b vers le haut
class Tete {
  public:
    static constexpr float CA = 0.96574f, SA = 0.25952f;            // axe de l'os « tete »
    Courbe haut, bas, demi, milieu, bouche, lourd, avant;
    Tete() {
        haut = Courbe({{-60, 34}, {-40, 43}, {-20, 50}, {2, 53.5f}, {26, 52.5f}, {48, 46.5f}, {68, 39}, {88, 31}, {104, 25.5f}, {118, 22}, {130, 19.5f}, {142, 17}, {154, 14}});
        bas = Courbe({{-60, -34}, {-40, -41}, {-20, -47}, {2, -51.5f}, {26, -52.5f}, {48, -50}, {68, -46}, {88, -42.5f}, {106, -40}, {122, -38}, {134, -36}, {143, -34.5f}, {154, -33}});
        demi = Courbe({{-60, 44}, {-40, 50}, {-20, 56}, {2, 60}, {26, 62}, {48, 58.5f}, {68, 51}, {88, 43.5f}, {106, 37.5f}, {122, 33}, {134, 29.5f}, {143, 27}, {154, 24}});
        milieu = Courbe({{-60, 0}, {0, 0}, {30, -4}, {60, -7}, {90, -9}, {120, -10}, {138, -11}, {154, -12}});
        avant = Courbe({{-46, 128}, {-38, 141}, {-32, 149}, {-26, 153.2f}, {-20, 154.5f}, {-12, 153.4f}, {-3, 150.2f}, {6, 145}, {14, 138}, {20, 129}, {30, 112}});
        // La bouche : pointe du bec plus basse, une vague, puis la commissure qui remonte : l'air calme.
        bouche = Courbe({{38, -11}, {46, -16}, {55, -20.5f}, {68, -22.5f}, {84, -21.5f}, {100, -19}, {116, -17.6f}, {128, -17.8f}, {137, -19.2f}, {144, -21.6f}, {150, -24.6f}, {155, -26.5f}});
        lourd = Courbe({{-60, 2.1f}, {0, 2.3f}, {50, 2.35f}, {100, 2.15f}, {153, 2}});
    }
    static V3 local(V3 p) { const float x = p.x - 668, z = p.z - 376; return {x * CA - z * SA, p.y, x * SA + z * CA}; }
    static V3 monde(V3 q) { return {668 + q.x * CA + q.z * SA, q.y, 376 - q.x * SA + q.z * CA}; }

    // Distance à la coulée ; `sigma` : longueur d'arc depuis le sommet du crâne. Le devant du mufle est une façade ronde : x = avant(z) - k y².
    float coulee(V3 q, float* sigma = nullptr) const {
        const float a = borne(q.x, -60, 154), m = milieu(a), w = demi(a), h = q.z > m ? haut(a) - m : m - bas(a), n = lourd(a);
        const float u = std::fabs(q.y) / w + 1e-6f, v = std::fabs(q.z - m) / h + 1e-6f, un = std::pow(u, n), vn = std::pow(v, n), r = std::pow(un + vn, 1 / n), k = std::pow(r, 1 - n);
        const float gy = un / u * k / w, gz = vn / v * k / h, pente = (demi(a + 1) - demi(a - 1)) * 0.5f;
        float d = (r - 1) / std::sqrt((gy * gy + gz * gz) * (1 + pente * pente) + 1e-9f);
        if (sigma) *sigma = std::atan2(u, q.z > m ? v : -v) * 0.5f * (w + melange(m - bas(a), haut(a) - m, pas(-14, 14, q.z - m)));      // le haut et le bas n'ont pas la même hauteur : on passe de l'un à l'autre en douceur
        if (q.x > 96) {
            const float px = (avant(q.z + 1) - avant(q.z - 1)) * 0.5f;
            d = dmax(d, (q.x - avant(q.z) + 0.029f * q.y * q.y) / std::sqrt(1 + px * px + carre(0.058f * q.y)), 9);
        }
        const float bout = std::max(q.x - 162.f, -60 - q.x);
        return bout > 0 ? std::sqrt(bout * bout + carre(std::max(d, 0.f))) + std::min(d, 0.f) * 0.2f : d;
    }
};

// ================================================================ la peau
class Corps {
  public:
    struct Patte { V3 h, k, a; float sens; int rang; };        // repère replié : x vers le genou, y vers l'extérieur
    Patte pattes[3];
    Fil cou, queue;
    Tete tete;
    Courbe demi, dessous, plastron, cou_l, cou_h, cou_b, queue_l, queue_h, queue_b, pied;

    Corps() {
        pattes[0] = {{432.7f, 138, 292}, {360.8f, 154, 159}, {432.7f, 170, 26}, -1, 0};
        pattes[1] = {{0, 146, 288}, {72.1f, 158, 157}, {0, 170, 26}, 1, 1};
        pattes[2] = {{-432.7f, 138, 292}, {-360.8f, 154, 159}, {-432.7f, 170, 26}, 1, 2};
        cou = Fil({{430, 0, 334}, {470, 0, 332}, {506, 0, 330}, {542, 0, 334}, {576, 0, 344}, {608, 0, 356}, {640, 0, 367}, {668, 0, 376}, {700, 0, 379}}, 270);
        queue = Fil({{-430, 0, 334}, {-470, 0, 338}, {-512, 0, 336}, {-552, 0, 328}, {-590, 0, 316}, {-626, 0, 301}, {-660, 0, 284}, {-692, 0, 266}, {-726, 0, 248}, {-760, 0, 234}}, 360);
        demi = Courbe({{-500, 100}, {-470, 126}, {-432, 146}, {-380, 160}, {-200, 168}, {0, 168}, {200, 168}, {380, 160}, {432, 147}, {470, 130}, {500, 110}});
        dessous = Courbe({{-500, 266}, {-460, 241}, {-400, 214}, {-300, 193}, {-200, 182}, {-60, 177}, {80, 176}, {200, 179}, {300, 188}, {400, 207}, {460, 230}, {500, 250}});
        plastron = Courbe({{-500, 40}, {-460, 54}, {-400, 60}, {-330, 84}, {-210, 98}, {-90, 84}, {0, 68}, {90, 84}, {210, 98}, {330, 84}, {400, 62}, {460, 58}, {500, 44}});
        cou_l = Courbe({{0, 120}, {40, 113}, {76, 104}, {112, 93}, {148, 81}, {182, 70.5f}, {216, 61}, {246, 54.5f}, {280, 46}});
        cou_h = Courbe({{0, 38}, {40, 43}, {76, 49}, {112, 55}, {148, 57}, {182, 54}, {216, 49.5f}, {246, 45}, {280, 38}});
        cou_b = Courbe({{0, 104}, {40, 110}, {76, 109}, {112, 102}, {148, 90}, {182, 76}, {216, 62.5f}, {246, 51.5f}, {280, 42}});
        queue_l = Courbe({{0, 98}, {40, 82}, {82, 69}, {124, 59}, {164, 50}, {203, 41}, {241, 33}, {278, 25}, {316, 18}, {354, 12}});
        queue_h = Courbe({{0, 32}, {40, 35}, {82, 37}, {124, 36}, {164, 33}, {203, 28}, {241, 23}, {278, 18}, {316, 13}, {354, 10}});
        queue_b = Courbe({{0, 70}, {40, 62}, {82, 52}, {124, 45}, {164, 38}, {203, 32}, {241, 26}, {278, 20}, {316, 15}, {354, 11}});
        pied = Courbe({{-12, 54}, {-10, 55.5f}, {-6, 59}, {2, 62.5f}, {12, 63.5f}, {24, 61}, {38, 57.5f}, {54, 56}, {80, 56}});
    }

    static float section(float y, float z, float l, float h) { const float a = y / l, b = z / h, k0 = std::sqrt(a * a + b * b), k1 = std::sqrt(a * a / (l * l) + b * b / (h * h)); return k1 > 1e-9f ? k0 * (k0 - 1) / k1 : -std::min(l, h); }

    // ---- le tronc : flancs pleins, côtes qui affleurent, plastron de grandes plaques douces
    float tronc(V3 p, int niveau, Trait* t) const {
        const float l = demi(p.x), zb = dessous(p.x), cz = 322, y = std::fabs(p.y);
        const float a = y / l, b = p.z < cz ? (cz - p.z) / (cz - zb) : (p.z - cz) / 42;
        const float n = p.z < cz ? 2.35f : 3.0f, r = std::pow(std::pow(a + 1e-6f, n) + std::pow(b + 1e-6f, n), 1 / n);   // le ventre est rond, le dos se colle à la carapace
        const float ga = std::pow(a / r, n - 1) / l, gb = std::pow(b / r, n - 1) / (p.z < cz ? cz - zb : 42.f);
        float d = (r - 1) / std::sqrt(ga * ga + gb * gb);
        d = dmax(d, std::fabs(p.x) - 497, 60);
        if (d > 30 || d < -30) return d;
        const float patte = std::max({cloche((p.x - 424) / 74), cloche((p.x - 8) / 78), cloche((p.x + 424) / 74)});
        // Côtes : des bourrelets larges, couchés vers l'arrière, effacés près des pattes.
        const float x = (p.x + 0.42f * (330 - p.z) + 6 * bruit({p.x / 70, p.z / 60, y > 0 ? p.y / 90 : 0.f}, 120)) / 27.f;
        const float flanc = pas(0.86f, 0.50f, p.z < cz ? b : 0.f) * (1 - 0.35f * pas(320, 350, p.z)) * (1 - patte);
        d -= 3.4f * flanc * (0.5f + 0.5f * std::cos(2 * PI * x)) - 1.2f * flanc;
        // Un long pli de flanc, de l'aisselle à l'aine.
        const float zp = 262 + 9 * std::sin(p.x * 0.0148f + 1.2f) + 5 * bruit({p.x / 60, 1.5f, p.y > 0 ? 3.f : 8.f}, 121);
        d += 3.6f * cloche((p.z - zp) / 4.2f) * (1 - patte) * pas(0.6f, 0.9f, a);
        d -= 3.0f * cloche((p.z - zp + 11) / 9) * (1 - patte) * pas(0.6f, 0.9f, a);
        // Plastron.
        const float yp = plastron(p.x) + 5 * bruit({p.x / 38, 2.2f, p.y > 0 ? 1.f : 6.f}, 122), dessous_ = p.z < cz ? pas(0.46f, 0.76f, b) : 0.f;
        const float xb = p.x / 98 + 0.12f * std::sin(p.x * 0.013f) + 0.05f * bruit({p.x / 50, p.y / 50, 0}, 123) + 0.18f * y / 100;
        const float fx = (xb - std::floor(xb)) * 98, gx = std::min(fx, 98 - fx), gc = y + 2.5f * bruit({p.x / 30, 0.5f, 0.5f}, 124);
        const float g = dmin(dmin(gx, gc, 8), yp - y, 10);
        const float plaque = 5.2f * (1 - std::exp(-std::max(0.f, g) / 11)) - 3.2f * cloche(std::max(0.f, g) / 3.4f);
        const float dans = pas(-3, 4, yp - y) * dessous_;
        const float an = std::max(0.f, g) / 7.5f + 0.55f * bruit(p * (1 / 30.f), 126) + 0.12f * bruit(p * (1 / 8.f), 127), ka = std::floor(an), fa = an - ka;      // anneaux de pousse, usés par le vent
        d -= (plaque + 0.75f * (pas(0.30f, 0.70f, fa) - fa) * pas(1.5f, 5, g)) * dans;
        if (t) { t->creux = std::max(t->creux, cloche(g / 4) * dans); t->ventre = std::max(dans, 0.6f * pas(312, 220, p.z)); t->teinte = dans * (alea(uint32_t(int(std::floor(xb)) + 50), p.y > 0 ? 3u : 4u) - 0.5f); t->palier = dans; t->marche = 0.8f * dans * (1 - pas(0.f, 0.22f, std::fabs(fa - 0.5f))) * pas(1.5f, 5, g); t->anneau = dans * (2 * alea(uint32_t(int(std::floor(an + 0.5f)) + 32 * int(std::floor(xb) + 50)), p.y > 0 ? 5u : 6u) - 1); }
        d -= cuir(p, unite(V3{0.25f, 0.0f, 0.97f}), 11, niveau, (1 - 0.75f * dans) * 0.8f);
        return d;
    }

    // ---- une patte. Repère replié sur le côté ; `av` : avancée réelle, vers la tête.
    static float angle_griffe(int i, int rang, float cote) { static const float A[4] = {-0.80f, -0.24f, 0.32f, 0.88f}; return A[i] + 0.03f * std::sin(i * 2.f + rang * 1.3f + cote); }
    static V3 replie(const Patte& j, V3 p) { return {(p.x - j.h.x) * j.sens, std::fabs(p.y), p.z}; }
    static V3 genou(const Patte& j) { return {std::fabs(j.k.x - j.h.x), j.k.y, j.k.z}; }
    static void masses(const Patte& j, V3 q, float& cuisse, float& tibia) {
        const V3 k = genou(j);
        const float hy = j.h.y;
        float u = 0;
        // Un pilier : la chair cache presque tout le pli du genou, comme chez un éléphant. L'os passe par k, la masse reste quarante mètres en arrière.
        const V3 g{k.x * 0.52f, k.y, k.z};
        if (j.sens > 0) {
            cuisse = fuseau(q, {{4, hy - 4, 284}, g, 72, 61}, &u);
            cuisse = dmin(cuisse, fuseau(q, {{46, hy, 262}, {g.x + 20, g.y, g.z + 30}, 46, 38}), 13);       // quadriceps
            cuisse = dmin(cuisse, fuseau(q, {{-38, hy - 4, 268}, {-6, g.y - 2, g.z + 6}, 48, 42}), 14);      // ischio-jambiers
            cuisse = dmin(cuisse, ellipsoide(q - V3{0, 124, 300}, {112, 56, 70}), 26);
            tibia = fuseau(q, {g, {3, 169, 44}, 61, 56});
            tibia = dmin(tibia, fuseau(q, {{-4, g.y + 1, 136}, {-10, 168, 66}, 46, 43}), 14);               // mollet
            tibia = dmin(tibia, fuseau(q, {{g.x + 24, g.y, 138}, {18, 169, 58}, 36, 36}), 13);               // crête du tibia
        } else {
            cuisse = fuseau(q, {{0, hy - 4, 286}, g, 71, 60}, &u);
            cuisse = dmin(cuisse, fuseau(q, {{46, hy, 272}, {g.x + 24, g.y, g.z + 12}, 48, 38}), 13);       // triceps, jusqu'au coude
            cuisse = dmin(cuisse, fuseau(q, {{-36, hy - 2, 264}, {-4, g.y, g.z + 2}, 46, 42}), 14);          // biceps
            cuisse = dmin(cuisse, ellipsoide(q - V3{-4, 124, 302}, {108, 56, 72}), 26);
            tibia = fuseau(q, {g, {2, 169, 44}, 60, 56});
            tibia = dmin(tibia, fuseau(q, {{g.x + 16, g.y + 1, 140}, {2, 169, 62}, 42, 40}), 14);            // avant-bras
            tibia = dmin(tibia, fuseau(q, {{-6, g.y, 130}, {-6, 168, 66}, 46, 43}), 13);
        }
    }
    float patte(const Patte& j, V3 p, int niveau, Trait* t) const {
        const V3 q = replie(j, p), k = genou(j);
        const float hy = j.h.y, av = p.x - j.h.x;
        float cuisse, tibia;
        masses(j, q, cuisse, tibia);
        float d = union_plis(cuisse, tibia, 11, 8.5f, 4.2f, 24, p, 130);
        const float r = std::sqrt(q.x * q.x + carre(q.y - 170));
        if (p.z < 110) {
            // Le pied : colonne d'éléphant, coussinet ourlé, bourrelet au-dessus des griffes.
            float base = r - pied(p.z) - 2.2f * cloche((p.z - 25) / 6) * pas(-0.2f, 0.5f, av / 60);
            base = dmax(base, p.z - 92, 30);
            d = dmin(d, base, 16);
            if (p.z < 60 && r < 84) for (int i = 0; i < 4; ++i) {                                      // la peau déborde sur la racine de chaque ongle
                const float cote = p.y >= 0 ? 1.f : -1.f, t0 = 1 - 0.10f * std::fabs(i - 1.5f);
                const V3 g = tourne_z(V3{av, std::fabs(p.y) - 170, p.z}, -angle_griffe(i, j.rang, cote));
                if (g.x < 10) continue;
                const float arc = g.y / (17.5f * t0), haut = 25.5f * t0 - 12.f * arc * arc;             // un croissant, qui descend de part et d'autre
                if (std::fabs(arc) < 1.8f) d = dmin(d, std::sqrt(carre(g.x - 58.4f + 0.0090f * g.y * g.y) + carre(0.80f * (g.z - haut))) - 5.4f + 1.6f * std::max(0.f, std::fabs(arc) - 0.8f) + 0.5f * bruit(p * (1 / 5.f), 134), 2.2f);
            }
        }
        if (d < 30 && d > -30) {
            const V3 ax = unite(p.z > k.z ? k - V3{0, hy, 290} : V3{0, 170, 26} - k);
            const V3 axe{ax.x * j.sens, p.y >= 0 ? ax.y : -ax.y, ax.z};
            // Peau lâche en haut de la cuisse, anneaux à la cheville.
            d -= 2.6f * (bourrelet((p.z * 0.86f - q.x * 0.5f) / 21.f + 0.8f * bruit(p * (1 / 55.f), 131)) - 0.8f) * pas(190, 235, p.z) * (1 - pas(300, 330, p.z));
            const float cheville = cloche((p.z - 62) / 24);
            d -= 3.6f * (bourrelet((p.z + 6 * bruit(p * (1 / 34.f), 132)) / 12.5f) - 0.8f) * cheville * (0.55f + 0.45f * pas(-20, 25, av));
            // Écailles bosselées sur l'avant du tibia.
            const float face = pas(-34, 22, av - (0.52f * k.x * j.sens) * borne((p.z - 26) / 133) + 0.55f * (std::fabs(p.y) - hy - 20));           // le devant et le dehors ; derrière, la peau plisse
            const float devant = face * pas(34, 58, p.z) * (1 - 0.55f * pas(150, 210, p.z)) * (1 - pas(262, 306, p.z));
            float lisse = 1;
            if (devant > 0.01f) {
                const V3 e = V3{av, std::fabs(p.y), p.z * 0.92f} * (1 / 17.f) + V3{j.h.x * 0.13f + (p.y > 0 ? 3.f : 7.f), 0.5f, 0.5f};
                const Cellule c = cellules(e, 0.80f, 133), c2 = cellules(e * 2.3f, 0.85f, 137);                     // de grands galets, et de petits dans les vides
                const float b = borne((c.f2 - c.f1) * 1.7f), b2 = borne((c2.f2 - c2.f1) * 2.0f);
                const float plat = 1 - (1 - b) * (1 - b) * (1 - b), bosse = 3.9f * plat * (0.6f + 0.75f * alea(c.id)) + 0.9f * b2 * (2 - b2) * (1 - 0.6f * b) - 1.9f;
                // Devant et loin du genou, de grandes plaques percent entre les galets ; aux plis, les galets se réduisent à des grains.
                const Cellule g = cellules(e * 0.47f + V3{2.3f, 0.7f, 1.1f}, 0.72f, 135), fin = cellules(e * 2.1f, 0.85f, 136);
                const float pli = std::max(cloche((p.z - k.z) / 34.f), 1 - pas(0.25f, 0.75f, face)), bg = borne((g.f2 - g.f1) * 1.9f), bf = borne((fin.f2 - fin.f1) * 1.8f);
                const float grande = pas(0.04f, 0.42f, devant * (1 - 1.1f * pli) - 0.34f + 0.16f * bruit(p * (1 / 46.f), 138)) * pas(0.02f, 0.20f, bg);
                const float pg = 1 - (1 - bg) * (1 - bg), plaque = 6.0f * pg * (0.72f + 0.40f * alea(g.id, 6)) - 0.7f * cloche((bg - 0.55f) / 0.12f) - 1.4f;
                const float grain = 2.1f * (1 - (1 - bf) * (1 - bf)) - 1.5f, menu = pas(0.30f, 0.80f, pli);
                d -= melange(melange(bosse, grain, menu), plaque, grande) * devant;
                lisse = 1 - 0.8f * devant;
                if (t) { const float vu = melange(b, bg, grande); t->creux = std::max(t->creux, devant * (1 - pas(0.f, 0.25f, vu))); t->teinte = devant * (melange(alea(c.id, 3), alea(g.id, 3), grande) - 0.3f); t->bout = devant; }
            }
            d -= cuir(p, axe, melange(12.f, 8.5f, pas(200, 90, p.z)), niveau, lisse);
            if (t) t->ventre = 0.45f * pas(150, 110, std::fabs(p.y)) * pas(180, 240, p.z);
        }
        return std::max(d, -10 - p.z);
    }

    float peau_cou(V3 p, int niveau, Trait* t, float* s_ = nullptr) const {
        const Fil::Lieu f = cou.lieu(p);
        if (s_) *s_ = f.s;
        const float ang = std::atan2(f.haut, std::fabs(f.cote));                                 // +90° dessus, -90° dessous
        const float bas = pas(0.1f, -0.9f, ang);
        float d = section(f.cote, f.haut, cou_l(f.s), f.haut > 0 ? cou_h(f.s) : cou_b(f.s));
        if (d < 30 && d > -30) {
            // Fanon de vieux bœuf : une quille molle sous la gorge, et des plis en travers, serrés dessous.
            d -= 12 * cloche(f.cote / 20) * pas(-26, -62, f.haut) * pas(60, 110, f.s) * (1 - 0.6f * pas(205, 250, f.s));
            const float x = (f.s + 7 * bruit(p * (1 / 34.f), 140) + 10 * cloche(f.cote / 30) * bas) / 14.5f;
            d -= 6.2f * (bourrelet(x) - 0.72f) * melange(0.28f, 1.f, bas);
            d -= 1.7f * (bourrelet(x * 2.03f + 0.4f + 0.3f * bruit(p * (1 / 12.f), 141)) - 0.72f) * bas;
            d -= cuir(p, f.axe, 7.5f, niveau, 0.8f);
        }
        if (t) { t->ventre = 0.75f * bas; t->creux = std::max(t->creux, 0.6f * bas * (1 - pas(0.f, 0.5f, bourrelet((f.s + 7 * bruit(p * (1 / 34.f), 140) + 10 * cloche(f.cote / 30) * bas) / 14.5f)))); }
        return std::max(d, std::fabs(f.hors) - 8);
    }

    float peau_queue(V3 p, int niveau, Trait* t) const {
        const Fil::Lieu f = queue.lieu(p);
        float d = section(f.cote, f.haut, queue_l(f.s), f.haut > 0 ? queue_h(f.s) : queue_b(f.s));
        const float bas = pas(0.3f, -0.8f, std::atan2(f.haut, std::fabs(f.cote)));
        if (d < 30 && d > -30) {
            const float pli = melange(15.f, 8.f, pas(40, 300, f.s));
            d -= pli * 0.28f * (bourrelet((f.s + 4 * bruit(p * (1 / 25.f), 145)) / pli) - 0.72f) * melange(0.3f, 1.f, bas) * (1 - 0.4f * pas(250, 340, f.s));
            d -= cuir(p, f.axe, 7, niveau, 0.7f);
        }
        if (t) t->ventre = 0.6f * bas;
        return dmax(d, f.s - 331, 9);
    }

    // ---- la tête : crâne coulé, arcade, orbite, joue, mâchoire, narines
    static constexpr V3 OEILC{67, 45.0f, 9};                    // centre du globe, repère de la tête, côté bâbord
    static constexpr float OEILR = 6.0f;

    float crane(V3 q, float* sigma) const {                    // les masses seules : la peau et le casque s'y posent
        const float y = std::fabs(q.y);
        float d = tete.coulee(q, sigma);
        d = dmin(d, fuseau({q.x, y, q.z}, {{44, 50.5f, 23}, {90, 36, 19}, 11.f, 8}), 9);              // arcade
        d = dmin(d, fuseau({q.x, y, q.z}, {{86, 37, -5}, {20, 55, -9}, 7, 11}), 11);                 // pommette
        d = dmin(d, ellipsoide(V3{q.x - 12, y - 43, q.z + 23}, {38, 22, 28}), 15);                   // masséter
        return d;
    }
    // La mâchoire du bas : elle rentre sous le bec du haut et s'arrête avant la pointe.
    float machoire(V3 q, float d) const { return dmax(d + 3.0f + 1.5f * pas(100, 140, q.x) - 2.2f * cloche((q.z - tete.bouche(q.x) + 13) / 8), 0.75f * (q.x - 146.5f - 0.25f * (q.z + 24)), 6); }
    static float narine(V3 q, bool creux) {
        const V3 nz = tourne_y(V3{q.x - 134, std::fabs(q.y) - 18.5f, q.z - 5.0f}, 0.62f);
        const V3 v{nz.x, nz.y, nz.z - 0.05f * nz.x * nz.x + 1.0f};                               // virgule
        return creux ? ellipsoide(v - V3{0.5f, 3.6f, 0}, {6.4f, 6.0f, 2.5f}) : ellipsoide(nz, {10.5f, 6.0f, 6.5f});
    }

    float peau_tete(V3 p, int niveau, Trait* t) const {
        const V3 q = Tete::local(p);
        if (q.x < -62 || q.x > 175) return 30;
        float sigma;
        float d = crane(q, &sigma);
        if (d > 25) return d;
        const float y = std::fabs(q.y);
        // Mâchoire du bas : elle rentre sous le bec du haut, et la ligne de bouche se lit de loin.
        const float bm = tete.bouche(q.x), sous = pas(bm + 1.0f, bm - 1.0f, q.z) * pas(40, 60, q.x);
        d = melange(d, machoire(q, d), sous);
        d += 3.6f * cloche((q.z - bm) / 1.7f) * pas(42, 56, q.x);
        // Orbite : un creux doux, puis deux paupières lourdes autour du globe.
        const V3 o = V3{q.x, y, q.z} - OEILC;
        const float ro = norme(o);
        d = dmax(d, -ellipsoide(o - V3{1, 8, -0.5f}, {15.5f, 12, 11.0f}), 8);
        if (ro < 26) {
            const float c = std::max(0.f, 1 - carre((o.x - 0.3f) / 7.0f));
            const float sup = 2.3f * c - 0.30f + 0.11f * o.x, inf = -3.2f * c - 0.45f + 0.05f * o.x;                 // bords des paupières, mi-closes
            const float ouvert = std::max({o.z - sup, inf - o.z, 1.5f - o.y});                         // négatif dans la fente
            float paup = ro - (OEILR + 1.5f + 1.1f * pas(-1, 4, o.z));
            // Une peau de vieille tortue : trois ou quatre plis qui suivent le bord, une poche sous l'œil, un liseré sombre et mouillé.
            const float bord = o.z > 0.5f * (sup + inf) ? o.z - sup : inf - o.z, plie = pas(0.45f, 1.5f, bord) * pas(-2, 1.5f, o.y);
            paup -= (0.34f * (bourrelet(bord / 1.45f + 0.30f * bruit(p * (1 / 5.f), 153) + 0.35f) - 0.62f) + 0.10f * bruit(p * (1 / 1.3f), 154)) * plie;
            paup -= 0.22f * cloche((bord - 0.35f) / 0.35f) + 0.55f * cloche((bord - 3.6f) / 1.3f) * (o.z < 0 ? 1.f : 0.f);
            if (t && paup < d + 1.5f) t->creux = std::max(t->creux, 0.85f * (1 - pas(0.15f, 0.75f, bord)) * pas(2.f, 4.f, o.y));
            paup = dmax(paup, -dmax(ouvert, -(ro - OEILR + 1.2f), 0.6f), 0.9f);
            d = dmin(d, paup, 2.4f);
            // Rides en cercles aplatis.
            const float re = std::sqrt(carre(o.x / 1.3f) + carre(o.z + 0.5f)), tour = cloche((re - 13) / 6.5f) * pas(9, 11, re);
            d -= 1.2f * (bourrelet(re / 3.3f + 0.35f * bruit(p * (1 / 9.f), 150)) - 0.7f) * tour;
        }
        // Commissure : deux plis qui la prolongent.
        const V3 m{q.x - 46, 0, q.z + 15};
        const float rm = std::sqrt(m.x * m.x + m.z * m.z);
        d -= 1.9f * (bourrelet(rm / 6.f) - 0.7f) * cloche((rm - 10) / 8) * pas(6, -8, m.x) * pas(35, 45, y);
        d = dmin(d, narine(q, false), 3.5f);
        d = dmax(d, -narine(q, true), 1.6f);
        if (d < 25 && d > -25) {
            const float nu = pas(100, 82, q.x);
            const float gorge = pas(-34, -46, q.z) * pas(120, 96, q.x);
            const float x = (q.x + 5 * bruit(p * (1 / 20.f), 151)) / 9.5f;
            d -= 2.9f * (bourrelet(x) - 0.75f) * gorge;
            const Cellule c = cellules(p * (1 / 7.5f), 0.7f, 152);
            const float b = borne((c.f2 - c.f1) * 2.2f);
            const float ecaille = nu * (1 - gorge) * pas(9, 15, ro);
            d -= 1.25f * (std::sqrt(b) - 0.6f) * ecaille;
            if (t) { t->creux = std::max(t->creux, 0.6f * ecaille * (1 - pas(0.f, 0.3f, b))); t->teinte = 0.5f * ecaille * (alea(c.id) - 0.5f); }
            d -= cuir(p, V3{Tete::CA, 0, -Tete::SA}, 5.5f, niveau, 0.55f * pas(7.5f, 12, ro));
        }
        if (t) { t->creux = std::max(t->creux, cloche((q.z - bm) / 2.2f) * pas(42, 56, q.x)); t->ventre = 0.5f * pas(-20, -45, q.z); }
        return d;
    }

    float operator()(V3 p, int niveau = 1, Trait* t = nullptr) const {
        static const Boite b{{-785, -250, -14}, {830, 250, 440}};
        const float loin = dehors(b, p);
        if (loin > 24) return loin;
        Trait e;
        Trait* pe = t ? &e : nullptr;
        if (t) { *t = Trait{}; t->matiere = PEAU; }
        float d = tronc(p, niveau, t);
        if (t) t->piece = 1;
        const auto joindre = [&](float a, float k, float larg, float ampl, float portee, uint32_t g, int piece) {
            if (t && a < d) { e.matiere = PEAU; e.piece = piece; *t = e; }
            d = ampl > 0 ? union_plis(d, a, k, larg, ampl, portee, p, g) : dmin(d, a, k);
            e = Trait{};
        };
        if (p.x > 400) joindre(peau_cou(p, niveau, pe), 24, 13, 4.5f, 34, 160, 2);
        if (p.x > 590) joindre(peau_tete(p, niveau, pe), 13, 9, 0, 20, 161, 3);
        if (p.x < -400) joindre(peau_queue(p, niveau, pe), 24, 13, 4.0f, 34, 162, 4);
        for (const Patte& j : pattes) {
            const float dx = std::fabs(p.x - j.h.x);
            if (dx > 180) { d = std::min(d, dx - 142); continue; }
            joindre(patte(j, p, niveau, pe), 15, 11, 5.0f, 30, 163, 10 + 2 * j.rang + (p.y < 0));
        }
        return d;
    }
};

// ================================================================ les plaques, chacune portée par un seul os
class Plaques {
  public:
    struct Groupe { std::string os; int genre, rang, cote; Boite boite; };      // un os, une pièce rigide
    enum Genre { TETE, MACHOIRE, COU, QUEUE, GENOU, CUISSE, GRIFFES };
    std::vector<Groupe> groupes;
    const Corps& corps;
    Fil corne[2];
    std::vector<Lame> heures;                                  // les deux dernières, portées par la queue

    static constexpr float SC[7] = {40, 76, 112.2f, 147.7f, 181.8f, 215.7f, 245.2f};
    static constexpr float SQ[9] = {40, 82, 122.9f, 162.7f, 201.7f, 239.7f, 276.4f, 314.9f, 351.7f};

    explicit Plaques(const Corps& c) : corps(c) {
        // Deux cornes inégales, couchées sur le cou : les aiguilles d'une horloge qui ne marque jamais la même heure.
        // La plus longue s'arrête quarante mètres avant les toits : la tête tourne, et rien ne doit traverser la ville.
        corne[0] = Fil({Tete::monde({-2, 27, 32}), {644, 43, 428}, {607, 62, 441}, {569, 79, 449}, {531, 93, 456}, {499, 103, 466}, {480, 108, 476}}, 260, {0, 1, 0});
        corne[1] = Fil({Tete::monde({-2, -27, 32}), {646, -42, 429}, {612, -59, 445}, {576, -74, 456}, {544, -83, 466}}, 170, {0, -1, 0});
        heures = {{-539, 38, 42, 28, 0.06f, 5.4f, 11, false}, {-603, 25, 30, 18, -0.07f, 4.2f, 12, false}};
        Boite tete{{415, -125, 300}, {835, 150, 520}};
        groupes.push_back({"tete", TETE, 0, 0, tete});
        groupes.push_back({"machoire", MACHOIRE, 0, 0, {{735, -45, 295}, {825, 45, 345}}});
        for (int k = 1; k < 6; ++k) {
            Boite b;
            for (float s : {SC[k] - 14, SC[k + 1] + 6}) etendre(b, c.cou.point(s), c.cou_l(s) + 16);
            groupes.push_back({"cou_" + std::to_string(k + 1), COU, k, 0, b});
        }
        for (int k = 1; k < 8; ++k) {
            Boite b;
            for (float s : {SQ[k] - 8, std::min(351.f, SQ[k + 1] + 10)}) etendre(b, c.queue.point(s), c.queue_l(s) + 16);
            for (const Lame& a : heures) if (pied_lame(a).rang == k) etendre(b, pied_lame(a).p + pied_lame(a).haut * (a.haut + 6) + V3{-28, 0, 0}, 12);
            if (k == 7) etendre(b, {-757, 0, 236}, 30);
            groupes.push_back({"queue_" + std::to_string(k + 1), QUEUE, k, 0, b});
        }
        static const char* RANG[3] = {"avant", "milieu", "arriere"};
        for (int r = 0; r < 3; ++r) for (int s : {1, -1}) {
            const auto& j = c.pattes[r];
            const std::string nom = std::string(RANG[r]) + (s > 0 ? "_g" : "_d");
            const V3 k{j.k.x, s * j.k.y, j.k.z};
            Boite b1, b2, b3;
            etendre(b1, k + V3{j.sens * 4, 0, -20}, 86); etendre(b2, k + V3{-j.sens * 8, 0, 62}, 76); etendre(b3, {j.h.x + 42, s * 170.f, 4}, 48);
            etendre(b3, {j.h.x + 30, s * 170.f, 4}, 80);
            b3.a.z = -10; b3.b.z = 56;
            groupes.push_back({"tibia_" + nom, GENOU, r, s, b1});
            groupes.push_back({"cuisse_" + nom, CUISSE, r, s, b2});
            groupes.push_back({"griffes_" + nom, GRIFFES, r, s, b3});
        }
    }

    // Une plaque posée sur une chair : `d` distance à la chair, `c` distance intérieure au contour, `v` 0 devant, 1 au bord libre.
    static float ecaille(float d, float c, float v, float mince, float leve, float dome, float marche, V3 p, uint32_t g, Trait* t) {
        const float gc = c + 0.9f * bruit(p * (1 / 8.f), g);
        const float bombe = dome * (1 - std::exp(-std::max(0.f, gc) / (dome * 1.9f + 1)));
        const float h = mince + leve * v * v + melange(bombe, strates(bombe + 0.2f * bruit(p * (1 / 4.f), g + 1), marche, 0.2f), 0.8f);
        if (t) {
            const float q = (bombe + 0.2f * bruit(p * (1 / 4.f), g + 1)) / marche, f = q - std::floor(q);
            t->marche = 1 - pas(0.f, 0.26f, std::fabs(f - 0.5f));
            t->bord = 1 - pas(0.f, 2.5f, c);
        }
        return dmax(dmax(d - h, -c, std::min(3.f, mince)), -(d + 5), 1);
    }

    // ---- casque : des écus imbriqués, chacun libre vers la nuque et posé sur le suivant, comme sur un pangolin
    struct Ecu { float a0, a1, s, w, pente, mince, leve, dome; };     // de l'avant a0 à la pointe a1 ; s, w : arc du milieu et demi-largeur
    // Distance intérieure au contour d'un écu ; `u` : 0 à l'attache, 1 à la pointe libre.
    static float contour(const Ecu& e, float a, float s, float& u, float& v) {
        const float L = e.a0 - e.a1;
        u = (e.a0 - a) / L;
        v = s - e.s - e.pente * (u - 0.5f) * L;
        const float x = borne(u), avant = std::min(1.f, 0.72f + 1.2f * x), y = std::max(0.f, (x - 0.48f) / 0.52f);
        const float large = e.w * avant * std::pow(std::max(0.f, 1 - std::pow(y, 1.75f)), 0.70f);
        const float bout = std::min(u, 1 - u) * L;
        return dmin((large - std::fabs(v)) * 0.82f, bout, 5);
    }
    float ecu(const Ecu& e, V3 p, float base, float a, float s, uint32_t g, float marche, Trait* t) const {
        float u, v;
        float c = contour(e, a, s, u, v);
        if (c < -14) return -c;
        const float bris = bruit(p * (1 / 6.5f), g);
        c += 0.9f * bris - 3.2f * std::max(0.f, bruit(p * (1 / 9.f), g + 1) - 0.30f);
        const float x = borne(u), cc = std::max(0.f, dmin(c, (1 - x) * (e.a0 - e.a1) + 2, 6) + 0.75f * bruit(p * (1 / 12.f), g + 2));
        const float bombe = e.dome * (1 - std::exp(-cc / (1.7f * e.dome + 1)));
        const float n = (bombe + 0.22f * bruit(p * (1 / 4.f), g + 3)) / marche, kz = std::floor(n), fz = n - kz;
        const float raide = borne(0.55f * e.dome / (1.7f * e.dome + 1) * std::exp(-cc / (1.7f * e.dome + 1)) / marche, 0.04f, 0.12f);
        const float lignes = marche * (kz + 0.15f * fz + 0.85f * pas(0.52f - raide, 0.52f + raide, fz));
        float h = e.mince + e.leve * x * x + 0.18f * bombe + 0.82f * lignes;
        h += 1.3f * cloche(v / (0.16f * e.w + 1)) * pas(0.05f, 0.5f, x) * (1 - 0.5f * x);                            // une carène douce
        // Os de vieille bête : piqûres et fibres.
        const Cellule q = cellules(p * (1 / 4.2f), 0.9f, g + 4);
        h -= 0.42f * (1 - pas(0.12f, 0.42f, q.f1)) * pas(-0.1f, 0.4f, bruit(p * (1 / 28.f), g + 5));
        h += 0.22f * bruit({a / 16, v / 2.2f, float(g)}, g + 6);
        float d = dmax(dmax(base - h, -c, 1.8f), -(base + 6), 1);
        const float dessous = (h - (2.6f + 1.10f * std::max(0.f, c - 2.8f)) - base) * 0.70f;                         // le jour sous la pointe
        d = dmax(d, std::min(dessous, 0.6f * (x * (e.a0 - e.a1) - 9)), 0.9f);
        if (t) { *t = Trait{}; t->marche = 0.85f * (1 - pas(raide, raide * 1.8f + 0.02f, std::fabs(fz - 0.52f))); t->bord = 1 - pas(0.f, 2.2f, c); t->bout = borne(cc / (e.w * 0.8f)); t->teinte = 1.5f * (alea(g, 11) - 0.5f); t->use = pas(0.1f, 0.5f, bris); t->anneau = 2 * alea(uint32_t(int(kz + (fz > 0.52f)) + 16 * int(g)), 65) - 1; t->piece = int(g); }
        return d;
    }
    float casque(V3 p, V3 q, float base, float sigma, Trait* t) const {
        static const Ecu E[] = {
            {132, 103, 0, 14, 0, 2.4f, 2.4f, 2.4f}, {118, -8, 0, 30, 0, 4.2f, 5.4f, 6.5f}, {14, -60, 0, 25, 0, 2.6f, 5.0f, 4.4f},                                             // faîte
            {62, -26, 57, 19, 0.03f, 3.6f, 5.2f, 5.0f}, {51, -34, 91, 18.5f, 0.05f, 3.0f, 5.2f, 4.6f}, {40, -18, 121, 15.5f, 0.07f, 2.4f, 4.6f, 3.8f},                          // tempe, pommette, joue
            {0, -62, 60, 21, 0, 2.0f, 4.4f, 4.0f}, {-8, -62, 97, 19, 0, 1.8f, 4.2f, 3.6f}, {-2, -52, 131, 15, 0, 1.6f, 4.0f, 3.0f}};                                             // nuque
        const float a = q.x + 1.6f * bruit(p * (1 / 24.f), 170), s = sigma + 1.4f * bruit(p * (1 / 24.f) + V3{7, 3, 1}, 171);
        // Sous-couche : un pavage d'écussons serrés, qu'on devine entre les grandes plaques.
        static const Courbe BORD({{-62, 146}, {-20, 148}, {10, 146}, {28, 136}, {38, 118}, {46, 92}, {52, 66}, {58, 48}, {68, 42}, {80, 40}, {92, 36}, {104, 27}, {116, 17}, {128, 6}, {134, 0}});
        const float c0 = std::min((BORD(q.x) - s) * 0.8f, q.x + 60);
        float d = 1e3f;
        Trait e;
        if (c0 > -14) {
            const Cellule m = cellules({q.x / 9.5f, s / 9.5f, q.y > 0 ? 0.5f : 7.5f}, 0.75f, 178);
            const float b = borne((m.f2 - m.f1) * 2.0f);
            d = dmax(dmax(base - 1.2f - 1.5f * std::sqrt(b), -c0, 1.5f), -(base + 6), 1);
            if (t) { e = Trait{}; e.creux = 1 - pas(0.f, 0.4f, b); e.teinte = alea(m.id, 2) - 0.7f; e.piece = 4390; *t = e; }
        }
        // Arcade : un toit d'os au-dessus de l'œil, plus bas derrière que devant, comme chez les vieux bœufs : le regard s'adoucit.
        const V3 o = V3{q.x, std::fabs(q.y), q.z} - Corps::OEILC;
        if (o.x > -44 && o.x < 34 && o.z > -24 && o.z < 40 && o.y > -34) {
            const float xx = o.x + 0.9f * bruit(p * (1 / 14.f), 173);
            const float bas_ = 8.2f + 0.31f * xx - 0.0095f * xx * xx + 0.5f * bruit(p * (1 / 6.f), 174), z = (o.z - bas_) / std::sqrt(1 + carre(0.31f - 0.019f * xx));
            const float ce = dmin(dmin(z, (18.5f - z) * 0.9f, 4), std::min(23.5f - o.x - 0.35f * z, o.x + 27.5f - 0.25f * z) * 0.9f, 6);
            const float n = z / 3.7f + 0.35f * bruit(p * (1 / 12.f), 175), kz = std::floor(n), fz = n - kz;       // rides d'os, parallèles au bord
            const float h = 2.6f + 5.4f * std::exp(-std::max(0.f, z) / 8.5f) + 2.2f * (1 - std::exp(-std::max(0.f, ce) / 2.6f)) - 0.85f * cloche((fz - 0.5f) / 0.16f) * pas(0.6f, 2.5f, ce);
            const float k = dmax(dmax(base - h, -ce, 2.6f), -(base + 6), 1);
            if (k < d) { d = k; if (t) { *t = Trait{}; t->creux = 0.8f * cloche((fz - 0.5f) / 0.13f); t->bord = 1 - pas(0.f, 2.4f, ce); t->teinte = 0.25f; t->piece = 4391; } }
        }
        for (int i = 0; i < 9; ++i) {
            const Ecu& c = E[i];
            if (a > c.a0 + 12 || a < c.a1 - 12) continue;
            const float k = ecu(c, p, base, a, s, 4000 + uint32_t(i) * 9, i == 1 ? 1.9f : 1.45f, t ? &e : nullptr);
            if (k < d) { d = k; if (t) *t = e; }
        }
        // L'œil et son orbite restent libres.
        return dmax(d, -(std::sqrt(carre((o.x + 1) / 1.65f) + carre(o.z + 2.6f) + carre(std::max(0.f, -o.y - 6))) - 9.6f), 2.0f);
    }

    // ---- bec : un étui de corne, lignes de pousse, tranchant usé
    float bec(V3 p, V3 q, float base, bool haut, Trait* t) const {
        const float bm = corps.tete.bouche(q.x), y = std::fabs(q.y);
        const float a0 = (haut ? 101 + 9 * pas(26, 0, y) - 11 * pas(6, -16, q.z) : 99 + 6 * pas(-26, -36, q.z)) + 2.4f * bruit(p * (1 / 9.f), 180);
        const float c = q.x - a0;
        // Lignes de pousse, parallèles à la racine de la corne ; fibres qui filent vers le tranchant.
        const float x = (c + 2.5f * bruit(p * (1 / 16.f), 181)) / 4.6f, ligne = bourrelet(x);
        float h = (haut ? 2.3f : 2.0f) + 0.030f * std::max(0.f, c) + 0.55f * (ligne - 0.6f) * (1 - 0.62f * pas(18, 50, c)) + 0.35f * melange(bruit({q.x / 20, q.y / 2.4f, q.z / 2.4f}, 182), bruit({std::atan2(q.y, q.x - 118) * 13, q.z / 17, 0.5f}, 184), pas(122, 142, q.x));
        h += haut ? 1.6f * cloche(q.y / 4.5f) * pas(100, 118, q.x) * (1 - pas(140, 152, q.x)) : 0;          // arête du bec
        const float fente = std::fabs(bruit({std::atan2(q.y, q.x - 112) * 4.2f, (q.z + 0.3f * q.x) / 34, haut ? 0.5f : 7.5f}, 185)) + 0.020f * std::max(0.f, std::fabs(q.z - bm) - 4);
        h -= 0.95f * std::max(0.f, 1 - fente / 0.055f) * pas(8, 18, c);
        float d = haut ? base : corps.machoire(q, base);
        d = dmax(dmax(d - h, -c * 0.8f, 1.6f), -(d + 5), 1);
        // Le tranchant : une lame usée, deux festons, quelques éclats.
        const float eclat = 2.2f * std::max(0.f, bruit({q.x / 5.f, q.y > 0 ? 3.f : 9.f, 0.5f}, 183) - 0.25f);
        d = haut ? dmax(d, (bm - 1.6f + 0.8f * std::sin(q.x * 0.21f) + eclat) - q.z, 1.0f) : dmax(d, q.z - (bm - 1.7f), 1.4f);
        if (haut) { d = dmin(d, std::max(Corps::narine(q, false) - 0.6f, -c), 3.0f); d = dmax(d, -Corps::narine(q, true), 1.4f); }
        if (t) { *t = Trait{}; t->matiere = CORNE; t->bout = borne(0.08f + 0.62f * pas(0, 50, c) + 0.25f * cloche((q.z - bm) / 5)); t->marche = std::max(0.5f * (1 - ligne) * (1 - 0.6f * pas(18, 50, c)), 0.8f * (1 - pas(0.02f, 0.07f, fente)) * pas(8, 18, c)); t->bord = cloche((q.z - bm) / 2.5f); t->piece = haut ? 4200 : 4201; }
        return d;
    }

    // ---- corne : anneaux serrés au pied, torsade très lente, pointe lisse
    float une_corne(int i, V3 p, Trait* t) const {
        const Fil& f = corne[i];
        if (dehors(f.boite, p) > 38) return dehors(f.boite, p) - 32;
        const Fil::Lieu l = f.lieu(p);
        const float u = l.s / f.longueur, r0 = i == 0 ? 25.0f : 20.0f;
        const float ang = std::atan2(l.haut, l.cote) + 1.5f * u, dist = std::sqrt(l.cote * l.cote + carre(l.haut * 1.10f));
        float r = r0 * std::pow(std::max(0.f, 1 - u), 0.74f) * (1 - 0.10f * u) + 0.8f;
        r += 4.6f * std::exp(-std::max(0.f, l.s - 8) / 8);                                        // la meule, au ras du crâne
        const float x = l.s / melange(8.4f, 13.0f, u) + 0.22f * bruit({l.cote / 14, l.haut / 14, l.s / 30}, 190);
        const float anneau = bourrelet(x);
        r += (2.1f * (anneau - 0.65f)) * (1 - pas(0.45f, 0.8f, u)) * (i == 0 ? 1.f : 0.85f);
        r += 0.55f * std::cos(5 * ang) * (1 - pas(0.7f, 1.f, u)) + 0.30f * bruit({std::cos(ang) * 4.f, std::sin(ang) * 4.f, l.s / 40}, 191);
        const float d = std::sqrt(carre(std::max(0.f, std::fabs(l.hors))) + carre(std::max(0.f, dist - r))) + std::min(0.f, dist - r);
        if (t) { *t = Trait{}; t->matiere = CORNE; t->bout = borne(0.05f + 0.95f * std::pow(u, 0.8f)); t->marche = (1 - anneau) * (1 - pas(0.45f, 0.85f, u)); t->piece = 4300 + i; }
        return d * 0.93f;
    }

    // ---- anneau de cou ou de queue : une selle de plaques, le bord libre vers l'arrière
    float anneau(const Fil& f, const Courbe& cl, const Courbe& ch, const Courbe& cb, V3 p, float s0, float s1, bool vers_queue, float ouverture, int graine, Trait* t) const {
        const Fil::Lieu l = f.lieu(p);
        const float L = cl(l.s), H = l.haut > 0 ? ch(l.s) : cb(l.s), base = Corps::section(l.cote, l.haut, L, H);
        const float ang = std::atan2(std::fabs(l.cote) / L, l.haut / H), arc = ang * 0.5f * (L + H);                   // 0 sur le dos
        const float libre = vers_queue ? s1 - l.s : l.s - s0, cache = vers_queue ? l.s - s0 : s1 - l.s;
        const float lng = s1 - s0, demi = ouverture * 0.5f * (L + H);
        // Un rang sur deux est décalé : quinconce, comme les écailles d'un pangolin. Chaque plaque finit en pointe douce.
        static const float COUPE[2][4] = {{-0.19f, 0.19f, 0.54f, 0.88f}, {0.0f, 0.36f, 0.71f, 1.04f}};
        const float x = arc + 0.9f * bruit(p * (1 / 16.f), 200 + uint32_t(graine));
        const float* C = COUPE[graine & 1];
        int rang = 0;
        while (rang < 2 && x > C[rang + 1] * demi) ++rang;
        const float xa = C[rang] * demi, xb = C[rang + 1] * demi, tt = borne(std::fabs((2 * x - xa - xb) / (xb - xa)));
        const float g = std::max(0.f, std::min(x - xa, xb - x));
        const float cl_ = libre - 5.0f * pas(0.45f, 1.f, arc / demi) + lng * (0.27f * (1 - std::pow(tt, 1.7f)) - 0.10f) + 1.2f * bruit(p * (1 / 7.f), 201) - 2.6f * std::max(0.f, bruit(p * (1 / 10.f), 204) - 0.30f);
        const float cote = (std::min(demi, C[3] * demi) - arc) * 0.95f;
        const float c = dmin(cl_, cote, 9);
        const float v = borne(1 - (libre + 0.17f * lng) / (1.17f * lng)), bombe_c = dmin(g, std::max(0.f, c) + 1, 5) + 1.0f * bruit(p * (1 / 8.f), 202);
        const float e = 0.45f + 0.55f * L / 80;                                                                      // échelle : tout s'affine vers le bout
        const float bombe = 5.6f * e * (1 - std::exp(-std::max(0.f, bombe_c) / (7.5f * e)));
        const float mz = 1.35f * e, nz = (bombe + 0.2f * bruit(p * (1 / 4.5f), 203)) / mz, kz = std::floor(nz), fz = nz - kz, raide = borne(0.55f * 0.75f * std::exp(-std::max(0.f, bombe_c) / (7.5f * e)) / mz, 0.04f, 0.13f);
        float h = (2.4f + 7.4f * std::pow(v, 1.8f)) * e + 0.2f * bombe + 0.8f * mz * (kz + 0.2f * fz + 0.8f * pas(0.52f - raide, 0.52f + raide, fz)) - 2.2f * e * cloche(g / 1.8f);
        h += 2.4f * e * cloche((x - 0.5f * (xa + xb)) / (0.13f * (xb - xa) + 1)) * pas(0.15f, 0.8f, v);                // une carène par plaque
        h += 0.22f * bruit({l.s / 14, arc / 2.2f, float(graine)}, 205);
        h = melange(-3.5f, h, pas(0.f, 10.f * e, cache - 0.10f * lng * tt));                                         // la racine de la plaque plonge dans la peau, plus tôt sur ses côtés
        float d = dmax(dmax(base - h, -c, 2.0f * e), -cache, 1);
        const float dessous = (h - (3.8f * e + 0.9f * std::max(0.f, cl_ - 9)) - base) * 0.75f;                        // l'air sous la lèvre
        d = dmax(dmax(d, dessous, 1.2f), -(base + 7), 1);
        if (t) { *t = Trait{}; t->creux = cloche(g / 2.2f); t->bout = borne(bombe / (5.6f * e)); t->marche = 0.85f * (1 - pas(raide, raide * 1.8f + 0.02f, std::fabs(fz - 0.52f))); t->bord = 1 - pas(0.f, 2.5f, c); t->teinte = 1.3f * (alea(uint32_t(graine * 8 + rang), 13) - 0.5f); t->anneau = 2 * alea(uint32_t(int(kz + (fz > 0.52f)) + 16 * (graine * 8 + rang)), 66) - 1; t->piece = 5000 + graine * 8 + rang; }
        return d;
    }

    struct PiedLame { V3 p, haut; int rang; };                    // la lame se dresse sur la queue, qui descend
    PiedLame pied_lame(const Lame& a) const {
        const Fil::Lieu l = corps.queue.lieu({a.x, 0, 330});
        int k = 1;
        while (k < 7 && l.s > SQ[k + 1]) ++k;
        const V3 haut = unite(corps.queue.vers_haut(l.s));
        return {l.centre + haut * (corps.queue_h(l.s) + 5), haut, k};
    }

    // ---- balancier : une lentille de pendule en os, ses anneaux jamais centrés
    float balancier(V3 p, Trait* t) const {
        const V3 c{-757, 0, 235.5f}, ax = unite(corps.queue.tangente(345));
        const V3 v = p - c;
        const float u = dot(v, ax), w = dot(v, V3{-ax.z, 0, ax.x});                               // u vers le bout, w dans le plan du disque
        const float r = std::sqrt(u * u + w * w), th = std::atan2(w, u), n = 1.5f * bruit({std::cos(th) * 1.3f, std::sin(th) * 1.3f, r / 14}, 210) + 0.5f * bruit(p * (1 / 6.f), 211);
        float d = ellipsoide(V3{u, v.y, w}, {20.5f, 12.0f, 20.5f});
        d = dmin(d, std::sqrt(carre(r - 17.2f) + carre(v.y * 0.72f)) - 4.6f, 4);                  // jante
        d = dmin(d, fuseau(p, {corps.queue.point(312), c - ax * 9, 13.5f, 11}), 11);              // la goutte s'étire vers la queue
        // Anneaux de pousse : le centre dérive à mesure qu'ils grandissent, l'écart change avec les années.
        const float re0 = std::sqrt(carre(u + 4.2f) + carre(w - 3.0f)), re = std::sqrt(carre(u + 4.2f - 0.20f * re0) + carre(w - 3.0f + 0.14f * re0)) + n;
        const float zz = re / 3.4f + 0.45f * std::sin(re * 0.37f + 0.8f), kz = std::floor(zz), fz = zz - kz;
        d += (0.95f * pas(0.36f, 0.64f, fz) - 0.95f * fz) * (1 - pas(13.5f, 15.5f, r)) - 1.5f * cloche(re / 3.2f);
        d -= 0.9f * std::fabs(std::sin(th * 6)) * cloche((r - 19.5f) / 3);                         // douze crans
        if (t) { *t = Trait{}; t->matiere = CARAPACE; t->marche = (1 - pas(0.f, 0.20f, std::fabs(fz - 0.5f))) * (1 - pas(13.5f, 15.5f, r)); t->anneau = 2 * alea(uint32_t(int(std::floor(zz + 0.5f))), 67) - 1; t->bout = borne(1 - r / 20); t->bord = cloche((r - 19.5f) / 2.5f); t->piece = 6000; }
        return d;
    }

    float operator()(const Groupe& g, V3 p, int niveau = 1, Trait* t = nullptr) const {
        const float loin = dehors(g.boite, p);
        if (loin > 12) return loin;
        float d = 1e3f;
        Trait e;
        Trait* pe = t ? &e : nullptr;
        const auto prendre = [&](float q, float k = 0) { if (q < d && t) *t = e; d = k > 0 ? dmin(d, q, k) : std::min(d, q); };
        switch (g.genre) {
            case TETE: {
                const V3 q = Tete::local(p);
                for (int i : {0, 1}) prendre(une_corne(i, p, pe));
                if (q.x > -75 && q.x < 170) {
                    float sigma;
                    const float base = corps.crane(q, &sigma);
                    if (base < 28) {
                        prendre(casque(p, q, base, sigma, pe), 2.5f);
                        if (q.x > 80) prendre(bec(p, q, base, true, pe));
                    } else d = std::min(d, base - 12);
                    const V3 o = V3{q.x, std::fabs(q.y), q.z} - Corps::OEILC;
                    e = Trait{}; e.matiere = OEIL; e.piece = 4400;
                    e.bout = std::sqrt(carre(o.x * 0.66f) + carre(o.z + 0.3f)); e.bord = std::sqrt(o.x * o.x + o.z * o.z); e.teinte = std::atan2(o.z, o.x) / PI;     // pupille couchée, iris, angle des fibres
                    prendre(std::max(norme(o) - Corps::OEILR, -(o.y + 3)));
                }
                break;
            }
            case MACHOIRE: {
                const V3 q = Tete::local(p);
                float sigma;
                prendre(bec(p, q, corps.crane(q, &sigma), false, pe));
                break;
            }
            case COU: prendre(anneau(corps.cou, corps.cou_l, corps.cou_h, corps.cou_b, p, SC[g.rang] - (g.rang == 1 ? 0.f : 9.f), SC[g.rang + 1] + 3, false, 1.62f, 1 + g.rang, pe)); break;
            case QUEUE: {
                if (g.rang < 7) prendre(anneau(corps.queue, corps.queue_l, corps.queue_h, corps.queue_b, p, SQ[g.rang] - 4, SQ[g.rang + 1] + 7, true, 1.95f, 20 + g.rang, pe));
                else { prendre(anneau(corps.queue, corps.queue_l, corps.queue_h, corps.queue_b, p, SQ[7] - 4, 336, true, 2.05f, 20 + g.rang, pe)); prendre(balancier(p, pe)); }
                for (const Lame& a : heures) {
                    const PiedLame b = pied_lame(a);
                    if (b.rang != g.rang) continue;
                    const V3 v = p - b.p, q = tourne_x(V3{dot(v, cross(V3{0, 1, 0}, b.haut)), v.y, dot(v, b.haut)}, a.devers);
                    if (std::fabs(q.y) > 18 || q.z < -8) continue;
                    e = Trait{}; e.matiere = CORNE; e.piece = 3000 + a.graine;
                    prendre(Dos::lame(a, q, niveau, pe), 3);
                }
                break;
            }
            case GENOU: case CUISSE: {
                const auto& j = corps.pattes[g.rang];
                if (p.y * g.cote < 0) return 20;
                const V3 q = Corps::replie(j, p), k = Corps::genou(j);
                float c, b;
                Corps::masses(j, q, c, b);
                const float base = dmin(c, b, 11), y = q.y - k.y;
                // L'arc se mesure autour de l'axe du membre, qui plie au genou.
                const float dz = p.z - k.z, cx = 0.52f * k.x - 2 - (dz > 0 ? 0.24f : 0.28f) * std::fabs(dz), arc = std::atan2(y, q.x - cx) * 46;
                const auto poser = [&](const Ecu& f, uint32_t gr) {
                    if (q.x < cx - 4) { d = std::min(d, 12.f); return; }
                    prendre(ecu(f, p, base, dz + 1.2f * bruit(p * (1 / 24.f), gr + 7), arc + 1.6f * bruit(p * (1 / 24.f), gr + 8), 7000 + gr + uint32_t(g.rang * 3 + (g.cote > 0)) * 40, 1.7f, pe));
                };
                if (g.genre == GENOU) { poser({50, -44, 0, 42, 0, 4.6f, 6.0f, 9.5f}, 0); poser({-14, -84, 0, 31, 0, 3.2f, 5.5f, 6.8f}, 10); }
                else poser({98, 24, 0, 35, 0, 3.4f, 7.5f, 8.0f}, 20);
                break;
            }
            case GRIFFES: {
                const auto& j = corps.pattes[g.rang];
                const V3 c{p.x - j.h.x, (p.y - g.cote * 170) * g.cote, p.z};
                for (int i = 0; i < 4; ++i) {
                    const float a = Corps::angle_griffe(i, g.rang, float(g.cote)), t0 = 1 - 0.10f * std::fabs(i - 1.5f);
                    const V3 q = tourne_z(c, -a);                                                 // x : vers la pointe
                    if (q.x < 24 || std::fabs(q.y) > 32) { d = std::min(d, 8.f); continue; }
                    float u;
                    float s = fuseau({q.x, q.y * 0.86f, q.z}, {{45.f, 0, 17.5f * t0}, {81.f * (0.94f + 0.06f * t0), 0, 1.5f}, 17.0f * t0, 9.4f}, &u);
                    s = dmax(s, -10.0f + 0.4f - q.z, 1.5f);
                    const float libre = pas(27, 11, q.z);                                          // lisse à la racine, là où il sort de la peau
                    s -= libre * (0.42f * bruit({q.y / 1.5f, (q.x + q.z) / 26, float(i + 4 * g.rang)}, 231) + 0.18f * bruit({q.y / 0.55f, (q.x + q.z) / 15, float(i)}, 232));      // fibres de la corne
                    s -= 0.42f * (bourrelet((q.x * 0.75f - q.z * 0.62f) / 3.1f + 0.35f * bruit(p * (1 / 7.f), 230)) - 0.6f) * (1 - 0.7f * u) - 1.1f * std::max(0.f, bruit(p * (1 / 4.5f), 233) - 0.25f) * pas(0.45f, 0.95f, u);   // anneaux de pousse, éclats au bout
                    s = std::max(s, 26 - q.x);
                    if (t) { e = Trait{}; e.matiere = CORNE; e.bout = borne(0.25f + 0.85f * u); e.piece = 8000 + g.rang * 8 + i; }
                    prendre(s);
                }
                break;
            }
        }
        return d;
    }
    // Le tout, pour l'ombre et la vue d'ensemble.
    float tout(V3 p) const { float d = 1e3f; for (const Groupe& g : groupes) { const float l = dehors(g.boite, p); if (l < d) d = std::min(d, l > 12 ? l : (*this)(g, p, 0)); } return d; }
};

}  // namespace titan::ostrelle
