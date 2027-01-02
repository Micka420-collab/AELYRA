// Vérifie que le portage C++ rejoue les traces du moteur Python.
//   story_test <design/data> <tests/story/traces.json>
#include <chrono>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iterator>
#include <limits>

#include "story.h"

using namespace aelyra;
using Tables = std::map<std::string, std::string>;

static std::string slurp(const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
}

static int failures = 0;
static bool expect(bool ok, const std::string& what) {
    if (!ok && ++failures <= 20) std::printf("ECHEC %s\n", what.c_str());
    return ok;
}

static Tables read_tables(const std::string& data) {
    Tables tables;
    for (const char* n : {"quests", "lexicon", "server_choices"}) tables[n] = slurp(data + "/" + n + ".json");
    std::error_code none;
    for (std::filesystem::directory_iterator it(data + "/quest_scripts", none), end; !none && it != end; it.increment(none))
        if (it->path().extension() == ".json") tables["quest_scripts/" + it->path().stem().string()] = slurp(it->path().string());
    return tables;
}

// --- Mêmes chaînes que write_state, write_view et write_rows dans tools/story/traces.py.

template <class List, class Write>
static std::string join(const List& list, const char* gap, Write write) {
    std::string out;
    bool first = true;
    for (auto& x : list) { if (!first) out += gap; first = false; out += write(x); }
    return out;
}
static std::string same(const std::string& s) { return s; }

static std::string write_state(const StoryState& s) {
    return s.voie + "|" + s.lean + "|" + std::to_string(s.level) + "|" + std::to_string(s.gold) + "|" + join(s.flags, ",", same) + "|" + join(s.done, ",", same) + "|"
        + join(s.active, ",", [](const auto& a) { return a.first + ":" + a.second.step + ":" + std::to_string(a.second.count); }) + "|"
        + join(s.contributions, ",", [](const auto& c) { return c.first + "=" + std::to_string(c.second); }) + "|" + join(s.items, ",", same);
}

static std::string rank(const StoryBook& book, const StoryQuest& q, const std::string& text) {
    if (text == book.fill_tokens(q.summary)) return "0";
    for (size_t i = 0; i < q.summary_after.size(); ++i) if (text == book.fill_tokens(q.summary_after[i].text)) return std::to_string(i + 1);
    return "?";
}

static std::string write_view(const StoryBook& book, const StoryState& s, const std::string& id, const StoryWorld& world) {
    const StoryQuest* q = book.quest(id);
    if (!q) return "";
    std::string out = rank(book, *q, book.fill_tokens(book.summary(s, id, world)));
    const StoryStep* here = book.step(s, id);
    if (!here) return out;
    return out + "/" + here->id + "/" + join(book.lines(s, id, world), ",", [](const StoryLine* x) { return x->id; }) + "/"
        + join(book.options(s, id, world), ",", [](const StoryOption* o) { return o->id; });
}

static std::string write_rows(const StoryBook& book, const StoryState& s, const StoryWorld& world) {
    static const char* const status[] = {"done", "active", "open", "paused", "refused"};
    return join(book.journal(s, world), "\n", [&](const StoryRow& r) {
        const StoryQuest& q = *book.quest(r.quest_id);
        auto goal = [&](const std::string& text) {
            size_t i = 0;
            while (i < q.steps.size() && book.fill_tokens(q.steps[i].objective) != text) ++i;
            return std::to_string(i);
        };
        return r.quest_id + "/" + status[int(r.status)] + "/" + r.reason + "/" + rank(book, q, r.text) + "/" + join(r.passed, ",", goal) + "/" + r.step + "/"
            + std::to_string(r.count) + ":" + std::to_string(r.total) + "/" + r.zone + "/" + r.npc + "/" + (r.risk_notice ? "1" : "0") + "/"
            + join(r.reward_items, ",", same) + "/" + std::to_string(r.reward_gold) + "/" + join(r.bonus_items, ",", same);
    });
}

static std::string digest(const std::string& text) {  // zlib.crc32
    uint32_t crc = 0xFFFFFFFFu;
    for (char c : text) {
        crc ^= uint8_t(c);
        for (int i = 0; i < 8; ++i) crc = crc >> 1 ^ (crc & 1 ? 0xEDB88320u : 0);
    }
    char out[9];
    std::snprintf(out, sizeof out, "%08x", unsigned(~crc));
    return out;
}

