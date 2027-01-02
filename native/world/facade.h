// Outils d'architecte : nappes lissées, pans de mur percés de baies, toits à croupes relevées, viaducs.
// Le jeu de construction d'Oréa et sa ville haute s'en servent tous les deux.
#pragma once
#include "mesh.h"

namespace aelyra::world {

// Nappe (u, v) dans 0..1 aux normales lissées. Le dehors est du côté de du × dv ; `sway` donne la souplesse au vent.
template <class F> void sheet(Builder& b, int nu, int nv, F at, double sway = 0) {
    const uint32_t first = uint32_t(b.m.mat.size());
    constexpr double e = 1e-3;
    for (int j = 0; j <= nv; ++j) for (int i = 0; i <= nu; ++i) {
        const double u = double(i) / nu, v = double(j) / nv;
        const V3 u0 = at(dmax(0, u - e), v), u1 = at(dmin(1, u + e), v), v0 = at(u, dmax(0, v - e)), v1 = at(u, dmin(1, v + e));
        b.vertex(at(u, v), norm3(cross3(u1 - u0, v1 - v0)), u * 4, v * 4, sway * v);
    }
    for (int j = 0; j < nv; ++j) for (int i = 0; i < nu; ++i) {
        const uint32_t a = first + uint32_t(j * (nu + 1) + i), d = a + uint32_t(nu) + 1;
        b.tri(a, a + 1, d); b.tri(a + 1, d + 1, d);
    }
}

// Un pan de mur : `turn` est la direction vers laquelle il regarde, `foot` le milieu de son pied.
// Dans son repère, x court le long du mur, z monte, et `out` s'en éloigne vers le dehors.
struct Pane {
    Builder& b;
    V3 o, e, n;
    Pane(Builder& builder, V3 foot, double turn) : b(builder), o(foot) { double s, c; sincos(turn, s, c); n = {c, s, 0}; e = {-s, c, 0}; }
    // Un mur entre deux points au sol ; il regarde la droite de celui qui va de p à q.
    Pane(Builder& builder, V3 p, V3 q) : b(builder), o((p + q) * 0.5) { const V3 d = norm3({q.x - p.x, q.y - p.y, 0}); e = d; n = {d.y, -d.x, 0}; }
    V3 at(double x, double z, double out = 0) const { return {o.x + e.x * x + n.x * out, o.y + e.y * x + n.y * out, o.z + z}; }

