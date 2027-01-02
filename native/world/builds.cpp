// Bâti : ruines montées module par module, villages, camps et lampes des grandes routes.
#include <algorithm>

#include "world.h"

namespace aelyra::world {
namespace {

constexpr double kBody = 0.45;  // rayon d'un personnage

// Repère local d'un chantier : +x va de l'entrée vers le cœur.
struct Mason {
    const World& w;
    std::vector<Piece>& out;
    V2 origin;
    double yaw, floor_z, age;
    uint32_t noise_seed;
    Rng rng;
    double s = 0, c = 1;

    Mason(const World& world, std::vector<Piece>& pieces, V2 o, double angle, double z, double wear, uint64_t salt)
        : w(world), out(pieces), origin(o), yaw(angle), floor_z(z), age(wear), noise_seed(uint32_t(salt)), rng(salt) { sincos(angle, s, c); }

    V2 at(double x, double y) const { return {origin.x + x * c - y * s, origin.y + x * s + y * c}; }
    // L'usure vient par plaques : un angle entier s'effondre pendant que l'autre tient.
    double decay(double x, double y) const { return age + 0.62 * noise((origin.x + x) / 8.3, (origin.y + y) / 8.3, noise_seed); }
    int put(Part kind, int variant, double x, double y, double z, double turn, double sx, double sy, double sz, int a = -1, int b = -1) {
        const V2 p = at(x, y);
        Piece q;
        q.kind = uint8_t(kind); q.variant = uint8_t(variant); q.lean_a = int16_t(a); q.lean_b = int16_t(b);
        q.x = float(p.x); q.y = float(p.y); q.z = float(floor_z + z); q.yaw = float(yaw + turn);
        q.sx = float(sx); q.sy = float(sy); q.sz = float(sz);
        out.push_back(q);
        return int(out.size()) - 1;
    }
    // Un tirage par ligne : l'ordre des arguments d'un appel change d'un compilateur à l'autre, pas celui des instructions.
    void rubble(double x, double y, double size) {
        const int shape = int(rng.below(4)) << 1;
        const double dx = rng.range(-0.8, 0.8), dy = rng.range(-0.8, 0.8), turn = rng.u() * kTau, wide = rng.range(0.6, 1), tall = rng.range(0.28, 0.5);
        put(Part::Rubble, shape, x + dx, y + dy, -0.1, turn, size, size * wide, size * tall);
    }
    void crate(double x, double y, double size, double tall) {
        const int shape = int(rng.below(3)) << 1;
        const double dx = rng.range(-1, 1), turn = rng.u();
        put(Part::Crate, shape, x + dx, y, 0, turn, size, size, tall);
    }
    bool whole(int i) const { return i >= 0 && !(out[size_t(i)].variant & 1); }

