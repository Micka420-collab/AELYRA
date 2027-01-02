#include "dungeon.h"

#include <algorithm>
#include <queue>
#include <unordered_map>

namespace aelyra::world {
namespace {

struct Builder {
    Dungeon& d;
    const DungeonRules& rules;
    Rng rng;
    struct Must { int room, encounter; };
    std::vector<Must> spine;  // pièces que toute partie traverse, dans l'ordre

    int room(RoomKind k, int w, int h) {
        Room r;
        r.kind = k; r.w = w; r.h = h;
        d.rooms.push_back(r);
        return int(d.rooms.size()) - 1;
    }
    int passage(RoomKind k = RoomKind::Passage) { const int w = 2 + int(rng.below(3)), h = 2 + int(rng.below(3)); return room(k, w, h); }
    void link(int a, int b, LinkKind k = LinkKind::Open, int arg = -1) {
        Link l;
        l.a = a; l.b = b; l.kind = k; l.arg = arg;
        d.links.push_back(l);
    }
    int key_room() { const int r = passage(RoomKind::Key); d.rooms[size_t(r)].key = d.keys++; return r; }
    int lever_room() { const int r = passage(RoomKind::Lever); d.rooms[size_t(r)].lever = d.levers++; return r; }

    // Chaque motif relie l'entrée `a` à une pièce de sortie, en boucle, avec sa propre idée de jeu.
    int two_ways(int a) {
        const int x1 = passage(), x2 = passage(RoomKind::Cache), y = passage(), b = passage();
        link(a, x1); link(x1, x2); link(x2, b); link(a, y); link(y, b);
        d.patterns.push_back("deux_routes");
        return b;
    }
    int key_loop(int a) {
        const int x = passage(), k = key_room(), b = passage();
        link(a, x); link(x, k);
        link(k, a, LinkKind::Drop);
        link(a, b, LinkKind::Key, d.rooms[size_t(k)].key);
        d.patterns.push_back("cle_et_saut");
        return b;
    }
    int lever_loop(int a) {
        const int x = passage(), l = lever_room(), b = passage();
        link(a, x);
        link(a, l);
        link(l, x, LinkKind::Drop);
        link(x, b, LinkKind::Lever, d.rooms[size_t(l)].lever);
        d.patterns.push_back("herse_et_levier");
        return b;
    }
    int hidden_way(int a) {
        const int x1 = passage(), x2 = passage(RoomKind::Lore), b = passage();
        link(a, x1); link(x1, x2); link(x2, b);
        link(a, b, LinkKind::Secret);
        d.patterns.push_back("passage_cache");
        return b;
    }
    int two_keys(int a) {
        const int k1 = key_room(), y = passage(), k2 = key_room(), m = passage(), b = passage();
        link(a, k1); link(a, y); link(y, k2);
        link(a, m, LinkKind::Key, d.rooms[size_t(k1)].key);
        link(m, b, LinkKind::Key, d.rooms[size_t(k2)].key);
        link(k2, m, LinkKind::Shortcut);
        d.patterns.push_back("deux_cles");
        return b;
    }
    int tide_ways(int a) {
        d.rooms[size_t(a)].tide_switch = true;
        const int low = passage(), high = passage(RoomKind::Cache), b = passage();
        link(a, low, LinkKind::LowTide); link(low, b);
        link(a, high, LinkKind::HighTide); link(high, b);
        d.patterns.push_back("deux_marees");
        return b;
    }

