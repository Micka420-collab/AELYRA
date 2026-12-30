// Mesure un pas de zone sous charge.   bench <design/data> [joueurs] [créatures] [secondes]
// Tous les joueurs se battent sans arrêt au même endroit de la carte : c'est le pire cas, pas une soirée ordinaire.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>

#include "zone/realm.h"
#include "zone/tables.h"

using namespace aelyra;

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    const int players = argc > 2 ? std::atoi(argv[2]) : 100, beasts = argc > 3 ? std::atoi(argv[3]) : 300, seconds = argc > 4 ? std::atoi(argv[4]) : 60;
    Library lib;
    std::string error;
    if (!lib.load(read_tables(argv[1]), error)) { std::printf("%s\n", error.c_str()); return 1; }
    Realm realm(lib, 1);
    const int camps = std::max(1, beasts / 10);
    for (int i = 0; i < camps; ++i) {
        Camp c;
        c.key = "camp" + std::to_string(i);
        c.creature = i % 3 ? "keel_crab" : "veil_moth";
        if (!lib.creatures.count(c.creature)) c.creature = "keel_crab";
        c.zone = lib.creatures.at(c.creature).zone;
        c.x = 14.0 * (i % 6);
        c.y = 14.0 * (i / 6);
        c.radius = 5;
        c.count = 10;
        c.respawn = 5;
        if (!realm.add(c, error)) { std::printf("%s\n", error.c_str()); return 1; }
    }
    std::vector<Id> team;
    std::vector<std::string> classes;
    for (auto& s : lib.starters) classes.push_back(s.first);
    for (int i = 0; i < players; ++i) {
        const Id id = realm.join({"p" + std::to_string(i), "", classes[size_t(i) % classes.size()], "Kwang", 1}, {14.0 * (i % 6), 14.0 * (i / 6 % 5) + i % 4, 0}, false, error);
        if (!id) { std::printf("%s\n", error.c_str()); return 1; }
        team.push_back(id);
    }
    std::vector<double> cost;
    size_t hits = 0, alive = 0;
    for (int n = 0; n < seconds * lib.reference.rules.tick_hz; ++n) {
        const auto start = std::chrono::steady_clock::now();
        for (size_t i = 0; i < team.size(); ++i) {
            const Id id = team[i];
            const Unit* u = realm.unit(id);
            if (!u || !u->alive) { if (u) realm.request(id, "rise", {}); continue; }
            if ((size_t(n) + i) % 4) continue;  // un joueur agit au plus cinq fois par seconde
            const Spot me = realm.body(id)->at;
            Id prey = 0;
            double best = 1e9;
            for (auto& b : realm.bodies()) {
                if (b.second.kin != Kin::Beast || !b.second.uid) continue;
                const double d = std::hypot(b.second.at.x - me.x, b.second.at.y - me.y);
                if (d < best) { best = d; prey = b.first; }
            }
            if (!prey) continue;
            const Spot it = realm.body(prey)->at;
            realm.walk(id, best > 1.5 ? it.x - me.x : 0, best > 1.5 ? it.y - me.y : 0);
            for (auto& ab : u->stats.abilities) if (realm.cast(id, ab.id, prey).ok) break;
        }
        realm.step();
        cost.push_back(std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count());
        for (auto& e : realm.notes) hits += e.kind == "damage";
        alive = std::max(alive, realm.bodies().size());
        realm.notes.clear();
    }
    std::sort(cost.begin(), cost.end());
    const auto at = [&](double q) { return cost[size_t(q * double(cost.size() - 1))]; };
    std::printf("%d joueurs, %d creatures (%d corps au plus), %d pas, %d coups : mediane %.2f ms, p95 %.2f ms, p99 %.2f ms, pire %.2f ms\n",
                players, camps * 10, int(alive), int(cost.size()), int(hits), at(.5), at(.95), at(.99), cost.back());
    return at(.95) <= 35 ? 0 : 1;
}
