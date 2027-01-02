// Vérifie que le butin, le grand livre, la bourse de chasse et l'atelier rendent les réponses de la version Python.
//   trace_test <design/data> <tests/zone/traces.json> <tests/zone/ateliers.json>
#include <algorithm>

#include "zone/table_test.h"

namespace {

// Empreinte CRC-32 d'un texte, en huit chiffres, comme zlib.crc32 en Python.
std::string stamp(const std::string& text) {
    uint32_t crc = ~0u;
    for (unsigned char c : text) {
        crc ^= c;
        for (int k = 0; k < 8; ++k) crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
    }
    char hash[9];
    std::snprintf(hash, sizeof hash, "%08x", unsigned(~crc));
    return hash;
}

// Première différence seulement : la suite d'une trace qui a dévié n'apprend plus rien.
struct Follower {
    const Json& expect;
    std::string what;
    size_t at = 0;
    bool lost = false;
    void answer(const std::string& got) {
        const Json none, &row = at < expect.items.size() ? expect.items[at] : none;
        const std::string want = row.kind == Json::Number ? std::to_string(int64_t(row.num())) : row.str();
        ++at;
        if (got == want || lost) return;
        lost = true;
        check(false, what + " n° " + std::to_string(at) + " : « " + got + " » au lieu de « " + want + " »");
    }
    ~Follower() { check(at == expect.items.size(), what + " : " + std::to_string(at) + " réponses"); }
};

size_t play_loot(const Library& lib, const Json& c) {
    Rng rng(uint32_t(c["seed"].num()));
    LootLedger book(lib.loot, rng);
    Follower claims{c["expect"], "butin, " + c["id"].str()}, drawn{c["drawn"], "variantes, " + c["id"].str()};
    for (auto& row : c["claims"].items) {
        auto& a = row.items;
        Loot loot;
        std::string text, error;
        if (book.claim(a[0].str(), a[1].str(), a[2].str(), a[3].str(), a[4].num(), loot, error, a.size() > 5 ? a[5].num() : 1)) {
            text = std::to_string(loot.gold);
            for (auto& item : loot.items) text += ";" + item.first + "*" + std::to_string(item.second);
        } else text = "!" + error;
        claims.answer(text);
    }
    for (auto& creature : c["variants"].items) drawn.answer(lib.loot.pick_variant(rng, creature.str()));
    for (auto& row : c["ages"].items) {
        std::map<std::string, double> weights;
        if (row.items.size() > 2) for (auto& w : row.items[2].items) weights[w.items[0].str()] = w.items[1].num();
        drawn.answer(lib.loot.pick_age(rng, row.items[0].str(), int(row.items[1].num()), weights));
    }
    return claims.at;
}

size_t play_ledger(const Library& lib, const Json& c) {
    Ledger book(lib.items);
    Follower follow{c["expect"], "échanges, " + c["id"].str()};
    std::set<std::string> holders;
    int64_t minted = 0;
    book.journal = [&](double, const Transfer& t) {
        if (!t.item.empty()) return;
        if (t.from.empty()) minted += t.amount;
        if (t.to.empty()) minted -= t.amount;
    };
    for (auto& batch : c["moves"].items) {
        std::vector<Transfer> moves;
        for (auto& row : batch.items) {
            moves.push_back({row.items[0].str(), row.items[1].str(), row.items[2].str(), int64_t(row.items[3].num()), "trace"});
            for (auto* who : {&moves.back().from, &moves.back().to}) if (!who->empty()) holders.insert(*who);
        }
        std::string error, state;
        const std::string head = book.apply(moves, error) ? "" : "!" + error;
        for (auto& who : holders) if (int64_t gold = book.gold(who)) state += who + "=" + std::to_string(gold) + "|";
        for (auto& who : holders) for (auto& row : book.content(who)) state += who + "/" + row.first + "=" + std::to_string(row.second) + "|";
        follow.answer(head + stamp(state + "+" + std::to_string(minted)));
        check(book.audit().empty(), "grand livre faux après l'échange " + std::to_string(follow.at));
    }
    return follow.at;
}

size_t play_purse(const Library& source, const Json& c) {
    Library lib = source;
    if (c["rules"].kind == Json::Object) {
        lib.hunt.after = c["rules"]["after"].num(lib.hunt.after);
        lib.hunt.days = c["rules"]["days"].num(lib.hunt.days);
    }
    Realm realm(lib, 1);
    Record who;
    who.key = "alix";
    Follower follow{c["expect"], "bourse, " + c["id"].str()};
    for (auto& row : c["kills"].items) {
        realm.epoch = 4 * 86400 + row.items[0].num() * 3600;  // l'heure zéro de la référence est un lundi ; le premier du calendrier est le 5 janvier 1970
        who.level = int(row.items[1].num());
        if (row.items[2].truthy()) who.served = realm.epoch;
        Loot loot;
        loot.gold = int64_t(row.items[3].num());
        RealmProbe::hunted(realm, who, loot);
        follow.answer(std::to_string(loot.gold));
    }
    return follow.at;
}

size_t play_growth(const Library& lib, const Json& c) {
    Growth growth;
    int level = int(c["level"].num());
    Follower follow{c["expect"], "expérience, " + c["id"].str()};
    for (auto& row : c["facts"].items) {
        auto& a = row.items;
        level = lib.growth.earn(growth, level, a[1].str(), a[2].str(), int(a[3].num()), 4 * 86400 + a[0].num() * 3600);
        follow.answer(std::to_string(lib.growth.held(growth, level)) + " " + std::to_string(level));
    }
    return follow.at;
}

// Deux personnes qui reçoivent, tombent, dénouent et attendent : les baluchons à terre et l'empreinte de tout ce qu'elles ont, après chaque fait.
size_t play_falls(const Library& lib, const Json& c) {
    std::string where, error;
    Host host;
    host.zone = [&](const Spot&) { return where; };
    Realm realm(lib, 1, std::move(host));
    std::map<std::string, Id> who;
    for (const char* key : {"alix", "brune"}) check((who[std::string("c:") + key] = realm.join({key, "", "axe", "Kwang", 1}, {}, true, error)) != 0, error);
    // Les pièces de départ ne comptent pas : la référence n'en donne pas à ses porteurs.
    const auto goods = [&](const std::string& holder, const Record* r) {
        std::map<std::string, int64_t> all = realm.ledger.content(holder);
        if (r) for (auto& i : realm.ledger.content(r->worn())) all[i.first] += i.second;
        if (r) for (auto& piece : lib.starters.at("axe")) --all[piece.second];
        std::string out;
        for (auto& i : all) if (i.second) out += (out.empty() ? "" : ",") + i.first + "*" + std::to_string(i.second);
        return out;
    };
    Follower follow{c["expect"], "chutes, " + c["id"].str()};
    for (auto& row : c["facts"].items) {
        const std::string &kind = row.items[0].str(), &what = row.items[2].str();
        const Id me = who.at(row.items[1].str());
        Record& r = *RealmProbe::heroes(realm).at(me).record;
        const int count = int(row.items[3].num());
        std::string said;
        if (kind == "give") check(realm.ledger.apply({{"", r.bag(), what, count, "trace"}}, error), error);
        else if (kind == "level") r.level = count;
        else if (kind == "fall") {
            where = what;
            Unit& u = RealmProbe::unit(realm, me);
            u.hp = 0;
            u.alive = false;
            RealmProbe::heroes(realm).at(me).fell = realm.now();
            for (double t = 0; t < lib.rules.rise_wait; t += .05) realm.step();
            accepted(realm.request(me, "rise", {}), "se réveiller au refuge");
        } else if (kind == "wait") {
            for (auto& b : RealmProbe::bundles(realm)) b.second.until -= count * 3600;
            for (double t = 0; t <= lib.rules.scan; t += .05) realm.step();
        } else if (!realm.bundles().empty()) {
            auto left = realm.bundles().begin();
            std::advance(left, size_t(count) % realm.bundles().size());
            where = left->second.zone;
            RealmProbe::heroes(realm).at(me).tokens = lib.rules.requests_burst;
            if (!realm.request(me, "use", {left->second.holder}).ok) said = "!";
            else for (double t = 0; t <= lib.falls.untie; t += .05) realm.step();
        }
        std::string line = goods("c:alix", realm.record("alix")) + "|" + goods("c:brune", realm.record("brune")) + "|";
        bool first = true;
        for (auto& b : realm.bundles()) { line += (first ? "" : ";") + goods(b.second.holder, nullptr); first = false; }
        follow.answer(said + std::to_string(realm.bundles().size()) + " " + stamp(line));
        check(realm.ledger.audit().empty(), "grand livre faux après le fait " + std::to_string(follow.at));
        realm.notes.clear();
    }
    return follow.at;
}

// Tout ce qu'une demande à l'atelier a pu changer, une ligne par fait, dans l'ordre de l'alphabet : le texte de `state` dans tools/zone/ateliers.py.
std::string workshop(const Realm& realm, const std::vector<std::string>& people) {
    std::vector<std::string> rows;
    const auto text = [](auto n) { return std::to_string(n); };
    for (auto& key : people) {
        const Record& r = *realm.record(key);
        const std::string me = r.bag();
        if (const int64_t gold = realm.ledger.gold(me)) rows.push_back(me + "=" + text(gold));
        for (auto& holder : {me, r.table()}) for (auto& i : realm.ledger.content(holder)) rows.push_back(holder + "/" + i.first + "=" + text(i.second));
        for (auto& m : r.craft.made) if (m.second) rows.push_back(me + " made " + m.first + " " + text(m.second));
        for (auto& f : r.craft.fame) rows.push_back(me + " fame " + f.first + " " + text(f.second));
        if (r.craft.begun) rows.push_back(me + " day " + text(r.craft.day) + " " + text(r.craft.begun));
        const Work& w = r.craft.work;
        if (!w.recipe.empty())
            rows.push_back(me + " work " + w.recipe + "*" + text(w.count) + " " + text(w.need) + "/" + text(w.hold) + "/" + text(w.form) + "/" + text(w.care) + " " + w.mood + ">" + w.next + " " + w.last + (w.sign ? " 1" : " 0"));
    }
    for (auto& f : realm.firsts) rows.push_back("first " + f.first + " c:" + f.second);
    std::sort(rows.begin(), rows.end());
    std::string out;
    for (auto& row : rows) out += (out.empty() ? "" : "|") + row;
    return out;
}

// La même partie, demandée à une vraie zone : dans chaque ville, un établi et la personne qui trempe, et l'on s'y tient pour demander.
size_t play_workshop(const Library& lib, const Json& towns, const Json& c) {
    Realm realm(lib, 1);
    std::string error;
    std::vector<std::string> people;
    for (size_t n = 0; n < towns.items.size(); ++n) {
        const auto& t = towns.items[n].items;
        for (const char* kind : {"bench", "npc"}) check(realm.add(thing((t[0].str() + "_" + kind).c_str(), kind, t[1].str().c_str(), {100.0 * double(n), 0, 0}, {}, kind[0] == 'n' ? t[2].str().c_str() : ""), error), error);
    }
    for (auto& p : c["people"].items) {
        people.push_back(std::vector<std::string>{"alix", "brune", "cleo"}.at(people.size()));
        check(realm.join({people.back(), "", "axe", "Kwang", int(p["level"].num())}, {}, true, error) != 0, error);
        Record& r = RealmProbe::record(realm, people.back());
        std::vector<Transfer> moves = {{r.bag(), "", "", realm.ledger.gold(r.bag()), "trace"}, {"", r.bag(), "", int64_t(p["gold"].num()), "trace"}};
        for (auto& i : p["bag"].fields) moves.push_back({"", r.bag(), i.first, int64_t(i.second.num()), "trace"});
        check(realm.ledger.apply(moves, error), error);
        for (auto& m : p["made"].fields) r.craft.made[m.first] = int64_t(m.second.num());
    }
    RealmProbe::loot_dice(realm) = Rng(uint32_t(c["seed"].num()));
    Follower follow{c["expect"], "atelier, " + c["id"].str()};
    for (auto& row : c["asks"].items) {
        const auto& a = row.items;
        const Id me = realm.record(people[size_t(a[1].num())])->online;
        const size_t town = size_t(a[2].num());
        const std::string& verb = a[3].str();
        std::vector<std::string> args;
        for (size_t n = 4; n < a.size(); ++n) args.push_back(a[n].kind == Json::Number ? std::to_string(int64_t(a[n].num())) : a[n].str());
        realm.epoch = a[0].num() * 3600;
        realm.steer(me, {100.0 * double(town), 0, 0}, 1, 0, 0, 0);
        RealmProbe::heroes(realm).at(me).tokens = lib.rules.requests_burst;  // une longue partie sans une minute qui passe
        accepted(realm.request(me, "use", {towns.items[town].items[0].str() + (verb == "forge.temper" ? "_npc" : "_bench")}), "s'installer");
        const Reply got = realm.request(me, verb, args);
        follow.answer((got.ok ? got.what : "!" + got.why) + " " + stamp(workshop(realm, people)));
        check(realm.ledger.audit().empty(), "grand livre faux après la demande " + std::to_string(follow.at));
        realm.notes.clear();
    }
    return follow.at;
}

}  // namespace

