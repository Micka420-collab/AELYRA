// Une règle, un essai : chacun tombe si l'on retire la ligne qu'il garde. La plupart se jouent en quelques pas, sans combat entier.
//   rules_test <design/data>
#include "zone/table_test.h"

static void ruin(Table& t, const char* key) {
    std::string e;
    check(t.realm.ledger.apply({{std::string("c:") + key, "", "", t.gold(key), "test"}}, e), e);
}
// Un fait de combat que Combat annoncerait, pour essayer ce que la zone en tire.
static void happen(Table& t, const char* kind, int uid, int by = 0, double amount = 1) {
    Event e;
    e.kind = kind;
    e.t = t.realm.now();
    e.uid = uid;
    e.by = by;
    e.amount = amount;
    RealmProbe::fight(t.realm).events.push_back(e);
}
static void fell(Table& t, Id id) {
    Unit& u = raw(t, id);
    u.alive = u.acting = u.dashing = false;
    u.hp = 0;
    happen(t, "death", u.uid);
    t.turn();
}
static void near_to(Table& t, Id who, Id goal, double gap = 1.5) {
    const Spot at = t.realm.body(goal)->at;
    t.realm.steer(who, {at.x - gap, at.y, at.z}, 1, 0, 0, 0);
}
// Frappe jusqu'à ce que la créature compte ce personnage parmi ceux qui l'ont combattue.
static void wound(Table& t, Id who, Id goal) {
    const std::string key = hero(t, who).record->key;
    for (int i = 0; i < 200 && !t.realm.beast(goal)->helpers.count(key); ++i) {
        near_to(t, who, goal);
        fresh(t, who);
        t.realm.cast(who, raw(t, who).stats.abilities.front().id, goal);
        t.turn();
    }
    check(t.realm.beast(goal)->helpers.count(key) == 1, key + " a frappé");
}

// ---------------------------------------------------------------- argent, sac et coffre

static void money(const Library& lib) {
    chapter = "argent";
    Table t(lib, 1, {}, nullptr);
    Id me = t.join("lune", "axe", "Kwang", {}, false, 12);
    const Record& r = *t.realm.record("lune");
    const std::string first = raw(t, me).stats.abilities.front().id;

    // La potion bue quitte le sac ; celle qu'on refuse y reste.
    give(t, "lune", lib.potion, 2);
    raw(t, me).hp = raw(t, me).hp_max / 2;
    accepted(t.realm.potion(me), "boire");
    check(t.bag("lune", lib.potion.c_str()) == 1 && t.realm.belt(me).flasks == 1, "une potion bue, une potion de moins");
    refused(t.realm.potion(me), "recharge", "boire aussitôt");
    check(t.bag("lune", lib.potion.c_str()) == 1, "refus gratuit");

    // Chaque rang coûte son propre prix, et l'oubli suit le niveau.
    give(t, "lune", "", 1000);
    for (int rank = 2; rank <= lib.reference.rules.rank_max; ++rank) {
        const int64_t before = t.gold("lune");
        const double power = raw(t, me).stats.abilities.front().power;
        accepted(t.realm.request(me, "rank", {first}), "rang " + std::to_string(rank));
        check(before - t.gold("lune") == lib.rank_gold[size_t(rank - 1)], "prix du rang " + std::to_string(rank) + " : " + std::to_string(before - t.gold("lune")));
        check(r.ranks.at("axe").at(first) == rank && raw(t, me).stats.abilities.front().power > power, "rang " + std::to_string(rank) + " appris");
    }
    refused(t.realm.request(me, "rank", {first}), "Rang maximal atteint", "au-delà du dernier rang");
    int64_t before = t.gold("lune");
    accepted(t.realm.request(me, "respec", {}), "oublier");
    check(before - t.gold("lune") == lib.respec_gold * 12 && r.ranks.at("axe").empty(), "oubli payé selon le niveau");

    // Sans le sou, rien ne change : ni le rang, ni l'oubli.
    t.wait(2);
    ruin(t, "lune");
    const double weak = raw(t, me).stats.abilities.front().power;
    refused(t.realm.request(me, "rank", {first}), "Or insuffisant", "un rang sans payer");
    check(!r.ranks.at("axe").count(first) && raw(t, me).stats.abilities.front().power == weak, "aucun rang gagné");
    give(t, "lune", "", lib.rank_gold[1]);
    accepted(t.realm.request(me, "rank", {first}), "tout juste assez");
    refused(t.realm.request(me, "respec", {}), "Or insuffisant", "un oubli sans payer");
    check(r.ranks.at("axe").at(first) == 2 && t.gold("lune") == 0, "le rang reste");

    // Le coffre a une fin. Une pile entamée se complète encore.
    std::string single, many;
    for (auto& i : lib.items) if (i.second.stack == 1) single = i.first; else many = i.first;
    check(!single.empty() && !many.empty(), "un objet seul et un objet en pile");
    put(t, thing("coffre", "chest", "orea_refuge", {}));
    accepted(t.realm.request(me, "use", {"coffre"}), "ouvrir le coffre");
    const int64_t room = lib.rules.chest_stacks, pile = lib.items.at(many).stack;
    give(t, "lune", single, room);
    give(t, "lune", many, pile + 1);
    const auto carried = t.realm.ledger.content("c:lune");
    refused(t.realm.request(me, "deposit", {"tout"}), "Ce coffre est plein", "tout déposer");
    check(t.realm.ledger.content("c:lune") == carried && t.realm.ledger.content("v:lune").empty(), "refus sans rien déplacer");
    accepted(t.realm.request(me, "deposit", {single, std::to_string(room - 1)}), "une place libre");
    refused(t.realm.request(me, "deposit", {many}), "Ce coffre est plein", "deux piles pour une place");
    accepted(t.realm.request(me, "deposit", {many, "1"}), "la dernière place");
    accepted(t.realm.request(me, "deposit", {many, std::to_string(pile - 1)}), "compléter la pile");
    refused(t.realm.request(me, "deposit", {many, "1"}), "Ce coffre est plein", "une pile de trop");
    check(t.realm.ledger.piles("v:lune") == room, "coffre plein, pas plus");
    t.wait(1);
    for (const char* all : {"tout", "objets"}) refused(t.realm.request(me, "withdraw", {all, "1"}), "Demande mal formée", std::string("« ") + all + " » avec une quantité");
    check(t.realm.ledger.piles("v:lune") == room, "rien repris");
    check(t.realm.ledger.audit().empty(), "grand livre juste");

    // Une étape et sa récompense passent ensemble : un prix que le livre refuse laisse la quête où elle est.
    Library holed = lib;
    check(holed.items.erase("molt_canteen") == 1, "récompense de la première quête");
    Table h(holed, 1, {}, nullptr);
    put(h, thing("tovan", "npc", "orea_refuge", {}, {}, "tovan"));
    me = h.join("lune");
    story(h, "lune").active["q_first"] = {"origin", 0};
    accepted(h.realm.request(me, "use", {"tovan"}), "Tovan");
    refused(h.realm.request(me, "answer", {"q_first", "origin", "guard"}), "Objet inconnu", "récompense impossible");
    check(story(h, "lune").active.at("q_first").step == "origin" && story(h, "lune").done.empty() && h.realm.record("lune")->served < 0, "quête intacte");

    // Terminer une quête, c'est rendre service : la date compte pour la bourse de chasse. Une étape en route ne suffit pas.
    Table s(lib, 1, {}, nullptr);
    s.realm.epoch = 5 * 86400.0;
    me = s.join("lune");
    s.wait(2);
    story(s, "lune").active["q_quay_murmurs"] = {"cask", 0};
    accepted(s.realm.witness(me, "q_quay_murmurs", "cask"), "étape en route");
    check(s.realm.record("lune")->served < 0, "pas encore de service");
    story(s, "lune").active["q_late_caravan"] = {"escort", 0};
    accepted(s.realm.witness(me, "q_late_caravan", "escort"), "escorte arrivée");
    same(s.realm.record("lune")->served, s.realm.epoch + s.realm.now(), 1e-9, "service retenu");
}

