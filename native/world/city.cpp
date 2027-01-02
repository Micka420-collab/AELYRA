#include "city.h"

#include "fields.h"
#include "text.h"

#include <algorithm>
#include <cstdio>

namespace aelyra::world {
namespace {

constexpr double kBody = 0.45, kStep = 0.75;                               // rayon du corps, marche franchie entre deux cases d'un mètre
constexpr int kX0 = -214, kY0 = -174, kNx = 429, kNy = 424;                // grille d'un mètre qui couvre le plateau et le ponton

V2 place(V2 o, double yaw, double x, double y) { double s, c; sincos(yaw, s, c); return {o.x + x * c - y * s, o.y + x * s + y * c}; }
// Lacet d'une façade (elle regarde +y) tournée vers `to`.
double facing(V2 from, V2 to) { return datan2(to.y - from.y, to.x - from.x) - kPi / 2; }
uint64_t name_key(const std::string& s) { Print p; p.text(s.c_str()); return p.h; }

}  // namespace

bool City::inside(V2 p, double margin) const {
    const double a = half_x - margin, b = half_y - margin, x = dabs(p.x) / a, y = dabs(p.y) / b;
    return x < 1 && y < 1 && dpow(x, power) + dpow(y, power) <= 1;
}
double City::deck(V2 p) const {
    if (aloft && dabs(p.x) <= pier_width / 2 && p.y >= pier_root - 8 && p.y <= pier_reach) return 0;
    if (aloft && dabs(p.x - berth.x) <= 6 && p.y >= berth.y + 8 && p.y <= -half_y + 8) return 0;
    for (auto& r : ramps) {
        const V2 a{r.a.x, r.a.y}, b{r.b.x, r.b.y}, along = unit_of(b - a);
        const double t = dot(p - a, along) / dist(a, b);
        if (t >= 0 && t <= 1 && dabs(cross(along, p - a)) <= r.width / 2) return mix(r.a.z, r.b.z, t);
    }
    if (!inside(p)) return kNowhere;
    return on_upper(p) ? upper : 0;
}
std::vector<V2> City::outline(int points) const {
    std::vector<V2> out;
    for (int k = 0; k < points; ++k) {
        const V2 d = polar(kTau * k / points);
        const double r = dpow(dpow(dabs(d.x) / half_x, power) + dpow(dabs(d.y) / half_y, power), -1 / power);
        out.push_back(d * r);
    }
    return out;
}

bool City::apart(const Box& a, const Box& b, double gap) {
    const V2 d = b.p - a.p;
    for (int k = 0; k < 2; ++k) {
        const Box &p = k ? b : a, &q = k ? a : b;
        const V2 x = polar(p.yaw), y{-x.y, x.x}, u = polar(q.yaw), v{-u.y, u.x};
        for (int e = 0; e < 2; ++e) {
            const V2 axis = e ? y : x;
            const double own = (e ? p.d : p.w) / 2, other = (dabs(dot(axis, u)) * q.w + dabs(dot(axis, v)) * q.d) / 2;
            if (dabs(dot(axis, d)) > own + other + gap) return true;
        }
    }
    return false;
}
bool City::street_clear(const Box& b, double margin, const Street* but) const {
    for (auto& s : streets) for (size_t i = 0; i + 1 < s.pts.size(); ++i) {
        const V2 a = s.pts[i], e = s.pts[i + 1];
        const Box road{(a + e) * 0.5, dist(a, e), s.width, datan2(e.y - a.y, e.x - a.x)};
        if (!apart(b, road, &s == but ? 0.2 : margin)) return false;
    }
    return true;
}
bool City::room(const Box& b, double level, const std::vector<Box>& taken, double gap_m) const {
    for (double u : {-0.5, 0.0, 0.5}) for (double v : {-0.5, 0.0, 0.5}) {
        const V2 q = place(b.p, b.yaw, u * b.w, v * b.d);
        if (!inside(q, 3.4) || deck(q) != level) return false;
        // Le pied de la terrasse haute reste libre : on y passe, et son mur se voit.
        if (aloft && level == 0 && q.x < ux1 + 2.5 && q.x > ux0 && q.y > uy0 - 2.5 && q.y < uy1 + 2.5) return false;
        if (level > 0 && (q.x > ux1 - 2.2 || q.y < uy0 + 2.2 || q.y > uy1 - 2.2)) return false;
    }
    if (!street_clear(b, 0.4)) return false;
    const Solid shape{b.p, 0, b.w, b.d, b.yaw, 0, 1};
    for (auto& s : squares) if (gap_to(shape, s.p) < s.r) return false;
    if (aloft && (gap_to(shape, {0, pier_root}) < 16 || gap_to(shape, {berth.x, -half_y}) < 12)) return false;
    for (auto& r : ramps) {
        const V2 a{r.a.x, r.a.y}, e{r.b.x, r.b.y}, way = unit_of(e - a);
        const Box slope{(a + e) * 0.5, dist(a, e) + 9, r.width, datan2(way.y, way.x)};
        if (!apart(b, slope, 1)) return false;
    }
    for (auto& q : plots) if (!apart(b, {q.p, q.w, q.d, q.yaw}, 1.2)) return false;
    for (auto& t : taken) if (!apart(b, t, gap_m)) return false;
    return true;
}

std::vector<City::Edge> City::edges() const {
    std::vector<Edge> out;
    if (!aloft) return out;
    const auto add = [&](V2 a, V2 b, double za, double zb) { out.push_back({{a.x, a.y, za}, {b.x, b.y, zb}}); };
    // Le bord du plateau, à la hauteur du sol qu'il longe.
    const std::vector<V2> rim = outline(144);
    for (size_t i = 0; i < rim.size(); ++i) {
        const V2 a = rim[i] * 0.996, b = rim[(i + 1) % rim.size()] * 0.996, m = (a + b) * 0.5;
        const double z = on_upper(m) ? upper : 0;
        if (m.y > 0 && dabs(m.x) < pier_width / 2 + 3 && dabs(m.y - half_y) < 4) continue;
        if (m.y < 0 && dabs(m.x - berth.x) < 8 && dabs(m.y + half_y) < 6) continue;
        if (has_door && m.x > 0 && dabs(m.y - door.y) < 6) continue;
        add(a, b, z, z);
    }
    // Les vides laissés de part et d'autre d'un ponton se referment jusqu'à lui.
    const auto shut = [&](double x, double y0, double y1) { add({x, y0}, {x, y1}, 0, 0); };
    const double half = pier_width / 2, out_y = pier_reach;
    for (int s = -1; s <= 1; s += 2) {
        shut(s * half, pier_root - 1.5, lift.y - 5);
        shut(s * half, lift.y + 5, out_y);
        add({s * half, pier_root - 1.5}, {s * (half + 6), pier_root - 0.6}, 0, 0);
        shut(berth.x + s * 6, berth.y + 8, -half_y + 1.5);
        add({berth.x + s * 6, -half_y + 1.5}, {berth.x + s * 11, -half_y + 0.8}, 0, 0);
    }
    // La terrasse haute : son bord avant s'ouvre au bout de chaque rampe.
    std::vector<std::pair<double, double>> gaps;
    for (auto& r : ramps) if (r.b.z > r.a.z && dabs(r.b.x - ux1) < 1) gaps.push_back({r.b.y - r.width / 2, r.b.y + r.width / 2});
    std::sort(gaps.begin(), gaps.end());
    double from = uy0;
    for (auto& g : gaps) { if (g.first > from + 0.5) add({ux1 - 0.4, from}, {ux1 - 0.4, g.first}, upper, upper); from = dmax(from, g.second); }
    if (uy1 > from + 0.5) add({ux1 - 0.4, from}, {ux1 - 0.4, uy1}, upper, upper);
    for (double y : {uy0 + 0.4, uy1 - 0.4}) {
        double x = ux1;
        while (x > ux0 && inside({x - 6, y})) x -= 6;
        if (x < ux1) add({x, y}, {ux1, y}, upper, upper);
    }
    for (auto& r : ramps) {
        const V2 a{r.a.x, r.a.y}, b{r.b.x, r.b.y}, d = unit_of(b - a), n{-d.y, d.x};
        for (int s = -1; s <= 1; s += 2) add(a + n * (s * (r.width / 2 - 0.2)), b + n * (s * (r.width / 2 - 0.2)), r.a.z, r.b.z);
    }
    return out;
}

std::vector<City::Gate> City::gates() const {
    const double half = pier_width / 2, x = berth.x, y = berth.y + 8;
    return {{"hand", "crossing", {-half, pier_reach}, {half, pier_reach}},
            {"lift_front", "lift", {half, lift.y - 5}, {half, lift.y + 5}}, {"lift_back", "lift", {-half, lift.y - 5}, {-half, lift.y + 5}},
            {"berth", "ferry", {x - 6, y}, {x + 6, y}}};
}

std::vector<Solid> City::solids() const {
    std::vector<Solid> out;
    for (auto& p : pieces) solids_of(p, out);
    for (auto& e : edges()) {
        const V2 a{e.a.x, e.a.y}, b{e.b.x, e.b.y};
        // Le long d'une rampe, une rambarde par tronçon de deux mètres suit la pente.
        const int n = std::max(1, int(dabs(e.b.z - e.a.z) / 0.6));
        for (int i = 0; i < n; ++i) {
            const double t0 = double(i) / n, t1 = double(i + 1) / n, z0 = mix(e.a.z, e.b.z, t0), z1 = mix(e.a.z, e.b.z, t1);
            out.push_back({a + (b - a) * ((t0 + t1) / 2), 0, dist(a, b) / n + 0.1, 0.4, datan2(b.y - a.y, b.x - a.x), dmin(z0, z1) - 0.4, dmax(z0, z1) + 1.1});
        }
    }
    for (auto& p : plots) {
        const double hx = p.w / 2, hy = p.d / 2, side = (p.w - 4.4) / 2;
        const double rect[5][4] = {{0, -hy, p.w, 0.2}, {hx, 0, 0.2, p.d}, {-hx, 0, 0.2, p.d}, {hx - side / 2, hy, side, 0.2}, {-hx + side / 2, hy, side, 0.2}};
        for (auto& q : rect) out.push_back({place(p.p, p.yaw, q[0], q[1]), 0, q[2], q[3], p.yaw, p.z - 0.5, p.z + 1.2});
    }
    for (const Landmark* m : {&landmark, &second}) if (!m->kind.empty()) { const double z = deck(m->p); out.push_back({m->p, m->r, 0, 0, 0, z - 1, z + m->h}); }
    for (auto& t : grove) out.push_back({{t.p.x, t.p.y}, 0.4 * t.scale, 0, 0, 0, t.p.z - 0.5, t.p.z + 5});
    return out;
}

std::vector<uint8_t> City::reach() const {
    std::vector<uint8_t> shut(size_t(kNx) * kNy, 0), seen(shut.size(), 0);
    std::vector<float> z(shut.size());
    for (int j = 0; j < kNy; ++j) for (int i = 0; i < kNx; ++i) {
        const double h = deck({double(i + kX0), double(j + kY0)});
        z[size_t(j) * kNx + size_t(i)] = float(h);
        shut[size_t(j) * kNx + size_t(i)] = h < -1e8;
    }
    for (auto& s : solids()) {
        const double r = (s.w > 0 ? 0.5 * hypot2(s.w, s.d) : s.r) + kBody + 1;
        for (int j = std::max(0, int(s.p.y - r) - kY0); j <= std::min(kNy - 1, int(s.p.y + r) - kY0 + 1); ++j)
            for (int i = std::max(0, int(s.p.x - r) - kX0); i <= std::min(kNx - 1, int(s.p.x + r) - kX0 + 1); ++i) {
                const size_t k = size_t(j) * kNx + size_t(i);
                if (z[k] < s.z1 - 0.3 && z[k] + 1.7 > s.z0 && gap_to(s, {double(i + kX0), double(j + kY0)}) < kBody) shut[k] = 1;
            }
    }
    // On part de la première case libre de la grand-place.
    std::vector<uint32_t> queue;
    for (int k = 0; k < 200 && queue.empty(); ++k) {
        const V2 q = squares[0].p + polar(0.3 + 2.4 * k, squares[0].r * (0.3 + 0.6 * k / 200));
        const int cell = (int(std::floor(q.y + 0.5)) - kY0) * kNx + int(std::floor(q.x + 0.5)) - kX0;
        if (!shut[size_t(cell)]) queue.push_back(uint32_t(cell));
    }
    if (queue.empty()) return seen;
    seen[queue[0]] = 1;
    for (size_t head = 0; head < queue.size(); ++head) {
        const int k = int(queue[head]), i = k % kNx, j = k / kNx;
        for (int d = 0; d < 8; d += 2) {
            const int x = i + kDx[d], y = j + kDy[d];
            if (x < 0 || y < 0 || x >= kNx || y >= kNy) continue;
            const size_t m = size_t(y) * kNx + size_t(x);
            if (seen[m] || shut[m] || dabs(double(z[m]) - z[size_t(k)]) > kStep) continue;
            seen[m] = 1;
            queue.push_back(uint32_t(m));
        }
    }
    return seen;
}

void City::build(uint64_t seed) {
    pieces.clear(); grove.clear();
    Rng rng(key(seed, 900, int64_t(name_key(id) >> 1)));
    std::vector<Box> taken;
    const auto prop = [&](Part k, V2 p, double yaw, double sx, double sy, double sz, int variant = 0) {
        Piece q;
        q.kind = uint8_t(k); q.variant = uint8_t(variant); q.x = float(p.x); q.y = float(p.y); q.z = float(deck(p)); q.yaw = float(yaw); q.sx = float(sx); q.sy = float(sy); q.sz = float(sz);
        pieces.push_back(q);
    };
    for (const Landmark* m : {&landmark, &second}) if (!m->kind.empty()) taken.push_back({m->p, m->r * 2, m->r * 2, 0});
    for (auto& s : spots) {
        prop(Part::Stall, s.p, s.yaw, 3.6, 2.4, 2.8, int(rng.below(4)) << 1);
        prop(Part::Sign, place(s.p, s.yaw, 2.6, 1.0), s.yaw, 0.3, 0.3, 2.4);
        taken.push_back({place(s.p, s.yaw, 0.4, 1.4), 7, 5.6, s.yaw});
    }

    // Les objets posés à la main passent avant tout ce que la graine décide.
    for (auto& p : props) {
        const Part k = Part(p.kind);
        const V3 size = k == Part::Bench ? V3{1.4, 0.6, 0.5} : k == Part::Sign ? V3{0.3, 0.3, 2.6} : k == Part::Well ? V3{2.6, 2.6, 1.1} : k == Part::Brazier ? V3{1.1, 1.1, 1.3} : k == Part::Mast ? V3{0.5, 0.5, 9} : V3{1, 1, 1};
        prop(k, p.p, p.yaw, size.x, size.y, size.z);
        taken.push_back({p.p, size.x + 0.8, size.y + 0.8, p.yaw});
    }

    // Les maisons bordent les places puis les rues, façade tournée vers elles.
    struct House { Box b; double z; int floors, style; };
    std::vector<House> homes;
    const auto raise = [&](V2 on, V2 look, double back, double w, double d, int floors) {
        const V2 out = unit_of(on - look);
        const V2 p = on + out * (back + d / 2);
        const Box b{p, w, d, facing(p, look)};
        const double level = deck(p);
        if (level < -1e8 || !room(b, level, taken, gap)) return false;
        const Box twin{{p.x, -p.y}, w, d, kPi - b.yaw};
        if (mirror) {
            if (dabs(p.y) < d / 2 + 1 || !room(twin, deck(twin.p), taken, gap) || !apart(b, twin, gap)) return false;
        }
        const int style = int(rng.below(8));
        for (int side = 0; side < (mirror ? 2 : 1); ++side) {
            const Box& q = side ? twin : b;
            taken.push_back(q);
            homes.push_back({q, deck(q.p), floors, style});
        }
        return true;
    };
    const auto width = [&] { return rng.range(w_lo, w_hi) * (pairs ? 1.9 : 1); };
    for (auto& s : squares) if (!s.open) {
        double a = 0;
        const double r = s.r + setback;
        while (a < kTau) {
            const double w = width(), d = rng.range(d_lo, d_hi);
            const int floors = floors_lo + int(rng.below(uint32_t(floors_hi - floors_lo + 1)));
            const V2 dir = polar(a + (w / 2) / (r + d / 2));
            const bool ok = raise(s.p + dir * r, s.p, 0, w, d, floors);
            a += (ok ? w + gap : 3) / r;
        }
    }
    for (auto& s : streets) for (size_t i = 0; i + 1 < s.pts.size(); ++i) for (int side = -1; side <= 1; side += 2) {
        const V2 a = s.pts[i], b = s.pts[i + 1], dir = unit_of(b - a), n{-dir.y * side, dir.x * side};
        const double l = dist(a, b);
        double t = 1;
        while (t < l) {
            const double w = width(), d = rng.range(d_lo, d_hi);
            const int floors = floors_lo + int(rng.below(uint32_t(floors_hi - floors_lo + 1)));
            const V2 on = a + dir * (t + w / 2);
            const bool ok = t + w <= l + 2 && raise(on + n * (s.width / 2), on, setback, w, d, floors);
            t += ok ? w + gap : 1.5;
        }
    }
    const size_t fixed = pieces.size();
    const auto raise_all = [&] {
        pieces.resize(fixed);
        for (auto& h : homes) for (int half = 0; half < (pairs ? 2 : 1); ++half) {
            // Deux maisons mitoyennes partagent un mur.
            const V2 p = pairs ? place(h.b.p, h.b.yaw, (half ? 0.25 : -0.25) * h.b.w, 0) : h.b.p;
            prop(Part::House, p, h.b.yaw, pairs ? h.b.w / 2 : h.b.w, h.b.d, 3.1 * h.floors, h.style << 1);
        }
    };
    raise_all();
    // Une maison dont on n'atteint pas la porte n'a rien à faire là.
    for (int pass = 0; pass < 3; ++pass) {
        const std::vector<uint8_t> seen = reach();
        const size_t before = homes.size();
        const auto shut = [&](const House& h) {
            for (int half = 0; half < (pairs ? 2 : 1); ++half) {
                const V2 q = place(h.b.p, h.b.yaw, pairs ? (half ? 0.25 : -0.25) * h.b.w : 0, h.b.d / 2 + 1.3);
                const int i = int(std::floor(q.x + 0.5)) - kX0, j = int(std::floor(q.y + 0.5)) - kY0;
                if (i < 0 || j < 0 || i >= kNx || j >= kNy || !seen[size_t(j) * kNx + size_t(i)]) return true;
            }
            return false;
        };
        // En miroir, une maison part avec son reflet.
        const size_t step = mirror ? 2 : 1;
        std::vector<House> kept;
        for (size_t i = 0; i < homes.size(); i += step) {
            bool gone = false;
            for (size_t k = 0; k < step; ++k) gone = gone || shut(homes[i + k]);
            for (size_t k = 0; k < step && !gone; ++k) kept.push_back(homes[i + k]);
        }
        homes = kept;
        raise_all();
        if (homes.size() == before) break;
    }
    taken.clear();
    for (const Landmark* m : {&landmark, &second}) if (!m->kind.empty()) taken.push_back({m->p, m->r * 2 + 1, m->r * 2 + 1, 0});
    for (auto& s : spots) taken.push_back({place(s.p, s.yaw, 0.4, 1.4), 7, 5.6, s.yaw});
    for (auto& p : props) taken.push_back({p.p, 2.4, 2.4, p.yaw});
    for (auto& h : homes) taken.push_back(h.b);
    for (auto& p : plots) taken.push_back({place(p.p, p.yaw, 0, 1.2), p.w + 0.6, p.d + 3, p.yaw});

    // Mobilier : ce qui est petit ne bouche jamais une rue.
    const auto free_spot = [&](V2 p, double r, bool on_street) {
        const Box b{p, r * 2, r * 2, 0};
        const double level = deck(p);
        if (level < -1e8 || !inside(p, 2 + r)) return false;
        for (double a = 0; a < 6; a += 1.57) if (deck(p + polar(a, r + 0.5)) != level) return false;
        if (!on_street && !street_clear(b, 0.3)) return false;
        for (auto& r2 : ramps) if (seg_dist(p, {r2.a.x, r2.a.y}, {r2.b.x, r2.b.y}) < r2.width / 2 + r + 2) return false;
        if (aloft && (dist(p, {0, pier_root - 4}) < 13 + r || dist(p, {berth.x, -half_y + 4}) < 8 + r)) return false;
        for (auto& t : taken) if (!apart(b, t, 0.5)) return false;
        return true;
    };
    const auto hold = [&](V2 p, double r) { taken.push_back({p, r * 2, r * 2, 0}); };
    const auto both = [&](V2 p, double r, bool on_street, auto&& make) {
        if (!free_spot(p, r, on_street)) return false;
        const V2 q{p.x, -p.y};
        if (mirror && (dabs(p.y) < r + 0.5 || !free_spot(q, r, on_street))) return false;
        make(p, false); hold(p, r);
        if (mirror) { make(q, true); hold(q, r); }
        return true;
    };
    // Lampes, d'un côté puis de l'autre.
    for (auto& s : streets) for (size_t i = 0; i + 1 < s.pts.size(); ++i) {
        const V2 a = s.pts[i], b = s.pts[i + 1], dir = unit_of(b - a), n{-dir.y, dir.x};
        int side = 1;
        for (double t = lamp_step / 2; t < dist(a, b); t += lamp_step, side = -side)
            both(a + dir * t + n * (side * (s.width / 2 - 0.55)), 0.35, true, [&](V2 p, bool) { prop(Part::Lamp, p, 0, 0.3, 0.3, 3.8); });
    }
    // Le marché : des étals en couronne sur la grand-place et le long de la rue du ponton.
    if (!squares.empty()) {
        const Square& s = squares[0];
        const int n = int(kTau * s.r * 0.74 / 7.4);
        for (int k = 0; k < n; ++k) {
            const V2 p = s.p + polar(kTau * (k + 0.5) / n, s.r * 0.74);
            // Chaque rue garde une entrée de quatre mètres.
            bool gate = false;
            for (auto& r : streets) for (size_t i = 0; i + 1 < r.pts.size(); ++i) gate = gate || seg_dist(p, r.pts[i], r.pts[i + 1]) < 4.6;
            if (gate) continue;
            const int cloth = int(rng.below(4)) << 1;
            both(p, 1.9, true, [&](V2 q, bool) { prop(Part::Stall, q, facing(q, s.p), 3, 2, 2.6, cloth); });
        }
    }
    for (auto& s : squares) {
        for (int k = 0; k < 8; ++k) {
            const V2 p = s.p + polar(kTau * (k + 0.25) / 8, s.r * 0.5);
            both(p, 1.1, false, [&](V2 q, bool) {
                prop(Part::Bench, q, s.open ? facing(q, q * 2) : facing(q, s.p), pairs ? 1.4 : 2, 0.6, 0.5);
            });
        }
        for (int k = 0; k < 8; ++k) both(s.p + polar(kTau * k / 8 + 0.2, s.r * 0.93), 0.35, true, [&](V2 q, bool) { prop(Part::Lamp, q, 0, 0.3, 0.3, 3.8); });
    }
    // Caisses et tonneaux près des quais.
    for (int k = 0; k < (aloft ? 60 : 0); ++k) {
        const double a = rng.u() * kTau, away = 9 + 20 * rng.u(), yaw = rng.u() * kTau, big = rng.range(0.7, 1.2);
        const V2 at = k & 1 ? V2{0, pier_root - 8} : V2{berth.x, -half_y + 8};
        const int shape = int(rng.below(3)) << 1;
        both(at + polar(a, away), big * 0.8, false, [&](V2 q, bool) { prop(Part::Crate, q, yaw, big, big, big * 0.85, shape); });
    }
    // Les arbres prennent ce qui reste, loin des façades.
    if (!trees.empty()) for (int k = 0; k < 900; ++k) {
        const double x = rng.range(-half_x, half_x), y = rng.range(-half_y, half_y), turn = rng.u() * kTau, size = rng.range(0.55, 0.95);
        const size_t which = rng.below(uint32_t(trees.size()));
        bool crowded = false;
        for (auto& t : grove) crowded = crowded || dist({t.p.x, t.p.y}, {x, y}) < 7.5;
        for (auto& s : squares) crowded = crowded || dist(s.p, {x, y}) < s.r * 0.98;
        if (crowded) continue;
        both({x, y}, 1.7, false, [&](V2 q, bool flip) { grove.push_back({trees[which], {q.x, q.y, deck(q)}, flip ? kPi - turn : turn, size}); });
    }
}

std::vector<Check> City::prove() const {
    std::vector<Check> out;
    const std::vector<uint8_t> seen = reach();
    const auto reached = [&](V2 q) {
        const int i = int(std::floor(q.x + 0.5)) - kX0, j = int(std::floor(q.y + 0.5)) - kY0;
        for (int b = -1; b <= 1; ++b) for (int a = -1; a <= 1; ++a)
            if (i + a >= 0 && j + b >= 0 && i + a < kNx && j + b < kNy && seen[size_t(j + b) * kNx + size_t(i + a)]) return true;
        return false;
    };
    int homes = 0, shut = 0, area = 0;
    std::string lost;
    const auto need = [&](const std::string& what, V2 q) { if (!reached(q)) lost += (lost.empty() ? "" : ", ") + what; };
    for (auto& p : pieces) if (Part(p.kind) == Part::House) { ++homes; shut += !reached(place({p.x, p.y}, p.yaw, 0, p.sy / 2 + 1.3)); }
    for (auto& p : plots) need(p.id, place(p.p, p.yaw, 0, p.d / 2 + 1.6));
    for (auto& s : spots) need(s.id, place(s.p, s.yaw, 0, 2.4));
    for (auto& s : squares) need(s.id, s.p + polar(1.1, s.r * 0.6));
    if (aloft) for (int s = -1; s <= 1; s += 2) need(s < 0 ? "nacelle arrière" : "nacelle avant", {s * (pier_width / 2 - 1), lift.y});
    if (aloft) { need("ponton", {0, pier_reach - 2}); need("barque", {berth.x, berth.y + 9.5}); }
    if (has_door) need("porte", door - V2{4, 0});
    for (auto& r : ramps) need("rampe", {mix(r.a.x, r.b.x, 1.08), mix(r.a.y, r.b.y, 1.08)});
    // Les terrains tiennent entiers sur le plateau, à plat, sans se toucher.
    int misplaced = 0;
    for (size_t i = 0; i < plots.size(); ++i) {
        const Plot& p = plots[i];
        for (double u : {-0.5, 0.0, 0.5}) for (double v : {-0.5, 0.0, 0.5}) { const V2 q = place(p.p, p.yaw, u * p.w, v * p.d); if (!inside(q, 1.2) || deck(q) != p.z) { misplaced += 1; } }
        for (size_t k = 0; k < i; ++k) misplaced += !apart({p.p, p.w, p.d, p.yaw}, {plots[k].p, plots[k].w, plots[k].d, plots[k].yaw}, 1);
        misplaced += !street_clear({p.p, p.w, p.d, p.yaw}, 0);
        // Le portail donne sur la chaussée, pas derrière une rangée de maisons.
        const V2 gate = place(p.p, p.yaw, 0, p.d / 2);
        double away = 1e9;
        for (auto& s : streets) for (size_t k = 0; k + 1 < s.pts.size(); ++k) away = dmin(away, seg_dist(gate, s.pts[k], s.pts[k + 1]) - s.width / 2);
        misplaced += away > 3;
    }
    for (size_t k = 0; k < seen.size(); ++k) area += seen[k];
    char line[220];
    std::snprintf(line, sizeof line, "%s : tout s'atteint à pied depuis la grand-place%s%.120s", name.c_str(), lost.empty() ? "" : ", sauf ", lost.c_str());
    out.push_back({id + "_reach", line, lost.empty(), double(lost.size())});
    std::snprintf(line, sizeof line, "%s : %d maisons, toutes ouvertes sur une rue", name.c_str(), homes);
    out.push_back({id + "_homes", line, shut == 0 && homes >= 40, double(shut)});
    std::snprintf(line, sizeof line, "%s : %d terrains à plat, entiers, portail sur la rue", name.c_str(), int(plots.size()));
    if (aloft) out.push_back({id + "_plots", line, misplaced == 0 && plots.size() >= 6, double(misplaced)});
    std::snprintf(line, sizeof line, "%s : %d m² où marcher", name.c_str(), area);
    out.push_back({id + "_space", line, area > (aloft ? 40000 : 15000), double(area)});
    return out;
}

namespace {
// Deux fois le même identifiant dans une liste : l'un des deux serait construit en trop, sans que rien ne le montre.
template <class List> bool twice(const List& list, const std::string& id) {
    for (auto& v : list) if (v.id == id) return true;
    return false;
}
}  // namespace

bool load_city(const Json& j, const Json& plots, City& c, std::string& error) {
    c.id = j["id"].str(); c.zone = j["zone"].str(); c.plan = j["plan"].str();
    const Fields f{"cities.json : " + (c.id.empty() ? std::string("ville sans identifiant") : c.id), error};
    if (c.id.empty() || c.zone.empty()) return f.refuse("id et zone sont attendus");
    const Json &shape = j["outline"], &rule = j["homes"], &up = j["upper"];
    if (!f.only(j, {"id", "zone", "name", "plan", "note", "outline", "upper", "homes", "lamp_step_m", "trees", "squares", "streets", "ramps", "landmark", "second", "door", "door_leads_to", "spots", "props", "plots"}) ||
        !f.only(shape, {"half_m", "power"}) || !f.only(rule, {"width_m", "depth_m", "floors", "gap_m", "setback_m", "pairs", "mirror"}) || (c.aloft ? !f.only(up, {"z_m", "rect_m"}) : j.find("upper") != nullptr && !f.refuse("upper : seule la ville d'un Titan a une terrasse")) ||
        !f.list(j, "trees", 0, 16) || !f.list(j, "squares", 1, 64) || !f.list(j, "streets", 1, 200) || !f.list(j, "ramps", 0, 64) || !f.list(j, "spots", 0, 200) || !f.list(j, "props", 0, 1000) || !f.list(j, "plots", 0, 200)) return false;
    // Le plateau doit tenir dans la grille d'un mètre qui prouve les trajets à pied.
    if (!f.pair(shape, "half_m", 40, kX0 + kNx - 2, c.half_x, c.half_y) || !f.number(shape, "power", 2, 12, c.power)) return false;
    if (c.half_y > -kY0 - 2) return f.refuse("half_m : ville trop large");
    const auto at = [&](const Json& v, const char* key, V2& out) { return f.point(v, key, c.half_x, c.half_y, out); };
    if (c.aloft) {
        const Json& r = up["rect_m"];
        double v[4];
        if (!f.number(up, "z_m", 0, 40, c.upper) || !f.row(r, "rect_m : quatre nombres", {{-400, 400}, {-400, 400}, {-400, 400}, {-400, 400}}, v)) return false;
        c.ux0 = v[0]; c.ux1 = v[1]; c.uy0 = v[2]; c.uy1 = v[3];
        if (c.ux0 >= c.ux1 || c.uy0 >= c.uy1) return f.refuse("rect_m : la terrasse est à l'envers");
    }
    // Ces nombres font avancer les boucles qui posent les maisons et les lampes.
    double f0, f1;
    if (!f.range(rule, "width_m", 3, 30, c.w_lo, c.w_hi) || !f.range(rule, "depth_m", 3, 30, c.d_lo, c.d_hi) || !f.range(rule, "floors", 1, 6, f0, f1) ||
        !f.number(rule, "gap_m", 0.3, 20, c.gap) || !f.number(rule, "setback_m", 0, 10, c.setback) || !f.number(j, "lamp_step_m", 4, 200, c.lamp_step)) return false;
    c.floors_lo = int(f0); c.floors_hi = int(f1);
    if (!f.flag(rule, "pairs", c.pairs) || !f.flag(rule, "mirror", c.mirror)) return false;
    for (auto& t : j["trees"].items) c.trees.push_back(t.str());
    for (auto& s : j["squares"].items) {
        Square q; q.id = s["id"].str(); q.name = s["name"].str();
        if (!f.only(s, {"id", "name", "p", "r_m", "open", "note"}) || !f.flag(s, "open", q.open) || !at(s["p"], "p", q.p) || !f.number(s, "r_m", 6, 80, q.r)) return false;
        if (q.id.empty() || twice(c.squares, q.id)) return f.refuse("place sans identifiant, ou en double : " + q.id);
        c.squares.push_back(q);
    }
    for (auto& s : j["streets"].items) {
        Street q; q.id = s["id"].str(); q.name = s["name"].str();
        if (!f.only(s, {"id", "name", "width_m", "points", "note"}) || !f.number(s, "width_m", 3, 30, q.width) || !f.list(s, "points", 2, 400)) return false;
        for (auto& p : s["points"].items) { V2 v; if (!at(p, "points", v)) return false; q.pts.push_back(v); }
        if (q.pts.size() < 2) return f.refuse("rue sans longueur : " + q.id);
        if (q.id.empty() || twice(c.streets, q.id)) return f.refuse("rue sans identifiant, ou en double : " + q.id);
        c.streets.push_back(q);
    }
    for (auto& s : j["ramps"].items) {
        Ramp q;
        if (!f.only(s, {"a", "b", "width_m", "stairs", "note"}) || !f.flag(s, "stairs", q.stairs) || !f.number(s, "width_m", 2, 30, q.width)) return false;
        for (int e = 0; e < 2; ++e) {
            double v[3];
            if (!f.row(s[e ? "b" : "a"], "rampe : trois nombres par bout", {{-c.half_x, c.half_x}, {-c.half_y, c.half_y}, {0, 40}}, v)) return false;
            (e ? q.b : q.a) = {v[0], v[1], v[2]};
        }
        const double run = dist({q.a.x, q.a.y}, {q.b.x, q.b.y});
        if (run < 1 || dabs(q.b.z - q.a.z) / run > 0.62) return f.refuse("rampe trop raide");
        c.ramps.push_back(q);
    }
    for (auto& s : j["spots"].items) {
        Spot q; q.id = s["id"].str(); q.name = s["name"].str();
        if (!f.only(s, {"id", "name", "p", "yaw_deg", "note"}) || !at(s["p"], "p", q.p) || !f.yaw(s, "yaw_deg", q.yaw)) return false;
        if (q.id.empty() || twice(c.spots, q.id)) return f.refuse("guichet sans identifiant, ou en double : " + q.id);
        c.spots.push_back(q);
    }
    for (auto& s : j["props"].items) {
        Prop q; q.kind = 255;
        for (size_t k = 0; k < kPartCount; ++k) if (s["part"].str() == kPartNames[k]) q.kind = uint8_t(k);
        if (q.kind == 255) return f.refuse("objet inconnu : " + s["part"].str());
        if (!f.only(s, {"part", "p", "yaw_deg", "why", "note"}) || !at(s["p"], "p", q.p) || !f.yaw(s, "yaw_deg", q.yaw)) return false;
        c.props.push_back(q);
    }
    const auto monument = [&](const Json& m, Landmark& k) {
        k.kind = m["kind"].str(); k.name = m["name"].str();
        return m.kind == Json::Null || (f.only(m, {"kind", "name", "p", "r_m", "h_m", "note"}) && !k.kind.empty() && at(m["p"], "p", k.p) && f.number(m, "r_m", 1, 40, k.r) && f.number(m, "h_m", 2, 150, k.h));
    };
    if (!monument(j["landmark"], c.landmark) || !monument(j["second"], c.second)) return f.refuse("landmark ou second : kind, p, r_m et h_m sont attendus");
    c.has_door = j.find("door") && j["door"].kind == Json::Array;
    if (c.has_door && !at(j["door"], "door", c.door)) return false;
    for (auto& s : j["plots"].items) {
        Plot p;
        p.id = s["id"].str();
        const Json* row = nullptr;
        for (auto& r : plots["records"].items) if (r["id"].str() == p.id && r["zone_id"].str() == c.zone) row = &r;
        if (!row) return f.refuse("terrain inconnu : " + p.id);
        if (twice(c.plots, p.id)) return f.refuse("terrain en double : " + p.id);
        p.type = (*row)["type"].str();
        if (!f.only(s, {"id", "p", "yaw_deg", "note"}) || !at(s["p"], "p", p.p) || !f.yaw(s, "yaw_deg", p.yaw) || !f.number(*row, "width_m", 4, 200, p.w) || !f.number(*row, "depth_m", 4, 200, p.d)) return false;
        p.z = c.deck(p.p);
        c.plots.push_back(p);
    }
    // Aucun terrain de la ville ne doit manquer au plan.
    for (auto& r : plots["records"].items) if (r["zone_id"].str() == c.zone && !twice(c.plots, r["id"].str())) return f.refuse("terrain sans place : " + r["id"].str());
    return !c.squares.empty() && !c.streets.empty() ? true : f.refuse("ni place ni rue");
}

// Un plan par Titan et un Titan par plan : ni oubli, ni doublon, ni zone échangée.
bool load_cities(const Json& table, const Json& plots, const Ronde& ronde, std::vector<City>& out, std::string& error) {
    const Fields book{"cities.json", error};
    if (!book.only(table, {"schema_version", "status", "note", "axes", "cities", "villages"}) || !book.list(table, "cities", 1, 16) || !book.list(table, "villages", 1, 16)) return false;
    for (auto& j : table["cities"].items) {
        City c;
        const std::string& id = j["id"].str();
        const Walker* titan = nullptr;
        for (auto& w : ronde.walkers) if (w.city == id) titan = &w;
        if (!titan) { error = "cities.json : aucun Titan ne porte « " + id + " »"; return false; }
        if (twice(out, id)) { error = "cities.json : " + id + ", ville en double"; return false; }
        c.name = titan->name;
        c.pier_root = ronde.pier_root; c.pier_reach = ronde.pier_reach; c.pier_width = ronde.pier_width; c.lift = ronde.lift; c.berth = ronde.berth;
        if (!load_city(j, plots, c, error)) return false;
        if (c.zone != titan->zone) { error = "cities.json : " + id + ", zone " + c.zone + " au lieu de " + titan->zone; return false; }
        out.push_back(std::move(c));
    }
    for (auto& w : ronde.walkers) if (!twice(out, w.city)) { error = "cities.json : " + w.city + ", aucun plan"; return false; }
    return true;
}

std::string describe(const std::vector<City>& cities) {
    std::string o = "[";
    for (size_t n = 0; n < cities.size(); ++n) {
        const City& c = cities[n];
        o += n ? ",\n{\"id\":" : "\n{\"id\":"; quote(o, c.id); o += ",\"zone\":"; quote(o, c.zone); o += ",\"name\":"; quote(o, c.name);
        put(o, ",\"half_m\":[%g,%g],\"power\":%g,\"upper\":{\"z_m\":%g,\"rect_m\":[%g,%g,%g,%g]},\n\"outline\":[", c.half_x, c.half_y, c.power, c.upper, c.ux0, c.ux1, c.uy0, c.uy1);
        const std::vector<V2> rim = c.outline(144);
        for (size_t i = 0; i < rim.size(); ++i) put(o, "%s[%.2f,%.2f]", i ? "," : "", rim[i].x, rim[i].y);
        o += "],\n\"squares\":[";
        for (size_t i = 0; i < c.squares.size(); ++i) { o += i ? ",{\"id\":" : "{\"id\":"; quote(o, c.squares[i].id); o += ",\"name\":"; quote(o, c.squares[i].name); put(o, ",\"p\":[%g,%g,%g],\"r_m\":%g,\"open\":%s}", c.squares[i].p.x, c.squares[i].p.y, c.deck(c.squares[i].p), c.squares[i].r, c.squares[i].open ? "true" : "false"); }
        o += "],\n\"streets\":[";
        for (size_t i = 0; i < c.streets.size(); ++i) {
            const Street& s = c.streets[i];
            o += i ? ",{\"id\":" : "{\"id\":"; quote(o, s.id); o += ",\"name\":"; quote(o, s.name); put(o, ",\"width_m\":%g,\"points\":[", s.width);
            for (size_t k = 0; k < s.pts.size(); ++k) put(o, "%s[%g,%g]", k ? "," : "", s.pts[k].x, s.pts[k].y);
            o += "]}";
        }
        o += "],\n\"ramps\":[";
        for (size_t i = 0; i < c.ramps.size(); ++i) { const Ramp& r = c.ramps[i]; put(o, "%s{\"a\":[%g,%g,%g],\"b\":[%g,%g,%g],\"width_m\":%g,\"stairs\":%s}", i ? "," : "", r.a.x, r.a.y, r.a.z, r.b.x, r.b.y, r.b.z, r.width, r.stairs ? "true" : "false"); }
        o += "],\n\"spots\":[";
        for (size_t i = 0; i < c.spots.size(); ++i) { o += i ? ",{\"id\":" : "{\"id\":"; quote(o, c.spots[i].id); o += ",\"name\":"; quote(o, c.spots[i].name); put(o, ",\"p\":[%.2f,%.2f,%g],\"yaw_deg\":%.1f}", c.spots[i].p.x, c.spots[i].p.y, c.deck(c.spots[i].p), degrees(c.spots[i].yaw)); }
        o += "],\n\"landmarks\":[";
        bool first = true;
        for (const Landmark* m : {&c.landmark, &c.second}) if (!m->kind.empty()) { o += first ? "{\"kind\":" : ",{\"kind\":"; first = false; quote(o, m->kind); o += ",\"name\":"; quote(o, m->name); put(o, ",\"p\":[%g,%g,%g],\"r_m\":%g,\"h_m\":%g}", m->p.x, m->p.y, c.deck(m->p), m->r, m->h); }
        o += "],\n\"door\":";
        if (c.has_door) put(o, "[%g,%g]", c.door.x, c.door.y); else o += "null";
        put(o, ",\"pier\":{\"root_m\":%g,\"reach_m\":%g,\"width_m\":%g,\"lifts\":[[%g,%g],[%g,%g]]},\"berth\":[%g,%g],\n\"plots\":[", c.pier_root, c.pier_reach, c.pier_width, c.lift.x, c.lift.y, -c.lift.x, c.lift.y, c.berth.x, c.berth.y);
        for (size_t i = 0; i < c.plots.size(); ++i) { const Plot& p = c.plots[i]; o += i ? ",{\"id\":" : "{\"id\":"; quote(o, p.id); o += ",\"type\":"; quote(o, p.type); put(o, ",\"p\":[%.2f,%.2f,%g],\"yaw_deg\":%.1f,\"width_m\":%g,\"depth_m\":%g}", p.p.x, p.p.y, p.z, degrees(p.yaw), p.w, p.d); }
        o += "],\n\"gates\":[";
        const std::vector<City::Gate> gates = c.gates();
        for (size_t i = 0; i < gates.size(); ++i) put(o, "%s{\"id\":\"%s\",\"opens\":\"%s\",\"a\":[%g,%g],\"b\":[%g,%g]}", i ? "," : "", gates[i].id, gates[i].opens, gates[i].a.x, gates[i].a.y, gates[i].b.x, gates[i].b.y);
        o += "],\n\"pieces\":"; put_pieces(o, c.pieces);
        o += ",\n\"trees\":[";
        for (size_t i = 0; i < c.grove.size(); ++i) { const CityTree& t = c.grove[i]; o += i ? ",{\"species\":" : "{\"species\":"; quote(o, t.species); put(o, ",\"p\":[%.2f,%.2f,%g],\"yaw_deg\":%.1f,\"scale\":%.2f}", t.p.x, t.p.y, t.p.z, degrees(t.yaw), t.scale); }
        o += "],\n\"edges\":[";
        const std::vector<City::Edge> e = c.edges();
        for (size_t i = 0; i < e.size(); ++i) put(o, "%s[%.2f,%.2f,%.2f,%.2f,%.2f,%.2f]", i ? "," : "", e[i].a.x, e[i].a.y, e[i].a.z, e[i].b.x, e[i].b.y, e[i].b.z);
        o += "]}";
    }
    return o + "\n]\n";
}

}  // namespace aelyra::world