    void graph() {
        d.start = room(RoomKind::Entrance, 3, 3);
        spine.push_back({d.start, -1});
        int at = d.start, hub = d.start;
        const int arena = arena_cells(rules.arena_radius);
        int last_pattern = -1;
        for (int e = 0; e < rules.encounters; ++e) {
            // Le tout premier tronçon reste simple : on apprend le lieu avant ses serrures.
            int p;
            do p = int(rng.below(rules.tide ? 6 : 5)); while (p == last_pattern || (e == 0 && (p == 2 || p == 4)));
            last_pattern = p;
            switch (p) {
                case 0: at = two_ways(at); break;
                case 1: at = key_loop(at); break;
                case 2: at = lever_loop(at); break;
                case 3: at = hidden_way(at); break;
                case 4: at = two_keys(at); break;
                default: at = tide_ways(at); break;
            }
            const bool boss = e + 1 == rules.encounters;
            d.rooms[size_t(at)].checkpoint = true;
            const int r = room(boss ? RoomKind::Boss : RoomKind::Arena, arena, arena);
            d.rooms[size_t(r)].encounter = e;
            d.rooms[size_t(r)].round = true;
            link(at, r);
            spine.push_back({at, -1});
            spine.push_back({r, e});
            if (boss) {
                d.boss = r;
                // Après la victoire, un monte-charge ramène à l'entrée : jamais de demi-tour forcé.
                const int prize = passage(RoomKind::Cache);
                link(r, prize, LinkKind::Cleared, e);
                link(hub, prize, LinkKind::Lift);
            } else {
                const int next = passage(e == rules.encounters / 2 - 1 ? RoomKind::Hub : RoomKind::Passage);
                link(r, next, LinkKind::Cleared, e);
                if (e > 0 && e == rules.encounters / 2) link(hub, next, LinkKind::Lift);
                spine.push_back({next, -1});
                at = next;
            }
        }
        // Impasses utiles : réserves, traces, pièces cachées.
        std::vector<int> hosts;
        for (size_t i = 0; i < d.rooms.size(); ++i) {
            const RoomKind k = d.rooms[i].kind;
            if (k == RoomKind::Passage || k == RoomKind::Hub || k == RoomKind::Lore || k == RoomKind::Key) hosts.push_back(int(i));
        }
        rng.shuffle(hosts);
        for (int i = 0; i < rules.extras && i < int(hosts.size()); ++i) {
            const int kind = i % 3;
            const int w = 2 + int(rng.below(2)), h = 2 + int(rng.below(2));
            const int r = room(kind == 0 ? RoomKind::Cache : (kind == 1 ? RoomKind::Lore : RoomKind::Secret), w, h);
            link(hosts[size_t(i)], r, kind == 2 ? LinkKind::Secret : LinkKind::Open);
        }
        d.encounters = rules.encounters;
    }

    // Le plan change à chaque tirage, le récit non : chaque scène écrite prend une pièce que l'on traverse forcément,
    // dans l'ordre du récit. Celle qui porte le nom d'un combat se joue pendant ce combat.
    bool stage_scenes() {
        const size_t n = rules.scenes.size();
        std::vector<int> spot(n, -1);
        int last = -1;
        for (size_t i = 0; i < n; ++i) for (size_t k = 0; k < spine.size(); ++k)
            if (rules.scenes[i].encounter >= 0 && spine[k].encounter == rules.scenes[i].encounter && int(k) > last && spine[k].room != d.boss) { spot[i] = last = int(k); break; }
        for (size_t i = 0; i < n;) {
            if (spot[i] >= 0) { ++i; continue; }
            size_t j = i;
            while (j < n && spot[j] < 0) ++j;
            const int lo = i ? spot[i - 1] + 1 : 0, hi = j < n ? spot[j] : int(spine.size());
            std::vector<int> free;
            for (int pass = 0; pass < 2 && free.size() < j - i; ++pass) {
                free.clear();
                for (int k = lo; k < hi; ++k) if (spine[size_t(k)].room != d.boss && (pass || spine[size_t(k)].encounter < 0)) free.push_back(k);
            }
            if (free.size() < j - i) return false;
            for (size_t m = i; m < j; ++m) spot[m] = free[(m - i) * free.size() / (j - i)];
            i = j;
        }
        for (size_t i = 0; i < n; ++i) {
            Room& r = d.rooms[size_t(spine[size_t(spot[i])].room)];
            r.scene = int(i);
            if (!r.round) { r.w = std::max(r.w, 3); r.h = std::max(r.h, 3); }  // de la place pour ce qui s'y raconte
        }
        return true;
    }
};

// ---- Plan au sol : pièces posées une à une, couloirs tracés par le plus court chemin sans jamais se toucher. ----
struct Layout {
    Dungeon& d;
    Rng& rng;
    int n;                       // côté de la grille de travail
    std::vector<int16_t> grid;   // -1 vide

