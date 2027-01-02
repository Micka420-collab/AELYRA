// Règles des quêtes et lecture de leurs données. Suit tools/story/engine.py et data.py.
#include "story.h"

#include <algorithm>
#include <cmath>
#include <initializer_list>
#include <limits>

namespace aelyra {
namespace {

// Constantes de tools/story/data.py : ce sont des règles du moteur, aucun JSON ne les porte.
const char* const kVoies[] = {"Kwang", "Yin", "Voyageur"};
const char* const kLeans[] = {"none", "oathkeepers", "abyss_heirs", "unbound"};
const char* const kConditions[] = {"voie", "lean", "outcome", "not_outcome", "undecided", "flag", "not_flag"};
const char* const kTogether[] = {"fight", "dungeon", "defend"};  // étapes qu'une quête à plusieurs refuse à une équipe trop petite
constexpr char kUnknownSelf[] = "Voie ou conviction inconnue";
constexpr char kPaused[] = "Quête en pause : elle appartient à une autre voie";
constexpr char kStoryOnly[] = "Pour l'histoire seulement : une quête jumelle a déjà payé";
constexpr char kScripts[] = "quest_scripts/";
constexpr size_t kPrefix = sizeof kScripts - 1;

template <class List>
bool lists(const List& list, const std::string& value) { return std::find(std::begin(list), std::end(list), value) != std::end(list); }

// Un compteur hostile ou usé plafonne au lieu de déborder.
int64_t capped_sum(int64_t a, int64_t b) {
    using Limits = std::numeric_limits<int64_t>;
    if (b > 0 && a > Limits::max() - b) return Limits::max();
    if (b < 0 && a < Limits::min() - b) return Limits::min();
    return a + b;
}
void add_world(std::map<std::string, int64_t>& world, const std::map<std::string, int64_t>& delta) {
    for (auto& d : delta) {
        int64_t& slot = world[d.first];
        slot = capped_sum(slot, d.second);
    }
}
void append(std::vector<std::string>& out, const std::vector<std::string>& more) { out.insert(out.end(), more.begin(), more.end()); }

// Quête attachée à une voie que le personnage n'a plus.
bool paused(const StoryQuest& quest, const StoryState& state) {
    auto voies = quest.when.keys.find("voie");
    return voies != quest.when.keys.end() && !voies->second.empty() && !lists(voies->second, state.voie);
}

// Deux étapes qui posent la même sorte de condition appartiennent à la même suite.
bool same_sort(const StoryWhen& a, const StoryWhen& b) {
    return a.keys.size() == b.keys.size() && std::equal(a.keys.begin(), a.keys.end(), b.keys.begin(), [](const auto& x, const auto& y) { return x.first == y.first; });
}

const StoryStep* step_named(const StoryQuest& quest, const std::string& id) {
    for (auto& s : quest.steps) if (s.id == id) return &s;
    return nullptr;
}

std::string quoted(const std::set<std::string>& names) {  // comme sorted() affiché par Python
    std::string out;
    for (auto& n : names) out += (out.empty() ? "['" : ", '") + n + "'";
    return out + "]";
}

// Lit un objet JSON selon une forme. Les champs se demandent dans l'ordre des
// formes de data.py, pour signaler la même première erreur que Python.
struct StoryFields {
    const Json& source;
    const std::string where;
    std::string& error;
    bool ok = true;

