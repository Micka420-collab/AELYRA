// Le dossier d'une personne : écrit, relu, abîmé, puis rejoué dans deux vraies zones.
//   dossier_test design/data tests/net
#include <fstream>
#include <random>

#include "net/dossier.h"
#include "zone/table_test.h"

using net::Trip;

static std::mt19937_64 dice(20270102);
static int roll(int n) { return int(dice() % uint64_t(n)); }
static std::string word() {
    static const char* const stems[] = {"ch1_lamp_", "ch1_", "q_first", "", "ab_axe_", "é", "tide_"};
    std::string s = stems[roll(7)];
    for (int n = roll(9); n > 0 || s.empty(); --n) s += char('a' + roll(26));
    return s;
}
static double hours() { return std::ldexp(double(dice() % 2000001) - 1000000, -roll(30)); }
static int64_t amount() { return int64_t(dice()) >> roll(64); }
template <class F> static void some(F f) { for (int n = roll(6); n > 0; --n) f(); }

// Chaque champ sur sa ligne, avec son nom : si l'écriture en oublie un, les deux textes diffèrent.
static void show(std::string& out, const std::string& v) { out += v + "|"; }
static void show(std::string& out, double v) { char b[40]; std::snprintf(b, sizeof b, "%a|", v); out += b; }
template <class T, class = std::enable_if_t<std::is_integral_v<T>>> static void show(std::string& out, T v) { out += std::to_string(v) + "|"; }
static void show(std::string& out, const StoryProgress& v) { show(out, v.step), show(out, v.count); }
template <class K, class V> static void show(std::string& out, const std::map<K, V>& map);
template <class C, class = typename C::key_type> static void show(std::string& out, const C& set) { for (auto& v : set) show(out, v); }
static void show(std::string& out, const std::vector<std::string>& list) { for (auto& v : list) show(out, v); }
template <class K, class V> static void show(std::string& out, const std::map<K, V>& map) { for (auto& row : map) show(out, row.first), out += ">", show(out, row.second), out += ";"; }

static std::string dump(const Trip& t) {
    std::string out;
    const Record& r = t.passage.record;
#define SHOW(field) out += #field "=", show(out, field), out += '\n'
    SHOW(t.region), SHOW(t.at.x), SHOW(t.at.y), SHOW(t.at.z), SHOW(t.extra.size());
    SHOW(r.key), SHOW(r.class_id), SHOW(r.story.voie), SHOW(r.story.lean), SHOW(r.ranks), SHOW(r.mutations);
    SHOW(r.story.flags), SHOW(r.story.done), SHOW(r.story.active), SHOW(r.story.contributions), SHOW(r.story.items), SHOW(r.story.gold);
    SHOW(r.touched), SHOW(r.taken);
    SHOW(r.purse.day), SHOW(r.purse.gold), SHOW(r.purse.kills), SHOW(r.purse.week), SHOW(r.purse.week_gold), SHOW(r.purse.crumb);
    SHOW(r.served), SHOW(r.health), SHOW(r.endurance), SHOW(r.potion_ready), SHOW(r.remedy_ready), SHOW(r.fought), SHOW(r.tokens), SHOW(r.refilled), SHOW(r.down);
    SHOW(r.cooldowns), SHOW(r.flask), SHOW(r.remedy), SHOW(r.sips), SHOW(r.doses), SHOW(r.drunk), SHOW(r.ward), SHOW(r.ward_until);
    SHOW(r.craft.made), SHOW(r.craft.fame), SHOW(r.craft.day), SHOW(r.craft.begun);
    const Work& w = r.craft.work;
    SHOW(w.recipe), SHOW(w.count), SHOW(w.need), SHOW(w.hold), SHOW(w.form), SHOW(w.care), SHOW(w.mood), SHOW(w.next), SHOW(w.last), SHOW(w.sign);
    SHOW(t.passage.gold), SHOW(t.passage.items);
#undef SHOW
    return out;
}

