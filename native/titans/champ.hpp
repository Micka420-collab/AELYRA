// Briques de sculpture communes aux Titans : vecteurs, mélanges doux, bruits, courbes à clés, formes de base.
// Tout est en mètres et en float : à 800 m de l'origine, le pas d'un float vaut 0,06 mm.
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <vector>

namespace titan {

constexpr float PI = 3.14159265358979f;

struct V3 { float x = 0, y = 0, z = 0; };
inline V3 operator+(V3 a, V3 b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
inline V3 operator-(V3 a, V3 b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
inline V3 operator-(V3 a) { return {-a.x, -a.y, -a.z}; }
inline V3 operator*(V3 a, float s) { return {a.x * s, a.y * s, a.z * s}; }
inline V3 operator*(float s, V3 a) { return a * s; }
inline V3& operator+=(V3& a, V3 b) { a.x += b.x; a.y += b.y; a.z += b.z; return a; }
inline float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline V3 cross(V3 a, V3 b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
inline float norme(V3 a) { return std::sqrt(dot(a, a)); }
inline V3 unite(V3 a) { const float l = norme(a); return l > 1e-12f ? a * (1 / l) : V3{0, 0, 1}; }
inline V3 melange(V3 a, V3 b, float t) { return a + (b - a) * t; }

inline float borne(float x, float a = 0, float b = 1) { return x < a ? a : x > b ? b : x; }
inline float melange(float a, float b, float t) { return a + (b - a) * t; }
inline float pas(float a, float b, float x) { const float t = borne((x - a) / (b - a)); return t * t * (3 - 2 * t); }   // smoothstep
inline float cloche(float x) { return std::exp(-x * x); }
inline float carre(float x) { return x * x; }

// Minimum et maximum adoucis sur une bande de largeur k.
inline float dmin(float a, float b, float k) { const float h = std::max(k - std::fabs(a - b), 0.f) / k; return std::min(a, b) - h * h * k * 0.25f; }
inline float dmax(float a, float b, float k) { return -dmin(-a, -b, k); }

// ---------------------------------------------------------------- bruits
// Bruit de gradient à trois dimensions, huit coins calculés ensemble. Rend à peu près [-1, 1].
typedef float F8 __attribute__((vector_size(32)));
typedef int32_t I8 __attribute__((vector_size(32)));
typedef uint32_t U8 __attribute__((vector_size(32)));

inline U8 hache8(U8 h) {
    h ^= h >> 15; h *= 0x2c1b3c6du; h ^= h >> 12; h *= 0x297a2d39u; h ^= h >> 15;
    return h;
}
inline uint32_t hache(uint32_t h) {
    h ^= h >> 15; h *= 0x2c1b3c6du; h ^= h >> 12; h *= 0x297a2d39u; h ^= h >> 15;
    return h;
}
inline float alea(uint32_t a, uint32_t b = 0) { return float(hache(a * 0x9e3779b9u + b * 0x85ebca6bu + 0x3c6ef372u) >> 8) * (1.f / 16777216.f); }   // [0, 1[

inline float bruit(V3 p, uint32_t graine = 0) {
    const float fx = std::floor(p.x), fy = std::floor(p.y), fz = std::floor(p.z);
    const float x = p.x - fx, y = p.y - fy, z = p.z - fz;
    const U8 cx = {0, 1, 0, 1, 0, 1, 0, 1}, cy = {0, 0, 1, 1, 0, 0, 1, 1}, cz = {0, 0, 0, 0, 1, 1, 1, 1};
    const U8 h = hache8(((cx + uint32_t(int32_t(fx))) * 0x8da6b343u) ^ ((cy + uint32_t(int32_t(fy))) * 0xd8163841u) ^ ((cz + uint32_t(int32_t(fz))) * 0xcb1ab31fu) ^ (graine * 0x9e3779b9u));
    const F8 gx = __builtin_convertvector(I8(h & 1023u), F8) * (2.f / 1023) - 1.f;
    const F8 gy = __builtin_convertvector(I8((h >> 10) & 1023u), F8) * (2.f / 1023) - 1.f;
    const F8 gz = __builtin_convertvector(I8((h >> 20) & 1023u), F8) * (2.f / 1023) - 1.f;
    const F8 dx = x - __builtin_convertvector(I8(cx), F8), dy = y - __builtin_convertvector(I8(cy), F8), dz = z - __builtin_convertvector(I8(cz), F8);
    const F8 g = gx * dx + gy * dy + gz * dz;
    const float u = x * x * x * (x * (x * 6 - 15) + 10), v = y * y * y * (y * (y * 6 - 15) + 10), w = z * z * z * (z * (z * 6 - 15) + 10);
    const float a = g[0] + (g[1] - g[0]) * u, b = g[2] + (g[3] - g[2]) * u, c = g[4] + (g[5] - g[4]) * u, d = g[6] + (g[7] - g[6]) * u;
    const float e = a + (b - a) * v, f = c + (d - c) * v;
    return (e + (f - e) * w) * 1.55f;
}

inline float fbm(V3 p, int octaves, uint32_t graine = 0, float gain = 0.5f) {
    float s = 0, a = 1, t = 0;
    for (int i = 0; i < octaves; ++i) {
        s += a * bruit(p, graine + uint32_t(i) * 17u);
        t += a; a *= gain;
        p = {p.x * 2.03f + 11.3f, p.y * 2.03f - 5.7f, p.z * 2.03f + 3.1f};
    }
    return s / t;
}

// Plis : crêtes rondes, creux pincés. Rend [0, 1], 0 au fond du pli.
inline float ride(V3 p, uint32_t graine = 0) { return std::min(1.f, std::fabs(bruit(p, graine)) * 2.6f); }

// Bourrelet : 0 au fond du pli, 1 au sommet ; le creux est pincé, le dessus rond.
inline float bourrelet(float x) { const float f = 2 * (x - std::floor(x)) - 1; return std::sqrt(std::max(0.f, 1 - f * f)); }

// Feuillet : le même, mais le creux reste ouvert : une couche sur l'autre, dans la tranche d'une plaque.
inline float feuillet(float x) { const float f = 2 * (x - std::floor(x)) - 1; return (std::sqrt(1.08f - f * f) - 0.283f) * 1.323f; }

struct Cellule { float f1 = 1e9f, f2 = 1e9f; uint32_t id = 0; V3 c; };   // distances (pas au carré) aux deux plus proches graines
inline Cellule cellules(V3 p, float gigue = 0.9f, uint32_t graine = 0) {
    static constexpr int32_t DX[32] = {0,-1,1,0,-1,1,0,-1, 1,0,-1,1,0,-1,1,0, -1,1,0,-1,1,0,-1,1, 0,-1,1,0,0,0,0,0};
    static constexpr int32_t DY[32] = {0,0,0,-1,-1,-1,1,1, 1,0,0,0,-1,-1,-1,1, 1,1,0,0,0,-1,-1,-1, 1,1,1,0,0,0,0,0};
    static constexpr int32_t DZ[32] = {0,0,0,0,0,0,0,0, 0,-1,-1,-1,-1,-1,-1,-1, -1,-1,1,1,1,1,1,1, 1,1,1,9,9,9,9,9};
    const float fx = std::floor(p.x), fy = std::floor(p.y), fz = std::floor(p.z);
    const int32_t ix = int32_t(fx), iy = int32_t(fy), iz = int32_t(fz);
    const float x = p.x - fx, y = p.y - fy, z = p.z - fz;
    float d1 = 1e9f, d2 = 1e9f;
    uint32_t id = 0;
    V3 c1;
    for (int b = 0; b < 4; ++b) {
        I8 ox, oy, oz;
        for (int k = 0; k < 8; ++k) { ox[k] = DX[b * 8 + k]; oy[k] = DY[b * 8 + k]; oz[k] = DZ[b * 8 + k]; }
        const U8 h = hache8((U8(ox + ix) * 0x8da6b343u) ^ (U8(oy + iy) * 0xd8163841u) ^ (U8(oz + iz) * 0xcb1ab31fu) ^ (graine * 0x9e3779b9u));
        const F8 jx = __builtin_convertvector(I8(h & 1023u), F8) * (gigue / 1023) + (0.5f - 0.5f * gigue) + __builtin_convertvector(ox, F8);
        const F8 jy = __builtin_convertvector(I8((h >> 10) & 1023u), F8) * (gigue / 1023) + (0.5f - 0.5f * gigue) + __builtin_convertvector(oy, F8);
        const F8 jz = __builtin_convertvector(I8((h >> 20) & 1023u), F8) * (gigue / 1023) + (0.5f - 0.5f * gigue) + __builtin_convertvector(oz, F8);
        const F8 dx = jx - x, dy = jy - y, dz = jz - z, d = dx * dx + dy * dy + dz * dz;
        for (int k = 0; k < 8; ++k) {
            if (d[k] < d1) { d2 = d1; d1 = d[k]; id = h[k]; c1 = {fx + jx[k], fy + jy[k], fz + jz[k]}; }
            else if (d[k] < d2) d2 = d[k];
        }
    }
    return {std::sqrt(d1), std::sqrt(d2), hache(id), c1};
}

// Marches de croissance : une hauteur lisse devient un escalier de pas `m`, contremarche raide de largeur relative `r`.
inline float strates(float h, float m, float r = 0.22f) {
    const float q = h / m, k = std::floor(q), f = q - k;
    return m * (k + pas(0.5f - r, 0.5f + r, f));
}

// ---------------------------------------------------------------- courbes à clés : interpolation cubique monotone, lue dans une table
class Courbe {
  public:
    Courbe() = default;
    Courbe(std::vector<std::array<float, 2>> cles, int n = 2048) {
        std::sort(cles.begin(), cles.end());
        const size_t m = cles.size();
        std::vector<float> pente(m), d(m > 1 ? m - 1 : 0);
        for (size_t i = 0; i + 1 < m; ++i) d[i] = (cles[i + 1][1] - cles[i][1]) / (cles[i + 1][0] - cles[i][0]);
        for (size_t i = 0; i < m; ++i) {
            if (i == 0 || i + 1 == m) { pente[i] = m > 1 ? d[i == 0 ? 0 : m - 2] : 0; continue; }
            if (d[i - 1] * d[i] <= 0) { pente[i] = 0; continue; }
            const float h0 = cles[i][0] - cles[i - 1][0], h1 = cles[i + 1][0] - cles[i][0], w1 = 2 * h1 + h0, w2 = h1 + 2 * h0;
            pente[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i]);
        }
        x0_ = cles.front()[0]; x1_ = cles.back()[0];
        t_.resize(size_t(n) + 2);
        inv_ = n / std::max(1e-9f, x1_ - x0_);
        size_t k = 0;
        for (int i = 0; i <= n; ++i) {
            const float x = x0_ + (x1_ - x0_) * i / n;
            while (k + 2 < m && x > cles[k + 1][0]) ++k;
            if (m < 2) { t_[size_t(i)] = cles[0][1]; continue; }
            const float h = cles[k + 1][0] - cles[k][0], u = borne((x - cles[k][0]) / h), u2 = u * u, u3 = u2 * u;
            t_[size_t(i)] = cles[k][1] * (2 * u3 - 3 * u2 + 1) + pente[k] * h * (u3 - 2 * u2 + u) + cles[k + 1][1] * (-2 * u3 + 3 * u2) + pente[k + 1] * h * (u3 - u2);
        }
        t_[size_t(n) + 1] = t_[size_t(n)];
        n_ = n;
    }
    float operator()(float x) const {
        const float f = borne((x - x0_) * inv_, 0, float(n_));
        const int i = int(f);
        return t_[size_t(i)] + (t_[size_t(i) + 1] - t_[size_t(i)]) * (f - i);
    }
    template <class F> static Courbe calculee(float a, float b, F f, int n = 2048) {
        Courbe c;
        c.x0_ = a; c.x1_ = b; c.n_ = n; c.inv_ = n / (b - a);
        c.t_.resize(size_t(n) + 2);
        for (int i = 0; i <= n; ++i) c.t_[size_t(i)] = f(a + (b - a) * i / n);
        c.t_[size_t(n) + 1] = c.t_[size_t(n)];
        return c;
    }
    float debut() const { return x0_; }
    float fin() const { return x1_; }

  private:
    std::vector<float> t_{0.f, 0.f, 0.f};
    float x0_ = 0, x1_ = 1, inv_ = 1;
    int n_ = 1;
};

// ---------------------------------------------------------------- formes de base (distances signées, négatives dedans)
struct Boite { V3 a{1e9f, 1e9f, 1e9f}, b{-1e9f, -1e9f, -1e9f}; };
inline float dehors(const Boite& c, V3 p) {   // distance à la boîte, 0 dedans
    const float x = std::max({c.a.x - p.x, p.x - c.b.x, 0.f}), y = std::max({c.a.y - p.y, p.y - c.b.y, 0.f}), z = std::max({c.a.z - p.z, p.z - c.b.z, 0.f});
    return std::sqrt(x * x + y * y + z * z);
}
inline void etendre(Boite& c, V3 p, float r = 0) {
    c.a = {std::min(c.a.x, p.x - r), std::min(c.a.y, p.y - r), std::min(c.a.z, p.z - r)};
    c.b = {std::max(c.b.x, p.x + r), std::max(c.b.y, p.y + r), std::max(c.b.z, p.z + r)};
}

inline float ellipsoide(V3 p, V3 r) {
    const V3 a{p.x / r.x, p.y / r.y, p.z / r.z}, b{a.x / r.x, a.y / r.y, a.z / r.z};
    const float k0 = norme(a), k1 = norme(b);
    return k1 > 1e-9f ? k0 * (k0 - 1) / k1 : -std::min({r.x, r.y, r.z});
}

struct Fuseau { V3 a, b; float ra, rb; };                       // cône aux bouts ronds
inline float fuseau(V3 p, const Fuseau& f, float* t = nullptr) {  // approché : rayon interpolé le long de l'axe, corrigé de la pente
    const V3 ab = f.b - f.a, ap = p - f.a;
    const float l2 = dot(ab, ab), dr = f.rb - f.ra;
    const float u0 = dot(ap, ab) / l2;
    const float q = norme(ap - ab * u0), pente = dr / std::sqrt(std::max(1e-9f, l2 - dr * dr));
    const float u = borne(u0 + q * pente / std::sqrt(l2));
    if (t) *t = u;
    return norme(ap - ab * u) - (f.ra + dr * u);
}

inline V3 tourne_x(V3 p, float a) { const float c = std::cos(a), s = std::sin(a); return {p.x, c * p.y - s * p.z, s * p.y + c * p.z}; }
inline V3 tourne_y(V3 p, float a) { const float c = std::cos(a), s = std::sin(a); return {c * p.x + s * p.z, p.y, -s * p.x + c * p.z}; }
inline V3 tourne_z(V3 p, float a) { const float c = std::cos(a), s = std::sin(a); return {c * p.x - s * p.y, s * p.x + c * p.y, p.z}; }

// Une courbe de l'espace échantillonnée, avec un repère qui ne vrille pas : cornes, cou, queue.
class Fil {
  public:
    Fil() = default;
    // Catmull-Rom centripète par les points, n pas à peu près égaux.
    Fil(const std::vector<V3>& c, int n = 256, V3 haut = {0, 0, 1}) {
        std::vector<V3> q{c[0] * 2 - c[1]};
        q.insert(q.end(), c.begin(), c.end());
        q.push_back(c[c.size() - 1] * 2 - c[c.size() - 2]);
        std::vector<V3> fin;
        for (size_t i = 1; i + 2 < q.size(); ++i) {
            const V3 a = q[i - 1], b = q[i], d = q[i + 1], e = q[i + 2];
            const float t0 = 0, t1 = t0 + std::sqrt(std::max(1e-6f, norme(b - a))), t2 = t1 + std::sqrt(std::max(1e-6f, norme(d - b))), t3 = t2 + std::sqrt(std::max(1e-6f, norme(e - d)));
            for (int k = 0; k < 64; ++k) {
                const float t = t1 + (t2 - t1) * k / 64;
                const V3 a1 = a * ((t1 - t) / (t1 - t0)) + b * ((t - t0) / (t1 - t0)), a2 = b * ((t2 - t) / (t2 - t1)) + d * ((t - t1) / (t2 - t1)), a3 = d * ((t3 - t) / (t3 - t2)) + e * ((t - t2) / (t3 - t2));
                const V3 b1 = a1 * ((t2 - t) / (t2 - t0)) + a2 * ((t - t0) / (t2 - t0)), b2 = a2 * ((t3 - t) / (t3 - t1)) + a3 * ((t - t1) / (t3 - t1));
                fin.push_back(b1 * ((t2 - t) / (t2 - t1)) + b2 * ((t - t1) / (t2 - t1)));
            }
        }
        fin.push_back(c.back());
        std::vector<float> arc(fin.size());
        for (size_t i = 1; i < fin.size(); ++i) arc[i] = arc[i - 1] + norme(fin[i] - fin[i - 1]);
        longueur = arc.back();
        p_.resize(size_t(n) + 1); t_ = p_; s_ = p_; h_ = p_; u_.resize(p_.size());
        size_t k = 0;
        for (int i = 0; i <= n; ++i) {
            const float s = longueur * i / n;
            while (k + 2 < fin.size() && arc[k + 1] < s) ++k;
            const float f = borne((s - arc[k]) / std::max(1e-9f, arc[k + 1] - arc[k]));
            p_[size_t(i)] = melange(fin[k], fin[k + 1], f);
            u_[size_t(i)] = s;
        }
        for (int i = 0; i <= n; ++i) t_[size_t(i)] = unite(p_[size_t(std::min(n, i + 1))] - p_[size_t(std::max(0, i - 1))]);
        V3 h = unite(haut - t_[0] * dot(haut, t_[0]));
        for (int i = 0; i <= n; ++i) {
            h = unite(h - t_[size_t(i)] * dot(h, t_[size_t(i)]));
            h_[size_t(i)] = h; s_[size_t(i)] = cross(h, t_[size_t(i)]);
        }
        for (const V3& v : p_) etendre(boite, v);
        n_ = n;
    }
    // Abscisse s, puis coordonnées dans la section : `cote` (à gauche quand on regarde vers le bout) et `haut`. `hors` : dépassement au-delà des bouts.
    struct Lieu { float s, cote, haut, hors; V3 centre, axe; };
    Lieu lieu(V3 p) const {
        // Recherche grossière puis descente locale : la courbure reste faible devant le rayon.
        int m = 0;
        float d = 1e30f;
        const int saut = std::max(1, n_ / 24);
        for (int i = 0; i <= n_; i += saut) { const V3 v = p - p_[size_t(i)]; const float q = dot(v, v); if (q < d) { d = q; m = i; } }
        for (int r = saut / 2; r >= 1; r /= 2) for (int s : {-r, r}) {
            const int i = std::clamp(m + s, 0, n_);
            const V3 v = p - p_[size_t(i)];
            const float q = dot(v, v);
            if (q < d) { d = q; m = i; }
        }
        // Projection raffinée : tangente interpolée, deux pas.
        const float h = longueur / n_;
        float s = u_[size_t(m)];
        for (int k = 0; k < 3; ++k) { const V3 c = point(s), t = tangente(s); s = borne(s + borne(dot(p - c, t), -2 * h, 2 * h), 0, longueur); }
        const V3 c = point(s), t = tangente(s), v = p - c, hh = lire(h_, s), ss = lire(s_, s);
        return {s, dot(v, ss), dot(v, hh), dot(v, t), c, t};
    }
    V3 point(float s) const { return lire(p_, s); }
    V3 tangente(float s) const { return unite(lire(t_, s)); }
    V3 vers_haut(float s) const { return unite(lire(h_, s)); }
    V3 vers_cote(float s) const { return unite(lire(s_, s)); }
    float longueur = 0;
    Boite boite;

  private:
    V3 lire(const std::vector<V3>& v, float s) const {
        const float f = borne(s / longueur * n_, 0, float(n_));
        const int i = std::min(int(f), n_ - 1);
        return melange(v[size_t(i)], v[size_t(i) + 1], f - i);
    }
    std::vector<V3> p_, t_, s_, h_;
    std::vector<float> u_;
    int n_ = 0;
};

}  // namespace titan
