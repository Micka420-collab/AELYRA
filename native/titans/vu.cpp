// Ce qu'on peut voir d'un Titan : chaque sommet compte les directions d'où rien ne le cache.
//
//   vu <directions> <pixel en mètres> a.bin b.bin c.bin       ->  a.bin.vu, b.bin.vu, c.bin.vu (uint16 par sommet)
//
// Les maillages (écrits par `sculpter maille`) se cachent entre eux. Chaque direction est une image de profondeur sans
// perspective ; un sommet est vu s'il affleure à la surface de cette image.
#include "maillage.hpp"

#include <cstdlib>
#include <cstring>
#include <string>

using namespace titan;

int main(int argc, char** argv) {
    if (argc < 4) { std::fprintf(stderr, "vu <directions> <pixel> <maillages .bin>\n"); return 2; }
    const int nd = std::atoi(argv[1]);
    const float px = float(std::atof(argv[2]));
    std::vector<V3> P, N;
    std::vector<std::array<uint32_t, 3>> T;
    std::vector<size_t> bornes{0};
    for (int a = 3; a < argc; ++a) {
        FILE* f = std::fopen(argv[a], "rb");
        int32_t t[2];
        if (!f || std::fread(t, 4, 2, f) != 2) { std::fprintf(stderr, "illisible : %s\n", argv[a]); return 3; }
        const size_t b = P.size(), n = size_t(t[0]), m = size_t(t[1]), q = T.size();
        P.resize(b + n); N.resize(b + n); T.resize(q + m);
        bool ok = std::fread(P.data() + b, 12, n, f) == n && std::fread(N.data() + b, 12, n, f) == n;
        ok = ok && std::fseek(f, long(n * (12 + 4 + 1 + 1 + 12)), SEEK_CUR) == 0 && std::fread(T.data() + q, 12, m, f) == m;
        std::fclose(f);
        if (!ok) { std::fprintf(stderr, "tronque : %s\n", argv[a]); return 3; }
        for (size_t i = q; i < q + m; ++i) for (auto& s : T[i]) s += uint32_t(b);
        bornes.push_back(b + n);
    }
    std::vector<std::atomic<uint16_t>> vu(P.size());
    partout(size_t(nd), [&](size_t k) {
        const float z = 1 - 2 * (float(k) + 0.5f) / nd, r = std::sqrt(1 - z * z), a = float(k) * 2.399963f;
        const V3 d{r * std::cos(a), r * std::sin(a), z}, u = unite(std::fabs(z) < 0.9f ? cross(V3{0, 0, 1}, d) : cross(V3{1, 0, 0}, d)), v = cross(d, u);      // d pointe vers l'œil
        float x0 = 1e9f, x1 = -1e9f, y0 = 1e9f, y1 = -1e9f;
        std::vector<V3> Q(P.size());
        for (size_t i = 0; i < P.size(); ++i) {
            Q[i] = {dot(P[i], u) / px, dot(P[i], v) / px, dot(P[i], d)};
            x0 = std::min(x0, Q[i].x); x1 = std::max(x1, Q[i].x); y0 = std::min(y0, Q[i].y); y1 = std::max(y1, Q[i].y);
        }
        const int W = int(x1 - x0) + 4, H = int(y1 - y0) + 4;
        std::vector<float> Z(size_t(W) * size_t(H), -1e9f);
        for (auto& q : Q) { q.x += 1.5f - x0; q.y += 1.5f - y0; }
        for (const auto& t : T) {
            const V3 &A = Q[t[0]], &B = Q[t[1]], &C = Q[t[2]];
            const float s = (B.x - A.x) * (C.y - A.y) - (B.y - A.y) * (C.x - A.x);
            if (std::fabs(s) < 1e-9f) continue;                                             // les deux faces cachent
            const int i0 = int(std::ceil(std::min({A.x, B.x, C.x}) - 0.5f)), i1 = int(std::floor(std::max({A.x, B.x, C.x}) - 0.5f));
            const int j0 = int(std::ceil(std::min({A.y, B.y, C.y}) - 0.5f)), j1 = int(std::floor(std::max({A.y, B.y, C.y}) - 0.5f));
            const float is = 1 / s;
            for (int j = j0; j <= j1; ++j) for (int i = i0; i <= i1; ++i) {
                const float X = float(i) + 0.5f, Y = float(j) + 0.5f;
                const float wb = ((X - A.x) * (C.y - A.y) - (Y - A.y) * (C.x - A.x)) * is, wc = ((B.x - A.x) * (Y - A.y) - (B.y - A.y) * (X - A.x)) * is;
                if (wb < 0 || wc < 0 || wb + wc > 1) continue;
                float& e = Z[size_t(j) * size_t(W) + size_t(i)];
                e = std::max(e, A.z + (B.z - A.z) * wb + (C.z - A.z) * wc);
            }
        }
        for (size_t i = 0; i < Q.size(); ++i) {
            const float c = dot(N[i], d);
            if (c < 0.02f) continue;
            const float marge = 0.7f * px + std::min(4 * px, px * std::sqrt(1 - c * c) / c);   // la pente de la surface sous le pixel
            if (Q[i].z >= Z[size_t(int(Q[i].y)) * size_t(W) + size_t(int(Q[i].x))] - marge) vu[i].fetch_add(1, std::memory_order_relaxed);
        }
    });
    for (int a = 3; a < argc; ++a) {
        std::vector<uint16_t> s;
        for (size_t i = bornes[size_t(a - 3)]; i < bornes[size_t(a - 2)]; ++i) s.push_back(vu[i].load());
        FILE* f = std::fopen((std::string(argv[a]) + ".vu").c_str(), "wb");
        if (!f || std::fwrite(s.data(), 2, s.size(), f) != s.size()) return 3;
        std::fclose(f);
        std::printf("%s : %.1f %% des sommets jamais vus\n", argv[a], 100.0 * double(std::count(s.begin(), s.end(), 0)) / double(s.size()));
    }
    return 0;
}