int main(int argc, char** argv) {
    Library lib;
    std::string error;
    Json data, shops;
    if (argc < 4 || !lib.load(read_tables(argv[1]), error)) { std::printf("ECHEC données illisibles : %s\n", error.c_str()); return 1; }
    if (!JsonReader::parse(slurp(argv[2]), data) || !JsonReader::parse(slurp(argv[3]), shops)) { std::printf("ECHEC traces illisibles\n"); return 1; }
    size_t loot = 0, moves = 0, kills = 0, facts = 0, falls = 0, asks = 0;
    for (auto& c : data["loot"].items) loot += play_loot(lib, c);
    for (auto& c : data["ledger"].items) moves += play_ledger(lib, c);
    for (auto& c : data["purse"].items) kills += play_purse(lib, c);
    for (auto& c : data["growth"].items) facts += play_growth(lib, c);
    for (auto& c : data["falls"].items) falls += play_falls(lib, c);
    for (auto& c : shops["cases"].items) asks += play_workshop(lib, shops["towns"], c);
    check(loot && moves && kills && facts && falls && asks, "traces vides");
    if (failures) { std::printf("%d échec(s)\n", failures); return 1; }
    std::printf("OK traces de zone : %zu butins, %zu échanges, %zu chasses, %zu faits vécus, %zu chutes et reprises, %zu demandes à l'atelier, comme en Python\n", loot, moves, kills, facts, falls, asks);
    return 0;
}
