// Le sculpteur : du champ de distance d'un Titan aux maillages et aux textures.
//
//   sculpter maille <dos|corps|plaques|tete> <pas> <sortie.bin> [fils] [x0 y0 z0 x1 y1 z1]
//   sculpter cuire <triangles.bin> <cote> <sortie.raw> <ligne0> <ligne1> [fils]
//   sculpter sonder <dos|corps|plaques|tout>          points sur l'entrée, distances sur la sortie
//   sculpter cristaux                                  pied, axe, u, v, hauteur, rayon
//   sculpter loupe <image.ppm> <L> <H> <oeil x y z> <visee x y z> <focale> [fils] [elevation azimut]
//
// La loupe rend le champ lui-même, au grain de la cuisson, sans maillage : une vingtaine de secondes pour régler un relief de près.
//
// Cuire : chaque texel d'un triangle de la version de jeu cherche la vraie surface le long de sa normale et y lit tout.
// triangles.bin : int32 nT ; puis par triangle int32 champ (0 dos, 1 corps, 2 cristaux, 10 + i le i-ième groupe de plaques) et trois coins
// de douze float32 (P, N, tangente, signe, U, V). sortie.raw : treize octets par texel (BC sRVB, N, ORM, M), lignes de haut en bas.
//
// sortie.bin (petit-boutiste) : int32 nV, nT ; float32 P[3nV], N[3nV], C[3nV] (couleur linéaire), A[nV] (ciel visible) ;
// uint8 matière[nV], os[nV] ; int32 pièce[nV] ; float32 E[nV] (distance aux autres pièces du Titan, négative si caché dedans),
// S[nV] (1 : regarde vers le dehors du corps, -1 : dessous de lèvre ou de plaque) ; uint32 T[3nT] ; puis les noms des os, un par ligne.
#include "maillage.hpp"
#include "ostrelle.hpp"
#include "peinture.hpp"

#include <chrono>
#include <cstring>
#include <memory>
#include <string>

using namespace titan;
using namespace titan::ostrelle;

static double maintenant() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

struct Entier {
    Dos dos; Corps corps; Plaques plaques{corps};
    float tout(V3 p) const { return std::min({dos(p, 0), corps(p, 0), plaques.tout(p)}); }
};

// ================================================================ la cuisson
struct Coin { V3 p, n, t; float s, u, v; };
struct Facette { int32_t champ; Coin c[3]; };
static_assert(sizeof(Coin) == 48 && sizeof(Facette) == 148);

static uint8_t octet(float x) { return uint8_t(borne(x) * 255 + 0.5f); }
static uint8_t srvb8(float x) { x = borne(x); return octet(x <= 0.0031308f ? 12.92f * x : 1.055f * std::pow(x, 1 / 2.4f) - 0.055f); }

// La vraie surface, le long de n, à `portee` mètres au plus. On vient du dehors ; si l'on part déjà dedans, on se rapproche.
template <class F> static V3 rejoindre(const F& f, V3 p, V3 n, float portee) {
    float t0 = portee, d0 = f(p + n * t0);
    while (d0 < 0 && t0 > 0.05f) { t0 *= 0.5f; d0 = f(p + n * t0); }
    float bas, haut, vb, vh;                                   // la surface est entre bas (dedans, vb < 0) et haut (dehors, vh > 0)
    if (d0 < 0) {                                              // sous la surface : on en sort
        bas = 0; vb = d0; haut = 0; vh = 0;
        for (float q = 0.35f; q <= portee * 1.4f; q += 0.35f) { const float d = f(p + n * q); if (d > 0) { haut = q; vh = d; break; } bas = q; vb = d; }
        if (haut <= 0) return p;
    } else {
        float t = t0, d = d0;
        haut = t0; vh = d0; bas = -99; vb = 0;
        for (int i = 0; i < 24 && t > -portee; ++i) {
            t -= std::max(0.12f, 0.85f * d);
            d = f(p + n * t);
            if (d < 0) { bas = t; vb = d; break; }
            haut = t; vh = d;
        }
        if (bas < -90) {                                       // rien en face : le point le plus proche fera l'affaire
            V3 q = p;
            for (int i = 0; i < 4; ++i) { float e; const V3 g = gradient(f, q, 0.3f, &e); const float l = std::sqrt(dot(g, g)) + 1e-4f; q += g * (-borne(e / l, -1.f, 1.f) / l); }
            return norme(q - p) < portee * 1.5f ? q : p;
        }
    }
    for (int i = 0; i < 6 && haut - bas > 0.02f; ++i) {        // fausse position, adoucie : deux ou trois lectures suffisent
        const float m = bas + (haut - bas) * borne(vb / (vb - vh), 0.06f, 0.94f), d = f(p + n * m);
        if (std::fabs(d) < 0.004f) return p + n * m;
        if (d < 0) { bas = m; vb = d; vh *= 0.7f; } else { haut = m; vh = d; vb *= 0.7f; }
    }
    return p + n * (bas + (haut - bas) * borne(vb / (vb - vh), 0.f, 1.f));
}

