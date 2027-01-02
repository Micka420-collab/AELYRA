// Le grand angle : un Titan dans son paysage, pour juger silhouette, masses et matières avant Unreal. Même principe que
// voir.cpp (tampon de profondeur, une seconde par image), avec ce qui manque pour lire 1 560 m : brume, ciel, sol vivant,
// occlusion venue du maillage, cartes de relief et de couleur cuites, lues avec les tangentes mêmes de la cuisson.
//
//   regarder scene.bin image.ppm
//
// scene.bin (petit-boutiste) : int32 L, H, S, nTri, nMat, nCartes, fils, nOmbre ; float32 droite[3], haut[3], arriere[3],
// oeil[3], tanX, tanY, soleil[3], lumiere[3], ciel_bas[3], ciel_haut[3], brume, exposition ; puis P[9T], N[9T], C[9T] en float32,
// A[3T], UV[6T], G[12T] (tangente et signe par coin, nuls s'il n'y en a pas), M[T] en int32 ; matières : float32 lueur, métal, rugosité, carte (indice ou -1), sol (0 ou 1), deux de réserve ;
// cartes : int32 côté, puis couleur RGB8 sRVB, relief RGB8 (DirectX), ORM RGB8.
#include "champ.hpp"

#include <atomic>
#include <cstdio>
#include <functional>
#include <thread>

using namespace titan;

static int fils = 3;
static void partout(int n, const std::function<void(int)>& f) {
    std::atomic<int> k{0};
    std::vector<std::thread> v;
    for (int t = 0; t < fils; ++t) v.emplace_back([&] { for (int i; (i = k++) < n;) f(i); });
    for (auto& t : v) t.join();
}
static V3 fois(V3 a, V3 b) { return {a.x * b.x, a.y * b.y, a.z * b.z}; }

struct Matiere { float lueur, metal, rugosite, carte, sol, r1, r2; };
struct Carte {
    int cote = 0;
    std::vector<std::vector<uint8_t>> bc, n, orm;
    static void reduire(std::vector<std::vector<uint8_t>>& m, int cote) {
        for (int c = cote / 2; c >= 1; c /= 2) {
            const auto& a = m.back();
            std::vector<uint8_t> b(size_t(c) * size_t(c) * 3);
            for (int y = 0; y < c; ++y) for (int x = 0; x < c; ++x) for (int k = 0; k < 3; ++k)
                b[size_t(y * c + x) * 3 + size_t(k)] = uint8_t((a[(size_t(2 * y) * size_t(2 * c) + size_t(2 * x)) * 3 + size_t(k)] + a[(size_t(2 * y) * size_t(2 * c) + size_t(2 * x + 1)) * 3 + size_t(k)] +
                                                              a[(size_t(2 * y + 1) * size_t(2 * c) + size_t(2 * x)) * 3 + size_t(k)] + a[(size_t(2 * y + 1) * size_t(2 * c) + size_t(2 * x + 1)) * 3 + size_t(k)] + 2) / 4);
            m.push_back(std::move(b));
        }
    }
    static V3 lire(const std::vector<std::vector<uint8_t>>& m, int cote, float u, float v, float niveau) {
        const float nv = borne(niveau, 0, float(m.size() - 1));
        const int l0 = int(nv);
        V3 r[2];
        for (int q = 0; q < 2; ++q) {
            const int l = std::min(l0 + q, int(m.size()) - 1), c = std::max(1, cote >> l);
            const float x = (u - std::floor(u)) * c - 0.5f, y = (1 - (v - std::floor(v))) * c - 0.5f;
            const int ix = int(std::floor(x)), iy = int(std::floor(y));
            const float fx = x - ix, fy = y - iy;
            for (int j = 0; j < 2; ++j) for (int i = 0; i < 2; ++i) {
                const uint8_t* p = &m[size_t(l)][(size_t((iy + j + c) % c) * size_t(c) + size_t((ix + i + c) % c)) * 3];
                r[q] += V3{float(p[0]), float(p[1]), float(p[2])} * ((i ? fx : 1 - fx) * (j ? fy : 1 - fy) / 255.f);
            }
        }
        return melange(r[0], r[1], nv - l0);
    }
};

