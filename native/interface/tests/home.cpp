#include "../home.h"

#include <algorithm>
#include <cmath>

#include "kit.h"

namespace aelyra::ui::test {

namespace {

bool near(double a, double b) { return std::fabs(a - b) < 1e-9; }
bool same(const Layout& a, const Layout& b) {
    if (a.size() != b.size()) return false;
    for (size_t i = 0; i < a.size(); ++i) if (a[i].item != b[i].item || !near(a[i].x, b[i].x) || !near(a[i].z, b[i].z) || !near(a[i].yaw, b[i].yaw)) return false;
    return true;
}
HomeRules rules_of(const Json& d) {
    HomeRules r;
    for (auto& m : d["meubles"].items) r.furniture[m["id"].str()] = {m["w"].num(), m["d"].num(), m["tapis"].truthy()};
    r.door_w = d["porte"]["largeur"].num(); r.door_clear = d["porte"]["degagement"].num(); r.most = int(d["maximum"].num());
    return r;
}

// Le jugement du C++ est celui de tools/estate/housing.py, raison et arrondis compris.
void trials(const Case& c, const HomeRules& rules) {
    int good = 0, bad = 0;
    for (auto& t : c.data["dispositions"].items) {
        Room room{"", "", t["salle"]["largeur"].num(), t["salle"]["profondeur"].num(), int(t["salle"]["maximum"].num()), 0};
        for (auto& f : t["salle"]["fixes"].items) room.fixed.push_back({f.items[0].str(), f.items[1].num(), f.items[2].num(), f.items[3].num(), f.items[4].num()});
        const Verdict v = check_layout(rules, c.catalog, room, read_layout(t["lignes"]));
        const std::string what = "disposition " + std::to_string(good + bad) + " : « " + v.reason + " » au lieu de « " + t["raison"].str() + " »";
        check(v.reason == t["raison"].str(), what);
        check(!v.ok() || same(v.layout, read_layout(t["range"])), what + ", autre rangement");
        ++(v.ok() ? good : bad);
        if (!v.ok()) continue;
        Json back;
        check(JsonReader::parse(write_layout(v.layout), back) && same(read_layout(back), v.layout), "une disposition écrite se relit : " + write_layout(v.layout));
    }
    check(good >= 150 && bad >= 100, "au moins 300 dispositions, bonnes et mauvaises : " + std::to_string(good) + " et " + std::to_string(bad));
    check(near(round3(.0625), .062) && near(round3(.1875), .188) && near(round3(-.0625), -.062) && near(round3(2.0005), 2.001) && near(round3(-1.0004), -1), "arrondi au pair, comme Python");
    check(near(turned(-90), 270) && near(turned(720), 0) && turned(-329.507) == 30.493 && turned(-1e-7) == 0 && near(turned(359.5), 359.5), "cap ramené entre 0 et 360");
}

// Ce que les murs tiennent ne se meuble pas, même d'un tapis ; il compte pour le passage, pas pour la limite.
void built_in(const Case& c) {
    HomeRules rules;
    const std::string item = c.catalog.items.begin()->first, name = c.catalog.item(item).name;
    rules.furniture[item] = {1, .4, false};
    rules.door_w = 1.2; rules.door_clear = 1; rules.most = 100;
    Room room{"", "", 6, 5, 1, 0};
    room.fixed = {{"la cheminée", 0, 2, 2, 1}, {"l’escalier", -2.5, 0, 1, 2}};
    const Placed hot{item, .9, 1.4, 0}, stairs{item, -1.6, 0, 0}, free{item, 0, 1.2, 0};
    Verdict v = check_layout(rules, c.catalog, room, {hot});
    check(v.reason == name + " touche la cheminée" && v.row == 0 && v.layout.empty(), "dans la cheminée : " + v.reason);
    check(check_layout(rules, c.catalog, room, {stairs}).reason == name + " touche l’escalier" && blocker(rules, room, {}, stairs) == "bâti", "dans l'escalier");
    check(check_layout(rules, c.catalog, room, {free}).ok() && blocker(rules, room, {}, free).empty(), "devant la cheminée, et la limite d'un seul meuble tient");
    rules.furniture[item].rug = true;
    check(check_layout(rules, c.catalog, room, {hot}).reason == name + " touche la cheminée", "même un tapis");
    check(check_layout(rules, c.catalog, room, {{item, 2.6, 2, 0}}).reason == name + " dépasse du mur", "le mur se dit d'abord");
    rules.furniture[item].rug = false;
    room.fixed = {{"le comptoir", -1.55, -.6, 2.9, .4}};                     // avec trois meubles, il ferme la salle
    room.most = 9;
    check(check_layout(rules, c.catalog, room, {{item, .4, -.6, 0}, {item, 1.4, -.6, 0}, {item, 2.4, -.6, 0}}).reason == "On ne pourrait plus entrer dans la pièce", "le bâti compte pour le passage");
    check(check_layout(rules, c.catalog, room, {{item, .4, -.6, 0}, {item, 1.4, -.6, 0}}).ok(), "un mètre de passage suffit");
}

// Une rangée d'un mur à l'autre ferme la salle ; une place assez large pour une personne la rouvre.
const std::string kShut = "On ne pourrait plus entrer dans la pièce";
void way_in(const Case& c) {
    HomeRules rules;
    const std::string item = c.catalog.items.begin()->first;
    rules.furniture[item] = {1, .4, false};
    rules.door_w = 1.2; rules.door_clear = 1; rules.most = 100;
    const Room room{"", "", 6, 5, 40, 0};
    auto row = [&](double gap, double yaw) { Layout l; for (double x = -2.5; x <= 2.5; x += 1) l.push_back({item, x < 0 ? x - gap / 2 : x + gap / 2, -.6, yaw}); return l; };
    check(check_layout(rules, c.catalog, room, {}).ok(), "salle vide ouverte");
    check(check_layout(rules, c.catalog, room, row(0, 0)).reason == kShut && check_layout(rules, c.catalog, room, row(0, 180)).reason == kShut, "rangée fermée");
    Layout five = row(0, 0);
    five.pop_back();
    check(check_layout(rules, c.catalog, room, five).ok(), "un passage d'un mètre suffit");
    rules.furniture[item].rug = true;
    check(check_layout(rules, c.catalog, room, row(0, 0)).ok(), "un tapis ne ferme rien");
    rules.furniture[item].rug = false;
    const Floor floor(rules, room, five);
    const Box last = corners(2.5, -.6, 1, .4, 0), corner = corners(2.4, 2.2, 1, .4, 0);
    check(floor.open() && !floor.open(&last) && floor.open(&corner) && floor.open(), "essayer un meuble ne change pas le sol");
    check(Floor(rules, {"", "", 1e9, 1e9, 1, 0}, {}).open() && Floor(rules, {"", "", .1, .1, 1, 0}, {}).open(), "salle démesurée ou minuscule : le serveur juge");
}

// Deux brouillons partis de la même salle : rien de ce que l'un a fait ne se perd, et chaque meuble n'est compté qu'une fois.
void together(const Case& c) {
    std::mt19937 dice(c.seed + 5);
    std::vector<std::string> kinds;
    for (auto& [id, item] : c.catalog.items) if (kinds.size() < 4) kinds.push_back(id);
    auto count = [](const Layout& l, const Placed& p) { return int(std::count(l.begin(), l.end(), p)); };
    auto pieces = [](const Layout& l, const std::string& id) { return int(std::count_if(l.begin(), l.end(), [&](const Placed& p) { return p.item == id; })); };
    auto place = [&] { return Placed{kinds[dice() % kinds.size()], double(dice() % 5), double(dice() % 3), 0}; };
    auto change = [&](Layout l) {
        for (auto n = dice() % 4; n > 0; --n) {
            const size_t at = l.empty() ? 0 : dice() % l.size();
            if (l.empty() || dice() % 4 == 0) l.push_back(place());
            else if (dice() % 3 == 0) l.erase(l.begin() + std::ptrdiff_t(at));
            else l[at].x = double(dice() % 5) + .5;
        }
        return l;
    };
    int torn = 0, clean = 0;
    for (int i = 0; i < 4000; ++i) {
        Layout base;
        for (auto n = dice() % 6; n > 0; --n) base.push_back(place());
        const Layout mine = change(base), theirs = change(base);
        const Blend b = blend(base, mine, theirs);
        check(blend(base, mine, base).layout == mine && blend(base, mine, base).torn.empty(), "réunir : l'autre n'a rien changé");
        check(std::is_permutation(b.layout.begin(), b.layout.end(), theirs.begin(), theirs.end()) || mine != base, "réunir : sans rien changer ici, la salle devient celle de l'autre");
        check(blend(base, mine, mine).torn.empty() && blend(base, mine, mine).layout == mine, "réunir : le même travail des deux côtés");
        check(b.to.size() == mine.size(), "réunir : un rang pour chaque ligne");
        for (size_t k = 0; k < b.to.size(); ++k) if (b.to[k] >= 0) check(b.layout[size_t(b.to[k])] == mine[k], "réunir : les rangs suivent les meubles");
        std::set<std::string> both(b.torn.begin(), b.torn.end());
        check(both.size() == b.torn.size(), "réunir : un meuble disputé n'est nommé qu'une fois");
        for (auto& id : kinds) {
            const int here = pieces(mine, id) - pieces(base, id), there = pieces(theirs, id) - pieces(base, id), all = pieces(b.layout, id) - pieces(base, id);
            if (both.count(id)) { ++torn; continue; }
            ++clean;
            for (auto& p : b.layout) if (p.item == id) check(count(mine, p) + count(theirs, p) > 0, "réunir : aucun meuble inventé");
            for (auto& p : mine) if (p.item == id && !count(base, p)) check(count(b.layout, p) > 0, "réunir : mon travail reste");
            for (auto& p : theirs) if (p.item == id && !count(base, p)) check(count(b.layout, p) > 0, "réunir : le travail de l'autre reste");
            check(all >= std::min(here, there) - 9 && all <= std::max(0, here) + std::max(0, there), "réunir : pas un meuble de trop");
        }
    }
    check(torn > 300 && clean > 3000, "réunir : assez de cas, disputés ou non : " + std::to_string(torn) + " et " + std::to_string(clean));
    const std::string a = kinds[0];
    const Layout base{{a, 0, 0, 0}, {kinds[1], 2, 0, 0}};
    auto one = [&](const Layout& mine, const Layout& theirs, const Layout& want, bool said, const char* when) { const Blend b = blend(base, mine, theirs); check(b.layout == want && b.torn.empty() != said, std::string("réunir : ") + when); };
    const Placed other = base[1], mine{a, 1, 0, 0}, theirs{a, 3, 0, 0};
    one({mine, other}, {theirs, other}, {mine, other}, true, "déplacé des deux côtés, ma place reste");
    one({other}, {theirs, other}, {other}, true, "rangé ici, déplacé là-bas : rangé");
    one({mine, other}, {other}, {mine, other}, true, "déplacé ici, rangé là-bas : posé");
    one({other}, {other}, {other}, false, "rangé des deux côtés");
    one({mine, other}, {base[0]}, {mine}, false, "chacun le sien");
    one({base[0], other, mine}, {base[0], other, theirs}, {base[0], other, mine, theirs}, false, "chacun en ajoute un");
}

void arrows(Home& v, Act a, int times) { for (int i = 0; i < times; ++i) v.act(a); }

// Deux personnes aménagent la même salle : le travail de l'autre entre dans le brouillon, et ne se remplace jamais sans qu'on l'ait dit.
void two_people(const Case& c) {
    const Sheet& sheet = c.sheet;
    const Json& first = c.data["demeures"].items.at(0);
    Home v(c.catalog);
    v.feed("regles", c.data["regles"]); v.feed("demeure", first);
    const Layout start = v.draft();
    auto fresh = [&] { v.house(HomeState()); v.feed("demeure", first); v.requests(); v.cues(); };
    auto at_home = [&](const Layout& layout, const Json& from) {     // la demeure telle que le serveur la garde, avec cette disposition
        Json out = from, rooms = from["salles"], main = rooms.items[0], rows;
        JsonReader::parse(write_layout(layout), rows);
        main.set("disposition", rooms.items[0]["disposition"].kind == Json::Array ? rows : Json()); rooms.items[0] = main; out.set("salles", rooms);
        Json bag = from["sac"];                                  // ce qui n'est plus posé est rangé, et l'inverse
        for (auto& p : start) { Json n = bag[p.item]; n.kind = Json::Number; n.number += 1; bag.set(p.item, n); }
        for (auto& p : layout) { Json n = bag[p.item]; n.kind = Json::Number; n.number -= 1; bag.set(p.item, n); }
        out.set("sac", bag);
        return out;
    };
    auto row_of = [&](const Layout& l, const char* item) { for (size_t i = 0; i < l.size(); ++i) if (l[i].item == item) return i; check(false, std::string("meuble absent : ") + item); return size_t(0); };
    auto sent_rows = [&] { const auto all = v.requests(); Json rows; if (all.size() == 1) JsonReader::parse(all[0].args[2], rows); return all.size() == 1 ? read_layout(rows) : Layout(); };
    const std::string rug = c.catalog.item("sun_rug").name, chair = c.catalog.item("astral_chair").name;
    Layout moved = start;
    moved[row_of(moved, "sun_rug")].x += .4;
    fresh();
    v.show("table_coral"); v.act(Act::Alt3); v.requests();
    check(v.feed("demeure", at_home(moved, first)), "l'autre déplace le tapis");
    check(v.changes() == 1 && v.draft()[row_of(v.draft(), "sun_rug")] == moved[row_of(moved, "sun_rug")] && v.draft().size() == start.size() - 1, "le tapis a bougé dans le brouillon, la table reste rangée");
    check(text(v, "Avis") == spaced("La salle a changé : ton brouillon garde le travail de chacun.") && v.left("table_coral") >= 1, "l'arrivée de l'autre est dite : " + text(v, "Avis"));
    verify(v, sheet, "salle changée par une autre personne");
    v.act(Act::PageUp);
    check(v.draft().size() == start.size() && v.draft()[row_of(v.draft(), "sun_rug")] == moved[row_of(moved, "sun_rug")] && !v.changes(), "annuler ne défait que mon geste");
    v.act(Act::PageDown); v.act(Act::Alt1);
    const Layout both = v.draft();
    check(!v.dialog().open && sent_rows() == both && both.size() == start.size() - 1, "le travail des deux part en une demande, sans question");
    v.feed("demeure", at_home(both, first)); v.answer("estate.furnish", true, "");
    check(!v.changes() && text(v, "Avis").find("C’est fait") == 0, "les deux aménagements sont gardés");
    v.act(Act::PageUp);
    check(v.changes() == 1 && v.draft().size() == start.size(), "annuler revient encore avant ce qui vient d'être validé");

    fresh();
    v.show("sun_rug"); v.act(Act::Accept); v.act(Act::Up); v.act(Act::Accept);
    const Placed mine = v.draft()[row_of(v.draft(), "sun_rug")];
    check(v.changes() == 1 && !v.holding(), "tapis déplacé ici");
    v.feed("demeure", at_home(moved, first));
    check(v.draft()[row_of(v.draft(), "sun_rug")] == mine && v.draft().size() == start.size() && text(v, "Avis").find(spaced(rug)) != std::string::npos, "le même tapis bougé des deux côtés : la mienne reste, et c'est dit : " + text(v, "Avis"));
    v.act(Act::Alt1);
    check(v.dialog().open && v.dialog().danger && v.dialog().at == 1 && v.dialog().text.find(rug) != std::string::npos && v.requests().empty(), "valider demande avant de remplacer la version de l'autre");
    verify(v, sheet, "question du meuble disputé");
    v.act(Act::Accept);
    check(!v.dialog().open && v.requests().empty() && v.changes() == 1, "« Revoir » ne demande rien");
    v.act(Act::Alt1);
    Layout twice = moved;
    twice[row_of(twice, "astral_chair")].yaw = 0;
    v.feed("demeure", at_home(twice, first));                    // un second meuble change pendant la question, sans être disputé
    v.act(Act::Right); v.act(Act::Accept);
    const Layout kept = v.draft();
    check(sent_rows() == kept && kept[row_of(kept, "sun_rug")] == mine && kept[row_of(kept, "astral_chair")].yaw == 0, "ma version part, avec le reste du travail de l'autre : " + text(v, "Avis"));
    v.feed("demeure", at_home(kept, first)); v.answer("estate.furnish", true, "");
    v.show("sun_rug"); v.act(Act::Accept); v.act(Act::Down); v.act(Act::Accept); v.act(Act::Alt1);
    check(!v.dialog().open && v.requests().size() == 1, "une fois validé, le meuble n'est plus disputé");

    // La réponse ne vaut que pour les meubles nommés ; un meuble remis où l'autre l'a mis n'est plus disputé.
    fresh();
    for (const char* item : {"sun_rug", "table_coral"}) { v.show(item); v.act(Act::Accept); v.act(Act::PrevTab); v.act(Act::Accept); if (v.holding()) v.act(Act::Alt3); }
    v.feed("demeure", at_home(moved, first)); v.act(Act::Alt1);
    check(v.dialog().open, "question sur le tapis");
    twice = moved;
    twice.erase(twice.begin() + std::ptrdiff_t(row_of(twice, "table_coral")));
    v.feed("demeure", at_home(twice, first)); v.act(Act::Right); v.act(Act::Accept);
    check(v.requests().empty() && v.dialog().open && v.dialog().text.find(c.catalog.item("table_coral").name) != std::string::npos, "un meuble de plus est disputé : la question revient");
    fresh();
    check(!v.dialog().open, "une question ne suit pas dans une autre demeure");
    fresh();
    v.show("sun_rug"); v.act(Act::Alt3);
    Layout none_left = start;
    none_left[row_of(none_left, "sun_rug")].z += .3;
    v.feed("demeure", at_home(none_left, first)); v.act(Act::PageUp);
    check(!v.changes(), "annuler le rangement rend le tapis où l'autre l'a mis");

    // Un, deux ou plusieurs meubles disputés : la phrase reste courte.
    const char* items[] = {"astral_chair", "quay_lantern", "sun_rug", "table_coral"};
    for (int n = 1; n <= 4; ++n) {
        fresh();
        Layout theirs = start;
        std::vector<std::string> names;
        for (int i = 0; i < n; ++i) { v.show(items[i]); v.act(Act::Alt3); theirs[row_of(theirs, items[i])].x += .1; names.push_back("« " + c.catalog.item(items[i]).name + " »"); }
        v.feed("demeure", at_home(theirs, first));
        const std::string said = n == 1 ? names[0] : n == 2 ? names[0] + " et " + names[1] : names[0] + ", " + names[1] + (n == 3 ? " et 1\u00A0autre meuble" : " et 2\u00A0autres meubles");
        check(text(v, "Avis") == spaced("Quelqu’un a aussi changé " + said + ". Ta version est gardée ici."), "meubles disputés : " + text(v, "Avis"));
        v.act(Act::Alt1);
        check(v.dialog().title == "Garder ta version ?" && v.dialog().yes == "Valider la mienne" && v.dialog().no == "Revoir" &&
              v.dialog().text == "Une autre personne a changé " + said + " pendant ton aménagement. Valider remplacera sa version par la tienne.", "question : " + v.dialog().text);
        verify(v, sheet, "meubles disputés");
        v.act(Act::Back);
    }

    // Meuble en main quand l'autre le déplace, le range, ou change autre chose.
    fresh();
    v.show("astral_chair"); v.act(Act::Accept);
    Layout fewer = start;
    fewer.erase(fewer.begin() + std::ptrdiff_t(row_of(fewer, "sun_rug")));
    const Placed held = v.held();
    v.feed("demeure", at_home(fewer, first));
    check(v.holding() && v.held() == held && v.sights().size() == start.size() - 1, "un meuble rangé par l'autre ne change pas ce que j'ai en main");
    v.act(Act::Back);
    check(v.draft() == fewer, "reposé, il est toujours à sa place");
    fresh();
    v.show("sun_rug"); v.act(Act::Accept); v.act(Act::Up);
    v.feed("demeure", at_home(moved, first));
    check(v.holding() && v.sights().size() == start.size(), "le meuble tenu bouge ailleurs : il reste en main, en un seul exemplaire");
    v.act(Act::Accept);
    check(!v.holding() && v.draft().size() == start.size(), "posé par-dessus le choix de l'autre");
    v.act(Act::Alt1);
    check(v.dialog().open && v.dialog().text.find(rug) != std::string::npos, "et la question le dit");
    fresh();
    v.show("sun_rug"); v.act(Act::Accept);
    v.feed("demeure", at_home(fewer, first));
    check(!v.holding() && v.draft() == fewer && !v.changes(), "le meuble tenu est rangé par l'autre : la main se vide");
    fresh();
    v.feed("demeure", at_home({}, first));
    check(v.draft().empty() && !v.changes() && !on(v, "Avis"), "salle vidée par l'autre, sans brouillon : elle se montre telle quelle");

    // Un geste de plus pendant que la demande court : la réponse n'est pas prise pour le travail d'un autre.
    fresh();
    v.show("sun_rug"); v.act(Act::Accept); v.act(Act::Up); v.act(Act::Accept); v.act(Act::Alt1);
    const Layout asked = v.draft();
    check(sent_rows() == asked, "première demande");
    v.act(Act::Accept); v.act(Act::Up); v.act(Act::Accept);
    v.feed("demeure", at_home(asked, first)); v.answer("estate.furnish", true, "");
    check(v.changes() == 1 && text(v, "Avis").find("C’est fait") == 0, "le geste d'après reste à valider");
    v.act(Act::Alt1);
    check(!v.dialog().open && v.requests().size() == 1, "et se valide sans question");
}

// Nombres hors de portée : la demeure d'avant reste.
void far_numbers(const Case& c) {
    const Json &rules_data = c.data["regles"], &first = c.data["demeures"].items.at(0);
    Home v(c.catalog);
    v.feed("regles", rules_data); v.feed("demeure", first);
    const Layout start = v.draft();
    for (double huge : {3e9, 1e12, -5e9}) {
        Json big = first["or"]; big.kind = Json::Number; big.number = huge;
        Json rules_big = rules_data, rooms = first["salles"], main = rooms.items[0], house = first, eye;
        rules_big.set("maximum", big); main.set("maximum", big); rooms.items[0] = main; house.set("salles", rooms);
        check(JsonReader::parse("{\"x\":0,\"z\":0,\"meuble\":" + decimal(huge) + "}", eye), "nombre écrit");
        check(!v.feed("regles", rules_big) && !v.feed("demeure", house) && !v.feed("viser", eye) && !v.feed("saisir", eye), "nombre qui ne tient pas dans un entier");
    }
    check(v.draft() == start, "rien n'a changé");
}

// Petites promesses que rien d'autre ne regarde, trouvées en retirant une ligne à la fois.
void small_promises(const Case& c) {
    const std::pair<double, const char*> numbers[] = {{5, "5"}, {0, "0"}, {-0.0, "0"}, {.25, "0.25"}, {-.5, "-0.5"}, {12.5, "12.5"}, {-3, "-3"}, {1.0004, "1"}, {.001, "0.001"}, {std::nan(""), "0"}};
    for (auto& [v, want] : numbers) check(decimal(v) == want, "nombre envoyé au serveur : " + decimal(v) + " au lieu de " + want);

    const Json& first = c.data["demeures"].items.at(0);
    const HomeRules rules = rules_of(c.data["regles"]);
    const Point none = reach(rules, {"", "", 6, 5, 40, 0}, {"meuble_inconnu", 0, 0, 0});
    check(near(none.x, 0) && near(none.z, 0), "un meuble inconnu ne va nulle part");

    Home v(c.catalog);
    v.feed("regles", c.data["regles"]);
    auto fresh = [&] { v.house(HomeState()); v.feed("demeure", first); v.requests(); v.cues(); };
    auto moved = [&] { v.show("sun_rug"); v.act(Act::Accept); v.act(Act::Up); v.act(Act::Accept); };

    fresh();
    const Layout start = v.draft();
    v.show("quay_lantern"); v.show("banner_unbound"); v.act(Act::Accept);
    check(v.holding(), "bannière en main");
    const auto seen = v.sights();
    check(seen.size() == start.size() + 1 && seen.back().held && seen.back().row == -1 && seen.back().at == v.held(), "un meuble en main, pas encore posé, se voit dans la salle");
    v.act(Act::Back);
    check(v.sights().size() == start.size(), "reposé, il n'y est plus");

    fresh();
    moved();
    const Layout mine = v.draft();
    v.act(Act::PageUp);
    check(v.draft() == start, "geste annulé");
    v.mouse(Mouse::Click, "Salle_00"); v.mouse(Mouse::Click, "Salle_00");
    check(!v.dialog().open && v.draft() == start, "toucher la salle où l'on est ne demande rien");
    v.act(Act::PageDown);
    check(v.draft() == mine, "et ne fait pas oublier ce qu'on pouvait refaire");

    fresh();
    moved();
    Json other = first, rooms = first["salles"], main = rooms.items[0], rows;
    Layout theirs = start;
    for (auto& p : theirs) if (p.item == "sun_rug") p.x += .4;
    JsonReader::parse(write_layout(theirs), rows);
    main.set("disposition", rows); rooms.items[0] = main; other.set("salles", rooms);
    v.feed("demeure", other);
    v.act(Act::Alt1);
    check(v.dialog().open, "le tapis est disputé");
    v.act(Act::Accept);
    check(v.enter(v.room()->plan.id) && !v.changes(), "entrer de nouveau abandonne le brouillon");
    moved(); v.act(Act::Alt1);
    check(!v.dialog().open && v.requests().size() == 1, "et la dispute d'avant avec lui");
}

}  // namespace

void home_rules(const Case& c);                                   // home_rules.cpp

void home(const Case& c) {
    const Sheet& sheet = c.sheet;
    const Json &rules_data = c.data["regles"], &first = c.data["demeures"].items.at(0);
    check(c.pool("Case") == Home::kCases && c.pool("Onglet") == Home::kTabs && c.pool("Salle") == Home::kRooms && c.pool("Outil") == Home::kTools && c.pool("Geste") == Home::kActs,
          "demeure : mêmes nombres de cases dans la fiche et le C++");
    const HomeRules rules = rules_of(rules_data);
    trials(c, rules);
    built_in(c);
    way_in(c);
    together(c);
    two_people(c);
    far_numbers(c);
    small_promises(c);
    home_rules(c);

    Home v(c.catalog);
    v.refresh();
    check(v.scene().empty() && on(v, "Case_Vide"), "sans demeure, rien à montrer");
    check(v.feed("regles", rules_data) && v.feed("demeure", first), "demeure lisible");
    check(!v.feed("demeure", Json()) && !v.feed("regles", Json()) && !v.feed("viser", Json()), "données illisibles refusées");
    Json half = first; half.set("salles", Json());
    check(!v.feed("demeure", half) && v.room() && v.draft().size() == 7, "une demeure sans salle est refusée sans rien changer");
    verify(v, sheet, "demeure ouverte");
    const Room& plan = v.room()->plan;
    check(text(v, "Salle_00_Compte") == "7\u00A0meubles sur 12", "compteur : " + text(v, "Salle_00_Compte"));
    check(style(v, "Valider_00_Fond") == "Eteint", "rien à valider au départ");
    v.act(Act::Alt1);
    check(v.requests().empty() && text(v, "Avis") == "Rien à valider", "valider sans changement ne demande rien");
    auto last_ok = [&] { return check_layout(rules, c.catalog, plan, v.draft()).ok(); };

    // Au clavier seul : chaque objet possédé s'atteint, se pose, puis tout s'annule.
    std::set<std::string> owned, seen;
    for (auto& [id, n] : first["sac"].fields) if (n.num() > 0 && rules.furniture.count(id)) owned.insert(id);
    for (auto& p : v.draft()) owned.insert(p.item);
    const Layout start = v.draft();
    int posed = 0;
    for (int t = 0; t < 3; ++t) {
        const int count = v.focus().zone("Case").count;
        check(count > 0 && !on(v, "Case_Vide"), "onglet " + std::to_string(t) + " garni");
        v.act(Act::Home);
        for (int i = 0; i < count; ++i) {
            check(v.focus().on("Case", i), "case suivante");
            verify(v, sheet, "case " + std::to_string(i));
            const bool here = on(v, Focus::name("Geste", 2));
            for (auto& id : owned) if (c.catalog.item(id).name == text(v, "Fiche_Nom")) seen.insert(id);
            if (!here) {
                const std::string name = text(v, "Fiche_Nom");
                v.act(Act::Accept);
                check(v.holding() && v.held().yaw >= 0 && c.catalog.item(v.held().item).name == name, "le meuble choisi vient en main : " + name);
                check(v.verdict().ok(), "une place libre est proposée pour " + name + " : " + v.verdict().reason);
                verify(v, sheet, "en main " + name);
                v.act(Act::Accept);
                check(!v.holding() && v.draft().size() == start.size() + 1 && last_ok(), "posé : " + name);
                verify(v, sheet, "posé " + name);
                v.act(Act::PageUp);
                check(v.draft() == start, "annulé : " + name);
                ++posed;
                while (v.focus().zone("Case").at > i) v.act(Act::Left);
                while (v.focus().zone("Case").at < i) v.act(Act::Right);
            }
            if (i + 1 < count) v.act(Act::Right);
        }
        v.act(Act::NextTab);
    }
    check(seen == owned, "au clavier : " + std::to_string(seen.size()) + " meubles atteints sur " + std::to_string(owned.size()));
    check(posed > 6, "au clavier : " + std::to_string(posed) + " meubles posés");
    check(v.requests().empty(), "poser et annuler ne demande rien au serveur");

    // Murs, sols, outils, panneau : tout s'atteint aux flèches.
    std::set<std::string> zones;
    v.act(Act::PrevTab);
    std::mt19937 walk(3);
    for (int i = 0; i < 900; ++i) { v.act(Act(walk() % 4)); zones.insert(v.focus().current()); }
    for (const char* z : {"Case", "Outil", "Geste", "Valider", "Salle"}) check(zones.count(z) == 1, std::string("aux flèches : ") + z);

    // Pousser contre un mur s'arrête au contact ; revenir quitte le mur ; la vue change ce que veut dire « à droite ».
    auto fresh = [&] { v.house(HomeState()); v.feed("demeure", first); v.requests(); v.cues(); };
    fresh();
    check(v.show("astral_chair") && text(v, "Fiche_Nom") == c.catalog.item("astral_chair").name, "montrer un meuble posé");
    v.act(Act::Accept);
    check(v.holding(), "déplacer");
    while (std::fabs(v.held().yaw - 90) > 1e-9) v.act(Act::PrevTab);
    arrows(v, Act::Right, 40);
    const double wall = plan.w / 2 - rules.furniture.at("astral_chair").d / 2;
    check(v.held().x <= wall && v.held().x > wall - .0011, "au contact du mur : " + std::to_string(v.held().x));
    check(v.verdict().reason.find("dépasse") == std::string::npos, "l'aimant garde le meuble dans la salle");
    v.act(Act::Alt1); v.act(Act::Left);
    check(v.held().x < wall - .001 && near(std::remainder(v.held().x, .05), 0), "un petit pas revient sur la grille fine");
    v.act(Act::Alt1); v.act(Act::Left);
    check(near(std::remainder(v.held().x, .25), 0), "un grand pas revient sur la grille");
    for (int quarter = 0; quarter < 4; ++quarter) {
        const Placed was = v.held();
        v.act(Act::Up);
        const double dx = v.held().x - was.x, dz = v.held().z - was.z;
        const bool right[4] = {dz > 0, dx > 0, dz < 0, dx < 0};
        check(v.camera().quarter == quarter && right[quarter], "« vers le fond » suit la vue " + std::to_string(quarter));
        v.act(Act::Down);
        v.act(Act::PageUp);
    }
    check(v.camera().quarter == 0, "quatre quarts de tour");
    v.act(Act::Back);
    check(!v.holding() && v.draft() == start, "reposer remet le meuble où il était");

    // Sans aimant, un meuble peut sortir : la phrase le dit, le poser est refusé.
    v.act(Act::Accept); v.act(Act::Alt2);
    check(near(v.grid(), 0), "aimant coupé");
    arrows(v, Act::Right, 60);
    check(v.verdict().reason == c.catalog.item("astral_chair").name + " dépasse du mur", "hors des murs : " + v.verdict().reason);
    check(text(v, "Etat_Texte") == v.verdict().reason && style(v, "Etat_Texte") == "Refus" && style(v, "Valider_00_Fond") == "Eteint", "la gêne se lit en mots et en couleur");
    v.act(Act::Accept);
    check(v.holding() && style(v, "Etat_Texte") == "Refus" && text(v, "Etat_Texte") == v.verdict().reason && v.draft() == start, "un meuble mal placé reste en main");
    v.act(Act::Alt2); v.act(Act::Back);

    // Viser à la souris : choisir, prendre, suivre, gêner, poser.
    int table = -1, lamp = -1;
    for (size_t i = 0; i < start.size(); ++i) { if (start[i].item == "table_coral") table = int(i); if (start[i].item == "quay_lantern") lamp = int(i); }
    v.aim(start[size_t(lamp)].x, start[size_t(lamp)].z, lamp);
    v.mouse(Mouse::Click, "Monde");
    check(!v.holding() && v.sights()[size_t(lamp)].chosen, "un premier clic choisit le meuble visé");
    v.mouse(Mouse::Click, "Monde");
    check(v.holding(), "un second clic le prend");
    v.aim(start[size_t(table)].x, start[size_t(table)].z, -1); v.refresh();
    check(!v.verdict().ok() && v.verdict().reason.find("touche un autre meuble") != std::string::npos && v.sights()[size_t(table)].blocks, "la table gêne, et se montre");
    v.mouse(Mouse::Click, "Monde");
    check(v.holding(), "place prise : le meuble reste en main");
    v.mouse(Mouse::WheelDown, "Monde");
    check(near(v.held().yaw, 15), "la molette tourne le meuble en main");
    v.aim(3.1, -2.3, -1); v.mouse(Mouse::Click, "Monde");
    check(!v.holding() && near(v.draft()[size_t(lamp)].x, 3) && near(v.draft()[size_t(lamp)].z, -2.25), "posé sur la grille, là où l'on vise");
    verify(v, sheet, "posé à la souris");
    v.aim(3.1, -2.35, lamp); check(v.lift(lamp), "saisi par le bord");
    v.aim(3.1, -2.35, -1); check(v.held() == v.draft()[size_t(lamp)], "un meuble saisi ne saute pas sous la souris");
    v.mouse(Mouse::Second, "Monde"); check(!v.holding(), "un clic droit repose");
    v.aim(0, -plan.d / 2 + .5, -1); v.show("quay_lantern"); v.act(Act::Accept);
    v.aim(0, -plan.d / 2 + .5, -1); v.refresh();
    check(v.verdict().reason.find("bloque la porte") != std::string::npos, "la porte reste libre");
    v.act(Act::Back);

    // Une bannière se colle au mur visé et lui tourne le dos.
    check(v.show("banner_unbound"), "bannière dans le sac");
    v.act(Act::Accept);
    v.aim(-plan.w / 2 + .1, 1, -1);
    check(near(v.held().yaw, 270) && v.held().x < -plan.w / 2 + .06 && v.verdict().ok(), "bannière adossée à gauche");
    v.aim(1.5, plan.d / 2, -1);
    check(near(v.held().yaw, 180) && v.held().z > plan.d / 2 - .06, "bannière adossée au fond");
    v.act(Act::Back);
    const std::string cell = Focus::name("Case", v.focus().zone("Case").at % Home::kCases);
    v.aim(-4, -2, -1);
    check(!v.grab(cell).empty() && v.drop(cell, "Monde") && !v.holding() && v.draft().size() == start.size() + 1, "glissée du catalogue jusqu'au mur");
    check(v.grab("Salle_00").empty() && !v.drop(cell, "Outil_00"), "rien d'autre ne se glisse");

    // Valider : une seule demande, qui porte toute la disposition.
    const int n = v.changes();
    check(n == 2 && text(v, "Etat_Texte") == "2\u00A0changements à valider", "changements comptés : " + text(v, "Etat_Texte"));
    v.requests();
    v.act(Act::Alt1);
    auto r = v.requests();
    check(r.size() == 1 && r[0].verb == "estate.furnish" && r[0].args.size() == 4 && r[0].args[0] == first["id"].str() && r[0].args[1] == plan.id, "une seule demande d'aménagement");
    check(r[0].args[3] == write_layout(start), "elle dit de quel aménagement part le brouillon");
    Json sent;
    check(JsonReader::parse(r[0].args[2], sent) && same(read_layout(sent), v.draft()), "la demande porte toute la disposition");
    v.answer("estate.furnish", false, "Il manque : Lampe");
    check(text(v, "Avis") == spaced("Il manque : Lampe") && v.changes() == n, "un refus du serveur garde le brouillon");
    v.act(Act::Alt1);
    check(v.requests().size() == 1, "le brouillon refusé se redemande");
    v.act(Act::Alt1);
    check(v.requests().empty() && text(v, "Avis") == kWait, "sans réponse, il ne part pas deux fois");
    Json after = first;
    {
        Json rooms = after["salles"], main = rooms.items[0], bag = after["sac"];
        main.set("disposition", sent); rooms.items[0] = main; after.set("salles", rooms);
        Json less = bag["banner_unbound"]; less.number -= 1; bag.set("banner_unbound", less); after.set("sac", bag);
    }
    check(v.feed("demeure", after), "nouvel état du serveur"); v.answer("estate.furnish", true, "");
    check(!v.changes() && text(v, "Avis").find("8\u00A0meubles") != std::string::npos && style(v, "Valider_00_Fond") == "Eteint", "tout est validé : " + text(v, "Avis"));
    verify(v, sheet, "validé");

    // La réponse arrive avant le nouvel état : la demande suivante part de ce que le serveur vient d'accepter, et un refus revient au dernier état reçu.
    fresh();
    v.show("table_coral"); v.act(Act::Alt3); v.requests(); v.act(Act::Alt1);
    const auto one = v.requests();
    v.answer("estate.furnish", true, "");
    const auto other = std::find_if(start.begin(), start.end(), [](const Placed& p) { return p.item != "table_coral"; });
    check(other != start.end() && v.show(other->item), "un second meuble à ranger"); v.act(Act::Alt3); v.act(Act::Alt1);
    const auto two = v.requests();
    check(one.size() == 1 && two.size() == 1 && one[0].args[3] == write_layout(start) && two[0].args[3] == one[0].args[2], "la demande suivante part de l'aménagement accepté");
    v.answer("estate.furnish", false, "La salle a changé"); v.act(Act::Alt1);
    const auto three = v.requests();
    check(three.size() == 1 && three[0].args[3] == write_layout(start), "après un refus, elle part du dernier état reçu");

    // Quitter ou changer de salle avec un brouillon pose la question, et « Rester » est le choix de départ.
    fresh();
    v.show("table_coral"); v.act(Act::Alt3);
    check(v.draft().size() == start.size() - 1 && v.left("table_coral") == static_cast<long long>(first["sac"]["table_coral"].num()) + 1, "ranger rend le meuble au sac");
    for (int way = 0; way < 2; ++way) {
        if (way) v.mouse(Mouse::Click, "Fermer"); else v.act(Act::Back);
        check(v.dialog().open && v.dialog().danger && v.dialog().at == 1 && !v.closing(), "quitter demande confirmation");
        verify(v, sheet, "question de sortie");
        v.act(Act::Accept);
        check(!v.closing() && v.changes() == 1, "rester garde le brouillon");
    }
    v.act(Act::Back); v.act(Act::Right); v.act(Act::Accept);
    check(v.closing() && !v.changes(), "abandonner ferme et oublie le brouillon");
    v.opened(); v.act(Act::Back);
    check(v.closing(), "sans changement, l'écran se ferme sans question");
    v.opened();

    // L'historique est borné, et se rejoue dans les deux sens.
    v.show("quay_lantern");
    for (int i = 0; i < Home::kHistory + 9; ++i) { v.act(Act::Accept); v.act(i % 2 ? Act::Left : Act::Right); v.act(Act::Accept); check(last_ok(), "brouillon permis"); }
    const Layout far = v.draft();
    int undone = 0;
    while (style(v, "Outil_00_Fond") != "Eteint" && undone < 99) { v.act(Act::PageUp); ++undone; }
    check(undone == Home::kHistory, "historique borné : " + std::to_string(undone));
    while (undone-- > 0) v.act(Act::PageDown);
    check(v.draft() == far && style(v, "Outil_01_Fond") == "Eteint", "tout se rétablit");
    v.act(Act::PageDown);
    check(text(v, "Avis") == "Aucune action à rétablir", "bout de l'historique annoncé");

    // Salles : bâtir annonce le prix et y mène ; sans or, la raison du serveur.
    fresh();
    const Json& loft = first["salles"].items.at(1);
    v.mouse(Mouse::Click, "Salle_01");
    check(v.dialog().open && v.dialog().text.find(number(static_cast<long long>(loft["prix"].num()))) != std::string::npos, "prix de la salle annoncé : " + v.dialog().text);
    verify(v, sheet, "question de la salle");
    v.act(Act::Accept);
    r = v.requests();
    check(r.size() == 1 && r[0].verb == "estate.room" && r[0].args == std::vector<std::string>({first["id"].str(), loft["id"].str(), std::to_string(static_cast<long long>(loft["prix"].num()))}), "salle demandée, au prix lu");
    Json grown = first;
    { Json rooms = grown["salles"]; Json yes; yes.kind = Json::Bool; yes.flag = true; rooms.items[1].set("batie", yes); rooms.items[1].set("murs", rules_data["murs"].items[0]["id"]); rooms.items[1].set("sols", rules_data["sols"].items[0]["id"]); grown.set("salles", rooms); }
    v.feed("demeure", grown); v.answer("estate.room", true, "");
    check(v.room()->plan.id == loft["id"].str() && v.draft().empty(), "la salle neuve s'ouvre, vide");
    verify(v, sheet, "salle neuve");
    v.show("rib_chest"); v.act(Act::Accept); v.act(Act::Accept);
    v.mouse(Mouse::Click, "Salle_00");
    check(v.dialog().open && v.dialog().danger, "changer de salle avec un brouillon demande confirmation");
    v.act(Act::Right); v.act(Act::Accept);
    check(v.room()->plan.id == plan.id && !v.changes(), "retour à la première salle");
    Json poor = first, few = first["or"]; few.number = 3; poor.set("or", few); poor.set("caisse", few);
    v.feed("demeure", poor); v.mouse(Mouse::Click, "Salle_01");
    check(!v.dialog().open && text(v, "Avis") == "Or insuffisant", "salle trop chère : refus expliqué");

    // Murs et sols : le prix montré est celui de la finition, et l'aperçu ne coûte rien.
    fresh();
    while (style(v, "Onglet_03_Fond") != "Choisi") v.act(Act::NextTab);
    const size_t finishes = rules_data["murs"].items.size() + rules_data["sols"].items.size();
    check(size_t(v.focus().zone("Case").count) == finishes, "toutes les finitions");
    int free = 0, paid = 0;
    for (size_t i = 0; i < finishes; ++i) {
        const bool walls = i < rules_data["murs"].items.size();
        const Json& f = walls ? rules_data["murs"].items[i] : rules_data["sols"].items[i - rules_data["murs"].items.size()];
        const bool worn = f["id"].str() == first["salles"].items[0][walls ? "murs" : "sols"].str();
        check((walls ? v.look().walls : v.look().floors) == f["id"].str() && v.look().preview == !worn, "aperçu de " + f["nom"].str());
        v.act(Act::Accept);
        if (worn) { check(!v.dialog().open && !text(v, "Avis").empty() && v.requests().empty(), "finition déjà posée"); ++free; }
        else {
            check(v.dialog().open && (v.dialog().text + v.dialog().yes).find(number(static_cast<long long>(f["prix"].num())) + "\u00A0or") != std::string::npos, "prix annoncé : " + v.dialog().text);
            v.act(Act::Accept);
            r = v.requests();
            check(r.size() == 1 && r[0].verb == "estate.style" && r[0].args == std::vector<std::string>({first["id"].str(), plan.id, walls ? "walls" : "floors", f["id"].str()}), "finition demandée");
            ++paid;
        }
        verify(v, sheet, "finition " + f["nom"].str());
        v.act(Act::Right);
    }
    check(free == 2 && paid == int(finishes) - 2, "finitions neuves gratuites, les autres payées");

    // Sac trop court, salle pleine, droit manquant, coffre de guilde vide.
    fresh();
    v.show("rib_chest"); v.act(Act::Accept); v.act(Act::Accept);
    Json bare = first, none; none.kind = Json::Object; bare.set("sac", none);
    v.feed("demeure", bare); v.act(Act::Alt1);
    check(v.requests().empty() && text(v, "Avis") == spaced("Il manque : " + c.catalog.item("rib_chest").name), "meuble vendu entre-temps : " + text(v, "Avis"));
    fresh();
    for (int guard = 0; guard < 60 && int(v.draft().size()) < plan.most; ++guard) { v.act(guard % 7 == 6 ? Act::NextTab : Act::Right); if (v.focus().on("Case") && !on(v, "Geste_02") && on(v, "Geste_01")) { v.act(Act::Accept); if (v.holding()) v.act(Act::Accept); } }
    check(int(v.draft().size()) == plan.most && last_ok(), "salle remplie : " + std::to_string(v.draft().size()));
    for (int guard = 0; guard < 60 && (on(v, "Geste_02") || !v.focus().on("Case") || style(v, "Onglet_03_Fond") == "Choisi"); ++guard) v.act(guard % 9 == 8 ? Act::NextTab : Act::Right);
    v.act(Act::Accept);
    check(!v.holding() && text(v, "Avis") == "Trop de meubles pour cette pièce", "salle pleine : " + text(v, "Avis"));
    Json guest = first, no; no.kind = Json::Bool; guest.set("decorer", no); guest.set("batir", no);
    v.house(HomeState()); v.feed("demeure", guest); v.act(Act::Accept);
    check(!v.holding() && text(v, "Avis") == "Tu n’as pas ce droit ici" && style(v, "Geste_00_Fond") == "Eteint", "droit manquant : " + text(v, "Avis"));
    v.mouse(Mouse::Click, "Salle_01"); check(!v.dialog().open, "bâtir demande le droit de bâtir");
    bool guild = false;
    for (auto& d : c.data["demeures"].items) {
        check(v.feed("demeure", d), "demeure " + d["nom"].str());
        for (int t = 0; t < Home::kTabs; ++t) { verify(v, sheet, d["nom"].str() + ", onglet " + std::to_string(t)); check((v.focus().zone("Case").count == 0) == on(v, "Case_Vide"), "un onglet vide le dit"); v.act(Act::NextTab); }
        guild = guild || d["guilde"].truthy();
    }
    check(guild, "une demeure de guilde parmi les essais");

    // Recherche et favoris.
    fresh();
    v.act(Act::Alt2); check(v.editing() == "Recherche", "la recherche prend la main");
    v.type("Recherche", "bannière"); check(v.focus().zone("Case").count >= 4, "chercher « bannière »");
    v.type("Recherche", "zzz"); check(on(v, "Case_Vide"), "recherche sans résultat");
    v.act(Act::Back); check(!v.closing() && text(v, "Recherche").empty(), "Échap efface d'abord la recherche");
    v.show("trophy_plinth"); v.requests();
    v.act(Act::Right); v.act(Act::Left); while (!v.focus().on("Geste")) v.act(v.focus().on("Case") ? Act::Up : v.focus().on("Outil") ? Act::Right : Act::Up);
    v.act(Act::Up); if (!v.focus().on("Geste")) v.act(Act::Down);
    while (v.focus().on("Geste") && v.focus().zone("Geste").at < 1) v.act(Act::Down);
    v.act(Act::Accept);
    r = v.requests();
    check(r.size() == 1 && r[0].verb == "preferer_meuble" && r[0].args == std::vector<std::string>({"trophy_plinth", "1"}), "favori gardé par l'hôte");
    verify(v, sheet, "favori");

    // Un serveur qui ne sait pas encore meubler ni bâtir : tout se regarde, rien ne part, et chaque bouton dit pourquoi.
    fresh();
    v.verbs({"equip"}); v.refresh();
    v.act(Act::Accept);
    check(!v.holding() && text(v, "Avis") == kLater && style(v, "Valider_00_Fond") == "Eteint", "décorer expliqué au lieu d'être demandé");
    v.mouse(Mouse::Click, "Salle_01"); check(!v.dialog().open && text(v, "Avis") == kLater, "bâtir expliqué au lieu d'être demandé");
    v.mouse(Mouse::Click, "Onglet_03"); arrows(v, Act::Right, 2); v.act(Act::Accept);
    check(!v.dialog().open && text(v, "Avis") == kLater && v.requests().empty(), "finition expliquée au lieu d'être demandée");
    v.show("trophy_plinth"); v.mouse(Mouse::Click, "Geste_01"); check(text(v, "Avis") == kLater && v.requests().empty(), "favori expliqué au lieu d'être demandé");
    verify(v, sheet, "serveur sans demeure");
    v.verbs({}); v.refresh();

    // Ce que lit le monde : un texte JSON valable, et les mêmes meubles que le brouillon.
    fresh();
    v.show("sun_rug"); v.act(Act::Accept); arrows(v, Act::Left, 2);
    Json world;
    check(JsonReader::parse(v.scene(), world) && world["meubles"].items.size() == v.draft().size() && near(world["salle"]["largeur"].num(), plan.w), "scène lisible");
    int held = 0;
    for (auto& m : world["meubles"].items) if (m["tenu"].truthy()) { ++held; check(near(m["x"].num(), v.held().x) && m["choisi"].truthy(), "le meuble en main est à sa place du moment"); }
    check(held == 1, "un seul meuble en main");
    v.act(Act::Back);

    std::mt19937 dice(c.seed);
    auto roll = [&](double m) { return (double(dice() % 2001) / 1000 - 1) * m; };
    shake(v, c, dice, 3000, "demeure au hasard", {"", "bannière", "tapis", "zzz", "é"}, [&] {
        const Room& now = v.room()->plan;
        const std::string why = check_layout(rules, c.catalog, now, v.draft()).reason;
        check(why.empty() || why == kShut, "le brouillon reste toujours permis, sauf un sol rendu derrière des meubles : " + why);
        for (auto& id : owned) check(v.left(id) >= 0, "jamais plus de meubles que possédés : " + id);
        check(v.look().walls.size() && v.sights().size() <= size_t(now.most) + 1, "monde cohérent");
        const unsigned k = unsigned(dice() % 24);
        if (k < 9) { v.aim(roll(now.w / 2 + .5), roll(now.d / 2 + .5), int(dice() % 14) - 2); v.refresh(); }
        else if (k == 9) v.aim_away();
        else if (k == 10) { v.lift(int(dice() % 14) - 1); v.refresh(); }
        else if (k == 11 && dice() % 6 == 0) v.feed("demeure", dice() % 3 ? first : grown);
        const auto asked = v.requests();
        for (auto& q : asked) {
            if (q.verb != "estate.furnish") continue;
            Json rows;
            check(JsonReader::parse(q.args[2], rows) && check_layout(rules, c.catalog, now, read_layout(rows)).ok(), "une disposition demandée est toujours permise");
        }
        for (auto& [w, change] : v.view().all()) if (w.second == Prop::Text && w.first == "Avis") check(change.text.find("  ") == std::string::npos, "phrase propre");
    });
}

}  // namespace aelyra::ui::test
