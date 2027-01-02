#include "anatomy.h"

namespace aelyra::world {
namespace {

double num_at(const Json& row, size_t i) { return i < row.items.size() ? row.items[i].num() : 0; }

// Distance signée au membre : cylindre effilé, négative à l'intérieur. `h` reçoit la hauteur du dos du membre.
double limb_dist(const Limb& limb, V2 p, double& h, double& along) {
    double best = 1e9;
    const int last = int(limb.path.size()) - 1;
    for (int i = 0; i < last; ++i) {
        const LimbPoint &a = limb.path[size_t(i)], &b = limb.path[size_t(i) + 1];
        double t;
        const double d = seg_dist(p, a.p, b.p, &t), k = t * t * (3 - 2 * t);
        const double r = mix(a.r, b.r, k), sd = d - r;
        if (sd < best) {
            best = sd;
            const double q = sat(1 - sq(d / r));
            h = mix(a.h, b.h, k) * std::sqrt(std::sqrt(q) * q);
            along = (i + t) / last;
        }
    }
    return best;
}

}  // namespace

bool Anatomy::load(const Json& j, std::string& error) {
    std::vector<SpinePoint> ctrl;
    for (auto& row : j["spine"].items) {
        if (row.items.size() != 5) { error = "anatomy.spine : [x, y, crête, largeur nord, largeur sud] attendu"; return false; }
        ctrl.push_back({{num_at(row, 0), num_at(row, 1)}, num_at(row, 2), num_at(row, 3), num_at(row, 4), 0, {}});
    }
    if (ctrl.size() < 4) { error = "anatomy.spine : au moins quatre points"; return false; }
    const int n = int(ctrl.size()), sub = 24;
    for (int i = 0; i + 1 < n; ++i) {
        const SpinePoint &a = ctrl[size_t(i ? i - 1 : 0)], &b = ctrl[size_t(i)], &c = ctrl[size_t(i) + 1], &d = ctrl[size_t(i + 2 < n ? i + 2 : n - 1)];
        for (int s = 0; s < sub + (i + 2 == n); ++s) {
            const double t = double(s) / sub;
            SpinePoint q;
            q.p = {catmull(a.p.x, b.p.x, c.p.x, d.p.x, t), catmull(a.p.y, b.p.y, c.p.y, d.p.y, t)};
            q.crest = catmull(a.crest, b.crest, c.crest, d.crest, t);
            q.north = dmax(10, catmull(a.north, b.north, c.north, d.north, t));
            q.south = dmax(10, catmull(a.south, b.south, c.south, d.south, t));
            spine.push_back(q);
        }
    }
    for (size_t i = 1; i < spine.size(); ++i) spine[i].arc = spine[i - 1].arc + dist(spine[i].p, spine[i - 1].p);
    for (size_t i = 0; i < spine.size(); ++i)
        spine[i].dir = unit_of(spine[i + 1 < spine.size() ? i + 1 : i].p - spine[i ? i - 1 : 0].p);
    arc_length = spine.back().arc;
    for (auto& row : j["limbs"].items) {
        Limb l;
        l.id = row["id"].str();
        l.claws = int(row["claws"].num());
        for (auto& p : row["path"].items) l.path.push_back({{num_at(p, 0), num_at(p, 1)}, num_at(p, 2), num_at(p, 3)});
        if (l.path.size() < 2) { error = "anatomy.limbs : deux points au moins pour " + l.id; return false; }
        limbs.push_back(l);
    }
    for (auto& row : j["carves"].items) {
        Carve c;
        c.id = row["id"].str();
        c.wall = row["wall"].num(1);
        c.lo = {1e9, 1e9}; c.hi = {-1e9, -1e9};
        for (auto& p : row["path"].items) {
            c.path.push_back({{num_at(p, 0), num_at(p, 1)}, num_at(p, 2), num_at(p, 3)});
            const V2 q = c.path.back().p;
            const double reach = c.path.back().w + 500 / dmax(0.3, c.wall);
            c.lo = {dmin(c.lo.x, q.x - reach), dmin(c.lo.y, q.y - reach)};
            c.hi = {dmax(c.hi.x, q.x + reach), dmax(c.hi.y, q.y + reach)};
        }
        if (c.path.size() < 2) { error = "anatomy.carves : deux points au moins pour " + c.id; return false; }
        carves.push_back(c);
    }
    for (auto& row : j["basins"].items)
        basins.push_back({row["id"].str(), {row["x"].num(), row["y"].num()}, row["r"].num(50), row["depth_m"].num(20), 1e9});
    for (auto& row : j["isles"].items) {
        const Isle i{{num_at(row, 0), num_at(row, 1)}, num_at(row, 2), num_at(row, 3), num_at(row, 4)};
        if (row.items.size() < 4 || row.items.size() > 5 || !(i.r >= 12 && i.r <= 400 && i.h >= 4 && i.h <= 600 && i.mesa >= 0 && i.mesa <= 1)) { error = "anatomy.isles : [x, y, rayon, hauteur] attendu, puis de 0 à 1 pour un sommet plat"; return false; }
        isles.push_back(i);
    }
    const Json &ribs = j["ribs"], &vert = j["vertebrae"], &plates = j["plates"];
    rib_count = int(ribs["count"].num()); rib_from = ribs["from"].num(0.2); rib_to = ribs["to"].num(0.8);
    rib_height = ribs["height_m"].num(); rib_sweep = ribs["sweep"].num();
    vertebra_count = int(vert["count"].num()); vertebra_height = vert["height_m"].num(); vertebra_width = dmax(20, vert["width_m"].num(90));
    plate_length = dmax(80, plates["length_m"].num(300)); plate_width = dmax(80, plates["width_m"].num(250)); plate_step = plates["step_m"].num();
    return true;
}

void Anatomy::settle_basins(uint32_t seed) {
    for (auto& b : basins) b.floor = 1e9;
    std::vector<double> floors;
    for (auto& b : basins) floors.push_back(sample_body(*this, seed, b.p).h - b.depth);
    for (size_t i = 0; i < basins.size(); ++i) basins[i].floor = floors[i];
}

BodySample sample_body(const Anatomy& a, uint32_t seed, V2 q) {
    BodySample out;
    // Déformation douce : aucun bord n'est tiré à la règle.
    const V2 p = {q.x + 46 * noise(q.x / 430, q.y / 430, seed + 11) + 15 * noise(q.x / 120, q.y / 120, seed + 12),
                  q.y + 46 * noise(q.x / 430, q.y / 430, seed + 13) + 15 * noise(q.x / 120, q.y / 120, seed + 14)};

    // Pied sur l'échine, recherche grossière puis fine.
    const int n = int(a.spine.size());
    int best = 0;
    double bd = 1e18;
    for (int i = 0; i < n; i += 6) { const double d = sq(p.x - a.spine[size_t(i)].p.x) + sq(p.y - a.spine[size_t(i)].p.y); if (d < bd) { bd = d; best = i; } }
    int seg = best;
    double st = 0, sd = 1e18;
    for (int i = best - 7 < 0 ? 0 : best - 7; i < best + 7 && i + 1 < n; ++i) {
        double t;
        const double d = seg_dist(p, a.spine[size_t(i)].p, a.spine[size_t(i) + 1].p, &t);
        if (d < sd) { sd = d; seg = i; st = t; }
    }
    const SpinePoint &s0 = a.spine[size_t(seg)], &s1 = a.spine[size_t(seg + 1 < n ? seg + 1 : seg)];
    const V2 foot = s0.p + (s1.p - s0.p) * st;
    const V2 dir = unit_of(s0.dir + (s1.dir - s0.dir) * st);
    const double side = cross(dir, p - foot) >= 0 ? 1 : -1;
    const double arc = mix(s0.arc, s1.arc, st), crest = mix(s0.crest, s1.crest, st);
    const double wn = mix(s0.north, s1.north, st), ws = mix(s0.south, s1.south, st);
    // Près de l'axe, les deux largeurs se fondent pour ne pas laisser de couture sur l'échine.
    const double width = side > 0 ? ws : wn;
    out.t = arc / a.arc_length;
    const double u = sd / width;
    out.u = u * side;

    // Un dos large où l'on marche, puis des versants raides, puis des flancs bas presque plats.
    double body = crest * (0.72 * dexp(-sq(dmax(0, u - 0.06) / 0.27)) + 0.28 * dmax(0, 1 - u * u));
    double coast = sd - width;

    // Côtes : crêtes qui descendent de l'échine et balaient vers la queue.
    if (a.rib_count > 0) {
        const double span = a.rib_to - a.rib_from;
        const double phase = (out.t - a.rib_from) / span * a.rib_count + a.rib_sweep * u + 0.12 * noise(arc / 300, side * 7.3, seed + 21);
        const double inside = smooth(-0.6, 0.4, phase) * (1 - smooth(a.rib_count - 0.4, a.rib_count + 0.6, phase));
        double s, c;
        sincos(phase * kPi, s, c);
        const double k = c * c;
        out.rib = inside * k * k * k * smooth(0.24, 0.46, u) * (1 - smooth(1.02, 1.2, u));
        body += a.rib_height * out.rib * (0.55 + 0.9 * u) * (1 - smooth(0.8, 1.08, u) * 0.75);
        coast -= 46 * out.rib;
    }
    // Plaques de carapace : cellules allongées, plus hautes au bord aval, séparées par des coutures.
    if (a.plate_step > 0) {
        const double px = arc / a.plate_length + 0.5 * (side > 0 ? 0 : 1) , py = sd * side / a.plate_width;
        const int ix = int(std::floor(px)), iy = int(std::floor(py));
        double f1 = 1e9, f2 = 1e9, cx = 0, cy = 0, c2x = 0, c2y = 0;
        for (int j = -1; j <= 1; ++j) for (int i = -1; i <= 1; ++i) {
            const uint32_t h = hash2(ix + i, iy + j, seed + 31);
            const double gx = ix + i + 0.5 + 0.30 * (double(h & 0xFFFF) / 32767.5 - 1) + 0.5 * ((iy + j) & 1), gy = iy + j + 0.5 + 0.26 * (double(h >> 16) / 32767.5 - 1);
            const double d = sq(px - gx) + sq(py - gy);
            if (d < f1) { f2 = f1; c2x = cx; c2y = cy; f1 = d; cx = gx; cy = gy; out.plate = h; }
            else if (d < f2) { f2 = d; c2x = gx; c2y = gy; }
        }
        const double gap = dmax(1e-6, hypot2((cx - c2x) * a.plate_length, (cy - c2y) * a.plate_width));
        out.seam = (f2 - f1) * 0.5 * sq(0.5 * (a.plate_length + a.plate_width)) / gap;
        const double on = (1 - smooth(0.62, 0.82, u)) * smooth(0.04, 0.14, out.t) * (1 - smooth(0.84, 0.92, out.t)) * smooth(60, 200, crest);
        // Comme des tuiles : chaque plaque recouvre la suivante, son bord aval surplombe.
        const double tilt = sat(0.5 + (dabs(py) - dabs(cy)) * 1.15), edge = dexp(-sq(out.seam / 10));
        body += on * (a.plate_step * (tilt - 0.4) + 7 * (1 - dmin(1, 2.2 * f1)) - 15 * edge);
        out.shell = on * sat(1.35 * tilt - 0.25 + edge);
        if (on < 0.05) out.seam = 1e9;
    }
    // Vertèbres : épines le long de la crête.
    if (a.vertebra_count > 0) {
        double s, c;
        const double phase = out.t * a.vertebra_count + 0.12 * noise(arc / 210, 3.7, seed + 41);
        sincos(phase * kPi, s, c);
        // Lame dorsale : large vue de côté, mince vue de face.
        const double blade = dmax(0, 1 - sd / a.vertebra_width), spike = c * c * std::sqrt(c * c) * blade * std::sqrt(blade);
        body += a.vertebra_height * spike * smooth(90, 330, crest);
        out.shell = dmax(out.shell, sat(spike * 2.4) * smooth(90, 330, crest));
    }

    double h = body, sdf = coast;
    for (auto& l : a.limbs) {
        double lh = 0, along = 0;
        double d = limb_dist(l, p, lh, along);
        // Griffes : quatre éperons au bout du membre.
        if (l.claws > 0 && along > 0.86) {
            const V2 tip = l.path.back().p, dirn = unit_of(tip - l.path[l.path.size() - 2].p);
            for (int c = 0; c < l.claws; ++c) {
                const double k = (c + 0.5) / l.claws * 2 - 1;
                const V2 base = tip + V2{-dirn.y, dirn.x} * (k * l.path.back().r * 0.86), end = base + dirn * (150 - 46 * dabs(k)) + V2{-dirn.y, dirn.x} * (k * 34);
                double t;
                const double cd = seg_dist(p, base, end, &t) - mix(27, 7, t);
                if (cd < 0) lh = dmax(lh, mix(20, 9, t) * std::sqrt(sat(-cd / 14)));
                d = smin(d, cd, 14);
            }
        }
        out.limb = dmax(out.limb, smooth(60, -60, d) * smooth(-120, 40, coast));
        h = -smin(-h, -lh, 70);
        sdf = smin(sdf, d, 190);
    }
    // Collines sur les flancs bas et les membres : sans elles, les prés seraient des plans inclinés.
    const double hills = 0.62 * fbm(p.x / 240, p.y / 240, seed + 71, 3) + 0.38 * (2 * ridged(p.x / 330, p.y / 330, seed + 72, 3) - 1);
    h = dmax(0, h + 30 * hills * smooth(20, 170, -sdf) * (1 - 0.72 * out.shell));
    out.coast = sdf;

    // Le bord : plages au sud, falaises au nord, puis le plateau sous-marin.
    const double cliffy = sat(0.5 + 0.9 * noise(p.x / 340, p.y / 340, seed + 51) - 0.42 * side * smooth(0.1, 0.5, dabs(out.u)));
    const double shore = -sdf;
    if (shore > 0) {
        const double rise = mix(shore * 0.075, 26 * smooth(0, 16, shore) + shore * 0.10, cliffy);
        h = mix(rise, h, smooth(10, 150, shore));
        h = dmax(h, dmin(rise, 3 + shore * 0.05));
    } else {
        h = -dmin(46, 0.055 * dmin(-shore, 60) + 0.16 * dmax(0, -shore - 60)) - 3.2 * cliffy * smooth(0, 14, -shore);
    }

    // Plis : vallées au fond plat dont l'altitude est donnée par la recette.
    for (auto& c : a.carves) {
        if (q.x < c.lo.x || q.y < c.lo.y || q.x > c.hi.x || q.y > c.hi.y) continue;
        double bestv = 1e9;
        for (size_t i = 0; i + 1 < c.path.size(); ++i) {
            double t;
            const double d = seg_dist(p, c.path[i].p, c.path[i + 1].p, &t);
            const double w = mix(c.path[i].w, c.path[i + 1].w, t), z = mix(c.path[i].z, c.path[i + 1].z, t), over = dmax(0, d - w);
            // La paroi se redresse avec la distance : le pli entaille le flanc sans raboter la crête.
            bestv = dmin(bestv, z + c.wall * over * (0.35 + 0.65 * smooth(0, 40, over)) * (1 + sq(over / 90)) + 2.0 * sq(dmin(1, d / dmax(1, w))));
        }
        h = smin(h, bestv, 16);
    }
    for (auto& b : a.basins) {
        const double d = dist(p, b.p);
        if (d < b.r * 2.2) h = smin(h, b.floor + 34 * sq(sq(d / b.r)), 6);
    }

    // Plaques dressées dans la mer : des parois en gradins, où la forêt s'accroche. Elles ignorent le rivage du corps.
    for (auto& i : a.isles) {
        const double far = dist(p, i.p);
        if (far > i.r * 1.7) continue;
        const double wave = i.r * 0.62, tall = smooth(20, 110, i.h);
        const double spur = ridged(p.x / (0.8 * i.r) + 7, p.y / (0.8 * i.r), seed + 82, 3) - 0.5, edge = i.r * (1 + (1 - 0.65 * i.mesa) * (0.24 * noise(p.x / wave, p.y / wave, seed + 81) + 0.22 * spur));
        const double k = far / edge, wander = 0.10 * noise(p.x / (0.4 * i.r), p.y / (0.4 * i.r), seed + 84), flute = 0.05 * tall * (ridged(p.x / 26, p.y / 26, seed + 85, 2) - 0.5);
        const double cliff = 0.46 * smooth(1.05, 0.88, k + flute) + 0.31 * smooth(0.80, 0.62, k + wander + flute) + 0.23 * smooth(0.54, 0.26, k - wander);
        // Un promontoire garde un sommet plat : on y pose un pont, un phare.
        const double wall = mix(mix(smooth(1.06, 0.72, k), cliff, tall), smooth(1.04, 0.80, k + 0.6 * flute), i.mesa);
        const double top = mix((1 - 0.30 * k * k) * (0.86 + 0.34 * fbm(p.x / wave, p.y / wave, seed + 83, 3)), 1 - 0.05 * k * k, i.mesa);
        const double lift = mix(-32, i.h * top, wall);
        if (lift > h) {
            out.isle = dmax(out.isle, smooth(0.02, 0.2, wall));
            out.kept = dmax(out.kept, wall);
        }
        h = -smin(-h, -lift, 10);
        out.coast = dmin(out.coast, far - edge * 0.97);
    }

    out.h = h;
    out.hard = sat(0.60 * out.isle + 0.30 + 0.34 * out.rib + 0.22 * smooth(150, 420, h) + 0.62 * out.shell + 0.24 * noise(p.x / 260, p.y / 260, seed + 61) + 0.2 * cliffy * smooth(80, 0, shore));
    return out;
}

}  // namespace aelyra::world
