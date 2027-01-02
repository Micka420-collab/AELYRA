// Ce que tous les écrans savent des objets et des lieux : noms, rareté, icône. Lu une fois au chargement.
#pragma once
#include <map>
#include <string>
#include <utility>
#include <vector>

#include "../combat/json.h"
#include "../combat/pattern.h"

namespace aelyra::ui {

struct ItemInfo {
    std::string id, name, category, rarity = "common", slot, class_id;
    int min_level = 1, stack = 1, item_level = 0;
    long long price = 0;            // valeur de référence chez les marchands
    long long tempered = 0;         // or versé aux maîtres qui l'ont trempée
    bool tradable = false, at_risk = false, meal = false;
    std::vector<std::pair<std::string, std::string>> facts;   // lignes toutes prêtes : « Durée », « 20 min »
};

// Relevé d'une carte : passe des mètres du monde aux points de l'image affichée.
struct MapInfo {
    std::string image;
    double m[6] = {0, 0, 0, 0, 0, 0};   // u = m0 x + m1 y + m2, v = m3 x + m4 y + m5, entre 0 et 1
    double meters = 0;                  // largeur représentée le long de x, pour l'échelle
    bool known = false;
};

// Arbre de compétences d'une école d'arme, tel qu'il se lit. Ce qui ouvre un point est la règle du serveur : ../combat/pattern.h.
struct TalentNode : Pattern::Node { std::string name, sign; std::vector<std::string> ranks; };   // sign : « Coeur » pour UI/Signe_Coeur ; ranks : une phrase entière par rang
struct TalentTree {
    static constexpr int kBranches = 3, kPoints = 33, kAdvices = 6;   // les cinq arbres ont la même forme : tools/interface/trame.py dit où pend chaque point
    struct Branch { std::string name, text; };
    struct Advice { std::string name, text; std::vector<int> path; };                            // path : le point à coudre à chaque niveau gagné, dans l'ordre
    std::string class_id;
    std::vector<Branch> branches;
    std::vector<TalentNode> nodes;
    std::vector<Advice> advices;
};

struct Catalog {
    std::map<std::string, ItemInfo> items;
    std::map<std::string, std::string> zones, npcs, rarities, categories, classes;
    std::map<std::string, MapInfo> maps;
    Pattern pattern;                    // règles communes aux cinq arbres
    std::vector<TalentTree> talents;    // un arbre par école, dans l'ordre du jeu

    const ItemInfo& item(const std::string& id) const;
    std::string zone(const std::string& id) const { return look(zones, id); }
    std::string npc(const std::string& id) const { return look(npcs, id); }
    std::string rarity(const std::string& id) const { return look(rarities, id); }
    std::string category(const std::string& id) const { return look(categories, id); }
    std::string class_name(const std::string& id) const { return look(classes, id); }

    // {items:[…], zones, npcs, rarities, categories, classes : {id:nom}, maps:{zone:{image,m:[6],meters}}, talents:{rules, trees:{classe:…}}}
    bool load(const Json& data, std::string& error);

private:
    static std::string look(const std::map<std::string, std::string>& table, const std::string& id) {
        auto it = table.find(id);
        return it == table.end() ? "" : it->second;
    }
};

std::string icon(const std::string& item);     // « Icones/jade_shard »

}  // namespace aelyra::ui
