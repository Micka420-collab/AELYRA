// Combat autoritaire d'AELYRA, sans dépendance à Unreal.
//
// Portage C++17 de tools/combat (engine.py et reference.py). Les deux versions
// lisent les mêmes données et doivent rejouer tests/combat/traces.json à
// l'identique : native/combat/trace_test.cpp le vérifie. Sans exception, sans
// RTTI et sans état global, pour s'intégrer dans un module Unreal serveur.
#pragma once
#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <set>
#include <string>
#include <utility>
#include <vector>

#include "json.h"

namespace aelyra {

enum class Shape { Target, Self, Ally, Everyone, Cone, Line, Circle, Around, AlliesAround, CircleEach, Share, Brunt, Farthest };
enum class Fx { Status, Shield, Heal, HealMaxHp, GroupHeal, Drain, Revive, Dash, Leap, Interrupt, Knockback, Zone, Summon, Detonate, Wound };
enum class St { Slow, Root, Stun, Bleed, Rot, Burn, Weaken, Vulnerable, Fracture, Guard, Invulnerable, Airborne, Haste, Speed, Regen, Taunt, Lifesteal, Empower, None };
enum class On { Hit, Self, Ally, Target, Follow };
enum class Role { Player, Creature, Summon };

constexpr double kLeap = .25;  // durée d'un bond, en secondes

// La Trame, l'arbre de compétences : tout est dans talents.h.
enum class Stat : int;
enum class When : int;
enum class Moment : int;
enum class Side : int;
struct Deed;
struct Woven;
class Trame;

struct Effect {
    Fx type = Fx::Status;
    St status = St::None;
    On on = On::Hit;
    double value = 0, duration = 0, pct = 0, ratio = 0, radius = 0, distance = 0, tick = 0;
    double damage_pct = 0, heal_pct = 0, status_value = 0, status_duration = 0, corpse_range = 0, corpse_bonus = 0;
    int max = 0;
    bool lands = false;  // bond : le coup part là où il finit, et non au départ
    std::string creature;
};

struct Ability {
    std::string id, name, affinity;
    double range = 0, cast = 0, cost = 0, cooldown = 0, power = 0, recover = 0, poise = 0;
    int gauge_gain = 0, gauge_cost = 0, gauge_refund = 0, priority = 0;
    bool needs_guard = false, needs_echo = false, interruptible = false, ground = false;
    Shape shape = Shape::Target;
    double cos_half = 0, width = 0, radius = 0;
    double hold = 1;                       // coup de rempart : part reçue par une classe de protection
    double ward = 0;                       // part de la vie du boss à briser avant la fin du geste
    int team_min = 0;                      // un coup d'équipe n'existe pas contre une personne seule
    std::vector<Effect> effects;
    std::vector<std::string> combo_after;
    double combo_window = 0;
    std::shared_ptr<const Ability> combo;  // forme enchaînée, préparée une fois
};

struct Phase {
    std::string id, text;
    double hp_below = 0, power_mult = 1, haste = 0;
    std::vector<std::pair<std::string, int>> summon;
};

struct Stats {
    std::string key, name, variant;  // classe ou créature
    std::string age;                 // créature : young, adult, elder ou doyen
    double size = 1;                 // taille du corps par rapport à l'adulte
    int level = 1, gauge_max = 0;
    double hp = 0, power = 0, armor = 0, speed = 0, radius = .4, poise_max = 0, aggro = 0, leash = 0, endurance_max = 100;
    double rage_after = -1, rage_every = 0, rage_mult = 1;
    std::string rage_text;
    std::string trait;                     // « echo » rend ce qu'on répète, « door » ne cède qu'aux réponses, « links » se couvre, « canon » reprend
    double link_guard = 0, canon_delay = 0, canon_repeat = 0, silence = 0, hush_every = 0;
    int links = 0;
    double echo_ratio = 0, echo_window = 0, anger_step = 1, anger_max = 1, answer_heal = 0;
    int answers = 1;
    double versus_dealt = 1, versus_taken = 1;  // entre joueurs seulement
    bool boss = false, neutral = false, protection = false, sturdy = false;  // `sturdy` : la protection fait partie de ses rôles
    std::map<std::string, double> affinity_taken;
    std::vector<Ability> abilities;  // créatures : triées par priorité puis identifiant
    std::vector<Phase> phases;
    std::shared_ptr<const Woven> talents;  // ce que la Trame change pendant un combat ; vide sans aucun point posé

