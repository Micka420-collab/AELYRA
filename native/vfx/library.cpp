// Lecture des fiches d'effets. Tout est vérifié ici : une clé inconnue, un nom mal écrit ou une formule fausse est refusé avec son emplacement.
#include "effects.h"

#include <algorithm>
#include <cmath>

namespace aelyra {
namespace vfx {
namespace {

const char* const PHASES[] = {"geste", "marque", "coup", "impact", "zone", "etat"};
const char* const PLACES[] = {"sol", "buste", "tete", "main", "gauche", "talon", "pointe", "cible", "pieds", "front", "zone", "coupe"};
const char* const FRAMES[] = {"sens", "monde", "arme", "coupe", "vers", "haut"};
const char* const ROLES[] = {"danger", "utile", "forme", "eclat", "detail", "ambiance"};
const char* const ELEMENTS[] = {"none", "stone", "sap", "frost", "fire", "storm", "echo"};
const size_t MAX_LAYERS = 80;   // par phase
const int MAX_COPIES = 64;
const int MAX_MODEL_DEPTH = 4;
const size_t MAX_ERRORS = 60;

template <size_t N>
int index_of(const char* const (&names)[N], const std::string& name) {
    for (size_t i = 0; i < N; ++i) if (name == names[i]) return static_cast<int>(i);
    return -1;
}

float linear(int byte) {
    float c = byte / 255.f;
    return c <= .04045f ? c / 12.92f : std::pow((c + .055f) / 1.055f, 2.4f);
}
bool hex_color(const std::string& s, Color& out) {
    if (s.size() != 7 || s[0] != '#') return false;
    int v[3] = {0, 0, 0};
    for (int i = 0; i < 6; ++i) {
        char c = s[i + 1];
        int d = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1;
        if (d < 0) return false;
        v[i / 2] = v[i / 2] * 16 + d;
    }
    out.r = linear(v[0]); out.g = linear(v[1]); out.b = linear(v[2]);
    return true;
}

}  // namespace

Element element_of(const std::string& affinity) {
    int i = index_of(ELEMENTS, affinity);
    return static_cast<Element>(i < 0 ? 0 : i);
}

float Cut::progress(float t) const {
    if (head.empty() || t <= head.front().first) return 0;
    for (size_t i = 1; i < head.size(); ++i) if (t < head[i].first) {
        const std::pair<float, float>&a = head[i - 1], &b = head[i];
        float v = a.second + (b.second - a.second) * (t - a.first) / (b.first - a.first);
        return v < 0 ? 0.f : v > 1 ? 1.f : v;
    }
    return 1;
}

bool Library::fail(const std::string& where, const std::string& why) {
    if (errors_.size() < MAX_ERRORS) errors_.push_back(where + " : " + why);
    return false;
}

int Library::palette_index(const std::string& name) const {
    for (size_t i = 0; i < palettes_.size(); ++i) if (palettes_[i].name == name) return static_cast<int>(i);
    return -1;
}

Color Library::color(const ColorRef& ref, uint8_t palette, uint8_t element) const {
    if (ref.kind == ColorRef::FIXED || palettes_.empty()) return ref.fixed;
    const Palette& p = palettes_[ref.kind == ColorRef::CLASS ? palette : element_palette_[element < ELEMENT_COUNT ? element : 0]];
    return ref.part == 0 ? p.core : ref.part == 1 ? p.tint : p.ink;
}

const Effect* Library::find(const std::string& id) const {
    for (const Effect& e : effects_) if (e.id == id) return &e;
    return nullptr;
}

bool Library::load_layers(const std::string& json) {
    Json root;
    if (!JsonReader::parse(json, root)) return fail("couches.json", "JSON illisible");
    size_t before = errors_.size();
    auto params = [&](const std::string& where, const Json& list, std::vector<ParamDef>& out) {
        for (auto& f : list.fields) {
            const std::vector<Json>& v = f.second.items;
            if (v.size() < 2 || v[0].kind != Json::String || v[0].text.size() != 2) { fail(where + "." + f.first, "attend [case, repos]"); continue; }
            int group = v[0].text[0] - 'A', part = std::string("xyzw").find(v[0].text[1]) == std::string::npos ? -1 : static_cast<int>(std::string("xyzw").find(v[0].text[1]));
            if (group < 0 || group > 3 || part < 0) { fail(where + "." + f.first, "case inconnue " + v[0].text); continue; }
            out.push_back({f.first, static_cast<uint8_t>(group * 4 + part), static_cast<float>(v[1].num())});
        }
    };
    for (auto& f : root["formes"].fields) {
        ShapeDef s;
        s.name = f.first;
        s.segment = f.second["fil"].truthy();
        s.solid = f.second["solide"].truthy();
        s.swarm = f.second["essaim"].truthy();
        params("formes." + f.first, f.second["valeurs"], s.params);
        shapes_.push_back(s);
    }
    for (auto& f : root["matieres"].fields) {
        MatterDef m;
        m.name = f.first;
        m.distorts = f.second["tord"].truthy();
        m.dark = f.second["sombre"].truthy();
        m.solid = f.second["solide"].truthy();
        m.danger = f.first == "danger";
        for (const Json& s : f.second["avec"].items) m.only.push_back(s.str());
        params("matieres." + f.first, f.second["valeurs"], m.params);
        if (m.danger) for (const ParamDef& p : m.params) { if (p.name == "allie") ally_slot_ = p.slot; if (p.name == "contraste") contrast_slot_ = p.slot; }
        matters_.push_back(m);
    }
    for (const Json& b : root["corps"].items) bodies_.push_back(b.str());
    if (shapes_.empty() || matters_.empty()) return fail("couches.json", "formes ou matieres absentes");
    return errors_.size() == before;
}

bool Library::load_style(const std::string& json) {
    Json root;
    if (!JsonReader::parse(json, root)) return fail("style.json", "JSON illisible");
    size_t before = errors_.size();
    auto read = [&](const std::string& name, const Json& j) {
        Palette p;
        p.name = name;
        if (!hex_color(j["coeur"].str(), p.core) || !hex_color(j["teinte"].str(), p.tint) || !hex_color(j["encre"].str(), p.ink)) fail("style.json " + name, "attend coeur, teinte et encre en #rrggbb");
        palettes_.push_back(p);
    };
    for (const char* group : {"classes", "voies", "elements", "palettes"}) for (auto& f : root[group].fields) read(f.first, f.second);
    read("danger", root["danger"]);
    for (int i = 0; i < ELEMENT_COUNT; ++i) {
        int k = palette_index(ELEMENTS[i]);
        if (k < 0) fail("style.json", std::string("élément absent : ") + ELEMENTS[i]);
        else element_palette_[i] = static_cast<uint8_t>(k);
    }
    if (palettes_.size() > 250) fail("style.json", "trop de palettes");
    return errors_.size() == before;
}

bool Library::load_cuts(const std::string& json) {
    Json root;
    if (!JsonReader::parse(json, root)) return fail("coupes.json", "JSON illisible");
    size_t before = errors_.size();
    for (auto& g : root["gestes"].fields) {
        std::vector<Cut> cuts;
        for (const Json& j : g.second.items) {
            Cut c;
            auto list = [&](const char* key, float* out, size_t n) {
                const std::vector<Json>& v = j[key].items;
                if (v.size() != n) { fail("coupes.json " + g.first, std::string(key) + " attend " + std::to_string(n) + " nombres"); return; }
                for (size_t i = 0; i < n; ++i) out[i] = static_cast<float>(v[i].num());
            };
            list("centre", c.centre, 3);
            list("tour", c.turn, 4);
            c.angle = static_cast<float>(j["angle"].num());
            c.opening = static_cast<float>(j["ouverture"].num());
            c.radius = static_cast<float>(j["rayon"].num(1));
            c.hollow = static_cast<float>(j["creux"].num(.5));
            for (const Json& h : j["tete"].items) if (h.items.size() == 2) {
                float t = static_cast<float>(h.items[0].num());
                if (!c.head.empty() && t <= c.head.back().first) { fail("coupes.json " + g.first, "avancée dans le désordre"); break; }
                c.head.emplace_back(t, static_cast<float>(h.items[1].num()));
            }
            cuts.push_back(c);
        }
        bool known = false;
        for (auto& e : cuts_) if (e.first == g.first) { e.second = cuts; known = true; }
        if (!known) cuts_.emplace_back(g.first, cuts);
    }
    return errors_.size() == before;
}

// Lit une fiche. Les modèles sont des groupes de couches réutilisables, dépliés sur place avec leurs propres valeurs.
class SheetReader {
public:
    SheetReader(Library& library) : l_(library) {}

