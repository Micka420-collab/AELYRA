#include "crafts.h"

#include <algorithm>
#include <cmath>
#include <unordered_set>

#include "../combat/temper.h"

namespace aelyra::ui::craft {

namespace {

constexpr double kSum = 9e15;                                     // au-delà, un nombre à virgule perd des unités

template <class T> bool whole(const Json& v, double low, double high, T& out) {
    if (v.kind != Json::Number || !(v.number >= low && v.number <= high) || v.number != std::floor(v.number)) return false;
    out = static_cast<T>(v.number);
    return true;
}
bool digits(const std::string& text, long long& out) {
    out = 0;
    if (text.empty() || text.size() > 15) return false;
    for (char c : text) { if (c < '0' || c > '9') return false; out = out * 10 + (c - '0'); }
    return true;
}
Words words(const Json& row) { return {row["name"].str(), row["text"].str()}; }

// Cherche une suite de gestes qui mène un ouvrage jusqu'à tant de soin, en choisissant chaque humeur que personne ne connaît encore.
// Les gestes sont ceux du livre : aucune règle n'est récrite ici.
class Seeker {
public:
    Seeker(const CraftBook& book, const Work& work, int care) : book_(book), own_(book.trades().at(book.recipe(work.recipe)->trade)), need_(work.need), care_(care) {
        for (auto& m : book.moods()) {
            form_ = std::max(form_, m.form); soin_ = std::max(soin_, m.care);
            const auto better = [&](const CraftBook::Mood& o) { return &o != &m && o.form >= m.form && o.care >= m.care && (o.form > m.form || o.care > m.care); };
            if (std::none_of(book.moods().begin(), book.moods().end(), better)) any_.push_back(m.id);
            if (m.restful) calm_.push_back(m.id);
        }
    }
    bool reach(const Work& w) {
        if (w.form >= need_ && w.care >= care_) return true;
        if (w.hold <= 0 || !near(w) || !seen_.insert(key(w)).second) return false;
        for (const char* act : {"sign", "polish", "shape", "rest"}) {
            CraftBook::Turn turn;
            std::string error;
            if (!book_.gesture(w, act, turn, error)) continue;
            turn.work.mood = w.next;
            for (auto& now : turn.fresh ? calm_ : one(w.next))
                for (auto& then : turn.good ? calm_ : any_) { turn.work.mood = now; turn.work.next = then; if (reach(turn.work)) return true; }
        }
        return false;
    }

private:
    static std::vector<std::string> one(const std::string& id) { return {id}; }
    static int steps(int lack, int each) { return lack <= 0 ? 0 : each <= 0 ? 1000 : (lack + each - 1) / each; }
    // Même avec la meilleure humeur à chaque geste, il en faudrait encore tant : sinon, inutile de chercher.
    bool near(const Work& w) const {
        const int form = need_ - w.form, care = care_ - w.care;
        if (steps(form, form_) + steps(care, soin_) <= w.hold) return true;
        return !w.sign && steps(form - own_.form - (own_.mood ? form_ : 0), form_) + steps(care - own_.care - (own_.mood ? soin_ : 0), soin_) + own_.hold <= w.hold;
    }
    unsigned at(const std::string& mood) const { unsigned i = 0; for (auto& m : book_.moods()) { if (m.id == mood) return i; ++i; } return i; }
    unsigned long long key(const Work& w) const {                 // passé le but, un point de plus ne change rien
        const unsigned last = w.last.empty() ? 0 : w.last == "shape" ? 1 : 2;
        unsigned long long k = unsigned(w.hold);
        for (unsigned part : {unsigned(std::min(w.form, need_)), unsigned(std::min(w.care, care_)), at(w.mood), at(w.next), last, unsigned(w.sign)}) k = k * 64 + part;
        return k;
    }
    const CraftBook& book_;
    const CraftBook::Signature& own_;
    int need_, care_, form_ = 0, soin_ = 0;
    std::vector<std::string> any_, calm_;
    std::unordered_set<unsigned long long> seen_;
};

}  // namespace

// ---------------------------------------------------------------- Le livre

bool CraftDesk::load(const Json& data, std::string& error) {
    CraftDesk next(*catalog_);
    std::map<std::string, Json> tables;
    for (auto& [name, table] : data["tables"].fields) tables[name] = table;
    std::map<std::string, Item> items;
    for (auto& [id, i] : catalog_->items) items[id] = {id, i.name, i.category, i.rarity, i.min_level, i.stack, i.tradable};
    std::set<std::string> kept;
    for (auto& id : data["gardees"].items) kept.insert(id.str());
    if (!next.book_.load(tables, items, kept, error)) return false;
    if (!whole(data["premiere"], 0, 1e6, next.first_points_)) { error = "artisanat : points d’une première recette"; return false; }

    const Json &crafts = tables["crafts"], &work = crafts["work"], &lost = crafts["lost"];
    if (!whole(work["again"], 0, 100, next.again_)) { error = "artisanat : geste répété"; return false; }
    for (const char* key : {"temper", "undo", "work", "lost"}) next.texts_[key] = crafts[key]["text"].str();
    for (auto& row : work["moods"].items) next.moods_[row["id"].str()] = words(row);
    for (auto& row : work["gestures"].items) next.acts_[row["id"].str()] = words(row);
    for (auto& row : work["grades"].items) next.grades_[row["id"].str()] = words(row);
    for (auto& [trade, row] : work["signatures"].fields) next.signs_[trade] = words(row);
    for (auto& [id, r] : next.book_.recipes()) next.maker_.emplace(r.item, id);
    std::map<std::string, std::string> cities;
    for (auto& c : tables["estate"]["cities"].items) cities[c["id"].str()] = c["name"].str();
    for (auto& row : crafts["temper"]["tiers"].items) {
        next.steps_.push_back({row["name"].str(), row["text"].str(), row["seam"].str(), row["component"].str(), cities[row["city"].str()], row["npc"].str()});
    }
    if (!lost["records"].items.empty() && (!whole(lost["slots"], 1, 8, next.slots_) || !whole(lost["min_skill"], 1, 100, next.min_skill_) || !whole(lost["extra"], 1, 100, next.extra_) || !whole(lost["kept"], 1, 100, next.kept_) || !whole(lost["teach_after_days"], 0, 10000, next.teach_))) { error = "artisanat : procédés perdus"; return false; }
    for (auto& row : lost["records"].items) {
        Process p;
        p.id = row["id"].str(); p.name = row["name"].str(); p.text = row["text"].str();
        bool sound = whole(row["tier"], 1, double(next.steps_.size()), p.tier) && whole(row["fee_gold"], 0, kSum, p.fee) && !p.id.empty();
        for (auto& i : row["among"].items) { p.among.push_back(i.str()); sound = sound && catalog_->items.count(i.str()); }
        if (sound) { p.item = next.steps_[size_t(p.tier - 1)].component; p.city = next.steps_[size_t(p.tier - 1)].city; }
        const Recipe* made = sound ? next.maker(p.item) : nullptr;
        if (!made || int(p.among.size()) < next.slots_) { error = "artisanat : procédé perdu, " + p.id; return false; }
        p.recipe = made->id;
        next.processes_.push_back(p);
    }
    next.bench_.deals.resize(next.steps_.size());
    next.ready_ = true;
    *this = std::move(next);
    return true;
}

const Process* CraftDesk::process(const std::string& id) const {
    for (auto& p : processes_) if (p.id == id) return &p;
    return nullptr;
}

// ---------------------------------------------------------------- L'état

bool CraftDesk::read(const Json& d) {
    if (!ready_ || d.kind != Json::Object) return false;
    Bench next;
    if (!whole(d["or"], 0, kSum, next.gold) || !whole(d["niveau"], 1, 1000, next.level) || !whole(d["ouvrages"], 0, 1000, next.left)) return false;
    for (auto& [id, n] : d["sac"].fields) {
        long long count = 0;
        if (!catalog_->items.count(id) || !whole(n, 0, kSum, count)) return false;
        if (count) next.bag[id] = count;
    }
    for (auto& id : d["tenue"].items) { if (!catalog_->items.count(id.str())) return false; next.worn.push_back(id.str()); }
    for (auto& [trade, row] : d["metiers"].fields) {
        int64_t made = 0, fame = 0;
        if (!book_.trades().count(trade) || !whole(row["faites"], 0, kSum, made) || (row.find("maitres") && !whole(row["maitres"], 0, kSum, fame))) return false;
        next.hands.made[trade] = made; next.hands.fame[trade] = fame;
    }
    for (auto& [trade, n] : d["gestes"].fields) if (!book_.trades().count(trade) || !whole(n, 1, 1000, next.holds[trade])) return false;
    for (auto& [verb, reason] : d["ici"].fields) next.shut[verb] = reason.str();
    next.deals.resize(steps_.size());
    const auto& deals = d["trempes"].items;
    if (!deals.empty() && deals.size() != steps_.size()) return false;
    for (size_t i = 0; i < deals.size(); ++i) { if (!whole(deals[i]["bps"], 0, 1e5, next.deals[i].bps)) return false; next.deals[i].shut = deals[i]["refus"].str(); }
    for (auto& id : d["faites"].items) { if (!book_.recipe(id.str())) return false; next.done.insert(id.str()); }

    if (const Json& o = d["ouvrage"]; o.kind == Json::Object) {
        Work& w = next.hands.work;
        w.recipe = o["recipe"].str(); w.mood = o["mood"].str(); w.next = o["next"].str(); w.last = o["last"].str(); w.sign = o["signed"].truthy();
        if (!book_.recipe(w.recipe) || !book_.mood(w.mood) || !book_.mood(w.next) || (!w.last.empty() && w.last != "shape" && w.last != "polish")) return false;
        if (!whole(o["count"], 1, double(book_.batches()), w.count) || !whole(o["need"], 0, 1000, w.need) || !whole(o["hold"], 1, 60, w.hold) || !whole(o["form"], 0, 1000, w.form) || !whole(o["care"], 0, 1000, w.care)) return false;
    }

    if (const Json* n = d.find("essais"); n && !whole(*n, 0, 1000, next.tries)) return false;
    for (auto& [id, row] : d["procedes"].fields) {
        if (!process(id)) return false;
        Quest& q = next.quests[id];
        q.shut = row["refus"].str(); q.known = row["connu"].truthy(); q.taught = row["lecon"].truthy();
        for (auto& note : row["notes"].items) {
            Try t;
            if (note.items.size() != 3 || !whole(note.items[1], 0, slots_, t.placed) || !whole(note.items[2], 0, slots_, t.strayed)) return false;
            for (auto& item : note.items[0].items) { if (!catalog_->items.count(item.str())) return false; t.order.push_back(item.str()); }
            if (int(t.order.size()) != slots_) return false;
            q.tries.push_back(t);
        }
    }
    for (auto& [feat, row] : d["premieres"].fields) {
        First f;
        f.who = row["nom"].str(); f.mine = row["moi"].truthy();
        if (f.who.empty() || !whole(row["le"], 0, kSum, f.at)) return false;
        next.firsts[feat] = f;
    }
    bench_ = std::move(next);
    return true;
}

// ---------------------------------------------------------------- Calculs

long long CraftDesk::held(const std::string& item) const {
    const auto it = bench_.bag.find(item);
    return it == bench_.bag.end() ? 0 : it->second;
}

bool CraftDesk::wears(const std::string& item) const { return std::find(bench_.worn.begin(), bench_.worn.end(), item) != bench_.worn.end(); }

long long CraftDesk::made(const std::string& trade) const {
    const auto it = bench_.hands.made.find(trade);
    return it == bench_.hands.made.end() ? 0 : it->second;
}

int CraftDesk::times(const Recipe& r, long long most) const {
    for (auto& [item, qty] : r.inputs) most = std::min(most, held(item) / qty);
    if (r.fee) most = std::min(most, bench_.gold / r.fee);
    return int(most);
}

long long CraftDesk::yields(const Recipe& r) const {
    for (auto& p : processes_) if (p.recipe == r.id) { const auto q = bench_.quests.find(p.id); return r.qty + (q != bench_.quests.end() && q->second.known ? extra_ : 0); }
    return r.qty;
}

const Recipe* CraftDesk::maker(const std::string& item) const {
    const auto it = maker_.find(item);
    return it == maker_.end() ? nullptr : book_.recipe(it->second);
}

bool CraftDesk::gear(const std::string& item) const {
    Tempering t;
    std::string error;
    return book_.step(item, t, error) || book_.threads(item, error) > 0 || (untemper(item).second && book_.step(untemper(item).first, t, error));
}

bool CraftDesk::step(const std::string& item, Tempering& out, std::string& error) const {
    if (!book_.step(item, out, error)) return false;
    out.fee = (out.fee * bench_.deals[size_t(out.tier - 1)].bps + 9999) / 10000;      // arrondi au-dessus, comme le serveur
    return true;
}

bool CraftDesk::stage(const std::string& item, int tier, Tempering& out) const {
    std::string error;
    const std::string base = untemper(item).first;
    return tier >= 1 && tier <= int(steps_.size()) && step(tier == 1 ? base : base + "_t" + std::to_string(tier - 1), out, error);
}

int CraftDesk::most(const std::string& item) const {
    Tempering t;
    int n = 0;
    while (n < int(steps_.size()) && stage(item, n + 1, t)) ++n;
    return n;
}

const First* CraftDesk::first(const std::string& feat) const {
    const auto it = bench_.firsts.find(feat);
    return it == bench_.firsts.end() ? nullptr : &it->second;
}

int CraftDesk::lost_skill(const Process& p) const {
    const Recipe* r = book_.recipe(p.recipe);
    return std::max(min_skill_, r ? r->skill : 1);
}

Outcome CraftDesk::outcome(const Work& work) const {
    Outcome o;
    o.recipe = work.recipe;
    o.grade = book_.grade(work).id;
    const Pile given = book_.yield(work, o.back);
    o.item = given.first;
    o.qty = given.second / std::max<long long>(1, book_.recipe(work.recipe)->qty) * yields(*book_.recipe(work.recipe));
    return o;
}

int CraftDesk::rank(const Work& work) const { return int(&book_.grade(work) - book_.grades().data()); }

int CraftDesk::hope(const Work& work) const {
    const int now = rank(work);
    for (int r = int(book_.grades().size()) - 1; r > now; --r) if (Seeker(book_, work, book_.grades()[size_t(r)].care).reach(work)) return r;
    return now;
}

// ---------------------------------------------------------------- Refus

std::string CraftDesk::able(const Recipe* r, const std::string& count, long long most, long long& n) const {
    if (!r) return "Recette inconnue";
    if (!digits(count, n) || n < 1 || n > most) return "Quantité invalide";
    if (skill(r->trade) < r->skill) return "Ton métier n’est pas assez avancé";
    if (bench_.level < catalog_->item(r->item).min_level) return "Niveau insuffisant pour cette recette";
    return "";
}

std::string CraftDesk::spend(const Recipe& r, long long count) const {
    for (auto& [item, qty] : r.inputs) if (held(item) < qty * count) return missing(item);
    return bench_.gold < r.fee * count ? "Or insuffisant" : "";
}

std::string CraftDesk::why(const std::string& verb, const std::vector<std::string>& args) const {
    const auto arg = [&](size_t i) { return i < args.size() ? args[i] : std::string(); };
    const std::string& shut = look(bench_.shut, verb);
    const Work* open = work();
    std::string error;
    long long n = 0;

    if (verb == "lost.try" || verb == "lost.learn") {
        const Process* p = process(arg(0));
        if (!p) return "Procédé inconnu";
        if (!shut.empty()) return shut;
        const Quest& q = look(bench_.quests, p->id);
        if (!q.shut.empty()) return q.shut;
        if (q.known) return "Tu connais déjà ce procédé";
        if (verb == "lost.learn") {
            if (!q.taught) return "Personne ici ne peut encore l’enseigner";
            if (!digits(arg(1), n) || n != p->fee) return "Le prix a changé";
            return bench_.gold < p->fee ? "Or insuffisant" : "";
        }
        Json list;
        std::set<std::string> picked;
        if (!JsonReader::parse(arg(1), list)) return "Demande mal formée";
        for (auto& i : list.items) if (std::find(p->among.begin(), p->among.end(), i.str()) != p->among.end()) picked.insert(i.str());
        if (int(list.items.size()) != slots_ || int(picked.size()) != slots_) return "Il faut quatre matières différentes, prises dans la liste";
        if (skill(book_.recipe(p->recipe)->trade) < lost_skill(*p)) return "Ton métier n’est pas assez avancé";
        if (bench_.tries <= 0) return "Laisse reposer : tu y verras plus clair demain";
        for (auto& i : list.items) if (held(i.str()) < 1) return missing(i.str());
        return "";
    }
    if (!shut.empty()) return shut;
    if (verb == "craft.make") {
        const Recipe* r = book_.recipe(arg(0));
        error = able(r, arg(1), CraftBook::kMost, n);
        return error.empty() ? spend(*r, n) : error;
    }
    if (verb == "work.start") {
        if (open) return "Finis d’abord l’ouvrage commencé";
        const Recipe* r = book_.recipe(arg(0));
        error = able(r, arg(1), book_.batches(), n);
        if (!error.empty()) return error;
        if (n > 1 && catalog_->item(r->item).stack <= 1) return "Une pièce comme celle-là se fait une par une";
        if (bench_.left <= 0) return "Tes mains ont assez travaillé aujourd’hui. L’établi ordinaire, lui, reste ouvert";
        return spend(*r, n);
    }
    if (verb == "work.play" || verb == "work.finish") {
        if (!open) return "Tu n’as aucun ouvrage en cours";
        CraftBook::Turn turn;
        return verb == "work.finish" || book_.gesture(*open, arg(0), turn, error) ? "" : error;
    }
    if (verb == "forge.temper") {
        Tempering t;
        if (!step(arg(0), t, error)) return error;
        const Deal& deal = bench_.deals[size_t(t.tier - 1)];
        if (!deal.shut.empty()) return deal.shut;
        if (!digits(arg(1), n) || n != t.fee) return "Le prix a changé";
        for (auto& [item, qty] : t.asks) if (held(item) < qty) return missing(item);
        if (bench_.gold < t.fee) return "Or insuffisant";
        return (arg(2).empty() ? held(arg(0)) > 0 : wears(arg(0))) ? "" : missing(arg(0));
    }
    if (verb == "forge.undo") {
        if (!book_.threads(arg(0), error)) return error;
        if (!digits(arg(1), n) || n < 1 || n > CraftBook::kMost) return "Quantité invalide";
        return held(arg(0)) < n ? missing(arg(0)) : "";
    }
    return "";
}

std::string one_argument(const std::vector<std::string>& list) {
    std::string out = "[";
    for (auto& i : list) out += (out.size() > 1 ? ",\"" : "\"") + i + "\"";
    return out + "]";
}

}  // namespace aelyra::ui::craft
