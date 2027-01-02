// Marché : ce que vendent les autres, le comptoir du port, ce que l'on met en vente, ses ventes en cours et l'atelier.
//
// Les règles (frais, coursier, fatigue, recettes, étal) arrivent par `rules`, l'état par les fonctions qui suivent. L'écran calcule ce
// que le joueur va payer ou recevoir pour le lui montrer ; la demande renvoie le prix et le coursier qu'il a lus, et le serveur tranche.
#pragma once
#include <array>
#include <set>

#include "pieces.h"

namespace aelyra::ui {

std::string percent(long long bps);                                              // 300 donne « 3 % »

// Certificat d'un animal, donné par le serveur (Herd.certificate) avant tout achat.
struct Pedigree {
    struct Gene { std::string name; int a = 0, b = 0; };
    std::string id, family, species, name, robe, form;
    std::vector<Gene> genes;
    std::vector<std::string> marks;
    int level = 1, generation = 1, litters = 0, places = 1, cargo = 0, gene_max = 10;
    double inbreeding = 0, speed = 0, breath = 0, calm = 0;                      // speed nul : un compagnon, qui ne se monte pas
    bool female = false, adult = true, unique = false;
    bool away = false, expecting = false, dressed = false, bound = false;        // les miens : ce qui empêche de vendre
    const std::string& called() const { return name.empty() ? species : name; }
};

struct Sale {
    std::string id, seller, city, item;                                          // item vide : un animal
    long long count = 1, price = 0, since = 0;                                   // price : le lot entier
    long long dear = -1;                                                         // or qui comptera comme un envoi, dit par le serveur ; −1 : il ne l'a pas dit
    bool mine = false, keep = false;                                             // à moi ; je peux la reprendre (la mienne ou celle de ma guilde)
    Pedigree beast;
    bool animal() const { return item.empty(); }
};

struct City { std::string id, name, text; std::vector<std::string> places, wares; };
struct Recipe { std::string id, job, item; long long makes = 1, gold = 0; int skill = 1; std::vector<std::pair<std::string, long long>> needs; };
struct Craft { int level = 1; long long done = 0, next = 0; };                   // next : recettes faites qui ouvrent le niveau suivant
struct Shelf { std::string item; long long price = 0; bool special = false; };

// Prix le plus haut qui reste ordinaire, comme Market.usual dans tools/estate/market.py. Au-delà, l'or suit les règles d'un envoi.
struct Usual {
    long long times = 0, animal = 0, generation = 0, animal_max = 0, wait = 0, free = 0;   // times : fois la valeur de référence ; wait : en secondes ; free : or permis entre deux mêmes personnes
    int days = 0;                                                                // pendant ces jours
    std::array<long long, 6> rarity{};                                           // par pièce, pour ce que le port ne cote pas
    bool known() const { return times > 0; }
};
struct Sending { int level = 0, level_max = 0; long long per_level = 0; };       // niveau qui ouvre les envois, niveau le plus haut du jeu, or par niveau et par jour

struct MarketRules {
    long long deposit = 0, fee_bps = 0, tired_after = 0, tired_bps = 0, item_way = 0, animal_way = 0, sales_max = 0, shop_max = 1, craft_max = 1, amount_max = 0;
    double buyback = 0;                                                          // part de la valeur de référence rendue par le port
    int known_days = 0;                                                          // durée pendant laquelle un service rendu ouvre sa bourse
    Usual usual;                                                                 // vides si le serveur ne les donne pas : l'écran ne prévient alors de rien
    Sending sending;
    std::vector<City> cities;
    std::map<std::string, Recipe> recipes;
};
struct Till { long long left = 0, day = 0, week = 0; bool known = true; };       // bourse du port : reste du jour, jour entier, reste de la semaine

class Market final : public Board {
public:
    enum class Tab : uint8_t { Buy, Counter, Sell, Mine, Craft, End };
    static constexpr int kTabs = 5, kSales = 10, kAisles = 8, kRarities = 6, kColumns = 5, kShelf = 10, kSide = 6, kBack = 6, kBag = 7, kBeasts = 7, kPeers = 7, kAdvice = 4,
                         kJobs = 5, kRecipes = 9, kNeeds = 4, kCities = 5, kWares = 3, kLines = 3;

    explicit Market(const Catalog& catalog);
    const char* id() const override { return "Marche"; }
    bool feed(const std::string& what, const Json& data) override;
    std::string grab(const std::string& widget) override;
    bool drop(const std::string& from, const std::string& to) override;

