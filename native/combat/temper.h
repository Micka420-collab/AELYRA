// La trempe, lue dans l'identifiant : « phoenix_saber_t2 » est un Sabre du Phénix trempé deux fois.
// Même règle que tools/combat/temper.py ; les nombres viennent de `temper` dans equipment.json.
#pragma once
#include <string>
#include <utility>

#include "json.h"

namespace aelyra {

// Pièce d'origine et nombre de trempes. Zéro pour tout ce qui n'en porte pas la marque.
inline std::pair<std::string, int> untemper(const std::string& id) {
    const size_t n = id.size();
    const bool marked = n > 3 && id[n - 3] == '_' && id[n - 2] == 't' && id[n - 1] >= '1' && id[n - 1] <= '9';
    return marked ? std::make_pair(id.substr(0, n - 3), id[n - 1] - '0') : std::make_pair(id, 0);
}

// Trempes qu'une pièce de cette rareté supporte.
inline int temper_most(const Json& equipment, const std::string& rarity) { return int(equipment["temper"]["max_tier"][rarity].num()); }

inline double temper_gain(const Json& equipment, int tier) { return 1 + equipment["temper"]["per_tier"].num() * tier; }

}  // namespace aelyra
