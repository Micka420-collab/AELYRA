// Une zone de jeu tenue par le serveur : personnages, créatures, objets, sacs et quêtes. Sans dépendance à Unreal.
//
// Partage des rôles. L'hôte (Unreal, ou un essai) sait où sont les corps et ce qui les sépare. Le Realm décide de tout
// le reste : qui touche qui, ce que l'on ramasse, quelle étape avance. Un client n'envoie que des intentions ; il n'a
// aucun moyen d'affirmer un résultat. Un seul fil appelle un Realm.
//
// Un corps porte un Id jamais réutilisé tant que la zone vit. Sa place dans Combat, elle, est recyclée : ne jamais la
// montrer à un client.
#pragma once
#include <cmath>
#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <set>
#include <string>
#include <utility>
#include <vector>

#include "zone/library.h"

namespace aelyra {

using Id = uint32_t;

struct Spot { double x = 0, y = 0, z = 0; };

// Réponse à une demande. `why` peut être montré au joueur ; `what` dit ce qui s'est ouvert ou ce qui a changé.
struct Reply { bool ok = false; std::string why, what; };

// Fait à montrer : coups, morts, élans, portes, butin. Les genres de Combat::events passent tels quels, avec des Id.
struct Note {
    std::string kind;
    double t = 0;
    Id who = 0, by = 0;
    std::string what;
    double amount = 0, absorbed = 0;
    bool flag = false;
    Spot at;
    double dx = 0, dy = 0;          // « cast » et « ability » : direction du coup, figée au début du geste ; le corps peut avoir tourné depuis
};

enum class Kin { Hero, Beast, Summon };

struct Body {
    Id id = 0;
    int uid = 0;                    // place dans Combat, 0 hors du combat
    Kin kin = Kin::Hero;
    bool driven = false;            // l'hôte le déplace ; sinon le Realm s'en charge, sur un sol plat
    bool shown = false;
    Spot at;
    double fx = 1, fy = 0, vx = 0, vy = 0;
    double lunge = -1, lunge_x = 0, lunge_y = 0;  // dernier élan annoncé : sa fin et sa vitesse
};

enum class Life { Up, Returning, Down };

struct Beast {
    Id id = 0;
    int camp = -1;                  // -1 : renfort appelé par une autre créature, sans butin ni retour
    std::string creature, variant, zone;
    std::string age = "adult";      // se lit de loin : `stats.size` de son unité dit sa taille
    Spot home;
    Life life = Life::Up;
    double until = 0, loot_mult = 1, gold_mult = 1, speed = 0;
    std::set<std::string> helpers;  // personnages qui l'ont combattue, ou qui ont soigné l'un d'eux
    Spot anchor;                    // où elle était quand elle a bougé ou frappé pour la dernière fois
    double stirred = 0;
    int moons = 0;                  // niveau de nuit qui fait sa force, de 0 à 3 : il ne change jamais pendant un combat
    double strayed = -1;            // meute : depuis quand elle traîne loin de sa place
};

// Une meute dehors, éveillée ou non : pour la carte, les habitants et l'affichage.
struct Pack { std::string key, zone; Spot at; int moons = 0, alive = 0; bool fighting = false; };

// Sol posé par une technique et encore actif. À relire à chaque pas : qui arrive en cours de route doit le voir aussi.
struct Pool { Id by = 0; Spot at; double radius = 0, until = 0; bool follows = false, heals = false; std::string affinity; };

struct Remains { Spot at; double until = 0; std::map<std::string, Loot> shares; };  // part de chacun, par personnage

// Or de chasse déjà reçu et créatures vaincues, par jour et par semaine du calendrier.
struct Purse { int64_t day = -1, gold = 0, kills = 0, week = -1, week_gold = 0; double crumb = 0; };

// Ce que le serveur garde d'un personnage tant qu'il tourne. Rien n'est écrit sur disque.
struct Record {
    std::string key, name, class_id;
    int level = 1;
    std::map<std::string, std::map<std::string, int>> ranks;               // classe -> technique -> rang
    std::map<std::string, std::map<std::string, std::string>> mutations;
    StoryState story;
    std::map<std::string, std::set<std::string>> touched;                  // « quête.étape » -> lieux déjà faits
    std::set<std::string> taken;                                           // butins uniques déjà ramassés
    uint32_t revision = 1;                                                 // change à chaque modification
    Purse purse;
    double served = -1e18;                                                 // dernière quête terminée, heure du calendrier
    // État au départ, à l'heure de cette zone : quitter puis revenir ne soigne pas, ne vide aucune recharge et n'efface aucun délai.
    double health = 1, endurance = -1, potion_ready = 0, remedy_ready = 0, fought = -99, tokens = -1, refilled = 0;
    bool down = false;                                                     // parti à terre : revient au lieu où l'on se relève
    std::map<std::string, double> cooldowns;
    // Ceinture : ce qui est choisi (vide : la potion ordinaire, et aucun remède), et ce qui est déjà bu dans le combat en cours.
    std::string flask, remedy;
    int sips = 0, doses = 0;
    std::map<std::string, double> drunk;                                   // fiole rare -> dernière bue, heure du calendrier
    std::string ward;                                                      // affinité adoucie, jusqu'à `ward_until` du calendrier
    double ward_until = 0;
    Craft craft;                                                           // métiers, et l'ouvrage laissé sur l'établi
    Id online = 0;

