#include "market.h"

#include <algorithm>
#include <cmath>

namespace aelyra::ui {

namespace {

constexpr const char* kAisle[Market::kAisles] = {"", " weapon ", " armor ", " consumable tool ", " resource material relic ", " feed mount_gear mount_evolution mount_skin pen ", " housing ", "*"};
constexpr const char* kRarity[Market::kRarities] = {"common", "uncommon", "rare", "epic", "legendary", "mythic"};
constexpr long long kDay = 86400;
constexpr const char* kJob[Market::kJobs] = {"", "forge", "woodwork", "alchemy", "cooking"};

// L'avis du bas n'a qu'une ligne au plus grand texte. Une raison plus longue y perd sa suite, que la fiche montre en entier.
bool long_notice(const std::string& text) { return std::count_if(text.begin(), text.end(), [](char c) { return (static_cast<unsigned char>(c) & 0xC0) != 0x80; }) > 76; }
std::string brief(const std::string& why) {
    const size_t cut = why.find(" :");
    return long_notice(why) && cut != std::string::npos ? why.substr(0, cut) + "." : why;
}
int rank(const std::string& rarity) {
    for (int i = 0; i < Market::kRarities; ++i) if (rarity == kRarity[i]) return i;
    return 0;
}
bool in_aisle(int aisle, const Sale& s, const std::string& category) {
    if (!aisle) return true;
    if (s.animal() || aisle == Market::kAisles - 1) return s.animal() && aisle == Market::kAisles - 1;
    return std::string(kAisle[aisle]).find(" " + category + " ") != std::string::npos;
}
bool whole(const Json& j, long long low, long long high, long long& out) {
    const double v = j.num(std::nan(""));
    if (!(v >= double(low) && v <= double(high)) || v != std::floor(v)) return false;
    out = static_cast<long long>(v);
    return true;
}
bool small(const Json& j, int low, int& out) {
    long long v = 0;
    if (!whole(j, low, 1000000, v)) return false;
    out = int(v);
    return true;
}
bool given(const Json& j) { return j.kind != Json::Null; }
constexpr long long kMost = 9000000000000000LL, kDeal = 1000000000LL;    // une bourse ; une demande, comme MAX_AMOUNT dans tools/estate/world.py

bool read_beast(const Json& j, Pedigree& b) {
    b.id = j["id"].str(); b.family = j["famille"].str(); b.species = j["espece"].str(); b.name = j["nom"].str(); b.robe = j["robe"].str(); b.form = j["forme"].str();
    if (b.species.empty() || !small(j["niveau"], 1, b.level) || !small(j["generation"], 1, b.generation) || !small(j["portees"], 0, b.litters) || !small(j["places"], 0, b.places) ||
        !small(j["allele_max"], 1, b.gene_max)) return false;
    for (auto& g : j["genes"].items) {
        Pedigree::Gene gene;
        if (g.items.size() != 3 || g.items[0].str().empty() || !small(g.items[1], 0, gene.a) || !small(g.items[2], 0, gene.b)) return false;
        gene.name = g.items[0].str();
        b.genes.push_back(gene);
    }
    for (auto& m : j["empreintes"].items) b.marks.push_back(m.str());
    const Json& ride = j["voyage"];
    b.inbreeding = j["consanguinite"].num(0); b.speed = ride["vitesse"].num(0); b.breath = ride["souffle"].num(0); b.calm = ride["calme"].num(0); b.cargo = int(std::max(0.0, std::min(999.0, ride["bagages"].num(0))));
    if (!std::isfinite(b.inbreeding + b.speed + b.breath + b.calm)) return false;
    b.female = j["femelle"].truthy(); b.adult = j["adulte"].truthy(); b.unique = j["unique"].truthy();
    b.away = j["relais"].truthy(); b.expecting = j["attend"].truthy(); b.dressed = j["porte"].truthy(); b.bound = j["lie"].truthy();
    return true;
}
bool read_sale(const Json& j, const Catalog& catalog, Sale& s) {
    s.id = j["id"].str(); s.seller = j["vendeur"].str(); s.city = j["ville"].str(); s.item = j["objet"].str();
    s.mine = j["a_moi"].truthy(); s.keep = s.mine || j["reprise"].truthy();
    if (s.id.empty() || s.seller.empty() || !whole(j["prix"], 1, kDeal, s.price) || !whole(j["depuis"], 0, kMost, s.since) || (given(j["retenu"]) && !whole(j["retenu"], 0, kDeal, s.dear))) return false;
    return s.animal() ? read_beast(j["animal"], s.beast) : catalog.items.count(s.item) && whole(j["nombre"], 1, kDeal, s.count);
}

// « demain à 14 h 05 », comme sur l'écran de la banque.
std::string moment(long long at, long long now) {
    const long long days = at / kDay - now / kDay, m = at % kDay / 60;
    return (days <= 0 ? "aujourd’hui" : days == 1 ? "demain" : "dans " + plural(days, "jour", "jours")) + " à " + number(m / 60) + "\u00A0h\u00A0" + two(int(m % 60));
}

}  // namespace

std::string coins(long long v) { return number(v) + "\u00A0or"; }
std::string percent(long long bps) {
    std::string out = number(bps / 100);
    if (bps % 100) { const std::string rest = two(int(std::llabs(bps % 100))); out += "," + (rest[1] == '0' ? rest.substr(0, 1) : rest); }
    return out + "\u00A0%";
}
std::string apart(long long by) { return by >= 900 ? "×" + number(by / 100 + 1) : (by > 0 ? "+" : "") + number(by) + "\u00A0%"; }
std::string each(long long price, long long count) {
    if (count < 2 || price % count == 0) return number(price / std::max(1LL, count));
    const double v = double(price) / double(count);
    if (v >= 100) return number(std::llround(v));
    const bool tiny = v < 1;
    const long long n = std::max(1LL, std::llround(v * (tiny ? 100 : 10)));
    return number(n / (tiny ? 100 : 10)) + "," + (tiny ? two(int(n % 100)) : std::to_string(n % 10));
}
std::string times(const std::string& name, long long count) { return count > 1 ? name + "\u00A0×" + number(count) : name; }

Market::Market(const Catalog& catalog) : Board(catalog) {
    focus_.add({"Vente", 1, kSales, "Colonne", "", "Rayon", "Action"});
    focus_.add({"Etal", 1, kShelf, "", "", "", "Rachat"});
    focus_.add({"Rachat", kSide, kBack, "", "", "Etal", "Action"});
    focus_.add({"Mien", kSide, kBag, "Genre", "Bete", "Bete", "Quantite"});
    focus_.add({"Bete", 1, kBeasts, "Mien", "", "", "Montant"});
    focus_.add({"Mienne", 1, kSales, "", "", "", "Action"});
    focus_.add({"Recette", 1, kRecipes, "Metier", "", "", "Matiere"});
    focus_.add({"Rayon", 1, kAisles, "", "Rarete", "", "Vente"});
    focus_.add({"Rarete", 1, kRarities, "Rayon", "", "", "Vente"});
    focus_.add({"Colonne", kColumns, 1, "", "Vente", "Rayon", "Action"});
    focus_.add({"Genre", 2, 1, "", "Mien", "", "Quantite"});
    focus_.add({"Quantite", 1, 1, "Genre", "Montant", "", "Montant"});
    focus_.add({"Montant", 1, 1, "Quantite", "Conseil", "", ""});
    focus_.add({"Conseil", kAdvice, 1, "Montant", "Action", "Mien", "Action"});
    focus_.add({"Metier", kJobs, 1, "", "Recette", "", "Faisable"});
    focus_.add({"Faisable", 1, 1, "Metier", "Recette", "Metier", "Matiere"});
    focus_.add({"Matiere", 1, kNeeds, "", "Action", "Recette", "Action"});
    focus_.add({"Action", 1, 1, "Conseil", "", "Vente", ""});
    focus_.add({"Ville", kCities, 1, "", "", "", ""});
    focus_.add({"Onglet", kTabs, 1, "", "", "", ""});
    focus_.resize("Onglet", kTabs);
}

// ---------------------------------------------------------------- Données

void Market::bag(const std::map<std::string, long long>& items) {
    bag_.clear();
    for (auto& [id, n] : items) if (n > 0 && catalog_.items.count(id)) bag_[id] = n;
    stale_ = true;
}
void Market::stable(const std::vector<Pedigree>& beasts, int free) {
    beasts_.clear();
    for (auto& b : beasts) beasts_[b.id] = b;
    room_ = free;
    stale_ = true;
}
void Market::board(const std::vector<Sale>& sales) {
    sales_.clear();
    for (auto& s : sales) sales_[s.id] = s;
    stale_ = true;
    if (dialog().open && order_args_.size() > 1 && dialog().tag == "vente" && !sales_.count(order_args_[1])) { dismiss(); refuse("Cette vente est terminée"); }
}
void Market::put(const Sale& s) { sales_[s.id] = s; stale_ = true; }
void Market::gone(const std::string& id, long long gold, long long due) {
    stale_ = true;
    const auto it = sales_.find(id);
    if (it == sales_.end()) return;
    const std::string sold = it->second.mine && gold > 0 ? name_of(it->second) + ". " : "";
    sales_.erase(it);
    if (dialog().open && dialog().tag == "vente" && order_args_.size() > 1 && order_args_[1] == id) { dismiss(); refuse("Cette vente est terminée"); }
    if (sold.empty()) return;
    const std::string where = !due ? gold > 1 ? " sont dans ta bourse." : " est dans ta bourse." : " à la banque " + moment(due, now_) + ".";
    notice_ = "Vendu : " + sold + coins(gold) + (due ? " en route," : "") + where;
    if (long_notice(notice_)) notice_ = "Vendu : " + sold + coins(gold) + where;
    if (long_notice(notice_)) notice_ = "Vendu : " + coins(gold) + where;
    cue("Pieces");
}

bool Market::feed(const std::string& what, const Json& data) {
    if (what == "regles") {
        MarketRules r;
        const Json &tired = data["fatigue"], &way = data["coursier"];
        r.buyback = data["rachat_part"].num(-1);
        if (!whole(data["depot"], 0, kDeal, r.deposit) || !whole(data["part_bps"], 0, 10000, r.fee_bps) || !whole(tired["ventes"], 0, kMost, r.tired_after) || !whole(tired["part_bps"], 0, 10000, r.tired_bps) ||
            !whole(way["objet"], 0, kDeal, r.item_way) || !whole(way["animal"], 0, kDeal, r.animal_way) || !whole(data["ventes_max"], 1, kDeal, r.sales_max) || !whole(data["achat_max"], 1, kDeal, r.shop_max) ||
            !whole(data["fabrique_max"], 1, kDeal, r.craft_max) || !whole(data["montant_max"], 1, kDeal, r.amount_max) || !small(data["voisin_jours"], 0, r.known_days) || !(r.buyback >= 0 && r.buyback <= 1)) return false;
        const Json &hold = data["habituel"], &send = data["envoi"];
        if (given(hold)) {
            Usual& u = r.usual;
            if (!whole(hold["fois"], 1, kDeal, u.times) || !whole(hold["animal"], 1, kDeal, u.animal) || !whole(hold["generation"], 0, kDeal, u.generation) || !whole(hold["animal_max"], 1, kDeal, u.animal_max) ||
                !whole(hold["delai"], 0, kDeal, u.wait) || !whole(hold["libre"], 0, kDeal, u.free) || !small(hold["jours"], 0, u.days)) return false;
            for (int i = 0; i < kRarities; ++i) if (!whole(hold["rarete"][kRarity[i]], 1, kDeal, u.rarity[size_t(i)])) return false;
        }
        if (given(send) && (!small(send["niveau"], 0, r.sending.level) || !whole(send["par_niveau"], 0, kDeal, r.sending.per_level) || (given(send["niveau_max"]) && !small(send["niveau_max"], 1, r.sending.level_max)))) return false;
        for (auto& c : data["villes"].items) {
            City city{c["id"].str(), c["nom"].str(), c["texte"].str(), {}, {}};
            if (city.id.empty() || city.name.empty()) return false;
            for (auto& p : c["lieux"].items) city.places.push_back(p.str());
            for (auto& w : c["specialites"].items) { if (!catalog_.items.count(w.str())) return false; city.wares.push_back(w.str()); }
            r.cities.push_back(city);
        }
        for (auto& row : data["recettes"].items) {
            Recipe k;
            k.id = row["id"].str(); k.job = row["metier"].str(); k.item = row["objet"].str();
            if (k.id.empty() || !catalog_.items.count(k.item) || !whole(row["nombre"], 1, kDeal, k.makes) || !whole(row["or"], 0, kDeal, k.gold) || !small(row["metier_min"], 1, k.skill)) return false;
            for (auto& n : row["matieres"].items) {
                long long qty = 0;
                if (n.items.size() != 2 || !catalog_.items.count(n.items[0].str()) || !whole(n.items[1], 1, kDeal, qty)) return false;
                k.needs.push_back({n.items[0].str(), qty});
            }
            if (k.needs.empty() || k.needs.size() > size_t(kNeeds)) return false;
            r.recipes[k.id] = k;
        }
        rules(std::move(r));
    } else if (what == "etat") {
        long long gold = 0, sold = 0, left = -1;
        int level = 0, room = 0;
        if (!whole(data["or"], 0, kMost, gold) || !small(data["niveau"], 1, level) || !whole(data["conclues"], 0, kMost, sold) || !small(data["ecurie"], -1000, room) || (given(data["envoi"]) && !whole(data["envoi"], 0, kMost, left))) return false;
        std::map<std::string, long long> items, met;
        for (auto& [id, n] : data["sac"].fields) if (!catalog_.items.count(id) || !whole(n, 0, kMost, items[id])) return false;
        if (!data["ville"].str().empty() && !city(data["ville"].str())) return false;
        for (auto& [id, until] : data["croisements"].fields) if (!city(id) || !whole(until, 0, kMost, met[id])) return false;
        Till till;
        const Json& t = data["bourse"];
        if (!whole(t["reste"], 0, kMost, till.left) || !whole(t["jour"], 0, kMost, till.day) || !whole(t["semaine"], 0, kMost, till.week)) return false;
        till.known = t["connu"].truthy();
        std::vector<Shelf> shelf;
        for (auto& row : data["etal"].items) {
            Shelf s{row["objet"].str(), 0, row["specialite"].truthy()};
            if (!catalog_.items.count(s.item) || !whole(row["prix"], 1, kDeal, s.price)) return false;
            shelf.push_back(s);
        }
        std::map<std::string, Craft> jobs;
        for (auto& [id, c] : data["metiers"].fields) {
            Craft& k = jobs[id];
            if (!small(c["niveau"], 1, k.level) || !whole(c["faites"], 0, kMost, k.done) || !whole(c["palier"], 0, kMost, k.next)) return false;
        }
        std::vector<Pedigree> beasts;
        for (auto& row : data["animaux"].items) { Pedigree b; if (!read_beast(row, b) || b.id.empty()) return false; beasts.push_back(b); }
        hero(level, gold);
        bag(items);
        place(data["ville"].str(), met);
        counter(shelf, till);
        concluded(sold);
        sending(left);
        relay(data["relais"].truthy());
        stable(beasts, room);
        crafts(jobs);
    } else if (what == "ventes") {
        if (data.kind != Json::Array) return false;
        std::vector<Sale> sales;
        for (auto& row : data.items) { Sale s; if (!read_sale(row, catalog_, s)) return false; sales.push_back(s); }
        board(sales);
    } else if (what == "vente") {
        Sale s;
        if (!read_sale(data, catalog_, s)) return false;
        put(s);
    } else if (what == "finie") {
        long long gold = 0, due = 0;
        if (data["id"].str().empty() || (given(data["or"]) && !whole(data["or"], 0, kDeal, gold)) || (given(data["arrivee"]) && !whole(data["arrivee"], 0, kMost, due))) return false;
        gone(data["id"].str(), gold, due);
    } else if (what == "montrer") {
        static const char* const names[kTabs] = {"acheter", "comptoir", "vendre", "miennes", "atelier"};
        const std::string tab = data["onglet"].str(), item = data["objet"].str();
        if (!item.empty() && !catalog_.items.count(item)) return false;
        for (int i = 0; i < kTabs; ++i) if (tab == names[i]) { open(Tab(i), item); return true; }
        return false;
    } else return false;
    refresh();
    return true;
}

// ---------------------------------------------------------------- Lectures

const Sale* Market::sale(const std::string& id) const { auto it = sales_.find(id); return it == sales_.end() ? nullptr : &it->second; }
const Pedigree* Market::beast(const std::string& id) const { auto it = beasts_.find(id); return it == beasts_.end() ? nullptr : &it->second; }
const Recipe* Market::recipe(const std::string& id) const { auto it = rules_.recipes.find(id); return it == rules_.recipes.end() ? nullptr : &it->second; }
const Shelf* Market::shelf(const std::string& item) const { for (auto& s : shelf_) if (s.item == item) return &s; return nullptr; }
const City* Market::city(const std::string& id) const { for (auto& c : rules_.cities) if (c.id == id) return &c; return nullptr; }
std::string Market::city_name(const std::string& id) const { const City* c = city(id); return c ? c->name : id; }
long long Market::held(const std::string& item) const { auto it = bag_.find(item); return it == bag_.end() ? 0 : it->second; }
std::string Market::name_of(const Sale& s) const { return s.animal() ? s.beast.called() : times(catalog_.item(s.item).name, s.count); }

const std::vector<std::string>& Market::listed(const std::string& zone) const {
    static const std::vector<std::string> none;
    auto it = rows_.find(zone);
    return it == rows_.end() ? none : it->second;
}
std::string Market::at(const std::string& zone) const {
    const auto& rows = listed(zone);
    const int i = focus_.zone(zone).at;
    return i >= 0 && i < int(rows.size()) ? rows[size_t(i)] : "";
}
// Vide si ce qui était choisi vient de disparaître, même avant que les listes soient refaites.
std::string Market::chosen() const {
    std::string id;
    bool known = false;
    switch (tab_) {
        case Tab::Buy: id = at("Vente"); known = sale(id) != nullptr; break;
        case Tab::Counter: id = at(to_port_ ? "Rachat" : "Etal"); known = to_port_ ? held(id) > 0 : shelf(id) != nullptr; break;
        case Tab::Sell: id = at(animals_ ? "Bete" : "Mien"); known = animals_ ? beast(id) != nullptr : held(id) > 0; break;
        case Tab::Mine: id = at("Mienne"); known = sale(id) != nullptr; break;
        case Tab::Craft: id = at("Recette"); known = recipe(id) != nullptr; break;
        default: break;
    }
    return known ? id : "";
}

long long Market::courier(const Sale& s) const {
    if (s.city == city_) return 0;
    auto it = met_.find(s.city);
    if (it != met_.end() && it->second > now_) return 0;
    return s.animal() ? rules_.animal_way : rules_.item_way;
}
std::string Market::tired(long long price, long long open) const {
    if (sold_ >= rules_.tired_after || sold_ + open <= rules_.tired_after) return "";
    return coins(price - share(price, rules_.tired_bps)) + " si tes autres ventes partent avant";
}

bool Market::gap(const Sale& s, long long& by) const {
    const long long value = s.animal() ? 0 : catalog_.item(s.item).price;
    if (value <= 0) return false;
    by = std::llround(100.0 * double(s.price) / (double(value) * double(s.count)) - 100);
    return true;
}

long long Market::usual(const std::string& item, long long count, int generation) const {
    const Usual& u = rules_.usual;
    if (!u.known()) return 0;
    if (item.empty()) return std::min(u.animal_max, u.animal + u.generation * (generation - 1));
    const ItemInfo& i = catalog_.item(item);
    return count * (i.price ? i.price * u.times : u.rarity[size_t(rank(i.rarity))]);
}
bool Market::repeated(const Sale& s) const {
    const long long most = usual(s.item, s.count, s.beast.generation);
    return most && s.dear > std::max(0LL, s.price - most);
}
std::string Market::counted(const Sale& s) const {
    return coins(s.dear) + (s.dear > 1 ? " comptent" : " compte") + " comme un envoi" + (left_ < 0 ? "." : ", il t’en restera " + number(left_ - s.dear) + " à envoyer aujourd’hui.");
}
long long Market::excess() const {
    const Pedigree* b = animals_ ? beast(posed_) : nullptr;
    const long long most = posed_.empty() || (animals_ && !b) ? 0 : usual(animals_ ? "" : posed_, count_, b ? b->generation : 1);
    return most ? std::max(0LL, price_ - most) : 0;
}
int Market::reach(long long over) const {
    const Sending& s = rules_.sending;
    return s.per_level > 0 ? int(std::max(static_cast<long long>(s.level), (over + s.per_level - 1) / s.per_level)) : 0;
}
std::string Market::late(const std::string& from) const {
    const long long wait = rules_.usual.wait;
    return wait == kDay ? "le lendemain de " + from : wait ? duration(wait) + " après " + from : "plus tard";
}
std::string Market::beyond(long long over, long long price, bool open) const {
    const Sending& s = rules_.sending;
    if (hopeless(over)) return std::string("À ce prix, personne ne ") + (open ? "peut" : "pourra") + " l’acheter : ce qui dépasse l’habitude suit la limite d’envoi, " + coins(s.per_level * s.level_max) + " par jour au niveau\u00A0" + number(s.level_max) +
                               ". Demande " + coins(price - over + s.per_level * s.level_max) + " au plus.";
    return "Prix bien au-dessus de l’habitude : " + (open ? "l’or arrivera" : "tes " + coins(price - fee(price)) + " arriveront") + " sur ton compte " + late(open ? "l’achat" : "la vente") + ", comme un gros envoi." +
           (reach(over) > s.level ? std::string(" Il ") + (open ? "faut" : "faudra") + " un acheteur de niveau\u00A0" + number(reach(over)) + " au moins." : "");
}

long long Market::buyback(const std::string& item, long long count) const {
    return static_cast<long long>(double(catalog_.item(item).price) * double(std::min(count, kDeal)) * rules_.buyback);
}
std::pair<long long, long long> Market::buyback_range(const std::string& item) const {
    const long long have = std::min(held(item), kDeal);
    const double one = double(catalog_.item(item).price) * rules_.buyback;
    if (!(one > 0) || !have) return {1, 0};
    long long low = std::max(1LL, static_cast<long long>(std::min(double(have), std::floor(1 / one)))), high = static_cast<long long>(std::min(double(have), double(till_.left + 1) / one + 1));
    while (low < have && buyback(item, low) < 1) ++low;
    while (high > 0 && buyback(item, high) > till_.left) --high;
    return {low, high};
}

std::vector<const Sale*> Market::peers(const std::string& item, const std::string& family) const {
    std::vector<const Sale*> out;
    for (auto& [id, s] : sales_) if (!s.mine && (item.empty() ? s.animal() && s.beast.family == family : s.item == item)) out.push_back(&s);
    std::stable_sort(out.begin(), out.end(), [](const Sale* a, const Sale* b) { return a->price * b->count < b->price * a->count; });
    return out;
}

long long Market::advice(int index) const {
    const Pedigree* mine = animals_ ? beast(posed_) : nullptr;
    const std::string item = animals_ ? "" : posed_;
    if (posed_.empty() || (animals_ && !mine)) return 0;
    const long long count = std::max(1LL, count_);
    if (index == 2) return catalog_.item(item).price * count;
    if (index == 3) return std::min(usual(item, count, mine ? mine->generation : 1), std::max(1LL, rules_.amount_max));
    const auto others = peers(item, mine ? mine->family : "");
    if (others.empty() || (index == 1 && others.size() < 3)) return 0;
    const Sale& s = *others[index == 0 ? 0 : (others.size() - 1) / 2];
    return std::max(1LL, s.price * count / s.count);
}

Market::Can Market::can(const Recipe& r) const {
    Can c;
    const ItemInfo& made = catalog_.item(r.item);
    auto job = crafts_.find(r.job);
    const int skill = job == crafts_.end() ? 1 : job->second.level;
    if (skill < r.skill) { c.brief = "métier niveau\u00A0" + number(r.skill); c.why = "Ton métier n’est pas assez avancé : il faut le niveau\u00A0" + number(r.skill) + "."; return c; }
    if (level_ < made.min_level) { c.brief = "niveau\u00A0" + number(made.min_level); c.why = "Il faut être au niveau\u00A0" + number(made.min_level) + "."; return c; }
    c.times = rules_.craft_max;
    int missing = 0;
    for (auto& [item, qty] : r.needs) {
        const long long n = held(item) / qty;
        if (!n) {
            ++missing;
            if (c.why.empty()) c.why = "Il manque : " + catalog_.item(item).name;
            c.brief = missing == 1 ? "manque " + number(qty - held(item)) : "manque " + number(missing) + " matières";
        }
        c.times = std::min(c.times, n);
    }
    if (c.times && r.gold && gold_ / r.gold < c.times) {
        c.times = gold_ / r.gold;
        if (!c.times) { c.brief = "manque " + coins(r.gold - gold_); c.why = "Il te manque " + coins(r.gold - gold_) + "."; }
    }
    return c;
}

// Dans l'ordre du serveur, et avec ses mots : la raison lue ici est celle qu'il donnerait.
std::string Market::barred(const Sale& s) const {
    if (s.animal() && relay_) return "Un animal t’attend au relais : accueille-le d’abord.";
    if (s.dear > 0 && level_ < rules_.sending.level) return "Un prix aussi haut s’ouvre au niveau\u00A0" + number(rules_.sending.level) + ", comme les envois.";
    if (s.dear > left_ && left_ >= 0) {
        const long long full = rules_.sending.per_level * level_;
        return "Ce qui dépasse la valeur habituelle passe ta limite d’envoi : " + coins(s.dear) + (repeated(s) ? " avec tes autres achats à ce vendeur" : "") +
               (full && s.dear > full ? ", et ton niveau n’en permet que " + number(full) + " par jour." : left_ ? ", et il t’en reste " + number(left_) + " aujourd’hui." : ", et il ne t’en reste rien aujourd’hui.");
    }
    const long long cost = s.price + courier(s);
    if (gold_ < cost) return "Il te manque " + coins(cost - gold_) + ".";
    return s.animal() && s.beast.places > room_ ? "Ton écurie est pleine : il lui faut " + plural(s.beast.places, "place", "places") + "." : "";
}

std::string Market::blocked() const {
    const std::string id = chosen();
    if (id.empty()) return "";
    auto short_of = [&](long long cost) { return gold_ >= cost ? "" : "Il te manque " + coins(cost - gold_) + "."; };
    if (tab_ == Tab::Buy) return barred(*sale(id));
    if (tab_ == Tab::Counter && !to_port_) return short_of(shelf(id)->price);
    if (tab_ == Tab::Counter) {
        if (buyback(id, held(id)) < 1) return "Il en faut davantage pour une pièce d’or.";
        const auto [low, high] = buyback_range(id);
        if (high >= low) return "";
        return till_.left > 0 ? "Il t’en donnerait " + coins(buyback(id, low)) + ", mais sa bourse n’a plus que " + coins(till_.left) + " pour toi." : "Le marchand n’a plus d’or pour toi aujourd’hui.";
    }
    if (tab_ == Tab::Sell) {
        if (own_ >= rules_.sales_max) return "Tu as déjà " + number(own_) + " ventes en cours. Reprends-en une d’abord.";
        if (animals_) {
            const Pedigree& b = *beast(id);
            if (b.away) return "Il t’attend au relais : fais-lui d’abord une place à l’écurie ou dans un enclos.";
            if (b.expecting) return "Attends d’abord la naissance.";
            if (b.dressed) return "Retire d’abord son équipement et son apparence.";
            if (b.bound) return "Il t’a suivi dans l’histoire : il ne se vend pas.";
        }
        if (count_ < 1) return "Choisis une quantité.";
        if (price_ < 1) return "Fixe d’abord ton prix.";
        return short_of(rules_.deposit);
    }
    if (tab_ == Tab::Mine) {
        const Sale& s = *sale(id);
        return s.mine && s.animal() && s.beast.places > room_ ? "Ton écurie est pleine : il lui faut " + plural(s.beast.places, "place", "places") + "." : "";
    }
    return can(*recipe(id)).why;
}

// ---------------------------------------------------------------- Listes

// Remplace le contenu d'un groupe. Ce qui était choisi le reste, où qu'il soit rangé ; s'il a disparu, le choix garde sa place.
void Market::fill(const std::string& zone, std::vector<std::string> rows) {
    const std::string was = at(zone);
    if (!was.empty()) rows_["=" + zone] = {was};
    const auto kept = rows_["=" + zone];
    rows_[zone] = std::move(rows);
    const auto& now = rows_[zone];
    focus_.resize(zone, int(now.size()));
    if (now.empty() || kept.empty()) return;
    const auto it = std::find(now.begin(), now.end(), kept[0]);
    if (it != now.end()) focus_.zone(zone).at = int(it - now.begin());
    focus_.reveal(zone);
}

void Market::list_sales(const std::string& words) {
    per_aisle_.fill(0);
    per_rarity_.fill(0);
    all_ = 0;
    struct Row { const Sale* sale; std::string name; bool priced; long long gap; };
    std::vector<Row> found;
    for (auto& [id, s] : sales_) {
        if (s.mine) continue;
        ++all_;
        const ItemInfo& item = catalog_.item(s.item);
        const std::string name = s.animal() ? s.beast.called() : item.name;
        const std::string about = s.animal() ? s.beast.species + " animal " + s.beast.robe : catalog_.category(item.category) + " " + catalog_.rarity(item.rarity) + " " + catalog_.class_name(item.class_id);
        if (!words.empty() && !contains(fold(name + " " + about + " " + s.seller + " " + city_name(s.city)), words)) continue;
        const int r = rank(item.rarity);
        const bool rare = !rare_ || (!s.animal() && (rare_ >> r & 1u)), here = in_aisle(aisle_, s, item.category);
        if (rare) for (int i = 0; i < kAisles; ++i) if (in_aisle(i, s, item.category)) ++per_aisle_[size_t(i)];
        if (here && !s.animal()) ++per_rarity_[size_t(r)];
        if (!rare || !here) continue;
        Row row{&s, order_ == Order::Name ? fold(name) : "", false, 0};
        row.priced = gap(s, row.gap);
        found.push_back(std::move(row));
    }
    std::stable_sort(found.begin(), found.end(), [&](const Row& a, const Row& b) {
        if (order_ == Order::Gap && a.priced != b.priced) return a.priced;            // sans valeur connue : toujours à la fin
        const Row &x = reverse_ ? b : a, &y = reverse_ ? a : b;
        switch (order_) {
            case Order::Name: return x.name < y.name;
            case Order::Each: return x.sale->price * y.sale->count < y.sale->price * x.sale->count;
            case Order::Price: return x.sale->price < y.sale->price;
            case Order::Gap: return x.gap < y.gap;
            default: return x.sale->since > y.sale->since;
        }
    });
    std::vector<std::string> rows;
    rows.reserve(found.size());
    for (auto& r : found) rows.push_back(r.sale->id);
    fill("Vente", std::move(rows));
}

void Market::list() {
    stale_ = false;
    const std::string words = fold(search_);
    const bool in = !outside();
    auto named = [&](const std::string& id) {
        const ItemInfo& item = catalog_.item(id);
        return words.empty() || contains(fold(item.name + " " + catalog_.category(item.category) + " " + catalog_.rarity(item.rarity)), words);
    };
    auto by_name = [&](const std::string& a, const std::string& b) { return fold(catalog_.item(a).name) < fold(catalog_.item(b).name); };
    auto by_kind = [&](const std::string& a, const std::string& b) {
        const ItemInfo &x = catalog_.item(a), &y = catalog_.item(b);
        return x.category != y.category ? x.category < y.category : rank(x.rarity) != rank(y.rarity) ? rank(x.rarity) > rank(y.rarity) : fold(x.name) < fold(y.name);
    };
    own_ = 0;
    for (auto& [id, s] : sales_) own_ += s.mine;

    if (tab_ == Tab::Buy && in) list_sales(words); else fill("Vente", {});

    std::vector<std::string> shelf, back, goods, beasts, mine, recipes;
    if (tab_ == Tab::Counter && in) {
        for (auto& s : shelf_) if (named(s.item)) shelf.push_back(s.item);
        std::stable_sort(shelf.begin(), shelf.end(), [&](const std::string& a, const std::string& b) {
            const bool x = this->shelf(a)->special, y = this->shelf(b)->special;
            return x != y ? x : by_kind(a, b);
        });
        for (auto& [id, n] : bag_) if (catalog_.item(id).tradable && catalog_.item(id).price > 0 && named(id)) back.push_back(id);
        std::stable_sort(back.begin(), back.end(), by_kind);
    }
    if (tab_ == Tab::Sell && in) {
        if (animals_) {
            for (auto& [id, b] : beasts_) if (words.empty() || contains(fold(b.name + " " + b.species + " " + b.robe), words)) beasts.push_back(id);
            std::stable_sort(beasts.begin(), beasts.end(), [&](const std::string& a, const std::string& b) { return fold(beast(a)->called()) < fold(beast(b)->called()); });
        } else {
            for (auto& [id, n] : bag_) if (catalog_.item(id).tradable && named(id)) goods.push_back(id);
            std::stable_sort(goods.begin(), goods.end(), by_kind);
        }
    }
    if (tab_ == Tab::Mine) {
        for (auto& [id, s] : sales_) if (s.keep && (words.empty() || contains(fold(name_of(s) + " " + city_name(s.city)), words))) mine.push_back(id);
        std::stable_sort(mine.begin(), mine.end(), [&](const std::string& a, const std::string& b) { return sale(a)->since > sale(b)->since; });
    }
    ready_ = 0;
    if (tab_ == Tab::Craft) {
        std::map<std::string, bool> ready;
        for (auto& [id, r] : rules_.recipes) {
            if (job_ && r.job != kJob[job_]) continue;
            const bool ok = ready[id] = can(r).times > 0;
            ready_ += ok;
            bool match = named(r.item);
            for (auto& n : r.needs) match = match || contains(fold(catalog_.item(n.first).name), words);
            if (match && (ok || !doable_)) recipes.push_back(id);
        }
        std::stable_sort(recipes.begin(), recipes.end(), [&](const std::string& a, const std::string& b) {
            const Recipe &x = *recipe(a), &y = *recipe(b);
            return ready[a] != ready[b] ? ready[a] : x.skill != y.skill ? x.skill < y.skill : by_name(x.item, y.item);
        });
    }
    fill("Etal", std::move(shelf)); fill("Rachat", std::move(back)); fill("Mien", std::move(goods)); fill("Bete", std::move(beasts)); fill("Mienne", std::move(mine)); fill("Recette", std::move(recipes));
    if (listed("Rachat").empty()) to_port_ = false; else if (listed("Etal").empty()) to_port_ = true;

    const bool buy = tab_ == Tab::Buy && in, craft = tab_ == Tab::Craft;
    focus_.resize("Rayon", buy ? kAisles : 0); focus_.resize("Rarete", buy ? kRarities : 0); focus_.resize("Colonne", buy ? kColumns : 0);
    focus_.resize("Genre", tab_ == Tab::Sell && in ? 2 : 0);
    focus_.resize("Metier", craft ? kJobs : 0); focus_.resize("Faisable", craft ? 1 : 0);
    focus_.resize("Ville", outside() ? std::min(kCities, int(rules_.cities.size())) : 0);
    if (focus_.on("Onglet")) home();
}

// Premier groupe utile de l'onglet.
void Market::home() {
    for (const char* zone : {"Ville", "Vente", "Etal", "Rachat", "Mien", "Bete", "Mienne", "Recette", "Rayon", "Genre", "Metier"}) if (focus_.go(zone)) { moved(zone, focus_.zone(zone).at); return; }
}

void Market::settle() {
    if (stale_) list();
    met_now_ = 0;
    for (auto& [id, until] : met_) met_now_ += until > now_;
    const bool form = tab_ == Tab::Sell && !chosen().empty();
    if (tab_ == Tab::Sell && chosen() != posed_) {                              // un autre objet : tout le lot, au prix le plus bas du moment
        posed_ = chosen();
        count_ = animals_ ? 1 : std::min(held(posed_), kDeal);
        each_ = 0; price_ = 0; draft_ = {};
        for (int i : {0, 2}) if (!price_ && advice(i)) advise(i);
    }
    if (form && !animals_ && count_ > held(posed_)) set_count(held(posed_));
    focus_.resize("Quantite", form && !animals_ ? 1 : 0);
    focus_.resize("Montant", form ? 1 : 0);
    focus_.resize("Conseil", form ? kAdvice : 0);
    const Recipe* plan = tab_ == Tab::Craft ? recipe(chosen()) : nullptr;
    focus_.resize("Matiere", plan ? int(plan->needs.size()) : 0);
    Zone& act = focus_.zone("Action");
    act.left = tab_ == Tab::Buy ? "Vente" : tab_ == Tab::Counter ? "Rachat" : tab_ == Tab::Sell ? "Conseil" : tab_ == Tab::Mine ? "Mienne" : "Matiere";
    act.up = tab_ == Tab::Sell ? "Conseil" : tab_ == Tab::Craft ? "Matiere" : "";
    focus_.resize("Action", chosen().empty() ? 0 : 1);
}

void Market::turn(Tab tab) {
    tab_ = tab;
    focus_.zone("Onglet").at = int(tab);                        // le choix y tombe quand l'onglet n'a rien d'autre à offrir
    search_.clear();
    list();
    home();
    cue("Page");
}

void Market::sort(Order order) {
    reverse_ = order == order_ && !reverse_;
    order_ = order;
    list();
    cue("Plier");
}

void Market::open(Tab tab, const std::string& item) {
    dismiss();
    if (tab == Tab::Buy && !item.empty()) { seek(item); refresh(); return; }
    if (tab == Tab::Sell) animals_ = false;
    if (tab == Tab::Craft) { job_ = 0; doable_ = false; }
    turn(tab);
    if (!item.empty()) {
        auto choose = [&](const char* zone, const std::string& key) {
            const auto& rows = listed(zone);
            const auto it = std::find(rows.begin(), rows.end(), key);
            if (it != rows.end()) { focus_.go(zone, int(it - rows.begin())); moved(zone, int(it - rows.begin())); }
        };
        choose("Rachat", item); choose("Etal", item); choose("Mien", item);
        for (auto& id : listed("Mienne")) if (sale(id)->item == item) { choose("Mienne", id); break; }
        for (auto& id : listed("Recette")) if (recipe(id)->item == item) { choose("Recette", id); break; }
    }
    refresh();
}

// Où se procurer cet objet : au comptoir si le port en vend, sinon chez les autres.
void Market::seek(const std::string& item) {
    if (shelf(item) && !city_.empty()) {
        turn(Tab::Counter);
        const auto& rows = listed("Etal");
        focus_.go("Etal", int(std::find(rows.begin(), rows.end(), item) - rows.begin()));
        to_port_ = false;
        return;
    }
    aisle_ = 0; rare_ = 0; order_ = Order::Each; reverse_ = false;
    turn(Tab::Buy);
    search_ = catalog_.item(item).name;
    list();
    home();
    focus_.go("Vente", 0);
}

// ---------------------------------------------------------------- Vendre : quantité et prix

void Market::set_price(long long price) {
    price_ = std::max(0LL, std::min(std::max(1LL, rules_.amount_max), price));
    each_ = count_ ? double(price_) / double(count_) : 0;
    draft_ = {};
}
void Market::set_count(long long count) {
    count_ = std::max(0LL, std::min(animals_ ? 1LL : std::min(held(posed_), kDeal), count));
    if (count_ && each_ > 0) price_ = std::max(1LL, std::min(std::max(1LL, rules_.amount_max), std::llround(each_ * double(count_))));
    draft_ = {};
}
void Market::advise(int index) {
    const long long price = advice(index);
    if (price) set_price(price);
}
bool Market::in_form() const { return focus_.on("Quantite") || focus_.on("Montant") || focus_.on("Conseil"); }

bool Market::nudge(Act action) {
    const bool many = focus_.on("Quantite");
    if (!many && !focus_.on("Montant")) return false;
    const long long now = many ? count_ : price_, leap = many || now < 100 ? 10 : now / 10;
    long long next = now;
    switch (action) {
        case Act::Left: next = now - 1; break;
        case Act::Right: next = now + 1; break;
        case Act::PageDown: next = now - leap; break;
        case Act::PageUp: next = now + leap; break;
        case Act::Home: next = 1; break;
        case Act::End: if (!many) return false; next = held(posed_); break;
        default: return false;
    }
    next = std::max(1LL, next);
    if (many) set_count(next); else set_price(next);
    cue("Survol");
    return true;
}

// ---------------------------------------------------------------- Demandes

void Market::act_on() {
    const std::string id = chosen(), why = blocked();
    if (id.empty()) return;
    if (!why.empty()) { refuse(brief(why)); return; }
    switch (tab_) {
        case Tab::Buy: ask_buy(*sale(id)); break;
        case Tab::Counter: if (to_port_) ask_buyback(id); else ask_shop(*shelf(id)); break;
        case Tab::Sell: ask_sell(); break;
        case Tab::Mine: ask_cancel(*sale(id)); break;
        default: ask_make(*recipe(id)); break;
    }
}

void Market::ask_buy(const Sale& s) {
    const long long way = courier(s), total = s.price + way;
    order_args_ = {"market.buy", s.id, std::to_string(s.price), std::to_string(way)};
    subject_ = (way ? "Prix " + coins(s.price) + ", coursier " + coins(way) : std::string("Rien à payer au coursier")) + ". Il te restera " + coins(gold_ - total) + (s.dear > 0 && left_ >= 0 ? ", et " + number(left_ - s.dear) + " à envoyer aujourd’hui." : ".");
    offered_ = s.animal() ? s.beast.called() + " t’attend à l’écurie." : name_of(s) + " : c’est dans ton sac.";
    Dialog d;
    d.tag = "vente"; d.title = "Acheter pour " + coins(total) + "\u00A0?"; d.yes = "Acheter";
    long long by = 0;
    const bool priced = gap(s, by) && by > 0;
    if (s.dear > 0) d.text = name_of(s) + ". " + (repeated(s) ? "Avec tes autres achats à ce vendeur, " : priced ? "C’est " + number(by / 100 + 1) + " fois sa valeur : " : "Prix bien au-dessus de l’habitude : ") + coins(s.dear) + (s.dear > 1 ? " comptent" : " compte") + " comme un envoi.";
    else d.text = name_of(s) + ". Vendeur : " + s.seller + ", à " + city_name(s.city) + "." + (priced ? " C’est " + number(by) + "\u00A0% de plus que la valeur de référence." : "");
    if (catalog_.item(s.item).min_level > level_) d.text += s.dear > 0 ? " Niveau\u00A0" + number(catalog_.item(s.item).min_level) + " demandé." : " Il faut le niveau\u00A0" + number(catalog_.item(s.item).min_level) + " pour s’en servir.";
    confirm(d);
}

void Market::ask_shop(const Shelf& row) {
    subject_ = row.item;
    Dialog d;
    d.tag = "port"; d.title = catalog_.item(row.item).name; d.yes = "Acheter";
    d.text = "À " + coins(row.price) + (row.price > 1 ? " pièce" : " l’unité") + ", combien en veux-tu\u00A0?";
    d.low = 1; d.high = std::min(rules_.shop_max, gold_ / row.price); d.value = 1;
    confirm(d);
}

void Market::ask_buyback(const std::string& item) {
    subject_ = item;
    const auto [low, high] = buyback_range(item);
    Dialog d;
    d.tag = "rachat"; d.title = catalog_.item(item).name; d.yes = "Vendre au port";
    d.text = "Le port en donne " + percent(std::llround(rules_.buyback * 10000)) + ", sans retour possible.";
    d.low = low; d.high = high; d.value = low;
    d.danger = catalog_.item(item).rarity != "common";
    confirm(d);
}

void Market::ask_sell() {
    const Pedigree* b = animals_ ? beast(posed_) : nullptr;
    const std::string name = b ? b->called() : times(catalog_.item(posed_).name, count_);
    order_args_ = b ? std::vector<std::string>{"market.sell_animal", posed_, std::to_string(price_)} : std::vector<std::string>{"market.sell_item", posed_, std::to_string(count_), std::to_string(price_)};
    const long long part = fee(price_);
    const std::string later = tired(price_, own_ + 1);                           // celle-ci n'est pas encore comptée
    const long long over = excess();
    if (hopeless(over)) subject_ = "À ce prix, personne ne pourra l’acheter.";
    else if (over) subject_ = coins(price_ - part) + " sur ton compte " + late("la vente") + (later.empty() ? "." : ", ou " + later + ".");
    else subject_ = "À la vente : " + coins(price_ - part) + " pour toi, " + (later.empty() ? coins(part) + " pour le port." : "ou " + later + raised());
    offered_ = "En vente à " + city_name(city_) + " : " + name + ".";
    Dialog d;
    d.tag = "pose"; d.title = "Vendre pour " + coins(price_) + "\u00A0?"; d.yes = "Mettre en vente";
    d.text = name + (b ? ". Dépôt de " + coins(rules_.deposit) + ", payé maintenant et jamais rendu. D’ici la vente, ni soins ni sorties." : ". Le dépôt de " + coins(rules_.deposit) + " se paie maintenant et n’est pas rendu.");
    d.danger = hopeless(over);
    confirm(d);
}

void Market::ask_cancel(const Sale& s) {
    order_args_ = {"market.cancel", s.id};
    subject_ = "Le dépôt de " + coins(rules_.deposit) + " n’est pas rendu.";
    offered_ = "Vente reprise : " + name_of(s) + ".";
    Dialog d;
    d.tag = "vente"; d.title = "Reprendre cette vente\u00A0?"; d.yes = "Reprendre";
    d.text = name_of(s) + (s.mine ? s.animal() ? ". L’animal revient à ton écurie." : ". Tout revient dans ton sac." : ". Tout revient à " + s.seller + ".");
    confirm(d);
}

void Market::ask_make(const Recipe& r) {
    subject_ = r.id;
    Dialog d;
    d.tag = "atelier"; d.title = catalog_.item(r.item).name; d.yes = "Fabriquer";
    d.high = can(r).times; d.low = 1; d.value = 1;
    d.text = d.high > 1 ? "Combien de fois veux-tu suivre cette recette\u00A0?" : "Tes matières suffisent pour une fois.";
    confirm(d);
}

std::string Market::dialog_note(const std::string& tag, long long value) {
    if (tag == "port") { const Shelf* s = shelf(subject_); return s ? "Total : " + coins(s->price * value) : ""; }
    if (tag == "rachat") return "Tu reçois " + coins(buyback(subject_, value));
    if (tag == "atelier") {
        const Recipe* r = recipe(subject_);
        if (!r) return "";
        std::string out = "Tu en obtiens " + number(r->makes * value) + ". Il te faut " + coins(r->gold * value);
        for (auto& [item, qty] : r->needs) out += ", " + times(catalog_.item(item).name, qty * value);
        return out + ".";
    }
    return tag.empty() ? "" : subject_;
}

void Market::confirmed(const std::string& tag, long long value) {
    if (tag == "vente" || tag == "pose") {
        const std::vector<std::string> order = order_args_;
        const Sale* s = order[0] == "market.buy" ? sale(order[1]) : nullptr;      // un prix qui a changé, c'est au serveur de le dire
        if (const std::string why = s && std::to_string(s->price) == order[2] ? barred(*s) : ""; !why.empty()) { refuse(brief(why)); return; }
        ask_once(order[0], {order.begin() + 1, order.end()}, offered_);
        return;
    }
    const std::string n = std::to_string(value);
    if (tag == "port") {
        offered_ = times(catalog_.item(subject_).name, value) + " : c’est dans ton sac.";
        ask("market.shop", {subject_, n}, offered_);
    } else if (tag == "rachat") {
        offered_ = "Le port te donne " + coins(buyback(subject_, value)) + ".";
        ask("market.buyback", {subject_, n}, offered_);
    } else if (const Recipe* r = recipe(subject_)) {
        offered_ = times(catalog_.item(r->item).name, r->makes * value) + " : c’est dans ton sac.";
        ask("craft.make", {subject_, n}, offered_);
    }
}

// ---------------------------------------------------------------- Gestes

bool Market::press(const std::string& zone, int index) {
    draft_ = {};
    if (zone == "Onglet") { turn(Tab(index)); return true; }
    if (zone == "Action") { act_on(); return true; }
    if (zone == "Ville") { ask("ouvrir_ecran", {"Carte"}); return true; }
    if (zone == "Rayon") { aisle_ = index; list(); focus_.zone("Vente").at = 0; focus_.reveal("Vente"); cue("Plier"); return true; }
    if (zone == "Rarete") { rare_ ^= 1u << index; list(); focus_.zone("Vente").at = 0; focus_.reveal("Vente"); cue("Plier"); return true; }
    if (zone == "Colonne") { sort(Order(index)); return true; }
    if (zone == "Genre") { animals_ = index == 1; list(); if (!focus_.on("Genre")) focus_.go(animals_ ? "Bete" : "Mien"); cue("Plier"); return true; }
    if (zone == "Metier") { job_ = index; list(); cue("Plier"); return true; }
    if (zone == "Faisable") { doable_ = !doable_; list(); cue("Plier"); return true; }
    if (zone == "Conseil") { if (advice(index)) { advise(index); cue("Valider"); } else refuse("Rien à quoi comparer ici."); return true; }
    if (zone == "Quantite") { edit("Vente_Nombre"); return true; }
    if (zone == "Montant") { edit("Vente_Prix"); return true; }
    if (zone == "Matiere") { if (const Recipe* r = recipe(chosen())) { const std::string item = r->needs[size_t(index)].first; seek(item); } return true; }
    if (!again()) return false;                                  // un premier clic choisit, le second agit
    return second(zone, index);
}

bool Market::second(const std::string& zone, int) {
    if (zone == "Mien" || zone == "Bete") { settle(); focus_.go("Montant"); cue("Valider"); return true; }
    if (zone != "Vente" && zone != "Etal" && zone != "Rachat" && zone != "Mienne" && zone != "Recette") return false;
    act_on();
    return true;
}

bool Market::key(Act action) {
    if (nudge(action)) return true;
    const int now = int(tab_);
    if (action == Act::NextTab) { turn(Tab((now + 1) % kTabs)); return true; }
    if (action == Act::PrevTab) { turn(Tab((now + kTabs - 1) % kTabs)); return true; }
    if (outside()) return false;
    if (action == Act::Alt2) { edit("Recherche"); return true; }
    if (action == Act::Alt1) {
        if (tab_ == Tab::Buy) { reverse_ = true; sort(Order((int(order_) + 1) % int(Order::End))); return true; }
        if (tab_ == Tab::Sell) return press("Genre", animals_ ? 0 : 1);
        if (tab_ == Tab::Craft) return press("Faisable", 0);
    }
    if (action == Act::Alt3) {
        if (tab_ == Tab::Mine && !chosen().empty()) { act_on(); return true; }
        if (tab_ == Tab::Buy && filtered()) { aisle_ = 0; rare_ = 0; search_.clear(); list(); cue("Plier"); return true; }
    }
    return false;
}

bool Market::click(const std::string& widget) {
    const bool more = widget == "Quantite_Plus" || widget == "Montant_Plus", many = widget == "Quantite_Plus" || widget == "Quantite_Moins";
    if (widget == "Tout") { focus_.go("Quantite"); set_count(held(posed_)); cue("Survol"); return true; }
    if (!more && !many && widget != "Montant_Moins") return false;
    if (!focus_.go(many ? "Quantite" : "Montant")) return false;
    return nudge(more ? Act::Right : Act::Left);
}

bool Market::back() {
    if (in_form() || (tab_ == Tab::Sell && focus_.on("Action"))) { draft_ = {}; focus_.go(animals_ ? "Bete" : "Mien"); return true; }
    if (search_.empty()) { close(); return true; }
    search_.clear();
    list();
    return true;
}

void Market::moved(const std::string& zone, int) {
    draft_ = {};
    if (zone == "Etal" || zone == "Rachat") to_port_ = zone == "Rachat";
}

void Market::wrote(const std::string& field, const std::string& text) {
    if (field == "Recherche") {
        if (outside()) return;
        search_ = text;
        list();
        for (const char* zone : {"Vente", "Etal", "Rachat", "Mien", "Bete", "Mienne", "Recette"}) { focus_.zone(zone).at = 0; focus_.reveal(zone); }
        return;
    }
    if (tab_ != Tab::Sell || posed_.empty() || (field != "Vente_Nombre" && field != "Vente_Prix")) return;
    long long v = 0;
    for (char c : cut(text, 48)) if (c >= '0' && c <= '9' && v < 1000000000000LL) v = v * 10 + (c - '0');
    const bool price = field == "Vente_Prix";
    if (price) set_price(v); else if (!animals_) set_count(v);
    if (v == (price ? price_ : count_)) draft_ = {field, text};                  // au-delà du maximum, le champ montre le maximum
}

std::string Market::grab(const std::string& widget) {
    std::string zone; int slot = 0;
    if (dialog().open || !Focus::parse(widget, zone, slot) || (zone != "Etal" && zone != "Rachat") || !focus_.zone(zone).holds(slot)) return "";
    return icon(listed(zone)[size_t(focus_.zone(zone).index(slot))]);
}

// Au comptoir, on fait passer un objet d'un côté à l'autre.
bool Market::drop(const std::string& from, const std::string& to) {
    std::string a, b; int i = 0, j = 0;
    if (dialog().open || !Focus::parse(from, a, i) || (a != "Etal" && a != "Rachat") || !focus_.zone(a).holds(i)) return false;
    if (!Focus::parse(to, b, j)) b = to;
    if (a == b || (b != "Etal" && b != "Rachat")) return false;
    focus_.go(a, focus_.zone(a).index(i));
    to_port_ = a == "Rachat";
    act_on();
    refresh();
    return true;
}

void Market::tick() {
    if (left_day_ < 0) left_day_ = now_ / kDay;
    if (left_ >= 0 && left_day_ != now_ / kDay) { left_ = -1; refresh(); return; }   // la limite d'envoi a changé à minuit : le serveur dira le nouveau reste
    int met = 0;
    for (auto& [id, until] : met_) met += until > now_;
    if (met != met_now_) { refresh(); return; }                   // un croisement finit : le coursier se paie de nouveau
    draw_times();                                                  // un croisement et une vente ne changent pas de minute au même instant
}

}  // namespace aelyra::ui