    bool read(const Json& root) {
        size_t before = l_.errors_.size();
        for (auto& f : root["modeles"].fields) {
            if (find_model(f.first)) l_.fail(f.first, "modèle déjà connu");
            else l_.models_.emplace_back(f.first, f.second);
        }
        std::string palette = root["palette"].str().empty() ? "none" : root["palette"].str();
        for (auto& f : root["effets"].fields) {
            if (l_.find(f.first)) { l_.fail(f.first, "effet déjà connu"); continue; }
            size_t errors = l_.errors_.size();
            Effect e;
            e.id = f.first;
            where_ = f.first;
            effect(f.second, palette, e);
            if (l_.errors_.size() == errors) l_.effects_.push_back(e);
        }
        return l_.errors_.size() == before;
    }

private:
    Library& l_;
    std::string where_;
    const Json age_ = [] { Json j; j.kind = Json::String; j.text = "a"; return j; }();

    bool fail(const std::string& why) { return l_.fail(where_, why); }
    const Json* find_model(const std::string& name) const {
        for (auto& m : l_.models_) if (m.first == name) return &m.second;
        return nullptr;
    }
    bool formula(const Json& j, const Macros& macros, Formula& out) {
        if (j.kind == Json::Null) return true;
        if (j.kind == Json::Number) { out = Formula(); out.value = static_cast<float>(j.number); return true; }
        if (j.kind != Json::String) return fail("attend un nombre ou une formule");
        std::string error;
        return l_.book_.compile(j.text, macros, out, error) || fail("« " + j.text + " » " + error);
    }
    // Un départ s'écrit dans le temps du modèle ; « _total » porte le décalage des modèles qui l'entourent.
    bool start(const Json& j, const Macros& macros, Formula& out) {
        bool shifted = false;
        for (auto& m : macros) shifted = shifted || m.first == "_total";
        if (!shifted) return formula(j, macros, out);
        Formula own;
        if (!formula(j, macros, own)) return false;
        Macros both = macros;
        both.emplace_back("_own", own);
        std::string error;
        return l_.book_.compile("_total+_own", both, out, error) || fail(error);
    }
    bool vec3(const Json& j, const Macros& macros, Formula* out) {
        if (j.kind == Json::Null) return true;
        if (j.items.size() != 3) return fail("attend trois valeurs");
        for (int i = 0; i < 3; ++i) formula(j.items[i], macros, out[i]);
        return true;
    }
    bool color(const Json& j, ColorRef& out) {
        if (j.kind == Json::Null) return true;
        if (j.items.size() == 3) { out = ColorRef(); out.fixed.r = static_cast<float>(j.items[0].num()); out.fixed.g = static_cast<float>(j.items[1].num()); out.fixed.b = static_cast<float>(j.items[2].num()); return true; }
        const std::string& s = j.str();
        if (!s.empty() && s[0] == '#') { out = ColorRef(); return hex_color(s, out.fixed) || fail("couleur illisible " + s); }
        size_t dot = s.find('.');
        if (dot == std::string::npos) return fail("couleur inconnue « " + s + " »");
        return named(s.substr(0, dot), s.substr(dot + 1), out);
    }
    bool named(const std::string& name, const std::string& part, ColorRef& out) {
        int k = part == "coeur" ? 0 : part == "teinte" ? 1 : part == "encre" ? 2 : -1;
        if (k < 0) return fail("couleur inconnue « " + name + "." + part + " »");
        out = ColorRef();
        out.part = static_cast<uint8_t>(k);
        if (name == "classe") { out.kind = ColorRef::CLASS; return true; }
        if (name == "element") { out.kind = ColorRef::ELEMENT; return true; }
        int p = l_.palette_index(name);
        if (p < 0) return fail("palette inconnue « " + name + " »");
        const Palette& q = l_.palettes_[p];
        out.fixed = k == 0 ? q.core : k == 1 ? q.tint : q.ink;
        return true;
    }
    static bool one_of(const std::string& key, std::initializer_list<const char*> keys) {
        for (const char* k : keys) if (key == k) return true;
        return false;
    }
    bool spot(const Json& j, bool live, const Macros& macros, Spot& out) {
        out.live = j.find("suit") ? j["suit"].truthy() : live;
        out.live_end = j["vers_suit"].truthy();
        out.grounded = j["au_sol"].truthy();
        const Json& where = j["ou"];
        auto place = [&](const std::string& name, uint8_t& to) {
            int k = index_of(PLACES, name);
            if (k < 0) return fail("endroit inconnu « " + name + " »");
            to = static_cast<uint8_t>(k);
            return true;
        };
        if (where.kind == Json::Array) {  // entre deux endroits : [de, vers, part]
            if (where.items.size() != 3) return fail("« ou » attend un nom, ou [de, vers, part]");
            place(where.items[0].str(), out.place);
            place(where.items[1].str(), out.place2);
            out.has_mix = true;
            formula(where.items[2], macros, out.mix);
        } else if (where.kind != Json::Null) place(where.str(), out.place);
        if (out.place == PLACE_CUT || out.place2 == PLACE_CUT) { out.place2 = PLACE_GROUND; out.frame = FRAME_CUT; if (out.has_mix) fail("la coupe ne se mélange pas à un autre endroit"); }
        if (j.find("repere")) {
            int k = index_of(FRAMES, j["repere"].str());
            if (k < 0) return fail("repère inconnu « " + j["repere"].str() + " »");
            out.frame = static_cast<uint8_t>(k);
        }
        if (j.find("vers")) {
            place(j["vers"].str(), out.toward);
            if (out.toward == PLACE_CUT) fail("« vers » ne prend pas la coupe");
            if (!j.find("repere")) out.frame = FRAME_TOWARD;
        }
        if (out.frame == FRAME_TOWARD && out.toward >= PLACE_COUNT) fail("le repère « vers » demande « vers »");
        out.cut = static_cast<uint8_t>(j["coupe"].num());
        vec3(j["decale"], macros, out.offset);
        vec3(j["tour"], macros, out.turn);
        return true;
    }

