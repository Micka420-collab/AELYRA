// La Trame dans une zone : un arbre se gagne avec le niveau, se change au calme, et rien ne le prend.
// Ni la mort, ni la perte de tout ce qu'on porte, ni un départ, ni une autre école. Et aucune demande ne donne un point de trop.
//   trame_test <design/data> [graine]
#include "combat/talents.h"
#include "zone/table_test.h"

static const Camp kGuard{"garde", "ash_guard", "orea_underways", 0, 0, 0, 0, 500, 1, 0};
static const char* const kSealed = "La Trame ne se recoud pas ici";
static const char* const kBusy = "Impossible en combat";

// Trois arbres entiers du niveau 24, permis à chaque classe : un par branche, avec un pas dans une autre.
static const char* const kDeep[] = {"3312121211211100000000000000001", "00000000003312121211211100000001", "211100000000000000003312121211001"};

static Reply weave(Table& t, Id who, const std::string& cls, const std::string& code) { return t.realm.request(who, "weave", {cls, code}); }
static std::string tree_of(const Table& t, const char* key, const std::string& cls) {
    const auto& all = t.realm.record(key)->talents;
    const auto it = all.find(cls);
    return it == all.end() ? "" : it->second;
}

// La fiche attendue, calculée à part : ce que la personne porte et sait, plus l'arbre et la garde que l'essai a notés de son côté.
static Stats sheet(const Library& lib, const Table& t, const char* key, const std::string& code, const std::string& ward = {}) {
    const Record& r = *t.realm.record(key);
    Build b;
    b.class_id = r.class_id;
    b.voie = lib.voies.at(r.story.voie);
    b.level = r.level;
    for (auto& i : t.realm.ledger.content(r.worn())) b.gear[lib.slots.at(i.first)] = i.first;
    if (r.ranks.count(r.class_id)) b.ranks = r.ranks.at(r.class_id);
    if (r.mutations.count(r.class_id)) b.mutations = r.mutations.at(r.class_id);
    b.talents = code;
    Stats out;
    std::string error;
    check(lib.reference.character(b, out, error), std::string(key) + " : " + error);
    if (!ward.empty()) out.affinity_taken.emplace(ward, 1).first->second *= lib.belt.ward_taken;
    return out;
}

// Le combattant vaut exactement sa fiche : vie, force, pas, armure, souffle, résistances, techniques, et les points qui s'éveillent.
static bool matches(const Unit& u, const Stats& want) {
    const Stats& have = u.stats;
    bool same = u.hp_max == want.hp && u.power == want.power && have.speed == want.speed && have.armor == want.armor && have.endurance_max == want.endurance_max &&
                have.level == want.level && have.affinity_taken == want.affinity_taken && have.abilities.size() == want.abilities.size() && !have.talents == !want.talents;
    for (size_t i = 0; same && i < want.abilities.size(); ++i) {
        const Ability &a = have.abilities[i], &b = want.abilities[i];
        same = a.id == b.id && a.power == b.power && a.cooldown == b.cooldown && a.cost == b.cost && a.poise == b.poise && a.effects.size() == b.effects.size();
    }
    if (!same || !want.talents) return same;
    for (size_t i = 0; i < want.talents->on.size(); ++i) same = same && have.talents->on[i].size() == want.talents->on[i].size();
    return same && have.talents->stats == want.talents->stats;
}

// Une vraie mort : une créature l'achève, et la zone l'annonce.
static void slain(Table& t, Id me) {
    const int before = t.count("death");
    for (int i = 0; i < 20 * 60 && t.realm.unit(me)->alive; ++i) {
        raw(t, me).hp = 1e-3;
        raw(t, me).shield = 0;
        t.turn();
    }
    check(!t.realm.unit(me)->alive && t.count("death") == before + 1, "une vraie mort");
}

// Tout ce qui se porte ou se transporte s'en va, comme un baluchon que personne n'ira rechercher.
static void stripped(Table& t, const char* key) {
    std::string error;
    const Record& r = *t.realm.record(key);
    for (const std::string& holder : {r.bag(), r.worn()}) {
        std::vector<Transfer> moves;
        for (auto& i : t.realm.ledger.content(holder)) moves.push_back({holder, "", i.first, i.second, "death"});
        if (const int64_t gold = t.realm.ledger.gold(holder)) moves.push_back({holder, "", "", gold, "death"});
        check(t.realm.ledger.apply(moves, error), error);
        check(t.realm.ledger.content(holder).empty() && t.realm.ledger.gold(holder) == 0, "il ne reste rien dans " + holder);
    }
}

// ---------------------------------------------------------------- rien ne prend un arbre

static void kept(const Library& lib) {
    chapter = "quinze départs";
    int starts = 0;
    for (auto& kit : lib.starters) for (auto& voie : lib.voies) {
        const std::string cls = kit.first, code = kDeep[starts++ % 3], who = cls + " " + voie.first;
        Table t(lib, 1, puppets(), nullptr);
        t.realm.shrine = {200, 0, 0};
        put(t, kGuard);
        Id me = t.join("lune", cls.c_str(), voie.first.c_str(), {150, 0, 0}, true, 24);
        const double bare = raw(t, me).power + raw(t, me).hp_max + raw(t, me).stats.armor;
        accepted(weave(t, me, cls, code), who);
        check(raw(t, me).power + raw(t, me).hp_max + raw(t, me).stats.armor > bare, who + " : l'arbre rend plus fort");
        const auto whole = [&](const std::string& when) {
            check(tree_of(t, "lune", cls) == code && t.realm.record("lune")->level == 24, who + " : arbre ou niveau changé, " + when);
            check(matches(raw(t, me), sheet(lib, t, "lune", code)), who + " : la fiche ne suit plus l'arbre, " + when);
        };
        whole("arbre posé");
        t.realm.steer(me, {1.5, 0, 0}, -1, 0, 0, 0);
        slain(t, me);
        whole("à terre");
        t.wait(lib.rules.rise_wait + .1);
        accepted(t.realm.request(me, "rise", {}), who + " : se relever");
        whole("relevé");
        check(raw(t, me).endurance == raw(t, me).stats.endurance_max, who + " : souffle plein en se relevant");
        // Partir à terre, puis revenir sans plus rien sur soi.
        t.realm.steer(me, {1.5, 0, 0}, -1, 0, 0, 0);
        slain(t, me);
        t.realm.leave(me);
        stripped(t, "lune");
        me = t.join("lune", cls.c_str(), voie.first.c_str(), {150, 0, 0}, true, 1);
        whole("revenu sans rien");
        refused(weave(t, me, cls, code), "Ton arbre est déjà ainsi", who + " : le même arbre");
    }
    check(starts == 15, "quinze départs : " + std::to_string(starts));

    chapter = "un arbre par école";
    Table t(lib, 1, {}, nullptr);
    const Id me = t.join("lune", "blade", "Kwang", {}, false, 24);
    std::map<std::string, std::string> trees;
    int n = 0;
    give(t, "lune", "", 5000);
    for (auto& kit : lib.starters) if (kit.first != "blade") give(t, "lune", kit.second.at("weapon"), 1);
    for (int round = 0; round < 2; ++round) for (auto& kit : lib.starters) {
        const std::string &cls = kit.first, &weapon = kit.second.at("weapon");
        if (t.realm.record("lune")->class_id != cls) accepted(t.realm.request(me, "equip", {weapon}), "prendre " + weapon);
        check(tree_of(t, "lune", cls) == trees[cls] && matches(raw(t, me), sheet(lib, t, "lune", trees[cls])), cls + " : retrouve son arbre");
        if (!round) {
            trees[cls] = kDeep[n++ % 3];
            accepted(weave(t, me, cls, trees[cls]), cls + " : poser son arbre");
        }
        for (auto& row : trees) check(tree_of(t, "lune", row.first) == row.second, row.first + " : arbre touché en changeant d'école");
        t.wait(.5);
    }
    // Oublier ses rangs, changer de voie ou de bottes : l'arbre n'est pas concerné.
    const std::string cls = t.realm.record("lune")->class_id, first = raw(t, me).stats.abilities.front().id;
    for (auto& ask : std::vector<std::pair<const char*, std::vector<std::string>>>{{"rank", {first}}, {"unequip", {"feet"}}, {"voie", {"Yin"}}, {"respec", {}}}) {
        accepted(t.realm.request(me, ask.first, ask.second), ask.first);
        check(tree_of(t, "lune", cls) == trees[cls] && matches(raw(t, me), sheet(lib, t, "lune", trees[cls])), std::string("arbre changé par ") + ask.first);
        t.wait(.2);
    }
    accepted(weave(t, me, cls, ""), "reprendre tous ses points");
    check(tree_of(t, "lune", cls).empty() && !raw(t, me).stats.talents && matches(raw(t, me), sheet(lib, t, "lune", "")), "plus aucun point posé");
    for (auto& row : trees) check(row.first == cls || tree_of(t, "lune", row.first) == row.second, row.first + " : arbre repris avec un autre");
}

