// Essais des écrans portables, sans moteur de jeu.
//
//   interface_test fiches donnees [graine] [Ecran]
//
// `fiches` : dossier design/interface. `donnees` : dossier écrit par `python -m tools.interface.donnees`.
// Chaque texte, image ou état écrit par le C++ doit viser un widget réel de la fiche, du bon genre et avec un style connu.
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <sstream>

#include "../pieces.h"
#include "../screens.h"
#include "../layout.h"
#include "kit.h"

namespace aelyra::ui::test {

void atlas(const Case& c);
void bank(const Case& c);
void estates(const Case& c);
void guild(const Case& c);
void home(const Case& c);
void inventory(const Case& c);
void journal(const Case& c);
void market(const Case& c);
void mounts(const Case& c);
void settings(const Case& c);
void pieces(const Catalog& catalog);

namespace {

int failures = 0, checks = 0;

struct Entry { const char* id; void (*run)(const Case&); };
constexpr Entry kCases[] = {
    {"Banque", bank},
    {"Carte", atlas},
    {"Demeure", home},
    {"Domaines", estates},
    {"Guilde", guild},
    {"Inventaire", inventory},
    {"Journal", journal},
    {"Marche", market},
    {"Montures", mounts},
    {"Reglages", settings},
};

std::string read(const std::string& path) {
    std::ifstream f(path, std::ios::binary);
    std::stringstream s;
    s << f.rdbuf();
    return s.str();
}

void walk(const Json& w, Sheet& out) {
    if (!w["name"].str().empty()) {
        Node n;
        n.type = w["type"].str(); n.hit = w["hit"].truthy(); n.turns = w["turns"].truthy();
        for (auto& s : w["styles"].fields) n.styles.insert(s.first);
        out[w["name"].str()] = n;
    }
    for (auto& c : w["children"].items) walk(c, out);
}

void helpers() {
    std::string id; int slot = -1;
    check(Focus::parse("Ligne_03_Titre", id, slot) && id == "Ligne" && slot == 3, "parse Ligne_03_Titre");
    check(Focus::parse("Case_120", id, slot) && slot == 120, "parse Case_120");
    check(Focus::parse("Butin_00", id, slot) && slot == 0, "parse Butin_00");
    for (const char* bad : {"", "_", "Ligne", "Ligne_", "Ligne_3", "Ligne_ab", "_03", "Ligne_03x"}) check(!Focus::parse(bad, id, slot), std::string("parse doit refuser ") + bad);
    check(fold("Épée d’Oréa, ŒUVRE À ÇA") == "epee d'orea, oeuvre a ca", "fold : " + fold("Épée d’Oréa, ŒUVRE À ÇA"));
    check(contains(fold("Les murmures du quai"), "quai mur") && !contains("quai", "quais"), "recherche par mots");
    check(number(12500) == "12\u202F500" && number(-1000) == "−1\u202F000" && number(7) == "7" && number(999) == "999", "nombres");
    check(plural(0, "pièce", "pièces") == "0\u00A0pièce" && plural(2, "pièce", "pièces") == "2\u00A0pièces", "pluriel français");

    Focus f;
    f.add({"Grille", 4, 3, "", "Bas", "", "Cote"}); f.add({"Bas", 1, 1, "Grille", "", "", ""}); f.add({"Cote", 1, 1, "", "", "Grille", "Loin"}); f.add({"Loin", 1, 1, "", "", "Cote", ""});
    f.resize("Grille", 18); f.resize("Bas", 1); f.resize("Loin", 1);
    for (int i = 0; i < 4; ++i) check(f.move(Act::Down), "descendre dans la grille");
    check(f.zone("Grille").at == 16 && f.zone("Grille").top == 2, "la grille défile avec le choix");
    check(f.move(Act::Right) && f.zone("Grille").at == 17, "avancer dans une rangée incomplète");
    check(f.move(Act::Down) && f.on("Bas"), "sortir de la grille par le bas");
    check(f.move(Act::Up) && f.on("Grille", 17), "revenir au même choix");
    check(f.move(Act::Right) && f.on("Loin"), "traverser un groupe vide");
    f.resize("Loin", 0);
    check(f.on("Grille"), "un groupe vidé rend le choix à un autre");
    f.resize("Grille", 2);
    check(f.zone("Grille").at == 1 && f.zone("Grille").top == 0, "une grille réduite garde un choix valable");
    f.zone("Inconnue").count = 9;
    check(f.zone("Inconnue").count == 0, "un groupe inconnu reste vide");
}

// L'arbre que construit Unreal est celui de la fiche : mêmes noms, mêmes états, parents avant enfants.
void built(const std::string& id, const Json& page, const Sheet& named) {
    Layout tree;
    std::string error;
    const bool ok = tree.load(page, error);
    check(ok, "fiche constructible : " + error);
    if (!ok) return;
    check(tree.screen == id && tree.width == 1536 && tree.height == 864 && tree.named.size() == named.size(), id + " : tous les noms sont dans l'arbre");
    size_t hits = 0;
    for (auto& [name, n] : named) {
        auto it = tree.named.find(name);
        check(it != tree.named.end() && tree.nodes[size_t(it->second)].looks.size() == n.styles.size() && tree.nodes[size_t(it->second)].hit == n.hit, id + " : " + name);
        hits += n.hit;
    }
    check(tree.hits.size() == hits, id + " : toutes les zones sensibles");
    for (size_t i = 0; i < tree.nodes.size(); ++i) check(tree.nodes[i].parent < int(i) && (i == 0) == (tree.nodes[i].parent < 0), id + " : parent avant enfant");
}

void layouts() {
    auto load = [](const std::string& root, std::string& error, Layout& out) {
        Json page;
        return JsonReader::parse("{\"schema_version\":1,\"screen\":\"Essai\",\"size\":[100,50],\"pools\":{},\"texts\":{\"T\":{\"size\":17,\"weight\":\"Bold\",\"color\":\"#F5DCAE80\"}},\"root\":" + root + "}", page) && out.load(page, error);
    };
    Layout t;
    std::string error;
    check(load(R"({"type":"CanvasPanel","children":[{"type":"Image","name":"Haut","hit":true,"slot":{"x":1,"y":2,"w":3,"z":2}},{"type":"Overlay","hit":true,"name":"Bas","children":[{"type":"Image","hit":true,"name":"Dedans"}]}]})", error, t), error);
    check(t.hits.size() == 3 && t.nodes[size_t(t.hits[0])].name == "Bas" && t.nodes[size_t(t.hits[1])].name == "Dedans" && t.nodes[size_t(t.hits[2])].name == "Haut", "le dessus passe avant le dessous");
    check(t.nodes[1].slot.sized_w && !t.nodes[1].slot.sized_h && t.fonts["T"].bold && t.fonts["T"].color.a > .5f && t.fonts["T"].color.a < .51f, "taille et police lues");
    for (const char* bad : {R"({"type":"Bouton"})", R"({"type":"TextBlock","font":"X"})", R"({"type":"SizeBox"})", R"({"type":"Image","hit":true})", R"({"type":"Image","color":"rouge"})",
                            R"({"type":"Image","children":[{"type":"Image"}]})", R"({"type":"Overlay","children":[{"type":"Image","name":"A"},{"type":"Image","name":"A"}]})", R"({"type":"Image","slot":{"pad":[1,2]}})"})
        check(!load(bad, error, t) && !error.empty(), std::string("fiche refusée : ") + bad);
    check(t.nodes.size() == 4, "une fiche refusée laisse la précédente en place");
    for (const char* bad : {R"({"type":"Image","enter":{"ms":0}})", R"({"type":"Image","enter":{"ms":300,"after":-1}})", R"({"type":"Image","pulse":{"ms":200,"low":0.5}})", R"({"type":"Image","pulse":{"ms":2000,"low":2}})",
                            R"({"type":"Image","opacity":0.5,"pulse":{"ms":2000,"low":0.5}})", R"({"type":"Image","turns":true,"enter":{"ms":300}})", R"({"type":"Image","name":"A","styles":{"Vif":{"scale":2}},"enter":{"ms":300}})"})
        check(!load(bad, error, t) && error.find("mouvement") != std::string::npos, std::string("mouvement refusé : ") + bad);
    check(load(R"({"type":"Overlay","children":[{"type":"Image","enter":{"after":200,"ms":400,"y":20,"scale":1.5},"pulse":{"ms":2000,"low":0.4}},{"type":"Image","enter":{"ms":100,"x":-8}}]})", error, t), error);
    const Motion &both = t.nodes[1].motion, &slide = t.nodes[2].motion;
    const Pose hidden = pose(both, 0), landed = pose(both, 600), dim = pose(both, 1600), again = pose(both, 2600), still = pose(Motion(), 0);
    check(!t.nodes[0].motion.moves() && both.moves() && still.done && still.opacity == 1 && still.scale == 1, "sans mouvement, rien ne bouge");
    check(hidden.opacity == 0 && hidden.y == 20 && hidden.scale == 1.5f && !hidden.done, "attend son tour hors de vue");
    check(landed.opacity == 1 && landed.y == 0 && landed.scale == 1 && !landed.done, "arrivé à sa place, il se met à battre");
    check(std::abs(dim.opacity - .4f) < 1e-4f && std::abs(again.opacity - 1) < 1e-4f, "le battement descend puis remonte");
    float last = -9;
    for (double at = 0; at <= 100; at += 5) { const Pose p = pose(slide, at); check(p.x >= last && p.x <= 0 && p.opacity >= 0 && p.opacity <= 1, "l'entrée ne revient jamais en arrière"); last = p.x; }
    check(pose(slide, 100).done && pose(slide, 1e9).x == 0 && !pose(slide, 99).done, "une entrée finie ne demande plus rien");
    std::map<std::string, Picture> pictures;
    Json data;
    check(JsonReader::parse(R"({"images":{"UI/Cadre":{"size":[64,32],"slices":[0.25,0.1,0.25,0.1],"uv":[0.25,0,0.5,1],"bleed":[8,4,8,4]},"UI/Fond":{"size":[8,8]}}})", data) && load_pictures(data, pictures, error), error);
    check(pictures["UI/Cadre"].sliced && !pictures["UI/Fond"].sliced && pictures["UI/Cadre"].uv[0] == .25f && pictures["UI/Fond"].uv[2] == 1, "images lues");
    // La partie visible remplit la case ; l'ombre déborde ; les bords rapetissent ensemble sans se croiser.
    const Picture& cadre = pictures["UI/Cadre"];                        // 64 × 32, partie visible 48 × 24
    const Frame wide = frame(cadre, 200, 24), small = frame(cadre, 12, 12), whole = frame(pictures["UI/Fond"], 30, 10);
    check(wide.x[0] == -8 && wide.x[3] == 208 && wide.x[1] == 8 && wide.x[2] == 192 && wide.y[0] == -4 && wide.y[3] == 28, "cadre étiré en largeur");
    check(small.x[0] == -2 && small.x[3] == 14 && small.x[1] == 2 && small.x[2] == 10 && small.y[1] < small.y[2], "petit cadre : un seul facteur");
    check(whole.cells == 1 && whole.x[0] == 0 && whole.x[3] == 30 && whole.y[3] == 10 && whole.u[3] == 1, "image d'un seul tenant");
    check(wide.u[0] == .25f && wide.u[3] == .5f && wide.u[1] == .25f + .25f * .25f, "part du fichier");
    Json flat;
    check(JsonReader::parse(R"({"images":{"X":{"size":[0,8]}}})", flat) && !load_pictures(flat, pictures, error) && pictures.size() == 2, "image sans taille refusée");
}

// La croix et Échap ferment tout écran que l'on vient d'ouvrir, sans question ni demande.
void leaves(const std::string& id, const Catalog& catalog, const Json& data) {
    for (bool cross : {true, false}) {
        auto screen = make_screen(id, catalog);
        for (auto& [kind, value] : data.fields) screen->feed(kind, value);
        screen->opened();
        screen->refresh();
        screen->requests();
        if (cross) check(screen->mouse(Mouse::Click, "Fermer"), id + " : la croix répond");
        else screen->act(Act::Back);
        check(screen->closing(), id + (cross ? " : la croix ferme" : " : Échap ferme"));
        check(screen->requests().empty(), id + " : fermer ne demande rien au serveur");
    }
}

}  // namespace

void check(bool ok, const std::string& what) {
    ++checks;
    if (!ok && ++failures <= 40) std::printf("ÉCHEC %s\n", what.c_str());
}

void verify(Screen& screen, const Sheet& sheet, const std::string& when) {
    for (const Change& c : screen.view().take()) {
        auto it = sheet.find(c.widget);
        if (it == sheet.end()) { check(false, when + " : widget absent de la fiche : " + c.widget); continue; }
        const Node& n = it->second;
        const std::string at = when + " : " + c.widget;
        switch (c.prop) {
            case Prop::Text: check(n.type == "TextBlock" || n.type == "EditableText", at + " ne porte pas de texte");
                             check(c.text.find('{') == std::string::npos, at + " garde un jeton : " + c.text); break;
            case Prop::Image: check(n.type == "Image" && !c.text.empty(), at + " n'est pas une image"); break;
            case Prop::Style: check(n.styles.count(c.text) == 1, at + " n'a pas le style " + c.text); break;
            case Prop::Tint: check(n.type == "Image" && c.text.size() == 7 && c.text.find_first_not_of("0123456789abcdefABCDEF", 1) == std::string::npos && c.text[0] == '#', at + " n'est pas un aplat ou n'a pas de couleur : " + c.text); break;
            case Prop::About: check(n.type == "ScrollBox" && !c.text.empty(), at + " ne défile pas"); break;
            case Prop::Shown: check(n.type != "ScrollBox" || c.a == 0 || screen.view().find(c.widget, Prop::About), at + " défile sans dire de quoi il parle"); break;
            case Prop::Value: check(n.type == "ProgressBar" || n.turns, at + " n'a pas de valeur"); check(c.a >= 0 && c.a <= 1, at + " hors de 0 à 1"); break;
            default: checks++; break;
        }
    }
    screen.refresh();
    const auto again = screen.view().take();
    check(again.empty(), when + " : un second rafraîchissement change " + (again.empty() ? "" : again[0].widget + " " + again[0].text));
}

bool on(Screen& s, const std::string& widget) { const Change* c = s.view().find(widget, Prop::Shown); return !c || c->a > 0; }
std::string text(Screen& s, const std::string& widget) { const Change* c = s.view().find(widget, Prop::Text); return c ? c->text : ""; }
std::string style(Screen& s, const std::string& widget) { const Change* c = s.view().find(widget, Prop::Style); return c ? c->text : ""; }

void shake(Screen& screen, const Case& c, std::mt19937& dice, int count, const std::string& when, const std::vector<std::string>& words, const std::function<void()>& each) {
    std::vector<std::string> names, fields;
    for (auto& [name, n] : c.sheet) if (n.hit) (n.type == "EditableText" ? fields : names).push_back(name);
    auto pick = [&](const std::vector<std::string>& from) { return from.empty() ? std::string() : from[dice() % from.size()]; };
    for (int k = 0; k < count; ++k) {
        const unsigned r = unsigned(dice() % 100);
        if (r < 34) screen.mouse(Mouse(dice() % unsigned(Mouse::Count)), pick(names));
        else if (r < 38) screen.type(pick(fields), pick(words));
        else if (r < 42) { const std::string from = pick(names); if (!screen.grab(from).empty()) screen.drop(from, dice() % 4 ? pick(names) : ""); }
        else if (r < 44) screen.slide(pick(names), double(dice() % 101) / 100);
        else if (r < 46) screen.device(Device(dice() % 3));
        else screen.act(Act(dice() % unsigned(Act::Count)));
        verify(screen, c.sheet, when);
        if (each) each();
        if (screen.closing()) screen.opened();
        screen.requests(); screen.cues(); screen.editing();
    }
}

}  // namespace aelyra::ui::test

