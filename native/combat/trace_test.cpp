// Vérifie que le portage C++ rejoue les traces de la référence Python.
//   trace_test <design/data> <tests/combat/traces.json>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <functional>
#include <iterator>

#include "combat.h"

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
    return b;
}

// Événements comparés en entier ; les autres ne le sont que par leur empreinte, seconde par seconde.
static bool said_by_room(const std::string& kind) {
    static const std::set<std::string> known{"hush", "loud", "heard", "lamp", "chain", "sweep", "haven", "posts", "replay", "gather", "named", "struck",
                                             "kept", "flow", "slack", "wall", "breath", "calm", "quake", "chase", "refrain", "salute"};
    return known.count(kind) > 0;
}

static void replay(const Reference& ref, const Json& trace, double tolerance) {
    const std::string id = trace["id"].str();
    std::string error;
    Combat fight(ref, uint32_t(trace["seed"].num()), trace["arena"].num());
    if (trace["versus"].str() == "all") fight.versus = [](int, int) { return true; };
    RoomRule rule;
    if (!read_room(trace["rule"], rule, error)) return expect(false, id + " " + error);
    const auto& scale = trace["scale"].items;
    const bool walls = rule.type == RoomRule::Tide || rule.type == RoomRule::Shrink;   // en plein air, ces deux règles n'existent pas
    expect(fight.set_room(rule, scale.empty() ? 1 : scale[0].num(), scale.empty() ? 1 : scale[1].num()) == (!walls || trace["arena"].num() > 0), id + " : salle refusée ou acceptée à tort");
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
    const auto& told = trace["told"].items;
    const auto& heard = trace["heard"].items;
    size_t at = 0, line = 0;
    uint32_t mark = 2166136261u;
    double worst = 0;
    int before = failures;
    expect(!heard.empty(), id + " : aucune empreinte des événements");
    for (int n = 0; n < int(trace["seconds"].num()) * ref.rules.tick_hz && failures == before; ++n) {
        for (; at < log.size() && int(log[at].items[0].num()) == fight.tick; ++at) {
            const std::string& op = log[at].items[1].str();
            const auto& a = log[at].items[2].items;
            int uid = int(a[0].num());
            Result got{true, "ok"};
            if (op == "move") got = fight.move(uid, a[1].num(), a[2].num());
            else if (op == "dodge") got = fight.dodge(uid, a[1].num(), a[2].num());
            else if (op == "potion") got = fight.potion(uid, a.size() > 1 ? a[1].str() : std::string(), a.size() > 2 ? int(a[2].num()) : 0);
            else if (op == "salute") got = fight.salute(uid, int(a[1].num()));
            else if (op == "carry") got = fight.carry(uid, a[1].truthy());
            else {
                std::pair<double, double> p;
                bool has = a.size() > 3 && a[3].kind == Json::Array;
                if (has) p = {a[3].items[0].num(), a[3].items[1].num()};
                got = fight.cast(uid, a[1].str(), a.size() > 2 ? int(a[2].num()) : 0, has ? &p : nullptr);
            }
            const std::string reply = (got.ok ? "" : "!") + std::string(got.why), want = log[at].items.size() > 3 ? log[at].items[3].str() : "ok";
            expect(reply == want, id + " au pas " + std::to_string(fight.tick) + " : " + op + " répond « " + reply + " » au lieu de « " + want + " »");
        }
        fight.step();
        for (auto& e : fight.events) {
            if (said_by_room(e.kind)) {
                const std::string where = id + " au pas " + std::to_string(fight.tick) + " : « " + e.kind + " »";
                if (line >= told.size()) { expect(false, where + " en trop"); continue; }
                const auto& w = told[line++].items;
                expect(int(w[0].num()) == fight.tick && w[1].str() == e.kind && int(w[2].num()) == e.uid && w[3].str() == e.id && std::fabs(w[4].num() - e.amount) <= .006 && std::fabs(w[5].num() - e.absorbed) <= .006,
                       where + " au lieu de « " + w[1].str() + " », ou avec un autre détail");
            }
            if (e.kind == "burst" || e.kind == "spawn") continue;  // dits autrement par la référence
            for (char c : e.kind + ":" + std::to_string(e.uid) + ";") mark = (mark ^ uint8_t(c)) * 16777619u;
        }
        fight.events.clear();
        if (fight.tick % 20) continue;
        const size_t second = size_t(fight.tick / 20 - 1);
        expect(second < heard.size() && uint32_t(heard[second].num()) == mark, id + " à " + std::to_string(second + 1) + " s : d'autres événements");
        mark = 2166136261u;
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
    expect(line == told.size() || failures != before, id + " : la salle n'a pas tout annoncé");
    if (failures == before) std::printf("OK %s, %zu intentions, écart maximal %.5f\n", id.c_str(), log.size(), worst);
}

// Chaque créature, sous chaque apparence et à chaque âge : la même fiche que la référence, ou le même refus.
static void sheets(const Reference& ref, const Json& rows) {
    const int before = failures;
    size_t refused = 0;
    expect(!rows.items.empty(), "aucune fiche de créature à comparer");
    for (auto& row : rows.items) {
        const auto& r = row.items;
        const std::string who = r[0].str() + "/" + r[1].str() + "/" + r[5].str();
        const bool known = r[6].kind == Json::Array;
        Stats s;
        std::string error;
        const bool ok = ref.creature(r[0].str(), r[1].str(), int(r[2].num()), r[3].num(), r[4].num(), s, error, r[5].str());
        expect(ok == known, who + (known ? " refusée : " + error : " acceptée"));
        refused += !known;
        if (!ok || !known) continue;
        const auto& want = r[6].items;
        auto close = [&](const std::string& what, const std::vector<Json>& w, size_t from, const std::vector<double>& mine) {
            expect(w.size() == from + mine.size(), who + " : " + what + " incomplet");
            for (size_t i = 0; i < mine.size() && from + i < w.size(); ++i) {
                const double x = w[from + i].num();
                expect(std::fabs(mine[i] - x) <= 1e-7 * std::max(1.0, std::fabs(x)), who + " : " + what + ", valeur " + std::to_string(i) + " : " + std::to_string(mine[i]) + " au lieu de " + std::to_string(x));
            }
        };
        expect(s.key == r[0].str() && s.variant == r[1].str() && s.age == r[5].str(), who + " : identité");
        expect(s.name == want[0].str(), who + " : nom « " + s.name + " »");
        expect(s.level == int(want[1].num()), who + " : niveau " + std::to_string(s.level));
        close("corps", want[2].items, 0, {s.size, s.hp, s.power, s.speed, s.armor, s.radius, s.poise_max, s.aggro, s.leash, s.echo_ratio});
        expect(s.abilities.size() == want[3].items.size(), who + " : nombre de coups");
        for (size_t i = 0; i < s.abilities.size() && i < want[3].items.size(); ++i) {
            const Ability& a = s.abilities[i];
            expect(a.id == want[3].items[i].items[0].str(), who + " : coup " + a.id);
            close(a.id, want[3].items[i].items, 1, {a.range, a.cast, a.cooldown, a.power, a.width, a.radius});
        }
    }
    if (failures == before) std::printf("OK %zu fiches de créatures, dont %zu refus\n", rows.items.size(), refused);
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
    // Salle dont l'hôte garde les murs : rien ne se pose sans leur rayon, et personne n'est déplacé à sa place.
    {
        Json j;
        RoomRule tide, wall, run, call, bad;
        auto read = [&](const char* text, RoomRule& out) { return JsonReader::parse(text, j = Json()) && read_room(j, out, error); };
        expect(read(R"({"type":"tide","slack_s":1,"flow_s":9,"speed_mps":3,"angles_deg":[0],"brace":0.2,"edge_m":1.5,"edge_hp":0.1})", tide), error);
        expect(read(R"({"type":"shrink","feeders":["keel_crab"],"to_m":6,"rate_mps":1,"wake_s":3,"pinch_hp":0.05})", wall), error);
        expect(read(R"({"type":"chase","at":[0,0],"speed_mps":3,"radius_m":2,"player_hp":0.1,"creature_hp":0})", run), error);
        expect(read(R"({"type":"call","first_s":2,"period_s":30,"warn_s":1,"who":"other","sleep":true,"player_hp":0.1,"heal_hp":0})", call), error);
        for (const char* text : {R"({"type":"tide"})", R"({"type":"shrink","to_m":6,"rate_mps":1})", R"({"type":"tremor"})", R"({"type":"chase","at":[1]})", R"({"type":"refrain","times":1})", R"({"type":"lava"})",
                                 R"({"type":"haven","first_s":3,"period_s":5,"warn_s":1,"radius_m":2,"open":1,"holds":1,"spots":[[1]]})", R"({"type":"gather","first_s":3,"period_s":5,"warn_s":1,"radius_m":2})",
                                 R"({"type":"call","first_s":3,"period_s":1,"warn_s":2})"}) expect(!read(text, bad), std::string("règle de salle acceptée : ") + text);
        for (const RoomRule* rule : {&tide, &wall}) {
            Combat g(ref, 9);
            expect(!g.set_room(*rule) && !g.room() && g.set_room(*rule, 1, 1, 12) && g.room(), "salle sans murs connus");
            Unit& a = g.add_player(hero, 11.5, 0);
            Unit& c = g.add_creature(crab, 0, 0);
            a.driven = c.driven = true;
            a.hp = a.hp_max = 1e9;
            for (int i = 0; i < 80; ++i) g.step();
            expect(a.x == 11.5 && c.x == 0 && a.hp < a.hp_max, "une unité tenue par l'hôte est emportée, ou le mur l'épargne");
            expect(rule == &tide ? g.room()->flowing && g.room()->angle == 0 : std::fabs(g.room()->radius - 8) < 1e-6, "l'hôte ne peut pas lire l'état de la salle");
        }
        Combat g(ref, 10);
        g.set_room(run);
        int a = g.add_player(hero, 9, 0).uid, b = g.add_player(hero, 9, 3).uid;
        g.dodge(a, 1, 0);
        expect(g.room()->runner == a, "la coulée ne suit personne");
        g.withdraw(a);
        for (int i = 0; i < 400 && !g.release(a); ++i) g.step();
        expect(!g.room()->runner, "la coulée suit une place rendue");
        Combat h(ref, 11);
        h.set_room(call);
        a = h.add_player(hero, 0, 0).uid;
        b = h.add_player(hero, 3, 0).uid;
        while (h.now() < 1.2) h.step();
        expect(h.room()->named == a && h.find(a)->has(St::Stun), "personne n'est nommé");
        h.withdraw(a);
        expect(!h.release(a), "la place d'une personne nommée est rendue trop tôt");
        while (h.now() < 2.1) h.step();
        expect(!h.room()->named && h.find(b)->hp == h.find(b)->hp_max, "le nom d'une personne partie frappe quelqu'un");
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
    // Un rang rend plus fort ce qui frappe, et plus fréquent ce qui ne frappe pas.
    auto find = [&](const char* id) { for (auto& a : s.abilities) if (a.id == id) return a; return Ability(); };
    takes(20, {}, {});
    const Ability cut = find("ab_sword_1"), guard = find("ab_sword_3");
    takes(20, {{"ab_sword_1", 5}, {"ab_sword_3", 5}}, {});
    expect(std::abs(find("ab_sword_1").power - cut.power * 1.24) < 1e-9 && find("ab_sword_1").cooldown == cut.cooldown, "rang d'une technique qui frappe");
    expect(guard.cooldown > 0 && std::abs(find("ab_sword_3").cooldown - guard.cooldown / 1.24) < 1e-9, "rang d'une technique sans dégâts");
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

// Règles de salle, une par une : ce que les combats enregistrés ne montrent pas, ou ne montrent que par hasard.
static void rooms(const Reference& ref) {
    const int before = failures;
    std::string error;
    Stats blade, staff, bell, crab, guard, boss;
    expect(ref.character({"blade", "", 20, {}, {}, {}}, blade, error) && ref.character({"staff", "", 20, {}, {}, {}}, staff, error) &&
           ref.character({"necromancer", "", 20, {}, {}, {}}, bell, error) && ref.creature("keel_crab", "base", 0, 1, 1, crab, error) &&
           ref.creature("ash_guard", "base", 0, 1, 1, guard, error) && ref.creature("plate_breaker", "base", 0, 1, 1, boss, error), error);
    for (Stats* s : {&crab, &guard, &boss}) { s->speed = 0; s->abilities.clear(); s->hp = 1e6; }
    auto rule = [&](const char* text) {
        Json j;
        RoomRule out;
        expect(JsonReader::parse(text, j) && read_room(j, out, error), std::string("règle illisible : ") + text);
        return out;
    };
    using Seen = std::map<std::string, int>;
    // Avance, puis rend le compte des événements. `each` agit avant chaque pas.
    auto run = [](Combat& f, double seconds, const std::function<void()>& each = {}) {
        Seen seen;
        f.events.clear();
        for (double end = f.now() + seconds - 1e-6; f.now() < end;) {
            if (each) each();
            f.step();
        }
        for (auto& e : f.events) ++seen[e.kind + (e.kind == "lamp" ? " " + e.id : e.kind == "damage" ? " " + e.id + " " + std::to_string(e.uid) : "")];
        f.events.clear();
        return seen;
    };

    // Une salle sans règle rend la précédente.
    {
        Combat f(ref, 1, 12);
        expect(f.set_room(rule(R"({"type":"shrink","feeders":["ash_guard"],"to_m":6,"rate_mps":0.5,"wake_s":1,"pinch_hp":0.05})")) && f.room(), "règle refusée");
        expect(f.set_room(RoomRule()) && !f.room(), "l'ancienne règle reste");
    }
    // Les murs : ils avancent tant qu'on écrit, tiennent si l'on frappe, se rouvrent deux fois plus vite, jamais plus loin que la salle.
    {
        Combat f(ref, 1, 12);
        f.set_room(rule(R"({"type":"shrink","feeders":["ash_guard"],"to_m":9,"rate_mps":0.5,"wake_s":1,"pinch_hp":0.05})"));
        const int p = f.add_player(blade, 0, 0).uid, w = f.add_creature(guard, 4, 0).uid;
        f.add_creature(crab, -4, 0);
        auto radius = [&] { return f.room()->radius; };
        run(f, 4);
        expect(std::fabs(radius() - 10) < .06 && f.room()->wall == "closing", "les murs n'avancent pas comme prévu : " + std::to_string(radius()));
        run(f, 4);
        expect(radius() == 9, "les murs dépassent leur limite");
        run(f, 2, [&] { f.find(w)->hurt_at = f.now(); });
        expect(radius() == 9 && f.room()->wall == "held", "les murs avancent pendant qu'on frappe");
        f.find(w)->alive = false;
        run(f, 1);
        expect(std::fabs(radius() - 10) < .06 && f.room()->wall == "open", "les murs ne se rouvrent pas : " + std::to_string(radius()));
        run(f, 5);
        expect(radius() == 12 && f.find(p)->hp == f.find(p)->hp_max, "les murs se rouvrent trop loin");
    }
    // Se rejoindre n'a pas de sens pour une personne entrée seule, même entourée de bêtes.
    for (bool two : {false, true}) {
        Combat f(ref, 1);
        f.set_room(rule(R"({"type":"gather","first_s":2,"period_s":4,"warn_s":1,"radius_m":3,"modes":["near"],"player_hp":0.1})"));
        f.add_player(blade, 0, 0);
        f.add_creature(crab, 20, 0);
        if (two) f.add_player(blade, 9, 0);
        Seen seen = run(f, 3);
        expect(seen["gather"] == two && seen["struck"] == two, two ? "deux personnes ne sont pas appelées à se rejoindre" : "une personne seule est appelée à rejoindre quelqu'un");
    }
    // Un nom : saluer quelqu'un d'autre est poli, répondre une fois suffit, et qui s'endort lâche son geste sans le payer.
    {
        Combat f(ref, 1);
        f.set_room(rule(R"({"type":"call","first_s":2,"period_s":30,"warn_s":1.5,"who":"other","sleep":true,"player_hp":0.1,"heal_hp":0.1})"));
        const int a = f.add_player(staff, 0, 0).uid, b = f.add_player(blade, 2, 0).uid, c = f.add_player(blade, 0, 2).uid;
        f.add_creature(crab, 8, 0);
        auto word = [&](int who, int whom) { f.find(who)->cooldowns.erase("salute"); f.find(who)->busy_until = 0; return std::string(f.salute(who, whom).why); };
        expect(word(b, c) == "none", "un salut répond avant tout appel");
        run(f, .45);
        f.find(a)->gauge = 5;
        f.find(a)->busy_until = 0;
        expect(f.cast(a, "ab_staff_6", 0, nullptr).ok || f.cast(a, "ab_staff_1", 4).ok, "geste refusé");
        f.find(a)->action.end = 99;
        const std::string spell = f.find(a)->action.ability->id;
        f.find(a)->cooldowns.erase(spell);
        run(f, .1);
        expect(f.room()->named == a && f.find(a)->has(St::Stun) && !f.find(a)->acting && !f.find(a)->cooldowns.count(spell), "qui s'endort garde son geste, ou le paie");
        f.find(a)->hp = 1;
        expect(word(b, c) == "none" && word(a, b) != "answered" && f.find(a)->has(St::Stun), "un salut à quelqu'un d'autre réveille la personne nommée");
        expect(word(b, a) == "answered" && !f.find(a)->has(St::Stun) && f.find(a)->hp > 1, "le bon salut ne réveille pas");
        const double hp = f.find(a)->hp;
        expect(word(c, a) == "none" && f.find(a)->hp == hp, "on soigne deux fois la même personne nommée");
        Seen seen = run(f, 2);
        expect(!seen["struck"] && !f.room()->named, "le lieu frappe malgré la réponse");
        expect(word(b, a) == "none", "on répond à un nom qui n'est plus appelé");
    }
    // Le lieu qui respire : une secousse par respiration, et une autre à la suivante. Les coups d'un écho ne comptent pas.
    {
        Combat f(ref, 1);
        f.set_room(rule(R"({"type":"tremor","calm_s":1,"breath_s":4,"blows":2,"player_hp":0.01})"));
        const int p = f.add_player(blade, 0, 0).uid, c = f.add_creature(crab, 1.5, 0).uid;
        auto hit = [&] { f.cast(p, "ab_sword_1", c); };
        expect(run(f, 5, hit)["quake"] == 1 && run(f, 5, hit)["quake"] == 1, "pas une secousse à chaque respiration");
        Combat g(ref, 1);
        g.set_room(rule(R"({"type":"tremor","calm_s":0.1,"breath_s":60,"blows":1,"player_hp":0.01})"));
        const int n = g.add_player(bell, 0, 0).uid, t = g.add_creature(crab, 5, 0).uid;
        int bites = 0;
        for (int i = 0; i < 600 && !g.room()->deep; ++i) g.step();
        g.find(n)->gauge = 5;
        for (int i = 0; i < 1200 && !std::any_of(g.units.begin(), g.units.end(), [](auto& u) { return u->role == Role::Summon; }); ++i) {
            g.find(n)->gauge = 5;
            g.cast(n, "ab_bell_3", t);
            g.step();
        }
        g.events.clear();
        const int blows = g.room()->blows;
        for (int i = 0; i < 200; ++i) g.step();
        for (auto& e : g.events) bites += e.kind == "damage" && e.by != n && e.by != 0 && e.uid == t;
        expect(bites > 1 && g.room()->blows == blows, "les coups d'un écho comptent dans la respiration, ou il n'a pas frappé : " + std::to_string(bites));
    }
    // La coulée brûle les personnes et les bêtes debout ; ni les boss, ni les corps, ni les échos. Et elle ne devient pas une cible.
    {
        Combat f(ref, 1);
        f.set_room(rule(R"({"type":"chase","at":[0,0],"speed_mps":1,"radius_m":6,"player_hp":0.02,"creature_hp":0.02})"));
        f.add_player(blade, 2, 0);
        const int c = f.add_creature(crab, 0, 2).uid;
        f.add_creature(boss, 0, -3);
        f.add_creature(crab, -2, 0).alive = false;
        Unit& echo = f.add_creature(crab, -2, 2);
        echo.role = Role::Summon;
        echo.team = 0;
        Seen seen = run(f, 2);
        expect(seen["damage room 1"] == 4 && seen["damage room 2"] == 4, "la coulée ne brûle pas deux fois par seconde");
        expect(!seen["damage room 3"] && !seen["damage room 4"] && !seen["damage room 5"], "la coulée brûle un boss, un corps ou un écho");
        expect(!f.find(c)->threat.count(0), "une bête en veut au lieu");
    }
    // La chaîne non plus ne devient pas une cible.
    {
        Combat f(ref, 1);
        f.set_room(rule(R"({"type":"sweep","first_s":2,"period_s":9,"warn_s":1,"width_m":4,"angles_deg":[0],"player_hp":0.1,"creature_hp":0.1,"boss_poise":5})"));
        f.add_player(blade, 2, 9);
        const int c = f.add_creature(crab, 2, 0).uid;
        expect(run(f, 2.2)["damage room 2"] == 1 && !f.find(c)->threat.count(0), "la chaîne ne fauche pas, ou une bête lui en veut");
    }
    // La lampe : qui la tient soigne et protège, ne frappe pas, la lâche s'il est étourdi, et elle finit par s'éteindre.
    {
        Combat f(ref, 1);
        f.set_room(rule(R"({"type":"lamp","at":[0,0],"reach_m":3,"calm_m":8,"wake_s":2.5,"soften":0.5,"burn_s":4})"));
        const int a = f.add_player(staff, 0, 0).uid, b = f.add_player(blade, 2, 0).uid, c = f.add_creature(crab, 5, 0).uid;
        expect(f.carry(a, true).ok && f.room()->carrier == a, "lampe refusée");
        auto why = [&](const std::string& id, int target) {
            f.find(a)->gauge = 5;
            f.find(a)->cooldowns.clear();
            f.find(a)->busy_until = 0;
            f.find(a)->acting = f.find(a)->dashing = false;
            f.find(a)->endurance = 1000;
            return std::string(f.cast(a, id, target).why);
        };
        int mine = 0, others = 0;
        for (auto& ab : f.find(a)->stats.abilities) {
            const bool gentle = ab.shape == Shape::Ally || ab.shape == Shape::AlliesAround || ab.shape == Shape::Self;
            (gentle ? mine : others)++;
            f.find(a)->intents = 0;
            expect((why(ab.id, gentle ? b : c) == "mains prises") != gentle, ab.id + (gentle ? " refusée" : " permise") + " lampe en main");
        }
        expect(mine > 1 && others > 1, "le bâton n'a pas les deux sortes de techniques");
        f.find(a)->acting = f.find(a)->dashing = false;
        f.find(b)->intents = 0;
        expect(std::string(f.cast(b, "ab_sword_1", c).why) != "mains prises", "les mains prises de quelqu'un d'autre");
        run(f, 1);
        f.find(a)->statuses.push_back({St::Stun, 1, f.now() + .5, c, f.now(), 0});
        Seen seen = run(f, 1);
        expect(seen["lamp dropped"] == 1 && !f.room()->carrier, "un étourdi garde la lampe");
        f.find(a)->busy_until = 0;
        expect(std::fabs(f.room()->left - 3) < .06 && f.carry(b, true).ok, "la lampe brûle seule, ou ne se reprend pas");
        seen = run(f, 4);
        expect(seen["lamp out"] == 1 && !f.room()->carrier && f.room()->left == 0 && std::string(f.carry(a, true).why) == "éteinte", "la lampe ne s'éteint pas");
    }
    // Le silence : être projeté n'est pas marcher.
    for (bool shoved : {false, true}) {
        Combat f(ref, 1);
        f.set_room(rule(R"({"type":"hush","loud_s":1,"quiet_s":4,"grace_s":0.5,"steps_m":2,"calls":{"creature_id":"ash_guard","max":0,"at":[9,0]}})"));
        const int p = f.add_player(blade, 0, 0).uid;
        f.add_creature(crab, 30, 0);
        run(f, 2);
        Seen seen = run(f, .5, [&] {
            if (shoved) f.find(p)->shoved_until = f.now() + 1;
            f.find(p)->x += .5;
        });
        expect(seen["heard"] == !shoved, shoved ? "être projeté s'entend" : "marcher dans le silence ne s'entend pas");
    }
    // Ce que l'hôte affiche s'efface une fois l'heure passée.
    for (const char* text : {R"({"type":"haven","first_s":3,"period_s":9,"warn_s":1,"radius_m":2,"open":1,"holds":1,"spots":[[0,0]],"player_hp":0})",
                             R"({"type":"posts","first_s":3,"period_s":9,"warn_s":1,"radius_m":2,"spots":[[0,0]],"player_hp":0,"boss_poise":1})",
                             R"({"type":"replay","first_s":3,"period_s":9,"warn_s":1,"radius_m":2,"ago_s":1,"player_hp":0})"}) {
        Combat f(ref, 1);
        f.set_room(rule(text));
        f.add_player(blade, 0, 0);
        f.add_creature(crab, 20, 0);
        run(f, 2.5);
        expect(f.room()->marks.size() == 1, std::string("rien à afficher pendant l'annonce : ") + text);
        run(f, 1);
        expect(f.room()->marks.empty() && f.room()->seen.size() < 6, std::string("l'annonce reste affichée, ou la mémoire grossit : ") + text);
    }
    if (failures == before) std::printf("OK règles de salle, une par une\n");
}

int main(int argc, char** argv) {
    if (argc != 3) { std::printf("usage : trace_test <design/data> <traces.json>\n"); return 2; }
    std::map<std::string, std::string> tables;
    for (const char* n : {"items", "abilities", "creatures", "classes", "equipment", "creature_combat", "combat"}) tables[n] = slurp(std::string(argv[1]) + "/" + n + ".json");
    Reference ref;
    std::string error;
    if (!ref.load(tables, error)) { std::printf("ECHEC %s\n", error.c_str()); return 1; }
    Json traces;
    if (!JsonReader::parse(slurp(argv[2]), traces) || traces["traces"].items.empty()) { std::printf("ECHEC lecture des traces\n"); return 1; }
    for (auto& t : traces["traces"].items) replay(ref, t, traces["tolerance"].num());
    sheets(ref, traces["sheets"]);
    refusals(ref);
    hooks(ref);
    limits(ref);
    aims(ref);
    regressions(ref);
    rooms(ref);
    if (failures) { std::printf("%d échec(s)\n", failures); return 1; }
    return 0;
}
