// Du champ de distance au maillage : grille creuse par blocs, « surface nets », sommets ramenés sur la vraie surface.
//
// Les blocs utiles sont trouvés par raffinement, puis complétés de proche en proche : même si le champ surestime une
// distance quelque part, une surface commencée est toujours refermée.
#pragma once
#include "champ.hpp"

#include <atomic>
#include <cstdio>
#include <functional>
#include <limits>
#include <mutex>
#include <thread>
#include <unordered_map>

namespace titan {

inline int fils = 3;
inline void partout(size_t n, const std::function<void(size_t)>& f, size_t lot = 1) {
    std::atomic<size_t> k{0};
    std::vector<std::thread> v;
    for (int t = 0; t < fils; ++t) v.emplace_back([&] { for (size_t i; (i = k.fetch_add(lot)) < n;) for (size_t j = i; j < std::min(n, i + lot); ++j) f(j); });
    for (auto& t : v) t.join();
}

struct Maillage {
    std::vector<V3> P, N;
    std::vector<std::array<uint32_t, 3>> T;
};

// Gradient et valeur par quatre lectures en tétraèdre.
template <class F> inline V3 gradient(const F& f, V3 p, float e, float* moyenne = nullptr) {
    const float a = f(V3{p.x + e, p.y - e, p.z - e}), b = f(V3{p.x - e, p.y - e, p.z + e}), c = f(V3{p.x - e, p.y + e, p.z - e}), d = f(V3{p.x + e, p.y + e, p.z + e});
    if (moyenne) *moyenne = (a + b + c + d) * 0.25f;
    return V3{a - b - c + d, -a - b + c + d, -a + b - c + d} * (0.25f / e);
}

// `stricte` : ne pas suivre la surface hors de la zone (un morceau pour voir de près).
template <class F> Maillage extraire(const F& champ, Boite zone, float h, float prudence = 2.1f, bool stricte = false) {
    constexpr int B = 8, C = B + 1;
    using Cle = int64_t;
    const auto cle = [](int x, int y, int z) { return (Cle(x + (1 << 20)) << 42) | (Cle(y + (1 << 20)) << 21) | Cle(z + (1 << 20)); };
    struct Bloc { int x, y, z; std::array<float, C * C * C> v; std::array<int32_t, B * B * B> s; std::vector<V3> p; uint32_t base = 0; uint8_t sautes = 0; bool entier = false; };
    std::vector<std::unique_ptr<Bloc>> blocs;
    std::unordered_map<Cle, uint32_t> ou;
    const float t = B * h;
    const auto bas = [&](float a) { return int(std::floor(a / t)); };
    // ---- raffinement : 8 blocs, 4, 2, 1
    struct Pave { int x, y, z, n; };
    std::vector<Pave> front;
    const int N0 = 8;
    for (int x = bas(zone.a.x) / N0 - 1; x <= bas(zone.b.x) / N0 + 1; ++x) for (int y = bas(zone.a.y) / N0 - 1; y <= bas(zone.b.y) / N0 + 1; ++y) for (int z = bas(zone.a.z) / N0 - 1; z <= bas(zone.b.z) / N0 + 1; ++z)
        front.push_back({x * N0, y * N0, z * N0, N0});
    for (int n = N0;; n /= 2) {
        std::vector<uint8_t> garde(front.size());
        partout(front.size(), [&](size_t i) {
            const Pave& c = front[i];
            const float r = c.n * t * 0.5f;
            const V3 m{c.x * t + r, c.y * t + r, c.z * t + r};
            if (dehors(zone, m) > r * 1.7321f) return;
            garde[i] = std::fabs(champ(m)) <= r * 1.7321f * prudence;
        }, 32);
        std::vector<Pave> suite;
        for (size_t i = 0; i < front.size(); ++i) if (garde[i]) {
            const Pave& c = front[i];
            if (n == 1) { suite.push_back(c); continue; }
            const int m = n / 2;
            for (int k = 0; k < 8; ++k) suite.push_back({c.x + (k & 1) * m, c.y + (k >> 1 & 1) * m, c.z + (k >> 2 & 1) * m, m});
        }
        front.swap(suite);
        if (n == 1) break;
    }
    // ---- valeurs aux coins, puis complément de proche en proche
    std::vector<uint32_t> afaire;
    const auto ajouter = [&](int x, int y, int z) {
        const Cle k = cle(x, y, z);
        if (ou.count(k) || (stricte && dehors(zone, {(x + 0.5f) * t, (y + 0.5f) * t, (z + 0.5f) * t}) > t)) return;
        ou[k] = uint32_t(blocs.size());
        blocs.push_back(std::make_unique<Bloc>());
        blocs.back()->x = x; blocs.back()->y = y; blocs.back()->z = z;
        afaire.push_back(uint32_t(blocs.size() - 1));
    };
    for (const Pave& c : front) ajouter(c.x, c.y, c.z);
    std::mutex verrou;
    const auto idx = [](int i, int j, int k) { return size_t((i * C + j) * C + k); };
    while (!afaire.empty()) {
        std::vector<uint32_t> lot;
        lot.swap(afaire);
        std::vector<std::array<int, 4>> manquants;                  // un bloc voisin, et les huitièmes où la surface entre
        partout(lot.size(), [&](size_t q) {
            Bloc& b = *blocs[lot[q]];
            const V3 o{b.x * t, b.y * t, b.z * t};
            constexpr float VIDE = 1e30f;
            b.v.fill(VIDE);
            b.sautes = 0;
            const float r = B * 0.25f * h;
            for (int s = 0; s < 8; ++s) {
                const int i0 = (s & 1) * B / 2, j0 = (s >> 1 & 1) * B / 2, k0 = (s >> 2 & 1) * B / 2;
                const float m = b.entier ? 0.f : champ(o + V3{i0 * h + r, j0 * h + r, k0 * h + r});
                const bool loin = !b.entier && std::fabs(m) > r * 1.7321f * prudence;
                if (loin) b.sautes |= uint8_t(1u << s);
                for (int i = i0; i <= i0 + B / 2; ++i) for (int j = j0; j <= j0 + B / 2; ++j) for (int k = k0; k <= k0 + B / 2; ++k) {
                    float& v = b.v[idx(i, j, k)];
                    if (loin) { if (v == VIDE) v = m > 0 ? VIDE * 2 : -VIDE * 2; }
                    else if (std::fabs(v) >= VIDE) v = champ({float(b.x * B + i) * h, float(b.y * B + j) * h, float(b.z * B + k) * h});   // mêmes nombres dans deux blocs voisins
                }
            }
            b.s.fill(-1);
            b.p.clear();
            for (int i = 0; i < B; ++i) for (int j = 0; j < B; ++j) for (int k = 0; k < B; ++k) {
                float v[8];
                int signes = 0;
                for (int c = 0; c < 8; ++c) { v[c] = b.v[idx(i + (c & 1), j + (c >> 1 & 1), k + (c >> 2 & 1))]; signes |= (v[c] < 0) << c; }
                if (signes == 0 || signes == 255) continue;
                V3 m; int nb = 0;
                static constexpr int A[12][2] = {{0,1},{2,3},{4,5},{6,7},{0,2},{1,3},{4,6},{5,7},{0,4},{1,5},{2,6},{3,7}};
                for (const auto& a : A) {
                    const float p0 = v[a[0]], p1 = v[a[1]];
                    if ((p0 < 0) == (p1 < 0)) continue;
                    const float f = borne(std::fabs(p0) > 1e29f || std::fabs(p1) > 1e29f ? 0.5f : p0 / (p0 - p1));
                    m += V3{(a[0] & 1) + ((a[1] & 1) - (a[0] & 1)) * f, float(a[0] >> 1 & 1) + float((a[1] >> 1 & 1) - (a[0] >> 1 & 1)) * f, float(a[0] >> 2 & 1) + float((a[1] >> 2 & 1) - (a[0] >> 2 & 1)) * f};
                    ++nb;
                }
                b.s[size_t((i * B + j) * B + k)] = int32_t(b.p.size());
                b.p.push_back(o + (V3{float(i), float(j), float(k)} + m * (1.f / nb)) * h);
            }
            // Arêtes traversées sur le bord : les blocs voisins doivent exister, et avoir lu ce coin-là.
            std::array<uint8_t, 27> besoin{};
            const auto demander = [&](int i, int j, int k) {        // la cellule (i, j, k), peut-être hors du bloc
                const auto cote = [&](int a) { return a < 0 ? 0 : a >= B ? 2 : 1; };
                const auto moitie = [&](int a) { return ((a + B) % B) >= B / 2; };
                const int s = (cote(i) * 3 + cote(j)) * 3 + cote(k);
                if (s != 13) besoin[size_t(s)] |= uint8_t(1u << (int(moitie(i)) | int(moitie(j)) << 1 | int(moitie(k)) << 2));
            };
            for (int i = 0; i < C; ++i) for (int j = 0; j < C; ++j) for (int k = 0; k < C; ++k) {
                const bool s0 = b.v[idx(i, j, k)] < 0;
                if (i < B && (b.v[idx(i + 1, j, k)] < 0) != s0 && (j == 0 || k == 0 || j == B || k == B)) for (int a = -1; a <= 0; ++a) for (int c = -1; c <= 0; ++c) demander(i, j + a, k + c);
                if (j < B && (b.v[idx(i, j + 1, k)] < 0) != s0 && (i == 0 || k == 0 || i == B || k == B)) for (int a = -1; a <= 0; ++a) for (int c = -1; c <= 0; ++c) demander(i + a, j, k + c);
                if (k < B && (b.v[idx(i, j, k + 1)] < 0) != s0 && (i == 0 || j == 0 || i == B || j == B)) for (int a = -1; a <= 0; ++a) for (int c = -1; c <= 0; ++c) demander(i + a, j + c, k);
            }
            std::lock_guard<std::mutex> g(verrou);
            for (int s = 0; s < 27; ++s) if (besoin[size_t(s)]) manquants.push_back({b.x + s / 9 - 1, b.y + s / 3 % 3 - 1, b.z + s % 3 - 1, besoin[size_t(s)]});
        }, 8);
        std::sort(manquants.begin(), manquants.end());
        for (const auto& m : manquants) {
            const auto it = ou.find(cle(m[0], m[1], m[2]));
            if (it == ou.end()) { ajouter(m[0], m[1], m[2]); continue; }
            Bloc& b = *blocs[it->second];
            if (!b.entier && (b.sautes & m[3])) { b.entier = true; afaire.push_back(it->second); }
        }
    }
    // ---- sommets
    Maillage out;
    uint32_t total = 0;
    for (auto& b : blocs) { b->base = total; total += uint32_t(b->p.size()); }
    out.P.resize(total); out.N.resize(total);
    partout(blocs.size(), [&](size_t q) {
        const Bloc& b = *blocs[q];
        for (size_t i = 0; i < b.p.size(); ++i) {
            const V3 p0 = b.p[i];
            V3 p = p0, g;
            for (int k = 0; k < 2; ++k) {
                float d;
                g = gradient(champ, p, h * 0.3f, &d);
                const float l2 = std::max(0.05f, dot(g, g));
                V3 saut = g * (-d / l2);
                const float l = norme(saut);
                if (l > h * 0.6f) saut = saut * (h * 0.6f / l);
                p += saut;
                const V3 e = p - p0;
                const float le = norme(e);
                if (le > h * 0.8f) p = p0 + e * (h * 0.8f / le);
            }
            out.P[b.base + i] = p;
            out.N[b.base + i] = unite(gradient(champ, p, h * 0.45f));
        }
    }, 4);
    // ---- faces : une par arête de grille traversée
    std::vector<std::vector<std::array<uint32_t, 3>>> morceaux(blocs.size());
    partout(blocs.size(), [&](size_t q) {
        const Bloc& b = *blocs[q];
        const auto sommet = [&](int i, int j, int k) -> uint32_t {
            const Bloc* c = &b;
            if (i < 0 || j < 0 || k < 0) {
                const auto it = ou.find(cle(b.x - (i < 0), b.y - (j < 0), b.z - (k < 0)));
                if (it == ou.end()) return UINT32_MAX;
                c = blocs[it->second].get();
                i = (i + B) % B; j = (j + B) % B; k = (k + B) % B;
            }
            const int32_t s = c->s[size_t((i * B + j) * B + k)];
            return s < 0 ? UINT32_MAX : c->base + uint32_t(s);
        };
        const auto poser = [&](uint32_t a, uint32_t d, uint32_t c, uint32_t e, bool inverse) {
            if (a == UINT32_MAX || d == UINT32_MAX || c == UINT32_MAX || e == UINT32_MAX) return;
            if (inverse) std::swap(d, e);
            const auto plat = [&](uint32_t u, uint32_t v, uint32_t w, uint32_t x) {   // accord des deux moitiés
                const V3 n1 = unite(cross(out.P[v] - out.P[u], out.P[w] - out.P[u])), n2 = unite(cross(out.P[w] - out.P[u], out.P[x] - out.P[u]));
                return dot(n1, n2);
            };
            if (plat(a, d, c, e) >= plat(d, c, e, a)) { morceaux[q].push_back({a, d, c}); morceaux[q].push_back({a, c, e}); }
            else { morceaux[q].push_back({d, c, e}); morceaux[q].push_back({d, e, a}); }
        };
        for (int i = 0; i < B; ++i) for (int j = 0; j < B; ++j) for (int k = 0; k < B; ++k) {
            const bool s0 = b.v[idx(i, j, k)] < 0;
            if ((b.v[idx(i + 1, j, k)] < 0) != s0) poser(sommet(i, j - 1, k - 1), sommet(i, j, k - 1), sommet(i, j, k), sommet(i, j - 1, k), !s0);
            if ((b.v[idx(i, j + 1, k)] < 0) != s0) poser(sommet(i - 1, j, k - 1), sommet(i - 1, j, k), sommet(i, j, k), sommet(i, j, k - 1), !s0);
            if ((b.v[idx(i, j, k + 1)] < 0) != s0) poser(sommet(i - 1, j - 1, k), sommet(i, j - 1, k), sommet(i, j, k), sommet(i - 1, j, k), !s0);
        }
    }, 4);
    size_t nt = 0;
    for (const auto& m : morceaux) nt += m.size();
    out.T.reserve(nt);
    for (const auto& m : morceaux) out.T.insert(out.T.end(), m.begin(), m.end());
    return out;
}

// ---------------------------------------------------------------- volume grossier de distances, pour l'occlusion
struct Volume {
    V3 o; float h = 4; int nx = 0, ny = 0, nz = 0;
    std::vector<float> v;
    template <class F> void remplir(const F& f, Boite z, float pas_) {
        h = pas_; o = z.a;
        nx = int(std::ceil((z.b.x - z.a.x) / h)) + 1; ny = int(std::ceil((z.b.y - z.a.y) / h)) + 1; nz = int(std::ceil((z.b.z - z.a.z) / h)) + 1;
        v.assign(size_t(nx) * size_t(ny) * size_t(nz), 0.f);
        partout(size_t(nx), [&](size_t i) { for (int j = 0; j < ny; ++j) for (int k = 0; k < nz; ++k) v[(i * size_t(ny) + size_t(j)) * size_t(nz) + size_t(k)] = f(V3{o.x + i * h, o.y + j * h, o.z + k * h}); });
    }
    float operator()(V3 p) const {
        const float x = (p.x - o.x) / h, y = (p.y - o.y) / h, z = (p.z - o.z) / h;
        if (x < 0 || y < 0 || z < 0 || x >= nx - 1 || y >= ny - 1 || z >= nz - 1) return 60.f;
        const int i = int(x), j = int(y), k = int(z);
        const float a = x - i, b = y - j, c = z - k;
        const float* q = &v[(size_t(i) * size_t(ny) + size_t(j)) * size_t(nz) + size_t(k)];
        const size_t sy = size_t(nz), sx = size_t(ny) * size_t(nz);
        const auto m = [](float u, float w, float f) { return u + (w - u) * f; };
        return m(m(m(q[0], q[1], c), m(q[sy], q[sy + 1], c), b), m(m(q[sx], q[sx + 1], c), m(q[sx + sy], q[sx + sy + 1], c), b), a);
    }
    // Part de ciel visible depuis p : rayons répartis sur l'hémisphère de n, marche dans le volume. Rend [0, 1].
    float ciel(V3 p, V3 n, int rayons = 24, float portee = 90, uint32_t graine = 0) const {
        const V3 t = unite(std::fabs(n.z) < 0.9f ? cross(n, V3{0, 0, 1}) : cross(n, V3{1, 0, 0})), b = cross(n, t);
        const float tour = alea(graine, 7) * 2 * PI;
        float s = 0;
        for (int i = 0; i < rayons; ++i) {
            const float u = (i + 0.5f) / rayons, r = std::sqrt(u), a = tour + i * 2.399963f;
            const V3 d = t * (r * std::cos(a)) + b * (r * std::sin(a)) + n * std::sqrt(1 - u);
            float vis = 1, l = h * 0.75f;
            while (l < portee) {
                const float q = (*this)(p + n * (h * 0.35f) + d * l);
                vis = std::min(vis, borne(0.5f + q / (0.24f * l + h * 0.5f)));
                if (vis <= 0.01f) { vis = 0; break; }
                l += std::max(h * 0.6f, q * 0.8f);
            }
            s += vis;
        }
        return s / rayons;
    }
};

}  // namespace titan
