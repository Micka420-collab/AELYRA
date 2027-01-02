// Rejoue tests/night/traces.json : la nuit en C++ doit répondre comme tools/night/rules.py, et refuser les mêmes tables abîmées.
#include <cstdio>

#include "night/night.h"

using namespace aelyra;
using namespace aelyra::night;

namespace {

int failures = 0, checks = 0;

bool slurp(const char* path, Json& out) {
    std::string text;
    FILE* f = std::fopen(path, "rb");
    if (!f) return false;
    char buffer[65536];
    for (size_t n; (n = std::fread(buffer, 1, sizeof buffer, f)) > 0;) text.append(buffer, n);
    std::fclose(f);
    return JsonReader::parse(text, out);
}

void check(bool ok, const char* what, size_t row) {
    ++checks;
    if (!ok && ++failures <= 20) std::printf("RATÉ : %s, ligne %zu\n", what, row);
}
bool near_to(double a, double b) { return std::fabs(a - b) <= 1e-9 * std::max(1.0, std::fabs(b)); }
Ms ms(const Json& j) { return Ms(j.num()); }

// Suit « levels.0.hp » jusqu'au bout, puis change la valeur ou la retire.
void spoil(Json& root, const std::string& path, const Json& value) {
    Json* at = &root;
    for (size_t from = 0;;) {
        const size_t dot = path.find('.', from);
        const std::string key = path.substr(from, dot == std::string::npos ? dot : dot - from);
        if (dot == std::string::npos) {
            if (at->kind == Json::Array) {
                const size_t i = size_t(std::atoi(key.c_str()));
                if (value.kind == Json::Null) at->items.erase(at->items.begin() + int64_t(i)); else at->items[i] = value;
            } else if (value.kind == Json::Null) {
                for (size_t i = 0; i < at->fields.size(); ++i) if (at->fields[i].first == key) { at->fields.erase(at->fields.begin() + int64_t(i)); break; }
            } else {
                at->set(key, value);
            }
            return;
        }
        at = at->kind == Json::Array ? &at->items[size_t(std::atoi(key.c_str()))] : at->find(key);
        from = dot + 1;
    }
}

}  // namespace

int main(int argc, char** argv) {
    Json table, traces;
    if (argc != 3 || !slurp(argv[1], table) || !slurp(argv[2], traces)) { std::fprintf(stderr, "trace_test night.json traces.json\n"); return 2; }
    Night night;
    std::string error;
    if (!night.read(table, error)) { std::printf("table refusée : %s\n", error.c_str()); return 1; }
    const Json &ask = traces["ask"], &answer = traces["answer"];
    auto rows = [&](const char* name) { return std::min(ask[name].items.size(), answer[name].items.size()); };
    for (const char* name : {"times", "prowling", "ranks", "loops", "loot", "sight", "spoiled"}) check(rows(name) > 0 && ask[name].items.size() == answer[name].items.size(), name, 0);

    for (size_t i = 0; i < rows("times"); ++i) {
        const Ms t = ms(ask["times"].items[i]);
        const auto& want = answer["times"].items[i].items;
        check(night.hour(t).id == want[0].str() && night.next(t) == ms(want[1]), "moment de la nuit", i);
        check(Night::night_of(t) == ms(want[2]) && night.nightfall(Night::night_of(t)) == ms(want[3]), "numéro de la nuit", i);
    }
    for (size_t i = 0; i < rows("prowling"); ++i) {
        const auto &q = ask["prowling"].items[i].items, &want = answer["prowling"].items[i].items;
        const uint64_t seed = uint64_t(q[0].num());
        check(night.prowling(seed, q[1].str(), ms(q[2])) == int(want[0].num()), "ce qui rôde", i);
        check(night.moods[size_t(night.mood(seed, q[1].str(), Night::night_of(ms(q[2]))))].id == want[1].str(), "humeur", i);
    }
    for (size_t i = 0; i < rows("ranks"); ++i) {
        const auto &q = ask["ranks"].items[i].items, &want = answer["ranks"].items[i].items;
        std::vector<std::string> keys;
        for (auto& k : q[2].items) keys.push_back(k.str());
        const std::vector<int> ranks = Night::ranks(uint64_t(q[0].num()), ms(q[1]), keys);
        bool same = ranks.size() == want[0].items.size();
        for (size_t k = 0; same && k < ranks.size(); ++k) same = ranks[k] == int(want[0].items[k].num());
        check(same, "rang des meutes", i);
        for (int level = 0; level <= kMost; ++level) {
            int out = 0;
            for (int r : ranks) out += night.out(level, r, int(keys.size()));
            check(out == int(want[1].items[size_t(level)].num()), "meutes dehors", i);
        }
    }
    for (size_t i = 0; i < rows("loops"); ++i) {
        const auto &q = ask["loops"].items[i].items, &want = answer["loops"].items[i].items;
        std::vector<Point> points;
        for (auto& p : q[3].items) points.push_back({p.items[0].num(), p.items[1].num(), p.items[2].num()});
        const Loop loop(points);
        check(near_to(loop.length(), want[0].num()), "longueur d'une boucle", i);
        for (size_t k = 0; k < q[4].items.size(); ++k) {
            const double seconds = q[4].items[k].num();
            const Way way = Night::way(uint64_t(q[0].num()), ms(q[1]), q[2].str(), loop.length());
            const Step s = night.pack_at(uint64_t(q[0].num()), ms(q[1]), q[2].str(), loop, seconds), a = night.station(loop, way, seconds, 1), b = night.station(loop, way, seconds, 11);
            const double got[] = {s.at.x, s.at.y, s.at.z, s.dx, s.dy, a.at.x, a.at.y, a.at.z, a.dx, a.dy, b.at.x, b.at.y, b.at.z, b.dx, b.dy};
            bool same = want[1].items[k].items.size() == sizeof got / sizeof *got;
            for (size_t n = 0; same && n < sizeof got / sizeof *got; ++n) same = near_to(got[n], want[1].items[k].items[n].num());
            check(same, "place d'une meute", i);
        }
    }
    for (size_t i = 0; i < rows("loot"); ++i) {
        const auto& q = ask["loot"].items[i].items;
        check(near_to(night.loot(q[0].num(), int(q[1].num())), answer["loot"].items[i].num()), "butin", i);
    }
    for (size_t i = 0; i < rows("sight"); ++i) {
        const auto& q = ask["sight"].items[i].items;
        check(near_to(night.sight(q[0].num(), q[1].num(), int(q[2].num())), answer["sight"].items[i].num()), "flair", i);
    }
    for (size_t i = 0; i < rows("spoiled"); ++i) {
        const auto& q = ask["spoiled"].items[i].items;
        Json bad = table;
        spoil(bad, q[0].str(), q[1]);
        Night other;
        const bool refused = !other.read(bad, error) && !error.empty();
        if (!refused) std::printf("table abîmée acceptée : %s\n", q[0].str().c_str());
        check(refused, "table abîmée", i);
    }
    std::printf(failures ? "%d réponses fausses sur %d\n" : "OK : %d réponses fausses sur %d.\n", failures, checks);
    return failures ? 1 : 0;
}
