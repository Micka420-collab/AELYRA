// Aperçu rapide d'un maillage : tampon de profondeur, ombre portée, occlusion d'écran, textures. Un juge d'atelier, pas un
// rendu final : il rend un million de triangles en moins d'une seconde, là où Cycles demande une demi-minute.
//
//   voir scene.bin image.ppm
//
// scene.bin (petit-boutiste) : int32 L, H, surechantillon, nTri, nTex, coteTex, nuit, fils, nOmbre (les nOmbre premiers triangles portent ombre) ; float32 vue[12] (lignes droite, haut,
// arrière, position), tanX, tanY, soleil[3], fond_bas[3], fond_haut[3] ; puis P[nTri*9], N[nTri*9], C[nTri*9], UV[nTri*6] en
// float32, M[nTri] en int32 ; enfin, par matière : float32 rgb[3], lueur, métal, rugosité, decoupe ; textures RGBA8 coteTex².
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <functional>
#include <limits>
#include <thread>
#include <vector>

struct V { float x = 0, y = 0, z = 0; };
static V operator+(V a, V b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
static V operator-(V a, V b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
static V operator*(V a, float s) { return {a.x * s, a.y * s, a.z * s}; }
static V operator*(V a, V b) { return {a.x * b.x, a.y * b.y, a.z * b.z}; }
static float dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static V cross(V a, V b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
static V unit(V a) { const float l = std::sqrt(dot(a, a)); return l > 1e-20f ? a * (1 / l) : V{0, 0, 1}; }
static V mix(V a, V b, float t) { return a + (b - a) * t; }

static int fils = 2;
static void partout(int n, const std::function<void(int)>& f) {
    std::atomic<int> k{0};
    std::vector<std::thread> v;
    for (int t = 0; t < fils; ++t) v.emplace_back([&] { for (int i; (i = k++) < n;) f(i); });
    for (auto& t : v) t.join();
}

struct Matiere { float r, g, b, lueur, metal, rugosite, decoupe; };

int main(int argc, char** argv) {
    if (argc < 3) return 2;
    FILE* fi = std::fopen(argv[1], "rb");
    if (!fi) return 3;
    int32_t h[9];
    float cam[12], tx, ty, sol[3], bas[3], haut[3];
    bool ok = std::fread(h, 4, 9, fi) == 9 && std::fread(cam, 4, 12, fi) == 12 && std::fread(&tx, 4, 1, fi) == 1 && std::fread(&ty, 4, 1, fi) == 1 &&
              std::fread(sol, 4, 3, fi) == 3 && std::fread(bas, 4, 3, fi) == 3 && std::fread(haut, 4, 3, fi) == 3;
    const int S = h[2], W = h[0] * S, H = h[1] * S, T = h[3], nTex = h[4], cote = h[5];
    const bool nuit = h[6];
    fils = std::max(1, h[7]);
    const int nOmbre = std::clamp(h[8], 0, T);
    if (!ok || W <= 0 || H <= 0 || T < 0 || int64_t(W) * H > 200000000) return 4;
    std::vector<V> P(size_t(T) * 3), N(P.size()), C(P.size());
    std::vector<float> UV(size_t(T) * 6);
    std::vector<int32_t> M(static_cast<size_t>(T));
    std::vector<Matiere> mat(static_cast<size_t>(nTex));
    ok = std::fread(P.data(), 12, P.size(), fi) == P.size() && std::fread(N.data(), 12, N.size(), fi) == N.size() && std::fread(C.data(), 12, C.size(), fi) == C.size() &&
         std::fread(UV.data(), 4, UV.size(), fi) == UV.size() && std::fread(M.data(), 4, M.size(), fi) == M.size() && std::fread(mat.data(), sizeof(Matiere), mat.size(), fi) == mat.size();
    // Textures et leurs réductions successives.
    std::vector<std::vector<std::vector<uint8_t>>> tex(static_cast<size_t>(nTex));
    for (auto& t : tex) {
        t.emplace_back(size_t(cote) * cote * 4);
        ok = ok && std::fread(t[0].data(), 1, t[0].size(), fi) == t[0].size();
        for (int c = cote / 2; c >= 1; c /= 2) {
            const auto& a = t.back();
            std::vector<uint8_t> b(size_t(c) * c * 4);
            for (int y = 0; y < c; ++y) for (int x = 0; x < c; ++x) for (int k = 0; k < 4; ++k)
                b[size_t(y * c + x) * 4 + k] = uint8_t((a[size_t(2 * y * 2 * c + 2 * x) * 4 + k] + a[size_t(2 * y * 2 * c + 2 * x + 1) * 4 + k] +
                                                        a[size_t((2 * y + 1) * 2 * c + 2 * x) * 4 + k] + a[size_t((2 * y + 1) * 2 * c + 2 * x + 1) * 4 + k] + 2) / 4);
            t.push_back(std::move(b));
        }
    }
    std::fclose(fi);
    if (!ok) return 5;
    float lin[256];
    for (int i = 0; i < 256; ++i) { const float c = i / 255.f; lin[i] = c <= 0.04045f ? c / 12.92f : std::pow((c + 0.055f) / 1.055f, 2.4f); }

    const V D{cam[0], cam[1], cam[2]}, U{cam[3], cam[4], cam[5]}, B{cam[6], cam[7], cam[8]}, O{cam[9], cam[10], cam[11]}, L = unit({sol[0], sol[1], sol[2]});
    // ---- carte d'ombre orthographique, vue du soleil
    const int SM = 2048;
    const V sx = unit(cross(std::fabs(L.z) < 0.99f ? V{0, 0, 1} : V{1, 0, 0}, L)), sy = cross(L, sx);
    V lo{1e30f, 1e30f, 1e30f}, hi{-1e30f, -1e30f, -1e30f};
    for (size_t i = 0; i < size_t(nOmbre) * 3; ++i) { const V& p = P[i]; const V q{dot(p, sx), dot(p, sy), dot(p, L)}; lo = {std::min(lo.x, q.x), std::min(lo.y, q.y), std::min(lo.z, q.z)}; hi = {std::max(hi.x, q.x), std::max(hi.y, q.y), std::max(hi.z, q.z)}; }
    const float ech = SM / std::max({hi.x - lo.x, hi.y - lo.y, 1e-3f}) * 0.998f, texel = 1 / ech;
    std::vector<float> ombre(size_t(SM) * SM, -1e30f);
    // Un tampon par bande horizontale : chaque fil ne touche qu'à la sienne, donc aucun verrou.
    const auto dessiner = [](const V& a, const V& b, const V& c, int y0, int y1, int larg, const auto& pose) {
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
    const int bandes = 32;
    partout(bandes, [&](int b) {
        const int y0 = SM * b / bandes, y1 = SM * (b + 1) / bandes;
        for (int t = 0; t < nOmbre; ++t) {
            V q[3];
            for (int k = 0; k < 3; ++k) { const V& p = P[size_t(t) * 3 + k]; q[k] = {(dot(p, sx) - lo.x) * ech, (dot(p, sy) - lo.y) * ech, dot(p, L)}; }
            if (std::max({q[0].y, q[1].y, q[2].y}) < y0 || std::min({q[0].y, q[1].y, q[2].y}) > y1 || mat[size_t(M[size_t(t)])].decoupe > 0) continue;
            dessiner(q[0], q[1], q[2], y0, y1, SM, [&](int x, int y, float w0, float w1, float w2) { float& z = ombre[size_t(y) * SM + x]; z = std::max(z, w0 * q[0].z + w1 * q[1].z + w2 * q[2].z); });
        }
    });
    // ---- vue : profondeur et identité du triangle
    std::vector<float> Z(size_t(W) * H, 1e30f);
    struct Px { int32_t t = -1; float a = 0, b = 0; };
    std::vector<Px> id(Z.size());
    std::vector<V> E(P.size());
    const float proche = 0.02f;
    partout(64, [&](int b) {
        for (size_t i = P.size() * b / 64; i < P.size() * (b + 1) / 64; ++i) { const V d = P[i] - O; const float z = -dot(d, B); E[i] = {dot(d, D), dot(d, U), z}; }
    });
    const auto ecran = [&](const V& e) { return V{(e.x / (e.z * tx) * 0.5f + 0.5f) * W, (0.5f - e.y / (e.z * ty) * 0.5f) * H, 1 / e.z}; };
    const auto lire = [&](int m, float u, float v, float niveau, float out[4]) {
        const auto& mips = tex[size_t(m)];
        const int l = std::clamp(int(niveau + 0.5f), 0, int(mips.size()) - 1), c = std::max(1, cote >> l);
        u = (u - std::floor(u)) * c - 0.5f; v = (1 - (v - std::floor(v))) * c - 0.5f;
        const int x = int(std::floor(u)), y = int(std::floor(v));
        const float fx = u - x, fy = v - y;
        for (int k = 0; k < 4; ++k) out[k] = 0;
        for (int j = 0; j < 2; ++j) for (int i = 0; i < 2; ++i) {
            const uint8_t* p = &mips[size_t(l)][size_t(((y + j + c) % c) * c + (x + i + c) % c) * 4];
            const float w = (i ? fx : 1 - fx) * (j ? fy : 1 - fy);
            for (int k = 0; k < 3; ++k) out[k] += w * lin[p[k]];
            out[3] += w * p[3] / 255.f;
        }
    };
    std::vector<float> niv(static_cast<size_t>(T));
    for (int t = 0; t < T; ++t) {
        const float* u = &UV[size_t(t) * 6];
        const float au = std::fabs((u[2] - u[0]) * (u[5] - u[1]) - (u[4] - u[0]) * (u[3] - u[1])) * cote * cote;
        const V a = P[size_t(t) * 3], n = cross(P[size_t(t) * 3 + 1] - a, P[size_t(t) * 3 + 2] - a);
        niv[size_t(t)] = au / std::max(1e-12f, std::sqrt(dot(n, n)));      // texels² par m², à ramener au pixel
    }
    const float pix = 2 * tx / W;
    partout(bandes * 2, [&](int b) {
        const int y0 = int(int64_t(H) * b / (bandes * 2)), y1 = int(int64_t(H) * (b + 1) / (bandes * 2));
        for (int t = 0; t < T; ++t) {
            const V* e = &E[size_t(t) * 3];
            if (e[0].z < proche || e[1].z < proche || e[2].z < proche) continue;
            const V q[3] = {ecran(e[0]), ecran(e[1]), ecran(e[2])};
            if (std::max({q[0].y, q[1].y, q[2].y}) < y0 || std::min({q[0].y, q[1].y, q[2].y}) > y1) continue;
            const int m = M[size_t(t)];
            dessiner(q[0], q[1], q[2], y0, y1, W, [&](int x, int y, float w0, float w1, float w2) {
                const float iz = w0 * q[0].z + w1 * q[1].z + w2 * q[2].z, z = 1 / iz;
                const size_t k = size_t(y) * W + x;
                if (z >= Z[k]) return;
                const float b1 = w1 * q[1].z * z, b2 = w2 * q[2].z * z;
                if (mat[size_t(m)].decoupe > 0) {
                    const float* u = &UV[size_t(t) * 6];
                    float c[4];
                    lire(m, u[0] * (1 - b1 - b2) + u[2] * b1 + u[4] * b2, u[1] * (1 - b1 - b2) + u[3] * b1 + u[5] * b2, 0, c);
                    if (c[3] < mat[size_t(m)].decoupe) return;
                }
                Z[k] = z; id[k] = {t, b1, b2};
            });
        }
    });
    // ---- lumière
    std::vector<V> img(size_t(W) * H);
    partout(H, [&](int y) {
        for (int x = 0; x < W; ++x) {
            const size_t k = size_t(y) * W + x;
            const V rayon = unit(D * ((2 * (x + 0.5f) / W - 1) * tx) + U * ((1 - 2 * (y + 0.5f) / H) * ty) - B);
            const V ciel = mix({bas[0], bas[1], bas[2]}, {haut[0], haut[1], haut[2]}, std::clamp(rayon.z * 1.6f + 0.05f, 0.f, 1.f));
            const Px& px = id[k];
            if (px.t < 0) { img[k] = ciel; continue; }
            const size_t i = size_t(px.t) * 3;
            const float w0 = 1 - px.a - px.b;
            const V p = P[i] * w0 + P[i + 1] * px.a + P[i + 2] * px.b, col = C[i] * w0 + C[i + 1] * px.a + C[i + 2] * px.b;
            V n = unit(N[i] * w0 + N[i + 1] * px.a + N[i + 2] * px.b);
            V g = unit(cross(P[i + 1] - P[i], P[i + 2] - P[i]));
            if (dot(g, rayon) > 0) g = g * -1.f;
            if (dot(n, rayon) > 0.15f) n = n * -1.f;
            const Matiere& m = mat[size_t(M[size_t(px.t)])];
            const float* u = &UV[size_t(px.t) * 6];
            const float cosv = std::max(0.15f, -dot(g, rayon));
            float c4[4];
            lire(M[size_t(px.t)], u[0] * w0 + u[2] * px.a + u[4] * px.b, u[1] * w0 + u[3] * px.a + u[5] * px.b,
                 0.5f * std::log2(std::max(1e-6f, niv[size_t(px.t)] * pix * pix * Z[k] * Z[k] / cosv)), c4);
            const V alb = V{c4[0], c4[1], c4[2]} * col;
            // Ombre portée, neuf lectures.
            const float ndl = std::max(0.f, dot(n, L)) * (dot(g, L) > 0 ? 1.f : 0.f);
            float eclaire = 0;
            if (ndl > 0) {
                const V q = p + g * (texel * 1.6f);
                const float ux = (dot(q, sx) - lo.x) * ech, uy = (dot(q, sy) - lo.y) * ech, uz = dot(q, L) + texel * 0.6f;
                for (int j = -1; j <= 1; ++j) for (int i2 = -1; i2 <= 1; ++i2) {
                    const int a = int(ux + i2 * 0.9f), b = int(uy + j * 0.9f);
                    eclaire += a < 0 || b < 0 || a >= SM || b >= SM || ombre[size_t(b) * SM + a] <= uz ? 1.f / 9 : 0.f;
                }
            }
            // Occlusion : la profondeur voisine cache-t-elle le ciel ? Deux échelles.
            float ao = 0;
            const int tir = 14;
            const float jit = ((x * 73 + y * 151) % 64) / 64.f;
            for (int s = 0; s < tir; ++s) {
                const float a = (s + jit) * 2.39996f, r = (s < tir / 2 ? 0.010f : 0.045f) * std::sqrt((s % (tir / 2) + 0.6f) / (tir / 2)) * W;
                const int qx = x + int(std::cos(a) * r), qy = y + int(std::sin(a) * r);
                if (qx < 0 || qy < 0 || qx >= W || qy >= H) continue;
                const float zq = Z[size_t(qy) * W + qx];
                if (zq > 1e29f) continue;
                const V rq = D * ((2 * (qx + 0.5f) / W - 1) * tx) + U * ((1 - 2 * (qy + 0.5f) / H) * ty) - B;
                const V d = O + rq * zq - p;
                const float l = std::sqrt(dot(d, d)), port = 3.0f * r * pix * Z[k];
                ao += std::max(0.f, dot(d, n) / (l + 1e-6f) - 0.12f) * std::max(0.f, 1 - l / (port + 1e-6f));
            }
            const float vis = std::max(0.18f, 1 - 2.6f * ao / tir);
            const V amb = mix(V{bas[0], bas[1], bas[2]} * 0.55f, V{haut[0], haut[1], haut[2]}, n.z * 0.5f + 0.5f) * (nuit ? 0.7f : 0.85f);
            const V soleil = nuit ? V{0.10f, 0.13f, 0.20f} : V{2.55f, 2.15f, 1.70f};
            const V demi = unit(L - rayon);
            const float br = std::pow(std::max(0.f, dot(n, demi)), 2 / std::max(0.02f, m.rugosite * m.rugosite)) * (0.35f / std::max(0.05f, m.rugosite)) * ndl * eclaire;
            const V spec = mix({0.04f, 0.04f, 0.04f}, alb, m.metal), diff = alb * (1 - 0.75f * m.metal);
            const V refl = unit(rayon - n * (2 * dot(rayon, n)));
            const V envr = mix({bas[0], bas[1], bas[2]}, {haut[0], haut[1], haut[2]}, std::clamp(refl.z * 0.5f + 0.5f, 0.f, 1.f));
            const float fr = std::pow(1 - std::max(0.f, -dot(n, rayon)), 5.f) * (1 - m.rugosite);
            img[k] = diff * (soleil * (ndl * eclaire) + amb * vis) + spec * soleil * br + envr * (spec + V{fr, fr, fr} * 0.5f) * (vis * (m.metal > 0.5f ? 1.0f : 0.35f)) + alb * m.lueur * (nuit ? 1.6f : 0.55f);
        }
    });
    // ---- réduction et courbe de réponse
    std::vector<uint8_t> out(size_t(h[0]) * h[1] * 3);
    const auto courbe = [](float c) { c *= 0.74f; c = (c * (2.51f * c + 0.03f)) / (c * (2.43f * c + 0.59f) + 0.14f); return std::pow(std::clamp(c, 0.f, 1.f), 1 / 2.2f); };
    for (int y = 0; y < h[1]; ++y) for (int x = 0; x < h[0]; ++x) {
        V s{};
        for (int j = 0; j < S; ++j) for (int i = 0; i < S; ++i) { const V c = img[size_t(y * S + j) * W + x * S + i]; s = s + V{courbe(c.x), courbe(c.y), courbe(c.z)}; }
        s = s * (255.f / (S * S));
        uint8_t* p = &out[size_t(y * h[0] + x) * 3];
        p[0] = uint8_t(s.x + 0.5f); p[1] = uint8_t(s.y + 0.5f); p[2] = uint8_t(s.z + 0.5f);
    }
    FILE* fo = std::fopen(argv[2], "wb");
    if (!fo) return 6;
    std::fprintf(fo, "P6\n%d %d\n255\n", h[0], h[1]);
    std::fwrite(out.data(), 1, out.size(), fo);
    std::fclose(fo);
    return 0;
}
