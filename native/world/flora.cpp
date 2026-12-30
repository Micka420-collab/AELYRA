#include "flora.h"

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

}  // namespace

// ---------------------------------------------------------------------------------------------- données

bool Flora::load(const Json& table, const Recipe& recipe, std::string& error) {
    for (auto& s : table["species"].items) {
        PlantSpec p;
        p.id = s["id"].str(); p.name = s["name"].str(); p.bark = s["bark"].str();
        const std::string& layer = s["layer"].str();
        p.layer = layer == "tree" ? Layer::Tree : layer == "shrub" ? Layer::Shrub : layer == "rock" ? Layer::Rock : Layer::Ground;
        p.spacing = s["spacing_m"].num(8);
        auto pair = [&](const char* k, double& a, double& b) { if (s[k].items.size() == 2) { a = s[k].items[0].num(); b = s[k].items[1].num(); } };
        pair("scale", p.scale_lo, p.scale_hi); pair("wet", p.wet_lo, p.wet_hi); pair("alt_m", p.alt_lo, p.alt_hi); pair("clump", p.clump, p.clump_bias);
        p.slope_max = s["slope_max"].num(0.8);
        for (size_t i = 0; i < 4 && i < s["leaves"].items.size(); ++i) p.leaves[i] = s["leaves"].items[i].str();
        for (size_t i = 0; i < 4 && i < s["fall"].items.size(); ++i) p.fall[i] = s["fall"].items[i].num();
        for (auto& z : recipe.zones) p.density.push_back(s["biomes"][z.biome].num());
        for (auto& b : s["biomes"].fields) {
            bool known = false;
            for (auto& z : recipe.zones) known = known || z.biome == b.first;
            if (!known) { error = "biome inconnu pour " + p.id + " : " + b.first; return false; }
        }
        const Json &shape = s["shape"], &leaf = s["leaf"];
        TreeShape& t = p.shape;
        t.crown = shape["crown"].str(); t.height = shape["height_m"].num(10); t.trunk = shape["trunk_m"].num(0.4); t.crown_from = shape["crown_from"].num(0.3);
        t.bend = shape["bend"].num(0.2); t.flare = shape["flare"].num(1.5); t.twigs = int(shape["twigs"].num(3)); t.pods = int(shape["pods"].num());
        for (size_t i = 0; i < 2; ++i) if (shape["branches"].items.size() == 2) {
            t.branches[i] = int(shape["branches"].items[i].num()); t.angle[i] = shape["angle"].items[i].num();
            t.ratio[i] = shape["ratio"].items[i].num(); t.droop[i] = shape["droop"].items[i].num();
        }
        p.leaf.form = leaf["form"].str(); p.leaf.width = leaf["width"].num(0.5); p.leaf.belly = leaf["belly"].num(0.5); p.leaf.notch = leaf["notch"].num();
        p.leaf.teeth = leaf["teeth"].num(); p.leaf.size = leaf["size_m"].num(0.8); p.leaf.lobes = int(leaf["lobes"].num());
        if (p.id.empty() || p.spacing < 0.8 || p.scale_lo <= 0 || p.scale_hi < p.scale_lo) { error = "plante refusée : " + p.id; return false; }
        species.push_back(p);
    }
    const Json& budget = table["budgets"];
    for (size_t i = 0; i < 3 && i < budget["lod_triangles"].items.size(); ++i) lod_budget[i] = int(budget["lod_triangles"].items[i].num());
    cell_budget = int(budget["max_trees_per_cell_128m"].num(220));
    for (auto& f : budget["profiles"].fields) profiles.push_back({f.first, f.second.num(1)});
    if (species.empty() || species.size() > 64) { error = "de 1 à 64 plantes"; return false; }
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
        guard({q.x, q.y}, k == Part::House ? 0.56 * hypot2(q.sx, q.sy) + trunk : 0.5 * dmax(q.sx, q.sy) + trunk);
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
        if (z < p.alt_lo || z > p.alt_hi || w.slope(x, y) > p.slope_max) continue;
        bool clash = false;
        for (auto& q : keep) if (dist(q.p, {x, y}) < q.r) { clash = true; break; }
        if (clash) continue;
        Seedling g;
        g.p.species = uint8_t(s); g.p.variant = uint8_t(rng.below(4)); g.p.x = float(x); g.p.y = float(y); g.p.yaw = float(rng.u() * kTau);
        const double size = rng.u();
        g.p.scale = float(mix(p.scale_lo, p.scale_hi, size * size));
        g.p.lean = float(0.1 * rng.u());
        g.p.z = float(z - (layer == Layer::Tree ? 0.12 : layer == Layer::Rock ? 0.22 * g.p.scale : 0.02));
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
        const int n = leaf.form == "needle" ? 3 : 11;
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
    const int trunk_sides = lod == 0 ? 9 : (lod == 1 ? 6 : 4), limb_sides = lod == 0 ? 5 : 3;
    std::vector<Bud> buds;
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
    const int budget = lod_budget[lod] - m.triangles();
    const std::vector<V2> outline = leaf_outline(s.leaf, key(seed, 641, si));
    const int leaf_tris = solid ? int(outline.size()) - 2 : 2;
    int wanted = int(buds.size()) * t.twigs;
    double grow = 1;
    if (!solid) {
        // Un bouquet montre une dizaine de petites feuilles : il est plus grand que la feuille seule, et il en faut davantage.
        const double full = 1.6 * double(buds.size()) * t.twigs;
        const int cap = lod == 0 ? 1000 : (lod == 1 ? 320 : 80);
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