    void layer(const Json& j, bool live, const Macros& macros, PhaseDef& out) {
        LayerDef d;
        int shape = -1, matter = -1;
        for (size_t i = 0; i < l_.shapes_.size(); ++i) if (l_.shapes_[i].name == j["forme"].str()) shape = static_cast<int>(i);
        for (size_t i = 0; i < l_.matters_.size(); ++i) if (l_.matters_[i].name == j["matiere"].str()) matter = static_cast<int>(i);
        if (shape < 0) { fail("forme inconnue « " + j["forme"].str() + " »"); return; }
        if (matter < 0) { fail("matière inconnue « " + j["matiere"].str() + " »"); return; }
        d.shape = static_cast<uint8_t>(shape);
        d.matter = static_cast<uint8_t>(matter);
        const ShapeDef& s = l_.shapes_[shape];
        const MatterDef& m = l_.matters_[matter];
        if (s.solid != m.solid) { fail(s.solid ? "la forme « " + s.name + " » est un solide : il lui faut une matière solide" : "la matière « " + m.name + " » ne va que sur un solide"); return; }
        if (!m.only.empty() && std::find(m.only.begin(), m.only.end(), s.name) == m.only.end()) { fail("la matière « " + m.name + " » ne va que sur : " + m.only.front()); return; }
        for (const ParamDef& a : s.params) for (const ParamDef& b : m.params) if (a.slot == b.slot) { fail("la forme « " + s.name + " » et la matière « " + m.name + " » se disputent une case (" + a.name + ", " + b.name + ")"); return; }
        d.segment = s.segment;
        for (Formula& f : d.slot) f = Formula();
        for (const ParamDef& p : s.params) {
            d.slot[p.slot].value = p.rest;
            if (p.name == "temps") formula(age_, macros, d.slot[p.slot]);  // l'horloge des grains est l'âge de la couche, sauf avis contraire
        }
        for (const ParamDef& p : m.params) d.slot[p.slot].value = p.rest;
        d.life.value = 1;
        d.gain.value = 1;
        d.opacity.value = 1;
        d.soft.value = .12f;
        d.seed.value = .5f;
        d.grains.value = s.swarm ? 24.f : 0.f;
        for (int part = 0; part < 3; ++part) { ColorRef& c = part == 0 ? d.core : part == 1 ? d.tint : d.ink; c.kind = ColorRef::CLASS; c.part = static_cast<uint8_t>(part); }
        spot(j, live, macros, d.spot);
        if (j.find("couleurs")) { named(j["couleurs"].str(), "coeur", d.core); named(j["couleurs"].str(), "teinte", d.tint); named(j["couleurs"].str(), "encre", d.ink); }
        start(j["de"], macros, d.start);
        for (auto& f : j.fields) {
            const std::string& k = f.first;
            const Json& v = f.second;
            if (one_of(k, {"de", "forme", "matiere", "ou", "vers", "repere", "coupe", "decale", "tour", "suit", "vers_suit", "au_sol", "couleurs", "note"})) continue;
            if (k == "vie") formula(v, macros, d.life);
            else if (k == "gain") formula(v, macros, d.gain);
            else if (k == "opacite") formula(v, macros, d.opacity);
            else if (k == "doux") formula(v, macros, d.soft);
            else if (k == "graine") formula(v, macros, d.seed);
            else if (k == "nombre") { if (!s.swarm) fail(s.name + " n'a pas de « nombre », utiliser « copies »"); formula(v, macros, d.grains); }
            else if (k == "coeur") color(v, d.core);
            else if (k == "teinte") color(v, d.tint);
            else if (k == "encre") color(v, d.ink);
            else if (k == "ordre") d.order = static_cast<float>(v.num(5));
            else if (k == "niveau") { d.quality = static_cast<uint8_t>(v.num()); if (v.num() < 0 || v.num() > 4) fail("« niveau » va de 0 à 4"); }
            else if (k == "copies") { if (v.num() < 1 || v.num() > MAX_COPIES) fail("« copies » va de 1 à 64"); else d.copies = static_cast<uint8_t>(v.num()); }
            else if (k == "role") { int r = index_of(ROLES, v.str()); if (r < 0) fail("rôle inconnu « " + v.str() + " »"); else d.role = static_cast<uint8_t>(r); }
            else if (k == "jusqua") { if (!s.segment) fail("« jusqua » ne sert qu'aux fils"); d.has_reach = true; vec3(v, macros, d.reach); }
            else {
                bool known = false;
                for (const std::vector<ParamDef>* list : {&s.params, &m.params}) for (const ParamDef& p : *list) if (p.name == k) { formula(v, macros, d.slot[p.slot]); known = true; }
                if (!known) fail("valeur inconnue « " + k + " » pour " + s.name + " + " + m.name);
            }
        }
        if (d.segment && !d.has_reach && d.spot.toward >= PLACE_COUNT) fail("un fil demande « vers » ou « jusqua »");
        if (d.role == ROLE_FLASH) out.flashes = true;
        out.layers.push_back(d);
        if (out.layers.size() > MAX_LAYERS) fail("trop de couches dans une phase");
    }

