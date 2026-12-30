#include <algorithm>

#include "../estates.h"
#include "kit.h"

namespace aelyra::ui::test {

namespace {

bool has(const std::string& text, const std::string& part) { return text.find(part) != std::string::npos; }
long letters(const std::string& s) { return std::count_if(s.begin(), s.end(), [](char c) { return (static_cast<unsigned char>(c) & 0xC0) != 0x80; }); }
long long whole(const Json& j) { return static_cast<long long>(j.num()); }
const Json* find(const Json& rows, const char* key, const std::string& id) {
    for (auto& r : rows.items) if (r[key].str() == id) return &r;
    return nullptr;
}
// Au clavier et à la manette, ce qui est choisi se voit : ligne pleine, bouton vif même grisé, bord allumé d'un onglet.
bool seen(Estates& v) {
    const std::string id = v.focus().current();
    const Zone& z = v.focus().zone(id);
    const int slot = z.at - z.top * z.cols;
    if (!z.holds(slot)) return false;
    const std::string w = Focus::name(id, slot);
    if (!on(v, w)) return false;
    const std::string look = style(v, w + "_Fond");
    if (id == "Volet" || id == "Acces") return look == "Vif" || look == "ChoisiVif";
    return id == "Achat" || id == "Action" ? look == "Vif" || look == "EteintVif" : look == "Choisi";
}
Json value(const std::string& text) { Json j; check(JsonReader::parse(text, j), "valeur d'essai lisible"); return j; }

}  // namespace

void estates(const Case& c) {
    const Sheet& sheet = c.sheet;
    const Json &book = c.data["registre"], &rules = book["regles"], &start = c.data["etat"];
    check(c.pool("Ville") == Estates::kTowns && c.pool("Terrain") == Estates::kRows && c.pool("Piece") == Estates::kLots && c.pool("Acces") == Estates::kAccess && c.pool("Ami") == Estates::kPeople &&
              c.pool("LieuLigne") == Estates::kLines && c.pool("LimiteLigne") == Estates::kLimits && c.pool("Specialite") == Estates::kSpecialties,
          "domaines : mêmes nombres de cases dans la fiche et le C++");

    // Sans registre : l'écran le dit, et refuse un état qui parle de lieux inconnus.
    Estates v(c.catalog);
    v.refresh();
    check(on(v, "Liste_Vide") && on(v, "Lieu_Vide") && !on(v, "Lieu") && !on(v, "PageLieu"), "registre fermé annoncé");
    check(!v.feed("etat", start), "un état sans registre est refusé");
    check(!v.feed("registre", Json()) && !v.feed("registre", start), "registre illisible refusé");
    for (const char* part : {"villes", "offres", "terrains", "regles"}) { Json broken = book; broken.set(part, Json()); check(!v.feed("registre", broken), std::string("registre sans ") + part + " refusé"); }
    check(v.feed("registre", book), "registre lisible");
    verify(v, sheet, "registre sans lieu");
    check(on(v, "Liste_Vide") && has(text(v, "Liste_Vide"), "Alcôve"), "aucun lieu : l'écran dit par où commencer");

    // Une personne sans rien arrive sur la ville où elle se trouve ; hors des villes, sur « Mes lieux ».
    Json poor = start;
    poor.set("domaines", value("[]")); poor.set("guilde", Json()); poor.set("or", value("0"));
    {
        Estates fresh(c.catalog);
        fresh.feed("registre", book);
        check(fresh.feed("etat", poor) && fresh.plot() && fresh.plot()->town == start["ville"].str(), "sans aucun lieu, on commence par la ville où l'on est");
        verify(fresh, sheet, "première visite");
        check(text(fresh, "Achat_00_Texte") == "Prendre, gratuit" && fresh.refusal().empty(), "l'alcôve gratuite est la première proposée");
        fresh.act(Act::Accept);
        check(fresh.dialog().open && has(fresh.dialog().text, "gratuit") && fresh.dialog().yes == "Prendre", "même gratuit, un lieu demande confirmation");
        fresh.act(Act::Accept);
        const auto r = fresh.requests();
        check(r.size() == 1 && r[0].verb == "estate.buy" && r[0].args[0] == "plot_orea_refuge_house_01", "prendre l'alcôve sans un sou");
        check(text(fresh, "Limite_Tresor").empty() && text(fresh, "Limite_Guilde") == "Une guilde", "sans guilde, pas de trésor");
        fresh.show("plot_orea_refuge_guild_house_01");
        check(fresh.refusal() == "Tu n’as pas de guilde", "sans guilde, un lieu de guilde est refusé d'avance");
    }

    // Données : rien ne change si une valeur est fausse.
    check(v.feed("connus", c.data["connus"]) && v.feed("etat", start), "état lisible");
    for (const char* bad : {"{\"or\":-1}", "{\"ville\":\"city_nulle\"}", "{\"nom\":\"\"}", "{\"domaines\":[{\"id\":\"x\",\"terrain\":\"plot_nulle\",\"offre\":\"ember\",\"acces\":\"private\"}]}", "{\"guilde\":{\"nom\":\"A\",\"rang\":\"roi\"}}"}) {
        Json broken = start;
        const Json patch = value(bad);
        broken.set(patch.fields[0].first, patch.fields[0].second);
        check(!v.feed("etat", broken), std::string("état refusé : ") + bad);
    }
    verify(v, sheet, "domaines ouverts");
    const size_t mine = start["domaines"].items.size();
    check(size_t(v.listed()) == mine && mine >= 4, "« Mes lieux » d'abord, et tous");
    check(text(v, "Bourse_Or") == number(whole(start["or"])) && text(v, "Limite_Tresor") == number(whole(start["guilde"]["or"])) + "\u00A0or", "deux bourses affichées");

    // Au clavier seul : chaque ville, chaque terrain, avec son prix, sa taille et sa raison éventuelle.
    std::set<std::string> sites;
    for (size_t t = 1; t <= book["villes"].items.size(); ++t) {
        v.act(Act::NextTab);
        const Json& town = book["villes"].items[t - 1];
        verify(v, sheet, "ville " + town["nom"].str());
        check(text(v, "Cite_Nom") == town["nom"].str() && (town["libre"].truthy() || text(v, "Cite_Trait") == town["trait"].str()), "le caractère de la ville se lit : " + town["nom"].str());
        check(on(v, "Specialite_00") == !town["specialites"].items.empty(), "spécialités de " + town["nom"].str());
        if (on(v, "Cite_Marche")) check(has(text(v, "Cite_Marche"), "environ"), "le comptoir arrondit la remise : l'écran ne la promet pas au centième");
        v.act(Act::Home);
        for (int i = 0; i < v.listed(); ++i) {
            check(v.focus().on("Terrain", i) && v.plot() && v.plot()->town == town["id"].str(), "terrain suivant, dans sa ville");
            const Json* p = find(book["terrains"], "id", v.plot()->id);
            const Json* o = find(book["offres"], "id", v.held() ? v.held()->offer : (*p)["offre"].str());
            verify(v, sheet, "fiche de " + v.plot()->id);
            sites.insert(v.plot()->id);
            const std::string row = Focus::name("Terrain", i - v.focus().zone("Terrain").top);
            check(text(v, row + "_Nom") == (*o)["nom"].str() && text(v, "Lieu_Nom") == (*o)["nom"].str(), "nom du lieu " + v.plot()->id);
            check(letters(text(v, row + "_Genre") + text(v, row + "_Etat")) <= 40 && letters(text(v, "Lieu_Genre")) <= 38, "les genres tiennent sur une ligne à 130 % : " + v.plot()->id);
            if (v.held()) { check(on(v, "Action_00") && !on(v, "Achat_00") && on(v, "Volet_00"), "un lieu à soi s'ouvre et se règle"); }
            else {
                check(on(v, "Achat_00") && text(v, row + "_Etat") == "libre", "un terrain sans maître est libre");
                check(has(text(v, "Achat_00_Texte"), v.price() ? number(v.price()) + "\u00A0or" : "gratuit"), "le bouton porte le prix de " + v.plot()->id);
                v.act(Act::Accept);
                if (v.refusal().empty()) {
                    check(v.dialog().open && (!v.price() || has(v.dialog().text, number(v.price()) + "\u00A0or")), "la question montre le prix exact de " + v.plot()->id);
                    verify(v, sheet, "question pour " + v.plot()->id);
                    const std::string id = v.plot()->id;
                    v.act(Act::Accept);
                    const auto r = v.requests();
                    check(r.size() == 1 && r[0].verb == "estate.buy" && r[0].args == std::vector<std::string>{id}, "demande d'achat de " + id);
                } else check(!v.dialog().open && v.requests().empty() && on(v, "Avis") && on(v, "Lieu_Alerte"), "raison écrite avant d'essayer : " + v.plot()->id);
            }
            v.act(Act::Down);
        }
    }
    check(sites.size() == book["terrains"].items.size(), "les 37 terrains s'atteignent au clavier : " + std::to_string(sites.size()));
    v.act(Act::NextTab);
    check(size_t(v.listed()) == mine, "retour à « Mes lieux »");

    // Le menu des villes, aux flèches : passer d'une liste à l'autre ne change ni la ville ni le terrain.
    v.act(Act::End);
    const std::string last = v.plot()->id;
    v.act(Act::Left);
    check(v.focus().on("Ville", 0) && v.plot()->id == last, "à gauche, le menu garde sa ville");
    v.act(Act::Down);
    check(v.focus().on("Ville", 1) && v.plot()->town == book["villes"].items[0]["id"].str(), "descendre dans le menu change de ville");
    v.act(Act::Accept);
    check(v.focus().on("Terrain", 0), "Entrée passe aux terrains");
    v.mouse(Mouse::Click, "Ville_03");
    check(v.plot()->town == book["villes"].items[2]["id"].str(), "un clic change de ville");
    const std::string first = v.plot()->id;
    v.mouse(Mouse::Click, "Terrain_01");
    check(v.requests().empty() && !v.dialog().open && v.plot()->id != first, "un premier clic choisit sans agir");

    // Deuxième maison : multiple annoncé, prix payé égal au prix lu, et rien ne part si le prix change pendant la question.
    Json away = start;
    away.set("ville", value("\"city_ostrelle\"")); away.set("or", value("100000"));
    v.feed("etat", away);
    v.show("plot_ostrelle_house_01");
    const long long base = whole((*find(book["offres"], "id", "wagon"))["prix"]), twice = base * whole(rules["maisons"].items[1]);
    check(v.price() == twice && v.refusal().empty(), "une deuxième maison coûte son multiple");
    bool told = false;
    for (int i = 0; i < Estates::kLines; ++i) told = told || (on(v, Focus::name("LieuLigne", i)) && has(text(v, Focus::name("LieuLigne", i) + "_Nom"), "deuxième maison"));
    check(told, "le multiple est écrit dans la fiche");
    v.act(Act::Accept);
    check(has(v.dialog().text, number(twice)) && has(v.dialog().text, number(base)) && has(text(v, "Dialogue_Note"), number(100000 - twice)), "prix, prix de base et reste sont dans la question : " + v.dialog().text);
    v.feed("etat", poor);                                         // entre-temps, l'état a changé
    v.act(Act::Accept);
    check(v.requests().empty() && !text(v, "Avis").empty(), "un prix qui n'est plus le bon n'est jamais demandé");
    v.feed("etat", away);
    v.show("plot_ostrelle_house_01");
    v.act(Act::Accept); v.act(Act::Back);
    check(v.requests().empty() && !v.dialog().open, "renoncer ne demande rien");

    // Rangs : la guilde n'achète que par qui peut bâtir, et ne vend que par qui peut vendre.
    auto as = [&](const char* rank, const Json& from) { Json s = from, g = s["guilde"]; g.set("rang", value(std::string("\"") + rank + "\"")); s.set("guilde", g); v.feed("etat", s); };
    const std::string hall = "plot_orea_refuge_guild_hq_01", common = "plot_orea_refuge_guild_house_01";
    for (auto& r : rules["rangs"].items) {
        as(r["id"].str().c_str(), start);
        v.show(common);
        check(v.refusal().empty() == r["batir"].truthy(), "acheter pour la guilde, rang " + r["nom"].str() + " : " + v.refusal());
        v.act(Act::Accept);
        check(v.dialog().open == r["batir"].truthy(), "question ou raison selon le rang");
        if (v.dialog().open) check(has(v.dialog().text, start["guilde"]["nom"].str()) && has(text(v, "Dialogue_Note"), "guilde"), "la question dit que la guilde paie");
        if (v.dialog().open) v.act(Act::Back);
        v.show(hall);
        check(v.held() && v.held()->guild, "le quartier général est un lieu à la guilde");
        v.act(Act::Alt3);
        check(v.dialog().open == r["vendre"].truthy(), "vendre pour la guilde, rang " + r["nom"].str());
        if (v.dialog().open) { check(v.dialog().danger && v.dialog().at == 1, "vendre est un geste lourd : « Garder » est choisi d'avance"); v.act(Act::Accept); check(v.requests().empty(), "Entrée garde le lieu"); }
        verify(v, sheet, "rang " + r["nom"].str());
    }

    // Vendre sa maison : remise exacte, meubles rendus. L'alcôve et un enclos occupé ne se vendent pas.
    v.feed("etat", start);
    const Json* home = nullptr;
    std::string pen, nook;
    for (auto& h : start["domaines"].items) {
        if (h["guilde"].truthy()) continue;
        if (h["offre"].str() == "nook") nook = h["id"].str();
        else if (h["animaux"].num() > 0) pen = h["id"].str();
        else home = &h;
    }
    check(home && !pen.empty() && !nook.empty(), "la partie d'essai montre une maison, un enclos occupé et l'alcôve");
    const std::string house = (*home)["id"].str(), site = (*home)["terrain"].str();
    const long long back = static_cast<long long>((*home)["paye"].num() * rules["remise"].num());
    v.show(house);
    v.act(Act::Alt3);
    check(v.dialog().danger && has(v.dialog().text, number(back) + "\u00A0or") && has(v.dialog().text, number(whole((*home)["meubles"]))), "remise et meubles annoncés : " + v.dialog().text);
    verify(v, sheet, "question de vente");
    v.act(Act::Right); v.act(Act::Accept);
    auto r = v.requests();
    check(r.size() == 1 && r[0].verb == "estate.sell" && r[0].args[0] == house, "vendre après confirmation");
    for (auto& id : {pen, nook}) { v.show(id); v.act(Act::Alt3); check(!v.dialog().open && v.requests().empty() && on(v, "Avis") && on(v, "Lieu_Alerte"), "vente refusée d'avance : " + text(v, "Avis")); }

    // Vendre le quartier général : les victoires quittent leurs socles, et la fiche dit ce que rend la vente.
    const std::string left = (*find(start["domaines"], "terrain", hall))["id"].str();
    auto showing = [&](int n) { if (v.dialog().open) v.act(Act::Back); Json s = start, g = s["guilde"]; g.set("rang", value("\"founder\"")); g.set("exposees", value(std::to_string(n))); s.set("guilde", g); v.feed("etat", s); v.show(left); v.act(Act::Alt3); };
    showing(2);
    check(v.dialog().open && has(v.dialog().text, "Les 2 victoires exposées quittent") && has(v.dialog().text, number(whole(rules["membres_sans_qg"])) + "\u00A0membres"), "victoires et limite annoncées : " + v.dialog().text);
    verify(v, sheet, "vente du quartier général");
    showing(1);
    check(has(v.dialog().text, "La victoire exposée quitte"), "une seule victoire : " + v.dialog().text);
    showing(0);
    check(v.dialog().open && !has(v.dialog().text, "victoire"), "aucune victoire exposée, aucune phrase");
    v.act(Act::Back);
    bool refund = false;
    for (int i = 0; i < Estates::kLines; ++i) refund = refund || (on(v, Focus::name("LieuLigne", i)) && text(v, Focus::name("LieuLigne", i) + "_Nom") == "Rendu à la vente");
    check(refund, "la fiche du quartier général dit ce que rend sa vente");

    // Entrer : la demeure pour une maison, les montures pour un enclos.
    v.show(house); v.act(Act::Accept); r = v.requests();
    check(r.size() == 1 && r[0].verb == "ouvrir_ecran" && r[0].args == std::vector<std::string>({"Demeure", house}), "entrer chez soi");
    v.show(pen); v.act(Act::Accept); r = v.requests();
    check(r.size() == 1 && r[0].args == std::vector<std::string>({"Montures", pen}), "voir les animaux");

    // Pièces et tailles, au clavier : la première chose à acheter porte son prix.
    auto buy_lot = [&](const std::string& id, const std::string& verb, size_t args) {
        v.show(id);
        v.act(Act::Right); check(v.focus().on("Action"), "à droite, les gestes du lieu");
        v.act(Act::Up); check(v.focus().on("Piece"), "au-dessus, ses pièces et ses tailles");
        int found = 0;
        for (int i = 0; i < Estates::kLots; ++i) {
            const std::string w = Focus::name("Piece", i);
            if (!on(v, w) || !on(v, w + "_Bouton")) continue;
            v.act(Act::Home); while (v.focus().zone("Piece").at < i) v.act(Act::Down);
            verify(v, sheet, "pièce ou taille de " + id);
            v.act(Act::Accept);
            const std::string price = text(v, w + "_Bouton_Texte");
            check(v.dialog().open && has(price, "\u00A0or") && has(v.dialog().text, " pour " + price), "le prix de la question est celui du bouton : " + v.dialog().text);
            v.act(Act::Accept);
            const auto asked = v.requests();
            check(asked.size() == 1 && asked[0].verb == verb && asked[0].args.size() == args && asked[0].args[0] == id, "demande " + verb);
            ++found;
        }
        return found;
    };
    {
        Json rows = away["domaines"];                            // l'enclos part de sa plus petite taille, quelle que soit celle de la partie d'essai
        for (auto& h : rows.items) if (h["id"].str() == pen) h.set("offre", value("\"pen_small\""));
        away.set("domaines", rows);
    }
    v.feed("etat", away);
    check(buy_lot(house, "estate.room", 2) == 2, "les deux pièces à ajouter de la maison");
    check(buy_lot(pen, "estate.upgrade", 1) == 1, "seule la taille suivante de l'enclos s'achète");
    // Agrandir : la même demande ne part pas deux fois, et le prix est relu avant de partir.
    v.act(Act::Accept); v.act(Act::Accept);
    check(v.requests().empty() && text(v, "Avis") == spaced(kWait), "agrandir deux fois de suite : " + text(v, "Avis"));
    v.answer("estate.upgrade", false, "");
    v.act(Act::Accept);
    check(v.dialog().open && v.dialog().tag == "agrandir", "la question d'agrandissement");
    {
        Json grown = away, rows = grown["domaines"];
        for (auto& h : rows.items) if (h["id"].str() == pen) h.set("offre", value("\"pen_medium\""));
        grown.set("domaines", rows);
        check(v.feed("etat", grown), "l'enclos a grandi pendant la question");
        v.act(Act::Accept);
        const Json& next = *find(book["offres"], "id", "pen_large");
        check(v.requests().empty() && has(text(v, "Avis"), "Le prix a changé") && has(text(v, "Avis"), number(whole(next["prix"])) + "\u00A0or"), "agrandir à un autre prix ne part pas : " + text(v, "Avis"));
        v.feed("etat", away);
    }
    as("founder", away);
    std::string camp;
    for (auto& h : start["domaines"].items) if (h["terrain"].str() == hall) camp = h["id"].str();
    check(buy_lot(camp, "estate.upgrade", 1) == 1, "le campement devient un hall");
    v.act(Act::Left); check(v.focus().on("Terrain") && v.held() && v.held()->id == camp, "à gauche, on retrouve le même lieu");

    // Qui entre : les quatre choix, puis la liste d'amis.
    v.feed("etat", start);
    v.show(house);
    v.act(Act::Alt1);
    check(on(v, "PageVisites") && !on(v, "PageLieu"), "Alt1 ouvre « Qui entre »");
    verify(v, sheet, "qui entre");
    v.act(Act::Down);
    check(v.focus().on("Acces", 0), "sous le volet, les quatre choix");
    int doors = 0;
    for (int i = 0; i < Estates::kAccess; ++i) {
        v.act(Act::Accept);
        for (auto& q : v.requests()) { ++doors; check(q.verb == "estate.access" && q.args.size() == 2 && q.args[0] == house, "ouvrir sa porte"); }
        v.act(Act::Right);
    }
    check(doors == Estates::kAccess - 1, "le choix déjà fait n'est pas redemandé");
    v.act(Act::Down);
    check(v.focus().on("Ami", 0) && text(v, "Ami_00_Nom") == (*home)["amis"].items[0].str() && text(v, "Ami_00_Geste") == "Retirer", "les amis d'abord");
    v.act(Act::Accept);
    check(v.dialog().open && has(v.dialog().text, (*home)["amis"].items[0].str()), "retirer quelqu'un se confirme");
    v.act(Act::Accept); r = v.requests();
    check(r.size() == 1 && r[0].verb == "estate.friend" && r[0].args == std::vector<std::string>({house, "c:" + (*home)["amis"].items[0].str(), "false"}), "retirer un ami");
    v.answer("estate.friend", true, "");
    v.act(Act::Down); v.act(Act::Accept); r = v.requests();
    check(r.size() == 1 && r[0].args[2] == "true", "à la manette, on ajoute quelqu'un de sa guilde sans rien écrire");
    v.answer("estate.friend", false, "");
    v.act(Act::Alt2);
    check(v.editing() == "Nom", "Alt2 donne la main au champ");
    v.type("Nom", "  Zoé des Falaises ");
    check(v.focus().on("Ami", 0) && text(v, "Ami_00_Nom") == "Zoé des Falaises", "le nom écrit est proposé en tête");
    verify(v, sheet, "nom écrit");
    v.act(Act::Accept); r = v.requests();
    check(r.size() == 1 && r[0].args == std::vector<std::string>({house, "c:Zoé des Falaises", "true"}), "ajouter un nom écrit");
    v.answer("estate.friend", true, "");
    check(text(v, "Nom").empty(), "le champ se vide quand le serveur accepte");
    v.type("Nom", "tar");
    check(text(v, "Ami_00_Nom") == "tar" && text(v, "Ami_01_Nom") == "Taro", "un début de nom propose aussi les connaissances");
    v.type("Nom", start["nom"].str());
    check(!on(v, "Ami_00") && on(v, "Amis_Vide"), "on ne s'ajoute pas soi-même");
    v.act(Act::Back); check(text(v, "Nom").empty() && !v.closing(), "Échap efface d'abord le nom");
    {
        Json full = start, rows = full["domaines"], names = value("[]");
        for (int i = 0; i < int(rules["amis"].num()); ++i) { Json n; n.kind = Json::String; n.text = "Ami" + std::to_string(i); names.items.push_back(n); }
        for (auto& h : rows.items) if (h["id"].str() == house) h.set("amis", names);
        full.set("domaines", rows);
        check(v.feed("etat", full), "cent amis se lisent");
        v.act(Act::Alt2); v.type("Nom", "Zoé"); v.act(Act::Accept);
        check(v.requests().empty() && text(v, "Avis") == "Ta liste est pleine", "liste pleine : refus expliqué");
        v.act(Act::Back); v.act(Act::Alt2); v.act(Act::End);
        check(on(v, "RailAmis"), "une longue liste défile");
        verify(v, sheet, "liste pleine");
    }

    // Une seule personne par appui : la liste garde son ordre, un second appui vise encore la même et pose une question.
    auto friends = [&](const std::vector<std::string>& names) {
        Json s = start, rows = s["domaines"], list = value("[]");
        for (auto& n : names) list.items.push_back(value("\"" + n + "\""));
        for (auto& h : rows.items) if (h["id"].str() == house) h.set("amis", list);
        s.set("domaines", rows);
        check(v.feed("etat", s), "amis changés");
    };
    auto visit = [&] { friends({"Séléné"}); v.show(house); if (!on(v, "PageVisites")) v.act(Act::Alt1); v.type("Nom", ""); v.requests(); };
    auto wanted = [&] { const auto q = v.requests(); return q.size() == 1 && q[0].args.size() == 3 ? q[0].args[1].substr(2) + (q[0].args[2] == "true" ? "+" : "-") : std::to_string(q.size()) + " demandes"; };
    visit();
    v.act(Act::Down); v.act(Act::Down);
    const std::string third = text(v, "Ami_02_Nom");
    v.act(Act::Accept);
    check(wanted() == third + "+", "la troisième personne est demandée");
    v.act(Act::Accept);
    check(v.requests().empty() && text(v, "Avis") == spaced(kWait), "avant la réponse, rien ne repart");
    friends({"Séléné", third});                                   // l'état arrive avant la réponse
    check(text(v, "Ami_02_Nom") == third && text(v, "Ami_02_Geste") == "Retirer", "elle garde sa place, amie à présent");
    v.answer("estate.friend", true, "");
    v.act(Act::Accept);
    check(v.dialog().open && has(v.dialog().text, third) && v.requests().empty(), "un second appui la vise encore : " + v.dialog().text);
    verify(v, sheet, "liste gardée");
    v.act(Act::Back);
    visit();
    const std::string fourth = text(v, "Ami_03_Nom");
    v.mouse(Mouse::Click, "Ami_03");
    check(wanted() == fourth + "+", "un clic ajoute");
    v.answer("estate.friend", true, "");                          // la réponse arrive avant l'état
    v.mouse(Mouse::Click, "Ami_03");
    check(v.requests().empty() && v.dialog().open && has(v.dialog().text, fourth), "un second clic aussi vise la même personne");
    v.act(Act::Back);
    friends({"Séléné", fourth});
    check(text(v, "Ami_03_Nom") == fourth, "l'état confirme sans rien déplacer");
    v.act(Act::Alt1); v.act(Act::Alt1);
    check(text(v, "Ami_00_Nom") == fourth || text(v, "Ami_01_Nom") == fourth, "le volet rouvert remet les amis en tête");

    // Le champ : vidé après la réponse, filtre compris, mais jamais quand on y a écrit autre chose entre-temps.
    visit();
    v.type("Nom", "tar"); v.act(Act::Down); v.act(Act::Accept);
    check(wanted() == "Taro+", "un début de nom suffit pour ajouter une connaissance");
    v.type("Nom", "bas");
    v.answer("estate.friend", true, "");
    check(text(v, "Nom") == "bas", "le nom commencé depuis reste écrit : " + text(v, "Nom"));
    v.act(Act::Down); v.act(Act::Accept);
    check(wanted() == "Basile+", "ajouter Basile par le filtre");
    v.answer("estate.friend", true, "");
    check(text(v, "Nom").empty() && text(v, "Ami_01_Nom") == "Basile" && v.focus().on("Ami", 1), "le filtre s'efface et Basile reste sous la main");
    v.type("Nom", "Zoé"); v.act(Act::Accept);
    check(wanted() == "Zoé+", "un nom inconnu s'ajoute");
    v.answer("estate.friend", true, "");
    check(text(v, "Nom").empty() && text(v, "Ami_00_Nom") == "Zoé" && text(v, "Ami_00_Geste") == "Retirer", "le nouveau nom prend la case où il était écrit : " + text(v, "Ami_00_Nom"));
    v.type("Nom", "Rose"); v.act(Act::Accept); v.requests();
    v.answer("estate.friend", false, "Personnage inconnu");
    check(text(v, "Nom") == "Rose", "après un refus, le nom reste à corriger");
    v.away(); v.opened();
    check(text(v, "Nom").empty(), "un écran rouvert n'a plus de nom commencé");

    // La sélection se voit partout : chaque groupe, au clavier seul, sur un lieu à soi puis sur un terrain qu'on ne peut pas acheter.
    std::set<std::string> lit;
    auto walk = [&](std::initializer_list<Act> path) { for (Act a : path) { v.act(a); if (!v.dialog().open) { check(seen(v), "sélection visible sur " + v.focus().current()); lit.insert(v.focus().current()); } } };
    v.feed("etat", start);
    v.show(house);
    if (on(v, "PageVisites")) v.act(Act::Alt1);
    v.show(house);
    walk({Act::Left, Act::Right, Act::Right, Act::Right, Act::Up, Act::Up, Act::Up, Act::Up, Act::Right, Act::Down, Act::Right, Act::Right, Act::Right, Act::Down, Act::Down, Act::Down});
    v.show("plot_ostrelle_house_01");
    walk({Act::Right});
    check(style(v, "Achat_00_Fond") == "EteintVif" && lit.size() == 8, "les huit groupes ont été vus : " + std::to_string(lit.size()));

    // Après un achat accepté, le même terrain reste choisi et l'écran dit ce qui a changé.
    for (int i = 0; i < 32; ++i) v.answer("estate.buy", false, "");   // les achats demandés plus haut ont eu leur réponse
    v.feed("etat", away);
    v.show("plot_ostrelle_house_01");
    v.act(Act::Accept); v.act(Act::Accept); v.requests();
    Json after = away, rows = after["domaines"];
    rows.items.push_back(value("{\"id\":\"e900\",\"terrain\":\"plot_ostrelle_house_01\",\"offre\":\"wagon\",\"guilde\":false,\"paye\":420,\"acces\":\"private\",\"amis\":[],\"pieces\":[\"main\"],\"meubles\":0,\"animaux\":0,\"places\":0,\"objets\":0}"));
    after.set("domaines", rows);
    v.feed("etat", after);
    v.answer("estate.buy", true, "");
    check(v.held() && v.held()->id == "e900" && has(text(v, "Avis"), "tu es chez toi"), "le lieu acheté est choisi : " + text(v, "Avis"));
    verify(v, sheet, "après un achat");
    v.answer("estate.buy", false, "Or insuffisant");
    check(text(v, "Avis") == "Or insuffisant", "la raison du serveur est affichée telle quelle");
    v.show("plot_ostrelle_house_02");
    check(has(v.refusal(), "déjà une maison à Ostrelle"), "une maison par ville : " + v.refusal());

    // Toutes les maisons possédées : la limite est dite avant d'essayer.
    {
        Json rich = away, all = value("[]");
        std::set<std::string> done;
        int n = 0;
        for (auto& p : book["terrains"].items) {
            const Json& o = *find(book["offres"], "id", p["offre"].str());
            if (o["sorte"].str() != "house" || o["id"].str() == "nook" || !done.insert(p["ville"].str()).second) continue;
            all.items.push_back(value("{\"id\":\"m" + std::to_string(n++) + "\",\"terrain\":\"" + p["id"].str() + "\",\"offre\":\"" + o["id"].str() + "\",\"guilde\":false,\"paye\":1,\"acces\":\"public\",\"amis\":[],\"pieces\":[\"main\"],\"meubles\":0,\"animaux\":0,\"places\":0,\"objets\":0}"));
        }
        rich.set("domaines", all);
        check(v.feed("etat", rich) && n == int(rules["au_plus"]["house"].num()), "une maison dans chaque ville");
        v.show("plot_ostrelle_house_02");
        check(!v.refusal().empty(), "plus aucune maison à acheter");
        verify(v, sheet, "toutes les maisons");
        for (int i = 0; i < n; ++i) rich = away;
    }

    std::mt19937 dice(c.seed);
    v.feed("etat", start);
    const std::vector<Json> states = {start, away, poor, after};
    v.device(Device::Keyboard);
    shake(v, c, dice, 1800, "domaines au hasard", {"", "Taro", "Zoé", "é", "  ", "zz zz zz zz zz zz zz zz zz zz zz zz zz zz zz zz zz"}, [&] {
        check(on(v, "Liste_Vide") == (v.listed() == 0), "une liste vide le dit");
        check(!v.plot() || on(v, v.held() ? "Action_00" : "Achat_00"), "un lieu choisi a toujours un geste");
        if (v.dialog().open && v.dialog().tag == "acheter") check(v.dialog().text.find("or") != std::string::npos || has(v.dialog().text, "gratuit"), "toute question d'achat parle du prix");
        if (dice() % 30 == 0) check(v.feed("etat", states[dice() % states.size()]), "l'état change à tout moment");
    });
}

}  // namespace aelyra::ui::test