// ---------------------------------------------------------------- un point par niveau, pas un de plus

static void earned(const Library& lib, const std::string& table) {
    chapter = "points gagnés";
    Json data;
    check(JsonReader::parse(table, data), "arbres lus");
    for (auto& row : data["records"].items) {
        const std::string cls = row["class_id"].str();
        std::map<std::string, size_t> place;
        for (auto& n : row["nodes"].items) place.emplace(n["id"].str(), place.size());
        // Chaque arbre conseillé se pose dans l'ordre, un point à chaque niveau, et jamais un point d'avance.
        const auto& patterns = row["patterns"].items;
        const auto& path = patterns[patterns.size() / 2]["path"].items;
        Table t(lib, 1, {}, nullptr);
        const Id me = t.join("lune", cls.c_str());
        std::string code(place.size(), '0');
        for (size_t level = 1; level <= path.size() + 1; ++level) {
            if (level > 1) {
                check(t.realm.raise("lune", int(level), t.error), t.error);
                t.turn();
                check(tree_of(t, "lune", cls) == Trame::tidy(code) && matches(raw(t, me), sheet(lib, t, "lune", code)), cls + " : gagner un niveau garde l'arbre et recalcule la fiche");
                ++code[place.at(path[level - 2].str())];
                accepted(weave(t, me, cls, code), cls + " niveau " + std::to_string(level));
            }
            std::string more = code;
            ++more[place.at(path[std::min(level - 1, path.size() - 1)].str())];
            const Reply early = weave(t, me, cls, more);
            check(!early.ok && tree_of(t, "lune", cls) == Trame::tidy(code), cls + " niveau " + std::to_string(level) + " : un point d'avance accepté");
            t.wait(.2);
        }
        check(path.size() == 23, cls + " : vingt-trois points au niveau 24");
    }
    // Plusieurs niveaux d'un coup, pendant un geste : la fiche suit dès qu'il finit. Et un niveau ne se perd pas.
    Table t(lib, 1, {}, nullptr);
    const Id me = t.join("lune", "staff", "Yin", {}, false, 12);
    accepted(weave(t, me, "staff", "3311"), "arbre");
    const Spot ground{3, 0, 0};
    fresh(t, me);
    accepted(t.realm.cast(me, "ab_staff_6", 0, &ground), "incanter");
    check(raw(t, me).acting && t.realm.raise("lune", 20, t.error), t.error);
    t.wait(3);
    check(raw(t, me).stats.level == 20 && matches(raw(t, me), sheet(lib, t, "lune", "3311")), "huit niveaux d'un coup");
    check(!t.realm.raise("lune", 19, t.error) && t.realm.record("lune")->level == 20, "perdre un niveau");
    // Absent, on gagne un niveau sans rien perdre non plus.
    t.realm.leave(me);
    check(t.realm.raise("lune", 24, t.error), t.error);
    const Id back = t.join("lune", "staff", "Yin", {}, false, 1);
    check(raw(t, back).stats.level == 24 && matches(raw(t, back), sheet(lib, t, "lune", "3311")), "niveau gagné pendant l'absence");
    // En plein bond, le coup n'est pas encore parti : la fiche attend qu'on retombe, sinon la zone frappe avec une technique oubliée.
    Table air(lib, 1, {}, nullptr);
    const Id axe = air.join("lune", "axe", "Kwang", {}, false, 12);
    accepted(weave(air, axe, "axe", "3311"), "arbre");
    fresh(air, axe);
    accepted(air.realm.cast(axe, "ab_axe_4", 0, &ground), "bondir");
    check(raw(air, axe).landing && !raw(air, axe).acting && air.realm.raise("lune", 20, air.error), air.error);
    air.turn();
    check(raw(air, axe).landing && raw(air, axe).stats.level == 12, "la fiche attend la fin du bond");
    air.wait(1);
    check(!raw(air, axe).landing && air.count("land") == 1 && raw(air, axe).stats.level == 20 && matches(raw(air, axe), sheet(lib, air, "lune", "3311")), "un niveau gagné en plein bond");
}

// Le niveau monte aussi en jouant : la bête qui donne le dernier point d'expérience donne le niveau, et le point à coudre arrive avec lui.
static void played(const Library& lib) {
    chapter = "niveau gagné en jouant";
    Table t(lib, 1, {}, nullptr);
    put(t, {"garde", "ash_guard", "orea_underways", 0, 0, 0, 0, 500, 1, 9});
    Id me = t.join("lune", "blade", "Kwang", {40, 0, 0}, false, 9);
    accepted(weave(t, me, "blade", "3311"), "huit points au niveau 9");
    refused(weave(t, me, "blade", "33111"), "Points insuffisants", "un neuvième");
    RealmProbe::record(t.realm, "lune").growth.points = lib.growth.needed(10) - 1;
    check(t.go(me, -1.5, 0), "aller à la bête");
    for (int i = 0; i < 200 && t.realm.record("lune")->level == 9; ++i) {
        const Id foe = t.prey(me);
        if (foe) finish(raw(t, foe));
        fresh(t, me);
        t.realm.cast(me, "ab_sword_1", foe);
        t.turn();
    }
    check(t.realm.record("lune")->level == 10 && t.count("level") == 1 && tree_of(t, "lune", "blade") == "3311", "le niveau monte en jouant, et l'arbre reste");
    refused(weave(t, me, "blade", "33111"), kBusy, "le combat vient de finir");
    for (int i = 0; i < 20 * 60 && t.realm.fighting(me); ++i) t.turn();
    check(matches(raw(t, me), sheet(lib, t, "lune", "3311")), "la fiche du niveau 10, avec l'arbre du niveau 9");
    accepted(weave(t, me, "blade", "33111"), "le neuvième point arrive avec le niveau 10");
    // Un fait constaté pendant l'absence fait monter aussi, sans toucher à l'arbre.
    t.realm.leave(me);
    RealmProbe::record(t.realm, "lune").growth.points = lib.growth.needed(11) - 1;
    check(t.realm.learn("lune", "ruin", "une stèle", 0, t.error) && t.realm.record("lune")->level == 11, "niveau 11 pendant l'absence : " + t.error);
    me = t.join("lune", "blade", "Kwang", {40, 0, 0}, false, 1);
    check(matches(raw(t, me), sheet(lib, t, "lune", "33111")), "de retour, plus fort et avec son arbre");
    accepted(weave(t, me, "blade", "331111"), "le dixième point");
    // Ce point gagné en jouant tient comme les autres : ni une mort, ni une autre arme ne le reprennent.
    const std::string blade = lib.starters.at("blade").at("weapon"), axe = lib.starters.at("axe").at("weapon");
    give(t, "lune", axe, 1);
    accepted(t.realm.request(me, "equip", {axe}), "prendre la hache");
    put(t, {"autre_garde", "ash_guard", "orea_underways", 80, 0, 0, 0, 500, 1, 9});
    check(t.go(me, 78.5, 0), "aller à l'autre bête");
    slain(t, me);
    t.wait(lib.rules.rise_wait + .1);
    accepted(t.realm.request(me, "rise", {}), "se relever");
    for (int i = 0; i < 20 * 60 && t.realm.fighting(me); ++i) t.turn();
    accepted(t.realm.request(me, "equip", {blade}), "reprendre l'épée");
    check(t.realm.record("lune")->level == 11 && tree_of(t, "lune", "blade") == "331111" && matches(raw(t, me), sheet(lib, t, "lune", "331111")), "mort et autre arme : niveau et arbre entiers");
}

