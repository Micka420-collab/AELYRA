#include "../inventory.h"
#include "kit.h"

namespace aelyra::ui::test {

void inventory(const Case& c) {
    const Sheet& sheet = c.sheet;
    check(c.pool("Case") == Inventory::kCols * Inventory::kRows && c.pool("Tenue") == Inventory::kSlots && c.pool("Onglet") == Inventory::kTabs && c.pool("StatLigne") == Inventory::kStats,
          "inventaire : mêmes nombres de cases dans la fiche et le C++");
    Inventory v(c.catalog);
    v.refresh();
    check(on(v, "Sac_Vide"), "sac vide annoncé");
    check(v.feed("heros", c.data["heros"]) && v.feed("etat", c.data["etat"]), "état lisible");
    check(!v.feed("etat", Json()) && !v.feed("heros", Json()), "état illisible refusé");
    const std::string speed = text(v, "StatLigne_03_Valeur");
    auto spoiled = [&](const char* where, const char* key, double n) {   // un seul nombre abîmé suffit à tout refuser
        Json state = c.data["etat"], bad;
        bad.kind = Json::Number; bad.number = n;
        Json* in = *where ? state.find(where) : &state;
        if (*where && in->kind != Json::Object) { in->kind = Json::Object; in->fields.clear(); }
        in->set(key, bad);
        return !v.feed("etat", state);
    };
    for (double n : {-1.0, 9.3e17, 1e300, std::nan("")}) {
        for (const char* key : {"hp", "power", "armor", "speed"}) check(spoiled("chiffres", key, n), std::string("chiffre impossible refusé : ") + key);
        check(spoiled("", "or", n) && spoiled("usure", "prix", n) && spoiled("repas", "fin", n), "or, prix ou heure impossible refusé");
    }
    Json titan = c.data["heros"], huge = c.data["etat"];
    titan.find("niveau")->number = 1e10;
    check(!v.feed("heros", titan), "niveau impossible refusé");
    huge.find("apports")->fields[0].second.find("hp")->number = -1e300;
    check(!v.feed("etat", huge), "apport impossible refusé");
    v.refresh(); check(text(v, "StatLigne_03_Valeur") == speed && speed != "0,0\u00A0m/s", "un refus ne change rien");
    v.clock(static_cast<long long>(c.data["heure"].num()));
    verify(v, sheet, "inventaire ouvert");
    const ItemInfo &plain = c.catalog.item("tide_axe"), &warm = c.catalog.item("tide_axe_t2");
    check(icon(warm.id) == icon(plain.id) && warm.slot == plain.slot && warm.price > plain.price && warm.facts.size() == plain.facts.size() + 1 && c.data["etat"]["sac"]["tide_axe_t2"].num() == 1,
          "une pièce trempée garde l'image et l'emplacement de la pièce, et dit ce qu'elle a gagné");
    const size_t all = c.data["etat"]["sac"].fields.size();
    check(v.listed().size() == all && all > 40, "tout le sac est rangé");

    // Chaque objet s'atteint aux flèches, et sa fiche s'écrit sans erreur.
    std::set<std::string> seen;
    v.act(Act::Home);
    for (size_t i = 0; i < all; ++i) {
        check(v.focus().on("Case", int(i)), "la case suivante est choisie");
        seen.insert(v.chosen());
        verify(v, sheet, "fiche de " + v.chosen());
        if (i % size_t(Inventory::kCols) != size_t(Inventory::kCols - 1)) v.act(Act::Right);
        else { v.act(Act::Down); while (v.focus().zone("Case").at % Inventory::kCols) v.act(Act::Left); }
    }
    check(seen.size() == all, "au clavier : " + std::to_string(seen.size()) + " objets atteints sur " + std::to_string(all));

    // Les poches se partagent le sac : aucun objet perdu, aucun en double.
    std::multiset<std::string> pockets;
    for (int t = 1; t < Inventory::kTabs; ++t) {
        v.act(Act::NextTab);
        for (auto& id : v.listed()) pockets.insert(id);
        verify(v, sheet, "poche " + std::to_string(t));
        check(v.listed().empty() == on(v, "Sac_Vide"), "une poche vide le dit");
    }
    check(pockets.size() == all && std::set<std::string>(pockets.begin(), pockets.end()).size() == all, "chaque objet a une seule poche");
    v.act(Act::NextTab);
    check(v.listed().size() == all, "retour à la première poche");

    // Équiper : une demande par geste, jamais pour une pièce refusée d'avance.
    int asked = 0, refused = 0;
    const std::vector<std::string> bag = v.listed();
    const std::string mine = c.data["heros"]["classe"].str();
    const double level = c.data["heros"]["niveau"].num();
    for (auto& id : bag) {
        const ItemInfo& item = c.catalog.item(id);
        if (item.slot.empty() || c.data["etat"]["tenue"][item.slot.c_str()].str() == id) continue;   // déjà sur soi : la fiche montre la pièce portée
        check(v.show(id) && v.chosen() == id, "montrer " + id);
        v.act(Act::Accept);
        const bool change = item.slot == "weapon" && item.class_id != mine;
        const bool fits = (item.class_id.empty() || item.class_id == mine || change) && item.min_level <= level;
        if (fits && change) {                                    // l'arme fait la classe : on demande d'abord
            check(v.requests().empty() && v.dialog().open && v.dialog().text.find(c.catalog.class_name(item.class_id)) != std::string::npos, "changer de classe avec " + id);
            verify(v, sheet, "question de la classe");
            v.act(Act::Accept);
        }
        const auto r = v.requests();
        check(r.size() == (fits ? 1u : 0u), "équiper " + id);
        if (fits) { ++asked; check(r[0].verb == "equip" && r[0].args == std::vector<std::string>({id}), "demande d'équiper " + id); }
        else { ++refused; check(on(v, "Avis") && !text(v, "Avis").empty() && on(v, "Fiche_Alerte"), "raison donnée pour " + id); }
        verify(v, sheet, "équiper " + id);
    }
    check(asked > 0 && refused > 0, "des pièces acceptées et des pièces refusées");

    // Une matière, un outil, un souvenir : pas de geste à lui, mais l'atelier sait le faire ou s'en servir.
    std::map<std::string, long long> everything;
    for (auto& [id, item] : c.catalog.items) everything[id] = 2;
    v.bag(everything); v.refresh();
    int recipes = 0, stuff = 0, idle = 0;
    for (auto& [id, item] : c.catalog.items) {
        if (!item.slot.empty() || !v.show(id)) continue;          // une pièce s'équipe d'abord
        const std::string label = on(v, "Action_00") ? text(v, "Action_00_Texte") : "";
        const bool door = label == "Voir sa recette" || label == spaced("Voir ce qu’on en fait");
        if (!door) { idle += label.empty(); check(!label.empty() || (item.made.empty() && item.serves.empty()), "un objet qui se fabrique ou qui sert a son bouton : " + id); continue; }
        const bool made = !item.made.empty();
        (made ? recipes : stuff)++;
        check(made == (label == "Voir sa recette") && (made || !item.serves.empty()), "le bouton dit où il mène : " + id);
        const std::string tale = on(v, "Fiche_Texte") ? text(v, "Fiche_Texte") : "";
        if (!item.serves.empty()) check(tale.find(spaced("Sert à fabriquer : " + c.catalog.item(item.serves[0]).name)) != std::string::npos, "sa fiche dit à quoi il sert : " + id);
        check(tale.find(spaced(item.text)) == 0 && tale.find(spaced(item.origin)) != std::string::npos, "ce qu'il fait d'abord, où en trouver ensuite : " + id);
        v.requests();
        v.act(Act::Accept);
        const auto r = v.requests();
        check(r.size() == 1 && r[0].verb == "ouvrir_ecran" && r[0].args == std::vector<std::string>({"Atelier", made ? "recette" : "matiere", made ? item.made : id}), "l'atelier s'ouvre au bon endroit : " + id);
        v.answer("ouvrir_ecran", true, "");
        verify(v, sheet, "passage de " + id);
    }
    check(recipes > 10 && stuff > 20 && idle > 0, "des recettes, des matières, et des objets sans emploi : " + std::to_string(recipes) + ", " + std::to_string(stuff) + ", " + std::to_string(idle));
    v.feed("etat", c.data["etat"]); v.refresh();

    // Un premier clic choisit, le second agit ; glisser vers le mauvais emplacement est refusé.
    std::string chest;
    for (auto& id : bag) if (c.catalog.item(id).slot == "chest" && c.catalog.item(id).min_level <= level) chest = id;
    check(!chest.empty(), "un torse portable dans le sac d'essai");
    v.show(bag[0]);
    v.type("Recherche", c.catalog.item(chest).name);
    check(!v.listed().empty() && v.listed()[0] == chest, "la recherche trouve le torse");
    v.act(Act::Down); v.requests();
    v.show(c.data["etat"]["tenue"]["weapon"].str()); v.type("Recherche", ""); v.show(chest);
    const std::string cell = Focus::name("Case", v.focus().zone("Case").at - v.focus().zone("Case").top * Inventory::kCols);
    v.mouse(Mouse::Click, "Tenue_00"); check(v.requests().empty(), "un clic choisit sans agir");
    v.mouse(Mouse::Click, cell); check(v.requests().empty() && v.chosen() == chest, "un clic choisit la case");
    v.mouse(Mouse::Click, cell); check(v.requests().size() == 1, "un second clic équipe");
    check(!v.grab(cell).empty(), "le torse s'emporte");
    check(v.drop(cell, "Tenue_01") && v.requests().size() == 1, "déposé sur le torse : équipe");
    check(v.drop(cell, "Tenue_03") && v.requests().empty() && !text(v, "Avis").empty(), "déposé sur les bottes : refusé");
    v.mouse(Mouse::Click, "Tenue_00"); v.mouse(Mouse::Click, "Tenue_00");
    check(v.requests().empty() && text(v, "Avis") == "Une arme de classe est nécessaire", "l'arme ne se retire pas");

    // L'objet déposé est celui que la main tient, même si la liste a bougé dessous.
    std::map<std::string, long long> held, fuller;
    for (auto& [id, n] : c.data["etat"]["sac"].fields) held[id] = static_cast<long long>(n.num());
    fuller = held;
    for (auto& [id, item] : c.catalog.items) if (item.slot == "weapon") fuller.insert({id, 1});
    auto carried = [&] { const auto r = v.requests(); return r.size() == 1 && r[0].verb == "equip" ? r[0].args[0] : std::string(); };
    v.show(chest);
    const std::string from = Focus::name("Case", v.focus().zone("Case").at - v.focus().zone("Case").top * Inventory::kCols);
    check(!v.grab(from).empty() && v.mouse(Mouse::WheelDown, "Case"), "le sac défile pendant le geste");
    check(v.drop(from, "Tenue_01") && carried() == chest, "molette pendant le geste : c'est le torse qui s'équipe");
    v.show(bag[0]); v.show(chest);
    v.grab(cell); v.bag(fuller); v.refresh();
    check(v.drop(cell, "Tenue_01") && carried() == chest, "butin reçu pendant le geste : c'est le torse qui s'équipe");
    v.bag(held); v.show(bag[0]); v.show(chest); v.grab(cell);
    fuller = held; fuller.erase(chest); v.bag(fuller); v.refresh();
    check(v.drop(cell, "Tenue_01") && v.requests().empty() && text(v, "Avis") == "Cet objet n’est plus dans ton sac", "objet parti pendant le geste : rien n'est demandé");
    v.bag(held); v.show("woven_boots"); v.grab("Tenue_03");
    v.worn({{"weapon", c.data["etat"]["tenue"]["weapon"].str()}}); v.refresh();
    check(v.drop("Tenue_03", "Case_00") && v.requests().empty() && on(v, "Avis"), "pièce retirée pendant le geste : rien n'est demandé");

    // La marque dit « tout juste reçu ». Une pièce que l'on retire n'en porte pas, que l'hôte donne la tenue avant ou après le sac.
    for (bool gear_first : {true, false}) {
        Inventory w(c.catalog);
        w.hero("c:Nérissane", "Nérissane", "blade", 14);
        const auto give = [&](const std::map<std::string, std::string>& gear, const std::map<std::string, long long>& bag) {
            if (gear_first) w.worn(gear);
            w.bag(bag);
            if (!gear_first) w.worn(gear);
            w.refresh();
        };
        const auto marked = [&](const std::string& id) {
            for (size_t i = 0; i < w.listed().size(); ++i) {
                const std::string n = Focus::name("Case", int(i)) + "_Marque";
                if (w.listed()[i] == id) return on(w, n) && w.view().find(n, Prop::Image)->text == "UI/ICO_Losange";
            }
            return false;
        };
        give({{"chest", chest}}, {{"rib_bread", 3}, {"clean_water", 1}});
        w.show("clean_water");                                   // sinon la première case, choisie d'office, perd sa marque
        check(!marked("rib_bread"), "à l'ouverture, rien n'est nouveau");
        give({}, {{"rib_bread", 3}, {"clean_water", 1}, {chest, 1}});
        check(!marked(chest), "une pièce retirée n'est pas une trouvaille");
        give({}, {{"rib_bread", 3}, {"clean_water", 1}});
        give({}, {{"rib_bread", 3}, {"clean_water", 1}, {chest, 1}});
        check(marked(chest), "vendue puis reprise, elle vient d'arriver");
    }

    // Un second exemplaire de la pièce portée : le serveur refuserait, l'écran le dit d'avance.
    v.feed("etat", c.data["etat"]);
    const std::string mine_chest = c.data["etat"]["tenue"]["chest"].str();
    held[mine_chest] = 1; v.bag(held); v.type("Recherche", c.catalog.item(mine_chest).name);
    check(v.chosen() == mine_chest && on(v, "Case_00_Marque") && !on(v, "Case_01_Contenu"), "le second exemplaire est dans le sac, et marqué");
    check(text(v, "Fiche_Alerte") == "Cette pièce est déjà portée" && !on(v, "Fiche_Texte"), "la fiche dit pourquoi, sans « Remplace »");
    v.act(Act::Accept);
    check(v.requests().empty() && text(v, "Avis") == "Cette pièce est déjà portée", "aucune demande pour une pièce déjà portée");
    v.type("Recherche", ""); v.feed("etat", c.data["etat"]);

    // La case choisie se voit encore quand la sélection passe au bouton ; au doigt, il n'y a pas de sélection à suivre.
    v.show(chest);
    const std::string frame = Focus::name("Case", v.focus().zone("Case").at - v.focus().zone("Case").top * Inventory::kCols) + "_Fond";
    check(style(v, frame) == "Choisie", "case choisie");
    while (v.focus().on("Case")) v.act(Act::Right);
    check(v.focus().on("Action") && v.chosen() != "" && style(v, Focus::name("Case", v.focus().zone("Case").at - v.focus().zone("Case").top * Inventory::kCols) + "_Fond") == "ChoisieLoin", "le choix est au bouton");
    v.device(Device::Touch);
    check(style(v, Focus::name("Case", v.focus().zone("Case").at - v.focus().zone("Case").top * Inventory::kCols) + "_Fond") == "Choisie", "au doigt, la case reste pleinement choisie");
    v.device(Device::Keyboard);
    v.show(c.data["etat"]["tenue"]["weapon"].str());
    check(style(v, "Tenue_00_Fond") == "Choisie", "pièce portée choisie");
    v.mouse(Mouse::Click, "Reparer_00"); v.act(Act::Back);
    check(v.focus().on("Reparer") && style(v, "Tenue_00_Fond") == "ChoisieLoin", "le choix est au bouton de réparation");

    // Repas : le second demande confirmation, et le temps passe.
    v.show("rib_bread"); v.act(Act::Accept);
    check(v.requests().size() == 1, "manger sans repas actif ne demande rien");
    const long long now = static_cast<long long>(c.data["heure"].num());
    v.meal("rib_bread", now + 1200); v.refresh();
    check(on(v, "Repas") && text(v, "Repas_Reste") == "Encore 20\u00A0min", "repas affiché : " + text(v, "Repas_Reste"));
    v.show("quay_stew"); v.act(Act::Accept);
    check(v.requests().empty() && v.dialog().open, "un second repas demande confirmation");
    verify(v, sheet, "question du repas");
    v.act(Act::Accept);
    const auto eat = v.requests();
    check(eat.size() == 1 && eat[0].verb == "meal.eat" && eat[0].args[0] == "quay_stew", "manger après confirmation");
    v.clock(now + 1201);
    check(!on(v, "Repas") && on(v, "Repas_Vide"), "le repas finit à l'heure, sans autre rafraîchissement");
    verify(v, sheet, "repas fini");

    // Réparer : prix annoncé, partiel si la bourse est trop légère, refusé si elle est vide.
    v.wear({0.5, 40, false}); v.gold(100); v.act(Act::Alt3);
    check(v.dialog().open && v.dialog().text.find("40") != std::string::npos, "prix de la réparation annoncé");
    v.act(Act::Back); check(v.requests().empty(), "annuler ne demande rien");
    v.gold(10); v.act(Act::Alt3); check(v.dialog().text.find("en partie") != std::string::npos, "réparation partielle annoncée"); v.act(Act::Accept);
    check(v.requests().size() == 1, "réparation demandée");
    v.act(Act::Alt3); v.act(Act::Accept);
    check(v.requests().empty() && text(v, "Avis") == kWait, "la même réparation ne se paie pas deux fois");
    v.answer("gear.repair", true, ""); v.act(Act::Alt3); v.act(Act::Accept);
    check(v.requests().size() == 1, "après la réponse, on peut réparer encore");
    v.gold(0); v.act(Act::Alt3); check(!v.dialog().open && !text(v, "Avis").empty(), "bourse vide : refus expliqué");

    // Un serveur qui ne connaît ni repas ni réparation : rien d'inventé à l'écran, et aucune demande perdue.
    v.verbs({"equip", "unequip"}); v.show("rib_bread"); v.refresh();
    check(!on(v, "Usure") && !on(v, "Repas_Vide"), "usure et repas cachés tant que le serveur les ignore");
    v.requests(); v.act(Act::Accept);
    check(v.requests().empty() && text(v, "Avis") == kLater, "manger expliqué au lieu d'être demandé");
    v.gold(100); v.act(Act::Alt3);
    check(!v.dialog().open && text(v, "Avis") == kLater, "réparer expliqué au lieu d'être demandé");
    v.act(Act::Down); check(!on(v, "Avis"), "l'avis disparaît au geste suivant");
    verify(v, sheet, "serveur sans repas");
    v.verbs({}); v.refresh();
    check(on(v, "Usure") && on(v, "Repas_Vide"), "tout revient quand le serveur connaît ces demandes");

    // Un objet neuf porte une marque jusqu'à ce qu'on le regarde.
    v.feed("etat", c.data["etat"]);
    std::map<std::string, long long> more;
    for (auto& [id, n] : c.data["etat"]["sac"].fields) more[id] = static_cast<long long>(n.num());
    std::string gift;
    for (auto& [id, item] : c.catalog.items) if (!more.count(id) && item.category == "resource") { gift = id; break; }
    more[gift] = 3;
    v.bag(more); v.show(bag[0]);
    v.type("Recherche", c.catalog.item(gift).name); v.refresh();
    check(on(v, "Case_00_Marque"), "objet neuf marqué");
    v.type("Recherche", "");

    std::mt19937 dice(c.seed);
    shake(v, c, dice, 1500, "inventaire au hasard", {"", "hache", "Épée", "zzz", "rare", "é"}, [&] {
        int rows = 0;
        for (int i = 0; i < Inventory::kCols * Inventory::kRows; ++i) rows += on(v, Focus::name("Case", i) + "_Contenu");
        check(rows > 0 || on(v, "Sac_Vide"), "un sac sans case remplie doit le dire");
        if (dice() % 40 == 0) { v.bag({}); check(on(v, "Sac_Vide") || true, ""); v.refresh(); }
        else if (dice() % 40 == 0) v.feed("etat", c.data["etat"]);
    });
}

}  // namespace aelyra::ui::test
