// L'atelier : où l'on travaille, ce que l'on paie, ce que l'on reçoit. Une règle, un essai ; puis des données abîmées, et une
// partie au hasard où rien ne doit se créer ni se perdre. trace_test compare en plus chaque réponse à la version Python.
//   craft_test <design/data>
#include <algorithm>

#include "zone/table_test.h"

using Args = std::vector<std::string>;
using Bag = std::map<std::string, int64_t>;
using Tables = std::map<std::string, std::string>;

static std::string num(int64_t n) { return std::to_string(n); }
static StoryProgress step(const char* id) { return {id, 0}; }

struct Town { const char *zone, *npc; };
static const Town kTowns[] = {{"orea_quay", "celeste"}, {"ostrelle", "anatole"}, {"vesperine", "aurele"}, {"cindre", "brune"}, {"aumelin", "suzon"}};  // une trempe chacune, dans l'ordre
static const char *kNoBench = "Il te faut un établi", *kNobody = "Parle d’abord à quelqu’un", *kNoWork = "Tu n’as aucun ouvrage en cours";

// Un quai où tout est à portée : l'établi et la personne qui trempe de chaque ville. Seule compte la ville de l'objet, pas celle où l'on est.
struct Quay : Table {
    Id me = 0;

    explicit Quay(const Library& lib, int level = 24, int trade = 5, uint32_t seed = 1) : Table(lib, seed, {}, nullptr) {
        for (auto& town : kTowns) {
            put(*this, thing((std::string("etabli_") + town.zone).c_str(), "bench", town.zone, {}));
            put(*this, thing(town.npc, "npc", town.zone, {}, {}, town.npc));
        }
        me = join("lune", "axe", "Kwang", {}, true, level);
        skill(trade);
        purse(0);
    }
    Record& record() { return RealmProbe::record(realm, "lune"); }
    Work& work() { return record().craft.work; }
    void skill(int level) { for (auto& t : realm.library.crafts.trades()) record().craft.made[t.first] = 5 * (level - 1) * (level - 1); }
    void purse(int64_t want) {
        std::string e;
        check(realm.ledger.apply({{"c:lune", "", "", gold("lune"), "test"}, {"", "c:lune", "", want, "test"}}, e), e);
    }
    void supply(const std::string& recipe, int64_t count) { for (auto& i : realm.library.crafts.recipe(recipe)->inputs) give(*this, "lune", i.first, i.second * count); }
    Bag holds(const char* letter) const { return realm.ledger.content(std::string(letter) + ":lune"); }
    // Tout ce qu'un refus doit laisser intact, dés compris.
    std::string all() {
        const Craft& c = record().craft;
        std::string out = num(gold("lune")) + "/" + num(record().revision) + "/" + num(RealmProbe::loot_dice(realm).state) + "/" + num(c.day) + "/" + num(c.begun);
        for (const char* letter : {"c", "w", "m"}) for (auto& i : holds(letter)) out += "|" + std::string(letter) + ":" + i.first + "*" + num(i.second);
        for (auto* table : {&c.made, &c.fame}) for (auto& m : *table) out += "|" + m.first + "*" + num(m.second);
        const Work& w = c.work;
        return out + "|" + w.recipe + w.mood + w.next + w.last + num(w.count) + "/" + num(w.need) + "/" + num(w.hold) + "/" + num(w.form) + "/" + num(w.care) + (w.sign ? "s" : "") + "|" + num(int64_t(realm.firsts.size()));
    }
    // La limite de demandes par seconde a son propre essai ailleurs.
    Reply ask(const std::string& verb, const Args& args = {}) {
        hero(*this, me).tokens = realm.library.rules.requests_burst;
        const std::string before = all();
        const uint32_t version = record().revision;
        const Reply out = realm.request(me, verb, args);
        if (!out.ok) check(all() == before, verb + " refusé, et pourtant : " + before + " puis " + all());
        else if (verb != "use" && verb != "close") check(record().revision > version, verb + " : sans nouvelle version de la fiche, l'écran du joueur ne bougerait pas");
        return out;
    }
    void open(const char* place) { accepted(ask("use", {place}), std::string("s'approcher de ") + place); }
    Reply at(const char* place, const std::string& verb, const Args& args = {}) { open(place); return ask(verb, args); }
    // Commence un ouvrage et le place à l'instant voulu.
    void start(const std::string& recipe, int64_t count = 1, const char* bench = "etabli_aumelin") {
        supply(recipe, count);
        purse(realm.library.crafts.recipe(recipe)->fee * count);
        record().craft.begun = 0;
        accepted(at(bench, "work.start", {recipe, num(count)}), "commencer " + recipe);
    }
};

// ---------------------------------------------------------------- le lieu

static void place(const Library& lib) {
    chapter = "à sa place";
    Quay q(lib);
    put(q, thing("coffre", "chest", "orea_quay", {}));
    give(q, "lune", "phoenix_saber", 2);
    give(q, "lune", "tide_bath", 1);
    give(q, "lune", "loose_thread", 2);
    q.supply("r_blade", 2);
    q.purse(100);
    const std::vector<std::pair<const char*, Args>> bench = {{"craft.make", {"r_blade", "1"}}, {"forge.undo", {"phoenix_saber", "1"}}, {"work.start", {"r_blade", "1"}}, {"work.play", {"shape"}}, {"work.finish", {}}};
    const auto closed = [&](const char* why, const char* what) { for (auto& b : bench) refused(q.ask(b.first, b.second), why, std::string(b.first) + ", " + what); };
    const Args dip = {"phoenix_saber", "3"};
    closed(kNoBench, "les mains vides");
    refused(q.ask("forge.temper", dip), kNobody, "tremper sans personne");
    q.open("coffre");
    closed(kNoBench, "devant un coffre");
    refused(q.ask("forge.temper", dip), kNobody, "tremper devant un coffre");
    q.open("celeste");
    closed(kNoBench, "en parlant à quelqu'un");
    q.open("etabli_orea_quay");
    refused(q.ask("forge.temper", dip), kNobody, "tremper à l'établi");

    const auto everywhere = [&](const char* why, const char* what) {
        hero(q, q.me).with = "etabli_orea_quay";
        closed(why, what);
        hero(q, q.me).with = "celeste";
        refused(q.ask("forge.temper", dip), why, std::string("tremper, ") + what);
    };
    q.realm.steer(q.me, {lib.rules.kinds.at("bench").radius + lib.rules.slack + 1, 0, 0}, 1, 0, 0, 0);
    everywhere("Trop loin", "en s'éloignant");
    q.realm.steer(q.me, {}, 1, 0, 0, 0);
    hero(q, q.me).fought = q.realm.now();
    everywhere("Impossible en combat", "en plein combat");
    hero(q, q.me).fought = -99;
    raw(q, q.me).busy_until = q.realm.now() + 1;
    everywhere("Impossible en combat", "pendant un geste");
    raw(q, q.me).busy_until = 0;
    raw(q, q.me).alive = false;
    everywhere("Tu es à terre", "à terre");
    raw(q, q.me).alive = true;

    accepted(q.at("celeste", "forge.temper", dip), "tremper, en place");
    accepted(q.at("etabli_orea_quay", "craft.make", {"r_blade", "1"}), "fabriquer, en place");
    accepted(q.ask("forge.undo", {"phoenix_saber", "1"}), "défaire, en place");
    accepted(q.ask("work.start", {"r_blade", "1"}), "commencer, en place");
    accepted(q.ask("work.play", {"rest"}), "un geste, en place");
    accepted(q.ask("work.finish"), "poser, en place");
    q.realm.remove("etabli_orea_quay");
    closed(kNoBench, "l'établi n'est plus là");

    std::set<std::string> shared = {"craft.make", "forge.undo", "forge.temper", "work.start", "work.play", "work.finish"};
    for (auto& v : Realm::verbs()) {
        if (!shared.erase(v.name)) continue;
        for (int n : {v.low - 1, v.high + 1}) if (n >= 0) refused(q.ask(v.name, Args(size_t(n), "r_blade")), "Demande mal formée", std::string(v.name) + " avec " + num(n) + " mots");
    }
    for (auto& missing : shared) check(false, missing + " : le serveur de référence la connaît, la zone non");
}

// Un établi peut porter une étape de quête, comme un coffre.
static void errand(const Library& lib) {
    chapter = "étape à l'établi";
    Table t(lib, 1, {}, nullptr);
    put(t, thing("etabli", "bench", "orea_refuge", {}, {"q_first.chest"}));
    const Id me = t.join("lune");
    story(t, "lune").active["q_first"] = step("chest");
    accepted(t.realm.request(me, "use", {"etabli"}), "ouvrir l'établi");
    const auto& active = story(t, "lune").active;
    check(!active.count("q_first") || active.at("q_first").step != "chest", "l'étape avance");
}