// ---------------------------------------------------------------- demandes refusées

static void refusals(const Library& lib) {
    chapter = "arbre refusé";
    Table t(lib, 1, {}, nullptr);
    const Id me = t.join("lune", "staff", "Yin", {}, false, 12);  // onze points
    accepted(weave(t, me, "staff", "3311"), "un premier arbre");
    t.turn();
    int moves = 0;
    t.realm.ledger.journal = [&](double, const Transfer&) { ++moves; };
    const uint32_t revision = t.realm.record("lune")->revision;
    const Stats before = raw(t, me).stats;
    const auto never = [&](const std::vector<std::string>& ask, const char* why) {
        refused(t.realm.request(me, "weave", ask), why, "« " + (ask.empty() ? std::string() : ask.back()) + " »");
        check(t.realm.record("lune")->revision == revision && tree_of(t, "lune", "staff") == "3311" && t.realm.record("lune")->talents.size() == 1 && matches(raw(t, me), before), "rien n'a bougé");
        t.wait(.15);
    };
    // Mal formée, pour une autre école, ou illisible.
    never({}, "Demande mal formée");
    never({"staff"}, "Demande mal formée");
    never({"staff", "1", "1"}, "Demande mal formée");
    never({"staff", std::string(81, '1')}, "Demande mal formée");
    for (const char* cls : {"axe", "", "Staff", "staff ", "tr_staff"}) never({cls, "1"}, "Cet arbre est celui d’une autre école");
    for (const std::string& code : {std::string("x"), std::string("1 "), std::string(" 1"), std::string("-1"), std::string("+1"), std::string("1.0"), std::string("1e1"), std::string("0x1"), std::string("\xD9\xA1"),
                                    std::string("1\0" "1", 3), std::string("1\n"), std::string("/"), std::string(":"), std::string(33, '0') + "1", std::string(40, '0') + "1"}) never({"staff", code}, "Patron illisible");
    // Lisible, mais interdit à ce niveau.
    never({"staff", "4"}, "Rang trop haut");
    never({"staff", "9"}, "Rang trop haut");
    never({"staff", "331311"}, "Points insuffisants");
    never({"staff", "001"}, "Il faut d’abord 3 points dans cette branche");
    never({"staff", "3313001"}, "Ce point s’ouvre au niveau 13");
    never({"staff", std::string(30, '0') + "1"}, "Ce point s’ouvre au niveau 13");
    never({"staff", "3311"}, "Ton arbre est déjà ainsi");
    never({"staff", "33110000"}, "Ton arbre est déjà ainsi");
    // Au mauvais moment : en combat, en plein geste, en plein élan, en récupération, à terre.
    hero(t, me).fought = t.realm.now();
    never({"staff", "33"}, kBusy);
    never({"staff", ""}, kBusy);
    hero(t, me).fought = -99;
    const Spot ground{3, 0, 0};
    fresh(t, me);
    accepted(t.realm.cast(me, "ab_staff_6", 0, &ground), "incanter");
    check(raw(t, me).acting, "en plein geste");
    never({"staff", "33"}, kBusy);
    t.wait(3);
    fresh(t, me);
    accepted(t.realm.dodge(me, 1, 0), "esquiver");
    check(raw(t, me).dashing, "en plein élan");
    never({"staff", "33"}, kBusy);
    t.wait(1);
    fresh(t, me).busy_until = t.realm.now() + 1;
    never({"staff", "33"}, kBusy);
    t.wait(1);
    raw(t, me).alive = false;
    refused(weave(t, me, "staff", "33"), "Tu es à terre", "à terre");
    raw(t, me).alive = true;
    // Donjon commencé, terrain de combat : l'arbre attend, le reste non.
    t.realm.sealed = true;
    never({"staff", "33"}, kSealed);
    never({"staff", ""}, kSealed);
    accepted(t.realm.request(me, "unequip", {"feet"}), "ôter ses bottes dans un donjon");
    check(tree_of(t, "lune", "staff") == "3311", "arbre gardé en ôtant ses bottes");
    const int paid = moves;
    check(paid == 1, "une paire de bottes, un mouvement");
    t.realm.sealed = false;
    t.turn();
    t.seen.clear();
    const Reply done = weave(t, me, "staff", "330000");
    accepted(done, "au calme, l'arbre change");
    t.turn();
    check(done.what == "weave" && t.count("refit") == 1 && t.last("refit")->who == me, "tenue annoncée");
    check(moves == paid && t.realm.record("lune")->revision == revision + 2 && tree_of(t, "lune", "staff") == "33", "gratuit, noté une fois, zéros de la fin oubliés");

    // Deux maîtres-points : il faudrait le niveau 60 pour seulement les payer, et la règle refuse encore.
    Table m(lib, 1, {}, nullptr);
    const Id master = m.join("lune", "staff", "Yin", {}, false, lib.reference.rules.level_max);
    std::string both(33, '0');
    const Trame::Tree& tree = *lib.reference.trame->tree("staff");
    for (size_t i = 0; i < tree.nodes.size(); ++i) if (tree.nodes[i].branch == 0 || tree.nodes[i].branch == 1) both[i] = tree.nodes[i].kind == Knot::Stitch ? '3' : '1';
    refused(weave(m, master, "staff", both), "Un seul maître-point à la fois", "deux maîtres-points");
    // Changer d'arbre compte dans le débit de demandes : on ne charge pas la zone en tissant sans fin.
    m.wait(3);
    int through = 0, flooded = 0;
    for (int i = 0; i < 200; ++i) { const Reply r = weave(m, master, "staff", i % 2 ? "3" : "33"); through += r.ok; flooded += r.why == "Trop de demandes"; }
    check(through == int(lib.rules.requests_burst) && flooded == 200 - through, "demandes passées : " + std::to_string(through) + ", arrêtées : " + std::to_string(flooded));
}

