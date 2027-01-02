// Lecture des données et construction des personnages et des créatures.
#include <algorithm>
#include <cmath>
#include <set>

#include "combat.h"
#include "temper.h"

namespace aelyra {
namespace {

constexpr double kPi = 3.14159265358979323846;
double half_cos(double degrees) { return std::cos(degrees / 2 * kPi / 180); }

template <class T>
bool pick(const std::string& key, const std::vector<std::pair<const char*, T>>& table, T& out) {
    for (auto& row : table) if (key == row.first) { out = row.second; return true; }
    return false;
}

const std::vector<std::pair<const char*, Shape>> kShapes = {
    {"target", Shape::Target}, {"self", Shape::Self}, {"ally", Shape::Ally}, {"everyone", Shape::Everyone}, {"cone", Shape::Cone},
    {"line", Shape::Line}, {"circle", Shape::Circle}, {"around", Shape::Around}, {"allies_around", Shape::AlliesAround}, {"circle_each", Shape::CircleEach},
    {"share", Shape::Share}, {"brunt", Shape::Brunt}, {"farthest", Shape::Farthest}};
const std::vector<std::pair<const char*, Fx>> kFx = {
    {"status", Fx::Status}, {"shield", Fx::Shield}, {"heal", Fx::Heal}, {"heal_max_hp", Fx::HealMaxHp}, {"group_heal", Fx::GroupHeal},
    {"drain", Fx::Drain}, {"revive", Fx::Revive}, {"dash", Fx::Dash}, {"leap", Fx::Leap}, {"interrupt", Fx::Interrupt},
    {"knockback", Fx::Knockback}, {"zone", Fx::Zone}, {"summon", Fx::Summon}, {"detonate", Fx::Detonate}, {"wound", Fx::Wound}};
const std::vector<std::pair<const char*, St>> kStatuses = {
    {"slow", St::Slow}, {"root", St::Root}, {"stun", St::Stun}, {"bleed", St::Bleed}, {"rot", St::Rot}, {"burn", St::Burn},
    {"weaken", St::Weaken}, {"vulnerable", St::Vulnerable}, {"fracture", St::Fracture}, {"guard", St::Guard},
    {"invulnerable", St::Invulnerable}, {"airborne", St::Airborne}, {"haste", St::Haste}, {"speed", St::Speed}, {"regen", St::Regen},
    {"taunt", St::Taunt}, {"lifesteal", St::Lifesteal}, {"empower", St::Empower}};
const std::vector<std::pair<const char*, On>> kOn = {
    {"hit", On::Hit}, {"self", On::Self}, {"ally", On::Ally}, {"target", On::Target}, {"follow", On::Follow}};

const std::vector<std::pair<const char*, Sip>> kSips = {
    {"heal", Sip::Heal}, {"regen", Sip::Regen}, {"share", Sip::Share}, {"shield", Sip::Shield}, {"status", Sip::Status},
    {"cleanse", Sip::Cleanse}, {"revive", Sip::Revive}};

Json* effect_named(Json& effects, const std::string& key) {
    for (auto& e : effects.items) {
        const std::string& type = e["type"].str();
        if (type == key || (type == "status" && e["status"].str() == key)) return &e;
    }
    return nullptr;
}

bool apply_mods(Json& ability, const Json& mods, std::string& error) {
    for (auto& mod : mods.items) {
        const std::string path = mod["path"].str(), op = mod["op"].str();
        const Json& value = mod["value"];
        std::vector<std::string> parts(1);
        for (char ch : path) { if (ch == '.') parts.emplace_back(); else parts.back() += ch; }
        if (op == "append") {
            Json* effects = path == "effects" ? ability.find("effects") : nullptr;
            if (!effects) { error = "append ne vise que effects"; return false; }
            effects->items.push_back(value);
            continue;
        }
        Json* holder = &ability;
        if (parts[0] == "effects") {
            Json* effects = parts.size() == 3 ? ability.find("effects") : nullptr;
            holder = effects ? effect_named(*effects, parts[1]) : nullptr;
        } else if (parts.size() == 2) {
            holder = ability.find(parts[0]);
        }
        if (!holder) { error = "Chemin invalide : " + path; return false; }
        const std::string& field = parts.back();
        if (op == "set") { holder->set(field, value); continue; }
        Json* slot = holder->find(field);
        if (!slot || slot->kind != Json::Number) { error = "Champ absent : " + path; return false; }
        if (op == "mul") slot->number *= value.num();
        else if (op == "add") slot->number += value.num();
        else { error = "Opération inconnue : " + op; return false; }
    }
    return true;
}

// Le rang augmente les dégâts et les soins ; une technique qui n'en a pas revient plus vite.
void scale(Json& ability, double factor) {
    bool grows = false;
    auto raise = [&](Json* v) { if (v) { grows = grows || v->number > 0; v->number *= factor; } };
    raise(ability.find("power_pct"));
    if (Json* effects = ability.find("effects")) for (auto& e : effects->items) {
        for (const char* f : {"pct", "damage_pct", "heal_pct"}) raise(e.find(f));
        const std::string& status = e["status"].str();
        if (e["type"].str() == "status" && (status == "bleed" || status == "rot" || status == "burn" || status == "regen")) raise(e.find("value"));
    }
    if (Json* c = ability.find("cooldown_s")) if (!grows) c->number /= factor;
}

bool parse_ability(const Json& j, Ability& a, std::string& error, bool with_combo = true) {
    a.id = j["id"].str();
    a.name = j["name"].str();
    a.affinity = j["affinity"].str();
    a.range = j["range_m"].num();
    a.cast = j["cast_s"].num();
    a.cost = j["resource_cost"].num();
    a.cooldown = j["cooldown_s"].num();
    a.power = j["power_pct"].num();
    a.recover = j["recover_s"].num();
    a.poise = j["poise"].num();
    a.gauge_gain = int(j["gauge_gain"].num());
    a.gauge_cost = int(j["gauge_cost"].num());
    a.gauge_refund = int(j["gauge_refund"].num());
    a.priority = int(j["priority"].num());
    a.needs_guard = j["requires"].str() == "recent_guard";
    a.needs_echo = j["requires"].str() == "echo";
    a.interruptible = j["interruptible"].truthy();
    a.ground = j["ground"].truthy();
    const Json& shape = j["shape"];
    if (!pick(shape["type"].str(), kShapes, a.shape)) { error = a.id + " : forme inconnue"; return false; }
    a.cos_half = half_cos(shape["angle_deg"].num());
    a.width = shape["width_m"].num();
    a.radius = shape["radius_m"].num();
    a.hold = shape["hold"].num(1);
    a.ward = j["ward"].num();
    a.team_min = int(j["team_min"].num());
    const Json& salute = j["salute"];
    a.salute_window = salute["window_s"].num(-1);
    a.salute_hold = salute["hold_s"].num();
    a.salute_beside = salute["beside_m"].num(-1);
    for (auto& e : j["effects"].items) {
        Effect fx;
        if (!pick(e["type"].str(), kFx, fx.type)) { error = a.id + " : effet inconnu"; return false; }
        if (e.find("status") && !pick(e["status"].str(), kStatuses, fx.status)) { error = a.id + " : état inconnu"; return false; }
        const Json* on = e.find("on") ? e.find("on") : e.find("at");
        if (on && !pick(on->str(), kOn, fx.on)) { error = a.id + " : cible d'effet inconnue"; return false; }
        fx.value = fx.type == Fx::Wound ? e["close_at"].num() : e["value"].num();
        fx.duration = e["duration_s"].num();
        fx.pct = e["pct"].num();
        fx.ratio = e.find("hp_ratio") ? e["hp_ratio"].num() : e["ratio"].num();
        fx.radius = e["radius_m"].num();
        fx.distance = e["distance_m"].num();
        fx.tick = e["tick_s"].num();
        fx.lands = e["lands"].truthy();
        fx.damage_pct = e["damage_pct"].num();
        fx.heal_pct = e["heal_pct"].num();
        fx.status_value = e["status_value"].num();
        fx.status_duration = e["status_duration_s"].num();
        fx.corpse_range = e["corpse_range_m"].num();
        fx.corpse_bonus = e["corpse_bonus"].num();
        fx.max = int(e["max"].num());
        fx.creature = e["creature_id"].str();
        if (fx.type == Fx::Zone && fx.tick <= 0) { error = a.id + " : zone sans cadence"; return false; }
        a.effects.push_back(fx);
    }
    const Json& combo = j["combo"];
    if (with_combo && combo.kind == Json::Object) {
        for (auto& id : combo["after"].items) a.combo_after.push_back(id.str());
        a.combo_window = combo["window_s"].num();
        Json chained = j;
        if (!apply_mods(chained, combo["mods"], error)) return false;
        auto ready = std::make_shared<Ability>();
        if (!parse_ability(chained, *ready, error, false)) return false;
        a.combo = ready;
    }
    return true;
}

}  // namespace

bool read_room(const Json& j, RoomRule& out, std::string& error) {
    out = RoomRule();
    if (j.kind != Json::Object) return true;
    const std::string& type = j["type"].str();
    if (type == "hush") {
        out.type = RoomRule::Hush;
        out.loud = j["loud_s"].num(); out.quiet = j["quiet_s"].num(); out.grace = j["grace_s"].num(); out.steps = j["steps_m"].num();
        out.calls = j["calls"]["creature_id"].str(); out.calls_max = int(j["calls"]["max"].num());
        const Json& at = j["calls"]["at"];
        if (at.items.size() != 2 || out.loud <= 0 || out.quiet <= out.grace) { error = "Salle : silence mal défini"; return false; }
        out.x = at.items[0].num(); out.y = at.items[1].num();
    } else if (type == "lamp") {
        out.type = RoomRule::Lamp;
        out.reach = j["reach_m"].num(); out.calm = j["calm_m"].num(); out.wake = j["wake_s"].num(); out.soften = j["soften"].num(); out.burn = j["burn_s"].num();
        const Json& at = j["at"];
        if (at.items.size() != 2 || out.reach <= 0 || out.burn <= 0) { error = "Salle : lampe mal définie"; return false; }
        out.x = at.items[0].num(); out.y = at.items[1].num();
    } else if (type == "sweep") {
        out.type = RoomRule::Sweep;
        out.first = j["first_s"].num(); out.period = j["period_s"].num(); out.warn = j["warn_s"].num(); out.width = j["width_m"].num();
        out.player_hp = j["player_hp"].num(); out.creature_hp = j["creature_hp"].num(); out.boss_poise = j["boss_poise"].num();
        for (auto& a : j["angles_deg"].items) out.angles.push_back(a.num());
        if (out.angles.empty() || out.warn <= 0 || out.period <= out.warn) { error = "Salle : chaîne mal définie"; return false; }
    } else if (type == "haven" || type == "gather" || type == "posts" || type == "call" || type == "replay") {
        out.first = j["first_s"].num(); out.period = j["period_s"].num(); out.warn = j["warn_s"].num(); out.player_hp = j["player_hp"].num();
        if (out.warn <= 0 || out.period <= out.warn) { error = "Salle : rendez-vous mal défini"; return false; }
        for (auto& at : j["spots"].items) if (at.items.size() == 2) out.spots.emplace_back(at.items[0].num(), at.items[1].num());
        out.radius = j["radius_m"].num(); out.boss_poise = j["boss_poise"].num();
        out.holds = int(j["holds"].num()); out.open = int(j["open"].num());
        for (auto& m : j["modes"].items) out.near.push_back(m.str() == "near");
        out.self = j["who"].str() == "self"; out.sleep = j["sleep"].truthy(); out.heal = j["heal_hp"].num(); out.ago = j["ago_s"].num();
        out.type = type == "haven" ? RoomRule::Haven : type == "gather" ? RoomRule::Gather : type == "posts" ? RoomRule::Posts : type == "call" ? RoomRule::Call : RoomRule::Replay;
        if (((type == "haven" || type == "posts") && (out.spots.empty() || out.spots.size() != j["spots"].items.size())) || (type == "haven" && (out.open < 1 || out.holds < 1)) ||
            (type == "gather" && out.near.empty()) || (type != "call" && out.radius <= 0)) { error = "Salle : " + type + " mal défini"; return false; }
    } else if (type == "tide") {
        out.type = RoomRule::Tide;
        out.slack = j["slack_s"].num(); out.flow = j["flow_s"].num(); out.speed = j["speed_mps"].num(); out.brace = j["brace"].num();
        out.edge = j["edge_m"].num(); out.edge_hp = j["edge_hp"].num();
        for (auto& a : j["angles_deg"].items) out.angles.push_back(a.num());
        if (out.angles.empty() || out.slack <= 0 || out.flow <= 0) { error = "Salle : courant mal défini"; return false; }
    } else if (type == "shrink") {
        out.type = RoomRule::Shrink;
        for (auto& f : j["feeders"].items) out.feeders.push_back(f.str());
        out.to = j["to_m"].num(); out.rate = j["rate_mps"].num(); out.wake = j["wake_s"].num(); out.pinch = j["pinch_hp"].num();
        if (out.feeders.empty() || out.to <= 0 || out.rate <= 0) { error = "Salle : murs mal définis"; return false; }
    } else if (type == "tremor") {
        out.type = RoomRule::Tremor;
        out.calm_for = j["calm_s"].num(); out.breath = j["breath_s"].num(); out.blows = int(j["blows"].num()); out.player_hp = j["player_hp"].num();
        if (out.calm_for <= 0 || out.breath <= 0 || out.blows < 1) { error = "Salle : respiration mal définie"; return false; }
    } else if (type == "chase") {
        out.type = RoomRule::Chase;
        const Json& at = j["at"];
        out.speed = j["speed_mps"].num(); out.radius = j["radius_m"].num(); out.player_hp = j["player_hp"].num(); out.creature_hp = j["creature_hp"].num();
        if (at.items.size() != 2 || out.speed <= 0 || out.radius <= 0) { error = "Salle : coulée mal définie"; return false; }
        out.x = at.items[0].num(); out.y = at.items[1].num();
    } else if (type == "refrain") {
        out.type = RoomRule::Refrain;
        out.times = int(j["times"].num()); out.rest = j["rest_s"].num(); out.ratio = j["ratio"].num(); out.most_hp = j["most_hp"].num();
        if (out.times < 2 || out.rest <= 0) { error = "Salle : refrain mal défini"; return false; }
    } else {
        error = "Salle : règle inconnue";
        return false;
    }
    return true;
}

const Ability* Stats::ability(const std::string& id) const {
    for (auto& a : abilities) if (a.id == id) return &a;
    return nullptr;
}

const Json* Reference::row(const std::string& table, const std::string& id) const {
    auto t = index_.find(table);
    if (t == index_.end()) return nullptr;
    auto r = t->second.find(id);
    return r == t->second.end() ? nullptr : r->second;
}

bool Reference::load(const std::map<std::string, std::string>& tables, std::string& error) {
    data_.clear();
    index_.clear();
    accords.clear();
    for (const char* name : {"items", "abilities", "creatures", "classes", "equipment", "creature_combat", "combat"}) {
        auto source = tables.find(name);
        if (source == tables.end()) { error = std::string("Table absente : ") + name; return false; }
        if (!JsonReader::parse(source->second, data_[name])) { error = std::string("JSON invalide : ") + name; return false; }
    }
    for (auto& table : data_) {
        auto& rows = index_[table.first];
        for (auto& r : table.second["records"].items)
            if (!rows.emplace(r["id"].str(), &r).second) { error = table.first + " : identifiant en double"; return false; }
    }
    for (auto& v : data_["classes"]["voies"].items) index_["voies"][v["id"].str()] = &v;

    const Json& c = data_["combat"];
    Rules& r = rules;
    r.tick_hz = int(c["tick_hz"].num(20));
    if (r.tick_hz < 1) { error = "Cadence invalide"; return false; }
    const Json &base = c["base"], &end = c["endurance"], &dodge = c["dodge"], &guard = c["guard"], &stagger = c["stagger"];
    const Json &control = c["control"], &threat = c["threat"], &caps = c["caps"], &ranks = c["ranks"];
    r.hp = base["hp"].num(); r.power = base["power"].num(); r.growth = base["level_growth"].num();
    r.own_power = base["own_share_power"].num(); r.own_hp = base["own_share_hp"].num(); r.level_max = int(base["level_max"].num());
    r.endurance_max = end["max"].num(); r.endurance_regen = end["regen_per_s"].num(); r.endurance_delay = end["regen_delay_s"].num();
    r.dodge_cost = dodge["cost"].num(); r.dodge_cooldown = dodge["cooldown_s"].num(); r.dodge_distance = dodge["distance_m"].num();
    r.dodge_duration = dodge["duration_s"].num(); r.dodge_invulnerable = dodge["invulnerable_s"].num();
    const Json& salute = c["salute"];
    r.salute_range = salute["range_m"].num(); r.salute_busy = salute["busy_s"].num(); r.salute_cooldown = salute["cooldown_s"].num();
    r.guard_cos = half_cos(guard["front_angle_deg"].num()); r.guard_perfect = guard["perfect_window_s"].num();
    r.guard_poise = guard["perfect_poise"].num(); r.guard_recent = guard["recent_guard_s"].num();
    r.crit_chance = c["crit"]["chance"].num(); r.crit_mult = c["crit"]["mult"].num(); r.variance = c["variance"].num();
    r.cast_move = c["cast_move_mult"].num(); r.interrupt_lock = c["interrupt_lock_s"].num();
    r.stagger_duration = stagger["duration_s"].num(); r.stagger_damage = stagger["damage_taken"].num();
    r.stagger_regen = stagger["poise_regen_per_s"].num(); r.stagger_delay = stagger["poise_regen_delay_s"].num();
    r.diminish_window = control["diminish_window_s"].num(); r.boss_poise = control["boss_poise_from_control"].num();
    r.diminish.clear();
    for (auto& s : control["diminish_steps"].items) r.diminish.push_back(s.num());
    if (r.diminish.empty()) { error = "Paliers de contrôle absents"; return false; }
    r.threat_damage = threat["damage"].num(); r.threat_heal = threat["heal"].num(); r.threat_protection = threat["protection_mult"].num();
    r.potion_ratio = c["potion"]["heal_ratio"].num(); r.potion_cooldown = c["potion"]["cooldown_s"].num();
    r.potion_item = c["potion"]["item_id"].str(); r.remedies = int(c["potion"]["remedies_per_encounter"].num(1));
    r.belt.clear();
    for (auto& row : c["potion"]["belt"].items) {
        Flask f;
        f.id = row["id"].str(); f.remedy = row["slot"].str() == "remedy";
        for (auto& e : row["effects"].items) {
            Gulp g;
            if (!pick(e["type"].str(), kSips, g.type)) { error = f.id + " : effet inconnu"; return false; }
            g.ratio = e["ratio"].num(); g.alone = e["alone"].num(); g.radius = e["radius_m"].num(); g.range = e["range_m"].num();
            g.value = e["value"].num(); g.duration = e["duration_s"].num();
            if (g.type == Sip::Status && !pick(e["status"].str(), kStatuses, g.status)) { error = f.id + " : état inconnu"; return false; }
            if (g.type == Sip::Cleanse) {
                g.cures = {St::Slow, St::Root, St::Bleed, St::Rot, St::Burn, St::Weaken, St::Vulnerable, St::Fracture};
                if (!e["statuses"].items.empty()) {
                    g.cures.clear();
                    for (auto& s : e["statuses"].items) {
                        St k = St::None;
                        if (!pick(s.str(), kStatuses, k)) { error = f.id + " : état inconnu"; return false; }
                        g.cures.push_back(k);
                    }
                }
            }
            if (g.type == Sip::Regen && g.duration <= 0) { error = f.id + " : durée absente"; return false; }
            f.effects.push_back(g);
        }
        r.belt.push_back(f);
    }
    if (r.belt.empty()) { error = "Ceinture absente"; return false; }
    r.versus_damage = c["versus"]["damage"].num(1); r.versus_control = c["versus"]["control"].num(1);
    const Json& wear = c["versus"]["recovery"];
    r.duel_forget = wear["forget_s"].num(10); r.duel_recovery_after = wear["after_s"].num(0);
    r.duel_recovery_loss = wear["loss_per_s"].num(0); r.duel_recovery_min = wear["min"].num(1);
    r.cap_reduction = caps["damage_reduction"].num(); r.cap_vulnerable = caps["vulnerable"].num(); r.cap_weaken = caps["weaken"].num();
    r.cap_haste = caps["haste"].num(); r.cap_slow = caps["slow"].num();
    r.rank_max = int(ranks["max"].num()); r.points_per_level = int(ranks["points_per_level"].num());
    r.power_per_rank = ranks["power_per_rank"].num();
    if (ranks["mutation_ranks"].items.empty()) { error = "Rang de mutation absent"; return false; }
    r.mutation_rank = int(ranks["mutation_ranks"].items[0].num());
    r.point_cost.clear();
    for (auto& p : ranks["point_cost"].items) r.point_cost.push_back(int(p.num()));
    if (int(r.point_cost.size()) < r.rank_max) { error = "Coût des rangs incomplet"; return false; }
    for (auto& a : c["accords"].items) {
        Accord out;
        out.id = a["id"].str(); out.affinity = a["affinity"].str(); out.effect = a["effect"].str();
        out.value = a["value"].num(); out.cooldown = a["cooldown_s"].num();
        if (!pick(a["status"].str(), kStatuses, out.status)) { error = out.id + " : état inconnu"; return false; }
        accords.push_back(out);
    }
    return true;
}

bool Reference::character(const Build& b, Stats& out, std::string& error) const {
    auto fail = [&](const std::string& why) { error = why; return false; };
    const Json* cls = row("classes", b.class_id);
    if (!cls) return fail("Classe inconnue");
    const Json* voie = b.voie.empty() ? nullptr : row("voies", b.voie);
    if (!b.voie.empty() && !voie) return fail("Voie inconnue");
    if (b.level < 1 || b.level > rules.level_max) return fail("Niveau invalide");

    auto gear = b.gear;
    if (gear.empty()) gear = {{"weapon", (*cls)["starter_weapon"].str()}, {"chest", "travel_cloak"}, {"feet", "woven_boots"}};
    if (!gear.count("weapon")) return fail("Une arme de classe est nécessaire");
    const Json& eq = data_.at("equipment");
    std::map<std::string, const Json*> extra;
    double weapon = 0, armor = 0;
    // Même ordre d'addition que la référence : l'ordre alphabétique des emplacements n'y change qu'un arrondi.
    for (auto& g : gear) {
        const auto [base, tier] = untemper(g.second);
        const Json* e = row("equipment", base);
        const Json* item = row("items", base);
        if (!e || !item || (*e)["slot"].str() != g.first || tier > temper_most(eq, (*item)["rarity"].str())) return fail("Emplacement invalide : " + g.second);
        const std::string& owner = (*e)["class_id"].str();
        if (!owner.empty() && owner != b.class_id) return fail("Cette pièce appartient à une autre classe");
        if ((*item)["min_level"].num() > b.level) return fail("Niveau insuffisant pour " + (*item)["name"].str());
        double value = curve((*e)["item_level"].num()) * eq["rarity_mult"][(*item)["rarity"].str()].num() * eq["slot_weight"][g.first].num() * temper_gain(eq, tier);
        (g.first == "weapon" ? weapon : armor) += value;
        const Json& legend = (*e)["legendary_effect"];
        if (legend.kind == Json::Object) extra[legend["ability_id"].str()] = &legend["mods"];
    }

    std::set<std::string> known;
    for (auto& id : (*cls)["abilities"].items) known.insert(id.str());
    int spent = 0;
    for (auto& r : b.ranks) {
        if (!known.count(r.first)) return fail("Technique d'une autre classe");
        if (r.second < 1 || r.second > rules.rank_max) return fail("Rang invalide");
        for (int i = 0; i < r.second; ++i) spent += rules.point_cost[size_t(i)];
    }
    for (auto& m : b.mutations) if (!known.count(m.first)) return fail("Technique d'une autre classe");
    if (spent > rules.points_per_level * (b.level - 1)) return fail("Points de technique insuffisants");

    out = Stats();
    for (auto& ref_id : (*cls)["abilities"].items) {
        const std::string& id = ref_id.str();
        const Json* source = row("abilities", id);
        if (!source) return fail("Technique absente : " + id);
        auto rank_row = b.ranks.find(id);
        auto mutation = b.mutations.find(id);
        if ((*source)["min_level"].num() > b.level) {
            if (rank_row != b.ranks.end() || mutation != b.mutations.end()) return fail("Technique pas encore apprise");
            continue;
        }
        int rank = rank_row == b.ranks.end() ? 1 : rank_row->second;
        Json j = *source;
        scale(j, 1 + rules.power_per_rank * (rank - 1));
        if (mutation != b.mutations.end()) {
            if (rank < rules.mutation_rank) return fail("La mutation demande un rang plus élevé");
            const Json* mods = nullptr;
            for (auto& m : (*source)["mutations"].items) if (m["id"].str() == mutation->second) mods = &m["mods"];
            if (!mods) return fail("Mutation inconnue");
            if (!apply_mods(j, *mods, error)) return false;
        }
        auto legend = extra.find(id);
        if (legend != extra.end() && !apply_mods(j, *legend->second, error)) return false;
        Ability a;
        if (!parse_ability(j, a, error)) return false;
        out.abilities.push_back(std::move(a));
    }
    double own = curve(b.level);
    out.speed = (*cls)["speed_mps"].num();
    if (voie) {
        out.speed *= (*voie)["speed_mult"].num();
        for (const char* key : {"x", "l"}) {
            Ability a;
            if (!parse_ability((*voie)[key], a, error)) return false;
            out.abilities.push_back(std::move(a));
        }
    }
    out.key = b.class_id;
    const Json& duel = data_.at("combat")["versus"]["classes"][b.class_id];
    out.versus_dealt = duel["dealt"].num(1);
    out.versus_taken = duel["taken"].num(1);
    out.name = (*cls)["name"].str();
    out.level = b.level;
    out.hp = rules.hp * (*cls)["hp_mult"].num() * (rules.own_hp * own + (1 - rules.own_hp) * armor);
    out.power = rules.power * (*cls)["power_mult"].num() * (rules.own_power * own + (1 - rules.own_power) * weapon);
    out.armor = (*cls)["armor"].num();
    out.gauge_max = int((*cls)["gauge"]["max"].num());
    const Json& roles = (*cls)["roles"];
    out.protection = !roles.items.empty() && roles.items[0].str() == "protection";
    out.sturdy = false;
    for (auto& role : roles.items) out.sturdy |= role.str() == "protection";
    return true;
}

bool Reference::creature(const std::string& id, const std::string& variant, int level, double hp_mult, double power_mult, Stats& out, std::string& error,
                         const std::string& age) const {
    const Json *look = row("creatures", id), *fight = row("creature_combat", id);
    if (!look || !fight) { error = "Créature sans fiche de combat"; return false; }
    const Json* v = nullptr;
    for (auto& r : (*fight)["variants"].items) if (r["id"].str() == variant) v = &r;
    if (!v && variant != "base") { error = "Variante inconnue"; return false; }
    const Json& ages = data_.at("creature_combat")["ages"];
    const Json* old = nullptr;
    for (auto& r : ages["records"].items) if (r["id"].str() == age) old = &r;
    if (!old || ((*fight)["boss"].truthy() && age != "adult")) { error = "Âge inconnu"; return false; }
    out = Stats();
    out.key = id;
    out.age = age;
    out.size = (*old)["size"].num(1);
    out.variant = variant;
    out.name = (*old)["name"].str();
    const size_t gap = out.name.find("{name}");
    if (gap == std::string::npos) { error = "Âge sans nom"; return false; }
    out.name.replace(gap, 6, v ? (*v)["name"].str() : (*look)["name"].str());
    out.level = std::max(1, (level > 0 ? level : int((*look)["level"].num(1))) + int((*old)["level"].num()));
    double grow = curve(out.level);
    out.hp = (*fight)["hp"].num() * grow * (v ? (*v)["hp_mult"].num(1) : 1) * (*old)["hp_mult"].num(1) * hp_mult;
    out.power = (*fight)["power"].num() * grow * (v ? (*v)["power_mult"].num(1) : 1) * (*old)["power_mult"].num(1) * power_mult;
    out.speed = (*fight)["speed_mps"].num() * (v ? (*v)["speed_mult"].num(1) : 1) * (*old)["speed_mult"].num(1);
    out.armor = (*fight)["armor"].num();
    out.radius = (*fight)["radius_m"].num() * out.size;
    out.poise_max = (*fight)["poise_max"].num() * (*old)["poise_mult"].num(1);
    out.aggro = (*fight)["aggro_m"].num();
    out.leash = (*fight)["leash_m"].num();
    out.boss = (*fight)["boss"].truthy();
    out.neutral = (*look)["disposition"].str() == "neutral";
    for (auto& a : (*fight)["affinity_taken"].fields) out.affinity_taken[a.first] = a.second.num(1);
    const Json& rage = (*fight)["enrage"];
    if (rage.kind == Json::Object) {
        out.rage_after = rage["after_s"].num();
        out.rage_every = rage["every_s"].num();
        out.rage_mult = rage["power_mult"].num(1);
        out.rage_text = rage["text"].str();
    }
    const Json& trait = (*fight)["trait"];
    if (trait.kind == Json::Object) {
        out.trait = trait["type"].str();
        out.echo_ratio = trait["ratio"].num() * power_mult;
        out.echo_window = trait["same_cast_s"].num();
        out.anger_step = trait["anger_per_hit"].num(1);
        out.anger_max = trait["anger_max"].num(1);
        out.answer_heal = trait["answer_heal"].num();
        out.answers = std::max(1, int(trait["answers"].num(1)));
        out.links = int(trait["links"].num());
        out.link_guard = trait["guard"].num();
        out.canon_delay = trait["delay_s"].num();
        out.canon_repeat = trait["repeat"].num();
        out.silence = trait["silence_s"].num();
        out.hush_every = trait["every_s"].num();
    }
    for (auto& p : (*fight)["phases"].items) {
        Phase ph;
        ph.id = p["id"].str(); ph.text = p["text"].str();
        ph.hp_below = p["hp_below"].num(); ph.power_mult = p["power_mult"].num(1); ph.haste = p["haste"].num();
        for (auto& s : p["summon"].items) ph.summon.emplace_back(s["creature_id"].str(), int(s["count"].num()));
        out.phases.push_back(ph);
    }
    for (auto& j : (*fight)["attacks"].items) {
        Ability a;
        if (!parse_ability(j, a, error)) return false;
        // Un coup à la mesure de la créature : la marque au sol est celle qui touche.
        a.cast *= (*old)["cast_mult"].num(1);
        if (a.range <= ages["melee_m"].num()) a.range *= out.size;
        a.width *= out.size;
        a.radius *= out.size;
        out.abilities.push_back(std::move(a));
    }
    std::sort(out.abilities.begin(), out.abilities.end(), [](const Ability& a, const Ability& b) {
        return a.priority != b.priority ? a.priority > b.priority : a.id < b.id;
    });
    return true;
}

}  // namespace aelyra