    const Ability* ability(const std::string& id) const;
};

struct Build {
    std::string class_id, voie;
    int level = 1;
    std::map<std::string, std::string> gear, mutations;
    std::map<std::string, int> ranks;
    std::string talents = {};  // patron de la Trame : un chiffre par point de l'arbre
};

enum class Sip { Heal, Regen, Share, Shield, Status, Cleanse, Revive };

struct Gulp {
    Sip type = Sip::Heal;
    St status = St::None;
    double ratio = 0, alone = 0, radius = 0, range = 0, value = 0, duration = 0;
    std::vector<St> cures;  // états qu'un remède enlève
};

// Ce qui se porte à la ceinture : une fiole ou un remède.
struct Flask {
    std::string id;
    bool remedy = false;
    std::vector<Gulp> effects;
};

// Règles de la Trame lues pendant un combat.
struct Loom {
    double low = 0, far = 0;               // « presque à terre » et « loin »
    double overflow_cap = 0, overflow_duration = 0;
    double caps[3] = {};                   // plafond des gains, dans l'ordre de Side
    double versus_share = 1;               // entre joueurs, part des gains qui compte
};

struct Rules {
    int tick_hz = 20;
    double hp, power, growth, own_power, own_hp;
    int level_max;
    double endurance_max, endurance_regen, endurance_delay;
    double dodge_cost, dodge_cooldown, dodge_distance, dodge_duration, dodge_invulnerable;
    double guard_cos, guard_perfect, guard_poise, guard_recent;
    double crit_chance, crit_mult, variance, cast_move, interrupt_lock;
    double stagger_duration, stagger_damage, stagger_regen, stagger_delay;
    double diminish_window, boss_poise;
    std::vector<double> diminish;
    double threat_damage, threat_heal, threat_protection;
    double potion_ratio, potion_cooldown;
    std::string potion_item;               // fiole portée quand on n'a rien choisi
    int remedies = 1;                      // remèdes permis par combat
    std::vector<Flask> belt;
    double versus_damage, versus_control;
    double duel_forget = 10, duel_recovery_after = 0, duel_recovery_loss = 0, duel_recovery_min = 1;
    double cap_reduction, cap_vulnerable, cap_weaken, cap_haste, cap_slow;
    int rank_max, points_per_level, mutation_rank;
    double power_per_rank;
    std::vector<int> point_cost;
    int answer_after = 0;                  // ce que les créatures gagnent par niveau parce que les personnages ont une Trame
    double answer_hp = 0, answer_power = 0;
    Loom loom;
};

struct Accord {
    std::string id, affinity, effect;
    St status = St::None;
    double value = 0, cooldown = 0;
};

// Données lues une fois au démarrage, puis partagées en lecture seule.
class Reference {
public:
    // `tables` : nom de fichier sans extension vers contenu JSON.
    bool load(const std::map<std::string, std::string>& tables, std::string& error);
    // Refuse toute construction qui ne respecte pas les règles.
    bool character(const Build& build, Stats& out, std::string& error) const;
    bool creature(const std::string& id, const std::string& variant, int level, double hp_mult, double power_mult, Stats& out, std::string& error,
                  const std::string& age = "adult") const;

    Rules rules{};
    std::vector<Accord> accords;
    std::shared_ptr<const Trame> trame;

private:
    std::map<std::string, Json> data_;
    std::map<std::string, std::map<std::string, const Json*>> index_;
    const Json* row(const std::string& table, const std::string& id) const;
    double curve(double level) const { return 1 + rules.growth * (level - 1); }
};

class Rng {
public:
    explicit Rng(uint32_t seed) : state(seed ? seed : 0x9E3779B9u) {}
    double next();
    uint32_t state;
};

struct StatusRow { St kind; double value, until; int source; double start, next_tick; };

struct Action {
    std::shared_ptr<const Ability> ability;
    int target = 0;
    bool has_point = false, chained = false;
    double px = 0, py = 0, dx = 1, dy = 0, start = 0, end = 0;
    std::vector<std::pair<double, double>> marks;
};

struct Unit {
    int uid = 0, team = 0, gauge = 0, potions = 0, remedies = 0, owner = 0, rages = 0, intents = 0;
    Role role = Role::Player;
    Stats stats;
    double x = 0, y = 0, hx = 0, hy = 0, fx = 1, fy = 0, wx = 0, wy = 0;
    double hp = 0, hp_max = 0, power = 0, endurance = 100, spent_at = -99, busy_until = 0;
    double shield = 0, shield_until = 0, guarded_at = -99, duel_since = -99, duel_last = -99, potion_ready = 0, remedy_ready = 0;
    std::string flask, remedy;  // ce que porte la ceinture
    double poise = 0, poise_hit = -99, staggered_until = 0, haste = 0, engaged = -1, expires = -1;
    double dash_x = 0, dash_y = 0, dash_until = -1, dash_left = 0;
    double dealt = 0, healed = 0, taken = 0;
    bool alive = true, dashing = false, acting = false;
    bool landing = false;  // en l'air, et le coup d'`action` partira là où le bond finit
    bool gone = false;  // sortie du combat ou place rendue, et non tombée : aucune technique ne la rappelle
    int caller = 0;     // créature dont une phase l'a fait venir : elle repart quand celle-ci renonce
    // L'hôte fournit lui-même x, y, fx et fy, et reste seul juge de la vitesse permise. Le moteur ne déplace, ne tourne et ne
    // pousse plus cette unité ; il décide encore quand son élan (dash_x, dash_y, dash_until) se termine.
    bool driven = false;
    // Cible retenue par think(), ou propriétaire que suit une invocation, sinon 0. Garde sa valeur pendant un geste ou un
    // étourdissement. Pour l'affichage et la recherche de chemin : aucune règle ne la lit.
    int focus = 0;
    Action action;
    std::vector<StatusRow> statuses;
    std::map<std::string, double> cooldowns, history, accords;  // `cooldowns` : techniques, esquive et points de la Trame
    std::map<std::string, int> counts;                           // points qui comptent jusqu'à tant avant d'agir
    std::map<St, std::pair<int, double>> controls;
    std::map<int, double> threat;
    std::vector<std::string> phases;
    std::map<int, std::pair<std::string, double>> last_hit;  // écho : dernière technique reçue de chacun
    double anger = 1, sung_at = -1, hush_ready = 0;
    int links = 0;
    struct Reprise { double at; int uid; double amount; };
    std::vector<Reprise> echoes;  // canon : reprises à venir
    struct Wound { double until, close_at, raw; int source; };
    std::vector<Wound> wounds;    // plaies ouvertes : se referment quand la vie remonte, sinon s'ouvrent d'un coup