    void check(const Json& j, std::initializer_list<const char*> keys) {
        for (auto& f : j.fields) if (!one_of(f.first, keys)) fail("clé inconnue « " + f.first + " »");
    }

    void group(const Json& j, bool live, Macros macros, PhaseDef& out, int depth) {
        for (auto& f : j["formules"].fields) { Formula v; if (formula(f.second, macros, v)) macros.emplace_back(f.first, v); }
        for (const Json& c : j["couches"].items) {
            if (!c.find("modele")) { layer(c, live, macros, out); continue; }
            check(c, {"modele", "de", "avec", "note"});
            const Json* m = find_model(c["modele"].str());
            if (!m) { fail("modèle inconnu « " + c["modele"].str() + " »"); continue; }
            if (depth >= MAX_MODEL_DEPTH) { fail("modèles trop imbriqués"); continue; }
            Macros inner = macros;
            for (auto& f : c["avec"].fields) { Formula v; if (formula(f.second, macros, v)) inner.emplace_back(f.first, v); }
            if (c.find("de")) {
                Formula v, shifted, total;
                std::string error;
                if (formula(c["de"], macros, v) && start(c["de"], macros, total)) {
                    Macros both = macros;
                    both.emplace_back("_de", v);
                    if (l_.book_.compile("t-_de", both, shifted, error)) inner.emplace_back("t", shifted);
                    else fail(error);
                    inner.emplace_back("_total", total);
                }
            }
            std::string outer = where_;
            where_ += " > " + c["modele"].str();
            group(*m, live, inner, out, depth + 1);
            where_ = outer;
        }
        for (const Json& c : j["lampes"].items) {
            check(c, {"ou", "vers", "repere", "coupe", "decale", "tour", "suit", "au_sol", "de", "vie", "rayon", "force", "couleur", "niveau", "note"});
            LightDef d;
            spot(c, live, macros, d.spot);
            d.life.value = 1; d.radius.value = 5; d.power.value = 5; d.color.kind = ColorRef::CLASS;
            start(c["de"], macros, d.start); formula(c["vie"], macros, d.life); formula(c["rayon"], macros, d.radius); formula(c["force"], macros, d.power);
            color(c["couleur"], d.color);
            d.quality = static_cast<uint8_t>(c["niveau"].num(1));
            out.lights.push_back(d);
        }
        for (const Json& c : j["sons"].items) {
            check(c, {"son", "ou", "decale", "suit", "au_sol", "de", "force", "note"});
            SoundDef d;
            spot(c, live, macros, d.spot);
            d.volume.value = 1;
            start(c["de"], macros, d.start); formula(c["force"], macros, d.volume);
            const std::string& name = c["son"].str();
            if (name.empty()) { fail("son sans nom"); continue; }
            size_t k = 0;
            while (k < l_.sounds_.size() && l_.sounds_[k] != name) ++k;
            if (k == l_.sounds_.size()) l_.sounds_.push_back(name);
            d.name = static_cast<uint16_t>(k);
            out.sounds.push_back(d);
        }
        for (const Json& c : j["secousses"].items) {
            check(c, {"de", "force", "usure", "note"});
            ShakeDef d;
            d.force.value = .03f; d.decay.value = 14;
            start(c["de"], macros, d.start); formula(c["force"], macros, d.force); formula(c["usure"], macros, d.decay);
            out.shakes.push_back(d);
        }
        for (const Json& c : j["corps"].items) {
            check(c, {"effet", "qui", "de", "vie", "force", "couleurs", "couleur", "note"});
            BodyDef d;
            size_t k = 0;
            while (k < l_.bodies_.size() && l_.bodies_[k] != c["effet"].str()) ++k;
            if (k == l_.bodies_.size()) { fail("effet de corps inconnu « " + c["effet"].str() + " »"); continue; }
            d.effect = static_cast<uint8_t>(k);
            d.target = c["qui"].str() == "cible";
            d.life.value = 1; d.force.value = 1;
            for (int part = 0; part < 3; ++part) { ColorRef& r = part == 0 ? d.core : part == 1 ? d.tint : d.ink; r.kind = ColorRef::CLASS; r.part = static_cast<uint8_t>(part); }
            start(c["de"], macros, d.start); formula(c["vie"], macros, d.life); formula(c["force"], macros, d.force);
            if (c.find("couleurs")) { named(c["couleurs"].str(), "coeur", d.core); named(c["couleurs"].str(), "teinte", d.tint); named(c["couleurs"].str(), "encre", d.ink); }
            color(c["couleur"], d.tint);
            out.bodies.push_back(d);
        }
        for (const Json& c : j["arrets"].items) {
            check(c, {"de", "duree", "rattrapage", "note"});
            StopDef d;
            d.at = static_cast<float>(c["de"].num()); d.hold = static_cast<float>(c["duree"].num(.03)); d.catch_up = static_cast<float>(c["rattrapage"].num(.12));
            if (d.hold < 0 || d.hold > .15f || d.catch_up < d.hold) fail("arrêt : durée de 0 à 0,15 s, rattrapage au moins aussi long");
            if (!out.stops.empty() && d.at < out.stops.back().at + out.stops.back().hold + out.stops.back().catch_up) fail("arrêts qui se chevauchent");
            out.stops.push_back(d);
        }
        if (const Json* c = j.find("ecran")) {
            check(*c, {"ou", "decale", "suit", "choc", "flou", "aberration", "nuit", "note"});
            if (out.has_screen) fail("un seul « ecran » par phase");
            out.has_screen = true;
            spot(*c, live, macros, out.screen_spot);
            formula((*c)["choc"], macros, out.shock); formula((*c)["flou"], macros, out.radial); formula((*c)["aberration"], macros, out.aberration); formula((*c)["nuit"], macros, out.night);
            if (c->find("choc")) out.flashes = true;
        }
    }

