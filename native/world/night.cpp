// Les meutes de la nuit : un chemin fermé pour chacune, qu'elle suit en file du soir à l'aube.
//
// En terrain ouvert, c'est le plus court tour qu'on puisse faire à pied autour d'un centre, sans passer là où c'est interdit. Le
// terrain le dessine : la meute contourne un étang, un camp ou une ruine, et passe de préférence où il y a quelque chose à prendre.
// Dans une gorge ou sur une crête, aucun tour ne tient : elle y va et vient, montée d'un côté, redescendue de l'autre.
//
// Deux promesses tiennent ici, et les preuves les mesurent mètre par mètre. D'une grande route, d'un portail, d'un seuil ou d'une
// halte, aucune meute ne flaire personne : la nuit, le danger commence là où l'on choisit d'aller. Et une bête lancée sur
// quelqu'un renonce avant d'atteindre une zone sûre. Ces distances ne sont pas écrites dans une table : elles se calculent depuis le
// flair et la laisse des bêtes, et suivent donc leurs réglages.
//
// Le jour ne change pas : ces chemins se posent après tout le reste, tirent dans leurs propres domaines (970 à 989) et ont leur
// propre empreinte.
#include <algorithm>
#include <queue>

#include "world.h"

namespace aelyra::world {
namespace {

constexpr double kFar = 1e6;
constexpr double kCare = 24;          // plus loin que cela de ce qu'elle évite, une meute n'y pense plus
constexpr double kRest = 18;          // autour d'un portail ou d'un seuil : la place d'attendre ses compagnons
constexpr double kCellHalf = 4;       // une case de zone déborde d'autant autour de son nœud
constexpr double kClimb = 0.62;       // la marche qu'un corps franchit, mesurée tous les cinquante centimètres comme pour les chemins
constexpr double kBody = 0.42;        // rayon du corps, le même que pour les chemins
constexpr int kRays = 20;             // directions regardées autour d'un centre
constexpr double kShoulder = 1.5;     // entre deux bêtes de la même file, même au demi-tour
constexpr double kTurn = 1.7;         // rayon que la bête la plus à l'intérieur garde dans un demi-tour : en dessous, la file se marche dessus
constexpr double kSway = 12;          // l'aller et le retour s'écartent au plus d'autant du milieu d'un passage

V2 flat(V3 p) { return {p.x, p.y}; }

// Le rectangle qui contient un chemin : ce qui en est loin ne se mesure pas.
struct Box {
    V2 lo{1e9, 1e9}, hi{-1e9, -1e9};
    explicit Box(const std::vector<V3>& line) { for (auto& p : line) { lo = {dmin(lo.x, p.x), dmin(lo.y, p.y)}; hi = {dmax(hi.x, p.x), dmax(hi.y, p.y)}; } }
    bool misses(V2 a, V2 b, double r) const { return dmax(a.x, b.x) + r < lo.x || dmin(a.x, b.x) - r > hi.x || dmax(a.y, b.y) + r < lo.y || dmin(a.y, b.y) - r > hi.y; }
};

// Visite un chemin fermé d'un pas régulier. `see` reçoit le point et le sens de la marche.
template <class F>
void stroll(const std::vector<V3>& loop, double pace, F see) {
    for (size_t i = 0; i < loop.size(); ++i) {
        const V3 a = loop[i], b = loop[(i + 1) % loop.size()];
        const double l = dist(flat(a), flat(b));
        const V2 dir = unit_of(flat(b) - flat(a));
        const int n = std::max(1, int(std::ceil(l / pace)));
        for (int k = 0; k < n; ++k) { const double f = double(k) / n; see(V3{mix(a.x, b.x, f), mix(a.y, b.y, f), mix(a.z, b.z, f)}, dir); }
    }
}
double length_of(const std::vector<V3>& loop) {
    double sum = 0;
    for (size_t i = 0; i < loop.size(); ++i) sum += dist(flat(loop[i]), flat(loop[(i + 1) % loop.size()]));
    return sum;
}

}  // namespace

// Où une meute peut passer, et le tour qu'elle y fait.
struct World::Tracks {
    // Ce qu'un chemin contourne : un disque, ou un tronçon. D'une route ou d'une halte, on ne doit pas non plus être flairé.
    enum class Why : uint8_t { Road, Rest, Camp, Ruin, Pack };
    static constexpr int kWhys = 5;
    struct Bar { V2 a, b; double r = 0; Why why = Why::Rest; int zone = 0; };

    const World& w;
    const Recipe::Trails& rule;
    const double wide;                // la moitié de la largeur que prend la file
    std::vector<Bar> bars;
    std::vector<Solid> walls;
    Grid<float> slack;                // mètres de marge sur tout ce qui est interdit ; négatif : aucune meute ne passe
    Grid<float> lure;                 // 0 à 1 : ce qui attire une meute ici
    Grid<uint8_t> trail;              // 1 sur un sentier : on le coupe, on ne le suit pas

    V2 rays[kRays];

    explicit Tracks(const World& world) : w(world), rule(world.recipe.trails), wide(world.recipe.nights.breadth()) {
        for (int d = 0; d < kRays; ++d) rays[d] = polar(d * kTau / kRays);
    }