// ---------------------------------------------------------------- rien ne passe d'un arbre à l'autre

static void swapped(const Library& lib) {
    chapter = "ancien arbre";
    {   // Ce que l'ancien arbre a donné s'en va avec lui. Ce que les autres ont posé reste, et aucune attente ne s'efface.
        Table t(lib, 3, {}, nullptr);
        const Id me = t.join("lune", "necromancer", "Yin", {}, false, 24);
        accepted(weave(t, me, "necromancer", kDeep[0]), "les Rappelés");
        for (int i = 0; i < 200 && t.realm.bodies().size() < 2; ++i) { raw(t, me).gauge = raw(t, me).stats.gauge_max; t.realm.cast(me, "ab_bell_3"); t.turn(); }
        check(t.realm.bodies().size() == 2, "une invocation");
        t.wait(1);
        Unit& u = raw(t, me);
        u.hp = u.hp_max / 2;
        u.gauge = 3;
        u.shield = 50;
        u.shield_until = t.realm.now() + 60;
        u.statuses = {StatusRow{St::Empower, .45, t.realm.now() + 60, u.uid, 0, 1e9}, StatusRow{St::Slow, .3, t.realm.now() + 60, 9999, 0, 1e9}};
        u.cooldowns["ab_bell_8"] = u.cooldowns["necromancer_called_5"] = t.realm.now() + 60;
        u.potion_ready = t.realm.now() + 60;
        const auto waits = u.cooldowns;
        accepted(weave(t, me, "necromancer", kDeep[1]), "l'Encre");
        check(t.realm.bodies().size() == 1 && u.gauge == 0 && u.shield == 0 && !u.has(St::Empower) && u.has(St::Slow), "invocation, jauge, bouclier et bienfait perdus, entrave gardée");
        check(u.cooldowns == waits && u.potion_ready > t.realm.now() + 59, "toutes les attentes gardées");
        same(u.hp / u.hp_max, .5, 1e-12, "la même part de vie");
    }
    {   // Un arbre qui donne du souffle n'en laisse pas à celui qui n'en donne pas.
        Table t(lib, 3, {}, nullptr);
        const Id me = t.join("lune", "axe", "Kwang", {}, false, 12);
        accepted(weave(t, me, "axe", std::string(20, '0') + "3"), "du souffle en plus");
        const double most = raw(t, me).stats.endurance_max;
        t.wait(10);
        check(most > lib.reference.rules.endurance_max && raw(t, me).endurance == most, "souffle plein : " + std::to_string(raw(t, me).endurance));
        accepted(weave(t, me, "axe", ""), "reprendre ses points");
        check(raw(t, me).endurance == lib.reference.rules.endurance_max, "souffle de trop : " + std::to_string(raw(t, me).endurance));
        // Et changer d'arbre ne rend pas celui qu'on vient de dépenser.
        fresh(t, me).endurance = 12;
        accepted(weave(t, me, "axe", "3"), "un point reposé");
        check(raw(t, me).endurance == 12, "souffle rendu par un changement d'arbre : " + std::to_string(raw(t, me).endurance));
    }
    {   // Changer d'arbre, d'école, ou partir et revenir ne rend pas un point plus tôt. Ici, une esquive donne un bouclier toutes les cinq secondes.
        Table t(lib, 3, {}, nullptr);
        Id me = t.join("lune", "bow", "Voyageur", {}, false, 24);
        const std::string code = "3311000000" "0000000000" "3311000000" "001", axe = lib.starters.at("axe").at("weapon"), bow = lib.starters.at("bow").at("weapon");
        give(t, "lune", axe, 1);
        accepted(weave(t, me, "bow", code), "Le Trait et le Courant");
        const auto leap = [&] {
            fresh(t, me).endurance = 100;
            accepted(t.realm.dodge(me, 1, 0), "esquive");
            const int before = t.count("stitch");
            t.wait(.6);
            return t.count("stitch") - before;
        };
        raw(t, me).cooldowns.clear();
        accepted(t.realm.dodge(me, 1, 0), "première esquive");
        t.wait(.6);
        const Note* n = t.last("stitch");
        check(n && n->who == me && n->what == "bow_seam_3" && t.count("stitch") == 1, "le point annoncé à son nom");
        const double ready = raw(t, me).cooldowns.at("bow_seam_3");
        accepted(weave(t, me, "bow", ""), "défaire");
        accepted(weave(t, me, "bow", code), "refaire");
        accepted(t.realm.request(me, "equip", {axe}), "prendre la hache");
        accepted(t.realm.request(me, "equip", {bow}), "reprendre l'arc");
        t.realm.leave(me);
        me = t.join("lune", "bow", "Voyageur", {}, false, 1);
        check(raw(t, me).cooldowns.at("bow_seam_3") == ready, "attente gardée partout");
        t.wait(.5);
        raw(t, me).endurance = 100;
        accepted(t.realm.dodge(me, 1, 0), "deuxième esquive");
        t.wait(.6);
        check(t.count("stitch") == 1, "éveillé trop tôt");
        t.wait(ready - t.realm.now());
        check(leap() == 1, "éveillé de nouveau, à l'heure");
    }
}

// ---------------------------------------------------------------- sols ouverts par un point

static void grounds(const Library& lib) {
    chapter = "hauteur d'un sol";
    for (bool kill : {false, true}) {  // un sol sous la cible, debout ou abattue par le même coup
        Table t(lib, 3, puppets(), nullptr);
        put(t, kGuard);
        const Id me = t.join("lune", "axe", "Kwang", {-1.5, 0, 0}, true, 24);
        accepted(weave(t, me, "axe", std::string(20, '0') + "331211111"), "l'Éboulis");
        t.wait(.2);
        const Id beast = only(t);
        t.realm.steer(beast, {0, 0, 1.2}, -1, 0, 0, 0);
        if (kill) finish(raw(t, beast));
        else raw(t, beast).hp = raw(t, beast).hp_max = 1e6;
        fresh(t, me);
        accepted(t.realm.cast(me, "ab_axe_6", beast), "frapper sur une marche");
        for (int i = 0; i < 60 && t.realm.pools().empty(); ++i) t.turn();
        const auto pools = t.realm.pools();
        check(pools.size() == 1 && pools[0].by == me && pools[0].at.x == 0 && pools[0].at.z == 1.2 && pools[0].radius == 3, kill ? "sol sous une créature abattue" : "sol sous une créature debout");
        check(raw(t, me).alive && t.last("stitch") && t.last("stitch")->what == "axe_slide_9", "le point annoncé");
        if (kill) continue;
        const int burns = t.count("damage");
        t.wait(2);
        check(t.count("damage") > burns, "le sol touche à sa hauteur");
        // Deux étages plus haut, il ne touche plus.
        t.realm.steer(beast, {0, 0, 6}, -1, 0, 0, 0);
        t.turn();
        const int after = t.count("damage");
        t.wait(1.2);
        check(t.count("damage") == after, "le sol touche à travers le plafond");
    }
}

// ---------------------------------------------------------------- ceinture et nuit