// Le contrôle du livre doit crier quand un solde a été faussé, sinon il ne prouve rien partout où il se tait.
static void books(const Library& lib) {
    chapter = "grand livre";
    const std::string gold = "or créé ou perdu hors journal", items = "objet doublé ou perdu", debt = "solde négatif";
    using Bad = std::vector<std::string>;
    auto book = [&](std::function<void(Ledger&)> spoil) {
        Ledger l(lib.items);
        std::string e;
        check(l.apply({{"", "c:lune", "", 100, "start"}, {"", "c:lune", "keel_plate", 5, "start"}, {"c:lune", "v:lune", "keel_plate", 2, "chest_put"}, {"c:lune", "", "", 30, "rank"}}, e), e);
        check(l.audit().empty(), "livre juste");
        spoil(l);
        return l.audit();
    };
    check(book([](Ledger& l) { ++RealmProbe::gold(l, "c:lune"); }) == Bad{gold}, "une pièce tombée du ciel");
    check(book([](Ledger& l) { --RealmProbe::gold(l, "c:lune"); }) == Bad{gold}, "une pièce perdue");
    check(book([](Ledger& l) { ++RealmProbe::held(l, "v:lune", "keel_plate"); }) == Bad{items}, "un objet doublé");
    check(book([](Ledger& l) { --RealmProbe::held(l, "c:lune", "keel_plate"); }) == Bad{items}, "un objet perdu");
    check(book([](Ledger& l) { --RealmProbe::held(l, "c:lune", "keel_plate"); ++RealmProbe::held(l, "c:lune", "mask_fragment"); }) == Bad{items}, "un objet changé en un autre");
    check(book([](Ledger& l) { RealmProbe::gold(l, "c:lune") -= 80; RealmProbe::gold(l, "c:brume") += 80; }) == Bad{debt}, "une bourse à découvert");
    check(book([](Ledger& l) { RealmProbe::held(l, "c:lune", "keel_plate") -= 4; RealmProbe::held(l, "v:lune", "keel_plate") += 4; }) == Bad{debt}, "un sac à découvert");

    // En mémoire, les dernières lignes seulement ; au journal du serveur, toutes.
    Ledger l(lib.items);
    std::string e;
    int written = 0;
    l.keep = 8;
    l.journal = [&written](double, const Transfer&) { ++written; };
    for (int i = 1; i <= 20; ++i) check(l.apply({{"", "c:lune", "", i, "start"}}, e), e);
    check(l.log.size() == 8 && l.log.back().second.amount == 20 && l.log.front().second.amount == 13 && written == 20, "journal borné : " + std::to_string(l.log.size()) + " lignes");
}

// ---------------------------------------------------------------- demandes et entrées

static void doors(const Library& lib) {
    chapter = "demandes";
    std::string error;
    Table t(lib, 2, {}, nullptr);
    check(t.realm.join({std::string(65, 'a'), "", "axe", "Kwang", 1}, {}, false, error) == 0 && error == "Nom de personnage invalide", "clé de 65 caractères");
    check(t.realm.join({std::string(64, 'a'), "", "axe", "Kwang", 1}, {}, false, error) != 0, "clé de 64 caractères : " + error);
    Id me = t.join("lune");
    refused(t.realm.request(me, "hack", std::vector<std::string>(size_t(lib.rules.args_max) + 1, "a")), "Demande mal formée", "trop d'arguments, avant même de lire le verbe");
    refused(t.realm.request(me, "hack", std::vector<std::string>(size_t(lib.rules.args_max), "a")), "Action inconnue", "verbe inventé");

    // Partir et revenir ne rend ni le souffle, ni la potion.
    give(t, "lune", lib.potion, 1);
    raw(t, me).endurance = 7;
    raw(t, me).potion_ready = t.realm.now() + 30;
    t.realm.leave(me);
    me = t.join("lune");
    check(raw(t, me).endurance == 7, "souffle d'avant : " + std::to_string(raw(t, me).endurance));
    raw(t, me).hp = 1;
    refused(t.realm.potion(me), "recharge", "potion d'avant");

    // Un mur entre soi et un objet : ni ouvrir, ni ramasser, ni continuer une fois ouvert.
    bool wall = true, seen = false;
    Host h;
    h.clear = [&](const Spot&, const Spot&) { return !wall; };
    Table w(lib, 2, h, nullptr);
    put(w, thing("coffre", "chest", "orea_refuge", {1, 0, 0}));
    put(w, thing("porte", "door", "orea_refuge", {1, 0, 0}));
    put(w, thing("tovan", "npc", "orea_refuge", {1, 0, 0}, {}, "tovan"));
    Fixture coins = thing("bourse", "loot", "orea_refuge", {1, 0, 0});
    coins.gold = 5;
    put(w, coins);
    me = w.join("lune");
    for (const char* key : {"coffre", "porte", "tovan", "bourse"}) refused(w.realm.request(me, "use", {key}), "Quelque chose bloque le passage", std::string(key) + " derrière un mur");
    check(!w.realm.open("porte") && w.gold("lune") == lib.starting_gold && w.realm.hero(me)->with.empty(), "rien d'ouvert, rien de pris");
    wall = false;
    accepted(w.realm.request(me, "use", {"coffre"}), "coffre, mur ouvert");
    wall = true;
    refused(w.realm.request(me, "deposit", {"or", "5"}), "Quelque chose bloque le passage", "déposer à travers le mur");
    check(w.realm.ledger.gold("b:c:lune") == 0, "rien de déposé");
    // Un hôte qui sait voir l'objet lui-même répond à la place du simple rayon.
    h.sees = [&](const Spot&, const Fixture& f) { return seen && f.key == "coffre"; };
    Table s(lib, 2, h, nullptr);
    put(s, thing("coffre", "chest", "orea_refuge", {1, 0, 0}));
    me = s.join("lune");
    refused(s.realm.request(me, "use", {"coffre"}), "Quelque chose bloque le passage", "coffre caché à l'hôte");
    seen = true;
    accepted(s.realm.request(me, "use", {"coffre"}), "coffre que l'hôte voit");
}

// ---------------------------------------------------------------- changer d'arme, d'école ou de niveau