    const Recipe::Prowl& of(int zi) const { return w.recipe.prowls[size_t(zi)]; }
    // Du sol sec à marée haute. Là où toute la zone est un estran, la meute y marche comme les camps du jour.
    bool dry(int zi, uint8_t flags) const { return flags & (w.recipe.zones[size_t(zi)].tidal ? kWalkLand | kWalkTidal : kWalkLand); }
    double apart(int zi) const { return of(zi).sight + of(zi).leash + 2 * wide; }   // entre deux chemins : leurs meutes n'entrent jamais dans le même combat
    double keep(const Bar& b, int zi) const {
        if (b.why == Why::Pack) return dmax(apart(zi), apart(b.zone));
        return b.r + wide + (b.why == Why::Road || b.why == Why::Rest ? of(zi).sight : 0);
    }
    double away(int zi) const { return dmax(w.recipe.safe_margin, of(zi).leash) + wide; }

    void gather() {
        walls = w.solids();
        const auto disc = [&](V2 p, double r, Why why) { bars.push_back({p, p, r, why, 0}); };
        for (auto& r : w.paths) if (r.main) for (size_t i = 0; i + 1 < r.pts.size(); ++i) bars.push_back({flat(r.pts[i]), flat(r.pts[i + 1]), r.width / 2, Why::Road, 0});
        for (auto& p : w.places) disc(p.p, p.r, Why::Rest);
        for (auto& t : w.towns) if (w.recipe.zones[size_t(t.zone)].risk != Risk::Safe) disc(t.p, t.r, Why::Rest);   // les autres sont déjà loin, avec leur zone
        for (auto& d : w.doors) disc(d.p, kRest, Why::Rest);
        for (auto& a : w.arches) { disc(a.a, kRest, Why::Rest); disc(a.b, kRest, Why::Rest); }
        for (auto& g : w.gates) { disc(g.a, kRest, Why::Rest); disc(g.b, kRest, Why::Rest); disc(g.sill, kRest, Why::Rest); }
        for (auto& r : w.ruins) disc(r.p, r.r + rule.wall_gap, Why::Ruin);
        for (auto& c : w.camps) {
            if (c.loop.empty()) { disc(c.p, c.r + rule.camp_gap, Why::Camp); continue; }
            for (size_t i = 0; i < c.loop.size(); ++i) bars.push_back({c.loop[i], c.loop[(i + 1) % c.loop.size()], c.r + rule.camp_gap, Why::Camp, 0});
        }
    }

    // Baisse la marge autour d'un tronçon, dans les zones où vivent des meutes.
    void press(const Bar& bar) {
        const V2 a = bar.a, b = bar.b;
        double reach = kCare;
        for (size_t z = 0; z < w.recipe.zones.size(); ++z) if (w.recipe.prowls[z].packs) reach = dmax(reach, keep(bar, int(z)) + kCare);
        const int i0 = slack.snap(dmin(a.x, b.x) - reach), i1 = slack.snap(dmax(a.x, b.x) + reach);
        const int j0 = slack.snap(dmin(a.y, b.y) - reach), j1 = slack.snap(dmax(a.y, b.y) + reach);
        for (int j = j0; j <= j1; ++j) for (int i = i0; i <= i1; ++i) {
            float& s = slack.at(i, j);
            const uint8_t z = w.zone.at(i, j);
            if (s < 0 || z == kNoZone || !w.recipe.prowls[z].packs) continue;
            s = float(dmin(s, seg_dist(slack.node(i, j), a, b) - keep(bar, int(z))));
        }
    }

    void survey() {
        gather();
        slack = Grid<float>(kZ, 8, -1);
        lure = Grid<float>(kZ, 8);
        trail = Grid<uint8_t>(kZ, 8);
        for (size_t z = 0; z < w.recipe.zones.size(); ++z) {
            if (!w.recipe.prowls[z].packs) continue;
            for (uint32_t k : w.zone_nodes_[z]) {
                // Du sol sec à marée haute, tout autour : la file passe sans nager, et sans s'approcher d'un bord.
                const V2 p = w.zone.node(size_t(k));
                const int i = 2 * (int(k) % kZ), j = 2 * (int(k) / kZ);
                bool firm = w.travel.v[k] < kFar / 2 && dry(int(z), w.walk.at(i, j));
                for (int d = 0; d < 8 && firm; ++d) firm = w.walk.in(i + kDx[d], j + kDy[d]) && dry(int(z), w.walk.at(i + kDx[d], j + kDy[d]));
                if (!firm) continue;
                slack.v[k] = float(dmin(kCare, dmin(w.safe8_.v[k] - kCellHalf - away(int(z)), w.rift.nearest(p) - rule.rift_gap - wide)));
                lure.v[k] = float(dmax(0.55 * sat(w.prominence_.v[k] / 12), 0.6 * (1 - sat((w.fresh8_.v[k] - 12) / 28.0))));
            }
        }
        for (auto& b : bars) press(b);
        for (auto& n : w.nodes) {     // ce que les gens viennent ramasser la nuit
            const V2 p = flat(n.p);
            for (int j = lure.snap(p.y - 20); j <= lure.snap(p.y + 20); ++j) for (int i = lure.snap(p.x - 20); i <= lure.snap(p.x + 20); ++i) {
                float& l = lure.at(i, j);
                l = float(dmax(l, 1 - dist(lure.node(i, j), p) / 20));
            }
        }
        for (auto& r : w.paths) if (!r.main) for (auto& q : r.pts) trail.v[trail.near(flat(q))] = 1;
    }