int main(int argc, char** argv) {
    if (argc < 3) return 2;
    FILE* fi = std::fopen(argv[1], "rb");
    if (!fi) return 3;
    int32_t h[8];
    float g[28];
    bool ok = std::fread(h, 4, 8, fi) == 8 && std::fread(g, 4, 28, fi) == 28;
    const int S = h[2], W = h[0] * S, H = h[1] * S;
    const size_t T = size_t(h[3]), nMat = size_t(h[4]), nCartes = size_t(h[5]), nOmbre = std::min(T, size_t(h[7]));
    fils = std::max(1, h[6]);
    if (!ok || W <= 0 || H <= 0 || int64_t(W) * H > 100000000) return 4;
    const V3 D{g[0], g[1], g[2]}, U{g[3], g[4], g[5]}, B{g[6], g[7], g[8]}, O{g[9], g[10], g[11]};
    const float tx = g[12], ty = g[13];
    const V3 L = unite({g[14], g[15], g[16]}), lum{g[17], g[18], g[19]}, bas{g[20], g[21], g[22]}, zenith{g[23], g[24], g[25]};
    const float brume = g[26], expo = g[27];
    std::vector<V3> P(T * 3), N(T * 3), C(T * 3);
    std::vector<float> A(T * 3), UV(T * 6), G(T * 12);
    std::vector<int32_t> M(T);
    std::vector<Matiere> mat(nMat);
    ok = std::fread(P.data(), 12, P.size(), fi) == P.size() && std::fread(N.data(), 12, N.size(), fi) == N.size() && std::fread(C.data(), 12, C.size(), fi) == C.size() && std::fread(A.data(), 4, A.size(), fi) == A.size() &&
         std::fread(UV.data(), 4, UV.size(), fi) == UV.size() && std::fread(G.data(), 4, G.size(), fi) == G.size() && std::fread(M.data(), 4, M.size(), fi) == M.size() && std::fread(mat.data(), sizeof(Matiere), nMat, fi) == nMat;
    std::vector<Carte> cartes(nCartes);
    for (auto& c : cartes) {
        int32_t q;
        ok = ok && std::fread(&q, 4, 1, fi) == 1;
        if (!ok) return 5;
        c.cote = q;
        for (auto* m : {&c.bc, &c.n, &c.orm}) { m->emplace_back(size_t(q) * size_t(q) * 3); ok = ok && std::fread((*m)[0].data(), 1, (*m)[0].size(), fi) == (*m)[0].size(); Carte::reduire(*m, q); }
    }
    std::fclose(fi);
    if (!ok) return 5;
    float lin[256];
    for (int i = 0; i < 256; ++i) { const float c = i / 255.f; lin[i] = c <= 0.04045f ? c / 12.92f : std::pow((c + 0.055f) / 1.055f, 2.4f); }
    const auto lineaire = [&](V3 c) { const auto f = [&](float x) { const float q = borne(x) * 255; const int i = std::min(254, int(q)); return lin[i] + (lin[i + 1] - lin[i]) * (q - i); }; return V3{f(c.x), f(c.y), f(c.z)}; };

    // ---- carte d'ombre
    const int SM = 6144;
    const V3 sx = unite(cross(V3{0, 0, 1}, L)), sy = cross(L, sx);
    V3 lo{1e30f, 1e30f, 1e30f}, hi{-1e30f, -1e30f, -1e30f};
    for (size_t i = 0; i < nOmbre * 3; ++i) { const V3 q{dot(P[i], sx), dot(P[i], sy), dot(P[i], L)}; lo = {std::min(lo.x, q.x), std::min(lo.y, q.y), std::min(lo.z, q.z)}; hi = {std::max(hi.x, q.x), std::max(hi.y, q.y), std::max(hi.z, q.z)}; }
    const float ech = SM / std::max({hi.x - lo.x, hi.y - lo.y, 1e-3f}) * 0.998f, texel = 1 / ech;
    std::vector<float> ombre(size_t(SM) * SM, -1e30f);
    const auto dessiner = [](const V3& a, const V3& b, const V3& c, int y0, int y1, int larg, const auto& pose) {
        const float aire = (b.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b.y - a.y);
        if (std::fabs(aire) < 1e-12f) return;
        const int xa = std::max(0, int(std::floor(std::min({a.x, b.x, c.x})))), xb = std::min(larg - 1, int(std::ceil(std::max({a.x, b.x, c.x}))));
        const int ya = std::max(y0, int(std::floor(std::min({a.y, b.y, c.y})))), yb = std::min(y1 - 1, int(std::ceil(std::max({a.y, b.y, c.y}))));
        const float inv = 1 / aire;
        for (int y = ya; y <= yb; ++y) for (int x = xa; x <= xb; ++x) {
            const float px = x + 0.5f, py = y + 0.5f;
            const float w1 = ((px - a.x) * (c.y - a.y) - (c.x - a.x) * (py - a.y)) * inv, w2 = ((b.x - a.x) * (py - a.y) - (px - a.x) * (b.y - a.y)) * inv, w0 = 1 - w1 - w2;
            if (w0 >= 0 && w1 >= 0 && w2 >= 0) pose(x, y, w0, w1, w2);
        }
    };
    const int bandes = 48;
    partout(bandes, [&](int b) {
        const int y0 = SM * b / bandes, y1 = SM * (b + 1) / bandes;
        for (size_t t = 0; t < nOmbre; ++t) {
            V3 q[3];
            for (size_t k = 0; k < 3; ++k) { const V3& p = P[t * 3 + k]; q[k] = {(dot(p, sx) - lo.x) * ech, (dot(p, sy) - lo.y) * ech, dot(p, L)}; }
            if (std::max({q[0].y, q[1].y, q[2].y}) < y0 || std::min({q[0].y, q[1].y, q[2].y}) > y1) continue;
            dessiner(q[0], q[1], q[2], y0, y1, SM, [&](int x, int y, float w0, float w1, float w2) { float& z = ombre[size_t(y) * SM + size_t(x)]; z = std::max(z, w0 * q[0].z + w1 * q[1].z + w2 * q[2].z); });
        }
    });
    // ---- visibilité
    std::vector<float> Z(size_t(W) * size_t(H), 1e30f);
    struct Px { int32_t t = -1; float a = 0, b = 0; };
    std::vector<Px> id(Z.size());
    std::vector<V3> E(P.size());
    partout(64, [&](int b) { for (size_t i = P.size() * size_t(b) / 64; i < P.size() * size_t(b + 1) / 64; ++i) { const V3 d = P[i] - O; E[i] = {dot(d, D), dot(d, U), -dot(d, B)}; } });
    const float proche = 0.2f;
    const auto ecran = [&](const V3& e) { return V3{(e.x / (e.z * tx) * 0.5f + 0.5f) * W, (0.5f - e.y / (e.z * ty) * 0.5f) * H, 1 / e.z}; };
    partout(bandes * 2, [&](int b) {
        const int y0 = int(int64_t(H) * b / (bandes * 2)), y1 = int(int64_t(H) * (b + 1) / (bandes * 2));
        for (size_t t = 0; t < T; ++t) {
            const V3* e = &E[t * 3];
            if (e[0].z < proche || e[1].z < proche || e[2].z < proche) continue;
            const V3 q[3] = {ecran(e[0]), ecran(e[1]), ecran(e[2])};
            if (std::max({q[0].y, q[1].y, q[2].y}) < y0 || std::min({q[0].y, q[1].y, q[2].y}) > y1) continue;
            dessiner(q[0], q[1], q[2], y0, y1, W, [&](int x, int y, float w0, float w1, float w2) {
                const float z = 1 / (w0 * q[0].z + w1 * q[1].z + w2 * q[2].z);
                const size_t k = size_t(y) * size_t(W) + size_t(x);
                if (z < Z[k]) { Z[k] = z; id[k] = {int32_t(t), w1 * q[1].z * z, w2 * q[2].z * z}; }
            });
        }
    });
    const float pix = 2 * tx / W;
    // ---- lumière
    std::vector<V3> img(Z.size());
    const auto cielde = [&](V3 r) {
        V3 c = melange(bas, zenith, std::pow(borne(r.z * 1.35f + 0.02f), 0.62f));
        const float s = std::max(0.f, dot(r, L));
        c += lum * (0.10f * std::pow(s, 6.f) + 0.35f * std::pow(s, 90.f));
        if (r.z > 0.02f) {                                                                // voiles de nuages, très doux
            const V3 q{r.x / (r.z + 0.10f) * 1.3f, r.y / (r.z + 0.10f) * 1.3f, 0.5f};
            const float n = fbm(q, 4, 900) + 0.35f * fbm(q * 0.35f, 2, 910);
            c = melange(c, bas * 1.25f + lum * 0.05f, 0.55f * pas(0.02f, 0.55f, n) * pas(0.02f, 0.2f, r.z));
        }
        return c;
    };
    partout(H, [&](int y) {
        for (int x = 0; x < W; ++x) {
            const size_t k = size_t(y) * size_t(W) + size_t(x);
            const V3 rayon = unite(D * ((2 * (x + 0.5f) / W - 1) * tx) + U * ((1 - 2 * (y + 0.5f) / H) * ty) - B);
            const Px& px = id[k];
            if (px.t < 0) { img[k] = cielde(rayon); continue; }
            const size_t i = size_t(px.t) * 3;
            const float w0 = 1 - px.a - px.b;
            const V3 p = P[i] * w0 + P[i + 1] * px.a + P[i + 2] * px.b;
            const V3 nn = N[i] * w0 + N[i + 1] * px.a + N[i + 2] * px.b;
            V3 col = C[i] * w0 + C[i + 1] * px.a + C[i + 2] * px.b, n = unite(nn);
            const V3 e1 = P[i + 1] - P[i], e2 = P[i + 2] - P[i];
            V3 geo = unite(cross(e1, e2));
            const Matiere& m = mat[size_t(M[size_t(px.t)])];
            float occ = A[i] * w0 + A[i + 1] * px.a + A[i + 2] * px.b, rug = m.rugosite;
            const float dist = Z[k];
            if (m.carte >= 0) {
                const Carte& c = cartes[size_t(m.carte)];
                const float* u = &UV[size_t(px.t) * 6];
                const float cu = u[0] * w0 + u[2] * px.a + u[4] * px.b, cv = u[1] * w0 + u[3] * px.a + u[5] * px.b;
                const float du1 = u[2] - u[0], dv1 = u[3] - u[1], du2 = u[4] - u[0], dv2 = u[5] - u[1], det = du1 * dv2 - du2 * dv1;
                const float dens = std::sqrt(std::fabs(det) / std::max(1e-12f, norme(cross(e1, e2)))) * c.cote;          // texels par mètre
                const float niveau = std::log2(std::max(1e-4f, dens * pix * dist / std::sqrt(std::max(0.12f, -dot(geo, rayon)))));
                col = lineaire(Carte::lire(c.bc, c.cote, cu, cv, niveau));
                const V3 orm = Carte::lire(c.orm, c.cote, cu, cv, niveau), rel = Carte::lire(c.n, c.cote, cu, cv, niveau);
                occ = orm.x; rug = orm.y;
                const float* q = &G[size_t(px.t) * 12];
                if (q[3] != 0) {                                                                 // comme Unreal : trois axes interpolés, sans les renormer
                    const V3 tg = V3{q[0], q[1], q[2]} * w0 + V3{q[4], q[5], q[6]} * px.a + V3{q[8], q[9], q[10]} * px.b;
                    n = unite(tg * (rel.x * 2 - 1) - cross(nn, tg) * (q[3] * (rel.y * 2 - 1)) + nn * std::max(0.05f, rel.z * 2 - 1));
                } else if (std::fabs(det) > 1e-14f) {                                            // à défaut : repère du triangle, redressé sur la normale
                    V3 tg = (e1 * dv2 - e2 * dv1) * (1 / det);
                    tg = unite(tg - n * dot(tg, n));
                    const V3 bt = cross(n, tg) * (det > 0 ? 1.f : -1.f);
                    n = unite(tg * (rel.x * 2 - 1) - bt * (rel.y * 2 - 1) + n * std::max(0.05f, rel.z * 2 - 1));      // vert inversé : DirectX
                }
            }
            if (dot(geo, rayon) > 0) geo = -geo;
            if (dot(n, rayon) > 0.25f) n = unite(n - rayon * (dot(n, rayon) - 0.05f));
            if (m.sol > 0.5f) {                                                                  // steppe : nappes, sentiers, grain qui s'efface au loin
                const float a = fbm(p * (1 / 900.f), 4, 800), b = fbm(p * (1 / 140.f), 3, 810), c = bruit(p * (1 / 22.f), 820) * pas(3500, 600, dist), f = bruit(p * (1 / 4.f), 830) * pas(900, 120, dist);
                col = melange(V3{0.115f, 0.135f, 0.052f}, V3{0.215f, 0.180f, 0.090f}, pas(-0.35f, 0.45f, a + 0.35f * b));
                col = melange(col, V3{0.045f, 0.070f, 0.030f}, 0.75f * pas(0.12f, 0.42f, b + 0.3f * a));
                col = col * (1 + 0.22f * c + 0.20f * f);
                n = unite(V3{0.16f * bruit(p * (1 / 60.f), 840) + 0.10f * f, 0.16f * bruit(p * (1 / 60.f), 841) + 0.10f * c, 1});
            }
            float eclaire = 0;
            const float ndl = std::max(0.f, dot(n, L)) * pas(-0.06f, 0.10f, dot(geo, L));
            if (ndl > 0) {
                const V3 q = p + geo * (texel * 2.2f);
                const float ux = (dot(q, sx) - lo.x) * ech, uy = (dot(q, sy) - lo.y) * ech, uz = dot(q, L) + texel * 1.0f;
                for (int s = 0; s < 12; ++s) {
                    const float ang = (s + ((x * 31 + y * 57) % 16) / 16.f) * 2.39996f, r = 1.9f * std::sqrt((s + 0.5f) / 12);
                    const int a = int(ux + r * std::cos(ang)), b = int(uy + r * std::sin(ang));
                    eclaire += a < 0 || b < 0 || a >= SM || b >= SM || ombre[size_t(b) * SM + size_t(a)] <= uz ? 1.f / 12 : 0.f;
                }
            }
            // Petite occlusion d'écran : contacts et sillons que le volume ne voit pas.
            float ao = 0;
            const float jit = ((x * 73 + y * 151) % 64) / 64.f;
            for (int s = 0; s < 12; ++s) {
                const float a = (s + jit) * 2.39996f, r = (s < 6 ? 0.0035f : 0.014f) * std::sqrt((s % 6 + 0.6f) / 6) * W;
                const int qx = x + int(std::cos(a) * r), qy = y + int(std::sin(a) * r);
                if (qx < 0 || qy < 0 || qx >= W || qy >= H) continue;
                const float zq = Z[size_t(qy) * size_t(W) + size_t(qx)];
                if (zq > 1e29f) continue;
                const V3 rq = D * ((2 * (qx + 0.5f) / W - 1) * tx) + U * ((1 - 2 * (qy + 0.5f) / H) * ty) - B;
                const V3 d = O + rq * zq - p;
                const float l = norme(d), port = 2.5f * r * pix * dist;
                ao += std::max(0.f, dot(d, n) / (l + 1e-6f) - 0.10f) * std::max(0.f, 1 - l / (port + 1e-6f));
            }
            occ *= std::max(0.25f, 1 - 2.2f * ao / 12);
            const V3 rebond{0.155f, 0.145f, 0.085f};
            const float dehorsv = n.z * 0.5f + 0.5f;
            const V3 amb = melange(fois(rebond, lum * (0.55f * std::max(0.25f, L.z))), melange(bas, zenith, 0.55f) * 0.95f, dehorsv) * occ;
            const V3 vue = -rayon, demi = unite(L + vue);
            const float al = std::max(0.03f, rug * rug), nh = std::max(0.f, dot(n, demi)), nv = std::max(0.05f, dot(n, vue));
            const float dd = al * al / (PI * carre(nh * nh * (al * al - 1) + 1)), vis = 0.5f / (std::max(0.02f, ndl) * (nv * (1 - al) + al) + nv * (std::max(0.02f, ndl) * (1 - al) + al));
            const float fr = 0.04f + 0.96f * std::pow(1 - std::max(0.f, dot(vue, demi)), 5.f);
            const V3 refl = rayon - n * (2 * dot(rayon, n));
            const V3 env = melange(fois(rebond, lum * 0.4f), melange(bas, zenith, 0.4f), pas(-0.3f, 0.5f, refl.z));
            V3 c = fois(col, lum * (ndl * eclaire) + amb) + lum * (dd * vis * fr * ndl * eclaire * PI) + env * ((0.04f + 0.5f * std::pow(1 - nv, 5.f) * (1 - rug)) * occ) + col * m.lueur;
            // Brume : l'air des grandes distances, plus dense près du sol.
            const float hm = 0.5f * (p.z + O.z), op = 1 - std::exp(-dist * brume * std::exp(-std::max(0.f, hm) / 900));
            V3 air = melange(bas, zenith, 0.15f) * 0.95f;
            air += lum * (0.10f * std::pow(std::max(0.f, dot(rayon, L)), 5.f));
            img[k] = melange(c, air, op);
        }
    });
    // ---- réduction, courbe filmique
    std::vector<uint8_t> out(size_t(h[0]) * size_t(h[1]) * 3);
    const auto courbe = [&](float c) { c *= expo; c = (c * (2.51f * c + 0.03f)) / (c * (2.43f * c + 0.59f) + 0.14f); return std::pow(borne(c), 1 / 2.2f); };
    for (int y = 0; y < h[1]; ++y) for (int x = 0; x < h[0]; ++x) {
        V3 s{};
        for (int j = 0; j < S; ++j) for (int i = 0; i < S; ++i) { const V3 c = img[size_t(y * S + j) * size_t(W) + size_t(x * S + i)]; s += V3{courbe(c.x), courbe(c.y), courbe(c.z)}; }
        s = s * (255.f / (S * S));
        uint8_t* q = &out[(size_t(y) * size_t(h[0]) + size_t(x)) * 3];
        q[0] = uint8_t(s.x + 0.5f); q[1] = uint8_t(s.y + 0.5f); q[2] = uint8_t(s.z + 0.5f);
    }
    FILE* fo = std::fopen(argv[2], "wb");
    if (!fo) return 6;
    std::fprintf(fo, "P6\n%d %d\n255\n", h[0], h[1]);
    std::fwrite(out.data(), 1, out.size(), fo);
    std::fclose(fo);
    return 0;
}