// ---------------------------------------------------------------- fabriquer

// Réussir une recette pour la première fois donne de l'expérience, à l'établi comme après un ouvrage soigné.
static void learned(Quay& q, const std::string& recipe, int level) {
    const Growth& g = q.record().growth;
    const int64_t floor = std::min(q.realm.library.growth.needed(level), q.realm.library.growth.needed(q.realm.library.growth.cap()));
    check(g.deeds.count("recipe:" + recipe) == 1 && (level >= q.realm.library.growth.cap() || g.points > floor), recipe + " : réussie pour la première fois, et rien d'appris (" + num(g.points) + " points)");
}

static void crafting(const Library& lib) {
    chapter = "fabriquer";
    for (auto& row : lib.crafts.recipes()) {
        const CraftBook::Recipe& r = row.second;
        const int level = lib.items.at(r.item).min_level;
        Quay q(lib, std::max(1, level - 1), r.skill);
        q.supply(r.id, 2);
        q.purse(r.fee * 2);
        q.open("etabli_cindre");
        if (level > 1) {
            refused(q.ask("craft.make", {r.id, "1"}), "Niveau insuffisant pour cette recette", r.id + " trop tôt");
            check(q.realm.raise("lune", level, q.error), q.error);
            q.turn();
        }
        int64_t& made = q.record().craft.made[r.trade];
        if (r.skill > 1) {
            --made;
            refused(q.ask("craft.make", {r.id, "1"}), "Ton métier n’est pas assez avancé", r.id + " à une recette près");
            ++made;
        }
        const int64_t before = made;
        refused(q.ask("craft.make", {r.id, "3"}), "Il manque : " + lib.items.at(r.inputs[0].first).name, r.id + ", trois fois avec deux parts");
        accepted(q.ask("craft.make", {r.id, "2"}), r.id);
        check(q.holds("c") == Bag{{r.item, r.qty * 2}} && q.gold("lune") == 0, r.id + " : matières et frais consommés, objets reçus");
        check(made == before + 2, r.id + " : deux recettes de plus au métier");
        q.turn();
        const Note* n = q.last("craft");
        check(n && n->who == q.me && n->what == r.item && n->amount == double(r.qty * 2), r.id + " : annoncée");
        learned(q, r.id, q.realm.record("lune")->level);
        // La refaire n'apprend plus rien.
        const int64_t points = q.record().growth.points;
        q.supply(r.id, 1);
        q.purse(r.fee);
        accepted(q.ask("craft.make", {r.id, "1"}), r.id + ", encore");
        check(q.record().growth.points == points, r.id + " : une première fois ne se vit qu'une fois");
    }
    Quay q(lib);
    q.supply("r_heal", 60);
    q.open("etabli_cindre");
    for (const char* id : {"", "nobody", "R_HEAL", "r_heal ", "heal_draught", "\xff\xfe"}) refused(q.ask("craft.make", {id, "1"}), "Recette inconnue", std::string("recette « ") + id + " »");
    for (const char* n : {"", "0", "-1", "+1", " 1", "1 ", "1.0", "1e1", "0x1", "51", "99999999999999999999", "un"}) refused(q.ask("craft.make", {"r_heal", n}), "Quantité invalide", std::string("quantité « ") + n + " »");
    const int64_t fee = lib.crafts.recipe("r_heal")->fee;
    q.purse(fee * CraftBook::kMost - 1);
    refused(q.ask("craft.make", {"r_heal", num(CraftBook::kMost)}), "Or insuffisant", "une pièce d'or manque");
    give(q, "lune", "heal_draught", 1);
    q.purse(fee * CraftBook::kMost);
    accepted(q.ask("craft.make", {"r_heal", num(CraftBook::kMost)}), "le plus possible d'un coup");
    const std::vector<std::pair<int64_t, int>> levels = {{0, 1}, {4, 1}, {5, 2}, {19, 2}, {20, 3}, {44, 3}, {45, 4}, {79, 4}, {80, 5}, {1000000, 448}};
    for (auto& l : levels) check(CraftBook::skill({{{"forge", l.first}}, {}, {}, 0, 0}, "forge") == l.second && CraftBook::skill({{{"forge", l.first}}, {}, {}, 0, 0}, "cooking") == 1, "niveau de métier à " + num(l.first) + " recettes");
}

// ---------------------------------------------------------------- défaire

static void undoing(const Library& lib) {
    chapter = "défaire";
    const std::pair<const char*, int64_t> rows[] = {{"dawn_blade", 1}, {"phoenix_saber", 2}, {"seam_cleaver", 5}, {"oath_needle", 12}, {"last_turn", 30},   // selon la rareté
                                                    {"dawn_blade_t2", 1 + 2}, {"phoenix_saber_t3", 2 + 5}, {"seam_cleaver_t4", 5 + 9}, {"last_turn_t1", 30 + 1}, {"last_turn_t5", 30 + 15}};  // plus la moitié des fils des trempes
    Quay q(lib);
    q.open("etabli_cindre");
    for (auto& row : rows) {
        const int64_t had = q.bag("lune", CraftBook::kThread);
        give(q, "lune", row.first, 3);
        accepted(q.ask("forge.undo", {row.first, "2"}), row.first);
        check(q.bag("lune", CraftBook::kThread) == had + 2 * row.second && q.bag("lune", row.first) == 1, std::string(row.first) + " : " + num(q.bag("lune", CraftBook::kThread) - had) + " fils pour deux");
        q.turn();
        check(q.last("undo")->what == row.first && q.last("undo")->amount == double(2 * row.second), std::string(row.first) + " : annoncée");
        refused(q.ask("forge.undo", {row.first, "2"}), "Il manque : " + lib.items.at(row.first).name, std::string(row.first) + ", il n'en reste qu'une");
    }
    for (auto& kit : lib.starters) for (auto& piece : kit.second) for (auto& id : {piece.second, piece.second + "_t1"}) {
        give(q, "lune", id, 1);
        refused(q.ask("forge.undo", {id, "1"}), "Elle t’a vu commencer : elle ne se démonte pas", id);
    }
    for (const char* id : {"", "nobody", "ore_fragment", "phoenix_saber_t4", "phoenix_saber_t9", "phoenix_saber_t0", "_t1"}) refused(q.ask("forge.undo", {id, "1"}), "Cette pièce ne se démonte pas", std::string("« ") + id + " »");
    for (const char* n : {"0", "-1", "51", "deux"}) refused(q.ask("forge.undo", {"dawn_blade", n}), "Quantité invalide", std::string("défaire ") + n);
    // Ce que l'on porte n'est pas dans le sac.
    give(q, "lune", "keel_axe", 1);
    accepted(q.ask("equip", {"keel_axe"}), "porter la hache");
    refused(q.ask("forge.undo", {"keel_axe", "1"}), "Il manque : " + lib.items.at("keel_axe").name, "une arme portée");
}

// ---------------------------------------------------------------- tremper

