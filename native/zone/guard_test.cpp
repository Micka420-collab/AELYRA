// Essais des défauts trouvés à la relecture : règles, triche et mémoire. Chaque section rejoue un cas qui passait.
//   guard_test <design/data>
#include "zone/table_test.h"

// ---------------------------------------------------------------- quêtes

static void quests(const Library& lib) {
    chapter = "quêtes";
    // Un choix sans personne en face se fait devant l'objet que la carte lui donne.
    for (auto& row : std::vector<std::vector<const char*>>{{"q_oath_links", "gift", "orea_underways", "give_song"}, {"q_rare_mount", "company", "star_ridge", "wait_lynx"}}) {
        Table t(lib, 1, {}, nullptr);
        put(t, thing("place", "clue", row[2], {}, {std::string(row[0]) + "." + row[1]}));
        Id me = t.join("lune");
        refused(t.realm.request(me, "use", {"place"}), "Rien de plus à voir ici", "avant la quête");
        story(t, "lune").active[row[0]] = {row[1], 0};
        accepted(t.realm.request(me, "use", {"place"}), "ouvrir le choix");
        auto talk = t.realm.subjects(me, "place");
        check(talk.size() == 1 && talk[0].completes, "le choix est proposé");
        refused(t.realm.request(me, "answer", {row[0], row[1]}), t.realm.request(me, "answer", {row[0], row[1]}).why, "sans option");
        accepted(t.realm.request(me, "answer", {row[0], row[1], row[3]}), std::string("choisir pour ") + row[0]);
        check(story(t, "lune").active.at(row[0]).step != row[1], "l'étape avance");
    }
    std::string error;
    for (const char* key : {"", "none", "Porte", "porte du quai", "é", "a:b"}) check(!lib.valid(thing(key, "door", "orea_quay", {}), error), std::string("nom d'objet refusé : ") + key);
    check(lib.valid(thing("porte_2", "door", "orea_quay", {}), error), error);
    Fixture wrong = thing("faux", "door", "orea_underways", {}, {"q_oath_links.gift"});
    check(!lib.valid(wrong, error), "un choix ne se pose pas sur une porte");

    // Chacun propose ses quêtes là où il vit.
    int offered = 0;
    for (auto& q : lib.story.quests()) {
        Table t(lib, 1, {}, nullptr);
        put(t, thing("donneur", "npc", lib.folk.at(q.npc).zone.c_str(), {}, {}, q.npc.c_str()));
        Id me = t.join("lune", "axe", "Kwang", {}, false, lib.reference.rules.level_max);
        story(t, "lune").done.insert(q.needs.begin(), q.needs.end());
        if (lib.story.refusal(story(t, "lune"), q.id, t.realm.world)) continue;
        bool found = false;
        for (auto& s : t.realm.subjects(me, "donneur")) found |= s.quest == q.id && s.step.empty();
        check(found, q.id + " n'est jamais proposée par " + q.npc);
        ++offered;
    }
    check(offered > 100, "quêtes proposées : " + std::to_string(offered));

    // Ramasser avant que la quête ne le demande ne la bloque pas, et ne donne rien deux fois.
    Table l(lib, 1, {}, nullptr);
    for (int i = 0; i < 3; ++i) {
        Fixture leaf = thing(("feuille" + std::to_string(i)).c_str(), "loot", "orea_quay", {i * .5, 0, 0}, {"q_captain_tea.leaves"});
        leaf.gold = 1;
        put(l, leaf);
    }
    Id me = l.join("lune");
    const int64_t purse = l.gold("lune");
    for (int i = 0; i < 3; ++i) accepted(l.realm.request(me, "use", {"feuille" + std::to_string(i)}), "ramasser");
    refused(l.realm.request(me, "use", {"feuille0"}), "Butin déjà ramassé", "deux fois sans quête");
    story(l, "lune").active["q_captain_tea"] = {"leaves", 0};
    for (int i = 0; i < 3; ++i) accepted(l.realm.request(me, "use", {"feuille" + std::to_string(i)}), "compter une feuille déjà prise");
    check(story(l, "lune").active.at("q_captain_tea").step == "brew" && l.gold("lune") == purse + 3, "étape passée, rien donné en double");

    // Interroger deux habitants : une étape peut s'attacher à plusieurs personnes.
    Table b(lib, 1, {}, nullptr);
    put(b, thing("kael", "npc", "orea_quay", {}, {}, "kael"));
    put(b, thing("alva", "npc", "orea_quay", {1, 0, 0}, {"q_bell.witnesses"}, "alva"));
    me = b.join("lune");
    story(b, "lune").active["q_bell"] = {"witnesses", 0};
    accepted(b.realm.request(me, "use", {"alva"}), "Alva");
    accepted(b.realm.request(me, "use", {"alva"}), "Alva encore");
    check(story(b, "lune").active.at("q_bell").count == 1, "une personne ne compte qu'une fois");
    accepted(b.realm.request(me, "use", {"kael"}), "Kaël");
    accepted(b.realm.request(me, "answer", {"q_bell", "witnesses"}), "Kaël répond");
    check(story(b, "lune").active.at("q_bell").step == "bell", "deux témoins suffisent");
    Table f(lib, 1, {}, nullptr);
    put(f, thing("tovan", "npc", "orea_refuge", {}, {"q_first.chest"}, "tovan"));
    me = f.join("lune");
    accepted(f.realm.request(me, "use", {"tovan"}), "parler");
    accepted(f.realm.request(me, "accept", {"q_first"}), "accepter");
    accepted(f.realm.request(me, "use", {"tovan"}), "reparler");
    check(story(f, "lune").active.at("q_first").step == "origin", "étape attachée à Tovan franchie");

    // Un duel avec une personne ne se gagne pas sur une bête ; un combat sans nom, si.
    Table d(lib, 1, {}, nullptr);
    put(d, Camp{"araignees", "seam_stalker", "suture_border", 2, 0, 0, 0, 0, 1, 0});
    me = d.join("lune");
    d.wait(1);
    story(d, "lune").active["q_border_rules"] = {"bout", 0};
    Id beast = d.prey(me);
    finish(raw(d, beast));
    check(d.slay(me, beast), "bête vaincue");
    check(story(d, "lune").active.at("q_border_rules").step == "bout", "Ondrée attend toujours");
    const auto& due = *story(d, "lune").active.find("q_border_rules");  // des noms lus dans la fiche que l'étape va remplacer
    accepted(d.realm.witness(me, due.first, due.second.step), "le serveur constate le duel");

    // Un gardien de raid ne compte que pour une équipe assez nombreuse, vue sur place par la zone. Personne ne déclare son équipe.
    struct Raid { int fighters, away; const char* step; };
    for (const Raid& w : {Raid{1, 0, "keeper"}, Raid{3, 0, "keeper"}, Raid{4, 1, "keeper"}, Raid{4, 0, "casket"}}) {
        Table g(lib, 1, puppets(), nullptr);
        put(g, Camp{"gardien", "first_ash_guard", "orea_underways", 0, 0, 0, 0, 500, 1, 0});
        const char* names[] = {"lune", "orme", "pluie", "quai"};
        std::vector<Id> team;
        for (int i = 0; i < 4; ++i) {
            team.push_back(g.join(names[i], "blade", "Kwang", {i >= 4 - w.away ? -300.0 : -1.5, 0, 0}, true, lib.reference.rules.level_max));
            story(g, names[i]).active["q_heart"] = {"keeper", 0};
        }
        g.turn();
        const Id keeper = only(g);
        for (int i = 1; i < w.fighters; ++i) RealmProbe::beast(g.realm, keeper).helpers.insert(names[i]);
        finish(raw(g, keeper));
        fresh(g, team[0]);
        accepted(g.realm.cast(team[0], "ab_sword_1", keeper), "un coup");
        g.turn();
        check(g.realm.beast(keeper)->life == Life::Down, "gardien vaincu");
        const std::string what = std::to_string(w.fighters) + " au combat, dont " + std::to_string(w.away) + " au loin : ";
        for (int i = 0; i < 4 - w.away; ++i) {
            const std::string want = i < w.fighters ? w.step : "keeper", got = story(g, names[i]).active.at("q_heart").step;
            check(got == want, what + names[i] + " est à l'étape " + got);
        }
        if (w.away) check(story(g, "quai").active.at("q_heart").step == "keeper", what + "rien à trois cents mètres");
    }
    {   // Un donjon fini se constate avec le nombre de personnes que le serveur y a vues.
        Table g(lib, 1, {}, nullptr);
        const Id alone = g.join("lune");
        story(g, "lune").active["q_raid"] = {"keeper", 0};
        refused(g.realm.witness(alone, "q_raid", "keeper"), "Équipe trop petite", "un raid fini seul");
        refused(g.realm.witness(alone, "q_raid", "keeper", 3), "Équipe trop petite", "un raid fini à trois");
        accepted(g.realm.witness(alone, "q_raid", "keeper", 4), "un raid fini à quatre");
        check(story(g, "lune").active.at("q_raid").step == "return_names", "raid constaté");
    }
    {   // Changer de camp dans une quête referme l'étape d'une autre : elle passe à la bonne, rend ses lieux et l'écran l'apprend.
        Table g(lib, 1, {}, nullptr);
        put(g, thing("maelys", "npc", "orea_quay", {}, {}, "maelys"));
        const Id lune = g.join("lune");
        story(g, "lune").active["q_tide_child"] = {"entrust", 0};
        story(g, "lune").active["q_under_orea"] = {"sounding", 0};
        RealmProbe::record(g.realm, "lune").touched["q_under_orea.sounding"].insert("puits");
        accepted(g.realm.request(lune, "use", {"maelys"}), "Relisène");
        accepted(g.realm.request(lune, "answer", {"q_tide_child", "entrust", "entrust_idran"}), "choisir un camp");
        check(story(g, "lune").active.at("q_under_orea").step == "oath_door", "l'autre quête attend à " + story(g, "lune").active.at("q_under_orea").step);
        check(!g.realm.record("lune")->touched.count("q_under_orea.sounding"), "lieu oublié avec l'étape refermée");
        g.turn();
        const Note* told = g.last("quest_step");
        check(told && told->what == "q_under_orea" && told->flag, "l'étape refermée est annoncée elle aussi");
    }
    {   // Le vote de la ville se clôt pendant qu'on joue : le bulletin se ferme pour tous, présents ou non, et un récit prend sa place.
        Table g(lib, 1, {}, nullptr);
        put(g, thing("soren", "npc", "orea_quay", {}, {}, "soren"));
        g.realm.world = {12, {}};
        const Id lune = g.join("lune"), orme = g.join("orme"), pluie = g.join("pluie");
        for (const char* who : {"lune", "orme", "pluie"}) story(g, who).active["q_storm"] = {"vote", 0};
        for (const char* who : {"lune", "orme"}) RealmProbe::record(g.realm, who).touched["q_storm.vote"].insert("soren");
        accepted(g.realm.request(pluie, "use", {"soren"}), "Digueval");
        accepted(g.realm.request(pluie, "answer", {"q_storm", "vote", "vote_ask"}), "voter à temps");
        g.realm.leave(orme);
        g.turn();
        g.seen.clear();
        std::map<std::string, uint32_t> read;
        for (const char* who : {"lune", "orme", "pluie"}) read[who] = g.realm.record(who)->revision;
        g.realm.turn({13, {{"storm_of_oaths", "district_moved"}}});
        g.turn();
        for (const char* who : {"lune", "orme"}) {
            check(story(g, who).active.at("q_storm").step == "rung", std::string(who) + " entend la décision au lieu de voter");
            check(!g.realm.record(who)->touched.count("q_storm.vote"), std::string(who) + " : lieu oublié avec le bulletin");
        }
        check(story(g, "pluie").active.at("q_storm").step == "dawn" && story(g, "pluie").flags.count("voted_ask"), "qui a voté garde son bulletin");
        for (auto& r : read) check(g.realm.record(r.first)->revision > r.second, r.first + " : journal à relire");
        check(g.count("quest_step") == 1 && g.last("quest_step")->who == lune && g.last("quest_step")->flag, "seul l'écran d'une personne présente l'apprend");
        accepted(g.realm.request(lune, "use", {"soren"}), "Digueval raconte");
        refused(g.realm.request(lune, "answer", {"q_storm", "vote", "vote_hold"}), "Étape déjà franchie ou pas encore atteinte", "voter trop tard");
        accepted(g.realm.request(lune, "answer", {"q_storm", "rung"}), "entendre la décision");
        check(story(g, "lune").active.at("q_storm").step == "dawn" && !story(g, "lune").flags.count("voted_hold"), "la nuit finit sans bulletin");
    }
    {   // Entre deux zones quand le vote se clôt : aucune des deux ne l'a remis à jour. L'arrivée s'en charge, mais jamais avec de vieilles nouvelles.
        Table here(lib, 1, {}, nullptr), there(lib, 2, {}, nullptr);
        const StoryWorld before{12, {}}, after{13, {{"storm_of_oaths", "district_moved"}}};
        here.realm.world = there.realm.world = before;
        here.realm.leave(here.join("lune"));
        story(here, "lune").active["q_storm"] = {"vote", 0};
        RealmProbe::record(here.realm, "lune").touched["q_storm.vote"].insert("soren");
        Passage trip;
        check(here.realm.depart("lune", trip, error), "départ : " + error);
        here.realm.turn(after);
        there.realm.turn(after);
        check(there.realm.settle(trip, error), "arrivée : " + error);
        check(story(there, "lune").active.at("q_storm").step == "rung", "le bulletin s'est fermé pendant le trajet");
        check(!there.realm.record("lune")->touched.count("q_storm.vote"), "lieu oublié avec lui");
        Table slow(lib, 3, {}, nullptr);
        slow.realm.world = before;
        check(there.realm.depart("lune", trip, error) && slow.realm.settle(trip, error), "vers une zone en retard : " + error);
        check(story(slow, "lune").active.at("q_storm").step == "rung", "une zone en retard ne change rien");
        slow.realm.turn(after);
        check(story(slow, "lune").active.at("q_storm").step == "rung", "ni quand elle l'apprend");
    }

    // Niveau : décidé par le serveur, jamais en baisse, appliqué hors d'un geste.
    Table r(lib, 1);
    check(!r.realm.raise("lune", 2, error), "personnage inconnu");
    me = r.join("lune", "bow");
    const double hp = r.realm.unit(me)->hp_max;
    const size_t known = r.realm.unit(me)->stats.abilities.size();
    check(!r.realm.raise("lune", 99, error) && !r.realm.raise("lune", 0, error), "niveaux impossibles");
    Unit& archer = raw(r, me);
    check(r.realm.raise("lune", 12, error), error);
    archer.hp = archer.hp_max / 2;
    r.turn();
    check(archer.hp_max > hp && archer.stats.abilities.size() > known && r.realm.record("lune")->level == 12 && story(r, "lune").level == 12, "niveau 12 appliqué");
    same(archer.hp / archer.hp_max, .5, .02, "même part de vie");
    check(!r.realm.raise("lune", 11, error), "jamais en baisse");
    // Pendant une incantation, les valeurs attendent : le geste en cours lit encore les anciennes.
    r.go(me, 14, 0);
    Id crab = r.prey(me);
    for (int i = 0; i < 400 && !archer.acting; ++i) { for (auto& ab : archer.stats.abilities) if (ab.cast > 0 && r.realm.cast(me, ab.id, crab).ok) break; if (!archer.acting) { r.realm.walk(me, 1, 0); r.turn(); } }
    r.realm.walk(me, 0, 0);
    if (archer.acting) {
        check(r.realm.raise("lune", 13, error), error);
        r.turn();
        check(archer.acting && archer.stats.level == 12, "geste en cours intact");
        r.wait(3);
        check(!RealmProbe::heroes(r.realm).at(me).stale && archer.stats.level == 13, "valeurs appliquées ensuite");
    } else {
        check(false, "un geste avec incantation");
    }
    r.realm.leave(me);
    check(r.realm.raise("lune", lib.reference.rules.level_max, error), "aussi pour un absent");
}