    std::string bag() const { return "c:" + key; }
    std::string worn() const { return "w:" + key; }
    std::string table() const { return "m:" + key; }                       // matières de l'ouvrage en cours
    std::string vault() const { return "v:" + key; }
    std::string account() const { return "b:c:" + key; }
};

struct Hero {
    Id id = 0;
    Record* record = nullptr;
    std::string with;               // objet ouvert ou personne à qui l'on parle
    double fought = -99, fell = -1, tokens = 0, refilled = 0, aimed = -1;
    double dx = 1, dy = 0;          // direction de son dernier geste
    bool stale = false;             // niveau changé : valeurs à recalculer dès la fin du geste en cours
};

// Ce qu'une personne porte à la ceinture en ce moment, pour l'écran.
struct Belt {
    std::string flask, remedy;                  // remède vide : rien
    int64_t flasks = 0, remedies = 0;           // combien il en reste dans le sac
    bool flask_left = false, remedy_left = false;  // faux : déjà bu pendant ce combat, ou plus rien à boire
    double flask_ready = 0, remedy_ready = 0;   // fin de la recharge
    std::string ward;                           // affinité adoucie par la garde ; vide : aucune
    double ward_until = 0;                      // heure de cette zone
};

struct Sheet { std::string key, name, class_id, voie; int level = 1; };

// De quoi l'on peut parler avec quelqu'un. `step` vide : une quête à proposer.
struct Subject { std::string quest, step; bool completes = false; };

struct Host {
    bool drives = false;                                       // l'hôte déplace les créatures
    std::function<bool(const Spot& from, const Spot& to)> clear;  // rien de solide entre deux points
    std::function<bool(const Spot& from, const Fixture& to)> sees;  // même question vers un objet, qui ne se cache pas lui-même ; vide : `clear`
    std::function<Spot(const Spot&)> ground;                   // point du sol le plus proche où se tenir
    std::function<double(const Spot&)> floor;                  // hauteur du sol juste sous un point ; vide : celle du point
    std::function<uint32_t()> dice;                            // hasard que personne ne peut prévoir, relu à chaque pas ; vide : la suite de `seed`, pour rejouer un essai
};

class Realm {
public:
    // Ne se copie ni ne se déplace : Combat et le butin gardent son adresse. À tenir derrière un pointeur.
    Realm(const Library& library, uint32_t seed, Host host = {});
    Realm(const Realm&) = delete;
    Realm& operator=(const Realm&) = delete;

