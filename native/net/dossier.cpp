#include "dossier.h"

#include <algorithm>

namespace aelyra::net {
namespace {

constexpr uint8_t kVersion = 1;
constexpr size_t kMost = 16384, kWord = 160, kRows = 4096, kExtra = 4096;  // kMost : `Dossier.state` dans server/contract.json

// Une seule description des champs, lue dans les deux sens : ce qui s'écrit se relit forcément. Chaque contenu n'a qu'une écriture.
struct Pen {
    static constexpr bool kWrites = true;
    std::string out;
    uint8_t version = kVersion;
    bool ok = true;

    void byte(uint8_t& v) { out += char(v); }
    void number(uint64_t& n) {
        uint64_t v = n;
        for (; v > 127; v >>= 7) out += char(uint8_t(v | 128));
        out += char(uint8_t(v));
    }
    void bits(double& v) {
        const double sound = finite(v) ? v : 0;
        uint64_t u;
        std::memcpy(&u, &sound, 8);
        for (int i = 0; i < 8; ++i) out += char(uint8_t(u >> (8 * i)));
    }
    void raw(std::string& v, size_t limit) {
        uint64_t n = v.size();
        if (n > limit) { ok = false; return; }
        number(n);
        out += v;
    }
    void fail() { ok = false; }
};

struct Eye {
    static constexpr bool kWrites = false;
    std::string_view left;
    uint8_t version = 0;
    bool ok = true;

