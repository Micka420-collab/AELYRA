// La ville haute : lecture de la table, réservation du sol, puis construction. Tout ce qui porte un pas passe par des voies
// (`lanes`) que la preuve de marche parcourt : une terrasse sans escalier praticable fait refuser la carte.
#include "quarter.h"

#include <algorithm>

#include "fields.h"
#include "text.h"
#include "world.h"

namespace aelyra::world {
namespace {

int part_named(const std::string& name) {
    for (size_t i = 0; i < kPartCount; ++i) if (name == kPartNames[i]) return int(i);
    return -1;
}

// Un rectangle au sol, tourné.
struct Box {
    V2 p;
    double hx = 0, hy = 0, s = 0, c = 1;
    bool deck = false;  // un quai de bois : on y pose des choses, pas une maison
    Box(V2 at, double yaw, double w, double d, bool open = false) : p(at), hx(w / 2), hy(d / 2), deck(open) { sincos(yaw, s, c); }
    bool has(V2 q, double margin) const { const V2 v = q - p; return dabs(v.x * c + v.y * s) < hx + margin && dabs(v.y * c - v.x * s) < hy + margin; }
    V2 at(double u, double v) const { return {p.x + u * hx * c - v * hy * s, p.y + u * hx * s + v * hy * c}; }
    double reach() const { return hypot2(hx, hy); }
};
struct Disc { V2 p; double r = 0; };
V2 heading(double a) { double s, c; sincos(a, s, c); return {c, s}; }

class Yard {
public:
    Town town;

    Yard(const World& w, const Quarter& q, std::vector<Box>& used, const std::vector<Disc>& shut, std::vector<std::vector<V3>>& lanes, std::vector<Planted>& planted)
        : rng_(key(w.seed, 760, int64_t(q.p.x * 8), int64_t(q.p.y * 8))), w_(w), used_(used), shut_(shut), lanes_(lanes), planted_(planted) {
        town.id = q.id; town.zone = q.zone; town.p = q.p; town.r = q.r;
    }

    void put(Part k, V2 p, double z, double yaw, double sx, double sy, double sz, int variant = 0) {
        Piece o;
        o.kind = uint8_t(k); o.variant = uint8_t(variant);
        o.x = float(p.x); o.y = float(p.y); o.z = float(z); o.yaw = float(yaw); o.sx = float(sx); o.sy = float(sy); o.sz = float(sz);
        town.pieces.push_back(o);
    }

    void item(const Quarter::Item& i) {
        double z = i.z;
        if (z < -1e8) {
            // Sans altitude donnée, le sol décide : un tiers au-dessus du coin le plus bas, le reste s'enfonce dans la pente.
            const Box b(i.at, i.yaw, i.sx, i.sy);
            double lo = 1e9, hi = -1e9;
            for (int v = -1; v <= 1; ++v) for (int u = -1; u <= 1; ++u) { const V2 q = b.at(u, v); const double h = w_.height(q.x, q.y); lo = dmin(lo, h); hi = dmax(hi, h); }
            z = mix(lo, hi, 0.35);
        }
        put(Part(i.part), i.at, z + i.lift, i.yaw, i.sx, i.sy, i.sz, i.variant);
    }

    void street(const Quarter::Street& t, const HouseStyle& style) {
        const Path* path = nullptr;
        for (auto& p : w_.paths) if (p.id == t.path) path = &p;
        if (!path || path->pts.size() < 3) return;
        std::vector<double> along{0};
        for (size_t i = 1; i < path->pts.size(); ++i) along.push_back(along.back() + dist({path->pts[i].x, path->pts[i].y}, {path->pts[i - 1].x, path->pts[i - 1].y}));
        auto on = [&](double m) {
            size_t i = 0;
            while (i + 2 < along.size() && along[i + 1] < m) ++i;
            return mix3(path->pts[i], path->pts[i + 1], sat((m - along[i]) / dmax(1e-6, along[i + 1] - along[i])));
        };
        const double from = clamp(t.from, 0, along.back()), to = t.to > 0 ? dmin(t.to, along.back()) : along.back();
        for (int side = -1; side <= 1; side += 2) {
            if (t.side && t.side != side) continue;
            row(style, from, to, 0.5 * path->width + 0.7, false, [&](double m) {
                const V3 a = on(m - 5), b = on(m + 5), p = on(m);
                const V2 dir = unit_of({b.x - a.x, b.y - a.y}), out{-dir.y * side, dir.x * side};
                return Front{V2{p.x, p.y} + out * (0.5 * path->width + t.setback), datan2(-out.y, -out.x), p.z + 0.1};
            });
        }
        // Lanternes tendues d'une maison à l'autre.
        for (double m = from + 14; m < to - 8; m += 24) {
            const V3 p = on(m), a = on(m - 3), b = on(m + 3);
            const V2 dir = unit_of({b.x - a.x, b.y - a.y}), l{-dir.y, dir.x};
            const double wide = path->width + 2 * t.setback + 1.2;
            const V2 q{p.x, p.y};
            bool both = true;
            for (int s = -1; s <= 1; s += 2) { bool held = false; for (auto& o : used_) held = held || o.has(q + l * (s * (0.5 * wide + 1.2)), 0); both = both && held; }
            if (both) put(Part::Garland, q, p.z + 6.6, datan2(l.y, l.x), wide, 1, 1.1);
        }
    }