static void tempering(const Library& lib) {
    chapter = "tremper";
    struct Want { const char* component; int64_t threads, beats, gold; };
    const Want wants[] = {{"tide_bath", 2, 0, 1}, {"noon_wax", 3, 0, 3}, {"hold_cord", 5, 1, 5}, {"tight_ember", 8, 2, 8}, {"twin_knot", 12, 3, 12}};  // or : par niveau d'objet
    Quay q(lib);
    put(q, thing("tovan", "npc", "orea_quay", {}, {}, "tovan"));
    const std::string base = "unpaid_watch";  // légendaire, niveau d'objet 19
    give(q, "lune", base, 2);
    std::string item = base;
    for (int tier = 1; tier <= 5; ++tier) {
        const Want& w = wants[tier - 1];
        const int64_t fee = w.gold * 19;
        const std::string next = base + "_t" + num(tier);
        Tempering seen;
        std::string why;
        check(lib.crafts.step(item, seen, why) && seen.item == next && seen.tier == tier && seen.fee == fee && seen.npc == kTowns[tier - 1].npc && seen.last == (tier == 5), item + " : ce que l'on annonce avant de payer");
        const std::vector<Transfer> all = {{"", "c:lune", w.component, 1, "test"}, {"", "c:lune", CraftBook::kThread, w.threads, "test"}, {"", "c:lune", "beat_great", w.beats, "test"}};
        for (size_t missing = 0; missing < (w.beats ? 3u : 2u); ++missing) {  // chaque matière manque à son tour, d'une unité
            check(q.realm.ledger.apply({all[0], all[1]}, why) && (!w.beats || q.realm.ledger.apply({all[2]}, why)), why);
            q.purse(fee);
            check(q.realm.ledger.apply({{"c:lune", "", all[missing].item, 1, "test"}}, why), why);
            refused(q.at(kTowns[tier - 1].npc, "forge.temper", {item, num(fee)}), "Il manque : " + lib.items.at(all[missing].item).name, next + " sans tout");
            for (auto& i : q.holds("c")) if (i.first.compare(0, base.size(), base)) check(q.realm.ledger.apply({{"c:lune", "", i.first, i.second, "test"}}, why), why);
        }
        check(q.realm.ledger.apply({all[0], all[1]}, why) && (!w.beats || q.realm.ledger.apply({all[2]}, why)), why);
        q.purse(fee - 1);
        refused(q.ask("forge.temper", {item, num(fee)}), "Or insuffisant", next + " à une pièce d'or près");
        q.purse(fee);
        for (auto& town : kTowns) if (std::string(town.npc) != seen.npc) refused(q.at(town.npc, "forge.temper", {item, num(fee)}), "Cette trempe se fait à " + seen.city, next + " chez " + town.npc);
        if (tier == 1) refused(q.at("tovan", "forge.temper", {item, num(fee)}), "Ici, c’est " + lib.folk.at("celeste").name + " qui trempe", "la bonne ville, une autre personne");
        for (auto& price : {num(fee - 1), num(fee + 1), "0" + num(fee), "+" + num(fee), std::string(), std::string("gratuit")}) refused(q.at(seen.npc.c_str(), "forge.temper", {item, price}), "Le prix a changé", next + " à " + price);
        accepted(q.ask("forge.temper", {item, num(fee)}), next);
        Bag left = {{next, 1}, {base, 1}};
        check(q.holds("c") == left && q.gold("lune") == 0, next + " : tout est payé, une seule pièce a changé");
        q.turn();
        check(q.last("temper")->what == next && q.last("temper")->amount == tier, next + " : annoncée");
        check(q.count("first") == (tier == 5), next + " : premier nom");
        item = next;
    }
    check(q.realm.firsts == std::map<std::string, std::string>{{"temper:" + base, "lune"}} && q.last("first")->what == item, "le nom gravé");
    refused(q.ask("forge.temper", {item, "0"}), "Cette pièce ne supporte pas une trempe de plus", "une sixième");
    for (const char* id : {"", "nobody", "ore_fragment", "unpaid_watch_t6", "phoenix_saber_t4"}) refused(q.ask("forge.temper", {id, "1"}), "Cette pièce ne se trempe pas", std::string("« ") + id + " »");

    // La suivante réussit aussi, mais le nom reste.
    Tempering fifth;
    check(lib.crafts.step(base + "_t4", fifth, q.error), q.error);
    const Id other = q.join("alba", "axe", "Kwang", {}, true, 24);
    give(q, "alba", base + "_t4", 1);
    for (auto& i : fifth.asks) give(q, "alba", i.first, i.second);
    check(q.realm.ledger.apply({{"", "c:alba", "", fifth.fee, "test"}}, q.error), q.error);
    accepted(q.realm.request(other, "use", {"suzon"}), "parler");
    accepted(q.realm.request(other, "forge.temper", {base + "_t4", num(fifth.fee)}), "la deuxième à finir");
    q.turn();
    check(q.count("first") == 1 && q.realm.firsts.at("temper:" + base) == "lune", "un nom ne s'efface pas");

    // Le battement dépend du niveau de la pièce, la dernière trempe de sa rareté.
    const std::pair<const char*, const char*> beats[] = {{"seam_cleaver_t2", "beat_faint"}, {"mountain_sleep_t2", "beat_faint"}, {"flue_saber_t2", "beat_deep"}, {"idem_blade_t2", "beat_great"}};
    for (auto& b : beats) {
        Tempering s;
        check(lib.crafts.step(b.first, s, q.error) && s.asks.size() == 3 && s.asks[2].first == b.second, std::string(b.first) + " demande " + b.second);
    }
    for (auto& last : std::vector<std::pair<const char*, int>>{{"dawn_blade", 2}, {"phoenix_saber", 3}, {"seam_cleaver", 4}, {"oath_needle", 5}}) {
        Tempering s;
        check(lib.crafts.step(std::string(last.first) + (last.second > 1 ? "_t" + num(last.second - 1) : ""), s, q.error) && s.last && !lib.crafts.step(s.item, s, q.error), std::string(last.first) + " s'arrête à " + num(last.second));
    }
}

// Une pièce portée change sous la main : elle reste portée, et la personne a aussitôt la même force que si elle l'avait ôtée puis remise.
static void wearing(const Library& lib) {
    chapter = "tremper ce que l'on porte";
    const std::vector<std::pair<const char*, const char*>> pieces = {{"weapon", "unpaid_watch"}, {"chest", "thousand_mantle"}, {"feet", "named_steps"}};
    for (auto& piece : pieces) {
        Quay q(lib), twin(lib);
        const std::string item = piece.second, next = item + "_t1";
        Tempering s;
        check(lib.crafts.step(item, s, q.error), q.error);
        for (Quay* t : {&q, &twin}) give(*t, "lune", t == &q ? item : next, 1);
        for (auto& i : s.asks) give(q, "lune", i.first, i.second);
        q.purse(s.fee);
        refused(q.at("celeste", "forge.temper", {item, num(s.fee), "worn"}), "Tu ne portes pas cette pièce", item + " encore au sac");
        accepted(q.ask("equip", {item}), item);
        accepted(twin.ask("equip", {next}), next);
        Unit& u = raw(q, q.me);
        u.hp = u.hp_max * .5;
        const Stats before = u.stats;
        refused(q.ask("forge.temper", {item, num(s.fee)}), "Il manque : " + lib.items.at(item).name, item + " n'est plus au sac");
        for (const char* word : {"", "Worn", "porté"}) refused(q.ask("forge.temper", {item, num(s.fee), word}), "Demande mal formée", std::string("« ") + word + " »");
        q.purse(s.fee - 1);
        refused(q.ask("forge.temper", {item, num(s.fee), "worn"}), "Or insuffisant", item + " à une pièce d'or près");
        check(u.stats.power == before.power && u.stats.hp == before.hp && u.stats.armor == before.armor, item + " : un refus ne rend pas plus fort");
        q.purse(s.fee);
        accepted(q.ask("forge.temper", {item, num(s.fee), "worn"}), next);
        check(q.holds("w")[next] == 1 && !q.holds("w").count(item) && !q.holds("c").count(next), next + " reste portée");
        const Stats &now = u.stats, &want = raw(twin, twin.me).stats;
        check(now.power == want.power && now.hp == want.hp && now.armor == want.armor && now.speed == want.speed, next + " : même force que remise à la main");
        check(now.power > before.power || now.hp > before.hp || now.armor > before.armor, next + " : plus forte qu'avant");
        same(u.hp / u.hp_max, .5, 1e-9, next + " : ni soin, ni blessure");
        check(hero(q, q.me).with == "celeste", next + " : la conversation continue");
    }
    Quay q(lib);
    refused(q.at("celeste", "forge.temper", {"molt_shield", "3", "worn"}), "Tu ne portes pas cette pièce", "un emplacement vide");
}

// ---------------------------------------------------------------- ouvrage soigné

