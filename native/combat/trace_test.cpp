// Vérifie que le portage C++ rejoue les traces de la référence Python.
//   trace_test <design/data> <tests/combat/traces.json>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <iterator>

#include "talents.h"

using namespace aelyra;

static std::string slurp(const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    return std::string(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
}

static int failures = 0;
static void expect(bool ok, const std::string& what) {
    if (!ok && ++failures <= 20) std::printf("ECHEC %s\n", what.c_str());
}

static Build read_build(const Json& j) {
    Build b;
    b.class_id = j["class_id"].str();
    b.voie = j["voie"].str();
    b.level = int(j["level"].num());
    for (auto& g : j["gear"].fields) b.gear[g.first] = g.second.str();
    for (auto& r : j["ranks"].fields) b.ranks[r.first] = int(r.second.num());
    for (auto& m : j["mutations"].fields) b.mutations[m.first] = m.second.str();
    b.talents = j["talents"].str();
    return b;
}

// Un seul nombre pour toute une technique, comme weigh() dans tools/combat/traces.py.
static double weigh(const Ability& a) {
    double out = 0;
    auto add = [&](std::initializer_list<double> row) { int i = 0; for (double v : row) out += ++i * v; };
    add({a.range, a.cast, a.cooldown, a.cost, a.power, a.recover, a.poise});
    add({a.width, a.radius});
    for (auto& e : a.effects) {
        const bool echo = e.type == Fx::Summon, rises = e.type == Fx::Revive;
        add({echo ? 0 : e.value, e.duration, e.pct, echo || rises ? 0 : e.ratio, echo || rises ? e.ratio : 0, echo ? e.value : 0,
             e.radius, e.distance, e.tick, e.damage_pct, e.heal_pct, double(e.max)});
    }
    return out;
}

// Patrons tirés au hasard, la moitié trafiqués : même fiche ou même refus que la référence Python.
static void patterns(const Reference& ref, const Json& rows) {
    const int before = failures;
    int accepted = 0;
    expect(rows.items.size() >= 100, "patrons absents");
    for (auto& row : rows.items) {
        const std::string id = "patron " + row["class_id"].str() + " " + std::to_string(int(row["level"].num())) + " « " + row["talents"].str() + " »";
        Stats s;
        std::string error;
        const bool ok = ref.character(read_build(row), s, error);
        if (row["sheet"].kind != Json::Array) {
            expect(!ok && error == row["why"].str(), id + " : « " + (ok ? "accepté" : error) + " » au lieu de « " + row["why"].str() + " »");
            continue;
        }
        expect(ok, id + " : " + error);
        if (!ok) continue;
        ++accepted;
        std::vector<double> got = {s.hp, s.power, s.armor, s.speed, s.endurance_max};
        for (auto& a : s.abilities) got.push_back(weigh(a));
        for (auto& a : s.abilities) if (a.combo) got.push_back(weigh(*a.combo));
        const auto& want = row["sheet"].items;
        bool same = got.size() == want.size();
        for (size_t i = 0; same && i < got.size(); ++i) same = std::fabs(got[i] - want[i].num()) <= 1e-9 * std::max(1.0, std::fabs(got[i])) + 1e-8;
        expect(same, id + " : fiche différente");
    }
    if (failures == before) std::printf("OK %zu patrons, %d permis\n", rows.items.size(), accepted);
}

static void replay(const Reference& ref, const Json& trace, double tolerance) {
    const std::string id = trace["id"].str();
    std::string error;
    Combat fight(ref, uint32_t(trace["seed"].num()), trace["arena"].num());
    if (trace["versus"].str() == "all") fight.versus = [](int, int) { return true; };
    int i = 0;
    for (auto& b : trace["builds"].items) {
        Stats s;
        if (!ref.character(read_build(b), s, error)) return expect(false, id + " " + error);
        const Json& mine = trace["belts"].items.empty() ? trace["belts"] : trace["belts"].items[size_t(i)];
        fight.add_player(s, -6, 2 * i++, 1, mine["flask"].str(), mine["remedy"].str());
    }
    i = 0;
    for (auto& row : trace["spawn"].items) {
        for (int k = 0; k < int(row.items[1].num()); ++k) {
            Stats s;
            const std::string& who = row.items[0].str();       // « keel_crab/doyen » : un âge précis
            const size_t cut = who.find('/');
            if (!ref.creature(who.substr(0, cut), "base", 0, 1, 1, s, error, cut == std::string::npos ? "adult" : who.substr(cut + 1))) return expect(false, id + " " + error);
            fight.add_creature(s, 3, 2 * i++);
        }
    }
    const auto& log = trace["intents"].items;
    const auto& states = trace["states"].items;
    size_t at = 0;
    double worst = 0;
    int before = failures;
    for (int n = 0; n < int(trace["seconds"].num()) * ref.rules.tick_hz && failures == before; ++n) {
        for (; at < log.size() && int(log[at].items[0].num()) == fight.tick; ++at) {
            const std::string& op = log[at].items[1].str();
            const auto& a = log[at].items[2].items;
            int uid = int(a[0].num());
            if (op == "move") fight.move(uid, a[1].num(), a[2].num());
            else if (op == "dodge") fight.dodge(uid, a[1].num(), a[2].num());
            else if (op == "potion") fight.potion(uid, a.size() > 1 ? a[1].str() : std::string(), a.size() > 2 ? int(a[2].num()) : 0);
            else {
                std::pair<double, double> p;
                bool has = a.size() > 3 && a[3].kind == Json::Array;
                if (has) p = {a[3].items[0].num(), a[3].items[1].num()};
                fight.cast(uid, a[1].str(), a.size() > 2 ? int(a[2].num()) : 0, has ? &p : nullptr);
            }
        }
        fight.step();
        fight.events.clear();
        if (fight.tick % 20) continue;
        const auto& want = states[size_t(fight.tick / 20 - 1)].items;
        std::string when = id + " à " + std::to_string(fight.tick / 20) + " s";
        expect(want.size() == fight.units.size() + 1, when + " : nombre d'unités");
        if (want.size() != fight.units.size() + 1) break;
        for (size_t k = 0; k < fight.units.size(); ++k) {
            const Unit& u = *fight.units[k];
            const auto& w = want[k].items;
            double gap = std::max(std::max(std::fabs(u.x - w[2].num()), std::fabs(u.y - w[3].num())), std::fabs(u.hp - w[4].num()));
            worst = std::max(worst, gap);
            expect(u.alive == w[1].truthy() && gap <= tolerance && u.gauge == int(w[5].num()), when + " : unité " + std::to_string(u.uid));
        }
        expect(fight.rng.state == uint32_t(want.back().num()), when + " : suite aléatoire");
    }
    if (failures == before) std::printf("OK %s, %zu intentions, écart maximal %.5f\n", id.c_str(), log.size(), worst);
}

static void refusals(const Reference& ref) {
    Stats s;
    std::string error;
    auto refuse = [&](const char* what, Build b) { expect(!ref.character(b, s, error), std::string("construction acceptée : ") + what); };
    refuse("classe", {"paladin", "", 1, {}, {}, {}});
    refuse("voie", {"blade", "Administrateur", 1, {}, {}, {}});
    refuse("niveau", {"blade", "", 61, {}, {}, {}});
    refuse("arme d'une autre classe", {"blade", "", 9, {{"weapon", "strata_axe"}}, {}, {}});
    refuse("arme trop haute", {"blade", "", 5, {{"weapon", "thirteenth_stitch"}}, {}, {}});
    for (const char* id : {"iron_suture_t3", "thirteenth_stitch_t6", "iron_suture_t0", "iron_suture_t", "_t1", "iron_suture_t1_t1", "keel_plate_t1"}) refuse(id, {"blade", "", 14, {{"weapon", id}}, {}, {}});
    Stats fresh, full;
    expect(ref.character({"blade", "", 14, {{"weapon", "thirteenth_stitch"}}, {}, {}}, fresh, error) && ref.character({"blade", "", 14, {{"weapon", "thirteenth_stitch_t5"}}, {}, {}}, full, error), error);
    expect(full.power > fresh.power && full.power < fresh.power * 1.1 && full.armor == fresh.armor, "la trempe change autre chose que la puissance de l'arme");
    refuse("points", {"blade", "", 2, {}, {}, {{"ab_sword_1", 5}}});
    refuse("mutation", {"blade", "", 9, {}, {{"ab_sword_1", "ab_sword_2_a"}}, {{"ab_sword_1", 3}}});
    refuse("technique future", {"blade", "", 5, {}, {}, {{"ab_sword_8", 2}}});

    expect(ref.character({"blade", "kwang", 5, {}, {}, {}}, s, error), error);
    Combat f(ref, 1);
    int p = f.add_player(s, 0, 0).uid;
    Stats m;
    expect(ref.creature("keel_crab", "pearl", 0, 1, 1, m, error), error);
    int c = f.add_creature(m, 2, 0).uid;
    double nan = std::nan(""), inf = HUGE_VAL;
    expect(!f.move(p, nan, 0).ok && !f.move(p, 0, inf).ok && !f.dodge(p, 1e300, 0).ok, "nombre invalide accepté");
    f.step();
    std::pair<double, double> bad(nan, 0);
    expect(!f.cast(p, "ab_sword_1", 0, &bad).ok, "visée invalide acceptée");
    expect(!f.cast(c, "ca_crab_pinch", p).ok && !f.move(99, 1, 0).ok && !f.move(-1, 1, 0).ok, "unité étrangère pilotée");
    expect(!f.cast(p, "ab_axe_1", c).ok && !f.cast(p, "ab_sword_5", 99).ok, "technique ou cible invalide acceptée");
    f.step();
    int accepted = 0;
    for (int i = 0; i < 50; ++i) accepted += f.move(p, 1, 0).ok;
    expect(accepted == 8, "avalanche d'intentions");

    Json j;
    for (const char* text : {"{", "[1,", "{\"a\":}", "\"abc", "[1]x", "{\"a\" 1}", "nul", ""}) expect(!JsonReader::parse(text, j = Json()), std::string("JSON accepté : ") + text);
    expect(!JsonReader::parse(std::string(5000, '['), j = Json()), "profondeur JSON");
    if (!failures) std::printf("OK refus\n");
}

// Places rendues et murs : sans effet sur les traces, qui n'utilisent ni l'un ni l'autre.
static void hooks(const Reference& ref) {
    int before = failures;
    Stats hero, crab;
    std::string error;
    expect(ref.character({"axe", "", 10, {}, {}, {}}, hero, error), error);
    expect(ref.creature("keel_crab", "base", 0, 1, 1, crab, error), error);
    Combat f(ref, 5);
    int p = f.add_player(hero, 0, 0).uid;
    expect(!f.release(p) && !f.release(0) && !f.release(9), "place vivante ou inconnue rendue");
    size_t most = 0;
    std::set<int> seen;
    for (int n = 0; n < 40; ++n) {
        int c = f.add_creature(crab, 1.5, 0).uid;
        seen.insert(c);
        for (int i = 0; i < 4000 && f.find(c)->alive; ++i) {
            f.find(p)->hp = f.find(p)->hp_max;
            f.cast(p, "ab_axe_1", c);
            f.step();
            f.events.clear();
        }
        expect(!f.find(c)->alive, "crabe toujours debout");
        for (int i = 0; i < 600 && !f.release(c); ++i) f.step();
        expect(!f.release(c), "place rendue deux fois");
        expect(f.find(p)->threat.empty() && f.find(c)->uid == c, "trace d'une unité rendue");
        most = std::max(most, f.units.size());
    }
    expect(most == 2 && seen.size() == 1, "les places ne sont pas réutilisées");
    Unit& fresh = f.add_creature(crab, 1.5, 0);
    expect(fresh.alive && fresh.hp == fresh.hp_max && fresh.threat.empty() && fresh.statuses.empty(), "unité recyclée pas neuve");

    // Le même coup en cône, avec puis sans mur.
    for (bool wall : {true, false}) {
        Combat g(ref, 6);
        int a = g.add_player(hero, 0, 0).uid, c = g.add_creature(crab, 1.5, 0).uid, asked = 0;
        g.reaches = [&](double x, double y, const Unit& s, const Unit& t) { asked += s.uid == a && t.uid == c && x == s.x && y == s.y; return !wall || s.uid != a; };
        for (int i = 0; i < 40; ++i) { g.cast(a, "ab_axe_1", c); g.step(); }
        expect(asked > 0 && (g.find(c)->hp == g.find(c)->hp_max) == wall, wall ? "un cône traverse le mur" : "un cône s'arrête sans mur");
    }
    // Position tenue par l'hôte : reculer en gardant ne retourne pas, l'élan finit à l'heure, personne ne pousse.
    {
        Combat g(ref, 7);
        Unit& a = g.add_player(hero, 0, 0);
        Unit& near = g.add_creature(crab, 5, 5);
        Unit& twin = g.add_creature(crab, 5, 5);
        a.driven = near.driven = twin.driven = true;
        g.step();
        expect(g.move(a.uid, -1, 0).ok, "marche refusée");
        for (int i = 0; i < 5; ++i) g.step();
        expect(a.x == 0 && a.y == 0 && a.fx == 1 && a.fy == 0, "une unité tenue par l'hôte bouge ou tourne");
        expect(near.x == 5 && twin.x == 5 && near.y == 5 && twin.y == 5, "une unité tenue par l'hôte est poussée");
        expect(g.dodge(a.uid, 0, 1).ok && a.dashing && a.dash_y > 0, "esquive refusée");
        double end = a.dash_until;
        while (a.dashing && g.now() < end + 1) g.step();
        expect(!a.dashing && std::fabs(g.now() - end) <= .051 && a.y == 0, "l'élan ne finit pas à l'heure");
    }
    // Sortir sans mourir : aucun événement de mort, aucune menace laissée, invocations parties, place réutilisable.
    {
        Stats bell;
        expect(ref.character({"necromancer", "", 10, {}, {}, {}}, bell, error), error);
        Combat g(ref, 8);
        int a = g.add_player(bell, 0, 0).uid, c = g.add_creature(crab, 6, 0).uid;
        size_t deaths = 0;
        for (int i = 0; i < 200; ++i) {
            g.find(a)->hp = g.find(a)->hp_max;
            g.find(c)->hp = g.find(c)->hp_max;
            g.cast(a, i % 2 ? "ab_bell_3" : "ab_bell_1", c);
            g.step();
        }
        int echoes = 0;
        for (auto& u : g.units) echoes += u->alive && u->owner == a;
        expect(echoes > 0 && !g.find(c)->threat.empty(), "aucun écho invoqué");
        int seen_by = g.find(c)->focus;
        expect(seen_by && g.find(seen_by) && g.find(seen_by)->team != g.find(c)->team, "le monstre ne dit pas qui il vise");
        for (auto& u : g.units) if (u->alive && u->owner == a) expect(u->focus == c || u->focus == a, "l'écho ne dit pas qui il vise");
        g.events.clear();
        g.withdraw(a);
        g.withdraw(a);
        for (auto& e : g.events) deaths += e.kind != "leave";
        bool left = false;
        for (auto& u : g.units) left |= u->alive && u->uid != c;
        expect(g.find(c)->focus == 0, "le monstre vise encore une unité sortie");
        expect(!left && !deaths && g.find(c)->threat.empty() && g.find(c)->alive, "une sortie laisse des traces");
        bool back = false;
        for (int i = 0; i < 1200 && !(back = g.release(a)); ++i) g.step();
        expect(back && g.add_player(bell, 0, 0).uid == a, "la place d'une unité sortie ne revient pas");
    }
    if (failures == before) std::printf("OK places rendues, murs, positions de l'hôte et sorties\n");
}

// Des règles qu'aucune trace ne distingue : où part une ligne, ce que touche un éclat d'écho, et un élan qui n'a pas où aller.
static void aims(const Reference& ref) {
    int before = failures;
    std::string error;
    Stats hero, bell, crab;
    expect(ref.character({"blade", "", 20, {}, {}, {}}, hero, error) && ref.character({"necromancer", "", 20, {}, {}, {}}, bell, error) &&
           ref.creature("keel_crab", "base", 0, 1, 1, crab, error), error);
    crab.speed = 0;
    crab.abilities.clear();
    Ability line;
    for (auto& ab : hero.abilities) if (ab.shape == Shape::Line && !ab.needs_guard && !ab.needs_echo && line.id.empty()) line = ab;
    expect(!line.id.empty(), "aucune ligne");
    auto hurt = [](Combat& f, int uid) { return f.find(uid)->hp < f.find(uid)->hp_max; };
    auto wait = [](Combat& f, double seconds) { for (double end = f.now() + seconds; f.now() < end;) f.step(); };

    // Une ligne vise la cible choisie, même quand un lieu est donné en plus.
    {
        Combat f(ref, 1);
        const int p = f.add_player(hero, 0, 0).uid, chosen = f.add_creature(crab, 0, 4).uid, other = f.add_creature(crab, 4, 0).uid;
        const std::pair<double, double> there(4, 0);
        expect(f.cast(p, line.id, chosen, &there).ok, line.id + " refusée");
        wait(f, line.cast + .5);
        expect(hurt(f, chosen) && !hurt(f, other), "la ligne part vers le lieu, pas vers la cible");
    }
    // Poussé pendant qu'il prépare, un joueur ramène sa ligne sur le lieu visé. Une créature garde celle qu'elle a annoncée, et un joueur son cône.
    for (int who = 0; who < 3; ++who) {
        Ability ab = line;
        ab.cast = .5;
        ab.range = 9;
        if (who == 2) { ab.shape = Shape::Cone; ab.cos_half = std::cos(.3); }
        Combat f(ref, 1);
        Stats one = who == 1 ? crab : hero, still = who == 1 ? hero : crab;
        one.abilities = {ab};
        still.abilities.clear();
        if (who == 1) { one.aggro = 30; one.leash = 90; }
        const auto add = [&](const Stats& stats, bool player, double x, double y) { return player ? f.add_player(stats, x, y).uid : f.add_creature(stats, x, y).uid; };
        const int u = add(one, who != 1, 0, 0), aimed = add(still, who == 1, 5, 0), beside = add(still, who == 1, 5, 4);
        if (who == 1) { f.find(u)->threat[aimed] = 99; for (int i = 0; i < 100 && !f.find(u)->acting; ++i) f.step(); }
        else expect(f.cast(u, ab.id, aimed).ok, "visée refusée");
        expect(f.find(u)->acting, "rien ne se prépare");
        f.find(u)->y = 4;
        f.find(u)->driven = true;
        wait(f, .7);
        expect(hurt(f, aimed) == (who == 0) && hurt(f, beside) == (who != 0), who == 0 ? "la ligne du joueur ne revient pas sur le lieu visé" : who == 1 ? "la ligne annoncée par une créature tourne" : "un cône tourne après l'annonce");
    }
    // Un écho qui éclate touche dès le bord du corps de l'ennemi.
    {
        const Ability* burst = nullptr;
        double radius = 0;
        for (auto& ab : bell.abilities) for (auto& e : ab.effects) if (ab.needs_echo && e.radius > 0 && !burst) { burst = &ab; radius = e.radius; }
        expect(burst, "aucun éclat d'écho");
        for (double off : {-.05, .05}) {
            Combat f(ref, 1);
            const int p = f.add_player(bell, 0, 0).uid, c = f.add_creature(crab, 4, 0).uid;
            for (int i = 0; i < 400 && f.units.size() < 3; ++i) { for (const char* id : {"ab_bell_1", "ab_bell_3"}) f.cast(p, id, c); f.step(); }
            expect(f.units.size() > 2, "aucun écho");
            wait(f, 2);
            Unit &echo = *f.units[2], &foe = *f.find(c), &me = *f.find(p);
            echo.stats.abilities.clear();
            echo.driven = foe.driven = true;
            me.cooldowns.clear();
            me.endurance = ref.rules.endurance_max;
            me.gauge = me.stats.gauge_max;
            foe.hp = foe.hp_max;
            foe.statuses.clear();
            echo.x = 6; echo.y = 0;
            foe.x = 6; foe.y = radius + crab.radius + off;
            f.zones.clear();
            expect(echo.alive && f.cast(p, burst->id, c).ok, "éclat refusé");
            size_t hits = 0;
            for (double end = f.now() + burst->cast + .3; f.now() < end;) { f.events.clear(); f.step(); for (auto& e : f.events) hits += e.kind == "damage" && e.uid == c && e.id == burst->id; }
            expect((hits > 0) == (off < 0), off < 0 ? "l'éclat ignore le bord de l'ennemi" : "l'éclat va trop loin");
        }
    }
    // Une créature déjà au contact ne s'élance pas.
    {
        Stats one = crab;
        Ability ab = line;
        Effect rush;
        rush.type = Fx::Dash;
        rush.on = On::Self;
        rush.distance = 5;
        ab.cast = .2;
        ab.effects = {rush};
        one.abilities = {ab};
        one.aggro = 30;
        Combat f(ref, 1);
        const int u = f.add_creature(one, 0, 0).uid, p = f.add_player(hero, one.radius + hero.radius + .2, 0).uid;
        f.find(u)->threat[p] = 9;
        bool prepared = false, dashed = false;
        for (int i = 0; i < 60; ++i) { f.step(); prepared |= f.find(u)->acting; dashed |= f.find(u)->dashing; }
        expect(prepared && !dashed, "un élan de longueur nulle la fige");
    }
    if (failures == before) std::printf("OK visées, éclat d'écho et élan nul\n");
}

// Ce que le moteur doit refuser, quoi que demande un client.
static void limits(const Reference& ref) {
    int before = failures;
    std::string error;
    Stats hero, staff, crab, boss, s;
    expect(ref.character({"blade", "", 20, {}, {}, {}}, hero, error) && ref.character({"staff", "", 20, {}, {}, {}}, staff, error) &&
           ref.creature("keel_crab", "base", 0, 1, 1, crab, error) && ref.creature("plate_breaker", "base", 0, 1, 1, boss, error), error);
    crab.speed = 0;
    crab.abilities.clear();

    // Constructions : rangs hors limites, mutation sans son rang, trop de points, niveau impossible.
    using Ranks = std::map<std::string, int>;
    auto takes = [&](int level, Ranks ranks, std::map<std::string, std::string> mutations) { return ref.character({"blade", "", level, {}, mutations, ranks}, s, error); };
    expect(takes(20, {{"ab_sword_1", 3}}, {{"ab_sword_1", "ab_sword_1_a"}}), "construction permise refusée : " + error);
    expect(!takes(20, {{"ab_sword_1", 2}}, {{"ab_sword_1", "ab_sword_1_a"}}), "mutation sans le rang");
    for (int rank : {-3, 0, 6, 99}) expect(!takes(20, {{"ab_sword_1", rank}}, {}), "rang accepté : " + std::to_string(rank));
    expect(!takes(2, {{"ab_sword_1", 5}}, {}), "plus de points que le niveau n'en donne");
    expect(!takes(0, {}, {}) && !takes(9999, {}, {}), "niveau impossible");

    Combat f(ref, 1);
    int p = f.add_player(hero, 0, 0, 2).uid, c = f.add_creature(crab, 2, 0).uid;
    auto wait = [&](double seconds) { for (double end = f.now() + seconds; f.now() < end;) f.step(); };

    // Fiole : consommée, et jamais deux de suite.
    f.find(p)->hp = 1;
    expect(f.potion(p).ok && f.find(p)->potions == 1 && f.find(p)->hp > 1, "fiole sans effet ou gratuite");
    f.find(p)->hp = 1;
    expect(!f.potion(p).ok && f.find(p)->potions == 1, "seconde fiole sans attendre");
    wait(ref.rules.potion_cooldown + .1);
    f.find(p)->hp = 1;
    expect(f.potion(p).ok && f.find(p)->potions == 0, "seconde fiole refusée après l'attente");
    wait(ref.rules.potion_cooldown + .1);
    f.find(p)->hp = 1;
    expect(!f.potion(p).ok, "fiole tirée d'un sac vide");
    f.find(p)->hp = f.find(p)->hp_max;

    // Ceinture : un objet qui n'y est pas ne sert à rien, la dose relève à trois mètres, un remède ne soigne que son mal.
    {
        Combat b(ref, 1);
        int one = b.add_player(hero, 0, 0, 1, "sela_dose", "thaw_drops").uid, two = b.add_player(hero, 0, 3.5, 1, "titan_tear").uid;
        auto why = [&](int uid, const char* item, int target) { return std::string(b.potion(uid, item, target).why); };
        expect(why(one, "titan_tear", 0) == "pas à la ceinture" && why(one, "rien", 0) == "pas à la ceinture", "fiole d'un autre");
        expect(why(one, "", two) == "cible invalide" && why(one, "", 0) == "cible invalide" && why(one, "", 99) == "cible invalide", "dose pour une personne debout");
        expect(why(one, "thaw_drops", 0) == "rien à soigner" && b.find(one)->remedies == 1, "remède gâché");
        expect(why(two, "", 0) == "vitalité au maximum" && b.find(two)->potions == 1, "larme gâchée");
        b.find(two)->alive = false;
        expect(why(one, "", two) == "hors de portée" && b.find(one)->potions == 1, "dose de trop loin");
        b.find(two)->y = 2.9;
        expect(b.potion(one, "", two).ok && b.find(two)->alive && std::fabs(b.find(two)->hp - .4 * hero.hp) < 1e-6 && b.find(one)->potions == 0, "dose sans effet");
        b.find(two)->statuses.push_back({St::Rot, 5, 60, one, 0, 1});
        expect(b.potion(two).ok && !b.find(two)->has(St::Rot) && std::fabs(b.find(two)->hp - hero.hp) < 1e-6, "larme sans effet");
        expect(b.find(two)->remedies == 0 && ref.rules.belt.size() == 12, "ceinture incomplète");
    }

    // Jauge, étourdissement, enracinement, mur, mort.
    f.find(p)->gauge = 0;
    expect(std::string(f.cast(p, "ab_sword_8", c).why) == "jauge", "technique lancée sans la jauge");
    for (St held : {St::Stun, St::Root}) {
        f.find(p)->statuses.push_back({held, 1, f.now() + 1, c, f.now(), 0});
        expect(!f.dodge(p, 0, 1).ok, "esquive permise à une unité entravée");
        f.find(p)->clear(held);
    }
    f.step();
    for (bool wall : {true, false}) {
        Combat g(ref, 4);
        int a = g.add_player(staff, 0, 0).uid, t = g.add_creature(crab, 5, 0).uid;
        g.line_of_sight = [&](const Unit&, const Unit&) { return !wall; };
        const Result r = g.cast(a, "ab_staff_1", t);
        expect(r.ok != wall && (r.ok || std::string(r.why) == "cible masquée"), wall ? "un trait part à travers un mur" : "trait permis refusé");
    }
    f.find(p)->alive = false;
    f.find(p)->hp = 0;
    expect(!f.move(p, 1, 0).ok && !f.dodge(p, 1, 0).ok && !f.potion(p).ok && !f.cast(p, "ab_sword_1", c).ok, "une unité tombée agit");
    f.find(p)->alive = true;
    f.find(p)->hp = 10;
    f.step();
    int taken = 0;
    for (int i = 0; i < 50; ++i) taken += f.move(p, 1, 0).ok;
    expect(taken > 0 && taken <= 10, "trop de demandes acceptées dans un même pas : " + std::to_string(taken));

    // Sol : portée limitée, et la place de qui l'a posé ne se rend pas tant qu'il brûle.
    {
        Combat g(ref, 2);
        int a = g.add_player(staff, 0, 0).uid;
        g.add_creature(crab, 30, 0);
        std::pair<double, double> far{14, 0}, near{5, 0};
        g.find(a)->gauge = 5;
        expect(std::string(g.cast(a, "ab_staff_6", 0, &far).why) == "hors de portée", "sol posé trop loin");
        g.step();
        expect(g.cast(a, "ab_staff_6", 0, &near).ok, "sol permis refusé");
        for (int i = 0; i < 80 && g.zones.empty(); ++i) g.step();
        expect(!g.zones.empty(), "aucun sol posé");
        g.withdraw(a);
        expect(g.zones.empty() || !g.release(a), "place rendue pendant que son sol agit");
    }
    // Un boss qui renonce repart de zéro, colère comprise.
    {
        Combat g(ref, 3);
        int a = g.add_player(hero, 0, 0).uid, b = g.add_creature(boss, 8, 0).uid;
        g.find(b)->power = g.find(b)->stats.power * 3;
        g.find(b)->haste = .3;
        g.find(b)->threat[a] = 1;
        bool back = false;
        for (int i = 0; i < 200 && !back; ++i) {
            g.find(a)->hp = g.find(a)->hp_max;
            g.find(b)->x = 200;
            g.events.clear();
            g.step();
            for (auto& e : g.events) back |= e.kind == "reset" && e.uid == b;
        }
        expect(back && g.find(b)->power == g.find(b)->stats.power && g.find(b)->haste == 0, "colère gardée après un retour");
    }
    if (failures == before) std::printf("OK demandes refusées\n");
}

// Défauts corrigés après relecture : chacun a son contrôle.
static void regressions(const Reference& ref) {
    int before = failures;
    std::string error;
    Stats bow, staff, axe, blade, crab, boss, brute;
    expect(ref.character({"bow", "", 20, {}, {}, {}}, bow, error) && ref.character({"staff", "", 20, {}, {}, {}}, staff, error) && ref.character({"axe", "", 20, {}, {}, {}}, axe, error) &&
           ref.character({"blade", "", 20, {}, {}, {}}, blade, error) && ref.creature("keel_crab", "base", 0, 1, 1, crab, error) &&
           ref.creature("plate_breaker", "base", 0, 1, 1, boss, error) && ref.creature("ash_maw", "base", 0, 1, 1, brute, error), error);

    // Une direction ne fait jamais aller plus vite que la vitesse permise, quelle que soit sa longueur.
    Rng rng(77);
    for (int i = 0; i < 400; ++i) {
        Combat f(ref, 1);
        Unit& u = f.add_player(bow, 0, 0);
        double size = std::pow(10.0, rng.next() * 6), dx = (2 * rng.next() - 1) * size, dy = (2 * rng.next() - 1) * size;
        if (i == 0) dx = dy = 999999;
        if (!f.move(u.uid, dx, dy).ok) continue;
        f.step();
        expect(std::sqrt(u.wx * u.wx + u.wy * u.wy) <= 1 + 1e-9 && std::sqrt(u.x * u.x + u.y * u.y) <= bow.speed / ref.rules.tick_hz + 1e-9, "trop rapide");
    }
    // Une unité sortie ne revient pas, qu'elle soit debout ou tombée au moment de partir, et que sa place soit rendue ou non.
    for (int way = 0; way < 4; ++way) {
        Combat f(ref, 3, 30);
        int healer = f.add_player(staff, 0, 0).uid, left = f.add_player(bow, 3, 0).uid, stays = f.add_player(bow, 0, 3).uid;
        f.add_creature(crab, 20, 0).stats.speed = 0;
        for (int uid : {left, stays}) { f.find(uid)->alive = false; f.find(uid)->hp = 0; }
        if (way < 2) { f.find(left)->alive = true; f.find(left)->hp = 1; }
        f.withdraw(left);
        if (way % 2) expect(f.release(left), "place non rendue");
        f.find(healer)->gauge = 5;
        expect(!f.cast(healer, "ab_staff_8", left).ok, "une unité sortie peut être rappelée");
        f.step();
        expect(f.cast(healer, "ab_staff_8", stays).ok, "une personne tombée ne peut plus être relevée");
        for (int i = 0; i < 80; ++i) f.step();
        expect(!f.find(left)->alive && f.find(stays)->alive, "le rappel relève la mauvaise personne");
    }
    // Un boss qui renonce renvoie ses renforts : ils ne s'accumulent pas.
    {
        Combat f(ref, 1);
        int p = f.add_player(bow, 0, 0).uid, b = f.add_creature(boss, 8, 0).uid;
        for (int k = 0; k < 3; ++k) {
            f.find(b)->hp = f.find(b)->hp_max * .05;
            f.find(b)->threat[p] = 1;
            int most = 0, now = 0, resets = 0, deaths = 0;
            auto adds = [&] { int n = 0; for (auto& u : f.units) n += u->alive && u->caller == b; return n; };
            for (int i = 0; i < 40; ++i) { f.find(p)->hp = f.find(p)->hp_max = 1e9; f.step(); most = std::max(most, adds()); }
            for (int i = 0; i < 200 && !resets; ++i) {
                f.find(p)->hp = f.find(p)->hp_max = 1e9;
                f.find(b)->x = 200;
                f.events.clear();
                f.step();
                for (auto& e : f.events) { resets += e.kind == "reset" && e.uid == b; deaths += e.kind == "death"; }
            }
            now = adds();
            expect(most > 0 && resets && !now && !deaths, "renforts gardés après un retour : " + std::to_string(now));
        }
    }
    // Un second étourdissement, plus court, ne libère pas la cible.
    {
        double alone = 0, both = 0;
        for (bool second : {false, true}) {
            Combat f(ref, 1, 30);
            int a = f.add_player(axe, 0, 0).uid, b = f.add_player(blade, 0, 1).uid;
            brute.speed = 0;
            brute.abilities.clear();
            Unit& c = f.add_creature(brute, 2, 0);
            c.hp = c.hp_max = 1e6;
            f.find(a)->gauge = 5;
            expect(f.cast(a, "ab_axe_8").ok, "séisme refusé");
            while (!c.has(St::Stun) && f.now() < 5) f.step();
            double from = f.now();
            if (second) expect(f.cast(b, "ab_sword_5", c.uid).ok, "second étourdissement refusé");
            while (c.has(St::Stun) && f.now() < 20) f.step();
            (second ? both : alone) = f.now() - from;
        }
        expect(alone > 0 && both >= alone - 1e-9, "étourdissement raccourci par un allié");
    }
    // Un bond tenu par l'hôte frappe là où l'hôte dit qu'il finit : un mur l'a arrêté, le coup part du mur.
    for (bool wall : {false, true}) {
        Combat f(ref, 1);
        Unit& u = f.add_player(axe, 0, 0);
        Unit& c = f.add_creature(crab, 6, 0);
        c.stats.speed = 0;
        u.driven = c.driven = true;
        expect(f.cast(u.uid, "ab_axe_4", c.uid).ok && u.landing && u.dashing, "bond refusé");
        expect(std::fabs((u.dash_until - f.now()) * u.dash_x - (6 - u.stats.radius - c.stats.radius - .3)) < 1e-9, "le bond ne vise pas le contact");
        for (int i = 0; i < 5; ++i) {
            f.step();
            u.x = wall ? 1 : 6 - u.stats.radius - c.stats.radius - .3;
            expect(u.dashing && u.landing && c.hp == c.hp_max && !f.cast(u.uid, "ab_axe_1").ok, "le coup part avant la fin du bond");
        }
        // Une cible visée par un bond en cours garde sa place, même morte.
        c.alive = false;
        expect(!f.release(c.uid), "place rendue sous un bond");
        c.alive = true;
        f.events.clear();
        f.step();
        int landed = 0;
        for (auto& e : f.events) if (e.kind == "land") landed += e.uid == u.uid && e.id == "ab_axe_4" && e.amount == (wall ? 0 : 1);
        expect(landed == 1 && !u.landing && !u.dashing && (c.hp < c.hp_max) != wall, wall ? "le bond frappe à travers le mur" : "le bond ne frappe pas");
    }
    // Étourdi en l'air, on retombe sans frapper ; l'élan, lui, finit.
    for (bool stunned : {false, true}) {
        Combat f(ref, 1);
        f.versus = [](int, int) { return true; };
        Unit& u = f.add_player(axe, 0, 0);
        Unit& foe = f.add_player(blade, 0, 1);
        Unit& c = f.add_creature(crab, 6, 0);
        c.stats.speed = 0;
        expect(f.cast(u.uid, "ab_axe_4", c.uid).ok && (!stunned || f.cast(foe.uid, "ab_sword_5", u.uid).ok), "bond ou étourdissement refusé");
        for (int i = 0; i < 20; ++i) f.step();
        expect((c.hp < c.hp_max) != stunned && !u.landing && !u.dashing, stunned ? "un étourdi frappe en retombant" : "le bond ne frappe pas");
    }
    // Une ligne : arrivé sur le lieu visé, et même juste après, la direction du départ tient.
    for (double end : {10.0, 10.3}) {
        Combat f(ref, 1);
        Unit& u = f.add_player(bow, 0, 0);
        Unit& c = f.add_creature(crab, 14, 0);
        c.stats.speed = 0;
        u.driven = true;
        u.gauge = 5;
        const std::pair<double, double> there{10, 0};
        expect(f.cast(u.uid, "ab_bow_8", 0, &there).ok, "tir refusé");
        u.x = end;
        u.y = .2;
        for (int i = 0; i < 30; ++i) f.step();
        expect(c.hp < c.hp_max, "la ligne se retourne sur le lieu visé");
    }
    // Les places resservent : l'écho au plus petit numéro peut être le plus jeune. C'est le plus près de sa fin qui part.
    {
        Stats bell;
        expect(ref.character({"necromancer", "", 12, {}, {}, {}}, bell, error), error);
        Combat f(ref, 1);
        Unit& u = f.add_player(bell, 0, 0);
        expect(std::string(f.cast(u.uid, "ab_bell_7").why) == "aucun écho" && u.endurance == ref.rules.endurance_max, "offrande sans écho");
        auto call = [&] {
            u.gauge = 5;
            u.endurance = ref.rules.endurance_max;
            u.cooldowns.clear();
            expect(f.cast(u.uid, "ab_bell_3").ok, "rappel refusé");
            for (int i = 0; i < 40; ++i) f.step();
        };
        auto living = [&] { std::vector<Unit*> out; for (auto& o : f.units) if (o->alive && o->owner == u.uid) out.push_back(o.get()); return out; };
        call();
        call();
        auto pair = living();
        expect(pair.size() == 2, "deux échos attendus");
        if (pair.size() == 2) {
            std::swap(pair[0]->expires, pair[1]->expires);
            call();
            expect(pair[0]->alive && !pair[1]->alive && living().size() == 2, "le mauvais écho s'en va");
        }
        // Le dernier écho part pendant le geste : rien n'est dépensé.
        const double left = u.endurance;
        for (bool gone : {true, false}) {
            if (gone) {
                expect(f.cast(u.uid, "ab_bell_7").ok, "offrande refusée");
                for (Unit* echo : living()) f.withdraw(echo->uid);
                for (int i = 0; i < 10; ++i) f.step();
                expect(u.endurance >= left && !u.cooldowns.count("ab_bell_7"), "offrande payée sans écho");
            } else {
                call();
            }
        }
        int asked = 0;
        f.add_creature(crab, 3, 0).stats.speed = 0;
        f.reaches = [&](double x, double y, const Unit& s, const Unit&) { asked += s.owner == u.uid && x == s.x && y == s.y; return false; };
        f.events.clear();
        expect(f.cast(u.uid, "ab_bell_7").ok, "offrande refusée");
        for (int i = 0; i < 10; ++i) f.step();
        bool hurt = false;
        for (auto& e : f.events) hurt |= e.kind == "damage" && e.id == "echo";
        expect(asked > 0 && !hurt && living().empty(), "un écho éclate à travers les murs");
    }
    if (failures == before) std::printf("OK défauts corrigés\n");
}

// La Trame : ce que les traces et les patrons ne montrent pas.
static void sewing(const Reference& ref, std::map<std::string, std::string> tables) {
    const int before = failures;
    std::string error;
    Stats staff, blade, crab, s;
    expect(ref.character({"staff", "", 20, {}, {}, {}}, staff, error) && ref.character({"blade", "", 20, {}, {}, {}}, blade, error) &&
           ref.creature("keel_crab", "base", 0, 1, 1, crab, error), error);
    crab.speed = 0;
    crab.hp = 1e9;
    crab.abilities.clear();
    expect(!staff.talents && !crab.talents && staff.endurance_max == ref.rules.endurance_max, "une Trame sans point posé");

    // Les quinze départs, chacun avec un arbre plein : chaque voie garde ses deux gestes, et la vie ne change que par l'arbre.
    for (const char* cls : {"blade", "axe", "staff", "necromancer", "bow"}) for (const char* voie : {"kwang", "yin", "voyageur"}) {
        Stats bare, full;
        const std::string code = "3312121211211100000000000000001";
        expect(ref.character({cls, voie, 24, {}, {}, {}}, bare, error) && ref.character({cls, voie, 24, {}, {}, {}, code}, full, error), std::string(cls) + " " + voie + " : " + error);
        expect(full.talents && full.abilities.size() == bare.abilities.size() && full.abilities.size() == 10, std::string(cls) + " " + voie + " : techniques perdues");
        expect(!ref.character({cls, voie, 23, {}, {}, {}, code}, s, error) && error == "Points insuffisants", std::string(cls) + " " + voie + " : un point de trop");
    }
    expect(ref.trame->points(1) == 0 && ref.trame->points(24) == 23 && !ref.trame->tree("paladin"), "points par niveau");
    expect(Trame::tidy("3300") == "33" && Trame::tidy("000").empty() && Trame::tidy("").empty() && Trame::tidy("01") == "01", "zéros de la fin");

    // Un point fait pour l'essai, posé sur une fiche sans passer par un arbre.
    auto point = [](const char* id, double every, std::vector<Deed> deeds) { Trigger t; t.id = id; t.every = every; t.deeds = std::move(deeds); return t; };
    Deed gauge, burst, ground;
    gauge.effect.value = 1;
    burst.type = Do::Damage;
    burst.effect.pct = 1e9;
    ground.type = Do::Zone;
    ground.to = Whom::Other;
    ground.effect.radius = 2; ground.effect.duration = 3; ground.effect.tick = .5; ground.effect.damage_pct = 1;

    // Un sol dont les coups en posent d'autres : la liste grandit pendant qu'on la parcourt.
    {
        auto woven = std::make_shared<Woven>();
        woven->stats[size_t(Stat::CritChance)] = 1;
        woven->on[size_t(Moment::Crit)] = {point("sol", 1.0 / ref.rules.tick_hz, {ground})};
        staff.talents = woven;
        Combat f(ref, 9);
        const int a = f.add_player(staff, 0, 0).uid;
        f.add_creature(crab, 3, 0);
        f.zones.push_back({3, 0, 10, .5, a, false, ground.effect, ""});
        size_t stitches = 0;
        while (f.now() < 5 - 1e-9) { f.events.clear(); f.step(); for (auto& e : f.events) stitches += e.kind == "stitch" && e.id == "sol" && e.uid == a; }
        bool sound = f.zones.size() == 7 && stitches == 10;  // le premier, et un tous les demi-tours de seconde qui dure trois secondes
        for (auto& z : f.zones) sound = sound && z.x == 3 && z.y == 0 && z.source == a && z.effect.radius == 2 && z.effect.damage_pct == 1 && !z.follow;
        expect(sound, "sols posés pendant que les sols agissent : " + std::to_string(f.zones.size()) + " sols, " + std::to_string(stitches) + " éveils");
    }
    // Un point qui fait tomber son auteur s'arrête là ; une personne tombée n'éveille plus rien ; l'attente et le compte survivent à la chute.
    {
        auto woven = std::make_shared<Woven>();
        burst.to = Whom::Self;
        woven->on[size_t(Moment::Dodge)] = {point("chute", 60, {burst, gauge})};
        blade.talents = woven;
        Combat f(ref, 9);
        Unit& u = f.add_player(blade, 0, 0);
        expect(f.dodge(u.uid, 0, 1).ok && !u.alive && u.gauge == 0, "un point continue après la chute");
        expect(u.cooldowns.at("chute") == 60 && u.stats.talents == woven, "la chute efface l'attente ou l'arbre");
        u.alive = true;
        u.hp = u.hp_max;
        u.dashing = false;
        u.statuses.clear();
        for (int i = 0; i < 3 * ref.rules.tick_hz; ++i) f.step();
        expect(f.dodge(u.uid, 0, 1).ok && u.alive, "une attente raccourcie par la chute");
    }
    // Aucun point n'en réveille un autre, et la place d'une unité sortie repart de zéro.
    {
        auto woven = std::make_shared<Woven>();
        burst.to = Whom::Other;
        burst.effect.pct = 1;
        woven->stats[size_t(Stat::CritChance)] = 1;
        for (Moment m : {Moment::Strike, Moment::Crit, Moment::Use}) woven->on[size_t(m)] = {point(m == Moment::Crit ? "crit" : m == Moment::Use ? "use" : "strike", .05, {burst})};
        woven->on[size_t(Moment::Use)][0].each = 2;
        blade.talents = woven;
        Combat f(ref, 9);
        const int a = f.add_player(blade, 0, 0).uid, c = f.add_creature(crab, 1.5, 0).uid;
        std::string heard;
        for (int i = 0; i < 400 && f.find(a)->history.size() < 2; ++i) {
            f.events.clear();
            f.cast(a, f.find(a)->history.empty() ? "ab_sword_1" : "ab_sword_5", c);
            f.step();
            for (auto& e : f.events) if (e.kind == "stitch") heard += e.id + " ";
        }
        expect(heard == "crit strike crit strike use ", "éveils en chaîne : " + heard);
        f.withdraw(a);
        for (int i = 0; i < 400 && !f.release(a); ++i) f.step();
        const Unit& fresh = f.add_player(blade, 0, 0);
        expect(fresh.uid == a && fresh.counts.empty() && fresh.cooldowns.empty() && fresh.gauge == 0, "une place rendue garde des points");
    }
    // Un fichier d'arbres abîmé arrête le serveur au démarrage, avec la raison : jamais un point sans effet pendant une partie.
    const std::string sound = tables["talents"];
    Reference other;
    expect(other.load(tables, error), error);
    const std::vector<std::array<std::string, 3>> faults = {{
        {"\"stat\": \"hp\"", "\"stat\": \"life\"", "gain inconnu"}, {"\"type\": \"stat\"", "\"type\": \"stats\"", "effet inconnu"},
        {"\"kind\": \"stitch\"", "\"kind\": \"thread\"", "sorte de point inconnue"}, {"\"stratum\": 1", "\"stratum\": 7", "branche ou étage inconnu"},
        {"\"stratum\": 1", "\"stratum\": 0", "branche ou étage inconnu"}, {"\"branch\": \"ward\"", "\"branch\": \"none\"", "branche ou étage inconnu"},
        {"\"between\": [\"ward\", \"edge\"]", "\"between\": [\"ward\"]", "couture sans ses deux branches"},
        {"\"between\": [\"ward\", \"edge\"]", "\"between\": [\"ward\", \"none\"]", "couture sans ses deux branches"},
        {"\"between\": [\"ward\", \"edge\"]", "\"between\": [\"none\", \"edge\"]", "couture sans ses deux branches"},
        {"\"moments\": [\"perfect\"]", "\"moments\": [\"luck\"]", "moment inconnu"}, {"\"moments\": [\"perfect\"]", "\"moments\": []", "point sans moment"},
        {"\"every_s\": 2", "\"every_s\": 0", "point sans moment"}, {"\"do\": [{\"type\": \"endurance\", \"value\": 15}]", "\"do\": []", "point sans moment"},
        {"{\"type\": \"endurance\", \"value\": 15}", "{\"type\": \"gold\", \"value\": 15}", "action inconnue"}, {"\"to\": \"self\"", "\"to\": \"nobody\"", "destinataire inconnu"},
        {"\"status\": \"empower\"", "\"status\": \"luck\"", "état inconnu"}, {"\"when\": \"shielded\"", "\"when\": \"lucky\"", "condition inconnue"},
        {"\"tick_s\": 0.5", "\"tick_s\": 0", "zone sans cadence"}, {"\"class_id\": \"axe\"", "\"class_id\": \"blade\"", "deux arbres pour une même classe"},
        {"\"stitch\": 3", "\"stitch\": 10", "un rang tient en un chiffre"}, {"\"motif\": 1", "\"motif\": 0", "un rang tient en un chiffre"},
        {"\"points_per_level\": 1", "\"points_per_level\": 0", "règles absentes"}, {"\"masters_max\": 1", "\"masters_max\": 0", "règles absentes"},
        {"\"strata\"", "\"steps\"", "règles absentes"}, {"\"seam\": {\"level\": 13", "\"seam\": {\"level\": 0", "règles absentes"}, {"\"records\"", "\"rows\"", "aucun arbre"}}};
    for (auto& fault : faults) {
        const size_t at = sound.find(fault[0]);
        expect(at != std::string::npos, "défaut d'essai introuvable : " + fault[0]);
        if (at == std::string::npos) continue;
        tables["talents"] = std::string(sound).replace(at, fault[0].size(), fault[1]);
        expect(!other.load(tables, error) && error.find(fault[2]) != std::string::npos, "arbre abîmé accepté : " + fault[1] + " (" + error + ")");
    }
    tables.erase("talents");
    expect(!other.load(tables, error) && error == "Table absente : talents", "table absente acceptée");
    if (failures == before) std::printf("OK Trame : quinze départs, sols en chaîne, chute, places rendues, %zu fichiers abîmés refusés\n", faults.size() + 1);
}

// Chaque action d'un point, au nombre près et à sa limite. Une esquive l'éveille, et rien d'autre ne bouge.
static void deeds(const Reference& ref, std::map<std::string, std::string> tables) {
    const int before = failures;
    std::string error;
    Stats staff, blade, bow, crab;
    expect(ref.character({"staff", "", 20, {}, {}, {}}, staff, error) && ref.character({"blade", "", 20, {}, {}, {}}, blade, error) &&
           ref.character({"bow", "", 20, {}, {}, {}}, bow, error) && ref.creature("keel_crab", "base", 0, 1, 1, crab, error), error);
    for (Stats* s : {&staff, &blade, &bow, &crab}) { s->hp = 1000; s->power = 100; s->armor = 0; }
    crab.speed = 0;
    crab.abilities.clear();
    const Rules& r = ref.rules;
    const double share = r.loom.versus_share;

    auto near = [](double a, double b) { return std::fabs(a - b) <= 1e-9 * std::max(1.0, std::fabs(b)); };
    auto give = [](Do type, Whom to, double amount, double duration = 0, double radius = 0) {
        Deed d;
        d.type = type;
        d.to = to;
        d.effect.pct = d.effect.value = amount;
        d.effect.duration = duration;
        d.effect.radius = radius;
        return d;
    };
    auto point = [](const std::string& id, std::vector<Deed> row) { Trigger t; t.id = id; t.every = .05; t.deeds = std::move(row); return t; };
    auto sew = [](Unit& u, Moment m, Trigger row) {
        auto woven = std::make_shared<Woven>(u.stats.talents ? *u.stats.talents : Woven());
        u.cooldowns.erase(row.id);
        woven->on[size_t(m)] = {std::move(row)};
        u.stats.talents = woven;
    };
    auto heard = [](Combat& f) { std::string out; for (auto& e : f.events) if (e.kind == "stitch") out += e.id + " "; f.events.clear(); return out; };
    // Esquive pour éveiller un point, puis dit lesquels ont répondu.
    auto roll = [&](Combat& f, Unit& u, Trigger row) {
        sew(u, Moment::Dodge, std::move(row));
        u.cooldowns.erase("dodge");
        f.events.clear();
        expect(f.dodge(u.uid, 0, 1).ok, "esquive d'essai refusée");
        u.dashing = false;
        return heard(f);
    };
    auto act = [&](Combat& f, Unit& u, Deed d) { expect(roll(f, u, point("essai", {std::move(d)})) == "essai ", "point d'essai muet"); };

    // Jauge et endurance s'arrêtent à leur maximum, celui de la fiche ; les recharges reculent, jamais avant maintenant.
    {
        Combat f(ref, 1);
        Unit& u = f.add_player(staff, 0, 0);
        act(f, u, give(Do::Gauge, Whom::Self, 2));
        expect(u.gauge == 2, "jauge donnée");
        act(f, u, give(Do::Gauge, Whom::Self, 99));
        expect(u.gauge == u.stats.gauge_max, "jauge au-delà du maximum");
        u.endurance = r.dodge_cost + 50;
        act(f, u, give(Do::Endurance, Whom::Self, 20));
        expect(u.endurance == 70, "endurance donnée");
        u.stats.endurance_max = 80;
        u.endurance = r.dodge_cost + 70;
        act(f, u, give(Do::Endurance, Whom::Self, 20));
        expect(u.endurance == 80, "endurance au-delà de la fiche");

        f.tick = 5 * r.tick_hz;
        Deed ready = give(Do::Cooldown, Whom::Self, 0);
        auto left = [&](double a, double b) { return u.cooldowns.at("ab_staff_1") == a && u.cooldowns.at("ab_staff_2") == b && u.cooldowns.at("ab_staff_3") == 4 && u.cooldowns.at("autre") == 9; };
        u.endurance = 80;
        u.cooldowns = {{"ab_staff_1", 5.5}, {"ab_staff_2", 9}, {"ab_staff_3", 4}, {"autre", 9}};
        ready.seconds = 1;
        act(f, u, ready);
        expect(left(5, 8) && u.cooldowns.size() == 6, "toutes les recharges, d'une seconde");
        u.cooldowns["ab_staff_1"] = 5.5;
        ready.seconds = 99;
        ready.ability = "ab_staff_2";
        act(f, u, ready);
        expect(left(5.5, 5) && u.cooldowns.size() == 6, "une seule recharge, aussitôt prête");
    }
    // Qui reçoit : à la distance juste comprise, la première personne à égalité, et jamais quelqu'un qui n'y est pas.
    {
        Combat f(ref, 1);
        f.add_player(blade, 0, 5);
        Unit &u = f.add_player(staff, 0, 0), &away = f.add_player(bow, 0, -5.01);
        Unit &echo = f.add_creature(crab, 1, 0, u.team), &foe = f.add_creature(crab, 3, 0);
        auto shields = [&] { std::string out; for (auto& o : f.units) { out += o->shield > 0 ? '1' : '0'; o->shield = o->shield_until = 0; } return out; };
        act(f, u, give(Do::Shield, Whom::Allies, 10, 5, 5));
        expect(shields() == "11000", "alliés à portée");
        act(f, u, give(Do::Shield, Whom::Weakest, 10, 5, 5));
        expect(shields() == "10000", "à égalité, la première personne");
        u.hp = 999;
        act(f, u, give(Do::Shield, Whom::Weakest, 10, 5, 5));
        expect(shields() == "01000" && away.alive && echo.alive, "la plus blessée");
        u.endurance = u.stats.endurance_max;
        act(f, u, give(Do::Poise, Whom::Foes, 7, 0, 3 - crab.radius));
        act(f, u, give(Do::Poise, Whom::Foes, 7, 0, 3 - crab.radius - .01));
        expect(foe.poise == 7 && echo.poise == 0, "ennemis à portée");
        act(f, u, give(Do::Damage, Whom::Other, 50));
        expect(foe.hp == foe.hp_max && echo.hp == echo.hp_max, "un coup pour personne");
    }
    // Un bouclier plus faible ne remplace ni ne prolonge le plus fort ; le même se renouvelle ; une fois fini, il ne gêne plus.
    {
        Combat f(ref, 1);
        Unit& u = f.add_player(staff, 0, 0);
        auto cover = [&](double pct, double seconds, double amount, double until) {
            u.endurance = u.stats.endurance_max;
            act(f, u, give(Do::Shield, Whom::Self, pct, seconds));
            expect(near(u.shield, amount) && near(u.shield_until, until), "bouclier de " + std::to_string(pct) + " : " + std::to_string(u.shield) + " jusqu'à " + std::to_string(u.shield_until));
        };
        cover(50, 4, 50, 4);
        cover(20, 9, 50, 4);
        cover(60, 1, 60, 1);
        cover(60, 2, 60, 2);
        f.tick = 2 * r.tick_hz;
        cover(20, 9, 20, 11);
    }
    // Soin en trop : une part devient un bouclier, sous un plafond, pour les personnes seulement.
    for (double ratio : {0., .4}) for (double over : {0., .5, 10., 1e6}) {
        Combat f(ref, 1);
        Unit& u = f.add_player(staff, 0, 0);
        auto woven = std::make_shared<Woven>();
        woven->stats[size_t(Stat::Overflow)] = ratio;
        u.stats.talents = woven;
        u.hp = 995;
        act(f, u, give(Do::Heal, Whom::Self, 5 + over));
        const double want = std::min(r.loom.overflow_cap * 1000, over * ratio);
        expect(u.hp == 1000 && near(u.shield, want) && u.shield_until == (want > 0 ? r.loom.overflow_duration : 0), "soin en trop de " + std::to_string(over) + " : bouclier de " + std::to_string(u.shield));
    }
    {
        Combat f(ref, 1);
        Unit &u = f.add_player(staff, 0, 0), &echo = f.add_creature(crab, 0, 1, u.team);
        auto woven = std::make_shared<Woven>();
        woven->stats[size_t(Stat::Overflow)] = .4;
        u.stats.talents = woven;
        expect(f.cast(u.uid, "ab_staff_7").ok, "chœur refusé");
        for (int i = 0; i < 20; ++i) f.step();
        expect(near(u.shield, .4 * 140) && echo.shield == 0 && echo.shield_until == 0, "un écho garde le soin en trop");
    }
    // Entre joueurs, ce que donne un point compte pour une part, et baisse encore quand l'affrontement dure.
    for (double last : {-r.duel_forget - .01, -r.duel_forget, 0.}) for (double since : {-1., -r.duel_recovery_after - 20}) {
        Combat f(ref, 1);
        Unit& u = f.add_player(staff, 0, 0);
        u.duel_last = last;
        u.duel_since = std::min(last, since);
        const bool duel = last >= -r.duel_forget;
        const double tired = duel ? std::max(r.duel_recovery_min, 1 - r.duel_recovery_loss * std::max(0.0, -u.duel_since - r.duel_recovery_after)) : 1, part = duel ? share : 1;
        u.hp = 1;
        act(f, u, give(Do::Heal, Whom::Self, 10));
        act(f, u, give(Do::Shield, Whom::Self, 10, 5));
        Deed state = give(Do::Status, Whom::Self, .4, 5);
        state.effect.status = St::Empower;
        act(f, u, state);
        expect(near(u.hp, 1 + 10 * part * tired) && near(u.shield, 10 * part * tired) && near(u.value(St::Empower), .4 * part) && (tired < 1) == (duel && since < -2), "part donnée dans un duel");
    }
    // Conditions, chacune à sa limite. « Marque du vent » ne blesse pas : la cible reste comme on l'a mise.
    {
        Combat f(ref, 1);
        Unit &u = f.add_player(bow, 0, 0), &foe = f.add_creature(crab, r.loom.far, 0);
        auto holds = [&](When when, St status = St::None) {
            Trigger row = point("essai", {give(Do::Gauge, Whom::Self, 1)});
            row.when = when;
            row.status = status;
            sew(u, Moment::Use, row);
            u.cooldowns.clear();
            u.endurance = u.stats.endurance_max;
            u.busy_until = 0;
            u.intents = 0;
            f.events.clear();
            expect(f.cast(u.uid, "ab_bow_6", foe.uid).ok, "marque refusée");
            const bool near_it = heard(f) == "essai ";
            if (when == When::OtherLow || when == When::OtherFar || when == When::OtherStatus) expect(roll(f, u, row).empty(), "une condition sur personne");
            return near_it;
        };
        expect(holds(When::Always), "sans condition");
        expect(holds(When::OtherFar), "loin, à huit mètres juste");
        foe.x = r.loom.far - .01;
        expect(!holds(When::OtherFar), "loin de trop près");
        foe.hp = r.loom.low * foe.hp_max;
        expect(holds(When::OtherLow), "presque à terre, à la limite juste");
        foe.hp += .01;
        expect(!holds(When::OtherLow), "presque à terre trop tôt");
        expect(holds(When::OtherStatus, St::Vulnerable) && !holds(When::OtherStatus, St::Rot), "état de la cible");
        u.shield = 5;
        u.shield_until = f.now();
        expect(!holds(When::Shielded), "un bouclier fini couvre encore");
        u.shield_until = f.now() + .05;
        expect(holds(When::Shielded), "un bouclier ne couvre pas");
    }
    // Le coup le plus léger compte : frapper, être blessé, perdre un reste de bouclier. Une plaie fait tomber « bas », pas « blessé ».
    {
        Combat f(ref, 1);
        f.versus = [](int, int) { return true; };
        blade.power = .001;
        Unit &a = f.add_player(blade, 0, 0), &b = f.add_player(staff, 1, 0), &c = f.add_creature(crab, 9, 9);
        sew(a, Moment::Strike, point("frappe", {give(Do::Gauge, Whom::Self, 0)}));
        sew(b, Moment::Struck, point("blessure", {give(Do::Gauge, Whom::Self, 1)}));
        sew(b, Moment::Low, point("bas", {give(Do::Gauge, Whom::Self, 1)}));
        sew(b, Moment::Broken, point("brisé", {give(Do::Gauge, Whom::Self, 1)}));
        b.shield = 1e-6;
        b.shield_until = 99;
        expect(f.cast(a.uid, "ab_sword_1", b.uid).ok && b.hp < 1000 && b.hp > 999, "coup léger");
        std::string said = heard(f);
        expect(said == "brisé blessure frappe ", "coup léger : " + said);
        Unit &ghost = f.add_player(bow, .8, 0), &next = f.add_player(bow, 1.2, .5);
        ghost.statuses.push_back({St::Invulnerable, 1, 9, 0, 0, 0});
        b.x = -9;
        sew(a, Moment::Strike, point("frappe", {give(Do::Shield, Whom::Other, 10, 5)}));
        a.cooldowns.clear();
        a.busy_until = 0;
        expect(f.cast(a.uid, "ab_sword_1", ghost.uid).ok && ghost.shield == 0 && next.shield > 0, "le présent d'un coup léger va à qui il a touché");
        f.events.clear();
        b.hp = r.loom.low * b.hp_max + 64;
        b.statuses.push_back({St::Bleed, 64, 9, c.uid, 0, .05});
        f.step();
        said = heard(f);
        expect(b.hp == r.loom.low * b.hp_max && said == "bas ", "plaie à la limite : " + said);
    }
    // Un coup que le bouclier prend en entier ne blesse pas, même qui est presque à terre. Le même coup sans bouclier, si.
    for (bool covered : {true, false}) {
        Combat f(ref, 1);
        f.versus = [](int, int) { return true; };
        Unit &a = f.add_player(bow, 0, 0), &b = f.add_player(staff, 1, 0);
        sew(a, Moment::Strike, point("frappe", {give(Do::Gauge, Whom::Self, 0)}));
        for (auto& m : {std::make_pair(Moment::Struck, "blessure"), std::make_pair(Moment::Low, "bas"), std::make_pair(Moment::Broken, "brisé")}) sew(b, m.first, point(m.second, {give(Do::Gauge, Whom::Self, 0)}));
        b.hp = r.loom.low * b.hp_max;
        b.shield = covered ? 500 : 0;
        b.shield_until = 99;
        const double hp = b.hp;
        expect(f.cast(a.uid, "ab_bow_5", b.uid).ok && (b.hp < hp) == !covered && (b.shield < 500), "un coup sur un bouclier");
        const std::string said = heard(f);
        expect(said == (covered ? "frappe " : "blessure bas frappe "), std::string(covered ? "coup pris par le bouclier : " : "coup reçu : ") + said);
    }
    // Ce qui immobilise tient moins longtemps sur qui s'en garde, après la lassitude et la part entre joueurs. Un ralentissement n'immobilise pas.
    for (double less : {0., .24}) for (St kind : {St::Stun, St::Root, St::Slow}) {
        Combat f(ref, 1);
        f.versus = [](int, int) { return true; };
        Unit &u = f.add_player(bow, 0, 0), &t = f.add_player(staff, 1, 0);
        auto woven = std::make_shared<Woven>();
        woven->stats[size_t(Stat::ControlTaken)] = less;
        t.stats.talents = woven;
        Deed hold = give(Do::Status, Whom::Foes, .3, 2, 5);
        hold.effect.status = kind;
        for (double tired : {r.diminish[0], r.diminish[1]}) {
            t.clear(kind);
            u.endurance = u.stats.endurance_max;
            act(f, u, hold);
            const StatusRow* row = t.status(kind);
            expect(row && near(row->until - f.now(), kind == St::Slow ? 2 : 2 * tired * r.versus_control * (1 - less)), "durée d'une entrave : " + std::to_string(row ? row->until - f.now() : 0));
        }
    }
    // Un coup venu d'un point peut être critique, briser, blesser et achever : il ne réveille personne. Qui vient de tomber ne reçoit rien.
    {
        Combat f(ref, 9);
        f.versus = [](int, int) { return true; };
        Unit &a = f.add_player(staff, 0, 0), &b = f.add_player(bow, 1, 0), &c = f.add_creature(crab, 0, 1);
        auto woven = std::make_shared<Woven>();
        woven->stats[size_t(Stat::CritChance)] = 1;
        for (auto& m : {std::make_pair(Moment::Crit, "critique"), std::make_pair(Moment::Kill, "victoire"), std::make_pair(Moment::Struck, "blessure"), std::make_pair(Moment::Low, "bas"), std::make_pair(Moment::Broken, "brisé")})
            woven->on[size_t(m.first)] = {point(m.second, {give(Do::Shield, Whom::Other, 10, 5)})};
        a.stats.talents = b.stats.talents = woven;
        b.shield = 5;
        b.shield_until = 99;
        const std::string said = roll(f, a, point("essai", {give(Do::Damage, Whom::Foes, 1e6, 0, 3)}));
        expect(said == "essai " && !b.alive && !c.alive, "éveils en chaîne : " + said);
        Unit& d = f.add_creature(crab, 2, 0);
        d.hp = 1;
        a.busy_until = 0;
        expect(f.cast(a.uid, "ab_staff_5", d.uid).ok && !d.alive, "dernier coup");
        expect(heard(f).find("victoire ") != std::string::npos && d.shield == 0, "un présent pour qui vient de tomber");
    }
    // Esquive moins chère, garde parfaite plus longue, menace : ce que les points changent sans rien éveiller.
    {
        Combat f(ref, 1);
        f.versus = [](int, int) { return true; };
        Unit &u = f.add_player(blade, 0, 0), &foe = f.add_player(bow, 1, 0), &prey = f.add_creature(crab, 0, 2);
        auto woven = std::make_shared<Woven>();
        woven->stats[size_t(Stat::DodgeCost)] = -5;
        woven->stats[size_t(Stat::PerfectWindow)] = .1;
        woven->stats[size_t(Stat::Threat)] = .5;
        for (bool sewn : {false, true}) {
            u.stats.talents = foe.stats.talents = sewn ? woven : nullptr;
            const double cost = r.dodge_cost - (sewn ? 5 : 0), window = r.guard_perfect + (sewn ? .1 : 0);
            u.cooldowns.clear();
            u.endurance = cost - .01;
            expect(f.dodge_cost(u) == cost && !f.dodge(u.uid, 0, 1).ok && !u.dashing && u.endurance == cost - .01, "esquive sans le souffle");
            u.endurance = cost;
            expect(f.dodge(u.uid, 0, 1).ok && u.dashing && u.endurance == 0, "esquive au souffle juste");
            u.dashing = false;
            u.statuses.clear();
            for (int late : {0, 1}) {
                for (Unit* x : {&u, &foe}) { x->cooldowns.clear(); x->endurance = 100; x->busy_until = 0; x->intents = 0; }
                std::pair<double, double> ahead{1, 0};
                expect(f.cast(u.uid, "ab_sword_3", 0, &ahead).ok, "garde refusée");
                f.tick += int(std::lround(window * r.tick_hz)) + late;
                f.events.clear();
                expect(f.cast(foe.uid, "ab_bow_5", u.uid).ok, "coup refusé");
                bool seen = false, perfect = false;
                for (auto& e : f.events) if (e.kind == "guard") { seen = true; perfect = e.flag; }
                expect(seen && perfect == !late, "garde parfaite à la limite");
                u.clear(St::Guard);
            }
            // La menace compte aussi ce que le bouclier de la créature a pris.
            prey.threat.clear();
            prey.shield = 30;
            prey.shield_until = 1e9;
            foe.cooldowns.clear();
            foe.busy_until = 0;
            f.events.clear();
            expect(f.cast(foe.uid, "ab_bow_5", prey.uid).ok, "tir refusé");
            double blow = 0;
            for (auto& e : f.events) if (e.kind == "damage") blow = e.amount;
            expect(blow > 30 && near(prey.threat[foe.uid], blow * r.threat_damage * (sewn ? 1.5 : 1)), "menace");
        }
    }
    // Une couture demande cinq points de chaque côté ; un patron vide ou rempli de zéros ne pose rien.
    {
        Stats s;
        auto takes = [&](int level, const std::string& code) { error.clear(); return ref.character({"blade", "", level, {}, {}, {}, code}, s, error); };
        const std::string five = "3200000000", four = "3100000000", none = "0000000000";
        const std::vector<std::array<std::string, 3>> seams = {{{five, five, none}, {none, five, five}, {five, none, five}}};
        for (size_t i = 0; i < seams.size(); ++i) {
            const std::string last = std::string(i, '0') + "1", why = "Il faut d’abord 5 points dans chacune des deux branches";
            expect(takes(13, seams[i][0] + seams[i][1] + seams[i][2] + last), "couture permise refusée : " + error);
            expect(!takes(12, seams[i][0] + seams[i][1] + seams[i][2] + last) && error == "Ce point s’ouvre au niveau 13", "couture trop tôt : " + error);
            for (size_t side = 0; side < 3; ++side) {
                if (seams[i][side] == none) continue;
                std::array<std::string, 3> short_of = seams[i];
                short_of[side] = four;
                expect(!takes(24, short_of[0] + short_of[1] + short_of[2] + last) && error == why, "couture avec quatre points : " + error);
            }
        }
        expect(takes(24, "") && !s.talents && takes(24, "000") && !s.talents && takes(24, "1") && s.talents, "un patron vide pose un point");
    }
    // Le souffle part du maximum de la fiche et revient plus vite ; un sol ouvert hors du tour des sols se pose aussitôt.
    {
        Stats deep = staff;
        deep.endurance_max = 130;
        Combat f(ref, 1);
        Unit& u = f.add_player(deep, 0, 0);
        expect(u.endurance == 130, "souffle de départ");
        auto woven = std::make_shared<Woven>();
        woven->stats[size_t(Stat::EnduranceRegen)] = .5;
        u.stats.talents = woven;
        u.endurance = 0;
        u.spent_at = -9;
        f.step();
        expect(near(u.endurance, r.endurance_regen * 1.5 / r.tick_hz), "retour du souffle");
        u.endurance = 100;
        Deed ground = give(Do::Zone, Whom::Self, 0, 3, 2);
        ground.effect.tick = 1;
        act(f, u, ground);
        expect(f.zones.size() == 1, "sol en attente alors que rien ne l'empêche de se poser");
    }
    // Variante, groupe et niveau grandissent une créature, et elle ne répond à la Trame qu'après le cinquième niveau.
    {
        Json fights;
        Stats s;
        expect(JsonReader::parse(tables["creature_combat"], fights), "lecture des créatures");
        for (auto& row : fights["records"].items) for (auto& v : row["variants"].items) for (int level : {1, r.answer_after, r.answer_after + 1, 24}) {
            const int more = std::max(0, level - r.answer_after);
            const double grow = 1 + r.growth * (level - 1);
            expect(ref.creature(row["id"].str(), v["id"].str(), level, 2, 3, s, error), error);
            expect(near(s.hp, row["hp"].num() * grow * v["hp_mult"].num() * 2 * (1 + r.answer_hp * more)) && near(s.power, row["power"].num() * grow * v["power_mult"].num() * 3 * (1 + r.answer_power * more)),
                   row["id"].str() + " " + v["id"].str() + " : taille au niveau " + std::to_string(level));
        }
    }
    // Le fichier et l'arbre chargé disent la même chose de chaque action.
    {
        Json file;
        size_t seen = 0;
        expect(JsonReader::parse(tables["talents"], file), "lecture des arbres");
        for (auto& row : file["records"].items) {
            const Trame::Tree& tree = *ref.trame->tree(row["class_id"].str());
            for (size_t i = 0; i < tree.nodes.size(); ++i) {
                size_t at = 0;
                for (auto& e : row["nodes"].items[i]["effects"].items) {
                    if (e["type"].str() != "on") continue;
                    const auto& on = tree.nodes[i].on[at++];
                    const auto& rows = e["do"].items;
                    bool same = on.first.size() == e["moments"].items.size() && on.second.ability == e["ability"].str() && on.second.every == e["every_s"].num() &&
                                on.second.each == int(e["each"].num(1)) && on.second.deeds.size() == rows.size();
                    for (size_t k = 0; same && k < rows.size(); ++k) {
                        const Deed& d = on.second.deeds[k];
                        same = d.ability == rows[k]["ability"].str() && d.affinity == rows[k]["affinity"].str() && d.seconds == rows[k]["seconds"].num() && d.effect.radius == rows[k]["radius_m"].num();
                    }
                    expect(same, "point mal lu : " + tree.nodes[i].id);
                    ++seen;
                }
            }
        }
        expect(seen == 61, "points qui attendent un moment : " + std::to_string(seen));
    }
    // Des règles différentes mais permises se chargent ; un mot inconnu, un changement sans place ou un arbre absent arrête tout.
    Reference other;
    for (auto& change : std::vector<std::array<std::string, 4>>{{{"talents", "\"stitch\": 3", "\"stitch\": 9", ""}, {"talents", "\"seam\": {\"level\": 13", "\"seam\": {\"level\": 1", ""},
             {"talents", "\"between\": [\"ward\", \"edge\"]", "\"between\": [\"edge\", \"ward\"]", ""}, {"talents", "\"status\": \"bleed\"", "\"status\": \"luck\"", "condition inconnue"},
             {"talents", "\"path\": \"effects.zone.radius_m\"", "\"path\": \"effects.zones.radius_m\"", "talents : ab_"}, {"talents", "\"ability\": \"ab_sword_1\"", "\"ability\": \"ab_sword_9\"", "technique absente"},
             {"talents", "\"class_id\": \"bow\"", "\"class_id\": \"flute\"", "aucun arbre pour bow"}, {"abilities", "\"on\": \"self\"", "\"on\": \"moon\"", "cible d'effet inconnue"},
             {"abilities", "\"status\": \"guard\"", "\"status\": \"luck\"", "état inconnu"}, {"talents", "\"status\": \"weaken\", \"value\": 0.1, \"duration_s\": 5, \"on\": \"hit\"", "\"status\": \"luck\", \"on\": \"hit\"", "état inconnu"},
             {"combat", "\"max\": 100,\n    \"regen_per_s\"", "\"max\": 140,\n    \"regen_per_s\"", ""}}}) {
        const std::string sound = tables[change[0]];
        const size_t at = sound.find(change[1]);
        expect(at != std::string::npos, "changement d'essai introuvable : " + change[1]);
        if (at == std::string::npos) continue;
        tables[change[0]] = std::string(sound).replace(at, change[1].size(), change[2]);
        error.clear();
        Stats s;
        const bool ok = other.load(tables, error) && other.character({"blade", "", 24, {}, {}, {}}, s, error);
        expect(!ok || s.endurance_max == (change[0] == "combat" ? 140 : 100), "souffle lu dans les règles");
        expect(ok == change[3].empty() && error.find(change[3]) != std::string::npos, "changement " + change[2] + " : " + (ok ? "accepté" : error));
        tables[change[0]] = sound;
    }
    if (failures == before) std::printf("OK points : chaque action, chaque condition et chaque couture à sa limite\n");
}

int main(int argc, char** argv) {
    if (argc != 3) { std::printf("usage : trace_test <design/data> <traces.json>\n"); return 2; }
    std::map<std::string, std::string> tables;
    for (const char* n : {"items", "abilities", "creatures", "classes", "equipment", "creature_combat", "talents", "combat"}) tables[n] = slurp(std::string(argv[1]) + "/" + n + ".json");
    Reference ref;
    std::string error;
    if (!ref.load(tables, error)) { std::printf("ECHEC %s\n", error.c_str()); return 1; }
    Json traces;
    if (!JsonReader::parse(slurp(argv[2]), traces) || traces["traces"].items.empty()) { std::printf("ECHEC lecture des traces\n"); return 1; }
    for (auto& t : traces["traces"].items) replay(ref, t, traces["tolerance"].num());
    patterns(ref, traces["patterns"]);
    refusals(ref);
    hooks(ref);
    limits(ref);
    aims(ref);
    regressions(ref);
    sewing(ref, tables);
    deeds(ref, tables);
    if (failures) { std::printf("%d échec(s)\n", failures); return 1; }
    return 0;
}
