#include "../workbench.h"

#include <algorithm>
#include <array>
#include <functional>
#include <iterator>
#include <map>
#include <random>

#include "../../combat/temper.h"
#include "kit.h"

namespace aelyra::ui::test {

using namespace craft;
using aelyra::Work;

namespace {

using Args = std::vector<std::string>;

Args texts(const Json& row) { Args out; for (auto& a : row.items) out.push_back(a.str()); return out; }
std::string said(const Args& args) { std::string out; for (auto& a : args) out += " " + a; return out; }
Work read_work(const Json& o) {
    Work w;
    w.recipe = o["recipe"].str(); w.count = int(o["count"].num()); w.need = int(o["need"].num()); w.hold = int(o["hold"].num()); w.form = int(o["form"].num()); w.care = int(o["care"].num());
    w.mood = o["mood"].str(); w.next = o["next"].str(); w.last = o["last"].str(); w.sign = o["signed"].truthy();
    return w;
}

// ---------------------------------------------------------------- Le modèle, comparé aux réponses du serveur de référence

void answers(const Case& c) {
    CraftDesk desk(c.catalog);
    std::string error;
    check(desk.load(c.data["regles"], error), "atelier : règles lisibles, " + error);
    int accepted = 0, refused = 0;
    for (auto& world : c.data["temoins"]["mondes"].items) {
        check(desk.read(world["etat"]), "atelier : état lisible, " + world["nom"].str());
        for (auto& t : world["demandes"].items) {
            const Args args = texts(t.items[1]);
            const std::string got = desk.why(t.items[0].str(), args), want = t.items[2].str();
            (want.empty() ? accepted : refused)++;
            check(got == want, world["nom"].str() + " : " + t.items[0].str() + said(args) + " : « " + got + " » au lieu de « " + want + " »");
        }
    }
    check(accepted > 100 && refused > 1000, "des demandes acceptées et des refus prévus : " + std::to_string(accepted) + ", " + std::to_string(refused));

    // Ce que rend un ouvrage posé là, procédés retrouvés compris.
    for (auto& t : c.data["temoins"]["ouvrages"].items) {
        Json state = c.data["etat"];
        for (auto& [id, q] : state.find("procedes")->fields) { const auto& known = t.items[2].items; q.find("connu")->flag = std::any_of(known.begin(), known.end(), [&, name = id](const Json& k) { return k.str() == name; }); }
        check(desk.read(state), "atelier : état lisible pour un ouvrage");
        const Work w = read_work(t.items[0]);
        const Outcome o = desk.outcome(w);
        const Json& want = t.items[1];
        std::map<std::string, long long> back, wanted;
        for (auto& p : o.back) back[p.first] = p.second;
        for (auto& [item, n] : want["back"].fields) wanted[item] = static_cast<long long>(n.num());
        check(o.recipe == w.recipe && o.grade == want["grade"].str() && o.item == want["item"].str() && o.qty == static_cast<long long>(want["qty"].num()) && back == wanted,
              "ouvrage posé, " + w.recipe + " : " + o.grade + " " + o.item + " ×" + std::to_string(o.qty) + " au lieu de " + want["grade"].str() + " " + want["item"].str() + " ×" + std::to_string(int(want["qty"].num())));
    }
}

// Le meilleur rang encore possible, trouvé sans rien abréger : toutes les humeurs, tous les gestes. Lent, donc sur de petits ouvrages.
struct Slow {
    const CraftBook& book;
    std::map<std::string, int> seen;
    int rank(const Work& w) const { return int(&book.grade(w) - book.grades().data()); }
    int best(const Work& w) {
        if (w.hold <= 0) return rank(w);
        const std::string key = std::to_string(w.hold) + "," + std::to_string(w.form) + "," + std::to_string(w.care) + w.mood + w.next + w.last + (w.sign ? "!" : "");
        const auto it = seen.find(key);
        if (it != seen.end()) return it->second;
        int top = rank(w);
        for (const char* act : {"shape", "polish", "rest", "sign"}) {
            CraftBook::Turn t;
            std::string error;
            if (!book.gesture(w, act, t, error)) continue;
            for (auto& now : book.moods()) for (auto& then : book.moods()) {
                if (t.fresh ? !now.restful : now.id != w.next) continue;
                if (t.good && !then.restful) continue;
                Work next = t.work;
                next.mood = now.id; next.next = then.id;
                top = std::max(top, best(next));
            }
        }
        return seen[key] = top;
    }
};

void hopes(const Case& c) {
    CraftDesk desk(c.catalog);
    std::string error;
    check(desk.load(c.data["regles"], error) && desk.read(c.data["etat"]), "atelier : règles et état lisibles");
    const CraftBook& book = desk.book();
    std::mt19937 dice(c.seed);
    std::map<std::string, const Recipe*> one;                     // un ouvrage par métier
    for (auto& [id, r] : book.recipes()) one.emplace(r.trade, &r);
    std::map<int, int> met;
    for (auto& [trade, r] : one) {
        Slow slow{book, {}};
        for (int k = 0; k < 60; ++k) {
            Work w;
            w.recipe = r->id; w.count = 1; w.need = 10; w.hold = 1 + int(dice() % 7);
            w.form = int(dice() % 14); w.care = int(dice() % 18); w.sign = dice() % 2;
            w.mood = book.moods()[dice() % book.moods().size()].id; w.next = book.moods()[dice() % book.moods().size()].id;
            w.last = std::array<const char*, 3>{"", "shape", "polish"}[dice() % 3];
            const int want = slow.best(w), got = desk.hope(w);
            ++met[want];
            check(got == want, "espoir, " + trade + ", " + std::to_string(w.hold) + " gestes, forme " + std::to_string(w.form) + ", soin " + std::to_string(w.care) + ", " + w.mood + " puis " + w.next + " : rang " + std::to_string(got) + " au lieu de " + std::to_string(want));
        }
    }
    check(met.size() == book.grades().size(), "chaque rang est l'espoir de quelqu'un");
}

// ---------------------------------------------------------------- L'écran

Json word(const std::string& s) { Json j; j.kind = Json::String; j.text = s; return j; }
Json amount(double v) { Json j; j.kind = Json::Number; j.number = v; return j; }
Json yes(bool on = true) { Json j; j.kind = Json::Bool; j.flag = on; return j; }
Json thing() { Json j; j.kind = Json::Object; return j; }
Json list(const Args& words) { Json j; j.kind = Json::Array; for (auto& w : words) j.items.push_back(word(w)); return j; }
Json as_json(const Work& w) {
    Json o = thing();
    o.set("recipe", word(w.recipe)); o.set("count", amount(double(w.count))); o.set("need", amount(w.need)); o.set("hold", amount(w.hold)); o.set("form", amount(w.form)); o.set("care", amount(w.care));
    o.set("mood", word(w.mood)); o.set("next", word(w.next)); o.set("last", word(w.last)); o.set("signed", yes(w.sign));
    return o;
}
Json with(Json state, const Work* work) { state.set("ouvrage", work ? as_json(*work) : Json()); return state; }
bool is(const std::vector<Request>& r, const std::string& verb, const Args& args) { return r.size() == 1 && r[0].verb == verb && r[0].args == args; }
bool starts(const std::string& text, const std::string& with) { return text.compare(0, with.size(), with) == 0; }
bool off(Screen& v, const std::string& button) { return starts(style(v, button + "_Fond"), "Eteint"); }

struct Table {
    const Case& c;
    Workbench v;