static void schools(const Library& lib) {
    chapter = "écoles";
    const std::string axe = lib.starters.at("axe").at("weapon"), staff = lib.starters.at("staff").at("weapon"), blade = lib.starters.at("blade").at("weapon");
    Table t(lib, 3, {}, nullptr);
    Id me = t.join("lune", "staff", "Yin", {}, false, 12);
    give(t, "lune", axe, 1);
    give(t, "lune", "", 1000);
    auto kept = [&](const std::string& when) {
        for (auto& ask : std::vector<std::pair<const char*, std::vector<std::string>>>{{"equip", {axe}}, {"unequip", {"feet"}}, {"voie", {"Kwang"}}, {"rank", {"ab_staff_1"}}})
            refused(t.realm.request(me, ask.first, ask.second), "Impossible en combat", std::string(ask.first) + " " + when);
        check(t.realm.record("lune")->class_id == "staff" && t.bag("lune", axe.c_str()) == 1 && t.gold("lune") == lib.starting_gold + 1000, "rien de changé " + when);
        t.wait(1);
    };
    // Le combat seul suffit à refuser, même les mains libres.
    hero(t, me).fought = t.realm.now();
    kept("en combat");
    t.wait(lib.rules.combat);
    check(!t.realm.fighting(me), "le combat est fini");
    // Un geste seul aussi, même loin de tout combat.
    const Spot ground{3, 0, 0};
    fresh(t, me);
    accepted(t.realm.cast(me, "ab_staff_6", 0, &ground), "incanter");
    check(raw(t, me).acting && !t.realm.fighting(me), "geste hors combat");
    kept("en incantation");
    t.wait(2);
    fresh(t, me);
    accepted(t.realm.dodge(me, 1, 0), "esquiver");
    check(raw(t, me).dashing && !t.realm.fighting(me), "élan hors combat");
    refused(t.realm.request(me, "equip", {axe}), "Impossible en combat", "changer d'arme en plein élan");
    t.wait(2);
    fresh(t, me);
    raw(t, me).busy_until = t.realm.now() + 1;
    refused(t.realm.request(me, "equip", {axe}), "Impossible en combat", "changer d'arme en pleine récupération");
    t.wait(1.1);
    // La jauge d'une école ne sert pas à l'autre.
    raw(t, me).gauge = 3;
    accepted(t.realm.request(me, "equip", {axe}), "prendre la hache");
    check(raw(t, me).gauge == 0 && raw(t, me).stats.key == "axe", "jauge vidée : " + std::to_string(raw(t, me).gauge));
    raw(t, me).gauge = 1;
    accepted(t.realm.request(me, "unequip", {"feet"}), "ôter ses bottes");
    check(raw(t, me).gauge == 1, "même école, même jauge");

    // Les pièces réservées à l'ancienne école retournent au sac, les autres restent portées.
    std::string own, slot;
    for (auto& w : lib.wearer) if (w.second == "blade" && lib.slots.at(w.first) != "weapon") { own = w.first; slot = lib.slots.at(w.first); }
    check(!own.empty(), "une pièce réservée à la lame");
    Table b(lib, 3, {}, nullptr);
    me = b.join("lune", "blade", "Kwang", {}, false, lib.reference.rules.level_max);
    give(b, "lune", own, 1);
    give(b, "lune", staff, 1);
    accepted(b.realm.request(me, "equip", {own}), "porter " + own);
    check(b.realm.ledger.count("w:lune", own) == 1, "pièce portée");
    accepted(b.realm.request(me, "equip", {staff}), "changer d'école");
    check(b.realm.ledger.count("w:lune", own) == 0 && b.bag("lune", own.c_str()) == 1 && b.bag("lune", blade.c_str()) == 1, own + " au sac");
    check(b.realm.ledger.count("w:lune", "woven_boots") == 1 && b.realm.ledger.count("w:lune", staff) == 1, "le reste porté");
    check(b.realm.ledger.audit().empty(), "grand livre juste");
}

// ---------------------------------------------------------------- vitesse permise et corps confiés à l'hôte

static void pace(const Library& lib) {
    chapter = "vitesse permise";
    Table t(lib, 4, puppets(), nullptr);
    Id me = t.join("lune", "staff", "Yin", {}, true, 12);
    Unit& u = raw(t, me);
    t.realm.steer(me, {}, 30, 40, 0, 0);
    same(t.realm.body(me)->fx, .6, 1e-12, "regard ramené à un, x");
    same(t.realm.body(me)->fy, .8, 1e-12, "regard ramené à un, y");
    t.turn();
    same(u.fx, .6, 1e-12, "et dans le combat, x");
    same(u.fy, .8, 1e-12, "et dans le combat, y");
    const double calm = t.realm.pace(me);
    same(t.realm.pace(me, true), calm * lib.rules.sprint_of("staff"), 1e-9, "course");
    hero(t, me).fought = t.realm.now();
    same(t.realm.pace(me, true), calm * lib.rules.sprint_combat, 1e-9, "course en combat");
    same(t.realm.pace(me), calm, 1e-9, "marche en combat");
    u.staggered_until = t.realm.now() + 1;
    check(t.realm.pace(me) == 0 && t.realm.pace(me, true) == 0, "déséquilibré, on ne bouge pas");
    u.staggered_until = 0;
    for (St held : {St::Stun, St::Root}) {
        u.statuses = {{held, 1, t.realm.now() + 1, 0, 0, 0}};
        check(t.realm.pace(me) == 0 && t.realm.pace(me, true) == 0, "étourdi ou retenu, on ne bouge pas");
    }
    u.statuses.clear();
    const Spot ground{3, 0, 0};
    fresh(t, me);
    accepted(t.realm.cast(me, "ab_staff_6", 0, &ground), "incanter");
    same(t.realm.pace(me), calm * lib.reference.rules.cast_move, 1e-9, "marche pendant l'incantation");
    same(t.realm.pace(me, true), calm * lib.reference.rules.cast_move, 1e-9, "aucune course pendant l'incantation");

    // Une créature qui rentre court plus vite, et l'hôte qui la porte lit la même vitesse.
    Table c(lib, 4, {}, nullptr);
    put(c, Camp{"garde", "ash_guard", "orea_underways", 0, 0, 0, 0, 5, 1, 0});
    c.join("lune", "axe", "Kwang", {20, 0, 0});
    c.turn();
    const Id beast = only(c);
    const double speed = c.realm.unit(beast)->stats.speed;
    raw(c, beast).x = 10;
    c.turn();
    RealmProbe::send_home(c.realm, beast);
    same(c.realm.pace(beast), speed * lib.rules.return_mult, 1e-9, "retour au camp");
    const double from = c.realm.body(beast)->at.x;
    c.turn();
    same((from - c.realm.body(beast)->at.x) * lib.reference.rules.tick_hz, speed * lib.rules.return_mult, 1e-6, "retour au camp, corps que la zone déplace");
}

// ---------------------------------------------------------------- viser : murs, rayons et points absurdes

