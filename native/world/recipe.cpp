// Lecture de la recette. Tout défaut de donnée est refusé ici, avant de générer quoi que ce soit.
#include "world.h"

#include "fields.h"

#include <algorithm>

namespace aelyra::world {
namespace {

bool read_risk(const std::string& s, Risk& out) {
    if (s == "safe") out = Risk::Safe;
    else if (s == "frontier_pve") out = Risk::Frontier;
    else if (s == "opt_in_pvp") out = Risk::Pvp;
    else if (s == "arena") out = Risk::Arena;
    else return false;
    return true;
}
const Json* row_by_id(const Json& table, const std::string& id, const char* list = "records") {
    for (auto& r : table[list].items) if (r["id"].str() == id) return &r;
    return nullptr;
}
V2 point(const Json& j) { return j.items.size() >= 2 ? V2{j.items[0].num(), j.items[1].num()} : V2{}; }

}  // namespace

int Recipe::zone_index(const std::string& zid) const {
    for (size_t i = 0; i < zones.size(); ++i) if (zones[i].id == zid) return int(i);
    return -1;
}

bool Recipe::load(const Json& bundle, std::string& error) {
    const Json& r = bundle["recipe"];
    id = r["id"].str();
    name = r["name"].str();
    const Fields top{"orea.json", error};
    if (!top.only(r, {"schema_version", "status", "notes", "id", "name", "seed", "size_m", "tide", "anatomy", "bust", "rim", "vistas", "zones", "places", "gates", "links", "arch_rules", "arches", "ruins", "dungeons", "town_variants"})) return false;
    double key_number = 1;
    if (!top.number(r, "seed", 1, 9007199254740991.0, key_number, false) || !top.number(r, "size_m", 1, 1e6, size)) return false;
    if (key_number != std::floor(key_number)) return top.refuse("seed : un entier est attendu");
    seed = uint64_t(key_number);
    if (size != (World::kN - 1) * World::kCell) { error = "size_m doit valoir 4032"; return false; }
    const Fields sea{"orea.json : tide", error};
    tide_low = -2.6; tide_high = 1.2;
    double cycle = 0;
    if (!sea.only(r["tide"], {"low_m", "high_m", "cycle_min"}) || !sea.number(r["tide"], "low_m", -12, -0.1, tide_low, false) || !sea.number(r["tide"], "high_m", 0.1, 12, tide_high, false) || !sea.number(r["tide"], "cycle_min", 1, 10000, cycle, false)) return false;
    if (!top.list(r, "zones", 1, 64) || !top.list(r, "places", 1, 400) || !top.list(r, "gates", 0, 64) || !top.list(r, "links", 0, 800) || !top.list(r, "arches", 0, 64) || !top.list(r, "ruins", 0, 400)
        || !top.list(r, "dungeons", 0, 64) || !top.list(r, "vistas", 0, 32)) return false;
    if (!anatomy.load(r["anatomy"], error) || !hull.load(r, error)) return false;
    const double half = size / 2;
    if (!hull.empty() && (dmax(dabs(hull.lo.x), dabs(hull.hi.x)) > half - 60 || dmax(dabs(hull.lo.y), dabs(hull.hi.y)) > half - 60)) { error = "bust : la tête sort de la carte"; return false; }
    if (!hull.empty()) {
        V3 a, z;
        hull.box(a, z);
        const double nodes = ((z.x - a.x) / World::kCell + 8) * ((z.y - a.y) / World::kCell + 8) * ((z.z - dmax(a.z, -16)) / World::kCell + 8);
        if (!(nodes < 24e6)) { error = "bust et rim : la tête et son rebord sont trop loin l'un de l'autre, ou trop grands"; return false; }
    }
    auto inside = [&](V2 p) { return dabs(p.x) < half - 40 && dabs(p.y) < half - 40; };

    const double edge = half - 40;
    for (auto& z : r["zones"].items) {
        Zone zone;
        zone.id = z["id"].str();
        const Fields f{"orea.json : zone " + (zone.id.empty() ? std::string("sans nom") : zone.id), error};
        if (!f.only(z, {"id", "biome", "border", "tidal", "reach_m", "alt_m", "anchors", "note"})) return false;
        const Json* row = row_by_id(bundle["zones"], zone.id);
        if (!row) { error = "zone absente de zones.json : " + zone.id; return false; }
        if (zone_index(zone.id) >= 0) { error = "zone en double : " + zone.id; return false; }
        zone.name = (*row)["name"].str();
        if (!read_risk((*row)["risk"].str(), zone.risk)) { error = "risque inconnu pour " + zone.id; return false; }
        const Fields told{"zones.json : " + zone.id, error};
        if (!told.whole(*row, "min_level", 1, 1000, zone.lo) || !told.whole(*row, "max_level", 1, 1000, zone.hi)) return false;
        zone.warning = (*row)["entry_warning"].truthy();
        zone.consent = (*row)["pvp_consent"].truthy();
        zone.biome = z["biome"].str();
        zone.border = z["border"].str();
        zone.outdoor = true;
        if (!f.flag(z, "tidal", zone.tidal) || !f.number(z, "reach_m", 10, 1e4, zone.reach, false) || !f.list(z, "anchors", 1, 64)) return false;
        if (z.find("alt_m") && !f.range(z, "alt_m", -100, 1000, zone.alt_lo, zone.alt_hi)) return false;
        for (auto& a : z["anchors"].items) {
            double v[3] = {0, 0, 0};
            if (!f.row(a, "anchors : [x, y] puis une avance en mètres", {{-edge, edge}, {-edge, edge}, {-2000, 2000}}, v, 2)) return false;
            zone.anchors.push_back({{v[0], v[1]}, v[2]});
        }
        // Règle du projet : on n'entre dans une zone de combat entre joueurs qu'après accord, par un seuil.
        if (zone.risk == Risk::Pvp && (!zone.consent || !zone.warning || zone.border.empty())) {
            error = "zone de combat entre joueurs sans consentement, avertissement ou frontière : " + zone.id;
            return false;
        }
        zones.push_back(zone);
    }
    if (zones.empty() || zones.size() > 64) { error = "de 1 à 64 zones par carte"; return false; }

    for (auto& p : r["places"].items) {
        Place q;
        q.id = p["id"].str(); q.zone = p["zone"].str(); q.kind = p["kind"].str(); q.name = p["name"].str();
        q.dungeon = p["dungeon"].str();
        const Fields f{"orea.json : lieu " + (q.id.empty() ? std::string("sans nom") : q.id), error};
        double z = -1e9, blend = 0;                 // sans altitude : la moyenne du terrain ; sans talus : il s'étire selon le terrain
        q.r = 12;
        if (q.id.empty() || !f.only(p, {"id", "zone", "kind", "name", "x", "y", "z", "r", "blend_m", "yaw_deg", "dungeon", "note"})) return f.refuse("id manque");
        if (!f.number(p, "x", -edge, edge, q.p.x) || !f.number(p, "y", -edge, edge, q.p.y) || !f.number(p, "r", 2, 200, q.r, false) || !f.number(p, "z", -20, 900, z, false) || !f.number(p, "blend_m", 0, 120, blend, false)) return false;
        if (p.find("yaw_deg") && !f.yaw(p, "yaw_deg", q.yaw)) return false;
        if (zone_index(q.zone) < 0) { error = "lieu dans une zone inconnue : " + q.id; return false; }
        for (auto& o : places) if (o.id == q.id) { error = "lieu en double : " + q.id; return false; }
        Pad pad;
        pad.p = q.p; pad.r = q.r;
        pad.z = z; pad.blend = blend;
        places.push_back(q);
        place_pads.push_back(pad);
    }
    for (auto& g : r["gates"].items) {
        Gate q;
        q.id = g["id"].str(); q.zone = g["zone"].str(); q.to = g["to"].str(); q.kind = g["kind"].str();
        const Fields f{"orea.json : seuil " + (q.id.empty() ? std::string("sans nom") : q.id), error};
        if (!f.only(g, {"id", "zone", "to", "kind", "near", "note"}) || !f.point(g["near"], "near", edge, edge, q.a)) return false;
        const int zi = zone_index(q.zone), ti = zone_index(q.to);
        if (zi < 0 || ti < 0) { error = "seuil vers une zone inconnue : " + q.id; return false; }
        if (zones[size_t(zi)].risk != Risk::Pvp) { error = "seuil sur une zone sans combat entre joueurs : " + q.id; return false; }
        if (zones[size_t(ti)].risk == Risk::Safe) { error = "seuil ouvert sur une zone sûre : " + q.id; return false; }
        if (q.kind != "bridge" && q.kind != "ford") { error = "type de seuil inconnu : " + q.id; return false; }
        gates.push_back(q);
    }
    auto known = [&](const std::string& s) {
        for (auto& p : places) if (p.id == s) return true;
        for (auto& g : gates) if (g.id == s) return true;
        return false;
    };
    for (auto& l : r["links"].items) {
        Link k;
        k.from = l["from"].str(); k.to = l["to"].str(); k.width = 4;
        k.id = l.find("id") ? l["id"].str() : "path_" + k.from + "_" + k.to;
        const Fields f{"orea.json : chemin " + k.id, error};
        if (!f.only(l, {"id", "from", "to", "main", "migrates", "stone", "width_m", "via", "note"}) || !f.flag(l, "main", k.main) || !f.flag(l, "migrates", k.migrates) || !f.flag(l, "stone", k.stone)
            || !f.number(l, "width_m", 2, 16, k.width, false) || !f.list(l, "via", 0, 200)) return false;
        if (!known(k.from) || !known(k.to) || k.from == k.to) { error = "chemin vers un lieu inconnu : " + k.from + " - " + k.to; return false; }
        for (auto& o : links) if (o.id == k.id) { error = "chemin en double : " + k.id; return false; }
        if (k.id.empty()) { error = "chemin sans nom : " + k.from + " - " + k.to; return false; }
        if (k.main && k.migrates) { error = "une grande route ne se ferme pas : " + k.from + " - " + k.to; return false; }
        for (auto& v : l["via"].items) {
            // Un point, avec ou sans altitude, ou une portion du bord de la carapace : ["rim", de, à, distance au bord, altitude au-dessus du bord].
            const size_t n = v.items.size();
            if ((n == 4 || n == 5) && v.items[0].str() == "rim" && !hull.rim.empty()) {
                const double s0 = v.items[1].num(-1), s1 = v.items[2].num(-1), d = v.items[3].num(1e9), lift = n == 5 ? v.items[4].num(1e9) : 0;
                if (!(s0 >= 0 && s1 >= 0 && s0 <= hull.rim.length() && s1 <= hull.rim.length() && dabs(d) <= 400 && dabs(lift) <= 100)) { error = "tracé hors du rebord : " + k.from + " - " + k.to; return false; }
                const int steps = std::max(1, int(dabs(s1 - s0) / 24 + 0.5));
                for (int i = 0; i <= (s0 == s1 ? 0 : steps); ++i) { const double s = mix(s0, s1, double(i) / steps); const V2 q = hull.rim.at(s, d); k.via.push_back({q.x, q.y, n == 5 ? hull.rim.level(s) + lift : -1e9}); }
            } else if (n == 2 || n == 3) {
                const V2 q = point(v);
                k.via.push_back({q.x, q.y, n == 3 ? v.items[2].num(1e9) : -1e9});
                if (k.via.back().z > 900) { error = "altitude de tracé hors bornes : " + k.from + " - " + k.to; return false; }
            } else { error = "tracé illisible : " + k.from + " - " + k.to; return false; }
            if (!inside({k.via.back().x, k.via.back().y})) { error = "tracé hors de la carte : " + k.from + " - " + k.to; return false; }
        }
        links.push_back(k);
    }
    return load_content(bundle, error) && upper.load(bundle["upper_city"], bundle["flora"], *this, error) && load_vistas(r["vistas"], error);
}

// Un belvédère dit d'où l'on regarde et ce qu'on doit y voir. Retirer la tête ou un quartier rompt sa promesse : c'est refusé ici.
bool Recipe::load_vistas(const Json& rows, std::string& error) {
    const double half = size / 2;
    for (auto& row : rows.items) {
        Vista v;
        v.id = row["id"].str(); v.name = row["name"].str();
        Fields f{"vistas : " + (v.id.empty() ? std::string("belvédère sans nom") : v.id), error};
        if (!f.only(row, {"id", "name", "note", "eye", "look_at", "hfov_deg", "sees", "keep_fine"})) return false;
        if (v.id.empty() || v.name.empty()) return f.refuse("id ou name manque");
        for (auto& o : vistas) if (o.id == v.id) return f.refuse("ce belvédère existe déjà");
        auto spot = [&](const char* key, V3& out) {
            const Json& j = row[key];
            if (j.items.size() != 3) return f.refuse(std::string(key) + " : [x, y, altitude] attendu");
            return f.value(j.items[0], key, -half, half, out.x) && f.value(j.items[1], key, -half, half, out.y) && f.value(j.items[2], key, -20, 700, out.z);
        };
        double hfov = 0;
        if (!spot("eye", v.eye) || !spot("look_at", v.look) || !f.number(row, "hfov_deg", 20, 120, hfov)) return false;
        if (dist({v.eye.x, v.eye.y}, {v.look.x, v.look.y}) < 1) return f.refuse("eye et look_at se confondent");
        v.hfov = hfov * kPi / 180;
        for (auto& q : row["sees"].items) {
            const std::string s = q.str();
            Vista::Target t;
            t.id = s;
            if (s == "titan_eye") { if (hull.eyes().empty()) return f.refuse("la tête du Titan manque"); t.kind = Vista::Eye; }
            for (size_t i = 0; i < upper.quarters.size(); ++i) if (upper.quarters[i].id == s) { t.kind = Vista::Quarter; t.index = int(i); }
            for (size_t i = 0; i < hull.rim.streams.size(); ++i) if (hull.rim.streams[i].id == s) { t.kind = Vista::Fall; t.index = int(i); }
            for (size_t i = 0; i < places.size(); ++i) if (places[i].id == s) { t.kind = Vista::Place; t.index = int(i); }
            if (t.kind == Vista::None) return f.refuse("rien ne s'appelle " + s);
            v.sees.push_back(t);
        }
        if (v.sees.empty()) return f.refuse("sees : que voit-on d'ici ?");
        for (auto& b : row["keep_fine"].items) {
            V2 lo, hi;
            if (b.items.size() != 4 || !f.value(b.items[0], "keep_fine", -half, half, lo.x) || !f.value(b.items[1], "keep_fine", -half, half, lo.y) || !f.value(b.items[2], "keep_fine", -half, half, hi.x) || !f.value(b.items[3], "keep_fine", -half, half, hi.y) || !(lo.x < hi.x && lo.y < hi.y)) return f.refuse("keep_fine : [x0, y0, x1, y1] attendu");
            v.fine.push_back({lo, hi});
        }
        vistas.push_back(v);
    }
    return vistas.size() <= 32 || (error = "vistas : 32 belvédères au plus", false);
}

int Recipe::species_index(const std::string& sid) const {
    for (size_t i = 0; i < species.size(); ++i) if (species[i].id == sid) return int(i);
    return -1;
}

bool Recipe::load_content(const Json& bundle, std::string& error) {
    const Json &r = bundle["recipe"], &life_table = bundle["population"], &finds = bundle["finds"];
    std::vector<std::string> ids;
    auto fresh = [&](const std::string& s) {
        for (auto& o : ids) if (o == s) return false;
        ids.push_back(s);
        return !s.empty();
    };
    auto place_at = [&](const std::string& s) { for (size_t i = 0; i < places.size(); ++i) if (places[i].id == s) return int(i); return -1; };

    // Portails : deux moitiés sur le même Titan, jamais dans une zone de combat entre joueurs.
    const Json& rules = r["arch_rules"];
    const Fields law{"orea.json : arch_rules", error};
    double unused = 0;
    arch_gate_distance = 250;
    if (!law.only(rules, {"name", "channel_s", "needs_both_found", "in_combat", "lock_after_pvp_s", "min_gate_distance_m", "toll_gold", "engraving"}) || !law.number(rules, "min_gate_distance_m", 0, 2000, arch_gate_distance, false)
        || !law.number(rules, "channel_s", 0, 60, unused, false) || !law.number(rules, "lock_after_pvp_s", 0, 86400, unused, false) || !law.number(rules, "toll_gold", 0, 1e9, unused, false)) return false;
    for (auto& a : r["arches"].items) {
        ArchWish w;
        w.id = a["id"].str(); w.quest = a["quest"].str();
        if (!fresh(w.id)) { error = "arche en double ou sans nom : " + w.id; return false; }
        const Fields f{"orea.json : " + w.id, error};
        if (!f.only(a, {"id", "quest", "a", "b"})) return false;
        for (int s = 0; s < 2; ++s) {
            const Json& from = a[s ? "b" : "a"];
            ArchSide& side = w.side[s];
            if (!f.only(from, {"zone", "near", "at", "yaw_deg", "z"})) return false;
            side.zone = zone_index(from["zone"].str());
            side.near = place_at(from["near"].str());
            if (side.zone < 0 || side.near < 0) { error = "arche vers un lieu inconnu : " + w.id; return false; }
            const Risk risk = zones[size_t(side.zone)].risk;
            if (risk == Risk::Pvp || risk == Risk::Arena) { error = "arche dans une zone de combat entre joueurs : " + w.id; return false; }
            side.set = from.find("at") != nullptr;
            // Posée à la main : la place, le cap et l'altitude vont ensemble.
            if (!side.set && (from.find("yaw_deg") || from.find("z"))) return f.refuse("un cap ou une altitude sans « at »");
            if (side.set && !(f.point(from["at"], "at", 2000, 2000, side.at) && f.number(from, "yaw_deg", -360, 360, side.yaw) && f.number(from, "z", -10, 900, side.z))) return false;
            side.yaw *= kPi / 180;
        }
        arches.push_back(w);
    }
    static const char* const kinds[] = {"relay", "court", "beacon", "shrine", "archive", "hall", "forge", "aqueduct", "bastion", "dome"};
    for (auto& q : r["ruins"].items) {
        Ruin u;
        u.id = q["id"].str(); u.kind = q["kind"].str(); u.name = q["name"].str();
        if (!Fields{"orea.json : ruine " + u.id, error}.only(q, {"id", "kind", "name", "zone", "note"})) return false;
        u.zone = zone_index(q["zone"].str());
        bool known_kind = false;
        for (auto k : kinds) known_kind = known_kind || u.kind == k;
        if (u.zone < 0 || !known_kind || !fresh(u.id)) { error = "ruine refusée : " + u.id; return false; }
        ruins.push_back(u);
    }
    for (auto& d : r["dungeons"].items) {
        DungeonRules g;
        g.id = d["id"].str(); g.theme = d["theme"].str(); g.variant = d["variant"].str();
        const Fields f{"orea.json : donjon " + g.id, error};
        g.encounters = 3; g.extras = 5; g.arena_radius = 16;
        if (!f.only(d, {"id", "theme", "variant", "encounters", "extras", "tide", "arena_radius_m", "note"}) || !f.whole(d, "encounters", 1, 8, g.encounters, false) || !f.whole(d, "extras", 0, 40, g.extras, false)
            || !f.number(d, "arena_radius_m", 6, 30, g.arena_radius, false) || !f.flag(d, "tide", g.tide)) return false;
        if (const Json* row = row_by_id(bundle["dungeons"], g.id)) {  // la table du donjon l'emporte
            if (!row->operator[]("encounters").items.empty()) {
                g.encounters = 0;
                for (auto& e : (*row)["encounters"].items) { ++g.encounters; g.encounter_ids.push_back(e["id"].str()); }
            }
            if (!Fields{"dungeons.json : " + g.id, error}.number(*row, "arena_radius_m", 6, 30, g.arena_radius, false)) return false;
            g.name = (*row)["name"].str();
        }
        if (const Json* told = row_by_id(bundle["dungeon_stories"], g.id)) {
            // Les Vannes-Basses ont un récit par issue de la tempête : chaque visage du quartier nomme la sienne.
            std::string outcome;
            for (auto& f : r["town_variants"].fields) for (auto& v : f.second.items) if (v["id"].str() == g.variant) outcome = v["outcome"].str();
            const Json* row = row_by_id(bundle["dungeons"], g.id);
            if (g.name.empty()) g.name = (*told)["title"].str();
            for (auto& s : (*told)["rooms"].items) {
                bool now = s["when"]["outcome"].items.empty();
                for (auto& o : s["when"]["outcome"].items) now = now || o.str() == outcome;
                if (!now) continue;
                Scene c;
                c.id = s["id"].str(); c.name = s["name"].str();
                if (row) for (size_t e = 0; e < (*row)["encounters"].items.size(); ++e) {
                    const Json& fight = (*row)["encounters"].items[e];
                    if (fight["id"].str() == "enc_" + c.id || fight["name"].str() == c.name) c.encounter = int(e);
                }
                g.scenes.push_back(c);
            }
            for (auto& b : (*told)["bosses"].items) {
                bool now = b["when"]["outcome"].items.empty();
                for (auto& o : b["when"]["outcome"].items) now = now || o.str() == outcome;
                if (now) g.keeper = b["name"].str();
            }
            if (g.scenes.empty()) { error = "donjon sans récit : " + g.id + " " + g.variant; return false; }
        }
        if (g.encounters < 1 || g.encounters > 8 || g.extras < 0 || g.extras > 40 || !(g.arena_radius >= 6 && g.arena_radius <= 30) || !fresh(g.id + "/" + g.variant)) { error = "donjon refusé : " + g.id; return false; }
        dungeons.push_back(g);
    }
    for (auto& p : places) {
        bool ok = p.dungeon.empty();
        for (auto& d : dungeons) ok = ok || d.id == p.dungeon;
        if (!ok) { error = "donjon sans règles : " + p.dungeon; return false; }
    }

    // Terrains des joueurs et des guildes : toujours en zone sûre.
    for (auto& q : bundle["plots"]["records"].items) {
        Plot p;
        p.id = q["id"].str(); p.type = q["type"].str();
        p.zone = zone_index(q["zone_id"].str());
        if (p.zone < 0) continue;  // terrain d'un autre Titan
        const Fields f{"estate_plots.json : " + p.id, error};
        if (!f.number(q, "width_m", 4, 120, p.w) || !f.number(q, "depth_m", 4, 120, p.d)) return false;
        if (zones[size_t(p.zone)].risk != Risk::Safe) { error = "terrain hors d'une zone sûre : " + p.id; return false; }
        if (!fresh(p.id)) { error = "terrain refusé : " + p.id; return false; }
        plots.push_back(p);
    }

    // Espèces utiles à cette carte, dans l'ordre de creatures.json. Un nom que personne ne porte est une faute de frappe.
    const Fields crowd{"population.json", error};
    if (!crowd.only(life_table, {"schema_version", "status", "notes", "walk_mps", "safe_margin_m", "road_margin_m", "arch_margin_m", "zones", "herd_size", "habitat", "camp_roles", "roaming", "ruin_guard_share"})) return false;
    if (!crowd.list(life_table, "zones", 1, 200) || !crowd.list(life_table, "roaming", 0, 64)) return false;
    auto living = [&](const std::string& sid) { return row_by_id(bundle["creatures"], sid) || crowd.refuse("espèce inconnue : " + sid); };
    for (auto& q : life_table["herd_size"].fields) {
        double lo = 0, hi = 0;   // à l'envers ou démesurée, une troupe ferait tourner la machine sans fin
        const Fields f{"population.json : herd_size", error};
        if (!living(q.first) || !f.range(life_table["herd_size"], q.first.c_str(), 1, 40, lo, hi)) return false;
        if (lo != std::floor(lo) || hi != std::floor(hi)) return f.refuse(q.first + " : des bêtes entières sont attendues");
    }
    std::string told_word;
    for (auto& q : life_table["habitat"].fields) if (!living(q.first) || !Fields{"population.json : habitat", error}.word(life_table["habitat"], q.first.c_str(), {"water", "shore", "wood", "cliff"}, told_word)) return false;
    for (auto& q : life_table["camp_roles"].fields) if (!living(q.first) || !Fields{"population.json : camp_roles", error}.word(life_table["camp_roles"], q.first.c_str(), {"swarm", "ranged", "ambush", "tank", "brute", "elite"}, told_word)) return false;
    life.resize(zones.size());
    auto wanted = [&](const std::string& sid, const std::string& home) {
        if (zone_index(home) >= 0) return true;
        for (auto& z : life_table["zones"].items) for (auto list : {"extra", "camp_species"}) for (auto& e : z[list].items) if (e.str() == sid) return true;
        return false;
    };
    for (auto& c : bundle["creatures"]["records"].items) {
        Species s;
        s.id = c["id"].str(); s.name = c["name"].str(); s.home = c["zone_id"].str(); s.disposition = c["disposition"].str();
        const Json &herd = life_table["herd_size"][s.id], &part = life_table["camp_roles"][s.id];
        bool roams = false;
        for (auto& m : life_table["roaming"].items) roams = roams || m["creature"].str() == s.id;
        if (!wanted(s.id, s.home) || (herd.items.size() != 2 && part.str().empty() && !roams)) continue;
        const Fields beast{"creatures.json : " + s.id, error};
        if (!beast.whole(c, "level", 1, 1000, s.level, false) || !beast.number(c, "length_m", 0.05, 80, s.length, false) || !beast.whole(c, "group_min", 1, 60, s.group_min, false) || !beast.whole(c, "group_target", 1, 60, s.group_target, false)) return false;
        if (const Json* k = row_by_id(bundle["combat"], s.id)) {
            const Fields fight{"creature_combat.json : " + s.id, error};
            if (!fight.number(*k, "speed_mps", 0, 60, s.speed, false) || !fight.number(*k, "aggro_m", 0, 400, s.aggro, false)) return false;
            for (auto& v : (*k)["variants"].items) {
                double weight = 0;
                if (!fight.number(v, "weight", 0, 1e6, weight, false)) return false;
                s.variants.push_back({v["id"].str(), v["name"].str(), weight});
            }
        }
        for (auto& m : bundle["mounts"]["records"].items) if (m["creature_id"].str() == s.id) for (auto& q : m["strains"].items) {
            double weight = 0;
            if (!Fields{"mounts.json : " + s.id, error}.number(q, "wild_weight", 0, 1e6, weight, false)) return false;
            s.strains.push_back({q["id"].str(), q["name"].str(), q["color"].str(), weight});
        }
        herd_size.push_back(herd.items.size() == 2 ? std::make_pair(int(herd.items[0].num()), int(herd.items[1].num())) : std::make_pair(0, 0));
        habitat.push_back(life_table["habitat"][s.id].str());
        role.push_back(part.str());
        species.push_back(s);
    }
    for (auto& z : life_table["zones"].items) {
        const Fields f{"population.json : zone " + z["zone"].str(), error};
        if (!f.only(z, {"zone", "herds_km2", "camps_km2", "extra", "camp_species", "note"})) return false;
        if (!row_by_id(bundle["zones"], z["zone"].str())) return f.refuse("zone absente de zones.json");
        for (auto list : {"extra", "camp_species"}) for (auto& e : z[list].items) if (!living(e.str())) return false;
        const int zi = zone_index(z["zone"].str());
        if (zi < 0) continue;
        Life& l = life[size_t(zi)];
        if (!f.number(z, "herds_km2", 0, 400, l.herds, false) || !f.number(z, "camps_km2", 0, 400, l.camps, false)) return false;
        const Zone& home = zones[size_t(zi)];
        if (home.risk == Risk::Safe && l.camps > 0) { error = "camp hostile en zone sûre : " + home.id; return false; }
        for (size_t s = 0; s < species.size(); ++s) {
            bool here = species[s].home == home.id;
            for (auto& e : z["extra"].items) here = here || e.str() == species[s].id;
            if (here && herd_size[s].first > 0 && species[s].disposition != "hostile") l.passive.push_back(int(s));
            bool fights = here && !role[s].empty() && z["camp_species"].items.empty();
            for (auto& e : z["camp_species"].items) fights = fights || e.str() == species[s].id;
            if (fights) l.hostile.push_back(int(s));
        }
        if (l.herds > 0 && l.passive.empty()) { error = "aucun animal pour la zone " + home.id; return false; }
        if (l.camps > 0 && l.hostile.empty()) { error = "aucun monstre pour la zone " + home.id; return false; }
    }
    for (auto& m : life_table["roaming"].items) {
        Roamer k{species_index(m["creature"].str()), zone_index(m["zone"].str()), 400};
        const Fields f{"population.json : rôdeur " + m["creature"].str(), error};
        if (!f.only(m, {"creature", "zone", "loop_m", "note"}) || !f.number(m, "loop_m", 40, 4000, k.loop, false)) return false;
        if (k.zone < 0) continue;
        if (k.species < 0 || zones[size_t(k.zone)].risk == Risk::Safe) { error = "rôdeur refusé : " + m["creature"].str(); return false; }
        roamers.push_back(k);
    }
    if (!crowd.number(life_table, "walk_mps", 0.5, 40, walk_speed, false) || !crowd.number(life_table, "safe_margin_m", 0, 500, safe_margin, false) || !crowd.number(life_table, "road_margin_m", 0, 200, road_margin, false)
        || !crowd.number(life_table, "arch_margin_m", 0, 500, arch_margin, false) || !crowd.number(life_table, "ruin_guard_share", 0, 1, guard_share, false)) return false;

    // La nuit : les règles du serveur, et ce que la carte en fait. Les distances à tenir viennent des bêtes de chaque meute.
    const Json &dark = bundle["night"], &way = dark["map"];
    if (!nights.read(dark, error)) return false;
    const Fields moon{"night.json : map", error};
    if (nights.seed != seed) return moon.refuse("world_seed n'est pas la graine de la carte : le serveur et la carte n'auraient pas les mêmes nuits");
    if (!moon.only(way, {"packs_km2", "least", "loop_m", "camp_gap_m", "rift_gap_m", "wall_gap_m", "text"}) || !moon.number(way, "packs_km2", 0, 100, trails.per_km2) || !moon.whole(way, "least", 0, 20, trails.least)
        || !moon.range(way, "loop_m", 120, 4000, trails.loop_lo, trails.loop_hi) || !moon.number(way, "camp_gap_m", 0, 100, trails.camp_gap) || !moon.number(way, "rift_gap_m", 0, 200, trails.rift_gap) || !moon.number(way, "wall_gap_m", 0, 20, trails.wall_gap)) return false;
    prowls.assign(zones.size(), {});
    for (auto& z : nights.zones) {
        const int zi = zone_index(z.id);
        if (zi < 0 || z.pack.empty()) continue;          // la zone d'un autre Titan, ou une zone où rien ne rôde
        const Fields f{"night.json : " + z.id, error};
        if (zones[size_t(zi)].risk == Risk::Safe) return f.refuse("aucune meute n'entre dans une zone sûre");
        Prowl& p = prowls[size_t(zi)];
        p.packs = true;
        for (auto& s : z.pack) {
            const Json* k = row_by_id(bundle["combat"], s);
            if (!k) return f.refuse("espèce inconnue : " + s);
            const Fields fight{"creature_combat.json : " + s, error};
            double aggro = 0, leash = 0;
            if (!fight.number(*k, "aggro_m", 0, 400, aggro) || !fight.number(*k, "leash_m", 0, 400, leash)) return false;
            p.sight = dmax(p.sight, nights.sight(aggro, leash, z.most));
            p.leash = dmax(p.leash, leash);
        }
    }

    // Trouvailles et ressources : chaque objet doit exister dans items.json.
    auto item = [&](const std::string& s) {
        if (row_by_id(bundle["items"], s)) return true;
        error = "objet absent de items.json : " + s;
        return false;
    };
    const Fields hoard{"finds.json", error};
    if (!hoard.only(finds, {"schema_version", "status", "notes", "rotation_h", "pvp_site_multiplier", "tiers", "zone_items", "nodes"}) || !hoard.number(finds, "rotation_h", 0.25, 720, rotation_h, false) || !hoard.number(finds, "pvp_site_multiplier", 0.1, 20, pvp_bonus, false)
        || !hoard.list(finds, "tiers", 1, 16) || !hoard.list(finds, "nodes", 0, 64)) return false;
    for (auto& t : finds["tiers"].items) {
        Tier k;
        k.id = t["id"].str(); k.name = t["name"].str();
        const Fields f{"finds.json : palier " + k.id, error};
        if (!f.only(t, {"id", "name", "where", "sites_km2", "active_share", "hint_radius_m", "items", "note"}) || !f.word(t, "where", {"off_road", "ruin", "remote"}, k.where)) return false;
        // Jamais plus de la moitié : un site ne sert pas deux rotations de suite.
        if (!f.number(t, "sites_km2", 0.1, 400, k.sites) || !f.number(t, "active_share", 0.001, 0.5, k.share) || !f.number(t, "hint_radius_m", 1, 500, k.hint, false)) return false;
        for (auto& i : t["items"].items) { if (!item(i.str())) return false; k.items.push_back(i.str()); }
        for (auto& z : finds["zone_items"].fields) {
            if (zone_index(z.first) < 0) { error = "zone inconnue dans finds.json : " + z.first; return false; }
            std::vector<std::string> list;
            for (auto& i : z.second[k.id].items) { if (!item(i.str())) return false; list.push_back(i.str()); }
            if (!list.empty()) k.by_zone.push_back({zone_index(z.first), list});
        }
        if (k.items.empty()) { error = "palier de trouvaille vide : " + k.id; return false; }
        for (auto& o : tiers) if (o.id == k.id) return f.refuse("ce palier existe déjà");
        tiers.push_back(k);
    }
    for (auto& z : finds["zone_items"].fields) for (auto& rank : z.second.fields) {
        bool known = rank.first == "note";
        for (auto& o : tiers) known = known || o.id == rank.first;
        if (!known) return hoard.refuse("zone_items." + z.first + " : palier inconnu, " + rank.first);
    }
    for (auto& o : finds["nodes"].items) {
        Ore k{o["id"].str(), o["name"].str(), "", "", 0, {}};
        const Fields f{"finds.json : ressource " + k.id, error};
        if (!f.only(o, {"id", "name", "kind", "habitat", "per_km2", "zones", "note"}) || !f.word(o, "kind", {"rock", "plant", "sap", "plate", "crystal", "water"}, k.kind)
            || !f.word(o, "habitat", {"water", "shore", "wood", "cliff", "any"}, k.habitat) || !f.number(o, "per_km2", 0, 400, k.per_km2)) return false;
        if (!item(k.id)) return false;
        for (auto& z : o["zones"].items) {
            if (zone_index(z.str()) < 0) { error = "zone inconnue pour la ressource " + k.id; return false; }
            k.zones.push_back(zone_index(z.str()));
        }
        ores.push_back(k);
    }

    // Les couleurs ne changent pas le monde, mais l'aperçu et Unreal les lisent : une faute s'y verrait à l'écran, pas ici.
    const Json& looks = bundle["biomes"];
    const Fields tint{"biomes.json", error};
    if (!tint.only(looks, {"schema_version", "status", "notes", "layers", "biomes"}) || !tint.list(looks, "biomes", 1, 64)) return false;
    for (auto& b : looks["biomes"].items) {
        const Fields f{"biomes.json : " + (b["id"].str().empty() ? std::string("milieu sans identifiant") : b["id"].str()), error};
        double haze = 0;
        if (!f.only(b, {"id", "mood", "grass", "earth", "rock", "sand", "fog", "sky", "light", "haze", "note"}) || !f.number(b, "haze", 0, 1, haze)) return false;
        for (const char* c : {"grass", "earth", "rock", "sand", "fog", "sky", "light"}) if (!Fields::color(b[c].str())) return f.refuse(std::string(c) + " : #rrggbb attendu");
    }
    for (auto& z : zones) if (!row_by_id(looks, z.biome, "biomes")) return tint.refuse("milieu absent : " + z.biome);

    const Json& words = bundle["names"];
    const Fields bank{"names.json", error};
    if (!bank.only(words, {"schema_version", "status", "notes", "heads", "tails", "adjectives"})) return false;
    if (!bank.only(words["heads"], {"crest", "vale", "slope", "flat", "shore", "water", "cliff"})) return false;
    for (auto& f : words["heads"].fields) {
        std::vector<Head> list;
        for (auto& h : f.second.items) {
            if (h.items.size() != 2 || h.items[0].str().empty() || (h.items[1].str() != "f" && h.items[1].str() != "m")) return bank.refuse("heads." + f.first + " : [mot, \"m\" ou \"f\"] attendu");
            list.push_back({h.items[0].str(), h.items[1].str() == "f"});
        }
        heads.push_back({f.first, list});
    }
    for (auto& f : words["tails"].fields) {
        std::vector<std::string> list;
        bool known = false;
        for (auto& z : zones) known = known || z.biome == f.first;
        if (!known) return bank.refuse("tails : milieu inconnu, " + f.first);
        for (auto& h : f.second.items) { if (h.str().empty()) return bank.refuse("tails." + f.first + " : un mot est attendu"); list.push_back(h.str()); }
        tails.push_back({f.first, list});
    }
    for (auto& a : words["adjectives"].items) {
        if (a.items.size() != 2 || a.items[0].str().empty() || a.items[1].str().empty()) return bank.refuse("adjectives : [masculin, féminin] attendu");
        adjectives.push_back({a.items[0].str(), a.items[1].str()});
    }
    if (heads.empty() || tails.empty() || adjectives.empty()) { error = "banque de noms vide"; return false; }
    for (auto& f : r["town_variants"].fields) {
        if (place_at(f.first) < 0 || f.second.items.empty()) { error = "variantes d'un lieu inconnu : " + f.first; return false; }
        TownVariants t;
        t.place = f.first;
        for (auto& v : f.second.items) {
            const Fields at{"orea.json : visage " + v["id"].str(), error};
            double z = -1e9;
            if (v["id"].str().empty() || !at.only(v, {"id", "outcome", "z", "note"}) || !at.number(v, "z", -20, 900, z, false)) return at.refuse("id manque");
            t.ids.push_back(v["id"].str()); t.z.push_back(z);
        }
        town_variants.push_back(t);
    }
    return true;
}

}  // namespace aelyra::world
