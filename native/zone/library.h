// Toutes les données de règles, lues une fois au démarrage puis partagées en lecture seule.
//
// Le serveur et le client chargent la même bibliothèque : le serveur pour décider, le client pour afficher un nom,
// une réplique ou une portée sans la faire voyager sur le réseau.
#pragma once
#include <map>
#include <set>
#include <string>
#include <vector>

#include "combat/combat.h"
#include "night/night.h"
#include "story/story.h"
#include "zone/craft.h"
#include "zone/growth.h"
#include "zone/ledger.h"
#include "zone/loot.h"

namespace aelyra {

// Un genre d'objet avec lequel on interagit.
struct Kind { double radius = 0; int priority = 0; std::string prompt; };

struct RealmRules {
    std::map<std::string, Kind> kinds;
    double height = 0, slack = 0, reach_height = 0;
    double door_angle = 0, door_swing = 0, door_hinge = 0, chest_open = 0;
    double talk = 0, npc_turn = 0;
    std::map<std::string, double> sprint;   // par classe ; « default » pour les autres
    double sprint_combat = 1, combat = 0, jump = 0, return_mult = 1, return_timeout = 0;
    double rest_after = 0, rest_ratio = 0, rise_wait = 0, rise_auto = 0, rise_ratio = 1;
    double corpse = 0, remains_hold = 0, share = 0, respawn = 0, wake = 0, sleep = 0, scan = 1, stuck = 0;
    double requests_per_s = 0, requests_burst = 0;
    int args_max = 0, arg_bytes_max = 0;
    double buffer = 0;                      // avance permise à une technique, en secondes ; 0 : aucune
    double turn = 0;                        // après un coup, temps pendant lequel il garde sa direction quoi que fasse le corps
    double spare = 0;                       // recharge à partir de laquelle un coup qui ne toucherait pas sa cible est refusé
    int64_t chest_stacks = 0;
    int flasks = 0;                         // fioles permises par combat

    double sprint_of(const std::string& class_id) const;
    // Une pente se franchit, un étage non : `rise` mètres de haut pour `flat` mètres à plat.
    bool level(double rise, double flat) const { return (rise < 0 ? -rise : rise) <= reach_height + .5 * flat; }
};

// Bourse de chasse : l'or des créatures sauvages, par jour et par semaine (economy.json).
struct HuntRules {
    double purse = 0, per_level = 0, after = 0, days = 0, tired = 1;  // `after` et `tired` : part d'or et de matières une fois la bourse pleine ou la fatigue venue
    int64_t kills = 0;                      // créatures par jour avant la fatigue
    double known_days = 0, stranger = 1;    // qui n'a rendu aucun service depuis `known_days` n'a droit qu'à la part `stranger`
    int known_below = 0;                    // sauf en dessous de ce niveau
};

// Ce qui se porte à la ceinture et se boit sur la route (combat.json, « potion »). Les effets, eux, vivent dans Combat.
struct BeltRules {
    std::map<std::string, bool> remedy;     // objet de ceinture -> vrai pour un remède, faux pour une fiole
    std::map<std::string, double> every;    // fiole rare -> secondes avant qu'une même personne puisse en reboire
    std::set<std::string> dungeon;          // ne se boit que dans un donjon
    std::map<std::string, std::string> wards;  // garde -> affinité qu'elle adoucit
    double ward_s = 0, ward_taken = 1;      // durée d'une garde, part des dégâts qui passe encore
};

// Tomber (falls.json) : ce qu'on portait reste là-bas, noué dans son manteau. Jamais le niveau, une technique ou l'or.
struct FallRules {
    struct Stake { int from_level = 1; double keep = 0; bool others = false; };   // `keep` : secondes ; `others` : au premier qui le dénoue
    std::map<std::string, Stake> risks;     // danger d'une zone -> ce qu'on y risque ; absent : rien
    std::set<std::string> dangers;          // tous les dangers connus, même sans risque
    std::set<std::string> back;             // raretés qui reviennent à leur propriétaire quand le temps est passé
    std::string seal;                       // objet qui se brise à la place du reste
    int open = 0;                           // baluchons qui attendent une même personne, au plus
    double untie = 0, calm = 0, reach = 0, linger = 0;
};

// Objet posé dans une zone. `key` est son nom stable, le même pour tous les joueurs.
struct Fixture {
    std::string key, kind, npc, zone;
    std::vector<std::string> steps;         // « quête.étape » que ce lieu fait avancer
    std::vector<std::pair<std::string, int64_t>> items;  // genre « loot » : une fois par personne
    int64_t gold = 0;
    double x = 0, y = 0, z = 0, yaw = 0, radius = 0;      // radius 0 : celui du genre
};

struct Camp {
    std::string key, creature, zone;
    double x = 0, y = 0, z = 0, radius = 0, respawn = 0;  // respawn 0 : celui des règles
    int count = 1, level = 0;               // level 0 : celui de la créature
    std::vector<std::string> members = {};  // espèce de chaque bête ; vide : `count` fois `creature`
    // Meute de nuit : elle sort quand la veille l'appelle et marche le long de cette boucle, au lieu de garder un lieu. Sans
    // `members`, elle prend la meute de sa zone dans night.json, dans l'ordre où ses bêtes la rejoignent.
    std::vector<night::Point> loop = {};

