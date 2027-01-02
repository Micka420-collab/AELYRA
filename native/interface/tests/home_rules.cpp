// Ma demeure, règle par règle : chaque refus, chaque phrase et chaque mouvement, un cas à la fois.
#include <algorithm>
#include <cmath>

#include "../home.h"
#include "kit.h"

namespace aelyra::ui::test {

namespace {

using Strings = std::vector<std::string>;
const std::string nb = "\u00A0";

bool near(double a, double b) { return std::fabs(a - b) < 1e-9; }
Json num(double v) { Json j; j.kind = Json::Number; j.number = v; return j; }
Json flag(bool on) { Json j; j.kind = Json::Bool; j.flag = on; return j; }
Json word(const std::string& s) { Json j; j.kind = Json::String; j.text = s; return j; }
Json parsed(const std::string& s) { Json j; check(JsonReader::parse(s, j), "texte d'essai lisible : " + s); return j; }
Json with(Json d, const std::string& key, const Json& value) { d.set(key, value); return d; }
Json with_row(Json d, const std::string& list, size_t i, const std::string& key, const Json& value) {     // une ligne d'une liste, changée
    Json rows = d[list];
    rows.items.at(i).set(key, value);
    return with(std::move(d), list, rows);
}
std::string image(Home& v, const std::string& widget) { const Change* c = v.view().find(widget, Prop::Image); return c && on(v, widget) ? c->text : ""; }   // une image cachée garde la précédente
Strings hints(Home& v) { Strings out; for (int i = 0; i < kHints; ++i) if (on(v, "Aide_" + two(i))) out.push_back(text(v, "Aide_" + two(i) + "_Texte")); return out; }

// Un écran prêt à servir : la maison d'essai, sans rien en main ni en attente.
struct Bench {
    const Case& c;
    const Json &rules = c.data["regles"], &first = c.data["demeures"].items.at(0);
    Home v{c.catalog};
    Layout start;

