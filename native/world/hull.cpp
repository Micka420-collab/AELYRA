#include "hull.h"

#include "fields.h"

#include <algorithm>

namespace aelyra::world {
namespace {

double smax(double a, double b, double k) { return -smin(-a, -b, k); }
double bump(double x, double w) { return dexp(-sq(x / w)); }
double num_at(const Json& row, size_t i) { return i < row.items.size() ? row.items[i].num() : 0; }

// Distance à un tube coudé, avec un rayon par point.
template <size_t N>
double chain(V3 p, const V3 (&at)[N], const double (&r)[N]) {
    double best = 1e9;
    for (size_t i = 0; i + 1 < N; ++i) {
        const V3 ab = at[i + 1] - at[i], ap = p - at[i];
        const double t = sat(dot3(ap, ab) / dot3(ab, ab));
        best = dmin(best, len3(ap - ab * t) - mix(r[i], r[i + 1], t));
    }
    return best;
}
double ellipsoid(V3 p, V3 c, V3 r) {
    const V3 q{(p.x - c.x) / r.x, (p.y - c.y) / r.y, (p.z - c.z) / r.z}, g{q.x / r.x, q.y / r.y, q.z / r.z};
    const double k0 = len3(q), k1 = len3(g);
    return k1 > 1e-9 ? k0 * (k0 - 1) / k1 : -dmin(r.x, dmin(r.y, r.z));
}
double noise3(double x, double y, double z, uint32_t seed) {  // deux plans croisés : assez pour casser les répétitions
    const double a = noise(x + 0.31 * z, y - 0.27 * z, seed), b = noise(y + 0.23 * x, z + 0.29 * x, seed + 1);
    return 0.5 * (a + b);
}
// Cellules en volume : écart entre les deux germes les plus proches, nul sur la frontière.
double cells(double x, double y, double z, uint32_t seed, uint32_t* who = nullptr) {
    const int ix = int(std::floor(x)), iy = int(std::floor(y)), iz = int(std::floor(z));
    double f1 = 9, f2 = 9;
    for (int k = -1; k <= 1; ++k) for (int j = -1; j <= 1; ++j) for (int i = -1; i <= 1; ++i) {
        const uint32_t h = hash2(ix + i + (iz + k) * 157, iy + j - (iz + k) * 113, seed);
        const double px = ix + i + 0.5 + 0.36 * (double(h & 1023) / 511.5 - 1), py = iy + j + 0.5 + 0.36 * (double((h >> 10) & 1023) / 511.5 - 1);
        const double pz = iz + k + 0.5 + 0.36 * (double((h >> 20) & 1023) / 511.5 - 1);
        const double d = std::sqrt(sq(x - px) + sq(y - py) + sq(z - pz));
        if (d < f1) { f2 = f1; f1 = d; if (who) *who = h; } else if (d < f2) f2 = d;
    }
    return f2 - f1;
}

constexpr double kEyeR = 25.4;         // rayon du globe pour lequel les paupières sont dessinées
const V3 kEyeAt{193, 99, 80};          // et sa place : l'arcade et le cerne suivent l'œil de la recette

}  // namespace

// ---------------------------------------------------------------------------------------------- bord de la carapace

// Un point du buste ou du bord tient dans l'île : sans cette borne, un zéro de trop réserverait des gigaoctets.
static bool inside(V3 p) { return dabs(p.x) <= 2016 && dabs(p.y) <= 2016 && p.z >= -200 && p.z <= 700; }

bool Rim::load(const Json& j, std::string& error) {
    if (!Fields{"rim", error}.only(j, {"line", "notches", "crest", "join", "streams", "swell", "rise_m", "groove_m", "skirt_m"})) return false;
    std::vector<std::vector<double>> c;
    for (auto& row : j["line"].items) {
        if (row.items.size() != 5) { error = "rim.line : [x, y, altitude, avancée, longueur de la côte] attendu"; return false; }
        c.push_back({num_at(row, 0), num_at(row, 1), num_at(row, 2), num_at(row, 3), num_at(row, 4)});
        if (!inside({c.back()[0], c.back()[1], c.back()[2]}) || !(c.back()[3] >= 0 && c.back()[3] <= 60) || !(c.back()[4] > 60 && c.back()[4] < 800)) { error = "rim.line : point hors de l'île, avancée hors de 0 à 60 m, ou côte hors de 60 à 800 m"; return false; }
    }
    if (c.size() < 4) { error = "rim.line : quatre points au moins"; return false; }
    const int n = int(c.size()), sub = 12;
    for (int i = 0; i + 1 < n; ++i) {
        const auto &a = c[size_t(i ? i - 1 : 0)], &b = c[size_t(i)], &d = c[size_t(i) + 1], &e = c[size_t(i + 2 < n ? i + 2 : n - 1)];
        for (int s = 0; s < sub + (i + 2 == n); ++s) {
            const double t = double(s) / sub;
            Point q;
            q.p = {catmull(a[0], b[0], d[0], e[0], t), catmull(a[1], b[1], d[1], e[1], t)};
            q.z = catmull(a[2], b[2], d[2], e[2], t);
            q.lip = dmax(0, catmull(a[3], b[3], d[3], e[3], t));
            q.reach = dmax(60, catmull(a[4], b[4], d[4], e[4], t));
            line_.push_back(q);
        }
    }
    lo = {1e9, 1e9}; hi = {-1e9, -1e9};
    for (size_t i = 0; i < line_.size(); ++i) {
        if (i) line_[i].s = line_[i - 1].s + aelyra::world::dist(line_[i].p, line_[i - 1].p);
        const V2 along = unit_of(line_[i + 1 < line_.size() ? i + 1 : i].p - line_[i ? i - 1 : 0].p);
        line_[i].out = {along.y, -along.x};
        lo = {dmin(lo.x, line_[i].p.x), dmin(lo.y, line_[i].p.y)};
        hi = {dmax(hi.x, line_[i].p.x), dmax(hi.y, line_[i].p.y)};
    }
    double last = -1;
    for (auto& q : j["notches"].items) {
        if (!(q.num() > last && q.num() <= 1)) { error = "rim.notches : positions croissantes, de 0 à 1"; return false; }
        last = q.num();
        notch_.push_back(last * length());
    }
    if (notch_.size() < 2) { error = "rim.notches : deux sillons au moins"; return false; }
    swell_.assign(notch_.size(), 0);
    for (auto& row : j["swell"].items) {
        const double rib = num_at(row, 0), up = num_at(row, 1);
        if (row.items.size() != 2 || !(rib >= 0 && rib + 1 < double(notch_.size())) || rib != std::floor(rib) || !(up >= 0 && up <= 40)) { error = "rim.swell : [côte, mètres] attendu, une côte entre deux sillons, de 0 à 40 m"; return false; }
        swell_[size_t(rib)] = up;
    }
    rise = j["rise_m"].num(); groove_ = j["groove_m"].num();
    skirt_ = j["skirt_m"].num();
    if (!(rise > 0 && rise < 500 && groove_ >= 0 && groove_ < 60 && skirt_ > 20 && skirt_ < 400)) { error = "rim : rise_m, groove_m ou skirt_m hors bornes"; return false; }
    const Json& crest = j["crest"];
    for (auto& row : crest.items) {
        const V2 q{num_at(row, 0), num_at(row, 1)};
        if (row.items.size() != 3 || !inside({q.x, q.y, num_at(row, 2)})) { error = "rim.crest : [x, y, altitude] attendu, dans l'île"; return false; }
        if (crest_.empty()) { axis_o_ = q; const Json& end = crest.items.back(); axis_ = unit_of(V2{num_at(end, 0), num_at(end, 1)} - q); }
        const double along = dot(q - axis_o_, axis_);
        if (!crest_.empty() && along <= crest_.back().x) { error = "rim.crest : les points avancent le long de l'axe"; return false; }
        crest_.push_back({along, num_at(row, 2)});
    }
    if (crest_.size() < 3) { error = "rim.crest : trois points au moins"; return false; }
    const Json& join = j["join"];
    if (join.items.size() != 2) { error = "rim.join : deux points"; return false; }
    join_a_ = {num_at(join.items[0], 0), num_at(join.items[0], 1)}; join_b_ = {num_at(join.items[1], 0), num_at(join.items[1], 1)};
    if (!inside({join_a_.x, join_a_.y, 0}) || !inside({join_b_.x, join_b_.y, 0}) || aelyra::world::dist(join_a_, join_b_) < 20) { error = "rim.join : points confondus, ou hors de l'île"; return false; }
    for (auto& q : j["streams"].items) {
        if (!Fields{"rim.streams", error}.only(q, {"id", "name", "notch", "from_m", "width_m", "fall_m"})) return false;
        Stream k{q["id"].str(), q["name"].str(), int(clamp(q["notch"].num(-1), -1, 1e6)), q["from_m"].num(), q["width_m"].num(), q["fall_m"].num()};
        if (k.id.empty() || k.notch < 0 || size_t(k.notch) >= notch_.size() || !(k.from >= 40 && k.from <= 800) || !(k.width >= 3 && k.width <= 30) || !(k.fall >= 3 && k.fall <= 80)) {
            error = "rim.streams : sillon, from_m, width_m ou fall_m hors bornes pour " + k.id;
            return false;
        }
        for (auto& o : streams) if (o.id == k.id || o.notch == k.notch) { error = "rim.streams : cascade ou sillon en double, " + k.id; return false; }
        streams.push_back(k);
    }
    return true;
}

RimSpot Rim::spot(V2 q, uint32_t seed) const {
    RimSpot r;
    const V2 p{q.x + 6 * noise(q.x / 85, q.y / 85, seed + 601), q.y + 6 * noise(q.x / 85, q.y / 85, seed + 602)};
    const size_t n = line_.size();
    double best = 1e18, t = 0;
    size_t seg = 0;
    for (size_t i = 0; i < n; i += 6) { const double d = sq(p.x - line_[i].p.x) + sq(p.y - line_[i].p.y); if (d < best) { best = d; seg = i; } }
    const size_t from = seg < 8 ? 0 : seg - 8, to = seg + 8 < n - 1 ? seg + 8 : n - 1;
    best = 1e18;
    for (size_t i = from; i < to; ++i) { double w; const double d = seg_dist(p, line_[i].p, line_[i + 1].p, &w); if (d < best) { best = d; seg = i; t = w; } }
    const Point &a = line_[seg], &b = line_[seg + 1];
    const V2 foot = a.p + (b.p - a.p) * t, out = unit_of(a.out + (b.out - a.out) * t);
    r.s = mix(a.s, b.s, t); r.z = mix(a.z, b.z, t); r.reach = mix(a.reach, b.reach, t);
    r.d = dot(p - foot, out) > 0 ? -best : best;
    // Les sillons ondulent en montant vers la crête ; entre deux sillons, la côte est bombée.
    const double sway = 16 * smooth(0, 90, r.d);
    double left = -1e9, right = 1e9;
    for (size_t i = 0; i < notch_.size(); ++i) {
        const double x = r.s - notch_[i] - sway * noise(r.d / 105, double(i) * 3.7, seed + 603);
        r.groove = dmax(r.groove, bump(x, mix(15, 9, smooth(20, 200, r.d))));
        if (x >= 0) { if (-x > left) { left = -x; r.rib = int(i); } } else right = dmin(right, -x);
    }
    if (left > -1e8 && right < 1e8) { const double k = 2 * (-left) / (right - left) - 1; r.belly = std::sqrt(dmax(0, 1 - k * k)); }
    r.edge = mix(a.lip, b.lip, t);
    r.lip = r.edge * (0.58 + 0.42 * r.belly) * (1 - 0.6 * r.groove);
    return r;
}

double Rim::weight(V2 p) const {
    const V2 d = join_b_ - join_a_;
    return smooth(0, 1, dot(p - join_a_, d) / dot(d, d));
}

double Rim::crown(V2 p) const {
    const double a = dot(p - axis_o_, axis_);
    const int n = int(crest_.size());
    if (a <= crest_[0].x) return crest_[0].y;
    if (a >= crest_[size_t(n) - 1].x) return crest_[size_t(n) - 1].y;
    int i = 0;
    while (i + 2 < n && crest_[size_t(i) + 1].x < a) ++i;
    const V2 &p0 = crest_[size_t(i ? i - 1 : 0)], &p1 = crest_[size_t(i)], &p2 = crest_[size_t(i) + 1], &p3 = crest_[size_t(i + 2 < n ? i + 2 : n - 1)];
    const double h = p2.x - p1.x, t = (a - p1.x) / h, t2 = t * t, t3 = t2 * t;
    const double m1 = i ? (p2.y - p0.y) / (p2.x - p0.x) : (p2.y - p1.y) / h, m2 = i + 2 < n ? (p3.y - p1.y) / (p3.x - p1.x) : (p2.y - p1.y) / h;
    return (2 * t3 - 3 * t2 + 1) * p1.y + (t3 - 2 * t2 + t) * h * m1 + (3 * t2 - 2 * t3) * p2.y + (t3 - t2) * h * m2;
}

double Rim::shell(V2 p, const RimSpot& r, double body, uint32_t seed) const {
    const double w = weight(p);
    if (w <= 0) return body;
    const double t = sat((r.d - 24) / (r.reach - 24)), up = mix(t, 1 - sq(1 - t), 0.62), flank = smooth(8, 46, r.d) * (1 - smooth(0.74, 1, t));
    // Le dôme monte du bord ; la crête, lue le long de l'axe, le coiffe d'un arrondi.
    // Près de la crête, le pied du dôme ne dépend plus que de l'axe : les deux flancs s'y rejoignent sans pli.
    const double top = crown(p), foot = mix(r.z, top - rise + 34, smooth(40, r.reach, r.d));
    double h = smin(foot + 0.10 * clamp(r.d, 0, 24) + rise * up, top, 60);
    h += 15 * (r.belly - 0.62) * flank;
    // Les grandes écailles nues derrière la tête sont plus bombées que les autres côtes.
    if (r.rib >= 0) h += swell_[size_t(r.rib)] * r.belly * smooth(4, 42, r.d) * (1 - smooth(0.58, 0.98, t));
    h -= groove_ * r.groove * smooth(-4, 34, r.d) * (1 - smooth(0.86, 1, t));
    // Cernes de croissance, et la couture qui sépare les côtes des plaques du sommet.
    h += 1.2 * dsin(r.d * 0.17 + 2.4 * noise(p.x / 120, p.y / 120, seed + 604)) * flank;
    h -= 7 * bump(r.d - 0.64 * r.reach - 10 * noise(r.s / 60, 0.5, seed + 605), 9) * (1 - 0.6 * r.groove);
    if (r.d <= 2) {
        // Sous le rebord, la peau du corps descend en plis jusqu'à la mer.
        const double e = -r.d, k = e / skirt_, folds = 7 * noise(r.s / 34, e / 120, seed + 606) * smooth(0, 30, e);
        const double under = dmax(dmin(body, r.z - 38), k < 1 ? (r.z - 40) * (1 - k * (0.72 + 0.28 * k)) + folds : -1e9);
        h = mix(under, h, smooth(-7, 2, r.d));
    }
    return mix(body, h, w);
}

double Rim::slab(V3 p, const RimSpot& r, uint32_t seed, Skin* skin) const {
    if (r.edge < 0.5) return 1e6;
    const double e = -r.d, k = sat(e / r.lip), thick = mix(38, 19, smooth(-10, r.lip, e));
    const double top = r.z + 0.10 * dmax(0, r.d) + (9 * (r.belly - 0.55) - 3) * k * k - 8 * r.groove * smooth(-20, 6, e);
    const double dv = dabs(p.z - top + thick / 2) - thick / 2, across = dmax(e - r.lip, -26 - e), round = 7;
    // Là où l'avancée s'éteint, l'écaille s'amincit jusqu'à disparaître : le volume se referme au lieu de s'arrêter net.
    double d = hypot2(dmax(across + round, 0), dmax(dv + round, 0)) + dmin(dmax(across, dv) + round, 0) - round + 48 * (1 - smooth(0.5, 7, r.edge));
    if (dabs(d) < 14) {
        uint32_t who = 0;
        const double gap = cells(p.x / 27, p.y / 27, p.z / 19, seed + 611, &who), crack = 1 - smooth(0, 0.07, gap);
        d += 1.0 * dsin(e * 0.55 + 1.8 * noise(p.x / 40, p.y / 40, seed + 612)) * smooth(-14, 2, e) + 1.5 * noise3(p.x / 19, p.y / 19, p.z / 12, seed + 613) + 1.4 * crack;
        if (skin) {
            skin->shell = 1; skin->crease = dmax(0.7 * r.groove, 0.7 * crack); skin->scale = 0;
            skin->moss = sat(smooth(-0.15, 0.4, noise3(p.x / 38, p.y / 38, p.z / 38, seed + 614)) + r.groove);
            skin->mineral = 0.5 * smooth(0.2, 0.5, noise3(p.x / 30, p.y / 30, p.z / 30, seed + 615));
        }
    }
    return d;
}

V2 Rim::gully(int notch, double d, uint32_t seed) const {
    const double sway = 16 * smooth(0, 90, d);
    const V2 want = at(notch_[size_t(notch)] + sway * noise(d / 105, double(notch) * 3.7, seed + 603), d);
    // `spot` lit un point légèrement déformé : on cherche celui qui tombe au fond du sillon.
    V2 q = want;
    for (int i = 0; i < 4; ++i) q = want - V2{6 * noise(q.x / 85, q.y / 85, seed + 601), 6 * noise(q.x / 85, q.y / 85, seed + 602)};
    return q;
}

size_t Rim::find(double s) const {
    size_t a = 0, b = line_.size() - 1;
    while (b - a > 1) { const size_t m = (a + b) / 2; if (line_[m].s <= s) a = m; else b = m; }
    return a;
}
double Rim::level(double s) const {
    const size_t i = find(s);
    return mix(line_[i].z, line_[i + 1].z, sat((s - line_[i].s) / dmax(1e-6, line_[i + 1].s - line_[i].s)));
}
V2 Rim::at(double s, double d) const {
    const size_t i = find(s);
    const double t = sat((s - line_[i].s) / dmax(1e-6, line_[i + 1].s - line_[i].s));
    const V2 out = unit_of(line_[i].out + (line_[i + 1].out - line_[i].out) * t);
    return line_[i].p + (line_[i + 1].p - line_[i].p) * t - out * d;
}
double Rim::facing(double s) const {
    const size_t i = find(s);
    const double t = sat((s - line_[i].s) / dmax(1e-6, line_[i + 1].s - line_[i].s));
    const V2 out = unit_of(line_[i].out + (line_[i + 1].out - line_[i].out) * t);
    return datan2(out.y, out.x);
}

// ---------------------------------------------------------------------------------------------- tête, cou, membres

bool Hull::load(const Json& j, std::string& error) {
    const Json &b = j["bust"], &r = j["rim"];
    if (r.kind == Json::Object && !rim.load(r, error)) return false;
    if (b.kind != Json::Object) return true;
    if (!Fields{"bust", error}.only(b, {"nose", "yaw_deg", "pitch_deg", "scale", "head", "eye", "nostril", "mouth", "neck", "limbs", "lids"})) return false;
    for (auto& row : b["head"].items) {
        if (row.items.size() != 5) { error = "bust.head : [recul, haut, bas, demi-largeur, milieu] attendu"; return false; }
        const Ring q{num_at(row, 0), num_at(row, 1), num_at(row, 2), num_at(row, 3), num_at(row, 4)};
        if (!(q.top > q.mid && q.mid > q.bottom && q.width > 1 && q.width < 300 && q.top < 300 && q.bottom > -400 && q.b > -100 && q.b < 900) || (!rings_.empty() && q.b <= rings_.back().b)) { error = "bust.head : coupe impossible"; return false; }
        rings_.push_back(q);
    }
    if (rings_.size() < 4) { error = "bust.head : quatre coupes au moins"; return false; }
    auto place = [&](const char* key, size_t n, V3& out) {
        const Json& q = b[key];
        out = {num_at(q, 0), num_at(q, 1), num_at(q, 2)};
        if (q.items.size() == n && out.x > 0 && out.x < 600 && out.y > 0 && out.y < 300 && dabs(out.z) < 300) return true;
        error = std::string("bust.") + key + (n == 4 ? " : [recul, côté, haut, rayon] attendu, dans la tête" : " : [recul, côté, haut] attendu, dans la tête");
        return false;
    };
    if (!place("eye", 4, eye_) || !place("nostril", 3, nostril_)) return false;
    eye_r_ = num_at(b["eye"], 3);
    if (!(eye_r_ > 5 && eye_r_ < 90)) { error = "bust.eye : rayon de 5 à 90"; return false; }
    for (auto& row : b["mouth"].items) {
        const V2 q{num_at(row, 0), num_at(row, 1)};
        if (row.items.size() != 2 || !(dabs(q.x) < 600 && dabs(q.y) < 300) || (!mouth_.empty() && q.x <= mouth_.back().x)) { error = "bust.mouth : [recul, haut] attendu, du bec vers la commissure"; return false; }
        mouth_.push_back(q);
    }
    if (mouth_.size() < 4) { error = "bust.mouth : quatre points au moins"; return false; }
    nose_ = {num_at(b["nose"], 0), num_at(b["nose"], 1), num_at(b["nose"], 2)};
    if (!inside(nose_)) { error = "bust.nose : hors de l'île"; return false; }
    scale_ = b["scale"].num(1);
    if (!(scale_ > 0.05 && scale_ < 3)) { error = "bust.scale hors bornes"; return false; }
    if (!(dabs(b["yaw_deg"].num()) <= 360 && dabs(b["pitch_deg"].num()) <= 45)) { error = "bust : yaw_deg ou pitch_deg hors bornes"; return false; }
    sincos(b["yaw_deg"].num() * kPi / 180, sn_, cs_);
    sincos(b["pitch_deg"].num() * kPi / 180, sp_, cp_);
    std::vector<Neck> c;
    for (auto& row : b["neck"].items) {
        if (row.items.size() != 6) { error = "bust.neck : [x, y, axe, demi-largeur, dessus, dessous] attendu"; return false; }
        const Neck q{{num_at(row, 0), num_at(row, 1), num_at(row, 2)}, num_at(row, 3), num_at(row, 4), num_at(row, 5), 0, {}};
        if (!inside(q.p) || !(q.width > 5 && q.up > 5 && q.down > 5 && q.width < 260 && q.up < 260 && q.down < 260)) { error = "bust.neck : point hors de l'île, ou coupe hors de 5 à 260 m"; return false; }
        c.push_back(q);
    }
    if (c.size() < 3) { error = "bust.neck : trois points au moins"; return false; }
    const int n = int(c.size()), sub = 10;
    for (int i = 0; i + 1 < n; ++i) {
        const Neck &p = c[size_t(i ? i - 1 : 0)], &q = c[size_t(i)], &s = c[size_t(i) + 1], &u = c[size_t(i + 2 < n ? i + 2 : n - 1)];
        for (int k = 0; k < sub + (i + 2 == n); ++k) {
            const double t = double(k) / sub;
            Neck o;
            o.p = {catmull(p.p.x, q.p.x, s.p.x, u.p.x, t), catmull(p.p.y, q.p.y, s.p.y, u.p.y, t), catmull(p.p.z, q.p.z, s.p.z, u.p.z, t)};
            o.width = catmull(p.width, q.width, s.width, u.width, t);
            o.up = catmull(p.up, q.up, s.up, u.up, t);
            o.down = catmull(p.down, q.down, s.down, u.down, t);
            necks_.push_back(o);
        }
    }
    for (size_t i = 0; i < necks_.size(); ++i) {
        if (i) necks_[i].arc = necks_[i - 1].arc + len3(necks_[i].p - necks_[i - 1].p);
        necks_[i].dir = norm3(necks_[i + 1 < necks_.size() ? i + 1 : i].p - necks_[i ? i - 1 : 0].p);
    }
    lo = {1e9, 1e9, 1e9}; hi = {-1e9, -1e9, -1e9};
    auto grow = [](V3& a, V3& z, V3 p, double w) {
        a = {dmin(a.x, p.x - w), dmin(a.y, p.y - w), dmin(a.z, p.z - w)};
        z = {dmax(z.x, p.x + w), dmax(z.y, p.y + w), dmax(z.z, p.z + w)};
    };
    for (auto& row : b["limbs"].items) {
        Limb l;
        if (!Fields{"bust.limbs", error}.only(row, {"id", "path"})) return false;
        l.lo = {1e9, 1e9, 1e9}; l.hi = {-1e9, -1e9, -1e9};
        for (auto& p : row["path"].items) {
            if (p.items.size() != 4 || !(num_at(p, 3) > 1 && num_at(p, 3) < 200) || !inside({num_at(p, 0), num_at(p, 1), num_at(p, 2)})) { error = "bust.limbs : [x, y, z, rayon] attendu, dans l'île, rayon de 1 à 200 m"; return false; }
            l.at.push_back({num_at(p, 0), num_at(p, 1), num_at(p, 2)}); l.r.push_back(num_at(p, 3));
            grow(l.lo, l.hi, l.at.back(), l.r.back() + 12);
        }
        if (l.at.size() < 2) { error = "bust.limbs : deux points au moins"; return false; }
        grow(lo, hi, l.lo, 0); grow(lo, hi, l.hi, 0);
        limbs_.push_back(l);
    }
    for (auto& row : b["lids"].items) {
        Lid l;
        if (!Fields{"bust.lids", error}.only(row, {"id", "path", "width_m", "thick_m"})) return false;
        std::vector<V3> c;
        for (auto& p : row["path"].items) {
            if (p.items.size() != 3 || !inside({num_at(p, 0), num_at(p, 1), num_at(p, 2)})) { error = "bust.lids : [x, y, z] attendu, dans l'île"; return false; }
            c.push_back({num_at(p, 0), num_at(p, 1), num_at(p, 2)});
        }
        l.width = row["width_m"].num(); l.thick = row["thick_m"].num();
        if (c.size() < 3 || !(l.width > 10 && l.width < 200 && l.thick > 4 && l.thick < 80)) { error = "bust.lids : trois points au moins, width_m et thick_m bornés"; return false; }
        const int m = int(c.size());
        l.lo = {1e9, 1e9, 1e9}; l.hi = {-1e9, -1e9, -1e9};
        for (int i = 0; i + 1 < m; ++i) {
            const V3 &p0 = c[size_t(i ? i - 1 : 0)], &p1 = c[size_t(i)], &p2 = c[size_t(i) + 1], &p3 = c[size_t(i + 2 < m ? i + 2 : m - 1)];
            for (int k = 0; k < 8 + (i + 2 == m); ++k) {
                const double t = k / 8.0;
                l.at.push_back({catmull(p0.x, p1.x, p2.x, p3.x, t), catmull(p0.y, p1.y, p2.y, p3.y, t), catmull(p0.z, p1.z, p2.z, p3.z, t)});
                l.arc.push_back(l.arc.empty() ? 0 : l.arc.back() + len3(l.at.back() - l.at[l.at.size() - 2]));
                grow(l.lo, l.hi, l.at.back(), l.width * 0.6 + l.thick);
            }
        }
        l.span = l.arc.back();
        const V3 chord = l.at.back() - l.at.front();
        const V2 out = unit_of({chord.y, -chord.x});  // le large est à gauche du tracé
        for (size_t i = 0; i < l.at.size(); ++i) l.out.push_back({out.x, out.y, 0});
        grow(lo, hi, l.lo, 0); grow(lo, hi, l.hi, 0);
        lids_.push_back(l);
    }
    for (auto& k : necks_) grow(lo, hi, k.p, dmax(k.width, dmax(k.up, k.down)) + 14);
    for (auto& k : rings_) for (double y : {-k.width, k.width}) for (double v : {k.top, k.bottom}) grow(lo, hi, head({k.b, y, v}), 18);
    return true;
}

V3 Hull::head(V3 q) const {
    // Le recul suit l'axe du crâne ; le tangage lève ou baisse le museau.
    const double f = (-q.x * cp_ - q.z * sp_) * scale_, u = (-q.x * sp_ + q.z * cp_) * scale_, y = q.y * scale_;
    return {nose_.x + f * cs_ - y * sn_, nose_.y + f * sn_ + y * cs_, nose_.z + u};
}

std::vector<Hull::Eye> Hull::eyes() const {
    std::vector<Eye> out;
    if (rings_.empty()) return out;
    for (int side = -1; side <= 1; side += 2) {
        Eye e;
        e.p = head({eye_.x, side * eye_.y, eye_.z});
        e.gaze = norm3(head({eye_.x - 0.46, side * (eye_.y + 0.88), eye_.z + 0.03}) - e.p);
        e.up = norm3(head({eye_.x, side * eye_.y, eye_.z + 1}) - e.p);
        e.r = eye_r_ * scale_;
        out.push_back(e);
    }
    return out;
}

Hull::Ring Hull::ring(double b) const {
    const int n = int(rings_.size());
    if (b <= rings_.front().b) { Ring r = rings_.front(); r.b = b; return r; }
    int i = 0;
    while (i + 2 < n && rings_[size_t(i) + 1].b < b) ++i;
    const Ring &p = rings_[size_t(i ? i - 1 : 0)], &q = rings_[size_t(i)], &r = rings_[size_t(i) + 1], &s = rings_[size_t(i + 2 < n ? i + 2 : n - 1)];
    const double h = r.b - q.b, t = sat((b - q.b) / h), t2 = t * t, t3 = t2 * t;
    // Hermite à pas inégaux : le profil ne déborde pas entre deux coupes.
    auto f = [&](double Ring::*k) {
        const double m0 = i ? (r.*k - p.*k) / (r.b - p.b) : (r.*k - q.*k) / h, m1 = i + 2 < n ? (s.*k - q.*k) / (s.b - q.b) : (r.*k - q.*k) / h;
        return (2 * t3 - 3 * t2 + 1) * (q.*k) + (t3 - 2 * t2 + t) * h * m0 + (3 * t2 - 2 * t3) * (r.*k) + (t3 - t2) * h * m1;
    };
    Ring o;
    o.b = b; o.top = f(&Ring::top); o.bottom = f(&Ring::bottom); o.width = f(&Ring::width); o.mid = f(&Ring::mid);
    return o;
}

// La ligne de la bouche : elle part du bec, monte sous le museau, puis retombe jusqu'à la commissure.
double Hull::mouth(double b, double a) const {
    const int n = int(mouth_.size());
    int i = 0;
    while (i + 2 < n && mouth_[size_t(i) + 1].x < b) ++i;
    const V2 &m1 = mouth_[size_t(i)], &m2 = mouth_[size_t(i) + 1];
    const double t = sat((b - m1.x) / (m2.x - m1.x)), y0 = mouth_[size_t(i ? i - 1 : 0)].y, y1 = m1.y, y2 = m2.y, y3 = mouth_[size_t(i + 2 < n ? i + 2 : n - 1)].y;
    return catmull(y0, y1, y2, y3, t) - 11 * bump(a, 15) * (1 - smooth(4, 26, b));
}

double Hull::skull(double b, double y, double v, Skin* skin) const {
    // Rien de vivant n'est tout à fait symétrique.
    const double wob = 2.4 * noise(b / 61, v / 57 + y / 90, 881), lift = 1.6 * noise(b / 47 + 3, y / 53, 882);
    b += wob; v += lift;
    const double a = std::sqrt(y * y + 9) - 3;
    const Ring r = ring(b);
    const double up = v > r.mid ? r.top - r.mid : r.mid - r.bottom, p = a / r.width, q = dabs(v - r.mid) / up;
    const double q2 = std::sqrt(p * p + q * q) + 1e-9, q4 = std::sqrt(std::sqrt(sq(p * p) + sq(q * q))) + 1e-9, f = 0.62 * q2 + 0.38 * q4;
    const double gy = (0.62 * p / q2 + 0.38 * p * p * p / (q4 * q4 * q4)) / r.width, gv = (0.62 * q / q2 + 0.38 * q * q * q / (q4 * q4 * q4)) / up;
    double d = dmax((f - 1) / dmax(1e-4, hypot2(gy, gv)), -dmin(r.width, up));
    d = smax(smax(d, -b, 26), b - 395, 70);
    if (d > 60) return d;
    const V3 at{b, a, v};

    // Les coupes portent déjà les joues et la mâchoire ; l'arcade et le cerne suivent l'œil.
    const V3 near = at - eye_ + kEyeAt;
    static const V3 brow[6] = {{112, 80, 108}, {146, 97, 115}, {182, 108, 118}, {220, 113, 113}, {258, 116, 100}, {300, 122, 72}};
    static const double brow_r[6] = {3, 8, 10, 10, 9, 6};
    d = smin(d, chain(near, brow, brow_r), 26);
    static const V3 bag[5] = {{152, 101, 58}, {174, 115, 46}, {200, 122, 41}, {228, 124, 45}, {252, 121, 58}};
    static const double bag_r[5] = {4, 7, 8, 7, 4};
    d = smin(d, chain(near, bag, bag_r), 14);

    // Bec : la lèvre du haut couvre celle du bas, puis la mâchoire recule.
    const double line = mouth(b, a), dv = v - line, along = 1 - smooth(226, 262, b), beak = along * (1 - 0.55 * smooth(90, 230, b));
    d -= 5.5 * beak * bump(dv - 11, 11);
    d += along * 8.5 * smooth(5, -4, dv) * smooth(-74, -8, dv);
    const double crease = bump(dv + 1, 3.8) * along;
    d += 7 * crease;
    // Pli de la commissure, qui remonte vers la joue.
    const V2 corner = mouth_.back();
    d += 5 * along * bump(hypot2(b - corner.x, 0.6 * (v - corner.y - 0.5 * (b - corner.x))), 9);

    // Orbite et paupières. L'œil lui-même est posé à part : il doit briller, pas suivre un maillage.
    const double k = eye_r_ / kEyeR;
    d = smax(d, -ellipsoid(at, eye_ + V3{1, 29, 1} * k, V3{38, 22, 20} * k), 12);
    const V3 e = (at - eye_) * (1 / k);
    const double de = len3(e), t = (e.x - 1) / 27, tilt = e.z + 0.12 * e.x;
    if (de < 62) {
        const double open = dmin(13.5 * (1 - t * t) - tilt, tilt + 10.5 * (1 - t * t)), arch = 1 - 0.62 * t * t;
        d = smin(d, k * smax(de - 30.5, open, 3.5), 8);
        d = smin(d, k * (dabs(de - 31.5) + 0.6 * dabs(tilt - 17 * arch) - 2.4), 4);   // premier pli de la paupière
        d = smin(d, k * (dabs(de - 35) + 0.6 * dabs(tilt - 25 * arch) - 2.0), 6);     // second pli
        d = smin(d, k * (dabs(de - 32) + 0.6 * dabs(tilt + 14 * arch) - 2.0), 4);     // cerne
    }
    const double ring_eye = hypot2(e.x * 0.72, e.z + 4), around = bump(ring_eye - 47, 17) * smooth(60, 90, a) * smooth(24, -14, e.z - 0.25 * e.x);

    // Narines.
    d = smax(d, -ellipsoid(at, nostril_, {13, 9, 11}), 8);

    if (dabs(d) < 16) {
        // Rides autour de l'œil, plis le long de la mâchoire, cassures sur la gorge, écailles vers la nuque.
        double fine = 1.7 * around * dsin(ring_eye * 0.56 + 2.2 * noise(b / 26, v / 26, 883));
        const double jaw = smooth(-6, -22, dv) * (1 - smooth(300, 380, b));
        fine += jaw * (1.1 * dsin(dv * 0.23 + 3.0 * noise(b / 52, v / 40, 884) + b * 0.012) + 1.5 * (1 - smooth(0.0, 0.12, cells(b / 38, y / 38, v / 30, 889))) - 0.4);
        fine += 1.4 * along * bump(dv - 14, 13) * (0.6 - dabs(dsin(b * 0.115 + 1.4 * noise(b / 33, 0.5, 888)))) * (1 - smooth(80, 200, b));
        const double top = smooth(40, 95, v), back = smooth(205, 270, b);
        uint32_t who = 0;
        const double size = mix(19, 34, smooth(60, 260, b)), gap = cells(b / size, y / size, v / size, 885, &who);
        const double plates = sat(0.30 + 0.45 * top + 0.6 * back - 0.8 * jaw) * (1 - around) * (1 - 0.7 * crease) * mix(0.55, 1, smooth(40, 130, b)) * smooth(34, 54, de);
        const double groove = 1 - smooth(0.0, 0.17, gap);
        fine += plates * (3.0 * groove - 2.2 * smooth(0.05, 0.45, gap) + 1.6 * (double(who >> 24) / 255 - 0.5));
        const double grain = 1.7 * noise3(b / 17, y / 17, v / 17, 886), pores = 0.8 * noise3(b / 7, y / 7, v / 7, 887);
        fine += grain + pores;
        d += fine;
        if (skin) { skin->scale = plates * smooth(0.0, 0.3, gap); skin->crease = dmax(crease, 0.8 * groove * plates); }
    }
    if (skin) {
        skin->horn = along * smooth(-8, 2, dv) * (1 - smooth(18, 46, dv)) * (1 - 0.6 * smooth(120, 240, b));
        const double wide = noise3(b / 44, y / 44, v / 44, 890), tight = noise3(b / 15, y / 15, v / 15, 891);
        skin->mineral = smooth(0.02, 0.34, wide + 0.5 * tight + 0.34 * bump(b - 252, 62) * bump(v - 28, 46) - 0.12) * (1 - skin->horn);
        skin->moss = sat(smooth(0.05, 0.45, noise3(b / 60, y / 60, v / 60, 892) + 0.6 * smooth(150, 330, b) - 0.25));
    }
    return d;
}

double Hull::neck(V3 p, Skin* skin) const {
    double best = 1e18, st = 0;
    size_t seg = 0;
    for (size_t i = 0; i + 1 < necks_.size(); ++i) {
        const V3 ab = necks_[i + 1].p - necks_[i].p, ap = p - necks_[i].p;
        const double t = sat(dot3(ap, ab) / dot3(ab, ab)), d2 = dot3(ap - ab * t, ap - ab * t);
        if (d2 < best) { best = d2; seg = i; st = t; }
    }
    const Neck &a = necks_[seg], &b = necks_[seg + 1];
    const V3 dir = norm3(mix3(a.dir, b.dir, st)), side = norm3(cross3({0, 0, 1}, dir)), top = cross3(dir, side), q = p - mix3(a.p, b.p, st);
    const double y = dot3(q, side), v = dot3(q, top), arc = mix(a.arc, b.arc, st), x = dot3(q, dir);
    const double w = mix(a.width, b.width, st), u = v > 0 ? mix(a.up, b.up, st) : mix(a.down, b.down, st);
    const double k = std::sqrt(sq(y / w) + sq(v / u) + sq(x / w)) + 1e-9, g = std::sqrt(sq(y / (w * w)) + sq(v / (u * u)) + sq(x / (w * w))) / k;
    double d = dmax((k - 1) / dmax(1e-5, g), -dmin(w, u));
    if (dabs(d) < 24) {
        // Peau trop grande pour le cou : des plis en long, rompus par des anneaux.
        const double turn = datan2(v, y), low = smooth(0.35, -0.55, v / u);
        const double w1 = noise(arc / 95, turn * 1.3, 901), w2 = noise(arc / 37, turn * 2.6, 902), warp = 0.9 * w1 + 0.35 * w2;
        const double fold = 1 - dabs(dsin(turn * 8.5 + 1.5 * warp + arc * 0.0045));
        const double rings = dsin(arc * 0.105 + 2.2 * noise(turn * 1.7, arc / 80, 903));
        const double gap = cells(p.x / 19, p.y / 19, p.z / 19, 905), groove = 1 - smooth(0.0, 0.16, gap);
        d += (0.30 + 0.70 * low) * (9.5 * fold * fold - 3.0) + 1.5 * rings + 1.6 * groove - 1.2 * smooth(0.05, 0.4, gap) + 1.3 * noise3(p.x / 13, p.y / 13, p.z / 13, 904);
        if (skin) {
            skin->crease = sat(0.9 * fold * fold * fold * (0.30 + 0.70 * low) + 0.45 * groove); skin->scale = smooth(0, 0.3, gap);
            skin->mineral = 0.55 * smooth(0.22, 0.5, noise3(p.x / 34, p.y / 34, p.z / 34, 906));
            skin->moss = smooth(-0.25, 0.35, noise3(p.x / 46, p.y / 46, p.z / 46, 907) + 0.35);
        }
    }
    return d;
}

// Épaule ou patte : une masse lisse, puis de grandes plaques polygonales dont la mousse suit les joints.
double Hull::limb(const Limb& l, V3 p, Skin* skin) const {
    double d = 1e9;
    for (size_t i = 0; i + 1 < l.at.size(); ++i) {
        const V3 ab = l.at[i + 1] - l.at[i], ap = p - l.at[i];
        const double t = sat(dot3(ap, ab) / dot3(ab, ab));
        d = smin(d, len3(ap - ab * t) - mix(l.r[i], l.r[i + 1], t), 18);
    }
    if (dabs(d) < 20) {
        const double wx = 6 * noise(p.y / 40, p.z / 40, 921), wy = 6 * noise(p.x / 40, p.z / 40, 922);
        uint32_t who = 0;
        const double gap = cells((p.x + wx) / 54, (p.y + wy) / 54, p.z / 82, 923, &who), groove = 1 - smooth(0.0, 0.09, gap);
        const double small = cells(p.x / 14, p.y / 14, p.z / 14, 924);
        d += 2.7 * groove - 2.2 * smooth(0.02, 0.4, gap) + 1.2 * (double(who >> 24) / 255 - 0.5) - 0.5 * smooth(0.02, 0.2, small) + 1.4 * noise3(p.x / 23, p.y / 23, p.z / 23, 925);
        if (skin) {
            skin->crease = 0.9 * groove; skin->scale = smooth(0, 0.3, gap);
            skin->mineral = 0.35 + 0.45 * smooth(0.0, 0.5, noise3(p.x / 48, p.y / 48, p.z / 48, 926));
            skin->moss = sat(0.9 * groove + smooth(-0.05, 0.4, noise3(p.x / 40, p.y / 40, p.z / 40, 927)));
        }
    }
    return d;
}

// Une écaille basse : épaisse, bombée, elle s'enroule vers le bas au-dessus de l'épaule.
double Hull::lid(const Lid& l, V3 p, Skin* skin) const {
    double best = 1e18, st = 0;
    size_t seg = 0;
    for (size_t i = 0; i + 1 < l.at.size(); ++i) {
        const V3 ab = l.at[i + 1] - l.at[i], ap = p - l.at[i];
        const double t = sat(dot3(ap, ab) / dot3(ab, ab)), d2 = dot3(ap - ab * t, ap - ab * t);
        if (d2 < best) { best = d2; seg = i; st = t; }
    }
    const V3 along = norm3(l.at[seg + 1] - l.at[seg]), q = p - mix3(l.at[seg], l.at[seg + 1], st);
    const double arc = mix(l.arc[seg], l.arc[seg + 1], st), end = dmin(arc, l.span - arc) / l.span, taper = 0.34 + 0.66 * smooth(-0.02, 0.24, end);
    const V3 tilt = norm3(l.out[seg] * 0.86 + V3{0, 0, -0.51}), side = norm3(tilt - along * dot3(tilt, along)), up = cross3(side, along) * (cross3(side, along).z < 0 ? -1 : 1);
    const double hw = 0.5 * l.width * taper, ht = 0.5 * l.thick * (0.6 + 0.4 * taper), u = dot3(q, side), x = dot3(q, along);
    const double v = dot3(q, up) + 0.42 * hw * sq(dmax(0, u / hw + 0.35)) - 0.10 * hw;  // le bord du large roule vers le bas
    const double round = 0.86 * ht, a = dmax(dabs(u) - hw + round, 0), b = dmax(dabs(v) - ht + round, 0);
    double d = hypot2(hypot2(a, b), x) + dmin(dmax(dabs(u) - hw, dabs(v) - ht) + round, 0) - round;
    if (dabs(d) < 16) {
        // Des stries dans le sens de la croissance, et des fentes en travers.
        const double grain = dsin(u * 0.62 + 2.4 * noise(arc / 46, u / 30, 941)), crack = 1 - smooth(0, 0.10, cells(arc / 46, u / 25, v / 40, 942));
        d += 1.1 * grain * smooth(-hw, 0, u) + 1.7 * noise3(p.x / 21, p.y / 21, p.z / 21, 943) + 1.5 * crack;
        if (skin) {
            skin->shell = 0.35; skin->horn = 0.45; skin->crease = 0.7 * crack;
            skin->moss = sat(smooth(0.1, -0.7, u / hw + 0.5 * noise(arc / 33, u / 33, 944)) + 0.6 * smooth(0.1, 0.5, noise3(p.x / 36, p.y / 36, p.z / 36, 945)));
        }
    }
    return d;
}

double Hull::body(V3 p, Skin* skin) const {
    if (rings_.empty()) return 1e6;
    const double out = len3({dmax(dmax(lo.x - p.x, p.x - hi.x), 0), dmax(dmax(lo.y - p.y, p.y - hi.y), 0), dmax(dmax(lo.z - p.z, p.z - hi.z), 0)});
    if (out > 60) return out;
    const double x = p.x - nose_.x, y = p.y - nose_.y, z = (p.z - nose_.z) / scale_;
    const double f = (x * cs_ + y * sn_) / scale_, l = (-x * sn_ + y * cs_) / scale_, b = -(f * cp_ + z * sp_), v = -f * sp_ + z * cp_;
    Skin s1, s2;
    const double d1 = skull(b, l, v, skin ? &s1 : nullptr) * scale_, d2 = neck(p, skin ? &s2 : nullptr), k = 52 * scale_;
    double d = smin(d1, d2, k);
    if (skin) {
        const double t = sat(0.5 + 0.5 * (d1 - d2) / k);
        *skin = {mix(s1.horn, s2.horn, t), mix(s1.mineral, s2.mineral, t), mix(s1.moss, s2.moss, t), mix(s1.crease, s2.crease, t), mix(s1.scale, s2.scale, t), 0};
    }
    for (auto& m : limbs_) {
        if (p.x < m.lo.x - 40 || p.y < m.lo.y - 40 || p.z < m.lo.z - 40 || p.x > m.hi.x + 40 || p.y > m.hi.y + 40 || p.z > m.hi.z + 40) continue;
        Skin s3;
        const double d3 = limb(m, p, skin ? &s3 : nullptr);
        if (skin && d3 < d) *skin = s3;
        d = smin(d, d3, 14);
    }
    for (auto& m : lids_) {
        if (p.x < m.lo.x - 40 || p.y < m.lo.y - 40 || p.z < m.lo.z - 40 || p.x > m.hi.x + 40 || p.y > m.hi.y + 40 || p.z > m.hi.z + 40) continue;
        Skin s4;
        const double d4 = lid(m, p, skin ? &s4 : nullptr);
        if (skin && d4 < d) *skin = s4;
        d = smin(d, d4, 5);
    }
    return d;
}

double Hull::dist(V3 p, Skin* skin) const {
    double d = body(p, skin);
    if (rim.empty() || p.x < rim.lo.x - 60 || p.y < rim.lo.y - 60 || p.x > rim.hi.x + 60 || p.y > rim.hi.y + 60) return d;
    Skin s;
    const double e = rim.slab(p, rim.spot({p.x, p.y}, seed), seed, skin ? &s : nullptr);
    if (skin && e < d) *skin = s;
    return dmin(d, e);
}

// ---------------------------------------------------------------------------------------------- échantillonnage et maillage

void Hull::box(V3& a, V3& z) const {
    a = lo; z = hi;
    if (rim.empty()) return;
    double high = -1e9;
    for (auto& q : rim.line()) high = dmax(high, q.z + 12);
    if (!(hi.x > lo.x)) { a = {rim.lo.x, rim.lo.y, 0}; z = {rim.hi.x, rim.hi.y, high}; }
    a = {dmin(a.x, rim.lo.x - 44), dmin(a.y, rim.lo.y - 44), a.z}; z = {dmax(z.x, rim.hi.x + 44), dmax(z.y, rim.hi.y + 44), dmax(z.z, high)};
}

void Field::sample(const Hull& hull, double spacing, double floor) {
    cell = spacing;
    const Rim& rim = hull.rim;
    V3 a, z;
    hull.box(a, z);
    a.z = dmax(a.z, floor);
    // Les nœuds tombent sur ceux du relief, espacés de 4 m autour de l'origine.
    lo = {std::floor(a.x / 4) * 4 - 4, std::floor(a.y / 4) * 4 - 4, std::floor(a.z / 4) * 4};
    const int B = 6;
    int b[3];
    const double from[3] = {lo.x, lo.y, lo.z}, to[3] = {z.x, z.y, z.z};
    for (int q = 0; q < 3; ++q) { b[q] = int(std::floor((to[q] - from[q]) / (cell * B))) + 1; n[q] = b[q] * B + 1; }
    const size_t row = size_t(n[0]), slab = row * size_t(n[1]);
    d.assign(slab * size_t(n[2]), 1e6f);
    std::vector<RimSpot> spots;
    std::vector<uint8_t> near;  // colonnes que le bord de la carapace peut toucher
    if (!rim.empty()) {
        spots.resize(slab); near.assign(slab, 0);
        for (int j = 0; j < n[1]; ++j) for (int i = 0; i < n[0]; ++i) {
            const V3 p = node(i, j, 0);
            if (p.x < rim.lo.x - 60 || p.y < rim.lo.y - 60 || p.x > rim.hi.x + 60 || p.y > rim.hi.y + 60) continue;
            RimSpot& r = spots[size_t(j) * row + size_t(i)];
            r = rim.spot({p.x, p.y}, hull.seed);
            near[size_t(j) * row + size_t(i)] = r.d < 60 && r.d > -90;
        }
    }
    auto value = [&](int i, int j, int k) {
        const V3 p = node(i, j, k);
        const size_t c = size_t(j) * row + size_t(i);
        const double body = hull.body(p);
        return near.empty() || !near[c] ? body : dmin(body, rim.slab(p, spots[c], hull.seed, nullptr));
    };
    // Un bloc loin de la surface n'a pas besoin de détail : on ne garde que son signe.
    const double reach = 0.866 * B * cell * 1.45 + 6;
    std::vector<uint8_t> hot(size_t(b[0]) * size_t(b[1]) * size_t(b[2]), 0);
    for (int pass = 0; pass < 2; ++pass) for (int k = 0; k < b[2]; ++k) for (int j = 0; j < b[1]; ++j) for (int i = 0; i < b[0]; ++i) {
        uint8_t& h = hot[(size_t(k) * size_t(b[1]) + size_t(j)) * size_t(b[0]) + size_t(i)];
        double mid = 0;
        if (pass == 0) { mid = value(i * B + B / 2, j * B + B / 2, k * B + B / 2); h = dabs(mid) <= reach; }
        if (pass == 0 ? h || mid > 0 : !h) continue;
        for (int w = 0; w <= B; ++w) for (int v = 0; v <= B; ++v) for (int u = 0; u <= B; ++u) {
            float& q = d[size_t(k * B + w) * slab + size_t(j * B + v) * row + size_t(i * B + u)];
            if (pass == 0) q = -1e6f; else if (dabs(q) > 1e5) q = float(value(i * B + u, j * B + v, k * B + w));
        }
    }
}

double Field::at(V3 p) const {
    const double x = (p.x - lo.x) / cell, y = (p.y - lo.y) / cell, z = (p.z - lo.z) / cell;
    if (x < 0 || y < 0 || z < 0 || x >= n[0] - 1 || y >= n[1] - 1 || z >= n[2] - 1) return 1e6;
    const int i = int(x), j = int(y), k = int(z);
    const size_t row = size_t(n[0]), slab = row * size_t(n[1]), o = size_t(k) * slab + size_t(j) * row + size_t(i);
    auto g = [&](size_t q) { return mix(mix(double(d[q]), double(d[q + 1]), x - i), mix(double(d[q + row]), double(d[q + row + 1]), x - i), y - j); };
    return mix(g(o), g(o + slab), z - k);
}

float Field::top(int i, int j) const {
    const size_t row = size_t(n[0]), slab = row * size_t(n[1]), c = size_t(j) * row + size_t(i);
    for (int k = n[2] - 2; k >= 0; --k) {
        const double here = d[size_t(k) * slab + c], over = d[size_t(k + 1) * slab + c];
        if (here < 0 && over >= 0) return float(lo.z + (k + (dabs(over) > 1e5 || dabs(here) > 1e5 ? 0.5 : here / (here - over))) * cell);
    }
    return -1e6f;
}

double Field::lift(double x, double y, double* bottom) const {
    const double u = (x - lo.x) / cell, v = (y - lo.y) / cell;
    if (d.empty() || !(u >= 0 && v >= 0 && u < n[0] - 1 && v < n[1] - 1)) return -1e6;
    const int i = int(u), j = int(v);
    const size_t row = size_t(n[0]), slab = row * size_t(n[1]), c = size_t(j) * row + size_t(i);
    auto g = [&](int k) { const size_t o = size_t(k) * slab + c; return mix(mix(double(d[o]), double(d[o + 1]), u - i), mix(double(d[o + row]), double(d[o + row + 1]), u - i), v - j); };
    double over = g(n[2] - 1);
    for (int k = n[2] - 2; k >= 0; --k) {
        const double here = g(k);
        if (here < 0 && over >= 0) {
            const double top = lo.z + (k + here / (here - over)) * cell;
            if (!bottom) return top;
            over = here;
            for (*bottom = lo.z; --k >= 0; ) { const double next = g(k); if (next >= 0) { *bottom = lo.z + (k + next / (next - over)) * cell; break; } over = next; }
            return top;
        }
        over = here;
    }
    return -1e6;
}

namespace {

// Dans une case, les arêtes franchies se suivent de face en face et ferment une ou plusieurs boucles. Chaque boucle a son
// sommet : deux morceaux de peau qui se frôlent dans la même case ne sont jamais cousus ensemble.
const int kEdge[12][2] = {{0, 1}, {2, 3}, {4, 5}, {6, 7}, {0, 2}, {1, 3}, {4, 6}, {5, 7}, {0, 4}, {1, 5}, {2, 6}, {3, 7}};
const int kFace[6][4][2] = {  // coin, puis arête vers le coin suivant
    {{0, 4}, {2, 10}, {6, 6}, {4, 8}}, {{1, 5}, {3, 11}, {7, 7}, {5, 9}}, {{0, 0}, {1, 9}, {5, 2}, {4, 8}},
    {{2, 1}, {3, 11}, {7, 3}, {6, 10}}, {{0, 0}, {1, 5}, {3, 1}, {2, 4}}, {{4, 2}, {5, 7}, {7, 3}, {6, 6}}};
int loops(int inside, int flipped, int8_t (&who)[12]) {
    int root[12];
    for (int e = 0; e < 12; ++e) root[e] = (inside >> kEdge[e][0] & 1) != (inside >> kEdge[e][1] & 1) ? e : -1;
    auto top = [&](int e) { while (root[e] != e) e = root[e]; return e; };
    for (int k = 0; k < 6; ++k) {
        const auto& f = kFace[k];
        int hit = 0, some[4];
        for (int m = 0; m < 4; ++m) if (root[f[m][1]] >= 0) some[hit++] = f[m][1];
        if (hit == 2) root[top(some[0])] = top(some[1]);
        // Face ambiguë : les deux coins pleins restent séparés, des deux côtés de la face, sauf si on demande l'inverse.
        const int kept = flipped >> k & 1 ? 0 : 1;
        if (hit == 4) for (int m = 0; m < 4; ++m) if ((inside >> f[m][0] & 1) == kept) root[top(f[(m + 3) % 4][1])] = top(f[m][1]);
    }
    int n = 0, name[12];
    for (int& q : name) q = -1;
    for (int e = 0; e < 12; ++e) {
        who[e] = -1;
        if (root[e] < 0) continue;
        int& q = name[top(e)];
        if (q < 0) q = n++;
        who[e] = int8_t(q);
    }
    return n;
}

// Ce qui est plein : une miette de roche qui ne tient à rien disparaît, une poche d'air sans issue est rebouchée. Personne ne
// verrait la seconde, et tout le monde verrait la première.
std::vector<uint8_t> solids(const Field& f) {
    const int* n = f.n;
    const int64_t row = n[0], slab = row * n[1];
    enum : uint8_t { Air, Rock, OpenAir, HeldRock };
    std::vector<uint8_t> s(f.d.size());
    for (size_t i = 0; i < s.size(); ++i) s[i] = f.d[i] < 0 ? Rock : Air;
    struct At { int i, j, k; };
    std::vector<At> todo;
    // L'air passe aussi par les diagonales d'une face, comme le tissage ; la roche non.
    auto flood = [&](uint8_t from, uint8_t to, int reach) {
        for (int k = 0; k < n[2]; ++k) for (int j = 0; j < n[1]; ++j) for (int i = 0; i < n[0]; ++i) {
            if (k && k + 1 < n[2] && j && j + 1 < n[1] && i && i + 1 < n[0]) { i = n[0] - 2; continue; }
            uint8_t& q = s[size_t(k * slab + j * row + i)];
            if (q == from) { q = to; todo.push_back({i, j, k}); }
        }
        while (!todo.empty()) {
            const At c = todo.back(); todo.pop_back();
            for (int w = -1; w <= 1; ++w) for (int v = -1; v <= 1; ++v) for (int u = -1; u <= 1; ++u) {
                const int far = u * u + v * v + w * w;
                const At o{c.i + u, c.j + v, c.k + w};
                if (!far || far > reach || o.i < 0 || o.j < 0 || o.k < 0 || o.i >= n[0] || o.j >= n[1] || o.k >= n[2]) continue;
                uint8_t& q = s[size_t(o.k * slab + o.j * row + o.i)];
                if (q == from) { q = to; todo.push_back(o); }
            }
        }
    };
    flood(Rock, HeldRock, 1);
    for (uint8_t& q : s) if (q == Rock) q = Air;
    flood(Air, OpenAir, 2);
    for (uint8_t& q : s) q = q != OpenAir;
    return s;
}

// Tisse la surface d'un volume ; rend les endroits où la peau reste repliée, trop étroits pour la maille.
template <class Dist>
std::vector<V3> stitch(const Field& f, const Dist& dist, Net& out) {
    out.v.clear(); out.idx.clear();
    const int* n = f.n;
    const size_t row = size_t(n[0]), slab = row * size_t(n[1]);
    const std::vector<uint8_t> solid = solids(f);
    struct Crossed { uint32_t node = 0, first = 0; int parts = 0; uint8_t inside = 0, flipped = 0; int8_t who[12] = {}; };
    std::vector<int32_t> id(f.d.size(), -1);
    std::vector<Crossed> cells;
    auto corner = [&](size_t o, int c) { return o + size_t(c & 1) + size_t(c >> 1 & 1) * row + size_t(c >> 2) * slab; };
    for (int k = 0; k + 1 < n[2]; ++k) for (int j = 0; j + 1 < n[1]; ++j) for (int i = 0; i + 1 < n[0]; ++i) {
        const size_t o = size_t(k) * slab + size_t(j) * row + size_t(i);
        int inside = 0;
        for (int c = 0; c < 8; ++c) inside |= solid[corner(o, c)] << c;
        if (inside == 0 || inside == 255) continue;
        Crossed q;
        q.node = uint32_t(o); q.inside = uint8_t(inside);
        q.parts = loops(inside, 0, q.who);
        id[o] = int32_t(cells.size());
        cells.push_back(q);
    }
    // Deux cases voisines qui joignent toutes deux les quatre arêtes d'une même face y coudraient quatre facettes sur une seule
    // arête : on lit alors cette face dans l'autre sens, des deux côtés.
    auto spans = [&](const Crossed& q, int face) {
        for (int m = 1; m < 4; ++m) if (q.who[kFace[face][m][1]] != q.who[kFace[face][0][1]]) return false;
        return q.who[kFace[face][0][1]] >= 0;
    };
    const size_t step[3] = {1, row, slab};
    for (size_t c = 0; c < cells.size(); ++c) for (int a = 0; a < 3; ++a) {
        const int32_t to = id[cells[c].node + step[a]];
        if (to < 0 || !spans(cells[c], 2 * a + 1) || !spans(cells[size_t(to)], 2 * a)) continue;
        Crossed &q = cells[c], &r = cells[size_t(to)];
        q.flipped = uint8_t(q.flipped | 1 << (2 * a + 1)); r.flipped = uint8_t(r.flipped | 1 << (2 * a));
        q.parts = loops(q.inside, q.flipped, q.who); r.parts = loops(r.inside, r.flipped, r.who);
    }
    for (auto& q : cells) {
        q.first = uint32_t(out.v.size());
        double v[8];
        for (int c = 0; c < 8; ++c) v[c] = double(f.d[corner(q.node, c)]);
        V3 sum[4] = {{0, 0, 0}, {0, 0, 0}, {0, 0, 0}, {0, 0, 0}};
        int hits[4] = {0, 0, 0, 0};
        for (int e = 0; e < 12; ++e) {
            if (q.who[e] < 0) continue;
            const int a = kEdge[e][0], b = kEdge[e][1], w = q.who[e];
            const double t = v[a] / (v[a] - v[b]);
            auto at = [&](int bit) { return mix(double(a >> bit & 1), double(b >> bit & 1), t); };
            sum[w] = sum[w] + V3{at(0), at(1), at(2)};
            ++hits[w];
        }
        const V3 o = f.node(int(q.node % row), int(q.node % slab / row), int(q.node / slab));
        for (int p = 0; p < q.parts; ++p) { NetVertex made; made.p = o + sum[p] * (f.cell / hits[p]); out.v.push_back(made); }
    }
    // Chaque arête franchie de la grille porte une facette : quatre cases l'entourent, chacune y met le sommet de sa boucle.
    struct Quad { uint32_t v[4]; bool out; };
    std::vector<Quad> quads;
    static const int side[3][4] = {{3, 2, 0, 1}, {7, 5, 4, 6}, {11, 10, 8, 9}};
    for (int k = 1; k + 1 < n[2]; ++k) for (int j = 1; j + 1 < n[1]; ++j) for (int i = 1; i + 1 < n[0]; ++i) {
        const size_t o = size_t(k) * slab + size_t(j) * row + size_t(i);
        for (int a = 0; a < 3; ++a) {
            const bool in0 = solid[o], in1 = solid[o + step[a]];
            if (in0 == in1) continue;
            const size_t u = step[(a + 1) % 3], w = step[(a + 2) % 3], four[4] = {o - u - w, o - w, o, o - u};
            Quad q;
            q.out = in0;
            for (int c = 0; c < 4; ++c) { const Crossed& cell = cells[size_t(id[four[c]])]; q.v[c] = cell.first + uint32_t(cell.who[side[a][c]]); }
            quads.push_back(q);
        }
    }
    const double e = f.cell * 0.30;
    for (auto& q : out.v) {
        // Quatre mesures donnent à la fois la pente du champ et l'écart à la surface.
        const double a = dist(q.p + V3{e, -e, -e}), b = dist(q.p + V3{-e, -e, e}), c = dist(q.p + V3{-e, e, -e}), g = dist(q.p + V3{e, e, e});
        const V3 slope{a - b - c + g, -a - b + c + g, -a + b - c + g};
        const double steep = len3(slope) / (4 * e), here = 0.25 * (a + b + c + g);
        q.n = norm3(slope);
        q.p = q.p - q.n * clamp(here / dmax(0.35, steep), -0.6 * f.cell, 0.6 * f.cell);
    }
    // Une facette se coupe par celle de ses diagonales qui laisse ses deux moitiés tournées vers le dehors. Là où aucune ne
    // convient, la peau est froissée : ses sommets reviennent vers leurs voisins, puis on recoupe. Deux parois plus proches
    // qu'une maille trompent la pente du champ ; un sommet déplacé prend donc la normale de ses propres facettes.
    static const int cut[2][6] = {{0, 1, 2, 0, 2, 3}, {0, 1, 3, 1, 2, 3}};
    auto turned = [&](uint32_t a, uint32_t b, uint32_t c) {
        const V3 g = cross3(out.v[b].p - out.v[a].p, out.v[c].p - out.v[a].p);
        const double l = len3(g);
        return l < 4e-3 ? -1 : dot3(g, norm3(out.v[a].n + out.v[b].n + out.v[c].n)) / l;
    };
    out.idx.resize(quads.size() * 6);
    auto split = [&](size_t k) {   // la meilleure coupe d'une facette ; rend sa plus mauvaise moitié
        const Quad& q = quads[k];
        double score = -9;
        for (auto& way : cut) {
            uint32_t t[6];
            for (int c = 0; c < 6; ++c) t[c] = q.v[way[c]];
            if (!q.out) { std::swap(t[1], t[2]); std::swap(t[4], t[5]); }
            const double s = dmin(turned(t[0], t[1], t[2]), turned(t[3], t[4], t[5]));
            if (s > score) { score = s; for (size_t c = 0; c < 6; ++c) out.idx[k * 6 + c] = t[c]; }
        }
        return score;
    };
    std::vector<uint8_t> creased(out.v.size(), 0);
    std::vector<uint32_t> rough, touched;   // sommets froissés ; facettes à revoir
    auto mark = [&](size_t k) { for (uint32_t c : quads[k].v) if (!creased[c]) { creased[c] = 1; rough.push_back(c); } };
    for (size_t k = 0; k < quads.size(); ++k) if (split(k) < 0.10) mark(k);
    if (!rough.empty()) {
        std::vector<uint32_t> first(out.v.size() + 1, 0), around;   // les facettes autour de chaque sommet
        for (auto& q : quads) for (uint32_t c : q.v) ++first[c + 1];
        for (size_t i = 0; i < out.v.size(); ++i) first[i + 1] += first[i];
        around.resize(first.back());
        std::vector<uint32_t> at(first.begin(), first.end() - 1);
        for (size_t k = 0; k < quads.size(); ++k) for (uint32_t c : quads[k].v) around[at[c]++] = uint32_t(k);
        std::vector<V3> moved;
        for (int pass = 0; pass < 40 && !rough.empty(); ++pass) {
            // Un pli tenace se défroisse avec ses voisins.
            if (pass >= 8) for (size_t i = 0, n = rough.size(); i < n; ++i) for (uint32_t e = first[rough[i]]; e < first[rough[i] + 1]; ++e) mark(around[e]);
            std::sort(rough.begin(), rough.end());
            moved.clear(); touched.clear();
            for (uint32_t i : rough) {
                V3 mean{0, 0, 0};
                int near = 0;
                for (uint32_t e = first[i]; e < first[i + 1]; ++e) {
                    const Quad& q = quads[around[e]];
                    touched.push_back(around[e]);
                    for (int c = 0; c < 4; ++c) if (q.v[c] == i) { mean = mean + out.v[q.v[(c + 1) % 4]].p + out.v[q.v[(c + 3) % 4]].p; near += 2; }
                }
                moved.push_back(near ? mix3(out.v[i].p, mean * (1.0 / near), 0.55) : out.v[i].p);
            }
            for (size_t m = 0; m < rough.size(); ++m) out.v[rough[m]].p = moved[m];
            for (uint32_t i : rough) {
                V3 mean{0, 0, 0};
                for (uint32_t e = first[i]; e < first[i + 1]; ++e) for (size_t t = size_t(around[e]) * 6, z = t + 6; t < z; t += 3) {
                    const uint32_t a = out.idx[t], b = out.idx[t + 1], c = out.idx[t + 2];
                    if (a == i || b == i || c == i) mean = mean + cross3(out.v[b].p - out.v[a].p, out.v[c].p - out.v[a].p);
                }
                if (len3(mean) > 1e-6) out.v[i].n = norm3(mean);
            }
            for (uint32_t i : rough) creased[i] = 0;
            rough.clear();
            std::sort(touched.begin(), touched.end());
            touched.erase(std::unique(touched.begin(), touched.end()), touched.end());
            for (uint32_t k : touched) if (split(k) < 0.10) mark(k);
        }
    }
    std::vector<V3> tight;
    for (uint32_t i : rough) tight.push_back(out.v[i].p);
    // Une miette de quelques facettes, détachée du corps par le tissage, n'est pas de la peau.
    std::vector<uint32_t> root(out.v.size()), size(out.v.size(), 0);
    for (size_t i = 0; i < root.size(); ++i) root[i] = uint32_t(i);
    auto whole = [&](uint32_t i) { while (root[i] != i) i = root[i] = root[root[i]]; return i; };
    for (auto& q : quads) for (int c = 1; c < 4; ++c) root[whole(q.v[c])] = whole(q.v[0]);
    for (auto& q : quads) ++size[whole(q.v[0])];
    std::vector<uint32_t> to(out.v.size(), 0);
    size_t kept = 0, used = 0;
    for (size_t i = 0; i < out.v.size(); ++i) if (size[whole(uint32_t(i))] >= 100) { to[i] = uint32_t(kept); out.v[kept++] = out.v[i]; }
    for (size_t k = 0; k < quads.size(); ++k) if (size[whole(quads[k].v[0])] >= 100) for (size_t c = 0; c < 6; ++c) out.idx[used++] = to[out.idx[k * 6 + c]];
    out.v.resize(kept); out.idx.resize(used);
    return tight;
}

}  // namespace

Net weave(const Hull& hull, Field f, const Cover& cover, std::vector<uint8_t>& buried) {
    Net out;
    buried.clear();
    const int* n = f.n;
    if (f.d.empty()) return out;
    const size_t row = size_t(n[0]), slab = row * size_t(n[1]);
    // Le volume tel que le sol le laisse voir : la matière monte sous une terrasse et ne dépasse jamais du plafond. Une colonne ne
    // compte que près de sa propre nappe : sous un surplomb ou au-dessus d'un autre volume, elle n'a rien à dire.
    struct Press { double top = 0, lid = 0, rise = 0, sheet = 0; bool on = false; };
    auto press = [&](V3 p) {
        Press q;
        const double x = (p.x - f.lo.x) / f.cell, y = (p.y - f.lo.y) / f.cell;
        if (cover.top.size() != slab || !(x >= 0 && y >= 0 && x < n[0] - 1 && y < n[1] - 1)) return q;
        const int i = int(x), j = int(y);
        double all = 0;
        for (int c = 0; c < 4; ++c) {
            const size_t k = size_t(j + (c >> 1)) * row + size_t(i + (c & 1));
            const double w = ((c & 1) ? x - i : 1 - x + i) * ((c >> 1) ? y - j : 1 - y + j), top = cover.top[k];
            if (w <= 0 || p.z > top + 28 || p.z < dmin(top, cover.lid[k]) - 28) continue;
            q.top += w * top; q.lid += w * double(cover.lid[k]); q.rise += w * double(cover.rise[k]); q.sheet += w * cover.sheet[k]; all += w;
        }
        if (all < 1e-9) return q;
        q.top /= all; q.lid /= all; q.rise /= all; q.sheet /= all; q.on = true;
        return q;
    };
    auto sunk = [](const Press& q, double z) { return z - q.rise * smooth(q.top - dmax(6, 2 * q.rise), q.top, z); };
    auto dist = [&](V3 p) {
        const Press q = press(p);
        return q.on ? dmax(hull.dist({p.x, p.y, sunk(q, p.z)}), p.z - q.lid) : hull.dist(p);
    };
    if (cover.top.size() == slab) {
        std::vector<double> column(size_t(n[2]), 0.0);
        for (size_t c = 0; c < slab; ++c) {
            const double top = cover.top[c], lid = cover.lid[c], rise = cover.rise[c];
            if (top < -1e5) continue;
            for (int k = 0; k < n[2]; ++k) column[size_t(k)] = double(f.d[size_t(k) * slab + c]);
            for (int k = 0; k < n[2]; ++k) {
                const double z = f.lo.z + k * f.cell;
                if (z > top + 28 || z < dmin(top, lid) - 28) continue;
                const double u = clamp((sunk({top, lid, rise, 0, true}, z) - f.lo.z) / f.cell, 0, n[2] - 1.001);
                const size_t o = size_t(u);
                f.d[size_t(k) * slab + c] = float(dmax(rise > 0 ? mix(column[o], column[o + 1], u - double(o)) : column[size_t(k)], z - lid));
            }
        }
    }
    // Un pli plus étroit que la maille ne se défroisse pas : on le bouche, et l'on retisse.
    std::vector<V3> plugs;
    const double wide = 1.6 * f.cell;
    auto filled = [&](V3 p) {
        double d = dist(p);
        for (auto& q : plugs) d = dmin(d, len3(p - q) - wide);
        return d;
    };
    for (int go = 0; go < 6; ++go) {
        const std::vector<V3> tight = stitch(f, filled, out);
        out.folds = tight.size();
        for (V3 q : tight) {
            plugs.push_back(q);
            const V3 o = (q - f.lo) * (1 / f.cell);
            for (int k = int(o.z) - 2; k <= int(o.z) + 3; ++k) for (int j = int(o.y) - 2; j <= int(o.y) + 3; ++j) for (int i = int(o.x) - 2; i <= int(o.x) + 3; ++i) {
                if (i < 0 || j < 0 || k < 0 || i >= n[0] || j >= n[1] || k >= n[2]) continue;
                float& d = f.d[size_t(k) * slab + size_t(j) * row + size_t(i)];
                d = float(dmin(double(d), len3(f.node(i, j, k) - q) - wide));
            }
        }
        if (tight.empty()) break;
    }
    buried.assign(out.v.size(), 0);
    for (size_t i = 0; i < out.v.size(); ++i) {
        NetVertex& q = out.v[i];
        const Press at = press(q.p);
        hull.dist(at.on ? V3{q.p.x, q.p.y, sunk(at, q.p.z)} : q.p, &q.skin);
        if (at.on && at.sheet > 0) {
            // Sous le sol, la peau prend sa couleur et ne porte plus de mousse pendante.
            const double under = at.sheet * smooth(1.5, 0.6, dmin(at.lid, at.top + at.rise) - q.p.z);
            buried[i] = uint8_t(std::floor(255 * under * smooth(0.10, 0.35, q.n.z) + 0.5));
            q.skin.moss *= 1 - under;
        }
        double ao = 0;
        for (double r : {5.0, 12.0, 26.0, 52.0, 90.0}) ao += dmax(0, r - dmin(f.at(q.p + q.n * r), r)) / r;
        q.ao = sat(1 - 0.207 * ao);
    }
    return out;
}

// La mousse pend des arêtes et des dessous, par rideaux : une plaque entière en porte, la voisine reste nue.
std::vector<Beard> beards(const Net& net, uint32_t seed) {
    std::vector<Beard> all;
    for (size_t i = 0; i < net.v.size(); ++i) {
        const NetVertex& q = net.v[i];
        const double edge = smooth(0.42, 0.12, q.n.z) * smooth(-0.97, -0.70, q.n.z);
        if (q.skin.moss < 0.35 || edge <= 0 || q.p.z < 12) continue;
        const double curtain = smooth(0.02, 0.34, noise3(q.p.x / 24, q.p.y / 24, q.p.z / 40, seed + 951) + 0.12);
        Rng rng(key(seed, 952, int64_t(std::floor(q.p.x * 8)), int64_t(std::floor(q.p.y * 8)), int64_t(std::floor(q.p.z * 8))));
        if (!rng.chance(0.62 * edge * curtain * q.skin.moss)) continue;
        Beard b;
        const double u = rng.u(), full = mix(5, 52, u * u * (0.35 + 0.65 * curtain));
        b.length = dmin(full, 0.55 * (q.p.z - 2));
        b.width = 1.5 + 0.13 * b.length;
        b.p = q.p + V3{0, 0, 0.8};
        b.out = unit_of({q.n.x, q.n.y});
        all.push_back(b);
    }
    return all;
}

}  // namespace aelyra::world
