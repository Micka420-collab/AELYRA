#include "layout.h"

#include <algorithm>
#include <cmath>

namespace aelyra::ui {

namespace {

constexpr int kDeepest = 32;
constexpr size_t kMostNodes = 6000;
struct KindName { const char* name; Kind kind; };
constexpr KindName kKinds[] = {{"CanvasPanel", Kind::Canvas}, {"Overlay", Kind::Overlay}, {"HorizontalBox", Kind::Row}, {"VerticalBox", Kind::Column},
                               {"SizeBox", Kind::Size}, {"ScrollBox", Kind::Scroll}, {"ScaleBox", Kind::Scale}, {"Image", Kind::Image},
                               {"TextBlock", Kind::Text}, {"ProgressBar", Kind::Bar}, {"EditableText", Kind::Field}};

bool side(const std::string& text, Side& out) {
    if (text.empty() || text == "fill") out = Side::Fill;
    else if (text == "left" || text == "top") out = Side::Start;
    else if (text == "center") out = Side::Center;
    else if (text == "right" || text == "bottom") out = Side::End;
    else return false;
    return true;
}

class Reader {
public:
    Reader(Layout& s, std::string& e) : layout(s), error(e) {}

    bool fail(const std::string& where, const std::string& what) { error = layout.screen + " : " + where + " : " + what; return false; }

    float num(const Json& w, const char* key, float fallback = 0) const { return static_cast<float>(w[key].num(fallback)); }

    bool paint(const Json& w, const char* key, bool& has, Paint& out) {
        if (!w.find(key)) return true;
        has = parse_color(w[key].str(), out);
        return has;
    }

    bool look(const Json& w, Look& out) {
        if (w.find("image")) { out.has_image = true; out.image = w["image"].str(); }
        if (w.find("opacity")) { out.has_opacity = true; out.opacity = num(w, "opacity", 1); }
        if (w.find("scale")) { out.has_scale = true; out.scale = num(w, "scale", 1); }
        return paint(w, "color", out.has_color, out.color) && paint(w, "tint", out.has_tint, out.tint);
    }

    bool slot(const Json& s, Slot& out) {
        out.x = num(s, "x"); out.y = num(s, "y"); out.w = num(s, "w"); out.h = num(s, "h");
        out.sized_w = s.find("w") != nullptr; out.sized_h = s.find("h") != nullptr;
        out.grow = num(s, "grow"); out.z = int(s["z"].num());
        if (s.find("pivot")) {
            if (s["pivot"].items.size() != 2) return false;
            out.pivot_x = float(s["pivot"].items[0].num()); out.pivot_y = float(s["pivot"].items[1].num());
        }
        if (s.find("pad")) {
            if (s["pad"].items.size() != 4) return false;
            for (size_t i = 0; i < 4; ++i) out.pad[i] = float(s["pad"].items[i].num());
        }
        return side(s["halign"].str(), out.across) && side(s["valign"].str(), out.down);
    }

    // Un widget animé garde pour lui son opacité, son échelle et sa rotation : deux écritures se contrediraient.
    bool motion(const Json& w, const Node& n, Motion& out) {
        const Json &in = w["enter"], &beat = w["pulse"];
        if (in.kind != Json::Null) { out.after = num(in, "after"); out.ms = num(in, "ms"); out.x = num(in, "x"); out.y = num(in, "y"); out.scale = num(in, "scale", 1); }
        if (beat.kind != Json::Null) { out.beat = num(beat, "ms"); out.low = num(beat, "low", 1); }
        if ((in.kind != Json::Null && !(out.ms > 0 && out.after >= 0 && out.scale > 0)) || (beat.kind != Json::Null && !(out.beat >= 1000 && out.low >= 0 && out.low <= 1))) return false;
        if (!out.moves()) return true;
        return n.opacity >= 1 && !n.turns && std::none_of(n.looks.begin(), n.looks.end(), [](auto& l) { return l.second.has_opacity || l.second.has_scale; });
    }

