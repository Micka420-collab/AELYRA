// Le Comptoir des Marées : bourse et compte, envois d'or, coffres partagés, verrou.
//
// L'écran ne tient aucun solde. Il reçoit ce que le serveur lit à la personne (tools/estate/bank.py) et les réglages de
// design/data/economy.json ; il renvoie la somme et les frais tels qu'ils sont affichés, et le serveur compare.
//
// Demandes, arguments en texte : bank.deposit et bank.withdraw {somme} · bank.send {« c:nom », somme, frais, motif} · bank.cancel {envoi}
// bank.guard {« true » pour fermer, « false » pour demander l'ouverture} · coffer.open {« me » ou « guild », nom, prix montré}
// coffer.grow {coffre, prix montré} · coffer.close {coffre}
// coffer.put et coffer.take {coffre, objet, nombre} · coffer.share {coffre, « c:nom » ou rang, « look », « put », « take » ou vide pour tout retirer}
#pragma once
#include "pieces.h"

namespace aelyra::ui {

enum class Right : uint8_t { None, Look, Put, Take, Own };        // chaque droit contient les précédents ; Own : règle le coffre

struct BankTerms {
    struct Step { long long above = 0; int bps = 0; };            // au-dessus de cette fortune, tant de pour dix mille par semaine
    struct Size { int stacks = 0; long long price = 0; };
    struct Rank { std::string id, name; bool rules = false; long long per_day = -1; };   // rules : ce rang règle les coffres de la guilde ; per_day : or du trésor qu'il sort ou bâtit en un jour, −1 sans limite
    int min_level = 1, fee_bps = 0, daily_per_level = 0, days_per_week = 0, pending_max = 0;
    long long delay = 0, long_delay = 0, long_above = 0;          // secondes, secondes, or
    std::vector<std::string> motives;
    long long release = 0;                                        // secondes entre la demande d'ouverture du verrou et l'ouverture
    int received_days = 0;                                        // durée pendant laquelle un envoi reçu reste listé
    std::vector<Step> custody;
    int small_guild = 0;                                          // sous ce nombre de personnes, le trésor d'une guilde compte avec l'or de qui la dirige
    int stacks = 0;                                               // taille d'un coffre neuf, en piles
    std::vector<Size> growth;
    std::vector<long long> open_person, open_guild;               // prix du premier coffre, du deuxième…
    int shared_max = 0, takes_per_day = 0, name_low = 0, name_high = 0;
    long long most = 0;                                           // plus grosse quantité acceptée dans une demande
    std::vector<Rank> ranks;
};

struct Movement { long long at = 0, gold = 0; std::string why; };                          // ligne du relevé ; gold négatif : sortie
struct Transfer { std::string id, to, motive; long long gold = 0, fee = 0, at = 0, due = 0; };
struct Proceeds { std::string id, from; long long gold = 0, due = 0; };                        // vente conclue très cher : son or arrive au compte le lendemain
struct Arrival { long long at = 0, gold = 0; std::string from; };
struct Outgoing { long long day = 0, gold = 0, week = 0, total = 0; };                         // dernier jour et dernière semaine où l'on a envoyé
struct Guard { bool shut = false; long long opens = 0; };                                  // shut : personne n'a demandé l'ouverture
struct GuildPurse {
    std::string name, rank;
    long long gold = 0;
    bool builds = false;
    std::vector<std::string> members;
    bool any = false;
    int coffers = 0;                                              // tous, même ceux que ce rang ne voit pas : le prix du suivant en dépend
    bool spends = true;                                           // ce rang peut dépenser le trésor
    long long spent_day = 0, spent = -1;                          // or retiré et bâti par toi ce jour-là ; −1 : le serveur ne l'a pas dit
};

struct Coffer {
    enum class Owner : uint8_t { Me, Guild, Other };
    struct Line { long long at = 0, count = 0; std::string who, item; };                   // count négatif : sorti
    std::string id, name, from;                                   // from : à qui il est, s'il est prêté
    Owner owner = Owner::Me;
    int stacks = 0;
    Right right = Right::None;
    bool read = false;                                            // faux hors d'une ville : le serveur ne lit alors aucun coffre
    std::map<std::string, long long> content;
    std::map<std::string, Right> shared;                          // « c:nom » ou rang ; vide si l'on ne règle pas ce coffre
    long long taken_day = 0, taken = 0;                           // piles sorties ce jour-là
    Guard lock;                                                   // verrou du compte à qui il est, s'il est prêté
    std::vector<Line> ledger;                                     // de la plus récente à la plus ancienne
};

class Bank final : public Board {
public:
    enum Tab { kAccount, kSend, kStore, kSafety, kTabs };
    enum Pane { kBag, kLedger, kShare, kPanes };                  // volet de droite des coffres
    static constexpr int kCols = 5, kRows = 5, kStatement = 10, kSteps = 4, kContacts = 5, kMotives = 6, kRoutes = 4, kArrivals = 5,
                         kCoffers = 6, kLines = 9, kPeople = 8, kAccess = 9;