static void sight(const Library& lib) {
    chapter = "visée";
    // Une créature qui vise une personne ne frappe ni à travers un mur, ni d'un étage à l'autre.
    for (int way = 0; way < 3; ++way) {
        Host h = puppets();
        h.clear = [way](const Spot&, const Spot&) { return way != 1; };
        Table t(lib, 5, h, nullptr);
        put(t, Camp{"mites", "suture_mite", "seed_fold", 0, 0, 0, 0, 5, 1, 0});
        Id me = t.join("lune", "axe", "Kwang", {2.5, 0, way == 2 ? 6. : 0.}, true);
        for (int i = 0; i < 20 * 8; ++i) { raw(t, me).hp = raw(t, me).hp_max; t.turn(); }
        check(t.count("appear") == 1 && (t.count("cast") + t.count("ability") > 0) == (way == 0), std::string(way == 0 ? "à découvert, elle frappe" : way == 1 ? "un mur l'arrête" : "un étage l'arrête") + " : " + std::to_string(t.count("cast")) + " gestes");
    }

    // Une créature retente à chaque pas : une cible cachée ne lui coûte qu'un rayon de temps en temps, pas un par essai.
    {
        int tries = 0;
        Host h = puppets();
        h.clear = [&](const Spot&, const Spot&) { ++tries; return false; };
        Table t(lib, 5, h, nullptr);
        put(t, Camp{"mites", "suture_mite", "seed_fold", 0, 0, 0, 0, 5, 1, 0});
        Id me = t.join("lune", "axe", "Kwang", {2.5, 0, 0}, true);
        t.wait(1);
        const Id beast = only(t);
        Combat& fight = RealmProbe::fight(t.realm);
        const Unit &from = raw(t, beast), &to = raw(t, me);
        t.wait(1);
        tries = 0;
        for (int i = 0; i < 50; ++i) check(!fight.line_of_sight(from, to), "cible cachée");
        check(tries <= 1, "rayons pour cinquante essais dans le même pas : " + std::to_string(tries));
        tries = 0;
        t.wait(3);
        for (int i = 0; i < 3; ++i) fight.line_of_sight(from, to);
        check(tries >= 2 && tries <= 20, "puis elle regarde de nouveau : " + std::to_string(tries) + " rayons en trois secondes");
    }

    // Un point masqué coûte un rayon : un personnage n'en obtient qu'un par pas, même quand tout est refusé.
    int rays = 0;
    bool wall = true;
    Host h = puppets();
    h.clear = [&](const Spot&, const Spot& to) { ++rays; return !wall || to.x < 4; };
    Table t(lib, 5, h, nullptr);
    Id me = t.join("lune", "staff", "Yin", {}, true, 12);
    const Spot behind{6, 0, 0}, open{3, 0, 0};
    for (int step = 0; step < 3; ++step) {
        fresh(t, me);
        rays = 0;
        refused(t.realm.cast(me, "ab_staff_6", 0, &behind), "cible masquée", "poser derrière le mur");
        for (int i = 0; i < 50; ++i) refused(t.realm.cast(me, "ab_staff_6", 0, &behind), "refusé", "insister");
        check(rays == 1, "rayons par pas : " + std::to_string(rays));
        t.turn();
    }
    // Un point absurde se refuse avant tout, pour un cercle comme pour un coup droit, et ne laisse rien derrière lui.
    for (const Spot& at : {Spot{3, 0, kNan}, Spot{kNan, 0, 0}, Spot{3, kInf, 0}, Spot{3, 0, -kInf}, Spot{2e6, 0, 0}}) {
        fresh(t, me);
        rays = 0;
        for (const char* what : {"ab_staff_6", "ab_staff_2"}) refused(t.realm.cast(me, what, 0, &at), "refusé", std::string(what) + " vers un point absurde");
        check(rays == 0, "aucun rayon pour un point absurde");
        t.turn();
    }
    check(RealmProbe::grounds(t.realm) == 0, "aucun point retenu");
    // Combat refuse un sort que la zone laissait passer : le point qu'elle venait de noter s'efface.
    put(t, Camp{"garde", "ash_guard", "orea_underways", 8, 0, 0, 0, 5, 1, 0});
    t.wait(1.1);
    const Id beast = only(t);
    raw(t, beast).power = 0;
    fresh(t, me);
    refused(t.realm.cast(me, "ab_staff_6", beast, &open), "cible masquée", "point visible, cible cachée");
    check(RealmProbe::grounds(t.realm) == 0, "point d'un sort refusé : " + std::to_string(RealmProbe::grounds(t.realm)));
    t.turn();
    fresh(t, me);
    accepted(t.realm.cast(me, "ab_staff_6", 0, &open), "point visible");
    check(RealmProbe::grounds(t.realm) == 1, "point d'un sort accepté");

    // Un coup qui ne toucherait rien ne coûte ni sa recharge ni sa jauge, mais un rayon par créature : insister ne les multiplie pas.
    t.turn();
    std::string vain;
    bool shut = true;
    Host masks = puppets();
    masks.clear = [&](const Spot&, const Spot&) { ++rays; return !shut; };
    Table w(lib, 5, masks, nullptr);
    me = w.join("lune", "axe", "Yin", {}, true, 12);
    put(w, Camp{"garde", "ash_guard", "orea_underways", 1.5, 0, 0, 0, 5, 6, 0});
    w.wait(1.1);
    const Id foe = w.prey(me);
    for (auto& ab : raw(w, me).stats.abilities) {
        fresh(w, me);
        if (w.realm.cast(me, ab.id, foe).why == "cible masquée") { vain = ab.id; break; }
        w.turn();
    }
    check(!vain.empty(), "une technique qui se garde quand elle ne toucherait rien");
    w.turn();
    fresh(w, me);
    rays = 0;
    for (int i = 0; i < 200; ++i) check(!w.realm.cast(me, vain, foe).ok, "derrière un mur, rien ne part");
    check(rays > 0 && rays <= 4 * 6, "rayons pour deux cents demandes dans un même pas : " + std::to_string(rays));
    refused(w.realm.cast(me, vain, foe), "refusé", "et la zone ne cherche plus");
    w.turn();
    fresh(w, me);
    shut = false;
    accepted(w.realm.cast(me, vain, foe), "au pas suivant, le mur tombé, le coup part");
}

// ---------------------------------------------------------------- camps

