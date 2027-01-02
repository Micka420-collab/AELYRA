// Inventaire et équipement : le sac rangé par usage, ce que l'on porte, et ce qu'une pièce changerait.
//
// Les chiffres du personnage viennent du serveur (native/combat, Reference::character). Pour comparer deux pièces, l'écran
// reçoit ce que chacune apporte dans son emplacement ; il ne fait que la différence.
#pragma once
#include <array>
#include <set>

#include "pieces.h"

namespace aelyra::ui {

struct Boost { double hp = 0, power = 0; };                       // ce qu'une pièce apporte à la personne qui la porte
struct Figures { double hp = 0, power = 0, armor = 0, speed = 0; };
struct Wear { double share = 0; long long cost = 0; bool worn_out = false; };   // usure, de 0 à 1, et prix de la réparation

class Inventory final : public Board {
public:
    static constexpr int kCols = 8, kRows = 7, kSlots = 4, kTabs = 7, kStats = 4;

    explicit Inventory(const Catalog& catalog);
    const char* id() const override { return "Inventaire"; }
    bool feed(const std::string& what, const Json& data) override;
    std::string grab(const std::string& widget) override;
    bool drop(const std::string& from, const std::string& to) override;

    void hero(const std::string& name, const std::string& path, const std::string& class_id, int level);
    void bag(const std::map<std::string, long long>& items);      // une pièce portée n'est plus dans le sac
    void gold(long long value) { gold_ = value; }
    void worn(const std::map<std::string, std::string>& gear);    // emplacement → objet
    void figures(const Figures& now, const std::map<std::string, Boost>& boosts) { figures_ = now; boosts_ = boosts; }
    void wear(const Wear& wear) { wear_ = wear; }
    void meal(const std::string& item, long long until) { meal_ = item; meal_until_ = until; }

    bool show(const std::string& item);                           // choisit cet objet, dans le sac ou sur soi
    std::string chosen() const;                                   // vide si la case est libre
    const std::vector<std::string>& listed() const { return shown_; }

protected:
    void settle() override;
    void draw() override;
    bool press(const std::string& zone, int index) override;
    bool second(const std::string& zone, int index) override;
    bool key(Act action) override;
    bool click(const std::string& widget) override;
    bool back() override;
    void moved(const std::string& zone, int index) override;
    void wrote(const std::string& field, const std::string& text) override;
    void confirmed(const std::string& tag, long long value) override;
    void rest() override { Board::rest(); held_ = {}; }
    void tick() override;

private:
    enum class Sort : uint8_t { Use, Rarity, Name, Count, End };
    struct Offer { std::string text, verb; std::vector<std::string> args; std::string why; };   // why : raison de ne pas pouvoir

    void list();                                                  // refait le contenu de la grille
    void tab(int index);
    void sort(Sort order);
    Offer offer(const std::string& item, int slot) const;         // slot : emplacement si l'objet est porté, -1 sinon
    bool other_class(const std::string& item) const;
    bool send(const Offer& offer);
    void ask_repair();
    std::string at(const std::string& zone, int slot) const;      // objet montré par cette case, vide sinon
    void draw_hero();
    void draw_stats(const std::string& item, int slot);
    void draw_meal();
    void draw_item(const std::string& item, int slot);
    static int slot_of(const std::string& name);
    std::string chosen_in_bag() const;
    static constexpr double kRailRun = 443;                       // course du curseur, comme dans la fiche

    std::string name_, path_, class_;
    int level_ = 1, tab_ = 0;
    Sort sort_ = Sort::Use;
    long long gold_ = 0, meal_until_ = 0;
    std::map<std::string, long long> bag_;
    std::set<std::string> fresh_;                                 // arrivés depuis la dernière fois, pas encore regardés
    std::set<std::string> owned_;                                 // sac et tenue au dernier passage : une pièce que l'on retire n'est pas une trouvaille
    bool known_ = false, from_gear_ = false;                      // from_gear_ : la fiche montre une pièce portée
    std::array<std::string, kSlots> worn_;
    std::map<std::string, Boost> boosts_;
    Figures figures_;
    Wear wear_;
    std::string meal_, search_;
    std::vector<std::string> shown_;
    std::pair<std::string, std::string> held_;                    // case prise à la souris, et l'objet qu'elle montrait alors
};

}  // namespace aelyra::ui
