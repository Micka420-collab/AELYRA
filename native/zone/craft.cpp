#include "zone/craft.h"

#include <algorithm>
#include <cmath>

#include "combat/temper.h"

namespace aelyra {

bool CraftBook::load(const std::map<std::string, Json>& source, const std::map<std::string, Item>& items, const std::set<std::string>& kept, std::string& error) {
    *this = CraftBook();
    std::string wrong;  // la première chose qui ne va pas : la suite d'une table abîmée n'apprend plus rien
    const auto bad = [&](const std::string& what) { if (wrong.empty()) wrong = what; };
    for (const char* name : {"recipes", "crafts", "equipment", "estate", "npcs"}) if (!source.count(name)) { error = std::string("artisanat : table absente, ") + name; return false; }
    // Un nombre absent ou à virgule vaudrait zéro, ou un autre nombre, sans rien dire.
    const auto number = [&](const Json* v, double low, const std::string& at) {
        const bool sound = v && v->kind == Json::Number && v->number >= low && v->number <= 1e6 && v->number == std::floor(v->number);
        if (!sound) bad(at);
        return sound ? int64_t(v->number) : 0;
    };
    const auto whole = [&](const Json& row, const char* key, double low, const std::string& at) { return number(row.find(key), low, at + ", " + key); };
    const auto known = [&](const std::string& item, const std::string& at) { if (!items.count(item)) bad(at + ", objet inconnu : " + item); };
    const Json &crafts = source.at("crafts"), &temper = crafts["temper"], &undo = crafts["undo"], &work = crafts["work"], &law = source.at("equipment")["temper"];

    // -- les métiers, et la ville où chacun est chez lui
    for (auto& s : work["signatures"].fields) {
        const std::string at = "geste de " + s.first;
        signatures_[s.first] = {int(whole(s.second, "hold", 0, at)), int(whole(s.second, "form", 0, at)), int(whole(s.second, "care", 0, at)), s.second["mood"].truthy(), s.second["fresh"].truthy()};
    }
    for (auto& c : source.at("estate")["cities"].items) {
        City& city = cities_[c["id"].str()];
        city.name = c["name"].str();
        for (auto& z : c["zone_ids"].items) town_[z.str()] = c["id"].str();
    }
    for (auto& c : work["cities"].fields) {
        const std::string& trade = c.second.str();
        if (!cities_.count(c.first) || (trade != "together" && !signatures_.count(trade))) { bad("ville ou métier inconnu : " + c.first + ", " + trade); continue; }
        cities_[c.first].trade = trade;  // « together » : un geste de plus à plusieurs, quand la zone connaîtra les groupes
    }

    // -- recettes
    for (auto& f : work["form_by_skill"].items) forms_.push_back(int(number(&f, 1, "ouvrage, form_by_skill")));
    for (auto& r : source.at("recipes")["records"].items) {
        Recipe one;
        one.id = r["id"].str();
        const std::string at = "recette " + one.id;
        one.trade = r["profession"].str();
        one.item = r["output_item"].str();
        one.skill = int(whole(r, "min_skill", 1, at));
        one.qty = whole(r, "output_qty", 1, at);
        one.fee = whole(r, "fee_gold", 0, at);
        known(one.item, at);
        for (auto& i : r["inputs"].items) {
            one.inputs.emplace_back(i["item_id"].str(), whole(i, "qty", 1, at));
            known(one.inputs.back().first, at);
        }
        if (one.inputs.empty() || !signatures_.count(one.trade) || size_t(one.skill) > forms_.size()) bad(at + ", sans matière, sans métier ou hors de portée");
        if (one.id.empty() || !recipes_.emplace(one.id, one).second) bad(at + ", vide ou en double");
    }

    // -- trempe et démontage
    const auto& people = source.at("npcs")["records"].items;
    for (auto& t : temper["tiers"].items) {
        const std::string at = "trempe " + std::to_string(tiers_.size() + 1);
        const auto& gold = law["gold_per_level"].items;
        tiers_.push_back({t["city"].str(), t["npc"].str(), t["component"].str(), whole(t, "threads", 1, at), whole(t, "beats", 0, at), number(tiers_.size() < gold.size() ? &gold[tiers_.size()] : nullptr, 1, at + ", sans prix")});
        if (whole(t, "tier", 1, at) != int64_t(tiers_.size()) || !cities_.count(tiers_.back().city)) bad(at + ", hors de l'ordre ou sans ville");
        if (std::none_of(people.begin(), people.end(), [&](const Json& p) { return p["id"].str() == tiers_.back().npc; })) bad(at + ", personne ne la fait : " + tiers_.back().npc);
        known(tiers_.back().component, at);
    }
    for (auto& b : temper["beats"].items) {
        beats_.emplace_back(int(whole(b, "item_level", 1, "battement")), b["item"].str());
        known(beats_.back().second, "battement");
    }
    known(kThread, "démontage");
    tempered_back_ = whole(undo, "tempered_back_pct", 0, "démontage");
    for (auto& e : source.at("equipment")["records"].items) {
        const std::string &id = e["id"].str(), at = "pièce " + id;
        const auto item = items.find(id);
        if (item == items.end()) continue;  // equipment.json peut décrire une pièce que personne ne possède encore
        Piece piece;
        piece.level = int(whole(e, "item_level", 1, at));
        piece.most = temper_most(source.at("equipment"), item->second.rarity);
        piece.threads = whole(undo["threads"], item->second.rarity.c_str(), 1, at);
        piece.kept = kept.count(id) > 0;
        if (size_t(piece.most) > tiers_.size() || beats_.empty() || beats_.back().first < piece.level) bad(at + ", sans maître ou sans battement à sa mesure");
        pieces_[id] = piece;
    }

    // -- ouvrage soigné
    for (auto& m : work["moods"].items) {
        const std::string at = "humeur " + m["id"].str();
        const auto& calm = work["restful"].items;
        moods_.push_back({m["id"].str(), double(whole(m, "weight", 1, at)), int(whole(m, "form", 0, at)), int(whole(m, "care", 0, at)),
                          std::any_of(calm.begin(), calm.end(), [&](const Json& id) { return id.str() == m["id"].str(); })});
    }
    for (auto& id : work["restful"].items) if (!mood(id.str())) bad("humeur de repos inconnue : " + id.str());
    for (auto& g : work["grades"].items) {
        const std::string at = "rang " + g["id"].str();
        grades_.push_back({g["id"].str(), int(whole(g, "care", 0, at)), whole(g, "back_pct", 0, at), whole(g, "practice", 0, at)});
        if (grades_.back().back > 100 || (grades_.size() > 1 && grades_.back().care <= grades_[grades_.size() - 2].care)) bad(at + ", hors de l'ordre ou trop généreux");
    }
    for (auto& s : work["hold_at_skill"].items) steady_.push_back(int(number(&s, 2, "ouvrage, hold_at_skill")));
    for (auto& i : work["never_back"].items) {
        known(i.str(), "matière jamais rendue");
        never_back_.insert(i.str());
    }
    per_day_ = int(whole(work, "per_day", 1, "ouvrage"));
    batch_ = whole(work, "batch_max", 1, "ouvrage");
    hold_ = int(whole(work, "hold", 1, "ouvrage"));
    hold_max_ = int(whole(work, "hold_max", hold_, "ouvrage"));
    again_ = int(whole(work, "again", 0, "ouvrage"));
    if (grades_.empty() || grades_[0].care || std::none_of(moods_.begin(), moods_.end(), [](const Mood& m) { return m.restful; })) bad("ouvrage sans rang ordinaire ou sans repos");
    if (!wrong.empty()) error = "artisanat : " + wrong;
    return wrong.empty();
}

const CraftBook::Recipe* CraftBook::recipe(const std::string& id) const {
    auto it = recipes_.find(id);
    return it == recipes_.end() ? nullptr : &it->second;
}

std::vector<std::string> CraftBook::names() const {
    std::vector<std::string> out;
    for (auto& r : recipes_) out.push_back(r.first);
    for (auto& s : signatures_) out.push_back(s.first);
    for (auto& m : moods_) out.push_back(m.id);
    for (auto& g : grades_) out.push_back(g.id);
    return out;
}

const CraftBook::City* CraftBook::city(const std::string& zone) const {
    auto it = town_.find(zone);
    return it == town_.end() ? nullptr : &cities_.at(it->second);
}

int CraftBook::skill(const Craft& craft, const std::string& trade) {
    auto it = craft.made.find(trade);
    const int64_t made = it == craft.made.end() ? 0 : it->second;
    int64_t more = 0;
    while (5 * (more + 1) * (more + 1) <= made) ++more;  // en entiers : une racine carrée peut manquer un niveau d'un cheveu
    return int(1 + more);
}

// ---------------------------------------------------------------- tremper et défaire

bool CraftBook::step(const std::string& item, Tempering& out, std::string& error) const {
    const auto marked = untemper(item);
    const auto found = pieces_.find(marked.first);
    if (found == pieces_.end() || marked.second > found->second.most) { error = "Cette pièce ne se trempe pas"; return false; }
    const Piece& piece = found->second;
    if (marked.second >= piece.most) { error = "Cette pièce ne supporte pas une trempe de plus"; return false; }
    const Tier& t = tiers_[size_t(marked.second)];
    out.tier = marked.second + 1;
    out.item = marked.first + "_t" + std::to_string(out.tier);
    out.npc = t.npc;
    out.city = cities_.at(t.city).name;
    out.fee = t.gold * piece.level;
    out.asks = {{t.component, 1}, {kThread, t.threads}};
    if (t.beats) for (auto& b : beats_) if (piece.level <= b.first) { out.asks.emplace_back(b.second, t.beats); break; }
    out.last = out.tier == piece.most;
    return true;
}

int64_t CraftBook::threads(const std::string& item, std::string& error) const {
    const auto marked = untemper(item);
    const auto found = pieces_.find(marked.first);
    if (found == pieces_.end() || marked.second > found->second.most) { error = "Cette pièce ne se démonte pas"; return 0; }
    if (found->second.kept) { error = "Elle t’a vu commencer : elle ne se démonte pas"; return 0; }
    int64_t put = 0;
    for (int tier = 0; tier < marked.second; ++tier) put += tiers_[size_t(tier)].threads;
    return found->second.threads + put * tempered_back_ / 100;
}

// ---------------------------------------------------------------- ouvrage soigné

int CraftBook::hold(const Craft& craft, const Recipe& recipe, const std::string& zone) const {
    const int level = skill(craft, recipe.trade);
    const City* here = city(zone);
    const int more = int(std::count_if(steady_.begin(), steady_.end(), [&](int at) { return level >= at; })) + (here && here->trade == recipe.trade);
    return std::min(hold_max_, hold_ + more);
}

int CraftBook::left(const Craft& craft, int64_t day) const { return std::max(0, per_day_ - (craft.day == day ? craft.begun : 0)); }

Work CraftBook::open(const Craft& craft, const Recipe& recipe, int64_t count, const std::string& zone) const {
    Work w;
    w.recipe = recipe.id;
    w.count = count;
    w.need = forms_[size_t(recipe.skill - 1)];
    w.hold = hold(craft, recipe, zone);
    return w;
}

const CraftBook::Mood* CraftBook::mood(const std::string& id) const {
    for (auto& m : moods_) if (m.id == id) return &m;
    return nullptr;
}

const CraftBook::Mood& CraftBook::draw(Rng& rng, bool restful) const {
    double total = 0;
    const Mood* last = nullptr;
    for (auto& m : moods_) if (!restful || m.restful) { total += m.weight; last = &m; }
    double mark = rng.next() * total;
    for (auto& m : moods_) {
        if (restful && !m.restful) continue;
        mark -= m.weight;
        if (mark < 0) return m;
    }
    return *last;
}

bool CraftBook::gesture(const Work& work, const std::string& act, Turn& out, std::string& error) const {
    const Recipe* made = recipe(work.recipe);
    const Mood* now = mood(work.mood);
    if (!made || !now) { error = "Tu n’as aucun ouvrage en cours"; return false; }
    const Signature& own = signatures_.at(made->trade);
    const int again = work.last == act ? again_ : 0;  // deux fois le même geste : la matière s'en lasse
    out = Turn();
    Work& w = out.work = work;
    w.last = act;
    w.hold -= 1;
    if (act == "shape") w.form += now->form - again;
    else if (act == "polish") w.care += now->care - again;
    else if (act == "rest") {
        w.last.clear();
        out.good = true;
    } else if (act == "sign") {
        if (work.sign) { error = "Ce geste ne se fait qu’une fois par ouvrage"; return false; }
        w.hold = work.hold - own.hold;
        w.form += own.form + (own.mood ? now->form : 0);
        w.care += own.care + (own.mood ? now->care : 0);
        w.last.clear();
        w.sign = true;
        out.fresh = out.good = own.fresh;
    } else { error = "Geste inconnu"; return false; }
    return true;
}

const CraftBook::Grade& CraftBook::grade(const Work& work) const {
    size_t rank = 0;
    if (work.form >= work.need) while (rank + 1 < grades_.size() && work.care >= grades_[rank + 1].care) ++rank;
    return grades_[rank];
}

CraftBook::Pile CraftBook::yield(const Work& work, std::vector<Pile>& back) const {
    const Recipe& r = recipes_.at(work.recipe);
    const Grade& g = grade(work);
    const auto piece = pieces_.find(r.item);
    // Une arme ou une armure de maître sort déjà trempée : elle ne rend pas de matière en plus.
    const bool dipped = master(g) && piece != pieces_.end() && piece->second.most > 0;
    back.clear();
    for (auto& i : r.inputs) {
        const int64_t kept = dipped || never_back_.count(i.first) ? 0 : i.second * work.count * g.back / 100;
        if (kept) back.emplace_back(i.first, kept);
    }
    return {dipped ? r.item + "_t1" : r.item, r.qty * work.count};
}

}  // namespace aelyra