static void lairs(const Library& lib) {
    chapter = "camps";
    // La variante rare donne vraiment plus.
    Table v(lib, 6, puppets(), nullptr);
    put(v, Camp{"crabes", "keel_crab", "orea_quay", 0, 0, 0, 5, 5, 50, 0});
    v.join("lune", "axe", "Kwang", {30, 0, 0}, true);
    v.turn();
    std::map<std::string, int> drawn;
    for (auto& b : v.realm.bodies()) if (const Beast* one = v.realm.beast(b.first)) {
        const Variant* kind = lib.loot.variant("keel_crab", one->variant);
        const Age* old = lib.loot.age(one->age);
        check(kind && old && std::abs(one->loot_mult - kind->loot_mult * old->loot_mult) < 1e-9, "butin de la variante " + one->variant + ", " + one->age);
        drawn[one->variant] += kind && kind->loot_mult != 1;
    }
    int rare = 0;
    for (auto& d : drawn) rare += d.second;
    check(rare > 0, "au moins une variante qui donne plus");

    // Vaincre une variante la remet au sort : la même place n'a pas toujours la même créature.
    Table d(lib, 6, puppets(), nullptr);
    put(d, Camp{"crabe", "keel_crab", "orea_quay", 0, 0, 0, 0, .1, 1, 0});
    Id me = d.join("lune", "blade", "Kwang", {-1.5, 0, 0}, true, 12);
    std::set<std::string> seen;
    int won = 0;
    for (int i = 0; i < 20 * 400 && won < 60; ++i) {
        d.turn();
        const Id crab = d.prey(me);
        if (!crab) continue;
        const std::string kind = d.realm.beast(crab)->variant;
        finish(raw(d, crab));
        fresh(d, me).hp = raw(d, me).hp_max;
        d.realm.steer(me, {-1.5, 0, 0}, 1, 0, 0, 0);
        if (!d.realm.cast(me, "ab_sword_1", crab).ok || raw(d, me).acting) continue;
        d.turn();
        if (d.realm.unit(crab)) continue;
        ++won;
        seen.insert(kind);
    }
    check(won == 60 && seen.size() > 1, std::to_string(seen.size()) + " variantes en " + std::to_string(won) + " victoires au même endroit");
    d.wait(lib.rules.remains_hold + 5);
    // Les reçus des créatures disparues ne s'accumulent pas.
    d.realm.leave(me);
    d.wait(lib.rules.remains_hold + 5);
    check(d.realm.remains().empty() && RealmProbe::claims(d.realm) == 0, "reçus gardés : " + std::to_string(RealmProbe::claims(d.realm)));

    // Un combat loin du camp le garde éveillé, même si plus personne n'est à portée du camp.
    Table b(lib, 6, puppets(), nullptr);
    put(b, Camp{"rodeur", "seam_stalker", "suture_border", 0, 0, 0, 0, 5, 1, 0});
    me = b.join("lune", "axe", "Kwang", {20, 0, 0}, true);
    b.wait(1);
    Id beast = only(b);
    raw(b, beast).power = 0;
    b.realm.steer(beast, {20, 0, 0}, 1, 0, 0, 0);
    b.realm.steer(me, {lib.rules.sleep + 5, 0, 0}, -1, 0, 0, 0);
    raw(b, beast).threat[raw(b, me).uid] = 5;
    b.wait(4);
    check(b.realm.unit(beast) && raw(b, beast).threat.count(raw(b, me).uid) == 1, "le camp veille tant qu'une créature se bat");
    if (!b.realm.unit(beast)) return;
    raw(b, beast).threat.clear();
    b.wait(1.1);
    check(b.realm.bodies().size() == 1, "puis il s'endort");

    // Un renfort sans adversaire s'en va de lui-même, sans qu'on l'ait jamais engagé.
    Table a(lib, 6, {}, nullptr);
    a.join("lune");
    Stats stats;
    std::string error;
    check(lib.reference.creature("ash_guard", "base", 0, 1, 1, stats, error), error);
    a.turn();
    RealmProbe::fight(a.realm).add_creature(stats, 50, 0);
    a.wait(lib.rules.combat - 1);
    check(a.realm.bodies().size() == 2, "le renfort attend");
    a.wait(3.1);
    check(a.realm.bodies().size() == 1, "puis s'en va");

    // Une créature oublie qui est parti loin, et garde les autres.
    Table f(lib, 6, puppets(), nullptr);
    put(f, Camp{"garde", "ash_guard", "orea_underways", 0, 0, 0, 0, 5, 1, 0});
    me = f.join("lune", "axe", "Kwang", {5, 0, 0}, true);
    Id far = f.join("brume", "axe", "Kwang", {-5, 0, 0}, true);
    f.wait(1);
    beast = only(f);
    raw(f, beast).power = 0;
    raw(f, beast).threat = {{raw(f, me).uid, 5}, {raw(f, far).uid, 5}};
    f.realm.steer(far, {-lib.rules.sleep + 1, 0, 0}, 1, 0, 0, 0);
    f.turn();
    check(raw(f, beast).threat.size() == 2, "encore en vue");
    f.realm.steer(far, {-lib.rules.sleep - 1, 0, 0}, 1, 0, 0, 0);
    f.turn();
    check(raw(f, beast).threat.size() == 1 && raw(f, beast).threat.count(raw(f, me).uid) == 1, "l'absent est oublié, le présent gardé");

    // Poursuivi sans être touché, on reste en combat ; à côté d'une créature occupée ailleurs, non.
    Table k(lib, 6, puppets(), nullptr);
    put(k, Camp{"garde", "ash_guard", "orea_underways", 0, 0, 0, 0, 5, 1, 0});
    me = k.join("lune", "axe", "Kwang", {8, 0, 0}, true);
    far = k.join("brume", "axe", "Kwang", {-8.5, 0, 0}, true);
    k.wait(1);
    beast = only(k);
    raw(k, beast).threat = {{raw(k, me).uid, 5}, {raw(k, far).uid, .5}};
    k.wait(lib.rules.combat + 2);
    check(k.count("damage") == 0 && raw(k, beast).focus == raw(k, me).uid, "poursuite sans un coup");
    check(k.realm.fighting(me) && !k.realm.fighting(far), "seul le poursuivi est en combat");

    // Qui l'a combattue avant qu'elle ne rentre n'a plus droit à rien, même si un dernier coup se raconte après son départ.
    Table g(lib, 6, puppets(), nullptr);
    put(g, Camp{"garde", "ash_guard", "orea_underways", 0, 0, 0, 0, 5, 1, 0});
    me = g.join("lune", "axe", "Kwang", {-1.5, 0, 0}, true, 12);
    g.turn();
    beast = only(g);
    raw(g, beast).hp = raw(g, beast).hp_max = 1e5;
    raw(g, beast).power = 0;
    wound(g, me, beast);
    g.realm.steer(beast, {10, 0, 0}, 1, 0, 0, 0);
    g.realm.steer(me, {40, 0, 0}, 1, 0, 0, 0);
    int uid = raw(g, beast).uid;
    RealmProbe::send_home(g.realm, beast);
    check(g.realm.beast(beast)->life == Life::Returning && g.realm.beast(beast)->helpers.empty(), "rentrer efface les assaillants");
    g.turn();
    check(g.count("return") == 1 && g.count("leave") == 0, "un seul départ raconté");
    g.realm.steer(beast, {}, 1, 0, 0, 0);
    g.turn();
    check(g.realm.beast(beast)->life == Life::Up, "de retour");
    uid = raw(g, beast).uid;
    happen(g, "reset", uid);
    happen(g, "damage", uid, raw(g, me).uid);
    g.turn();
    check(g.count("return") == 2 && g.realm.beast(beast)->life == Life::Up && g.realm.beast(beast)->helpers.empty(), "assaillants d'avant : " + std::to_string(g.realm.beast(beast)->helpers.size()));

    // Elle rompt le combat puis tombe dans le même pas : elle est déjà hors d'atteinte, elle rentre.
    uid = raw(g, beast).uid;
    g.realm.steer(beast, {10, 0, 0}, 1, 0, 0, 0);
    happen(g, "reset", uid);
    happen(g, "death", uid);
    g.turn();
    check(g.realm.beast(beast) && g.realm.beast(beast)->life == Life::Returning && g.realm.remains().empty(), "elle rentre au lieu de tomber");
}

// ---------------------------------------------------------------- part de butin et état de combat

