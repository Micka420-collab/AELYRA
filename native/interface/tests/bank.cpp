#include "../bank.h"

#include <algorithm>
#include <cmath>

#include "kit.h"

namespace aelyra::ui::test {

namespace {

using Args = std::vector<std::string>;
long long whole(const Json& v) { return static_cast<long long>(v.num()); }

// Une seule demande, avec ce verbe et ces arguments.
void asked(Bank& v, const std::string& verb, const Args& args, const std::string& what) {
    const auto r = v.requests();
    std::string got;
    for (auto& x : r) { got += " " + x.verb; for (auto& a : x.args) got += " " + a; }
    check(r.size() == 1 && r[0].verb == verb && r[0].args == args, what + " : reçu" + (got.empty() ? " rien" : got));
}
void nothing(Bank& v, const std::string& what) { check(v.requests().empty(), what + " : aucune demande"); }
bool has(const std::string& text, const std::string& part) { return text.find(part) != std::string::npos; }
std::string image(Screen& s, const std::string& widget) { const Change* c = s.view().find(widget, Prop::Image); return c ? c->text : ""; }

Coffer box(const std::string& id, Coffer::Owner owner, Right right, int stacks, std::map<std::string, long long> content = {}) {
    Coffer c;
    c.id = id; c.name = "Coffre " + id; c.owner = owner; c.right = right; c.stacks = stacks; c.content = std::move(content); c.read = true;
    if (owner == Coffer::Owner::Other) c.from = "Taro";
    return c;
}

std::string helped(Bank& v) { std::string out; for (int i = 0; i < kHints; ++i) if (on(v, "Aide_" + two(i))) out += text(v, "Aide_" + two(i) + "_Texte") + " / "; return out; }

// Tous les groupes non vides de cet onglet s'atteignent aux flèches depuis le choix de départ.
void reach(Bank& v, const Sheet& sheet, const std::string& when, const std::function<void()>& restore = nullptr) {
    std::set<std::string> seen{v.focus().current()}, wanted;
    std::mt19937 dice(4);
    for (const char* id : {"Caisse", "Releve", "Qui", "Carnet", "Montant", "Motif", "Envoi", "Route", "Recu", "Coffre", "Ouvrir", "Regler", "Contenu", "Prendre", "Pour", "Nom", "Creer", "Volet", "Sac", "Deposer",
                           "Trace", "Droit", "Invite", "Verrou", "Secours", "Acces"})
        if (v.focus().zone(id).count) wanted.insert(id);
    auto all = [&] { return std::all_of(wanted.begin(), wanted.end(), [&](const std::string& id) { return seen.count(id) == 1; }); };
    for (int i = 0; i < 6000 && !all(); ++i) {
        v.act(Act(dice() % 4));
        seen.insert(v.focus().current());
        if (restore) restore();
        seen.insert(v.focus().current());
    }
    for (auto& id : wanted) check(seen.count(id) == 1, when + " : " + id + " inaccessible aux flèches");
    nothing(v, when + " : se déplacer");
    verify(v, sheet, when);
}

// Fonds allumés pour de bon, parmi les groupes visibles : là où Entrée agit. Une coche (Motif, Pour) ou un volet ouvert laisse son champ éteint.
std::vector<std::string> bright(Bank& v) {
    static const struct { const char *tab, *view; std::set<std::string> zones; } places[] = {
        {"VueCompte", "VueCompte", {"Caisse", "Releve"}}, {"VueEnvoi", "VueEnvoi", {"Qui", "Carnet", "Montant", "Motif", "Envoi", "Route", "Recu"}}, {"VueCoffres", "VueCoffres", {"Coffre", "Ouvrir", "Volet"}},
        {"VueCoffres", "Tiroir", {"Regler", "Contenu", "Prendre"}}, {"VueCoffres", "Nouveau", {"Pour", "Nom", "Creer"}}, {"VueCoffres", "VoletSac", {"Sac", "Deposer"}}, {"VueCoffres", "VoletJournal", {"Trace"}},
        {"VueCoffres", "VoletPartage", {"Droit", "Invite"}}, {"VueSecurite", "VueSecurite", {"Verrou", "Secours", "Acces"}}};
    std::vector<std::string> out;
    for (auto& [key, c] : v.view().all()) {
        std::string zone; int slot = 0;
        if (key.second != Prop::Style || !Focus::parse(key.first, zone, slot) || key.first != Focus::name(zone, slot) + "_Fond" || !on(v, Focus::name(zone, slot))) continue;
        const bool full = c.text == "Vif" || c.text == "Vive" || c.text == "EteintVif" || c.text == "ChoisiVif" || c.text == "Choisie" || (c.text == "Choisi" && zone != "Motif" && zone != "Pour" && zone != "Volet");
        for (auto& p : places) if (full && p.zones.count(zone) && on(v, p.tab) && on(v, p.view)) out.push_back(key.first);
    }
    return out;
}

// On sait toujours où l'on est : la sélection est seule allumée, et ce qui est choisi ailleurs reste visible sans briller.
void aim(const Case& c) {
    Bank v(c.catalog);
    v.feed("regles", c.data["regles"]); v.feed("etat", c.data["etat"]); v.clock(whole(c.data["heure"]));
    v.show(Bank::kStore); v.refresh();
    check(style(v, "Coffre_00_Fond") == "Choisi" && style(v, "Contenu_00_Fond") == "ChoisieLoin" && style(v, "Sac_00_Fond") == "ChoisieLoin", "sur la liste, les deux grilles pâlissent");
    v.act(Act::Accept); check(v.focus().on("Contenu") && style(v, "Coffre_00_Fond") == "ChoisiLoin" && style(v, "Contenu_00_Fond") == "Choisie" && style(v, "Sac_00_Fond") == "ChoisieLoin", "dans le coffre : Entrée prend");
    while (!v.focus().on("Sac") && v.act(Act::Right)) {}
    check(v.focus().on("Sac") && style(v, "Contenu_01_Fond") == "ChoisieLoin", "dans le sac : Entrée dépose");
    while (!v.focus().on("Volet") && v.act(Act::Up)) {}
    check(style(v, "Volet_00_Fond") == "ChoisiVif" && bright(v).size() == 1, "sur le volet, plus rien d'autre n'est allumé"); verify(v, c.sheet, "volet choisi");
    v.act(Act::Right); check(style(v, "Volet_00_Fond") == "Choisi" && style(v, "Volet_01_Fond") == "Vif", "la sélection suit d'un volet à l'autre");
    v.device(Device::Touch); check(style(v, "Volet_01_Fond") == "Normal" && style(v, "Coffre_00_Fond") == "Choisi" && style(v, "Contenu_01_Fond") == "Choisie", "au doigt, rien n'est ailleurs"); verify(v, c.sheet, "au doigt");
    v.device(Device::Gamepad);

    std::mt19937 dice(7);
    for (int tab = 0; tab < Bank::kTabs; ++tab) {
        v.show(Bank::Tab(tab)); v.refresh();
        v.type("Destinataire", "Bastorin"); v.type("Somme", "60");
        for (int i = 0; i < 400; ++i) {
            v.act(Act(dice() % 4));
            if (i % 40 == 39 && tab == Bank::kStore) v.act(i % 80 == 79 ? Act::Alt3 : Act::Home);
            if (i % 100 == 99 && tab == Bank::kStore) { v.mouse(Mouse::Click, "Ouvrir_00"); v.mouse(Mouse::Leave, "Ouvrir_00"); }
            const std::string now = v.focus().current();
            const auto lit = bright(v);
            check(lit.size() == 1 && lit[0].compare(0, now.size() + 1, now + "_") == 0,
                  "une seule sélection, sur " + now + " : " + std::to_string(lit.size()) + (lit.empty() ? "" : " " + lit[0] + " " + lit.back()));
        }
    }
}

// Partage : tant que la liste est à l'écran, personne ne change de ligne. Le geste suivant vise la même personne.
void sharing(const Case& c) {
    Bank v(c.catalog);
    Json state = c.data["etat"];
    v.feed("regles", c.data["regles"]); v.feed("etat", state); v.clock(whole(c.data["heure"]));
    Coffer mine = box("m", Coffer::Owner::Me, Right::Own, 40);
    mine.shared = {{"c:Zoé", Right::Put}};
    auto give = [&](const Args& args) { if (args[2].empty()) mine.shared.erase(args[1]); else mine.shared[args[1]] = args[2] == "look" ? Right::Look : args[2] == "put" ? Right::Put : Right::Take; v.coffers({mine}); v.answer("coffer.share", true, ""); };
    auto names = [&] { std::string out; for (int i = 0; i < Bank::kPeople; ++i) if (on(v, Focus::name("Personne", i))) out += text(v, Focus::name("Personne", i) + "_Nom") + " "; return out; };
    v.coffers({mine}); v.show_coffer("m", Bank::kShare);
    const std::string before = names(), third = "c:" + text(v, "Personne_02_Nom");
    check(before.compare(0, 5, "Zoé ") == 0, "qui a un droit vient en tête : " + before);
    v.act(Act::Down); v.act(Act::Down); v.act(Act::Accept);
    asked(v, "coffer.share", {"m", third, "look"}, "voir, pour la troisième personne"); give({"m", third, "look"});
    check(names() == before, "un droit donné ne change pas l'ordre : " + names());
    v.act(Act::Right); v.act(Act::Accept);
    asked(v, "coffer.share", {"m", third, "put"}, "déposer, pour la même personne"); give({"m", third, "put"});
    v.mouse(Mouse::Click, "Droit_06"); asked(v, "coffer.share", {"m", third, ""}, "à la souris aussi"); give({"m", third, ""});
    // Zoé n'est ni de la guilde ni du carnet : sans droit, elle garde sa ligne au lieu de glisser la suivante sous le pointeur.
    v.mouse(Mouse::Click, "Droit_00"); asked(v, "coffer.share", {"m", "c:Zoé", ""}, "tout retirer à la première"); give({"m", "c:Zoé", ""});
    check(names() == before, "personne ne prend sa ligne : " + names());
    v.mouse(Mouse::Click, "Droit_00"); asked(v, "coffer.share", {"m", "c:Zoé", "look"}, "un second clic lui rend son droit");
    mine.shared = {{third, Right::Look}}; v.coffers({mine}); v.show_coffer("m", Bank::kShare);
    check(text(v, "Personne_00_Nom") == third.substr(2) && !has(names(), "Zoé"), "à la prochaine ouverture, qui a un droit revient en tête : " + names());

    // Douze invités au plus : l'écran le dit avant le serveur, sans poser de question inutile.
    const int most = int(whole(c.data["regles"]["coffres"]["personnes"]));
    mine.shared.clear();
    for (int i = 0; i < most; ++i) mine.shared["c:Invité " + two(i)] = Right::Look;
    v.coffers({mine}); v.show_coffer("m", Bank::kShare); v.type("Invite", "Personne de plus");
    for (int k = 0; k < 3; ++k) { v.mouse(Mouse::Click, Focus::name("Droit", k)); check(has(text(v, "Avis"), std::to_string(most) + " invités") && !v.dialog().open, "un invité de trop est refusé : " + text(v, "Avis")); nothing(v, "un invité de trop"); }
    v.type("Invite", "Invité 03"); v.mouse(Mouse::Click, "Droit_01"); asked(v, "coffer.share", {"m", "c:Invité 03", "put"}, "changer le droit d'un invité reste possible");
    Coffer guild = box("g", Coffer::Owner::Guild, Right::Own, 40);
    for (int i = 0; i < most; ++i) guild.shared["rang " + std::to_string(i)] = Right::Look;
    v.coffers({guild}); v.show_coffer("g", Bank::kShare); v.mouse(Mouse::Click, "Droit_00"); check(v.requests().size() == 1, "un coffre de guilde se partage par rang, sans cette limite");
}

// Ce que la main tient reste ce qu'elle a pris, même si la liste défile ou change sous elle.
void carry(const Case& c) {
    const std::string ore = "ore_fragment", first = "eight_centuries";
    std::vector<std::string> many;
    for (auto& [id, item] : c.catalog.items) if (item.tradable && item.stack == 1 && id != first && icon(id) == "Icones/" + id && many.size() < 40) many.push_back(id);      // ici l'image dit l'objet : une pièce trempée emprunte celle d'une autre
    check(many.size() == 40 && c.catalog.items.count(first) == 1, "assez d'objets pour défiler");
    std::map<std::string, long long> bag;
    for (auto& id : many) bag[id] = 1;
    Bank v(c.catalog);
    v.feed("regles", c.data["regles"]); v.feed("etat", c.data["etat"]); v.clock(whole(c.data["heure"]));
    auto open = [&] { v.coffers({box("a", Coffer::Owner::Me, Right::Own, 80), box("b", Coffer::Owner::Me, Right::Own, 80, {{many[0], 1}, {many[1], 1}, {ore, 1}})}); v.bag(bag); v.show_coffer("a"); };
    open();
    const std::string held = v.grab("Sac_02"), item = held.substr(held.find('/') + 1);
    check(!held.empty() && v.mouse(Mouse::WheelDown, "Sac") && v.grab("Sac_30").empty(), "le sac défile");
    v.grab("Sac_02"); const std::string other = v.grab("Sac_02"); check(other != held, "une autre ligne est passée sous la main");
    open(); v.mouse(Mouse::WheelUp, "Sac"); v.grab("Sac_02"); v.mouse(Mouse::WheelDown, "Sac");
    check(v.drop("Sac_02", "Contenu_00"), "lâcher après avoir défilé"); asked(v, "coffer.put", {"a", item, "1"}, "l'objet pris, pas celui de la case");
    v.answer("coffer.put", false, ""); v.mouse(Mouse::WheelUp, "Sac"); v.grab("Sac_02"); bag[first] = 1; v.bag(bag); v.refresh();
    check(v.drop("Sac_02", "Contenu_00"), "lâcher après un butin"); asked(v, "coffer.put", {"a", item, "1"}, "l'objet pris, pas celui qui a pris sa place");
    v.answer("coffer.put", false, ""); v.mouse(Mouse::WheelUp, "Sac"); v.refresh();
    const std::string gone = v.grab("Sac_03"); bag.erase(gone.substr(gone.find('/') + 1)); v.bag(bag); v.refresh();
    v.drop("Sac_03", "Contenu_00"); check(text(v, "Avis") == "Cet objet n’est plus là", "l'objet a quitté le sac : " + text(v, "Avis")); nothing(v, "objet parti");
    // Le coffre d'où l'on prend a disparu pendant le geste : on ne prend pas dans un autre.
    v.show_coffer("b"); v.grab("Contenu_00"); v.coffers({box("a", Coffer::Owner::Me, Right::Own, 80, {{many[0], 1}, {many[1], 1}, {ore, 1}})}); v.refresh();
    v.drop("Contenu_00", "Sac_00"); check(text(v, "Avis") == "Cet objet n’est plus là", "le coffre a disparu : " + text(v, "Avis")); nothing(v, "coffre disparu");
}

// Le prix montré est celui qui part : s'il a changé pendant la question, rien n'est demandé.
void prices(const Case& c) {
    Bank v(c.catalog);
    const Json &rules = c.data["regles"]["coffres"], &state = c.data["etat"];
    v.feed("regles", c.data["regles"]); v.feed("etat", state); v.purse(9000, 0); v.clock(whole(c.data["heure"]));
    const long long small = whole(rules["places"]), next = whole(rules["tailles"].items[0].items[0]), second = whole(rules["tailles"].items[1].items[1]);
    auto grow = [&](long long stacks) { v.coffers({box("a", Coffer::Owner::Me, Right::Own, int(stacks))}); v.refresh(); };
    grow(small); v.show_coffer("a"); v.mouse(Mouse::Click, "Regler_00");
    check(v.dialog().open && has(v.dialog().text, number(whole(rules["tailles"].items[0].items[1])) + " or"), "prix de l'agrandissement");
    grow(next); v.act(Act::Accept);
    check(!v.dialog().open && has(text(v, "Avis"), "Le prix a changé") && has(text(v, "Avis"), number(second)), "agrandi entre-temps : " + text(v, "Avis")); nothing(v, "agrandir à un autre prix");
    v.mouse(Mouse::Click, "Regler_00"); check(has(v.dialog().text, number(second) + " or"), "la question suivante dit le nouveau prix"); v.act(Act::Accept); asked(v, "coffer.grow", {"a", std::to_string(second)}, "agrandir au prix montré");
    v.answer("coffer.grow", false, ""); v.mouse(Mouse::Click, "Regler_00"); v.coffers({}); v.refresh(); v.act(Act::Accept);
    check(has(text(v, "Avis"), "changé"), "coffre fermé entre-temps"); nothing(v, "agrandir un coffre fermé");

    // Coffres de guilde : le prix suit tous ceux de la guilde, même ceux que ce rang ne voit pas.
    Json hidden = state;
    Json none; none.kind = Json::Array; hidden.set("coffres", none);
    auto guild = [&](int count) { GuildPurse g; g.name = "Les Veilleurs"; g.rank = "founder"; g.gold = 9000; g.builds = true; g.any = true; g.coffers = count; g.spent = 0; v.guild(g); v.refresh(); };   // un rang sans limite
    const auto& costs = rules["guilde"].items;
    check(v.feed("etat", hidden), "aucun coffre visible");
    v.show(Bank::kStore); v.refresh(); v.mouse(Mouse::Click, "Ouvrir_00"); v.mouse(Mouse::Click, "Pour_01");
    check(whole(state["guilde"]["coffres"]) > 0 && text(v, "NouveauLigne_00_Valeur") == number(whole(state["guilde"]["coffres"])) + " sur " + number(static_cast<long long>(costs.size())), "coffres cachés comptés : " + text(v, "NouveauLigne_00_Valeur"));
    guild(2); v.mouse(Mouse::Click, "Creer_00");
    check(v.dialog().open && has(v.dialog().text, number(whole(costs[2])) + " or"), "un prix caché se confirme : " + v.dialog().text);
    guild(3); v.act(Act::Accept);
    check(has(text(v, "Avis"), "Le prix a changé") && has(text(v, "Avis"), number(whole(costs[3]))), "un autre officier a ouvert un coffre entre-temps : " + text(v, "Avis")); nothing(v, "ouvrir à un autre prix");
    v.mouse(Mouse::Click, "Creer_00"); v.act(Act::Accept); asked(v, "coffer.open", {"guild", "Coffre de guilde 2", std::to_string(whole(costs[3]))}, "au prix montré, la demande part");
    // Le serveur seul savait : son refus dit le nouveau prix dès que l'état l'apporte, et un autre refus reste mot pour mot.
    v.answer("coffer.open", false, "Le prix a changé"); check(text(v, "Avis") == spaced("Le prix a changé. Rien n’a été payé."), "prix refusé, nouveau prix inconnu : " + text(v, "Avis"));
    guild(1); v.mouse(Mouse::Click, "Creer_00"); v.act(Act::Accept); check(v.requests().size() == 1, "ouvrir encore");
    guild(2); v.answer("coffer.open", false, "Le prix a changé"); check(text(v, "Avis") == spaced("Le prix a changé\u00A0: " + number(whole(costs[2])) + "\u00A0or. Rien n’a été payé."), "prix refusé, nouveau prix connu : " + text(v, "Avis"));
    check(has(text(v, "Creer_00_Texte"), number(whole(costs[2]))), "le bouton montre le nouveau prix");
    v.mouse(Mouse::Click, "Creer_00"); v.act(Act::Accept); v.requests(); v.answer("coffer.open", false, "Limite de retrait du jour atteinte"); check(text(v, "Avis") == "Limite de retrait du jour atteinte", "les autres refus, tels quels");
    guild(int(costs.size())); v.mouse(Mouse::Click, "Creer_00"); check(has(text(v, "Avis"), "tous ses coffres"), "plus aucun coffre à ouvrir"); nothing(v, "tous les coffres ouverts");
    Json bad = state; bad.find("guilde")->set("coffres", Json()); check(!v.feed("etat", bad), "une guilde sans compte de coffres est refusée");
}

Json count(long long n) { Json v; v.kind = Json::Number; v.number = double(n); return v; }
Json flag(bool on) { Json v; v.kind = Json::Bool; v.flag = on; return v; }
Json word(const std::string& s) { Json v; v.kind = Json::String; v.text = s; return v; }
Json row(std::vector<std::pair<std::string, Json>> fields) { Json v; v.kind = Json::Object; v.fields = std::move(fields); return v; }
Json list(std::vector<Json> items) { Json v; v.kind = Json::Array; v.items = std::move(items); return v; }
std::string plain(std::string s) {                                // espaces ordinaires : le serveur n'écrit pas la typographie
    for (const std::string hard : {"\u00A0", "\u202F"}) for (size_t at = s.find(hard); at != std::string::npos; at = s.find(hard)) s.replace(at, hard.size(), " ");
    return s;
}

// L'or d'une vente très chère : une arrivée dans « En route », jamais un envoi que l'on reprend.
void income(const Case& c) {
    Bank v(c.catalog);
    Json state = c.data["etat"];
    const long long now = whole(c.data["heure"]);
    const auto& way = state["route"].items;
    auto sale = [&](const std::string& id, const std::string& from, long long gold, long long due) { return row({{"id", word(id)}, {"de", word(from)}, {"or", count(gold)}, {"arrivee", count(due)}}); };
    state.set("ventes", list({sale("t900", "Vadim", 1140, now + 86400)}));
    check(v.feed("regles", c.data["regles"]) && v.feed("etat", state), "une vente en route se lit"); v.clock(now);
    check(plain(text(v, "Argent_Note")) == "Vente très chère : 1 140 or arriveront sur ton compte demain à 2 h 42.", "le compte annonce l'or qui arrive : " + text(v, "Argent_Note"));
    check(has(text(v, "Garde_Quoi"), "en route"), "les frais de garde comptent cet or"); verify(v, c.sheet, "vente en route, compte");
    v.show(Bank::kSend); v.refresh();
    const std::string last = Focus::name("Route", int(way.size()));
    check(on(v, "Route_00_Envoi") && !on(v, "Route_00_Vente") && on(v, last + "_Vente") && !on(v, last + "_Envoi"), "la vente suit les envois, sans bouton « Reprendre »");
    check(text(v, last + "_VenteNom") == "Vente à Vadim" && plain(text(v, last + "_VenteOr")) == "+1 140 or" && plain(text(v, last + "_VenteQuand")) == "arrive dans 1 j sur ton compte", "vente en route : " + text(v, last + "_VenteQuand"));
    check(plain(text(v, "Route_Compte")) == std::to_string(way.size()) + " envois sur 10", "une vente n'est pas un envoi de plus : " + text(v, "Route_Compte")); verify(v, c.sheet, "vente en route");
    v.mouse(Mouse::Click, last); check(!v.dialog().open && has(text(v, "Avis"), "gros envoi") && has(helped(v), "Pourquoi ce délai"), "un clic explique le délai : " + text(v, "Avis")); nothing(v, "une vente ne se reprend pas");
    v.mouse(Mouse::Click, "Route_00"); check(v.dialog().open && has(helped(v), "Reprendre"), "un envoi se reprend toujours"); v.act(Act::Back);
    v.clock(now + 86399); check(plain(text(v, last + "_VenteQuand")) == "arrive à l’instant sur ton compte", "à une seconde près : " + text(v, last + "_VenteQuand")); v.clock(now);

    // « Voir les envois », depuis Sécurité, mène à ce qui se reprend, même après être passé sur la vente.
    v.mouse(Mouse::Click, last); v.show(Bank::kSafety); v.refresh(); check(has(plain(text(v, "Secours_00_Texte")), std::to_string(way.size()) + " envois"), "seuls les envois se reprennent"); v.mouse(Mouse::Click, "Secours_00"); check(v.focus().on("Route", 0), "le premier envoi");
    v.transfers({}); v.show(Bank::kSafety); v.refresh(); check(!on(v, "Secours"), "une vente seule n'a rien à reprendre");
    v.show(Bank::kSend); v.refresh(); check(on(v, "Route_00_Vente") && !on(v, "Route_Vide"), "une vente seule"); reach(v, c.sheet, "une vente seule");

    state.set("ventes", list({sale("t900", "Vadim", 1140, now + 86400), sale("t901", "Aliénor des Digues", 900, now + 3600)}));
    v.feed("etat", state); v.show(Bank::kAccount); v.refresh(); check(plain(text(v, "Argent_Note")) == "Ventes très chères : 2 040 or arriveront sur ton compte, au plus tard demain à 2 h 42.", "deux ventes : " + text(v, "Argent_Note"));
    state.set("ventes", list({row({{"id", word("t900")}, {"de", word("Vadim")}, {"or", count(-1)}, {"arrivee", count(now)}})})); check(!v.feed("etat", state), "une vente négative est refusée");
    Json old = c.data["etat"]; old.set("ventes", Json()); check(v.feed("etat", old) && has(text(v, "Argent_Note"), "gratuits"), "sans vente, la note ordinaire");
    v.statement({{now, 1140, "market_sale"}}); v.refresh(); check(text(v, "Releve_00_Nom") == "Vente très chère", "l'or arrivé a un nom dans le relevé : " + text(v, "Releve_00_Nom"));

    // Une guilde presque vide : une ligne dit pourquoi son trésor est compté ici.
    check(!has(text(v, "Garde_Regle"), "guilde"), "sans trésor compté, la règle ordinaire");
    Json lone = c.data["etat"]; lone.set("garde", row({{"fortune", count(43311)}, {"du", count(1079)}, {"tresor", count(40000)}}));
    v.feed("etat", lone);
    check(plain(text(v, "Garde_Regle")) == "Ta guilde réunit moins de 3 personnes : les 40 000 or de son trésor comptent avec les tiens." && has(text(v, "Garde_Quoi"), "guilde") && plain(text(v, "Garde_Du")) == "1 079 or", "trésor compté : " + text(v, "Garde_Regle"));
    verify(v, c.sheet, "trésor d'une guilde presque vide");
}

// Le trésor de la guilde : le droit de le dépenser, la limite du jour, et ce qu'il en restera.
void treasury(const Case& c) {
    Bank v(c.catalog);
    const long long now = whole(c.data["heure"]), day = now / 86400;
    Json rules = c.data["regles"];                                 // ici la limite d'un officier vaut le prix du deuxième coffre : tout se joue au bord
    for (auto& r : rules.find("rangs")->items) if (r["id"].str() == "officer") r.set("par_jour", count(300));
    v.feed("regles", rules); v.clock(now);
    auto form = [&](std::vector<std::pair<std::string, Json>> with) {   // la guilde de l'essai, un officier à 300 or par jour, et ces changements
        Json state = c.data["etat"];
        for (auto& [key, value] : with) state.find("guilde")->set(key, value);
        check(v.feed("etat", state), "guilde lisible");
        v.show(Bank::kStore); v.refresh(); v.mouse(Mouse::Click, "Ouvrir_00"); v.mouse(Mouse::Click, "Pour_01");
    };
    auto spent = [&](long long on, long long out, long long built) { return std::pair<std::string, Json>("depense", list({count(on), count(out), count(built)})); };
    form({});
    check(plain(text(v, "NouveauLigne_04_Valeur")) == "300 sur 300 or" && style(v, "Creer_00_Fond") == "Normal", "la limite du jour se lit avant d'ouvrir : " + text(v, "NouveauLigne_04_Valeur")); verify(v, c.sheet, "coffre de guilde");
    v.mouse(Mouse::Click, "Creer_00"); check(v.dialog().open && has(text(v, "Dialogue_Note"), "épuisée"), "la question dit que la limite sera épuisée : " + text(v, "Dialogue_Note")); verify(v, c.sheet, "question d'un coffre de guilde");
    v.act(Act::Accept); asked(v, "coffer.open", {"guild", "Coffre de guilde 2", "300"}, "ouvrir au prix montré");
    form({spent(day, 1, 0)}); v.mouse(Mouse::Click, "Creer_00");
    check(!v.dialog().open && style(v, "Creer_00_Fond") == "EteintVif" && plain(text(v, "Avis")) == "Limite de retrait du jour atteinte : il te reste 299 or", "un or retiré suffit : " + text(v, "Avis")); nothing(v, "au-delà de la limite"); verify(v, c.sheet, "limite du jour atteinte");
    v.clock(now + 86400); check(style(v, "Creer_00_Fond") == "Vif", "le lendemain, le bouton se rallume"); v.clock(now);
    form({spent(day, 100, 300)}); check(plain(text(v, "NouveauLigne_04_Valeur")) == "0 sur 300 or", "jamais un reste négatif : " + text(v, "NouveauLigne_04_Valeur"));
    form({{"coffres", count(2)}}); check(has(plain(text(v, "Nouveau_Note")), "atteinte : 300 or pour ton rang"), "attendre ne servirait à rien : " + text(v, "Nouveau_Note"));
    form({{"retire", flag(false)}}); v.mouse(Mouse::Click, "Creer_00"); check(text(v, "Avis") == "Ton rang ne permet pas de dépenser le trésor" && !on(v, "NouveauLigne_04"), "sans droit de retrait : " + text(v, "Avis")); nothing(v, "sans droit de retrait");
    form({{"rang", word("founder")}}); check(!on(v, "NouveauLigne_04"), "un rang sans limite n'a pas de reste"); v.mouse(Mouse::Click, "Creer_00"); check(v.dialog().open && !on(v, "Dialogue_Note"), "ni d'avertissement"); v.act(Act::Back);
    form({{"coffres", count(0)}, spent(day, 0, 300)}); v.mouse(Mouse::Click, "Creer_00"); asked(v, "coffer.open", {"guild", "Coffre de guilde", "0"}, "un coffre gratuit n'entame rien");

    // La limite s'épuise pendant la question : rien ne part. Ce que le flux ne dit pas ne se devine pas : le serveur répondra.
    form({}); v.mouse(Mouse::Click, "Creer_00"); { Json state = c.data["etat"]; state.find("guilde")->set("depense", spent(day, 200, 0).second); v.feed("etat", state); }
    check(has(text(v, "Dialogue_Note"), "épuisée") && v.dialog().open, "la question reste ouverte"); v.act(Act::Accept); check(has(text(v, "Avis"), "Limite de retrait du jour atteinte"), "limite épuisée entre-temps : " + text(v, "Avis")); nothing(v, "limite épuisée entre-temps");
    v.clock(now + 60); form({{"depense", Json()}, {"retire", Json()}}); check(!on(v, "NouveauLigne_04"), "dépense inconnue : aucun reste affiché"); v.mouse(Mouse::Click, "Creer_00"); check(v.dialog().open && !on(v, "Dialogue_Note"), "ni de promesse"); v.act(Act::Accept); check(v.requests().size() == 1, "la demande part");
    Json bad = c.data["etat"]; bad.find("guilde")->set("depense", list({count(day), count(5)})); check(!v.feed("etat", bad), "un compte de dépenses incomplet est refusé");
}

// Compte verrouillé : agrandir, fermer et donner un droit attendent ; tout retirer à quelqu'un reste permis.
void locked(const Case& c) {
    Bank v(c.catalog);
    const long long now = whole(c.data["heure"]);
    v.feed("regles", c.data["regles"]); v.feed("etat", c.data["etat"]); v.clock(now);
    Coffer mine = box("m", Coffer::Owner::Me, Right::Own, 40), lent = box("t", Coffer::Owner::Other, Right::Take, 40, {{"ore_fragment", 5}});
    mine.shared = {{"c:Zoé", Right::Put}};
    for (int k = 0; k < 2; ++k) {                                  // verrou fermé, puis ouverture demandée : même refus jusqu'à l'heure
        Guard g; g.shut = !k; g.opens = k ? now + 100 : 0;
        v.coffers({mine, lent}); v.guard(g); v.show_coffer("m", Bank::kShare); v.refresh();
        check(style(v, "Regler_00_Fond") == "Eteint" && style(v, "Regler_01_Fond") == "Eteint" && has(text(v, "Regler_Note"), "Ton compte est verrouillé"), "agrandir et fermer s'éteignent : " + text(v, "Regler_Note"));
        for (const char* b : {"Regler_00", "Regler_01"}) { v.mouse(Mouse::Click, b); check(text(v, "Avis") == "Ton compte est verrouillé" && !v.dialog().open, std::string(b) + " sous verrou : " + text(v, "Avis")); nothing(v, b); }
        check(has(text(v, "Partage_Note"), "Voir") && style(v, "Droit_00_Case") == "Normale" && style(v, "Droit_01_Case") == "Eteinte" && style(v, "Droit_02_Case") == "Eteinte" && style(v, "Droit_03_Case") == "Eteinte", "seule la case qui retire tout reste vive");
        for (const char* b : {"Droit_01", "Droit_02", "Droit_03"}) { v.mouse(Mouse::Click, b); check(text(v, "Avis") == "Ton compte est verrouillé" && !v.dialog().open, std::string(b) + " sous verrou : " + text(v, "Avis")); nothing(v, b); }
        verify(v, c.sheet, "partage sous verrou");
        v.mouse(Mouse::Click, "Droit_00"); asked(v, "coffer.share", {"m", "c:Zoé", ""}, "tout retirer sous verrou"); v.answer("coffer.share", true, "");
        v.show(Bank::kStore); v.refresh(); v.mouse(Mouse::Click, "Ouvrir_00"); check(style(v, "Creer_00_Fond") == "Normal", "ouvrir un coffre reste permis"); v.act(Act::Back);
    }
    v.clock(now + 100); v.show_coffer("m", Bank::kShare); check(style(v, "Regler_00_Fond") == "Normal" && style(v, "Droit_01_Case") == "Normale" && !has(text(v, "Partage_Note"), "verrouillé"), "à l'heure dite, tout revient"); v.clock(now);
    v.guard({}); v.refresh();

    // Le verrou se ferme ailleurs pendant une question : rien ne part.
    Guard shut; shut.shut = true;
    v.mouse(Mouse::Click, "Regler_00"); check(v.dialog().open, "agrandir demande"); v.guard(shut); v.refresh(); v.act(Act::Accept); check(text(v, "Avis") == "Ton compte est verrouillé", "verrou fermé pendant la question : " + text(v, "Avis")); nothing(v, "verrou fermé pendant la question");
    v.guard({}); v.refresh(); v.mouse(Mouse::Click, "Droit_02"); check(v.dialog().open, "laisser prendre demande"); v.guard(shut); v.refresh(); v.act(Act::Accept); nothing(v, "droit donné sous verrou"); v.guard({});

    // Le coffre prêté d'un compte verrouillé : on y dépose, on n'y prend pas, jusqu'à l'ouverture.
    lent.lock = shut; v.coffers({mine, lent}); v.bag({{"ore_fragment", 9}}); v.show_coffer("t"); v.refresh();
    check(text(v, "Choix_CoffreLigne") == "Le compte de son propriétaire est verrouillé." && style(v, "Prendre_00_Fond") == "Eteint" && style(v, "Deposer_00_Fond") == "Normal", "compte du propriétaire verrouillé : " + text(v, "Choix_CoffreLigne")); verify(v, c.sheet, "propriétaire verrouillé");
    v.mouse(Mouse::Click, "Prendre_00"); check(text(v, "Avis") == "Le compte de son propriétaire est verrouillé", "mot pour mot"); nothing(v, "prendre chez un compte verrouillé");
    check(!has(text(v, "Choix_CoffreLigne"), "verrouillé"), "une raison ne s'écrit qu'une fois : " + text(v, "Choix_CoffreLigne")); check(!has(text(v, "Choix_CoffreLigne"), "Encore"), "et rien ne promet ce que le verrou refuse");
    lent.lock = {false, now + 100}; v.coffers({mine, lent}); v.show_coffer("t"); v.refresh(); check(style(v, "Prendre_00_Fond") == "Eteint", "l'ouverture est demandée, pas encore faite"); v.clock(now + 100); check(style(v, "Prendre_00_Fond") == "Normal", "le bouton se rallume à l'heure, sans autre rafraîchissement");
}

// L'écran annonce ce que la règle de référence répondrait, dans des centaines d'états tirés au bord des limites (tools/interface/essais/banque.py).
void sweep(const Case& c) {
    Bank v(c.catalog);
    const long long now = whole(c.data["heure"]);
    const Json &rules = c.data["regles"], &told = c.data["temoins"];
    int sent = 0, kept = 0;
    // Accepté : la demande part, telle quelle. Refusé : rien ne part, et l'avis commence par les mots du serveur.
    auto same = [&](const std::string& said, const std::string& verb, const Args& args, const std::string& what) {
        if (v.dialog().open) { v.act(Act::Right); v.act(Act::Accept); }
        const auto r = v.requests();
        const std::string seen = plain(text(v, "Avis")), wanted = said == "Or insuffisant" ? "Il manque " : said == "Tu as déjà tous tes coffres" ? "La guilde a déjà tous ses coffres" : said;
        if (said.empty()) { check(r.size() == 1 && r[0].verb == verb && r[0].args == args, what + " : le serveur accepte, l'écran dit « " + seen + " »"); v.answer(verb, false, ""); ++sent; }
        else { check(r.empty() && seen.compare(0, wanted.size(), wanted) == 0, what + " : le serveur dit « " + said + " », l'écran « " + seen + " »"); ++kept; }
    };
    v.feed("regles", rules); v.clock(now);
    for (auto& t : told["tresor"].items) {
        const auto& x = t.items;                                   // limite, retire, bâtit, jour, or retiré, or bâti, coffres, trésor, réponse
        Json book = rules, state = c.data["etat"];
        for (auto& r : book.find("rangs")->items) if (r["id"].str() == state["guilde"]["rang"].str()) r.set("par_jour", x[0]);
        Json& g = *state.find("guilde");
        g.set("retire", flag(x[1].num() > 0)); g.set("batit", flag(x[2].num() > 0)); g.set("depense", list({x[3], x[4], x[5]})); g.set("coffres", x[6]); g.set("or", x[7]);
        check(v.feed("regles", book) && v.feed("etat", state), "témoin lisible");
        v.show(Bank::kStore); v.refresh(); v.mouse(Mouse::Click, "Ouvrir_00"); v.mouse(Mouse::Click, "Pour_01"); v.type("NomCoffre", "Cale haute"); v.mouse(Mouse::Click, "Creer_00");
        const auto& costs = rules["coffres"]["guilde"].items;
        const size_t n = std::min(costs.size() - 1, size_t(whole(x[6])));
        same(x[8].str(), "coffer.open", {"guild", "Cale haute", std::to_string(whole(costs[n]))}, "ouvrir, limite " + (x[0].kind == Json::Null ? "aucune" : number(whole(x[0]))) + ", déjà " + number(whole(x[4]) + whole(x[5])) + ", prix " + number(whole(costs[n])));
    }
    v.feed("regles", rules);
    for (auto& t : told["regler"].items) {
        const auto& x = t.items;                                   // geste, verrou fermé, ouverture, places, or, plein, droit, prix, réponse
        const std::string verb = "coffer." + x[0].str(), right = x[6].str();
        Json state = c.data["etat"];
        Json& box = state.find("coffres")->items[0];
        state.set("or", x[4]); state.set("verrou", row({{"ferme", flag(x[1].num() > 0)}, {"ouverture", x[2]}}));
        box.set("places", x[3]);
        if (x[5].num() == 0) box.set("contenu", row({}));
        box.set("partage", row({{"c:Séléné", word(right.empty() ? "take" : right == "put" ? "look" : "put")}}));
        const std::string id = box["id"].str();
        check(v.feed("etat", state) && v.show_coffer(id, Bank::kShare), "témoin lisible");
        v.mouse(Mouse::Click, x[0].str() == "grow" ? "Regler_00" : x[0].str() == "close" ? "Regler_01" : right.empty() ? "Droit_00" : right == "take" ? "Droit_02" : "Droit_01");
        same(x[8].str(), verb, x[0].str() == "grow" ? Args{id, std::to_string(whole(x[7]))} : x[0].str() == "close" ? Args{id} : Args{id, "c:Séléné", right}, verb + " " + right + ", " + number(whole(x[3])) + " places, " + number(whole(x[4])) + " or");
    }
    for (auto& t : told["envoi"].items) {
        const auto& x = t.items;                                   // niveau, jour, or, semaine, total, compte, connu, en route, somme, frais, reste, délai, réponse
        Json state = c.data["etat"];
        std::vector<Json> going;
        for (int i = 0; i < int(whole(x[7])); ++i) going.push_back(row({{"id", word("x" + std::to_string(i))}, {"a", word("Bastorin")}, {"motif", word("gift")}, {"or", count(1)}, {"frais", count(1)}, {"depart", count(now)}, {"arrivee", count(now + 3600)}}));
        state.set("niveau", x[0]); state.set("envoye", row({{"jour", x[1]}, {"or", x[2]}, {"semaine", x[3]}, {"total", x[4]}})); state.set("compte", x[5]); state.set("route", list(going));
        state.set("connus", x[6].num() > 0 ? list({word("Taro")}) : list({}));
        check(v.feed("etat", state), "témoin lisible");
        v.show(Bank::kSend); v.type("Destinataire", "Taro"); v.type("Somme", std::to_string(whole(x[8])));
        check(std::min(v.left_today(), v.left_week()) == whole(x[10]) && v.fee(whole(x[8])) == whole(x[9]), "reste à envoyer et frais : " + number(whole(x[10])) + ", " + number(whole(x[9])));
        if (x[12].str().empty()) check(has(text(v, "EnvoiLigne_05_Valeur"), whole(x[11]) == 86400 ? "demain" : "aujourd’hui"), "heure d'arrivée : " + text(v, "EnvoiLigne_05_Valeur"));
        v.mouse(Mouse::Click, "Envoi_00");
        same(x[12].str(), "bank.send", {"c:Taro", std::to_string(whole(x[8])), std::to_string(whole(x[9])), "gift"}, "envoyer " + number(whole(x[8])));
    }
    check(sent > 150 && kept > 200, "assez de témoins : " + std::to_string(sent) + " demandes parties, " + std::to_string(kept) + " refus");
}

// La somme se tape comme on veut ; elle ne se récrit que lorsqu'elle dépasse ou que l'on quitte le champ.
void typing(const Case& c) {
    Bank v(c.catalog);
    v.feed("regles", c.data["regles"]); v.feed("etat", c.data["etat"]); v.clock(whole(c.data["heure"]));
    v.show(Bank::kSend); v.type("Destinataire", "Bastorin");
    const long long most = whole(c.data["regles"]["maximum"]);
    auto write = [&](const std::string& what) { v.view().take(); v.type("Somme", what); for (auto& x : v.view().take()) if (x.widget == "Somme" && x.text != what) return x.text; return std::string("tel quel"); };
    for (const char* what : {"1", "12", "125", "1250", "1 250", "1 250", "", "0", "05"}) check(write(what) == "tel quel", std::string("rien ne se récrit sous les doigts : ") + what);
    write("1250"); check(text(v, "Somme") == "1250" && has(text(v, "Envoi_00_Texte"), number(1250)), "la somme compte dès qu'elle est écrite");
    v.refresh(); check(text(v, "Somme") == "1250", "un dessin de plus ne la touche pas");
    v.act(Act::Down); check(text(v, "Somme") == number(1250), "une fois sorti du champ, le nombre se lit par milliers");
    check(write("12a") == "12", "une lettre ne reste pas"); check(write("abc").empty(), "un mot ne reste pas");
    const std::string over = std::to_string(most) + "9";
    check(write(over) == number(most), "au-delà du maximum, le champ montre le maximum"); check(write(over + "9") == number(most), "même deux fois de suite");
    write(std::to_string(most)); check(text(v, "Somme") == std::to_string(most), "le maximum lui-même est permis");
    v.type("Somme", "125"); v.slide("Regle", 1); check(text(v, "Somme") == number(v.most()), "la réglette remplace ce qui était écrit");
    v.type("Somme", "125"); v.opened(); check(text(v, "Somme") == "125", "la somme reste à la réouverture");
}

}  // namespace

void bank(const Case& c) {
    const Sheet& sheet = c.sheet;
    const std::pair<const char*, int> pools[] = {{"Onglet", Bank::kTabs}, {"Caisse", 4}, {"Releve", Bank::kStatement}, {"Palier", Bank::kSteps}, {"Carnet", Bank::kContacts}, {"Motif", Bank::kMotives},
        {"Route", Bank::kRoutes}, {"Recu", Bank::kArrivals}, {"Coffre", Bank::kCoffers}, {"Contenu", Bank::kCols * Bank::kRows}, {"Sac", Bank::kCols * Bank::kRows}, {"Volet", Bank::kPanes},
        {"Trace", Bank::kLines}, {"Personne", Bank::kPeople}, {"Droit", 3 * Bank::kPeople}, {"Acces", Bank::kAccess}};
    for (auto& [name, n] : pools) check(c.pool(name) == n, std::string("banque : cases de ") + name);

    check(stride(0) == 1 && stride(60) == 2 && stride(100) == 5 && stride(1443) == 50 && stride(20000) == 1000 && stride(1000000000) == 50000000, "pas arrondi au vingtième");

    Bank v(c.catalog);
    v.refresh();
    verify(v, sheet, "banque sans données");
    check(!v.feed("etat", Json()) && !v.feed("regles", Json()) && !v.feed("regles", c.data["etat"]), "données illisibles refusées");
    const Json& state = c.data["etat"];
    check(v.feed("regles", c.data["regles"]) && v.feed("etat", state), "règles et état lisibles");
    aim(c); sharing(c); carry(c); prices(c); typing(c); income(c); treasury(c); locked(c); sweep(c);
    const long long now = whole(c.data["heure"]), gold = whole(state["or"]), account = whole(state["compte"]);
    v.clock(now);
    verify(v, sheet, "banque ouverte");

    // Une valeur fausse n'importe où ne change rien, même ce qui la précède.
    for (const char* key : {"or", "compte", "niveau", "envoye", "garde"}) {
        Json bad = state;
        bad.set("moi", state["ville"]);
        *bad.find(key) = Json();
        check(!v.feed("etat", bad), std::string("état sans ") + key + " refusé");
        v.refresh();
        check(v.view().take().empty(), std::string("état sans ") + key + " : rien n'a changé");
    }
    for (double odd : {1e300, -1e300, 1e17, -1.0, std::nan("")}) for (const char* key : {"or", "compte", "niveau"}) {
        Json bad = state;
        bad.find(key)->number = odd;
        check(!v.feed("etat", bad), std::string(key) + " démesuré refusé");
    }
    { Json bad = state; Json odd; odd.kind = Json::Object; Json one; one.kind = Json::Number; one.number = 1; odd.set("objet_inconnu", one); bad.set("sac", odd); check(!v.feed("etat", bad), "objet inconnu refusé"); }

    // ---------------------------------------------------------------- Compte
    check(v.tab() == Bank::kAccount && v.focus().on("Caisse", 0), "l'écran s'ouvre sur « Tout déposer »");
    v.act(Act::Accept);
    asked(v, "bank.deposit", {std::to_string(gold)}, "tout déposer en un geste après l'ouverture");
    v.act(Act::Down); v.act(Act::Accept);
    check(v.dialog().open && v.dialog().value == gold && v.dialog().high == gold, "déposer une somme part de tout l'or");
    verify(v, sheet, "question du dépôt");
    v.act(Act::PageDown);
    check(gold - v.dialog().value == std::max(10LL, stride(gold - 1)), "un pas de page suit l'étendue");
    v.act(Act::Alt2);
    check(v.editing() == "Dialogue_Nombre", "la somme s'écrit au clavier");
    v.type("Dialogue_Nombre", "250");
    check(has(text(v, "Dialogue_Note"), number(gold - 250)) && has(text(v, "Dialogue_Note"), number(account + 250)), "bourse et compte après le dépôt : " + text(v, "Dialogue_Note"));
    v.act(Act::Accept);
    asked(v, "bank.deposit", {"250"}, "déposer 250");
    v.act(Act::Right); v.act(Act::Accept); v.act(Act::Home); v.act(Act::Accept);
    asked(v, "bank.withdraw", {"1"}, "retirer 1");
    v.act(Act::Up); v.act(Act::Accept);
    asked(v, "bank.withdraw", {std::to_string(account)}, "tout retirer");
    reach(v, sheet, "compte");
    check(text(v, "Garde_Du") == number(whole(state["garde"]["du"])) + "\u00A0or" && on(v, "Palier_01_Marque") && !on(v, "Palier_00_Marque"), "frais de garde et palier courant");
    v.purse(0, 0); v.custody(0, 0); v.refresh();
    v.mouse(Mouse::Click, "Caisse_00"); check(text(v, "Avis") == "Ta bourse est vide", "bourse vide");
    v.mouse(Mouse::Click, "Caisse_01"); check(text(v, "Avis") == "Ton compte est vide", "compte vide");
    nothing(v, "bourse et compte vides");
    check(text(v, "Garde_Du") == "Rien à payer" && on(v, "Palier_00_Marque"), "sans or, sans frais");
    v.purse(3000000000LL, 0); v.refresh(); v.mouse(Mouse::Click, "Caisse_00");
    asked(v, "bank.deposit", {std::to_string(whole(c.data["regles"]["maximum"]))}, "une demande reste sous la limite du serveur");
    v.feed("etat", state);

    // ---------------------------------------------------------------- Verrou
    Guard shut; shut.shut = true;
    v.guard(shut); v.refresh();
    v.mouse(Mouse::Click, "Caisse_01"); check(text(v, "Avis") == "Ton compte est verrouillé", "retrait bloqué par le verrou"); nothing(v, "retrait verrouillé");
    check(style(v, "Caisse_01_Fond") == "EteintVif" && style(v, "Caisse_00_Fond") == "Normal", "déposer reste possible");
    v.mouse(Mouse::Click, "Caisse_00"); check(v.dialog().open && has(v.dialog().text, "verrouillé"), "déposer dans un compte verrouillé prévient");
    v.answer("bank.deposit", false, ""); v.mouse(Mouse::Click, "Caisse_00");
    v.act(Act::Accept); asked(v, "bank.deposit", {std::to_string(gold)}, "déposer tout, verrou fermé : deux gestes");
    v.show(Bank::kSafety); v.refresh();
    check(text(v, "Verrou_Titre") == "Compte verrouillé" && text(v, "Effet_00_Etat") == "bloqué" && !on(v, "Verrou_Attente"), "verrou fermé affiché");
    check(v.focus().on("Verrou"), "l'onglet Sécurité s'ouvre sur le verrou");
    v.act(Act::Accept); check(v.dialog().open && has(v.dialog().text, "demain"), "l'ouverture annonce son heure"); verify(v, sheet, "question du verrou");
    v.act(Act::Back); nothing(v, "ouverture annulée");
    v.act(Act::Accept); v.act(Act::Accept); asked(v, "bank.guard", {"false"}, "demander l'ouverture");
    v.answer("bank.guard", true, "");
    Guard opens; opens.opens = now + 86400;
    v.guard(opens); v.refresh();
    check(on(v, "Verrou_Attente") && text(v, "Verrou_Reste") == "Encore 1\u00A0j" && text(v, "Verrou_00_Texte") == "Refermer le verrou" && has(helped(v), "Refermer le verrou"), "ouverture en cours : " + text(v, "Verrou_Reste"));
    v.clock(now + 80000); check(text(v, "Verrou_Reste") == "Encore 1\u00A0h 46", "compte à rebours sans autre rafraîchissement : " + text(v, "Verrou_Reste")); verify(v, sheet, "verrou qui attend");
    v.act(Act::Accept); check(has(v.dialog().title, "Verrouiller"), "refermer pendant l'attente"); v.act(Act::Accept); asked(v, "bank.guard", {"true"}, "refermer");
    v.clock(now + 86400); check(text(v, "Verrou_Titre") == "Compte ouvert" && text(v, "Effet_00_Etat") == "permis", "le verrou s'ouvre à l'heure"); verify(v, sheet, "verrou ouvert");
    reach(v, sheet, "sécurité");
    v.feed("etat", state); v.clock(now + 86401); v.clock(now); v.refresh();

    // Chaque accès donné mène au partage de son coffre.
    v.show(Bank::kSafety); v.refresh();
    check(on(v, "Acces_00") && !on(v, "Acces_Vide"), "accès donnés listés");
    v.mouse(Mouse::Click, "Acces_00");
    check(v.tab() == Bank::kStore && on(v, "VoletPartage") && v.focus().on("Droit"), "un accès mène au partage");

    // ---------------------------------------------------------------- Envoyer
    v.show(Bank::kSend); v.refresh();
    check(v.focus().on("Qui"), "l'onglet Envoyer s'ouvre sur le destinataire");
    verify(v, sheet, "envoyer");
    v.act(Act::Accept); check(v.editing() == "Destinataire", "écrire un nom");
    v.mouse(Mouse::Click, "Envoi_00"); check(text(v, "Avis") == "Choisis à qui envoyer", "il faut un nom"); nothing(v, "envoi sans nom");
    v.type("Destinataire", "  Personne d’ici ");
    check(!on(v, "Avis"), "un nom hors du carnet n'est pas jugé par l'écran");
    v.mouse(Mouse::Click, "Envoi_00"); check(text(v, "Avis") == "Choisis une somme", "il faut une somme");
    v.type("Somme", "100"); check(text(v, "EnvoiLigne_02_Valeur") == "3\u00A0or" && text(v, "EnvoiLigne_03_Valeur") == "103\u00A0or", "frais et total : " + text(v, "EnvoiLigne_03_Valeur"));
    check(has(text(v, "EnvoiLigne_05_Valeur"), "demain"), "un nom nouveau attend un jour");
    v.mouse(Mouse::Click, "Envoi_00");
    check(v.dialog().open && has(v.dialog().title, "100") && has(v.dialog().text, "Personne d’ici") && has(v.dialog().text, "103") && has(v.dialog().text, "premier envoi"), "la confirmation montre tout : " + v.dialog().text);
    verify(v, sheet, "question de l'envoi");
    v.act(Act::Accept); asked(v, "bank.send", {"c:Personne d’ici", "100", "3", "gift"}, "envoyer 100");
    v.answer("bank.send", false, "Destinataire introuvable");
    check(text(v, "Avis") == "Destinataire introuvable" && text(v, "Somme") == "100", "le refus se montre tel quel et garde la saisie");
    v.mouse(Mouse::Click, "Envoi_00"); v.act(Act::Accept); v.requests(); v.answer("bank.send", true, "");
    check(text(v, "Somme").empty(), "un envoi accepté vide la somme"); nothing(v, "envoi accepté");

    const std::string friendly = state["connus"].items[0].str();
    v.type("Destinataire", friendly); v.type("Somme", "60");
    check(has(text(v, "EnvoiLigne_05_Valeur"), "aujourd’hui"), "une personne déjà servie attend une heure");
    v.act(Act::Down); v.act(Act::Accept); check(v.focus().on("Motif"), "du montant au motif");
    check(style(v, "Motif_00_Fond") == "Vif" && image(v, "Motif_00_Case") == "UI/CaseNuitCochee", "on voit que l'on est sur le motif déjà coché");
    v.act(Act::Right); check(style(v, "Motif_00_Fond") == "Choisi" && style(v, "Motif_01_Fond") == "Vif" && image(v, "Motif_01_Case") == "UI/CaseNuit", "la coche reste quand la sélection s'en va");
    v.act(Act::Accept); check(image(v, "Motif_01_Case") == "UI/CaseNuitCochee" && image(v, "Motif_00_Case") == "UI/CaseNuit", "motif choisi");
    v.mouse(Mouse::Click, "Envoi_00"); v.act(Act::Accept); asked(v, "bank.send", {"c:" + friendly, "60", "2", "debt"}, "envoyer à une personne connue");

    // Limites : jour, semaine, compte, envois en route, niveau. Aucune ne laisse partir une demande perdue d'avance.
    const long long left = v.left_today();
    check(left == 840 - whole(state["envoye"]["or"]) && v.left_week() == 3360 - whole(state["envoye"]["total"]), "reste du jour et de la semaine");
    v.type("Somme", std::to_string(left + 1)); v.mouse(Mouse::Click, "Envoi_00"); check(has(text(v, "Avis"), "Limite d’envoi atteinte") && has(text(v, "Avis"), number(left)), "au-delà du jour"); nothing(v, "au-delà du jour");
    v.clock(now + 86400); check(v.left_today() == 840 && has(text(v, "Reste_Jour"), "840"), "la limite revient le lendemain"); verify(v, sheet, "lendemain");
    v.clock(now);
    for (long long pot : {0LL, 1LL, 2LL, 50LL, 103LL, 104LL, 515LL, 100000LL}) {
        v.purse(0, pot);
        const long long top = v.most();
        check(top + v.fee(top) <= pot && (top == left || top + 1 + v.fee(top + 1) > pot), "plus grosse somme pour " + std::to_string(pot));
    }
    v.purse(gold, 50); v.type("Somme", "49"); check(text(v, "EnvoiLigne_04_Valeur") == "or insuffisant", "compte trop léger annoncé"); v.mouse(Mouse::Click, "Envoi_00"); nothing(v, "compte trop léger");
    v.feed("etat", state);
    v.slide("Regle", 1); check(text(v, "Somme") == number(v.most()), "réglette à fond"); v.slide("Regle", 0); check(text(v, "Somme").empty(), "réglette à zéro");
    v.act(Act::Right); check(!text(v, "Somme").empty() && v.focus().on("Montant"), "la somme se règle aux flèches"); v.act(Act::End); check(text(v, "Somme") == number(v.most()), "tout ce que l'on peut envoyer");
    v.act(Act::Left); v.act(Act::Home); check(text(v, "Somme").empty(), "retour à zéro");
    v.person("Nérissane", 7, "Oréa"); v.type("Somme", "5"); v.mouse(Mouse::Click, "Envoi_00"); check(has(text(v, "Avis"), "niveau\u00A08"), "niveau trop bas"); nothing(v, "niveau trop bas");
    v.feed("etat", state);

    // En route : reprendre demande confirmation et rend les frais.
    const Json& way = state["route"].items[0];
    v.mouse(Mouse::Click, "Route_00");
    check(v.dialog().open && has(v.dialog().text, number(whole(way["or"]) + whole(way["frais"]))), "reprendre annonce la somme rendue"); verify(v, sheet, "question de la reprise");
    v.act(Act::Accept); asked(v, "bank.cancel", {way["id"].str()}, "reprendre");
    v.clock(whole(way["arrivee"])); v.mouse(Mouse::Click, "Route_00"); check(!v.dialog().open && text(v, "Avis") == "Cet envoi est déjà arrivé", "trop tard pour reprendre");
    v.clock(now); v.refresh();
    v.mouse(Mouse::Click, "Recu_00"); check(text(v, "Destinataire") == state["recus"].items[0]["de"].str(), "répondre à un envoi reçu");
    v.type("Destinataire", ""); v.mouse(Mouse::Click, "Carnet_01"); check(!text(v, "Destinataire").empty() && v.focus().on("Montant"), "choisir dans le carnet mène à la somme");
    v.type("Destinataire", "zzz"); check(on(v, "Carnet_Vide") && !has(text(v, "Carnet_Vide"), "introuvable"), "un carnet sans ce nom ne dit pas que la personne n'existe pas");
    v.type("Destinataire", ""); reach(v, sheet, "envoyer");
    v.transfers({}); v.arrivals({}); v.served({}); v.guild({}); v.refresh();
    check(on(v, "Route_Vide") && on(v, "Recu_Vide") && on(v, "Carnet_Vide"), "listes vides expliquées"); verify(v, sheet, "envoyer, tout vide"); reach(v, sheet, "envoyer, tout vide");
    std::vector<Transfer> many;
    for (int i = 0; i < 10; ++i) many.push_back({"t" + std::to_string(i), "Aliénor des Digues", "craft_order", 500, 15, now, now + 3600 * i + 60});
    v.transfers(many); v.type("Destinataire", "Taro"); v.type("Somme", "5"); v.mouse(Mouse::Click, "Envoi_00"); check(text(v, "Avis") == "Trop d’envois en route", "dix envois en route"); nothing(v, "dix envois en route");
    v.focus(); v.mouse(Mouse::WheelDown, "Route"); v.mouse(Mouse::Click, "Route_03"); check(v.dialog().open, "la liste défile"); v.act(Act::Accept); asked(v, "bank.cancel", {"t4"}, "le cinquième envoi");
    v.feed("etat", state);

    // ---------------------------------------------------------------- Coffres
    v.show(Bank::kStore); v.refresh();
    const auto& rows = state["coffres"].items;
    check(v.focus().on("Coffre", 0) && v.coffer() && v.coffer()->id == rows[0]["id"].str(), "le premier coffre est choisi");
    for (size_t i = 0; i < rows.size(); ++i) {
        check(v.coffer()->id == rows[i]["id"].str() && text(v, "Tiroir_Nom") == rows[i]["nom"].str(), "la liste montre le contenu en passant");
        verify(v, sheet, "coffre " + rows[i]["nom"].str());
        v.act(Act::Down);
    }
    reach(v, sheet, "coffres");
    for (int i = 0; i < 2; ++i) { v.act(Act::Alt3); verify(v, sheet, "volet"); }
    for (auto pane : {Bank::kBag, Bank::kLedger, Bank::kShare}) { check(v.show_coffer(rows[0]["id"].str(), pane), "ouvrir un volet"); reach(v, sheet, "volet " + std::to_string(int(pane))); }

    // Mettre et prendre, avec les limites du coffre et du jour. « Mine » : le sien ; « Guild » : prendre, 20 piles par jour.
    const std::string ore = "ore_fragment", linked = "quay_map";
    const long long pile = c.catalog.item(ore).stack, day = now / 86400;
    check(!c.catalog.item(linked).tradable && pile > 1, "objets de l'essai");
    std::vector<Coffer> set = {box("a", Coffer::Owner::Me, Right::Own, 4, {{ore, pile * 2 + 1}}), box("b", Coffer::Owner::Guild, Right::Take, 300, {{ore, pile * 100}}),
                               box("c", Coffer::Owner::Other, Right::Put, 40), box("d", Coffer::Owner::Other, Right::Look, 40, {{linked, 1}}), box("e", Coffer::Owner::Me, Right::Own, 40, {{linked, 1}})};
    set[1].taken_day = day; set[1].taken = 18;
    v.coffers(set); v.bag({{ore, pile * 9}, {linked, 1}});
    auto pick = [&](const std::string& coffer, const std::string& zone, const std::string& item) {     // clavier : le coffre, puis l'objet
        v.show_coffer(coffer);
        v.type("Chercher", c.catalog.item(item).name);
        v.refresh();
        check(v.chosen(zone) == item, "objet choisi : " + item + " dans " + coffer);
    };
    pick("a", "Sac", ore); v.mouse(Mouse::Click, "Deposer_00");
    check(v.dialog().open && v.dialog().high == pile * 2 - 1, "déposer s'arrête à la place libre : " + std::to_string(v.dialog().high)); verify(v, sheet, "question du dépôt d'objets");
    check(has(text(v, "Dialogue_Note"), "4"), "places après le dépôt : " + text(v, "Dialogue_Note"));
    v.act(Act::Accept); asked(v, "coffer.put", {"a", ore, std::to_string(pile * 2 - 1)}, "remplir le coffre");
    v.show_coffer("a"); v.type("Chercher", c.catalog.item(ore).name); v.act(Act::Alt1); asked(v, "coffer.put", {"a", ore, std::to_string(pile * 2 - 1)}, "tout déposer d'un geste");
    pick("b", "Contenu", ore); v.mouse(Mouse::Click, "Prendre_00"); check(v.dialog().open && v.dialog().high == pile * 2, "prendre s'arrête aux piles du jour"); v.act(Act::Home); v.act(Act::Accept); asked(v, "coffer.take", {"b", ore, "1"}, "prendre un");
    v.clock(now + 86400); v.mouse(Mouse::Click, "Prendre_00"); check(v.dialog().high == pile * 20, "les piles reviennent le lendemain"); v.act(Act::Back); v.clock(now);
    set[1].taken = 20; v.coffers(set); v.refresh(); check(has(text(v, "Choix_CoffreLigne"), "assez pris"), "limite du jour écrite"); check(style(v, "Prendre_00_Fond") == "EteintVif", "bouton éteint, mais on voit que la sélection y est");
    pick("b", "Sac", linked); check(has(text(v, "Choix_SacLigne"), "lié") && on(v, "Sac_00_Marque"), "objet lié marqué et expliqué"); v.mouse(Mouse::Click, "Deposer_00"); check(text(v, "Avis") == "Cet objet est lié à toi", "objet lié refusé"); nothing(v, "objet lié");
    pick("e", "Sac", linked); v.mouse(Mouse::Click, "Deposer_00"); asked(v, "coffer.put", {"e", linked, "1"}, "un objet lié va dans son propre coffre, sans demander combien");
    pick("d", "Sac", ore); v.mouse(Mouse::Click, "Deposer_00"); check(has(text(v, "Avis"), "regarde"), "coffre à regarder seulement"); nothing(v, "coffre à regarder");
    v.type("Chercher", ""); v.show_coffer("c"); v.refresh(); check(on(v, "Contenu_Vide") && !on(v, "Prendre_00"), "coffre vide expliqué"); reach(v, sheet, "coffre vide");
    v.guard(shut); pick("a", "Contenu", ore); v.mouse(Mouse::Click, "Prendre_00"); check(text(v, "Avis") == "Ton compte est verrouillé", "le verrou bloque les sorties"); nothing(v, "sortie verrouillée"); v.guard({});

    // Au clavier, Entrée sur un coffre passe à son contenu ; à la souris, le coffre reste choisi et rien ne s'ouvre.
    v.type("Chercher", ""); v.show_coffer("a"); v.show(Bank::kStore); v.act(Act::Accept); check(v.focus().on("Contenu"), "Entrée passe au contenu");
    v.show(Bank::kStore); v.mouse(Mouse::Click, "Coffre_00"); check(v.focus().on("Coffre"), "un clic garde le coffre"); v.mouse(Mouse::Click, "Contenu_00"); check(!v.dialog().open && v.focus().on("Contenu"), "puis un clic choisit l'objet");

    // Un premier clic choisit, le second demande combien ; glisser vaut le second.
    v.type("Chercher", ""); v.show_coffer("a"); v.refresh();
    v.mouse(Mouse::Click, "Coffre_00"); v.mouse(Mouse::Click, "Sac_01"); check(!v.dialog().open, "un clic choisit"); v.mouse(Mouse::Click, "Sac_01"); check(v.dialog().open || !v.requests().empty(), "un second clic agit"); v.act(Act::Back); v.requests();
    std::string cell; for (int i = 0; i < 2; ++i) if (v.grab(Focus::name("Sac", i)) == icon(ore)) cell = Focus::name("Sac", i);
    check(!cell.empty() && v.drop(cell, "Contenu_20") && v.dialog().open, "glisser vers une case libre du coffre"); v.act(Act::Accept); check(text(v, "Avis") == kWait, "le même dépôt attend la réponse du premier"); nothing(v, "dépôt déjà parti");
    v.answer("coffer.put", false, ""); v.answer("coffer.put", false, ""); v.answer("coffer.put", false, "");
    check(v.drop(cell, "Contenu_20") && v.dialog().open, "glisser de nouveau"); v.act(Act::Accept); asked(v, "coffer.put", {"a", ore, std::to_string(pile * 2 - 1)}, "déposé en glissant");
    check(v.drop("Contenu_00", "Sac_19") && v.dialog().open, "glisser vers le sac"); v.act(Act::Accept); asked(v, "coffer.take", {"a", ore, std::to_string(pile * 2 + 1)}, "pris en glissant");
    check(v.drop(cell, "Coffre_03") && v.dialog().open && v.coffer()->id == "c", "glisser vers un autre coffre de la liste"); v.act(Act::Back);
    check(!v.drop(cell, "") && !v.drop(cell, "Volet_01") && !v.drop("Fermer", "Contenu"), "glisser ailleurs ne fait rien"); nothing(v, "glisser ailleurs");

    // Agrandir et fermer : prix de la fiche, avertissement, et raisons.
    v.show_coffer("a"); v.refresh();
    check(has(text(v, "Regler_00_Texte"), "60") && style(v, "Regler_01_Fond") == "Eteint", "prix d'agrandissement, fermeture impossible tant qu'il est plein");
    v.mouse(Mouse::Click, "Regler_00"); check(v.dialog().open && has(v.dialog().text, "60") && has(v.dialog().text, "80"), "agrandir : " + v.dialog().text); v.act(Act::Accept); asked(v, "coffer.grow", {"a", "60"}, "agrandir");
    v.mouse(Mouse::Click, "Regler_01"); check(text(v, "Avis") == "Vide d’abord ce coffre", "vider avant de fermer"); nothing(v, "fermer un coffre plein");
    v.coffers({box("f", Coffer::Owner::Me, Right::Own, 240)}); v.refresh();
    v.mouse(Mouse::Click, "Regler_00"); check(text(v, "Avis") == "Ce coffre a déjà sa plus grande taille", "taille maximale");
    v.mouse(Mouse::Click, "Regler_01"); check(v.dialog().open && v.dialog().danger && v.dialog().at == 1, "fermer est un geste lourd"); verify(v, sheet, "question de la fermeture");
    v.act(Act::Accept); nothing(v, "le choix de départ garde le coffre"); v.mouse(Mouse::Click, "Regler_01"); v.act(Act::Right); v.act(Act::Accept); asked(v, "coffer.close", {"f"}, "fermer");
    v.coffers(set); v.show_coffer("b"); v.refresh(); v.mouse(Mouse::Click, "Regler_00"); check(has(text(v, "Avis"), "Fondateur"), "un coffre de guilde dit qui le règle : " + text(v, "Avis")); nothing(v, "régler sans droit");
    v.purse(10, 5000); v.show_coffer("a"); v.refresh(); v.mouse(Mouse::Click, "Regler_00"); check(has(text(v, "Avis"), "50\u00A0or dans ta bourse"), "il manque de l'or en bourse : " + text(v, "Avis")); v.feed("etat", state);

    // Ouvrir : le nom, le propriétaire et le prix du coffre suivant ; le nouveau coffre est ensuite choisi.
    v.show(Bank::kStore); v.refresh(); v.mouse(Mouse::Click, "Ouvrir_00");
    check(on(v, "Nouveau") && !on(v, "Tiroir") && v.focus().on("Nom") && !text(v, "NomCoffre").empty(), "formulaire d'un coffre, nom proposé"); verify(v, sheet, "nouveau coffre"); reach(v, sheet, "nouveau coffre", [&] { if (!on(v, "Nouveau")) v.mouse(Mouse::Click, "Ouvrir_00"); });
    v.type("NomCoffre", "ab"); v.mouse(Mouse::Click, "Creer_00"); check(has(text(v, "Avis"), "3 à 24"), "nom trop court"); nothing(v, "nom trop court");
    v.type("NomCoffre", " Épices et thés "); v.mouse(Mouse::Click, "Creer_00"); check(v.dialog().open && has(v.dialog().text, "200\u00A0or"), "prix du deuxième coffre : " + v.dialog().text); v.act(Act::Accept);
    asked(v, "coffer.open", {"me", "Épices et thés", "200"}, "ouvrir un deuxième coffre");
    Json next = state;
    { Json fresh = rows[0]; Json id; id.kind = Json::String; id.text = "v999"; fresh.set("id", id); next.find("coffres")->items.push_back(fresh); }
    v.feed("etat", next); v.answer("coffer.open", true, "");
    check(v.coffer()->id == "v999" && on(v, "Tiroir"), "le coffre ouvert est choisi");
    v.mouse(Mouse::Click, "Ouvrir_00"); v.mouse(Mouse::Click, "Pour_01"); check(has(text(v, "NomCoffre"), "guilde") && has(text(v, "Creer_00_Texte"), "300"), "coffre de guilde, à son prix"); v.act(Act::Back); check(on(v, "Tiroir"), "retour au coffre");
    v.coffers({}); v.refresh(); check(on(v, "Coffre_Vide") && on(v, "Tiroir_Vide") && !on(v, "Regler_00"), "aucun coffre : expliqué"); verify(v, sheet, "aucun coffre"); v.show(Bank::kStore); check(v.focus().on("Ouvrir"), "aucun coffre : on propose d'en ouvrir un"); reach(v, sheet, "aucun coffre"); v.show(Bank::kStore);
    v.act(Act::Accept); v.act(Act::Down); v.act(Act::Accept); asked(v, "coffer.open", {"me", "Mon coffre", "0"}, "le premier coffre est gratuit : pas de question"); v.feed("etat", state);

    // Partage, droit par droit.
    const std::string mine = rows[0]["id"].str(), who = rows[0]["partage"].fields[0].first;
    v.show_coffer(mine, Bank::kShare);
    check(has(text(v, "Personne_00_Nom"), who.substr(2)) && v.focus().on("Droit", 0), "la personne qui a un droit vient d'abord"); verify(v, sheet, "partage");
    v.mouse(Mouse::Click, "Droit_01"); asked(v, "coffer.share", {mine, who, "look"}, "décocher « déposer » laisse « voir »");
    v.mouse(Mouse::Click, "Droit_00"); asked(v, "coffer.share", {mine, who, ""}, "décocher « voir » retire tout");
    v.mouse(Mouse::Click, "Droit_02"); check(v.dialog().open && has(v.dialog().text, "20"), "laisser prendre demande confirmation"); v.act(Act::Accept); asked(v, "coffer.share", {mine, who, "take"}, "laisser prendre");
    v.type("Invite", "Corail"); check(text(v, "Personne_00_Nom") == "Corail", "un nom écrit s'ajoute à la liste"); v.mouse(Mouse::Click, "Droit_00"); asked(v, "coffer.share", {mine, "c:Corail", "look"}, "partager avec un nom écrit");
    v.answer("coffer.share", false, "Personnage introuvable"); check(text(v, "Avis") == "Personnage introuvable", "refus du partage"); v.opened(); v.act(Act::Down); v.act(Act::Back); check(text(v, "Invite").empty() && !v.closing(), "Échap efface la saisie avant de fermer");
    v.show_coffer(rows[1]["id"].str(), Bank::kShare); check(!on(v, "Partage_Tetes") && has(text(v, "Partage_Vide"), "Fondateur"), "coffre de guilde sans le droit de le régler"); reach(v, sheet, "partage fermé");
    Coffer own = box("g", Coffer::Owner::Guild, Right::Own, 40); own.shared = {{"founder", Right::Take}, {"officer", Right::Take}, {"member", Right::Put}, {"recruit", Right::Look}};
    v.coffers({own}); v.show_coffer("g", Bank::kShare); check(on(v, "Personne_02") && !on(v, "Personne_03"), "trois rangs à régler"); v.mouse(Mouse::Click, "Droit_04"); asked(v, "coffer.share", {"g", "member", "look"}, "droit d'un rang"); verify(v, sheet, "partage de guilde");

    // Hors d'une ville : rien ne passe au comptoir, le verrou et la reprise restent possibles.
    Json away = state; Json none; away.set("ville", none);
    for (auto& r : away.find("coffres")->items) { r.set("contenu", none); }
    v.feed("etat", away);
    for (int tab = 0; tab < Bank::kTabs; ++tab) { v.show(Bank::Tab(tab)); v.refresh(); verify(v, sheet, "hors d'une ville"); reach(v, sheet, "hors d'une ville"); }
    v.show(Bank::kAccount); v.act(Act::Accept); check(text(v, "Avis") == "Il faut être dans une ville", "pas de dépôt hors d'une ville"); nothing(v, "hors d'une ville");
    v.show(Bank::kStore); v.refresh(); check(has(text(v, "Contenu_Vide"), "ville"), "coffre illisible hors d'une ville"); v.mouse(Mouse::Click, "Ouvrir_00"); v.mouse(Mouse::Click, "Creer_00"); nothing(v, "coffre hors d'une ville");
    v.clock(now + 60);                               // des demandes restées sans réponse ne retiennent rien plus de quinze secondes
    v.show(Bank::kSafety); v.act(Act::Accept); v.act(Act::Accept); asked(v, "bank.guard", {"true"}, "verrouiller de loin");
    v.show(Bank::kSend); v.refresh(); v.mouse(Mouse::Click, "Route_00"); v.act(Act::Accept); asked(v, "bank.cancel", {way["id"].str()}, "reprendre de loin"); v.clock(now);

    // Gestes au hasard : jamais une demande mal formée, ni une somme différente de celle affichée.
    v.feed("etat", state);
    std::mt19937 dice(c.seed);
    static const std::map<std::string, size_t> forms = {{"bank.deposit", 1}, {"bank.withdraw", 1}, {"bank.guard", 1}, {"bank.send", 4}, {"bank.cancel", 1}, {"coffer.open", 3}, {"coffer.put", 3}, {"coffer.take", 3},
                                                        {"coffer.share", 3}, {"coffer.grow", 2}, {"coffer.close", 1}};
    std::map<std::string, int> heard;
    std::string title;
    Guard guard;                                                  // verrou et heure du moment : sous verrou, rien ne part que le serveur refuserait
    long long hour = now;
    Json selling = state;
    selling.set("ventes", list({row({{"id", word("t900")}, {"de", word("Vadim")}, {"or", count(1140)}, {"arrivee", count(now + 80000)}})}));
    set[2].lock.shut = true;
    shake(v, c, dice, 15000, "banque au hasard", {"", "Bastorin", "12", "999999999999", "é", "ore", "Un nom de coffre", "zzz", "   "}, [&] {
        for (auto& r : v.requests()) {
            ++heard[r.verb];
            const auto form = forms.find(r.verb);
            check(form != forms.end() && r.args.size() == form->second, "demande bien formée : " + r.verb);
            for (size_t i = 0; form != forms.end() && i < r.args.size(); ++i) check(!r.args[i].empty() || (r.verb == "coffer.share" && i == 2), "argument vide : " + r.verb);
            static const std::set<std::string> stopped = {"bank.send", "bank.withdraw", "coffer.take", "coffer.grow", "coffer.close"};
            if (guard.shut || hour < guard.opens) check(!stopped.count(r.verb) && (r.verb != "coffer.share" || r.args[2].empty()), "sous verrou, demande perdue d'avance : " + r.verb);
            if (r.verb == "bank.send") check(std::to_string(v.fee(std::atoll(r.args[1].c_str()))) == r.args[2] && has(title, number(std::atoll(r.args[1].c_str()))), "somme et frais confirmés");
        }
        title = v.dialog().open ? v.dialog().title : "";
        if (dice() % 60 == 0) { Guard g; g.shut = dice() % 6 == 0; g.opens = dice() % 3 ? 0 : now + 5000; v.guard(guard = g); v.refresh(); }
        else if (dice() % 80 == 0) { v.coffers(dice() % 2 ? set : std::vector<Coffer>()); v.refresh(); }
        else if (dice() % 80 == 0) { v.feed("etat", dice() % 4 ? dice() % 2 ? state : selling : away); guard = {}; }
        else if (dice() % 25 == 0) {                              // un formulaire rempli ou un bouton précis, que le hasard seul trouve trop rarement
            static const std::pair<const char*, Bank::Tab> spots[] = {{"Envoi_00", Bank::kSend}, {"Route_00", Bank::kSend}, {"Regler_00", Bank::kStore}, {"Regler_01", Bank::kStore}, {"Ouvrir_00", Bank::kStore},
                                                                      {"Droit_02", Bank::kStore}, {"Prendre_00", Bank::kStore}, {"Deposer_00", Bank::kStore}, {"Verrou_00", Bank::kSafety}};
            const auto& [widget, tab] = spots[dice() % 9];
            if (v.dialog().open) v.act(Act::Back);
            if (tab == Bank::kStore) v.show_coffer(rows[dice() % rows.size()]["id"].str(), dice() % 2 ? Bank::kShare : Bank::kBag);
            else { v.show(tab); v.refresh(); }
            v.type("Destinataire", dice() % 2 ? "Bastorin" : "Un inconnu"); v.type("Somme", std::to_string(dice() % 900));
            v.mouse(Mouse::Click, widget);
            if (on(v, "Nouveau")) v.mouse(Mouse::Click, "Creer_00");
            title = v.dialog().open ? v.dialog().title : "";
            if (dice() % 2) v.act(Act::Accept);
        }
        else if (dice() % 30 == 0) v.clock(hour = now + static_cast<long long>(dice() % 700000));
    });
    check(heard.size() >= 8, "le hasard atteint la plupart des demandes : " + std::to_string(heard.size()));
    if (heard.size() < 8) for (auto& [verb, n] : heard) check(false, verb + " " + std::to_string(n));
}

}  // namespace aelyra::ui::test
