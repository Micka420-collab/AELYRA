// Butin personnel tiré par le serveur. Portage de tools/combat/loot.py, avec les mêmes tirages dans le même ordre.
#pragma once
#include <cstdint>
#include <map>
#include <string>
#include <utility>
#include <vector>

#include "combat/combat.h"

namespace aelyra {

struct Loot { int64_t gold = 0; std::vector<std::pair<std::string, int64_t>> items; };

struct Variant { std::string id; double weight = 0, loot_mult = 1; };

struct Age { std::string id; double weight = 0, power_mult = 1, loot_mult = 1, gold_mult = 1; int hostile_from = 1, level = 0; };

class LootBook {
public:
    // Tables lues : loot_tables, equipment, classes, creature_combat, creatures, items.
    bool load(const std::map<std::string, Json>& tables, std::string& error);

    struct Entry { std::string item, class_id; double weight = 0; int64_t min = 1, max = 1; };  // class_id vide : utile à tous
    struct Roll { std::string id; double chance = 0; std::vector<Entry> entries; };
    struct Table { std::string id, pity_roll; int64_t gold_min = 0, gold_max = 0; int pity_after = -1; std::vector<Roll> rolls; };

    std::map<std::string, Table> tables;                 // par créature
    std::map<std::string, std::vector<Variant>> variants;
    std::map<std::string, bool> classes;
    std::vector<Age> ages;
    struct Kin { bool boss = false, hostile = false; int level = 1; };
    std::map<std::string, Kin> kin;                      // de quoi tirer un âge
    double smart = 0;                                    // chance de ne tirer que parmi ce que sa classe peut porter

    std::string pick_variant(Rng& rng, const std::string& creature) const;
    // Un boss est toujours adulte, et rien de trop gros n'attaque une personne qui débute. `level` : 0 pour celui de l'espèce.
    // `weights` : âge -> poids, pour la nuit ou un lieu ; un âge absent garde le sien, et un poids nul l'écarte.
    std::string pick_age(Rng& rng, const std::string& creature, int level = 0, const std::map<std::string, double>& weights = {}) const;
    const Age* age(const std::string& id) const;
    const Variant* variant(const std::string& creature, const std::string& id) const;
};

// Un tirage par personne et par créature vaincue, jamais deux. Après N échecs du palier protégé, le suivant est garanti.
class LootLedger {
public:
    LootLedger(const LootBook& book, Rng& rng) : book_(book), rng_(rng) {}
    // Rejouer la même demande rend le même butin.
    bool claim(const std::string& instance, const std::string& who, const std::string& creature, const std::string& class_id,
               double loot_mult, Loot& out, std::string& error, double gold_mult = 1);
    // La créature a disparu pour de bon et son nom ne resservira jamais : ses reçus ne servent plus à rien.
    void forget(const std::string& instance);
    size_t size() const { return claims_.size(); }

private:
    using Key = std::pair<std::string, std::string>;
    const LootBook& book_;
    Rng& rng_;
    std::map<Key, std::pair<std::string, Loot>> claims_;
    std::map<Key, int> failures_;
};

}  // namespace aelyra