    // Pile en nervure : effilée comme une côte, cerclée de cuivre quand elle a tenu.
    int pier(double x, double y, double h, double thick, double lean = 0) {
        const double d = decay(x, y);
        if (d > 0.62) {
            const int i = put(Part::Pier, 1, x, y, -0.4, lean, thick, thick, 0.4 + h * rng.range(0.12, 0.55));
            if (rng.chance(0.7)) rubble(x + 1.1, y + 0.6, rng.range(0.7, 1.5));
            return i;
        }
        const int i = put(Part::Pier, 0, x, y, -0.4, lean, thick, thick, h + 0.4);
        if (rng.chance(0.6)) put(Part::Hoop, 0, x, y, h * rng.range(0.32, 0.7), lean, thick * 1.12, thick * 1.12, 0.16);
        return i;
    }
    // Une arche n'existe que si ses deux piles sont entières.
    void arch(int a, int b, double thick, double rise) {
        const Piece p = out[size_t(a)], q = out[size_t(b)];
        const double span = hypot2(q.x - p.x, q.y - p.y), mx = (p.x + q.x) / 2, my = (p.y + q.y) / 2;
        const double lx = (mx - origin.x) * c + (my - origin.y) * s, ly = (my - origin.y) * c - (mx - origin.x) * s;
        if (whole(a) && whole(b) && decay(lx, ly) < 0.66) {
            put(Part::Arch, 0, lx, ly, dmin(double(p.z) + p.sz, double(q.z) + q.sz) - floor_z, datan2(q.y - p.y, q.x - p.x) - yaw, span, thick, rise, a, b);
        } else if (rng.chance(0.5)) {
            rubble(lx, ly, rng.range(0.7, 1.7));
        }
    }
    void wall(double x0, double y0, double x1, double y1, double h, double thick, bool windows = false) {
        const double l = hypot2(x1 - x0, y1 - y0), turn = datan2(y1 - y0, x1 - x0);
        const int n = std::max(1, int(std::floor(l / 2.6 + 0.5)));
        for (int i = 0; i < n; ++i) {
            const double t = (i + 0.5) / n, x = mix(x0, x1, t), y = mix(y0, y1, t), d = decay(x, y);
            if (d > 0.74) { if (rng.chance(0.55)) rubble(x, y, rng.range(0.8, 1.6)); continue; }
            const bool broken = d > 0.4;
            const int shape = int(rng.below(3)) << 2;
            const double left = broken ? rng.range(0.25, 0.72) : 1;
            put(Part::Wall, (broken ? 1 : 0) | (windows && !broken && (i & 1) ? 2 : 0) | shape, x, y, -0.5, turn, l / n + 0.06, thick, 0.5 + h * left);
        }
    }
    void slab(double x, double y, double sx, double sy, double turn = 0) { if (decay(x, y) < 0.8) put(Part::Slab, int(rng.below(4)) << 1, x, y, -0.08, turn, sx, sy, 0.16); }
};

// Un personnage large de 0,9 m part de l'entrée : atteint-il chaque but ? Grille de 0,5 m, pente du sol comprise.
// Un but hors d'atteinte peut se déplacer vers la case praticable la plus proche, à `snap` mètres au plus.
bool walkable(const World& w, const std::vector<Piece>& pieces, V2 centre, double reach, V2 from, std::vector<V2>& goals, double snap) {
    const int n = int(std::ceil(reach * 4)) | 1;
    const double org = -(n - 1) * 0.25;
    std::vector<uint8_t> shut(size_t(n) * size_t(n), 0);
    auto node = [&](int i, int j) { return V2{centre.x + org + i * 0.5, centre.y + org + j * 0.5}; };
    auto cell = [&](V2 p, int& i, int& j) {
        i = int(std::floor((p.x - centre.x - org) / 0.5 + 0.5)); j = int(std::floor((p.y - centre.y - org) / 0.5 + 0.5));
        return i >= 0 && j >= 0 && i < n && j < n;
    };
    std::vector<Solid> walls;
    for (auto& p : pieces) solids_of(p, walls);
    for (auto& b : walls) {
        const double r = (b.w > 0 ? 0.5 * hypot2(b.w, b.d) : b.r) + kBody + 0.6;
        int i0, j0, i1, j1;
        cell({b.p.x - r, b.p.y - r}, i0, j0);
        cell({b.p.x + r, b.p.y + r}, i1, j1);
        for (int j = std::max(0, j0); j <= std::min(n - 1, j1); ++j) for (int i = std::max(0, i0); i <= std::min(n - 1, i1); ++i)
            if (gap_to(b, node(i, j)) < kBody) shut[size_t(j) * size_t(n) + size_t(i)] = 1;
    }
    std::vector<float> h(shut.size(), 1e9f);
    auto level = [&](int k) { float& v = h[size_t(k)]; if (v > 1e8f) { const V2 p = node(k % n, k / n); v = float(w.height(p.x, p.y)); } return double(v); };
    int i, j;
    if (!cell(from, i, j)) return false;
    std::vector<uint8_t> seen(shut.size(), 0);
    std::vector<int> queue{j * n + i};
    if (shut[size_t(queue[0])]) return false;
    seen[size_t(queue[0])] = 1;
    for (size_t head = 0; head < queue.size(); ++head) {
        const int k = queue[head], x = k % n, y = k / n;
        for (int d = 0; d < 8; d += 2) {
            const int a = x + kDx[d], b = y + kDy[d];
            if (a < 0 || b < 0 || a >= n || b >= n) continue;
            const int m = b * n + a;
            if (seen[size_t(m)] || shut[size_t(m)] || dabs(level(m) - level(k)) > 0.5) continue;
            seen[size_t(m)] = 1;
            queue.push_back(m);
        }
    }
    for (auto& g : goals) {
        bool ok = false;
        if (!cell(g, i, j)) return false;
        for (int b = -2; b <= 2; ++b) for (int a = -2; a <= 2; ++a) if (i + a >= 0 && j + b >= 0 && i + a < n && j + b < n) ok = ok || seen[size_t((j + b) * n + i + a)];
        if (!ok && snap > 0) {
            double best = snap;
            const V2 old = g;
            for (int k : queue) { const V2 p = node(k % n, k / n); if (dist(p, old) < best) { best = dist(p, old); g = p; ok = true; } }
        }
        if (!ok) return false;
    }
    return true;
}

constexpr double kDoorIn = 0.6, kDoorOut = 5.8, kDoorWide = 8.6;  // corps d'une porte de donjon, dans son repère
V2 local_to(V2 o, double yaw, double x, double y) { double s, c; sincos(yaw, s, c); return {o.x + x * c - y * s, o.y + x * s + y * c}; }

}  // namespace

bool solid_of(const Piece& p, Solid& b) {
    b = {{p.x, p.y}, 0, 0, 0, p.yaw, p.z, double(p.z) + p.sz};
    switch (Part(p.kind)) {
        case Part::Pier: case Part::Mast: b.r = p.sx / 2.0; return true;
        case Part::Wall: case Part::Shelf: case Part::Kiln: case Part::Altar: case Part::House: case Part::Stall: case Part::Crate:
        case Part::Fence: case Part::Tent: case Part::Anchor:
            b.w = p.sx; b.d = p.sy; return true;
        case Part::Rubble: b.r = p.sx * 0.42; return p.sz > 0.5f;
        case Part::Basin: case Part::Well: case Part::Brazier: b.r = p.sx / 2.0; return true;
        case Part::Rib: b.r = 0.5; return true;
        case Part::Lamp: case Part::Sign: b.r = 0.18; return true;
        default: return false;
    }
}
// Les grands modules de la ville haute ont plusieurs volumes : on passe sous la Grande Cloche, entre les piles d'un pavillon.
void solids_of(const Piece& p, std::vector<Solid>& out) {
    Solid one;
    if (solid_of(p, one)) { out.push_back(one); return; }
    const double w = p.sx, d = p.sy, h = p.sz, z = p.z, yaw = p.yaw;
    auto box = [&](double x, double y, double sx, double sy, double z0, double z1) { out.push_back({local_to({p.x, p.y}, yaw, x, y), 0, sx, sy, yaw, z + z0, z + z1}); };
    auto post = [&](double x, double y, double r, double z0, double z1) { out.push_back({local_to({p.x, p.y}, yaw, x, y), r, 0, 0, 0, z + z0, z + z1}); };
    switch (Part(p.kind)) {
        case Part::Hall: case Part::Palace: box(0, 0, w + 0.6, d + 0.6, -9, 1.5 * h); break;
        case Part::Townhouse: box(0, 0, w + 0.3, d + 0.3, -7, 1.4 * h); break;
        case Part::Spire: box(0, 0, w + 0.6, w + 0.6, -9, 1.3 * h); break;
        case Part::Belfry: {
            const double leg = 0.26 * w, at = w / 2 - leg / 2;
            for (int k = 0; k < 4; ++k) box((k & 1 ? 1 : -1) * at, (k & 2 ? 1 : -1) * at, leg + 0.8, leg + 0.8, -6, 0.27 * h);
            box(0, 0, w, w, 0.26 * h, 0.7 * h);
            break;
        }
        case Part::Rampart:
            box(0, 0, w, d, -1, h - 0.35);
            if (!(p.variant & 16)) box(0, d / 2 - 0.05, w, 0.5, h - 0.35, h + 1.1);
            break;
        case Part::Steps: {
            // Deux limons, découpés pour suivre la pente.
            const int n = std::max(2, int(w / 4));
            for (int s = -1; s <= 1; s += 2) for (int i = 0; i < n; ++i) box(-w / 2 + w * (i + 0.5) / n, s * (d / 2 + 0.2), w / n, 0.44, -3, h * (i + 0.5) / n + 0.9);
            break;
        }
        case Part::Parapet: box(0, 0, w, 0.5, -0.5, h); break;
        case Part::Pennant: post(0, 0, 0.2, -1, h); break;
        case Part::Junk: box(0, 0, 0.94 * w, 0.8 * d, -2, 0.09 * w); break;
        case Part::Pavilion: for (int k = 0; k < 4; ++k) post((k & 1 ? 1 : -1) * (w / 2 - 0.3), (k & 2 ? 1 : -1) * (d / 2 - 0.3), 0.2, 0, h); break;
        case Part::BrokenBridge: for (int s = -1; s <= 1; s += 2) box(-0.12 * w, s * (d / 2 - 0.12), 0.8 * w, 0.5, -1, 0.7); break;
        default: break;
    }
}
double gap_to(const Solid& b, V2 q) {
    if (b.w <= 0) return dist(b.p, q) - b.r;
    double s, c;
    sincos(b.yaw, s, c);
    const V2 v = q - b.p;
    return hypot2(dmax(0, dabs(v.x * c + v.y * s) - b.w / 2), dmax(0, dabs(v.y * c - v.x * s) - b.d / 2));
}

std::vector<Solid> World::solids() const {
    std::vector<Solid> out;
    for (auto& r : ruins) for (auto& p : r.pieces) solids_of(p, out);
    for (auto& t : towns) for (auto& p : t.pieces) solids_of(p, out);
    for (auto& a : arches) for (int s = -1; s <= 1; s += 2) {
        out.push_back({local_to(a.a, a.yaw_a, 0, s * 4.15), 1.3, 0, 0, 0, a.za - 1, a.za + 4});
        out.push_back({local_to(a.b, a.yaw_b, 0, s * 4.15), 1.3, 0, 0, 0, a.zb - 1, a.zb + 4});
    }
    for (auto& g : gates) for (int s = -1; s <= 1; s += 2) out.push_back({local_to(g.sill, g.yaw, 0, s * (g.kind == "ford" ? 5.6 : 4.0)), 0.6, 0, 0, 0, g.zs - 1, g.zs + 6});
    // Garde-corps : on ne tombe pas d'une passerelle par mégarde.
    for (auto& c : crossings) {
        const V2 a{c.a.x, c.a.y}, b{c.b.x, c.b.y};
        const double yaw = datan2(b.y - a.y, b.x - a.x), l = dist(a, b);
        for (auto& r : c.rails) {
            const double z0 = mix(c.a.z, c.b.z, r.from / l), z1 = mix(c.a.z, c.b.z, r.to / l);
            out.push_back({local_to(a, yaw, (r.from + r.to) / 2, r.side * (c.width / 2 + 0.1)), 0, r.to - r.from, 0.2, yaw, dmin(z0, z1) + 0.3, dmax(z0, z1) + 1.15});
        }
    }
    for (auto& d : doors) out.push_back({local_to(d.p, d.yaw, (kDoorIn + kDoorOut) / 2, 0), 0, kDoorOut - kDoorIn, kDoorWide, d.yaw, d.z - 1, d.z + 5});
    for (auto& p : plots) {
        const double hx = p.w / 2, hy = p.d / 2, side = (p.w - 4.4) / 2;
        const double rect[5][4] = {{0, -hy, p.w, 0.2}, {hx, 0, 0.2, p.d}, {-hx, 0, 0.2, p.d}, {hx - side / 2, hy, side, 0.2}, {-hx + side / 2, hy, side, 0.2}};
        for (auto& q : rect) out.push_back({local_to(p.p, p.yaw, q[0], q[1]), 0, q[2], q[3], p.yaw, p.z - 0.5, p.z + 1.2});
    }
    return out;
}

std::vector<Floor> World::floors() const {
    std::vector<Floor> out;
    for (auto& c : crossings) {
        const V2 a{c.a.x, c.a.y}, b{c.b.x, c.b.y};
        // Le tablier déborde de 60 cm à chaque bout, dans le prolongement de sa pente : deux travées se touchent sans marche.
        const double l = dist(a, b), rise = 0.6 * (c.b.z - c.a.z) / dmax(1, l);
        out.push_back({(a + b) * 0.5, l + 1.2, c.width, datan2(b.y - a.y, b.x - a.x), c.a.z - rise, c.b.z + rise});
    }
    auto top = [&](const Piece& p) {
        const double z = p.z, h = p.sz;
        auto flat = [&](double w, double d, double at) { out.push_back({{p.x, p.y}, w, d, p.yaw, at, at}); };
        switch (Part(p.kind)) {
            case Part::Dock: flat(p.sx, p.sy, z + 0.12); break;
            case Part::Walkway: case Part::Stair: case Part::Rampart: flat(p.sx, p.sy, z + h); break;
            case Part::Stage: flat(p.sx, p.sy, z); break;
            case Part::Pavilion: flat(p.sx + 0.5, p.sy + 0.5, z + 0.25); break;
            case Part::Belfry: flat(p.sx, p.sy, z + 0.05); break;
            case Part::Steps: { const double lap = 0.06 * h / p.sx; out.push_back({{p.x, p.y}, p.sx + 0.12, p.sy, p.yaw, z - lap, z + h + lap}); break; }  // 6 cm sous chaque palier : aucun joint ouvert
            case Part::BrokenBridge: out.push_back({local_to({p.x, p.y}, p.yaw, -0.06 * p.sx, 0), 0.92 * p.sx, p.sy - 0.6, p.yaw, z, z}); break;
            default: break;
        }
    };
    for (auto& r : ruins) for (auto& p : r.pieces) top(p);
    for (auto& t : towns) for (auto& p : t.pieces) top(p);
    return out;
}

size_t World::stumbles(std::vector<Stumble>* where) const {
    // Rangement par carreaux de 32 m : chaque pas ne regarde que le bâti voisin.
    constexpr int kTiles = 127;
    const std::vector<Solid> walls = solids();
    const std::vector<Floor> decks = floors();
    std::vector<std::vector<int>> wall_at(size_t(kTiles) * kTiles), deck_at(size_t(kTiles) * kTiles);
    auto file = [&](std::vector<std::vector<int>>& map, int id, V2 p, double r) {
        const int i0 = std::max(0, int((p.x - r + 2016) / 32)), i1 = std::min(kTiles - 1, int((p.x + r + 2016) / 32));
        const int j0 = std::max(0, int((p.y - r + 2016) / 32)), j1 = std::min(kTiles - 1, int((p.y + r + 2016) / 32));
        for (int j = j0; j <= j1; ++j) for (int i = i0; i <= i1; ++i) map[size_t(j) * kTiles + size_t(i)].push_back(id);
    };
    for (size_t i = 0; i < walls.size(); ++i) file(wall_at, int(i), walls[i].p, (walls[i].w > 0 ? 0.5 * hypot2(walls[i].w, walls[i].d) : walls[i].r) + 1);
    for (size_t i = 0; i < decks.size(); ++i) file(deck_at, int(i), decks[i].p, 0.5 * hypot2(decks[i].w, decks[i].d) + 1);
    auto tile = [&](V2 p) { return size_t(clamp(int((p.y + 2016) / 32), 0, kTiles - 1)) * kTiles + size_t(clamp(int((p.x + 2016) / 32), 0, kTiles - 1)); };

    constexpr double kBody = 0.42, kStep = 0.62, kPace = 0.5;  // rayon du corps, marche franchie, pas de mesure
    size_t bad = 0;
    // Le monument au centre d'un lieu se contourne : au bout d'un chemin, l'écart permis va jusqu'à 5 m.
    constexpr double kAside[] = {0, 0.7, -0.7, 1.4, -1.4, 2.2, -2.2, 3, -3, 4, -4, 5, -5};
    auto walk_line = [&](std::vector<V3> line, bool back) {
        if (line.size() < 2) return;
        if (back) std::reverse(line.begin(), line.end());
        const V2 head{line.front().x, line.front().y}, tail{line.back().x, line.back().y};
        double feet = line[0].z;
        bool first = true;
        for (size_t i = 0; i + 1 < line.size(); ++i) {
            const V2 a{line[i].x, line[i].y}, b{line[i + 1].x, line[i + 1].y};
            const double l = dist(a, b);
            if (l < 1e-6) continue;
            const V2 dir = unit_of(b - a), side{-dir.y, dir.x};
            const int n = std::max(1, int(std::ceil(l / kPace)));
            for (int k = 0; k < n; ++k) {
                const V2 p = a + dir * (l * k / n);
                double z = height(p.x, p.y);
                for (int id : deck_at[tile(p)]) {
                    const Floor& f = decks[size_t(id)];
                    double s, c;
                    sincos(f.yaw, s, c);
                    const V2 v = p - f.p;
                    const double u = v.x * c + v.y * s, w = v.y * c - v.x * s, top = mix(f.z0, f.z1, u / f.w + 0.5);
                    if (dabs(u) <= f.w / 2 && dabs(w) <= f.d / 2 && top > z && (first || top < feet + kStep)) z = top;
                }
                // Trop haut, trop bas ou sous l'eau ; et si le milieu est pris, un pas de côté doit suffire.
                const char* why = z < recipe.tide_low + 0.05 ? "sous l'eau" : first ? nullptr : z - feet >= kStep ? "marche trop haute" : feet - z >= 1.3 ? "chute" : nullptr;
                bool free = false;
                const double reach = dmin(dist(p, head), dist(p, tail)) < 7 ? 5.1 : 1.5;
                for (double off : kAside) {
                    if (free || dabs(off) > reach) break;
                    const V2 q = p + side * off;
                    bool hit = false;
                    for (int id : wall_at[tile(q)]) { const Solid& w = walls[size_t(id)]; hit = hit || (w.z0 < z + 1.6 && w.z1 > z + 0.5 && gap_to(w, q) < kBody); }
                    free = free || !hit;
                }
                if (!why && !free) why = "obstacle";
                if (why) { ++bad; if (where) where->push_back({{p.x, p.y, z}, why}); }
                feet = z;
                first = false;
            }
        }
    };
    // Dans les deux sens : ce qu'on descend sans peine doit aussi se remonter.
    for (bool back : {false, true}) {
        for (auto& path : paths) walk_line(path.pts, back);
        for (auto& lane : lanes) walk_line(lane, back);
    }
    for (auto& g : gates) {
        const V2 dir{dcos(g.yaw), dsin(g.yaw)};
        const V2 from = g.sill - dir * 5;
        std::vector<V3> line{{from.x, from.y, height(from.x, from.y)}};
        if (g.kind == "bridge") line.push_back({g.b.x, g.b.y, g.zb});
        else { line.clear(); for (auto& p : g.path) line.push_back({p.x, p.y, height(p.x, p.y)}); }
        walk_line(line, false);
    }
    return bad;
}

// ---------------------------------------------------------------------------------------------- portes de donjon

// La porte s'adosse à la pente, loin de la chaussée, et regarde le centre du lieu.
void World::place_doors() {
    for (auto& place : places) {
        if (place.dungeon.empty()) continue;
        Door best;
        double least = 1e18;
        for (int ring = 0; ring < 4; ++ring) for (int k = 0; k < 48; ++k) {
            Door d;
            d.yaw = k * kTau / 48;
            d.p = place.p + polar(d.yaw, dmax(0.55 * place.r, place.r - 8) * (0.25 + 0.25 * ring));
            const V2 front = local_to(d.p, d.yaw, -2, 0), stand = local_to(d.p, d.yaw, -5, 0), hill = local_to(d.p, d.yaw, 14, 0);
            d.z = height(front.x, front.y);
            double cost = 0.03 * road_d.linear(stand.x, stand.y) - 0.35 * clamp(height(hill.x, hill.y) - d.z, 0, 7);
            bool fits = true;
            for (double x : {-5.0, -2.0, kDoorIn, 3.0, kDoorOut}) for (double y : {-0.5, 0.0, 0.5}) {
                const V2 q = local_to(d.p, d.yaw, x, y * kDoorWide);
                cost += (x < 1 ? 1.0 : 0.4) * dabs(height(q.x, q.y) - d.z);
                fits = fits && river_d.linear(q.x, q.y) > 4 && rift.linear(q.x, q.y) > 28 && (x < 0 || road_d.linear(q.x, q.y) > 3.4);
            }
            if (fits && cost < least) { least = cost; best = d; }
        }
        best.id = place.dungeon;
        best.zone = recipe.zone_index(place.zone);
        for (auto& r : recipe.dungeons) if (r.id == place.dungeon) best.theme = r.theme;
        if (least < 1e17) doors.push_back(best);
    }
}

// Le village est monté autour : reste-t-il un passage du chemin jusqu'au seuil ?
void World::prove_doors() {
    for (auto& d : doors) for (auto& place : places) {
        if (place.dungeon != d.id) continue;
        std::vector<Piece> all;
        for (auto& t : towns) if (t.id == place.id) all = t.pieces;
        const V2 body = local_to(d.p, d.yaw, (kDoorIn + kDoorOut) / 2, 0), stand = local_to(d.p, d.yaw, -3, 0);
        Piece q;
        q.kind = uint8_t(Part::House); q.x = float(body.x); q.y = float(body.y); q.z = float(d.z); q.yaw = float(d.yaw); q.sx = float(kDoorOut - kDoorIn); q.sy = float(kDoorWide); q.sz = 5;
        all.push_back(q);
        V2 road = place.p;
        double near = 1e18;
        for (auto& path : paths) for (auto& p : path.pts) { const double l = dist({p.x, p.y}, stand); if (l < near) { near = l; road = {p.x, p.y}; } }
        if (near > place.r + 12) road = local_to(d.p, d.yaw, -0.6 * place.r, 0);  // lieu sauvage, sans chemin
        std::vector<V2> goals{road};
        d.open = walkable(*this, all, place.p, place.r + 14, stand, goals, 4);
    }
}

// ---------------------------------------------------------------------------------------------- ruines

void World::build_ruin(Ruin& r) {
    const uint64_t salt = key(seed, 730, int64_t(r.p.x * 8), int64_t(r.p.y * 8));
    const Zone& z = recipe.zones[size_t(r.zone)];
    // Plus la zone est dure, plus la ruine est défaite ; un lieu sûr garde ses murs.
    const double wear = 0.16 + 0.035 * dmin(6, (z.lo + z.hi) / 6.0) + 0.12 * unit(mix64(salt));
    Mason m(*this, r.pieces, r.p, r.yaw, r.z, wear, salt);
    Rng& rng = m.rng;
    double front = r.r;          // distance de l'entrée au centre
    V2 core{0, 0}, note{0, 0};   // repère local
    std::vector<V2> hidden;

    if (r.kind == "relay") {
        // Abri de route : deux rangées de piles, un toit de dalles, un banc, un feu.
        int row[2][4];
        for (int k = 0; k < 4; ++k) for (int s = 0; s < 2; ++s) row[s][k] = m.pier(-5.4 + 3.6 * k, s ? 3.4 : -3.4, 3.6, 0.62);
        for (int k = 0; k < 4; ++k) if (m.whole(row[0][k]) && m.whole(row[1][k]) && m.decay(-5.4 + 3.6 * k, 0) < 0.55)
            m.put(Part::Lintel, 0, -5.4 + 3.6 * k, 0, 3.6, kPi / 2, 7.4, 1.7, 0.34, row[0][k], row[1][k]);
        m.wall(6.6, -3.4, 6.6, 3.4, 3.2, 0.5, true);
        m.wall(-3.6, 4.4, 6.6, 4.4, 2.6, 0.5);
        m.put(Part::Bench, 0, 1.6, 3.2, 0, 0, 3, 0.6, 0.5);
        m.put(Part::Brazier, 0, 0, 0, 0, 0, 0.9, 0.9, 0.9);
        for (int k = 0; k < 4; ++k) m.slab(-5 + 3.4 * k, 0, 3.2, 6.2);
        core = {2.4, 0.4}; note = {5.4, -1.8}; hidden = {{8.4, 1.5}};
    } else if (r.kind == "court") {
        // Cour ronde : un anneau d'arches ouvert vers le chemin, un bassin au milieu.
        const int n = 11 + int(rng.below(4));
        std::vector<int> ring;
        for (int k = 0; k <= n; ++k) {
            const V2 p = polar(kPi + 0.42 + (kTau - 0.84) * k / n, 12.5);
            ring.push_back(m.pier(p.x, p.y, 4.6 + 1.1 * dsin(k * 0.9), 0.95, datan2(p.y, p.x)));
        }
        for (int k = 0; k < n; ++k) m.arch(ring[size_t(k)], ring[size_t(k) + 1], 0.8, 1.7);
        m.put(Part::Basin, 0, 0, 0, 0, 0, 5.2, 5.2, 0.7);
        for (int k = 0; k < 9; ++k) { const V2 p = polar(k * kTau / 9, 7.4); m.slab(p.x, p.y, 4.6, 3.6, datan2(p.y, p.x)); }
        m.put(Part::Altar, 0, 9.4, 0, 0, 0, 0.8, 2.2, 1.15);
        core = {5, 0}; note = {8.2, 0}; hidden = {{10.2, 5.4}, {9.8, -6}};
        front = 15;
    } else if (r.kind == "beacon") {
        // Tour de guet éventrée : on entre par la brèche, l'escalier s'enroule dehors.
        const int n = 10;
        const double tall = rng.range(9, 14);
        for (int k = 0; k < n; ++k) {
            const double a = kPi + (k + 0.5) * kTau / n;
            if (k == 0 || k == n - 1) continue;  // la porte
            const V2 p = polar(a, 4.6);
            const double d = m.decay(p.x * 2, p.y * 2);
            const double h = d > 0.7 ? rng.range(1.2, 2.6) : tall * (1 - 0.5 * sat(d));
            m.put(Part::Wall, (d > 0.55 ? 1 : 0) | (k % 3 == 1 ? 2 : 0) | int(rng.below(3)) << 2, p.x, p.y, -0.6, a + kPi / 2, 2.95, 0.7, 0.6 + h);
        }
        for (int k = 0; k < 14; ++k) { const V2 p = polar(kPi * 1.35 + k * 0.29, 6); m.put(Part::Stair, 0, p.x, p.y, k * 0.42, datan2(p.y, p.x) + kPi / 2, 1.8, 1.5, 0.42); }
        m.put(Part::Brazier, 1, 1.6, 0, 0, 0, 1.4, 1.4, 1.2);
        for (int k = 0; k < 4; ++k) { const double x = rng.range(-9, -6.5), y = rng.range(-6, 6) + (k % 2 ? 4 : -4), size = rng.range(0.9, 1.9); m.rubble(x, y, size); }
        core = {-0.6, 0}; note = {0.4, 2.6}; hidden = {{8.2, 0.6}};
        front = 8.6;
    } else if (r.kind == "shrine") {
        // Hémicycle tourné vers une vasque : on s'y arrête, on n'y habite pas.
        std::vector<int> arc;
        for (int k = 0; k < 6; ++k) { const V2 p = polar(-1.25 + 2.5 * k / 5, 6); arc.push_back(m.pier(p.x, p.y, 2.6 + 1.5 * dsin(kPi * k / 5), 0.6, datan2(p.y, p.x))); }
        for (int k = 0; k < 5; ++k) if (k != 2) m.arch(arc[size_t(k)], arc[size_t(k) + 1], 0.5, 0.9);
        m.put(Part::Basin, 1, 1.8, 0, 0, 0, 2.2, 2.2, 0.9);
        m.put(Part::Altar, 0, 4.6, 0, 0, 0, 0.7, 1.6, 1.2);
        for (int k = 0; k < 4; ++k) { const double y = rng.range(-0.3, 0.3), turn = rng.range(-0.1, 0.1); m.slab(-4.5 + 2.7 * k, y, 2.3, 2.6, turn); }
        core = {-0.6, 0}; note = {3.4, 0.9}; hidden = {{7.6, -1.6}};
        front = 8;
    } else if (r.kind == "archive") {
        // Salle des rayons : deux nefs de casiers à dalles gravées, un toit à moitié tombé.
        int row[2][6];
        for (int k = 0; k < 6; ++k) for (int s = 0; s < 2; ++s) row[s][k] = m.pier(-9 + 3.8 * k, s ? 6 : -6, 4.8, 0.8);
        for (int k = 0; k < 6; ++k) if (m.whole(row[0][k]) && m.whole(row[1][k]) && m.decay(-9 + 3.8 * k, 0) < 0.4)
            m.put(Part::Lintel, 0, -9 + 3.8 * k, 0, 4.8, kPi / 2, 12.8, 1.5, 0.42, row[0][k], row[1][k]);
        m.wall(-9, 7, 12, 7, 4.4, 0.6, true); m.wall(-9, -7, 12, -7, 4.4, 0.6, true); m.wall(12, -7, 12, 7, 5, 0.7);
        for (int k = 0; k < 4; ++k) for (int s = 0; s < 2; ++s) if (m.decay(-7 + 4.4 * k, s ? 3 : -3) < 0.6) m.put(Part::Shelf, int(rng.below(3)) << 1, -7 + 4.4 * k, s ? 3.1 : -3.1, 0, 0, 2.8, 0.7, 2.5);
        for (int k = 0; k < 5; ++k) m.slab(-8.5 + 4.3 * k, 0, 4.1, 3.4);
        m.put(Part::Altar, 0, 10.2, 0, 0, 0, 0.8, 2, 1.15);
        core = {4, 0}; note = {9, 0.4}; hidden = {{10.6, 5}, {10.4, -5.2}};
        front = 13;
    } else if (r.kind == "hall") {
        // Nef en cage thoracique : les piles se penchent, les arches se touchent au-dessus du passage.
        const int n = 7;
        int row[2][n];
        for (int k = 0; k < n; ++k) {
            const double wide = 5 + 3.4 * dsin(kPi * (k + 0.6) / n);
            for (int s = 0; s < 2; ++s) row[s][k] = m.pier(-13 + 4.4 * k, s ? wide : -wide, 6.2 + 1.8 * dsin(kPi * (k + 0.5) / n), 1.1, s ? kPi / 2 : -kPi / 2);
            m.arch(row[0][k], row[1][k], 1, 2.4 + 0.8 * dsin(kPi * (k + 0.5) / n));
        }
        for (int s = 0; s < 2; ++s) for (int k = 0; k + 1 < n; ++k) if (k != 2) {
            const Piece a = r.pieces[size_t(row[s][k])], b = r.pieces[size_t(row[s][k + 1])];
            const V2 u{a.x - m.origin.x, a.y - m.origin.y}, v{b.x - m.origin.x, b.y - m.origin.y};
            m.wall(u.x * m.c + u.y * m.s, u.y * m.c - u.x * m.s, v.x * m.c + v.y * m.s, v.y * m.c - v.x * m.s, 2.1, 0.5);
        }
        for (int k = 0; k < 7; ++k) m.slab(-13.5 + 4.2 * k, 0, 4, 4.4);
        m.put(Part::Altar, 0, 14.4, 0, 0, 0, 1, 3, 1.3);
        m.put(Part::Brazier, 0, 10.4, 3, 0, 0, 1, 1, 1); m.put(Part::Brazier, 0, 10.4, -3, 0, 0, 1, 1, 1);
        core = {6, 0}; note = {12.8, 0}; hidden = {{17, 4}, {-6, 9.6}, {17, -4}};
        front = 18;
    } else if (r.kind == "forge") {
        // Forge : un grand four, ses canaux, une halle ouverte sur le chemin.
        m.put(Part::Kiln, 0, 6.5, 0, -0.3, 0, 5.4, 5, 5.6);
        const int p0 = m.pier(-4, -5, 4.2, 0.8), p1 = m.pier(-4, 5, 4.2, 0.8), p2 = m.pier(2, -5.4, 4.2, 0.8), p3 = m.pier(2, 5.4, 4.2, 0.8);
        if (m.whole(p0) && m.whole(p1)) m.put(Part::Lintel, 0, -4, 0, 4.2, kPi / 2, 10.8, 1.4, 0.4, p0, p1);
        if (m.whole(p2) && m.whole(p3)) m.put(Part::Lintel, 0, 2, 0, 4.2, kPi / 2, 11.6, 1.4, 0.4, p2, p3);
        m.wall(-7, 7.4, 9, 7.4, 3, 0.6); m.wall(-7, -7.4, 9, -7.4, 3, 0.6);
        m.put(Part::Basin, 0, -1.5, 5.2, 0, 0, 1.8, 1.8, 0.8);
        for (int k = 0; k < 4; ++k) m.crate(-5, -5.9 + 0.4 * k, 0.8, 0.7);
        for (int k = 0; k < 3; ++k) m.slab(-6 + 4 * k, 0, 3.8, 5);
        core = {1.4, 0}; note = {2.6, 2.4}; hidden = {{10.6, 3.6}, {5, -5.8}};
        front = 11;
    } else if (r.kind == "aqueduct") {
        // Conduite sur piles : elle suit le terrain, et l'eau manque là où une pile est tombée.
        const int n = 9;
        double top = -1e9;
        for (int k = 0; k < n; ++k) { const V2 p = m.at(1.5, -26 + 6.5 * k); top = dmax(top, height(p.x, p.y) - r.z + 5.2); }
        std::vector<int> row;
        for (int k = 0; k < n; ++k) {
            const double y = -26 + 6.5 * k;
            const V2 p = m.at(1.5, y);
            const double g = height(p.x, p.y) - r.z, d = m.decay(1.5, y);
            const bool down = d > 0.5 || river_d.linear(p.x, p.y) < 2.5;
            row.push_back(m.put(Part::Pier, down ? 1 : 0, 1.5, y, g - 0.6, 0, 1.5, 1.5, down ? 0.6 + 1.6 * rng.u() : top - g + 0.6));
            if (down) m.rubble(3.4, y, rng.range(1, 2.2));
        }
        for (int k = 0; k + 1 < n; ++k) if (m.whole(row[size_t(k)]) && m.whole(row[size_t(k) + 1])) m.put(Part::Channel, 0, 1.5, -26 + 6.5 * k + 3.25, top, kPi / 2, 6.9, 1.7, 1.1, row[size_t(k)], row[size_t(k) + 1]);
        core = {4.5, 0}; note = {-1.4, 3.2}; hidden = {{5, -9.7}, {4.8, 13}};
        front = 9;
    } else if (r.kind == "bastion") {
        // Bastion : enceinte à cinq pans, tours d'angle, une seule porte.
        V2 corner[5];
        for (int k = 0; k < 5; ++k) corner[k] = polar(kPi + (k + 0.5) * kTau / 5, 19);
        for (int k = 0; k < 5; ++k) {
            const V2 a = corner[k], b = corner[(k + 1) % 5];
            m.pier(a.x, a.y, 7.4, 2.7, datan2(a.y, a.x));
            if (k == 4) {
                const V2 mid = (a + b) * 0.5, half = unit_of(b - a) * 2.6;
                m.wall(a.x, a.y, mid.x - half.x, mid.y - half.y, 4.8, 1.1); m.wall(mid.x + half.x, mid.y + half.y, b.x, b.y, 4.8, 1.1);
                const int u = m.pier(mid.x - half.x, mid.y - half.y, 5.4, 1.2), v = m.pier(mid.x + half.x, mid.y + half.y, 5.4, 1.2);
                m.arch(u, v, 1.1, 1.5);
            } else {
                m.wall(a.x, a.y, b.x, b.y, 4.8, 1.1);
            }
        }
        m.wall(3, -5, 3, 5, 3.4, 0.7, true); m.wall(3, 5, 11, 5, 3.4, 0.7); m.wall(3, -5, 11, -5, 3.4, 0.7);
        m.put(Part::Brazier, 1, -4, 0, 0, 0, 1.6, 1.6, 1.1);
        m.put(Part::Altar, 0, 12.4, 0, 0, 0, 1, 2.6, 1.3);
        for (int k = 0; k < 6; ++k) { const double y = (k < 3 ? 9 : -9) + rng.range(-1.6, 1.6); m.crate(-6, y, 0.9, 0.8); }
        for (int k = 0; k < 4; ++k) m.slab(-14 + 4 * k, 0, 3.8, 4);
        core = {-1, 0}; note = {11.2, 0}; hidden = {{7, 2}, {8, -11.5}, {0, 13}};
        front = 22;
    } else {
        // Coupole de Halmyre : des côtes de cuivre, une porte, l'eau jusqu'aux genoux à marée haute.
        const int n = 12;
        for (int k = 0; k < n; ++k) {
            const double a = kPi + (k + 0.5) * kTau / n;
            if (k == 0 || k == n - 1) continue;
            const V2 p = polar(a, 11);
            m.put(Part::Rib, m.decay(p.x, p.y) > 0.5 ? 1 : 0, p.x, p.y, -0.6, a, 11, 0.8, 9.5);
            if (m.decay(p.x * 0.7, p.y * 0.7) < 0.42) m.wall(p.x * 0.99 - 2.6 * dcos(a + kPi / 2), p.y * 0.99 - 2.6 * dsin(a + kPi / 2), p.x * 0.99 + 2.6 * dcos(a + kPi / 2), p.y * 0.99 + 2.6 * dsin(a + kPi / 2), 3, 0.5, true);
        }
        m.put(Part::Basin, 1, 2.5, 0, 0, 0, 3.6, 3.6, 0.8);
        m.put(Part::Altar, 0, 7.4, 0, 0, 0, 0.9, 2.2, 1.2);
        for (int k = 0; k < 7; ++k) { const V2 p = polar(k * kTau / 7, 6); m.slab(p.x, p.y, 4.2, 3.4, datan2(p.y, p.x)); }
        core = {-1.6, 0}; note = {6.2, 0.6}; hidden = {{8.2, 4}, {8, -4.4}};
        front = 14;
    }

    const bool flat = r.kind != "aqueduct";
    auto local = [&](V2 p, double lift) { const V2 q = m.at(p.x, p.y); return V3{q.x, q.y, (flat ? r.z : height(q.x, q.y)) + lift}; };
    r.entrance = local({-front, 0}, 0);
    r.core = local(core, 0);
    r.inscription = local(note, 0);
    for (auto& h : hidden) r.caches.push_back(local(h, 0));
    std::vector<V2> goals{{r.core.x, r.core.y}, {r.inscription.x, r.inscription.y}};
    for (auto& q : r.caches) goals.push_back({q.x, q.y});
    // On dégage ce qui bouche un but, dans l'ordre : gravats, caisses et rayons, pans déjà brisés, puis murs. Jamais un appui.
    V2 door{r.entrance.x, r.entrance.y};
    for (int round = 0; round < 5; ++round) {
        r.open = walkable(*this, r.pieces, r.p, front + 8, door, goals, round == 4 ? 7 : 0);
        // Dernier recours : entrer par un autre côté.
        for (int side = 1; side < 12 && round == 4 && !r.open; ++side) {
            const V2 p = m.at(-front * dcos(side * kTau / 12), -front * dsin(side * kTau / 12));
            r.open = walkable(*this, r.pieces, r.p, front + 8, p, goals, 16);
            if (r.open) { door = p; r.entrance = {p.x, p.y, flat ? r.z : height(p.x, p.y)}; }
        }
        if (r.open || round == 4) break;
        std::vector<uint8_t> drop(r.pieces.size(), 0);
        for (size_t i = 0; i < r.pieces.size(); ++i) {
            const Piece& p = r.pieces[i];
            const Part k = Part(p.kind);
            const bool soft = k == Part::Rubble || (round > 0 && (k == Part::Crate || k == Part::Shelf)) || (round > 1 && k == Part::Wall && (p.variant & 1)) || (round > 2 && k == Part::Wall);
            Solid b;
            if (!soft || !solid_of(p, b)) continue;
            for (auto& g : goals) for (double t = 0; t <= 1; t += 0.04) if (gap_to(b, door + (g - door) * t) < kBody + 0.35) drop[i] = 1;
            if (gap_to(b, door) < 1.6) drop[i] = 1;
        }
        std::vector<int16_t> moved(r.pieces.size(), -1);
        std::vector<Piece> keep;
        for (size_t i = 0; i < r.pieces.size(); ++i) if (!drop[i]) { moved[i] = int16_t(keep.size()); keep.push_back(r.pieces[i]); }
        for (auto& p : keep) { if (p.lean_a >= 0) p.lean_a = moved[size_t(p.lean_a)]; if (p.lean_b >= 0) p.lean_b = moved[size_t(p.lean_b)]; }
        r.pieces.swap(keep);
    }
    auto settle = [&](V3& q, V2 g) { q = {g.x, g.y, flat ? r.z : height(g.x, g.y)}; };
    settle(r.core, goals[0]);
    settle(r.inscription, goals[1]);
    for (size_t i = 0; i < r.caches.size(); ++i) settle(r.caches[i], goals[i + 2]);
    for (auto& q : r.caches) {
        Piece p;
        p.kind = uint8_t(Part::Cache); p.x = float(q.x); p.y = float(q.y); p.z = float(q.z); p.sx = 0.8f; p.sy = 0.6f; p.sz = 0.6f; p.yaw = float(rng.u() * kTau);
        r.pieces.push_back(p);
    }
}

// ---------------------------------------------------------------------------------------------- villages et camps

void World::build_town(const Place& place, const std::string& face) {
    const int zi = recipe.zone_index(place.zone);
    const Zone& z = recipe.zones[size_t(zi)];
    Town t;
    t.id = place.id; t.variant = face; t.zone = zi; t.p = place.p; t.r = place.r;
    const uint64_t salt = key(seed, 740, int64_t(place.p.x * 8), int64_t(place.p.y * 8));
    Mason m(*this, t.pieces, place.p, 0, place.z, 0, salt);
    Rng& rng = m.rng;
    const bool drowned = face == "drowned", decks = face == "two_decks", terraces = face == "terraces";
    struct Disc { V2 p; double r; };
    std::vector<Disc> used;
    auto clear = [&](V2 p, double r, double road) {
        if (road_d.linear(p.x, p.y) < road || river_d.linear(p.x, p.y) < r + 3 || rift.linear(p.x, p.y) < r + 26) return false;
        for (auto& u : used) if (dist(u.p, p) < u.r + r) return false;
        for (auto& a : arches) if (dist(a.a, p) < r + 9 || dist(a.b, p) < r + 9) return false;
        for (auto& q : plots) if (dist(q.p, p) < r + 0.5 * hypot2(q.w, q.d)) return false;
        for (auto& q : places) if (q.id != place.id && dist(q.p, p) < q.r + r) return false;
        for (auto& q : ruins) if (dist(q.p, p) < q.r + r) return false;
        for (auto& d : doors) if (dist(local_to(d.p, d.yaw, 3, 0), p) < 5.4 + r || dist(local_to(d.p, d.yaw, -4, 0), p) < 3.6 + r) return false;
        return true;
    };
    auto house = [&](V2 p, double facing, double w, double d, int floors) {
        double lo = 1e9, hi = -1e9;
        double s, c;
        sincos(facing, s, c);
        for (double u : {-0.5, 0.5}) for (double v : {-0.5, 0.5}) {
            const double h = height(p.x + u * w * c - v * d * s, p.y + u * w * s + v * d * c);
            lo = dmin(lo, h); hi = dmax(hi, h);
        }
        if (hi - lo > 2.6 || lo < (drowned ? recipe.tide_low - 1 : recipe.tide_high + 0.3)) return false;
        Piece q;
        q.kind = uint8_t(Part::House); q.variant = uint8_t(rng.below(8) << 1 | (drowned ? 1 : 0));
        q.x = float(p.x); q.y = float(p.y); q.z = float(hi + 0.15); q.yaw = float(facing); q.sx = float(w); q.sy = float(d); q.sz = float(3.1 * floors);
        t.pieces.push_back(q);
        used.push_back({p, 0.5 * hypot2(w, d) * 0.92});
        return true;
    };
    auto prop = [&](Part k, V2 p, double yaw, double sx, double sy, double sz, double lift = 0, int variant = 0) {
        Piece q;
        q.kind = uint8_t(k); q.variant = uint8_t(variant); q.x = float(p.x); q.y = float(p.y); q.z = float(height(p.x, p.y) + lift); q.yaw = float(yaw); q.sx = float(sx); q.sy = float(sy); q.sz = float(sz);
        t.pieces.push_back(q);
    };
    const bool town = place.kind == "town" || place.id == "sluice_square";
    if (place.kind == "camp") {
        const int tents = 2 + int(rng.below(3));
        prop(Part::Brazier, place.p, 0, 1.1, 1.1, 0.8);
        used.push_back({place.p, 1.6});
        const double turn = rng.u() * kTau;
        for (int k = 0; k < tents * 3 && k < 9; ++k) {
            const V2 p = place.p + polar(turn + k * 2.1, 5.4 + rng.u() * dmax(0, place.r - 10));
            if (!clear(p, 2.4, 4.5)) continue;
            prop(Part::Tent, p, datan2(place.p.y - p.y, place.p.x - p.x), 3.8, 3.2, 2.5, 0, int(rng.below(3)) << 1);
            used.push_back({p, 2.4});
        }
        for (int k = 0; k < 5; ++k) {
            const double a = rng.u() * kTau, away = 3.4 + rng.u() * 4, yaw = rng.u() * kTau;
            const int shape = int(rng.below(3)) << 1;
            const V2 p = place.p + polar(a, away);
            if (clear(p, 0.7, 3.5)) { prop(Part::Crate, p, yaw, 0.8, 0.8, 0.7, 0, shape); used.push_back({p, 0.7}); }
        }
        for (int k = 0; k < 8; ++k) { const V2 p = place.p + polar(k * kTau / 8 + 0.3, place.r * 0.8); if (clear(p, 0.4, 2.6)) { prop(Part::Sign, p, 0, 0.3, 0.3, 2.2); break; } }
        towns.push_back(t);
        return;
    }
    if (!town) return;

    const double r = place.r;
    // Le cœur du lieu : puits, ancre ou mâts.
    if (face == "anchor") { m.put(Part::Anchor, 0, 0, 0, -1.2, 0.5, 3.4, 7.5, 9.5); used.push_back({place.p, 6}); }
    else if (place.id == "mast_arch") {
        for (int k = 0; k < 5; ++k) { const V2 p = place.p + polar(k * kTau / 5 + 0.4, 9); if (road_d.linear(p.x, p.y) > 2.8) { prop(Part::Mast, p, k * kTau / 5, 0.9, 0.9, 17 + 3 * rng.u(), -0.5); used.push_back({p, 1.2}); } }
    } else if (!drowned) { prop(Part::Well, place.p, 0, 2.6, 2.6, 1.1); used.push_back({place.p, 2.4}); }

    // Deux couronnes de maisons autour de la place, puis des maisons le long des chemins.
    for (int ring = 0; ring < 2; ++ring) {
        const double at = ring ? r + 12 : r * 0.8;
        const int n = int(kTau * at / 12.5);
        const double turn = rng.u() * kTau;
        for (int k = 0; k < n; ++k) {
            const double w = rng.range(7, 10.5), d = rng.range(6, 8.5);
            const V2 p = place.p + polar(turn + k * kTau / n, at + rng.range(-1.5, 1.5));
            if (zone.nearest(p) != zi || !clear(p, 0.46 * hypot2(w, d), 3.4 + 0.5 * hypot2(w, d))) continue;
            house(p, datan2(place.p.y - p.y, place.p.x - p.x) - kPi / 2, w, d, ring ? 1 + int(rng.below(2)) : 1 + int(rng.below(3)));
        }
    }
    for (auto& path : paths) {
        const bool out = path.from == place.id;
        if (!out && path.to != place.id) continue;
        double along = 0;
        for (size_t i = 3; i + 3 < path.pts.size() && along < r + 150; i += 3) {
            const size_t q = out ? i : path.pts.size() - 1 - i;
            const V2 a{path.pts[q].x, path.pts[q].y}, b{path.pts[out ? q + 2 : q - 2].x, path.pts[out ? q + 2 : q - 2].y};
            along += 12;
            if (along < r) continue;
            const V2 dir = unit_of(b - a), side{-dir.y, dir.x};
            for (int s = -1; s <= 1; s += 2) {
                const double w = rng.range(7, 10), d = rng.range(6, 8);
                const V2 p = a + side * (s * (0.5 * d + 4.6 + 2 * rng.u()));
                if (rng.chance(0.3) || zone.nearest(p) == kNoZone || recipe.zones[zone.nearest(p)].risk != z.risk || !clear(p, 0.46 * hypot2(w, d), 0.5 * d + 2.6)) continue;
                house(p, datan2(a.y - p.y, a.x - p.x) - kPi / 2, w, d, 1 + int(rng.below(2)));
            }
        }
    }
    if (terraces) for (int k = 0; k < 60; ++k) {
        // Le quartier monte vers les hauteurs : maisons étagées, reliées par des escaliers.
        const double a = -kPi * 0.5 - 0.6 + 1.2 * rng.u(), away = r + 8 + 80 * rng.u();
        const V2 p = place.p + polar(a, away);
        const double w = rng.range(6.5, 9), d = rng.range(6, 7.5);
        if (!clear(p, 0.48 * hypot2(w, d), 0.5 * d + 3)) continue;
        if (house(p, kPi, w, d, 1 + int(rng.below(3)))) prop(Part::Stair, p + V2{0, 0.5 * d + 1.5}, kPi / 2, 3, 2, 1.2);
    }
    if (decks) for (int k = 0; k < 16; ++k) {
        // Le second étage du port : une promenade de planches au-dessus de la place.
        const V2 p = place.p + polar((k + 0.5) * kTau / 16, r * 0.5);
        bool shut = false;
        for (auto& d : doors) shut = shut || dist(local_to(d.p, d.yaw, 3, 0), p) < 9;
        if (!shut) prop(Part::Walkway, p, (k + 0.5) * kTau / 16 + kPi / 2, r * 0.5 * kTau / 16 + 0.8, 3, 0.25, 4.2);
    }
    // Étals, bancs, lampes, caisses : la place vit.
    if (!drowned) {
        const int stalls = int(r / 7);
        for (int k = 0; k < stalls * 2; ++k) {
            const V2 p = place.p + polar(k * kTau / (stalls * 2) + 0.2, r * rng.range(0.3, 0.46));
            if (!clear(p, 1.9, 4)) continue;
            prop(Part::Stall, p, datan2(place.p.y - p.y, place.p.x - p.x) - kPi / 2, 3, 2, 2.6, 0, int(rng.below(4)) << 1);
            used.push_back({p, 1.9});
        }
        for (int k = 0; k < 10; ++k) { const V2 p = place.p + polar(k * kTau / 10 + 0.1, r * 0.58); if (clear(p, 0.5, 3)) { prop(Part::Lamp, p, 0, 0.3, 0.3, 3.4); used.push_back({p, 0.5}); } }
        for (int k = 0; k < 8; ++k) {
            const double a = rng.u() * kTau, away = r * rng.range(0.2, 0.6), yaw = rng.u() * kTau;
            const V2 p = place.p + polar(a, away);
            if (clear(p, 1, 3)) { prop(k & 1 ? Part::Bench : Part::Crate, p, yaw, k & 1 ? 2 : 0.9, k & 1 ? 0.6 : 0.9, k & 1 ? 0.5 : 0.8); used.push_back({p, 1}); }
        }
    }
    // Pontons et barques là où la mer est proche.
    std::vector<V2> docks;
    if (z.tidal) {
        std::vector<uint32_t> shore;
        for (int j = coast.snap(place.p.y - 210); j <= coast.snap(place.p.y + 210); ++j) for (int i = coast.snap(place.p.x - 210); i <= coast.snap(place.p.x + 210); ++i)
            if (dabs(double(ground.at(i, j)) - recipe.tide_high) < 0.5) shore.push_back(uint32_t(j * kN + i));
        rng.shuffle(shore);
        for (uint32_t k : shore) {
            if (docks.size() >= 5) break;
            const V2 p = coast.node(size_t(k));
            const V2 g{ground.linear(p.x - 9, p.y) - ground.linear(p.x + 9, p.y), ground.linear(p.x, p.y - 9) - ground.linear(p.x, p.y + 9)};
            if (len(g) < 0.8) continue;
            const V2 sea = unit_of(g);
            const V2 tip = p + sea * 26;
            bool close = ground.linear(tip.x, tip.y) > recipe.tide_low + 0.2 || dist(p, place.p) > 200;
            for (auto& o : docks) close = close || dist(o, p) < 34;
            if (close) continue;
            docks.push_back(p);
            Piece q;
            q.kind = uint8_t(Part::Dock); q.x = float(p.x + sea.x * 12); q.y = float(p.y + sea.y * 12); q.z = float(recipe.tide_high + 0.7); q.yaw = float(datan2(sea.y, sea.x)); q.sx = 30; q.sy = 3.2f; q.sz = 0.3f;
            t.pieces.push_back(q);
            for (int s = -1; s <= 1; s += 2) if (rng.chance(0.8)) {
                const V2 at = p + sea * rng.range(13, 21) + V2{-sea.y, sea.x} * (s * 4.1);
                q.kind = uint8_t(Part::Boat); q.variant = uint8_t(rng.below(3) << 1); q.x = float(at.x); q.y = float(at.y); q.z = float(recipe.tide_high); q.sx = float(rng.range(6, 9)); q.sy = 2.6f; q.sz = 1.2f;
                t.pieces.push_back(q);
            }
        }
    }
    towns.push_back(t);
}

// Les grandes routes sont sûres, et cela se voit : une lampe d'ambre tous les quarante mètres.
void World::build_lamps() {
    Town t;
    t.id = "road_lamps"; t.zone = std::max(0, recipe.zone_index("amber_paths"));
    std::vector<V2> done;
    for (auto& path : paths) {
        if (!path.main) continue;
        int side = 1;
        for (size_t i = 5; i + 5 < path.pts.size(); i += 10) {
            const V2 a{path.pts[i].x, path.pts[i].y}, b{path.pts[i + 1].x, path.pts[i + 1].y};
            const V2 dir = unit_of(b - a), p = a + V2{-dir.y, dir.x} * (side * (0.5 * path.width + 0.9));
            side = -side;
            bool close = false;
            for (auto& o : done) close = close || dist(o, p) < 26;
            for (auto& q : places) close = close || dist(q.p, p) < q.r;
            if (close || river_d.linear(p.x, p.y) < 5) continue;
            done.push_back(p);
            Piece q;
            q.kind = uint8_t(Part::Lamp); q.variant = 2; q.x = float(p.x); q.y = float(p.y); q.z = float(height(p.x, p.y)); q.sx = q.sy = 0.3f; q.sz = 3.2f; q.yaw = float(datan2(-dir.x * side, dir.y * side));
            t.pieces.push_back(q);
        }
    }
    towns.push_back(t);
}

void World::stage_builds() {
    // L'arche d'avertissement : juste avant le tablier d'un pont, ou au point le plus étroit d'un gué.
    for (auto& g : gates) {
        V2 dir = unit_of(g.b - g.a);
        if (g.kind == "ford") for (size_t i = 1; i + 1 < g.path.size(); ++i) if (dist(g.path[i], g.neck) < 0.1) dir = unit_of(g.path[i + 1] - g.path[i - 1]);
        g.sill = g.kind == "ford" ? g.neck : g.a - dir * 1.6;
        g.yaw = datan2(dir.y, dir.x);
        g.zs = height(g.sill.x, g.sill.y);
    }
    for (auto& r : ruins) build_ruin(r);
    place_doors();
    for (auto& p : places) {
        std::string face;
        for (size_t i = 0; i < recipe.town_variants.size(); ++i) if (recipe.town_variants[i].place == p.id) face = recipe.town_variants[i].ids[size_t(variant[i])];
        build_town(p, face);
    }
    build_quarters();
    prove_doors();
    build_lamps();
}

}  // namespace aelyra::world
