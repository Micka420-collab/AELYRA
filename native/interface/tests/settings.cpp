#include "../settings.h"
#include "kit.h"

namespace aelyra::ui::test {

namespace {

using Values = std::map<std::string, std::string>;

Values pairs(const Json& data) {
    Values out;
    for (auto& [key, v] : data.fields) out[key] = v.str();
    return out;
}

// L'hôte réduit à l'essentiel : il applique ce qui est demandé, garde ce qui est réglé, puis redonne les valeurs.
struct Host {
    Settings s;
    const Sheet& sheet;
    Values live, kept;
    std::vector<Request> asked;
    std::string listening, fails;                                 // fails : valeur que la machine n'arrive pas à appliquer

    Host(const Case& c, const std::string& name) : s(c.catalog), sheet(c.sheet), live(pairs(c.data["valeurs"][name])), kept(live) {
        check(s.feed("table", c.data["table"]), "réglages : table lisible");
        check(s.feed("machine", c.data["machines"][name]), "réglages : machine lisible");
        check(s.feed("valeurs", c.data["valeurs"][name]), "réglages : valeurs lisibles");
    }
    void pump() {
        for (int turn = 0; turn < 4; ++turn) {
            const auto list = s.requests();
            if (list.empty()) return;
            for (auto& r : list) {
                asked.push_back(r);
                if (r.verb == "capturer") { check(r.args.size() == 1, "capturer : un argument"); listening = r.args[0]; continue; }
                const bool known = r.args.size() == 2 && live.count(r.args[0]) > 0;
                check(known && (r.verb == "regler" || r.verb == "essayer"), "demande inconnue : " + r.verb);
                if (!known) continue;
                if (r.args[1] == fails && !fails.empty()) { s.answer(r.verb, false, "L’écran ne suit pas."); continue; }
                live[r.args[0]] = r.args[1];
                if (r.verb == "regler") kept[r.args[0]] = r.args[1];
                check(s.values(live), "l'écran accepte ce qu'il a demandé : " + r.args[0] + " " + r.args[1]);
                s.refresh();
            }
        }
        check(false, "les demandes ne s'arrêtent pas");
    }
    void act(Act a) { s.act(a); pump(); verify(s, sheet, "réglages, touche"); }
    void click(const std::string& w) { s.mouse(Mouse::Enter, w); s.mouse(Mouse::Click, w); pump(); verify(s, sheet, "réglages, clic " + w); }
    void show(const std::string& key) { check(s.show(key), "montrer " + key); verify(s, sheet, "montrer " + key); }
    void hear(const std::string& name) { s.caught(name); pump(); verify(s, sheet, "touche " + name); }
    void at(long long time) { s.clock(time); pump(); verify(s, sheet, "réglages, heure"); }
    std::vector<Request> since() { std::vector<Request> r; r.swap(asked); return r; }
};

bool same(const Request& r, const std::string& verb, const std::string& a, const std::string& b) { return r.verb == verb && r.args.size() == 2 && r.args[0] == a && r.args[1] == b; }

Json json(const std::string& text) { Json j; check(JsonReader::parse(text, j), "essai lisible : " + text); return j; }

// Tout ce qui se choisit s'atteint aux flèches, sans changer aucune valeur. Chaque page : son premier réglage, le dernier, ses groupes.
void reach(const Case& c) {
    struct Page { std::string first, last; std::vector<std::pair<std::string, int>> zones; };
    const std::vector<Page> pages = {
        {"profil", "images_max", {{"Profil", 5}, {"Detail", 6}, {"Ecran", 5}}},
        {"son_general", "sous_titres", {{"OptionG", 3}, {"OptionD", 3}}},
        {"touche.avancer", "touche.parler_guilde", {{"ActeG", 28}, {"ActeD", 32}}},
        {"taille_texte", "effets_secousse", {{"OptionG", 3}, {"OptionD", 3}}},
        {"langue", "effets_allies", {{"OptionG", 3}, {"OptionD", 3}}}};
    Host h(c, "reference");
    h.live["images_max"] = "60"; h.live["sous_titres"] = "non"; h.live["touche.parler_guilde"] = "M"; h.live["sous_titres_grands"] = "oui"; h.live["aide_touches"] = "non"; h.live["effets_secousse"] = "50"; h.live["effets_allies"] = "discrets";
    h.s.values(h.live);
    h.s.refresh();
    const Values before = h.live;
    for (auto& page : pages) {
        const bool keys = page.zones[0].first == "ActeG";
        std::set<std::pair<std::string, int>> seen, wanted = {{"Defaut", 0}, {"Retablir", 0}};
        for (auto& [zone, n] : page.zones) for (int i = 0; i < n; ++i) wanted.insert({zone, i});
        auto here = [&] { const std::string z = h.s.focus().current(); seen.insert({z, h.s.focus().zone(z).at}); };
        for (int column = 0; column < (keys ? 4 : 1); ++column) {
            h.show(page.first);
            h.act(Act::Home);
            for (int k = 0; k < column; ++k) h.act(Act::Right);
            here();
            for (int k = 0; k < 30; ++k) { h.act(Act::Down); here(); }
        }
        h.show(page.last);                                        // « Revenir » suit la ligne choisie, et n'existe que si elle a changé
        h.act(Act::Down);
        here();
        for (auto& [zone, i] : seen) check(wanted.count({zone, i}) == 1, "au clavier : choix inattendu " + zone + " " + std::to_string(i));
        for (auto& [zone, i] : wanted) check(seen.count({zone, i}) == 1, "au clavier : jamais atteint : " + zone + " " + std::to_string(i));
        check(seen == wanted, "au clavier : " + std::to_string(seen.size()) + " choix atteints sur " + std::to_string(wanted.size()) + ", page de " + page.first);
        h.act(Act::NextTab);
    }
    check(h.live == before && h.since().empty(), "parcourir les réglages ne change rien");
}

void profiles(const Case& c) {
    Host h(c, "reference");
    h.click("Profil_04");
    auto asked = h.since();
    check(asked.size() == 7 && same(asked[0], "regler", "profil", "4"), "un profil règle les six familles");
    for (const char* k : {"ombres", "vegetation", "effets", "textures", "eclairage", "distance"}) check(h.kept[k] == "4", std::string("profil cinématique : ") + k);
    check(!h.s.dialog().open && text(h.s, "Profil_04_Etat") == "Choisi", "sans détail modifié, aucun avertissement");
    h.click("Profil_04");
    check(h.since().empty(), "choisir le profil en cours ne demande rien");

    h.show("ombres");
    h.act(Act::Left);
    asked = h.since();
    check(asked.size() == 1 && same(asked[0], "regler", "ombres", "3"), "flèche gauche : un cran de moins");
    check(text(h.s, "Profil_04_Etat") == "Choisi, détail modifié" && on(h.s, "Detail_00_Marque"), "le détail modifié est signalé");
    h.click("Profil_01");
    check(h.s.dialog().open && h.since().empty(), "changer de profil demande avant de remplacer un détail");
    h.act(Act::Back);
    check(h.kept["profil"] == "4" && h.kept["ombres"] == "3", "refuser garde tout");
    h.click("Profil_01");
    h.act(Act::Left);
    h.act(Act::Accept);
    h.act(Act::Back);
    check(h.kept["profil"] == "4", "flèche gauche va sur Annuler");
    h.click("Profil_01");
    h.act(Act::Right);
    h.act(Act::Accept);
    check(h.kept["profil"] == "1" && h.kept["ombres"] == "1" && h.kept["textures"] == "1", "accepter applique le profil");

    // Le bouton « Revenir » ramène un détail au profil, pas à la valeur du premier jour.
    h.show("effets");
    h.act(Act::Right);
    h.since();
    h.act(Act::Alt1);
    asked = h.since();
    check(asked.size() == 1 && same(asked[0], "regler", "effets", "1"), "un détail revient au niveau du profil");

    // Petite machine : un niveau impossible n'est jamais demandé.
    Host m(c, "modeste");
    check(m.live["eclairage"] == "1" && !m.s.dialog().open, "départ possible sur une petite machine");
    m.click("Profil_04");
    check(m.kept["profil"] == "4" && m.kept["eclairage"] == "1" && m.kept["ombres"] == "4", "le profil s'arrête à ce que la carte sait faire");
    check(text(m.s, "Profil_04_Etat") == "Choisi", "un plafond de la machine n'est pas un détail modifié");
    m.show("eclairage");
    m.since();
    m.act(Act::Right);
    check(m.since().empty() && on(m.s, "Avis"), "un niveau impossible est expliqué, pas demandé");
    check(text(m.s, "Fiche_Alerte").find("carte graphique") != std::string::npos, "la fiche dit pourquoi");
}

void trials(const Case& c) {
    Host h(c, "reference");
    h.at(1000);
    h.show("fenetre");
    h.act(Act::Right);                                            // de « sans bord » à « fenêtre »
    auto asked = h.since();
    check(asked.size() == 1 && same(asked[0], "essayer", "fenetre", "fenetre") && h.s.trying(), "un affichage s'essaie avant d'être gardé");
    check(h.live["fenetre"] == "fenetre" && h.kept["fenetre"] == "sans_bord", "rien n'est gardé pendant l'essai");
    check(h.s.dialog().open && h.s.dialog().at == 1, "le choix de départ est « Revenir »");
    check(text(h.s, "Dialogue_Note").find("15") != std::string::npos, "quinze secondes au départ");
    h.at(1009);
    check(text(h.s, "Dialogue_Note").find("6") != std::string::npos, "le compte descend : " + text(h.s, "Dialogue_Note"));
    h.at(1014);
    check(h.s.trying() && h.since().empty(), "à quatorze secondes, l'essai tient");
    h.at(1015);
    asked = h.since();
    check(asked.size() == 1 && same(asked[0], "regler", "fenetre", "sans_bord") && !h.s.trying() && !h.s.dialog().open, "à quinze secondes, tout revient seul");
    check(h.live["fenetre"] == "sans_bord", "l'ancien affichage est appliqué");
    h.at(1100);
    check(h.since().empty(), "le retour n'a lieu qu'une fois");

    h.act(Act::Right);
    h.act(Act::Left);                                             // déjà sur « Revenir », dessiné à gauche
    h.act(Act::Right);
    h.act(Act::Accept);
    asked = h.since();
    check(asked.size() == 2 && same(asked[1], "regler", "fenetre", "fenetre") && h.kept["fenetre"] == "fenetre", "« Garder » enregistre");
    h.at(1200);
    check(h.kept["fenetre"] == "fenetre" && h.since().empty(), "un affichage gardé ne revient plus");

    h.show("resolution");
    h.act(Act::Left);
    check(h.live["resolution"] == "1920x1080" && h.s.trying(), "la résolution s'essaie aussi");
    h.act(Act::Back);
    check(h.kept["resolution"] == "2560x1440" && h.live["resolution"] == "2560x1440" && !h.s.closing(), "Échap revient en arrière sans fermer");
    h.since();
    h.fails = "1920x1080";
    h.act(Act::Left);
    asked = h.since();
    check(!h.s.trying() && !h.s.dialog().open && asked.size() == 2 && same(asked[1], "regler", "resolution", "2560x1440"), "un affichage refusé par la machine revient aussitôt");
    h.fails.clear();
    // Une horloge remontée en arrière ne doit pas prolonger l'essai sans fin.
    h.at(5000);
    h.act(Act::Left);
    h.at(4000);
    check(!h.s.trying() && h.live["resolution"] == "2560x1440", "une heure qui recule met fin à l'essai");

    Host b(c, "reference");
    b.show("resolution");
    b.act(Act::Left);
    check(b.since().empty() && on(b.s, "Avis"), "sans bord, la résolution est celle du bureau, et l'écran le dit");
    // Sans horloge avant l'essai, le compte part de la première seconde reçue.
    b.show("fenetre");
    b.act(Act::Left);
    b.at(77);
    check(b.s.trying(), "première seconde de l'essai");
    b.at(92);
    check(!b.s.trying(), "quinze secondes après la première");
}

void values(const Case& c) {
    Host h(c, "reference");
    h.show("son_musique");
    h.act(Act::Right);
    check(h.since().empty(), "au maximum, une réglette ne demande rien");
    for (int i = 0; i < 30; ++i) h.act(Act::Left);
    check(h.kept["son_musique"] == "0" && h.since().size() == 20, "vingt pas de cinq jusqu'à zéro");
    check(h.s.slide("OptionGBarre_01", 0.52), "la réglette suit le doigt");
    h.pump();
    check(h.kept["son_musique"] == "50", "elle s'arrête sur un pas : " + h.kept["son_musique"]);
    check(!h.s.slide("OptionGBarre_01", 1.5) && !h.s.slide("OptionGBarre_01", std::strtod("nan", nullptr)) && !h.s.slide("OptionDBarre_02", 0.5) && !h.s.slide("Barre", 0.5), "une réglette absente ou hors de ses bornes ne répond pas");
    h.click("OptionGMoins_01");
    h.show("son_general");
    for (int i = 0; i < 20; ++i) h.act(Act::Left);
    h.show("son_effets");
    check(text(h.s, "Fiche_Alerte").find("général") != std::string::npos, "le volume général coupé est rappelé");
    h.act(Act::Left);
    check(h.kept["son_effets"] == "95", "et n'empêche pas de régler le reste");

    h.show("sous_titres");
    check(on(h.s, "Apercu") && on(h.s, "Apercu_Normal"), "les sous-titres se montrent");
    h.show("sous_titres_grands");
    h.act(Act::Accept);
    check(h.kept["sous_titres_grands"] == "oui" && on(h.s, "Apercu_Grand") && !on(h.s, "Apercu_Normal"), "Entrée agrandit, l'aperçu suit");
    h.show("sous_titres");
    h.act(Act::Accept);
    check(h.kept["sous_titres"] == "non" && !on(h.s, "Apercu"), "sans sous-titres, pas d'aperçu");
    h.show("sous_titres_grands");
    h.since();
    h.act(Act::Accept);
    check(h.since().empty() && on(h.s, "Avis"), "agrandir demande d'abord des sous-titres");

    h.show("couleurs");
    for (const char* v : {"protanopie", "deuteranopie", "tritanopie"}) { h.act(Act::Right); check(h.kept["couleurs"] == v, std::string("couleurs : ") + v); }
    h.act(Act::Right);
    check(h.kept["couleurs"] == "tritanopie", "aux flèches, la liste s'arrête au bout");
    h.act(Act::Accept);
    check(h.kept["couleurs"] == "aucune", "Entrée reprend au début");
    h.show("effets_secousse");
    h.act(Act::Left);
    check(h.kept["effets_secousse"] == "95", "la force des secousses se règle");
    h.show("mouvements");
    h.act(Act::Accept);
    h.since();
    h.show("effets_secousse");
    h.act(Act::Left);
    check(h.kept["mouvements"] == "oui" && h.since().empty() && on(h.s, "Avis"), "sans mouvements, plus de secousses à régler, et l'écran le dit");
    h.show("langue");
    h.since();
    h.act(Act::Accept);
    check(h.since().empty() && on(h.s, "Avis"), "une seule langue : rien à changer, et l'écran le dit");
}

void keys(const Case& c) {
    Host h(c, "reference");
    h.show("touche.sauter");
    h.act(Act::Accept);
    check(h.s.capturing() && h.listening == "clavier" && on(h.s, "Capture"), "Entrée écoute la prochaine touche");
    h.hear("Gamepad_FaceButton_Bottom");
    check(h.s.capturing() && style(h.s, "Capture_Avis") == "Refus", "un bouton de manette ne va pas au clavier");
    check(on(h.s, "Aide_00") && text(h.s, "Aide_00_Texte") == "Annuler", "au clavier, B et Échap annulent, et l'aide du bas le dit");
    h.hear("Inconnue");
    check(h.s.capturing(), "une touche sans nom est refusée, l'écoute continue");
    h.act(Act::Down);
    check(h.s.capturing() && h.s.focus().on("ActeG"), "pendant l'écoute, les touches ne déplacent rien");
    h.since();
    h.hear("K");
    auto asked = h.since();
    check(asked.size() == 2 && asked[0].verb == "capturer" && asked[0].args[0].empty() && same(asked[1], "regler", "touche.sauter", "K"), "la touche est prise, l'écoute s'arrête");
    check(!h.s.capturing() && h.listening.empty() && h.kept["touche.sauter"] == "K", "sauter se fait avec K");
    check(!h.s.caught("K") && h.since().empty(), "hors écoute, une touche ne change rien");
    h.act(Act::Accept);
    h.hear("K");
    check(h.since().size() == 2 && !h.s.dialog().open, "redonner la même touche ne demande rien de plus");
    h.act(Act::Accept);
    h.hear("Escape");
    check(!h.s.capturing() && h.kept["touche.sauter"] == "K", "Échap annule l'écoute");

    // Conflit : l'action concernée est nommée, et l'échange garde une touche à chacune.
    h.act(Act::Accept);
    h.hear("J");
    check(h.s.dialog().open && h.s.dialog().text.find("Journal") != std::string::npos, "le conflit nomme l'action : " + h.s.dialog().text);
    h.act(Act::Back);
    check(h.kept["touche.sauter"] == "K" && h.kept["touche.journal"] == "J", "refuser l'échange garde les deux");
    h.act(Act::Accept);
    h.hear("J");
    h.act(Act::Accept);
    check(h.kept["touche.sauter"] == "J" && h.kept["touche.journal"] == "K", "les deux actions échangent leurs touches");

    // Sans touche à donner en échange, l'autre action perd la sienne, et la question part de « Annuler ».
    h.kept["touche.parler"] = "";
    h.s.values(h.kept);
    h.show("touche.parler");
    check(text(h.s, "Fiche_Alerte").find("Aucune touche") != std::string::npos, "une action sans touche le dit");
    h.act(Act::Accept);
    h.hear("E");
    check(h.s.dialog().open && h.s.dialog().danger && h.s.dialog().at == 1, "reprendre une touche est signalé");
    h.act(Act::Right);
    h.act(Act::Accept);
    check(h.kept["touche.parler"] == "E" && h.kept["touche.interagir"].empty(), "la touche change d'action");
    h.act(Act::Alt3);
    check(h.kept["touche.parler"].empty(), "retirer une touche");
    h.show("touche.interagir");
    h.act(Act::Alt1);
    check(h.kept["touche.interagir"] == "E", "la touche de départ revient");

    // Manette : boutons seuls ou tenus avec LT et RT, stick non modifiable.
    h.show("bouton.sauter");
    h.act(Act::Accept);
    check(h.listening == "manette", "la colonne de droite écoute la manette");
    check(!on(h.s, "Aide_00"), "B peut être le nouveau bouton : l'aide du bas ne promet pas qu'il annule");
    h.hear("K");
    check(h.s.capturing(), "une touche du clavier ne va pas à la manette");
    h.hear("Gamepad_LeftTrigger");
    check(h.s.capturing(), "LT seul ne suffit pas");
    h.hear("Gamepad_LeftTrigger+Gamepad_DPad_Up");
    check(h.kept["bouton.sauter"] == "Gamepad_LeftTrigger+Gamepad_DPad_Up", "une combinaison se garde");
    h.act(Act::Accept);
    h.act(Act::Back);
    check(h.s.capturing(), "B peut être le nouveau bouton : il n'annule pas l'écoute");
    h.hear("Gamepad_Special_Right");
    check(!h.s.capturing(), "Menu annule l'écoute");
    h.show("bouton.avancer");
    h.since();
    h.act(Act::Accept);
    check(!h.s.capturing() && h.since().empty() && on(h.s, "Avis"), "le stick ne se change pas");

    h.show("touche.sauter");
    h.act(Act::Accept);
    h.click("Capture_Vider");
    check(!h.s.capturing() && h.kept["touche.sauter"].empty(), "« Aucune touche » vide la case");
    h.act(Act::Accept);
    h.click("Capture_Annuler");
    check(!h.s.capturing() && h.listening.empty(), "« Annuler » arrête l'écoute");

    Host m(c, "modeste");
    m.show("bouton.sauter");
    m.act(Act::Accept);
    check(!m.s.capturing() && on(m.s, "Avis"), "sans manette branchée, rien à écouter");

    // Un fichier de l'appareil peut porter deux fois la même touche : l'écran le signale sans le corriger seul.
    Host d(c, "reference");
    d.live["touche.carte"] = "J";
    d.s.values(d.live);
    d.show("touche.carte");
    check(text(d.s, "Fiche_Alerte").find("Journal") != std::string::npos && d.since().empty(), "deux actions sur une touche : signalé, rien de changé");
}

// Ce que le jeu ne sait pas encore faire se voit, avec sa raison, et rien ne part.
void closed(const Case& c) {
    Host h(c, "reference");
    const std::string later = "Pas encore possible dans cette version du jeu";
    Machine m;
    m.native = "2560x1440"; m.screens = {"1920x1080", "2560x1440"}; m.pad = true;
    for (const char* k : {"son_musique", "ombres", "touche.carte", "bouton.sauter"}) m.impossible[k][""] = later;
    h.s.machine(m);
    h.s.refresh();
    auto stays = [&](const std::string& key, const std::string& when) {
        check(h.since().empty() && !h.s.capturing() && !h.s.dialog().open && text(h.s, "Fiche_Alerte") == later, "fermé, " + when + " : " + key);
    };
    h.show("son_musique");
    for (Act a : {Act::Left, Act::Right, Act::Alt1}) { h.act(a); stays("son_musique", "touche"); }
    check(!h.s.slide("OptionGBarre_01", 2) && h.s.slide("OptionGBarre_01", 0.5), "la réglette répond");
    h.pump();
    stays("son_musique", "réglette");
    h.act(Act::Up);
    h.s.cues();
    for (double part : {0.2, 0.3, 0.4, 0.5}) h.s.slide("OptionGBarre_01", part);
    check(h.s.cues() == std::vector<std::string>{"Refuser"}, "une réglette fermée ne refuse qu'une fois pendant que la souris glisse");
    stays("son_musique", "souris qui glisse");
    check(on(h.s, "Avis") && text(h.s, "OptionG_01_Mesure") == text(h.s, "OptionG_00_Mesure"), "la raison se lit et la valeur ne bouge pas");
    for (const char* k : {"touche.carte", "bouton.sauter"}) {
        h.show(k);
        for (Act a : {Act::Accept, Act::Alt3, Act::Alt1}) { h.act(a); stays(k, "touche"); }
    }
    h.show("touche.potion");
    h.act(Act::Accept);
    h.hear("N");
    check(h.kept["touche.potion"] == "N" && !h.s.dialog().open, "une action fermée ne garde pas sa touche pour elle");
    h.show("touche.carte");
    check(text(h.s, "Fiche_Alerte") == later, "ni ne se dit en conflit");
    h.show("profil");
    h.click("Profil_04");
    check(h.kept["profil"] == "4" && h.kept["ombres"] == "2" && h.kept["effets"] == "4" && text(h.s, "Profil_04_Etat") == "Choisi", "un profil laisse un détail fermé où il est");
    check(h.s.feed("machine", json(R"({"native":"1920x1080","impossible":{"touche.carte":{"":"Non."}}})")) && !h.s.feed("machine", json(R"({"native":"1920x1080","impossible":{"touche.rien":{"":"Non."}}})")), "une touche peut être fermée, une action inconnue non");
}

void restore(const Case& c) {
    const Values start = pairs(c.data["valeurs"]["reference"]);
    const std::vector<std::pair<std::string, Values>> tabs = {
        {"profil", {{"profil", "4"}, {"ombres", "0"}, {"echelle", "75"}, {"synchro", "oui"}, {"images_max", "60"}}},
        {"son_general", {{"son_general", "10"}, {"son_joueurs", "0"}, {"sous_titres", "non"}}},
        {"touche.avancer", {{"touche.avancer", "M"}, {"bouton.carte", ""}, {"touche.parler", "Add"}}},
        {"contraste", {{"contraste", "oui"}, {"taille_texte", "130"}, {"effets_flashs", "reduit"}}},
        {"langue", {{"aide_touches", "non"}, {"courir", "basculer"}}}};
    Host h(c, "reference");
    for (auto& t : tabs) for (auto& [key, v] : t.second) h.live[key] = v;
    h.kept = h.live;
    check(h.s.values(h.live), "valeurs modifiées");
    Values wanted = h.live;
    for (auto& [key, changed] : tabs) {
        h.show(key);
        check(h.s.focus().zone("Retablir").count == 1, "rétablir est proposé : " + key);
        h.since();
        h.click("Retablir_00");
        check(h.s.dialog().open && h.since().empty(), "rétablir demande confirmation : " + key);
        h.act(Act::Accept);                                       // le choix de départ est « Annuler »
        check(h.kept == wanted, "refuser ne rétablit rien : " + key);
        h.click("Retablir_00");
        h.click("Dialogue_Oui");
        for (auto& change : changed) wanted[change.first] = start.at(change.first);
        if (key == "profil") for (const char* k : {"ombres", "vegetation", "effets", "textures", "eclairage", "distance"}) wanted[k] = start.at(k);
        check(h.kept == wanted, "seul cet onglet est rétabli : " + key);
        check(h.s.focus().zone("Retablir").count == 0, "plus rien à rétablir : " + key);
    }
    check(h.kept == start, "tout est revenu comme au premier jour");
    // Un onglet qui contient un affichage le remet à l'essai, avec le même compte à rebours.
    h.live["fenetre"] = "plein"; h.live["resolution"] = "1280x720"; h.live["synchro"] = "oui";
    h.kept = h.live;
    h.s.values(h.live);
    h.at(2000);
    h.show("fenetre");
    h.click("Retablir_00");
    h.click("Dialogue_Oui");
    check(h.s.trying() && h.kept["synchro"] == "non" && h.kept["fenetre"] == "plein" && h.live["resolution"] == "2560x1440", "l'affichage d'origine s'essaie, le reste est gardé");
    h.at(2015);
    check(h.live["fenetre"] == "plein" && h.live["resolution"] == "1280x720", "sans réponse, les deux reviennent");
}

void refusals(const Case& c) {
    Settings s(c.catalog);
    s.refresh();
    verify(s, c.sheet, "réglages sans table");
    check(on(s, "Vide") && !s.show("ombres") && !s.values({{"ombres", "1"}}), "sans table, l'écran le dit et ne règle rien");
    for (const char* cut : {"onglets", "groupes", "niveaux", "reglages", "actions", "touches", "schema_version", "confirmation_s"}) {
        Json t = c.data["table"];
        t.set(cut, Json());
        check(!s.feed("table", t), std::string("table refusée sans ") + cut);
    }
    check(on(s, "Vide"), "une table refusée ne laisse rien derrière elle");
    Host h(c, "reference");
    h.s.view().take();
    for (const char* bad : {R"({"ombres":"5"})", R"({"ombres":2})", R"({"son_general":"101"})", R"({"son_general":""})", R"({"son_general":"-5"})", R"({"synchro":"peut-être"})", R"({"resolution":"grand"})",
                            R"({"inconnu":"1"})", R"({"touche.sauter":"Gamepad_DPad_Up"})", R"({"bouton.avancer":"Gamepad_DPad_Up"})", R"({"touche.voler":"K"})", R"({"synchro":"oui","ombres":"9"})", "[]", "3"})
        check(!h.s.feed("valeurs", json(bad)), std::string("valeurs refusées : ") + bad);
    for (const char* bad : {R"({"native":"x"})", R"({"native":"1920x1080","resolutions":["1920"]})", R"({"native":"1920x1080","impossible":{"rien":{"1":"Non."}}})", R"({"native":"1920x1080","impossible":{"ombres":{"1":""}}})"})
        check(!h.s.feed("machine", json(bad)), std::string("machine refusée : ") + bad);
    check(!h.s.feed("montrer", json(R"({"cle":"rien"})")) && !h.s.feed("touche", json(R"({"touche":"K"})")), "réglage inconnu, touche sans écoute");
    h.s.refresh();
    check(h.s.view().take().empty() && h.s.value("synchro") == "non", "une donnée refusée ne change rien");
    check(h.s.feed("montrer", json(R"({"cle":"touche.carte"})")) && on(h.s, "PageCommandes"), "un réglage se montre par son nom");
}

}  // namespace

void settings(const Case& c) {
    check(c.pool("Profil") == Settings::kProfiles && c.pool("Detail") == Settings::kDetail && c.pool("Ecran") == Settings::kScreen && c.pool("OptionG") == Settings::kCards && c.pool("OptionD") == Settings::kCards
              && c.pool("ActeG") == Settings::kActs * 2 && c.pool("ActeD") == Settings::kMoreActs * 2 && c.pool("Onglet") == Settings::kTabs,
          "réglages : mêmes nombres de cases dans la fiche et le C++");
    reach(c);
    profiles(c);
    trials(c);
    values(c);
    keys(c);
    closed(c);
    restore(c);
    refusals(c);

    // Gestes au hasard : ce que l'écran demande reste possible, et ce qu'il montre reste ce qui est en vigueur.
    std::mt19937 dice(c.seed);
    for (const char* name : {"reference", "modeste"}) {
        Host h(c, name);
        const Json& no = c.data["machines"][name]["impossible"];
        const std::vector<std::string> heard = {"K", "J", "E", "Escape", "LeftMouseButton", "Gamepad_DPad_Up", "Gamepad_LeftTrigger", "Gamepad_RightTrigger+Gamepad_DPad_Up", "Gamepad_Special_Right", "Inconnue", ""};
        long long time = 100;
        for (int turn = 0; turn < 60; ++turn) {
            shake(h.s, c, dice, 6, std::string("réglages au hasard, ") + name, {""}, [&] {
                h.pump();
                if (h.s.capturing() && dice() % 3 == 0) h.hear(heard[dice() % heard.size()]);
                if (dice() % 4 == 0) h.at(time += dice() % 6);
                for (auto& r : h.since()) if (r.args.size() == 2) check(!no[r.args[0]].find(r.args[1]), "demande impossible sur cette machine : " + r.args[0]);
                for (auto& [key, v] : h.live) check(h.s.value(key) == v, "l'écran montre ce qui est en vigueur : " + key);
                check(h.s.trying() || h.live == h.kept, "hors essai, ce qui est en vigueur est gardé");
                check(!h.s.trying() || h.s.dialog().open, "un essai montre toujours sa question");
                check(h.s.capturing() == !h.listening.empty(), "l'hôte écoute quand l'écran attend, et seulement là");
            });
        }
        h.at(time += 100);
        check(!h.s.trying(), "aucun essai ne reste sans réponse");
    }
}

}  // namespace aelyra::ui::test