static StoryState read_state(const Json& j) {
    StoryState s;
    s.voie = j["voie"].str();
    s.lean = j["lean"].str();
    s.level = int(j["level"].num());
    s.gold = int64_t(j["gold"].num());
    for (auto& f : j["flags"].items) s.flags.insert(f.str());
    for (auto& d : j["done"].items) s.done.insert(d.str());
    for (auto& a : j["active"].fields) s.active[a.first] = {a.second.items[0].str(), int(a.second.items[1].num())};
    for (auto& c : j["contributions"].fields) s.contributions[c.first] = int64_t(c.second.num());
    for (auto& i : j["items"].items) s.items.push_back(i.str());
    return s;
}

static size_t replay(const StoryBook& book, const Json& trace) {
    StoryState state = read_state(trace["state"]);
    StoryWorld world;
    size_t n = 0;
    for (auto& entry : trace["log"].items) {
        const auto& a = entry.items;
        const std::string op = a[0].str(), before = write_state(state);
        std::string error, seen, where = trace["id"].str() + " n° " + std::to_string(++n) + " " + op;
        for (size_t i = 1; i + 1 < a.size(); ++i) where += " " + (a[i].kind == Json::Number ? std::to_string(int(a[i].num())) : a[i].str());
        bool ok = true;
        if (op == "start") ok = book.start(state, a[1].str(), world, error);
        else if (op == "report") ok = book.report(state, a[1].str(), a[2].str(), a[3].str(), world, int(a[4].num()), int(a[5].num()), error);
        else if (op == "refresh") book.refresh(state, world);
        else if (op == "voie") ok = book.change_voie(state, a[1].str(), world, error);
        else if (op == "level") state.level = int(a[1].num());
        else if (op == "world") {
            world = StoryWorld{int(a[1].num()), {}};
            for (auto& o : a[2].fields) world.outcomes[o.first] = o.second.str();
        } else if (op != "journal") { expect(false, where + " : commande inconnue"); return n; }
        if (op == "world" || op == "journal" || op == "refresh") seen = write_rows(book, state, world);
        else if (op == "start" || op == "report") seen = write_view(book, state, a[1].str(), world);
        const std::string full = write_state(state) + "\n" + seen, got = ok ? digest(full) : "!" + error;
        if (!ok) expect(write_state(state) == before, where + " : état modifié malgré le refus");
        if (!expect(got == a.back().str(), where + " : attendu " + a.back().str() + ", obtenu " + got + "\n" + full)) return n;
    }
    expect(write_state(state) == trace["end"].str(), trace["id"].str() + " : état final " + write_state(state));
    return n;
}

static void votes(const Json& table, const Json& cases) {
    int n = 0;
    for (auto& v : cases.items) {
        const Json* choice = nullptr;
        for (auto& c : table["records"].items) if (c["id"].str() == v["choice"].str()) choice = &c;
        std::vector<Ballot> ballots;
        for (auto& b : v["ballots"].items) ballots.push_back({b.items[0].str(), b.items[1].str(), b.items[1].kind == Json::String, int64_t(b.items[2].num())});
        const Json& want = v["expect"];
        const std::string where = "vote " + std::to_string(++n);
        Verdict got;
        std::string error;
        if (!expect(choice != nullptr, where + " : choix inconnu")) continue;
        if (!resolve_choice(*choice, ballots, int64_t(v["expected"].num()), got, error)) { expect("!" + error == want.str(), where + " : " + error); continue; }
        bool same_votes = got.votes.size() == want["votes"].fields.size();
        for (auto& o : want["votes"].fields) same_votes = same_votes && got.votes.count(o.first) && got.votes[o.first] == int64_t(o.second.num());
        expect(want.kind == Json::Object && same_votes && got.outcome == want["outcome"].str() && got.reason == want["reason"].str() && got.prepared == int64_t(want["prepared"].num())
               && got.target == int64_t(want["target"].num()) && got.participants == int64_t(want["participants"].num()), where + " : " + got.reason + " " + got.outcome);
    }
}

// --- Ce que Python ne peut pas montrer : états abîmés, données tronquées, types faux.

