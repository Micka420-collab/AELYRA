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

class LootBook {
public:
    // Tables lues : loot_tables, equipment, classes, creature_combat, items.
    bool load(const std::map<std::string, Json>& tables, std::string& error);

    struct Entry { std::string item, class_id; double weight = 0; int64_t min = 1, max = 1; };  // class_id vide : utile à tous
    struct Roll { std::string id; double chance = 0; std::vector<Entry> entries; };
    struct Table { std::string id, pity_roll; int64_t gold_min = 0, gold_max = 0; int pity_after = -1; std::vector<Roll> rolls; };

    std::map<std::string, Table> tables;                 // par créature
    std::map<std::string, std::vector<Variant>> variants;
    std::map<std::string, bool> classes;
    double smart = 0;                                    // chance de ne tirer que parmi ce que sa classe peut porter

    std::string pick_variant(Rng& rng, const std::string& creature) const;
    const Variant* variant(const std::string& creature, const std::string& id) const;
};

// Un tirage par personne et par créature vaincue, jamais deux. Après N échecs du palier protégé, le suivant est garanti.
class LootLedger {
public:
    LootLedger(const LootBook& book, Rng& rng) : book_(book), rng_(rng) {}
    // Rejouer la même demande rend le même butin.
    bool claim(const std::string& instance, const std::string& who, const std::string& creature, const std::string& class_id,
               double loot_mult, Loot& out, std::string& error);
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