    // Chaque fonction remplace ce qu'elle nomme ; appeler refresh() après la dernière.
    void rules(MarketRules rules) { rules_ = std::move(rules); stale_ = true; }
    void hero(int level, long long gold) { level_ = level; gold_ = gold; stale_ = true; }
    void bag(const std::map<std::string, long long>& items);
    void place(const std::string& city, const std::map<std::string, long long>& met) { city_ = city; met_ = met; stale_ = true; }   // met : villes qui touchent celle-ci, et jusqu'à quand
    void counter(const std::vector<Shelf>& shelf, const Till& till) { shelf_ = shelf; till_ = till; stale_ = true; }
    void concluded(long long week) { sold_ = week; }
    void sending(long long left) { left_ = left; left_day_ = now_ ? now_ / 86400 : -1; }   // ce que je peux encore envoyer aujourd'hui ; −1 : inconnu
    void relay(bool waiting) { relay_ = waiting; }                               // un animal attend au relais : aucun autre ne s'achète
    void stable(const std::vector<Pedigree>& beasts, int free);                     // les miens, hors vente, et les places libres à l'écurie
    void crafts(const std::map<std::string, Craft>& crafts) { crafts_ = crafts; stale_ = true; }
    void board(const std::vector<Sale>& sales);
    void put(const Sale& sale);                                                  // une vente vient d'être posée
    void gone(const std::string& id, long long gold = 0, long long due = 0);     // une vente est finie ou reprise ; gold : ce qu'elle me rapporte, due : heure où il arrive, 0 s'il est déjà là

    void open(Tab tab, const std::string& item = "");                            // depuis le sac ou un marchand : l'onglet, et l'objet à y montrer
    Tab tab() const { return tab_; }
    const std::vector<std::string>& listed(const std::string& zone) const;       // ce que montre un groupe, dans l'ordre
    std::string chosen() const;                                                  // vente, objet, animal ou recette que décrit la colonne de droite
    long long courier(const Sale& sale) const;
    long long fee(long long price) const { return share(price, bps()); }         // part du port sur une vente conclue maintenant
    long long price() const { return price_; }
    long long quantity() const { return count_; }
    long long usual(const std::string& item, long long count, int generation = 1) const;   // item vide : un animal ; 0 : règle inconnue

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
    std::string dialog_note(const std::string& tag, long long value) override;
    void tick() override;
    void rest() override { Board::rest(); draft_ = {}; }

private:
    enum class Order : uint8_t { Name, Each, Price, Gap, Age, End };
    struct Can { long long times = 0; std::string brief, why; };                 // brief : en deux mots, pour la liste

    // market.cpp : données, listes et demandes
    void list();
    void fill(const std::string& zone, std::vector<std::string> rows);
    void list_sales(const std::string& words);
    void home();
    void turn(Tab tab);
    void sort(Order order);
    void seek(const std::string& item);
    void act_on();
    void ask_buy(const Sale& sale);
    void ask_shop(const Shelf& row);
    void ask_buyback(const std::string& item);
    void ask_sell();
    void ask_cancel(const Sale& sale);
    void ask_make(const Recipe& recipe);
    void refuse(const std::string& why) { notice_ = why; cue("Refuser"); }
    void set_price(long long price);
    void set_count(long long count);
    void advise(int index);
    bool nudge(Act action);
    bool outside() const { return city_.empty() && tab_ != Tab::Mine && tab_ != Tab::Craft; }
    bool filtered() const { return aisle_ || rare_ || !search_.empty(); }
    bool in_form() const;
    std::string blocked() const;                                                 // raison de ne pas pouvoir ce que propose le bouton, vide sinon
    std::string barred(const Sale& sale) const;                                  // raison de ne pas pouvoir acheter