    void byte(uint8_t& v) {
        if (left.empty()) { fail(); v = 0; return; }
        v = uint8_t(left[0]);
        left.remove_prefix(1);
    }
    void number(uint64_t& v) {
        v = 0;
        for (unsigned shift = 0;; shift += 7) {
            uint8_t b = 0;
            byte(b);
            if (!ok || (shift == 63 && b > 1) || (shift && !b)) { fail(); v = 0; return; }
            v |= uint64_t(b & 127) << shift;
            if (b < 128) return;
        }
    }
    void bits(double& v) {
        v = 0;
        if (left.size() < 8) return fail();
        uint64_t u = 0;
        for (size_t i = 0; i < 8; ++i) u |= uint64_t(uint8_t(left[i])) << (8 * i);
        left.remove_prefix(8);
        double x;
        std::memcpy(&x, &u, 8);
        if (finite(x)) v = x; else fail();
    }
    void raw(std::string& v, size_t limit) {
        uint64_t n = 0;
        number(n);
        if (!ok || n > limit || n > left.size()) { fail(); v.clear(); return; }
        v.assign(left.substr(0, size_t(n)));
        left.remove_prefix(size_t(n));
    }
    void fail() { ok = false; left = {}; }
};

// -- briques ------------------------------------------------------------------------------------

template <class S> void put(S& s, std::string& v) {
    s.raw(v, kWord);
    if (!S::kWrites && !utf8(v)) s.fail();
}
template <class S> void put(S& s, int64_t& v) {
    uint64_t z = (uint64_t(v) << 1) ^ (v < 0 ? ~uint64_t(0) : 0);
    s.number(z);
    if (!S::kWrites) v = int64_t((z >> 1) ^ (z & 1 ? ~uint64_t(0) : 0));
}
template <class S> void put(S& s, int& v) {
    int64_t wide = v;
    put(s, wide);
    if (wide < INT32_MIN || wide > INT32_MAX) return s.fail();
    if (!S::kWrites) v = int(wide);
}
template <class S> void put(S& s, double& v) { s.bits(v); }
template <class S> void put(S& s, bool& v) {
    uint8_t b = v;
    s.byte(b);
    if (b > 1) s.fail();
    if (!S::kWrites) v = b == 1;
}

// Noms rangés : chacun ne redit pas ce qu'il partage avec celui d'avant. « ch1_lamp_kept » après « ch1_lamp_given » tient en cinq lettres.
template <class S> void word(S& s, std::string& v, const std::string& before) {
    uint8_t shared = 0;
    std::string rest;
    if (S::kWrites) {
        size_t n = 0;
        while (n < 255 && n < v.size() && n < before.size() && v[n] == before[n]) ++n;
        shared = uint8_t(n);
        rest = v.substr(n);
        if (v.size() > kWord) s.fail();
    }
    s.byte(shared);
    s.raw(rest, kWord);
    if (S::kWrites) return;
    if (shared > before.size() || shared + rest.size() > kWord) return s.fail();
    v = before.substr(0, shared) + rest;
    // Une seule écriture possible : le partage est le plus long, et l'ordre est strict.
    if ((!rest.empty() && shared < before.size() && shared < 255 && rest[0] == before[shared]) || !utf8(v)) s.fail();
}
template <class S> void put(S& s, std::set<std::string>& set) {
    uint64_t n = set.size();
    s.number(n);
    if (n > kRows) return s.fail();
    std::string before;
    if constexpr (S::kWrites) {
        for (std::string v : set) { word(s, v, before); before = v; }
    } else {
        set.clear();
        for (bool first = true; n && s.ok; --n, first = false) {
            std::string v;
            word(s, v, before);
            if (!first && !(before < v)) return s.fail();
            before = v;
            set.insert(set.end(), std::move(v));
        }
    }
}
template <class S, class T> void put(S& s, std::map<std::string, T>& map);
template <class S> void put(S& s, StoryProgress& p) { put(s, p.step); put(s, p.count); }
template <class S, class T> void put(S& s, std::map<std::string, T>& map) {
    uint64_t n = map.size();
    s.number(n);
    if (n > kRows) return s.fail();
    std::string before;
    if constexpr (S::kWrites) {
        for (auto& row : map) { std::string key = row.first; word(s, key, before); put(s, row.second); before = key; }
    } else {
        map.clear();
        for (bool first = true; n && s.ok; --n, first = false) {
            std::string key;
            word(s, key, before);
            if (!first && !(before < key)) return s.fail();
            before = key;
            put(s, map[key]);
        }
    }
}
// Une suite où les mêmes noms reviennent : le rang de celui déjà dit, ou zéro puis le nom.
template <class S> void put(S& s, std::vector<std::string>& list) {
    uint64_t n = list.size();
    s.number(n);
    if (n > kRows) return s.fail();
    if (!S::kWrites) list.clear();
    std::vector<std::string> said;
    for (size_t i = 0; i < n && s.ok; ++i) {
        std::string v = S::kWrites ? list[i] : std::string();
        uint64_t rank = 0;
        if (S::kWrites)
            if (auto at = std::find(said.begin(), said.end(), v); at != said.end()) rank = uint64_t(at - said.begin()) + 1;
        s.number(rank);
        if (rank > said.size()) return s.fail();
        if (rank) v = said[size_t(rank - 1)];
        else {
            put(s, v);
            if (!S::kWrites && std::find(said.begin(), said.end(), v) != said.end()) return s.fail();
            said.push_back(v);
        }
        if (!S::kWrites) list.push_back(std::move(v));
    }
}

// -- le contenu, dans l'ordre -------------------------------------------------------------------
// Un champ de plus dans Record : augmenter `kVersion`, et l'ajouter par `if (s.version >= N) put(...)`. Les dossiers d'hier se lisent
// toujours : pendant une mise à jour, les gens en route en portent un. tests/net/dossier_test.cpp réclame l'un et vérifie l'autre.

template <class S> void put(S& s, Record& r) {
    put(s, r.class_id);
    put(s, r.story.voie);
    put(s, r.story.lean);
    put(s, r.ranks);
    put(s, r.mutations);
    put(s, r.story.flags);
    put(s, r.story.done);
    put(s, r.story.active);
    put(s, r.story.contributions);
    put(s, r.story.items);
    put(s, r.story.gold);
    put(s, r.touched);
    put(s, r.taken);
    put(s, r.purse.day);
    put(s, r.purse.gold);
    put(s, r.purse.kills);
    put(s, r.purse.week);
    put(s, r.purse.week_gold);
    put(s, r.purse.crumb);
    put(s, r.served);
    put(s, r.health);
    put(s, r.endurance);
    put(s, r.potion_ready);
    put(s, r.remedy_ready);
    put(s, r.fought);
    put(s, r.tokens);
    put(s, r.refilled);
    put(s, r.down);
    put(s, r.cooldowns);
    put(s, r.flask);
    put(s, r.remedy);
    put(s, r.sips);
    put(s, r.doses);
    put(s, r.drunk);
    put(s, r.ward);
    put(s, r.ward_until);
    put(s, r.craft.made);
    put(s, r.craft.fame);
    put(s, r.craft.day);
    put(s, r.craft.begun);
    Work& w = r.craft.work;
    put(s, w.recipe);
    put(s, w.count);
    put(s, w.need);
    put(s, w.hold);
    put(s, w.form);
    put(s, w.care);
    put(s, w.mood);
    put(s, w.next);
    put(s, w.last);
    put(s, w.sign);
}

// Ce que chaque porteur de la personne contient, dans l'ordre de `holders()` : on écrit sa place, jamais son nom. Un porteur nouveau
// se met à la fin de cette liste-là.
template <class S> void put(S& s, Passage& p) {
    put(s, p.record);
    auto holders = p.record.holders();
    uint64_t n = holders.size();
    s.number(n);
    if (n > holders.size()) return s.fail();
    holders.resize(size_t(n));
    for (auto& holder : holders) {
        int64_t gold = 0;
        std::map<std::string, int64_t> items;
        if (S::kWrites) {
            if (auto g = p.gold.find(holder); g != p.gold.end()) gold = g->second;
            if (auto i = p.items.find(holder); i != p.items.end()) items = i->second;
        }
        put(s, gold);
        put(s, items);
        if (S::kWrites) continue;
        if (gold) p.gold[holder] = gold;
        if (!items.empty()) p.items[holder] = std::move(items);
    }
}

template <class S> void put(S& s, Trip& t) {
    s.byte(s.version);
    if (s.version < 1 || s.version > kVersion) return s.fail();
    put(s, t.region);
    put(s, t.at.x);
    put(s, t.at.y);
    put(s, t.at.z);
    s.raw(t.extra, kExtra);
    put(s, t.passage);
}

}  // namespace

bool copy(const Realm& realm, const std::string& key, Passage& out) {
    const Record* known = realm.record(key);
    if (!known) return false;
    Passage p;
    Record& r = p.record = *known;
    if (r.online) {  // le moteur n'écrit cela qu'au départ : voir Realm::leave
        if (const aelyra::Hero* h = realm.hero(r.online)) {
            r.fought = h->fought;
            r.tokens = h->tokens;
            r.refilled = h->refilled;
        }
        if (const Unit* u = realm.unit(r.online)) {
            r.down = !u->alive;
            r.health = u->alive ? u->hp / u->hp_max : realm.library.rules.rise_ratio;
            r.endurance = u->endurance;
            r.cooldowns = u->cooldowns;
            r.potion_ready = u->potion_ready;
            r.remedy_ready = u->remedy_ready;
        }
        r.online = 0;
    }
    // Les heures de cette zone n'ont de sens qu'ici : elles deviennent des durées, comme dans Realm::depart.
    for (double* at : {&r.potion_ready, &r.remedy_ready, &r.fought, &r.refilled}) *at -= realm.now();
    for (auto& c : r.cooldowns) c.second -= realm.now();
    for (const std::string& holder : r.holders()) {
        auto items = realm.ledger.content(holder);
        if (!items.empty()) p.items[holder] = std::move(items);
        if (const int64_t gold = realm.ledger.gold(holder)) p.gold[holder] = gold;
    }
    out = std::move(p);
    return true;
}

std::string write(const Trip& trip) {
    Trip t = trip;
    Record& r = t.passage.record;
    // Une recharge finie ne dit plus rien.
    for (auto c = r.cooldowns.begin(); c != r.cooldowns.end();) c = c->second > 0 ? std::next(c) : r.cooldowns.erase(c);
    Pen pen;
    put(pen, t);
    return pen.ok && pen.out.size() <= kMost ? std::move(pen.out) : std::string();
}

bool read(std::string_view bytes, const std::string& key, Trip& out) {
    Trip t;
    t.passage.record.key = key;
    Eye eye;
    eye.left = bytes;
    put(eye, t);
    if (!eye.ok || !eye.left.empty() || bytes.size() > kMost) return false;
    out = std::move(t);
    return true;
}

namespace {

// Retire ce que ces règles ne connaissent pas, sans toucher au reste.
void suit(const Library& library, Passage& p, std::vector<std::string>& lost) {
    Record& r = p.record;
    const auto drop = [&](const char* what, const std::string& name) { lost.push_back(std::string(what) + " " + name); };
    const auto empty = [&](const std::string& from) {  // dans le sac
        for (auto& i : p.items[from]) p.items[r.bag()][i.first] += i.second;
        p.items.erase(from);
    };
    for (auto& holder : p.items)
        for (auto i = holder.second.begin(); i != holder.second.end();)
            if (library.items.count(i->first)) ++i;
            else { drop("objet", i->first); i = holder.second.erase(i); }
    for (auto q = r.story.active.begin(); q != r.story.active.end();)
        if (library.story.step(r.story, q->first)) ++q;
        else { drop("quête", q->first); q = r.story.active.erase(q); }
    if (!r.craft.work.recipe.empty() && !library.crafts.recipe(r.craft.work.recipe)) {
        drop("ouvrage", r.craft.work.recipe);
        r.craft.work = {};
        empty(r.table());
    }
    for (std::string* sip : {&r.flask, &r.remedy})
        if (!sip->empty() && !library.belt.remedy.count(*sip)) { drop("fiole", *sip); sip->clear(); }

    // Une tenue ou un talent devenus impossibles : la tenue retourne dans le sac, et l'école reprend celle du premier jour.
    Build b;
    b.class_id = r.class_id;
    b.voie = library.voies.at(r.story.voie);
    b.level = r.level;
    bool fits = true;
    for (auto& worn : p.items[r.worn()]) {
        const auto slot = library.slots.find(worn.first);
        fits = fits && slot != library.slots.end() && worn.second == 1 && b.gear.emplace(slot->second, worn.first).second;
    }
    if (auto known = r.ranks.find(r.class_id); known != r.ranks.end()) b.ranks = known->second;
    if (auto known = r.mutations.find(r.class_id); known != r.mutations.end()) b.mutations = known->second;
    Stats probe;
    std::string why = "deux pièces au même endroit, ou qui ne se portent pas";
    if (fits && library.reference.character(b, probe, why)) return;
    drop("tenue", why);
    empty(r.worn());
    r.ranks.erase(r.class_id);
    r.mutations.erase(r.class_id);
}

}  // namespace

Id arrive(Realm& realm, const std::string& key, const Hero& card, const Passage* passage, const Spot& at, bool driven,
          std::vector<std::string>& lost, std::string& error) {
    const Library& library = realm.library;
    if (const Record* old = realm.record(key)) {
        Passage gone;
        if (old->online) { error = "Personnage déjà en jeu"; return 0; }
        if (!realm.depart(key, gone, error)) return 0;
    }
    std::string voie;
    for (auto& v : library.voies) if (v.second == card.voie) voie = v.first;
    Sheet sheet{key, card.name, card.school, voie, std::clamp(int(card.level), 1, library.reference.rules.level_max), card.body, card.look};
    if (!library.starters.count(sheet.hero)) sheet.hero.clear();
    if (passage) {
        Passage p = *passage;
        Record& r = p.record;
        r.key = key;
        r.online = 0;
        r.name = sheet.name.empty() ? key : sheet.name;
        if (!library.starters.count(r.class_id)) r.class_id = sheet.class_id;
        if (!library.voies.count(r.story.voie)) r.story.voie = sheet.voie;
        r.hero = sheet.hero.empty() ? r.class_id : sheet.hero;
        r.look = sheet.look;
        r.level = r.story.level = sheet.level;
        if (library.starters.count(r.class_id) && library.voies.count(r.story.voie)) {
            suit(library, p, lost);
            if (!realm.settle(p, error)) lost.push_back("dossier entier : " + error);
        }
    }
    realm.shrine = at;  // parti à terre, il se relève ici
    const Id id = realm.join(sheet, at, driven, error);
    realm.shrine = {};
    return id;
}

}  // namespace aelyra::net