// Une garde adoucit, une fiole soigne, un arbre change la fiche : chacun fait son travail sans défaire celui des autres.
static void worn(const Library& lib) {
    chapter = "arbre et ceinture";
    const auto& first = *lib.belt.wards.begin();  // objet, affinité adoucie
    int n = 0;
    for (auto& kit : lib.starters) {
        const std::string &cls = kit.first, code = kDeep[n % 3], other = kDeep[(n + 1) % 3];
        ++n;
        Table t(lib, 1, {}, nullptr);
        t.realm.epoch = 1.8e9;
        Id me = t.join("lune", cls.c_str(), "Kwang", {}, false, 24);
        give(t, "lune", first.first, 2);
        give(t, "lune", lib.potion, 5);
        const auto whole = [&](const std::string& tree, const std::string& ward, const std::string& when) {
            check(tree_of(t, "lune", cls) == tree && matches(raw(t, me), sheet(lib, t, "lune", tree, ward)), cls + " : " + when);
        };
        accepted(weave(t, me, cls, code), cls);
        accepted(t.realm.request(me, "drink", {first.first}), cls + " : boire une garde");
        whole(code, first.second, "la garde s'ajoute à l'arbre");
        accepted(weave(t, me, cls, other), cls + " : changer d'arbre");
        whole(other, first.second, "la garde survit à un autre arbre, et ne compte qu'une fois");
        accepted(weave(t, me, cls, ""), cls + " : reprendre ses points");
        whole("", first.second, "la garde survit sans arbre");
        accepted(weave(t, me, cls, code), cls + " : les reposer");
        t.realm.leave(me);
        me = t.join("lune", cls.c_str(), "Kwang", {}, false, 1);
        whole(code, first.second, "partir et revenir garde les deux");

        // Une fiole rend sa part d'une vie que l'arbre a pu grandir. Ce n'est pas une technique : elle ne réveille aucun point.
        Unit& u = raw(t, me);
        u.hp = u.hp_max / 2;
        accepted(t.realm.potion(me), cls + " : boire une fiole");
        same(u.hp, u.hp_max * (.5 + lib.reference.rules.potion_ratio), 1e-6, cls + " : part de vie rendue");
        t.turn();
        check(t.count("drink") == 1 && !t.count("stitch"), cls + " : un point réveillé par une fiole");
        const double ready = u.potion_ready;
        accepted(weave(t, me, cls, other), cls + " : changer d'arbre après une fiole");
        check(u.potion_ready == ready && ready > t.realm.now() + 30, cls + " : recharge de fiole rendue par un arbre");
        u.hp = u.hp_max / 2;
        refused(t.realm.potion(me), "recharge", cls + " : une deuxième fiole");

        // La garde s'éteint, même en plein geste. L'arbre, lui, reste entier, et ses attentes aussi.
        u.cooldowns["un_point"] = t.realm.now() + 1e4;
        t.realm.epoch += lib.belt.ward_s;
        t.turn();
        check(t.realm.record("lune")->ward.empty(), cls + " : la garde est finie");
        whole(other, "", "il ne reste que l'arbre");
        check(u.cooldowns.count("un_point"), cls + " : attente effacée par la fin d'une garde");
    }

    // Sous un vrai coup, la garde et l'arbre se multiplient : ni l'un ni l'autre ne se perd.
    chapter = "arbre, garde et coup reçu";
    const auto blow = [&](const std::string& code, const std::string& drink) {
        Table t(lib, 7, {}, nullptr);
        put(t, Camp{"molosse", "cast_hound", "cindre_forges", 0, 0, 0, 0, 999, 1, 0});  // tout ce qu'il fait est de feu
        const Id me = t.join("lune", "axe", "Kwang", {30, 0, 0}, false, 24);
        if (!code.empty()) accepted(weave(t, me, "axe", code), "arbre");
        for (auto& w : lib.belt.wards) if (w.second == drink) { give(t, "lune", w.first, 1); accepted(t.realm.request(me, "drink", {w.first}), "garde"); }
        t.go(me, 1.5, 0);
        for (int i = 0; i < 20 * 60; ++i) {
            if (const Id foe = t.prey(me)) raw(t, foe).hp = raw(t, foe).hp_max;
            t.turn();
            if (const Note* hit = t.last("damage"); hit && hit->who == me && hit->amount > 0) return hit->amount + hit->absorbed;
            t.seen.clear();
        }
        check(false, "aucun coup reçu");
        return 0.0;
    };
    const double bare = blow("", ""), tree = blow(kDeep[0], "");
    std::string kind;
    for (auto& w : lib.belt.wards) if (blow("", w.second) < bare * .99) kind = w.second;
    check(!kind.empty(), "un coup qu'une garde adoucit");
    const double ward = blow("", kind), both = blow(kDeep[0], kind);
    check(tree < bare * .97, "l'arbre de protection protège : " + std::to_string(tree / bare));
    same(ward / bare, lib.belt.ward_taken, .001, "la garde seule");
    same(both / tree, lib.belt.ward_taken, .001, "la garde par-dessus l'arbre");
}

// ---------------------------------------------------------------- hasard

// Un arbre permis, tiré au sort : des points posés un à un tant que la règle accepte. Trois fois sur quatre, une branche
// passe d'abord : sans elle, les points s'éparpillent et presque aucun arbre n'atteint un maître-point.
static std::string grow(const Library& lib, const std::string& cls, int level, Rng& rng) {
    const Trame& trame = *lib.reference.trame;
    const Trame::Tree& tree = *trame.tree(cls);
    std::vector<int> ranks(tree.nodes.size()), read;
    std::string error, code;
    const int first = int(rng.next() * 4), tries = trame.points(level) * 12;
    for (int i = 0; i < tries; ++i) {
        const size_t at = size_t(rng.next() * double(ranks.size()));
        const Trame::Node& node = tree.nodes[at];
        if (first < tree.branches && node.branch != first && i < tries * 3 / 4) continue;
        ++ranks[at];
        if (ranks[at] > (node.kind == Knot::Stitch ? 3 : 1) || !trame.check(tree, level, ranks, error)) --ranks[at];
    }
    for (int r : ranks) code += char('0' + r);
    check(trame.decode(tree, code, read, error) && read == ranks, cls + " : arbre tiré « " + code + " » : " + error);
    return code;
}

// Ce que le registre d'un essai sait d'une personne, sans rien demander à la zone.
struct Known { Id id = 0; std::string cls; int level = 1; std::map<std::string, std::string> trees; };

static std::set<std::string> used;  // les points cousus au moins une fois pendant les parties au hasard

// Coudre `code` dans l'arbre de `cls`, et dire si la zone a répondu comme elle le devait d'après le registre.
static bool sewn(const Library& lib, Table& t, Known& who, const std::string& key, const std::string& cls, const std::string& code) {
    const Unit& u = raw(t, who.id);
    const Trame& trame = *lib.reference.trame;
    const Trame::Tree& tree = *trame.tree(who.cls);
    std::vector<int> ranks;
    std::string why;
    const bool calm = u.alive && !t.realm.fighting(who.id) && !u.acting && !u.dashing && t.realm.now() >= u.busy_until;
    const bool right = cls == who.cls && calm && !t.realm.sealed && Trame::tidy(code) != who.trees[who.cls] && trame.decode(tree, code, ranks, why) && trame.check(tree, who.level, ranks, why);
    const Reply r = weave(t, who.id, cls, code);
    check(r.ok == right || r.why == "Trop de demandes", key + " « " + code + " » : " + (r.ok ? "accepté à tort" : "refusé à tort, " + r.why));
    if (!r.ok) return false;
    who.trees[who.cls] = Trame::tidy(code);
    for (size_t i = 0; i < ranks.size(); ++i) if (ranks[i]) used.insert(tree.nodes[i].id);
    return true;
}

