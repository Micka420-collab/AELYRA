#include "plan.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <queue>

namespace aelyra::life {

const char* const kKindNames[] = {"home", "shop", "stall", "bench", "well", "circle", "ring", "dock", "boat", "crate", "lamp", "mast", "sign", "view", "shelter", "hearth", "yard", "gate", "lot"};
static_assert(sizeof kKindNames / sizeof *kKindNames == size_t(Kind::Count), "un nom par sorte d'endroit");

int kind_of(const std::string& name) {
    for (int k = 0; k < int(Kind::Count); ++k) if (name == kKindNames[k]) return k;
    return -1;
}
int64_t isqrt(int64_t v) {
    if (v <= 0) return 0;
    int64_t r = int64_t(std::sqrt(double(v)));             // sqrt est exact au bit près partout ; les deux lignes suivantes rattrapent l'arrondi
    while (r * r > v) --r;
    while ((r + 1) * (r + 1) <= v) ++r;
    return r;
}

namespace {

constexpr int32_t kReach = 20000000;                       // vingt kilomètres : au-delà, un nombre est une erreur
constexpr size_t kMaxNodes = 20000, kMaxSpots = 12000, kMaxSlots = 24;

struct Reader {
    std::string& error;
    std::string where;
    bool refuse(const std::string& what) { if (error.empty()) error = where + " : " + what; return false; }
    bool whole(const Json& j, int64_t lo, int64_t hi, int64_t& out) {
        if (j.kind != Json::Number || !(j.number >= double(lo) && j.number <= double(hi)) || j.number != std::floor(j.number)) return refuse("un entier manque, ou sort de ses bornes");
        out = int64_t(j.number);
        return true;
    }
    template <class T> bool whole(const Json& j, int64_t lo, int64_t hi, T& out) { int64_t v = 0; if (!whole(j, lo, hi, v)) return false; out = T(v); return true; }
    bool row(const Json& j, size_t n) { return (j.kind == Json::Array && j.items.size() == n) || refuse("une ligne n'a pas la bonne longueur"); }
    bool point(const Json& j, size_t at, P3& p) { return whole(j.items[at], -kReach, kReach, p.x) && whole(j.items[at + 1], -kReach, kReach, p.y) && whole(j.items[at + 2], -kReach, kReach, p.z); }
    bool name(const Json& j, bool needed, std::string& out) {
        if (j.kind != Json::String) return !needed || refuse("un nom manque");
        if (j.text.size() > 240) return refuse("un nom est trop long");   // la porte de plusieurs routes les nomme toutes
        out = j.text;
        return true;
    }
};
void quote(std::string& o, const std::string& s) {
    o += '"';
    for (char c : s) { if (c == '"' || c == '\\') o += '\\'; if (static_cast<unsigned char>(c) >= 0x20) o += c; }
    o += '"';
}
struct Mark {                                              // FNV-1a : compare deux plans, ne protège rien
    uint64_t h = 0xCBF29CE484222325ull;
    void i(int64_t v) { for (int k = 0; k < 8; ++k) { h ^= uint8_t(uint64_t(v) >> (8 * k)); h *= 0x100000001B3ull; } }
    void s(const std::string& t) { for (char c : t) { h ^= uint8_t(c); h *= 0x100000001B3ull; } i(int64_t(t.size())); }
};

}  // namespace

bool Plan::load(const Json& j) {
    *this = Plan();
    Reader r{error, "plan"};
    if (!r.name(j["id"], true, id) || !r.name(j["name"], true, name) || !r.name(j["zone"], true, zone) || !r.name(j["kind"], true, kind)) return false;
    r.where = "plan de " + id;
    const Json &n = j["nodes"], &e = j["edges"], &s = j["spots"];
    if (n.kind != Json::Array || e.kind != Json::Array || s.kind != Json::Array) return r.refuse("nœuds, liens ou endroits manquent");
    if (n.items.empty() || n.items.size() > kMaxNodes || e.items.size() > kMaxNodes * 8 || s.items.size() > kMaxSpots) return r.refuse("taille refusée");
    const int64_t last = int64_t(n.items.size()) - 1;
    for (auto& row : n.items) {
        Node v;
        if (!r.row(row, 4) || !r.point(row, 0, v.p) || !r.whole(row.items[3], 0, 20000, v.half)) return false;
        nodes.push_back(v);
    }
    for (auto& row : e.items) {
        Edge v;
        if (!r.row(row, 3) || !r.whole(row.items[0], 0, last, v.a) || !r.whole(row.items[1], 0, last, v.b) || !r.whole(row.items[2], 0, 20000, v.half)) return false;
        if (v.a == v.b) return r.refuse("un lien tourne sur lui-même");
        edges.push_back(v);
    }
    for (auto& row : s.items) {
        Spot v;
        r.where = "plan de " + id + ", endroit " + std::to_string(spots.size());
        if (!r.name(row["id"], true, v.id) || !r.name(row["tag"], false, v.tag)) return false;
        const int k = kind_of(row["kind"].str());
        if (k < 0) return r.refuse("sorte inconnue");
        v.kind = Kind(k);
        if (!r.row(row["p"], 4) || !r.point(row["p"], 0, v.p) || !r.whole(row["p"].items[3], 0, 65535, v.yaw)) return false;
        v.roof = row["roof"].truthy();
        if (row.find("radius") && !r.whole(row["radius"], 0, 60000, v.radius)) return false;
        if (row.find("piece") && !r.whole(row["piece"], 0, 1000000, v.piece)) return false;
        if (row.find("size") && !r.whole(row["size"], 0, 100000, v.size)) return false;
        if (row.find("needs") && !r.whole(row["needs"], 0, int64_t(s.items.size()) - 1, v.needs)) return false;
        const Json& places = row["slots"];
        if (places.kind != Json::Array || places.items.empty() || places.items.size() > kMaxSlots) return r.refuse("de une à vingt-quatre places sont attendues");
        for (auto& q : places.items) {
            Slot t;
            int role = 0;
            if (!r.row(q, 6) || !r.point(q, 0, t.p) || !r.whole(q.items[3], 0, 65535, t.yaw) || !r.whole(q.items[4], 0, 3, role) || !r.whole(q.items[5], 0, last, t.node)) return false;
            t.role = Role(role);
            v.slots.push_back(t);
        }
        spots.push_back(v);
    }
    r.where = "plan de " + id;
    return index() || r.refuse(error.empty() ? "liens refusés" : error);
}

bool Plan::index() {
    const size_t n = nodes.size();
    start.assign(n + 1, 0);
    for (Edge& e : edges) {
        if (e.a < 0 || e.b < 0 || size_t(e.a) >= n || size_t(e.b) >= n) { error = "un lien mène hors du plan"; return false; }
        e.length = int32_t(std::max<int64_t>(1, span(nodes[size_t(e.a)].p, nodes[size_t(e.b)].p)));
        ++start[size_t(e.a) + 1]; ++start[size_t(e.b) + 1];
    }
    for (size_t i = 0; i < n; ++i) { if (start[i + 1] > 250) { error = "trop de liens au même nœud"; return false; } start[i + 1] += start[i]; }
    links.assign(edges.size() * 2, {});
    std::vector<int32_t> at(start.begin(), start.end() - 1);
    for (size_t k = 0; k < edges.size(); ++k) {
        links[size_t(at[size_t(edges[k].a)]++)] = {edges[k].b, int32_t(k)};
        links[size_t(at[size_t(edges[k].b)]++)] = {edges[k].a, int32_t(k)};
    }
    for (size_t i = 0; i < n; ++i) std::sort(links.begin() + start[i], links.begin() + start[i + 1], [](Link x, Link y) { return x.to != y.to ? x.to < y.to : x.edge < y.edge; });
    // Tout le monde doit pouvoir aller partout : un seul morceau.
    std::vector<uint8_t> seen(n, 0);
    std::vector<int32_t> queue{0};
    if (n) seen[0] = 1;
    for (size_t h = 0; h < queue.size(); ++h) for (int32_t k = start[size_t(queue[h])]; k < start[size_t(queue[h]) + 1]; ++k)
        if (!seen[size_t(links[size_t(k)].to)]) { seen[size_t(links[size_t(k)].to)] = 1; queue.push_back(links[size_t(k)].to); }
    if (queue.size() != n) { error = "les chemins ne tiennent pas d'un seul morceau"; return false; }
    for (auto& v : of) v.clear();
    std::vector<std::string> ids;
    for (size_t i = 0; i < spots.size(); ++i) {
        of[size_t(spots[i].kind)].push_back(int32_t(i));
        ids.push_back(spots[i].id);
        for (auto& s : spots[i].slots) if (s.node < 0 || size_t(s.node) >= n) { error = "une place mène hors du plan"; return false; }
        const int32_t lot = spots[i].needs;
        if (lot >= 0 && (size_t(lot) >= spots.size() || spots[size_t(lot)].kind != Kind::Lot)) { error = "un endroit attend un terrain qui n'existe pas"; return false; }
    }
    std::sort(ids.begin(), ids.end());
    if (std::adjacent_find(ids.begin(), ids.end()) != ids.end()) { error = "deux endroits portent le même nom"; return false; }
    return true;
}

std::string Plan::write() const {
    std::string o = "{\"id\":";
    char line[160];
    quote(o, id); o += ",\"name\":"; quote(o, name); o += ",\"zone\":"; quote(o, zone); o += ",\"kind\":"; quote(o, kind);
    o += ",\n\"nodes\":[";
    for (size_t i = 0; i < nodes.size(); ++i) { std::snprintf(line, sizeof line, "%s[%d,%d,%d,%d]", i ? "," : "", nodes[i].p.x, nodes[i].p.y, nodes[i].p.z, nodes[i].half); o += line; }
    o += "],\n\"edges\":[";
    for (size_t i = 0; i < edges.size(); ++i) { std::snprintf(line, sizeof line, "%s[%d,%d,%d]", i ? "," : "", edges[i].a, edges[i].b, edges[i].half); o += line; }
    o += "],\n\"spots\":[";
    for (size_t i = 0; i < spots.size(); ++i) {
        const Spot& s = spots[i];
        o += i ? ",\n{\"id\":" : "\n{\"id\":"; quote(o, s.id);
        if (!s.tag.empty()) { o += ",\"tag\":"; quote(o, s.tag); }
        std::snprintf(line, sizeof line, ",\"kind\":\"%s\",\"p\":[%d,%d,%d,%d]", kKindNames[size_t(s.kind)], s.p.x, s.p.y, s.p.z, s.yaw); o += line;
        if (s.roof) o += ",\"roof\":true";
        if (s.radius) o += ",\"radius\":" + std::to_string(s.radius);
        if (s.piece >= 0) o += ",\"piece\":" + std::to_string(s.piece);
        if (s.size) o += ",\"size\":" + std::to_string(s.size);
        if (s.needs >= 0) o += ",\"needs\":" + std::to_string(s.needs);
        o += ",\"slots\":[";
        for (size_t k = 0; k < s.slots.size(); ++k) {
            const Slot& t = s.slots[k];
            std::snprintf(line, sizeof line, "%s[%d,%d,%d,%d,%d,%d]", k ? "," : "", t.p.x, t.p.y, t.p.z, t.yaw, int(t.role), t.node); o += line;
        }
        o += "]}";
    }
    return o + "]}\n";
}

int Plan::gate(const std::string& road) const {
    for (int32_t g : of[size_t(Kind::Gate)]) {
        const std::string& t = spots[size_t(g)].tag;
        for (size_t a = 0; a < t.size();) { const size_t b = std::min(t.find('|', a), t.size()); if (t.compare(a, b - a, road) == 0) return g; a = b + 1; }
    }
    return -1;
}
int Plan::find(const std::string& spot) const {
    for (size_t i = 0; i < spots.size(); ++i) if (spots[i].id == spot) return int(i);
    return -1;
}

uint64_t Plan::fingerprint() const {
    Mark m;
    m.s(id);
    for (auto& v : nodes) { m.i(v.p.x); m.i(v.p.y); m.i(v.p.z); m.i(v.half); }
    for (auto& v : edges) { m.i(v.a); m.i(v.b); m.i(v.half); }
    for (auto& v : spots) {
        m.s(v.id); m.s(v.tag); m.i(int(v.kind)); m.i(v.p.x); m.i(v.p.y); m.i(v.p.z); m.i(v.yaw); m.i(v.roof); m.i(v.radius); m.i(v.size); m.i(v.needs);
        for (auto& t : v.slots) { m.i(t.p.x); m.i(t.p.y); m.i(t.p.z); m.i(t.yaw); m.i(int(t.role)); m.i(t.node); }
    }
    return m.h;
}

// ---- Trajets ----

void Routes::reset(const Plan& plan) { plan_ = &plan; trees_.assign(plan.nodes.size(), {}); count_ = 0; }

const Routes::Tree& Routes::tree(int to) {
    Tree& t = trees_[size_t(to)];
    if (!t.far.empty()) return t;
    const Plan& p = *plan_;
    const size_t n = p.nodes.size();
    std::vector<int64_t> d(n, INT64_MAX);
    t.next.assign(n, 255);
    t.far.assign(n, 0xFFFF);
    using Item = std::pair<int64_t, int32_t>;               // à distance égale, le plus petit numéro d'abord : le même arbre partout
    std::priority_queue<Item, std::vector<Item>, std::greater<Item>> queue;
    d[size_t(to)] = 0;
    queue.push({0, to});
    while (!queue.empty()) {
        const auto [far, at] = queue.top();
        queue.pop();
        if (far != d[size_t(at)]) continue;
        for (int32_t k = p.start[size_t(at)]; k < p.start[size_t(at) + 1]; ++k) {
            const Plan::Link l = p.links[size_t(k)];
            const int64_t through = far + p.edges[size_t(l.edge)].length;
            if (through >= d[size_t(l.to)]) continue;
            d[size_t(l.to)] = through;
            queue.push({through, l.to});
        }
    }
    for (size_t i = 0; i < n; ++i) {
        if (d[i] == INT64_MAX) continue;
        t.far[i] = uint16_t(std::min<int64_t>(0xFFFE, d[i] / 32));
        for (int32_t k = p.start[i]; k < p.start[i + 1]; ++k) {
            const Plan::Link l = p.links[size_t(k)];
            if (d[size_t(l.to)] != INT64_MAX && d[size_t(l.to)] + p.edges[size_t(l.edge)].length == d[i]) { t.next[i] = uint8_t(k - p.start[i]); break; }
        }
    }
    ++count_;
    return t;
}
int32_t Routes::distance(int from, int to) { return int32_t(tree(to).far[size_t(from)]) * 32; }

bool Routes::path(int from, int to, std::vector<int32_t>& nodes, std::vector<int32_t>& edges, int64_t& length) {
    nodes.clear(); edges.clear(); length = 0;
    const Tree& t = tree(to);
    if (t.far[size_t(from)] == 0xFFFF) return false;
    int at = from;
    nodes.push_back(at);
    while (at != to) {
        const uint8_t k = t.next[size_t(at)];
        if (k == 255 || nodes.size() > plan_->nodes.size()) return false;
        const Plan::Link l = plan_->links[size_t(plan_->start[size_t(at)] + k)];
        edges.push_back(l.edge);
        length += plan_->edges[size_t(l.edge)].length;
        at = l.to;
        nodes.push_back(at);
    }
    return true;
}

}  // namespace aelyra::life