// ---------------------------------------------------------------- bourse de chasse

static void purse(const Library& lib) {
    chapter = "bourse de chasse";
    Table t(lib, 4, {}, nullptr);
    Camp camp{"crabes", "keel_crab", "orea_quay", 3, 0, 0, 2, 1, 40, 0};
    put(t, camp);
    Id me = t.join("lune", "bow", "Voyageur");
    raw(t, me).hp_max = raw(t, me).hp = 1e6;
    auto hunt = [&](int wanted) {
        const int64_t gold = t.gold("lune");
        const Purse& p = RealmProbe::record(t.realm, "lune").purse;
        for (int64_t i = 0, done = 0, last = p.kills; i < 200000 && done < wanted; done += p.kills >= last ? p.kills - last : p.kills, last = p.kills, ++i) {
            for (auto& b : t.realm.bodies()) if (b.second.kin == Kin::Beast && t.realm.unit(b.first)) finish(raw(t, b.first));
            RealmProbe::record(t.realm, "lune").growth.points = 0;  // la bourse grandit avec le niveau : ici il ne bouge pas
            raw(t, me).cooldowns.clear();
            raw(t, me).endurance = 100;
            raw(t, me).hp = raw(t, me).hp_max;
            Id prey = t.prey(me);
            if (prey) for (auto& ab : t.realm.unit(me)->stats.abilities) if (t.realm.cast(me, ab.id, prey).ok) break;
            t.turn();
        }
        t.wait(lib.rules.remains_hold + 2);  // le butin non ramassé rejoint le sac
        return t.gold("lune") - gold;
    };
    const int64_t daily = int64_t(lib.hunt.purse + lib.hunt.per_level);
    t.realm.epoch = 4 * 86400.0;  // un lundi : la semaine commence
    check(hunt(200) == daily, "un jour ne remplit qu'une bourse");
    check(t.bag("lune", "keel_plate") > 0, "les matières continuent");
    int64_t week = daily;
    for (int day = 1; day < 7; ++day) {
        t.realm.epoch += 86400;
        const int64_t got = hunt(60);
        check(got <= daily, "bourse du jour");
        week += got;
    }
    check(week == daily * int64_t(lib.hunt.days), "cinq bourses par semaine : " + std::to_string(week));
    t.realm.epoch += 86400;
    check(hunt(60) == daily, "nouvelle semaine");
    // Fatigue : au-delà de 400 victoires, un quart des matières.
    t.realm.epoch += 86400;
    int64_t plates = t.bag("lune", "keel_plate");
    hunt(int(lib.hunt.kills));
    const double fresh = double(t.bag("lune", "keel_plate") - plates) / double(lib.hunt.kills);
    plates = t.bag("lune", "keel_plate");
    hunt(int(lib.hunt.kills) * 2);
    same(double(t.bag("lune", "keel_plate") - plates) / double(lib.hunt.kills * 2) / fresh, lib.hunt.tired, .12, "fatigue");
    // Un inconnu de haut niveau, sans service rendu, n'a droit qu'à une petite part.
    Record& r = RealmProbe::record(t.realm, "lune");
    r.level = 20;
    t.realm.epoch += 14 * 86400;
    check(hunt(60) == int64_t((lib.hunt.purse + 20 * lib.hunt.per_level) * lib.hunt.stranger), "inconnu du port");
    t.realm.epoch += 86400;
    r.served = t.realm.epoch + t.realm.now();
    check(hunt(60) > int64_t(lib.hunt.purse), "service rendu");
    check(t.realm.ledger.audit().empty(), "grand livre juste");
}

