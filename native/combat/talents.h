// La Trame : l'arbre de compétences de chaque classe. Suit tools/combat/talents.py fonction par fonction.
//
// Un personnage gagne un point par niveau et le place hors combat. Un arbre tient dans un patron, une courte suite de
// chiffres : un rang par point, dans l'ordre du fichier. C'est la seule forme qu'un client envoie, et elle est relue en
// entier à chaque fois. Le niveau seul dit combien de points elle peut contenir.
#pragma once
#include <array>

#include "combat.h"
#include "pattern.h"

namespace aelyra {

enum class Stat : int {
    Hp, Power, Speed, Armor, EnduranceMax,            // fiche du personnage : les trois premiers en part, les deux autres en plus
    Healing, Shielding, Poise, Lasting,               // toutes les techniques de la classe
    EnduranceRegen, DodgeCost, DodgeWindow, CritChance, CritPower, PerfectWindow, Threat, ControlTaken, Accord, Overflow,  // lues pendant le combat
    Count
};
enum class When : int { Always, Shielded, Full, Echo, OtherLow, OtherFar, OtherStatus };
enum class Moment : int { Dodge, Evade, Perfect, Strike, Chain, Spend, Use, Interrupt, Stagger, Kill, Crit, Struck, Low, Broken, Mend, Loss, Count };
enum class Side : int { Dealt, Taken, Mended, Count };  // dégâts infligés, dégâts reçus, soins donnés
enum class Do { Gauge, Endurance, Cooldown, Damage, Heal, Shield, Poise, Status, Zone };
enum class Whom { Self, Other, Allies, Weakest, Foes, Around };

// Gain d'un côté, sous condition.
struct Bonus {
    When when = When::Always;
    St status = St::None;
    double value = 0;
};

// Ce que fait un point quand il s'éveille. `effect` garde les nombres, et tout le sol quand il en pose un.
struct Deed {
    Do type = Do::Gauge;
    Whom to = Whom::Self;
    Effect effect;
    double seconds = 0;
    std::string ability, affinity;  // technique à recharger, vide pour toutes
};

struct Trigger {
    std::string id, ability;        // vide : n'importe quelle technique
    When when = When::Always;
    St status = St::None;
    int each = 1;
    double every = 0;
    std::vector<Deed> deeds;
};

// Les effets des points posés, réunis une fois pour tout le combat.
struct Woven {
    std::array<double, size_t(Stat::Count)> stats{};
    std::array<std::vector<Bonus>, size_t(Side::Count)> sides;
    std::array<std::vector<Trigger>, size_t(Moment::Count)> on;
    double stat(Stat which) const { return stats[size_t(which)]; }
};

// Les arbres et leurs règles. Aucun état de joueur ici : un patron entre, une réponse sort.
class Trame {
public:
    struct Node : Pattern::Node {
        std::string id;
        std::vector<std::pair<Stat, double>> stats;
        std::vector<std::pair<std::string, Json>> mods;       // technique, puis changement écrit comme ceux des mutations
        std::vector<std::pair<Side, Bonus>> sides;
        std::vector<std::pair<std::vector<Moment>, Trigger>> on;
    };
    struct Tree {
        int branches = 0;
        std::vector<Node> nodes;
    };

    bool load(const Json& table, std::string& error);
    const Tree* tree(const std::string& class_id) const;
    // Points, étages et patrons : pattern.h, que l'écran lit aussi.
    int points(int level) const { return rules_.points(level); }
    bool decode(const Tree& tree, const std::string& code, std::vector<int>& ranks, std::string& error) const { return rules_.decode(tree.nodes, code, ranks, error); }
    bool check(const Tree& tree, int level, const std::vector<int>& ranks, std::string& error) const { return rules_.check(tree.nodes, tree.branches, level, ranks, error); }
    // Réunit les effets. Rend nullptr quand rien n'est posé : le combat est alors celui d'avant la Trame.
    std::shared_ptr<const Woven> weave(const Tree& tree, const std::vector<int>& ranks, std::map<std::string, Json>& mods) const;
    static std::string tidy(std::string code) { return Pattern::tidy(std::move(code)); }

private:
    std::map<std::string, Tree> trees_;
    Pattern rules_;
};

// Soins, boucliers, ébranlement et dégâts qui durent : le même gain sur toutes les techniques de la classe.
void craft(Json& ability, const Woven& woven);
// Ajoute la Trame à une fiche déjà calculée.
void dress(Stats& sheet, const std::shared_ptr<const Woven>& woven);

// Écrits dans reference.cpp, pour lire les mêmes mots que les techniques.
bool read_status(const std::string& name, St& out);
bool read_fields(const Json& row, Effect& out, std::string& error);

}  // namespace aelyra