static const char kQuests[] = R"({"schema_version":1,"records":[
{"id":"q_a","title":"Le {titan} dort","zone_id":"quai","npc_id":"alva","requires":[],"min_level":1,"group_min":1,"kind":"talk","objective":"Parler","reward_items":["fil"],"reward_gold":3,"mandatory":true,"repeatable":false,"special_reward":null}]})";
static const char kLexicon[] = R"({"tokens":{"titan":"Titan","titans":"Titans"}})";
static const char kChapter[] = R"({"schema_version":1,"records":[{"id":"q_a","journal":"main","chapter":"ch1","opens_week":1,"summary":"Un {titan}, des {titans}, {rien}.","fallback":"f","failure":"f",
"world":{"lien":2},"sets":["vu"],"reward_variants":[{"when":{"flag":["oui"]},"items":["perle"]}],"steps":[
{"id":"s1","kind":"talk","zone_id":"quai","objective":"Voir le {titan}","dialogue":[{"id":"l1","speaker":"alva","text":"Pas encore.","when":{"undecided":["tempete"]}},{"id":"l2","speaker":"alva","text":"C'est fait.","when":{"outcome":["calme"]}}]},
{"id":"s2","kind":"choice","zone_id":"phare","npc_id":"tovan","objective":"Choisir","risk_notice":true,"options":[{"id":"o1","label":"Oui","sets":["oui"],"lean":"unbound","world":{"lien":5},"reply":[]},{"id":"o2","label":"Non","when":{"not_flag":["vu"]},"reply":[]}]},
{"id":"s3","kind":"talk","zone_id":"quai","objective":"Rentrer","journal_hidden":true}]}]})";

static Tables small() { return {{"quests", kQuests}, {"lexicon", kLexicon}, {"quest_scripts/ch1", kChapter}}; }
static std::string swapped(std::string text, const std::string& from, const std::string& to) {
    size_t at = text.find(from);
    expect(at != std::string::npos, "motif absent : " + from);
    return at == std::string::npos ? text : text.replace(at, from.size(), to);
}

// Joue tout ce qui est jouable sans rien supposer : ne doit ni planter ni boucler.
static void wander(const StoryBook& book) {
    StoryWorld world{52, {{"tempete", "calme"}}};
    StoryState state;
    std::string error;
    for (auto& q : book.quests()) {
        state.level = std::numeric_limits<int>::max();
        book.start(state, q.id, world, error);
        for (int guard = 0; guard < 50; ++guard) {
            const StoryStep* here = book.step(state, q.id);
            if (!here) break;
            auto options = book.options(state, q.id, world);
            if (!book.report(state, q.id, here->id, options.empty() ? "" : options[0]->id, world, state.active[q.id].count, q.group_min, error)) break;
        }
    }
    book.change_voie(state, "Yin", world, error);
    write_rows(book, state, world);
}

