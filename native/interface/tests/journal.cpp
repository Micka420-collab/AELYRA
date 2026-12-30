#include "../journal.h"
#include "kit.h"

namespace aelyra::ui::test {

void journal(const Case& c) {
    const Catalog& catalog = c.catalog;
    const Json& game = c.data;
    const Sheet& sheet = c.sheet;
    check(c.pool("Ligne") == Journal::kRows && c.pool("Etape") == Journal::kSteps && c.pool("Butin") == Journal::kTiles && c.pool("Trace") == Journal::kTrail,
          "journal : mêmes nombres de cases dans la fiche et le C++");
    Journal j(catalog);
    j.refresh();
    check(on(j, "Page_Vide"), "journal vide annoncé");
    check(j.feed("quetes", game["depart"]), "état de départ lisible");
    check(j.feed("heros", game["heros"]) && j.feed("chemin", game["chemin"]), "personnage lisible");
    std::mt19937 dice(c.seed);
    int moment = 0;
    for (auto& m : game["moments"].items) {
        check(j.feed("changement", m["quetes"]), "moment lisible");
        verify(j, sheet, "moment " + std::to_string(++moment));
        const std::string first = m["quetes"].items[0]["id"].str();
        check(j.show(first) && j.chosen() == first, "montrer " + first);
        verify(j, sheet, "montrer " + first);
        shake(j, c, dice, 6, "geste au hasard " + std::to_string(moment), {"", "quai", "Oréa", "zzz", "é", "orven la"}, [&] {
            int rows = 0;
            for (int i = 0; i < Journal::kRows; ++i) {
                const std::string n = Focus::name("Ligne", i);
                rows += on(j, n);
                check(!on(j, n) || on(j, n + "_Section") != on(j, n + "_Quete"), n + " est une section ou une quête, jamais les deux");
            }
            check(rows > 0 || on(j, "Liste_Vide"), "une liste vide doit le dire");
        });
        j.type("Recherche", "");
    }
    // Chaque quête doit s'atteindre au clavier seul, sections dépliées et quêtes finies visibles.
    Journal k(catalog);
    k.feed("quetes", game["depart"]);
    std::set<std::string> wanted, seen;
    std::map<std::string, std::string> last;
    for (auto& m : game["moments"].items) { k.feed("changement", m["quetes"]); for (auto& q : m["quetes"].items) last[q["id"].str()] = q["state"].str(); }
    for (auto& [id, state] : last) if (state != "refused") wanted.insert(id);
    k.act(Act::Alt1); k.act(Act::Home);
    do seen.insert(k.chosen()); while (k.act(Act::Down));
    check(seen == wanted, "au clavier : " + std::to_string(seen.size()) + " quêtes atteintes sur " + std::to_string(wanted.size()));
    check(k.tracked().empty(), "parcourir la liste ne suit aucune quête");

    // Suivre, puis finir la quête suivie.
    Journal t(catalog);
    t.feed("quetes", game["depart"]);
    t.act(Act::Accept);
    check(t.tracked() == t.chosen() && !t.tracked().empty(), "Entrée suit la quête choisie");
    auto asked = t.requests();
    check(asked.size() == 1 && asked[0].verb == "suivre_quete" && asked[0].args[0] == t.tracked(), "une seule demande, avec la quête");
    t.answer("ouvrir_ecran", false, "Cet écran n’est pas encore relié au jeu"); t.refresh();
    check(on(t, "Avis"), "un refus s'affiche");
    t.act(Act::Down); check(!on(t, "Avis"), "le refus disparaît au geste suivant");
    t.answer("ouvrir_ecran", false, "Refus"); t.mouse(Mouse::Click, "Ligne_01"); check(!on(t, "Avis"), "ou au clic suivant");
    t.show(t.tracked());
    QuestRow done;
    done.id = t.tracked(); done.title = "Finie"; done.state = QuestState::Done; done.tab = QuestTab::Main;
    t.patch({done});
    check(t.tracked().empty(), "une quête finie n'est plus suivie");
    t.type("Recherche", "aucune quête ne porte ce nom");
    verify(t, sheet, "recherche sans résultat");
    check(on(t, "Liste_Vide"), "recherche sans résultat annoncée");
    t.act(Act::Back);
    check(!on(t, "Liste_Vide") && !t.closing(), "Échap efface d'abord la recherche");
    t.act(Act::Back);
    check(t.closing(), "Échap ferme ensuite le journal");
    t.type("Recherche", std::string(63, 'a') + "é");
    verify(t, sheet, "recherche trop longue");
}


}  // namespace aelyra::ui::test
