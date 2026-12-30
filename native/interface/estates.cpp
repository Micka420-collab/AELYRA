#include "estates.h"

#include <algorithm>
#include <cmath>
#include <tuple>

namespace aelyra::ui {

namespace {

struct Access { const char *id, *name, *icon, *label; };
constexpr Access kDoors[Estates::kAccess] = {{"private", "Privé", "UI/ICO_Cadenas", "privé"}, {"friends", "Amis", "UI/ICO_Groupe", "aux amis"},
                                             {"guild", "Guilde", "UI/ICO_Banniere", "à la guilde"}, {"public", "Tous", "UI/ICO_Portique", "à tous"}};
struct Limit { const char *kind, *name; };
constexpr Limit kCounts[Estates::kLimits] = {{"nook", "Alcôve"}, {"house", "Maisons"}, {"pen", "Enclos"},
                                             {"guild_house", "Maison commune"}, {"guild_hq", "Quartier général"}, {"guild_pen", "Enclos"}};
struct Badge { const char *town, *icon; };
constexpr Badge kBadges[] = {{"city_orea", "UI/ICO_Ancre"}, {"city_ostrelle", "UI/ICO_Selle"}, {"city_cindre", "UI/ICO_Enclume"},
                             {"city_vesperine", "UI/ICO_Blason"}, {"city_aumelin", "UI/ICO_Coupe"}, {"flank_pastures", "UI/ICO_Patte"}};
constexpr size_t kNameMax = 40;                                   // lettres d'un nom écrit, comme le champ de la fiche
constexpr long long kDay = 86400;
constexpr const char* kRepriced = "Le prix a changé";             // les mots du serveur, quand le prix lu n'est plus le bon

int door(const std::string& id) {
    for (int i = 0; i < Estates::kAccess; ++i) if (id == kDoors[i].id) return i;
    return -1;
}
const Badge* badge(const std::string& town) {
    for (auto& b : kBadges) if (town == b.town) return &b;
    return nullptr;
}
std::string gold(long long n) { return number(n) + "\u00A0or"; }
std::string meters(double v) {
    const long long n = std::llround(v * 10);
    return number(n / 10) + (n % 10 ? "," + std::to_string(n % 10) : "");
}
std::string area(double w, double d) { return meters(w) + "\u00A0×\u00A0" + meters(d) + "\u00A0m"; }
std::string of(long long n, long long most) { return number(n) + " sur " + number(most); }
std::string ordinal(int n) {
    static const char* const words[] = {"première", "deuxième", "troisième", "quatrième", "cinquième", "sixième", "septième", "huitième"};
    return n >= 1 && n <= 8 ? words[n - 1] : number(n) + "e";
}
std::string trimmed(const std::string& s) {
    const size_t a = s.find_first_not_of(' '), b = s.find_last_not_of(' ');
    return a == std::string::npos ? "" : s.substr(a, b - a + 1);
}
size_t letters(const std::string& s) {
    size_t n = 0;
    for (char c : s) n += (static_cast<unsigned char>(c) & 0xC0) != 0x80;
    return n;
}
std::string spoken(std::string s) {                               // « 8 places · 4 objets » devient « 8 places et 4 objets »
    const std::string dot = " · ";
    const size_t at = s.find(dot);
    return at == std::string::npos ? s : s.replace(at, dot.size(), " et ");
}
std::string led(const std::string& lead, const std::string& rest) { return rest.empty() ? "" : lead + rest; }
std::string lower(std::string s) {                                // suite d'une phrase : les raisons commencent par une lettre sans accent
    if (!s.empty() && s[0] >= 'A' && s[0] <= 'Z') s[0] = char(s[0] + 32);
    return s;
}
int furniture(const EstateOffer& o) {
    int n = 0;
    for (auto& r : o.rooms) n += r.furniture;
    return n;
}
// Ce que la sorte met en avant : pièces et meubles, animaux et objets, membres et socles.
std::string capacity(const EstateOffer& o) {
    if (o.kind == EstateKind::Pen) return plural(o.places, "place", "places") + " · " + plural(o.objects, "objet", "objets");
    if (o.kind == EstateKind::Headquarters) return plural(o.members, "membre", "membres") + " · " + plural(o.plinths, "socle", "socles");
    return plural(int(o.rooms.size()), "pièce", "pièces") + " · " + plural(furniture(o), "meuble", "meubles");
}
std::string measure(const EstateOffer& o) {                       // la mesure qui compte, seule : une ligne de la liste tient à toutes les tailles de texte
    return o.kind == EstateKind::Pen ? plural(o.places, "place", "places") : o.kind == EstateKind::Headquarters ? plural(o.members, "membre", "membres") : plural(furniture(o), "meuble", "meubles");
}
const char* kind_name(const EstateOffer& o) {
    switch (o.kind) {
        case EstateKind::Pen: return "Enclos";
        case EstateKind::GuildHouse: return "Maison de guilde";
        case EstateKind::Headquarters: return "Quartier général";
        default: return o.forever ? "Alcôve" : "Maison";
    }
}
const char* kind_icon(const EstateOffer& o) {
    switch (o.kind) {
        case EstateKind::Pen: return "UI/ICO_Patte";
        case EstateKind::GuildHouse: return "UI/ICO_Portique";
        case EstateKind::Headquarters: return "UI/ICO_Banniere";
        default: return o.forever ? "UI/ICO_Foyer" : "UI/ICO_Maison";
    }
}
int rank(const EstateOffer& o) {                                  // d'abord pour soi, puis pour la guilde
    if (!o.guild) return o.kind == EstateKind::House ? 0 : 1;
    return o.kind == EstateKind::GuildHouse ? 2 : o.kind == EstateKind::Headquarters ? 3 : 4;
}
// Peut bâtir pour la guilde à ce prix, à lui seul et en un jour. 0 : un geste qui ne coûte rien.
bool pays(const EstateRank& r, long long price) { return r.build && (!price || (r.draw && (r.per_day < 0 || price <= r.per_day))); }
template <class T> const T* by_id(const std::vector<T>& rows, const std::string& id) {
    for (auto& r : rows) if (r.id == id) return &r;
    return nullptr;
}
bool amount(const Json& j, double most, long long& out) {
    if (j.kind != Json::Number || !(j.number >= 0) || j.number > most || j.number != std::floor(j.number)) return false;
    out = static_cast<long long>(j.number);
    return true;
}
bool amount(const Json& j, double most, int& out) {
    long long v = 0;
    if (!amount(j, most, v)) return false;
    out = int(v);
    return true;
}
bool length(const Json& j, double& out) { out = j.num(-1); return out > 0 && out < 10000; }
constexpr double kGold = 9e15, kSmall = 1e6;

bool read(const Json& data, const Catalog& catalog, EstateRegistry& out) {
    for (auto& j : data["villes"].items) {
        EstateTown t;
        t.id = j["id"].str(); t.name = j["nom"].str(); t.trade = j["trait"].str(); t.open = j["libre"].truthy();
        for (auto& z : j["zones"].items) { if (z.str().empty()) return false; t.zones.push_back(z.str()); }
        for (auto& s : j["specialites"].items) { if (!catalog.items.count(s.str())) return false; t.specialties.push_back(s.str()); }
        if (t.id.empty() || t.name.empty() || t.zones.empty() || by_id(out.towns, t.id)) return false;
        out.towns.push_back(t);
    }
    static const std::map<std::string, EstateKind> kinds = {{"house", EstateKind::House}, {"pen", EstateKind::Pen}, {"guild_house", EstateKind::GuildHouse}, {"guild_hq", EstateKind::Headquarters}};
    for (auto& j : data["offres"].items) {
        EstateOffer o;
        const auto kind = kinds.find(j["sorte"].str());
        o.id = j["id"].str(); o.name = j["nom"].str(); o.after = j["suite_de"].str(); o.guild = j["guilde"].truthy(); o.forever = j["a_vie"].truthy();
        if (kind == kinds.end() || o.id.empty() || o.name.empty() || by_id(out.offers, o.id)) return false;
        o.kind = kind->second;
        if (!amount(j["prix"], kGold, o.price) || !amount(j["places"], kSmall, o.places) || !amount(j["objets"], kSmall, o.objects) ||
            !amount(j["socles"], kSmall, o.plinths) || !amount(j["membres"], kSmall, o.members)) return false;
        for (auto& r : j["pieces"].items) {
            EstateRoom room;
            room.id = r["id"].str(); room.name = r["nom"].str();
            if (room.id.empty() || room.name.empty() || !length(r["l"], room.width) || !length(r["p"], room.depth) ||
                !amount(r["prix"], kGold, room.price) || !amount(r["meubles"], kSmall, room.furniture)) return false;
            o.rooms.push_back(room);
        }
        out.offers.push_back(o);
    }
    for (auto& o : out.offers) if (!o.after.empty() && (o.after == o.id || !by_id(out.offers, o.after))) return false;
    for (auto& j : data["terrains"].items) {
        EstatePlot p;
        p.id = j["id"].str(); p.town = j["ville"].str(); p.zone = j["zone"].str(); p.offer = j["offre"].str();
        if (p.id.empty() || p.zone.empty() || !by_id(out.towns, p.town) || !by_id(out.offers, p.offer) || by_id(out.plots, p.id) ||
            !length(j["l"], p.width) || !length(j["p"], p.depth)) return false;
        out.plots.push_back(p);
    }
    const Json& r = data["regles"];
    EstateRules& rules = out.rules;
    for (auto& s : r["maisons"].items) { long long n = 0; if (!amount(s, kSmall, n) || n < 1) return false; rules.steps.push_back(n); }
    for (auto& [kind, n] : r["au_plus"].fields) if (!amount(n, kSmall, rules.most[kind])) return false;
    for (auto& a : r["acces"].items) if (door(a.str()) < 0) return false;
    for (auto& k : r["rangs"].items) {
        if (k["id"].str().empty() || k["nom"].str().empty()) return false;
        EstateRank rank{k["id"].str(), k["nom"].str(), k["batir"].truthy(), k["vendre"].truthy(), k["retire"].kind == Json::Null || k["retire"].truthy(), -1};
        if (k["par_jour"].kind != Json::Null && !amount(k["par_jour"], kGold, rank.per_day)) return false;
        rules.ranks.push_back(rank);
    }
    rules.refund = r["remise"].num(-1); rules.discount = r["rabais"].num(-1);
    return amount(r["amis"], kSmall, rules.friends) && amount(r["membres_sans_qg"], kSmall, rules.members) && rules.refund >= 0 && rules.refund <= 1 &&
           rules.discount >= 0 && rules.discount < 1 && !rules.steps.empty() && !out.towns.empty() && !out.plots.empty() && !rules.ranks.empty();
}

bool read(const Json& data, const EstateRegistry& book, std::vector<Holding>& out) {
    if (data.kind != Json::Array) return false;
    for (auto& j : data.items) {
        Holding h;
        h.id = j["id"].str(); h.plot = j["terrain"].str(); h.offer = j["offre"].str(); h.access = j["acces"].str(); h.guild = j["guilde"].truthy();
        const EstateOffer* o = by_id(book.offers, h.offer);
        if (h.id.empty() || by_id(out, h.id) || !o || !by_id(book.plots, h.plot) || door(h.access) < 0) return false;
        if (!amount(j["paye"], kGold, h.paid) || !amount(j["meubles"], kSmall, h.furniture) || !amount(j["animaux"], kSmall, h.animals) ||
            !amount(j["places"], kSmall, h.places) || !amount(j["objets"], kSmall, h.objects)) return false;
        if ((j["neufs"].kind != Json::Null && !amount(j["neufs"], h.objects, h.fresh)) || (j["finitions"].kind != Json::Null && !amount(j["finitions"], kSmall, h.finishes))) return false;
        for (auto& f : j["amis"].items) { if (f.str().empty()) return false; h.friends.push_back(f.str()); }
        for (auto& r : j["pieces"].items) { if (!by_id(o->rooms, r.str())) return false; h.rooms.insert(r.str()); }
        out.push_back(h);
    }
    return true;
}

}  // namespace

Estates::Estates(const Catalog& catalog) : Board(catalog) {
    focus_.add({"Terrain", 1, kRows, "", "", "", "Achat"});       // le premier groupe reprend la main quand un autre se vide
    focus_.add({"Ville", 1, kTowns, "", "", "", ""});             // gauche et droite, entre les listes, sont traités par key
    focus_.add({"Achat", 1, 1, "", "", "Terrain", "Action"});
    focus_.add({"Action", 2, 1, "Ami", "", "Terrain", ""});
    focus_.add({"Volet", 2, 1, "", "Piece", "Terrain", ""});
    focus_.add({"Piece", 1, kLots, "Volet", "Acces", "", ""});
    focus_.add({"Acces", kAccess, 1, "Piece", "Ami", "Terrain", ""});
    focus_.add({"Ami", 1, kPeople, "Acces", "Action", "", ""});
}

// ---------------------------------------------------------------- Données

// Un registre plus récent change les prix, pas ce que la personne regarde.
void Estates::registry(EstateRegistry registry) {
    const std::string there = town_ ? book_.towns[size_t(town_ - 1)].id : "";
    book_ = std::move(registry);
    held_.erase(std::remove_if(held_.begin(), held_.end(), [&](const Holding& h) { return !offer(h.offer) || !plot(h.plot); }), held_.end());
    town_ = 0;
    for (int i = 0; i < int(book_.towns.size()); ++i) if (book_.towns[size_t(i)].id == there) town_ = i + 1;
    focus_.resize("Ville", int(book_.towns.size()) + 1);
    focus_.zone("Ville").at = town_;
    focus_.reveal("Ville");
    list();
}

void Estates::holdings(std::vector<Holding> held) {
    const bool first = !met_;
    met_ = true;
    held_ = std::move(held);
    if (first && held_.empty()) {                                 // rien à soi : on commence par la ville où l'on se trouve
        for (int i = 0; i < int(book_.towns.size()); ++i) if (book_.towns[size_t(i)].id == here_) { go_town(i + 1); break; }
    }
    list();
    if (first) focus_.go("Terrain");
}

void Estates::known(std::vector<std::string> names) { known_ = std::move(names); }

bool Estates::feed(const std::string& what, const Json& data) {
    if (what == "connus") {
        std::vector<std::string> names;
        if (data.kind != Json::Array) return false;
        for (auto& n : data.items) { if (n.str().empty()) return false; names.push_back(n.str()); }
        known(std::move(names));
    } else if (data.kind != Json::Object) return false;
    else if (what == "registre") {
        EstateRegistry book;
        if (!read(data, catalog_, book)) return false;
        registry(std::move(book));
    } else if (what == "etat") {
        std::vector<Holding> rows;
        EstateGuild g;
        long long mine = 0;
        const Json &k = data["guilde"], &out = k["depense"];     // [jour, or retiré, or dépensé en travaux]
        const std::string town_id = data["ville"].str();
        if (data["nom"].str().empty() || !amount(data["or"], kGold, mine) || !read(data["domaines"], book_, rows) || (!town_id.empty() && !town(town_id))) return false;
        if (k.kind == Json::Object) {
            g.name = k["nom"].str(); g.rank = k["rang"].str();
            if (g.name.empty() || !by_id(book_.rules.ranks, g.rank) || !amount(k["or"], kGold, g.gold) || !amount(k["membres"], kSmall, g.members) || !amount(k["exposees"], kSmall, g.shown)) return false;
            long long built = 0;
            if (out.kind != Json::Null && (out.items.size() != 3 || !amount(out.items[0], kSmall, g.day) || !amount(out.items[1], kGold, g.spent) || !amount(out.items[2], kGold, built))) return false;
            g.spent += built;
        }
        hero(data["nom"].str(), mine, town_id);
        guild(g);
        holdings(std::move(rows));
    } else if (what == "montrer") return show(data["lieu"].str());
    else return false;
    refresh();
    return true;
}

const EstateOffer* Estates::offer(const std::string& id) const { return by_id(book_.offers, id); }
const EstatePlot* Estates::plot(const std::string& id) const { return by_id(book_.plots, id); }
const EstateTown* Estates::town(const std::string& id) const { return by_id(book_.towns, id); }
const Holding* Estates::holding(const std::string& id) const { return by_id(held_, id); }

const EstatePlot* Estates::plot() const {
    const int at = focus_.zone("Terrain").at;
    return at < int(lines_.size()) ? &book_.plots[size_t(lines_[size_t(at)].plot)] : nullptr;
}
const Holding* Estates::held() const {
    const int at = focus_.zone("Terrain").at;
    return at < int(lines_.size()) && lines_[size_t(at)].held >= 0 ? &held_[size_t(lines_[size_t(at)].held)] : nullptr;
}
const EstateTown* Estates::town_shown() const {
    if (town_ > 0 && town_ <= int(book_.towns.size())) return &book_.towns[size_t(town_ - 1)];
    if (const EstatePlot* p = plot()) return town(p->town);
    if (const EstateTown* t = town(here_)) return t;
    return book_.towns.empty() ? nullptr : &book_.towns[0];
}

// ---------------------------------------------------------------- Règles lues dans le registre

std::string Estates::kind_of(const EstateOffer& o) const {
    if (book_.rules.most.count(o.id)) return o.id;                // l'alcôve a sa propre limite
    switch (o.kind) {
        case EstateKind::Pen: return o.guild ? "guild_pen" : "pen";
        case EstateKind::GuildHouse: return "guild_house";
        case EstateKind::Headquarters: return "guild_hq";
        default: return "house";
    }
}

int Estates::count(const std::string& kind) const {
    int n = 0;
    for (auto& h : held_) if (const EstateOffer* o = offer(h.offer)) n += kind_of(*o) == kind;
    return n;
}

long long Estates::base(const EstateOffer& o) const {
    if (kind_of(o) != "house" || book_.rules.steps.empty()) return 1;
    return book_.rules.steps[std::min(size_t(count("house")), book_.rules.steps.size() - 1)];
}

std::string Estates::where(const EstatePlot& p) const {
    const EstateTown* t = town(p.town);
    const std::string zone = catalog_.zone(p.zone), name = t ? t->name : "";
    return zone.empty() || zone == name ? name : name.empty() ? zone : zone + ", " + name;
}

const EstateRank* Estates::own_rank() const { return by_id(book_.rules.ranks, guild_.rank); }

long long Estates::left_today(const EstateRank& r) const { return std::max(0LL, r.per_day - (guild_.day == now_ / kDay ? guild_.spent : 0)); }

std::string Estates::ranks(bool sell, long long price) const {
    std::vector<std::string> names;
    for (auto& r : book_.rules.ranks) if (sell ? r.sell : pays(r, price)) names.push_back(r.name);
    std::string out;
    for (size_t i = 0; i < names.size(); ++i) out += (i == 0 ? "" : i + 1 == names.size() ? " ou " : ", ") + names[i];
    return out;
}

std::string Estates::barred(bool guild, bool sell, long long price) const {
    if (!guild) return "";
    if (guild_.name.empty()) return "Tu n’as pas de guilde";
    const EstateRank* r = own_rank();
    if (r && (sell ? r->sell : r->build)) return "";
    return "Ton rang ne le permet pas" + led(". Il faut être ", ranks(sell, price));
}

// Bâtir pour la guilde entame la même limite du jour qu'un retrait (Guilds.spend). Il faut ensuite que l'or soit là.
std::string Estates::unpaid(long long price, bool guild) const {
    if (const EstateRank* r = guild ? own_rank() : nullptr) {
        if (!r->draw) return "Ton rang ne permet pas de dépenser le trésor" + led(". Il faut être ", ranks(false, price));
        if (r->per_day >= 0 && price > r->per_day) return "Ta limite du jour est de " + gold(r->per_day) + led(". Pour payer, il faut être ", ranks(false, price));
        if (r->per_day >= 0 && price > left_today(*r)) return "Limite de retrait du jour atteinte : il te reste " + gold(left_today(*r)) + " jusqu’à demain";
    }
    const long long gap = price - purse(guild);
    return gap <= 0 ? "" : guild ? "Il manque " + gold(gap) + " au trésor de la guilde" : "Il te manque " + gold(gap);
}

// Les raisons sont cherchées dans l'ordre du serveur. Le voyage seul passe après celles qui le rendraient inutile.
Estates::Deal Estates::buy(const EstatePlot& p, bool anywhere) const {
    const EstateOffer& o = *offer(p.offer);
    const std::string kind = kind_of(o);
    const EstateTown* t = town(p.town);
    Deal d{"estate.buy", {p.id}, "", o.price * base(o), o.guild};
    if (!anywhere && t && !t->open && t->id != here_) {
        d = buy(p, true);
        if (!d.never) d.why = "Rends-toi d’abord à " + t->name;
        return d;
    }
    d.why = barred(o.guild, false, d.price);
    d.never = true;
    if (!d.why.empty()) return d;
    if (kind == "house")
        for (auto& h : held_) {
            const EstateOffer* mine = offer(h.offer);
            const EstatePlot* there = plot(h.plot);
            if (mine && there && kind_of(*mine) == kind && there->town == p.town) { d.why = "Tu as déjà une maison à " + (t ? t->name : ""); return d; }
        }
    const auto most = book_.rules.most.find(kind);
    if (most != book_.rules.most.end() && count(kind) >= most->second) {
        const std::string n = number(most->second);
        d.why = kind == "guild_house" ? "La guilde a déjà sa maison commune" : kind == "guild_hq" ? "La guilde a déjà son quartier général"
              : kind == "guild_pen" ? "La guilde a déjà ses " + n + " enclos" : kind == "pen" ? "Tu as déjà tes " + n + " enclos"
              : kind == "house" ? "Tu as déjà tes " + n + " maisons" : "Tu l’as déjà";
        return d;
    }
    d.why = unpaid(d.price, o.guild);
    d.never = o.guild && !pays(*own_rank(), d.price);
    return d;
}

Estates::Deal Estates::sell(const Holding& h) const {
    const EstateOffer& o = *offer(h.offer);
    Deal d{"estate.sell", {h.id}, "", static_cast<long long>(double(h.paid) * book_.rules.refund), h.guild};
    d.why = barred(h.guild, true);
    if (d.why.empty() && o.forever) d.why = "L’alcôve est à toi pour toujours";
    if (d.why.empty() && h.animals > 0) d.why = "Déplace d’abord " + (h.animals > 1 ? "les " + number(h.animals) + " animaux" : std::string("l’animal"));
    return d;
}

Estates::Deal Estates::enter(const Holding& h) const {
    const EstateOffer* o = offer(h.offer);
    return {"ouvrir_ecran", {o && o->kind == EstateKind::Pen ? "Montures" : "Demeure", h.id}, "", 0, h.guild};
}

std::vector<Estates::Lot> Estates::lots(const EstatePlot& p, const Holding* h) const {
    std::vector<Lot> out;
    const EstateOffer& o = *offer(h ? h->offer : p.offer);
    auto deal = [&](const char* verb, std::vector<std::string> args, long long price) {
        Deal d{verb, std::move(args), barred(h->guild, false, price), price, h->guild};
        if (d.why.empty()) d.why = unpaid(price, h->guild);
        return d;
    };
    if (o.kind == EstateKind::Pen) out.push_back({o.name, capacity(o), h ? "Taille actuelle" : "Compris", {}});
    for (auto& r : o.rooms) {
        Lot l{r.name, area(r.width, r.depth) + " · " + plural(r.furniture, "meuble", "meubles"), "", {}};
        if (h && h->rooms.count(r.id)) l.state = "Construite";
        else if (h) l.deal = deal("estate.room", {h->id, r.id}, r.price);
        else l.state = r.price ? gold(r.price) : "Comprise";
        out.push_back(l);
    }
    std::string from = o.id;
    for (size_t step = 0; step < book_.offers.size(); ++step) {   // les tailles suivantes ; seule la prochaine s'achète
        const EstateOffer* next = nullptr;
        for (auto& x : book_.offers) if (x.after == from) { next = &x; break; }
        if (!next) break;
        Lot l{next->name, capacity(*next), "", {}};
        if (h && step == 0) l.deal = deal("estate.upgrade", {h->id}, next->price);
        else l.state = gold(next->price);
        out.push_back(l);
        from = next->id;
    }
    return out;
}

Estates::Deal Estates::today(const std::string& verb, const std::vector<std::string>& args) const {
    if (args.empty()) return {};
    if (verb == "estate.buy") { const EstatePlot* p = plot(args[0]); return p ? buy(*p) : Deal(); }
    const Holding* h = holding(args[0]);
    if (h && verb == "estate.sell") return sell(*h);
    if (h) for (auto& l : lots(*plot(h->plot), h)) if (l.deal.verb == verb && (verb == "estate.upgrade" || l.deal.args == args)) return l.deal;
    return {};
}

long long Estates::price() const { const EstatePlot* p = plot(); return p ? buy(*p).price : 0; }
std::string Estates::refusal() const { const EstatePlot* p = plot(); return p ? buy(*p).why : ""; }

// ---------------------------------------------------------------- Listes

void Estates::list() {
    lines_.clear();
    if (town_ == 0) {
        for (int i = 0; i < int(held_.size()); ++i)
            for (int p = 0; p < int(book_.plots.size()); ++p) if (book_.plots[size_t(p)].id == held_[size_t(i)].plot) lines_.push_back({p, i});
    } else if (const EstateTown* t = town_shown()) {
        for (int p = 0; p < int(book_.plots.size()); ++p) {
            if (book_.plots[size_t(p)].town != t->id) continue;
            bool owned = false;
            for (int i = 0; i < int(held_.size()); ++i) if (held_[size_t(i)].plot == book_.plots[size_t(p)].id) { lines_.push_back({p, i}); owned = true; }
            if (!owned) lines_.push_back({p, -1});
        }
    }
    auto order = [&](const Line& l) {
        const EstateOffer& o = *offer(l.held >= 0 ? held_[size_t(l.held)].offer : book_.plots[size_t(l.plot)].offer);
        return std::make_tuple(l.held < 0, rank(o), l.held < 0 ? o.price : 0, l.plot, l.held);
    };
    std::sort(lines_.begin(), lines_.end(), [&](const Line& a, const Line& b) { return order(a) < order(b); });
    find();
}

void Estates::find() {
    int at = -1;
    for (int i = 0; i < int(lines_.size()) && at < 0; ++i) if (!pick_held_.empty() && lines_[size_t(i)].held >= 0 && held_[size_t(lines_[size_t(i)].held)].id == pick_held_) at = i;
    for (int i = 0; i < int(lines_.size()) && at < 0; ++i) if (book_.plots[size_t(lines_[size_t(i)].plot)].id == pick_plot_) at = i;
    if (at >= 0) focus_.zone("Terrain").at = at;
    focus_.resize("Terrain", int(lines_.size()));
    if (at >= 0) focus_.reveal("Terrain");
    moved("Terrain", focus_.zone("Terrain").at);
}

void Estates::go_town(int index) {
    const int n = int(book_.towns.size()) + 1;
    town_ = (index % n + n) % n;
    pick_plot_.clear(); pick_held_.clear();
    Zone& rows = focus_.zone("Terrain");
    rows.at = rows.top = 0;
    focus_.zone("Ville").at = town_;
    focus_.reveal("Ville");
    list();
}

void Estates::go_panel(int index) {
    panel_ = index ? 1 : 0;
    focus_.zone("Volet").at = panel_;
    cue("Plier");
}

bool Estates::show(const std::string& place) {
    const Holding* h = holding(place);
    const EstatePlot* p = h ? plot(h->plot) : plot(place);
    if (!p && !town(place)) return false;
    const std::string id = p ? p->id : "", town_id = p ? p->town : place;
    const bool mine = h != nullptr;
    for (int i = 0; i < int(book_.towns.size()); ++i) if (book_.towns[size_t(i)].id == town_id) go_town(mine ? 0 : i + 1);
    pick_plot_ = id;
    pick_held_ = mine ? place : "";
    if (!id.empty()) find();
    focus_.go("Terrain");
    refresh();
    return true;
}

void Estates::gather() {
    const Holding* h = held();
    const std::string name = trimmed(typed_), words = fold(name), scope = h && panel_ == 1 ? h->id + " " + words : "";
    std::map<std::string, size_t> before;                         // même lieu, même filtre : personne ne change de place sous un second appui
    if (scope == scope_) for (auto& p : people_) before.emplace(p.name, before.size());
    scope_ = scope;
    people_.clear();
    if (scope.empty()) return;
    std::vector<std::string> friends = h->friends, others;
    for (auto& k : known_) if (k != name_ && std::find(friends.begin(), friends.end(), k) == friends.end()) others.push_back(k);
    auto alphabet = [](const std::string& a, const std::string& b) { const std::string f = fold(a), g = fold(b); return f != g ? f < g : a < b; };
    std::sort(friends.begin(), friends.end(), alphabet);
    std::sort(others.begin(), others.end(), alphabet);
    bool exact = words.empty() || words == fold(name_) || letters(name) > kNameMax;
    for (auto* names : {&friends, &others}) for (auto& n : *names) exact = exact || fold(n) == words;
    if (!exact) people_.push_back({name, Tie::Typed});            // en tête : Entrée ajoute le nom écrit, jamais un autre
    for (auto& n : friends) if (contains(fold(n), words)) people_.push_back({n, Tie::Friend});
    for (auto& n : others) if (contains(fold(n), words)) people_.push_back({n, Tie::Known});
    auto place = [&](const Person& p) { const auto it = before.find(p.name); return it == before.end() ? before.size() : it->second; };
    std::stable_sort(people_.begin(), people_.end(), [&](const Person& a, const Person& b) { return place(a) < place(b); });
}

int Estates::seat(const std::string& name) const {
    for (int i = 0; i < int(people_.size()); ++i) if (people_[size_t(i)].name == name) return i;
    return -1;
}

// ---------------------------------------------------------------- Gestes

bool Estates::refuse(const std::string& why) { notice_ = why; cue("Refuser"); return true; }

bool Estates::send(const Deal& d) {
    if (d.verb.empty()) return false;
    if (!d.why.empty()) return refuse(d.why);
    ask(d.verb, d.args);
    cue("Valider");
    return true;
}

// Demande qui se paie ou qui rend de l'or : la phrase part avec elle, une question posée entre-temps n'y touche pas.
// Le prix lu part aussi : le serveur ne prend jamais davantage que ce que la question a montré.
void Estates::pay(const Deal& d) {
    std::vector<std::string> args = d.args;
    if (d.verb == "estate.buy" || d.verb == "estate.upgrade") args.push_back(std::to_string(d.price));
    ask_once(d.verb, args, offered_);
}

bool Estates::propose_buy() {
    const EstatePlot* p = plot();
    if (!p) return false;
    const Deal d = buy(*p);
    if (!d.why.empty()) return refuse(d.why);
    const EstateOffer& o = *offer(p->offer);
    const long long times = base(o);
    Dialog q;
    q.tag = "acheter";
    q.title = !d.price ? "Prendre ce lieu ?" : d.guild ? "Acheter pour la guilde ?" : "Acheter ce lieu ?";
    q.yes = d.price ? "Acheter" : "Prendre";
    q.text = o.name + " (" + where(*p) + ")" + (d.price ? " pour " + gold(d.price) + (d.guild ? ", pris au trésor de la guilde " + guild_.name : "") : " : c’est gratuit") + ".";
    if (times > 1) q.text += " Une " + ordinal(count("house") + 1) + " maison coûte " + number(times) + "\u00A0fois son prix de base, " + gold(o.price) + ".";
    if (o.forever) q.text += " Elle sera à toi pour toujours.";
    asked_ = d;
    offered_ = o.name + (d.guild ? " : la guilde est chez elle" : " : tu es chez toi");
    confirm(q);
    return true;
}

bool Estates::propose_lot(int index) {
    const Holding* h = held();
    const EstatePlot* p = plot();
    if (!h || !p) return false;
    const auto all = lots(*p, h);
    if (index < 0 || index >= int(all.size()) || all[size_t(index)].deal.verb.empty()) return false;
    const Lot& l = all[size_t(index)];
    if (!l.deal.why.empty()) return refuse(l.deal.why);
    const EstateOffer& o = *offer(h->offer);
    const bool grow = l.deal.verb == "estate.upgrade";
    Dialog q;
    q.tag = grow ? "agrandir" : "piece";
    q.title = grow ? "Agrandir ce lieu ?" : "Ajouter cette pièce ?";
    q.yes = grow ? "Agrandir" : "Ajouter";
    q.text = grow ? o.name + " devient " + l.name + " pour " + gold(l.deal.price) + " : " + spoken(l.detail) + ", au lieu de " + spoken(capacity(o)) + ". Tout reste en place."
                  : l.name + " pour " + gold(l.deal.price) + " : " + spoken(l.detail) + " au plus, dans " + o.name + ".";
    asked_ = l.deal;
    offered_ = l.name + (grow ? " : c’est plus grand" : " : la pièce est prête");
    confirm(q);
    return true;
}

std::string Estates::sale(const Holding& h) const {
    const EstateOffer& o = *offer(h.offer);
    const std::string back = gold(sell(h).price);
    if (o.kind == EstateKind::Headquarters) {                     // la guilde n'en a qu'un, et sa vente a beaucoup de suites : la part rendue se lit sur la fiche
        std::string out = o.name + " rend " + back + " à la guilde. Sans lui, elle ne recrute plus au-delà de " + number(book_.rules.members) + "\u00A0membres.";
        if (h.furniture) out += h.furniture > 1 ? " Les " + number(h.furniture) + " meubles vont à son coffre." : " Le meuble va à son coffre.";
        if (guild_.shown) out += guild_.shown > 1 ? " Les " + number(guild_.shown) + " victoires exposées quittent leurs socles, mais restent inscrites." : " La victoire exposée quitte son socle, mais reste inscrite.";
        return out + led(" ", lost(h));
    }
    const std::string bag = h.guild ? " au coffre de la guilde." : " dans ton sac.";
    std::string out = o.name + " (" + where(*plot(h.plot)) + ")" + (h.guild ? " rend " + back + " à la guilde" : " te rend " + back) + ", soit " +
                      number(std::llround(book_.rules.refund * 100)) + "\u00A0% des " + gold(h.paid) + " payés.";
    if (h.furniture) out += (h.furniture > 1 ? " Les " + number(h.furniture) + " meubles posés vont" : std::string(" Le meuble posé va")) + bag;
    if (h.fresh > 0) out += " " + number(h.fresh) + (h.fresh > 1 ? "\u00A0objets d’enclos encore neufs vont" : "\u00A0objet d’enclos encore neuf va") + bag;
    return out;
}

// Un objet d'enclos n'est rendu que s'il n'a jamais servi (Herd.unused) ; un mur ou un sol payé à part ne l'est jamais.
std::string Estates::lost(const Holding& h) const {
    const int worn = h.objects - std::max(0, h.fresh);
    if (worn && h.fresh < 0) return "Les objets d’enclos qui ont déjà servi sont perdus.";
    if (worn) return number(worn) + (worn > 1 ? "\u00A0objets d’enclos déjà utilisés sont perdus." : "\u00A0objet d’enclos déjà utilisé est perdu.");
    if (h.finishes < 0) return h.rooms.empty() ? "" : "Les finitions de murs et de sols sont perdues.";
    return h.finishes ? number(h.finishes) + (h.finishes > 1 ? "\u00A0finitions de murs et de sols sont perdues." : "\u00A0finition de mur ou de sol est perdue.") : "";
}

bool Estates::propose_sell() {
    const Holding* h = held();
    if (!h) return false;
    const Deal d = sell(*h);
    if (!d.why.empty()) return refuse(d.why);
    Dialog q;
    q.tag = "vendre"; q.title = "Vendre ce lieu ?"; q.yes = "Vendre"; q.no = "Garder"; q.danger = true;
    q.text = sale(*h);
    told_ = q.text + lost(*h);
    asked_ = d;
    offered_ = offer(h->offer)->name + " : vendu, " + gold(d.price) + (h->guild ? " rendus à la guilde" : " rendus");
    confirm(q);
    return true;
}

bool Estates::perform() {
    if (const Holding* h = held()) return send(enter(*h));
    return propose_buy();
}

bool Estates::open_to(int index) {
    const Holding* h = held();
    if (!h || index < 0 || index >= kAccess) return false;
    if (h->access == kDoors[index].id) return false;
    return send({"estate.access", {h->id, kDoors[index].id}, barred(h->guild, false), 0, h->guild});
}

bool Estates::person(int index) {
    const Holding* h = held();
    if (!h || index < 0 || index >= int(people_.size())) return false;
    const Person who = people_[size_t(index)];
    const std::string why = barred(h->guild, false);
    if (!why.empty()) return refuse(why);
    if (who.tie != Tie::Friend && int(h->friends.size()) >= book_.rules.friends) return refuse("Ta liste est pleine");
    asked_ = {"estate.friend", {h->id, "c:" + who.name, who.tie == Tie::Friend ? "false" : "true"}, "", 0, h->guild};
    written_[who.name] = typed_;
    if (who.tie != Tie::Friend) {
        if (ask_once(asked_.verb, asked_.args)) cue("Valider");
        return true;
    }
    Dialog q;
    q.tag = "retirer"; q.title = "Retirer de la liste ?"; q.yes = "Retirer"; q.no = "Garder";
    q.text = who.name + (h->access == "friends" ? " ne pourra plus entrer grâce à cette liste." : " ne sera plus dans la liste d’amis de ce lieu.");
    confirm(q);
    return true;
}

// Ce qui est montré est ce qui part : si le prix ou ce qu'une vente perd a changé pendant la question, rien n'est demandé.
void Estates::confirmed(const std::string& tag, long long) {
    const Deal seen = asked_;
    if (tag == "retirer") { ask_once(seen.verb, seen.args); return; }
    const Deal now = today(seen.verb, seen.args);
    const bool other = now.verb.empty() || (tag == "vendre" && sale(*holding(seen.args[0])) + lost(*holding(seen.args[0])) != told_);
    if (!now.why.empty()) refuse(now.why);
    else if (!now.verb.empty() && now.price != seen.price) refuse(std::string(kRepriced) + " : " + gold(now.price) + ". Rien n’a été demandé.");
    else if (other) refuse("Ce lieu a changé. Regarde-le avant de confirmer.");
    else pay(now);
}

std::string Estates::dialog_note(const std::string& tag, long long) {
    if (tag == "retirer") return "";
    const Holding* h = tag == "vendre" ? holding(asked_.args[0]) : nullptr;
    if (h && offer(h->offer)->kind == EstateKind::Headquarters) return "";   // ses conséquences prennent déjà toute la question
    if (h && !lost(*h).empty()) return lost(*h);
    if (!asked_.price) return "";
    if (tag == "vendre") return asked_.guild ? "Trésor de la guilde ensuite : " + gold(guild_.gold + asked_.price) + "." : "Tu auras alors " + gold(gold_ + asked_.price) + ".";
    const long long left = purse(asked_.guild) - asked_.price;
    if (left < 0) return "";
    if (!asked_.guild) return "Il te restera " + gold(left) + ".";
    const EstateRank* r = own_rank();
    if (!r || r->per_day < 0 || guild_.day < 0) return "Il restera " + gold(left) + " à la guilde.";
    return "Il restera " + gold(std::max(0LL, left_today(*r) - asked_.price)) + " de ta limite du jour, " + number(left) + " au trésor.";
}

// Le serveur a accepté : la liste le montre sans attendre l'état suivant.
void Estates::befriend(const std::string& place, const std::string& name, bool on) {
    for (auto& h : held_) if (h.id == place) {
        h.friends.erase(std::remove(h.friends.begin(), h.friends.end(), name), h.friends.end());
        if (on) h.friends.push_back(name);
    }
}

// Le champ se vide, la liste revient entière : la personne reste sur la même case, où un second appui la vise encore.
void Estates::unfilter(const std::string& name) {
    Zone& z = focus_.zone("Ami");
    const int slot = std::max(0, seat(name) - z.top);
    typed_.clear();
    settle();
    const int now = seat(name), last = int(people_.size()) - 1;
    if (now < 0) return;
    z.top = std::max(0, std::min(now - slot, last + 1 - z.rows));
    z.at = std::min(z.top + slot, last);
    const Person who = people_[size_t(now)];
    people_.erase(people_.begin() + now);
    people_.insert(people_.begin() + z.at, who);
}

void Estates::answered(const Demand& sent, bool ok, const std::string& reason) {
    if (sent.verb == "estate.friend" && sent.args.size() == 3) {
        const std::string name = sent.args[1].substr(2), then = written_[name];   // ce que montrait le champ : le nom, ou un filtre
        written_.erase(name);
        if (ok) befriend(sent.args[0], name, sent.args[2] == "true");
        if (ok && !typed_.empty() && typed_ == then) unfilter(name);
    }
    std::string said = reason;
    if (!ok && reason == kRepriced && sent.args.size() == 2) {     // la personne reste sur la fiche, au nouveau prix s'il est déjà connu
        const long long now = today(sent.verb, sent.args).price;
        said += (now && std::to_string(now) != sent.args[1] ? " : " + gold(now) + " à présent" : "") + std::string(". Rien n’a été payé.");
    }
    Board::answered(sent, ok, said);
    if (ok && !sent.done.empty()) cue("Pieces");
}

void Estates::rest() {
    Board::rest();
    typed_.clear(); written_.clear(); people_.clear();
}

bool Estates::press(const std::string& zone, int index) {
    if (zone == "Ville") { focus_.go("Terrain"); return true; }   // moved a déjà changé de ville
    if (zone == "Terrain") return again() && perform();           // un premier clic choisit, le second agit
    if (zone == "Achat") return propose_buy();
    if (zone == "Action") return index == 0 ? perform() : propose_sell();
    if (zone == "Volet") return true;
    if (zone == "Piece") return propose_lot(index);
    if (zone == "Acces") return open_to(index);
    if (zone == "Ami") return person(index);
    return false;
}

bool Estates::second(const std::string& zone, int) { return zone == "Terrain" && perform(); }

bool Estates::key(Act action) {
    auto go = [&](const char* zone) { if (!focus_.go(zone)) return false; cue("Survol"); return true; };
    const std::string at = focus_.current();
    // D'une liste à l'autre, chacune garde son choix : on ne change pas de ville en passant à gauche.
    if (action == Act::Left && at == "Terrain") return go("Ville");
    if (action == Act::Left && (at == "Piece" || at == "Ami")) return go("Terrain");
    if (action == Act::Right && at == "Ville") return go("Terrain");
    if (action == Act::NextTab || action == Act::PrevTab) {
        go_town(town_ + (action == Act::NextTab ? 1 : -1));
        cue("Page");
        if (at != "Ville" && !focus_.go("Terrain")) focus_.go("Ville");
        return true;
    }
    const Holding* h = held();
    if (action == Act::Alt1 && h) { go_panel(1 - panel_); settle(); focus_.go("Volet"); return true; }
    if (action == Act::Alt2 && h) {
        const std::string why = barred(h->guild, false);
        if (!why.empty()) return refuse(why);
        if (panel_ != 1) go_panel(1);
        settle();
        if (!focus_.go("Ami", 0)) focus_.go("Acces");
        edit("Nom");
        return true;
    }
    if (action == Act::Alt3 && h) {
        if (at == "Ami" && focus_.zone("Ami").at < int(people_.size()) && people_[size_t(focus_.zone("Ami").at)].tie == Tie::Friend) return person(focus_.zone("Ami").at);
        return propose_sell();
    }
    return false;
}

bool Estates::back() {
    if (typed_.empty()) { close(); return true; }
    typed_.clear();
    return true;
}

void Estates::moved(const std::string& zone, int index) {
    if (zone == "Ville" && index != town_) { go_town(index); cue("Page"); }
    else if (zone == "Volet" && index != panel_) go_panel(index);
    else if (zone == "Terrain") {
        const EstatePlot* p = plot();
        const Holding* h = held();
        const std::string id = p ? p->id : "", mine = h ? h->id : "";
        if (id != pick_plot_ || mine != pick_held_) { typed_.clear(); focus_.zone("Piece").at = focus_.zone("Ami").at = focus_.zone("Ami").top = 0; }
        pick_plot_ = id;
        pick_held_ = mine;
    }
}

void Estates::wrote(const std::string& field, const std::string& text) {
    if (field != "Nom" || !held() || panel_ != 1) return;
    typed_ = text;
    settle();
    focus_.go("Ami", 0);
}

// ---------------------------------------------------------------- Dessin

void Estates::tick() {
    if (now_ / kDay == day_) return;
    day_ = now_ / kDay;
    refresh();
}

void Estates::settle() {
    const EstatePlot* p = plot();
    const Holding* h = held();
    gather();
    int rows = 0;
    if (h && p && panel_ == 0) {
        const auto all = lots(*p, h);
        if (std::any_of(all.begin(), all.end(), [](const Lot& l) { return !l.deal.verb.empty(); })) rows = int(all.size());
    }
    focus_.resize("Volet", h ? 2 : 0);
    focus_.resize("Piece", rows);
    focus_.resize("Acces", h && panel_ == 1 ? kAccess : 0);
    focus_.resize("Ami", int(people_.size()));
    focus_.resize("Achat", p && !h ? 1 : 0);
    focus_.resize("Action", h ? 2 : 0);
}

// Fond d'une ligne sans choix durable : là où est la sélection, ou sous le pointeur.
const char* Estates::mark(const std::string& zone, int slot) const {
    return !lit(zone, slot) ? "Vide" : focus_.on(zone, focus_.zone(zone).index(slot)) ? "Choisi" : "Survol";
}

void Estates::draw_choice(const std::string& zone, int slot, const char* name, const char* icon, bool chosen) {
    const std::string w = Focus::name(zone, slot);
    draw_tab(view_, w, name, icon, chosen, lit(zone, slot));
    view_.shown(w + "_Lueur", lit(zone, slot) && focus_.on(zone, slot));   // un onglet ouvert ne dit pas, seul, que la sélection est sur lui
}

void Estates::draw_towns() {
    const Zone& z = focus_.zone("Ville");
    for (int i = 0; i < kTowns; ++i) {
        const std::string w = Focus::name("Ville", i);
        view_.shown(w, z.holds(i));
        if (!z.holds(i)) { view_.style(w + "_Fond", "Vide"); continue; }
        const int index = z.index(i);
        const EstateTown* t = index ? &book_.towns[size_t(index - 1)] : nullptr;
        int mine = 0;
        for (auto& h : held_) { const EstatePlot* p = plot(h.plot); mine += !t || (p && p->town == t->id); }
        const Badge* b = t ? badge(t->id) : nullptr;
        const bool on = lit("Ville", i);
        view_.style(w + "_Fond", index == town_ ? (on ? "Choisi" : "ChoisiLoin") : on ? "Survol" : "Vide");
        view_.image(w + "_Icone", !t ? "UI/ICO_Foyer" : b ? b->icon : "UI/ICO_Maison");
        view_.text(w + "_Nom", t ? t->name : "Mes lieux");
        view_.shown(w + "_Ici", t && t->id == here_);
        view_.text(w + "_Compte", mine ? (t ? plural(mine, "lieu", "lieux") : number(mine)) : "");
    }
}

void Estates::draw_town() {
    const EstateTown* t = town_shown();
    view_.shown("Cite", t != nullptr);
    if (!t) return;
    const EstatePlot* p = plot();
    view_.image("Cite_Carte", "Cartes/" + (p && p->town == t->id ? p->zone : t->zones[0]));
    view_.text("Cite_Nom", t->name);
    view_.style("Cite_Nom", badge(t->id) ? t->id : "Autre");
    view_.text("Cite_Etat", t->open ? "Hors des villes : on y achète de partout." : t->id == here_ ? "Tu es ici. Tu peux y acheter." : "Rends-toi sur place pour y acheter.");
    view_.text("Cite_Trait", t->open ? "Herbages et cultures près du refuge. On y a son enclos, seul ou en guilde." : t->trade);
    const bool sells = !t->specialties.empty();
    view_.shown("Cite_Marche", sells);
    if (sells) view_.text("Cite_Marche", "Au marché, environ " + number(std::llround(book_.rules.discount * 100)) + "\u00A0% moins cher :");
    for (int i = 0; i < kSpecialties; ++i) {
        const std::string w = Focus::name("Specialite", i);
        const bool on = i < int(t->specialties.size());
        view_.shown(w, on);
        if (!on) continue;
        view_.image(w + "_Icone", icon(t->specialties[size_t(i)]));
        view_.text(w + "_Nom", catalog_.item(t->specialties[size_t(i)]).name);
    }
}

void Estates::draw_rows() {
    int guild = 0;
    for (auto& h : held_) guild += h.guild;
    const int mine = int(held_.size()) - guild;
    view_.text("Liste_Titre", town_ ? "Terrains" : "Mes lieux");
    std::string note = town_ ? "Jamais épuisés, sans loyer" : number(mine) + " à toi";
    if (!town_ && guild) note += ", " + number(guild) + " à la guilde";
    view_.text("Liste_Note", note);

    const Zone& z = focus_.zone("Terrain");
    for (int i = 0; i < kRows; ++i) {
        const std::string w = Focus::name("Terrain", i);
        view_.shown(w, z.holds(i));
        if (!z.holds(i)) { view_.style(w + "_Fond", "Vide"); continue; }
        const int index = z.index(i);
        const EstatePlot& p = book_.plots[size_t(lines_[size_t(index)].plot)];
        const Holding* h = lines_[size_t(index)].held >= 0 ? &held_[size_t(lines_[size_t(index)].held)] : nullptr;
        const EstateOffer& o = *offer(h ? h->offer : p.offer);
        const bool on = lit("Terrain", i);
        view_.style(w + "_Fond", z.at == index ? (on ? "Choisi" : "ChoisiLoin") : on ? "Survol" : "Vide");
        view_.image(w + "_Icone", kind_icon(o));
        view_.text(w + "_Nom", o.name);
        std::string line = std::string(kind_name(o)) + " · " + measure(o);
        if (h && !town_) line = where(p);
        else if (h) line = o.kind == EstateKind::Pen ? plural(o.places - h->places, "place libre", "places libres") + " sur " + number(o.places)
                         : plural(int(h->rooms.size()), "pièce", "pièces") + " sur " + number(int(o.rooms.size())) + " · " + plural(h->furniture, "meuble", "meubles");
        view_.text(w + "_Genre", line);
        if (h) {
            view_.text(w + "_Prix", h->guild ? "À la guilde" : "À toi");
            view_.text(w + "_Etat", kDoors[door(h->access)].label);
        } else {
            const Deal d = buy(p);
            view_.text(w + "_Prix", d.price ? gold(d.price) : "Gratuit");
            view_.text(w + "_Etat", "libre");
        }
        view_.style(w + "_Prix", h ? (h->guild ? "Guilde" : "Mien") : "Libre");
        view_.shown(w + "_Marque", !h && !buy(p, true).why.empty());   // ce qui bloquerait même une fois sur place
    }
    draw_rail(view_, z, "Rail", kRailRun);
    view_.shown("Liste_Vide", lines_.empty());
    if (lines_.empty()) {
        const EstateOffer* gift = nullptr;
        for (auto& o : book_.offers) if (!o.price && !o.guild) gift = &o;
        view_.text("Liste_Vide", book_.plots.empty() ? "Le registre est fermé." : gift ? "Tu n’as encore aucun lieu. «\u00A0" + gift->name + "\u00A0» se prend sans rien payer. Choisis une ville pour voir ses terrains."
                                                                                      : "Tu n’as encore aucun lieu. Choisis une ville pour voir ses terrains.");
    }
}

void Estates::draw_limits() {
    for (int i = 0; i < kLimits; ++i) {
        const auto most = book_.rules.most.find(kCounts[i].kind);
        const Fact f{kCounts[i].name, most == book_.rules.most.end() ? "–" : of(count(kCounts[i].kind), most->second), 0};
        draw_fact(view_, Focus::name("LimiteLigne", i), &f);
    }
    view_.text("Bourse_Or", number(gold_));
    view_.text("Limite_Or", gold(gold_));
    view_.text("Limite_Guilde", guild_.name.empty() ? "Une guilde" : "Ta guilde");
    view_.text("Limite_Tresor", guild_.name.empty() ? "" : gold(guild_.gold));
}

void Estates::draw_place() {
    const EstatePlot* p = plot();
    const Holding* h = held();
    view_.shown("Lieu", p != nullptr);
    view_.shown("Lieu_Vide", p == nullptr);
    if (!p) {
        view_.shown("PageLieu", false);
        view_.shown("PageVisites", false);
        view_.text("Lieu_Vide", "Choisis une ville, puis un terrain, pour lire sa fiche.");
        return;
    }
    const EstateOffer& o = *offer(h ? h->offer : p->offer);
    const Deal d = h ? sell(*h) : buy(*p);
    view_.image("Lieu_Icone", kind_icon(o));
    view_.text("Lieu_Nom", o.name);
    const std::string zone = catalog_.zone(p->zone);              // la ville est nommée à gauche
    view_.text("Lieu_Genre", std::string(kind_name(o)) + " · " + (zone.empty() ? where(*p) : zone));
    view_.shown("Lieu_Phrase", !h);
    if (!h) view_.text("Lieu_Phrase", o.guild ? "Chaque guilde a le sien, sans loyer ni saisie." : "Chacun a le sien, sans loyer ni saisie.");
    for (int i = 0; i < 2; ++i) {
        const std::string w = Focus::name("Volet", i);
        view_.shown(w, h != nullptr);
        if (h) draw_choice("Volet", i, i ? "Qui entre" : "Le lieu", i ? "UI/ICO_Groupe" : "UI/ICO_Maison", i == panel_);
        else view_.shown(w + "_Lueur", false);
    }
    const bool visits = h && panel_ == 1;
    view_.shown("PageLieu", !visits);
    view_.shown("PageVisites", visits);

    std::string warning;
    if (visits) draw_visits(*h);
    else {
        std::vector<Fact> facts;
        auto fact = [&](const char* label, const std::string& value) { facts.push_back({label, value, 0}); };
        fact("Terrain", area(p->width, p->depth));
        int room = 0;                                             // meubles au plus, dans les pièces construites ou comprises
        for (auto& r : o.rooms) if (h ? h->rooms.count(r.id) > 0 : r.price == 0) room += r.furniture;
        if (o.kind == EstateKind::Pen) {
            if (!h) fact("Animaux", plural(o.places, "place", "places"));
            else fact("Places prises", of(h->places, o.places) + (h->animals ? " · " + plural(h->animals, "animal", "animaux") : ""));
            fact("Objets d’enclos", h ? of(h->objects, o.objects) : number(o.objects) + " au plus");
        } else {
            if (o.kind == EstateKind::Headquarters) {
                fact("Membres", h ? of(guild_.members, o.members) : number(o.members) + " au plus");
                fact("Victoires exposées", h ? of(guild_.shown, o.plinths) : number(o.plinths) + " au plus");
            }
            const int all = furniture(o);
            fact("Meubles", h ? of(h->furniture, room) : all > room ? number(room) + " à " + number(all) + ", selon les pièces" : number(room) + " au plus");
        }
        if (h) {
            if (h->paid) fact("Rendu à la vente", gold(d.price) + " sur " + number(h->paid) + " payés");
        } else {
            const std::string kind = kind_of(o);
            const auto most = book_.rules.most.find(kind);
            if (most != book_.rules.most.end()) fact(o.guild ? "La guilde en a" : "Tu en as", of(count(kind), most->second));
            if (base(o) > 1) facts.push_back({"Ta " + ordinal(count(kind) + 1) + " maison", gold(o.price) + " × " + number(base(o)), 0});
        }
        for (int i = 0; i < kLines; ++i) draw_fact(view_, Focus::name("LieuLigne", i), i < int(facts.size()) ? &facts[size_t(i)] : nullptr);

        const auto all = lots(*p, h);
        const Zone& z = focus_.zone("Piece");
        view_.text("Pieces_Titre", o.kind == EstateKind::Pen ? "Tailles" : o.kind == EstateKind::Headquarters ? "Salles et tailles" : "Pièces");
        for (int i = 0; i < kLots; ++i) {
            const std::string w = Focus::name("Piece", i), button = w + "_Bouton";
            const int index = z.top + i;
            const bool on = index < int(all.size());
            view_.shown(w, on);
            view_.style(w + "_Fond", z.holds(i) ? mark("Piece", i) : "Vide");
            if (!on) continue;
            const Lot& l = all[size_t(index)];
            const bool sold = !l.deal.verb.empty();
            view_.text(w + "_Nom", l.name);
            view_.text(w + "_Detail", l.detail);
            view_.shown(button, sold);
            view_.shown(w + "_Prix", !sold);
            if (sold && lit("Piece", i)) warning = l.deal.why;
            if (sold) draw_button(view_, button, gold(l.deal.price), l.deal.why.empty(), lit("Piece", i));
            else view_.text(w + "_Prix", l.state);
        }
        if (h && warning.empty() && !d.why.empty()) warning = "Vente impossible : " + lower(d.why);
        if (!h) {
            warning = d.why;
            const std::string then = buy(*p, true).why;           // ce qui manquerait encore une fois sur place
            if (!then.empty() && then != warning) warning += ". " + then;
        }
    }
    if (visits && !barred(h->guild, false).empty()) warning = barred(h->guild, false);
    view_.shown("Lieu_Alerte", !warning.empty());
    if (!warning.empty()) view_.text("Lieu_Alerte", warning);

    view_.shown("Achat_00", !h);
    for (int i = 0; i < 2; ++i) view_.shown(Focus::name("Action", i), h != nullptr);
    if (h) {
        draw_button(view_, "Action_00", o.kind == EstateKind::Pen ? "Voir les animaux" : "Entrer", true, lit("Action", 0));
        draw_button(view_, "Action_01", "Vendre", d.why.empty(), lit("Action", 1));
    } else draw_button(view_, "Achat_00", d.price ? (o.guild ? "Acheter pour la guilde, " : "Acheter, ") + gold(d.price) : "Prendre, gratuit", d.why.empty(), lit("Achat", 0));
}

void Estates::draw_visits(const Holding& h) {
    for (int i = 0; i < kAccess; ++i) draw_choice("Acces", i, kDoors[i].name, kDoors[i].icon, h.access == kDoors[i].id);
    std::string who = h.guild ? "Les membres de la guilde entrent toujours." : "Personne d’autre que toi.";
    if (h.access == "public") who = "Tout le monde peut entrer.";
    else if (h.access == "friends") who = h.guild ? "Les membres de la guilde, et les amis de cette liste." : h.friends.empty() ? "Tes amis, mais ta liste est encore vide." : "Toi et les amis de cette liste.";
    else if (h.access == "guild" && !h.guild) who = guild_.name.empty() ? "Ta guilde, mais tu n’en as pas encore." : "Toi et la guilde " + guild_.name + ".";
    if (h.access != "friends" && !h.friends.empty()) who += " La liste d’amis ne sert qu’avec «\u00A0Amis\u00A0».";
    view_.text("Acces_Texte", who);
    view_.text("Amis_Compte", of(int(h.friends.size()), book_.rules.friends));
    view_.typed("Nom", typed_);
    const Zone& z = focus_.zone("Ami");
    for (int i = 0; i < kPeople; ++i) {
        const std::string w = Focus::name("Ami", i);
        view_.shown(w, z.holds(i));
        view_.style(w + "_Fond", z.holds(i) ? mark("Ami", i) : "Vide");
        if (!z.holds(i)) continue;
        const Person& who_is = people_[size_t(z.index(i))];
        const bool on = lit("Ami", i), mine = who_is.tie == Tie::Friend;
        view_.image(w + "_Icone", mine ? "UI/ICO_Coche" : who_is.tie == Tie::Typed ? "UI/ICO_Plume" : "UI/ICO_Cercle");
        view_.text(w + "_Nom", who_is.name);
        view_.style(w + "_Nom", on ? "Vif" : mine ? "Ami" : "Autre");
        view_.text(w + "_Geste", mine ? "Retirer" : "Ajouter");
        view_.style(w + "_Geste", on ? "Vif" : "Normal");
    }
    draw_rail(view_, z, "RailAmis", kPeopleRun);
    view_.shown("Amis_Vide", people_.empty());
    if (people_.empty()) view_.text("Amis_Vide", trimmed(typed_).empty() ? "Ta liste est vide. Écris un nom pour l’ajouter." : fold(trimmed(typed_)) == fold(name_) ? "C’est toi : tu entres déjà." : "Ce nom est trop long.");
}

void Estates::draw_help() {
    const EstatePlot* p = plot();
    const Holding* h = held();
    const std::string at = focus_.current();
    std::vector<std::pair<Act, std::string>> help;
    if (at == "Ville") help.push_back({Act::Accept, "Voir les terrains"});
    else if (at == "Piece" && h && p) {
        const auto all = lots(*p, h);
        const int i = focus_.zone("Piece").at;
        if (i < int(all.size()) && !all[size_t(i)].deal.verb.empty()) help.push_back({Act::Accept, all[size_t(i)].deal.verb == "estate.upgrade" ? "Agrandir" : "Ajouter"});
    } else if (at == "Acces") help.push_back({Act::Accept, "Choisir"});
    else if (at == "Ami" && focus_.zone("Ami").at < int(people_.size())) help.push_back({Act::Accept, people_[size_t(focus_.zone("Ami").at)].tie == Tie::Friend ? "Retirer" : "Ajouter"});
    else if (at == "Action" && focus_.zone("Action").at == 1) help.push_back({Act::Accept, "Vendre"});
    else if (h) { const EstateOffer* o = offer(h->offer); help.push_back({Act::Accept, o && o->kind == EstateKind::Pen ? "Voir les animaux" : "Entrer"}); }
    else if (p) help.push_back({Act::Accept, buy(*p).price ? "Acheter" : "Prendre"});
    help.push_back({Act::NextTab, "Ville suivante"});
    if (h) {
        help.push_back({Act::Alt1, panel_ ? "Le lieu" : "Qui entre"});
        help.push_back({Act::Alt2, "Écrire un nom"});
        help.push_back({Act::Alt3, at == "Ami" && focus_.zone("Ami").at < int(people_.size()) && people_[size_t(focus_.zone("Ami").at)].tie == Tie::Friend ? "Retirer" : "Vendre"});
    }
    help.push_back({Act::Back, typed_.empty() ? "Fermer" : "Effacer"});
    draw_hints(help);
}

void Estates::draw() {
    draw_towns();
    draw_town();
    draw_rows();
    draw_limits();
    draw_place();
    draw_help();
}

}  // namespace aelyra::ui