    // -- objets et camps. Une carte pose les siens, ou un lieu de places.json les pose d'un coup.
    bool settle(const std::string& place, std::string& error);
    bool add(const Fixture& fixture, std::string& error);
    bool add(const Camp& camp, std::string& error);
    void remove(const std::string& fixture);
    Spot shrine;                                               // où l'on se relève
    StoryWorld world;                                          // semaine et choix tranchés, tenus par le serveur : les changer par turn()
    std::map<std::string, std::string> firsts;                 // exploit d'artisan -> première personne à le réussir, tenus par le serveur comme `world`
    double epoch = 0;                                          // heure du calendrier à l'ouverture, en secondes : le jour des bourses de chasse, et la nuit ; 0 : sans calendrier, il fait jour
    uint64_t world_seed;                                       // graine de la carte : les habitants et l'affichage posent les mêmes questions à la nuit
    bool sky = true;                                           // faux dans un donjon ou sous un toit : la nuit n'y entre pas

    // -- personnages. Rend 0 en cas de refus.
    Id join(const Sheet& sheet, const Spot& at, bool driven, std::string& error);
    void leave(Id body);                                       // aussi pour une créature dont l'hôte a perdu le corps
    // Nouveau niveau, décidé par le serveur seul. Ne descend jamais ; vaut aussi pour un personnage absent.
    bool raise(const std::string& key, int level, std::string& error);

    // -- déplacement. L'hôte rapporte ce que SA simulation a accepté, jamais ce qu'un client prétend.
    void steer(Id body, const Spot& at, double fx, double fy, double vx, double vy);
    void walk(Id hero, double dx, double dy);                  // corps non piloté par l'hôte
    double pace(Id body, bool sprint = false) const;           // vitesse permise à cet instant, en m/s

    // -- intentions de combat
    Reply cast(Id hero, const std::string& ability, Id target = 0, const Spot* point = nullptr);
    Reply dodge(Id hero, double dx, double dy);
    // Boit la fiole de la ceinture, ou le remède si on le nomme. `target` : qui relever, pour la fiole qui relève.
    Reply potion(Id hero, const std::string& item = {}, Id target = 0);

    // -- demandes nommées : « use chest_refuge », « answer q_first origin guard »... Voir la table de realm.cpp.
    Reply request(Id hero, const std::string& verb, const std::vector<std::string>& args);
    // Fait constaté par un autre système du serveur (donjon terminé, escorte arrivée) et nombre de personnes qu'il a vues l'accomplir
    // ensemble. Jamais relié à un client.
    Reply witness(Id hero, const std::string& quest, const std::string& step, int party = 1);
    // La semaine avance ou la ville a tranché. Chaque quête arrêtée sur une étape que cela referme repart de la première étape ouverte,
    // même chez quelqu'un qui n'est pas en jeu.
    void turn(const StoryWorld& next);

    void step();                                               // un pas, 20 par seconde
    double now() const { return fight_.now(); }
    std::vector<Note> notes;                                   // vidée par l'hôte

    // -- lecture
    const Body* body(Id id) const;
    const Unit* unit(Id id) const;                             // nul hors du combat
    const Hero* hero(Id id) const;
    const Beast* beast(Id id) const;
    const Record* record(const std::string& key) const;
    Belt belt(Id hero) const;
    const std::map<Id, Body>& bodies() const { return bodies_; }
    const std::map<std::string, Fixture>& fixtures() const { return fixtures_; }
    const std::map<Id, Remains>& remains() const { return remains_; }
    std::vector<Pool> pools() const;                           // sols qui agissent en ce moment
    std::vector<Spot> marks(Id body) const;                    // où tombera le geste en cours, pour prévenir ceux qui s'y tiennent
    life::Ms clock() const { return life::Ms(std::floor((epoch + now()) * 1000)); }  // heure du serveur, en millisecondes UTC
    night::Watch watch() const { return epoch > 0 && sky ? library.nights.watch(clock()) : night::Watch::Day; }
    int prowling(const std::string& zone) const;               // ce qui rôde dans cette zone : 0 rien, puis une, deux ou trois lunes
    std::vector<Pack> packs() const;                           // meutes dehors en ce moment
    Id id_of(int uid) const { return uid > 0 && size_t(uid) < ids_.size() ? ids_[size_t(uid)] : 0; }
    bool fighting(Id hero) const;
    bool open(const std::string& door) const;
    bool reachable(Id hero, const std::string& target, std::string* why = nullptr) const;
    std::vector<Subject> subjects(Id hero, const std::string& fixture) const;
    int64_t today() const;                                     // jour du calendrier : celui des bourses de chasse et des ouvrages soignés
    Ledger ledger;
    const Library& library;