    const StatusRow* status(St k) const;
    bool has(St k) const { return status(k) != nullptr; }
    double value(St k) const { auto* s = status(k); return s ? s->value : 0; }
    void clear(St k);
};

struct Event {
    std::string kind;
    double t = 0;
    int uid = 0, by = 0;
    std::string id;
    double amount = 0, absorbed = 0;
    bool flag = false;  // critique, garde parfaite ou enchaînement selon `kind`
};

struct Zone { double x, y, until, next; int source; bool follow; Effect effect; std::string affinity; int under = 0; };  // under : qui s'y tenait quand un point de la Trame l'a ouvert

struct Result { bool ok; const char* why; };

class Combat {
public:
    Combat(const Reference& ref, uint32_t seed, double arena_radius = 0);

    // `flask` et `remedy` : choisis avant le combat. Le serveur vérifie qu'ils sont dans le sac. Vide : l'ordinaire, et rien.
    Unit& add_player(const Stats& stats, double x, double y, int potions = 1, const std::string& flask = {}, const std::string& remedy = {});
    Unit& add_creature(const Stats& stats, double x, double y, int team = 1);

    // Intentions. L'appelant doit avoir vérifié que la connexion possède `uid`.
    Result move(int uid, double dx, double dy);
    Result dodge(int uid, double dx, double dy);
    // Boit la fiole de la ceinture, ou le remède si on le nomme. Rien n'est perdu quand l'effet serait nul.
    Result potion(int uid, const std::string& item = {}, int target = 0);
    Result cast(int uid, const std::string& ability, int target = 0, const std::pair<double, double>* point = nullptr);

    void step();
    const char* ready(const Unit& unit, const std::string& ability) const;  // nullptr si la technique est prête
    double dodge_cost(const Unit& unit) const;  // endurance que demande une esquive, Trame comprise
    // Rend la place d'une unité morte au prochain ajout, entre deux pas. Faux si elle vit, si elle est déjà rendue, ou si un
    // état, un sol, un geste ou une invocation se réfère encore à elle : redemander plus tard. Son uid pourra resservir.
    bool release(int uid);
    // Fait sortir une unité sans la tuer : ni mort, ni cadavre, ni butin. Ses invocations partent avec elle. Événement « leave ».
    void withdraw(int uid);
    int outcome() const;  // 0 en cours, 1 victoire, 2 défaite
    double now() const { return tick * dt_; }
    Unit* find(int uid) { return uid >= 1 && uid <= int(units.size()) ? units[size_t(uid - 1)].get() : nullptr; }

