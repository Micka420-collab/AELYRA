// La Trame : lecture des arbres, contrôle des patrons, et ce que les points font pendant un combat.
// Suit tools/combat/talents.py fonction par fonction.
#include "talents.h"

#include <algorithm>
#include <cmath>

namespace aelyra {
namespace {

constexpr double kDust = 1e-9;

template <class T>
using Words = std::vector<std::pair<const char*, T>>;

template <class T>
bool word(const Json& j, const Words<T>& table, T& out) {
    for (auto& row : table) if (j.str() == row.first) { out = row.second; return true; }
    return false;
}

const Words<Stat> kStats = {
    {"hp", Stat::Hp}, {"power", Stat::Power}, {"speed", Stat::Speed}, {"armor", Stat::Armor}, {"endurance_max", Stat::EnduranceMax},
    {"healing", Stat::Healing}, {"shielding", Stat::Shielding}, {"poise", Stat::Poise}, {"lasting", Stat::Lasting},
    {"endurance_regen", Stat::EnduranceRegen}, {"dodge_cost", Stat::DodgeCost}, {"dodge_window", Stat::DodgeWindow},
    {"crit_chance", Stat::CritChance}, {"crit_power", Stat::CritPower}, {"perfect_window", Stat::PerfectWindow},
    {"threat", Stat::Threat}, {"control_taken", Stat::ControlTaken}, {"accord", Stat::Accord}, {"overflow", Stat::Overflow}};
const Words<When> kWhens = {
    {"shielded", When::Shielded}, {"full", When::Full}, {"echo", When::Echo}, {"other_low", When::OtherLow}, {"other_far", When::OtherFar},
    {"other_status", When::OtherStatus}};
const Words<Moment> kMoments = {
    {"dodge", Moment::Dodge}, {"evade", Moment::Evade}, {"perfect", Moment::Perfect}, {"strike", Moment::Strike}, {"chain", Moment::Chain},
    {"spend", Moment::Spend}, {"use", Moment::Use}, {"interrupt", Moment::Interrupt}, {"stagger", Moment::Stagger}, {"kill", Moment::Kill},
    {"crit", Moment::Crit}, {"struck", Moment::Struck}, {"low", Moment::Low}, {"broken", Moment::Broken}, {"mend", Moment::Mend}, {"loss", Moment::Loss}};
const Words<Side> kSides = {{"dealt", Side::Dealt}, {"taken", Side::Taken}, {"mended", Side::Mended}};
const Words<Do> kDeeds = {
    {"gauge", Do::Gauge}, {"endurance", Do::Endurance}, {"cooldown", Do::Cooldown}, {"damage", Do::Damage}, {"heal", Do::Heal},
    {"shield", Do::Shield}, {"poise", Do::Poise}, {"status", Do::Status}, {"zone", Do::Zone}};
const Words<Whom> kWhoms = {
    {"self", Whom::Self}, {"other", Whom::Other}, {"allies", Whom::Allies}, {"weakest", Whom::Weakest}, {"foes", Whom::Foes}, {"around", Whom::Around}};
const Words<Knot> kKnots = {{"stitch", Knot::Stitch}, {"motif", Knot::Motif}, {"seam", Knot::Seam}, {"master", Knot::Master}};

bool condition(const Json& j, When& when, St& status) {
    if (j.find("when") && j["when"].kind == Json::String && !word(j["when"], kWhens, when)) return false;
    if (j.find("status") && j["status"].kind == Json::String && !read_status(j["status"].str(), status)) return false;
    return when != When::OtherStatus || status != St::None;
}

bool read_deed(const Json& j, Deed& d, std::string& error) {
    if (!word(j["type"], kDeeds, d.type)) { error = "action inconnue"; return false; }
    if (j["to"].kind == Json::String && !word(j["to"], kWhoms, d.to)) { error = "destinataire inconnu"; return false; }
    if (!read_fields(j, d.effect, error)) return false;
    if (d.type == Do::Zone && d.effect.tick <= 0) { error = "zone sans cadence"; return false; }
    d.seconds = j["seconds"].num();
    d.ability = j["ability"].str();
    d.affinity = j["affinity"].str();
    return true;
}

}  // namespace

// ---------------------------------------------------------------- données

bool Trame::load(const Json& table, std::string& error) {
    auto fail = [&](const std::string& why) { error = "talents : " + why; return false; };
    const Json& rules = table["rules"];
    per_level_ = int(rules["points_per_level"].num());
    masters_ = int(rules["masters_max"].num());
    for (auto& s : rules["strata"].items) strata_.push_back({int(s["level"].num()), int(s["spent"].num())});
    seam_ = {int(rules["seam"]["level"].num()), int(rules["seam"]["spent"].num())};
    for (auto& k : kKnots) ranks_[size_t(k.second)] = int(rules["ranks"][k.first].num());
    if (per_level_ < 1 || masters_ < 1 || strata_.empty() || seam_.level < 1) return fail("règles absentes");
    for (int r : ranks_) if (r < 1 || r > 9) return fail("un rang tient en un chiffre");

    for (auto& row : table["records"].items) {
        const std::string& class_id = row["class_id"].str();
        std::map<std::string, int> branches;
        for (auto& b : row["branches"].items) branches.emplace(b["id"].str(), int(branches.size()));
        Tree tree;
        tree.branches = int(branches.size());
        auto branch = [&](const Json& name) { auto it = branches.find(name.str()); return it == branches.end() ? -1 : it->second; };
        for (auto& j : row["nodes"].items) {
            Node n;
            n.id = j["id"].str();
            auto bad = [&](const std::string& why) { return fail(n.id + " : " + why); };
            if (n.id.empty() || !word(j["kind"], kKnots, n.kind)) return bad("sorte de point inconnue");
            if (n.kind == Knot::Seam) {
                const auto& ends = j["between"].items;
                if (ends.size() == 2) { n.left = branch(ends[0]); n.right = branch(ends[1]); }
                if (n.left < 0 || n.right < 0) return bad("couture sans ses deux branches");
            } else {
                n.branch = branch(j["branch"]);
                n.stratum = int(j["stratum"].num());
                if (n.branch < 0 || n.stratum < 1 || n.stratum > int(strata_.size())) return bad("branche ou étage inconnu");
            }
            for (auto& e : j["effects"].items) {
                const std::string& type = e["type"].str();
                Side side = Side::Dealt;
                if (type == "stat") {
                    Stat which = Stat::Hp;
                    if (!word(e["stat"], kStats, which)) return bad("gain inconnu");
                    n.stats.emplace_back(which, e["value"].num());
                } else if (type == "mod") {
                    n.mods.emplace_back(e["ability"].str(), e);
                } else if (word(e["type"], kSides, side)) {
                    Bonus b;
                    b.value = e["value"].num();
                    if (!condition(e, b.when, b.status)) return bad("condition inconnue");
                    n.sides.emplace_back(side, b);
                } else if (type == "on") {
                    Trigger t;
                    t.id = n.id;
                    t.ability = e["ability"].str();
                    t.each = int(e["each"].num(1));
                    t.every = e["every_s"].num();
                    if (!condition(e, t.when, t.status)) return bad("condition inconnue");
                    std::vector<Moment> moments;
                    for (auto& m : e["moments"].items) {
                        moments.push_back(Moment::Dodge);
                        if (!word(m, kMoments, moments.back())) return bad("moment inconnu");
                    }
                    for (auto& d : e["do"].items) {
                        t.deeds.emplace_back();
                        std::string why;
                        if (!read_deed(d, t.deeds.back(), why)) return bad(why);
                    }
                    if (moments.empty() || t.deeds.empty() || t.every <= 0) return bad("point sans moment, sans action ou sans attente");
                    n.on.emplace_back(std::move(moments), std::move(t));
                } else {
                    return bad("effet inconnu");
                }
            }
            tree.nodes.push_back(std::move(n));
        }
        if (tree.nodes.empty()) return fail(class_id + " : arbre vide");
        if (!trees_.emplace(class_id, std::move(tree)).second) return fail("deux arbres pour une même classe");
    }
    if (trees_.empty()) return fail("aucun arbre");
    return true;
}

const Trame::Tree* Trame::tree(const std::string& class_id) const {
    auto it = trees_.find(class_id);
    return it == trees_.end() ? nullptr : &it->second;
}

// ---------------------------------------------------------------- patrons

bool Trame::decode(const Tree& tree, const std::string& code, std::vector<int>& ranks, std::string& error) const {
    bool plain = code.size() <= tree.nodes.size();
    for (char c : code) plain = plain && c >= '0' && c <= '9';
    if (!plain) { error = "Patron illisible"; return false; }
    ranks.assign(tree.nodes.size(), 0);
    for (size_t i = 0; i < code.size(); ++i) {
        ranks[i] = code[i] - '0';
        if (ranks[i] > ranks_[size_t(tree.nodes[i].kind)]) { error = "Rang trop haut"; return false; }
    }
    return true;
}

bool Trame::check(const Tree& tree, int level, const std::vector<int>& ranks, std::string& error) const {
    auto fail = [&](const std::string& why) { error = why; return false; };
    // Points posés dans chaque branche, étage par étage. Les coutures ne comptent dans aucune.
    std::vector<std::vector<int>> held(size_t(tree.branches), std::vector<int>(strata_.size() + 1, 0));
    std::vector<int> spent(size_t(tree.branches), 0);
    int total = 0, masters = 0;
    for (size_t i = 0; i < ranks.size(); ++i) {
        const Node& n = tree.nodes[i];
        total += ranks[i];
        if (n.kind == Knot::Master) masters += ranks[i];
        if (n.kind == Knot::Seam) continue;
        held[size_t(n.branch)][size_t(n.stratum)] += ranks[i];
        spent[size_t(n.branch)] += ranks[i];
    }
    if (total > points(level)) return fail("Points insuffisants");
    if (masters > masters_) return fail("Un seul maître-point à la fois");
    for (size_t i = 0; i < ranks.size(); ++i) {
        if (!ranks[i]) continue;
        const Node& n = tree.nodes[i];
        const bool seam = n.kind == Knot::Seam;
        const Gate& gate = seam ? seam_ : strata_[size_t(n.stratum - 1)];
        if (level < gate.level) return fail("Ce point s’ouvre au niveau " + std::to_string(gate.level));
        int have = 0;
        if (seam) have = std::min(spent[size_t(n.left)], spent[size_t(n.right)]);
        else for (int s = 1; s < n.stratum; ++s) have += held[size_t(n.branch)][size_t(s)];  // un étage ne s'ouvre jamais lui-même
        if (have < gate.spent) return fail("Il faut d’abord " + std::to_string(gate.spent) + " points dans " + (seam ? "chacune des deux branches" : "cette branche"));
    }
    return true;
}

std::string Trame::tidy(std::string code) {
    while (!code.empty() && code.back() == '0') code.pop_back();
    return code;
}

// ---------------------------------------------------------------- effets

std::shared_ptr<const Woven> Trame::weave(const Tree& tree, const std::vector<int>& ranks, std::map<std::string, Json>& mods) const {
    if (std::all_of(ranks.begin(), ranks.end(), [](int r) { return r == 0; })) return nullptr;
    auto out = std::make_shared<Woven>();
    for (size_t i = 0; i < ranks.size(); ++i) {
        const int rank = ranks[i];
        if (!rank) continue;
        const Node& n = tree.nodes[i];
        for (auto& s : n.stats) out->stats[size_t(s.first)] += s.second * rank;
        for (auto& m : n.mods) {
            Json row = m.second;
            Json* value = row.find("value");
            const std::string op = row["op"].str();
            if (op == "pct") { row.find("op")->text = "mul"; value->number = 1 + value->number * rank; }
            else if (op == "add") value->number *= rank;
            mods[m.first].items.push_back(std::move(row));
        }
        for (auto& b : n.sides) {
            out->sides[size_t(b.first)].push_back(b.second);
            out->sides[size_t(b.first)].back().value = b.second.value * rank;
        }
        for (auto& t : n.on) for (Moment m : t.first) out->on[size_t(m)].push_back(t.second);
    }
    return out;
}

void craft(Json& ability, const Woven& woven) {
    const double heal = 1 + woven.stat(Stat::Healing), ward = 1 + woven.stat(Stat::Shielding);
    const double poise = 1 + woven.stat(Stat::Poise), lasting = 1 + woven.stat(Stat::Lasting);
    auto times = [](Json& row, const char* field, double by) { if (Json* v = row.find(field)) v->number *= by; };
    times(ability, "poise", poise);
    Json* effects = ability.find("effects");
    if (!effects) return;
    for (auto& e : effects->items) {
        const std::string &type = e["type"].str(), &status = e["status"].str();
        if (type == "heal" || type == "group_heal") times(e, "pct", heal);
        else if (type == "zone") times(e, "heal_pct", heal);
        else if (type == "shield") times(e, "pct", ward);
        else if (type == "status" && status == "regen") times(e, "value", heal);
        else if (type == "status" && (status == "bleed" || status == "rot" || status == "burn")) times(e, "value", lasting);
    }
}

void dress(Stats& sheet, const std::shared_ptr<const Woven>& woven) {
    sheet.hp *= 1 + woven->stat(Stat::Hp);
    sheet.power *= 1 + woven->stat(Stat::Power);
    sheet.speed *= 1 + woven->stat(Stat::Speed);
    sheet.armor += woven->stat(Stat::Armor);
    sheet.endurance_max += woven->stat(Stat::EnduranceMax);
    sheet.talents = woven;
}

// ---------------------------------------------------------------- pendant un combat

double Combat::stat(const Unit& u, Stat which) const { return u.stats.talents ? u.stats.talents->stat(which) : 0; }

// Condition d'un point. `other` est la cible, l'attaquant ou l'allié du moment.
bool Combat::holds(const Unit& u, const Unit* other, When when, St status) const {
    switch (when) {
        case When::Always: return true;
        case When::Shielded: return u.shield > 0 && u.shield_until > now();
        case When::Full: return u.gauge >= u.stats.gauge_max;
        case When::Echo:
            for (auto& o : units) if (o->alive && o->owner == u.uid) return true;
            return false;
        default: break;
    }
    if (!other) return false;
    if (when == When::OtherLow) return other->hp <= c_.loom.low * other->hp_max;
    if (when == When::OtherFar) return std::sqrt((u.x - other->x) * (u.x - other->x) + (u.y - other->y) * (u.y - other->y)) >= c_.loom.far;
    return other->has(status);
}

// Somme des gains de ce côté dont la condition est remplie, sous le plafond des règles.
double Combat::sum(const Unit& u, const Unit& other, Side side) const {
    if (!u.stats.talents) return 0;
    double total = 0;
    for (auto& row : u.stats.talents->sides[size_t(side)]) if (holds(u, &other, row.when, row.status)) total += row.value;
    return std::min(c_.loom.caps[size_t(side)], total);
}

// Dégâts : ce que gagne celui qui frappe, ce qu'évite celui qui reçoit. Entre joueurs, une part seulement.
double Combat::woven(const Unit& u, const Unit& t, bool pair) const {
    const double share = pair ? c_.loom.versus_share : 1;
    return (1 + share * sum(u, t, Side::Dealt)) * (1 - share * sum(t, u, Side::Taken));
}

// Un moment du combat réveille les points qui l'attendent.
void Combat::fire(Unit* u, Moment moment, Unit* other, const std::string& ability) {
    if (sewing_ || !u || !u->alive || !u->stats.talents) return;
    sewing_ = true;
    const std::shared_ptr<const Woven> kept = u->stats.talents;
    for (auto& row : kept->on[size_t(moment)]) {
        if (!row.ability.empty() && row.ability != ability) continue;
        auto ready = u->cooldowns.find(row.id);
        if ((ready != u->cooldowns.end() && now() < ready->second - kDust) || !holds(*u, other, row.when, row.status)) continue;
        int& count = u->counts[row.id];
        if (++count < row.each) continue;
        count = 0;
        u->cooldowns[row.id] = now() + row.every;  // avec les recharges des techniques : rien ne l'efface non plus
        emit("stitch", u->uid).id = row.id;
        for (auto& d : row.deeds) if (u->alive) deed(*u, other, d, row.id);  // un coup rendu peut faire tomber son auteur avant la suite
    }
    sewing_ = false;
}

std::vector<Unit*> Combat::whom(Unit& u, Unit* other, const Deed& d) {
    auto within = [](const Unit& a, const Unit& b, double reach) { return std::sqrt((a.x - b.x) * (a.x - b.x) + (a.y - b.y) * (a.y - b.y)) <= reach; };
    std::vector<Unit*> out;
    if (d.to == Whom::Self) return {&u};
    if (d.to == Whom::Other) {
        if (other && other->alive) out.push_back(other);
        return out;
    }
    if (d.to == Whom::Allies || d.to == Whom::Weakest) {
        for (Unit* o : allies(u)) {
            if (o->role != Role::Player || !within(u, *o, d.effect.radius)) continue;
            if (d.to == Whom::Allies || out.empty()) out.push_back(o);
            else if (o->hp / o->hp_max < out[0]->hp / out[0]->hp_max) out[0] = o;
        }
        return out;
    }
    const Unit* spot = d.to == Whom::Foes ? &u : other;
    if (!spot) return out;
    for (Unit* f : foes(u)) if (within(*spot, *f, d.effect.radius + f->stats.radius) && clear(spot->x, spot->y, u, *f)) out.push_back(f);
    return out;
}

void Combat::deed(Unit& u, Unit* other, const Deed& d, const std::string& node) {
    const Effect& e = d.effect;
    switch (d.type) {
        case Do::Gauge: u.gauge = std::min(u.stats.gauge_max, u.gauge + int(e.value)); return;
        case Do::Endurance: u.endurance = std::min(u.stats.endurance_max, u.endurance + e.value); return;
        case Do::Cooldown:
            for (auto& a : u.stats.abilities) {
                if (!d.ability.empty() && d.ability != a.id) continue;
                auto it = u.cooldowns.find(a.id);
                if (it != u.cooldowns.end() && it->second > now()) it->second = std::max(now(), it->second - d.seconds);
            }
            return;
        case Do::Zone: {
            const Unit& spot = d.to == Whom::Other && other ? *other : u;
            (ticking_ ? sown_ : zones).push_back({spot.x, spot.y, now() + e.duration, now() + e.tick, u.uid, false, e, std::string(), spot.uid});
            return;
        }
        default: break;
    }
    for (Unit* t : whom(u, other, d)) {
        switch (d.type) {
            case Do::Damage: damage(u, *t, u.power * e.pct / 100, d.affinity, false, node); break;
            case Do::Poise: add_poise(*t, e.value); break;
            case Do::Status: add_status(u, *t, e.status, e.value * fair(*t), e.duration); break;
            case Do::Heal: heal(u, *t, u.power * e.pct / 100 * fair(*t)); break;
            default: ward(*t, u.power * e.pct / 100 * fair(*t) * recovery(*t), e.duration);
        }
    }
}

// Entre joueurs, ce que donne un point compte pour une part seulement : les coups y portent déjà moins.
double Combat::fair(const Unit& t) const { return now() - t.duel_last <= c_.duel_forget ? c_.loom.versus_share : 1; }

// Bouclier donné par un point. Un plus faible ne remplace pas un plus fort, et ne le prolonge pas non plus.
void Combat::ward(Unit& t, double amount, double duration) {
    if (t.shield_until > now() && amount < t.shield) return;
    t.shield = amount;
    t.shield_until = now() + duration;
}

// Une technique vient de partir.
void Combat::after(Unit& u, const Action& a, Unit* other, double dealt) {
    if (dealt > 0) fire(&u, Moment::Strike, other);
    if (a.chained) fire(&u, Moment::Chain, other);
    if (a.ability->gauge_cost > 0) fire(&u, Moment::Spend, other);
    fire(&u, Moment::Use, other, a.ability->id);
}

// Un coup vient de porter.
void Combat::felt(Unit& u, Unit& t, double lost, double absorbed, bool crit, bool dot) {
    if (crit) fire(&u, Moment::Crit, &t);
    if (absorbed > 0 && t.shield <= kDust) fire(&t, Moment::Broken, &u);
    if (lost <= 0) return;
    if (!dot) fire(&t, Moment::Struck, &u);
    if (t.hp <= c_.loom.low * t.hp_max) fire(&t, Moment::Low, &u);
}

// Quelqu'un vient de tomber : un écho manque à son maître, une victoire compte pour son auteur.
void Combat::fell(Unit& t, Unit* killer) {
    if (t.owner) fire(find(t.owner), Moment::Loss, &t);
    if (!killer || killer == &t) return;
    Unit* master = find(killer->owner);
    fire(master ? master : killer, Moment::Kill, &t);
}

// Soin en trop : une part devient un bouclier, jusqu'à un plafond.
void Combat::spill(Unit& u, Unit& t, double over) {
    const double ratio = stat(u, Stat::Overflow);
    if (ratio != 0 && over > 0 && t.role == Role::Player) ward(t, std::min(c_.loom.overflow_cap * t.hp_max, over * ratio), c_.loom.overflow_duration);
}

}  // namespace aelyra