    // Les murs, les dallages, les escaliers et les passages d'abord ; les maisons prennent ensuite la place qui reste.
    void terrace(const Quarter::Terrace& t, const std::vector<HouseStyle>& styles) {
        const Rim& rim = w_.recipe.hull.rim;
        std::vector<double> tops;
        for (size_t k = 0; k < t.levels.size(); ++k) {
            const Quarter::Level& l = t.levels[k];
            const bool first = k == 0;
            const double under = first ? 0 : tops[k - 1], walk = front_walk(l);
            const int n = std::max(1, int(dist(rim.at(t.s0, l.d), rim.at(t.s1, l.d)) / 21 + 0.5));
            auto s_of = [&](double i) { return mix(t.s0, t.s1, i / n); };
            double top = l.z;
            if (top < -1e8) for (int i = 0; i <= 2 * n; ++i) { const V2 q = rim.at(s_of(0.5 * i), l.d + l.depth - 1.5); top = dmax(top, w_.height(q.x, q.y) - 0.3); }
            tops.push_back(top);
            // L'escalier qui monte du palier d'en dessous s'adosse à ce mur ; il décide où le parapet s'ouvre.
            Stair stair;
            if (!first) {
                stair = climb(rim, t, l, under, top);
                const double before = t.levels[k - 1].d + front_walk(t.levels[k - 1]);
                if (stair.ok) {
                    // Un passage reste ouvert entre les maisons, du garde-corps au pied des marches.
                    const V3 foot = stair.way.front();
                    const V2 a{foot.x, foot.y}, c = a + stair.out * dmax(0, l.d - before - stair.deep);
                    lanes_.push_back({v3(c, under), foot});
                    lanes_.push_back(stair.way);
                    used_.push_back(Box((a + c) * 0.5, datan2(stair.out.y, stair.out.x), dist(a, c) + 2, 4.2));
                } else {
                    const V2 q = rim.at(clamp(l.stair, t.s0, t.s1), l.d);
                    lanes_.push_back({v3(q + unit_of(rim.at(l.stair, l.d - 4) - q) * 3, under), v3(q, top)});  // la preuve de marche dira où
                }
            }
            std::vector<Span> spans;
            for (int i = 0; i < n; ++i) {
                const V2 a = rim.at(s_of(i), l.d), b = rim.at(s_of(i + 1), l.d), e = unit_of(b - a), f = heading(rim.facing(s_of(i + 0.5)));
                V2 out{e.y, -e.x};
                if (out.x * f.x + out.y * f.y < 0) out = out * -1;
                spans.push_back({s_of(i), s_of(i + 1), (a + b) * 0.5, b - a, out});
            }
            // Là où le mur rentre, deux pans s'écartent vers l'arrière : on les élargit pour que le dallage reste fermé.
            auto open = [&](size_t i, size_t j) { const V2 e = unit_of(spans[i].chord), v = spans[i].out - spans[j].out; return dmax(0, 0.5 * l.depth * (v.x * e.x + v.y * e.y)) + 0.03; };
            for (size_t i = 0; i < spans.size(); ++i) {
                const Span& span = spans[i];
                const V2 e = unit_of(span.chord), out = span.out, half = span.chord * 0.5;
                const double fore = i + 1 < spans.size() ? open(i, i + 1) : 0.03, aft = i ? open(i - 1, i) : 0.03;
                const V2 m = span.mid + e * (0.5 * (fore - aft));
                double foot = first ? 1e9 : under - 0.6;
                for (V2 q : {span.mid - half, span.mid, span.mid + half}) foot = dmin(foot, w_.height(q.x, q.y) - 2);
                const double yaw = datan2(out.y, out.x) - kPi / 2, wide = hypot2(span.chord.x, span.chord.y) + fore + aft;
                const V2 centre = m - out * (l.depth / 2);
                int variant = 2 | 4 | (rng_.chance(0.66) && top - foot > 18 ? 8 : 0);  // un mur sur trois s'ouvre d'une seule grande niche
                if (stair.ok && Box(centre, yaw, wide, l.depth + 2).has(stair.top, 1.8)) variant |= 16;  // sans parapet : on arrive ici
                // Un pan sur deux est 15 mm plus bas : là où ils se recouvrent, aucun scintillement.
                put(Part::Rampart, centre, foot, yaw, wide, l.depth, top - foot - (i & 1 ? 0.015 : 0), variant);
                if (variant & 16) {
                    // Le garde-corps reprend de part et d'autre du passage.
                    const V2 along = heading(yaw);
                    const double door = (stair.top - m).x * along.x + (stair.top - m).y * along.y;
                    const double lo = -wide / 2, hi = wide / 2, l0 = door - 2.1, l1 = door + 2.1;
                    if (l0 - lo > 1.5) put(Part::Parapet, m - out * 0.35 + along * ((lo + l0) / 2), top, yaw, l0 - lo, 0.5, 1.1);
                    if (hi - l1 > 1.5) put(Part::Parapet, m - out * 0.35 + along * ((l1 + hi) / 2), top, yaw, hi - l1, 0.5, 1.1);
                }
            }
            // Une voie longe le garde-corps d'un bout à l'autre.
            std::vector<V3> lane;
            for (int i = 0; i <= 4 * n; ++i) { const V2 q = rim.at(clamp(s_of(0.25 * i), t.s0 + 3, t.s1 - 3), l.d + walk); lane.push_back({q.x, q.y, top}); }
            lanes_.push_back(lane);
            if (k + 1 == t.levels.size()) leave(t, spans, l.depth, walk, top);
        }
        for (size_t k = 0; k < t.levels.size(); ++k) {
            const Quarter::Level& l = t.levels[k];
            for (auto& r : l.rows) {
                row(styles[size_t(r.style)], r.s0 < 0 ? t.s0 + 1.5 : r.s0, r.s1 < 0 ? t.s1 - 1.5 : r.s1, 5, true, [&](double s) { return Front{rim.at(s, l.d + r.at), rim.facing(s), tops[k]}; });
            }
        }
    }

    // Une volée de marches entre deux points donnés.
    void flight(const Quarter::Link& l) {
        V3 a = v3(l.a, l.za > -1e8 ? l.za : w_.height(l.a.x, l.a.y)), b = v3(l.b, l.zb > -1e8 ? l.zb : w_.height(l.b.x, l.b.y));
        if (a.z > b.z) std::swap(a, b);
        const V2 p{a.x, a.y}, q{b.x, b.y}, dir = unit_of(q - p);
        const double run = dist(p, q), yaw = datan2(dir.y, dir.x);
        put(Part::Steps, (p + q) * 0.5, a.z, yaw, run, l.width, b.z - a.z, l.stone ? 0 : 2);
        used_.push_back(Box((p + q) * 0.5, yaw, run + 5, l.width + 1));
        lanes_.push_back({v3(p - dir * 1.6, a.z), a, b, v3(q + dir * 1.6, b.z)});
    }

    // Un quai de bois vit : lanternes au bord, caisses et étals entre les passages, un fanion au coin.
    void dress(const Quarter::Item& i) {
        const Box all(i.at, i.yaw, i.sx, i.sy);
        auto spot = [&](double x, double y) { return all.at(x / all.hx, y / all.hy); };
        auto prop = [&](Part k, double x, double y, double turn, double sx, double sy, double sz, int variant, double room) {
            const V2 p = spot(x, y);
            const Box b(p, i.yaw + turn, sx + room, sy + room);
            if (blocked(b)) return false;
            for (auto& d : decks_) if (d.z > i.z + 0.5 && d.box.has(p, 1)) return false;   // rien sous un quai plus haut
            put(k, p, i.z, i.yaw + turn, sx, sy, sz, variant);
            used_.push_back(b);
            return true;
        };
        const double x1 = all.hx - 0.7, y1 = all.hy - 0.7;
        const int nx = std::max(1, int(2 * x1 / 9 + 0.5)), ny = std::max(1, int(2 * y1 / 9 + 0.5));
        for (int k = 0; k <= nx; ++k) for (int s = -1; s <= 1; s += 2) prop(Part::Lamp, -x1 + 2 * x1 * k / nx, s * y1, s > 0 ? -kPi / 2 : kPi / 2, 0.3, 0.3, 3.4, 0, 0.2);
        for (int k = 1; k < ny; ++k) for (int s = -1; s <= 1; s += 2) prop(Part::Lamp, s * x1, -y1 + 2 * y1 * k / ny, s > 0 ? kPi : 0, 0.3, 0.3, 3.4, 0, 0.2);
        const double tall = rng_.range(11, 15), side = rng_.chance(0.5) ? 1 : -1;
        prop(Part::Pennant, side * (all.hx - 1.8), all.hy - 1.8, 0.4, 0.42 * tall, 0.4, tall, 0, 0);
        const int stalls = int(i.sx * i.sy / 420), heaps = std::max(2, int(i.sx * i.sy / 110));
        for (int k = 0, guard = 0; k < stalls && guard < 40; ++guard) {
            const double x = rng_.range(-0.8, 0.8) * all.hx, y = rng_.range(-0.6, 0.6) * all.hy;
            const int cloth = int(rng_.below(4)) << 1, turn = int(rng_.below(4));
            k += prop(Part::Stall, x, y, turn * kPi / 2, 3.2, 2.2, 2.7, cloth, 1.4);
        }
        for (int k = 0, guard = 0; k < heaps && guard < 80; ++guard) {
            const double x = rng_.range(-0.92, 0.92) * all.hx, y = rng_.range(-0.88, 0.88) * all.hy, big = rng_.range(0.7, 1.15), turn = rng_.u() * kTau;
            const int shape = int(rng_.below(3)) << 1, more = int(rng_.below(3));
            if (!prop(Part::Crate, x, y, turn, big, big, 0.92 * big, shape, 0.3)) continue;
            ++k;
            for (int m = 0; m < more; ++m) {
                const double a = turn + m * 2.1 + 0.6, less = big * rng_.range(0.6, 0.9);
                const int kind = int(rng_.below(3)) << 1;
                prop(Part::Crate, x + 1.25 * big * dcos(a), y + 1.25 * big * dsin(a), a, less, less, 0.9 * less, kind, 0.05);
            }
        }
    }
    void dress_decks(const std::vector<Quarter::Item>& items) {
        for (auto& i : items) if (Part(i.part) == Part::Stage) decks_.push_back({Box(i.at, i.yaw, i.sx, i.sy), i.z});
        for (auto& i : items) if (Part(i.part) == Part::Stage && i.z > -1e8) dress(i);
    }

