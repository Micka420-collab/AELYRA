// Montures : l'écurie, les enclos et l'élevage. Soigner, équiper, faire muer, accoupler, et lire une lignée.
//
// L'écran ne connaît que ce que le serveur donne (herd.h). Le nombre des petits à naître et leurs robes n'en font pas partie :
// il montre des chances, calculées avec les vraies règles, et l'heure de la naissance.
#pragma once
#include <set>

#include "herd.h"
#include "pieces.h"

namespace aelyra::ui {

class Mounts final : public Board {
public:
    using Beast = herd::Beast;
    using Place = herd::Place;
    using HerdBook = herd::HerdBook;
    using HerdRules = herd::HerdRules;
    static constexpr int kRows = 10, kTabs = 5, kGestures = 7, kHarness = 4, kChecks = 7, kCommon = 4, kElders = 4, kThings = 12, kChoices = 5, kWaits = 4;
    enum Page : int { kAnimal, kMolt, kCouple, kLineage, kPen };
    enum class Sort : int { Species, Level, Name, Need, End };

    explicit Mounts(const Catalog& catalog);
    const char* id() const override { return "Montures"; }
    bool feed(const std::string& what, const Json& data) override;
    std::string grab(const std::string& widget) override;
    bool drop(const std::string& from, const std::string& to) override;

    // Pour Unreal : remplir le livre, puis `renew`. Un nouveau-né s'annonce de lui-même.
    bool rules(const Json& data, std::string& error) { return book_.rules.load(data, error); }
    HerdBook& book() { return book_; }
    void renew();

    bool show(const std::string& animal);                         // choisit cet animal dans la liste
    bool visit(const std::string& pen);                           // montre ce lieu ; vide pour l'écurie
    void turn(int page);

    const std::string& chosen() const { return who_; }            // vide si la liste montre un lieu
    int page() const { return who_.empty() && !rows_.empty() ? kPen : tab_; }   // un lieu n’a qu’une page
    std::vector<std::string> listed() const;                      // les animaux rangés à gauche, dans l'ordre
    std::vector<std::string> options() const { return options_; } // ce que propose le choix ouvert
    const std::string& mate() const { return mate_; }

private:
    enum class Pick : int { None, Food, Gear, Skin, Move, Stud, Mother, Father, Thing, Name };
    struct Row { int place = 0; std::string beast; };             // sans animal : le lieu lui-même
    struct Offer { std::string name, detail, count, icon, verb, why; std::vector<std::string> args; const Beast* beast = nullptr; };
    struct Cell { std::string text; bool ok = false; };

    void list();
    void sort(Sort order);
    void leaf(int page);
    void choose(int row);
    void choose_beast(const std::string& id);
    void open(Pick pick, int slot = 0);
    void shut();
    void fill();
    void pair_up();
    void enter();                                                 // va au premier groupe de la page

    double now() const { return double(now_) / 3600; }
    const Beast* beast() const { return book_.mine(who_); }
    const Place* place() const;
    std::array<const Beast*, 2> couple() const;                   // la mère, puis le père ; nul s'il en manque un
    std::string call(const Beast& a) const { return a.name.empty() ? "cet animal" : a.name; }
    std::string where(const std::string& pen) const;
    std::string why(const Offer& o) const { return !o.why.empty() || o.verb.empty() ? o.why : book_.why(o.verb, o.args, now()); }
    double drift(const Beast& a, int gauge) const;                // ce qu'une jauge gagne ou perd par heure
    double need(const Beast& a) const;
    std::string wait(const Beast& a, int gauge) const;
    Offer gesture(int index) const;
    Offer option(const std::string& id) const;
    Offer molt() const;
    Offer mating(const Beast* mother, const Beast* father) const;
    std::string toll() const;                                     // ce qu'une portée prend à chaque parent
    std::string form_name(const Beast& a) const;
    std::string ancestor(const std::string& zone, int index) const;
    Cell judge(const Beast& a, int rule) const;

    bool send(const Offer& offer);
    std::string thanks(const Request& order) const;               // ce que l'écran dira quand le serveur aura accepté
    void question(const Offer& offer, Dialog dialog);
    void ask_price();

    void answered(const Demand& sent, bool ok, const std::string& reason) override;
    void rest() override { Board::rest(); shut(); }
    void settle() override;
    void draw() override;
    bool press(const std::string& zone, int index) override;
    bool key(Act action) override;
    bool click(const std::string& widget) override;
    bool back() override;
    void moved(const std::string& zone, int index) override;
    void wrote(const std::string& field, const std::string& text) override;
    void confirmed(const std::string& tag, long long value) override;
    std::string dialog_note(const std::string& tag, long long value) override;
    void tick() override;

    void draw_back(const std::string& zone, int slot, bool chosen);
    void draw_robe(const std::string& widget, const std::string& family, const herd::Coat& coat);
    void draw_gauge(const std::string& widget, const std::string& name, const std::string& value, double part);
    void draw_check(const std::string& widget, bool ok, const std::string& text, bool known = true);
    void draw_rows();
    void draw_page();
    void draw_animal(const Beast& a);
    void draw_molt(const Beast& a);
    void draw_couple(const Beast& a);
    void draw_chances(const Beast& mother, const Beast& father);
    void draw_lineage(const Beast& a);
    void draw_kin(const std::string& widget, const std::string& role, const std::string& id);
    void draw_pen(const Place& p);
    void draw_choices();
    void draw_help();

    HerdBook book_;
    std::vector<Row> rows_;
    std::string who_, where_;                                     // l'animal choisi, sinon le lieu
    int tab_ = kAnimal, shape_ = 0;
    Sort sort_ = Sort::Species;
    std::string search_, mate_, name_;
    bool mate_picked_ = false, pollen_ = false;
    Pick pick_ = Pick::None;
    int slot_ = 0, from_at_ = 0;
    std::string from_ = "Ligne";                                  // où rendre le choix quand le panneau se ferme
    std::vector<std::string> options_;
    Request pending_;                                             // la demande telle que la question l'a montrée
    std::set<std::string> seen_, fresh_;                          // déjà connus ; arrivés depuis et pas encore regardés
    bool known_ = false, opened_ = false, birth_ = false;
};

}  // namespace aelyra::ui
