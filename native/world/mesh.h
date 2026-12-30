// Maillages construits par le générateur : arbres, pierres, modules bâtis, mannequins. Aucune ressource tierce.
#pragma once
#include <vector>

#include "grid.h"

namespace aelyra::world {

inline V3 operator+(V3 a, V3 b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
inline V3 operator-(V3 a, V3 b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
inline V3 operator*(V3 a, double k) { return {a.x * k, a.y * k, a.z * k}; }
inline double dot3(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline V3 cross3(V3 a, V3 b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
inline double len3(V3 a) { return std::sqrt(dot3(a, a)); }
inline V3 norm3(V3 a) { const double l = len3(a); return l > 1e-12 ? a * (1 / l) : V3{0, 0, 1}; }
inline V3 mix3(V3 a, V3 b, double t) { return a * (1 - t) + b * t; }
inline void frame3(V3 dir, V3& u, V3& v) {
    u = norm3(cross3(dir, dabs(dir.z) < 0.9 ? V3{0, 0, 1} : V3{1, 0, 0}));
    v = cross3(dir, u);
}

// Matière d'un sommet : elle choisit le motif de surface, la couleur vient à part.
enum class Mat : uint8_t { Stone, Shell, Copper, Wood, Cloth, Tile, Amber, Plaster, Water, Iron, Paper, Skin, Bark, Leaf, Earth };
struct Ink { uint8_t r = 200, g = 190, b = 170, glow = 0; Mat mat = Mat::Stone; };
inline Ink ink(uint32_t rgb, Mat mat, int glow = 0) { return {uint8_t(rgb >> 16), uint8_t(rgb >> 8), uint8_t(rgb), uint8_t(glow), mat}; }
inline Ink shade(Ink k, double f) {
    auto c = [&](uint8_t v) { return uint8_t(clamp(v * f, 0, 255)); };
    return {c(k.r), c(k.g), c(k.b), k.glow, k.mat};
}

struct Mesh {
    std::vector<float> pos, nrm, uv, sway;   // sway : souplesse au vent, 0 au pied, 1 au bout des feuilles
    std::vector<uint8_t> rgba, mat;          // a : lumière propre
    std::vector<uint32_t> idx;
    uint32_t bark_indices = 0;               // arbres : les premiers indices sont l'écorce, le reste les feuilles
    int triangles() const { return int(idx.size() / 3); }
    size_t vertices() const { return mat.size(); }
};

struct Builder {
    Mesh& m;
    Ink pen;
    V3 o{0, 0, 0};            // repère courant : origine, rotation autour de z, échelle
    double s = 0, c = 1, k = 1;

    explicit Builder(Mesh& mesh) : m(mesh) {}
    void place(V3 origin, double yaw, double scale = 1) { o = origin; sincos(yaw, s, c); k = scale; }
    V3 out(V3 p) const { return {o.x + k * (p.x * c - p.y * s), o.y + k * (p.x * s + p.y * c), o.z + k * p.z}; }
    V3 turn(V3 n) const { return {n.x * c - n.y * s, n.x * s + n.y * c, n.z}; }

    uint32_t vertex(V3 p, V3 n, double u = 0, double v = 0, double sway = 0) {
        p = out(p); n = turn(n);
        for (double q : {p.x, p.y, p.z}) m.pos.push_back(float(q));
        for (double q : {n.x, n.y, n.z}) m.nrm.push_back(float(q));
        m.uv.push_back(float(u)); m.uv.push_back(float(v));
        m.sway.push_back(float(sway));
        for (uint8_t q : {pen.r, pen.g, pen.b, pen.glow}) m.rgba.push_back(q);
        m.mat.push_back(uint8_t(pen.mat));
        return uint32_t(m.mat.size() - 1);
    }
    void tri(uint32_t a, uint32_t b, uint32_t d) { m.idx.push_back(a); m.idx.push_back(b); m.idx.push_back(d); }
    // Facette plane, sommets dans le sens direct vu de dehors.
    void face(const V3* p, int n) {
        const V3 nn = norm3(cross3(p[1] - p[0], p[2] - p[0]));
        uint32_t first = 0;
        for (int i = 0; i < n; ++i) {
            const uint32_t id = vertex(p[i], nn, len({p[i].x - p[0].x, p[i].y - p[0].y}), p[i].z);
            if (i == 0) first = id;
            if (i > 1) tri(first, id - 1, id);
        }
    }
    void quad(V3 a, V3 b, V3 d, V3 e) { const V3 p[4] = {a, b, d, e}; face(p, 4); }

    // Pavé posé sur z0, qui peut rétrécir vers le haut, avec des arêtes abattues : aucune pierre n'a d'angle vif.
    void block(V3 base, double sx, double sy, double sz, double yaw = 0, double taper = 1, double bevel = 0) {
        double sn, cs;
        sincos(yaw, sn, cs);
        auto at = [&](double x, double y, double z) { return V3{base.x + x * cs - y * sn, base.y + x * sn + y * cs, base.z + z}; };
        const double hx = sx / 2, hy = sy / 2, tx = hx * taper, ty = hy * taper, b = dmin(bevel, 0.4 * dmin(dmin(tx, ty), sz));
        const V3 lo[4] = {at(-hx, -hy, 0), at(hx, -hy, 0), at(hx, hy, 0), at(-hx, hy, 0)};
        const V3 mid[4] = {at(-tx, -ty, sz - b), at(tx, -ty, sz - b), at(tx, ty, sz - b), at(-tx, ty, sz - b)};
        const V3 top[4] = {at(-tx + b, -ty + b, sz), at(tx - b, -ty + b, sz), at(tx - b, ty - b, sz), at(-tx + b, ty - b, sz)};
        for (int i = 0; i < 4; ++i) {
            const int j = (i + 1) & 3;
            quad(lo[i], lo[j], mid[j], mid[i]);
            if (b > 0) quad(mid[i], mid[j], top[j], top[i]);
        }
        quad(top[0], top[1], top[2], top[3]);
        if (base.z > 0.3) quad(lo[3], lo[2], lo[1], lo[0]);
    }
    // Tube effilé le long d'une ligne ; `flat` aplatit la section, `lid` ferme le bout.
    void tube(const std::vector<V3>& line, const std::vector<double>& radius, int sides, double sway0 = 0, double sway1 = 0, bool lid = false, double flat = 1) {
        uint32_t before = 0;
        double along = 0;
        V3 u{1, 0, 0}, v{0, 1, 0};
        for (size_t i = 0; i < line.size(); ++i) {
            const V3 dir = norm3(i + 1 < line.size() ? line[i + 1] - line[i] : line[i] - line[i - 1]);
            // Repère transporté : le tube ne vrille pas d'un anneau à l'autre.
            if (i == 0) frame3(dir, u, v);
            else { u = norm3(u - dir * dot3(u, dir)); v = cross3(dir, u); }
            if (i) along += len3(line[i] - line[i - 1]);
            const double t = line.size() > 1 ? double(i) / double(line.size() - 1) : 0;
            const uint32_t ring = uint32_t(m.mat.size());
            for (int q = 0; q <= sides; ++q) {
                double sn, cs;
                sincos(kTau * q / sides, sn, cs);
                const V3 n = u * cs + v * sn;
                vertex(line[i] + u * (cs * radius[i]) + v * (sn * radius[i] * flat), n, double(q) / sides, along * 0.5, mix(sway0, sway1, t));
            }
            if (i) for (int q = 0; q < sides; ++q) {
                const uint32_t a = before + uint32_t(q), b = ring + uint32_t(q);
                tri(a, a + 1, b); tri(a + 1, b + 1, b);
            }
            before = ring;
        }
        if (!lid) return;
        const V3 dir = norm3(line.back() - line[line.size() - 2]);
        const uint32_t hub = vertex(line.back(), dir, 0.5, along * 0.5, sway1);
        for (int q = 0; q < sides; ++q) {
            double a0, b0, a1, b1;
            sincos(kTau * q / sides, a0, b0); sincos(kTau * (q + 1) / sides, a1, b1);
            const double r = radius.back();
            const uint32_t e = vertex(line.back() + u * (b0 * r) + v * (a0 * r * flat), dir, 0, along * 0.5, sway1);
            const uint32_t f = vertex(line.back() + u * (b1 * r) + v * (a1 * r * flat), dir, 1, along * 0.5, sway1);
            tri(hub, e, f);
        }
    }
    // Volume de révolution autour de z ; le profil donne rayon et hauteur, de bas en haut par l'extérieur.
    void lathe(V3 at, const std::vector<V2>& profile, int sides, double a0 = 0, double a1 = kTau) {
        for (size_t i = 0; i + 1 < profile.size(); ++i) {
            const V2 p = profile[i], q = profile[i + 1];
            const V2 d = unit_of({q.y - p.y, p.x - q.x});  // normale dans le plan du profil
            const uint32_t row = uint32_t(m.mat.size());
            for (int n = 0; n <= sides; ++n) {
                double sn, cs;
                sincos(mix(a0, a1, double(n) / sides), sn, cs);
                const V3 nn = norm3({cs * d.x, sn * d.x, d.y});
                vertex(at + V3{cs * p.x, sn * p.x, p.y}, nn, double(n) / sides * 4, p.y);
                vertex(at + V3{cs * q.x, sn * q.x, q.y}, nn, double(n) / sides * 4, q.y);
            }
            for (int n = 0; n < sides; ++n) {
                const uint32_t a = row + uint32_t(n) * 2;
                if (p.x > 1e-6) tri(a, a + 2, a + 1);
                if (q.x > 1e-6) tri(a + 1, a + 2, a + 3);
            }
        }
    }
    // Ellipsoïde orienté : corps, pierres, fruits. `rough` le cabosse.
    void blob(V3 at, V3 half, V3 along, int cols, int rows, double rough = 0, uint32_t seed = 0, double sway = 0) {
        const V3 x = norm3(along);
        V3 y, z;
        frame3(x, y, z);
        const uint32_t base = uint32_t(m.mat.size());
        for (int r = 0; r <= rows; ++r) for (int q = 0; q <= cols; ++q) {
            double sa, ca, sb, cb;
            sincos(kTau * (q % cols) / cols, sa, ca);
            sincos(kPi * r / rows, sb, cb);
            const V3 e{cb, sb * ca, sb * sa};
            const double f = rough > 0 ? 1 + rough * noise(e.x * 1.7 + 2.3 * e.z, e.y * 1.7 - 1.9 * e.z, seed) : 1;
            const V3 n = norm3(x * (e.x / half.x) + y * (e.y / half.y) + z * (e.z / half.z));
            vertex(at + x * (e.x * half.x * f) + y * (e.y * half.y * f) + z * (e.z * half.z * f), n, double(q) / cols, double(r) / rows, sway);
        }
        for (int r = 0; r < rows; ++r) for (int q = 0; q < cols; ++q) {
            const uint32_t a = base + uint32_t(r * (cols + 1) + q), d = a + uint32_t(cols) + 1;
            if (r > 0) tri(a, d, a + 1);
            if (r + 1 < rows) tri(a + 1, d, d + 1);
        }
    }
};

}  // namespace aelyra::world
