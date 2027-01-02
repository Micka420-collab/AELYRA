// Banc commun des essais de zone : une zone avancée à la main, et ce qui doit rester vrai après chaque pas.
#pragma once
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <limits>

#include "zone/realm.h"
#include "zone/tables.h"

namespace aelyra {
// Lit les rouages du Realm sans les exposer au jeu.
struct RealmProbe {
    static Combat& fight(Realm& r) { return r.fight_; }
    static const std::vector<int>& leaving(const Realm& r) { return r.leaving_; }
    static Unit& unit(Realm& r, Id id) { return *r.fight_.find(r.bodies_.at(id).uid); }
    static Record& record(Realm& r, const std::string& key) { return r.records_.at(key); }
    static void remember(Realm& r, const std::string& key, const Record& known) { r.records_[key] = known; }
    static Body& body(Realm& r, Id id) { return r.bodies_.at(id); }
    static std::map<Id, Hero>& heroes(Realm& r) { return r.heroes_; }
    static Rng& loot_dice(Realm& r) { return r.rng_; }
    static void hunted(Realm& r, Record& who, Loot& loot) { r.hunted(who, loot); }
    static void send_home(Realm& r, Id id) { r.go_home(r.beasts_.at(id), r.bodies_.at(id)); }
    static Beast& beast(Realm& r, Id id) { return r.beasts_.at(id); }
    static Remains& remains(Realm& r, Id id) { return r.remains_.at(id); }
    static std::vector<Spot> posts(const Realm& r, size_t lair = 0) { std::vector<Spot> out; for (size_t d = 0; d < r.lairs_[lair].dens.size(); ++d) out.push_back(r.berth(r.lairs_[lair], d)); return out; }
    static size_t claims(const Realm& r) { return r.loot_.size(); }
    static size_t grounds(const Realm& r) { return r.grounds_.size(); }
    static int64_t& gold(Ledger& l, const std::string& holder) { return l.gold_[holder]; }
    static int64_t& held(Ledger& l, const std::string& holder, const std::string& item) { return l.held_[{holder, item}]; }
};
}  // namespace aelyra

using namespace aelyra;

static int failures = 0;
static const char* chapter = "";
static void check(bool ok, const std::string& what) {
    if (ok || ++failures > 40) return;
    std::printf("ECHEC %s : %s\n", chapter, what.c_str());
    std::fflush(stdout);  // l'échec se lit même si la suite s'arrête net
}
[[maybe_unused]] static void same(double got, double want, double gap, const std::string& what) {
    check(std::fabs(got - want) <= gap, what + " : " + std::to_string(got) + " au lieu de " + std::to_string(want));
}
[[maybe_unused]] static void refused(const Reply& r, const std::string& why, const std::string& what) {
    check(!r.ok && r.why == why, what + " : « " + (r.ok ? "accepté" : r.why) + " » au lieu de « " + why + " »");
}
[[maybe_unused]] static void accepted(const Reply& r, const std::string& what) { check(r.ok, what + " : " + r.why); }

struct Table {
    Realm realm;
    std::string error;
    std::vector<Note> seen;
    std::set<Id> stage;  // corps qu'un hôte montrerait, d'après les seules notes

