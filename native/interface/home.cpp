#include "home.h"

#include <algorithm>
#include <cmath>

namespace aelyra::ui {

namespace {

enum { kFurniture, kDecor, kTrophies, kBuilding, kStore };
struct TabInfo { const char *name, *icon, *empty; };
constexpr TabInfo kTabList[Home::kTabs] = {
    {"Mobilier", "UI/ICO_Fauteuil", "Aucun grand meuble. Les artisans et les marchés en vendent."},
    {"Décoration", "UI/ICO_Vase", "Aucune décoration à poser."},
    {"Trophées", "UI/ICO_Coupe", "Aucun trophée. Les quêtes en donnent."},
    {"Architecture", "UI/ICO_Portique", "Aucune finition connue."},
    {"Inventaire", "UI/ICO_SacOrne", "Rien à poser dans ton sac."},
};
enum { kUndoTool, kRedoTool, kMagnetTool, kStepTool, kViewTool, kZoomTool };
constexpr const char* kQuarters[] = {"de la porte", "de la gauche", "du fond", "de la droite"};
constexpr const char* kZoomNames[Home::kZooms] = {"large", "moyen", "proche"};
constexpr double kSmall = .6, kPull = .2, kAlign = .08, kNear = .35;   // mètres : petite pièce, attrait des murs, alignement, mur où s'adosser

bool trophy(const ItemInfo& item) { return !item.tradable || item.rarity == "legendary" || item.rarity == "mythic"; }   // gagné, pas acheté
bool flat(const Piece& p) { return p.d <= .2 && p.w >= 3 * p.d; }      // bannière, carte : une pièce qui s'adosse
double hold(double v, double limit) { return std::max(-limit, std::min(limit, v)); }
std::string meters(double v) {                                        // « 1,04 », sans zéro inutile
    const long long n = std::llround(v * 100);
    std::string s = number(n / 100);
    if (n % 100) { s += "," + two(int(n % 100)); if (s.back() == '0') s.pop_back(); }
    return s;
}
std::string size_of(double w, double d) { return meters(w) + " × " + meters(d) + "\u00A0m"; }
std::string gold(long long v) { return number(v) + "\u00A0or"; }
std::string listed(const std::vector<std::string>& names) {           // « a », « b » et 3 autres meubles
    std::string out;
    const size_t most = 2, more = names.size() > most ? names.size() - most : 0;
    for (size_t i = 0; i < names.size() - more; ++i) out += (i == 0 ? "" : more ? ", " : " et ") + names[i];
    return more ? out + " et " + plural(static_cast<long long>(more), "autre meuble", "autres meubles") : out;
}
void draw_line(View& view, const std::string& w, const std::string& text, bool enabled, bool lit) {   // ligne d'action : son texte pâlit aussi
    draw_button(view, w, text, enabled, lit);
    view.style(w + "_Texte", enabled ? "Normal" : "Eteint");
}
const Finish* find(const std::vector<Finish>& all, const std::string& id) {
    for (auto& f : all) if (f.id == id) return &f;
    return nullptr;
}

}  // namespace

Home::Home(const Catalog& catalog) : Board(catalog) {
    focus_.add({"Case", kCases, 1, "Outil", "", "Outil", "Geste"});
    focus_.add({"Outil", 1, kTools, "Salle", "Case", "", "Geste"});
    focus_.add({"Geste", 1, kActs, "Salle", "Valider", "Outil", ""});
    focus_.add({"Valider", 1, 1, "Geste", "Case", "Outil", ""});
    focus_.add({"Salle", kRooms, 1, "", "Case", "Outil", "Geste"});
    focus_.add({"Onglet", kTabs, 1, "", "", "", ""});
    focus_.add({"Monde", 1, 1, "", "", "", ""});
    focus_.resize("Outil", kTools);
    focus_.resize("Valider", 1);
    focus_.resize("Onglet", kTabs);
    focus_.resize("Monde", 1);
    focus_.go("Outil");
}

// ---------------------------------------------------------------- Données

const HomeRoom* Home::room() const {
    for (auto& r : home_.rooms) if (r.plan.id == room_) return &r;
    return nullptr;
}

void Home::house(const HomeState& state) {
    const bool same = state.id == home_.id;
    const std::string was = room_;
    home_ = state;
    if (!same) { room_.clear(); undo_.clear(); redo_.clear(); hand_ = Hand(); search_.clear(); notice_.clear(); dismiss(); }     // un avis ou une question d’ailleurs ne vaut pas ici
    if (!room() || !room()->built) {
        room_.clear();
        for (auto& r : home_.rooms) if (r.built) { room_ = r.plan.id; break; }
    }
    const Layout next = room() ? room()->layout : Layout();
    if (!same || room_ != was) { draft_ = next; hand_ = Hand(); torn_.clear(); asked_.reset(); }
    else if (next != saved_) blend_in(next);
    saved_ = next;
    known_ = write_layout(next);
    if (hand_.on) judge();
    pointed_ = -1;
    list();
    if (!same) focus_.go("Case", 0);
}

void Home::blend_in(const Layout& next) {
    if (next == draft_ || asked_ == next) { torn_.clear(); asked_.reset(); return; }     // son propre travail, que le serveur vient de garder
    const bool mine = changes() > 0 || hand_.on;
    const Blend now = blend(saved_, draft_, next);
    torn_.insert(now.torn.begin(), now.torn.end());
    const int kept = int(std::count_if(now.to.begin(), now.to.end(), [](int row) { return row >= 0; }));
    if (hand_.on && hand_.row >= 0) {
        int row = now.to[size_t(hand_.row)];
        if (row < 0) {                                           // l'autre a changé le meuble que l'on tient : il reste en main s'il est encore posé
            for (int i = kept; i < int(now.layout.size()) && row < 0; ++i) if (now.layout[size_t(i)].item == hand_.at.item) row = i;
            torn_.insert(hand_.at.item);
        }
        if (row < 0) hand_ = Hand(); else hand_.row = row;
    }
    for (auto& c : cases_) if (c.kind == Kind::Here && size_t(c.row) < now.to.size()) c.row = now.to[size_t(c.row)];
    draft_ = now.layout;
    for (auto* past : {&undo_, &redo_}) {                        // annuler ne défait que ses propres gestes
        Layout after = draft_;
        for (size_t i = past->size(); i-- > 0;) {
            (*past)[i] = blend(saved_, (*past)[i], next).layout;
            if ((*past)[i] == after) past->erase(past->begin() + std::ptrdiff_t(i)); else after = (*past)[i];
        }
    }
    if (!mine) return;
    notice_ = "La salle a changé : ton brouillon garde le travail de chacun.";
    if (const auto both = torn(); !both.empty()) notice_ = "Quelqu’un a aussi changé " + listed(both) + ". Ta version est gardée ici.";
}

std::vector<std::string> Home::torn() const {
    auto places = [&](const Layout& from, const std::string& item) { Layout out; for (auto& p : from) if (p.item == item) out.push_back(p); return out; };
    std::vector<std::string> out;
    for (auto& item : torn_) if (places(draft_, item) != places(saved_, item)) out.push_back("« " + catalog_.item(item).name + " »");
    return out;
}

bool Home::enter(const std::string& id) {
    const HomeRoom* next = nullptr;
    for (auto& r : home_.rooms) if (r.plan.id == id && r.built) next = &r;
    if (!next) return false;
    room_ = id;
    saved_ = draft_ = next->layout;
    known_ = write_layout(saved_);
    torn_.clear(); asked_.reset();
    undo_.clear(); redo_.clear();
    hand_ = Hand();
    pointed_ = -1; aimed_ = false;
    list();
    focus_.go("Case", 0);
    return true;
}

bool Home::feed(const std::string& what, const Json& data) {
    auto numbers = [](const Json& row, std::initializer_list<const char*> names) {
        for (const char* n : names) if (row[n].kind != Json::Number || !std::isfinite(row[n].num()) || std::fabs(row[n].num()) > 1e12) return false;
        return true;
    };
    auto counts = [&](const Json& row, const char* name) { return numbers(row, {name}) && std::fabs(row[name].num()) <= 1e6; };       // tient dans un int
    if (what == "favoris") {
        std::set<std::string> items;
        if (data.kind != Json::Array) return false;
        for (auto& i : data.items) { if (!catalog_.items.count(i.str())) return false; items.insert(i.str()); }
        favorites(items);
        refresh();
        return true;
    }
    if (data.kind != Json::Object) return false;
    if (what == "regles") {
        HomeRules r;
        for (auto& m : data["meubles"].items) {
            if (!catalog_.items.count(m["id"].str()) || !numbers(m, {"w", "d"}) || m["w"].num() <= 0 || m["d"].num() <= 0) return false;
            r.furniture[m["id"].str()] = {m["w"].num(), m["d"].num(), m["tapis"].truthy()};
        }
        for (auto [list, name] : {std::make_pair(&r.walls, "murs"), std::make_pair(&r.floors, "sols")})
            for (auto& f : data[name].items) {
                if (f["id"].str().empty() || f["nom"].str().empty() || !numbers(f, {"prix"})) return false;
                list->push_back({f["id"].str(), f["nom"].str(), f["image"].str(), static_cast<long long>(f["prix"].num())});
            }
        if (!numbers(data["porte"], {"largeur", "degagement"}) || !counts(data, "maximum") || r.furniture.empty() || r.walls.empty() || r.floors.empty()) return false;
        r.door_w = data["porte"]["largeur"].num(); r.door_clear = data["porte"]["degagement"].num(); r.most = int(data["maximum"].num());
        rules(r);
    } else if (what == "demeure") {
        HomeState s;
        s.id = data["id"].str(); s.name = data["nom"].str(); s.guild = data["guilde"].truthy();
        s.may_decorate = data["decorer"].truthy(); s.may_build = data["batir"].truthy();
        if (s.id.empty() || s.name.empty() || !numbers(data, {"or", "caisse"}) || data["salles"].items.empty() || data["salles"].items.size() > size_t(kRooms)) return false;
        s.gold = static_cast<long long>(data["or"].num()); s.chest = static_cast<long long>(data["caisse"].num());
        s.may_spend = !s.guild || data["retire"].truthy();
        if (data["reste"].kind == Json::Number) { if (!numbers(data, {"reste"})) return false; s.spare = std::max(0LL, static_cast<long long>(data["reste"].num())); }
        for (auto& row : data["salles"].items) {
            HomeRoom r;
            if (row["id"].str().empty() || row["nom"].str().empty() || !numbers(row, {"largeur", "profondeur", "prix"}) || !counts(row, "maximum") || row["largeur"].num() <= 0 || row["profondeur"].num() <= 0) return false;
            r.plan = {row["id"].str(), row["nom"].str(), row["largeur"].num(), row["profondeur"].num(), int(row["maximum"].num()), static_cast<long long>(row["prix"].num())};
            if (row["fixes"].items.size() > size_t(kFixed)) return false;
            for (auto& f : row["fixes"].items) {                            // [[« la cheminée », x, z, largeur, profondeur], …]
                if (f.items.size() != 5 || f.items[0].str().empty()) return false;
                double v[4];
                for (size_t i = 0; i < 4; ++i) { if (f.items[i + 1].kind != Json::Number) return false; v[i] = f.items[i + 1].num(); }
                for (double n : v) if (!(std::fabs(n) <= 1000)) return false;
                if (!(v[2] > 0 && v[3] > 0)) return false;
                r.plan.fixed.push_back({f.items[0].str(), v[0], v[1], v[2], v[3]});
            }
            r.built = row["batie"].truthy();
            r.walls = row["murs"].str(); r.floors = row["sols"].str();
            r.layout = read_layout(row["disposition"]);
            for (auto& p : r.layout) if (!std::isfinite(p.x) || !catalog_.items.count(p.item)) return false;
            s.rooms.push_back(r);
        }
        for (auto& [id, n] : data["sac"].fields) {
            if (!catalog_.items.count(id) || n.num(-1) < 0 || n.num() > 9e15) return false;
            s.stock[id] = static_cast<long long>(n.num());
        }
        house(s);
    } else if (what == "viser") {
        if (data.fields.empty()) aim_away();
        else if (!numbers(data, {"x", "z"}) || !counts(data, "meuble")) return false;
        else aim(data["x"].num(), data["z"].num(), int(data["meuble"].num()));
    } else if (what == "saisir") {
        if (!numbers(data, {"meuble"}) || data["meuble"].num() < 0 || data["meuble"].num() >= double(draft_.size())) return false;
        lift(int(data["meuble"].num()));
    } else if (what == "lacher") {
        release();
    } else if (what == "salle") {
        if (!enter(data["id"].str())) return false;
    } else if (what == "montrer") {
        return show(data["objet"].str());
    } else return false;
    refresh();
    return true;
}

void Home::answered(const Demand& sent, bool ok, const std::string& reason) {
    if (ok && sent.verb == "estate.room" && sent.args.size() > 1 && sent.args[0] == home_.id && !changes() && !hand_.on) enter(sent.args[1]);   // la salle neuve s'ouvre, sauf si un brouillon attend ici
    // L'aménagement accepté est celui dont partira la prochaine demande, même si le nouvel état n'est pas encore arrivé.
    if (sent.verb == "estate.furnish" && sent.args.size() > 2 && sent.args[0] == home_.id && sent.args[1] == room_) known_ = ok ? sent.args[2] : write_layout(saved_);
    Board::answered(sent, ok, reason);
}

long long Home::left(const std::string& item) const {
    const auto have = home_.stock.find(item);
    long long n = have == home_.stock.end() ? 0 : have->second;
    for (auto& p : saved_) n += p.item == item;
    for (auto& p : draft_) n -= p.item == item;
    return n - (hand_.on && hand_.row < 0 && hand_.at.item == item);
}

int Home::changes() const {
    Layout rest = saved_;
    int same = 0;
    for (auto& p : draft_) {
        const auto it = std::find(rest.begin(), rest.end(), p);
        if (it == rest.end()) continue;
        rest.erase(it);
        ++same;
    }
    return int(std::max(saved_.size(), draft_.size())) - same;
}

// ---------------------------------------------------------------- Catalogue

bool Home::belongs(const std::string& id, int tab) const {
    const auto piece = rules_.furniture.find(id);
    if (tab == kStore) return true;
    if (piece == rules_.furniture.end()) return false;
    const bool won = trophy(catalog_.item(id)), small = piece->second.rug || std::max(piece->second.w, piece->second.d) <= kSmall;
    return tab == kTrophies ? won : !won && small == (tab == kDecor);
}

Home::Pick Home::pick() const {
    const int at = focus_.zone("Case").at;
    return at >= 0 && at < int(cases_.size()) ? cases_[size_t(at)] : Pick();
}

void Home::list() {
    const Pick keep = pick();
    const std::string words = fold(search_);
    cases_.clear();
    if (tab_ == kBuilding && words.empty()) {
        for (auto& f : rules_.walls) cases_.push_back({Kind::Walls, f.id, -1});
        for (auto& f : rules_.floors) cases_.push_back({Kind::Floors, f.id, -1});
    } else {
        std::set<std::string> known;
        for (auto& [id, n] : home_.stock) if (n > 0 && (rules_.furniture.count(id) || catalog_.item(id).category == "housing")) known.insert(id);
        for (auto& p : draft_) known.insert(p.item);
        std::vector<std::string> ids;
        for (auto& id : known) if (words.empty() ? belongs(id, tab_) : contains(fold(catalog_.item(id).name + " " + catalog_.rarity(catalog_.item(id).rarity)), words)) ids.push_back(id);
        std::sort(ids.begin(), ids.end(), [&](const std::string& a, const std::string& b) {
            const bool fa = rules_.furniture.count(a) > 0, fb = rules_.furniture.count(b) > 0, la = favorites_.count(a) > 0, lb = favorites_.count(b) > 0;
            if (fa != fb) return fa;                             // ce qui ne se pose pas vient en dernier
            if (la != lb) return la;
            const std::string x = fold(catalog_.item(a).name), y = fold(catalog_.item(b).name);
            return x != y ? x < y : a < b;
        });
        for (auto& id : ids) {
            if (tab_ != kStore || !words.empty())
                for (size_t i = 0; i < draft_.size(); ++i) if (draft_[i].item == id) cases_.push_back({Kind::Here, id, int(i)});
            if (left(id) > 0) cases_.push_back({Kind::Stock, id, -1});
        }
    }
    focus_.resize("Case", int(cases_.size()));
    int same = -1;                                               // l'exemplaire choisi garde le choix ; sinon ceux du sac, sinon un autre posé
    for (size_t i = 0; i < cases_.size(); ++i) {
        const Pick& c = cases_[i];
        if (c.id != keep.id) continue;
        if (c.kind == keep.kind && c.row == keep.row) { same = int(i); break; }
        if (same < 0 || c.kind == Kind::Stock) same = int(i);
    }
    if (same < 0) { focus_.reveal("Case"); return; }
    const std::string zone = focus_.current();
    focus_.go("Case", same);
    if (zone != "Case") focus_.go(zone);
}

void Home::choose(Kind kind, const std::string& id, int row) {
    auto find = [&] {
        for (size_t i = 0; i < cases_.size(); ++i) if (cases_[i].kind == kind && cases_[i].id == id && cases_[i].row == row) return int(i);
        return -1;
    };
    int at = find();
    if (at < 0) {
        search_.clear();
        if (kind == Kind::Walls || kind == Kind::Floors) tab_ = kBuilding;
        else if (!belongs(id, tab_) || tab_ == kStore || tab_ == kBuilding) { tab_ = kStore; for (int t : {int(kFurniture), int(kDecor), int(kTrophies)}) if (belongs(id, t)) tab_ = t; }
        list();
        at = find();
    }
    if (at >= 0) focus_.go("Case", at);
}

bool Home::show(const std::string& item) {
    for (size_t i = 0; i < draft_.size(); ++i) if (draft_[i].item == item) { choose(Kind::Here, item, int(i)); refresh(); return true; }
    if (left(item) <= 0 || (!rules_.furniture.count(item) && catalog_.item(item).category != "housing")) return false;
    choose(Kind::Stock, item);
    refresh();
    return true;
}

void Home::tab(int index) {
    if (hand_.on) let_go();
    tab_ = (index + kTabs) % kTabs;
    search_.clear();
    list();
    int first = 0;                                               // les finitions s'ouvrent sur celle qui est au mur
    for (size_t i = 0; tab_ == kBuilding && room() && i < cases_.size(); ++i) if (cases_[i].kind == Kind::Walls && cases_[i].id == room()->walls) first = int(i);
    focus_.go("Case", first);
    cue("Page");
}

// ---------------------------------------------------------------- En main

std::string Home::no_right(const char* verb) const { return !home_.may_decorate ? "Tu n’as pas ce droit ici" : can(verb) ? "" : kLater; }

Layout Home::others() const {
    Layout out = draft_;
    if (hand_.on && hand_.row >= 0 && hand_.row < int(out.size())) out.erase(out.begin() + hand_.row);
    return out;
}

void Home::judge() {
    touched_.clear();
    const HomeRoom* here = room();
    if (!hand_.on || !here || hand_.row >= int(draft_.size())) { hand_.on = false; verdict_ = Verdict(); return; }
    Layout all = others();
    std::vector<int> hits;
    blocker(rules_, here->plan, all, hand_.at, &hits);
    for (int i : hits) touched_.push_back(hand_.row >= 0 && i >= hand_.row ? i + 1 : i);
    all.push_back(hand_.at);
    verdict_ = check_layout(rules_, catalog_, here->plan, all);
}

bool Home::take(int row) {
    if (row < 0 || row >= int(draft_.size())) return false;
    notice_ = no_right();
    if (!notice_.empty()) { cue("Refuser"); return true; }
    choose(Kind::Here, draft_[size_t(row)].item, row);
    hand_ = Hand{true, row, draft_[size_t(row)], 0, 0};
    judge();
    cue("Plier");
    return true;
}

bool Home::take_new(const std::string& item) {
    const HomeRoom* here = room();
    std::string why = no_right();
    if (why.empty() && !here) why = "Cette pièce n’est pas construite";
    if (why.empty() && !rules_.furniture.count(item)) why = "Ce n’est pas un meuble";
    if (why.empty() && int(draft_.size()) >= std::min(rules_.most, here->plan.most)) why = "Trop de meubles pour cette pièce";
    notice_ = why;
    if (!why.empty()) { cue("Refuser"); return false; }
    hand_ = Hand{true, -1, spot(item), 0, 0};
    judge();
    cue("Plier");
    return true;
}

bool Home::lift(int row) {
    if (hand_.on || dialog().open || !take(row) || !hand_.on) return false;
    if (aimed_) { hand_.dx = hand_.at.x - aim_.x; hand_.dz = hand_.at.z - aim_.z; }
    return true;
}

void Home::lean(Placed& p, double nx, double nz) const {
    if (flat(rules_.furniture.at(p.item))) p.yaw = round3(turned(std::atan2(-nx, nz) * 180 / 3.14159265358979323846));
}

// Première place libre, au plus près de ce que vise la souris ou du milieu de la salle. Une pièce plate cherche d'abord un mur.
Placed Home::spot(const std::string& item) const {
    const Room& r = room()->plan;
    const Layout rest = others();
    Placed best{item, 0, 0, 0};
    const Point from = aimed_ ? aim_ : Point{};
    const Piece piece = rules_.furniture.at(item);
    const Floor floor(rules_, r, rest);
    const bool walk = !piece.rug && floor.open();                           // un tapis ne gêne personne ; une salle déjà fermée se rouvre à la main
    double nearest = -1;
    auto tried = [&](Placed p) {
        const double away = std::hypot(p.x - from.x, p.z - from.z);
        if ((nearest >= 0 && away >= nearest) || !blocker(rules_, r, rest, p).empty()) return;
        if (walk) { const Box box = corners(p.x, p.z, piece.w, piece.d, p.yaw); if (!floor.open(&box)) return; }
        nearest = away; best = p;
    };
    if (flat(rules_.furniture.at(item))) {
        for (int side = 0; side < 4; ++side) {
            static constexpr int in[4][2] = {{0, -1}, {1, 0}, {-1, 0}, {0, 1}};
            Placed p{item, 0, 0, 0};
            lean(p, in[side][0], in[side][1]);
            const Point far = reach(rules_, r, p);
            const double run = in[side][0] ? far.z : far.x;
            for (double along = -std::floor(run / .25) * .25; along <= run + 1e-9; along += .25) {
                p.x = in[side][0] ? -in[side][0] * far.x : round3(along);
                p.z = in[side][1] ? -in[side][1] * far.z : round3(along);
                tried(p);
            }
        }
        if (nearest >= 0) return best;
    }
    const Point far = reach(rules_, r, best);
    for (double x = -std::floor(far.x / .25) * .25; x <= far.x + 1e-9; x += .25)
        for (double z = -std::floor(far.z / .25) * .25; z <= far.z + 1e-9; z += .25) tried({item, round3(x), round3(z), 0});
    return best;
}

void Home::aim(double x, double z, int row) {
    if (!room() || !std::isfinite(x) || !std::isfinite(z)) { aim_away(); return; }
    aimed_ = true;
    aim_ = {hold(x, 1000), hold(z, 1000)};
    pointed_ = row >= 0 && row < int(draft_.size()) ? row : -1;
    if (hand_.on && !dialog().open) follow(aim_.x, aim_.z);
}

void Home::follow(double x, double z) {
    const Room& r = room()->plan;
    Placed p = hand_.at;
    const double wx = x + hand_.dx, wz = z + hand_.dz, s = step();
    p.x = hold(wx, r.w / 2); p.z = hold(wz, r.d / 2);
    if (magnet_) {
        const double gap_x = r.w / 2 - std::fabs(p.x), gap_z = r.d / 2 - std::fabs(p.z);
        if (std::min(gap_x, gap_z) < kNear) { if (gap_x < gap_z) lean(p, p.x > 0 ? -1 : 1, 0); else lean(p, 0, p.z > 0 ? -1 : 1); }
        const Point far = reach(rules_, r, p);
        auto pull = [&](double wish, double limit, double Placed::*axis) {
            if (std::fabs(wish) > limit - kPull) return std::copysign(limit, wish);
            for (auto& o : others()) if (std::fabs(o.*axis - wish) < kAlign) return hold(o.*axis, limit);
            return hold(std::round(wish / s) * s, limit);
        };
        p.x = pull(p.x, far.x, &Placed::x);
        p.z = pull(p.z, far.z, &Placed::z);
    } else { p.x = std::round(p.x * 100) / 100; p.z = std::round(p.z * 100) / 100; }
    p.x = round3(p.x); p.z = round3(p.z);
    if (p == hand_.at) return;
    hand_.at = p;
    notice_.clear();
    judge();
}

void Home::nudge(Act direction) {
    static constexpr int right[4][2] = {{1, 0}, {0, -1}, {-1, 0}, {0, 1}}, away[4][2] = {{0, 1}, {1, 0}, {0, -1}, {-1, 0}};
    const int* way = direction == Act::Left || direction == Act::Right ? right[camera_.quarter] : away[camera_.quarter];
    const int sign = direction == Act::Right || direction == Act::Up ? 1 : -1;
    const Room& r = room()->plan;
    Placed p = hand_.at;
    const double s = step(), half = way[0] ? r.w / 2 : r.d / 2;
    double Placed::*axis = way[0] ? &Placed::x : &Placed::z;
    const int to = sign * (way[0] ? way[0] : way[1]);
    if (!magnet_) p.*axis = hold(p.*axis + to * s, half);
    else {
        const double at = p.*axis / s, next = (to > 0 ? std::floor(at + 1e-6) + 1 : std::ceil(at - 1e-6) - 1) * s;
        Point far = reach(rules_, r, p);
        if (next * to > (way[0] ? far.x : far.z)) { lean(p, way[0] ? -to : 0, way[0] ? 0 : -to); far = reach(rules_, r, p); }
        p.*axis = next;
        p.x = hold(p.x, far.x); p.z = hold(p.z, far.z);
    }
    p.x = round3(p.x); p.z = round3(p.z);
    hand_.dx = hand_.dz = 0;
    hand_.at = p;
    judge();
    cue("Survol");
}

void Home::turn(int way) {
    const Room& r = room()->plan;
    Placed p = hand_.at;
    const double by = fine_ ? 5 : 15, at = p.yaw / by;
    const Point was = reach(rules_, r, p);
    p.yaw = round3(turned((way > 0 ? std::floor(at + 1e-6) + 1 : std::ceil(at - 1e-6) - 1) * by));
    if (magnet_) {                                               // au contact d'un mur, il y reste
        const Point far = reach(rules_, r, p);
        p.x = std::fabs(p.x) > was.x - .002 ? std::copysign(far.x, p.x) : hold(p.x, far.x);
        p.z = std::fabs(p.z) > was.z - .002 ? std::copysign(far.z, p.z) : hold(p.z, far.z);
    }
    hand_.at = p;
    judge();
    cue("Survol");
}

bool Home::pose() {
    if (!hand_.on) return false;
    if (!verdict_.ok()) { cue("Refuser"); return true; }                    // la raison est déjà écrite en rouge sous le meuble
    const Placed done = verdict_.layout.back();
    Layout next = draft_;
    int row = hand_.row;
    if (row < 0) { row = int(next.size()); next.push_back(done); } else next[size_t(row)] = done;
    hand_ = Hand();
    if (next != draft_) edit_draft(std::move(next));
    choose(Kind::Here, done.item, row);
    cue("Valider");
    return true;
}

void Home::let_go() {
    const std::string item = hand_.at.item;
    const int row = hand_.row;
    hand_ = Hand();
    judge();
    choose(row < 0 ? Kind::Stock : Kind::Here, item, row);
    cue("Lacher");
}

bool Home::store() {
    const Pick it = pick();
    const int row = hand_.on ? hand_.row : it.kind == Kind::Here ? it.row : -1;
    if (row < 0) { if (hand_.on) let_go(); return hand_.on || it.kind == Kind::Stock; }
    if (const std::string right = no_right(); !right.empty()) { notice_ = right; cue("Refuser"); return true; }
    hand_ = Hand();
    judge();
    Layout next = draft_;
    next.erase(next.begin() + row);
    edit_draft(std::move(next));                                 // la liste suit l'objet jusque dans le sac
    cue("Lacher");
    return true;
}

// ---------------------------------------------------------------- Brouillon

void Home::edit_draft(Layout next) {
    undo_.push_back(draft_);
    if (undo_.size() > size_t(kHistory)) undo_.erase(undo_.begin());
    redo_.clear();
    draft_ = std::move(next);
    pointed_ = -1;
    list();
}

void Home::travel(std::vector<Layout>& from, std::vector<Layout>& to, const char* nothing) {
    if (hand_.on) { let_go(); return; }
    if (from.empty()) { notice_ = nothing; cue("Refuser"); return; }
    to.push_back(draft_);
    draft_ = from.back();
    from.pop_back();
    pointed_ = -1;
    list();
    cue("Page");
}

std::string Home::blocked() const {
    if (const std::string right = no_right(); !right.empty()) return right;
    if (!changes()) return "Rien à valider";
    for (auto& p : draft_) if (left(p.item) < 0) return "Il manque : " + catalog_.item(p.item).name;
    return room() ? check_layout(rules_, catalog_, room()->plan, draft_).reason : "Cette pièce n’est pas construite";
}

void Home::validate(const std::string& seen) {
    if (hand_.on) { pose(); return; }
    const std::string why = blocked();
    if (!why.empty()) { notice_ = why; cue("Refuser"); return; }
    const std::vector<std::string> names = torn();
    std::string both;
    for (auto& n : names) both += n;
    if (both != seen && !names.empty()) {                         // la réponse vaut pour les meubles qu'elle a nommés, pas pour un de plus
        Dialog d;
        d.tag = "valider " + both;
        d.title = "Garder ta version ?";
        d.text = "Une autre personne a changé " + listed(names) + " pendant ton aménagement. Valider remplacera sa version par la tienne.";
        d.yes = "Valider la mienne"; d.no = "Revoir"; d.danger = true;
        confirm(d);
        return;
    }
    if (ask_once("estate.furnish", {home_.id, room_, write_layout(draft_), known_}, draft_.empty() ? "C’est fait : la salle est vide."
                 : "C’est fait : " + plural(static_cast<long long>(draft_.size()), "meuble est en place.", "meubles sont en place."))) { asked_ = draft_; cue("Valider"); }
}

// ---------------------------------------------------------------- Salles et finitions

void Home::ask_style() {
    const Pick it = pick();
    const bool walls = it.kind == Kind::Walls;
    const HomeRoom* here = room();
    const auto& all = walls ? rules_.walls : rules_.floors;
    const Finish* next = find(all, it.id);
    if (!here || !next) return;
    const std::string& worn = walls ? here->walls : here->floors;
    std::string why = no_right("estate.style");
    if (why.empty() && worn == it.id) why = walls ? "Déjà sur tes murs" : "Déjà à tes pieds";
    if (why.empty() && home_.gold < next->price) why = "Or insuffisant";
    if (!why.empty()) { notice_ = why; cue("Refuser"); return; }
    const Finish* old = find(all, worn);
    const std::vector<std::string> args = {home_.id, room_, walls ? "walls" : "floors", it.id};
    if (next->price <= 0 && (!old || old->price <= 0)) { if (ask_once("estate.style", args)) cue("Valider"); return; }
    Dialog d;
    d.tag = "finition " + args[2] + " " + it.id;
    d.title = walls ? "Changer les murs ?" : "Changer le sol ?";
    d.text = "« " + next->name + " » dans « " + here->plan.name + " » : " + (next->price > 0 ? gold(next->price) + "." : "gratuit.");
    if (old && old->price > 0) d.text += " Revenir à « " + old->name + " » coûtera de nouveau " + gold(old->price) + ".";
    d.yes = next->price > 0 ? "Payer " + gold(next->price) : "Changer";
    confirm(d);
}

void Home::ask_room(int index) {
    const HomeRoom& next = home_.rooms[size_t(index)];
    if (next.plan.id == room_) return;
    if (hand_.on) let_go();
    Dialog d;
    if (next.built) {
        if (!changes()) { enter(next.plan.id); cue("Page"); return; }
        d.tag = "salle " + next.plan.id;
        d.title = "Quitter cette salle ?";
        d.text = plural(changes(), "changement n’est pas validé", "changements ne sont pas validés") + " et " + (changes() > 1 ? "seront perdus." : "sera perdu.");
        d.yes = "Abandonner"; d.no = "Rester"; d.danger = true;
    } else {
        std::string why = !home_.may_build ? "Tu n’as pas ce droit ici" : can("estate.room") ? "" : kLater;
        if (why.empty() && !home_.may_spend) why = "Ton rang ne permet pas de dépenser le trésor";
        if (why.empty() && home_.spare >= 0 && home_.spare < next.plan.price) why = "Limite de retrait du jour atteinte";
        if (why.empty() && home_.chest < next.plan.price) why = "Or insuffisant";
        if (!why.empty()) { notice_ = why; cue("Refuser"); return; }
        d.tag = "batir " + next.plan.id + " " + std::to_string(next.plan.price);      // le prix lu part avec la demande
        d.title = "Bâtir « " + next.plan.name + " » ?";
        d.text = size_of(next.plan.w, next.plan.d) + ", " + plural(next.plan.most, "meuble", "meubles") + " au plus. Prix : " + gold(next.plan.price) + (home_.guild ? ", payés par la guilde." : ".");
        d.yes = "Payer " + gold(next.plan.price);
    }
    confirm(d);
}

void Home::confirmed(const std::string& tag, long long) {
    const size_t cut = tag.find(' ');
    const std::string what = tag.substr(0, cut), rest = cut == std::string::npos ? "" : tag.substr(cut + 1);
    if (what == "quitter") { draft_ = saved_; undo_.clear(); redo_.clear(); torn_.clear(); list(); close(); }
    else if (what == "valider") validate(rest);
    else if (what == "salle") enter(rest);
    else if (what == "batir") { const size_t to = rest.find(' '); ask_once("estate.room", {home_.id, rest.substr(0, to), rest.substr(to + 1)}); }
    else if (what == "finition") { const size_t to = rest.find(' '); ask_once("estate.style", {home_.id, room_, rest.substr(0, to), rest.substr(to + 1)}); }
}

void Home::leave() {
    if (hand_.on) let_go();
    const int n = changes();
    if (!n) { close(); return; }
    Dialog d;
    d.tag = "quitter"; d.title = "Partir sans valider ?"; d.yes = "Abandonner"; d.no = "Rester"; d.danger = true;
    d.text = plural(n, "changement n’est pas validé. Il sera perdu et ta salle restera comme avant.", "changements ne sont pas validés. Ils seront perdus et ta salle restera comme avant.");
    confirm(d);
}

bool Home::back() {
    if (search_.empty()) { leave(); return true; }
    search_.clear();
    list();
    return true;
}

// ---------------------------------------------------------------- Gestes

std::vector<Home::Option> Home::options() const {
    const Pick it = pick();
    const std::string right = no_right();
    if (hand_.on) return {{Deed::Drop, hand_.row < 0 ? "Laisser dans le sac" : "Remettre où il était", "UI/ICO_Main", ""}, {Deed::Turn, "Tourner", "UI/ICO_Rotation", ""}, {Deed::Store, "Ranger", "UI/ICO_Ranger", hand_.row < 0 ? "Pas encore posé" : ""}};
    if (it.kind == Kind::Here) return {{Deed::Move, "Déplacer", "UI/ICO_Main", right}, {Deed::Turn, "Tourner", "UI/ICO_Rotation", right}, {Deed::Store, "Ranger", "UI/ICO_Ranger", right}};
    if (it.kind == Kind::Stock) {
        std::string why = right;
        if (why.empty() && !rules_.furniture.count(it.id)) why = "Ce n’est pas un meuble";
        if (why.empty() && room() && int(draft_.size()) >= std::min(rules_.most, room()->plan.most)) why = "Trop de meubles pour cette pièce";
        return {{Deed::Place, "Poser", "UI/ICO_Main", why}, {Deed::Favorite, favorites_.count(it.id) ? "Retirer des favoris" : "Mettre en favori", "UI/ICO_Etoile", can("preferer_meuble") ? "" : kLater}};
    }
    if (it.kind == Kind::Walls || it.kind == Kind::Floors) {
        const bool walls = it.kind == Kind::Walls;
        const Finish* f = find(walls ? rules_.walls : rules_.floors, it.id);
        std::string why = no_right("estate.style");
        if (why.empty() && room() && (walls ? room()->walls : room()->floors) == it.id) why = walls ? "Déjà sur tes murs" : "Déjà à tes pieds";
        if (why.empty() && f && home_.gold < f->price) why = "Or insuffisant";
        return {{Deed::Style, f && f->price > 0 ? "Choisir, " + gold(f->price) : "Choisir, gratuit", "UI/ICO_Portique", why}};
    }
    return {};
}

bool Home::perform(Deed deed) {
    const Pick it = pick();
    switch (deed) {
        case Deed::Move: return take(it.row);
        case Deed::Place: take_new(it.id); return true;
        case Deed::Drop: let_go(); return true;
        case Deed::Store: return store();
        case Deed::Style: ask_style(); return true;
        case Deed::Turn:
            if (hand_.on) { turn(-1); return true; }
            if (!take(it.row) || !hand_.on) return true;
            turn(-1);
            if (verdict_.ok()) pose();                           // sinon il reste en main, et l'écran dit ce qui gêne
            return true;
        case Deed::Favorite:
            if (!can("preferer_meuble")) { notice_ = kLater; cue("Refuser"); return true; }
            if (!favorites_.erase(it.id)) favorites_.insert(it.id);
            ask("preferer_meuble", {it.id, favorites_.count(it.id) ? "1" : "0"});
            list();
            cue("Suivre");
            return true;
    }
    return false;
}

bool Home::press(const std::string& zone, int index) {
    if (zone == "Onglet") { tab(index); return true; }
    if (zone == "Salle") { ask_room(index); return true; }
    if (zone == "Valider") { validate(); return true; }
    if (zone == "Geste") { const auto all = options(); return index < int(all.size()) && perform(all[size_t(index)].deed); }
    if (zone == "Outil") {
        if (index == kUndoTool) travel(undo_, redo_, "Aucune action à annuler");
        else if (index == kRedoTool) travel(redo_, undo_, "Aucune action à rétablir");
        else if (index == kMagnetTool) { magnet_ = !magnet_; cue("Plier"); }
        else if (index == kStepTool) { fine_ = !fine_; cue("Plier"); }
        else if (index == kViewTool) {                           // de la porte, de la gauche, du fond, de la droite, puis de haut
            if (camera_.above) camera_ = {0, camera_.zoom, false};
            else if (camera_.quarter == 3) camera_ = {0, camera_.zoom, true};
            else ++camera_.quarter;
            cue("Page");
        } else if (index == kZoomTool) { camera_.zoom = (camera_.zoom + 1) % kZooms; cue("Plier"); }
        return true;
    }
    if (zone == "Monde") {
        const Pick it = pick();
        if (hand_.on) pose();
        else if (pointed_ >= 0 && it.kind == Kind::Here && it.row == pointed_) lift(pointed_);
        else if (pointed_ >= 0) { choose(Kind::Here, draft_[size_t(pointed_)].item, pointed_); cue("Survol"); }
        if (focus_.on("Monde") && !focus_.go("Case")) focus_.go("Outil");
        return true;
    }
    if (!again()) return false;                                  // un premier clic choisit, le second agit
    const auto all = options();
    return !all.empty() && perform(all[0].deed);
}

bool Home::second(const std::string& zone, int) {
    if (zone == "Monde") {
        if (hand_.on) let_go(); else if (pointed_ >= 0) lift(pointed_);
        if (focus_.on("Monde") && !focus_.go("Case")) focus_.go("Outil");
        return true;
    }
    if (zone != "Case") return false;
    const Kind kind = pick().kind;
    return kind == Kind::Here ? store() : kind == Kind::Stock && perform(Deed::Favorite);
}

void Home::look_from(int way) {
    camera_.quarter = (camera_.quarter + way + 4) % 4;
    cue("Page");
}

bool Home::key(Act a) {
    if (hand_.on) {
        switch (a) {
            case Act::Up: case Act::Down: case Act::Left: case Act::Right: nudge(a); break;
            case Act::Accept: pose(); break;
            case Act::Back: let_go(); break;
            case Act::PrevTab: turn(1); break;
            case Act::NextTab: turn(-1); break;
            case Act::PageUp: look_from(1); break;
            case Act::PageDown: look_from(-1); break;
            case Act::Alt1: fine_ = !fine_; cue("Plier"); break;
            case Act::Alt2: magnet_ = !magnet_; cue("Plier"); break;
            case Act::Alt3: store(); break;
            default: break;
        }
        return true;
    }
    const Zone& row = focus_.zone("Case");
    switch (a) {
        case Act::NextTab: tab(tab_ + 1); return true;
        case Act::PrevTab: tab(tab_ - 1); return true;
        case Act::Alt1: validate(); return true;
        case Act::Alt2: edit("Recherche"); return true;
        case Act::Alt3: return store();
        case Act::PageUp: travel(undo_, redo_, "Aucune action à annuler"); return true;
        case Act::PageDown: travel(redo_, undo_, "Aucune action à rétablir"); return true;
        case Act::Left: case Act::Right: {                       // la rangée continue d'une planche à l'autre
            const int next = row.at + (a == Act::Right ? 1 : -1);
            if (!focus_.on("Case") || next < 0 || next >= row.count) return false;
            focus_.go("Case", next);
            cue("Survol");
            return true;
        }
        case Act::Up:
            if (!focus_.on("Case") || row.at % kCases < kCases / 2) return false;
            focus_.go("Valider");
            cue("Survol");
            return true;
        default: return false;
    }
}

bool Home::click(const std::string& widget) {
    if (widget != "Avant" && widget != "Apres") return false;
    if (!focus_.scroll("Case", widget == "Avant" ? -1 : 1)) return false;
    cue("Page");
    return true;
}

bool Home::wheel(const std::string& widget, int by) {
    if (widget != "Monde") return false;
    if (hand_.on) { turn(by); return true; }
    const int zoom = std::max(0, std::min(kZooms - 1, camera_.zoom - by));
    if (zoom == camera_.zoom) return false;
    camera_.zoom = zoom;
    return true;
}

void Home::moved(const std::string& zone, int) {
    if (zone == "Case" && hand_.on) { hand_ = Hand(); judge(); }  // choisir une autre case repose le meuble en main
}

void Home::wrote(const std::string& field, const std::string& text) {
    if (field != "Recherche") return;
    if (hand_.on) let_go();
    search_ = text;
    list();
    if (!focus_.go("Case", 0)) focus_.go("Outil");
}

std::string Home::grab(const std::string& widget) {
    std::string zone; int slot = 0;
    if (dialog().open || hand_.on || !home_.may_decorate || !Focus::parse(widget, zone, slot) || zone != "Case" || !focus_.zone(zone).holds(slot)) return "";
    const Pick& it = cases_[size_t(focus_.zone(zone).index(slot))];
    return (it.kind == Kind::Stock || it.kind == Kind::Here) && rules_.furniture.count(it.id) ? icon(it.id) : "";
}

bool Home::drop(const std::string& from, const std::string& to) {
    std::string zone; int slot = 0;
    if (grab(from).empty() || to != "Monde" || !aimed_ || !Focus::parse(from, zone, slot)) return false;
    const Pick it = cases_[size_t(focus_.zone(zone).index(slot))];
    choose(it.kind, it.id, it.row);
    if (it.kind == Kind::Here ? take(it.row) : take_new(it.id)) {
        follow(aim_.x, aim_.z);
        if (verdict_.ok()) pose();                               // sinon il reste en main, là où on l'a lâché
    }
    refresh();
    return true;
}

// ---------------------------------------------------------------- Monde

std::vector<Sight> Home::sights() const {
    std::vector<Sight> out;
    const Pick it = pick();
    auto see = [&](const Placed& p, int row, bool held) {
        const auto piece = rules_.furniture.find(p.item);
        if (piece == rules_.furniture.end()) return;
        Sight s;
        s.at = p; s.size = piece->second; s.row = row; s.held = held;
        s.chosen = held || (!hand_.on && it.kind == Kind::Here && it.row == row);
        s.possible = !held || verdict_.ok();
        s.blocks = std::find(touched_.begin(), touched_.end(), row) != touched_.end();
        s.pointed = !hand_.on && pointed_ == row;
        out.push_back(s);
    };
    for (size_t i = 0; i < draft_.size(); ++i) {
        const bool held = hand_.on && hand_.row == int(i);
        see(held ? hand_.at : draft_[i], int(i), held);
    }
    if (hand_.on && hand_.row < 0) see(hand_.at, -1, true);
    return out;
}

Surfaces Home::look() const {
    const HomeRoom* here = room();
    if (!here) return {};
    Surfaces l{here->walls, here->floors, false};
    const Pick it = pick();
    if (it.kind == Kind::Walls) l.walls = it.id;
    if (it.kind == Kind::Floors) l.floors = it.id;
    l.preview = l.walls != here->walls || l.floors != here->floors;
    return l;
}

std::string Home::scene() const {
    const HomeRoom* here = room();
    if (!here) return "";
    auto quoted = [](const std::string& s) { return "\"" + s + "\""; };
    auto flag = [](bool b) { return std::string(b ? "true" : "false"); };
    const Surfaces now = look();
    std::string out = "{\"demeure\":" + quoted(home_.id) + ",\"salle\":{\"id\":" + quoted(room_) + ",\"largeur\":" + decimal(here->plan.w) + ",\"profondeur\":" + decimal(here->plan.d) +
                      ",\"porte\":" + decimal(rules_.door_w) + ",\"degagement\":" + decimal(rules_.door_clear) + ",\"murs\":" + quoted(now.walls) + ",\"sols\":" + quoted(now.floors) + "}" +
                      ",\"vue\":{\"quart\":" + std::to_string(camera_.quarter) + ",\"haut\":" + flag(camera_.above) + ",\"zoom\":" + std::to_string(camera_.zoom) + "}" +
                      ",\"grille\":" + decimal(grid()) + ",\"meubles\":[";
    bool first = true;
    for (auto& s : sights()) {
        if (!first) out += ',';
        first = false;
        out += "{\"id\":" + quoted(s.at.item) + ",\"rang\":" + std::to_string(s.row) + ",\"x\":" + decimal(s.at.x) + ",\"z\":" + decimal(s.at.z) + ",\"cap\":" + decimal(s.at.yaw) +
               ",\"w\":" + decimal(s.size.w) + ",\"d\":" + decimal(s.size.d) + ",\"tapis\":" + flag(s.size.rug) + ",\"choisi\":" + flag(s.chosen) + ",\"tenu\":" + flag(s.held) +
               ",\"possible\":" + flag(s.possible) + ",\"gene\":" + flag(s.blocks) + ",\"vise\":" + flag(s.pointed) + "}";
    }
    return out + "]}";
}

// ---------------------------------------------------------------- Dessin

void Home::settle() {
    focus_.resize("Salle", int(home_.rooms.size()));
    focus_.resize("Geste", int(options().size()));
}

void Home::draw_rooms() {
    for (int i = 0; i < kRooms; ++i) {
        const std::string w = Focus::name("Salle", i);
        const bool on = i < int(home_.rooms.size());
        view_.shown(w, on);
        if (!on) continue;
        const HomeRoom& r = home_.rooms[size_t(i)];
        const bool here = r.plan.id == room_;
        view_.style(w + "_Fond", here ? "Choisi" : lit("Salle", i) ? "Vif" : "Normal");
        view_.text(w + "_Nom", r.plan.name);
        const long long n = static_cast<long long>(here ? draft_.size() : r.layout.size());
        view_.text(w + "_Compte", r.built ? plural(n, "meuble", "meubles") + " sur " + number(r.plan.most) : "À bâtir, " + gold(r.plan.price));
        view_.shown(w + "_Cadenas", !r.built);
    }
}

void Home::draw_tools() {
    const std::string texts[kTools] = {
        "Annuler", "Rétablir", magnet_ ? "Aimant : oui" : "Aimant : non", fine_ ? "Pas : 5\u00A0cm, 5°" : "Pas : 25\u00A0cm, 15°",
        std::string("Vue ") + (camera_.above ? "de haut" : kQuarters[camera_.quarter]), std::string("Zoom ") + kZoomNames[camera_.zoom]};
    for (int i = 0; i < kTools; ++i)
        draw_line(view_, Focus::name("Outil", i), texts[i], i == kUndoTool ? !undo_.empty() : i == kRedoTool ? !redo_.empty() : true, lit("Outil", i) && !hand_.on);
    view_.typed("Recherche", search_);
}

void Home::draw_cases() {
    for (int i = 0; i < kTabs; ++i) draw_tab(view_, Focus::name("Onglet", i), kTabList[i].name, kTabList[i].icon, search_.empty() && i == tab_, hovered(Focus::name("Onglet", i)));
    const Zone& row = focus_.zone("Case");
    const HomeRoom* here = room();
    for (int i = 0; i < kCases; ++i) {
        const std::string w = Focus::name("Case", i);
        Tile t;
        std::string name;
        if (row.holds(i)) {
            const Pick& it = cases_[size_t(row.index(i))];
            t.chosen = row.at == row.index(i);
            t.far = !focus_.on("Case") && device_ != Device::Touch;
            if (it.kind == Kind::Walls || it.kind == Kind::Floors) {
                const bool walls = it.kind == Kind::Walls;
                const Finish* f = find(walls ? rules_.walls : rules_.floors, it.id);
                if (here && (walls ? here->walls : here->floors) == it.id) t.mark = "UI/ICO_Coche";
                if (f) { name = f->name; t.image = f->image; }
            } else {
                t.item = it.id;
                t.count = it.kind == Kind::Stock ? left(it.id) : 1;
                t.dim = !rules_.furniture.count(it.id) || t.count < 1;
                t.mark = it.kind == Kind::Here ? "UI/ICO_Coche" : favorites_.count(it.id) ? "UI/ICO_Etoile" : "";
                name = catalog_.item(it.id).name;
            }
        }
        t.lit = row.holds(i) && lit("Case", i);
        draw_tile(view_, w, catalog_, t);
        view_.shown(w, !cases_.empty());                           // une liste vide laisse la place à sa phrase
        view_.text("Legende_" + two(i), name);
    }
    const int pages = row.lines();
    view_.style("Avant_Fond", row.top == 0 ? "Eteint" : hovered("Avant") ? "Vif" : "Normal");
    view_.style("Apres_Fond", row.top + 1 >= pages ? "Eteint" : hovered("Apres") ? "Vif" : "Normal");
    view_.text("Planche", pages > 1 ? number(row.top + 1) + " sur " + number(pages) : "");
    view_.shown("Case_Vide", cases_.empty());
    if (cases_.empty()) view_.text("Case_Vide", !search_.empty() ? "Rien ne porte ce nom chez toi." : tab_ == kStore && home_.guild ? "Rien à poser dans le coffre de la guilde." : kTabList[tab_].empty);
}

void Home::draw_panel() {
    const Pick it = pick();
    const HomeRoom* here = room();
    std::string name, image, icon_name = kTabList[tab_].icon, kind, state, why;
    if (hand_.on || it.kind == Kind::Here || it.kind == Kind::Stock) {
        const std::string& id = hand_.on ? hand_.at.item : it.id;
        const ItemInfo& item = catalog_.item(id);
        name = item.name; image = icon(id);
        kind = catalog_.rarity(item.rarity);
        const auto piece = rules_.furniture.find(id);
        if (piece != rules_.furniture.end()) kind += " · " + size_of(piece->second.w, piece->second.d);
        const std::string rest = number(std::max(0LL, left(id))) + (home_.guild ? " au coffre" : " dans le sac");
        if (hand_.on) state = "En main, tourné de " + number(std::llround(hand_.at.yaw)) + "°";
        else state = it.kind == Kind::Here ? "Posé ici · " + rest : rest;
        for (int t : {int(kFurniture), int(kDecor), int(kTrophies)}) if (belongs(id, t)) icon_name = kTabList[t].icon;
    } else if (it.kind != Kind::None) {
        const bool walls = it.kind == Kind::Walls;
        const Finish* f = find(walls ? rules_.walls : rules_.floors, it.id);
        if (f) { name = f->name; image = f->image; }
        kind = walls ? "Murs" : "Sol";
        if (here) kind += " de « " + here->plan.name + " »";
        state = "Tu as " + gold(home_.gold);
    }
    const auto all = options();
    if (!hand_.on) for (auto& o : all) if (!o.why.empty()) { why = o.why; break; }
    const bool full = !name.empty();
    view_.shown("Fiche", full);
    view_.shown("Fiche_Vide", !full);
    if (full) {
        view_.text("Fiche_Nom", name);
        view_.image("Fiche_Genre", icon_name);
        view_.image("Fiche_Image", image);
        view_.text("Fiche_Mesure", kind);
        view_.text("Fiche_Etat", why.empty() ? state : why);
        view_.style("Fiche_Etat", why.empty() ? "Calme" : "Alerte");
    } else view_.text("Fiche_Vide", here ? home_.name + ". " + here->plan.name + " : " + size_of(here->plan.w, here->plan.d) + "." : home_.name);
    for (int i = 0; i < kActs; ++i) {
        const std::string w = Focus::name("Geste", i);
        const bool on = i < int(all.size());
        view_.shown(w, on);
        if (!on) continue;
        view_.image(w + "_Icone", all[size_t(i)].image);
        draw_line(view_, w, all[size_t(i)].text, all[size_t(i)].why.empty(), lit("Geste", i) && !hand_.on);
    }
    const bool ready = hand_.on ? verdict_.ok() : blocked().empty();
    draw_button(view_, "Valider_00", hand_.on ? "Poser ici" : "Valider", ready, (lit("Valider", 0) && !hand_.on) || hovered("Valider_00"));
}

void Home::draw_state() {
    std::string text, look = "Libre", image = "UI/ICO_Coche";
    const Surfaces now = this->look();
    if (hand_.on) {
        text = verdict_.ok() ? "La place est libre" : verdict_.reason;
        if (!verdict_.ok()) { look = "Refus"; image = "UI/ICO_Cadenas"; }
    } else if (now.preview) { text = "Aperçu : rien n’est encore payé"; look = "Attente"; image = "UI/ICO_Portique"; }
    else if (const int n = changes()) {
        const std::string why = blocked();
        text = why.empty() ? plural(n, "changement à valider", "changements à valider") : why;
        look = why.empty() ? "Attente" : "Refus"; image = why.empty() ? "UI/ICO_Losange" : "UI/ICO_Cadenas";
    }
    const bool on = !text.empty() && notice_.empty();            // une réponse du serveur prend la même place
    view_.shown("Etat", on);
    view_.shown("Avis_Fond", !notice_.empty());
    if (!on) return;
    view_.text("Etat_Texte", text);
    view_.style("Etat_Texte", look);
    view_.image("Etat_Icone", image);
}

void Home::draw() {
    draw_rooms();
    draw_tools();
    draw_cases();
    draw_panel();
    draw_state();
    if (hand_.on) {
        draw_hints({{Act::Up, "Déplacer"}, {Act::NextTab, "Tourner"}, {Act::Alt1, fine_ ? "Grands pas" : "Petits pas"}, {Act::PageUp, "Tourner la vue"}, {Act::Accept, "Poser"}, {Act::Back, "Reposer"}});
        return;
    }
    std::vector<std::pair<Act, std::string>> help;
    const auto all = options();
    if (focus_.on("Case") && !all.empty()) help.push_back({Act::Accept, pick().kind == Kind::Walls || pick().kind == Kind::Floors ? "Choisir" : all[0].text});
    help.push_back({Act::Alt1, "Valider"});
    if (pick().kind == Kind::Here) help.push_back({Act::Alt3, "Ranger"});
    if (!undo_.empty()) help.push_back({Act::PageUp, "Annuler"});
    help.push_back({Act::NextTab, "Onglet suivant"});
    if (help.size() < 5) help.push_back({Act::Alt2, "Chercher"});
    help.push_back({Act::Back, search_.empty() ? "Quitter" : "Effacer"});
    draw_hints(help);
}

}  // namespace aelyra::ui