    // L'ovale voulu. Le terrain le déforme ensuite : on paie pour s'en écarter, on n'y est pas tenu.
    struct Oval {
        V2 c, axis{1, 0};
        double r = 60, a = 1, b = 1;
        double at(V2 p) const { const V2 v = p - c; return hypot2(dot(v, axis) / a, cross(axis, v) / b) / r; }   // 1 sur l'ovale
        V2 on(V2 way, double k) const { return c + V2{axis.x * way.x * a - axis.y * way.y * b, axis.y * way.x * a + axis.x * way.y * b} * (r * k); }
    };

    bool free(int zi, size_t k) const { return slack.v[k] >= 0 && w.zone.v[k] == zi; }

    // Le tour le moins cher autour de `o.c` qui passe par `from`. On marche sur deux étages reliés le long d'une coupure, tracée depuis
    // le centre à l'opposé de `from` : revenir au départ un étage plus haut, c'est avoir fait le tour, une fois et une seule.
    std::vector<uint32_t> tour(int zi, const Oval& o, uint32_t from) const {
        const double reach = 1.55 * o.r * dmax(o.a, o.b);
        const int i0 = slack.snap(o.c.x - reach), j0 = slack.snap(o.c.y - reach), m = std::max(slack.snap(o.c.x + reach) - i0, slack.snap(o.c.y + reach) - j0) + 1;
        const size_t floor = size_t(m) * size_t(m);
        std::vector<double> cost(2 * floor, 1e18);
        std::vector<uint32_t> back(2 * floor, UINT32_MAX);
        std::vector<double> dear(floor, -1);
        const V2 cut = (slack.node(size_t(from)) - o.c) * -1;
        for (int j = 0; j < m; ++j) for (int i = 0; i < m; ++i) {
            if (!slack.in(i0 + i, j0 + j)) continue;
            const size_t at = size_t(j0 + j) * kZ + size_t(i0 + i);
            const double k = o.at(slack.node(at));
            if (!free(zi, at) || k < 0.5 || k > 1.5) continue;
            dear[size_t(j) * size_t(m) + size_t(i)] = (1 + 8 * sq(k - 1)) * (2.2 - 1.2 * sat(slack.v[at] / 16)) * (1 - 0.45 * lure.v[at]) * (trail.v[at] ? 2 : 1);
        }
        struct Step { double t; uint32_t k; };
        const auto later = [](const Step& a, const Step& b) { return a.t != b.t ? a.t > b.t : a.k > b.k; };
        std::priority_queue<Step, std::vector<Step>, decltype(later)> q(later);
        const uint32_t start = uint32_t((int(from) / kZ - j0) * m + int(from) % kZ - i0), goal = start + uint32_t(floor);
        if (dear[start] < 0) return {};
        cost[start] = 0;
        q.push({0, start});
        while (!q.empty()) {
            const Step s = q.top();
            q.pop();
            if (s.k == goal) break;
            if (s.t > cost[s.k]) continue;
            const size_t here = s.k % floor;
            const int i = i0 + int(here % size_t(m)), j = j0 + int(here / size_t(m));
            const V2 p = slack.node(i, j) - o.c;
            const bool left = cross(cut, p) >= 0;
            for (int d = 0; d < 8; ++d) {
                const int x = i + kDx[d] - i0, y = j + kDy[d] - j0;
                if (x < 0 || y < 0 || x >= m || y >= m) continue;
                const size_t next = size_t(y) * size_t(m) + size_t(x);
                if (dear[next] < 0 || w.walk_step(i, j, d) <= 0) continue;
                const V2 n = slack.node(i + kDx[d], j + kDy[d]) - o.c;
                const bool after = cross(cut, n) >= 0;
                size_t stage = s.k / floor;
                if (left != after && dot(cut, p + n) > 0) {          // la coupure est franchie
                    if (after == (stage == 1)) continue;             // pas deux tours, ni un tour à l'envers
                    stage = after ? 1 : 0;
                }
                const double run = 8 * kDl[d], rise = dabs(double(w.ground.at(2 * i, 2 * j)) - w.ground.at(2 * (i + kDx[d]), 2 * (j + kDy[d])));
                const double t = s.t + run * 0.5 * (dear[here] + dear[next]) * (1 + 3 * rise / run);
                const uint32_t to = uint32_t(stage * floor + next);
                if (t >= cost[to]) continue;
                cost[to] = t;
                back[to] = s.k;
                q.push({t, to});
            }
        }
        std::vector<uint32_t> out;
        if (back[goal] == UINT32_MAX) return out;
        for (uint32_t k = goal; k != start; k = back[k]) {
            const size_t here = k % floor;
            out.push_back(uint32_t((j0 + int(here / size_t(m))) * kZ + i0 + int(here % size_t(m))));
        }
        // Un départ à l'écart laisse une tige : l'aller et le retour par les mêmes cases.
        while (out.size() > 3 && out[1] == out.back()) { out.erase(out.begin()); out.pop_back(); }
        return out;
    }

