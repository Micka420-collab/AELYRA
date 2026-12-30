// Vérifie que le portage C++ rejoue les traces de la référence Python.
//   trace_test <design/data> <tests/combat/traces.json>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <iterator>

#include "combat.h"

using namespace aelyra;

static std::string slurp(const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
}

static int failures = 0;
static void expect(bool ok, const std::string& what) {
    if (!ok && ++failures <= 20) std::printf("ECHEC %s\n", what.c_str());
}

static Build read_build(const Json& j) {
    Build b;
    b.class_id = j["class_id"].str();
    b.voie = j["voie"].str();
    b.level = int(j["level"].num());
    for (auto& g : j["gear"].fields) b.gear[g.first] = g.second.str();
    for (auto& r : j["ranks"].fields) b.ranks[r.first] = int(r.second.num());
    for (auto& m : j["mutations"].fields) b.mutations[m.first] = m.second.str();
    return b;
}

static void replay(const Reference& ref, const Json& trace, double tolerance) {
    const std::string id = trace["id"].str();
    std::string error;
    Combat fight(ref, uint32_t(trace["seed"].num()), trace["arena"].num());
    if (trace["versus"].str() == "all") fight.versus = [](int, int) { return true; };
    int i = 0;
    for (auto& b : trace["builds"].items) {
        Stats s;
        if (!ref.character(read_build(b), s, error)) return expect(false, id + " " + error);
        fight.add_player(s, -6, 2 * i++);
    }
    i = 0;
    for (auto& row : trace["spawn"].items) {
        for (int k = 0; k < int(row.items[1].num()); ++k) {
            Stats s;
            if (!ref.creature(row.items[0].str(), "base", 0, 1, 1, s, error)) return expect(false, id + " " + error);
            fight.add_creature(s, 3, 2 * i++);
        }
    }
    const auto& log = trace["intents"].items;
    const auto& states = trace["states"].items;
    size_t at = 0;
    double worst = 0;
    int before = failures;
    for (int n = 0; n < int(trace["seconds"].num()) * ref.rules.tick_hz && failures == before; ++n) {
        for (; at < log.size() && int(log[at].items[0].num()) == fight.tick; ++at) {
            const std::string& op = log[at].items[1].str();
            const auto& a = log[at].items[2].items;
            int uid = int(a[0].num());
            if (op == "move") fight.move(uid, a[1].num(), a[2].num());
            else if (op == "dodge") fight.dodge(uid, a[1].num(), a[2].num());
            else if (op == "potion") fight.potion(uid);
            else {
                std::pair<double, double> p;
                bool has = a.size() > 3 && a[3].kind == Json::Array;
                if (has) p = {a[3].items[0].num(), a[3].items[1].num()};
                fight.cast(uid, a[1].str(), a.size() > 2 ? int(a[2].num()) : 0, has ? &p : nullptr);
            }
        }
        fight.step();
        fight.events.clear();
        if (fight.tick % 20) continue;
        const auto& want = states[size_t(fight.tick / 20 - 1)].items;
        std::string when = id + " à " + std::to_string(fight.tick / 20) + " s";
        expect(want.size() == fight.units.size() + 1, when + " : nombre d'unités");
        if (want.size() != fight.units.size() + 1) break;
        for (size_t k = 0; k < fight.units.size(); ++k) {
            const Unit& u = *fight.units[k];
            const auto& w = want[k].items;
            double gap = std::max(std::max(std::fabs(u.x - w[2].num()), std::fabs(u.y - w[3].num())), std::fabs(u.hp - w[4].num()));
            worst = std::max(worst, gap);
            expect(u.alive == w[1].truthy() && gap <= tolerance && u.gauge == int(w[5].num()), when + " : unité " + std::to_string(u.uid));
        }
        expect(fight.rng.state == uint32_t(want.back().num()), when + " : suite aléatoire");
    }
    if (failures == before) std::printf("OK %s, %zu intentions, écart maximal %.5f\n", id.c_str(), log.size(), worst);
}

static void refusals(const Reference& ref) {
    Stats s;
    std::string error;
    auto refuse = [&](const char* what, Build b) { expect(!ref.character(b, s, error), std::string("construction acceptée : ") + what); };
    refuse("classe", {"paladin", "", 1, {}, {}, {}});
    refuse("voie", {"blade", "Administrateur", 1, {}, {}, {}});
    refuse("niveau", {"blade", "", 61, {}, {}, {}});
    refuse("arme d'une autre classe", {"blade", "", 9, {{"weapon", "strata_axe"}}, {}, {}});
    refuse("arme trop haute", {"blade", "", 5, {{"weapon", "thirteenth_stitch"}}, {}, {}});
    refuse("points", {"blade", "", 2, {}, {}, {{"ab_sword_1", 5}}});
    refuse("mutation", {"blade", "", 9, {}, {{"ab_sword_1", "ab_sword_2_a"}}, {{"ab_sword_1", 3}}});
    refuse("technique future", {"blade", "", 5, {}, {}, {{"ab_sword_8", 2}}});

    expect(ref.character({"blade", "kwang", 5, {}, {}, {}}, s, error), error);
    Combat f(ref, 1);
    int p = f.add_player(s, 0, 0).uid;
    Stats m;
    expect(ref.creature("keel_crab", "pearl", 0, 1, 1, m, error), error);
    int c = f.add_creature(m, 2, 0).uid;
    double nan = std::nan(""), inf = HUGE_VAL;
    expect(!f.move(p, nan, 0).ok && !f.move(p, 0, inf).ok && !f.dodge(p, 1e300, 0).ok, "nombre invalide accepté");
    f.step();
    std::pair<double, double> bad(nan, 0);
    expect(!f.cast(p, "ab_sword_1", 0, &bad).ok, "visée invalide acceptée");
    expect(!f.cast(c, "ca_crab_pinch", p).ok && !f.move(99, 1, 0).ok && !f.move(-1, 1, 0).ok, "unité étrangère pilotée");
    expect(!f.cast(p, "ab_axe_1", c).ok && !f.cast(p, "ab_sword_5", 99).ok, "technique ou cible invalide acceptée");
    f.step();
    int accepted = 0;
    for (int i = 0; i < 50; ++i) accepted += f.move(p, 1, 0).ok;
    expect(accepted == 8, "avalanche d'intentions");

    Json j;
    for (const char* text : {"{", "[1,", "{\"a\":}", "\"abc", "[1]x", "{\"a\" 1}", "nul", ""}) expect(!JsonReader::parse(text, j = Json()), std::string("JSON accepté : ") + text);
    expect(!JsonReader::parse(std::string(5000, '['), j = Json()), "profondeur JSON");
    if (!failures) std::printf("OK refus\n");
}

int main(int argc, char** argv) {
    if (argc != 3) { std::printf("usage : trace_test <design/data> <traces.json>\n"); return 2; }
    std::map<std::string, std::string> tables;
    for (const char* n : {"items", "abilities", "creatures", "classes", "equipment", "creature_combat", "combat"}) tables[n] = slurp(std::string(argv[1]) + "/" + n + ".json");
    Reference ref;
    std::string error;
    if (!ref.load(tables, error)) { std::printf("ECHEC %s\n", error.c_str()); return 1; }
    Json traces;
    if (!JsonReader::parse(slurp(argv[2]), traces) || traces["traces"].items.empty()) { std::printf("ECHEC lecture des traces\n"); return 1; }
    for (auto& t : traces["traces"].items) replay(ref, t, traces["tolerance"].num());
    refusals(ref);
    if (failures) { std::printf("%d échec(s)\n", failures); return 1; }
    return 0;
}