int main(int argc, char** argv) {
    using namespace aelyra;
    using namespace aelyra::ui;
    using namespace aelyra::ui::test;
    if (argc < 3) { std::printf("interface_test fiches donnees [graine] [Ecran]\n"); return 2; }
    const std::string sheets = argv[1], folder = argv[2], only = argc > 4 ? argv[4] : "";
    Json source;
    if (!JsonReader::parse(read(folder + "/catalogue.json"), source)) { std::printf("catalogue illisible\n"); return 2; }
    Catalog catalog, broken;
    std::string error;
    check(catalog.load(source, error), "catalogue : " + error);
    check(!broken.load(Json(), error), "un catalogue vide est refusé");
    helpers();
    layouts();
    pieces(catalog);
    check(!make_screen("Inconnu", catalog), "un écran inconnu n'existe pas");
    check(screen_ids().size() == sizeof(kCases) / sizeof(*kCases), "un essai par écran");
    for (auto& e : kCases) {
        if (!only.empty() && only != e.id) continue;
        Json page, data;
        if (!JsonReader::parse(read(sheets + "/" + e.id + ".json"), page) || !JsonReader::parse(read(folder + "/" + e.id + ".json"), data)) {
            std::printf("fiche ou données illisibles : %s\n", e.id);
            return 2;
        }
        Sheet sheet;
        walk(page["root"], sheet);
        built(e.id, page, sheet);
        check(int(page["pools"]["Aide"].num()) == kHints, std::string(e.id) + " : rappel des touches");
        auto screen = make_screen(e.id, catalog);
        check(screen && std::string(screen->id()) == e.id, std::string("écran enregistré : ") + e.id);
        if (!screen) continue;
        // Un écran sans aucune donnée s'ouvre quand même, et refuse une donnée inconnue sans changer.
        screen->refresh();
        verify(*screen, sheet, std::string(e.id) + " vide");
        check(!screen->feed("inconnu", data), std::string(e.id) + " : donnée inconnue refusée");
        leaves(e.id, catalog, data);
        e.run({catalog, data, sheet, page["pools"], argc > 3 ? unsigned(std::atoi(argv[3])) : 1u});
    }
    std::printf("%d vérifications, %d échec(s)\n", checks, failures);
    return failures ? 1 : 0;
}
