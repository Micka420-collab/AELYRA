// Ce qu'on pose sur le relief : portails, terrains, ruines, faune, monstres, trouvailles, lieux-dits.
#include <algorithm>
#include <queue>

#include "world.h"

namespace aelyra::world {
namespace {

constexpr double kFar = 1e6;
constexpr uint8_t kDry = kWalkLand | kWalkTidal;

// Distance euclidienne exacte au nœud marqué le plus proche (Felzenszwalb et Huttenlocher, en deux passes).
Grid<float> distance_map(int n, double cell, const std::vector<uint8_t>& mark) {
    std::vector<double> g(mark.size()), f(size_t(n), 0.0), z(size_t(n) + 1, 0.0);
    std::vector<int> v(size_t(n), 0);
    for (size_t k = 0; k < g.size(); ++k) g[k] = mark[k] ? 0 : 1e12;
    auto line = [&](size_t start, size_t stride) {
        for (int q = 0; q < n; ++q) f[size_t(q)] = g[start + size_t(q) * stride];
        int k = 0;
        v[0] = 0; z[0] = -1e300; z[1] = 1e300;
        for (int q = 1; q < n; ++q) {
            double s;
            while (true) {
                const int p = v[size_t(k)];
                s = ((f[size_t(q)] + double(q) * q) - (f[size_t(p)] + double(p) * p)) / (2.0 * (q - p));
                if (s > z[size_t(k)]) break;
                --k;
            }
            ++k;
            v[size_t(k)] = q; z[size_t(k)] = s; z[size_t(k) + 1] = 1e300;
        }
        k = 0;
        for (int q = 0; q < n; ++q) {
            while (z[size_t(k) + 1] < q) ++k;
            const int p = v[size_t(k)];
            g[start + size_t(q) * stride] = double(q - p) * (q - p) + f[size_t(p)];
        }
    };
    for (int i = 0; i < n; ++i) line(size_t(i), size_t(n));
    for (int j = 0; j < n; ++j) line(size_t(j) * size_t(n), 1);
    Grid<float> out(n, cell);
    for (size_t k = 0; k < g.size(); ++k) out.v[k] = float(dmin(kFar, std::sqrt(g[k]) * cell));
    return out;
}

std::string numbered(const std::string& stem, int i) {
    std::string s = std::to_string(i);
    return stem + "_" + (s.size() < 2 ? "0" + s : s);
}

}  // namespace

// ---------------------------------------------------------------------------------------------- relevés

double World::walk_step(int i, int j, int d) const {
    const int x = i + kDx[d], y = j + kDy[d];
    if (!zone.in(x, y)) return -1;
    const size_t a = size_t(2 * j) * kN + size_t(2 * i);
    const size_t m = size_t(2 * j + kDy[d]) * kN + size_t(2 * i + kDx[d]);
    const size_t b = size_t(2 * y) * kN + size_t(2 * x);
    if (!(walk.v[m] & kDry) || !(walk.v[b] & kDry)) return -1;
    const double run = kCell * kDl[d];
    if (dabs(double(ground.v[m]) - ground.v[a]) > run || dabs(double(ground.v[b]) - ground.v[m]) > run) return -1;
    return 2 * run / recipe.walk_speed;
}

void World::survey() {
    const size_t total = zone.v.size();
    std::vector<uint8_t> road(total), fresh(total), safe(total), pvp(total);
    zone_nodes_.assign(recipe.zones.size(), {});
    for (size_t k = 0; k < total; ++k) {
        const size_t g = ground.near(zone.node(k));
        const uint8_t z = zone.v[k];
        road[k] = road_d.v[g] < 6;
        fresh[k] = river_d.v[g] < 6 || (walk.v[g] & kLake);
        if (z == kNoZone) continue;
        safe[k] = recipe.zones[z].risk == Risk::Safe;
        pvp[k] = recipe.zones[z].risk == Risk::Pvp;
        zone_nodes_[z].push_back(uint32_t(k));
    }
    road8_ = distance_map(kZ, 8, road);
    fresh8_ = distance_map(kZ, 8, fresh);
    safe8_ = distance_map(kZ, 8, safe);
    pvp8_ = distance_map(kZ, 8, pvp);

    // Proéminence : altitude moins la moyenne sur 72 m. Positive sur un point de vue, négative dans un creux.
    prominence_ = Grid<float>(kZ, 8);
    std::vector<double> sum(size_t(kZ + 1) * (kZ + 1), 0);
    for (int j = 0; j < kZ; ++j) for (int i = 0; i < kZ; ++i)
        sum[size_t(j + 1) * (kZ + 1) + size_t(i + 1)] = double(ground.at(2 * i, 2 * j)) + sum[size_t(j) * (kZ + 1) + size_t(i + 1)] + sum[size_t(j + 1) * (kZ + 1) + size_t(i)] - sum[size_t(j) * (kZ + 1) + size_t(i)];
    for (int j = 0; j < kZ; ++j) for (int i = 0; i < kZ; ++i) {
        const int x0 = std::max(0, i - 9), x1 = std::min(kZ, i + 10), y0 = std::max(0, j - 9), y1 = std::min(kZ, j + 10);
        const double s = sum[size_t(y1) * (kZ + 1) + size_t(x1)] - sum[size_t(y0) * (kZ + 1) + size_t(x1)] - sum[size_t(y1) * (kZ + 1) + size_t(x0)] + sum[size_t(y0) * (kZ + 1) + size_t(x0)];
        prominence_.at(i, j) = float(ground.at(2 * i, 2 * j) - s / (double(x1 - x0) * (y1 - y0)));
    }

    // Temps de marche depuis l'abri le plus proche. Les chemins et les ponts relient leurs points même quand la
    // grille de 8 m les voit trop étroits.
    struct Way { uint32_t a, b; float t; };
    auto by_start = [](const Way& p, const Way& q) { return p.a < q.a; };
    std::vector<Way> ways;
    auto join = [&](V2 p, V2 q) {
        const uint32_t a = uint32_t(zone.near(p)), b = uint32_t(zone.near(q));
        const float t = float(dmax(1, dist(p, q)) / recipe.walk_speed);
        if (a != b) { ways.push_back({a, b, t}); ways.push_back({b, a, t}); }
    };
    for (auto& r : paths) for (size_t i = 0; i + 1 < r.pts.size(); ++i) join({r.pts[i].x, r.pts[i].y}, {r.pts[i + 1].x, r.pts[i + 1].y});
    for (auto& g : gates) if (g.kind == "bridge") join(g.a, g.b);
    std::stable_sort(ways.begin(), ways.end(), by_start);
    travel = Grid<float>(kZ, 8, float(kFar));
    struct Step { float t; uint32_t k; };
    auto later = [](const Step& a, const Step& b) { return a.t != b.t ? a.t > b.t : a.k > b.k; };
    std::priority_queue<Step, std::vector<Step>, decltype(later)> q(later);
    for (auto& p : places) {
        if (p.kind != "town" || recipe.zones[size_t(recipe.zone_index(p.zone))].risk != Risk::Safe) continue;
        const uint32_t k = uint32_t(zone.near(p.p));
        travel.v[k] = 0;
        q.push({0, k});
    }
    while (!q.empty()) {
        const Step s = q.top();
        q.pop();
        if (s.t > travel.v[s.k]) continue;
        const int i = int(s.k) % kZ, j = int(s.k) / kZ;
        auto reach = [&](uint32_t m, double cost) {
            const float t = float(s.t + cost);
            if (t < travel.v[m]) { travel.v[m] = t; q.push({t, m}); }
        };
        for (int d = 0; d < 8; ++d) {
            const double c = walk_step(i, j, d);
            if (c > 0) reach(uint32_t((j + kDy[d]) * kZ + i + kDx[d]), c);
        }
        const auto range = std::equal_range(ways.begin(), ways.end(), Way{s.k, 0, 0}, by_start);
        for (auto w = range.first; w != range.second; ++w) reach(w->b, w->t);
    }
    travel_span_.assign(recipe.zones.size(), {0.f, 1.f});
    for (size_t z = 0; z < zone_nodes_.size(); ++z) {
        std::vector<float> t;
        for (uint32_t k : zone_nodes_[z]) if (travel.v[k] < kFar / 2) t.push_back(travel.v[k]);
        if (t.size() < 4) continue;
        std::sort(t.begin(), t.end());
        travel_span_[z] = {t[t.size() / 20], t[t.size() * 19 / 20]};
    }
}

int World::level_at(V2 p, int zi) const {
    const Zone& z = recipe.zones[size_t(zi)];
    const auto span = travel_span_[size_t(zi)];
    const double t = travel.nearest(p), f = t > kFar / 2 ? 1 : sat((t - span.first) / dmax(1, double(span.second) - span.first));
    return int(std::floor(mix(z.lo, z.hi, f) + 0.5));
}

V2 World::toward_road(V2 p) const {
    const V2 g{road8_.linear(p.x + 12, p.y) - road8_.linear(p.x - 12, p.y), road8_.linear(p.x, p.y + 12) - road8_.linear(p.x, p.y - 12)};
    return len(g) > 1e-6 ? unit_of(g * -1) : V2{1, 0};
}

V2 World::nearest_road(V2 p) const {
    double best = 1e18;
    V2 out = p;
    for (auto& path : paths) for (size_t i = 0; i + 1 < path.pts.size(); ++i) {
        const V2 a{path.pts[i].x, path.pts[i].y}, b{path.pts[i + 1].x, path.pts[i + 1].y};
        double t;
        const double d = seg_dist(p, a, b, &t);
        if (d < best) { best = d; out = a + (b - a) * t; }
    }
    return out;
}

// ---------------------------------------------------------------------------------------------- choisir un emplacement

// Le meilleur nœud de la zone qui respecte tous les écarts demandés. Les seuils se relâchent un peu si rien ne convient,
// mais jamais les règles de sécurité : zone, seuils de combat entre joueurs, gouffres et eau.
bool World::find_spot(const Wish& w, uint64_t salt, V2& out) const {
    bool found = false;
    for (int relax = 0; relax < 6 && !found; ++relax) {
        const double ease = 1 + 0.45 * relax;
        double best = -1e18;
        for (uint32_t k : zone_nodes_[size_t(w.zone)]) {
            const V2 p = zone.node(size_t(k));
            if (!(walk.nearest(p) & kDry) || travel.v[k] > kFar / 2) continue;
            if (w.near_r < 1e8 && dist(p, w.near) > w.near_r * ease) continue;
            const double rd = road8_.v[k];
            if (rd < w.road_lo || rd > dmin(w.road_cap, w.road_hi * ease)) continue;
            if (fresh8_.v[k] < w.r + 5 || rift.nearest(p) < w.r + 24) continue;
            if (w.gate_away > 0) {
                bool close = false;
                for (auto& g : gates) close = close || dist(g.a, p) < w.gate_away || dist(g.b, p) < w.gate_away;
                if (close) continue;
            }
            bool clash = false;
            for (auto& t : taken_) if (dist(t.p, p) < t.r + w.r + w.spread / ease) { clash = true; break; }
            if (clash) continue;
            const double h = ground.nearest(p);
            double lo = h, hi = h;
            bool whole = true;
            for (int d = 0; d < 16 && whole; ++d) {
                const V2 q = p + polar(d * kTau / 16, (d & 1) ? w.r : w.r * 0.55);
                if (zone.nearest(q) != w.zone) { whole = false; break; }
                const double z = ground.nearest(q);
                lo = dmin(lo, z); hi = dmax(hi, z);
            }
            if (!whole || hi - lo > w.rough * ease || lo < w.floor) continue;
            double score = 0.55 * unit(key(salt, 1, int64_t(k))) - 0.25 * (hi - lo) / (w.rough * ease);
            const auto span = travel_span_[size_t(w.zone)];
            switch (w.prefer) {
                case Prefer::Vantage: score += 1.2 * sat(prominence_.v[k] / 16); break;
                case Prefer::Hidden: score += 0.7 * sat(-prominence_.v[k] / 9) + 0.5 * sat(rd / 160); break;
                case Prefer::Water: score += 0.9 * (1 - sat((fresh8_.v[k] - w.r) / 90)); break;
                case Prefer::Remote: score += sat((travel.v[k] - span.first) / dmax(1, double(span.second) - span.first)) + 0.4 * sat(rd / 220); break;
                default: break;
            }
            if (score > best) { best = score; out = p; found = true; }
        }
    }
    return found;
}

std::vector<uint32_t> World::open_nodes(int zi, double road_margin, double safe_margin, double place_margin) const {
    std::vector<uint32_t> out;
    for (uint32_t k : zone_nodes_[size_t(zi)]) {
        const V2 p = zone.node(size_t(k));
        if (!(walk.nearest(p) & kDry) || travel.v[k] > kFar / 2) continue;
        if (road8_.v[k] < road_margin || safe8_.v[k] < safe_margin) continue;
        bool clash = false;
        for (auto& q : places) clash = clash || dist(q.p, p) < q.r + place_margin;
        for (auto& a : arches) clash = clash || dist(a.a, p) < recipe.arch_margin || dist(a.b, p) < recipe.arch_margin;
        for (auto& g : gates) clash = clash || dist(g.a, p) < 60 || dist(g.b, p) < 36;
        for (auto& q : plots) clash = clash || dist(q.p, p) < 0.6 * hypot2(q.w, q.d) + 4;
        if (!clash) out.push_back(k);
    }
    return out;
}

// ---------------------------------------------------------------------------------------------- portails, terrains, ruines

void World::add_pad(Pad p, double min_blend, double max_blend) {
    double sum = 0, lo = 1e9, hi = -1e9;
    const double reach = p.w > 0 ? 0.5 * hypot2(p.w, p.d) : p.r;
    for (int k = 0; k < 17; ++k) {
        const V2 q = k ? p.p + polar(k * kTau / 8, k > 8 ? reach : reach * 0.5) : p.p;
        const double z = height(q.x, q.y);
        sum += z; lo = dmin(lo, z); hi = dmax(hi, z);
    }
    if (p.z < -1e8) p.z = dmax(recipe.tide_low + 0.9, sum / 17);
    p.blend = clamp(3 * dmax(hi - p.z, p.z - lo), min_blend, max_blend);  // talus assez doux pour y marcher
    pads.push_back(p);
}

void World::stage_sites() {
    survey();
    taken_.clear();
    for (auto& q : places) taken_.push_back({q.p, q.r + 12});
    for (auto& g : gates) { taken_.push_back({g.a, 30}); taken_.push_back({g.b, 30}); }
    reserve_quarters();
    const size_t first_pad = pads.size();
    const double dry = recipe.tide_high + 0.5;  // au-dessus des grandes marées
    // Les plus grands terrains choisissent d'abord : les petits trouvent toujours une place.
    std::vector<size_t> order;
    for (size_t i = 0; i < recipe.plots.size(); ++i) order.push_back(i);
    std::stable_sort(order.begin(), order.end(), [&](size_t a, size_t b) { return recipe.plots[a].w * recipe.plots[a].d > recipe.plots[b].w * recipe.plots[b].d; });
    // Un grand terrain mal posé peut couper la place des suivants : on essaie jusqu'à huit plans, et on garde le premier complet.
    std::vector<V2> spot(recipe.plots.size());
    std::vector<char> placed(recipe.plots.size());
    const std::vector<Taken> before = taken_;
    for (int plan = 0; plan < 8; ++plan) {
        taken_ = before;
        bool whole = true;
        for (size_t i : order) {
            const Plot& p = recipe.plots[i];
            Wish k;
            k.zone = p.zone; k.r = 0.5 * hypot2(p.w, p.d); k.rough = 6 + 0.06 * k.r; k.road_lo = k.r + 7; k.road_hi = k.r + 22; k.road_cap = 0.5 * p.d + 56; k.spread = 5; k.floor = dry;
            placed[i] = find_spot(k, key(seed, 710, int64_t(i), plan), spot[i]);
            whole = whole && placed[i];
            if (placed[i]) taken_.push_back({spot[i], k.r});
        }
        if (whole) break;
    }
    for (size_t i : order) {
        Plot p = recipe.plots[i];
        if (!placed[i]) { error += "aucune place pour le terrain " + p.id + "\n"; continue; }
        p.p = spot[i];
        const V2 dir = toward_road(p.p);
        p.yaw = datan2(dir.y, dir.x) - kPi / 2;  // la façade, côté +y local, regarde le chemin
        Pad pad;
        pad.p = p.p; pad.w = p.w + 2; pad.d = p.d + 2; pad.yaw = p.yaw; pad.z = -1e9;
        add_pad(pad, 6, 44);
        p.z = pads.back().z;
        plots.push_back(p);
    }
    for (size_t i = 0; i < recipe.arches.size(); ++i) {
        const Recipe::ArchWish& w = recipe.arches[i];
        Arch a;
        a.id = w.id; a.quest = w.quest; a.zone_a = w.side[0].zone; a.zone_b = w.side[1].zone;
        bool ok = true;
        for (int s = 0; s < 2 && ok; ++s) {
            const Recipe::ArchSide& side = w.side[s];
            if (side.set) {
                Pad pad;
                pad.p = side.at; pad.r = 6; pad.z = side.z;
                add_pad(pad, 3, 5);  // juste sous ses deux pieds : la falaise d'à côté reste une falaise
                taken_.push_back({side.at, 14});
                (s ? a.b : a.a) = side.at; (s ? a.zb : a.za) = side.z; (s ? a.yaw_b : a.yaw_a) = side.yaw;
                continue;
            }
            const Place& near = places[size_t(side.near)];
            Wish k;
            k.zone = side.zone; k.near = near.p; k.near_r = near.r + 170; k.r = 9; k.rough = 3.5;
            k.road_lo = 12; k.road_hi = 80; k.spread = 30; k.gate_away = recipe.arch_gate_distance; k.floor = dry;
            V2 p;
            ok = find_spot(k, key(seed, 700, int64_t(i), s), p);
            if (!ok) { error += "aucune place pour l'arche " + w.id + "\n"; break; }
            Pad pad;
            pad.p = p; pad.r = 8; pad.z = -1e9;
            add_pad(pad, 8, 40);
            taken_.push_back({p, 14});
            const V2 dir = toward_road(p);
            (s ? a.b : a.a) = p;
            (s ? a.zb : a.za) = pads.back().z;
            (s ? a.yaw_b : a.yaw_a) = datan2(dir.y, dir.x);
        }
        if (ok) arches.push_back(a);
    }
    for (size_t i = 0; i < recipe.ruins.size(); ++i) {
        Ruin r = recipe.ruins[i];
        struct Shape { const char* kind; double r, rough, road_lo, road_hi; Prefer prefer; };
        static const Shape shapes[] = {
            {"relay", 11, 4, 16, 46, Prefer::Any}, {"court", 17, 6, 40, 260, Prefer::Any}, {"beacon", 9, 6, 30, 420, Prefer::Vantage},
            {"shrine", 9, 5, 45, 420, Prefer::Hidden}, {"archive", 17, 6, 34, 240, Prefer::Hidden}, {"hall", 22, 8, 40, 320, Prefer::Any},
            {"forge", 14, 6, 30, 260, Prefer::Water}, {"aqueduct", 26, 15, 30, 300, Prefer::Water}, {"bastion", 23, 8, 40, 420, Prefer::Vantage},
            {"dome", 15, 5, 0, 1e6, Prefer::Any}};
        const Shape* shape = shapes;
        for (auto& s : shapes) if (r.kind == s.kind) shape = &s;
        Wish k;
        k.zone = r.zone; k.r = shape->r; k.rough = shape->rough; k.road_lo = shape->road_lo; k.road_hi = shape->road_hi; k.prefer = shape->prefer; k.spread = 70;
        if (recipe.zones[size_t(r.zone)].border == "tide") { k.road_lo = 0; k.road_hi = 1e6; } else k.floor = dry - 0.4;
        if (!find_spot(k, key(seed, 720, int64_t(i)), r.p)) { error += "aucune place pour la ruine " + r.id + "\n"; continue; }
        r.r = shape->r;
        const V2 dir = toward_road(r.p) * -1;
        r.yaw = datan2(dir.y, dir.x) + 0.3 * (unit(key(seed, 721, int64_t(i))) - 0.5);  // l'entrée regarde le chemin
        if (r.kind != "aqueduct") {
            Pad pad;
            pad.p = r.p; pad.r = shape->r + 1; pad.z = -1e9;
            add_pad(pad, 9, 60);
            r.z = pads.back().z;
        } else {
            r.z = height(r.p.x, r.p.y);
        }
        taken_.push_back({r.p, r.r + 6});
        ruins.push_back(r);
    }
    // Les quatre visages d'un lieu qui dépend d'un vote : seul son sol change, le reste de la carte est identique.
    for (size_t i = 0; i < variant.size() && i < recipe.town_variants.size(); ++i) for (size_t p = 0; p < places.size(); ++p) {
        const Recipe::TownVariants& t = recipe.town_variants[i];
        if (places[p].id != t.place || t.z[size_t(variant[i])] < -1e8) continue;
        for (auto& pad : pads) if (dist(pad.p, places[p].p) < 0.01 && pad.r == places[p].r) pad.z = places[p].z = t.z[size_t(variant[i])];
        const double reach = places[p].r + 90;
        index_pads();
        refresh_ground(ground.snap(places[p].p.x - reach), ground.snap(places[p].p.y - reach), ground.snap(places[p].p.x + reach), ground.snap(places[p].p.y + reach));
    }
    index_pads();
    for (size_t i = first_pad; i < pads.size(); ++i) refresh_pad(pads[i]);
    survey();
    // Un terre-plein taillé dans une pente peut se retrouver perché : on adoucit son talus jusqu'à pouvoir y monter.
    for (int round = 0; round < 4; ++round) {
        bool moved = false;
        for (size_t i = first_pad; i < pads.size(); ++i) {
            Pad& p = pads[i];
            if (travel.nearest(p.p) < kFar / 2) continue;
            p.blend = dmin(140, p.blend * 1.6 + 8);
            moved = true;
        }
        if (!moved) break;
        index_pads();
        for (size_t i = first_pad; i < pads.size(); ++i) refresh_pad(pads[i]);
        survey();
    }
}

void World::refresh_pad(const Pad& p) {
    const double reach = (p.w > 0 ? 0.5 * hypot2(p.w, p.d) : p.r) + p.blend + 6;
    refresh_ground(ground.snap(p.p.x - reach), ground.snap(p.p.y - reach), ground.snap(p.p.x + reach), ground.snap(p.p.y + reach));
}

// ---------------------------------------------------------------------------------------------- faune et monstres

void World::stage_life() {
    // Les zones entre joueurs passent en dernier : elles doivent dépasser toutes les autres en danger.
    std::vector<size_t> turn;
    for (int pass = 0; pass < 2; ++pass) for (size_t i = 0; i < recipe.zones.size(); ++i) if ((recipe.zones[i].risk == Risk::Pvp) == (pass == 1)) turn.push_back(i);
    double worst = 0;
    for (size_t zi : turn) {
        const Zone& z = recipe.zones[zi];
        const bool pvp = z.risk == Risk::Pvp;
        const Recipe::Life& life = recipe.life[zi];
        const double km2 = z.walkable / 1e6;
        const bool wild = z.risk != Risk::Safe;

        // Une bête : espèce, variante tirée à son poids, et deux souches indépendantes pour les robes.
        auto beast = [&](V2 p, int sp, Rng& rng) {
            const Species& s = recipe.species[size_t(sp)];
            Beast b;
            b.p = p; b.species = sp; b.yaw = float(rng.u() * kTau);
            const int v = pick_weighted(rng.u(), int(s.variants.size()), [&](int i) { return s.variants[size_t(i)].weight; });
            b.variant = uint8_t(v < 0 ? 0 : v);
            auto strain = [&] { return pick_weighted(rng.u(), int(s.strains.size()), [&](int i) { return s.strains[size_t(i)].weight; }); };
            b.strain_a = int8_t(strain()); b.strain_b = int8_t(strain());
            return b;
        };
        // Pose un groupe autour d'un point, sur du sol praticable, sans superposer les corps.
        auto gather = [&](V2 c, double radius, int sp, int count, bool fierce, Rng& rng, std::vector<Beast>& out) {
            const double body = dmax(0.7, recipe.species[size_t(sp)].length * 0.7);
            for (int n = 0; n < count; ++n) for (int t = 0; t < 40; ++t) {
                const double a = rng.u() * kTau, away = radius * std::sqrt(rng.u());
                const V2 p = c + polar(a, away);
                if (!(walk.nearest(p) & kDry) || zone.nearest(p) != zi || road_d.linear(p.x, p.y) < 5) continue;
                if (fierce && safe8_.linear(p.x, p.y) < recipe.safe_margin) continue;
                bool clash = false;
                for (auto& o : out) clash = clash || dist(o.p, p) < body + 0.7 * recipe.species[size_t(o.species)].length;
                if (clash) continue;
                out.push_back(beast(p, sp, rng));
                break;
            }
        };
        auto suits = [&](int sp, uint32_t k) {
            const V2 p = zone.node(size_t(k));
            const std::string& h = recipe.habitat[size_t(sp)];
            const double water = fresh8_.v[k], sea = dabs(double(coast.nearest(p)));
            if (h == "water") return water < 14 ? 1.0 : 0.002;
            if (h == "shore") return sea < 46 ? 1.0 : (water < 30 ? 0.5 : 0.03);
            if (h == "wood") return 0.35 + 0.65 * sat(1.6 * double(wet.nearest(p)));
            if (h == "cliff") return 0.25 + 0.75 * sat(dabs(double(prominence_.v[k])) / 12);
            return 0.6;
        };

        if (life.herds > 0) {
            std::vector<uint32_t> open = open_nodes(int(zi), 9, 0, 12);
            Rng rng(key(seed, 800, int64_t(zi)));
            rng.shuffle(open);
            const int want = int(std::floor(life.herds * km2 + 0.5));
            const double gap = 0.62 * std::sqrt(1e6 / life.herds);
            std::vector<V2> mine;
            std::vector<int> used(recipe.species.size(), 0);
            // D'abord chaque espèce promise, là où elle vit le mieux ; ensuite le reste, au gré du terrain.
            std::vector<std::pair<uint32_t, int>> visits;
            for (size_t s = 0; s < life.passive.size(); ++s) {
                std::vector<uint32_t> best;
                for (uint32_t k : open) if (suits(life.passive[s], k) > 0.8) best.push_back(k);
                const std::vector<uint32_t>& from = best.empty() ? open : best;
                for (size_t n = 0; n < from.size() && n < 60; ++n) visits.push_back({from[(n * 7 + s * 13) % from.size()], int(s)});
            }
            for (uint32_t k : open) visits.push_back({k, -1});
            for (auto& visit : visits) {
                const uint32_t k = visit.first;
                if (visit.second < 0 ? int(mine.size()) >= want : used[size_t(life.passive[size_t(visit.second)])] > 0) continue;
                const V2 p = zone.node(size_t(k));
                bool clash = false;
                for (auto& o : mine) clash = clash || dist(o, p) < (visit.second < 0 ? gap : 0.6 * gap);
                for (auto& r : ruins) clash = clash || dist(r.p, p) < r.r + 10;
                if (clash) continue;
                // Une espèce déjà fréquente ici laisse la place aux autres.
                const int sp = visit.second >= 0 ? visit.second : pick_weighted(rng.u(), int(life.passive.size()), [&](int i) {
                    const int s = life.passive[size_t(i)];
                    return suits(s, k) / (1 + 0.6 * used[size_t(s)]);
                });
                if (sp < 0) break;
                Herd h;
                h.species = life.passive[size_t(sp)]; h.zone = int(zi); h.graze = p;
                ++used[size_t(h.species)];
                const auto size = recipe.herd_size[size_t(h.species)];
                const int count = size.first + int(rng.below(uint32_t(size.second - size.first + 1)));
                h.r = 6 + 2.4 * std::sqrt(double(count)) * recipe.species[size_t(h.species)].length;
                gather(p, h.r, h.species, count, false, rng, h.beasts);
                if (h.beasts.empty()) continue;
                // Une journée : brouter ici, boire au plus près, dormir dans un creux.
                h.drink = h.rest = p;
                double water = 1e9, calm = 1e9;
                for (int t = 0; t < 220; ++t) {
                    const double a = rng.u() * kTau, away = 30 + 210 * rng.u();
                    const V2 q = p + polar(a, away);
                    const size_t m = zone.near(q);
                    if (zone.v[m] != zi || !(walk.nearest(q) & kDry) || travel.v[m] > kFar / 2) continue;
                    const double dry = dmin(double(fresh8_.v[m]), 40 + dabs(double(coast.nearest(q)))) + 0.05 * dist(p, q);
                    if (dry < water) { water = dry; h.drink = q; }
                    const double nook = prominence_.v[m] + 0.04 * dist(p, q) - 0.02 * dmin(200, double(road8_.v[m]));
                    if (nook < calm) { calm = nook; h.rest = q; }
                }
                h.id = numbered("herd_" + z.id, int(mine.size()) + 1);
                mine.push_back(p);
                herds.push_back(h);
            }
        }
        if (life.camps <= 0 || !wild) continue;

        // Un camp mélange les rôles : on affronte un groupe, pas une liste de copies.
        auto cost = [&](int sp) {
            const std::string& r = recipe.role[size_t(sp)];
            return r == "swarm" ? 0.6 : (r == "elite" ? 3.0 : (r == "tank" ? 1.6 : (r == "brute" ? 1.4 : 1.1)));
        };
        const auto span = travel_span_[zi];
        auto depth = [&](V2 p) { return sat((travel.nearest(p) - span.first) / dmax(1, double(span.second) - span.first)); };
        auto fill = [&](Camp& c, double budget, Rng& rng) {
            const int here = level_at(c.p, int(zi));
            std::vector<int> count(recipe.species.size(), 0);
            for (int turn = 0; turn < 12 && budget > 0.5; ++turn) {
                const int pick = pick_weighted(rng.u(), int(life.hostile.size()), [&](int i) {
                    const int s = life.hostile[size_t(i)];
                    const std::string& role = recipe.role[size_t(s)];
                    if (cost(s) > budget + 0.4 || (role == "elite" && count[size_t(s)] > 0)) return 0.0;
                    bool same_role = false;
                    for (size_t o = 0; o < count.size(); ++o) same_role = same_role || (count[o] > 0 && int(o) != s && recipe.role[o] == role);
                    const double fit = dexp(-sq((recipe.species[size_t(s)].level - here) / 4.0));
                    return (0.12 + fit) * suits(s, uint32_t(zone.near(c.p))) / (1 + count[size_t(s)]) * (same_role ? 0.5 : 1);
                });
                if (pick < 0) break;
                const int s = life.hostile[size_t(pick)];
                const int n = recipe.role[size_t(s)] == "swarm" ? 2 + int(rng.below(2)) : 1;
                const size_t before = c.beasts.size();
                gather(c.p, c.r, s, n, true, rng, c.beasts);
                count[size_t(s)] += int(c.beasts.size() - before);
                budget -= cost(s) * n;
            }
        };
        int index = 0;
        std::vector<V2> mine;
        for (auto& r : ruins) {
            if (r.zone != int(zi)) continue;
            Rng rng(key(seed, 811, int64_t(zi), index));
            if (rng.chance(recipe.guard_share)) {
                Camp c;
                c.id = numbered("guard_" + z.id, index + 1); c.kind = "ruin"; c.ruin = r.id; c.zone = int(zi);
                c.p = {r.core.x, r.core.y}; c.r = r.r * 0.7;
                fill(c, 3.4 + 2.6 * depth(r.p), rng);
                if (!c.beasts.empty()) camps.push_back(c);
            }
            mine.push_back(r.p);
            ++index;
        }
        for (auto& m : recipe.roamers) {
            if (m.zone != int(zi)) continue;
            // Un géant qui tourne : six étapes en boucle, toutes atteignables à pied.
            Rng rng(key(seed, 812, int64_t(zi), m.species));
            std::vector<uint32_t> open = open_nodes(int(zi), 0, recipe.safe_margin, 0);
            rng.shuffle(open);
            Camp c;
            c.id = "roam_" + recipe.species[size_t(m.species)].id; c.kind = "roaming"; c.zone = int(zi); c.r = 8;
            for (double scale : {1.0, 0.75, 0.5}) {
                if (c.loop.size() == 6) break;
                for (uint32_t k : open) {
                    const V2 centre = zone.node(size_t(k));
                    c.loop.clear();
                    for (int s = 0; s < 6; ++s) {
                        const V2 q = centre + polar(s * kTau / 6, scale * m.loop / kTau);
                        const size_t n = zone.near(q);
                        if (zone.v[n] != zi || !(walk.nearest(q) & kDry) || travel.v[n] > kFar / 2 || rift.nearest(q) < 30) break;
                        c.loop.push_back(zone.node(n));
                    }
                    if (c.loop.size() == 6) break;
                }
            }
            if (c.loop.size() < 6) { error += "aucune ronde pour " + c.id + "\n"; continue; }
            c.p = c.loop[0];
            c.beasts.push_back(beast(c.p, m.species, rng));
            mine.push_back(c.p);
            camps.push_back(c);
        }
        std::vector<uint32_t> open = open_nodes(int(zi), recipe.road_margin + 12, recipe.safe_margin + 14, 34);
        Rng rng(key(seed, 810, int64_t(zi)));
        rng.shuffle(open);
        auto threat = [&] {
            double sum = 0;
            for (auto& c : camps) if (c.zone == int(zi)) for (auto& b : c.beasts) sum += recipe.species[size_t(b.species)].level;
            return z.walkable > 0 ? sum / (z.walkable / 1e4) : 0;
        };
        const int want = int(std::floor(life.camps * km2 + 0.5));
        int made = 0;
        for (double spread : {0.66, 0.54, 0.44, 0.36}) {
            const double gap = spread * std::sqrt(1e6 / life.camps);
            for (uint32_t k : open) {
                if (made >= want && !(pvp && threat() < 1.25 * worst)) break;
                const V2 p = zone.node(size_t(k));
                if (rift.nearest(p) < 30) continue;
                bool clash = false;
                for (auto& o : mine) clash = clash || dist(o, p) < gap;
                if (clash) continue;
                Camp c;
                c.id = numbered("camp_" + z.id, made + 1); c.kind = "wild"; c.zone = int(zi); c.p = p; c.r = 9 + 5 * rng.u();
                fill(c, 2.2 + 2.6 * depth(p) + 1.2 * rng.u() + (pvp ? 0.8 : 0), rng);
                if (c.beasts.empty()) continue;
                mine.push_back(p);
                camps.push_back(c);
                ++made;
            }
            if (made >= want && !(pvp && threat() < 1.25 * worst)) break;
        }
        if (!pvp) worst = dmax(worst, threat());
    }
}

// ---------------------------------------------------------------------------------------------- trouvailles et ressources

void World::stage_finds() {
    for (size_t zi = 0; zi < recipe.zones.size(); ++zi) {
        const Zone& z = recipe.zones[zi];
        const double km2 = z.walkable / 1e6;
        const bool pvp = z.risk == Risk::Pvp;
        std::vector<uint32_t> open = open_nodes(int(zi), 14, 0, 16);
        for (size_t ti = 0; ti < recipe.tiers.size(); ++ti) {
            const Recipe::Tier& tier = recipe.tiers[ti];
            if (z.risk == Risk::Arena) continue;
            Rng rng(key(seed, 820, int64_t(zi), int64_t(ti)));
            const std::vector<std::string>* items = &tier.items;
            for (auto& o : tier.by_zone) if (o.first == int(zi)) items = &o.second;
            std::vector<V3> sites;
            std::vector<std::string> homes;
            const int want = std::max(2, int(std::floor(tier.sites * km2 * (pvp ? recipe.pvp_bonus : 1) + 0.5)));
            if (tier.where == "ruin") {
                for (auto& r : ruins) if (r.zone == int(zi)) for (auto& c : r.caches) { sites.push_back(c); homes.push_back(r.id); }
            } else {
                // Une merveille se mérite : loin des abris, loin des chemins, dans un creux ou sur une hauteur.
                const bool remote = tier.where == "remote";
                const auto span = travel_span_[zi];
                struct Spot { double score; uint32_t k; };
                std::vector<Spot> spots;
                for (uint32_t k : open) {
                    const V2 p = zone.node(size_t(k));
                    if (rift.nearest(p) < 26) continue;
                    const double far = sat((travel.v[k] - span.first) / dmax(1, double(span.second) - span.first)), rd = road8_.v[k];
                    const double nook = sat(dabs(double(prominence_.v[k])) / 14);
                    const double worth = remote ? 1.3 * far + 0.8 * nook + 0.6 * sat(rd / 200) : 0.5 * nook + 0.4 * sat(rd / 60);
                    spots.push_back({worth + (remote ? 0.7 : 1.6) * rng.u(), k});
                }
                std::sort(spots.begin(), spots.end(), [](const Spot& a, const Spot& b) { return a.score != b.score ? a.score > b.score : a.k < b.k; });
                const double gap = remote ? 90 : 38;
                for (auto& s : spots) {
                    if (int(sites.size()) >= want) break;
                    const V2 p = zone.node(size_t(s.k)) + V2{rng.range(-2.5, 2.5), rng.range(-2.5, 2.5)};
                    bool clash = false;
                    for (auto& o : sites) clash = clash || dist({o.x, o.y}, p) < gap;
                    for (auto& o : finds) clash = clash || dist({o.p.x, o.p.y}, p) < 22;
                    for (auto& r : ruins) clash = clash || dist(r.p, p) < r.r + 4;
                    if (clash || !(walk.nearest(p) & kDry)) continue;
                    sites.push_back({p.x, p.y, height(p.x, p.y)});
                    homes.push_back("");
                }
            }
            for (size_t i = 0; i < sites.size(); ++i) {
                Find f;
                f.id = numbered("find_" + z.id + "_" + tier.id, int(i) + 1);
                f.tier = tier.id; f.zone = int(zi); f.p = sites[i]; f.ruin = homes[i]; f.hint = tier.hint;
                f.item = (*items)[rng.below(uint32_t(items->size()))];
                finds.push_back(f);
            }
        }
        for (size_t oi = 0; oi < recipe.ores.size(); ++oi) {
            const Recipe::Ore& ore = recipe.ores[oi];
            if (std::find(ore.zones.begin(), ore.zones.end(), int(zi)) == ore.zones.end()) continue;
            Rng rng(key(seed, 830, int64_t(zi), int64_t(oi)));
            std::vector<uint32_t> spots = open_nodes(int(zi), 7, 0, 6);
            rng.shuffle(spots);
            const int want = std::max(2, int(std::floor(ore.per_km2 * km2 + 0.5)));
            const double gap = dmax(14, 0.5 * std::sqrt(1e6 / ore.per_km2));
            std::vector<V2> mine;
            for (int pass = 0; pass < 2 && int(mine.size()) < want; ++pass) for (uint32_t k : spots) {
                if (int(mine.size()) >= want) break;
                const V2 p = zone.node(size_t(k)) + V2{rng.range(-3, 3), rng.range(-3, 3)};
                if (!(walk.nearest(p) & kDry) || river_d.linear(p.x, p.y) < 3.5) continue;
                const double water = fresh8_.linear(p.x, p.y), sea = dabs(coast.linear(p.x, p.y)), steep = dabs(prominence_.linear(p.x, p.y));
                const bool fits = ore.habitat == "water" ? water < 16 : ore.habitat == "shore" ? sea < 40 : ore.habitat == "cliff" ? steep > 3.5 : ore.habitat == "wood" ? wet.linear(p.x, p.y) > 0.3 : true;
                if (!fits && pass == 0) continue;
                bool clash = false;
                for (auto& o : mine) clash = clash || dist(o, p) < gap;
                if (clash) continue;
                mine.push_back(p);
                Node n;
                n.id = numbered("node_" + z.id + "_" + ore.id, int(mine.size()));
                n.item = ore.id; n.kind = ore.kind; n.zone = int(zi); n.p = {p.x, p.y, height(p.x, p.y)}; n.yaw = float(rng.u() * kTau);
                nodes.push_back(n);
            }
        }
    }
}

// Une moitié des sites sert aux rotations paires, l'autre aux impaires : jamais deux fois de suite au même endroit.
std::vector<int> World::active_finds(uint64_t k0, uint64_t k1, int64_t rotation) const {
    std::vector<int> out;
    for (size_t zi = 0; zi < recipe.zones.size(); ++zi) for (size_t ti = 0; ti < recipe.tiers.size(); ++ti) {
        struct Draw { uint64_t h; int i; };
        std::vector<Draw> pool;
        int total = 0;
        for (size_t i = 0; i < finds.size(); ++i) {
            if (finds[i].zone != int(zi) || finds[i].tier != recipe.tiers[ti].id) continue;
            if (((total++ ^ rotation) & 1) != 0) continue;
            const uint64_t words[3] = {seed, uint64_t(rotation), uint64_t(i)};
            pool.push_back({siphash(k0, k1, words, 3), int(i)});
        }
        std::sort(pool.begin(), pool.end(), [](const Draw& a, const Draw& b) { return a.h != b.h ? a.h < b.h : a.i < b.i; });
        const size_t want = size_t(std::ceil(recipe.tiers[ti].share * total));
        for (size_t i = 0; i < pool.size() && i < want; ++i) out.push_back(pool[i].i);
    }
    std::sort(out.begin(), out.end());
    return out;
}

// ---------------------------------------------------------------------------------------------- lieux-dits

void World::stage_names() {
    std::vector<std::string> used;
    for (auto& p : places) used.push_back(p.name);
    for (auto& r : ruins) used.push_back(r.name);
    for (size_t zi = 0; zi < recipe.zones.size(); ++zi) {
        const Zone& z = recipe.zones[zi];
        const std::vector<uint32_t>& all = zone_nodes_[zi];
        if (all.empty() || z.risk == Risk::Arena) continue;
        const int want = int(clamp(std::floor(z.area / 62000), 2, 9));
        // Points les plus éloignés les uns des autres : chaque lieu-dit a son propre territoire.
        Rng rng(key(seed, 840, int64_t(zi)));
        std::vector<uint32_t> picks;
        std::vector<double> away(all.size(), 1e18);
        std::vector<size_t> dry;
        for (size_t n = 0; n < all.size(); ++n) if (walk.nearest(zone.node(size_t(all[n]))) & kDry) dry.push_back(n);
        if (dry.empty()) continue;
        size_t next = dry[rng.below(uint32_t(dry.size()))];
        while (int(picks.size()) < want) {
            picks.push_back(all[next]);
            const V2 p = zone.node(size_t(all[next]));
            double best = -1;
            for (size_t n : dry) {
                away[n] = dmin(away[n], dist(p, zone.node(size_t(all[n]))));
                if (away[n] > best) { best = away[n]; next = n; }
            }
            if (best < 60) break;
        }
        for (size_t i = 0; i < picks.size(); ++i) {
            // Le nom décrit ce qu'on voit : on mesure le territoire avant de le baptiser.
            double prom = 0, steep = 0, water = 0, sea = 0, far = 0;
            int count = 0;
            const V2 c = zone.node(size_t(picks[i]));
            for (uint32_t k : all) {
                const V2 p = zone.node(size_t(k));
                const double d = dist(p, c);
                bool mine = true;
                for (uint32_t o : picks) mine = mine && dist(p, zone.node(size_t(o))) >= d - 1e-9;
                if (!mine) continue;
                ++count;
                prom += prominence_.v[k];
                steep += (walk.nearest(p) & kSteep) ? 1 : 0;
                water += fresh8_.v[k] < 24 ? 1 : 0;
                sea += coast.nearest(p) > -30 ? 1 : 0;
                far = dmax(far, d);
            }
            if (!count) continue;
            prom /= count; steep /= count; water /= count; sea /= count;
            Subarea s;
            s.zone = int(zi); s.p = c; s.r = far;
            s.feature = sea > 0.42 ? "shore" : steep > 0.42 ? "cliff" : water > 0.24 ? "water" : prom > 1.6 ? "crest" : prom < -1.6 ? "vale" : steep > 0.2 ? "slope" : "flat";
            const std::vector<Recipe::Head>* heads = nullptr;
            for (auto& f : recipe.heads) if (f.first == s.feature) heads = &f.second;
            const std::vector<std::string>* tails = nullptr;
            for (auto& f : recipe.tails) if (f.first == z.biome) tails = &f.second;
            for (int t = 0; t < 200 && s.name.empty(); ++t) {
                if (!heads || heads->empty()) break;
                const Recipe::Head& head = (*heads)[rng.below(uint32_t(heads->size()))];
                const bool tail = tails && !tails->empty() && rng.chance(0.72);
                const Recipe::Adjective& a = recipe.adjectives[rng.below(uint32_t(recipe.adjectives.size()))];
                const std::string name = head.text + " " + (tail ? (*tails)[rng.below(uint32_t(tails->size()))] : (head.feminine ? a.f : a.m));
                if (std::find(used.begin(), used.end(), name) == used.end()) s.name = name;
            }
            if (s.name.empty()) continue;
            used.push_back(s.name);
            s.id = numbered("area_" + z.id, int(i) + 1);
            subareas.push_back(s);
        }
    }
}

void World::stage_dungeons() {
    for (auto& rules : recipe.dungeons) {
        Print p;
        p.text(rules.id.c_str());
        p.text(rules.variant.c_str());
        dungeons.push_back(make_dungeon(rules, key(seed, 950, int64_t(p.h >> 1))));
        if (!dungeons.back().proof.ok()) error += "donjon sans preuve de fin : " + rules.id + " " + rules.variant + "\n";
    }
}

// Chaque semaine, une partie des sentiers migrateurs se ferme. Jamais tous, jamais aucun : la carte bouge,
// et les chemins permanents suffisent à relier tous les lieux.
std::vector<int> World::closed_paths(int week) const {
    std::vector<int> moving;
    for (size_t i = 0; i < paths.size(); ++i) if (paths[i].migrates) moving.push_back(int(i));
    if (moving.size() < 2) return {};
    Rng rng(key(seed, 860, week));
    rng.shuffle(moving);
    moving.resize(1 + rng.below(uint32_t(moving.size()) - 1));
    std::sort(moving.begin(), moving.end());
    return moving;
}

// ---------------------------------------------------------------------------------------------- preuves

// Inonde tout ce qu'un marcheur atteint depuis l'extérieur, en acceptant les chutes et les pentes trop raides pour lui
// (jusqu'à 52 degrés), mais sans passer les seuils. Il ne doit entrer nulle part dans une zone entre joueurs.
size_t World::pvp_leaks(std::vector<V2>* where) const {
    std::vector<uint8_t> seen(walk.v.size(), 0), cut(walk.v.size(), 0);
    for (auto& g : gates) {
        if (g.kind != "ford") continue;
        for (int j = walk.snap(g.neck.y - 34); j <= walk.snap(g.neck.y + 34); ++j) for (int q = walk.snap(g.neck.x - 34); q <= walk.snap(g.neck.x + 34); ++q)
            if (dist(walk.node(q, j), g.neck) < 34) cut[size_t(j) * kN + size_t(q)] = 1;
    }
    auto inside = [&](size_t k) { const uint8_t z = zone.nearest(walk.node(k)); return z != kNoZone && recipe.zones[z].risk == Risk::Pvp; };
    std::vector<uint32_t> stack;
    for (auto& p : places) {
        if (recipe.zones[size_t(recipe.zone_index(p.zone))].risk == Risk::Pvp) continue;
        const size_t k = walk.near(p.p);
        if (!seen[k]) { seen[k] = 1; stack.push_back(uint32_t(k)); }
    }
    size_t leaks = 0;
    while (!stack.empty()) {
        const uint32_t k = stack.back();
        stack.pop_back();
        if (inside(k)) { ++leaks; if (where) where->push_back(walk.node(size_t(k))); continue; }
        const int i = int(k) % kN, j = int(k) / kN;
        for (int d = 0; d < 8; ++d) {
            const int x = i + kDx[d], y = j + kDy[d];
            if (!walk.in(x, y)) continue;
            const size_t m = size_t(y) * kN + size_t(x);
            if (seen[m] || cut[m] || (walk.v[m] & (kVoid | kDeep))) continue;
            if (double(ground.v[m]) - ground.v[k] > 1.28 * kCell * kDl[d]) continue;
            seen[m] = 1;
            stack.push_back(uint32_t(m));
        }
    }
    return leaks;
}

void World::measure_zones() {
    for (size_t zi = 0; zi < recipe.zones.size(); ++zi) {
        Zone& z = recipe.zones[zi];
        // Menace : niveaux des monstres hostiles, par hectare praticable. Recul : temps de retour vers l'abri.
        double threat = 0;
        for (auto& c : camps) if (c.zone == int(zi)) for (auto& b : c.beasts) threat += recipe.species[size_t(b.species)].level;
        std::vector<float> t;
        for (uint32_t k : zone_nodes_[zi]) if (travel.v[k] < kFar / 2) t.push_back(travel.v[k]);
        std::sort(t.begin(), t.end());
        z.threat = z.walkable > 0 ? threat / (z.walkable / 1e4) : 0;
        z.retreat = t.empty() ? 0 : t[t.size() / 2];
        z.danger = int(std::floor(z.threat * 10 + z.retreat / 12 + 0.5));
    }
}

bool World::all_checks_pass() const {
    for (auto& c : checks) if (!c.ok) return false;
    return !checks.empty() && error.empty();
}

const char* stream_fault(size_t i, const std::vector<River>& rivers, const std::vector<Fall>& falls, bool chasm, bool* above) {
    const River& r = rivers[i];
    if (r.pts.empty()) return "n'a pas d'eau";
    const V3 e = r.pts.back();
    bool rises = false, leaps = false, ends = chasm || e.z < 0.3;
    for (size_t k = 1; k < r.pts.size(); ++k) rises = rises || r.pts[k].z > r.pts[k - 1].z + 1e-6;
    for (auto& f : falls) leaps = leaps || len3(f.top - e) < 0.01;
    for (size_t o = 0; o < rivers.size(); ++o) if (o != i) for (auto& q : rivers[o].pts) ends = ends || (hypot2(q.x - e.x, q.y - e.y) < 14 && dabs(q.z - e.z) < 1.5);
    if (above) *above = leaps;
    if (rises) return "remonte";
    if (!leaps && !ends) return "ne mène nulle part";
    // Au-dessus d'une chute, l'eau perce le rebord de la carapace : cette entaille-là est voulue.
    return r.dug >= (leaps ? 14 : 8) ? "creuse une tranchée" : nullptr;
}

void World::stage_proofs() {
    measure_zones();
    auto add = [&](const char* id, const char* text, bool ok, double value) { checks.push_back({id, text, ok, value}); };
    auto reached = [&](V2 p, double r) {
        for (int j = zone.snap(p.y - r); j <= zone.snap(p.y + r); ++j) for (int i = zone.snap(p.x - r); i <= zone.snap(p.x + r); ++i)
            if (travel.at(i, j) < kFar / 2 && dist(zone.node(i, j), p) <= r + 6) return true;
        return false;
    };
    auto risk_at = [&](V2 p) { const uint8_t z = zone.nearest(p); return z == kNoZone ? Risk::Frontier : recipe.zones[z].risk; };

    int lost = 0;
    for (auto& p : places) lost += !reached(p.p, p.r);
    add("places_reachable", "Tous les lieux se rejoignent à pied depuis un abri", lost == 0, lost);
    const size_t leaks = pvp_leaks();
    add("pvp_closed", "À pied, on n'entre en zone entre joueurs que par un seuil", leaks == 0, double(leaks));
    int least = 99;
    for (size_t zi = 0; zi < recipe.zones.size(); ++zi) {
        if (recipe.zones[zi].risk != Risk::Pvp) continue;
        int n = 0;
        for (auto& g : gates) n += g.zone == recipe.zones[zi].id && reached(g.a, 10) && reached(g.b, 12);
        least = std::min(least, n);
    }
    add("pvp_gates", "Chaque zone entre joueurs a au moins trois seuils praticables", least >= 3, least);
    double buffer = 1e9;
    for (size_t k = 0; k < zone.v.size(); ++k) if (zone.v[k] != kNoZone && recipe.zones[zone.v[k]].risk == Risk::Pvp) buffer = dmin(buffer, safe8_.v[k]);
    add("pvp_buffer", "Une bande sans combat entre joueurs sépare les seuils des zones sûres (120 m au moins)", buffer >= 120, buffer);
    double calm = 0, harsh = 1e9;
    for (auto& z : recipe.zones) if (z.risk == Risk::Pvp) harsh = dmin(harsh, z.threat); else calm = dmax(calm, z.threat);
    add("pvp_most_dangerous", "Les zones entre joueurs sont les plus dangereuses de la carte", harsh > calm, calm > 0 ? harsh / calm : 0);
    double nearest_foe = 1e9, near_road = 1e9;
    for (auto& c : camps) for (auto& b : c.beasts) {
        nearest_foe = dmin(nearest_foe, safe8_.linear(b.p.x, b.p.y));
        for (auto& r : paths) if (r.main) for (size_t i = 0; i < r.pts.size(); i += 4) near_road = dmin(near_road, dist({r.pts[i].x, r.pts[i].y}, b.p));
    }
    add("safe_zones_calm", "Aucun monstre à moins de 45 m d'une zone sûre", nearest_foe >= recipe.safe_margin - 1, nearest_foe);
    add("main_roads_calm", "Aucun monstre à moins de 16 m d'une grande route", near_road >= recipe.road_margin, near_road);

    double gap = 1e9;
    int bad = 0;
    for (auto& a : arches) for (int s = 0; s < 2; ++s) {
        const V2 p = s ? a.b : a.a;
        const double z = s ? a.zb : a.za, yaw = s ? a.yaw_b : a.yaw_a;
        bad += !reached(p, 9) || risk_at(p) == Risk::Pvp || risk_at(p) == Risk::Arena || zone_at(p.x, p.y) != (s ? a.zone_b : a.zone_a);
        for (int foot = -1; foot <= 1; foot += 2) { const V2 q = local_to(p, yaw, 0, foot * 4.15); bad += dabs(height(q.x, q.y) - z) > 0.8; }  // ses deux pieds portent
        for (auto& g : gates) gap = dmin(gap, dmin(dist(g.a, p), dist(g.b, p)));
    }
    add("arches", "Chaque portail s'atteint à pied, les deux pieds au sol, hors des zones entre joueurs et loin de leurs seuils", bad == 0 && gap >= recipe.arch_gate_distance && arches.size() == recipe.arches.size(), gap);

    bad = 0;
    for (auto& r : ruins) bad += !r.open;
    int shut = 0;
    for (auto& p : places) shut += !p.dungeon.empty();
    for (auto& d : doors) shut -= d.open;
    add("doors_open", "Devant chaque donjon, la porte est dégagée et le chemin y mène", shut == 0, shut);
    add("ruins_open", "Entrée, cœur et caches de chaque ruine sont accessibles", bad == 0 && ruins.size() == recipe.ruins.size(), bad);
    bad = 0;
    for (auto& r : ruins) for (auto& p : r.pieces) {
        const Part k = Part(p.kind);
        if (k != Part::Arch && k != Part::Lintel && k != Part::Channel) continue;
        for (int s : {int(p.lean_a), int(p.lean_b)}) {
            if (s < 0 || s >= int(r.pieces.size())) { ++bad; continue; }
            const Piece& q = r.pieces[size_t(s)];
            bad += (q.variant & 1) || double(q.z) + q.sz < p.z - 0.05;  // l'appui monte au moins jusqu'à la naissance
        }
    }
    add("ruins_supported", "Aucune arche ni dalle ne flotte : chacune repose sur deux appuis entiers", bad == 0, bad);

    bad = 0;
    for (int week = 1; week <= 52; ++week) {
        const std::vector<int> closed = closed_paths(week);
        std::vector<std::string> seen{"quay_square"};
        for (size_t h = 0; h < seen.size(); ++h) for (size_t i = 0; i < paths.size(); ++i) {
            if (paths[i].inside || std::find(closed.begin(), closed.end(), int(i)) != closed.end()) continue;
            const std::string* o = paths[i].from == seen[h] ? &paths[i].to : (paths[i].to == seen[h] ? &paths[i].from : nullptr);
            if (o && std::find(seen.begin(), seen.end(), *o) == seen.end()) seen.push_back(*o);
        }
        for (auto& p : places) bad += p.zone != "halmyre_roofs" && std::find(seen.begin(), seen.end(), p.id) == seen.end();
        for (auto& g : gates) bad += std::find(seen.begin(), seen.end(), g.id) == seen.end();
    }
    add("weekly_paths", "Pendant 52 semaines, les sentiers qui se ferment n'isolent aucun lieu", bad == 0, bad);

    double tilt = 0, away = 0;
    for (auto& p : plots) {
        double s, c;
        sincos(p.yaw, s, c);
        double lo = 1e9, hi = -1e9;
        for (double u : {-0.5, 0.0, 0.5}) for (double v : {-0.5, 0.0, 0.5}) {
            const double x = p.p.x + u * p.w * c - v * p.d * s, y = p.p.y + u * p.w * s + v * p.d * c, z = height(x, y);
            lo = dmin(lo, z); hi = dmax(hi, z);
        }
        tilt = dmax(tilt, hi - lo);
        away = dmax(away, road8_.linear(p.p.x, p.p.y) - 0.5 * p.d);
    }
    add("plots_flat", "Les terrains des joueurs sont plats (0,6 m au plus)", tilt <= 0.6 && plots.size() == recipe.plots.size(), tilt);
    bad = 0;
    for (auto& p : plots) bad += !reached(p.p, 0.5 * p.d);
    for (auto& r : ruins) bad += !reached({r.entrance.x, r.entrance.y}, 8);
    add("sites_reachable", "Terrains et ruines se rejoignent à pied", bad == 0, bad);
    add("plots_served", "Chaque terrain est à moins de 60 m d'un chemin", away <= 60, away);

    bad = 0;
    for (auto& f : finds) bad += !reached({f.p.x, f.p.y}, 8);
    for (auto& n : nodes) bad += !reached({n.p.x, n.p.y}, 8);
    add("finds_reachable", "Trouvailles et ressources s'atteignent toutes à pied", bad == 0, bad);
    bad = 0;
    for (auto& h : herds) bad += !reached(h.graze, 9) || !reached(h.drink, 9) || !reached(h.rest, 9);
    add("herds_reachable", "Les troupeaux broutent, boivent et dorment à des endroits accessibles", bad == 0, bad);

    double steepest = 0;
    bad = 0;
    for (auto& r : paths) for (size_t i = 2; i + 2 < r.pts.size(); ++i) {
        const V3 a = r.pts[i - 2], b = r.pts[i + 2], p = r.pts[i];
        double run = 0;
        for (size_t n = i - 2; n < i + 2; ++n) run += dist({r.pts[n].x, r.pts[n].y}, {r.pts[n + 1].x, r.pts[n + 1].y});
        if (r.main) steepest = dmax(steepest, dabs(b.z - a.z) / dmax(1, run));
        if (dabs(height(p.x, p.y) - p.z) < 0.7) continue;
        bool deck = false;
        for (auto& c : crossings) deck = deck || seg_dist({p.x, p.y}, {c.a.x, c.a.y}, {c.b.x, c.b.y}) < 5;
        bad += !deck;
    }
    add("main_roads_slope", "Les grandes routes restent sous 35 degrés", steepest < 0.70, steepest);
    add("paths_carried", "Chaque mètre de chemin est porté par le sol ou par une passerelle", bad == 0, bad);

    const size_t trips = stumbles();
    add("paths_walked", "Un corps suit chaque chemin, chaque pont et chaque gué sans tomber ni buter", trips == 0, double(trips));

    const std::vector<std::string> gaps = unbuilt();
    for (auto& g : gaps) error += "ville haute, " + g + "\n";
    add("upper_city_whole", "Rien ne manque à la ville haute : ses rues ont des maisons, ses quais se rejoignent, ses arbres sont plantés", gaps.empty(), double(gaps.size()));
    bad = 0;
    for (auto& v : recipe.vistas) for (auto& h : hidden(v)) { ++bad; error += "belvédère, " + h + "\n"; }
    add("vistas_open", "De chaque belvédère, on voit ce qu'il promet : rien ne s'est mis devant", bad == 0, bad);

    bad = 0;
    double trench = 0;
    for (size_t i = 0; i < rivers.size(); ++i) {
        const River& r = rivers[i];
        bool leaps = false;
        const char* fault = stream_fault(i, rivers, falls, rift.nearest({r.pts.back().x, r.pts.back().y}) < kRiftHalf, &leaps);
        if (!leaps) trench = dmax(trench, r.dug);
        if (fault) { ++bad; error += "le ruisseau né en " + std::to_string(int(r.pts[0].x)) + " " + std::to_string(int(r.pts[0].y)) + " " + fault + "\n"; }
    }
    add("streams_run", "Chaque ruisseau descend jusqu'à la mer, un gouffre ou un autre ruisseau, sans creuser de tranchée (8 m au plus)", bad == 0, trench);

    bad = 0;
    for (auto& d : dungeons) bad += !d.proof.ok();
    add("dungeons_finishable", "Chaque donjon se termine, sans impasse, rencontres dans l'ordre", bad == 0 && dungeons.size() == recipe.dungeons.size(), double(dungeons.size()));
    prove_night();
}

uint64_t World::fingerprint() const {
    Print p;
    p.u64(seed);
    for (float h : ground.v) p.cm(h);
    for (uint8_t z : zone.v) p.byte(z);
    for (uint8_t w : walk.v) p.byte(w);
    auto v2 = [&](V2 q) { p.cm(q.x); p.cm(q.y); };
    auto v3 = [&](V3 q) { p.cm(q.x); p.cm(q.y); p.cm(q.z); };
    auto part = [&](const Piece& q) { p.byte(q.kind); p.byte(q.variant); for (float f : {q.x, q.y, q.z, q.yaw, q.sx, q.sy, q.sz}) p.cm(f); };
    for (auto& r : paths) { p.text(r.id.c_str()); for (auto& q : r.pts) v3(q); }
    for (auto& r : rivers) for (auto& q : r.pts) v3(q);
    for (auto& g : gates) { p.text(g.id.c_str()); v2(g.a); v2(g.b); }
    for (auto& a : arches) { p.text(a.id.c_str()); v2(a.a); v2(a.b); }
    for (auto& c : crossings) { v3(c.a); v3(c.b); }
    for (auto& q : plots) { p.text(q.id.c_str()); v2(q.p); p.cm(q.yaw); }
    for (auto& r : ruins) { p.text(r.id.c_str()); v2(r.p); for (auto& q : r.pieces) part(q); }
    for (auto& t : towns) { p.text(t.id.c_str()); for (auto& q : t.pieces) part(q); }
    for (auto& t : planted) { p.text(t.plant.c_str()); v3(t.p); p.cm(t.yaw); p.cm(t.scale); }
    for (auto& f : falls) { p.text(f.id.c_str()); p.cm(f.width); for (auto& q : f.path) v3(q); }
    for (auto& d : doors) { p.text(d.id.c_str()); v2(d.p); p.cm(d.z); p.cm(d.yaw); }
    auto beasts = [&](const std::vector<Beast>& l) { for (auto& b : l) { v2(b.p); p.i(b.species); p.byte(b.variant); p.i(b.strain_a); p.i(b.strain_b); } };
    for (auto& h : herds) { p.text(h.id.c_str()); v2(h.drink); v2(h.rest); beasts(h.beasts); }
    for (auto& c : camps) { p.text(c.id.c_str()); beasts(c.beasts); }
    for (auto& f : finds) { p.text(f.id.c_str()); p.text(f.item.c_str()); v3(f.p); }
    for (auto& n : nodes) { p.text(n.id.c_str()); v3(n.p); }
    for (auto& s : subareas) { p.text(s.name.c_str()); v2(s.p); }
    for (auto& d : dungeons) p.u64(aelyra::world::fingerprint(d));
    return p.h;
}

}  // namespace aelyra::world