static void opening(const Library& lib) {
    chapter = "commencer un ouvrage";
    const int need[] = {10, 12, 13, 15, 16}, hold[] = {8, 8, 9, 9, 10};  // selon le niveau de la recette, et celui de la personne
    const std::map<std::string, std::string> home = {{"orea_quay", "alchemy"}, {"ostrelle", "cooking"}, {"vesperine", "woodwork"}, {"cindre", "forge"}};
    for (auto& row : lib.crafts.recipes()) {
        const CraftBook::Recipe& r = row.second;
        const int64_t count = lib.items.at(r.item).stack > 1 ? lib.crafts.batches() : 1;
        for (auto& town : kTowns) {
            Quay q(lib, 24, r.skill);
            q.supply(r.id, count);
            q.purse(r.fee * count);
            Bag parts;
            for (auto& i : r.inputs) parts[i.first] += i.second * count;
            const int64_t made = q.record().craft.made[r.trade];
            accepted(q.at((std::string("etabli_") + town.zone).c_str(), "work.start", {r.id, num(count)}), r.id);
            check(q.holds("m") == parts && q.holds("c").empty() && q.gold("lune") == 0, r.id + " : les matières attendent sur la table");
            const Work& w = q.work();
            const bool friendly = home.count(town.zone) && home.at(town.zone) == r.trade;
            check(w.recipe == r.id && w.count == count && w.need == need[r.skill - 1] && w.hold == hold[r.skill - 1] + friendly && !w.form && !w.care && w.last.empty() && !w.sign, r.id + " à " + town.zone + " : " + num(w.hold) + " gestes");
            check(q.record().craft.begun == 1 && q.record().craft.made[r.trade] == made, r.id + " : rien n'est encore appris");
            if (q.turn(); q.last("work")) check(q.last("work")->what == r.trade, r.id + " : annoncé"); else check(false, r.id + " : rien d'annoncé");
        }
    }
    Quay q(lib);
    q.supply("r_heal", 99);
    q.supply("r_blade", 9);
    q.purse(1000);
    q.open("etabli_cindre");
    refused(q.ask("work.start", {"r_blade", "2"}), "Une pièce comme celle-là se fait une par une", "deux sabres d'un coup");
    for (const char* n : {"0", "-1", "11", "x"}) refused(q.ask("work.start", {"r_heal", n}), "Quantité invalide", std::string("fournées : ") + n);
    refused(q.ask("work.start", {"nobody", "1"}), "Recette inconnue", "recette inventée");
    accepted(q.ask("work.start", {"r_heal", "10"}), "dix fournées");
    refused(q.ask("work.start", {"r_heal", "1"}), "Finis d’abord l’ouvrage commencé", "un second ouvrage");
    accepted(q.ask("craft.make", {"r_heal", "1"}), "l'établi ordinaire reste ouvert");
    check(q.bag("lune", "heal_draught") == 2 && q.work().count == 10, "les deux ne se mélangent pas");

    chapter = "l'ouvrage attend";
    const Work kept = q.work();
    const Bag parts = q.holds("m");
    q.realm.leave(q.me);
    q.me = q.join("lune", "axe", "Kwang", {}, true, 1);
    check(q.work().recipe == kept.recipe && q.work().mood == kept.mood && q.work().next == kept.next && q.work().hold == kept.hold && q.holds("m") == parts, "parti puis revenu");
    refused(q.ask("work.play", {"shape"}), kNoBench, "au retour, il faut revenir à l'établi");
    accepted(q.at("etabli_ostrelle", "work.play", {"shape"}), "n'importe quel établi convient");
    accepted(q.ask("work.finish"), "poser");
    check(q.holds("m").empty() && q.bag("lune", "heal_draught") == 22 && q.work().recipe.empty(), "vingt fioles de plus, la table est vide");
    refused(q.ask("work.finish"), kNoWork, "poser deux fois");
    refused(q.ask("work.play", {"shape"}), kNoWork, "un geste dans le vide");

    chapter = "huit ouvrages par jour";
    Quay d(lib);
    d.realm.epoch = 86400 * 100 + 86395;  // cinq secondes avant minuit
    for (int n = 1; n <= 8; ++n) {
        d.supply("r_heal", 1);
        d.purse(3);
        check(lib.crafts.left(d.record().craft, d.realm.today()) == 9 - n, "il en reste " + num(9 - n));
        d.open("etabli_cindre");
        refused(d.ask("work.start", {"r_heal", "2"}), "Il manque : " + lib.items.at("amber_sap").name, "un refus ne compte pas");
        accepted(d.ask("work.start", {"r_heal", "1"}), "ouvrage " + num(n));
        accepted(d.ask("work.finish"), "poser");
    }
    d.supply("r_heal", 1);
    d.purse(3);
    const char* tired = "Tes mains ont assez travaillé aujourd’hui. L’établi ordinaire, lui, reste ouvert";
    refused(d.ask("work.start", {"r_heal", "1"}), tired, "le neuvième");
    d.wait(4);
    d.open("etabli_cindre");
    refused(d.ask("work.start", {"r_heal", "1"}), tired, "une seconde avant minuit");
    d.wait(1.1);
    accepted(d.ask("work.start", {"r_heal", "1"}), "minuit passé, tout recommence");
    check(d.record().craft.begun == 1 && d.realm.today() == 101, "premier ouvrage du jour");
}

static void gestures(const Library& lib) {
    chapter = "les gestes";
    struct Mood { const char* id; int form, care; };
    const Mood moods[] = {{"calm", 2, 2}, {"supple", 4, 1}, {"bright", 1, 4}, {"sulky", 1, 1}};
    const std::set<std::string> good = {"supple", "bright"};
    Quay q(lib);
    q.start("r_heal", 1);
    const auto set = [&](const std::string& mood, const char* last = "") {
        Work& w = q.work();
        w.mood = mood;
        w.next = "calm";
        w.last = last;
        w.hold = 8;
        w.form = w.care = 3;
    };
    for (auto& m : moods) for (bool again : {false, true}) {
        set(m.id, again ? "shape" : "polish");
        accepted(q.ask("work.play", {"shape"}), "façonner");
        check(q.work().form == 3 + m.form - again && q.work().care == 3 && q.work().hold == 7 && q.work().last == "shape" && q.work().mood == "calm", std::string("façonner, ") + m.id + (again ? " encore" : ""));
        set(m.id, again ? "polish" : "shape");
        accepted(q.ask("work.play", {"polish"}), "soigner");
        check(q.work().care == 3 + m.care - again && q.work().form == 3 && q.work().hold == 7 && q.work().last == "polish", std::string("soigner, ") + m.id + (again ? " encore" : ""));
    }
    std::set<std::string> after;
    for (int n = 0; n < 200; ++n) {
        set("sulky", "shape");
        accepted(q.ask("work.play", {"rest"}), "laisser reposer");
        check(q.work().form == 3 && q.work().care == 3 && q.work().hold == 7 && q.work().last.empty() && q.work().mood == "calm" && good.count(q.work().next) == 1, "reposer : rien aujourd'hui, une bonne humeur ensuite");
        set("calm");
        accepted(q.ask("work.play", {"shape"}), "façonner");
        after.insert(q.work().next);
    }
    check(after.size() == 4, "après un geste ordinaire, toutes les humeurs peuvent venir");
    for (const char* act : {"", "dance", "Shape", "shape ", "\xff"}) refused(q.ask("work.play", {act}), "Geste inconnu", std::string("« ") + act + " »");

    chapter = "le geste du métier";
    struct Sign { const char *recipe, *trade; int hold, form, care; bool mood, fresh; };
    const Sign signs[] = {{"r_blade", "forge", 1, 5, 0, false, false}, {"r_bow", "woodwork", 1, 1, 0, true, false}, {"r_heal", "alchemy", 1, 3, 2, false, false}, {"r_broth", "cooking", 0, 0, 0, false, true}};
    for (auto& s : signs) for (auto& m : moods) {
        Quay k(lib);
        k.start(s.recipe);
        Work& w = k.work();
        w.mood = m.id;
        w.next = "sulky";
        w.last = "shape";
        const int had = w.hold;
        accepted(k.ask("work.play", {"sign"}), s.trade);
        check(w.hold == had - s.hold && w.form == s.form + (s.mood ? m.form : 0) && w.care == s.care + (s.mood ? m.care : 0) && w.last.empty() && w.sign, std::string(s.trade) + ", " + m.id + " : " + num(w.form) + " et " + num(w.care));
        check(s.fresh ? good.count(w.mood) && good.count(w.next) : w.mood == "sulky", std::string(s.trade) + " : l'humeur qui suit");
        k.turn();
        check(k.last("gesture")->what == std::string(s.trade) + "_sign" && k.last("gesture")->amount == w.hold, std::string(s.trade) + " : annoncé");
        refused(k.ask("work.play", {"sign"}), "Ce geste ne se fait qu’une fois par ouvrage", std::string(s.trade) + ", une seconde fois");
    }
}

