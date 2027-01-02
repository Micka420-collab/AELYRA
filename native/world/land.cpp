#include "land.h"

#include "fields.h"

#include <algorithm>

namespace aelyra::world {
namespace {

constexpr int kC = 505;                 // grille grossière, 32 m
constexpr double kCoarse = 32, kBlend = 520;
enum { Grass, Earth, Rock, Snow, Sand, Mud, Ash, Paving };  // hors d'Oréa, la quatrième matière est la neige

double turn(V2 p) { const double u = datan2(p.y, p.x) / kTau * 24; return u < 0 ? u + 24 : u; }

}  // namespace

int Land::look(const std::string& id) const { for (size_t i = 0; i < look_ids_.size(); ++i) if (look_ids_[i] == id) return int(i); return -1; }

bool Land::begin(const Json& bundle, const World& w) {
    orea = &w;
    seed = uint64_t(bundle["recipe"]["seed"].num(1));      // ces terres sont connues de tous : elles ne changent pas avec la graine cherchée
    table_ = bundle["land"]; plots_ = bundle["plots"]; zones_ = bundle["zones"]; cities_ = bundle["cities"]; ronde_ = bundle["ronde"];
    if (!ronde.load(ronde_, zones_)) { error = ronde.error; return false; }
    const Fields f{"land.json", error};
    if (!f.only(table_, {"schema_version", "status", "note", "outer", "inner", "ridge", "fracture", "orea_sea", "river_from_km2", "snow_y_m", "milieu", "stops", "lauze", "jetty", "trails", "countries", "biomes"}) ||
        !f.only(table_["outer"], {"note", "bank_m", "rough_m", "open"}) || !f.only(table_["inner"], {"note", "bank_m", "rough_m"}) || !f.only(table_["stops"], {"note", "props"}) ||
        !f.list(table_, "countries", 1, 64) || !f.list(table_, "trails", 1, 64)) return false;
    // Chaque tour du monde compte vingt-quatre valeurs, de quinze degrés en quinze degrés.
    const auto loop = [&](const char* side, const char* key, double lo, double hi, Loop& out) {
        const Json& a = table_[side][key];
        if (a.kind != Json::Array || a.items.size() != 24) return f.refuse(std::string(side) + "." + key + " : vingt-quatre valeurs sont attendues");
        for (auto& v : a.items) { double x; if (!f.value(v, std::string(side) + "." + key, lo, hi, x)) return false; out.c.push_back(x); }
        return true;
    };
    const Json &r = table_["ridge"], &hole = table_["fracture"], &sea = table_["orea_sea"], &village = table_["lauze"], &snow = table_["snow_y_m"];
    double yaw_deg;
    if (!Fields{"land.json : ridge", error}.only(r, {"name", "note", "height_m", "lane_half_m", "slope_m"}) || !Fields{"land.json : fracture", error}.only(hole, {"name", "note", "r_m", "wobble_m", "depth_m", "lip_m", "sea_lip_m", "breach_to_m", "mist_m"}) ||
        !Fields{"land.json : orea_sea", error}.only(sea, {"note", "shore_m", "wobble_m", "depth_m"}) || !Fields{"land.json : lauze", error}.only(village, {"name", "note", "p", "yaw_deg", "r_m", "z_m", "crest_m", "crest_at_m"})) return false;
    if (!loop("outer", "bank_m", -100, 800, bank_[0]) || !loop("inner", "bank_m", -100, 800, bank_[1]) || !loop("outer", "rough_m", 0, 800, rough_[0]) ||
        !loop("inner", "rough_m", 0, 800, rough_[1]) || !loop("outer", "open", 0, 1, open_) ||
        !f.number(r, "height_m", 2, 60, ridge_h_) || !f.number(r, "lane_half_m", 200, 400, lane_half_) || !f.number(r, "slope_m", 4, 60, ridge_slope_) ||
        !f.number(hole, "r_m", 200, 2500, fr_) || !f.number(hole, "wobble_m", 0, 400, fw_) || !f.number(hole, "depth_m", 100, 2000, fdepth_) || !f.number(hole, "lip_m", 0, 100, flip_) ||
        !f.number(hole, "sea_lip_m", -50, 20, fsea_) || !f.number(hole, "breach_to_m", 400, 4000, breach_) ||
        !f.number(sea, "shore_m", 2300, 4000, sea_r_) || !f.number(sea, "wobble_m", 0, 600, sea_w_) || !f.number(sea, "depth_m", 5, 200, sea_z_) ||
        !f.number(table_, "river_from_km2", 0.05, 50, spring_) || !f.pair(table_, "snow_y_m", -8064, 8064, snow_lo_, snow_hi_) ||
        !f.point(village["p"], "lauze.p", 8064, 8064, lauze_p) || !f.number(village, "yaw_deg", -360, 360, yaw_deg) || !f.number(village, "r_m", 60, 400, lauze_r) ||
        !f.number(village, "z_m", 2, 200, lauze_z) || !f.number(village, "crest_m", 0, 200, crest_) || !f.number(village, "crest_at_m", 100, 900, crest_at_)) return false;
    if (snow.items[0].num() == snow.items[1].num() || breach_ <= fr_) return f.refuse("snow_y_m ou breach_to_m : plage vide");
    spring_ *= 1e6; lauze_yaw = yaw_deg * kPi / 180;
    if (gap_too_small()) return f.refuse("lane_half_m : les deux pistes se toucheraient");
    static const char* const kMat[World::kLayers] = {"grass", "earth", "rock", "snow", "sand", "mud", "ash", "paving"};
    for (auto& b : table_["biomes"].fields) {
        const Fields g{"land.json : biomes." + b.first, error};
        std::array<double, World::kLayers> m{};
        double sum = 0;
        if (!g.only(b.second, {"grass", "earth", "rock", "snow", "sand", "mud", "ash", "paving"})) return false;
        for (int i = 0; i < World::kLayers; ++i) { if (!g.number(b.second, kMat[i], 0, 1, m[size_t(i)], false)) return false; sum += m[size_t(i)]; }
        if (dabs(sum - 1) > 1e-6) return g.refuse("les matières ne font pas un");
        looks_.push_back(m); look_ids_.push_back(b.first);
    }
    for (auto& c : table_["countries"].items) {
        std::string side;
        Country k;
        k.id = c["id"].str(); k.name = c["name"].str(); k.biome = c["biome"].str(); k.zone = c["zone"].str(); k.look = look(k.biome);
        const Fields g{"land.json : " + (k.id.empty() ? std::string("pays sans identifiant") : k.id), error};
        if (!g.only(c, {"id", "name", "side", "from", "to", "biome", "zone", "note"}) || !g.word(c, "side", {"outer", "inner"}, side)) return false;
        k.side = side == "inner" ? -1 : 1;
        if (!g.number(c, "from", 0, 48, k.from) || !g.number(c, "to", 0, 48, k.to)) return false;
        if (k.id.empty() || k.to <= k.from) return g.refuse("un pays va de « from » à « to »");
        if (k.look < 0) return g.refuse("milieu inconnu : " + k.biome);
        for (auto& o : countries) if (o.id == k.id) return g.refuse("pays en double");
        countries.push_back(k);
    }
    if (countries.empty() || look("furrow") < 0 || look("breach") < 0 || look("lauze") < 0 || look("steppe") < 0) return f.refuse("pays ou milieux manquants");
    return load_sites() && load_cities(cities_, plots_, ronde, cities, error);
}

// Ce que les dernières étapes poseront : tout est lu ici, avant de bâtir. Une faute n'attend pas la cinquième étape pour se montrer.
bool Land::load_sites() {
    const Json &walk = table_["milieu"], &pier = table_["jetty"];
    const Fields f{"land.json : milieu", error}, q{"land.json : jetty", error};
    if (!f.only(walk, {"note", "lamp_step_m", "bench_every", "shelter_every", "width_m"}) || !f.number(walk, "lamp_step_m", 20, 2000, lamp_step_) || !f.whole(walk, "bench_every", 1, 100, bench_every_) ||
        !f.whole(walk, "shelter_every", 1, 100, shelter_every_) || !f.number(walk, "width_m", 2, 20, milieu_w_)) return false;
    if (!q.only(pier, {"name", "note", "from_orea_local_m", "bend_orea_local_m", "z_m", "width_m"}) || !q.number(pier, "z_m", 1.4, 20, jetty_z_) || !q.number(pier, "width_m", 2, 30, jetty_w_) ||
        !q.point(pier["from_orea_local_m"], "from_orea_local_m", 2016, 2016, jetty_from_) || !q.point(pier["bend_orea_local_m"], "bend_orea_local_m", 2016, 2016, jetty_bend_)) return false;
    for (auto& t : table_["trails"].items) {
        V2 p;
        const Fields g{"land.json : " + (t["id"].str().empty() ? std::string("sentier sans identifiant") : t["id"].str()), error};
        if (t["id"].str().empty() || !g.only(t, {"id", "name", "from", "to", "note"})) return g.refuse("id manque");
        if (t["to"].kind == Json::Array ? !g.point(t["to"], "to", 8000, 8000, p) : t["to"].str().empty() && !g.refuse("to manque")) return false;
    }
    for (auto& s : table_["stops"]["props"].fields) {
        const Fields g{"land.json : " + s.first, error};
        bool known = false;
        for (auto& o : ronde.stops) known = known || o.id == s.first;
        if (!known) return g.refuse("halte inconnue");
        for (auto& e : s.second.items) { std::string part; if (!g.only(e, {"part", "why", "note"}) || !g.word(e, "part", {"barrel", "mast", "stall", "brazier", "altar", "cairn", "boat", "well"}, part)) return false; }
    }
    for (auto& v : cities_["villages"].items) if (v["id"].str() == "village_lauze") {
        lauze.aloft = false; lauze.name = v["name"].str();
        if (!load_city(v, plots_, lauze, error)) { lauze.id.clear(); return false; }
    }
    return !lauze.id.empty() || Fields{"cities.json", error}.refuse("le plan de Lauze manque");
}

int Land::stage_count() const { return 6; }
const char* Land::stage_name(int i) const {
    static const char* const n[] = {"Tracer la Ronde", "Soulever les terres", "Laisser l'eau travailler", "Affiner le relief", "Dresser les haltes", "Bâtir les villes"};
    return i >= 0 && i < 6 ? n[i] : "";
}

// ---------------------------------------------------------------------------------------------- relief

double Land::fracture_edge(double a) const {
    const V2 e = polar(a, 2.3);
    return fr_ + fw_ * (noise(e.x + 9, e.y - 4, s32(20)) + 0.45 * noise(3 * e.x, 3 * e.y + 7, s32(21)));
}

// Le sol de l'anneau : deux pistes tassées, et la bosse qu'elles laissent entre elles.
double Land::lane_floor(V2 p, const Belt& b, double& weight) const {
    const double side = b.off >= 0 ? 1 : -1, l = side * b.off - b.gap;            // écart à l'axe de la piste, positif loin du milieu
    weight = 1 - smooth(lane_half_ + 6, lane_half_ + 170, l);
    if (weight <= 0) return 0;
    const double worn = b.z + 0.5 * fbm(p.x / 70, p.y / 70, s32(30), 3);
    const double top = -lane_half_ - ridge_slope_;
    if (l > -lane_half_) return worn;
    const double half = b.gap - lane_half_ - ridge_slope_;                        // demi-largeur du plat, au sommet
    const double wild = 5.5 * smooth(30, 150, half) * smooth(0, 60, top - l) * (0.5 + noise(p.x / 95, p.y / 95, s32(31)));
    return worn + (ridge_h_ + wild) * smooth(-lane_half_, top, l);
}

double Land::relief(V2 p) const {
    const Belt b = belt(p.x, p.y);
    const double r = len(p), u = turn(p);
    const bool out = b.off >= 0;
    const double away = dabs(b.off) - b.gap - lane_half_;                         // mètres depuis le bord de la piste
    const double bank = bank_[out ? 0 : 1].value(u), rough = rough_[out ? 0 : 1].value(u);
    const double lift = ridged(p.x / 1150, p.y / 1150, s32(1), 5) - 0.52, roll = fbm(p.x / 700, p.y / 700, s32(2), 4);
    double h;
    if (out) {
        // Le talus, puis les montagnes ou la mer.
        const double sea = open_.value(u);
        h = bank + rough * (1.5 * lift * smooth(60, 900, away) + 0.45 * roll);
        h += rough * 0.75 * smooth(500, 1900, away) * (1 - sea);
        h = mix(h, -30 + 6 * roll, sea * smooth(620, 1250, away + 160 * roll));
        h = mix(b.z, h, smooth(-20, 210 + 0.5 * dabs(bank - b.z), away));
    } else {
        h = bank + rough * (1.2 * lift * smooth(60, 800, away) + 0.7 * roll);
        h = mix(b.z, h, smooth(-20, 230 + 0.6 * dabs(bank - b.z), away));
        // La Fracture : le bord se relève, se fend, puis tout tombe.
        const double edge = fracture_edge(u * kTau / 24), t = r - edge;
        if (t < breach_ - fr_ + 400) {
            const double wet = 1 - smooth(-14, 4, bank);                              // côté mer
            const double lip = mix(h + flip_, fsea_ + 1.5 * roll, wet);
            h = mix(lip, h, smooth(0, mix(620, 380, wet), t));
            const double vein = dabs(noise(p.x / 360 + 0.6 * roll, p.y / 360, s32(3)));
            const double split = (1 - smooth(0.012, 0.075, vein)) * (1 - smooth(300, breach_ - fr_, t)) * (1 - wet);
            h -= 46 * split * smooth(-60, 120, t);
            if (t < 0) h = lip - 95 * smooth(0, 46, -t) - (fdepth_ - 95) * smooth(30, 480, -t + 60 * lift) + 16 * noise(p.x / 60, p.y / 60, s32(4)) * smooth(0, 60, -t);
        }
    }
    // La mer où Oréa s'est arrêtée : son rivage ne suit pas le bord carré de la carte détaillée.
    if (!out) {
        const V2 l = p - ronde.orea;
        const double d = std::sqrt(std::sqrt(sq(sq(l.x)) + sq(sq(l.y)))) + sea_w_ * (1.4 * roll + 0.5 * noise(p.x / 210, p.y / 210, s32(7)));
        const double k = 1 - smooth(sea_r_ - 330, sea_r_ + 240, d);
        h = mix(h, dmin(h, -sea_z_ + 3 * roll), k * (1 - lauze_shelter(p)));
        // La vallée de Lauze : un fer à cheval de collines, ouvert vers la mer et vers Oréa.
        const V2 v = p - lauze_p;
        const double e = len(v);
        if (e < crest_at_ + 320) {
            const double open = dot(unit_of(v), unit_of(ronde.orea - lauze_p));
            h = mix(h, lauze_z + 5 * roll, lauze_shelter(p));
            h += crest_ * (0.85 + 0.5 * roll + 0.4 * lift) * smooth(lauze_r + 14, crest_at_, e) * (1 - smooth(crest_at_ + 30, crest_at_ + 300, e)) * (1 - smooth(0.12, 0.62, open));
        }
    }
    return h;
}

bool Land::river_at(double x, double y, double& d, double& z, double& w) const {
    if (reaches_.empty()) return false;
    d = 1e9;
    for (const uint32_t* i = near_river_.begin(x, y); i != near_river_.end(x, y); ++i) {
        const Reach& r = reaches_[*i];
        double t;
        const double e = seg_dist({x, y}, {r.a.x, r.a.y}, {r.b.x, r.b.y}, &t);
        if (e < d) { d = e; z = mix(r.a.z, r.b.z, t); w = mix(r.wa, r.wb, t); }
    }
    return d < 60;
}

void Land::run_stage(int stage) {
    if (stage == 0) {
        off_ = Grid<float>(kC, kCoarse); gap_ = off_; lane_z_ = off_;
        for (size_t k = 0; k < off_.v.size(); ++k) {
            const V2 p = off_.node(k);
            // Pied de la perpendiculaire sur la ligne médiane.
            double a = len(p) > 1 ? datan2(p.y, p.x) : 0;
            V2 m, d;
            for (int n = 0; n < 4; ++n) {
                m = ronde.ring.at(a, 0, &d);
                if (len(p) < 3600) break;
                a += dot(p - m, d) / dot(d, d);
            }
            m = ronde.ring.at(a, 0, &d);
            const V2 t = unit_of(d);
            off_.v[k] = float(len(p) < 3600 ? len(p) - len(m) : dot(p - m, V2{t.y, -t.x}));
            gap_.v[k] = float(ronde.ring.gap(a)); lane_z_.v[k] = float(ronde.ring.z(a));
        }
        prints = ronde.footprints();
        near_print_.build(prints.size(), [&](size_t i) { return V3{prints[i].p.x, prints[i].p.y, prints[i].r * 1.75}; });
    } else if (stage == 1) {
        coarse_target_ = Grid<float>(kC, kCoarse); hard_ = coarse_target_;
        for (size_t k = 0; k < coarse_target_.v.size(); ++k) {
            const V2 p = coarse_target_.node(k);
            const double u = turn(p), rough = rough_[off_.v[k] >= 0 ? 0 : 1].value(u);
            coarse_target_.v[k] = float(relief(p));
            hard_.v[k] = float(clamp(0.25 + rough / 420 + 0.25 * noise(p.x / 500, p.y / 500, s32(5)) + 0.4 * (1 - smooth(1000, 1900, len(p))), 0.05, 0.95));
        }
        coarse_ = coarse_target_;
    } else if (stage == 2) {
        std::vector<uint8_t> keep(coarse_.v.size());
        for (size_t k = 0; k < keep.size(); ++k) keep[k] = dabs(dabs(off_.v[k]) - gap_.v[k]) < lane_half_ + 20 || dabs(off_.v[k]) < gap_.v[k] || in_orea(coarse_.node(k).x, coarse_.node(k).y, -60) || len(coarse_.node(k)) < fr_ + 60;
        ErodeParams p;
        p.iterations = 16; p.strength = 0.010; p.relax = 0.14; p.seed = s32(6);
        erode(coarse_, coarse_target_, hard_, keep, p);
    } else if (stage == 3) {
        Grid<float> fine(kN, kCell);
        for (size_t k = 0; k < fine.v.size(); ++k) fine.v[k] = float(relief(fine.node(k)));
        base_ = refine(coarse_, coarse_target_, fine);
        // Rivières du Dedans : l'eau descend vers la Fracture ou vers la mer, et se perd dans la terre tassée des pistes.
        std::vector<uint8_t> sink(coarse_.v.size());
        for (size_t k = 0; k < sink.size(); ++k) {
            const V2 p = coarse_.node(k);
            sink[k] = coarse_.v[k] <= 0 || (dabs(off_.v[k]) < gap_.v[k] + lane_half_ + 40) || len(p) < fr_ + 40;
        }
        Flow flow;
        route_flow(coarse_, sink, s32(8), flow);
        std::vector<uint8_t> seen(sink.size(), 0), fed(sink.size(), 0);
        for (size_t k = 0; k < sink.size(); ++k) if (flow.area[k] >= spring_ && flow.down[k] >= 0) fed[size_t(flow.down[k])] = 1;
        for (int32_t start : flow.order) {
            if (flow.area[size_t(start)] < spring_ || fed[size_t(start)] || sink[size_t(start)] || off_.v[size_t(start)] > 0) continue;
            River r;
            std::vector<V2> line;
            std::vector<float> wide;
            for (int32_t k = start; k >= 0; k = flow.down[size_t(k)]) {
                line.push_back(coarse_.node(size_t(k)));
                wide.push_back(float(clamp(2.4 + 3.6 * std::sqrt(double(flow.area[size_t(k)]) / 1e6), 3, 18)));
                if (seen[size_t(k)] || sink[size_t(k)]) break;
                seen[size_t(k)] = 1;
            }
            if (line.size() < 12) continue;
            // Deux passages de Chaikin : la rivière ne suit plus les huit directions de la grille.
            for (int pass = 0; pass < 2; ++pass) {
                std::vector<V2> soft{line[0]};
                std::vector<float> w{wide[0]};
                for (size_t i = 0; i + 1 < line.size(); ++i) { soft.push_back(line[i] * 0.75 + line[i + 1] * 0.25); soft.push_back(line[i] * 0.25 + line[i + 1] * 0.75); w.push_back(wide[i]); w.push_back(wide[i + 1]); }
                soft.push_back(line.back()); w.push_back(wide.back());
                line = soft; wide = w;
            }
            double z = 1e9;
            for (size_t i = 0; i < line.size(); ++i) {
                const V2 warp{16 * noise(line[i].x / 120, line[i].y / 120, s32(9)), 16 * noise(line[i].x / 120, line[i].y / 120, s32(10))};
                const V2 p = line[i] + warp * smooth(0, 60, dmin(double(i), double(line.size() - 1 - i)) * 8);
                z = dmin(z, base_.cubic(p.x, p.y) - 1.1);
                r.pts.push_back({p.x, p.y, z}); r.width.push_back(wide[i]);
            }
            rivers.push_back(r);
        }
        for (auto& r : rivers) for (size_t i = 0; i + 1 < r.pts.size(); ++i) reaches_.push_back({r.pts[i], r.pts[i + 1], double(r.width[i]), double(r.width[i + 1])});
        near_river_.build(reaches_.size(), [&](size_t i) { const Reach& r = reaches_[i]; return V3{(r.a.x + r.b.x) / 2, (r.a.y + r.b.y) / 2, 62 + dist({r.a.x, r.a.y}, {r.b.x, r.b.y})}; });
        coarse_target_ = Grid<float>(); hard_ = coarse_target_;
    } else if (stage == 4) {
        stage_sites();
    } else if (stage == 5) {
        for (auto& c : cities) c.build(seed);
    }
}

double Land::height(double x, double y) const {
    const V2 p{x, y}, l = p - ronde.orea;
    const double qx = dabs(l.x) - 2016, qy = dabs(l.y) - 2016, q = qx > 0 || qy > 0 ? hypot2(dmax(qx, 0), dmax(qy, 0)) : dmax(qx, qy);  // distance au carré d'Oréa
    const Belt b = belt(x, y);
    double weight;
    const double floor = lane_floor(p, b, weight);
    if (q <= 0 && weight <= 0) return orea->height(l.x, l.y);
    double h = base_.cubic(x, y);
    // Détail fin : fort sur la roche et les pentes, presque nul près de l'eau.
    const double rough = rough_[b.off >= 0 ? 0 : 1].value(turn(p)), k = dmin(1, rough / 90) * smooth(-6, 14, h);
    h += (0.5 + 5.5 * k) * fbm(x / 88, y / 88, s32(40), 4) + 0.35 * fbm(x / 13, y / 13, s32(41), 2);
    double rd, rz, rw;
    if (river_at(x, y, rd, rz, rw)) {
        // Lit en auge, berges adoucies : la rivière coule toujours plus bas que ses rives.
        const double bed = rz - (0.5 + 0.09 * rw) * (1 - smooth(0.25 * rw, 0.55 * rw, rd));
        h = dmin(h, bed + smooth(0.5 * rw, 0.5 * rw + 34, rd) * 60 + 0.05 * rd);
    }
    if (q < kBlend) h = mix(orea->height(clamp(l.x, -2016, 2016), clamp(l.y, -2016, 2016)), h, 1 - (1 - smooth(0, kBlend, q)) * (1 - smooth(8, 112, q) * lauze_shelter(p)));
    if (weight > 0) h = mix(h, floor, weight);
    // Les empreintes : un creux aux bords soulevés, plus long du côté des doigts.
    for (const uint32_t* i = near_print_.begin(x, y); i != near_print_.end(x, y); ++i) {
        const Footprint& f = prints[*i];
        const V2 v = p - f.p;
        const double d = len(v);
        if (d > f.r * 1.5) continue;
        const double a = datan2(v.y, v.x) - f.yaw, toes = smooth(0.15, 0.9, dcos(a));
        const double t = d / (f.r * (0.93 + toes * (0.09 + 0.07 * dcos(6 * a))));
        if (t < 1) h -= f.depth * (1 - smooth(0.30, 1, t)) + 0.8 * noise(x / 9, y / 9, s32(42)) * (1 - t);
        h += 1.5 * smooth(0.82, 1.02, t) * (1 - smooth(1.02, 1.42, t));
    }
    // Plates-formes des haltes, puis sentiers : un sentier garde ainsi sa pente douce jusque sur la plate-forme.
    for (const uint32_t* i = near_pad_.begin(x, y); i != near_pad_.end(x, y); ++i) {
        const Pad& a = pads[*i];
        double out = dist(p, a.p) - a.r, z = a.z;
        if (a.w > 0) {
            double sn, cs;
            sincos(a.yaw, sn, cs);
            const V2 v = p - a.p;
            const double lx = v.x * cs + v.y * sn, ly = v.y * cs - v.x * sn;
            out = hypot2(dmax(dabs(lx) - a.w / 2, 0), dmax(dabs(ly) - a.d / 2, 0));
            z += a.tilt * clamp(ly, -a.d / 2, a.d / 2);
        }
        if (out > 0 && a.tilt == 0) out = dmax(0, out + 5 * noise(x / 21, y / 21, s32(43)) * smooth(0, 8, out));  // un bord terrassé à la main
        if (out < a.blend) h = mix(z, h, smooth(0, a.blend, out));
    }
    double best = 1e9, tz = 0, tw = 0;
    for (const uint32_t* i = near_trail_.begin(x, y); i != near_trail_.end(x, y); ++i) {
        const Step& s = steps_[*i];
        double t;
        const double d = seg_dist(p, {s.a.x, s.a.y}, {s.b.x, s.b.y}, &t);
        if (d < best) { best = d; tz = mix(s.a.z, s.b.z, t); tw = s.w; }
    }
    if (best < 24) h = mix(tz, h, smooth(tw / 2 + 0.5, tw / 2 + 5 + 1.6 * dabs(h - tz), best));
    return h;
}

double Land::water(double x, double y) const {
    double level = kNowhere;
    if (len({x, y}) > fracture_edge(datan2(y, x))) level = 0;
    double d, z, w;
    if (river_at(x, y, d, z, w) && d < 0.7 * w) level = dmax(level, z);
    for (const uint32_t* i = near_print_.begin(x, y); i != near_print_.end(x, y); ++i) if (dist(prints[*i].p, {x, y}) < prints[*i].r) level = dmax(level, pond(prints[*i]));
    return level;
}

// ---------------------------------------------------------------------------------------------- matière et pays

int Land::country_at(double x, double y) const {
    if (in_orea(x, y)) return -1;
    const double u = turn({x, y});
    const int side = off_.linear(x, y) >= 0 ? 1 : -1;
    for (size_t i = 0; i < countries.size(); ++i) {
        const Country& c = countries[i];
        if (c.side == side && ((u >= c.from && u < c.to) || (u + 24 >= c.from && u + 24 < c.to))) return int(i);
    }
    return -1;
}

void Land::surface(double x, double y, double slope_here, uint8_t out[World::kLayers]) const {
    double w[World::kLayers] = {0};
    const double n1 = noise(x / 31, y / 31, s32(50)), n2 = noise(x / 7.3, y / 7.3, s32(51)), n3 = noise(x / 140, y / 140, s32(52));
    const auto cover = [&](int layer, double k) { k = sat(k); for (double& v : w) v *= 1 - k; w[layer] += k; };
    const auto blend = [&](int look_id, double k) { k = sat(k); for (int i = 0; i < World::kLayers; ++i) w[i] = w[i] * (1 - k) + k * looks_[size_t(look_id)][size_t(i)]; };
    const Belt b = belt(x, y);
    const double h = height(x, y), r = len({x, y});
    // Frontières de pays très sinueuses, et fondues sur une centaine de mètres.
    const double wx = 640 * fbm(x / 1100, y / 1100, s32(53), 4) + 60 * n1, wy = 640 * fbm(x / 1100, y / 1100, s32(54), 4) + 60 * n3;
    static const double ox[4] = {55, -55, 0, 0}, oy[4] = {0, 0, 55, -55};
    for (int i = 0; i < 4; ++i) { const int c = country_at(x + wx + ox[i], y + wy + oy[i]); blend(c >= 0 ? countries[size_t(c)].look : look("steppe"), 1.0 / (i + 1)); }
    blend(look("breach"), 1 - smooth(fr_ + 320, breach_, r + 260 * n3 + 90 * n1));
    const double bare = 0.5 * smooth(0.15, 0.6, n3 * 0.6 + n1 * 0.5 + n2 * 0.25);
    w[Earth] += w[Grass] * bare; w[Grass] *= 1 - bare;
    // Les pistes : la terre y est nue, tassée, et l'herbe ne revient que sur la bosse du milieu.
    const double l = dabs(b.off) - b.gap, trod = (1 - smooth(lane_half_ - 10, lane_half_ + 90, l + 26 * n1)) * smooth(-lane_half_ - 12, -lane_half_ + 24, l + 10 * n1);
    blend(look("furrow"), trod);
    cover(Rock, smooth(0.62, 1.05, slope_here + 0.14 * n2 + 0.10 * n1));
    // Chemins : pavés au milieu, terre battue sur les bords ; les haltes sont dallées.
    double road = 1e9;
    for (const uint32_t* i = near_trail_.begin(x, y); i != near_trail_.end(x, y); ++i) road = dmin(road, seg_dist({x, y}, {steps_[*i].a.x, steps_[*i].a.y}, {steps_[*i].b.x, steps_[*i].b.y}) - steps_[*i].w / 2 + 2.2);
    cover(Earth, 0.85 * (1 - smooth(2.0, 4.6, road + 0.5 * n2)));
    cover(Paving, 0.75 * (1 - smooth(1.2, 2.4, road + 0.5 * n2)));
    for (auto& o : outposts) if (o.kind != "milieu" && dist(o.p, {x, y}) < o.r) cover(Paving, 0.75 * (1 - smooth(o.r * 0.30, o.r * 0.46, dist(o.p, {x, y}) + 3 * n1)));
    blend(look("lauze"), 0.8 * smooth(0.25, 0.95, lauze_shelter({x, y}) + 0.35 * n3 + 0.12 * n1));
    // Neige : elle descend jusqu'aux pistes au nord, et ne tient pas sur les parois.
    const double line = mix(620, 30, cold(y + 700 * noise(x / 1300, y / 1300, s32(55)) + 160 * n3));
    cover(Snow, 0.97 * smooth(line - 26, line + 30, h + 30 * n3 + 9 * n1) * (1 - smooth(0.75, 1.15, slope_here + 0.12 * n2)) * (1 - 0.35 * trod));
    const double wet = water(x, y), shore = h - (wet > -1e8 ? wet : -1e3) - 1 + 0.9 * n1 + 0.4 * n2;
    if (shore < 3 && slope_here < 1.1) {
        cover(wet > 0.5 ? Mud : Sand, 0.85 * (1 - smooth(1, 2.8, shore)) * (1 - smooth(0.6, 1.1, slope_here)));
        cover(Mud, 0.8 * (1 - smooth(-1.6, 0.1, shore)) * (0.55 + 0.45 * smooth(-0.3, 0.4, n3)));
    }
    double total = 0;
    for (double v : w) total += v;
    int left = 255, best = 0;
    for (int i = 0; i < World::kLayers; ++i) { out[i] = uint8_t(std::floor(255 * w[i] / total)); left -= out[i]; if (out[i] > out[best]) best = i; }
    out[best] = uint8_t(out[best] + left);
}

}  // namespace aelyra::world