    Table(const Library& lib, uint32_t seed, Host host = {}, const char* place = "first_steps") : realm(lib, seed, std::move(host)) {
        if (place) check(realm.settle(place, error), error);
    }
    void turn() {
        realm.step();
        for (auto& n : realm.notes) {
            if (n.kind == "join" || n.kind == "appear") check(stage.insert(n.who).second, "corps annoncé deux fois");
            if (n.kind == "vanish") stage.erase(n.who);
            seen.push_back(n);
        }
        realm.notes.clear();
        // Les notes suffisent à savoir qui est là : ni acteur orphelin chez l'hôte, ni corps oublié dans la zone.
        size_t shown = 0;
        for (auto& b : realm.bodies()) if (b.second.shown) { ++shown; check(stage.count(b.first) == 1, "corps présent jamais annoncé"); }
        check(shown == stage.size(), "corps disparu jamais annoncé");
        // Chaque combattant vivant a un corps, et un seul : ni fantôme qui frappe, ni place rendue deux fois.
        for (auto& u : RealmProbe::fight(realm).units) {
            if (!u->alive) continue;
            const Body* b = realm.body(realm.id_of(u->uid));
            check(b && b->uid == u->uid, "combattant sans corps");
            // Le dernier geste montre une technique que le combattant possède encore, ou une copie qui vit avec lui.
            const auto& move = u->action.ability;
            const auto& known = u->stats.abilities;
            const std::less<const Ability*> before;
            check(!move || move.use_count() > 0 || (!known.empty() && !before(move.get(), known.data()) && before(move.get(), known.data() + known.size())), "geste sur une technique effacée");
        }
        std::set<int> once;
        for (int uid : RealmProbe::leaving(realm)) check(once.insert(uid).second, "place rendue deux fois");
    }
    void wait(double seconds) { for (int n = int(std::ceil(seconds * realm.library.reference.rules.tick_hz)); n > 0; --n) turn(); }
    Id join(const char* key, const char* cls = "axe", const char* voie = "Kwang", Spot at = {}, bool driven = false, int level = 1) {
        Id id = realm.join({key, "", cls, voie, level}, at, driven, error);
        check(id != 0, std::string("arrivée de ") + key + " : " + error);
        return id;
    }
    // Marche en ligne droite jusqu'à une cible, comme un joueur qui garde la touche enfoncée.
    bool go(Id who, double x, double y, double near = .3, double limit = 60) {
        for (double t = 0; t < limit; t += .05) {
            const Body* b = realm.body(who);
            if (!b) return false;
            const double dx = x - b->at.x, dy = y - b->at.y;
            if (std::hypot(dx, dy) <= near) { realm.walk(who, 0, 0); return true; }
            realm.walk(who, dx, dy);
            turn();
        }
        return false;
    }
    int64_t bag(const char* key, const char* item) { return realm.ledger.count(std::string("c:") + key, item); }
    int64_t gold(const char* key) { return realm.ledger.gold(std::string("c:") + key); }
    int count(const char* kind) const { int n = 0; for (auto& x : seen) n += x.kind == kind; return n; }
    const Note* last(const char* kind) const { for (size_t i = seen.size(); i-- > 0;) if (seen[i].kind == kind) return &seen[i]; return nullptr; }
    Id prey(Id who) {
        Id best = 0;
        double d = 1e9;
        for (auto& b : realm.bodies()) {
            const Unit* u = realm.unit(b.first);
            if (b.second.kin != Kin::Beast || !u || !u->alive) continue;
            const double gap = std::hypot(b.second.at.x - realm.body(who)->at.x, b.second.at.y - realm.body(who)->at.y);
            if (gap < d) { d = gap; best = b.first; }
        }
        return best;
    }
    // Se bat comme un débutant : avance, frappe, esquive, boit.
    bool slay(Id who, Id target, double limit = 90) {
        for (double t = 0; t < limit; t += .05) {
            const Unit *me = realm.unit(who), *it = realm.unit(target);
            if (!it || !it->alive) return true;
            if (!me || !me->alive) return false;
            if (me->hp < me->hp_max * .4) realm.potion(who);
            const Spot a = realm.body(who)->at, b = realm.body(target)->at;
            const double d = std::hypot(b.x - a.x, b.y - a.y);
            realm.walk(who, d > 1.2 ? b.x - a.x : 0, d > 1.2 ? b.y - a.y : 0);
            for (auto& ab : me->stats.abilities) if (realm.cast(who, ab.id, target).ok) break;
            turn();
        }
        return false;
    }
};

[[maybe_unused]] static StoryState& story(Table& t, const char* key) { return RealmProbe::record(t.realm, key).story; }
[[maybe_unused]] static Unit& raw(Table& t, Id id) { return RealmProbe::unit(t.realm, id); }
[[maybe_unused]] static void finish(Unit& u) { u.hp = u.hp_max = 1e-3; }

[[maybe_unused]] static Fixture thing(const char* key, const char* kind, const char* zone, Spot at, std::vector<std::string> steps = {}, const char* npc = "") {
    Fixture f;
    f.key = key;
    f.kind = kind;
    f.zone = zone;
    f.npc = npc;
    f.steps = std::move(steps);
    f.x = at.x;
    f.y = at.y;
    f.z = at.z;
    return f;
}

[[maybe_unused]] static void put(Table& t, const Fixture& f) { std::string e; check(t.realm.add(f, e), e); }
[[maybe_unused]] static void put(Table& t, const Camp& c) { std::string e; check(t.realm.add(c, e), e); }

[[maybe_unused]] static const double kNan = std::numeric_limits<double>::quiet_NaN(), kInf = std::numeric_limits<double>::infinity();

[[maybe_unused]] static Hero& hero(Table& t, Id id) { return RealmProbe::heroes(t.realm).at(id); }
[[maybe_unused]] static void give(Table& t, const char* key, const std::string& item, int64_t n) {
    std::string e;
    check(t.realm.ledger.apply({{"", std::string("c:") + key, item, n, "test"}}, e), e);
}
// Rend à un personnage de quoi agir tout de suite.
[[maybe_unused]] static Unit& fresh(Table& t, Id id) {
    Unit& u = raw(t, id);
    u.cooldowns.clear();
    u.endurance = 100;
    u.gauge = u.stats.gauge_max;
    u.busy_until = 0;
    return u;
}
[[maybe_unused]] static Host puppets() { Host h; h.drives = true; return h; }  // les créatures restent où l'essai les pose
[[maybe_unused]] static Id only(Table& t) {
    for (auto& b : t.realm.bodies()) if (b.second.kin == Kin::Beast) return b.first;
    check(false, "une créature attendue");
    return 0;
}