    int16_t& at(int x, int y) { return grid[size_t(y) * size_t(n) + size_t(x)]; }
    bool free_box(int x, int y, int w, int h) {
        if (x < 2 || y < 2 || x + w > n - 2 || y + h > n - 2) return false;
        for (int j = y - 1; j <= y + h; ++j) for (int i = x - 1; i <= x + w; ++i) if (at(i, j) != -1) return false;
        return true;
    }
    static bool inside_round(const Room& r, int i, int j) {
        const double cx = r.w / 2.0, cy = r.h / 2.0;
        return sq(i + 0.5 - cx) + sq(j + 0.5 - cy) <= sq(r.w / 2.0) + 0.3;
    }
    void put(int id) {
        const Room& r = d.rooms[size_t(id)];
        for (int j = 0; j < r.h; ++j) for (int i = 0; i < r.w; ++i) if (!r.round || inside_round(r, i, j)) at(r.x + i, r.y + j) = int16_t(id);
    }
    // Un couloir ne frôle que les deux pièces qu'il relie : sinon il créerait un passage que la preuve ignore.
    bool clear_cell(int x, int y, int a, int b, int link_label) {
        for (int k = 0; k < 8; k += 2) {
            const int v = at(x + kDx[k], y + kDy[k]);
            if (v != -1 && v != a && v != b && v != link_label) return false;
        }
        return true;
    }
    bool touches(int x, int y, int id) {
        for (int k = 0; k < 8; k += 2) if (at(x + kDx[k], y + kDy[k]) == id) return true;
        return false;
    }
    bool route(int li) {
        Link& l = d.links[size_t(li)];
        const Room &a = d.rooms[size_t(l.a)], &b = d.rooms[size_t(l.b)];
        const int label = 1000 + li;
        std::vector<int> from(grid.size(), -2);
        std::vector<int> cost(grid.size(), 1 << 29);
        using Q = std::pair<int, int>;
        std::priority_queue<Q, std::vector<Q>, std::greater<Q>> q;
        auto usable = [&](int x, int y) { return x > 1 && y > 1 && x < n - 2 && y < n - 2 && at(x, y) == -1 && clear_cell(x, y, l.a, l.b, label); };
        for (int y = a.y - 1; y <= a.y + a.h; ++y) for (int x = a.x - 1; x <= a.x + a.w; ++x) {
            if (x < 2 || y < 2 || x >= n - 2 || y >= n - 2 || !usable(x, y) || !touches(x, y, l.a)) continue;
            const int k = y * n + x;
            cost[size_t(k)] = 10; from[size_t(k)] = -1;
            q.push({10, k});
        }
        while (!q.empty()) {
            const auto [c, k] = q.top();
            q.pop();
            if (c > cost[size_t(k)]) continue;
            const int x = k % n, y = k / n;
            if (touches(x, y, l.b)) {
                for (int m = k; m >= 0; m = from[size_t(m)]) l.path.push_back({m % n, m / n});
                std::reverse(l.path.begin(), l.path.end());
                // Le couloir s'arrête dès qu'il touche l'arrivée, et ne repasse pas contre le départ.
                size_t first = 0;
                for (size_t i = 0; i < l.path.size(); ++i) if (touches(l.path[i].x, l.path[i].y, l.a)) first = i;
                l.path.erase(l.path.begin(), l.path.begin() + long(first));
                for (auto& p : l.path) at(p.x, p.y) = int16_t(label);
                (void)b;
                return true;
            }
            const int before = from[size_t(k)];
            for (int o = 0; o < 8; o += 2) {
                const int nx = x + kDx[o], ny = y + kDy[o];
                if (!usable(nx, ny)) continue;
                const int m = ny * n + nx;
                // Un virage coûte un peu : les couloirs restent lisibles.
                const bool turn = before >= 0 && (k - before) != (m - k);
                const int nc = c + 10 + (turn ? 6 : 0);
                if (nc < cost[size_t(m)]) { cost[size_t(m)] = nc; from[size_t(m)] = k; q.push({nc, m}); }
            }
        }
        return false;
    }

