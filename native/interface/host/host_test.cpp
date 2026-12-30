// Compare ce que le jeu donne aux écrans à ce que donnent les règles de référence en Python.
//   host_test <design/data> <cas.json>       cas : python -m tools.interface.hote cas.json
#include <chrono>
#include <cmath>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iterator>

#include "host.h"

using namespace aelyra;
using namespace aelyra::ui;

static std::string slurp(const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
}

static int failures = 0, checks = 0;
static void expect(bool ok, const std::string& what) {
    ++checks;
    if (!ok && ++failures <= 30) std::printf("ÉCHEC %s\n", what.c_str());
}

static void same(const QuestRow& got, const Json& row, const std::string& when) {
    QuestRow want;
    const std::string at = when + " : " + got.id;
    if (!read_quest(row, want)) { expect(false, at + " : cas illisible"); return; }
    expect(got.id == want.id && got.title == want.title && got.tab == want.tab && got.state == want.state, at + " : titre ou état");
    if (got.state == QuestState::Refused) { expect(got.text.empty() && got.steps.empty(), at + " : une quête refusée ne dévoile rien"); return; }
    expect(got.text == want.text, at + " : texte");
    expect(got.reason == want.reason, at + " : raison « " + got.reason + " », attendu « " + want.reason + " »");
    expect(got.zone == want.zone && got.npc == want.npc, at + " : lieu " + got.zone + "/" + got.npc + ", attendu " + want.zone + "/" + want.npc);
    expect(got.gold == want.gold && got.level == want.level && got.group == want.group && got.risk == want.risk && got.unsure == want.unsure, at + " : or, niveau, groupe, risque ou récompense oubliée");
    bool steps = got.steps.size() == want.steps.size();
    for (size_t i = 0; steps && i < got.steps.size(); ++i)
        steps = got.steps[i].text == want.steps[i].text && got.steps[i].done == want.steps[i].done && (got.steps[i].done || (got.steps[i].count == want.steps[i].count && got.steps[i].goal == want.steps[i].goal));
    expect(steps, at + " : étapes");
    bool rewards = got.rewards.size() == want.rewards.size();
    for (size_t i = 0; rewards && i < got.rewards.size(); ++i) rewards = got.rewards[i].item == want.rewards[i].item && got.rewards[i].count == want.rewards[i].count;
    expect(rewards, at + " : récompenses");
}

int main(int argc, char** argv) {
    if (argc < 3) { std::printf("host_test <design/data> <cas.json>\n"); return 2; }
    const std::string data = argv[1];
    std::map<std::string, std::string> tables;
    for (const char* name : Library::files()) tables[name] = slurp(data + "/" + name + ".json");
    std::error_code none;
    for (std::filesystem::directory_iterator it(data + "/quest_scripts", none), end; !none && it != end; it.increment(none))
        if (it->path().extension() == ".json") tables["quest_scripts/" + it->path().stem().string()] = slurp(it->path().string());
    Library rules;
    std::string error;
    Json cases;
    if (!rules.load(tables, error)) { std::printf("règles refusées : %s\n", error.c_str()); return 1; }
    if (!JsonReader::parse(slurp(argv[2]), cases)) { std::printf("cas illisibles\n"); return 2; }

    int number = 0, warned = 0, unsure = 0;
    double slowest = 0;
    for (auto& c : cases["stories"].items) {
        StoryState state;
        StoryWorld world;
        state.voie = c["voie"].str(); state.lean = c["lean"].str(); state.level = int(c["level"].num());
        for (auto& f : c["flags"].items) state.flags.insert(f.str());
        for (auto& f : c["done"].items) state.done.insert(f.str());
        for (auto& [id, a] : c["active"].fields) state.active[id] = {a.items[0].str(), int(a.items[1].num())};
        world.week = int(c["week"].num());
        for (auto& [id, o] : c["outcomes"].fields) world.outcomes[id] = o.str();
        const auto start = std::chrono::steady_clock::now();
        const std::vector<QuestRow> rows = quest_rows(rules, state, world);
        slowest = std::max(slowest, std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count());
        std::map<std::string, const Json*> want;
        for (auto& r : c["rows"].items) want[r["id"].str()] = &r;
        const std::string when = "état " + std::to_string(number++) + " (" + state.voie + ")";
        expect(rows.size() == want.size() && rows.size() > 100, when + " : toutes les quêtes");
        for (auto& r : rows) if (want.count(r.id)) same(r, *want[r.id], when);
        for (auto& r : rows) {                                       // ce que l'écran affirme, vérifié sur les règles elles-mêmes
            const auto zone = rules.zones.find(r.zone);
            const bool loses = zone != rules.zones.end() && (zone->second.risk == "frontier_pve" || zone->second.risk == "opt_in_pvp");
            if (r.state == QuestState::Active || r.state == QuestState::Open) { expect(r.risk || !loses, when + " : " + r.id + " en zone de perte sans avis"); warned += loses; }
            for (auto& s : rules.story.quest(r.id)->steps) {
                if (!s.when.keys.count("voie") && !s.when.keys.count("lean")) continue;
                const std::string goal = rules.story.fill_tokens(s.objective);
                for (auto& seen : r.steps) expect(!seen.done || seen.text != goal, when + " : " + r.id + " coche une étape que l'état ne prouve pas");
            }
            if (r.unsure) ++unsure;
        }
    }
    expect(number > 30 && warned > 100 && unsure > 0, "assez d'états, d'avis et de récompenses oubliées");

    for (auto& c : cases["bodies"].items) {
        Build build;
        build.class_id = c["class"].str(); build.voie = c["voie"].str(); build.level = int(c["level"].num());
        for (auto& [slot, id] : c["gear"].fields) build.gear[slot] = id.str();
        Figures now;
        std::map<std::string, Boost> boosts;
        const std::string when = build.class_id + " niveau " + std::to_string(build.level);
        expect(gear_figures(rules, build, now, boosts, error), when + " : " + error);
        auto near = [](double a, double b) { return std::fabs(a - b) < 1e-4 * std::max(1.0, std::fabs(b)); };
        const Json& f = c["figures"];
        expect(near(now.hp, f["hp"].num()) && near(now.power, f["power"].num()) && near(now.armor, f["armor"].num()) && near(now.speed, f["speed"].num()), when + " : chiffres");
        expect(boosts.size() == c["boosts"].fields.size(), when + " : " + std::to_string(boosts.size()) + " pièces, attendu " + std::to_string(c["boosts"].fields.size()));
        for (auto& [id, b] : c["boosts"].fields)
            expect(boosts.count(id) && near(boosts[id].hp, b["hp"].num()) && near(boosts[id].power, b["power"].num()), when + " : apport de " + id);
    }
    Build wrong;
    wrong.class_id = "inconnue";
    Figures now;
    std::map<std::string, Boost> boosts;
    expect(!gear_figures(rules, wrong, now, boosts, error) && !error.empty(), "une classe inconnue est refusée");
    const Place* place = rules.places.empty() ? nullptr : &rules.places[0];
    expect(place && zone_at(place, place->fixtures[0].x, place->fixtures[0].y) == place->fixtures[0].zone && zone_at(nullptr, 0, 0).empty(), "zone la plus proche");
    expect(safe_zone(rules, "orea_refuge") && !safe_zone(rules, "inconnue"), "zone sûre");
    std::printf("%d vérifications, %d échec(s) ; %d états, journal entier en %.2f ms au plus\n", checks, failures, number, slowest);
    return failures ? 1 : 0;
}
