#include "../atlas.h"

#include <cmath>

#include "kit.h"

namespace aelyra::ui::test {

namespace {

// L'image couvre toute la fenêtre, quoi qu'on ait fait : on ne sort jamais de la carte.
void inside(const Atlas& v, const std::string& when, double x0 = 0, double x1 = Atlas::kView) {
    const Atlas::Box b = v.box();
    check(std::isfinite(b.x) && std::isfinite(b.y) && b.x <= x0 + .01 && b.y <= .01 && b.x + b.w >= x1 - .01 && b.y + b.h >= Atlas::kView - .01, when + " : la carte couvre sa fenêtre");
    check(v.zoom() >= 1 && v.zoom() <= 6, when + " : agrandissement borné");
}
std::string slot_of(Atlas& v, const std::string& id) {                // repère visible de ce lieu, en le choisissant si besoin
    for (int i = 0; i < Atlas::kPins; ++i) {
        const std::string w = Focus::name("Repere", i);
        if (!on(v, w)) continue;
        const int more = on(v, w + "_Nombre") ? std::atoi(text(v, w + "_Nombre").c_str()) : 0;
        const std::string open = v.sheet();
        for (int k = 0; k <= more && v.sheet() == open; ++k) { v.mouse(Mouse::Click, w); if (v.chosen() == id) return w; }
    }
    return "";
}
int shown(Atlas& v, const std::string& group, int count) {
    int n = 0;
    for (int i = 0; i < count; ++i) n += on(v, Focus::name(group, i));
    return n;
}

}  // namespace

void atlas(const Case& c) {
    const Sheet& sheet = c.sheet;
    const Json &d = c.data, &world = d["monde"];
    check(c.pool("Repere") == Atlas::kPins && c.pool("Nom") == Atlas::kPins && c.pool("Lieu") == Atlas::kRows && c.pool("Trouve") == Atlas::kFinds && c.pool("Niveau") == Atlas::kCrumbs &&
          c.pool("Filtre") == Atlas::kKinds && c.pool("Action") == 2 && c.pool("FicheLigne") == Atlas::kLines, "carte : mêmes nombres de cases dans la fiche et le C++");
    Atlas v(c.catalog);
    v.refresh();
    check(on(v, "Carte_Vide") && on(v, "Liste_Vide") && !on(v, "Fiche"), "sans monde, la carte le dit");
    check(!v.feed("monde", Json()) && !v.feed("moi", Json()) && !v.feed("repere", d["quete"]) && !v.feed("fenetre", Json()), "données illisibles refusées");
    v.act(Act::Accept); v.act(Act::Alt1); v.act(Act::NextTab); v.act(Act::PrevTab);
    check(v.requests().empty(), "sans monde, aucun geste ne demande rien");

    v.clock(static_cast<long long>(d["heure"].num()));
    check(v.feed("monde", world), "monde lisible");
    check(v.feed("moi", d["moi"]) && v.feed("groupe", d["groupe"]) && v.feed("quete", d["quete"]) && v.feed("domaines", d["domaines"]) && v.feed("repere", d["repere"]), "position, groupe, quête et domaines lisibles");
    check(v.feed("ouvrir", Json()), "ouvrir là où l'on est");
    verify(v, sheet, "carte ouverte");
    check(v.sheet() == d["moi"]["zone"].str() && on(v, "Moi"), "la carte s'ouvre sur ma position");
    inside(v, "ouverture");

    // Chaque feuille s'ouvre, dit si l'on s'y bat, et n'emploie que les repères prévus.
    std::map<std::string, const Json*> zones, places;
    for (auto& z : world["zones"].items) zones[z["id"].str()] = &z;
    for (auto& p : world["lieux"].items) places[p["id"].str()] = &p;
    check(zones.size() == c.catalog.zones.size() && zones.size() == 30, "les trente zones du jeu");
    for (auto& s : world["feuilles"].items) {
        const std::string id = s["id"].str(), zone = s["zone"].str();
        check(v.show(id, ""), "ouvrir " + id);
        verify(v, sheet, "feuille " + id);
        inside(v, id);
        check(v.sheet() == id && !on(v, "Carte_Vide"), id + " a son image");
        check(on(v, "Nord") == (s["nord"].kind == Json::Number), id + " : nord montré quand on le connaît");
        check(on(v, "Echelle_Regle") == s["echelle"].truthy() && (text(v, "Echelle_Texte") == "Plan sans échelle") != s["echelle"].truthy(), id + " : échelle");
        if (zone.empty()) { check(!on(v, "Risque") && text(v, "Trouve_Titre") == "Les signes des zones" && v.focus().zone("Trouve").count == int(world["risques"].fields.size()), id + " : la légende des signes"); continue; }
        const Json& rule = world["risques"][(*zones[zone])["risque"].str().c_str()];
        const std::string fight = text(v, "Risque_00_Texte"), loss = text(v, "Risque_01_Texte");
        check(on(v, "Regle") && on(v, "Risque") && text(v, "Regle_Texte") == (rule["combat"].truthy() ? rule["nom"].str() : "Aucun combat entre joueurs"), id + " : règle écrite sur la carte");
        check((fight.find("Aucun combat") == 0) != rule["combat"].truthy(), id + " : combat entre joueurs dit en mots");
        check((loss == "Si tu tombes, tu gardes tout") != rule["perte"].truthy(), id + " : perte dite en mots");
        check((fight.find("accept") != std::string::npos) == rule["accord"].truthy(), id + " : accord demandé à l'entrée");
        const Change* sign = v.view().find("Risque_00_Signe", Prop::Image);
        check(sign && sign->text == (rule["combat"].truthy() ? "UI/ICO_Epee" : "UI/ICO_Blason"), id + " : un signe, pas seulement une couleur");
    }

    // Ma place vient des données, et la fiche dit la distance.
    v.home();
    const Change* me = v.view().find("Moi", Prop::Place);
    check(me && me->a > 0 && me->a < Atlas::kView && me->b > 0 && me->b < Atlas::kView, "ma position est dans la fenêtre");

    // Entrer et sortir au clavier : de la Ronde à une zone, puis retour, le long du même chemin.
    std::string ground;                                               // une zone d'Oréa où l'on se bat
    for (auto& [id, p] : places) if ((*p)["feuille"].str() == "monde" && (*p)["genre"].str() == "zone" && world["risques"][(*zones[(*p)["zone"].str()])["risque"].str().c_str()]["accord"].truthy()) ground = (*p)["zone"].str();
    check(!ground.empty(), "une zone de combat sur la carte d'Oréa");
    check(v.show(ground, ""), "ouvrir " + ground);
    check(v.act(Act::PrevTab) && v.sheet() == "monde" && v.chosen() == "zone:" + ground, "sortir montre par où l'on est entré");
    check(v.act(Act::Accept) && v.sheet() == ground, "entrer dans la zone choisie");
    check(v.act(Act::PrevTab) && v.act(Act::PrevTab) && v.sheet() == "titan_furrow", "sortir jusqu'à la Ronde");
    check(!v.act(Act::PrevTab) && v.sheet() == "titan_furrow", "la Ronde est la dernière feuille");
    check(v.act(Act::NextTab) && v.sheet() == "monde", "E entre là d'où l'on vient");
    check(v.requests().empty(), "changer de feuille ne demande rien au serveur");

    // Chaque lieu s'atteint au clavier par la liste, sur chaque feuille ; sa fiche s'écrit.
    std::set<std::string> reached;
    for (auto& s : world["feuilles"].items) {
        v.show(s["id"].str(), "");
        if (!v.focus().zone("Lieu").count) { check(on(v, "Liste_Vide") && text(v, "Liste_Vide") == "Rien n’a encore été relevé ici.", s["id"].str() + " : liste vide expliquée"); continue; }
        for (int i = 0; i < 40 && !v.focus().on("Lieu"); ++i) v.act(Act::Left);
        check(v.focus().on("Lieu"), s["id"].str() + " : la liste s'atteint depuis la carte");
        v.act(Act::End); v.act(Act::Home);
        const int n = v.focus().zone("Lieu").count;
        for (int i = 0; i < n; ++i) {
            if (i) v.act(Act::Down);
            check((n == 1 || v.focus().on("Lieu", i)) && v.sheet() == s["id"].str(), "ligne " + std::to_string(i) + " de " + s["id"].str() + " sans changer de carte");
            reached.insert(v.chosen());
            verify(v, sheet, "fiche de " + v.chosen());
            check(!text(v, "Fiche_Nom").empty(), "un nom pour " + v.chosen());
            inside(v, v.chosen());
        }
    }
    int missing = 0;
    for (auto& [id, p] : places) missing += !reached.count(id);
    check(missing == 0, "au clavier : " + std::to_string(missing) + " lieux jamais atteints sur " + std::to_string(places.size()));

    // Les Titans marchent : leur place et leur prochain arrêt suivent l'heure donnée par le monde.
    const long long start = static_cast<long long>(d["heure"].num());
    for (auto& t : world["titans"].items) {
        const std::string zone = t["zone"].str();
        Pt a, b;
        double yaw = 0;
        for (long long k : {0LL, 61LL, 1800LL, 7199LL, 14399LL}) {
            v.clock(start + k);
            check(v.titan_at(zone, a, yaw), zone + " a une place");
            check(std::hypot(a.x, a.y) > 3000 && std::hypot(a.x, a.y) < 8100, zone + " reste sur sa piste");
        }
        v.clock(start + 14400);
        v.titan_at(zone, b, yaw);
        v.clock(start);
        v.titan_at(zone, a, yaw);
        check(std::hypot(a.x - b.x, a.y - b.y) < 1e-6, zone + " refait le même tour");
        v.show("titan_furrow", "");
        check(!slot_of(v, "zone:" + zone).empty(), zone + " a son repère sur la Ronde");
        double time = std::fmod(double(start) + t["decalage"].num(), t["tour"].num());
        const Json* here = nullptr;
        const Json* next = nullptr;
        double wait = 1e9;
        for (auto& k : t["appels"].items) {
            if (time >= k["de"].num() && time < k["a"].num()) { here = &k; continue; }
            double w = k["de"].num() - time;
            if (w < 0) w += t["tour"].num();
            if (w < wait) { wait = w; next = &k; }
        }
        v.show("titan_furrow", ""); slot_of(v, "zone:" + zone);
        bool told = false, still = false, met = false;
        for (int i = 0; i < Atlas::kLines; ++i) {
            const std::string w = Focus::name("FicheLigne", i);
            if (!on(v, w)) continue;
            told |= text(v, w + "_Nom") == "Prochain arrêt" && next && text(v, w + "_Valeur") == (*next)["nom"].str();
            still |= text(v, w + "_Nom") == "À l’arrêt" && here && text(v, w + "_Valeur") == (*here)["nom"].str();
            met |= text(v, w + "_Nom") == "Y croise" && text(v, w + "_Valeur") == c.catalog.zone((*(here ? here : next))["croise"].str());
        }
        check(told && still == (here != nullptr), zone + " : prochain arrêt lisible");
        check(met == !(*(here ? here : next))["croise"].str().empty(), zone + " : la cité croisée est nommée");
        check(v.focus().zone("Trouve").count >= int(t["appels"].items.size()), zone + " : tout son horaire");
        // En ville, la rose tourne avec le Titan.
        v.show(zone, "");
        const Change* rose = v.view().find("Nord_Rose", Prop::Value);
        const double was = rose ? rose->a : -1;
        v.clock(start + 3600);
        rose = v.view().find("Nord_Rose", Prop::Value);
        check(rose && std::fabs(rose->a - was) > 1e-4, zone + " : le nord tourne pendant la marche");
        verify(v, sheet, zone + " une heure plus tard");
        v.clock(start);
    }

    // Déplacer et agrandir : à la souris, au clavier, sans jamais sortir ni accepter une valeur folle.
    v.show("monde", "");
    check(!v.explore("Carte_00", 300, 300, -40, 0, 1) && v.zoom() == 1, "au plus large, rien à déplacer");
    check(v.explore("Carte_00", 100, 200, 0, 0, 2) && v.zoom() == 2, "la molette rapproche");
    const Atlas::Box before = v.box();
    v.explore("Carte_00", 100, 200, 0, 0, 1.5);
    const Atlas::Box after = v.box();
    check(std::fabs((100 - before.x) / before.w - (100 - after.x) / after.w) < 1e-9 && std::fabs((200 - before.y) / before.h - (200 - after.y) / after.h) < 1e-9, "le point visé reste sous le pointeur");
    check(v.explore("Carte_00", 100, 200, 30, -20, 1) && std::fabs(v.box().x - after.x - 30) < 1e-9 && std::fabs(v.box().y - after.y + 20) < 1e-9, "la carte suit le doigt");
    for (double far_away : {1e6, -1e6}) { v.explore("Carte_00", 5, 5, far_away, far_away, 1); inside(v, "glissée très loin"); }
    for (int i = 0; i < 30; ++i) v.explore("Carte_00", 600, 10, 3, 3, 1.4);
    inside(v, "au plus près"); check(v.zoom() == 6 && style(v, "Zoom_Plus") == "Eteint", "agrandissement maximal annoncé");
    const Atlas::Box kept = v.box();
    check(!v.explore("Carte_00", NAN, 0, 0, 0, 1.2) && !v.explore("Carte_00", 0, 0, INFINITY, 0, 1) && !v.explore("Carte_00", 0, 0, 0, 0, 0) && !v.explore("Carte_00", 0, 0, 0, 0, -2) &&
          !v.explore("Carte_00", 0, 0, 0, 0, NAN) && !v.explore("Fiche", 10, 10, 5, 5, 1.1) && v.box().x == kept.x && v.box().w == kept.w, "gestes impossibles sans effet");
    v.home(); v.show("monde", "");
    v.act(Act::PageDown); check(v.zoom() == 1.5, "Page suivante rapproche"); v.act(Act::PageUp); check(v.zoom() == 1, "Page précédente éloigne");
    int steps = 0;
    while (v.act(Act::Right) && v.focus().on("Carte") && ++steps < 200) inside(v, "au viseur");
    check(steps > 5 && steps < 200 && !v.focus().on("Carte"), "le viseur traverse la carte puis en sort");

    // Filtres : cacher, isoler, tout rallumer.
    v.show("titan_furrow", "");
    const int all = v.focus().zone("Lieu").count;
    v.mouse(Mouse::Click, "Filtre_02");
    check(v.focus().zone("Lieu").count < all && style(v, "Filtre_02_Icone") == "Eteinte", "cacher les Titans");
    v.mouse(Mouse::Second, "Filtre_02");
    check(v.focus().zone("Lieu").count > 0 && style(v, "Filtre_02_Icone") == "Normale" && style(v, "Filtre_03_Icone") == "Eteinte", "ne montrer que les Titans");
    v.mouse(Mouse::Second, "Filtre_02");
    check(v.focus().zone("Lieu").count == all, "tout rallumer");
    v.show("amber_paths", "");
    for (int i = 0; i < Atlas::kKinds; ++i) v.mouse(Mouse::Click, Focus::name("Filtre", i));
    check(on(v, "Liste_Vide") && text(v, "Liste_Vide").find("cachés") != std::string::npos && shown(v, "Repere", Atlas::kPins) == 0, "tout caché : la liste dit pourquoi");
    verify(v, sheet, "tout caché");
    for (int i = 0; i < Atlas::kKinds; ++i) v.mouse(Mouse::Click, Focus::name("Filtre", i));

    // Chercher un lieu, où qu'il soit : sa fiche d'abord, sa place sur la carte ensuite, son plan enfin.
    v.act(Act::Alt2);
    check(v.editing() == "Recherche", "la recherche prend la main");
    v.type("Recherche", "cercle des echos");
    check(v.focus().zone("Lieu").count > 0 && fold(text(v, "Lieu_00_Nom")).find("cercle des echos") == 0, "trouver sans accent ni majuscule");
    const std::string sheet_before = v.sheet(), found = v.chosen();
    check(!found.empty() && text(v, "Fiche_Nom") == text(v, "Lieu_00_Nom") && sheet_before == "amber_paths", "écrire montre la première fiche sans changer de carte");
    check(text(v, "Action_00_Texte") == "Voir sur la carte" && v.act(Act::Accept) && v.sheet() == (*places[found])["feuille"].str() && v.chosen() == found, "Entrée mène à sa carte");
    v.type("Recherche", "zzzz");
    check(on(v, "Liste_Vide") && text(v, "Liste_Vide").find("mot plus court") != std::string::npos, "recherche sans résultat");
    verify(v, sheet, "recherche vide");
    v.act(Act::Back); check(!v.closing() && text(v, "Recherche").empty(), "Échap efface d'abord la recherche");
    v.act(Act::Back); check(v.closing(), "puis ferme la carte"); v.opened();
    for (auto& [id, p] : places) {                                    // chaque lieu se retrouve par son nom
        v.type("Recherche", (*p)["nom"].str());
        check(v.focus().zone("Lieu").count > 0, "retrouver " + (*p)["nom"].str());
    }
    for (auto& [id, name] : c.catalog.zones) {
        v.type("Recherche", name);
        check(v.focus().zone("Lieu").count > 0 && !v.chosen().empty(), "chercher « " + name + " » : la zone se trouve");
    }
    v.show("monde", ""); v.type("Recherche", c.catalog.zones.at("titan_furrow"));
    check(v.act(Act::Accept) && v.sheet() == "titan_furrow" && !v.act(Act::Accept) && v.requests().empty(), "une zone aussi grande que sa feuille : la feuille s'ouvre");
    check(v.act(Act::Alt1) && v.requests().empty() && on(v, "Avis"), "on n'y pose pas de repère sans choisir un endroit");
    v.type("Recherche", "");

    // Les arches vont par deux, et la carte ne fait que montrer l'autre bout : elle ne transporte personne.
    int arches = 0;
    for (auto& [id, p] : places) {
        const std::string twin = (*p)["jumeau"].str();
        if ((*p)["genre"].str() != "portail" || twin.empty()) continue;
        ++arches;
        v.show("titan_furrow", "");
        check(places.count(twin) && (*places[twin])["jumeau"].str() == id, id + " : l'autre arche la connaît");
        v.type("Recherche", (*p)["nom"].str());
        for (int i = 0; i < 40 && v.chosen() != id; ++i) if (!v.act(Act::Down)) break;
        if (v.sheet() != (*p)["feuille"].str()) v.act(Act::Accept);
        check(v.chosen() == id && v.sheet() == (*p)["feuille"].str() && text(v, "Action_00_Texte") == "Voir l’autre arche", id + " se choisit");
        v.mouse(Mouse::Click, "Action_00");
        check(v.chosen() == twin && v.sheet() == (*places[twin])["feuille"].str() && v.requests().empty(), id + " montre l'autre arche sans rien demander");
        v.type("Recherche", "");
    }
    check(arches >= 2 && arches % 2 == 0, "des arches par paires");

    // Le repère personnel : poser, déplacer, retirer, toujours avec la bonne feuille et les bons mètres.
    v.show("monde", "");
    v.explore("Carte_00", 304, 480, 0, 0, 1); v.mouse(Mouse::Second, "Carte_00");
    auto r = v.requests();
    check(r.size() == 1 && r[0].verb == "poser_repere" && r[0].args.size() == 4 && r[0].args[0] == v.mark().sheet && on(v, "Marque"), "clic droit : un repère");
    v.act(Act::Alt3);
    v.show("monde", ""); v.explore("Carte_00", 304, 300, 0, 0, 1); v.mouse(Mouse::Second, "Carte_00");
    r = v.requests();
    check(r.size() == 1 && r[0].verb == "poser_repere", "un autre endroit : le même repère se déplace");
    v.explore("Carte_00", 306, 302, 0, 0, 1); v.mouse(Mouse::Second, "Carte_00");
    r = v.requests();
    check(r.size() == 1 && r[0].verb == "retirer_repere" && r[0].args.empty() && !on(v, "Marque") && v.mark().sheet.empty(), "clic droit sur le repère : il s'en va");
    v.act(Act::Alt3); v.show("monde", "zz"); v.act(Act::Right); v.act(Act::Down); v.act(Act::Alt1);
    check(v.requests().size() == 1 && !v.mark().sheet.empty(), "au clavier, F pose le repère sous le viseur");
    v.act(Act::Alt1);
    r = v.requests();
    check(r.size() == 1 && r[0].verb == "retirer_repere", "F de nouveau le retire");
    v.type("Recherche", "cercle des echos"); v.requests();
    check(text(v, "Action_01_Texte") == "Poser mon repère" || text(v, "Action_00_Texte") == "Poser mon repère", "le bouton propose le repère");
    v.act(Act::Alt1);
    r = v.requests();
    check(r.size() == 1 && r[0].args[3] == text(v, "Fiche_Nom"), "un repère posé sur un lieu porte son nom");
    check(text(v, "Action_01_Texte") == "Retirer mon repère" || text(v, "Action_00_Texte") == "Retirer mon repère", "le bouton propose de le retirer");
    v.type("Recherche", "");
    v.show("titan_furrow", ""); slot_of(v, "zone:cindre"); v.act(Act::Alt1);
    r = v.requests();
    check(r.size() == 1 && r[0].args[0] == "cindre", "sur un Titan, le repère se pose en ville et marche avec elle");
    const Change* flag = v.view().find("Marque", Prop::Place);
    const double x = flag ? flag->a : 0, y = flag ? flag->b : 0;
    v.clock(start + 3600);
    flag = v.view().find("Marque", Prop::Place);
    check(flag && std::hypot(flag->a - x, flag->b - y) > 5, "le repère a suivi le Titan");
    v.clock(start);
    Json none;
    check(v.feed("repere", none) && v.mark().sheet.empty(), "le jeu peut retirer le repère");

    // La quête suivie mène au journal.
    if (d["quete"].kind != Json::Null) {
        check(v.show("", d["quete"]["id"].str()) && v.chosen() == "quete", "montrer la quête suivie");
        v.requests(); v.act(Act::Accept);
        r = v.requests();
        check(r.size() == 1 && r[0].verb == "ouvrir_ecran" && r[0].args == std::vector<std::string>({"Journal", d["quete"]["id"].str()}), "ouvrir le journal à cette quête");
        check(!v.show("", "inconnue") && !v.show("inconnue", ""), "une quête ou une zone inconnue n'ouvre rien");
        v.feed("quete", none);
        check(v.chosen() != "quete", "quête abandonnée : son repère disparaît");
        v.feed("quete", d["quete"]);
    }
    // Les équipiers, et un équipier qui s'en va.
    v.show("titan_furrow", "");
    v.type("Recherche", "groupe");
    check(v.focus().zone("Lieu").count >= int(d["groupe"].items.size()) && !d["groupe"].items.empty(), "tout le groupe se retrouve");
    for (auto& m : d["groupe"].items) {
        v.type("Recherche", m["nom"].str());
        for (int i = 0; i < 9 && v.chosen() != "ami:" + m["nom"].str(); ++i) v.act(Act::Down);
        v.show("titan_furrow", ""); v.type("Recherche", m["nom"].str()); v.act(Act::Accept);
        check(v.chosen() == "ami:" + m["nom"].str() && on(v, "Fiche"), m["nom"].str() + " est montré dans sa zone");
        v.requests(); v.act(Act::Alt1);
        check(v.requests().empty(), "on ne pose pas de repère sur quelqu'un");
    }
    v.set_party({});
    check(v.chosen().empty(), "l'équipier parti n'est plus choisi");
    verify(v, sheet, "groupe parti");
    v.type("Recherche", "");
    v.feed("groupe", d["groupe"]);

    // Une donnée impossible ne change rien.
    const std::string open = v.sheet();
    World bad;
    check(!v.set_world(bad) && !v.set_hero("nulle_part", {0, 0}, 0) && !v.set_hero(d["moi"]["zone"].str(), {NAN, 0}, 0) && !v.set_party({{"A", "monde_perdu", {}}}) && !v.set_party({{"A", "cindre", {}}, {"A", "cindre", {}}}) &&
          !v.set_quest({"q", "", "", "cindre", {}, true}) && !v.set_mark({"nulle_part", "", {}}) && !v.set_mark({"monde", "", {1e12, 0}}) && !v.window(-1, 300) && !v.window(0, 100) && !v.window(300, 500), "valeurs impossibles refusées");
    verify(v, sheet, "après des refus");
    check(v.sheet() == open, "et la carte n'a pas bougé");
    for (const char* key : {"risques", "zones", "feuilles", "titans", "annee"}) {
        Json w = world;
        for (auto& f : w.fields) if (f.first == key) f.second = Json();
        check(!v.feed("monde", w), std::string("monde sans ") + key + " refusé");
    }
    check(on(v, "Carte_Image"), "le monde précédent reste là");

    // Sur un écran étroit, la carte se recadre dans la partie visible.
    check(v.window(84, 440), "fenêtre étroite");
    for (const char* id : {"titan_furrow", "monde", "orea_quay", "cindre"}) {
        v.show(id, "");
        v.explore("Carte_00", 100, 100, 500, 0, 1.3); inside(v, "écran étroit", 84, 524);
        for (int i = 0; i < Atlas::kPins; ++i) if (on(v, Focus::name("Repere", i))) { const Change* p = v.view().find(Focus::name("Repere", i), Prop::Place); check(p && p->a >= 84 - 17 && p->a <= 524 - 17, "repère dans la partie visible"); }
        verify(v, sheet, "écran étroit");
    }
    check(v.window(0, Atlas::kView), "fenêtre entière");

    std::mt19937 dice(c.seed);
    auto real = [&](double low, double high) { return low + (high - low) * double(dice() % 10001) / 10000; };
    shake(v, c, dice, 2500, "carte au hasard", {"", "quai", "Arène", "zzz", "titan", "é", "marche"}, [&] {
        inside(v, "au hasard");
        check(shown(v, "Repere", Atlas::kPins) <= Atlas::kPins && on(v, "Liste_Vide") == (v.focus().zone("Lieu").count == 0), "liste vide annoncée");
        const unsigned k = unsigned(dice() % 12);
        if (k < 3) v.explore("Carte_00", real(0, 608), real(0, 608), real(-200, 200), real(-200, 200), k == 0 ? real(.5, 2) : 1);
        else if (k == 3) { v.explore("Carte_00", real(0, 608), real(0, 608), 0, 0, 1); v.mouse(dice() % 2 ? Mouse::Click : Mouse::Second, "Carte_00"); }
        else if (k == 4) v.clock(start + (long long)(dice() % 100000));
        const auto asked = v.requests();
        for (auto& q : asked) {
            if (q.verb == "poser_repere" && &q != &asked.back()) continue;
            if (q.verb == "poser_repere") check(q.args.size() == 4 && q.args[0] == v.mark().sheet && q.args[1].find('.') != std::string::npos && std::fabs(std::atof(q.args[1].c_str()) - v.mark().at.x) < .06, "repère demandé là où il est posé");
            else check((q.verb == "retirer_repere" && q.args.empty()) || (q.verb == "ouvrir_ecran" && q.args.size() == 2), "demande connue : " + q.verb);
        }
        if (dice() % 60 == 0) { v.feed("moi", d["moi"]); v.feed("groupe", dice() % 2 ? d["groupe"] : none); v.feed("quete", dice() % 2 ? d["quete"] : none); }
        if (dice() % 90 == 0) v.feed("monde", world);
        verify(v, sheet, "carte au hasard, après une exploration");
    });
}

}  // namespace aelyra::ui::test