    bool prowls() const { return !loop.empty(); }
    const std::string& member(size_t den) const { return den < members.size() ? members[den] : creature; }
};

struct Place {
    std::string id, name;
    double x = 0, y = 0, z = 0, yaw = 0;    // où l'on arrive et où l'on se relève
    std::vector<Fixture> fixtures;
    std::vector<Camp> camps;
};

struct Folk { std::string id, name, zone, role; };
struct Area { std::string id, name, risk; };
struct Species {
    std::string id, name, zone, disposition;
    int level = 1;
    bool boss = false;
    bool hunts() const { return !boss && disposition != "neutral"; }  // la nuit ne change ni les bêtes paisibles ni les boss
};

class Library {
public:
    // Noms des tables à fournir, sans extension. Les scripts de quêtes s'y ajoutent : « quest_scripts/<chapitre> ».
    static const std::vector<const char*>& files();
    bool load(const std::map<std::string, std::string>& tables, std::string& error);

    Reference reference;
    StoryBook story;
    LootBook loot;
    CraftBook crafts;
    night::Night nights;
    RealmRules rules;
    HuntRules hunt;
    GrowthBook growth;
    BeltRules belt;
    FallRules falls;
    std::map<std::string, Item> items;
    std::map<std::string, Folk> folk;
    std::map<std::string, Area> zones;
    std::map<std::string, Species> creatures;
    std::map<std::string, std::string> slots;                         // objet porté -> emplacement
    std::map<std::string, std::string> wearer;                        // objet porté -> classe, vide pour toutes
    std::map<std::string, std::map<std::string, std::string>> starters;  // classe -> emplacement -> objet de départ
    std::map<std::string, std::string> voies;                         // nom de l'histoire (« Kwang ») -> identifiant du combat (« kwang »)
    std::vector<Place> places;
    std::set<std::string> innate;                                     // techniques des voies : ni rang ni mutation
    std::string potion;                                               // fiole de qui n'a rien choisi
    int64_t starting_gold = 0, respec_gold = 0;                      // respec_gold : par niveau
    std::vector<int64_t> rank_gold;                                   // prix pour atteindre chaque rang

    const Place* place(const std::string& id) const;
    // Vérifie un objet posé par une carte : mêmes contrôles que pour places.json.
    bool valid(const Fixture& f, std::string& error) const;
    bool valid(const Camp& c, std::string& error) const;
    Camp whole(Camp c) const;                                         // la même, avec les valeurs que les règles complètent
    double radius(const Fixture& f) const;
};

}  // namespace aelyra