// ---------------------------------------------------------------- qui mérite sa part

static void merit(const Library& lib) {
    chapter = "part de butin";
    Table t(lib, 6, {}, nullptr);
    put(t, Camp{"gardes", "ash_guard", "orea_underways", 0, 0, 0, 0, 5, 1, 0});
    Id hunter = t.join("chasseur", "axe", "Kwang", {1, 0, 0}, false, 12), idle = t.join("passant", "axe", "Kwang", {0, 5, 0}, false, 12);
    Id selfish = t.join("egoiste", "axe", "Kwang", {0, 50, 0}, false, 12), healer = t.join("soigneur", "staff", "Yin", {0, -9, 0}, false, 12);
    std::string mend;
    for (auto& ab : t.realm.unit(healer)->stats.abilities) if (ab.shape == Shape::Ally) for (auto& e : ab.effects) if (e.type == Fx::Heal) mend = ab.id;
    check(!mend.empty(), "un soin");
    int kills = 0, passive = 0, alone = 0, healed = 0;
    for (int n = 0; n < 30; ++n) {
        for (Id who : {hunter, idle, selfish, healer}) { raw(t, who).hp = raw(t, who).hp_max * .5; raw(t, who).cooldowns.clear(); raw(t, who).alive = true; }
        t.wait(6);
        Id beast = t.prey(hunter);
        if (!beast || !t.realm.unit(beast)) continue;
        raw(t, beast).hp = raw(t, beast).hp_max = 1e5;
        raw(t, beast).power = 0;
        bool helped = false;
        for (int i = 0; i < 120; ++i) {
            for (auto& ab : t.realm.unit(hunter)->stats.abilities) if (t.realm.cast(hunter, ab.id, beast).ok) break;
            raw(t, hunter).hp = raw(t, hunter).hp_max * .5;
            
            if (i > 40 && !helped) helped = t.realm.cast(healer, mend, hunter).ok;
            if (i == 50) t.realm.cast(selfish, "ab_voie_kwang_x");
            const Spot a = t.realm.body(hunter)->at, b = t.realm.body(beast)->at, c = t.realm.body(healer)->at;
            const bool late = !helped && std::hypot(a.x - c.x, a.y - c.y) > 6;
            t.realm.walk(healer, late ? a.x - c.x : 0, late ? a.y - c.y : 0);
            t.realm.walk(hunter, std::hypot(b.x - a.x, b.y - a.y) > 1.2 ? b.x - a.x : 0, std::hypot(b.x - a.x, b.y - a.y) > 1.2 ? b.y - a.y : 0);
            t.turn();
        }
        check(!t.realm.fighting(selfish), "se soigner au loin n'engage pas au combat");
        finish(raw(t, beast));
        if (!t.slay(hunter, beast)) continue;
        ++kills;
        const Beast* dead = t.realm.beast(beast);
        passive += dead && dead->helpers.count("passant");
        alone += dead && dead->helpers.count("egoiste");
        healed += dead && dead->helpers.count("soigneur");
    }
    check(kills > 10, "combats menés : " + std::to_string(kills));
    check(passive == 0, "rester à côté ne donne rien : " + std::to_string(passive));
    check(alone == 0, "se soigner soi-même ne donne rien : " + std::to_string(alone));
    check(healed == kills, "soigner un combattant donne sa part : " + std::to_string(healed) + " sur " + std::to_string(kills));
}