    // La place de `half` mètres de chaque côté, de a à b ? Tous les mètres, au milieu et sur les deux bords.
    bool clear(int zi, V2 a, V2 b, double half) const {
        const double l = dist(a, b);
        const V2 dir = unit_of(b - a), side{-dir.y, dir.x};
        const int n = std::max(1, int(std::ceil(l)));
        double last = w.ground.linear(a.x, a.y);
        for (int k = 0; k <= n; ++k) {
            const V2 p = a + dir * (l * k / n);
            for (double off : {-dmax(0, half - wide), dmax(0, half - wide)}) { const V2 q = p + side * off; if (slack.linear(q.x, q.y) < 0.5) return false; }
            for (double off : {-half, 0.0, half}) {
                const V2 q = p + side * off;
                if (w.zone.nearest(q) != zi || !dry(zi, w.walk.nearest(q))) return false;
            }
            const double z = w.ground.linear(p.x, p.y);
            if (dabs(z - last) > l / n) return false;
            last = z;
        }
        return true;
    }

    // Les cases de huit mètres deviennent un chemin : chaque point glisse vers le milieu de ses voisins tant qu'il reste la place.
    std::vector<V2> soften(int zi, const std::vector<uint32_t>& cells, bool closed, double half) const {
        std::vector<V2> p;
        for (uint32_t k : cells) p.push_back(slack.node(size_t(k)));
        const size_t n = p.size(), end = closed ? 0 : 1;
        for (int round = 0; round < 14; ++round) for (size_t i = end; i + end < n; ++i) {
            const V2 a = p[(i + n - 1) % n], b = p[(i + 1) % n], q = p[i] * 0.5 + (a + b) * 0.25;
            if (clear(zi, a, q, half) && clear(zi, q, b, half)) p[i] = q;
        }
        return p;
    }

    // Mètres entre chaque case libre et la première qui ne l'est pas : le milieu d'un passage est là où il y en a le plus.
    Grid<float> room(int zi) const {
        Grid<float> out(kZ, 8);
        for (uint32_t k : w.zone_nodes_[size_t(zi)]) if (slack.v[k] >= 0) out.v[k] = float(kFar);
        for (int pass = 0; pass < 2; ++pass) for (int n = 0; n < kZ * kZ; ++n) {
            const int k = pass ? kZ * kZ - 1 - n : n, i = k % kZ, j = k / kZ;
            float& here = out.v[size_t(k)];
            if (here > 0) for (int d = 0; d < 8; ++d) here = float(dmin(here, out.in(i + kDx[d], j + kDy[d]) ? out.at(i + kDx[d], j + kDy[d]) + 8 * kDl[d] : 0));
        }
        return out;
    }

    // Une ligne d'environ `reach` mètres qui part de `from` et suit le milieu du passage, sans revenir sur elle-même.
    std::vector<uint32_t> spine(int zi, const Grid<float>& open, uint32_t from, double reach) const {
        const V2 start = slack.node(size_t(from));
        const int i0 = slack.snap(start.x - reach), j0 = slack.snap(start.y - reach), m = std::max(slack.snap(start.x + reach) - i0, slack.snap(start.y + reach) - j0) + 1;
        const size_t floor = size_t(m) * size_t(m);
        std::vector<double> cost(floor, 1e18), run(floor, 0);
        std::vector<uint32_t> back(floor, UINT32_MAX);
        struct Step { double t; uint32_t k; };
        const auto later = [](const Step& a, const Step& b) { return a.t != b.t ? a.t > b.t : a.k > b.k; };
        std::priority_queue<Step, std::vector<Step>, decltype(later)> q(later);
        const auto at = [&](size_t k) { return size_t(j0 + int(k / size_t(m))) * kZ + size_t(i0 + int(k % size_t(m))); };
        const auto dear = [&](size_t k) { return (1 + 24 / dmax(8, double(open.v[k]))) * (1 - 0.45 * lure.v[k]) * (trail.v[k] ? 2 : 1); };
        const uint32_t first = uint32_t((int(from) / kZ - j0) * m + int(from) % kZ - i0);
        cost[first] = 0;
        q.push({0, first});
        uint32_t last = first;
        double best = 0.5 * reach;                                   // plus ramassée que cela, la ligne se replie : ce n'est plus un passage
        while (!q.empty()) {
            const Step s = q.top();
            q.pop();
            if (s.t > cost[s.k]) continue;
            const size_t here = at(s.k);
            const double gone = dist(start, slack.node(here)) - 0.5 * dabs(run[s.k] - reach);
            if (gone > best) { best = gone; last = s.k; }
            if (run[s.k] > reach) continue;
            const int i = int(here % kZ), j = int(here / kZ);
            for (int d = 0; d < 8; ++d) {
                const int x = i + kDx[d] - i0, y = j + kDy[d] - j0;
                if (x < 0 || y < 0 || x >= m || y >= m) continue;
                const size_t to = size_t(y) * size_t(m) + size_t(x), there = at(to);
                if (!free(zi, there) || w.walk_step(i, j, d) <= 0) continue;
                const double l = 8 * kDl[d], rise = dabs(double(w.ground.at(2 * i, 2 * j)) - w.ground.at(2 * (i + kDx[d]), 2 * (j + kDy[d])));
                const double t = s.t + l * 0.5 * (dear(here) + dear(there)) * (1 + 3 * rise / l);
                if (t >= cost[to]) continue;
                cost[to] = t;
                run[to] = run[s.k] + l;
                back[to] = s.k;
                q.push({t, uint32_t(to)});
            }
        }
        std::vector<uint32_t> out;
        if (last != first) for (uint32_t k = last; k != UINT32_MAX; k = back[k]) out.push_back(uint32_t(at(k)));
        return out;
    }