    bool place() {
        std::vector<uint8_t> done(d.rooms.size(), 0);
        std::vector<int> order{d.start};
        Room& s = d.rooms[size_t(d.start)];
        s.x = n / 2; s.y = n / 2;
        put(d.start);
        done[size_t(d.start)] = 1;
        // Ordre du graphe : chaque pièce se pose près de ses voisines déjà posées.
        for (size_t h = 0; h < order.size(); ++h) for (auto& l : d.links) {
            if (l.kind == LinkKind::Lift) continue;
            const int o = l.a == order[h] ? l.b : (l.b == order[h] ? l.a : -1);
            if (o >= 0 && !done[size_t(o)]) { done[size_t(o)] = 1; order.push_back(o); d.rooms[size_t(o)].depth = d.rooms[size_t(order[h])].depth + 1; }
        }
        if (order.size() != d.rooms.size()) return false;
        std::fill(done.begin(), done.end(), uint8_t(0));
        done[size_t(d.start)] = 1;
        double hx = 1, hy = 0;  // cap général : le donjon s'enfonce au lieu de tourner sur lui-même
        for (size_t h = 1; h < order.size(); ++h) {
            const int id = order[h];
            Room& r = d.rooms[size_t(id)];
            std::vector<int> near;
            for (auto& l : d.links) {
                if (l.kind == LinkKind::Lift) continue;
                if (l.a == id && done[size_t(l.b)]) near.push_back(l.b);
                if (l.b == id && done[size_t(l.a)]) near.push_back(l.a);
            }
            // On classe les emplacements possibles, puis on garde le premier dont tous les couloirs passent.
            struct Spot { double score; int x, y; };
            std::vector<Spot> spots;
            for (int reach = 2; reach <= 14 && spots.size() < 24; reach += 3) for (int tries = 0; tries < 40; ++tries) {
                const Room& o = d.rooms[size_t(near[rng.below(uint32_t(near.size()))])];
                const V2 dir = polar(rng.u() * kTau);
                const double gap = reach + rng.below(3);
                const int x = int(std::floor(o.x + o.w / 2.0 + dir.x * (o.w / 2.0 + r.w / 2.0 + gap) - r.w / 2.0 + 0.5));
                const int y = int(std::floor(o.y + o.h / 2.0 + dir.y * (o.h / 2.0 + r.h / 2.0 + gap) - r.h / 2.0 + 0.5));
                if (!free_box(x, y, r.w, r.h)) continue;
                double score = 3 * rng.u() - 6.4 * ((x - o.x) * hx + (y - o.y) * hy) / dmax(1.0, hypot2(x - o.x, y - o.y));
                for (int k : near) {
                    const Room& q = d.rooms[size_t(k)];
                    score += dabs(q.x + q.w / 2.0 - x - r.w / 2.0) + dabs(q.y + q.h / 2.0 - y - r.h / 2.0) - (q.w + r.w) / 2.0;
                }
                spots.push_back({score, x, y});
            }
            std::sort(spots.begin(), spots.end(), [](const Spot& p, const Spot& q) { return p.score != q.score ? p.score < q.score : (p.x != q.x ? p.x < q.x : p.y < q.y); });
            bool settled = false;
            for (size_t c = 0; c < spots.size() && c < 14 && !settled; ++c) {
                const std::vector<int16_t> before = grid;
                r.x = spots[c].x; r.y = spots[c].y;
                put(id);
                // Les couloirs vers les pièces déjà posées, du plus court au plus long.
                std::vector<std::pair<int, int>> todo;
                for (size_t li = 0; li < d.links.size(); ++li) {
                    const Link& l = d.links[li];
                    if (l.kind == LinkKind::Lift) continue;
                    const int o = l.a == id ? l.b : (l.b == id ? l.a : -1);
                    if (o < 0 || !done[size_t(o)]) continue;
                    const Room& q = d.rooms[size_t(o)];
                    todo.push_back({std::abs(q.x - r.x) + std::abs(q.y - r.y), int(li)});
                }
                std::sort(todo.begin(), todo.end());
                settled = true;
                for (auto& w : todo) if (!route(w.second)) { settled = false; break; }
                if (!settled) { grid = before; for (auto& w : todo) d.links[size_t(w.second)].path.clear(); }
            }
            if (!settled) return false;
            done[size_t(id)] = 1;
            if (r.kind == RoomKind::Arena) { const double w = hx; if (rng.chance(0.5)) { hx = -hy; hy = w; } else { hx = hy; hy = -w; } }
        }
        return true;
    }