static void grades(const Library& lib) {
    chapter = "ce que vaut l'ouvrage";
    struct Case { int form, care; const char* grade; int64_t back, practice; };  // matières rendues sur vingt
    const Case cases[] = {{10, 0, "plain", 0, 0}, {10, 6, "plain", 0, 0}, {9, 99, "plain", 0, 0}, {10, 7, "careful", 2, 1}, {10, 11, "careful", 2, 1}, {10, 12, "signed", 3, 2}, {99, 16, "signed", 3, 2}, {10, 17, "master", 5, 3}, {10, 99, "master", 5, 3}};
    for (auto& c : cases) for (bool worn_out : {false, true}) {
        Quay q(lib);
        q.start("r_heal", 10);
        Work& w = q.work();
        const int64_t made = q.record().craft.made["alchemy"];
        w.form = c.form;
        w.care = c.care;
        w.hold = 1;
        const std::string what = std::string(c.grade) + " à " + num(c.form) + " et " + num(c.care) + (worn_out ? ", tenue à bout" : ", posé");
        // À bout de gestes, l'ouvrage se pose tout seul. Laisser reposer ne change ni la forme ni le soin.
        const Reply out = worn_out ? q.ask("work.play", {"rest"}) : q.ask("work.finish");
        check(out.ok && out.what == c.grade, what + " : " + out.what + out.why);
        Bag want = {{"heal_draught", 20}};
        if (c.back) want["amber_sap"] = want["clean_water"] = c.back;
        check(q.holds("c") == want && q.holds("m").empty() && w.recipe.empty(), what + " : ce qui revient");
        check(q.record().craft.made["alchemy"] == made + 10 + c.practice, what + " : ce qui s'apprend");
        q.turn();
        const bool master = std::string(c.grade) == "master";
        check(q.last("made")->what == c.grade && q.last("made")->amount == 20 && q.last("made")->flag == master, what + " : annoncé");
        check(q.record().craft.fame["alchemy"] == master && q.count("first") == master && q.realm.firsts.count("master:r_heal") == master, what + " : un chef-d'œuvre se retient");
    }

    chapter = "une table où il manque quelque chose";
    // Cela ne peut venir que d'une panne. Le dernier geste est alors refusé en entier : on le refera, sans en gagner un de plus.
    for (bool gesture : {true, false}) {
        Quay q(lib);
        q.start("r_heal", 2);
        q.work().hold = 1;
        q.turn();
        const auto lost = *q.holds("m").begin();
        const int struck = q.count("gesture"), made = q.count("made");
        std::string e;
        check(q.realm.ledger.apply({{"m:lune", "x:panne", lost.first, lost.second, "panne"}}, e), e);
        for (int n = 0; n < 3; ++n) refused(gesture ? q.ask("work.play", {"rest"}) : q.ask("work.finish"), "Il manque : " + lib.items.at(lost.first).name, "matière envolée");
        q.turn();
        check(q.count("gesture") == struck && q.count("made") == made && q.work().hold == 1, "un ouvrage refusé ne s'annonce pas");
        check(q.realm.ledger.apply({{"x:panne", "m:lune", lost.first, lost.second, "retrouvé"}}, e), e);
        accepted(gesture ? q.ask("work.play", {"rest"}) : q.ask("work.finish"), "la matière est revenue");
        check(q.holds("m").empty() && q.work().recipe.empty() && q.holds("c") == Bag{{"heal_draught", 4}}, "l'ouvrage se termine une seule fois");
    }

    chapter = "chef-d'œuvre";
    for (auto& row : lib.crafts.recipes()) {
        const CraftBook::Recipe& r = row.second;
        const int64_t count = lib.items.at(r.item).stack > 1 ? 4 : 1;
        Quay q(lib, 23);
        check(q.realm.raise("lune", 23, q.error), q.error);
        q.start(r.id, count);
        q.work().form = q.work().care = 50;
        accepted(q.ask("work.finish"), r.id);
        learned(q, r.id, 23);
        Bag want;
        const bool piece = lib.slots.count(r.item) > 0;
        if (!piece) for (auto& i : r.inputs) if (const int64_t back = i.first == "thirteenth_tide_pearl" ? 0 : i.second * count / 4) want[i.first] += back;
        want[piece ? r.item + "_t1" : r.item] += r.qty * count;
        check(q.holds("c") == want && q.holds("m").empty(), r.id + (piece ? " : une arme de maître sort déjà trempée" : " : un quart des matières revient"));
        check(q.realm.firsts.size() == 1 && q.realm.firsts.begin()->first == "master:" + r.id && q.realm.firsts.begin()->second == "lune", r.id + " : le premier nom");
        q.turn();
        check(q.last("first")->what == (piece ? r.item + "_t1" : r.item), r.id + " : ce qui a été réussi");
        q.start(r.id, 1);
        q.work().form = q.work().care = 50;
        accepted(q.ask("work.finish"), r.id + ", une seconde fois");
        q.turn();
        check(q.count("first") == 1 && q.record().craft.fame[r.trade] == 2, r.id + " : un seul premier, deux chefs-d'œuvre");
    }
}

// ---------------------------------------------------------------- données abîmées

struct Edit { const char *table, *after, *from, *to, *says; };  // `after` : repère à partir duquel chercher `from`

static bool spoil(Tables& tables, const Edit& e) {
    std::string& text = tables[e.table];
    const size_t mark = text.find(e.after), at = mark == std::string::npos ? mark : text.find(e.from, mark);
    check(at != std::string::npos, std::string("texte à abîmer absent : ") + e.after + ", " + e.from);
    if (at == std::string::npos) return false;
    text.replace(at, std::string(e.from).size(), e.to);
    return true;
}