    // L'aller d'un côté de cette ligne, le retour de l'autre, et un demi-tour à chaque bout. Les deux s'écartent où il y a la place.
    std::vector<V2> shuttle(int zi, const std::vector<V2>& line, double lane, double sway) const {
        const size_t n = line.size();
        std::vector<V2> side(n);
        std::vector<double> off(n, lane);
        for (size_t i = 0; i < n; ++i) {
            const V2 dir = unit_of(line[std::min(i + 1, n - 1)] - line[i ? i - 1 : 0]);
            side[i] = {-dir.y, dir.x};
            if (!i || i + 1 == n) continue;
            // Dans un virage serré, le côté intérieur se croiserait.
            const V2 a = unit_of(line[i] - line[i - 1]), b = unit_of(line[i + 1] - line[i]);
            const double turn = dabs(cross(a, b)), cap = dmin(sway, 0.6 * dist(line[i - 1], line[i + 1]) * 0.5 / dmax(0.02, turn));
            while (off[i] + 1 <= cap && clear(zi, line[i] - side[i] * (off[i] + 1 + wide), line[i] + side[i] * (off[i] + 1 + wide), 0)) off[i] += 1;
        }
        for (size_t i = 1; i < n; ++i) off[i] = dmin(off[i], off[i - 1] + 1.5);
        for (size_t i = n - 1; i-- > 0;) off[i] = dmin(off[i], off[i + 1] + 1.5);
        std::vector<V2> out;
        const auto round_off = [&](V2 c, V2 from, V2 ahead) { for (int k = 0; k <= 8; ++k) { const V2 t = polar(k * kPi / 8); out.push_back(c + from * (lane * t.x) + ahead * (lane * t.y)); } };
        for (size_t i = 1; i + 1 < n; ++i) out.push_back(line[i] + side[i] * off[i]);
        round_off(line[n - 1], side[n - 1], {side[n - 1].y, -side[n - 1].x});
        for (size_t i = n - 1; i-- > 1;) out.push_back(line[i] - side[i] * off[i]);
        round_off(line[0], side[0] * -1, {-side[0].y, side[0].x});
        return out;
    }

    // Le sol exact tous les mètres, puis seulement les points qu'il faut pour le retrouver à trente centimètres près.
    std::vector<V3> settle(const std::vector<V2>& p) const {
        std::vector<V3> fine;
        for (size_t i = 0; i < p.size(); ++i) {
            const V2 a = p[i], b = p[(i + 1) % p.size()];
            const int n = std::max(1, int(std::ceil(dist(a, b))));
            for (int k = 0; k < n; ++k) { const V2 q = a + (b - a) * (double(k) / n); fine.push_back({q.x, q.y, w.height(q.x, q.y)}); }
        }
        std::vector<V3> out;
        for (size_t i = 0; i < fine.size();) {
            out.push_back(fine[i]);
            size_t best = i + 1;
            for (size_t j = i + 2; j <= fine.size() && j <= i + 24; ++j) {
                const V3 a = fine[i], b = fine[j % fine.size()];
                bool fits = true;
                for (size_t k = i + 1; k < j && fits; ++k) {
                    double t;
                    fits = seg_dist(flat(fine[k]), flat(a), flat(b), &t) < 0.3 && dabs(mix(a.z, b.z, t) - fine[k].z) < 0.3;
                }
                if (!fits) break;
                best = j;
            }
            i = best;
        }
        // Au centimètre, comme la carte l'écrit : les preuves mesurent le chemin que le serveur recevra, à rien près.
        for (auto& q : out) for (double* v : {&q.x, &q.y, &q.z}) *v = std::floor(*v * 100 + 0.5) / 100;
        return out;
    }

