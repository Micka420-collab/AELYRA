// Les gens : leurs métiers (design/data/life_trades.json), leur maison, leur caractère, leurs amis. Une population se tire d'une
// graine publique : le serveur et chaque joueur obtiennent les mêmes voisins sans rien s'envoyer.
#pragma once
#include "clock.h"
#include "plan.h"

namespace aelyra::life {

// Où aller : une sorte d'endroit, précisée par une étiquette (« sails|weaving ») ; `counter` désigne les guichets d'une ville.
struct Where { Kind kind = Kind::Circle; std::vector<std::string> tags; bool counter = false; };
enum class Pick : uint8_t { Post, Near, Next, Any, Site };  // son poste ; au plus près ; à la suite, en tournée ; au hasard ; le chantier du jour
struct Step { Where at; int8_t role = -1; Pick pick = Pick::Near; int16_t act = 0, then = -1, hold = -1; int32_t lo = 0, hi = 0; };  // lo, hi : millisecondes
enum class Block : uint8_t { Sleep, Home, Meal, Free, Away, School, Play, Work, Prowl };
struct Hour { Ms at = 0; Block act = Block::Sleep; int cycle = 0; };  // depuis minuit ; au-delà de 24 h, c'est la même nuit
struct Want { std::string kind; bool counted = false; Where per; double each = 0; int top = 0; };
struct Trade {
    std::string id, m, f, wear, hat, tint;
    std::vector<Want> want;
    std::vector<std::pair<std::string, int>> filler;       // ceux que rien n'attend : un poids par sorte de lieu
    Where post;
    bool keep = false;                                     // le poste est derrière un comptoir ou à une porte, à lui seul
    bool goods = false, night = false, brave = false, crew = false, child = false, elder = false, animal = false, stout = false, prompt = false, guest = false;
    std::vector<Hour> day;
    std::vector<std::vector<Step>> cycles;
};
struct Fun {                                               // un loisir
    std::string id;
    Where at;
    int8_t role = -1;
    int16_t act = 0, hold = -1, then = -1;
    int32_t lo = 0, hi = 0;
    int base = 0, elder = 0, from = 0, until = 24;         // heures
    std::vector<int> like;                                 // par caractère
    bool dry = false, friends = false, adult = false, child = false, open = false, inside = false, friend_home = false, own_home = false, feast = false;
};
struct Habit { Ms from = 0, until = 0; Step step; std::string text; };  // ce qu'un personnage fait chaque jour à cette heure-là
struct Named { std::string who, place, trade, temper; bool fixed = false; int age = 1, fem = 0; std::vector<Habit> habits; };  // un personnage de l'histoire qui vit ici

struct Trades {
    std::vector<std::string> gestures, props, tempers, accessories;
    std::vector<Trade> trades;
    std::vector<Fun> fun;
    std::vector<Named> named;
    std::string error;
    // Gestes que le moteur emploie de lui-même.
    int idle = 0, sleep = 0, rest = 0, cook = 0, eat = 0, hide = 0, stand = 0, shelter = 0, talk = 0, listen = 0, sit = 0, learn = 0, light = 0, snuff = 0, lean = 0, hammer = 0, lance = 0, bread = 0, mug = 0;

    bool load(const Json& trades_table, const Json& people_table);
    int trade(const std::string& id) const;
    int gesture(const std::string& id) const;
    int prop(const std::string& id) const;
};

enum class Age : uint8_t { Child, Adult, Elder, Animal };
struct Person {
    uint32_t key = 0;                                      // stable d'un jour à l'autre
    int16_t trade = 0, temper = 0, accessory = 0;
    Age age = Age::Adult;
    bool fem = false, fixed = false;
    int32_t home = 0, post = -1, family = 0;               // des endroits du plan ; la famille
    int16_t post_slot = -1, rank = 0, ranks = 1;           // rang dans le métier, pour se partager une tournée
    int32_t pace = 1400;                                   // millimètres par seconde
    int32_t friends[3] = {-1, -1, -1};
    int32_t twin = -1;                                     // à Aumelin, on ne marche qu'à deux : celui que l'on suit
    int32_t guest = -1;                                    // le fait qui l'amène, pour un voyageur
    uint64_t look = 0;
    std::string who;                                       // identifiant de npcs.json, vide pour un habitant
};
struct Folk {
    std::vector<Person> people;
    int32_t base = 0;                                      // les premiers ne changent jamais de rang ; les nouveaux venus suivent
    int32_t families = 0;
};
struct PlaceRow { std::string id, kind, custom; int dense = 2, people_max = 150; };

bool matches(const Plan& plan, int spot, const Where& w);
// `built` : les terrains déjà bâtis. Une maison neuve amène une famille ; un étal neuf donne un métier à qui n'en avait pas.
bool settle(const Plan& plan, const Trades& trades, const PlaceRow& place, uint64_t seed, const std::vector<int32_t>& built, Folk& out, std::string& error);

}  // namespace aelyra::life