static void broken(const Tables& tables) {
    chapter = "données abîmées";
    const Edit cases[] = {
        {"recipes", "\"r_blade\"", "\"ore_fragment\"", "\"ore_fragmant\"", "recette r_blade, objet inconnu : ore_fragmant"},
        {"recipes", "\"r_blade\"", "\"iron_suture\"", "\"iron_sutura\"", "recette r_blade, objet inconnu : iron_sutura"},
        {"recipes", "\"r_blade\"", "\"forge\"", "\"forges\"", "recette r_blade, sans matière, sans métier ou hors de portée"},
        {"recipes", "\"r_blade\"", "\"min_skill\": 1", "\"min_skill\": 6", "recette r_blade, sans matière, sans métier ou hors de portée"},
        {"recipes", "\"r_blade\"", "\"min_skill\": 1", "\"min_skill\": 0", "recette r_blade, min_skill"},
        {"recipes", "\"r_blade\"", "\"output_qty\": 1", "\"output_qty\": 0", "recette r_blade, output_qty"},
        {"recipes", "\"r_blade\"", "\"fee_gold\": 4", "\"fee_gold\": -4", "recette r_blade, fee_gold"},
        {"recipes", "\"r_blade\"", "\"fee_gold\": 4", "\"fee_gold\": 4.5", "recette r_blade, fee_gold"},
        {"recipes", "\"r_blade\"", "\"fee_gold\": 4", "\"fee_gold\": \"4\"", "recette r_blade, fee_gold"},
        {"recipes", "\"r_blade\"", "\"fee_gold\": 4", "\"fee_gold\": 4e9", "recette r_blade, fee_gold"},
        {"recipes", "\"r_blade\"", "\"qty\": 8", "\"qty\": 0", "recette r_blade, qty"},
        {"recipes", "\"r_bow\"", "\"r_bow\"", "\"r_blade\"", "recette r_blade, vide ou en double"},
        {"recipes", "\"r_bow\"", "\"r_bow\"", "\"\"", "recette , vide ou en double"},
        {"crafts", "\"tiers\"", "\"tier\": 2", "\"tier\": 3", "trempe 2, hors de l'ordre"},
        {"crafts", "\"tiers\"", "\"city_ostrelle\"", "\"city_ostrele\"", "trempe 2, hors de l'ordre ou sans ville"},
        {"crafts", "\"tiers\"", "\"celeste\"", "\"celesta\"", "trempe 1, personne ne la fait : celesta"},
        {"crafts", "\"tiers\"", "\"tide_bath\"", "\"tide_bass\"", "trempe 1, objet inconnu : tide_bass"},
        {"crafts", "\"tiers\"", "\"threads\": 2", "\"threads\": 0", "trempe 1, threads"},
        {"crafts", "\"beats\": [", "\"beat_deep\"", "\"beat_dip\"", "battement, objet inconnu : beat_dip"},
        {"crafts", "\"beats\": [", "\"item_level\": 99", "\"item_level\": 18", "sans maître ou sans battement à sa mesure"},
        {"crafts", "\"undo\"", "\"rare\": 5", "\"rare\": 0", ", rare"},
        {"crafts", "\"undo\"", "\"tempered_back_pct\": 50", "\"tempered_back_pct\": null", "démontage, tempered_back_pct"},
        {"crafts", "\"moods\"", "\"weight\": 4", "\"weight\": 0", "humeur calm, weight"},
        {"crafts", "\"restful\"", "\"supple\",", "\"souple\",", "humeur de repos inconnue : souple"},
        {"crafts", "\"never_back\"", "\"thirteenth_tide_pearl\"", "\"thirteenth_tide\"", "matière jamais rendue, objet inconnu : thirteenth_tide"},
        {"crafts", "\"form_by_skill\"", "10", "0", "ouvrage, form_by_skill"},
        {"crafts", "\"hold_at_skill\"", "3", "\"3\"", "ouvrage, hold_at_skill"},
        {"crafts", "\"grades\"", "\"care\": 7", "\"care\": 0", "rang careful, hors de l'ordre ou trop généreux"},
        {"crafts", "\"grades\"", "\"care\": 12", "\"care\": 7", "rang signed, hors de l'ordre ou trop généreux"},
        {"crafts", "\"grades\"", "\"back_pct\": 25", "\"back_pct\": 101", "rang master, hors de l'ordre ou trop généreux"},
        {"crafts", "\"grades\"", "\"care\": 0", "\"care\": 1", "ouvrage sans rang ordinaire ou sans repos"},
        {"crafts", "\"signatures\"", "\"form\": 5", "\"form\": \"cinq\"", "geste de forge, form"},
        {"crafts", "\"work\"", "\"per_day\": 8", "\"per_day\": 0", "ouvrage, per_day"},
        {"crafts", "\"work\"", "\"hold_max\": 12", "\"hold_max\": 7", "ouvrage, hold_max"},
        {"crafts", "\"work\"", "\"batch_max\": 10", "\"batch_max\": 0", "ouvrage, batch_max"},
        {"crafts", "\"grades\"", "\"city_orea\"", "\"city_oree\"", "ville ou métier inconnu : city_oree, alchemy"},
        {"crafts", "\"grades\"", "\"alchemy\"", "\"alchemie\"", "ville ou métier inconnu : city_orea, alchemie"},
        {"equipment", "\"gold_per_level\"", "      12\n", "      0\n", "trempe 5, sans prix"},
        {"equipment", "\"gold_per_level\"", "      12\n", "      12.5\n", "trempe 5, sans prix"},
        {"equipment", "\"gold_per_level\"", ",\n      12\n", "\n", "trempe 5, sans prix"},
        {"equipment", "\"max_tier\"", "\"epic\": 5", "\"epic\": 6", "sans maître ou sans battement à sa mesure"},
    };
    // Juste à la limite, rien à redire : ces nombres-là sont permis.
    const Edit limits[] = {
        {"recipes", "\"r_blade\"", "\"fee_gold\": 4", "\"fee_gold\": 0", ""},
        {"recipes", "\"r_blade\"", "\"fee_gold\": 4", "\"fee_gold\": 1000000", ""},
        {"crafts", "\"tiers\"", "\"threads\": 2", "\"threads\": 1", ""},
        {"crafts", "\"beats\": [", "\"item_level\": 12", "\"item_level\": 1", ""},
        {"crafts", "\"beats\": [", "\"item_level\": 99", "\"item_level\": 19", ""},
        {"crafts", "\"undo\"", "\"tempered_back_pct\": 50", "\"tempered_back_pct\": 0", ""},
        {"crafts", "\"moods\"", "\"weight\": 4", "\"weight\": 1", ""},
        {"crafts", "\"moods\"", "\"form\": 2", "\"form\": 0", ""},
        {"crafts", "\"moods\"", "\"care\": 2", "\"care\": 0", ""},
        {"crafts", "\"grades\"", "\"back_pct\": 25", "\"back_pct\": 100", ""},
        {"crafts", "\"form_by_skill\"", "10", "1", ""},
        {"crafts", "\"hold_at_skill\"", "3", "2", ""},
        {"crafts", "\"work\"", "\"per_day\": 8", "\"per_day\": 1", ""},
        {"crafts", "\"work\"", "\"batch_max\": 10", "\"batch_max\": 1", ""},
        {"crafts", "\"work\"", "\"hold\": 8", "\"hold\": 1", ""},
        {"crafts", "\"work\"", "\"again\": 1", "\"again\": 0", ""},
    };
    for (auto& e : limits) {
        Tables copy = tables;
        Library lib;
        std::string error;
        if (spoil(copy, e)) check(lib.load(copy, error), std::string(e.to) + " : " + error);
    }
    // Unreal range les noms sans leur casse : ceux de l'atelier s'écrivent comme les autres.
    for (auto& e : {Edit{"recipes", "\"r_blade\"", "\"r_blade\"", "\"r_Blade\"", ""}, Edit{"crafts", "\"moods\"", "\"sulky\"", "\"Sulky\"", ""}, Edit{"crafts", "\"grades\"", "\"signed\"", "\"Signed\"", ""}}) {
        Tables copy = tables;
        Library lib;
        std::string error;
        if (spoil(copy, e)) check(!lib.load(copy, error) && error.find("minuscules") != std::string::npos, std::string(e.to) + " : « " + error + " »");
    }
    for (auto& e : cases) {
        Tables copy = tables;
        if (!spoil(copy, e)) continue;
        Library lib;
        std::string error;
        const bool read = lib.load(copy, error);
        check(*e.says ? !read && error.find(std::string("artisanat : ")) == 0 && error.find(e.says) != std::string::npos : read, std::string(e.to) + " : « " + error + " »");
    }
    for (const char* name : {"recipes", "crafts", "estate"}) {
        Tables copy = tables;
        copy.erase(name);
        Library lib;
        std::string error;
        check(!lib.load(copy, error) && error.find(name) != std::string::npos, std::string(name) + " absent : « " + error + " »");
    }

    chapter = "un plafond de gestes";
    Tables generous = tables;
    Library lib;
    std::string error;
    if (spoil(generous, {"crafts", "\"work\"", "\"hold\": 8", "\"hold\": 11", ""})) check(lib.load(generous, error), error);
    check(lib.crafts.hold({{{"forge", 80}}, {}, {}, 0, 0}, *lib.crafts.recipe("r_blade"), "cindre") == 12, "onze, deux de métier et un chez soi : douze au plus");
}

// Le client charge le même livre pour tout annoncer d'avance. Il garde ses variables d'un geste à l'autre : rien n'y reste de la fois d'avant.
static void book(const Library& lib, const Tables& tables) {
    chapter = "le livre seul";
    const CraftBook& b = lib.crafts;
    std::string why;
    CraftBook::Turn turn;
    Work w = b.open({}, *b.recipe("r_broth"), 1, "");
    w.mood = w.next = "calm";
    check(b.gesture(w, "sign", turn, why) && turn.fresh && turn.good && turn.work.sign, "l'eau qui revient");
    check(b.gesture(w, "shape", turn, why) && !turn.fresh && !turn.good && !turn.work.sign, "façonner, après avoir regardé le geste du métier");
    // Un ouvrage commencé avant que les tables changent : sa recette ou son humeur n'existe plus.
    for (std::string Work::*gone : {&Work::recipe, &Work::mood}) {
        Work old = w;
        old.*gone = "oubliée";
        why.clear();
        check(!b.gesture(old, "shape", turn, why) && why == "Tu n’as aucun ouvrage en cours", "un ouvrage d'avant : « " + why + " »");
    }
    for (const char* recipe : {"r_heal", "r_blade"}) {
        Work done = b.open({}, *b.recipe(recipe), 1, "");
        done.count = 10;
        done.form = done.care = 50;
        std::vector<CraftBook::Pile> back, again;
        b.yield(done, back);
        b.yield(b.open({}, *b.recipe("r_heal"), 10, ""), again);
        check(again.empty(), "un ouvrage ordinaire ne rend rien");
        again = back;
        b.yield(done, again);
        check(again == back && back.empty() == (std::string(recipe) == "r_blade"), std::string(recipe) + " : rendre deux fois la même chose ne la double pas");
    }
    Tempering s;
    check(b.step("oath_needle_t4", s, why) && s.last && s.tier == 5 && s.item == "oath_needle_t5", "le dernier palier : " + why);
    check(b.step("iron_suture", s, why) && !s.last && s.tier == 1 && s.item == "iron_suture_t1" && s.asks.size() == 2 && s.npc == "celeste", "le premier, juste après : " + why);

    Library twice;
    check(twice.load(tables, why) && twice.load(tables, why), "relire les tables dans le même livre : " + why);
    const std::vector<std::string> names = b.names();
    check(twice.crafts.recipes().size() == b.recipes().size() && twice.crafts.names() == names, "et n'y trouver chaque chose qu'une fois");
    for (const char* name : {"r_blade", "forge", "calm", "master"}) check(std::count(names.begin(), names.end(), name) == 1, std::string(name) + " : parmi les noms du livre");

    // Le livre se défend seul : qui le charge sans passer par Library reçoit les mêmes refus.
    std::map<std::string, Json> read;
    CraftBook alone;
    for (const char* name : {"recipes", "crafts", "equipment", "estate", "npcs"}) {
        check(!alone.load(read, lib.items, {}, why) && why == std::string("artisanat : table absente, ") + name, std::string(name) + " : « " + why + " »");
        check(JsonReader::parse(tables.at(name), read[name]), name);
    }
    why.clear();
    check(alone.load(read, lib.items, {}, why), why);
    check(alone.threads("iron_suture", why) == 1, "sans liste des pièces du premier jour, elles se démontent aussi");
    auto fewer = lib.items;
    fewer.erase("dawn_blade");
    check(alone.load(read, fewer, {}, why) && !alone.step("dawn_blade", s, why) && why == "Cette pièce ne se trempe pas", "une pièce décrite que personne ne possède encore : " + why);
    fewer.erase(CraftBook::kThread);
    check(!alone.load(read, fewer, {}, why) && why == std::string("artisanat : démontage, objet inconnu : ") + CraftBook::kThread, "sans fil : " + why);

    chapter = "une rareté qui ne se trempe pas";
    for (const char* most : {"0", "1"}) {
        Tables plain = tables;
        Library rough;
        if (!spoil(plain, {"equipment", "\"max_tier\"", "\"common\": 2", (std::string("\"common\": ") + most).c_str(), ""}) || !rough.load(plain, why)) { check(false, why); continue; }
        Quay q(rough);
        q.start("r_bow");
        q.work().form = q.work().care = 50;
        accepted(q.ask("work.finish"), "r_bow");
        check(q.holds("c") == (*most == '0' ? Bag{{"rib_bow", 1}, {"living_fiber", 2}} : Bag{{"rib_bow_t1", 1}}), std::string("trempe au plus ") + most + " : un chef-d'œuvre sort trempé, ou rend ses matières");
    }
}

