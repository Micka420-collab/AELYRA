#include "flora.h"

#include "fields.h"

#include <algorithm>

namespace aelyra::world {
namespace {

V3 add(V3 a, V3 b) { return a + b; }
V3 mul(V3 a, double k) { return a * k; }
// Direction à `angle` de `dir`, tournée de `around` autour de lui.
V3 splay(V3 dir, double angle, double around) {
    V3 u, v;
    frame3(dir, u, v);
    double sa, ca, sr, cr;
    sincos(angle, sa, ca);
    sincos(around, sr, cr);
    return norm3(add(mul(dir, ca), mul(add(mul(u, cr), mul(v, sr)), sa)));
}

struct Bud { V3 p, dir; double sway; };

double crown_length(const std::string& crown, double t) {  // t : 0 au bas de la couronne, 1 à la cime
    if (crown == "umbrella") return 0.55 + 0.6 * t;
    if (crown == "fan") return 0.72 + 0.35 * t;
    if (crown == "column") return 0.9 - 0.45 * t;
    if (crown == "flag") return 1.05 - 0.6 * t;
    if (crown == "weep") return 0.8 + 0.3 * t;
    if (crown == "candle") return 1 - 0.3 * t;
    if (crown == "arc") return 0.8 + 0.4 * t;
    return 0.55 + 0.75 * dsin(kPi * (0.18 + 0.72 * t));  // dome
}

// Tronc, branches maîtresses et rameaux d'un arbre ordinaire ; chaque rameau laisse ses bourgeons.
void grow(Builder& b, Rng& rng, const TreeShape& t, int lod, std::vector<Bud>& buds) {
    const int trunk_sides = lod == 0 ? 9 : (lod == 1 ? 6 : 4), limb_sides = lod == 0 ? 5 : 3;
    auto wander = [&](V3 dir, double amount) { return norm3(add(dir, {amount * (rng.u() - 0.5), amount * (rng.u() - 0.5), amount * 0.5 * (rng.u() - 0.5)})); };

    // Tronc : il plie, puis revient vers la lumière.
    const int rings = lod == 0 ? 10 : (lod == 1 ? 6 : 4), fine = 10;
    const double wind = rng.u() * kTau, tall = t.height * rng.range(0.9, 1.1);
    std::vector<V3> spine{{0, 0, -0.35}};
    std::vector<double> girth{t.trunk * t.flare};
    V3 dir = norm3({0.12 * t.bend * dcos(wind), 0.12 * t.bend * dsin(wind), 1});
    const double stem = t.crown == "candle" ? 0.8 : (t.crown == "arc" ? 0.16 : (t.crown == "dome" || t.crown == "umbrella" ? 0.78 : 0.92));
    for (int i = 1; i <= fine; ++i) {
        dir = norm3(add(wander(dir, t.bend), {0, 0, 0.35}));
        if (t.crown == "flag") dir = norm3(add(dir, {0.10 * dcos(wind), 0.10 * dsin(wind), 0}));
        spine.push_back(add(spine.back(), mul(dir, tall * stem / fine)));
        const double u = double(i) / fine;
        girth.push_back(t.trunk * mix(1, 0.22, dpow(u, 0.8)) * (i == 1 ? mix(1, t.flare, 0.25) : 1));
    }
    auto on_spine = [&](double u) { const double f = clamp(u, 0, 0.9999) * fine; const int i = int(f); return add(mul(spine[size_t(i)], 1 - (f - i)), mul(spine[size_t(i) + 1], f - i)); };
    auto spine_dir = [&](double u) { return norm3(add(on_spine(u + 0.05), mul(on_spine(u - 0.05), -1))); };
    std::vector<V3> line;
    std::vector<double> radius;
    for (int i = 0; i <= rings; ++i) {
        const double u = double(i) / rings, f = u * fine;
        const int k = std::min(fine - 1, int(f));
        line.push_back(on_spine(u)); radius.push_back(mix(girth[size_t(k)], girth[size_t(k) + 1], f - k));
    }
    b.tube(line, radius, trunk_sides, 0, 0.12);

    // Branches maîtresses puis rameaux, en spirale d'angle d'or.
    const double golden = 2.39996322972865332;
    const double reach0 = tall * t.ratio[0] * 0.62;
    double turn = rng.u() * kTau;
    for (int n = 0; n < t.branches[0]; ++n) {
        const double u = t.branches[0] > 1 ? double(n) / (t.branches[0] - 1) : 1;
        const double at = mix(t.crown_from, 0.98, u);
        turn += golden + 0.35 * (rng.u() - 0.5);
        const double angle = t.angle[0] * kPi / 180 * (t.crown == "umbrella" ? 1.15 - 0.25 * u : (t.crown == "fan" ? 1.05 - 0.55 * u : 1.1 - 0.35 * u));
        V3 d = splay(spine_dir(at), angle, turn);
        if (t.crown == "flag") d = norm3(add(d, {0.55 * dcos(wind), 0.55 * dsin(wind), 0}));
        const double long_ = reach0 * crown_length(t.crown, u) * rng.range(0.85, 1.12);
        V3 p = on_spine(at);
        const double base = dmin(0.62 * mix(t.trunk, t.trunk * 0.3, at), 0.16 * t.trunk + 0.055 * long_);
        std::vector<V3> limb{p};
        std::vector<double> lr{base};
        std::vector<V3> dirs{d};
        const int segs = 5;
        for (int k = 1; k <= segs; ++k) {
            d = wander(d, 0.3 * t.bend + 0.12);
            d = norm3(add(d, {0, 0, -t.droop[0] * (t.crown == "arc" ? 0.55 * k / 2.0 : 0.6)}));
            p = add(p, mul(d, long_ / segs));
            limb.push_back(p); lr.push_back(base * mix(1, 0.2, double(k) / segs)); dirs.push_back(d);
        }
        if (lod < 2) {
            if (lod == 0) b.tube(limb, lr, limb_sides, 0.12, 0.45);
            else b.tube({limb[0], limb[2], limb[5]}, {lr[0], lr[2], lr[5]}, limb_sides, 0.12, 0.45);
        }
        buds.push_back({limb.back(), dirs.back(), 0.6});
        for (int c = 0; c < t.branches[1]; ++c) {
            const double v = 0.3 + 0.68 * (c + 0.5) / t.branches[1], f = v * segs;
            const int k = std::min(segs - 1, int(f));
            V3 q = add(mul(limb[size_t(k)], 1 - (f - k)), mul(limb[size_t(k) + 1], f - k));
            V3 e = splay(dirs[size_t(k)], t.angle[1] * kPi / 180 * rng.range(0.8, 1.2), c * golden + turn);
            const double l2 = long_ * t.ratio[1] * (1.05 - 0.45 * v) * rng.range(0.8, 1.2);
            std::vector<V3> twig{q};
            std::vector<double> tr{base * 0.42 * (1.1 - 0.5 * v)};
            const int steps = t.crown == "weep" ? 5 : 3;
            for (int g = 1; g <= steps; ++g) {
                e = norm3(add(wander(e, 0.3), {0, 0, -t.droop[1] * 0.55}));
                q = add(q, mul(e, l2 / steps));
                twig.push_back(q); tr.push_back(tr[0] * mix(1, 0.25, double(g) / steps));
                if (t.twigs > 0 && (g > 1 || steps < 4)) buds.push_back({q, e, 0.55 + 0.4 * g / steps});
            }
            if (lod == 0) b.tube(twig, tr, 3, 0.45, 0.8);
        }
    }
}

// Un tronc noueux : la section ondule et vrille d'un anneau à l'autre.
void gnarled(Builder& b, const std::vector<V3>& line, const std::vector<double>& radius, int sides, double twist, double depth, uint32_t seed, double sway0, double sway1) {
    const int n = int(line.size());
    std::vector<V3> at;
    std::vector<double> run;
    V3 u{1, 0, 0}, v{0, 1, 0};
    double along = 0;
    for (int i = 0; i < n; ++i) {
        const V3 dir = norm3(line[size_t(std::min(n - 1, i + 1))] - line[size_t(std::max(0, i - 1))]);
        if (i == 0) frame3(dir, u, v);
        else { along += len3(line[size_t(i)] - line[size_t(i) - 1]); u = norm3(u - dir * dot3(u, dir)); v = cross3(dir, u); }
        run.push_back(along);
        for (int q = 0; q < sides; ++q) {
            const double a = kTau * q / sides;
            double sn, cs;
            sincos(a, sn, cs);
            const double ridge = 0.55 * dcos(5 * a + twist * along) + 0.32 * dcos(3 * a - 0.6 * twist * along + 1.3) + 0.7 * fbm(1.7 * cs + 0.35 * along, 1.7 * sn - 0.21 * along, seed, 2);
            const double r = radius[size_t(i)] * (1 + depth * ridge);
            at.push_back(line[size_t(i)] + u * (cs * r) + v * (sn * r));
        }
    }
    auto p = [&](int i, int q) { return at[size_t(std::clamp(i, 0, n - 1)) * size_t(sides) + size_t((q + sides) % sides)]; };
    uint32_t before = 0;
    for (int i = 0; i < n; ++i) {
        const uint32_t ring = uint32_t(b.m.vertices());
        for (int q = 0; q <= sides; ++q) {
            V3 normal = norm3(cross3(p(i, q + 1) - p(i, q - 1), p(i + 1, q) - p(i - 1, q)));
            if (dot3(normal, p(i, q) - line[size_t(i)]) < 0) normal = normal * -1.0;
            b.vertex(p(i, q), normal, 2.0 * q / sides, run[size_t(i)] * 0.5, mix(sway0, sway1, n > 1 ? double(i) / (n - 1) : 0));
        }
        if (i) for (int q = 0; q < sides; ++q) { const uint32_t a = before + uint32_t(q), d = ring + uint32_t(q); b.tri(a, a + 1, d); b.tri(a + 1, d + 1, d); }
        before = ring;
    }
}

std::vector<V3> smooth_line(const std::vector<V3>& c, int cuts) {
    std::vector<V3> out;
    for (size_t i = 0; i + 1 < c.size(); ++i) {
        const V3 a = c[i ? i - 1 : 0], p = c[i], q = c[i + 1], d = c[std::min(c.size() - 1, i + 2)];
        for (int k = 0; k < cuts; ++k) { const double t = double(k) / cuts; out.push_back({catmull(a.x, p.x, q.x, d.x, t), catmull(a.y, p.y, q.y, d.y, t), catmull(a.z, p.z, q.z, d.z, t)}); }
    }
    out.push_back(c.back());
    return out;
}

// Le gardien d'un seuil : un vieux tronc tordu, une maîtresse branche qui part loin vers +x en serpentant, une couronne
// basse au-dessus, et la mousse qui pend (`hooks` : ses points d'attache). Les cotes valent pour 14 m de haut.
void guardian(Builder& b, Rng& rng, const TreeShape& t, int lod, std::vector<Bud>& buds, std::vector<V3>& hooks) {
    const double k = t.height / 14, r0 = t.trunk;
    const int cuts = lod == 0 ? 4 : lod == 1 ? 2 : 1, sides = lod == 0 ? 22 : lod == 1 ? 11 : 6;
    auto wander = [&](V3 dir, double amount) { return norm3(add(dir, {amount * (rng.u() - 0.5), amount * (rng.u() - 0.5), amount * 0.6 * (rng.u() - 0.5)})); };
    auto bent = [&](std::vector<V3> c, double by) { for (size_t i = 1; i + 1 < c.size(); ++i) c[i] = c[i] + V3{by * (rng.u() - 0.5), by * (rng.u() - 0.5), 0.6 * by * (rng.u() - 0.5)}; for (auto& p : c) p = p * k; return c; };
    auto radii = [&](const std::vector<double>& c, size_t n) { std::vector<double> o; for (size_t i = 0; i < n; ++i) { const double f = double(i) / double(n - 1) * double(c.size() - 1); const size_t j = std::min(c.size() - 2, size_t(f)); o.push_back(k * mix(c[j], c[j + 1], f - double(j))); } return o; };
    const uint32_t bark = uint32_t(rng.next());

    const std::vector<V3> trunk = smooth_line(bent({{0.35, 0.1, -1.1}, {0.15, 0.1, 0.5}, {-0.35, 0.15, 2.0}, {-0.75, 0.0, 3.7}, {-0.55, -0.2, 5.4}, {0.15, -0.1, 6.8}, {0.75, 0, 7.7}}, 0.25), cuts);
    gnarled(b, trunk, radii({1.75 * r0, 1.35 * r0, 1.02 * r0, 0.94 * r0, 0.98 * r0, 0.95 * r0, 0.72 * r0}, trunk.size()), sides, 0.55, 0.16, bark, 0, 0);
    // Racines : elles courent sur le sol avant d'y plonger.
    for (int i = 0; i < (lod == 2 ? 3 : 7); ++i) {
        const double a = i * kTau / 7 + rng.range(-0.3, 0.3), far = rng.range(2.4, 4.2);
        const V3 d{dcos(a), dsin(a), 0}, s{-dsin(a), dcos(a), 0};
        const double veer = rng.range(-0.8, 0.8);
        const std::vector<V3> c{V3{0.15, 0.1, 1.3} + d * (0.75 * r0), V3{0.15, 0.1, 0.45} + d * (1.55 * r0), V3{0.15, 0.1, 0.02} + d * (0.6 * far) + s * (0.5 * veer), V3{0.15, 0.1, -0.7} + d * far + s * veer};
        std::vector<V3> l = smooth_line(c, std::max(1, cuts - 1));
        for (auto& p : l) p = p * k;
        gnarled(b, l, radii({0.42 * r0, 0.46 * r0, 0.26 * r0, 0.08 * r0}, l.size()), lod == 0 ? 9 : 5, 1.1, 0.14, bark + uint32_t(i), 0, 0);
    }

    // Une branche : elle serpente, porte des rameaux, et finit en bourgeons.
    auto branch = [&](V3 p, V3 d, double l, double r, double lift, double sway) {
        const int segs = 5;
        std::vector<V3> line{p}, dirs{d};
        std::vector<double> rad{r};
        for (int i = 1; i <= segs; ++i) {
            d = norm3(add(wander(d, 0.75), {0, 0, lift * 0.35}));
            p = add(p, mul(d, l / segs));
            line.push_back(p); dirs.push_back(d); rad.push_back(r * mix(1, 0.24, double(i) / segs));
        }
        if (lod == 0) b.tube(smooth_line(line, 2), [&] { std::vector<double> o; const size_t n = line.size() * 2 - 1; for (size_t i = 0; i < n; ++i) o.push_back(mix(rad[i / 2], rad[std::min(rad.size() - 1, i / 2 + 1)], i & 1 ? 0.5 : 0)); return o; }(), 6, sway * 0.4, sway);
        else if (lod == 1) b.tube({line[0], line[2], line[5]}, {rad[0], rad[2], rad[5]}, 3, sway * 0.4, sway);
        buds.push_back({line.back(), dirs.back(), sway});
        const int twigs = std::max(2, int(l / (0.62 * k)));
        for (int c = 0; c < twigs; ++c) {
            const double u = 0.22 + 0.74 * (c + 0.5) / twigs, f = u * segs;
            const size_t i = std::min(size_t(segs - 1), size_t(f));
            V3 q = add(mul(line[i], 1 - (f - double(i))), mul(line[i + 1], f - double(i)));
            const double open = rng.range(0.6, 1.15), round = c * 2.39996 + 1.256 * rng.u();
            V3 e = splay(dirs[i], open, round);
            const double l2 = l * rng.range(0.28, 0.46) * (1.1 - 0.4 * u);
            std::vector<V3> twig{q};
            for (int g = 1; g <= 3; ++g) { e = norm3(add(wander(e, 0.6), {0, 0, 0.05})); q = add(q, mul(e, l2 / 3)); twig.push_back(q); if (g > 1) buds.push_back({q, e, dmin(1, sway + 0.12 * g)}); }
            if (lod == 0) b.tube(twig, {0.32 * r, 0.24 * r, 0.16 * r, 0.05 * r}, 3, sway * 0.7, sway);
        }
    };

    // La maîtresse branche.
    const V3 fork = trunk.back();
    std::vector<V3> path = bent({{0.55, 0, 7.35}, {2.2, 0.15, 8.55}, {4.2, 0.4, 8.75}, {6.2, 0.05, 8.45}, {8.4, -0.4, 9.0}, {10.6, -0.15, 9.45}, {12.8, 0.3, 9.1}, {15.0, 0.15, 9.45}, {17.0, -0.25, 10.2}}, 0.35);
    const std::vector<V3> arm = smooth_line(path, cuts);
    const std::vector<double> thick = radii({0.72 * r0, 0.54 * r0, 0.44 * r0, 0.40 * r0, 0.35 * r0, 0.28 * r0, 0.21 * r0, 0.14 * r0, 0.05 * r0}, arm.size());
    gnarled(b, arm, thick, lod == 0 ? 14 : lod == 1 ? 7 : 4, 1.3, 0.15, bark + 31, 0, 0.35);
    auto on = [&](double u) { const double f = clamp(u, 0, 0.9999) * double(arm.size() - 1); const size_t i = size_t(f); return add(mul(arm[i], 1 - (f - double(i))), mul(arm[i + 1], f - double(i))); };
    for (int i = 0; i < 17; ++i) {
        const double u = 0.13 + 0.87 * i / 16.0, side = i % 3 == 0 ? 0.2 : (i % 3 == 1 ? 1.0 : -1.0);
        const V3 d = norm3({0.55 + 0.4 * rng.u(), side * rng.range(0.6, 1.1), i % 3 == 0 ? rng.range(0.7, 1.2) : rng.range(-0.15, 0.55)});
        branch(on(u), d, k * rng.range(1.9, 3.6) * (1.05 - 0.45 * u), k * r0 * mix(0.17, 0.05, u), 0.15, 0.25 + 0.4 * u);
    }
    buds.push_back({arm.back(), {1, 0, 0.2}, 0.7});
    // La couronne : quelques branches fortes qui repartent du tronc vers l'arrière et vers le haut.
    for (int i = 0; i < 9; ++i) {
        const double a = 0.9 + i * kTau * 0.618 + rng.range(-0.2, 0.2), up = i < 3 ? 1.5 : rng.range(0.25, 0.8);
        V3 d = norm3({dcos(a) - (i < 6 ? 0.35 : 0), dsin(a), up});
        const V3 p = i % 2 ? trunk[trunk.size() - 1 - size_t(cuts)] : fork;
        const double l = k * rng.range(4.2, 6.2) * (i < 3 ? 1.05 : 0.9);
        // Une charpentière, puis ses branches.
        std::vector<V3> line{p};
        V3 q = p;
        for (int s = 1; s <= 4; ++s) { d = norm3(add(wander(d, 0.7), {0, 0, 0.10})); q = add(q, mul(d, l / 4)); line.push_back(q); }
        const std::vector<V3> curve = smooth_line(line, lod == 0 ? 2 : 1);
        if (lod < 2 || i < 5) gnarled(b, curve, radii({0.46 * r0, 0.34 * r0, 0.22 * r0, 0.10 * r0}, curve.size()), lod == 0 ? 8 : 4, 1.2, 0.12, bark + 60 + uint32_t(i), 0, 0.3);
        for (int c = 0; c < 4; ++c) {
            const double u = 0.45 + 0.55 * c / 3.0, f = u * 4;
            const size_t j = std::min(size_t(3), size_t(f));
            const V3 at = add(mul(line[j], 1 - (f - double(j))), mul(line[j + 1], f - double(j)));
            const double open = rng.range(0.4, 1.0), far = k * rng.range(1.8, 3.0);
            branch(at, splay(d, open, c * 2.4 + i), far, k * r0 * 0.12, 0.2, 0.45);
        }
        if (i % 2) hooks.push_back(line[3]);
    }
    // La mousse s'accroche sous la grande branche, plus dense vers son milieu.
    const int n = lod == 0 ? 34 : lod == 1 ? 16 : 0;
    for (int i = 0; i < n; ++i) { const double u = clamp(0.06 + 0.9 * (i + rng.u()) / n, 0, 0.99); const V3 p = on(u); hooks.push_back({p.x, p.y, p.z - 0.6 * thick[size_t(u * double(thick.size() - 1))]}); }
    for (size_t i = 3; i < buds.size() && lod < 2; i += size_t(lod ? 17 : 9)) hooks.push_back(buds[i].p);
}

// La mousse pendante : des rubans que la matière effiloche en six fibres. uv.x de 2 à 3 : en travers du ruban ;
// uv.y : son numéro (0 à 7) plus la distance au point d'attache, de 0 à 1.
void beard(Builder& b, Rng& rng, V3 at, double length, int ribbons, int cuts, double sway) {
    for (int i = 0; i < ribbons; ++i) {
        const double a = rng.u() * kTau, l = length * rng.range(0.45, 1.0), w = rng.range(0.11, 0.21) * dmin(1.7, 0.6 + 0.45 * length), off = rng.range(0, 0.22), drift = rng.range(-0.10, 0.10) * l, veer = rng.u() * kTau, fold = rng.range(-0.5, 0.5);
        const double id = double(rng.below(8));
        const V3 root{at.x + off * dcos(veer), at.y + off * dsin(veer), at.z};
        uint32_t before = 0;
        for (int c = 0; c <= cuts; ++c) {
            // Le ruban se replie un peu en descendant : vu par la tranche, il garde une épaisseur.
            const double t = double(c) / cuts, half = w * (0.72 + 0.28 * dsin(kPi * dmin(1, 1.3 * t))), turn = a + fold * t;
            double sn, cs;
            sincos(turn, sn, cs);
            const V3 side{cs, sn, 0}, face = norm3({-sn, cs, 0.25}), p = root + V3{dcos(a) * drift * t * t, dsin(a) * drift * t * t, -l * t};
            const double push = dmin(1, sway + 0.5 * t), along = id + 0.01 + 0.98 * t;
            const uint32_t v = b.vertex(p + side * half, face, 2.001, along, push);
            b.vertex(p + side * -half, face, 2.999, along, push);
            if (c) { b.tri(before, before + 1, v); b.tri(before + 1, v + 1, v); }
            before = v;
        }
    }
}

}  // namespace

// ---------------------------------------------------------------------------------------------- données

bool Flora::load(const Json& table, const Recipe& recipe, std::string& error) {
    const Fields book{"flora.json", error};
    if (!book.only(table, {"schema_version", "status", "notes", "seasons", "budgets", "species"}) || !book.list(table, "species", 1, 64)) return false;
    for (auto& s : table["species"].items) {
        PlantSpec p;
        p.id = s["id"].str(); p.name = s["name"].str(); p.bark = s["bark"].str();
        const Fields f{"flora.json : " + (p.id.empty() ? std::string("plante sans nom") : p.id), error};
        std::string layer;
        if (p.id.empty() || !f.only(s, {"id", "name", "layer", "spacing_m", "scale", "biomes", "wet", "slope_max", "alt_m", "clump", "shape", "leaf", "bark", "leaves", "fall", "hero", "note"})) return f.refuse("id manque");
        for (auto& o : species) if (o.id == p.id) return f.refuse("cette plante existe déjà");
        if (!f.word(s, "layer", {"tree", "shrub", "rock", "ground"}, layer) || !f.number(s, "spacing_m", 0.8, 200, p.spacing) || !f.range(s, "scale", 0.05, 20, p.scale_lo, p.scale_hi) || !f.range(s, "wet", 0, 1, p.wet_lo, p.wet_hi)
            || !f.range(s, "alt_m", -60, 1000, p.alt_lo, p.alt_hi) || !f.number(s, "slope_max", 0, 20, p.slope_max) || !f.flag(s, "hero", p.hero)) return false;
        p.layer = layer == "tree" ? Layer::Tree : layer == "shrub" ? Layer::Shrub : layer == "rock" ? Layer::Rock : Layer::Ground;
        double v[4] = {1, 1, 1, 1};
        if (!f.row(s["clump"], "clump : [taille des bosquets, seuil]", {{2, 1000}, {-2, 2}}, v)) return false;
        p.clump = v[0]; p.clump_bias = v[1];
        v[0] = v[1] = 1;
        if (s.find("fall") && !f.row(s["fall"], "fall : quatre saisons", {{0, 1}, {0, 1}, {0, 1}, {0, 1}}, v)) return false;
        for (size_t i = 0; i < 4; ++i) p.fall[i] = v[i];
        if (s["leaves"].items.size() != 4) return f.refuse("leaves : quatre couleurs, une par saison");
        for (size_t i = 0; i < 4; ++i) { p.leaves[i] = s["leaves"].items[i].str(); if (!Fields::color(p.leaves[i])) return f.refuse("leaves : #rrggbb attendu"); }
        if (s.find("bark") && !Fields::color(p.bark)) return f.refuse("bark : #rrggbb attendu");
        for (auto& b : s["biomes"].fields) {
            bool known = false;
            double k = 0;
            for (auto& z : recipe.zones) known = known || z.biome == b.first;
            if (!known) return f.refuse("biome inconnu : " + b.first);
            if (!f.value(b.second, b.first, 0, 1, k)) return false;
        }
        for (auto& z : recipe.zones) p.density.push_back(s["biomes"][z.biome].num());
        if (s.find("shape")) {
            const Json& shape = s["shape"];
            const Fields q{f.where + " : shape", error};
            TreeShape& t = p.shape;
            if (!q.only(shape, {"height_m", "trunk_m", "crown", "crown_from", "branches", "angle", "ratio", "droop", "bend", "flare", "twigs", "pods"}) || !q.word(shape, "crown", {"dome", "fan", "umbrella", "weep", "flag", "column", "arc", "candle", "arm"}, t.crown)
                || !q.number(shape, "height_m", 0.5, 90, t.height) || !q.number(shape, "trunk_m", 0.02, 12, t.trunk) || !q.number(shape, "crown_from", 0, 0.95, t.crown_from) || !q.number(shape, "bend", 0, 4, t.bend) || !q.number(shape, "flare", 0.5, 8, t.flare)
                || !q.whole(shape, "twigs", 0, 12, t.twigs) || !q.whole(shape, "pods", 0, 60, t.pods, false)) return false;
            double n[2];
            if (!q.row(shape["branches"], "branches : [maîtresses, secondaires]", {{0, 40}, {0, 20}}, n) || !q.row(shape["angle"], "angle : deux angles", {{0, 180}, {0, 180}}, t.angle)
                || !q.row(shape["ratio"], "ratio : deux rapports", {{0, 3}, {0, 3}}, t.ratio) || !q.row(shape["droop"], "droop : deux retombées", {{-3, 3}, {-3, 3}}, t.droop)) return false;
            for (size_t i = 0; i < 2; ++i) t.branches[i] = int(n[i]);
        }
        p.leaf.width = 0.5; p.leaf.belly = 0.5; p.leaf.notch = p.leaf.teeth = 0; p.leaf.size = 0.8; p.leaf.lobes = 0;
        if (s.find("leaf")) {
            const Json& leaf = s["leaf"];
            const Fields q{f.where + " : leaf", error};
            if (!q.only(leaf, {"form", "lobes", "width", "belly", "notch", "teeth", "size_m"}) || !q.word(leaf, "form", {"compound", "flame", "lobed", "needle", "none", "page", "palmate", "pinnate", "thorn"}, p.leaf.form)
                || !q.whole(leaf, "lobes", 0, 40, p.leaf.lobes, false) || !q.number(leaf, "width", 0.02, 4, p.leaf.width, false) || !q.number(leaf, "belly", 0, 1, p.leaf.belly, false) || !q.number(leaf, "notch", 0, 1, p.leaf.notch, false)
                || !q.number(leaf, "teeth", 0, 1, p.leaf.teeth, false) || !q.number(leaf, "size_m", 0, 8, p.leaf.size, false)) return false;
        } else p.leaf.form.clear();
        species.push_back(p);
    }
    const Json& budget = table["budgets"];
    const Fields cost{"flora.json : budgets", error};
    double lod[3];
    if (!cost.only(budget, {"lod_triangles", "profiles", "max_trees_per_cell_128m"}) || !cost.row(budget["lod_triangles"], "lod_triangles : trois finesses", {{100, 400000}, {50, 400000}, {20, 400000}}, lod) || !cost.whole(budget, "max_trees_per_cell_128m", 1, 5000, cell_budget)) return false;
    for (size_t i = 0; i < 3; ++i) lod_budget[i] = int(lod[i]);
    if (!cost.only(budget["profiles"], {"faible", "moyen", "élevé", "ultra", "cinématique"})) return false;
    for (auto& f : budget["profiles"].fields) {
        double k = 1;
        if (!cost.value(f.second, f.first, 0, 1, k)) return false;
        profiles.push_back({f.first, k});
    }
    return true;
}

// ---------------------------------------------------------------------------------------------- semis

// Semis de Matérn : une graine germe si aucune voisine de rang plus fort n'est trop près. Le résultat ne dépend que de
// la graine et du lieu, jamais de l'ordre dans lequel les dalles se chargent.
void Flora::cell(const World& w, int cx, int cy, Layer layer, std::vector<Plant>& out) const {
    double step = 1e9;
    for (auto& s : species) if (s.layer == layer) step = dmin(step, s.spacing);
    if (step > 1e8) return;
    const double pitch = step * 0.86, x0 = cx * kCellSize - 2016, y0 = cy * kCellSize - 2016;
    double widest = 0;
    for (auto& s : species) if (s.layer == layer) widest = dmax(widest, s.spacing);
    const int ring = int(std::ceil(widest / pitch)) + 1;
    const int i0 = int(std::floor(x0 / pitch)) - ring, i1 = int(std::floor((x0 + kCellSize) / pitch)) + ring;
    const int j0 = int(std::floor(y0 / pitch)) - ring, j1 = int(std::floor((y0 + kCellSize) / pitch)) + ring;
    struct Seedling { Plant p; double r = 0; uint64_t rank = 0; };
    std::vector<Seedling> all;
    const int64_t domain = 600 + int64_t(layer);
    // Bâti proche : on ne plante ni dans une maison, ni sous une arche, ni sur une cache.
    struct Keep { V2 p; double r; };
    std::vector<Keep> keep;
    const V2 middle{x0 + kCellSize / 2, y0 + kCellSize / 2};
    const double far = kCellSize * 0.75 + widest * 2 + 24, trunk = layer == Layer::Tree ? 1.6 : 0.35;
    auto guard = [&](V2 p, double r) { if (dist(p, middle) < far + r) keep.push_back({p, r}); };
    for (auto& t : w.towns) if (t.id == "road_lamps" || dist(t.p, middle) < t.r + 260) for (auto& q : t.pieces) {
        const Part k = Part(q.kind);
        if (k == Part::Banner || k == Part::Pennant || k == Part::Garland || k == Part::Junk) continue;
        const bool solid = k == Part::House || k == Part::Hall || k == Part::Townhouse || k == Part::Palace || k == Part::Spire || k == Part::Rampart || k == Part::Belfry;
        guard({q.x, q.y}, (solid ? 0.56 * hypot2(q.sx, q.sy) : 0.5 * dmax(q.sx, q.sy)) + trunk);
    }
    for (auto& r : w.ruins) if (dist(r.p, middle) < far + r.r) for (auto& q : r.pieces) {
        const Part k = Part(q.kind);
        if (k == Part::Arch || k == Part::Lintel || k == Part::Hoop || k == Part::Channel) continue;
        guard({q.x, q.y}, 0.5 * dmax(q.sx, q.sy) * (k == Part::Slab ? 0.8 : 1) + trunk);
    }
    for (auto& a : w.arches) { guard(a.a, 7.5); guard(a.b, 7.5); }
    for (auto& g : w.gates) { guard(g.a, 13); guard(g.b, 13); }
    for (auto& f : w.finds) guard({f.p.x, f.p.y}, 1.4 + trunk);
    for (auto& n : w.nodes) guard({n.p.x, n.p.y}, 1.5 + trunk);
    const bool tall = layer == Layer::Tree || layer == Layer::Rock;
    // Une place reste dégagée : ni arbre, ni fougère, ni roseau entre les dalles.
    for (auto& p : w.places) if (tall || p.kind != "camp") guard(p.p, tall && p.kind != "town" ? p.r + 1 : p.r * (tall ? 0.72 : 0.80));
    for (auto& q : w.plots) guard(q.p, 0.52 * hypot2(q.w, q.d));

    for (int j = j0; j <= j1; ++j) for (int i = i0; i <= i1; ++i) {
        Rng rng(key(w.seed, uint64_t(domain), i, j));
        const double x = (i + rng.u()) * pitch, y = (j + rng.u()) * pitch;
        const double chance = rng.u(), which = rng.u();
        const uint64_t rank = rng.next();
        if (dabs(x) > 2010 || dabs(y) > 2010) continue;
        const uint8_t zi = w.zone_at(x, y);
        if (zi == kNoZone) continue;
        const double river = w.river_d.linear(x, y), road = w.road_d.linear(x, y), rift = w.rift.linear(x, y);
        if (road < (layer == Layer::Tree ? 4.6 : layer == Layer::Ground ? 2.4 : 3.2) || river < 1.2 + 0.5 * w.river_w.linear(x, y) || rift < 22) continue;
        const double wet = w.wet.linear(x, y), coarse = w.ground.linear(x, y);
        if (w.walk.nearest({x, y}) & (kVoid | kLake)) continue;
        // Chaque espèce propose son poids ici ; leur somme décide si quelque chose pousse.
        double weight[64], total = 0;
        for (size_t s = 0; s < species.size(); ++s) {
            const PlantSpec& p = species[s];
            weight[s] = 0;
            if (p.layer != layer || p.density[zi] <= 0 || coarse < p.alt_lo - 2 || coarse > p.alt_hi + 2) continue;
            double k = p.density[zi] * smooth(p.wet_lo - 0.12, p.wet_lo + 0.04, wet) * (1 - smooth(p.wet_hi - 0.02, p.wet_hi + 0.1, wet));
            k *= smooth(-0.16, 0.16, noise(x / p.clump, y / p.clump, uint32_t(mix64(w.seed ^ (7000 + s)))) - p.clump_bias);
            k *= sq(step / p.spacing);
            weight[s] = k; total += k;
        }
        if (total <= 0 || chance > dmin(1, total)) continue;
        const int s = pick_weighted(which, int(species.size()), [&](int n) { return weight[n]; });
        if (s < 0) continue;
        const PlantSpec& p = species[size_t(s)];
        const double z = w.height(x, y);
        const double steep = w.slope(x, y);
        if (z < p.alt_lo || z > p.alt_hi || steep > p.slope_max || w.on_skin(x, y)) continue;
        bool clash = false;
        for (auto& q : keep) if (dist(q.p, {x, y}) < q.r) { clash = true; break; }
        if (clash) continue;
        Seedling g;
        g.p.species = uint8_t(s); g.p.variant = uint8_t(rng.below(4)); g.p.x = float(x); g.p.y = float(y); g.p.yaw = float(rng.u() * kTau);
        const double size = rng.u();
        g.p.scale = float(mix(p.scale_lo, p.scale_hi, size * size));
        g.p.lean = float(0.1 * rng.u());
        // À flanc de falaise, le pied s'enfonce : aucune racine ne pend dans le vide.
        g.p.z = float(z - (layer == Layer::Tree ? 0.12 + 0.35 * dmax(0, steep - 0.6) : layer == Layer::Rock ? 0.22 * g.p.scale : 0.02));
        g.p.rank = float(rng.u());
        g.r = p.spacing * (0.7 + 0.3 * g.p.scale / p.scale_hi); g.rank = rank;
        all.push_back(g);
    }
    for (size_t a = 0; a < all.size(); ++a) {
        const Seedling& g = all[a];
        const int gx = int(std::floor((double(g.p.x) + 2016) / kCellSize)), gy = int(std::floor((double(g.p.y) + 2016) / kCellSize));
        if (gx != cx || gy != cy) continue;
        bool crowded = false;
        for (size_t b = 0; b < all.size() && !crowded; ++b) {
            if (a == b || all[b].rank >= g.rank) continue;
            const double need = 0.5 * (g.r + all[b].r);
            crowded = dabs(double(all[b].p.x) - g.p.x) < need && dist({all[b].p.x, all[b].p.y}, {g.p.x, g.p.y}) < need;
        }
        if (!crowded) out.push_back(g.p);
    }
    // Les arbres posés à la main : ceux de la table et ceux des jardins de la ville haute.
    for (auto& q : w.planted) {
        const int gx = int(std::floor((q.p.x + 2016) / kCellSize)), gy = int(std::floor((q.p.y + 2016) / kCellSize));
        if (gx != cx || gy != cy) continue;
        for (size_t s = 0; s < species.size(); ++s) {
            if (species[s].id != q.plant || species[s].layer != layer) continue;
            Plant p;
            p.species = uint8_t(s); p.variant = uint8_t(key(w.seed, 770, int64_t(q.p.x * 4), int64_t(q.p.y * 4)) & 3);
            p.x = float(q.p.x); p.y = float(q.p.y); p.z = float(q.p.z); p.yaw = float(q.yaw); p.scale = float(q.scale);
            out.push_back(p);  // rang 0 : visible dans tous les profils
        }
    }
}

void Flora::forest(const World& w, Layer layer, std::vector<Plant>& out) const {
    for (int j = 0; j < kCells; ++j) for (int i = 0; i < kCells; ++i) cell(w, i, j, layer, out);
}

void Flora::litter(const World& w, const std::vector<Plant>& trees, std::vector<uint8_t>& out) const {
    const size_t n = w.ground.v.size();
    std::vector<float> sum(n * 4, 0.0f);
    for (auto& t : trees) {
        const PlantSpec& s = species[t.species];
        if (s.leaf.form == "none" || s.leaf.form == "thorn" || s.leaf.form == "flame") continue;
        uint32_t tone = 0;
        for (size_t k = 1; k < s.leaves[2].size(); ++k) { const char c = s.leaves[2][k]; tone = tone * 16 + uint32_t(c <= '9' ? c - '0' : (c | 32) - 'a' + 10); }
        // Les feuilles volent un peu plus loin que la couronne ; les aiguilles tombent à son pied.
        const bool needle = s.leaf.form == "needle";
        const double r = clamp((needle ? 0.30 : 0.55) * s.shape.height * double(t.scale), 2.5, 10), full = needle ? 0.6 : 1;
        for (int j = w.ground.snap(t.y - r - 4); j <= w.ground.snap(t.y + r + 4); ++j) for (int i = w.ground.snap(t.x - r - 4); i <= w.ground.snap(t.x + r + 4); ++i) {
            const double k = full * (1 - smooth(0.35 * r, r + 3, dist(w.ground.node(i, j), {t.x, t.y})));
            if (k <= 0) continue;
            float* q = &sum[(size_t(j) * size_t(World::kN) + size_t(i)) * 4];
            q[0] += float(k * ((tone >> 16) & 255)); q[1] += float(k * ((tone >> 8) & 255)); q[2] += float(k * (tone & 255)); q[3] += float(k);
        }
    }
    out.assign(n * 4, 0);
    for (size_t k = 0; k < n; ++k) {
        const double a = sum[k * 4 + 3];
        if (a <= 0) continue;
        for (size_t c = 0; c < 3; ++c) out[k * 4 + c] = uint8_t(clamp(sum[k * 4 + c] / a + 0.5, 0, 255));
        // Le vent nettoie les pentes, l'eau les berges, et les passants le milieu des chemins.
        const V2 p = w.ground.node(k);
        const double gx = w.ground.linear(p.x + 4, p.y) - w.ground.linear(p.x - 4, p.y), gy = w.ground.linear(p.x, p.y + 4) - w.ground.linear(p.x, p.y - 4);
        const double keep = (1 - smooth(0.55, 1.0, hypot2(gx, gy) / 8)) * smooth(0.5, 3, w.river_d.linear(p.x, p.y)) * smooth(1.6, 3, w.ground.v[k]) * (0.35 + 0.65 * smooth(1.5, 4.5, w.road_d.v[k]));
        out[k * 4 + 3] = uint8_t(clamp(255 * dmin(1, 1.15 * a) * keep + 0.5, 0, 255));
    }
}

// ---------------------------------------------------------------------------------------------- feuilles

std::vector<V2> Flora::leaf_outline(const LeafSpec& leaf, uint64_t seed) const {
    std::vector<V2> right;
    Rng rng(seed);
    const double w = leaf.width * 0.5;
    if (leaf.form == "palmate") {
        // Lobes en éventail autour de la base, le plus long au milieu.
        const int n = std::max(3, leaf.lobes);
        std::vector<V2> out{{0, 0}};
        const V2 heart{0, 0.36};
        for (int k = 0; k < n; ++k) {
            const double side = n > 1 ? 2.0 * k / (n - 1) - 1 : 0, a = kPi / 2 - side * 1.95;
            const double reach = (0.64 - 0.24 * dabs(side)) * (1 + 0.06 * (rng.u() - 0.5)), half = 0.27;
            for (int e = -2; e <= 2; ++e) {
                const double r = reach * (e == 0 ? 1 : (dabs(double(e)) < 1.5 ? 0.76 + leaf.teeth : 1 - leaf.notch));
                const V2 p = polar(a - e * half * 0.62, r);
                out.push_back({heart.x + p.x * leaf.width, heart.y + p.y});
            }
        }
        std::reverse(out.begin() + 1, out.end());
        return out;
    }
    if (leaf.form == "page") {
        for (double t : {0.04, 0.1, 0.35, 0.65, 0.9, 0.97}) right.push_back({w * (t < 0.08 ? 0.4 : 0.92 + 0.1 * (rng.u() - 0.5)), t});
    } else {
        const int n = leaf.form == "needle" ? 3 : leaf.form == "lobed" ? 23 : 11;
        for (int i = 1; i < n; ++i) {
            const double t = double(i) / n;
            // Ventre réglable : l'endroit le plus large se déplace le long de la nervure.
            const double q = dpow(t, dlog(0.5) / dlog(clamp(leaf.belly, 0.1, 0.9)));
            double half = w * dpow(dsin(kPi * q), leaf.form == "thorn" ? 1.7 : 0.8);
            if (leaf.lobes > 1) half *= 1 - leaf.notch * (0.5 + 0.5 * dcos(kTau * leaf.lobes * t));
            if (leaf.teeth > 0 && (i & 1)) half *= 1 + leaf.teeth;
            right.push_back({half, t});
        }
    }
    std::vector<V2> out{{0, 0}};
    for (auto& p : right) out.push_back(p);
    out.push_back({0, 1});
    for (size_t i = right.size(); i > 0; --i) out.push_back({-right[i - 1].x, right[i - 1].y});
    return out;
}

// ---------------------------------------------------------------------------------------------- arbres

Mesh Flora::tree(int si, int variant, int lod, bool solid, uint64_t seed) const {
    const PlantSpec& s = species[size_t(si)];
    const TreeShape& t = s.shape;
    Mesh m;
    Builder b(m);
    // Le même hasard pour tous les niveaux de détail : la silhouette ne saute pas quand on s'éloigne.
    Rng rng(key(seed, 640, si, variant));
    std::vector<Bud> buds;
    std::vector<V3> hooks;
    if (t.crown == "arm") guardian(b, rng, t, lod, buds, hooks);
    else grow(b, rng, t, lod, buds);
    // Cosses pendantes : la réserve de graines du Pli.
    for (int n = 0; n < t.pods && lod < 2; ++n) {
        const Bud& g = buds[rng.below(uint32_t(buds.size()))];
        const double l = rng.range(0.7, 1.2);
        std::vector<V3> pod;
        std::vector<double> pr;
        const double shape[] = {0.02, 0.13, 0.17, 0.1, 0.01};
        for (int k = 0; k < 5; ++k) { pod.push_back(add(g.p, {0, 0, -0.15 - l * k / 4.0})); pr.push_back(shape[k]); }
        b.tube(pod, pr, lod == 0 ? 6 : 4, 0.6, 0.9);
    }
    m.bark_indices = uint32_t(m.idx.size());
    if (s.leaf.form == "none" || s.leaf.form.empty() || buds.empty() || t.twigs <= 0) return m;

    // Feuillage : des bouquets autour de chaque bourgeon. Les normales pointent hors de la couronne, pour une lumière douce.
    V3 heart{0, 0, 0};
    for (auto& g : buds) heart = add(heart, mul(g.p, 1.0 / double(buds.size())));
    const int budget = lod_budget[lod] * (s.hero ? 4 : 1) - m.triangles();
    const std::vector<V2> outline = leaf_outline(s.leaf, key(seed, 641, si));
    const int leaf_tris = solid ? int(outline.size()) - 2 : 2;
    int wanted = int(buds.size()) * t.twigs;
    double grow = 1;
    if (!solid) {
        // Un bouquet montre une dizaine de petites feuilles : il est plus grand que la feuille seule, et il en faut davantage.
        const double full = 1.6 * double(buds.size()) * t.twigs;
        const int cap = (lod == 0 ? 1000 : (lod == 1 ? 320 : 80)) * (s.hero ? 3 : 1);
        wanted = std::min(std::min(int(full), cap), std::max(1, budget / leaf_tris));
        grow = 1.35 * dmin(std::sqrt(full / wanted), lod == 2 ? 3.2 : 2.2);
    }
    const double stride = double(buds.size()) * t.twigs / wanted;
    const bool page = s.leaf.form == "page", needle = s.leaf.form == "needle";
    for (int n = 0; n < wanted; ++n) {
        Rng leaf(key(seed, 642, si, variant, int64_t(n * stride)));
        const Bud& g = buds[std::min(buds.size() - 1, size_t(n * stride) / size_t(t.twigs))];
        const double size = s.leaf.size * grow * leaf.range(0.75, 1.25);
        const double open = leaf.range(0.25, 1.15), around = leaf.u() * kTau;
        V3 axis = splay(g.dir, open, around);
        if (t.crown == "weep") axis = norm3(add(axis, {0, 0, -1.3}));
        if (needle) axis = norm3(add(axis, {0, 0, 0.5}));
        const V3 root = add(g.p, mul(axis, -0.12 * size));
        V3 u, v;
        frame3(axis, u, v);
        const double roll = leaf.u() * kTau;
        double sr, cr;
        sincos(roll, sr, cr);
        const V3 side = add(mul(u, cr), mul(v, sr)), up = cross3(side, axis);
        const V3 out = norm3(add(add(g.p, mul(heart, -1)), {0, 0, 0.35 * t.height * 0.2}));
        if (!solid) {
            // Un bouquet : un carré texturé, orienté comme le rameau.
            const double half = 0.5 * size * (page ? 0.9 : 1);
            const V3 n3 = norm3(add(mul(out, 1.0), mul(up, dot3(up, out) > 0 ? 0.35 : -0.35)));
            const uint32_t a = b.vertex(add(root, mul(side, -half)), n3, 0, 0, g.sway), c = b.vertex(add(root, mul(side, half)), n3, 1, 0, g.sway);
            const V3 tip = add(root, mul(axis, size));
            const uint32_t d = b.vertex(add(tip, mul(side, half)), n3, 1, 1, dmin(1, g.sway + 0.2)), e = b.vertex(add(tip, mul(side, -half)), n3, 0, 1, dmin(1, g.sway + 0.2));
            b.tri(a, c, d); b.tri(a, d, e);
        } else {
            // Feuille pleine, légèrement pliée le long de sa nervure.
            const double k = size * 0.55;
            uint32_t first = 0;
            for (size_t i = 0; i < outline.size(); ++i) {
                const V2 o = outline[i];
                const V3 p = add(add(root, mul(axis, k * o.y)), add(mul(side, k * o.x), mul(up, k * (0.35 * dabs(o.x) - 0.25 * o.y * o.y))));
                const uint32_t id = b.vertex(p, norm3(add(out, mul(up, 0.4))), 0.5 + o.x, o.y, dmin(1, g.sway + 0.2 * o.y));
                if (i == 0) first = id;
                if (i > 1) b.tri(first, id - 1, id);
            }
        }
    }
    for (auto& h : hooks) { const double l = t.height * rng.range(0.06, 0.17); beard(b, rng, h, l, lod ? 2 : 4, lod ? 2 : 4, 0.3); }
    return m;
}

// ---------------------------------------------------------------------------------------------- sous-bois

// uv.y = -1 marque une lumière propre (fleur-lampe, braise) ; les autres plantes prennent la couleur de la saison.
Mesh Flora::shrub(int si, int variant, int lod, uint64_t seed) const {
    const std::string& id = species[size_t(si)].id;
    Mesh m;
    Builder b(m);
    b.pen = ink(0xffffff, Mat::Leaf);
    Rng rng(key(seed, 645, si, variant));
    // Une lame : ruban qui se courbe sous son poids, vert foncé au pied, clair au bout.
    auto blade = [&](double around, double out, double tall, double wide, double curl, int cuts, double lift = 0) {
        double sn, cs;
        sincos(around, sn, cs);
        const V3 side{-sn, cs, 0};
        uint32_t row = 0;
        for (int i = 0; i <= cuts; ++i) {
            const double t = double(i) / cuts, w = wide * (1 - dpow(t, 1.8)), r = out * (0.15 * t + 0.85 * t * t * (1 + curl * t));
            const V3 p{cs * r, sn * r, lift + tall * (t - curl * 0.42 * t * t * t)};
            const V3 n = norm3({-0.5 * cs, -0.5 * sn, 1});
            const uint32_t a = b.vertex(p + side * (w / 2), n, 0, t, t * t);
            b.vertex(p + side * (-w / 2), n, 1, t, t * t);
            if (i) { b.tri(row, row + 1, a); b.tri(row + 1, a + 1, a); }
            row = a;
        }
    };
    const double turn = rng.u() * kTau;
    if (id == "wing_fern") {
        const int n = lod ? 5 : 8;
        for (int k = 0; k < n; ++k) {
            const double a = turn + k * kTau / n + 0.3 * rng.u(), out = rng.range(0.7, 1.05), tall = rng.range(0.55, 0.85);
            if (lod) { blade(a, out, tall, 0.34, 0.9, 3); continue; }
            // Fronde ailée : une nervure et ses folioles des deux côtés.
            double sn, cs;
            sincos(a, sn, cs);
            const V3 side{-sn, cs, 0};
            blade(a, out, tall, 0.035, 0.9, 5);
            for (int q = 1; q < 8; ++q) for (int e = -1; e <= 1; e += 2) {
                const double t = q / 8.0, r = out * (0.15 * t + 0.85 * t * t * (1 + 0.9 * t)), l = 0.26 * dsin(kPi * (0.12 + 0.8 * t));
                const V3 p{cs * r, sn * r, tall * (t - 0.378 * t * t * t)}, tip = p + side * (e * l) + V3{cs * 0.09, sn * 0.09, -0.05}, w{cs * 0.05, sn * 0.05, 0.02}, nn{-0.3 * cs, -0.3 * sn, 1};
                const uint32_t x = b.vertex(p - w, nn, 0, t, t * t), y = b.vertex(p + w, nn, 1, t, t * t), z = b.vertex(tip, nn, 0.5, 1, t);
                b.tri(x, y, z);
            }
        }
    } else if (id == "lamp_flower") {
        const int n = lod ? 2 : 4;
        for (int k = 0; k < 5 && !lod; ++k) blade(turn + k * 1.26, 0.34, 0.2, 0.14, 1.1, 3);
        for (int k = 0; k < n; ++k) {
            const double a = turn + k * 1.7, h = rng.range(0.45, 0.85), r = rng.range(0.08, 0.22);
            const V3 top{r * 1.7 * dcos(a), r * 1.7 * dsin(a), h - 0.07};
            blade(a, r, h, 0.025, 0.2, 3);
            const size_t from = m.vertices();
            b.blob(top, {0.1, 0.07, 0.07}, {0, 0, 1}, lod ? 4 : 6, lod ? 3 : 4, 0, 0, 0.9);
            for (size_t i = from; i < m.vertices(); ++i) m.uv[i * 2 + 1] = -1;
        }
    } else if (id == "tide_reed") {
        const int n = lod ? 5 : 11;
        for (int k = 0; k < n; ++k) {
            const double a = turn + k * 2.4, out = rng.range(0.1, 0.42), tall = rng.range(1.1, 1.9);
            blade(a, out, tall, 0.05, 0.25, lod ? 2 : 4);
            if (!lod && k % 3 == 0) b.blob({out * 1.15 * dcos(a), out * 1.15 * dsin(a), tall * 0.9}, {0.13, 0.035, 0.035}, {0, 0, 1}, 5, 4, 0, 0, 0.9);
        }
    } else if (id == "stitch_thorn") {
        const int n = lod ? 3 : 6;
        for (int k = 0; k < n; ++k) {
            const double a = turn + k * kTau / n, out = rng.range(0.7, 1.2), tall = rng.range(0.5, 0.9), ca = dcos(a), sa = dsin(a);
            auto at = [&](double t) { return V3{ca * out * t, sa * out * t, tall * dsin(kPi * dmin(0.96, t * 0.96)) + 0.02}; };
            std::vector<V3> l;
            std::vector<double> r;
            const int cuts = lod ? 3 : 6;
            for (int i = 0; i <= cuts; ++i) { l.push_back(at(double(i) / cuts)); r.push_back(mix(0.035, 0.012, double(i) / cuts)); }
            b.tube(l, r, 3, 0, 0.3);
            for (int i = 1; i < cuts && !lod; ++i) { const V3 p = l[size_t(i)], tip = p + V3{-sa * 0.12 * ((i & 1) ? 1 : -1), ca * 0.12 * ((i & 1) ? 1 : -1), 0.12}; b.tube({p, tip}, {0.02, 0.002}, 3, 0.2, 0.3); }
        }
    } else if (id == "ember_moss") {
        b.blob({0, 0, 0.02}, {0.12, 0.55, 0.48}, {0, 0, 1}, lod ? 6 : 10, lod ? 3 : 5, 0.35, uint32_t(rng.next()));
        for (int k = 0; k < 5 && !lod; ++k) {
            const double a = rng.u() * kTau, d = rng.range(0.1, 0.4);
            const size_t from = m.vertices();
            b.blob({d * dcos(a), d * dsin(a), 0.13}, {0.05, 0.04, 0.04}, {0, 0, 1}, 5, 3);
            for (size_t i = from; i < m.vertices(); ++i) m.uv[i * 2 + 1] = -1;
        }
    } else if (id == "beard_moss") {
        // Mousse pendante : elle s'accroche sous une arche, une corniche ou un menton de pierre.
        beard(b, rng, {0, 0, 0.06}, rng.range(1.3, 2.4), lod ? 3 : 8, lod ? 2 : 5, 0.05);
    } else if (id == "ember_shrub") {
        // Buisson de feuilles rouges, bas et dense.
        const int n = lod ? 9 : 30;
        for (int k = 0; k < n; ++k) { const double out = rng.range(0.3, 0.95), tall = rng.range(0.4, 1.15), curl = rng.range(0.1, 0.6); blade(turn + k * 2.4, out, tall, rng.range(0.14, 0.24), curl, lod ? 2 : 3); }
    } else if (id == "page_grass") {
        const int n = lod ? 4 : 9;
        for (int k = 0; k < n; ++k) { const double out = rng.range(0.12, 0.5), tall = rng.range(0.45, 0.85), curl = rng.range(0.2, 0.7); blade(turn + k * 2.4, out, tall, 0.17, curl, lod ? 2 : 3); }
    } else {
        const bool salt = id == "salt_grass";
        const int n = lod ? 4 : 8;
        for (int k = 0; k < n; ++k) { const double out = rng.range(0.1, 0.42), tall = rng.range(0.34, 0.72) * (salt ? 0.75 : 1), curl = rng.range(0.3, 0.9); blade(turn + k * 2.4, out, tall, salt ? 0.035 : 0.05, curl, lod ? 2 : 3); }
    }
    m.bark_indices = 0;
    return m;
}

Mesh Flora::plant(int si, int variant, int lod, bool solid, uint64_t seed) const {
    const Layer l = species[size_t(si)].layer;
    return l == Layer::Tree ? tree(si, variant, lod, solid, seed) : (l == Layer::Rock ? rock(si, variant, lod, seed) : shrub(si, variant, lod, seed));
}

// ---------------------------------------------------------------------------------------------- pierres

Mesh Flora::rock(int si, int variant, int lod, uint64_t seed) const {
    const std::string& id = species[size_t(si)].id;
    Mesh m;
    Builder b(m);
    Rng rng(key(seed, 650, si, variant));
    const uint32_t ns = uint32_t(rng.next());
    const bool shard = id == "shell_shard", slag = id == "slag_stone";
    const int cols = lod == 0 ? 16 : (lod == 1 ? 9 : 6), rows = lod == 0 ? 10 : (lod == 1 ? 6 : 4);
    const double sx = shard ? 1.5 : rng.range(0.8, 1.3), sy = shard ? 1.0 : rng.range(0.7, 1.1), sz = shard ? 0.36 : rng.range(0.55, 1.05);
    std::vector<V3> p;
    for (int r = 0; r <= rows; ++r) for (int c = 0; c <= cols; ++c) {
        double sa, ca, sb, cb;
        sincos(kTau * (c % cols) / cols, sa, ca);
        sincos(kPi * r / rows, sb, cb);
        V3 q{sb * ca, sb * sa, cb};
        const double n = fbm(q.x * 1.3 + 3.1 * q.z + variant * 7, q.y * 1.3 - 2.3 * q.z, ns, 3);
        double k = 1 + (slag ? 0.42 : 0.26) * n;
        if (!shard) k = std::floor(k * 5 + 0.5) / 5 * 0.45 + k * 0.55;             // facettes
        q = {q.x * k * sx, q.y * k * sy, q.z * k * sz};
        if (id == "leaf_stone") q.z = mix(q.z, std::floor(q.z * 5 + 0.4 * n) / 5, 0.6);  // pierre feuilletée
        if (shard) q.z += 0.34 * (q.x * q.x * 0.3 + q.y * q.y * 0.5) - 0.1;          // plaque bombée
        p.push_back(q);
    }
    const auto at = [&](int r, int c) { return p[size_t(r) * size_t(cols + 1) + size_t(c)]; };
    for (int r = 0; r <= rows; ++r) for (int c = 0; c <= cols; ++c) {
        const V3 du = add(at(r, (c + 1) % cols), mul(at(r, (c + cols - 1) % cols), -1)), dv = add(at(std::min(rows, r + 1), c % cols), mul(at(std::max(0, r - 1), c % cols), -1));
        V3 n = norm3(cross3(dv, du));
        if (r == 0) n = {0, 0, 1};
        if (r == rows) n = {0, 0, -1};
        if (dot3(n, at(r, c)) < 0 && !shard) n = mul(n, -1);
        b.vertex(at(r, c), n, double(c) / cols * 3, double(r) / rows * 1.5, 0);
    }
    for (int r = 0; r < rows; ++r) for (int c = 0; c < cols; ++c) {
        const uint32_t a = uint32_t(r * (cols + 1) + c), d = a + uint32_t(cols) + 1;
        if (r > 0) b.tri(a, d, a + 1);
        if (r + 1 < rows) b.tri(a + 1, d, d + 1);
    }
    m.bark_indices = uint32_t(m.idx.size());
    return m;
}

}  // namespace aelyra::world