static Trip invented() {
    Trip t;
    t.region = word();
    t.at = {hours(), hours(), hours()};
    for (int n = roll(40); n > 0; --n) t.extra += char(roll(256));
    Record& r = t.passage.record;
    r.key = "lune";
    r.class_id = word(), r.story.voie = word(), r.story.lean = word();
    some([&] { auto& x = r.ranks[word()]; some([&] { x[word()] = int(amount() >> 33); }); });
    some([&] { auto& x = r.mutations[word()]; some([&] { x[word()] = word(); }); });
    some([&] { r.story.flags.insert(word()); });
    some([&] { r.story.done.insert(word()); });
    some([&] { r.story.active[word()] = {word(), roll(9)}; });
    some([&] { r.story.contributions[word()] = amount(); });
    some([&] { r.story.items.push_back(word()); if (roll(2)) r.story.items.push_back(r.story.items.front()); });
    some([&] { auto& x = r.touched[word()]; some([&] { x.insert(word()); }); });
    some([&] { r.taken.insert(word()); });
    r.story.gold = amount();
    r.purse = {amount(), amount(), amount(), amount(), amount(), hours()};
    for (double* v : {&r.served, &r.health, &r.endurance, &r.potion_ready, &r.remedy_ready, &r.fought, &r.tokens, &r.refilled, &r.ward_until}) *v = hours();
    r.down = roll(2);
    some([&] { r.cooldowns[word()] = std::fabs(hours()) + 1; });
    some([&] { r.drunk[word()] = hours(); });
    r.flask = word(), r.remedy = word(), r.ward = word(), r.sips = roll(9), r.doses = roll(9);
    some([&] { r.craft.made[word()] = amount(); });
    some([&] { r.craft.fame[word()] = amount(); });
    r.craft.day = roll(2) ? INT64_MIN : amount(), r.craft.begun = roll(9);
    r.craft.work = {word(), amount(), roll(99), roll(9), roll(9), roll(9), word(), word(), word(), roll(2) == 1};
    for (auto& holder : r.holders()) {
        if (const int64_t gold = amount(); gold && roll(2)) t.passage.gold[holder] = gold;
        some([&] { t.passage.items[holder][word()] = amount(); });
    }
    return t;
}

static void written() {
    chapter = "écrire et relire";
#if defined(__GLIBCXX__) && defined(__x86_64__)
    check(sizeof(Record) == 1272, "Record a changé (" + std::to_string(sizeof(Record)) + " octets) : ajouter son nouveau champ dans native/net/dossier.cpp et dans dump(), augmenter kVersion, puis corriger ce nombre");
#endif
    for (int n = 0; n < 3000; ++n) {
        const Trip t = invented();
        const std::string bytes = net::write(t);
        Trip back;
        check(!bytes.empty() && net::read(bytes, "lune", back), "un dossier se relit");
        check(dump(back) == dump(t), "chaque champ revient : " + dump(t));
        check(back.extra == t.extra, "et ce que l'hôte y met");
        check(net::write(back) == bytes, "une seule écriture possible");
        if (n >= 60) continue;
        for (size_t cut = 0; cut < bytes.size(); ++cut) check(!net::read(bytes.substr(0, cut), "lune", back), "un dossier coupé se refuse");
        check(!net::read(bytes + '\0', "lune", back), "un dossier trop long aussi");
    }
    Trip t = invented(), same = t;
    std::string bytes = net::write(t);
    for (const int version : {0, bytes[0] + 1, 255}) {
        bytes[0] = char(version);
        check(!net::read(bytes, "lune", same) && dump(same) == dump(t), "un dossier de demain se refuse, sans rien toucher");
    }
    t.passage.record.health = std::numeric_limits<double>::infinity();
    t.passage.record.served = std::numeric_limits<double>::quiet_NaN();
    check(net::read(net::write(t), "lune", same) && same.passage.record.health == 0 && same.passage.record.served == 0, "un nombre impossible ne bloque pas un départ");
    t.passage.record.cooldowns = {{"finie", -3}, {"en_cours", 2}};
    check(net::read(net::write(t), "lune", same) && same.passage.record.cooldowns.size() == 1, "une recharge finie ne voyage pas");
}