    explicit Table(const Case& k) : c(k), v(k.catalog) {
        v.opened();
        v.clock(static_cast<long long>(c.data["heure"].num()));
        check(v.feed("regles", c.data["regles"]) && v.feed("etat", c.data["etat"]), "atelier : règles et état lisibles");
    }
    const CraftDesk& desk() const { return v.desk(); }
    void look(const std::string& when) { verify(v, c.sheet, "atelier, " + when); }
    Json world(const std::string& name) const {
        for (auto& w : c.data["temoins"]["mondes"].items) if (w["nom"].str() == name) return w["etat"];
        check(false, "monde témoin absent : " + name);
        return c.data["etat"];
    }
    // De tout dans le sac et la bourse pleine : seul le métier, le lieu ou la pièce peut encore refuser.
    Json rich(Json state) const {
        Json& bag = *state.find("sac");
        for (auto& [id, r] : desk().book().recipes()) for (auto& p : r.inputs) bag.set(p.first, amount(1));
        for (auto& p : desk().processes()) for (auto& id : p.among) bag.set(id, amount(1));
        Tempering t;
        for (const char* piece : {"tide_axe", "beat_great"}) for (int tier = 1; tier <= int(desk().steps().size()); ++tier) if (desk().stage(piece, tier, t)) for (auto& p : t.asks) bag.set(p.first, amount(1));
        for (auto& f : bag.fields) f.second = amount(400);
        state.set("or", amount(90000));
        return state;
    }
    // Et des mains sûres, reposées, dans tous les métiers.
    Json able(Json state) const {
        state = rich(state);
        for (auto& f : state.find("metiers")->fields) f.second.set("faites", amount(130));
        state.set("niveau", amount(24)); state.set("ouvrages", amount(5));
        return state;
    }
    void enter(const Json& state) { check(v.feed("etat", state), "atelier : état lu, " + state["ouvrage"]["recipe"].str() + " ×" + std::to_string(int(state["ouvrage"]["count"].num())) + ", " + std::to_string(int(state["ouvrage"]["hold"].num())) + " gestes"); v.requests(); }
    std::vector<Request> click(const std::string& zone, int index) {
        const Zone& z = v.focus().zone(zone);
        check(index < z.count, "à portée de clic : " + zone + " " + std::to_string(index));
        v.mouse(Mouse::Click, Focus::name(zone, index - z.top * z.cols));
        return v.requests();
    }
    std::vector<Request> yes_to() { v.mouse(Mouse::Click, "Dialogue_Oui"); return v.requests(); }
    bool told(const std::string& reason) { return text(v, "Avis") == spaced(reason); }
    // Va d'un groupe à une case avec les seules flèches, comme le ferait une personne sans souris.
    bool reach(const std::string& zone, int index) {
        const bool above = zone == "Metier" || zone == "Faisable";
        std::mt19937 dice(7);
        for (int k = 0; k < 4000; ++k) {
            if (v.focus().on(zone, index)) return true;
            if (!v.focus().on("Ligne")) v.act(Act(dice() % 4));
            else if (above) { v.act(Act::Home); v.act(Act::Up); }
            else v.act(Act::Right);                               // de haut en bas, la liste changerait de page
        }
        return false;
    }
};

// Ce que la page annonce est ce que les règles répondront.
void agrees(Table& t, const std::string& at) {
    Workbench& v = t.v;
    const CraftDesk& d = t.desk();
    const std::string id = v.chosen().id, where = at + ", " + id;
    if (v.page() == Workbench::kMake) {
        const Recipe& r = *d.book().recipe(id);
        const std::string quick = d.why("craft.make", {id, "1"}), slow = d.why("work.start", {id, "1"});
        check(off(v, "Faire_00") == !quick.empty(), where + " : « Fabriquer » dit s'il est permis");
        check(off(v, "Faire_01") == (!slow.empty() && !d.work()), where + " : « Soigner » dit s'il est permis");
        check((style(v, "Fabriquer_Note") == "Alerte") == !quick.empty() && (quick.empty() || starts(spaced(quick) + ".", text(v, "Fabriquer_Note").substr(0, text(v, "Fabriquer_Note").size() - 1))), where + " : la raison est écrite sous le bouton");
        int lacks = 0, red = 0;
        for (auto& p : r.inputs) lacks += d.held(p.first) < p.second;
        for (int i = 0; i < Workbench::kNeeds; ++i) red += on(v, Focus::name("Matiere", i)) && style(v, Focus::name("Matiere", i) + "_Compte") == "Manque";
        check(lacks == red, where + " : chaque matière qui manque se voit");
        for (int i = 0; i < Workbench::kCosts; ++i) if (on(v, Focus::name("CoutLigne", i)) && style(v, Focus::name("CoutLigne", i) + "_Valeur") == "Moins") ++lacks;
        check((lacks == 0) == (quick.empty() || quick == d.why("craft.make", {"r_nothing", "1"})), where + " : tout est vert quand on peut fabriquer");
    } else if (v.page() == Workbench::kTemper) {
        const Args args = [&] { Tempering s; std::string e; Args a = {id, d.step(id, s, e) ? std::to_string(s.fee) : "0"}; if (v.chosen().worn) a.push_back("worn"); return a; }();
        const std::string why = d.why("forge.temper", args);
        check(off(v, "Forger_01") == !why.empty(), where + " : « Tremper » dit s'il est permis, " + why);
        check(off(v, "Forger_00") == (v.chosen().worn || !d.why("forge.undo", {id, "1"}).empty()), where + " : « Défaire » dit s'il est permis");
        const int is = untemper(id).second, most = d.most(id);
        for (int i = 0; i < int(d.steps().size()); ++i) check(style(v, Focus::name("Etape", i) + "_Marque") == (i < is ? "Faite" : i >= most ? "Fermee" : i == is ? "Prochaine" : "Loin"), where + " : couture " + std::to_string(i + 1));
        check(is == most || text(v, "Etape_Note") == spaced(why.empty() ? "Tout est prêt." : why + "."), where + " : ce qui bloque la trempe est écrit");
    } else if (v.page() == Workbench::kLost) {
        const Process& p = *d.process(id);
        const bool known = d.bench().quests.at(id).known;
        check(on(v, "Chercher_00") == !known && v.focus().zone("Parmi").count == (known ? 0 : int(p.among.size())), where + " : un procédé retrouvé ne se cherche plus");
        if (!known) check(off(v, "Chercher_01") == !d.why("lost.learn", {id, std::to_string(p.fee)}).empty(), where + " : « Apprendre » dit s'il est permis");
    }
}

void pages(Table& t) {
    Workbench& v = t.v;
    std::map<int, int> seen;
    for (auto& world : t.c.data["temoins"]["mondes"].items) {
        check(v.feed("etat", world["etat"]), "atelier : " + world["nom"].str());
        for (int page = 0; page < Workbench::kTabs; ++page) {
            const std::string at = world["nom"].str() + ", onglet " + std::to_string(page);
            v.turn(page);
            t.look(at);
            if (seen.empty() && page == Workbench::kMake) check(v.focus().on("Ligne", 0) && v.chosen() == v.rows()[0] && t.desk().why("craft.make", {v.chosen().id, "1"}).empty(), "l'écran s'ouvre sur la première recette à portée");
            v.act(Act::Home);
            check(v.page() == page && v.rows().size() == size_t(v.focus().zone("Ligne").count), at + " : la liste a toutes ses lignes");
            if (page == Workbench::kWork) { check(on(v, "Ouvrage") == (t.desk().work() != nullptr) && on(v, "Etabli") == !on(v, "Ouvrage"), at + " : l'ouvrage, ou l'établi vide"); ++seen[page]; continue; }
            for (size_t i = 0; i < v.rows().size(); ++i) {
                check(v.focus().on("Ligne", int(i)) && v.rows()[i] == v.chosen(), at + " : la page suit la liste");
                agrees(t, at);
                t.look(at + ", ligne " + std::to_string(i));
                v.act(Act::Down);
                ++seen[page];
            }
        }
    }
    check(seen[Workbench::kMake] > 1000 && seen[Workbench::kTemper] > 50 && seen[Workbench::kLost] > 50, "toutes les pages de tous les mondes : " + std::to_string(seen[0]) + ", " + std::to_string(seen[2]) + ", " + std::to_string(seen[3]));
}

// ---------------------------------------------------------------- Au clavier seul

void keyboard(Table& t) {
    Workbench& v = t.v;
    struct Spot { int page; const char *zone; bool keeps; };       // `keeps` : y aller ne change pas la ligne choisie
    static constexpr Spot spots[] = {{0, "Metier", false}, {0, "Faisable", false}, {0, "Matiere", true}, {0, "Faire", true}, {2, "Etape", true}, {2, "Demande", true}, {2, "Forger", true}, {3, "Parmi", true}, {3, "Place", true}, {3, "Chercher", true}};
    t.enter(t.rich(t.world("à Oréa")));
    for (auto& s : spots) {
        v.turn(s.page); v.act(Act::Home);
        for (size_t k = 0; k < v.rows().size() && !v.focus().zone(s.zone).count; ++k) v.act(Act::Down);       // un procédé déjà connu n'a plus rien à choisir
        const Workbench::Row row = v.chosen();
        const int count = v.focus().zone(s.zone).count;
        check(count > 0, std::string("un groupe à rejoindre : ") + s.zone + ", depuis " + v.chosen().id + ", couture " + std::to_string(v.step()));
        for (int i = 0; i < count; ++i) check(t.reach(s.zone, i) && (!s.keeps || v.chosen() == row), std::string("rejoindre ") + s.zone + " " + std::to_string(i));
        for (int k = 0; k < 9 && !v.focus().on("Ligne"); ++k) v.act(s.keeps ? Act::Left : Act::Down);
        check(v.focus().on("Ligne") && (!s.keeps || v.chosen() == row), std::string("revenir à la liste depuis ") + s.zone);
    }
    // Entrée ouvre la page, Page bas passe à la recette voisine sans quitter le bouton.
    v.turn(0); v.act(Act::Home); v.act(Act::Accept);
    check(v.focus().on("Faire"), "Entrée mène à la page");
    const auto rows = v.rows();
    v.act(Act::PageDown); check(v.chosen() == rows[1] && v.focus().on("Faire"), "Page bas : recette suivante, même bouton");
    v.act(Act::PageUp); check(v.chosen() == rows[0], "Page haut : recette précédente");
    v.act(Act::PageUp); check(v.chosen() == rows[0], "avant la première, rien");
    // Les onglets tournent, dans les deux sens, sans jamais laisser le choix sur un groupe vide.
    for (Act turn : {Act::NextTab, Act::PrevTab}) for (int k = 0; k < 2 * Workbench::kTabs; ++k) {
        const int was = v.page();
        v.act(turn);
        check(v.page() == (was + (turn == Act::NextTab ? 1 : Workbench::kTabs - 1)) % Workbench::kTabs && v.focus().zone(v.focus().current()).count > 0, "onglet voisin");
        t.look("onglets");
    }
    t.enter(t.world("un ouvrage sur l'établi"));
    v.turn(Workbench::kWork);
    check(v.focus().on("Geste", 0), "l'ouvrage s'ouvre sur son premier geste");
    for (int i = 0; i < Workbench::kActs; ++i) check(t.reach("Geste", i), "rejoindre Geste " + std::to_string(i));
    check(t.reach("Finir", 0), "rejoindre Finir");
}

// ---------------------------------------------------------------- Fabriquer

void making(Table& t) {
    Workbench& v = t.v;
    const CraftDesk& d = t.desk();
    int sent = 0, blocked = 0, several = 0;
    for (const char* name : {"la partie commune", "à Oréa", "les mains fatiguées", "trois pièces en poche", "au niveau 4"}) {
        t.enter(t.world(name));
        for (auto& [id, r] : d.book().recipes()) for (int slow : {0, 1}) {
            const std::string verb = slow ? "work.start" : "craft.make", why = d.why(verb, {id, "1"}), item = t.c.catalog.item(r.item).name;
            check(v.show_recipe(id) && v.page() == Workbench::kMake && v.chosen().id == id, "montrer " + id);
            const long long most = !slow ? d.times(r, 50) : t.c.catalog.item(r.item).stack > 1 ? d.times(r, d.book().batches()) : 1;
            auto asked = t.click("Faire", slow);
            if (!why.empty()) { ++blocked; check(asked.empty() && !v.dialog().open && t.told(why), name + (", " + id) + " : " + why); continue; }
            ++sent;
            long long count = 1;
            if (slow || most > 1) {
                check(asked.empty() && v.dialog().open && !v.dialog().danger && v.dialog().counts() == (most > 1) && (most < 2 || v.dialog().high == most), id + " : la question, et jusqu'à combien");
                if (most > 1) { v.act(Act::Right); count = 2; ++several; }
                check(text(v, "Dialogue_Note").find(r.fee ? spaced("Prix : " + number(r.fee * count) + "\u00A0or") : "Sans frais") != std::string::npos, id + " : le prix est dit avant");
                if (!slow) check(text(v, "Dialogue_Note").find(spaced(number(d.yields(r) * count))) != std::string::npos || d.yields(r) * count == 1, id + " : et ce que l'on aura");
                v.act(Act::Accept);
                asked = v.requests();
            }
            check(is(asked, verb, {id, std::to_string(count)}), name + (", demander " + id));
            t.click("Faire", slow);
            if (v.dialog().open) { if (count == 2) v.act(Act::Right); v.act(Act::Accept); }
            check(v.requests().empty() && t.told(kWait), id + " : un second appui attend la réponse");
            v.answer(verb, !slow, slow ? "Il te faut un établi" : "");
            check(slow ? t.told("Il te faut un établi") : starts(text(v, "Avis"), spaced(item)), id + " : la réponse se lit");
        }
        t.look(name);
    }
    check(sent > 150 && blocked > 200 && several > 20, "des fabrications permises et refusées : " + std::to_string(sent) + ", " + std::to_string(blocked) + ", " + std::to_string(several));
}

// Une matière qui ne se fabrique pas s'achète au marché ; la seule qui ne se vend pas renvoie à sa fiche.
bool bought(Table& t, const std::vector<Request>& sent, const std::string& item) {
    const ItemInfo& raw = t.c.catalog.item(item);
    if (!raw.tradable) return sent.empty() && t.told(raw.name + " ne s’achète pas : sa fiche dit où en trouver");
    const bool good = is(sent, "ouvrir_ecran", {"Marche", "acheter", item});
    t.v.answer("ouvrir_ecran", true, "");
    return good;
}

// D'une matière à sa recette, aussi loin qu'il le faut, et retour.
void visits(Table& t) {
    Workbench& v = t.v;
    const CraftDesk& d = t.desk();
    t.enter(t.c.data["etat"]);
    size_t deepest = 0;
    int raw = 0, kept = 0;
    for (auto& [id, r] : d.book().recipes()) {
        v.show_recipe(id);
        check(!on(v, "Retour_00"), "une recette montrée par ailleurs n'a pas de retour");
        Args path = {id};
        for (bool going = true; going;) {
            going = false;
            const Recipe& now = *d.book().recipe(path.back());
            for (size_t i = 0; i < now.inputs.size() && !going; ++i) {
                const std::string& item = now.inputs[i].first;
                const Recipe* next = d.maker(item);
                if (!next) {
                    const bool sold = t.c.catalog.item(item).tradable;
                    ++raw; kept += !sold;
                    check((text(v, Focus::name("Matiere", int(i)) + "_Etat") == "Au marché") == sold, "une matière brute dit où elle se trouve : " + item);
                    check(bought(t, t.click("Matiere", int(i)), item) && v.focus().on("Matiere", int(i)) && v.chosen().id == now.id, "une matière brute mène au marché : " + item);
                    continue;
                }
                check(t.click("Matiere", int(i)).empty(), "regarder une matière ne demande rien");
                check(v.chosen().id == next->id && on(v, "Retour_00") && text(v, "Besoin_Sous").find(spaced(t.c.catalog.item(now.item).name)) != std::string::npos, "la recette de " + now.inputs[i].first);
                path.push_back(next->id);
                going = true;
            }
        }
        t.look("recette d'une matière");
        deepest = std::max(deepest, path.size());
        while (path.size() > 1) {
            path.pop_back();
            path.size() % 2 ? void(v.act(Act::Back)) : void(t.click("Retour", 0));
            check(v.chosen().id == path.back() && v.focus().on("Matiere") && !v.closing(), "revenir à " + path.back());
        }
        check(!on(v, "Retour_00"), "revenu au départ");
    }
    check(deepest > 1 && raw > 100 && kept > 0, "des recettes faites d'autres recettes : " + std::to_string(deepest));
    // Un composant de trempe se fabrique aussi : de la pièce à la recette, puis retour à la même couture.
    t.enter(t.rich(t.world("à Oréa")));
    v.turn(Workbench::kTemper);
    const Workbench::Row piece = v.chosen();
    const int step = v.step();
    Tempering next;
    check(d.stage(piece.id, step + 1, next), "la couture regardée a ses composants");
    for (int i = 0; i < v.focus().zone("Demande").count; ++i) {
        const auto sent = t.click("Demande", i);
        const std::string& item = next.asks[size_t(i)].first;
        if (!d.maker(item)) { check(bought(t, sent, item) && v.page() == Workbench::kTemper && text(v, "Etape_Texte").size() > 40, "un composant qui ne se fabrique pas s'achète, et dit d'où il vient : " + text(v, "Etape_Texte")); continue; }
        check(sent.empty(), "regarder une recette ne demande rien");
        check(v.page() == Workbench::kMake && on(v, "Retour_00"), "la recette du composant");
        v.act(Act::Back);
        check(v.page() == Workbench::kTemper && v.chosen() == piece && v.step() == step && v.focus().on("Demande"), "et retour à la trempe");
    }
}

// À la trempe, le récit de la ville laisse la place à la matière que l'on regarde, puis reprend.
void asked_sheets(Table& t) {
    Workbench& v = t.v;
    const CraftDesk& d = t.desk();
    t.enter(t.rich(t.world("à Oréa")));
    v.turn(Workbench::kTemper);
    int seen = 0;
    for (int s = 0; s < Workbench::kSteps; ++s) {
        v.mouse(Mouse::Click, Focus::name("Etape", s));
        const std::string tale = text(v, "Etape_Texte"), title = text(v, "Etape_Titre");
        Tempering next;
        if (!d.stage(v.chosen().id, s + 1, next)) continue;
        for (int i = 0; i < v.focus().zone("Demande").count; ++i) {
            const auto shown = [&] {                              // au clavier, le chemin passe par d'autres villes : c'est la matière de celle où l'on arrive
                Tempering here;
                if (!d.stage(v.chosen().id, v.step() + 1, here) || i >= int(here.asks.size())) return false;
                const ItemInfo& raw = t.c.catalog.item(here.asks[size_t(i)].first);
                return text(v, "Etape_Titre") == spaced(raw.name) && text(v, "Etape_Texte") == spaced(told(raw));
            };
            v.mouse(Mouse::Enter, Focus::name("Demande", i));
            check(shown() && !text(v, "Etape_Texte").empty(), "la matière demandée se présente : " + text(v, "Etape_Titre"));
            v.mouse(Mouse::Leave, Focus::name("Demande", i));
            check(text(v, "Etape_Titre") == title && text(v, "Etape_Texte") == tale, "puis la ville reprend la parole");
            check(t.reach("Demande", i) && shown(), "au clavier aussi");
            check(t.reach("Etape", s) && text(v, "Etape_Texte") == tale, "et retour à la ville");
            ++seen;
        }
    }
    check(seen > 10, "des matières regardées à la trempe : " + std::to_string(seen));
}

// La fiche raconte l'objet de la recette, ou la matière que l'on regarde : à la souris, au clavier et au doigt.
void sheets(Table& t) {
    Workbench& v = t.v;
    const CraftDesk& d = t.desk();
    const Catalog& book = t.c.catalog;
    t.enter(t.world("à Oréa"));
    const auto fact = [&](const std::string& label) { for (int i = 0; i < kFacts; ++i) { const std::string w = Focus::name("FicheLigne", i); if (on(v, w) && text(v, w + "_Nom") == label) return text(v, w + "_Valeur"); } return std::string(); };
    const auto shows = [&](const std::string& item, const std::string& how) {
        const ItemInfo& i = book.item(item);
        const std::string body = on(v, "Fiche_Texte") ? text(v, "Fiche_Texte") : "", at = v.chosen().id + ", " + how + ", " + item;
        check(starts(text(v, "Fiche_Nom"), spaced(i.name)), at + " : la fiche est la sienne, « " + text(v, "Fiche_Nom") + " »");
        check(body.find(spaced(i.text)) != std::string::npos, at + " : ce qu'il fait");
        check(fact("Dans ton sac") == number(d.held(item)), at + " : combien j'en ai");
        int lines = 0;
        for (int k = 0; k < kFacts; ++k) lines += on(v, Focus::name("FicheLigne", k));
        for (auto& f : i.facts) check(!fact(spaced(f.first)).empty(), at + " : la ligne « " + f.first + " » tient parmi les autres, " + number(lines));
        return body;
    };
    int explained = 0, found = 0;
    for (auto& [id, r] : d.book().recipes()) {
        v.show_recipe(id);
        const std::string product = shows(r.item, "ouverte");
        explained += !product.empty() || !book.item(r.item).facts.empty();
        check(fact("Il en faut").empty(), id + " : l'objet que l'on fait ne se demande pas");
        for (size_t i = 0; i < r.inputs.size(); ++i) {
            const auto& [item, qty] = r.inputs[i];
            const std::string w = Focus::name("Matiere", int(i));
            v.mouse(Mouse::Enter, w);
            const std::string body = shows(item, "survolée");
            check(fact("Il en faut") == number(qty) && !on(v, "Premier") && !on(v, "Inedite"), id + " : combien il en faut, et rien de la recette sous la fiche de " + item);
            check(!book.item(item).origin.empty() && body.find(spaced(book.item(item).origin)) != std::string::npos, id + " : d'où vient " + item);
            check(body.find(spaced("Sert aussi à fabriquer : " + book.item(r.item).name)) == std::string::npos, id + " : ne se cite pas elle-même");
            ++found;
            if (i == 0) t.look("fiche d'une matière");
            v.mouse(Mouse::Leave, w);
            shows(r.item, "quittée des yeux");
            check(on(v, "Premier"), id + " : le premier chef-d'œuvre, sous la fiche de l'objet");
        }
        v.act(Act::Right); v.act(Act::Up);                       // de la liste aux boutons, puis à la dernière matière
        check(v.focus().on("Matiere"), id + " : les flèches mènent aux matières");
        shows(r.inputs[size_t(v.focus().zone("Matiere").at)].first, "choisie au clavier");
        v.act(Act::Left);
        shows(r.item, "revenue à la liste");
    }
    check(explained > 100 && found > 250, "des fiches qui disent quelque chose : " + std::to_string(explained) + ", " + std::to_string(found));
    // Au doigt, rien ne survole : toucher une matière ouvre sa fiche et la marque, la toucher encore mène au marché.
    v.device(Device::Touch);
    int touched = 0;
    for (auto& [id, r] : d.book().recipes()) {
        v.show_recipe(id);
        const size_t last = r.inputs.size() - 1;                  // la dernière d'abord : la première pourrait être déjà choisie
        for (size_t k = 0; k <= last; ++k) if (const size_t i = last - k; !d.maker(r.inputs[i].first)) {
            check(t.click("Matiere", int(i)).empty() && !on(v, "Avis"), id + " : au doigt, toucher une matière ne demande rien");
            shows(r.inputs[i].first, "touchée");
            check(style(v, Focus::name("Matiere", int(i)) + "_Fond") == "Choisi", "la matière touchée reste marquée");
            if (!touched++) t.look("matière touchée");
            check(bought(t, t.click("Matiere", int(i)), r.inputs[i].first), id + " : la toucher encore mène au marché, " + r.inputs[i].first);
        }
    }
    check(touched > 100, "des matières touchées : " + std::to_string(touched));
    v.device(Device::Keyboard);
}

// « Le suivant dans 4 recettes » : une de moins ne suffit pas, le compte y est à la dernière.
void skills(Table& t) {
    Workbench& v = t.v;
    const auto hands = [&](long long done) { Json s = t.world("à Oréa"); for (auto& f : s.find("metiers")->fields) f.second.set("faites", amount(double(done))); return s; };
    t.enter(hands(0));
    v.turn(Workbench::kMake);
    for (int i = 1; i < Workbench::kTrades; ++i) {
        t.click("Metier", i);
        const std::string trade = t.desk().book().recipe(v.rows()[0].id)->trade;
        for (const long long done : {0LL, 4LL, 5LL, 19LL, 20LL, 44LL, 45LL, 80LL, 333LL}) {
            t.enter(hands(done));
            const std::string said = text(v, "Metier_Texte");
            const size_t at = said.find("Le suivant dans ");
            const int level = t.desk().skill(trade);
            check(at != std::string::npos && said.find("niveau\u00A0" + number(level) + ".") != std::string::npos, "le métier dit son niveau : " + said);
            if (at == std::string::npos) continue;
            const long long left = std::atoll(said.c_str() + at + 16);
            t.enter(hands(done + left - 1)); check(left > 0 && t.desk().skill(trade) == level, trade + " : une recette de moins ne suffit pas, " + said);
            t.enter(hands(done + left)); check(t.desk().skill(trade) == level + 1, trade + " : le niveau suivant s'ouvre à la dernière, " + said);
        }
    }
    t.click("Metier", 0);
}

// Depuis le sac ou le marché : tout ce que l'on fait d'une matière, et rien qui cache une recette.
void materials(Table& t) {
    Workbench& v = t.v;
    const CraftDesk& d = t.desk();
    t.enter(t.world("à Oréa"));
    const size_t all = d.book().recipes().size();
    int told = 0;
    for (auto& [id, item] : t.c.catalog.items) {
        std::set<std::string> wanted;                             // relu dans le livre des recettes, pas dans le catalogue
        for (auto& [key, r] : d.book().recipes()) for (auto& p : r.inputs) if (p.first == id) wanted.insert(key);
        check(wanted.size() == item.serves.size(), id + " : le catalogue compte les mêmes recettes que l'atelier, " + std::to_string(item.serves.size()));
        v.turn(told % 2 ? Workbench::kTemper : Workbench::kMake);
        if (v.page() == Workbench::kMake) { t.click("Metier", 1 + told % (Workbench::kTrades - 1)); t.click("Faisable", 0); }
        const auto before = v.rows();
        if (!v.show_uses(id)) { check(wanted.empty() && v.rows() == before, id + " : rien à montrer, rien ne bouge"); if (v.page() == Workbench::kMake) t.click("Faisable", 0); continue; }
        ++told;
        check(!wanted.empty() && v.page() == Workbench::kMake && v.focus().on("Ligne", 0) && text(v, "Recherche") == item.name, id + " : la recherche dit ce que l'on regarde");
        std::set<std::string> rows;
        for (auto& row : v.rows()) rows.insert(row.id);
        check(std::includes(rows.begin(), rows.end(), wanted.begin(), wanted.end()), id + " : toutes les recettes qui en demandent");
        for (auto& key : rows) if (!wanted.count(key)) {          // le reste porte ce nom : « Fragment de minerai » trouve aussi « Gros fragment de minerai »
            const Recipe& r = *d.book().recipe(key);
            bool named = contains(fold(t.c.catalog.item(r.item).name), fold(item.name));
            for (auto& p : r.inputs) named = named || contains(fold(t.c.catalog.item(p.first).name), fold(item.name));
            check(named, id + " : ce que la recherche ajoute porte son nom, " + key);
        }
        t.look("ce que l'on fait d'une matière");
        v.act(Act::Back);
        check(v.rows().size() == all && !v.closing(), id + " : Retour rend toutes les recettes");
    }
    check(told > 50, "des matières qui servent : " + std::to_string(told));
}

void filters(Table& t) {
    Workbench& v = t.v;
    const CraftDesk& d = t.desk();
    t.enter(t.world("à Oréa"));
    v.turn(Workbench::kMake);
    const size_t all = d.book().recipes().size();
    check(v.rows().size() == all, "toutes les recettes");
    size_t sum = 0;
    for (int i = 1; i < Workbench::kTrades; ++i) {
        t.click("Metier", i); t.look("métier");
        std::set<std::string> trades;
        for (auto& row : v.rows()) trades.insert(d.book().recipe(row.id)->trade);
        check(trades.size() == 1, "un seul métier à la fois");
        sum += v.rows().size();
    }
    check(sum == all, "chaque recette a son métier");
    // « Faisables » : rien que l'on ne puisse faire tout de suite, et les deux filtres se croisent.
    t.click("Faisable", 0); t.look("faisables");
    for (auto& row : v.rows()) check(d.why("craft.make", {row.id, "1"}).empty(), "faisable : " + row.id);
    t.click("Metier", 0);
    size_t able = 0;
    for (auto& [id, r] : d.book().recipes()) able += d.why("craft.make", {id, "1"}).empty();
    check(able > 0 && v.rows().size() == able, "toutes les faisables");
    // Ce que l'on peut faire passe d'abord ; l'ordre ne bouge pas quand le sac change, sauf si l'on retouche au tri.
    t.click("Faisable", 0);
    for (size_t i = 0; i < all; ++i) check(d.why("craft.make", {v.rows()[i].id, "1"}).empty() == (i < able), "les recettes à portée en tête");
    const auto before = v.rows();
    Json poor = t.world("à Oréa");
    poor.set("sac", thing());
    t.enter(poor); t.look("sac vidé");
    check(v.rows() == before, "la liste ne bouge pas sous la main");
    t.click("Faisable", 0);
    check(v.rows().empty() && on(v, "Liste_Vide") && on(v, "Page_Vide"), "sans rien à portée, l'écran le dit"); t.look("rien de faisable");
    t.click("Faisable", 0);
    // Chercher par le nom de l'objet ou par celui d'une matière, sans accents ; Retour efface d'abord, ferme ensuite.
    const Recipe& some = *d.book().recipe("r_tide_bath");
    v.type("Recherche", fold(t.c.catalog.item(some.item).name));
    check(!v.rows().empty() && std::any_of(v.rows().begin(), v.rows().end(), [&](auto& r) { return r.id == some.id; }) && v.focus().on("Ligne"), "chercher un objet");
    v.type("Recherche", t.c.catalog.item(some.inputs[0].first).name); t.look("recherche");
    for (auto& row : v.rows()) {
        const Recipe& r = *d.book().recipe(row.id);
        bool uses = contains(fold(t.c.catalog.item(r.item).name), fold(t.c.catalog.item(some.inputs[0].first).name));
        for (auto& p : r.inputs) uses = uses || contains(fold(t.c.catalog.item(p.first).name), fold(t.c.catalog.item(some.inputs[0].first).name));
        check(uses, "chercher une matière montre ce qui l'emploie : " + row.id);
    }
    v.type("Recherche", "zzzz"); t.look("recherche vaine");
    check(v.rows().empty() && on(v, "Liste_Vide"), "une recherche vaine le dit");
    check(v.show_recipe(some.id) && v.rows().size() == all && v.chosen().id == some.id, "une recette demandée lève les filtres qui la cachent");
    v.type("Recherche", "zzzz");
    v.act(Act::Back); check(v.rows().size() == all && !v.closing(), "Retour efface la recherche");
    v.act(Act::Back); check(v.closing(), "puis ferme");
    v.opened();
    // La même chose par les touches.
    v.turn(0); v.act(Act::Alt3); check(v.rows().size() < all, "une touche passe au métier suivant");
    for (int i = 1; i < Workbench::kTrades; ++i) v.act(Act::Alt3);
    check(v.rows().size() == all, "et revient à tous");
    v.act(Act::Alt2); check(v.editing() == "Recherche", "une touche ouvre la recherche");
}

// ---------------------------------------------------------------- L'ouvrage soigné

std::string up(std::string s) { if (!s.empty() && s[0] >= 'a' && s[0] <= 'z') s[0] = char(s[0] - 32); return s; }

// Le serveur joue le geste et tire la prochaine humeur.
Work served(const CraftBook& book, const Work& w, const std::string& act, std::mt19937& dice) {
    CraftBook::Turn turn;
    std::string error;
    check(book.gesture(w, act, turn, error), "geste permis : " + act);
    Work next = turn.work;
    const auto& moods = book.moods();
    next.mood = turn.fresh ? moods[0].id : w.next;
    next.next = turn.good ? moods[0].id : moods[dice() % moods.size()].id;
    return next;
}

void working(Table& t) {
    Workbench& v = t.v;
    const CraftDesk& d = t.desk();
    std::mt19937 dice(t.c.seed);
    const Json idle = t.able(t.world("à deux devant le dernier maître"));
    t.enter(idle);
    check(!d.work() && d.why("work.start", {"r_tide_bath", "1"}).empty(), "de quoi commencer un ouvrage : " + d.why("work.start", {"r_tide_bath", "1"}) + (d.work() ? " (ouvrage ouvert)" : ""));

    // Commencer : l'état qui arrive ouvre la page de l'ouvrage, que la réponse vienne avant ou après lui.
    Work w;
    w.recipe = "r_tide_bath"; w.count = 1; w.need = 9; w.hold = 9; w.mood = "calm"; w.next = "bright";
    for (bool first : {true, false}) {
        t.enter(idle);
        v.show_recipe(w.recipe);
        t.click("Faire", 1);
        check(is(t.yes_to(), "work.start", {w.recipe, "1"}), "commencer");
        if (first) v.answer("work.start", true, "");
        check(v.page() == Workbench::kMake, "sans ouvrage, on reste sur la recette");
        t.enter(with(idle, &w));
        if (!first) v.answer("work.start", true, "");
        check(v.page() == Workbench::kWork && v.focus().on("Geste", 0) && on(v, "Ouvrage"), "l'ouvrage commencé s'ouvre");
        t.look("ouvrage commencé");
    }
    v.show_recipe(w.recipe);
    check(t.click("Faire", 1).empty() && v.page() == Workbench::kWork, "« Voir l'ouvrage » y revient sans rien demander");

    // Un geste à la fois : ce que l'on vise se voit avant, et rien ne part deux fois.
    int moves = 0, short_form = 0, short_care = 0, tops = 0;
    for (int round = 0; round < 12; ++round) {
        Work now = w;
        now.recipe = round % 3 ? w.recipe : "r_quay_stew";
        now.count = round % 3 ? 1 : 2;
        now.hold = 8 + round % 5;
        now.mood = d.book().moods()[size_t(round) % 4].id;
        t.enter(with(idle, &now));
        v.turn(Workbench::kWork);
        while (d.work()) {
            const std::string acts[] = {"shape", "polish", "rest", "sign"};
            for (int i = 0; i < Workbench::kActs; ++i) {
                CraftBook::Turn turn;
                std::string error;
                const bool may = d.book().gesture(now, acts[i], turn, error);
                v.mouse(Mouse::Enter, Focus::name("Geste", i));
                check(text(v, "Forme_Valeur") == number(now.form) + (may && turn.work.form != now.form ? " → " + number(turn.work.form) : "") + " sur " + number(now.need), "la forme visée se voit avant le geste : " + text(v, "Forme_Valeur"));
                check(text(v, "Soin_Valeur") == number(now.care) + (may && turn.work.care != now.care ? " → " + number(turn.work.care) : ""), "et le soin visé : " + text(v, "Soin_Valeur"));
                int dim = 0;
                for (int k = 0; k < now.hold; ++k) dim += style(v, Focus::name("Reste", k)) == "Vise";
                check(dim == (may ? now.hold - std::max(0, turn.work.hold) : 0), "et les gestes qu'il coûte");
                check((style(v, Focus::name("Geste", i) + "_Nom") == "Eteint") == !may, "un geste déjà pris est éteint");
                v.mouse(Mouse::Leave, Focus::name("Geste", i));
            }
            t.look("ouvrage");
            const int best = d.hope(now), rank = d.rank(now);
            check(text(v, "Espoir_Texte").find(best > rank ? spaced(d.grade(d.book().grades()[size_t(best)].id).name) : "plus") != std::string::npos || best == int(d.book().grades().size()) - 1, "l'espoir est écrit : " + text(v, "Espoir_Texte"));
            int pick = int(dice() % 4);
            if (now.sign && pick == 3) { check(t.click("Geste", 3).empty() && t.told(d.why("work.play", {"sign"})), "le geste du métier ne se fait qu'une fois"); pick = int(dice() % 2); }
            check(is(t.click("Geste", pick), "work.play", {acts[pick]}), "jouer " + acts[pick]);
            check(t.click("Geste", 1).empty() && t.told(kWait), "le geste suivant attend la réponse");
            const bool early = dice() % 2;
            if (early) v.answer("work.play", true, "");
            check(t.click("Geste", 0).empty() && t.told(kWait), "puis l'ouvrage que le serveur renvoie");
            CraftBook::Turn turn;
            std::string error;
            d.book().gesture(now, acts[pick], turn, error);
            const Outcome o = d.outcome(turn.work);
            now = served(d.book(), now, acts[pick], dice);
            t.enter(with(idle, now.hold > 0 ? &now : nullptr));
            if (!early) v.answer("work.play", true, "");
            ++moves;
            if (now.hold > 0) { check(!v.finished() && v.focus().on("Geste", 0) == (v.focus().zone("Geste").at == 0), "l'ouvrage continue"); continue; }
            check(v.finished() && on(v, "Fini") && v.focus().on("Suite", 0), "le dernier geste montre le résultat");
            check(text(v, "Fini_Rang") == spaced(up(d.grade(o.grade).name)) && starts(text(v, "Fini_Nom"), spaced(t.c.catalog.item(o.item).name)), "le rang et l'objet annoncés : " + text(v, "Fini_Rang"));
            const auto& ranks = d.book().grades();
            const int lacks = turn.work.need - turn.work.form;
            const size_t above = size_t(d.rank(turn.work)) + 1;
            const std::string said = lacks > 0 ? "Il manquait " + number(lacks) + " de forme : sans elle, le soin ne compte pas." : above == ranks.size() ? "" : "Encore " + number(ranks[above].care - turn.work.care) + " de soin, et il passait « " + d.grade(ranks[above].id).name + " ».";
            check(on(v, "Fini_Mot") == !said.empty() && (said.empty() || text(v, "Fini_Mot") == spaced(said)), "ce qui a manqué pour le rang d'après : " + text(v, "Fini_Mot"));
            check(!on(v, "Etabli") && !on(v, "Ouvrage"), "et rien derrière la carte");
            short_form += lacks > 0; short_care += lacks <= 0 && above < ranks.size(); tops += above == ranks.size();
            t.look("ouvrage posé");
        }
        // Le résultat se referme par Entrée, par Échap, par un clic à côté, ou en partant ailleurs.
        switch (round % 5) {
            case 0: v.act(Act::Accept); break;
            case 1: v.act(Act::Back); break;
            case 2: v.mouse(Mouse::Click, "Fini_Voile"); break;
            case 3: v.act(Act::NextTab); break;
            default: v.mouse(Mouse::Click, "Onglet_00"); break;
        }
        check(!v.finished() && !on(v, "Fini") && !v.closing() && v.focus().zone(v.focus().current()).count > 0, "le résultat se referme");
        t.look("après l'ouvrage");
    }
    check(moves > 60 && short_form && short_care, "des ouvrages menés au bout : " + std::to_string(moves) + " gestes, " + std::to_string(short_form) + " sans la forme, " + std::to_string(short_care) + " à court de soin, " + std::to_string(tops) + " chefs-d'œuvre");

    // Poser trop tôt se confirme, et « Continuer » est le choix de départ.
    t.enter(with(idle, &w));
    v.turn(Workbench::kWork);
    check(d.hope(w) > d.rank(w) && t.click("Finir", 0).empty() && v.dialog().open && v.dialog().danger && v.dialog().at == 1, "poser trop tôt pose la question"); t.look("poser trop tôt");
    v.act(Act::Accept); check(v.requests().empty(), "Entrée continue l'ouvrage");
    t.click("Finir", 0); v.act(Act::Right); v.act(Act::Accept);
    check(is(v.requests(), "work.finish", {}), "poser quand même");
    v.answer("work.finish", false, "Il te faut un établi");
    check(t.told("Il te faut un établi") && !v.finished(), "un refus laisse l'ouvrage");
    // Sans plus rien à gagner, il se pose d'un geste. Parti voir ailleurs, on l'apprend par un avis.
    Work full = w;
    full.form = 99; full.care = 99;
    for (bool stay : {true, false}) {
        t.enter(with(idle, &full));
        v.turn(Workbench::kWork);
        check(is(t.click("Finir", 0), "work.finish", {}), "poser sans question");
        if (!stay) v.turn(Workbench::kTemper);
        v.answer("work.finish", true, "");
        Json after = with(idle, nullptr), name = thing();
        name.set("nom", word("Nérissane")); name.set("moi", yes()); name.set("le", amount(t.c.data["heure"].num()));
        after.find("premieres")->set("master:" + full.recipe, name);
        t.enter(after);
        check(v.finished() == stay && (stay ? text(v, "Fini_Mot").find("Premier chef-d’œuvre") == 0 : text(v, "Avis").find("posé") != std::string::npos && v.page() == Workbench::kTemper), "le premier chef-d'œuvre du monde"); t.look("chef-d'œuvre");
        if (!stay) continue;
        v.act(Act::Right); v.act(Act::Accept);
        check(!v.finished() && v.dialog().open && is(t.yes_to(), "work.start", {full.recipe, "1"}), "recommencer le même");
        v.answer("work.start", false, "Or insuffisant");
    }
    // Un serveur muet ne bloque pas l'établi pour toujours.
    t.enter(with(idle, &w));
    v.turn(Workbench::kWork);
    t.click("Geste", 0);
    v.clock(static_cast<long long>(t.c.data["heure"].num()) + 20);
    check(t.click("Geste", 1).size() == 1, "après un long silence, on peut rejouer");
    v.clock(static_cast<long long>(t.c.data["heure"].num()));
    v.answer("work.play", false, "");

    // Un ouvrage qui attend depuis la veille passe devant tout le reste, la première fois seulement.
    Workbench fresh(t.c.catalog);
    check(fresh.feed("regles", t.c.data["regles"]) && fresh.feed("etat", with(idle, &w)) && fresh.page() == Workbench::kWork, "l'ouvrage laissé là accueille son artisan");
    fresh.turn(0); fresh.feed("etat", with(idle, &w));
    check(fresh.page() == 0, "sans ramener de force qui regarde ailleurs");
}

// ---------------------------------------------------------------- Tremper et défaire

void tempering(Table& t) {
    Workbench& v = t.v;
    const CraftDesk& d = t.desk();
    int sent = 0, blocked = 0, undone = 0, kept = 0;
    for (const char* name : {"la partie commune", "à Oréa", "à Ostrelle", "à Vesperine", "à Cindre", "à Aumelin", "à deux devant le dernier maître"}) for (bool wealthy : {false, true}) {
        const Json state = wealthy ? t.rich(t.world(name)) : t.world(name);
        t.enter(state);
        v.turn(Workbench::kTemper);
        const auto rows = v.rows();
        for (size_t i = 0; i < rows.size(); ++i) {
            const std::string id = rows[i].id;
            check(v.show_piece(id) && v.chosen() == rows[i], "montrer " + id);
            Tempering s;
            std::string error;
            const Args args = {id, d.step(id, s, error) ? std::to_string(s.fee) : "0"};
            const std::string why = d.why("forge.temper", args), off_ = d.why("forge.undo", {id, "1"});
            auto asked = t.click("Forger", 1);
            check(asked.empty(), "une trempe se confirme");
            if (!why.empty()) { ++blocked; check(!v.dialog().open && t.told(why), name + (", tremper " + id) + " : " + why); }
            else {
                check(v.dialog().open && !v.dialog().danger && text(v, "Dialogue_Note").find(spaced(number(s.fee) + "\u00A0or")) != std::string::npos && text(v, "Dialogue_Note").find(spaced(t.c.catalog.item(s.asks[0].first).name)) != std::string::npos, id + " : le prix et les matières, avant");
                asked = t.yes_to();
                check(is(asked, "forge.temper", args), "tremper " + id);
                // L'œil suit la pièce sous son nouveau nom.
                Json after = state;
                Json* bag = after.find("sac");
                bag->set(id, amount(double(d.held(id) - 1))); bag->set(s.item, amount(double(d.held(s.item) + 1)));
                v.answer("forge.temper", true, "");
                t.enter(after);
                check(v.chosen().id == s.item && v.step() == std::min(s.tier, d.most(id) - 1), "la pièce trempée reste sous les yeux : " + v.chosen().id);
                t.enter(state);
                ++sent;
            }
            v.show_piece(id);
            asked = t.click("Forger", 0);
            check(asked.empty(), "défaire se confirme");
            if (!off_.empty()) { ++kept; check(!v.dialog().open && t.told(off_), "défaire " + id + " : " + off_); continue; }
            const long long held = d.held(id);
            check(v.dialog().open && v.dialog().danger && (held > 1 ? v.dialog().counts() && v.dialog().high == std::min(50LL, held) : v.dialog().at == 1), id + " : défaire prévient");
            v.act(Act::Accept);                                    // ni Entrée sur la quantité, ni Entrée sur « Garder » ne défont
            check(v.requests().empty(), id + " : Entrée garde la pièce");
            if (!v.dialog().open) t.click("Forger", 0);
            check(is(t.yes_to(), "forge.undo", {id, "1"}), "défaire " + id);
            v.answer("forge.undo", true, "");
            check(text(v, "Avis").find(spaced(t.c.catalog.item(CraftBook::kThread).name)) == 0, "les fils rendus se lisent");
            ++undone;
        }
        t.look(name);
    }
    check(sent > 10 && blocked > 30 && undone > 20 && kept > 5, "des trempes et des pièces défaites : " + std::to_string(sent) + ", " + std::to_string(blocked) + ", " + std::to_string(undone) + ", " + std::to_string(kept));

    // Une pièce portée se trempe sans l'enlever, et ne se défait pas.
    Json worn = t.rich(t.world("à Oréa"));
    worn.set("tenue", list({"tide_axe"}));
    t.enter(worn);
    v.turn(Workbench::kTemper);
    check(v.rows()[0] == Workbench::Row{"tide_axe", true}, "ce que l'on porte vient en tête");
    v.act(Act::Home); agrees(t, "pièce portée"); t.look("pièce portée");
    Tempering s;
    std::string error;
    check(d.step("tide_axe", s, error), "la hache se trempe");
    t.click("Forger", 1);
    check(is(t.yes_to(), "forge.temper", {"tide_axe", std::to_string(s.fee), "worn"}), "tremper ce que l'on porte : " + text(v, "Avis"));
    v.answer("forge.temper", true, "");
    worn.set("tenue", list({s.item}));
    t.enter(worn);
    check(v.chosen() == Workbench::Row{s.item, true}, "et l'œil la suit");
    check(t.click("Forger", 0).empty() && t.told("Tu la portes : retire-la d’abord"), "une pièce portée ne se défait pas");
    // Regarder plus loin, puis revenir à la prochaine couture avant de payer.
    t.click("Etape", 4); t.look("couture lointaine");
    check(v.step() == 4, "regarder la dernière couture");
    if (d.most(v.chosen().id) > 1) { check(t.click("Forger", 1).empty() && !v.dialog().open && v.step() == untemper(v.chosen().id).second, "le bouton ramène à la prochaine"); }
}

// ---------------------------------------------------------------- Les procédés perdus

void seeking(const Case& c) {
    int sent = 0, blocked = 0, taught = 0, known = 0;
    for (const char* name : {"la partie commune", "à Oréa", "à Ostrelle", "à Vesperine", "à Cindre", "à Aumelin", "les mains fatiguées"}) for (bool wealthy : {false, true}) {
        Table t(c);                                               // ce que l'on pose reste posé : chaque monde a son établi
        Workbench& v = t.v;
        const CraftDesk& d = t.desk();
        t.enter(wealthy ? t.rich(t.world(name)) : t.world(name));
        v.turn(Workbench::kLost);
        for (size_t i = 0; i < v.rows().size(); ++i) {
            t.click("Ligne", int(i));
            const Process& p = *d.process(v.chosen().id);
            if (d.bench().quests.at(p.id).known) { ++known; check(v.focus().zone("Place").count == 0, "rien à chercher"); continue; }
            check(v.laid() == Args(4), p.id + " : quatre places libres");
            check(t.click("Chercher", 0).empty() && !text(v, "Avis").empty(), "un essai vide ne part pas");
            // Quatre matières viennent à la première place libre ; la cinquième attend.
            for (int k = 0; k < 4; ++k) { t.click("Parmi", k + 1); check(v.laid()[size_t(k)] == p.among[size_t(k + 1)], "à la première place libre"); }
            check(t.click("Parmi", 6).empty() && t.told("Toutes les places sont prises : libères-en une"), "la cinquième attend");
            t.click("Parmi", 2); check(v.laid()[1].empty() && style(v, "Parmi_02_Fond").find("Choisie") == std::string::npos, "un second appui la reprend");
            t.click("Place", 3); check(v.laid()[3].empty(), "un appui sur la place aussi");
            check(t.click("Place", 3).empty() && !text(v, "Avis").empty(), "une place libre explique quoi faire");
            // La même chose en glissant.
            check(v.grab("Parmi_07") == icon(p.among[7]) && v.drop("Parmi_07", "Place_03") && v.laid()[3] == p.among[7], "glisser sur une place");
            check(v.drop("Place_03", "Place_01") && v.laid()[1] == p.among[7] && v.laid()[3].empty() && v.grab("Place_03").empty(), "d'une place à l'autre");
            check(v.drop("Parmi_07", "Place_00") && v.laid()[0] == p.among[7] && v.laid()[1] == p.among[1], "déjà posée, elle change de place avec l'autre");
            check(v.drop("Place_00", "") && v.laid()[0].empty() && v.drop("Parmi_07", "Place_00"), "dehors, elle s'en va");
            check(!v.drop("Parmi_00", "Chercher_00") && !v.drop("Parmi_00", "Parmi_01") && !v.drop("Ligne_00", "Place_02") && !v.drop("Place_03", "Place_02"), "ailleurs, rien ne bouge");
            t.click("Parmi", 0);
            const Args now = v.laid();
            check(std::set<std::string>(now.begin(), now.end()).size() == 4, "quatre matières différentes");
            // Écartée par soi : une marque, sans rien empêcher.
            v.mouse(Mouse::Second, "Parmi_05"); check(on(v, "Parmi_05_Marque") && v.laid() == now, "écarter une matière");
            v.mouse(Mouse::Second, "Parmi_05"); check(!on(v, "Parmi_05_Marque"), "et la reprendre");
            t.look(name);
            const Args args = {p.id, one_argument(now)};
            const std::string why = d.why("lost.try", args), slow = d.why("lost.learn", {p.id, std::to_string(p.fee)});
            check(off(v, "Chercher_00") == !why.empty(), p.id + " : « Essayer » dit s'il est permis, " + why);
            const auto asked = t.click("Chercher", 0);
            if (why.empty()) { ++sent; check(is(asked, "lost.try", args), "essayer " + args[1]); v.answer("lost.try", true, ""); check(v.laid() == now, "l'essai reste posé pour le suivant"); }
            else { ++blocked; check(asked.empty() && t.told(why), std::string(name) + ", chercher " + p.id + " : " + why); }
            check(t.click("Chercher", 1).empty(), "une leçon se confirme");
            if (slow.empty()) { ++taught; check(v.dialog().open && is(t.yes_to(), "lost.learn", {p.id, std::to_string(p.fee)}), "apprendre " + p.id); v.answer("lost.learn", true, ""); check(text(v, "Avis").find(spaced(p.name)) == 0, "et on le sait"); }
            else check(!v.dialog().open && t.told(slow), std::string(name) + ", apprendre " + p.id + " : " + slow);
        }
    }
    check(sent > 0 && blocked > 10 && taught > 0 && known > 0, "des essais, des refus et des leçons : " + std::to_string(sent) + ", " + std::to_string(blocked) + ", " + std::to_string(taught) + ", " + std::to_string(known));

    // Le bon ordre : l'état revient avec le procédé connu, et l'écran le dit.
    for (const char* name : {"à Oréa", "à Ostrelle", "à Vesperine", "à Cindre", "à Aumelin"}) {
        Table t(c);
        Workbench& v = t.v;
        const CraftDesk& d = t.desk();
        Json state = t.rich(t.world(name));
        t.enter(state);
        v.turn(Workbench::kLost);
        for (size_t i = 0; i < v.rows().size(); ++i) {
            t.click("Ligne", int(i));
            const std::string id = v.chosen().id;
            if (v.focus().zone("Parmi").count == 0) continue;
            for (int k = 0; k < 4; ++k) t.click("Parmi", k);
            if (t.click("Chercher", 0).empty()) continue;
            v.answer("lost.try", true, "");
            state.find("procedes")->find(id)->set("connu", yes());
            t.enter(state);
            check(starts(text(v, "Avis"), spaced(d.process(id)->name)) && v.focus().zone("Parmi").count == 0 && v.focus().on("Ligne"), "retrouvé : " + text(v, "Avis")); t.look("procédé retrouvé");
            return;
        }
    }
    check(false, "un procédé à retrouver dans les mondes témoins");
}

// ---------------------------------------------------------------- Ce qui vient du serveur, même faux

void inputs(Table& t) {
    Workbench& v = t.v;
    const Json good = t.c.data["etat"];
    t.enter(good);
    v.turn(0);
    const auto before = v.rows();
    const long long gold = t.desk().bench().gold;
    const auto refuses = [&](const std::string& what, const std::function<void(Json&)>& spoil) {
        Json bad = good;
        spoil(bad);
        check(!v.feed("etat", bad) && t.desk().bench().gold == gold && v.rows() == before, "état refusé, sans rien changer : " + what);
    };
    refuses("or négatif", [](Json& s) { s.set("or", amount(-1)); });
    refuses("or à virgule", [](Json& s) { s.set("or", amount(1.5)); });
    refuses("sans niveau", [](Json& s) { s.set("niveau", word("dix")); });
    refuses("ouvrages négatifs", [](Json& s) { s.set("ouvrages", amount(-3)); });
    refuses("objet inconnu", [](Json& s) { s.find("sac")->set("rien_de_tel", amount(1)); });
    refuses("nombre d'objets démesuré", [](Json& s) { s.find("sac")->set("clean_water", amount(1e300)); });
    refuses("pièce portée inconnue", [](Json& s) { s.set("tenue", list({"rien_de_tel"})); });
    refuses("métier inconnu", [](Json& s) { s.find("metiers")->set("peche", thing()); });
    refuses("recette inconnue", [](Json& s) { s.set("faites", list({"r_rien"})); });
    refuses("trempe en moins", [](Json& s) { s.find("trempes")->items.pop_back(); });
    refuses("procédé inconnu", [](Json& s) { s.find("procedes")->set("lost_rien", thing()); });
    refuses("nom gravé vide", [](Json& s) { s.find("premieres")->fields[0].second.set("nom", word("")); });
    refuses("carnet incomplet", [](Json& s) { Json n; n.kind = Json::Array; n.items = {list({"clean_water"}), amount(1), amount(0)}; Json all; all.kind = Json::Array; all.items = {n}; s.find("procedes")->fields[0].second.set("notes", all); });
    Work w;
    w.recipe = "r_tide_bath"; w.count = 1; w.need = 9; w.hold = 9; w.mood = "calm"; w.next = "bright";
    const auto spoiled = [&](const std::string& what, const std::function<void(Work&)>& spoil) { refuses("ouvrage, " + what, [&](Json& s) { Work x = w; spoil(x); s.set("ouvrage", as_json(x)); }); };
    spoiled("recette", [](Work& x) { x.recipe = "r_rien"; });
    spoiled("humeur", [](Work& x) { x.mood = "gaie"; });
    spoiled("humeur suivante", [](Work& x) { x.next = ""; });
    spoiled("dernier geste", [](Work& x) { x.last = "danse"; });
    spoiled("plus aucun geste", [](Work& x) { x.hold = 0; });
    spoiled("trop de gestes", [](Work& x) { x.hold = 99; });
    spoiled("fournées", [](Work& x) { x.count = 11; });
    spoiled("soin", [](Work& x) { x.care = -1; });
    check(!v.feed("etat", word("bonjour")) && !v.feed("etat", Json()), "un état qui n'en est pas un");

    // Des règles que l'écran ne sait pas montrer en entier sont refusées, jamais coupées.
    const auto unruly = [&](const std::string& what, const std::function<void(Json&)>& spoil) {
        Json bad = t.c.data["regles"];
        spoil(*bad.find("tables"));
        std::string error;
        check(!v.rules(bad, error) && !error.empty() && v.desk().ready() && v.rows() == before, "règles refusées : " + what);
    };
    unruly("cinq humeurs", [](Json& b) { auto& m = b.find("crafts")->find("work")->find("moods")->items; m.push_back(m[0]); m.back().set("id", word("gaie")); });
    unruly("sans trempe", [](Json& b) { b.find("crafts")->find("temper")->set("tiers", Json()); });
    unruly("procédé sans matières", [](Json& b) { b.find("crafts")->find("lost")->find("records")->items[0].set("among", list({"clean_water"})); });
    unruly("recette sans objet", [](Json& b) { b.find("recipes")->find("records")->items[0].set("output_item", word("rien_de_tel")); });
    unruly("métier sans case", [](Json& b) { for (auto& r : b.find("recipes")->find("records")->items) if (r["profession"].str() == "cooking") r.set("profession", word("peche")); });

    // Ce que l'hôte peut montrer, et ce qu'il ne peut pas.
    const auto show = [&](const char* key, const Json& value) { Json o = thing(); o.set(key, value); return v.feed("montrer", o); };
    check(show("recette", word("r_tide_bath")) && v.chosen().id == "r_tide_bath" && show("page", amount(2)) && v.page() == 2, "montrer une recette, une page");
    check(show("objet", word("tide_axe")) && v.chosen().id == "tide_axe", "montrer une pièce");
    check(!show("matiere", word("tide_axe")) && !show("matiere", word("rien_de_tel")) && !show("recette", word("r_rien")) && !show("objet", word("clean_water")) && !show("objet", word("rien_de_tel")) && !show("page", amount(4)) && !show("page", amount(.5)) && !show("page", word("deux")) && v.chosen().id == "tide_axe", "le reste ne change rien");

    // Un serveur sans procédés perdus n'en montre pas l'onglet.
    Workbench early(t.c.catalog);
    early.verbs({"craft.make", "forge.undo", "forge.temper", "work.start", "work.play", "work.finish"});
    check(early.feed("regles", t.c.data["regles"]) && early.feed("etat", good), "serveur sans procédés");
    early.turn(3);
    check(early.page() == 0 && !on(early, "Onglet_03") && on(early, "Onglet_02"), "trois onglets");
    verify(early, t.c.sheet, "atelier, serveur sans procédés");
}

// ---------------------------------------------------------------- Gestes au hasard

void wild(Table& t) {
    Workbench& v = t.v;
    std::mt19937 dice(t.c.seed * 31 + 5);
    const auto& worlds = t.c.data["temoins"]["mondes"].items;
    int sent = 0;
    for (int round = 0; round < 6; ++round) {
        v.opened();
        v.device(Device::Keyboard);
        const Json& first = worlds[dice() % worlds.size()]["etat"];
        t.enter(round % 2 ? t.able(first) : first);
        shake(v, t.c, dice, 700, "atelier, gestes au hasard", {"", "bain", "hache", "ÉP", "zzz", "3", "12"}, [&] {
            check(v.focus().zone(v.focus().current()).count > 0 || v.rows().empty(), "le choix est toujours quelque part");
            if (!v.rows().empty() && v.page() != Workbench::kWork) check(v.rows()[size_t(v.focus().zone("Ligne").at)] == v.chosen(), "la page est celle de la ligne choisie");
            const Args laid = v.laid();
            check(std::set<std::string>(laid.begin(), laid.end()).size() + size_t(std::count(laid.begin(), laid.end(), "")) >= laid.size() + (std::count(laid.begin(), laid.end(), "") ? 1 : 0), "jamais deux fois la même matière");
            static constexpr const char* zones[] = {"Faire", "Forger", "Chercher", "Geste", "Finir", "Suite", "Parmi", "Ligne"};
            const Zone& z = v.focus().zone(zones[dice() % std::size(zones)]);
            if (v.dialog().open && dice() % 2) v.mouse(Mouse::Click, "Dialogue_Oui");
            else if (z.count && dice() % 2) v.mouse(Mouse::Click, Focus::name(z.id, int(dice() % unsigned(std::min(z.count, z.rows * z.cols)))));
            t.look("geste au hasard");
            for (auto& r : v.requests()) {
                ++sent;
                if (r.verb == "ouvrir_ecran") check(r.args.size() == 3 && r.args[0] == "Marche" && r.args[1] == "acheter" && t.c.catalog.item(r.args[2]).tradable, "le marché s'ouvre sur ce qui s'y vend :" + said(r.args));
                else check(t.desk().why(r.verb, r.args).empty(), "rien ne part que les règles refuseraient : " + r.verb + said(r.args));
                if (dice() % 3) v.answer(r.verb, dice() % 4 > 0, "Une raison du serveur");
            }
            if (dice() % 40 == 0) { const Json& next = worlds[dice() % worlds.size()]["etat"]; check(v.feed("etat", dice() % 2 ? t.able(next) : next), "un autre monde, sans prévenir"); }
        });
    }
    check(sent > 40, "des demandes parties au hasard : " + std::to_string(sent));
}

}  // namespace

void workbench(const Case& c) {
    answers(c);
    hopes(c);
    Table t(c);
    pages(t);
    keyboard(t);
    making(t);
    visits(t);
    sheets(t); asked_sheets(t);
    materials(t);
    skills(t);
    filters(t);
    working(t);
    tempering(t);
    seeking(c);
    inputs(t);
    wild(t);
}

}  // namespace aelyra::ui::test
