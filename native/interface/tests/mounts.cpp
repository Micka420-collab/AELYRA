#include "../mounts.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>

#include "kit.h"

namespace aelyra::ui::test {

using namespace herd;

namespace {

using Args = std::vector<std::string>;

Args texts(const Json& row) { Args out; for (auto& a : row.items) out.push_back(a.str()); return out; }
std::string said(const Args& args) { std::string out; for (auto& a : args) out += " " + a; return out; }
Json word(const std::string& s) { Json j; j.kind = Json::String; j.text = s; return j; }
Json amount(double v) { Json j; j.kind = Json::Number; j.number = v; return j; }
Json yes() { Json j; j.kind = Json::Bool; j.flag = true; return j; }

// Le premier animal qui répond à la condition, dans l'état ou parmi les mâles proposés.
Json* pick(Json& state, const char* list, const std::function<bool(const Json&)>& keep) {
    for (auto& row : state.find(list)->items) if (keep(row)) return &row;
    return nullptr;
}

struct Bench {
    const Case& c;
    Mounts v;
    double now;

    explicit Bench(const Case& k) : c(k), v(k.catalog), now(k.data["serveur"]["maintenant"].num()) {
        check(v.feed("regles", c.data["regles"]) && v.feed("etat", c.data["etat"]), "montures : règles et état lisibles");
        v.clock(static_cast<long long>(c.data["heure"].num()));
    }
    void look(const std::string& when) { verify(v, c.sheet, "montures, " + when); }
    // Va d'un groupe à une case avec les seules flèches, comme le ferait une personne sans souris.
    bool reach(const std::string& zone, int index) {
        std::mt19937 dice(7);
        for (int k = 0; k < 4000; ++k) {
            if (v.focus().on(zone, index)) return true;
            if (v.focus().on("Ligne")) v.act(Act::Right);          // de haut en bas, la liste changerait d'animal
            else if (v.focus().on(zone) && v.focus().zone(zone).cols == 1) v.act(v.focus().zone(zone).at < index ? Act::Down : Act::Up);
            else v.act(Act(dice() % 4));
        }
        return false;
    }
    void go(const std::string& zone, int index) {                 // à la souris, sans agir ailleurs
        const Zone& z = v.focus().zone(zone);
        v.mouse(Mouse::Second, Focus::name(zone, index - z.top * z.cols));
    }
    std::vector<Request> press(const std::string& zone, int index) { go(zone, index); check(v.focus().on(zone, index), "choisir " + zone + " " + std::to_string(index)); v.act(Act::Accept); return v.requests(); }
};

bool is(const std::vector<Request>& r, const std::string& verb, const Args& args) { return r.size() == 1 && r[0].verb == verb && r[0].args == args; }

// ---------------------------------------------------------------- Les calculs, comparés aux réponses du serveur de référence

struct Tally { int accepted = 0, refused = 0, laws = 0; };

Tally sums(Bench& b, const Json& trials, const std::string& where) {
    const HerdBook& book = b.v.book();
    Tally n;
    for (auto& t : trials["gestes"].items) {
        const Args args = texts(t.items[2]);
        const std::string got = book.why(t.items[1].str(), args, b.now + t.items[0].num()), want = t.items[3].str();
        (want.empty() ? n.accepted : n.refused)++;
        check(got == want, where + ", dans " + std::to_string(int(t.items[0].num())) + " h, " + t.items[1].str() + said(args) + " : « " + got + " » au lieu de « " + want + " »");
    }
    for (auto& [hours, rows] : trials["plus_tard"].fields) for (auto& [id, want] : rows.fields) {
        const Beast* a = book.beast(id);
        check(a != nullptr, "animal connu : " + id);
        if (!a) continue;
        const Life l = book.life(*a, b.now + std::strtod(hours.c_str(), nullptr));
        for (size_t i = 0; i < 4; ++i) check(std::fabs(l.gauges[i] - want.items[i].num()) < 1e-6, "jauge " + std::to_string(i) + " de " + id + " dans " + hours + " h : " + std::to_string(l.gauges[i]) + " au lieu de " + std::to_string(want.items[i].num()));
        check(std::fabs(l.growth - want.items[4].num()) < 1e-6 && std::fabs(l.product - want.items[5].num()) < 1e-6, "croissance et récolte de " + id + " dans " + hours + " h");
    }
    for (auto& t : trials["couples"].items) {
        const Beast *m = book.beast(t["mother"].str()), *f = book.beast(t["father"].str());
        if (!m || !f) { check(false, "couple inconnu"); continue; }
        const std::string pair = m->name + " et " + f->name + " (" + where + ")";
        check(std::fabs(book.kinship(m->id, f->id) - t["kinship"].num()) < 1e-12, "parenté de " + pair);
        const Args args = {m->id, f->id, t["pollen"].truthy() ? "true" : "false", t["price"].kind == Json::Number ? std::to_string(static_cast<long long>(t["price"].num())) : ""};
        for (size_t i = 0; i < 2; ++i) {
            const std::string got = book.why("animal.breed", args, b.now + (i ? 60 : 0)), want = t["why"].items[i].str();
            check(got == want, "accoupler " + pair + " : « " + got + " » au lieu de « " + want + " »");
        }
        if (t["robes"].kind != Json::Object) continue;
        const auto odds = book.odds(*m, *f, t["pollen"].truthy());
        double sum = 0, listed = 0;
        for (double p : odds) sum += p;
        for (auto& [robe, p] : t["robes"].fields) {
            const int x = robe[0] - '0', y = robe[2] - '0';
            check(std::fabs(odds[size_t(HerdBook::robe_index(x, y))] - p.num()) < 1e-9, "robe " + robe + " de " + pair);
            listed += p.num();
        }
        check(std::fabs(sum - 1) < 1e-9 && std::fabs(listed - 1) < 1e-9, "les chances de " + pair + " font un tout");
        ++n.laws;
    }
    for (auto& t : trials["voyages"].items) {
        const Beast* a = book.beast(t.items[0].str());
        const Ride r = book.ride(*a, t.items[1].str());
        check(std::fabs(r.speed - t.items[2].num()) < 6e-5 && std::fabs(r.breath - t.items[3].num()) < 6e-3 && r.cargo == int(t.items[4].num()) && std::fabs(r.calm - t.items[5].num()) < 6e-5,
              "voyage de " + a->name + " en " + t.items[1].str() + " (" + where + ")");
    }
    for (auto& [id, want] : trials["niveaux"].fields) {
        const Beast& a = *book.beast(id);
        check(book.level(a) == int(want.items[0].num()) && std::fabs(book.progress(a) - want.items[1].num()) < 1e-12, "niveau de " + id + " (" + where + ") : " + std::to_string(book.progress(a)) + " au lieu de " + std::to_string(want.items[1].num()));
    }
    return n;
}

void rules(Bench& b) {
    const Json& breed = b.c.data["regles"]["breeding"]["rules"]["breed"];
    check(breed["fee_gold"].num() > 0 && double(b.v.book().rules.fee) == breed["fee_gold"].num(), "le prix d'une portée est celui des règles");
    const Tally n = sums(b, b.c.data["epreuves"], "partie commune");
    check(n.accepted > 40 && n.refused > 200, "des demandes acceptées et des refus prévus");
    check(n.laws >= 6, "des chances de robes comparées : " + std::to_string(n.laws));
    std::set<int> robes;
    for (int x = 0; x < kStrains; ++x) for (int y = x; y < kStrains; ++y) { const int i = HerdBook::robe_index(y, x); robes.insert(i); check(HerdBook::robe_coat(i) == Coat({x, y}), "robe et rang se répondent"); }
    check(robes.size() == size_t(kRobes) && *robes.begin() == 0 && *robes.rbegin() == kRobes - 1, "vingt et une robes, chacune son rang");
}

// ---------------------------------------------------------------- Au clavier seul

void keyboard(Bench& b) {
    Mounts& v = b.v;
    const auto all = v.listed();
    check(all.size() == b.c.data["etat"]["betes"].items.size(), "chaque animal est dans la liste");
    std::set<std::string> seen;
    v.act(Act::Home);
    for (int i = 0; i < v.focus().zone("Ligne").count; ++i) {
        check(v.focus().on("Ligne", i), "la ligne suivante est choisie");
        if (!v.chosen().empty()) seen.insert(v.chosen());
        for (int page = 0; page < (v.chosen().empty() ? 1 : Mounts::kTabs); ++page) {
            b.look("ligne " + std::to_string(i) + ", page " + std::to_string(v.page()));
            if (!v.chosen().empty()) v.act(Act::NextTab);
        }
        v.act(Act::Down);
    }
    check(seen.size() == all.size(), "au clavier : " + std::to_string(seen.size()) + " animaux atteints sur " + std::to_string(all.size()));

    // Chaque case de chaque page se rejoint aux flèches, et l'on revient à la liste.
    struct Spot { int page; const char* zone; int count; };
    static constexpr Spot spots[] = {{0, "Geste", 7}, {0, "Harnais", 4}, {1, "Forme", 4}, {1, "Peau", 1}, {1, "Muer", 1}, {2, "Parent", 2}, {2, "Couple", 1}, {3, "Aine", 2}, {3, "Aieul", 4}, {4, "Objet", 1}, {4, "Poser", 1}};
    for (auto& id : all) {
        v.show(id);
        for (auto& s : spots) {
            if (std::string(s.zone) == "Objet" && v.book().mine(id)->pen.empty()) continue;
            v.turn(s.page);
            for (int i = 0; i < s.count; ++i) check(b.reach(s.zone, i) && v.chosen() == id, std::string("rejoindre ") + s.zone + " " + std::to_string(i));
            for (int k = 0; k < 9 && !v.focus().on("Ligne"); ++k) v.act(Act::Left);
            check(v.focus().on("Ligne") && v.chosen() == id, std::string("revenir à la liste depuis ") + s.zone);
        }
        if (id == all[2]) break;
    }
    // Entrée ouvre la page, Page bas passe au voisin sans quitter l'action.
    v.show(all[0]); v.turn(0); v.act(Act::Accept);
    check(v.focus().on("Geste"), "Entrée mène à la page");
    v.act(Act::PageDown);
    check(v.chosen() == all[1] && v.focus().on("Geste"), "Page bas : animal suivant, même geste");
    v.act(Act::PageUp); check(v.chosen() == all[0], "Page haut : animal précédent");
}

// ---------------------------------------------------------------- Demandes

void requests(Bench& b, Json state) {
    Mounts& v = b.v;
    const HerdBook& book = v.book();
    auto reload = [&] { check(v.feed("etat", state), "état relu"); v.requests(); };
    Json* sire = pick(state, "betes", [](const Json& a) { return a["sex"].str() == "M" && !a["form"].str().empty(); });
    Json* dam = pick(state, "betes", [](const Json& a) { return a["due"].kind == Json::Number; });
    check(sire && dam, "un mâle qui a mué et une femelle gestante dans la partie d'essai");
    if (!sire || !dam) return;
    const std::string he = sire->find("id")->text, she = dam->find("id")->text;

    // Un geste par ligne : la demande part, ou la raison du serveur s'affiche, jamais les deux.
    int sent = 0, blocked = 0;
    for (auto& id : v.listed()) for (int g : {0, 2}) {
        v.show(id); v.turn(0);
        const auto r = b.press("Geste", g);
        const std::string verb = g ? "animal.collect" : "animal.care", why = book.why(verb, {id}, b.now);
        if (why.empty()) { ++sent; check(is(r, verb, {id}), verb + " " + id); }
        else { ++blocked; check(r.empty() && text(v, "Avis") == spaced(why) && style(v, Focus::name("Geste", g) + "_Nom") == "Eteint", "raison : " + why); }
        b.look(verb);
    }
    check(sent > 0 && blocked > 0, "des gestes possibles et des gestes refusés");

    // Nourrir : seulement ce qu'il mange, et le panneau reste ouvert.
    v.show(he); v.turn(0); b.press("Geste", 1);
    check(on(v, "Choisir") && v.focus().on("Choix", 0), "le choix du repas s'ouvre");
    const Family& f = book.family(*book.mine(he));
    for (auto& food : v.options()) check(book.rules.feeds.at(food).any || std::find(f.diet.begin(), f.diet.end(), food) != f.diet.end(), "il mange " + food);
    check(v.options().size() == f.diet.size() + 1, "son régime, et le festin pour tous");
    for (size_t i = 0; i < v.options().size(); ++i) {
        const Args args = {he, v.options()[i]};
        const std::string why = book.why("animal.feed", args, b.now);
        const auto r = b.press("Choix", int(i));
        check(why.empty() ? is(r, "animal.feed", args) : r.empty() && text(v, "Avis") == spaced(why), "nourrir avec " + args[1]);
        check(on(v, "Choisir"), "on peut redonner à manger");
        b.look("repas");
    }
    v.act(Act::Back);
    check(!on(v, "Choisir") && v.focus().on("Geste", 1) && !v.closing(), "Retour rend le choix au geste");

    // Renommer : trop court refusé ici, le reste jugé par le serveur, dont le refus laisse le nom à corriger.
    b.press("Geste", 4);
    check(v.editing() == "Nouveau_Nom" && text(v, "Nouveau_Nom") == book.mine(he)->name, "le champ reçoit le nom actuel");
    v.type("Nouveau_Nom", " é "); v.act(Act::Accept);
    check(v.requests().empty() && on(v, "Avis"), "un nom d'une lettre est refusé");
    v.type("Nouveau_Nom", "  Grand Large "); v.act(Act::Accept);
    check(is(v.requests(), "animal.name", {he, "Grand Large"}), "le nom part sans espaces autour");
    v.answer("animal.name", false, "Nom invalide"); check(on(v, "Renommer"), "un nom refusé reste à corriger"); b.look("nom refusé");
    v.act(Act::Accept); check(is(v.requests(), "animal.name", {he, "Grand Large"}), "le même nom repart après un refus");
    v.act(Act::Accept); check(v.requests().empty() && text(v, "Avis") == kWait, "un second appui attend la réponse");
    v.type("Nouveau_Nom", "Grand Larg"); v.answer("animal.name", true, ""); check(on(v, "Renommer") && text(v, "Nouveau_Nom") == "Grand Larg", "une réponse tardive n'efface pas un nom repris");
    v.type("Nouveau_Nom", "Grand Large"); v.act(Act::Accept); v.requests();
    v.answer("animal.name", true, ""); check(!on(v, "Choisir"), "un nom accepté ferme le panneau");

    // Harnais : chaque pièce du sac, à son emplacement, ou retirée.
    for (int slot = 0; slot < 4; ++slot) {
        v.show(he); v.turn(0); b.press("Harnais", slot); b.look("harnais");
        const std::string worn = slot < 3 ? book.mine(he)->gear[size_t(slot)] : book.mine(he)->skin;
        check(worn.empty() || (!v.options().empty() && v.options()[0].empty()), "retirer vient en premier");
        check(v.options().empty() == on(v, "Choix_Vide"), "un choix vide le dit");
        const auto options = v.options();
        for (size_t i = 0; i < options.size(); ++i) {
            if (!on(v, "Choisir")) b.press("Harnais", slot);
            const std::string item = options[i], verb = slot < 3 ? item.empty() ? "animal.unequip" : "animal.equip" : item.empty() ? "animal.undress" : "animal.dress";
            const Args args = item.empty() ? slot < 3 ? Args{he, book.rules.slots[size_t(slot)]} : Args{he} : Args{he, item};
            const std::string why = item.empty() ? "" : book.why(verb, args, b.now);
            const auto r = b.press("Choix", int(i));
            check(why.empty() ? is(r, verb, args) : r.empty() && text(v, "Avis") == spaced(why), verb + " " + item);
        }
        while (on(v, "Choisir")) v.act(Act::Back);
    }

    // Déplacer, par le geste puis en glissant.
    for (auto& id : v.listed()) {
        v.show(id); v.turn(0); b.press("Geste", 3);
        check(v.options().size() + 1 == book.places.size(), "tous les lieux sauf le sien");
        const auto options = v.options();
        for (size_t i = 0; i < options.size(); ++i) {
            if (!on(v, "Choisir")) b.press("Geste", 3);
            const Args args = {id, options[i]};
            const std::string why = book.why("animal.move", args, b.now);
            const auto r = b.press("Choix", int(i));
            check(why.empty() ? is(r, "animal.move", args) : r.empty() && text(v, "Avis") == spaced(why), "déplacer" + said(args));
        }
        while (on(v, "Choisir")) v.act(Act::Back);
    }
    v.type("Recherche", ""); v.act(Act::Home);
    const std::string head = "Ligne_00", moving = book.places.size() > 1 ? "Ligne_01" : "";
    int dropped = 0;
    for (int i = 0; i < 10; ++i) for (int j = 0; j < 10; ++j) {
        const std::string from = Focus::name("Ligne", i), to = Focus::name("Ligne", j);
        if (v.grab(from).empty()) { check(!v.drop(from, to), "un lieu ne s'emporte pas"); continue; }
        if (v.drop(from, to)) { const auto r = v.requests(); check(r.empty() ? on(v, "Avis") : r.size() == 1 && r[0].verb == "animal.move" && r[0].args.size() == 2, "déposer dans un autre lieu"); ++dropped; }
        check(!v.drop(from, "Portrait") && !v.drop(from, ""), "déposer ailleurs ne fait rien");
    }
    check(dropped > 0, "des animaux déposés dans un autre lieu");

    // Saillie : le prix vu est le prix envoyé, et se retire.
    v.show(he); v.turn(0); b.press("Geste", 5);
    check(v.options() == Args({"prix", "retirer"}), "un mâle déjà proposé : changer ou retirer");
    b.press("Choix", 0);
    check(v.dialog().open && v.dialog().value == book.mine(he)->stud, "la question part du prix actuel");
    v.type("Dialogue_Nombre", "75"); b.look("prix de saillie");
    check(text(v, "Dialogue_Note").find("75") != std::string::npos, "le prix est redit");
    v.act(Act::Accept);
    check(is(v.requests(), "animal.stud", {he, "75"}) && !on(v, "Choisir"), "prix envoyé");
    b.press("Geste", 5);
    check(is(b.press("Choix", 1), "animal.stud", {he, ""}), "retirer la saillie");
    v.show(she); v.turn(0);
    check(b.press("Geste", 5).empty() && text(v, "Avis") == "Seul un mâle peut être proposé", "une femelle ne se propose pas");

    // Relâcher : Annuler d'abord ; refusé tant qu'il porte quelque chose.
    int freed = 0;
    for (auto& id : v.listed()) {
        v.show(id); v.turn(0);
        const std::string why = book.why("animal.release", {id}, b.now);
        const auto r = b.press("Geste", 6);
        check(r.empty(), "relâcher demande d'abord");
        if (!why.empty()) { check(!v.dialog().open && text(v, "Avis") == spaced(why), why); continue; }
        check(v.dialog().open && v.dialog().danger && v.dialog().at == 1, "la question du départ choisit Annuler");
        v.act(Act::Accept); check(v.requests().empty(), "Entrée garde l'animal");
        b.press("Geste", 6); v.act(Act::Right); v.act(Act::Accept);
        check(is(v.requests(), "animal.release", {id}), "relâcher " + id);
        ++freed;
    }
    check(freed > 0, "un animal peut partir");

    // Mue : quatre formes, conditions cochées, question avant de consommer l'objet.
    int molted = 0;
    for (auto& id : v.listed()) for (int form = 0; form < 4; ++form) {
        v.show(id); v.turn(1);
        const Beast& a = *book.mine(id);
        const int is_now = book.form_index(a), step = is_now < 0 ? 0 : is_now % 2 + 1;
        b.go("Forme", form); b.look("mue");
        const auto r = b.press("Muer", 0);
        check(r.empty(), "la mue pose sa question");
        const std::string branch = form / 2 ? "b" : "a", why = book.why("animal.evolve", {id, branch}, b.now);
        if (v.dialog().open) {
            check(why.empty() && form % 2 == step, "seule la prochaine forme se demande");
            check(v.dialog().text.find(b.c.catalog.item(book.family(a).forms[size_t(form)].item).name) != std::string::npos, "l'objet consommé est nommé");
            b.look("question de mue");
            v.act(Act::Accept);
            check(is(v.requests(), "animal.evolve", {id, branch}), "muer " + id);
            ++molted;
        } else check(on(v, "Avis") && !text(v, "Avis").empty() && style(v, "Muer_00_Fond") == "EteintVif", "raison de ne pas muer");
        const bool past = is_now >= 0 && is_now / 2 == form / 2 && form <= is_now;
        int bad = 0;
        for (int i = 0; i < 4; ++i) { bad += style(v, Focus::name("Condition", i) + "_Texte") == "Mauvais"; check(on(v, Focus::name("Condition", i)) == !past, "une forme franchie ne demande plus rien"); }
        if (form % 2 == step && (is_now < 0 || is_now / 2 == form / 2)) check((bad == 0) == why.empty(), "les conditions disent la même chose que la raison");
    }
    check(molted > 0, "un animal prêt à muer dans la partie d'essai");
    v.show(he); v.turn(1);
    b.press("Peau", 0);
    check(v.dialog().open && v.dialog().danger, "revenir en arrière se confirme");
    v.act(Act::Right); v.act(Act::Accept);
    check(is(v.requests(), "animal.revert", {he}), "première peau");

    // Objet d'enclos : posé pour de bon.
    int placed = 0, full = 0;
    for (auto& p : book.places) {
        v.visit(p.id);
        check(v.page() == Mounts::kPen && v.chosen().empty(), "un lieu a sa page");
        b.look("lieu");
        // « Ce qui t'attend ici » dit la même chose que les raisons du serveur.
        for (auto& a : book.beasts) {
            if (a.pen != p.id || !a.listed.empty()) continue;
            auto told = [&](int i) { return (", " + text(v, Focus::name("Attend", i) + "_Texte") + ",").find(", " + a.name + ",") != std::string::npos; };
            check(told(0) == book.why("animal.collect", {a.id}, b.now).empty(), "récolte annoncée : " + a.name);
            check(told(2) == (a.due >= 0), "naissance annoncée : " + a.name);
            check(told(3) == (!p.id.empty() && a.due < 0 && book.unfit(a, a.female, b.now).empty()), "prêt pour un petit : " + a.name);
        }
        if (p.id.empty()) { check(is(b.press("Poser", 0), "ouvrir_ecran", {"Domaines"}), "l’écurie renvoie aux domaines"); continue; }
        b.press("Poser", 0);
        check(v.options().size() == book.rules.objects.size(), "tous les objets d'enclos");
        const auto options = v.options();
        for (size_t i = 0; i < options.size(); ++i) {
            if (!on(v, "Choisir")) b.press("Poser", 0);
            const Args args = {p.id, options[i]};
            const std::string why = book.why("pen.object", args, b.now);
            check(b.press("Choix", int(i)).empty(), "poser demande d'abord");
            if (!why.empty()) {
                ++full; check(text(v, "Avis") == spaced(why), why);
                if (why == book.missing(options[i])) for (const char* part : {"par h", "Aucun dans ton sac"}) check(text(v, Focus::name("Choix", int(i)) + "_Detail").find(part) != std::string::npos, "un objet absent montre son effet et le dit");
                continue;
            }
            check(v.dialog().open, "question de pose"); b.look("question de pose");
            v.act(Act::Accept);
            check(is(v.requests(), "pen.object", args), "poser" + said(args));
            ++placed;
        }
        while (on(v, "Choisir")) v.act(Act::Back);
    }
    check(placed > 0 && full > 0, "des objets posés et des objets manquants : " + std::to_string(placed) + ", " + std::to_string(full));
    reload();
}

// ---------------------------------------------------------------- Couple et naissance

void breeding(Bench& b, Json state) {
    Mounts& v = b.v;
    const HerdBook& book = v.book();
    v.feed("etat", state);
    int asked = 0, paid = 0;
    for (auto& id : v.listed()) {
        v.show(id); v.turn(2); b.look("reproduction");
        const Beast& a = *book.mine(id);
        const int other = a.female ? 1 : 0;
        b.press("Parent", other); b.look("choix du partenaire");
        const auto mates = v.options();
        check(mates.empty() == on(v, "Choix_Vide"), "sans partenaire, l'écran le dit");
        for (auto& mate : mates) { const Beast& m = *book.beast(mate); check(m.family == a.family && m.female != a.female, "partenaire de la même espèce"); }
        v.act(Act::Back);
        for (size_t i = 0; i < mates.size(); ++i) {
            b.press("Parent", other);
            const auto& now_listed = v.options();
            const std::string mate = now_listed[i];
            b.press("Choix", int(i));
            check(v.mate() == mate && !on(v, "Choisir"), "partenaire choisi");
            const Beast &m = a.female ? a : *book.beast(mate), &f = a.female ? *book.beast(mate) : a;
            if (m.due >= 0) { check(on(v, "Naissance") && !on(v, "Chances"), "une gestation remplace les chances"); continue; }
            check(on(v, "Chances") && v.focus().zone("Robe").count == kRobes, "vingt et une chances affichées");
            const std::string price = f.master.empty() ? "" : std::to_string(f.stud);
            const std::string why = book.why("animal.breed", {m.id, f.id, "false", price}, b.now);
            const auto r = b.press("Couple", 0);
            check(r.empty(), "un couple se confirme");
            // Chaque condition cochée se retrouve dans la raison, et l'inverse.
            int bad = 0;
            for (int k = 0; k < Mounts::kChecks; ++k) bad += (style(v, Focus::name("Regle", k) + "_Mere") == "Mauvais") + (style(v, Focus::name("Regle", k) + "_Pere") == "Mauvais");
            for (int k = 0; k < 3; ++k) bad += style(v, Focus::name("Commun", k) + "_Texte") == "Mauvais";
            check((bad == 0) == why.empty(), "conditions et raison d'accord : " + m.name + " et " + f.name + ", " + why);
            if (!why.empty()) { check(!v.dialog().open && text(v, "Avis") == spaced(why) && text(v, "Couple_Texte").find(spaced(why)) == 0, "raison écrite : " + why); continue; }
            const long long total = book.rules.fee + (price.empty() ? 0 : f.stud);
            check(v.dialog().open && text(v, "Dialogue_Note").find(number(total)) != std::string::npos && text(v, "Couple_00_Texte").find(number(total)) != std::string::npos, "le total est dit avant et pendant");
            b.look("question du couple");
            v.act(Act::Accept);
            check(is(v.requests(), "animal.breed", {m.id, f.id, "false", price}), "accoupler");
            v.answer("animal.breed", true, "");                    // le même couple revient depuis l'autre parent
            ++asked; paid += !price.empty();
        }
    }
    check(asked > 0 && paid > 0, "un couple possible et une saillie payée dans la partie d'essai : " + std::to_string(asked) + ", " + std::to_string(paid));

    // Le pollen change les chances et la demande ; il faut en avoir.
    std::string she;
    for (auto& a : book.beasts) if (a.female) for (auto& f : book.studs) if (she.empty() && f.family == a.family && book.why("animal.breed", {a.id, f.id, "true", std::to_string(f.stud)}, b.now).empty()) she = a.id;
    check(!she.empty(), "une femelle prête pour un mâle proposé");
    v.show(she); v.turn(2);
    const Beast stud = *book.beast(v.mate());
    b.go("Pollen", 0); v.act(Act::Accept); b.look("pollen");
    b.press("Couple", 0); check(text(v, "Dialogue_Note").find("Pollen") != std::string::npos, "le pollen est compté");
    // Le prix de l'éleveur change pendant la question : la demande garde celui qu'on a vu, le serveur tranchera.
    Json moved = state;
    for (auto& row : moved.find("saillies")->items) if (row["id"].str() == stud.id) row.set("stud", amount(double(stud.stud + 500)));
    v.feed("etat", moved);
    v.act(Act::Accept);
    check(is(v.requests(), "animal.breed", {she, stud.id, "true", stud.master.empty() ? "" : std::to_string(stud.stud)}), "le prix envoyé est celui de la question");
    moved.find("sac")->fields.erase(std::remove_if(moved.find("sac")->fields.begin(), moved.find("sac")->fields.end(), [&](const auto& kv) { return kv.first == book.rules.pollen; }), moved.find("sac")->fields.end());
    v.feed("etat", moved); v.show(she); v.turn(2);
    check(style(v, "Pollen_00_Case") == "Non", "sans pollen, la case se décoche");
    b.press("Pollen", 0); check(text(v, "Avis") == spaced(book.missing(book.rules.pollen)) && style(v, "Pollen_00_Case") == "Non", "pollen manquant");

    // Gestation, minute par minute, puis naissance.
    v.feed("etat", state);
    const Json* dam = pick(state, "betes", [](const Json& a) { return a["due"].kind == Json::Number; });
    const std::string mother = (*dam)["id"].str();
    const double due = (*dam)["due"].num();
    v.show(mother); v.turn(2);
    check(on(v, "Naissance_Temps") && style(v, "Couple_00_Fond") == "Eteint", "elle attend");
    check(b.press("Couple", 0).empty() && text(v, "Avis") == "Ce n’est pas encore l’heure", "trop tôt");
    Json barn = state;                                           // déplacée à l'écurie, elle y met bas : les places comptées sont celles de l'écurie
    pick(barn, "betes", [&](const Json& a) { return a["id"].str() == mother; })->set("pen", Json());
    barn.find("lieux")->items[0].set("places", amount(99));
    v.feed("etat", barn); v.show(mother); v.turn(2); b.look("elle attend à l'écurie");
    const Place* stable = book.place("");
    check(text(v, "Naissance_Texte").find("à l’écurie, il en reste " + std::to_string(stable->places - stable->used)) != std::string::npos && style(v, "Commun_03_Texte") != "Mauvais", "les places de l'écurie : " + text(v, "Naissance_Texte"));
    v.feed("etat", state);
    v.clock(static_cast<long long>((due - 1) * 3600)); b.look("une heure avant");
    check(text(v, "Couple_00_Texte").find("1\u00A0h") != std::string::npos, "une heure avant : " + text(v, "Couple_00_Texte"));
    v.clock(static_cast<long long>(std::ceil(due * 3600)) + 1); b.look("à l'heure");
    check(style(v, "Couple_00_Fond") != "Eteint" && text(v, "Naissance_Titre") == "La naissance n’attend que toi", "prête sans autre rafraîchissement");
    check(is(b.press("Couple", 0), "animal.birth", {mother}), "accueillir");
    Json born = state;
    Json baby = *pick(born, "betes", [&](const Json& a) { return a["id"].str() == mother; });
    pick(born, "betes", [&](const Json& a) { return a["id"].str() == mother; })->set("due", Json());
    baby.set("id", word("a9999")); baby.set("name", Json()); baby.set("due", Json()); baby.set("growth", amount(0)); baby.set("xp", amount(0)); baby.set("generation", amount(2));
    Json parents; parents.kind = Json::Array; parents.items = {word(mother), Json()};
    baby.set("parents", parents);
    born.find("betes")->items.push_back(baby);
    v.feed("etat", born); v.answer("animal.birth", true, "");
    check(v.chosen() == "a9999" && v.page() == Mounts::kAnimal && on(v, "Bandeau") && text(v, "Nom") == "Sans nom", "le nouveau-né est montré");
    b.look("nouveau-né");
    v.feed("etat", state);
    check(v.chosen() != "a9999", "un animal disparu laisse sa place");
    v.clock(static_cast<long long>(b.c.data["heure"].num()));
}

// ---------------------------------------------------------------- Ce qui se paie ne part qu'une fois, et la réponse dit ce qui s'est passé

void answers(Bench& b, const Json& state) {
    Mounts& v = b.v;
    const HerdBook& book = v.book();
    v.feed("etat", state);
    long long clock = static_cast<long long>(b.c.data["heure"].num());
    auto twice = [&](const std::string& what, auto&& again, const std::string& said) {   // « again » refait tout le chemin, question comprise
        v.clock(clock += 60); again();                            // au-delà de la patience, une ancienne demande ne retient plus rien
        const auto r = v.requests();
        check(r.size() == 1, what + " : la demande part");
        if (r.size() != 1) return;
        again();
        check(v.requests().empty() && text(v, "Avis") == kWait, what + " : la même ne part pas deux fois");
        v.answer(r[0].verb, true, "");
        check(text(v, "Avis") == spaced(said) && on(v, "Avis") == !said.empty(), what + " : « " + text(v, "Avis") + " »");
        b.look(what);
    };
    auto agree = [&] { check(v.dialog().open, "une question d'abord"); while (v.dialog().open && v.dialog().at) v.act(Act::Right); v.act(Act::Accept); };
    auto find = [&](auto&& keep) { for (auto& id : v.listed()) if (keep(id)) return id; return std::string(); };
    const double now = b.now;

    const std::string dirty = find([&](const std::string& id) { return book.why("animal.care", {id}, now).empty(); });
    v.show(dirty); v.turn(0);
    twice("soigner", [&] { b.go("Geste", 0); v.act(Act::Accept); }, "");
    const std::string free = find([&](const std::string& id) { return book.why("animal.release", {id}, now).empty(); });
    v.show(free); v.turn(0);
    twice("relâcher", [&] { b.go("Geste", 6); v.act(Act::Accept); agree(); }, book.mine(free)->name + " retourne à la nature.");
    std::string ripe; int form = 0;
    for (auto& id : v.listed()) for (int i = 0; i < 4; ++i) if (ripe.empty() && book.why("animal.evolve", {id, i ? "b" : "a"}, now).empty()) { ripe = id; form = i * 2 + (book.form_index(*book.mine(id)) < 0 ? 0 : 1); break; }
    v.show(ripe); v.turn(1); b.go("Forme", form);
    twice("muer", [&] { b.go("Muer", 0); v.act(Act::Accept); agree(); }, book.mine(ripe)->name + " devient " + book.family(*book.mine(ripe)).forms[size_t(form)].name + ".");
    std::string she;
    for (auto& a : book.beasts) if (a.female) for (auto& f : book.studs) if (she.empty() && f.family == a.family && book.why("animal.breed", {a.id, f.id, "false", std::to_string(f.stud)}, now).empty()) she = a.id;
    v.show(she); v.turn(2);
    twice("accoupler", [&] { b.go("Couple", 0); v.act(Act::Accept); agree(); }, book.mine(she)->name + " attend un petit.");

    // Cacher l'écran ne laisse ni question ni panneau derrière lui.
    v.clock(clock += 60);
    b.go("Couple", 0);
    v.act(Act::Accept); check(v.dialog().open, "question ouverte");
    v.away(); check(!v.dialog().open && !on(v, "Avis"), "l'écran caché, la question se ferme"); v.opened();
    v.show(dirty); v.turn(0); b.go("Geste", 1); v.act(Act::Accept); check(on(v, "Choisir"), "choix ouvert");
    v.away(); v.opened(); check(!on(v, "Choisir") && v.focus().on("Geste", 1), "l'écran rouvert retrouve la page, sans panneau"); b.look("rouvert");
    v.feed("etat", state);
    v.clock(static_cast<long long>(b.c.data["heure"].num()));
}

// ---------------------------------------------------------------- Au relais, et l'enclos qu'un rang ne permet plus

void shelter(Bench& b, const Json& state) {
    Mounts& v = b.v;
    const HerdBook& book = v.book();
    const Json& trial = b.c.data["epreuves"]["relais"];
    Json moved = state;
    moved.set("betes", trial["betes"]); moved.set("lieux", trial["lieux"]);
    check(v.feed("etat", moved), "relais : état lisible");
    int waiting = 0, locked = 0;
    for (auto& t : trial["gestes"].items) {
        const Args args = texts(t.items[1]);
        const std::string got = book.why(t.items[0].str(), args, b.now), want = t.items[2].str();
        check(got == want, "relais, " + t.items[0].str() + said(args) + " : « " + got + " » au lieu de « " + want + " »");
        waiting += want.find("Il t’attend au relais") == 0; locked += want == "Cet enclos n’est pas à toi";
    }
    check(waiting > 20 && locked > 4, "des refus au relais et devant l'enclos fermé : " + std::to_string(waiting) + ", " + std::to_string(locked));

    const Place* relay = book.place(kRelay);
    check(relay && relay->used == 3 && v.visit(kRelay) && v.page() == Mounts::kPen && v.focus().on("Ligne", 0), "le relais vient en tête de liste");
    b.look("relais");
    check(!on(v, "Objet_00") && is(b.press("Poser", 0), "ouvrir_ecran", {"Domaines"}), "le relais renvoie aux domaines");
    std::string first;
    int expecting = 0;
    for (auto& a : book.beasts) {
        if (!a.away) continue;
        if (first.empty()) first = a.id;
        v.show(a.id); v.turn(0); b.look("au relais");
        check(on(v, "Bandeau") && text(v, "Bandeau_Texte") == "Attend au relais une place", "le portrait le dit : " + a.name);
        const Life now = book.life(a, b.now), later = book.life(a, b.now + 500);
        check(now.gauges == later.gauges && now.growth == later.growth && now.product == later.product, "au relais, le temps s'arrête");
        for (int g : {0, 1, 2, 4, 5}) check(b.press("Geste", g).empty() && !on(v, "Choisir") && text(v, "Avis") == spaced(book.why("animal.care", {a.id}, b.now)), "rien avant de lui faire une place");
        b.press("Geste", 3); b.look("faire une place");
        const auto options = v.options();
        check(on(v, "Choisir") && std::count(options.begin(), options.end(), "") == 1 && std::count(options.begin(), options.end(), kRelay) == 0, "on lui propose l'écurie et les enclos, jamais le relais");
        const bool bare = std::all_of(a.gear.begin(), a.gear.end(), [](const std::string& g) { return g.empty(); }) && a.skin.empty() && a.due < 0;
        v.act(Act::Back); v.turn(0); b.look("relâcher au relais");
        check(bare == book.why("animal.release", {a.id}, b.now).empty() && text(v, "Geste_06_Texte") != "Attend au relais", "relâcher reste permis au relais, et dit sa vraie raison : " + text(v, "Geste_06_Texte"));
        for (int page = 1; page < Mounts::kTabs; ++page) { v.turn(page); b.look("au relais, page " + std::to_string(page)); }
        if (a.due >= 0) { v.turn(2); check(text(v, "Naissance_Texte").find("Rien ne naît au relais") != std::string::npos, "une mère au relais doit d'abord avoir une place"); ++expecting; }
    }
    check(expecting == 1, "une mère attend au relais");
    // Une place libre : la demande part.
    Json roomy = moved;
    roomy.find("lieux")->items[0].set("places", amount(99));
    v.feed("etat", roomy); v.show(first); v.turn(0); b.press("Geste", 3);
    const auto options = v.options();
    check(is(b.press("Choix", int(std::find(options.begin(), options.end(), "") - options.begin())), "animal.move", {first, ""}), "du relais à l'écurie");
    // L'enclos fermé garde ses animaux à l'écran, mais n'accepte ni objet ni visiteur.
    for (auto& p : book.places) {
        if (p.open) continue;
        v.visit(p.id); b.look("enclos fermé");
        check(b.press("Poser", 0).empty() && !on(v, "Choisir") && text(v, "Avis") == "Cet enclos n’est pas à toi", "rien à poser dans un enclos fermé");
        check(std::any_of(book.beasts.begin(), book.beasts.end(), [&](const Beast& a) { return a.pen == p.id; }), "ses animaux restent visibles");
    }
    v.feed("etat", state);
    check(!book.place(kRelay), "sans personne au relais, il disparaît");
}

// ---------------------------------------------------------------- Vides, extrêmes, guilde

// Ce que la partie commune ne montre pas : plein, fini, lié, trop jeune, trop parents, trop cher, au sommet.
void situations(Bench& b, const Json& state) {
    Mounts& v = b.v;
    const auto& all = b.c.data["epreuves"]["situations"].items;
    int sold = 0;
    check(all.size() >= 4, "des situations rares à rejouer");
    for (auto& s : all) {
        const std::string name = s["nom"].str();
        check(v.feed("etat", s["etat"]), "état lisible : " + name);
        sums(b, s, name);
        for (auto& a : b.v.book().beasts) if (!a.listed.empty()) {
            const Life early = b.v.book().life(a, b.now), late = b.v.book().life(a, b.now + 500);
            check(early.gauges == late.gauges && early.growth == late.growth && early.product == late.product, "en vente, le temps s'arrête : " + a.name);
            ++sold;
        }
        for (auto& id : v.listed()) for (int page = 0; page < Mounts::kTabs; ++page) { v.show(id); v.turn(page); b.look(name + ", page " + std::to_string(page)); }
    }
    check(sold > 0, "un animal en vente");
    check(v.feed("etat", state), "retour à la partie commune");
}

void edges(Bench& b, const Json& state) {
    Mounts& v = b.v;
    // Une donnée fausse est refusée entière : rien ne bouge.
    const std::string before = v.chosen();
    const size_t herd = v.listed().size();
    auto refuse = [&](const char* list, const char* key, const Json& value, const std::string& what) {
        Json bad = state;
        bad.find(list)->items[0].set(key, value);
        check(!v.feed("etat", bad) && v.listed().size() == herd && v.chosen() == before, "refusé : " + what);
    };
    refuse("betes", "family", word("dragon"), "espèce inconnue");
    refuse("betes", "sex", word("X"), "sexe inconnu");
    refuse("betes", "coat", word("bleu"), "robe illisible");
    refuse("betes", "form", word("licorne"), "forme inconnue");
    refuse("betes", "gauges", Json(), "jauges absentes");
    refuse("betes", "xp", amount(-4), "expérience négative");
    refuse("betes", "growth", amount(std::nan("")), "croissance qui n'est pas un nombre");
    refuse("saillies", "stud", Json(), "saillie sans prix");
    refuse("lieux", "places", word("huit"), "places illisibles");
    refuse("lieux", "id", word("e99"), "pas d'écurie");
    Json odd;
    odd.kind = Json::Object; odd.set("licorne", word("lived"));
    refuse("betes", "marks", odd, "empreinte inconnue");
    odd = Json(); odd.kind = Json::Object; odd.set("saddle", word("licorne"));
    refuse("betes", "gear", odd, "pièce de harnais inconnue");
    Json bad = state;
    bad.find("lieux")->items.clear();
    check(!v.feed("etat", bad) && v.listed().size() == herd && v.chosen() == before, "refusé : aucun lieu, pas même l'écurie");
    bad = state;
    for (const char* thing : {"licorne", ""}) {
        Json* pen = pick(bad, "lieux", [](const Json& p) { return !p["things"].items.empty(); });
        check(pen != nullptr, "un enclos garni");
        if (!pen) break;
        pen->find("things")->items[0].set("item", word(thing));
        check(!v.feed("etat", bad), std::string("objet d'enclos inconnu refusé : « ") + thing + " »");
        bad = state;
    }
    bad.find("sac")->set("licorne", amount(1)); check(!v.feed("etat", bad), "objet inconnu refusé");
    check(!v.feed("regles", state) && !v.feed("montrer", word("x")) && v.listed().size() == herd, "règles et choix illisibles refusés");
    b.look("après les refus");

    // Aucun animal, puis aucun enclos.
    Json none = state;
    none.find("betes")->items.clear();
    check(v.feed("etat", none) && v.listed().empty() && on(v, "Liste_Vide") && v.page() == Mounts::kPen, "sans animal, l'écran dit comment en avoir");
    b.look("sans animal");
    v.act(Act::NextTab); check(on(v, "Avis"), "rien à montrer"); b.look("sans animal, page suivante");
    none.find("lieux")->items.resize(1);
    v.feed("etat", none); b.look("sans enclos");
    Json alone = state;
    alone.find("lieux")->items.resize(1); alone.find("saillies")->items.clear();
    alone.find("betes")->items.resize(1); alone.find("betes")->items[0].set("pen", Json());
    v.feed("etat", alone); v.show(alone["betes"].items[0]["id"].str()); v.turn(0);
    b.press("Geste", 3); check(v.options().empty() && on(v, "Choix_Vide"), "aucun lieu où aller"); b.look("nulle part"); v.act(Act::Back);
    v.turn(2); check(on(v, "Naissance"), "seul, il lui manque un partenaire"); b.look("sans partenaire");

    // Recherche vaine, puis effacée.
    v.feed("etat", state);
    v.show(v.listed()[0]); v.turn(2);
    v.type("Recherche", "zzz"); check(v.page() == 2, "une recherche vaine garde la page"); check(v.listed().empty() && on(v, "Liste_Vide") && on(v, "Page_Vide"), "recherche sans résultat"); b.look("recherche vaine");
    v.act(Act::Accept); v.act(Act::NextTab); b.look("recherche vaine, gestes");
    v.act(Act::Back); check(v.listed().size() == herd && !v.closing(), "Retour efface la recherche");
    v.act(Act::Back); check(v.closing(), "Retour ferme l'écran"); v.opened();
    for (auto& a : v.book().beasts) if (!a.name.empty()) { v.type("Recherche", a.name); check(!v.listed().empty() && v.chosen() == a.id, "trouver " + a.name); }
    v.type("Recherche", "");
    std::set<Args> orders;
    for (int i = 0; i < 4; ++i) { v.act(Act::Alt1); check(v.listed().size() == herd, "trier ne perd personne"); orders.insert(v.listed()); b.look("tri"); }
    check(orders.size() >= 3, "les tris diffèrent : " + std::to_string(orders.size()));

    // Un très grand élevage, des nombres énormes et des noms longs.
    Json huge = state;
    auto& beasts = huge.find("betes")->items;
    const Json model = beasts[0];
    for (int i = 0; i < 150; ++i) { Json a = model; a.set("id", word("z" + std::to_string(i))); a.set("name", word("WWWWWWWWWWWWWWWWWWWW")); a.set("pen", Json()); a.set("due", Json()); a.set("xp", amount(9e14)); beasts.push_back(a); }
    huge.set("or", amount(8e15)); huge.find("lieux")->items[0].set("places", amount(900));
    for (auto& s : huge.find("saillies")->items) s.set("stud", amount(1e9));
    check(v.feed("etat", huge) && v.listed().size() == herd + 150, "cent cinquante animaux de plus");
    v.act(Act::End); check(v.focus().on("Ligne", v.focus().zone("Ligne").count - 1), "Fin va au dernier");
    for (int page = 0; page < Mounts::kTabs; ++page) { v.turn(page); b.look("très grand élevage"); }
    v.clock(4000000000LL); b.look("un siècle plus tard");
    v.clock(static_cast<long long>(b.c.data["heure"].num()));

    // Guilde : personne ne relâche ni ne propose sans en avoir le droit. Aucune commande n'en donne encore ; l'état est composé ici.
    Json shared = state;
    Json* pen = &shared.find("lieux")->items[1];
    Json* beast = pick(shared, "betes", [&](const Json& a) { return a["sex"].str() == "M" && a["pen"].str() == pen->find("id")->text; });
    check(beast != nullptr, "un mâle dans le premier enclos");
    if (!beast) return;
    pen->set("guild", yes()); beast->set("guild", yes()); beast->set("locked", yes());
    v.feed("etat", shared);
    const std::string id = beast->find("id")->text;
    v.show(id); v.turn(0); b.look("animal de guilde");
    for (int g : {5, 6}) check(b.press("Geste", g).empty() && text(v, "Avis") == "Cet animal n’est pas à toi" && !v.dialog().open, "sans le droit, ni saillie ni départ");
    b.press("Geste", 3);
    for (size_t i = 0; i < v.options().size(); ++i) check(b.press("Choix", int(i)).empty() && on(v, "Avis"), "un animal de guilde reste chez sa guilde");
    v.act(Act::Back);
    beast->set("listed", word("l1")); beast->set("pen", Json());
    v.feed("etat", shared); v.show(id); v.turn(0); b.look("animal en vente");
    for (int g = 0; g < Mounts::kGestures; ++g) check(b.press("Geste", g).empty() && !on(v, "Choisir") && !v.dialog().open && on(v, "Avis"), "en vente, il n'écoute plus");
    v.feed("etat", state);
}

}  // namespace

void mounts(const Case& c) {
    static const std::pair<const char*, int> pools[] = {{"Ligne", Mounts::kRows}, {"Onglet", Mounts::kTabs}, {"Geste", Mounts::kGestures}, {"Harnais", Mounts::kHarness}, {"Forme", kForms}, {"Parent", 2}, {"Regle", Mounts::kChecks},
                                                        {"Commun", Mounts::kCommon}, {"Robe", kRobes}, {"Aieul", Mounts::kElders}, {"Objet", Mounts::kThings}, {"Choix", Mounts::kChoices}};
    for (auto& [name, count] : pools) check(c.pool(name) == count, std::string("montures : même nombre dans la fiche et le C++ : ") + name);
    Bench b(c);
    b.look("ouverture");
    rules(b);
    keyboard(b);
    requests(b, c.data["etat"]);
    breeding(b, c.data["etat"]);
    answers(b, c.data["etat"]);
    shelter(b, c.data["etat"]);
    situations(b, c.data["etat"]);
    edges(b, c.data["etat"]);

    std::mt19937 dice(c.seed);
    long long clock = static_cast<long long>(c.data["heure"].num());
    shake(b.v, c, dice, 2500, "montures au hasard", {"", "a", "Ressac", "zzz", "femelle", "é", "12", "Grand Large"}, [&] {
        const bool some = on(b.v, "PageAnimal") + on(b.v, "PageMue") + on(b.v, "PageCouple") + on(b.v, "PageLignee") + on(b.v, "PageEnclos") + on(b.v, "Page_Vide") == 1;
        check(some, "une page et une seule");
        check(!on(b.v, "Choisir") || !b.v.options().empty() || on(b.v, "Choix_Vide") || on(b.v, "Renommer"), "un choix vide le dit");
        const unsigned r = unsigned(dice() % 60);
        if (r == 0) b.v.feed("etat", c.data["etat"]);
        else if (r == 1) { Json few = c.data["etat"]; few.find("betes")->items.resize(dice() % 4); b.v.feed("etat", few); }
        else if (r == 7) { Json moved = c.data["etat"]; moved.set("betes", c.data["epreuves"]["relais"]["betes"]); moved.set("lieux", c.data["epreuves"]["relais"]["lieux"]); b.v.feed("etat", moved); }
        else if (r < 6) { clock += static_cast<long long>(dice() % 90000); b.v.clock(clock); }
        else if (r == 6) b.v.answer("animal.birth", false, "Fais d’abord de la place");
    });
}

}  // namespace aelyra::ui::test