// Reprendre son souffle à l'autre bout de la zone n'attire pas une bête qui ne vous a jamais vu.
static void breath(const Library& lib) {
    chapter = "souffle au loin";
    Table t(lib, 6, {}, nullptr);
    put(t, Camp{"gardes", "ash_guard", "orea_underways", 0, 0, 0, 0, 5, 1, 0});
    Id near_one = t.join("proche", "axe", "Kwang", {3, 0, 0}, false, 12), away = t.join("loin", "axe", "Kwang", {0, 45, 0}, false, 12);
    t.wait(1);
    Id beast = t.prey(near_one);
    raw(t, beast).power = 0;
    for (int i = 0; i < 100 && raw(t, beast).threat.empty(); ++i) t.turn();
    check(raw(t, beast).threat.size() == 1, "la bête a remarqué son voisin");
    raw(t, away).hp *= .5;
    accepted(t.realm.cast(away, "ab_voie_kwang_x"), "Second souffle");
    t.wait(1);
    check(raw(t, away).hp > raw(t, away).hp_max * .6, "soigné");
    check(raw(t, beast).threat.size() == 1 && raw(t, beast).focus == t.realm.body(near_one)->uid && !t.realm.fighting(away), "la bête ne change pas de proie");
    // Celle qui vous a remarqué vous garde à l'œil, que vous vous soigniez ou non.
    raw(t, near_one).hp *= .5;
    accepted(t.realm.cast(near_one, "ab_voie_kwang_x"), "Second souffle au contact");
    t.wait(1);
    check(raw(t, beast).threat.size() == 1 && raw(t, beast).focus == t.realm.body(near_one)->uid && t.realm.fighting(near_one), "toujours remarqué");
    check(t.realm.beast(beast)->helpers.empty(), "aucune part pour autant");
}

// Un geste garde sa direction, même si le corps se retourne avant qu'on le raconte.
static void aims(const Library& lib) {
    chapter = "direction du coup";
    for (const char* cls : {"blade", "axe"}) {  // l'une frappe aussitôt, l'autre arme son coup
        Table t(lib, 8, {}, nullptr);
        Id who = t.join("tournant", cls, "Kwang", {}, true, 4);
        const std::string blow = std::string("ab_") + (cls[0] == 'b' ? "sword" : "axe") + "_1";
        t.realm.steer(who, {}, 0, 1, 0, 0);
        t.turn();
        accepted(t.realm.cast(who, blow), blow);
        t.realm.steer(who, {}, -1, 0, 0, 0);
        t.wait(.4);
        for (const char* kind : {"cast", "ability"}) {
            const Note* n = t.last(kind);
            if (!n) { check(cls[0] == 'b' && kind[0] == 'c', std::string(kind) + " absent, " + cls); continue; }
            same(n->dx, 0, 1e-9, std::string(kind) + " vers x, " + cls);
            same(n->dy, 1, 1e-9, std::string(kind) + " vers y, " + cls);
        }
        same(t.realm.body(who)->fx, -1, 1e-9, "le corps, lui, a tourné");
    }
    // Une créature arme son coup vers sa proie, qui passe derrière elle avant la fin.
    Table t(lib, 9, {}, nullptr);
    put(t, Camp{"garde", "ash_guard", "orea_underways", 0, 0, 0, 0, 5, 1, 0});
    Id who = t.join("souple", "axe", "Kwang", {2, 0, 0}, true, 12);
    double dx = 0;
    for (int i = 0; i < 400 && !t.count("cast"); ++i) { t.realm.steer(who, {2, 0, 0}, -1, 0, 0, 0); t.turn(); }
    const Note* n = t.last("cast");
    check(n != nullptr, "la créature frappe");
    if (!n) return;
    dx = n->dx;
    same(dx, 1, .05, "vers sa proie");
    const Id beast = n->who;
    t.seen.clear();
    for (int i = 0; i < 100 && !t.count("ability"); ++i) { t.realm.steer(who, {-2, 0, 0}, 1, 0, 0, 0); t.turn(); }
    const Note* hit = t.last("ability");
    check(hit && hit->who == beast && std::fabs(hit->dx - dx) < 1e-9, "le coup part où il était annoncé");
}

// ---------------------------------------------------------------- vitesse, hasard, renforts

static void fair(const Library& lib) {
    chapter = "vitesse et hasard";
    // Une direction n'est pas une vitesse : aussi longue soit-elle, on marche à l'allure des règles.
    struct Way { double x, y, share; };
    const double huge = 999999;
    for (auto& w : std::vector<Way>{{huge, huge, 1}, {-huge, huge, 1}, {huge, 1, 1}, {3, 4, 1}, {1, 0, 1}, {.3, .4, .5}, {0, 0, 0}, {NAN, 1, 0}, {INFINITY, 0, 0}, {1e300, 1e300, 0}}) {
        Table t(lib, 4, {}, nullptr);
        Id who = t.join("marcheur");
        t.realm.walk(who, w.x, w.y);
        t.wait(2);
        const Spot at = t.realm.body(who)->at;
        same(std::hypot(at.x, at.y), 2 * w.share * t.realm.pace(who), 1e-6, "chemin en deux secondes, direction " + std::to_string(w.x) + " " + std::to_string(w.y));
    }

    // Le hasard de l'hôte remplace la suite prévisible, à chaque pas, pour les coups comme pour le butin.
    uint32_t asked = 0;
    Host h;
    h.dice = [&asked] { return ++asked * 2654435761u; };
    Table t(lib, 4, h, nullptr);
    t.join("joueur");
    for (int i = 0; i < 20; ++i) {
        Rng blows = RealmProbe::fight(t.realm).rng, loot = RealmProbe::loot_dice(t.realm);
        blows.next();
        loot.next();
        const uint32_t before = asked;
        t.turn();
        check(asked == before + 2, "deux tirages par pas");
        check(RealmProbe::fight(t.realm).rng.state == (asked - 1) * 2654435761u && RealmProbe::loot_dice(t.realm).state == asked * 2654435761u, "suites reprises du hasard de l'hôte");
        check(RealmProbe::fight(t.realm).rng.state != blows.state && RealmProbe::loot_dice(t.realm).state != loot.state, "le tirage suivant ne se déduit pas du précédent");
    }
    // Même graine, hasard différent : ni les mêmes créatures, ni les mêmes places. Sans hasard, un essai se rejoue à l'identique.
    auto camp = [&lib](Host host) {
        Table c(lib, 4, std::move(host), nullptr);
        put(c, Camp{"crabes", "keel_crab", "orea_quay", 0, 0, 0, 9, 5, 6, 0});
        c.join("joueur");
        c.turn();
        std::string all;
        for (auto& b : c.realm.bodies()) if (const Beast* one = c.realm.beast(b.first)) all += one->variant + " " + std::to_string(b.second.at.x) + " ";
        return all;
    };
    uint32_t other = 77;
    Host o;
    o.dice = [&other] { return other = other * 48271u + 11; };
    check(camp({}) == camp({}), "sans hasard de l'hôte, la graine suffit à rejouer");
    check(camp(h) != camp({}) && camp(h) != camp(o), "avec lui, la graine n'apprend rien");

    // Faire fuir un chef puis revenir n'empile pas ses renforts.
    Table b(lib, 6, {}, nullptr);
    put(b, Camp{"chef", "first_ash_guard", "orea_underways", 0, 0, 0, 0, 5, 1, 0});
    Id me = b.join("brave", "axe", "Kwang", {4, 0, 0}, true, 12);
    b.wait(1);
    const Id chief = b.prey(me);
    for (int visit = 0; visit < 4; ++visit) {
        size_t most = 0;
        for (int i = 0; i < 400 && most < 4; ++i) {
            Unit& hero = raw(b, me);
            hero.hp = hero.hp_max = 1e7;
            raw(b, chief).threat[hero.uid] += 1;
            raw(b, chief).hp = raw(b, chief).hp_max * .5;
            b.realm.steer(me, {4, 0, 0}, -1, 0, 0, 0);
            b.turn();
            most = std::max(most, b.realm.bodies().size());
        }
        check(most == 4, "un chef, deux renforts, un joueur : " + std::to_string(most) + " corps");
        // Hors de laisse, mais assez près pour que le camp reste éveillé.
        const int homes = b.count("home");
        for (int i = 0; i < 20 * 60 && b.count("home") == homes; ++i) {
            b.realm.steer(me, {(lib.rules.wake + lib.rules.sleep) / 2, 0, 0}, -1, 0, 0, 0);
            b.turn();
        }
        check(b.count("home") == homes + 1, "le chef est rentré");
        for (int i = 0; i < 20 * 30 && b.realm.bodies().size() > 2; ++i) b.turn();
        check(b.realm.bodies().size() == 2, "renforts partis avec le combat : " + std::to_string(b.realm.bodies().size()) + " corps");
    }

    // Le chef renonce pendant que ses renforts se battent encore : leurs corps partent dans le même pas, et leurs places reviennent.
    for (int way = 0; way < 2; ++way) {
        for (int i = 0; i < 400 && b.realm.bodies().size() < 4; ++i) {
            Unit& hero = raw(b, me);
            hero.hp = hero.hp_max = 1e7;
            raw(b, chief).threat[hero.uid] += 1;
            raw(b, chief).hp = raw(b, chief).hp_max * .5;
            b.realm.steer(me, {4, 0, 0}, -1, 0, 0, 0);
            b.turn();
        }
        check(b.realm.bodies().size() == 4, "chef et renforts en combat");
        const int gone = b.count("vanish");
        // Trop loin de chez lui, Combat le rappelle dès la fin de son geste. Planté sans pouvoir frapper, c'est la zone qui le rappelle.
        for (int i = 0; !way && i < 100 && b.realm.beast(chief)->life == Life::Up; ++i) {
            raw(b, chief).x = raw(b, chief).hx + raw(b, chief).stats.leash + 5;
            check(b.realm.bodies().size() == 4, "renforts encore là");
            b.turn();
        }
        if (way) RealmProbe::send_home(b.realm, chief);
        check(b.realm.bodies().size() == 2, "renforts renvoyés : " + std::to_string(b.realm.bodies().size()) + " corps");
        b.turn();
        check(b.count("vanish") == gone + 2, "départ des renforts annoncé " + std::to_string(b.count("vanish") - gone) + " fois");
        for (int i = 0; i < 20 * 60 && (!b.realm.beast(chief) || b.realm.beast(chief)->life != Life::Up); ++i) { b.realm.steer(me, {(lib.rules.wake + lib.rules.sleep) / 2, 0, 0}, -1, 0, 0, 0); b.turn(); }
    }
    check(RealmProbe::fight(b.realm).units.size() <= 5, "places réutilisées : " + std::to_string(RealmProbe::fight(b.realm).units.size()));
}

