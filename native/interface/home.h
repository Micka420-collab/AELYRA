// Ma demeure : poser, déplacer, tourner et ranger ses meubles, choisir sa salle, ses murs et ses sols.
//
// Tout se fait d'abord sur un brouillon. « Valider » envoie la disposition entière en une seule demande, que le serveur accepte
// ou refuse d'un bloc. Le monde reste visible : l'hôte dit ce que vise la souris (aim), puis dessine ce que rendent sights() et look().
#pragma once
#include <optional>
#include <set>

#include "furnish.h"
#include "pieces.h"

namespace aelyra::ui {

struct HomeRoom {                                                 // une salle du plan, bâtie ou non
    Room plan;
    bool built = false;
    std::string walls, floors;
    Layout layout;                                                // ce que garde le serveur
};
struct HomeState {
    std::string id, name;
    bool guild = false, may_decorate = false, may_build = false;  // droits « decorate » et « build » de la personne
    std::vector<HomeRoom> rooms;
    std::map<std::string, long long> stock;                       // sac de la personne, ou coffre de guilde si la demeure est à elle
    long long gold = 0, chest = 0;                                // or de la personne ; or du propriétaire, qui paie les salles
    bool may_spend = true;                                        // chez une guilde : bâtir prend dans le trésor
    long long spare = -1;                                         // ce que son rang peut encore dépenser aujourd'hui ; −1 : sans limite
};
struct Sight {                                                    // un meuble tel qu'il faut le montrer
    Placed at;
    Piece size;
    int row = -1;                                                 // rang dans draft() ; −1 pour un meuble neuf encore en main
    bool chosen = false, held = false, possible = true, blocks = false, pointed = false;   // blocks : gêne le meuble en main
};
struct Surfaces { std::string walls, floors; bool preview = false; };
struct HomeCamera { int quarter = 0, zoom = 1; bool above = false; };   // quarter : 0 depuis la porte, puis la gauche, le fond, la droite

class Home final : public Board {
public:
    static constexpr int kCases = 10, kTabs = 5, kRooms = 4, kFixed = 16, kTools = 6, kActs = 3, kHistory = 32, kZooms = 3;

    explicit Home(const Catalog& catalog);
    const char* id() const override { return "Demeure"; }
    bool feed(const std::string& what, const Json& data) override;
    std::string grab(const std::string& widget) override;
    bool drop(const std::string& from, const std::string& to) override;
    std::string scene() const override;

    void rules(const HomeRules& rules) { rules_ = rules; list(); }
    void house(const HomeState& state);                           // à chaque changement ; le brouillon de la même salle est gardé, et reçoit ce que d'autres y ont fait
    void favorites(const std::set<std::string>& items) { favorites_ = items; list(); }
    bool enter(const std::string& room);                          // salle bâtie ; abandonne le brouillon de la précédente
    bool show(const std::string& item);                           // choisit cet objet, posé ou non

    void aim(double x, double z, int row);                        // sol visé, en mètres, et meuble touché (−1 : aucun)
    void aim_away() { aimed_ = false; pointed_ = -1; }            // la souris a quitté la salle
    bool lift(int row);                                           // prend ce meuble en main, sans qu'il saute sous la souris
    bool release() { return hand_.on && pose(); }

    const HomeRoom* room() const;
    const Layout& draft() const { return draft_; }
    const Verdict& verdict() const { return verdict_; }           // du meuble en main, à sa place actuelle
    bool holding() const { return hand_.on; }
    const Placed& held() const { return hand_.at; }
    std::vector<Sight> sights() const;
    Surfaces look() const;
    HomeCamera camera() const { return camera_; }
    double grid() const { return magnet_ ? step() : 0; }          // pas de la grille aimantée, 0 si elle est coupée
    int changes() const;
    long long left(const std::string& item) const;                // encore dans le sac, une fois le brouillon posé

protected:
    void settle() override;
    void draw() override;
    bool press(const std::string& zone, int index) override;
    bool second(const std::string& zone, int index) override;
    bool key(Act action) override;
    bool click(const std::string& widget) override;
    bool wheel(const std::string& widget, int by) override;
    void leave() override;
    bool back() override;
    void moved(const std::string& zone, int index) override;
    void wrote(const std::string& field, const std::string& text) override;
    void confirmed(const std::string& tag, long long value) override;
    void answered(const Demand& sent, bool ok, const std::string& reason) override;
    void rest() override { if (hand_.on) let_go(); aim_away(); Board::rest(); }     // le brouillon reste, rien en main

private:
    enum class Kind : uint8_t { None, Stock, Here, Walls, Floors };
    struct Pick { Kind kind = Kind::None; std::string id; int row = -1; };
    enum class Deed : uint8_t { Move, Place, Turn, Store, Drop, Favorite, Style };
    struct Option { Deed deed = Deed::Move; std::string text, image, why; };   // why : raison de ne pas pouvoir
    struct Hand { bool on = false; int row = -1; Placed at; double dx = 0, dz = 0; };

    void list();                                                  // refait la rangée de cases
    void tab(int index);
    bool belongs(const std::string& item, int tab) const;
    Pick pick() const;
    void choose(Kind kind, const std::string& id, int row = -1);
    std::vector<Option> options() const;
    bool perform(Deed deed);
    std::string no_right(const char* verb = "estate.furnish") const;     // ce qui manque pour le demander, ou rien

    bool take(int row);
    bool take_new(const std::string& item);
    void judge();                                                 // refait verdict_
    void follow(double x, double z);
    void nudge(Act direction);
    void turn(int way);                                           // 1 dans le sens du cap, −1 dans le sens des aiguilles
    bool pose();
    void let_go();
    bool store();
    void lean(Placed& p, double nx, double nz) const;             // adosse une pièce plate au mur qu'elle touche
    Placed spot(const std::string& item) const;
    double step() const { return fine_ ? .05 : .25; }
    Layout others() const;

    void edit_draft(Layout next);                                 // seule porte vers le brouillon : garde l'historique
    void travel(std::vector<Layout>& from, std::vector<Layout>& to, const char* nothing);
    std::string blocked() const;                                  // raison de ne pas pouvoir valider
    void blend_in(const Layout& next);                            // la salle a changé pendant le brouillon : garde le travail des deux
    std::vector<std::string> torn() const;                        // noms des meubles changés des deux côtés, là où le brouillon dit encore autre chose
    void validate(const std::string& seen = "");                 // `seen` : les meubles disputés que la question a nommés
    void ask_style();
    void ask_room(int index);
    void look_from(int way);

    void draw_rooms();
    void draw_tools();
    void draw_cases();
    void draw_panel();
    void draw_state();

    HomeRules rules_;
    HomeState home_;
    std::string room_, search_;
    Layout saved_, draft_;                                        // gardée par le serveur, et en cours ici
    std::string known_;                                           // l'aménagement du serveur tel qu'on le connaît : il refuse un brouillon parti d'un autre
    std::optional<Layout> asked_;                                 // la dernière demandée, tant que le serveur ne l'a pas gardée
    std::set<std::string> torn_;
    std::vector<Layout> undo_, redo_;
    std::vector<Pick> cases_;
    std::set<std::string> favorites_;
    Hand hand_;
    Verdict verdict_;
    std::vector<int> touched_;                                    // rangs de draft_ qui gênent le meuble en main
    int tab_ = 0, pointed_ = -1;
    bool fine_ = false, magnet_ = true, aimed_ = false;
    Point aim_;
    HomeCamera camera_;
};

}  // namespace aelyra::ui