    explicit Bank(const Catalog& catalog);
    const char* id() const override { return "Banque"; }
    bool feed(const std::string& what, const Json& data) override;
    std::string grab(const std::string& widget) override;
    bool drop(const std::string& from, const std::string& to) override;
    bool slide(const std::string& widget, double part) override;

    void terms(const BankTerms& terms) { terms_ = terms; motive_ = 0; stale_ = true; }
    void person(const std::string& name, int level, const std::string& city) { me_ = name; level_ = level; city_ = city; }   // city vide : hors d'une ville
    void purse(long long gold, long long account) { gold_ = gold; account_ = account; }
    void bag(const std::map<std::string, long long>& items);
    void guard(const Guard& guard) { guard_ = guard; }
    void sent(const Outgoing& sent) { sent_ = sent; }
    void custody(long long fortune, long long due, long long treasury = 0) { fortune_ = fortune; due_ = due; treasury_ = treasury; }   // treasury : part de la guilde dans cette fortune
    void statement(std::vector<Movement> rows) { statement_ = std::move(rows); }
    void transfers(std::vector<Transfer> rows) { routes_ = std::move(rows); }
    void sales(std::vector<Proceeds> rows) { sales_ = std::move(rows); }
    void arrivals(std::vector<Arrival> rows) { arrivals_ = std::move(rows); }
    void served(std::vector<std::string> names) { served_ = std::move(names); stale_ = true; }  // personnes à qui un envoi est déjà arrivé
    void guild(const GuildPurse& guild) { guild_ = guild; stale_ = true; }
    void coffers(std::vector<Coffer> all);

    void show(Tab tab);
    bool show_coffer(const std::string& id, Pane pane = kBag);
    int tab() const { return tab_; }
    const Coffer* coffer() const;                                 // coffre choisi, nul si aucun
    std::string chosen(const std::string& zone) const;            // objet choisi dans « Sac » ou « Contenu »

    long long fee(long long gold) const { return (gold * terms_.fee_bps + 9999) / 10000; }
    long long left_today() const;
    long long left_week() const;
    long long most() const;                                       // plus grosse somme que l'on puisse envoyer maintenant
    int piles(const std::map<std::string, long long>& content) const;

protected:
    void rest() override;
    void answered(const Demand& sent, bool ok, const std::string& reason) override;
    void settle() override;
    void draw() override;
    bool press(const std::string& zone, int index) override;
    bool second(const std::string& zone, int index) override;
    bool key(Act action) override;
    bool back() override;
    void moved(const std::string& zone, int index) override;
    void wrote(const std::string& field, const std::string& text) override;
    void confirmed(const std::string& tag, long long value) override;
    std::string dialog_note(const std::string& tag, long long value) override;
    void tick() override;

private:
    struct Share { std::string id, name; Right right = Right::None; };
    struct Access { std::string who, coffer, id; Right right = Right::None; };
    struct Held { std::string cell, item, coffer; };              // ce que la main a pris, où, et le coffre alors ouvert

    // Raisons de ne pas pouvoir, vides si tout va. Les mêmes mots que le serveur quand il dirait la même chose.
    bool shut() const { return closed(guard_, now_); }
    static bool closed(const Guard& g, long long now) { return g.shut || now < g.opens; }
    std::string barred(bool out) const;                           // out : le geste sort de l'or ou un objet
    std::string money_bar(int action) const;
    std::string send_bar() const;
    std::string open_bar() const;
    std::string grow_bar(const Coffer& c) const;
    std::string close_bar(const Coffer& c) const;
    std::string move_bar(bool out, const std::string& item) const;
    std::string rule_bar(const Coffer& c) const;
    std::string share_bar(const Coffer& c, Right next) const;
    std::string cancel_bar(const std::string& id) const;
    std::string treasury_bar(long long price) const;
    std::string plan_bar(const Request& go) const;                // la même chose pour une demande confirmée : l'état a pu changer pendant la question

