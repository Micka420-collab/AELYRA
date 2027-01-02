// Règles de l'artisanat : recettes, trempe, démontage et ouvrage soigné. Portage de tools/estate/{workshop,forge,careful}.py, avec
// les mêmes nombres, les mêmes refus et les mêmes tirages.
//
// Rien ici ne touche à un sac ni ne sait où l'on se tient : c'est le travail de workshop.cpp. Le client charge le même livre et
// peut donc annoncer un prix, une matière qui manque ou ce que donnera un geste avant que personne n'ait rien payé.
#pragma once
#include <cstdint>
#include <map>
#include <set>
#include <string>
#include <utility>
#include <vector>

#include "combat/json.h"
#include "zone/ledger.h"

namespace aelyra {

// Un ouvrage soigné sur l'établi. Ses matières attendent chez « m:nom » : ni dans le sac, ni détruites.
struct Work {
    std::string recipe;                                        // vide : rien sur l'établi
    int64_t count = 0;                                         // fournées
    int need = 0;                                              // forme qu'il faut pour que l'objet tienne
    int hold = 0, form = 0, care = 0;                          // gestes qui restent, forme et soin déjà donnés
    std::string mood, next, last;                              // humeur du moment, celle d'après, dernier geste
    bool sign = false;                                         // le geste du métier est déjà fait
};

// Ce qu'une personne sait faire de ses mains. Cela s'apprend : rien ne le prend, pas même la mort.
struct Craft {
    std::map<std::string, int64_t> made, fame;                 // métier -> recettes réussies, chefs-d'œuvre
    Work work;
    int64_t day = INT64_MIN;                                   // jour du dernier ouvrage commencé
    int begun = 0;                                             // ouvrages commencés ce jour-là
};

// Le palier suivant d'une pièce et tout ce qu'il demande, à montrer avant de payer.
struct Tempering {
    std::string item, npc, city;                               // pièce obtenue, et qui la trempe
    int tier = 0;
    int64_t fee = 0;
    std::vector<std::pair<std::string, int64_t>> asks;
    bool last = false;                                         // elle ne pourra pas aller plus loin
};

class CraftBook {
public:
    using Pile = std::pair<std::string, int64_t>;              // objet, quantité
    struct Recipe { std::string id, trade, item; int skill = 1; int64_t qty = 1, fee = 0; std::vector<Pile> inputs; };  // qty et fee : par fournée
    struct Tier { std::string city, npc, component; int64_t threads = 0, beats = 0, gold = 0; };                       // gold : par niveau d'objet
    struct Piece { int level = 0, most = 0; int64_t threads = 0; bool kept = false; };                                 // kept : pièce du premier jour
    struct Mood { std::string id; double weight = 0; int form = 0, care = 0; bool restful = false; };                  // restful : peut suivre un repos
    struct Signature { int hold = 0, form = 0, care = 0; bool mood = false, fresh = false; };
    struct Grade { std::string id; int care = 0; int64_t back = 0, practice = 0; };                                    // back : centièmes de matières rendus
    struct City { std::string name, trade; };                                                                          // trade : métier chez lui dans cette ville
    // Ce qu'un geste laisse. `fresh` : l'humeur qui vient est remplacée par une bonne ; `good` : celle d'après sera bonne.
    struct Turn { Work work; bool fresh = false, good = false; };

    static constexpr const char* kThread = "loose_thread";
    static constexpr int64_t kMost = 50;                       // fournées, ou pièces à défaire, en une demande

    // Tables lues : recipes, crafts, equipment, estate, npcs. `kept` : ce que tout le monde reçoit en arrivant.
    bool load(const std::map<std::string, Json>& tables, const std::map<std::string, Item>& items, const std::set<std::string>& kept, std::string& error);

    const Recipe* recipe(const std::string& id) const;
    const std::map<std::string, Recipe>& recipes() const { return recipes_; }
    const std::map<std::string, Signature>& trades() const { return signatures_; }
    const std::vector<Mood>& moods() const { return moods_; }
    const std::vector<Grade>& grades() const { return grades_; }  // du plus simple au plus beau
    std::vector<std::string> names() const;                    // tous les identifiants propres au livre
    const City* city(const std::string& zone) const;           // nul hors des villes
    const Mood* mood(const std::string& id) const;             // nul si elle n'existe pas

    // Niveau de métier : 1 au départ, puis un niveau à 5, 20, 45, 80 recettes.
    static int skill(const Craft& craft, const std::string& trade);

    // -- tremper et défaire. Les refus peuvent être montrés au joueur.
    bool step(const std::string& item, Tempering& out, std::string& error) const;
    int64_t threads(const std::string& item, std::string& error) const;  // fils rendus par une pièce ; 0 si elle ne se défait pas

    // -- ouvrage soigné
    int hold(const Craft& craft, const Recipe& recipe, const std::string& zone) const;  // gestes que l'on aura
    int left(const Craft& craft, int64_t day) const;           // ouvrages que l'on peut encore commencer ce jour-là
    Work open(const Craft& craft, const Recipe& recipe, int64_t count, const std::string& zone) const;  // sans ses humeurs
    // Un geste, hasard mis à part. Faux si ce geste n'existe pas ou ne se fait plus.
    bool gesture(const Work& work, const std::string& act, Turn& out, std::string& error) const;
    const Mood& draw(double roll, bool restful = false) const;  // roll : au hasard, de 0 à 1 exclu
    const Grade& grade(const Work& work) const;
    bool master(const Grade& grade) const { return &grade == &grades_.back(); }
    // Ce que l'ouvrage rend : l'objet, déjà trempé une fois si c'est une pièce de maître, et les matières gardées.
    Pile yield(const Work& work, std::vector<Pile>& back) const;
    int64_t batches() const { return batch_; }

private:
    std::map<std::string, Recipe> recipes_;
    std::map<std::string, Piece> pieces_;
    std::vector<Tier> tiers_;
    std::vector<std::pair<int, std::string>> beats_;           // niveau d'objet jusqu'où ce battement sert
    int64_t tempered_back_ = 0;
    std::vector<Mood> moods_;
    std::map<std::string, Signature> signatures_;
    std::vector<Grade> grades_;
    std::vector<int> forms_, steady_;                          // forme à atteindre par niveau de recette ; métiers qui donnent un geste de plus
    std::set<std::string> never_back_;
    std::map<std::string, City> cities_;                       // par identifiant de ville
    std::map<std::string, std::string> town_;                  // zone -> ville
    int per_day_ = 0, hold_ = 0, hold_max_ = 0, again_ = 0;
    int64_t batch_ = 0;
};

}  // namespace aelyra