    // Ce que vaut un chemin, mesuré tous les cinquante centimètres sur le vrai sol. Chaque distance est ce qui reste une fois la
    // marge retirée : elle doit être positive.
    struct Gauge {
        double spare[kWhys] = {1e9, 1e9, 1e9, 1e9, 1e9}, safe = 1e9, rift = 1e9;      // même ordre que Why
        int trips = 0;                                                                 // endroits où la file ne passe pas
        double left(Why why) const { return spare[int(why)]; }
        bool ok() const { return !trips && safe >= 0 && rift >= 0 && *std::min_element(spare, spare + kWhys) >= 0; }
    };
    Gauge measure(const Pack& p) const {
        Gauge out;
        const Box box(p.loop);
        std::vector<Bar> by;
        std::vector<Solid> hard;
        for (auto& b : bars) if (!box.misses(b.a, b.b, keep(b, p.zone) + kCare)) by.push_back(b);
        for (auto& s : walls) if (!box.misses(s.p, s.p, wide + 1 + (s.w > 0 ? 0.5 * hypot2(s.w, s.d) : s.r))) hard.push_back(s);
        double first = 0, feet = 0;
        size_t step = 0;
        stroll(p.loop, 0.5, [&](V3 q, V2 dir) {
            const V2 c = flat(q), side{-dir.y, dir.x};
            const double z = w.height(c.x, c.y);
            if (!step) first = z;
            out.trips += (step && dabs(z - feet) >= kClimb) || dabs(z - q.z) > 0.5;
            feet = z;
            if (step++ % 2) return;
            for (double off : {-wide, 0.0, wide}) {
                const V2 e = c + side * off;
                out.trips += w.zone.nearest(e) != p.zone || !dry(p.zone, w.walk.nearest(e));
            }
            for (auto& s : hard) out.trips += s.z0 < z + 1.6 && s.z1 > z + 0.5 && gap_to(s, c) < wide + kBody;
            for (auto& b : by) out.spare[int(b.why)] = dmin(out.spare[int(b.why)], seg_dist(c, b.a, b.b) - keep(b, p.zone));
            out.safe = dmin(out.safe, w.safe8_.linear(c.x, c.y) - kCellHalf - away(p.zone));
            out.rift = dmin(out.rift, w.rift.linear(c.x, c.y) - rule.rift_gap - wide);
        });
        out.trips += dabs(first - feet) >= kClimb;               // et la boucle se referme
        return out;
    }

    // La plus petite distance entre deux bêtes de la file, tout le long du chemin et dans les deux sens, avec la règle du serveur.
    double shoulder(const Pack& p) const {
        const night::Night& rule_of = w.recipe.nights;
        std::vector<night::Point> points;
        for (auto& q : p.loop) points.push_back({q.x, q.y, q.z});
        const night::Loop loop(points);
        std::vector<V2> at(rule_of.formation.size());
        double least = 1e9;
        for (int turn = -1; turn <= 1; turn += 2) for (double s = 0; s < loop.length(); s += 1) {
            for (size_t b = 0; b < at.size(); ++b) { const night::Step step = rule_of.station(loop, {s, turn}, 0, b); at[b] = {step.at.x, step.at.y}; }
            for (size_t b = 0; b < at.size(); ++b) for (size_t c = 0; c < b; ++c) least = dmin(least, dist(at[b], at[c]));
        }
        return least;
    }

    // Assez long, praticable partout, et la meute ne s'y marche jamais dessus.
    bool worthy(Pack& p) const {
        p.length = length_of(p.loop);
        return p.length >= rule.loop_lo && p.length <= rule.loop_hi && measure(p).ok() && shoulder(p) >= kShoulder;
    }

    // Ce chemin est pris : aucun autre ne viendra plus près.
    void claim(const Pack& p, bool closing) {
        for (size_t i = 0; i < p.loop.size(); ++i) {
            bars.push_back({flat(p.loop[i]), flat(p.loop[(i + 1) % p.loop.size()]), 0, Why::Pack, p.zone});
            if (closing) press(bars.back());
        }
    }

    // Les meilleures places pour un ovale de cette taille : presque tout le tour est libre, et il y a de quoi attirer une meute.
    struct Seat { double score = 0; uint32_t centre = 0, from = 0; };
    std::vector<Seat> seats(int zi, Oval o, int n, size_t most) const {
        std::vector<Seat> out;
        for (uint32_t k : w.zone_nodes_[size_t(zi)]) {
            if (k % kZ % 2 || k / kZ % 2) continue;      // le centre peut être un rocher, un camp ou de l'eau : on en fait le tour
            o.c = slack.node(size_t(k));
            int room = 0;
            double pull = 0, best = -1;
            Seat seat;
            for (int d = 0; d < kRays; ++d) {
                bool got = false;
                for (double off : {1.0, 0.84, 1.16}) {
                    const size_t at = slack.near(o.on(rays[d], off));
                    if (!free(zi, at)) continue;
                    if (!got) { got = true; ++room; pull += lure.v[at]; }
                    if (lure.v[at] - dabs(off - 1) > best) { best = lure.v[at] - dabs(off - 1); seat.from = uint32_t(at); }
                }
                if (d + 1 - room > kRays / 5) break;     // trop d'obstacles : inutile de finir le tour
            }
            if (room < kRays * 4 / 5) continue;
            seat.centre = k;
            seat.score = 2.0 * room / kRays + 0.8 * pull / kRays + 0.35 * unit(key(w.seed, 971, zi, n, int64_t(k)));
            out.push_back(seat);
        }
        most = std::min(most, out.size());
        std::partial_sort(out.begin(), out.begin() + std::ptrdiff_t(most), out.end(), [](const Seat& a, const Seat& b) { return a.score != b.score ? a.score > b.score : a.centre < b.centre; });
        out.resize(most);
        return out;
    }