// Un dossier de chaque version déjà servie, écrit une fois pour toutes dans tests/net/dossier_v1.txt, puis v2... : ses octets, puis
// ce qu'ils disent. Pendant une mise à jour, les gens en route en portent un. Ces fichiers ne se refont jamais.
static void yesterday(const std::string& folder) {
    chapter = "dossiers d'hier";
    const int now = net::write(Trip())[0];
    for (int version = 1; version <= now; ++version) {
        const std::string path = folder + "/dossier_v" + std::to_string(version) + ".txt";
        std::ifstream file(path);
        std::string line, bytes;
        if (!std::getline(file, line)) {
            Trip t;
            std::string text;
            do text = dump(t = invented()); while (text.find("=\n") != std::string::npos);  // aucun champ vide
            for (const char c : net::write(t)) { char b[3]; std::snprintf(b, sizeof b, "%02x", unsigned(uint8_t(c))); bytes += b; }
            check(false, path + " manque. Ses lignes, à enregistrer une fois pour toutes :\n" + bytes + "\n" + text);
            continue;
        }
        for (size_t i = 0; i + 1 < line.size(); i += 2) bytes += char(std::stoi(line.substr(i, 2), nullptr, 16));
        Trip t;
        check(bytes[0] == version && net::read(bytes, "lune", t), path + " se lit encore");
        const std::string text = "\n" + dump(t);
        int lines = 0;
        for (; std::getline(file, line); ++lines) check(text.find("\n" + line + "\n") != std::string::npos, path + " a changé de sens : " + line.substr(0, 200));
        check(lines > 50, path + " dit tout");
    }
}

static net::Hero card(const char* body = "bow", int level = 12) {
    net::Hero h;
    h.name = "Lune", h.body = body, h.school = "blade", h.voie = "yin", h.look = std::string("\x01\x00\x7f", 3), h.level = uint16_t(level);
    return h;
}

