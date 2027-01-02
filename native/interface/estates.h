// Domaines : le registre des lieux où l'on peut s'installer, ville par ville, et ce que l'on possède déjà.
//
// Les terrains sont instanciés : personne ne peut prendre celui d'un autre. Le registre arrive une fois ; ce que possèdent la
// personne et sa guilde arrive à chaque changement. L'écran dit le prix, les limites et la raison d'un refus avant d'essayer,
// à partir de ces données ; le serveur décide.
#pragma once
#include <set>

#include "pieces.h"

namespace aelyra::ui {

enum class EstateKind : uint8_t { House, Pen, GuildHouse, Headquarters };

struct EstateRoom { std::string id, name; double width = 0, depth = 0; long long price = 0; int furniture = 0; };
struct EstateOffer {
    std::string id, name, after;              // after : offre que celle-ci agrandit, vide si elle s'achète
    EstateKind kind = EstateKind::House;
    bool guild = false, forever = false;      // forever : ne se revend pas
    long long price = 0;
    int places = 0, objects = 0, plinths = 0, members = 0;
    std::vector<EstateRoom> rooms;
};
struct EstatePlot { std::string id, town, zone, offer; double width = 0, depth = 0; };
struct EstateTown { std::string id, name, trade; std::vector<std::string> zones, specialties; bool open = false; };   // open : hors des villes, on y achète de partout
struct EstateRank { std::string id, name; bool build = false, sell = false, draw = true; long long per_day = -1; };   // draw : dépense le trésor, au plus per_day par jour, −1 sans limite
struct EstateRules {
    std::vector<long long> steps;             // prix de la première maison, de la deuxième…, en multiples du prix de base
    std::map<std::string, int> most;          // sorte (house, nook, pen, guild_pen, guild_house, guild_hq) → nombre au plus
    double refund = 0, discount = 0;          // part rendue à la vente ; remise des marchands sur les spécialités
    int friends = 0, members = 0;             // amis au plus ; membres d'une guilde sans quartier général
    std::vector<EstateRank> ranks;
};
struct EstateRegistry { std::vector<EstateTown> towns; std::vector<EstateOffer> offers; std::vector<EstatePlot> plots; EstateRules rules; };

struct Holding {
    std::string id, plot, offer, access;      // access : private, friends, guild ou public
    bool guild = false;
    long long paid = 0;
    std::vector<std::string> friends;
    std::set<std::string> rooms;
    int furniture = 0, animals = 0, places = 0, objects = 0;   // meubles posés ; animaux, places qu'ils prennent, objets d'enclos
    int fresh = -1, finishes = -1;            // objets d'enclos qui n'ont jamais servi, murs et sols payés à part ; −1 : le serveur ne l'a pas dit
};
struct EstateGuild {
    std::string name, rank;                   // name vide : pas de guilde
    long long gold = 0, day = -1, spent = 0;  // spent : or du trésor sorti ce jour-là par cette personne, retraits et travaux ; day vaut −1 si le serveur ne l'a pas dit
    int members = 0, shown = 0;               // shown : victoires exposées
};

class Estates final : public Board {
public:
    static constexpr int kTowns = 7, kRows = 9, kLots = 4, kAccess = 4, kPeople = 4, kLines = 5, kLimits = 6, kSpecialties = 3;

    explicit Estates(const Catalog& catalog);
    const char* id() const override { return "Domaines"; }
    bool feed(const std::string& what, const Json& data) override;

    void registry(EstateRegistry registry);
    void hero(const std::string& name, long long gold, const std::string& town) { name_ = name; gold_ = gold; here_ = town; }   // town vide : hors des villes
    void guild(const EstateGuild& guild) { guild_ = guild; }
    void holdings(std::vector<Holding> held);
    void known(std::vector<std::string> names);                   // guilde et groupe, proposés à la liste d'amis

    bool show(const std::string& place);                          // un lieu possédé, un terrain ou une ville
    const EstatePlot* plot() const;                               // terrain choisi
    const Holding* held() const;                                  // lieu choisi s'il est à toi ou à ta guilde
    int listed() const { return int(lines_.size()); }
    long long price() const;                                      // ce que coûterait le terrain choisi, aujourd'hui
    std::string refusal() const;                                  // pourquoi il ne peut pas être acheté, vide si rien ne s'y oppose

protected:
    void answered(const Demand& sent, bool ok, const std::string& reason) override;
    void rest() override;
    void settle() override;
    void draw() override;
    void tick() override;
    bool press(const std::string& zone, int index) override;
    bool second(const std::string& zone, int index) override;
    bool key(Act action) override;
    bool back() override;
    void moved(const std::string& zone, int index) override;
    void wrote(const std::string& field, const std::string& text) override;
    void confirmed(const std::string& tag, long long value) override;
    std::string dialog_note(const std::string& tag, long long value) override;

private:
    struct Line { int plot = -1, held = -1; };
    // Une demande possible. why : raison de ne pas pouvoir ; price : or qui sort, ou qui revient pour une vente ; never : ni un voyage, ni de l'or, ni demain n'y changeraient rien.
    struct Deal { std::string verb; std::vector<std::string> args; std::string why; long long price = 0; bool guild = false, never = false; };
    struct Lot { std::string name, detail, state; Deal deal; };   // une pièce ou une taille ; deal vide si elle ne s'achète pas maintenant
    enum class Tie : uint8_t { Friend, Known, Typed };
    struct Person { std::string name; Tie tie = Tie::Known; };

