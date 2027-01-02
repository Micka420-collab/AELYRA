// Construction du monde : relief, zones, gouffres et seuils, eau, chemins, sol fini.
#include "world.h"

#include <algorithm>
#include <queue>

namespace aelyra::world {
namespace {

constexpr double kFar = 1e6;

constexpr double kMainGrade = 0.58;   // pente maximale d'une grande route
constexpr double kTrailGrade = 0.85;  // un sentier peut grimper en escalier, mais il le paie cher

const char* const kStages[] = {"Carapace", "Érosion large", "Érosion fine", "Zones", "Gouffres et seuils", "Lieux",
                               "Rivières et lacs", "Chemins", "Sol", "Portails et terrains", "Ruines et villages", "Donjons",
                               "Faune et monstres", "Trouvailles", "Lieux-dits", "Meutes de nuit", "Preuves"};

// Écrit dans `d` la distance à une ligne, et appelle `keep` quand un nœud se rapproche.
template <class F>
void stamp_segment(Grid<float>& d, V2 a, V2 b, double radius, F keep) {
    const int i0 = d.snap(dmin(a.x, b.x) - radius), i1 = d.snap(dmax(a.x, b.x) + radius);
    const int j0 = d.snap(dmin(a.y, b.y) - radius), j1 = d.snap(dmax(a.y, b.y) + radius);
    for (int j = j0; j <= j1; ++j) for (int i = i0; i <= i1; ++i) {
        double t;
        const double q = seg_dist(d.node(i, j), a, b, &t);
        float& cur = d.at(i, j);
        if (q <= radius && q < cur) { cur = float(q); keep(size_t(j) * size_t(d.n) + size_t(i), t); }
    }
}

std::vector<V2> chaikin(std::vector<V2> p, int rounds) {
    for (int r = 0; r < rounds && p.size() > 2; ++r) {
        std::vector<V2> q;
        q.reserve(p.size() * 2);
        q.push_back(p.front());
        for (size_t i = 0; i + 1 < p.size(); ++i) {
            if (i > 0) q.push_back(p[i] * 0.75 + p[i + 1] * 0.25);
            if (i + 2 < p.size()) q.push_back(p[i] * 0.25 + p[i + 1] * 0.75);
        }
        q.push_back(p.back());
        p.swap(q);
    }
    return p;
}

std::vector<V2> resample(const std::vector<V2>& p, double step) {
    std::vector<V2> out;
    if (p.empty()) return out;
    out.push_back(p[0]);
    double carry = 0;
    for (size_t i = 0; i + 1 < p.size(); ++i) {
        const double l = dist(p[i], p[i + 1]);
        double t = step - carry;
        for (; t < l; t += step) out.push_back(p[i] + (p[i + 1] - p[i]) * (t / l));
        carry = l - (t - step);
    }
    if (dist(out.back(), p.back()) > step * 0.4) out.push_back(p.back()); else out.back() = p.back();
    return out;
}

}  // namespace

int World::stage_count() const { return int(sizeof kStages / sizeof kStages[0]); }
const char* World::stage_name(int stage) const { return kStages[stage]; }

bool World::begin(const Json& bundle, uint64_t wanted) {
    if (!recipe.load(bundle, error)) return false;
    seed = wanted ? wanted : recipe.seed;
    recipe.anatomy.settle_basins(s32(1));
    places = recipe.places;
    variant.resize(recipe.town_variants.size(), 0);
    for (size_t i = 0; i < variant.size(); ++i) if (variant[i] < 0 || variant[i] >= int(recipe.town_variants[i].ids.size())) { error = "variante de lieu inconnue"; return false; }
    return true;
}

void World::run_stage(int stage) {
    switch (stage) {
        case 0: case 1: case 2: stage_relief(stage); break;
        case 3: stage_zones(); break;
        case 4: stage_rifts(); break;
        case 5: stage_pads(); break;
        case 6: stage_water(); break;
        case 7: stage_roads(); break;
        case 8: stage_ground(); break;
        case 9: stage_sites(); measure_ground(); break;
        case 10: stage_builds(); break;
        case 11: stage_dungeons(); break;
        case 12: stage_life(); break;
        case 13: stage_finds(); break;
        case 14: stage_names(); break;
        case 15: stage_night(); break;
        default: stage_proofs(); break;
    }
}

// ---------------------------------------------------------------------------------------------- relief

void World::stage_relief(int level) {
    static const int sizes[3] = {253, 505, kN}, rounds[3] = {50, 22, 8};
    static const double cells[3] = {16, 8, 4};
    const int n = sizes[level];
    Grid<float> target(n, cells[level]);
    hard = Grid<float>(n, cells[level]);
    shell = Grid<float>(n, cells[level]);
    coast = Grid<float>(n, cells[level]);
    keep_.assign(target.v.size(), 0);
    polish = Grid<float>(n, cells[level]);
    std::vector<uint8_t> still(target.v.size(), 0);  // l'érosion n'y touche pas
    const uint32_t s = s32(1);
    const Rim& rim = recipe.hull.rim;
    for (size_t k = 0; k < target.v.size(); ++k) {
        const V2 p = target.node(k);
        const BodySample b = sample_body(recipe.anatomy, s, p);
        double h = b.h;
        if (h > 0) h = dmax(h * 0.5, h + 5 * fbm(p.x / 90, p.y / 90, s + 99, 4) * smooth(0, 60, -b.coast));
        hard.v[k] = float(b.hard);
        shell.v[k] = float(b.shell);
        coast.v[k] = float(b.coast);
        const double front = rim.empty() || p.x < rim.lo.x - 300 || p.y < rim.lo.y - 300 || p.x > rim.hi.x + 300 || p.y > rim.hi.y + 300 ? 0 : rim.weight(p);
        if (front > 0) {
            const RimSpot r = rim.spot(p, s);
            h = rim.shell(p, r, h, s);
            const double on = front * smooth(-9, -2, r.d);
            polish.v[k] = float(on);
            shell.v[k] = float(mix(double(shell.v[k]), 1 - 0.75 * r.groove, on));
            hard.v[k] = float(mix(double(hard.v[k]), 1, on));
            if (h > 0) coast.v[k] = float(dmin(coast.v[k], -h));
            still[k] = on > 0.5;
        }
        target.v[k] = float(h);
        if (b.kept > 0.5) still[k] = 1;  // un promontoire posé à la main garde ses falaises
        for (auto& c : recipe.anatomy.basins) if (dist(p, c.p) < c.r * 1.5) still[k] = keep_[k] = 1;
    }
    base = level ? refine(prev_, prev_target_, target) : target;
    ErodeParams e;
    e.iterations = rounds[level];
    e.seed = s32(100 + uint32_t(level));
    erode(base, target, hard, still, e);
    if (level < 2) { prev_ = base; prev_target_ = target; return; }
    prev_ = Grid<float>(); prev_target_ = Grid<float>();
    std::vector<uint8_t> sink(base.v.size());
    for (size_t k = 0; k < sink.size(); ++k) sink[k] = base.v[k] <= 0;
    route_flow(base, sink, 0, flow);
    widen_valleys(base, flow, still, 40000);
    raise_hull();
}

// Les volumes se posent sur le relief : le monde marche sur leur nappe du haut, et garde en dessous ce qu'ils surplombent.
void World::raise_hull() {
    low = Grid<float>();
    torn = Grid<uint8_t>();
    hide = Grid<float>();
    field = Field();
    if (recipe.hull.empty()) return;
    recipe.hull.seed = s32(1);
    field.sample(recipe.hull, kCell, -16);
    low = base;
    const int i0 = base.snap(field.lo.x), j0 = base.snap(field.lo.y);
    for (int j = 0; j < field.n[1] && j0 + j < kN; ++j) for (int i = 0; i < field.n[0] && i0 + i < kN; ++i) {
        const float top = field.top(i, j);
        const size_t k = size_t(j0 + j) * kN + size_t(i0 + i);
        if (top <= base.v[k]) continue;
        const double over = smooth(0, 3, double(top) - base.v[k]);
        base.v[k] = top;
        polish.v[k] = float(dmax(polish.v[k], over));
        hard.v[k] = float(mix(double(hard.v[k]), 1, over));
        shell.v[k] = float(mix(double(shell.v[k]), 0.35, over * (1 - polish.v[k])));
        coast.v[k] = float(dmin(coast.v[k], -dmax(1, double(top) * 0.5)));
    }
    // Là où la nappe se rompt au bord d'un surplomb, une courbe lisse déborderait : on relira le volume lui-même.
    std::vector<uint32_t> cliff;
    for (int j = dmax(1, j0) > 1 ? j0 : 1; j < kN - 1 && j <= j0 + field.n[1]; ++j) for (int i = i0 > 1 ? i0 : 1; i < kN - 1 && i <= i0 + field.n[0]; ++i) {
        const size_t k = size_t(j) * kN + size_t(i);
        double drop = 0;
        for (int q : {1, -1, kN, -kN}) drop = dmax(drop, dabs(double(base.v[k]) - double(base.v[size_t(int64_t(k) + q)])));
        if (drop > 6.5 && (base.v[k] - low.v[k] > 1 || base.v[k + 1] - low.v[k + 1] > 1 || base.v[k - 1] - low.v[k - 1] > 1 || base.v[k + kN] - low.v[k + kN] > 1 || base.v[k - kN] - low.v[k - kN] > 1)) cliff.push_back(uint32_t(k));
    }
    // La peau, nœud par nœud ; un nœud voisin d'un surplomb prend la valeur du plus proche, pour que la lecture tienne jusqu'au bord.
    hide = Grid<float>(kN, kCell, 0);
    std::vector<uint8_t> known(base.v.size(), 0);
    for (int j = 0; j < field.n[1] && j0 + j < kN; ++j) for (int i = 0; i < field.n[0] && i0 + i < kN; ++i) {
        const size_t k = size_t(j0 + j) * kN + size_t(i0 + i);
        if (base.v[k] - low.v[k] <= 1) continue;
        Skin s;
        const V2 p = base.node(k);
        recipe.hull.dist({p.x, p.y, double(base.v[k])}, &s);
        hide.v[k] = float(1 - s.shell); known[k] = 1;
    }
    for (int pass = 0; pass < 2; ++pass) {
        std::vector<uint8_t> grown = known;
        for (int j = dmax(1, j0 - 2) > 1 ? j0 - 2 : 1; j < kN - 1 && j <= j0 + field.n[1] + 2; ++j) for (int i = i0 - 2 > 1 ? i0 - 2 : 1; i < kN - 1 && i <= i0 + field.n[0] + 2; ++i) {
            const size_t k = size_t(j) * kN + size_t(i);
            if (known[k]) continue;
            double sum = 0; int n = 0;
            for (int q : {1, -1, kN, -kN, kN + 1, kN - 1, 1 - kN, -kN - 1}) { const size_t o = size_t(int64_t(k) + q); if (known[o]) { sum += double(hide.v[o]); ++n; } }
            if (n) { hide.v[k] = float(sum / n); grown[k] = 1; }
        }
        known.swap(grown);
    }
    if (!cliff.empty()) torn = Grid<uint8_t>(kN, kCell, 0);
    for (uint32_t k : cliff) for (int v = -2; v <= 2; ++v) for (int u = -2; u <= 2; ++u) {
        const int i = int(k % kN) + u, j = int(k / kN) + v;
        if (i >= 0 && j >= 0 && i < kN && j < kN) torn.at(i, j) = 1;
    }
}

// Là où le sol fin se dessine sur un volume, la peau passe 35 cm dessous. Une rue, une terrasse ou un ruisseau s'y creusent
// donc avant le tissage : la maille suit la tranchée sans se froisser. Le plafond d'une colonne tient compte de l'entaille la
// plus profonde à une maille et demie autour, pour qu'une facette tendue entre deux colonnes ne barre jamais le passage.
// Sur la tête et le cou, la peau est le sol : elle le suit, à dix centimètres près.
Cover World::ground_over(const Field& f) const {
    constexpr double kUnder = 0.35, kOver = 0.10;
    Cover c;
    const size_t row = size_t(f.n[0]), all = row * size_t(f.n[1]);
    c.top.assign(all, -1e6f); c.lid.assign(all, 1e6f); c.rise.assign(all, 0); c.sheet.assign(all, 0);
    const int fine = 2, m = f.n[0] * fine, h = f.n[1] * fine, reach = 3;
    std::vector<float> cut(size_t(m) * size_t(h), -1e6f), wide;   // tous les demi-pas : de combien le sol passe sous la nappe du haut
    for (int j = 0; j < h; ++j) for (int i = 0; i < m; ++i) {
        const double x = f.lo.x + i * f.cell / fine, y = f.lo.y + j * f.cell / fine, top = f.lift(x, y);
        if (top < -1e5 || dabs(x) > 2016 || dabs(y) > 2016) continue;
        // Une entaille profonde compte si le sol passe dans la matière ; s'il passe dessous, à l'air libre, le volume reste entier.
        const double z = height(x, y);
        if (dabs(top - z) > 22 && !(z < top && f.at({x, y, z + 1.5}) < 0)) continue;
        const bool skin = on_skin(x, y) && beyond(x, y) > 4;
        if (!skin) cut[size_t(j) * size_t(m) + size_t(i)] = float(top - z);
        if (i % fine || j % fine) continue;
        const size_t k = size_t(j / fine) * row + size_t(i / fine);
        c.top[k] = float(top);
        c.sheet[k] = !skin;
        if (skin) c.lid[k] = float(z + kOver);
        if (skin || hangs(x, y)) c.rise[k] = float(clamp(z + (skin ? kOver : -kUnder) - top, 0, 14));
    }
    wide = cut;
    for (int pass = 0; pass < 2; ++pass) {   // le maximum glissant, une direction puis l'autre
        std::vector<float> to(wide.size(), -1e6f);
        for (int j = 0; j < h; ++j) for (int i = 0; i < m; ++i) for (int q = -reach; q <= reach; ++q) {
            const int a = pass ? i : i + q, b = pass ? j + q : j;
            float& best = to[size_t(j) * size_t(m) + size_t(i)];
            if (a >= 0 && b >= 0 && a < m && b < h) best = std::max(best, wide[size_t(b) * size_t(m) + size_t(a)]);
        }
        wide.swap(to);
    }
    for (int j = 0; j < f.n[1]; ++j) for (int i = 0; i < f.n[0]; ++i) {
        const size_t k = size_t(j) * row + size_t(i);
        if (c.sheet[k]) c.lid[k] = float(double(c.top[k]) - wide[size_t(j * fine) * size_t(m) + size_t(i * fine)] - kUnder);
    }
    return c;
}
World::Peel World::peel(double cell) const {
    Peel out;
    if (field.empty()) return out;
    Field own;
    if (dabs(cell - field.cell) > 1e-6) own.sample(recipe.hull, cell, -16); else own = field;
    const Cover over = ground_over(own);
    out.net = weave(recipe.hull, std::move(own), over, out.walk);
    out.foot.reserve(out.net.v.size());
    for (const NetVertex& q : out.net.v) {
        const double x = q.p.x, y = q.p.y;
        double foot = 0;
        if (dabs(q.p.z - base.linear(x, y)) < 8) foot = (1 - smooth(0.6, 3.4, dabs(q.p.z - height(x, y)))) * (on_skin(x, y) ? 1 - smooth(2, 7, beyond(x, y)) : 1);
        if (hangs(x, y) && dabs(q.p.z - low.linear(x, y)) < 8) foot = dmax(foot, 1 - smooth(0.6, 3.4, dabs(q.p.z - under(x, y))));
        out.foot.push_back(uint8_t(255 * foot * smooth(0.5, 2.5, q.p.z)));  // ni dans l'eau, ni à son bord
    }
    return out;
}
World::Crust World::crust(double step) const {
    Crust out;
    if (low.v.empty()) return out;
    // Les mailles de 4 m où les deux nappes s'écartent : ailleurs, le relief suffit.
    std::vector<uint8_t> apart(base.v.size(), 0);
    int i0 = kN, j0 = kN, i1 = 0, j1 = 0;
    for (int j = 0; j + 1 < kN; ++j) for (int i = 0; i + 1 < kN; ++i) {
        const size_t k = size_t(j) * kN + size_t(i);
        bool gap = false;
        for (int v = -1; v <= 2; ++v) for (int u = -1; u <= 2; ++u) if (base.in(i + u, j + v)) { const size_t m = size_t(j + v) * kN + size_t(i + u); gap = gap || base.v[m] - low.v[m] > 0.02f; }
        if (!gap) continue;
        apart[k] = 1; i0 = std::min(i0, i); j0 = std::min(j0, j); i1 = std::max(i1, i + 1); j1 = std::max(j1, j + 1);
    }
    if (i1 <= i0) return out;
    struct Spot { double z = 0, gap = 0, sunk = 0; bool known = false, torn = false; int32_t id = -1; };
    const double steep = curtain(step);
    const int a0 = int(i0 * kCell / step), b0 = int(j0 * kCell / step), w = int(std::ceil(i1 * kCell / step)) - a0 + 1, h = int(std::ceil(j1 * kCell / step)) - b0 + 1;
    std::vector<Spot> spots(size_t(w) * size_t(h));
    const auto at = [&](int i, int j) { return V2{-2016 + (a0 + i) * step, -2016 + (b0 + j) * step}; };
    for (int j = 0; j < h; ++j) for (int i = 0; i < w; ++i) {
        const V2 p = at(i, j);
        const int ci = int((p.x + 2016) / kCell), cj = int((p.y + 2016) / kCell);
        if (ci < 0 || cj < 0 || ci >= kN || cj >= kN || !apart[size_t(cj) * kN + size_t(ci)]) continue;
        Spot& s = spots[size_t(j) * size_t(w) + size_t(i)];
        s.known = true; s.z = height(p.x, p.y); s.gap = s.z - under(p.x, p.y);
        if (s.gap > 1) s.sunk = sunk(p.x, p.y);
        s.torn = !torn.v.empty() && torn.linear(p.x, p.y) > 0.5;
    }
    const auto keep = [&](int i, int j) {
        Spot& s = spots[size_t(j) * size_t(w) + size_t(i)];
        if (s.id < 0) {
            const V2 p = at(i, j);
            const double dx = (height(p.x + step, p.y) - height(p.x - step, p.y)) / (2 * step), dy = (height(p.x, p.y + step) - height(p.x, p.y - step)) / (2 * step);
            s.id = int32_t(out.p.size());
            out.p.push_back({p.x, p.y, s.z - s.sunk}); out.n.push_back(norm3({-dx, -dy, 1}));
            out.matter.resize(out.matter.size() + kLayers);
            surface(p.x, p.y, hypot2(dx, dy), &out.matter[out.matter.size() - kLayers]);
        }
        return uint32_t(s.id);
    };
    for (int j = 0; j + 1 < h; ++j) for (int i = 0; i + 1 < w; ++i) for (int half = 0; half < 2; ++half) {
        const int u[3] = {i, i + 1, half ? i : i + 1}, v[3] = {j, half ? j + 1 : j, j + 1};
        // Rien là où les deux nappes se confondent, rien dans le rideau qui pendrait du bord d'un surplomb, rien là où le sol a
        // plongé tout entier sous la peau. Au fond de la mer, personne ne marche dessus.
        bool known = true, same = true, rip = false, hidden = true, drowned = true;
        V3 q[3];
        for (int c = 0; c < 3; ++c) {
            const Spot& s = spots[size_t(v[c]) * size_t(w) + size_t(u[c])];
            const V2 p = at(u[c], v[c]);
            q[c] = {p.x, p.y, s.z};
            known = known && s.known; same = same && s.gap <= kSame; rip = rip || s.torn;
            hidden = hidden && s.sunk > 0.98 * kSunk; drowned = drowned && s.z < -6;
        }
        if (!known || same || hidden || drowned || (rip && norm3(cross3(q[1] - q[0], q[2] - q[0])).z < steep)) continue;
        for (int c = 0; c < 3; ++c) out.idx.push_back(keep(u[c], v[c]));
    }
    return out;
}
bool World::on_skin(double x, double y) const { return !hide.v.empty() && hide.linear(x, y) > 0.5 && hangs(x, y); }
double World::beyond(double x, double y) const {
    double best = 1e9, d = 0, level = 0, width = 0;
    if (river_strips_.nearest(x, y, d, level, width)) best = dmin(best, d - 0.62 * width);
    for (const StripIndex* s : {&road_strips_, &street_strips_}) if (s->nearest(x, y, d, level, width)) best = dmin(best, d - 0.5 * width);
    for (auto& p : pads) best = dmin(best, dist({x, y}, p.p) - (p.w > 0 ? 0.5 * hypot2(p.w, p.d) : p.r));
    return best;
}
double World::curtain(double step) const { const double drop = 1.3 + 3.5 / step; return 1 / std::sqrt(1 + drop * drop); }
double World::sunk(double x, double y) const {
    double bottom = 0;
    const double top = field.lift(x, y, &bottom);
    if (top < -1e5) return 0;
    // Au cœur d'une couche, la surface la plus proche est à une demi-épaisseur ; elle se rapproche quand le bord arrive.
    const double past = beyond(x, y), half = clamp(0.5 * (top - bottom), 0.5, 6), core = -recipe.hull.dist({x, y, top - half}) / half;
    const double lip = (1 - smooth(0.25, 0.70, core)) * smooth(1, 3.5, past);
    const double skin = smooth(0.40, 0.60, hide.linear(x, y)) * smooth(2.2, 6, past + 0.9 * noise(x / 6, y / 6, s32(411)));
    return kSunk * dmax(lip, skin);
}
void World::resurface(size_t k, double z) {
    if (!low.v.empty() && base.v[k] - low.v[k] <= kSame) low.v[k] = float(z);
    base.v[k] = float(z);
}
bool World::hangs(double x, double y) const { return !low.v.empty() && base.linear(x, y) - low.linear(x, y) > 2; }
double World::under(double x, double y) const {
    if (low.v.empty()) return height(x, y);
    // Une route creusée plus bas que la peau du dessous l'emporte : la nappe du dessous ne la recouvre jamais.
    const double beneath = low.cubic(x, y), top = height(x, y);
    // Sans volume au-dessus, il n'y a qu'un sol, ses cailloux compris : deux nappes à un mètre l'une de l'autre se liraient comme un éboulis qui flotte.
    return base.cubic(x, y) - beneath < 0.05 || field.lift(x, y) < -1e5 ? top : dmin(top, beneath);
}

// ---------------------------------------------------------------------------------------------- zones

void World::stage_zones() {
    zone = Grid<uint8_t>(kZ, 8, kNoZone);
    const size_t total = zone.v.size();
    std::vector<float> h(total), sl(total);
    for (size_t k = 0; k < total; ++k) {
        const V2 p = zone.node(k);
        h[k] = float(base.cubic(p.x, p.y));
        sl[k] = float(hypot2(base.cubic(p.x + 6, p.y) - base.cubic(p.x - 6, p.y), base.cubic(p.x, p.y + 6) - base.cubic(p.x, p.y - 6)) / 12);
    }
    // Chaque zone avance depuis ses ancres. Grimper coûte cher : les frontières tombent sur les crêtes et les ravins.
    struct Front { double cost; uint32_t k; uint8_t z; };
    auto later = [](const Front& a, const Front& b) { return a.cost != b.cost ? a.cost > b.cost : (a.k != b.k ? a.k > b.k : a.z > b.z); };
    auto habitable = [&](const Zone& z, size_t k, bool bounded) {
        if (z.border == "tide") return true;
        return h[k] > (bounded && z.tidal ? -5 : recipe.tide_low - 0.3);  // chaque zone garde son estran
    };
    auto grow = [&](bool bounded) {
        std::priority_queue<Front, std::vector<Front>, decltype(later)> q(later);
        std::vector<float> best(total, float(kFar));
        for (size_t zi = 0; zi < recipe.zones.size(); ++zi) for (auto& a : recipe.zones[zi].anchors) if (bounded) q.push({-a.lead, uint32_t(zone.near(a.p)), uint8_t(zi)});
        if (!bounded) for (size_t k = 0; k < total; ++k) if (zone.v[k] != kNoZone && recipe.zones[zone.v[k]].border != "tide") q.push({0, uint32_t(k), zone.v[k]});
        while (!q.empty()) {
            const Front f = q.top();
            q.pop();
            const Zone& z = recipe.zones[f.z];
            if (bounded ? zone.v[f.k] != kNoZone : f.cost > 0 && zone.v[f.k] != kNoZone) continue;
            zone.v[f.k] = f.z;
            const int i = int(f.k) % kZ, j = int(f.k) / kZ;
            for (int d = 0; d < 8; ++d) {
                const int x = i + kDx[d], y = j + kDy[d];
                if (!zone.in(x, y)) continue;
                const size_t m = size_t(y) * kZ + size_t(x);
                if (zone.v[m] != kNoZone || !habitable(z, m, bounded)) continue;
                const double out = dmax(0, dmax(z.alt_lo - h[m], h[m] - z.alt_hi));
                const double climb = dabs(double(h[m]) - h[f.k]) / (8 * kDl[d]);
                double c = f.cost + 8 * kDl[d] * (1 + 2.2 * dmin(climb, 2) + 0.8 * dmin(sl[m], 2) + out / 14 + 0.35 * noise(x * 0.11, y * 0.11, s32(200)));
                if (c <= f.cost) c = f.cost + 0.01;
                if (bounded && c > z.reach) continue;
                if (c < best[m] || !bounded) { best[m] = float(c); q.push({c, uint32_t(m), f.z}); }
            }
        }
    };
    grow(true);
    grow(false);  // les terres restantes rejoignent la zone la plus proche

    // Lissage majoritaire, puis suppression des îlots détachés de leurs ancres.
    for (int pass = 0; pass < 3; ++pass) {
        const std::vector<uint8_t> old = zone.v;
        for (int j = 1; j < kZ - 1; ++j) for (int i = 1; i < kZ - 1; ++i) {
            const uint8_t me = old[size_t(j) * kZ + size_t(i)];
            if (me == kNoZone) continue;
            int same = 0, top = 0;
            uint8_t who = me;
            for (int d = 0; d < 8; ++d) {
                const uint8_t o = old[size_t(j + kDy[d]) * kZ + size_t(i + kDx[d])];
                if (o == me) { ++same; continue; }
                if (o == kNoZone) continue;
                int count = 0;
                for (int e = 0; e < 8; ++e) count += old[size_t(j + kDy[e]) * kZ + size_t(i + kDx[e])] == o;
                if (count > top || (count == top && o < who)) { top = count; who = o; }
            }
            if (top > same + 1) zone.at(i, j) = who;
        }
    }
    std::vector<uint8_t> rooted(total, 0);
    std::vector<uint32_t> stack;
    for (size_t zi = 0; zi < recipe.zones.size(); ++zi) for (auto& a : recipe.zones[zi].anchors) {
        const size_t k = zone.near(a.p);
        if (zone.v[k] == zi && !rooted[k]) { rooted[k] = 1; stack.push_back(uint32_t(k)); }
    }
    auto spread = [&](bool same_zone) {
        for (size_t head = 0; head < stack.size(); ++head) {
            const uint32_t k = stack[head];
            const int i = int(k) % kZ, j = int(k) / kZ;
            for (int d = 0; d < 8; d += 2) {
                const int x = i + kDx[d], y = j + kDy[d];
                if (!zone.in(x, y)) continue;
                const size_t m = size_t(y) * kZ + size_t(x);
                if (rooted[m] || zone.v[m] == kNoZone || (same_zone && zone.v[m] != zone.v[k])) continue;
                rooted[m] = 1;
                if (!same_zone && recipe.zones[zone.v[k]].border != "tide") zone.v[m] = zone.v[k];
                stack.push_back(uint32_t(m));
            }
        }
    };
    spread(true);
    std::sort(stack.begin(), stack.end());
    spread(false);
}

uint8_t World::zone_at(double x, double y) const {
    // Un léger tremblé évite les marches de 8 m sur la frontière affichée.
    const double wx = x + 3.2 * noise(x / 23, y / 23, 5), wy = y + 3.2 * noise(x / 23, y / 23, 6);
    return zone.nearest({wx, wy});
}

// ---------------------------------------------------------------------------------------------- gouffres et seuils

void World::stage_rifts() {
    rift = Grid<float>(kN, kCell, float(kFar));
    // Étend chaque zone dans la mer voisine : un gouffre qui atteint la côte y débouche en fjord.
    std::vector<uint8_t> owner = zone.v;
    std::vector<uint32_t> ring;
    for (size_t k = 0; k < owner.size(); ++k) if (owner[k] != kNoZone) ring.push_back(uint32_t(k));
    for (size_t head = 0; head < ring.size(); ++head) {
        const int i = int(ring[head]) % kZ, j = int(ring[head]) / kZ;
        for (int d = 0; d < 8; d += 2) {
            const int x = i + kDx[d], y = j + kDy[d];
            if (!zone.in(x, y) || owner[size_t(y) * kZ + size_t(x)] != kNoZone) continue;
            owner[size_t(y) * kZ + size_t(x)] = owner[ring[head]];
            ring.push_back(uint32_t(size_t(y) * kZ + size_t(x)));
        }
    }
    for (size_t zi = 0; zi < recipe.zones.size(); ++zi) {
        Zone& z = recipe.zones[zi];
        if (z.border == "tide") {
            // Ville engloutie : bancs de vase et toits, découverts à marée basse.
            const V2 c = z.anchors[0].p;
            for (size_t k = 0; k < base.v.size(); ++k) {
                const V2 p = base.node(k);
                const double d = dist(p, c) + 38 * noise(p.x / 120, p.y / 120, s32(301));
                if (d > z.reach + 40) continue;
                const double silt = recipe.tide_low + 0.9 + 1.5 * fbm(p.x / 70, p.y / 70, s32(302), 4) + 3.4 * sq(sat(1 - d / (0.55 * z.reach)));
                resurface(k, mix(dmin(silt, 3.2), dmin(base.v[k], recipe.tide_low - 5), smooth(z.reach - 70, z.reach - 8, d)));
            }
            continue;
        }
        if (z.border != "rift") continue;
        Grid<float> in(kZ, 8), tmp(kZ, 8);
        for (size_t k = 0; k < owner.size(); ++k) in.v[k] = owner[k] == zi ? 1.f : 0.f;
        for (int pass = 0; pass < 6; ++pass) {  // trois flous horizontaux et verticaux : la ligne devient une courbe
            const int dx = pass & 1 ? 0 : 1, dy = 1 - dx;
            for (int j = 0; j < kZ; ++j) for (int i = 0; i < kZ; ++i) {
                float sum = 0;
                for (int o = -3; o <= 3; ++o) {
                    const int x = i + o * dx, y = j + o * dy;
                    sum += in.at(x < 0 ? 0 : (x >= kZ ? kZ - 1 : x), y < 0 ? 0 : (y >= kZ ? kZ - 1 : y));
                }
                tmp.at(i, j) = sum / 7;
            }
            in.v.swap(tmp.v);
        }
        // Le tracé lissé devient la frontière officielle de la zone.
        for (size_t k = 0; k < owner.size(); ++k) {
            if (zone.v[k] == kNoZone) continue;
            if (in.v[k] >= 0.5f) zone.v[k] = uint8_t(zi);
            else if (zone.v[k] == zi) {
                uint8_t who = kNoZone;
                const int i = int(k % size_t(kZ)), j = int(k / size_t(kZ));
                for (int r = 1; r < 14 && who == kNoZone; ++r) for (int d = 0; d < 8 && who == kNoZone; ++d) {
                    const int x = i + kDx[d] * r, y = j + kDy[d] * r;
                    if (zone.in(x, y) && owner[size_t(y) * kZ + size_t(x)] != zi) who = owner[size_t(y) * kZ + size_t(x)];
                }
                if (who != kNoZone) zone.v[k] = who;
            }
        }
        for (size_t k = 0; k < rift.v.size(); ++k) {
            const V2 p = rift.node(k);
            const double v = in.cubic(p.x, p.y);
            if (v < 0.04 || v > 0.96) continue;
            const double gx = (in.cubic(p.x + 4, p.y) - in.cubic(p.x - 4, p.y)) / 8, gy = (in.cubic(p.x, p.y + 4) - in.cubic(p.x, p.y - 4)) / 8;
            rift.v[k] = float(dmin(rift.v[k], dabs(v - 0.5) / dmax(1e-5, hypot2(gx, gy))));
        }
        // Les seuils : un pont là où les deux lèvres se regardent, au plus près du souhait de la recette.
        for (auto& want : recipe.gates) {
            if (want.zone != z.id) continue;
            Gate g = want;
            const int to = recipe.zone_index(want.to);
            bool found = false;
            double blend = 26;
            for (int relax = 0; relax < 4 && !found; ++relax) {
                double best = 1e18;
                for (size_t k = 0; k < rift.v.size(); ++k) {
                    if (rift.v[k] > 3) continue;
                    const V2 p = rift.node(k);
                    const double away = dist(p, want.a);
                    if (away > 380 + 260 * relax) continue;
                    const V2 dir = unit_of({in.cubic(p.x + 4, p.y) - in.cubic(p.x - 4, p.y), in.cubic(p.x, p.y + 4) - in.cubic(p.x, p.y - 4)});
                    const V2 a = p - dir * 29, b = p + dir * 29;
                    const uint8_t oa = zone.nearest(a), ob = zone.nearest(b);
                    if (ob != zi || oa == kNoZone || oa == zi || recipe.zones[oa].risk == Risk::Safe || (relax < 3 && oa != to)) continue;
                    const double za = base.cubic(a.x, a.y), zb = base.cubic(b.x, b.y);
                    if (za < 6 || zb < 6 || dabs(za - zb) > 24 + 8 * relax) continue;
                    double rough = 0;
                    for (int d = 0; d < 8; ++d) {
                        rough = dmax(rough, dabs(base.cubic(a.x + 11 * kDx[d], a.y + 11 * kDy[d]) - za));
                        rough = dmax(rough, dabs(base.cubic(b.x + 11 * kDx[d], b.y + 11 * kDy[d]) - zb));
                    }
                    if (rough > 16 + 6 * relax) continue;
                    bool crowded = false;
                    for (auto& o : gates) crowded = crowded || dist(o.a, a) < 220;
                    if (crowded) continue;
                    const double cost = away / 28 + rough + 0.6 * dabs(za - zb);
                    if (cost < best) { best = cost; blend = clamp(1.8 * rough + dabs(za - zb), 22, 60); g.a = a; g.b = b; g.za = za; g.zb = zb; found = true; }
                }
            }
            if (!found) { error += "aucun passage pour le seuil " + want.id + "\n"; continue; }
            const double mean = (g.za + g.zb) / 2, gap = clamp(g.zb - g.za, -3, 3);
            g.za = mean - gap / 2; g.zb = mean + gap / 2;
            gates.push_back(g);
            // Un palier rectangulaire, prolongé jusqu'au vide : le pont s'y pose de plain-pied.
            const V2 dir = unit_of(g.b - g.a);
            for (int side = 0; side < 2; ++side) {
                Pad p;
                p.p = side ? g.b - dir * 4 : g.a + dir * 4; p.w = 28; p.d = 18; p.yaw = datan2(dir.y, dir.x);
                p.z = side ? g.zb : g.za; p.blend = blend;
                pads.push_back(p);
            }
        }
    }
    // Les gués : un banc de sable de la côte jusqu'aux toits, à sec quand la mer se retire.
    for (auto& want : recipe.gates) {
        if (want.kind != "ford") continue;
        Gate g = want;
        const int to = recipe.zone_index(want.to);
        const Zone& z = recipe.zones[size_t(recipe.zone_index(want.zone))];
        double best = 1e18;
        for (size_t k = 0; k < base.v.size(); ++k) {
            if (base.v[k] < 1.4 || base.v[k] > 5) continue;
            const V2 p = base.node(k);
            if (zone.nearest(p) != to) continue;
            const double c = dist(p, want.a) + 0.15 * dist(p, z.anchors[0].p);
            if (c < best) { best = c; g.a = p; }
        }
        if (best > 1e17) { error += "aucune plage pour le seuil " + want.id + "\n"; continue; }
        const V2 c = z.anchors[0].p, dir = unit_of(c - g.a);
        g.b = c - dir * (z.reach * 0.62);
        const V2 side = {-dir.y, dir.x};
        const double l = dist(g.a, g.b);
        for (double t = 0; t < l; t += 14) g.path.push_back(g.a + dir * t + side * (26 * noise(t / 95, 0.5, s32(310)) * smooth(0, 60, t) * smooth(0, 60, l - t)));
        g.path.push_back(g.b);
        const double crest = recipe.tide_low + 0.95;
        for (size_t i = 0; i + 1 < g.path.size(); ++i) {
            const V2 a = g.path[i], b = g.path[i + 1];
            for (int j = base.snap(dmin(a.y, b.y) - 34); j <= base.snap(dmax(a.y, b.y) + 34); ++j)
                for (int q = base.snap(dmin(a.x, b.x) - 34); q <= base.snap(dmax(a.x, b.x) + 34); ++q) {
                    const double d = seg_dist(base.node(q, j), a, b);
                    const size_t k = size_t(j) * kN + size_t(q);
                    if (d < 34) resurface(k, dmax(base.v[k], crest - 0.02 * d - 0.14 * dmax(0, d - 11)));
                }
        }
        g.za = base.nearest(g.a); g.zb = base.nearest(g.b);
        gates.push_back(g);
    }
    // Un seuil ne se contourne pas : sur un gué, il se tient au premier endroit bordé d'eau profonde des deux côtés.
    for (auto& g : gates) {
        g.neck = (g.a + g.b) * 0.5;
        if (g.kind != "ford") continue;
        bool found = false;
        for (size_t i = 1; i + 2 < g.path.size() && !found; ++i) {
            const V2 dir = unit_of(g.path[i + 1] - g.path[i - 1]), side{-dir.y, dir.x};
            bool deep = true;
            for (double off = 30; off <= 78 && deep; off += 6) for (double along = -16; along <= 16; along += 8) for (int s = -1; s <= 1; s += 2) {
                const V2 q = g.path[i] + side * (s * off) + dir * along;
                deep = deep && base.nearest(q) < recipe.tide_low + 0.1;
            }
            if (deep) { g.neck = g.path[i]; found = true; }
        }
        if (!found) error += "le gué " + g.id + " peut se contourner\n";
    }
}

// ---------------------------------------------------------------------------------------------- lieux

void World::index_pads() {
    const int tiles = 64;
    pad_index_.assign(size_t(tiles) * tiles, {});
    for (size_t i = 0; i < pads.size(); ++i) {
        const Pad& p = pads[i];
        const double reach = (p.w > 0 ? 0.5 * hypot2(p.w, p.d) : p.r) + dmax(p.blend, 20) + 2;  // 20 : portée de l'effacement des lèvres
        auto tile = [](double v) { const int t = int(std::floor((v + 2048) / 64)); return t < 0 ? 0 : (t > 63 ? 63 : t); };
        for (int y = tile(p.p.y - reach); y <= tile(p.p.y + reach); ++y) for (int x = tile(p.p.x - reach); x <= tile(p.p.x + reach); ++x)
            pad_index_[size_t(y) * tiles + size_t(x)].push_back(uint16_t(i));
    }
}

void World::stage_pads() {
    index_pads();
    for (size_t i = 0; i < places.size(); ++i) {
        Pad p = recipe.place_pads[i];
        double sum = 0, lo = 1e9, hi = -1e9;
        for (int k = 0; k < 17; ++k) {
            const V2 q = k ? p.p + polar(k * kTau / 8, k > 8 ? p.r : p.r * 0.5) : p.p;
            const double z = base.cubic(q.x, q.y);
            sum += z; lo = dmin(lo, z); hi = dmax(hi, z);
        }
        if (p.z < -1e8) p.z = dmax(2.2, sum / 17);
        // Plus il faut terrasser, plus le raccord s'étire : la pente du talus reste praticable.
        if (!(p.blend > 0)) p.blend = clamp(1.7 * dmax(hi - p.z, p.z - lo), 12, 70);
        places[i].z = p.z;
        pads.push_back(p);
    }
    index_pads();
}

// ---------------------------------------------------------------------------------------------- forme du sol

double World::shaped(double x, double y, bool with_roads) const {
    double z = base.cubic(x, y);
    if (!torn.v.empty()) {
        const double k = smooth(0.15, 0.85, torn.linear(x, y));
        if (k > 0) z = mix(z, dmax(field.lift(x, y), low.cubic(x, y)), k);
    }
    const double rock = hard.linear(x, y), bare = shell.linear(x, y);
    if (z > -6) {
        // Détail à l'échelle du mètre : roche feuilletée sur la carapace, bosses douces ailleurs.
        const double strong = sat(0.25 + 0.55 * rock + 0.6 * bare) * smooth(0.5, 8, z) * (1 - 0.88 * (polish.v.empty() ? 0 : polish.linear(x, y)));
        z += strong * (2.6 * (ridged(x / 31, y / 31, s32(401), 3) - 0.55) + 0.55 * noise(x / 5.3, y / 5.3, s32(402)));
        z += 0.45 * noise(x / 13, y / 13, s32(403)) * smooth(-2, 3, z);
        // Strates : par endroits, la roche dure avance en bancs irréguliers.
        const double k = smooth(0.62, 1.0, strong) * smooth(-0.15, 0.45, noise(x / 140, y / 140, s32(407)));
        if (k > 0.03) {
            const double bed = 9 + 3 * noise(x / 260, y / 260, s32(408));
            const double f = z / bed + 0.5 * noise(x / 75, y / 75, s32(404)), b = std::floor(f), t = f - b;
            z += k * bed * 0.62 * (smooth(0.3, 0.7, t) - t);
        }
    }
    double lip = 1;  // la lèvre d'un gouffre s'efface devant un terre-plein : on monte sur un pont de plain-pied
    if (!pad_index_.empty()) {
        const int tx = int(std::floor((x + 2048) / 64)), ty = int(std::floor((y + 2048) / 64));
        double level = -1e9;  // à l'intérieur d'un terre-plein, le talus d'un voisin ne compte pas
        if (tx >= 0 && ty >= 0 && tx < 64 && ty < 64) for (uint16_t i : pad_index_[size_t(ty) * 64 + size_t(tx)]) {
            const Pad& p = pads[i];
            double d;
            if (p.w > 0) {
                double s, c;
                sincos(p.yaw, s, c);
                const double dx = x - p.p.x, dy = y - p.p.y;
                const double u = dmax(0, dabs(dx * c + dy * s) - p.w / 2), v = dmax(0, dabs(dy * c - dx * s) - p.d / 2);
                d = hypot2(u, v);
            } else {
                // Un lieu n'est pas un disque parfait : son bord suit le terrain.
                const V2 q = V2{x, y} - p.p;
                const double r = len(q);
                d = r - p.r;
                if (p.r > 15 && r > 1) d += 0.15 * p.r * noise(q.x / r * 1.7 + p.p.x, q.y / r * 1.7 + p.p.y, s32(409));
            }
            if (d <= 0) level = p.z;
            else if (d < p.blend) {
                // Au bord d'un surplomb, un talus trop raide pour tenir ne se verse pas : il flotterait dans le vide.
                if (p.z - z > 1.3 * p.blend && !torn.v.empty() && torn.linear(x, y) > 0.5 && field.lift(x, y) < -1e5) continue;
                z = mix(p.z, z, smooth(0, p.blend, d));
            }
            lip = dmin(lip, smooth(8, 20, d));
        }
        if (level > -1e8) z = level;
    }
    // Les gouffres passent après les terrassements : aucun talus ne peut les combler.
    const double r = rift.v.empty() ? kFar : rift.linear(x, y);
    if (r < 44) {
        const double half = kRiftHalf + 4.5 * noise(x / 38, y / 38, s32(405));
        const double floor_z = dmax(-38, z - 58 - 0.28 * dmax(0, z)) + 5 * noise(x / 17, y / 17, s32(406));
        z += 2.4 * lip * dexp(-sq((r - half - 6) / 5));                 // lèvre de la suture
        z = mix(floor_z, z, smooth(half - 5, half + 2.5, r));
    }
    double wet_d = 1e9, wet_z = 0, wet_w = 0;
    // Un ruisseau qui passe sous un surplomb ne creuse pas la nappe d'au-dessus.
    if (river_strips_.nearest(x, y, wet_d, wet_z, wet_w)) {
        if (hangs(x, y) && wet_z < 0.5 * (base.linear(x, y) + low.linear(x, y))) wet_d = 1e9;
        else z = mix(dmin(z, wet_z - 0.35 - 0.16 * wet_w), z, smooth(0.36 * wet_w, 0.62 * wet_w + 1.5, wet_d));
    }
    double d = 0, level = 0, width = 0;
    if (with_roads && road_strips_.nearest(x, y, d, level, width)) {
        // La route entaille la berge, mais ne remblaie jamais le lit : une passerelle franchit le vide.
        double k = 1 - smooth(0.5 * width + 0.3, 0.5 * width + 7, d);
        if (level > z) k *= smooth(0.6 * wet_w + 0.6, 0.6 * wet_w + 4, wet_d);
        z = mix(z, level, k);
    }
    if (with_roads && street_strips_.nearest(x, y, d, level, width)) {
        // Une rue de pierre s'accroche au versant par un mur de soutènement ; au-dessus d'un vide plus grand, elle passe en viaduc.
        const double fill = level - z;
        double k = 1 - smooth(0.5 * width + 0.6, 0.5 * width + (fill > 0 ? 3.2 : 6), d);
        if (fill > 0) k *= (1 - smooth(5, 8, fill)) * smooth(0.6 * wet_w + 0.6, 0.6 * wet_w + 4, wet_d);
        z = mix(z, level, k);
    }
    return z;
}

double World::height(double x, double y) const { return shaped(x, y, true); }
double World::slope(double x, double y) const {
    return hypot2(height(x + 1, y) - height(x - 1, y), height(x, y + 1) - height(x, y - 1)) / 2;
}

// ---------------------------------------------------------------------------------------------- eau

void World::stage_water() {
    ground = Grid<float>(kN, kCell);
    const auto hung = [&](size_t k) { return !low.v.empty() && base.v[k] - low.v[k] > 2; };
    std::vector<uint8_t> sink(ground.v.size());
    for (size_t k = 0; k < ground.v.size(); ++k) {
        const V2 p = ground.node(k);
        ground.v[k] = float(shaped(p.x, p.y, false));
    }
    // L'eau suit le sol : sous un surplomb, c'est la nappe du dessous, et le Titan ne lui barre pas la route.
    Grid<float> bed = ground;
    for (size_t k = 0; k < bed.v.size(); ++k) {
        if (hung(k)) bed.v[k] = low.v[k];
        sink[k] = bed.v[k] <= 0 || rift.v[k] < kRiftHalf - 6;
    }
    route_flow(bed, sink, s32(500), flow);
    // Lacs : cuvettes voulues par la recette, remplies jusqu'à leur seuil.
    for (auto& b : recipe.anatomy.basins) {
        Lake l;
        l.id = b.id; l.p = b.p;
        l.z = flow.filled[ground.near(b.p)];
        for (size_t k = 0; k < ground.v.size(); ++k)
            if (keep_[k] && flow.filled[k] - ground.v[k] > 0.25f && dist(ground.node(k), b.p) < b.r * 1.5) l.area += kCell * kCell;
        if (l.area > 300) lakes.push_back(l);
    }
    // Rivières : on descend depuis chaque source jusqu'à la mer, un gouffre ou une autre rivière.
    constexpr float kSpring = 52000;
    river_d = Grid<float>(kN, kCell, float(kFar));
    river_z = Grid<float>(kN, kCell);
    river_w = Grid<float>(kN, kCell);
    std::vector<uint8_t> seen(ground.v.size(), 0), fed(ground.v.size(), 0);
    // Pose un ruisseau le long d'une suite de nœuds, dont les `back` premiers sont sur le dos d'un volume. Il descend toujours,
    // garde le niveau des lacs, et se glisse sous les surplombs. `pool` : longueur du bassin qu'une chute se creuse.
    const auto lay = [&](const std::vector<V2>& line, size_t back, double z, double pool, auto&& width) {
        River r;
        const std::vector<V2> soft = resample(chaikin(line, 2), 5);
        const V2 shore = back && back < line.size() ? line[back] : V2{1e9, 1e9};   // le premier point au sol
        bool landed = !back;
        for (size_t i = 0; i < soft.size(); ++i) {
            const V2 p = soft[i];
            const size_t g = ground.near(p);
            landed = landed || dist(p, shore) < 6;
            const bool beneath = landed && hangs(p.x, p.y);
            double floor = beneath ? low.cubic(p.x, p.y) : ground.linear(p.x, p.y);
            if (keep_[g]) floor = dmax(floor, double(flow.filled[g]) + 0.10);
            z = dmin(z, dmax(floor - 0.15, -0.2));
            if (double(i) * 5 >= pool) r.dug = dmax(r.dug, floor - z);
            r.pts.push_back({p.x, p.y, z});
            r.width.push_back(float(width(double(i) / double(soft.size()))));
            r.beneath.push_back(beneath);
        }
        return r;
    };
    // Suit la pente depuis le nœud `k` jusqu'à ce qu'une autre eau ou un exutoire l'absorbe.
    const auto follow = [&](int32_t k, std::vector<V2>& line, std::vector<float>* area) {
        for (; k >= 0; k = flow.down[size_t(k)]) {
            line.push_back(ground.node(size_t(k)));
            if (area) area->push_back(flow.area[size_t(k)]);
            if (seen[size_t(k)] || sink[size_t(k)]) break;
            seen[size_t(k)] = 1;
        }
    };
    // Les cascades voulues d'abord : elles suivent un sillon de la carapace, sautent du rebord, puis descendent où l'eau descend.
    for (auto& s : recipe.hull.rim.streams) {
        const Rim& rim = recipe.hull.rim;
        const uint32_t rs = recipe.hull.seed;
        const double lip = rim.spot(rim.gully(s.notch, 0, rs), rs).lip, edge = lip > 6 ? 1 - lip : 1.5;  // un mètre avant le vide
        River r;
        double z = 1e9;
        for (double d = s.from; ; d = dmax(edge, d - 4)) {
            const V2 p = rim.gully(s.notch, d, rs);
            const double floor = shaped(p.x, p.y, false);
            z = dmin(z - 0.03, floor - 0.1);
            r.dug = dmax(r.dug, floor - z);
            r.pts.push_back({p.x, p.y, z});
            r.width.push_back(float(s.width * mix(0.5, 1, smooth(0, 0.6, (s.from - d) / (s.from - edge)))));
            seen[ground.near(p)] = 1;
            if (d <= edge) break;
        }
        Fall f;
        f.id = s.id; f.name = s.name; f.width = s.fall; f.top = r.pts.back();
        f.dir = unit_of(rim.gully(s.notch, edge - 3, rs) - rim.gully(s.notch, edge + 5, rs));
        // L'eau quitte le bord à trois mètres par seconde. Une paroi plus raide que 50 degrés ne l'arrête pas : elle y ruisselle.
        const double dt = 0.04;
        double x = 0, fall_z = f.top.z, across = 3.2, down = 0;
        const auto floor_at = [&](double d) { return dmax(0, shaped(f.top.x + f.dir.x * d, f.top.y + f.dir.y * d, false)); };
        f.path.push_back(f.top);
        for (;;) {
            x += across * dt; down += 9.81 * dt; fall_z -= down * dt;
            const double floor = floor_at(x);
            const bool touch = x > 3 && fall_z <= floor;
            const double steep = touch ? (floor - floor_at(x + 2)) / 2 : 9;
            if (touch) { fall_z = floor; down = steep * across; }
            const bool ends = steep < 1.2 || fall_z <= 0;
            if (ends || f.path.back().z - fall_z > 4) f.path.push_back({f.top.x + f.dir.x * x, f.top.y + f.dir.y * x, fall_z});
            if (ends) break;
        }
        f.foot = f.path.back().z;
        f.sea = f.foot < 0.6;
        rivers.push_back(r);
        if (!f.sea) {
            std::vector<V2> line;
            int32_t k = int32_t(ground.near({f.path.back().x, f.path.back().y}));
            // L'eau tombe parfois sur l'épaule du Titan : elle en dévale le dos par la plus grande pente, jusqu'au sol.
            while (hung(size_t(k))) {
                line.push_back(ground.node(size_t(k)));
                int32_t next = -1;
                double best = 0;
                const int i = int(k % kN), j = int(k / kN);
                for (int d = 0; d < 8; ++d) if (ground.in(i + kDx[d], j + kDy[d])) {
                    const int32_t m = int32_t((j + kDy[d]) * kN + i + kDx[d]);
                    const double fall = (double(ground.v[size_t(k)]) - ground.v[size_t(m)]) / kDl[d];
                    if (fall > best) { best = fall; next = m; }
                }
                if (next < 0) { error += "la cascade " + s.id + " tombe dans un creux du Titan\n"; break; }
                k = next;
            }
            const size_t back = line.size();
            follow(k, line, nullptr);
            const River out = lay(line, back, f.foot, 40, [&](double) { return 0.8 * s.width; });
            if (out.pts.size() > 3) rivers.push_back(out);
        }
        falls.push_back(f);
    }
    for (size_t k = 0; k < ground.v.size(); ++k) if (flow.area[k] >= kSpring && flow.down[k] >= 0) fed[size_t(flow.down[k])] = 1;
    for (int32_t start : flow.order) {
        if (flow.area[size_t(start)] < kSpring || fed[size_t(start)] || bed.v[size_t(start)] <= 0) continue;
        std::vector<V2> line;
        std::vector<float> area;
        follow(start, line, &area);
        if (line.size() < 14) continue;
        rivers.push_back(lay(line, 0, 1e9, 0, [&](double t) { return clamp(1.6 + 2.1 * std::sqrt(area[size_t(t * double(area.size() - 1))] / kSpring), 2, 9); }));
    }
    // Sous un surplomb, le lit se creuse dans la nappe du dessous ; au-dessus, rien ne change.
    for (auto& r : rivers) for (size_t i = 0; i < r.beneath.size(); ++i) if (r.beneath[i]) {
        const V3 p = r.pts[i];
        const double half = 0.5 * r.width[i];
        const int ci = int((p.x + 2016) / kCell), cj = int((p.y + 2016) / kCell);
        for (int j = cj - 3; j <= cj + 4; ++j) for (int q = ci - 3; q <= ci + 4; ++q) if (low.in(q, j)) {
            const size_t m = size_t(j) * kN + size_t(q);
            const V2 at = low.node(m);
            if (hung(m)) low.v[m] = float(dmin(low.v[m], mix(p.z - 0.8, double(low.v[m]), smooth(half + 1, half + 7, dist(at, {p.x, p.y})))));
        }
    }
    for (auto& r : rivers) for (size_t i = 0; i + 1 < r.pts.size(); ++i) {
        if (!r.beneath.empty() && r.beneath[i] && r.beneath[i + 1]) continue;
        const V3 a = r.pts[i], b = r.pts[i + 1];
        stamp_segment(river_d, {a.x, a.y}, {b.x, b.y}, 26, [&](size_t m, double t) { river_z.v[m] = float(mix(a.z, b.z, t)); river_w.v[m] = float(mix(r.width[i], r.width[i + 1], t)); });
    }
    std::vector<Strip> strips;
    for (auto& r : rivers) for (size_t i = 0; i + 1 < r.pts.size(); ++i) if (r.beneath.empty() || !r.beneath[i] || !r.beneath[i + 1]) strips.push_back({r.pts[i], r.pts[i + 1], r.width[i], r.width[i + 1]});
    river_strips_.build(strips, 12);
    // Humidité : rives, lacs, creux et embruns.
    wet = Grid<float>(kN, kCell);
    for (size_t k = 0; k < wet.v.size(); ++k) {
        const V2 p = wet.node(k);
        double w = 0.30 + 0.22 * noise(p.x / 210, p.y / 210, s32(501)) + 0.12 * dmin(3, dlog(1 + flow.area[k] / 900)) / 3;
        w += 0.55 * (1 - smooth(4, 60, river_d.v[k])) + 0.25 * (1 - smooth(0, 90, -coast.v[k]));
        if (keep_[k]) w += 0.3;
        wet.v[k] = float(sat(w - 0.22 * smooth(260, 520, ground.v[k])));
    }
}

// ---------------------------------------------------------------------------------------------- chemins

void World::stage_roads() {
    road_d = Grid<float>(kN, kCell, float(kFar));
    road_z = Grid<float>(kN, kCell);
    const size_t total = size_t(kZ) * kZ;
    std::vector<float> h(total);
    std::vector<uint8_t> blocked(total, 0), paved(total, 0);
    for (size_t k = 0; k < total; ++k) {
        const V2 p = zone.node(k);
        h[k] = float(shaped(p.x, p.y, false));
        const size_t g = ground.near(p);
        if (h[k] < 0.9 || rift.v[g] < kRiftHalf + 9) blocked[k] = 1;
        if (keep_[g] && flow.filled[g] - ground.v[g] > 0.2f) blocked[k] = 1;
    }
    auto locate = [&](const std::string& id, bool inside, V2& p) {
        for (auto& q : places) if (q.id == id) { p = q.p; return true; }
        for (auto& g : gates) if (g.id == id) { p = inside ? g.b : g.a; return true; }
        return false;
    };
    // Deux seuils de la même zone entre joueurs : le chemin les relie par l'intérieur, sans jamais en sortir.
    auto shared_zone = [&](const Recipe::Link& l) {
        const Gate *a = nullptr, *b = nullptr;
        for (auto& g : gates) { if (g.id == l.from) a = &g; if (g.id == l.to) b = &g; }
        return a && b && a->zone == b->zone ? recipe.zone_index(a->zone) : -1;
    };
    // Les abords des lieux et des seuils restent ouverts même s'ils touchent un obstacle.
    auto open_around = [&](V2 p, double r) {
        for (size_t k = 0; k < total; ++k) if (blocked[k] && dist(zone.node(k), p) < r && rift.v[ground.near(zone.node(k))] > kRiftHalf + 4) blocked[k] = 0;
    };
    for (auto& g : gates) { open_around(g.a, 20); if (g.kind == "bridge") open_around(g.b, 20); }
    for (auto& q : places) open_around(q.p, q.r + 8);

    std::vector<double> cost(total);
    std::vector<int32_t> from(total);
    struct Node { double f; uint32_t k; };
    auto later = [](const Node& a, const Node& b) { return a.f != b.f ? a.f > b.f : a.k > b.k; };
    using Queue = std::priority_queue<Node, std::vector<Node>, decltype(later)>;
    // Seize directions, dans l'ordre des angles : les huit voisins et les sauts de cavalier.
    static const int ox[16] = {1, 2, 1, 1, 0, -1, -1, -2, -1, -2, -1, -1, 0, 1, 1, 2}, oy[16] = {0, 1, 1, 2, 1, 2, 1, 1, 0, -1, -1, -2, -1, -2, -1, -1};
    // Coût d'un pas, ou négatif s'il est interdit.
    int inner = -1, ring = -1;
    auto step_cost = [&](uint32_t k, int d, bool main, uint32_t& m) {
        const int i = int(k) % kZ, j = int(k) / kZ, x = i + ox[d], y = j + oy[d];
        if (!zone.in(x, y)) return -1.0;
        m = uint32_t(y * kZ + x);
        if (blocked[m]) return -1.0;
        const bool leap = (d & 1) != 0;
        if (leap && (blocked[size_t(j + oy[d] / 2) * kZ + size_t(i + ox[d] / 2)] || blocked[size_t(y - oy[d] / 2) * kZ + size_t(x - ox[d] / 2)])) return -1.0;
        const double run = 8 * hypot2(ox[d], oy[d]), grade = dabs(double(h[m]) - h[k]) / run;
        if (grade > (main ? kMainGrade : kTrailGrade)) return -1.0;
        const uint8_t zi = zone.v[m];
        if (inner >= 0 ? zi != inner : zi != kNoZone && recipe.zones[zi].risk == Risk::Pvp) return -1.0;  // une zone entre joueurs ne se traverse pas
        if (zi != kNoZone && zi != ring && recipe.zones[zi].risk == Risk::Arena) return -1.0;    // une arène non plus, sauf pour s'y rendre
        double step = run * (1 + 0.75 * sq(grade / 0.13) + 60 * sq(dmax(0, grade - 0.4)));
        // Un versant raide se longe mal.
        const V2 p = zone.node(size_t(m));
        const double across = hypot2(ground.linear(p.x + 6, p.y) - ground.linear(p.x - 6, p.y), ground.linear(p.x, p.y + 6) - ground.linear(p.x, p.y - 6)) / 12;
        step *= 1 + 0.9 * dmin(4, across * across * 4);
        if (main && zi != kNoZone && recipe.zones[zi].risk == Risk::Frontier) step *= 2.2;
        if (river_d.nearest(p) < 6) step += 22;
        return paved[m] ? step * 0.55 : step;
    };
    for (int pass = 0; pass < 2; ++pass) for (auto& link : recipe.links) {
        if (link.main != (pass == 0)) continue;
        V2 a, b;
        inner = shared_zone(link);
        if (!locate(link.from, inner >= 0, a) || !locate(link.to, inner >= 0, b)) continue;
        const double limit = link.main ? 0.54 : 0.80;
        std::vector<V2> soft;
        ring = -1;
        for (auto& q : places) if ((q.id == link.from || q.id == link.to) && recipe.zones[size_t(recipe.zone_index(q.zone))].risk == Risk::Arena) ring = recipe.zone_index(q.zone);
        if (!link.via.empty()) {
            // Tracé voulu, point par point. Il ne cherche pas sa route, mais il ne traverse jamais une zone de combat.
            std::vector<V2> line{a};
            for (auto& q : link.via) line.push_back({q.x, q.y});
            line.push_back(b);
            soft = resample(chaikin(line, 3), 4);
            bool fight = false;
            for (auto& q : soft) { const uint8_t zi = zone.nearest(q); fight = fight || (zi != kNoZone && zi != ring && (recipe.zones[zi].risk == Risk::Pvp || recipe.zones[zi].risk == Risk::Arena)); }
            if (fight) { error += "le tracé de " + link.from + " à " + link.to + " traverse une zone de combat\n"; continue; }
        } else {
        const uint32_t start = uint32_t(zone.near(a)), goal = uint32_t(zone.near(b));
        const V2 gp = zone.node(size_t(goal));
        std::fill(cost.begin(), cost.end(), 1e18);
        std::fill(from.begin(), from.end(), -1);
        Queue q(later);
        cost[start] = 0;
        q.push({0, start});
        bool ok = false;
        while (!q.empty()) {
            const Node cur = q.top();
            q.pop();
            if (cur.f > cost[cur.k] + 0.5 * dist(zone.node(size_t(cur.k)), gp) + 1e-6) continue;
            if (cur.k == goal) { ok = true; break; }
            for (int d = 0; d < 16; ++d) {
                uint32_t m = 0;
                const double s = step_cost(cur.k, d, link.main, m);
                if (s < 0 || cost[cur.k] + s >= cost[m]) continue;
                cost[m] = cost[cur.k] + s; from[m] = int32_t(cur.k);
                q.push({cost[m] + 0.5 * dist(zone.node(size_t(m)), gp), m});
            }
        }
        if (!ok) { error += "aucun chemin de " + link.from + " à " + link.to + "\n"; continue; }
        // Second passage dans un couloir de 90 m, où tourner coûte : de longues rampes au lieu de lacets serrés.
        std::vector<int32_t> slot(total, -1);
        std::vector<uint32_t> hall;
        for (int32_t k = int32_t(goal); k >= 0; k = from[size_t(k)]) for (int y = -11; y <= 11; ++y) for (int x = -11; x <= 11; ++x) {
            const int i = k % kZ + x, j = k / kZ + y;
            if (x * x + y * y > 125 || !zone.in(i, j)) continue;
            const size_t m = size_t(j) * kZ + size_t(i);
            if (slot[m] < 0 && !blocked[m]) { slot[m] = int32_t(hall.size()); hall.push_back(uint32_t(m)); }
        }
        std::vector<double> turn_cost(hall.size() * 16, 1e18);
        std::vector<int32_t> turn_from(hall.size() * 16, -1);
        Queue t(later);
        for (int d = 0; d < 16; ++d) { turn_cost[size_t(slot[start]) * 16 + size_t(d)] = 0; t.push({0, uint32_t(slot[start]) * 16 + uint32_t(d)}); }
        int32_t last = -1;
        while (!t.empty()) {
            const Node cur = t.top();
            t.pop();
            const uint32_t k = hall[cur.k / 16];
            const int facing = int(cur.k % 16);
            if (cur.f > turn_cost[cur.k] + 0.5 * dist(zone.node(size_t(k)), gp) + 1e-6) continue;
            if (k == goal) { last = int32_t(cur.k); break; }
            for (int d = 0; d < 16; ++d) {
                int bend = (d - facing + 16) % 16;
                if (bend > 8) bend = 16 - bend;
                if (bend > 6) continue;
                uint32_t m = 0;
                double s = step_cost(k, d, link.main, m);
                if (s < 0 || slot[m] < 0) continue;
                s += turn_cost[cur.k] + 3.2 * bend * bend;
                const size_t n = size_t(slot[m]) * 16 + size_t(d);
                if (s >= turn_cost[n]) continue;
                turn_cost[n] = s; turn_from[n] = int32_t(cur.k);
                t.push({s + 0.5 * dist(zone.node(size_t(m)), gp), uint32_t(n)});
            }
        }
        std::vector<V2> line;
        if (last >= 0) for (int32_t k = last; k >= 0; k = turn_from[size_t(k)]) { const uint32_t n = hall[size_t(k) / 16]; line.push_back(zone.node(size_t(n))); paved[n] = 1; }
        else for (int32_t k = int32_t(goal); k >= 0; k = from[size_t(k)]) { line.push_back(zone.node(size_t(k))); paved[size_t(k)] = 1; }
        std::reverse(line.begin(), line.end());
        line.front() = a; line.back() = b;
        soft = resample(chaikin(line, 2), 4);
        // Adoucir le tracé sans raboter les lacets : un point ne bouge pas si la pente y dépasserait la limite.
        for (int round = 0; round < 24; ++round) for (size_t i = 1; i + 1 < soft.size(); ++i) {
            const V2 want = soft[i] * 0.4 + (soft[i - 1] + soft[i + 1]) * 0.3;
            if (blocked[zone.near(want)]) continue;
            const double here = ground.linear(want.x, want.y);
            bool steep = false;
            for (size_t n : {i < 3 ? 0 : i - 3, std::min(soft.size() - 1, i + 3)}) steep = steep || dabs(ground.linear(soft[n].x, soft[n].y) - here) > 0.92 * limit * dist(soft[n], want);
            if (!steep || dist(want, soft[i]) < 0.02) soft[i] = want;
        }
        soft = resample(soft, 4);
        }
        // Là où un chemin rejoint un tracé existant, il l'épouse exactement : une seule chaussée, une seule altitude.
        std::vector<uint8_t> fixed(soft.size(), 0);
        std::vector<double> z(soft.size());
        for (size_t i = 0; i < soft.size(); ++i) {
            z[i] = shaped(soft[i].x, soft[i].y, false);
        }
        // Entre deux points dont l'altitude est voulue, le tracé la suit : c'est ce qui fait passer une rue en viaduc.
        for (size_t v = 0, at = 0, last = 0; v < link.via.size(); ++v) {
            size_t near = at;
            for (size_t i = at; i < soft.size(); ++i) if (dist(soft[i], {link.via[v].x, link.via[v].y}) < dist(soft[near], {link.via[v].x, link.via[v].y})) near = i;
            if (v && link.via[v].z > -1e8 && link.via[v - 1].z > -1e8) for (size_t i = last; i <= near; ++i) z[i] = near > last ? mix(link.via[v - 1].z, link.via[v].z, double(i - last) / double(near - last)) : link.via[v].z;
            last = at = near;
        }
        for (size_t i = 0; i < soft.size(); ++i) {
            if (road_d.linear(soft[i].x, soft[i].y) > 7) continue;
            double best = 6.5;
            V2 foot = soft[i];
            for (auto& o : paths) for (size_t n = 0; n + 1 < o.pts.size(); ++n) {
                const V2 u{o.pts[n].x, o.pts[n].y}, v{o.pts[n + 1].x, o.pts[n + 1].y};
                if (dabs(u.x - soft[i].x) > 12 || dabs(u.y - soft[i].y) > 12) continue;
                double w;
                const double d = seg_dist(soft[i], u, v, &w);
                if (d < best) { best = d; foot = u + (v - u) * w; z[i] = mix(o.pts[n].z, o.pts[n + 1].z, w); fixed[i] = 1; }
            }
            soft[i] = foot;
        }
        size_t kept = 1;  // l'accrochage peut tasser des points : on garde au moins 2 m entre deux
        for (size_t i = 1; i < soft.size(); ++i) {
            const bool end = i + 1 == soft.size();
            if (dist(soft[i], soft[kept - 1]) < 2 && (!end || kept < 2)) continue;
            if (end && kept > 1 && dist(soft[i], soft[kept - 1]) < 2) --kept;
            soft[kept] = soft[i]; z[kept] = z[i]; fixed[kept] = fixed[i];
            ++kept;
        }
        soft.resize(kept); z.resize(kept); fixed.resize(kept);
        Path r;
        r.id = link.id;
        r.from = link.from; r.to = link.to; r.main = link.main; r.migrates = link.migrates; r.inside = inner >= 0; r.width = link.width; r.stone = link.stone;
        // Profil en long. Un tronçon déjà tracé garde son altitude ; le reste est adouci, puis ramené sous la pente permise.
        fixed.front() = fixed.back() = 1;
        for (int round = 0; round < 12; ++round) {
            std::vector<double> s = z;
            for (size_t i = 1; i + 1 < z.size(); ++i) if (!fixed[i]) s[i] = 0.25 * z[i - 1] + 0.5 * z[i] + 0.25 * z[i + 1];
            z.swap(s);
        }
        for (int round = 0; round < 3000; ++round) {
            double worst = 0;
            for (size_t i = 0; i + 1 < z.size(); ++i) {
                const double span = limit * dmax(1, dist(soft[i], soft[i + 1])), gap = z[i + 1] - z[i], over = dabs(gap) - span;
                if (over <= 0 || (fixed[i] && fixed[i + 1])) continue;
                worst = dmax(worst, over);
                const double push = gap > 0 ? over : -over;
                if (fixed[i]) z[i + 1] -= push;
                else if (fixed[i + 1]) z[i] += push;
                else { z[i] += push / 2; z[i + 1] -= push / 2; }
            }
            if (worst < 0.01) break;
        }
        for (size_t i = 0; i < soft.size(); ++i) {
            r.pts.push_back({soft[i].x, soft[i].y, z[i]});
            if (i) { r.length += dist(soft[i], soft[i - 1]); r.climb += dabs(z[i] - z[i - 1]); }
        }
        // Un tracé voulu change le sol : les chemins suivants le voient tel qu'il sera.
        if (!link.via.empty()) for (auto& q : r.pts) { const size_t k = zone.near({q.x, q.y}); h[k] = float(q.z); blocked[k] = 0; paved[k] = 1; }
        for (size_t i = 0; i + 1 < r.pts.size(); ++i) {
            const V3 p0 = r.pts[i], p1 = r.pts[i + 1];
            if (fixed[i] && fixed[i + 1] && i > 0 && i + 2 < r.pts.size()) continue;
            stamp_segment(road_d, {p0.x, p0.y}, {p1.x, p1.y}, 20, [&](size_t m, double t) { road_z.v[m] = float(mix(p0.z, p1.z, t)); });
        }
        paths.push_back(r);
    }
    std::vector<Strip> strips;
    std::vector<Strip> streets;
    for (auto& r : paths) for (size_t i = 0; i + 1 < r.pts.size(); ++i) (r.stone ? streets : strips).push_back({r.pts[i], r.pts[i + 1], float(r.width), float(r.width)});
    road_strips_.build(strips, 11);
    street_strips_.build(streets, 15);
    // Les grandes routes sont sûres (GDD, section 6) : leur bas-côté rejoint les Sentiers d'Ambre.
    const int amber = recipe.zone_index("amber_paths");
    if (amber >= 0) for (auto& r : paths) if (r.main) for (auto& pt : r.pts) {
        const int r8 = 4;
        const int ci = zone.snap(pt.x), cj = zone.snap(pt.y);
        for (int j = cj - r8; j <= cj + r8; ++j) for (int i = ci - r8; i <= ci + r8; ++i) {
            if (!zone.in(i, j) || dist(zone.node(i, j), {pt.x, pt.y}) > 30) continue;
            uint8_t& z = zone.at(i, j);
            if (z != kNoZone && recipe.zones[z].risk == Risk::Frontier) z = uint8_t(amber);
        }
    }
}

// ---------------------------------------------------------------------------------------------- sol fini et circulation

void World::refresh_ground(int i0, int j0, int i1, int j1) {
    for (int j = j0; j <= j1; ++j) for (int i = i0; i <= i1; ++i) ground.at(i, j) = float(shaped(ground.pos(i), ground.pos(j), true));
    for (int j = std::max(0, j0 - 1); j <= std::min(kN - 1, j1 + 1); ++j) for (int i = std::max(0, i0 - 1); i <= std::min(kN - 1, i1 + 1); ++i) {
        const size_t k = size_t(j) * kN + size_t(i);
        const double h = ground.v[k];
        const double gx = (ground.at(i + 1 < kN ? i + 1 : i, j) - ground.at(i ? i - 1 : i, j)) / 8.0;
        const double gy = (ground.at(i, j + 1 < kN ? j + 1 : j) - ground.at(i, j ? j - 1 : j)) / 8.0;
        const bool steep = gx * gx + gy * gy > 0.98 * 0.98;  // 44,4 degrés : limite de marche par défaut d'Unreal
        uint8_t f = 0;
        if (rift.v[k] < kRiftHalf - 2) f = kVoid;
        else if (keep_[k] && flow.filled[k] - h > 0.9) f = kLake;
        else if (road_d.v[k] < 3 && h > recipe.tide_low + 0.25) f = kWalkLand;  // la chaussée est plate en travers
        else if (h > recipe.tide_high) f = steep ? kSteep : kWalkLand;
        else if (h > recipe.tide_low + 0.25) f = steep ? kSteep : kWalkTidal;
        else f = kDeep;
        walk.v[k] = f;
    }
}

void World::stage_ground() {
    walk = Grid<uint8_t>(kN, kCell);
    refresh_ground(0, 0, kN - 1, kN - 1);
    span_crossings();
}

// Passerelles : partout où le sol manque sous un chemin, un tablier relie les deux rives.
// Quand le chemin tourne au-dessus du vide, la passerelle se plie en plusieurs travées droites.
static bool share_deck(Crossing& o, const Crossing& c) {
    const V2 a{o.a.x, o.a.y}, b{o.b.x, o.b.y}, dir = unit_of(b - a), side{-dir.y, dir.x};
    const V2 p{c.a.x, c.a.y}, q{c.b.x, c.b.y};
    if (o.stone != c.stone) return false;
    if (dabs(dot(p - a, side)) > 1.5 || dabs(dot(q - a, side)) > 1.5) return false;
    const double l = dist(a, b), s = dot(p - a, dir), t = dot(q - a, dir);
    if (dmax(s, t) < 1.5 || dmin(s, t) > l - 1.5 || dabs(s - t) < 0.7 * dist(p, q)) return false;
    const V3 low = s < t ? c.a : c.b, high = s < t ? c.b : c.a;
    if (dmin(s, t) < -0.5) o.a = low;
    if (dmax(s, t) > l + 0.5) o.b = high;
    o.width = dmax(o.width, c.width);
    return true;
}

void World::span_crossings() {
    // Les ponts des seuils : une seule portée, d'une lèvre du gouffre à l'autre.
    for (auto& g : gates) if (g.kind == "bridge") {
        const V2 dir = unit_of(g.b - g.a), a = g.a + dir * kGateLanding, b = g.b - dir * kGateLanding;
        Crossing c;
        c.a = {a.x, a.y, g.za + 0.1}; c.b = {b.x, b.y, g.zb + 0.1}; c.width = 4.6;
        crossings.push_back(c);
    }
    std::vector<std::pair<size_t, size_t>> spans;
    for (auto& path : paths) for (size_t i = 1; i + 1 < path.pts.size(); ++i) {
        const auto gap = [&](size_t k) { return path.pts[k].z - height(path.pts[k].x, path.pts[k].y); };
        if (gap(i) < 0.35) continue;
        size_t j = i, h = i - 1;
                // Le tablier va jusqu'aux points où le chemin touche vraiment le sol.
        while (h > 0 && gap(h) > 0.15) --h;
        while (j + 1 < path.pts.size() && gap(j) > 0.15) ++j;
        const auto flat = [&](size_t k) { return V2{path.pts[k].x, path.pts[k].y}; };
        spans.assign(1, {h, j});
        while (!spans.empty()) {
            const size_t a = spans.back().first, b = spans.back().second;
            spans.pop_back();
            size_t elbow = 0;
            double worst = 1.2;
            for (size_t k = a + 1; k < b; ++k) {
                const double d = seg_dist(flat(k), flat(a), flat(b));
                if (d > worst) { worst = d; elbow = k; }
            }
            if (elbow) { spans.push_back({elbow, b}); spans.push_back({a, elbow}); continue; }
            Crossing c;
            c.a = path.pts[a]; c.b = path.pts[b]; c.width = path.width; c.stone = path.stone;
            bool known = false;  // deux chemins confondus partagent leur passerelle, au besoin prolongée
            for (auto& o : crossings) known = known || share_deck(o, c);
            if (!known) crossings.push_back(c);
        }
        i = j;
    }
    hang_rails();
    for (auto& c : crossings) if (c.stone) sink_piers(c);
}

// Un viaduc descend ses piles jusqu'au sol, ou au fond de l'eau. Plus il est haut, plus ses arches sont larges.
void World::sink_piers(Crossing& c) const {
    const V2 a{c.a.x, c.a.y}, b{c.b.x, c.b.y}, dir = unit_of(b - a), side{-dir.y, dir.x};
    const double l = dist(a, b);
    double tall = 0;
    for (double t = 0; t <= 1; t += 0.05) { const V2 p = a + (b - a) * t; tall = dmax(tall, mix(c.a.z, c.b.z, t) - height(p.x, p.y)); }
    const int bays = std::max(1, int(l / clamp(0.62 * tall, 7, 21) + 0.5));
    c.piers.clear();
    for (int i = 0; i <= bays; ++i) {
        const V2 p = a + (b - a) * (double(i) / bays);
        double foot = 1e9;
        for (double u : {-1.0, 0.0, 1.0}) for (double v : {-0.45, 0.45}) { const V2 q = p + dir * (1.6 * u) + side * (c.width * v); foot = dmin(foot, height(q.x, q.y)); }
        c.piers.push_back({p.x, p.y, dmax(foot, -12) - 1.2});
    }
}

// Un garde-corps s'interrompt là où une autre passerelle débouche.
void World::hang_rails() {
    for (size_t i = 0; i < crossings.size(); ++i) {
        Crossing& c = crossings[i];
        c.rails.clear();
        const V2 a{c.a.x, c.a.y}, b{c.b.x, c.b.y}, dir = unit_of(b - a), side{-dir.y, dir.x};
        const double l = dist(a, b);
        const int n = std::max(1, int(l / 0.5 + 0.5));
        std::vector<std::pair<V3, V3>> lanes;  // les chemins qui passent de biais tout près
        for (auto& path : paths) for (size_t k = 0; k + 1 < path.pts.size(); ++k) {
            const V2 u{path.pts[k].x, path.pts[k].y}, v{path.pts[k + 1].x, path.pts[k + 1].y};
            if (dist(u, (a + b) * 0.5) < l / 2 + 14 && dabs(dot(unit_of(v - u), side)) > 0.4) lanes.push_back({path.pts[k], path.pts[k + 1]});
        }
        for (int s = -1; s <= 1; s += 2) {
            int first = -1;
            for (int k = 0; k <= n; ++k) {
                bool open = k == n;
                const V2 p = a + dir * (l * (k + 0.5) / n) + side * (s * c.width / 2);
                const double z = mix(c.a.z, c.b.z, (k + 0.5) / n);
                for (size_t m = 0; m < crossings.size() && !open; ++m) {
                    if (m == i) continue;
                    const Crossing& o = crossings[m];
                    const V2 u{o.a.x, o.a.y}, v{o.b.x, o.b.y}, to = unit_of(v - u);
                    const double along = dot(p - u, to), off = dabs(dot(p - u, {-to.y, to.x})), lo = dist(u, v);
                    open = along > -0.8 && along < lo + 0.8 && off < o.width / 2 + 0.3 && dabs(mix(o.a.z, o.b.z, along / lo) - z) < 1.6;
                }
                for (size_t m = 0; m < lanes.size() && !open; ++m) {
                    double t = 0;
                    const double off = seg_dist(p, {lanes[m].first.x, lanes[m].first.y}, {lanes[m].second.x, lanes[m].second.y}, &t);
                    open = off < 1.5 && dabs(mix(lanes[m].first.z, lanes[m].second.z, t) - z) < 1.6;
                }
                if (!open && first < 0) first = k;
                if (open && first >= 0) { if (k - first >= 3) c.rails.push_back({l * first / n, l * k / n, s}); first = -1; }
            }
        }
    }
}

void World::measure_ground() {
    for (auto& z : recipe.zones) z.area = z.walkable = 0;
    for (size_t k = 0; k < zone.v.size(); ++k) {
        if (zone.v[k] == kNoZone) continue;
        Zone& z = recipe.zones[zone.v[k]];
        z.area += 64;
        if (walk.nearest(zone.node(k)) & (kWalkLand | kWalkTidal)) z.walkable += 64;
    }
}

}  // namespace aelyra::world