// Le niveau monte aussi en jouant : il suit les points d'expérience et ne redescend jamais. Le registre le recompte à part, et dit s'il vient de monter.
static bool follow(const Library& lib, const Record& r, Known& who) {
    const int due = std::max(who.level, lib.growth.level_of(r.growth.points));
    const bool up = due > who.level;
    who.level = due;
    return up;
}

static const std::vector<std::string> kNasty = {"x", "4", "-1", "1111111111111111111111111111111111", "0000000001", "3333333333", "00000000000000000000000000000000001", "1\xff", "33131313131"};

// Des milliers de demandes, bonnes et mauvaises, au calme et en plein combat, avec des fioles, des gardes qui s'éteignent, des morts,
// des départs, des armes trempées et des changements d'école. Une partie sur deux dure une nuit de chasse entière, et une meute y passe.
// Un registre tenu à part dit à chaque pas ce que chacun doit encore avoir, et si la demande devait passer.
static void storm(const Library& known, uint32_t seed, std::array<int, 11>& tally) {
    const bool dark = seed % 2;
    chapter = dark ? "tempête de nuit" : "tempête";
    Library lib = known;
    lib.belt.ward_s = 40;  // plusieurs gardes ont le temps de finir
    Table t(lib, seed, dark ? Host{} : puppets(), nullptr);
    Rng rng(seed * 2654435761u + 7);
    const auto pick = [&](const auto& v) { return v[size_t(rng.next() * double(v.size()))]; };
    struct Guest : Known { bool near = false; std::string ward; double warded = 0; };
    std::map<std::string, Guest> crowd;
    std::vector<std::string> classes, voies;
    for (auto& c : lib.starters) classes.push_back(c.first);
    for (auto& v : lib.voies) voies.push_back(v.first);
    t.realm.shrine = {300, 0, 0};
    Camp camp = kGuard;
    camp.count = 3;
    camp.respawn = 2;
    put(t, camp);
    if (dark) {
        life::Ms hour = 1000 * life::kDay + 23 * life::kHour;
        while (lib.nights.prowling("ash_ravine", hour) < 3) hour += life::kDay;
        t.realm.epoch = double(hour) / 1000 - 60;  // vingt-deux heures : la tempête finit au matin
        for (int i = 0; i < 4; ++i) {
            const double side = i < 2 ? -1 : 1, way = i % 2 ? -1 : 1;
            Camp pack;
            pack.key = "meute_" + std::to_string(i);
            pack.zone = "ash_ravine";
            pack.level = 7;
            pack.loop = {{0, 0, 0}, {45 * side, 0, 0}, {45 * side, 30 * way, 0}, {0, 30 * way, 0}};
            put(t, pack);
        }
    }
    std::vector<std::pair<std::string, std::string>> wards(lib.belt.wards.begin(), lib.belt.wards.end());
    int moves = 0;
    t.realm.ledger.journal = [&](double, const Transfer&) { ++moves; };
    const std::vector<const char*> tempers = {"", "_t1", "_t2"};  // l'arme de départ, puis la même trempée
    const auto refill = [&](const char* key) {
        for (auto& w : wards) give(t, key, w.first, 50);
        for (auto& f : lib.reference.rules.belt) give(t, key, f.id, 200);
    };
    for (int step = 0; step < 12000 && failures < 20; ++step) {
        const char* key = pick(std::vector<const char*>{"lune", "brume", "sel"});
        Guest& who = crowd[key];
        const double dice = rng.next();
        if (!who.id) {
            const bool first = who.cls.empty();
            if (first) { who.cls = pick(classes); who.level = 1 + int(rng.next() * 24); }
            who.near = false;
            who.id = t.join(key, who.cls.c_str(), pick(voies).c_str(), {300, 0, 0}, true, who.level);
            if (first) for (auto& kit : lib.starters) for (const char* tier : tempers) if (*tier || kit.first != who.cls) give(t, key, kit.second.at("weapon") + tier, 1);
            if (first) refill(key);
            if (first) give(t, key, "", 100000);
        } else if (dice < .2) {
            const std::string cls = rng.next() < .9 ? who.cls : pick(classes);
            const std::string code = rng.next() < .7 ? grow(lib, who.cls, who.level, rng) : pick(kNasty);
            const int paid = moves;
            ++tally[sewn(lib, t, who, key, cls, code) ? 0 : 1];
            check(moves == paid, "un arbre a coûté quelque chose");
        } else if (dice < .23) {
            const std::string cls = pick(classes);
            const std::string tier = pick(tempers);
            if (t.realm.request(who.id, "equip", {lib.starters.at(cls).at("weapon") + tier}).ok) {
                tally[2] += who.cls != cls;
                tally[9] += !tier.empty();
                who.cls = cls;
            }
        } else if (dice < .25) {
            t.realm.request(who.id, pick(std::vector<const char*>{"rank", "respec", "voie", "unequip"}), {});
            t.realm.request(who.id, "rank", {raw(t, who.id).stats.abilities.front().id});
        } else if (dice < .251) {
            const int level = std::min(24, who.level + 1 + int(rng.next() * 2));
            if (t.realm.raise(key, level, t.error)) who.level = level;
        } else if (dice < .266) {  // un donjon fini, une piste suivie : l'hôte le constate, et le niveau monte parfois en plein geste
            const char* kind = pick(std::vector<const char*>{"raid", "dungeon", "trail"});
            check(t.realm.learn(key, kind, "fait " + std::to_string(step), who.level, t.error), t.error);
        } else if (dice < .27) {
            t.realm.leave(who.id);
            who.id = 0;
            ++tally[3];
        } else if (dice < (t.realm.sealed ? .3 : .272)) {  // un lieu fermé ne le reste pas longtemps
            t.realm.sealed = !t.realm.sealed;
        } else if (dice < .31) {
            who.near = !who.near;
            t.realm.steer(who.id, who.near ? Spot{rng.next() * 2 - 1, rng.next() * 2 - 1, 0} : Spot{300, 0, 0}, 1, 0, 0, 0);
        } else if (dice < .32) {
            if (who.near) raw(t, who.id).hp = std::min(raw(t, who.id).hp, 1.);
        } else if (dice < .34) {
            if (t.realm.request(who.id, "rise", {}).ok) { who.near = false; ++tally[4]; refill(key); }  // son sac est resté dans le baluchon
        } else if (dice < .37) {
            const double x = rng.next() - .5, y = rng.next() - .5;  // un tirage par instruction : l'ordre des arguments change d'un compilateur à l'autre
            t.realm.dodge(who.id, x, y);
        } else if (dice < .41) {  // boire, choisir ce qu'on porte à la ceinture, ou se garder
            Unit& u = raw(t, who.id);
            const std::string item = pick(lib.reference.rules.belt).id;
            const double sip = rng.next();
            if (sip < .5) {
                u.hp = std::min(u.hp, u.hp_max * .7);
                tally[6] += t.realm.potion(who.id, sip < .4 ? "" : item).ok;
            } else if (sip < .8) {
                t.realm.request(who.id, "belt", {lib.belt.remedy.at(item) ? "remedy" : "flask", item});
            } else {
                const auto w = pick(wards);
                if (t.realm.request(who.id, "drink", {w.first}).ok) {
                    who.ward = w.second;
                    who.warded = t.realm.epoch + t.realm.now() + lib.belt.ward_s;
                    ++tally[7];
                }
            }
        } else if (who.near || dice < .51) {  // à l'écart, on se bat peu : il faut du calme pour recoudre son arbre
            const auto& list = raw(t, who.id).stats.abilities;
            const Spot at{rng.next() * 4 - 2, 0, 0};
            const std::string id = list[size_t(rng.next() * double(list.size()))].id;
            const bool foe = rng.next() < .7 && who.near, aimed = rng.next() < .5;
            fresh(t, who.id).busy_until = raw(t, who.id).busy_until;
            t.realm.cast(who.id, id, foe ? t.prey(who.id) : who.id, aimed ? &at : nullptr);
        }
        t.turn();
        tally[5] += t.count("stitch");
        tally[8] += t.count("call");
        t.seen.clear();
        for (auto& row : crowd) {
            const Record* r = t.realm.record(row.first);
            if (!r) continue;
            tally[10] += follow(lib, *r, row.second);
            check(r->level == row.second.level && r->class_id == row.second.cls, row.first + " : niveau ou école");
            for (auto& cls : classes) check(tree_of(t, row.first.c_str(), cls) == row.second.trees[cls], row.first + " " + cls + " : arbre perdu ou changé");
            if (t.realm.epoch + t.realm.now() >= row.second.warded) row.second.ward.clear();
            if (!row.second.id) continue;
            check(r->ward == row.second.ward, row.first + " : garde « " + r->ward + " » au lieu de « " + row.second.ward + " »");
            if (hero(t, row.second.id).stale) continue;
            const Unit& u = raw(t, row.second.id);
            check(u.hp <= u.hp_max + 1e-6 && u.endurance <= u.stats.endurance_max + 1e-9 && u.gauge <= u.stats.gauge_max, row.first + " : vie, souffle ou jauge au-delà du plafond");
            if (step % 8 == 0) check(matches(u, sheet(lib, t, row.first.c_str(), row.second.trees[row.second.cls], row.second.ward)), row.first + " : la fiche ne suit plus l'arbre et la garde");
        }
    }
    for (auto& e : t.realm.ledger.audit()) check(false, e);
}