// Le chemin entier : une zone, des octets, une autre zone. Tout suit : blessure, recharges, quête en cours, ouvrage sur l'établi.
static void travelled(const Library& lib) {
    chapter = "d'une zone à l'autre";
    Table a(lib, 5, {}, nullptr), b(lib, 6, {}, nullptr);
    a.realm.epoch = 1.8e9;
    std::string error;
    std::vector<std::string> lost;
    Id me = net::arrive(a.realm, "lune", card(), nullptr, {3, 4, 0}, true, lost, error);
    check(me && lost.empty(), "première arrivée, sans dossier : " + error);
    const Record* r = a.realm.record("lune");
    check(r->hero == "bow" && r->class_id == "blade" && r->story.voie == "Yin" && r->level == 12 && r->look.size() == 3 && r->name == "Lune", "tout vient de sa fiche");
    check(a.realm.ledger.gold("c:lune") == lib.starting_gold, "et sa bourse de départ");
    a.wait(20);
    Record& live = RealmProbe::record(a.realm, "lune");
    const StoryQuest& quest = lib.story.quests().front();
    live.story.active[quest.id] = {lib.story.quests().front().steps.back().id, 1};
    live.story.flags = {"ch1_lamp_kept", "ch1_lamp_given"};
    live.touched["q.x"] = {"coffre", "porte"};
    live.taken = {"chest_refuge"};
    live.drunk["tide_flask"] = 1.8e9 + 3;
    live.purse = {20833, 77, 9, 2976, 300, .25};
    check(a.realm.ledger.apply({{"", "c:lune", lib.potion, 4, "essai"}, {"", "b:c:lune", "", 321, "essai"}, {"", "v:lune", "keel_plate", 2, "essai"}, {"", "m:lune", "keel_plate", 3, "essai"}}, error), error);
    Unit& body = RealmProbe::unit(a.realm, me);
    body.cooldowns["ab_axe_3"] = a.realm.now() + 17;
    body.remedy_ready = a.realm.now() + 33;
    a.wait(5);
    body.hp = body.hp_max * .4;

    Trip seen, gone, back;
    check(net::copy(a.realm, "lune", seen.passage), "copie en jeu");
    a.realm.leave(me);
    check(a.realm.depart("lune", gone.passage, error), "départ : " + error);
    check(dump(seen) == dump(gone), "une copie prise en jeu vaut ce que le départ rend :\n" + dump(seen) + "\n" + dump(gone));
    check(!net::copy(a.realm, "lune", seen.passage), "personne à copier");
    const std::string bytes = net::write(gone);
    check(net::read(bytes, "lune", back), "relu");
    b.wait(7);
    me = net::arrive(b.realm, "lune", card("bow", 13), &back.passage, {}, true, lost, error);
    check(me && lost.empty() && b.realm.ledger.audit().empty(), "arrivée : " + error + (lost.empty() ? "" : " " + lost[0]));
    r = b.realm.record("lune");
    check(r->level == 13 && r->story.level == 13 && r->hero == "bow", "le niveau et le corps viennent de la fiche");
    check(r->story.active.count(quest.id) && r->story.flags.size() == 2 && r->touched.at("q.x").size() == 2 && r->taken.size() == 1 && r->purse.week_gold == 300, "son histoire suit");
    check(b.realm.ledger.gold("b:c:lune") == 321 && b.realm.ledger.count("v:lune", "keel_plate") == 2 && b.realm.ledger.count("m:lune", "keel_plate") == 3, "et ses affaires, chacune à sa place");
    check(b.realm.ledger.gold("c:lune") == lib.starting_gold, "sans deuxième bourse de départ");
    const Unit& there = RealmProbe::unit(b.realm, me);
    same(there.hp / there.hp_max, .4, 1e-9, "sa blessure aussi");
    same(there.cooldowns.at("ab_axe_3") - b.realm.now(), 12, .1, "sa recharge garde ce qu'il lui restait");
    same(there.remedy_ready - b.realm.now(), 28, .1, "celle du remède");

    // Parti pendant qu'il était à terre : il se relève là où l'on dit.
    RealmProbe::unit(b.realm, me).hp = 0;
    RealmProbe::unit(b.realm, me).alive = false;
    b.realm.leave(me);
    check(b.realm.depart("lune", gone.passage, error) && gone.passage.record.down, "parti à terre");
    check(net::read(net::write(gone), "lune", back), "relu");
    me = net::arrive(a.realm, "lune", card(), &back.passage, {9, 9, 0}, true, lost, error);
    check(me && a.realm.unit(me)->alive && a.realm.body(me)->at.x == 9, "debout, à l'endroit choisi");
    check(!net::arrive(a.realm, "lune", card(), &back.passage, {}, true, lost, error) && error == "Personnage déjà en jeu", "jamais deux corps");
    a.realm.leave(me);
    me = net::arrive(a.realm, "lune", card("dragon"), &back.passage, {}, true, lost, error);
    check(me && a.realm.record("lune")->hero == "blade" && a.realm.ledger.audit().empty(), "ce que la zone gardait laisse la place au dossier");
}

