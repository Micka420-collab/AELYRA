#include "bank.h"

#include <algorithm>
#include <cmath>

namespace aelyra::ui {

namespace {

constexpr long long kDay = 86400, kWeek = 7 * kDay;
constexpr double kMaxNumber = 9e15;                               // au-delà, un nombre JSON n'est plus exact

struct Tab { const char *name, *icon; };
constexpr Tab kTabNames[Bank::kTabs] = {{"Compte", "UI/ICO_Balance"}, {"Envoyer", "UI/ICO_Plume"}, {"Coffres", "UI/ICO_Coffre"}, {"Sécurité", "UI/ICO_Cadenas"}};
constexpr Tab kPaneNames[Bank::kPanes] = {{"Ton sac", "UI/ICO_SacOrne"}, {"Journal", "UI/ICO_Plume"}, {"Partage", "UI/ICO_Groupe"}};

struct Word { const char *id, *text; };
constexpr Word kMotiveNames[] = {{"gift", "Cadeau"}, {"debt", "Dette"}, {"loot_share", "Part de butin"}, {"craft_order", "Commande"}, {"guild_help", "Aide de guilde"}};
struct Reason { const char *id, *text, *icon; };
constexpr Reason kReasons[] = {
    {"bank_deposit", "Dépôt", "UI/ICO_Coffre"}, {"bank_withdraw", "Retrait", "UI/ICO_SacOrne"}, {"transfer_out", "Envoi, frais compris", "UI/ICO_Plume"},
    {"transfer_back", "Envoi repris", "UI/ICO_Rotation"}, {"transfer_in", "Envoi reçu", "UI/ICO_Pieces"}, {"market_sale", "Vente très chère", "UI/ICO_Pieces"},
    {"custody", "Frais de garde", "UI/ICO_Balance"}};
constexpr const char* kRightIds[] = {"", "look", "put", "take", "own"};
constexpr const char* kRightNames[] = {"aucun droit", "voir", "déposer", "prendre", "tu le règles"};

bool parse_right(const std::string& id, Right& out) {
    for (int i = 1; i < 5; ++i) if (id == kRightIds[i]) { out = Right(i); return true; }
    return false;
}
std::string gold(long long n) { return number(n) + "\u00A0or"; }
std::string signed_gold(long long n) { return (n > 0 ? "+" : "") + gold(n); }
std::string spell(long long s) {                                  // un délai fixe, dans une phrase : « 1 jour » plutôt que « 1 j »
    return s && s % kDay == 0 ? plural(s / kDay, "jour", "jours") : s && s % 3600 == 0 ? plural(s / 3600, "heure", "heures") : duration(s);
}
std::string trim(const std::string& s) {
    const size_t a = s.find_first_not_of(' '), b = s.find_last_not_of(' ');
    return a == std::string::npos ? "" : s.substr(a, b - a + 1);
}
int letters(const std::string& s) {                               // caractères, pas octets
    return int(std::count_if(s.begin(), s.end(), [](char c) { return (static_cast<unsigned char>(c) & 0xC0) != 0x80; }));
}
std::string quoted(const std::string& s) { return "«\u00A0" + s + "\u00A0»"; }
int rank(const std::string& rarity) {
    static const char* const order[] = {"common", "uncommon", "rare", "epic", "legendary", "mythic"};
    for (int i = 0; i < 6; ++i) if (rarity == order[i]) return i;
    return 0;
}
bool holds(const std::vector<std::string>& list, const std::string& x) { return std::find(list.begin(), list.end(), x) != list.end(); }

}  // namespace

Bank::Bank(const Catalog& catalog) : Board(catalog) {
    // Un groupe vide laisse passer : les voisins de Sac, Trace et Droit mènent toujours au volet ouvert.
    focus_.add({"Caisse", 2, 2, "", "", "", "Releve"});
    focus_.add({"Releve", 1, kStatement, "", "", "Caisse", ""});

    focus_.add({"Qui", 1, 1, "", "Carnet", "", "Envoi"});
    focus_.add({"Carnet", 1, kContacts, "Qui", "Montant", "", "Envoi"});
    focus_.add({"Montant", 1, 1, "Carnet", "Motif", "", ""});
    focus_.add({"Motif", 2, kMotives / 2, "Montant", "Envoi", "", "Envoi"});
    focus_.add({"Envoi", 1, 1, "Montant", "Recu", "Motif", "Route"});
    focus_.add({"Route", 1, kRoutes, "", "Recu", "Envoi", ""});
    focus_.add({"Recu", 1, kArrivals, "Route", "", "Envoi", ""});

    focus_.add({"Coffre", 1, kCoffers, "", "Ouvrir", "", "Contenu"});
    focus_.add({"Ouvrir", 1, 1, "Coffre", "Regler", "", "Contenu"});
    focus_.add({"Regler", 2, 1, "Ouvrir", "", "", "Prendre"});
    focus_.add({"Contenu", kCols, kRows, "", "Prendre", "Coffre", "Pour"});
    focus_.add({"Prendre", 1, 1, "Contenu", "", "Regler", "Deposer"});
    focus_.add({"Pour", 2, 1, "", "Nom", "Contenu", "Sac"});
    focus_.add({"Nom", 1, 1, "Pour", "Creer", "Coffre", "Sac"});
    focus_.add({"Creer", 1, 1, "Nom", "", "Ouvrir", "Sac"});
    focus_.add({"Volet", kPanes, 1, "", "Sac", "Contenu", ""});
    focus_.add({"Sac", kCols, kRows, "Volet", "Deposer", "Pour", "Trace"});
    focus_.add({"Deposer", 1, 1, "Sac", "Trace", "Prendre", "Invite"});
    focus_.add({"Trace", 1, kLines, "Volet", "Droit", "Pour", "Droit"});
    focus_.add({"Droit", 3, kPeople, "Volet", "Invite", "Pour", ""});
    focus_.add({"Invite", 1, 1, "Droit", "", "Prendre", ""});

    focus_.add({"Verrou", 1, 1, "", "", "", "Secours"});
    focus_.add({"Secours", 1, 1, "", "", "Verrou", "Acces"});
    focus_.add({"Acces", 1, kAccess, "", "", "Secours", ""});
    focus_.add({"Onglet", kTabs, 1, "", "", "", ""});             // en dernier : un groupe qui se vide rend la main à l'onglet ouvert
    show(kAccount);
}

// ---------------------------------------------------------------- Données

void Bank::bag(const std::map<std::string, long long>& items) {
    bag_.clear();
    for (auto& [id, n] : items) if (n > 0 && catalog_.items.count(id)) bag_[id] = n;
    stale_ = true;
}

void Bank::coffers(std::vector<Coffer> all) {
    std::string fresh;
    for (auto& c : all) if (std::none_of(coffers_.begin(), coffers_.end(), [&](const Coffer& old) { return old.id == c.id; })) fresh = c.id;
    coffers_ = std::move(all);
    std::stable_sort(coffers_.begin(), coffers_.end(), [](const Coffer& a, const Coffer& b) { return a.owner < b.owner; });
    if (awaited_ && !fresh.empty()) { coffer_ = fresh; opening_ = awaited_ = false; }
    if (!coffer()) coffer_ = coffers_.empty() ? "" : coffers_.front().id;
    if (coffers_.empty()) pane_ = kBag;
    stale_ = true;
}

const Coffer* Bank::find(const std::string& id) const {
    for (auto& c : coffers_) if (c.id == id) return &c;
    return nullptr;
}
const Coffer* Bank::coffer() const { return find(coffer_); }

bool Bank::feed(const std::string& what, const Json& data) {
    if (data.kind != Json::Object) return false;
    bool ok = true;                                               // tout est lu et vérifié avant le premier changement
    auto count = [&](const Json& v, double low = 0) {
        const bool good = v.kind == Json::Number && v.number >= low && v.number <= kMaxNumber;   // faux aussi pour un nombre invalide
        if (!good) ok = false;
        return good ? static_cast<long long>(v.number) : 0LL;
    };
    auto small = [&](const Json& v, double low = 0) { const long long n = count(v, low); if (n > 1000000000) ok = false; return ok ? int(n) : 0; };
    auto text = [&](const Json& v) { if (v.kind != Json::String || v.text.empty()) ok = false; return v.text; };
    auto texts = [&](const Json& v) { std::vector<std::string> out; for (auto& x : v.items) out.push_back(text(x)); return out; };
    auto lock = [&](const Json& v) { return Guard{v["ferme"].truthy(), count(v["ouverture"])}; };

    if (what == "regles") {
        const Json &t = data["envoi"], &box = data["coffres"];
        BankTerms r;
        r.min_level = small(t["niveau"], 1); r.fee_bps = small(t["frais"]); r.daily_per_level = small(t["par_niveau"]);
        r.days_per_week = small(t["jours"]); r.pending_max = small(t["en_route"]);
        r.delay = count(t["delai"]); r.long_delay = count(t["long"]); r.long_above = count(t["gros"]);
        r.motives = texts(t["motifs"]);
        r.release = count(data["ouverture"]); r.received_days = small(data["recus"]); r.most = count(data["maximum"], 1);
        for (auto& s : data["garde"].items) { if (s.items.size() != 2) return false; r.custody.push_back({count(s.items[0]), small(s.items[1])}); }
        if (data["petite_guilde"].kind != Json::Null) r.small_guild = small(data["petite_guilde"]);
        r.stacks = small(box["places"], 1);
        for (auto& s : box["tailles"].items) { if (s.items.size() != 2) return false; r.growth.push_back({small(s.items[0], 1), count(s.items[1])}); }
        for (auto& p : box["moi"].items) r.open_person.push_back(count(p));
        for (auto& p : box["guilde"].items) r.open_guild.push_back(count(p));
        r.shared_max = small(box["personnes"]); r.takes_per_day = small(box["sorties"]);
        if (box["nom"].items.size() != 2) return false;
        r.name_low = small(box["nom"].items[0]); r.name_high = small(box["nom"].items[1]);
        for (auto& g : data["rangs"].items) r.ranks.push_back({text(g["id"]), text(g["nom"]), g["regle"].truthy(), g["par_jour"].kind == Json::Null ? -1 : count(g["par_jour"])});
        if (!ok || r.motives.empty() || r.custody.empty() || r.ranks.empty()) return false;
        terms(r);
    } else if (what == "etat") {
        const std::string who = text(data["moi"]);
        const long long purse_gold = count(data["or"]), account = count(data["compte"]);
        const int level = small(data["niveau"], 1);
        const Json &s = data["envoye"], &g = data["garde"], &team = data["guilde"], &used = team["depense"];
        const Outgoing sent_now{count(s["jour"]), count(s["or"]), count(s["semaine"]), count(s["total"])};
        const Guard guard_now = lock(data["verrou"]);
        const long long fortune = count(g["fortune"]), due = count(g["du"]), treasury = g["tresor"].kind == Json::Null ? 0 : count(g["tresor"]);
        auto items = [&](const Json& from) {
            std::map<std::string, long long> out;
            for (auto& [id, n] : from.fields) { if (!catalog_.items.count(id)) ok = false; out[id] = count(n); }
            return out;
        };
        std::vector<Movement> rows;
        for (auto& r : data["releve"].items) rows.push_back({count(r["heure"]), count(r["or"], -kMaxNumber), text(r["motif"])});
        std::vector<Transfer> out;
        for (auto& r : data["route"].items) out.push_back({text(r["id"]), text(r["a"]), text(r["motif"]), count(r["or"]), count(r["frais"]), count(r["depart"]), count(r["arrivee"])});
        std::vector<Proceeds> sold_now;
        for (auto& r : data["ventes"].items) sold_now.push_back({text(r["id"]), text(r["de"]), count(r["or"]), count(r["arrivee"])});
        std::vector<Arrival> in;
        for (auto& r : data["recus"].items) in.push_back({count(r["heure"]), count(r["or"]), text(r["de"])});
        GuildPurse purse_now;
        if (team.kind == Json::Object) purse_now = {text(team["nom"]), text(team["rang"]), count(team["or"]), team["batit"].truthy(), texts(team["membres"]), true, small(team["coffres"]), team["retire"].kind == Json::Null || team["retire"].truthy()};
        if (!used.items.empty()) {
            if (used.items.size() != 3) return false;
            purse_now.spent_day = count(used.items[0]);
            purse_now.spent = count(used.items[1]) + count(used.items[2]);
        }
        std::vector<Coffer> all;
        for (auto& r : data["coffres"].items) {
            Coffer c;
            c.id = text(r["id"]); c.name = text(r["nom"]); c.from = r["de"].str(); c.stacks = small(r["places"], 1);
            const std::string& of = r["qui"].str();
            if (of != "moi" && of != "guilde" && of != "autre") return false;
            c.owner = of == "moi" ? Coffer::Owner::Me : of == "guilde" ? Coffer::Owner::Guild : Coffer::Owner::Other;
            if (!parse_right(r["droit"].str(), c.right)) return false;
            c.read = r["contenu"].kind == Json::Object;
            c.content = items(r["contenu"]);
            for (auto& [id, right] : r["partage"].fields) { Right x; if (!parse_right(right.str(), x)) return false; c.shared[id] = x; }
            if (r["pris"].items.size() != 2) return false;
            c.taken_day = count(r["pris"].items[0]); c.taken = count(r["pris"].items[1]);
            if (r["verrou"].kind == Json::Object) c.lock = lock(r["verrou"]);
            for (auto& l : r["journal"].items) {
                if (!catalog_.items.count(l["objet"].str())) return false;
                c.ledger.push_back({count(l["heure"]), count(l["nombre"], -kMaxNumber), text(l["qui"]), l["objet"].str()});
            }
            all.push_back(std::move(c));
        }
        const auto carried = items(data["sac"]);
        const auto names = texts(data["connus"]);
        if (!ok) return false;
        person(who, level, data["ville"].str());
        purse(purse_gold, account);
        sent(sent_now);
        guard(guard_now);
        custody(fortune, due, treasury);
        statement(std::move(rows));
        transfers(std::move(out));
        sales(std::move(sold_now));
        arrivals(std::move(in));
        served(names);
        guild(purse_now);
        bag(carried);
        coffers(std::move(all));
    } else if (what == "montrer") {
        const std::string& to = data["onglet"].str();
        if (!data["coffre"].str().empty()) return show_coffer(data["coffre"].str());
        for (int i = 0; i < kTabs; ++i) if (to == kTabNames[i].name) { show(Tab(i)); refresh(); return true; }
        return false;
    } else return false;
    refresh();
    return true;
}

// ---------------------------------------------------------------- Listes

std::vector<std::string> Bank::sorted(const std::map<std::string, long long>& from) const {
    const std::string words = fold(search_);
    std::vector<std::string> out;
    for (auto& row : from) {
        const ItemInfo& item = catalog_.item(row.first);
        if (row.second > 0 && contains(fold(item.name + " " + catalog_.category(item.category) + " " + catalog_.rarity(item.rarity)), words)) out.push_back(row.first);
    }
    std::stable_sort(out.begin(), out.end(), [&](const std::string& a, const std::string& b) {
        const ItemInfo &x = catalog_.item(a), &y = catalog_.item(b);
        if (x.category != y.category) return catalog_.category(x.category) < catalog_.category(y.category);
        if (rank(x.rarity) != rank(y.rarity)) return rank(x.rarity) > rank(y.rarity);
        return fold(x.name) < fold(y.name);
    });
    return out;
}

void Bank::rebuild() {
    stale_ = false;
    auto keep = [&](const char* zone, std::vector<std::string>& list, std::vector<std::string> next) {   // l'objet choisi garde le choix
        const std::string was = chosen(zone);
        list = std::move(next);
        const auto it = std::find(list.begin(), list.end(), was);
        if (it != list.end()) focus_.zone(zone).at = int(it - list.begin());
    };
    const Coffer* c = coffer();
    keep("Sac", items_, sorted(bag_));
    keep("Contenu", content_, c ? sorted(c->content) : std::vector<std::string>());

    // Carnet : d'abord les personnes déjà servies, puis la guilde. Un nom absent d'ici n'est jamais dit inconnu : seul le serveur répond.
    std::vector<std::string> all = served_;
    for (auto& m : guild_.members) if (!holds(all, m)) all.push_back(m);
    contacts_.clear();
    const std::string words = fold(trim(target_));
    for (auto& name : all) if (name != me_ && contains(fold(name), holds(all, trim(target_)) ? "" : words)) contacts_.push_back(name);

    const std::string shown = coffer_ + "\n" + trim(guest_);
    std::vector<Share> before;
    if (shown == listed_) before = people_;
    listed_ = shown;
    people_.clear();
    access_.clear();
    if (c && c->right == Right::Own) {
        const std::string guest = trim(guest_);
        if (c->owner == Coffer::Owner::Guild) {
            for (auto& r : terms_.ranks) if (!r.rules) { auto it = c->shared.find(r.id); people_.push_back({r.id, r.name, it == c->shared.end() ? Right::None : it->second}); }
        } else {
            auto add = [&](const std::string& name, Right right) { if (contains(fold(name), fold(guest))) people_.push_back({"c:" + name, name, right}); };
            for (auto& [id, right] : c->shared) add(id.substr(std::min<size_t>(2, id.size())), right);
            for (auto& name : all) if (name != me_ && !c->shared.count("c:" + name)) add(name, Right::None);
            if (!guest.empty() && std::none_of(people_.begin(), people_.end(), [&](const Share& s) { return s.name == guest; })) people_.insert(people_.begin(), {"c:" + guest, guest, Right::None});
        }
        // Tant que cette liste est à l'écran, personne n'en sort ni n'y change de ligne : le geste suivant vise la même personne.
        auto place = [](const std::vector<Share>& rows, const Share& who) { return size_t(std::find_if(rows.begin(), rows.end(), [&](const Share& s) { return s.id == who.id; }) - rows.begin()); };
        for (auto& p : before) if (place(people_, p) == people_.size()) people_.push_back({p.id, p.name, Right::None});
        std::stable_sort(people_.begin(), people_.end(), [&](const Share& a, const Share& b) { return place(before, a) < place(before, b); });
    }
    for (auto& x : coffers_) if (x.owner == Coffer::Owner::Me)
        for (auto& [id, right] : x.shared) access_.push_back({id.substr(std::min<size_t>(2, id.size())), x.name, x.id, right});
}

std::string Bank::chosen(const std::string& zone) const {
    const auto& list = zone == "Sac" ? items_ : content_;
    const int at = focus_.zone(zone).at;
    return at >= 0 && at < int(list.size()) ? list[size_t(at)] : "";
}

int Bank::piles(const std::map<std::string, long long>& content) const {
    long long n = 0;
    for (auto& [id, qty] : content) { const long long pile = std::max(1, catalog_.item(id).stack); n += (qty + pile - 1) / pile; }
    return int(n);
}

int Bank::owned(bool guild) const {
    if (guild) return guild_.coffers;
    return int(std::count_if(coffers_.begin(), coffers_.end(), [](const Coffer& c) { return c.owner == Coffer::Owner::Me; }));
}
bool Bank::known(const std::string& name) const { return holds(served_, name); }

const BankTerms::Size* Bank::growth(const Coffer& c) const {
    for (auto& g : terms_.growth) if (g.stacks > c.stacks) return &g;
    return nullptr;
}

std::string Bank::suggestion() const {
    const int n = owned(for_guild_);
    return std::string(for_guild_ ? "Coffre de guilde" : "Mon coffre") + (n ? " " + std::to_string(n + 1) : "");
}

// ---------------------------------------------------------------- Heure et limites

long long Bank::left_today() const {
    const long long full = static_cast<long long>(terms_.daily_per_level) * level_;
    return std::max(0LL, full - (sent_.day == now_ / kDay ? sent_.gold : 0));
}
long long Bank::left_week() const {
    const long long full = static_cast<long long>(terms_.daily_per_level) * level_ * terms_.days_per_week;
    return std::max(0LL, full - (sent_.week == now_ / kWeek ? sent_.total : 0));
}
long long Bank::most() const {
    long long n = std::min(std::min(left_today(), left_week()), std::min(account_, 2 * terms_.most) * 10000 / (10000 + terms_.fee_bps) + 1);
    while (n > 0 && n + fee(n) > account_) --n;
    return n;
}

std::string Bank::day(long long at) const {
    const long long days = at / kDay - now_ / kDay, m = at % kDay / 60;
    const std::string time = number(m / 60) + "\u00A0h\u00A0" + two(int(m % 60));
    if (days == 0) return "aujourd’hui à " + time;
    if (days == 1) return "demain à " + time;
    if (days == -1) return "hier à " + time;
    return days > 0 ? "dans " + plural(days, "jour", "jours") + " à " + time : "il y a " + plural(-days, "jour", "jours");
}

long long Bank::guild_limit() const {
    if (guild_.spent >= 0) for (auto& r : terms_.ranks) if (r.id == guild_.rank) return r.per_day;
    return -1;
}
long long Bank::guild_left() const { return guild_limit() - (guild_.spent_day == now_ / kDay ? guild_.spent : 0); }

std::string Bank::sold() const {
    long long sum = 0, last = 0;
    for (auto& s : sales_) { sum += s.gold; last = std::max(last, s.due); }
    return (sales_.size() == 1 ? "Vente très chère\u00A0: " + gold(sum) + " arriveront sur ton compte " : "Ventes très chères\u00A0: " + gold(sum) + " arriveront sur ton compte, au plus tard ") + day(last) + ".";
}

long long Bank::phase() const {
    const Coffer* c = coffer();
    return now_ / kDay * 4 + (shut() ? 2 : 0) + (c && closed(c->lock, now_) ? 1 : 0);
}

void Bank::tick() {
    if (phase() != phase_) { refresh(); return; }                 // un jour nouveau ou un verrou qui s'ouvre change les boutons aussi
    draw_status();
    if (tab_ == kAccount) { draw_money(); draw_custody(); }
    else if (tab_ == kSend) { draw_recap(); draw_routes(); }
    else if (tab_ == kSafety) draw_guard();
}

// ---------------------------------------------------------------- Ce qui empêche

std::string Bank::barred(bool out) const {
    if (city_.empty()) return "Il faut être dans une ville";
    return out && shut() ? "Ton compte est verrouillé" : "";
}

std::string Bank::money_bar(int action) const {
    const bool out = action & 1;
    const std::string why = barred(out);
    if (!why.empty()) return why;
    return (out ? account_ : gold_) > 0 ? "" : out ? "Ton compte est vide" : "Ta bourse est vide";
}

std::string Bank::send_bar() const {
    const std::string why = barred(true);
    if (!why.empty()) return why;
    if (level_ < terms_.min_level) return "Les envois s’ouvrent au niveau\u00A0" + number(terms_.min_level);
    if (trim(target_).empty()) return "Choisis à qui envoyer";
    if (amount_ <= 0) return "Choisis une somme";
    const long long today = left_today(), week = left_week();
    if (amount_ > std::min(today, week)) return "Limite d’envoi atteinte\u00A0: au plus " + gold(std::min(today, week)) + (today <= week ? " aujourd’hui" : " cette semaine");
    if (int(routes_.size()) >= terms_.pending_max) return "Trop d’envois en route";
    if (amount_ + fee(amount_) > account_) return "Il manque " + gold(amount_ + fee(amount_) - account_) + " sur ton compte";
    return "";
}

std::string Bank::treasury_bar(long long price) const {
    if (!guild_.spends) return "Ton rang ne permet pas de dépenser le trésor";
    const long long limit = guild_limit(), left = guild_left();
    if (limit < 0 || price <= left) return "";
    return "Limite de retrait du jour atteinte\u00A0: " + (price > limit ? gold(limit) + " pour ton rang" : "il te reste " + gold(std::max(0LL, left)));
}

std::string Bank::open_bar() const {
    if (city_.empty()) return barred(false);
    if (for_guild_ && !guild_.any) return "Tu n’as pas de guilde";
    if (for_guild_ && !guild_.builds) return "Ton rang ne le permet pas";
    const long long price = price_of({"coffer.open", {for_guild_ ? "guild" : "me"}});
    if (price < 0) return for_guild_ ? "La guilde a déjà tous ses coffres" : "Tu as déjà tous tes coffres";
    const int size = letters(trim(name_));
    if (size < terms_.name_low || size > terms_.name_high) return "Un nom compte de " + number(terms_.name_low) + " à " + number(terms_.name_high) + " caractères";
    const std::string why = for_guild_ ? treasury_bar(price) : "";
    if (!why.empty()) return why;
    const long long has = for_guild_ ? guild_.gold : gold_;
    if (price > has) return "Il manque " + gold(price - has) + (for_guild_ ? " au trésor de la guilde" : " dans ta bourse");
    return "";
}

std::string Bank::rulers() const {
    std::string out;
    for (auto& r : terms_.ranks) if (r.rules) out += (out.empty() ? "" : ", ") + r.name;
    return out;
}

std::string Bank::rule_bar(const Coffer& c) const {
    if (city_.empty()) return barred(false);
    if (c.right == Right::Own) return "";
    return c.owner == Coffer::Owner::Guild ? "Réservé au rang\u00A0: " + rulers() : "Seul " + c.from + " règle ce coffre";
}

std::string Bank::grow_bar(const Coffer& c) const {
    const std::string why = rule_bar(c);
    if (!why.empty()) return why;
    if (shut()) return barred(true);
    const BankTerms::Size* g = growth(c);
    if (!g) return "Ce coffre a déjà sa plus grande taille";
    const long long has = c.owner == Coffer::Owner::Guild ? guild_.gold : gold_;
    return g->price > has ? "Il manque " + gold(g->price - has) + (c.owner == Coffer::Owner::Guild ? " au trésor de la guilde" : " dans ta bourse") : "";
}

std::string Bank::close_bar(const Coffer& c) const {
    const std::string why = rule_bar(c);
    return !why.empty() ? why : shut() ? barred(true) : c.content.empty() ? "" : "Vide d’abord ce coffre";
}

std::string Bank::share_bar(const Coffer& c, Right next) const {      // tout retirer reste permis sous verrou : cela protège
    const std::string why = rule_bar(c);
    return !why.empty() ? why : next != Right::None && shut() ? barred(true) : "";
}

std::string Bank::cancel_bar(const std::string& id) const {
    const auto it = std::find_if(routes_.begin(), routes_.end(), [&](const Transfer& t) { return t.id == id; });
    return it == routes_.end() || now_ >= it->due ? "Cet envoi est déjà arrivé" : "";
}

std::string Bank::plan_bar(const Request& go) const {
    if (go.verb == "bank.send") return send_bar();
    if (go.verb == "bank.cancel") return cancel_bar(go.args[0]);
    if (go.verb == "bank.deposit" || go.verb == "bank.withdraw") return money_bar(go.verb == "bank.withdraw");
    if (go.verb == "coffer.open") return open_bar();
    if (go.verb.compare(0, 7, "coffer.")) return "";
    const Coffer* c = find(go.args[0]);
    if (!c) return "Ce coffre n’est plus là";
    if (go.verb == "coffer.grow") return grow_bar(*c);
    if (go.verb == "coffer.close") return close_bar(*c);
    return go.verb == "coffer.share" ? share_bar(*c, Right::Take) : move_bar(go.verb == "coffer.take", go.args[1]);
}

long long Bank::most_moved(bool out, const std::string& id) const {
    const Coffer* c = coffer();
    if (!c || id.empty()) return 0;
    auto of = [&](const std::map<std::string, long long>& m) { auto it = m.find(id); return it == m.end() ? 0LL : it->second; };
    const long long pile = std::max(1, catalog_.item(id).stack), here = of(c->content);
    if (out) {
        const long long used = c->taken_day == now_ / kDay ? c->taken : 0;
        return c->right == Right::Own ? here : std::min(here, std::max(0LL, terms_.takes_per_day - used) * pile);
    }
    const long long free = std::max(0, c->stacks - piles(c->content)), room = here % pile ? pile - here % pile : 0;
    return std::min(of(bag_), room + free * pile);
}

std::string Bank::move_bar(bool out, const std::string& id) const {
    const std::string why = barred(out);
    if (!why.empty()) return why;
    const Coffer* c = coffer();
    if (!c || id.empty()) return "Choisis d’abord un coffre";
    if (c->right < (out ? Right::Take : Right::Put)) return out ? "Ton droit sur ce coffre\u00A0: " + std::string(kRightNames[int(c->right)]) : "Ce coffre se regarde seulement";
    if (out && closed(c->lock, now_)) return "Le compte de son propriétaire est verrouillé";
    if (!catalog_.item(id).tradable && c->owner != Coffer::Owner::Me) return out ? "Cet objet est lié à son propriétaire" : "Cet objet est lié à toi";
    if (most_moved(out, id) <= 0) return out ? "Tu as assez pris dans ce coffre aujourd’hui" : "Ce coffre est plein";
    return "";
}

bool Bank::refuse(const std::string& why) {
    if (why.empty()) return false;
    notice_ = why;
    cue("Refuser");
    return true;
}

// ---------------------------------------------------------------- Demandes

void Bank::plan(const std::string& verb, std::vector<std::string> args, Dialog dialog) {
    plan_ = {verb, std::move(args)};
    confirm(std::move(dialog));
}

void Bank::confirmed(const std::string& tag, long long value) {
    Request go = plan_;                                           // une réponse ou une autre question ne touche plus à cette demande
    if (tag == "nombre") go.args.push_back(std::to_string(value));
    std::string done;
    if (go.verb == "bank.send") done = gold(std::strtoll(go.args[1].c_str(), nullptr, 10)) + " en route vers " + go.args[0].substr(2);
    else if (go.verb == "bank.cancel") done = "Envoi repris, frais compris";
    else if (go.verb == "bank.guard") done = go.args[0] == "true" ? "Ton compte est verrouillé" : "Ouverture demandée";
    else if (go.verb == "coffer.grow" || go.verb == "coffer.open") {   // ce qui est montré est ce qui part : sinon rien n'est demandé
        const long long now = price_of(go);
        if (now != price_) { refuse(now < 0 ? "Ce coffre a changé. Regarde-le avant de confirmer." : "Le prix a changé : " + gold(now) + ". Rien n’a été demandé."); return; }
    }
    if (!refuse(plan_bar(go)) && ask_once(go.verb, go.args, done) && go.verb == "coffer.open") awaited_ = true;
}

long long Bank::price_of(const Request& go) const {
    if (go.verb == "coffer.open") {
        const bool guild = go.args[0] == "guild";
        const size_t n = size_t(owned(guild));
        return n < prices(guild).size() ? prices(guild)[n] : -1;
    }
    const Coffer* c = find(go.args[0]);
    const BankTerms::Size* g = c ? growth(*c) : nullptr;
    return g ? g->price : -1;
}

std::string Bank::dialog_note(const std::string& tag, long long value) {
    if (plan_.verb == "coffer.open" && plan_.args[0] == "guild" && guild_limit() >= 0) {
        const long long after = guild_left() - price_;
        return after > 0 ? "Aujourd’hui, tu pourras encore retirer ou bâtir pour " + gold(after) + " avec le trésor." : "Ta limite du jour sera épuisée\u00A0: ni retrait ni construction avant demain.";
    }
    if (tag != "nombre") return "";
    if (plan_.verb == "bank.deposit" || plan_.verb == "bank.withdraw") {
        const long long by = plan_.verb == "bank.deposit" ? value : -value;
        return "Bourse\u00A0: " + gold(gold_ - by) + " · Compte\u00A0: " + gold(account_ + by);
    }
    const Coffer* c = coffer();
    if (!c || plan_.args.size() < 2) return "";
    std::map<std::string, long long> after = c->content;
    if (plan_.verb == "coffer.put") {
        after[plan_.args[1]] += value;
        return "Le coffre aura " + plural(piles(after), "place prise", "places prises") + " sur " + number(c->stacks) + ".";
    }
    if (c->right == Right::Own) return "";
    const long long used = c->taken_day == now_ / kDay ? c->taken : 0;
    return plural(piles({{plan_.args[1], value}}), "pile", "piles") + " sur les " + number(terms_.takes_per_day - used) + " encore permises aujourd’hui.";
}

void Bank::money(int action) {                                    // 0 et 2 déposent, 1 et 3 retirent ; 0 et 1 prennent tout
    if (refuse(money_bar(action))) return;
    const bool out = action & 1;
    const long long all = std::min(out ? account_ : gold_, terms_.most);
    const std::string verb = out ? "bank.withdraw" : "bank.deposit";
    const std::string trap = !out && shut() ? "Ton compte est verrouillé\u00A0: cet or n’en sortira pas avant l’ouverture du verrou." : "";
    Dialog d;
    d.text = trap; d.yes = out ? "Retirer" : "Déposer";
    if (action >= 2 && all > 1) {
        d.tag = "nombre"; d.title = out ? "Retirer du compte" : "Déposer sur le compte"; d.low = 1; d.high = d.value = all;
        if (d.text.empty()) d.text = "C’est gratuit, dans toutes les villes.";
        plan(verb, {}, d);
    } else if (!trap.empty()) {
        d.title = "Déposer " + gold(all) + "\u00A0?";
        plan(verb, {std::to_string(all)}, d);
    } else { ask(verb, {std::to_string(all)}); cue("Pieces"); }
}

void Bank::send_form() {
    if (refuse(send_bar())) return;
    const std::string to = trim(target_);
    const long long cost = fee(amount_);
    Dialog d;
    d.title = "Envoyer " + gold(amount_) + "\u00A0?"; d.yes = "Envoyer";
    d.text = "À " + quoted(to) + ". Avec " + gold(cost) + " de frais, ton compte perd " + gold(amount_ + cost) + ". Arrivée " + day(now_ + delay(to, amount_)) + "\u00A0: d’ici là, tu peux tout reprendre.";
    if (!known(to)) d.text += " C’est ton premier envoi à ce nom, relis-le bien.";
    plan("bank.send", {"c:" + to, std::to_string(amount_), std::to_string(cost), terms_.motives[size_t(motive_)]}, d);
}

void Bank::take_back(int index) {
    const Transfer& t = routes_[size_t(index)];
    if (refuse(cancel_bar(t.id))) return;
    Dialog d;
    d.title = "Reprendre cet envoi\u00A0?"; d.yes = "Reprendre"; d.no = "Laisser partir";
    d.text = t.to + " ne recevra pas les " + gold(t.gold) + ". Ton compte récupère " + gold(t.gold + t.fee) + ", frais compris. Ta limite d’envoi, elle, reste entamée.";
    plan("bank.cancel", {t.id}, d);
}

bool Bank::transfer(bool out, const std::string& id, bool all) {
    if (id.empty()) return false;
    if (refuse(move_bar(out, id))) return true;
    const long long high = most_moved(out, id), has = out ? coffer()->content.at(id) : bag_.at(id);
    const std::string verb = out ? "coffer.take" : "coffer.put";
    if (all || high == 1) { ask(verb, {coffer_, id, std::to_string(high)}); cue("Valider"); return true; }
    Dialog d;
    d.tag = "nombre"; d.title = catalog_.item(id).name; d.yes = out ? "Prendre" : "Déposer"; d.low = 1; d.high = d.value = high;
    d.text = std::string(out ? "Combien en prendre\u00A0?" : "Combien en déposer\u00A0?");
    if (high < has) d.text += out ? " Aujourd’hui, tu peux en sortir " + number(high) + "." : " Il reste de la place pour " + number(high) + ".";
    plan(verb, {coffer_, id}, d);
    return true;
}

void Bank::open_form() {
    opening_ = true;
    for_guild_ = false;
    name_ = suggestion();
    settle();
    focus_.go("Nom");
    cue("Page");
}

void Bank::open_coffer() {
    if (refuse(open_bar())) return;
    const std::string whose = for_guild_ ? "guild" : "me";
    const long long price = price_ = price_of({"coffer.open", {whose}});
    plan_ = {"coffer.open", {whose, trim(name_), std::to_string(price)}};
    if (price <= 0) { confirmed("", 0); cue("Valider"); return; }
    Dialog d;
    d.title = "Ouvrir un coffre\u00A0?"; d.yes = "Ouvrir";
    d.text = quoted(trim(name_)) + " coûte " + gold(price) + (for_guild_ ? ", pris au trésor de la guilde." : ", pris dans ta bourse.") + " Il aura " + number(terms_.stacks) + " places.";
    confirm(d);
}

void Bank::grow() {
    const Coffer* c = coffer();
    if (!c || refuse(grow_bar(*c))) return;
    const BankTerms::Size* g = growth(*c);
    price_ = g->price;
    Dialog d;
    d.title = "Agrandir ce coffre\u00A0?"; d.yes = "Agrandir";
    d.text = quoted(c->name) + " passe de " + number(c->stacks) + " à " + number(g->stacks) + " places pour " + gold(g->price) + (c->owner == Coffer::Owner::Guild ? ", pris au trésor de la guilde." : ", pris dans ta bourse.");
    plan("coffer.grow", {c->id, std::to_string(price_)}, d);
}

void Bank::close_coffer() {
    const Coffer* c = coffer();
    if (!c || refuse(close_bar(*c))) return;
    Dialog d;
    d.title = "Fermer ce coffre\u00A0?"; d.yes = "Fermer le coffre"; d.no = "Le garder"; d.danger = true;
    d.text = quoted(c->name) + " disparaît pour de bon. L’or dépensé pour l’ouvrir et l’agrandir n’est pas rendu.";
    plan("coffer.close", {c->id}, d);
}

void Bank::share(int index) {
    const Coffer* c = coffer();
    if (!c) return;
    const Share& p = people_[size_t(index / 3)];
    const Right want = Right(index % 3 + 1), next = p.right >= want ? Right(int(want) - 1) : want;   // décocher retire ce droit et les suivants
    if (refuse(share_bar(*c, next))) return;
    if (c->owner == Coffer::Owner::Me && p.right == Right::None && int(c->shared.size()) >= terms_.shared_max) {
        refuse("Ce coffre a déjà ses " + number(terms_.shared_max) + " invités\u00A0: retires-en un d’abord");
        return;
    }
    if (next != Right::Take) { ask("coffer.share", {c->id, p.id, kRightIds[int(next)]}); cue("Valider"); return; }
    Dialog d;
    d.title = "Laisser prendre\u00A0?"; d.yes = "Autoriser";
    d.text = (c->owner == Coffer::Owner::Guild ? "Le rang " + quoted(p.name) : p.name) + " pourra sortir des objets de " + quoted(c->name) + ", " + number(terms_.takes_per_day) + " piles par jour et par personne au plus.";
    plan("coffer.share", {c->id, p.id, kRightIds[int(next)]}, d);
}

void Bank::toggle_guard() {
    Dialog d;
    if (guard_.shut) {
        d.title = "Demander l’ouverture\u00A0?"; d.yes = "Demander";
        d.text = "Le verrou s’ouvrira " + day(now_ + terms_.release) + ". D’ici là rien ne sort, et tu peux le refermer d’un geste.";
    } else {
        d.title = "Verrouiller ton compte\u00A0?"; d.yes = "Verrouiller";
        d.text = "Envois, retraits, sorties d’objets et partages s’arrêtent tout de suite. Pour rouvrir, il faudra le demander puis attendre " + spell(terms_.release) + ".";
    }
    plan("bank.guard", {guard_.shut ? "false" : "true"}, d);
}

void Bank::answered(const Demand& sent, bool ok, const std::string& reason) {
    if (sent.verb == "coffer.open" && !ok) awaited_ = false;
    // Le formulaire parti est vidé, pour qu'un second appui ne renvoie pas la même somme ; un autre, commencé depuis, reste.
    if (ok && sent.verb == "bank.send" && sent.args.size() > 1 && sent.args[1] == std::to_string(amount_) && sent.args[0] == "c:" + trim(target_)) { amount_ = 0; sum_.clear(); }
    std::string why = reason;
    if (reason == "Le prix a changé" && !sent.args.empty()) {
        const long long now = price_of({sent.verb, sent.args});
        why += (now >= 0 && std::to_string(now) != sent.args.back() ? "\u00A0: " + gold(now) : "") + ". Rien n’a été payé.";
    }
    Board::answered(sent, ok, why);
}

void Bank::rest() { Board::rest(); plan_ = Request(); sum_.clear(); held_ = Held(); }

// ---------------------------------------------------------------- Gestes

void Bank::show(Tab tab) {
    static const char* const first[kTabs] = {"Caisse", "Qui", "Coffre", "Verrou"};
    tab_ = tab;
    opening_ = false;
    listed_.clear();
    sum_.clear();
    stale_ = true;
    settle();
    if (!focus_.go(first[tab]) && tab == kStore) focus_.go("Ouvrir");
    cue("Page");
}

bool Bank::show_coffer(const std::string& id, Pane to) {
    if (std::none_of(coffers_.begin(), coffers_.end(), [&](const Coffer& c) { return c.id == id; })) return false;
    show(kStore);
    coffer_ = id;
    stale_ = true;
    pane(to);
    refresh();
    return true;
}

void Bank::pane(Pane to) {
    static const char* const first[kPanes] = {"Sac", "Trace", "Droit"};
    pane_ = coffers_.empty() ? kBag : to;
    if (pane_ != kBag) search_.clear();                           // le champ n'est plus visible : rien ne reste filtré en secret
    guest_.clear();
    listed_.clear();                                              // à l'ouverture, ceux qui ont un droit viennent en tête
    stale_ = true;
    settle();
    if (!focus_.go(first[pane_])) focus_.go("Volet", pane_);
    cue("Page");
}

bool Bank::press(const std::string& zone, int index) {
    if (zone == "Onglet") show(Tab(index));
    else if (zone == "Caisse") money(index);
    else if (zone == "Qui") edit("Destinataire");
    else if (zone == "Carnet") { target_ = contacts_[size_t(index)]; stale_ = true; settle(); focus_.go("Montant"); cue("Suivre"); }
    else if (zone == "Montant") edit("Somme");
    else if (zone == "Motif") { motive_ = index; cue("Plier"); }
    else if (zone == "Envoi") send_form();
    else if (zone == "Route" && index >= int(routes_.size())) { notice_ = "Vente très chère\u00A0: l’or attend un jour, comme un gros envoi."; cue("Suivre"); }
    else if (zone == "Route") take_back(index);
    else if (zone == "Recu") { target_ = arrivals_[size_t(index)].from; stale_ = true; settle(); focus_.go("Montant"); cue("Suivre"); }
    else if (zone == "Coffre") {
        settle();
        return entered_ && focus_.go("Contenu");                  // Entrée passe au contenu ; à la souris, choisir suffit
    } else if (zone == "Ouvrir") open_form();
    else if (zone == "Regler") index ? close_coffer() : grow();
    else if (zone == "Pour") {
        const bool own_words = name_ != suggestion();
        for_guild_ = index == 1;
        if (!own_words) name_ = suggestion();
        cue("Plier");
    } else if (zone == "Nom") edit("NomCoffre");
    else if (zone == "Creer") open_coffer();
    else if (zone == "Volet") { pane(Pane(index)); focus_.go("Volet", index); }
    else if (zone == "Contenu" || zone == "Sac") {
        if (!again()) return false;                               // un premier clic choisit, le second agit
        return transfer(zone == "Contenu", chosen(zone), false);
    } else if (zone == "Prendre") return transfer(true, chosen("Contenu"), false);
    else if (zone == "Deposer") return transfer(false, chosen("Sac"), false);
    else if (zone == "Droit") share(index);
    else if (zone == "Invite") edit("Invite");
    else if (zone == "Verrou") toggle_guard();
    else if (zone == "Secours") { show(kSend); focus_.go("Route", 0); }
    else if (zone == "Acces") return show_coffer(access_[size_t(index)].id, kShare);
    else return false;
    return true;
}

bool Bank::second(const std::string& zone, int) {                 // tout d'un coup, sans demander combien
    return (zone == "Contenu" || zone == "Sac") && transfer(zone == "Contenu", chosen(zone), true);
}

bool Bank::key(Act action) {
    entered_ = action == Act::Accept;
    if (action == Act::NextTab || action == Act::PrevTab) { show(Tab((tab_ + (action == Act::NextTab ? 1 : kTabs - 1)) % kTabs)); return true; }
    if (action == Act::Alt2 && tab_ == kSend) { edit("Destinataire"); return true; }
    if (action == Act::Alt2 && tab_ == kStore) {
        const bool guests = pane_ == kShare && focus_.zone("Invite").count;
        if (guests || pane_ == kBag) edit(guests ? "Invite" : "Chercher");
        return guests || pane_ == kBag;
    }
    if (action == Act::Alt3 && tab_ == kStore && !coffers_.empty()) { pane(Pane((pane_ + 1) % kPanes)); return true; }
    if (!focus_.on("Montant")) return false;
    const long long top = most(), step = stride(top) * (action == Act::PageUp || action == Act::PageDown ? 5 : 1);
    switch (action) {
        case Act::Right: case Act::PageUp: amount_ = std::min(top, (amount_ / step + 1) * step); break;
        case Act::Left: case Act::PageDown: amount_ = std::max(0LL, (std::min(amount_, top + step) - 1) / step * step); break;
        case Act::Home: amount_ = 0; break;
        case Act::End: amount_ = top; break;
        default: return false;
    }
    sum_.clear();
    cue("Survol");
    return true;
}

bool Bank::back() {
    if (tab_ == kStore && opening_) { opening_ = false; settle(); focus_.go("Ouvrir"); return true; }
    if (tab_ == kStore && !(pane_ == kShare ? guest_ : search_).empty()) { guest_.clear(); search_.clear(); stale_ = true; return true; }
    close();
    return true;
}

void Bank::moved(const std::string& zone, int index) {
    entered_ = false;
    sum_.clear();
    if (zone != "Coffre" || index < 0 || index >= int(coffers_.size()) || (coffers_[size_t(index)].id == coffer_ && !opening_)) return;
    coffer_ = coffers_[size_t(index)].id;
    opening_ = false;
    guest_.clear();
    stale_ = true;
}

void Bank::wrote(const std::string& field, const std::string& text) {
    notice_.clear();
    sum_.clear();
    if (tab_ == kSend && field == "Destinataire") { target_ = cut(text, 78); stale_ = true; settle(); focus_.go("Qui"); }
    else if (tab_ == kSend && field == "Somme") {
        long long n = 0;
        for (char c : text) if (c >= '0' && c <= '9' && n <= terms_.most) n = n * 10 + (c - '0');
        amount_ = std::min(n, terms_.most);
        if (n <= terms_.most && fold(text).find_first_not_of("0123456789 ") == std::string::npos) sum_ = text;   // sinon le champ montre ce qui est retenu
        focus_.go("Montant");
    } else if (tab_ == kStore && field == "NomCoffre" && opening_) { name_ = cut(text, 78); focus_.go("Nom"); }
    else if (tab_ == kStore && field == "Invite" && pane_ == kShare) { guest_ = cut(text, 78); stale_ = true; settle(); focus_.go("Invite"); }
    else if (tab_ == kStore && field == "Chercher" && pane_ == kBag) { search_ = text; stale_ = true; settle(); focus_.go("Sac", 0); }
}

bool Bank::slide(const std::string& widget, double part) {
    if (widget != "Regle" || tab_ != kSend || dialog().open) return false;
    const long long top = most(), unit = std::max(1LL, stride(top) / 5), wanted = std::llround(part * double(top));
    sum_.clear();
    amount_ = part > 0.99 ? top : std::min(top, (wanted + unit / 2) / unit * unit);
    focus_.go("Montant");
    refresh();
    return true;
}

std::string Bank::under(const std::string& cell) const {
    std::string zone; int slot = 0;
    if (!coffer() || !Focus::parse(cell, zone, slot) || (zone != "Sac" && zone != "Contenu") || !focus_.zone(zone).holds(slot)) return "";
    return (zone == "Sac" ? items_ : content_)[size_t(focus_.zone(zone).index(slot))];
}

std::string Bank::grab(const std::string& widget) {
    held_ = {widget, dialog().open ? "" : under(widget), coffer_};
    return held_.item.empty() ? "" : icon(held_.item);
}

bool Bank::drop(const std::string& from, const std::string& to) {
    const Held held = held_.cell == from ? held_ : Held{from, under(from), coffer_};   // la liste a pu bouger sous la main
    std::string a, b; int i = 0, j = 0;
    if (dialog().open || held.item.empty() || !Focus::parse(from, a, i)) return false;
    const bool pooled = Focus::parse(to, b, j), out = a == "Contenu";
    if (!pooled) b = to;
    if (!out && b == "Coffre" && pooled && focus_.zone(b).holds(j)) moved(b, focus_.zone(b).index(j));   // droit vers un autre coffre de la liste
    else if (b != (out ? "Sac" : "Contenu")) return false;
    settle();
    notice_.clear();
    const Coffer* c = coffer();
    bool used = true;
    if (!c || (out && c->id != held.coffer) || !(out ? c->content : bag_).count(held.item)) refuse("Cet objet n’est plus là");
    else {
        const auto& list = out ? content_ : items_;
        const auto it = std::find(list.begin(), list.end(), held.item);
        if (it != list.end()) focus_.go(a, int(it - list.begin()));
        used = transfer(out, held.item, false);
    }
    refresh();
    return used;
}

// ---------------------------------------------------------------- Dessin

void Bank::settle() {
    if (stale_) rebuild();
    phase_ = phase();
    const Coffer* c = coffer();
    const bool box = tab_ == kStore, form = box && opening_, inside = box && !opening_ && c;
    auto size = [&](const char* id, bool on, size_t n) { focus_.resize(id, on ? int(n) : 0); };
    size("Onglet", true, kTabs);
    size("Caisse", tab_ == kAccount, 4);
    size("Releve", tab_ == kAccount, statement_.size());
    for (const char* id : {"Qui", "Montant", "Envoi"}) size(id, tab_ == kSend, 1);
    size("Carnet", tab_ == kSend, contacts_.size());
    size("Motif", tab_ == kSend, terms_.motives.size());
    size("Route", tab_ == kSend, routes_.size() + sales_.size());
    size("Recu", tab_ == kSend, arrivals_.size());
    size("Coffre", box, coffers_.size());
    size("Ouvrir", box, 1);
    size("Regler", inside, 2);
    size("Contenu", inside, content_.size());
    size("Prendre", inside, content_.empty() ? 0 : 1);
    size("Pour", form, 2);
    size("Nom", form, 1);
    size("Creer", form, 1);
    size("Volet", box, kPanes);
    size("Sac", box && pane_ == kBag, items_.size());
    size("Deposer", box && pane_ == kBag, items_.empty() ? 0 : 1);
    size("Trace", box && pane_ == kLedger, c ? c->ledger.size() : 0);
    size("Droit", box && pane_ == kShare, people_.size() * 3);
    size("Invite", box && pane_ == kShare && c && c->right == Right::Own && c->owner == Coffer::Owner::Me, 1);
    size("Verrou", tab_ == kSafety, 1);
    size("Secours", tab_ == kSafety, routes_.empty() ? 0 : 1);
    size("Acces", tab_ == kSafety, access_.size());
    for (size_t i = 0; i < coffers_.size(); ++i) if (coffers_[i].id == coffer_ && box) focus_.zone("Coffre").at = int(i);
}

// Pleine là où Entrée agit, pâle si elle est choisie mais que l'on est ailleurs. Au doigt, rien n'est ailleurs.
void Bank::row(const std::string& zone, int slot, bool chosen) {
    const bool touch = device_ == Device::Touch, here = touch ? chosen : focus_.on(zone, focus_.zone(zone).index(slot));
    view_.style(Focus::name(zone, slot) + "_Fond", here ? "Choisi" : chosen ? "ChoisiLoin" : lit(zone, slot) ? "Survol" : "Vide");
}

std::string Bank::word(const std::string& motive) const {
    for (auto& w : kMotiveNames) if (motive == w.id) return w.text;
    return motive;
}

void Bank::draw_status() {
    view_.text("Etat_Ville", city_.empty() ? "Hors d’une ville" : city_);
    view_.text("Etat_Verrou", guard_.shut ? "Compte verrouillé" : !shut() ? "Compte ouvert" : guard_.opens - now_ >= 60 ? "S’ouvre dans " + duration(guard_.opens - now_) : "S’ouvre à l’instant");
}

void Bank::draw_account() {
    draw_money();
    draw_custody();
    static const char* const actions[] = {"Tout déposer", "Tout retirer", "Déposer…", "Retirer…"};
    for (int i = 0; i < 4; ++i) draw_button(view_, Focus::name("Caisse", i), actions[i], money_bar(i).empty(), lit("Caisse", i));

    const Zone& z = focus_.zone("Releve");
    for (int i = 0; i < kStatement; ++i) {
        const std::string w = Focus::name("Releve", i);
        view_.shown(w, z.holds(i));
        if (!z.holds(i)) continue;
        const Movement& m = statement_[size_t(z.index(i))];
        std::string name = m.why, image = "UI/ICO_Pieces";
        for (auto& r : kReasons) if (m.why == r.id) { name = r.text; image = r.icon; }
        row("Releve", i);
        view_.image(w + "_Icone", image);
        view_.text(w + "_Nom", name);
        view_.text(w + "_Quand", day(m.at));
        view_.text(w + "_Or", signed_gold(m.gold));
        view_.style(w + "_Or", m.gold > 0 ? "Plus" : "Moins");
    }
    draw_rail(view_, z, "RailReleve", kRailStatement);
    view_.shown("Releve_Vide", statement_.empty());
}

void Bank::draw_money() {
    view_.text("Argent_Bourse", number(gold_));
    view_.text("Argent_Compte", number(account_));
    view_.text("Argent_Note", city_.empty() ? "Il faut être dans une ville pour déposer ou retirer."
                              : guard_.shut ? "Ton compte est verrouillé\u00A0: tu peux déposer, pas retirer. L’ouverture se demande dans Sécurité."
                              : shut()      ? "Le verrou s’ouvre dans " + duration(guard_.opens - now_) + ". D’ici là, tu peux déposer, pas retirer."
                              : !sales_.empty() ? sold()
                                            : "Dépôts et retraits sont gratuits, dans toutes les villes.");
}

void Bank::draw_custody() {
    if (terms_.custody.empty()) return;
    const auto& steps = terms_.custody;
    size_t band = 0;
    while (band < steps.size() && fortune_ > steps[band].above) ++band;
    view_.text("Garde_Du", due_ > 0 ? gold(due_) : "Rien à payer");
    view_.text("Garde_Quand", due_ > 0 ? "Pris à ta première connexion de la semaine prochaine, dans " + duration(kWeek - now_ % kWeek) + "."
                                       : "Garder son or ne coûte rien jusqu’à " + gold(steps[0].above) + ".");
    const long long low = band ? steps[band - 1].above : 0, high = band < steps.size() ? steps[band].above : 0;
    view_.value("Garde_Barre", high ? double(fortune_ - low) / double(high - low) : 1);
    view_.text("Garde_Quoi", treasury_ ? "Ton or et celui de la guilde" : sales_.empty() ? "Ton or, envois compris" : "Ton or, même en route");
    view_.text("Garde_Total", gold(fortune_));
    view_.text("Garde_Suite", high ? "Encore " + gold(high - fortune_) + " avant le palier suivant." : "Tu es au dernier palier.");
    view_.text("Garde_Regle", !treasury_ ? "Chaque taux ne touche que l’or au-dessus de son seuil. Une semaine au plus est comptée\u00A0: t’absenter ne coûte rien."
                              : (terms_.small_guild ? "Ta guilde réunit moins de " + number(terms_.small_guild) + " personnes" : std::string("Ta guilde est presque vide")) + "\u00A0: les " + gold(treasury_) + " de son trésor comptent avec les tiens.");
    for (size_t i = 0; i < size_t(kSteps); ++i) {
        const std::string w = Focus::name("Palier", int(i));
        const bool on = i <= steps.size();
        view_.shown(w, on);
        if (!on) continue;
        view_.shown(w + "_Marque", i == band);
        view_.text(w + "_Nom", i == 0 ? "Jusqu’à " + gold(steps[0].above) : i == steps.size() ? "Au-dessus de " + gold(steps[i - 1].above) : "De " + number(steps[i - 1].above) + " à " + gold(steps[i].above));
        const int bps = i ? steps[i - 1].bps : 0;
        view_.text(w + "_Taux", !bps ? "rien" : number(bps / 100) + (bps % 100 ? "," + two(bps % 100) : "") + "\u00A0%");
        view_.style(w + "_Nom", i == band ? "Ici" : "Autre");
    }
}

void Bank::draw_send() {
    view_.typed("Destinataire", target_);
    view_.style("Qui_00_Fond", lit("Qui", 0) ? "Vif" : "Normal");
    const Zone& book = focus_.zone("Carnet");
    for (int i = 0; i < kContacts; ++i) {
        const std::string w = Focus::name("Carnet", i);
        view_.shown(w, book.holds(i));
        if (!book.holds(i)) continue;
        const std::string& name = contacts_[size_t(book.index(i))];
        row("Carnet", i, name == trim(target_));
        view_.image(w + "_Icone", known(name) ? "UI/ICO_Coche" : "UI/ICO_Banniere");
        view_.text(w + "_Nom", name);
        view_.text(w + "_Note", known(name) ? "déjà servi" : "guilde");
    }
    draw_rail(view_, book, "RailCarnet", 120);
    view_.shown("Carnet_Vide", contacts_.empty());
    view_.text("Carnet_Vide", served_.empty() && guild_.members.empty() ? "Écris le nom exact du personnage. Les personnes déjà servies apparaîtront ici."
                                                                        : "Personne de ton carnet ne porte ce nom. Écris-le en entier\u00A0: le comptoir vérifiera.");

    view_.typed("Somme", !sum_.empty() ? sum_ : amount_ ? number(amount_) : "");
    view_.style("Montant_00_Fond", lit("Montant", 0) ? "Vif" : "Normal");
    const long long top = most();
    const double part = top ? std::min(1.0, double(amount_) / double(top)) : 0;
    view_.value("Regle_Barre", part);
    view_.place("Regle_Bouton", std::floor(part * 206), 1);
    const Zone& why = focus_.zone("Motif");
    for (int i = 0; i < kMotives; ++i) {
        const std::string w = Focus::name("Motif", i);
        view_.shown(w, why.holds(i));
        if (!why.holds(i)) continue;
        view_.text(w + "_Nom", word(terms_.motives[size_t(why.index(i))]));
        view_.style(w + "_Fond", lit("Motif", i) ? "Vif" : why.index(i) == motive_ ? "Choisi" : "Normal");
        view_.image(w + "_Case", why.index(i) == motive_ ? "UI/CaseCochee" : "UI/Case");
    }
    draw_recap();
    draw_routes();
}

void Bank::draw_recap() {
    const std::string to = trim(target_), bar = send_bar();
    const long long cost = amount_ ? fee(amount_) : 0;
    const bool set = amount_ > 0;
    const std::string none = "—";
    const Fact facts[] = {
        {"À", to.empty() ? none : to, 0},
        {"Somme envoyée", set ? gold(amount_) : none, 0},
        {"Frais, " + number(terms_.fee_bps / 100) + (terms_.fee_bps % 100 ? "," + two(terms_.fee_bps % 100) : "") + "\u00A0%", set ? gold(cost) : none, 0},
        {"Total débité", set ? gold(amount_ + cost) : none, 0},
        {"Compte après", set ? amount_ + cost <= account_ ? gold(account_ - amount_ - cost) : "or insuffisant" : gold(account_), set && amount_ + cost > account_ ? -1 : 0},
        {"Arrivée", to.empty() || !set ? none : day(now_ + delay(to, amount_)), 0},
    };
    for (int i = 0; i < 6; ++i) draw_fact(view_, Focus::name("EnvoiLigne", i), &facts[i]);
    std::string note = "Reste au plus " + gold(most()) + " à envoyer, frais déduits.";
    if (!bar.empty()) note = bar + ".";
    else if (amount_ > terms_.long_above) note = "Au-dessus de " + gold(terms_.long_above) + ", un envoi met " + spell(terms_.long_delay) + ".";
    else if (!known(to)) note = "Premier envoi à ce nom\u00A0: il met " + spell(terms_.long_delay) + ", puis " + spell(terms_.delay) + " les fois suivantes.";
    else note = "Déjà servi\u00A0: l’envoi met " + spell(terms_.delay) + ".";
    view_.text("Envoi_Note", note);
    draw_button(view_, "Envoi_00", set ? "Envoyer " + gold(amount_) : "Envoyer", bar.empty(), lit("Envoi", 0));

    const long long full = static_cast<long long>(terms_.daily_per_level) * level_, week = full * terms_.days_per_week;
    view_.text("Reste_Jour", number(left_today()) + " sur " + gold(full));
    view_.text("Reste_Semaine", number(left_week()) + " sur " + gold(week));
    view_.value("Reste_JourBarre", full ? double(left_today()) / double(full) : 0);
    view_.value("Reste_SemaineBarre", week ? double(left_week()) / double(week) : 0);
    view_.text("Reste_Note", "Nouveau jour dans " + duration(kDay - now_ % kDay) + ", semaine dans " + duration(kWeek - now_ % kWeek) + ".");
}

void Bank::draw_routes() {
    const Zone& way = focus_.zone("Route");
    const auto when = [&](long long due) { return due - now_ >= 60 ? "arrive dans " + duration(due - now_) : std::string("arrive à l’instant"); };
    view_.text("Route_Compte", plural(static_cast<long long>(routes_.size()), "envoi", "envois") + " sur " + number(terms_.pending_max));
    for (int i = 0; i < kRoutes; ++i) {
        const std::string w = Focus::name("Route", i);
        view_.shown(w, way.holds(i));
        if (!way.holds(i)) continue;
        const size_t at = size_t(way.index(i));
        const bool sale = at >= routes_.size();
        row("Route", i);
        view_.shown(w + "_Envoi", !sale);
        view_.shown(w + "_Vente", sale);
        if (sale) {
            const Proceeds& s = sales_[at - routes_.size()];
            view_.text(w + "_VenteNom", "Vente à " + s.from);
            view_.text(w + "_VenteOr", signed_gold(s.gold));
            view_.text(w + "_VenteQuand", when(s.due) + " sur ton compte");
            continue;
        }
        const Transfer& t = routes_[at];
        view_.text(w + "_Nom", t.to);
        view_.text(w + "_Or", gold(t.gold));
        view_.text(w + "_Motif", word(t.motive));
        view_.text(w + "_Reste", when(t.due));
        view_.style(w + "_Reprise", lit("Route", i) ? "Vif" : "Normal");
    }
    draw_rail(view_, way, "RailRoute", 164);
    view_.shown("Route_Vide", !way.count);

    const Zone& in = focus_.zone("Recu");
    for (int i = 0; i < kArrivals; ++i) {
        const std::string w = Focus::name("Recu", i);
        view_.shown(w, in.holds(i));
        if (!in.holds(i)) continue;
        const Arrival& a = arrivals_[size_t(in.index(i))];
        row("Recu", i);
        view_.text(w + "_Nom", a.from);
        view_.text(w + "_Quand", day(a.at));
        view_.text(w + "_Or", signed_gold(a.gold));
    }
    draw_rail(view_, in, "RailRecu", 180);
    view_.shown("Recu_Vide", arrivals_.empty());
    if (arrivals_.empty()) view_.text("Recu_Vide", "Rien reçu ces " + plural(terms_.received_days, "dernier jour", "derniers jours") + ".");
}

std::string Bank::owner_line(const Coffer& c) const {
    if (c.owner == Coffer::Owner::Me) return c.shared.empty() ? "À toi" : "À toi · partagé avec " + number(static_cast<long long>(c.shared.size()));
    return (c.owner == Coffer::Owner::Guild ? "Guilde" : "Prêté par " + c.from) + " · " + kRightNames[int(c.right)];
}

void Bank::draw_coffers() {
    const Zone& z = focus_.zone("Coffre");
    for (int i = 0; i < kCoffers; ++i) {
        const std::string w = Focus::name("Coffre", i);
        view_.shown(w, z.holds(i));
        if (!z.holds(i)) continue;
        const Coffer& c = coffers_[size_t(z.index(i))];
        row("Coffre", i, c.id == coffer_ && !opening_);
        view_.image(w + "_Icone", c.owner == Coffer::Owner::Me ? "UI/ICO_Coffre" : c.owner == Coffer::Owner::Guild ? "UI/ICO_Banniere" : "UI/ICO_Groupe");
        view_.text(w + "_Nom", c.name);
        view_.text(w + "_Ligne", owner_line(c));
        view_.text(w + "_Places", c.read ? number(piles(c.content)) + "\u202F/\u202F" + number(c.stacks) : "");
    }
    draw_rail(view_, z, "RailCoffre", 276);
    view_.shown("Coffre_Vide", coffers_.empty());
    draw_button(view_, "Ouvrir_00", "Ouvrir un coffre", true, lit("Ouvrir", 0));

    const Coffer* c = coffer();
    const bool form = opening_, inside = c && !opening_;
    for (int i = 0; i < 2; ++i) view_.shown(Focus::name("Regler", i), inside);
    if (inside) {
        const BankTerms::Size* g = growth(*c);
        draw_button(view_, "Regler_00", g ? "Agrandir, " + gold(g->price) : "Taille maximale", grow_bar(*c).empty(), lit("Regler", 0));
        draw_button(view_, "Regler_01", "Fermer le coffre", close_bar(*c).empty(), lit("Regler", 1));
        const std::string why = !rule_bar(*c).empty() ? rule_bar(*c) : shut() ? barred(true) + "\u00A0: ni agrandir, ni fermer" : grow_bar(*c);
        view_.text("Regler_Note", !why.empty() ? why + "." : !close_bar(*c).empty() ? "Un coffre se ferme une fois vide." : "");
    } else view_.text("Regler_Note", "");
    view_.shown("Tiroir", inside);
    view_.shown("Tiroir_Vide", !c && !form);
    view_.shown("Nouveau", form);
    if (form) draw_new();
    if (inside) draw_content(c);
    draw_pane(c);
}

void Bank::draw_new() {
    static const char* const whose[] = {"Pour toi", "Pour la guilde"};
    for (int i = 0; i < 2; ++i) {
        const std::string w = Focus::name("Pour", i);
        view_.text(w + "_Nom", whose[i]);
        view_.style(w + "_Fond", lit("Pour", i) ? "Vif" : for_guild_ == (i == 1) ? "Choisi" : "Normal");
        view_.image(w + "_Case", for_guild_ == (i == 1) ? "UI/CaseCochee" : "UI/Case");
    }
    view_.typed("NomCoffre", name_);
    view_.style("Nom_00_Fond", lit("Nom", 0) ? "Vif" : "Normal");
    const long long price = price_of({"coffer.open", {for_guild_ ? "guild" : "me"}}), limit = guild_limit();
    const std::string bar = open_bar();
    const Fact facts[] = {
        {for_guild_ ? "Coffres de la guilde" : "Tes coffres", number(owned(for_guild_)) + " sur " + number(static_cast<long long>(prices(for_guild_).size())), 0},
        {"Places", number(terms_.stacks), 0},
        {"Prix", price < 0 ? "—" : price ? gold(price) : "gratuit", 0},
        {for_guild_ ? "Trésor de la guilde" : "Ta bourse", gold(for_guild_ ? guild_.gold : gold_), 0},
        {"Reste de ta limite", number(std::max(0LL, guild_left())) + " sur " + gold(limit), 0},
    };
    const bool limited = for_guild_ && guild_.builds && guild_.spends && limit >= 0;
    for (int i = 0; i < 5; ++i) draw_fact(view_, Focus::name("NouveauLigne", i), i < 4 || limited ? &facts[i] : nullptr);
    view_.text("Nouveau_Note", !bar.empty() ? bar + "." : for_guild_ ? "Toute la guilde le verra. Les droits de chaque rang se règlent ensuite." : "Toi seul le verras, jusqu’à ce que tu le partages.");
    draw_button(view_, "Creer_00", price > 0 ? "Ouvrir, " + gold(price) : "Ouvrir", bar.empty(), lit("Creer", 0));
}

void Bank::draw_items(const std::string& zone, const std::vector<std::string>& items, const std::map<std::string, long long>& counts) {
    const Zone& grid = focus_.zone(zone);
    const Coffer* c = coffer();
    for (int i = 0; i < grid.slots(); ++i) {
        Tile t;
        if (grid.holds(i)) {
            t.item = items[size_t(grid.index(i))];
            t.count = counts.at(t.item);
            t.chosen = grid.at == grid.index(i);
            t.far = device_ != Device::Touch && !focus_.on(zone);
            t.lit = lit(zone, i);
            if (!catalog_.item(t.item).tradable && c && c->owner != Coffer::Owner::Me) t.mark = "UI/ICO_Cadenas";
        }
        draw_tile(view_, Focus::name(zone, i), catalog_, t);
    }
}

void Bank::draw_content(const Coffer* c) {
    const int used = piles(c->content);
    view_.text("Tiroir_Nom", c->name);
    view_.text("Tiroir_Places", !c->read ? "" : plural(used, "place prise", "places prises") + " sur " + number(c->stacks));
    view_.value("Tiroir_Barre", c->stacks ? double(used) / c->stacks : 0);
    draw_items("Contenu", content_, c->content);
    draw_rail(view_, focus_.zone("Contenu"), "RailContenu", kRailItems);
    view_.shown("Contenu_Vide", content_.empty());
    if (content_.empty()) view_.text("Contenu_Vide", !c->read ? "Il faut être dans une ville pour voir ce coffre." : !search_.empty() && !c->content.empty() ? "Rien ne porte ce nom dans ce coffre."
                                                     : c->right < Right::Put ? "Ce coffre est vide." : "Ce coffre est vide. Choisis un objet de ton sac pour l’y déposer.");
    const std::string id = chosen("Contenu");
    view_.shown("Choix_Coffre", !id.empty());
    view_.shown("Prendre_00", !id.empty());
    if (id.empty()) return;
    const std::string bar = move_bar(true, id);
    view_.text("Choix_CoffreNom", catalog_.item(id).name);
    const long long used_today = c->taken_day == now_ / kDay ? c->taken : 0;
    view_.text("Choix_CoffreLigne", !bar.empty() && bar != notice_ ? bar + "." : c->right == Right::Own || !bar.empty() ? catalog_.rarity(catalog_.item(id).rarity) + " · " + catalog_.category(catalog_.item(id).category)
                                                 : "Encore " + plural(terms_.takes_per_day - used_today, "pile", "piles") + " aujourd’hui.");
    draw_button(view_, "Prendre_00", "Prendre", bar.empty(), lit("Prendre", 0));
}

void Bank::draw_pane(const Coffer* c) {
    for (int i = 0; i < kPanes; ++i) {
        const std::string w = Focus::name("Volet", i);
        draw_tab(view_, w, kPaneNames[i].name, kPaneNames[i].icon, i == pane_, lit("Volet", i));
        view_.shown(w + "_Ici", device_ != Device::Touch && focus_.on("Volet", i));
    }
    view_.shown("VoletSac", pane_ == kBag);
    view_.shown("VoletJournal", pane_ == kLedger);
    view_.shown("VoletPartage", pane_ == kShare);
    if (pane_ == kBag) {
        view_.typed("Chercher", search_);
        draw_items("Sac", items_, bag_);
        draw_rail(view_, focus_.zone("Sac"), "RailSac", kRailItems);
        view_.shown("Sac_Vide", items_.empty());
        if (items_.empty()) view_.text("Sac_Vide", search_.empty() ? "Ton sac est vide." : "Rien ne porte ce nom dans ton sac.");
        const std::string id = chosen("Sac");
        view_.shown("Choix_Sac", !id.empty());
        view_.shown("Deposer_00", !id.empty());
        if (id.empty()) return;
        const std::string bar = opening_ ? "Choisis d’abord un coffre" : move_bar(false, id);
        view_.text("Choix_SacNom", catalog_.item(id).name);
        view_.text("Choix_SacLigne", !bar.empty() && bar != notice_ ? bar + "." : catalog_.rarity(catalog_.item(id).rarity) + " · " + catalog_.category(catalog_.item(id).category));
        draw_button(view_, "Deposer_00", "Déposer", bar.empty(), lit("Deposer", 0));
    } else if (pane_ == kLedger) {
        const Zone& z = focus_.zone("Trace");
        for (int i = 0; i < kLines; ++i) {
            const std::string w = Focus::name("Trace", i);
            view_.shown(w, z.holds(i));
            if (!z.holds(i)) continue;
            const Coffer::Line& l = c->ledger[size_t(z.index(i))];
            row("Trace", i);
            view_.image(w + "_Icone", icon(l.item));
            view_.text(w + "_Nom", catalog_.item(l.item).name);
            view_.text(w + "_Qui", l.who + (l.count > 0 ? " a déposé, " : " a pris, ") + day(l.at));
            view_.text(w + "_Nombre", (l.count > 0 ? "+" : "") + number(l.count));
            view_.style(w + "_Nombre", l.count > 0 ? "Plus" : "Moins");
        }
        draw_rail(view_, z, "RailTrace", kRailLines);
        view_.shown("Trace_Vide", !z.count);
        if (!z.count) view_.text("Trace_Vide", c && !c->read ? "Il faut être dans une ville pour lire ce journal." : "Personne n’a encore rien déposé ici.");
    } else {
        const Zone& z = focus_.zone("Droit");
        const bool rules = c && c->right == Right::Own, guild = c && c->owner == Coffer::Owner::Guild;
        view_.shown("Partage_Tetes", rules);
        for (int i = 0; i < kPeople; ++i) {
            const std::string w = Focus::name("Personne", i);
            const size_t at = size_t(z.top + i);
            const bool on = z.count && at < people_.size();
            view_.shown(w, on);
            for (int k = 0; k < 3; ++k) view_.shown(Focus::name("Droit", i * 3 + k), on);
            if (!on) continue;
            view_.text(w + "_Nom", people_[at].name);
            view_.style(w + "_Nom", people_[at].right == Right::None ? "Sans" : "Avec");
            for (int k = 0; k < 3; ++k) {
                const std::string b = Focus::name("Droit", i * 3 + k);
                row("Droit", i * 3 + k);
                view_.image(b + "_Case", int(people_[at].right) > k ? "UI/CaseCochee" : "UI/Case");
                view_.style(b + "_Case", shut() && (k || people_[at].right == Right::None) ? "Eteinte" : "Normale");
            }
        }
        draw_rail(view_, z, "RailDroit", kRailPeople);
        const bool guests = focus_.zone("Invite").count > 0;
        view_.shown("Partage_Invite", guests);
        if (guests) { view_.typed("Invite", guest_); view_.style("Invite_00_Fond", lit("Invite", 0) ? "Vif" : "Normal"); }
        view_.shown("Partage_Note", rules);
        view_.shown("Partage_Vide", !rules);
        if (rules) view_.text("Partage_Note", shut() ? barred(true) + "\u00A0: décoche «\u00A0Voir\u00A0» pour retirer l’accès." : guild ? "Le rang " + rulers() + " a tous les droits. Les autres sortent " + number(terms_.takes_per_day) + " piles par jour et par personne au plus."
                                                    : "Partagé avec " + plural(static_cast<long long>(c->shared.size()), "personne", "personnes") + " sur " + number(terms_.shared_max) + ". Un invité sort " + number(terms_.takes_per_day) + " piles par jour au plus.");
        else view_.text("Partage_Vide", !c ? "Choisis d’abord un coffre."
                                      : (guild ? "Le rang " + rulers() + " règle les droits de ce coffre." : "Ce coffre est à " + c->from + ", qui en règle le partage.") + " Ton droit\u00A0: " + kRightNames[int(c->right)] + ".");
    }
}

void Bank::draw_safety() {
    draw_guard();
    static const char* const what[] = {"Envoyer de l’or", "Retirer de l’or", "Sortir un objet d’un coffre", "Partager ou régler un coffre"};
    for (int i = 0; i < 4; ++i) {
        const std::string w = Focus::name("Effet", i);
        view_.text(w + "_Nom", what[i]);
        view_.image(w + "_Icone", shut() ? "UI/ICO_Cadenas" : "UI/ICO_Coche");
        view_.text(w + "_Etat", shut() ? "bloqué" : "permis");
        view_.style(w + "_Etat", shut() ? "Bloque" : "Libre");
    }
    view_.shown("Secours", !routes_.empty());
    if (!routes_.empty()) draw_button(view_, "Secours_00", "Voir " + plural(static_cast<long long>(routes_.size()), "envoi en route", "envois en route"), true, lit("Secours", 0));

    const Zone& z = focus_.zone("Acces");
    for (int i = 0; i < kAccess; ++i) {
        const std::string w = Focus::name("Acces", i);
        view_.shown(w, z.holds(i));
        if (!z.holds(i)) continue;
        const Access& a = access_[size_t(z.index(i))];
        row("Acces", i);
        view_.text(w + "_Nom", a.who);
        view_.text(w + "_Coffre", a.coffer);
        view_.text(w + "_Droit", kRightNames[int(a.right)]);
    }
    draw_rail(view_, z, "RailAcces", kRailLines);
    view_.shown("Acces_Vide", access_.empty());
}

void Bank::draw_guard() {
    const bool opens = !guard_.shut && shut();
    view_.style("Verrou_Image", guard_.shut ? "Ferme" : opens ? "Attend" : "Ouvert");
    view_.text("Verrou_Titre", guard_.shut ? "Compte verrouillé" : opens ? "Ouverture en cours" : "Compte ouvert");
    view_.text("Verrou_Texte", guard_.shut ? "Rien ne sort. Le verrou s’ouvre " + spell(terms_.release) + " après ta demande\u00A0: le temps de récupérer un compte volé."
                               : opens     ? "Le verrou s’ouvre " + day(guard_.opens) + ". Si cette demande ne vient pas de toi, referme-le."
                                           : "Un doute, un compte prêté, une longue absence\u00A0? Le verrou ferme tout de suite, mais met " + spell(terms_.release) + " à s’ouvrir quand tu le demandes.");
    view_.shown("Verrou_Attente", opens);
    if (opens) {
        view_.value("Verrou_Barre", terms_.release ? 1 - double(guard_.opens - now_) / double(terms_.release) : 1);
        view_.text("Verrou_Reste", "Encore " + duration(guard_.opens - now_));
    }
    draw_button(view_, "Verrou_00", guard_.shut ? "Demander l’ouverture" : opens ? "Refermer le verrou" : "Verrouiller", true, lit("Verrou", 0));
}

void Bank::draw() {
    static const char* const views[] = {"VueCompte", "VueEnvoi", "VueCoffres", "VueSecurite"};
    for (int i = 0; i < kTabs; ++i) {
        draw_tab(view_, Focus::name("Onglet", i), kTabNames[i].name, kTabNames[i].icon, i == tab_, hovered(Focus::name("Onglet", i)));
        view_.shown(views[i], i == tab_);
    }
    view_.text("Bourse_Or", number(gold_));
    draw_status();
    if (tab_ == kAccount) draw_account();
    else if (tab_ == kSend) draw_send();
    else if (tab_ == kStore) draw_coffers();
    else draw_safety();
    draw_hint();
}

void Bank::draw_hint() {
    std::vector<std::pair<Act, std::string>> help;
    auto on = [&](const char* zone, const std::string& text) { if (focus_.on(zone)) help.push_back({Act::Accept, text}); };
    static const char* const cash[] = {"Tout déposer", "Tout retirer", "Choisir la somme", "Choisir la somme"};
    on("Caisse", cash[focus_.zone("Caisse").at & 3]);
    on("Qui", "Écrire le nom"); on("Carnet", "Choisir"); on("Montant", "Écrire la somme"); on("Motif", "Choisir"); on("Envoi", "Envoyer");
    on("Route", focus_.zone("Route").at < int(routes_.size()) ? "Reprendre" : "Pourquoi ce délai"); on("Recu", "Lui envoyer"); on("Coffre", "Voir le contenu"); on("Ouvrir", "Nouveau coffre"); on("Regler", focus_.zone("Regler").at ? "Fermer le coffre" : "Agrandir");
    on("Pour", "Choisir"); on("Nom", "Écrire le nom"); on("Creer", "Ouvrir"); on("Volet", "Montrer"); on("Contenu", "Prendre"); on("Prendre", "Prendre"); on("Sac", "Déposer"); on("Deposer", "Déposer");
    on("Droit", "Changer ce droit"); on("Invite", "Écrire un nom"); on("Verrou", guard_.shut ? "Demander l’ouverture" : shut() ? "Refermer le verrou" : "Verrouiller"); on("Secours", "Voir les envois"); on("Acces", "Régler ce partage");
    if (focus_.on("Montant")) { help.push_back({Act::Left, "Moins"}); help.push_back({Act::Right, "Plus"}); }
    if (focus_.on("Sac") || focus_.on("Contenu")) help.push_back({Act::Alt1, focus_.on("Sac") ? "Tout déposer" : "Tout prendre"});
    if (tab_ == kSend && !focus_.on("Qui") && !focus_.on("Montant")) help.push_back({Act::Alt2, "Destinataire"});
    if (tab_ == kStore && pane_ == kBag) help.push_back({Act::Alt2, "Chercher"});
    if (tab_ == kStore && !coffers_.empty()) help.push_back({Act::Alt3, kPaneNames[(pane_ + 1) % kPanes].name});
    help.push_back({Act::NextTab, "Onglet suivant"});
    const bool typed = tab_ == kStore && (opening_ || !(pane_ == kShare ? guest_ : search_).empty());
    help.push_back({Act::Back, !typed ? "Fermer" : opening_ ? "Annuler" : "Effacer"});
    draw_hints(help);
}

}  // namespace aelyra::ui