    bool read(const Json& w, int parent, int deep) {
        const std::string where = w["name"].str().empty() ? w["type"].str() : w["name"].str();
        if (deep > kDeepest || layout.nodes.size() >= kMostNodes) return fail(where, "arbre trop grand");
        Node n;
        n.parent = parent;
        const auto* kind = std::find_if(std::begin(kKinds), std::end(kKinds), [&](const KindName& k) { return w["type"].str() == k.name; });
        if (kind == std::end(kKinds)) return fail(where, "type inconnu");
        n.kind = kind->kind;
        n.name = w["name"].str(); n.image = w["image"].str(); n.text = w["text"].str(); n.font = w["font"].str(); n.hint = w["hint"].str();
        n.w = num(w, "w"); n.h = num(w, "h"); n.wrap = num(w, "wrap"); n.opacity = num(w, "opacity", 1);
        n.lines = int(w["lines"].num()); n.max = int(w["max"].num(64));
        n.shown = !w.find("shown") || w["shown"].truthy();
        n.hit = w["hit"].truthy(); n.turns = w["turns"].truthy(); n.slider = w["slider"].truthy(); n.stick = w["stick"].truthy(); n.clip = w["clip"].truthy(); n.explore = w["explore"].truthy();
        n.shadow = w["shadow"].truthy(); n.ellipsis = w["overflow"].str() == "ellipsis";
        if (!side(w["justify"].str().empty() ? "left" : w["justify"].str(), n.justify) || !slot(w["slot"], n.slot)) return fail(where, "place illisible");
        if (!paint(w, "color", n.has_color, n.color) || !paint(w, "tint", n.has_tint, n.tint)) return fail(where, "couleur illisible");
        if ((n.kind == Kind::Text || n.kind == Kind::Field) && !layout.fonts.count(n.font)) return fail(where, "style de texte inconnu");
        for (auto& [name, row] : w["styles"].fields) {
            if (n.start.empty()) n.start = name;                    // comme dans la page d'essai : le premier état de la fiche
            if (!look(row, n.looks[name])) return fail(where, "état illisible : " + name);
        }
        if (!motion(w, n, n.motion)) return fail(where, "mouvement impossible");
        if (n.name.empty() && (n.hit || !n.shown || !n.looks.empty())) return fail(where, "un widget qui change doit porter un nom");
        const auto& kids = w["children"].items;
        if (!kids.empty() && n.kind >= Kind::Image) return fail(where, "ne contient rien");
        if ((n.kind == Kind::Size || n.kind == Kind::Scroll || n.kind == Kind::Scale) && kids.size() != 1) return fail(where, "contient un seul widget");
        const int me = int(layout.nodes.size());
        if (!n.name.empty() && !layout.named.emplace(n.name, me).second) return fail(where, "nom en double");
        const bool hit = n.hit;
        layout.nodes.push_back(std::move(n));
        if (parent >= 0) layout.nodes[size_t(parent)].children.push_back(me);
        if (hit) layout.hits.push_back(me);
        for (auto& kid : kids) if (!read(kid, me, deep + 1)) return false;
        return true;
    }

    // Du dessous vers le dessus : l'ordre de l'arbre, sauf entre frères d'un canevas qui portent un `z`.
    void sort_hits() {
        std::vector<std::vector<int>> path(layout.hits.size());
        std::map<int, size_t> rank;
        for (size_t i = 0; i < layout.hits.size(); ++i) {
            rank[layout.hits[i]] = i;
            for (int n = layout.hits[i]; n >= 0; n = layout.nodes[size_t(n)].parent) { path[i].push_back(n); path[i].push_back(layout.nodes[size_t(n)].slot.z); }
            std::reverse(path[i].begin(), path[i].end());           // z, numéro, z, numéro… depuis la racine
        }
        std::stable_sort(layout.hits.begin(), layout.hits.end(), [&](int a, int b) { return path[rank[a]] < path[rank[b]]; });
    }