static void bad_data(const Json& cases, const Tables& real) {
    int n = 0;
    for (auto& c : cases.items) {
        Tables tables = {{"quests", kQuests}, {"lexicon", kLexicon}};
        for (auto& f : c["files"].fields) tables["quest_scripts/" + f.first] = f.second.str();
        StoryBook book;
        std::string error;
        bool ok = book.load(tables, error);
        expect(ok == c["error"].str().empty() && error == c["error"].str(), "données " + std::to_string(n++) + " : attendu « " + c["error"].str() + " », obtenu « " + error + " »");
    }

    StoryBook book;
    std::string error;
    expect(book.load(small(), error), error);
    auto refuse = [&](const std::string& table, const std::string& from, const std::string& to, const std::string& want) {
        Tables tables = small();
        tables[table] = swapped(tables[table], from, to);
        expect(!book.load(tables, error) && error == want, "données : attendu « " + want + " », obtenu « " + error + " »");
        expect(book.quests().size() == 1, "un chargement raté efface le précédent");
    };
    const std::string ch = "quest_scripts/ch1";
    refuse(ch, "\"opens_week\":1", "\"opens_week\":1.5", "q_a : opens_week mal formé");
    refuse(ch, "\"opens_week\":1", "\"opens_week\":1e99", "q_a : opens_week mal formé");
    refuse(ch, "\"undecided\"", "\"lune\"", "q_a.s1.l1 : Condition inconnue : ['lune']");
    refuse(ch, "[\"tempete\"]", "\"tempete\"", "q_a.s1.l1 : condition mal formée");
    refuse(ch, "{\"lien\":5}", "{\"lien\":\"5\"}", "q_a.s2.o1 : world mal formé");
    refuse(ch, "\"id\":\"o2\"", "\"id\":\"\"", "q_a.s2. : id vide");
    refuse(ch, "\"journal\":\"main\"", "\"journal\":\"main\",\"journal\":\"side\"", "q_a : clé en double ['journal']");
    refuse(ch, "\"steps\":[", "\"steps\":[7,", "q_a.steps : objet attendu");
    refuse("quests", "\"requires\":[],", "", "quests.q_a : requires manquant");
    refuse("quests", "\"id\":\"q_a\"", "\"id\":\"q_b\"", "q_a : absent de quests");
    refuse("quests", "\"id\":\"q_a\"", "\"id\":null", "quests : id manquant");
    refuse("lexicon", "\"Titans\"", "7", "lexicon : titans mal formé");
    for (const char* gone : {"quests", "lexicon", "quest_scripts/ch1"}) {
        Tables tables = small();
        tables.erase(gone);
        expect(!book.load(tables, error) && error.find("Table absente : ") == 0, std::string("table absente acceptée : ") + gone);
    }

    for (auto& t : real) {  // chaque fichier réel, coupé à quinze endroits
        if (t.first == "server_choices") continue;
        for (size_t i = 0; i < 15; ++i) {
            Tables tables = real;
            tables[t.first] = t.second.substr(0, (t.second.size() - 2) * i / 14);
            expect(!book.load(tables, error) && book.quests().size() == 1, t.first + " tronqué accepté");
        }
    }
    int read = 0;
    for (auto& t : small()) {  // chaque octet remplacé : refus ou lecture, jamais de plantage
        for (size_t at = 0; at < t.second.size(); ++at) {
            for (char c : {'"', '{', ']', ',', '0', '-', 'x', '\\', '\0'}) {
                Tables tables = small();
                tables[t.first][at] = c;
                StoryBook odd;
                if (odd.load(tables, error)) { ++read; wander(odd); }
            }
        }
    }
    if (!failures) std::printf("OK données invalides, %d variantes d'un octet encore lisibles et jouées\n", read);
}