    // Forme vide : les clés en trop sont tolérées, comme dans quests.json.
    StoryFields(const Json& json, const std::string& label, std::initializer_list<const char*> shape, std::string& out) : source(json), where(label), error(out) {
        if (json.kind != Json::Object) fail("objet attendu");
        std::set<std::string> seen, unknown;
        std::string twice;
        for (auto& f : json.fields) {
            if (!seen.insert(f.first).second) twice = f.first;
            if (shape.size() && !lists(shape, f.first)) unknown.insert(f.first);
        }
        if (!unknown.empty()) fail("clé inconnue " + quoted(unknown));
        if (!twice.empty()) fail("clé en double ['" + twice + "']");  // Python garderait la dernière, Json::find la première
    }
    void fail(const std::string& why) {
        if (ok) error = where + " : " + why;
        ok = false;
    }
    const Json* get(const char* key, Json::Kind kind, bool needed, bool nullable = false) {
        if (!ok) return nullptr;
        const Json* v = source.find(key);
        if (!v) {
            if (needed) fail(std::string(key) + " manquant");
            return nullptr;
        }
        if (nullable && v->kind == Json::Null) return nullptr;
        if (v->kind != kind) { fail(std::string(key) + " mal formé"); return nullptr; }
        return v;
    }
    void text(const char* key, std::string& out) { if (const Json* v = get(key, Json::String, true)) out = v->text; }
    void maybe(const char* key, std::string& out, bool needed = false) { if (const Json* v = get(key, Json::String, needed, true)) out = v->text; }
    // Un identifiant vide se confondrait avec « aucun choix » ou « aucune étape ».
    void name(const char* key, std::string& out) {
        text(key, out);
        if (ok && out.empty()) fail(std::string(key) + " vide");
    }
    void flag(const char* key, bool& out, bool needed = false) { if (const Json* v = get(key, Json::Bool, needed)) out = v->flag; }
    bool whole(const Json& v, double limit, const char* key) {
        if (v.kind == Json::Number && v.number >= -limit && v.number <= limit && v.number == std::floor(v.number)) return true;
        fail(std::string(key) + " mal formé");
        return false;
    }
    void number(const char* key, int& out, bool needed = true) {
        const Json* v = get(key, Json::Number, needed);
        if (v && whole(*v, 1e9, key)) out = static_cast<int>(v->number);
    }
    void number(const char* key, int64_t& out, bool needed = true) {
        const Json* v = get(key, Json::Number, needed);
        if (v && whole(*v, 9e15, key)) out = static_cast<int64_t>(v->number);
    }
    void names(const char* key, const Json& list, std::vector<std::string>& out) {
        for (auto& x : list.items) {
            if (x.kind != Json::String) return fail(std::string(key) + " mal formé");
            out.push_back(x.text);
        }
    }
    void list(const char* key, std::vector<std::string>& out, bool needed = false) { if (const Json* v = get(key, Json::Array, needed)) names(key, *v, out); }
    void world(const char* key, std::map<std::string, int64_t>& out) {
        const Json* v = get(key, Json::Object, false);
        if (v) for (auto& f : v->fields) if (whole(f.second, 9e15, key)) out[f.first] = static_cast<int64_t>(f.second.number);
    }
    // Python ne refuse une condition inconnue qu'au moment de l'évaluer. Ici elle ne passe pas la lecture.
    void when(const char* key, StoryWhen& out, bool needed = false) {
        const Json* v = get(key, Json::Object, needed, true);
        if (!v) return;
        std::set<std::string> unknown;
        for (auto& f : v->fields) {
            if (!lists(kConditions, f.first)) unknown.insert(f.first);
            else if (f.second.kind != Json::Array || out.keys.count(f.first)) return fail("condition mal formée");
            else names(key, f.second, out.keys[f.first]);
        }
        if (!unknown.empty()) return fail("Condition inconnue : " + quoted(unknown));
        out.any = !out.keys.empty();
    }
    template <class T>
    void rows(const char* key, std::vector<T>& out, bool (*read)(const Json&, const std::string&, T&, std::string&), bool needed = false) {
        const Json* v = get(key, Json::Array, needed);
        if (!v) return;
        out.reserve(v->items.size());
        for (auto& item : v->items) {
            const Json* id = item.find("id");
            out.emplace_back();
            if (!read(item, where + "." + (id && id->kind == Json::String ? id->text : key), out.back(), error)) { ok = false; return; }
        }
    }
};

bool read_line(const Json& j, const std::string& where, StoryLine& out, std::string& error) {
    StoryFields f(j, where, {"id", "speaker", "text", "when"}, error);
    f.name("id", out.id);
    f.text("speaker", out.speaker);
    f.text("text", out.text);
    f.when("when", out.when);
    return f.ok;
}

bool read_option(const Json& j, const std::string& where, StoryOption& out, std::string& error) {
    StoryFields f(j, where, {"id", "label", "when", "sets", "lean", "world", "reply"}, error);
    f.name("id", out.id);
    f.text("label", out.label);
    f.when("when", out.when);
    f.list("sets", out.sets);
    f.maybe("lean", out.lean);
    f.world("world", out.world);
    f.rows("reply", out.reply, read_line, true);
    return f.ok;
}

bool read_step(const Json& j, const std::string& where, StoryStep& out, std::string& error) {
    StoryFields f(j, where, {"id", "kind", "zone_id", "npc_id", "objective", "count", "when", "journal_hidden", "risk_notice", "scene_moment",
                             "foe_id", "dungeon_id", "dialogue", "options"}, error);
    f.name("id", out.id);
    f.text("kind", out.kind);
    f.text("zone_id", out.zone);
    f.maybe("npc_id", out.npc);
    f.text("objective", out.objective);
    f.number("count", out.count, false);
    f.when("when", out.when);
    f.flag("journal_hidden", out.journal_hidden);
    f.flag("risk_notice", out.risk_notice);
    f.maybe("scene_moment", out.scene_moment);
    f.maybe("foe_id", out.foe);
    f.maybe("dungeon_id", out.dungeon);
    f.rows("dialogue", out.dialogue, read_line);
    f.rows("options", out.options, read_option);
    return f.ok;
}

bool read_variant(const Json& j, const std::string& where, StoryVariant& out, std::string& error) {
    StoryFields f(j, where, {"when", "items"}, error);
    f.when("when", out.when, true);
    f.list("items", out.items, true);
    return f.ok;
}

bool read_note(const Json& j, const std::string& where, StoryNote& out, std::string& error) {
    StoryFields f(j, where, {"text", "when"}, error);
    f.text("text", out.text);
    f.when("when", out.when);
    return f.ok;
}

bool read_script(const Json& j, StoryQuest& out, std::string& error) {
    StoryFields f(j, out.id, {"id", "journal", "chapter", "opens_week", "summary", "summary_after", "when", "requires_choice", "group_target", "spawn_budget",
                              "fallback", "failure", "world", "sets", "reward_variants", "steps"}, error);
    f.text("journal", out.journal);
    f.text("chapter", out.chapter);
    f.number("opens_week", out.opens_week);
    f.text("summary", out.summary);
    f.rows("summary_after", out.summary_after, read_note);
    f.when("when", out.when);
    f.list("requires_choice", out.requires_choice);
    f.number("group_target", out.group_target, false);
    f.number("spawn_budget", out.spawn_budget, false);
    f.text("fallback", out.fallback);
    f.text("failure", out.failure);
    f.world("world", out.world);
    f.list("sets", out.sets);
    f.rows("reward_variants", out.reward_variants, read_variant);
    f.rows("steps", out.steps, read_step, true);
    return f.ok;
}

bool read_row(const Json& j, StoryQuest& out, std::string& error) {
    StoryFields f(j, "quests." + out.id, {}, error);
    f.text("title", out.title);
    f.text("zone_id", out.zone);
    f.maybe("npc_id", out.npc, true);
    f.text("kind", out.kind);
    f.text("objective", out.objective);
    f.list("requires", out.needs, true);
    f.number("min_level", out.min_level);
    f.number("group_min", out.group_min);
    f.list("reward_items", out.reward_items, true);
    f.number("reward_gold", out.reward_gold);
    f.flag("mandatory", out.mandatory, true);
    f.flag("repeatable", out.repeatable, true);
    f.maybe("special_reward", out.special_reward);
    return f.ok;
}

// Équivalent de `records` : version 1, identifiants présents et uniques.
bool read_records(const std::string& source, const std::string& label, Json& out, std::string& error) {
    if (!JsonReader::parse(source, out)) { error = "JSON invalide : " + label; return false; }
    const Json* rows = out.find("records");
    if (!rows || rows->kind != Json::Array) { error = label + " : records manquant"; return false; }
    std::set<std::string> ids;
    for (auto& r : rows->items) {
        const Json* id = r.find("id");
        if (!id || id->kind != Json::String || id->text.empty()) { error = label + " : id manquant"; return false; }
        ids.insert(id->text);
    }
    if (out["schema_version"].num() < 1 || out["schema_version"].num() > 1 || ids.size() != rows->items.size()) {
        error = label + " : version inconnue ou identifiant en double";
        return false;
    }
    return true;
}

}  // namespace

bool StoryBook::load(const std::map<std::string, std::string>& tables, std::string& error) {
    StoryBook next;
    for (const char* name : {"quests", "lexicon"})
        if (!tables.count(name)) { error = std::string("Table absente : ") + name; return false; }
    Json table, lexicon;
    if (!read_records(tables.at("quests"), "quests", table, error)) return false;
    std::map<std::string, const Json*> rows;
    for (auto& r : table["records"].items) rows[r["id"].str()] = &r;

    if (!JsonReader::parse(tables.at("lexicon"), lexicon) || lexicon["tokens"].kind != Json::Object) { error = "JSON invalide : lexicon"; return false; }
    for (auto& t : lexicon["tokens"].fields) {
        if (t.second.kind != Json::String) { error = "lexicon : " + t.first + " mal formé"; return false; }
        next.tokens_[t.first] = t.second.str();
    }

    std::map<std::string, const std::string*> files;  // Python trie les noms de fichiers avec leur extension
    for (auto& t : tables) if (t.first.compare(0, kPrefix, kScripts) == 0) files[t.first.substr(kPrefix) + ".json"] = &t.second;
    if (files.empty()) { error = "Table absente : quest_scripts"; return false; }
    for (auto& file : files) {
        Json chapter;
        if (!read_records(*file.second, file.first, chapter, error)) return false;
        for (auto& script : chapter["records"].items) {
            const std::string& id = script["id"].str();
            if (next.index_.count(id)) { error = id + " : présent dans deux chapitres"; return false; }
            if (script["chapter"].str() + ".json" != file.first) { error = id + " : chapitre différent du fichier " + file.first; return false; }
            StoryQuest quest;
            quest.id = id;
            if (!read_script(script, quest, error)) return false;
            auto row = rows.find(id);
            if (row == rows.end()) { error = id + " : absent de quests"; return false; }
            if (!read_row(*row->second, quest, error)) return false;
            for (auto& s : quest.steps) {
                auto open = s.when.keys.find("undecided");
                if (open != s.when.keys.end()) append(quest.polls, open->second);
            }
            next.index_[id] = next.quests_.size();
            next.quests_.push_back(std::move(quest));
        }
    }
    for (auto& q : next.quests_)
        for (auto& other : next.quests_)
            if (q.when.any && &q != &other && q.opens_week == other.opens_week && same_sort(q.when, other.when)) q.rivals.push_back(other.id);
    *this = std::move(next);
    return true;
}

bool StoryBook::matches(const StoryWhen& when, const StoryState& state, const StoryWorld& world) {
    if (!when.any) return true;
    for (auto& condition : when.keys) {
        const std::string& key = condition.first;
        const std::vector<std::string>& values = condition.second;
        auto flagged = [&] { return std::any_of(values.begin(), values.end(), [&](const std::string& v) { return state.flags.count(v) > 0; }); };
        bool pass = false;
        if (key == "voie") pass = lists(values, state.voie);
        else if (key == "lean") pass = lists(values, state.lean);
        else if (key == "outcome") pass = std::any_of(world.outcomes.begin(), world.outcomes.end(), [&](const std::pair<const std::string, std::string>& o) { return lists(values, o.second); });
        else if (key == "not_outcome") pass = std::none_of(world.outcomes.begin(), world.outcomes.end(), [&](const std::pair<const std::string, std::string>& o) { return lists(values, o.second); });
        else if (key == "undecided") pass = std::none_of(values.begin(), values.end(), [&](const std::string& v) { return world.outcomes.count(v) > 0; });
        else if (key == "flag") pass = flagged();
        else if (key == "not_flag") pass = !flagged();
        if (!pass) return false;
    }
    return true;
}

const StoryQuest* StoryBook::quest(const std::string& id) const {
    auto it = index_.find(id);
    return it == index_.end() ? nullptr : &quests_[it->second];
}

const char* StoryBook::refusal(const StoryState& state, const std::string& id, const StoryWorld& world) const {
    const StoryQuest* q = quest(id);
    if (!q) return "Quête inconnue";
    if (state.done.count(id)) return "Quête déjà terminée";
    if (state.active.count(id)) return "Quête déjà commencée";
    for (auto& need : q->needs) if (!state.done.count(need)) return "Étape précédente manquante";
    if (state.level < q->min_level) return "Niveau insuffisant";
    if (q->opens_week > world.week) return "Quête pas encore ouverte";
    for (auto& choice : q->requires_choice) if (!world.outcomes.count(choice)) return "Le serveur n'a pas encore tranché";
    return matches(q->when, state, world) ? nullptr : "Cette quête suit un autre choix";
}

const StoryStep* StoryBook::step(const StoryState& state, const std::string& id) const {
    auto running = state.active.find(id);
    const StoryQuest* q = running == state.active.end() ? nullptr : quest(id);
    return q ? step_named(*q, running->second.step) : nullptr;
}

std::vector<const StoryLine*> StoryBook::lines(const StoryState& state, const std::string& id, const StoryWorld& world) const {
    std::vector<const StoryLine*> out;
    if (const StoryStep* here = step(state, id)) for (auto& x : here->dialogue) if (matches(x.when, state, world)) out.push_back(&x);
    return out;
}

std::vector<const StoryOption*> StoryBook::options(const StoryState& state, const std::string& id, const StoryWorld& world) const {
    std::vector<const StoryOption*> out;
    if (const StoryStep* here = step(state, id)) for (auto& o : here->options) if (matches(o.when, state, world)) out.push_back(&o);
    return out;
}

// Une quête finie peut se réécrire selon ce qui s'est passé depuis.
std::string StoryBook::summary(const StoryState& state, const std::string& id, const StoryWorld& world) const {
    const StoryQuest* q = quest(id);
    if (!q) return std::string();
    if (state.done.count(id)) for (auto& note : q->summary_after) if (matches(note.when, state, world)) return note.text;
    return q->summary;
}

bool StoryBook::paid(const StoryState& state, const StoryQuest& q) {
    return std::none_of(q.rivals.begin(), q.rivals.end(), [&](const std::string& other) { return state.done.count(other) > 0; });
}

bool StoryBook::chronicle(const StoryQuest& q, const StoryWorld& world) {
    return std::any_of(q.polls.begin(), q.polls.end(), [&](const std::string& choice) { return world.outcomes.count(choice) > 0; });
}

bool StoryBook::start(StoryState& state, const std::string& id, const StoryWorld& world, std::string& error) const {
    if (const char* why = refusal(state, id, world)) { error = why; return false; }
    go_to(state, *quest(id), 0, world);
    return true;
}

// Les textes reçus peuvent venir de `state` lui-même : ne plus les lire après la première écriture.
bool StoryBook::report(StoryState& state, const std::string& id, const std::string& step_id, const std::string& option_id, const StoryWorld& world, int count, int party,
                       std::string& error) const {
    auto refuse = [&error](const char* why) { error = why; return false; };
    auto running = state.active.find(id);
    if (running == state.active.end()) return refuse("Quête non commencée");
    const StoryQuest* q = quest(id);
    const StoryStep* here = q ? step_named(*q, running->second.step) : nullptr;
    if (!here) return refuse("Étape inconnue : les données ont changé");  // Python lève une erreur interne
    if (paused(*q, state)) return refuse(kPaused);
    if (here->id != step_id) return refuse("Étape déjà franchie ou pas encore atteinte");
    if (!matches(here->when, state, world)) return refuse("Étape refermée : le monde a changé");
    if (count != running->second.count) return refuse("Action déjà comptée ou pas encore attendue");
    if (lists(kTogether, here->kind) && party < q->group_min) return refuse("Équipe trop petite");
    if (!here->options.empty()) {
        const StoryOption* chosen = nullptr;
        for (auto& o : here->options) if (o.id == option_id && matches(o.when, state, world)) { chosen = &o; break; }
        if (!chosen) return refuse("Choix indisponible");
        if (!chosen->lean.empty() && !lists(kLeans, chosen->lean)) return refuse(kUnknownSelf);
        state.flags.insert(chosen->sets.begin(), chosen->sets.end());
        if (!chosen->lean.empty()) state.lean = chosen->lean;
        if (paid(state, *q) && !chronicle(*q, world)) add_world(state.contributions, chosen->world);
    } else if (!option_id.empty()) {
        return refuse("Cette étape n'attend aucun choix");
    }
    StoryProgress& progress = running->second;
    if (int64_t(progress.count) + 1 < here->count) ++progress.count;
    else go_to(state, *q, size_t(here - q->steps.data()) + 1, world);
    refresh(state, world);
    return true;
}

bool StoryBook::change_voie(StoryState& state, const std::string& voie, const StoryWorld& world, std::string& error) const {
    if (!lists(kVoies, voie)) { error = kUnknownSelf; return false; }
    state.voie = voie;
    refresh(state, world);
    return true;
}

// On repart du début de la suite d'étapes qui posent la même sorte de condition : qui passe de Yin à Kwang joue
// les étapes de Kwang depuis la première. Sans cette règle, un joueur resterait bloqué sur une étape qu'il ne voit plus.
void StoryBook::refresh(StoryState& state, const StoryWorld& world) const {
    for (auto running = state.active.begin(); running != state.active.end();) {
        const StoryQuest* q = quest(running->first);
        const StoryStep* here = q ? step_named(*q, running->second.step) : nullptr;
        if (!here || matches(here->when, state, world)) { ++running; continue; }
        size_t at = size_t(here - q->steps.data());
        while (at && same_sort(q->steps[at - 1].when, here->when)) --at;
        go_to(state, *q, at, world);
        running = state.active.begin();  // finir une quête pose des marques, qui peuvent refermer une étape déjà vue
    }
}

void StoryBook::go_to(StoryState& state, const StoryQuest& q, size_t at, const StoryWorld& world) const {
    for (; at < q.steps.size(); ++at) {
        if (!matches(q.steps[at].when, state, world)) continue;
        state.active[q.id] = {q.steps[at].id, 0};
        return;
    }
    const bool pays = paid(state, q);
    if (pays) {
        append(state.items, q.reward_items);
        for (auto& v : q.reward_variants) if (matches(v.when, state, world)) append(state.items, v.items);
        state.gold = capped_sum(state.gold, q.reward_gold);
    }
    state.active.erase(q.id);
    state.done.insert(q.id);
    state.flags.insert(q.sets.begin(), q.sets.end());
    if (pays && !chronicle(q, world)) add_world(state.contributions, q.world);
}

StoryRow StoryBook::row(const StoryQuest& q, const StoryState& state, const StoryWorld& world) const {
    StoryRow r;
    r.quest_id = q.id;
    r.title = fill_tokens(q.title);
    r.chapter = q.chapter;
    r.journal = q.journal;
    r.text = fill_tokens(summary(state, q.id, world));
    r.zone = q.zone;
    r.npc = q.npc;
    // L'état ne garde ni le trajet, ni la voie et la conviction d'alors, ni l'ordre des quêtes finies : ce qui en dépendait ne se devine pas après coup.
    const bool done = state.done.count(q.id), pays = paid(state, q);
    if (pays) {
        r.reward_items = q.reward_items;
        r.reward_gold = q.reward_gold;
        for (auto& v : q.reward_variants) if (!(done && v.when.keys.count("voie")) && matches(v.when, state, world)) append(r.bonus_items, v.items);
    }

    size_t reached = 0;
    auto running = state.active.find(q.id);
    if (done) {
        r.status = StoryStatus::Done;
        reached = q.steps.size();
    } else if (running != state.active.end()) {
        r.status = paused(q, state) ? StoryStatus::Paused : StoryStatus::Active;
        if (r.status == StoryStatus::Paused) r.reason = kPaused;
        if (const StoryStep* here = step_named(q, running->second.step)) {
            reached = size_t(here - q.steps.data());
            r.step = here->id;
            r.objective = fill_tokens(here->objective);
            r.count = running->second.count;
            r.total = here->count;
            r.zone = here->zone;
            r.npc = here->npc;
            r.risk_notice = here->risk_notice;
        }
    } else if (const char* why = refusal(state, q.id, world)) {
        r.reason = why;
    } else {
        r.status = StoryStatus::Open;
    }
    if (!pays && (r.status == StoryStatus::Open || r.status == StoryStatus::Active)) r.reason = kStoryOnly;
    for (size_t i = 0; i < reached; ++i) {
        const StoryStep& s = q.steps[i];
        if (!s.journal_hidden && !s.when.keys.count("voie") && !s.when.keys.count("lean") && matches(s.when, state, world)) r.passed.push_back(fill_tokens(s.objective));
    }
    return r;
}

std::vector<StoryRow> StoryBook::journal(const StoryState& state, const StoryWorld& world) const {
    std::vector<StoryRow> out;
    out.reserve(quests_.size());
    for (auto& q : quests_) out.push_back(row(q, state, world));
    return out;
}

std::string StoryBook::fill_tokens(const std::string& text) const {
    std::string out;
    size_t from = 0;
    for (size_t open = text.find('{'); open != std::string::npos; open = text.find('{', from)) {
        size_t close = text.find('}', open);
        if (close == std::string::npos) break;
        auto token = tokens_.find(text.substr(open + 1, close - open - 1));
        const bool known = token != tokens_.end();
        out.append(text, from, open - from);
        out += known ? token->second : "{";
        from = known ? close + 1 : open + 1;
    }
    return out.append(text, from, std::string::npos);
}

// Un compte s'écrit d'une seule façon : deux écritures du même nom ne font jamais deux voix.
static bool account(const std::string& who) {
    return !who.empty() && who.size() <= 64
        && std::all_of(who.begin(), who.end(), [](char c) { return (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_' || c == '-'; });
}

// Un compte vaut une voix. Sa préparation est plafonnée et ne sert qu'à savoir si la ville était prête,
// jamais à peser plus lourd dans le vote. Un compte qui n'a rien préparé ne change rien.
bool resolve_choice(const Json& choice, const std::vector<Ballot>& ballots, int64_t expected, Verdict& out, std::string& error) {
    constexpr int64_t kCrowd = 1000000000;  // au-delà, le nombre d'habitants est une erreur et non une foule
    struct Fields { int cap = 0, target = 0, percent = 0, turnout = 0; std::string empty, unready, tie; } c;
    StoryFields f(choice, "Choix du serveur", {}, error);
    f.number("contribution_cap", c.cap);
    f.number("target_per_participant", c.target);
    f.number("readiness_percent", c.percent);
    f.number("turnout_percent", c.turnout);
    f.text("empty_outcome", c.empty);
    f.text("unready_outcome", c.unready);
    f.text("tie_outcome", c.tie);
    std::map<std::string, std::string> known;  // option vers issue
    if (const Json* options = f.get("options", Json::Array, true)) {
        for (auto& o : options->items) {
            StoryFields option(o, "Choix du serveur", {}, error);
            std::string id, outcome;
            option.name("id", id);
            option.text("outcome", outcome);
            if (!option.ok) return false;
            known[id] = outcome;
        }
    }
    if (!f.ok) return false;
    if (expected < 0 || expected > kCrowd) { error = "Population invalide"; return false; }

    Verdict v;
    for (auto& o : known) v.votes[o.first] = 0;
    std::set<std::string> seen;
    for (auto& b : ballots) {
        if (!account(b.who)) { error = "Compte invalide"; return false; }
        if (seen.count(b.who)) { error = "Compte en double"; return false; }
        if (b.voted && !known.count(b.option)) { error = "Option inconnue"; return false; }
        if (b.points < 0) { error = "Préparation invalide"; return false; }
        seen.insert(b.who);
        if (b.points == 0) continue;
        ++v.participants;
        v.prepared += std::min<int64_t>(b.points, c.cap);
        if (b.voted) ++v.votes[b.option];
    }
    v.target = std::max<int64_t>(1, (expected * c.turnout + 99) / 100) * c.target;
    int64_t best = 0;
    size_t winners = 0;
    for (auto& n : v.votes) {
        if (n.second > best) { best = n.second; winners = 0; v.outcome = known[n.first]; }
        if (n.second == best) ++winners;
    }
    if (v.participants == 0) { v.reason = "empty"; v.outcome = c.empty; }
    else if (v.prepared * 100 < v.target * c.percent) { v.reason = "unready"; v.outcome = c.unready; }
    else if (best == 0 || winners > 1) { v.reason = "tie"; v.outcome = c.tie; }
    else v.reason = "majority";
    out = v;
    return true;
}

}  // namespace aelyra