    explicit Bench(const Case& given) : c(given) { fresh(); start = v.draft(); }
    void fresh() { fresh(first); }
    void fresh(const Json& home) {
        v.house(HomeState()); v.verbs({});
        check(v.feed("favoris", parsed("[]")) && v.feed("regles", rules) && v.feed("demeure", home), "demeure d'essai lisible");
        v.aim_away();
        while (style(v, "Onglet_00_Fond") != "Choisi") v.act(Act::NextTab);
        v.act(Act::Home);
        quiet();
    }
    void quiet() { v.requests(); v.cues(); }
    std::string name(const std::string& id) const { return c.catalog.item(id).name; }
    std::string notice() { return on(v, "Avis") ? text(v, "Avis") : ""; }
    void refused(const std::string& why, const std::string& when) {
        const Strings heard = v.cues();
        check(notice() == spaced(why) && v.requests().empty() && !v.dialog().open && !heard.empty() && heard.back() == "Refuser", when + " : « " + notice() + " »");
    }
    void heard(const Strings& want, const std::string& when) {
        const Strings got = v.cues();
        std::string all;
        for (auto& s : got) all += s + " ";
        check(got == want, "sons, " + when + " : " + all);
    }
    Json without(const std::string& id) const {                   // la règle, sans ce meuble
        Json rows = rules["meubles"];
        rows.items.erase(std::remove_if(rows.items.begin(), rows.items.end(), [&](const Json& m) { return m["id"].str() == id; }), rows.items.end());
        return with(rules, "meubles", rows);
    }
    size_t row(const std::string& id) const { for (size_t i = 0; i < v.draft().size(); ++i) if (v.draft()[i].item == id) return i; return 999; }
    int count() const { return v.focus().zone("Case").count; }
    Strings names() {                                             // la liste entière, telle que les légendes la montrent
        Strings out;
        for (int page = 0; page < 40; ++page) { if (!v.mouse(Mouse::Click, "Avant")) break; }
        for (int i = 0; i < count(); ++i) {
            const Zone& z = v.focus().zone("Case");
            while (i >= (z.top + z.rows) * z.cols) if (!v.mouse(Mouse::Click, "Apres")) return out;
            out.push_back(text(v, "Legende_" + two(i - z.top * z.cols)));
        }
        return out;
    }
    void finish(const std::string& id) { for (int guard = 0; guard < 12 && v.look().walls != id && v.look().floors != id; ++guard) v.act(Act::Right); }
    void building() { while (style(v, "Onglet_03_Fond") != "Choisi") v.act(Act::NextTab); v.act(Act::Home); quiet(); }
};

// ---------------------------------------------------------------- Refus

void refusals(const Case& c) {
    Bench b(c);
    Home& v = b.v;
    const std::string right = "Tu n’as pas ce droit ici";

    // Le droit de décorer, retiré pendant que le brouillon attend.
    const Json guest = with(b.first, "decorer", flag(false));
    v.show("table_coral"); v.act(Act::Alt3); b.quiet();
    check(v.changes() == 1, "un meuble rangé");
    v.feed("demeure", guest); b.quiet();
    v.act(Act::Alt1); b.refused(right, "valider sans le droit de décorer");
    v.act(Act::Back); v.act(Act::Accept);
    v.show("sun_rug"); b.quiet();
    for (int i = 0; i < 3; ++i) check(style(v, Focus::name("Geste", i) + "_Fond").find("Eteint") == 0, "geste éteint sans droit");
    check(text(v, "Fiche_Etat") == spaced(right) && style(v, "Fiche_Etat") == "Alerte", "la fiche dit pourquoi");
    v.act(Act::Accept); b.refused(right, "déplacer sans droit");
    v.act(Act::Alt3); b.refused(right, "ranger sans droit");
    v.mouse(Mouse::Click, "Geste_01"); b.refused(right, "tourner sans droit");
    v.show("rib_chest"); b.quiet(); v.act(Act::Accept); b.refused(right, "poser sans droit");
    check(v.grab(Focus::name("Case", v.focus().zone("Case").at % Home::kCases)).empty(), "rien ne se glisse sans droit");
    b.building(); b.finish("dusk"); v.act(Act::Accept); b.refused(right, "changer les murs sans droit");

    // Ce qui ne se pose pas.
    b.fresh();
    check(v.feed("regles", b.without("craft_bench")), "un objet de maison que la règle ne sait pas poser");
    v.act(Act::PrevTab);
    check(v.show("craft_bench") && v.focus().zone("Case").at == b.count() - 1, "ce qui ne se pose pas se montre, en dernier");
    check(text(v, "Fiche_Etat") == spaced("Ce n’est pas un meuble") && style(v, "Geste_00_Fond") == "Eteint" && !v.show("amber_mash") && !v.show("quay_bell_nobody"), "la fiche le dit");
    check(v.grab(Focus::name("Case", v.focus().zone("Case").at % Home::kCases)).empty(), "et ne se glisse pas");
    b.quiet(); v.act(Act::Accept); b.refused("Ce n’est pas un meuble", "poser ce qui n'est pas un meuble");

    // Salle pleine : la plus petite des deux limites compte, celle de la règle et celle de la salle.
    for (int which = 0; which < 2; ++which) {
        b.fresh(which ? with_row(b.first, "salles", 0, "maximum", num(7)) : b.first);
        if (!which) check(v.feed("regles", with(b.rules, "maximum", num(7))), "règle à sept meubles");
        v.show("rib_chest"); b.quiet();
        check(text(v, "Fiche_Etat") == "Trop de meubles pour cette pièce" && style(v, "Geste_00_Fond").find("Eteint") == 0, "la fiche d'une salle pleine");
        v.act(Act::Accept); b.refused("Trop de meubles pour cette pièce", "salle pleine");
        v.show("sun_rug"); v.act(Act::Alt3); v.show("rib_chest"); v.act(Act::Accept);
        check(v.holding(), "une place rendue suffit");
    }

    // Rien de bâti : l'écran reste debout.
    b.fresh(with_row(b.first, "salles", 0, "batie", flag(false)));
    check(!v.room() && v.scene().empty() && v.sights().empty() && v.look().walls.empty(), "aucune salle bâtie");
    check(v.show("rib_chest"), "le sac se regarde quand même");
    b.quiet(); v.act(Act::Accept); b.refused("Cette pièce n’est pas construite", "poser sans salle");
    v.show("sun_rug"); b.building(); v.act(Act::Right); b.quiet(); v.act(Act::Accept); check(v.requests().empty() && !v.dialog().open, "ni murs ni sols sans salle");

    // Murs et sols.
    const Json rich = with_row(with_row(b.first, "salles", 0, "murs", word("dusk")), "salles", 0, "sols", word("slate"));
    b.fresh(rich); b.building();
    check(v.look().floors == "slate" && v.look().walls == "lime" && v.look().preview, "essayer un mur garde le sol");
    b.finish("dusk"); b.quiet(); v.act(Act::Accept); b.refused("Déjà sur tes murs", "les murs déjà là");
    check(text(v, "Fiche_Etat") == spaced("Déjà sur tes murs"), "la fiche le dit aussi");
    v.act(Act::End); while (v.focus().zone("Case").at > 5) v.act(Act::Left);
    check(v.look().floors == "slate" && !v.look().preview && text(v, "Fiche_Nom") == "Ardoise", "le sol déjà là");
    b.quiet(); v.act(Act::Accept); b.refused("Déjà à tes pieds", "le sol déjà là");
    for (int have : {19, 20}) {
        b.fresh(with(b.first, "or", num(have))); b.building(); v.act(Act::Right); b.quiet();
        check(v.look().walls == "dawn", "Aurore coûte 20");
        check((text(v, "Fiche_Etat") == "Or insuffisant") == (have < 20), "la fiche compte l'or");
        v.act(Act::Accept);
        if (have < 20) b.refused("Or insuffisant", "murs trop chers"); else check(v.dialog().open, "juste assez d'or suffit");
        v.act(Act::Back);
    }
    b.fresh(); v.verbs({"estate.furnish"}); b.building(); v.act(Act::Right); v.act(Act::Accept);
    b.refused(kLater, "finition que le serveur ne sait pas encore poser");
    check(text(v, "Fiche_Etat") == spaced(kLater), "la fiche le dit");

    // Bâtir une salle : droits, limite du jour et or, juste en dessous et juste assez.
    const Json hall = with(with(with(b.first, "guilde", flag(true)), "retire", flag(true)), "reste", num(180));
    auto build = [&](const Json& home, const std::string& why, const std::string& when) {
        b.fresh(home); v.mouse(Mouse::Click, "Salle_01");
        if (why.empty()) check(v.dialog().open && b.notice().empty(), when); else b.refused(why, when);
        v.act(Act::Back); v.act(Act::Back);
    };
    build(with(b.first, "batir", flag(false)), right, "bâtir sans le droit");
    build(hall, "", "la limite du jour, juste assez");
    build(with(hall, "reste", num(179)), "Limite de retrait du jour atteinte", "la limite du jour, une pièce de trop");
    build(with(hall, "reste", num(-5)), "Limite de retrait du jour atteinte", "une limite dépassée");
    build(with(hall, "reste", Json()), "", "sans limite du jour");
    build(with(hall, "retire", flag(false)), "Ton rang ne permet pas de dépenser le trésor", "bâtir sans le droit de retrait");
    build(with(b.first, "retire", flag(false)), "", "chez soi, le rang ne compte pas");
    build(with(b.first, "caisse", num(179)), "Or insuffisant", "une pièce d'or de moins");
    build(with(b.first, "caisse", num(180)), "", "juste assez d'or");
    b.fresh(); v.verbs({"estate.furnish"}); v.mouse(Mouse::Click, "Salle_01"); b.refused(kLater, "salle que le serveur ne sait pas encore bâtir");
    v.mouse(Mouse::Click, "Salle_00"); check(b.notice().empty() && !v.dialog().open, "la salle où l'on est ne demande rien");
}

// ---------------------------------------------------------------- Questions

void questions(const Case& c) {
    Bench b(c);
    Home& v = b.v;
    auto asks = [&](const std::string& title, const std::string& said, const std::string& yes, const std::string& no, bool danger, const std::string& when) {
        const Dialog& d = v.dialog();
        check(d.open && d.title == title && d.text == said && d.yes == yes && d.no == no && d.danger == danger, when + " : « " + d.title + " » « " + d.text + " » « " + d.yes + " » « " + d.no + " »");
    };
    v.mouse(Mouse::Click, "Salle_01");
    asks("Bâtir « Mezzanine » ?", "6 × 5" + nb + "m, 8" + nb + "meubles au plus. Prix : 180" + nb + "or.", "Payer 180" + nb + "or", "Annuler", false, "bâtir");
    v.act(Act::Accept);
    const auto sent = v.requests();
    check(sent.size() == 1 && sent[0].verb == "estate.room" && sent[0].args == Strings({"e5", "loft", "180"}), "la salle se demande, au prix lu");
    v.mouse(Mouse::Click, "Salle_01"); v.act(Act::Accept);
    check(v.requests().empty() && b.notice() == spaced(kWait), "pas deux fois");
    b.fresh(with(with(b.first, "guilde", flag(true)), "retire", flag(true)));
    v.mouse(Mouse::Click, "Salle_02");
    asks("Bâtir « Cave » ?", "7 × 6" + nb + "m, 10" + nb + "meubles au plus. Prix : 240" + nb + "or, payés par la guilde.", "Payer 240" + nb + "or", "Annuler", false, "bâtir chez la guilde");

    b.fresh(with_row(b.first, "salles", 0, "murs", word("dawn"))); b.building();
    check(style(v, "Case_01_Fond").find("Choisie") == 0 || v.focus().zone("Case").at == 0, "finitions ouvertes");
    v.act(Act::Accept);
    asks("Changer les murs ?", "« Chaux » dans « Salle » : gratuit. Revenir à « Aurore » coûtera de nouveau 20" + nb + "or.", "Changer", "Annuler", false, "revenir au mur gratuit");
    v.act(Act::Accept);
    auto r = v.requests();
    check(r.size() == 1 && r[0].args == Strings({"e5", "main", "walls", "lime"}), "les murs se demandent");
    v.answer("estate.style", true, "");
    v.act(Act::Right); v.act(Act::Right); v.act(Act::Accept);
    asks("Changer les murs ?", "« Crépuscule » dans « Salle » : 20" + nb + "or. Revenir à « Aurore » coûtera de nouveau 20" + nb + "or.", "Payer 20" + nb + "or", "Annuler", false, "d'un mur payé à l'autre");
    v.act(Act::Back); v.act(Act::End); v.act(Act::Accept);
    asks("Changer le sol ?", "« Mosaïque des marées » dans « Salle » : 120" + nb + "or.", "Payer 120" + nb + "or", "Annuler", false, "le sol");
    v.act(Act::Accept);
    r = v.requests();
    check(r.size() == 1 && r[0].verb == "estate.style" && r[0].args == Strings({"e5", "main", "floors", "mosaic"}), "le sol se demande");
    b.fresh(); v.feed("regles", with_row(b.rules, "murs", 1, "prix", num(0))); b.building(); v.act(Act::Right); b.quiet(); v.act(Act::Accept);
    r = v.requests();
    check(!v.dialog().open && r.size() == 1 && r[0].args == Strings({"e5", "main", "walls", "dawn"}), "du gratuit au gratuit, sans question");
    b.heard({"Valider"}, "finition gratuite");
    v.act(Act::Accept);
    check(v.requests().empty() && b.notice() == spaced(kWait), "la même finition n'est pas demandée deux fois");
    b.heard({"Refuser"}, "finition déjà demandée");

    // Un brouillon attend : partir ou changer de salle le dit, au singulier et au pluriel.
    const Json two_rooms = with_row(with_row(b.first, "salles", 1, "batie", flag(true)), "salles", 1, "disposition", parsed("[[\"wind_bell\",1,0,0]]"));
    b.fresh(two_rooms);
    v.show("table_coral"); v.act(Act::Alt3);
    v.mouse(Mouse::Click, "Salle_01");
    asks("Quitter cette salle ?", "1" + nb + "changement n’est pas validé et sera perdu.", "Abandonner", "Rester", true, "changer de salle");
    v.act(Act::Back); v.act(Act::Back);
    asks("Partir sans valider ?", "1" + nb + "changement n’est pas validé. Il sera perdu et ta salle restera comme avant.", "Abandonner", "Rester", true, "partir");
    v.act(Act::Back); v.show("sun_rug"); v.act(Act::Alt3);
    v.mouse(Mouse::Click, "Salle_01");
    asks("Quitter cette salle ?", "2" + nb + "changements ne sont pas validés et seront perdus.", "Abandonner", "Rester", true, "changer de salle, au pluriel");
    v.act(Act::Back); v.act(Act::Back);
    asks("Partir sans valider ?", "2" + nb + "changements ne sont pas validés. Ils seront perdus et ta salle restera comme avant.", "Abandonner", "Rester", true, "partir, au pluriel");
    v.act(Act::Back);
    v.show("astral_chair"); v.act(Act::Accept); v.act(Act::Up);
    v.mouse(Mouse::Click, "Salle_01");
    check(!v.holding() && v.dialog().open && v.changes() == 2, "changer de salle repose d'abord ce que l'on tient");
    v.act(Act::Back);
    check(!v.holding() && v.changes() == 2, "et rester ne perd rien d'autre");
    v.act(Act::Accept); v.act(Act::Up); v.act(Act::Back); v.act(Act::Back);
    check(!v.holding() && v.dialog().title == "Partir sans valider ?", "Échap repose, puis demande");
    v.act(Act::Back); v.act(Act::Accept);
    check(v.holding(), "le fauteuil revient en main");
    v.mouse(Mouse::Click, "Fermer");
    check(!v.holding() && v.dialog().open, "la croix repose aussi avant de demander");
}

// ---------------------------------------------------------------- Salles

void rooms(const Case& c) {
    Bench b(c);
    Home& v = b.v;
    const Json two_rooms = with_row(with_row(b.first, "salles", 1, "batie", flag(true)), "salles", 1, "disposition", parsed("[[\"wind_bell\",1,0,0]]"));
    check(text(v, "Salle_01_Nom") == "Mezzanine" && text(v, "Salle_01_Compte") == "À bâtir, 180" + nb + "or" && on(v, "Salle_01_Cadenas") && !on(v, "Salle_00_Cadenas") && !on(v, "Salle_03"), "salles du plan");
    check(!v.feed("salle", parsed("{\"id\":\"loft\"}")) && !v.enter("grenier") && !v.enter("") && v.room()->plan.id == "main", "on n'entre pas dans une salle à bâtir ou inconnue");
    b.fresh(two_rooms);
    check(text(v, "Salle_01_Compte") == "1" + nb + "meuble sur 8" && !on(v, "Salle_01_Cadenas") && style(v, "Salle_00_Fond") == "Choisi" && style(v, "Salle_01_Fond") == "Normal", "une salle bâtie compte ses meubles");
    v.mouse(Mouse::Enter, "Salle_01"); check(style(v, "Salle_01_Fond") == "Vif", "salle survolée"); v.mouse(Mouse::Leave, "Salle_01");
    v.show("table_coral"); v.act(Act::Alt3); v.act(Act::PageUp); v.show("quay_lantern");
    v.aim(1.75, 0, int(b.row("quay_lantern"))); b.quiet();
    v.mouse(Mouse::Click, "Salle_01");
    check(v.room()->plan.id == "loft" && v.draft().size() == 1 && !v.changes() && !v.dialog().open, "sans changement, on passe d'une salle à l'autre");
    b.heard({"Page"}, "changer de salle");
    check(style(v, "Outil_00_Fond") == "Eteint" && style(v, "Outil_01_Fond") == "Eteint", "l'historique d'une salle ne sert pas dans l'autre");
    check(!v.sights().at(0).pointed && v.focus().on("Case", 0), "ni le meuble visé, ni le choix");
    int here = 0;
    for (int i = 0; i < b.count(); ++i) { here += v.sights().at(0).chosen; v.act(Act::Right); }
    check(here == 0, "la clochette est petite : elle est à l'onglet des décorations");
    check(v.show("wind_bell") && v.sights().at(0).chosen, "la salle neuve a sa propre liste");
    check(v.feed("salle", parsed("{\"id\":\"main\"}")) && v.room()->plan.id == "main", "l'hôte change de salle, par une porte");
    v.show("astral_chair"); v.act(Act::Accept);
    v.mouse(Mouse::Click, "Salle_01");
    check(!v.holding() && v.room()->plan.id == "loft", "changer de salle vide la main");

    // La salle où l'on est n'est plus bâtie : retour à la première qui l'est.
    v.feed("demeure", b.first);
    check(v.room()->plan.id == "main" && v.draft() == b.start && !v.changes(), "retour à une salle bâtie");

    // La salle payée s'ouvre, sauf si quelque chose attend ici.
    auto paid = [&](const std::function<void()>& before) {
        b.fresh(with(b.first, "caisse", num(5000)));
        v.mouse(Mouse::Click, "Salle_01"); v.act(Act::Accept);
        before();
        v.feed("demeure", two_rooms); v.answer("estate.room", true, "");
        return v.room()->plan.id;
    };
    check(paid([] {}) == "loft", "la salle neuve s'ouvre");
    check(paid([&] { v.show("table_coral"); v.act(Act::Alt3); }) == "main" && v.changes() == 1, "un brouillon attend : on reste");
    check(paid([&] { v.show("table_coral"); v.act(Act::Accept); }) == "main" && v.holding(), "un meuble en main : on reste");
    b.fresh(); v.mouse(Mouse::Click, "Salle_01"); v.act(Act::Accept); v.answer("estate.room", false, "Or insuffisant");
    check(v.room()->plan.id == "main" && b.notice() == "Or insuffisant", "refusée, elle ne s'ouvre pas");
}

// ---------------------------------------------------------------- Catalogue

void catalog_rows(const Case& c) {
    Bench b(c);
    Home& v = b.v;
    std::map<std::string, Piece> pieces;
    for (auto& m : b.rules["meubles"].items) pieces[m["id"].str()] = {m["w"].num(), m["d"].num(), m["tapis"].truthy()};
    auto expected = [&](int tab, const std::set<std::string>& loved) {
        std::set<std::string> known;
        for (auto& [id, n] : b.first["sac"].fields) if (n.num() > 0 && (pieces.count(id) || (tab == 4 && c.catalog.item(id).category == "housing"))) known.insert(id);
        for (auto& p : b.start) known.insert(p.item);
        std::vector<std::pair<std::string, std::string>> order;
        for (auto& id : known) {
            const ItemInfo& item = c.catalog.item(id);
            const bool won = !item.tradable || item.rarity == "legendary" || item.rarity == "mythic", small = pieces.count(id) && (pieces[id].rug || std::max(pieces[id].w, pieces[id].d) <= .6);
            if (tab == 4 || (tab == 2 ? won : !won && small == (tab == 1))) order.emplace_back((pieces.count(id) ? loved.count(id) ? "0" : "1" : "2") + fold(item.name), id);
        }
        std::sort(order.begin(), order.end());
        Strings out;
        for (auto& [key, id] : order) {
            if (tab != 4) for (auto& p : b.start) if (p.item == id) out.push_back(b.name(id));
            if (b.first["sac"][id].num() > 0) out.push_back(b.name(id));
        }
        return out;
    };
    const char* tabs[] = {"Mobilier", "Décoration", "Trophées", "Architecture", "Inventaire"};
    for (auto& loved : {std::set<std::string>(), std::set<std::string>({"wind_bell", "craft_bench", "banner_unbound"})}) {
        b.fresh();
        if (!loved.empty()) check(v.feed("favoris", parsed("[\"wind_bell\",\"craft_bench\",\"banner_unbound\"]")), "favoris reçus");
        for (int t = 0; t < Home::kTabs; ++t) {
            check(text(v, Focus::name("Onglet", t) + "_Nom") == tabs[t] && style(v, Focus::name("Onglet", t) + "_Fond") == "Choisi", "onglet choisi");
            if (t != 3) check(b.names() == expected(t, loved), std::string("liste de l'onglet ") + tabs[t]);
            v.act(Act::NextTab);
        }
    }
    check(style(v, "Onglet_00_Fond") == "Choisi", "après le dernier onglet, le premier");
    v.act(Act::PrevTab); check(style(v, "Onglet_04_Fond") == "Choisi", "avant le premier, le dernier");

    // Ce que porte une case : le nombre au sac, la coche de ce qui est posé, l'étoile d'un favori.
    b.fresh(); v.feed("favoris", parsed("[\"rib_chest\"]"));
    auto cell = [&] { return Focus::name("Case", v.focus().zone("Case").at % Home::kCases); };
    v.show("rib_chest"); check(image(v, cell() + "_Marque") == "UI/ICO_Etoile" && text(v, cell() + "_Nombre") == "3" && style(v, cell() + "_Icone") == "Normale", "un favori, trois au sac");
    v.show("astral_chair"); check(image(v, cell() + "_Marque") == "UI/ICO_Coche" && text(v, cell() + "_Nombre").empty(), "un meuble posé porte la coche, sans nombre");
    v.act(Act::Right); check(!on(v, cell() + "_Marque") && text(v, cell() + "_Nombre") == "2", "le même au sac");
    v.feed("regles", b.without("craft_bench")); v.show("craft_bench"); check(style(v, cell() + "_Icone") == "Eteinte" && style(v, "Onglet_04_Fond") == "Choisi", "ce qui ne se pose pas est pâle, à l'onglet du sac");
    b.fresh(with_row(b.first, "salles", 0, "murs", word("dusk")));
    while (style(v, "Onglet_03_Fond") != "Choisi") v.act(Act::NextTab);
    check(v.focus().zone("Case").at == 2 && image(v, "Case_02_Marque") == "UI/ICO_Coche" && image(v, "Case_04_Marque") == "UI/ICO_Coche" && !on(v, "Case_00_Marque") && !on(v, "Case_05_Marque"), "les finitions s'ouvrent sur le mur choisi, coché comme le sol");
    check(image(v, "Case_01_Icone") == "UI/Mur_dawn" && text(v, "Legende_06") == "Mosaïque des marées" && text(v, "Legende_07").empty(), "finitions montrées");

    // Les planches de la liste.
    b.fresh();
    const Zone& z = v.focus().zone("Case");
    const int total = b.count(), pages = (total + Home::kCases - 1) / Home::kCases;
    check(pages == 1 ? text(v, "Planche").empty() : !text(v, "Planche").empty(), "une seule planche ne se numérote pas");
    while (style(v, "Onglet_04_Fond") != "Choisi") v.act(Act::NextTab);
    const int last = z.lines();
    check(last >= 2 && text(v, "Planche") == "1 sur " + std::to_string(last) && style(v, "Avant_Fond") == "Eteint" && style(v, "Apres_Fond") == "Normal", "première planche : " + text(v, "Planche"));
    b.quiet(); v.mouse(Mouse::Click, "Avant"); check(z.top == 0, "rien avant la première"); b.heard({}, "au bout de la liste");
    v.mouse(Mouse::Click, "Apres"); check(z.top == 1 && text(v, "Planche") == "2 sur " + std::to_string(last) && style(v, "Avant_Fond") == "Normal", "planche suivante"); b.heard({"Page"}, "tourner la planche");
    v.mouse(Mouse::Enter, "Avant"); check(style(v, "Avant_Fond") == "Vif", "flèche survolée");
    while (z.top + 1 < last) v.mouse(Mouse::Click, "Apres");
    check(style(v, "Apres_Fond") == "Eteint", "dernière planche");
    v.mouse(Mouse::Click, "Avant"); check(z.top == last - 2, "planche précédente");
    v.act(Act::Home);
    check(!v.act(Act::Up) || !v.focus().on("Valider"), "depuis la rangée du haut, on ne tombe pas sur « Valider »");
    b.fresh(); while (style(v, "Onglet_04_Fond") != "Choisi") v.act(Act::NextTab);
    for (int i = 0; i < Home::kCases / 2; ++i) v.act(Act::Right);
    b.quiet(); v.act(Act::Up); check(v.focus().on("Valider"), "depuis la rangée du bas, « Valider »"); b.heard({"Survol"}, "monter à « Valider »");
    v.act(Act::Down); check(v.focus().on("Case", Home::kCases / 2), "et retour à la même case");
    v.act(Act::Home); v.act(Act::Left); check(v.focus().on("Outil"), "à gauche de la première case, les outils");

    // Chercher.
    b.fresh();
    b.quiet(); v.act(Act::Alt2); check(v.editing() == "Recherche", "chercher prend la main"); b.heard({"Saisir"}, "chercher");
    v.type("Recherche", fold(b.name("rib_chest")));
    check(b.count() >= 1 && text(v, "Fiche_Nom") == b.name("rib_chest") && v.focus().on("Case", 0) && style(v, "Onglet_00_Fond") == "Normal", "un nom, même sans accents");
    const int found = b.count();
    v.type("Autre", "zzz"); check(b.count() == found && text(v, "Recherche") == fold(b.name("rib_chest")), "un autre champ ne cherche rien");
    v.type("Recherche", c.catalog.rarity(c.catalog.item("astral_chair").rarity)); check(b.count() >= 2, "une rareté se cherche aussi");
    v.type("Recherche", b.name("astral_chair")); check(b.count() == 2, "un posé et ceux du sac");
    v.type("Recherche", "zzz");
    check(b.count() == 0 && text(v, "Case_Vide") == spaced("Rien ne porte ce nom chez toi.") && v.focus().on("Outil") && !on(v, "Case_00") && hints(v).back() == "Effacer", "rien de ce nom");
    check(on(v, "Fiche_Vide") && !on(v, "Fiche") && text(v, "Fiche_Vide") == spaced("Maison de la Braise. Salle : 9,08 × 7,54" + nb + "m."), "sans choix, la salle se présente : " + text(v, "Fiche_Vide"));
    v.act(Act::Back); check(b.count() == total && !on(v, "Case_Vide") && !v.closing() && hints(v).back() == "Quitter", "Échap rend toute la liste");
    check(v.show("table_coral") && on(v, "Fiche") && !on(v, "Fiche_Vide"), "la fiche revient");
    v.act(Act::Accept); v.type("Recherche", "fauteuil"); check(!v.holding(), "chercher repose ce que l'on tient");
    v.act(Act::NextTab); check(text(v, "Recherche").empty() && b.count() > 0 && style(v, "Onglet_01_Fond") == "Choisi", "changer d'onglet oublie la recherche");
    v.show("table_coral"); v.act(Act::Accept); v.mouse(Mouse::Click, "Onglet_02"); check(!v.holding() && style(v, "Onglet_02_Fond") == "Choisi", "et repose le meuble");

    // Les listes vides disent où trouver.
    for (auto& d : c.data["demeures"].items) {
        if (!d["guilde"].truthy()) continue;
        b.fresh(d);
        for (const char* empty : {"Aucun grand meuble. Les artisans et les marchés en vendent.", "Aucune décoration à poser.", "Aucun trophée. Les quêtes en donnent.", "", "Rien à poser dans le coffre de la guilde."}) {
            if (*empty) check(on(v, "Case_Vide") && text(v, "Case_Vide") == spaced(empty), std::string("liste vide : ") + text(v, "Case_Vide"));
            v.act(Act::NextTab);
        }
        b.fresh(with(d, "guilde", flag(false))); v.act(Act::PrevTab);
        check(text(v, "Case_Vide") == spaced("Rien à poser dans ton sac."), "sac vide");
    }
    v.feed("regles", b.rules);

    // Montrer un objet mène au bon onglet, d'où que l'on vienne.
    b.fresh(); b.building();
    for (auto [id, t] : {std::pair("astral_chair", 0), std::pair("seed_lamp", 1), std::pair("banner_unbound", 2)}) {
        check(v.show(id) && text(v, "Fiche_Nom") == b.name(id), std::string("montrer ") + id);
        check(style(v, Focus::name("Onglet", t) + "_Fond") == "Choisi", std::string("bon onglet pour ") + id);
    }
    check(v.feed("montrer", parsed("{\"objet\":\"rib_chest\"}")) && !v.feed("montrer", parsed("{\"objet\":\"amber_mash\"}")) && text(v, "Fiche_Nom") == b.name("rib_chest"), "l'hôte montre un objet");
}

// ---------------------------------------------------------------- Fiche, état, aide

void words(const Case& c) {
    Bench b(c);
    Home& v = b.v;
    auto rarity = [&](const char* id) { return c.catalog.rarity(c.catalog.item(id).rarity); };
    v.show("table_coral");
    check(text(v, "Fiche_Mesure") == spaced(rarity("table_coral") + " · 1,04 × 0,62" + nb + "m") && text(v, "Fiche_Etat") == spaced("Posé ici · 1 dans le sac") && style(v, "Fiche_Etat") == "Calme", "un meuble posé : " + text(v, "Fiche_Mesure") + " / " + text(v, "Fiche_Etat"));
    check(image(v, "Fiche_Genre") == image(v, "Onglet_00_Icone") && image(v, "Fiche_Image") == icon("table_coral"), "ses images");
    check(text(v, "Geste_00_Texte") == "Déplacer" && text(v, "Geste_01_Texte") == "Tourner" && text(v, "Geste_02_Texte") == "Ranger" && image(v, "Geste_01_Icone") == "UI/ICO_Rotation", "ses gestes");
    check(hints(v) == Strings({"Déplacer", "Valider", "Ranger", "Onglet suivant", "Chercher", "Quitter"}), "son aide");
    v.act(Act::Accept);
    check(text(v, "Fiche_Etat") == spaced("En main, tourné de 15°") && text(v, "Geste_00_Texte") == spaced("Remettre où il était") && style(v, "Geste_02_Fond") == "Normal" && text(v, "Valider_00_Texte") == "Poser ici", "en main : " + text(v, "Fiche_Etat"));
    check(text(v, "Etat_Texte") == "La place est libre" && style(v, "Etat_Texte") == "Libre" && image(v, "Etat_Icone") == "UI/ICO_Coche", "place libre");
    check(hints(v) == Strings({"Déplacer", "Tourner", "Petits pas", "Tourner la vue", "Poser", "Reposer"}), "aide en main");
    v.act(Act::Alt1); check(hints(v).at(2) == "Grands pas" && text(v, "Outil_03_Texte") == spaced("Pas : 5" + nb + "cm, 5°") && near(v.grid(), .05), "petits pas"); v.act(Act::Alt1);
    check(text(v, "Outil_03_Texte") == spaced("Pas : 25" + nb + "cm, 15°") && near(v.grid(), .25), "grands pas");
    v.act(Act::Back);
    v.show("rib_chest");
    check(text(v, "Fiche_Etat") == "3 dans le sac" && text(v, "Geste_00_Texte") == "Poser" && text(v, "Geste_01_Texte") == "Mettre en favori" && !on(v, "Geste_02"), "au sac : " + text(v, "Fiche_Etat"));
    v.act(Act::Accept);
    check(text(v, "Geste_00_Texte") == "Laisser dans le sac" && style(v, "Geste_02_Fond") == "Eteint" && text(v, "Fiche_Etat") == spaced("En main, tourné de 0°"), "neuf en main");
    v.mouse(Mouse::Click, "Geste_00"); check(!v.holding() && v.changes() == 0 && text(v, "Fiche_Nom") == b.name("rib_chest"), "laissé dans le sac");
    v.act(Act::Accept); v.act(Act::Alt3); check(!v.holding() && !v.changes(), "ranger un meuble neuf le laisse au sac");
    v.show("rib_chest"); b.quiet(); v.mouse(Mouse::Click, "Geste_01");
    check(text(v, "Geste_01_Texte") == "Retirer des favoris" && v.requests().at(0).args == Strings({"rib_chest", "1"}), "mis en favori"); b.heard({"Suivre"}, "favori");
    v.mouse(Mouse::Click, "Geste_01"); check(v.requests().at(0).args == Strings({"rib_chest", "0"}) && text(v, "Geste_01_Texte") == "Mettre en favori", "retiré des favoris");
    v.show("banner_unbound"); check(image(v, "Fiche_Genre") == image(v, "Onglet_02_Icone"), "un trophée porte la coupe");
    v.show("seed_lamp"); check(image(v, "Fiche_Genre") == image(v, "Onglet_01_Icone"), "une lampe porte le vase");
    v.show("table_coral"); v.act(Act::Alt3);
    check(text(v, "Etat_Texte") == spaced("1" + nb + "changement à valider") && style(v, "Etat_Texte") == "Attente" && image(v, "Etat_Icone") == "UI/ICO_Losange" && style(v, "Valider_00_Fond") == "Normal", "un changement : " + text(v, "Etat_Texte"));
    check(hints(v) == Strings({"Poser", "Valider", "Annuler", "Onglet suivant", "Chercher", "Quitter"}), "l'aide propose d'annuler");
    v.feed("demeure", with(b.first, "decorer", flag(false)));
    check(text(v, "Etat_Texte") == spaced("Tu n’as pas ce droit ici") && style(v, "Etat_Texte") == "Refus" && image(v, "Etat_Icone") == "UI/ICO_Cadenas", "et ce qui empêche de valider");
    b.fresh(); check(!on(v, "Etat"), "rien à dire au départ");
    b.building(); v.act(Act::Right);
    check(text(v, "Etat_Texte") == spaced("Aperçu : rien n’est encore payé") && style(v, "Etat_Texte") == "Attente" && image(v, "Etat_Icone") == "UI/ICO_Portique", "aperçu");
    check(text(v, "Fiche_Nom") == "Aurore" && text(v, "Fiche_Mesure") == spaced("Murs de « Salle »") && text(v, "Fiche_Etat") == spaced("Tu as 1\u202F522" + nb + "or") && image(v, "Fiche_Image") == "UI/Mur_dawn" && text(v, "Geste_00_Texte") == spaced("Choisir, 20" + nb + "or") && !on(v, "Geste_01"), "une finition : " + text(v, "Fiche_Mesure"));
    check(hints(v).front() == "Choisir", "son aide");
    v.act(Act::End); check(text(v, "Fiche_Mesure") == spaced("Sol de « Salle »"), "un sol");
    b.fresh(with_row(b.first, "salles", 0, "murs", word("dawn"))); b.building(); v.act(Act::Home); check(text(v, "Geste_00_Texte") == spaced("Choisir, gratuit"), "gratuit");
    for (auto& d : c.data["demeures"].items) if (d["guilde"].truthy()) { b.fresh(with(d, "sac", parsed("{\"rib_chest\":2}"))); v.show("rib_chest"); check(text(v, "Fiche_Etat") == "2 au coffre", "chez la guilde : " + text(v, "Fiche_Etat")); }

    // Ce que dit une réponse, au singulier, au pluriel et à vide.
    auto said = [&](const std::string& layout) {
        b.fresh(with_row(b.first, "salles", 0, "disposition", parsed(layout)));
        v.show("table_coral"); v.act(v.sights().empty() ? Act::Accept : Act::Alt3); if (v.holding()) v.act(Act::Accept);
        v.act(Act::Alt1); check(v.requests().size() == 1, "demandé"); v.answer("estate.furnish", true, "");
        return b.notice();
    };
    check(said("[[\"table_coral\",0,0,0]]") == spaced("C’est fait : la salle est vide."), "salle vidée : " + b.notice());
    check(said("[]") == spaced("C’est fait : 1" + nb + "meuble est en place."), "un seul meuble : " + b.notice());
    check(said("[[\"table_coral\",0,0,0],[\"wind_bell\",2,0,0],[\"cut_page\",3,0,0]]") == spaced("C’est fait : 2" + nb + "meubles sont en place."), "plusieurs : " + b.notice());
}

// ---------------------------------------------------------------- Historique et sons

void gestures(const Case& c) {
    Bench b(c);
    Home& v = b.v;
    v.act(Act::PageUp); b.refused("Aucune action à annuler", "rien à annuler");
    v.act(Act::PageDown); b.refused("Aucune action à rétablir", "rien à rétablir");
    v.show("table_coral"); b.quiet(); v.act(Act::Alt3); b.heard({"Lacher"}, "ranger");
    check(text(v, "Fiche_Nom") == b.name("table_coral") && text(v, "Geste_00_Texte") == "Poser", "le meuble rangé reste choisi, dans le sac");
    const Layout one = v.draft();
    v.show("sun_rug"); v.act(Act::Alt3);
    const Layout two_less = v.draft();
    b.quiet(); v.act(Act::PageUp); check(v.draft() == one, "annuler"); b.heard({"Page"}, "annuler");
    v.act(Act::PageUp); check(v.draft() == b.start, "annuler encore");
    v.act(Act::PageDown); v.act(Act::PageDown); check(v.draft() == two_less, "tout rétablir");
    v.act(Act::PageUp);
    v.show("quay_lantern"); v.act(Act::Alt3); b.quiet();
    const Layout other = v.draft();
    v.act(Act::PageDown); b.refused("Aucune action à rétablir", "un nouveau geste efface ce qui était à rétablir");
    check(v.draft() == other && style(v, "Outil_01_Fond") == "Eteint", "le brouillon ne bouge pas");
    v.show("astral_chair"); v.act(Act::Accept); v.act(Act::Up); b.quiet();
    v.mouse(Mouse::Click, "Outil_00"); check(!v.holding() && v.draft() == other, "annuler avec un meuble en main le repose seulement"); b.heard({"Lacher"}, "reposer");
    v.mouse(Mouse::Click, "Outil_00"); check(v.draft() == one, "puis annule");

    // Le meuble visé n'est plus le même une fois la salle changée.
    b.fresh();
    auto pointed = [&] { int n = 0; for (auto& s : v.sights()) n += s.pointed; return n; };
    v.aim(-1.5, -1, 2); check(pointed() == 1 && v.sights().at(2).pointed, "un meuble visé");
    v.show("table_coral"); v.act(Act::Alt3); check(pointed() == 0, "ranger oublie ce qui était visé");
    v.aim(1.75, 0, 1); v.act(Act::PageUp); check(pointed() == 0, "annuler aussi");
    v.aim(1.75, 0, 1); v.feed("demeure", with(b.first, "or", num(5))); check(pointed() == 0, "une nouvelle du serveur aussi");
    v.aim(1.75, 0, 99); check(pointed() == 0, "un rang inconnu ne vise rien");
    v.aim(1.75, 0, 1); v.aim(std::nan(""), 0, 1); check(pointed() == 0, "un point illisible non plus");
    v.aim(1.75, 0, 1); check(v.feed("viser", parsed("{}")) && pointed() == 0, "la souris quitte la salle");
    check(v.feed("viser", parsed("{\"x\":1.75,\"z\":0,\"meuble\":3}")) && v.sights().at(3).pointed, "l'hôte dit ce qui est visé");
    check(!v.feed("saisir", parsed("{\"meuble\":-1}")) && !v.feed("saisir", parsed("{\"meuble\":7}")) && !v.holding() && v.feed("saisir", parsed("{\"meuble\":6}")) && v.holding() && pointed() == 0, "l'hôte saisit un meuble");
    check(v.feed("lacher", parsed("{}")) && !v.holding() && v.draft() == b.start, "et le lâche");

    // À la souris, sur le monde.
    b.fresh();
    v.aim(-1.5, -1, 2); b.quiet(); v.mouse(Mouse::Click, "Monde");
    check(!v.holding() && v.sights().at(2).chosen && v.focus().on("Case"), "un clic choisit"); b.heard({"Survol"}, "choisir dans le monde");
    v.mouse(Mouse::Click, "Monde"); check(v.holding(), "un second prend"); b.heard({"Plier"}, "prendre");
    check(!v.lift(0), "une seule chose en main");
    v.mouse(Mouse::Click, "Monde"); check(!v.holding(), "un clic pose"); b.heard({"Valider"}, "poser");
    v.mouse(Mouse::Second, "Monde"); check(v.holding() && v.held().item == "table_coral" && v.focus().on("Case"), "un clic droit prend tout de suite");
    b.quiet(); v.mouse(Mouse::Second, "Monde"); check(!v.holding(), "un autre repose"); b.heard({"Lacher"}, "reposer d'un clic droit");
    v.aim_away(); v.mouse(Mouse::Second, "Monde"); v.mouse(Mouse::Click, "Monde"); check(!v.holding() && v.draft() == b.start, "dans le vide, rien");
    v.show("table_coral");
    auto cell = [&] { return Focus::name("Case", v.focus().zone("Case").at % Home::kCases); };
    v.mouse(Mouse::Second, cell()); check(v.draft().size() == b.start.size() - 1, "un clic droit sur une case range");
    v.show("rib_chest"); b.quiet(); v.mouse(Mouse::Second, cell()); check(v.requests().at(0).verb == "preferer_meuble", "et sur le sac, met en favori");
    b.building(); v.mouse(Mouse::Second, "Case_01"); check(v.requests().empty() && !v.dialog().open, "une finition n'a pas de second geste");

    // Vue et zoom.
    b.fresh();
    const int zoom = v.camera().zoom;
    b.quiet();
    for (const char* name : {"Vue de la gauche", "Vue du fond", "Vue de la droite", "Vue de haut", "Vue de la porte"}) { v.mouse(Mouse::Click, "Outil_04"); check(text(v, "Outil_04_Texte") == name && v.camera().above == (std::string(name) == "Vue de haut"), std::string("la vue tourne : ") + text(v, "Outil_04_Texte")); b.heard({"Page"}, "tourner la vue"); }
    for (int i = 0; i < Home::kZooms; ++i) { v.mouse(Mouse::Click, "Outil_05"); const char* names[] = {"Zoom large", "Zoom moyen", "Zoom proche"}; check(text(v, "Outil_05_Texte") == names[v.camera().zoom] && v.camera().zoom == (zoom + i + 1) % Home::kZooms, "le zoom fait le tour"); }
    for (int i = 0; i < 5; ++i) v.mouse(Mouse::WheelUp, "Monde");
    check(v.camera().zoom == Home::kZooms - 1 && !v.mouse(Mouse::WheelUp, "Monde"), "au plus près");
    check(!v.mouse(Mouse::WheelDown, "Fiche") && v.camera().zoom == Home::kZooms - 1, "la molette ailleurs ne zoome pas");
    for (int i = 0; i < 5; ++i) v.mouse(Mouse::WheelDown, "Monde");
    check(v.camera().zoom == 0, "au plus loin");
    b.quiet(); v.mouse(Mouse::Click, "Outil_02"); check(text(v, "Outil_02_Texte") == spaced("Aimant : non") && near(v.grid(), 0), "aimant coupé"); b.heard({"Plier"}, "aimant");
    v.mouse(Mouse::Click, "Outil_02"); check(text(v, "Outil_02_Texte") == spaced("Aimant : oui"), "aimant remis");
    v.mouse(Mouse::Click, "Outil_03"); check(near(v.grid(), .05), "petits pas"); v.mouse(Mouse::Click, "Outil_03");
    b.quiet(); v.mouse(Mouse::Click, "Onglet_02"); b.heard({"Page"}, "changer d'onglet");
    v.act(Act::Back); b.heard({"Fermer"}, "partir"); v.opened();

    // L'écran se cache : rien en main, aucune question, mais le brouillon attend.
    b.fresh(); v.show("table_coral"); v.act(Act::Alt3); v.show("sun_rug"); v.act(Act::Accept); v.aim(1.75, 0, 1); v.away();
    check(!v.holding() && v.changes() == 1 && pointed() == 0, "caché, l'écran garde le brouillon et lâche le reste");
    v.act(Act::Back); check(v.dialog().open, "question"); v.away(); check(!v.dialog().open && v.changes() == 1, "et aucune question ne reste");
}

// ---------------------------------------------------------------- Placer

void placing(const Case& c) {
    Bench b(c);
    Home& v = b.v;
    const double w = v.room()->plan.w / 2, d = v.room()->plan.d / 2;
    auto times = [&](Act a, int n) { for (int i = 0; i < n; ++i) v.act(a); };
    auto empty_room = [&] { b.fresh(with_row(b.first, "salles", 0, "disposition", parsed("[]"))); };
    const double long_side = 1.04 / 2, short_side = .62 / 2;     // table_coral
    auto inside = [](double wall, double half) { return std::floor((wall - half) * 1000 + 1e-6) / 1000; };

    // Tourner au contact d'un mur y reste, sur chacun des quatre ; loin des murs, tourner ne déplace rien.
    for (int side = 0; side < 4; ++side) {
        const Act way = side == 0 ? Act::Right : side == 1 ? Act::Left : side == 2 ? Act::Up : Act::Down;
        empty_room(); v.show("table_coral"); v.act(Act::Accept);
        if (side == 3) times(Act::Right, 8);                      // la porte est au milieu du mur du bas
        times(way, 40); b.quiet();
        const bool sideways = side < 2;
        auto at = [&] { return std::fabs(sideways ? v.held().x : v.held().z); };
        check(near(at(), sideways ? inside(w, long_side) : inside(d, short_side)), "au mur : " + std::to_string(at()));
        v.act(Act::NextTab); b.heard({"Survol"}, "tourner");
        times(Act::NextTab, 5);
        check(near(std::fabs(std::remainder(v.held().yaw, 180)), 90) && near(at(), sideways ? inside(w, short_side) : inside(d, long_side)), "tourné, il touche encore le mur : " + std::to_string(at()));
    }
    empty_room(); v.show("table_coral"); v.act(Act::Accept); times(Act::PrevTab, 6);
    check(near(v.held().x, 0) && near(v.held().z, 0) && near(v.held().yaw, 90), "au milieu, il tourne sur place");
    v.act(Act::Alt1); v.act(Act::PrevTab); check(near(v.held().yaw, 95), "cinq degrés à petits pas"); v.act(Act::NextTab); v.act(Act::Alt1); v.act(Act::NextTab); check(near(v.held().yaw, 75), "quinze à grands pas");
    b.quiet(); v.act(Act::Up); check(near(v.held().z, .25), "une flèche avance d'un pas"); b.heard({"Survol"}, "pousser");

    // Sans aimant, tourner ou pousser ne colle à rien ; suivre la souris arrondit au centimètre.
    v.act(Act::Alt2); v.aim(1.23456, -.98765, -1); check(near(v.held().x, 1.23) && near(v.held().z, -.99), "au centimètre");
    v.aim(500, -500, -1); check(std::fabs(v.held().x - w) <= .005 && std::fabs(v.held().z + d) <= .005 && !v.verdict().ok(), "jamais plus loin que les murs : " + std::to_string(v.held().x));
    const Placed far = v.held(); v.act(Act::NextTab); check(near(v.held().x, far.x) && near(v.held().z, far.z), "sans aimant, tourner ne rentre rien");
    v.act(Act::Alt2);

    // Avec l'aimant : la grille, l'alignement sur un autre meuble, puis le mur.
    b.fresh(); v.show("seed_lamp"); v.act(Act::Accept);
    v.aim(2.6, 1.13, -1); check(near(v.held().x, 2.5) && near(v.held().z, 1.25), "la grille");
    v.aim(3.05, 3.28, -1); check(near(v.held().z, 3.317), "aligné sur le four : " + std::to_string(v.held().z));
    v.aim(-3.19, 0, -1); check(near(v.held().x, -3.25), "aligné sur la harpe");
    v.aim(w - .3, 1.13, -1); check(near(v.held().x, inside(w, .15)), "attiré par le mur");
    v.aim(-w - 4, 1.13, -1); check(near(v.held().x, -inside(w, .15)), "au-delà du mur, au contact");
    const Placed kept = v.held(); v.act(Act::Back);
    v.show("table_coral"); v.act(Act::Alt3); v.act(Act::Back); check(v.dialog().open, "une question");
    v.act(Act::Back); check(kept.item == "seed_lamp", "la lampe d'avant");

    // Saisi par le bord, le meuble garde son écart sous la souris ; une flèche l'oublie.
    b.fresh(); const int lamp = int(b.row("quay_lantern"));
    v.aim(2.1, .35, lamp); check(v.lift(lamp), "saisi par le bord");
    v.aim(2.6, .85, -1); check(near(v.held().x, 2.25) && near(v.held().z, .5), "l'écart est gardé : " + std::to_string(v.held().x));
    v.act(Act::Up); v.aim(3, 1, -1); check(near(v.held().x, 3) && near(v.held().z, 1), "après une flèche, le meuble vient sous la souris : " + std::to_string(v.held().x));
    v.act(Act::Back);

    // Une pièce plate poussée contre un mur lui tourne le dos.
    for (auto [way, yaw] : {std::pair(Act::Right, 90.), std::pair(Act::Left, 270.), std::pair(Act::Up, 180.)}) {
        empty_room(); v.aim(0, 0, -1); v.show("banner_unbound"); v.act(Act::Accept);
        for (int i = 0; i < 3 && near(v.held().yaw, yaw); ++i) v.act(Act::NextTab);
        times(way == Act::Right ? Act::Left : way == Act::Left ? Act::Right : Act::Down, 10); times(way, 60);
        check(near(v.held().yaw, yaw) && v.verdict().ok(), "bannière poussée au mur : " + std::to_string(v.held().yaw));
        v.act(Act::Back);
    }

    // La place proposée est la plus proche de la souris parmi celles de la grille, et toujours permise.
    HomeRules rules;
    for (auto& m : b.rules["meubles"].items) rules.furniture[m["id"].str()] = {m["w"].num(), m["d"].num(), m["tapis"].truthy()};
    rules.door_w = 1.2; rules.door_clear = 1; rules.most = 100;
    for (const char* id : {"rib_chest", "seed_lamp", "craft_bench", "sun_rug", "trophy_plinth"})
        for (auto [x, z] : {std::pair(0., 0.), std::pair(1.7, .1), std::pair(-1.4, -.9), std::pair(4., 3.4), std::pair(0., -3.6)}) {
            Layout rest;
            for (auto& p : b.start) if (p.item != id) rest.push_back(p);
            b.fresh(with_row(b.first, "salles", 0, "disposition", parsed(write_layout(rest))));
            v.aim(x, z, -1); v.show(id); v.act(Act::Accept);
            const Placed got = v.held();
            check(v.verdict().ok(), std::string("place permise pour ") + id);
            const double best = std::hypot(got.x - x, got.z - z);
            for (int i = -20; i <= 20; ++i) for (int k = -16; k <= 16; ++k) {
                if (std::hypot(i * .25 - x, k * .25 - z) >= best - 1e-9) continue;
                Layout all = rest;
                all.push_back({id, i * .25, k * .25, 0});
                check(!check_layout(rules, c.catalog, v.room()->plan, all).ok(), std::string("une place plus proche était libre pour ") + id);
            }
            v.act(Act::Back);
        }

    // Ce qui gêne se montre, et lui seul : un tapis ne gêne pas un fauteuil.
    b.fresh(); v.show("astral_chair"); v.act(Act::Accept);
    auto blocking = [&] { Strings out; for (auto& s : v.sights()) if (s.blocks) out.push_back(s.at.item); return out; };
    check(blocking().empty() && v.verdict().ok() && v.sights().at(b.row("astral_chair")).possible, "sur le tapis, rien ne gêne");
    v.aim(-1.5, -1, -1); check(blocking() == Strings({"table_coral"}) && !v.sights().at(b.row("astral_chair")).possible, "sur la table, la table");
    v.act(Act::Back); check(blocking().empty(), "reposé, plus rien");
    v.show("sun_rug"); v.act(Act::Accept); v.aim(-1.5, -1, -1); check(blocking().empty() && v.verdict().ok(), "un tapis passe sous la table");
    v.act(Act::Back);

    // Glisser depuis la liste.
    b.fresh();
    auto cell = [&] { return Focus::name("Case", v.focus().zone("Case").at % Home::kCases); };
    v.show("astral_chair");
    check(v.grab(cell()) == icon("astral_chair") && !v.drop(cell(), "Monde"), "sans viser la salle, rien ne se pose");
    v.aim(3, 1, -1); check(v.drop(cell(), "Monde") && !v.holding() && v.changes() == 1 && near(v.draft().at(b.row("astral_chair")).x, 3), "un meuble posé se glisse ailleurs");
    v.show("rib_chest"); v.aim(-1.5, -1, -1); check(v.drop(cell(), "Monde") && v.holding() && !v.verdict().ok(), "lâché sur la table, il reste en main");
    check(v.grab(cell()).empty(), "la main pleine n'emporte rien d'autre"); v.act(Act::Back);
    v.act(Act::Back); check(v.dialog().open && v.grab(cell()).empty() && !v.lift(0), "une question attend : rien ne se prend");
    v.act(Act::Back); b.building(); check(v.grab("Case_01").empty() && v.grab("Outil_00").empty() && v.grab("Case_09").empty(), "ni une finition, ni un outil, ni une case vide");
}

// Le sol se parcourt dans les quatre sens : deux cloisons obligent à aller au fond, puis à revenir vers la porte.
void corridors(const Case& c) {
    HomeRules rules;
    const std::string item = c.catalog.items.begin()->first;
    rules.furniture[item] = {.1, 3.6, false};
    rules.door_w = 1.2; rules.door_clear = .8; rules.most = 100;
    const Room room{"", "", 8, 5, 40, 0};
    Layout sides{{item, -.8, -.7, 0}, {item, .8, -.7, 0}};
    check(check_layout(rules, c.catalog, room, sides).ok(), "au fond, puis retour de chaque côté de la porte");
    sides.push_back({item, 0, 1.2, 90});
    check(check_layout(rules, c.catalog, room, sides).reason == "On ne pourrait plus entrer dans la pièce", "le fond fermé, il ne reste que le couloir");
}

// ---------------------------------------------------------------- Ce qui ne se voit qu'après coup

void aftermath(const Case& c) {
    Bench b(c);
    Home& v = b.v;
    auto cell = [&] { return Focus::name("Case", v.focus().zone("Case").at % Home::kCases); };
    auto pointed = [&] { int n = 0; for (auto& s : v.sights()) n += s.pointed; return n; };
    auto blocks = [&] { int n = 0; for (auto& s : v.sights()) n += s.blocks; return n; };

    // Avant la première nouvelle du serveur, la main est sur les outils : eux seuls existent.
    Home blank(c.catalog);
    blank.act(Act::Down);
    check(blank.focus().on("Outil", 1), "sans demeure, on parcourt les outils");

    // Tourner depuis la fiche : fait d'un geste si la place le permet, sinon le meuble reste en main.
    v.show("rib_chest"); b.quiet(); v.act(Act::Accept); b.heard({"Plier"}, "prendre un meuble neuf"); v.act(Act::Back);
    v.show("quay_lantern"); const double yaw = v.draft()[b.row("quay_lantern")].yaw;
    v.mouse(Mouse::Click, "Geste_01");
    check(!v.holding() && v.changes() == 1 && near(v.draft()[b.row("quay_lantern")].yaw, turned(yaw - 15)), "tourné et reposé : " + std::to_string(v.draft()[b.row("quay_lantern")].yaw));
    b.fresh(with_row(b.first, "salles", 0, "disposition", parsed("[[\"table_coral\",0,0,0],[\"rib_chest\",0,0.57,0]]")));
    v.show("table_coral"); v.mouse(Mouse::Click, "Geste_01");
    check(v.holding() && !v.verdict().ok() && blocks() == 1 && v.changes() == 0, "tourné contre le coffre, il reste en main");
    v.act(Act::Alt3); check(!v.holding() && blocks() == 0 && v.draft().size() == 1 && v.verdict().reason.empty(), "rangé, plus rien ne gêne");
    v.act(Act::PageUp);

    // Un geste refusé pâlit jusqu'à son texte.
    b.fresh(with(b.first, "decorer", flag(false))); v.show("table_coral");
    check(style(v, "Geste_00_Texte") == "Eteint", "texte éteint sans droit");
    b.fresh(); v.show("table_coral"); check(style(v, "Geste_00_Texte") == "Normal", "texte vif avec");

    // Un premier clic choisit, le second agit.
    v.mouse(Mouse::Click, "Case_01"); check(!v.holding() && v.focus().on("Case", 1), "un clic choisit la case");
    v.mouse(Mouse::Click, "Case_01"); check(v.holding(), "un second prend le meuble"); v.act(Act::Back);

    // Une planche ne tourne que par ses flèches.
    while (style(v, "Onglet_04_Fond") != "Choisi") v.act(Act::NextTab);
    v.act(Act::Home); v.mouse(Mouse::Click, "Fiche"); v.mouse(Mouse::Click, "Etat");
    check(v.focus().zone("Case").top == 0, "un clic à côté ne tourne pas la planche");

    // Prendre dans la salle montre le meuble dans la liste, même depuis un autre onglet.
    b.fresh(); b.building();
    v.aim(-1.5, -1, int(b.row("table_coral"))); v.mouse(Mouse::Second, "Monde");
    check(v.held().item == "table_coral" && style(v, "Onglet_00_Fond") == "Choisi" && text(v, Focus::name("Legende", v.focus().zone("Case").at)) == b.name("table_coral"), "pris dans la salle, montré dans la liste");
    v.act(Act::Back);

    // Un meuble neuf une fois posé : c'est lui que l'on tient à l'œil, pas ceux du sac.
    v.show("rib_chest"); v.act(Act::Accept); v.act(Act::Accept);
    check(!v.holding() && v.left("rib_chest") == 2 && image(v, cell() + "_Marque") == "UI/ICO_Coche" && text(v, "Geste_00_Texte") == "Déplacer", "le coffre posé est choisi");

    // La souris oublie l'ancienne salle ; une pièce plate cherche un mur, même visée au milieu.
    Json two = with_row(with_row(b.first, "salles", 1, "batie", flag(true)), "salles", 1, "disposition", parsed("[]"));
    b.fresh(two); v.aim(3, 2, int(b.row("table_coral"))); v.mouse(Mouse::Click, "Salle_01");
    v.show("seed_lamp"); check(pointed() == 0, "rien de visé dans la nouvelle salle");
    v.act(Act::Accept); check(v.holding() && std::hypot(v.held().x, v.held().z) < 1, "la place proposée repart du milieu : " + std::to_string(v.held().x));
    v.act(Act::Back);
    b.fresh(with_row(b.first, "salles", 0, "disposition", parsed("[]")));
    const Room room = v.room()->plan;
    const Piece flat = [&] { for (auto& m : b.rules["meubles"].items) if (m["id"].str() == "banner_unbound") return Piece{m["w"].num(), m["d"].num(), false}; return Piece(); }();
    const struct { double x, z, yaw; } walls[] = {{0, 1, 180}, {1, 0, 90}, {-1, 0, 270}, {-.8, -1, 0}};      // le fond, la droite, la gauche, et le côté de la porte
    for (auto& at : walls) {
        v.aim(at.x * room.w / 2 * .7, at.z * room.d / 2 * .7, -1); v.show("banner_unbound"); v.act(Act::Accept);
        const Placed got = v.held();
        const bool sideways = at.z == 0;
        const double gap = sideways ? room.w / 2 - std::fabs(got.x) : room.d / 2 - std::fabs(got.z);
        check(near(got.yaw, at.yaw) && gap >= flat.d / 2 - 1e-9 && gap < flat.d / 2 + .002 && (sideways ? got.x * at.x : got.z * at.z) > 0 && v.verdict().ok(),
              "bannière dos au mur le plus proche : " + std::to_string(got.x) + " " + std::to_string(got.z) + " " + std::to_string(got.yaw));
        v.act(Act::Back);
    }
    v.aim(0, 0, -1); v.show("banner_unbound"); v.act(Act::Accept);
    check(std::min(room.w / 2 - std::fabs(v.held().x), room.d / 2 - std::fabs(v.held().z)) < .1, "au milieu de la salle, elle va quand même au mur"); v.act(Act::Back);

    // Trois décimales, jamais plus : c'est ce que le serveur garde.
    auto tidy = [](const Placed& p) { return p.x == std::round(p.x * 1000) / 1000 && p.z == std::round(p.z * 1000) / 1000 && p.yaw == std::round(p.yaw * 1000) / 1000; };
    for (const char* id : {"table_coral", "seed_lamp"}) {
        v.show(id); v.act(Act::Accept); v.act(Act::Alt1);
        for (int i = 0; i < 90; ++i) { v.act(i % 3 ? Act::Right : Act::Up); check(tidy(v.held()), "poussé, à trois décimales"); }
        for (int i = 0; i < 40; ++i) { v.act(Act::NextTab); check(tidy(v.held()), "tourné, à trois décimales"); }
        for (int i = 0; i < 90; ++i) { v.aim(-4 + i * .0937, -3 + i * .0673, -1); check(tidy(v.held()), "suivi, à trois décimales"); }
        v.act(Act::Alt1); v.act(Act::Back);
    }

    // Depuis la salle, un clic droit rend la main à la liste ; sans liste, aux outils.
    b.fresh(); v.mouse(Mouse::Second, "Monde"); check(v.focus().on("Case"), "clic droit dans le vide : la liste garde la main");
    b.fresh(with(with_row(b.first, "salles", 0, "disposition", parsed("[]")), "sac", parsed("{}"))); v.mouse(Mouse::Second, "Monde"); check(v.focus().on("Outil"), "sans rien à poser, les outils"); v.mouse(Mouse::Click, "Monde"); check(v.focus().on("Outil"), "un clic aussi");

    // Le serveur change une étoile ou la place des autres pendant que l'on regarde.
    b.fresh(); v.show("rib_chest"); check(!on(v, cell() + "_Marque"), "pas d'étoile");
    v.feed("favoris", parsed("[\"rib_chest\"]")); check(image(v, cell() + "_Marque") == "UI/ICO_Etoile", "une étoile, tout de suite");
    b.fresh(); v.show("quay_lantern"); v.act(Act::Alt3); v.act(Act::End); v.act(Act::Up); if (!v.focus().on("Valider")) v.mouse(Mouse::Click, "Outil_04");
    const std::string zone = v.focus().current();
    v.feed("demeure", with(b.first, "or", num(5))); check(zone != "Case" && v.focus().current() == zone, "une nouvelle du serveur laisse la main où elle est : " + zone);
    b.fresh(); const Strings plain = b.names(); v.show("rib_chest"); v.act(Act::Accept); v.act(Act::Back); v.mouse(Mouse::Click, "Geste_01");
    check(plain.front() != b.name("rib_chest") && b.names().front() == b.name("rib_chest"), "un favori passe devant, tout de suite : " + b.names().front());
    v.show("table_coral"); v.act(Act::Accept); b.quiet(); v.act(Act::PageUp); b.heard({"Page"}, "tourner la vue avec un meuble en main"); check(v.camera().quarter == 1, "la vue tourne"); v.act(Act::PageDown); v.act(Act::Back);
    b.fresh(with_row(b.first, "salles", 0, "disposition", parsed("[]"))); v.show("table_coral"); v.act(Act::Accept);
    const Placed held = v.held(); check(v.verdict().ok(), "la place est libre");
    v.feed("demeure", with_row(b.first, "salles", 0, "disposition", parsed(write_layout({{"rib_chest", held.x, held.z, 0}}))));
    check(v.holding() && !v.verdict().ok() && blocks() == 1, "quelqu'un vient de la prendre");
    v.act(Act::Back);

    b.fresh(); v.show("table_coral"); v.act(Act::Accept);
    v.feed("demeure", with_row(b.first, "salles", 0, "disposition", parsed("[[\"table_coral\",0,0,0]]"))); check(v.holding() && !b.notice().empty(), "un avis pendant qu'on tient la table");
    v.feed("viser", parsed("{\"x\":1,\"z\":1,\"meuble\":-1}")); check(b.notice().empty(), "il s'efface dès qu'elle bouge");
    v.act(Act::Back);

    // Deux personnes font le même geste : l'annuler ne demande qu'une fois.
    b.fresh();
    for (const char* id : {"sun_rug", "astral_chair"}) { v.show(id); v.act(Act::Alt3); }
    Layout theirs = b.start;
    theirs.erase(std::find_if(theirs.begin(), theirs.end(), [](const Placed& p) { return p.item == "sun_rug"; }));
    v.feed("demeure", with_row(b.first, "salles", 0, "disposition", parsed(write_layout(theirs))));
    check(v.changes() == 1, "il ne reste que mon fauteuil à valider");
    v.act(Act::PageUp); check(v.changes() == 0 && v.draft() == theirs, "annuler rend le fauteuil"); b.quiet();
    v.act(Act::PageUp); b.refused("Aucune action à annuler", "le tapis rangé par les deux ne s'annule pas");

    // Glisser efface l'avis du geste d'avant.
    v.show("astral_chair"); v.aim(3, 1, -1); v.drop(cell(), "Monde"); check(b.notice().empty(), "glisser efface l'avis : " + b.notice());
}

// ---------------------------------------------------------------- Données abîmées

void bad_data(const Case& c) {
    Bench b(c);
    Home& v = b.v;
    v.show("table_coral"); v.act(Act::Alt3);
    const Layout mine = v.draft();
    const long long gold = 1522;
    auto rules_no = [&](const Json& bad, const char* why) { check(!v.feed("regles", bad) && v.draft() == mine && v.show("rib_chest") && text(v, "Fiche_Mesure").find("0,9 × 0,5") != std::string::npos, std::string("règles refusées : ") + why); };
    auto home_no = [&](const Json& bad, const char* why) { check(!v.feed("demeure", bad) && v.draft() == mine && v.room()->plan.most == 12 && v.left("rib_chest") == 3 && gold == 1522, std::string("demeure refusée : ") + why); };
    rules_no(with_row(b.rules, "meubles", 0, "id", word("fauteuil_roi")), "meuble inconnu");
    for (double size : {0., -1., 1e13}) { rules_no(with_row(b.rules, "meubles", 0, "w", num(size)), "largeur"); rules_no(with_row(b.rules, "meubles", 0, "d", num(size)), "profondeur"); }
    rules_no(with_row(b.rules, "meubles", 0, "w", word("1")), "largeur en lettres");
    for (const char* list : {"murs", "sols"}) {
        rules_no(with(b.rules, list, parsed("[]")), "aucune finition");
        for (const char* key : {"id", "nom"}) rules_no(with_row(b.rules, list, 0, key, word("")), "finition sans nom");
        rules_no(with_row(b.rules, list, 1, "prix", Json()), "finition sans prix");
    }
    rules_no(with(b.rules, "meubles", parsed("[]")), "aucun meuble");
    rules_no(with(b.rules, "porte", parsed("{\"largeur\":1.2}")), "porte incomplète");
    rules_no(with(b.rules, "maximum", Json()), "sans maximum");
    for (const char* key : {"id", "nom"}) home_no(with(b.first, key, word("")), key);
    for (const char* key : {"or", "caisse"}) home_no(with(b.first, key, Json()), key);
    home_no(with(b.first, "reste", num(1e13)), "limite du jour démesurée");
    home_no(with(b.first, "salles", parsed("[]")), "aucune salle");
    Json many = b.first["salles"];
    while (many.items.size() <= size_t(Home::kRooms)) many.items.push_back(many.items[1]);
    home_no(with(b.first, "salles", many), "plus de salles que de cases");
    for (const char* key : {"id", "nom"}) home_no(with_row(b.first, "salles", 1, key, word("")), "salle sans nom");
    for (const char* key : {"largeur", "profondeur", "prix", "maximum"}) home_no(with_row(b.first, "salles", 1, key, Json()), key);
    for (const char* key : {"largeur", "profondeur"}) for (double size : {0., -2.}) home_no(with_row(b.first, "salles", 1, key, num(size)), key);
    for (const char* rows : {"[[\"fauteuil_roi\",0,0,0]]", "[[\"astral_chair\",0,0]]", "[\"astral_chair\"]", "[[\"astral_chair\",\"0\",0,0]]"}) home_no(with_row(b.first, "salles", 0, "disposition", parsed(rows)), rows);
    for (const char* built : {"[[\"la cheminée\",0,0,1]]", "[[\"\",0,0,1,1]]", "[[\"la cheminée\",0,0,0,1]]", "[[\"la cheminée\",0,0,1,-1]]", "[[\"la cheminée\",\"0\",0,1,1]]", "[[\"la cheminée\",1e4,0,1,1]]", "[\"la cheminée\"]"})
        home_no(with_row(b.first, "salles", 0, "fixes", parsed(built)), built);
    Json hearths = parsed("[[\"la cheminée\",0,0,1,1]]");
    while (hearths.items.size() <= size_t(Home::kFixed)) hearths.items.push_back(hearths.items[0]);
    home_no(with_row(b.first, "salles", 0, "fixes", hearths), "plus de volumes que permis");
    for (const char* bag : {"{\"fauteuil_roi\":1}", "{\"rib_chest\":-1}", "{\"rib_chest\":1e16}", "{\"rib_chest\":\"3\"}"}) home_no(with(b.first, "sac", parsed(bag)), bag);
    check(!v.feed("favoris", parsed("[\"fauteuil_roi\"]")) && !v.feed("favoris", parsed("{}")) && !v.feed("autre", parsed("{}")) && !v.feed("viser", parsed("{\"x\":1}")) && !v.feed("viser", parsed("{\"x\":1,\"z\":1}")) && !v.feed("saisir", parsed("{}")), "le reste aussi");
    check(v.feed("demeure", with(b.first, "sac", parsed("{\"rib_chest\":0,\"wind_bell\":2}"))) && v.left("rib_chest") == 0 && !v.show("rib_chest"), "zéro au sac ne se montre pas");
}

}  // namespace

void home_rules(const Case& c) {
    refusals(c);
    questions(c);
    rooms(c);
    catalog_rows(c);
    words(c);
    gestures(c);
    placing(c);
    corridors(c);
    aftermath(c);
    bad_data(c);
}

}  // namespace aelyra::ui::test