    const EstateOffer* offer(const std::string& id) const;
    const EstatePlot* plot(const std::string& id) const;
    const EstateTown* town(const std::string& id) const;
    const EstateTown* town_shown() const;
    const Holding* holding(const std::string& id) const;
    std::string kind_of(const EstateOffer& offer) const;          // clé de la limite
    int count(const std::string& kind) const;
    long long purse(bool guild) const { return guild ? guild_.gold : gold_; }
    long long base(const EstateOffer& offer) const;               // multiple du prix de base demandé aujourd'hui
    std::string where(const EstatePlot& plot) const;
    const EstateRank* own_rank() const;
    long long left_today(const EstateRank& rank) const;           // ce que ce rang peut encore dépenser aujourd'hui
    std::string ranks(bool sell, long long price) const;          // ceux qui peuvent vendre, ou bâtir à ce prix
    std::string barred(bool guild, bool sell, long long price = 0) const;   // raison du rang, vide si le rang suffit
    std::string unpaid(long long price, bool guild) const;        // ce qui empêche de payer, vide si rien
    Deal buy(const EstatePlot& plot, bool anywhere = false) const;   // anywhere : comme si l'on était déjà sur place
    Deal sell(const Holding& held) const;
    Deal enter(const Holding& held) const;
    Deal today(const std::string& verb, const std::vector<std::string>& args) const;   // une demande préparée ou partie, au prix d'aujourd'hui ; vide si le lieu n'est plus là
    std::string sale(const Holding& held) const;                  // ce que rend une vente
    std::string lost(const Holding& held) const;                  // et ce qu'elle perd, vide si rien
    std::vector<Lot> lots(const EstatePlot& plot, const Holding* held) const;

    void list();                                                  // refait les lignes du milieu
    void find();                                                  // remet le choix sur le même lieu
    void go_town(int index);
    void go_panel(int index);
    bool perform();                                               // geste principal du lieu choisi
    bool propose_buy();
    bool propose_lot(int index);
    bool propose_sell();
    bool open_to(int index);
    bool person(int index);
    bool refuse(const std::string& why);
    bool send(const Deal& deal);
    void pay(const Deal& d);
    void gather();                                                // le nom écrit, les amis, puis les connaissances
    int seat(const std::string& name) const;                      // rang d'une personne dans la liste montrée, −1 si absente
    void befriend(const std::string& place, const std::string& name, bool on);
    void unfilter(const std::string& name);
    const char* mark(const std::string& zone, int slot) const;
    void draw_choice(const std::string& zone, int slot, const char* name, const char* icon, bool chosen);
    void draw_towns();
    void draw_town();
    void draw_rows();
    void draw_limits();
    void draw_place();
    void draw_visits(const Holding& held);
    void draw_help();

    static constexpr double kRailRun = 388, kPeopleRun = 86;      // courses des curseurs, comme dans la fiche

    EstateRegistry book_;
    std::vector<Holding> held_;
    std::vector<std::string> known_;
    std::vector<Line> lines_;
    std::vector<Person> people_;
    EstateGuild guild_;
    std::string name_, here_, typed_, pick_plot_, pick_held_;
    std::string scope_;                                           // lieu et filtre de people_
    std::map<std::string, std::string> written_;                  // personne demandée → ce que montrait le champ à ce moment
    long long gold_ = 0;
    bool met_ = false;                                            // les lieux possédés sont arrivés au moins une fois
    int town_ = 0, panel_ = 0;                                    // town_ : 0 pour « Mes lieux » ; panel_ : 0 le lieu, 1 qui entre
    Deal asked_;                                                  // ce que montre la question ouverte
    std::string offered_;                                         // phrase à dire si la question ouverte est acceptée
    std::string told_;                                            // ce que la question de vente a dit rendre et perdre
    long long day_ = 0;                                           // jour montré : la limite du trésor repart à chaque jour
};

}  // namespace aelyra::ui