    Layout& layout;
    std::string& error;
};

int hex(char c) { return c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1; }

}  // namespace

bool parse_color(const std::string& t, Paint& out) {
    if ((t.size() != 7 && t.size() != 9) || t[0] != '#') return false;
    float v[4] = {0, 0, 0, 1};
    for (size_t i = 0; i * 2 + 1 < t.size(); ++i) {
        const int a = hex(t[i * 2 + 1]), b = hex(t[i * 2 + 2]);
        if (a < 0 || b < 0) return false;
        v[i] = float(a * 16 + b) / 255.f;
    }
    out = {v[0], v[1], v[2], v[3]};
    return true;
}

bool Layout::load(const Json& data, std::string& error) {
    Layout next;
    Reader r(next, error);
    next.screen = data["screen"].str();
    if (data["schema_version"].num() != 1) return r.fail("fiche", "version inconnue");
    if (next.screen.empty() || data["size"].items.size() != 2) return r.fail("fiche", "nom ou taille absents");
    next.width = float(data["size"].items[0].num()); next.height = float(data["size"].items[1].num());
    if (next.width < 1 || next.height < 1) return r.fail("fiche", "taille impossible");
    next.floats = data["floats"].truthy();
    for (auto& [name, row] : data["texts"].fields) {
        Font f;
        f.size = float(row["size"].num()); f.bold = row["weight"].str() == "Bold"; f.italic = row["italic"].truthy();
        if (f.size < 1 || !parse_color(row["color"].str(), f.color)) return r.fail(name, "style de texte illisible");
        next.fonts[name] = f;
    }
    for (auto& [name, count] : data["pools"].fields) next.pools[name] = int(count.num());
    if (!r.read(data["root"], -1, 0)) return false;
    r.sort_hits();
    *this = std::move(next);
    return true;
}

bool load_pictures(const Json& data, std::map<std::string, Picture>& out, std::string& error) {
    std::map<std::string, Picture> next;
    for (auto& [name, row] : data["images"].fields) {
        Picture p;
        if (row["size"].items.size() != 2) { error = "image sans taille : " + name; return false; }
        p.w = float(row["size"].items[0].num()); p.h = float(row["size"].items[1].num());
        if (const Json& uv = row["uv"]; uv.items.size() == 4) for (size_t i = 0; i < 4; ++i) p.uv[i] = float(uv.items[i].num());
        p.sliced = row["slices"].items.size() == 4;
        for (size_t i = 0; p.sliced && i < 4; ++i) p.slice[i] = float(row["slices"].items[i].num());
        if (const Json& bleed = row["bleed"]; bleed.items.size() == 4) for (size_t i = 0; i < 4; ++i) p.bleed[i] = float(bleed.items[i].num());
        const float inner_w = p.w - p.bleed[0] - p.bleed[2], inner_h = p.h - p.bleed[1] - p.bleed[3];
        if (inner_w <= 0 || inner_h <= 0 || p.slice[0] + p.slice[2] > 1 || p.slice[1] + p.slice[3] > 1) { error = "image sans milieu : " + name; return false; }
        if (p.w <= 0 || p.h <= 0 || p.uv[0] < 0 || p.uv[1] < 0 || p.uv[2] > 1 || p.uv[3] > 1 || p.uv[0] >= p.uv[2] || p.uv[1] >= p.uv[3]) { error = "image sans taille : " + name; return false; }
        next[name] = p;
    }
    out.swap(next);
    return true;
}

Pose pose(const Motion& m, double since) {
    Pose p;
    double t = since - m.after;
    if (m.ms > 0) {
        const double left = 1 - std::min(1.0, std::max(0.0, t / m.ms));
        const float rest = float(left * left * left);               // part vite, se pose doucement
        p.x = m.x * rest; p.y = m.y * rest; p.scale = 1 + (m.scale - 1) * rest; p.opacity = 1 - rest;
        p.done = left <= 0;
        t -= m.ms;
    }
    if (m.beat > 0) {
        p.done = false;
        if (t > 0) p.opacity = float(m.low + (1 - m.low) * (0.5 + 0.5 * std::cos(6.283185307179586 * std::fmod(t, double(m.beat)) / m.beat)));
    }
    return p;
}

Frame frame(const Picture& p, float w, float h) {
    Frame f;
    const float inner_w = p.w - p.bleed[0] - p.bleed[2], inner_h = p.h - p.bleed[1] - p.bleed[3];
    const float sx = w / inner_w, sy = h / inner_h, k = std::min(1.f, std::min(sx, sy));
    const float kx = p.sliced ? k : sx, ky = p.sliced ? k : sy;       // une image d'un seul tenant s'étire en entier
    f.cells = p.sliced ? 3 : 1;
    f.x[0] = -p.bleed[0] * kx; f.x[3] = w + p.bleed[2] * kx;
    f.y[0] = -p.bleed[1] * ky; f.y[3] = h + p.bleed[3] * ky;
    f.x[1] = f.x[0] + p.slice[0] * p.w * kx; f.x[2] = f.x[3] - p.slice[2] * p.w * kx;
    f.y[1] = f.y[0] + p.slice[1] * p.h * ky; f.y[2] = f.y[3] - p.slice[3] * p.h * ky;
    const float along[4] = {0, p.slice[0], 1 - p.slice[2], 1}, down[4] = {0, p.slice[1], 1 - p.slice[3], 1};
    for (int i = 0; i < 4; ++i) { f.u[i] = p.uv[0] + along[i] * (p.uv[2] - p.uv[0]); f.v[i] = p.uv[1] + down[i] * (p.uv[3] - p.uv[1]); }
    return f;
}

}  // namespace aelyra::ui
