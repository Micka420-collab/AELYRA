#include "atlas.h"

#include <algorithm>
#include <cmath>

namespace aelyra::ui {

namespace {

constexpr double kDeepest = 6, kWheel = 1.25, kStride = 36, kApart = 27, kTurn = 6.283185307179586, kRuler = 150;
constexpr int kDepth = 8;                                             // feuilles emboîtées, au plus
constexpr const char* kRoot = "titan_furrow";
struct KindInfo { const char *key, *name, *icon; };
constexpr KindInfo kKind[] = {
    {"quete", "Quête", "UI/Repere"}, {"groupe", "Groupe", "UI/ICO_Groupe"}, {"titan", "Titans", "UI/ICO_Titan"}, {"donjon", "Donjons", "UI/ICO_Donjon"},
    {"portail", "Arches", "UI/ICO_Arche"}, {"marche", "Marchés", "UI/ICO_Balance"}, {"terrain", "Terrains", "UI/ICO_Maison"}, {"ruine", "Ruines", "UI/ICO_Ruine"},
    {"lieu", "Lieux", "UI/ICO_Etoile"}, {"zone", "Zones", "UI/ICO_Carte"},
};
static_assert(sizeof(kKind) / sizeof(*kKind) == size_t(Spot::Count), "une ligne par sorte");
constexpr int kRank[] = {0, 1, 2, 4, 5, 6, 7, 8, 9, 3};                // ordre de la liste
constexpr int kOver[] = {3, 4, 0, 5, 6, 7, 8, 9, 10, 1};                // ce qui passe devant sur la carte ; 2 : le lieu choisi

Pt through(const Affine& m, Pt p) { return {m[0] * p.x + m[1] * p.y + m[2], m[3] * p.x + m[4] * p.y + m[5]}; }
Affine after(const Affine& b, const Affine& a) {                      // a, puis b
    return {b[0] * a[0] + b[1] * a[3], b[0] * a[1] + b[1] * a[4], b[0] * a[2] + b[1] * a[5] + b[2],
            b[3] * a[0] + b[4] * a[3], b[3] * a[1] + b[4] * a[4], b[3] * a[2] + b[4] * a[5] + b[5]};
}
double spread(const Affine& m) { return m[0] * m[4] - m[1] * m[3]; }
Affine inverse(const Affine& m) {
    const double d = spread(m);
    return {m[4] / d, -m[1] / d, (m[1] * m[5] - m[4] * m[2]) / d, -m[3] / d, m[0] / d, (m[3] * m[2] - m[0] * m[5]) / d};
}
bool sane(double v) { return std::isfinite(v) && std::fabs(v) < 1e7; }
bool sane(Pt p) { return sane(p.x) && sane(p.y); }
double clamp(double v, double low, double high) { return std::max(low, std::min(high, v)); }

int letters(const std::string& s) {
    int n = 0;
    for (char c : s) if ((static_cast<unsigned char>(c) & 0xC0) != 0x80) ++n;
    return n;
}
std::string shorten(const std::string& s, int most) {
    if (letters(s) <= most) return s;
    size_t i = 0;
    for (int n = 0; i < s.size(); ++i) if ((static_cast<unsigned char>(s[i]) & 0xC0) != 0x80 && n++ == most - 1) break;
    while (i && s[i - 1] == ' ') --i;
    return s.substr(0, i) + "…";
}
std::string metres(double m) {
    if (m < 995) { const long long n = std::llround(m / 10) * 10; return number(m < 10 ? std::llround(m) : n) + "\u00A0m"; }
    const long long tenths = std::llround(m / 100);
    return number(tenths / 10) + (tenths % 10 ? "," + std::to_string(tenths % 10) : "") + "\u00A0km";
}
std::string levels(const ZoneInfo& z) { return z.low == z.high ? number(z.low) : number(z.low) + "\u00A0à\u00A0" + number(z.high); }
std::string decimal(double v) {                                       // une décimale, toujours un point : ce texte part vers le jeu
    const long long n = std::llround(v * 10), a = n < 0 ? -n : n;
    return (n < 0 ? "-" : "") + std::to_string(a / 10) + "." + std::to_string(a % 10);
}
std::string sign_of(const Risk& r, const std::string& code) {
    return r.fight ? (r.loss ? "UI/ICO_Epee" : "UI/ICO_Coupe") : code == "safe" ? "UI/ICO_Blason" : "UI/ICO_Patte";
}
const Json& part(const Json& list, size_t i) { static const Json none; return i < list.items.size() ? list.items[i] : none; }
int whole(const Json& j) { const double v = j.num(); return v > -1e6 && v < 1e6 ? int(v) : -1; }
Pt point(const Json& j) { return {part(j, 0).num(1e9), part(j, 1).num(1e9)}; }     // une valeur absente sera refusée

}  // namespace

// ---------------------------------------------------------------- Ce que le jeu envoie

Atlas::Atlas(const Catalog& catalog) : Board(catalog) {
    kinds_.fill(true);
    focus_.add({"Carte", 1, 1, "Niveau", "", "Lieu", "Action"});
    focus_.add({"Recherche", 1, 1, "", "Filtre", "", "Niveau"});
    focus_.add({"Filtre", 3, 3, "Recherche", "Lieu", "", "Carte"});
    focus_.add({"Lieu", 1, kRows, "Filtre", "", "", "Carte"});
    focus_.add({"Niveau", kCrumbs, 1, "", "Carte", "Recherche", "Trouve"});
    focus_.add({"Trouve", 1, kFinds, "Niveau", "Action", "Carte", ""});
    focus_.add({"Action", 1, 2, "Trouve", "", "Carte", ""});
    focus_.resize("Carte", 1);
    focus_.resize("Recherche", 1);
    focus_.resize("Filtre", kKinds);
}

const Sheet* Atlas::find_sheet(const std::string& id) const {
    for (auto& s : world_.sheets) if (s.id == id) return &s;
    return nullptr;
}
const Landmark* Atlas::find(const std::string& id) const {
    if (id.empty()) return nullptr;
    for (auto& p : live_) if (p.id == id) return &p;
    for (auto& p : world_.places) if (p.id == id) return &p;
    return nullptr;
}
const Titan* Atlas::titan(const std::string& zone) const {
    for (auto& t : world_.titans) if (t.zone == zone) return &t;
    return nullptr;
}
const ZoneInfo* Atlas::zone(const std::string& id) const {
    auto it = world_.zones.find(id);
    return it == world_.zones.end() ? nullptr : &it->second;
}
const Risk* Atlas::risk(const std::string& id) const {
    const ZoneInfo* z = zone(id);
    auto it = z ? world_.risks.find(z->risk) : world_.risks.end();
    return it == world_.risks.end() ? nullptr : &it->second;
}
const MapInfo* Atlas::chart() const {
    auto it = catalog_.maps.find(sheet_);
    return it == catalog_.maps.end() || !it->second.known ? nullptr : &it->second;
}

bool Atlas::set_world(World w) {
    auto sheet = [&](const std::string& id) -> const Sheet* {
        for (auto& s : w.sheets) if (s.id == id) return &s;
        return nullptr;
    };
    if (w.sheets.empty() || !sheet(kRoot) || w.year_days < 1) return false;
    for (auto& [id, z] : w.zones) if (id.empty() || !w.risks.count(z.risk) || z.low < 1 || z.high < z.low) return false;
    for (auto& s : w.sheets) {
        if (s.id.empty() || s.name.empty() || sheet(s.id) != &s || (!s.zone.empty() && !w.zones.count(s.zone)) || !sane(s.north)) return false;
        for (double v : s.link) if (!sane(v)) return false;
        if (s.linked && std::fabs(spread(s.link)) < 1e-9) return false;
        int depth = 0;
        for (const Sheet* up = &s; !up->parent.empty(); ) if (!(up = sheet(up->parent)) || ++depth > kDepth) return false;
        if (s.titan && std::none_of(w.titans.begin(), w.titans.end(), [&](const Titan& t) { return t.zone == s.id; })) return false;
    }
    std::vector<std::string> ids;
    for (auto& p : w.places) {
        if (p.id.empty() || p.name.empty() || !sane(p.at) || (!p.sheet.empty() && !sheet(p.sheet)) || (!p.to.empty() && !sheet(p.to)) ||
            (!p.zone.empty() && !w.zones.count(p.zone)) || p.kind >= Spot::Count || p.kind == Spot::Quest || p.kind == Spot::Party) return false;
        ids.push_back(p.id);
    }
    std::sort(ids.begin(), ids.end());
    if (std::adjacent_find(ids.begin(), ids.end()) != ids.end()) return false;
    for (auto& p : w.places) if (!p.twin.empty() && !std::binary_search(ids.begin(), ids.end(), p.twin)) return false;
    for (auto& t : w.titans) {
        if (!(t.lap > 0) || !(t.step > 0) || !sane(t.lap) || !sane(t.offset) || t.trace.size() < 2 || std::fabs(double(t.trace.size()) * t.step - t.lap) > t.step / 2 || t.calls.empty()) return false;
        for (auto& p : t.trace) if (!sane(p.x) || !sane(p.y) || !sane(p.yaw)) return false;
        double last = 0;
        for (auto& c : t.calls) { if (c.name.empty() || c.from < last || c.to < c.from || c.to > t.lap) return false; last = c.to; }
    }
    for (auto& o : w.outlines) {
        if (!sheet(o.sheet) || !w.zones.count(o.zone) || o.ring.size() < 3) return false;
        for (auto& p : o.ring) if (!sane(p)) return false;
    }
    for (auto& f : w.festivals) if (!w.zones.count(f.zone) || f.from < 1 || f.to < f.from || f.to > w.year_days) return false;
    world_ = std::move(w);
    ways_.clear();
    if (!find_sheet(mark_.sheet)) { mark_ = Mark(); mark_id_.clear(); }
    if (find_sheet(sheet_)) refresh(); else home();
    return true;
}

bool Atlas::set_hero(const std::string& zone, Pt at, double yaw) {
    if (!catalog_.zones.count(zone) || !sane(at) || !sane(yaw)) return false;
    const bool moved = zone != hero_zone_ && sheet_ == hero_zone_;     // la carte ouverte est celle d'où l'on part : elle suit
    hero_zone_ = zone; hero_ = at; hero_yaw_ = yaw;
    if (moved) find_me();
    refresh();
    return true;
}
bool Atlas::set_party(std::vector<Comrade> party) {
    for (size_t i = 0; i < party.size(); ++i) {
        if (party[i].name.empty() || !catalog_.zones.count(party[i].zone) || !sane(party[i].at)) return false;
        for (size_t j = 0; j < i; ++j) if (party[j].name == party[i].name) return false;
    }
    party_ = std::move(party);
    refresh();
    return true;
}
bool Atlas::set_quest(Goal q) {
    if (!q.id.empty() && (q.title.empty() || !catalog_.zones.count(q.zone) || !sane(q.at))) return false;
    quest_ = std::move(q);
    refresh();
    return true;
}
bool Atlas::set_mark(Mark m) {
    if (!m.sheet.empty() && (!find_sheet(m.sheet) || !sane(m.at))) return false;
    mark_ = std::move(m);
    mark_id_.clear();
    refresh();
    return true;
}

void Atlas::find_me() {
    const Sheet* s = find_sheet(hero_zone_);
    open_sheet(s ? s->id : kRoot, "");
    Pt uv;
    if (s && seat(hero_zone_, hero_, uv)) { look_.zoom = 1.6; look_at(uv); }
}
void Atlas::home() {
    search_.clear();
    focus_.go("Carte");
    find_me();
    keyed_ = false;
    refresh();
}
bool Atlas::show(const std::string& zone, const std::string& quest) {
    if (!quest.empty() && quest == quest_.id) {
        settle();
        search_.clear();
        focus_.go("Carte");
        choose("quete", true);
        refresh();
        return true;
    }
    if (!find_sheet(zone)) return false;
    search_.clear();
    focus_.go("Carte");
    open_sheet(zone, "");
    refresh();
    return true;
}
bool Atlas::window(double x, double w) {
    if (!(x >= 0) || !(w >= 200) || !(x + w <= kView)) return false;
    win_x_ = x; win_w_ = w;
    hold();
    refresh();
    return true;
}

// ---------------------------------------------------------------- Géométrie

bool Atlas::titan_at(const std::string& zone, Pt& at, double& yaw) const {
    const Titan* t = titan(zone);
    if (!t) return false;
    double time = std::fmod(double(now_) + t->offset, t->lap);
    if (time < 0) time += t->lap;
    const double pos = time / t->step, k = pos - std::floor(pos);
    const size_t n = t->trace.size(), i = size_t(pos) % n;
    const Step &a = t->trace[i], &b = t->trace[(i + 1) % n];
    at = {a.x + (b.x - a.x) * k, a.y + (b.y - a.y) * k};
    yaw = a.yaw + std::remainder(b.yaw - a.yaw, kTurn) * k;
    return true;
}

// Repère d'une feuille vers celui de sa feuille mère. Faux si l'on ne connaît que son entrée.
bool Atlas::link(const Sheet& s, Affine& m) const {
    if (s.parent.empty()) return false;
    if (!s.titan) { m = s.link; return s.linked; }
    Pt p;
    double yaw = 0;
    if (!titan_at(s.id, p, yaw)) return false;
    const double c = std::cos(yaw), n = std::sin(yaw);
    m = {c, -n, p.x, n, c, p.y};
    return true;
}

// D'une feuille à l'autre par leurs liens exacts, en passant par la première feuille qui les contient toutes deux.
bool Atlas::carry(const std::string& from, const std::string& to, Affine& m) const {
    const Affine same{1, 0, 0, 0, 1, 0};
    std::vector<std::pair<const Sheet*, Affine>> climb;
    Affine up = same, step{};
    for (const Sheet* s = find_sheet(from); s; s = find_sheet(s->parent)) {
        climb.push_back({s, up});
        if (!link(*s, step)) break;
        up = after(step, up);
    }
    Affine down = same;
    for (const Sheet* s = find_sheet(to); s; s = find_sheet(s->parent)) {
        for (auto& [sheet, way] : climb) if (sheet == s) { m = after(inverse(down), way); return true; }
        if (!link(*s, step)) break;
        down = after(step, down);
    }
    return false;
}

bool Atlas::locate(std::string sheet, Pt at, const std::string& to, Pt& out, bool& exact) const {
    exact = true;
    for (int i = 0; i <= kDepth; ++i) {
        Affine m{};
        if (carry(sheet, to, m)) { out = through(m, at); return true; }
        const Sheet* s = find_sheet(sheet);
        while (s && link(*s, m)) s = find_sheet(s->parent);
        if (!s || s->parent.empty()) return false;
        const Landmark* door = nullptr;                               // l'endroit de la feuille mère qui mène à celle-ci
        for (auto& p : world_.places) if (p.sheet == s->parent && p.to == s->id) { door = &p; if (p.kind == Spot::Zone) break; }
        if (!door) return false;
        sheet = s->parent; at = place_of(*door);
        exact = false;
    }
    return false;
}

Pt Atlas::place_of(const Landmark& p) const {
    Pt at;
    double yaw = 0;
    return p.kind == Spot::Titan && titan_at(p.zone, at, yaw) ? at : p.at;
}

const Atlas::Way& Atlas::way_from(const std::string& sheet) const {
    if (ways_sheet_ != sheet_ || ways_time_ != now_) { ways_.clear(); ways_sheet_ = sheet_; ways_time_ = now_; }
    auto [it, fresh] = ways_.try_emplace(sheet);
    Way& w = it->second;
    if (!fresh) return w;
    Pt door;
    if (carry(sheet, sheet_, w.m)) w.known = w.exact = true;
    else if (locate(sheet, {}, sheet_, door, w.exact)) { w.known = true; w.m = {0, 0, door.x, 0, 0, door.y}; }
    return w;
}

bool Atlas::seat(const std::string& sheet, Pt at, Pt& uv) const {
    const MapInfo* map = chart();
    if (!map || sheet.empty()) return false;
    const Way& w = way_from(sheet);
    if (!w.known) return false;
    at = through(w.m, at);
    uv = {map->m[0] * at.x + map->m[1] * at.y + map->m[2], map->m[3] * at.x + map->m[4] * at.y + map->m[5]};
    return uv.x >= 0 && uv.x <= 1 && uv.y >= 0 && uv.y <= 1;
}

// Ce qu'une feuille montre : ses lieux, ceux des plans dessinés dans son repère, et partout la quête et le groupe.
bool Atlas::visible(const Landmark& p, Pt& uv) const {
    if (p.sheet.empty()) return false;
    if (p.everywhere()) { uv = {.5, .5}; return p.sheet == sheet_; }
    if (p.sheet != sheet_ && p.kind != Spot::Quest && p.kind != Spot::Party) {
        const Sheet* s = find_sheet(p.sheet);
        if (!s || s->parent != sheet_ || !s->linked || p.kind == Spot::Zone) return false;
    }
    return seat(p.sheet, place_of(p), uv);
}

std::string Atlas::distance(const std::string& sheet, Pt at) const {
    Affine m{};
    auto it = catalog_.maps.find(sheet);
    const Sheet* s = find_sheet(sheet);
    if (hero_zone_.empty() || !s || !s->scaled || it == catalog_.maps.end() || !carry(hero_zone_, sheet, m)) return "";
    const Pt me = through(m, hero_);
    const double dx = at.x - me.x, dy = at.y - me.y, far = std::hypot(dx, dy);
    if (far < 5) return "Tu y es";
    if (!s->oriented) return metres(far);
    const double* k = it->second.m;
    const double right = (k[0] * dx + k[1] * dy) / std::hypot(k[0], k[1]), below = (k[3] * dx + k[4] * dy) / std::hypot(k[3], k[4]);
    Pt body;
    double yaw = 0;
    const double north = s->titan && titan_at(s->id, body, yaw) ? -yaw : s->north * kTurn / 360;
    double turn = (std::atan2(right, -below) - north) / kTurn;
    turn -= std::floor(turn);
    static const char* const way[] = {"au nord", "au nord-est", "à l’est", "au sud-est", "au sud", "au sud-ouest", "à l’ouest", "au nord-ouest"};
    return metres(far) + " " + way[int(std::floor(turn * 8 + .5)) % 8];
}

// L'image couvre toujours la fenêtre : au plus petit agrandissement, elle la remplit juste.
Atlas::Box Atlas::box() const {
    const MapInfo* map = chart();
    if (!map) return {win_x_, 0, win_w_, kView};
    const double tall = std::hypot(map->m[0], map->m[1]) / std::hypot(map->m[3], map->m[4]);
    const double w = std::max(win_w_, kView / tall) * look_.zoom, h = w * tall;
    return {win_x_ + win_w_ / 2 - look_.u * w, kView / 2 - look_.v * h, w, h};
}
void Atlas::hold() {
    look_.zoom = clamp(look_.zoom, 1, kDeepest);
    const Box b = box();
    const double u = win_w_ / 2 / b.w, v = kView / 2 / b.h;
    look_.u = clamp(look_.u, std::min(u, .5), std::max(1 - u, .5));
    look_.v = clamp(look_.v, std::min(v, .5), std::max(1 - v, .5));
}
void Atlas::look_at(Pt uv) {
    aim_ = {clamp(uv.x, 0, 1), clamp(uv.y, 0, 1)};
    look_.u = aim_.x; look_.v = aim_.y;
    hold();
}
bool Atlas::zoom_by(double factor, double x, double y) {
    const double was = look_.zoom;
    const Box b = box();
    const Pt under{(x - b.x) / b.w, (y - b.y) / b.h};
    look_.zoom = clamp(was * factor, 1, kDeepest);
    if (std::fabs(look_.zoom - was) < 1e-9) { look_.zoom = was; return false; }
    const Box n = box();                                              // le point visé reste sous le pointeur
    look_.u += (n.x + under.x * n.w - x) / n.w;
    look_.v += (n.y + under.y * n.h - y) / n.h;
    hold();
    return true;
}

// Un pas de viseur. Il s'accroche au repère voisin dans la direction demandée ; au bord de la carte, il en sort.
bool Atlas::walk(Act a) {
    if (!chart()) return false;
    const Pt d{a == Act::Left ? -1.0 : a == Act::Right ? 1.0 : 0.0, a == Act::Up ? -1.0 : a == Act::Down ? 1.0 : 0.0};
    const Box b = box();
    const Pt at{b.x + aim_.x * b.w, b.y + aim_.y * b.h}, was = aim_;
    const Pin* best = nullptr;
    double least = 1e9;
    for (auto& p : pins_) {
        const double along = (p.x - at.x) * d.x + (p.y - at.y) * d.y, side = std::fabs((p.x - at.x) * d.y - (p.y - at.y) * d.x);
        if (along < 4 || along > kStride * 1.8 || side > along * .75 || along + side >= least) continue;
        best = &p; least = along + side;
    }
    const Pt to = best ? Pt{best->x, best->y} : Pt{at.x + d.x * kStride, at.y + d.y * kStride};
    look_at({(to.x - b.x) / b.w, (to.y - b.y) / b.h});
    if (std::fabs(aim_.x - was.x) + std::fabs(aim_.y - was.y) < 1e-6) return false;
    chosen_ = best ? best->id : zone_under(aim_);
    aimed_ = true;
    return true;
}

int Atlas::pin_near(double x, double y, double reach) const {
    int best = -1;
    for (size_t i = 0; i < pins_.size(); ++i) {
        const double far = std::hypot(pins_[i].x - x, pins_[i].y - y);
        if (far <= reach) { best = int(i); reach = far; }
    }
    return best;
}

// La zone dessinée sous ce point, pour que toute la surface d'Oréa réponde et pas seulement les repères.
std::string Atlas::zone_under(Pt uv) const {
    const MapInfo* map = chart();
    if (!map) return "";
    const Pt p = through(inverse({map->m[0], map->m[1], map->m[2], map->m[3], map->m[4], map->m[5]}), uv);
    for (auto& o : world_.outlines) {
        if (o.sheet != sheet_) continue;
        bool in = false;
        for (size_t i = 0, j = o.ring.size() - 1; i < o.ring.size(); j = i++) {
            const Pt &a = o.ring[i], &b = o.ring[j];
            if ((a.y > p.y) != (b.y > p.y) && p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x) in = !in;
        }
        if (in) for (auto& q : world_.places) if (q.kind == Spot::Zone && q.zone == o.zone && q.sheet == sheet_) return q.id;
    }
    return "";
}

// ---------------------------------------------------------------- Changer de feuille, choisir, poser

std::vector<std::string> Atlas::path() const {
    std::vector<std::string> out;
    for (const Sheet* s = find_sheet(sheet_); s && out.size() <= size_t(kDepth); s = find_sheet(s->parent)) out.insert(out.begin(), s->id);
    if (!out.empty() && out[0] != kRoot) out.insert(out.begin(), kRoot);   // un lieu que rien ne situe : on en sort quand même
    return out;
}
// Ce qui tient en haut de la carte : la Ronde et les dernières feuilles, ou les deux dernières sur un écran étroit.
std::vector<std::string> Atlas::crumbs() const {
    std::vector<std::string> out = path();
    if (win_w_ < kView && out.size() > 2) out.erase(out.begin(), out.end() - 2);
    if (out.size() > size_t(kCrumbs)) out.erase(out.begin() + 1, out.end() - (kCrumbs - 1));
    return out;
}

void Atlas::open_sheet(const std::string& id, const std::string& chosen) {
    sheet_ = id;
    chosen_ = chosen;
    look_ = Look();
    aim_ = {.5, .5};
    aimed_ = false;
    hold();
}

void Atlas::choose(const std::string& id, bool center, bool travel) {
    const Landmark* p = find(id);
    if (!p) return;
    Pt uv;
    if (travel && !visible(*p, uv) && !p->sheet.empty() && p->sheet != sheet_) open_sheet(p->sheet, "");
    chosen_ = id;
    if (center && visible(*p, uv)) look_at(uv);
}

// Plusieurs repères au même endroit : les toucher de nouveau passe au suivant.
void Atlas::cycle(int i) {
    const Pin& pin = pins_[size_t(i)];
    std::vector<std::string> all = pin.under;
    all.push_back(pin.id);
    std::sort(all.begin(), all.end());
    auto it = std::find(all.begin(), all.end(), chosen_);
    chosen_ = it == all.end() || ++it == all.end() ? all.front() : *it;
}

const Landmark* Atlas::mark_spot() const { return mark_.sheet.empty() ? nullptr : find(mark_id_); }

bool Atlas::toggle_mark(const std::string& sheet, Pt at, const std::string& name) {
    if (!mark_.sheet.empty() && mark_.sheet == sheet && std::hypot(mark_.at.x - at.x, mark_.at.y - at.y) < .05) {
        mark_ = Mark(); mark_id_.clear();
        ask("retirer_repere");
        cue("Lacher");
        return true;
    }
    mark_ = {sheet, name, at};
    ask("poser_repere", {sheet, decimal(at.x), decimal(at.y), name});
    cue("Suivre");
    return true;
}
// Sur un Titan, le repère se pose en ville : il marche avec elle.
bool Atlas::mark_place(const Landmark& p) {
    if (p.everywhere()) { notice_ = "Ce lieu couvre toute la carte : choisis un endroit précis."; cue("Refuser"); return true; }
    if (p.sheet.empty()) { notice_ = "On ne sait pas où se trouve ce lieu : impossible d’y poser un repère."; cue("Refuser"); return true; }
    const bool city = p.kind == Spot::Titan && titan(p.zone) != nullptr;
    toggle_mark(city ? p.zone : p.sheet, city ? Pt() : p.at, p.name);
    mark_id_ = mark_.sheet.empty() ? "" : p.id;
    return true;
}
bool Atlas::mark_here() {
    const MapInfo* map = chart();
    if (!map) return false;
    const Box b = box();
    const Pt at = pointed_ ? pointer_ : Pt{b.x + aim_.x * b.w, b.y + aim_.y * b.h};
    const Pt uv{clamp((at.x - b.x) / b.w, 0, 1), clamp((at.y - b.y) / b.h, 0, 1)};
    Pt old;
    if (!mark_.sheet.empty() && seat(mark_.sheet, mark_.at, old) && std::hypot(b.x + old.x * b.w - at.x, b.y + old.y * b.h - at.y) < 18) return toggle_mark(mark_.sheet, mark_.at, "");
    const int pin = pin_near(at.x, at.y, 18);
    if (pin >= 0) if (const Landmark* p = find(pins_[size_t(pin)].id)) if (p->kind != Spot::Party) return mark_place(*p);
    const Pt p = through(inverse({map->m[0], map->m[1], map->m[2], map->m[3], map->m[4], map->m[5]}), uv);
    mark_id_.clear();
    return toggle_mark(sheet_, {std::round(p.x * 10) / 10, std::round(p.y * 10) / 10}, "");
}

Atlas::Deed Atlas::deed() const {
    if (const Landmark* p = find(chosen_)) {
        Pt uv;
        if (!p->sheet.empty() && p->sheet != sheet_ && !visible(*p, uv)) return {2, "Voir sur la carte", p->id};
        if (!p->to.empty() && p->to != sheet_) return {1, "Voir le plan", p->to};
        if (p->kind == Spot::Quest) return {3, "Ouvrir le journal", quest_.id};
        if (!p->twin.empty()) return {2, "Voir l’autre arche", p->twin};
        if (!p->sheet.empty() && p->sheet != sheet_) return {2, "Voir de plus près", p->id};
        return {};
    }
    const Sheet* s = find_sheet(sheet_);
    const auto way = path();
    if (s && way.size() > 1) if (const Sheet* up = find_sheet(way[way.size() - 2])) return {1, "Sortir vers " + up->name, up->id};
    if (find_sheet(hero_zone_) && hero_zone_ != sheet_) return {4, "Voir où je suis", ""};
    return {};
}
bool Atlas::act_deed() {
    const Deed d = deed();
    switch (d.what) {
        case 1: {
            const std::string from = sheet_;
            const bool out = !find(chosen_);
            search_.clear();
            open_sheet(d.target, "");
            if (out) for (auto& p : world_.places) if (p.sheet == sheet_ && p.to == from) { choose(p.id, false); break; }   // on ressort par où l'on est entré
            focus_.go("Carte");
            cue("Page");
            return true;
        }
        case 2:
            if (const Landmark* p = find(d.target)) {
                if (p->sheet != sheet_) open_sheet(p->sheet, "");
                choose(p->id, true);
                cue("Page");
            }
            return true;
        case 3: ask("ouvrir_ecran", {"Journal", d.target}); return true;
        case 4: home(); cue("Page"); return true;
        default: return false;
    }
}

// ---------------------------------------------------------------- Gestes

bool Atlas::explore(const std::string& widget, double x, double y, double dx, double dy, double zoom) {
    if (dialog().open || widget != "Carte_00" || !sane(x) || !sane(y) || !sane(dx) || !sane(dy) || !(zoom > .05) || !(zoom < 20)) return false;
    pointer_ = {x, y};
    pointed_ = true;
    if (keyed_) { keyed_ = false; refresh(); }
    if (!chart() || (dx == 0 && dy == 0 && zoom == 1)) return false;
    const Look was = look_;
    if (zoom != 1) zoom_by(zoom, x, y);
    const Box b = box();
    look_.u -= dx / b.w;
    look_.v -= dy / b.h;
    hold();
    pointed_ = false;
    if (look_.u == was.u && look_.v == was.v && look_.zoom == was.zoom) return false;
    aim_ = {look_.u, look_.v};
    aimed_ = false;
    refresh();
    return true;
}

bool Atlas::key(Act a) {
    pointed_ = false;
    const bool on_map = focus_.on("Carte");
    switch (a) {
        case Act::Alt2: edit("Recherche"); return true;
        case Act::Alt3: home(); keyed_ = aimed_ = true; cue("Survol"); return true;
        case Act::PrevTab: {
            const auto way = path();
            if (way.size() < 2) return false;
            chosen_.clear();
            keyed_ = true;
            return act_deed();
        }
        case Act::NextTab: {
            const Landmark* p = find(chosen_);
            return p && !p->to.empty() && p->to != sheet_ && act_deed();
        }
        case Act::PageUp: case Act::PageDown: {
            if (!on_map || !chart()) return false;
            keyed_ = true;
            const Box b = box();
            if (zoom_by(a == Act::PageDown ? 1.5 : 1 / 1.5, b.x + aim_.x * b.w, b.y + aim_.y * b.h)) { look_at(aim_); cue("Survol"); }
            return true;
        }
        case Act::Up: case Act::Down: case Act::Left: case Act::Right:
            if (!on_map) return false;
            keyed_ = true;
            if (!walk(a)) return false;
            cue("Survol");
            return true;
        case Act::Home: case Act::End: return on_map;                 // une seule case : rien à parcourir
        default: return false;
    }
}

void Atlas::moved(const std::string& zone, int index) {
    if (zone == "Lieu" && index >= 0 && index < int(rows_.size())) choose(rows_[size_t(index)], true, false);
}

bool Atlas::press(const std::string& group, int index) {
    if (group == "Carte") {
        if (!pointed_) return find(chosen_) && act_deed();
        pointed_ = false;
        if (!chart()) return false;
        const Box b = box();
        aim_ = {clamp((pointer_.x - b.x) / b.w, 0, 1), clamp((pointer_.y - b.y) / b.h, 0, 1)};
        aimed_ = true;
        const std::string was = chosen_;
        chosen_ = zone_under(aim_);
        return !chosen_.empty() && chosen_ == was && act_deed();       // toucher deux fois la même zone y entre
    }
    if (group == "Recherche") { edit("Recherche"); return true; }
    if (group == "Filtre") { kinds_[size_t(index)] = !kinds_[size_t(index)]; cue("Plier"); return true; }
    if (group == "Niveau") {
        const auto way = crumbs();
        if (index >= int(way.size()) || way[size_t(index)] == sheet_) return false;
        const std::string from = index + 1 < int(way.size()) ? way[size_t(index) + 1] : "";
        search_.clear();
        open_sheet(way[size_t(index)], "");
        for (auto& p : world_.places) if (p.sheet == sheet_ && p.to == from) { choose(p.id, false); break; }
        focus_.go("Carte");
        cue("Page");
        return true;
    }
    if (group == "Lieu") {
        if (index >= int(rows_.size())) return false;
        if (rows_[size_t(index)] != chosen_) { moved(group, index); return true; }
        return again() && act_deed();
    }
    if (group == "Trouve") {
        if (index >= int(finds_.size()) || finds_[size_t(index)].target.empty()) return false;
        choose(finds_[size_t(index)].target, true);
        cue("Page");
        return true;
    }
    if (group == "Action") {
        const Deed d = deed();
        if (index == 0 && d.what) return act_deed();
        const Landmark* p = find(chosen_);
        if (p && p->kind != Spot::Party && !p->everywhere()) return mark_place(*p);
        pointed_ = false;
        return mark_here();
    }
    return false;
}

bool Atlas::second(const std::string& group, int index) {
    if (group == "Carte") { mark_here(); pointed_ = false; return true; }
    if (group == "Filtre") {                                          // seulement cette sorte, ou de nouveau toutes
        const bool alone = std::count(kinds_.begin(), kinds_.end(), true) == 1 && kinds_[size_t(index)];
        kinds_.fill(alone);
        kinds_[size_t(index)] = true;
        cue("Plier");
        return true;
    }
    const std::string id = group == "Lieu" && index < int(rows_.size()) ? rows_[size_t(index)] : group == "Trouve" && index < int(finds_.size()) ? finds_[size_t(index)].target : "";
    const Landmark* p = find(id);
    return p && p->kind != Spot::Party && mark_place(*p);
}

bool Atlas::click(const std::string& widget) {
    keyed_ = false;
    std::string group;
    int slot = 0;
    const Box b = box();
    if (Focus::parse(widget, group, slot) && group == "Repere") {
        pointed_ = false;
        if (slot >= int(pins_.size())) return false;
        const Pin pin = pins_[size_t(slot)];
        focus_.go("Carte");
        aim_ = {(pin.x - b.x) / b.w, (pin.y - b.y) / b.h};
        if (chosen_ != pin.id) { chosen_ = pin.id; cue("Survol"); return true; }
        if (!pin.under.empty()) { cycle(slot); cue("Survol"); return true; }
        return act_deed();
    }
    pointed_ = false;
    if (widget == "Zoom_Plus" || widget == "Zoom_Moins") {
        if (!zoom_by(widget == "Zoom_Plus" ? 1.5 : 1 / 1.5, win_x_ + win_w_ / 2, kView / 2)) return false;
        aim_ = {look_.u, look_.v};
        cue("Survol");
        return true;
    }
    if (widget == "Zoom_Moi") { if (!find_sheet(hero_zone_)) return false; home(); cue("Survol"); return true; }
    return false;
}

bool Atlas::back() {
    if (search_.empty()) { close(); return true; }
    search_.clear();
    cue("Annuler");
    return true;
}
void Atlas::wrote(const std::string& field, const std::string& text) {
    if (field != "Recherche") return;
    search_ = cut(text, 60);
    settle();
    if (!search_.empty()) chosen_ = rows_.empty() ? "" : rows_[0];
    focus_.zone("Lieu").at = focus_.zone("Lieu").top = 0;
    if (!focus_.go("Lieu", 0)) focus_.go("Recherche");
}

// Seuls les Titans, ce qui voyage avec eux et les fêtes dépendent de l'heure.
void Atlas::tick() {
    if (world_.titans.empty()) return;
    settle();
    draw_map(); draw_pins(); draw_list(); draw_sheet();
}

// ---------------------------------------------------------------- État dérivé

std::string Atlas::icon_of(const Landmark& p) const {
    if (p.kind == Spot::Zone) if (const Risk* r = risk(p.zone)) return sign_of(*r, zone(p.zone)->risk);
    return kKind[size_t(p.kind)].icon;
}
std::string Atlas::sort_of(const Landmark& p) const {
    if (p.kind == Spot::Zone) { const ZoneInfo* z = zone(p.zone); const Risk* r = risk(p.zone); return z && r ? r->name + " · niv.\u00A0" + levels(*z) : p.sort; }
    const std::string where = p.kind == Spot::Titan ? "" : catalog_.zone(p.zone);
    return where.empty() || where == p.name ? p.sort : p.sort + " · " + where;
}

std::vector<Atlas::Passage> Atlas::passages(const Titan& t) const {
    double time = std::fmod(double(now_) + t.offset, t.lap);
    if (time < 0) time += t.lap;
    std::vector<Passage> out;
    for (auto& c : t.calls) {
        const bool here = time >= c.from && time < c.to;
        double wait = here ? c.to - time : c.from - time;
        if (wait < 0) wait += t.lap;
        out.push_back({c.name, c.meets, wait, here});
    }
    std::stable_sort(out.begin(), out.end(), [](const Passage& a, const Passage& b) { return a.here != b.here ? a.here : a.wait < b.wait; });
    return out;
}

void Atlas::settle() {
    if (!find_sheet(sheet_) && find_sheet(kRoot)) open_sheet(find_sheet(hero_zone_) ? hero_zone_ : kRoot, "");
    live_.clear();
    if (!quest_.id.empty()) {
        Landmark q;
        q.id = "quete"; q.name = quest_.title; q.sort = "Quête suivie"; q.zone = quest_.zone; q.text = quest_.step; q.kind = Spot::Quest; q.at = quest_.at;
        if (quest_.placed && find_sheet(quest_.zone)) q.sheet = quest_.zone;
        live_.push_back(q);
    }
    for (auto& m : party_) {
        Landmark p;
        p.id = "ami:" + m.name; p.name = m.name; p.sort = "Dans ton groupe"; p.zone = m.zone; p.kind = Spot::Party; p.at = m.at;
        if (find_sheet(m.zone)) p.sheet = m.zone;
        live_.push_back(p);
    }
    if (!find(chosen_)) chosen_.clear();
    hold();
    layout();
    list_rows();
    list_finds();
    const Landmark* p = find(chosen_);
    const int deeds = (deed().what ? 1 : 0) + (p && !p->everywhere() ? p->kind != Spot::Party : chart() && aimed_ && (!p || p->sheet == sheet_));
    focus_.resize("Lieu", int(rows_.size()));
    focus_.resize("Trouve", int(finds_.size()));
    focus_.resize("Niveau", int(crumbs().size()));
    focus_.resize("Action", deeds);
}

// Une cité, le lieu choisi, la quête et le groupe ne se cachent pas : ils s'écartent du repère qui occupe déjà la place.
bool Atlas::step_aside(int host, double& x, double& y) const {
    const Pin& h = pins_[size_t(host)];
    const double side = std::hypot(x - h.x, y - h.y) > 2 ? std::atan2(y - h.y, x - h.x) : 0;
    for (int k : {0, 1, -1, 2, -2, 3, -3, 4}) {
        const double px = h.x + 36 * std::cos(side + k * kTurn / 8), py = h.y + 36 * std::sin(side + k * kTurn / 8);
        if (px < win_x_ + 18 || px > win_x_ + win_w_ - 18 || py < 18 || py > kView - 18 || pin_near(px, py, kApart) >= 0) continue;
        x = px; y = py;
        return true;
    }
    return false;
}

// Vus de loin, les lieux dessinés sur le plan d'une zone attendent qu'on rapproche la carte. Isoler une sorte les montre tous.
bool Atlas::too_far(const Landmark& p) const {
    if (p.sheet == sheet_ || p.id == chosen_ || int(p.kind) >= kKinds || p.kind == Spot::Quest || p.kind == Spot::Party) return false;
    if (std::count(kinds_.begin(), kinds_.end(), true) <= 2) return false;
    const MapInfo* map = chart();
    const double scale = map ? box().w * std::hypot(map->m[0], map->m[1]) : 0;      // points de maquette par mètre
    return scale < (p.kind == Spot::Dungeon || p.kind == Spot::Portal ? .12 : .27);
}

// Repères visibles, du plus important au moins important, avec leur nom là où il tient. Les cités, les zones, la quête et le groupe
// se placent d'abord ; un petit repère trop près d'un autre, ou caché par un nom, se range dessous.
void Atlas::layout() {
    pins_.clear();
    details_ = false;
    if (!chart()) return;
    const Box b = box();
    struct Seen { const Landmark* p; double x, y; int rank; };
    std::vector<Seen> seen;
    auto add = [&](const Landmark& p) {
        if (int(p.kind) < kKinds && !kinds_[size_t(p.kind)] && p.id != chosen_) return;
        Pt uv;
        if (p.everywhere() || !visible(p, uv)) return;
        if (too_far(p)) { details_ = true; return; }
        const double x = b.x + uv.x * b.w, y = b.y + uv.y * b.h;
        if (x < win_x_ + 6 || x > win_x_ + win_w_ - 6 || y < 6 || y > kView - 6) return;
        const int over = kOver[size_t(p.kind)];
        seen.push_back({&p, x, y, over > 2 && p.id == chosen_ ? 4 : over * 2 + (p.minor ? 1 : 0)});
    };
    for (auto& p : live_) add(p);
    for (auto& p : world_.places) add(p);
    std::stable_sort(seen.begin(), seen.end(), [](const Seen& a, const Seen& c) { return a.rank < c.rank; });

    struct Rect { double x0, y0, x1, y1; };
    const double r = win_x_ + win_w_;
    std::vector<Rect> taken = {{win_x_, 0, r, 48}, {win_x_, 48, win_x_ + 230, 80}, {r - 62, kView - 262, r, kView}, {r - 106, kView - 106, r, kView}, {win_x_, kView - 52, win_x_ + 240, kView}}, names;
    std::vector<const Landmark*> who;
    Pt me;
    if (!hero_zone_.empty() && seat(hero_zone_, hero_, me)) { me = {b.x + me.x * b.w, b.y + me.y * b.h}; taken.push_back({me.x - 17, me.y - 17, me.x + 17, me.y + 17}); }
    if (!mark_.sheet.empty() && seat(mark_.sheet, mark_.at, me)) { me = {b.x + me.x * b.w, b.y + me.y * b.h}; taken.push_back({me.x - 17, me.y - 36, me.x + 17, me.y}); }
    // La largeur d'un nom est estimée au plus large ; il se range sous son repère, sinon dessus, sinon à côté.
    auto label = [&](size_t i) {
        Pin& p = pins_[i];
        const Landmark& l = *who[i];
        if (l.kind == Spot::Zone) if (const Risk* k = risk(l.zone)) p.line = k->brief;
        if (l.kind == Spot::Titan) if (const Titan* t = titan(l.zone)) {
            const Passage next = passages(*t).front();
            p.line = (next.here ? "à l’arrêt, " : "vers ") + next.name;
        }
        const double w = std::max(letters(shorten(l.name, 30)), letters(p.line)) * 7.2 + 16, h = p.line.empty() ? 24 : 42, reach = p.small ? 13 : 18;
        const double mid = clamp(p.x, win_x_ + w / 2 + 14, r - w / 2 - 14), side = reach + 4 + w / 2;
        for (const Pt c : {Pt{mid, p.y + reach}, Pt{mid, p.y - reach - h - 7}, Pt{p.x + side, p.y - h / 2}, Pt{p.x - side, p.y - h / 2}}) {
            const double x = c.x, y = c.y;
            const Rect at{x - w / 2, y, x + w / 2, y + h};
            if (at.x0 < win_x_ + 8 || at.x1 > r - 8 || at.y0 < 4 || at.y1 > kView - 12) continue;
            bool free = true;
            for (auto& t : taken) if (at.x0 < t.x1 && at.x1 > t.x0 && at.y0 < t.y1 && at.y1 > t.y0) { free = false; break; }
            if (!free) continue;
            taken.push_back(at); names.push_back(at);
            p.named = true; p.nx = x; p.ny = y;
            return;
        }
    };
    size_t great = 0;
    for (size_t i = 0; i <= seen.size(); ++i) {
        const bool more = i < seen.size(), small = more && seen[i].rank >= 10;
        if (!great && (!more || small)) {                             // toutes les grandes sont là : leurs noms d'abord
            great = pins_.size();
            for (int turn = 0; turn < 2; ++turn) for (size_t k = 0; k < great; ++k) if ((who[k]->id == chosen_) == !turn) label(k);   // le lieu choisi d'abord
            great = std::max(great, size_t(1));
        }
        if (!more) break;
        Seen& s = seen[i];
        int host = pin_near(s.x, s.y, small ? 24 : kApart);
        if (host >= 0 && !small && step_aside(host, s.x, s.y)) host = -1;
        if (host < 0 && small) for (auto& n : names) if (s.x > n.x0 - 8 && s.x < n.x1 + 8 && s.y > n.y0 - 8 && s.y < n.y1 + 8) { host = pin_near(s.x, s.y, 200); break; }
        if (host >= 0) { pins_[size_t(host)].under.push_back(s.p->id); continue; }
        if (int(pins_.size()) == kPins) continue;
        pins_.push_back({s.p->id, s.x, s.y, {}, small, false, false, 0, 0, ""});
        who.push_back(s.p);
        const double half = small ? 13 : 17;
        taken.push_back({s.x - half, s.y - half, s.x + half, s.y + half});
        taken.push_back({s.x + 4, s.y - 25, s.x + 26, s.y - 6});      // le nombre de lieux rangés dessous
    }
    const bool room = pins_.size() <= 20;
    for (size_t i = 0; i < pins_.size(); ++i) if (pins_[i].small && (room || hovered(Focus::name("Repere", int(i))))) label(i);
    for (const Rect& o : {Rect{win_x_, 0, win_x_ + 236, 84}, Rect{r - 62, kView - 262, r, kView}, Rect{r - 106, kView - 106, r, kView}, Rect{win_x_, kView - 52, win_x_ + 240, kView}}) names.push_back(o);   // chemin, règle, zoom, nord, échelle
    for (Pin& p : pins_) for (auto& n : names) if (p.x + 26 > n.x0 && p.x + 2 < n.x1 && p.y - 6 > n.y0 && p.y - 26 < n.y1) p.quiet = true;
}

void Atlas::list_rows() {
    rows_.clear();
    const std::string needle = fold(search_);
    std::vector<std::pair<std::string, const Landmark*>> found;
    auto add = [&](const Landmark& p) {
        if (needle.empty()) {
            Pt uv;
            if (int(p.kind) < kKinds && !kinds_[size_t(p.kind)]) return;
            const bool lost = p.sheet.empty() && p.kind == Spot::Zone && sheet_ == kRoot;    // les lieux que rien ne situe
            if (!lost && !(visible(p, uv) || (p.sheet == sheet_ && !chart()))) return;
        } else if (!contains(fold(p.name + " " + p.sort + " " + catalog_.zone(p.to)), needle)) return;
        found.push_back({fold(p.name), &p});
    };
    for (auto& p : live_) add(p);
    for (auto& p : world_.places) add(p);
    std::stable_sort(found.begin(), found.end(), [](const auto& a, const auto& b) {
        const int i = kRank[size_t(a.second->kind)] * 2 + a.second->minor, j = kRank[size_t(b.second->kind)] * 2 + b.second->minor;
        return i != j ? i < j : a.first < b.first;
    });
    for (auto& f : found) rows_.push_back(f.second->id);
}

// Ce qu'on trouve dans la zone dont la fiche est ouverte : passages du Titan, fêtes, lieux, habitants.
void Atlas::list_finds() {
    finds_.clear();
    const Landmark* p = find(chosen_);
    if (p && p->kind != Spot::Zone && p->kind != Spot::Titan) {
        for (auto& f : p->finds) finds_.push_back({f.icon, f.name, f.value, ""});
        return;
    }
    const Sheet* s = find_sheet(sheet_);
    const std::string where = p ? p->zone : s ? s->zone : "";
    if (!p && sheet_ == kRoot) for (auto& t : world_.titans) {         // la Ronde entière : où va chaque cité
        const Passage next = passages(t).front();
        for (auto& q : world_.places) if (q.kind == Spot::Titan && q.zone == t.zone && q.sheet == sheet_) {
            finds_.push_back({icon_of(q), q.name, next.here ? "à l’arrêt, " + next.name : next.name + " dans " + (next.wait < 60 ? "une minute" : duration((long long)(next.wait))), q.id});
            break;
        }
    }
    if (const Titan* t = titan(where)) for (auto& c : passages(*t)) {
        const std::string wait = c.wait < 60 ? "une minute" : duration((long long)(c.wait));
        finds_.push_back({kKind[size_t(Spot::Titan)].icon, c.meets.empty() ? c.name : c.name + " (" + catalog_.zone(c.meets) + ")", c.here ? "à l’arrêt" : "dans " + wait, ""});
    }
    if (world_.year_days > 0) {
        const int today = int(now_ / 86400 % world_.year_days) + 1;
        const Festival* next = nullptr;
        int least = 0;
        for (auto& f : world_.festivals) {
            if (f.zone != where) continue;
            const int wait = today >= f.from && today <= f.to ? 0 : (f.from - today + world_.year_days) % world_.year_days;
            if (!next || wait < least) { next = &f; least = wait; }
        }
        if (next) finds_.push_back({"UI/ICO_Souffle", next->name, least ? "dans " + number(least) + "\u00A0j" : "en ce moment", ""});
    }
    if (where.empty()) {                                              // Oréa entière : la légende des signes posés sur ses zones
        if (!p) for (auto& [code, r] : world_.risks) finds_.push_back({sign_of(r, code), r.name, r.loss ? "tenue et sac en jeu" : "tu gardes tout", ""});
        return;
    }
    std::vector<const Landmark*> inside;
    for (auto& q : world_.places) if (q.zone == where && q.kind != Spot::Zone && q.kind != Spot::Titan && q.kind != Spot::Place) inside.push_back(&q);
    std::stable_sort(inside.begin(), inside.end(), [](const Landmark* a, const Landmark* b) { return kRank[size_t(a->kind)] < kRank[size_t(b->kind)]; });
    for (auto* q : inside) finds_.push_back({icon_of(*q), q->name, q->sort, q->id});
    if (const ZoneInfo* z = zone(where)) for (auto& f : z->finds) finds_.push_back({f.icon, f.name, f.value, ""});
}

// ---------------------------------------------------------------- Dessin

void Atlas::draw() {
    draw_map();
    draw_pins();
    draw_list();
    draw_sheet();
    draw_help();
}

void Atlas::draw_map() {
    const Sheet* s = find_sheet(sheet_);
    const MapInfo* map = chart();
    const Box b = box();
    view_.shown("Carte_Image", map != nullptr);
    if (map) {
        view_.image("Carte_Image", map->image);
        view_.place("Carte_Image", b.x, b.y);
        view_.size("Carte_Image", b.w, b.h);
    }
    view_.shown("Carte_Vide", !map);
    if (!map) view_.text("Carte_Vide", "Personne n’a encore dressé la carte de ce lieu.");
    view_.style("Carte_Cadre", !dialog().open && keyed_ && focus_.on("Carte") ? "Vif" : "Normal");

    const auto way = crumbs();
    view_.place("Chemin", win_x_ + 12, 12);
    for (int i = 0; i < kCrumbs; ++i) {
        const std::string w = Focus::name("Niveau", i);
        const Sheet* at = i < int(way.size()) ? find_sheet(way[size_t(i)]) : nullptr;
        view_.shown(w, at != nullptr);
        if (i) view_.shown(w + "_Vers", at != nullptr);
        if (!at) continue;
        view_.text(w + "_Nom", at->name);
        view_.style(w + "_Fond", lit("Niveau", i) ? "Vif" : at == s ? "Choisi" : "Normal");
        view_.style(w + "_Nom", at == s ? "Choisi" : "Normal");
    }
    const Risk* r = s ? risk(s->zone) : nullptr;
    view_.shown("Regle", r || details_);
    if (r || details_) {
        view_.place("Regle", win_x_ + 12, 52);
        view_.image("Regle_Signe", r ? sign_of(*r, zone(s->zone)->risk) : "UI/ICO_Loupe");
        view_.text("Regle_Texte", !r ? "Rapproche la carte pour voir le détail" : r->fight ? r->name : "Aucun combat entre joueurs");
    }

    Pt body;
    double yaw = 0;
    const bool north = map && s && s->oriented;
    view_.shown("Nord", north);
    if (north) {
        double turn = s->titan && titan_at(s->id, body, yaw) ? -yaw / kTurn : s->north / 360;
        turn -= std::floor(turn);
        view_.place("Nord", win_x_ + win_w_ - 106, kView - 108);
        view_.value("Nord_Rose", turn);
        view_.place("Nord_Lettre", 46 + 35 * std::sin(turn * kTurn), 46 - 35 * std::cos(turn * kTurn));
    }
    view_.place("Zoom", win_x_ + win_w_ - 60, kView - 256);
    view_.shown("Zoom", map != nullptr);
    view_.enabled("Zoom_Plus", look_.zoom < kDeepest);
    view_.style("Zoom_Plus", look_.zoom < kDeepest ? "Normal" : "Eteint");
    view_.enabled("Zoom_Moins", look_.zoom > 1);
    view_.style("Zoom_Moins", look_.zoom > 1 ? "Normal" : "Eteint");
    view_.enabled("Zoom_Moi", find_sheet(hero_zone_) != nullptr);
    view_.style("Zoom_Moi", find_sheet(hero_zone_) ? "Normal" : "Eteint");

    view_.shown("Echelle", map != nullptr);
    view_.place("Echelle", win_x_ + 56, kView - 50);
    if (!map) return;
    const bool scaled = s && s->scaled;
    view_.shown("Echelle_Regle", scaled);
    if (!scaled) { view_.text("Echelle_Texte", "Plan sans échelle"); view_.size("Echelle_Fond", 126, 28); return; }
    static const int kNice[] = {5000, 2000, 1000, 500, 200, 100, 50, 20, 10, 5, 2, 1};
    const double point = b.w * std::hypot(map->m[0], map->m[1]);      // points de maquette par mètre
    int n = 1;
    for (int k : kNice) if (k * point <= kRuler) { n = k; break; }
    view_.value("Echelle_Trait", n * point / kRuler);
    view_.place("Echelle_Fin", n * point, 0);
    view_.size("Echelle_Fond", std::max(64.0, n * point + 24), 34);
    view_.text("Echelle_Texte", n >= 1000 ? number(n / 1000) + "\u00A0km" : number(n) + "\u00A0m");
}

void Atlas::draw_pins() {
    const Box b = box();
    for (int i = 0; i < kPins; ++i) {
        const std::string w = Focus::name("Repere", i), n = Focus::name("Nom", i);
        const Pin* pin = i < int(pins_.size()) ? &pins_[size_t(i)] : nullptr;
        const Landmark* p = pin ? find(pin->id) : nullptr;
        view_.shown(w, p != nullptr);
        view_.shown(n, p && pin->named);
        if (!p) continue;
        const bool on = p->id == chosen_, quest = p->kind == Spot::Quest;
        view_.place(w, pin->x - 22, pin->y - 22);
        const bool small = pin->small && !on;
        view_.style(w + "_Fond", quest ? "Nu" : on ? "Choisie" : hovered(w) ? "Vive" : small ? "Petite" : "Normale");
        view_.image(w + "_Icone", icon_of(*p));
        view_.style(w + "_Icone", quest ? "Grande" : small && !hovered(w) ? "Petite" : "Normale");
        const size_t more = pin->under.size();
        view_.shown(w + "_Plus", more > 0 && !pin->quiet);
        if (more && !pin->quiet) view_.text(w + "_Nombre", "+" + number((long long)(more)));
        if (!pin->named) continue;
        view_.place(n, pin->nx, pin->ny);
        view_.text(n + "_Texte", shorten(p->name, 30));
        view_.shown(n + "_Ligne", !pin->line.empty());
        if (!pin->line.empty()) view_.text(n + "_Ligne", pin->line);
        view_.style(n + "_Texte", on ? "Choisi" : "Normal");
    }

    Pt uv;
    const bool mark = !mark_.sheet.empty() && seat(mark_.sheet, mark_.at, uv);
    view_.shown("Marque", mark);
    if (mark) view_.place("Marque", b.x + uv.x * b.w, b.y + uv.y * b.h);

    const bool me = !hero_zone_.empty() && seat(hero_zone_, hero_, uv);
    view_.shown("Moi", me);
    if (me) {
        const Pt here{b.x + uv.x * b.w, b.y + uv.y * b.h};
        view_.place("Moi", here.x, here.y);
        // La direction du regard, amenée dans l'image comme deux points proches. Sans lien exact, on ne la connaît pas.
        const MapInfo* map = chart();
        Affine m{};
        double turn = 0;
        const bool known = carry(hero_zone_, sheet_, m);
        if (known) {
            const Pt p = through(m, hero_), q = through(m, Pt{hero_.x + std::cos(hero_yaw_), hero_.y + std::sin(hero_yaw_)});
            const double dx = q.x - p.x, dy = q.y - p.y;
            turn = std::atan2((map->m[0] * dx + map->m[1] * dy) * b.w, -(map->m[3] * dx + map->m[4] * dy) * b.h) / kTurn;
            turn -= std::floor(turn);
        }
        view_.shown("Moi_Cap", known);
        view_.shown("Moi_Point", !known);
        if (known) view_.value("Moi_Cap", turn);
    }

    const bool aim = chart() && (chosen_.empty() ? aimed_ : keyed_ && focus_.on("Carte") && device_ != Device::Touch);
    view_.shown("Viseur", aim);
    if (aim) view_.place("Viseur", b.x + aim_.x * b.w, b.y + aim_.y * b.h);
}

void Atlas::draw_list() {
    view_.typed("Recherche", search_);
    view_.style("Recherche_Fond", lit("Recherche", 0) ? "Vif" : "Normal");
    for (int i = 0; i < kKinds; ++i) {
        const std::string w = Focus::name("Filtre", i);
        const bool on = kinds_[size_t(i)];
        view_.image(w + "_Icone", kKind[i].icon);
        view_.text(w + "_Nom", kKind[i].name);
        view_.style(w + "_Fond", lit("Filtre", i) ? "Vif" : on ? "Choisi" : "Normal");
        view_.style(w + "_Icone", on ? "Normale" : "Eteinte");
        view_.style(w + "_Nom", on ? "Normal" : "Eteint");
    }
    const Zone& z = focus_.zone("Lieu");
    const long long n = (long long)(rows_.size());
    view_.text("Liste_Titre", search_.empty() ? "Sur cette carte" : "Partout");
    view_.text("Liste_Nombre", search_.empty() ? plural(n, "lieu", "lieux") : plural(n, "trouvé", "trouvés"));
    for (int i = 0; i < kRows; ++i) {
        const std::string w = Focus::name("Lieu", i);
        const Landmark* p = z.holds(i) ? find(rows_[size_t(z.index(i))]) : nullptr;
        view_.shown(w, p != nullptr);
        if (!p) continue;
        view_.style(w + "_Fond", p->id == chosen_ ? "Choisie" : lit("Lieu", i) ? "Vive" : "Normale");
        view_.image(w + "_Icone", icon_of(*p));
        view_.text(w + "_Nom", p->name);
        view_.text(w + "_Sous", sort_of(*p));
    }
    draw_rail(view_, z, "Rail", kRows * 50 - 4 - 60);
    view_.shown("Liste_Vide", rows_.empty());
    if (!rows_.empty()) return;
    const bool none = std::none_of(kinds_.begin(), kinds_.end(), [](bool k) { return k; });
    view_.text("Liste_Vide", !search_.empty() ? "Aucun lieu ne porte ce nom. Essaie un mot plus court." : none ? "Tous les repères sont cachés. Rallume une sorte ci-dessus." : "Rien n’a encore été relevé ici.");
}

void Atlas::draw_sheet() {
    const Landmark* p = find(chosen_);
    const Sheet* s = find_sheet(sheet_);
    const std::string where = !p ? s ? s->zone : "" : p->kind == Spot::Dungeon && zone(p->to) ? p->to : p->zone;   // le risque d'un donjon est celui du dedans
    const ZoneInfo* z = zone(where);
    const Risk* r = risk(where);
    const Titan* t = !p || p->kind == Spot::Titan || p->kind == Spot::Zone ? titan(where) : nullptr;
    const bool whole = !p || p->kind == Spot::Zone || p->kind == Spot::Titan;     // la fiche parle de la zone entière

    view_.shown("Fiche", p || s);
    if (p || s) {
        view_.about("Fiche", p ? p->id : s->id);
        view_.text("Fiche_Nom", p ? p->name : s->zone.empty() ? s->name : catalog_.zone(s->zone));
        view_.image("Fiche_Icone", p ? icon_of(*p) : r ? sign_of(*r, z->risk) : "UI/ICO_Carte");
        view_.text("Fiche_Genre", t ? "Cité en marche" : p ? (p->kind == Spot::Zone && r ? r->name : sort_of(*p)) : r ? r->name : "Cité arrêtée");
    }
    // Se battre, et ce que l'on risque : toujours en mots, avec leur signe.
    view_.shown("Risque", r != nullptr);
    if (r) {
        view_.image("Risque_00_Signe", r->fight ? "UI/ICO_Epee" : "UI/ICO_Blason");
        view_.text("Risque_00_Texte", r->fight ? (r->consent ? "Combat entre joueurs, si tu l’acceptes à l’entrée" : "Combat entre joueurs") : "Aucun combat entre joueurs");
        view_.style("Risque_00_Texte", r->fight ? "Danger" : "Calme");
        view_.image("Risque_01_Signe", r->loss ? "UI/ICO_SacOrne" : "UI/ICO_Coffre");
        view_.text("Risque_01_Texte", r->loss ? "Si tu tombes, tu risques ta tenue et ton sac" : "Si tu tombes, tu gardes tout");
        view_.style("Risque_01_Texte", r->loss ? "Danger" : "Calme");
    }
    const std::string text = p && !p->text.empty() ? p->text : whole && z ? z->text : !p && s ? s->text : "";
    view_.shown("Fiche_Texte", !text.empty());
    if (!text.empty()) view_.text("Fiche_Texte", text);

    std::vector<Fact> facts;
    if (t) {
        const auto calls = passages(*t);
        const Passage& now = calls.front();
        const Passage& next = now.here && calls.size() > 1 ? calls[1] : now;
        auto wait = [](double w) { return w < 60 ? std::string("une minute") : duration((long long)(w)); };
        facts.push_back({now.here ? "À l’arrêt" : "En marche", now.here ? now.name : "arrivée dans " + wait(now.wait), 0});
        facts.push_back({now.here ? "Repart dans" : "Prochain arrêt", now.here ? wait(now.wait) : now.name, 0});
        if (!now.meets.empty()) facts.push_back({"Y croise", catalog_.zone(now.meets), 0});
        if (now.here) facts.push_back({"Prochain arrêt", next.name, 0});
    }
    const std::string far = !p || p->sheet.empty() || p->everywhere() ? "" : p->kind == Spot::Titan && titan(p->zone) ? distance(p->zone, {}) : distance(p->sheet, place_of(*p));
    if (t && !far.empty()) facts.push_back({"Distance", far, 0});
    if (whole && z) facts.push_back({"Niveaux", levels(*z), 0});
    if (p) {
        for (auto& f : p->facts) facts.push_back(f);
        if (std::find(owned_.begin(), owned_.end(), p->id) != owned_.end()) facts.push_back({"Propriétaire", "toi ou ta guilde", 1});
        if (!t && !far.empty()) facts.push_back({"Distance", far, 0});
    }
    for (int i = 0; i < kLines; ++i) draw_fact(view_, Focus::name("FicheLigne", i), i < int(facts.size()) ? &facts[size_t(i)] : nullptr);
    const bool lost = p ? p->sheet.empty() && p->kind == Spot::Zone : s && s->parent.empty() && s->id != kRoot;
    const bool vague = p && p->sheet.empty() && p->kind == Spot::Quest;
    view_.shown("Fiche_Alerte", lost || vague);
    if (lost) view_.text("Fiche_Alerte", "Personne n’a encore situé ce lieu sur la carte du monde.");
    if (vague) view_.text("Fiche_Alerte", "Cette étape n’a pas d’endroit précis.");

    const Zone& f = focus_.zone("Trouve");
    view_.shown("Trouve_Titre", !finds_.empty());
    if (!finds_.empty()) view_.text("Trouve_Titre", t ? "Ses arrêts et ce qu’on y trouve" : p ? "On y trouve" : where.empty() ? "Les signes des zones" : sheet_ == kRoot ? "Les cités en marche" : "On y trouve");
    for (int i = 0; i < kFinds; ++i) {
        const std::string w = Focus::name("Trouve", i);
        const bool on = f.holds(i);
        view_.shown(w, on);
        if (!on) continue;
        const Row& row = finds_[size_t(f.index(i))];
        view_.style(w + "_Fond", lit("Trouve", i) ? "Vive" : "Normale");
        view_.image(w + "_Icone", row.icon);
        view_.text(w + "_Nom", row.name);
        view_.text(w + "_Valeur", row.value);
    }
    draw_rail(view_, f, "TrouveRail", kFinds * 36 - 4 - 40);

    const Deed d = deed();
    const int count = focus_.zone("Action").count;
    const bool place = p && p->kind != Spot::Party && !p->everywhere(), movable = place && !p->sheet.empty();
    const bool here = movable ? mark_id_ == p->id && !mark_.sheet.empty() : false;
    for (int i = 0; i < 2; ++i) {
        const std::string w = Focus::name("Action", i);
        view_.shown(w, i < count);
        if (i >= count) continue;
        const bool main = i == 0 && d.what;
        draw_button(view_, w, main ? d.label : here ? "Retirer mon repère" : place ? "Poser mon repère" : "Poser mon repère ici", main || !place || movable, lit("Action", i));
    }
}

void Atlas::draw_help() {
    const Deed d = deed();
    std::vector<std::pair<Act, std::string>> list;
    const bool map = focus_.on("Carte"), rows = focus_.on("Lieu");
    if (map || rows) { if (d.what && find(chosen_)) list.push_back({Act::Accept, d.label}); }
    else list.push_back({Act::Accept, "Choisir"});
    if (map || rows) list.push_back({Act::Alt1, "Repère"});
    if (focus_.on("Filtre")) list.push_back({Act::Alt1, "Seulement ceux-là"});
    if (map) { list.push_back({Act::PageDown, "Rapprocher"}); if (path().size() > 1) list.push_back({Act::PrevTab, "Sortir"}); }
    if (list.size() < size_t(kHints - 1)) list.push_back({Act::Alt3, "Où je suis"});
    if (list.size() < size_t(kHints - 1)) list.push_back({Act::Alt2, "Chercher"});
    list.push_back({Act::Back, search_.empty() ? "Fermer" : "Effacer la recherche"});
    draw_hints(list);
}

// ---------------------------------------------------------------- Données d'essai

bool Atlas::load(const Json& d, World& w) {
    w.year_days = whole(d["annee"]);
    for (auto& [code, r] : d["risques"].fields) w.risks[code] = {r["nom"].str(), r["court"].str(), r["combat"].truthy(), r["accord"].truthy(), r["perte"].truthy()};
    auto finds = [](const Json& list) {
        std::vector<Find> out;
        for (auto& f : list.items) out.push_back({part(f, 0).str(), part(f, 1).str(), part(f, 2).str()});
        return out;
    };
    for (auto& z : d["zones"].items) w.zones[z["id"].str()] = {z["id"].str(), z["risque"].str(), z["texte"].str(), whole(part(z["niveaux"], 0)), whole(part(z["niveaux"], 1)), finds(z["trouve"])};
    for (auto& s : d["feuilles"].items) {
        Sheet x;
        x.id = s["id"].str(); x.name = s["nom"].str(); x.parent = s["parent"].str(); x.zone = s["zone"].str();
        x.text = s["texte"].str();
        x.oriented = s["nord"].kind == Json::Number; x.north = s["nord"].num(); x.scaled = s["echelle"].truthy(); x.titan = s["titan"].truthy();
        x.linked = s["lien"].items.size() == 6;
        for (size_t i = 0; x.linked && i < 6; ++i) x.link[i] = part(s["lien"], i).num();
        w.sheets.push_back(x);
    }
    for (auto& p : d["lieux"].items) {
        Landmark x;
        x.id = p["id"].str(); x.name = p["nom"].str(); x.sort = p["sorte"].str(); x.sheet = p["feuille"].str(); x.zone = p["zone"].str(); x.to = p["vers"].str(); x.twin = p["jumeau"].str();
        x.text = p["texte"].str(); x.at = {p["x"].num(), p["y"].num()}; x.minor = p["mineur"].truthy(); x.finds = finds(p["trouve"]);
        size_t k = 0;
        while (k < size_t(Spot::Count) && p["genre"].str() != kKind[k].key) ++k;
        x.kind = Spot(k);
        for (auto& f : p["lignes"].items) x.facts.push_back({part(f, 0).str(), part(f, 1).str(), 0});
        w.places.push_back(x);
    }
    for (auto& t : d["titans"].items) {
        Titan x;
        x.zone = t["zone"].str(); x.lap = t["tour"].num(); x.offset = t["decalage"].num(); x.step = t["pas"].num();
        const auto& v = t["trace"].items;
        if (v.size() % 3) return false;
        for (size_t i = 0; i < v.size(); i += 3) x.trace.push_back({v[i].num(), v[i + 1].num(), v[i + 2].num()});
        for (auto& c : t["appels"].items) x.calls.push_back({c["nom"].str(), c["croise"].str(), c["de"].num(), c["a"].num()});
        w.titans.push_back(x);
    }
    for (auto& o : d["contours"].items) {
        Outline x{o["feuille"].str(), o["zone"].str(), {}};
        for (auto& p : o["tour"].items) x.ring.push_back(point(p));
        w.outlines.push_back(x);
    }
    for (auto& f : d["fetes"].items) w.festivals.push_back({f["zone"].str(), f["nom"].str(), whole(f["du"]), whole(f["au"])});
    return true;
}

bool Atlas::feed(const std::string& what, const Json& data) {
    if (what == "monde") {
        World w;
        return load(data, w) && set_world(std::move(w));
    }
    if (what == "moi") return set_hero(data["zone"].str(), point(data["at"]), data["yaw"].num());
    if (what == "groupe") {
        std::vector<Comrade> party;
        for (auto& m : data.items) party.push_back({m["nom"].str(), m["zone"].str(), point(m["at"])});
        return set_party(std::move(party));
    }
    if (what == "quete") {
        Goal q;
        if (data.kind == Json::Null) return set_quest(q);
        q = {data["id"].str(), data["titre"].str(), data["etape"].str(), data["zone"].str(), {}, data["at"].kind != Json::Null};
        if (q.placed) q.at = point(data["at"]);
        return !q.id.empty() && set_quest(q);
    }
    if (what == "repere") {
        if (data.kind == Json::Null) return set_mark({});
        return !data["feuille"].str().empty() && set_mark({data["feuille"].str(), data["nom"].str(), point(data["at"])});
    }
    if (what == "domaines") {
        std::vector<std::string> plots;
        for (auto& p : data.items) plots.push_back(p.str());
        set_owned(std::move(plots));
        return true;
    }
    if (what == "fenetre") return window(data["x"].num(-1), data["w"].num(-1));
    if (what == "ouvrir") {
        if (data["zone"].str().empty()) { home(); return true; }
        return show(data["zone"].str(), data["quete"].str());
    }
    return false;
}

}  // namespace aelyra::ui