    void rect(double x0, double z0, double x1, double z1, double out = 0) const { b.quad(at(x0, z0, out), at(x1, z0, out), at(x1, z1, out), at(x0, z1, out)); }
    // Moulure, poteau, linteau : un relief de `out` mètres collé au mur, fermé sur quatre côtés.
    void band(double x0, double x1, double z0, double z1, double out, double from = 0) const {
        rect(x0, z0, x1, z1, out);
        b.quad(at(x0, z1, out), at(x1, z1, out), at(x1, z1, from), at(x0, z1, from));
        b.quad(at(x0, z0, from), at(x1, z0, from), at(x1, z0, out), at(x0, z0, out));
        b.quad(at(x0, z0, from), at(x0, z0, out), at(x0, z1, out), at(x0, z1, from));
        b.quad(at(x1, z0, out), at(x1, z0, from), at(x1, z1, from), at(x1, z1, out));
    }
    // Baie cintrée : appui `sill`, naissance de l'arc `spring`, demi-largeur `half` ; `point` au-dessus de 1 élance l'arc.
    struct Bay { double x = 0, half = 1, sill = 0, spring = 2, point = 1, deep = 0.6; };
    static double head(const Bay& q) { return q.spring + q.half * q.point; }
    V2 arc(const Bay& q, double t) const { double s, c; sincos(kPi * t, s, c); return {q.x - q.half * c, q.spring + q.half * q.point * s}; }
    // Le vide de la baie, peint à `out` mètres du mur : une fenêtre de loin, le fond d'une niche de près. `low` éclaire le bas.
    void light(const Bay& q, int steps, double out, const Ink& high, const Ink& low) const {
        const uint32_t base = uint32_t(b.m.mat.size());
        for (int i = 0; i <= steps; ++i) {
            const V2 p = arc(q, double(i) / steps);
            b.pen = low; b.vertex(at(p.x, q.sill, out), n, p.x, q.sill);
            b.pen = high; b.vertex(at(p.x, p.y, out), n, p.x, p.y);
        }
        for (uint32_t i = 0; i < uint32_t(steps); ++i) { const uint32_t a = base + 2 * i; b.tri(a, a + 2, a + 1); b.tri(a + 1, a + 2, a + 3); }
    }
    // Un mur de x0 à x1 et de z0 à z1, percé de cette baie : piédroits, écoinçons, allège, tableau et intrados.
    void bay(double x0, double x1, double z0, double z1, const Bay& q, int steps, const Ink& stone) const {
        const double l = q.x - q.half, r = q.x + q.half;
        b.pen = stone;
        if (l > x0) rect(x0, z0, l, z1);
        if (r < x1) rect(r, z0, x1, z1);
        if (q.sill > z0) rect(l, z0, r, q.sill);
        for (int i = 0; i < steps; ++i) { const V2 p = arc(q, double(i) / steps), w = arc(q, double(i + 1) / steps); b.quad(at(p.x, p.y), at(w.x, w.y), at(w.x, z1), at(p.x, z1)); }
        if (q.deep <= 0) return;
        b.pen = shade(stone, 0.84);
        b.quad(at(l, q.sill), at(l, q.sill, -q.deep), at(l, q.spring, -q.deep), at(l, q.spring));
        b.quad(at(r, q.sill, -q.deep), at(r, q.sill), at(r, q.spring), at(r, q.spring, -q.deep));
        b.quad(at(l, q.sill), at(r, q.sill), at(r, q.sill, -q.deep), at(l, q.sill, -q.deep));
        for (int i = 0; i < steps; ++i) { const V2 p = arc(q, double(i) / steps), w = arc(q, double(i + 1) / steps); b.quad(at(w.x, w.y), at(p.x, p.y), at(p.x, p.y, -q.deep), at(w.x, w.y, -q.deep)); }
    }
    // Archivolte : les claveaux qui cernent la baie, en saillie de `out`.
    void hood(const Bay& q, int steps, double wide, double out, const Ink& stone, bool legs = true) const {
        auto rim = [&](double t, double grow) { double s, c; sincos(kPi * t, s, c); return V2{q.x - (q.half + grow) * c, q.spring + (q.half * q.point + grow) * s}; };
        for (int i = 0; i < steps; ++i) {
            const double t0 = double(i) / steps, t1 = double(i + 1) / steps;
            const V2 a = rim(t0, 0), c = rim(t1, 0), d = rim(t1, wide), f = rim(t0, wide);
            b.pen = shade(stone, i & 1 ? 0.95 : 1.06);
            b.quad(at(a.x, a.y, out), at(c.x, c.y, out), at(d.x, d.y, out), at(f.x, f.y, out));
            b.quad(at(f.x, f.y, out), at(d.x, d.y, out), at(d.x, d.y), at(f.x, f.y));
            b.quad(at(c.x, c.y, out), at(a.x, a.y, out), at(a.x, a.y), at(c.x, c.y));
        }
        if (!legs) return;
        b.pen = stone;
        band(q.x - q.half - wide, q.x - q.half, q.sill, q.spring, out);
        band(q.x + q.half, q.x + q.half + wide, q.sill, q.spring, out);
    }
};

// Toit : du rectangle de l'égout (hx + over, hy + over) au rectangle du haut (ix, iy). iy nul donne une croupe à faîtage,
// ix et iy nuls une flèche. `sag` creuse le versant, `lift` relève les coins.
struct Roof {
    double hx = 5, hy = 4, over = 1, ix = 2, iy = 0, z = 0, rise = 3, lift = 0, sag = 0.45;
    double up(double t) const { return rise * t * (1 - sag + sag * t); }
    // side : 0 vers +x, 1 vers +y, 2 vers -x, 3 vers -y ; q de -1 à 1 le long de l'égout, t de 0 (égout) à 1 (haut).
    V3 at(int side, double q, double t) const {
        const double x = mix(hx + over, ix, t), y = mix(hy + over, iy, t), a = dabs(q), h = z + up(t) + lift * a * a * a * a * a * cube(1 - t);
        return side == 0 ? V3{x, q * y, h} : side == 1 ? V3{-q * x, y, h} : side == 2 ? V3{-x, -q * y, h} : V3{q * x, -y, h};
    }
    static double cube(double t) { return t * t * t; }
};
inline void roof_mesh(Builder& b, const Roof& r, int cols, int rows, const Ink& tile, const Ink& board, double thick, const Ink* ridge, double fat = 0.2) {
    for (int side = 0; side < 4; ++side) {
        b.pen = tile;
        sheet(b, cols, rows, [&](double u, double v) { return r.at(side, 2 * u - 1, v); });
        // Rive et sous-face : on les voit d'en bas, depuis la rue.
        b.pen = board;
        for (int i = 0; i < cols; ++i) {
            const double q0 = 2.0 * i / cols - 1, q1 = 2.0 * (i + 1) / cols - 1;
            const V3 a = r.at(side, q0, 0), c = r.at(side, q1, 0), down{0, 0, -thick};
            b.quad(a + down, c + down, c, a);
            const V3 wall0{clamp(a.x, -r.hx, r.hx), clamp(a.y, -r.hy, r.hy), r.z - thick}, wall1{clamp(c.x, -r.hx, r.hx), clamp(c.y, -r.hy, r.hy), r.z - thick};
            b.quad(c + down, a + down, wall0, wall1);
        }
    }
    if (!ridge) return;
    b.pen = *ridge;
    for (int k = 0; k < 4; ++k) {
        std::vector<V3> line;
        std::vector<double> rad;
        for (int i = 0; i <= rows + 1; ++i) { const double t = double(i) / (rows + 1); V3 p = r.at(k, 1, t); p.z += 0.4 * fat; line.push_back(p); rad.push_back(fat * (i ? 1 : 0.7)); }
        b.tube(line, rad, 4, 0, 0, false);
    }
    if (r.ix > 0.2 && r.iy < 0.1) b.tube({{-r.ix, 0, r.z + r.rise + fat * 0.4}, {r.ix, 0, r.z + r.rise + fat * 0.4}}, {fat * 1.4, fat * 1.4}, 5);
}

}  // namespace aelyra::world