// D'une version du jeu à la suivante : ce qui a disparu des règles s'en va, le reste demeure.
static void outdated(const Library& lib) {
    chapter = "règles changées";
    std::string error;
    const auto enter = [&](Passage p, std::vector<std::string>& lost) {
        Table t(lib, 7, {}, nullptr);
        const Id me = net::arrive(t.realm, "lune", card(), &p, {}, true, lost, error);
        check(me && t.realm.ledger.audit().empty(), "entrée : " + error);
        t.wait(.5);
        Passage out;
        check(net::copy(t.realm, "lune", out), "copie");
        return out;
    };
    Passage p;
    p.record.key = "lune", p.record.class_id = "axe", p.record.story.voie = "Kwang";
    p.items["c:lune"] = {{lib.potion, 2}, {"objet_disparu", 1}};
    p.items["w:lune"] = {{lib.starters.at("axe").at("weapon"), 1}};
    p.items["m:lune"] = {{"keel_plate", 3}};
    p.record.craft.work.recipe = "recette_disparue";
    p.record.story.active = {{"q_disparue", {"pas", 0}}, {lib.story.quests().front().id, {"pas_disparu", 1}}};
    p.record.story.flags = {"ch1_lamp_kept"};
    p.record.flask = "fiole_disparue";
    std::vector<std::string> lost;
    Passage out = enter(p, lost);
    check(lost.size() == 5, "cinq choses ont disparu, pas " + std::to_string(lost.size()));
    check(out.items["c:lune"] == std::map<std::string, int64_t>{{lib.potion, 2}, {"keel_plate", 3}}, "les matières de l'ouvrage reviennent dans le sac");
    check(out.record.class_id == "axe" && out.record.story.flags.size() == 1 && out.record.story.active.empty() && out.items["w:lune"].size() == 1, "le reste demeure");

    lost.clear();
    p = Passage();
    p.record.key = "lune", p.record.class_id = "axe", p.record.story.voie = "Kwang";
    p.items["w:lune"] = {{lib.starters.at("axe").at("weapon"), 1}, {lib.starters.at("staff").at("weapon"), 1}};
    p.record.ranks["axe"]["ab_axe_1"] = 99;
    out = enter(p, lost);
    check(lost.size() == 1 && out.items["w:lune"].empty() && out.items["c:lune"].size() == 2 && out.record.ranks.empty(), "une tenue impossible retourne dans le sac");
    lost.clear();
    p.record.class_id = "école_disparue", p.record.story.voie = "Voie_disparue";
    out = enter(p, lost);
    check(out.record.class_id == "blade" && out.record.story.voie == "Yin", "école ou voie disparue : celles de la fiche");
    lost.clear();
    p.gold["c:lune"] = -5;
    out = enter(p, lost);
    check(!lost.empty() && out.gold["c:lune"] == lib.starting_gold, "un compte impossible : tout le dossier est refusé, et la personne entre quand même");
}

// Dossiers abîmés, puis joués pour de bon : ni arrêt, ni écart de compte.
static void spoiled(const Library& lib, int rounds) {
    chapter = "dossier abîmé";
    Table t(lib, 8, {}, nullptr);
    std::string error;
    std::vector<std::string> lost;
    Trip good;
    Record& r = good.passage.record;
    r.key = "lune", r.class_id = "staff", r.story.voie = "Voyageur";
    r.cooldowns = {{"ab_staff_1", 3}, {"ab_staff_2", 8}};
    r.story.active[lib.story.quests().front().id] = {lib.story.quests().front().steps.front().id, 0};
    r.craft.made = {{"forge", 12}};
    good.passage.items["c:lune"] = {{lib.potion, 5}, {"keel_plate", 7}};
    good.passage.gold["c:lune"] = 250;
    const std::string bytes = net::write(good);
    int read = 0, inside = 0;
    for (int n = 0; n < rounds; ++n) {
        std::string bad = bytes;
        for (int k = 1 + roll(3); k > 0; --k) bad[size_t(roll(int(bad.size())))] = char(roll(256));
        Trip trip;
        if (!net::read(bad, "lune", trip)) continue;
        ++read;
        check(!net::write(trip).empty(), "ce qui se lit se réécrit");
        const Id me = net::arrive(t.realm, "lune", card(), &trip.passage, trip.at, true, lost, error);
        if (!me) { check(t.realm.ledger.audit().empty(), "livre juste après un refus"); continue; }
        ++inside;
        for (int k = 0; k < 3; ++k) t.turn();
        if (n % 2) t.realm.cast(me, t.realm.unit(me)->stats.abilities[0].id);
        t.turn();
        t.realm.leave(me);
        check(t.realm.ledger.audit().empty(), "livre juste");
    }
    check(read > rounds / 20 && inside > read / 2, std::to_string(read) + " relus, " + std::to_string(inside) + " entrés sur " + std::to_string(rounds));
}

