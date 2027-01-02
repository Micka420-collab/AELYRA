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
const Json* row_by_id(const Json& table, const std::string& id) {
    for (auto& r : table["records"].items) if (r["id"].str() == id) return &r;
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
    seed = uint64_t(r["seed"].num(1));
    size = r["size_m"].num();
    if (size != (World::kN - 1) * World::kCell) { error = "size_m doit valoir 4032"; return false; }
    tide_low = r["tide"]["low_m"].num(-2.6);
    tide_high = r["tide"]["high_m"].num(1.2);
    if (!(tide_low < 0 && tide_high > 0)) { error = "tide : la marée basse est sous zéro, la haute au-dessus"; return false; }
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

    for (auto& z : r["zones"].items) {
        Zone zone;
        zone.id = z["id"].str();
        const Json* row = row_by_id(bundle["zones"], zone.id);
        if (!row) { error = "zone absente de zones.json : " + zone.id; return false; }
        if (zone_index(zone.id) >= 0) { error = "zone en double : " + zone.id; return false; }
        zone.name = (*row)["name"].str();
        if (!read_risk((*row)["risk"].str(), zone.risk)) { error = "risque inconnu pour " + zone.id; return false; }
        zone.lo = int((*row)["min_level"].num(1));
        zone.hi = int((*row)["max_level"].num(1));
        zone.warning = (*row)["entry_warning"].truthy();
        zone.consent = (*row)["pvp_consent"].truthy();
        zone.biome = z["biome"].str();
        zone.border = z["border"].str();
        zone.tidal = z["tidal"].truthy();
        zone.outdoor = true;
        zone.reach = z["reach_m"].num(1e9);
        if (z["alt_m"].items.size() == 2) { zone.alt_lo = z["alt_m"].items[0].num(); zone.alt_hi = z["alt_m"].items[1].num(); }
        for (auto& a : z["anchors"].items) {
            Anchor k{point(a), a.items.size() > 2 ? a.items[2].num() : 0};
            if (!inside(k.p)) { error = "ancre hors de la carte : " + zone.id; return false; }
            zone.anchors.push_back(k);
        }
        if (zone.anchors.empty()) { error = "zone sans ancre : " + zone.id; return false; }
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
        q.p = {p["x"].num(), p["y"].num()};
        q.r = p["r"].num(12);
        q.yaw = p["yaw_deg"].num() * kPi / 180;
        q.dungeon = p["dungeon"].str();
        if (zone_index(q.zone) < 0) { error = "lieu dans une zone inconnue : " + q.id; return false; }
        if (!inside(q.p)) { error = "lieu hors de la carte : " + q.id; return false; }
        for (auto& o : places) if (o.id == q.id) { error = "lieu en double : " + q.id; return false; }
        Pad pad;
        pad.p = q.p; pad.r = q.r;
        pad.z = p.find("z") ? p["z"].num() : -1e9;  // sans altitude : la moyenne du terrain
        pad.blend = p["blend_m"].num(0);            // zéro : le talus s'étire selon le terrain
        if (!(q.r >= 2 && q.r <= 200) || !(pad.blend >= 0 && pad.blend <= 120) || pad.z > 900) { error = "lieu aux dimensions hors bornes : " + q.id; return false; }
        places.push_back(q);
        place_pads.push_back(pad);
    }
    for (auto& g : r["gates"].items) {
        Gate q;
        q.id = g["id"].str(); q.zone = g["zone"].str(); q.to = g["to"].str(); q.kind = g["kind"].str();
        q.a = point(g["near"]);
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
        k.from = l["from"].str(); k.to = l["to"].str(); k.main = l["main"].truthy();
        k.id = l.find("id") ? l["id"].str() : "path_" + k.from + "_" + k.to; k.migrates = l["migrates"].truthy(); k.width = l["width_m"].num(4);
        if (!known(k.from) || !known(k.to) || k.from == k.to) { error = "chemin vers un lieu inconnu : " + k.from + " - " + k.to; return false; }
        for (auto& o : links) if (o.id == k.id) { error = "chemin en double : " + k.id; return false; }
        if (k.id.empty()) { error = "chemin sans nom : " + k.from + " - " + k.to; return false; }
        if (k.main && k.migrates) { error = "une grande route ne se ferme pas : " + k.from + " - " + k.to; return false; }
        if (!(k.width >= 2 && k.width <= 16)) { error = "largeur de chemin hors bornes : " + k.from + " - " + k.to; return false; }
        k.stone = l["stone"].truthy();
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
    arch_gate_distance = r["arch_rules"]["min_gate_distance_m"].num(250);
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
        u.zone = zone_index(q["zone"].str());
        bool known_kind = false;
        for (auto k : kinds) known_kind = known_kind || u.kind == k;
        if (u.zone < 0 || !known_kind || !fresh(u.id)) { error = "ruine refusée : " + u.id; return false; }
        ruins.push_back(u);
    }
    for (auto& d : r["dungeons"].items) {
        DungeonRules g;
        g.id = d["id"].str(); g.theme = d["theme"].str(); g.variant = d["variant"].str();
        g.encounters = int(d["encounters"].num(3)); g.extras = int(d["extras"].num(5)); g.tide = d["tide"].truthy();
        g.arena_radius = d["arena_radius_m"].num(16);
        if (const Json* row = row_by_id(bundle["dungeons"], g.id)) {  // la table du donjon l'emporte
            if (!row->operator[]("encounters").items.empty()) {
                g.encounters = 0;
                for (auto& e : (*row)["encounters"].items) { ++g.encounters; g.encounter_ids.push_back(e["id"].str()); }
            }
            g.arena_radius = (*row)["arena_radius_m"].num(g.arena_radius);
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
        p.w = q["width_m"].num(); p.d = q["depth_m"].num();
        if (p.zone < 0) continue;  // terrain d'un autre Titan
        if (zones[size_t(p.zone)].risk != Risk::Safe) { error = "terrain hors d'une zone sûre : " + p.id; return false; }
        if (!(p.w > 4 && p.d > 4 && p.w < 120 && p.d < 120) || !fresh(p.id)) { error = "terrain refusé : " + p.id; return false; }
        plots.push_back(p);
    }

    // Espèces utiles à cette carte, dans l'ordre de creatures.json.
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
        s.level = int(c["level"].num(1)); s.length = c["length_m"].num(1);
        s.group_min = int(c["group_min"].num(1)); s.group_target = int(c["group_target"].num(1));
        if (const Json* k = row_by_id(bundle["combat"], s.id)) {
            s.speed = (*k)["speed_mps"].num(3); s.aggro = (*k)["aggro_m"].num();
            for (auto& v : (*k)["variants"].items) s.variants.push_back({v["id"].str(), v["name"].str(), v["weight"].num()});
        }
        for (auto& m : bundle["mounts"]["records"].items) if (m["creature_id"].str() == s.id)
            for (auto& q : m["strains"].items) s.strains.push_back({q["id"].str(), q["name"].str(), q["color"].str(), q["wild_weight"].num()});
        herd_size.push_back(herd.items.size() == 2 ? std::make_pair(int(herd.items[0].num()), int(herd.items[1].num())) : std::make_pair(0, 0));
        habitat.push_back(life_table["habitat"][s.id].str());
        role.push_back(part.str());
        species.push_back(s);
    }
    for (auto& z : life_table["zones"].items) {
        const int zi = zone_index(z["zone"].str());
        if (zi < 0) continue;
        Life& l = life[size_t(zi)];
        l.herds = z["herds_km2"].num(); l.camps = z["camps_km2"].num();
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
        Roamer k{species_index(m["creature"].str()), zone_index(m["zone"].str()), m["loop_m"].num(400)};
        if (k.zone < 0) continue;
        if (k.species < 0 || zones[size_t(k.zone)].risk == Risk::Safe) { error = "rôdeur refusé : " + m["creature"].str(); return false; }
        roamers.push_back(k);
    }
    walk_speed = life_table["walk_mps"].num(5.5);
    safe_margin = life_table["safe_margin_m"].num(45);
    road_margin = life_table["road_margin_m"].num(16);
    arch_margin = life_table["arch_margin_m"].num(40);
    guard_share = life_table["ruin_guard_share"].num(0.8);

    // Trouvailles et ressources : chaque objet doit exister dans items.json.
    auto item = [&](const std::string& s) {
        if (row_by_id(bundle["items"], s)) return true;
        error = "objet absent de items.json : " + s;
        return false;
    };
    rotation_h = finds["rotation_h"].num(6);
    pvp_bonus = finds["pvp_site_multiplier"].num(1);
    for (auto& t : finds["tiers"].items) {
        Tier k;
        k.id = t["id"].str(); k.name = t["name"].str(); k.where = t["where"].str();
        k.sites = t["sites_km2"].num(); k.share = t["active_share"].num(); k.hint = t["hint_radius_m"].num(30);
        for (auto& i : t["items"].items) { if (!item(i.str())) return false; k.items.push_back(i.str()); }
        for (auto& z : finds["zone_items"].fields) {
            if (zone_index(z.first) < 0) { error = "zone inconnue dans finds.json : " + z.first; return false; }
            std::vector<std::string> list;
            for (auto& i : z.second[k.id].items) { if (!item(i.str())) return false; list.push_back(i.str()); }
            if (!list.empty()) k.by_zone.push_back({zone_index(z.first), list});
        }
        // Jamais plus de la moitié : un site ne sert pas deux rotations de suite.
        if (k.items.empty() || !(k.share > 0 && k.share <= 0.5) || k.sites <= 0) { error = "palier de trouvaille refusé : " + k.id; return false; }
        tiers.push_back(k);
    }
    for (auto& o : finds["nodes"].items) {
        Ore k{o["id"].str(), o["name"].str(), o["kind"].str(), o["habitat"].str(), o["per_km2"].num(), {}};
        if (!item(k.id)) return false;
        for (auto& z : o["zones"].items) {
            if (zone_index(z.str()) < 0) { error = "zone inconnue pour la ressource " + k.id; return false; }
            k.zones.push_back(zone_index(z.str()));
        }
        ores.push_back(k);
    }

    const Json& words = bundle["names"];
    for (auto& f : words["heads"].fields) {
        std::vector<Head> list;
        for (auto& h : f.second.items) if (h.items.size() == 2) list.push_back({h.items[0].str(), h.items[1].str() == "f"});
        heads.push_back({f.first, list});
    }
    for (auto& f : words["tails"].fields) {
        std::vector<std::string> list;
        for (auto& h : f.second.items) list.push_back(h.str());
        tails.push_back({f.first, list});
    }
    for (auto& a : words["adjectives"].items) if (a.items.size() == 2) adjectives.push_back({a.items[0].str(), a.items[1].str()});
    if (heads.empty() || tails.empty() || adjectives.empty()) { error = "banque de noms vide"; return false; }
    for (auto& f : r["town_variants"].fields) {
        if (place_at(f.first) < 0 || f.second.items.empty()) { error = "variantes d'un lieu inconnu : " + f.first; return false; }
        TownVariants t;
        t.place = f.first;
        for (auto& v : f.second.items) { t.ids.push_back(v["id"].str()); t.z.push_back(v["z"].num(-1e9)); }
        town_variants.push_back(t);
    }
    return true;
}

}  // namespace aelyra::world
