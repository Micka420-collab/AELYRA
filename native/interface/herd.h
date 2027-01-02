// Livre d'élevage : ce que l'écran des montures sait des animaux, et ce que les règles en disent.
//
// Règles et animaux viennent du serveur et de design/data (mounts.json, breeding.json, food.json). Ces fonctions ne font que
// lire : une jauge à cette heure-ci, une parenté, une chance de robe, la raison qu'aurait le serveur de refuser. Il décide seul.
#pragma once
#include <array>
#include <map>
#include <string>
#include <vector>

#include "catalog.h"

namespace aelyra::ui::herd {                                      // des noms courts, à l’abri de ceux des autres écrans

inline constexpr int kGauges = 4, kAptitudes = 4, kStrains = 6, kForms = 4, kGear = 3;
inline constexpr int kRobes = kStrains * (kStrains + 1) / 2;       // six robes pures et quinze mêlées
enum Gauge : int { kSatiety, kRest, kTrust, kSpark };
inline constexpr const char* kRelay = "relais";                     // où attend un animal sans place : le serveur n'en fait pas un lieu
using Four = std::array<double, 4>;
using Coat = std::array<int, 2>;                                   // rangs des deux souches, de 0 à 5

struct Strain { std::string id, name, color; };
struct Form { std::string id, name, look, perk, item; int aptitude = 0; double bonus = 0; };   // item : l'objet de mue qu'elle demande
struct Family {
    std::string id, name, perk, product;
    bool rides = false;
    int places = 1, litters = 0;
    double growth = 0, gestation = 0, every = 1, store = 0, speed = 1, breath = 0, cargo = 0;   // durées en heures
    std::vector<std::string> diet;
    std::array<Strain, kStrains> strains;
    std::array<Form, kForms> forms;                                // voie a, voie b ; dans chacune, premier palier puis second
};
struct GaugeRule { std::string id, name, text; double per_h = 0, floor = 0, need = 0, cost = 0; };   // need, cost : pour une portée
struct Named { std::string id, name, text; };
struct Temper { std::string name, text; double spark = 1, trust = 1, breath = 1, rest = 1; };
struct Harness { int slot = 0; Four effects{}; };
struct PenObject { int gauge = 0; double per_h = 0, life = 0; };
struct Feed { double satiety = 0, trust = 0; bool any = false; };
struct Awakening { int strain = 0; std::vector<int> needs; double chance = 0; };

struct HerdRules {
    std::map<std::string, Family> families;
    std::array<GaugeRule, kGauges> gauges;
    std::array<Named, kAptitudes> aptitudes;
    std::array<std::string, kGear> slots;                          // selle, sacoches, talisman : noms du serveur
    std::map<std::string, Temper> marks;
    std::map<std::string, Harness> harness;
    std::map<std::string, std::vector<std::string>> skins;         // apparence → familles, vide pour toutes
    std::map<std::string, PenObject> objects;
    std::map<std::string, Feed> feeds;
    std::vector<std::string> feed_order;
    std::vector<Awakening> awakenings;
    std::string pollen, revert;
    double pollen_mult = 1, allele_max = 1, aptitude_bonus = 0, bonus_cap = 0, hungry = 0, hungry_mult = 1, fed_max = 100, stable_rest = 1;
    double cooldown = 0, kinship_max = 0, twins = 0, mutation = 0, inherit = 0, evolve_trust = 0, care_trust = 0, care_spark = 0;
    long long xp_square = 1, fee = 0, stud_max = 1;
    int level_max = 1, breed_level = 1, depth = 0, cares = 0, ancestral_cut = 0, marks_inherited = 0, name_low = 1, name_high = 1;
    std::array<int, 2> evolve_levels{};
    bool ready = false;