// Le premier lieu du jeu, à pied : chasser sur le quai, fabriquer au refuge, faire tremper son arme de l'autre côté de la porte.
static void first_steps(const Library& lib) {
    chapter = "premier lieu";
    const Place& home = *lib.place("first_steps");
    const auto reach = [&](const Fixture& f) { return lib.rules.kinds.at(f.kind).radius; };
    for (const char* key : {"bench_refuge", "npc_faufiline"}) {
        const auto found = std::find_if(home.fixtures.begin(), home.fixtures.end(), [&](const Fixture& f) { return f.key == key; });
        check(found != home.fixtures.end(), std::string(key) + " : posé");
        if (found == home.fixtures.end()) return;
        for (auto& other : home.fixtures) if (other.key != key)
            check(std::hypot(found->x - other.x, found->y - other.y) > reach(*found) + reach(other), std::string(key) + " et " + other.key + " : d'un même endroit, on ne saurait pas lequel on ouvre");
        for (auto& c : home.camps) {
            Stats foe;
            std::string e;
            check(lib.reference.creature(c.creature, "base", 0, 1, 1, foe, e) && std::hypot(found->x - c.x, found->y - c.y) - c.radius - reach(*found) > foe.aggro, std::string(key) + " : on s'en sert sans réveiller " + c.key);
        }
    }

    chapter = "de la chasse à la trempe";
    Table t(lib, 7);
    const Id me = t.join("lune");
    const auto ask = [&](const std::string& verb, const Args& args) { return t.realm.request(me, verb, args); };
    const auto cross = [&](double x) { check(t.go(me, 8, 0), "jusqu'à la porte"); if (!t.realm.open("door_refuge")) accepted(ask("use", {"door_refuge"}), "ouvrir"); t.wait(1); check(t.go(me, x, 0), "passer la porte"); };
    cross(11);
    for (int hunt = 0; hunt < 20 && t.bag("lune", "keel_plate") < 2; ++hunt) {
        check(t.go(me, 18, 0), "jusqu'aux crabes");
        const Id crab = t.prey(me);
        if (!crab) { t.wait(5); continue; }
        check(t.slay(me, crab), "vaincre un crabe");
        if (!t.realm.remains().count(crab)) continue;
        const Spot at = t.realm.remains().at(crab).at;
        t.go(me, at.x, at.y, 1);
        accepted(ask("use", {"r:" + num(int64_t(crab))}), "fouiller");
    }
    check(t.bag("lune", "keel_plate") >= 2, "deux plaques de quille, prises sur les crabes");
    // Le ramassage n'est pas encore dans la zone : le minerai, l'eau, le sel et le fil viennent d'ailleurs.
    give(t, "lune", "ore_fragment", 8);
    for (auto& i : lib.crafts.recipe("r_tide_bath")->inputs) give(t, "lune", i.first, i.second);
    give(t, "lune", CraftBook::kThread, 2);
    t.wait(lib.rules.combat + 1);
    cross(7);
    check(t.go(me, 3, -3), "jusqu'à l'établi");
    accepted(ask("use", {"bench_refuge"}), "travailler");
    accepted(ask("craft.make", {"r_tide_axe", "1"}), "une hache");
    accepted(ask("craft.make", {"r_tide_bath", "1"}), "un bain");
    cross(11);
    check(t.go(me, 11.5, -3.5), "jusqu'à Faufiline");
    accepted(ask("use", {"npc_faufiline"}), "parler à Faufiline");
    Tempering step;
    std::string why;
    check(lib.crafts.step("tide_axe", step, why), why);
    const double power = t.realm.unit(me)->stats.power;
    accepted(ask("forge.temper", {"tide_axe", num(step.fee), "worn"}), "tremper l'arme que l'on porte");
    check(t.realm.unit(me)->stats.power > power && t.bag("lune", "tide_axe") == 1 && t.realm.ledger.count("w:lune", "tide_axe_t1") == 1, "elle frappe plus fort, et la hache neuve attend dans le sac");
    for (auto& bad : t.realm.ledger.audit()) check(false, bad);
}

// ---------------------------------------------------------------- une partie au hasard