    void tree(const Quarter::Tree& t) {
        const double z = t.lift > -1e8 ? t.lift : w_.height(t.at.x, t.at.y);
        planted_.push_back({t.plant, {t.at.x, t.at.y, z - 0.15}, t.yaw, t.scale});
    }

private:
    struct Front { V2 p; double face = 0, z = 0; };   // le milieu d'une façade, et la direction qu'elle regarde
    struct Stair { bool ok = false; V2 top, out; double deep = 0; std::vector<V3> way; };  // deep : du mur au pied des marches
    struct Span { double s0 = 0, s1 = 0; V2 mid, chord, out; };                            // un pan droit du mur

    static double front_walk(const Quarter::Level& l) { return 0.5 * (l.rows.empty() ? dmin(6, l.depth * 0.5) : l.rows[0].at) + 0.4; }

    // La sortie vers la rue : on cherche, en partant de l'endroit voulu, là où le sol derrière le dernier palier se laisse
    // marcher dans les deux sens. S'il est plus bas que le dallage, quelques marches le rattrapent.
    void leave(const Quarter::Terrace& t, const std::vector<Span>& spans, double depth, double walk, double top) {
        constexpr double wide = 3.4, grade = 0.55;
        struct Exit { double cost = 1e18, run = 0, foot = 0; V2 edge, out; std::vector<V3> way; } best;
        for (int k = 0; k < 80; ++k) {
            const double s = t.access + (k & 1 ? 1 : -1) * ((k + 1) / 2) * 3.0;
            if (s < t.s0 + 4 || s > t.s1 - 4) continue;
            for (auto& span : spans) {
                if (s < span.s0 || s >= span.s1) continue;
                Exit e;
                e.out = span.out;
                const V2 front = span.mid + span.chord * ((s - span.s0) / (span.s1 - span.s0) - 0.5);
                e.edge = front - e.out * depth;
                auto back = [&](double d) { return e.edge - e.out * d; };
                auto ground = [&](V2 q) { return w_.height(q.x, q.y); };
                bool met = false;
                for (; e.run <= 26 && !met; e.run += 0.25) met = ground(back(e.run + 0.3)) >= top - 0.12 - grade * e.run;
                if (!met) continue;
                if (ground(back(0.3)) > top + 0.5) continue;                 // un talus dépasse déjà le dallage
                e.foot = ground(back(e.run + 0.3));
                if (top - e.foot < 0.5) e.run = 0;
                const V2 start = back(e.run + 1.2), road = w_.nearest_road(start), go = road - start;
                const double far = hypot2(go.x, go.y);
                double steep = 0, last = e.run > 0 ? e.foot : top;
                e.way = {v3(front - e.out * walk, top), v3(e.edge, top)};
                if (e.run > 0) e.way.push_back(v3(back(e.run), e.foot));
                const int n = std::max(1, int(far / 0.5));
                for (int i = 0; i <= n; ++i) {
                    const V2 q = start + go * (double(i) / n);
                    const double z = ground(q);
                    if (i) steep = dmax(steep, dabs(z - last));
                    else steep = dmax(steep, dabs(z - last) - 0.3);
                    last = z;
                    if (i % 6 == 0 || i == n) e.way.push_back(v3(q, z));
                }
                if (steep > 0.52 || far > 90) continue;
                if (blocked(Box((back(0) + back(e.run + 1.2)) * 0.5, datan2(e.out.y, e.out.x), e.run + 1.2, wide + 0.8)) || (far > 1 && blocked(Box(start + go * 0.5, datan2(go.y, go.x), far, 3)))) continue;
                e.cost = 0.4 * e.run + 0.12 * far + 0.10 * dabs(s - t.access) + 20 * dmax(0, steep - 0.3);
                if (e.cost < best.cost) best = e;
            }
        }
        if (best.way.empty()) {
            const V2 a = spans[0].mid, b = w_.nearest_road(a - spans[0].out * (depth + 2));
            lanes_.push_back({v3(a, top), v3(b, w_.height(b.x, b.y))});      // la preuve de marche refusera la carte à cet endroit
            return;
        }
        if (best.run > 0) {
            const V2 mid = best.edge - best.out * (best.run / 2);
            double low = best.foot;
            for (int i = 0; i <= 8; ++i) for (int j = -1; j <= 1; ++j) {
                const V2 q = best.edge - best.out * (best.run * i / 8.0) + V2{best.out.y, -best.out.x} * (j * wide / 2);
                low = dmin(low, w_.height(q.x, q.y));
            }
            put(Part::Steps, mid, best.foot, datan2(best.out.y, best.out.x), best.run, wide, top - best.foot);
            if (low < best.foot - 1.2) put(Part::Rampart, mid, low - 1, datan2(best.out.y, best.out.x) - kPi / 2, wide + 0.6, best.run, best.foot - low + 0.95, 16);
        }
        lanes_.push_back(best.way);
        const V2 a{best.way[0].x, best.way[0].y}, start{best.way[size_t(best.run > 0 ? 3 : 2)].x, best.way[size_t(best.run > 0 ? 3 : 2)].y}, end{best.way.back().x, best.way.back().y};
        used_.push_back(Box((a + start) * 0.5, datan2(best.out.y, best.out.x), dist(a, start) + 2, 4.6));
        if (dist(start, end) > 1) used_.push_back(Box((start + end) * 0.5, datan2(end.y - start.y, end.x - start.x), dist(start, end) + 1, 4.6));
    }
    // Un passage ne traverse ni monument, ni terrain, ni escalier.
    bool blocked(const Box& b) const {
        const int nu = std::max(1, int(b.hx)), nv = std::max(1, int(b.hy));
        for (int j = 0; j <= nv; ++j) for (int i = 0; i <= nu; ++i) {
            const V2 q = b.at(-1 + 2.0 * i / nu, -1 + 2.0 * j / nv);
            for (auto& o : used_) if (!o.deck && o.has(q, 0.2)) return true;
        }
        return false;
    }

