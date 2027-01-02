#include "furnish.h"

#include <algorithm>
#include <cmath>
#include <limits>

namespace aelyra::ui {

namespace {
constexpr double kEps = 1e-6, kFar = 1000, kRadian = 3.14159265358979323846 / 180;

Box doorway(const HomeRules& rules, const Room& room) { return corners(0, -room.d / 2 + rules.door_clear / 2, rules.door_w, rules.door_clear, 0); }
bool inside(const Room& room, const Box& box) {
    for (auto& p : box.at) if (!(std::fabs(p.x) <= room.w / 2 + kEps && std::fabs(p.z) <= room.d / 2 + kEps)) return false;
    return true;
}
const Fixed* against(const Room& room, const Box& box) {                    // ce que la pièce touche du bâti, tapis compris
    for (auto& f : room.fixed) if (overlap(box, corners(f.x, f.z, f.w, f.d, 0))) return &f;
    return nullptr;
}
double hold(double v, double limit) { return std::max(-limit, std::min(limit, v)); }
bool sane(double v) { return std::isfinite(v) && std::fabs(v) <= kFar; }
constexpr double kWalker = .25, kGrid = .2;                                 // WALKER et GRID de housing.py, en mètres
int steps(double half) { const double n = (half - kWalker) * 2 / kGrid; return n >= 0 && n < 2000 ? int(n) + 1 : 0; }
}  // namespace

std::string decimal(double v) {
    const long long n = std::isfinite(v) ? std::llround(hold(v, 1e12) * 1000) : 0, m = n < 0 ? -n : n;
    std::string out = (n < 0 ? "-" : "") + std::to_string(m / 1000);
    if (m % 1000 == 0) return out;
    std::string f = std::to_string(1000 + m % 1000);
    f[0] = '.';
    while (f.back() == '0') f.pop_back();
    return out + f;
}

Box corners(double x, double z, double w, double d, double yaw) {
    const double a = yaw * kRadian, c = std::cos(a), s = std::sin(a);
    static constexpr int side[4][2] = {{-1, -1}, {1, -1}, {1, 1}, {-1, 1}};
    Box b;
    for (int i = 0; i < 4; ++i) {
        const double u = side[i][0], v = side[i][1];
        b.at[i] = {x + u * w / 2 * c - v * d / 2 * s, z + u * w / 2 * s + v * d / 2 * c};
    }
    return b;
}

bool overlap(const Box& p, const Box& q) {                                  // axes séparateurs entre deux rectangles tournés
    for (const Box* shape : {&p, &q})
        for (int i = 0; i < 2; ++i) {
            const double ax = shape->at[i + 1].x - shape->at[i].x, az = shape->at[i + 1].z - shape->at[i].z;
            double low[2], high[2];
            const Box* const both[2] = {&p, &q};
            for (int k = 0; k < 2; ++k) {
                low[k] = std::numeric_limits<double>::infinity(); high[k] = -low[k];
                for (auto& v : both[k]->at) { const double on = ax * v.x + az * v.z; low[k] = std::min(low[k], on); high[k] = std::max(high[k], on); }
            }
            if (high[0] <= low[1] + kEps || high[1] <= low[0] + kEps) return false;
        }
    return true;
}

double round3(double v) {                                                   // au plus proche sur la valeur exacte, la moitié vers le pair
    const double p = v * 1000, rest = std::fma(v, 1000.0, -p);
    double n = std::floor(p);
    const double d = (p - n - 0.5) + rest;
    if (d > 0 || (d == 0 && std::fmod(n, 2) != 0)) n += 1;
    return n / 1000;
}

double turned(double yaw) {
    double r = std::fmod(yaw, 360.0);
    if (r < 0) r += 360.0;
    r = round3(r);                                                          // −329.507 devient 30.493, au même double que le serveur
    return r >= 360.0 ? r - 360.0 : r;
}

Floor::Floor(const HomeRules& rules, const Room& room, const Layout& layout)
    : half_w_(room.w / 2), half_d_(room.d / 2), door_w_(rules.door_w), door_clear_(rules.door_clear), nx_(steps(half_w_)), nz_(steps(half_d_)) {
    if (!nx_ || !nz_) { nx_ = nz_ = 0; return; }
    free_.assign(size_t(nx_) * size_t(nz_), 1);
    for (auto& f : room.fixed) stand(free_, corners(f.x, f.z, f.w, f.d, 0));
    for (auto& p : layout) {
        const auto found = rules.furniture.find(p.item);
        if (found != rules.furniture.end() && !found->second.rug) stand(free_, corners(p.x, p.z, found->second.w, found->second.d, p.yaw));
    }
}

void Floor::stand(std::vector<char>& free, const Box& piece) const {
    const Point &a = piece.at[0], &b = piece.at[1], &d = piece.at[3];
    const double w = std::hypot(b.x - a.x, b.z - a.z), h = std::hypot(d.x - a.x, d.z - a.z);
    if (!(w > 0 && h > 0)) return;
    const double ux = (b.x - a.x) / w, uz = (b.z - a.z) / w, vx = (d.x - a.x) / h, vz = (d.z - a.z) / h;
    const double cx = a.x + (b.x - a.x + d.x - a.x) / 2, cz = a.z + (b.z - a.z + d.z - a.z) / 2, r = std::hypot(w, h) / 2 + 2 * kWalker;
    auto first = [&](double c, double half) { return std::max(0, int((c - r + half - kWalker) / kGrid)); };
    auto last = [&](double c, double half, int n) { return std::min(n, int((c + r + half - kWalker) / kGrid) + 2); };
    for (int i = first(cx, half_w_), to_i = last(cx, half_w_, nx_); i < to_i; ++i)
        for (int k = first(cz, half_d_), to_k = last(cz, half_d_, nz_); k < to_k; ++k) {
            const double x = kWalker - half_w_ + i * kGrid - a.x, z = kWalker - half_d_ + k * kGrid - a.z, u = x * ux + z * uz, v = x * vx + z * vz;
            if (-kWalker < u && u < w + kWalker && -kWalker < v && v < h + kWalker) free[size_t(i) * size_t(nz_) + size_t(k)] = 0;
        }
}

bool Floor::open(const Box* more) const {
    if (free_.empty()) return true;
    std::vector<char> free = free_;
    if (more) stand(free, *more);
    const size_t nz = size_t(nz_);
    size_t left = 0, seen = 0;
    for (char f : free) left += size_t(f);
    std::vector<size_t> todo;
    auto visit = [&](size_t cell) { if (free[cell]) { free[cell] = 0; ++seen; todo.push_back(cell); } };
    for (int i = 0; i < nx_; ++i)
        for (int k = 0; k < nz_; ++k)
            if (std::fabs(kWalker - half_w_ + i * kGrid) <= door_w_ / 2 && kWalker - half_d_ + k * kGrid <= door_clear_ - half_d_) visit(size_t(i) * nz + size_t(k));
    while (!todo.empty()) {
        const size_t cell = todo.back(), k = cell % nz;
        todo.pop_back();
        if (cell + nz < free.size()) visit(cell + nz);
        if (cell >= nz) visit(cell - nz);
        if (k + 1 < nz) visit(cell + 1);
        if (k > 0) visit(cell - 1);
    }
    return seen * 2 >= left;
}

Verdict check_layout(const HomeRules& rules, const Catalog& catalog, const Room& room, const Layout& layout) {
    Verdict v;
    Layout exact;                                                           // au cap demandé : c'est lui que le serveur mesure
    auto refuse = [&](int row, const std::string& why) { v.reason = why; v.row = row; v.layout.clear(); return v; };
    if (int(layout.size()) > std::min(rules.most, room.most)) return refuse(-1, "Trop de meubles pour cette pièce");
    const Box door = doorway(rules, room);
    std::vector<Box> solid, rugs;
    for (size_t i = 0; i < layout.size(); ++i) {
        const int row = int(i);
        if (!sane(layout[i].x) || !sane(layout[i].z) || !sane(layout[i].yaw)) return refuse(row, "Aménagement illisible");
        const Placed p{layout[i].item, round3(layout[i].x), round3(layout[i].z), round3(layout[i].yaw)};
        const auto found = rules.furniture.find(p.item);
        if (found == rules.furniture.end()) return refuse(row, "Ce n’est pas un meuble");
        const Piece& piece = found->second;
        const std::string& name = catalog.item(p.item).name;
        const Box box = corners(p.x, p.z, piece.w, piece.d, p.yaw);
        if (!inside(room, box)) return refuse(row, name + " dépasse du mur");
        if (const Fixed* built = against(room, box)) return refuse(row, name + " touche " + built->name);
        std::vector<Box>& layer = piece.rug ? rugs : solid;
        for (auto& other : layer) if (overlap(box, other)) return refuse(row, name + " touche un autre meuble");
        if (!piece.rug && overlap(box, door)) return refuse(row, name + " bloque la porte");
        layer.push_back(box);
        exact.push_back(p);
        v.layout.push_back({p.item, p.x, p.z, turned(p.yaw)});
    }
    if (!Floor(rules, room, exact).open()) return refuse(-1, "On ne pourrait plus entrer dans la pièce");
    return v;
}

Blend blend(const Layout& base, const Layout& mine, const Layout& theirs) {
    auto without = [](Layout from, const Layout& less) {
        for (auto& p : less) { const auto it = std::find(from.begin(), from.end(), p); if (it != from.end()) from.erase(it); }
        return from;
    };
    auto same_item = [](const Layout& list, const std::string& item) {
        return std::find_if(list.begin(), list.end(), [&](const Placed& p) { return p.item == item; });
    };
    const Layout added = without(mine, base);
    Layout news = without(without(theirs, base), added);                    // ce que l'autre a posé
    const Layout moved = without(added, theirs);                            // ce qui n'est posé qu'ici ; les deux ont posé le reste au même endroit
    Layout lost = without(base, mine);                                      // ôté ou déplacé ici
    Blend out;
    std::vector<char> gone(mine.size(), 0);
    for (auto& p : without(base, theirs)) {                                 // ôté ou déplacé par l'autre
        const auto too = std::find(lost.begin(), lost.end(), p);
        if (too == lost.end()) {
            size_t row = 0;
            while (row < mine.size() && (gone[row] || mine[row] != p)) ++row;
            if (row < mine.size()) gone[row] = 1;
            continue;
        }
        lost.erase(too);
        const auto there = same_item(news, p.item);                         // changé des deux côtés
        if (same_item(moved, p.item) == moved.end() && there == news.end()) continue;         // rangé, ou remis au même endroit, par les deux
        if (there != news.end()) news.erase(there);
        if (std::find(out.torn.begin(), out.torn.end(), p.item) == out.torn.end()) out.torn.push_back(p.item);
    }
    for (size_t i = 0; i < mine.size(); ++i) {
        out.to.push_back(gone[i] ? -1 : int(out.layout.size()));
        if (!gone[i]) out.layout.push_back(mine[i]);
    }
    out.layout.insert(out.layout.end(), news.begin(), news.end());
    return out;
}

Layout read_layout(const Json& rows) {
    Layout out;
    for (auto& r : rows.items) {
        const bool good = r.kind == Json::Array && r.items.size() == 4 && r.items[0].kind == Json::String &&
                          r.items[1].kind == Json::Number && r.items[2].kind == Json::Number && r.items[3].kind == Json::Number;
        const double lost = std::numeric_limits<double>::quiet_NaN();
        out.push_back(good ? Placed{r.items[0].str(), r.items[1].num(), r.items[2].num(), r.items[3].num()} : Placed{"", lost, lost, lost});
    }
    return out;
}

std::string write_layout(const Layout& layout) {
    std::string out = "[";
    for (auto& p : layout) {
        if (out.size() > 1) out += ',';
        out += "[\"" + p.item + "\"," + decimal(p.x) + "," + decimal(p.z) + "," + decimal(p.yaw) + "]";
    }
    return out + "]";
}

Point reach(const HomeRules& rules, const Room& room, const Placed& p) {
    const auto found = rules.furniture.find(p.item);
    if (found == rules.furniture.end()) return {};
    const Box b = corners(0, 0, found->second.w, found->second.d, p.yaw);
    double ex = 0, ez = 0;
    for (auto& c : b.at) { ex = std::max(ex, std::fabs(c.x)); ez = std::max(ez, std::fabs(c.z)); }
    auto down = [](double v) { return std::max(0.0, std::floor(v * 1000 + 1e-6) / 1000); };   // un millimètre en dedans, jamais au-delà du mur
    return {down(room.w / 2 - ex), down(room.d / 2 - ez)};
}

std::string blocker(const HomeRules& rules, const Room& room, const Layout& others, const Placed& p, std::vector<int>* touched) {
    const auto found = rules.furniture.find(p.item);
    if (found == rules.furniture.end()) return "meuble";
    const Piece& piece = found->second;
    const Box box = corners(p.x, p.z, piece.w, piece.d, p.yaw);
    std::string why = !inside(room, box) ? "mur" : against(room, box) ? "bâti" : "";
    for (size_t i = 0; i < others.size(); ++i) {
        const auto o = rules.furniture.find(others[i].item);
        if (o == rules.furniture.end() || o->second.rug != piece.rug) continue;
        if (!overlap(box, corners(others[i].x, others[i].z, o->second.w, o->second.d, others[i].yaw))) continue;
        if (why.empty()) why = "meuble";
        if (!touched) return why;
        touched->push_back(int(i));
    }
    if (why.empty() && !piece.rug && overlap(box, doorway(rules, room))) why = "porte";
    return why;
}

}  // namespace aelyra::ui