    // Une meute de plus dans cette zone, si elle y tient encore. `wish` : 0 le chemin le plus long, 1 le plus court.
    bool place(int zi, int n, double wish, Rng& rng, Pack& p) const {
        Oval o;
        o.axis = polar(rng.u() * kPi);
        o.a = rng.range(1, 1.35);
        o.b = 1 / o.a;
        for (double length = mix(rule.loop_hi * 0.94, rule.loop_lo * 1.1, wish); length >= rule.loop_lo; length *= 0.86) {
            o.r = length / kTau;
            for (const Seat& seat : seats(zi, o, n, 10)) {
                o.c = slack.node(size_t(seat.centre));
                const std::vector<uint32_t> cells = tour(zi, o, seat.from);
                if (cells.size() < 8) continue;
                p.zone = zi;
                p.loop = settle(soften(zi, cells, true, wide));
                if (worthy(p)) return true;
            }
        }
        // Aucun tour ne tient : un passage, d'un bout à l'autre.
        const Grid<float> open = room(zi);
        const double lane = wide + kTurn;
        std::vector<Seat> from;
        for (uint32_t k : w.zone_nodes_[size_t(zi)]) if (free(zi, k)) from.push_back({0.6 * lure.v[k] + unit(key(w.seed, 972, zi, n, int64_t(k))), k, k});
        const size_t most = std::min(size_t(24), from.size());
        std::partial_sort(from.begin(), from.begin() + std::ptrdiff_t(most), from.end(), [](const Seat& a, const Seat& b) { return a.score != b.score ? a.score > b.score : a.centre < b.centre; });
        for (double length = mix(rule.loop_hi * 0.94, rule.loop_lo * 1.1, wish); length >= rule.loop_lo; length *= 0.86) {
            for (size_t i = 0; i < most; ++i) {
                const std::vector<uint32_t> cells = spine(zi, open, from[i].centre, length / 2 - lane * (kPi / 2));
                if (cells.size() < 6) continue;
                const std::vector<V2> line = soften(zi, cells, false, lane + wide);
                p.zone = zi;
                for (double sway : {kSway, lane}) {
                    p.loop = settle(shuttle(zi, line, lane, sway));
                    if (worthy(p)) return true;
                }
            }
        }
        return false;
    }
};

void World::stage_night() {
    packs.clear();
    const Recipe::Trails& rule = recipe.trails;
    Tracks t(*this);
    t.survey();
    for (size_t z = 0; z < recipe.zones.size(); ++z) {
        if (!recipe.prowls[z].packs) continue;
        // Les plus longs d'abord : les petits trouvent encore une place entre les grands.
        const int zi = int(z), want = std::max(rule.least, int(std::floor(rule.per_km2 * recipe.zones[z].walkable / 1e6 + 0.5)));
        for (int n = 0; n < want; ++n) {
            Rng rng(key(seed, 970, zi, n));
            const double wish = (n + rng.u()) / want;
            Pack p;
            if (!t.place(zi, n, wish, rng, p)) break;           // la zone est pleine
            const std::string row = std::to_string(n + 1);
            p.id = "pack_" + recipe.zones[z].id + (row.size() < 2 ? "_0" : "_") + row;
            V2 middle;
            double level = 0, count = 0;
            stroll(p.loop, 4, [&](V3 q, V2) { middle = middle + flat(q); level += level_at(flat(q), zi); ++count; });
            middle = middle * (1 / count);
            p.level = int(std::floor(level / count + 0.5));
            double best = 1e9;
            for (auto& s : subareas) if (s.zone == zi && dist(s.p, middle) - s.r < best) { best = dist(s.p, middle) - s.r; p.beside = s.id; }
            t.claim(p, true);
            packs.push_back(p);
        }
    }
}

// Ce que la nuit promet, mesuré sur la carte finie.
void World::prove_night() {
    auto add = [&](const char* id, const char* text, bool ok, double value) { checks.push_back({id, text, ok, value}); };
    Tracks t(*this);
    t.gather();
    Tracks::Gauge worst;
    std::vector<int> count(recipe.zones.size(), 0);
    for (auto& p : packs) {
        const Tracks::Gauge g = t.measure(p);
        for (int k = 0; k < Tracks::kWhys; ++k) worst.spare[k] = dmin(worst.spare[k], g.spare[k]);
        worst.safe = dmin(worst.safe, g.safe);
        worst.rift = dmin(worst.rift, g.rift);
        worst.trips += g.trips + (t.shoulder(p) < kShoulder);
        ++count[size_t(p.zone)];
        t.claim(p, false);
    }
    int fewest = 99;
    for (size_t z = 0; z < count.size(); ++z) if (recipe.prowls[z].packs) fewest = std::min(fewest, count[z]);
    const double open = dmin(worst.left(Tracks::Why::Road), worst.left(Tracks::Why::Rest)), mixed = dmin(worst.left(Tracks::Why::Camp), worst.left(Tracks::Why::Pack));
    add("night_everywhere", "Chaque zone dangereuse a ses meutes de nuit", fewest >= recipe.trails.least, fewest);
    add("night_roads", "D'une grande route, d'un portail, d'un seuil ou d'une halte, aucune meute ne flaire personne, même une nuit de chasse", open >= 0, open);
    add("night_safe", "Une bête de meute lancée sur quelqu'un renonce avant d'atteindre une zone sûre", worst.safe >= 0, worst.safe);
    add("night_walked", "Une meute suit tout son chemin en file, au sec, sans tomber, buter, se marcher dessus ni frôler un mur, une ruine ou un gouffre", !worst.trips && worst.left(Tracks::Why::Ruin) >= 0 && worst.rift >= 0, worst.trips);
    add("night_apart", "Deux meutes, ou une meute et un camp, restent assez loin l'une de l'autre pour ne pas se mêler", mixed >= 0, mixed);

    // À chaque veille : l'humeur la plus dure des autres zones contre la plus douce des zones entre joueurs.
    double ratio = 1e9;
    for (int part = 0; part < 3; ++part) {
        double calm = 0, harsh = 1e9;
        for (size_t z = 0; z < recipe.zones.size(); ++z) {
            const Zone& here = recipe.zones[z];
            const night::Wild* wild = recipe.nights.wild(here.id);
            const bool pvp = here.risk == Risk::Pvp;
            if (!wild || here.walkable <= 0) continue;
            double day = 0, lo = 1e9, hi = 0;
            for (auto& c : camps) if (c.zone == int(z)) for (auto& b : c.beasts) day += recipe.species[size_t(b.species)].level;
            std::vector<int> levels;
            for (size_t m = 0; m < recipe.nights.moods.size(); ++m) if (wild->always < 0 ? recipe.nights.moods[m].weight > 0 : wild->always == int(m)) levels.push_back(std::min(wild->most, recipe.nights.moods[m].levels[part]));
            for (int level : levels) {
                double pack = 0;
                int rank = 0;
                for (auto& p : packs) if (p.zone == int(z)) pack += recipe.nights.out(level, rank++, count[z]) ? double(p.level) * recipe.nights.levels[level].beasts : 0;
                const night::Vigor& v = recipe.nights.vigor(level);
                const double threat = (day + pack) * v.hp * v.power / (here.walkable / 1e4);
                lo = dmin(lo, threat); hi = dmax(hi, threat);
            }
            if (pvp) harsh = dmin(harsh, lo); else calm = dmax(calm, hi);
        }
        if (calm > 0) ratio = dmin(ratio, harsh / calm);
    }
    add("night_pvp", "À toute heure de la nuit, les zones entre joueurs restent les plus dangereuses de la carte", ratio > 1, ratio);
}

// La même question que le serveur d'une zone (native/zone/realm.cpp, « vigil »), posée à la même formule : mêmes meutes, mêmes places.
std::vector<Prowler> World::prowlers(night::Ms t) const {
    std::vector<Prowler> out;
    const night::Night& law = recipe.nights;
    const int64_t tonight = night::Night::night_of(t);
    const double seconds = double(t - law.nightfall(tonight)) / 1000;
    for (size_t z = 0; z < recipe.zones.size(); ++z) {
        const night::Wild* wild = law.wild(recipe.zones[z].id);
        const int moons = law.prowling(seed, recipe.zones[z].id, t);
        if (!wild || !moons) continue;
        std::vector<std::string> keys;
        std::vector<size_t> which;
        for (size_t i = 0; i < packs.size(); ++i) if (packs[i].zone == int(z)) { keys.push_back(packs[i].id); which.push_back(i); }
        const std::vector<int> ranks = night::Night::ranks(seed, tonight, keys);
        const size_t beasts = std::min(wild->pack.size(), size_t(law.levels[moons].beasts));
        for (size_t k = 0; k < which.size(); ++k) {
            if (!law.out(moons, ranks[k], int(keys.size()))) continue;
            std::vector<night::Point> points;
            for (auto& q : packs[which[k]].loop) points.push_back({q.x, q.y, q.z});
            const night::Loop loop(points);
            const night::Way way = night::Night::way(seed, tonight, keys[k], loop.length());
            for (size_t den = 0; den < beasts; ++den) out.push_back({int(which[k]), int(den), moons, law.station(loop, way, seconds, den)});
        }
    }
    return out;
}

// Le jour a la sienne, et elle ne bouge pas quand une meute change de chemin.
uint64_t World::night_fingerprint() const {
    Print p;
    p.u64(seed);
    for (auto& k : packs) {
        p.text(k.id.c_str()); p.text(k.beside.c_str()); p.i(k.level);
        for (auto& q : k.loop) { p.cm(q.x); p.cm(q.y); p.cm(q.z); }
    }
    return p.h;
}

}  // namespace aelyra::world
