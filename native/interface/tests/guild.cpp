#include "../guild.h"

#include <algorithm>

#include "../pieces.h"
#include "kit.h"

namespace aelyra::ui::test {

namespace {

using Args = std::vector<std::string>;

struct Bench {
    const Case& c;
    Guild v;
    GuildRules rules;
    long long now;
    explicit Bench(const Case& given) : c(given), v(given.catalog), now(static_cast<long long>(given.data["heure"].num())) { reset(); }
    void reset() {
        check(v.feed("regles", c.data["regles"]) && v.feed("heros", c.data["heros"]) && v.feed("portee", c.data["portee"]), "règles, héros et portée lisibles");
        for (auto& [what, state] : c.data["vue"].fields) check(v.feed(what, state), "état lisible : " + what);
        v.clock(now);
        settle("reprise");
    }
    void settle(const std::string& when) { v.refresh(); verify(v, c.sheet, "guilde, " + when); v.requests(); v.cues(); }
    // Une demande et une seule, avec ces arguments.
    void sent(const std::string& verb, const Args& args, const std::string& when) {
        const auto r = v.requests();
        std::string got;
        for (auto& x : r) { got += " " + x.verb; for (auto& a : x.args) got += " " + a; }
        check(r.size() == 1 && r[0].verb == verb && r[0].args == args, when + " demande" + got);
        verify(v, c.sheet, when);
    }
    void refused(const std::string& why, const std::string& when) {
        check(v.requests().empty() && !v.dialog().open && text(v, "Avis") == why, when + " : « " + text(v, "Avis") + " »");
        verify(v, c.sheet, when);
    }
    // La question est posée, dit ces mots, et n'envoie rien avant le oui.
    void asked(const Args& words, const std::string& when) {
        check(v.dialog().open && v.requests().empty(), when + " : question posée d'abord");
        for (auto& w : words) check((v.dialog().title + " " + v.dialog().text + " " + text(v, "Dialogue_Note")).find(w) != std::string::npos, when + " : la question dit « " + w + " »");
        verify(v, c.sheet, when + ", question");
    }
    void help(const std::string& touch, const std::string& does, const std::string& when) {   // le rappel des touches nomme le geste
        for (int i = 0; i < kHints; ++i) {
            const std::string w = "Aide_" + two(i);
            if (on(v, w) && text(v, w + "_Touche") == touch) { check(text(v, w + "_Texte") == spaced(does), when + " : " + touch + " dit « " + text(v, w + "_Texte") + " »"); return; }
        }
        check(does.empty(), when + " : " + touch + " n'est pas annoncé");
    }
    void yes() { if (v.dialog().at == 1) v.act(Act::Right); v.act(Act::Accept); }
    bool walk(const std::string& zone, int index = 0) {           // au clavier seul, sans jamais nommer le groupe
        std::vector<std::pair<std::string, int>> seen;
        const Act keys[] = {Act::Right, Act::Down, Act::Left, Act::Up};
        std::vector<std::vector<Act>> paths{{}};
        const std::string tab = std::to_string(v.tab());
        for (size_t k = 0; k < paths.size() && k < 4000; ++k) {
            v.show(v.tab()); v.refresh();
            const std::vector<Act> path = paths[k];
            for (Act a : path) v.act(a);
            const std::string at = v.focus().current();
            const std::pair<std::string, int> here{at, v.focus().zone(at).at};
            if (at == zone && here.second == index) { verify(v, c.sheet, "clavier vers " + zone); return true; }
            if (std::find(seen.begin(), seen.end(), here) != seen.end()) continue;
            seen.push_back(here);
            for (Act a : keys) { paths.push_back(path); paths.back().push_back(a); }
        }
        return false;
    }
};

GuildState guild_of(const Json& j, const Case& c) {              // même état que les données, par les fonctions typées
    GuildState g;
    g.id = j["id"].str(); g.name = j["nom"].str(); g.gold = static_cast<long long>(j["or"].num()); g.seats = int(j["places"].num());
    for (auto& m : j["membres"].items) { GuildMember x; x.id = m["id"].str(); x.rank = m["rang"].str(); x.level = int(m["niveau"].num()); x.since = static_cast<long long>(m["depuis"].num()); g.members.push_back(x); }
    for (auto& q : j["demandes"].items) g.requests.push_back({q["id"].str(), q["qui"].str(), static_cast<long long>(q["or"].num()), static_cast<long long>(q["fin"].num())});
    for (auto& [id, n] : j["coffre"].fields) if (c.catalog.items.count(id)) g.chest[id] = static_cast<long long>(n.num());
    for (auto& v : j["victoires"].items) { Victory x; x.boss = v["boss"].str(); x.first = static_cast<long long>(v["premiere"].num()); x.count = 1; x.best = v["meilleur"].num(); x.party = {"c:Nérissane"}; g.victories.push_back(x); }
    for (auto& b : j["exposes"].items) g.shown.push_back(b.str());
    if (j["quartier"].kind == Json::Object) { g.quarters = j["quartier"]["nom"].str(); g.plinths = int(j["quartier"]["socles"].num()); }
    return g;
}

void rank_me(GuildState& g, const std::string& rank) {
    for (auto& m : g.members) if (m.id == "c:Nérissane") m.rank = rank; else if (rank == "founder" && m.rank == "founder") m.rank = "officer";
}

}  // namespace

void guild(const Case& c) {
    check(c.pool("Onglet") == Guild::kTabs && c.pool("Ligne") == Guild::kRows && c.pool("Proche") == Guild::kPeople && c.pool("Action") == Guild::kActions && c.pool("Caisse") == Guild::kTills
              && c.pool("Demande") == Guild::kRequests && c.pool("Case") == Guild::kCols * Guild::kLines && c.pool("Ecrit") == Guild::kMoves && c.pool("Mode") == Guild::kModes,
          "guilde : mêmes nombres de cases dans la fiche et le C++");
    const Json &data = c.data, &view = data["vue"], &mine = view["guilde"];
    Bench b(c);
    Guild& v = b.v;
    const GuildState real = guild_of(mine, c);
    check(!v.feed("guilde", Json()) && !v.feed("regles", Json()) && !v.feed("bourse", Json()), "état illisible refusé");
    {
        Json bad = mine;
        for (auto& [key, value] : bad.fields) if (key == "or") value.number = -1;
        check(!v.feed("guilde", bad), "un trésor négatif est refusé");
        b.settle("après un refus de lecture");
        check(text(v, "Entete_Nom") == mine["nom"].str(), "rien n'a changé");
    }

    // ---------------------------------------------------------------- Tout s'atteint au clavier, onglet par onglet
    const std::vector<std::pair<int, std::vector<std::pair<std::string, int>>>> reach = {
        {Guild::Team, {{"Proche", 0}, {"Proche", 3}, {"Treve", 0}, {"Treve", 1}}},
        {Guild::Members, {{"Ligne", 0}, {"Ligne", int(mine["membres"].items.size())}, {"Nommer", 0}, {"Partir", 0}, {"Action", 0}, {"Action", 3}}},
        {Guild::Treasury, {{"Caisse", 0}, {"Caisse", 2}, {"Demande", 0}, {"Demande", 1}, {"Signer", 0}, {"Signer", 1}, {"Rayon", 0}, {"Rayon", 1}, {"Case", 0}, {"Case", 1}, {"Objet", 0}, {"Banque", 0}, {"Ecrit", 0}, {"Ecrit", 8}}},
        {Guild::Trophies, {{"Ligne", 0}, {"Ligne", 4}, {"Action", 0}, {"Action", 1}}},
        {Guild::Voices, {{"Proche", 0}, {"Proche", 5}, {"Nommer", 0}, {"Reglage", 0}, {"Reglage", 1}, {"Mode", 0}, {"Mode", 2}, {"Action", 0}, {"Action", 2}}}};
    for (auto& [tab, all] : reach) for (auto& [zone, index] : all) {
        v.show(tab); v.refresh();
        check(b.walk(zone, index), "onglet " + std::to_string(tab) + " : " + zone + " " + std::to_string(index) + " s'atteint au clavier");
    }
    for (int i = 0; i < Guild::kTabs; ++i) { v.show(i); v.refresh(); v.act(Act::NextTab); check(v.tab() == (i + 1) % Guild::kTabs, "onglet suivant"); v.act(Act::PrevTab); check(v.tab() == i, "onglet précédent"); }

    // ---------------------------------------------------------------- Le choix se voit et l'aide nomme le geste, sur chaque groupe
    struct Spot { int tab; std::string zone; int index; std::string mark, state, does; };
    for (auto& s : std::vector<Spot>{
             {Guild::Team, "Proche", 1, "Proche_01_Fond", "Choisi", "Régler sa voix"}, {Guild::Team, "Treve", 1, "Treve_01_Fond", "Survol", "Changer"},
             {Guild::Members, "Ligne", 1, "Ligne_01_Fond", "Choisi", "Ses gestes"}, {Guild::Members, "Nommer", 0, "Nommer_00_Fond", "Vif", "Inviter"}, {Guild::Members, "Partir", 0, "Partir_00_Fond", "Vif", "Quitter"},
             {Guild::Members, "Action", 1, "Action_01_Fond", "EteintVif", "Rétrograder"}, {Guild::Members, "Action", 3, "Action_03_Fond", "EteintVif", "Transmettre"},
             {Guild::Treasury, "Caisse", 0, "Caisse_00_Fond", "Vif", "Déposer"}, {Guild::Treasury, "Caisse", 2, "Caisse_02_Fond", "Vif", "Demander"}, {Guild::Treasury, "Demande", 1, "Demande_01_Fond", "Choisi", "Ses gestes"},
             {Guild::Treasury, "Rayon", 0, "Rayon_00_Halo", "Vif", "Choisir"}, {Guild::Treasury, "Rayon", 1, "Rayon_01_Halo", "Vif", "Choisir"}, {Guild::Treasury, "Case", 1, "Case_01_Fond", "Choisie", "Prendre"},
             {Guild::Treasury, "Objet", 0, "Objet_00_Fond", "Vif", "Prendre"}, {Guild::Treasury, "Banque", 0, "Banque_00_Fond", "Vif", "Ouvrir la banque"}, {Guild::Treasury, "Ecrit", 2, "Ecrit_02_Fond", "Survol", ""},
             {Guild::Trophies, "Ligne", 1, "Ligne_01_Fond", "Choisi", "Ses gestes"}, {Guild::Trophies, "Action", 0, "Action_00_Fond", "Vif", "Ranger"}, {Guild::Trophies, "Action", 1, "Action_01_Fond", "EteintVif", "Avancer"},
             {Guild::Voices, "Reglage", 1, "Reglage_01_Fond", "Survol", "Changer"}, {Guild::Voices, "Mode", 0, "Mode_00_Fond", "Survol", "Choisir"}, {Guild::Voices, "Mode", 1, "Mode_01_Fond", "Choisi", "Choisir"},
             {Guild::Voices, "Nommer", 0, "Nommer_00_Fond", "Vif", "Trouver"}, {Guild::Voices, "Action", 1, "Action_01_Fond", "Vif", "Bloquer"}}) {
        b.reset(); v.show(s.tab); v.refresh(); b.walk(s.zone, s.index);
        const std::string when = "onglet " + std::to_string(s.tab) + ", " + s.zone + " " + std::to_string(s.index);
        check(style(v, s.mark) == s.state, when + " : le choix se voit (" + style(v, s.mark) + ")");
        b.help("Entrée", s.does, when);
    }
    b.reset(); v.show(Guild::Treasury); b.settle("coffre de loin");
    check(style(v, "Case_00_Fond") == "ChoisieLoin", "l'objet choisi reste marqué, mais le choix est ailleurs");
    v.device(Device::Touch); check(style(v, "Case_00_Fond") == "Choisie", "au doigt, l'objet touché garde sa pleine marque"); v.device(Device::Keyboard);

    // ---------------------------------------------------------------- Équipe : l'état réel de chaque protection
    b.reset(); v.show(Guild::Team); b.settle("équipe");
    check(text(v, "Proche_00_Nom") == data["heros"]["nom"].str() && text(v, "Proche_00_Etat") == "Toi" && text(v, "Proche_01_Etat") == "Trêve", "mon équipe, moi d'abord");
    check(text(v, "Treve_00_Dit") == "Protection active" && style(v, "Treve_00_Etat") == "Non", "protégé au départ");
    b.walk("Treve", 0); v.act(Act::Accept);
    b.asked({"10\u00A0s", "même choix"}, "autoriser les dégâts"); b.yes();
    b.sent("truce.damage", {"party", "true"}, "autoriser les dégâts");
    Truce t; t.zone = "Frontière"; t.allowed = true; t.open = {b.now + 10, 0};
    v.truce(t); b.settle("trêve en attente");
    check(text(v, "Treve_00_Dit") == "Ouvert dans 10\u00A0s" && style(v, "Treve_00_Dit") == "Attente" && style(v, "Treve_00_Etat") == "Oui", "ouverture annoncée : " + text(v, "Treve_00_Dit"));
    v.clock(b.now + 7); check(text(v, "Treve_00_Dit") == "Ouvert dans 3\u00A0s", "le compte à rebours avance seul"); verify(v, c.sheet, "compte à rebours");
    v.clock(b.now + 10); check(text(v, "Treve_00_Dit") == "Ouvert de ton côté" && text(v, "Treve_00_Detail").find("l’acceptent aussi") != std::string::npos, "ouvert, si l'autre l'accepte aussi");
    v.team({{"c:Nérissane", 14, false, ""}, {"c:Ondine", 22, true, ""}, {"c:Vadim", 21, false, ""}}); b.settle("un allié ouvert");
    check(text(v, "Proche_01_Etat") == "Coups réels" && text(v, "Proche_02_Etat") == "Trêve" && text(v, "Treve_00_Detail").find("Ondine") != std::string::npos, "on sait avec qui les coups sont réels");
    b.walk("Treve", 0); v.act(Act::Accept); b.sent("truce.damage", {"party", "false"}, "remettre la protection, sans question");
    t.open = {0, 0}; t.fighting_until = b.now + 18; v.truce(t); b.settle("combat");
    b.walk("Treve", 1); v.act(Act::Accept); b.refused("Impossible en combat", "autoriser en combat");
    v.clock(b.now + 18); v.act(Act::Accept); b.asked({"dans la guilde"}, "fin du combat"); v.act(Act::Back);
    v.team({}); b.settle("sans équipe"); check(on(v, "Gens_Vide"), "sans équipe, l'écran le dit");

    // ---------------------------------------------------------------- Membres : ce que mon rang permet
    b.reset(); v.show(Guild::Members); b.settle("membres");
    check(text(v, "Ligne_00_Nom") == "Ondine" && text(v, "Ligne_00_A") == "Fondateur", "la liste suit les rangs");
    check(v.show_person("c:Taro") && v.chosen() == "c:Taro", "montrer une personne");
    v.act(Act::Accept); check(v.focus().on("Action", 0), "Entrée mène à ses gestes");
    v.act(Act::Accept); b.refused("Il faut être Fondateur", "promouvoir en officier");
    check(text(v, "Action_00_Note") == "Il faut être Fondateur" && style(v, "Action_00_Note") == "Refus" && style(v, "Action_00_Fond") == "EteintVif", "le bouton impossible dit quel rang il faut");
    v.act(Act::Down); v.act(Act::Down); v.act(Act::Accept);
    b.asked({"Exclure Taro", "nouvelle invitation"}, "exclure"); check(v.dialog().danger && v.dialog().at == 1, "exclure part de Annuler");
    v.act(Act::Accept); check(v.requests().empty(), "Entrée sur Annuler ne demande rien");
    v.act(Act::Accept); b.yes(); b.sent("guild.kick", {"c:Taro"}, "exclure");
    v.show_person("c:Halcyon"); b.walk("Ligne", 0); v.show_person("c:Ondine"); v.act(Act::Accept); v.act(Act::Down); v.act(Act::Down); v.act(Act::Accept);
    b.refused("Tu ne peux exclure qu’un rang inférieur", "exclure plus haut que soi");
    v.show_person("c:Nérissane"); check(!v.show_person("c:Nérissane"), "pas de fiche à montrer pour soi-même");
    v.show(Guild::Members); v.act(Act::Alt2); check(v.editing() == "Nom", "R ouvre le champ du nom");
    v.type("Nom", " Aliénor des Digues "); b.walk("Nommer", 0);
    v.type("Nom", " Aliénor des Digues "); v.mouse(Mouse::Click, "Nommer_00"); b.sent("guild.invite", {"c:Aliénor des Digues"}, "inviter par nom");
    v.answer("guild.invite", false, "Invitation impossible"); b.settle("invitation refusée"); check(text(v, "Avis") == "Invitation impossible" && text(v, "Nom") == " Aliénor des Digues ", "le nom reste pour corriger");
    v.mouse(Mouse::Click, "Nommer_00"); b.sent("guild.invite", {"c:Aliénor des Digues"}, "inviter après correction"); v.answer("guild.invite", true, ""); b.settle("invitation partie"); check(text(v, "Nom").empty() && text(v, "Avis") == "L’invitation est partie.", "le champ se vide");
    v.type("Nom", "Taro"); v.mouse(Mouse::Click, "Nommer_00"); b.sent("guild.invite", {"c:Taro"}, "inviter Taro"); v.type("Nom", "Basi"); v.answer("guild.invite", true, "");
    check(text(v, "Nom") == "Basi" && text(v, "Avis") == "L’invitation est partie.", "le nom suivant, déjà commencé, reste"); v.type("Nom", "");
    v.mouse(Mouse::Click, "Nommer_00"); check(v.editing() == "Nom" && v.requests().empty(), "sans nom, le bouton ouvre le champ");
    b.walk("Partir", 0); v.act(Act::Accept); b.asked({"Quitter " + real.name}, "quitter"); check(v.dialog().danger, "quitter part de Annuler"); b.yes(); b.sent("guild.leave", {}, "quitter");

    GuildState g = real;
    rank_me(g, "founder"); v.guild(g); v.show(Guild::Members); b.settle("fondateur");
    for (auto& [who, can] : std::vector<std::pair<std::string, std::string>>{{"c:Halcyon", "Peut retirer 300\u00A0or par jour et tout faire, sauf changer les rangs."}, {"c:Taro", "Peut décorer, soigner les animaux, déposer et entrer dans les domaines."}})
        check(v.show_person(who) && text(v, "Carte_Texte") == can, who + " : « " + text(v, "Carte_Texte") + " »");
    v.show(Guild::Members); b.walk("Ligne", 0); check(text(v, "Carte_Texte") == "Tu peux tout faire et retirer l’or sans limite.", "mes droits : « " + text(v, "Carte_Texte") + " »");
    struct Step { std::string who; int button; Args words, args; };
    for (auto& s : std::vector<Step>{{"c:Taro", 0, {"Taro passe Officier", "exclure", "300\u00A0or par jour"}, {"guild.promote", "c:Taro", "officer"}}, {"c:Taro", 1, {"Taro redescend Recrue"}, {"guild.promote", "c:Taro", "recruit"}},
                                     {"c:Bastorin", 0, {"Bastorin passe Membre"}, {"guild.promote", "c:Bastorin", "member"}}, {"c:Halcyon", 1, {"Halcyon redescend Membre"}, {"guild.promote", "c:Halcyon", "member"}},
                                     {"c:Halcyon", 2, {"Exclure Halcyon"}, {"guild.kick", "c:Halcyon"}}, {"c:Taro", 3, {"Transmettre la guilde à Taro", "tu passeras Officier", "Tu ne pourras pas revenir en arrière sans son accord"}, {"guild.promote", "c:Taro", "founder"}}}) {
        v.show_person(s.who); v.act(Act::Accept);
        for (int i = 0; i < s.button; ++i) v.act(Act::Down);
        v.act(Act::Accept); b.asked(s.words, s.args[0] + " " + s.who);
        check(v.dialog().danger == (s.button >= 2), "le geste sans retour part de Annuler");
        b.yes(); b.sent(s.args[0], {s.args.begin() + 1, s.args.end()}, s.args[0] + " " + s.who);
    }
    v.show_person("c:Halcyon"); v.act(Act::Accept); v.act(Act::Accept); b.refused("Rien au-dessus, sauf transmettre la guilde", "promouvoir un officier");
    v.show_person("c:Bastorin"); v.act(Act::Accept); v.act(Act::Down); v.act(Act::Accept); b.refused("Recrue est le premier rang", "rétrograder une recrue");
    b.walk("Partir", 0); v.act(Act::Accept); b.refused("Transmets d’abord la guilde", "le fondateur quitte");
    g.members = {{"c:Nérissane", "founder", 14, b.now - 100, -1, ""}}; g.guests.clear(); g.estates = 1; v.guild(g); b.settle("seul");
    check(text(v, "Partir_00_Texte") == "Dissoudre", "seul, on peut dissoudre"); b.walk("Partir", 0); v.act(Act::Accept); b.refused("Vends d’abord les domaines de la guilde", "dissoudre avec un domaine");
    g.estates = 0; v.guild(g); b.settle("sans domaine"); v.act(Act::Accept); b.asked({"Dissoudre", "pour toujours"}, "dissoudre"); b.yes(); b.sent("guild.disband", {}, "dissoudre");

    // Une personne peut perdre ou garder une ligne : celle qu'on lit ne change pas quand la liste bouge.
    b.reset(); v.show_person("c:Taro"); g = real; g.members.insert(g.members.begin(), {"c:Abel", "officer", 5, b.now, 1, ""}); v.guild(g); b.settle("un membre de plus");
    check(v.chosen() == "c:Taro", "la fiche ouverte reste la même");
    check(v.show_person("c:Abel") && text(v, "Ligne_01_C").find("en jeu") != std::string::npos, "connecté, si la donnée existe : " + text(v, "Ligne_01_C"));

    // ---------------------------------------------------------------- Trésor
    b.reset(); v.show(Guild::Treasury); b.settle("trésor");
    const long long gold = static_cast<long long>(view["bourse"]["or"].num());
    check(text(v, "Tresor_Or") == number(real.gold) + "\u00A0or" && v.focus().on("Caisse", 0), "or du trésor");
    v.act(Act::Accept); b.asked({"appartient à la guilde", "Il te restera " + number(gold - 1) + "\u00A0or"}, "déposer");
    v.type("Dialogue_Nombre", "250"); b.asked({"Il te restera " + number(gold - 250) + "\u00A0or"}, "déposer 250"); v.act(Act::Accept); b.sent("guild.deposit_gold", {"250"}, "déposer 250");
    v.act(Act::Accept); v.type("Dialogue_Nombre", "99999999"); v.act(Act::Accept); b.sent("guild.deposit_gold", {std::to_string(gold)}, "déposer au plus sa bourse");
    v.act(Act::Down); v.act(Act::Accept); b.asked({"300\u00A0or", number(real.gold - 300)}, "retirer"); v.act(Act::Accept); b.sent("guild.withdraw", {"300"}, "retirer la limite du rang");
    v.act(Act::Accept); v.type("Dialogue_Nombre", "5000"); check(v.dialog().value == 300, "jamais plus que la limite"); v.act(Act::Back);
    v.act(Act::Down); v.act(Act::Accept); b.asked({"Ondine peut signer", number(real.gold - 301)}, "demander"); v.type("Dialogue_Nombre", "2000"); v.act(Act::Accept); b.sent("guild.ask", {"2000"}, "demander au-delà");
    g = real; g.taken_day = b.now / 86400; g.taken = 180; v.guild(g); b.settle("déjà 180 retirés"); check(text(v, "Caisse_01_Note") == "Jusqu’à 120\u00A0or sans signature", "reste du jour : " + text(v, "Caisse_01_Note"));
    g.taken = 300; v.guild(g); b.settle("limite atteinte"); check(text(v, "Caisse_01_Note") == spaced("Limite du jour atteinte : 300\u00A0or"), "limite atteinte : " + text(v, "Caisse_01_Note"));
    v.clock((b.now / 86400 + 1) * 86400); check(text(v, "Caisse_01_Note") == "Jusqu’à 300\u00A0or sans signature", "la limite repart à minuit, sans autre rafraîchissement");
    b.reset(); v.show(Guild::Treasury); b.settle("demandes");

    // Signer : le montant montré est le montant envoyé.
    const GuildRequest *high = nullptr, *own = nullptr;
    for (auto& q : real.requests) (q.who == "c:Ondine" ? high : own) = &q;
    check(high && own && real.requests.size() == 2, "deux demandes dans la partie d'essai");
    b.walk("Demande", real.requests[0].id == own->id ? 0 : 1); v.act(Act::Accept); check(v.focus().on("Signer", 0), "Entrée mène à ses gestes");
    v.act(Act::Accept); b.refused(spaced("Il faut un rang sans limite : Fondateur"), "deux officiers ne suffisent pas");
    b.walk("Demande", real.requests[0].id == high->id ? 0 : 1); v.act(Act::Accept); v.act(Act::Accept);
    b.asked({number(high->gold) + "\u00A0or", "Ondine"}, "signer"); check(v.dialog().danger, "signer part de Annuler"); b.yes(); b.sent("guild.sign", {high->id, std::to_string(high->gold)}, "signer");
    v.act(Act::Up); check(v.focus().on("Demande"), "retour aux demandes");
    v.act(Act::Alt1); b.asked({"Refuser la demande d’Ondine", number(high->gold)}, "refuser"); b.yes(); b.sent("guild.refuse", {high->id}, "refuser");
    g = real; g.requests = {{"ask9", "c:Nérissane", 700, b.now + 50}}; v.guild(g); b.settle("ma demande"); b.walk("Demande", 0);
    check(text(v, "Demande_00_Nom") == "Ta demande" && text(v, "Signer_00_Note") == "Une autre personne doit signer" && text(v, "Caisse_02_Note") == "Tu as déjà une demande en attente", "ma demande attend quelqu'un d'autre");
    v.act(Act::Alt1); b.asked({"700\u00A0or"}, "annuler ma demande"); b.yes(); b.sent("guild.refuse", {"ask9"}, "annuler ma demande");
    v.clock(b.now + 51); check(on(v, "Demande_Vide") && !on(v, "Demande_00"), "une demande passée s'efface à l'heure"); verify(v, c.sheet, "demande passée");

    // Coffre et sac
    b.reset(); v.show(Guild::Treasury); b.walk("Case", 0); const std::string first = real.chest.begin()->first;
    v.act(Act::Accept); b.asked({"ton sac"}, "prendre"); v.type("Dialogue_Nombre", "2"); v.act(Act::Accept);
    { const auto r = v.requests(); check(r.size() == 1 && r[0].verb == "guild.take" && real.chest.count(r[0].args[0]) && r[0].args[1] == "2", "prendre deux exemplaires"); }
    b.walk("Rayon", 1); v.act(Act::Accept); b.settle("mon sac"); b.walk("Case", 0); v.act(Act::Accept); b.asked({"appartiendra à la guilde"}, "déposer un objet"); v.act(Act::Accept);
    { const auto r = v.requests(); check(r.size() == 1 && r[0].verb == "guild.deposit_item" && c.catalog.item(r[0].args[0]).tradable && r[0].args[1] == "1", "déposer un objet du sac"); }
    v.act(Act::End); v.act(Act::Accept); check(v.requests().empty() && text(v, "Avis") == "Cet objet est lié à toi", "un objet lié ne se dépose pas : " + text(v, "Avis"));
    b.walk("Rayon", 0); v.act(Act::Accept); b.walk("Banque", 0); v.act(Act::Accept); b.sent("ouvrir_ecran", {"Banque"}, "ouvrir la banque");
    for (const char* rank : {"member", "recruit"}) {
        g = real; rank_me(g, rank); v.guild(g); v.show(Guild::Treasury); b.settle(std::string("trésor, ") + rank);
        v.act(Act::Down); v.act(Act::Accept); b.refused("Il faut être Officier", "retirer sans le droit");
        check(text(v, "Objet_00_Texte") == "Prendre" && text(v, "Objet_00_Note") == "Il faut être Officier", "prendre au coffre dit le rang");
    }

    // ---------------------------------------------------------------- Trophées
    b.reset(); v.show(Guild::Trophies); b.settle("trophées");
    check(text(v, "Ligne_00_A") == "Socle\u00A01" && v.chosen() == real.shown[0], "les socles d'abord, dans leur ordre");
    check(text(v, "Ligne_00_C") == "Jour\u00A0" + number(real.victories[0].first / 86400 + 1), "date de la première fois");
    v.act(Act::Alt1); b.sent("guild.exhibit", {real.shown.begin() + 1, real.shown.end()}, "ranger la première"); v.answer("guild.exhibit", false, "");
    b.walk("Ligne", 1); v.act(Act::Right); v.act(Act::Down); v.act(Act::Accept); b.sent("guild.exhibit", {real.shown[1], real.shown[0]}, "avancer d'un socle"); v.answer("guild.exhibit", false, "");
    b.walk("Ligne", 2); { Args all = real.shown; all.push_back(v.chosen()); v.act(Act::Accept); check(v.focus().on("Action", 0) && v.requests().empty(), "Entrée mène aux gestes et ne range rien");
                          v.act(Act::Accept); b.sent("guild.exhibit", all, "exposer une de plus"); v.answer("guild.exhibit", false, ""); }
    g = real; g.plinths = int(g.shown.size()); v.guild(g); b.settle("socles pris"); v.act(Act::Accept); b.refused("Tous les socles sont pris", "exposer sans place");
    g.plinths = 0; g.quarters.clear(); g.shown.clear(); v.guild(g); b.settle("sans quartier"); v.act(Act::Accept); b.refused("Il faut un quartier général", "exposer sans quartier général");
    rank_me(g, "member"); v.guild(g); b.settle("membre"); v.act(Act::Accept); b.refused("Il faut être Officier", "exposer sans le droit");
    g.shown = {real.shown[0]}; v.guild(g); b.walk("Ligne", 0); v.act(Act::Alt1); b.refused("Il faut être Officier", "ranger sans le droit");
    g.shown.clear(); g.victories.clear(); v.guild(g); b.settle("aucune victoire"); check(on(v, "Table_Vide") && !on(v, "Ligne_00"), "aucune victoire : l'écran le dit");

    // Des gestes plus rapides que le serveur s'ajoutent ; répéter celui qui attend ne le défait pas.
    b.reset(); v.show(Guild::Trophies); b.settle("gestes rapides");
    const Args &two_up = real.shown, none;
    check(two_up.size() == 2 && real.victories.size() >= 4 && real.plinths > 2, "deux victoires exposées, deux autres à exposer");
    b.help("F", "Ranger", "trophée exposé");
    v.act(Act::Alt1); b.sent("guild.exhibit", {two_up[1]}, "ranger la première");
    v.act(Act::Alt1); b.refused(kWait, "ranger la même avant la réponse");
    v.guild(real); b.settle("un état arrive pour une autre raison");
    v.act(Act::Down); v.act(Act::Alt1); b.sent("guild.exhibit", none, "ranger la seconde avant la réponse");
    v.answer("guild.exhibit", true, ""); v.answer("guild.exhibit", true, ""); b.settle("deux réponses, pas encore d'état");
    v.act(Act::Alt1); b.refused(kWait, "ranger la seconde avant l'état");
    v.act(Act::Down); b.help("F", "Exposer", "trophée à exposer"); const std::string third = v.chosen(); v.act(Act::Alt1); b.sent("guild.exhibit", {third}, "les deux rangées ne reviennent pas");
    v.answer("guild.exhibit", false, "Non"); g = real; g.shown.clear(); v.guild(g); b.settle("socles vides");
    v.show_person("c:Taro"); v.show(Guild::Trophies); v.act(Act::Alt1); { const Args one{v.chosen()}; b.sent("guild.exhibit", one, "après un refus, l'état du serveur fait foi"); }
    v.act(Act::Alt1); b.refused(kWait, "exposer deux fois la même");
    v.clock(b.now + 15); v.act(Act::Alt1); { const Args one{v.chosen()}; b.sent("guild.exhibit", one, "une réponse perdue ne bloque pas pour toujours"); }
    v.answer("guild.exhibit", false, ""); v.answer("guild.exhibit", false, "");
    b.reset(); g = real; g.plinths = 2; v.guild(g); v.show(Guild::Trophies); v.act(Act::Alt1); b.sent("guild.exhibit", {two_up[1]}, "libérer un socle");
    b.walk("Ligne", 2); { const Args after{two_up[1], v.chosen()}; v.act(Act::Alt1); b.sent("guild.exhibit", after, "le socle libéré se reprend aussitôt"); }
    b.walk("Ligne", 3); v.act(Act::Alt1); b.refused("Tous les socles sont pris", "le socle demandé compte déjà");
    v.answer("guild.exhibit", false, ""); v.answer("guild.exhibit", false, "");
    g.plinths = 3; g.shown.push_back(third); v.guild(g); b.settle("trois exposées"); b.walk("Ligne", 2); v.act(Act::Accept); v.act(Act::Down);
    v.act(Act::Accept); b.sent("guild.exhibit", {two_up[0], third, two_up[1]}, "avancer"); v.act(Act::Accept); b.sent("guild.exhibit", {third, two_up[0], two_up[1]}, "avancer encore");
    v.act(Act::Accept); b.refused(kWait, "déjà demandée sur le premier socle");

    // ---------------------------------------------------------------- Voix
    b.reset(); v.show(Guild::Voices); b.settle("voix");
    const Json& speak = view["voix"];
    check(on(v, "Proche_00_Jauge") && text(v, "Proche_00_Etat") == "Parle", "la voix la plus forte d'abord");
    const std::string loud = v.chosen();
    v.act(Act::Alt1); b.sent("voice.mute", {loud, "true"}, "couper le son");
    b.walk("Action", 1); v.act(Act::Accept); b.sent("voice.block", {loud, "true"}, "bloquer");
    b.walk("Action", 2); v.act(Act::Accept); b.asked({"Signaler la voix", "ne s’annule pas"}, "signaler"); check(v.dialog().danger, "signaler part de Annuler"); b.yes(); b.sent("voice.report", {loud}, "signaler");
    const std::string hushed = speak["coupes"].items[0].str();
    b.walk("Nommer", 0); v.type("Nom", hushed.substr(2)); v.mouse(Mouse::Click, "Nommer_00"); check(v.chosen() == hushed && v.requests().empty(), "trouver une personne");
    v.act(Act::Alt1); b.sent("voice.mute", {hushed, "false"}, "rétablir le son");
    v.type("Nom", "Halcyon"); v.mouse(Mouse::Click, "Nommer_00"); check(v.tab() == Guild::Voices && v.chosen() == "c:Halcyon", "trouver un membre reste dans la voix");
    b.settle("personne cherchée"); b.walk("Proche", 0); v.show(Guild::Voices);
    v.type("Nom", "Halcyon"); v.mouse(Mouse::Click, "Nommer_00"); v.act(Act::Accept); v.act(Act::Down); v.act(Act::Down); v.act(Act::Accept);
    b.refused("Voix pas entendue depuis 2\u00A0min", "signaler sans avoir entendu");
    v.type("Nom", "Nérissane"); v.mouse(Mouse::Click, "Nommer_00"); b.refused("C’est ton propre nom", "se chercher soi-même");
    b.reset(); v.show(Guild::Voices); b.walk("Reglage", 0); v.act(Act::Accept); b.sent("voice.set", {"false", "false"}, "couper la voix");
    v.act(Act::Down); v.act(Act::Accept); b.refused(kWait, "la voix qu'on vient de couper ne se rouvre pas"); v.answer("voice.set", false, "");
    v.act(Act::Accept); b.sent("voice.set", {"true", "true"}, "entendre les adversaires");
    b.walk("Mode", 0); v.act(Act::Accept); b.sent("choisir_voix", {"whisper"}, "choisir le murmure"); check(text(v, "Voix_Etat").find("Murmure, jusqu’à 3\u00A0m") != std::string::npos, "portée dite : " + text(v, "Voix_Etat"));
    b.walk("Mode", 2); v.act(Act::Accept); b.refused("On ne crie pas ici", "crier en ville");
    v.show(Guild::Team); v.show(Guild::Voices); VoiceState off; v.voice(off); b.settle("voix coupée"); check(on(v, "Gens_Vide") && style(v, "Reglage_00_Etat") == "Non", "voix coupée : personne autour");
    b.walk("Reglage", 1); v.act(Act::Accept); b.refused("Active d’abord la voix", "adversaires sans voix"); b.walk("Reglage", 0); v.act(Act::Accept); b.sent("voice.set", {"true", "false"}, "activer la voix");
    v.hero("c:Nérissane", "Nérissane", "axe", 4); b.settle("niveau 4"); v.act(Act::Accept); b.refused("La voix s’ouvre au niveau\u00A05", "trop jeune");
    off.on = true; off.silenced_until = b.now + 3600; v.voice(off); b.settle("voix sanctionnée"); check(text(v, "Voix_Etat").find("coupée encore 1\u00A0h") != std::string::npos, "voix sanctionnée : " + text(v, "Voix_Etat"));
    b.reset(); v.show(Guild::Voices); v.clock(b.now + 121); verify(v, c.sheet, "deux minutes plus tard"); b.walk("Action", 2); v.act(Act::Accept);
    check(v.dialog().open == (text(v, "Action_02_Note") == "Prévient l’équipe du jeu"), "la fenêtre de signalement se ferme à l'heure"); if (v.dialog().open) v.act(Act::Back);

    // La fiche ouverte reste à la même personne : un geste ne passe jamais à la voix suivante de la liste.
    b.reset(); VoiceState talk; talk.on = true; talk.modes = {{"speech", "Voix normale", 12, true}};
    talk.speakers = {{"c:Ondine", "speech", 22, .9, b.now}, {"c:Taro", "speech", 18, .4, b.now}};
    VoiceState gone = talk; gone.speakers.erase(gone.speakers.begin());
    for (const bool keyboard : {true, false}) {
        v.show(Guild::Team); v.voice(talk); v.show(Guild::Voices); b.settle("deux voix"); check(v.chosen() == "c:Ondine", "la plus forte d'abord");
        if (keyboard) b.walk("Action", 1);
        v.voice(gone); b.settle("elle s'éloigne"); check(v.chosen() == "c:Ondine" && text(v, "Carte_Nom") == "Ondine" && text(v, "Proche_01_Note") == "Pas entendue récemment", "la fiche ouverte reste la sienne : " + v.chosen());
        if (keyboard) v.act(Act::Accept); else v.mouse(Mouse::Click, "Action_01");
        b.sent("voice.block", {"c:Ondine", "true"}, "bloquer celle qui s'éloigne"); v.answer("voice.block", false, "");
    }
    v.show(Guild::Team); v.voice(talk); v.show(Guild::Voices); b.walk("Action", 0); v.voice({}); b.settle("la voix se coupe pendant le choix"); check(v.chosen() == "c:Ondine", "même voix coupée, le geste garde sa cible");
    v.show(Guild::Voices); v.voice(gone); b.settle("retour des voix"); v.mouse(Mouse::Click, "Proche_00"); v.voice(gone); b.settle("une autre choisie");
    check(v.chosen() == "c:Taro" && !on(v, "Proche_01"), "une autre choisie, la première quitte la liste");
    v.show(Guild::Team); b.walk("Proche", 3); v.show(Guild::Voices); b.settle("de l'équipe aux voix"); check(v.chosen() == "c:Taro" && !on(v, "Proche_01"), "un équipier choisi n'entre pas dans les voix");

    // ---------------------------------------------------------------- Sans guilde
    b.reset(); v.purse(1000, {});
    { Json none; none.kind = Json::Object; check(v.feed("guilde", none), "sans guilde, l'état est vide"); }
    for (int tab : {int(Guild::Members), int(Guild::Treasury), int(Guild::Trophies)}) {
        v.show(tab); b.settle("sans guilde");
        check(on(v, "VueFonder") && on(v, "Gens_Vide") && !on(v, "VueTable") && !on(v, "VueTresor") && text(v, "Entete_Nom") == "Sans guilde", "sans guilde : fonder ou être invité");
    }
    check(b.walk("Fonder", 0), "fonder s'atteint au clavier");
    v.act(Act::Accept); check(v.editing() == "NomGuilde", "sans nom, fonder ouvre le champ");
    v.act(Act::Alt2); check(v.editing() == "NomGuilde", "R aussi");
    v.type("NomGuilde", "ab"); v.act(Act::Accept); b.refused("Le nom compte de 3 à 24 lettres", "nom trop court");
    v.type("NomGuilde", " Vent d’Est "); v.act(Act::Accept); b.asked({"Vent d’Est", "100\u00A0or"}, "fonder"); b.yes(); b.sent("guild.create", {"Vent d’Est"}, "fonder");
    v.answer("guild.create", false, "Ce nom est déjà pris"); b.settle("nom pris"); check(text(v, "NomGuilde") == " Vent d’Est ", "le nom reste pour corriger");
    v.purse(40, {}); b.settle("bourse légère"); v.act(Act::Accept); b.refused("Il te manque 60\u00A0or", "fonder sans or");
    v.invites({{"guild7", "Les Gens du Flanc", 4, 20, b.now + 600}, {"guild8", "Complet", 20, 20, b.now + 600}}); b.settle("deux invitations");
    check(b.walk("Proche", 0) && text(v, "Proche_00_Nom") == "Les Gens du Flanc", "l'invitation s'atteint au clavier"); v.act(Act::Accept);
    b.asked({"Rejoindre Les Gens du Flanc", "Recrue"}, "rejoindre"); b.yes(); b.sent("guild.accept", {"guild7"}, "rejoindre");
    b.walk("Proche", 1); v.act(Act::Accept); b.refused("La guilde est complète", "rejoindre une guilde pleine");
    v.clock(b.now + 601); check(on(v, "Gens_Vide") && !on(v, "Proche_00"), "une invitation passée s'efface à l'heure"); verify(v, c.sheet, "invitation passée");
    v.show(Guild::Team); b.settle("équipe sans guilde"); v.show(Guild::Voices); b.settle("voix sans guilde"); check(on(v, "VueVoix") && !on(v, "VueFonder"), "la voix ne demande pas de guilde");

    // ---------------------------------------------------------------- Extrêmes
    g = real; g.name = "Les Très Longues Lanternes"; g.gold = 999999999; g.custody = 19999999; g.seats = 100; g.taken = 0; g.moves.clear(); g.requests.clear(); g.guests.clear();
    for (int i = 0; i < 90; ++i) {
        const std::string id = "c:Personne au nom fort long " + std::to_string(i);
        g.members.push_back({id, i % 3 ? "recruit" : "officer", 60, 0, i % 2, "axe"});
        if (i < 50) g.moves.push_back({b.now - i * 7000, i % 2 ? 123456789 : -123456789, id, i % 3 ? "" : first, i % 2 ? "guild_deposit" : "guild_withdraw", i % 5 ? "" : "c:Personne au nom fort long 1"});
        if (i < 12) g.requests.push_back({"ask" + std::to_string(i + 500), id, 999999999, b.now + 86400 * 3});
        if (i < 30) g.guests.push_back({"c:Invité " + std::to_string(i), b.now + i * 60});
    }
    for (auto& [id, item] : c.catalog.items) g.chest[id] = 999999;
    std::vector<Mate> mates{{"c:Nérissane", 60, false, "axe"}};
    for (int i = 0; i < 9; ++i) mates.push_back({"c:Personne au nom fort long " + std::to_string(i), 60, i % 2 == 0, "axe"});
    for (int tab = 0; tab < Guild::kTabs; ++tab) {
        v.clock(b.now); v.guild(g); v.team(mates); v.show(tab); b.settle("extrême " + std::to_string(tab));
        for (Act a : {Act::End, Act::Home, Act::PageDown, Act::PageUp}) { v.act(a); verify(v, c.sheet, "extrême " + std::to_string(tab)); v.requests(); }
    }

    // ---------------------------------------------------------------- Gestes au hasard, dans des états qui changent
    b.reset();
    std::mt19937 dice(c.seed);
    const std::vector<std::string> ranks = {"founder", "officer", "member", "recruit"};
    const std::set<std::string> verbs = {"guild.create", "guild.invite", "guild.accept", "guild.leave", "guild.disband", "guild.kick", "guild.promote", "guild.deposit_gold", "guild.deposit_item", "guild.withdraw", "guild.take",
                                         "guild.ask", "guild.sign", "guild.refuse", "guild.exhibit", "truce.damage", "voice.set", "voice.mute", "voice.block", "voice.report", "choisir_voix", "ouvrir_ecran"};
    shake(v, c, dice, 2500, "guilde au hasard", {"", "Taro", "zz", "Vent d’Est", "é", "Halcyon", "12", "999999999999"}, [&] {
        for (auto& r : v.requests()) {
            check(verbs.count(r.verb), "demande connue : " + r.verb);
            for (auto& a : r.args) check(!a.empty() && a != "#" && a.find('\n') == std::string::npos, "argument entier dans " + r.verb);
        }
        const unsigned r = unsigned(dice() % 60);
        if (r == 0) { GuildState x = real; rank_me(x, ranks[dice() % 4]); v.guild(x); }
        else if (r == 1) v.guild({});
        else if (r == 2) v.guild(g);
        else if (r == 3) v.invites({{"guild7", "Les Gens du Flanc", 4, 20, b.now + 600}});
        else if (r == 4) v.clock(b.now + static_cast<long long>(dice() % 90000));
        else if (r == 5) v.team(dice() % 2 ? mates : std::vector<Mate>());
        else if (r == 6) v.feed("voix", view["voix"]);
        else if (r == 7) v.feed("guilde", mine);
        else return;
        v.refresh();
    });
}

}  // namespace aelyra::ui::test