    bool fits(const Box& b, double road) const {
        const int nu = std::max(2, int(b.hx * 0.7)), nv = std::max(2, int(b.hy * 0.7));
        for (int j = 0; j <= nv; ++j) for (int i = 0; i <= nu; ++i) {
            const V2 q = b.at(-1 + 2.0 * i / nu, -1 + 2.0 * j / nv);
            if (w_.road_d.linear(q.x, q.y) < road || w_.rift.linear(q.x, q.y) < 24 || w_.river_d.linear(q.x, q.y) < 0.5 * w_.river_w.linear(q.x, q.y) + 2.5) return false;
            for (auto& d : shut_) if (dist(d.p, q) < d.r) return false;
            for (auto& o : used_) if (o.has(q, 0.3)) return false;
        }
        for (auto& o : used_) {
            if (dist(o.p, b.p) > o.reach() + b.reach()) continue;
            for (int v = -1; v <= 1; ++v) for (int u = -1; u <= 1; ++u) if (b.has(o.at(u, v), 0.3)) return false;
        }
        return true;
    }

    struct House { Part part = Part::Townhouse; double w = 10, d = 9, h = 14; int variant = 0; };
    House draw(const HouseStyle& s) {
        House o;
        const double which = rng_.u();
        const int pick = std::max(0, pick_weighted(which, int(s.picks.size()), [&](int i) { return s.picks[size_t(i)].weight; }));
        o.part = Part(s.picks[size_t(pick)].part);
        o.w = rng_.range(s.wide[0], s.wide[1]);
        o.d = rng_.range(s.deep[0], s.deep[1]);
        o.h = rng_.range(s.tall[0], s.tall[1]);
        const int shape = int(rng_.below(4));
        const double extra = rng_.u();
        switch (o.part) {
            case Part::Spire: o.w = o.d = clamp(0.85 * dmin(o.w, o.d), 6, 12); o.h *= 2.0 + 0.9 * extra; o.variant = (shape & 1 ? 2 : 0) | (shape != 3 ? 8 : 0) | (shape == 2 ? 16 : 0); break;
            case Part::Palace: o.w *= 2.1 + 0.6 * extra; o.d *= 1.4; o.h *= 1.3; o.variant = shape == 0 ? 2 : 0; break;
            case Part::Hall: o.w *= 1.8 + 0.5 * extra; o.d *= 1.3; o.variant = (shape & 1 ? 2 : 0) | (shape == 2 ? 8 : 0); break;
            default: o.variant = shape << 1 | (extra < 0.36 ? 8 : 0); break;
        }
        return o;
    }
    static double footing(Part k) { return k == Part::Townhouse ? 6.6 : 8.6; }

    // Remplit une ligne de façades, de t0 à t1 mètres. `paved` : la maison pose sur un dallage, le sol d'en dessous ne compte pas.
    template <class At> void row(const HouseStyle& style, double t0, double t1, double road, bool paved, At at) {
        double t = t0;
        for (int guard = 0; guard < 600 && t < t1; ++guard) {
            const House h = draw(style);
            const double gap = rng_.range(style.gap[0], style.gap[1]);
            const bool garden = rng_.chance(style.garden);
            if (t + h.w > t1 + 1) { t += 3; continue; }
            const Front f = at(t + h.w / 2);
            const V2 dir = heading(f.face);
            const Box b(f.p - dir * (h.d / 2), f.face - kPi / 2, h.w, h.d);
            if (garden) {
                // Un jardin entre deux maisons : un érable, un banc.
                const Box small(f.p - dir * 3.4, f.face - kPi / 2, 7, 6);
                if (fits(small, road) && stands(small, f.z, 3, 6, paved)) {
                    const double yaw = rng_.u() * kTau, scale = rng_.range(0.62, 0.95);
                    planted_.push_back({"tide_maple", {small.p.x, small.p.y, paved ? f.z - 0.1 : w_.height(small.p.x, small.p.y) - 0.15}, yaw, scale});
                    if (paved) put(Part::Bench, small.p + dir * 2.4, f.z, f.face - kPi / 2, 2, 0.6, 0.5);
                    used_.push_back(small);
                    t += 7.5;
                    continue;
                }
            }
            if (!fits(b, road) || !(paved || seat(b, h, f))) { t += 3; continue; }
            put(h.part, b.p, f.z, f.face - kPi / 2, h.w, h.d, h.h, h.variant);
            used_.push_back(b);
            t += h.w + gap;
        }
    }
    // Une maison au bord d'une rue en pente : son dos peut s'enfoncer dans le versant ; du côté du vide, un soubassement à
    // niches descend jusqu'au sol, sa belle face tournée vers l'aval.
    bool seat(const Box& b, const House& h, const Front& f) {
        double lo = 1e9, hi = -1e9;
        for (int v = -2; v <= 2; ++v) for (int u = -2; u <= 2; ++u) { const V2 q = b.at(0.5 * u, 0.5 * v); const double z = w_.height(q.x, q.y); lo = dmin(lo, z); hi = dmax(hi, z); }
        if (hi > f.z + 0.8 * h.h || lo < f.z - 26 || lo < w_.recipe.tide_high + 0.5) return false;
        if (lo > f.z - footing(h.part)) return true;
        int best = 0;
        double low = 1e9;
        for (int k = 0; k < 4; ++k) {  // 0 : la façade, puis en tournant de 90° à chaque fois
            const V2 q = b.at(k == 1 ? -1.25 : k == 3 ? 1.25 : 0, k == 0 ? 1.25 : k == 2 ? -1.25 : 0);
            const double z = w_.height(q.x, q.y);
            if (z < low) { low = z; best = k; }
        }
        const double tall = f.z - lo + 1.5;
        put(Part::Rampart, b.p, f.z - tall, f.face - kPi / 2 + best * kPi / 2, (best & 1 ? h.d : h.w) + 1.4, (best & 1 ? h.w : h.d) + 1.4, tall, 2 | 4 | 16 | (tall > 17 && rng_.chance(0.7) ? 8 : 0));
        return true;
    }
    bool stands(const Box& b, double z, double down, double up, bool paved) const {
        if (paved) return true;
        for (int v = -1; v <= 1; ++v) for (int u = -1; u <= 1; ++u) { const V2 q = b.at(u, v); const double h = w_.height(q.x, q.y); if (h < z - down || h > z + up) return false; }
        return true;
    }

