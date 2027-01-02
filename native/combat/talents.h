// La Trame : l'arbre de compétences de chaque classe. Suit tools/combat/talents.py fonction par fonction.
//
// Un personnage gagne un point par niveau et le place hors combat. Un arbre tient dans un patron, une courte suite de
// chiffres : un rang par point, dans l'ordre du fichier. C'est la seule forme qu'un client envoie, et elle est relue en
// entier à chaque fois. Le niveau seul dit combien de points elle peut contenir.
#pragma once
#include <array>

#include "combat.h"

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
enum class Knot { Stitch, Motif, Seam, Master };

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
    struct Node {
        std::string id;
        Knot kind = Knot::Stitch;
        int branch = -1, stratum = 0, left = -1, right = -1;  // une couture relie deux branches et n'est dans aucune
        std::vector<std::pair<Stat, double>> stats;
        std::vector<std::pair<std::string, Json>> mods;       // technique, puis changement écrit comme ceux des mutations
        std::vector<std::pair<Side, Bonus>> sides;
        std::vector<std::pair<std::vector<Moment>, Trigger>> on;
    };
    struct Tree {
        int branches = 0;
        std::vector<Node> nodes;
    };
    struct Gate { int level = 0, spent = 0; };

    bool load(const Json& table, std::string& error);
    const Tree* tree(const std::string& class_id) const;
    // Points gagnés à ce niveau. Le niveau suffit à les recompter : rien d'autre ne les donne ni ne les reprend.
    int points(int level) const { return per_level_ * (level - 1); }
    // Patron écrit vers un rang par point. Refuse tout ce qui n'est pas un chiffre simple, puis tout arbre interdit à ce niveau.
    bool decode(const Tree& tree, const std::string& code, std::vector<int>& ranks, std::string& error) const;
    bool check(const Tree& tree, int level, const std::vector<int>& ranks, std::string& error) const;
    // Réunit les effets. Rend nullptr quand rien n'est posé : le combat est alors celui d'avant la Trame.
    std::shared_ptr<const Woven> weave(const Tree& tree, const std::vector<int>& ranks, std::map<std::string, Json>& mods) const;
    // Le même patron sans les zéros de la fin : deux écritures du même arbre se gardent pareil.
    static std::string tidy(std::string code);

private:
    std::map<std::string, Tree> trees_;
    std::vector<Gate> strata_;
    Gate seam_;
    int per_level_ = 0, masters_ = 0;
    std::array<int, 4> ranks_{};  // rangs permis par sorte de point
};

// Soins, boucliers, ébranlement et dégâts qui durent : le même gain sur toutes les techniques de la classe.
void craft(Json& ability, const Woven& woven);
// Ajoute la Trame à une fiche déjà calculée.
void dress(Stats& sheet, const std::shared_ptr<const Woven>& woven);

// Écrits dans reference.cpp, pour lire les mêmes mots que les techniques.
bool read_status(const std::string& name, St& out);
bool read_fields(const Json& row, Effect& out, std::string& error);

}  // namespace aelyra
