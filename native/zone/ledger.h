// Grand livre : or et objets, jamais en double. Portage de la partie « mouvements » de tools/estate/world.py.
//
// Un porteur est une chaîne, avec les mêmes préfixes que la référence : « c:nom » pour le sac d'un personnage,
// « b:c:nom » pour son compte, « v:id » pour un coffre. S'y ajoute « w:nom » pour l'équipement porté. Une chaîne
// vide désigne le monde : création ou destruction. Tout est en mémoire, rien n'est écrit sur disque.
#pragma once
#include <cstdint>
#include <deque>
#include <functional>
#include <map>
#include <string>
#include <utility>
#include <vector>

#include "combat/json.h"

namespace aelyra {

struct Item {
    std::string id, name, category, rarity;
    int min_level = 1;
    int64_t stack = 1;
    bool tradable = true;
    bool falls = false;                     // quitte qui tombe en zone dangereuse : voir FallRules
};

// `item` vide : de l'or.
struct Transfer { std::string from, to, item; int64_t amount = 0; std::string why; };

class Ledger {
public:
    static constexpr int64_t kMaxAmount = 1000000000;

    explicit Ledger(const std::map<std::string, Item>& items) : items_(items) {}

    // Tout passe ou rien ne change. `error` peut être montré au joueur.
    bool apply(const std::vector<Transfer>& moves, std::string& error);

    int64_t gold(const std::string& holder) const;
    int64_t count(const std::string& holder, const std::string& item) const;
    std::map<std::string, int64_t> content(const std::string& holder) const;
    int64_t piles(const std::string& holder) const;  // places occupées, selon la taille de pile de chaque objet
    // Invariants du livre. Vide si tout est juste.
    std::vector<std::string> audit() const;

    double now = 0;                                   // heures, posé par l'hôte
    std::deque<std::pair<double, Transfer>> log;      // dernières lignes seulement
    size_t keep = 4096;
    std::function<void(double, const Transfer&)> journal;  // chaque ligne définitive, pour le journal du serveur

private:
    friend struct RealmProbe;                         // essais seulement : fausser un solde pour voir si audit() le dit
    using Key = std::pair<std::string, std::string>;
    const std::map<std::string, Item>& items_;
    std::map<std::string, int64_t> gold_, made_;      // made_ : objets créés moins détruits
    std::map<Key, int64_t> held_;
    int64_t minted_ = 0;                              // or créé moins détruit

    bool one(const Transfer& t, std::string& error);
    void shift(const Transfer& t, int64_t amount);
};

}  // namespace aelyra
