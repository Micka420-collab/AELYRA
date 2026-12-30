#include <algorithm>

#include "../estates.h"
#include "kit.h"

namespace aelyra::ui::test {

namespace {

bool has(const std::string& text, const std::string& part) { return text.find(part) != std::string::npos; }
long long whole(const Json& j) { return static_cast<long long>(j.num()); }
const Json* find(const Json& rows, const char* key, const std::string& id) {
    for (auto& r : rows.items) if (r[key].str() == id) return &r;
    return nullptr;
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
    std::set<std::string> seen;
    for (size_t t = 1; t <= book["villes"].items.size(); ++t) {
        v.act(Act::NextTab);
        const Json& town = book["villes"].items[t - 1];
        verify(v, sheet, "ville " + town["nom"].str());
        check(text(v, "Cite_Nom") == town["nom"].str() && (town["libre"].truthy() || text(v, "Cite_Trait") == town["trait"].str()), "le caractère de la ville se lit : " + town["nom"].str());
        check(on(v, "Specialite_00") == !town["specialites"].items.empty(), "spécialités de " + town["nom"].str());
        v.act(Act::Home);
        for (int i = 0; i < v.listed(); ++i) {
            check(v.focus().on("Terrain", i) && v.plot() && v.plot()->town == town["id"].str(), "terrain suivant, dans sa ville");
            const Json* p = find(book["terrains"], "id", v.plot()->id);
            const Json* o = find(book["offres"], "id", v.held() ? v.held()->offer : (*p)["offre"].str());
            verify(v, sheet, "fiche de " + v.plot()->id);
            seen.insert(v.plot()->id);
            const std::string row = Focus::name("Terrain", i - v.focus().zone("Terrain").top);
            check(text(v, row + "_Nom") == (*o)["nom"].str() && text(v, "Lieu_Nom") == (*o)["nom"].str(), "nom du lieu " + v.plot()->id);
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
    check(seen.size() == book["terrains"].items.size(), "les 37 terrains s'atteignent au clavier : " + std::to_string(seen.size()));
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
            check(v.dialog().open && has(text(v, w + "_Bouton_Texte"), "or") && has(v.dialog().text, text(v, w + "_Bouton_Texte").substr(text(v, w + "_Bouton_Texte").find(", ") + 2)), "le prix de la question est celui du bouton : " + v.dialog().text);
            v.act(Act::Accept);
            const auto asked = v.requests();
            check(asked.size() == 1 && asked[0].verb == verb && asked[0].args.size() == args && asked[0].args[0] == id, "demande " + verb);
            ++found;
        }
        return found;
    };
    v.feed("etat", away);
    check(buy_lot(house, "estate.room", 2) == 2, "les deux pièces à ajouter de la maison");
    check(buy_lot(pen, "estate.upgrade", 1) == 1, "seule la taille suivante de l'enclos s'achète");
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
    shake(v, c, dice, 1800, "domaines au hasard", {"", "Taro", "Zoé", "é", "  ", "zz zz zz zz zz zz zz zz zz zz zz zz zz zz zz zz zz"}, [&] {
        check(on(v, "Liste_Vide") == (v.listed() == 0), "une liste vide le dit");
        check(!v.plot() || on(v, v.held() ? "Action_00" : "Achat_00"), "un lieu choisi a toujours un geste");
        if (v.dialog().open && v.dialog().tag == "acheter") check(v.dialog().text.find("or") != std::string::npos || has(v.dialog().text, "gratuit"), "toute question d'achat parle du prix");
        if (dice() % 30 == 0) check(v.feed("etat", states[dice() % states.size()]), "l'état change à tout moment");
    });
}

}  // namespace aelyra::ui::test