// ---------------------------------------------------------------- triche

static void cheats(const Library& lib) {
    chapter = "triche";
    std::string error;
    // Endormir puis réveiller un camp ne retire pas ses variantes au sort.
    Table v(lib, 8);
    std::set<std::string> drawn;
    for (int n = 0; n < 40; ++n) {
        Id me = v.join("lune", "axe", "Kwang", {26, 0, 0});
        v.turn();
        std::multiset<std::string> now;
        for (auto& b : v.realm.bodies()) if (const Beast* one = v.realm.beast(b.first)) now.insert(one->variant);
        std::string all;
        for (auto& x : now) all += x + " ";
        drawn.insert(all);
        v.realm.leave(me);
        v.wait(2);
        check(v.realm.bodies().empty(), "camp endormi");
    }
    check(drawn.size() == 1, "mêmes créatures à chaque réveil : " + std::to_string(drawn.size()) + " tirages");

    // Viser en l'air ne fait pas passer un sort par-dessus un mur de 2,4 m.
    Host h;
    h.clear = [](const Spot& a, const Spot& b) {
        if ((a.x < 3) == (b.x < 3)) return true;
        const double share = (3 - a.x) / (b.x - a.x);
        return a.z + 1.1 + share * (b.z - a.z) > 2.4;
    };
    h.floor = [](const Spot&) { return 0.; };
    Table w(lib, 3, h, nullptr);
    Id me = w.join("lune", "staff", "Yin", {}, false, 12);
    std::string pool = "ab_staff_6";
    raw(w, me).gauge = raw(w, me).stats.gauge_max;
    Spot high{5, 0, 3.5}, low{2, 0, 9};
    refused(w.realm.cast(me, pool, 0, &high), "cible masquée", "viser par-dessus le mur");
    w.turn();
    accepted(w.realm.cast(me, pool, 0, &low), "viser devant le mur");
    const Note* aim = &w.realm.notes.back();
    for (auto& n : w.realm.notes) if (n.kind == "aim") aim = &n;
    check(aim->kind == "aim" && aim->at.z == 0, "le point visé tombe au sol");

    // Un sol posé garde son étage, quoi qu'envoie ensuite son auteur au même endroit.
    Host open;
    open.floor = [](const Spot& s) { return s.z > 2 ? 4. : 0.; };
    Table g(lib, 3, open, nullptr);
    me = g.join("lune", "staff", "Yin", {}, true, 12);
    Unit& mage = raw(g, me);
    const Spot ground{6, 0, 0}, above{6, 0, 4};
    auto again = [&] { mage.gauge = mage.stats.gauge_max; mage.endurance = 100; mage.cooldowns.clear(); mage.busy_until = 0; };
    again();
    accepted(g.realm.cast(me, pool, 0, &ground), "poser en bas");
    for (int i = 0; i < 100 && g.realm.pools().empty(); ++i) g.turn();
    check(g.realm.pools().size() == 1 && g.realm.pools()[0].at.z == 0, "sol en bas");
    g.realm.steer(me, {0, 0, 4}, 1, 0, 0, 0);
    g.turn();
    g.realm.cast(me, pool, 0, &above);
    check(!g.realm.pools().empty() && g.realm.pools()[0].at.z == 0, "demande refusée : le sol ne bouge pas");
    again();
    accepted(g.realm.cast(me, pool, 0, &above), "poser en haut, au même endroit");
    g.turn();
    auto warned = g.realm.marks(me);
    check(warned.size() == 1 && warned[0].z == 4 && std::fabs(warned[0].x - 6) < 1e-3, "point annoncé pendant l'incantation");
    for (int i = 0; i < 60 && g.realm.pools().size() < 2; ++i) g.turn();
    auto both = g.realm.pools();
    check(both.size() == 2 && both[0].at.z == 0 && both[1].at.z == 4, "deux étages, deux sols");
    check(g.realm.marks(me).empty(), "plus rien à annoncer une fois le sort parti");

    // Un sol laissé derrière soi garde l'étage où il est né, même si l'élan emporte son auteur en bas.
    Table s(lib, 3, open, nullptr);
    me = s.join("lune", "staff", "Yin", {0, 0, 4}, true, 12);
    Unit& leaper = raw(s, me);
    leaper.gauge = leaper.stats.gauge_max;
    accepted(s.realm.cast(me, "ab_staff_4"), "sol au pied");
    s.realm.steer(me, {3, 0, 0}, 1, 0, 0, 0);
    s.wait(.2);
    auto left = s.realm.pools();
    check(left.size() == 1 && left[0].at.z == 4 && left[0].at.x == 0, "sol resté en haut");
    // Son auteur parti, il n'agit plus : aucun corps ne le montrerait.
    s.realm.leave(me);
    check(s.realm.pools().empty(), "sol parti avec son auteur");

    // Une créature qui ne peut atteindre son agresseur renonce : rien à gagner depuis un perchoir.
    Host drives;
    drives.drives = true;
    Table p(lib, 3, drives, nullptr);
    put(p, Camp{"crabe", "keel_crab", "orea_quay", 10, 0, 0, 0, 5, 1, 0});
    me = p.join("lune", "bow", "Voyageur", {0, 0, 3}, true);
    p.wait(1);
    Id crab = p.prey(me);
    raw(p, crab).hp = raw(p, crab).hp_max = 1e4;
    double took = 0;
    for (; took < 40 && !p.count("return"); took += .05) {
        raw(p, me).endurance = 100;
        for (auto& ab : p.realm.unit(me)->stats.abilities) if (p.realm.cast(me, ab.id, crab).ok) break;
        p.turn();
    }
    check(p.count("return") == 1 && took >= lib.rules.stuck, "elle rentre après " + std::to_string(took) + " s");
    p.wait(1);
    check(p.realm.unit(crab) && p.realm.unit(crab)->hp == p.realm.unit(crab)->hp_max && p.realm.unit(crab)->hp_max < 1e4, "et retrouve sa vie");
    // Celle qui court après sa proie, elle, ne renonce pas.
    Table k(lib, 3, {}, nullptr);
    put(k, Camp{"crabe", "keel_crab", "orea_quay", 10, 0, 0, 0, 5, 1, 0});
    me = k.join("lune", "bow", "Voyageur", {4, 0, 0});
    k.wait(1);
    crab = k.prey(me);
    raw(k, crab).hp = raw(k, crab).hp_max = 1e5;
    for (int i = 0; i < 20 * 25; ++i) {
        raw(k, me).endurance = 100;
        for (auto& ab : k.realm.unit(me)->stats.abilities) if (k.realm.cast(me, ab.id, crab).ok) break;
        const double turn = i * .012;
        k.realm.walk(me, 10 + 8 * std::cos(turn) - k.realm.body(me)->at.x, 8 * std::sin(turn) - k.realm.body(me)->at.y);
        k.turn();
    }
    check(k.realm.beast(crab)->life == Life::Up && !k.realm.unit(crab)->threat.empty(), "poursuite en cercle : toujours au combat");

    // Frapper puis changer de voie dans le même pas.
    Table c(lib, 3, {}, nullptr);
    put(c, Camp{"crabe", "keel_crab", "orea_quay", 1.5, 0, 0, 0, 5, 1, 0});
    me = c.join("lune");
    c.wait(1);
    accepted(c.realm.cast(me, "ab_voie_kwang_l", c.prey(me)), "Tonnerre");
    refused(c.realm.request(me, "voie", {"Yin"}), "Impossible en combat", "voie changée dans le même pas");

    // Changer d'arme ne garde rien de l'ancienne école.
    Table n(lib, 3, {}, nullptr);
    me = n.join("lune", "necromancer", "Yin", {}, false, 12);
    Unit& u = raw(n, me);
    for (int i = 0; i < 200 && n.realm.bodies().size() < 2; ++i) { u.gauge = u.stats.gauge_max; n.realm.cast(me, "ab_bell_3"); n.turn(); }
    check(n.realm.bodies().size() == 2, "une invocation");
    u.shield = 50;
    u.shield_until = n.realm.now() + 60;
    u.statuses.clear();
    u.statuses.push_back(StatusRow{St::Empower, .45, n.realm.now() + 60, u.uid, 0, 1e9});
    u.statuses.push_back(StatusRow{St::Slow, .3, n.realm.now() + 60, 9999, 0, 1e9});
    n.wait(8);
    check(n.realm.ledger.apply({{"", "c:lune", lib.starters.at("axe").at("weapon"), 1, "test"}}, error), error);
    accepted(n.realm.request(me, "equip", {lib.starters.at("axe").at("weapon")}), "prendre la hache");
    check(n.realm.bodies().size() == 1 && u.shield == 0 && !u.has(St::Empower) && u.has(St::Slow), "invocation, bouclier et bienfait perdus, entrave gardée");

    // Partir et revenir n'efface aucun délai.
    Table q(lib, 3);
    me = q.join("lune", "axe", "Kwang", {25, 0, 0});
    q.wait(1);
    Id prey = q.prey(me);
    for (int i = 0; i < 400 && !q.realm.fighting(me); ++i) { const Spot a = q.realm.body(me)->at, b = q.realm.body(prey)->at; q.realm.walk(me, b.x - a.x, b.y - a.y); for (auto& ab : q.realm.unit(me)->stats.abilities) if (q.realm.cast(me, ab.id, prey).ok) break; q.turn(); }
    check(q.realm.fighting(me), "au combat");
    while (q.realm.request(me, "close", {}).ok) {}
    q.realm.leave(me);
    me = q.join("lune", "axe", "Kwang", {0, 0, 0});
    check(q.realm.fighting(me), "toujours au combat après un aller-retour");
    refused(q.realm.request(me, "close", {}), "Trop de demandes", "débit gardé");
    q.realm.shrine = {-7, 0, 0};
    raw(q, me).alive = false;
    raw(q, me).hp = 0;
    refused(q.realm.cast(me, "ab_axe_1"), "Tu es à terre", "frapper à terre");
    refused(q.realm.dodge(me, 1, 0), "Tu es à terre", "esquiver à terre");
    refused(q.realm.potion(me), "Tu es à terre", "boire à terre");
    q.wait(1);
    refused(q.realm.request(me, "rise", {}), "Encore un instant", "tombé, mais pas encore constaté");
    q.realm.leave(me);
    me = q.join("lune", "axe", "Kwang", {25, 0, 0});
    check(q.realm.body(me)->at.x == -7 && q.realm.unit(me)->x == -7, "parti à terre : de retour au refuge");
    same(q.realm.unit(me)->hp / q.realm.unit(me)->hp_max, lib.rules.rise_ratio, 1e-9, "à moitié remis");
}