static void shares(const Library& lib) {
    chapter = "parts";
    // Trop loin à la victoire, on n'a plus de part. Juste assez près, si.
    int close_by = 0, away = 0, there = 0;
    for (uint32_t seed = 1; seed <= 12; ++seed) for (int far = 0; far < 2; ++far) {
        Table t(lib, seed, puppets(), nullptr);
        put(t, Camp{"garde", "ash_guard", "orea_underways", 0, 0, 0, 0, 5, 1, 0});
        Id a = t.join("lune", "axe", "Kwang", {-1.5, 0, 0}, true, 12), b = t.join("brume", "blade", "Kwang", {-1.5, 0, 0}, true, 12);
        t.turn();
        const Id beast = only(t);
        raw(t, beast).hp = raw(t, beast).hp_max = 1e5;
        raw(t, beast).power = 0;
        wound(t, a, beast);
        wound(t, b, beast);
        t.realm.steer(a, {lib.rules.share + (far ? 1 : -1), 0, 0}, 1, 0, 0, 0);
        finish(raw(t, beast));
        for (int i = 0; i < 60 && t.realm.unit(beast); ++i) { near_to(t, b, beast); fresh(t, b); t.realm.cast(b, "ab_sword_1", beast); t.turn(); }
        check(t.realm.beast(beast)->life == Life::Down, "vaincue");
        auto left = t.realm.remains().find(beast);
        if (left == t.realm.remains().end()) continue;
        there += int(left->second.shares.count("brume"));
        (far ? away : close_by) += int(left->second.shares.count("lune"));
    }
    check(there > 0 && close_by > 0 && away == 0, "parts : sur place " + std::to_string(there) + ", assez près " + std::to_string(close_by) + ", trop loin " + std::to_string(away));

    // Un butin que le livre refuse reste à son propriétaire, et lui revient dès que le livre l'accepte.
    Table r(lib, 1, puppets(), nullptr);
    put(r, Camp{"garde", "ash_guard", "orea_underways", 0, 0, 0, 0, 500, 1, 0});
    Id me = r.join("lune", "blade", "Kwang", {-1.5, 0, 0}, true, 12);
    r.turn();
    Id beast = only(r);
    finish(raw(r, beast));
    fresh(r, me);
    accepted(r.realm.cast(me, "ab_sword_1", beast), "un seul coup");
    r.turn();
    check(r.realm.fighting(me), "vaincre d'un seul coup met en combat");
    check(r.realm.remains().count(beast) == 1, "un butin à terre");
    if (r.realm.remains().count(beast)) {
        Loot& mine = RealmProbe::remains(r.realm, beast).shares.at("lune");
        const int64_t purse = r.gold("lune");
        mine.gold = Ledger::kMaxAmount + 1;
        r.wait(lib.rules.remains_hold + 1);
        check(r.realm.remains().count(beast) == 1 && r.gold("lune") == purse, "butin refusé, butin gardé");
        mine.gold = 7;
        r.wait(lib.rules.remains_hold + 1);
        check(r.realm.remains().empty() && r.gold("lune") == purse + 7, "puis remis à son propriétaire");
    }

    // Les coups d'une invocation comptent pour son maître : sa part, et l'état de combat.
    Table n(lib, 7, {}, nullptr);
    put(n, Camp{"garde", "ash_guard", "orea_underways", 6, 0, 0, 0, 5, 1, 0});
    me = n.join("necro", "necromancer", "Yin", {-6, 0, 0}, false, 12);
    n.turn();
    beast = only(n);
    raw(n, beast).hp = raw(n, beast).hp_max = 1e5;
    raw(n, beast).power = 0;
    bool struck = false;
    for (int i = 0; i < 20 * 60 && !struck; ++i) {
        if (n.realm.bodies().size() < 3) { fresh(n, me); n.realm.cast(me, "ab_bell_3"); }
        n.turn();
        for (size_t k = n.seen.size(); k-- > 0 && n.seen[k].t >= n.realm.now() - .01;) if (n.seen[k].kind == "damage" && n.seen[k].who == beast) {
            const Body* by = n.realm.body(n.seen[k].by);
            struck |= by && by->kin == Kin::Summon;
        }
    }
    check(struck, "l'invocation a frappé");
    check(n.realm.beast(beast)->helpers.count("necro") == 1 && n.realm.fighting(me), "au nom de son maître");

    // Couper la parole à une créature, ou lui répondre, compte autant qu'un coup.
    for (const char* kind : {"interrupt", "answer"}) {
        Table t(lib, 7, puppets(), nullptr);
        put(t, Camp{"garde", "ash_guard", "orea_underways", 0, 0, 0, 0, 5, 1, 0});
        me = t.join("lune", "axe", "Kwang", {20, 0, 0}, true);
        t.turn();
        beast = only(t);
        check(!t.realm.fighting(me) && t.realm.beast(beast)->helpers.empty(), "au calme");
        happen(t, kind, raw(t, beast).uid, raw(t, me).uid);
        t.turn();
        check(t.realm.fighting(me) && t.realm.beast(beast)->helpers.count("lune") == 1, std::string(kind) + " compte");
        // Être blessé met en combat, même par ce qui n'est plus là : un poison, une créature déjà partie.
        const Id other = t.join("brume", "axe", "Kwang", {25, 0, 0}, true);
        happen(t, "damage", raw(t, other).uid);
        t.turn();
        check(t.realm.fighting(other), "blessé, donc en combat");
        // La vie ne revient qu'une fois le combat derrière soi.
        raw(t, other).hp = raw(t, other).hp_max / 2;
        t.wait(lib.rules.rest_after - .5);
        check(raw(t, other).hp == raw(t, other).hp_max / 2, "aucun repos en combat");
        t.wait(1);
        check(raw(t, other).hp > raw(t, other).hp_max / 2, "repos ensuite");
    }

    // Une créature garde en combat tous ceux qui l'ont combattue, pas seulement celui qu'elle poursuit.
    {
        Table c(lib, 7, puppets(), nullptr);
        put(c, Camp{"garde", "ash_guard", "orea_underways", 0, 0, 0, 0, 5, 1, 0});
        const Id chased = c.join("brume", "axe", "Kwang", {-1.5, 0, 0}, true, 12), aside = c.join("lune", "axe", "Kwang", {4, 0, 0}, true, 12);
        const Id idle = c.join("spectre", "axe", "Kwang", {4, 3, 0}, true, 12);
        c.turn();
        beast = only(c);
        raw(c, beast).hp = raw(c, beast).hp_max = 1e6;
        raw(c, beast).power = 0;
        wound(c, chased, beast);
        wound(c, aside, beast);
        c.realm.steer(aside, {4, 0, 0}, 1, 0, 0, 0);
        for (int i = 0; i < 20 * (lib.rules.combat + 1); ++i) {
            raw(c, beast).threat = {{raw(c, chased).uid, 1e6}, {raw(c, aside).uid, 1}, {raw(c, idle).uid, 1}};
            RealmProbe::beast(c.realm, beast).stirred = c.realm.now();
            c.turn();
        }
        check(raw(c, beast).focus == raw(c, chased).uid, "elle poursuit le premier");
        check(c.realm.fighting(chased) && c.realm.fighting(aside), "celui qu'elle poursuit et celui qui l'a frappée restent en combat");
        check(!c.realm.fighting(idle), "celui qui n'a rien fait, non");
    }

    // Se soigner loin d'une créature qu'on a combattue ne prolonge pas le combat.
    Table s(lib, 7, puppets(), nullptr);
    put(s, Camp{"garde", "ash_guard", "orea_underways", 0, 0, 0, 0, 5, 1, 0});
    me = s.join("lune", "axe", "Kwang", {-1.5, 0, 0}, true, 12);
    Id friend_ = s.join("brume", "axe", "Kwang", {5, 0, 0}, true, 12);
    s.turn();
    beast = only(s);
    raw(s, beast).hp = raw(s, beast).hp_max = 1e5;
    raw(s, beast).power = 0;
    wound(s, me, beast);
    s.realm.steer(me, {-lib.rules.sleep - 5, 0, 0}, 1, 0, 0, 0);
    for (int i = 0; i < 20 * (lib.rules.combat + 1); ++i) { raw(s, beast).threat[raw(s, friend_).uid] = 9; RealmProbe::beast(s.realm, beast).stirred = s.realm.now(); s.turn(); }
    check(!s.realm.fighting(me) && s.realm.beast(beast)->helpers.count("lune") == 1 && !raw(s, beast).threat.empty(), "loin, au calme, mais encore parmi ceux qui l'ont combattue");
    raw(s, me).hp = raw(s, me).hp_max / 2;
    fresh(s, me);
    accepted(s.realm.cast(me, "ab_voie_kwang_x"), "se soigner");
    s.turn();
    check(s.count("heal") > 0 && !s.realm.fighting(me), "se soigner n'est pas combattre");
}

// ---------------------------------------------------------------- tomber et se relever

static void downs(const Library& lib) {
    chapter = "à terre";
    Table t(lib, 8, {}, nullptr);
    t.realm.shrine = {-7, 0, 0};
    put(t, thing("coffre", "chest", "orea_refuge", {}));
    Id me = t.join("lune");
    t.wait(.2);  // la ronde qui ferme les objets hors d'atteinte vient de passer : la suivante est loin
    accepted(t.realm.request(me, "use", {"coffre"}), "coffre ouvert");
    fell(t, me);
    check(t.realm.hero(me)->with.empty() && t.count("close") == 1, "tomber ferme ce qui était ouvert, dans le même pas");
    raw(t, me).statuses.push_back(StatusRow{St::Burn, 10, t.realm.now() + 600, raw(t, me).uid, 0, 1e9});
    t.wait(lib.rules.rise_auto - 1);
    check(!raw(t, me).alive, "personne ne se relève avant l'heure");
    hero(t, me).fought = t.realm.now();  // son poison le mordait encore
    t.wait(1.1);
    check(raw(t, me).alive && t.realm.body(me)->at.x == -7 && t.count("rise") == 1, "relevé tout seul, au refuge");
    check(raw(t, me).statuses.empty(), "sans le mal qui le brûlait");
    check(!t.realm.fighting(me), "et le combat derrière lui");
}

// ---------------------------------------------------------------- quêtes

