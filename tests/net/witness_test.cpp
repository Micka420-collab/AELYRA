// Les messages témoins, écrits par la référence Python : mêmes acceptations, mêmes refus, mêmes octets.
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <string>

#include "../../native/net/contract.h"

using namespace aelyra::net;

template <class M> static std::string again(const M& m) { return encode(m); }
static bool read(const std::string& group, const std::string& b, std::string& out) {
    const auto back = [&](const auto& m) { out = again(m); };
    if (group == "gate") return gate::decode(b, back);
    if (group == "client_up") return client_up::decode(b, back);
    if (group == "client_down") return client_down::decode(b, back);
    if (group == "zone_up") return zone_up::decode(b, back);
    if (group == "zone_down") return zone_down::decode(b, back);
    if (group == "ledger_up") return ledger_up::decode(b, back);
    if (group == "ledger_down") return ledger_down::decode(b, back);
    if (group == "voice_up") return voice_up::decode(b, back);
    if (group == "voice_down") return voice_down::decode(b, back);
    if (group == "talk_up") return talk_up::decode(b, back);
    if (group == "talk_down") return talk_down::decode(b, back);
    if (group == "post_up") return post_up::decode(b, back);
    if (group == "post_down") return post_down::decode(b, back);
    std::printf("GROUPE INCONNU %s\n", group.c_str());
    std::exit(1);
}

int main(int argc, char** argv) {
    std::ifstream f(argc > 1 ? argv[1] : "tests/net/witness.txt");
    std::string group, kind, hex;
    std::vector<std::pair<std::string, std::string>> rows;
    int good = 0, bad = 0;
    while (f >> group >> kind >> hex) {
        std::string b, out;
        for (size_t i = 0; i + 1 < hex.size(); i += 2) b += char(std::stoi(hex.substr(i, 2), nullptr, 16));
        const bool ok = read(group, b, out);
        if (ok != (kind == "ok") || (ok && out != b)) { std::printf("ÉCART %s %s %s\n", group.c_str(), kind.c_str(), hex.c_str()); ++bad; }
        good += ok;
        rows.emplace_back(group, b);
    }
    // Octets abîmés au hasard : rien ne casse, et tout ce qui se lit se réécrit à l'identique.
    uint64_t s = 0x9E3779B97F4A7C15ull;
    const auto dice = [&](size_t n) { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return n ? size_t(s % n) : 0; };
    int read_back = 0;
    const int rounds = argc > 2 ? std::stoi(argv[2]) : 300000;
    for (int i = 0; i < rounds; ++i) {
        const auto& row = rows[dice(rows.size())];
        std::string b = row.second, out;
        for (size_t k = 1 + dice(4); k; --k) {
            const size_t what = dice(4);
            if (what == 0 && !b.empty()) b[dice(b.size())] = char(dice(256));
            else if (what == 1) b.resize(dice(b.size() + 1));
            else if (what == 2) b.insert(b.begin() + long(dice(b.size() + 1)), char(dice(256)));
            else if (b.size() > 2) b.insert(dice(b.size()), b.substr(dice(b.size()), dice(12)));
        }
        if (read(row.first, b, out)) { ++read_back; if (out != b) { std::printf("DEUX ÉCRITURES %s\n", row.first.c_str()); ++bad; } }
    }
    std::printf("%zu messages témoins, %d lus, %d octets abîmés dont %d encore lisibles, %d écarts\n", rows.size(), good, rounds, read_back, bad);
    return bad || good < 150 || read_back < rounds / 100;
}
