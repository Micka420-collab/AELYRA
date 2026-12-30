// Vérifie que le butin, le grand livre et la bourse de chasse rendent les réponses de la version Python.
//   trace_test <design/data> <tests/zone/traces.json>
#include "zone/table_test.h"

namespace {

uint32_t crc32(const std::string& text) {
    uint32_t crc = ~0u;
    for (unsigned char c : text) {
        crc ^= c;
        for (int k = 0; k < 8; ++k) crc = (crc >> 1) ^ (0xEDB88320u & (0u - (crc & 1u)));
    }
    return ~crc;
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
        char hash[9];
        std::snprintf(hash, sizeof hash, "%08x", unsigned(crc32(state + "+" + std::to_string(minted))));
        follow.answer(head + hash);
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

}  // namespace

int main(int argc, char** argv) {
    Library lib;
    std::string error;
    Json data;
    if (argc < 3 || !lib.load(read_tables(argv[1]), error)) { std::printf("ECHEC données illisibles : %s\n", error.c_str()); return 1; }
    if (!JsonReader::parse(slurp(argv[2]), data)) { std::printf("ECHEC traces illisibles\n"); return 1; }
    size_t loot = 0, moves = 0, kills = 0;
    for (auto& c : data["loot"].items) loot += play_loot(lib, c);
    for (auto& c : data["ledger"].items) moves += play_ledger(lib, c);
    for (auto& c : data["purse"].items) kills += play_purse(lib, c);
    check(loot && moves && kills, "traces vides");
    if (failures) { std::printf("%d échec(s)\n", failures); return 1; }
    std::printf("OK traces de zone : %zu butins, %zu échanges, %zu chasses, comme en Python\n", loot, moves, kills);
    return 0;
}