    void crop() {
        int x0 = n, y0 = n, x1 = 0, y1 = 0;
        for (int y = 0; y < n; ++y) for (int x = 0; x < n; ++x) if (at(x, y) != -1) { x0 = std::min(x0, x); y0 = std::min(y0, y); x1 = std::max(x1, x); y1 = std::max(y1, y); }
        --x0; --y0; ++x1; ++y1;
        d.width = x1 - x0 + 1; d.height = y1 - y0 + 1;
        d.cells.assign(size_t(d.width) * size_t(d.height), -1);
        for (int y = 0; y < d.height; ++y) for (int x = 0; x < d.width; ++x) d.cells[size_t(y) * size_t(d.width) + size_t(x)] = at(x + x0, y + y0);
        for (auto& r : d.rooms) { r.x -= x0; r.y -= y0; }
        for (auto& l : d.links) for (auto& c : l.path) { c.x -= x0; c.y -= y0; }
    }
};

constexpr double kDropFall = 2.4;  // un saut descend assez pour qu'on ne puisse pas remonter

// On descend en avançant, sans jamais dépasser la pente d'un escalier.
void settle_heights(Dungeon& d) {
    for (auto& r : d.rooms) r.z = -2.2 * r.depth;
    for (int round = 0; round < 400; ++round) {
        bool moved = false;
        for (auto& l : d.links) {
            if (l.kind == LinkKind::Lift) continue;
            Room &a = d.rooms[size_t(l.a)], &b = d.rooms[size_t(l.b)];
            const double span = 0.42 * kDungeonCell * double(l.path.size() + 1), gap = b.z - a.z;
            if (l.kind == LinkKind::Drop && gap > -kDropFall - 0.05) {
                const double fix = (gap + kDropFall + 0.1) / 2;
                a.z += fix; b.z -= fix;
                moved = true;
                continue;
            }
            if (dabs(gap) <= span + 1e-9) continue;
            const double fix = (dabs(gap) - span) / 2 * (gap > 0 ? 1 : -1);
            a.z += fix; b.z -= fix;
            moved = true;
        }
        if (!moved) break;
    }
}

struct State { uint32_t room, flags; bool tide; };

struct Rules {
    const Dungeon& d;
    std::vector<std::vector<int>> out;  // liens par pièce
    std::vector<int> shortcut_bit;
    int bits = 0, cleared0, keys0, levers0;

