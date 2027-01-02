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
const std::string kFace = "Achat_00_Fond";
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
                    const std::string id = v.plot()->id, price = std::to_string(v.price());
                    v.act(Act::Accept);
                    const auto r = v.requests();
                    check(r.size() == 1 && r[0].verb == "estate.buy" && r[0].args == std::vector<std::string>({id, price}), "demande d'achat de " + id + ", au prix lu");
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
    auto pays = [](const Json& r, long long price) { return r["batir"].truthy() && r["retire"].truthy() && (r["par_jour"].kind == Json::Null || whole(r["par_jour"]) >= price); };   // à elle seule, en un jour
    for (auto& r : rules["rangs"].items) {
        as(r["id"].str().c_str(), start);
        v.show(common);
        check(v.refusal().empty() == pays(r, v.price()), "acheter pour la guilde, rang " + r["nom"].str() + " : " + v.refusal());
        v.act(Act::Accept);
        check(v.dialog().open == pays(r, v.price()), "question ou raison selon le rang");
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
    auto sent = v.requests();
    check(sent.size() == 1 && sent[0].verb == "estate.sell" && sent[0].args[0] == house, "vendre après confirmation");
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
    v.show(house); v.act(Act::Accept); sent = v.requests();
    check(sent.size() == 1 && sent[0].verb == "ouvrir_ecran" && sent[0].args == std::vector<std::string>({"Demeure", house}), "entrer chez soi");
    v.show(pen); v.act(Act::Accept); sent = v.requests();
    check(sent.size() == 1 && sent[0].args == std::vector<std::string>({"Montures", pen}), "voir les animaux");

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
            if (verb == "estate.upgrade") check(asked[0].args[1] == std::to_string(whole((*find(book["offres"], "suite_de", v.held()->offer))["prix"])), "le prix lu part avec la demande");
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
    check(buy_lot(pen, "estate.upgrade", 2) == 1, "seule la taille suivante de l'enclos s'achète");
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
    check(buy_lot(camp, "estate.upgrade", 2) == 1, "le campement devient un hall");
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
    v.act(Act::Accept); sent = v.requests();
    check(sent.size() == 1 && sent[0].verb == "estate.friend" && sent[0].args == std::vector<std::string>({house, "c:" + (*home)["amis"].items[0].str(), "false"}), "retirer un ami");
    v.answer("estate.friend", true, "");
    v.act(Act::Down); v.act(Act::Accept); sent = v.requests();
    check(sent.size() == 1 && sent[0].args[2] == "true", "à la manette, on ajoute quelqu'un de sa guilde sans rien écrire");
    v.answer("estate.friend", false, "");
    v.act(Act::Alt2);
    check(v.editing() == "Nom", "Alt2 donne la main au champ");
    v.type("Nom", "  Zoé des Falaises ");
    check(v.focus().on("Ami", 0) && text(v, "Ami_00_Nom") == "Zoé des Falaises", "le nom écrit est proposé en tête");
    verify(v, sheet, "nom écrit");
    v.act(Act::Accept); sent = v.requests();
    check(sent.size() == 1 && sent[0].args == std::vector<std::string>({house, "c:Zoé des Falaises", "true"}), "ajouter un nom écrit");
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
    check(wanted() == "Bastorin+", "ajouter Bastorin par le filtre");
    v.answer("estate.friend", true, "");
    check(text(v, "Nom").empty() && text(v, "Ami_01_Nom") == "Bastorin" && v.focus().on("Ami", 1), "le filtre s'efface et Bastorin reste sous la main");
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
    Json after = away, owned = after["domaines"];
    owned.items.push_back(value("{\"id\":\"e900\",\"terrain\":\"plot_ostrelle_house_01\",\"offre\":\"wagon\",\"guilde\":false,\"paye\":420,\"acces\":\"private\",\"amis\":[],\"pieces\":[\"main\"],\"meubles\":0,\"animaux\":0,\"places\":0,\"objets\":0,\"neufs\":0,\"finitions\":0}"));
    after.set("domaines", owned);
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

    // Épreuves jouées par le serveur de référence : même prix, même raison et même reste de la limite, avant de rien demander.
    const std::map<std::string, std::string> words = {
        {"Rends-toi d’abord dans cette ville", "Rends-toi d’abord à "}, {"Tu as déjà une maison dans cette ville", "Tu as déjà une maison à "}, {"Tu possèdes déjà ce type de domaine", "déjà "},
        {"Ton rang ne le permet pas", "Ton rang ne le permet pas"}, {"Tu n’as pas ce droit ici", "Ton rang ne le permet pas"}, {"Ton rang ne permet pas de dépenser le trésor", "Ton rang ne permet pas de dépenser le trésor"},
        {"Limite de retrait du jour atteinte", "imite d"}, {"Or insuffisant", " manque "}};
    auto set_rank = [&](const std::string& id, const std::function<void(Json&)>& change) {
        Json b = book, r = b["regles"], ranks = r["rangs"];
        for (auto& k : ranks.items) if (k["id"].str() == id) change(k);
        r.set("rangs", ranks); b.set("regles", r);
        return b;
    };
    int trial = 0;
    for (auto& t : c.data["epreuves"].items) {
        const std::string name = "épreuve " + std::to_string(trial++) + ", " + t["verbe"].str() + " " + t["lieu"].str() + " : ", then = t["ensuite"].str();
        std::string raison = t["raison"].str();
        const Json b = set_rank(t["rang"].str(), [&](Json& k) { for (const char* part : {"batir", "retire", "par_jour"}) k.set(part, t[part]); });
        Json s = start, g = s["guilde"], held = value("[]");
        g.set("rang", t["rang"]); g.set("or", t["tresor"]); g.set("depense", t["depense"]);
        for (auto& e : t["lieux"].items) {
            Json h = start["domaines"].items[0];
            h.set("id", e.items[0]); h.set("terrain", e.items[1]); h.set("offre", e.items[2]); h.set("guilde", e.items[3]); h.set("pieces", value("[]"));
            held.items.push_back(h);
        }
        s.set("guilde", g); s.set("or", t["or"]); s.set("ville", t["ville"]); s.set("domaines", held);
        v.clock(whole(t["heure"]));
        check(v.feed("registre", b) && v.feed("etat", s) && v.show(t["lieu"].str()), name + "lisible");
        if (on(v, "PageVisites")) { v.act(Act::Alt1); v.show(t["lieu"].str()); }
        const bool grow = t["verbe"].str() == "estate.upgrade";
        long long price = v.price();
        std::string label = "Achat_00_Texte";
        if (grow) {
            price = whole((*find(book["offres"], "suite_de", v.held()->offer))["prix"]);
            v.act(Act::Right); v.act(Act::Up); v.act(Act::Home);
            for (int i = 0; i < Estates::kLots; ++i) { const std::string w = Focus::name("Piece", v.focus().zone("Piece").at) + "_Bouton"; if (on(v, w) && text(v, w + "_Texte") == number(price) + "\u00A0or") { label = w + "_Texte"; break; } v.act(Act::Down); }
        } else v.act(Act::Right);
        const std::string shown = price ? number(price) + "\u00A0or" : "gratuit";
        check(has(text(v, label), shown), name + "le prix est sur le bouton");
        v.act(Act::Accept);
        const std::string why = v.dialog().open ? "" : text(v, "Avis");
        // Un voyage qui ne servirait à rien n'est pas conseillé : la raison du serveur une fois sur place est dite tout de suite.
        if (has(then, "déjà") || has(then, "rang") || (has(then, "Limite") && whole(t["par_jour"]) < price)) raison = then;
        if (!raison.empty()) {
            check(!v.dialog().open && v.requests().empty() && has(why, words.at(raison)), name + "« " + raison + " » attendu, « " + why + " » lu");
            check(style(v, label.substr(0, label.size() - 5) + "Fond") == "EteintVif" && on(v, "Lieu_Alerte"), name + "bouton éteint et raison écrite");
            if (has(raison, "Limite")) check(whole(t["par_jour"]) < price ? has(why, "Ta limite du jour est de " + number(whole(t["par_jour"]))) : has(why, "jusqu’à demain"), name + "demain n'est promis que s'il suffit : " + why);
            if (has(raison, "rang") || has(raison, "droit") || has(why, "Ta limite")) {   // qui, seul, pourrait payer cela en un jour
                std::string who;
                for (auto& one : b["regles"]["rangs"].items) if (pays(one, price)) who += (who.empty() ? "" : " ou ") + one["nom"].str();
                check(who.empty() ? !has(why, "faut être") : has(why, "l faut être " + who), name + "qui peut payer : " + who + ", « " + why + " » lu");
            }
            continue;
        }
        check(why.empty() && v.dialog().open && whole(t["prix"]) == price && has(v.dialog().text, shown), name + "accepté par le serveur, « " + why + " » lu");
        const std::string note = on(v, "Dialogue_Note") ? text(v, "Dialogue_Note") : "";
        const bool ours = has(v.dialog().text, "trésor de la guilde") || (v.held() && v.held()->guild);
        if (ours) check(t["reste"].kind != Json::Null ? has(note, "restera " + number(whole(t["reste"])) + "\u00A0or de ta limite du jour") : !has(note, "limite"), name + "reste de la limite : " + note);
        v.act(Act::Accept);
        sent = v.requests();
        check(sent.size() == 1 && sent[0].verb == t["verbe"].str() && sent[0].args == std::vector<std::string>({t["lieu"].str(), std::to_string(whole(t["prix"]))}), name + "le prix du serveur est celui de la demande");
        v.answer(t["verbe"].str(), false, "");
    }
    check(trial >= 300, "les épreuves ont été jouées : " + std::to_string(trial));

    // La limite du jour, commune aux retraits et aux travaux : la question dit ce qui restera, le bouton s'éteint quand elle ne suffit plus, et se rallume à minuit.
    const long long day = 50;
    const Json wide = set_rank("officer", [](Json& k) { k.set("par_jour", value("1000")); });
    auto spent = [&](const std::string& out) { Json s = start, g = s["guilde"]; g.set("rang", value("\"officer\"")); g.set("depense", out.empty() ? Json() : value(out)); s.set("guilde", g); check(v.feed("etat", s), "dépense lisible : " + out); v.show(common); };
    v.clock(day * 86400 + 80000);
    v.feed("registre", wide);
    spent("[50,100,80]");
    check(v.refusal().empty() && !on(v, "Lieu_Alerte"), "120 de reste après 700");
    v.act(Act::Accept);
    check(text(v, "Dialogue_Note") == "Il restera 120\u00A0or de ta limite du jour, 7\u202F315 au trésor.", "la question dit la limite : " + text(v, "Dialogue_Note"));
    verify(v, sheet, "question avec limite");
    v.act(Act::Back);
    spent("[50,300,100]");
    check(text(v, "Lieu_Alerte") == spaced("Limite de retrait du jour atteinte : il te reste 600\u00A0or jusqu’à demain"), "limite entamée : " + text(v, "Lieu_Alerte"));
    v.act(Act::Accept);
    check(!v.dialog().open && v.requests().empty() && style(v, kFace) == "Eteint", "rien n'est demandé au-delà de la limite");
    v.clock((day + 1) * 86400 - 1);
    check(style(v, kFace) == "Eteint", "toujours éteint à la dernière seconde du jour");
    v.clock((day + 1) * 86400);
    check(style(v, kFace) == "Normal" && !on(v, "Lieu_Alerte") && v.refusal().empty(), "la limite repart à minuit, sans autre geste");
    // Donnée absente : l'écran ne devine pas, il demande.
    v.clock(day * 86400);
    spent("");
    v.act(Act::Accept);
    check(v.dialog().open && !has(text(v, "Dialogue_Note"), "limite"), "dépense du jour inconnue : l'achat reste possible, sans promettre de reste");
    v.act(Act::Accept);
    check(v.requests().size() == 1, "la demande part, le serveur juge");
    v.answer("estate.buy", false, "Limite de retrait du jour atteinte");
    check(text(v, "Avis") == "Limite de retrait du jour atteinte", "sa raison est montrée telle quelle");
    v.feed("registre", set_rank("officer", [](Json& k) { k.set("retire", Json()); k.set("par_jour", Json()); }));
    spent("[50,300,100]");
    check(v.refusal().empty(), "droits du trésor inconnus : rien n'est interdit d'avance");
    for (const char* bad : {"[50,1]", "[50,-1,0]", "{}", "\"hier\""}) { Json s = start, g = s["guilde"]; g.set("depense", value(bad)); s.set("guilde", g); check(!v.feed("etat", s), std::string("dépense illisible refusée : ") + bad); }
    v.feed("registre", book);
    v.clock(0);

    // Le prix change au serveur : la personne garde sa fiche, et lit le nouveau prix, que l'état arrive avant ou après la réponse.
    const std::string quay = "plot_ostrelle_house_01";
    Json dearer = away, more = dearer["domaines"];
    more.items.push_back(*home);
    more.items.back().set("id", value("\"e901\"")); more.items.back().set("terrain", value("\"plot_cindre_house_01\"")); more.items.back().set("offre", value("\"chimney\"")); more.items.back().set("pieces", value("[]"));
    dearer.set("domaines", more);
    const std::string thrice = number(base * whole(rules["maisons"].items[2])) + "\u00A0or";
    for (int i = 0; i < 40; ++i) v.answer("estate.buy", false, "");   // les achats demandés plus haut, restés sans réponse
    for (const bool early : {false, true}) {
        v.feed("etat", away);
        v.show(quay);
        v.act(Act::Accept); v.act(Act::Accept);
        sent = v.requests();
        check(sent.size() == 1 && sent[0].args == std::vector<std::string>({quay, std::to_string(twice)}), "le prix lu part avec l'achat");
        if (early) v.feed("etat", dearer);
        v.answer("estate.buy", false, "Le prix a changé");
        check(text(v, "Avis") == spaced(early ? "Le prix a changé : " + thrice + " à présent. Rien n’a été payé." : "Le prix a changé. Rien n’a été payé."), "prix changé : " + text(v, "Avis"));
        if (!early) v.feed("etat", dearer);
        check(v.plot() && v.plot()->id == quay && v.focus().on("Terrain") && has(text(v, "Achat_00_Texte"), thrice), "même fiche, nouveau prix : " + text(v, "Achat_00_Texte"));
        verify(v, sheet, "prix changé");
    }
    {
        Json b = book, offers = b["offres"];
        for (auto& o : offers.items) if (o["id"].str() == "wagon") o.set("prix", value("999"));
        b.set("offres", offers);
        v.feed("etat", away);
        v.show(quay);
        const int rows = v.listed();
        check(v.feed("registre", b) && v.plot() && v.plot()->id == quay && v.listed() == rows && has(text(v, "Achat_00_Texte"), number(999 * whole(rules["maisons"].items[1]))), "un registre plus récent change le prix, pas la fiche ouverte");
        v.show(house);
        check(v.feed("registre", book) && v.held() && v.held()->id == house, "un lieu à soi reste choisi aussi");
    }

    // Vendre un enclos ou des murs payés : ce qui revient et ce qui se perd sont comptés avant de confirmer.
    auto question = [&](const std::string& id, std::initializer_list<std::pair<const char*, int>> parts, bool ours = false) {   // rend ce que dit la question, note comprise
        if (v.dialog().open) v.act(Act::Back);
        Json s = start, rows = s["domaines"], g = s["guilde"];
        g.set("rang", value("\"founder\"")); s.set("guilde", g);
        for (auto& h : rows.items) if (h["id"].str() == id) { for (auto& [part, n] : parts) h.set(part, n < 0 ? Json() : value(std::to_string(n))); if (ours) h.set("guilde", value("true")); }
        s.set("domaines", rows);
        check(v.feed("etat", s), "lieu à vendre");
        v.show(id);
        v.act(Act::Alt3);
        verify(v, sheet, "vente de " + id);
        return v.dialog().open ? v.dialog().text + (on(v, "Dialogue_Note") ? " | " + text(v, "Dialogue_Note") : "") : "";
    };
    struct Sale { int objects, fresh; bool ours; const char *back, *lost; };
    for (const Sale& x : {Sale{0, 0, false, "", ""}, {1, 1, false, "1\u00A0objet d’enclos encore neuf va dans ton sac.", ""}, {2, 2, false, "2\u00A0objets d’enclos encore neufs vont dans ton sac.", ""},
                          {1, 0, false, "", "1\u00A0objet d’enclos déjà utilisé est perdu."}, {2, 0, false, "", "2\u00A0objets d’enclos déjà utilisés sont perdus."},
                          {2, 1, false, "1\u00A0objet d’enclos encore neuf va dans ton sac.", "1\u00A0objet d’enclos déjà utilisé est perdu."},
                          {6, 2, true, "2\u00A0objets d’enclos encore neufs vont au coffre de la guilde.", "4\u00A0objets d’enclos déjà utilisés sont perdus."},
                          {2, -1, false, "", "Les objets d’enclos qui ont déjà servi sont perdus."}}) {
        const std::string said = question(pen, {{"animaux", 0}, {"places", 0}, {"objets", x.objects}, {"neufs", x.fresh}, {"finitions", 0}}, x.ours), lost = x.lost;
        check(*x.back ? has(said, x.back) : !has(said, "neuf"), "objets rendus : " + said);
        check(lost.empty() ? !has(said, "perdu") : has(said, " | " + lost), "objets perdus : " + said);
    }
    question(pen, {{"animaux", 0}, {"objets", 2}, {"neufs", 2}});
    {
        Json s = start, rows = s["domaines"];
        for (auto& h : rows.items) if (h["id"].str() == pen) { h.set("animaux", value("0")); h.set("objets", value("2")); h.set("neufs", value("1")); }
        s.set("domaines", rows);
        v.feed("etat", s);
        v.act(Act::Right); v.act(Act::Accept);
        check(v.requests().empty() && has(text(v, "Avis"), "Ce lieu a changé"), "une perte jamais annoncée n'est jamais demandée : " + text(v, "Avis"));
    }
    for (auto& [n, lost] : std::vector<std::pair<int, std::string>>{{3, "3\u00A0finitions de murs et de sols sont perdues."}, {1, "1\u00A0finition de mur ou de sol est perdue."}, {-1, "Les finitions de murs et de sols sont perdues."}, {0, ""}}) {
        const std::string said = question(house, {{"finitions", n}});
        check(lost.empty() ? !has(said, "perdu") : has(said, " | " + lost), "murs et sols perdus : " + said);
        if (n > 0) check(has(question(left, {{"finitions", n}}), lost), "aussi pour le quartier général : " + v.dialog().text);
    }
    check(question(pen, {{"animaux", 1}}).empty() && has(text(v, "Avis"), "Déplace d’abord l’animal"), "un enclos occupé ne se vend pas");
    { Json s = start, rows = s["domaines"]; for (auto& h : rows.items) if (h["id"].str() == pen) h.set("neufs", value(std::to_string(int(h["objets"].num()) + 1))); s.set("domaines", rows); check(!v.feed("etat", s), "plus d'objets neufs que d'objets : état refusé"); }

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
