// La couleur d'Ostrelle : ivoire et brun par strates, peau chaude, corne, sève. Tout est en linéaire.
#pragma once
#include "ostrelle.hpp"

namespace titan::ostrelle {

inline V3 srvb(uint32_t h) {
    const auto l = [](float c) { return c <= 0.04045f ? c / 12.92f : std::pow((c + 0.055f) / 1.055f, 2.4f); };
    return {l(float(h >> 16 & 255) / 255), l(float(h >> 8 & 255) / 255), l(float(h & 255) / 255)};
}

// Une rampe de quatre teintes : 0 la plus vieille, 1 la plus jeune.
inline V3 rampe4(float v, V3 a, V3 b, V3 c, V3 d) { v = borne(v) * 3; return v < 1 ? melange(a, b, v) : v < 2 ? melange(b, c, v - 1) : melange(c, d, v - 2); }

// `ciel` : part de ciel visible, 0 à 1.
inline V3 couleur(V3 p, V3 n, const Trait& t, float ciel) {
    static const V3 ivoire = srvb(0xA59A80), brun = srvb(0x7A6E58), nappe = srvb(0x8C8672), sombre = srvb(0x5F5846), terre = srvb(0x443B2E), ocre = srvb(0x967A50), cendre = srvb(0x7E8079), patine = srvb(0x737C5C), lichen = srvb(0xA7A98C),
                    peau0 = srvb(0x58574F), peau1 = srvb(0x7F7B6C), pli = srvb(0x38342E), rose = srvb(0x85735F), ardoise = srvb(0x52575A), clair = srvb(0x9A927E), poudre = srvb(0x867759), corne1 = srvb(0xB3A07C), corne0 = srvb(0x5A4A35), seve = srvb(0xFF9A2E);
    const float g = fbm(p * (1 / 95.f), 3, 201), f = bruit(p * (1 / 14.f), 205), fin = bruit(p * (1 / 4.5f), 206), chaud = bruit(p * (1 / 58.f), 211);
    // Coulures : la pluie descend de siècle en siècle aux mêmes endroits.
    const float coule = pas(0.12f, 0.55f, bruit({p.x / 5.5f, p.y / 5.5f, p.z / 60}, 207)) * pas(0.55f, 0.1f, std::fabs(n.z));
    if (t.matiere == OEIL) {
        static const V3 or_ = srvb(0xE7AE4A), ambre = srvb(0xC07A22), ombre = srvb(0x5C3413), anneau = srvb(0x1E120A), noir = srvb(0x070605), coin = srvb(0x33241B);
        const float r = t.bord, a = t.teinte * PI, fibre = bruit({std::cos(a) * 5.5f, std::sin(a) * 5.5f, r * 0.30f}, 215), fines = bruit({std::cos(a) * 15, std::sin(a) * 15, r * 0.5f}, 216);
        V3 c = melange(or_, ambre, pas(2.0f, 3.9f, r + 0.7f * fibre));                                // l'iris : or près de la pupille, ambre, puis terre d'ombre
        c = melange(c, ombre, 0.85f * pas(3.4f, 4.7f, r + 0.4f * fibre)) * (1 + 0.42f * fibre + 0.30f * fines);
        c = melange(ombre, c, pas(1.55f, 2.35f, t.bout + 0.35f * fibre));
        c = melange(c, anneau, pas(4.45f, 4.85f, r));
        c = melange(c, coin, pas(5.0f, 5.6f, r));
        return melange(noir, c, pas(1.62f, 1.86f, t.bout));
    }
    if (t.matiere == PEAU) {
        const float plaque = t.palier, v = borne(0.44f - n.z * 0.24f + 0.70f * g + 0.25f * t.ventre);
        V3 c = melange(peau0, peau1, borne(v + 0.22f * f));
        c = melange(c, rose, 0.20f * pas(0.10f, 0.60f, chaud + 0.45f * t.ventre));                    // la peau fine laisse voir le sang
        c = melange(c, ardoise, 0.42f * pas(0.0f, 0.5f, -chaud) * (1 - t.ventre));
        c = melange(c, clair, 0.55f * t.ventre);
        c = melange(c, clair, 0.28f * pas(0.22f, 0.50f, bruit(p * (1 / 7.f), 212) + 0.4f * g));      // mouchetures de vieil éléphant
        if (plaque > 0) {                                                                             // plastron : la même chair, durcie en plaques
            V3 q = rampe4(0.62f + 0.25f * t.teinte + 0.20f * t.anneau - 0.35f * g + 0.15f * f, sombre * 1.15f, brun * 1.1f, nappe, ivoire * 0.86f);
            q = melange(q, terre, 0.55f * t.marche);
            c = melange(c, q, 0.80f * plaque);
        }
        c = c * (1 + 0.40f * t.teinte * (1 - plaque) + 0.08f * fin);
        c = melange(c, pli, 0.70f * t.creux);
        const float boue = pas(62, 4, p.z + 14 * f + 6 * fin);
        c = melange(c, poudre, 0.55f * boue);                                                         // les pieds gardent la poussière des pistes
        c = melange(c, terre * 0.9f, 0.40f * pas(14, 0, p.z + 4 * fin));
        c = c * (1 - 0.24f * coule);
        return c * (0.70f + 0.30f * ciel);
    }
    if (t.matiere == CORNE) {
        static const V3 miel = srvb(0xD8A768);
        V3 c = melange(corne0, corne1, borne(t.bout + 0.16f * f + 0.07f * fin));
        c = melange(c, terre, 0.62f * t.marche);
        c = melange(c, brun, 0.34f * pas(0.05f, 0.5f, bruit({p.x / 4.0f, p.y / 4.0f, p.z / 24}, 210)) * (1 - 0.5f * t.bout));   // veines
        if (t.piece >= 3000 && t.piece < 3100) c = melange(c, miel, 0.55f * t.bord);                                         // la fuite d'une lame laisse passer le jour
        else c = melange(c, corne1 * 1.05f, 0.35f * t.bord);
        c = melange(c, terre, 0.45f * t.use);
        return c * (1 - 0.22f * coule) * (0.72f + 0.28f * ciel);
    }
    if (t.matiere == SEVE) return seve * (0.42f + 0.10f * f);
    // Carapace. Le cœur des plaques est vieux et brun, le bord de pousse ivoire ; chaque strate garde la teinte de sa saison.
    const float age = 0.80f - 0.52f * std::pow(borne(t.bout), 1.3f) + 0.40f * t.anneau * (1 - 0.6f * t.palier) + 0.16f * t.teinte - 0.55f * g + 0.12f * f + 0.12f * t.bord;
    V3 c = rampe4(age, sombre, brun, nappe, ivoire);
    c = melange(c, ocre, 0.32f * pas(0.05f, 0.55f, chaud + 0.35f * t.anneau));
    c = melange(c, cendre, 0.40f * pas(0.05f, 0.50f, -chaud - 0.20f * t.anneau));
    c = melange(c, brun, 0.45f * pas(0.05f, 0.5f, bruit({p.x / 26, p.y / 4.0f, p.z / 4.0f}, 208)));   // fibres
    c = melange(c, rampe4(0.72f + 0.35f * f + 0.15f * fin, sombre, brun, nappe, ivoire), 0.60f * t.palier);   // carapace polie par les pas
    c = melange(c, terre, 0.62f * t.marche);
    c = melange(c, terre * 0.9f, 0.38f * t.couche);
    c = melange(c, terre * 0.8f, 0.85f * t.creux);
    c = melange(c, terre * 1.15f, 0.55f * coule);
    c = melange(c, sombre * 0.85f, 0.40f * t.use);
    const float humide = 0.6f * bruit(p * (1 / 60.f), 209) + 0.55f * (1 - ciel) + 0.2f * t.mousse;
    c = melange(c, patine, 0.60f * pas(0.12f, 0.55f, humide) * pas(0.0f, 0.65f, n.z));                 // vert sauge dans les replats qui restent humides
    const Cellule l = cellules(p * (1 / 5.2f), 0.9f, 213);                                            // lichens : des ronds clairs, par colonies
    c = melange(c, lichen, 0.55f * pas(0.40f, 0.24f, l.f1) * pas(0.18f, 0.42f, bruit(p * (1 / 38.f), 214)) * pas(-0.2f, 0.4f, n.z) * (alea(l.id, 5) > 0.35f ? 1.f : 0.f));
    return c * (1 + 0.13f * f + 0.09f * fin) * (0.66f + 0.34f * ciel);
}

// La couche de peinture de la cuisson : la couleur d'abord, puis la terre au fond des creux, la lumière sur les arêtes que l'air a polies.
// `serre` : ouverture à l'échelle de quelques mètres ; cv1, cv2 : courbures à 0,4 m et 1,5 m, positives sur une bosse.
struct Peau { V3 couleur; float rugosite = 0.8f, mousse = 0, seve = 0, usure = 0; };

inline Peau peindre(V3 p, V3 n, const Trait& t, float ciel, float serre, float cv1, float cv2) {
    static const V3 ivoire = srvb(0xB3A88D), terre = srvb(0x3E3528), pli = srvb(0x302C27), peau1 = srvb(0x8C8675), corne1 = srvb(0xBCAA86), corne0 = srvb(0x463726);
    Peau q;
    q.couleur = couleur(p, n, t, 0.62f + 0.38f * ciel);
    const float f = bruit(p * (1 / 11.f), 221), bris = bruit(p * (1 / 2.1f), 222);
    const float fond = borne(0.75f * pas(0.05f, 0.50f, -cv1) + 0.80f * pas(0.03f, 0.34f, -cv2)) * (0.75f + 0.25f * bris) + 0.45f * pas(0.62f, 0.18f, serre);
    const float vive = borne(0.70f * pas(0.07f, 0.46f, cv1 + 0.06f * bris) + 0.75f * pas(0.05f, 0.34f, cv2)) * pas(0.25f, 0.75f, serre) * (1 - 0.8f * t.creux);
    const float plat = pas(0.70f, 0.94f, n.z), creuse = borne(fond);
    switch (t.matiere) {
        case CARAPACE:
            q.couleur = melange(q.couleur, terre, 0.50f * creuse);
            q.couleur = melange(q.couleur, ivoire, 0.42f * vive);
            q.rugosite = 0.76f + 0.14f * creuse - 0.16f * vive - 0.10f * t.palier + 0.05f * f;
            q.mousse = plat * borne(0.55f + 0.45f * f + 0.35f * t.palier + 0.3f * t.mousse) * (1 - 0.6f * vive) + 0.35f * creuse * pas(0.1f, 0.6f, n.z);
            break;
        case PEAU:
            q.couleur = melange(q.couleur, pli, 0.55f * creuse);
            q.couleur = melange(q.couleur, peau1, 0.34f * vive);
            q.rugosite = 0.74f + 0.12f * creuse - 0.12f * vive + 0.04f * f;
            q.mousse = 0.30f * plat * borne(0.5f + 0.5f * f);
            break;
        case CORNE:
            q.couleur = melange(q.couleur, corne0, 0.45f * creuse);
            q.couleur = melange(q.couleur, corne1, 0.38f * vive);
            q.rugosite = 0.50f + 0.25f * t.marche + 0.12f * creuse - 0.12f * t.bout;
            break;
        case SEVE:
            q.couleur = q.couleur * (0.75f + 0.55f * borne(0.5f + cv2 * 2 + 0.4f * f));
            q.rugosite = 0.20f + 0.10f * borne(f);
            break;
        case OEIL: q.rugosite = 0.06f; break;
    }
    q.rugosite = borne(q.rugosite, 0.04f, 1);
    q.mousse = borne(q.mousse);
    q.seve = t.matiere == SEVE ? borne(0.55f + 0.45f * std::max(t.seve, t.bout)) : 0.4f * t.seve;
    q.usure = borne(std::max({vive, 0.6f * t.bord, 0.5f * t.use}));
    return q;
}

}  // namespace titan::ostrelle
