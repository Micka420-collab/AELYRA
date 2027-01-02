#include "inventory.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>

namespace aelyra::ui {

namespace {

struct Slot { const char *id, *name, *icon; };
constexpr Slot kGear[Inventory::kSlots] = {{"weapon", "Arme", "UI/ICO_Epee"}, {"chest", "Torse", "UI/ICO_Armure"}, {"offhand", "Main gauche", "UI/ICO_Blason"}, {"feet", "Bottes", "UI/ICO_Botte"}};

struct Tab { const char *name, *icon, *categories, *empty; };
constexpr Tab kPockets[Inventory::kTabs] = {
    {"Tout", "UI/ICO_SacOrne", "", "Ton sac est vide."},
    {"Tenue", "UI/ICO_Epee", " weapon armor ", "Aucune arme ni armure dans ton sac."},
    {"Vivres", "UI/ICO_Fiole", " consumable tool ", "Ni repas, ni potion, ni outil."},
    {"Matières", "UI/ICO_Minerai", " resource material relic ", "Aucune matière. La cueillette et la chasse en donnent."},
    {"Montures", "UI/ICO_Selle", " feed mount_gear mount_evolution mount_skin pen ", "Rien pour les animaux."},
    {"Maison", "UI/ICO_Fauteuil", " housing ", "Aucun meuble à poser."},
    {"Quêtes", "UI/ICO_Plume", " quest ", "Aucun objet confié pour une quête."},
};
constexpr const char* kSorts[] = {"Par usage", "Par rareté", "Par nom", "Par nombre"};

bool holds(const Tab& tab, const std::string& category) {
    return !*tab.categories || std::string(tab.categories).find(" " + category + " ") != std::string::npos;
}
int pocket(const std::string& category) {
    for (int i = 1; i < Inventory::kTabs; ++i) if (holds(kPockets[i], category)) return i;
    return Inventory::kTabs;
}
int rank(const std::string& rarity) {
    static const char* const order[] = {"common", "uncommon", "rare", "epic", "legendary", "mythic"};
    for (int i = 0; i < 6; ++i) if (rarity == order[i]) return i;
    return 0;
}
long long whole(double v) { return std::llround(v); }
std::string tenth(double v) {
    const long long n = std::llround(v * 10);
    return number(n / 10) + "," + std::to_string(std::llabs(n) % 10);
}
bool sane(double v) { return v >= 0 && v <= 1e12; }               // faux aussi pour ce qui n'est pas un nombre
std::string change(long long by) { return (by > 0 ? "+" : "") + number(by); }

}  // namespace

Inventory::Inventory(const Catalog& catalog) : Board(catalog) {
    focus_.add({"Case", kCols, kRows, "", "", "Tenue", "Action"});
    focus_.add({"Tenue", 2, 2, "", "Reparer", "", "Case"});
    focus_.add({"Reparer", 1, 1, "Tenue", "", "", "Case"});
    focus_.add({"Action", 1, 1, "", "", "Case", ""});
    focus_.add({"Onglet", kTabs, 1, "", "", "", ""});
    focus_.resize("Onglet", kTabs);
    focus_.resize("Tenue", kSlots);
    focus_.go("Case");
}

int Inventory::slot_of(const std::string& name) {
    for (int i = 0; i < kSlots; ++i) if (name == kGear[i].id) return i;
    return -1;
}

// ---------------------------------------------------------------- Données

void Inventory::hero(const std::string& name, const std::string& path, const std::string& class_id, int level) {
    name_ = name; path_ = path; class_ = class_id; level_ = level;
}

void Inventory::bag(const std::map<std::string, long long>& items) {
    std::map<std::string, long long> kept;
    for (auto& [id, n] : items) if (n > 0 && catalog_.items.count(id)) kept[id] = n;
    if (known_) for (auto& [id, n] : kept) if (!owned_.count(id)) fresh_.insert(id);
    for (auto it = fresh_.begin(); it != fresh_.end();) it = kept.count(*it) ? std::next(it) : fresh_.erase(it);
    known_ = true;
    bag_.swap(kept);
    owned_ = std::set<std::string>(worn_.begin(), worn_.end());
    for (auto& [id, n] : bag_) owned_.insert(id);
    list();
}

void Inventory::worn(const std::map<std::string, std::string>& gear) {
    for (int i = 0; i < kSlots; ++i) {
        auto it = gear.find(kGear[i].id);
        worn_[size_t(i)] = it != gear.end() && catalog_.items.count(it->second) ? it->second : "";
        owned_.insert(worn_[size_t(i)]);
    }
}

bool Inventory::feed(const std::string& what, const Json& data) {
    if (data.kind != Json::Object) return false;
    auto text = [&](const char* key) { return data[key].str(); };
    if (what == "heros") {
        if (text("nom").empty() || !(data["niveau"].num(0) >= 1 && data["niveau"].num(0) <= 1e6)) return false;
        hero(text("nom"), text("voie"), text("classe"), int(data["niveau"].num(1)));
    } else if (what == "etat") {
        std::map<std::string, long long> items;
        for (auto& [id, n] : data["sac"].fields) {
            if (!catalog_.items.count(id) || n.num(-1) < 0 || n.num() > 9e15) return false;
            items[id] = static_cast<long long>(n.num());
        }
        std::map<std::string, std::string> gear;
        for (auto& [slot, item] : data["tenue"].fields) {
            if (slot_of(slot) < 0 || !catalog_.items.count(item.str())) return false;
            gear[slot] = item.str();
        }
        std::map<std::string, Boost> boosts;
        for (auto& [id, b] : data["apports"].fields) {
            boosts[id] = {b["hp"].num(0), b["power"].num(0)};
            if (!sane(std::fabs(boosts[id].hp)) || !sane(std::fabs(boosts[id].power))) return false;
        }
        const Json &f = data["chiffres"], &w = data["usure"], &m = data["repas"];
        for (double n : {f["hp"].num(0), f["power"].num(0), f["armor"].num(0), f["speed"].num(0), data["or"].num(0), w["prix"].num(0), m["fin"].num(0)}) if (!sane(n)) return false;
        worn(gear);
        bag(items);
        gold(static_cast<long long>(data["or"].num(0)));
        figures({f["hp"].num(0), f["power"].num(0), f["armor"].num(0), f["speed"].num(0)}, boosts);
        wear({std::max(0.0, std::min(1.0, w["part"].num(0))), static_cast<long long>(w["prix"].num(0)), w["hors_usage"].truthy()});
        meal(catalog_.items.count(m["objet"].str()) ? m["objet"].str() : "", static_cast<long long>(m["fin"].num(0)));
    } else if (what == "montrer") {
        return show(text("objet"));
    } else return false;
    refresh();
    return true;
}

// ---------------------------------------------------------------- Rangement

void Inventory::list() {
    const std::string keep = chosen_in_bag(), zone = focus_.current();
    const std::string words = fold(search_);
    shown_.clear();
    for (auto& [id, n] : bag_) {
        const ItemInfo& item = catalog_.item(id);
        if (!words.empty() ? contains(fold(item.name + " " + catalog_.category(item.category) + " " + catalog_.rarity(item.rarity)), words) : holds(kPockets[tab_], item.category)) shown_.push_back(id);
    }
    std::stable_sort(shown_.begin(), shown_.end(), [&](const std::string& a, const std::string& b) {
        const ItemInfo &x = catalog_.item(a), &y = catalog_.item(b);
        if (sort_ == Sort::Use) {
            const int p = pocket(x.category), q = pocket(y.category);
            if (p != q) return p < q;
            if (x.category != y.category) return x.category < y.category;
            if (x.item_level != y.item_level) return x.item_level > y.item_level;
        }
        if (sort_ == Sort::Count && bag_.at(a) != bag_.at(b)) return bag_.at(a) > bag_.at(b);
        if (sort_ != Sort::Name && rank(x.rarity) != rank(y.rarity)) return rank(x.rarity) > rank(y.rarity);
        const std::string f = fold(x.name), g = fold(y.name);
        return f != g ? f < g : a < b;
    });
    focus_.resize("Case", int(shown_.size()));
    if (!keep.empty()) {                                        // l'objet choisi garde le choix, où qu'il soit rangé
        const auto it = std::find(shown_.begin(), shown_.end(), keep);
        if (it != shown_.end()) { focus_.go("Case", int(it - shown_.begin())); focus_.go(zone); }
    }
}

void Inventory::tab(int index) {
    tab_ = (index + kTabs) % kTabs;
    search_.clear();
    list();
    focus_.go("Case", 0);
    from_gear_ = false;
    cue("Page");
}

void Inventory::sort(Sort order) {
    sort_ = order;
    list();
    cue("Plier");
}

std::string Inventory::chosen_in_bag() const {
    const int at = focus_.zone("Case").at;
    return at >= 0 && at < int(shown_.size()) ? shown_[size_t(at)] : "";
}
std::string Inventory::chosen() const { return from_gear_ ? worn_[size_t(focus_.zone("Tenue").at)] : chosen_in_bag(); }

bool Inventory::show(const std::string& item) {
    for (int i = 0; i < kSlots; ++i) if (!item.empty() && worn_[size_t(i)] == item) { focus_.go("Tenue", i); from_gear_ = true; refresh(); return true; }
    if (!bag_.count(item)) return false;
    if (std::find(shown_.begin(), shown_.end(), item) == shown_.end()) { tab_ = 0; search_.clear(); list(); }
    focus_.go("Case", int(std::find(shown_.begin(), shown_.end(), item) - shown_.begin()));
    from_gear_ = false;
    refresh();
    return true;
}

// ---------------------------------------------------------------- Gestes

bool Inventory::other_class(const std::string& id) const {
    const std::string& owner = catalog_.item(id).class_id;
    return !owner.empty() && owner != class_;
}

Inventory::Offer Inventory::offer(const std::string& id, int slot) const {
    if (id.empty()) return {};
    const ItemInfo& item = catalog_.item(id);
    if (slot >= 0) return {"Retirer", "unequip", {kGear[slot].id}, slot == 0 ? "Une arme de classe est nécessaire" : ""};
    if (!item.slot.empty() && slot_of(item.slot) >= 0) {
        Offer o{"Équiper", "equip", {id}, worn_[size_t(slot_of(item.slot))] == id ? "Cette pièce est déjà portée" : ""};
        if (other_class(id)) {
            if (item.slot == "weapon") o.text = "Changer de classe";    // l'arme fait la classe
            else o.why = "Réservé à la classe " + catalog_.class_name(item.class_id);
        }
        if (o.why.empty() && item.min_level > level_) o.why = "Demande le niveau\u00A0" + number(item.min_level);
        return o;
    }
    if (item.category == "consumable" && item.meal) return {"Manger", "meal.eat", {id}, can("meal.eat") ? "" : kLater};
    if (item.category == "housing") return {"Aller à la demeure", "ouvrir_ecran", {"Demeure"}, ""};
    if (pocket(item.category) == 4) return {"Aller aux montures", "ouvrir_ecran", {"Montures"}, ""};
    if (const Way way = to_workshop(item); !way.args.empty()) return {way.text, "ouvrir_ecran", way.args, ""};
    return {};
}

bool Inventory::send(const Offer& o) {
    if (o.verb.empty()) return false;
    if (!o.why.empty()) { notice_ = o.why; cue("Refuser"); return true; }
    const bool replaces = o.verb == "meal.eat" && !meal_.empty() && meal_until_ > now_;
    if (replaces) {
        Dialog d;
        d.tag = "manger " + o.args[0]; d.title = "Changer de repas ?"; d.yes = "Manger";
        d.text = catalog_.item(meal_).name + " agit encore " + duration(meal_until_ - now_) + ". Un seul repas compte à la fois.";
        confirm(d);
        return true;
    }
    if (o.verb == "equip" && other_class(o.args[0])) {
        const ItemInfo& arm = catalog_.item(o.args[0]);
        Dialog d;
        d.tag = "classe " + o.args[0]; d.title = "Changer de classe ?"; d.yes = "Changer";
        d.text = "Avec " + arm.name + ", tu deviens " + catalog_.class_name(arm.class_id) + ". Tes techniques changent, et les pièces réservées à ta classe actuelle retournent au sac.";
        confirm(d);
        return true;
    }
    if (o.verb == "meal.eat") ask_once(o.verb, o.args); else ask(o.verb, o.args);
    cue("Valider");
    return true;
}

bool Inventory::press(const std::string& zone, int index) {
    if (zone == "Onglet") { tab(index); return true; }
    if (zone == "Reparer") { ask_repair(); return true; }
    if (zone == "Action") {
        const Zone& gear = focus_.zone("Tenue");
        return send(offer(chosen(), from_gear_ ? gear.at : -1));
    }
    if (!again()) return false;                                  // un premier clic choisit, le second agit
    return second(zone, index);
}

bool Inventory::second(const std::string& zone, int index) {
    if (zone == "Case") return send(offer(shown_[size_t(index)], -1));
    if (zone == "Tenue") return send(offer(worn_[size_t(index)], index));
    return false;
}

bool Inventory::key(Act action) {
    if (action == Act::NextTab) { tab(tab_ + 1); return true; }
    if (action == Act::PrevTab) { tab(tab_ - 1); return true; }
    if (action == Act::Alt1) { sort(Sort((int(sort_) + 1) % int(Sort::End))); return true; }
    if (action == Act::Alt2) { edit("Recherche"); return true; }
    if (action == Act::Alt3) { ask_repair(); return true; }
    return false;
}

bool Inventory::click(const std::string& widget) {
    if (widget != "Trier") return false;
    return key(Act::Alt1);
}

bool Inventory::back() {
    if (search_.empty()) { close(); return true; }
    search_.clear();
    list();
    return true;
}

void Inventory::moved(const std::string& zone, int index) {
    if (zone == "Case" || zone == "Tenue") from_gear_ = zone == "Tenue";
    if (zone == "Case" && index >= 0 && index < int(shown_.size())) fresh_.erase(shown_[size_t(index)]);
}

void Inventory::wrote(const std::string& field, const std::string& text) {
    if (field != "Recherche") return;
    search_ = text;
    list();
    focus_.go("Case", 0);
    from_gear_ = false;
}

void Inventory::ask_repair() {
    if (!can("gear.repair")) { notice_ = kLater; cue("Refuser"); return; }
    if (wear_.cost <= 0) { notice_ = "Rien à réparer"; cue("Refuser"); return; }
    if (gold_ <= 0) { notice_ = "Il te faut au moins une pièce d’or"; cue("Refuser"); return; }
    Dialog d;
    d.tag = "reparer"; d.title = "Réparer l’équipement ?"; d.yes = "Réparer";
    d.text = gold_ >= wear_.cost ? "La réparation coûte " + number(wear_.cost) + "\u00A0or."
                                 : "La réparation entière coûte " + number(wear_.cost) + "\u00A0or. Avec tes " + number(gold_) + "\u00A0or, elle sera faite en partie.";
    confirm(d);
}

void Inventory::confirmed(const std::string& tag, long long) {
    if (tag == "reparer") ask_once("gear.repair");
    else if (tag.compare(0, 7, "manger ") == 0) ask_once("meal.eat", {tag.substr(7)});
    else if (tag.compare(0, 7, "classe ") == 0) ask("equip", {tag.substr(7)});
}

std::string Inventory::at(const std::string& zone, int slot) const {
    if (zone == "Tenue") return slot < kSlots ? worn_[size_t(slot)] : "";
    return zone == "Case" && focus_.zone(zone).holds(slot) ? shown_[size_t(focus_.zone(zone).index(slot))] : "";
}

std::string Inventory::grab(const std::string& widget) {
    std::string zone; int slot = 0;
    held_ = {};
    if (dialog().open || !Focus::parse(widget, zone, slot)) return "";
    const std::string id = at(zone, slot);
    if (id.empty() || (zone == "Case" && offer(id, -1).verb != "equip")) return "";
    held_ = {widget, id};
    return icon(id);
}

bool Inventory::drop(const std::string& from, const std::string& to) {
    std::string a, b; int i = 0, j = 0;
    if (dialog().open || !Focus::parse(from, a, i)) return false;
    const bool pooled = Focus::parse(to, b, j);
    if (!pooled) b = to;
    if (!(a == "Case" && b == "Tenue") && !(a == "Tenue" && b == "Case")) return false;
    const std::string id = held_.first == from ? held_.second : at(a, i);   // la liste a pu défiler ou changer pendant le geste
    if (id.empty()) return false;
    auto refuse = [&](const char* why) { notice_ = why; cue("Refuser"); return true; };
    const Offer o = offer(id, a == "Tenue" ? i : -1);
    bool used = false;
    if (a == "Tenue") used = worn_[size_t(i)] == id ? send(o) : refuse("Tu ne portes plus cette pièce");
    else if (!bag_.count(id)) used = refuse("Cet objet n’est plus dans ton sac");
    else used = o.verb == "equip" && j != slot_of(catalog_.item(id).slot) ? refuse("Cette pièce ne va pas là") : send(o);
    if (used) refresh();
    return used;
}

// ---------------------------------------------------------------- Dessin

void Inventory::draw_hero() {
    view_.text("Heros_Nom", name_);
    const std::string trade = catalog_.class_name(class_);
    view_.text("Heros_Ligne", path_ + (path_.empty() || trade.empty() ? "" : "\n") + trade);
    view_.text("Heros_Niveau", "Niveau\u00A0" + number(level_));
    view_.text("Bourse_Or", number(gold_));
    for (int i = 0; i < kSlots; ++i) {
        Tile t;
        t.item = worn_[size_t(i)];
        if (t.item.empty()) { t.image = kGear[i].icon; t.dim = true; }
        t.chosen = from_gear_ && focus_.zone("Tenue").at == i;
        t.far = device_ != Device::Touch && !focus_.on("Tenue");
        t.lit = lit("Tenue", i);
        draw_tile(view_, Focus::name("Tenue", i), catalog_, t);
        view_.text(Focus::name("Place", i), kGear[i].name);
    }
}

void Inventory::draw_stats(const std::string& id, int slot) {
    long long hp = 0, power = 0;
    const ItemInfo& item = catalog_.item(id);
    const int into = slot >= 0 ? slot : id.empty() ? -1 : slot_of(item.slot);
    const bool fits = slot < 0 && into >= 0 && !other_class(id) && offer(id, -1).why.empty();
    if (fits) {
        auto of = [&](const std::string& who) { auto it = boosts_.find(who); return it == boosts_.end() ? Boost() : it->second; };
        const Boost next = of(id), old = of(worn_[size_t(into)]);
        hp = whole(figures_.hp + next.hp - old.hp) - whole(figures_.hp);
        power = whole(figures_.power + next.power - old.power) - whole(figures_.power);
    }
    auto line = [&](int i, const char* label, const std::string& value, long long by) {
        const Fact f{label, by ? value + "  " + change(by) : value, by > 0 ? 1 : by < 0 ? -1 : 0};
        draw_fact(view_, Focus::name("StatLigne", i), &f);
    };
    line(0, "Vie", number(whole(figures_.hp)), hp);
    line(1, "Puissance", number(whole(figures_.power)), power);
    line(2, "Armure", number(whole(figures_.armor)), 0);
    line(3, "Vitesse", tenth(figures_.speed) + "\u00A0m/s", 0);

    view_.shown("Usure", can("gear.repair"));                     // un serveur qui ne répare pas ne dit pas non plus l'usure
    view_.value("Usure_Barre", 1 - wear_.share);
    view_.text("Usure_Texte", wear_.worn_out ? "Hors d’usage" : wear_.cost > 0 ? "État " + number(whole(100 * (1 - wear_.share))) + "\u202F%" : "Comme neuf");
    draw_button(view_, "Reparer_00", wear_.cost > 0 ? "Réparer, " + number(wear_.cost) + "\u00A0or" : "Rien à réparer", wear_.cost > 0, lit("Reparer", 0));
}

void Inventory::draw_meal() {
    const bool on = !meal_.empty() && meal_until_ > now_;
    view_.shown("Repas", on);
    view_.shown("Repas_Vide", !on && can("meal.eat"));
    if (!on) return;
    view_.image("Repas_Icone", icon(meal_));
    view_.text("Repas_Nom", catalog_.item(meal_).name);
    view_.text("Repas_Reste", "Encore " + duration(meal_until_ - now_));
}

void Inventory::tick() {                                         // seule la durée du repas dépend de l'heure
    draw_meal();
}

void Inventory::draw_item(const std::string& id, int slot) {
    const Offer o = offer(id, slot);
    view_.shown("Fiche_Vide", id.empty());
    if (id.empty()) {
        view_.text("Fiche_Vide", slot >= 0 ? std::string("Rien dans cet emplacement : ") + fold(kGear[slot].name) + "." : "Choisis un objet pour lire sa fiche.");
        draw_detail(view_, "Fiche", catalog_, nullptr);
    } else {
        const ItemInfo& item = catalog_.item(id);
        Detail d;
        d.item = id;
        const int into = slot_of(item.slot);
        if (into >= 0) {
            d.kind = catalog_.rarity(item.rarity) + " · " + catalog_.category(item.category);
            auto it = boosts_.find(id);
            if (it != boosts_.end()) {
                const std::string& old = worn_[size_t(into)];
                auto was = boosts_.find(old);
                const Boost b = it->second, a = was == boosts_.end() ? Boost() : was->second;
                auto fact = [&](const char* label, double now, double then) {
                    if (whole(now) <= 0) return;
                    const long long by = slot >= 0 ? 0 : whole(now) - whole(then);
                    d.facts.push_back({label, number(whole(now)) + (by ? "  (" + change(by) + ")" : ""), by > 0 ? 1 : by < 0 ? -1 : 0});
                };
                fact("Vie", b.hp, a.hp);
                fact("Puissance", b.power, a.power);
            }
            if (!item.class_id.empty()) d.facts.push_back({"Classe", catalog_.class_name(item.class_id), 0});
            d.facts.push_back({"Emplacement", kGear[into].name, 0});
            if (item.item_level) d.facts.push_back({"Niveau de l’objet", number(item.item_level), 0});
            if (slot < 0 && !worn_[size_t(into)].empty() && worn_[size_t(into)] != id) d.text = (item.text.empty() ? "" : item.text + "\n") + "Remplace " + catalog_.item(worn_[size_t(into)]).name + ".";
        }
        if (slot < 0) d.facts.push_back({"Dans le sac", number(bag_.count(id) ? bag_.at(id) : 0), 0});
        if (item.price > 0) d.facts.push_back({"Valeur", number(item.price) + "\u00A0or", 0});
        if (!item.tradable) d.facts.push_back({"Échange", "impossible", 0});
        d.warning = o.why;
        draw_detail(view_, "Fiche", catalog_, &d);
    }
    const bool can = !o.verb.empty();
    view_.shown("Action_00", can);
    if (can) draw_button(view_, "Action_00", o.text, o.why.empty(), lit("Action", 0));
}

void Inventory::settle() {
    focus_.resize("Reparer", wear_.cost > 0 ? 1 : 0);
    focus_.resize("Action", offer(chosen(), from_gear_ ? focus_.zone("Tenue").at : -1).verb.empty() ? 0 : 1);
}

void Inventory::draw() {
    draw_hero();
    for (int i = 0; i < kTabs; ++i) draw_tab(view_, Focus::name("Onglet", i), kPockets[i].name, kPockets[i].icon, search_.empty() && i == tab_, hovered(Focus::name("Onglet", i)));
    view_.typed("Recherche", search_);
    view_.text("Trier_Texte", kSorts[int(sort_)]);
    view_.style("Trier_Fond", hovered("Trier") ? "Vif" : "Normal");

    const Zone& grid = focus_.zone("Case");
    for (int i = 0; i < grid.slots(); ++i) {
        Tile t;
        if (grid.holds(i)) {
            const int index = grid.index(i);
            t.item = shown_[size_t(index)];
            t.count = bag_.at(t.item);
            t.chosen = !from_gear_ && grid.at == index;
            t.far = device_ != Device::Touch && !focus_.on("Case");
            if (fresh_.count(t.item)) t.mark = "UI/ICO_Losange";
            else if (std::find(worn_.begin(), worn_.end(), t.item) != worn_.end()) t.mark = "UI/ICO_Coche";
            else if (!catalog_.item(t.item).slot.empty() && !offer(t.item, -1).why.empty()) t.mark = "UI/ICO_Cadenas";
        }
        t.lit = grid.holds(i) && lit("Case", i);
        draw_tile(view_, Focus::name("Case", i), catalog_, t);
    }
    draw_rail(view_, grid, "Rail", kRailRun);
    view_.shown("Sac_Vide", shown_.empty());
    if (shown_.empty()) view_.text("Sac_Vide", search_.empty() ? kPockets[tab_].empty : "Rien ne porte ce nom dans ton sac.");

    const int slot = from_gear_ ? focus_.zone("Tenue").at : -1;
    const std::string item = chosen();
    draw_item(item, slot);
    draw_stats(item, slot);
    draw_meal();

    const Offer o = offer(item, slot);
    std::vector<std::pair<Act, std::string>> help;
    if (focus_.on("Reparer")) help.push_back({Act::Accept, "Réparer"});
    else if (!o.verb.empty()) help.push_back({Act::Accept, o.text});
    help.push_back({Act::NextTab, "Poche suivante"});
    help.push_back({Act::Alt1, "Trier"});
    help.push_back({Act::Alt2, "Chercher"});
    if (wear_.cost > 0) help.push_back({Act::Alt3, "Réparer"});
    help.push_back({Act::Back, search_.empty() ? "Fermer" : "Effacer"});
    draw_hints(help);
}

}  // namespace aelyra::ui
