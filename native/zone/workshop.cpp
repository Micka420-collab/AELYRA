// L'atelier d'une zone : fabriquer, défaire, tremper, et l'ouvrage soigné. Les règles et les nombres viennent de craft.h ; ici, on
// vérifie que la personne est au bon endroit et libre de ses mains, puis tout ce qui change de mains passe en un seul échange du
// grand livre. Une demande refusée, ou coupée en route, ne laisse donc rien à moitié fait.
#include <charconv>
#include <cmath>

#include "combat/temper.h"
#include "zone/realm.h"

namespace aelyra {
namespace {

Reply no(const std::string& why) { return {false, why, ""}; }
Reply yes(const std::string& what) { return {true, "", what}; }

// Un nombre écrit simplement, entre 1 et `most`.
bool whole(const std::string& text, int64_t most, int64_t& out) {
    const char* end = text.data() + text.size();
    const auto read = std::from_chars(text.data(), end, out);
    return read.ec == std::errc() && read.ptr == end && out >= 1 && out <= most;
}

// Matières et coût d'atelier. `to` vide : consommés tout de suite ; sinon, ils attendent là.
void spend(std::vector<Transfer>& moves, const Record& r, const CraftBook::Recipe& recipe, int64_t count, const std::string& to) {
    for (auto& i : recipe.inputs) moves.push_back({r.bag(), to, i.first, i.second * count, to.empty() ? "craft" : "work"});
    moves.push_back({r.bag(), "", "", recipe.fee * count, "craft_fee"});
}

}  // namespace

// Ce que la personne a ouvert, s'il est de ce genre, encore à portée, et si elle a les mains libres.
const Fixture* Realm::facing(Hero& hero, const char* kind, const char* nobody, std::string& why) const {
    const auto f = fixtures_.find(hero.with);
    if (f == fixtures_.end() || f->second.kind != kind) { why = nobody; return nullptr; }
    if (!reachable(hero.id, hero.with, &why)) return nullptr;
    const Reply free = idle(hero);
    why = free.why;
    return free.ok ? &f->second : nullptr;
}

// La recette, si cette personne sait la faire, et le nombre de fournées demandé.
const CraftBook::Recipe* Realm::ready(const Record& r, const std::vector<std::string>& args, int64_t most, int64_t& count, std::string& why) const {
    const CraftBook::Recipe* recipe = library.crafts.recipe(args[0]);
    if (!recipe) why = "Recette inconnue";
    else if (!whole(args[1], most, count)) why = "Quantité invalide";
    else if (CraftBook::skill(r.craft, recipe->trade) < recipe->skill) why = "Ton métier n’est pas assez avancé";
    else if (r.level < library.items.at(recipe->item).min_level) why = "Niveau insuffisant pour cette recette";
    else return recipe;
    return nullptr;
}

// Grave le nom de la première personne à réussir un exploit, et seulement le premier.
void Realm::engrave(const std::string& feat, const Hero& hero, const std::string& what) {
    if (firsts.emplace(feat, hero.record->key).second) note("first", bodies_.at(hero.id)).what = what;
}

int64_t Realm::today() const { return int64_t(std::floor((epoch + now()) / 86400)); }

// ---------------------------------------------------------------- à l'établi

Reply Realm::make(Hero& hero, const std::vector<std::string>& args) {
    std::string why;
    if (!facing(hero, "bench", "Il te faut un établi", why)) return no(why);
    Record& r = *hero.record;
    int64_t count = 0;
    const CraftBook::Recipe* recipe = ready(r, args, CraftBook::kMost, count, why);
    if (!recipe) return no(why);
    std::vector<Transfer> moves;
    spend(moves, r, *recipe, count, "");
    moves.push_back({"", r.bag(), recipe->item, recipe->qty * count, "craft"});
    if (!ledger.apply(moves, why)) return no(why);
    r.craft.made[recipe->trade] += count;
    ++r.revision;
    Note& n = note("craft", bodies_[hero.id]);
    n.what = recipe->item;
    n.amount = double(recipe->qty * count);
    grow(r, "recipe", recipe->id);
    return yes(recipe->item);
}

Reply Realm::undo(Hero& hero, const std::vector<std::string>& args) {
    std::string why;
    if (!facing(hero, "bench", "Il te faut un établi", why)) return no(why);
    Record& r = *hero.record;
    int64_t count = 0;
    const int64_t threads = library.crafts.threads(args[0], why);
    if (!threads) return no(why);
    if (!whole(args[1], CraftBook::kMost, count)) return no("Quantité invalide");
    if (!ledger.apply({{r.bag(), "", args[0], count, "undo"}, {"", r.bag(), CraftBook::kThread, threads * count, "undo"}}, why)) return no(why);
    ++r.revision;
    Note& n = note("undo", bodies_[hero.id]);
    n.what = args[0];
    n.amount = double(threads * count);
    return yes(CraftBook::kThread);
}

// ---------------------------------------------------------------- chez la personne qui trempe

// Une pièce portée le reste : elle change sous la main, et le combattant avec elle.
Reply Realm::temper(Hero& hero, const std::vector<std::string>& args) {
    std::string why;
    const Fixture* who = facing(hero, "npc", "Parle d’abord à quelqu’un", why);
    if (!who) return no(why);
    if (args.size() > 2 && args[2] != "worn") return no("Demande mal formée");
    Tempering step;
    if (!library.crafts.step(args[0], step, why)) return no(why);
    if (who->npc != step.npc) {
        const CraftBook::City* here = library.crafts.city(who->zone);
        return no(here && here->name == step.city ? "Ici, c’est " + library.folk.at(step.npc).name + " qui trempe" : "Cette trempe se fait à " + step.city);
    }
    if (args[1] != std::to_string(step.fee)) return no("Le prix a changé");
    Record& r = *hero.record;
    const bool worn = args.size() > 2;
    const std::string holder = worn ? r.worn() : r.bag();
    std::vector<Transfer> moves;
    for (auto& i : step.asks) moves.push_back({r.bag(), "", i.first, i.second, "temper"});
    moves.push_back({r.bag(), "", "", step.fee, "temper_fee"});
    moves.push_back({holder, "", args[0], 1, "temper"});
    moves.push_back({"", holder, step.item, 1, "temper"});
    if (worn) {
        Build next = build(r);
        std::string& piece = next.gear[library.slots.at(args[0])];
        if (piece != args[0]) return no("Tu ne portes pas cette pièce");
        piece = step.item;
        if (Reply out = refit(hero, next, moves, "temper"); !out.ok) return out;
    } else {
        if (!ledger.apply(moves, why)) return no(why);
        ++r.revision;
    }
    Note& n = note("temper", bodies_[hero.id]);
    n.what = step.item;
    n.amount = step.tier;
    if (step.last) engrave("temper:" + untemper(args[0]).first, hero, step.item);
    return yes(step.item);
}

// ---------------------------------------------------------------- ouvrage soigné

Reply Realm::begin(Hero& hero, const std::vector<std::string>& args) {
    std::string why;
    const Fixture* bench = facing(hero, "bench", "Il te faut un établi", why);
    if (!bench) return no(why);
    Record& r = *hero.record;
    if (!r.craft.work.recipe.empty()) return no("Finis d’abord l’ouvrage commencé");
    int64_t count = 0;
    const CraftBook::Recipe* recipe = ready(r, args, library.crafts.batches(), count, why);
    if (!recipe) return no(why);
    if (count > 1 && library.items.at(recipe->item).stack < 2) return no("Une pièce comme celle-là se fait une par une");
    const int64_t day = today();
    if (!library.crafts.left(r.craft, day)) return no("Tes mains ont assez travaillé aujourd’hui. L’établi ordinaire, lui, reste ouvert");
    std::vector<Transfer> moves;
    spend(moves, r, *recipe, count, r.table());
    if (!ledger.apply(moves, why)) return no(why);
    Craft& c = r.craft;
    c.begun = (c.day == day ? c.begun : 0) + 1;
    c.day = day;
    c.work = library.crafts.open(c, *recipe, count, bench->zone);
    c.work.mood = library.crafts.draw(rng_.next()).id;
    c.work.next = library.crafts.draw(rng_.next()).id;
    ++r.revision;
    note("work", bodies_[hero.id]).what = recipe->trade;
    return yes("work");
}

// Un geste. Quand la tenue est à bout, l'ouvrage se termine tout seul et rend ce qu'il a donné.
Reply Realm::gesture(Hero& hero, const std::vector<std::string>& args) {
    std::string why;
    if (!facing(hero, "bench", "Il te faut un établi", why)) return no(why);
    Record& r = *hero.record;
    Work& work = r.craft.work;
    CraftBook::Turn turn;
    if (!library.crafts.gesture(work, args[0], turn, why)) return no(why);
    const bool over = turn.work.hold < 1;
    CraftBook::Pile made;
    if (over && !lift(r, turn.work, made, why)) return no(why);  // le dernier geste compte avec ce qu'il termine, ou pas du tout
    turn.work.mood = turn.fresh ? library.crafts.draw(rng_.next(), true).id : work.next;
    turn.work.next = library.crafts.draw(rng_.next(), turn.good).id;  // personne ne connaît l'humeur d'après la suivante : elle n'est pas encore tirée
    work = turn.work;
    ++r.revision;
    Note& n = note("gesture", bodies_[hero.id]);
    n.what = library.crafts.recipe(work.recipe)->trade + "_" + args[0];  // forger et cuisiner n'ont pas la même main
    n.amount = work.hold;
    return over ? deliver(hero, made) : yes("work");
}

// Pose l'ouvrage tel qu'il est : au pire, c'est l'objet ordinaire.
Reply Realm::finish(Hero& hero, const std::vector<std::string>&) {
    std::string why;
    if (!facing(hero, "bench", "Il te faut un établi", why)) return no(why);
    const Work& work = hero.record->craft.work;
    if (work.recipe.empty()) return no("Tu n’as aucun ouvrage en cours");
    CraftBook::Pile made;
    return lift(*hero.record, work, made, why) ? deliver(hero, made) : no(why);
}

// Lève l'ouvrage de l'établi : matières consommées, matières rendues et objet, en un seul échange.
bool Realm::lift(const Record& r, const Work& work, CraftBook::Pile& made, std::string& why) {
    std::vector<CraftBook::Pile> back;
    made = library.crafts.yield(work, back);
    std::vector<Transfer> moves;
    for (auto& i : back) moves.push_back({r.table(), r.bag(), i.first, i.second, "work_back"});
    for (auto& i : library.crafts.recipe(work.recipe)->inputs) {
        int64_t used = i.second * work.count;
        for (auto& b : back) if (b.first == i.first) used -= b.second;
        if (used) moves.push_back({r.table(), "", i.first, used, "craft"});
    }
    moves.push_back({"", r.bag(), made.first, made.second, "craft"});
    return ledger.apply(moves, why);
}

// L'ouvrage est fait : ce que la main a appris, ce que tout le monde entend, et le nom gravé si c'est un premier chef-d'œuvre.
Reply Realm::deliver(Hero& hero, const CraftBook::Pile& made) {
    Record& r = *hero.record;
    Craft& c = r.craft;
    const CraftBook::Recipe& recipe = *library.crafts.recipe(c.work.recipe);
    const CraftBook::Grade& grade = library.crafts.grade(c.work);
    const bool master = library.crafts.master(grade);
    c.made[recipe.trade] += c.work.count + grade.practice;
    c.work = Work();
    ++r.revision;
    Note& n = note("made", bodies_[hero.id]);
    n.what = grade.id;
    n.amount = double(made.second);
    n.flag = master;
    if (master) {
        ++c.fame[recipe.trade];
        engrave("master:" + recipe.id, hero, made.first);
    }
    grow(r, "recipe", recipe.id);
    return yes(grade.id);
}

}  // namespace aelyra
