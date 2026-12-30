// Ce qui est bâti hors d'Oréa : haltes, Chemin du Milieu, Longue Jetée, Lauze, sentiers, et les preuves de tout cela.
#include "land.h"

#include "fields.h"

#include <algorithm>
#include <cstdio>
#include <queue>

namespace aelyra::world {
namespace {

constexpr int kC = 505;
constexpr double kTrailSlope = 0.42;         // pente la plus forte d'un sentier
V2 local(V2 o, double yaw, double x, double y) { double s, c; sincos(yaw, s, c); return {o.x + x * c - y * s, o.y + x * s + y * c}; }
V2 within(V2 o, double yaw, V2 p) { double s, c; sincos(yaw, s, c); const V2 v = p - o; return {v.x * c + v.y * s, v.y * c - v.x * s}; }  // l'inverse
double heading(V2 d) { return datan2(d.y, d.x); }

// Donne à un chemin un profil sans marche. Déblai et remblai s'équilibrent : on prend le milieu entre le profil qui ne fait que
// creuser et celui qui ne fait que combler. Les deux respectent la pente permise, donc leur milieu aussi. Les bouts restent à la
// hauteur du sol. Rien ne passe sous la marée haute : dans un marais, le chemin devient une levée.
void grade(std::vector<V3>& pts, double slope, bool loop) {
    const size_t n = pts.size();
    if (n < 2) return;
    std::vector<double> run(n, 0), cut(n), fill(n);
    for (size_t i = 0; i < n; ++i) cut[i] = fill[i] = pts[i].z;
    for (size_t i = 1; i < n; ++i) run[i] = run[i - 1] + dist({pts[i - 1].x, pts[i - 1].y}, {pts[i].x, pts[i].y});
    const double first = pts[0].z, last = pts[n - 1].z;
    for (int turn = 0; turn < (loop ? 2 : 1); ++turn) {
        if (turn) { cut[0] = cut[n - 1] = dmin(cut[0], cut[n - 1]); fill[0] = fill[n - 1] = dmax(fill[0], fill[n - 1]); }
        for (size_t i = 1; i < n; ++i) { const double d = slope * (run[i] - run[i - 1]); cut[i] = dmin(cut[i], cut[i - 1] + d); fill[i] = dmax(fill[i], fill[i - 1] - d); }
        for (size_t i = n - 1; i > 0; --i) { const double d = slope * (run[i] - run[i - 1]); cut[i - 1] = dmin(cut[i - 1], cut[i] + d); fill[i - 1] = dmax(fill[i - 1], fill[i] - d); }
    }
    for (size_t i = 0; i < n; ++i) {
        const double a = slope * run[i], b = slope * (run[n - 1] - run[i]);
        double z = (cut[i] + fill[i]) / 2;
        if (!loop) z = clamp(z, dmax(first - a, last - b), dmin(first + a, last + b));
        pts[i].z = dmax(1.7, z);
    }
    if (loop) pts[n - 1].z = pts[0].z;
}

}  // namespace

// Le sentier serpente là où la bosse est large, et file droit entre les deux quais d'un croisement.
double Land::meander(double a, double half) const {
    const V2 e = polar(a, 21);
    return clamp(half - 14, 0, 70) * 0.62 * noise(e.x, e.y, s32(60)) * smooth(24, 90, half);
}
V2 Land::milieu(double a) const {
    const double half = ronde.ring.gap(a) - lane_half_ - ridge_slope_, want = meander(a, half);
    const V2 e = polar(a);
    double r = len(ronde.ring.at(a, 0));
    for (int i = 0; i < 6; ++i) r += want - off_.linear(e.x * r, e.y * r);
    return e * r;
}

void Land::index_pads() {
    near_pad_.build(pads.size(), [&](size_t i) { const Pad& p = pads[i]; return V3{p.p.x, p.p.y, (p.w > 0 ? 0.5 * hypot2(p.w, p.d) : p.r) + p.blend}; });
}

void Land::lay(Trail t, const std::vector<V2>& line) {
    for (auto& p : line) t.pts.push_back({p.x, p.y, height(p.x, p.y)});
    grade(t.pts, kTrailSlope, false);
    trails.push_back(std::move(t));
}

bool Land::blaze(const std::string& id, const std::string& name, V2 a, V2 b) {
    // Dijkstra sur la grille de 32 m : la pente coûte cher, l'eau et la Fracture sont interdites.
    const size_t n = coarse_.v.size();
    std::vector<float> cost(n, 1e18f);
    std::vector<int32_t> from(n, -1);
    std::vector<float> z(n);
    for (size_t k = 0; k < n; ++k) { const V2 p = coarse_.node(k); z[k] = float(height(p.x, p.y)); }
    using Item = std::pair<float, int32_t>;
    std::priority_queue<Item, std::vector<Item>, std::greater<Item>> open;
    const size_t start = coarse_.near(a), goal = coarse_.near(b);
    cost[start] = 0; open.push({0, int32_t(start)});
    while (!open.empty()) {
        const Item top = open.top();
        open.pop();
        const size_t k = size_t(top.second);
        if (top.first > cost[k]) continue;
        if (k == goal) break;
        const int i = int(k % kC), j = int(k / kC);
        for (int d = 0; d < 8; ++d) {
            const int x = i + kDx[d], y = j + kDy[d];
            if (!coarse_.in(x, y)) continue;
            const size_t m = size_t(y) * kC + size_t(x);
            if (z[m] < 1.5f || z[m] < z[k] - 40) continue;
            const double run = kDl[d] * coarse_.cell, slope = dabs(double(z[m]) - z[k]) / run;
            const float c = top.first + float(run * (1 + 14 * sq(slope / 0.42)));
            if (c < cost[m]) { cost[m] = c; from[m] = int32_t(k); open.push({c, int32_t(m)}); }
        }
    }
    if (from[goal] < 0 && start != goal) return Fields{"land.json : " + id, error}.refuse("aucun passage à pied");
    std::vector<V2> line{b};
    for (int32_t k = from[goal]; k >= 0 && size_t(k) != start; k = from[size_t(k)]) line.push_back(coarse_.node(size_t(k)));
    line.push_back(a);
    std::reverse(line.begin(), line.end());
    // La grille n'a que huit directions : on relâche la ligne, puis on lui rend de petits détours.
    for (int pass = 0; pass < 14; ++pass) { std::vector<V2> soft = line; for (size_t i = 1; i + 1 < line.size(); ++i) soft[i] = line[i] * 0.5 + (line[i - 1] + line[i + 1]) * 0.25; line = soft; }
    for (size_t i = 1; i + 1 < line.size(); ++i) {
        const V2 p = line[i];
        const double k = 26 * smooth(0, 8, dmin(double(i), double(line.size() - 1 - i)));
        line[i] = p + V2{k * noise(p.x / 230, p.y / 230, s32(61)), k * noise(p.x / 230, p.y / 230, s32(62))};
    }
    for (int pass = 0; pass < 3; ++pass) {
        std::vector<V2> soft{line[0]};
        for (size_t i = 0; i + 1 < line.size(); ++i) { soft.push_back(line[i] * 0.75 + line[i + 1] * 0.25); soft.push_back(line[i] * 0.25 + line[i + 1] * 0.75); }
        soft.push_back(line.back());
        line = soft;
    }
    // On contourne les empreintes plutôt que d'y descendre, en arrondissant le détour.
    for (int round = 0; round < 4; ++round) {
        for (size_t k = 1; k + 1 < line.size(); ++k) {
            const V2 q = line[k];
            for (const uint32_t* i = near_print_.begin(q.x, q.y); i != near_print_.end(q.x, q.y); ++i) {
                const Footprint& f = prints[*i];
                const double want = f.r * (round < 3 ? 1.7 : 1.42);
                if (dist(line[k], f.p) < want) line[k] = f.p + unit_of(line[k] - f.p) * want;
            }
        }
        if (round < 3) for (int pass = 0; pass < 12; ++pass) { std::vector<V2> soft = line; for (size_t i = 1; i + 1 < line.size(); ++i) soft[i] = line[i] * 0.5 + (line[i - 1] + line[i + 1]) * 0.25; line = soft; }
    }
    Trail t;
    t.id = id; t.name = name;
    lay(t, line);
    return true;
}

void Land::build_milieu() {
    // Lampes, bancs et abris, à une distance régulière le long du sentier.
    const Fields f{"land.json : milieu", error};
    double step = 120;
    int bench = 4, shelter = 8;
    if (!f.number(table_["milieu"], "lamp_step_m", 20, 2000, step) || !f.whole(table_["milieu"], "bench_every", 1, 100, bench) || !f.whole(table_["milieu"], "shelter_every", 1, 100, shelter)) return;
    const Trail& t = trails[0];
    Outpost o;
    double along = 0, next = step / 2;
    int count = 0, group = -1;
    for (size_t i = 0; i + 1 < t.pts.size(); ++i) {
        const V2 a{t.pts[i].x, t.pts[i].y}, b{t.pts[i + 1].x, t.pts[i + 1].y}, d = unit_of(b - a);
        const double l = dist(a, b);
        for (; next < along + l; next += step, ++count) {
            const int side = count & 1 ? 1 : -1;
            const V2 n{-d.y * side, d.x * side}, p = a + d * (next - along);
            if (int(next / 1500) != group) {
                if (group >= 0) outposts.push_back(o);
                group = int(next / 1500);
                o = Outpost();
                o.id = "milieu_" + std::to_string(group); o.name = t.name; o.kind = "milieu"; o.p = p; o.r = 900; o.z = height(p.x, p.y);
            }
            bool busy = false;
            for (auto& s : outposts) busy = busy || (s.stop >= 0 && dist(s.p, p) < s.r);
            if (busy) continue;
            const auto put = [&](Part k, V2 q, double yaw, double sx, double sy, double sz, int variant = 0) {
                Piece c;
                c.kind = uint8_t(k); c.variant = uint8_t(variant); c.x = float(q.x); c.y = float(q.y); c.z = float(height(q.x, q.y)); c.yaw = float(yaw); c.sx = float(sx); c.sy = float(sy); c.sz = float(sz);
                o.pieces.push_back(c);
            };
            const double face = heading(n) + kPi / 2;                          // +y local vers le sentier
            put(Part::Lamp, p + n * 2.9, heading(n * -1.0), 0.3, 0.3, 3.4);
            if (count % bench == 0) put(Part::Bench, p + n * 3.4 + d * 2.6, face, 2, 0.6, 0.5);
            if (count % shelter == shelter / 2) { put(Part::Tent, p + n * 7 + d * 3, heading(d), 4, 3.4, 2.6, (count / shelter % 5) << 1); put(Part::Crate, p + n * 5.2 - d * 1.5, 0.3 * count, 0.8, 0.8, 0.7, (count / shelter % 3) << 1); }
        }
        along += l;
    }
    if (group >= 0) outposts.push_back(o);
}

void Land::build_stop(int index) {
    const Stop& s = ronde.stops[size_t(index)];
    const double lane_z = s.z, gap = ronde.ring.gap(s.angle), half = gap - lane_half_ - ridge_slope_;
    V2 d;
    const V2 middle = ronde.ring.at(s.angle, 0, &d);
    const double yaw = heading(d);                                            // x dans le sens des aiguilles d'une montre, y vers le centre
    Outpost o;
    o.id = s.id; o.name = s.name; o.kind = s.crossing ? "station" : "halt"; o.stop = index; o.yaw = yaw; o.z = dmax(lane_z + 5, 3); o.r = s.crossing ? 165 : 80;
    // y local vers le centre du monde : la piste intérieure est du côté positif.
    const double side = s.crossing ? 0 : (s.lane == 0 ? -1 : 1);
    const size_t first = landings.size();
    for (int lane = 0; lane < 2; ++lane) if (s.crossing || lane == s.lane) for (size_t w = 0; w < ronde.walkers.size(); ++w) {
        const Walker& k = ronde.walkers[w];
        if (k.lane != lane) continue;
        for (auto& c : k.calls) if (c.stop == index) for (int f = -1; f <= 1; f += 2) {
            const Pose pose = ronde.pose(int(w), (c.from + c.to) / 2 - ronde.lap_time(0));
            const V3 at = Ronde::to_world(pose, {f * ronde.lift.x, ronde.lift.y, 0});
            landings.push_back({index, int(w), {at.x, at.y}, pose.yaw, landing_z(lane_z)});
        }
    }
    // Entre la plate-forme et les nacelles, dix-sept mètres de pente douce. Une courbe de l'anneau rapproche parfois les nacelles.
    double nearest = 1e9;
    for (size_t i = first; i < landings.size(); ++i) nearest = dmin(nearest, dabs(within(middle, yaw, landings[i].p).y));
    const double edge = s.crossing ? half - 1 : dmin(half - 1, nearest - 25), deep = s.crossing ? 2 * edge : 58;
    o.p = local(middle, yaw, 0, side * (edge - 29));
    std::vector<Pad> ramps;
    if (!wet(lane_z)) for (int e = -1; e <= 1; e += 2) if (s.crossing || e == side) {
        // Au sec, une aire plate reçoit les nacelles, et une rampe large monte à la plate-forme.
        double x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = 0;
        for (size_t i = first; i < landings.size(); ++i) {
            const V2 q = within(middle, yaw, landings[i].p);
            if (q.y * e < 0) continue;
            x0 = dmin(x0, q.x); x1 = dmax(x1, q.x); y0 = dmin(y0, q.y * e); y1 = dmax(y1, q.y * e);
        }
        const double mid = (x0 + x1) / 2, wide = x1 - x0 + 16, foot = y0 - 7, low = landing_z(lane_z) - 0.15;
        pads.push_back({local(middle, yaw, mid, e * (foot + y1 + 7) / 2), 0, wide, y1 + 7 - foot, yaw, low, 12});
        ramps.push_back({local(middle, yaw, mid, e * (edge + foot) / 2), 0, wide, foot - edge, yaw, (o.z + low) / 2, 17, e * (low - o.z) / (foot - edge)});
    }
    pads.push_back({o.p, 0, s.crossing ? 330.0 : 130.0, deep, yaw, o.z, 17});
    pads.insert(pads.end(), ramps.begin(), ramps.end());
    // Là où la mer passe sur les pistes, un quai de bois reçoit les nacelles : assez grand pour les deux Titans de cette piste.
    if (wet(lane_z)) for (int e = -1; e <= 1; e += 2) if (s.crossing || e == side) {
        double x0 = 1e9, x1 = -1e9, reach = 0;
        for (auto& l : landings) if (l.stop == index) {
            const V2 q = within(o.p, yaw, l.p);
            if (s.crossing && q.y * e < 0) continue;
            x0 = dmin(x0, q.x); x1 = dmax(x1, q.x); reach = dmax(reach, q.y * e);
        }
        const double from = deep / 2 + 1, to = reach + 7, rows = std::ceil((to - from) / 9);
        for (double k = 0; k < rows; k += 1) {
            const V2 p = local(o.p, yaw, (x0 + x1) / 2, e * mix(from, to, (k + 0.5) / rows));
            Piece c;
            c.kind = uint8_t(Part::Dock); c.x = float(p.x); c.y = float(p.y); c.z = float(landing_z(lane_z) - 0.12); c.yaw = float(yaw); c.sx = float(x1 - x0 + 16); c.sy = float((to - from) / rows); c.sz = 0.3f;
            o.pieces.push_back(c);
        }
    }
    outposts.push_back(o);
}

void Land::build_jetty() {
    const Json& j = table_["jetty"];
    const Fields f{"land.json : jetty", error};
    double z = 1.9, wide = 4.4;
    V2 from, bend;
    if (!f.number(j, "z_m", 1.4, 20, z) || !f.number(j, "width_m", 2, 30, wide) || !f.point(j["from_orea_local_m"], "from_orea_local_m", 2016, 2016, from) ||
        !f.point(j["bend_orea_local_m"], "bend_orea_local_m", 2016, 2016, bend)) return;
    from = from + ronde.orea; bend = bend + ronde.orea;
    const V2 to = local(ronde.ring.at(0, 0), heading(ronde.stops[0].along), 0, ronde.ring.gap(0) - lane_half_ - 6);
    std::vector<V2> line{from, bend};
    // Les quatre files de pas de la piste intérieure : on les franchit au milieu d'une enjambée.
    struct Gap { double lateral; V2 p; };
    std::vector<Gap> gaps;
    for (size_t w = 0; w < ronde.walkers.size(); ++w) if (ronde.walkers[w].lane == 1) for (int t = 0; t < 2; ++t) {
        std::vector<Footprint> row;
        for (auto& f : prints) if (f.walker == int(w) && f.track == t && dist(f.p, to) < 900) row.push_back(f);
        std::sort(row.begin(), row.end(), [](const Footprint& a, const Footprint& b) { return a.p.y < b.p.y; });
        V2 best;
        double cost = 1e9;
        for (size_t i = 0; i + 1 < row.size(); ++i) { const V2 m = (row[i].p + row[i + 1].p) * 0.5; const double c = seg_dist(m, bend, to); if (c < cost) { cost = c; best = m; } }
        gaps.push_back({belt(best.x, best.y).off, best});
    }
    std::sort(gaps.begin(), gaps.end(), [](const Gap& a, const Gap& b) { return a.lateral < b.lateral; });
    for (auto& g : gaps) line.push_back(g.p);
    line.push_back(to);
    Outpost o;
    o.id = "long_jetty"; o.name = j["name"].str(); o.kind = "jetty"; o.p = (from + to) * 0.5; o.r = dist(from, to) / 2 + 40; o.z = z; o.yaw = heading(to - from);
    for (size_t i = 0; i + 1 < line.size(); ++i) {
        const V2 a = line[i], b = line[i + 1], u = unit_of(b - a);
        const double l = dist(a, b);
        const int n = std::max(1, int(l / 26 + 0.5));
        for (int k = 0; k < n; ++k) {
            const V2 p = a + (b - a) * ((k + 0.5) / n);
            Piece c;
            c.kind = uint8_t(Part::Dock); c.x = float(p.x); c.y = float(p.y); c.z = float(z - 0.12); c.yaw = float(heading(u)); c.sx = float(l / n + 1.6); c.sy = float(wide); c.sz = 0.3f;
            o.pieces.push_back(c);
            if (k & 1) { c.kind = uint8_t(Part::Lamp); const V2 q = p + V2{-u.y, u.x} * (wide / 2 - 0.3); c.x = float(q.x); c.y = float(q.y); c.z = float(z); c.sx = c.sy = 0.3f; c.sz = 3.2f; o.pieces.push_back(c); }
        }
    }
    outposts.push_back(o);
}

void Land::build_lauze() {
    lauze.aloft = false;
    for (auto& v : cities_["villages"].items) if (v["id"].str() == "village_lauze") {
        lauze.name = v["name"].str();
        if (!load_city(v, plots_, lauze, error)) { lauze.id.clear(); return; }
    }
    if (lauze.id.empty()) { Fields{"cities.json", error}.refuse("le plan de Lauze manque"); return; }
    pads.push_back({lauze_p, lauze_r - 20, 0, 0, 0, lauze_z, 34});
    lauze.build(seed);
}

void Land::stage_sites() {
    // Le Chemin du Milieu fait le tour, un point tous les vingt-quatre mètres environ.
    Trail ring;
    ring.id = "milieu"; ring.name = table_["ridge"]["name"].str(); ring.width = 4.4;
    if (!Fields{"land.json : milieu", error}.number(table_["milieu"], "width_m", 2, 20, ring.width)) return;
    const int turns = 1600;
    for (int i = 0; i <= turns; ++i) { const V2 p = milieu(kTau * (i % turns) / turns); ring.pts.push_back({p.x, p.y, 0}); }
    for (size_t i = 0; i < ronde.stops.size(); ++i) build_stop(int(i));
    build_lauze();
    index_pads();
    for (auto& p : ring.pts) p.z = height(p.x, p.y);
    grade(ring.pts, 0.24, true);
    trails.push_back(ring);
    // De chaque halte au Chemin du Milieu.
    for (auto& o : outposts) if (o.kind == "halt") {
        const V3* best = &ring.pts[0];
        for (auto& p : ring.pts) if (dist({p.x, p.y}, o.p) < dist({best->x, best->y}, o.p)) best = &p;
        Trail t;
        t.id = o.id + "_link"; t.name = o.name;
        const V2 to{best->x, best->y};
        const int n = int(dist(o.p, to) / 8) + 1;
        std::vector<V2> line;
        for (int i = 0; i <= n; ++i) line.push_back(o.p + (to - o.p) * (double(i) / n));
        lay(t, line);
        trails.back().pts.back().z = best->z;
    }
    // Les sentiers : d'une halte vers un bord de la Fracture, ou vers Lauze.
    const auto stop_at = [&](const std::string& id, V2& p) {
        for (auto& o : outposts) if (o.id == id) { p = o.p; return true; }
        if (id == "lauze") { p = local(lauze_p, lauze_yaw, -134, -10); return true; }
        return false;
    };
    for (auto& t : table_["trails"].items) {
        V2 a, b;
        const Json& to = t["to"];
        const Fields f{"land.json : " + t["id"].str(), error};
        if (!stop_at(t["from"].str(), a)) { f.refuse("départ inconnu : " + t["from"].str()); return; }
        if (to.kind == Json::Array) {
            if (!f.point(to, "to", 8000, 8000, b)) return;
            Outpost o;
            o.id = t["id"].str() + "_view"; o.name = table_["fracture"]["name"].str(); o.kind = "lookout"; o.p = b; o.r = 26; o.yaw = heading(b * -1.0); o.z = height(b.x, b.y);
            pads.push_back({b, 11, 0, 0, 0, o.z, 16});
            outposts.push_back(o);
        } else if (!stop_at(to.str(), b)) { f.refuse("arrivée inconnue : " + to.str()); return; }
        index_pads();
        if (!blaze(t["id"].str(), t["name"].str(), a, b)) return;
    }
    for (auto& t : trails) for (size_t i = 0; i + 1 < t.pts.size(); ++i) steps_.push_back({t.pts[i], t.pts[i + 1], t.width});
    near_trail_.build(steps_.size(), [&](size_t i) { const Step& s = steps_[i]; return V3{(s.a.x + s.b.x) / 2, (s.a.y + s.b.y) / 2, 24 + dist({s.a.x, s.a.y}, {s.b.x, s.b.y}) / 2}; });
    coarse_ = Grid<float>();

    // Une arche de chaque côté d'un croisement : quatre paires font le tour, jamais d'un Titan à l'autre.
    for (int q = 0; q < 4; ++q) {
        const Outpost &a = outposts[size_t(q)], &b = outposts[size_t((q + 1) % 4)];
        Arch c;
        c.id = "arch_ring_" + std::to_string(q); c.zone_a = q; c.zone_b = (q + 1) % 4;
        const auto stand = [&](const Outpost& o, double x, V2& p, double& yaw, double& z) {
            const double turn = x / len(o.p), at = ronde.stops[size_t(o.stop)].angle + turn;
            p = milieu(at); yaw = heading(milieu(at + 1e-3) - milieu(at - 1e-3)); z = height(p.x, p.y);
        };
        stand(a, 146, c.a, c.yaw_a, c.za); stand(b, -146, c.b, c.yaw_b, c.zb);
        arches.push_back(c);
    }

    // Le mobilier des haltes, une fois le sol fini.
    const Json& extras = table_["stops"]["props"];
    for (auto& o : outposts) if (o.stop >= 0 || o.kind == "lookout") {
        Rng rng(key(seed, 910, o.stop, int64_t(o.p.x)));
        const auto put = [&](Part k, double x, double y, double yaw, double sx, double sy, double sz, int variant = 0) {
            const V2 p = local(o.p, o.yaw, x, y);
            Piece c;
            c.kind = uint8_t(k); c.variant = uint8_t(variant); c.x = float(p.x); c.y = float(p.y); c.z = float(height(p.x, p.y)); c.yaw = float(o.yaw + yaw); c.sx = float(sx); c.sy = float(sy); c.sz = float(sz);
            o.pieces.push_back(c);
        };
        if (o.kind == "lookout") {
            // Un banc, une lampe, une pierre. Le regard se perd dans la brume : rien n'est expliqué.
            put(Part::Bench, 3.5, 0, -kPi / 2, 2.2, 0.6, 0.5);
            put(Part::Lamp, 1.5, 3.4, 0, 0.3, 0.3, 3.4); put(Part::Altar, -4.5, -3.2, kPi, 0.9, 1.6, 1.5); put(Part::Sign, -7.5, 3, 0, 0.3, 0.3, 2.4);
            continue;
        }
        const bool station = o.kind == "station";
        const Stop& s = ronde.stops[size_t(o.stop)];
        put(Part::Sign, 2.6, 4.2, 0, 0.3, 0.3, 2.8);
        put(Part::Mast, -3, station ? 7.5 : 5, 0, 0.9, 0.9, station ? 17 : 13);
        const double reach = station ? 128 : 52;
        for (double x = -reach; x <= reach; x += station ? 16 : 26) for (int y = -1; y <= 1; y += 2) put(Part::Lamp, x + 5, y * (station ? 6.5 : 7), 0, 0.3, 0.3, 3.8);
        for (int i = 0; i < (station ? 6 : 2); ++i) put(Part::Bench, (i / 2 - (station ? 1 : 0)) * 14 + 7, i & 1 ? 21 : -21, i & 1 ? 0 : kPi, 2, 0.6, 0.5);
        if (station) {
            // Marché au milieu, maisons et abris de part et d'autre.
            for (int i = 0; i < 6; ++i) { const int cloth = int(rng.below(4)) << 1; put(Part::Stall, -30 + 12 * (i % 3) + (i % 3 == 2 ? 24 : 0), i < 3 ? 11 : -11, i < 3 ? kPi : 0, 3.2, 2.2, 2.7, cloth); }
            for (int i = 0; i < 8; ++i) {
                const double x = (i & 1 ? 1 : -1) * (58 + 15 * (i / 4)), y = (i & 2 ? 1 : -1) * 14.5, w = rng.range(8, 10.5), d = rng.range(6.5, 8), floors = 1 + rng.below(2);
                const int style = int(rng.below(8)) << 1;
                put(Part::House, x, y, y > 0 ? kPi : 0, w, d, 3.1 * floors, style);
            }
            for (int i = 0; i < 4; ++i) { const int cloth = int(rng.below(3)) << 1; put(Part::Tent, (i & 1 ? 1 : -1) * 96, (i & 2 ? 1 : -1) * 14, i & 2 ? -kPi / 2 : kPi / 2, 4.4, 3.8, 2.8, cloth); }
            if (!wet(s.z)) put(Part::Well, 29, 7, 0, 2.6, 2.6, 1.1);
            for (int i = 0; i < 12; ++i) { const double x = rng.range(-46, 46), big = rng.range(0.7, 1.1), a = rng.u() * kTau; const int shape = int(rng.below(3)) << 1; put(Part::Crate, x, (i & 1 ? 1 : -1) * 18.5, a, big, big, big * 0.85, shape); }
        } else {
            for (int i = 0; i < 2; ++i) { const double w = rng.range(7.5, 9), d = rng.range(6.5, 7.5); const int style = int(rng.below(8)) << 1; put(Part::House, i ? 34 : -34, 15, kPi, w, d, 3.1, style); }
            for (int i = 0; i < 2; ++i) { const int cloth = int(rng.below(3)) << 1; put(Part::Tent, i ? 20 : -20, -15, kPi / 2, 4.4, 3.8, 2.8, cloth); }
            for (auto& e : extras[o.id].items) {
                const std::string& part = e["part"].str();
                if (part == "barrel") put(Part::Crate, 9, -8.5, 0, 0.9, 0.9, 0.95, 1 << 1);
                else if (part == "mast") put(Part::Mast, 9, -9, 0, 0.35, 0.35, 5);
                else if (part == "stall") put(Part::Stall, 10, -10, 0, 3.4, 2.4, 2.8, 2);
                else if (part == "brazier") put(Part::Brazier, 9, -9, 0, 1.3, 1.3, 1.3);
                else if (part == "altar") put(Part::Altar, 9, -10, kPi / 2, 1, 3, 1);
                else if (part == "cairn") { for (int i = 0; i < 7; ++i) { const double big = rng.range(0.8, 1.7), a = rng.u() * kTau; put(Part::Rubble, 8 + 0.9 * (i % 3), -9 - 0.8 * (i / 3), a, big, big, big * 0.45); } }
                else if (part == "boat") put(Part::Boat, 10, -10, 0.5, 8, 2.6, 1.2);
                else if (part == "well") put(Part::Well, 9, -9, 0, 2.6, 2.6, 1.1);
                else { Fields{"land.json : " + o.id, error}.refuse("objet inconnu : " + part); return; }
            }
        }
    }
    build_milieu();
    build_jetty();
}

std::vector<Solid> Land::solids() const {
    std::vector<Solid> out;
    Solid b;
    for (auto& o : outposts) for (auto& p : o.pieces) if (solid_of(p, b)) out.push_back(b);
    for (auto& a : arches) for (int s = -1; s <= 1; s += 2) {
        out.push_back({local(a.a, a.yaw_a, 0, s * 4.15), 1.3, 0, 0, 0, a.za - 1, a.za + 4});
        out.push_back({local(a.b, a.yaw_b, 0, s * 4.15), 1.3, 0, 0, 0, a.zb - 1, a.zb + 4});
    }
    for (Solid s : lauze.solids()) { s.p = local(lauze_p, lauze_yaw, s.p.x, s.p.y); s.yaw += lauze_yaw; s.z0 += lauze_z; s.z1 += lauze_z; out.push_back(s); }
    return out;
}
std::vector<Floor> Land::floors() const {
    std::vector<Floor> out;
    for (auto& o : outposts) for (auto& p : o.pieces) if (Part(p.kind) == Part::Dock) out.push_back({{p.x, p.y}, p.sx, p.sy, p.yaw, double(p.z) + 0.12, double(p.z) + 0.12});
    return out;
}

// ---------------------------------------------------------------------------------------------- preuves

std::vector<Check> Land::prove() const {
    std::vector<Check> out;
    char line[240];
    const auto say = [&](const char* id, bool ok, double value) { out.push_back({id, line, ok, value}); };
    const std::vector<Solid> bodies = solids();

    // 1. Le raccord avec la carte d'Oréa : aucune marche au bord du carré.
    double seam = 0;
    for (int i = 0; i < 4032; i += 7) for (int s = 0; s < 4; ++s) {
        const double t = i - 2016, e = s & 1 ? 2016 : -2016;
        const V2 in = s & 2 ? V2{t, e * 0.99995} : V2{e * 0.99995, t}, to = s & 2 ? V2{t, e * 1.00005} : V2{e * 1.00005, t};
        seam = dmax(seam, dabs(height(ronde.orea.x + in.x, ronde.orea.y + in.y) - height(ronde.orea.x + to.x, ronde.orea.y + to.y)));
    }
    std::snprintf(line, sizeof line, "Le pays et la carte d'Oréa se raccordent sans marche (%.2f m au plus)", seam);
    say("land_seam", seam < 0.35, seam);

    // 2. Le Chemin du Milieu : sec, doux et d'un seul tenant, avec les mêmes collisions que le jeu.
    double low = 1e9, steep = 0, squeeze = 1e9, loop = 0;
    const Trail& ring = trails[0];
    for (size_t i = 0; i + 1 < ring.pts.size(); ++i) {
        const V2 a{ring.pts[i].x, ring.pts[i].y}, b{ring.pts[i + 1].x, ring.pts[i + 1].y};
        const double l = dist(a, b);
        loop += l;
        for (int k = 0; k < 6; ++k) {
            const V2 p = a + (b - a) * (k / 6.0), q = a + (b - a) * ((k + 1) / 6.0);
            const double z = height(p.x, p.y);
            low = dmin(low, z); steep = dmax(steep, dabs(height(q.x, q.y) - z) / (l / 6));
        }
        for (auto& s : bodies) if (dabs(s.p.x - a.x) < 40 && dabs(s.p.y - a.y) < 40) for (int k = 0; k < 6; ++k) squeeze = dmin(squeeze, gap_to(s, a + (b - a) * (k / 6.0)));
    }
    std::snprintf(line, sizeof line, "Le Chemin du Milieu fait le tour à pied sec : %.1f km, au moins %.1f m au-dessus de la mer", loop / 1000, low);
    say("milieu_dry", low > 1.6, low);
    std::snprintf(line, sizeof line, "Le Chemin du Milieu reste doux (pente de %.0f %% au plus) et dégagé (%.1f m de chaque côté)", 100 * steep, squeeze);
    say("milieu_gentle", steep < 0.5 && squeeze > ring.width / 2, steep);

    // 3. Rien de bâti sous un pied, ni sur la route des nacelles.
    double trod = 1e9, swath = 1e9;
    Tiles near_body;
    near_body.build(bodies.size(), [&](size_t i) { const Solid& s = bodies[i]; return V3{s.p.x, s.p.y, (s.w > 0 ? 0.5 * hypot2(s.w, s.d) : s.r) + 30}; });
    for (auto& f : prints) for (const uint32_t* i = near_body.begin(f.p.x, f.p.y); i != near_body.end(f.p.x, f.p.y); ++i) trod = dmin(trod, gap_to(bodies[*i], f.p) - f.r);
    for (size_t w = 0; w < ronde.walkers.size(); ++w) for (double t = 0; t < ronde.lap; t += 1) {
        const Pose pose = ronde.pose(int(w), t - ronde.lap_time(0));
        for (int f = -1; f <= 1; f += 2) {
            const V3 q = Ronde::to_world(pose, {f * ronde.lift.x, ronde.lift.y, 0});
            for (const uint32_t* i = near_body.begin(q.x, q.y); i != near_body.end(q.x, q.y); ++i) swath = dmin(swath, gap_to(bodies[*i], {q.x, q.y}) - 5);
        }
    }
    std::snprintf(line, sizeof line, "Aucun pied ne se pose à moins de %.0f m d'un mur, d'une lampe ou d'une maison", trod);
    say("land_trod", trod > 12, trod);
    std::snprintf(line, sizeof line, "Les nacelles passent à %.1f m au moins de tout ce qui est bâti", swath);
    say("land_swath", swath > 2, swath);

    // 4. Chaque nacelle se pose près de la halte, à hauteur d'homme.
    double step = 0, far = 0;
    const std::vector<Floor> decks = floors();
    for (auto& l : landings) {
        // Tout autour de la nacelle : on peut en descendre de n'importe quel côté.
        for (double a = 0; a < 6.2; a += 0.52) {
            const V2 q{l.p.x + 6 * dcos(a), l.p.y + 6 * dsin(a)};
            double best = dabs(height(q.x, q.y) - l.z);
            if (wet(ronde.stops[size_t(l.stop)].z)) for (auto& f : decks) if (dabs(f.p.x - q.x) < 60 && dabs(f.p.y - q.y) < 60 && gap_to({f.p, 0, f.w, f.d, f.yaw, 0, 1}, q) < 0.2) best = dmin(best, dabs(f.z0 - l.z));
            step = dmax(step, best);
        }
        far = dmax(far, dist(l.p, outposts[size_t(l.stop)].p));
    }
    std::snprintf(line, sizeof line, "%d nacelles se posent aux haltes : %.2f m de marche au plus, à %.0f m du panneau", int(landings.size()), step, far);
    say("stops_landing", step < 0.6 && landings.size() == 64, step);

    // 5. La Longue Jetée : elle touche les deux rives, et les pieds des Titans passent au-dessus.
    const Outpost* jetty = nullptr;
    for (auto& o : outposts) if (o.kind == "jetty") jetty = &o;
    double clear = 1e9, near = 1e9;
    if (jetty) {
        std::vector<Foot> feet;
        for (size_t w = 0; w < ronde.walkers.size(); ++w) if (ronde.walkers[w].lane == 1) for (double t = 0; t < ronde.lap; t += 0.5) {
            const Pose pose = ronde.pose(int(w), t - ronde.lap_time(0));
            if (dist({pose.p.x, pose.p.y}, ronde.stops[0].p) > 1100) continue;
            ronde.feet(int(w), t - ronde.lap_time(0), feet);
            const double foot = 1.12 * ronde.walkers[w].tracks[0].radius;
            for (auto& f : feet) for (auto& p : jetty->pieces) if (Part(p.kind) == Part::Dock) {
                const Solid s{{p.x, p.y}, 0, p.sx, p.sy, p.yaw, 0, 1};
                const double g = gap_to(s, {f.sole.x, f.sole.y});
                if (g < foot) clear = dmin(clear, f.sole.z - p.z); else if (f.down) near = dmin(near, g - foot);
            }
        }
        const Piece& last = jetty->pieces[jetty->pieces.size() - 1];
        const Belt b = belt(last.x, last.y);
        near = dmin(near, 1e3);
        std::snprintf(line, sizeof line, "La Longue Jetée relie Oréa au Môle ; les pieds passent %.1f m au-dessus et se posent à %.0f m", clear, near);
        say("jetty_stepped_over", clear > 5 && near > 6 && dabs(b.off) < b.gap, clear);
    }

    // 6. Les zones entre joueurs restent loin des Titans, de leurs haltes et de la main tendue.
    double tread = 1e9, board = 1e9;
    std::vector<V2> doors;
    for (auto& l : landings) doors.push_back(l.p);
    for (auto& a : arches) { doors.push_back(a.a); doors.push_back(a.b); }
    doors.push_back({ronde.ferry_quay.x, ronde.ferry_quay.y});
    for (size_t k = 0; k < orea->zone.v.size(); ++k) {
        const uint8_t z = orea->zone.v[k];
        if (z == kNoZone || orea->recipe.zones[z].risk != Risk::Pvp) continue;
        const V2 p = orea->zone.node(k) + ronde.orea;
        for (auto& f : prints) if (dabs(f.p.x - p.x) < 600 && dabs(f.p.y - p.y) < 600) tread = dmin(tread, dist(f.p, p) - f.r);
    }
    for (auto& g : orea->gates) for (auto& d : doors) board = dmin(board, dist(d, g.sill + ronde.orea));
    std::snprintf(line, sizeof line, "Aucun pied ne se pose à moins de %.0f m d'une zone entre joueurs, et on n'embarque qu'à %.0f m au moins de ses seuils", tread, board);
    say("titans_far_from_pvp", tread >= 150 && board >= ronde.pvp_margin, tread);

    // 7. Les sentiers se suivent à pied : ni falaise, ni eau, ni mur.
    double worst = 0, low_trail = 1e9;
    for (size_t t = 1; t < trails.size(); ++t) for (size_t i = 0; i + 1 < trails[t].pts.size(); ++i) {
        const V3 a = trails[t].pts[i], b = trails[t].pts[i + 1];
        const double l = dmax(0.5, dist({a.x, a.y}, {b.x, b.y})), za = height(a.x, a.y), zb = height(b.x, b.y);
        worst = dmax(worst, dabs(zb - za) / l); low_trail = dmin(low_trail, za);
    }
    std::snprintf(line, sizeof line, "%d sentiers mènent aux haltes, à la Fracture et à Lauze : pente de %.0f %% au plus", int(trails.size()) - 1, 100 * worst);
    say("trails_walked", trails.size() == 13 && worst < 0.62 && low_trail > 1.6, worst);

    // 8. Les Arches-sœurs du tour : à plat, loin des quais.
    double tilt = 0;
    for (auto& a : arches) for (int s = 0; s < 2; ++s) for (double u = 0; u < 6; u += 1) { const V2 p = s ? a.b : a.a; tilt = dmax(tilt, dabs(height(p.x + 5 * dcos(u), p.y + 5 * dsin(u)) - (s ? a.zb : a.za))); }
    std::snprintf(line, sizeof line, "Quatre paires d'Arches-sœurs relient les croisements, posées à plat (%.2f m au plus)", tilt);
    say("arches_ring", arches.size() == 4 && tilt < 0.6, tilt);

    // 9. Lauze.
    for (auto& c : lauze.prove()) out.push_back(c);
    double flat = 0;
    for (double x = -140; x <= 140; x += 8) for (double y = -110; y <= 110; y += 8) if (lauze.inside({x, y}, 2)) { const V2 p = local(lauze_p, lauze_yaw, x, y); flat = dmax(flat, dabs(height(p.x, p.y) - lauze_z)); }
    std::snprintf(line, sizeof line, "Le sol de Lauze est plat sous les maisons (%.2f m au plus)", flat);
    say("lauze_flat", flat < 0.4, flat);
    return out;
}

}  // namespace aelyra::world
