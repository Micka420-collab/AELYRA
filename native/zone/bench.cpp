// Mesure un pas de zone sous charge.   bench <design/data> [joueurs] [créatures] [secondes] [nuit]
// Tous les joueurs se battent sans arrêt au même endroit de la carte : c'est le pire cas, pas une soirée ordinaire.
// « nuit » : les camps deviennent des meutes qui marchent et s'appellent, à l'heure la plus dure de la zone la plus dure.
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
    const bool dark = argc > 5 && std::string(argv[5]) == "nuit";
    Library lib;
    std::string error;
    if (!lib.load(read_tables(argv[1]), error)) { std::printf("%s\n", error.c_str()); return 1; }
    Realm realm(lib, 1);
    const int size = dark ? int(lib.nights.formation.size()) : 10, camps = std::max(1, beasts / size);
    if (dark) realm.epoch = (1000 * double(life::kDay) + 23.5 * double(life::kHour)) / 1000;
    for (int i = 0; i < camps; ++i) {
        Camp c;
        c.key = "camp" + std::to_string(i);
        if (dark) {
            const double x = 1.5 * (i % 7), y = 1.5 * (i / 7 % 7);
            c.zone = "suture_border";
            c.level = 1;
            c.loop = {{x, y, 0}, {x + 22, y, 0}, {x + 22, y + 22, 0}, {x, y + 22, 0}};
            if (!realm.add(c, error)) { std::printf("%s\n", error.c_str()); return 1; }
            continue;
        }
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
    if (dark) {  // quatre guetteurs réveillent les meutes de loin : aucune bête ne sort sous les yeux de quelqu'un
        for (const Spot& at : {Spot{-45, 15, 0}, Spot{75, 15, 0}, Spot{15, -45, 0}, Spot{15, 75, 0}}) team.push_back(realm.join({"g" + std::to_string(team.size()), "", classes[0], "Kwang", 1}, at, false, error));
        for (int n = 0; n < 3 * lib.reference.rules.tick_hz; ++n) realm.step();
        for (Id scout : team) realm.leave(scout);
        team.clear();
        realm.notes.clear();
    }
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
                players, camps * size, int(alive), int(cost.size()), int(hits), at(.5), at(.95), at(.99), cost.back());
    return at(.95) <= 35 ? 0 : 1;
}