static int cuire(int argc, char** argv) {
    if (argc < 7) return 2;
    FILE* f = std::fopen(argv[2], "rb");
    int32_t nt;
    if (!f || std::fread(&nt, 4, 1, f) != 1) return 3;
    std::vector<Facette> F(static_cast<size_t>(nt));
    if (std::fread(F.data(), sizeof(Facette), F.size(), f) != F.size()) return 3;
    std::fclose(f);
    const int C = std::atoi(argv[3]), l0 = std::atoi(argv[5]), l1 = std::min(C, std::atoi(argv[6]));
    if (argc > 7) fils = std::max(1, std::atoi(argv[7]));
    const double t0 = maintenant();
    const auto e = std::make_unique<Entier>();
    e->dos.avec_cristaux = false;
    // À qui chaque texel : le triangle à l'endroit l'emporte sur le triangle retourné.
    std::vector<int32_t> ou(size_t(C) * size_t(l1 - l0), -1);
    for (int passe = 0; passe < 2; ++passe) for (int32_t i = 0; i < nt; ++i) {
        float x[3], y[3];
        for (int k = 0; k < 3; ++k) { x[k] = F[size_t(i)].c[k].u * C; y[k] = (1 - F[size_t(i)].c[k].v) * C; }
        const float s = (x[1] - x[0]) * (y[2] - y[0]) - (y[1] - y[0]) * (x[2] - x[0]);
        if (std::fabs(s) < 1e-9f || (s < 0) != (passe == 1)) continue;                          // v monte, les lignes descendent : à l'endroit, s < 0
        const int i0 = std::max(0, int(std::ceil(std::min({x[0], x[1], x[2]}) - 0.5f))), i1 = std::min(C - 1, int(std::floor(std::max({x[0], x[1], x[2]}) - 0.5f)));
        const int j0 = std::max(l0, int(std::ceil(std::min({y[0], y[1], y[2]}) - 0.5f))), j1 = std::min(l1 - 1, int(std::floor(std::max({y[0], y[1], y[2]}) - 0.5f)));
        for (int j = j0; j <= j1; ++j) for (int k = i0; k <= i1; ++k) {
            const float X = float(k) + 0.5f, Y = float(j) + 0.5f;
            const float b = ((X - x[0]) * (y[2] - y[0]) - (Y - y[0]) * (x[2] - x[0])) / s, c = ((x[1] - x[0]) * (Y - y[0]) - (y[1] - y[0]) * (X - x[0])) / s;
            if (b < -1e-5f || c < -1e-5f || b + c > 1.00001f) continue;
            ou[size_t(j - l0) * size_t(C) + size_t(k)] = i;
        }
    }
    Volume vol;
    vol.remplir([&](V3 p) { return std::min(e->tout(p), p.z); }, {{-800, -260, -20}, {840, 260, 580}}, 5);
    const double t1 = maintenant();
    std::vector<uint8_t> R(size_t(C) * size_t(l1 - l0) * 13, 0);
    constexpr int LECTURES = 8;
    V3 cloche8[LECTURES];                                                                         // x, y en texels ; z : le poids
    float somme = 0;
    for (int k = 0; k < LECTURES; ++k) {
        const float r = 0.85f * std::sqrt((k + 0.5f) / LECTURES), a_ = k * 2.399963f;
        cloche8[k] = {r * std::cos(a_), r * std::sin(a_), std::exp(-carre(r / 0.62f))};
        somme += cloche8[k].z;
    }
    for (V3& c : cloche8) c.z /= somme;
    std::atomic<size_t> faits{0};
    partout(size_t(l1 - l0), [&](size_t j) {
        for (int i = 0; i < C; ++i) {
            const int32_t id = ou[j * size_t(C) + size_t(i)];
            if (id < 0) continue;
            const Facette& T = F[size_t(id)];
            const Coin &A = T.c[0], &B = T.c[1], &D = T.c[2];
            const float X = (float(i) + 0.5f) / C, Y = 1 - (float(int(j) + l0) + 0.5f) / C;
            const float s = (B.u - A.u) * (D.v - A.v) - (B.v - A.v) * (D.u - A.u);
            const float b = ((X - A.u) * (D.v - A.v) - (Y - A.v) * (D.u - A.u)) / s, c = ((B.u - A.u) * (Y - A.v) - (B.v - A.v) * (X - A.u)) / s, a = 1 - b - c;
            const V3 p0 = A.p * a + B.p * b + D.p * c, nn = A.n * a + B.n * b + D.n * c, tt = A.t * a + B.t * b + D.t * c, n0 = unite(nn);
            const float texel = std::sqrt(norme(cross(B.p - A.p, D.p - A.p)) / (std::fabs(s) + 1e-12f)) / C;      // côté d'un texel, en mètres
            const int ch = T.champ;
            const Plaques::Groupe* g = ch >= 10 ? &e->plaques.groupes[size_t(ch - 10)] : nullptr;
            const auto lit = [&](V3 p, int niveau, Trait* t) { return ch == 0 ? e->dos(p, niveau, t) : ch == 1 ? e->corps(p, niveau, t) : ch == 2 ? e->dos.bouquets(p, t) : e->plaques(*g, p, niveau, t); };
            const auto fin = [&](V3 p) { return lit(p, 2, nullptr); };
            const auto gros = [&](V3 p) { return lit(p, 1, nullptr); };
            const V3 p = ch == 2 ? p0 : rejoindre(gros, p0, n0, 1.8f);
            float m1, m2;
            const float d1 = gros(p);
            gradient(gros, p, 0.38f, &m1);
            const V3 large = gradient(gros, p, 1.5f, &m2);
            const float cv1 = borne((m1 - d1) / 0.38f, -1.f, 1.f), cv2 = borne((m2 - d1) / 1.5f, -1.f, 1.f);        // bosse > 0, creux < 0
            // Huit lectures par texel, en cloche, qui débordent sur les voisins : une rainure plus fine qu'un texel ferait des dents de scie de près.
            const V3 ex = ((B.p - A.p) * (D.v - A.v) - (D.p - A.p) * (B.v - A.v)) * (1 / (s * C)), ey = ((D.p - A.p) * (B.u - A.u) - (B.p - A.p) * (D.u - A.u)) * (1 / (s * C));
            const float eps = borne(0.35f * texel, 0.07f, 0.25f);
            const V3 nd = unite(large + n0 * 0.35f);
            V3 lu[LECTURES], nu[LECTURES], n{};
            Trait tr[LECTURES];
            for (int k = 0; k < LECTURES; ++k) {
                lu[k] = p + ex * cloche8[k].x + ey * cloche8[k].y;
                nu[k] = n0;
                if (ch != 2) {
                    lu[k] += nd * -borne(gros(lu[k]), -0.4f, 0.4f);
                    const V3 g = unite(gradient(fin, lu[k], eps));
                    if (dot(g, g) > 0.5f && dot(g, n0) > -0.5f) nu[k] = g;
                }
                lit(lu[k], 2, &tr[k]);
                n += nu[k] * cloche8[k].z;
            }
            const float accord = borne(norme(n));                                                 // des normales en désordre : une surface plus rugueuse
            n = accord > 0.2f ? unite(n) : n0;
            // Occlusion : le grand volume pour les échelles de dix à soixante mètres, quelques pas dans le champ fin pour les plus petites.
            const V3 nl = unite(large + n * 0.35f);
            const float ciel = vol.ciel(p, unite(n + nl), 28, 80, uint32_t(id * 7 + i));
            float serre = 0, poids = 0;
            for (const float h : {0.9f, 2.2f, 5.0f}) { const float w = 1 / (1 + 0.25f * h); serre += w * borne(gros(p + nl * h) / h); poids += w; }
            serre = borne(0.12f + 0.98f * serre / poids);
            const float ao = borne(std::pow(ciel, 0.85f) * (0.30f + 0.70f * serre));
            Peau q{V3{0, 0, 0}, 0};
            for (int k = 0; k < LECTURES; ++k) {
                const Peau r = peindre(lu[k], nu[k], tr[k], ciel, serre, cv1, cv2);
                const float w = cloche8[k].z;
                q.couleur += r.couleur * w; q.rugosite += r.rugosite * w; q.mousse += r.mousse * w; q.seve += r.seve * w; q.usure += r.usure * w;
            }
            q.rugosite = borne(std::sqrt(carre(q.rugosite) + 0.5f * (1 - accord)));
            // Normale dans le repère du triangle, qui n'est pas renormé : c'est ce que font Blender et Unreal.
            const V3 bt = cross(nn, tt) * D.s;
            const float det = dot(tt, cross(bt, nn));
            V3 m{0, 0, 1};
            if (std::fabs(det) > 1e-6f) m = unite(V3{dot(n, cross(bt, nn)), dot(tt, cross(n, nn)), dot(tt, cross(bt, n))} * (1 / det));
            if (m.z < 0.05f) { m.z = 0.05f; m = unite(m); }
            uint8_t* o = &R[(j * size_t(C) + size_t(i)) * 13];
            o[0] = srvb8(q.couleur.x); o[1] = srvb8(q.couleur.y); o[2] = srvb8(q.couleur.z);
            o[3] = octet(m.x * 0.5f + 0.5f); o[4] = octet(0.5f - m.y * 0.5f); o[5] = octet(m.z * 0.5f + 0.5f);
            o[6] = octet(ao); o[7] = octet(q.rugosite); o[8] = 0;
            o[9] = octet(q.mousse); o[10] = octet(q.seve); o[11] = octet(q.usure); o[12] = std::max<uint8_t>(1, octet(0.5f + vol(p) / 9.f));
            faits.fetch_add(1, std::memory_order_relaxed);
        }
    }, 1);
    FILE* o = std::fopen(argv[4], "r+b");
    if (!o) o = std::fopen(argv[4], "wb");
    if (!o || std::fseek(o, long(size_t(l0) * size_t(C) * 13), SEEK_SET) || std::fwrite(R.data(), 1, R.size(), o) != R.size()) return 3;
    std::fclose(o);
    std::printf("lignes %d a %d : %zu texels en %.1f s (volume %.1f s)\n", l0, l1, faits.load(), maintenant() - t1, t1 - t0);
    return 0;
}