    bool refuse(const std::string& why);
    void plan(const std::string& verb, std::vector<std::string> args, Dialog dialog);
    void money(int action);
    void send_form();
    void take_back(int index);
    bool transfer(bool out, const std::string& item, bool all);
    long long most_moved(bool out, const std::string& item) const;
    void open_form();
    void open_coffer();
    void grow();
    void close_coffer();
    void share(int index);
    void toggle_guard();
    void pane(Pane pane);
    std::string under(const std::string& cell) const;             // objet de cette case, vide sinon
    void rebuild();                                               // listes affichées, après un changement de données ou de saisie
    std::vector<std::string> sorted(const std::map<std::string, long long>& items) const;

    bool known(const std::string& name) const;
    std::string suggestion() const;                               // nom proposé pour un coffre neuf
    long long phase() const;
    long long delay(const std::string& name, long long gold) const { return gold > terms_.long_above || !known(name) ? terms_.long_delay : terms_.delay; }
    const BankTerms::Size* growth(const Coffer& c) const;
    const Coffer* find(const std::string& id) const;
    const std::vector<long long>& prices(bool guild) const { return guild ? terms_.open_guild : terms_.open_person; }
    int owned(bool guild) const;
    long long price_of(const Request& go) const;                  // ce que coûte maintenant ce coffre ou cet agrandissement, −1 s'il n'y en a plus
    long long guild_limit() const;                                // or du trésor que ton rang dépense en un jour, −1 : sans limite, ou pas dit
    long long guild_left() const;                                 // ce qu'il en reste aujourd'hui, négatif si la limite a baissé depuis
    std::string sold() const;                                     // l'or de tes ventes en route, en une phrase
    std::string owner_line(const Coffer& c) const;
    std::string rulers() const;
    std::string day(long long at) const;                          // « aujourd'hui à 14 h 05 »
    std::string word(const std::string& motive) const;

    void draw_status();
    void draw_account();
    void draw_money();
    void draw_custody();
    void draw_send();
    void draw_recap();
    void draw_routes();
    void draw_coffers();
    void draw_new();
    void draw_content(const Coffer* c);
    void draw_items(const std::string& zone, const std::vector<std::string>& items, const std::map<std::string, long long>& counts);
    void draw_pane(const Coffer* c);
    void draw_safety();
    void draw_guard();
    void draw_hint();
    void row(const std::string& zone, int slot, bool chosen = false);

    BankTerms terms_;
    std::string me_, city_;
    int level_ = 1;
    long long gold_ = 0, account_ = 0, fortune_ = 0, due_ = 0, treasury_ = 0;
    Guard guard_;
    Outgoing sent_;
    GuildPurse guild_;
    std::map<std::string, long long> bag_;
    std::vector<Movement> statement_;
    std::vector<Transfer> routes_;
    std::vector<Proceeds> sales_;                                     // à la suite des envois dans « Route » : une vente n'en déplace aucun
    std::vector<Arrival> arrivals_;
    std::vector<std::string> served_;
    std::vector<Coffer> coffers_;

    int tab_ = kAccount, pane_ = kBag, motive_ = 0;
    std::string target_, coffer_, name_, guest_, search_;         // saisies et coffre choisi
    long long amount_ = 0;
    std::string sum_;                                             // la somme telle qu'on l'écrit, tant que l'on est au clavier
    bool stale_ = true, opening_ = false, for_guild_ = false;     // opening_ : le formulaire d'un nouveau coffre remplace le contenu
    bool entered_ = false;                                        // le dernier geste est Entrée ou A, pas la souris
    bool awaited_ = false;                                        // le prochain coffre inconnu est celui que l'on vient d'ouvrir
    Request plan_;                                                // demande qui part si l'on confirme
    long long price_ = 0;                                         // prix montré par cette question
    std::vector<std::string> contacts_, content_, items_;         // listes affichées
    std::vector<Share> people_;
    std::string listed_;                                          // coffre et nom cherché de cette liste, vide quand le volet vient de s'ouvrir
    Held held_;
    std::vector<Access> access_;
    long long phase_ = -1;                                        // jour et état des verrous au dernier dessin
    static constexpr double kRailItems = 322, kRailStatement = 440, kRailLines = 390, kRailPeople = 276;   // courses des curseurs, comme dans la fiche
};

}  // namespace aelyra::ui
