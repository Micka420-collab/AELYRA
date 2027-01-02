#include "../workbench.h"

#include <algorithm>
#include <array>
#include <map>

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

}  // namespace

void workbench(const Case& c) {
    answers(c);
    hopes(c);
}

}  // namespace aelyra::ui::test