// ---------------------------------------------------------------- raisons montrées au joueur

static void words(const Library& lib) {
    chapter = "raisons";
    Table t(lib, 3, {}, nullptr);
    put(t, thing("tovan", "npc", "orea_refuge", {}, {}, "tovan"));
    put(t, thing("alva", "npc", "orea_refuge", {1, 0, 0}, {}, "alva"));
    Id me = t.join("lune");
    refused(t.realm.potion(me), "Tu n’as plus de potion", "aucune potion");
    refused(t.realm.request(me, "rank", {"ab_voie_kwang_x"}), "Les techniques de voie n’ont pas de rang", "rang de voie");
    refused(t.realm.request(me, "mutate", {"ab_voie_kwang_x", "x"}), "Les techniques de voie n’ont pas de mutation", "mutation de voie");
    std::string error;
    check(t.realm.ledger.apply({{"", "c:lune", "woven_boots", 1, "test"}}, error), error);
    refused(t.realm.request(me, "equip", {"woven_boots"}), "Cette pièce est déjà portée", "mêmes bottes");
    accepted(t.realm.request(me, "use", {"tovan"}), "Tovan");
    accepted(t.realm.request(me, "accept", {"q_first"}), "accepter");
    accepted(t.realm.request(me, "use", {"alva"}), "Alva");
    refused(t.realm.request(me, "answer", {"q_first", "chest"}), "Ce n’est pas la bonne personne", "mauvaise personne");
    // Personne n'agit au nom d'un inconnu, d'une créature ou d'un personnage déjà parti.
    put(t, Camp{"mites", "suture_mite", "seed_fold", 30, 0, 0, 0, 5, 1, 0});
    t.turn();
    const Id beast = t.prey(me);
    check(beast != 0 && t.realm.beast(beast), "une créature");
    const std::string first = raw(t, me).stats.abilities.front().id;
    t.realm.leave(me);
    for (const Id who : {Id(0), beast, me}) {
        const std::string name = who == beast ? "une créature" : who ? "un personnage parti" : "personne";
        refused(t.realm.cast(who, first, 0), "Personnage absent", name + " qui frappe");
        refused(t.realm.dodge(who, 1, 0), "Personnage absent", name + " qui esquive");
        refused(t.realm.potion(who), "Personnage absent", name + " qui boit");
        refused(t.realm.request(who, "rise", {}), "Personnage absent", name + " qui demande");
    }
}