static void tales(const Library& lib) {
    chapter = "étapes";
    // Un combat ne compte que dans la zone que la quête demande.
    for (const char* zone : {"orea_quay", "orea_underways"}) {
        Table t(lib, 9, puppets(), nullptr);
        put(t, Camp{"garde", "ash_guard", zone, 0, 0, 0, 0, 5, 1, 0});
        Id me = t.join("lune", "blade", "Kwang", {-1.5, 0, 0}, true, 12);
        story(t, "lune").active["q_under_orea"] = {"ash_guards", 0};
        t.turn();
        const Id beast = only(t);
        finish(raw(t, beast));
        fresh(t, me);
        accepted(t.realm.cast(me, "ab_sword_1", beast), "un coup");
        t.turn();
        check(t.realm.beast(beast)->life == Life::Down, "vaincue");
        check(story(t, "lune").active.at("q_under_orea").count == (std::string(zone) == "orea_underways"), std::string("garde vaincu, zone ") + zone + " : " + std::to_string(story(t, "lune").active.at("q_under_orea").count));
    }

    Table t(lib, 9, {}, nullptr);
    put(t, thing("coffre", "chest", "orea_refuge", {}, {"q_first.chest"}));
    put(t, thing("kael", "npc", "orea_quay", {}, {}, "kael"));
    put(t, thing("nyra", "npc", "amber_paths", {}, {}, "nyra"));
    Id me = t.join("lune", "axe", "Kwang", {}, false, lib.reference.rules.level_max);
    // Une étape franchie n'oublie pas de rendre sa place.
    story(t, "lune").active["q_first"] = {"chest", 0};
    accepted(t.realm.request(me, "use", {"coffre"}), "toucher le coffre");
    check(story(t, "lune").active.at("q_first").step == "origin" && t.realm.record("lune")->touched.count("q_first.chest") == 0, "lieu oublié avec son étape");
    // La même personne ne compte pas deux fois.
    story(t, "lune").active["q_bell"] = {"witnesses", 0};
    accepted(t.realm.request(me, "use", {"kael"}), "Kaël");
    accepted(t.realm.request(me, "answer", {"q_bell", "witnesses"}), "un témoin");
    refused(t.realm.request(me, "answer", {"q_bell", "witnesses"}), "Cette personne t’a déjà tout dit", "le même témoin");
    check(story(t, "lune").active.at("q_bell").step == "witnesses" && story(t, "lune").active.at("q_bell").count == 1, "un seul témoin compté");
    // Une personne ne propose pas une quête encore fermée.
    auto offers = [&] { int n = 0; for (auto& s : t.realm.subjects(me, "nyra")) n += s.quest == "q_explore" && s.step.empty(); return n; };
    check(offers() == 0, "quête fermée, quête tue");
    story(t, "lune").active.erase("q_first");
    story(t, "lune").done.insert("q_first");
    check(offers() == 1, "quête ouverte, quête proposée");

    // On ne découvre rien à terre.
    Table a(lib, 9, {}, nullptr);
    put(a, thing("belvedere", "area", "orea_heights", {}, {"q_heights.viewpoints"}));
    me = a.join("lune");
    fell(a, me);
    story(a, "lune").active["q_heights"] = {"viewpoints", 0};
    a.wait(2.1);
    check(story(a, "lune").active.at("q_heights").count == 0, "à terre, le lieu ne compte pas");
    raw(a, me).alive = true;
    raw(a, me).hp = 1;
    a.wait(1.1);
    check(story(a, "lune").active.at("q_heights").count == 1, "debout, il compte");
    a.wait(3);
    check(story(a, "lune").active.at("q_heights").count == 1, "une seule fois");
}

// ---------------------------------------------------------------- objets et camps posés par une carte

static void posed(const Library& lib) {
    chapter = "objets posés";
    std::string error;
    auto bad = [&](const Fixture& f, const char* says) { check(!lib.valid(f, error) && error.find(says) != std::string::npos, std::string(says) + " attendu : « " + error + " »"); };
    const Fixture coins = thing("bourse", "loot", "orea_refuge", {});
    Fixture f = coins;
    f.gold = 5;
    f.items = {{"keel_plate", 2}};
    check(lib.valid(f, error), error);
    for (int64_t gold : {int64_t(-1), Ledger::kMaxAmount + 1}) { f = coins; f.gold = gold; bad(f, "or invalide"); }
    for (const char* kind : {"clue", "chest", "door", "area"}) {
        f = thing("objet", kind, "orea_refuge", {});
        check(lib.valid(f, error), error);
        f.gold = 1;
        bad(f, "seul un butin");
        f.gold = 0;
        f.items = {{"keel_plate", 1}};
        bad(f, "seul un butin");
    }
    f = thing("coffre", "chest", "orea_refuge", {}, {"q_first.chest"});
    check(lib.valid(f, error), error);
    f.zone = "orea_quay";
    bad(f, "autre zone");

    const Camp good{"crabes", "keel_crab", "orea_quay", 0, 0, 0, 5, 5, 50, 0};
    check(lib.valid(good, error), error);
    for (int count : {0, -3, 51, 1000}) { Camp c = good; c.count = count; check(!lib.valid(c, error) && error.find("nombre ou niveau") != std::string::npos, "camp de " + std::to_string(count) + " : « " + error + " »"); }
    for (int level : {-1, lib.reference.rules.level_max + 1}) { Camp c = good; c.level = level; check(!lib.valid(c, error) && error.find("nombre ou niveau") != std::string::npos, "niveau " + std::to_string(level) + " : « " + error + " »"); }
}

// ---------------------------------------------------------------- noms de cibles et quantités écrits de travers

static void spelling(const Library& lib) {
    chapter = "cibles et quantités mal écrites";
    Table t(lib, 1, puppets(), nullptr);
    put(t, Camp{"garde", "ash_guard", "orea_underways", 0, 0, 0, 0, 500, 1, 0});
    put(t, thing("coffre", "chest", "orea_underways", {-1.5, 0, 0}));
    const Id me = t.join("lune", "blade", "Kwang", {-1.5, 0, 0}, true, 12);
    t.turn();
    const Id beast = only(t);
    finish(raw(t, beast));
    fresh(t, me);
    accepted(t.realm.cast(me, "ab_sword_1", beast), "un coup");
    t.turn();
    check(t.realm.remains().count(beast) == 1, "un butin attend");
    // Chacun de ces noms retomberait sur le vrai butin si sa forme n'était pas lue de près.
    for (const std::string& name : {"r:" + std::string(1, char('0' + 10 + beast % 10)), "r:" + std::to_string(uint64_t(1) << 32), "r: " + std::to_string(beast), "s:" + std::to_string(beast), "r:" + std::to_string(beast) + " ",
                                    "r:+" + std::to_string(beast), "r:1844674407370955161" + std::to_string(6 + beast), std::string("r:")})
        refused(t.realm.request(me, "use", {name}), "Cible inconnue", "« " + name + " »");
    if (beast >= 10 && beast < 78) refused(t.realm.request(me, "use", {"r:" + std::string(1, char('0' + beast))}), "Cible inconnue", "une lettre pour un nombre");
    check(t.realm.remains().count(beast) == 1, "et le butin attend toujours");
    accepted(t.realm.request(me, "use", {"r:" + std::to_string(beast)}), "le vrai nom");

    // Une quantité vide ou trop longue ne devient ni « tout », ni un petit nombre après avoir fait le tour des entiers.
    accepted(t.realm.request(me, "use", {"coffre"}), "coffre");
    give(t, "lune", "keel_plate", 9);
    const int64_t purse = t.gold("lune");
    for (const char* qty : {"", "18446744073709551617", "00000000001", "1 ", " 1", "+1", "-1", "1e1", "1.0"}) {
        fresh(t, me);
        t.wait(.5);
        for (const char* what : {"or", "keel_plate"}) refused(t.realm.request(me, "deposit", {what, qty}), "Quantité invalide", std::string("déposer « ") + qty + " » " + what);
    }
    check(t.gold("lune") == purse && t.bag("lune", "keel_plate") == 9, "rien n'a bougé");
    accepted(t.realm.request(me, "deposit", {"keel_plate", "0000000004"}), "dix chiffres au plus");
    check(t.bag("lune", "keel_plate") == 5, "quatre déposées");
}

// ---------------------------------------------------------------- corps, sols retenus et annonces