    // {mounts, breeding, feeds, skins, fixed} : les fichiers de design/data tels quels, et ce que herd.py écrit en dur.
    bool load(const Json& data, std::string& error);
    const Family& family(const std::string& id) const;
};

struct Beast {
    std::string id, name, family, form, skin, pen, listed, unique, master, mother, father;   // master : éleveur, si ce n'est pas toi
    bool female = false, bound = false, guild = false, away = false, decides = true;         // away : au relais ; decides : droit de le proposer ou de le relâcher
    Coat coat{};
    std::array<std::array<int, 2>, kAptitudes> genes{};
    std::map<std::string, bool> marks;                             // vrai : vécue ; faux : héritée
    std::array<std::string, kGear> gear;
    Four gauges{};                                                 // relevées à l'heure `at`
    double at = 0, growth = 0, product = 0, ready = 0, due = -1, inbreeding = 0;   // due : heure de la naissance, négative si elle n'attend rien
    long long xp = 0, stud = 0;                                    // stud : prix d'une saillie, 0 s'il n'est pas proposé
    int litters = 0, generation = 1, ancestral = -1, care_day = -1, cared = 0;
};
struct PenThing { std::string id, item; double life = 0; };
struct Place {                                                     // l'écurie n'a pas d'identifiant
    std::string id, name, kind;
    int places = 0, used = 0, objects = 0;
    double at = 0;
    bool guild = false, open = true;                               // open : ton rang te laisse t'en servir
    std::vector<PenThing> things;
    bool relay() const { return id == kRelay; }
    bool bare() const { return id.empty() || relay(); }            // ni objets, ni récolte, ni portée
};
struct Kin { std::string mother, father, name, family; int order = 0; bool female = false, known = false; Coat coat{}; };   // known : encore au monde

struct Life { Four gauges{}; double growth = 0, product = 0; };
struct Ride { double speed = 1, breath = 0, calm = 0; int cargo = 0; };

struct HerdBook {
    explicit HerdBook(const Catalog& c) : catalog(c) {}
    const Catalog& catalog;
    HerdRules rules;
    std::vector<Beast> beasts, studs;                              // les tiens, puis les mâles que d'autres proposent
    std::vector<Place> places;
    std::map<std::string, Kin> kin;
    std::map<std::string, long long> bag;
    long long gold = 0;

    const Beast* beast(const std::string& id) const;               // les tiens d'abord ; nul si inconnu
    const Beast* mine(const std::string& id) const;
    const Place* place(const std::string& id) const;
    std::string home(const Beast& a) const { return a.away ? kRelay : a.pen; }   // le lieu où il est
    void gather();                                                 // ajoute le relais si quelqu'un y attend, le retire sinon
    const Family& family(const Beast& a) const { return rules.family(a.family); }
    long long held(const std::string& item) const;

    Life life(const Beast& a, double now) const;                   // jauges, croissance et récolte à cette heure
    double left(const Place& p, const PenThing& t, double now) const;   // heures de vie d'un objet d'enclos
    int level(const Beast& a) const;
    double progress(const Beast& a) const;                         // vers le niveau suivant, de 0 à 1
    bool adult(const Beast& a, double now) const { return life(a, now).growth >= family(a).growth; }
    int cares_left(const Beast& a, double now) const;
    double aptitude(const Beast& a, int which) const;              // part du plus haut, de 0 à 1
    Ride ride(const Beast& a, const std::string& form) const;
    int form_index(const Beast& a) const;                          // −1 : forme de naissance
    int evolve_level(const Beast& a, int form) const;
    std::string robe(const Beast& a) const { return robe(family(a), a.coat); }
    static std::string robe(const Family& f, const Coat& c);
    static int robe_index(int a, int b);
    static Coat robe_coat(int index);

    double kinship(const std::string& a, const std::string& b) const;
    std::array<double, kRobes> odds(const Beast& mother, const Beast& father, bool pollen) const;   // somme : 1

    // Raison que donnerait le serveur à cette demande, vide s'il devrait accepter. Mêmes contrôles, même ordre que tools/estate/herd.py.
    std::string why(const std::string& verb, const std::vector<std::string>& args, double now) const;
    std::string unfit(const Beast& a, bool female, double now) const;    // pourquoi cet animal ne peut pas avoir de petit
    std::string missing(const std::string& item) const;                  // « Il manque : … », vide s'il est dans le sac
};

bool read_beast(const Json& row, const HerdRules& rules, Beast& out);
bool read_place(const Json& row, const HerdRules& rules, Place& out);

}  // namespace aelyra::ui::herd