    // Volées en lacet contre un mur, de l'altitude `from` à `to`. Chaque volée monte de `hf` ; un palier de pierre tourne entre deux.
    Stair climb(const Rim& rim, const Quarter::Terrace& t, const Quarter::Level& l, double from, double to) {
        Stair o;
        constexpr double wide = 3.4, gap = 0.6, turn = 4.0, grade = 0.60;
        // La cage tient tout entière sur le palier du dessous, avec de quoi tourner à chaque bout.
        const double room = 0.94 * (t.s1 - t.s0) - 4;
        int flights = l.flights;
        if (!flights) for (flights = 2; flights < 6 && (to - from) / flights / grade + 2 * turn + 6 > room; ++flights) {}
        const double hf = (to - from) / flights, run = hf / grade, half = 0.5 * run + turn + 3;
        if (2 * half > room || to - from < 1) return o;
        const double s_mid = clamp(l.stair, t.s0 + half + 2, t.s1 - half - 2);
        const V2 out = heading(rim.facing(s_mid)), along{out.y, -out.x}, base = rim.at(s_mid, l.d);
        const double yaw = datan2(along.y, along.x);
        // Le mur est convexe : on s'écarte de la flèche pour qu'aucune volée ne le perce.
        double clear = 0.4;
        for (double x : {-0.5, -0.25, 0.25, 0.5}) { const V2 q = rim.at(clamp(s_mid + x * (run + 2 * turn), 0, rim.length()), l.d) - base; clear = dmax(clear, 0.4 + q.x * out.x + q.y * out.y); }
        auto at = [&](double x, double y) { return base + along * x + out * y; };
        for (int j = 0; j < flights; ++j) {
            const double way = (flights - 1 - j) % 2 ? -1.0 : 1.0;                         // la dernière volée monte vers +x
            const double y = clear + wide / 2 + (flights - 1 - j) * (wide + gap), z0 = from + j * hf, z1 = z0 + hf;
            put(Part::Steps, at(0, y), z0, way > 0 ? yaw : yaw + kPi, run, wide, hf);
            used_.push_back(Box(at(0, y), yaw, run + 1, wide + 1));
            const double x = way * run / 2;
            if (j == 0) { o.way.push_back(v3(at(-x - way * 5.5, y), z0)); }
            o.way.push_back(v3(at(-x, y), z0)); o.way.push_back(v3(at(x, y), z1));
            const double px = x + way * turn / 2;
            if (j + 1 < flights) {
                // Palier tournant, plein jusqu'au sol du dessous.
                const double yn = y - (wide + gap) / 2;
                put(Part::Rampart, at(px, yn), from - 0.6, datan2(out.y, out.x) - kPi / 2, turn, 2 * wide + gap + 0.6, z1 - from + 0.6, 0);
                used_.push_back(Box(at(px, yn), yaw, turn, 2 * wide + gap + 1));
                o.way.push_back(v3(at(px, y), z1)); o.way.push_back(v3(at(px, y - wide - gap), z1));
            } else {
                // Dernier palier : il mord sur la terrasse.
                const double inner = -2.4, outer = y + wide / 2 + 0.3, yn = (inner + outer) / 2;
                put(Part::Rampart, at(px, yn), from - 0.6, datan2(out.y, out.x) - kPi / 2, turn, outer - inner, z1 - from + 0.6, 16);
                put(Part::Parapet, at(px, outer - 0.3), z1, datan2(out.y, out.x) - kPi / 2, turn, 0.5, 1.1);
                used_.push_back(Box(at(px, yn), yaw, turn, outer - inner));
                o.way.push_back(v3(at(px, y), z1)); o.way.push_back(v3(at(px, -3.2), z1));
                o.top = at(px, -0.3);
            }
        }
        // Au pied et en haut, on garde la place de tourner.
        const double first = ((flights - 1) % 2 ? -1.0 : 1.0) * -(run / 2 + 3), y0 = clear + wide / 2 + (flights - 1) * (wide + gap);
        used_.push_back(Box(at(first, y0), yaw, 6, wide + 1));
        used_.push_back(Box(at(run / 2 + turn / 2, -4.5), yaw, turn + 1, 8));
        o.out = out;
        o.deep = y0;
        o.ok = true;
        return o;
    }
    static V3 v3(V2 p, double z) { return {p.x, p.y, z}; }

