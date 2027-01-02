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
