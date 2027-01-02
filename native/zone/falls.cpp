// Tomber : le baluchon laissé sur place, et comment on le reprend. Mêmes règles que tools/estate/falls.py, réglées dans falls.json.
//
// On garde toujours son niveau, ses techniques, son or, et ce qui dort au coffre. Rien ici n'est annoncé par un client : la mort,
// l'endroit, la distance et le temps sont des faits de la zone. Une chute compte quand plus personne ne peut relever celui qui est
// à terre : il se réveille au refuge, ou il est parti.
#include <algorithm>
#include <cmath>

#include "combat/temper.h"
#include "zone/realm.h"

namespace aelyra {
namespace {
constexpr double kShift = .5;      // mètres : en deçà, on n'a pas bougé, on s'est penché

double gap(const Spot& a, const Spot& b) { return std::hypot(a.x - b.x, a.y - b.y); }
}  // namespace

std::string Realm::zone_at(const Spot& at) const {
    if (host_.zone) if (std::string zone = host_.zone(at); library.zones.count(zone)) return zone;
    std::string best;
    double least = INFINITY;
    const auto look = [&](const std::string& zone, double x, double y) {
        const double away = gap(at, {x, y, 0});
        if (!zone.empty() && away < least) { least = away; best = zone; }
    };
    for (auto& f : fixtures_) look(f.second.zone, f.second.x, f.second.y);
    for (auto& l : lairs_) if (!l.camp.prowls()) look(l.camp.zone, l.camp.x, l.camp.y);   // une meute ne fait que passer
    return best;
}

// ---------------------------------------------------------------- ce que l'on risque

const FallRules::Stake* Realm::stake(const Record& r, const std::string& zone) const {
    const auto area = library.zones.find(zone);
    if (area == library.zones.end()) return nullptr;
    const auto row = library.falls.risks.find(area->second.risk);
    return row == library.falls.risks.end() || r.level < row->second.from_level ? nullptr : &row->second;
}

std::map<std::string, int64_t> Realm::carried(const Record& r) const {
    std::map<std::string, int64_t> out;
    for (const std::string& holder : {r.bag(), r.worn()})
        for (auto& i : ledger.content(holder)) if (library.items.at(i.first).falls) out[i.first] += i.second;
    return out;
}

Risk Realm::risk(Id id) const {
    Risk out;
    const Hero* h = hero(id);
    const Body* b = body(id);
    if (!h || !b) return out;
    const std::string zone = zone_at(b->at);
    const auto area = library.zones.find(zone);
    const FallRules::Stake* row = stake(*h->record, zone);
    out.seals = ledger.count(h->record->bag(), library.falls.seal);
    out.young = !row && area != library.zones.end() && library.falls.risks.count(area->second.risk);
    if (!row) return out;
    out.goods = carried(*h->record);
    out.loses = !out.goods.empty();
    out.others = row->others;
    out.keep = row->keep;
    return out;
}

// ---------------------------------------------------------------- tomber

void Realm::lay(Hero& hero) {
    Record& r = *hero.record;
    const Body& b = bodies_.at(hero.id);
    const std::string zone = zone_at(b.at);
    const FallRules::Stake* row = stake(r, zone);
    if (!row || carried(r).empty()) return;
    std::string error;
    ++r.revision;
    if (ledger.count(r.bag(), library.falls.seal)) {
        ledger.apply({{r.bag(), "", library.falls.seal, 1, "seal"}}, error);
        note("seal", b).what = library.falls.seal;
        return;
    }
    std::vector<Id> mine;                                      // du plus ancien au plus récent : un Id ne fait que grandir
    for (auto& k : bundles_) if (k.second.owner == r.key) mine.push_back(k.first);
    for (size_t n = 0; n + size_t(library.falls.open) <= mine.size(); ++n) scatter(mine[n]);

    const Id id = ++last_;
    Bundle left;
    left.owner = r.key;
    left.zone = zone;
    left.holder = "k:" + std::to_string(id);
    left.at = b.at;
    left.at.z = under(b.at);                                   // tombé en plein saut : il l'attend au sol
    left.until = now() + row->keep;
    left.others = row->others;
    std::vector<Transfer> moves;
    for (const std::string& holder : {r.bag(), r.worn()})
        for (auto& i : ledger.content(holder)) if (library.items.at(i.first).falls) moves.push_back({holder, left.holder, i.first, i.second, "fall"});
    if (!ledger.apply(moves, error)) return;
    // Personne ne se réveille les mains vides : ses pièces de départ, qui ne tombent jamais, reprennent les places libres.
    std::map<std::string, std::string> worn, best;
    for (auto& i : ledger.content(r.worn())) worn[library.slots.at(i.first)] = i.first;
    for (auto& piece : library.starters.at(r.class_id)) {
        if (worn.count(piece.first)) continue;
        for (auto& i : ledger.content(r.bag())) {
            auto& held = best[piece.first];
            if (untemper(i.first).first == piece.second && (held.empty() || untemper(i.first).second > untemper(held).second)) held = i.first;
        }
    }
    for (auto& piece : best) if (!piece.second.empty()) ledger.apply({{r.bag(), r.worn(), piece.second, 1, "equip"}}, error);
    Note& n = note("bundle", b);
    n.what = left.holder;
    n.at = left.at;
    n.flag = left.others;
    bundles_.emplace(id, std::move(left));
}

// ---------------------------------------------------------------- dénouer

bool Realm::unties(Id id, const Bundle& bundle) const {
    const Hero* h = hero(id);
    return h && now() < bundle.until && (bundle.others || bundle.owner == h->record->key);
}

// `reachable` a déjà vérifié le droit, la distance et ce qui les sépare.
Reply Realm::untie(Hero& hero, Id bundle) {
    const Unit* u = unit(hero.id);
    if (now() - hero.fought < library.falls.calm || u->acting || u->dashing || now() < u->busy_until) return {false, "Impossible en combat", ""};
    if (hero.knot == bundle) return {false, "Tes mains sont déjà sur le nœud", ""};
    hero.knot = bundle;
    hero.knot_since = now();
    hero.knot_until = now() + library.falls.untie;
    hero.knot_at = bodies_.at(hero.id).at;
    Note& n = note("untie", bodies_.at(hero.id));
    n.what = bundles_.at(bundle).holder;
    n.amount = library.falls.untie;
    return {true, "", "untie"};
}

void Realm::loosen(Hero& hero, const char* why) {
    Note& n = note("loosen", bodies_.at(hero.id));
    n.what = "k:" + std::to_string(hero.knot);
    n.why = why;
    hero.knot = 0;
}

void Realm::knots() {
    for (auto& row : heroes_) {
        Hero& h = row.second;
        if (!h.knot) continue;
        const auto found = bundles_.find(h.knot);
        const Unit* u = unit(row.first);
        if (!u || !u->alive || h.fought >= h.knot_since || u->acting || u->dashing) { loosen(h, "Le combat t’a interrompu"); continue; }
        if (found == bundles_.end() || !unties(row.first, found->second)) { loosen(h, "Il n’y a plus rien ici"); continue; }
        const Spot& at = bodies_.at(row.first).at;
        if (gap(at, h.knot_at) > kShift || std::fabs(at.z - h.knot_at.z) > kShift) { loosen(h, "Tu as bougé"); continue; }
        if (now() + 1e-9 < h.knot_until) continue;
        // D'un bloc, et le premier qui finit l'emporte : pour qui dénouait aussi, il n'y a plus rien dès cet instant.
        Record& r = *h.record;
        const std::string holder = found->second.holder;
        std::vector<Transfer> moves;
        for (auto& i : ledger.content(holder)) moves.push_back({holder, r.bag(), i.first, i.second, "untie"});
        std::string error;
        if (!moves.empty() && !ledger.apply(moves, error)) { loosen(h, "Il n’y a plus rien ici"); continue; }
        ++r.revision;
        h.knot = 0;
        Note& n = note("untied", bodies_.at(row.first));
        n.what = holder;
        n.flag = r.key == found->second.owner;
        bundles_.erase(found);
        pockets(h);
    }
}

// ---------------------------------------------------------------- le temps passe

bool Realm::scatter(Id id) {
    const auto found = bundles_.find(id);
    const Bundle& left = found->second;
    const auto owner = records_.find(left.owner);
    std::vector<Transfer> moves;
    for (auto& i : ledger.content(left.holder)) {
        const bool back = library.falls.back.count(library.items.at(i.first).rarity) != 0;
        if (back && owner == records_.end()) return false;     // le monde n'en a pas d'autre : elle attend que son propriétaire repasse
        moves.push_back({left.holder, back ? owner->second.bag() : "", i.first, i.second, back ? "fall_back" : "fall_lost"});
    }
    std::string error;
    if (!moves.empty() && !ledger.apply(moves, error)) return false;
    if (owner != records_.end()) ++owner->second.revision;
    note("scatter", left.at).what = left.holder;
    bundles_.erase(found);
    return true;
}

void Realm::expire() {
    for (auto it = bundles_.begin(); it != bundles_.end();) {
        const auto next = std::next(it);
        if (now() >= it->second.until) scatter(it->first);
        it = next;
    }
}

double Realm::lingers(Id id) const {
    const Hero* h = hero(id);
    const Body* b = body(id);
    const Unit* u = unit(id);
    if (!h || !b || !u || !u->alive) return 0;                 // à terre, partir ne sauve rien : `leave` noue le baluchon
    const auto area = library.zones.find(zone_at(b->at));
    if (area == library.zones.end() || !library.falls.risks.count(area->second.risk)) return 0;
    return std::max(0.0, h->fought + library.falls.linger - now());
}

}  // namespace aelyra
