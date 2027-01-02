// Grilles et géométrie plane. x vers l'est, y vers le sud, z vers le haut, en mètres, origine au centre de la carte.
#pragma once
#include <cstddef>
#include <cstdint>
#include <vector>

#include "dmath.h"

namespace aelyra::world {

struct V2 { double x = 0, y = 0; };
struct V3 { double x = 0, y = 0, z = 0; };
inline V2 operator+(V2 a, V2 b) { return {a.x + b.x, a.y + b.y}; }
inline V2 operator-(V2 a, V2 b) { return {a.x - b.x, a.y - b.y}; }
inline V2 operator*(V2 a, double k) { return {a.x * k, a.y * k}; }
inline double dot(V2 a, V2 b) { return a.x * b.x + a.y * b.y; }
inline double cross(V2 a, V2 b) { return a.x * b.y - a.y * b.x; }
inline double len(V2 a) { return hypot2(a.x, a.y); }
inline double dist(V2 a, V2 b) { return hypot2(a.x - b.x, a.y - b.y); }
inline V2 unit_of(V2 a) { const double l = len(a); return l > 1e-12 ? V2{a.x / l, a.y / l} : V2{1, 0}; }
inline V2 polar(double angle, double r = 1) { double s, c; sincos(angle, s, c); return {c * r, s * r}; }
// Un point donné dans le repère d'un objet posé en `o`, tourné de `yaw`.
inline V2 local_to(V2 o, double yaw, double x, double y) { double s, c; sincos(yaw, s, c); return {o.x + x * c - y * s, o.y + x * s + y * c}; }

// Distance au segment ; t reçoit la position du pied sur le segment, dans [0, 1].
inline double seg_dist(V2 p, V2 a, V2 b, double* t = nullptr) {
    const V2 ab = b - a, ap = p - a;
    const double l2 = dot(ab, ab);
    const double k = l2 > 0 ? sat(dot(ap, ab) / l2) : 0;
    if (t) *t = k;
    return dist(p, a + ab * k);
}

// Union lissée : raccorde deux volumes comme de la chair, sans arête.
inline double smin(double a, double b, double k) {
    const double h = dmax(k - dabs(a - b), 0) / k;
    return dmin(a, b) - h * h * k * 0.25;
}

// Grille carrée de n x n nœuds, espacés de `cell` mètres, centrée sur l'origine.
template <class T>
struct Grid {
    int n = 0;
    double cell = 1, org = 0;
    std::vector<T> v;

    Grid() = default;
    Grid(int size, double spacing, T fill = T()) : n(size), cell(spacing), org(-(size - 1) * spacing / 2), v(size_t(size) * size, fill) {}
    T& at(int i, int j) { return v[size_t(j) * n + i]; }
    const T& at(int i, int j) const { return v[size_t(j) * n + i]; }
    bool in(int i, int j) const { return i >= 0 && j >= 0 && i < n && j < n; }
    double pos(int i) const { return org + i * cell; }
    V2 node(int i, int j) const { return {pos(i), pos(j)}; }
    V2 node(size_t k) const { return node(int(k % size_t(n)), int(k / size_t(n))); }
    int snap(double w) const {
        const int i = int(std::floor((w - org) / cell + 0.5));
        return i < 0 ? 0 : (i >= n ? n - 1 : i);
    }
    size_t near(V2 p) const { return size_t(snap(p.y)) * n + snap(p.x); }
    const T& nearest(V2 p) const { return v[near(p)]; }

    double linear(double x, double y) const {
        double fx = clamp((x - org) / cell, 0, n - 1.000001), fy = clamp((y - org) / cell, 0, n - 1.000001);
        const int i = int(fx), j = int(fy);
        fx -= i; fy -= j;
        const T* r = &v[size_t(j) * n + i];
        return mix(mix(double(r[0]), double(r[1]), fx), mix(double(r[n]), double(r[n + 1]), fx), fy);
    }
    // Interpolation B-spline cubique : dérivée continue, donc pas de facettes visibles sur les pentes.
    double cubic(double x, double y) const {
        const double gx = clamp((x - org) / cell, 0, n - 1.000001), gy = clamp((y - org) / cell, 0, n - 1.000001);
        const int i = int(gx), j = int(gy);
        double wx[4], wy[4];
        weights(gx - i, wx); weights(gy - j, wy);
        double sum = 0;
        for (int b = 0; b < 4; ++b) {
            const int jj = j + b - 1 < 0 ? 0 : (j + b - 1 >= n ? n - 1 : j + b - 1);
            const T* row = &v[size_t(jj) * n];
            double line = 0;
            for (int a = 0; a < 4; ++a) {
                const int ii = i + a - 1 < 0 ? 0 : (i + a - 1 >= n ? n - 1 : i + a - 1);
                line += wx[a] * double(row[ii]);
            }
            sum += wy[b] * line;
        }
        return sum;
    }

private:
    static void weights(double t, double* w) {
        const double t2 = t * t, t3 = t2 * t;
        w[0] = (1 - 3 * t + 3 * t2 - t3) / 6;
        w[1] = (4 - 6 * t2 + 3 * t3) / 6;
        w[2] = (1 + 3 * t + 3 * t2 - 3 * t3) / 6;
        w[3] = t3 / 6;
    }
};

// Catmull-Rom centripète simplifiée (uniforme), par composante.
inline double catmull(double a, double b, double c, double d, double t) {
    return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t);
}

constexpr int kDx[8] = {1, 1, 0, -1, -1, -1, 0, 1};
constexpr int kDy[8] = {0, 1, 1, 1, 0, -1, -1, -1};
constexpr double kDl[8] = {1, 1.41421356237309504880, 1, 1.41421356237309504880, 1, 1.41421356237309504880, 1, 1.41421356237309504880};

}  // namespace aelyra::world