// Une invocation se bat pour son maître : elle n'appartient à aucun camp, ne rentre nulle part et ne laisse aucun butin.
static void echoes(const Library& lib) {
    chapter = "invocation";
    Table t(lib, 1, {}, nullptr);
    const Id me = t.join("lune", "necromancer", "Yin", {}, false, 12);
    Id copy = 0;
    for (int i = 0; i < 200 && !copy; ++i) {
        fresh(t, me);
        t.realm.cast(me, "ab_bell_3");
        t.turn();
        for (auto& b : t.realm.bodies()) if (b.second.kin == Kin::Summon) copy = b.first;
    }
    check(copy != 0, "une invocation");
    if (!copy) return;
    check(raw(t, copy).owner == raw(t, me).uid && !t.realm.beast(copy), "une invocation n'est pas une créature de la zone");
    t.seen.clear();
    raw(t, copy).hp = 1e-6;
    raw(t, copy).alive = false;
    Event e;
    e.kind = "death";
    e.t = t.realm.now();
    e.uid = raw(t, copy).uid;
    RealmProbe::fight(t.realm).events.push_back(e);
    t.turn();
    check(t.count("home") == 0 && t.count("loot") == 0 && RealmProbe::claims(t.realm) == 0, "une invocation tombée ne laisse rien");
    t.wait(1);
    check(!t.realm.body(copy), "et s'efface");
}

// ---------------------------------------------------------------- mémoire et fins de combat

static void memory(const Library& lib) {
    chapter = "mémoire";
    // Un chef qui a vaincu tout le monde se remet, au lieu de s'enrager sans fin.
    Table b(lib, 5, {}, nullptr);
    put(b, Camp{"chef", "plate_breaker", "suture_border", 0, 0, 0, 0, 5, 1, 0});
    Id fool = b.join("temeraire", "axe", "Kwang", {3, 0, 0}), far = b.join("voisin", "axe", "Kwang", {60, 0, 0});
    b.wait(1);
    Id boss = b.prey(fool);
    for (int i = 0; i < 4000 && b.realm.unit(fool)->alive; ++i) { b.realm.cast(fool, "ab_axe_1", boss); b.turn(); }
    check(!b.realm.unit(fool)->alive, "vaincu par le chef");
    b.realm.leave(fool);
    b.wait(600);
    const Unit* rested = b.realm.unit(boss);
    check(rested && rested->rages == 0 && rested->hp == rested->hp_max && rested->engaged < 0 && b.realm.unit(far)->alive, "chef remis à neuf");

    // Créature qui rompt le combat et tombe dans le même pas : sa place ne se rend qu'une fois.
    Host drives;
    drives.drives = true;
    Table r(lib, 5, drives, nullptr);
    put(r, Camp{"crabe", "keel_crab", "orea_quay", 0, 0, 0, 0, 5, 1, 0});
    Id mage = r.join("mage", "staff", "Yin", {3, 0, 0}, true, 12);
    int burned = 0;
    for (int n = 0; n < 40; ++n) {
        r.wait(1);
        Id crab = r.prey(mage);
        if (!crab) { r.wait(5); continue; }
        Unit& m = raw(r, mage);
        m.gauge = m.stats.gauge_max;
        m.endurance = 100;
        m.hp = m.hp_max;
        m.cooldowns.clear();
        const Spot nest = r.realm.beast(crab)->home;
        r.realm.steer(crab, {29, 0, 0}, 1, 0, 0, 0);
        r.realm.cast(mage, "ab_staff_6", 0, &nest);
        for (int i = 0; i < 80 && r.realm.pools().empty(); ++i) r.turn();
        if (r.realm.pools().empty() || !r.realm.unit(crab)) continue;
        raw(r, crab).threat[m.uid] = 5;
        raw(r, crab).hp_max = 1e-3;
        r.realm.steer(crab, {40, 0, 0}, 1, 0, 0, 0);
        for (int i = 0; i < 30 && r.realm.beast(crab) && r.realm.beast(crab)->life == Life::Up; ++i) r.turn();
        burned += r.realm.beast(crab) && r.realm.beast(crab)->life == Life::Returning;
        // Un arrivant prend la place libre : il doit garder son identité.
        Id guest = r.join(("h" + std::to_string(n)).c_str(), "axe", "Kwang", {-20, 0, 0});
        r.wait(.5);
        check(r.realm.id_of(r.realm.body(guest)->uid) == guest, "l'arrivant garde son identité");
        if (r.realm.beast(crab)) r.realm.steer(crab, nest, 1, 0, 0, 0);
    }
    check(burned > 5, "ruptures observées : " + std::to_string(burned));

    // Relevé après son départ : aucun combattant sans corps. L'invariant du banc le vérifie à chaque pas.
    Table v(lib, 5, {}, nullptr);
    int raised = 0;
    for (int n = 0; n < 20; ++n) {
        Id healer = v.join("ami", "staff", "Yin", {}, false, 15), down = v.join("tombe", "axe", "Kwang", {2, 0, 0});
        Unit& f = raw(v, healer);
        std::string rite;
        for (auto& ab : f.stats.abilities) for (auto& e : ab.effects) if (e.type == Fx::Revive) rite = ab.id;
        check(!rite.empty(), "une technique qui relève");
        raw(v, down).alive = false;
        raw(v, down).hp = 0;
        f.gauge = f.stats.gauge_max;
        f.cooldowns.clear();
        accepted(v.realm.cast(healer, rite, down), "relever");
        const int uid = v.realm.body(down)->uid;
        for (int i = 0; i < n % 12; ++i) v.turn();
        v.realm.leave(down);
        v.wait(4);
        raised += RealmProbe::fight(v.realm).units[size_t(uid - 1)]->alive;
        v.realm.leave(healer);
        v.wait(1);
    }
    check(raised == 0, "relevés sans corps : " + std::to_string(raised));
    check(RealmProbe::fight(v.realm).units.size() <= 3, "places réutilisées : " + std::to_string(RealmProbe::fight(v.realm).units.size()));

    // Gagner un niveau remplace les techniques : ni le coup suivant, ni un sol encore posé ne relisent les anciennes.
    Table g(lib, 5, {}, nullptr);
    Id axe = g.join("hache", "axe", "Kwang", {-20, 0, 0});
    accepted(g.realm.cast(axe, "ab_axe_1"), "coup avant le niveau");
    g.wait(2);
    check(g.realm.raise("hache", 3, g.error), g.error);
    g.turn();
    accepted(g.realm.cast(axe, "ab_axe_3"), "coup instantané juste après le niveau");
    g.turn();
    check(g.last("ability") && g.last("ability")->what == "ab_axe_3", "le coup est annoncé");
    put(g, Camp{"crabe", "keel_crab", "orea_quay", 0, 0, 0, 0, 3, 5, 0});
    Id weaver = g.join("tisse", "staff", "Yin", {3, 0, 0}, false, 7);
    raw(g, weaver).gauge = raw(g, weaver).stats.gauge_max;
    const Spot nest{0, 0, 0};
    accepted(g.realm.cast(weaver, "ab_staff_6", 0, &nest), "sol posé");
    for (int i = 0; i < 80 && g.realm.pools().empty(); ++i) g.turn();
    check(!g.realm.pools().empty() && g.realm.raise("tisse", 8, g.error), "niveau gagné pendant que le sol agit");
    const int burns = g.count("damage");
    g.wait(3);
    check(raw(g, weaver).stats.level == 8 && g.count("damage") > burns, "le sol agit encore après le niveau");

    // L'hôte a perdu le corps d'une créature : la zone l'oublie, et le camp la remplace plus tard.
    Table l(lib, 5);
    Id me = l.join("lune", "axe", "Kwang", {22, 0, 0});
    l.wait(1);
    Id crab = l.prey(me);
    l.realm.leave(crab);
    l.turn();
    check(!l.realm.body(crab) && !l.realm.beast(crab) && l.realm.bodies().size() == 3, "créature oubliée");
    l.wait(lib.rules.respawn - 5);
    check(l.realm.bodies().size() == 3, "pas de remplaçante aussitôt");
    l.wait(8);
    check(l.realm.bodies().size() == 4, "remplaçante à l'heure");

    // Renfort tué dans le pas même où son chef l'appelle : personne ne l'a vu, sa place revient quand même.
    Table a(lib, 5, {}, nullptr);
    a.join("lune");
    Stats stats;
    std::string error;
    check(lib.reference.creature("ash_guard", "base", 0, 1, 1, stats, error), error);
    for (int n = 0; n < 60; ++n) {
        RealmProbe::fight(a.realm).add_creature(stats, 50, 0).alive = false;
        a.wait(1);
    }
    check(a.realm.bodies().size() == 1, "aucun corps pour un renfort jamais vu");
    check(RealmProbe::fight(a.realm).units.size() <= 4, "places après soixante renforts : " + std::to_string(RealmProbe::fight(a.realm).units.size()));
}