// ---------------------------------------------------------------- d'une zone à l'autre

// Passer d'une zone à l'autre, comme le fait l'hôte. Ce qu'on redonne à l'entrée ne compte pas : la fiche qui voyage l'emporte.
static Id cross(Table& from, Table& to, const char* key, Id id) {
    Passage trip;
    from.realm.leave(id);
    check(from.realm.depart(key, trip, from.error) && !from.realm.record(key), std::string(key) + " : départ, " + from.error);
    check(to.realm.settle(trip, to.error), std::string(key) + " : arrivée, " + to.error);
    return to.join(key, "blade", "Kwang", {100, 0, 0}, true, 1);
}

// Ce qu'il reste à attendre, technique par technique et point par point. Une attente finie ne compte plus.
static std::map<std::string, double> waits(Table& t, Id id) {
    std::map<std::string, double> out;
    for (auto& c : raw(t, id).cooldowns) if (c.second - t.realm.now() > 1e-9) out[c.first] = c.second - t.realm.now();
    return out;
}

static void abroad(const Library& lib) {
    chapter = "arbre en voyage";
    const std::string bow = lib.starters.at("bow").at("weapon"), axe = lib.starters.at("axe").at("weapon"), code = "3311000000" "0000000000" "3311000000" "001";
    Table a(lib, 3, {}, nullptr), b(lib, 4, {}, nullptr);
    b.wait(41.3);  // les deux horloges ne disent pas la même heure
    Id me = a.join("lune", "bow", "Voyageur", {}, false, 24);
    give(a, "lune", axe, 1);
    accepted(weave(a, me, "bow", code), "l'arbre de l'arc");
    accepted(a.realm.request(me, "equip", {axe}), "prendre la hache");
    accepted(weave(a, me, "axe", kDeep[2]), "l'arbre de la hache");
    accepted(a.realm.request(me, "equip", {bow}), "reprendre l'arc");
    a.wait(1);

    // Un point éveillé ici attend cinq secondes : il en manque autant de l'autre côté, et il s'y éveille à l'heure.
    const auto leap = [](Table& t, Id id) {
        fresh(t, id).cooldowns.erase("dodge");
        accepted(t.realm.dodge(id, 1, 0), "esquive");
        const int before = t.count("stitch");
        t.wait(.6);
        return t.count("stitch") - before;
    };
    check(leap(a, me) == 1, "un point éveillé avant de partir");
    const auto left = waits(a, me);
    me = cross(a, b, "lune", me);
    check(left.count("bow_seam_3") == 1 && waits(b, me).size() == left.size(), "des attentes perdues ou données en route");
    for (auto& w : left) same(waits(b, me)[w.first], w.second, 1e-9, w.first + " : attente changée en route");
    const Record& there = *b.realm.record("lune");
    check(there.level == 24 && there.class_id == "bow" && there.talents.size() == 2 && there.talents.at("bow") == code && there.talents.at("axe") == kDeep[2], "les arbres des deux écoles arrivent entiers");
    check(matches(raw(b, me), sheet(lib, b, "lune", code)), "la fiche suit l'arbre de l'autre côté");
    const auto hop = [&] {  // sans rien effacer d'autre que l'attente de l'esquive
        raw(b, me).cooldowns.erase("dodge");
        raw(b, me).endurance = 100;
        accepted(b.realm.dodge(me, 1, 0), "esquive là-bas");
        const int before = b.count("stitch");
        b.wait(.6);
        return b.count("stitch") - before;
    };
    check(hop() == 0, "éveillé trop tôt de l'autre côté");
    b.wait(left.at("bow_seam_3") - .6);
    check(hop() == 1, "éveillé à l'heure de l'autre côté");
    accepted(b.realm.request(me, "equip", {axe}), "reprendre la hache là-bas");
    check(matches(raw(b, me), sheet(lib, b, "lune", kDeep[2])), "l'autre école retrouve son arbre");

    // Un passage trafiqué : personne n'entre avec un arbre impossible, et l'école qui en porterait un reste fermée.
    b.realm.leave(me);
    Passage trip;
    check(b.realm.depart("lune", trip, b.error), b.error);
    const std::vector<std::string> forged = {std::string(33, '3'), "4", "x", "0000000001", std::string(33, '0') + "1", "33131313131"};
    for (const std::string& impossible : forged) for (const char* cls : {"axe", "bow"}) {
        Table c(lib, 5, {}, nullptr);
        Passage wrong = trip;
        wrong.record.talents[cls] = impossible;
        const bool worn = wrong.record.class_id == cls;
        check(c.realm.settle(wrong, c.error), c.error);
        const Id in = c.realm.join({"lune", "", "axe", "Kwang", 1}, {}, false, c.error);
        check(!in == worn, std::string(cls) + " « " + impossible + " » : " + (in ? "entré avec" : "refusé, " + c.error));
        if (!in) continue;
        check(!c.realm.request(in, "equip", {bow}).ok && c.realm.record("lune")->class_id == "axe" && matches(raw(c, in), sheet(lib, c, "lune", kDeep[2])), "une école ouverte avec un arbre impossible");
    }
    check(a.realm.settle(trip, a.error) && a.join("lune") && tree_of(a, "lune", "bow") == code && tree_of(a, "lune", "axe") == kDeep[2], "de retour, rien n'a bougé");
}