    struct Verb { const char* name; int low, high; Reply (Realm::*run)(Hero&, const std::vector<std::string>&); };
    static const std::vector<Verb>& verbs();

private:
    friend struct RealmProbe;                                  // essais seulement
    struct Den { Id beast = 0; double ready = 0; std::string variant, age; };  // apparence et âge restent tirés tant qu'on ne l'a pas vaincue
    struct Lair {
        Camp camp;
        bool awake = false;
        std::vector<Den> dens;
        // Meute de nuit. `lag` : temps passé à se battre ou à attendre, que la marche n'a pas vu. `called` : premier cri de ce combat.
        night::Loop loop = {};
        int rank = 0, peers = 1;                               // sa place parmi les meutes de sa zone, cette nuit
        double lag = 0, called = -1;
        bool spent = false;                                    // toutes ses bêtes sont tombées : plus rien avant la nuit suivante
    };
    struct Door { bool open = false; double until = 0; };

    const RealmRules& rules_;
    Host host_;
    Combat fight_;
    Rng rng_;
    LootLedger loot_;
    double dt_, next_scan_ = 0;
    Id last_ = 0;
    std::vector<Id> ids_;                                      // uid -> Id
    std::map<Id, Body> bodies_;
    std::map<Id, Hero> heroes_;
    std::map<Id, Beast> beasts_;
    std::map<Id, Remains> remains_;
    std::map<std::string, Record> records_;
    std::map<std::string, Fixture> fixtures_;
    std::map<std::string, Door> doors_;
    std::set<std::string> placed_;                             // étapes qui ont un lieu à elles
    std::vector<Lair> lairs_;
    std::map<std::string, int> moons_;                         // zones où l'on rôde, relevées à chaque passage de scan()
    night::Watch watch_ = night::Watch::Day;
    int64_t night_ = INT64_MIN;
    bool ranked_ = false;
    std::vector<int> leaving_;                                 // places à rendre dès que Combat l'accepte
    struct Ground { double z, seen; };
    std::map<std::pair<int, std::pair<double, double>>, Ground> grounds_;  // hauteur des points visés et des sols posés

    struct Struck { int source = 0, target = 0; double t = -1; } struck_;  // dernier touché par une attaque « un cercle par personne »
    std::map<std::pair<int, int>, double> masked_;             // créature et cible qui se cachent, jusqu'à quand

    Note& note(const char* kind, const Body& body);
    Note& note(const char* kind, const Spot& at);              // fait de la zone entière, sans corps
    Body& embody(Id id, Kin kin, Unit& unit, const Spot& at, bool driven);
    void drop(Id id);
    void dismiss(int uid);
    void retire(int uid);
    void push(Body& body);
    void lunge(Body& body, const char* what);
    Unit* fighter(const Body& body) { return body.uid ? fight_.find(body.uid) : nullptr; }
    const Unit* fighter(const Body& body) const { return body.uid ? const_cast<Combat&>(fight_).find(body.uid) : nullptr; }
    bool across(const Spot& from, const Spot& to) const { return !host_.clear || host_.clear(from, to); }
    double height(double x, double y, const Unit& source);
    double guess(double x, double y, const Unit& source) const;
    double claim(int uid, double x, double y, double z);
    void plant(int uid);
    bool mends(int uid, double x, double y) const;             // un sol de cette personne, à cet endroit, soigne
    void mark(int uid, double x, double y, double z) { grounds_[{uid, {x, y}}] = {z, now()}; }
    bool level(const Spot& a, const Spot& b) const;            // une pente se franchit, un étage non

