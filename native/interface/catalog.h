// Ce que tous les écrans savent des objets et des lieux : noms, rareté, icône. Lu une fois au chargement.
#pragma once
#include <map>
#include <string>
#include <utility>
#include <vector>

#include "../combat/json.h"

namespace aelyra::ui {

struct ItemInfo {
    std::string id, name, category, rarity = "common", slot, class_id;
    int min_level = 1, stack = 1, item_level = 0;
    long long price = 0;            // valeur de référence chez les marchands
    long long tempered = 0;         // or versé aux maîtres qui l'ont trempée
    bool tradable = false, at_risk = false, meal = false;
    std::vector<std::pair<std::string, std::string>> facts;   // lignes toutes prêtes : « Durée », « 20 min »
    std::string text, origin;                                 // ce qu'il fait, en une phrase ; où trouver cette matière, une phrase par ligne
    std::string made;                                         // la recette qui en fabrique, vide si aucune
    std::vector<std::string> serves;                          // ce que l'on fabrique avec lui, du plus facile au plus difficile
};

// Relevé d'une carte : passe des mètres du monde aux points de l'image affichée.
struct MapInfo {
    std::string image;
    double m[6] = {0, 0, 0, 0, 0, 0};   // u = m0 x + m1 y + m2, v = m3 x + m4 y + m5, entre 0 et 1
    double meters = 0;                  // largeur représentée le long de x, pour l'échelle
    bool known = false;
};

struct Catalog {
    std::map<std::string, ItemInfo> items;
    std::map<std::string, std::string> zones, npcs, rarities, categories, classes;
    std::map<std::string, MapInfo> maps;

    const ItemInfo& item(const std::string& id) const;
    std::string zone(const std::string& id) const { return look(zones, id); }
    std::string npc(const std::string& id) const { return look(npcs, id); }
    std::string rarity(const std::string& id) const { return look(rarities, id); }
    std::string category(const std::string& id) const { return look(categories, id); }
    std::string class_name(const std::string& id) const { return look(classes, id); }

    // {items:[…], zones, npcs, rarities, categories, classes : {id:nom}, maps:{zone:{image,m:[6],meters}}}
    bool load(const Json& data, std::string& error);

private:
    static std::string look(const std::map<std::string, std::string>& table, const std::string& id) {
        auto it = table.find(id);
        return it == table.end() ? "" : it->second;
    }
};

std::string icon(const std::string& item);     // « Icones/jade_shard »
std::string told(const ItemInfo& item);        // sa phrase, puis d'où il vient

}  // namespace aelyra::ui
