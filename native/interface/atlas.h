// Carte : la Ronde des Titans, Oréa, puis le plan de chaque lieu. On y entre et on en sort ; la carte ne déplace personne.
//
// Chaque feuille a son repère en mètres. `Sheet::link` fait passer dans celui de la feuille qui la contient. Un Titan marche :
// son lien dépend de l'heure et se calcule ici, sur la trace que donne le jeu (tools/world/ronde.py).
// Les repères visibles sont un nombre fixe de widgets réutilisés. Deux repères trop proches se rassemblent ; ils se séparent
// quand on rapproche la carte.
#pragma once
#include <array>

#include "pieces.h"

namespace aelyra::ui {

struct Pt { double x = 0, y = 0; };
using Affine = std::array<double, 6>;                                 // x' = a x + b y + c, y' = d x + e y + f

// Les neuf premières sortes se montrent et se cachent ; les zones restent toujours là.
enum class Spot : uint8_t { Quest, Party, Titan, Dungeon, Portal, Market, Plot, Ruin, Place, Zone, Count };

struct Risk { std::string name, brief; bool fight = false, consent = false, loss = false; };      // règles d'une sorte de zone
struct Find { std::string icon, name, value; };                                                 // ce qu'on trouve dans un lieu
struct ZoneInfo { std::string id, risk, text; int low = 1, high = 1; std::vector<Find> finds; };
struct Sheet {
    std::string id, name, parent, zone, text;                         // parent vide : la Ronde, ou un lieu que rien ne situe
    double north = 0;                                                 // degrés, sens horaire depuis le haut
    bool oriented = false, scaled = false, linked = false, titan = false;
    Affine link{1, 0, 0, 0, 1, 0};
};
struct Landmark {
    std::string id, name, sort, sheet, zone, to, twin, text;          // to : feuille où il mène ; twin : l'autre arche
    Spot kind = Spot::Place;
    Pt at;
    bool minor = false;                                               // simple lieu-dit
    bool everywhere() const { return kind == Spot::Zone && !zone.empty() && sheet == zone; }    // la zone est la feuille entière : aucun repère
    std::vector<Fact> facts;
    std::vector<Find> finds;
};
struct Call { std::string name, meets; double from = 0, to = 0; };    // arrêt d'un Titan, en secondes dans le tour ; meets : la ville croisée
struct Step { double x = 0, y = 0, yaw = 0; };
struct Titan { std::string zone; double lap = 0, offset = 0, step = 0; std::vector<Step> trace; std::vector<Call> calls; };
struct Outline { std::string sheet, zone; std::vector<Pt> ring; };     // tour d'une zone sur une feuille
struct Festival { std::string zone, name; int from = 0, to = 0; };    // jours de l'année
struct World {
    std::map<std::string, Risk> risks;
    std::map<std::string, ZoneInfo> zones;
    std::vector<Sheet> sheets;
    std::vector<Landmark> places;
    std::vector<Titan> titans;
    std::vector<Outline> outlines;
    std::vector<Festival> festivals;
    int year_days = 0;
};
struct Comrade { std::string name, zone; Pt at; };
struct Goal { std::string id, title, step, zone; Pt at; bool placed = false; };
struct Mark { std::string sheet, name; Pt at; };                      // repère personnel ; sheet vide : aucun

class Atlas : public Board {
public:
    static constexpr int kPins = 48, kRows = 8, kFinds = 4, kCrumbs = 4, kLines = 5, kKinds = int(Spot::Zone);
    static constexpr double kView = 608;                              // côté de la fenêtre de la carte, en points

    explicit Atlas(const Catalog& catalog);
    const char* id() const override { return "Carte"; }

    // Ce que le jeu envoie. Chaque fonction rend faux, sans rien changer, si une valeur est impossible.
    bool set_world(World world);
    bool set_hero(const std::string& zone, Pt at, double yaw);        // dans le repère de la carte de la zone, yaw de x vers y
    bool set_party(std::vector<Comrade> party);
    bool set_quest(Goal quest);                                       // id vide : aucune quête suivie
    bool set_mark(Mark mark);
    void set_owned(std::vector<std::string> plots) { owned_ = std::move(plots); refresh(); }
    void home();                                                      // ouvre la carte là où je suis
    bool show(const std::string& zone, const std::string& quest);     // depuis un autre écran
    bool window(double x, double w);                                  // partie visible de la carte sur un écran étroit

    bool feed(const std::string& what, const Json& data) override;
    bool explore(const std::string& widget, double x, double y, double dx, double dy, double zoom) override;