    bool spawn(size_t lair, Den& den);
    bool enlist(Beast& beast, Body& body);
    // Le seul endroit où se combinent la variante rare, l'âge et la nuit. Rend ce qui s'ajoute à la fiche de cet âge.
    night::Vigor vigor(const Beast& beast) const;
    bool mold(Beast& beast, Stats& stats) const;
    int moons(const Beast& beast) const;
    void vigil();                                              // l'heure tourne : humeurs, rangs et force des bêtes au repos
    void prowl();                                              // les meutes marchent, et s'appellent
    size_t wanted(const Lair& lair) const;                     // bêtes qu'une meute met dehors à cette heure
    night::Step path(const Lair& lair) const;
    bool alone(const Spot& at, double radius) const;           // personne à moins de `radius`
    void go_home(Beast& beast, Body& body);
    void adopt(int uid);
    void fallen(int uid);
    Hero* behind(int uid);                                     // personnage qui agit, lui-même ou par son invocation
    void hunted(Record& record, Loot& loot);
    void stir();
    void translate();
    void scan();
    void lives();
    void rise(Hero& hero);
    bool deliver(Record& record, const Loot& loot, const char* why, std::string& error);

    Build build(const Record& record) const;                   // ce que la personne porte et sait faire
    void dress(Unit& unit, const Stats& stats);
    Reply refit(Hero& hero, const Build& next, const std::vector<Transfer>& moves, const char* what);
    bool figure(const Record& record, const Build& build, Stats& out, std::string& error) const;  // valeurs d'une construction, garde comprise
    const char* withheld(const Record& record, const std::string& item) const;                   // pourquoi cet objet ne se boit pas maintenant ; nul s'il se boit
    Reply grown(const Record& record, const std::string& item) const;                            // refusé tant que l'objet demande plus que ce niveau
    void pockets(Hero& hero);
    bool progress(Record& record, const std::string quest, const std::string step, const std::string& option, std::string& error, int party = 1);
    bool retell(Record& record, const StoryState& next, std::string& error);
    bool advance(Hero& hero, const Fixture& fixture);
    bool at_person(const std::string& quest, const StoryStep& step) const;
    bool within(const Body& body, const Spot& at, double radius) const;
    void close(Hero& hero);

    Reply use(Hero&, const std::vector<std::string>&);
    Reply accept(Hero&, const std::vector<std::string>&);
    Reply answer(Hero&, const std::vector<std::string>&);
    Reply deposit(Hero&, const std::vector<std::string>&);
    Reply withdraw(Hero&, const std::vector<std::string>&);
    Reply equip(Hero&, const std::vector<std::string>&);
    Reply unequip(Hero&, const std::vector<std::string>&);
    Reply voie(Hero&, const std::vector<std::string>&);
    Reply rank(Hero&, const std::vector<std::string>&);
    Reply mutate(Hero&, const std::vector<std::string>&);
    Reply respec(Hero&, const std::vector<std::string>&);
    Reply rise(Hero&, const std::vector<std::string>&);
    Reply belt(Hero&, const std::vector<std::string>&);
    Reply drink(Hero&, const std::vector<std::string>&);
    Reply close(Hero&, const std::vector<std::string>&);
    Reply transfer(Hero&, const std::vector<std::string>&, bool in);
    Reply idle(Hero&) const;                                   // refus si l'on se bat ou si l'on est à terre

    // -- atelier : tout est dans workshop.cpp
    Reply make(Hero&, const std::vector<std::string>&);
    Reply undo(Hero&, const std::vector<std::string>&);
    Reply temper(Hero&, const std::vector<std::string>&);
    Reply begin(Hero&, const std::vector<std::string>&);
    Reply gesture(Hero&, const std::vector<std::string>&);
    Reply finish(Hero&, const std::vector<std::string>&);
    const Fixture* facing(Hero&, const char* kind, const char* nobody, std::string& why) const;
    const CraftBook::Recipe* ready(const Record&, const std::vector<std::string>& args, int64_t most, int64_t& count, std::string& why) const;
    void engrave(const std::string& feat, const Hero&, const std::string& what);
    bool lift(const Record&, const Work&, CraftBook::Pile& made, std::string& why);
    Reply deliver(Hero&, const CraftBook::Pile& made);
};

}  // namespace aelyra
