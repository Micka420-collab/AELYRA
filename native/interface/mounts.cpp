#include "mounts.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <tuple>

namespace aelyra::ui {

using namespace herd;

namespace {

struct Tab { const char *name, *icon; };
constexpr Tab kPages[Mounts::kTabs] = {{"Animal", "UI/ICO_Patte"}, {"Mue", "UI/ICO_Etoile"}, {"Couple", "UI/ICO_Oeuf"}, {"Lignée", "UI/ICO_Groupe"}, {"Lieu", "UI/ICO_Maison"}};
constexpr const char* kSorts[] = {"Par espèce", "Par niveau", "Par nom", "Par besoin"};
constexpr Tab kGestureRows[Mounts::kGestures] = {{"Soigner", "UI/ICO_Main"}, {"Nourrir", "UI/ICO_Coupe"}, {"Récolter", "UI/ICO_Butin"}, {"Déplacer", "UI/ICO_Portique"},
                                                 {"Renommer", "UI/ICO_Plume"}, {"Proposer une saillie", "UI/ICO_Balance"}, {"Relâcher", "UI/ICO_Montagne"}};
struct Piece { const char *icon, *title, *none; };
constexpr Piece kPieces[Mounts::kHarness] = {
    {"UI/ICO_Selle", "Choisir une selle", "Aucune selle dans ton sac. Un atelier peut en fabriquer."},
    {"UI/ICO_Sac", "Choisir des sacoches", "Aucune sacoche dans ton sac. Un atelier peut en fabriquer."},
    {"UI/ICO_Relique", "Choisir un talisman", "Aucun talisman dans ton sac. Un atelier peut en fabriquer."},
    {"UI/ICO_Rose", "Choisir une apparence", "Aucune apparence de monture dans ton sac. Certaines se fabriquent, d’autres se trouvent."},
};
constexpr const char* kRoles[] = {"Grand-mère maternelle", "Grand-père maternel", "Grand-mère paternelle", "Grand-père paternel"};
constexpr double kRowsRun = 492, kChoicesRun = 334, kGaugeWide = 282;   // course des curseurs et largeur d’une jauge, comme dans la fiche

std::string tenth(double v) {
    const long long n = std::llround(v * 10), whole = std::llabs(n) / 10, part = std::llabs(n) % 10;
    return (n < 0 ? "−" : "") + number(whole) + (part ? "," + std::to_string(part) : "");
}
std::string fine(double v) {                                       // deux décimales au plus : 0,12
    const long long n = std::llround(std::fabs(v) * 100);
    std::string part = std::to_string(100 + n % 100).substr(1);
    while (!part.empty() && part.back() == '0') part.pop_back();
    return (v < 0 && n ? "−" : "") + number(n / 100) + (part.empty() ? "" : "," + part);
}
std::string change(double v) { return (v > 0 ? "+" : "") + fine(v); }
std::string percent(double part) { return part > 0 && part < .0005 ? "moins de 0,1\u00A0%" : tenth(part * 100) + "\u00A0%"; }
std::string hours(double h) { return duration(static_cast<long long>(std::ceil(std::max(0.0, h) * 3600 - 1e-6))); }
std::string gold(long long n) { return number(n) + "\u00A0or"; }
std::string rank(int generation) { return number(generation) + (generation > 1 ? "e" : "re") + " génération"; }
std::string of(const std::string& name) {
    const std::string first = fold(name).substr(0, 1);
    return (!first.empty() && std::string("aeiouy").find(first) != std::string::npos ? "d’" : "de ") + name;
}
std::string lower(std::string word) { if (!word.empty() && word[0] >= 'A' && word[0] <= 'Z') word[0] = char(word[0] + 32); else if (word.compare(0, 2, "É") == 0) word.replace(0, 2, "é"); return word; }
std::string up(std::string word) { if (!word.empty() && word[0] >= 'a' && word[0] <= 'z') word[0] = char(word[0] - 32); return word; }
size_t letters(const std::string& s) { size_t n = 0; for (char c : s) n += (static_cast<unsigned char>(c) & 0xC0) != 0x80; return n; }
std::string he(const Beast& a) { return a.female ? "elle" : "il"; }
std::string trim(const std::string& s) {
    size_t a = 0, b = s.size();
    while (a < b && s[a] == ' ') ++a;
    while (b > a && s[b - 1] == ' ') --b;
    return s.substr(a, b - a);
}
bool sum_ok(double v) { return std::isfinite(v) && v >= 0 && v < 9e15; }

}  // namespace

Mounts::Mounts(const Catalog& catalog) : Board(catalog), book_(catalog) {
    // Chaque page a ses groupes, et ceux des autres pages sont vides. `key` relie la liste à la page.
    focus_.add({"Ligne", 1, kRows, "", "", "", ""});
    focus_.add({"Harnais", kHarness, 1, "", "", "Ligne", "Geste"});
    focus_.add({"Geste", 1, kGestures, "", "", "Harnais", ""});
    focus_.add({"Forme", 2, 2, "", "Peau", "Ligne", "Muer"});
    focus_.add({"Peau", 1, 1, "Forme", "", "Ligne", "Muer"});
    focus_.add({"Muer", 1, 1, "", "", "Forme", ""});
    focus_.add({"Parent", 2, 1, "", "Robe", "Ligne", ""});
    focus_.add({"Robe", 7, 3, "Parent", "Pollen", "Ligne", ""});
    focus_.add({"Pollen", 1, 1, "Robe", "Couple", "Ligne", ""});
    focus_.add({"Couple", 1, 1, "Pollen", "", "Ligne", ""});
    focus_.add({"Soi", 1, 1, "", "", "Ligne", "Aine"});
    focus_.add({"Aine", 1, 2, "", "", "Soi", "Aieul"});
    focus_.add({"Aieul", 1, kElders, "", "", "Aine", ""});
    focus_.add({"Objet", 4, 3, "", "Poser", "Ligne", ""});
    focus_.add({"Poser", 1, 1, "Objet", "", "Ligne", ""});
    focus_.add({"Choix", 1, kChoices, "", "", "", ""});
    focus_.add({"Nommer", 1, 1, "", "", "", ""});
    focus_.add({"Onglet", kTabs, 1, "", "", "", ""});
    focus_.resize("Onglet", kTabs);
}

// ---------------------------------------------------------------- Données

bool Mounts::feed(const std::string& what, const Json& data) {
    if (data.kind != Json::Object) return false;
    if (what == "regles") {
        std::string error;
        if (!book_.rules.load(data, error)) return false;
        book_.beasts.clear(); book_.studs.clear(); book_.places.clear(); book_.kin.clear();
        renew();
        return true;
    }
    if (!book_.rules.ready) return false;
    if (what == "montrer") {
        const int page = int(data["page"].num(-1));
        if (page >= kTabs || (data["animal"].str().empty() ? !visit(data["lieu"].str()) : !show(data["animal"].str()))) return false;
        if (page >= 0) turn(page);
        return true;
    }
    if (what != "etat") return false;
    HerdBook next(catalog_);
    if (!sum_ok(data["or"].num(-1))) return false;
    next.gold = static_cast<long long>(data["or"].number);
    for (auto& [id, n] : data["sac"].fields) {
        if (!catalog_.items.count(id) || !sum_ok(n.num(-1))) return false;
        if (n.number > 0) next.bag[id] = static_cast<long long>(n.number);
    }
    for (auto& row : data["betes"].items) { Beast a; if (!read_beast(row, book_.rules, a)) return false; next.beasts.push_back(a); }
    for (auto& row : data["saillies"].items) { Beast a; if (!read_beast(row, book_.rules, a) || a.stud <= 0) return false; next.studs.push_back(a); }
    for (auto& row : data["lieux"].items) { Place p; if (!read_place(row, book_.rules, p)) return false; next.places.push_back(p); }
    if (next.places.empty() || !next.places[0].id.empty()) return false;
    for (auto& [id, row] : data["lignees"].fields) {
        Kin k;
        k.mother = row["mother"].str(); k.father = row["father"].str(); k.order = int(row["order"].num()); k.known = row["known"].truthy();
        k.name = row["name"].str(); k.family = row["family"].str(); k.female = row["sex"].str() == "F";
        if (k.known) {
            const auto& strains = book_.rules.family(k.family).strains;
            if (strains[0].id.empty() || row["coat"].items.size() != 2) return false;
            for (size_t i = 0; i < 2; ++i) {
                const std::string strain = row["coat"].items[i].str();
                const auto it = std::find_if(strains.begin(), strains.end(), [&](const Strain& s) { return s.id == strain; });
                if (it == strains.end()) return false;
                k.coat[i] = int(it - strains.begin());
            }
        }
        next.kin[id] = k;
    }
    book_.beasts.swap(next.beasts); book_.studs.swap(next.studs); book_.places.swap(next.places); book_.kin.swap(next.kin); book_.bag.swap(next.bag);
    book_.gold = next.gold;
    renew();
    return true;
}

void Mounts::renew() {
    book_.gather();
    std::set<std::string> ids;
    std::string born;
    for (auto& a : book_.beasts) {
        ids.insert(a.id);
        if (known_ && !fresh_.count(a.id) && !seen_.count(a.id)) { fresh_.insert(a.id); if (born.empty()) born = a.id; }
    }
    for (auto it = fresh_.begin(); it != fresh_.end();) it = ids.count(*it) ? std::next(it) : fresh_.erase(it);
    seen_.swap(ids);
    known_ = known_ || !book_.beasts.empty();
    if (pollen_ && book_.held(book_.rules.pollen) < 1) pollen_ = false;
    list();
    if (birth_ && !born.empty()) { birth_ = false; tab_ = kAnimal; show(born); focus_.go("Ligne"); }
    pair_up();
    if (pick_ != Pick::None) fill();
    refresh();
}

void Mounts::answered(const Demand& sent, bool ok, const std::string& reason) {
    if (!ok && sent.verb == "animal.birth") birth_ = false;
    if (ok && sent.verb == "animal.name" && pick_ == Pick::Name && sent.args == std::vector<std::string>{who_, trim(name_)}) shut();   // jamais sur un nom repris depuis
    Board::answered(sent, ok, reason);
}

// ---------------------------------------------------------------- Liste

double Mounts::need(const Beast& a) const {
    const Life l = book_.life(a, now());
    double lack = 0;
    for (size_t i = 0; i < size_t(kGauges); ++i) lack += std::max(0.0, book_.rules.gauges[i].need - l.gauges[i]);
    return lack;
}

void Mounts::list() {
    const std::string words = fold(search_);
    rows_.clear();
    std::vector<std::pair<const Beast*, double>> found;
    for (auto& a : book_.beasts) {
        const Family& f = book_.family(a);
        if (words.empty() || contains(fold(a.name + " " + f.name + " " + book_.robe(a) + (a.female ? " femelle " : " mâle ") + where(book_.home(a))), words)) found.push_back({&a, sort_ == Sort::Need ? need(a) : 0});
    }
    std::stable_sort(found.begin(), found.end(), [&](const auto& p, const auto& q) {
        const Beast &x = *p.first, &y = *q.first;
        if (sort_ == Sort::Need && std::fabs(p.second - q.second) > .01) return p.second > q.second;
        if (sort_ == Sort::Species && x.family != y.family) return fold(book_.family(x).name) < fold(book_.family(y).name);
        if (sort_ != Sort::Name && book_.level(x) != book_.level(y)) return book_.level(x) > book_.level(y);
        const std::string f = fold(x.name), g = fold(y.name);
        return f != g ? f < g : x.id < y.id;
    });
    const int lots = int(book_.places.size()), first_place = lots && book_.places.back().relay() ? lots - 1 : 0;   // qui attend au relais passe en premier
    for (int k = 0; k < lots; ++k) {
        const int p = (first_place + k) % lots;
        const Place& at = book_.places[size_t(p)];
        const size_t head = rows_.size();
        rows_.push_back({p, ""});
        for (auto& [a, lack] : found) if (const std::string home = book_.home(*a); home == at.id || (p == 0 && !book_.place(home))) rows_.push_back({p, a->id});
        if (!words.empty() && rows_.size() == head + 1) rows_.pop_back();     // une recherche ne montre que les lieux où elle trouve
    }
    const std::string zone = focus_.current();
    const int was = focus_.zone("Ligne").at;
    focus_.resize("Ligne", int(rows_.size()));
    if (rows_.empty()) { shut(); who_.clear(); where_.clear(); mate_.clear(); opened_ = false; return; }
    int at = -1, first = -1;
    for (int i = 0; i < int(rows_.size()); ++i) {
        const Row& r = rows_[size_t(i)];
        if (first < 0 && !r.beast.empty()) first = i;
        if (who_.empty() ? r.beast.empty() && opened_ && book_.places[size_t(r.place)].id == where_ : r.beast == who_) at = i;
    }
    if (at < 0) {                                                // le choix a disparu : son voisin, ou le premier animal
        at = opened_ && words.empty() ? std::min(was, int(rows_.size()) - 1) : std::max(0, first);
        choose(at);
    }
    opened_ = true;
    focus_.go("Ligne", at);
    if (zone != "Ligne" && zone != "Onglet" && focus_.zone(zone).count) focus_.go(zone);
}

void Mounts::choose(int row) {
    if (row < 0 || row >= int(rows_.size())) return;
    const Row& r = rows_[size_t(row)];
    const bool same = !r.beast.empty() && r.beast == who_;
    who_ = r.beast;
    where_ = book_.places[size_t(r.place)].id;
    fresh_.erase(who_);
    if (same) return;
    shut();
    if (const Beast* a = beast()) {
        const int form = book_.form_index(*a);
        shape_ = form < 0 ? 0 : form % 2 ? form : form + 1;       // la prochaine forme possible, sinon la sienne
        focus_.zone("Forme").at = shape_;
    }
    focus_.zone("Robe").at = 0; focus_.zone("Objet").at = 0;
    pair_up();
}

void Mounts::choose_beast(const std::string& id) {
    for (int i = 0; i < int(rows_.size()); ++i) if (rows_[size_t(i)].beast == id) {
        const std::string zone = focus_.current();
        focus_.go("Ligne", i);
        choose(i);
        if (zone != "Ligne") focus_.go(zone);
        return;
    }
}

bool Mounts::show(const std::string& animal) {
    if (animal.empty() || !book_.mine(animal)) return false;
    if (std::none_of(rows_.begin(), rows_.end(), [&](const Row& r) { return r.beast == animal; })) { search_.clear(); list(); }
    choose_beast(animal);
    refresh();
    return true;
}

bool Mounts::visit(const std::string& pen) {
    if (!book_.place(pen)) return false;
    if (!search_.empty()) { search_.clear(); list(); }
    for (int i = 0; i < int(rows_.size()); ++i)
        if (rows_[size_t(i)].beast.empty() && book_.places[size_t(rows_[size_t(i)].place)].id == pen) { focus_.go("Ligne", i); choose(i); }
    refresh();
    return true;
}

std::vector<std::string> Mounts::listed() const {
    std::vector<std::string> out;
    for (auto& r : rows_) if (!r.beast.empty()) out.push_back(r.beast);
    return out;
}

void Mounts::sort(Sort order) {
    sort_ = order;
    list();
    cue("Plier");
}

void Mounts::turn(int page) {
    leaf(page);
    refresh();
}

void Mounts::leaf(int page) {
    const bool aside = !focus_.on("Ligne") && !focus_.on("Onglet");
    page = (page + kTabs) % kTabs;
    if (who_.empty() && page != kPen) {                          // un lieu n'a qu'une page : on passe à son premier animal
        const int at = focus_.zone("Ligne").at;
        int next = -1;
        for (int i = 0; i < int(rows_.size()) && next < 0; ++i) if (!rows_[size_t(i)].beast.empty() && rows_[size_t(i)].place == rows_[size_t(at)].place) next = i;
        for (int i = 0; i < int(rows_.size()) && next < 0; ++i) if (!rows_[size_t(i)].beast.empty()) next = i;
        if (next < 0) { notice_ = "Aucun animal à montrer"; cue("Refuser"); return; }
        focus_.go("Ligne", next);
        choose(next);
    }
    shut();
    tab_ = page;
    focus_.go("Ligne");
    settle();
    if (aside) enter();
    cue("Page");
}

void Mounts::enter() {
    static constexpr const char* first[kTabs] = {"Geste", "Forme", "Couple", "Soi", "Objet"};
    settle();
    if (!focus_.go(first[size_t(page())])) focus_.go("Poser");
}

// ---------------------------------------------------------------- Choix ouvert par-dessus la page

const Place* Mounts::place() const {
    if (const Beast* a = beast()) return book_.place(book_.home(*a));
    return rows_.empty() ? nullptr : book_.place(where_);
}

std::string Mounts::where(const std::string& pen) const {
    const Place* p = book_.place(pen);
    return !p ? "" : p->bare() ? p->name : p->kind + ", " + p->name;
}

void Mounts::open(Pick pick, int slot) {
    if (pick_ == Pick::None) { from_ = focus_.current(); from_at_ = focus_.zone(from_).at; }
    pick_ = pick; slot_ = slot;
    if (const Beast* a = beast(); a && pick == Pick::Name) name_ = a->name;
    focus_.zone("Choix").at = 0;
    fill();
    settle();
    if (pick == Pick::Name) { focus_.go("Nommer"); edit("Nouveau_Nom"); }
    else { focus_.go("Choix", 0); cue("Page"); }
}

void Mounts::shut() {
    if (pick_ == Pick::None) return;
    pick_ = Pick::None;
    options_.clear();
    if ((focus_.on("Choix") || focus_.on("Nommer")) && !focus_.go(from_, std::min(from_at_, focus_.zone(from_).count - 1))) focus_.go("Ligne");
}

void Mounts::fill() {
    options_.clear();
    const Beast* a = beast();
    const Place* p = place();
    if (pick_ == Pick::None || pick_ == Pick::Name) return;
    if (pick_ == Pick::Thing ? !p : !a) { shut(); return; }
    auto by_reason = [&] {                                       // ce qui est possible d'abord, sans changer l'ordre
        std::map<std::string, bool> bad;
        for (auto& id : options_) bad[id] = !why(option(id)).empty();
        std::stable_sort(options_.begin(), options_.end(), [&](const std::string& x, const std::string& y) { return !bad[x] && bad[y]; });
    };
    auto held = [&](auto&& keep) { for (auto& [id, n] : book_.bag) if (keep(id)) options_.push_back(id); };
    switch (pick_) {
        case Pick::Food:
            for (auto& id : book_.rules.feed_order) {
                const auto& diet = book_.family(*a).diet;
                if (book_.rules.feeds.at(id).any || std::find(diet.begin(), diet.end(), id) != diet.end()) options_.push_back(id);
            }
            by_reason();
            break;
        case Pick::Gear:
            held([&](const std::string& id) { auto it = book_.rules.harness.find(id); return it != book_.rules.harness.end() && it->second.slot == slot_; });
            std::stable_sort(options_.begin(), options_.end(), [&](const std::string& x, const std::string& y) { return catalog_.item(x).min_level > catalog_.item(y).min_level; });
            by_reason();
            if (!a->gear[size_t(slot_)].empty()) options_.insert(options_.begin(), "");
            break;
        case Pick::Skin:
            held([&](const std::string& id) { return book_.rules.skins.count(id) > 0; });
            by_reason();
            if (!a->skin.empty()) options_.insert(options_.begin(), "");
            break;
        case Pick::Move:
            for (auto& to : book_.places) if (to.id != book_.home(*a) && !to.relay()) options_.push_back(to.id);
            break;
        case Pick::Stud: options_ = {"prix", "retirer"}; break;
        case Pick::Thing:
            for (auto& [id, thing] : book_.rules.objects) options_.push_back(id);
            by_reason();
            break;
        case Pick::Mother: case Pick::Father: {
            const bool female = pick_ == Pick::Mother, self = a->female == female;
            for (auto& b : book_.beasts) if (b.female == female && (self || b.family == a->family)) options_.push_back(b.id);
            if (!self) for (auto& b : book_.studs) if (b.female == female && b.family == a->family) options_.push_back(b.id);
            if (!self) by_reason();
            break;
        }
        default: break;
    }
    focus_.resize("Choix", int(options_.size()));
}

// ---------------------------------------------------------------- Couple

std::array<const Beast*, 2> Mounts::couple() const {
    const Beast *a = beast(), *b = mate_.empty() ? nullptr : book_.beast(mate_);
    if (!a) return {nullptr, nullptr};
    return a->female ? std::array<const Beast*, 2>{a, b} : std::array<const Beast*, 2>{b, a};
}

Mounts::Offer Mounts::mating(const Beast* m, const Beast* f) const {
    Offer o;
    if (m && m->due >= 0) {
        o.name = now() >= m->due ? "Accueillir la naissance" : "Naissance dans " + hours(m->due - now());
        o.verb = "animal.birth"; o.args = {m->id};
        return o;
    }
    if (!m || !f) {
        o.name = m ? "Il manque un père" : "Il manque une mère";
        o.why = m ? "Il te faut un mâle de cette espèce, à toi ou proposé par un éleveur" : "Il te faut une femelle de cette espèce";
        return o;
    }
    const bool paid = !f->master.empty();
    o.verb = "animal.breed";
    o.args = {m->id, f->id, pollen_ ? "true" : "false", paid ? std::to_string(f->stud) : ""};
    o.name = "Accoupler, " + gold(book_.rules.fee + (paid ? f->stud : 0));
    return o;
}

void Mounts::pair_up() {
    const Beast* a = beast();
    auto fits = [&](const Beast& b) { return b.family == a->family && b.female != a->female; };
    if (a && mate_picked_) if (const Beast* b = book_.beast(mate_); b && fits(*b)) return;
    mate_.clear(); mate_picked_ = false;
    if (!a) return;
    // Le plus près d'un couple possible : sans obstacle, puis à toi, puis le moins cher, puis le moins parent.
    std::tuple<bool, long long, double, std::string> best;
    auto weigh = [&](const Beast& b) {
        if (!fits(b)) return;
        const auto score = std::make_tuple(!why(a->female ? mating(a, &b) : mating(&b, a)).empty(), b.master.empty() ? 0 : b.stud, book_.kinship(a->id, b.id), b.id);
        if (mate_.empty() || score < best) { best = score; mate_ = b.id; }
    };
    for (auto& b : book_.beasts) weigh(b);
    for (auto& b : book_.studs) weigh(b);
}

std::string Mounts::toll() const {
    std::string out;
    for (auto& g : book_.rules.gauges) if (g.cost > 0) out += (out.empty() ? "" : " et ") + tenth(g.cost) + " " + of(lower(g.name));
    return out;
}

Mounts::Cell Mounts::judge(const Beast& a, int rule) const {
    const HerdRules& r = book_.rules;
    if (rule == 0) {
        if (!book_.adult(a, now())) return {"encore jeune", false};
        return {"niveau\u00A0" + number(book_.level(a)), book_.level(a) >= r.breed_level};
    }
    if (rule == 1) return {number(a.litters) + " sur " + number(book_.family(a).litters), a.litters < book_.family(a).litters};
    if (rule == 2) return a.due >= 0 ? Cell{"attend déjà", false} : now() < a.ready ? Cell{hours(a.ready - now()), false} : Cell{a.female ? "prête" : "prêt", true};
    const int g = rule - 3;
    const double v = book_.life(a, now()).gauges[size_t(g)];
    const std::string left = wait(a, g);
    return {number(int(v)) + (left.empty() ? "" : " · " + left), v >= r.gauges[size_t(g)].need};
}

double Mounts::drift(const Beast& a, int gauge) const {
    if (!a.listed.empty() || a.away) return 0;
    const Place* pen = a.pen.empty() ? nullptr : book_.place(a.pen);
    double own = book_.rules.gauges[size_t(gauge)].per_h * (gauge == kRest && !pen ? book_.rules.stable_rest : 1), gains = 0;
    if (pen) for (auto& t : pen->things) {
        const auto it = book_.rules.objects.find(t.item);
        if (it != book_.rules.objects.end() && it->second.gauge == gauge && book_.left(*pen, t, now()) > 0) gains += it->second.per_h;
    }
    if (gauge == kSpark) for (auto& m : a.marks) if (auto it = book_.rules.marks.find(m.first); it != book_.rules.marks.end()) gains *= it->second.spark;
    return own + gains;
}

std::string Mounts::wait(const Beast& a, int gauge) const {
    const size_t g = size_t(gauge);
    const double v = book_.life(a, now()).gauges[g], goal = book_.rules.gauges[g].need, rate = drift(a, gauge);
    if (v >= goal || rate <= 0) return "";
    const double h = (goal - v) / rate;                          // un objet peut s'user avant : on ne promet que ce que les règles confirment
    return book_.life(a, now() + h + .01).gauges[g] >= goal ? hours(h) : "";
}

// ---------------------------------------------------------------- Ce qu'on peut faire

Mounts::Offer Mounts::gesture(int index) const {
    Offer o;
    const Beast* a = beast();
    if (!a) return o;
    const Family& f = book_.family(*a);
    const HerdRules& r = book_.rules;
    const Life l = book_.life(*a, now());
    const bool sold = !a->listed.empty();
    o.name = kGestureRows[index].name; o.icon = kGestureRows[index].icon; o.args = {a->id};
    if (index == 0) {
        o.verb = "animal.care";
        double trust = r.care_trust;
        for (auto& m : a->marks) if (auto it = r.marks.find(m.first); it != r.marks.end()) trust *= it->second.trust;
        const int left = book_.cares_left(*a, now());
        o.detail = left ? "Confiance " + change(trust) + ", encore " + number(left) + " fois" : "Assez de soins aujourd’hui";
    } else if (index == 1) {
        long long meals = 0;
        for (auto& [id, food] : r.feeds) if (food.any || std::find(f.diet.begin(), f.diet.end(), id) != f.diet.end()) meals += book_.held(id);
        o.detail = l.gauges[kSatiety] > r.fed_max ? "N’a plus faim" : meals ? plural(meals, "ration", "rations") + " dans ton sac" : "Aucune ration dans ton sac";
    } else if (index == 2) {
        o.verb = "animal.collect";
        const int ready = int(l.product + 1e-9);
        const std::string name = catalog_.item(f.product).name;
        o.detail = ready ? number(ready) + " × " + name : !book_.adult(*a, now()) ? "Encore trop jeune" : a->pen.empty() ? "Seul un enclos en donne" : "Prochaine à " + number(int(l.product * 100)) + "\u00A0%";
    } else if (index == 3) o.detail = a->away ? "Lui faire une place" : where(a->pen);
    else if (index == 4) o.detail = a->name.empty() ? "Pas encore de nom" : "Son nom : " + a->name;
    else if (index == 5) {
        o.verb = "animal.stud"; o.args.push_back("");
        o.detail = a->female ? "Réservé aux mâles" : a->bound ? "Lié à toi, jamais vendu" : a->stud > 0 ? "Proposé à " + gold(a->stud) : "Fixer ton prix";
    } else {
        o.verb = "animal.release";
        const bool bare = std::all_of(a->gear.begin(), a->gear.end(), [](const std::string& g) { return g.empty(); }) && a->skin.empty();
        o.detail = !a->unique.empty() ? "Unique, reste avec toi" : a->due >= 0 ? "Attends la naissance" : bare ? "Rendre à la nature" : "Retire d’abord son équipement";
    }
    o.why = index == 3 && a->away ? "" : book_.why(o.verb.empty() ? "animal.name" : o.verb, o.args, now());   // « animal.name » : les seuls droits
    if (sold) o.detail = "En vente au marché";
    else if (a->away && !o.why.empty() && index != 6) o.detail = "Attend au relais";                         // relâcher reste permis, et garde ses propres raisons
    return o;
}

Mounts::Offer Mounts::option(const std::string& id) const {
    Offer o;
    const Beast* a = beast();
    const HerdRules& r = book_.rules;
    if (pick_ != Pick::Move && pick_ != Pick::Stud && !id.empty()) { o.name = catalog_.item(id).name; o.icon = icon(id); o.count = number(book_.held(id)); }
    auto of_four = [&](const Four& e) {
        std::string out;
        for (size_t i = 0; i < size_t(kAptitudes); ++i) if (e[i] > 0) out += (out.empty() ? "" : ", ") + (out.empty() ? r.aptitudes[i].name : lower(r.aptitudes[i].name)) + " +" + percent(e[i]);
        return out;
    };
    switch (pick_) {
        case Pick::Food: {
            const Feed& food = r.feeds.at(id);
            o.detail = r.gauges[kSatiety].name + " +" + tenth(food.satiety) + (food.trust > 0 ? ", " + lower(r.gauges[kTrust].name) + " +" + tenth(food.trust) : "");
            o.verb = "animal.feed"; o.args = {a->id, id};
            break;
        }
        case Pick::Gear:
            if (id.empty()) { o.name = "Retirer"; o.icon = icon(a->gear[size_t(slot_)]); o.detail = catalog_.item(a->gear[size_t(slot_)]).name + ", de retour dans ton sac"; o.verb = "animal.unequip"; o.args = {a->id, r.slots[size_t(slot_)]}; }
            else { o.detail = of_four(r.harness.at(id).effects); if (catalog_.item(id).min_level > 1) o.detail += ", dès le niveau\u00A0" + number(catalog_.item(id).min_level); o.verb = "animal.equip"; o.args = {a->id, id}; }
            break;
        case Pick::Skin:
            if (id.empty()) { o.name = "Retirer"; o.icon = icon(a->skin); o.detail = catalog_.item(a->skin).name + ", de retour dans ton sac"; o.verb = "animal.undress"; o.args = {a->id}; }
            else { o.detail = catalog_.rarity(catalog_.item(id).rarity); o.verb = "animal.dress"; o.args = {a->id, id}; }
            break;
        case Pick::Move: {
            const Place& to = *book_.place(id);
            o.name = to.name; o.icon = to.id.empty() ? "UI/ICO_Maison" : "UI/ICO_Portique"; o.verb = "animal.move"; o.args = {a->id, id};
            if (!to.open) { o.detail = to.kind; break; }
            o.detail = (to.id.empty() ? "" : to.kind + ", ") + number(to.used) + (to.used > 1 ? " places prises" : " place prise") + " sur " + number(to.places) + ". " +
                       (to.id.empty() ? "Ni objets ni récolte." : to.things.empty() ? "Aucun objet posé." : plural(static_cast<long long>(to.things.size()), "objet posé.", "objets posés."));
            break;
        }
        case Pick::Stud:
            if (id == "prix") { o.name = "Changer le prix"; o.icon = "UI/ICO_Pieces"; o.detail = "Aujourd’hui : " + gold(a->stud); }
            else { o.name = "Ne plus le proposer"; o.icon = "UI/ICO_Cercle"; o.detail = "Reste à toi, sans rien changer d’autre"; o.verb = "animal.stud"; o.args = {a->id, ""}; }
            break;
        case Pick::Thing: {
            const PenObject& thing = r.objects.at(id);
            o.detail = r.gauges[size_t(thing.gauge)].name + " " + change(thing.per_h) + " par h, pendant " + hours(thing.life);
            o.verb = "pen.object"; o.args = {place()->id, id};
            break;
        }
        case Pick::Mother: case Pick::Father: {
            const Beast& b = *book_.beast(id);
            o.beast = &b; o.icon = "Animaux/" + b.family;
            o.name = b.name.empty() ? "Sans nom" : b.name;
            const std::string first = b.master.empty() ? "Niveau\u00A0" + number(book_.level(b)) + ". " : gold(b.stud) + " chez " + b.master + ". ";
            const bool female = pick_ == Pick::Mother;
            if (a->female == female) { o.detail = first + book_.family(b).name + ", " + book_.robe(b); break; }
            const Offer pair = female ? mating(&b, a) : mating(a, &b);
            o.why = b.due >= 0 ? book_.unfit(b, true, now()) : why(pair);
            o.detail = first + (o.why.empty() ? book_.robe(b) + ", parenté " + percent(book_.kinship(a->id, b.id)) : o.why);
            break;
        }
        default: break;
    }
    return o;
}

Mounts::Offer Mounts::molt() const {
    Offer o;
    const Beast* a = beast();
    if (!a) return o;
    const auto& forms = book_.family(*a).forms;
    const int is = book_.form_index(*a), next = is < 0 ? 0 : is % 2 + 1, tier = shape_ % 2;
    o.name = "Faire muer"; o.verb = "animal.evolve"; o.args = {a->id, shape_ / 2 ? "b" : "a"};
    if (shape_ == is) o.why = "C’est déjà sa forme";
    else if (is >= 0 && is / 2 == shape_ / 2 && tier < next) o.why = "Cette forme est déjà dépassée";
    else if ((is < 0 || is / 2 == shape_ / 2) && tier > next) o.why = "Il faut d’abord la forme " + forms[size_t(shape_ - 1)].name;
    return o;
}

void Mounts::question(const Offer& o, Dialog d) {
    pending_ = {o.verb, o.args};                                 // ce qui partira est ce qui a été montré, même si le monde change
    d.tag = o.verb;
    confirm(d);
}

bool Mounts::send(const Offer& o) {
    const std::string reason = why(o);
    if (!reason.empty()) { notice_ = reason; cue("Refuser"); return true; }
    if (o.verb.empty()) return false;
    const Beast* a = beast();
    const HerdRules& r = book_.rules;
    Dialog d;
    if (o.verb == "animal.evolve") {
        const Form& form = book_.family(*a).forms[size_t(shape_)];
        d.title = "Faire muer " + call(*a) + "\u00A0?"; d.yes = "Faire muer"; d.no = "Attendre";
        d.text = up(call(*a)) + " devient " + form.name + ". La mue consomme 1 " + catalog_.item(form.item).name + "." + (shape_ % 2 ? "" : " Son autre voie se ferme, sauf à lui rendre sa première peau.");
        question(o, d);
    } else if (o.verb == "animal.revert") {
        d.title = "Lui rendre sa première peau\u00A0?"; d.yes = "La lui rendre"; d.no = "Garder sa forme"; d.danger = true;
        d.text = up(call(*a)) + " perd la forme " + form_name(*a) + " et son bonus, mais garde son niveau. Cela consomme 1 " + catalog_.item(r.revert).name + ", et les objets de ses mues ne reviennent pas.";
        question(o, d);
    } else if (o.verb == "animal.release") {
        d.title = "Relâcher " + call(*a) + "\u00A0?"; d.yes = "Relâcher"; d.no = "Garder"; d.danger = true;
        d.text = up(call(*a)) + " retourne à la nature pour toujours. Tu n’y gagnes rien, et personne ne pourra te rendre cet animal.";
        question(o, d);
    } else if (o.verb == "animal.breed") {
        const auto [m, f] = couple();
        d.title = "Accoupler " + call(*m) + " et " + call(*f) + "\u00A0?"; d.yes = "Accoupler";
        d.text = "Chacun y laisse " + toll() + ", et l’une de ses portées. Naissance dans " + hours(book_.family(*m).gestation) + ".";
        question(o, d);
    } else if (o.verb == "pen.object") {
        const PenObject& thing = r.objects.at(o.args[1]);
        d.title = "Poser cet objet\u00A0?"; d.yes = "Poser";
        d.text = catalog_.item(o.args[1]).name + " servira " + hours(thing.life) + " à tous les animaux de ce lieu. Un objet posé ne se reprend pas.";
        question(o, d);
    } else {
        if (!ask_once(o.verb, o.args, thanks({o.verb, o.args}))) return true;
        if (o.verb == "animal.birth") birth_ = true;
        cue("Valider");
        if (pick_ != Pick::Food && pick_ != Pick::Name) shut();  // un nom refusé reste à corriger ; un repas en appelle un autre
    }
    return true;
}

void Mounts::confirmed(const std::string& tag, long long value) {
    if (tag != pending_.verb) return;
    if (tag == "animal.stud") pending_.args[1] = std::to_string(value);
    ask_once(pending_.verb, pending_.args, thanks(pending_));
    shut();
}

// Seulement pour ce qui se paie, se perd ou ne se voit pas sur la page : le reste se lit sur l'animal.
std::string Mounts::thanks(const Request& order) const {
    const std::string& verb = order.verb;
    if (verb == "pen.object") return catalog_.item(order.args[1]).name + " : c’est posé.";
    const Beast* a = order.args.empty() ? nullptr : book_.mine(order.args[0]);
    if (!a) return "";
    if (verb == "animal.birth") return "La portée est née.";
    if (verb == "animal.breed") return up(call(*a)) + " attend un petit.";
    if (verb == "animal.evolve") return up(call(*a)) + " devient " + book_.family(*a).forms[(order.args[1] == "b" ? 2u : 0u) + (book_.form_index(*a) < 0 ? 0u : 1u)].name + ".";
    if (verb == "animal.revert") return up(call(*a)) + " retrouve sa première peau.";
    if (verb == "animal.release") return up(call(*a)) + " retourne à la nature.";
    if (verb == "animal.stud") return order.args[1].empty() ? up(call(*a)) + " n’est plus proposé en saillie." : "Saillie proposée à " + gold(std::strtoll(order.args[1].c_str(), nullptr, 10)) + ".";
    return "";
}

std::string Mounts::dialog_note(const std::string& tag, long long value) {
    if (tag == "animal.stud") return "Un éleveur te paiera " + gold(value) + " par saillie";
    if (tag != "animal.breed") return "";
    const long long stud = pending_.args[3].empty() ? 0 : std::strtoll(pending_.args[3].c_str(), nullptr, 10);
    const std::string pollen = pending_.args[2] == "true" ? " et 1 " + catalog_.item(book_.rules.pollen).name : "";
    return "Total : " + gold(book_.rules.fee + stud) + (stud ? ", dont " + gold(stud) + " de saillie" + (pollen.empty() ? "" : ",") : "") + pollen;
}

// ---------------------------------------------------------------- Gestes

void Mounts::ask_price() {
    const Beast& a = *beast();
    std::string others;
    long long low = 0;
    for (auto& b : book_.studs) if (b.family == a.family && !b.master.empty()) { low = low ? std::min(low, b.stud) : b.stud; others += (others.empty() ? "" : ", ") + gold(b.stud); }
    Offer o;
    o.verb = "animal.stud"; o.args = {a.id, ""};
    Dialog d;
    d.title = "À quel prix\u00A0?"; d.yes = "Proposer"; d.low = 1; d.high = book_.rules.stud_max;
    d.value = a.stud > 0 ? a.stud : low ? low : 1;
    d.text = "Chaque saillie lui prend une portée. " + (others.empty() ? "Personne d’autre n’en propose pour cette espèce." : "Prix demandés ailleurs pour cette espèce : " + others + ".");
    question(o, d);
}

bool Mounts::press(const std::string& zone, int index) {
    const Beast* a = beast();
    if (zone == "Onglet") { leaf(index); return true; }
    if (zone == "Ligne") { if (!again()) return false; enter(); cue("Page"); return true; }
    if (zone == "Choix" && index < int(options_.size())) {
        const std::string id = options_[size_t(index)];
        if (pick_ == Pick::Mother || pick_ == Pick::Father) {
            const bool self = a->female == (pick_ == Pick::Mother);
            shut();
            if (self) choose_beast(id); else { mate_ = id; mate_picked_ = true; }
            cue("Valider");
            return true;
        }
        if (id == "prix") { ask_price(); return true; }
        return send(option(id));
    }
    if (zone == "Nommer") {
        const std::string name = trim(name_);
        const size_t n = letters(name);
        if (n < size_t(book_.rules.name_low) || n > size_t(book_.rules.name_high)) { notice_ = "Un nom compte de " + number(book_.rules.name_low) + " à " + number(book_.rules.name_high) + " signes"; cue("Refuser"); return true; }
        Offer o;
        o.verb = "animal.name"; o.args = {who_, name};
        return send(o);
    }
    if (zone == "Poser" || (zone == "Objet" && again())) {
        const Place* p = place();
        if (!p) return false;
        if (p->bare()) { ask("ouvrir_ecran", {"Domaines"}); cue("Page"); }
        else if (!p->open) { notice_ = book_.why("pen.object", {p->id}, now()); cue("Refuser"); }
        else open(Pick::Thing);
        return true;
    }
    if (!a) return false;
    if (zone == "Geste") {
        const Offer o = gesture(index);
        if (!o.why.empty()) return send(o);
        if (index == 1) open(Pick::Food);
        else if (index == 3) open(Pick::Move);
        else if (index == 4) open(Pick::Name);
        else if (index == 5) { if (a->stud > 0) open(Pick::Stud); else ask_price(); }
        else return send(o);
        return true;
    }
    if (zone == "Harnais") {
        if (index < kGear && !book_.family(*a).rides) { notice_ = "Cette espèce ne porte pas de harnais"; cue("Refuser"); return true; }
        open(index < kGear ? Pick::Gear : Pick::Skin, index);
        return true;
    }
    if (zone == "Forme") { if (!again()) return false; focus_.go("Muer"); cue("Survol"); return true; }
    if (zone == "Muer") return send(molt());
    if (zone == "Peau") { Offer o; o.verb = "animal.revert"; o.args = {a->id}; return send(o); }
    if (zone == "Parent") { open(index ? Pick::Father : Pick::Mother); return true; }
    if (zone == "Pollen") {
        if (!pollen_ && book_.held(book_.rules.pollen) < 1) { notice_ = book_.missing(book_.rules.pollen); cue("Refuser"); return true; }
        pollen_ = !pollen_;
        cue("Plier");
        return true;
    }
    if (zone == "Couple") { const auto [m, f] = couple(); return send(mating(m, f)); }
    if (zone == "Aine" || zone == "Aieul") {
        const std::string id = ancestor(zone, index);
        if (book_.mine(id)) { choose_beast(id); if (who_ != id) show(id); return true; }
        notice_ = id.empty() ? "Le registre ne remonte pas plus loin" : "Cet animal n’est pas chez toi";
        cue("Refuser");
        return true;
    }
    return false;
}

std::string Mounts::ancestor(const std::string& zone, int index) const {
    auto parent = [&](const std::string& id, int side) -> std::string {
        const auto it = book_.kin.find(id);
        return it == book_.kin.end() ? "" : side ? it->second.father : it->second.mother;
    };
    return zone == "Aine" ? parent(who_, index) : parent(parent(who_, index / 2), index % 2);
}

bool Mounts::key(Act action) {
    if (action == Act::NextTab || action == Act::PrevTab) { leaf(page() + (action == Act::NextTab ? 1 : -1)); return true; }
    if (action == Act::Alt1) { sort(Sort((int(sort_) + 1) % int(Sort::End))); return true; }
    if (action == Act::Alt2) { edit("Recherche"); return true; }
    // D'une page, on passe à l'animal voisin sans revenir à la liste : soigner tout un enclos tient en deux touches.
    if ((action == Act::PageUp || action == Act::PageDown) && !who_.empty() && !focus_.on("Ligne") && pick_ == Pick::None) {
        const int step = action == Act::PageUp ? -1 : 1;
        for (int i = focus_.zone("Ligne").at + step; i >= 0 && i < int(rows_.size()); i += step)
            if (!rows_[size_t(i)].beast.empty()) { choose_beast(rows_[size_t(i)].beast); cue("Page"); return true; }
        return true;
    }
    // La liste garde son choix : revenir vers elle ne change pas d'animal, et la page reprend où l'on en était.
    const Zone& z = focus_.zone(focus_.current());
    if (action == Act::Right && focus_.on("Ligne") && z.count) { enter(); cue("Survol"); return true; }
    if (action == Act::Left && z.left == "Ligne" && z.at % z.cols == 0) { focus_.go("Ligne"); cue("Survol"); return true; }
    // Dans l'arbre, à droite d'un parent se tiennent les siens.
    if (action == Act::Right && focus_.on("Aine")) { focus_.go("Aieul", focus_.zone("Aine").at * 2); cue("Survol"); return true; }
    if (action == Act::Left && focus_.on("Aieul")) { focus_.go("Aine", focus_.zone("Aieul").at / 2); cue("Survol"); return true; }
    return false;
}

bool Mounts::click(const std::string& widget) {
    if (widget == "Trier") return key(Act::Alt1);
    if (widget == "Fermer_Choix" || widget == "Fermer_Voile") return pick_ != Pick::None && back();
    return false;
}

bool Mounts::back() {
    if (pick_ != Pick::None) { shut(); cue("Annuler"); return true; }
    if (search_.empty()) { close(); return true; }
    search_.clear();
    list();
    return true;
}

void Mounts::moved(const std::string& zone, int index) {
    if (zone != "Choix" && zone != "Nommer") shut();
    if (zone == "Ligne") choose(index);
    if (zone == "Forme") shape_ = index;
}

void Mounts::wrote(const std::string& field, const std::string& text) {
    if (field == "Nouveau_Nom") name_ = text;
    if (field != "Recherche") return;
    search_ = text;
    list();
    if (!rows_.empty()) focus_.go("Ligne");
}

std::string Mounts::grab(const std::string& widget) {
    std::string zone; int slot = 0;
    if (dialog().open || !Focus::parse(widget, zone, slot) || zone != "Ligne" || !focus_.zone(zone).holds(slot)) return "";
    const Beast* a = book_.mine(rows_[size_t(focus_.zone(zone).index(slot))].beast);
    return a && a->listed.empty() ? "Animaux/" + a->family : "";
}

bool Mounts::drop(const std::string& from, const std::string& to) {
    std::string a, b; int i = 0, j = 0;
    if (grab(from).empty() || !Focus::parse(from, a, i) || !Focus::parse(to, b, j) || b != "Ligne" || !focus_.zone(b).holds(j)) return false;
    const Row &what = rows_[size_t(focus_.zone(a).index(i))], &into = rows_[size_t(focus_.zone(b).index(j))];
    if (what.place == into.place || book_.places[size_t(into.place)].relay()) return false;
    Offer o;
    o.verb = "animal.move"; o.args = {what.beast, book_.places[size_t(into.place)].id};
    send(o);
    refresh();
    return true;
}

// ---------------------------------------------------------------- Dessin

std::string Mounts::form_name(const Beast& a) const {
    const int is = book_.form_index(a);
    return is < 0 ? "forme de naissance" : book_.family(a).forms[size_t(is)].name;
}

void Mounts::draw_back(const std::string& zone, int slot, bool chosen) {
    const bool here = focus_.on(zone, focus_.zone(zone).index(slot)) && device_ != Device::Touch;
    view_.style(Focus::name(zone, slot) + "_Fond", chosen ? (focus_.on(zone) ? "Choisi" : "ChoisiLoin") : here ? "Choisi" : lit(zone, slot) ? "Survol" : "Vide");
}

void Mounts::draw_robe(const std::string& w, const std::string& family, const Coat& coat) {
    const auto& strains = book_.rules.family(family).strains;
    view_.tint(w + "_A", strains[size_t(std::min(coat[0], coat[1]))].color);
    view_.tint(w + "_B", strains[size_t(std::max(coat[0], coat[1]))].color);
}

void Mounts::draw_gauge(const std::string& w, const std::string& name, const std::string& value, double part) {
    view_.text(w + "_Nom", name);
    view_.text(w + "_Valeur", value);
    view_.value(w + "_Barre", part);
}

void Mounts::draw_check(const std::string& w, bool ok, const std::string& text, bool known) {
    view_.shown(w + "_Ok", known);
    view_.image(w + "_Ok", ok ? "UI/ICO_Coche" : "UI/ICO_Cadenas");
    view_.text(w + "_Texte", text);
    view_.style(w + "_Texte", !known ? "Attente" : ok ? "Bon" : "Mauvais");
}

void Mounts::draw_rows() {
    const Zone& z = focus_.zone("Ligne");
    for (int i = 0; i < kRows; ++i) {
        const std::string w = Focus::name("Ligne", i);
        view_.shown(w, z.holds(i));
        if (!z.holds(i)) continue;
        const Row& r = rows_[size_t(z.index(i))];
        draw_back("Ligne", i, z.index(i) == z.at);
        view_.shown(w + "_Lieu", r.beast.empty());
        view_.shown(w + "_Bete", !r.beast.empty());
        if (r.beast.empty()) {
            const Place& p = book_.places[size_t(r.place)];
            view_.image(w + "_Icone", p.relay() ? "UI/ICO_Pause" : p.guild ? "UI/ICO_Banniere" : p.id.empty() ? "UI/ICO_Maison" : "UI/ICO_Portique");
            view_.text(w + "_Titre", p.name);
            view_.text(w + "_Places", p.relay() ? plural(p.used, "attend", "attendent") : number(p.used) + " / " + number(p.places));
            continue;
        }
        const Beast& a = *book_.mine(r.beast);
        const Family& f = book_.family(a);
        draw_robe(w, a.family, a.coat);
        view_.image(w + "_Portrait", "Animaux/" + a.family);
        view_.text(w + "_Nom", a.name.empty() ? "Sans nom" : a.name);
        view_.text(w + "_Genre", f.name + (a.female ? ", femelle" : ", mâle"));
        view_.text(w + "_Niveau", "niv.\u00A0" + number(book_.level(a)));
        const Life l = book_.life(a, now());
        const char* mark = fresh_.count(a.id) ? "UI/ICO_Losange" : !a.listed.empty() ? "UI/ICO_Balance" : a.due >= 0 ? "UI/ICO_Oeuf" : l.product + 1e-9 >= 1 ? "UI/ICO_Butin" : l.gauges[kSatiety] < book_.rules.hungry ? "UI/ICO_Coupe" : nullptr;
        view_.shown(w + "_Etat", mark != nullptr);
        if (mark) view_.image(w + "_Etat", mark);
    }
    draw_rail(view_, z, "Rail", kRowsRun);
    const bool none = book_.beasts.empty(), lost = rows_.empty();
    view_.shown("Liste_Vide", none || lost);
    if (none || lost) view_.text("Liste_Vide", none ? "Tu n’as pas encore d’animal. Approche un animal sauvage avec un appât pour l’apprivoiser." : "Rien ne répond à cette recherche.");
}

void Mounts::draw_animal(const Beast& a) {
    const Family& f = book_.family(a);
    const HerdRules& r = book_.rules;
    const Life l = book_.life(a, now());
    view_.image("Portrait", "Animaux/" + a.family);
    std::string state, sign = "UI/ICO_Oeuf";
    if (!a.listed.empty()) { state = "En vente au marché"; sign = "UI/ICO_Balance"; }
    else if (a.away) { state = "Attend au relais une place"; sign = "UI/ICO_Pause"; }
    else if (a.due >= 0) state = now() >= a.due ? "Le petit peut naître" : "Attend un petit, " + hours(a.due - now());
    else if (l.growth < f.growth) { state = "Encore jeune, " + number(int(100 * l.growth / f.growth)) + "\u00A0% de sa taille"; sign = "UI/ICO_Souffle"; }
    else if (!a.unique.empty()) { state = "Unique sur ce serveur"; sign = "UI/ICO_Etoile"; }
    view_.shown("Bandeau", !state.empty());
    if (!state.empty()) { view_.text("Bandeau_Texte", state); view_.image("Bandeau_Icone", sign); }
    view_.text("Nom", a.name.empty() ? "Sans nom" : a.name);
    view_.text("Nature", f.name + (a.female ? ", femelle" : ", mâle") + (a.guild ? ", à la guilde" : a.bound ? (a.female ? ", liée à toi" : ", lié à toi") : ""));
    draw_robe("Pelage", a.family, a.coat);
    view_.text("Pelage_Nom", book_.robe(a));
    view_.text("Forme_Nom", up(form_name(a)) + ", " + rank(a.generation));
    view_.text("Niveau", "Niveau\u00A0" + number(book_.level(a)));
    view_.value("Niveau_Barre", book_.progress(a));
    for (int i = 0; i < kHarness; ++i) {
        Tile t;
        t.item = i < kGear ? a.gear[size_t(i)] : a.skin;
        if (t.item.empty()) { t.image = kPieces[i].icon; t.dim = true; }
        t.lit = lit("Harnais", i);
        draw_tile(view_, Focus::name("Harnais", i), catalog_, t);
    }
    for (int i = 0; i < kGauges; ++i) {
        const GaugeRule& g = r.gauges[size_t(i)];
        const double v = l.gauges[size_t(i)], by = drift(a, i);
        const bool still = std::fabs(by) < .005 || (by > 0 && v >= 100) || (by < 0 && v <= g.floor);
        draw_gauge(Focus::name("Jauge", i), g.name + (still ? "" : ", " + change(by) + " par h"), number(int(v)) + " / 100", v / 100);
        view_.place(Focus::name("Jauge", i) + "_Seuil", 5 + (kGaugeWide - 16) * g.need / 100, 20);
        const auto& pair = a.genes[size_t(i)];
        draw_gauge(Focus::name("Aptitude", i), r.aptitudes[size_t(i)].name, number(pair[0]) + " et " + number(pair[1]), book_.aptitude(a, i));
    }
    std::string marks;
    for (auto& [id, lived] : a.marks) marks += (marks.empty() ? "" : ", ") + r.marks.at(id).name + (lived ? "" : " (héritée)");
    view_.text("Empreintes", marks.empty() ? "Aucune empreinte. De grands moments vécus avec toi en laissent." : marks + ".");
    const Ride ride = book_.ride(a, a.form);
    const Fact facts[4] = {{"Vitesse", "× " + fine(ride.speed), 0}, {"Souffle", tenth(ride.breath) + "\u00A0s", 0},
                           {"Bagages", plural(ride.cargo, "place", "places"), 0}, {"Sang-froid", "+" + percent(ride.calm), 0}};
    for (int i = 0; i < 4; ++i) draw_fact(view_, Focus::name("VoyageLigne", i), f.rides ? &facts[i] : nullptr);
    view_.shown("Voyage_Vide", !f.rides);
    if (!f.rides) view_.text("Voyage_Vide", "Ce compagnon te suit partout, mais ne se monte pas.");
    for (int i = 0; i < kGestures; ++i) {
        const Offer o = gesture(i);
        const std::string w = Focus::name("Geste", i);
        draw_back("Geste", i, false);
        view_.image(w + "_Icone", o.icon);
        view_.text(w + "_Nom", o.name); view_.style(w + "_Nom", o.why.empty() ? "Normal" : "Eteint");
        view_.text(w + "_Detail", o.detail); view_.style(w + "_Detail", o.why.empty() ? "Normal" : "Eteint");
    }
}

void Mounts::draw_molt(const Beast& a) {
    const Family& f = book_.family(a);
    const HerdRules& r = book_.rules;
    const int is = book_.form_index(a), next = is < 0 ? 0 : is % 2 + 1;
    view_.text("Mue_Titre", "La Mue " + of(call(a)));
    view_.text("Mue_Texte", "La première mue choisit une voie, la seconde l’achève. Seule une Première peau permet de revenir en arrière.");
    auto gift = [&](const Form& form) { return r.aptitudes[size_t(form.aptitude)].name + " +" + percent(form.bonus); };
    for (int i = 0; i < kForms; ++i) {
        const Form& form = f.forms[size_t(i)];
        const std::string w = Focus::name("Forme", i);
        const bool mine = is >= 0 && is / 2 == i / 2, shut_out = is >= 0 && !mine;
        draw_back("Forme", i, i == shape_);
        view_.image(w + "_Icone", icon(form.item));
        view_.text(w + "_Nom", form.name); view_.text(w + "_Allure", form.look); view_.text(w + "_Don", gift(form));
        view_.image(w + "_Marque", i == is || (mine && i < is) ? "UI/ICO_Coche" : shut_out || i % 2 > next ? "UI/ICO_Cadenas" : "UI/ICO_Losange");
        view_.text(w + "_Etat", i == is ? "Sa forme actuelle" : mine && i < is ? "Déjà franchie" : shut_out ? "Voie fermée" : i % 2 > next ? "Après la première" : "Sa prochaine mue");
    }
    const Form& form = f.forms[size_t(shape_)];
    view_.text("Mue_Nom", form.name); view_.text("Mue_Allure", form.look);
    view_.text("Mue_Don", gift(form) + (shape_ % 2 ? ", à la place de +" + percent(f.forms[size_t(shape_ - 1)].bonus) : ""));
    view_.text("Mue_Avant", !f.rides ? "Ce que la mue lui change" : shape_ == is ? "En voyage, sous cette forme" : "En voyage, avant et après la mue");
    const Ride old = book_.ride(a, a.form), then = book_.ride(a, form.id);
    auto line = [&](int i, const char* name, double x, double y, const std::string& p, const std::string& q) {
        const Fact fact{name, p == q ? p : p + "  →  " + q, y > x + 1e-9 ? 1 : y < x - 1e-9 ? -1 : 0};
        draw_fact(view_, Focus::name("EffetLigne", i), f.rides ? &fact : nullptr);
    };
    line(0, "Vitesse", old.speed, then.speed, "× " + fine(old.speed), "× " + fine(then.speed));
    line(1, "Souffle", old.breath, then.breath, tenth(old.breath) + "\u00A0s", tenth(then.breath) + "\u00A0s");
    line(2, "Bagages", old.cargo, then.cargo, number(old.cargo), number(then.cargo));
    line(3, "Sang-froid", old.calm, then.calm, "+" + percent(old.calm), "+" + percent(then.calm));
    view_.shown("Mue_Compagnon", !f.rides);
    if (!f.rides) view_.text("Mue_Compagnon", "Un compagnon ne se monte pas : sa mue change son allure, sans rien ajouter au voyage.");
    const int level = book_.evolve_level(a, shape_);
    const double trust = book_.life(a, now()).gauges[kTrust];
    const bool grown = book_.adult(a, now()), past = is >= 0 && is / 2 == shape_ / 2 && shape_ <= is;   // franchie : plus rien à réunir
    view_.text("Mue_Conditions", !past ? "Pour muer" : shape_ == is ? up(he(a)) + " porte cette forme." : up(he(a)) + " a dépassé cette forme.");
    for (int i = 0; i < 4; ++i) view_.shown(Focus::name("Condition", i), !past);
    draw_check("Condition_00", grown, grown ? "Adulte" : "Encore trop jeune");
    draw_check("Condition_01", book_.level(a) >= level, "Niveau\u00A0" + number(level) + (a.ancestral == shape_ / 2 ? " grâce à ses parents" : "") + ", " + he(a) + " a " + number(book_.level(a)));
    draw_check("Condition_02", trust >= r.evolve_trust, "Confiance " + number(int(r.evolve_trust)) + ", " + he(a) + " a " + number(int(trust)));
    draw_check("Condition_03", book_.held(form.item) > 0, catalog_.item(form.item).name + ", " + number(book_.held(form.item)) + " dans ton sac");
    const Offer o = molt();
    draw_button(view_, "Muer_00", shape_ == is ? "Forme actuelle" : o.name, why(o).empty(), lit("Muer", 0));
    const std::string bare = book_.why("animal.revert", {a.id}, now());
    draw_button(view_, "Peau_00", "Lui rendre sa première peau", bare.empty(), lit("Peau", 0));
    view_.text("Retour_Texte", bare.empty() ? "Perd sa forme, garde son niveau." : bare);
}

void Mounts::draw_couple(const Beast& a) {
    const auto pair = couple();
    const Beast *m = pair[0], *d = pair[1];
    const HerdRules& r = book_.rules;
    for (int i = 0; i < 2; ++i) {
        const std::string w = Focus::name("Parent", i);
        const Beast* b = pair[size_t(i)];
        draw_back("Parent", i, false);
        view_.shown(w + "_Connu", b != nullptr); view_.shown(w + "_Inconnu", b == nullptr); view_.shown(w + "_Robe", b != nullptr);
        view_.text(w + "_Nom", !b ? (i ? "Choisir un père" : "Choisir une mère") : b->name.empty() ? "Sans nom" : b->name);
        view_.text(w + "_Maitre", !b ? "" : b->master.empty() ? (b->guild ? "à la guilde" : "à toi") : b->master + ", " + gold(b->stud));
        view_.text(w + "_Rang", !b ? "Personne de cette espèce" : "niveau\u00A0" + number(book_.level(*b)) + ", " + rank(b->generation));
        if (!b) continue;
        view_.image(w + "_Portrait", "Animaux/" + b->family);
        draw_robe(w, b->family, b->coat);
        view_.text(w + "_RobeNom", book_.robe(*b));
    }
    const double kin = m && d ? book_.kinship(m->id, d->id) : 0;
    view_.text("Parente", m && d ? "Parenté " + percent(kin) : "Parenté");
    view_.text("Parente_Texte", !m || !d ? "" : kin <= 0 ? "Aucun ancêtre commun" : kin > r.kinship_max ? "Trop proches parents" : "Leurs petits y perdent un peu");
    static constexpr const char* names[3] = {"Adulte, niveau ", "Portées données", "Prêt à recommencer"};
    for (int i = 0; i < kChecks; ++i) {
        const std::string w = Focus::name("Regle", i);
        view_.text(w + "_Nom", i == 0 ? names[0] + number(r.breed_level) : i < 3 ? names[i] : r.gauges[size_t(i - 3)].name + ", dès " + number(int(r.gauges[size_t(i - 3)].need)));
        for (int j = 0; j < 2; ++j) {
            const std::string who = w + (j ? "_Pere" : "_Mere");
            const Cell c = pair[size_t(j)] ? judge(*pair[size_t(j)], i) : Cell{"", false};
            view_.shown(who + "Ok", pair[size_t(j)] != nullptr);
            view_.image(who + "Ok", c.ok ? "UI/ICO_Coche" : "UI/ICO_Cadenas");
            view_.text(who, c.text); view_.style(who, c.ok ? "Bon" : "Mauvais");
        }
    }
    const bool paid = d && !d->master.empty();
    const Place* pen = m && !m->pen.empty() ? book_.place(m->pen) : nullptr;
    draw_check("Commun_00", pen && pen->open && (paid || (d && d->pen == m->pen)), !m ? "La mère vivra la portée dans un enclos" : !pen ? "La mère doit être dans un enclos" : !pen->open ? "Ton rang ne t’ouvre plus cet enclos" : paid ? "La mère est dans un enclos" : d && d->pen == m->pen ? "Ils partagent le même enclos" : "Ils doivent partager un enclos", m);
    draw_check("Commun_01", m && d && kin <= r.kinship_max, (m && d ? "Parenté " + percent(kin) + ", au plus " : "Parenté d’au plus ") + percent(r.kinship_max), m && d);
    const long long cost = r.fee + (paid ? d->stud : 0);
    draw_check("Commun_02", book_.gold >= cost, (paid ? gold(cost) + " : portée " + number(r.fee) + ", saillie " + number(d->stud) : gold(cost) + " pour la portée") + ", tu as " + number(book_.gold));
    const bool waits = m && m->due >= 0;
    const Place* nest = waits ? book_.place(book_.home(*m)) : pen;                   // une mère qui attend peut mettre bas à l'écurie, jamais au relais
    if (nest && nest->relay()) nest = nullptr;
    const int size = book_.family(a).places, free = nest ? std::max(0, nest->places - nest->used) : 0;
    draw_check("Commun_03", nest && free >= size, waits && !nest ? "À naître : d’abord une place à la mère" : "À naître : " + plural(size, "place", "places") + " par petit" + (nest ? ", " + number(free) + (free > 1 ? " libres" : " libre") : " dans l’enclos de la mère"), m);

    view_.shown("Chances", m && d && !waits);
    view_.shown("Naissance", waits || !m || !d);
    view_.shown("Naissance_Temps", waits);
    if (waits) {
        const double span = book_.family(*m).gestation, left = std::max(0.0, m->due - now());
        view_.text("Naissance_Titre", left > 0 ? up(call(*m)) + " attend un petit" : "La naissance n’attend que toi");
        view_.value("Naissance_Barre", span > 0 ? 1 - left / span : 1);
        view_.text("Naissance_Texte", (left > 0 ? "Encore " + hours(left) + ". " : "") + (!nest ? "Rien ne naît au relais : fais d’abord une place à la mère. " : "Il faudra " + plural(size, "place libre", "places libres") + " par petit " + (nest->bare() ? "à l’écurie" : "dans son enclos") + ", " + (free > 0 ? "il en reste " + number(free) : "il n’en reste aucune") + ". ") + "Rien ne presse : une naissance attend sans rien perdre.");
    } else if (m && d) draw_chances(*m, *d);
    else {
        view_.text("Naissance_Titre", m ? "Il manque un père" : "Il manque une mère");
        view_.text("Naissance_Texte", m ? "Apprivoise un mâle de cette espèce, achète-le au marché, ou attends qu’un éleveur propose le sien." : "Apprivoise une femelle de cette espèce ou achète-la au marché.");
    }
    const Offer o = mating(m, d);
    const std::string reason = why(o), whose = m && m->guild ? "à la guilde" : "à toi";         // ils ont le maître de leur mère
    draw_button(view_, "Couple_00", o.name, reason.empty(), lit("Couple", 0));
    view_.text("Couple_Texte", !reason.empty() ? reason + "." : waits ? "Les petits restent auprès de leur mère et sont " + whose + "." : "Chacun y laisse " + toll() + " et une de ses portées. Les petits sont " + whose + ".");
}

void Mounts::draw_chances(const Beast& m, const Beast& d) {
    const HerdRules& r = book_.rules;
    const Family& f = book_.family(m);
    const auto odds = book_.odds(m, d, pollen_);
    std::array<int, kRobes> order{};
    for (int i = 0; i < kRobes; ++i) order[size_t(i)] = i;
    std::stable_sort(order.begin(), order.end(), [&](int x, int y) { return odds[size_t(x)] > odds[size_t(y)] + 1e-12; });
    std::set<int> owned;
    for (auto& b : book_.beasts) if (b.family == m.family) owned.insert(HerdBook::robe_index(b.coat[0], b.coat[1]));
    auto parent_has = [&](int strain) { return m.coat[0] == strain || m.coat[1] == strain || d.coat[0] == strain || d.coat[1] == strain; };
    int possible = 0, awake = 0;
    const Zone& z = focus_.zone("Robe");
    int shown = z.at;                                            // la robe détaillée dessous : celle qu'on survole, sinon la choisie
    for (int i = 0; i < kRobes; ++i) if (hovered(Focus::name("Robe", i))) shown = i;
    for (int i = 0; i < kRobes; ++i) {
        const int robe = order[size_t(i)];
        const double p = odds[size_t(robe)];
        const Coat coat = HerdBook::robe_coat(robe);
        const std::string w = Focus::name("Robe", i);
        possible += p > 0; awake += p > 0 && !(parent_has(coat[0]) && parent_has(coat[1]));
        draw_back("Robe", i, i == shown);
        draw_robe(w, m.family, coat);
        view_.shown(w + "_Marque", owned.count(robe) > 0);
        view_.text(w + "_Chance", p <= 0 ? "—" : p < .0005 ? "< 0,1\u00A0%" : tenth(p * 100) + "\u00A0%");
        view_.style(w + "_Chance", p <= 0 ? "Nulle" : parent_has(coat[0]) && parent_has(coat[1]) ? "Possible" : "Eveil");
    }
    const int robe = order[size_t(shown)];
    const double p = odds[size_t(robe)];
    const Coat coat = HerdBook::robe_coat(robe);
    view_.text("Robes_Compte", plural(possible, "possible", "possibles") + ", tu en as " + number(static_cast<long long>(owned.size())) + " sur " + number(kRobes));
    view_.text("Robe_Texte", HerdBook::robe(f, coat) + " : " + (p <= 0 ? "impossible avec ces parents" : percent(p) + (parent_has(coat[0]) && parent_has(coat[1]) ? "" : ", par éveil d’une souche")) + (owned.count(robe) ? ". Tu l’as déjà." : "."));
    std::string middle;
    for (int k = 0; k < kAptitudes; ++k) {
        const auto &x = m.genes[size_t(k)], &y = d.genes[size_t(k)];
        middle += (middle.empty() ? "" : ", ") + lower(r.aptitudes[size_t(k)].name) + " " + tenth(double(x[0] + x[1] + y[0] + y[1]) / 4);
    }
    const double kin = book_.kinship(m.id, d.id);
    view_.text("Heritage", "En moyenne : " + middle + ".");
    std::string text = "Gestation " + hours(f.gestation) + ", jumeaux " + percent(r.twins) + ".";
    if (!m.marks.empty() || !d.marks.empty()) text += " Chaque empreinte passe à " + percent(r.inherit) + ".";
    if (kin > 0) text += " Parenté : aptitudes réduites de " + percent(kin) + ".";
    view_.text("Portee", text);
    const long long held = book_.held(r.pollen);
    view_.style("Pollen_00_Case", pollen_ ? "Oui" : "Non");
    view_.text("Pollen_00_Texte", catalog_.item(r.pollen).name + " : " + (awake ? "éveils " + number(std::llround(r.pollen_mult)) + " fois plus probables" : "aucun éveil possible ici") + " (" + number(held) + " dans ton sac)");
    view_.style("Pollen_00_Texte", !held ? "Eteint" : lit("Pollen", 0) ? "Vif" : "Normal");
}

void Mounts::draw_kin(const std::string& w, const std::string& role, const std::string& id) {
    const auto it = book_.kin.find(id);
    const Kin* k = it == book_.kin.end() ? nullptr : &it->second;
    const bool known = k && k->known;
    view_.shown(w + "_Connu", known); view_.shown(w + "_Inconnu", !known); view_.shown(w + "_Robe", known);
    view_.text(w + "_Role", role);
    view_.text(w + "_Nom", known ? (k->name.empty() ? "Sans nom" : k->name) : id.empty() ? "Lignée sauvage" : "Retourné à la nature");
    if (!known) return;
    view_.image(w + "_Portrait", "Animaux/" + k->family);
    draw_robe(w, k->family, k->coat);
    view_.text(w + "_RobeNom", HerdBook::robe(book_.rules.family(k->family), k->coat));
}

void Mounts::draw_lineage(const Beast& a) {
    const HerdRules& r = book_.rules;
    draw_back("Soi", 0, false);
    draw_kin("Soi_00", a.female ? "Elle" : "Lui", a.id);
    for (int i = 0; i < 2; ++i) { draw_back("Aine", i, false); draw_kin(Focus::name("Aine", i), i ? "Père" : "Mère", ancestor("Aine", i)); }
    for (int i = 0; i < kElders; ++i) { draw_back("Aieul", i, false); draw_kin(Focus::name("Aieul", i), kRoles[i], ancestor("Aieul", i)); }
    view_.text("Soi_Titre", "Choisis un parent pour remonter plus loin. Le registre compare " + number(r.depth) + " générations avant d’accepter un couple.");
    view_.text("Lignee_Rang", up(rank(a.generation)) + (a.inbreeding > 0 ? ". Ses parents sont liés à " + percent(a.inbreeding) + ", ses aptitudes baissent d’autant" : ", sans parenté entre ses parents") + ". " +
               number(a.litters) + (a.litters > 1 ? " portées" : " portée") + " sur " + number(book_.family(a).litters) + " au plus.");
    std::string marks;
    for (auto& [id, lived] : a.marks) marks += (marks.empty() ? "" : " ") + r.marks.at(id).name + (lived ? ". " : ", héritée. ") + r.marks.at(id).text;
    view_.text("Lignee_Marques", marks.empty() ? "Aucune. Un souvenir vécu avec toi en laisse une, et elle peut passer à ses petits." : marks);
    std::string young;
    for (auto& b : book_.beasts) if (b.mother == a.id || b.father == a.id) { young += (young.empty() ? "" : ", ") + (b.name.empty() ? "un petit sans nom" : b.name); }
    view_.text("Lignee_Petits", young.empty() ? "Aucun petit chez toi pour l’instant." : "Chez toi : " + young + ".");
}

void Mounts::draw_pen(const Place& p) {
    const HerdRules& r = book_.rules;
    const bool stable = p.bare(), relay = p.relay();              // stable : l'écurie, ou le relais où le temps s'arrête
    view_.text("Enclos_Nom", p.name);
    view_.text("Enclos_Genre", relay ? "Le temps s’y arrête" : stable ? "Ouverte à tous, sans frais" : p.kind + (p.guild ? ", à la guilde" : ""));
    view_.text("Enclos_Places", relay ? plural(p.used, "animal t’attend", "animaux t’attendent") : plural(p.used, "place prise", "places prises") + " sur " + number(p.places));
    view_.shown("Enclos_Jauge", !relay);                          // le relais n'a pas de places comptées
    view_.value("Enclos_Barre", p.places > 0 ? double(p.used) / p.places : 0);
    std::vector<const PenThing*> live;
    for (auto& t : p.things) if (book_.left(p, t, now()) > 0) live.push_back(&t);
    for (int i = 0; i < kGauges; ++i) {
        const GaugeRule& g = r.gauges[size_t(i)];
        const double nature = relay ? 0 : g.per_h * (i == kRest && stable ? r.stable_rest : 1);
        double things = 0;
        for (auto* t : live) if (auto it = r.objects.find(t->item); it != r.objects.end() && it->second.gauge == i) things += it->second.per_h;
        const std::string w = Focus::name("Bilan", i);
        auto cell = [&](const char* name, double v) { view_.text(w + name, std::fabs(v) < .005 ? "0" : change(v)); view_.style(w + name, v > .005 ? "Plus" : v < -.005 ? "Moins" : "Egal"); };
        view_.text(w + "_Nom", g.name);
        cell("_Nature", nature); cell("_Objets", things); cell("_Total", nature + things);
    }
    view_.text("Enclos_Texte", relay ? "Un animal sans place attend ici, sans rien perdre ni gagner. Tant qu’il attend, tu ne peux ni t’en occuper, ni en accueillir un autre."
                                      : stable ? "À l’écurie, un animal se repose à " + percent(r.stable_rest) + " de sa vitesse, ne donne aucune récolte et ne peut pas concevoir de petit. Seul un enclos le permet."
                                      : "Pareil pour chaque animal du lieu. Un enclos vide n’use pas ses objets. La confiance vient surtout de tes soins.");
    std::array<std::string, kWaits> lists;
    auto add = [&](int i, const Beast& b, const std::string& more = "") { lists[size_t(i)] += (lists[size_t(i)].empty() ? "" : ", ") + (b.name.empty() ? "Sans nom" : b.name) + more; };
    for (auto& b : book_.beasts) {
        if (book_.home(b) != p.id || !b.listed.empty()) continue;
        const Life l = book_.life(b, now());
        if (l.product + 1e-9 >= 1) add(0, b);
        if (l.gauges[kSatiety] < r.hungry) add(1, b);
        if (b.due >= 0) add(2, b, now() >= b.due ? ", c’est l’heure" : ", " + hours(b.due - now()));
        bool ready = !stable;
        for (int i = 0; ready && i < kChecks; ++i) ready = judge(b, i).ok;
        if (ready) add(3, b);
    }
    static constexpr const char* waits[kWaits] = {"À récolter", "Ont faim", "Vont naître", "Prêts pour un petit"};
    for (int i = 0; i < kWaits; ++i) {
        const std::string w = Focus::name("Attend", i), &who = lists[size_t(i)];
        view_.text(w + "_Nom", waits[i]);
        view_.text(w + "_Texte", !who.empty() ? who : relay && i != 2 ? "une fois à sa place" : stable && (i == 0 || i == 3) ? "seulement dans un enclos" : i == 2 ? "aucun petit" : "personne");
        view_.style(w + "_Texte", who.empty() ? "Vide" : "Plein");
    }
    view_.text("Objets_Titre", stable ? "Objets" : "Objets posés, " + number(static_cast<long long>(live.size())) + " sur " + number(p.objects));
    const Zone& z = focus_.zone("Objet");
    for (int i = 0; i < kThings; ++i) {
        const std::string w = Focus::name("Objet", i), k = Focus::name("Tient", i);
        const PenThing* t = i < int(live.size()) ? live[size_t(i)] : nullptr;
        view_.shown(w, i < p.objects); view_.shown(k, i < p.objects && t);
        if (i >= p.objects) continue;
        Tile tile;
        if (t) tile.item = t->item;
        tile.chosen = i == z.at; tile.lit = lit("Objet", i);
        draw_tile(view_, w, catalog_, tile);
        if (!t) continue;
        const double left = book_.left(p, *t, now());
        view_.value(k + "_Barre", left / std::max(1.0, r.objects.at(t->item).life));
        view_.text(k + "_Texte", hours(left));
    }
    view_.shown("Objets_Vide", stable);
    if (stable) view_.text("Objets_Vide", std::string(relay ? "Rien ne se pose au relais." : "Rien ne se pose à l’écurie.") + " Dans un enclos à toi, une mangeoire, un abri, un parcours ou un carillon travaillent pour tes animaux.");
    const PenThing* t = !stable && z.at < int(live.size()) ? live[size_t(z.at)] : nullptr;
    view_.shown("Objet_Fiche", !stable);
    if (!stable) {
        view_.place("Objet_Fiche", 506, 60 + 116 * ((std::min(kThings, p.objects) + 3) / 4));   // juste sous la dernière rangée de cases
        view_.text("Objet_Nom", t ? catalog_.item(t->item).name : "Place libre");
        const PenObject& rule = t ? r.objects.at(t->item) : PenObject();
        view_.text("Objet_Texte", t ? r.gauges[size_t(rule.gauge)].name + " " + change(rule.per_h) + " par h pour chaque animal, encore " + hours(book_.left(p, *t, now())) + "." : "Un objet posé ici servira à tous les animaux du lieu.");
    }
    const bool full = int(live.size()) >= p.objects;
    draw_button(view_, "Poser_00", stable ? "Voir tes domaines" : !p.open ? "Ton rang ne le permet plus" : full ? "Plus de place pour un objet" : "Poser un objet", stable || (p.open && !full), lit("Poser", 0));
}

void Mounts::draw_choices() {
    const bool open = pick_ != Pick::None, name = pick_ == Pick::Name;
    view_.shown("Choisir", open);
    if (!open) return;
    const Beast* a = beast();
    std::string title, text, none;
    if (a && pick_ != Pick::Thing) switch (pick_) {
        case Pick::Food: title = "Nourrir " + call(*a); text = book_.rules.gauges[kSatiety].name + " " + number(int(book_.life(*a, now()).gauges[kSatiety])) + " sur 100. Voici tout ce qu’" + he(*a) + " mange."; break;
        case Pick::Gear: title = kPieces[slot_].title; text = "Son niveau : " + number(book_.level(*a)) + ". L’ancienne pièce revient dans ton sac."; none = kPieces[slot_].none; break;
        case Pick::Skin: title = kPieces[kGear].title; text = "Une apparence se voit, sans rien changer à ses capacités."; none = kPieces[kGear].none; break;
        case Pick::Move: title = "Où emmener " + call(*a) + "\u00A0?"; text = up(he(*a)) + " occupe " + plural(book_.family(*a).places, "place", "places") + ". Aujourd’hui : " + where(book_.home(*a)) + "."; none = "Tu n’as pas encore d’enclos. L’écran des domaines en propose."; break;
        case Pick::Stud: title = "La saillie " + of(call(*a)); text = "Proposée aux éleveurs du serveur à " + gold(a->stud) + "."; break;
        case Pick::Mother: title = "Choisir la mère"; text = a->female ? "Toutes tes femelles." : "Tes femelles de cette espèce."; none = "Tu n’as aucune femelle de cette espèce."; break;
        case Pick::Father: title = "Choisir le père"; text = a->female ? "Tes mâles de cette espèce, et ceux que d’autres proposent." : "Tous tes mâles."; none = "Aucun mâle de cette espèce, ni chez toi ni proposé par un éleveur."; break;
        case Pick::Name: title = "Nommer " + call(*a); text = "De " + number(book_.rules.name_low) + " à " + number(book_.rules.name_high) + " signes : lettres d’un seul alphabet, chiffres, espaces, tirets ou apostrophes."; break;
        default: break;
    }
    if (pick_ == Pick::Thing) { title = "Que poser ici\u00A0?"; text = "Il sert à tout le lieu et ne se reprend pas."; }
    view_.text("Choisir_Titre", title); view_.text("Choisir_Texte", text);
    view_.shown("Renommer", name);
    if (name) {
        view_.typed("Nouveau_Nom", name_);
        const size_t n = letters(trim(name_));
        draw_button(view_, "Nommer_00", "Lui donner ce nom", n >= size_t(book_.rules.name_low) && n <= size_t(book_.rules.name_high), lit("Nommer", 0));
    }
    const Zone& z = focus_.zone("Choix");
    for (int i = 0; i < kChoices; ++i) {
        const std::string w = Focus::name("Choix", i);
        view_.shown(w, z.holds(i));
        if (!z.holds(i)) continue;
        const std::string& id = options_[size_t(z.index(i))];
        const Offer o = option(id);
        const std::string reason = o.beast ? o.why : why(o);
        draw_back("Choix", i, false);
        view_.shown(w + "_Objet", !o.beast); view_.shown(w + "_Bete", o.beast != nullptr);
        if (o.beast) { view_.image(w + "_Portrait", o.icon); draw_robe(w, o.beast->family, o.beast->coat); }
        else view_.image(w + "_Icone", o.icon);
        view_.text(w + "_Nom", o.name); view_.style(w + "_Nom", reason.empty() || o.beast ? "Normal" : "Eteint");
        // Un objet absent du sac montre quand même son effet : c'est ce qui donne envie de l'obtenir.
        const bool lacks = !o.beast && !reason.empty() && reason == book_.missing(id);
        view_.text(w + "_Detail", o.beast || reason.empty() ? o.detail : lacks ? o.detail + ". Aucun dans ton sac" : reason);
        view_.style(w + "_Detail", reason.empty() || lacks ? "Normal" : "Alerte");
        view_.text(w + "_Compte", o.count); view_.style(w + "_Compte", lacks ? "Alerte" : "Normal");
    }
    draw_rail(view_, z, "Barre", kChoicesRun);
    const bool empty = options_.empty() && !name;
    view_.shown("Choix_Vide", empty);
    if (empty) view_.text("Choix_Vide", none);
    draw_button(view_, "Fermer_Choix", "Revenir", true, hovered("Fermer_Choix"));
}

void Mounts::draw_page() {
    static constexpr const char* names[kTabs] = {"PageAnimal", "PageMue", "PageCouple", "PageLignee", "PageEnclos"};
    const Beast* a = beast();
    const Place* p = place();
    const int at = page();
    const bool some = !rows_.empty() && (at == kPen ? p != nullptr : a != nullptr);
    for (int i = 0; i < kTabs; ++i) view_.shown(names[i], some && i == at);
    view_.shown("Page_Vide", !some);
    if (!some) { view_.text("Page_Vide", search_.empty() ? "Rien à montrer ici pour l’instant." : "Efface la recherche pour retrouver tes animaux."); return; }
    if (at == kAnimal) draw_animal(*a);
    else if (at == kMolt) draw_molt(*a);
    else if (at == kCouple) draw_couple(*a);
    else if (at == kLineage) draw_lineage(*a);
    else draw_pen(*p);
}

void Mounts::settle() {
    // Un groupe qui réapparaît reprend son choix, que Focus oublie quand il se vide.
    auto size = [&](const char* id, int count, int at = 0) {
        const bool back = !focus_.zone(id).count && count;
        focus_.resize(id, count);
        if (back) { focus_.zone(id).at = std::min(at, count - 1); focus_.reveal(id); }
    };
    const Beast* a = beast();
    const Place* p = place();
    const int at = rows_.empty() ? -1 : page();
    const auto [m, d] = couple();
    const bool chances = at == kCouple && m && d && m->due < 0;
    size("Harnais", at == kAnimal && a ? kHarness : 0); size("Geste", at == kAnimal && a ? kGestures : 0);
    size("Forme", at == kMolt ? kForms : 0, shape_); size("Peau", at == kMolt); size("Muer", at == kMolt);
    size("Parent", at == kCouple ? 2 : 0); size("Robe", chances ? kRobes : 0); size("Pollen", chances); size("Couple", at == kCouple);
    size("Soi", at == kLineage); size("Aine", at == kLineage ? 2 : 0); size("Aieul", at == kLineage ? kElders : 0);
    size("Objet", at == kPen && p ? std::min(kThings, p->objects) : 0); size("Poser", at == kPen && p);
    size("Choix", int(options_.size())); size("Nommer", pick_ == Pick::Name);
}

void Mounts::draw_help() {
    const std::string& z = focus_.current();
    std::vector<std::pair<Act, std::string>> help;
    if (pick_ != Pick::None) {
        help.push_back({Act::Accept, pick_ == Pick::Name ? "Donner ce nom" : pick_ == Pick::Food ? "Donner" : "Choisir"});
        help.push_back({Act::Back, "Revenir"});
        draw_hints(help);
        return;
    }
    const auto [m, d] = couple();
    const std::string verb = z == "Ligne" ? "Voir" : z == "Geste" ? kGestureRows[focus_.zone("Geste").at].name : z == "Harnais" || z == "Parent" ? "Changer" : z == "Forme" ? "Viser cette forme" : z == "Muer" ? "Faire muer"
                           : z == "Peau" ? "Première peau" : z == "Pollen" ? "Avec ou sans pollen" : z == "Couple" ? (m && m->due >= 0 ? "Accueillir" : "Accoupler") : z == "Aine" || z == "Aieul" ? "Voir cet animal"
                           : z == "Objet" ? "Poser un objet" : z == "Poser" ? "Valider" : "";
    if (!verb.empty() && !rows_.empty()) help.push_back({Act::Accept, verb});
    help.push_back({Act::NextTab, "Page suivante"});
    if (z != "Ligne" && !who_.empty()) help.push_back({Act::PageDown, "Animal suivant"});
    help.push_back({Act::Alt1, "Trier"});
    help.push_back({Act::Alt2, "Chercher"});
    help.push_back({Act::Back, search_.empty() ? "Fermer" : "Effacer"});
    draw_hints(help);
}

void Mounts::draw() {
    view_.text("Bourse_Or", number(book_.gold));
    view_.typed("Recherche", search_);
    view_.text("Trier_Texte", kSorts[int(sort_)]);
    view_.style("Trier_Fond", hovered("Trier") ? "Vif" : "Normal");
    for (int i = 0; i < kTabs; ++i) draw_tab(view_, Focus::name("Onglet", i), kPages[i].name, kPages[i].icon, i == page(), hovered(Focus::name("Onglet", i)));
    draw_rows();
    draw_page();
    draw_choices();
    draw_help();
}

void Mounts::tick() {                                            // jauges, gestation, récolte et usure ; la liste garde son ordre
    draw_rows();
    draw_page();
    draw_choices();
}

}  // namespace aelyra::ui