    const std::string& sheet() const { return sheet_; }
    const std::string& chosen() const { return chosen_; }
    const Mark& mark() const { return mark_; }
    double zoom() const { return look_.zoom; }
    struct Box { double x = 0, y = 0, w = 0, h = 0; };
    Box box() const;                                                  // place de l'image entière dans la fenêtre
    bool titan_at(const std::string& zone, Pt& at, double& yaw) const;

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
    void tick() override;

private:
    struct Look { double u = .5, v = .5, zoom = 1; };                 // centre de la vue, entre 0 et 1 dans l'image
    struct Pin { std::string id; double x = 0, y = 0; std::vector<std::string> under; bool small = false, named = false, quiet = false; double nx = 0, ny = 0; std::string line; };
    struct Row { std::string icon, name, value, target; };
    struct Deed { int what = 0; std::string label, target; };         // 0 rien, 1 changer de feuille, 2 montrer un lieu, 3 journal, 4 où je suis
    struct Passage { std::string name, meets; double wait = 0; bool here = false; };

    static bool load(const Json& data, World& out);
    const Sheet* find_sheet(const std::string& id) const;
    const Landmark* find(const std::string& id) const;
    const Titan* titan(const std::string& zone) const;
    const ZoneInfo* zone(const std::string& id) const;
    const Risk* risk(const std::string& zone) const;
    const MapInfo* chart() const;
    std::string icon_of(const Landmark& p) const;
    std::string sort_of(const Landmark& p) const;
    std::vector<Passage> passages(const Titan& t) const;

    bool link(const Sheet& s, Affine& m) const;
    bool carry(const std::string& from, const std::string& to, Affine& m) const;
    bool locate(std::string sheet, Pt at, const std::string& to, Pt& out, bool& exact) const;
    Pt place_of(const Landmark& p) const;
    bool seat(const std::string& sheet, Pt at, Pt& uv) const;         // place dans l'image de la feuille ouverte
    bool visible(const Landmark& p, Pt& uv) const;
    std::string distance(const std::string& sheet, Pt at) const;      // « 340 m au nord-est », vide si on ne peut pas la mesurer

    void hold();                                                      // la vue reste dans l'image
    void look_at(Pt uv);
    bool zoom_by(double factor, double x, double y);
    bool walk(Act direction);
    void find_me();
    void open_sheet(const std::string& id, const std::string& chosen);
    void choose(const std::string& id, bool center, bool travel = true);   // travel : ouvrir la feuille où il se trouve
    void cycle(int pin);
    bool toggle_mark(const std::string& sheet, Pt at, const std::string& name);
    bool mark_place(const Landmark& p);
    bool mark_here();                                                 // sous le pointeur ou sous le viseur
    int pin_near(double x, double y, double reach) const;
    std::string zone_under(Pt uv) const;
    Deed deed() const;
    bool act_deed();
    std::vector<std::string> path() const;                            // de la Ronde à la feuille ouverte
    std::vector<std::string> crumbs() const;
    const Landmark* mark_spot() const;

    bool too_far(const Landmark& p) const;
    bool step_aside(int host, double& x, double& y) const;
    void layout();
    void list_rows();
    void list_finds();
    void draw_map();
    void draw_pins();
    void draw_list();
    void draw_sheet();
    void draw_help();

    World world_;
    std::vector<Landmark> live_;                                      // quête et équipiers
    Goal quest_;
    std::vector<Comrade> party_;
    Mark mark_;
    std::string mark_id_;                                             // lieu sur lequel le repère est posé, s'il y en a un
    std::vector<std::string> owned_;
    std::string hero_zone_;
    Pt hero_;
    double hero_yaw_ = 0, win_x_ = 0, win_w_ = kView;

    std::string sheet_, chosen_, search_;
    Look look_;
    Pt aim_{.5, .5}, pointer_;                                        // viseur, dans l'image ; dernier point touché, dans la fenêtre
    bool details_ = false;                                            // des lieux attendent qu'on rapproche la carte
    bool keyed_ = false, pointed_ = false, aimed_ = false;            // aimed_ : on a montré un endroit précis, où poser un repère
    std::array<bool, size_t(kKinds)> kinds_;
    std::vector<Pin> pins_;
    std::vector<std::string> rows_;
    std::vector<Row> finds_;

    struct Way { bool known = false, exact = false; Affine m{}; };    // d'une feuille à la feuille ouverte
    const Way& way_from(const std::string& sheet) const;
    mutable std::map<std::string, Way> ways_;                         // valable pour une feuille et une heure
    mutable std::string ways_sheet_;
    mutable long long ways_time_ = -1;
};

}  // namespace aelyra::ui
