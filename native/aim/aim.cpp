#include "aim/aim.h"

#include <algorithm>
#include <cmath>

namespace aelyra {
namespace aim {
namespace {

constexpr double kChest = 1;                // hauteur visée sur un corps
constexpr double kWall = .5;                // normale plus couchée que cela : un mur, pas un sol
constexpr double kOff = .3;                 // un sort lancé contre un mur tombe à son pied
constexpr size_t kAsked = 6;                // rayons de vue au plus par choix

double dot(const Point& a, const Point& b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
Point along(const Point& a, const Point& way, double t) { return {a.x + way.x * t, a.y + way.y * t, a.z + way.z * t}; }
Point less(const Point& a, const Point& b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
double flat(const Point& a, const Point& b) { return std::hypot(a.x - b.x, a.y - b.y); }

Point level(double x, double y, const Point& other = {1, 0, 0}) {
    const double n = std::hypot(x, y);
    return n > 1e-6 ? Point{x / n, y / n, 0} : other;
}

double gap(const Sight& s, const Mark& m) { return std::max(0., flat(s.feet, m.feet) - m.radius); }
double face(const Sight& s, const Mark& m) { return dot(level(m.feet.x - s.feet.x, m.feet.y - s.feet.y, ahead(s)), ahead(s)); }

struct Row { double weight; const Mark* mark; };
// À distance égale, ce que l'on regarde ; à portée, toujours avant ce qui ne l'est pas.
std::vector<Row> rows(const Sight& s, const std::vector<Mark>& marks, double within, const Feel& f) {
    std::vector<Row> out;
    for (auto& m : marks) {
        const double d = gap(s, m), c = face(s, m);
        if (m.down || d > f.sight || (c < f.front && d > .5)) continue;  // au contact, la caméra peut regarder par-dessus
        out.push_back({(d + .5) * (2 - c) + (d > within ? 1e3 : 0), &m});
    }
    std::sort(out.begin(), out.end(), [](const Row& a, const Row& b) { return a.weight != b.weight ? a.weight < b.weight : a.mark->key < b.mark->key; });
    return out;
}

const Mark* find(const std::vector<Mark>& marks, uint32_t key) {
    for (auto& m : marks) if (key && m.key == key) return &m;
    return nullptr;
}

}  // namespace

Need need(const Ability& ab) {
    switch (ab.shape) {
        case Shape::Target: return Need::Foe;
        case Shape::Ally: return Need::Friend;
        case Shape::Circle: return Need::Ground;
        case Shape::Cone: case Shape::Line: case Shape::Around: return Need::Front;
        default: break;
    }
    bool more = false;
    double dash = 0;
    for (auto& e : ab.effects) {
        if (e.type == Fx::Dash) dash = e.distance;
        else more = true;
        if (e.type == Fx::Status && e.status == St::Guard) return Need::Turn;
    }
    if (dash < 0) return Need::Turn;
    // Un élan seul sert à approcher. S'il laisse un piège ou protège, c'est pour s'éloigner.
    return dash > 0 ? (more ? Need::Flee : Need::Ahead) : Need::Nothing;
}

double reach(const Ability& ab) { return ab.shape == Shape::Around || ab.shape == Shape::AlliesAround ? ab.radius : ab.range; }

Choice foe(const Sight& s, const std::vector<Mark>& marks, double within, uint32_t held, bool locked, const Seen& seen, const Feel& f) {
    const Mark* mine = find(marks, held);
    if (mine && (mine->down || !holds(s, *mine, f))) mine = nullptr;
    if (mine && gap(s, *mine) <= within && seen(*mine)) return {mine->key, true};
    const Mark* far = nullptr;
    size_t asked = 0;
    for (auto& r : rows(s, marks, within, f)) {
        if (++asked > kAsked) break;
        if (!seen(*r.mark)) continue;
        if (gap(s, *r.mark) <= within) return {r.mark->key, true};
        if (!far) far = r.mark;
    }
    // Personne à portée : la cible choisie, ou celle que l'on regarde.
    if (mine && (locked || !far || face(s, *mine) >= f.front)) return {mine->key, false};
    return {far ? far->key : 0, false};
}

std::vector<uint32_t> order(const Sight& s, const std::vector<Mark>& marks, const Seen& seen, const Feel& f) {
    std::vector<uint32_t> out, hidden;
    size_t asked = 0;
    for (auto& r : rows(s, marks, f.sight, f)) (++asked > kAsked * 2 || seen(*r.mark) ? out : hidden).push_back(r.mark->key);
    out.insert(out.end(), hidden.begin(), hidden.end());
    return out;
}

bool holds(const Sight& s, const Mark& m, const Feel& f) { return gap(s, m) <= f.lose; }

uint32_t ally(const Sight& s, const std::vector<Mark>& marks, double range, bool revives, const Seen& seen) {
    const Mark *best = nullptr, *hidden = nullptr;
    double high = 0;
    if (revives) {
        for (auto& m : marks) {
            const double score = 2 + face(s, m) - .05 * gap(s, m);
            if (!m.down || gap(s, m) > range || score <= high) continue;
            if (!seen(m)) { hidden = &m; continue; }
            high = score;
            best = &m;
        }
        // Derrière un mur, le serveur refusera sans rien coûter : mieux vaut cela que la recharge perdue sur soi.
        if (best || hidden) return best ? best->key : hidden->key;
    }
    high = .9;  // à moins de 25 degrés du regard
    for (auto& m : marks) {
        const double score = face(s, m);
        if (m.down || gap(s, m) > range || score <= high || !seen(m)) continue;
        high = score;
        best = &m;
    }
    return best ? best->key : 0;
}

Point ahead(const Sight& s) { return level(s.look.x, s.look.y, level(s.feet.x - s.eyes.x, s.feet.y - s.eyes.y)); }

Point away(const Sight& s, const std::vector<Mark>& foes, const Feel& f) {
    Point sum;
    const Mark* near = nullptr;
    for (auto& m : foes) {
        const double d = gap(s, m);
        if (m.down || d > f.threat) continue;
        const Point out = level(s.feet.x - m.feet.x, s.feet.y - m.feet.y, {});
        sum.x += out.x / (d + 1);
        sum.y += out.y / (d + 1);
        if (!near || d < gap(s, *near)) near = &m;
    }
    if (!near) return ahead(s);
    if (std::hypot(sum.x, sum.y) > .05) return level(sum.x, sum.y);
    return level(s.feet.x - near->feet.x, s.feet.y - near->feet.y, ahead(s));  // cerné : au moins s'écarter du plus proche
}

Point facing(const Sight& s, const std::vector<Mark>& foes, uint32_t held, const Feel& f) {
    const Mark* goal = find(foes, held);
    if (goal && (goal->down || gap(s, *goal) > f.threat)) goal = nullptr;
    if (!goal) for (auto& r : rows(s, foes, f.threat, f)) { if (gap(s, *r.mark) <= f.threat) goal = r.mark; break; }
    return goal ? level(goal->feet.x - s.feet.x, goal->feet.y - s.feet.y, ahead(s)) : ahead(s);
}

Point start(const Sight& s) {
    const Point way = ahead(s);
    const double slope = s.look.x * way.x + s.look.y * way.y, back = (s.feet.x - s.eyes.x) * way.x + (s.feet.y - s.eyes.y) * way.y;
    return slope > 1e-3 && back > 0 ? along(s.eyes, s.look, back / slope) : s.eyes;
}

Landing ground(const Sight& s, const Point* hit, const Point& normal, double range, double rise) {
    if (hit && flat(s.feet, *hit) <= range) {
        if (normal.z >= kWall) return {*hit, false};
        const Point off = level(normal.x, normal.y, {});
        return {{hit->x + off.x * kOff, hit->y + off.y * kOff, hit->z}, true};
    }
    // Le regard va plus loin que la portée : le point de ce regard au-dessus du cercle de portée.
    const double dx = s.eyes.x - s.feet.x, dy = s.eyes.y - s.feet.y, a = s.look.x * s.look.x + s.look.y * s.look.y, b = dx * s.look.x + dy * s.look.y;
    const double root = b * b - a * (dx * dx + dy * dy - range * range);
    Point at;
    if (a > 1e-6 && root >= 0) at = along(s.eyes, s.look, (-b + std::sqrt(root)) / a);
    else at = along(s.feet, ahead(s), range);
    const double most = rise + .5 * range;
    at.z = std::max(s.feet.z - most, std::min(s.feet.z + most, at.z));
    return {at, true};
}

bool onto(const Sight& s, const Point& end, const Mark& m, const Feel& f) {
    const Point from = start(s), ray = less(end, from), chest{m.feet.x, m.feet.y, m.feet.z + kChest}, to = less(chest, from);
    const double length = dot(ray, ray), t = length > 1e-9 ? std::max(0., std::min(1., dot(to, ray) / length)) : 0;
    const Point miss = less(along(from, ray, t), chest);
    return std::sqrt(dot(miss, miss)) <= m.radius + std::max(f.snap, std::tan(f.snap_deg * 3.14159265358979 / 180) * std::sqrt(dot(to, to)));
}

}  // namespace aim
}  // namespace aelyra
