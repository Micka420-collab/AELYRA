#include "herd.h"

#include <algorithm>
#include <cmath>
#include <functional>
#include <set>
#include <tuple>

#include "ui.h"

namespace aelyra::ui::herd {

namespace {

template <class T, size_t N> int rank_of(const std::array<T, N>& rows, const std::string& id) {
    for (size_t i = 0; i < N; ++i) if (rows[i].id == id) return int(i);
    return -1;
}
bool amount(const Json& v, double low = 0) { return v.kind == Json::Number && std::isfinite(v.number) && v.number >= low && v.number < 1e15; }

}  // namespace

// ---------------------------------------------------------------- Règles

const Family& HerdRules::family(const std::string& id) const {
    static const Family none;
    auto it = families.find(id);
    return it == families.end() ? none : it->second;
}

bool HerdRules::load(const Json& data, std::string& error) {
    HerdRules r;
    const Json &mounts = data["mounts"], &breeding = data["breeding"], &m = mounts["rules"], &b = breeding["rules"], &c = b["breed"], &fixed = data["fixed"];
    if (b["gauges"].fields.size() != size_t(kGauges) || b["aptitudes"].items.size() != size_t(kAptitudes) || m["gear"]["slots"].items.size() != size_t(kGear)) {
        error = "jauges, aptitudes ou harnais inattendus"; return false;
    }
    for (size_t i = 0; i < size_t(kGauges); ++i) {
        const auto& [id, g] = b["gauges"].fields[i];
        r.gauges[i] = {id, g["name"].str(), g["text"].str(), g["per_h"].num(), g["floor"].num(), c[id].num(), c["cost"][id].num()};
    }
    if (r.gauges[kSatiety].id != "satiety" || r.gauges[kRest].id != "rest" || r.gauges[kTrust].id != "trust" || r.gauges[kSpark].id != "spark") { error = "ordre des jauges"; return false; }
    for (size_t i = 0; i < size_t(kAptitudes); ++i) { const Json& a = b["aptitudes"].items[i]; r.aptitudes[i] = {a["id"].str(), a["name"].str(), a["text"].str()}; }
    for (size_t i = 0; i < size_t(kGear); ++i) r.slots[i] = m["gear"]["slots"].items[i].str();
    auto effects = [&](const Json& from) { Four out{}; for (size_t i = 0; i < size_t(kAptitudes); ++i) out[i] = from[r.aptitudes[i].id].num(); return out; };

    const Json& evolution = m["evolution"];
    for (const Json& row : mounts["records"].items) {
        Family f;
        f.id = row["id"].str(); f.name = row["name"].str(); f.perk = row["perk"].str(); f.product = row["product"]["item_id"].str();
        f.places = int(row["places"].num(1)); f.litters = int(row["litters_max"].num());
        f.growth = row["growth_h"].num(); f.gestation = row["gestation_h"].num();
        f.every = std::max(1.0, row["product"]["every_h"].num(1)); f.store = row["product"]["store_max"].num();
        const Json& ride = row["ride"];
        f.rides = ride.kind == Json::Object;
        if (f.rides) { f.speed = ride["speed_mult"].num(1); f.breath = ride["breath_s"].num(); f.cargo = ride["cargo_slots"].num(); }
        for (auto& d : row["diet"].items) f.diet.push_back(d.str());
        if (f.id.empty() || f.name.empty() || row["strains"].items.size() != size_t(kStrains) || row["forms"].items.size() != size_t(kForms)) { error = "espèce incomplète : " + f.id; return false; }
        for (size_t i = 0; i < size_t(kStrains); ++i) { const Json& s = row["strains"].items[i]; f.strains[i] = {s["id"].str(), s["name"].str(), s["color"].str()}; if (f.strains[i].color.size() != 7) { error = "couleur de souche : " + f.strains[i].id; return false; } }
        for (const Json& s : row["forms"].items) {
            const int tier = int(s["tier"].num()), at = (s["branch"].str() == "b" ? 2 : 0) + tier - 1;
            if (tier < 1 || tier > 2 || size_t(tier) > evolution["items"].items.size()) { error = "palier inconnu : " + s["id"].str(); return false; }
            Form& form = f.forms[size_t(at)];
            form = {s["id"].str(), s["name"].str(), s["look"].str(), s["perk"].str(), evolution["items"].items[size_t(tier - 1)].str(), rank_of(r.aptitudes, s["aptitude"].str()), s["bonus"].num()};
            const size_t hole = form.item.find("{element}");
            if (hole != std::string::npos) form.item.replace(hole, 9, s["element"].str());
            if (form.aptitude < 0) { error = "aptitude inconnue : " + form.id; return false; }
        }
        r.families[f.id] = f;
    }
    for (const Json& row : breeding["marks"].items) {
        const Json& e = row["effect"];
        r.marks[row["id"].str()] = {row["name"].str(), row["text"].str(), e["spark_mult"].num(1), e["trust_mult"].num(1), e["breath_mult"].num(1), e["rest_cost_mult"].num(1)};
    }
    for (const Json& row : mounts["gear"].items) {
        int slot = -1;
        for (int i = 0; i < kGear; ++i) if (r.slots[size_t(i)] == row["slot"].str()) slot = i;
        if (slot < 0) { error = "harnais inconnu : " + row["id"].str(); return false; }
        r.harness[row["id"].str()] = {slot, effects(row["effects"])};
    }
    for (const Json& row : data["skins"].items) {
        auto& families = r.skins[row["id"].str()];
        for (auto& f : row["families"].items) families.push_back(f.str());     // « all » n'est pas une liste : reste vide
    }
    for (const Json& row : breeding["objects"].items) {
        const int gauge = rank_of(r.gauges, row["gauge"].str());
        if (gauge < 0) { error = "jauge inconnue : " + row["id"].str(); return false; }
        r.objects[row["id"].str()] = {gauge, row["per_h"].num(), row["life_h"].num()};
    }
    for (const Json& row : data["feeds"].items) {
        r.feeds[row["id"].str()] = {row["satiety"].num(), row["trust"].num(), row["any_diet"].truthy()};
        r.feed_order.push_back(row["id"].str());
    }
    for (const Json& row : m["strains"]["awakenings"].items) {
        Awakening a;
        a.strain = int(row["strain"].num()) - 1; a.chance = row["chance"].num();
        for (auto& n : row["needs"].items) a.needs.push_back(int(n.num()) - 1);
        if (a.strain < 0 || a.strain >= kStrains) { error = "souche inconnue"; return false; }
        r.awakenings.push_back(a);
    }
    r.pollen = m["strains"]["pollen_item"].str(); r.pollen_mult = m["strains"]["pollen_mult"].num(1);
    r.revert = evolution["revert_item"].str(); r.evolve_trust = evolution["trust"].num(); r.ancestral_cut = int(evolution["ancestral_level_cut"].num());
    for (size_t i = 0; i < 2 && i < evolution["levels"].items.size(); ++i) r.evolve_levels[i] = int(evolution["levels"].items[i].num());
    r.level_max = int(m["level_max"].num(1)); r.xp_square = static_cast<long long>(std::max(1.0, m["xp_square"].num(1))); r.breed_level = int(m["breed_min_level"].num(1)); r.bonus_cap = m["bonus_cap"].num();
    r.allele_max = std::max(1.0, b["allele_max"].num(1)); r.aptitude_bonus = b["aptitude_bonus_max"].num(); r.hungry = b["hungry_below"].num(); r.hungry_mult = b["hungry_growth_mult"].num(1);
    r.cares = int(b["care"]["per_day"].num()); r.care_trust = b["care"]["trust"].num(); r.care_spark = b["care"]["spark"].num();
    r.cooldown = c["cooldown_h"].num(); r.kinship_max = c["kinship_max"].num(); r.depth = int(c["pedigree_depth"].num()); r.twins = c["twin_chance"].num(); r.mutation = c["mutation_chance"].num();
    r.fee = static_cast<long long>(c["fee_gold"].num());
    r.inherit = b["marks"]["inherit_chance"].num(); r.marks_inherited = int(b["marks"]["inherited_max"].num());
    r.fed_max = fixed["fed_max"].num(100); r.stable_rest = fixed["stable_rest"].num(1); r.name_low = int(fixed["name_low"].num(1)); r.name_high = int(fixed["name_high"].num(1));
    r.stud_max = static_cast<long long>(std::max(1.0, std::min(1e15, fixed["stud_max"].num(1))));
    if (r.families.empty() || r.pollen.empty() || r.revert.empty()) { error = "règles d'élevage vides"; return false; }
    r.ready = true;
    *this = std::move(r);
    return true;
}

// ---------------------------------------------------------------- Lecture du livre

const Beast* HerdBook::mine(const std::string& id) const {
    for (auto& a : beasts) if (a.id == id) return &a;
    return nullptr;
}
const Beast* HerdBook::beast(const std::string& id) const {
    if (const Beast* a = mine(id)) return a;
    for (auto& a : studs) if (a.id == id) return &a;
    return nullptr;
}
const Place* HerdBook::place(const std::string& id) const {
    for (auto& p : places) if (p.id == id) return &p;
    return nullptr;
}
void HerdBook::gather() {
    places.erase(std::remove_if(places.begin(), places.end(), [](const Place& p) { return p.relay(); }), places.end());
    Place relay;
    relay.id = kRelay; relay.name = "Relais";
    for (auto& a : beasts) relay.used += a.away;
    if (relay.used) places.push_back(relay);
}
long long HerdBook::held(const std::string& item) const { auto it = bag.find(item); return it == bag.end() ? 0 : it->second; }
std::string HerdBook::missing(const std::string& item) const { return held(item) > 0 ? "" : "Il manque : " + catalog.item(item).name; }

double HerdBook::left(const Place& p, const PenThing& t, double now) const {
    return p.used > 0 ? std::max(0.0, t.life - std::max(0.0, now - p.at)) : t.life;      // un enclos vide n'use pas ses objets
}

Life HerdBook::life(const Beast& a, double now) const {
    Life out{a.gauges, a.growth, a.product};
    if (now <= a.at || a.away || !a.listed.empty()) return out;                           // au relais ou en vente, le temps s'arrête pour lui
    const Family& f = family(a);
    const Place* pen = a.pen.empty() ? nullptr : place(a.pen);
    const double span = now - (pen ? pen->at : a.at);
    double spark = 1, at = a.at;
    for (auto& m : a.marks) { auto it = rules.marks.find(m.first); if (it != rules.marks.end()) spark *= it->second.spark; }
    std::set<double> ends = {span};                                                       // entre deux objets qui s'usent, tout change à vitesse constante
    if (pen) for (auto& t : pen->things) if (t.life > 0 && t.life < span) ends.insert(t.life);
    for (const double end : ends) {
        const double until = now - (span - end), hours = until - at;
        if (hours <= 0) continue;
        Four rates{};
        if (pen) for (auto& t : pen->things) {
            auto it = rules.objects.find(t.item);
            if (it != rules.objects.end() && t.life >= end) rates[size_t(it->second.gauge)] += it->second.per_h;
        }
        rates[kSpark] *= spark;
        double fed = 0;                                                                   // heures passées au-dessus du seuil de faim
        for (size_t i = 0; i < size_t(kGauges); ++i) {
            const GaugeRule& g = rules.gauges[i];
            const double old = out.gauges[i], slope = g.per_h * (int(i) == kRest && !pen ? rules.stable_rest : 1) + rates[i];
            out.gauges[i] = std::min(100.0, std::max(std::min(g.floor, old), old + slope * hours));
            if (int(i) != kSatiety) continue;
            const double cross = slope != 0 ? std::min(hours, std::max(0.0, (rules.hungry - old) / slope)) : 0;
            fed = slope < 0 ? cross : slope > 0 ? hours - cross : old >= rules.hungry ? hours : 0;
        }
        const double before = out.growth;
        out.growth += fed + (hours - fed) * rules.hungry_mult;
        if (pen) out.product = std::min(f.store, out.product + std::max(0.0, out.growth - std::max(before, f.growth)) / f.every);   // seul le temps vécu adulte produit
        at = until;
    }
    return out;
}

int HerdBook::level(const Beast& a) const {
    return std::min(rules.level_max, std::max(1, int(std::sqrt(double(a.xp) / double(rules.xp_square)))));
}
double HerdBook::progress(const Beast& a) const {
    const long long n = level(a), low = n > 1 ? rules.xp_square * n * n : 0, high = rules.xp_square * (n + 1) * (n + 1);
    return n >= rules.level_max ? 1 : double(a.xp - low) / double(high - low);
}
int HerdBook::cares_left(const Beast& a, double now) const {
    return std::max(0, rules.cares - (a.care_day == int(std::floor(now / 24)) ? a.cared : 0));
}
double HerdBook::aptitude(const Beast& a, int which) const {
    const auto& g = a.genes[size_t(which)];
    return double(g[0] + g[1]) / 2 / rules.allele_max * (1 - a.inbreeding);
}
int HerdBook::form_index(const Beast& a) const { return a.form.empty() ? -1 : rank_of(family(a).forms, a.form); }
int HerdBook::evolve_level(const Beast& a, int form) const {
    return rules.evolve_levels[size_t(form % 2)] - (a.ancestral == form / 2 ? rules.ancestral_cut : 0);
}

Ride HerdBook::ride(const Beast& a, const std::string& form) const {
    const Family& f = family(a);
    const int shape = form.empty() ? -1 : rank_of(f.forms, form);
    Four bonus{};
    for (int k = 0; k < kAptitudes; ++k) {
        double extra = 0;
        for (auto& g : a.gear) { auto it = rules.harness.find(g); if (it != rules.harness.end()) extra += it->second.effects[size_t(k)]; }
        if (shape >= 0 && f.forms[size_t(shape)].aptitude == k) extra += f.forms[size_t(shape)].bonus;
        bonus[size_t(k)] = std::min(rules.bonus_cap, aptitude(a, k) * rules.aptitude_bonus + extra);
    }
    double breath = 1;
    for (auto& m : a.marks) { auto it = rules.marks.find(m.first); if (it != rules.marks.end()) breath *= it->second.breath; }
    return {1 + (f.speed - 1) * (1 + bonus[0]), f.breath * (1 + bonus[1]) * breath, bonus[3], int(f.cargo * (1 + bonus[2]) + 1e-9)};
}

std::string HerdBook::robe(const Family& f, const Coat& c) {
    const int low = std::min(c[0], c[1]), high = std::max(c[0], c[1]);
    return f.strains[size_t(low)].name + (low == high ? "" : " et " + f.strains[size_t(high)].name);
}
int HerdBook::robe_index(int a, int b) {
    if (a > b) std::swap(a, b);
    return a == b ? a : kStrains + a * (2 * kStrains - a - 1) / 2 + b - a - 1;             // les pures, puis les mêlées dans l'ordre des souches
}
Coat HerdBook::robe_coat(int index) {
    for (int a = 0; a < kStrains; ++a) for (int b = a; b < kStrains; ++b) if (robe_index(a, b) == index) return {a, b};
    return {0, 0};
}

// ---------------------------------------------------------------- Parenté et chances

double HerdBook::kinship(const std::string& x, const std::string& y) const {
    static const Kin nobody;
    std::map<std::tuple<std::string, std::string, int>, double> memo;
    auto of = [&](const std::string& id) -> const Kin& { auto it = kin.find(id); return it == kin.end() ? nobody : it->second; };
    std::function<double(const std::string&, const std::string&, int)> go = [&](const std::string& a, const std::string& b, int depth) -> double {
        if (a.empty() || b.empty() || depth < 0) return 0;
        const auto key = a <= b ? std::make_tuple(a, b, depth) : std::make_tuple(b, a, depth);
        auto it = memo.find(key);
        if (it != memo.end()) return it->second;
        const Kin &p = of(a), &q = of(b);
        const double v = a == b ? .5 * (1 + go(p.mother, p.father, depth - 1))
                       : p.order > q.order ? .5 * (go(p.mother, b, depth - 1) + go(p.father, b, depth - 1))      // on remonte par le plus jeune
                                           : .5 * (go(a, q.mother, depth - 1) + go(a, q.father, depth - 1));
        memo[key] = v;
        return v;
    };
    return go(x, y, rules.depth * 2);
}

std::array<double, kRobes> HerdBook::odds(const Beast& m, const Beast& f, bool pollen) const {
    double pairs[kStrains][kStrains] = {};
    for (int a : m.coat) for (int b : f.coat) pairs[a][b] += .25;
    auto known = [&](int strain) { return m.coat[0] == strain || m.coat[1] == strain || f.coat[0] == strain || f.coat[1] == strain; };
    for (auto& w : rules.awakenings) {
        if (!std::all_of(w.needs.begin(), w.needs.end(), known)) continue;
        const double p = w.chance * (pollen ? rules.pollen_mult : 1);
        double next[kStrains][kStrains] = {};
        for (int a = 0; a < kStrains; ++a) for (int b = 0; b < kStrains; ++b) {
            next[a][b] += pairs[a][b] * (1 - p);
            next[w.strain][b] += pairs[a][b] * p / 2;               // la souche éveillée remplace celle d'un des deux côtés
            next[a][w.strain] += pairs[a][b] * p / 2;
        }
        std::copy(&next[0][0], &next[0][0] + kStrains * kStrains, &pairs[0][0]);
    }
    std::array<double, kRobes> out{};
    for (int a = 0; a < kStrains; ++a) for (int b = 0; b < kStrains; ++b) out[size_t(robe_index(a, b))] += pairs[a][b];
    return out;
}

// ---------------------------------------------------------------- Raisons du serveur, prévues

constexpr const char* kWaiting = "Il t’attend au relais : fais-lui d’abord une place à l’écurie ou dans un enclos";

std::string HerdBook::unfit(const Beast& a, bool female, double now) const {
    if (a.female != female) return "Il faut une femelle et un mâle";
    if (!adult(a, now) || level(a) < rules.breed_level) return "Ils doivent être adultes et de niveau " + std::to_string(rules.breed_level);
    if (a.due >= 0) return "Elle attend déjà un petit";
    if (a.litters >= family(a).litters) return "Il a déjà donné toutes ses portées";
    if (now < a.ready) return "Il doit se reposer avant une nouvelle portée";
    const Life l = life(a, now);
    for (size_t i = 0; i < size_t(kGauges); ++i)
        if (l.gauges[i] < rules.gauges[i].need) return rules.gauges[i].name + " insuffisant : " + std::to_string(int(l.gauges[i])) + " sur " + std::to_string(int(rules.gauges[i].need));
    return "";
}

std::string HerdBook::why(const std::string& verb, const std::vector<std::string>& args, double now) const {
    auto arg = [&](size_t i) -> std::string { return i < args.size() ? args[i] : ""; };
    if (verb == "pen.object") {
        const Place* p = arg(0).empty() ? nullptr : place(arg(0));
        if (!p || p->relay()) return "Enclos inconnu";
        if (!p->open) return "Cet enclos n’est pas à toi";
        if (!rules.objects.count(arg(1))) return "Cet objet ne sert pas dans un enclos";
        int busy = 0;
        for (auto& t : p->things) busy += left(*p, t, now) > 0;
        return busy >= p->objects ? "Il n’y a plus de place pour un objet" : missing(arg(1));
    }
    const Beast* a = mine(arg(0));
    if (!a) return beast(arg(0)) ? "Cet animal n’est pas à toi" : "Animal inconnu";
    if ((verb == "animal.release" || verb == "animal.stud") && !a->decides) return "Cet animal n’est pas à toi";
    if (!a->listed.empty()) return "Cet animal est en vente";
    if (a->away && verb != "animal.move" && verb != "animal.release") return kWaiting;
    const Family& f = family(*a);
    if (verb == "animal.care") return cares_left(*a, now) > 0 ? "" : "Cet animal a eu assez de soins aujourd’hui";
    if (verb == "animal.feed") {
        auto it = rules.feeds.find(arg(1));
        if (it == rules.feeds.end()) return "Cet animal ne mange pas cela";
        if (!it->second.any && std::find(f.diet.begin(), f.diet.end(), arg(1)) == f.diet.end()) return "Ce n’est pas son régime";
        return life(*a, now).gauges[kSatiety] > rules.fed_max ? "Il n’a plus faim" : missing(arg(1));
    }
    if (verb == "animal.collect") return life(*a, now).product + 1e-9 >= 1 ? "" : "Rien à récolter pour l’instant";
    if (verb == "animal.move") {
        const Place* to = place(arg(1));
        if (!to || to->relay()) return "Enclos inconnu";
        if (to->id.empty()) return a->guild ? "Un animal de guilde reste à l’enclos" : to->places - to->used < f.places ? "Ton écurie est pleine" : "";
        if (!to->open) return "Cet enclos n’est pas à toi";
        if (a->guild && !to->guild) return "Un animal de guilde reste chez sa guilde";
        if (a->pen == to->id) return "Il y est déjà";
        return to->places - to->used < f.places ? "Cet enclos est plein" : "";
    }
    if (verb == "animal.evolve") {
        const int shape = form_index(*a), branch = arg(1) == "a" ? 0 : arg(1) == "b" ? 1 : -1, tier = shape < 0 ? 0 : shape % 2 + 1;
        if (tier > 1) return "Il a déjà achevé sa Mue";
        if (branch < 0 || (shape >= 0 && shape / 2 != branch)) return "Il a déjà choisi son autre voie";
        if (!adult(*a, now)) return "Il est encore trop jeune";
        const int need = evolve_level(*a, branch * 2 + tier);
        if (level(*a) < need) return "Il doit atteindre le niveau " + std::to_string(need);
        if (life(*a, now).gauges[kTrust] < rules.evolve_trust) return "Il ne te fait pas encore assez confiance";
        return missing(f.forms[size_t(branch * 2 + tier)].item);
    }
    if (verb == "animal.revert") return a->form.empty() ? "Il a déjà sa forme de naissance" : missing(rules.revert);
    if (verb == "animal.equip") {
        if (!rules.harness.count(arg(1)) || !f.rides) return "Cet objet ne lui va pas";
        return level(*a) < catalog.item(arg(1)).min_level ? "Son niveau est insuffisant" : missing(arg(1));
    }
    if (verb == "animal.dress") {
        auto it = rules.skins.find(arg(1));
        if (it == rules.skins.end() || (!it->second.empty() && std::find(it->second.begin(), it->second.end(), a->family) == it->second.end())) return "Cette apparence ne lui va pas";
        if (!adult(*a, now)) return "Il est encore trop jeune";
        return a->guild ? "Seul un animal à toi peut porter une apparence" : missing(arg(1));
    }
    if (verb == "animal.stud") return a->female ? "Seul un mâle peut être proposé" : a->bound ? "Il t’a suivi dans l’histoire : ses saillies ne se vendent pas" : "";
    if (verb == "animal.release") {
        if (!a->unique.empty()) return "Il n’y en a qu’un sur ce serveur : il reste avec toi";
        const bool bare = std::all_of(a->gear.begin(), a->gear.end(), [](const std::string& g) { return g.empty(); });
        return bare && a->skin.empty() && a->due < 0 ? "" : "Retire d’abord son équipement et attends les naissances";
    }
    if (verb == "animal.birth") {
        if (a->due < 0 || now < a->due) return "Ce n’est pas encore l’heure";
        const Place* at = place(a->pen);                            // le nombre de petits reste secret : on ne prévoit que le premier
        return at && at->places - at->used < f.places ? "Fais d’abord de la place" : "";
    }
    if (verb == "animal.breed") {
        const bool paid = !arg(3).empty(), pollen = arg(2) == "true";
        const Beast* s = paid ? beast(arg(1)) : mine(arg(1));
        if (paid && (!s || s->stud <= 0 || !s->listed.empty())) return "Ce mâle n’est pas proposé";
        if (!s) return beast(arg(1)) ? "Cet animal n’est pas à toi" : "Animal inconnu";
        if (!s->listed.empty()) return "Cet animal est en vente";
        if (!paid && s->away) return kWaiting;
        if (paid && std::to_string(s->stud) != arg(3)) return "Le prix de la saillie a changé";
        if (a->family != s->family) return "Ils sont d’espèces différentes";
        if (a->pen.empty()) return "La femelle doit être dans un enclos";
        if (const Place* at = place(a->pen); !at || !at->open) return "Cet enclos n’est pas à toi";
        if (!paid && a->pen != s->pen) return "Ils doivent partager un enclos";
        for (const std::string& reason : {unfit(*a, true, now), unfit(*s, false, now)}) if (!reason.empty()) return reason;
        if (kinship(a->id, s->id) > rules.kinship_max) return "Ils sont trop proches parents";
        if (gold < rules.fee + (paid ? s->stud : 0)) return "Or insuffisant";
        return pollen ? missing(rules.pollen) : "";
    }
    return "";
}

// ---------------------------------------------------------------- Animaux et lieux reçus

bool read_beast(const Json& row, const HerdRules& rules, Beast& out) {
    out = Beast();
    out.id = row["id"].str(); out.name = row["name"].str(); out.family = row["family"].str();
    auto it = rules.families.find(out.family);
    if (out.id.empty() || it == rules.families.end() || (row["sex"].str() != "F" && row["sex"].str() != "M")) return false;
    const Family& f = it->second;
    out.female = row["sex"].str() == "F";
    out.master = row["master"].str(); out.guild = row["guild"].truthy(); out.decides = !row["locked"].truthy();
    out.form = row["form"].str(); out.skin = row["skin"].str(); out.pen = row["pen"].str(); out.listed = row["listed"].str(); out.unique = row["unique"].str(); out.bound = row["bound"].truthy(); out.away = row["away"].truthy();
    if (!out.form.empty() && rank_of(f.forms, out.form) < 0) return false;
    if (row["coat"].items.size() != 2 || row["parents"].items.size() != 2) return false;
    for (size_t i = 0; i < 2; ++i) { out.coat[i] = rank_of(f.strains, row["coat"].items[i].str()); if (out.coat[i] < 0) return false; }
    out.mother = row["parents"].items[0].str(); out.father = row["parents"].items[1].str();
    for (size_t k = 0; k < size_t(kAptitudes); ++k) {
        const Json& pair = row["genes"][rules.aptitudes[k].id];
        if (pair.items.size() != 2) return false;
        for (size_t i = 0; i < 2; ++i) { if (!amount(pair.items[i], 1) || pair.items[i].number > rules.allele_max) return false; out.genes[k][i] = int(pair.items[i].number); }
    }
    for (size_t i = 0; i < size_t(kGauges); ++i) { const Json& g = row["gauges"][rules.gauges[i].id]; if (!amount(g) || g.number > 100) return false; out.gauges[i] = g.number; }
    for (auto& [mark, how] : row["marks"].fields) { if (!rules.marks.count(mark)) return false; out.marks[mark] = how.str() == "lived"; }
    for (auto& [slot, item] : row["gear"].fields) { auto g = rules.harness.find(item.str()); if (g == rules.harness.end()) return false; out.gear[size_t(g->second.slot)] = item.str(); }
    for (const char* key : {"at", "growth", "xp", "litters", "generation"}) if (!amount(row[key])) return false;
    out.at = row["at"].number; out.growth = row["growth"].number; out.xp = static_cast<long long>(row["xp"].number);
    out.litters = int(row["litters"].number); out.generation = int(row["generation"].number);
    out.product = std::max(0.0, row["product"].num()); out.ready = row["ready"].num(); out.inbreeding = std::max(0.0, std::min(1.0, row["inbreeding"].num()));
    out.due = row["due"].num(-1); out.stud = static_cast<long long>(std::max(0.0, std::min(1e12, row["stud"].num())));
    out.ancestral = row["ancestral"].str() == "a" ? 0 : row["ancestral"].str() == "b" ? 1 : -1;
    if (row["cared"].items.size() == 2) { out.care_day = int(row["cared"].items[0].num()); out.cared = int(row["cared"].items[1].num()); }
    return std::isfinite(out.ready) && std::isfinite(out.due) && std::isfinite(out.product);
}

bool read_place(const Json& row, const HerdRules& rules, Place& out) {
    out = Place();
    out.id = row["id"].str(); out.name = row["name"].str(); out.kind = row["kind"].str(); out.guild = row["guild"].truthy(); out.open = !row["closed"].truthy();
    for (const char* key : {"places", "used", "objects", "at"}) if (!amount(row[key])) return false;
    out.places = int(row["places"].number); out.used = int(row["used"].number); out.objects = int(row["objects"].number); out.at = row["at"].number;
    for (auto& t : row["things"].items) { if (!rules.objects.count(t["item"].str()) || !amount(t["life"])) return false; out.things.push_back({t["id"].str(), t["item"].str(), t["life"].number}); }
    return !out.name.empty() && !out.relay();
}

}  // namespace aelyra::ui::herd
