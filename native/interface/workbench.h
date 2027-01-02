// Atelier : fabriquer, soigner un ouvrage geste après geste, tremper une pièce de ville en ville, chercher les procédés perdus.
//
// L'écran annonce tout avant de demander : ce qui manque, le prix, ce que donnera chaque geste et le meilleur rang encore possible.
// Les calculs viennent du même livre que le serveur (crafts.h). Rien ne se décide ici.
#pragma once
#include <array>

#include "crafts.h"
#include "pieces.h"

namespace aelyra::ui {

class Workbench final : public Board {
public:
    enum Page : int { kMake, kWork, kTemper, kLost };
    static constexpr int kRows = 9, kTabs = 4, kTrades = 5, kNeeds = 4, kCosts = 3, kMoods = 4, kGrades = 4, kHolds = 12, kActs = 4, kSteps = 5, kGains = 3, kAsks = 3, kAmong = 8, kSlots = 4, kNotes = 12;
    struct Row {                                                 // une recette, une pièce ou un procédé
        std::string id;
        bool worn = false;                                       // une pièce que l'on porte : elle se trempe sans l'enlever
        bool operator==(const Row& o) const { return id == o.id && worn == o.worn; }
    };

    explicit Workbench(const Catalog& catalog);
    const char* id() const override { return "Atelier"; }
    bool feed(const std::string& what, const Json& data) override;
    std::string grab(const std::string& widget) override;
    bool drop(const std::string& from, const std::string& to) override;

    // Pour Unreal : les règles une fois, puis l'état à chaque nouvelle. Faux, sans rien changer, si une valeur est fausse.
    bool rules(const Json& data, std::string& error);
    bool state(const Json& data);
    bool show_recipe(const std::string& recipe);
    bool show_piece(const std::string& item);
    bool show_uses(const std::string& material);                 // les recettes qui en demandent
    void turn(int page);

    int page() const { return tab_; }
    const std::vector<Row>& rows() const { return rows_; }       // la liste de gauche, dans l'ordre
    const Row& chosen() const { return at_[size_t(tab_)]; }
    const craft::CraftDesk& desk() const { return desk_; }
    std::vector<std::string> laid() const;                       // matières posées pour le procédé choisi ; vide : place libre
    int step() const { return step_; }                           // couture regardée, de 0 à 4
    bool finished() const { return over_; }                      // le résultat d'un ouvrage est à l'écran

private:
    struct Spot { int tab = kMake, step = 0; Row row; };         // où revenir après avoir regardé la recette d'une matière

    int pages() const { return can("lost.try") ? kTabs : kTabs - 1; }   // un serveur sans procédés perdus n'en montre pas l'onglet
    void renew();
    void list(bool asked);                                       // `asked` : la personne vient de changer le tri ou l'onglet
    bool fits(const craft::Recipe& r) const;
    bool doable(const craft::Recipe& r) const { return desk_.why("craft.make", {r.id, "1"}).empty(); }
    void pick(int tab, const Row& row);                          // ce que cet onglet montre, et la couture à regarder
    void leaf(int page);
    void home();                                                 // premier groupe utile de l'onglet
    void enter();                                                // de la liste à la page
    void open(const craft::Recipe& r);
    void visit(const std::string& recipe);                       // la recette d'une matière, avec de quoi revenir
    void pop();
    void shut();                                                 // referme le résultat d'un ouvrage
    void neighbour(int by);

    const craft::Recipe* recipe() const { return tab_ == kMake ? desk_.book().recipe(chosen().id) : nullptr; }
    const craft::Process* process() const { return tab_ == kLost ? desk_.process(chosen().id) : nullptr; }
    std::vector<std::string>& draft(const craft::Process& p);
    std::string asked(const std::string& zone, int index) const;     // la matière d'une ligne de « Matiere » ou de « Demande »
    std::string looked(const std::string& zone) const;           // la matière que l'on regarde dans ce groupe, sous la souris ou au clavier
    std::string studied() const;                                 // ce que montre la fiche : la matière que l'on regarde, sinon l'objet de la recette
    bool ahead(::aelyra::Tempering& out) const;                  // la couture regardée, si elle reste à poser
    int aim() const;                                             // geste regardé, à la souris ou au clavier ; −1 sinon
    std::string gesture(int index) const;                        // identifiant du geste d'une carte
    Request tempering() const;                                   // la demande de trempe de la pièce choisie, au prix montré
    Request trying(const craft::Process& p) const;

    bool refuse(const std::string& reason);
    bool busy() const;                                           // le dernier geste n'est pas encore revenu du serveur
    bool go(const Request& order);                               // vérifie, puis demande
    void send(const Request& order);
    std::string thanks(const Request& order) const;
    void question(const Request& order, Dialog dialog);
    bool make();
    bool begin(const craft::Recipe& r);
    bool play(int index);
    bool finish();
    bool dip();
    bool undo();
    bool learn();

    void rest() override { Board::rest(); over_ = false; trail_.clear(); settled_ = false; }
    void answered(const Demand& sent, bool ok, const std::string& reason) override;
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
    std::string dialog_note(const std::string& tag, long long value) override;

    void draw_thing(const std::string& widget, const std::string& item);
    void draw_back(const std::string& zone, int slot, bool chosen);
    void draw_note(const std::string& widget, const std::string& text, bool alarm);
    std::string piles(const std::vector<craft::Pile>& list) const;   // « Fil décousu ×2, Bain de marée »
    std::string sign(const std::string& mood) const;             // l'image d'une humeur
    void draw_head();
    void draw_rows();
    void draw_book();
    void draw_make();
    void draw_sheet(const craft::Recipe& plan);
    void draw_work();
    void draw_measure(const std::string& name, const std::string& label, int is, int then, int goal, bool scored);
    void draw_acts(const ::aelyra::Work& work);
    void draw_temper();
    void draw_steps(const std::string& item);
    void draw_lost();
    void draw_over();
    std::string almost() const;
    void draw_help();

    craft::CraftDesk desk_;
    int tab_ = kMake, step_ = 0, trade_ = 0;
    bool doable_ = false;
    std::string search_;
    std::vector<Row> rows_;
    std::array<Row, kTabs> at_;                                  // le choix de chaque onglet
    std::set<std::string> ready_;                                // recettes à portée au dernier tri : la liste ne bouge pas sous la main
    bool settled_ = false;                                       // le tri a déjà été fait depuis l'ouverture
    std::vector<Spot> trail_;
    std::map<std::string, std::vector<std::string>> draft_;      // procédé -> ce que l'on a posé
    std::map<std::string, std::set<std::string>> aside_;         // procédé -> matières écartées par la personne, pour s'y retrouver
    Request pending_;                                            // la demande telle que la question l'a montrée

    Row follow_;                                                 // la pièce que l'on trempe, sous son prochain nom
    long long followed_ = 0;                                     // combien on en avait déjà
    std::string seeking_;                                        // procédé dont on attend l'essai
    ::aelyra::Work before_;                                      // l'ouvrage au moment du dernier geste envoyé
    long long sent_at_ = 0;
    bool opened_ = false, starting_ = false, ending_ = false, stale_ = false, over_ = false;
    Work ended_;                                                 // l'ouvrage tel que le dernier geste le laisse,
    craft::Outcome result_;                                      // ce qu'il donne, et si ce chef-d'œuvre a déjà un premier nom
    bool engraved_ = false;
    int hope_ = 0;                                               // meilleur rang encore possible, calculé une fois par état
};

}  // namespace aelyra::ui