    Rng rng_;
    const World& w_;
    std::vector<Box>& used_;
public:
    struct Deck { Box box; double z; };
private:
    std::vector<Deck> decks_;
    const std::vector<Disc>& shut_;
    std::vector<std::vector<V3>>& lanes_;
    std::vector<Planted>& planted_;
};

}  // namespace

// ---------------------------------------------------------------------------------------------- lecture

bool UpperCity::load(const Json& table, const Json& flora, const Recipe& recipe, std::string& error) {
    if (table.kind == Json::Null) return true;                     // une carte peut se passer de ville haute
    const Rim& rim = recipe.hull.rim;
    const double half = recipe.size / 2 - 40;
    Fields root{"upper_city.json", error};
    if (!root.only(table, {"schema_version", "status", "note", "styles", "quarters"})) return false;
    for (auto& s : table["styles"].items) {
        HouseStyle o;
        o.id = s["id"].str();
        Fields f{"upper_city.json : style " + o.id, error};
        for (auto& q : styles) if (q.id == o.id) return f.refuse("ce style existe déjà");
        if (o.id.empty()) return f.refuse("un style sans nom");
        if (!f.only(s, {"id", "note", "parts", "wide_m", "deep_m", "tall_m", "gap_m", "garden_share"})) return false;
        for (auto& p : s["parts"].fields) {
            const int part = part_named(p.first);
            if (part != int(Part::Townhouse) && part != int(Part::Hall) && part != int(Part::Palace) && part != int(Part::Spire)) return f.refuse("ce module n'est pas une maison : " + p.first);
            double weight = 0;
            if (!f.value(p.second, p.first, 0.001, 1000, weight)) return false;
            o.picks.push_back({uint8_t(part), weight});
        }
        if (o.picks.empty()) return f.refuse("parts est vide");
        if (!f.range(s, "wide_m", 5, 40, o.wide[0], o.wide[1]) || !f.range(s, "deep_m", 5, 30, o.deep[0], o.deep[1]) || !f.range(s, "tall_m", 4, 40, o.tall[0], o.tall[1]) || !f.range(s, "gap_m", 0, 40, o.gap[0], o.gap[1])) return false;
        if (!f.number(s, "garden_share", 0, 0.9, o.garden, false)) return false;
        styles.push_back(o);
    }
    auto style_at = [&](const Json& name) { for (size_t i = 0; i < styles.size(); ++i) if (styles[i].id == name.str()) return int(i); return -1; };

    for (auto& row : table["quarters"].items) {
        Quarter q;
        q.id = row["id"].str(); q.name = row["name"].str();
        Fields f{"upper_city.json : " + (q.id.empty() ? std::string("quartier sans nom") : q.id), error};
        if (!f.only(row, {"id", "name", "note", "zone", "p", "r_m", "pieces", "streets", "terraces", "trees", "reserve", "lanes", "flights", "bridges"})) return false;
        for (auto& o : quarters) if (o.id == q.id) return f.refuse("ce quartier existe déjà");
        for (auto& p : recipe.places) if (p.id == q.id) return f.refuse("ce nom est déjà celui d'un lieu");
        q.zone = recipe.zone_index(row["zone"].str());
        if (q.id.empty() || q.zone < 0) return f.refuse("quartier sans nom ou sans zone connue");
        if (recipe.zones[size_t(q.zone)].risk == Risk::Pvp) return f.refuse("un quartier ne se bâtit pas dans une zone de combat entre joueurs");
        // Un point : [x, y], ou ["rim", position le long du bord, distance au bord].
        double s_here = -1;
        auto spot = [&](const Json& j, const char* name, V2& out) {
            s_here = -1;
            if (j.items.size() == 3 && j.items[0].str() == "rim" && !rim.empty()) {
                double s = 0, d = 0;
                if (!f.value(j.items[1], name, 0, rim.length(), s) || !f.value(j.items[2], name, -300, 400, d)) return false;
                out = rim.at(s, d); s_here = s;
                return (dabs(out.x) < half && dabs(out.y) < half) || f.refuse(std::string(name) + " sort de la carte");
            }
            return f.point(j, name, half, half, out);
        };
        // L'orientation : `yaw_deg`, ou la direction que regarde la façade, en degrés ou « sea » pour le large.
        auto turn = [&](const Json& j, double& yaw) {
            const Json* face = j.find("face");
            if (!face) return !j.find("yaw_deg") || f.yaw(j, "yaw_deg", yaw);
            double deg = 0;
            if (face->kind == Json::Number) { if (!f.value(*face, "face", -360, 360, deg)) return false; yaw = deg * kPi / 180 - kPi / 2; return true; }
            if (face->str() != "sea" || s_here < 0) return f.refuse("face : un angle, ou « sea » pour un point du rebord");
            yaw = rim.facing(s_here) - kPi / 2;
            return true;
        };
        if (!spot(row["p"], "p", q.p) || !f.number(row, "r_m", 5, 700, q.r)) return false;
        for (auto& p : row["pieces"].items) {
            Quarter::Item i;
            const int part = part_named(p["part"].str());
            if (part < 0) return f.refuse("module inconnu : " + p["part"].str());
            if (!f.only(p, {"part", "at", "yaw_deg", "face", "size_m", "variant", "z", "lift", "note"})) return false;
            i.part = uint8_t(part);
            int variant = 0;
            const Json& size = p["size_m"];
            if (!spot(p["at"], "at", i.at) || !turn(p, i.yaw) || !f.whole(p, "variant", 0, 31, variant, false) || !f.number(p, "z", -30, 600, i.z, false) || !f.number(p, "lift", -30, 60, i.lift, false)) return false;
            if (size.items.size() != 3) return f.refuse("size_m : trois nombres sont attendus");
            if (!f.value(size.items[0], "size_m", 0.2, 200, i.sx) || !f.value(size.items[1], "size_m", 0.2, 200, i.sy) || !f.value(size.items[2], "size_m", 0.05, 200, i.sz)) return false;
            i.variant = uint8_t(variant);
            q.items.push_back(i);
        }
        for (auto& p : row["streets"].items) {
            Quarter::Street t;
            t.path = p["path"].str(); t.style = style_at(p["style"]);
            if (t.path.empty() || t.style < 0) return f.refuse("rue sans chemin ou sans style connu : " + t.path);
            bool drawn = false;
            for (auto& l : recipe.links) drawn = drawn || l.id == t.path;
            if (!drawn) return f.refuse("aucun chemin ne s'appelle " + t.path);
            if (!f.only(p, {"path", "style", "side", "from_m", "to_m", "setback_m", "note"})) return false;
            if (!f.whole(p, "side", -1, 1, t.side, false) || !f.number(p, "from_m", 0, 4000, t.from, false) || !f.number(p, "to_m", 0, 4000, t.to, false) || !f.number(p, "setback_m", 0.6, 30, t.setback, false)) return false;
            if (p.find("to_m") && t.to < t.from + 12) return f.refuse("la rue " + t.path + " finit avant d'avoir commencé : to_m suit from_m de 12 m au moins");
            q.streets.push_back(t);
        }
        for (auto& p : row["terraces"].items) {
            if (rim.empty()) return f.refuse("une terrasse demande un rebord");
            if (!f.only(p, {"s", "access_s", "levels", "note"})) return false;
            Quarter::Terrace t;
            if (!f.range(p, "s", 0, rim.length(), t.s0, t.s1)) return false;
            if (t.s1 - t.s0 < 16) return f.refuse("terrasse trop courte");
            double before = -1e9;
            for (auto& e : p["levels"].items) {
                Quarter::Level l;
                if (!f.only(e, {"d", "depth", "z", "stair_s", "flights", "rows", "note"})) return false;
                if (!f.number(e, "d", 0, 320, l.d) || !f.number(e, "depth", 5, 70, l.depth) || !f.number(e, "z", 0, 600, l.z, false) || !f.whole(e, "flights", 0, 6, l.flights, false)) return false;
                if (l.d <= before) return f.refuse("les paliers montent du bord vers la crête");
                before = l.d;
                if (!f.number(e, "stair_s", t.s0, t.s1, l.stair, !t.levels.empty())) return false;  // seul le premier palier s'en passe
                for (auto& r : e["rows"].items) {
                    Quarter::Row o;
                    if (!f.only(r, {"at", "style", "s", "note"})) return false;
                    o.style = style_at(r["style"]);
                    if (o.style < 0) return f.refuse("rangée de style inconnu : " + r["style"].str());
                    if (!f.number(r, "at", 3, l.depth, o.at) || (r.find("s") && !f.range(r, "s", t.s0, t.s1, o.s0, o.s1))) return false;
                    l.rows.push_back(o);
                }
                t.levels.push_back(l);
            }
            if (t.levels.empty() || t.levels.size() > 8) return f.refuse("de un à huit paliers par terrasse");
            if (!f.number(p, "access_s", t.s0 + 4, t.s1 - 4, t.access)) return false;
            q.terraces.push_back(t);
        }
        for (auto& p : row["trees"].items) {
            Quarter::Tree t;
            t.plant = p["plant"].str(); t.lift = -1e9;
            bool grows = false;
            for (auto& s : flora["species"].items) grows = grows || (s["id"].str() == t.plant && !t.plant.empty());
            if (!grows) return f.refuse("plante inconnue de flora.json : " + t.plant);
            if (!f.only(p, {"plant", "at", "yaw_deg", "scale", "z", "note"})) return false;
            if (!spot(p["at"], "at", t.at) || !f.yaw(p, "yaw_deg", t.yaw) || !f.number(p, "scale", 0.2, 12, t.scale, false) || !f.number(p, "z", -30, 600, t.lift, false)) return false;
            q.trees.push_back(t);
        }
        for (auto& p : row["reserve"].items) {
            Quarter::Reserve o;
            if (p.items.size() != 3) return f.refuse("reserve : [x, y, rayon] attendu");
            if (!f.value(p.items[0], "reserve", -half, half, o.p.x) || !f.value(p.items[1], "reserve", -half, half, o.p.y) || !f.value(p.items[2], "reserve", 1, 300, o.r)) return false;
            q.reserve.push_back(o);
        }
        for (int bridge = 0; bridge < 2; ++bridge) for (auto& p : row[bridge ? "bridges" : "flights"].items) {
            Quarter::Link l;
            if (!f.only(p, {"from", "to", "z", "width_m", "made_of", "note"})) return false;
            if (!spot(p["from"], "from", l.a) || !spot(p["to"], "to", l.b) || !f.number(p, "width_m", 1.6, 12, l.width, false)) return false;
            const Json& z = p["z"];
            if (z.kind != Json::Null) {
                if (z.items.size() != 2) return f.refuse("z : une altitude à chaque bout, ou « ground » pour le sol");
                for (int k = 0; k < 2; ++k) if (z.items[size_t(k)].str() != "ground" && !f.value(z.items[size_t(k)], "z", -30, 600, k ? l.zb : l.za)) return false;
            }
            if (const Json* made = p.find("made_of")) { if (made->str() != "stone" && made->str() != "wood") return f.refuse("made_of : stone ou wood"); l.stone = made->str() == "stone"; }
            if (dist(l.a, l.b) < 1) return f.refuse("une liaison d'un point à lui-même");
            (bridge ? q.bridges : q.flights).push_back(l);
        }
        for (auto& p : row["lanes"].items) {
            std::vector<V3> way;
            for (auto& e : p.items) {
                V3 v;
                if (e.items.size() != 3) return f.refuse("lanes : des points [x, y, altitude] sont attendus");
                if (!f.value(e.items[0], "lanes", -half, half, v.x) || !f.value(e.items[1], "lanes", -half, half, v.y)) return false;
                if (e.items[2].str() == "ground") v.z = -1e9; else if (!f.value(e.items[2], "lanes", -30, 600, v.z)) return false;
                way.push_back(v);
            }
            if (way.size() < 2 || way.size() > 200) return f.refuse("lanes : de deux à deux cents points");
            q.lanes.push_back(way);
        }
        if (q.lanes.size() > 80 || q.items.size() > 400 || q.streets.size() > 40 || q.terraces.size() > 20 || q.trees.size() > 200 || q.reserve.size() > 80 || q.flights.size() > 60 || q.bridges.size() > 40) return f.refuse("trop d'éléments dans ce quartier");
        quarters.push_back(q);
    }
    return quarters.size() <= 32 || root.refuse("32 quartiers au plus");
}

// ---------------------------------------------------------------------------------------------- sur la carte

// Avant les terrains, les portails et les ruines : le sol que la ville haute prend pour elle.
void World::reserve_quarters() {
    const Rim& rim = recipe.hull.rim;
    for (auto& q : recipe.upper.quarters) {
        for (auto& r : q.reserve) taken_.push_back({r.p, r.r});
        for (auto& i : q.items) if (dmax(i.sx, i.sy) > 6) taken_.push_back({i.at, 0.5 * hypot2(i.sx, i.sy) + 3});
        for (auto& t : q.terraces) for (auto& l : t.levels) {
            const int n = std::max(1, int((t.s1 - t.s0) / 18));
            for (int i = 0; i <= n; ++i) taken_.push_back({rim.at(mix(t.s0, t.s1, double(i) / n), l.d + l.depth / 2), l.depth / 2 + 8});
        }
    }
}

void World::build_quarters() {
    std::vector<Box> used;
    std::vector<Disc> shut;
    for (auto& p : plots) used.push_back(Box(p.p, p.yaw, p.w + 4, p.d + 4));
    for (auto& a : arches) { shut.push_back({a.a, 9}); shut.push_back({a.b, 9}); }
    for (auto& r : ruins) shut.push_back({r.p, r.r + 5});
    for (auto& p : places) shut.push_back({p.p, p.r + 1});
    for (auto& d : doors) shut.push_back({d.p, 12});
    // Les monuments d'abord : aucune rangée ne doit les mordre.
    for (auto& q : recipe.upper.quarters) for (auto& i : q.items) {
        const Part k = Part(i.part);
        if (k == Part::Banner || k == Part::Pennant || k == Part::Garland || k == Part::Junk) continue;
        used.push_back(Box(i.at, i.yaw, i.sx + 1, i.sy + 1, k == Part::Stage));
    }
    // Puis les terrasses et leurs escaliers, et seulement alors les rues : une maison ne ferme jamais un passage.
    std::vector<Yard> yards;
    for (auto& q : recipe.upper.quarters) yards.push_back(Yard(*this, q, used, shut, lanes, planted));
    for (size_t k = 0; k < yards.size(); ++k) {
        const Quarter& q = recipe.upper.quarters[k];
        for (auto& i : q.items) yards[k].item(i);
        for (auto& t : q.terraces) yards[k].terrace(t, recipe.upper.styles);
        for (auto& t : q.trees) yards[k].tree(t);
        for (auto& l : q.flights) yards[k].flight(l);
        for (auto& l : q.bridges) {
            // Un petit pont relie deux sols déjà bâtis ; ses garde-corps et ceux qu'il rejoint se recalculent ensemble.
            Crossing c;
            c.a = {l.a.x, l.a.y, l.za > -1e8 ? l.za : height(l.a.x, l.a.y)}; c.b = {l.b.x, l.b.y, l.zb > -1e8 ? l.zb : height(l.b.x, l.b.y)};
            c.width = l.width; c.stone = l.stone;
            if (c.stone) sink_piers(c);
            crossings.push_back(c);
            const V2 dir = unit_of(l.b - l.a), a = l.a - dir * 1.6, b = l.b + dir * 1.6;
            lanes.push_back({{a.x, a.y, c.a.z}, c.a, c.b, {b.x, b.y, c.b.z}});
            used.push_back(Box((l.a + l.b) * 0.5, datan2(dir.y, dir.x), dist(l.a, l.b) + 6, l.width + 1));
        }
        for (auto& l : q.lanes) {
            lanes.push_back(l);
            for (V3& p : lanes.back()) if (p.z < -1e8) p.z = height(p.x, p.y);
            for (size_t i = 0; i + 1 < l.size(); ++i) { const V2 a{l[i].x, l[i].y}, b{l[i + 1].x, l[i + 1].y}; if (dist(a, b) > 0.1) used.push_back(Box((a + b) * 0.5, datan2(b.y - a.y, b.x - a.x), dist(a, b) + 1.6, 2.6)); }
        }
    }
    hang_rails();
    for (size_t k = 0; k < yards.size(); ++k) yards[k].dress_decks(recipe.upper.quarters[k].items);
    for (size_t k = 0; k < yards.size(); ++k) {
        for (auto& s : recipe.upper.quarters[k].streets) yards[k].street(s, recipe.upper.styles[size_t(s.style)]);
        towns.push_back(yards[k].town);
    }
    hang_banners();
}

std::vector<std::string> World::unbuilt() const {
    std::vector<std::string> out;
    // Deux voies se rejoignent quand le bout de l'une touche l'autre, ou un chemin, ou la place d'un lieu.
    auto touch = [](V3 p, const std::vector<V3>& line, double reach, double drop) {
        for (size_t i = 0; i + 1 < line.size(); ++i) {
            double t = 0;
            if (seg_dist({p.x, p.y}, {line[i].x, line[i].y}, {line[i + 1].x, line[i + 1].y}, &t) < reach && dabs(mix(line[i].z, line[i + 1].z, t) - p.z) < drop) return true;
        }
        return false;
    };
    std::vector<uint8_t> joined(lanes.size(), 0);
    std::vector<size_t> todo;
    auto ends = [&](size_t i, auto&& ok) { return ok(lanes[i].front()) || ok(lanes[i].back()); };
    for (size_t i = 0; i < lanes.size(); ++i) {
        const bool out_there = ends(i, [&](V3 p) {
            for (auto& r : paths) if (touch(p, r.pts, 0.5 * r.width + 3.5, 1.3)) return true;
            for (auto& q : places) if (dist(q.p, {p.x, p.y}) < q.r + 3 && dabs(height(p.x, p.y) - p.z) < 1) return true;
            return false;
        });
        if (out_there) { joined[i] = 1; todo.push_back(i); }
    }
    while (!todo.empty()) {
        const size_t c = todo.back(); todo.pop_back();
        for (size_t i = 0; i < lanes.size(); ++i) {
            if (joined[i] || !(ends(i, [&](V3 p) { return touch(p, lanes[c], 3.5, 0.8); }) || ends(c, [&](V3 p) { return touch(p, lanes[i], 3.5, 0.8); }))) continue;
            joined[i] = 1; todo.push_back(i);
        }
    }
    for (size_t i = 0; i < lanes.size(); ++i) if (!joined[i]) {
        char line[120];
        std::snprintf(line, sizeof line, "une voie isolée part de %.0f %.0f %.0f", lanes[i][0].x, lanes[i][0].y, lanes[i][0].z);
        out.push_back(line);
    }
    auto house = [](const Piece& p) { const Part k = Part(p.kind); return k == Part::Townhouse || k == Part::Hall || k == Part::Palace || k == Part::Spire; };
    for (auto& q : recipe.upper.quarters) {
        const Town* town = nullptr;
        for (auto& t : towns) if (t.id == q.id) town = &t;
        if (!town) { out.push_back(q.id + " : quartier absent"); continue; }
        for (auto& s : q.streets) {
            const Path* path = nullptr;
            for (auto& p : paths) if (p.id == s.path) path = &p;
            int n = 0;
            if (path) for (auto& p : town->pieces) {
                if (!house(p)) continue;
                double best = 1e9, run = 0;
                for (size_t i = 0; i + 1 < path->pts.size(); ++i) {
                    const V2 a{path->pts[i].x, path->pts[i].y}, b{path->pts[i + 1].x, path->pts[i + 1].y};
                    const double l = dist(a, b);
                    if (run + l > s.from && !(s.to > 0 && run > s.to)) best = dmin(best, seg_dist({p.x, p.y}, a, b));
                    run += l;
                }
                n += best < 0.5 * path->width + s.setback + 0.5 * hypot2(p.sx, p.sy) + 1.5;
            }
            if (n < 2) out.push_back(q.id + " : la rue " + s.path + " n'a pas de maisons");
        }
        for (auto& t : q.terraces) for (size_t k = 0; k < t.levels.size(); ++k) for (auto& r : t.levels[k].rows) {
            const double s0 = r.s0 < 0 ? t.s0 : r.s0, s1 = r.s1 < 0 ? t.s1 : r.s1;
            int n = 0;
            for (double s = s0; s <= s1; s += 4) { const V2 at = recipe.hull.rim.at(s, t.levels[k].d + r.at); for (auto& p : town->pieces) n += house(p) && dist({p.x, p.y}, at) < 0.5 * hypot2(p.sx, p.sy) + 2; }
            if (!n) out.push_back(q.id + " : la rangée du palier " + std::to_string(k + 1) + " est vide");
        }
        for (auto& i : q.items) {
            if (Part(i.part) != Part::Stage || i.z < -1e8) continue;
            const Box deck(i.at, i.yaw, i.sx, i.sy);
            bool walked = false;
            for (size_t l = 0; l < lanes.size(); ++l) if (joined[l]) for (auto& p : lanes[l]) walked = walked || (deck.has({p.x, p.y}, 0) && dabs(p.z - i.z - i.lift) < 0.7);
            if (!walked) out.push_back(q.id + " : personne ne rejoint le quai posé à " + std::to_string(int(i.z)) + " m");
        }
        for (auto& t : q.trees) {
            bool grows = false;
            for (auto& p : planted) grows = grows || (p.plant == t.plant && dist({p.p.x, p.p.y}, t.at) < 0.5);
            if (!grows) out.push_back(q.id + " : " + t.plant + " n'est pas planté");
        }
    }
    return out;
}

std::vector<std::string> World::hidden(const Vista& v) const {
    std::vector<std::string> out;
    const std::vector<Solid> walls = solids();
    const V3 fwd = norm3(v.look - v.eye);
    const V2 flat = unit_of({fwd.x, fwd.y});
    auto clear = [&](V3 to, double near) {
        const V3 way = to - v.eye;
        const double l = len3(way), along = way.x * flat.x + way.y * flat.y, side = dabs(way.x * flat.y - way.y * flat.x);
        if (along < 1 || side * dcos(v.hfov / 2) > along * dsin(v.hfov / 2)) return false;       // hors du cadre
        for (double m = 3; m < l - near; m += 2) {
            const V3 p = v.eye + way * (m / l);
            const V2 q{p.x, p.y};
            if (dabs(p.x) > 2016 || dabs(p.y) > 2016) continue;
            if (field.at(p) < -0.4 || p.z < (hangs(p.x, p.y) ? under(p.x, p.y) : height(p.x, p.y)) - 0.3) return false;
            for (auto& w : walls) if (p.z > w.z0 && p.z < w.z1 && dist(w.p, q) < 0.5 * hypot2(w.w, w.d) + w.r && gap_to(w, q) <= 0) return false;
        }
        return true;
    };
    for (auto& t : v.sees) {
        bool seen = false;
        if (t.kind == Vista::Eye) {
            // L'œil doit aussi regarder un peu vers nous : derrière la tête, on ne voit que la nuque.
            for (auto& e : recipe.hull.eyes()) seen = seen || (dot3(e.gaze, norm3(v.eye - e.p)) > 0.2 && clear(e.p + e.gaze * (e.r + 1), 2));
        } else if (t.kind == Vista::Fall) {
            for (auto& f : falls) if (f.id == t.id) for (double k : {0.15, 0.4, 0.65}) seen = seen || clear({f.top.x + 6 * f.dir.x, f.top.y + 6 * f.dir.y, mix(f.top.z, f.foot, k)}, 7);
        } else if (t.kind == Vista::Quarter) {
            // Le monument du quartier, à trois hauteurs.
            const Quarter& q = recipe.upper.quarters[size_t(t.index)];
            const Piece* best = nullptr;
            for (auto& o : towns) if (o.id == q.id) for (auto& p : o.pieces) if (!best || p.sz * p.sx * p.sy > best->sz * best->sx * best->sy) best = &p;
            if (best) for (double k : {0.9, 0.7, 0.45}) seen = seen || clear({best->x, best->y, best->z + k * best->sz}, 0.5 * hypot2(best->sx, best->sy) + 3);
        } else {
            const Place& p = places[size_t(t.index)];
            seen = clear({p.p.x, p.p.y, height(p.p.x, p.p.y) + 2.5}, 5);
        }
        if (!seen) out.push_back(v.id + " ne voit pas " + t.id);
    }
    return out;
}

// Les viaducs portent les couleurs de la ville : une longue bannière à chaque pile assez haute, du côté du large.
void World::hang_banners() {
    if (recipe.upper.quarters.empty()) return;
    Town t;
    t.id = "viaduct_banners"; t.zone = recipe.upper.quarters[0].zone; t.p = recipe.upper.quarters[0].p; t.r = 900;
    int hue = 0;
    V2 last{1e9, 1e9};
    for (auto& c : crossings) {
        if (!c.stone || c.width < 6 || c.piers.size() < 2) continue;
        const V2 a{c.a.x, c.a.y}, b{c.b.x, c.b.y}, dir = unit_of(b - a), side{-dir.y, dir.x};
        const double l = dist(a, b);
        for (size_t i = 0; i < c.piers.size(); ++i) {
            const double u = double(i) / double(c.piers.size() - 1), z = mix(c.a.z, c.b.z, u), tall = z - c.piers[i].z;
            const V2 p = a + dir * (u * l);
            if (tall < 15 || dist(p, last) < 34) continue;
            last = p;
            const double out = (p.x - t.p.x) * side.x + (p.y - t.p.y) * side.y > 0 ? 1 : -1;
            const V2 q = p + side * (out * (c.width / 2 + 1.25)), face = side * out;
            Piece o;
            o.kind = uint8_t(Part::Banner); o.variant = uint8_t((hue++ % 3 == 2 ? 1 : 0) << 1);
            o.x = float(q.x); o.y = float(q.y); o.z = float(z - 0.5); o.yaw = float(datan2(face.y, face.x) - kPi / 2);
            o.sx = float(clamp(0.13 * tall, 2.6, 5.5)); o.sy = 0.3f; o.sz = float(clamp(0.55 * tall, 8, 19));
            t.pieces.push_back(o);
        }
    }
    if (!t.pieces.empty()) towns.push_back(t);
}

}  // namespace aelyra::world