    explicit Rules(const Dungeon& dd) : d(dd), out(dd.rooms.size()), shortcut_bit(dd.links.size(), -1) {
        cleared0 = 0; bits += d.encounters;
        keys0 = bits; bits += d.keys;
        levers0 = bits; bits += d.levers;
        for (size_t i = 0; i < d.links.size(); ++i) {
            out[size_t(d.links[i].a)].push_back(int(i));
            out[size_t(d.links[i].b)].push_back(int(i));
            if (d.links[i].kind == LinkKind::Shortcut || d.links[i].kind == LinkKind::Lift) shortcut_bit[i] = bits++;
        }
    }
    uint64_t pack(const State& s) const { return uint64_t(s.room) << 33 | uint64_t(s.flags) << 1 | (s.tide ? 1 : 0); }
    static State unpack(uint64_t k) { return {uint32_t(k >> 33), uint32_t(k >> 1), (k & 1) != 0}; }
    // Entrer dans une pièce ramasse sa clé, tire son levier, gagne sa rencontre.
    State enter(State s, int room) const {
        const Room& r = d.rooms[size_t(room)];
        s.room = uint32_t(room);
        if (r.key >= 0) s.flags |= 1u << (keys0 + r.key);
        if (r.lever >= 0) s.flags |= 1u << (levers0 + r.lever);
        if (r.encounter >= 0) s.flags |= 1u << (cleared0 + r.encounter);
        return s;
    }
    template <class F> void each(const State& s, F go) const {
        auto has = [&](int bit) { return (s.flags >> bit & 1u) != 0; };
        if (d.rooms[s.room].tide_switch) { State t = s; t.tide = !t.tide; go(t); }
        for (int li : out[s.room]) {
            const Link& l = d.links[size_t(li)];
            const bool forward = l.a == int(s.room);
            const int to = forward ? l.b : l.a;
            State t = s;
            switch (l.kind) {
                case LinkKind::Key: if (!has(keys0 + l.arg)) continue; break;
                case LinkKind::Lever: if (!has(levers0 + l.arg)) continue; break;
                case LinkKind::Cleared: if (!has(cleared0 + l.arg)) continue; break;
                case LinkKind::Drop: if (!forward) continue; break;
                case LinkKind::Shortcut:
                case LinkKind::Lift:
                    if (forward && !has(shortcut_bit[size_t(li)])) continue;
                    t.flags |= 1u << shortcut_bit[size_t(li)];
                    break;
                case LinkKind::LowTide: if (s.tide) continue; break;
                case LinkKind::HighTide: if (!s.tide) continue; break;
                default: break;
            }
            go(enter(t, to));
        }
    }
};

// Sans la pièce d'une scène, ni les scènes suivantes ni le gardien ne sont atteignables : on ne peut pas la sauter.
// Les serrures sont ignorées, donc la preuve vaut pour toutes les parties. Raccourcis et monte-charge s'ouvrent du fond.
bool check_scenes(const Dungeon& d) {
    std::vector<int> where;
    for (size_t i = 0; i < d.rooms.size(); ++i) {
        const int s = d.rooms[i].scene;
        if (s < 0) continue;
        if (size_t(s) >= where.size()) where.resize(size_t(s) + 1, -1);
        if (where[size_t(s)] >= 0) return false;
        where[size_t(s)] = int(i);
    }
    if (where.size() != d.rules.scenes.size()) return false;  // une scène oubliée ne se voit pas dans les salles
    for (int r : where) if (r < 0 || r == d.boss) return false;
    for (size_t s = 0; s < where.size(); ++s) {
        if (where[s] == d.start) continue;
        std::vector<uint8_t> seen(d.rooms.size(), 0);
        std::vector<int> q{d.start};
        seen[size_t(d.start)] = 1; seen[size_t(where[s])] = 1;
        for (size_t h = 0; h < q.size(); ++h) for (auto& l : d.links) {
            int to = -1;
            if (l.a == q[h] && l.kind != LinkKind::Shortcut && l.kind != LinkKind::Lift) to = l.b;
            else if (l.b == q[h] && l.kind != LinkKind::Drop) to = l.a;
            if (to >= 0 && !seen[size_t(to)]) { seen[size_t(to)] = 1; q.push_back(to); }
        }
        for (int r : q) {
            if (r == d.boss) return false;
            for (size_t t = s + 1; t < where.size(); ++t) if (r == where[t]) return false;
        }
    }
    return true;
}

bool check_geometry(const Dungeon& d) {
    const int w = d.width, h = d.height;
    auto cell = [&](int x, int y) { return x < 0 || y < 0 || x >= w || y >= h ? -1 : int(d.cells[size_t(y) * size_t(w) + size_t(x)]); };
    std::vector<uint8_t> ends(d.links.size(), 0);
    for (int y = 0; y < h; ++y) for (int x = 0; x < w; ++x) {
        const int a = cell(x, y);
        if (a < 0) continue;
        for (int k = 0; k < 4; k += 2) {
            const int b = cell(x + kDx[k], y + kDy[k]);
            if (b < 0 || a == b) continue;
            const int room = std::min(a, b), corridor = std::max(a, b);
            // Deux pièces, ou deux couloirs, ne se touchent jamais.
            if (room >= 1000 || corridor < 1000) return false;
            const Link& l = d.links[size_t(corridor - 1000)];
            if (room == l.a) ends[size_t(corridor - 1000)] |= 1;
            else if (room == l.b) ends[size_t(corridor - 1000)] |= 2;
            else return false;
        }
    }
    for (auto& r : d.rooms) if (r.encounter >= 0 && 0.5 * std::min(r.w, r.h) * kDungeonCell - kDungeonWall < d.rules.arena_radius) return false;  // le combat ne tient pas entre les murs
    for (size_t i = 0; i < d.links.size(); ++i) {
        const Link& l = d.links[i];
        if (l.kind == LinkKind::Lift) { if (!l.path.empty() || ends[i]) return false; continue; }
        if (ends[i] != 3) return false;
        for (size_t c = 1; c < l.path.size(); ++c) if (std::abs(l.path[c].x - l.path[c - 1].x) + std::abs(l.path[c].y - l.path[c - 1].y) != 1) return false;
        const double fall = d.rooms[size_t(l.a)].z - d.rooms[size_t(l.b)].z;
        if (dabs(fall) > 0.45 * kDungeonCell * double(l.path.size() + 1)) return false;
        if (l.kind == LinkKind::Drop && fall < kDropFall - 0.2) return false;  // sinon on pourrait remonter le saut
    }
    return true;
}

}  // namespace

// Parcourt tous les états possibles : pièce, clés, leviers, rencontres gagnées, raccourcis ouverts, marée.
DungeonProof prove(const Dungeon& d) {
    DungeonProof p;
    const Rules rules(d);
    if (rules.bits > 31) return p;
    const State first = rules.enter({0, 0, false}, d.start);
    std::unordered_map<uint64_t, uint32_t> index;
    std::vector<uint64_t> states;
    std::vector<uint32_t> steps;
    std::vector<std::vector<uint32_t>> back;
    auto add = [&](const State& s, uint32_t from, uint32_t step) {
        const uint64_t k = rules.pack(s);
        auto it = index.find(k);
        uint32_t id;
        if (it == index.end()) {
            id = uint32_t(states.size());
            index.emplace(k, id);
            states.push_back(k); steps.push_back(step); back.emplace_back();
        } else id = it->second;
        if (from != ~0u) back[id].push_back(from);
    };
    add(first, ~0u, 0);
    p.ordered = true;
    std::vector<uint8_t> seen(d.rooms.size(), 0);
    const uint32_t boss_bit = 1u << (d.encounters - 1);
    for (size_t h = 0; h < states.size(); ++h) {
        if (states.size() > 400000) return p;
        const State s = Rules::unpack(states[h]);
        seen[s.room] = 1;
        const uint32_t st = steps[h];
        rules.each(s, [&](const State& t) {
            // Une rencontre ne commence jamais avant la précédente.
            const int e = d.rooms[t.room].encounter;
            if (e > 0 && !(s.flags >> (e - 1) & 1u)) p.ordered = false;
            add(t, uint32_t(h), st + 1);
        });
    }
    p.states = int(states.size());
    // Fin : le gardien est vaincu et l'on est revenu à l'entrée.
    std::vector<uint8_t> good(states.size(), 0);
    std::vector<uint32_t> queue;
    int best = 1 << 30;
    for (size_t i = 0; i < states.size(); ++i) {
        const State s = Rules::unpack(states[i]);
        if (int(s.room) == d.start && (s.flags & boss_bit)) { good[i] = 1; queue.push_back(uint32_t(i)); best = std::min(best, int(steps[i])); }
    }
    p.solvable = !queue.empty();
    p.shortest = p.solvable ? best : 0;
    for (size_t h = 0; h < queue.size(); ++h) for (uint32_t b : back[queue[h]]) if (!good[b]) { good[b] = 1; queue.push_back(b); }
    p.no_dead_end = true;
    for (uint8_t g : good) if (!g) p.no_dead_end = false;
    p.all_rooms = true;
    for (uint8_t s : seen) if (!s) p.all_rooms = false;
    p.geometry = check_geometry(d);
    p.scenes = check_scenes(d);
    return p;
}

Dungeon make_dungeon(const DungeonRules& rules, uint64_t seed) {
    Dungeon d;
    for (int attempt = 0; attempt < 400; ++attempt) {
        d = Dungeon();
        d.id = rules.id; d.theme = rules.theme; d.variant = rules.variant; d.seed = seed; d.attempts = attempt + 1;
        d.rules = rules;
        Builder b{d, rules, Rng(key(seed, 900, attempt)), {}};
        b.graph();
        if (!b.stage_scenes()) return d;  // trop de scènes pour ce donjon : la recette est refusée
        Layout l{d, b.rng, 150, std::vector<int16_t>(150 * 150, -1)};
        if (!l.place()) continue;
        l.crop();
        settle_heights(d);
        d.proof = prove(d);
        if (!d.proof.ok()) continue;
        for (auto& k : d.links) d.walk_m += kDungeonCell * double(k.path.size());
        return d;
    }
    return d;  // proof.ok() est faux : l'appelant refuse le donjon
}

uint64_t fingerprint(const Dungeon& d) {
    Print p;
    p.text(d.id.c_str());
    p.text(d.variant.c_str());
    for (auto& r : d.rooms) { p.byte(uint8_t(r.kind)); p.i(r.x); p.i(r.y); p.i(r.w); p.i(r.h); p.cm(r.z); p.i(r.key); p.i(r.lever); p.i(r.encounter); p.i(r.scene); }
    for (auto& l : d.links) { p.i(l.a); p.i(l.b); p.byte(uint8_t(l.kind)); p.i(l.arg); for (auto& c : l.path) { p.i(c.x); p.i(c.y); } }
    return p.h;
}

}  // namespace aelyra::world