    // lectures
    const Sale* sale(const std::string& id) const;
    const Shelf* shelf(const std::string& item) const;
    const Pedigree* beast(const std::string& id) const;
    const Recipe* recipe(const std::string& id) const;
    const City* city(const std::string& id) const;
    std::string city_name(const std::string& id) const;
    std::string at(const std::string& zone) const;
    long long held(const std::string& item) const;
    long long buyback(const std::string& item, long long count) const;
    std::pair<long long, long long> buyback_range(const std::string& item) const;   // la plus petite et la plus grande quantité que le port prend
    Can can(const Recipe& recipe) const;
    std::vector<const Sale*> peers(const std::string& item, const std::string& family) const;   // ventes des autres, la moins chère à l'unité d'abord
    long long advice(int index) const;                                           // prix du lot conseillé, 0 si rien ne permet d'en donner un
    static long long share(long long price, long long bps) { return (price * bps + 9999) / 10000; }
    std::string tired(long long price, long long open) const;                    // ce que rendra cette vente si les autres partent avant, vide si le tarif ne peut pas changer
    std::string raised() const { return " (" + percent(rules_.tired_bps) + " pour le port)."; }
    long long bps() const { return sold_ < rules_.tired_after ? rules_.fee_bps : rules_.tired_bps; }
    std::string name_of(const Sale& sale) const;
    bool repeated(const Sale& sale) const;                                       // ce sont mes achats à ce vendeur qui comptent, pas le prix de celui-ci
    std::string counted(const Sale& sale) const;                                 // ce que cet achat prend sur ma limite d'envoi
    long long excess() const;                                                    // ce qui dépasse le prix habituel dans la vente que l'on prépare
    int reach(long long excess) const;                                           // niveau qu'il faut pour payer cela en un jour ; 0 : règle inconnue
    bool hopeless(long long excess) const { return rules_.sending.level_max && reach(excess) > rules_.sending.level_max; }
    std::string late(const std::string& from) const;                             // « le lendemain de la vente »
    std::string beyond(long long excess, long long price, bool open) const;      // ce que devient l'or d'un prix très haut
    bool gap(const Sale& sale, long long& percent) const;                        // écart avec la valeur de référence

    // market_draw.cpp : dessin
    void draw_place();
    void draw_buy();
    void draw_counter();
    void draw_sell();
    void draw_mine();
    void draw_craft();
    void draw_cities();
    void draw_choice();
    void draw_times();
    void draw_thing(const std::string& widget, const std::string& item);
    void draw_mark(const std::string& widget, const std::string& zone, int slot, bool chosen = false);
    void account(const std::vector<Fact>& lines, const std::string& total, const std::string& value);
    Detail certificate(const Pedigree& beast) const;
    Detail describe(const std::string& item) const;
    std::vector<std::pair<Act, std::string>> help() const;

    MarketRules rules_;
    std::map<std::string, Sale> sales_;
    std::map<std::string, long long> bag_, met_;
    std::map<std::string, Pedigree> beasts_;
    std::map<std::string, Craft> crafts_;
    std::vector<Shelf> shelf_;
    Till till_;
    std::string city_;
    int level_ = 1, room_ = 0;
    long long gold_ = 0, sold_ = 0, own_ = 0;                                    // own_ : mes ventes en cours
    long long left_ = -1, left_day_ = -1;                                        // envoi : ce qui reste, et le jour où le serveur l'a dit
    bool relay_ = false;

    Tab tab_ = Tab::Buy;
    Order order_ = Order::Age;
    bool reverse_ = false, stale_ = true, to_port_ = false, animals_ = false, doable_ = false;   // to_port_ : la fiche montre un objet du sac
    int aisle_ = 0, job_ = 0, met_now_ = 0;
    unsigned rare_ = 0;                                                          // raretés cochées, aucune : toutes
    std::string search_;
    std::map<std::string, std::vector<std::string>> rows_;                       // groupe → ce qu'il montre
    std::array<int, kAisles> per_aisle_{};
    std::array<int, kRarities> per_rarity_{};
    int all_ = 0, ready_ = 0;                                                    // ventes des autres, recettes faisables

    std::string posed_;                                                          // objet ou animal auquel se rapportent quantité et prix
    long long count_ = 0, price_ = 0;
    double each_ = 0;                                                            // prix à l'unité voulu, gardé quand la quantité change
    std::pair<std::string, std::string> draft_;                                  // champ où l'on écrit et ce qu'on y a tapé, montré tel quel jusqu'au geste suivant
    std::vector<std::string> order_args_;                                        // demande qui attend la confirmation, telle qu'elle a été montrée
    std::string subject_, offered_;                                                // objet de la question ; ce que l'on dira si le serveur accepte
};

std::string coins(long long value);                                              // « 1 200 or »
std::string apart(long long by);                                                 // écart en %, « +50 % », puis « ×83 » à partir de dix fois la valeur
std::string each(long long price, long long count);                              // prix à l'unité, « 3,3 »
std::string times(const std::string& name, long long count);                     // « Éclat d'écho ×12 »

}  // namespace aelyra::ui