// Trois zones, trois personnes qui cousent, se battent, tombent, changent d'école, gagnent des niveaux et passent sans cesse
// d'une zone à l'autre. Chacun n'est jamais qu'à un endroit, et y retrouve tout ce que le registre a noté.
static void journeys(const Library& lib, uint32_t seed, std::array<int, 6>& tally) {
    chapter = "voyages";
    Rng rng(seed * 2654435761u + 11);
    const auto pick = [&](const auto& v) { return v[size_t(rng.next() * double(v.size()))]; };
    std::vector<std::unique_ptr<Table>> zones;
    for (uint32_t i = 0; i < 3; ++i) {
        zones.push_back(std::make_unique<Table>(lib, seed + i, puppets(), nullptr));
        zones.back()->realm.shrine = {200, 0, 0};
        put(*zones.back(), kGuard);
        zones.back()->wait(.3 + 41 * i);
    }
    struct Traveller : Known { size_t at = 0; };
    std::map<std::string, Traveller> crowd;
    std::vector<std::string> classes, voies;
    for (auto& c : lib.starters) classes.push_back(c.first);
    for (auto& v : lib.voies) voies.push_back(v.first);
    for (int step = 0; step < 4000 && failures < 20; ++step) {
        const char* key = pick(std::vector<const char*>{"lune", "brume", "sel"});
        Traveller& who = crowd[key];
        const double dice = rng.next();
        if (!who.id) {
            who.cls = pick(classes);
            who.level = 1 + int(rng.next() * 20);
            who.id = zones[0]->join(key, who.cls.c_str(), pick(voies).c_str(), {100, 0, 0}, true, who.level);
            for (auto& kit : lib.starters) if (kit.first != who.cls) give(*zones[0], key, kit.second.at("weapon"), 1);
        }
        Table& t = *zones[who.at];
        if (dice < .3) {
            const std::string cls = rng.next() < .9 ? who.cls : pick(classes);
            tally[0] += sewn(lib, t, who, key, cls, rng.next() < .8 ? grow(lib, who.cls, who.level, rng) : pick(kNasty));
        } else if (dice < .4) {
            const std::string cls = pick(classes);
            if (t.realm.request(who.id, "equip", {lib.starters.at(cls).at("weapon")}).ok) { tally[1] += who.cls != cls; who.cls = cls; }
        } else if (dice < .42) {
            check(t.realm.learn(key, "raid", "fait " + std::to_string(step), who.level, t.error), t.error);
        } else if (dice < .44) {
            if (raw(t, who.id).alive) { t.realm.steer(who.id, {1.5, 0, 0}, -1, 0, 0, 0); slain(t, who.id); ++tally[3]; }
        } else if (dice < .8) {
            const auto& list = raw(t, who.id).stats.abilities;
            const Spot ground{101, 0, 0};
            const double x = rng.next() - .5, y = rng.next() - .5;
            const std::string id = pick(list).id;
            if (rng.next() < .5) t.realm.dodge(who.id, x, y);
            else t.realm.cast(who.id, id, rng.next() < .5 ? who.id : 0, &ground);
        } else {
            Table& next = *zones[(who.at + 1 + size_t(rng.next() * 2)) % 3];
            const auto before = waits(t, who.id);
            who.id = cross(t, next, key, who.id);
            who.at = size_t(std::find_if(zones.begin(), zones.end(), [&](const auto& z) { return z.get() == &next; }) - zones.begin());
            const auto after = waits(next, who.id);
            check(after.size() == before.size(), std::string(key) + " : attentes perdues ou données en route");
            for (auto& w : before) check(after.count(w.first) && std::fabs(after.at(w.first) - w.second) < 1e-9, std::string(key) + " : " + w.first + " changé en route");
            check(matches(raw(next, who.id), sheet(lib, next, key, who.trees[who.cls])), std::string(key) + " : la fiche ne suit plus l'arbre après un voyage");
            ++tally[4];
            for (auto& w : before) tally[5] += w.first.compare(0, 3, "ab_") != 0 && w.first != "dodge";
        }
        for (auto& z : zones) z->turn();
        for (auto& row : crowd) for (size_t i = 0; i < zones.size(); ++i) {
            const Record* r = zones[i]->realm.record(row.first);
            check(!r == (i != row.second.at), row.first + " : à deux endroits, ou nulle part");
            if (!r) continue;
            tally[2] += follow(lib, *r, row.second);
            check(r->level == row.second.level && r->class_id == row.second.cls, row.first + " : niveau ou école changés en voyage");
            for (auto& cls : classes) check(tree_of(*zones[i], row.first.c_str(), cls) == row.second.trees[cls], row.first + " " + cls + " : arbre perdu ou changé en voyage");
        }
    }
    for (auto& z : zones) for (auto& e : z->realm.ledger.audit()) check(false, e);
}

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    const auto texts = read_tables(argv[1]);
    Library lib;
    std::string error;
    if (!lib.load(texts, error)) { std::printf("ECHEC lecture : %s\n", error.c_str()); return 1; }
    const uint32_t seed = argc > 2 ? uint32_t(std::atoi(argv[2])) : 1;
    kept(lib);
    earned(lib, texts.at("talents"));
    played(lib);
    refusals(lib);
    swapped(lib);
    grounds(lib);
    worn(lib);
    abroad(lib);
    std::array<int, 6> trips{};
    std::array<int, 11> tally{};
    for (uint32_t i = 0; i < 3; ++i) journeys(lib, seed + i, trips);
    for (uint32_t i = 0; i < 6; ++i) storm(lib, seed + i, tally);
    const auto enough = [](int n, int least, const std::string& what) { check(n > least, "trop calme pour prouver quelque chose, " + what + " : " + std::to_string(n)); };
    for (size_t i = 0; i < trips.size(); ++i) enough(trips[i], 20, "compte de voyage " + std::to_string(i));
    // Les meutes ne croisent pas quelqu'un à chaque graine, et un point peut y manquer : on n'exige tout que de celle que tout le monde rejoue.
    const bool usual = argc < 3;
    for (size_t i = 0; i < tally.size(); ++i) enough(tally[i], i != 8 ? 30 : usual ? 2 : -1, "compte de tempête " + std::to_string(i));
    size_t every = 0;
    for (auto& kit : lib.starters) every += lib.reference.trame->tree(kit.first)->nodes.size();
    check(used.size() + (usual ? 0 : 5) >= every, "des points que le hasard n'a jamais cousus : " + std::to_string(every - used.size()) + " sur " + std::to_string(every));
    if (failures) { std::printf("%d echec(s)\n", failures); return 1; }
    std::printf("OK Trame en zone : quinze départs, cinq écoles, points gagnés, refus, échanges, sols, ceinture, passages ; au hasard %d arbres acceptés, %d refusés, %d écoles, %d départs, %d chutes, "
                "%d éveils, %d fioles, %d gardes, %d meutes de nuit, %d armes trempées, %d niveaux gagnés en jouant ; entre trois zones %d voyages, %d arbres, %d écoles, %d niveaux, %d chutes, %d attentes de point ; %d points différents cousus\n",
                tally[0], tally[1], tally[2], tally[3], tally[4], tally[5], tally[6], tally[7], tally[8], tally[9], tally[10], trips[4], trips[0], trips[1], trips[2], trips[3], trips[5], int(used.size()));
    return 0;
}