// Trois personnes demandent n'importe quoi, bien ou mal, partent, se battent et reviennent. Après chaque demande, le livre est juste, un refus n'a
// rien laissé, et la table de chacune porte exactement les matières de son ouvrage.
static void storm(const Library& lib, uint32_t seed, int length, std::map<std::string, int>& done) {
    chapter = "au hasard";
    Rng dice(seed);
    const auto pick = [&](size_t n) { return std::min(n - 1, size_t(dice.next() * double(n))); };
    Table t(lib, seed, {}, nullptr);
    std::vector<std::string> places = {"coffre", ""}, recipes = {"", "nobody"}, pieces = {"", "nobody", "ore_fragment"};
    for (auto& town : kTowns) {
        places.push_back(std::string("etabli_") + town.zone);
        places.push_back(town.npc);
        put(t, thing(places[places.size() - 2].c_str(), "bench", town.zone, {}));
        put(t, thing(town.npc, "npc", town.zone, {}, {}, town.npc));
    }
    put(t, thing("coffre", "chest", "orea_quay", {}));
    for (auto& r : lib.crafts.recipes()) recipes.push_back(r.first);
    for (auto& s : lib.slots) pieces.push_back(s.first);
    const std::vector<std::string> people = {"lune", "alba", "nour"}, numbers = {"1", "1", "1", "2", "3", "10", "11", "50", "51", "0", "-1", "x", ""}, acts = {"shape", "polish", "rest", "sign", "dance"};
    std::map<std::string, Id> body;
    for (auto& who : people) {
        body[who] = t.join(who.c_str(), who == "alba" ? "bow" : "axe", "Kwang", {}, true, who == "nour" ? 3 : 24);
        for (auto& trade : lib.crafts.trades()) RealmProbe::record(t.realm, who).craft.made[trade.first] = who == "nour" ? 4 : 79;
        for (auto& r : lib.crafts.recipes()) for (auto& i : r.second.inputs) give(t, who.c_str(), i.first, 4);
        for (const char* beat : {"beat_faint", "beat_deep", "beat_great"}) give(t, who.c_str(), beat, 9);
        for (auto& s : lib.slots) if (pick(6) == 0) give(t, who.c_str(), s.first, 1);
        give(t, who.c_str(), CraftBook::kThread, 60);
        for (const char* part : {"tide_bath", "noon_wax", "hold_cord", "tight_ember", "twin_knot"}) give(t, who.c_str(), part, 12);
    }
    const auto state = [&](const std::string& who) {
        std::string out = num(t.gold(who.c_str())) + "/" + num(RealmProbe::record(t.realm, who).revision) + "/" + num(RealmProbe::loot_dice(t.realm).state);
        for (const char* letter : {"c:", "w:", "m:", "v:"}) for (auto& i : t.realm.ledger.content(letter + who)) out += "|" + i.first + "*" + num(i.second);
        return out;
    };
    for (int n = 0; n < length; ++n) {
        const std::string& who = people[pick(people.size())];
        Id& me = body[who];
        Record& r = RealmProbe::record(t.realm, who);
        if (pick(40) == 0) {
            t.realm.leave(me);
            me = t.join(who.c_str(), "axe", "Kwang", {}, true, 1);
        }
        if (pick(60) == 0) hero(t, me).fought = t.realm.now();
        t.wait(pick(12) ? .05 : lib.rules.combat + .1);
        if (pick(40) == 0) t.realm.epoch += 86400;
        t.realm.steer(me, {pick(20) ? 0. : 9., 0, 0}, 1, 0, 0, 0);
        const auto ask = [&](const std::string& verb, const Args& args) {
            hero(t, me).tokens = lib.rules.requests_burst;
            const std::string before = state(who);
            const Reply out = t.realm.request(me, verb, args);
            check(out.ok || state(who) == before, verb + " refusé (" + out.why + "), et pourtant quelque chose a changé");
            done[args.size() > 2 ? "forge.temper worn" : verb] += out.ok;
        };
        const Work& w = r.craft.work;
        // Le plus souvent, une demande qui a ses chances : une recette ou une pièce à elle, devant le bon établi.
        const auto one = [&](const std::vector<std::string>& good, const std::vector<std::string>& any) { return good.empty() || pick(8) == 0 ? any[pick(any.size())] : good[pick(good.size())]; };
        const auto count = [&] { return pick(3) ? std::string("1") : numbers[pick(numbers.size())]; };
        const auto gear = [&](const char* letter) {
            std::vector<std::string> out;
            for (auto& i : t.realm.ledger.content(letter + who)) if (lib.slots.count(i.first)) out.push_back(i.first);
            return out;
        };
        const auto able = [&] {
            std::vector<std::string> out;
            for (auto& row : lib.crafts.recipes()) {
                bool enough = CraftBook::skill(r.craft, row.second.trade) >= row.second.skill && r.level >= lib.items.at(row.second.item).min_level;
                for (auto& i : row.second.inputs) enough &= t.bag(who.c_str(), i.first.c_str()) >= i.second;
                if (enough) out.push_back(row.first);
            }
            return out;
        };
        const size_t what = pick(7);
        if (what != 2 && what != 6 && pick(8)) ask("use", {std::string("etabli_") + kTowns[pick(5)].zone});
        switch (what) {
            case 0: ask("craft.make", {one(able(), recipes), count()}); break;
            case 1: ask("forge.undo", {one(gear("c:"), pieces), count()}); break;
            case 2: {   // et au prix juste, chez la bonne personne
                const bool worn = pick(3) == 0;
                const std::string item = one(gear(worn ? "w:" : "c:"), pieces);
                Tempering s;
                std::string why;
                const bool known = lib.crafts.step(item, s, why);
                if (known && pick(8)) ask("use", {s.npc});
                if (known) check(t.realm.ledger.apply({{"", "c:" + who, "", s.fee, "test"}}, why), why);
                Args args = {item, num(s.fee + (pick(8) == 0))};
                if (worn) args.push_back(pick(8) ? "worn" : "sac");
                ask("forge.temper", args);
                break;
            }
            case 3: ask("work.start", {one(able(), recipes), count()}); break;
            case 4: case 5: ask("work.play", {acts[pick(acts.size())]}); break;
            default:
                if (pick(3) == 0) ask("work.finish", {});
                else if (pick(3) == 0) ask("equip", {one(gear("c:"), pieces)});
                else ask("use", {places[pick(places.size())]});
        }
        Bag want;
        if (const CraftBook::Recipe* recipe = lib.crafts.recipe(w.recipe)) for (auto& i : recipe->inputs) want[i.first] += i.second * w.count;
        check(t.realm.ledger.content("m:" + who) == want && t.realm.ledger.gold("m:" + who) == 0, "la table de " + who + " ne porte pas son ouvrage, et lui seul");
        check(w.recipe.empty() ? w.hold == 0 && !w.sign : w.hold > 0 && w.hold <= 12 && w.count >= 1, "un ouvrage qui se tient");
        check(r.craft.begun <= 8, "pas plus de huit ouvrages par jour");
        for (auto& bad : t.realm.ledger.audit()) check(false, bad);
        if (failures) return;  // la suite d'une partie faussée n'apprend plus rien
    }
}

// Changer de zone avec un ouvrage sur l'établi : il attend de l'autre côté avec ses matières, et se finit là-bas.
static void crossing(const Library& lib) {
    chapter = "ouvrage en voyage";
    std::string error;
    for (const bool finished : {false, true}) {  // finir là-bas, ou revenir finir ici
        Quay here(lib), there(lib, 24, 5, 2);
        there.realm.leave(there.me);
        Passage gone;
        check(there.realm.depart("lune", gone, error), "place libre de l'autre côté : " + error);
        here.start("r_heal", 10);
        accepted(here.ask("work.play", {"shape"}), "un premier geste");
        const Work kept = here.work();
        const Bag parts = here.holds("m"), bag = here.holds("c");
        const Craft craft = here.record().craft;
        check(!parts.empty() && kept.form > 0, "des matières attendent sur la table");
        here.realm.leave(here.me);
        Passage trip;
        check(here.realm.depart("lune", trip, error), "départ : " + error);
        check(here.holds("m").empty() && here.realm.ledger.audit().empty(), "rien ne reste sur l'établi d'avant, livre juste");
        Passage thief = trip;
        thief.items["m:voisin"]["heal_draught"] = 1;
        check(!there.realm.settle(thief, error) && error == "Passage invalide", "ni une matière posée chez un autre");
        const auto arrive = [&](Quay& q) {
            check(q.realm.settle(trip, error), "arrivée : " + error);
            q.me = q.join("lune", "axe", "Kwang", {}, true, 1);
            const Work& w = q.work();
            check(w.recipe == kept.recipe && w.count == kept.count && w.mood == kept.mood && w.next == kept.next && w.last == kept.last && w.hold == kept.hold && w.form == kept.form && w.care == kept.care, "l'ouvrage tel qu'il était");
            check(q.holds("m") == parts && q.holds("c") == bag, "ses matières aussi, et le sac");
            check(q.record().craft.made == craft.made && q.record().craft.begun == craft.begun && q.record().craft.day == craft.day, "le métier, et les ouvrages du jour déjà comptés");
        };
        arrive(there);
        if (!finished) {
            there.realm.leave(there.me);
            check(there.realm.depart("lune", trip, error) && there.holds("m").empty(), "repart : " + error);
            arrive(here);
        }
        Quay& last = finished ? there : here;
        accepted(last.at("etabli_ostrelle", "work.play", {"shape"}), "un geste de plus");
        accepted(last.ask("work.finish"), "poser");
        const auto made = bag.find("heal_draught");
        check(last.bag("lune", "heal_draught") >= (made == bag.end() ? 0 : made->second) + 10 && last.holds("m").empty() && last.work().recipe.empty(), "les fioles sont là, la table est vide");
        check(here.realm.ledger.audit().empty() && there.realm.ledger.audit().empty(), "livre juste des deux côtés");
    }
}

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    const Tables tables = read_tables(argv[1]);
    Library lib;
    std::string error;
    if (!lib.load(tables, error)) { std::printf("ECHEC lecture : %s\n", error.c_str()); return 1; }
    place(lib);
    errand(lib);
    crafting(lib);
    undoing(lib);
    tempering(lib);
    wearing(lib);
    opening(lib);
    gestures(lib);
    crossing(lib);
    grades(lib);
    broken(tables);
    book(lib, tables);
    first_steps(lib);
    std::map<std::string, int> done;
    for (uint32_t seed = 1; seed <= 6; ++seed) storm(lib, seed, 1500, done);
    for (const char* verb : {"craft.make", "forge.undo", "forge.temper", "forge.temper worn", "work.start", "work.play", "work.finish"}) check(done[verb] >= 100, std::string(verb) + " : trop rarement accepté au hasard, " + num(done[verb]));
    if (failures) { std::printf("%d échec(s)\n", failures); return 1; }
    std::printf("OK atelier : lieu, de la chasse à la trempe, %zu recettes, trempe, démontage, ouvrage soigné, données abîmées, 9000 demandes au hasard\n", lib.crafts.recipes().size());
    return 0;
}