static void stances(const Library& lib) {
    chapter = "corps";
    {   // Le combat connaît la direction demandée, ramenée à un ; un corps presque immobile n'en demande aucune.
        Table t(lib, 4, puppets(), nullptr);
        const Id me = t.join("lune", "staff", "Yin", {}, true, 12);
        t.realm.steer(me, {}, 1, 0, 3, -4);
        t.turn();
        same(raw(t, me).wx, .6, 1e-12, "direction demandée, x");
        same(raw(t, me).wy, -.8, 1e-12, "direction demandée, y");
        t.realm.steer(me, {}, 1, 0, .05, 0);
        t.turn();
        check(raw(t, me).wx == 0 && raw(t, me).wy == 0, "presque immobile, aucune direction");
        // Un corps que l'hôte porte n'obéit pas à la marche, et personne ne fait marcher une créature.
        t.realm.walk(me, 1, 0);
        check(raw(t, me).wx == 0 && raw(t, me).wy == 0, "marcher, porté par l'hôte");
        same(t.realm.pace(99999), 0, 0, "vitesse de personne");
        t.realm.walk(99999, 1, 0);
        t.realm.steer(99999, {}, 1, 0, 0, 0);
        check(t.realm.body(99999) == nullptr, "aucun corps créé par une demande");
    }
    {
        Table t(lib, 4, {}, nullptr);
        put(t, Camp{"garde", "ash_guard", "orea_underways", 30, 0, 0, 0, 500, 1, 0});
        const Id me = t.join("lune", "axe", "Kwang", {});
        t.turn();
        const Id beast = only(t);
        raw(t, beast).wx = raw(t, beast).wy = 0;
        t.realm.walk(beast, 0, 1);
        check(raw(t, beast).wx == 0 && raw(t, beast).wy == 0, "une créature n'obéit à personne");
        for (double bad : {kNan, kInf, -kInf}) for (int side = 0; side < 2; ++side) {
            t.realm.walk(me, side ? bad : 0, side ? 0 : bad);
            check(std::isfinite(raw(t, me).wx) && std::isfinite(raw(t, me).wy), "direction absurde");
        }
        t.realm.walk(me, 3, 4);
        t.turn();
        check(t.realm.body(me)->at.x > 0 && t.realm.body(me)->at.y > 0, "un joueur que la zone porte marche");
    }
    chapter = "arrivée";
    {   // Un corps regarde dès l'arrivée où regarde son combattant.
        Table t(lib, 4, puppets(), nullptr);
        put(t, Camp{"garde", "ash_guard", "orea_underways", 2, 0, 0, 0, 500, 1, 0});
        const Id me = t.join("lune", "axe", "Kwang", {}, true);
        t.turn();
        for (Id id : {me, only(t)}) {
            same(t.realm.body(id)->fx, raw(t, id).fx, 1e-12, "regard, x");
            same(t.realm.body(id)->fy, raw(t, id).fy, 1e-12, "regard, y");
        }
    }
    chapter = "annonces";
    {   // Une annonce dit où et quand, pour que l'hôte la joue au bon endroit et sans décalage.
        Table t(lib, 4, {}, nullptr);
        t.wait(1);
        const Id me = t.join("lune", "axe", "Kwang", {7, -3, 2});
        const Note& n = t.realm.notes.back();
        check(n.kind == "join" && n.who == me, "arrivée annoncée");
        same(n.t, t.realm.now(), 1e-12, "à l'heure");
        check(t.realm.now() > .9, "et l'heure avance");
        check(n.at.x == t.realm.body(me)->at.x && n.at.y == t.realm.body(me)->at.y && n.at.z == t.realm.body(me)->at.z && n.at.x != 0, "à sa place");
    }
    chapter = "lieu où l'on se relève";
    {   // C'est celui du lieu posé, pas l'origine du monde.
        Library moved = lib;
        for (auto& p : moved.places) if (p.id == "first_steps") { p.x = 12; p.y = -7; p.z = 3; }
        Table t(moved, 4);
        check(t.realm.shrine.x == 12 && t.realm.shrine.y == -7 && t.realm.shrine.z == 3, "au lieu posé");
    }
    chapter = "poser un objet refusé";
    {   // La porte d'entrée vérifie elle-même : un objet ou un camp faux n'entre pas dans la zone.
        Table t(lib, 4, {}, nullptr);
        std::string e;
        check(!t.realm.add(thing("objet", "tapis", "orea_refuge", {}), e) && !e.empty(), "sorte d'objet inconnue");
        check(!t.realm.add(Camp{"rien", "licorne", "orea_quay", 0, 0, 0, 5, 5, 1, 0}, e) && e.find("licorne") != std::string::npos, "créature inconnue : « " + e + " »");
        check(!t.realm.add(Camp{"foule", "keel_crab", "orea_quay", 0, 0, 0, 5, 5, 5000, 0}, e), "cinq mille crabes");
        t.wait(2);
        check(t.realm.bodies().empty(), "et personne n'apparaît");
    }
    chapter = "sols retenus";
    {   // Un cercle garde la hauteur où il est né ; un cercle à ses pieds suit son auteur et ne retient rien.
        bool open = false;
        Host h = puppets();
        h.clear = [&](const Spot&, const Spot&) { return open; };
        Table t(lib, 4, h, nullptr);
        put(t, Camp{"garde", "ash_guard", "orea_underways", 4, 0, 0, 0, 500, 1, 0});
        const Id me = t.join("lune", "staff", "Yin", {}, true, 12);
        t.turn();
        const Id beast = only(t);
        Combat& fight = RealmProbe::fight(t.realm);
        Unit &from = raw(t, me), &to = raw(t, beast);
        to.statuses = {{St::Stun, 1, t.realm.now() + 1000, 0, 0, 0}};  // il ne pose aucun sol à lui
        // Contrairement à une créature, un joueur dont la cible reparaît la vise tout de suite.
        check(!fight.line_of_sight(from, to), "cible cachée");
        open = true;
        check(fight.line_of_sight(from, to), "cible reparue, visée aussitôt");
        t.realm.steer(beast, {4, 0, 9}, -1, 0, 0, 0);
        t.turn();
        check(!fight.line_of_sight(from, to), "un étage plus haut, hors de vue");

        t.realm.steer(beast, {.5, 0, 0}, -1, 0, 0, 0);
        t.turn();
        check(fight.reaches(from.x, from.y, from, to) && RealmProbe::grounds(t.realm) == 0, "cercle à ses pieds : rien à retenir");
        check(fight.reaches(2, 0, from, to) && RealmProbe::grounds(t.realm) == 1, "cercle posé plus loin : sa hauteur est retenue");
        for (int i = 0; i < 8; ++i) { t.wait(1); fight.reaches(2, 0, from, to); }
        check(RealmProbe::grounds(t.realm) == 1, "retenue tant qu'il sert");
        t.wait(6);
        check(RealmProbe::grounds(t.realm) == 0, "puis oubliée");
        // Tout près de son auteur, il est à la hauteur de l'auteur, même si la cible au même endroit est au-dessus.
        const double above = lib.rules.reach_height + .5;
        t.realm.steer(beast, {.3, 0, above}, -1, 0, 0, 0);
        t.turn();
        from.focus = to.uid;
        check(!fight.reaches(from.x + .005, from.y, from, to), "au sol, il n'atteint pas l'étage");
    }
}

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    Library lib;
    std::string error;
    if (!lib.load(read_tables(argv[1]), error)) { std::printf("ECHEC lecture : %s\n", error.c_str()); return 1; }
    money(lib);
    books(lib);
    doors(lib);
    schools(lib);
    pace(lib);
    sight(lib);
    lairs(lib);
    shares(lib);
    downs(lib);
    tales(lib);
    posed(lib);
    spelling(lib);
    stances(lib);
    if (failures) { std::printf("%d echec(s)\n", failures); return 1; }
    std::printf("OK regles : argent, grand livre, demandes, ecoles, vitesse, visee, camps, parts, a terre, etapes, objets poses, noms de travers, corps\n");
    return 0;
}
