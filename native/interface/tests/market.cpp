#include "../market.h"

#include <algorithm>
#include <cmath>
#include <tuple>

#include "kit.h"

namespace aelyra::ui::test {

namespace {

using Args = std::vector<std::string>;
using Tab = Market::Tab;

long long whole(const Json& j) { return static_cast<long long>(j.num()); }
bool has(const std::string& text, const std::string& part) { return text.find(part) != std::string::npos; }
long letters(const std::string& s) { return std::count_if(s.begin(), s.end(), [](char c) { return (static_cast<unsigned char>(c) & 0xC0) != 0x80; }); }

// Répond oui à la question ouverte et rend la seule demande qui doit partir.
Request agree(Market& m) {
    m.mouse(Mouse::Click, "Dialogue_Oui");
    const auto r = m.requests();
    check(r.size() == 1, "une seule demande après la question, " + std::to_string(r.size()) + " parties");
    return r.empty() ? Request{} : r[0];
}
void refused(Market& m, const std::string& reason, const std::string& when) {
    m.act(Act::Accept);
    check(!m.dialog().open && m.requests().empty(), when + " : rien ne part");
    check(has(text(m, "Avis"), reason) && has(text(m, "Raison"), reason), when + " : « " + text(m, "Raison") + " » au lieu de « " + reason + " »");
    check(letters(text(m, "Avis")) <= 76, when + " : l'avis tient sur une ligne à 130 % : " + text(m, "Avis"));
}
// Case où est le choix d'un groupe.
std::string spot(const Market& m, const std::string& zone) { const Zone& z = m.focus().zone(zone); return Focus::name(zone, z.at - z.top * z.cols); }
// La sélection se voit toujours, et à un seul endroit : là où Entrée agira. Une page cachée garde ses styles, mais ses groupes sont vides.
// L'anneau d'une case suit son fond : tests/pieces.cpp le garde.
void marked(Market& m, const std::string& when) {
    static const std::set<std::string> bright = {"Choisi", "Choisie", "Vive", "Vif", "EteintVif"};
    const std::string here = spot(m, m.focus().current()) + "_";
    std::string seen;
    int count = 0;
    for (auto& [key, c] : m.view().all()) {
        std::string id;
        int slot = 0;
        if (key.second != Prop::Style || !bright.count(c.text) || key.first.find("_Choix") != std::string::npos || !Focus::parse(key.first, id, slot) || id == "Onglet" || !m.focus().zone(id).holds(slot)) continue;
        ++count;
        seen += key.first + " ";
    }
    check(count == 1 && seen.compare(0, here.size(), here) == 0, when + " : la sélection est sur " + here + ", on voit : " + seen);
}
bool hinted(Market& m, const std::string& words) { for (int i = 0; i < kHints; ++i) if (on(m, "Aide_" + two(i)) && text(m, "Aide_" + two(i) + "_Texte") == spaced(words)) return true; return false; }
// Groupes où l'on arrive avec les seules flèches.
std::set<std::string> walk(Market& m, std::mt19937& dice) {
    std::set<std::string> seen;
    std::set<std::pair<std::string, int>> places;
    for (int i = 0; i < 6000; ++i) {
        m.act(Act(dice() % 4));
        const std::string zone = m.focus().current();
        seen.insert(zone);
        if (places.insert({zone, m.focus().zone(zone).at}).second) marked(m, "aux flèches");
    }
    return seen;
}
// La personne tape ; rend ce que l'hôte doit récrire à la place, ou « rien ».
std::string rewritten(Market& m, const std::string& field, const std::string& typed) {
    m.view().take();
    m.type(field, typed);
    for (const Change& x : m.view().take()) if (x.widget == field && x.prop == Prop::Text && x.text != typed) return x.text;
    return "rien";
}
// Ce que dit l'écran si les autres ventes partent avant celle-ci : la 31e de la semaine rend 80 et non 97.
struct Late { long long before; int open; bool warned; };                         // conclues avant le seuil, ouvertes, prévenu
constexpr Late kLate[] = {{2, 2, false}, {1, 1, false}, {1, 2, true}, {2, 3, true}, {0, 2, false}};
void go(Market& m, Tab tab) { for (int i = 0; i < Market::kTabs && m.tab() != tab; ++i) m.act(Act::NextTab); check(m.tab() == tab, "onglet atteint au clavier"); }
// Choisit une ligne d'une liste avec les flèches, depuis le début.
bool pick(Market& m, const std::string& zone, const std::string& id) {
    const auto& rows = m.listed(zone);
    const auto it = std::find(rows.begin(), rows.end(), id);
    if (it == rows.end()) return false;
    m.act(Act::Home);
    while (!m.focus().on(zone, int(it - rows.begin()))) {
        const int cols = m.focus().zone(zone).cols, at = m.focus().zone(zone).at, to = int(it - rows.begin());
        if (!m.act(to / cols > at / cols ? Act::Down : to % cols < at % cols ? Act::Left : Act::Right) || !m.focus().on(zone)) return false;
    }
    return m.chosen() == id;
}

struct Shop {
    const Case& c;
    std::map<std::string, Sale> sales;                        // relues ici, sans passer par l'écran
    std::map<std::string, long long> bag;
    std::string city;
    long long gold = 0, now = 0;
    int level = 1;