// ================================================================ la loupe : un lancer de rayons dans le champ
static int loupe(int argc, char** argv) {
    if (argc < 12) return 2;
    const int W = std::atoi(argv[3]), H = std::atoi(argv[4]);
    float a[7];
    for (int i = 0; i < 7; ++i) a[i] = float(std::atof(argv[5 + i]));
    if (argc > 12) fils = std::max(1, std::atoi(argv[12]));
    const float es = (argc > 14 ? float(std::atof(argv[13])) : 33.f) * PI / 180, az = (argc > 14 ? float(std::atof(argv[14])) : -108.f) * PI / 180;
    const V3 O{a[0], a[1], a[2]}, B = unite(O - V3{a[3], a[4], a[5]}), D = unite(cross(V3{0, 0, 1}, B)), U = cross(B, D), L{std::cos(es) * std::cos(az), std::cos(es) * std::sin(az), std::sin(es)};
    const float tx = 18 / a[6], ty = tx * float(H) / float(W), pix = 2 * tx / float(W);
    const auto e = std::make_unique<Entier>();
    const auto qui = [&](V3 p, int niveau, float& d) -> int {               // -2 le dos, -1 le corps, sinon le groupe de plaques
        int k = -2;
        d = e->dos(p, niveau);
        if (const float q = e->corps(p, niveau); q < d) { d = q; k = -1; }
        for (size_t i = 0; i < e->plaques.groupes.size(); ++i) {
            const auto& g = e->plaques.groupes[i];
            const float l = dehors(g.boite, p);
            if (l >= d) continue;
            if (const float q = l > 12 ? l : e->plaques(g, p, niveau); q < d) { d = q; k = int(i); }
        }
        return k;
    };
    const auto lit = [&](int k, V3 p, int niveau, Trait* t) { return k == -2 ? e->dos(p, niveau, t) : k == -1 ? e->corps(p, niveau, t) : e->plaques(e->plaques.groupes[size_t(k)], p, niveau, t); };
    const V3 lum{3.05f, 2.55f, 1.95f}, bas{0.72f, 0.78f, 0.82f}, zenith{0.20f, 0.36f, 0.66f}, rebond{0.155f, 0.145f, 0.085f};
    std::vector<uint8_t> out(size_t(W) * size_t(H) * 3);
    partout(size_t(H), [&](size_t j) {
        for (int i = 0; i < W; ++i) {
            const V3 r = unite(D * ((2 * (float(i) + 0.5f) / float(W) - 1) * tx) + U * ((1 - 2 * (float(j) + 0.5f) / float(H)) * ty) - B);
            V3 c = melange(bas, zenith, std::pow(borne(r.z * 1.35f + 0.02f), 0.62f));
            float t = 0.5f, d = 1;
            int k = -3;
            for (int s = 0; s < 400 && t < 3000; ++s) {
                const V3 p = O + r * t;
                if (p.z < 0 && r.z < 0) break;
                k = qui(p, 1, d);
                if (d < 0.35f * pix * t + 0.004f) break;
                t += std::max(0.02f, 0.72f * d);
                k = -3;
            }
            if (k > -3) {
                const V3 p = O + r * t;
                const auto fin = [&](V3 q) { return lit(k, q, 2, nullptr); };
                const auto gros = [&](V3 q) { return lit(k, q, 1, nullptr); };
                const V3 n = unite(gradient(fin, p, borne(0.7f * pix * t, 0.05f, 0.6f)));
                float m1, m2;
                const float d1 = gros(p);
                gradient(gros, p, 0.38f, &m1);
                const V3 nl = unite(gradient(gros, p, 1.5f, &m2) + n * 0.35f);
                Trait tr;
                lit(k, p, 2, &tr);
                float serre = 0, poids = 0, ciel = 0;
                for (const float h : {0.9f, 2.2f, 5.0f}) { const float w = 1 / (1 + 0.25f * h); serre += w * borne(gros(p + nl * h) / h); poids += w; }
                serre = borne(0.12f + 0.98f * serre / poids);
                for (const float h : {10.f, 24.f, 50.f}) { float q; qui(p + nl * h, 0, q); ciel += borne(1.15f * q / h) / 3; }
                const Peau q = peindre(p, n, tr, ciel, serre, borne((m1 - d1) / 0.38f, -1.f, 1.f), borne((m2 - d1) / 1.5f, -1.f, 1.f));
                float ombre = 1;
                if (dot(n, L) > 0) for (float l = 0.6f; l < 260 && ombre > 0.02f;) { float x; qui(p + nl * 0.3f + L * l, 0, x); ombre = std::min(ombre, borne(0.5f + x / (0.03f * l + 0.25f))); l += std::max(0.5f, 0.8f * x); } else ombre = 0;
                const float ndl = std::max(0.f, dot(n, L)) * ombre, ao = std::pow(ciel, 0.85f) * (0.30f + 0.70f * serre);
                const V3 amb = melange(V3{rebond.x * lum.x, rebond.y * lum.y, rebond.z * lum.z} * 0.3f, melange(bas, zenith, 0.55f) * 0.95f, n.z * 0.5f + 0.5f) * ao, l = lum * ndl + amb;
                c = V3{q.couleur.x * l.x, q.couleur.y * l.y, q.couleur.z * l.z} + q.couleur * (tr.matiere == SEVE ? 0.9f : 0.f);
                c = melange(c, melange(bas, zenith, 0.15f) * 0.95f, 1 - std::exp(-t / 7500));
            }
            const auto courbe = [](float x) { x *= 0.62f; x = (x * (2.51f * x + 0.03f)) / (x * (2.43f * x + 0.59f) + 0.14f); return octet(std::pow(borne(x), 1 / 2.2f)); };
            uint8_t* o = &out[(j * size_t(W) + size_t(i)) * 3];
            o[0] = courbe(c.x); o[1] = courbe(c.y); o[2] = courbe(c.z);
        }
    }, 1);
    FILE* f = std::fopen(argv[2], "wb");
    if (!f) return 3;
    std::fprintf(f, "P6\n%d %d\n255\n", W, H);
    std::fwrite(out.data(), 1, out.size(), f);
    std::fclose(f);
    return 0;
}

