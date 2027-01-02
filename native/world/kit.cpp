#include "kit.h"

#include <algorithm>

namespace aelyra::world {
namespace {

// Palette d'Oréa : calcaire ivoire, sève ambre, vert sauge, indigo désaturé, cuivre oxydé.
const Ink kIvory = ink(0xd6cab0, Mat::Stone), kJoint = ink(0xb3a588, Mat::Stone), kPave = ink(0xc3b79d, Mat::Stone);
const Ink kCopper = ink(0x5f9382, Mat::Copper), kRaw = ink(0xa56a42, Mat::Copper), kIron = ink(0x4a4a50, Mat::Iron);
const Ink kWood = ink(0x7c5b3f, Mat::Wood), kOld = ink(0x5b4433, Mat::Wood), kPlank = ink(0x94734f, Mat::Wood);
const Ink kPlaster = ink(0xe7dcc4, Mat::Plaster), kShell = ink(0x857a69, Mat::Shell), kPearl = ink(0xb9ab93, Mat::Shell);
const Ink kEmber = ink(0xff9a3c, Mat::Amber, 255), kSap = ink(0xffbe5a, Mat::Amber, 230), kPane = ink(0xf6c46a, Mat::Amber, 120);
const Ink kWater = ink(0x3d727a, Mat::Water), kPaper = ink(0xe5dbc0, Mat::Paper), kInk = ink(0x3a3340, Mat::Paper);
const uint32_t kRoof[4] = {0x7d9877, 0x505b82, 0xa86a3c, 0x5f6c74};
const uint32_t kCloth[5] = {0xd8963c, 0x4c568a, 0x8ea784, 0xe6dcc3, 0xa5523c};

Rng local(const Piece& p) { return Rng(key(0x5EED, p.kind, int64_t(std::floor(p.x * 8)), int64_t(std::floor(p.y * 8)), int64_t(std::floor(p.z * 8)))); }

// Mur en lits de pierre : chaque assise déborde un peu, les joints ne s'alignent jamais.
void courses(Builder& b, Rng& r, double x0, double x1, double z0, double z1, double thick, int rows) {
    for (int i = 0; i < rows; ++i) {
        const double a = mix(z0, z1, double(i) / rows), e = mix(z0, z1, double(i + 1) / rows);
        b.pen = shade(kIvory, r.range(0.9, 1.05));
        const double dx = r.range(-0.02, 0.02), dy = r.range(-0.02, 0.02), wide = r.range(-0.03, 0.03), deep = r.range(-0.05, 0.05);
        b.block({(x0 + x1) / 2 + dx, dy, a}, x1 - x0 + wide, thick + deep, e - a - 0.02, 0, 1, 0.05);
    }
}

void wall(Builder& b, const Piece& p, Rng& r, int detail) {
    const double w = p.sx, t = p.sy, h = p.sz;
    const bool broken = p.variant & 1, window = p.variant & 2;
    if (detail) { b.pen = kIvory; b.block({0, 0, 0}, w, t, h, 0, 1, 0); return; }
    b.pen = kJoint;
    b.block({0, 0, 0}, w, t + 0.22, 0.95, 0, 1, 0.07);  // soubassement
    if (broken) {
        // Un pan ruiné descend en gradins vers le côté tombé.
        const int steps = 3;
        const bool left = r.chance(0.5);
        for (int i = 0; i < steps; ++i) {
            const double x0 = -w / 2 + w * i / steps, x1 = x0 + w / steps, fall = left ? i : steps - 1 - i;
            const double top = dmax(1.05, h * (1 - 0.24 * fall) + r.range(-0.15, 0.1));
            courses(b, r, x0, x1, 0.95, top, t, std::max(1, int((top - 0.95) / 0.7)));
        }
        return;
    }
    if (window && h > 3) {
        const double sill = 1.7, head = dmin(h - 0.6, 3.1), half = 0.42;
        courses(b, r, -w / 2, w / 2, 0.95, sill, t, 1);
        courses(b, r, -w / 2, -half, sill, head, t, 2);
        courses(b, r, half, w / 2, sill, head, t, 2);
        courses(b, r, -w / 2, w / 2, head, h - 0.2, t, std::max(1, int((h - head) / 0.8)));
        b.pen = kJoint;
        b.block({0, 0, sill - 0.08}, 1.05, t + 0.16, 0.14, 0, 1, 0.03);
    } else {
        courses(b, r, -w / 2, w / 2, 0.95, h - 0.2, t, std::max(1, int((h - 1.1) / 0.75)));
    }
    b.pen = shade(kIvory, 1.06);
    b.block({0, 0, h - 0.2}, w, t + 0.18, 0.2, 0, 1, 0.06);  // couronnement
}

void pier(Builder& b, const Piece& p, Rng& r, int detail) {
    const double t = p.sx, h = p.sz;
    const int sides = detail ? 5 : 8;
    std::vector<V3> line;
    std::vector<double> rad;
    b.pen = shade(kIvory, r.range(0.92, 1.04));
    if (p.variant & 1) {
        // Tronçon : le fût s'arrête sur une cassure en biais.
        const double tilt = r.range(0.1, 0.35), dir = r.u() * kTau;
        for (int i = 0; i <= 3; ++i) { const double u = i / 3.0; line.push_back({tilt * u * u * dcos(dir) * 0.5, tilt * u * u * dsin(dir) * 0.5, h * u}); rad.push_back(t * mix(0.6, 0.46, u)); }
        b.tube(line, rad, sides, 0, 0, true);
        if (!detail) { b.pen = kJoint; b.blob(line.back() + V3{0.1 * t, 0, 0}, {t * 0.42, t * 0.36, t * 0.3}, {1, 0.3, 0.4}, 6, 4, 0.5, uint32_t(r.next())); }
        return;
    }
    // Fût en nervure : base large, taille fine, tête évasée qui reçoit l'arche.
    const int rings = detail ? 3 : 7;
    for (int i = 0; i <= rings; ++i) {
        const double u = double(i) / rings;
        line.push_back({0, 0, h * u});
        rad.push_back(t * (0.62 - 0.26 * smooth(0, 0.7, u) + 0.24 * smooth(0.8, 1, u)));
    }
    b.tube(line, rad, sides, 0, 0, true, 0.86);
    if (!detail) { b.pen = kJoint; b.lathe({0, 0, 0}, {{t * 0.86, 0}, {t * 0.86, 0.62}, {t * 0.7, 0.78}, {t * 0.5, 0.8}}, 8); }
}

void arch(Builder& b, const Piece& p, Rng& r, int detail) {
    const double half = p.sx / 2.0, t = p.sy, rise = p.sz, band = 0.42 + 0.1 * p.sx / 6;
    const int n = detail ? 5 : 11;
    b.pen = shade(kIvory, r.range(0.95, 1.05));
    auto inner = [&](double u) { const double a = kPi * u; return V3{-half * dcos(a), 0, rise * dsin(a)}; };
    auto outer = [&](double u) { const double a = kPi * u; return V3{-(half + band * 0.6) * dcos(a), 0, (rise + band) * dsin(a)}; };
    for (int i = 0; i < n; ++i) {
        const double u0 = double(i) / n, u1 = double(i + 1) / n - (detail ? 0 : 0.008);
        const V3 y{0, t / 2, 0}, a = inner(u0), c = inner(u1), d = outer(u1), e = outer(u0);
        if (!detail && i == n / 2) b.pen = kCopper; else b.pen = shade(kIvory, (i & 1) ? 0.97 : 1.05);  // clef de cuivre
        const double lip = !detail && i == n / 2 ? 1.18 : 1;
        const V3 yy = y * lip;
        b.quad(a - yy, c - yy, d - yy, e - yy);
        b.quad(e + yy, d + yy, c + yy, a + yy);
        b.quad(e - yy, d - yy, d + yy, e + yy);
        b.quad(a + yy, c + yy, c - yy, a - yy);
    }
}

void rubble(Builder& b, const Piece& p, Rng& r, int detail) {
    const int n = detail ? 1 : 3 + int(r.below(3));
    for (int i = 0; i < n; ++i) {
        const double k = i == 0 ? 0.62 : r.range(0.22, 0.42), a = r.u() * kTau, d = i == 0 ? 0 : r.range(0.25, 0.5);
        b.pen = shade(kIvory, r.range(0.8, 1.02));
        const V3 lie{r.range(-1, 1), r.range(-1, 1), r.range(-0.2, 0.2)};
        const uint32_t dents = uint32_t(r.next());
        b.blob({d * p.sx * dcos(a), d * p.sy * dsin(a), p.sz * k * 0.45}, {p.sx * k * 0.6, p.sy * k * 0.55, p.sz * k * 0.95}, lie, 7, 5, 0.55, dents);
    }
}

void house(Builder& b, const Piece& p, Rng& r, int detail) {
    const double w = p.sx, d = p.sy, h = p.sz;
    const int style = p.variant >> 1, floors = std::max(1, int(h / 3.05 + 0.4));
    const bool drowned = p.variant & 1;
    const Ink roof = ink(kRoof[style & 3], Mat::Tile), wash = shade(kPlaster, (style & 4) ? 0.93 : 1.02);
    b.pen = kJoint;
    b.block({0, 0, -2.6}, w + 0.35, d + 0.35, 3.0, 0, 1, 0.08);  // soubassement, assez profond pour les pentes
    b.pen = wash;
    b.block({0, 0, 0.4}, w, d, h - 0.4, 0, 0.965, 0);
    // Toit en carapace : profil en ogive, débord large, faîte de cuivre.
    const double over = 0.75, rise = 0.34 * d + 0.7, hy = d / 2 + over, hx = w / 2 + 0.55;
    const int n = detail ? 4 : 10;
    auto prof = [&](double u) { const double q = dabs(u); return V3{0, u * hy, h - 0.28 + rise * (1 - dpow(q, 1.7)) + (q > 0.86 ? 0.9 * (q - 0.86) : 0)}; };
    b.pen = roof;
    for (int i = 0; i < n; ++i) {
        const V3 a = prof(-1 + 2.0 * i / n), c = prof(-1 + 2.0 * (i + 1) / n), x{hx, 0, 0}, t{0, 0, 0.16};
        const double sag = 0.10;
        const V3 mid{0, 0, sag};
        // Deux travées, légèrement creusées au milieu : le toit n'est jamais tiré au cordeau.
        b.quad(a + t - x, a + t - mid, c + t - mid, c + t - x);
        b.quad(a + t - mid, a + t + x, c + t + x, c + t - mid);
        if (!detail && (i == 0 || i == n - 1)) b.quad(c - x, c + x, a + x, a - x);
    }
    for (int s = -1; s <= 1; s += 2) {
        // Pignons.
        b.pen = wash;
        std::vector<V3> gable;
        for (int i = 0; i <= n; ++i) { const V3 q = prof((-1 + 2.0 * i / n) * 0.86); gable.push_back({s * w * 0.4825, dmax(-d / 2, dmin(d / 2, q.y)), q.z}); }
        gable.push_back({s * w * 0.4825, d / 2, h - 0.4}); gable.push_back({s * w * 0.4825, -d / 2, h - 0.4});
        if (s > 0) std::reverse(gable.begin(), gable.end());
        std::vector<V3> fan;
        for (auto& q : gable) fan.push_back(q);
        for (size_t i = 1; i + 1 < fan.size(); ++i) { const V3 t3[3] = {fan[0], fan[i + 1], fan[i]}; b.face(t3, 3); }
        if (!detail) {
            b.pen = kCopper;
            std::vector<V3> edge;
            std::vector<double> er;
            for (int i = 0; i <= n; ++i) { V3 q = prof(-1 + 2.0 * i / n); q.x = s * hx; q.z += 0.1; edge.push_back(q); er.push_back(0.09); }
            b.tube(edge, er, 4);
        }
    }
    if (detail) return;
    b.pen = kCopper;
    b.tube({prof(0) + V3{-hx - 0.35, 0, 0.42}, prof(0) + V3{0, 0, 0.14}, prof(0) + V3{hx + 0.35, 0, 0.42}}, {0.05, 0.13, 0.05}, 5);
    // Poteaux d'angle en côte, qui portent le débord.
    b.pen = kWood;
    for (int s = -1; s <= 1; s += 2) for (int q = -1; q <= 1; q += 2) {
        const double x = s * (w / 2 + 0.05), y = q * (d / 2 + 0.05);
        b.tube({{x, y, -0.2}, {x + s * 0.06, y + q * 0.05, h * 0.55}, {x + s * 0.12, y + q * 0.42, h - 0.35}}, {0.17, 0.12, 0.09}, 5);
    }
    // Porte et fenêtres : la façade regarde +y.
    const double f = d / 2 + 0.02;
    const double door = (style & 1) ? -0.2 * w : 0.18 * w;
    b.pen = kOld;
    b.block({door, f + 0.02, 0.4}, 1.15, 0.16, 2.15, 0, 0.92, 0.04);
    b.pen = kCopper;
    b.tube({{door - 0.75, f, 0.4}, {door - 0.66, f + 0.12, 2.3}, {door, f + 0.2, 2.95}, {door + 0.66, f + 0.12, 2.3}, {door + 0.75, f, 0.4}}, {0.09, 0.08, 0.08, 0.08, 0.09}, 5);
    b.pen = kSap;
    b.blob({door + 1.05, f + 0.32, 2.25}, {0.11, 0.11, 0.17}, {0, 0, 1}, 6, 4);
    for (int e = 0; e < floors; ++e) for (int side = 0; side < 4; ++side) {
        const bool front = side < 2;
        const double span = front ? w : d, z = 0.4 + 3.05 * e + 1.05;
        const int count = front ? 3 : 1;
        for (int q = 0; q < count; ++q) {
            const double at = count == 1 ? 0 : (-0.32 + 0.32 * q) * span;
            if (side == 0 && e == 0 && dabs(at - door) < 1.3) continue;
            if (r.chance(0.18)) continue;
            const double turn = side == 0 ? 0 : side == 1 ? kPi : side == 2 ? -kPi / 2 : kPi / 2, off = (front ? d : w) / 2 * 0.985 + 0.03;
            double sn, cs;
            sincos(turn, sn, cs);
            const V3 c{at * cs - off * sn, at * sn + off * cs, z};
            const V3 at3{side == 1 ? -c.x : c.x, side == 1 ? -off : c.y, z};
            b.pen = kJoint;
            b.block({at3.x, at3.y, z - 0.1}, 1.12, 0.2, 0.12, turn, 1, 0.02);
            b.pen = drowned || r.chance(0.35) ? ink(0x5c6f7c, Mat::Iron) : kPane;
            b.block(at3, 0.86, 0.1, 1.15, turn, 0.9, 0.03);
            b.pen = shade(ink(kRoof[(style + 1) & 3], Mat::Wood), 1.1);
            for (int v = -1; v <= 1; v += 2) b.block({at3.x + v * 0.66 * cs, at3.y + v * 0.66 * sn, z}, 0.36, 0.09, 1.15, turn, 1, 0.02);
        }
    }
    if (style & 2) { b.pen = kJoint; const double x = 0.27 * w * (style & 1 ? 1 : -1); b.block({x, -0.18 * d, h}, 0.8, 0.8, rise + 0.9, 0, 0.8, 0.06); b.pen = kCopper; b.lathe({x, -0.18 * d, h + rise + 0.9}, {{0.42, 0}, {0.5, 0.12}, {0.2, 0.42}, {0.02, 0.46}}, 7); }
}

void stall(Builder& b, const Piece& p, Rng& r, int detail) {
    const double w = p.sx, d = p.sy, h = p.sz;
    const int tint = (p.variant >> 1) & 3;
    b.pen = kWood;
    if (!detail) for (int s = -1; s <= 1; s += 2) for (int q = -1; q <= 1; q += 2) b.tube({{s * w * 0.48, q * d * 0.45, 0}, {s * w * 0.5, q * d * 0.48, h * (q > 0 ? 0.82 : 1)}}, {0.07, 0.05}, 5);
    b.pen = kPlank;
    b.block({0, 0.16 * d, 0}, w * 0.94, d * 0.5, 0.92, 0, 1, 0.04);
    // Auvent de toile, gonflé, à bandes.
    const int n = detail ? 2 : 6, m = detail ? 1 : 3;
    for (int i = 0; i < n; ++i) for (int j = 0; j < m; ++j) {
        auto at = [&](double u, double v) { return V3{(u - 0.5) * w * 1.16, mix(-0.62, 0.78, v) * d, mix(h * 1.02, h * 0.78, v) + 0.12 * dsin(kPi * u) - 0.10 * dsin(kPi * v)}; };
        b.pen = ink((i & 1) ? kCloth[3] : kCloth[tint == 3 ? 4 : tint], Mat::Cloth);
        const V3 a = at(double(i) / n, double(j) / m), c = at(double(i + 1) / n, double(j) / m), e = at(double(i + 1) / n, double(j + 1) / m), g = at(double(i) / n, double(j + 1) / m);
        b.quad(a, c, e, g); b.quad(g, e, c, a);
    }
    if (detail) return;
    for (int i = 0; i < 7; ++i) {
        b.pen = ink(i % 3 == 0 ? 0xd98a35 : (i % 3 == 1 ? 0x8fa86a : 0xb0584a), Mat::Leaf);
        b.blob({r.range(-0.42, 0.42) * w, 0.16 * d + r.range(-0.16, 0.16) * d, 1.0}, {0.13, 0.13, 0.11}, {0, 0, 1}, 6, 4, 0.2, uint32_t(i));
    }
}

void boat(Builder& b, const Piece& p, int detail) {
    const double l = p.sx, w = p.sy, h = p.sz;
    const int n = detail ? 4 : 9;
    auto rib = [&](double t, double side, double v) {
        // Coque : large au milieu, relevée aux deux bouts, comme une cosse ouverte.
        const double q = 2 * t - 1, half = w / 2 * dpow(1 - dpow(dabs(q), 2.6), 0.75), sheer = h * (0.75 + 0.75 * q * q);
        return V3{q * l / 2, side * half * dpow(v, 0.55), mix(-0.55 + 0.75 * q * q, sheer, v)};
    };
    for (int i = 0; i < n; ++i) for (int s = -1; s <= 1; s += 2) for (int j = 0; j < 3; ++j) {
        const double t0 = double(i) / n, t1 = double(i + 1) / n, v0 = j / 3.0, v1 = (j + 1) / 3.0;
        b.pen = j == 2 ? kCopper : shade(kWood, j ? 1.05 : 0.9);
        const V3 a = rib(t0, s, v0), c = rib(t1, s, v0), d = rib(t1, s, v1), e = rib(t0, s, v1);
        if (s < 0) { b.quad(a, c, d, e); b.pen = shade(kPlank, 0.9); b.quad(e, d, c, a); } else { b.quad(e, d, c, a); b.pen = shade(kPlank, 0.9); b.quad(a, c, d, e); }
    }
    if (detail) return;
    b.pen = kPlank;
    for (double x : {-0.22, 0.12}) b.block({x * l, 0, h * 0.42}, 0.32, w * 0.86, 0.07);
    if (p.variant >> 1 == 1) { b.pen = kWood; b.tube({{0.05 * l, 0, 0}, {0.03 * l, 0, l * 0.62}}, {0.09, 0.05}, 5); b.pen = ink(kCloth[1], Mat::Cloth); const V3 a{0.03 * l, 0.04, l * 0.6}, c{0.05 * l, 0.04, 1.3}, d{-0.4 * l, 0.5, 1.5}; b.quad(a, d, c, a); b.quad(a, c, d, a); }
}

void lamp(Builder& b, const Piece& p, int detail) {
    const double h = p.sz;
    b.pen = p.variant & 2 ? kPearl : kWood;
    b.tube({{0, 0, -0.3}, {-0.05, 0, h * 0.5}, {0.1, 0, h * 0.86}, {0.42, 0, h}, {0.62, 0, h * 0.95}}, {0.13, 0.09, 0.07, 0.05, 0.03}, detail ? 3 : 6);
    b.pen = kSap;
    b.blob({0.62, 0, h * 0.84}, {0.24, 0.15, 0.15}, {0, 0, 1}, detail ? 4 : 8, detail ? 3 : 6);
    if (!detail) { b.pen = kCopper; b.lathe({0.62, 0, h * 0.84}, {{0.1, 0.16}, {0.17, 0.2}, {0.04, 0.3}, {0.01, 0.31}}, 6); }
}

}  // namespace

void build_piece(Builder& b, const Piece& p, V3 origin, int detail) {
    Rng r = local(p);
    b.place({p.x - origin.x, p.y - origin.y, p.z - origin.z}, p.yaw);
    const double sx = p.sx, sy = p.sy, sz = p.sz;
    const Part kind = Part(p.kind);
    // De loin, seules les masses comptent.
    if (detail > 0 && (kind == Part::Slab || kind == Part::Crate || kind == Part::Bench || kind == Part::Cache || kind == Part::Hoop || kind == Part::Sign || kind == Part::Fence || (kind == Part::Rubble && sz < 0.7))) return;
    switch (kind) {
        case Part::Pier: pier(b, p, r, detail); break;
        case Part::Arch: arch(b, p, r, detail); break;
        case Part::Wall: wall(b, p, r, detail); break;
        case Part::Slab: {
            b.pen = shade(kPave, r.range(0.9, 1.06));
            const int cols = std::max(1, int(sx / 1.4 + 0.5)), rows = std::max(1, int(sy / 1.4 + 0.5));
            for (int j = 0; j < rows; ++j) for (int i = 0; i < cols; ++i) {
                if (r.chance(0.12)) continue;
                b.pen = shade(kPave, r.range(0.86, 1.08));
                const double lift = r.range(-0.03, 0.03), twist = r.range(-0.03, 0.03);
                b.block({(i + 0.5) / cols * sx - sx / 2, (j + 0.5) / rows * sy - sy / 2, lift}, sx / cols - 0.07, sy / rows - 0.07, sz, twist, 1, 0.04);
            }
            break;
        }
        case Part::Stair: {
            b.pen = shade(kIvory, r.range(0.94, 1.02));
            b.block({0, 0, -0.1}, sx, sy, sz + 0.1, 0, 1, 0.04);
            b.pen = kJoint;
            b.block({0, 0, -0.75}, sx * 0.7, sy * 0.6, 0.68, 0, 1.3, 0);
            break;
        }
        case Part::Hoop: b.pen = kCopper; b.lathe({0, 0, 0}, {{sx * 0.4, 0}, {sx * 0.47, 0.02}, {sx * 0.47, sz - 0.02}, {sx * 0.4, sz}}, 8); break;
        case Part::Rubble: rubble(b, p, r, detail); break;
        case Part::Lintel: {
            b.pen = shade(kIvory, r.range(0.94, 1.03));
            b.block({0, 0, -0.04}, sx + 0.9, sy, sz, 0, 0.99, 0.08);
            if (!detail) { b.pen = kCopper; for (int s = -1; s <= 1; s += 2) b.block({s * (sx / 2), 0, sz - 0.06}, 0.5, sy * 0.5, 0.14, 0, 0.8, 0.04); }
            break;
        }
        case Part::Altar: {
            // Stèle gravée : le texte regarde l'entrée.
            b.pen = kJoint; b.block({0, 0, -0.15}, sx * 1.5, sy * 1.15, 0.4, 0, 0.95, 0.06);
            b.pen = kIvory; b.block({0.06, 0, 0.22}, sx * 0.5, sy * 0.92, sz * 1.25, 0, 0.9, 0.12);
            if (!detail) for (int i = 0; i < 5; ++i) {
                b.pen = i == 0 ? ink(0xffc36b, Mat::Amber, 200) : kInk;
                const double z = 0.22 + sz * 1.25 * (0.84 - 0.15 * i), half = sy * (i == 0 ? 0.16 : 0.36 - 0.05 * r.u());
                const double x = 0.06 - sx * 0.25 * mix(1, 0.9, z / (sz * 1.4)) - 0.012;
                b.quad({x, half, z}, {x, -half, z}, {x, -half, z + 0.05}, {x, half, z + 0.05});
            }
            break;
        }
        case Part::Brazier: {
            const double k = sx / 2;
            if (p.variant & 1) {
                b.pen = kJoint; b.lathe({0, 0, -0.1}, {{k, 0}, {k * 0.95, sz * 0.5}, {k * 0.7, sz * 0.52}, {k * 0.62, sz * 0.3}}, detail ? 6 : 10);
                b.pen = kEmber; b.blob({0, 0, sz * 0.32}, {k * 0.6, k * 0.6, sz * 0.22}, {0, 0, 1}, 7, 4, 0.4, 5);
            } else {
                b.pen = kIron; b.lathe({0, 0, 0}, {{k * 0.7, 0}, {k * 0.2, sz * 0.2}, {k * 0.2, sz * 0.5}, {k, sz * 0.85}, {k * 0.9, sz * 0.9}, {k * 0.5, sz * 0.7}}, detail ? 5 : 9);
                b.pen = kEmber; b.blob({0, 0, sz * 0.86}, {k * 0.62, k * 0.62, sz * 0.24}, {0, 0, 1}, 6, 4, 0.5, 3);
            }
            break;
        }
        case Part::Basin: {
            const double k = sx / 2;
            b.pen = kIvory;
            if (p.variant & 1) b.lathe({0, 0, -0.1}, {{k * 0.62, 0}, {k * 0.4, sz * 0.4}, {k, sz + 0.1}, {k * 0.86, sz + 0.12}, {k * 0.55, sz * 0.7}}, detail ? 8 : 16);
            else b.lathe({0, 0, -0.1}, {{k * 1.04, 0}, {k, 0.25}, {k, sz}, {k * 0.86, sz + 0.06}, {k * 0.82, sz * 0.4}}, detail ? 8 : 18);
            b.pen = kWater;
            b.lathe({0, 0, sz * 0.72}, {{k * 0.84, 0}, {0.001, 0}}, detail ? 8 : 18);
            break;
        }
        case Part::Kiln: {
            const double k = sx / 2;
            b.pen = kIvory;
            b.lathe({0, 0, 0}, {{k, 0}, {k * 1.02, sz * 0.22}, {k * 0.9, sz * 0.5}, {k * 0.55, sz * 0.76}, {k * 0.28, sz * 0.86}, {k * 0.26, sz * 1.15}, {k * 0.16, sz * 1.15}}, detail ? 7 : 14);
            b.pen = kCopper;
            if (!detail) for (double q : {0.24, 0.5}) b.lathe({0, 0, sz * q}, {{k * (q < 0.3 ? 1.0 : 0.88), 0}, {k * (q < 0.3 ? 1.05 : 0.94), 0.03}, {k * (q < 0.3 ? 1.04 : 0.92), 0.2}, {k * (q < 0.3 ? 0.98 : 0.84), 0.22}}, 14);
            b.pen = ink(0x1c1512, Mat::Iron); b.block({-k * 0.94, 0, 0.2}, 0.5, 1.7, 1.7, 0, 0.85, 0.2);
            b.pen = kEmber; b.block({-k * 0.98, 0, 0.3}, 0.5, 1.2, 0.5, 0, 0.8, 0.1);
            break;
        }
        case Part::Shelf: {
            b.pen = kOld;
            for (int s = -1; s <= 1; s += 2) b.block({s * sx * 0.49, 0, 0}, 0.1, sy, sz);
            const int rows = detail ? 1 : 4;
            for (int i = 0; i < rows; ++i) {
                b.pen = kOld; b.block({0, 0, 0.2 + i * (sz - 0.3) / rows}, sx, sy, 0.07);
                double x = -sx * 0.45;
                while (!detail && x < sx * 0.42) {
                    const double t = r.range(0.06, 0.16);
                    if (!r.chance(0.25)) { b.pen = shade(kPaper, r.range(0.75, 1.02)); b.block({x + t / 2, 0, 0.27 + i * (sz - 0.3) / rows}, t, sy * 0.7, r.range(0.32, 0.46), 0, 1, 0.01); }
                    x += t + 0.03;
                }
            }
            break;
        }
        case Part::Channel: {
            b.pen = kIvory;
            b.block({0, 0, 0}, sx, sy, sz * 0.45, 0, 1, 0.05);
            for (int s = -1; s <= 1; s += 2) b.block({0, s * sy * 0.4, sz * 0.45}, sx, sy * 0.2, sz * 0.55, 0, 1, 0.04);
            b.pen = kWater; b.quad({-sx / 2, -sy * 0.3, sz * 0.7}, {sx / 2, -sy * 0.3, sz * 0.7}, {sx / 2, sy * 0.3, sz * 0.7}, {-sx / 2, sy * 0.3, sz * 0.7});
            break;
        }
        case Part::Rib: {
            std::vector<V3> line;
            std::vector<double> rad;
            const int n = detail ? 4 : 9;
            const double end = p.variant & 1 ? 0.45 : 1;
            for (int i = 0; i <= n; ++i) { double sn, cs; const double u = end * i / n; sincos(u * 1.48, sn, cs); line.push_back({-sx * (1 - cs), 0, sz * sn}); rad.push_back(mix(0.55, 0.16, u) * (1 + 0.12 * (i & 1))); }
            b.pen = kCopper;
            b.tube(line, rad, detail ? 4 : 6, 0, 0, true, 0.7);
            break;
        }
        case Part::Cache: {
            b.pen = kWood; b.block({0, 0, 0}, sx, sy, sz * 0.62, 0, 1, 0.03);
            b.pen = kCopper;
            for (double q : {-0.3, 0.3}) b.block({q * sx, 0, -0.01}, 0.09, sy + 0.05, sz * 0.66, 0, 1, 0.01);
            b.pen = kOld; b.block({0, 0, sz * 0.62}, sx * 1.02, sy * 1.02, sz * 0.32, 0, 0.8, 0.1);
            b.pen = kSap; b.blob({0, sy * 0.54, sz * 0.6}, {0.06, 0.06, 0.08}, {0, 0, 1}, 5, 4);
            break;
        }
        case Part::House: house(b, p, r, detail); break;
        case Part::Stall: stall(b, p, r, detail); break;
        case Part::Boat: boat(b, p, detail); break;
        case Part::Dock: {
            b.pen = kPlank;
            const int planks = detail ? 1 : int(sx / 1.0);
            for (int i = 0; i < planks; ++i) { b.pen = shade(kPlank, r.range(0.85, 1.05)); b.block({(i + 0.5) / planks * sx - sx / 2, r.range(-0.05, 0.05), -0.02}, sx / planks - (detail ? 0 : 0.05), sy, 0.14); }
            b.pen = kOld;
            for (double x = -sx / 2 + 1; x < sx / 2; x += detail ? 9 : 4.5) for (int s = -1; s <= 1; s += 2) b.tube({{x, s * sy * 0.5, -5.2}, {x, s * sy * 0.5, 0.9}}, {0.17, 0.13}, 5, 0, 0, true);
            break;
        }
        case Part::Lamp: lamp(b, p, detail); break;
        case Part::Fence: b.pen = kWood; b.block({0, 0, 0}, 0.12, 0.12, sz); for (double z : {0.45, 0.8}) b.block({0, 0, z * sz}, sx, 0.07, 0.1); break;
        case Part::Tent: {
            const Ink cloth = ink(kCloth[(p.variant >> 1) % 5], Mat::Cloth);
            const int n = detail ? 3 : 7;
            for (int s = -1; s <= 1; s += 2) for (int i = 0; i < n; ++i) {
                auto at = [&](double u, double v) { const double sag = 0.22 * dsin(kPi * v) * (1 - v); return V3{(u - 0.5) * sx, s * mix(sy / 2, 0.02, dpow(v, 0.85)), sz * v - sag}; };
                for (int j = 0; j < 3; ++j) {
                    b.pen = shade(cloth, (i + j) & 1 ? 0.96 : 1.04);
                    const V3 a = at(double(i) / n, j / 3.0), c = at(double(i + 1) / n, j / 3.0), d = at(double(i + 1) / n, (j + 1) / 3.0), e = at(double(i) / n, (j + 1) / 3.0);
                    b.quad(a, c, d, e); b.quad(e, d, c, a);
                }
            }
            b.pen = shade(cloth, 0.8);
            { const V3 q[3] = {{-sx * 0.49, sy * 0.48, 0}, {-sx * 0.49, -sy * 0.48, 0}, {-sx * 0.49, 0, sz * 0.97}}; b.face(q, 3); const V3 g[3] = {q[2], q[1], q[0]}; b.face(g, 3); }
            b.pen = kWood; b.tube({{-sx * 0.56, 0, sz * 1.04}, {sx * 0.56, 0, sz * 1.04}}, {0.05, 0.05}, 5);
            for (int s = -1; s <= 1; s += 2) b.tube({{sx * 0.5, s * sy * 0.54, 0}, {sx * 0.5, -s * 0.16, sz * 1.18}}, {0.05, 0.04}, 5);
            break;
        }
        case Part::Mast: {
            b.pen = kWood; b.tube({{0, 0, 0}, {0.1, 0, sz * 0.5}, {0, 0, sz}}, {sx * 0.5, sx * 0.36, sx * 0.16}, detail ? 5 : 8, 0, 0, true);
            if (detail) break;
            b.pen = kCopper; for (double q : {0.02, 0.3, 0.62}) b.lathe({0.08 * dsin(kPi * q), 0, sz * q}, {{sx * 0.36, 0}, {sx * 0.55, 0.04}, {sx * 0.53, 0.3}, {sx * 0.3, 0.34}}, 8);
            b.pen = kWood; b.tube({{0, -2.6, sz * 0.8}, {0, 0, sz * 0.83}, {0, 2.6, sz * 0.8}}, {0.06, 0.12, 0.06}, 5);
            b.pen = ink(kCloth[int(r.below(3))], Mat::Cloth);
            for (int i = 0; i < 4; ++i) { const double y0 = 0.4 + 0.5 * i, y1 = y0 + 0.5, z = sz * 0.8, d0 = 3.2 - 0.35 * i; const V3 a{0.05 * i, y0, z}, c{0.05 * i, y1, z - 0.02}, e{0.05 * i + 0.15, y1, z - d0 + 0.35}, f{0.05 * i + 0.1, y0, z - d0}; b.quad(a, c, e, f); b.quad(f, e, c, a); }
            break;
        }
        case Part::Well: {
            const double k = sx / 2;
            b.pen = kIvory; b.lathe({0, 0, -0.2}, {{k * 1.05, 0}, {k, sz * 0.9}, {k * 0.92, sz + 0.2}, {k * 0.72, sz + 0.2}, {k * 0.7, 0.4}}, detail ? 8 : 14);
            b.pen = kWater; b.lathe({0, 0, 0.35}, {{k * 0.72, 0}, {0.001, 0}}, 12);
            b.pen = kWood; for (int s = -1; s <= 1; s += 2) b.tube({{s * k * 0.86, 0, 0.6}, {s * k * 0.8, 0, 2.5}, {0, 0, 3.4}}, {0.1, 0.08, 0.06}, 5);
            b.pen = ink(kRoof[1], Mat::Tile); b.lathe({0, 0, 2.7}, {{k * 1.15, 0}, {k * 0.7, 0.55}, {0.01, 1.05}}, detail ? 6 : 10);
            break;
        }
        case Part::Crate: {
            const int v = p.variant >> 1;
            if (v == 1) { b.pen = kWood; b.lathe({0, 0, 0}, {{sx * 0.38, 0}, {sx * 0.5, sz * 0.5}, {sx * 0.38, sz}, {0.001, sz}}, 9); b.pen = kCopper; for (double q : {0.2, 0.72}) b.lathe({0, 0, sz * q}, {{sx * 0.44, 0}, {sx * 0.49, 0.02}, {sx * 0.48, 0.08}, {sx * 0.42, 0.1}}, 9); }
            else if (v == 2) { b.pen = ink(0xb08d57, Mat::Cloth); b.blob({0, 0, sz * 0.42}, {sz * 0.48, sx * 0.5, sy * 0.46}, {0, 0, 1}, 8, 6, 0.18, uint32_t(r.next())); }
            else { b.pen = kPlank; b.block({0, 0, 0}, sx, sy, sz, 0, 1, 0.03); b.pen = kOld; b.block({0, 0, sz * 0.42}, sx + 0.04, sy + 0.04, 0.09); }
            break;
        }
        case Part::Bench: b.pen = kIvory; b.block({0, 0, sz * 0.7}, sx, sy, sz * 0.3, 0, 1, 0.04); for (int s = -1; s <= 1; s += 2) b.block({s * sx * 0.36, 0, 0}, 0.3, sy * 0.8, sz * 0.72); break;
        case Part::Anchor: {
            // L'Ancre qui dépasse de la place : verge, organeau, deux bras.
            b.pen = kIron;
            b.tube({{0, 0, 0}, {0.3, 0, sz * 0.55}, {0.2, 0, sz * 0.86}}, {0.62, 0.5, 0.42}, 8, 0, 0, true);
            std::vector<V3> ring;
            std::vector<double> rr;
            for (int i = 0; i <= 12; ++i) { double sn, cs; sincos(kTau * i / 12, sn, cs); ring.push_back({0.2, 0.95 * sn, sz * 0.94 + 0.95 * cs}); rr.push_back(0.17); }
            b.tube(ring, rr, 6);
            b.pen = kRaw; b.tube({{0.25, -sy * 0.42, sz * 0.72}, {0.25, sy * 0.42, sz * 0.74}}, {0.26, 0.26}, 6, 0, 0, true);
            b.pen = kIron; for (int s = -1; s <= 1; s += 2) b.tube({{0, 0, 0.7}, {0, s * sy * 0.3, 0.9}, {0, s * sy * 0.52, 2.6}, {0, s * sy * 0.5, 3.7}}, {0.5, 0.46, 0.36, 0.05}, 7);
            break;
        }
        case Part::Sign: b.pen = kWood; b.tube({{0, 0, -0.2}, {0, 0, sz}}, {0.09, 0.07}, 5); b.pen = kPlank; for (int i = 0; i < 2; ++i) b.block({0.36 * (i ? -1 : 1), 0, sz * (0.86 - 0.2 * i)}, 1, 0.07, 0.24, 0, 1, 0.02); break;
        case Part::Walkway: {
            b.pen = kPlank; b.block({0, 0, 0}, sx, sy, sz);
            b.pen = kWood; for (int s = -1; s <= 1; s += 2) { b.tube({{0, s * sy * 0.46, -4.4}, {0, s * sy * 0.46, 1.1}}, {0.16, 0.1}, 5); b.block({0, s * sy * 0.46, 1.0}, sx, 0.08, 0.1); }
            break;
        }
        default: city_piece(b, p, r, detail); break;  // la ville haute a son propre fichier
    }
}

Mesh pieces_mesh(const std::vector<Piece>& pieces, V3 origin, int detail) {
    Mesh m;
    Builder b(m);
    for (auto& p : pieces) build_piece(b, p, origin, detail);
    return m;
}

Mesh crossing_mesh(const Crossing& c, V3 origin, int detail) {
    Mesh m;
    Builder b(m);
    const V3 a = c.a - origin, e = c.b - origin, d = e - a;
    const double l = dmax(0.5, hypot2(d.x, d.y)), w = c.width;
    b.place(a, datan2(d.y, d.x));
    if (c.stone) { stone_span(b, c, {l, 0, d.z}, detail); return m; }
    auto deck = [&](double x) { return d.z * x / l; };
    const int planks = detail ? std::max(1, int(l / 8)) : std::max(2, int(l / 0.8));
    Rng r(key(91, uint64_t(planks), int64_t(c.a.x * 4), int64_t(c.a.y * 4)));
    const double over = 0.6;
    for (int i = 0; i < planks; ++i) {
        const double x0 = mix(-over, l + over, double(i) / planks), x1 = mix(-over, l + over, double(i + 1) / planks) - (detail ? 0 : 0.06), y = r.range(-0.06, 0.06);
        b.pen = shade(kPlank, r.range(0.82, 1.06));
        const V3 p0{x0, y - w / 2, deck(x0)}, p1{x1, y - w / 2, deck(x1)}, p2{x1, y + w / 2, deck(x1)}, p3{x0, y + w / 2, deck(x0)}, t{0, 0, -0.14};
        b.quad(p0, p1, p2, p3); b.quad(p3 + t, p2 + t, p1 + t, p0 + t); b.quad(p0 + t, p1 + t, p1, p0); b.quad(p2 + t, p3 + t, p3, p2);
        if (!detail) { b.quad(p1 + t, p2 + t, p2, p1); b.quad(p3 + t, p0 + t, p0, p3); }
    }
    // Longerons, puis garde-corps en côtes et cordage.
    b.pen = kOld;
    for (int s = -1; s <= 1; s += 2) b.tube({{0, s * w * 0.4, -0.3}, {l, s * w * 0.4, d.z - 0.3}}, {0.16, 0.16}, 4);
    for (auto& rail : c.rails) {
        const int s = rail.side, posts = std::max(1, int((rail.to - rail.from) / (detail ? 9 : 3.4)));
        std::vector<V3> rope;
        std::vector<double> rr;
        for (int i = 0; i <= posts; ++i) {
            const double x = mix(rail.from, rail.to, double(i) / posts), y = s * (w / 2 + 0.05);
            b.pen = kPearl;
            b.tube({{x, y, deck(x) - 0.4}, {x, y + s * 0.12, deck(x) + 0.6}, {x, y + s * 0.02, deck(x) + 1.15}}, {0.1, 0.08, 0.05}, detail ? 3 : 5);
            rope.push_back({x, y + s * 0.04, deck(x) + 1.08}); rr.push_back(0.035);
            if (!detail && i < posts) { const double xm = mix(rail.from, rail.to, (i + 0.5) / posts); rope.push_back({xm, y + s * 0.04, deck(xm) + 0.92}); rr.push_back(0.035); }
        }
        b.pen = ink(0xa58a5c, Mat::Cloth);
        b.tube(rope, rr, 3);
    }
    // Un pont de seuil se traverse dans une cage de côtes : on sait qu'on quitte le pays sûr.
    if (l > 36) {
        const int hoops = std::max(3, int(l / 7.5 + 0.5));
        for (int i = 0; i <= hoops; ++i) {
            const double x = l * i / hoops, z = deck(x), tall = 5.4 + 1.5 * dsin(kPi * i / hoops), lean = 0.35 * dsin(i * 2.3);
            for (int s = -1; s <= 1; s += 2) {
                b.pen = shade(kPearl, 0.92 + 0.12 * unit(key(97, uint64_t(i), s)));
                const bool broken = !detail && i > 0 && i < hoops && unit(key(98, uint64_t(i), s)) < 0.22;  // quelques côtes ont cédé
                std::vector<V3> rib{{x, s * (w / 2 + 0.2), z - 2.4}, {x + 0.2 * lean, s * (w / 2 + 1.1), z + 0.6}, {x + 0.6 * lean, s * (w / 2 + 0.9), z + 0.62 * tall}};
                std::vector<double> rr{0.34, 0.30, 0.20};
                if (!broken) { rib.push_back({x + lean, s * w * 0.20, z + tall}); rr.push_back(0.07); }
                b.tube(rib, rr, detail ? 4 : 7, 0, 0, broken);
            }
            if (!detail && i % 2 == 1) { b.pen = ink(0xff6a4a, Mat::Amber, 235); b.blob({x + lean, 0, z + tall - 0.55}, {0.26, 0.17, 0.17}, {0, 0, 1}, 7, 5); b.pen = kOld; b.tube({{x + lean, -w * 0.2, z + tall - 0.05}, {x + lean, 0, z + tall - 0.3}, {x + lean, w * 0.2, z + tall - 0.05}}, {0.03, 0.03, 0.03}, 3); }
        }
        b.pen = kOld;  // arêtes de flanc : elles relient les côtes et portent le tablier
        for (int s = -1; s <= 1; s += 2) b.tube({{0, s * (w / 2 + 1.05), deck(0) + 0.5}, {l, s * (w / 2 + 1.05), deck(l) + 0.5}}, {0.09, 0.09}, 4);
    }
    return m;
}

// Une grande plaque de mue, tombée et fendue en deux. Chaque moitié s'est dressée en arche ; le mot est gravé dessous.
Mesh arch_mesh(bool second, int detail) {
    Mesh m;
    Builder b(m);
    const int n = detail ? 8 : 22, w = detail ? 2 : 6;
    const double side = second ? -1 : 1, half = 3.9, rise = 6.4;
    auto at = [&](double u, double v, double lift) {
        // u : d'un pied à l'autre ; v : en travers du passage. Un bord est lisse, l'autre porte la cassure.
        const double a = kPi * u, thick = 0.55 * (0.7 + 0.5 * dsin(a)) * lift;
        const double broken = 0.5 * noise(u * 5.2, 3.1, 77) + 0.22 * noise(u * 13, 8.7, 78);  // même cassure sur les deux moitiés
        const double x = side * mix(-1.5, 1.05 + broken, v) * (0.85 + 0.35 * dsin(a));
        const double plate = 0.14 * dabs(dsin(u * 9.4 + 0.4 * v)) * lift;
        const double r = half + thick + plate;
        return V3{x, -r * dcos(a), (rise / half) * r * dsin(a) - 0.5 + 0.5 * v * dsin(a)};
    };
    auto sheet = [&](double lift, bool outside) {
        for (int i = 0; i < n; ++i) for (int j = 0; j < w; ++j) {
            const double u0 = double(i) / n, u1 = double(i + 1) / n, v0 = double(j) / w, v1 = double(j + 1) / w;
            const V3 a = at(u0, v0, lift), c = at(u1, v0, lift), d = at(u1, v1, lift), e = at(u0, v1, lift);
            b.pen = shade(outside ? kShell : kPearl, 0.92 + 0.16 * unit(key(5, uint64_t(i), j, outside)));
            if ((side > 0) == outside) b.quad(e, d, c, a); else b.quad(a, c, d, e);
        }
    };
    sheet(1, true); sheet(0, false);
    for (int i = 0; i < n; ++i) for (int v = 0; v <= 1; ++v) {
        const double u0 = double(i) / n, u1 = double(i + 1) / n;
        const V3 a = at(u0, v, 0), c = at(u1, v, 0), d = at(u1, v, 1), e = at(u0, v, 1);
        b.pen = v ? shade(kPearl, 1.12) : kShell;
        if ((v == 1) == (side > 0)) b.quad(e, d, c, a); else b.quad(a, c, d, e);
    }
    if (!detail) {
        // Cercle de cuivre à chaque pied, et l'inscription : sept lettres, sous la clef.
        b.pen = kCopper;
        for (int s = -1; s <= 1; s += 2) b.lathe({0, s * (half + 0.25), -0.3}, {{1.25, 0}, {1.35, 0.1}, {1.3, 0.75}, {1.05, 0.85}}, 12);
        for (int i = 0; i < 7; ++i) {
            const double u = 0.38 + 0.04 * i;
            const V3 p = at(u, 0.42, 0), q = at(u + 0.024, 0.42, 0), dir = norm3(q - p), down{0, 0.0, -0.02}, x{side * (0.10 + 0.05 * double((i * 5) % 3)), 0, 0};
            b.pen = ink(0xffc879, Mat::Amber, 210);
            const V3 e = dir * 0.16;
            if (side > 0) b.quad(p + down - x, p + down + x, p + e + down + x, p + e + down - x); else b.quad(p + e + down - x, p + e + down + x, p + down + x, p + down - x);
            const V3 k0 = p + e + down - x, k1 = p + e + down + x, k2 = p + down + x, k3 = p + down - x;
            b.quad(k0, k1, k2, k3);
        }
    }
    return m;
}

// Seuil d'une zone entre joueurs : deux grandes côtes sombres, une corde, des bannières rouges. On sait ce qu'on franchit.
Mesh gate_mesh(bool ford, int detail) {
    Mesh m;
    Builder b(m);
    const double half = ford ? 5.2 : 3.6;
    for (int s = -1; s <= 1; s += 2) {
        b.pen = ink(0x3c3440, Mat::Shell);
        b.tube({{0, s * half, -1.2}, {0, s * (half + 0.9), 3}, {0, s * (half + 0.3), 6}, {0, s * (half - 1.7), 8}}, {0.55, 0.45, 0.3, 0.06}, detail ? 5 : 8);
        if (detail) continue;
        b.pen = kRaw; b.lathe({0, s * (half + 0.45), 1.2}, {{0.4, 0}, {0.62, 0.05}, {0.6, 0.4}, {0.4, 0.45}}, 8);
        for (int i = 0; i < 5; ++i) {
            const double z0 = 5.2 - 0.62 * i, z1 = z0 - 0.62, w0 = 0.62 - 0.05 * i, w1 = w0 - 0.05, y = s * (half + 0.5 - 0.02 * i), sway0 = 0.12 * dsin(i * 0.9), sway1 = 0.12 * dsin((i + 1) * 0.9);
            b.pen = ink((i & 1) ? 0x8c2f35 : 0xa53d3a, Mat::Cloth);
            const V3 a{0.36 + sway0, y - w0, z0}, c{0.36 + sway0, y + w0, z0}, d{0.36 + sway1, y + w1, z1}, e{0.36 + sway1, y - w1, z1};
            b.quad(a, c, d, e); b.quad(e, d, c, a);
        }
        b.pen = ink(0xff6a4a, Mat::Amber, 235); b.blob({0, s * (half - 1.7), 7.6}, {0.3, 0.2, 0.2}, {0, 0, 1}, 7, 5);
    }
    if (!detail) { b.pen = ink(0x5c4038, Mat::Cloth); b.tube({{0, -half - 0.2, 5.6}, {0, -half * 0.4, 5.0}, {0, half * 0.4, 5.0}, {0, half + 0.2, 5.6}}, {0.05, 0.05, 0.05, 0.05}, 4); }
    return m;
}

Mesh door_mesh(const std::string& theme, int detail) {
    Mesh m;
    Builder b(m);
    const bool drowned = theme == "halmyre" || theme == "sluices" || theme == "underways";
    b.pen = ink(0x15121a, Mat::Iron);
    b.block({1.2, 0, -0.4}, 1.2, 3, 3.6, 0, 0.8, 0.3);  // l'obscurité du passage
    b.pen = kIvory;
    for (int s = -1; s <= 1; s += 2) {
        b.tube({{0.9, s * 2.5, -0.6}, {0.6, s * 2.7, 2.2}, {0.6, s * 1.9, 4.2}, {0.7, 0, 5.2}}, {0.75, 0.62, 0.5, 0.42}, detail ? 5 : 8);
        b.pen = shade(kIvory, 0.94); b.block({2.6, s * 3.4, -0.6}, 4, 1.8, 3.6, 0, 0.82, 0.2); b.pen = kIvory;
    }
    b.pen = kJoint; b.blob({2.6, 0, 3.4}, {3.2, 3.6, 2.1}, {1, 0, 0}, detail ? 7 : 12, detail ? 4 : 8, 0.22, 19);
    if (detail) return m;
    b.pen = kPave; for (int i = 0; i < 4; ++i) b.block({-0.6 - 0.9 * i, 0, -0.35 - 0.02 * i}, 0.86, 4 + 0.5 * i, 0.42, 0, 1, 0.05);
    b.pen = drowned ? kCopper : kRaw; b.tube({{0.35, -1.5, 0}, {0.3, -1.45, 2.6}, {0.3, 0, 3.7}, {0.3, 1.45, 2.6}, {0.35, 1.5, 0}}, {0.14, 0.13, 0.13, 0.13, 0.14}, 6);
    for (int s = -1; s <= 1; s += 2) { b.pen = kSap; b.blob({-0.2, s * 2.9, 2.9}, {0.32, 0.18, 0.18}, {0, 0, 1}, 7, 5); }
    return m;
}

Mesh fence_mesh(const Plot& p, int detail) {
    Mesh m;
    Builder b(m);
    const double hx = p.w / 2, hy = p.d / 2, open = 2.2;
    const V2 corner[4] = {{-hx, -hy}, {hx, -hy}, {hx, hy}, {-hx, hy}};
    auto run = [&](V2 a, V2 e) {
        const double l = dist(a, e);
        const int n = std::max(1, int(l / (detail ? 9 : 3) + 0.5));
        const double turn = datan2(e.y - a.y, e.x - a.x);
        for (int i = 0; i <= n; ++i) { const V2 q = a + (e - a) * (double(i) / n); b.pen = kWood; b.tube({{q.x, q.y, -0.4}, {q.x, q.y, 1.25}}, {0.09, 0.06}, detail ? 3 : 5, 0, 0, true); }
        b.pen = kPlank;
        const V2 c = (a + e) * 0.5;
        for (double z : {0.45, 0.95}) b.block({c.x, c.y, z}, l, 0.06, 0.12, turn);
    };
    for (int i = 0; i < 4; ++i) {
        const V2 a = corner[i], e = corner[(i + 1) & 3];
        if (i == 2) { run(a, {open, hy}); run({-open, hy}, e); } else run(a, e);
    }
    b.pen = kPearl;
    for (int s = -1; s <= 1; s += 2) b.tube({{s * open, hy, -0.4}, {s * (open + 0.3), hy, 1.8}, {s * open * 0.9, hy, 3.1}, {0, hy, 3.7}}, {0.2, 0.16, 0.13, 0.1}, detail ? 4 : 7);
    b.pen = ink(kCloth[p.type.find("guild") != std::string::npos ? 1 : (p.type.find("pen") != std::string::npos ? 2 : 0)], Mat::Cloth);
    b.quad({-0.7, hy + 0.05, 3.3}, {0.7, hy + 0.05, 3.3}, {0.55, hy + 0.05, 2.3}, {-0.55, hy + 0.05, 2.3});
    b.quad({-0.55, hy + 0.05, 2.3}, {0.55, hy + 0.05, 2.3}, {0.7, hy + 0.05, 3.3}, {-0.7, hy + 0.05, 3.3});
    return m;
}

Mesh find_mesh(const std::string& tier) {
    Mesh m;
    Builder b(m);
    const bool rare = tier != "cache";
    b.pen = kPearl; b.blob({0, 0, 0.12}, {0.5, 0.5, 0.2}, {0, 0, 1}, 8, 5, 0.3, 7);
    b.pen = rare ? ink(0xc9a6ff, Mat::Amber, 255) : kSap;
    for (int i = 0; i < 3; ++i) { double sn, cs; sincos(kTau * i / 3, sn, cs); b.tube({{0.12 * cs, 0.12 * sn, 0.15}, {0.2 * cs, 0.2 * sn, 0.55 + 0.12 * i}, {0.12 * cs, 0.12 * sn, 0.85 + 0.12 * i}}, {0.11, 0.09, 0.01}, 5); }
    return m;
}

Mesh node_mesh(const std::string& kind, int variant) {
    Mesh m;
    Builder b(m);
    Rng r(key(17, uint64_t(variant)));
    if (kind == "rock" || kind == "crystal" || kind == "plate") {
        b.pen = ink(0x8d8478, Mat::Stone); b.blob({0, 0, 0.3}, {0.8, 0.7, 0.55}, {1, 0, 0.2}, 8, 6, 0.5, uint32_t(variant + 3));
        b.pen = ink(0xe7a24a, Mat::Amber, 90); for (int i = 0; i < 4; ++i) { const double a = r.u() * kTau; b.tube({{0.35 * dcos(a), 0.35 * dsin(a), 0.45}, {0.6 * dcos(a), 0.6 * dsin(a), 0.95 + 0.2 * r.u()}}, {0.13, 0.02}, 5); }
    } else if (kind == "plant" || kind == "water") {
        for (int i = 0; i < 7; ++i) { const double a = i * 0.9, l = r.range(0.5, 0.9); b.pen = ink(0x7fa45c, Mat::Leaf); b.tube({{0, 0, 0}, {0.25 * l * dcos(a), 0.25 * l * dsin(a), l * 0.7}, {0.55 * l * dcos(a), 0.55 * l * dsin(a), l}}, {0.05, 0.04, 0.01}, 4, 0, 0.6); }
        b.pen = ink(0xf2c46a, Mat::Amber, 120); b.blob({0, 0, 0.85}, {0.13, 0.13, 0.13}, {0, 0, 1}, 6, 4);
    } else {
        b.pen = ink(0xa88a5e, Mat::Shell); b.lathe({0, 0, 0}, {{0.42, 0}, {0.5, 0.25}, {0.3, 0.6}, {0.18, 0.62}, {0.2, 0.3}}, 9);
        b.pen = ink(0xe8c98a, Mat::Amber, 80); b.blob({0, 0, 0.45}, {0.2, 0.2, 0.2}, {0, 0, 1}, 7, 5);
    }
    return m;
}

// ---------------------------------------------------------------------------------------------- donjons

V3 dungeon_origin(const Dungeon& d) {
    const Room& r = d.rooms[size_t(d.start)];
    return {(r.x + r.w * 0.5) * kDungeonCell, (r.y + r.h * 0.5) * kDungeonCell, r.z};
}

Mesh dungeon_mesh(const Dungeon& d, int detail) {
    Mesh m;
    Builder b(m);
    const V3 o = dungeon_origin(d);
    const double q = kDungeonCell;
    auto at = [&](int x, int y) { return x < 0 || y < 0 || x >= d.width || y >= d.height ? -1 : int(d.cells[size_t(y) * size_t(d.width) + size_t(x)]); };
    // Hauteur du sol d'une case : celle de la pièce, ou une rampe le long du couloir.
    auto level = [&](int x, int y) {
        const int id = at(x, y);
        if (id < 0) return 0.0;
        if (id < 1000) return d.rooms[size_t(id)].z;
        const Link& l = d.links[size_t(id - 1000)];
        for (size_t i = 0; i < l.path.size(); ++i) if (l.path[i].x == x && l.path[i].y == y)
            return mix(d.rooms[size_t(l.a)].z, d.rooms[size_t(l.b)].z, (i + 1.0) / (l.path.size() + 1.0));
        return 0.0;
    };
    auto linked = [&](int a, int c, int x, int y, int nx, int ny) {
        // Deux cases communiquent si elles sont du même espace, ou si un couloir commence ou finit là.
        if (a == c) return true;
        if (a >= 1000 && c >= 1000) return false;
        const int room = a < 1000 ? a : c, hall = a < 1000 ? c : a;
        if (hall < 1000) return false;
        const Link& l = d.links[size_t(hall - 1000)];
        if (l.path.empty()) return false;
        const Cell e = a >= 1000 ? Cell{x, y} : Cell{nx, ny};
        return (l.a == room && l.path.front().x == e.x && l.path.front().y == e.y) || (l.b == room && l.path.back().x == e.x && l.path.back().y == e.y);
    };
    const bool wet = d.theme == "halmyre" || d.theme == "sluices" || d.theme == "underways";
    const Ink stone = wet ? ink(0x8fa09a, Mat::Stone) : ink(0xc9bda4, Mat::Stone), floor = shade(stone, 0.86);
    for (int y = 0; y < d.height; ++y) for (int x = 0; x < d.width; ++x) {
        const int id = at(x, y);
        if (id < 0) continue;
        const double z = level(x, y) - o.z, cx = (x + 0.5) * q - o.x, cy = (y + 0.5) * q - o.y;
        const bool hall = id >= 1000;
        const double tall = hall ? 4.2 : (d.rooms[size_t(id)].kind == RoomKind::Boss ? 11 : d.rooms[size_t(id)].encounter >= 0 ? 8 : 5.6);
        Rng r(key(d.seed, 881, x, y));
        b.place({cx, cy, z}, 0);
        b.pen = shade(floor, r.range(0.92, 1.05));
        // Le sol d'un couloir rejoint celui de ses voisins, sans marche plus haute qu'un pas.
        double corner[4];
        for (int k = 0; k < 4; ++k) {
            const int sx = (k == 1 || k == 2) ? 1 : -1, sy = k > 1 ? 1 : -1;
            double sum = 0;
            int n = 0;
            for (int c = 0; c < 2; ++c) {
                const int nx = c ? x : x + sx, ny = c ? y + sy : y, nid = at(nx, ny);
                if (hall && nid >= 0 && linked(id, nid, x, y, nx, ny)) { sum += (level(nx, ny) - o.z - z) * 0.5; ++n; }
            }
            corner[k] = n ? sum / n : 0;
        }
        const double e = q / 2;
        b.quad({-e, -e, corner[0]}, {e, -e, corner[1]}, {e, e, corner[2]}, {-e, e, corner[3]});
        for (int k = 0; k < 4; ++k) {
            const int nx = x + kDx[k * 2], ny = y + kDy[k * 2], nid = at(nx, ny);
            if (nid >= 0 && linked(id, nid, x, y, nx, ny)) {
                // Passage entre pièce et couloir : un chambranle en côtes.
                if (nid != id && !hall && !detail) {
                    b.place({cx, cy, z}, k * kPi / 2);
                    b.pen = kCopper;
                    b.tube({{e, -1.75, 0}, {e, -1.7, 2.6}, {e, 0, 3.7}, {e, 1.7, 2.6}, {e, 1.75, 0}}, {0.2, 0.18, 0.16, 0.18, 0.2}, 6);
                    b.pen = shade(stone, 0.98); b.block({e, 0, 3.7}, 0.5, q, dmax(0.2, tall - 3.7));
                }
                continue;
            }
            b.place({cx, cy, z}, k * kPi / 2);
            b.pen = shade(stone, r.range(0.9, 1.04));
            b.quad({e - 0.05, -e, -0.8}, {e - 0.05, -e, tall}, {e - 0.05, e, tall}, {e - 0.05, e, -0.8});
            if (detail) continue;
            b.pen = shade(stone, 0.82); b.block({e - 0.14, 0, -0.3}, 0.3, q, 0.9, 0, 1, 0.06);
            if (((x + y) & 1) == 0) { b.pen = kIvory; b.tube({{e - 0.25, -e, -0.2}, {e - 0.3, -e, tall * 0.55}, {e - 1.0, -e, tall * 0.95}}, {0.34, 0.26, 0.16}, 6); }
            if (!hall && ((x * 3 + y * 5) % 4) == 0) { b.pen = kSap; b.blob({e - 0.4, 0, 2.5}, {0.26, 0.15, 0.15}, {0, 0, 1}, 6, 4); }
        }
    }
    if (detail) return m;
    for (size_t i = 0; i < d.rooms.size(); ++i) {
        const Room& r = d.rooms[i];
        const V3 c{(r.x + r.w * 0.5) * q - o.x, (r.y + r.h * 0.5) * q - o.y, r.z - o.z};
        b.place(c, 0);
        Piece p;
        p.x = float(c.x); p.y = float(c.y); p.z = float(c.z);
        auto put = [&](Part k, double dx, double dy, double sx, double sy, double sz, int v = 0) { p.kind = uint8_t(k); p.variant = uint8_t(v); p.x = float(c.x + dx); p.y = float(c.y + dy); p.sx = float(sx); p.sy = float(sy); p.sz = float(sz); build_piece(b, p, {0, 0, 0}, 0); };
        switch (r.kind) {
            case RoomKind::Key: put(Part::Altar, 0, 0, 0.9, 2, 1.2); b.place(c, 0); b.pen = ink(0xffd37a, Mat::Amber, 255); b.tube({{0, 0, 2.1}, {0, 0, 2.7}}, {0.07, 0.07}, 5); b.blob({0, 0, 2.8}, {0.2, 0.2, 0.07}, {1, 0, 0}, 7, 5); break;
            case RoomKind::Lever: b.pen = kRaw; b.lathe({0, 0, 0}, {{0.7, 0}, {0.5, 0.4}, {0.2, 0.6}}, 9); b.tube({{0, 0, 0.5}, {0.5, 0, 1.6}}, {0.09, 0.07}, 6, 0, 0, true); break;
            case RoomKind::Cache: put(Part::Cache, 0, 0, 1.3, 0.9, 0.95); break;
            case RoomKind::Lore: put(Part::Shelf, -1.6, -1.2, 2.4, 0.6, 2.4); put(Part::Altar, 1.2, 0.6, 0.8, 1.8, 1.1); break;
            case RoomKind::Secret: put(Part::Cache, 0, 0, 1, 0.8, 0.8); break;
            case RoomKind::Hub: put(Part::Basin, 0, 0, 4, 4, 0.8, 1); break;
            case RoomKind::Entrance: put(Part::Brazier, 1.6, 1.6, 1, 1, 1); break;
            case RoomKind::Boss: case RoomKind::Arena: {
                const int n = r.kind == RoomKind::Boss ? 10 : 7;
                const double rad = 0.40 * dmin(r.w, r.h) * q;
                for (int k = 0; k < n; ++k) { const V2 g = polar(k * kTau / n + 0.3, rad); put(Part::Pier, g.x, g.y, 1.2, 1.2, r.kind == RoomKind::Boss ? 9 : 6, (k * 7 + int(i)) % 5 == 0); }
                break;
            }
            default: break;
        }
        if (r.checkpoint) put(Part::Brazier, -1.4, 1.2, 1.2, 1.2, 1.1, 1);
        if (r.tide_switch) put(Part::Basin, 1.3, -1.3, 1.8, 1.8, 0.8, 1);
    }
    return m;
}

}  // namespace aelyra::world
