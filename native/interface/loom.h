// Compétences : la Trame d'une école d'arme, pendue à l'arme couchée comme les fils d'un métier à poids.
//
// On compose un brouillon aussi longtemps que l'on veut, puis on le valide d'un coup. Une seule demande part, `weave`, avec l'école
// et l'arbre entier écrit en chiffres : le serveur relit tout et ne croit jamais l'écran (Realm::weave, native/zone). L'écran lit les
// mêmes règles que lui (../combat/pattern.h) : il dit donc d'avance, avec les mots du serveur, ce qui manque à un point.
#pragma once
#include "pieces.h"

namespace aelyra::ui {

struct Weave {                                  // ce que le serveur garde d'un personnage
    std::string class_id;                       // école portée : la seule dont l'arbre se change
    int level = 1;
    std::map<std::string, std::string> codes;   // école → un chiffre par point, pour celles où quelque chose est cousu
};

class Loom final : public Board {
public:
    static constexpr int kSchools = 5, kPoints = TalentTree::kPoints, kBranches = TalentTree::kBranches, kBranch = 10, kStrata = 6, kRanks = 3, kAdvices = TalentTree::kAdvices;

    static bool fits(const Catalog& catalog) { return catalog.talents.size() == size_t(kSchools); }   // sans ses cinq arbres, cet écran n'existe pas
    explicit Loom(const Catalog& catalog);
    const char* id() const override { return "Competences"; }
    bool feed(const std::string& what, const Json& data) override;

    // Faux, sans rien changer, si l'école est inconnue ou si un arbre ne tient pas dans ce niveau. Appeler refresh() ensuite.
    // Un brouillon en cours reste s'il tient encore : gagner un niveau pendant que l'on compose n'efface rien.
    bool woven(const Weave& state);
    void show(int school);                      // regarder une autre école

    int shown() const { return shown_; }
    bool mine() const { return worn_ >= 0 && shown_ == worn_; }
    const std::vector<int>& ranks() const;      // rangs montrés : le brouillon pour l'école portée, ce qui est cousu pour les autres
    int left() const;                           // points encore libres
    bool changed() const { return worn_ >= 0 && draft_ != kept_[size_t(worn_)]; }
    int chosen() const { return focus_.zone("Point").at; }

protected:
    void settle() override;
    void draw() override;
    bool press(const std::string& zone, int index) override;
    bool second(const std::string& zone, int index) override;
    bool key(Act action) override;
    bool click(const std::string& widget) override;
    void leave() override;
    void confirmed(const std::string& tag, long long n) override;
    void answered(const Demand& sent, bool ok, const std::string& reason) override;

private:
    const TalentTree& tree() const { return catalog_.talents[size_t(shown_)]; }
    bool refuse(const std::string& why) { notice_ = why; cue("Refuser"); return true; }
    std::string need(int point) const;          // ce qui ferme ce point, avec les mots du serveur ; vide s'il est ouvert
    bool sew(int point);
    bool unpick(int point);
    bool follow(int advice);
    bool send();
    bool reset(const std::vector<int>& ranks);
    std::vector<int> advised(int advice) const; // ce que donne un arbre conseillé, au niveau d'aujourd'hui
    int step(Act direction) const;              // point voisin du point choisi, −1 s'il n'y en a pas
    void draw_header();
    void draw_points();
    void draw_card();
    void draw_side();

    int shown_ = 0, worn_ = -1, level_ = 1, over_ = -1;   // worn_ : école portée, −1 tant que le serveur n'a rien dit ; over_ : point sous la souris
    std::vector<std::vector<int>> kept_;                  // par école, ce que le serveur a cousu
    std::vector<int> draft_;
    std::vector<std::string> icons_;                      // par école
};

}  // namespace aelyra::ui