    void effect(const Json& j, const std::string& sheet_palette, Effect& e) {
        std::string outer = where_;
        for (auto& f : j.fields) if (index_of(PHASES, f.first) < 0 && !one_of(f.first, {"nom", "palette", "geste_nom", "contact", "incantation", "formules", "note"})) fail("clé inconnue « " + f.first + " »");
        e.name = j["nom"].str();
        e.gesture = j["geste_nom"].str().empty() ? e.id : j["geste_nom"].str();
        e.contact = static_cast<float>(j["contact"].num());
        e.cast = static_cast<float>(j["incantation"].num());
        if (e.contact < 0 || e.contact > .15f) fail("« contact » va de 0 à 0,15 s : au-delà, le coup paraîtrait en retard sur la règle");
        std::string palette = j["palette"].str().empty() ? sheet_palette : j["palette"].str();
        int p = l_.palette_index(palette);
        if (p < 0) fail("palette inconnue « " + palette + " »");
        else e.palette = static_cast<uint8_t>(p);
        for (auto& c : l_.cuts_) if (c.first == e.gesture) e.cuts = c.second;
        Macros macros;
        for (auto& f : j["formules"].fields) { Formula v; if (formula(f.second, macros, v)) macros.emplace_back(f.first, v); }
        for (int i = 0; i < PHASE_COUNT; ++i) {
            const Json* q = j.find(PHASES[i]);
            if (!q) continue;
            where_ = outer + "." + PHASES[i];
            check(*q, {"formules", "couches", "lampes", "sons", "secousses", "corps", "arrets", "ecran", "fondu", "note"});
            PhaseDef& d = e.phase[i];
            d.used = true;
            d.fade = static_cast<float>((*q)["fondu"].num(i == PHASE_GESTURE || i == PHASE_MARK ? .15 : .35));
            group(*q, i == PHASE_GESTURE || i == PHASE_STATE, macros, d, 0);
            for (const LayerDef& x : d.layers) if (x.spot.frame == FRAME_CUT && x.spot.cut >= e.cuts.size()) { fail("coupe absente pour le geste " + e.gesture); break; }
        }
        where_ = outer;
    }
};

bool Library::load_sheet(const std::string& json) {
    Json root;
    if (!JsonReader::parse(json, root)) return fail("fiche", "JSON illisible");
    if (shapes_.empty() || palettes_.empty()) return fail("fiche", "charger d'abord couches.json et style.json");
    return SheetReader(*this).read(root);
}

}  // namespace vfx
}  // namespace aelyra
