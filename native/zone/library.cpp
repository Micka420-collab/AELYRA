#include "zone/library.h"

#include <algorithm>
#include <cmath>

#include "combat/temper.h"

namespace aelyra {
namespace {

constexpr double kMost = 1e6;  // au-delà, une longueur, une durée ou un nombre est une faute de frappe

bool finite(double v) { return std::isfinite(v) && std::fabs(v) < kMost; }
bool positive(double v) { return finite(v) && v > 0; }

// Seuls ces genres d'objets s'ouvrent comme une conversation, et peuvent donc proposer un choix.
// Un nom sert de clé chez l'hôte, et les noms d'Unreal ignorent les majuscules dans un jeu livré : deux identifiants ne diffèrent
// jamais par la casse seule. « none » y veut dire « aucun nom ».
bool plain(const std::string& id) {
    if (id.empty() || id == "none") return false;
    for (char c : id) if (!(c >= 'a' && c <= 'z') && !(c >= '0' && c <= '9') && c != '_') return false;
    return true;
}

bool speaks(const std::string& kind) { return kind == "npc" || kind == "chest" || kind == "clue"; }

// Une position mal écrite vaudrait zéro sans rien dire, et une liste absente ferait oublier une étape.
bool sound_place(const Json& j, std::initializer_list<const char*> numbers, std::initializer_list<const char*> lists) {
    for (const char* key : {"x", "y"}) if (const Json* v = j.find(key); !v || v->kind != Json::Number) return false;
    for (const char* key : numbers) if (const Json* v = j.find(key); v && v->kind != Json::Number) return false;
    for (const char* key : lists) if (const Json* v = j.find(key); v && v->kind != Json::Array) return false;
    return true;
}

bool index(const Json& table, const char* name, std::map<std::string, const Json*>& out, std::string& error) {
    for (auto& row : table["records"].items) {
        const std::string& id = row["id"].str();
        if (id.empty() || !out.emplace(id, &row).second) { error = std::string(name) + " : identifiant vide ou en double"; return false; }
    }
    if (out.empty()) { error = std::string(name) + " : table vide"; return false; }
    return true;
}

// Rayon de placement et position sont ceux de la carte ; le reste vient des règles.
Fixture read_fixture(const Json& j) {
    Fixture f;
    f.key = j["key"].str();
    f.kind = j["kind"].str();
    f.npc = j["npc_id"].str();
    f.zone = j["zone_id"].str();
    for (auto& s : j["steps"].items) f.steps.push_back(s.str());
    for (auto& i : j["items"].items) f.items.emplace_back(i["item_id"].str(), int64_t(i["qty"].num(1)));
    f.gold = int64_t(j["gold"].num());
    f.x = j["x"].num(); f.y = j["y"].num(); f.z = j["z"].num();
    f.yaw = j["yaw_deg"].num();
    f.radius = j["radius_m"].num();
    return f;
}

Camp read_camp(const Json& j) {
    Camp c;
    c.key = j["key"].str();
    c.creature = j["creature_id"].str();
    c.zone = j["zone_id"].str();
    c.x = j["x"].num(); c.y = j["y"].num(); c.z = j["z"].num();
    c.radius = j["radius_m"].num();
    c.respawn = j["respawn_s"].num();
    c.count = int(j["count"].num(1));
    c.level = int(j["level"].num());
    return c;
}

}  // namespace

double RealmRules::sprint_of(const std::string& class_id) const {
    auto it = sprint.find(class_id);
    if (it == sprint.end()) it = sprint.find("default");
    return it == sprint.end() ? 1 : it->second;
}

const std::vector<const char*>& Library::files() {
    static const std::vector<const char*> names = {"items", "abilities", "creatures", "classes", "equipment", "creature_combat", "talents", "combat", "loot_tables",
                                                   "quests", "lexicon", "npcs", "zones", "economy", "realm", "places", "night",
                                                   "recipes", "crafts", "estate", "experience", "falls"};
    return names;
}

const Place* Library::place(const std::string& id) const {
    for (auto& p : places) if (p.id == id) return &p;
    return nullptr;
}

double Library::radius(const Fixture& f) const {
    if (f.radius > 0) return f.radius;
    auto it = rules.kinds.find(f.kind);
    return it == rules.kinds.end() ? 0 : it->second.radius;
}

bool Library::valid(const Fixture& f, std::string& error) const {
    auto fail = [&](const std::string& why) { error = "Objet « " + f.key + " » : " + why; return false; };
    if (f.key.size() > size_t(rules.arg_bytes_max)) return fail("nom trop long");
    if (!plain(f.key)) return fail("le nom s'écrit en minuscules, chiffres et « _ »");
    if (!rules.kinds.count(f.kind) || f.kind == "remains" || f.kind == "bundle") return fail("genre inconnu : " + f.kind);
    if (f.kind == "npc" ? !folk.count(f.npc) : !f.npc.empty() && !folk.count(f.npc)) return fail("personnage inconnu : " + f.npc);
    if (!zones.count(f.zone)) return fail("zone inconnue : " + f.zone);
    if (!finite(f.x) || !finite(f.y) || !finite(f.z) || !finite(f.yaw) || !finite(f.radius) || f.radius < 0) return fail("position invalide");
    if (f.gold < 0 || f.gold > Ledger::kMaxAmount) return fail("or invalide");
    if (f.kind != "loot" && (f.gold || !f.items.empty())) return fail("seul un butin contient quelque chose");
    for (auto& i : f.items) if (!items.count(i.first) || i.second < 1 || i.second > Ledger::kMaxAmount) return fail("contenu invalide : " + i.first);
    for (auto& s : f.steps) {
        size_t dot = s.find('.');
        const StoryQuest* q = dot == std::string::npos ? nullptr : story.quest(s.substr(0, dot));
        const StoryStep* found = nullptr;
        if (q) for (auto& step : q->steps) if (step.id == s.substr(dot + 1)) found = &step;
        if (!found) return fail("étape inconnue : " + s);
        if (found->zone != f.zone) return fail("étape d'une autre zone : " + s);
        if (!found->options.empty() && (!speaks(f.kind) || found->npc != f.npc)) return fail("cette étape propose un choix, à poser sur une personne, un coffre ou un indice : " + s);
    }
    return true;
}

Camp Library::whole(Camp c) const {
    if (c.respawn == 0) c.respawn = rules.respawn;
    const night::Wild* wild = c.prowls() ? nights.wild(c.zone) : nullptr;
    if (wild && c.members.empty()) c.members = wild->pack;
    if (!c.members.empty()) {
        c.creature = c.members[0];
        c.count = int(c.members.size());
    }
    return c;
}

bool Library::valid(const Camp& given, std::string& error) const {
    const Camp c = whole(given);
    auto fail = [&](const std::string& why) { error = "Camp « " + c.key + " » : " + why; return false; };
    if (!plain(c.key)) return fail("le nom s'écrit en minuscules, chiffres et « _ »");
    if (!zones.count(c.zone)) return fail("zone inconnue : " + c.zone);
    if (!finite(c.x) || !finite(c.y) || !finite(c.z) || !finite(c.radius) || c.radius < 0 || !finite(c.respawn) || c.respawn < 0) return fail("position ou délai invalide");
    if (c.count < 1 || c.count > 50 || c.level < 0 || c.level > reference.rules.level_max) return fail("nombre ou niveau invalide");
    for (size_t den = 0; den < std::max<size_t>(1, c.members.size()); ++den) {
        const std::string& id = c.member(den);
        Stats probe;
        if (!creatures.count(id)) return fail("créature inconnue : " + id);
        if (!reference.creature(id, "base", c.level, 1, 1, probe, error)) return fail(std::string(error));
        if (c.prowls() && (!creatures.at(id).hunts() || probe.speed <= 0)) return fail("une meute de nuit ne prend ni boss, ni bête paisible, ni bête enracinée : " + id);
    }
    if (!c.prowls()) return true;
    if (!nights.wild(c.zone)) return fail("aucune meute ne sort dans cette zone : " + c.zone);
    if (c.members.size() > nights.formation.size()) return fail("meute trop nombreuse");
    for (auto& p : c.loop) if (!finite(p.x) || !finite(p.y) || !finite(p.z)) return fail("boucle invalide");
    const double round = night::Loop(c.loop).length();
    if (c.loop.size() > 512 || round < 20 || round > 20000) return fail("boucle trop courte, trop longue ou trop détaillée");
    return true;
}

bool Library::load(const std::map<std::string, std::string>& tables, std::string& error) {
    std::map<std::string, Json> data;
    for (const char* name : files()) {
        auto it = tables.find(name);
        if (it == tables.end()) { error = std::string("Table absente : ") + name; return false; }
        if (!JsonReader::parse(it->second, data[name])) { error = std::string("JSON invalide : ") + name; return false; }
    }
    if (!reference.load(tables, error) || !story.load(tables, error) || !loot.load(data, error)) return false;

    std::map<std::string, const Json*> rows;
    if (!index(data["items"], "items", rows, error)) return false;
    items.clear();
    for (auto& r : rows) {
        const Json& j = *r.second;
        Item i;
        i.id = r.first;
        i.name = j["name"].str();
        i.category = j["category"].str();
        i.rarity = j["rarity"].str();
        i.min_level = int(j["min_level"].num(1));
        i.stack = int64_t(j["stack_limit"].num(1));
        i.tradable = j["tradable"].truthy();
        i.falls = i.tradable && j["risk_policy"].str() == data["falls"]["fall"]["risk_policy"].str();   // « protected » : acheté en argent réel
        if (i.stack < 1) { error = "items : pile invalide, " + i.id; return false; }
        items.emplace(i.id, i);
    }
    rows.clear();
    if (!index(data["npcs"], "npcs", rows, error)) return false;
    folk.clear();
    for (auto& r : rows) folk[r.first] = {r.first, (*r.second)["name"].str(), (*r.second)["zone_id"].str(), (*r.second)["role"].str()};
    rows.clear();
    if (!index(data["zones"], "zones", rows, error)) return false;
    zones.clear();
    for (auto& r : rows) zones[r.first] = {r.first, (*r.second)["name"].str(), (*r.second)["risk"].str()};
    rows.clear();
    if (!index(data["creatures"], "creatures", rows, error)) return false;
    creatures.clear();
    for (auto& r : rows) creatures[r.first] = {r.first, (*r.second)["name"].str(), (*r.second)["zone_id"].str(), (*r.second)["disposition"].str(), int((*r.second)["level"].num(1)), false};
    for (auto& r : data["creature_combat"]["records"].items) if (creatures.count(r["id"].str())) creatures[r["id"].str()].boss = r["boss"].truthy();
    rows.clear();
    if (!index(data["equipment"], "equipment", rows, error)) return false;
    slots.clear();
    wearer.clear();
    for (auto& r : rows) {
        slots[r.first] = (*r.second)["slot"].str();
        wearer[r.first] = (*r.second)["class_id"].str();
        // Chaque trempe est un objet à part entière, déduit de la pièce d'origine : personne ne l'écrit dans items.json.
        auto piece = items.find(r.first);
        const int most = piece == items.end() ? 0 : temper_most(data["equipment"], piece->second.rarity);
        for (int tier = 1; tier <= most; ++tier) {
            Item i = piece->second;
            i.id += "_t" + std::to_string(tier);
            i.name += ", " + std::to_string(tier) + (tier > 1 ? " trempes" : " trempe");
            slots[i.id] = slots[r.first];
            wearer[i.id] = wearer[r.first];
            if (!items.emplace(i.id, i).second) { error = "items : ce nom est réservé aux trempes, " + i.id; return false; }
        }
    }
    starters.clear();
    for (auto& r : data["classes"]["records"].items) {
        auto& kit = starters[r["id"].str()];
        kit["weapon"] = r["starter_weapon"].str();
        // Reference::character habille de ces deux pièces un personnage sans équipement.
        kit["chest"] = "travel_cloak";
        kit["feet"] = "woven_boots";
        for (auto& piece : kit) if (!slots.count(piece.second) || slots[piece.second] != piece.first || !items.count(piece.second)) { error = "Équipement de départ invalide : " + piece.second; return false; }
    }
    for (auto& kit : starters) for (auto& piece : kit.second) for (auto& i : items) if (untemper(i.first).first == piece.second) i.second.falls = false;   // trempée ou non, elle reste
    const Json& fall = data["falls"]["fall"];
    falls = {};
    for (auto& z : fall["zones"].fields) {
        falls.dangers.insert(z.first);
        if (z.second.kind == Json::Null) continue;
        const FallRules::Stake s = {int(z.second["from_level"].num()), z.second["keep_h"].num() * 3600, z.second["others"].truthy()};
        if (s.from_level < 1 || !positive(s.keep)) { error = "chute : danger mal réglé, " + z.first; return false; }
        falls.risks[z.first] = s;
    }
    for (auto& z : zones) if (!falls.dangers.count(z.second.risk)) { error = "chute : danger sans règle, " + z.second.risk; return false; }
    for (auto& r : fall["returns_when_lost"].items) falls.back.insert(r.str());
    falls.seal = fall["seal_item"].str();
    falls.open = int(fall["open_max"].num());
    falls.untie = fall["untie_s"].num();
    falls.calm = fall["calm_s"].num();
    falls.reach = fall["near_m"].num();
    falls.linger = fall["linger_s"].num();
    if (!items.count(falls.seal) || falls.open < 1 || !positive(falls.untie) || !positive(falls.calm) || !positive(falls.reach) || !positive(falls.linger)) { error = "chute : réglage absent ou invalide"; return false; }
    std::set<std::string> first_day;
    for (auto& kit : starters) for (auto& piece : kit.second) first_day.insert(piece.second);
    if (!crafts.load(data, items, first_day, error)) return false;
    voies.clear();
    innate.clear();
    for (auto& v : data["classes"]["voies"].items) {
        voies[v["quai_key"].str()] = v["id"].str();
        for (const char* key : {"x", "l"}) if (!v[key]["id"].str().empty()) innate.insert(v[key]["id"].str());
    }
    // Combat remplace un nombre absent par zéro : sans ce contrôle, le serveur démarrerait et personne ne pourrait entrer.
    const Rules& law = reference.rules;
    if (voies.empty() || !positive(law.hp) || !positive(law.power) || !positive(law.endurance_max) || !positive(law.dodge_duration) || !positive(law.dodge_distance) || !positive(law.potion_ratio) || law.level_max < 1 || law.tick_hz < 1) {
        error = "combat : réglage absent ou nul";
        return false;
    }
    for (auto& kit : starters) for (auto& voie : voies) for (int level : {1, law.level_max}) {
        Build build;
        build.class_id = kit.first;
        build.voie = voie.second;
        build.level = level;
        Stats out;
        std::string why;
        if (!reference.character(build, out, why)) { error = kit.first + ", " + voie.first + " : " + why; return false; }
        if (!positive(out.hp) || !positive(out.power) || !positive(out.speed) || out.abilities.empty()) { error = kit.first + ", " + voie.first + " : valeurs inutilisables"; return false; }
    }
    potion = data["combat"]["potion"]["item_id"].str();
    if (!items.count(potion)) { error = "combat : potion inconnue"; return false; }
    const Json& flasks = data["combat"]["potion"];
    belt = BeltRules();
    for (auto& f : reference.rules.belt) {
        if (!items.count(f.id) || f.effects.empty() || !belt.remedy.emplace(f.id, f.remedy).second) { error = "ceinture : fiole inconnue, vide ou en double, " + f.id; return false; }
    }
    if (!belt.remedy.count(potion) || belt.remedy[potion]) { error = "ceinture : la potion ordinaire n'y est pas"; return false; }
    for (auto& o : flasks["once"].fields) {
        const bool person = o.second["per"].str() == "person";
        const double hours = o.second["every_h"].num();
        if (!belt.remedy.count(o.first) || (person ? !positive(hours) : o.second["per"].str() != "run")) { error = "ceinture : fiole rare mal écrite, " + o.first; return false; }
        if (person) belt.every[o.first] = hours * 3600;
        else belt.dungeon.insert(o.first);
    }
    for (auto& w : flasks["wards"]["items"].fields) {
        const auto& known = data["combat"]["affinities"].items;
        const bool real = std::any_of(known.begin(), known.end(), [&](const Json& a) { return a.str() == w.second.str(); });
        if (!items.count(w.first) || !real || belt.remedy.count(w.first)) { error = "ceinture : garde inconnue, " + w.first; return false; }
        belt.wards[w.first] = w.second.str();
    }
    belt.ward_s = flasks["wards"]["minutes"].num() * 60;
    belt.ward_taken = flasks["wards"]["taken"].num();
    if (belt.wards.empty() || !positive(belt.ward_s) || !positive(belt.ward_taken) || belt.ward_taken > 1 || reference.rules.remedies < 0) { error = "ceinture : réglage absent ou invalide"; return false; }
    starting_gold = int64_t(data["economy"]["starting_gold"].num());
    const Json& ranks = data["combat"]["ranks"];
    respec_gold = int64_t(ranks["respec"]["gold_per_level"].num());
    rank_gold.clear();
    for (auto& g : ranks["gold_cost"].items) rank_gold.push_back(int64_t(g.num()));
    if (int(rank_gold.size()) < reference.rules.rank_max) { error = "combat : prix des rangs incomplet"; return false; }

    // Un nombre absent vaudrait zéro sans rien dire : chaque réglage est exigé.
    const Json& r = data["realm"];
    bool sound = r["schema_version"].num() == 1;
    std::string missing;
    auto need = [&](const Json& at, const char* key) {
        const Json* v = at.find(key);
        if (!v || v->kind != Json::Number || !finite(v->number) || v->number < 0) { sound = false; missing += std::string(" ") + key; return 0.0; }
        return v->number;
    };
    rules = RealmRules();
    for (auto& k : r["interact"]["kinds"].items) {
        Kind kind;
        kind.radius = need(k, "radius_m");
        kind.priority = int(need(k, "priority"));
        kind.prompt = k["prompt"].str();
        rules.kinds[k["id"].str()] = kind;
    }
    rules.height = need(r["interact"], "height_m");
    rules.slack = need(r["interact"], "slack_m");
    rules.reach_height = need(r["reach"], "height_m");
    const Json* angle = r["door"].find("angle_deg");  // seul réglage qui peut être négatif : le sens d'ouverture
    if (!angle || angle->kind != Json::Number || !(std::fabs(angle->number) <= 180)) { sound = false; missing += " angle_deg"; }
    else rules.door_angle = angle->number;
    rules.door_swing = need(r["door"], "swing_s");
    rules.door_hinge = need(r["door"], "hinge_m");
    rules.chest_open = need(r["chest"], "open_s");
    rules.chest_stacks = int64_t(need(r["chest"], "stacks"));
    rules.talk = need(r["npc"], "talk_s");
    rules.npc_turn = need(r["npc"], "turn_deg_per_s");
    const Json& move = r["move"];
    for (auto& s : move["sprint"].fields) rules.sprint[s.first] = need(move["sprint"], s.first.c_str());
    need(move["sprint"], "default");
    rules.sprint_combat = need(move, "sprint_in_combat");
    rules.combat = need(move, "combat_s");
    rules.jump = need(move, "jump_mps");
    rules.return_mult = need(move, "return_mult");
    rules.return_timeout = need(move, "return_timeout_s");
    rules.flasks = int(need(r["belt"], "flasks_per_fight"));
    rules.buffer = need(r["input"], "buffer_s");
    rules.turn = need(r["input"], "turn_s");
    rules.spare = need(r["input"], "spare_s");
    rules.rest_after = need(r["rest"], "after_s");
    rules.rest_ratio = need(r["rest"], "hp_ratio_per_s");
    rules.rise_wait = need(r["rise"], "wait_s");
    rules.rise_auto = need(r["rise"], "auto_s");
    rules.rise_ratio = need(r["rise"], "hp_ratio");
    rules.corpse = need(r["remains"], "corpse_s");
    rules.remains_hold = need(r["remains"], "hold_s");
    rules.share = need(r["remains"], "share_m");
    rules.respawn = need(r["camp"], "respawn_s");
    rules.wake = need(r["camp"], "wake_m");
    rules.sleep = need(r["camp"], "sleep_m");
    rules.scan = need(r["camp"], "scan_s");
    rules.stuck = need(r["camp"], "stuck_s");
    rules.requests_per_s = need(r["requests"], "per_s");
    rules.requests_burst = need(r["requests"], "burst");
    rules.args_max = int(need(r["requests"], "args_max"));
    rules.arg_bytes_max = int(need(r["requests"], "arg_bytes_max"));
    const Json &wild = data["economy"]["wild"], &near_by = data["economy"]["neighbour"];
    hunt.purse = need(wild, "purse_base_gold");
    hunt.per_level = need(wild, "purse_per_level_gold");
    hunt.after = need(wild, "after_purse_mult");
    hunt.days = need(wild, "purse_days_per_week");
    hunt.kills = int64_t(need(wild, "materials_full_kills"));
    hunt.tired = need(wild, "after_kills_mult");
    hunt.known_days = need(near_by, "days");
    hunt.known_below = int(need(near_by, "below_level"));
    hunt.stranger = need(near_by, "stranger_mult");
    if (!sound) { error = "realm ou economy : réglage absent ou invalide :" + missing; return false; }
    for (const char* kind : {"loot", "remains", "bundle", "door", "chest", "npc", "clue", "area", "bench"}) if (!rules.kinds.count(kind)) { error = std::string("realm : genre absent, ") + kind; return false; }
    if (rules.kinds.at("bundle").radius != falls.reach) { error = "chute : realm.json et falls.json ne donnent pas la même portée au baluchon"; return false; }
    if (rules.sleep <= rules.wake || rules.scan <= 0 || rules.requests_per_s <= 0 || rules.requests_burst < 1 || rules.args_max < 3 || rules.arg_bytes_max < 16 || rules.chest_stacks < 1 || rules.flasks < 1 || rules.stuck <= 0 || rules.buffer > 1 || rules.turn > 1 || rules.rise_ratio <= 0 || rules.rise_ratio > 1) { error = "realm : réglage incohérent"; return false; }

    if (!growth.load(data["experience"], reference.rules.level_max, error)) return false;
    if (!nights.read(data["night"], error)) return false;
    // Chaque zone dangereuse dit si la nuit y entre, et aucune zone sûre ne peut la laisser entrer.
    for (auto& z : zones) {
        const bool risky = z.second.risk == "frontier_pve" || z.second.risk == "opt_in_pvp";
        const bool listed = nights.wild(z.first) || std::count(nights.sheltered.begin(), nights.sheltered.end(), z.first);
        if (risky != listed) { error = "night : " + z.first + (risky ? ", zone dangereuse oubliée" : ", zone sûre où la nuit n'entre pas"); return false; }
    }
    for (auto& z : nights.zones) {
        if (!zones.count(z.id)) { error = "night : zone inconnue, " + z.id; return false; }
        Camp pack;
        pack.key = z.id;
        pack.zone = z.id;
        pack.loop = {{0, 0, 0}, {20, 0, 0}, {0, 20, 0}};
        if (!z.pack.empty() && !valid(pack, error)) { error = "night : " + error; return false; }
    }

    places.clear();
    for (auto& p : data["places"]["records"].items) {
        Place out;
        out.id = p["id"].str();
        out.name = p["name"].str();
        const Json& spawn = p["spawn"];
        if (!sound_place(spawn, {"z", "yaw_deg"}, {}) || !finite(spawn["x"].num()) || !finite(spawn["y"].num()) || !finite(spawn["z"].num())) { error = "places : arrivée invalide, " + out.id; return false; }
        for (const char* list : {"fixtures", "camps"}) if (const Json* v = p.find(list); v && v->kind != Json::Array) { error = std::string("places : ") + list + " n'est pas une liste, " + out.id; return false; }
        for (auto& j : p["fixtures"].items) if (!sound_place(j, {"z", "yaw_deg", "radius_m", "gold"}, {"steps", "items"})) { error = "places : objet mal écrit, " + j["key"].str(); return false; }
        for (auto& j : p["camps"].items) if (!sound_place(j, {"z", "radius_m", "respawn_s", "count", "level"}, {})) { error = "places : camp mal écrit, " + j["key"].str(); return false; }
        out.x = spawn["x"].num(); out.y = spawn["y"].num(); out.z = spawn["z"].num(); out.yaw = spawn["yaw_deg"].num();
        std::map<std::string, bool> seen;
        for (auto& j : p["fixtures"].items) out.fixtures.push_back(read_fixture(j));
        for (auto& j : p["camps"].items) out.camps.push_back(read_camp(j));
        for (auto& f : out.fixtures) if (!valid(f, error)) return false; else if (seen[f.key]) { error = "places : clé en double, " + f.key; return false; } else seen[f.key] = true;
        for (auto& c : out.camps) if (!valid(c, error)) return false; else if (seen[c.key]) { error = "places : clé en double, " + c.key; return false; } else seen[c.key] = true;
        if (out.id.empty() || place(out.id)) { error = "places : identifiant vide ou en double"; return false; }
        places.push_back(out);
    }
    // Une récompense de quête inconnue ferait perdre une étape au moment de la rendre.
    for (auto& q : story.quests()) {
        std::vector<std::string> given = q.reward_items;
        for (auto& v : q.reward_variants) given.insert(given.end(), v.items.begin(), v.items.end());
        for (auto& i : given) if (!items.count(i)) { error = q.id + " : récompense inconnue, " + i; return false; }
        if (q.reward_gold < 0 || q.reward_gold > Ledger::kMaxAmount) { error = q.id + " : or invalide"; return false; }
        // Un nom mal écrit fermerait la suite de l'histoire sans aucun message.
        auto lost = [&](const std::string& where, const std::string& what) { error = where + " : référence inconnue, " + what; return false; };
        if (!folk.count(q.npc)) return lost(q.id, q.npc);
        if (!zones.count(q.zone)) return lost(q.id, q.zone);
        for (auto& before : q.needs) if (!story.quest(before)) return lost(q.id, before);
        for (auto& s : q.steps) {
            const std::string at = q.id + "." + s.id;
            if (!zones.count(s.zone)) return lost(at, s.zone);
            if (!s.npc.empty() && !folk.count(s.npc)) return lost(at, s.npc);
            if (!s.foe.empty() && !creatures.count(s.foe)) return lost(at, s.foe);
        }
    }
    std::vector<std::string> ids = crafts.names();
    for (auto& row : items) ids.push_back(row.first);
    for (auto& row : folk) ids.push_back(row.first);
    for (auto& row : zones) ids.push_back(row.first);
    for (auto& row : creatures) ids.push_back(row.first);
    for (auto& row : slots) ids.push_back(row.second);
    for (auto& row : starters) ids.push_back(row.first);
    for (auto& p : places) ids.push_back(p.id);
    for (auto& q : story.quests()) {
        ids.push_back(q.id);
        for (auto& s : q.steps) {
            ids.push_back(s.id);
            for (auto& o : s.options) ids.push_back(o.id);
        }
    }
    for (auto& id : ids) if (!plain(id)) { error = "Identifiant « " + id + " » : minuscules, chiffres et « _ » seulement"; return false; }
    return true;
}

}  // namespace aelyra