int main(int argc, char** argv) {
    const std::string ordre = argc > 1 ? argv[1] : "";
    if (ordre == "sonder" && argc >= 3) {           // points « x y z » sur l'entrée, distances sur la sortie
        const auto e = std::make_unique<Entier>();
        const std::string piece = argv[2];
        V3 p;
        while (std::scanf("%f %f %f", &p.x, &p.y, &p.z) == 3) std::printf("%.4f\n", double(piece == "dos" ? e->dos(p) : piece == "corps" ? e->corps(p) : piece == "plaques" ? e->plaques.tout(p) : e->tout(p)));
        return 0;
    }
    if (ordre == "cristaux") {                      // pied, axe, u, v, hauteur, rayon : une ligne par prisme
        const auto d = std::make_unique<Dos>();
        for (const auto& c : d->cristaux) std::printf("%.4f %.4f %.4f %.6f %.6f %.6f %.6f %.6f %.6f %.6f %.6f %.6f %.4f %.4f\n", double(c.pied.x), double(c.pied.y), double(c.pied.z), double(c.axe.x), double(c.axe.y), double(c.axe.z), double(c.u.x), double(c.u.y), double(c.u.z), double(c.v.x), double(c.v.y), double(c.v.z), double(c.haut), double(c.rayon));
        return 0;
    }
    if (ordre == "loupe") return loupe(argc, argv);
    if (ordre == "cuire") return cuire(argc, argv);
    if (ordre != "maille" || argc < 5) { std::fprintf(stderr, "sculpter maille <dos|corps|plaques|tete> <pas> <sortie.bin> [fils] [boite]\n"); return 2; }
    const std::string piece = argv[2];
    const float h = float(std::atof(argv[3]));
    if (argc > 5) fils = std::max(1, std::atoi(argv[5]));
    const auto e = std::make_unique<Entier>();
    e->dos.avec_cristaux = false;
    const bool bornee = argc > 11;
    Boite zone{{-790, -230, -16}, {835, 230, 580}};
    if (bornee) zone = {{float(std::atof(argv[6])), float(std::atof(argv[7])), float(std::atof(argv[8]))}, {float(std::atof(argv[9])), float(std::atof(argv[10])), float(std::atof(argv[11]))}};
    const double t0 = maintenant();
    Maillage m;
    std::vector<uint8_t> O;
    std::vector<std::string> noms;
    if (piece == "dos") m = extraire([&](V3 p) { return e->dos(p); }, bornee ? zone : Boite{{-545, -215, 325}, {530, 215, 520}}, h, 2.1f, bornee);
    else if (piece == "corps") m = extraire([&](V3 p) { return e->corps(p); }, zone, h, 2.1f, bornee);
    else for (const auto& g : e->plaques.groupes) {
        if (piece == "tete" && g.genre != Plaques::TETE && g.genre != Plaques::MACHOIRE) continue;
        const Maillage k = extraire([&](V3 p) { return e->plaques(g, p); }, g.boite, h);
        const uint32_t base = uint32_t(m.P.size());
        m.P.insert(m.P.end(), k.P.begin(), k.P.end()); m.N.insert(m.N.end(), k.N.begin(), k.N.end());
        for (auto t : k.T) m.T.push_back({t[0] + base, t[1] + base, t[2] + base});
        O.insert(O.end(), k.P.size(), uint8_t(noms.size()));
        noms.push_back(g.os);
    }
    if (noms.empty()) noms.push_back("dos");
    const size_t n = m.P.size();
    O.resize(n);
    const double t1 = maintenant();
    Volume vol;
    vol.remplir([&](V3 p) { return std::min(e->tout(p), p.z); }, {{-800, -260, -20}, {840, 260, 580}}, 8);
    const double t2 = maintenant();
    std::vector<V3> C(n);
    std::vector<float> A(n);
    std::vector<uint8_t> M(n);
    std::vector<int32_t> Q(n);
    std::vector<float> E(n), S(n);
    partout(n, [&](size_t i) {
        Trait t;
        if (piece == "dos") e->dos(m.P[i], 1, &t); else if (piece == "corps") e->corps(m.P[i], 1, &t);
        else for (const auto& g : e->plaques.groupes) if (g.os == noms[O[i]]) e->plaques(g, m.P[i], 1, &t);
        A[i] = vol.ciel(m.P[i], m.N[i], 20, 90, uint32_t(i));
        C[i] = couleur(m.P[i], m.N[i], t, A[i]);
        M[i] = t.matiere; Q[i] = t.piece;
        const V3 p = m.P[i];
        if (piece == "dos") { E[i] = e->corps(p, 0); S[i] = dot(m.N[i], e->dos.lire(p).n); }
        else if (piece == "corps") { E[i] = std::min(e->dos(p, 0), e->plaques.tout(p)); S[i] = 1; }
        else { E[i] = std::min(e->corps(p, 0), e->dos(p, 0)); S[i] = dot(m.N[i], unite(gradient([&](V3 q) { return e->corps(q, 0); }, p, 1.5f))); }
    }, 256);
    const double t3 = maintenant();
    FILE* f = std::fopen(argv[4], "wb");
    if (!f) return 3;
    const int32_t tete[2] = {int32_t(n), int32_t(m.T.size())};
    std::fwrite(tete, 4, 2, f);
    std::fwrite(m.P.data(), 12, n, f); std::fwrite(m.N.data(), 12, n, f); std::fwrite(C.data(), 12, n, f); std::fwrite(A.data(), 4, n, f);
    std::fwrite(M.data(), 1, n, f); std::fwrite(O.data(), 1, n, f);
    std::fwrite(Q.data(), 4, n, f); std::fwrite(E.data(), 4, n, f); std::fwrite(S.data(), 4, n, f);
    std::fwrite(m.T.data(), 12, m.T.size(), f);
    for (const auto& s : noms) std::fprintf(f, "%s\n", s.c_str());
    std::fclose(f);
    std::printf("%s a %.2f m : %zu sommets, %zu triangles ; maillage %.1f s, volume %.1f s, couleurs %.1f s\n", piece.c_str(), double(h), n, m.T.size(), t1 - t0, t2 - t1, t3 - t2);
    return 0;
}
