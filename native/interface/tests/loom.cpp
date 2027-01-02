#include <algorithm>
#include <numeric>

#include "../loom.h"
#include "../screens.h"
#include "kit.h"

namespace aelyra::ui::test {

namespace {

constexpr const char* kOther = "Cet arbre est celui d’une autre école";

std::string image(Screen& s, const std::string& widget) { const Change* c = s.view().find(widget, Prop::Image); return c ? c->text : ""; }
int total(const std::vector<int>& ranks) { return std::accumulate(ranks.begin(), ranks.end(), 0); }
std::string point(int i) { return Focus::name("Point", i); }
std::string where(const Loom& s) { const std::string z = s.focus().current(); return Focus::name(z, s.focus().zone(z).at); }     // la case choisie

// Ce que le serveur sait d'une personne, et ce qu'il répondrait : les mêmes règles que Realm::weave, sans le combat ni les donjons.
struct Server {
    const Catalog& catalog;
    Weave state;
    const TalentTree& tree(const std::string& id) const {
        for (auto& t : catalog.talents) if (t.class_id == id) return t;
        return catalog.talents.front();
    }
    std::string answer(const Request& d) {
        if (d.verb != "weave" || d.args.size() != 2) return "Demande mal formée";
        if (d.args[0] != state.class_id) return kOther;
        const std::string code = Pattern::tidy(d.args[1]);
        if (code == state.codes[state.class_id]) return "Ton arbre est déjà ainsi";
        std::vector<int> ranks;
        std::string error;
        const TalentTree& t = tree(d.args[0]);
        if (!catalog.pattern.decode(t.nodes, d.args[1], ranks, error) || !catalog.pattern.check(t.nodes, int(t.branches.size()), state.level, ranks, error)) return error;
        state.codes[state.class_id] = code;
        return "";
    }
};

// Un arbre permis à ce niveau, tiré au hasard : on pose un point après l'autre, là où c'est permis.
std::vector<int> grow(const Catalog& catalog, const TalentTree& t, int level, std::mt19937& dice, int aim) {
    std::vector<int> ranks(t.nodes.size(), 0);
    for (int k = 0, spent = 0; k < 600 && spent < aim; ++k) {
        const size_t i = dice() % t.nodes.size();
        std::vector<int> next = ranks;
        std::string error;
        if (++next[i] <= catalog.pattern.most(t.nodes[i].kind) && catalog.pattern.check(t.nodes, int(t.branches.size()), level, next, error)) { ranks = next; ++spent; }
    }
    return ranks;
}

int held(const std::vector<int>& ranks, int branch, int rows = 6) {           // points posés dans une branche, au-dessus de cette rangée
    int out = 0;
    for (int k = 0; k < Loom::kBranch; ++k) if ((k < 8 ? k / 2 : k - 4) < rows) out += ranks[size_t(branch * Loom::kBranch + k)];
    return out;
}

// Ce que chaque endroit de l'écran doit dire de cet état, recalculé à part depuis les seules données : ni un oubli, ni une case en retard.
void mirror(const Loom& now, const Weave& known, const Case& c, const std::string& when) {
    static const char* const schools[][2] = {{"Épée", "l’épée"}, {"Hache", "la hache"}, {"Bâton", "le bâton"}, {"Cloche", "la cloche"}, {"Arc", "l’arc"}};
    static const char* const shapes[] = {"Rond", "Losange", "Noeud", "Sceau"}, *const sorts[] = {"point à trois rangs", "motif", "couture", "maître-point"}, *const silks[] = {"Or", "Corail", "Azur"};
    Loom s = now;
    const Json& rules = c.data["regles"];
    const TalentTree& t = c.catalog.talents[size_t(s.shown())];
    const std::vector<int> ranks = s.ranks();
    const auto says = [&](const std::string& w, const std::string& want) { check(text(s, w) == spaced(want), when + " : " + w + " dit « " + text(s, w) + " », pas « " + want + " »"); };
    const auto is = [&](const std::string& w, const std::string& want) { check(style(s, w) == want, when + " : " + w + " est « " + style(s, w) + " », pas « " + want + " »"); };
    const auto shows = [&](const std::string& w, const std::string& want) { check(image(s, w) == want, when + " : " + w + " montre « " + image(s, w) + " », pas « " + want + " »"); };
    const auto there = [&](const std::string& w, bool want) { check(on(s, w) == want, when + " : " + w + (want ? " manque" : " est de trop")); };
    const auto button = [&](const std::string& w, const std::string& want, bool enabled) { says(w + "_Texte", want); check((style(s, w + "_Fond").find("Eteint") != 0) == enabled, when + " : " + w + (enabled ? " éteint" : " allumé")); };
    const auto code = known.codes.find(t.class_id);
    std::vector<int> kept(ranks.size(), 0);
    for (size_t i = 0; code != known.codes.end() && i < code->second.size(); ++i) kept[i] = code->second[i] - '0';
    const bool mine = known.class_id == t.class_id;
    int worn = 0, changes = 0;
    while (c.catalog.talents[size_t(worn)].class_id != known.class_id) ++worn;
    for (size_t i = 0; i < ranks.size(); ++i) changes += std::abs(ranks[i] - kept[i]);
    const int points = int(rules["points"].num()) * (known.level - 1), free = mine ? points - total(ranks) : 0;
    check(s.mine() == mine && s.left() == free && s.changed() == (mine ? changes > 0 : now.changed()) && (mine || !changes), when + " : le compte des points");

    // L'en-tête et les bords de l'arbre.
    for (int i = 0; i < Loom::kSchools; ++i) {
        const std::string w = Focus::name("Ecole", i), id = c.catalog.talents[size_t(i)].class_id;
        there(w, true);
        says(w + "_Nom", schools[i][0]);
        check((style(s, w + "_Fond").find("Choisi") == 0) == (i == s.shown()), when + " : " + w + ", l'école que l'on regarde");
        int least = 1000, icon_level = 1000;
        for (auto& row : c.catalog.items) if (row.second.slot == "weapon" && row.second.class_id == id) { least = std::min(least, row.second.min_level); if (icon(row.first) == image(s, w + "_Icone")) icon_level = std::min(icon_level, row.second.min_level); }
        check(icon_level == least && least < 1000, when + " : " + w + ", sa première arme");
    }
    shows("Metier", "UI/Metier_" + t.class_id);
    says("Niveau", c.catalog.class_name(t.class_id) + " · niveau\u00A0" + number(known.level));
    says("Libres", !mine ? std::string("Tu portes ") + schools[worn][1] : free > 1 ? number(free) + "\u00A0points à coudre" : free ? "1\u00A0point à coudre" : known.level < 2 ? "Ton premier point vient au niveau\u00A02" : changes ? "Tous tes points sont posés" : "Tous tes points sont cousus");
    is("Libres", free ? "Libre" : "Repos");
    for (int i = 0; i < Loom::kStrata; ++i) {
        const Json& gate = rules["etages"].items[size_t(i)];
        const std::string w = Focus::name("Etage", i);
        says(w, "Niv.\u00A0" + number((long long)gate["level"].num()));
        is(w, known.level >= int(gate["level"].num()) ? "Ouvert" : "Ferme");
        there(w + "_Points", gate["spent"].num() > 0);
        if (gate["spent"].num() > 0) says(w + "_Points", number((long long)gate["spent"].num()) + "\u00A0points");
    }
    for (int b = 0; b < Loom::kBranches; ++b) {
        const std::string w = Focus::name("Branche", b);
        says(w + "_Nom", t.branches[size_t(b)].name);
        says(w + "_Compte", number(held(ranks, b)));
        is(w + "_Compte", held(ranks, b) ? "Tendu" : "Vide");
    }

    // Chaque point, puis la fiche de celui que l'on regarde.
    int masters = 0;
    for (int b = 0; b < Loom::kBranches; ++b) masters += ranks[size_t(b * Loom::kBranch + 9)];
    for (int i = 0; i < Loom::kPoints; ++i) {
        const TalentNode& n = t.nodes[size_t(i)];
        const int b = i / Loom::kBranch, k = i % Loom::kBranch, row = k < 8 ? k / 2 : k - 4, rank = ranks[size_t(i)], most = int(n.ranks.size());
        const bool seam = i >= Loom::kBranch * Loom::kBranches;
        const Json& gate = seam ? rules["couture"] : rules["etages"].items[size_t(row)];
        const int left = seam ? held(ranks, n.left) : 0, right = seam ? held(ranks, n.right) : 0, have = seam ? std::min(left, right) : held(ranks, b, row), level = int(gate["level"].num()), spent = int(gate["spent"].num());
        const bool open = known.level >= level && have >= spent;
        const std::string w = point(i), piece = std::string("UI/Medaillon_") + shapes[size_t(n.kind)] + "_" + (!rank ? open ? "Ouvert" : "Clos" : seam ? std::string(silks[n.left]) + silks[n.right] : silks[b]), sign = "UI/Signe_" + n.sign + (rank ? "_Creux" : "");
        shows(w + "_Fond", piece);
        shows(w + "_Signe", sign);
        is(w + "_Signe", rank || open ? "Vif" : "Pale");
        there(w + "_Halo", mine && open && rank < most && free > 0);
        there(w + "_Choix", i == s.chosen());
        there(Focus::name("Soie", i), rank && kept[size_t(i)]);
        there(Focus::name("Bati", i), rank && !kept[size_t(i)]);
        there(w + "_Bati", rank != kept[size_t(i)]);
        for (int r = 0; most > 1 && r < Loom::kRanks; ++r) is(w + "_Rang_" + std::to_string(r), r >= rank ? "Vide" : r >= kept[size_t(i)] ? "Bati" : "Plein");
        if (i != s.chosen()) continue;
        if (s.focus().on("Point", i) && !s.dialog().open && on(s, "Aide_00")) is(w + "_Choix", "Vif");      // au doigt, et sous une question, rien ne brille
        shows("Fiche_Fond", piece);
        shows("Fiche_Signe", sign);
        says("Fiche_Nom", n.name);
        says("Fiche_Genre", seam ? "Couture · " + t.branches[size_t(n.left)].name + ", " + t.branches[size_t(n.right)].name : t.branches[size_t(b)].name + " · " + sorts[size_t(n.kind)]);
        for (int r = 0; r < Loom::kRanks; ++r) {
            const std::string line = Focus::name("Rang", r);
            there(line, r < most);
            if (r >= most) continue;
            says(line + "_Texte", n.ranks[size_t(r)]);
            is(line + "_Texte", most < 2 || r < rank ? "Acquis" : r == rank ? "Prochain" : "Futur");
            there(line + "_Perle", most > 1);
            if (most > 1) shows(line + "_Perle", std::string("UI/Perle_") + (r < rank ? silks[b] : "Vide"));
        }
        const bool taken = n.kind == Knot::Master && masters > 0;
        says("Fiche_Besoin", rank >= most ? rank > kept[size_t(i)] ? "Posé : valide ton arbre pour le coudre." : most > 1 ? "Cousu, tous rangs compris." : "Cousu." : known.level < level ? "Ce point s’ouvre au niveau " + number(level) + "."
                             : have < spent ? "Il faut d’abord " + number(spent) + " points dans " + (seam ? "chacune des deux branches. Il y en a " + number(left) + " et " + number(right) : "cette branche. Il y en a " + number(have)) + "."
                             : !mine ? "" : taken ? "Un seul maître-point à la fois : il prendra la place de l’autre." : rank < kept[size_t(i)] ? "Repris : valide ton arbre pour le découdre." : !free ? "Aucun point libre : reprends-en un, ou gagne un niveau." : rank ? "Un point de plus le rend plus fort." : "Un point suffit pour le coudre.");
        is("Fiche_Besoin", rank >= most && rank == kept[size_t(i)] ? "Cousu" : open ? "Normal" : "Ferme");
        for (int g = 0; g < 2; ++g) there(Focus::name("Geste", g), mine);
        if (mine) { button("Geste_00", "Coudre", open && rank < most && (free || taken)); button("Geste_01", "Reprendre", rank > 0); }
    }

    // À droite : les conseils, la validation, et ce que font les touches.
    static constexpr int order[] = {0, 3, 1, 4, 2, 5};                  // à gauche, une seule branche ; à droite, les mélanges
    for (int i = 0; i < Loom::kAdvices; ++i) {
        const TalentTree::Advice& a = t.advices[size_t(order[i])];
        const std::string w = Focus::name("Conseil", i);
        std::vector<int> want(ranks.size(), 0);
        for (size_t k = 0; k < a.path.size() && int(k) < points; ++k) ++want[size_t(a.path[k])];
        there(w, true);
        says(w + "_Nom", a.name);
        check((style(s, w + "_Fond").find("Choisi") == 0) == (mine && ranks == want), when + " : " + w + ", suivi ou non");
    }
    for (const char* w : {"Valider_00", "Pied_00", "Pied_01"}) there(w, mine);
    there(where(s), true);                                              // on ne choisit jamais un bouton caché
    there("Devise", !on(s, "Avis"));
    there("Repos", !mine);
    if (!mine) says("Repos", std::string("Cet arbre se coud avec ") + schools[s.shown()][1] + " en main. Change d’école d’arme hors combat, et il s’ouvrira.");
    if (mine && text(s, "Valider_00_Texte") != "Le serveur relit ton arbre…") button("Valider_00", changes > 1 ? "Valider " + number(changes) + "\u00A0changements" : changes ? "Valider 1\u00A0changement" : "Arbre cousu", changes > 0);
    if (mine) { button("Pied_00", "Annuler", changes > 0); button("Pied_01", "Tout reprendre", total(ranks) > 0); }
    if (s.dialog().open || !on(s, "Aide_00")) return;                   // la question a ses propres touches ; au doigt, il n'y en a pas
    std::vector<std::string> help;
    if (mine && s.focus().on("Point")) help = {"Coudre", "Reprendre"};
    else help = {s.focus().on("Conseil") ? "Suivre" : "Choisir"};
    if (now.changed()) help.push_back("Valider");
    if (mine && total(ranks)) help.push_back("Tout reprendre");
    for (const char* last : {"École", "Fermer"}) help.push_back(last);
    for (size_t i = 0; i < help.size(); ++i) { there(Focus::name("Aide", int(i)), true); says(Focus::name("Aide", int(i)) + "_Texte", help[i]); }
    check(help.size() > 5 || !on(s, Focus::name("Aide", int(help.size()))), when + " : une touche de trop");
}

// Tout ce que l'écran annonce d'un point, essayé pour de vrai sur une copie : ouvert, il se coud ; fermé, le refus est celui qu'il affichait.
void promises(const Loom& now, const Case& c, const std::string& when) {
    for (int i = 0; i < Loom::kPoints; ++i) {
        Loom s = now;
        const std::string w = point(i), at = when + " : " + w;
        s.mouse(Mouse::Enter, w);
        check(s.chosen() == i, at + " : la fiche suit la souris");
        const TalentNode& n = c.catalog.talents[size_t(s.shown())].nodes[size_t(i)];
        const int rank = s.ranks()[size_t(i)];
        const bool halo = on(s, w + "_Halo"), button = style(s, "Geste_00_Fond") != "Eteint";
        const std::string need = text(s, "Fiche_Besoin");
        check(text(s, "Fiche_Nom") == n.name, at + " : son nom");
        check(image(s, w + "_Signe") == "UI/Signe_" + n.sign + (rank > 0 ? "_Creux" : ""), at + " : un signe d'or attend, un signe gravé est cousu");
        check(on(s, Focus::name("Soie", i)) + on(s, Focus::name("Bati", i)) == (rank > 0), at + " : un cordon, soie ou bâti");
        for (int k = 0; k < Loom::kRanks; ++k) {
            const std::string line = Focus::name("Rang", k);
            check(on(s, line) == (k < int(n.ranks.size())) && (!on(s, line) || text(s, line + "_Texte") == spaced(n.ranks[size_t(k)])), at + " : ce que donne chaque rang");
        }
        s.mouse(Mouse::Click, w);
        const int after = s.ranks()[size_t(i)];
        if (!now.mine()) { check(!halo && after == rank && text(s, "Avis") == kOther, at + " : une autre école se regarde seulement"); continue; }
        check((after == rank + 1) == button, at + " : le bouton dit vrai (" + need + ")");
        check(!halo || after == rank + 1, at + " : ce qui brille se coud");
        check(after == rank || (after == rank + 1 && !on(s, "Avis")) || text(s, "Avis").find("lui laisse la place") != std::string::npos, at + " : un rang à la fois");
        for (int k = 0; k < Loom::kPoints; ++k) check(on(s, point(k) + "_Bati") == (s.ranks()[size_t(k)] != now.ranks()[size_t(k)]), at + " : chaque changement en attente se voit, et lui seul, " + point(k));
        if (after == rank) check(rank == c.catalog.pattern.most(n.kind) || (text(s, "Avis") == "Points insuffisants" && need.find("Aucun point libre") == 0) || need.find(text(s, "Avis") + ".") == 0, at + " : refus annoncé « " + need + " », reçu « " + text(s, "Avis") + " »");
    }
}

}  // namespace

void loom(const Case& c) {
    const Catalog& catalog = c.catalog;
    const Pattern& rules = catalog.pattern;
    const Sheet& sheet = c.sheet;
    check(c.pool("Point") == Loom::kPoints && c.pool("Ecole") == Loom::kSchools && c.pool("Etage") == Loom::kStrata && c.pool("Branche") == Loom::kBranches && c.pool("Rang") == Loom::kRanks && c.pool("Conseil") == Loom::kAdvices,
          "compétences : mêmes nombres de cases dans la fiche et le C++");
    check(int(catalog.talents.size()) == Loom::kSchools && rules.strata() == Loom::kStrata, "cinq écoles, six étages");
    std::mt19937 dice(c.seed);
    for (size_t left : {size_t(0), size_t(4)}) { Catalog part = catalog; part.talents.resize(left); check(!make_screen("Competences", part) && make_screen("Journal", part), "sans ses cinq arbres, l'écran ne s'ouvre pas ; les autres, si"); }

    // Avant la première nouvelle du serveur : on regarde, on ne coud rien.
    Loom s(catalog);
    s.opened(); s.refresh();
    verify(s, sheet, "sans nouvelle du serveur");
    check(!s.mine() && !on(s, "Valider_00") && !on(s, "Geste_00") && text(s, "Libres") == kWait, "sans nouvelle du serveur, rien ne se coud");
    for (const char* w : {"Point_00", "Conseil_00", "Valider_00", "Pied_00", "Pied_01"}) s.mouse(Mouse::Click, w);
    for (Act a : {Act::Accept, Act::Alt1, Act::Alt2, Act::Alt3}) s.act(a);
    check(s.requests().empty() && total(s.ranks()) == 0, "et rien ne part");

    // Données illisibles ou impossibles : refusées, sans rien changer.
    const Json& trame = c.data["trame"];
    check(s.feed("trame", trame), "état du serveur lisible");
    const std::string mine = trame["classe"].str();
    const std::vector<int> start = s.ranks();
    check(s.mine() && total(start) > 0 && s.left() == rules.points(int(trame["niveau"].num())) - total(start) && s.left() == 2, "deux points attendent");
    for (const char* bad : {R"([])", R"({})", R"({"classe":"blade"})", R"({"classe":"blade","niveau":0,"arbres":{}})", R"({"classe":"blade","niveau":"14","arbres":{}})", R"({"classe":"blade","niveau":14.5,"arbres":{}})",
                            R"({"classe":"lance","niveau":14,"arbres":{}})", R"({"classe":"","niveau":14,"arbres":{}})", R"({"classe":"blade","niveau":14,"arbres":{"lance":"3"}})", R"({"classe":"blade","niveau":14,"arbres":{"blade":"4"}})",
                            R"({"classe":"blade","niveau":14,"arbres":{"blade":"x"}})", R"({"classe":"blade","niveau":14,"arbres":{"blade":3}})", R"({"classe":"blade","niveau":2,"arbres":{"axe":"3"}})", R"({"classe":"blade","niveau":14,"arbres":{"blade":"001"}})"}) {
        Json data;
        check(JsonReader::parse(bad, data) && !s.feed("trame", data), std::string("refusé : ") + bad);
        check(s.mine() && s.ranks() == start && catalog.talents[size_t(s.shown())].class_id == mine, std::string("rien n'a bougé après ") + bad);
    }
    verify(s, sheet, "état du serveur");

    // Chaque annonce est vraie, pour chaque école, à tout niveau et avec n'importe quel arbre permis.
    promises(s, c, "départ");
    for (int round = 0; round < 12; ++round) {
        const int level = 1 + int(dice() % 26);
        const size_t at = size_t(round) % catalog.talents.size();
        const int aim = int(dice() % unsigned(rules.points(level) + 1));
        Weave w{catalog.talents[at].class_id, level, {{catalog.talents[at].class_id, Pattern::encode(grow(catalog, catalog.talents[at], level, dice, aim))}}};
        Loom any(catalog);
        check(any.woven(w), "arbre permis au niveau " + std::to_string(level));
        any.opened(); any.refresh();
        const std::string when = w.class_id + " niveau " + std::to_string(level) + " « " + w.codes[w.class_id] + " »";
        verify(any, sheet, when);
        mirror(any, w, c, when);
        promises(any, c, when);
        any.show(any.shown() + 1); any.refresh();
        verify(any, sheet, when + ", autre école");
        mirror(any, w, c, when + ", autre école");
        if (round < 2) promises(any, c, when + ", autre école");
    }

    // Les arbres conseillés donnent ce que donnent les règles de référence (tools/combat/talents.py), à chaque niveau.
    for (auto& school : c.data["conseils"].fields) for (auto& row : school.second.fields) {
        Loom a(catalog);
        const int level = std::atoi(row.first.c_str());
        check(a.woven({school.first, level, {}}), school.first + " niveau " + row.first);
        a.opened(); a.refresh();
        std::multiset<std::string> want, got;
        for (auto& code : row.second.items) want.insert(code.str());
        for (int i = 0; i < Loom::kAdvices; ++i) {
            const std::string w = Focus::name("Conseil", i);
            a.mouse(Mouse::Click, w);
            got.insert(Pattern::encode(a.ranks()));
            check(total(a.ranks()) == std::min(rules.points(level), total(a.ranks())) && (level > 24 || a.left() == 0), "un arbre conseillé pose tous les points");
            check(level < 2 || style(a, w + "_Fond") == "ChoisiVif", "l'arbre suivi est marqué");
            verify(a, sheet, school.first + " " + w);
        }
        check(got == want, "arbres conseillés : " + school.first + " niveau " + row.first);
        check(a.requests().empty(), "suivre un conseil ne demande encore rien");
    }

    // Au clavier seul : chaque point s'atteint, et chaque flèche mène au voisin que l'œil attend.
    for (int from = 0; from < Loom::kPoints; ++from) {
        std::set<int> seen{from};
        std::vector<int> todo{from};
        while (!todo.empty()) {
            const int here = todo.back();
            todo.pop_back();
            for (Act a : {Act::Up, Act::Down, Act::Left, Act::Right}) {
                Loom k = s;
                k.device(Device::Keyboard);
                k.mouse(Mouse::Click, point(here));
                k.mouse(Mouse::Leave, point(here));
                k.device(Device::Keyboard);
                check(k.chosen() == here, "choisir " + point(here));
                k.act(a);
                if (k.chosen() != here && seen.insert(k.chosen()).second) todo.push_back(k.chosen());
            }
        }
        check(int(seen.size()) == Loom::kPoints, "depuis " + point(from) + " : " + std::to_string(seen.size()) + " points atteints");
        if (from == 0) from = Loom::kPoints - 2;                        // le premier et le dernier suffisent : tout se rejoint
    }

    // Chaque flèche va où l'œil l'attend : la place des points à l'écran en décide (tools/interface/essais/competences.py), et les bords mènent ailleurs.
    const std::pair<const char*, Act> ways[] = {{"haut", Act::Up}, {"bas", Act::Down}, {"gauche", Act::Left}, {"droite", Act::Right}};
    const auto at = [&](int i) { Loom k(catalog); check(k.feed("trame", trame), "départ"); k.opened(); k.mouse(Mouse::Enter, point(i)); k.mouse(Mouse::Leave, point(i)); k.cues(); return k; };
    for (auto& way : ways) for (int i = 0; i < Loom::kPoints; ++i) {
        Loom k = at(i);
        const int want = int(c.data["voisins"][way.first].items[size_t(i)].num());
        const bool used = k.act(way.second), leaves = want == i && (way.second == Act::Up || way.second == Act::Right);
        check(k.chosen() == want, point(i) + " vers " + way.first + " : " + point(k.chosen()) + " au lieu de " + point(want));
        check(where(k) == (leaves ? way.second == Act::Up ? Focus::name("Ecole", k.shown()) : "Geste_00" : point(want)), point(i) + " vers " + way.first + " : " + where(k));
        check(used && k.cues() == (want != i || leaves ? std::vector<std::string>{"Survol"} : std::vector<std::string>()), point(i) + " vers " + way.first + " : geste entendu, et un son s'il mène quelque part");
    }
    // D'un groupe à l'autre : le point choisi, ses deux gestes, les conseils deux par deux, la validation, puis le pied, et retour.
    Loom walk = at(21);
    const bool last = walk.shown() == Loom::kSchools - 1;               // à droite de la dernière école, c'est la fiche
    const std::string own = Focus::name("Ecole", walk.shown()), beside = Focus::name("Ecole", walk.shown() + (last ? -1 : 1));
    const auto bright = [&](Loom& k) {
        std::set<std::string> out;
        for (const char* z : {"Ecole", "Geste", "Conseil", "Valider", "Pied"}) for (int i = 0; i < c.pool(z); ++i) if (on(k, Focus::name(z, i)) && style(k, Focus::name(z, i) + "_Fond").find("Vif") != std::string::npos) out.insert(Focus::name(z, i));
        for (int i = 0; i < Loom::kPoints; ++i) if (on(k, point(i) + "_Choix") && style(k, point(i) + "_Choix") == "Vif") out.insert(point(i));
        return out;
    };
    Weave known{mine, int(trame["niveau"].num()), {}};
    for (auto& f : trame["arbres"].fields) known.codes[f.first] = f.second.str();
    for (auto& leg : std::vector<std::pair<Act, std::string>>{{Act::Right, "Geste_00"}, {Act::Right, "Geste_01"}, {Act::Left, "Geste_00"}, {Act::Down, "Conseil_00"}, {Act::Right, "Conseil_01"}, {Act::Down, "Conseil_03"},
                                                              {Act::Down, "Conseil_05"}, {Act::Left, "Conseil_04"}, {Act::Down, "Valider_00"}, {Act::Down, "Pied_00"}, {Act::Right, "Pied_01"}, {Act::Up, "Valider_00"},
                                                              {Act::Up, "Conseil_04"}, {Act::Left, "Point_21"}, {Act::Up, own}, {last ? Act::Left : Act::Right, beside}, {Act::Down, "Point_21"}}) {
        walk.act(leg.first);
        check(where(walk) == leg.second, "au clavier : " + where(walk) + " au lieu de " + leg.second);
        check(bright(walk) == std::set<std::string>{leg.second}, leg.second + " brille, et rien d'autre");
        check(on(walk, "Aide_00"), leg.second + " : les touches se rappellent");
        mirror(walk, known, c, "au clavier, " + leg.second);
    }
    check(walk.mine() && !walk.changed() && walk.requests().empty(), "se promener ne change rien");

    // E et A passent d'une école à l'autre, une à la fois et en rond. Où que l'on soit, ce que l'on a choisi se voit encore.
    for (const char* from : {"Point_21", "Ecole_02", "Conseil_03", "Valider_00", "Pied_01", "Geste_01"}) {
        Loom tabs = at(21);
        if (std::string(from) != "Point_21") tabs.mouse(Mouse::Click, from);
        tabs.mouse(Mouse::Click, own); tabs.mouse(Mouse::Click, from);
        for (Act way : {Act::NextTab, Act::PrevTab}) for (int k = 0; k < Loom::kSchools; ++k) {
            const int before = tabs.shown(), want = (before + (way == Act::NextTab ? 1 : Loom::kSchools - 1)) % Loom::kSchools;
            tabs.cues();
            tabs.act(way);
            check(tabs.shown() == want && tabs.cues() == std::vector<std::string>{"Page"}, std::string(from) + " : une école à la fois, " + std::to_string(before) + " puis " + std::to_string(tabs.shown()));
            check(on(tabs, where(tabs)) && bright(tabs) == std::set<std::string>{where(tabs)}, std::string(from) + " : le choix reste visible, " + where(tabs));
        }
    }
    // Chez une autre école, aucune flèche ne mène à un bouton caché.
    std::set<std::string> places;
    std::vector<Loom> todo{at(0)};
    todo.front().act(Act::NextTab);
    while (!todo.empty()) {
        const Loom here = todo.back();
        todo.pop_back();
        for (Act a : {Act::Up, Act::Down, Act::Left, Act::Right}) {
            Loom k = here;
            k.act(a);
            check(on(k, where(k)) && !k.mine(), "chez une autre école : " + where(k));
            if (places.insert(where(k) + std::to_string(k.chosen())).second) todo.push_back(k);
        }
    }
    check(places.size() >= size_t(Loom::kPoints + Loom::kAdvices), "chez une autre école, tout se lit : " + std::to_string(places.size()));

    // Chaque geste a son bruit, chaque refus sa raison, et rien ne part quand rien n'a changé.
    const auto does = [&](Loom& k, const std::function<void()>& gesture, const char* sound, const std::string& notice, const std::string& what) {
        k.cues();
        gesture();
        const auto heard = k.cues();
        check(heard == std::vector<std::string>{sound}, what + " : " + (heard.empty() ? "aucun son" : heard.front()) + " au lieu de " + sound);
        check(text(k, "Avis") == spaced(notice) && on(k, "Avis") == !notice.empty(), what + " : « " + text(k, "Avis") + " » au lieu de « " + notice + " »");
    };
    Loom n(catalog);
    check(n.woven({mine, 14, {}}), "niveau 14, rien de cousu"); n.opened(); n.refresh();
    const auto press = [&](const char* w, Mouse how = Mouse::Click) { return [&n, w, how] { n.mouse(how, w); }; };
    does(n, press("Valider_00"), "Refuser", "Ton arbre est déjà ainsi", "valider sans rien changer");
    does(n, press("Pied_00"), "Refuser", "Rien n’a changé", "annuler sans rien changer");
    does(n, press("Pied_01"), "Refuser", "Aucun point n’est cousu", "reprendre un arbre vide");
    does(n, press("Point_00", Mouse::Second), "Refuser", "Rien n’est cousu ici", "reprendre un point vide");
    does(n, press("Point_09"), "Refuser", "Ce point s’ouvre au niveau 20", "un maître-point trop tôt");
    does(n, press("Point_02"), "Refuser", "Il faut d’abord 3 points dans cette branche", "un étage trop tôt");
    for (int k = 0; k < 3; ++k) does(n, press("Point_00"), "Regler", "", "coudre");
    does(n, press("Point_00"), "Refuser", "Ce point a déjà tous ses rangs", "un rang de trop");
    does(n, press("Point_02"), "Regler", "", "un motif");
    does(n, press("Point_02"), "Refuser", "Ce point est déjà cousu", "un motif de trop");
    does(n, press("Point_00", Mouse::Second), "Refuser", "D’autres points tiennent à celui-ci : reprends-les d’abord.", "défaire sous un autre");
    does(n, press("Point_02", Mouse::Second), "Annuler", "", "reprendre");
    n.mouse(Mouse::Enter, "Point_01"); n.mouse(Mouse::Leave, "Point_01");
    does(n, press("Geste_00"), "Regler", "", "le bouton Coudre");
    check(n.ranks()[1] == 1, "« Coudre » coud le point choisi");
    does(n, press("Geste_01"), "Annuler", "", "le bouton Reprendre");
    check(n.ranks()[1] == 0, "« Reprendre » le reprend");
    does(n, press("Conseil_00"), "Accepter", "", "suivre un conseil");
    does(n, press("Conseil_00"), "Refuser", "Ton arbre est déjà ainsi", "le suivre deux fois");
    does(n, press("Point_01"), "Refuser", "Points insuffisants", "sans point libre");
    does(n, press("Valider_00"), "Valider", "", "valider");
    check(n.requests().size() == 1 && text(n, "Valider_00_Texte") == "Le serveur relit ton arbre…", "une demande, et l'écran attend");
    does(n, press("Pied_00"), "Annuler", "", "annuler");
    does(n, press(beside.c_str()), "Page", "", "une autre école");
    check(!n.mine() && n.mouse(Mouse::Click, beside) && !n.mine(), "la choisir deux fois ne fait rien de plus");
    Loom far = at(0);
    far.show(far.shown() + 1); far.refresh();
    check(far.left() == 0 && far.act(Act::Alt2) && far.requests().empty() && text(far, "Avis") == kOther, "valider l'arbre d'une autre école");
    check(!far.feed("autre", trame) && !far.feed("trame", Json()) && far.feed("trame", trame), "une seule donnée est attendue, et c'est « trame »");

    // Coudre, valider, être refusé, recommencer : une seule demande, l'arbre entier, et le brouillon ne se perd pas.
    Server server{catalog, {mine, int(trame["niveau"].num()), {}}};
    for (auto& f : trame["arbres"].fields) server.state.codes[f.first] = f.second.str();
    const auto open = [&] { Loom n(catalog); check(n.woven(server.state), "ce que le serveur garde se montre"); n.opened(); n.refresh(); return n; };
    const auto shining = [&](Loom& n) { for (int i = 0; i < Loom::kPoints; ++i) if (i != n.chosen() && !n.ranks()[size_t(i)] && on(n, point(i) + "_Halo")) return i; return -1; };   // un point neuf, ailleurs que le choix
    Loom d = open();
    const int first = shining(d);
    check(first >= 0 && !d.changed() && text(d, "Valider_00_Texte") == "Arbre cousu", "deux points libres : quelque chose brille");
    d.mouse(Mouse::Click, point(first));
    check(d.changed() && d.left() == 1 && on(d, Focus::name("Bati", first)) && !on(d, Focus::name("Soie", first)), "le fil de bâti tient le point");
    check(text(d, "Valider_00_Texte") == "Valider 1\u00A0changement" && d.requests().empty(), "rien ne part avant de valider");
    const auto waiting = [&](Loom& n) { int k = 0; for (int i = 0; i < Loom::kPoints; ++i) k += on(n, point(i) + "_Bati"); return k; };      // les points qui changeraient
    check(waiting(d) == 1 && on(d, point(first) + "_Bati"), "un seul point attend");
    d.act(Act::Alt2); d.act(Act::Alt2); d.mouse(Mouse::Click, "Valider_00");
    auto asked = d.requests();
    check(asked.size() == 1 && asked[0].verb == "weave" && asked[0].args.size() == 2 && asked[0].args[0] == mine && asked[0].args[1] == Pattern::encode(d.ranks()), "une seule demande, l'école et l'arbre entier");
    const std::vector<int> composed = d.ranks();
    d.answer(asked[0].verb, false, "Impossible en combat"); d.refresh();
    check(text(d, "Avis") == "Impossible en combat" && d.ranks() == composed && d.changed(), "refusé : la raison du serveur, et le brouillon reste");
    check(waiting(d) == 1, "refusé : il attend toujours");
    d.act(Act::Alt2);
    asked = d.requests();
    check(asked.size() == 1, "on peut redemander");
    d.mouse(Mouse::Second, point(first));                               // pendant que le serveur relit, on continue à composer
    check(!d.changed() && !on(d, Focus::name("Bati", first)), "le brouillon est revenu en arrière");
    check(server.answer(asked[0]).empty(), "le serveur accepte");
    d.answer(asked[0].verb, true, ""); d.refresh();
    check(d.changed() && d.left() == 2, "la réponse coud l'arbre envoyé, pas le brouillon du moment");
    d.mouse(Mouse::Click, "Pied_00");
    check(!d.changed() && d.ranks() == composed && on(d, Focus::name("Soie", first)), "Annuler revient à ce qui est cousu");
    check(waiting(d) == 0, "cousu : plus rien n'attend");
    verify(d, sheet, "après la réponse");

    // Tout reprendre ne coûte rien, et un arbre vide se valide comme un autre.
    d.act(Act::Alt3);
    check(total(d.ranks()) == 0 && d.left() == rules.points(server.state.level), "tous les points reviennent");
    check(waiting(d) == int(std::count_if(composed.begin(), composed.end(), [](int r) { return r > 0; })), "ce qui partira se voit aussi");
    d.act(Act::Alt2);
    asked = d.requests();
    check(asked.size() == 1 && !asked[0].args[1].empty() && server.answer(asked[0]).empty() && server.state.codes[mine].empty(), "un arbre vide s'écrit quand même");
    d.answer(asked[0].verb, true, ""); d.refresh();
    check(!d.changed() && style(d, "Pied_01_Fond") == "Eteint", "plus rien à reprendre");

    // Un point qui en tient d'autres ne se reprend pas sous eux.
    Loom held(catalog);
    check(held.woven({mine, 14, {{mine, "301"}}}), "trois points, puis l'étage suivant"); held.opened(); held.refresh();
    held.mouse(Mouse::Second, "Point_00");
    check(held.ranks()[0] == 3 && text(held, "Avis").find("D’autres points tiennent") == 0, "celui d'en haut tient les autres");
    held.mouse(Mouse::Second, "Point_02"); held.mouse(Mouse::Second, "Point_00");
    check(held.ranks()[0] == 2 && held.ranks()[2] == 0, "de bas en haut, tout se reprend");

    // Deux maîtres-points : le second prend la place du premier, et le dit. Il y en a toujours un.
    const TalentTree& t = server.tree(mine);
    Loom deep(catalog);
    std::vector<int> both(size_t(Loom::kPoints), 0);
    for (int b : {0, 1}) for (int k = 0; k < 9; ++k) both[size_t(b * 10 + k)] = rules.most(t.nodes[size_t(b * 10 + k)].kind);
    both[9] = 1;
    check(deep.woven({mine, 60, {{mine, Pattern::encode(both)}}}), "deux branches pleines"); deep.opened(); deep.refresh();
    deep.mouse(Mouse::Click, "Point_19");
    check(deep.ranks()[9] == 0 && deep.ranks()[19] == 1 && text(deep, "Avis").find(t.nodes[9].name) != std::string::npos, "un maître-point à la fois");
    check(deep.left() == rules.points(60) - total(both), "l'échange rend le point du premier");
    // Le jour où un étage s'ouvre, sans un point posé plus bas : chaque fiche dit combien il en faut, et combien il y en a.
    for (auto& school : catalog.talents) for (int i = 0; i < Loom::kPoints; ++i) {
        const Json& gate = i < 30 ? c.data["regles"]["etages"].items[size_t(i % 10 < 8 ? i % 10 / 2 : i % 10 - 4)] : c.data["regles"]["couture"];
        const Weave w{school.class_id, int(gate["level"].num()), {}};
        Loom k(catalog);
        check(k.woven(w), school.class_id + ", niveau " + std::to_string(w.level)); k.opened(); k.refresh();
        k.mouse(Mouse::Enter, point(i));
        check(k.chosen() == i, school.class_id + ", " + point(i)); mirror(k, w, c, "l'étage s'ouvre, " + school.class_id + ", " + point(i));
    }
    // Sans un seul point libre, l'échange marche encore ; un premier maître-point, lui, attend un point.
    for (bool master : {true, false}) {
        std::vector<int> tight = both;
        tight[9] = master;
        const int level = 1 + total(tight) / rules.points(2);
        const Weave w{mine, level, {{mine, Pattern::encode(tight)}}};
        Loom k(catalog);
        check(k.woven(w) && k.left() == 0, "aucun point libre, niveau " + std::to_string(level)); k.opened(); k.refresh();
        for (int i : {9, 19}) { k.mouse(Mouse::Enter, point(i)); mirror(k, w, c, std::string(master ? "échange" : "premier maître-point") + ", " + point(i)); }
        k.mouse(Mouse::Click, "Point_19");
        check(k.ranks()[19] == master && k.ranks()[9] == 0 && k.left() == 0, master ? "l'échange ne coûte rien" : "pas de maître-point sans point");
        mirror(k, w, c, "après l'essai d'un maître-point");
    }

    // Partir avec un brouillon demande d'abord ; la question s'ouvre sur « Rester ».
    server.state.codes[mine] = trame["arbres"][mine].str();
    Loom away = open();
    away.act(Act::Alt3);
    away.act(Act::Back);
    const Dialog& question = away.dialog();
    check(!away.closing() && question.open && question.danger && question.title == "Partir sans valider ?" && question.yes == "Partir" && question.no == "Rester" && question.text.find("n’est pas encore cousu") != std::string::npos,
          "on ne perd pas un brouillon sans le savoir");
    away.act(Act::Accept);
    check(!away.closing() && !away.dialog().open && total(away.ranks()) == 0, "Entrée : on reste, et le brouillon aussi");
    away.act(Act::Back); away.mouse(Mouse::Click, "Dialogue_Oui");
    check(away.closing() && !away.changed() && away.requests().empty(), "partir efface le brouillon, sans rien demander");

    // Une nouvelle du serveur pendant que l'on compose.
    Loom live(catalog);
    check(live.woven({mine, 14, {}}), "niveau 14, rien de cousu"); live.opened(); live.refresh();
    live.mouse(Mouse::Click, "Point_00"); live.mouse(Mouse::Click, "Point_00");
    check(live.woven({mine, 15, {}}) && live.ranks()[0] == 2 && live.changed() && live.left() == 12, "un niveau gagné : le brouillon reste, un point de plus");
    check(live.woven({mine, 15, {{mine, "1"}}}) && live.ranks()[0] == 2, "un arbre cousu ailleurs n'efface pas le brouillon");
    check(live.woven({mine, 2, {}}) && live.ranks()[0] == 0 && !live.changed(), "un brouillon qui ne tient plus s'efface");
    live.mouse(Mouse::Click, "Point_00");
    const std::string next = catalog.talents[size_t((live.shown() + 1) % Loom::kSchools)].class_id;
    check(live.woven({next, 15, {{mine, "1"}}}) && live.mine() && !live.changed() && total(live.ranks()) == 0, "une autre arme : son arbre, et aucun brouillon");
    live.refresh();
    verify(live, sheet, "après un changement d'arme");

    // Une autre école se lit sans s'ouvrir, et ce qui y est cousu y reste.
    live.act(Act::PrevTab);
    check(!live.mine() && total(live.ranks()) == 1 && on(live, "Repos") && !on(live, "Valider_00") && !on(live, "Geste_00"), "l'ancienne école garde son point");
    check(text(live, "Devise").find("t’attend") != std::string::npos && text(live, "Libres").find("Tu portes") == 0, "et l'écran le dit");
    live.device(Device::Keyboard);
    live.act(Act::Accept);
    check(text(live, "Avis") == kOther, "Entrée refuse aussi");
    for (int k = 0; k < 9 && live.focus().on("Point"); ++k) live.act(Act::Right);
    check(live.focus().on("Conseil") && text(live, "Devise").find("\u00A0: ") != std::string::npos, "au clavier, ses arbres conseillés se lisent");
    for (const char* w : {"Point_00", "Conseil_00", "Pied_00", "Pied_01"}) { live.mouse(Mouse::Click, w); check(text(live, "Avis") == kOther, std::string(w) + " refuse pour une autre école"); }
    check(live.requests().empty() && total(live.ranks()) == 1, "aucune demande");

    // Au doigt : le premier appui montre, le second coud, l'appui long reprend.
    Loom touch = open();
    touch.device(Device::Touch);
    const int free = shining(touch);
    does(touch, [&] { touch.mouse(Mouse::Click, point(free)); }, "Survol", "", "le premier appui");
    check(touch.chosen() == free && touch.ranks()[size_t(free)] == 0 && !on(touch, "Aide_00"), "le premier appui montre, et aucune touche n'est rappelée");
    touch.mouse(Mouse::Click, point(free));
    check(touch.ranks()[size_t(free)] == 1, "le second coud");
    touch.mouse(Mouse::Second, point(free));
    check(touch.ranks()[size_t(free)] == 0, "l'appui long reprend");

    // La fiche suit la souris ; les flèches reprennent la main même si la souris n'a pas bougé.
    Loom hand = open();
    hand.mouse(Mouse::Enter, "Point_04");
    check(hand.chosen() == 4, "la souris choisit");
    hand.act(Act::Down);
    check(hand.chosen() == 6, "les flèches partent de là");
    hand.refresh();
    check(hand.chosen() == 6, "la souris immobile ne reprend pas la main");
    hand.mouse(Mouse::Enter, "Point_00");
    check(hand.chosen() == 0, "le premier point se montre comme les autres");

    // À droite, une phrase dit ce que l'on regarde : la branche sous la souris, l'arbre conseillé choisi ou survolé, sinon la devise.
    static constexpr int order[] = {0, 3, 1, 4, 2, 5};
    static constexpr const char* motto = "Ce qui est cousu en toi ne tombe pas.";
    for (int school = 0; school < Loom::kSchools; ++school) {
        Loom e = open();
        e.show(school); e.refresh();
        const TalentTree& here = catalog.talents[size_t(school)];
        const auto code = server.state.codes.find(here.class_id);
        const bool other = !e.mine(), sewn = code != server.state.codes.end() && !code->second.empty();
        const std::string rest = other && sewn ? "Ce que tu as cousu ici t’attend : rien ne s’efface quand tu changes d’arme." : motto;
        const auto line = [&](const std::string& want, const std::string& when) { check(text(e, "Devise") == spaced(want) && on(e, "Devise"), here.class_id + ", " + when + " : « " + text(e, "Devise") + " »"); };
        line(rest, "au repos");
        for (int b = 0; b < Loom::kBranches; ++b) {
            const std::string w = Focus::name("Branche", b);
            e.mouse(Mouse::Enter, w); line(here.branches[size_t(b)].name + " : " + here.branches[size_t(b)].text, w);
            e.mouse(Mouse::Leave, w); line(rest, "après " + w);
        }
        for (int i = 0; i < Loom::kAdvices; ++i) {
            const TalentTree::Advice& a = here.advices[size_t(order[i])];
            const std::string w = Focus::name("Conseil", i);
            e.mouse(Mouse::Enter, w); line(a.name + " : " + a.text, w);
            e.mouse(Mouse::Leave, w); line(rest, "après " + w);
        }
        for (int k = 0; k < 9 && e.focus().on("Point"); ++k) e.act(Act::Right);      // au clavier, jusqu'aux conseils
        for (int k = 0; k < 4 && !e.focus().on("Conseil"); ++k) e.act(Act::Down);
        check(e.focus().on("Conseil"), here.class_id + " : ses conseils s'atteignent au clavier, " + where(e));
        const TalentTree::Advice& chosen = here.advices[size_t(order[e.focus().zone("Conseil").at])];
        line(chosen.name + " : " + chosen.text, "au clavier");
        e.mouse(Mouse::Enter, "Branche_01"); line(here.branches[1].name + " : " + here.branches[1].text, "la souris passe devant le clavier");
        e.mouse(Mouse::Leave, "Branche_01");
        e.mouse(Mouse::Click, "Valider_00"); e.mouse(Mouse::Click, "Point_09");
        check(on(e, "Avis") && !on(e, "Devise"), here.class_id + " : un avis prend la place de la devise");
    }
    // Cliquer à côté d'un bouton ne fait rien, même avec un brouillon.
    Loom aside = open();
    aside.mouse(Mouse::Click, point(shining(aside)));
    const std::vector<int> drafted = aside.ranks();
    for (const char* w : {"Metier", "Branche_00", "Etage_02", "Fiche_Nom", "Devise", "Pied_02", "Libres"}) for (Mouse how : {Mouse::Click, Mouse::Second})
        check(!aside.mouse(how, w) && aside.changed() && aside.ranks() == drafted && !aside.dialog().open && !aside.closing(), std::string("cliquer sur ") + w + " ne change rien");

    // Quelle que soit l'école, une réponse du serveur suffit : l'arbre est cousu avant même que la fiche n'arrive.
    for (auto& school : catalog.talents) {
        Loom k(catalog);
        check(k.woven({school.class_id, 2, {}}), school.class_id + ", niveau 2"); k.opened(); k.refresh();
        k.mouse(Mouse::Click, "Point_00"); k.act(Act::Alt2);
        check(k.requests().size() == 1 && on(k, "Bati_00") && !on(k, "Soie_00"), school.class_id + " : un fil de bâti en attendant");
        k.answer("weave", true, ""); k.refresh();
        check(!k.changed() && k.ranks()[0] == 1 && on(k, "Soie_00") && !on(k, "Bati_00"), school.class_id + " : cousu");
    }

    // N'importe quels gestes : le brouillon reste permis, le compte est juste, et le serveur ne refuse jamais ce qui part.
    int sent = 0;
    for (auto& scene : c.data["parties"].fields) {
        Loom any(catalog);
        check(any.feed("trame", scene.second), "moment lisible : " + scene.first);
        Server judge{catalog, {scene.second["classe"].str(), int(scene.second["niveau"].num()), {}}};
        for (auto& f : scene.second["arbres"].fields) judge.state.codes[f.first] = f.second.str();
        any.opened(); any.refresh();
        shake(any, c, dice, 400, "gestes au hasard, " + scene.first, {""}, [&] {
            if (dice() % 8 == 0) {                                      // de temps en temps, quelqu'un qui sait ce qu'il veut
                for (int k = 0; k < Loom::kSchools; ++k) if (catalog.talents[size_t(k)].class_id == judge.state.class_id) any.show(k);
                any.refresh();
                any.mouse(Mouse(dice() % 2 ? Mouse::Second : Mouse::Click), point(int(dice() % unsigned(Loom::kPoints))));
                any.act(Act::Alt2);
            }
            const TalentTree& tree = catalog.talents[size_t(any.shown())];
            std::string error;
            check(rules.check(tree.nodes, int(tree.branches.size()), judge.state.level, any.ranks(), error), "arbre montré permis : " + error);
            if (dice() % 3 == 0) mirror(any, judge.state, c, "au hasard");
            if (any.mine()) check(any.left() == rules.points(judge.state.level) - total(any.ranks()) && any.left() >= 0, "le compte des points");
            else check(Pattern::encode(any.ranks()) == judge.state.codes[tree.class_id], "une autre école montre ce qui est cousu");
            for (auto& ask : any.requests()) {
                const std::string why = judge.answer(ask);
                check(why.empty(), "le serveur refuse ce que l'écran propose : " + why);
                any.answer(ask.verb, why.empty(), why);
                any.refresh();
                ++sent;
            }
        });
    }
    check(sent > 12, "assez de demandes sont parties : " + std::to_string(sent));
}

}  // namespace aelyra::ui::test