// ---------------------------------------------------------------- données abîmées

static void broken(const std::map<std::string, std::string>& tables) {
    chapter = "données abîmées";
    struct Case { const char *table, *from, *to, *says; };
    const Case cases[] = {
        {"realm", "\"hp_ratio_per_s\": 0.04", "\"hp_ratio_per_s\": -0.04", "hp_ratio_per_s"},
        {"realm", "\"args_max\": 4", "\"args_max\": 0", "incohérent"},
        {"realm", "\"scan_s\": 1,", "\"scan_s\": 0,", "incohérent"},
        {"realm", "{\"per_s\": 10,", "{\"per_s\": 0,", "incohérent"},
        {"realm", "\"burst\": 20", "\"burst\": 0.5", "incohérent"},
        {"realm", "\"axe\": 1.62", "\"axe\": \"vite\"", "axe"},
        {"realm", "\"default\": 1.55, ", "", "default"},
        {"realm", "\"stuck_s\": 10", "\"stuck_s\": 0", "incohérent"},
        {"realm", "\"angle_deg\": -176", "\"angle_deg\": 1e300", "angle_deg"},
        {"places", "\"spawn\": {\"x\": 0", "\"spawn\": {\"x\": 1e300", "arrivée"},
        {"places", "\"spawn\": {\"x\": 0", "\"spawn\": {\"x\": \"0\"", "arrivée"},
        {"places", "\"steps\": [\"q_first.chest\"]", "\"steps\": \"q_first.chest\"", "mal écrit"},
        {"places", "\"x\": 6.5, ", "", "mal écrit"},
        {"places", "\"door_refuge\"", "\"Door_Refuge\"", "minuscules"},
        {"economy", "\"purse_base_gold\": 8", "\"purse_base_gold\": null", "purse_base_gold"},
        {"quest_scripts/orea", "\"npc_id\": \"tovan\"", "\"npc_id\": \"tovann\"", "tovann"},
        {"realm", "\"hp_ratio\": 0.5", "\"hp_ratio\": 0", "incohérent"},
        {"realm", "\"hp_ratio\": 0.5", "\"hp_ratio\": 1.5", "incohérent"},
        {"realm", "\"sleep_m\": 80", "\"sleep_m\": 60", "incohérent"},
        {"combat", "      45,\n      80\n", "      45\n", "prix des rangs"},
        {"quests", "\"molt_canteen\"", "\"molt_canteenn\"", "récompense inconnue"},
        {"places", "\"door_refuge\"", "\"chest_refuge\"", "clé en double"},
        {"quest_scripts/orea", "\"id\": \"guard\"", "\"id\": \"Guard\"", "minuscules"},
        {"quest_scripts/orea", "\"foe_id\": \"ash_guard\"", "\"foe_id\": \"ash_gard\"", "ash_gard"},
        {"items", "\"stack_limit\": 1,", "\"stack_limit\": 0,", "pile invalide"},
        {"loot_tables", "\"gold_min\": 1", "\"gold_min\": 1000", "or invalide"},
        {"quests", "\"npc_id\": \"tovan\"", "\"npc_id\": \"tovann\"", "q_first : référence inconnue, tovann"},
        {"quests", "\"zone_id\": \"orea_refuge\"", "\"zone_id\": \"orea_refugee\"", "q_first : référence inconnue, orea_refugee"},
        {"quests", "        \"q_first\"\n", "        \"q_firste\"\n", "référence inconnue, q_firste"},
    };
    for (auto& c : cases) {
        auto copy = tables;
        std::string target = c.table;
        if (target.compare(0, 14, "quest_scripts/") == 0) for (auto& t : copy) if (t.first.compare(0, 14, "quest_scripts/") == 0 && t.second.find(c.from) != std::string::npos) { target = t.first; break; }
        const size_t at = copy[target].find(c.from);
        check(at != std::string::npos, std::string("texte à abîmer absent : ") + c.from);
        if (at == std::string::npos) continue;
        copy[target].replace(at, std::string(c.from).size(), c.to);
        Library lib;
        std::string error;
        check(!lib.load(copy, error) && error.find(c.says) != std::string::npos, std::string(c.to) + " : « " + error + " »");
    }
    // Une technique ou une durée abîmée : refuser de démarrer plutôt que d'accueillir personne.
    for (auto& c : std::vector<Case>{{"combat", "\"duration_s\"", "\"duree\"", "combat"}, {"combat", "\"hp\"", "\"pv\"", ""}}) {
        auto copy = tables;
        const size_t zone = std::string(c.from) == "\"duration_s\"" ? copy["combat"].find("\"dodge\"") : copy["combat"].find("\"base\"");
        const size_t at = copy["combat"].find(c.from, zone);
        copy["combat"].replace(at, std::string(c.from).size(), c.to);
        Library lib;
        std::string error;
        check(!lib.load(copy, error) && !error.empty(), std::string("combat.json sans ") + c.from + " : « " + error + " »");
    }
}

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    const auto tables = read_tables(argv[1]);
    Library lib;
    std::string error;
    if (!lib.load(tables, error)) { std::printf("ECHEC lecture : %s\n", error.c_str()); return 1; }
    quests(lib);
    purse(lib);
    merit(lib);
    breath(lib);
    aims(lib);
    fair(lib);
    cheats(lib);
    words(lib);
    echoes(lib);
    memory(lib);
    broken(tables);
    if (failures) { std::printf("%d echec(s)\n", failures); return 1; }
    std::printf("OK relecture : quetes, bourse, part de butin, vitesse, hasard, renforts, triche, raisons, invocations, memoire, donnees abimees\n");
    return 0;
}
