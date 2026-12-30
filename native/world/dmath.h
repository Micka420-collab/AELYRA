// Calcul reproductible au bit près : g++, clang, MSVC précis et WebAssembly donnent le même monde.
// Règle : seulement + - * / sqrt floor et des entiers. Jamais std::sin, std::exp, std::pow : leur
// dernier bit change d'une bibliothèque à l'autre, et un bit suffit à déplacer un arbre.
#pragma once
#include <cmath>
#include <cstdint>
#include <cstring>

namespace aelyra::world {

constexpr double kPi = 3.14159265358979323846;
constexpr double kTau = 6.28318530717958647692;

inline double dabs(double x) { return x < 0 ? -x : x; }
inline double dmin(double a, double b) { return b < a ? b : a; }
inline double dmax(double a, double b) { return a < b ? b : a; }
inline double clamp(double x, double lo, double hi) { return x < lo ? lo : (x > hi ? hi : x); }
inline double sat(double x) { return clamp(x, 0.0, 1.0); }
inline double mix(double a, double b, double t) { return a + (b - a) * t; }
inline double smooth(double e0, double e1, double x) {
    const double t = sat((x - e0) / (e1 - e0));
    return t * t * (3 - 2 * t);
}
inline double sq(double x) { return x * x; }
inline double hypot2(double x, double y) { return std::sqrt(x * x + y * y); }

inline double from_bits(uint64_t b) { double d; std::memcpy(&d, &b, 8); return d; }
inline uint64_t to_bits(double d) { uint64_t b; std::memcpy(&b, &d, 8); return b; }

// Noyaux polynomiaux sur [-pi/4, pi/4].
inline double kernel_sin(double x) {
    const double z = x * x;
    return x + x * z * (-1.66666666666666324348e-01 + z * (8.33333333332248946124e-03 + z * (-1.98412698298579493134e-04 +
           z * (2.75573137070700676789e-06 + z * (-2.50507602534068634195e-08 + z * 1.58969099521155010221e-10)))));
}
inline double kernel_cos(double x) {
    const double z = x * x;
    return 1 - z * 0.5 + z * z * (4.16666666666666019037e-02 + z * (-1.38888888888741095749e-03 + z * (2.48015872894767294178e-05 +
           z * (-2.75573143513906633035e-07 + z * (2.08757232129817482790e-09 + z * -1.13596475577881948265e-11)))));
}
inline void sincos(double x, double& s, double& c) {
    const double k = std::floor(x * 0.63661977236758134308 + 0.5);
    const double r = (x - k * 1.57079632673412561417e+00) - k * 6.07710050650619224932e-11;
    const double ks = kernel_sin(r), kc = kernel_cos(r);
    switch (static_cast<int64_t>(k) & 3) {
        case 0: s = ks; c = kc; break;
        case 1: s = kc; c = -ks; break;
        case 2: s = -ks; c = -kc; break;
        default: s = -kc; c = ks; break;
    }
}
inline double dsin(double x) { double s, c; sincos(x, s, c); return s; }
inline double dcos(double x) { double s, c; sincos(x, s, c); return c; }

inline double dexp(double x) {
    if (x < -700) return 0;
    if (x > 700) x = 700;
    const double k = std::floor(x * 1.44269504088896338700 + 0.5);
    const double r = (x - k * 6.93147180369123816490e-01) - k * 1.90821492927058770002e-10;
    double p = 1.0 / 479001600.0;
    static const double inv[] = {1.0 / 39916800.0, 1.0 / 3628800.0, 1.0 / 362880.0, 1.0 / 40320.0, 1.0 / 5040.0, 1.0 / 720.0,
                                 1.0 / 120.0, 1.0 / 24.0, 1.0 / 6.0, 0.5, 1.0, 1.0};
    for (double c : inv) p = p * r + c;
    return p * from_bits(static_cast<uint64_t>(static_cast<int64_t>(k) + 1023) << 52);
}
inline double dlog(double x) {
    if (!(x > 0)) return -745;
    uint64_t b = to_bits(x);
    int64_t e = static_cast<int64_t>(b >> 52) - 1023;
    double m = from_bits((b & 0x000FFFFFFFFFFFFFull) | 0x3FF0000000000000ull);
    if (m > 1.41421356237309504880) { m *= 0.5; ++e; }
    const double f = (m - 1) / (m + 1), z = f * f;
    double p = 1.0 / 21.0;
    for (int d = 19; d >= 1; d -= 2) p = p * z + 1.0 / d;
    return 2 * f * p + static_cast<double>(e) * 0.69314718055994530942;
}
inline double dpow(double x, double y) { return x <= 0 ? 0 : dexp(y * dlog(x)); }
inline double datan(double x) {
    const bool neg = x < 0;
    if (neg) x = -x;
    double base = 0;
    if (x > 2.41421356237309504880) { base = kPi / 2; x = -1 / x; }
    else if (x > 0.41421356237309504880) { base = kPi / 4; x = (x - 1) / (x + 1); }
    const double z = x * x;
    double p = 0;
    for (int d = 27; d >= 1; d -= 2) p = 1.0 / d - z * p;
    const double r = base + x * p;
    return neg ? -r : r;
}
inline double datan2(double y, double x) {
    if (x > 0) return datan(y / x);
    if (x < 0) return y >= 0 ? datan(y / x) + kPi : datan(y / x) - kPi;
    return y > 0 ? kPi / 2 : (y < 0 ? -kPi / 2 : 0);
}

// ---- Hasard : une fonction de la graine, d'un domaine et de coordonnées, jamais un état partagé. ----
// Deux systèmes qui tirent dans deux domaines différents ne se décalent donc pas l'un l'autre.
inline uint64_t mix64(uint64_t z) {
    z += 0x9E3779B97F4A7C15ull;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return z ^ (z >> 31);
}
inline uint64_t key(uint64_t seed, uint64_t domain, int64_t a = 0, int64_t b = 0, int64_t c = 0) {
    uint64_t h = mix64(seed ^ (domain * 0xD6E8FEB86659FD93ull));
    h = mix64(h ^ static_cast<uint64_t>(a) * 0xA0761D6478BD642Full);
    h = mix64(h ^ static_cast<uint64_t>(b) * 0xE7037ED1A0B428DBull);
    return mix64(h ^ static_cast<uint64_t>(c) * 0x8EBC6AF09C88C6E3ull);
}
inline double unit(uint64_t h) { return static_cast<double>(h >> 11) * (1.0 / 9007199254740992.0); }

struct Rng {
    uint64_t s;
    explicit Rng(uint64_t seed) : s(seed) {}
    uint64_t next() { s += 0x9E3779B97F4A7C15ull; return mix64(s); }
    double u() { return unit(next()); }
    double range(double lo, double hi) { return lo + (hi - lo) * u(); }
    // Tirage sans biais dans [0, n[ : on rejette la queue incomplète.
    uint32_t below(uint32_t n) {
        if (n < 2) return 0;
        const uint64_t limit = (~0ull) - (~0ull) % n;
        uint64_t v;
        do v = next(); while (v >= limit);
        return static_cast<uint32_t>(v % n);
    }
    bool chance(double p) { return u() < p; }
    double normal() {  // somme de uniformes : reproductible et suffisant ici
        double t = 0;
        for (int i = 0; i < 6; ++i) t += u();
        return (t - 3) * 1.41421356237309504880;
    }
    template <class V> void shuffle(V& v) {
        for (size_t i = v.size(); i > 1; --i) {
            const size_t j = below(static_cast<uint32_t>(i));
            auto t = v[i - 1]; v[i - 1] = v[j]; v[j] = t;
        }
    }
};

// Tirage pondéré : rend l'indice choisi, ou -1 si tous les poids sont nuls.
template <class W>
inline int pick_weighted(double u, int n, W weight) {
    double total = 0;
    for (int i = 0; i < n; ++i) total += dmax(0, weight(i));
    if (!(total > 0)) return -1;
    double t = u * total;
    int last = -1;
    for (int i = 0; i < n; ++i) {
        const double w = dmax(0, weight(i));
        if (w <= 0) continue;
        last = i;
        if (t < w) return i;
        t -= w;
    }
    return last;
}

// ---- Bruit ----
inline uint32_t hash2(int32_t x, int32_t y, uint32_t seed) {
    uint32_t h = static_cast<uint32_t>(x) * 0x9E3779B1u ^ static_cast<uint32_t>(y) * 0x85EBCA77u ^ seed;
    h ^= h >> 15; h *= 0xC2B2AE3Du;
    h ^= h >> 13; h *= 0x27D4EB2Fu;
    return h ^ (h >> 16);
}
inline double grad2(uint32_t h, double dx, double dy) {
    // Seize directions régulières : pas d'axe privilégié visible dans le relief.
    static const double gx[16] = {1, 0.92387953251128674, 0.70710678118654752, 0.38268343236508977, 0, -0.38268343236508977,
                                  -0.70710678118654752, -0.92387953251128674, -1, -0.92387953251128674, -0.70710678118654752,
                                  -0.38268343236508977, 0, 0.38268343236508977, 0.70710678118654752, 0.92387953251128674};
    const uint32_t k = h & 15u;
    return gx[k] * dx + gx[(k + 12u) & 15u] * dy;
}
// Bruit de gradient, à peu près dans [-1, 1].
inline double noise(double x, double y, uint32_t seed) {
    const double fx = std::floor(x), fy = std::floor(y);
    const int32_t ix = static_cast<int32_t>(fx), iy = static_cast<int32_t>(fy);
    const double dx = x - fx, dy = y - fy;
    const double u = dx * dx * dx * (dx * (dx * 6 - 15) + 10), v = dy * dy * dy * (dy * (dy * 6 - 15) + 10);
    const double a = grad2(hash2(ix, iy, seed), dx, dy), b = grad2(hash2(ix + 1, iy, seed), dx - 1, dy);
    const double c = grad2(hash2(ix, iy + 1, seed), dx, dy - 1), d = grad2(hash2(ix + 1, iy + 1, seed), dx - 1, dy - 1);
    return mix(mix(a, b, u), mix(c, d, u), v) * 1.5;
}
inline double fbm(double x, double y, uint32_t seed, int octaves, double gain = 0.5) {
    double sum = 0, amp = 1, norm = 0;
    for (int o = 0; o < octaves; ++o) {
        sum += amp * noise(x, y, seed + static_cast<uint32_t>(o) * 1013u);
        norm += amp;
        amp *= gain;
        const double nx = 1.6 * x - 1.2 * y, ny = 1.2 * x + 1.6 * y;  // rotation et doublement : casse la grille
        x = nx + 17.3; y = ny - 9.1;
    }
    return sum / norm;
}
inline double ridged(double x, double y, uint32_t seed, int octaves) {
    double sum = 0, amp = 1, norm = 0;
    for (int o = 0; o < octaves; ++o) {
        const double n = 1 - dabs(noise(x, y, seed + static_cast<uint32_t>(o) * 7919u));
        sum += amp * n * n;
        norm += amp;
        amp *= 0.5;
        const double nx = 1.6 * x - 1.2 * y, ny = 1.2 * x + 1.6 * y;
        x = nx - 31.7; y = ny + 11.9;
    }
    return sum / norm;
}

// ---- Empreinte ----
// FNV-1a 64 bits sur des entiers : sert à comparer deux mondes, pas à protéger un secret.
struct Print {
    uint64_t h = 0xCBF29CE484222325ull;
    void byte(uint8_t b) { h = (h ^ b) * 0x100000001B3ull; }
    void u64(uint64_t v) { for (int i = 0; i < 8; ++i) byte(static_cast<uint8_t>(v >> (8 * i))); }
    void i(int64_t v) { u64(static_cast<uint64_t>(v)); }
    void cm(double metres) { i(static_cast<int64_t>(std::floor(metres * 100 + 0.5))); }
    void text(const char* s) { for (; *s; ++s) byte(static_cast<uint8_t>(*s)); byte(0); }
};

// SipHash-2-4 : fonction à clé secrète. Sans la clé, la sortie ne se devine pas à partir des entrées.
// Elle sert au serveur pour choisir quelles trouvailles rares sont actives.
inline uint64_t siphash(uint64_t k0, uint64_t k1, const uint64_t* words, int count) {
    uint64_t v0 = k0 ^ 0x736f6d6570736575ull, v1 = k1 ^ 0x646f72616e646f6dull;
    uint64_t v2 = k0 ^ 0x6c7967656e657261ull, v3 = k1 ^ 0x7465646279746573ull;
    auto rotl = [](uint64_t x, int b) { return (x << b) | (x >> (64 - b)); };
    auto round = [&] {
        v0 += v1; v1 = rotl(v1, 13); v1 ^= v0; v0 = rotl(v0, 32);
        v2 += v3; v3 = rotl(v3, 16); v3 ^= v2;
        v0 += v3; v3 = rotl(v3, 21); v3 ^= v0;
        v2 += v1; v1 = rotl(v1, 17); v1 ^= v2; v2 = rotl(v2, 32);
    };
    for (int i = 0; i < count; ++i) { v3 ^= words[i]; round(); round(); v0 ^= words[i]; }
    const uint64_t tail = static_cast<uint64_t>(count * 8) << 56;
    v3 ^= tail; round(); round(); v0 ^= tail;
    v2 ^= 0xff; round(); round(); round(); round();
    return v0 ^ v1 ^ v2 ^ v3;
}

}  // namespace aelyra::world
