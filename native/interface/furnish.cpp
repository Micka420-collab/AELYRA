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
double hold(double v, double limit) { return std::max(-limit, std::min(limit, v)); }
bool sane(double v) { return std::isfinite(v) && std::fabs(v) <= kFar; }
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
    return r;
}

Verdict check_layout(const HomeRules& rules, const Catalog& catalog, const Room& room, const Layout& layout) {
    Verdict v;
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
        std::vector<Box>& layer = piece.rug ? rugs : solid;
        for (auto& other : layer) if (overlap(box, other)) return refuse(row, name + " touche un autre meuble");
        if (!piece.rug && overlap(box, door)) return refuse(row, name + " bloque la porte");
        layer.push_back(box);
        v.layout.push_back({p.item, p.x, p.z, turned(p.yaw)});
    }
    return v;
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
    std::string why = inside(room, box) ? "" : "mur";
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
