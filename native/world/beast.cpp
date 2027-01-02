#include "beast.h"

#include "fields.h"

namespace aelyra::world {
namespace {

uint32_t hex(const std::string& s) {
    uint32_t v = 0;
    for (char ch : s) if (ch != '#') v = v * 16 + uint32_t(ch <= '9' ? ch - '0' : (ch | 32) - 'a' + 10);
    return v & 0xFFFFFF;
}

struct Rig {
    Builder& b;
    int q;  // finesse
    // Marque les sommets ajoutés depuis `from` : phase et poids du mouvement.
    template <class F> void tag(size_t from, double phase, F weight) {
        for (size_t i = from; i < b.m.vertices(); ++i) {
            b.m.uv[i * 2] = float(phase);
            b.m.uv[i * 2 + 1] = float(weight(V3{b.m.pos[i * 3], b.m.pos[i * 3 + 1], b.m.pos[i * 3 + 2]}));
        }
    }
    void still(size_t from) { tag(from, 0, [](V3) { return 0.0; }); }
    void leg(V3 hip, V3 knee, V3 foot, double r, double phase, double swing) {
        const size_t from = b.m.vertices();
        b.tube({hip, knee, foot}, {r, r * 0.62, r * 0.42}, q ? 4 : 6, 0, 0, true);
        tag(from, phase, [&](V3 p) { return swing * sat((hip.z - p.z) / dmax(0.05, hip.z)); });
    }
};

void horns(Rig& g, const Mannequin& s, V3 top, double k) {
    Builder& b = g.b;
    const size_t from = b.m.vertices();
    for (int e = -1; e <= 1; e += 2) {
        const double y = e * k * 0.32;
        if (s.horn == "antlers" || s.horn == "bells") {
            b.pen = shade(s.second, 1.25);
            const V3 a = top + V3{0, y, k * 0.3}, m = a + V3{-0.35 * k, y * 1.6, k * 0.9}, t = m + V3{0.2 * k, y * 0.9, k * 0.8};
            b.tube({a, m, t}, {k * 0.1, k * 0.08, k * 0.02}, 4);
            b.tube({m, m + V3{0.6 * k, y * 0.5, k * 0.35}}, {k * 0.07, k * 0.02}, 4);
            if (s.horn == "bells") { b.pen = s.glow; b.blob(t + V3{0, 0, -k * 0.1}, {k * 0.16, k * 0.12, k * 0.12}, {0, 0, 1}, 6, 4); b.blob(m + V3{0.6 * k, y * 0.5, k * 0.2}, {k * 0.14, k * 0.1, k * 0.1}, {0, 0, 1}, 6, 4); }
        } else if (s.horn == "ram") {
            b.pen = shade(s.second, 1.2);
            std::vector<V3> l;
            std::vector<double> r;
            for (int i = 0; i <= 6; ++i) { double sn, cs; sincos(0.4 + i * 0.72, sn, cs); l.push_back(top + V3{-k * 0.5 * (1 - cs), y * (1.1 + 0.12 * i), k * (0.15 + 0.42 * sn)}); r.push_back(k * mix(0.2, 0.03, i / 6.0)); }
            b.tube(l, r, 5);
        } else if (s.horn == "ears") {
            b.pen = s.body;
            const bool hare = s.id == "fold_hare";
            b.tube({top + V3{-0.1 * k, y, k * 0.25}, top + V3{-0.35 * k, y * 1.3, k * (hare ? 1.4 : 0.6)}, top + V3{-0.75 * k, y * 1.5, k * (hare ? 1.9 : 0.85)}}, {k * 0.16, k * (hare ? 0.2 : 0.1), k * 0.01}, 4, 0, 0, false, 0.4);
        } else if (s.horn == "jaws") {
            b.pen = shade(s.second, 1.2);
            b.tube({top + V3{0.5 * k, y * 1.6, -k * 0.1}, top + V3{1.2 * k, y * 1.8, -k * 0.2}, top + V3{1.6 * k, y * 0.5, -k * 0.1}}, {k * 0.17, k * 0.12, k * 0.02}, 5);
        } else if (s.horn == "eyes") {
            b.pen = s.glow; b.blob(top + V3{0.62 * k, y, k * 0.12}, {k * 0.08, k * 0.08, k * 0.08}, {1, 0, 0}, 5, 4);
        }
    }
    g.still(from);
}

void quadruped(Rig& g, const Mannequin& s) {
    Builder& b = g.b;
    const double h = s.stance, r = s.girth * 0.5, z = h + r * 0.7;
    size_t from = b.m.vertices();
    b.pen = s.body;
    b.tube({{-0.44, 0, z}, {-0.36, 0, z}, {-0.12, 0, z + 0.03}, {0.16, 0, z}, {0.34, 0, z + 0.03}, {0.42, 0, z + 0.05}}, {r * 0.3, r * 0.86, r, r * 0.92, r * 0.8, r * 0.36}, g.q ? 6 : 10, 0, 0, true, 0.86);
    b.blob({-0.44, 0, z}, {r * 0.34, r * 0.34, r * 0.34}, {1, 0, 0}, 6, 4);
    const V3 chest{0.36, 0, z + r * 0.3}, top = chest + V3{s.neck * 0.62, 0, s.neck * 0.9};
    b.tube({chest, mix3(chest, top, 0.55) + V3{0.02, 0, 0}, top}, {r * 0.62, r * 0.44, s.head * 0.42}, g.q ? 5 : 8);
    b.blob(top + V3{s.head * 0.35, 0, 0}, {s.head * 0.8, s.head * 0.5, s.head * 0.52}, {1, 0, -0.22}, g.q ? 6 : 9, g.q ? 4 : 6);
    b.pen = s.second;
    b.blob(top + V3{s.head * 1.0, 0, -s.head * 0.2}, {s.head * 0.4, s.head * 0.3, s.head * 0.28}, {1, 0, -0.3}, 6, 4);
    if (s.tail > 0.02) b.tube({{-0.44, 0, z}, {-0.44 - s.tail * 0.5, 0, z - 0.02}, {-0.44 - s.tail, 0, z - s.tail * 0.32}}, {r * 0.4, r * 0.26, r * 0.05}, 5);
    // Dos : ce qui distingue l'espèce de loin.
    if (s.back == "leaves" || s.back == "plates" || s.back == "torn") for (int i = 0; i < 6; ++i) {
        const double x = -0.36 + 0.13 * i, up = s.back == "leaves" ? 0.2 : 0.11;
        b.pen = shade(s.second, i & 1 ? 1.1 : 0.95);
        b.tube({{x, 0, z + r * 0.7}, {x - 0.05, 0, z + r + up * 0.7}, {x - 0.12, 0, z + r + up}}, {r * 0.42, r * 0.34, 0.005}, 5, 0, 0, false, s.back == "leaves" ? 0.25 : 0.7);
    }
    if (s.back == "shell" || s.back == "garden") { b.pen = s.second; b.blob({-0.02, 0, z + r * 0.35}, {0.47, r * 1.2, r * 1.05}, {1, 0, 0}, g.q ? 8 : 13, g.q ? 5 : 8, 0.12, 3); }
    if (s.back == "garden") for (int i = 0; i < 5; ++i) { const V2 p = polar(i * 1.4, 0.2); b.pen = i & 1 ? s.glow : ink(0x7f9f55, Mat::Leaf); b.blob({p.x, p.y * 0.6, z + r * 1.4}, {0.09, 0.09, 0.11}, {0, 0, 1}, 6, 4, 0.3, uint32_t(i)); }
    if (s.back == "pack") for (int e = -1; e <= 1; e += 2) { b.pen = ink(0xa5523c, Mat::Cloth); b.block({-0.04, e * r * 1.05, z - r * 0.5}, 0.34, 0.12, r * 1.2, 0, 0.85, 0.03); b.pen = s.second; b.block({-0.04, 0, z + r * 0.8}, 0.3, r * 1.5, 0.07, 0, 0.9, 0.02); }
    if (s.back == "seeds") for (int i = 0; i < 22; ++i) { const double a = i * 2.4, u = -0.34 + 0.03 * i; double sn, cs; sincos(a, sn, cs); b.pen = shade(s.second, 0.85 + 0.02 * (i % 9)); b.blob({u, r * 0.8 * sn, z + r * (0.35 + 0.65 * dabs(cs))}, {0.06, 0.04, 0.04}, {0.3, sn, dabs(cs)}, 5, 3); }
    if (s.back == "stars") for (int i = 0; i < 9; ++i) { b.pen = s.glow; b.blob({-0.34 + 0.08 * i, (i % 3 - 1) * r * 0.5, z + r * 0.86}, {0.02, 0.02, 0.02}, {1, 0, 0}, 4, 3); }
    if (s.lit && s.back != "stars") { b.pen = s.glow; for (int e = -1; e <= 1; e += 2) b.blob(top + V3{s.head * 0.7, e * s.head * 0.42, s.head * 0.16}, {0.018, 0.018, 0.018}, {1, 0, 0}, 4, 3); }
    g.still(from);
    horns(g, s, top, s.head);
    b.pen = shade(s.body, 0.88);
    for (int i = 0; i < 4; ++i) {
        const double x = i < 2 ? 0.27 : -0.3, y = (i & 1 ? 1 : -1) * r * 0.62;
        g.leg({x, y, z - r * 0.2}, {x + (i < 2 ? 0.02 : -0.05), y, h * 0.52}, {x + (i < 2 ? 0 : 0.02), y, 0}, r * 0.34, (i == 0 || i == 3) ? 0 : 0.5, 0.12 + 0.1 * h);
    }
}

void crab(Rig& g, const Mannequin& s) {
    Builder& b = g.b;
    const double h = s.stance, r = s.girth * 0.5;
    const size_t from = b.m.vertices();
    b.pen = s.body;
    b.blob({0, 0, h + r * 0.35}, {0.34, r * 1.1, r * (s.tall ? 0.9 : 0.62)}, {1, 0, 0}, g.q ? 8 : 12, g.q ? 5 : 8, 0.1, 9);
    b.pen = s.second;
    if (s.back == "shell") b.blob({-0.08, 0, h + r * 0.8}, {0.44, r * 1.3, r * 0.95}, {1, 0, 0.35}, g.q ? 8 : 12, g.q ? 5 : 8, 0.3, 21);
    if (s.tall) b.blob({-0.34, 0, h + r * 0.7}, {0.3, r * 1.0, r * 1.05}, {1, 0, 0.3}, 10, 7);
    b.pen = s.lit ? s.glow : s.second;
    for (int e = -1; e <= 1; e += 2) b.blob({0.33, e * 0.07, h + r * 0.62}, {0.03, 0.03, 0.03}, {1, 0, 0}, 5, 4);
    for (int e = -1; e <= 1 && s.claws > 0; e += 2) {
        const double k = s.claws * (e > 0 ? 1 : 0.62);
        b.pen = s.body; b.tube({{0.24, e * r * 0.9, h}, {0.46, e * r * 1.5, h + 0.1}, {0.6, e * r * 1.1, h + 0.05}}, {0.05, 0.045, 0.05}, 5);
        b.pen = s.second; b.blob({0.68, e * r * 1.05, h + 0.06}, {0.14 * k, 0.07 * k, 0.09 * k}, {1, -0.3 * e, 0}, 7, 5);
    }
    g.still(from);
    b.pen = shade(s.body, 0.85);
    const int pairs = s.legs == 3 ? 3 : s.legs / 2;
    for (int i = 0; i < pairs; ++i) for (int e = -1; e <= 1; e += 2) {
        if (s.legs == 3 && i == 2 && e > 0) continue;
        if (s.legs == 3 && i > 0 && i < 2) continue;
        const double x = pairs > 1 ? mix(0.24, -0.26, double(i) / (pairs - 1)) : 0, w = s.legs == 3 && i == 2 ? 0 : 1, y = e * r * 0.8 * w;
        g.leg({x, y, h + r * 0.2}, {x * 1.35, e * (r + 0.18) * w, h * (s.tall ? 1.7 : 1.35) + 0.05}, {x * 1.8, e * (r + 0.32) * w, 0}, 0.045, (i * 0.27 + (e > 0 ? 0.5 : 0)), 0.09);
    }
}

void biped(Rig& g, const Mannequin& s) {
    // Longueur = taille debout.
    Builder& b = g.b;
    const double k = s.bulk;
    size_t from = b.m.vertices();
    b.pen = s.body;
    b.tube({{0, 0, 0.46}, {0, 0, 0.55}, {0.02, 0, 0.72}, {0, 0, 0.82}, {0, 0, 0.86}}, {0.1 * k, 0.12 * k, 0.15 * k, 0.12 * k, 0.05}, g.q ? 6 : 9, 0, 0, true, 0.72);
    if (s.robe) { b.pen = s.second; b.lathe({0, 0, 0.02}, {{0.2 * k, 0}, {0.16 * k, 0.25}, {0.115 * k, 0.5}}, g.q ? 7 : 11); }
    b.pen = s.second;
    if (s.head_kind == "plate") { b.blob({0.03, 0, 0.94}, {0.08, 0.075 * k, 0.09}, {1, 0, 0}, 8, 6); for (int i = 0; i < 3; ++i) { b.pen = shade(s.second, 0.9 + 0.12 * i); b.tube({{-0.02 - 0.05 * i, 0, 0.88 - 0.05 * i}, {-0.08 - 0.06 * i, 0, 1.0 - 0.06 * i}}, {0.12 * k, 0.02}, 6, 0, 0, false, 0.5); } }
    else if (s.head_kind == "hood") { b.lathe({0, 0, 0.84}, {{0.1, 0}, {0.095, 0.08}, {0.03, 0.2}, {0.001, 0.21}}, 8); b.pen = ink(0x17131a, Mat::Iron); b.blob({0.055, 0, 0.91}, {0.05, 0.05, 0.055}, {1, 0, 0}, 7, 5); }
    else if (s.head_kind == "masks") for (int i = 0; i < 5; ++i) { const V2 p = polar(-1.2 + 0.6 * i, 0.13); b.pen = i & 1 ? shade(s.body, 1.25) : s.body; b.blob({p.x, p.y, 0.96 + 0.05 * dsin(i * 2.0)}, {0.025, 0.06, 0.085}, {p.x, p.y, 0}, 7, 5); }
    else { b.pen = shade(s.body, 1.15); b.blob({0.02, 0, 0.94}, {0.075, 0.065, 0.085}, {1, 0, 0}, 8, 6); }
    if (s.lit) { b.pen = s.glow; for (int e = -1; e <= 1; e += 2) b.blob({0.1, e * 0.026, 0.935}, {0.012, 0.012, 0.012}, {1, 0, 0}, 4, 3); }
    g.still(from);
    for (int e = -1; e <= 1; e += 2) {
        b.pen = shade(s.body, 0.86);
        if (!s.robe) g.leg({0, e * 0.06 * k, 0.5}, {0.02, e * 0.07 * k, 0.26}, {0, e * 0.075 * k, 0}, 0.052 * k, e > 0 ? 0 : 0.5, 0.14);
        from = b.m.vertices();
        const V3 hand{0.17, e * 0.2 * k, 0.5};
        b.pen = s.body; b.tube({{0, e * 0.14 * k, 0.79}, {0.05, e * 0.2 * k, 0.63}, hand}, {0.045 * k, 0.036 * k, 0.026 * k}, 5, 0, 0, true);
        if (s.arms == "clubs") { b.pen = s.second; b.blob({0.2, e * 0.22 * k, 0.36}, {0.17, 0.1, 0.11}, {0.2, 0, 1}, 8, 6, 0.3, 4); }
        if (e > 0 && s.arms == "staff") { b.pen = ink(0x5b4433, Mat::Wood); b.tube({{hand.x, hand.y, 0.02}, {hand.x, hand.y, 1.12}}, {0.014, 0.012}, 5); b.pen = s.glow; b.blob({hand.x, hand.y, 1.14}, {0.05, 0.03, 0.03}, {0, 0, 1}, 6, 4); }
        if (e > 0 && s.arms == "bell") { b.pen = ink(0xa58a5c, Mat::Copper); b.lathe({hand.x, hand.y, 0.32}, {{0.085, 0}, {0.06, 0.1}, {0.025, 0.15}, {0.001, 0.16}}, 9); }
        if (e > 0 && s.arms == "mallet") { b.pen = ink(0x5b4433, Mat::Wood); b.tube({{hand.x - 0.1, hand.y, 0.35}, {hand.x + 0.16, hand.y, 0.85}}, {0.016, 0.016}, 5); b.block({hand.x + 0.17, hand.y, 0.82}, 0.1, 0.2, 0.1, 0, 1, 0.02); }
        if (e > 0 && s.arms == "quill") { b.pen = s.glow; b.tube({{hand.x, hand.y, 0.48}, {hand.x + 0.06, hand.y, 0.72}}, {0.008, 0.02}, 4, 0, 0, false, 0.3); }
        if (e > 0 && s.arms == "book") { b.pen = ink(0xe5dbc0, Mat::Paper); b.block({0.22, 0, 0.52}, 0.16, 0.24, 0.03, 0, 1, 0.01); }
        g.still(from);
    }
}

void wings(Rig& g, const Ink& pen, double root, double chord, double span, double sweep, double z, double beat, int panels = 5) {
    Builder& b = g.b;
    for (int e = -1; e <= 1; e += 2) {
        const size_t from = b.m.vertices();
        for (int i = 0; i < panels; ++i) {
            const double t0 = double(i) / panels, t1 = double(i + 1) / panels;
            auto lead = [&](double t) { return V3{root + chord * 0.5 - sweep * t * t, e * (0.03 + span * t), z + 0.05 * dsin(kPi * t)}; };
            auto trail = [&](double t) { return V3{root - chord * 0.5 * (1 - 0.75 * t * t) - sweep * t * t * 1.1, e * (0.03 + span * t), z + 0.03 * dsin(kPi * t)}; };
            b.pen = shade(pen, i & 1 ? 0.95 : 1.05);
            const V3 a = trail(t0), c = lead(t0), d = lead(t1), f = trail(t1);
            b.quad(a, c, d, f); b.quad(f, d, c, a);
        }
        g.tag(from, 0, [&](V3 p) { return -beat * dabs(p.y); });
    }
}

}  // namespace

bool load_mannequins(const Json& table, std::vector<Mannequin>& out, std::string& error) {
    const Fields book{"mannequins.json", error};
    if (!book.only(table, {"schema_version", "status", "notes", "species"}) || !book.list(table, "species", 1, 400)) return false;
    for (auto& s : table["species"].items) {
        Mannequin k;
        k.id = s["id"].str();
        const Fields f{"mannequins.json : " + (k.id.empty() ? std::string("mannequin sans nom") : k.id), error};
        if (k.id.empty() || !f.only(s, {"id", "plan", "body", "second", "glow", "stance", "girth", "neck", "head", "tail", "horn", "back", "arms", "legs", "claws", "bulk", "robe", "tall", "note"})) return f.refuse("id manque");
        for (auto& o : out) if (o.id == k.id) return f.refuse("ce mannequin existe déjà");
        if (!f.word(s, "plan", {"quadruped", "crab", "biped", "strider", "bird", "ray", "moth", "veil", "fish", "eel", "wisp", "mask", "pod", "husk"}, k.plan) || !f.word(s, "horn", {"antlers", "bells", "ears", "eyes", "jaws", "ram"}, k.horn, false)
            || !f.word(s, "back", {"garden", "leaves", "pack", "plates", "seeds", "shell", "stars", "torn"}, k.back, false) || !f.word(s, "arms", {"bell", "book", "clubs", "mallet", "quill", "staff"}, k.arms, false)) return false;
        for (const char* c : {"body", "second", "glow"}) if ((c[0] != 'g' || s.find(c)) && !Fields::color(s[c].str())) return f.refuse(std::string(c) + " : #rrggbb attendu");
        // La tête est une taille, ou un mot pour celles qui n'ont pas de visage.
        const Json& head = s["head"];
        if (head.kind == Json::String) { if (!f.word(s, "head", {"blank", "hood", "masks", "plate"}, k.head_kind)) return false; }
        else if (!f.number(s, "head", 0.02, 1, k.head, false)) return false;
        k.body = ink(hex(s["body"].str()), Mat::Skin); k.second = ink(hex(s["second"].str()), Mat::Skin);
        k.lit = !s["glow"].str().empty();
        k.glow = ink(hex(k.lit ? s["glow"].str() : s["second"].str()), Mat::Amber, k.lit ? 230 : 0);
        double robe = 0, tall = 0;
        k.bulk = 1; k.claws = 0; k.legs = 8;
        if (!f.number(s, "stance", 0.01, 3, k.stance, false) || !f.number(s, "girth", 0.02, 3, k.girth, false) || !f.number(s, "neck", 0, 3, k.neck, false) || !f.number(s, "tail", 0, 3, k.tail, false) || !f.number(s, "bulk", 0.2, 5, k.bulk, false)
            || !f.number(s, "claws", 0, 5, k.claws, false) || !f.whole(s, "legs", 2, 24, k.legs, false) || !f.number(s, "robe", 0, 1, robe, false) || !f.number(s, "tall", 0, 1, tall, false)) return false;
        k.robe = robe > 0; k.tall = tall > 0;
        out.push_back(k);
    }
    return true;
}

Mesh beast_mesh(const Mannequin& s, double length, int detail) {
    Mesh m;
    Builder b(m);
    b.place({0, 0, 0}, 0, length);
    Rig g{b, detail};
    const size_t from = 0;
    if (s.plan == "quadruped") quadruped(g, s);
    else if (s.plan == "crab") crab(g, s);
    else if (s.plan == "biped") biped(g, s);
    else if (s.plan == "strider") {
        const double h = s.stance;
        b.pen = s.body;
        b.tube({{-0.36, 0, h}, {-0.1, 0, h + 0.02}, {0.2, 0, h + 0.08}, {0.34, 0, h + 0.16}}, {0.02, 0.14, 0.13, 0.05}, detail ? 6 : 9);
        b.tube({{0.28, 0, h + 0.12}, {0.42, 0, h + 0.3}, {0.34, 0, h + 0.5}, {0.44, 0, h + 0.62}}, {0.06, 0.045, 0.035, 0.04}, 7);
        b.blob({0.47, 0, h + 0.63}, {0.075, 0.045, 0.045}, {1, 0, 0}, 7, 5);
        b.pen = s.second; b.tube({{0.52, 0, h + 0.63}, {0.72, 0, h + 0.56}, {0.8, 0, h + 0.48}}, {0.03, 0.02, 0.005}, 5);
        for (int e = -1; e <= 1; e += 2) b.tube({{0.12, e * 0.12, h + 0.06}, {-0.15, e * 0.15, h + 0.04}, {-0.42, e * 0.08, h - 0.02}}, {0.06, 0.09, 0.01}, 5, 0, 0, false, 0.35);
        if (s.lit) { b.pen = s.glow; b.blob({0.5, 0.04, h + 0.65}, {0.014, 0.014, 0.014}, {1, 0, 0}, 4, 3); }
        g.still(from);
        b.pen = shade(s.second, 1.1);
        for (int e = -1; e <= 1; e += 2) g.leg({0, e * 0.07, h}, {-0.07, e * 0.08, h * 0.52}, {0.02, e * 0.08, 0}, 0.035, e > 0 ? 0 : 0.5, 0.22);
    } else if (s.plan == "bird") {
        b.pen = s.body; b.tube({{-0.5, 0, 0}, {-0.25, 0, 0}, {0.1, 0, 0.02}, {0.36, 0, 0.05}, {0.48, 0, 0.05}}, {0.02, 0.09, 0.12 * s.bulk, 0.08, 0.015}, detail ? 5 : 8);
        b.pen = s.second; b.tube({{0.44, 0, 0.05}, {0.58, 0, 0.02}}, {0.028, 0.004}, 4);
        b.quad({-0.4, -0.02, 0}, {-0.4, 0.02, 0}, {-0.72, 0.13, 0.02}, {-0.72, -0.13, 0.02}); b.quad({-0.72, -0.13, 0.02}, {-0.72, 0.13, 0.02}, {-0.4, 0.02, 0}, {-0.4, -0.02, 0});
        g.still(from);
        wings(g, s.second, 0.06, 0.34 * s.bulk, 0.95 * s.bulk, 0.3, 0.04, 0.55);
    } else if (s.plan == "ray") {
        b.pen = s.body; b.blob({0, 0, 0}, {0.36, 0.2, 0.09}, {1, 0, 0}, detail ? 7 : 11, detail ? 5 : 7);
        b.pen = s.second; b.tube({{-0.3, 0, 0}, {-0.7, 0, 0.02}, {-1.1, 0, -0.04}}, {0.04, 0.02, 0.004}, 5);
        if (s.lit) { b.pen = s.glow; for (int e = -1; e <= 1; e += 2) b.blob({0.27, e * 0.1, 0.05}, {0.022, 0.022, 0.022}, {1, 0, 0}, 5, 4); }
        g.still(from);
        wings(g, s.body, 0.02, 0.62, 0.72, 0.28, 0.01, 0.4, 6);
    } else if (s.plan == "moth") {
        b.pen = s.second; b.blob({0, 0, 0}, {0.26, 0.09, 0.09}, {1, 0, 0}, 6, 5);
        if (s.lit) { b.pen = s.glow; b.blob({-0.2, 0, 0}, {0.12, 0.08, 0.08}, {1, 0, 0}, 5, 4); }
        g.still(from);
        wings(g, s.body, 0.12, 0.42, 0.62, -0.1, 0.03, 0.9, 3); wings(g, s.second, -0.16, 0.34, 0.44, 0.16, 0.0, 0.8, 3);
    } else if (s.plan == "veil") {
        b.pen = s.glow; b.blob({0, 0, 0.1}, {0.2, 0.34, 0.34}, {0, 0, 1}, 8, 5);
        g.still(from);
        for (int i = 0; i < 7; ++i) { const double a = i * kTau / 7; const size_t at = b.m.vertices(); b.pen = shade(s.body, i & 1 ? 1 : 1.12); b.tube({{0.3 * dcos(a), 0.3 * dsin(a), 0.08}, {0.36 * dcos(a), 0.36 * dsin(a), -0.35}, {0.24 * dcos(a + 0.3), 0.24 * dsin(a + 0.3), -0.8}}, {0.13, 0.11, 0.01}, 4, 0, 0, false, 0.15); g.tag(at, i / 7.0, [&](V3 p) { return 0.25 * sat(-p.z / length); }); }
    } else if (s.plan == "fish") {
        b.pen = s.body; b.blob({0, 0, 0}, {0.42, 0.1, 0.16}, {1, 0, 0}, 6, 5);
        b.pen = s.second; b.quad({-0.34, 0, 0}, {-0.62, 0, 0.18}, {-0.55, 0, 0}, {-0.62, 0, -0.18}); b.quad({-0.62, 0, -0.18}, {-0.55, 0, 0}, {-0.62, 0, 0.18}, {-0.34, 0, 0});
        g.still(from);
    } else if (s.plan == "eel") {
        std::vector<V3> l;
        std::vector<double> r;
        const int n = detail ? 7 : 14;
        for (int i = 0; i <= n; ++i) { const double u = double(i) / n; l.push_back({mix(-0.5, 0.42, u), 0.13 * dsin(u * 7), 0.06 + 0.42 * dpow(u, 4)}); r.push_back(0.075 * dpow(dsin(kPi * mix(0.04, 0.72, u)), 0.6)); }
        b.pen = s.body; b.tube(l, r, detail ? 5 : 8, 0, 0, true);
        b.blob(l.back() + V3{0.06, 0, 0}, {0.11, 0.065, 0.055}, {1, 0, -0.1}, 8, 5);
        b.pen = s.second; for (int i = 1; i < n; ++i) { const V3 p = l[size_t(i)]; b.tube({p + V3{0, 0, r[size_t(i)] * 0.8}, p + V3{-0.05, 0, r[size_t(i)] + 0.07}}, {0.035, 0.002}, 4, 0, 0, false, 0.2); }
        b.pen = s.glow; for (int e = -1; e <= 1; e += 2) b.blob(l.back() + V3{0.1, e * 0.045, 0.03}, {0.014, 0.014, 0.014}, {1, 0, 0}, 5, 3);
        g.still(from);
    } else if (s.plan == "wisp") {
        b.pen = s.glow; b.blob({0, 0, 0}, {0.3, 0.26, 0.26}, {0, 0, 1}, 9, 6, 0.25, 11);
        b.pen = ink(0xff8a3a, Mat::Amber, 200);
        for (int i = 0; i < 5; ++i) { const size_t at = b.m.vertices(); const double a = i * kTau / 5; b.tube({{0.16 * dcos(a), 0.16 * dsin(a), 0.1}, {0.2 * dcos(a), 0.2 * dsin(a), 0.42}, {0.06 * dcos(a), 0.06 * dsin(a), 0.75}}, {0.1, 0.07, 0.005}, 5); g.tag(at, i / 5.0, [&](V3 p) { return 0.3 * sat(p.z / length); }); }
    } else if (s.plan == "mask") {
        b.pen = s.body; b.blob({0, 0, 0}, {0.1, 0.36, 0.5}, {1, 0, 0}, detail ? 8 : 12, detail ? 5 : 8);
        b.pen = s.second; for (int e = -1; e <= 1; e += 2) b.blob({0.1, e * 0.14, 0.1}, {0.03, 0.09, 0.05}, {1, 0, 0}, 6, 4);
        b.blob({0.1, 0, -0.22}, {0.03, 0.12, 0.03}, {1, 0, 0}, 6, 4);
        b.pen = s.glow; b.blob({-0.18, 0, 0}, {0.1, 0.2, 0.3}, {1, 0, 0}, 7, 5);
        g.still(from);
    } else if (s.plan == "pod") {
        b.pen = s.body;
        b.tube({{0, 0, -0.1}, {0.05, 0, 0.3}, {-0.03, 0, 0.6}, {0.08, 0, 0.82}}, {0.12, 0.08, 0.07, 0.1}, detail ? 5 : 8);
        for (int i = 0; i < 6; ++i) { const double a = i * kTau / 6; b.pen = shade(s.body, i & 1 ? 0.9 : 1.1); b.tube({{0.05 * dcos(a), 0.05 * dsin(a), 0}, {0.35 * dcos(a), 0.35 * dsin(a), 0.22}, {0.62 * dcos(a), 0.62 * dsin(a), 0.08}}, {0.05, 0.12, 0.005}, 4, 0, 0, false, 0.25); }
        b.pen = s.second; b.blob({0.16, 0, 0.95}, {0.26, 0.2, 0.2}, {1, 0, 0.3}, detail ? 7 : 11, detail ? 5 : 7);
        b.pen = s.glow; b.blob({0.38, 0, 1.02}, {0.05, 0.1, 0.1}, {1, 0, 0.3}, 7, 4);
        g.still(from);
    } else {  // husk
        b.pen = s.body; b.blob({0, 0, 0.42}, {0.5, 0.34, 0.36}, {0.35, 0, 1}, detail ? 8 : 13, detail ? 6 : 9, 0.2, 31);
        b.pen = s.second; for (int i = 0; i < 5; ++i) { const double a = i * kTau / 5; b.tube({{0.26 * dcos(a), 0.26 * dsin(a), 0.1}, {0.4 * dcos(a), 0.4 * dsin(a), 0.5}, {0.2 * dcos(a), 0.2 * dsin(a), 0.95}}, {0.06, 0.05, 0.005}, 5); }
        b.pen = s.glow; b.blob({0.3, 0, 0.5}, {0.06, 0.05, 0.3}, {1, 0, 0}, 6, 5);
        g.still(from);
    }
    return m;
}

}  // namespace aelyra::world