// Une année de jeu : toute l'histoire finie, chaque coffre ouvert, 250 objets différents dans le sac et 60 au coffre.
static void heaviest(const Library& lib, const std::map<std::string, std::string>& tables) {
    chapter = "le plus lourd dossier";
    Trip t;
    Record& r = t.passage.record;
    r.key = "lune", r.class_id = "axe", r.story.voie = "Kwang";
    for (auto& q : lib.story.quests()) {
        r.story.done.insert(q.id);
        r.story.items.insert(r.story.items.end(), q.reward_items.begin(), q.reward_items.end());
        if (r.story.active.size() < 30) r.story.active[q.id] = {q.steps.back().id, 3};
    }
    for (auto& table : tables) {  // chaque drapeau que les dialogues posent
        if (table.first.rfind("quest_scripts/", 0) != 0) continue;
        for (size_t at = 0; (at = table.second.find("\"sets\"", at)) != std::string::npos; ++at) {
            const size_t open = table.second.find('[', at), shut = table.second.find(']', at);
            for (size_t a = open; (a = table.second.find('"', a)) < shut;) { const size_t z = table.second.find('"', a + 1); r.story.flags.insert(table.second.substr(a + 1, z - a - 1)); a = z + 1; }
        }
    }
    for (auto& place : lib.places) for (auto& f : place.fixtures) r.taken.insert(f.key);
    for (auto& i : lib.items) {
        auto &bag = t.passage.items["c:lune"], &vault = t.passage.items["v:lune"];
        if (bag.size() < 250 && roll(2)) bag[i.first] = 99; else if (vault.size() < 60) vault[i.first] = 20;
    }
    for (auto& c : lib.starters) for (int n = 1; n <= 9; ++n) { r.ranks[c.first]["ab_" + c.first + "_" + std::to_string(n)] = 5; r.cooldowns["ab_" + c.first + "_" + std::to_string(n)] = 30; }
    const size_t size = net::write(t).size();
    std::printf("une année de jeu : %zu octets sur 16384, %zu drapeaux, %zu quêtes, %zu objets\n", size, r.story.flags.size(), r.story.done.size(), t.passage.items["c:lune"].size() + t.passage.items["v:lune"].size());
    check(size > 4000 && size < 16384 * 3 / 4, std::to_string(size) + " octets : plus assez de marge");
    for (auto& i : lib.items) t.passage.items["c:lune"][i.first] = 99;
    std::printf("avec chaque objet du jeu dans le sac : %zu octets\n", net::write(t).size());
    for (int n = 0; n < 4000; ++n) r.story.flags.insert("drapeau_invente_" + std::to_string(n));
    check(net::write(t).empty(), "trop gros pour un message : on le sait avant de l'envoyer");
}

int main(int argc, char** argv) {
    if (argc < 3) return 2;
    const auto tables = read_tables(argv[1]);
    Library lib;
    std::string error;
    if (!lib.load(tables, error)) { std::printf("ECHEC lecture : %s\n", error.c_str()); return 1; }
    written();
    yesterday(argv[2]);
    travelled(lib);
    outdated(lib);
    spoiled(lib, 20000);
    heaviest(lib, tables);
    std::printf(failures ? "%d échec(s)\n" : "dossier : tout est juste\n", failures);
    return failures ? 1 : 0;
}