static void hard_states() {
    StoryBook book;
    std::string error;
    expect(book.load(small(), error), error);
    expect(book.fill_tokens("{titan}{titans}{rien}{ {titan") == "TitanTitans{rien}{ {titan", "jetons : " + book.fill_tokens("{titan}{titans}{rien}{ {titan"));

    StoryWorld open, decided{52, {{"tempete", "calme"}}}, other{52, {{"autre", "calme"}}};
    StoryState s;
    s.voie = "Yin";
    expect(book.start(s, "q_a", open, error), error);
    auto heard = [&](const StoryWorld& w) { return join(book.lines(s, "q_a", w), ",", [](const StoryLine* x) { return x->id; }); };
    expect(heard(open) == "l1" && heard(decided) == "l2" && heard(other) == "l1,l2", "undecided lit les choix, outcome lit les issues");

    StoryRow r = book.journal(s, open)[0];
    expect(r.title == "Le Titan dort" && r.text == "Un Titan, des Titans, {rien}." && r.objective == "Voir le Titan" && r.passed.empty() && r.status == StoryStatus::Active, "ligne du journal");
    // Les textes de la commande peuvent être ceux de l'état : la quête finie efface sa propre clé.
    auto own = [&](const char* option) { auto& a = *s.active.begin(); return book.report(s, a.first, a.second.step, option, open, a.second.count, 1, error); };
    expect(own("") && own("o1"), error);
    r = book.journal(s, open)[0];
    expect(r.passed == std::vector<std::string>({"Voir le Titan", "Choisir"}) && r.bonus_items == std::vector<std::string>{"perle"} && s.lean == "unbound", "étapes franchies");
    s.gold = s.contributions["lien"] = std::numeric_limits<int64_t>::max() - 1;
    expect(own("") && s.done.count("q_a") && s.active.empty(), "dernière étape");
    expect(s.gold == std::numeric_limits<int64_t>::max() && s.contributions["lien"] == s.gold, "débordement");
    expect(book.journal(s, open)[0].passed.size() == 2, "une étape cachée ne se montre pas");

    // Données changées depuis la dernière partie : quête ou étape disparue.
    StoryState lost;
    lost.voie = "Kwang";
    lost.active["q_a"] = {"s9", std::numeric_limits<int>::max()};
    lost.active["q_perdue"] = {"s1", 0};
    const std::string before = write_state(lost);
    for (const char* q : {"q_a", "q_perdue"}) {
        expect(!book.step(lost, q) && book.lines(lost, q, open).empty() && book.options(lost, q, open).empty(), "étape disparue");
        expect(!book.report(lost, q, "s9", "", open, lost.active[q].count, 1, error) && error == "Étape inconnue : les données ont changé", error);
    }
    expect(write_state(lost) == before && book.change_voie(lost, "Yin", open, error) && lost.active.size() == 2, "changement de voie avec une étape disparue");
    r = book.journal(lost, open)[0];
    expect(r.status == StoryStatus::Active && r.step.empty() && r.passed.empty() && r.zone == "quai", "journal avec une étape disparue");
    book.refresh(lost, decided);
    expect(lost.active.size() == 2, "une étape disparue ne se devine pas");
    lost.active["q_a"] = {"s1", std::numeric_limits<int>::max()};
    expect(book.report(lost, "q_a", "s1", "", open, std::numeric_limits<int>::max(), 1, error) && lost.active["q_a"].step == "s2", "compteur démesuré");

    Json choice;
    Verdict v;
    expect(!resolve_choice(choice, {}, 0, v, error), "choix vide accepté");
    const char* lonely = R"({"contribution_cap":5,"target_per_participant":1,"readiness_percent":60,"turnout_percent":25,"empty_outcome":"e","unready_outcome":"u","tie_outcome":"t","options":[{"id":"o","outcome":"m"}]})";
    expect(JsonReader::parse(lonely, choice) && resolve_choice(choice, {{"a", "", false, 5}}, 1, v, error) && v.reason == "tie" && v.outcome == "t", "une abstention n'élit personne");
    if (!failures) std::printf("OK états abîmés\n");
}

int main(int argc, char** argv) {
    if (argc != 3) { std::printf("usage : story_test <design/data> <traces.json>\n"); return 2; }
    const Tables tables = read_tables(argv[1]);
    StoryBook book;
    std::string error;
    if (!book.load(tables, error)) { std::printf("ECHEC %s\n", error.c_str()); return 1; }
    Json file, choices;
    if (!JsonReader::parse(slurp(argv[2]), file) || file["traces"].items.empty()) { std::printf("ECHEC lecture des traces\n"); return 1; }
    if (!JsonReader::parse(tables.at("server_choices"), choices)) { std::printf("ECHEC server_choices\n"); return 1; }

    size_t commands = 0;
    for (auto& t : file["traces"].items) commands += replay(book, t);
    for (auto& tale : file["tales"].items) {
        StoryBook small_book;
        if (!expect(small_book.load({{"quests", tale["quests"].str()}, {"lexicon", kLexicon}, {"quest_scripts/conte", tale["script"].str()}}, error), "histoire miniature : " + error)) continue;
        for (auto& t : tale["traces"].items) commands += replay(small_book, t);
    }
    votes(choices, file["votes"]);
    if (!failures) std::printf("OK %zu quêtes, %zu traces, %zu histoires miniatures, %zu commandes, %zu votes\n", book.quests().size(), file["traces"].items.size(),
                               file["tales"].items.size(), commands, file["votes"].items.size());
    bad_data(file["broken"], tables);
    hard_states();

    auto measure = [](int times, const std::function<void()>& work) {
        auto from = std::chrono::steady_clock::now();
        for (int i = 0; i < times; ++i) work();
        return std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - from).count() / times;
    };
    const StoryState late = read_state(file["traces"].items.back()["state"]);
    size_t rows = 0;
    double load = measure(20, [&] { StoryBook again; again.load(tables, error); });
    double journal = measure(200, [&] { rows += book.journal(late, StoryWorld()).size(); });
    std::printf("load() %.2f ms, journal() %.3f ms pour %zu quêtes\n", load, journal, rows / 200);
    if (failures) { std::printf("%d échec(s)\n", failures); return 1; }
    return 0;
}
