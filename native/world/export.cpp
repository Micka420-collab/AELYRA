#include "export.h"

#include <algorithm>
#include <cstring>
#include <initializer_list>

namespace aelyra::world {
namespace {

// Écriture JSON sans printf : les mêmes nombres donnent les mêmes octets avec toutes les bibliothèques C.
struct Json1 {
    std::string s;
    bool comma = false;
    void sep() { if (comma) s += ','; comma = true; }
    void open(char c) { sep(); s += c; comma = false; }
    void close(char c) { s += c; comma = true; }
    void key(const char* k) { sep(); s += '"'; s += k; s += "\":"; comma = false; }
    void raw(const std::string& v) { sep(); s += v; }
    void text(const std::string& v) {
        sep();
        s += '"';
        for (char ch : v) {
            const unsigned char u = static_cast<unsigned char>(ch);
            if (ch == '"' || ch == '\\') { s += '\\'; s += ch; }
            else if (u < 0x20) { const char* h = "0123456789abcdef"; s += "\\u00"; s += h[u >> 4]; s += h[u & 15]; }
            else s += ch;
        }
        s += '"';
    }
    void num(double v, int decimals = 2) {
        sep();
        int64_t p = 1;
        for (int i = 0; i < decimals; ++i) p *= 10;
        int64_t q = int64_t(std::floor(dabs(v) * double(p) + 0.5));
        if (v < 0 && q) s += '-';
        s += std::to_string(q / p);
        int64_t f = q % p;
        if (!f) return;
        s += '.';
        for (int64_t d = p / 10; d && f; d /= 10) { s += char('0' + f / d); f %= d; }
    }
    void flag(bool v) { sep(); s += v ? "true" : "false"; }
    void kv(const char* k, const std::string& v) { key(k); text(v); }
    void kv(const char* k, const char* v) { key(k); text(v); }
    void kn(const char* k, double v, int d = 2) { key(k); num(v, d); }
    void kb(const char* k, bool v) { key(k); flag(v); }
    void list(const char* k, std::initializer_list<double> v, int d = 2) { key(k); open('['); for (double x : v) num(x, d); close(']'); }
    void point(const char* k, V3 p) { list(k, {p.x, p.y, p.z}); }
};

std::string hex(uint64_t f) {
    std::string h;
    for (int i = 60; i >= 0; i -= 4) h += "0123456789abcdef"[(f >> i) & 15];
    return h;
}

const char* risk_name(Risk r) { return r == Risk::Safe ? "safe" : r == Risk::Frontier ? "frontier" : r == Risk::Pvp ? "pvp" : "arena"; }

void pieces(Json1& j, const std::vector<Piece>& list) {
    j.key("pieces"); j.open('[');
    for (auto& q : list) {
        j.open('[');
        j.num(q.kind, 0); j.num(q.variant, 0);
        for (float v : {q.x, q.y, q.z}) j.num(v);
        j.num(q.yaw, 3);
        for (float v : {q.sx, q.sy, q.sz}) j.num(v);
        if (q.lean_a >= 0 || q.lean_b >= 0) { j.num(q.lean_a, 0); j.num(q.lean_b, 0); }
        j.close(']');
    }
    j.close(']');
}
void beasts(Json1& j, const World& w, const std::vector<Beast>& list) {
    j.key("beasts"); j.open('[');
    for (auto& b : list) {
        j.open('[');
        j.num(b.species, 0); j.num(b.p.x); j.num(b.p.y); j.num(w.height(b.p.x, b.p.y)); j.num(b.yaw, 3); j.num(b.variant, 0); j.num(b.strain_a, 0); j.num(b.strain_b, 0);
        j.close(']');
    }
    j.close(']');
}

}  // namespace

std::string describe(const World& w) {
    Json1 j;
    const Recipe& r = w.recipe;
    auto zone = [&](int z) { return z < 0 ? std::string() : r.zones[size_t(z)].id; };
    j.open('{');
    j.kv("format", "aelyra.world/1"); j.kv("map", r.id); j.kv("name", r.name); j.kv("seed", std::to_string(w.seed));
    j.kv("fingerprint", hex(w.fingerprint()));
    j.kn("size_m", r.size); j.list("tide", {r.tide_low, r.tide_high});
    j.key("axes"); j.text("x est, y sud, z haut, mètres, origine au centre ; yaw en radians, de x vers y");
    j.key("faces"); j.open('{');
    for (size_t i = 0; i < r.town_variants.size(); ++i) j.kv(r.town_variants[i].place.c_str(), r.town_variants[i].ids[size_t(w.variant[i])]);
    j.close('}');
    j.key("zones"); j.open('[');
    for (auto& z : r.zones) {
        j.open('{');
        j.kv("id", z.id); j.kv("name", z.name); j.kv("biome", z.biome); j.kv("risk", risk_name(z.risk)); j.list("levels", {double(z.lo), double(z.hi)}, 0);
        j.kn("danger", z.danger, 0); j.kb("warning", z.warning); j.kb("consent", z.consent); j.kb("tidal", z.tidal);
        j.kn("area_m2", z.area, 0); j.kn("walkable_m2", z.walkable, 0); j.kn("threat_per_ha", z.threat); j.kn("retreat_s", z.retreat, 0);
        j.close('}');
    }
    j.close(']');
    j.key("places"); j.open('[');
    for (auto& p : w.places) {
        j.open('{'); j.kv("id", p.id); j.kv("name", p.name); j.kv("kind", p.kind); j.kv("zone", p.zone); j.point("p", {p.p.x, p.p.y, p.z}); j.kn("r", p.r); j.kn("yaw", p.yaw, 3);
        if (!p.dungeon.empty()) j.kv("dungeon", p.dungeon);
        j.close('}');
    }
    j.close(']');
    j.key("gates"); j.open('[');
    for (auto& g : w.gates) {
        j.open('{'); j.kv("id", g.id); j.kv("zone", g.zone); j.kv("to", g.to); j.kv("kind", g.kind);
        j.point("outside", {g.a.x, g.a.y, g.za}); j.point("inside", {g.b.x, g.b.y, g.zb}); j.point("line", {g.neck.x, g.neck.y, w.height(g.neck.x, g.neck.y)});
        j.list("sill", {g.sill.x, g.sill.y, g.zs, g.yaw}, 3);
        j.close('}');
    }
    j.close(']');
    j.key("paths"); j.open('[');
    for (auto& p : w.paths) {
        j.open('{'); j.kv("id", p.id); j.kv("from", p.from); j.kv("to", p.to); j.kb("main", p.main); j.kb("migrates", p.migrates); j.kb("inside_pvp", p.inside); j.kb("stone", p.stone); j.kn("width", p.width); j.kn("length", p.length, 0);
        j.key("pts"); j.open('['); for (auto& q : p.pts) { j.num(q.x); j.num(q.y); j.num(q.z); } j.close(']');
        j.close('}');
    }
    j.close(']');
    j.key("rivers"); j.open('[');
    for (auto& v : w.rivers) { j.open('['); for (size_t i = 0; i < v.pts.size(); ++i) { j.num(v.pts[i].x); j.num(v.pts[i].y); j.num(v.pts[i].z); j.num(v.width[i]); } j.close(']'); }
    j.close(']');
    j.key("lakes"); j.open('[');
    for (auto& l : w.lakes) { j.open('{'); j.kv("id", l.id); j.point("p", {l.p.x, l.p.y, l.z}); j.kn("area_m2", l.area, 0); j.close('}'); }
    j.close(']');
    j.key("crossings"); j.open('[');
    for (auto& c : w.crossings) { j.open('['); for (double v : {c.a.x, c.a.y, c.a.z, c.b.x, c.b.y, c.b.z, c.width}) j.num(v); j.close(']'); }
    j.close(']');
    // Les passerelles de pierre, par leur rang dans `crossings` : le pied de chaque pile.
    j.key("titan"); j.open('{'); j.key("eyes"); j.open('[');
    for (auto& e : r.hull.eyes()) { j.open('{'); j.point("p", e.p); j.list("gaze", {e.gaze.x, e.gaze.y, e.gaze.z}, 4); j.list("up", {e.up.x, e.up.y, e.up.z}, 4); j.kn("r", e.r); j.close('}'); }
    j.close(']'); j.close('}');
    j.key("vistas"); j.open('[');
    for (auto& v : r.vistas) {
        j.open('{'); j.kv("id", v.id); j.kv("name", v.name); j.point("eye", v.eye); j.point("look_at", v.look); j.kn("hfov", v.hfov, 4);
        j.key("sees"); j.open('['); for (auto& t : v.sees) j.text(t.id); j.close(']');
        j.key("keep_fine"); j.open('['); for (auto& b : v.fine) { j.open('['); for (double x : {b.first.x, b.first.y, b.second.x, b.second.y}) j.num(x); j.close(']'); } j.close(']');
        j.close('}');
    }
    j.close(']');
    j.key("viaducts"); j.open('[');
    for (size_t i = 0; i < w.crossings.size(); ++i) if (w.crossings[i].stone) {
        j.open('{'); j.kn("crossing", double(i), 0); j.key("piers"); j.open('['); for (auto& p : w.crossings[i].piers) { j.num(p.x); j.num(p.y); j.num(p.z); } j.close(']'); j.close('}');
    }
    j.close(']');
    j.key("falls"); j.open('[');
    for (auto& f : w.falls) {
        j.open('{'); j.kv("id", f.id); j.kv("name", f.name); j.point("top", f.top); j.list("dir", {f.dir.x, f.dir.y}, 3);
        j.kn("width", f.width); j.kn("foot", f.foot); j.kb("sea", f.sea);
        j.key("path"); j.open('[');
        for (auto& q : f.path) { j.open('['); j.num(q.x); j.num(q.y); j.num(q.z); j.close(']'); }
        j.close(']'); j.close('}');
    }
    j.close(']');
    // Les arbres posés à la main, que toute scène doit garder quel que soit son profil graphique.
    j.key("planted"); j.open('[');
    for (auto& t : w.planted) { j.open('{'); j.kv("plant", t.plant); j.point("p", t.p); j.kn("yaw", t.yaw, 3); j.kn("scale", t.scale, 3); j.close('}'); }
    j.close(']');
    j.key("arches"); j.open('[');
    for (auto& a : w.arches) {
        j.open('{'); j.kv("id", a.id); if (!a.quest.empty()) j.kv("quest", a.quest);
        j.kv("zone_a", zone(a.zone_a)); j.list("a", {a.a.x, a.a.y, a.za, a.yaw_a}, 3); j.kv("zone_b", zone(a.zone_b)); j.list("b", {a.b.x, a.b.y, a.zb, a.yaw_b}, 3);
        j.close('}');
    }
    j.close(']');
    j.key("plots"); j.open('[');
    for (auto& p : w.plots) { j.open('{'); j.kv("id", p.id); j.kv("type", p.type); j.kv("zone", zone(p.zone)); j.point("p", {p.p.x, p.p.y, p.z}); j.kn("w", p.w); j.kn("d", p.d); j.kn("yaw", p.yaw, 3); j.close('}'); }
    j.close(']');
    j.key("ruins"); j.open('[');
    for (auto& q : w.ruins) {
        j.open('{'); j.kv("id", q.id); j.kv("name", q.name); j.kv("kind", q.kind); j.kv("zone", zone(q.zone)); j.point("p", {q.p.x, q.p.y, q.z}); j.kn("yaw", q.yaw, 3); j.kn("r", q.r);
        j.point("entrance", q.entrance); j.point("core", q.core); j.point("inscription", q.inscription);
        j.key("caches"); j.open('['); for (auto& c : q.caches) { j.num(c.x); j.num(c.y); j.num(c.z); } j.close(']');
        pieces(j, q.pieces);
        j.close('}');
    }
    j.close(']');
    j.key("towns"); j.open('[');
    for (auto& t : w.towns) { j.open('{'); j.kv("id", t.id); if (!t.variant.empty()) j.kv("face", t.variant); j.kv("zone", zone(t.zone)); j.list("p", {t.p.x, t.p.y}); j.kn("r", t.r); pieces(j, t.pieces); j.close('}'); }
    j.close(']');
    j.key("doors"); j.open('[');
    for (auto& d : w.doors) { j.open('{'); j.kv("id", d.id); j.kv("theme", d.theme); j.kv("zone", zone(d.zone)); j.list("p", {d.p.x, d.p.y, d.z, d.yaw}, 3); j.kb("open", d.open); j.close('}'); }
    j.close(']');
    j.key("species"); j.open('[');
    for (auto& s : r.species) {
        j.open('{'); j.kv("id", s.id); j.kv("name", s.name); j.kv("disposition", s.disposition); j.kn("level", s.level, 0); j.kn("length_m", s.length); j.kn("speed", s.speed);
        j.key("variants"); j.open('['); for (auto& v : s.variants) j.text(v.name); j.close(']');
        j.key("strains"); j.open('['); for (auto& v : s.strains) { j.open('['); j.text(v.name); j.text(v.color); j.close(']'); } j.close(']');
        j.close('}');
    }
    j.close(']');
    j.key("herds"); j.open('[');
    for (auto& h : w.herds) {
        j.open('{'); j.kv("id", h.id); j.kv("zone", zone(h.zone)); j.kv("species", r.species[size_t(h.species)].id); j.kn("r", h.r);
        j.list("graze", {h.graze.x, h.graze.y}); j.list("drink", {h.drink.x, h.drink.y}); j.list("rest", {h.rest.x, h.rest.y});
        beasts(j, w, h.beasts); j.close('}');
    }
    j.close(']');
    j.key("camps"); j.open('[');
    for (auto& c : w.camps) {
        j.open('{'); j.kv("id", c.id); j.kv("kind", c.kind); if (!c.ruin.empty()) j.kv("ruin", c.ruin); j.kv("zone", zone(c.zone)); j.list("p", {c.p.x, c.p.y}); j.kn("r", c.r); j.kn("level", w.level_at(c.p, c.zone), 0);
        if (!c.loop.empty()) { j.key("loop"); j.open('['); for (auto& q : c.loop) { j.num(q.x); j.num(q.y); } j.close(']'); }
        beasts(j, w, c.beasts); j.close('}');
    }
    j.close(']');
    j.key("finds"); j.open('[');
    for (auto& f : w.finds) { j.open('{'); j.kv("id", f.id); j.kv("tier", f.tier); j.kv("item", f.item); if (!f.ruin.empty()) j.kv("ruin", f.ruin); j.kv("zone", zone(f.zone)); j.point("p", f.p); j.kn("hint", f.hint, 0); j.close('}'); }
    j.close(']');
    j.key("nodes"); j.open('[');
    for (auto& n : w.nodes) { j.open('{'); j.kv("id", n.id); j.kv("item", n.item); j.kv("kind", n.kind); j.kv("zone", zone(n.zone)); j.point("p", n.p); j.kn("yaw", n.yaw, 3); j.close('}'); }
    j.close(']');
    j.key("subareas"); j.open('[');
    for (auto& s : w.subareas) { j.open('{'); j.kv("id", s.id); j.kv("name", s.name); j.kv("feature", s.feature); j.kv("zone", zone(s.zone)); j.list("p", {s.p.x, s.p.y}); j.kn("r", s.r, 0); j.close('}'); }
    j.close(']');
    // Les meutes de la nuit : `loop` est un chemin fermé, au sol, en [x, y, z]. Quand elles sortent et où elles en sont : native/night/night.h.
    j.key("night"); j.open('{'); j.kv("fingerprint", hex(w.night_fingerprint()));
    j.key("packs"); j.open('[');
    for (auto& p : w.packs) {
        j.open('{'); j.kv("id", p.id); j.kv("zone", zone(p.zone)); j.kv("beside", p.beside); j.kn("level", p.level, 0); j.kn("length", p.length, 1);
        j.key("loop"); j.open('['); for (auto& q : p.loop) { j.open('['); j.num(q.x); j.num(q.y); j.num(q.z); j.close(']'); } j.close(']');
        j.close('}');
    }
    j.close(']'); j.close('}');
    j.key("dungeons"); j.open('[');
    for (auto& d : w.dungeons) j.raw(describe(d));
    j.close(']');
    j.key("checks"); j.open('[');
    for (auto& c : w.checks) { j.open('{'); j.kv("id", c.id); j.kv("text", c.text); j.kb("ok", c.ok); j.kn("value", c.value); j.close('}'); }
    j.close(']');
    j.close('}');
    return j.s;
}

std::string describe(const Dungeon& d) {
    static const char* rooms[] = {"entrance", "passage", "arena", "boss", "key", "lever", "cache", "lore", "secret", "hub"};
    static const char* links[] = {"open", "key", "lever", "cleared", "drop", "shortcut", "lift", "secret", "low_tide", "high_tide"};
    Json1 j;
    j.open('{');
    j.kv("id", d.id); if (!d.rules.name.empty()) j.kv("name", d.rules.name); if (!d.rules.keeper.empty()) j.kv("keeper", d.rules.keeper); j.kv("theme", d.theme); if (!d.variant.empty()) j.kv("face", d.variant); j.kv("seed", std::to_string(d.seed));
    j.kn("cell_m", kDungeonCell); j.list("size", {double(d.width), double(d.height)}, 0); j.kn("start", d.start, 0); j.kn("boss", d.boss, 0); j.kn("walk_m", d.walk_m, 0);
    j.kn("encounters", d.encounters, 0); j.kn("keys", d.keys, 0); j.kn("levers", d.levers, 0);
    j.key("patterns"); j.open('['); for (auto& p : d.patterns) j.text(p); j.close(']');
    j.key("rooms"); j.open('[');
    for (auto& r : d.rooms) {
        j.open('{'); j.kv("kind", rooms[size_t(r.kind)]); j.list("at", {double(r.x), double(r.y), double(r.w), double(r.h)}, 0); j.kn("z", r.z);
        if (r.encounter >= 0) { j.kn("encounter", r.encounter, 0); if (size_t(r.encounter) < d.rules.encounter_ids.size()) j.kv("fight", d.rules.encounter_ids[size_t(r.encounter)]); }
        if (r.scene >= 0) { j.kv("scene", d.rules.scenes[size_t(r.scene)].id); j.kv("scene_name", d.rules.scenes[size_t(r.scene)].name); }
        if (r.key >= 0) j.kn("key", r.key, 0);
        if (r.lever >= 0) j.kn("lever", r.lever, 0);
        if (r.checkpoint) j.kb("checkpoint", true);
        if (r.tide_switch) j.kb("tide_switch", true);
        j.close('}');
    }
    j.close(']');
    j.key("links"); j.open('[');
    for (auto& l : d.links) {
        j.open('{'); j.kn("a", l.a, 0); j.kn("b", l.b, 0); j.kv("kind", links[size_t(l.kind)]); if (l.arg >= 0) j.kn("arg", l.arg, 0);
        j.key("path"); j.open('['); for (auto& c : l.path) { j.num(c.x, 0); j.num(c.y, 0); } j.close(']');
        j.close('}');
    }
    j.close(']');
    j.key("proof"); j.open('{'); j.kb("ok", d.proof.ok()); j.kb("solvable", d.proof.solvable); j.kb("no_dead_end", d.proof.no_dead_end); j.kb("ordered", d.proof.ordered); j.kb("all_rooms", d.proof.all_rooms); j.kb("geometry", d.proof.geometry); j.kb("scenes", d.proof.scenes); j.kn("states", d.proof.states, 0); j.kn("shortest", d.proof.shortest, 0); j.close('}');
    j.close('}');
    return j.s;
}

// ---------------------------------------------------------------------------------------------- budgets

Budget measure_budget(const World& w, const Flora& f) {
    Budget b;
    const int n = 32;  // cellules de 128 m, la dernière déborde de 64 m
    b.cells.resize(size_t(n) * n);
    for (int k = 0; k < n * n; ++k) { b.cells[size_t(k)].x = k % n; b.cells[size_t(k)].y = k / n; }
    auto cell = [&](double x, double y) -> Budget::Cell& {
        const int i = std::min(n - 1, std::max(0, int((x + 2016) / 128))), j = std::min(n - 1, std::max(0, int((y + 2016) / 128)));
        return b.cells[size_t(j) * n + size_t(i)];
    };
    struct Item { float x, y, rank; int tris[3]; };
    std::vector<Item> items;
    std::vector<int> cost[3];
    for (int l = 0; l < 3; ++l) for (size_t s = 0; s < f.species.size(); ++s) {
        const PlantSpec& p = f.species[s];
        const bool low = p.layer == Layer::Shrub || p.layer == Layer::Ground;
        cost[l].push_back(low && l == 2 ? 0 : f.plant(int(s), 0, l, false, w.seed).triangles());  // le sous-bois disparaît au loin
    }
    std::vector<Plant> plants;
    for (Layer layer : {Layer::Tree, Layer::Rock, Layer::Shrub}) {
        plants.clear();
        for (int j = 0; j < Flora::kCells; ++j) for (int i = 0; i < Flora::kCells; ++i) f.cell(w, i, j, layer, plants);
        for (auto& p : plants) {
            Budget::Cell& c = cell(p.x, p.y);
            ++(layer == Layer::Tree ? c.trees : layer == Layer::Rock ? c.rocks : c.shrubs);
            items.push_back({p.x, p.y, p.rank, {cost[0][p.species], cost[1][p.species], cost[2][p.species]}});
        }
    }
    auto built = [&](const std::vector<Piece>& list) {
        for (auto& q : list) {
            ++cell(q.x, q.y).modules;
            const int full = pieces_mesh({q}, {q.x, q.y, q.z}, 0).triangles(), far = pieces_mesh({q}, {q.x, q.y, q.z}, 1).triangles();
            items.push_back({q.x, q.y, 0, {full, far, far}});
        }
    };
    for (auto& r : w.ruins) built(r.pieces);
    for (auto& t : w.towns) built(t.pieces);
    struct Body { float x, y; };
    std::vector<Body> bodies;
    auto herd = [&](const std::vector<Beast>& list) { for (auto& q : list) { ++cell(q.p.x, q.p.y).beasts; bodies.push_back({float(q.p.x), float(q.p.y)}); } };
    for (auto& h : w.herds) herd(h.beasts);
    for (auto& c : w.camps) herd(c.beasts);

    // Vues d'essai : chaque lieu, chaque ruine, et un point de chemin tous les 40 m environ.
    std::vector<V2> eyes;
    for (auto& p : w.places) eyes.push_back(p.p);
    for (auto& r : w.ruins) eyes.push_back(r.p);
    for (auto& p : w.paths) for (size_t i = 0; i < p.pts.size(); i += 10) eyes.push_back({p.pts[i].x, p.pts[i].y});
    // Rangement par tuiles de 64 m, pour ne visiter que les alentours.
    std::vector<std::vector<uint32_t>> tile(64 * 64);
    for (size_t i = 0; i < items.size(); ++i) tile[size_t(std::min(63, std::max(0, int((items[i].y + 2048) / 64)))) * 64 + size_t(std::min(63, std::max(0, int((items[i].x + 2048) / 64))))].push_back(uint32_t(i));
    static const struct { const char* name; double near, mid, far; } rings[] = {{"faible", 25, 70, 260}, {"moyen", 35, 100, 420}, {"élevé", 45, 130, 640}, {"ultra", 60, 180, 900}, {"cinématique", 90, 260, 1400}};
    for (auto& ring : rings) {
        Budget::View worst;
        worst.profile = ring.name;
        for (auto& p : f.profiles) if (p.first == ring.name) worst.share = p.second;
        for (auto& eye : eyes) {
            int tris[8] = {0}, count[8] = {0};  // huit secteurs de 45 degrés
            const int reach = int(ring.far / 64) + 1, ci = int((eye.x + 2048) / 64), cj = int((eye.y + 2048) / 64);
            for (int tj = std::max(0, cj - reach); tj <= std::min(63, cj + reach); ++tj) for (int ti = std::max(0, ci - reach); ti <= std::min(63, ci + reach); ++ti)
                for (uint32_t k : tile[size_t(tj) * 64 + size_t(ti)]) {
                    const Item& it = items[k];
                    if (it.rank > worst.share) continue;
                    const double dx = it.x - eye.x, dy = it.y - eye.y, d2 = dx * dx + dy * dy;
                    if (d2 > ring.far * ring.far) continue;
                    const int lod = d2 < ring.near * ring.near ? 0 : (d2 < ring.mid * ring.mid ? 1 : 2);
                    if (!it.tris[lod]) continue;
                    const int side = (dx > 0 ? 1 : 0) | (dy > 0 ? 2 : 0) | (dabs(dx) > dabs(dy) ? 4 : 0);
                    tris[side] += it.tris[lod]; ++count[side];
                }
            // Secteurs voisins : les deux moitiés d'un même quart de tour.
            for (int q = 0; q < 4; ++q) if (tris[q] + tris[q | 4] > worst.triangles) {
                worst.triangles = tris[q] + tris[q | 4]; worst.instances = count[q] + count[q | 4]; worst.at = eye;
                worst.beasts = 0;
                for (auto& a : bodies) if (dist({a.x, a.y}, eye) < ring.mid) ++worst.beasts;
            }
        }
        b.views.push_back(worst);
    }
    return b;
}

std::string describe(const Budget& b) {
    Json1 j;
    j.open('{');
    j.kv("format", "aelyra.budget/1"); j.kv("note", "Compte de triangles et d'instances sur les données, pas une mesure d'images par seconde. Bâtiments, plantes et bêtes autour du joueur : ni le sol, ni la peau du Titan, ni le lointain, ni les ombres.");
    j.kn("cell_m", 128);
    j.key("worst_views"); j.open('[');
    for (auto& v : b.views) { j.open('{'); j.kv("profile", v.profile); j.kn("plant_share", v.share); j.kn("instances", v.instances, 0); j.kn("triangles", v.triangles, 0); j.kn("beasts_near", v.beasts, 0); j.list("at", {v.at.x, v.at.y}, 0); j.close('}'); }
    j.close(']');
    j.key("cells"); j.open('[');
    for (auto& c : b.cells) if (c.trees + c.shrubs + c.rocks + c.modules + c.beasts) { j.open('['); for (int v : {c.x, c.y, c.trees, c.shrubs, c.rocks, c.modules, c.beasts}) j.num(v, 0); j.close(']'); }
    j.close(']');
    j.close('}');
    return j.s;
}

// ---------------------------------------------------------------------------------------------- GLB

// glTF 2.0 : y vers le haut, repère direct. On échange y et z, et l'on retourne les triangles.
namespace {

// Au 1/1024 de mètre : la valeur écrite en binaire et celle des bornes en JSON sont exactement les mêmes.
double snap_mm(double v) { return std::floor(v * 1024 + 0.5) / 1024; }
void f32(std::string& bin, double v) { const float f = float(v); char q[4]; std::memcpy(q, &f, 4); bin.append(q, 4); }
std::string glb(std::string json, std::string bin) {
    while (json.size() % 4) json += ' ';
    while (bin.size() % 4) bin += '\0';
    std::string out;
    auto u32 = [&](uint32_t v) { for (int i = 0; i < 4; ++i) out += char((v >> (8 * i)) & 255); };
    u32(0x46546C67); u32(2); u32(uint32_t(12 + 8 + json.size() + 8 + bin.size()));
    u32(uint32_t(json.size())); u32(0x4E4F534A); out += json;
    u32(uint32_t(bin.size())); u32(0x004E4942); out += bin;
    return out;
}


// Une maille et ses attributs, un tableau d'octets chacun. Le glTF a son axe vertical en y : `lay` échange y et z, et `turn` retourne les facettes.
struct Stream { const char* name; const char* shape; int component; std::string bytes; };
std::string gltf_streams(const std::string& name, const std::string& material, uint32_t n, std::vector<Stream> parts, const std::vector<uint32_t>& idx, V3 lo, V3 hi) {
    Stream turned{"", "SCALAR", 5125, {}};
    turned.bytes.reserve(idx.size() * 4);
    for (size_t i = 0; i + 2 < idx.size(); i += 3) for (uint32_t v : {idx[i], idx[i + 2], idx[i + 1]}) { char q[4]; std::memcpy(q, &v, 4); turned.bytes.append(q, 4); }
    parts.push_back(std::move(turned));
    const size_t last = parts.size() - 1;
    std::string bin;
    Json1 j;
    j.open('{');
    j.key("asset"); j.open('{'); j.kv("version", "2.0"); j.kv("generator", "AELYRA native/world"); j.close('}');
    j.kn("scene", 0, 0);
    j.key("scenes"); j.open('['); j.open('{'); j.list("nodes", {0}, 0); j.close('}'); j.close(']');
    j.key("nodes"); j.open('['); j.open('{'); j.kv("name", name); j.kn("mesh", 0, 0); j.close('}'); j.close(']');
    j.key("meshes"); j.open('['); j.open('{'); j.kv("name", name); j.key("primitives"); j.open('['); j.open('{'); j.key("attributes"); j.open('{');
    for (size_t i = 0; i < last; ++i) j.kn(parts[i].name, double(i), 0);
    j.close('}'); j.kn("indices", double(last), 0); j.kn("material", 0, 0); j.close('}'); j.close(']'); j.close('}'); j.close(']');
    j.key("materials"); j.open('['); j.open('{'); j.kv("name", material); j.key("pbrMetallicRoughness"); j.open('{'); j.kn("metallicFactor", 0); j.kn("roughnessFactor", 0.85); j.close('}'); j.close('}'); j.close(']');
    j.key("bufferViews"); j.open('[');
    for (size_t i = 0; i <= last; ++i) {
        j.open('{'); j.kn("buffer", 0, 0); j.kn("byteOffset", double(bin.size()), 0); j.kn("byteLength", double(parts[i].bytes.size()), 0); j.kn("target", i == last ? 34963 : 34962, 0); j.close('}');
        bin += parts[i].bytes;
    }
    j.close(']');
    j.key("accessors"); j.open('[');
    for (size_t i = 0; i <= last; ++i) {
        j.open('{'); j.kn("bufferView", double(i), 0); j.kn("byteOffset", 0, 0); j.kn("componentType", parts[i].component, 0); j.kn("count", i == last ? double(idx.size()) : n, 0); j.kv("type", parts[i].shape);
        if (parts[i].component == 5121) j.kb("normalized", true);
        if (i == 0) { j.list("min", {lo.x, lo.y, lo.z}, 10); j.list("max", {hi.x, hi.y, hi.z}, 10); }
        j.close('}');
    }
    j.close(']');
    j.key("buffers"); j.open('['); j.open('{'); j.kn("byteLength", double(bin.size()), 0); j.close('}'); j.close(']');
    j.close('}');
    return glb(std::move(j.s), std::move(bin));
}
// Positions et normales d'une maille, y et z échangés. Rend aussi sa boîte.
struct Shape { Stream p{"POSITION", "VEC3", 5126, {}}, n{"NORMAL", "VEC3", 5126, {}}; V3 lo{1e9, 1e9, 1e9}, hi{-1e9, -1e9, -1e9};
    void add(V3 at, V3 normal) {
        const V3 q{snap_mm(at.x), snap_mm(at.z), snap_mm(at.y)}, m = norm3({normal.x, normal.z, normal.y});
        lo = {dmin(lo.x, q.x), dmin(lo.y, q.y), dmin(lo.z, q.z)}; hi = {dmax(hi.x, q.x), dmax(hi.y, q.y), dmax(hi.z, q.z)};
        for (double v : {q.x, q.y, q.z}) f32(p.bytes, v);
        for (double v : {m.x, m.y, m.z}) f32(n.bytes, v);
    }
};
char unit_byte(double v) { return char(uint8_t(std::floor(255 * sat(v) + 0.5))); }

}  // namespace

std::string gltf_skin(const World::Peel& peel, const std::string& name) {
    Shape s;
    Stream scale{"TEXCOORD_0", "VEC2", 5126, {}}, shade{"TEXCOORD_1", "VEC2", 5126, {}}, look{"COLOR_0", "VEC4", 5121, {}};
    for (size_t i = 0; i < peel.net.v.size(); ++i) {
        const NetVertex& q = peel.net.v[i];
        s.add(q.p, q.n);
        f32(scale.bytes, q.skin.scale); f32(scale.bytes, q.skin.shell);
        f32(shade.bytes, q.ao); f32(shade.bytes, peel.walk[i] / 255.0);
        for (double c : {q.skin.horn, q.skin.mineral, dmax(q.skin.moss, peel.foot[i] / 255.0), q.skin.crease}) look.bytes += unit_byte(c);
    }
    return gltf_streams(name, "peau_du_titan", uint32_t(peel.net.v.size()), {std::move(s.p), std::move(s.n), std::move(scale), std::move(shade), std::move(look)}, peel.net.idx, s.lo, s.hi);
}

// Herbe, terre, roche et carapace dans la couleur ; sable, vase, cendre et pavage dans les deux jeux de coordonnées : Unreal ne lit qu'une couleur par sommet.
std::string gltf_crust(const World::Crust& crust, const std::string& name) {
    Shape s;
    Stream shore{"TEXCOORD_0", "VEC2", 5126, {}}, road{"TEXCOORD_1", "VEC2", 5126, {}}, land{"COLOR_0", "VEC4", 5121, {}};
    for (size_t i = 0; i < crust.p.size(); ++i) {
        const uint8_t* m = &crust.matter[i * World::kLayers];
        s.add(crust.p[i], crust.n[i]);
        for (int k = 0; k < 4; ++k) land.bytes += char(m[k]);
        for (int k = 0; k < 2; ++k) { f32(shore.bytes, m[4 + k] / 255.0); f32(road.bytes, m[6 + k] / 255.0); }
    }
    return gltf_streams(name, "sol_sur_le_titan", uint32_t(crust.p.size()), {std::move(s.p), std::move(s.n), std::move(shore), std::move(road), std::move(land)}, crust.idx, s.lo, s.hi);
}

std::string gltf_binary(const Mesh& m, const std::string& name) {
    const uint32_t n = uint32_t(m.vertices()), k = uint32_t(m.idx.size());
    std::string bin;
    V3 lo{1e9, 1e9, 1e9}, hi{-1e9, -1e9, -1e9};
    for (uint32_t i = 0; i < n; ++i) {
        const V3 p{snap_mm(m.pos[i * 3]), snap_mm(m.pos[i * 3 + 2]), snap_mm(m.pos[i * 3 + 1])};
        lo = {dmin(lo.x, p.x), dmin(lo.y, p.y), dmin(lo.z, p.z)}; hi = {dmax(hi.x, p.x), dmax(hi.y, p.y), dmax(hi.z, p.z)};
        f32(bin, p.x); f32(bin, p.y); f32(bin, p.z);
    }
    for (uint32_t i = 0; i < n; ++i) {
        const V3 v = norm3({m.nrm[i * 3], m.nrm[i * 3 + 2], m.nrm[i * 3 + 1]});
        f32(bin, v.x); f32(bin, v.y); f32(bin, v.z);
    }
    for (uint32_t i = 0; i < n; ++i) { f32(bin, m.uv[i * 2]); f32(bin, 1 - m.uv[i * 2 + 1]); }
    for (uint32_t i = 0; i < n; ++i) for (int c = 0; c < 4; ++c) bin += char(c == 3 ? 255 : m.rgba[i * 4 + size_t(c)]);
    for (uint32_t i = 0; i + 2 < k; i += 3) for (uint32_t v : {m.idx[i], m.idx[i + 2], m.idx[i + 1]}) { char q[4]; std::memcpy(q, &v, 4); bin.append(q, 4); }
    const uint32_t bark = m.bark_indices && m.bark_indices < k ? m.bark_indices : k;
    Json1 j;
    j.open('{');
    j.key("asset"); j.open('{'); j.kv("version", "2.0"); j.kv("generator", "AELYRA native/world"); j.close('}');
    j.kn("scene", 0, 0);
    j.key("scenes"); j.open('['); j.open('{'); j.list("nodes", {0}, 0); j.close('}'); j.close(']');
    j.key("nodes"); j.open('['); j.open('{'); j.kv("name", name); j.kn("mesh", 0, 0); j.close('}'); j.close(']');
    auto primitive = [&](int indices, int material) {
        j.open('{'); j.key("attributes"); j.open('{'); j.kn("POSITION", 0, 0); j.kn("NORMAL", 1, 0); j.kn("TEXCOORD_0", 2, 0); j.kn("COLOR_0", 3, 0); j.close('}');
        j.kn("indices", indices, 0); j.kn("material", material, 0); j.close('}');
    };
    j.key("meshes"); j.open('['); j.open('{'); j.kv("name", name); j.key("primitives"); j.open('['); primitive(4, 0); if (bark < k) primitive(5, 1); j.close(']'); j.close('}'); j.close(']');
    j.key("materials"); j.open('[');
    j.open('{'); j.kv("name", bark < k ? "bois" : "module"); j.key("pbrMetallicRoughness"); j.open('{'); j.kn("metallicFactor", 0); j.kn("roughnessFactor", 0.9); j.close('}'); j.close('}');
    if (bark < k) { j.open('{'); j.kv("name", "feuillage"); j.kb("doubleSided", true); j.key("pbrMetallicRoughness"); j.open('{'); j.kn("metallicFactor", 0); j.kn("roughnessFactor", 0.8); j.close('}'); j.close('}'); }
    j.close(']');
    const uint32_t at[6] = {0, n * 12, n * 24, n * 32, n * 36, n * 36 + bark * 4};
    auto view = [&](uint32_t offset, uint32_t bytes, int target) { j.open('{'); j.kn("buffer", 0, 0); j.kn("byteOffset", offset, 0); j.kn("byteLength", bytes, 0); j.kn("target", target, 0); j.close('}'); };
    j.key("bufferViews"); j.open('['); view(at[0], n * 12, 34962); view(at[1], n * 12, 34962); view(at[2], n * 8, 34962); view(at[3], n * 4, 34962); view(at[4], k * 4, 34963); j.close(']');
    auto accessor = [&](int v, uint32_t offset, int type, uint32_t count, const char* shape, bool normalized, bool bounds) {
        j.open('{'); j.kn("bufferView", v, 0); j.kn("byteOffset", offset, 0); j.kn("componentType", type, 0); j.kn("count", count, 0); j.kv("type", shape);
        if (normalized) j.kb("normalized", true);
        if (bounds) { j.list("min", {lo.x, lo.y, lo.z}, 10); j.list("max", {hi.x, hi.y, hi.z}, 10); }
        j.close('}');
    };
    j.key("accessors"); j.open('[');
    accessor(0, 0, 5126, n, "VEC3", false, true); accessor(1, 0, 5126, n, "VEC3", false, false); accessor(2, 0, 5126, n, "VEC2", false, false); accessor(3, 0, 5121, n, "VEC4", true, false);
    accessor(4, 0, 5125, bark, "SCALAR", false, false); if (bark < k) accessor(4, bark * 4, 5125, k - bark, "SCALAR", false, false);
    j.close(']');
    j.key("buffers"); j.open('['); j.open('{'); j.kn("byteLength", double(bin.size()), 0); j.close('}'); j.close(']');
    j.close('}');
    return glb(std::move(j.s), std::move(bin));
}

}  // namespace aelyra::world