    int tick = 0;
    Rng rng;
    std::vector<std::unique_ptr<Unit>> units;  // uid = position + 1
    std::vector<Zone> zones;
    std::vector<Event> events;  // vidée au début de chaque pas par l'appelant
    std::function<bool(const Unit&, const Unit&)> line_of_sight;
    // Un mur ou un plancher arrête-t-il une zone partie de (x, y) vers `target` ? Interrogé pour les cônes, lignes,
    // cercles et sols, jamais pour les coups qui touchent tout le monde. Vide : rien ne les arrête.
    std::function<bool(double x, double y, const Unit& source, const Unit& target)> reaches;
    // Qui peut blesser qui entre joueurs. Vide : deux équipes s'affrontent, jamais deux coéquipiers.
    std::function<bool(int, int)> versus;
    // Liés par une équipe ou une guilde, même avec les dégâts alliés activés. Vide : personne.
    std::function<bool(int, int)> friends;
    bool hurts(const Unit& a, const Unit& b);
    bool friendly(const Unit& a, const Unit& b);
    // Ce coup, parti maintenant dans cette direction, toucherait-il quelqu'un ? `slack` élargit sa zone : la cible peut encore approcher.
    bool would_touch(Unit& u, const Ability& ab, double dx, double dy, double slack = 0);

private:
    bool clear(double x, double y, const Unit& a, const Unit& b) const { return !reaches || reaches(x, y, a, b); }
    struct Corpse { double x, y, when; };
    const Reference& ref_;
    const Rules& c_;
    double dt_, arena_;
    std::vector<Corpse> corpses_;
    std::set<int> free_;  // places rendues, la plus petite d'abord
    bool sewing_ = false;     // un point de la Trame agit : il n'en réveille pas d'autre
    bool ticking_ = false;    // les sols agissent : un sol posé maintenant attend dans `sown_`
    std::vector<Zone> sown_;

    Event& emit(const char* kind, int uid);
    Unit& add(int team, Role role, const Stats& stats, double x, double y);
    Unit* accept(int uid);
    bool players(const Unit& a, const Unit& b, int& ra, int& rb);
    std::vector<Unit*> foes(const Unit& u);
    std::vector<Unit*> allies(const Unit& u);
    Result begin(Unit& u, const std::string& ability, int target, const std::pair<double, double>* point);
    void face(Unit& u, double dx, double dy);
    double haste(const Unit& u) const;
    void spend(Unit& u, double cost);
    void cancel(Unit& u, bool lock);
    std::vector<Unit*> reach(Unit& u, const Action& a);
    std::vector<Unit*> echoes(const Unit& u) const;
    void aim(const Unit& u, Action& a) const;
    void resolve(Unit& u, Action a);
    void land(Unit& u);
    void blow(Unit& u, const Action& a, const std::vector<Unit*>& targets);
    void effect(Unit& u, const Action& a, const Effect& e, const std::vector<Unit*>& targets, double dealt, bool hostile);
    void stand(Unit& u, Unit& t, double ratio);
    std::vector<St> ills(const Unit& u, const Gulp& g) const;
    Unit* sharer(Unit& u, const Gulp& g);
    const char* useless(Unit& u, const Gulp& g, const Unit* who);
    void drink(Unit& u, const Gulp& g, Unit* who);
    void summon(Unit& u, const Effect& e);
    bool strike(Unit& u, Unit& t, const Ability& ab, double boost, double& amount);
    void on_hit(Unit& u, Unit& t, const Ability& ab);
    void accord(Unit& u, Unit& t, const Ability& ab);
    double damage(Unit& u, Unit& t, double raw, const std::string& affinity, bool dot, const std::string& via);
    void heal(Unit& u, Unit& t, double amount);
    double recovery(const Unit& t) const;
    void add_poise(Unit& t, double amount, Unit* by = nullptr);
    void react(Unit& u, Unit& t, const Ability& ab, double amount);
    bool answer(Unit& u, Unit& t);
    void canon(Unit& u);
    void add_status(Unit& u, Unit& t, St kind, double value, double duration);
    void dash(Unit& u, double dx, double dy, double distance, double duration, bool still = false);
    void die(Unit& t, Unit* killer);
    Unit* choose_target(Unit& u);
    void think(Unit& u);
    void advance(Unit& u);
    void separate();
    void upkeep(Unit& u);
    void mend(Unit& u);                    // plaies ouvertes : refermées par les soins, ou payées à l'heure dite
    int party(const Unit& u) const;        // joueurs entrés contre `u`, debout ou à terre
    void tick_zones();

    // La Trame, dans talents.cpp. Une unité sans aucun point posé ne passe par aucune de ces règles.
    double stat(const Unit& u, Stat which) const;
    bool holds(const Unit& u, const Unit* other, When when, St status) const;
    double sum(const Unit& u, const Unit& other, Side side) const;
    double woven(const Unit& u, const Unit& t, bool pair) const;
    void fire(Unit* u, Moment moment, Unit* other = nullptr, const std::string& ability = {});
    std::vector<Unit*> whom(Unit& u, Unit* other, const Deed& d);
    void deed(Unit& u, Unit* other, const Deed& d, const std::string& node);
    double fair(const Unit& t) const;
    void ward(Unit& t, double amount, double duration);
    void after(Unit& u, const Action& a, Unit* other, double dealt);
    void felt(Unit& u, Unit& t, double lost, double absorbed, bool crit, bool dot);
    void fell(Unit& t, Unit* killer);
    void spill(Unit& u, Unit& t, double over);
};

}  // namespace aelyra