    explicit Shop(const Case& given) : c(given) {
        for (auto& row : c.data["ventes"].items) {
            Sale s;
            s.id = row["id"].str(); s.item = row["objet"].str(); s.city = row["ville"].str(); s.seller = row["vendeur"].str(); s.price = whole(row["prix"]); s.since = whole(row["depuis"]);
            s.count = s.animal() ? 1 : whole(row["nombre"]); s.mine = row["a_moi"].truthy(); s.keep = s.mine || row["reprise"].truthy();
            s.beast.places = s.animal() ? int(whole(row["animal"]["places"])) : 0; s.beast.name = row["animal"]["nom"].str(); s.beast.species = row["animal"]["espece"].str();
            s.dear = whole(row["retenu"]);
            sales[s.id] = s;
        }
        const Json& e = c.data["etat"];
        for (auto& [id, n] : e["sac"].fields) bag[id] = whole(n);
        city = e["ville"].str(); gold = whole(e["or"]); level = int(whole(e["niveau"])); now = whole(c.data["heure"]);
    }
    void open(Market& m) const {
        check(m.feed("regles", c.data["regles"]) && m.feed("ventes", c.data["ventes"]) && m.feed("etat", c.data["etat"]), "marché : données lisibles");
        m.clock(now);
    }
    long long way(const Sale& s) const { return s.city == city ? 0 : whole(c.data["regles"]["coursier"][s.animal() ? "animal" : "objet"]); }
    double value(const Sale& s) const { return s.animal() ? 0 : double(c.catalog.item(s.item).price); }
};

void buying(const Shop& shop, std::mt19937& dice) {
    const Case& c = shop.c;
    Market m(c.catalog);
    shop.open(m);
    m.place(shop.city, {}); m.hero(shop.level, 1000000); m.stable({}, 50); m.refresh();
    std::set<std::string> others;
    for (auto& [id, s] : shop.sales) if (!s.mine) others.insert(id);
    const auto& rows = m.listed("Vente");
    check(others.size() > 60 && std::set<std::string>(rows.begin(), rows.end()) == others, "acheter : toutes les ventes des autres, et jamais les siennes");
    check(m.focus().on("Vente", 0), "la première vente est choisie à l'ouverture");
    marked(m, "à l'ouverture");
    const auto seen = walk(m, dice);
    for (const char* z : {"Vente", "Rayon", "Rarete", "Colonne", "Action", "Passage"}) check(seen.count(z) == 1, std::string("acheter : au clavier, ") + z);

    // Chaque vente s'atteint et se demande au prix et au coursier affichés.
    std::set<std::string> reached;
    shop.open(m); m.place(shop.city, {}); m.hero(shop.level, 1000000); m.stable({}, 50); m.open(Tab::Buy); m.act(Act::Home);
    int far = 0, beasts = 0;
    for (size_t i = 0; i < others.size(); ++i) {
        const std::string id = m.chosen();
        reached.insert(id);
        const Sale& s = shop.sales.at(id);
        const long long way = shop.way(s);
        far += way > 0; beasts += s.animal();
        const std::string row = Focus::name("Vente", m.focus().zone("Vente").at - m.focus().zone("Vente").top);
        check(text(m, row + "_Prix") == number(s.price) && text(m, row + "_Unite") == each(s.price, s.count) && has(text(m, row + "_Vendeur"), s.seller), "ligne de la vente " + id);
        check(way ? has(text(m, row + "_Coursier"), number(way)) : text(m, row + "_Coursier").empty(), "coursier à part sur la ligne " + id);
        check(text(m, "Total_Valeur") == coins(s.price + way), "total de la vente " + id);
        verify(m, c.sheet, "vente " + id);
        m.act(Act::Accept);
        check(m.dialog().open && !m.dialog().danger && has(m.dialog().title, coins(s.price + way)), "question de la vente " + id + " : " + m.dialog().title);
        check(!way || (has(text(m, "Dialogue_Note"), coins(s.price)) && has(text(m, "Dialogue_Note"), coins(way))), "prix et coursier dans la question " + id);
        verify(m, c.sheet, "question " + id);
        const Request r = agree(m);
        check(r.verb == "market.buy" && r.args == Args({id, std::to_string(s.price), std::to_string(way)}), "demande de la vente " + id);
        m.act(Act::Down);
    }
    check(reached == others, "acheter : chaque vente atteinte aux flèches");
    check(far > 5 && beasts > 0, "des ventes lointaines et des animaux dans les essais");

    // Tri : l'ordre affiché suit la colonne, dans les deux sens.
    auto key = [&](int column, const std::string& id) -> double {
        const Sale& s = shop.sales.at(id);
        if (column == 1) return double(s.price) / double(s.count);
        if (column == 2) return double(s.price);
        if (column == 3) return shop.value(s) > 0 ? std::round(100 * double(s.price) / (shop.value(s) * double(s.count)) - 100) : 1e18;
        return -double(s.since);
    };
    for (int column = 0; column < Market::kColumns; ++column) for (int turn = 0; turn < 2; ++turn) {
        m.mouse(Mouse::Click, Focus::name("Colonne", column));
        const bool down = has(text(m, Focus::name("Colonne", column) + "_Nom"), "↓");
        check(down || has(text(m, Focus::name("Colonne", column) + "_Nom"), "↑"), "la colonne triée porte une flèche");
        const auto list = m.listed("Vente");
        check(list.size() == others.size(), "trier ne perd aucune vente");
        for (size_t i = 1; i < list.size(); ++i) {
            if (!column) {
                const Sale &x = shop.sales.at(list[i - 1]), &y = shop.sales.at(list[i]);
                auto name = [&](const Sale& s) { return fold(s.animal() ? s.beast.name.empty() ? s.beast.species : s.beast.name : c.catalog.item(s.item).name); };
                check(down ? name(x) >= name(y) : name(x) <= name(y), "tri par nom");
                continue;
            }
            const double x = key(column, list[i - 1]), y = key(column, list[i]);
            if (column == 3 && (x > 1e17 || y > 1e17)) { check(y > 1e17, "sans valeur connue, à la fin"); continue; }
            check(down ? x >= y - 1e-9 : x <= y + 1e-9, "tri par colonne " + std::to_string(column));
        }
        verify(m, c.sheet, "tri " + std::to_string(column));
    }
    std::set<std::string> sorted;
    for (int i = 0; i < Market::kColumns; ++i) { m.act(Act::Alt1); for (int k = 0; k < Market::kColumns; ++k) if (has(text(m, Focus::name("Colonne", k) + "_Nom"), " ↑")) sorted.insert(std::to_string(k)); }
    check(sorted.size() == size_t(Market::kColumns), "une touche passe par tous les tris");

    // Filtres : le nombre annoncé est celui que l'on trouve en cochant.
    auto count = [&](const std::string& w) { const std::string t = text(m, w + "_Compte"); return t.empty() ? 0 : std::atoi(t.c_str()); };
    int shared = 0;
    for (int i = 0; i < Market::kAisles; ++i) {
        const std::string w = Focus::name("Rayon", i);
        const int said = count(w);
        m.mouse(Mouse::Click, w);
        check(int(m.listed("Vente").size()) == said, "rayon " + text(m, w + "_Nom") + " : " + std::to_string(said) + " annoncées");
        check(m.listed("Vente").empty() == on(m, "Ventes_Vide"), "un rayon vide le dit");
        if (i) shared += said;
        verify(m, c.sheet, "rayon " + std::to_string(i));
    }
    check(shared == int(others.size()), "chaque vente est dans un seul rayon : " + std::to_string(shared));
    m.mouse(Mouse::Click, "Rayon_00");
    for (int i = 0; i < Market::kRarities; ++i) {
        const std::string w = Focus::name("Rarete", i);
        const int said = count(w);
        m.mouse(Mouse::Click, w);
        check(int(m.listed("Vente").size()) == said && style(m, w + "_Case") == "Cochee", "rareté " + text(m, w + "_Nom"));
        m.mouse(Mouse::Click, w);
    }
    const int two = count("Rarete_00") + count("Rarete_02");
    m.mouse(Mouse::Click, "Rarete_00"); m.mouse(Mouse::Click, "Rarete_02");
    check(int(m.listed("Vente").size()) == two && two > 0, "deux raretés s'ajoutent");
    m.type("Recherche", "zzz");
    check(m.listed("Vente").empty() && on(m, "Ventes_Vide") && !on(m, "Action_00") && m.chosen().empty(), "rien trouvé : liste vide expliquée, aucun bouton");
    verify(m, c.sheet, "aucune vente");
    m.act(Act::Accept); check(m.requests().empty() && !m.dialog().open, "rien à demander sur une liste vide");
    m.act(Act::Alt3);
    check(m.listed("Vente").size() == others.size() && text(m, "Recherche").empty(), "une touche efface tous les filtres");
    const Sale& known = shop.sales.at(*others.begin());
    m.type("Recherche", known.seller);
    check(!m.listed("Vente").empty() && m.listed("Vente").size() < others.size(), "la recherche trouve un vendeur");
    m.act(Act::Back); check(!m.closing() && m.listed("Vente").size() == others.size(), "Échap efface d'abord la recherche");
    m.act(Act::Back); check(m.closing(), "puis ferme"); m.opened();

    // Un filtre retenu et une ligne choisie de loin ne se confondent pas avec la sélection ; au doigt, il n'y a pas de sélection.
    m.mouse(Mouse::Click, "Rayon_01"); m.act(Act::Down);
    check(style(m, "Rayon_01_Fond") == "ChoisiLoin" && style(m, "Rayon_01_Nom") == "Actif" && style(m, "Rayon_02_Fond") == "Choisi" && style(m, "Vente_00_Fond") == "ChoisiLoin", "rayon retenu, sélection sur le suivant");
    m.act(Act::Up); check(style(m, "Rayon_01_Fond") == "Choisi" && style(m, "Rayon_01_Nom") == "Actif", "sélection sur le rayon retenu");
    m.mouse(Mouse::Enter, "Rayon_03_Nom"); check(style(m, "Rayon_03_Fond") == "Survol", "la souris qui passe reste légère"); m.mouse(Mouse::Leave, "Rayon_03_Nom");
    m.device(Device::Touch); check(style(m, "Rayon_01_Fond") == "Choisi" && style(m, "Vente_00_Fond") == "Choisi", "au doigt, ce qui est choisi reste plein"); m.device(Device::Keyboard);
    m.mouse(Mouse::Click, "Rayon_00"); m.act(Act::Right);
    m.act(Act::Home); m.act(Act::Up); check(m.focus().on("Colonne") && style(m, spot(m, "Colonne") + "_Fond") == "Choisi", "un titre de colonne porte aussi la sélection"); m.act(Act::Down);

    // Raisons écrites avant de demander.
    auto beast = std::find_if(shop.sales.begin(), shop.sales.end(), [](const auto& s) { return s.second.animal() && !s.second.mine; });
    m.act(Act::Home);
    check(pick(m, "Vente", beast->first), "un animal se choisit");
    check(has(text(m, "Fiche_Genre"), "niveau") && on(m, "Fiche_Ligne_02"), "le certificat se lit avant l'achat");
    m.stable({}, beast->second.beast.places - 1); m.refresh();
    refused(m, "Ton écurie est pleine", "écurie pleine");
    m.stable({}, 9);
    m.hero(shop.level, beast->second.price + shop.way(beast->second) - 1); m.refresh();
    refused(m, "Il te manque 1\u00A0or", "bourse trop légère d'une pièce");
    m.hero(shop.level, beast->second.price + shop.way(beast->second)); m.refresh();
    m.act(Act::Accept); check(m.dialog().open && has(text(m, "Dialogue_Note"), "restera 0\u00A0or"), "tout juste assez");

    // La vente change ou finit pendant que l'on réfléchit.
    Sale dearer = m.dialog().open ? beast->second : Sale{};
    dearer.price += 7; dearer.beast.name = "Autre"; dearer.beast.species = "Autre";
    m.put(dearer); m.refresh();
    check(agree(m).args[1] == std::to_string(beast->second.price), "le prix envoyé reste celui que l'on a lu");
    m.answer("market.buy", false, "Le prix a changé");
    check(text(m, "Avis") == "Le prix a changé" && on(m, "Avis") && !on(m, "Lieu_Texte") && !on(m, "Pied"), "la raison du serveur s'affiche seule en bas");
    m.act(Act::Down); m.act(Act::Up); check(!on(m, "Avis") && on(m, "Lieu_Texte") && on(m, "Pied"), "la phrase de la ville et le compte reviennent au geste suivant");
    m.hero(shop.level, 1000000); m.refresh();
    m.act(Act::Accept); check(m.dialog().open, "question rouverte");
    m.gone(beast->first); m.refresh();
    check(!m.dialog().open && text(m, "Avis") == "Cette vente est terminée" && !m.chosen().empty() && m.chosen() != beast->first, "vente partie pendant la question");
    verify(m, c.sheet, "vente partie");
    m.act(Act::Accept); check(agree(m).verb == "market.buy", "la suivante se demande"); m.answer("market.buy", true, "");
    check(on(m, "Avis") && !text(m, "Avis").empty(), "un achat accepté se dit");

    // Deux titans se croisent : le coursier est gratuit, puis redevient payant à l'heure dite, sans autre rafraîchissement.
    std::string there;
    for (auto& [id, s] : shop.sales) if (!s.mine && !s.animal() && s.city != shop.city) { there = id; break; }
    m.place(shop.city, {{shop.sales.at(there).city, shop.now + 3600}}); m.refresh();
    check(m.courier(shop.sales.at(there)) == 0 && has(text(m, "Lieu_Texte"), "pas de coursier"), "croisement : aucun coursier");
    m.clock(shop.now + 60); check(has(text(m, "Lieu_Texte"), "59\u00A0min"), "le temps qui reste s'écoule : " + text(m, "Lieu_Texte"));
    m.clock(shop.now + 61); check(has(text(m, "Lieu_Texte"), "58\u00A0min"), "la minute change à son heure, pas à celle de l'horloge : " + text(m, "Lieu_Texte"));
    m.clock(shop.now + 3600); check(m.courier(shop.sales.at(there)) == shop.way(shop.sales.at(there)) && !has(text(m, "Lieu_Texte"), "pas de coursier"), "croisement fini : le coursier se paie");
    verify(m, c.sheet, "croisement fini");
}

void counter(const Shop& shop, std::mt19937& dice) {
    const Case& c = shop.c;
    Market m(c.catalog);
    shop.open(m);
    go(m, Tab::Counter);
    const auto seen = walk(m, dice);
    for (const char* z : {"Etal", "Rachat", "Action", "Passage"}) check(seen.count(z) == 1, std::string("comptoir : au clavier, ") + z);
    m.open(Tab::Counter); m.act(Act::Home);
    const auto& shelf = c.data["etat"]["etal"].items;
    check(m.listed("Etal").size() == shelf.size() && !shelf.empty(), "tout l'étal est montré");
    m.hero(shop.level, 1000000000000LL); m.refresh();
    size_t special = 0;
    bool first = true;
    for (size_t i = 0; i < shelf.size(); ++i) {
        const std::string id = m.listed("Etal")[i];
        check(m.focus().on("Etal", int(i)) && m.chosen() == id, "étal : ligne suivante");
        const auto row = std::find_if(shelf.begin(), shelf.end(), [&](const Json& j) { return j["objet"].str() == id; });
        const long long price = whole((*row)["prix"]);
        if ((*row)["specialite"].truthy()) { check(first, "les spécialités de la ville d'abord"); ++special; } else first = false;
        check(text(m, "Total_Valeur") == coins(price), "prix de l'étal, " + id);
        m.act(Act::Accept);
        check(m.dialog().counts() && m.dialog().high == whole(c.data["regles"]["achat_max"]), "au plus ce que le port vend d'un coup");
        m.type("Dialogue_Nombre", "7");
        check(text(m, "Dialogue_Note") == spaced("Total : " + coins(price * 7)), "total du port, " + id);
        verify(m, c.sheet, "port " + id);
        if (first && special == 1) {                                  // ce que lit la personne et ce que garde l'écran restent d'accord
            auto rewritten = [&] { for (const Change& x : m.view().take()) if (x.widget == "Dialogue_Nombre" && x.prop == Prop::Text) return x.text; return std::string("rien"); };
            m.type("Dialogue_Nombre", "999999999"); const std::string most = number(m.dialog().high);
            check(m.dialog().value == m.dialog().high && rewritten() == most, "nombre trop grand ramené au plus");
            m.type("Dialogue_Nombre", "999999999"); check(rewritten() == most, "le même nombre trop grand est ramené encore");
            m.type("Dialogue_Nombre", most); check(rewritten() == "rien", "un nombre juste n'est pas récrit");
            m.type("Dialogue_Nombre", ""); check(text(m, "Dialogue_Nombre").empty() && m.dialog().value == m.dialog().low, "un champ vidé reste vide");
            m.act(Act::Accept); check(m.dialog().open && m.requests().empty() && text(m, "Dialogue_Nombre") == "1", "Entrée sur un champ vide montre la quantité, sans valider");
            m.type("Dialogue_Nombre", ""); m.mouse(Mouse::Click, "Dialogue_Oui"); check(m.dialog().open && m.requests().empty(), "un clic non plus");
            m.type("Dialogue_Nombre", "7");
        }
        const Request r = agree(m);
        check(r.verb == "market.shop" && r.args == Args({id, "7"}), "demande au port, " + id);
        m.act(Act::Down);
    }
    check(special == 3, "trois spécialités par ville");
    m.hero(shop.level, 0); m.refresh();
    refused(m, "Il te manque", "acheter au port sans or");

    // Rachat : jamais plus que la bourse du jour ni que le sac, jamais moins d'une pièce.
    const double part = c.data["regles"]["rachat_part"].num();
    auto pays = [&](const std::string& id, long long n) { return static_cast<long long>(double(c.catalog.item(id).price) * double(n) * part); };
    for (const long long left : {17LL, 3LL, 1LL, 100000LL}) {
        m.counter({}, {left, 100000, 500000, true}); m.refresh();
        check(on(m, "Etal_Vide") && m.focus().on("Rachat"), "étal vide : on passe à son sac");
        int sold = 0, stuck = 0;
        for (auto& id : m.listed("Rachat")) {
            const long long have = shop.bag.at(id);
            check(pick(m, "Rachat", id), "rachat : " + id + " au clavier");
            m.act(Act::Accept);
            long long most = 0;
            for (long long n = 1; n <= have; ++n) if (pays(id, n) >= 1 && pays(id, n) <= left) most = n;
            if (!m.dialog().open) { ++stuck; check(!most && !text(m, "Avis").empty() && on(m, "Raison"), "rachat refusé à tort : " + id); m.act(Act::Up); continue; }
            ++sold;
            check(m.dialog().low >= 1 && pays(id, m.dialog().low) >= 1 && m.dialog().high == most, "rachat de " + id + " : au plus " + std::to_string(most) + ", proposé " + std::to_string(m.dialog().high));
            check(m.dialog().danger == (c.catalog.item(id).rarity != "common"), "vendre au port un objet rare se confirme deux fois");
            m.act(Act::End);
            check(text(m, "Dialogue_Note") == "Tu reçois " + coins(pays(id, std::max(m.dialog().low, m.dialog().value))), "or reçu pour " + id);
            verify(m, c.sheet, "rachat " + id);
            const Request r = agree(m);
            check(r.verb == "market.buyback" && r.args == Args({id, std::to_string(most)}), "demande de rachat " + id);
        }
        check(sold > 0 && (left > 100 || stuck > 0), "rachats acceptés et refusés avec " + std::to_string(left) + " or");
    }
    Json nothing = c.data["regles"];
    for (auto& f : nothing.fields) if (f.first == "rachat_part") f.second.number = 0;
    check(m.feed("regles", nothing), "un port qui ne rachète rien reste lisible");
    refused(m, "Il en faut davantage", "part nulle, sans tourner en rond");
    m.feed("regles", c.data["regles"]);
    m.counter({}, {0, 17, 0, false}); m.refresh();
    refused(m, m.chosen().empty() ? "" : text(m, "Raison"), "bourse du port vide");
    check(has(text(m, "Raison"), "n’a plus d’or") || has(text(m, "Raison"), "davantage"), "bourse du port vide : " + text(m, "Raison"));
    check(has(text(m, "Bourse_Texte"), "te connaît mal"), "un inconnu apprend comment ouvrir la bourse");
    m.bag({}); m.refresh();
    check(on(m, "Rachat_Vide") && on(m, "Etal_Vide") && m.chosen().empty() && !on(m, "Action_00"), "comptoir et sac vides");
    shop.open(m); m.open(Tab::Counter); pick(m, "Etal", m.listed("Etal")[0]); m.act(Act::Right);
    check(m.focus().on("Rachat") && style(m, spot(m, "Rachat") + "_Fond") == "Choisie", "objet du sac choisi");
    while (m.focus().on("Rachat")) if (!m.act(Act::Right)) break;
    const std::string left = spot(m, "Rachat") + "_Fond";
    check(m.focus().on("Action") && style(m, left) == "ChoisieLoin", "l'objet reste choisi de loin : " + style(m, left));
    m.device(Device::Touch); check(style(m, left) == "Choisie", "au doigt, l'objet choisi reste plein"); m.device(Device::Keyboard);
    const auto shown = [&](const std::string& when) { check(m.focus().on("Etal") && m.chosen() == m.listed("Etal")[size_t(m.focus().zone("Etal").at)], when + ", la fiche montre ce qui est choisi"); };
    m.mouse(Mouse::Click, "Onglet_01"); shown("onglet déjà ouvert");
    m.act(Act::Right); m.act(Act::NextTab); m.act(Act::PrevTab); shown("de retour au comptoir");
    m.counter({}, {0, 17, 0, false}); m.bag({}); m.refresh();
    verify(m, c.sheet, "comptoir vide");

    // À la souris et au doigt : emporter d'un côté à l'autre.
    shop.open(m); m.open(Tab::Counter);
    check(!m.grab("Etal_00").empty() && m.grab("Etal_60").empty(), "on n'emporte que ce qui existe");
    check(m.drop("Etal_00", "Rachat_03") && m.dialog().open && m.dialog().tag == "port", "de l'étal vers le sac : acheter");
    m.act(Act::Back);
    check(!m.drop("Etal_00", "Etal_02") && !m.drop("Etal_00", "") && !m.dialog().open, "posé au même endroit : rien");
    m.counter({}, {100000, 100000, 100000, true}); m.refresh();
    check(m.drop("Rachat_00", "Etal") && m.dialog().open && m.dialog().tag == "rachat", "du sac vers l'étal : vendre");
    m.act(Act::Back); check(m.requests().empty(), "annuler ne demande rien");
}

void selling(const Shop& shop, std::mt19937& dice) {
    const Case& c = shop.c;
    Market m(c.catalog);
    shop.open(m);
    go(m, Tab::Sell);
    const auto seen = walk(m, dice);
    for (const char* z : {"Mien", "Genre", "Quantite", "Montant", "Conseil", "Action"}) check(seen.count(z) == 1, std::string("vendre : au clavier, ") + z);
    shop.open(m); m.open(Tab::Sell);
    const std::vector<std::string> goods = m.listed("Mien");
    check(!goods.empty(), "de quoi vendre dans le sac");
    for (auto& id : goods) check(c.catalog.item(id).tradable, "ne montre que ce qui se vend : " + id);

    // Pour chaque objet : tout le lot, au prix le plus bas ou à la valeur connue, et la somme reçue calculée avant.
    int from_sales = 0, from_value = 0, none = 0;
    for (auto& id : goods) {
        check(pick(m, "Mien", id), "vendre : " + id + " au clavier");
        const long long have = shop.bag.at(id);
        double best = 0;
        for (auto& [key, s] : shop.sales) if (!s.mine && s.item == id && (!best || double(s.price) / double(s.count) < best)) best = double(s.price) / double(s.count);
        const long long value = c.catalog.item(id).price;
        check(m.quantity() == have, "tout le lot proposé : " + id);
        if (best > 0) { ++from_sales; check(std::llabs(m.price() - std::llround(best * double(have))) <= 1, "prix le plus bas du moment : " + id); }
        else if (value) { ++from_value; check(m.price() == value * have, "à défaut, la valeur connue : " + id); }
        else { ++none; check(m.price() == 0, "sans repère, aucun prix soufflé : " + id); }
        verify(m, c.sheet, "vendre " + id);
        m.type("Vente_Prix", "1 234");
        check(m.price() == 1234 && text(m, "Total_Valeur") == coins(1234 - m.fee(1234)), "le prix s'écrit avec ses espaces");
        m.act(Act::Accept); check(m.focus().on("Montant"), "Entrée passe au prix");
        while (!m.focus().on("Action")) if (!m.act(Act::Down)) break;
        m.act(Act::Accept);
        check(m.dialog().open && has(m.dialog().title, coins(1234)) && has(text(m, "Dialogue_Note"), coins(1234 - m.fee(1234))) && has(m.dialog().text, coins(whole(c.data["regles"]["depot"]))), "prix, dépôt et somme reçue dans la question");
        verify(m, c.sheet, "question de vente " + id);
        const Request r = agree(m);
        check(r.verb == "market.sell_item" && r.args == Args({id, std::to_string(have), "1234"}), "demande de vente " + id);
        m.act(Act::Back); check(m.focus().on("Mien"), "Échap ramène au sac");
    }
    check(from_sales > 0 && from_value > 0, "des suggestions tirées des ventes et de la valeur connue");

    // Quantité et prix au clavier, à la souris et à l'écrit.
    std::string pile;
    for (auto& id : goods) if (shop.bag.at(id) >= 12 && c.catalog.item(id).price) { pile = id; break; }
    if (pile.empty()) { auto more = shop.bag; pile = goods[0]; more[pile] = 40; m.bag(more); m.refresh(); }
    check(pick(m, "Mien", pile), "une pile à partager");
    const long long lot = m.quantity();
    m.type("Vente_Prix", std::to_string(lot * 10));
    m.type("Vente_Nombre", "4"); check(m.quantity() == 4 && m.price() == 40, "partager le lot garde le prix à l'unité");
    m.mouse(Mouse::Click, "Quantite_Plus"); check(m.quantity() == 5 && m.price() == 50, "un de plus");
    m.act(Act::Left); m.act(Act::Left); check(m.quantity() == 3, "flèche gauche : un de moins");
    m.act(Act::Home); m.act(Act::Left); check(m.quantity() == 1, "jamais moins d'un aux flèches");
    m.mouse(Mouse::Click, "Tout"); check(m.quantity() == lot, "tout le lot");
    m.type("Vente_Nombre", "99999999999999999999"); check(m.quantity() == lot, "jamais plus que le sac");
    m.mouse(Mouse::Click, "Montant_Moins"); check(m.price() == lot * 10 - 1, "une pièce de moins");
    m.type("Vente_Prix", "99999999999999999999"); check(m.price() == whole(c.data["regles"]["montant_max"]), "prix plafonné comme sur le serveur");
    verify(m, c.sheet, "prix plafonné");
    // Le champ garde ce que l'on tape ; il n'est récrit qu'au-delà du maximum, et mis en forme au geste suivant.
    for (int turn = 0; turn < 2; ++turn) check(rewritten(m, "Vente_Nombre", std::to_string(lot + 1)) == number(lot), "trop pour le sac : ramené au sac, chaque fois");
    for (const char* field : {"Vente_Prix", "Vente_Nombre"}) for (const char* typed : {"1", "", "0", "02", "2"}) check(rewritten(m, field, typed) == "rien", std::string(field) + " : « " + typed + " » n'est pas récrit");
    for (const char* typed : {"1", "12", "123", "1234", "12345"}) check(rewritten(m, "Vente_Prix", typed) == "rien", std::string("prix tapé, sans espace ajoutée : ") + typed);
    check(m.price() == 12345, "le prix suit la frappe");
    const std::string most_gold = rewritten(m, "Vente_Prix", "99999999999");
    check(most_gold == number(m.price()), "prix trop haut ramené au plus");
    m.type("Vente_Prix", "012345"); m.act(Act::Up); check(text(m, "Vente_Prix") == number(12345), "remis en forme au geste suivant");
    m.type("Vente_Prix", "0888"); m.act(Act::Alt3); verify(m, c.sheet, "touche sans effet pendant la frappe"); check(text(m, "Vente_Prix") == "0888", "une touche sans effet ne touche pas à la frappe");
    m.type("Vente_Prix", "0777"); m.away(); m.opened(); check(text(m, "Vente_Prix") == "777", "rien ne reste en suspens à la réouverture");
    m.act(Act::Accept);
    while (!m.focus().on("Montant")) if (!m.act(Act::Down)) break;
    m.act(Act::Accept); check(m.editing() == "Vente_Prix", "Entrée ouvre la saisie du prix");
    m.type("Vente_Prix", "abc"); check(m.price() == 0, "un prix illisible vaut zéro");
    while (!m.focus().on("Action")) if (!m.act(Act::Down)) break;
    refused(m, "Fixe d’abord ton prix", "sans prix");
    m.type("Vente_Prix", "50"); m.type("Vente_Nombre", "0");
    refused(m, "Choisis une quantité", "sans quantité");
    m.mouse(Mouse::Click, "Tout"); m.mouse(Mouse::Click, "Conseil_02");
    check(m.price() == c.catalog.item(pile).price * lot || !c.catalog.item(pile).price, "la valeur connue s'applique d'un geste");

    // Conseils : le moins cher, le milieu à partir de trois ventes comparables.
    std::vector<Sale> trio;
    for (int i = 0; i < 3; ++i) { Sale s; s.id = "t" + std::to_string(i); s.seller = "Autre"; s.city = shop.city; s.item = pile; s.count = 2; s.price = 20 + 30 * i; trio.push_back(s); }
    m.board({trio[0], trio[1]}); m.refresh();
    m.type("Vente_Nombre", "4"); m.mouse(Mouse::Click, "Conseil_00"); check(m.price() == 40, "le moins cher, rapporté au lot");
    m.mouse(Mouse::Click, "Conseil_01"); check(m.price() == 40 && !text(m, "Avis").empty(), "deux ventes ne font pas un milieu");
    m.board(trio); m.refresh(); m.mouse(Mouse::Click, "Conseil_01"); check(m.price() == 100, "le prix du milieu : " + number(m.price()));
    check(on(m, "Pair_02") && !on(m, "Pair_03") && text(m, "Pair_00_Unite") == "10\u00A0or", "les ventes comparables sont montrées");

    // Part du port, arrondie contre le vendeur, et fatigue annoncée après trente ventes.
    const long long rest = whole(c.data["regles"]["part_bps"]), tired = whole(c.data["regles"]["fatigue"]["part_bps"]), after = whole(c.data["regles"]["fatigue"]["ventes"]);
    for (const long long week : {0LL, after - 1, after, after + 5}) {
        m.concluded(week); m.refresh();
        const long long bps = week < after ? rest : tired;
        for (const long long price : {1LL, 33LL, 34LL, 100LL, 999LL, 1000000000LL}) check(m.fee(price) == (price * bps + 9999) / 10000, "part du port sur " + std::to_string(price));
        check(has(text(m, "CompteLigne_02_Nom"), percent(bps)) && has(text(m, "Fatigue_Texte"), percent(tired)) && has(text(m, "Fatigue_Compte"), number(week)), "fatigue annoncée à " + std::to_string(week) + " ventes");
        verify(m, c.sheet, "fatigue");
    }
    for (const Late& t : kLate) {                                                 // celle que l'on pose compte parmi les ouvertes
        std::vector<Sale> open;
        for (int i = 1; i < t.open; ++i) { Sale s = trio[0]; s.id = "o" + std::to_string(i); s.mine = s.keep = true; open.push_back(s); }
        m.board(open); m.concluded(after - t.before); m.type("Vente_Prix", "100"); m.refresh();
        m.mouse(Mouse::Click, "Action_00");
        check(m.dialog().open && has(text(m, "Dialogue_Note"), "partent avant") == t.warned && has(text(m, "Dialogue_Note"), coins(80)) == (t.warned || !t.before) && has(text(m, "Dialogue_Note"), coins(97)) == (t.before > 0), "poser : " + std::to_string(after - t.before) + " conclues et " + std::to_string(t.open) + " ouvertes, " + text(m, "Dialogue_Note"));
        verify(m, c.sheet, "seuil du port");
        m.act(Act::Back);
    }
    m.board(trio); m.concluded(0);
    m.hero(shop.level, 0); m.refresh();
    m.mouse(Mouse::Click, "Action_00"); check(!m.dialog().open && has(text(m, "Raison"), "Il te manque 1\u00A0or"), "pas de quoi payer le dépôt");
    m.hero(shop.level, shop.gold);
    std::vector<Sale> many;
    const long long most = whole(c.data["regles"]["ventes_max"]);
    for (int i = 0; i < most; ++i) { Sale s = trio[0]; s.id = "m" + std::to_string(i); s.mine = s.keep = true; many.push_back(s); }
    m.board(many); m.refresh(); m.mouse(Mouse::Click, "Action_00");
    check(!m.dialog().open && has(text(m, "Raison"), number(most) + " ventes en cours"), "trop de ventes en cours : " + text(m, "Raison"));
    many.pop_back(); m.board(many); m.refresh(); m.mouse(Mouse::Click, "Action_00"); check(m.dialog().open, "une place libérée suffit"); m.act(Act::Back);

    // Mes animaux : certificat, prix, et ce qui empêche de vendre.
    std::vector<Pedigree> herd(5);
    const char* const names[] = {"Libre", "Grosse", "Sellée", "Fidèle", "Loin"};
    for (size_t i = 0; i < herd.size(); ++i) { herd[i].id = "b" + std::to_string(i); herd[i].family = "x"; herd[i].species = "Bête"; herd[i].name = names[i]; herd[i].robe = "Sable"; herd[i].genes = {{"Allure", 3, 7}}; }
    herd[1].expecting = herd[2].dressed = herd[3].bound = herd[4].away = herd[4].expecting = true;
    m.stable(herd, 0); m.board({}); m.act(Act::Alt1); m.refresh();
    marked(m, "mes animaux");
    m.act(Act::Accept); marked(m, "prix d'un animal"); m.act(Act::Down); marked(m, "conseil éteint");
    const std::string dull = spot(m, "Conseil");
    check(m.focus().on("Conseil") && style(m, dull + "_Fond") == "Eteint" && style(m, dull + "_Cadre") == "Choisi", "la sélection se voit sur un conseil éteint");
    m.act(Act::Back);
    check(m.listed("Bete").size() == herd.size() && on(m, "Offre_Certificat") && !on(m, "Offre_Quantite") && m.focus().zone("Quantite").count == 0, "un animal se vend seul, sans quantité");
    for (size_t i = 0; i < herd.size(); ++i) {
        const char* const state[] = {"niveau", "attend un petit", "équipé", "lié à toi", "au relais"};
        check(has(text(m, Focus::name("Bete", int(i)) + "_Sous"), state[m.listed("Bete")[i].back() - '0']), "ce qui empêche de vendre se lit dans la liste");
        check(pick(m, "Bete", herd[i].id) && m.price() == 0, "sans vente comparable, aucun prix soufflé");
        m.type("Vente_Prix", "500");
        m.act(Act::Accept); while (!m.focus().on("Action")) if (!m.act(Act::Down)) break;
        if (i) refused(m, i == 1 ? "naissance" : i == 2 ? "équipement" : i == 3 ? "suivi dans l’histoire" : "Il t’attend au relais", names[i]);
        else { m.act(Act::Accept); const Request r = agree(m); check(r.verb == "market.sell_animal" && r.args == Args({"b0", "500"}), "demande de vente d'un animal"); }
        if (i == 4) check(text(m, "Raison") == spaced("Il t’attend au relais : fais-lui d’abord une place à l’écurie ou dans un enclos."), "la raison du serveur, en entier");
        verify(m, c.sheet, std::string("animal ") + names[i]);
        m.act(Act::Back);
    }
    m.stable({}, 0); m.refresh();
    check(on(m, "Mien_Vide") && on(m, "Offre_Vide") && !on(m, "Action_00"), "aucun animal : dit pourquoi");
    m.act(Act::Alt1); m.bag({}); m.refresh();
    check(on(m, "Mien_Vide") && m.focus().zone("Montant").count == 0, "sac vide : dit pourquoi");
    verify(m, c.sheet, "rien à vendre");
}

// Un prix très au-dessus de l'habitude suit les règles d'un envoi : l'écran le dit avant, avec les mots du serveur.
void dear_sales(const Shop& shop) {
    const Case& c = shop.c;
    const Json &seen = c.data["temoins"], &send = c.data["regles"]["envoi"];
    const long long opens = whole(send["niveau"]), per = whole(send["par_niveau"]), top = whole(send["niveau_max"]), cap = whole(c.data["regles"]["montant_max"]);
    Market m(c.catalog);
    shop.open(m);
    m.board({}); m.hero(shop.level, 1000000); m.open(Tab::Sell);

    // Le prix habituel est celui du serveur ; le conseil le donne, et une pièce de plus prévient.
    int things = 0;
    auto edge = [&](long long most, const std::string& what) {
        ++things;
        m.mouse(Mouse::Click, "Conseil_03");
        check(m.price() == std::min(most, cap) && text(m, "Conseil_03_Prix") == coins(m.price()), "sans délai, " + what + " : " + number(m.price()) + " au lieu de " + number(most));
        check(style(m, "Raison") == "Calme" && has(text(m, "Raison"), "Versé dans ta bourse"), "prix habituel : rien à signaler, " + what);
        if (most >= cap) return;
        m.type("Vente_Prix", std::to_string(most + 1));
        check(style(m, "Raison") == "Attention" && has(text(m, "Raison"), "au-dessus de l’habitude") && has(text(m, "Raison"), coins(m.price() - m.fee(m.price()))) && has(text(m, "Raison"), "le lendemain de la vente"), "une pièce de trop prévient, " + what + " : " + text(m, "Raison"));
    };
    for (auto& [id, rows] : seen["objets"].fields) for (auto& row : rows.items) {
        const long long n = whole(row.items[0]), most = whole(row.items[1]);
        check(m.usual(id, n) == most, "prix habituel de " + number(n) + " " + id + " : " + number(m.usual(id, n)) + " au lieu de " + number(most));
        if (!c.catalog.item(id).tradable) continue;
        m.bag({{id, n}}); m.refresh(); m.mouse(Mouse::Click, "Tout");
        edge(most, number(n) + " " + id);
    }
    verify(m, c.sheet, "prix très haut");
    Pedigree beast;
    beast.id = "b"; beast.species = "Bête"; beast.robe = "Sable";
    m.act(Act::Alt1);
    for (auto& row : seen["animaux"].items) { beast.generation = int(whole(row.items[0])); m.stable({beast}, 9); m.refresh(); edge(whole(row.items[1]), "génération " + number(beast.generation)); }
    check(things > 600, "tous les objets et quarante générations : " + number(things));

    // Le port prend plus quand les autres partent avant : cela se dit aussi, et la liste des autres ventes laisse sa place à la raison.
    m.act(Act::Alt1); m.bag({{"ore_fragment", 1}}); m.feed("ventes", c.data["ventes"]); m.concluded(whole(c.data["regles"]["fatigue"]["ventes"]) - 1); m.refresh();
    m.mouse(Mouse::Click, "Conseil_03"); check(on(m, "Pair_05"), "six ventes comparables à un prix habituel");
    m.type("Vente_Prix", "1000"); check(on(m, "Pair_03") && !on(m, "Pair_04"), "quatre quand il faut prévenir");
    m.mouse(Mouse::Click, "Action_00"); check(has(text(m, "Dialogue_Note"), coins(970) + " sur ton compte le lendemain de la vente, ou " + coins(800) + " si tes autres ventes partent avant"), "les deux sommes : " + text(m, "Dialogue_Note"));
    m.act(Act::Back); m.board({}); m.concluded(0); m.act(Act::Alt1); m.refresh();

    // Le niveau qu'il faudra à qui achète, ou personne.
    const long long plain = m.usual("", 1, beast.generation);
    int none = 0;
    for (auto& row : seen["niveaux"].items) {
        const long long over = whole(row.items[0]), level = whole(row.items[1]);
        m.type("Vente_Prix", std::to_string(plain + over));
        const std::string said = text(m, "Raison");
        m.mouse(Mouse::Click, "Action_00");
        const std::string note = text(m, "Dialogue_Note"), when = number(over) + " de trop : " + said + " / " + note;
        check(has(said, "acheteur de niveau\u00A0" + number(level) + " au moins") == (level > opens), when);
        check(m.dialog().open && m.dialog().danger == !level && has(note, level ? coins(m.price() - m.fee(m.price())) + " sur ton compte le lendemain de la vente" : "personne ne pourra l’acheter"), when);
        if (!level) { ++none; check(style(m, "Raison") == "Alerte" && has(said, "personne ne pourra l’acheter") && has(said, "Demande " + coins(plain + per * top) + " au plus"), said); }
        if (over % 7 == 1) verify(m, c.sheet, when);
        m.act(Act::Back);
    }
    check(none > 0, "des prix que personne ne peut payer");
    Json bare = c.data["regles"];
    bare.fields.erase(std::remove_if(bare.fields.begin(), bare.fields.end(), [](const auto& f) { return f.first == "habituel" || f.first == "envoi"; }), bare.fields.end());
    check(m.feed("regles", bare) && !has(text(m, "Raison"), "habitude") && text(m, "Conseil_03_Prix") == "–", "sans la règle, l'écran ne devine rien");
    m.mouse(Mouse::Click, "Action_00"); check(m.dialog().open && !has(text(m, "Dialogue_Note"), "compte") && agree(m).verb == "market.sell_animal", "et la demande part");
    m.feed("regles", c.data["regles"]);

    // Acheter : même refus que le serveur, dans le même ordre, avant toute demande.
    Sale s;
    s.id = "x"; s.seller = "Halcyon"; s.city = shop.city; s.item = "ore_fragment"; s.count = 2;
    const long long usual = m.usual(s.item, s.count);
    const auto show = [&](long long dear, long long price, long long left, int level) { s.dear = dear; s.price = price; m.board({s}); m.sending(left); m.hero(level, 1000000); m.open(Tab::Buy); m.act(Act::Home); };
    int stopped = 0, passed = 0;
    for (const int level : {1, int(opens) - 1, int(opens), 14}) for (const long long over : {-1LL, 0LL, 1LL, 440LL, per * level, per * level + 1}) for (const long long left : {-1LL, 0LL, over - 1, over, per * level}) {
        if (left < -1) continue;
        show(over, usual + std::max(0LL, over), left, level);
        const std::string when = "niveau " + number(level) + ", " + number(over) + " de trop, reste " + number(left), said = text(m, "Raison");
        const bool young = over > 0 && level < opens, much = over > 0 && left >= 0 && over > left;
        if (young || much) {
            ++stopped;
            refused(m, young ? "Un prix aussi haut s’ouvre au niveau\u00A0" + number(opens) + ", comme les envois" : "Ce qui dépasse la valeur habituelle passe ta limite d’envoi", when);
            check(young || (has(said, coins(over)) && has(said, over > per * level ? number(per * level) + " par jour" : left ? "reste " + number(left) + " aujourd’hui" : "rien aujourd’hui")), when + " : " + said);
        } else {
            ++passed;
            check(style(m, "Raison") == (over > 0 ? "Attention" : "Calme") && has(said, "comme un envoi") == (over > 0) && has(said, "en restera " + number(left - over)) == (over > 0 && left >= 0), when + " : " + said);
            m.act(Act::Accept);
            check(has(text(m, "Dialogue_Texte"), "comme un envoi") == (over > 0) && has(text(m, "Dialogue_Note"), "et " + number(left - over) + " à envoyer aujourd’hui") == (over > 0 && left >= 0), when + " : " + text(m, "Dialogue_Texte") + " / " + text(m, "Dialogue_Note"));
            check(agree(m).verb == "market.buy", when + " : la demande part");
            m.answer("market.buy", false, "Refusé");
        }
        verify(m, c.sheet, when);
    }
    check(stopped > 20 && passed > 20, "des achats arrêtés et des achats permis");

    // Un prix ordinaire peut aussi compter comme un envoi, après d'autres achats au même vendeur.
    show(480, usual, 780, 14);
    check(has(text(m, "Raison"), "plus de " + coins(whole(c.data["regles"]["habituel"]["libre"]))) && has(text(m, "Raison"), "en 7\u00A0jours") && has(text(m, "Raison"), "restera 300"), "achats répétés : " + text(m, "Raison"));
    show(480, usual + 479, 780, 14); check(has(text(m, "Raison"), "en 7\u00A0jours"), "les achats passés l'emportent d'une pièce");
    show(480, usual + 480, 780, 14); check(!has(text(m, "Raison"), "jours") && has(text(m, "Raison"), "au-dessus de l’habitude"), "sinon, c'est le prix");
    check(has(text(m, "Fiche_Texte"), "Halcyon") && !has(text(m, "Fiche_Texte"), "Sert à"), "la raison prend la place des recettes");
    show(480, usual, 100, 14); refused(m, "passe ta limite d’envoi", "achats répétés au-delà de la limite"); check(has(text(m, "Raison"), "avec tes autres achats à ce vendeur"), text(m, "Raison"));

    // La limite du jour ne vaut plus après minuit ; ce qui change pendant la question compte aussi.
    const long long day = 86400, midnight = (shop.now / day + 1) * day;
    m.clock(midnight - 1);
    show(440, usual + 440, 100, 14); refused(m, "passe ta limite d’envoi", "avant minuit");
    m.clock(midnight); check(on(m, "Raison") && !has(text(m, "Raison"), "limite"), "à minuit, l'écran ne sait plus ce qui reste"); m.act(Act::Accept); check(agree(m).verb == "market.buy", "et laisse le serveur juger"); m.answer("market.buy", true, "");
    show(440, usual + 440, 780, 14); m.act(Act::Accept); m.sending(100); m.refresh(); m.mouse(Mouse::Click, "Dialogue_Oui");
    check(m.requests().empty() && has(text(m, "Avis"), "passe ta limite d’envoi"), "limite entamée ailleurs pendant la question : rien ne part");

    // Un animal au relais empêche d'en acheter un autre, pas d'acheter un objet.
    Sale animal = s;
    animal.id = "y"; animal.item.clear(); animal.count = 1; animal.price = 90; animal.dear = 0; animal.beast = beast;
    m.board({animal}); m.stable({}, 9); m.relay(true); m.refresh(); refused(m, spaced("Un animal t’attend au relais : accueille-le d’abord"), "relais occupé");
    m.relay(false); m.refresh(); m.act(Act::Accept); check(agree(m).verb == "market.buy", "relais libre"); m.answer("market.buy", true, "");
    m.relay(true); show(0, usual, 780, 14); m.act(Act::Accept); check(agree(m).verb == "market.buy", "un objet n'attend pas le relais"); m.answer("market.buy", true, "");

    // Mes ventes : quand l'or arrivera, puis où le suivre.
    s.mine = s.keep = true; s.price = usual + 440; s.dear = 440;
    m.clock(shop.now); m.board({s}); m.open(Tab::Mine);
    check(style(m, "Raison") == "Attention" && has(text(m, "Raison"), "l’or arrivera sur ton compte le lendemain de l’achat"), "vente très chère ouverte : " + text(m, "Raison"));
    m.concluded(29); s.id = "z"; m.put(s); m.refresh(); check(has(text(m, "Raison"), "lendemain") && has(text(m, "Raison"), "partent avant"), "et la part du port qui peut monter");
    verify(m, c.sheet, "vente très chère");
    m.concluded(0); m.gone("z"); s.dear = per * top + 1; s.price = usual + s.dear; s.id = "x"; m.put(s); m.refresh();
    check(style(m, "Raison") == "Alerte" && has(text(m, "Raison"), "personne ne peut l’acheter") && has(text(m, "Raison"), coins(usual + per * top) + " au plus"), "vente que personne ne peut payer : " + text(m, "Raison"));
    s.dear = 0; m.put(s); m.refresh(); check(style(m, "Raison") == "Calme", "vente ordinaire");
    Json paid;
    check(JsonReader::parse("{\"id\":\"x\",\"or\":679,\"arrivee\":" + std::to_string(shop.now + day) + "}", paid), "vente conclue lisible");
    m.act(Act::Accept); check(m.dialog().open, "prête à être reprise");
    m.feed("finie", paid);
    const long long minute = shop.now % day / 60;
    check(!m.dialog().open && has(text(m, "Avis"), spaced("Vendu : ")) && has(text(m, "Avis"), coins(679) + " en route, à la banque demain à " + number(minute / 60) + "\u00A0h\u00A0" + two(int(minute % 60))), "vendue pendant la question : " + text(m, "Avis"));
    verify(m, c.sheet, "vente conclue");
    for (const auto& [item, count, what] : {std::tuple("ore_fragment", 99, "Fragment de Strate\u00A0×99. "), std::tuple("thousand_mantle", 1, "Mante des Mille Visages. "), std::tuple("thirteenth_tide_pearl", 99, "")}) {
        Sale sold = s; sold.item = item; sold.count = count;
        m.put(sold); m.gone("x", 1440876, shop.now + day); m.refresh();
        const std::string said = text(m, "Avis");
        check(letters(said) <= 76 && has(said, spaced("Vendu : ") + what + coins(1440876) + " à la banque demain"), "un avis tient sur une ligne : " + said);
    }
    m.put(s); m.gone("x", 97); m.refresh(); check(has(text(m, "Avis"), coins(97) + " sont dans ta bourse"), "vente ordinaire conclue : " + text(m, "Avis"));
    m.opened(); m.put(s); m.gone("x"); s.mine = false; m.put(s); m.gone("x", 97); m.refresh(); check(!on(m, "Avis"), "reprise, ou vente de la guilde : rien à annoncer");
}

void mine(const Shop& shop) {
    const Case& c = shop.c;
    Market m(c.catalog);
    shop.open(m);
    go(m, Tab::Mine);
    size_t own = 0;
    for (auto& [id, s] : shop.sales) own += s.keep;
    check(m.listed("Mienne").size() == own, "toutes mes ventes");
    for (auto& [id, s] : shop.sales) if (s.keep) {
        check(pick(m, "Mienne", id), "ma vente au clavier " + id);
        m.act(Act::Accept);
        check(m.dialog().open && has(text(m, "Dialogue_Note"), "n’est pas rendu"), "le dépôt perdu est dit");
        const Request r = agree(m);
        check(r.verb == "market.cancel" && r.args == Args({id}), "reprendre " + id);
    }
    // Une vente de guilde se reprend sans être à soi, un animal attend une place, et le rang se compte à l'unité.
    const std::string item = "amber_sap";
    auto make = [&](const char* id, long long n, long long price, bool own_one, bool keep) { Sale s; s.id = id; s.seller = own_one ? "Moi" : "Guilde des Quais"; s.city = shop.city; s.item = item; s.count = n; s.price = price; s.mine = own_one; s.keep = keep; return s; };
    Sale beast = make("a", 1, 300, true, true); beast.item.clear(); beast.beast.species = "Bête"; beast.beast.places = 2;
    m.board({make("moi", 10, 100, true, true), make("guilde", 10, 200, false, true), make("autre", 5, 40, false, false), beast});
    m.stable({}, 1); m.act(Act::Home); m.refresh();
    check(m.listed("Mienne").size() == 3, "mes ventes et celles que je peux reprendre pour ma guilde");
    pick(m, "Mienne", "moi");
    check(text(m, Focus::name("Mienne", m.focus().zone("Mienne").at) + "_Rang") == "1\u00A0moins chère", "une vente moins chère à l'unité");
    pick(m, "Mienne", "guilde"); check(text(m, "Total_Valeur") == "Guilde des Quais", "ce que rapporte une vente de guilde ne va pas dans ma bourse");
    pick(m, "Mienne", "a"); refused(m, "Ton écurie est pleine", "reprendre un animal sans place");
    m.stable({}, 2); m.refresh(); m.act(Act::Alt3); check(m.dialog().open && agree(m).args[0] == "a", "place faite, il revient");
    verify(m, c.sheet, "mes ventes");
    const long long after = whole(c.data["regles"]["fatigue"]["ventes"]);
    for (const Late& t : kLate) {
        std::vector<Sale> open = {make("guilde", 1, 100, false, true)};
        for (int i = 0; i < t.open; ++i) open.push_back(make(("m" + std::to_string(i)).c_str(), 1, 100, true, true));
        m.board(open); m.concluded(after - t.before); m.refresh();
        const std::string when = std::to_string(after - t.before) + " conclues et " + std::to_string(t.open) + " ouvertes";
        check(pick(m, "Mienne", "m0") && text(m, "Total_Valeur") == coins(t.before ? 97 : 80) && has(text(m, "Raison"), "partent avant") == t.warned && has(text(m, "Raison"), coins(80)) == t.warned, when + " : " + text(m, "Raison"));
        check(pick(m, "Mienne", "guilde") && !has(text(m, "Raison"), "partent avant"), when + " : une vente de guilde n'est pas de mon compte");
        verify(m, c.sheet, when);
    }
    m.concluded(0);
    m.board({}); m.refresh();
    check(on(m, "Miennes_Vide") && has(text(m, "Miennes_Vide"), "Vendre"), "aucune vente : dit quoi faire");
    verify(m, c.sheet, "aucune vente à moi");
}

// De la fiche d'un objet à l'atelier : ce que dit le bouton, ce qu'il demande et les gestes qui y mènent, pour tout le catalogue.
void doors(const Shop& shop) {
    const Case& c = shop.c;
    Market m(c.catalog);
    shop.open(m);
    m.place(shop.city, {});
    const auto copy = [&](const char* zone) { return std::vector<std::string>(m.listed(zone)); };   // la liste peut se refaire pendant qu'on la suit
    std::map<std::string, int> kinds;
    const auto door = [&](const std::string& item, const std::string& when) {
        const ItemInfo& i = c.catalog.item(item);
        const Args to = !i.made.empty() ? Args{"Atelier", "recette", i.made} : !i.serves.empty() ? Args{"Atelier", "matiere", item} : Args{};
        ++kinds[to.empty() ? "sans" : to[1]];
        check(on(m, "Passage_00") == !to.empty(), when + " : un passage s'il mène quelque part, et seulement alors, " + item);
        if (!to.empty()) check(text(m, "Passage_00_Texte") == spaced(to[1] == "recette" ? "Voir sa recette" : "Voir ce qu’on en fait"), when + " : le bouton dit où il mène, " + text(m, "Passage_00_Texte"));
        return to;
    };
    const auto leaves = [&](const Args& to, const std::string& when) {
        const auto r = m.requests();
        check(to.empty() ? r.empty() : r.size() == 1 && r[0].verb == "ouvrir_ecran" && r[0].args == to, when + (to.empty() ? " : rien ne part" : " : l'atelier s'ouvre sur " + to[2]));
        m.answer("ouvrir_ecran", true, "");
    };
    // Une vente par objet du catalogue, et les animaux d'origine, qui n'ont pas de recette. Aux flèches : la liste, le bouton, le passage, et retour.
    std::vector<Sale> sales;
    for (auto& [id, item] : c.catalog.items) { Sale s; s.id = "v_" + id; s.seller = "Halcyon"; s.city = shop.city; s.item = id; s.price = 10; s.since = shop.now - 60; sales.push_back(s); }
    for (auto& [id, s] : shop.sales) if (s.animal() && !s.mine) { sales.push_back(s); sales.back().id = id; }
    m.board(sales); m.hero(60, 1000000); m.open(Tab::Buy); m.act(Act::Home);
    int beasts = 0;
    for (const std::string& id : copy("Vente")) {
        check(m.chosen() == id, "les ventes se suivent aux flèches : " + id);
        const auto s = std::find_if(sales.begin(), sales.end(), [&](const Sale& x) { return x.id == id; });
        beasts += s->animal();
        const Args to = door(s->item, "vente");
        m.act(Act::Right); check(m.focus().on("Action") && m.chosen() == id, "de la liste au bouton");
        m.act(Act::Up); check(m.focus().on(to.empty() ? "Action" : "Passage") && m.chosen() == id, "du bouton au passage, s'il y en a un");
        if (!to.empty()) {
            marked(m, "sur le passage");
            verify(m, c.sheet, "passage de " + id);
            m.act(Act::Accept); leaves(to, "Entrée sur le passage");
            m.act(Act::Down); check(m.focus().on("Action"), "du passage au bouton");
            m.act(Act::Up);
        }
        m.act(Act::Left); check(m.focus().on("Vente") && m.chosen() == id, "et retour à la même vente");
        m.act(Act::Down);
    }
    check(beasts > 0 && kinds["recette"] > 100 && kinds["matiere"] > 20 && kinds["sans"] > 100, "des objets qui se fabriquent, des matières et le reste : " + std::to_string(kinds["recette"]) + ", " + std::to_string(kinds["matiere"]) + ", " + std::to_string(kinds["sans"]));
    // Le choix sur le passage ne reste pas en l'air quand la vente part et que la suivante n'a pas de passage.
    std::string with, without;
    for (auto& [id, item] : c.catalog.items) { if (with.empty() && !item.made.empty()) with = id; if (without.empty() && item.made.empty() && item.serves.empty()) without = id; }
    std::vector<Sale> pair;
    for (auto& s : sales) if (s.item == with || s.item == without) { pair.push_back(s); pair.back().since = s.item == with ? shop.now : shop.now - 60; }
    m.board(pair); m.open(Tab::Buy); m.act(Act::Home); m.act(Act::Right); m.act(Act::Up);
    check(m.focus().on("Passage") && m.chosen() == "v_" + with, "sur le passage d'un objet qui se fabrique");
    m.gone("v_" + with); m.refresh();
    check(m.chosen() == "v_" + without && m.focus().on("Action") && !on(m, "Passage_00"), "la vente partie emporte son passage, le choix reste dans la colonne");
    m.act(Act::Alt1); check(m.requests().empty(), "pas de passage, pas de demande");
    // Au comptoir, l'étal n'atteint pas le bouton : le passage a sa touche, et la souris.
    std::vector<Shelf> shelf;
    for (auto& [id, item] : c.catalog.items) shelf.push_back({id, 5, false});
    m.counter(shelf, {100000, 100000, 500000, true}); m.open(Tab::Counter); m.act(Act::Home);
    for (const std::string& id : copy("Etal")) {
        check(m.focus().on("Etal") && m.chosen() == id, "l'étal se suit aux flèches : " + id);
        const Args to = door(id, "étal");
        check(hinted(m, "Voir sa recette") == (!to.empty() && to[1] == "recette") && hinted(m, "Voir ce qu’on en fait") == (!to.empty() && to[1] == "matiere"), "la touche du passage est annoncée quand elle sert, " + id);
        m.act(Act::Alt1); leaves(to, "la touche du passage");
        check(!m.dialog().open, "et cette touche n'achète rien : " + id);
        if (!to.empty()) { m.mouse(Mouse::Click, "Passage_00"); leaves(to, "un clic sur le passage"); check(m.chosen() == id, "l'objet reste choisi"); m.open(Tab::Counter, id); }
        m.act(Act::Down);
    }
    // Ce que l'on vend au port, et ses propres ventes, même loin des villes.
    m.counter({}, {100000, 100000, 500000, true}); m.open(Tab::Counter);
    for (const std::string& id : copy("Rachat")) { check(pick(m, "Rachat", id), "rachat : " + id); const Args to = door(id, "rachat"); m.act(Act::Alt1); leaves(to, "rachat : la touche du passage"); }
    for (auto& s : sales) s.mine = s.keep = true;
    m.board(sales);
    for (const char* city : {shop.city.c_str(), ""}) {
        m.place(city, {}); m.open(Tab::Mine); m.act(Act::Home);
        for (const std::string& id : copy("Mienne")) {
            check(m.focus().on("Mienne") && m.chosen() == id, "mes ventes se suivent aux flèches : " + id);
            const auto s = std::find_if(sales.begin(), sales.end(), [&](const Sale& x) { return x.id == id; });
            const Args to = door(s->item, "ma vente");
            m.act(Act::Alt1); leaves(to, "ma vente : la touche du passage");
            check(!m.dialog().open, "et cette touche ne reprend rien : " + id);
            if (!to.empty()) m.act(Act::Left);                    // le choix est resté sur le passage
            m.act(Act::Down);
        }
    }
    // Hors des villes il n'y a pas de fiche, et en vendant la place est prise par les prix des autres.
    m.board(sales);
    for (const Tab tab : {Tab::Buy, Tab::Counter, Tab::Sell}) { m.place("", {}); m.open(tab); check(!on(m, "Passage_00") && !m.focus().zone("Passage").count, "hors des villes, pas de passage"); m.requests(); }
    m.place(shop.city, {}); m.open(Tab::Sell);
    check(!m.chosen().empty() && !on(m, "Passage_00") && !m.focus().zone("Passage").count, "en vendant, pas de passage");
    // Et depuis l'atelier : chercher une matière chez les autres, ou au comptoir.
    const auto show = [&](const std::string& tab, const std::string& item) { Json o, t, i; t.kind = i.kind = Json::String; t.text = tab; i.text = item; o.kind = Json::Object; o.fields = {{"onglet", t}, {"objet", i}}; return m.feed("montrer", o); };
    check(show("acheter", "ore_fragment") && m.tab() == Tab::Buy && text(m, "Recherche") == c.catalog.item("ore_fragment").name, "l'atelier envoie chercher une matière chez les autres");
    verify(m, c.sheet, "matière cherchée");
    check(!show("atelier", "") && !show("acheter", "inconnu") && m.tab() == Tab::Buy, "l'ancien onglet de l'atelier et un objet inconnu sont refusés");
    m.counter({{"ore_fragment", 5, false}}, {100000, 100000, 500000, true});
    check(show("acheter", "ore_fragment") && m.tab() == Tab::Counter && m.chosen() == "ore_fragment" && m.focus().on("Etal"), "ou au comptoir quand le port en vend");
    verify(m, c.sheet, "matière du port");
}

void outside(const Shop& shop, std::mt19937& dice) {
    const Case& c = shop.c;
    Market m(c.catalog);
    shop.open(m);
    m.place("", {}); m.refresh();
    for (const Tab tab : {Tab::Buy, Tab::Counter, Tab::Sell}) {
        go(m, tab);
        check(on(m, "PageDehors") && !on(m, "Droite") && !on(m, "Cherche") && m.focus().on("Ville"), "hors des villes, le marché dit où aller");
        check(on(m, "Ville_04") && !text(m, "Ville_00_Lieux").empty(), "les cinq villes et leurs lieux");
        const auto seen = walk(m, dice);
        check(seen == std::set<std::string>{"Ville"}, "rien d'autre ne se choisit");
        for (int i = 0; i < Market::kCities; ++i) check(style(m, Focus::name("Ville", i) + "_Cadre") == (m.focus().on("Ville", i) ? "Choisi" : "Vide"), "un cadre plein autour de la ville choisie, et d'elle seule");
        m.type("Recherche", "hache"); m.act(Act::Alt2); check(m.editing().empty(), "rien à chercher ici");
        m.act(Act::Accept);
        const auto r = m.requests();
        check(r.size() == 1 && r[0].verb == "ouvrir_ecran" && r[0].args == Args({"Carte"}), "une ville ouvre la carte");
        verify(m, c.sheet, "hors des villes");
    }
    go(m, Tab::Mine); check(!on(m, "PageDehors") && on(m, "PageMiennes") && on(m, "Droite"), "mes ventes se consultent partout");
    m.open(Tab::Buy, "amber_sap"); check(m.tab() == Tab::Buy && on(m, "PageDehors"), "chercher une matière loin des villes dit où aller");
    check(!m.feed("montrer", Json()) && m.requests().empty(), "demande d'ouverture illisible refusée");
    m.place(shop.city, {}); m.open(Tab::Sell, "amber_sap");
    check(m.tab() == Tab::Sell && (m.chosen() == "amber_sap" || !shop.bag.count("amber_sap")), "ouvrir sur un objet du sac");
}

}  // namespace

void market(const Case& c) {
    check(c.pool("Onglet") == Market::kTabs && c.pool("Vente") == Market::kSales && c.pool("Mienne") == Market::kSales && c.pool("Rayon") == Market::kAisles && c.pool("Rarete") == Market::kRarities &&
              c.pool("Colonne") == Market::kColumns && c.pool("Etal") == Market::kShelf && c.pool("Rachat") == Market::kSide * Market::kBack && c.pool("Mien") == Market::kSide * Market::kBag &&
              c.pool("Bete") == Market::kBeasts && c.pool("Pair") == Market::kPeers && c.pool("Conseil") == Market::kAdvice && c.pool("Passage") == 1 && c.pool("Ville") == Market::kCities &&
              c.pool("CompteLigne") == Market::kLines,
          "marché : mêmes nombres de lignes dans la fiche et le C++");
    check(each(10, 3) == "3,3" && each(1, 3) == "0,33" && each(2000, 3) == "667" && each(12, 4) == "3" && each(1, 1000) == "0,01", "prix à l'unité");
    check(percent(300) == "3\u00A0%" && percent(250) == "2,5\u00A0%" && percent(2005) == "20,05\u00A0%", "pourcentages");

    // Sans donnée, puis avec des données illisibles : l'écran tient, et rien ne change.
    const Shop shop(c);
    Market m(c.catalog);
    m.refresh();
    for (int i = 0; i < Market::kTabs; ++i) { verify(m, c.sheet, "marché vide"); m.act(Act::Accept); m.act(Act::NextTab); }
    m.requests();
    shop.open(m);
    const std::vector<std::string> before = m.listed("Vente");
    auto broken = [&](const char* what, const Json& whole_data, const char* field, const Json& value) {
        Json bad = whole_data;
        for (auto& f : bad.fields) if (f.first == field) f.second = value;
        check(!m.feed(what, bad), std::string("marché : ") + what + " refuse " + field);
    };
    Json negative, words, list;
    negative.kind = Json::Number; negative.number = -5; words.kind = Json::String; words.text = "beaucoup"; list.kind = Json::Array;
    for (const char* f : {"or", "niveau", "conclues", "bourse", "ecurie"}) broken("etat", c.data["etat"], f, words);
    for (const char* f : {"or", "conclues"}) broken("etat", c.data["etat"], f, negative);
    for (const char* f : {"depot", "part_bps", "ventes_max", "rachat_part", "coursier", "fatigue"}) broken("regles", c.data["regles"], f, words);
    for (const char* f : {"id", "vendeur", "prix", "nombre", "depuis"}) broken("vente", c.data["ventes"].items[0], f, Json());
    broken("etat", c.data["etat"], "ville", words);
    for (const char* f : {"habituel", "envoi"}) broken("regles", c.data["regles"], f, words);
    for (const char* f : {"fois", "rarete", "animal", "generation", "animal_max", "delai", "libre", "jours"}) {
        Json hold = c.data["regles"]["habituel"];
        for (auto& part : hold.fields) if (part.first == f) part.second = negative;
        broken("regles", c.data["regles"], "habituel", hold);
    }
    broken("etat", c.data["etat"], "envoi", negative); broken("vente", c.data["ventes"].items[0], "retenu", negative);
    check(!m.feed("ventes", Json()) && !m.feed("finie", Json()) && !m.feed("regles", Json()) && !m.feed("etat", Json()) && m.listed("Vente") == before, "données illisibles : rien ne change");
    check(m.feed("ventes", list) && on(m, "Ventes_Vide") && has(text(m, "Ventes_Vide"), "Personne"), "marché désert : le dit");

    std::mt19937 dice(c.seed);
    buying(shop, dice);
    counter(shop, dice);
    selling(shop, dice);
    dear_sales(shop);
    mine(shop);
    doors(shop);
    outside(shop, dice);

    // Gestes au hasard, pendant que le monde bouge : ce qui part reste toujours dans les règles.
    Market v(c.catalog);
    shop.open(v);
    long long now = shop.now;
    std::map<std::string, int> sent, leads;
    std::set<std::string> made;
    for (auto& [id, item] : c.catalog.items) if (!item.made.empty()) made.insert(item.made);
    std::map<std::string, long long> bag = shop.bag;
    const long long top = whole(c.data["regles"]["montant_max"]), opens = whole(c.data["regles"]["envoi"]["niveau"]);
    long long left = whole(c.data["etat"]["envoi"]);
    int level = shop.level, dear = 0;
    shake(v, c, dice, 6000, "marché au hasard", {"", "hache", "Sève", "zzz", "rare", "é", "1", "12", "250", "-4", "999999999999999999"}, [&] {
        for (auto& r : v.requests()) {
            ++sent[r.verb];
            auto n = [&](size_t i) { return std::atoll(r.args[i].c_str()); };
            if (r.verb == "market.buy") {
                const long long over = shop.sales.at(r.args[0]).dear;
                dear += over > 0;
                check(r.args.size() == 3 && n(1) >= 1 && n(2) >= 0 && (over <= 0 || (level >= opens && (left < 0 || over <= left))), "achat valable");
            }
            else if (r.verb == "market.sell_item") check(r.args.size() == 3 && n(1) >= 1 && n(2) >= 1 && n(2) <= top, "vente valable");
            else if (r.verb == "market.sell_animal") check(r.args.size() == 2 && n(1) >= 1 && n(1) <= top, "vente d'animal valable");
            else if (r.verb == "market.shop") check(n(1) >= 1 && n(1) <= whole(c.data["regles"]["achat_max"]), "achat au port valable");
            else if (r.verb == "market.buyback") check(n(1) >= 1, "rachat valable");
            else if (r.verb == "ouvrir_ecran") {
                ++leads[r.args[0]];
                if (r.args.size() == 3) check(r.args[0] == "Atelier" && (r.args[1] == "matiere" ? !c.catalog.item(r.args[2]).serves.empty() : r.args[1] == "recette" && made.count(r.args[2])), "passage valable : " + r.args[2]);
                else check(r.args == Args({"Carte"}), "la carte, sans rien d'autre");
            }
            else check(r.verb == "market.cancel", "demande connue : " + r.verb);
        }
        check(v.chosen().empty() || v.dialog().open || on(v, "Action_00") || !on(v, "Droite"), "un choix a son bouton");
        const unsigned r = unsigned(dice() % 120);
        if (r == 0) v.place(dice() % 2 ? shop.city : "", {});
        else if (r == 1) v.place(shop.city, {{"city_ostrelle", now + 900}});
        else if (r == 2) { bag = dice() % 3 ? shop.bag : std::map<std::string, long long>{}; v.bag(bag); }
        else if (r == 3) v.hero(level = 1 + int(dice() % 60), static_cast<long long>(dice() % 3000));
        else if (r == 4 && !v.listed("Vente").empty()) v.gone(v.listed("Vente")[dice() % v.listed("Vente").size()]);
        else if (r == 5) v.feed("ventes", c.data["ventes"]);
        else if (r == 6) { v.feed("etat", c.data["etat"]); level = shop.level; left = whole(c.data["etat"]["envoi"]); }
        else if (r == 7) v.concluded(static_cast<long long>(dice() % 40));
        else if (r == 8) v.sending(left = static_cast<long long>(dice() % 1200) - 1);
        else if (r < 20) { const long long today = now / 86400; v.clock(now += dice() % 1800); if (now / 86400 != today) left = -1; return; }
        else return;
        v.refresh();
    });
    check(sent.size() >= 5 && leads["Atelier"] > 0, "au hasard, presque toutes les demandes partent, et des passages vers l'atelier : " + std::to_string(sent.size()));
}

}  // namespace aelyra::ui::test
