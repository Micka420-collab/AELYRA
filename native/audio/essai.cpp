// Les preuves du chef d'orchestre : des heures de jeu simulées, chaque promesse vérifiée battement par battement.
//   essai DONNEES verifier     toutes les preuves ; rend 1 si l'une tombe
//   essai DONNEES empreinte    six heures de jeu résumées en un nombre, le même pour tous les compilateurs
//   essai DONNEES vitesse      le coût d'un battement
//   essai DONNEES jouer FICHIER   joue un scénario et écrit la feuille du chef, battement par battement, pour l'écouter
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <new>
#include <string>

#include "../life/clock.h"
#include "chef.h"

// Compte la mémoire demandée : aucune pendant le jeu.
static long long g_asked = 0;
void* operator new(std::size_t n) { ++g_asked; void* p = std::malloc(n ? n : 1); if (!p) std::abort(); return p; }
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }

using namespace aelyra;
using namespace aelyra::audio;
using world::dabs;
using world::dmax;
using world::dmin;

namespace {

constexpr double kNan = std::numeric_limits<double>::quiet_NaN(), kInf = std::numeric_limits<double>::infinity();
constexpr double kBeat = 1.0 / 30;             // trente battements par seconde

int g_checks = 0, g_failed = 0;
const char* g_about = "";
void check(bool ok, const char* what, double value = 0) {
    ++g_checks;
    if (!ok && ++g_failed <= 40) std::printf("RATÉ : %s, %s (%.6f)\n", g_about, what, value);
}

bool slurp(const std::string& path, Json& out) {
    std::string text;
    FILE* f = std::fopen(path.c_str(), "rb");
    if (!f) { std::printf("%s ne s'ouvre pas\n", path.c_str()); return false; }
    char buffer[65536];
    for (size_t n; (n = std::fread(buffer, 1, sizeof buffer, f)) > 0;) text.append(buffer, n);
    std::fclose(f);
    if (!JsonReader::parse(text, out)) { std::printf("%s n'est pas du JSON\n", path.c_str()); return false; }
    return true;
}

struct Data {
    Json pieces, rules;
    world::Ronde ronde;
    bool load(const std::string& root) {
        Json ronde_table, zones;
        if (!slurp(root + "/audio/musiques.json", pieces) || !slurp(root + "/audio/chef.json", rules) || !slurp(root + "/data/world/ronde.json", ronde_table) || !slurp(root + "/data/zones.json", zones)) return false;
        if (!ronde.load(ronde_table, zones)) { std::printf("%s\n", ronde.error.c_str()); return false; }
        return true;
    }
};

double hour_at(double now) { return double(life::clock_of(life::Ms(now * 1000))) / double(life::kHour); }

// Un joueur et son chef. Chaque battement passe par les mêmes contrôles, quel que soit l'essai.
struct Player {
    const Data& data;
    Director chef;
    Situation s;
    Score before;
    double both = 0, twice = 0;                // depuis quand deux musiques, ou deux gestes, sonnent ensemble
    bool fixed_hour = false;
    double ticked = 0;
    double beat = kBeat;                       // les longues parties battent dix fois par seconde

    Player(const Data& d, double now, const char* zone = nullptr) : data(d) {
        if (!chef.load(d.pieces, d.rules, &d.ronde)) { check(false, chef.error.c_str()); std::exit(1); }
        s.now = now;
        s.level = 10;
        if (zone) s.place = chef.place(zone);
    }
    const Piece& piece(const Voice& v) const { return chef.pieces()[size_t(v.piece)]; }
    double gain(int deck, const char* layer) const {
        const Voice& v = chef.score().decks[deck];
        const int l = v.piece < 0 ? -1 : piece(v).layer(layer);
        return l < 0 ? 0 : double(v.gain[l]);
    }
    double loud(int deck) const {
        const Voice& v = chef.score().decks[deck];
        double top = 0;
        if (v.piece >= 0 && s.now >= v.from) for (float g : v.gain) top = dmax(top, double(g));
        return top;
    }
    double loud() const { double top = 0; for (int d = 0; d < kDecks; ++d) top = dmax(top, loud(d)); return top; }

    const Score& step(double dt = 0) {
        if (dt <= 0) dt = beat;
        before = chef.score();
        const bool jumped = dabs(s.now - ticked) > 1;
        ticked = s.now += dt;
        if (!fixed_hour) s.hour = hour_at(s.now);
        const Score& score = chef.tick(s);
        for (int d = 0; d < kDecks; ++d) {
            const Voice& v = score.decks[d];
            check(v.piece >= -1 && v.piece < int(chef.pieces().size()), "une pièce qui n'existe pas", v.piece);
            for (int l = 0; l < kLayers; ++l) {
                const double g = double(v.gain[l]);
                check(g >= 0 && g <= 1, "gain hors de 0 à 1", g);
                if (v.piece < 0 || l >= int(piece(v).layers.size())) check(v.piece >= 0 || g == 0, "une platine vide qui sonne", g);
                if (d == kPlace && s.stage == Stage::World && v.serial == before.decks[d].serial && !jumped && s.now < v.until)
                    check(dabs(g - double(before.decks[d].gain[l])) <= 4 * dt + 0.02, "le calme saute", g - double(before.decks[d].gain[l]));
            }
        }
        both = loud(kPlace) > 0.35 && loud(kFight) > 0.35 ? both + dt : 0;
        twice = loud(kGestureA) > 0.35 && loud(kGestureB) > 0.35 ? twice + dt : 0;
        check(both < 2, "le calme et le combat jouent ensemble", both);
        check(twice < 1.2, "deux gestes jouent ensemble", twice);
        return score;
    }
    template <typename F> void run(double seconds, F each) { for (double end = s.now + seconds; s.now < end;) { step(); each(); } }
    void run(double seconds) { run(seconds, [] {}); }
    void foe(double distance, bool fighting, int level = 10, Rank rank = Rank::Common) { s.foes[s.foes_seen++] = {distance, level, rank, fighting}; }
};

double off_line(double t, double origin, double unit) { const double u = (t - origin) / unit; return dabs(u - std::floor(u + 0.5)) * unit; }

// Le pied qui tombe à `at` est-il un vrai pied ? Juste avant il est en l'air, juste après il est posé.
double landing_error(const world::Ronde& r, int walker, double at) {
    std::vector<world::Foot> feet;
    r.feet(walker, at - 1, feet);
    double best = 1e9;
    for (auto& f : feet) if (!f.down) best = dmin(best, dabs(f.lands - 1));
    return best;
}

constexpr double kStart = 1798848000;           // un 1er janvier, le début d'une nuit du monde réel

void feet(const Data& d) {
    g_about = "les pas";
    const Steps steps(d.ronde);
    world::Rng rng(7);
    int near_ones = 0, halts = 0, firsts = 0;
    for (int i = 0; i < 1500; ++i) {
        const double x = rng.range(-7000, 7000), y = rng.range(-7000, 7000), from = kStart + rng.range(0, 86400), to = from + 80;
        const Step a = steps.closest(x, y, from, to, 2400), b = steps.halt(x, y, from, to, 3000), c = steps.first(x, y, from, to, 4200);
        for (const Step& s : {a, b, c}) if (s.ever) check(landing_error(d.ronde, s.walker, s.at) < 1e-3, "ce n'est pas un vrai pied", landing_error(d.ronde, s.walker, s.at));
        if (a.ever) {
            ++near_ones;
            // Un balayage fin trouve la même distance, à six mètres près.
            double near = 1e18;
            for (double t = from; t <= to; t += 0.5) near = dmin(near, world::hypot2(d.ronde.pose(a.walker, t).p.x - x, d.ronde.pose(a.walker, t).p.y - y));
            check(a.distance - near < 6, "pas au plus près", a.distance - near);
        }
        if (b.ever) { ++halts; check(d.ronde.pose(b.walker, b.at + 60).halted, "ce Titan ne s'arrête pas"); }
        if (c.ever) {
            ++firsts;
            bool earlier = false;
            std::vector<world::Foot> f;
            for (int w = 0; w < int(d.ronde.walkers.size()); ++w) {
                const auto p = d.ronde.pose(w, c.at - 0.5).p;
                if (world::hypot2(p.x - x, p.y - y) > 3800) continue;
                for (double t = from; t < c.at - 2; t += 1) { d.ronde.feet(w, t, f); for (auto& q : f) earlier = earlier || (!q.down && t + q.lands < c.at - 0.01 && t + q.lands >= from + 0.01); }
            }
            check(!earlier, "un pied est tombé avant le premier");
        }
    }
    check(near_ones > 15 && halts > 15 && firsts > 300, "trop peu de pas essayés", near_ones);
}

void calm(const Data& d) {
    g_about = "le calme";
    // Deux joueurs arrivés à des heures différentes n'entendent jamais deux mesures différentes, et finissent par entendre la même chose.
    for (const char* zone : {"amber_paths", "orea_quay", "orea_underways"}) {
        Player a(d, kStart, zone), b(d, kStart + 777, zone);
        a.s.indoors = b.s.indoors = true;          // à l'intérieur : aucun Titan ne vient interrompre
        const double round = a.chef.pieces()[size_t(a.chef.piece(std::string(zone) == "amber_paths" ? "sentiers_ambre_calme" : std::string(zone) == "orea_quay" ? "orea_quai_calme" : "dessous_orea_calme"))].length;
        a.run(777);
        double same = 0, apart = 0;
        a.beat = b.beat = 0.1;
        for (double end = a.s.now + 6 * round; a.s.now < end;) {
            a.step(); b.step();
            const Voice &va = a.chef.score().decks[kPlace], &vb = b.chef.score().decks[kPlace];
            if (va.piece < 0 || vb.piece < 0) continue;
            check(off_line(va.origin, vb.origin, round) < 1e-5, "deux mesures différentes côte à côte", off_line(va.origin, vb.origin, round));
            if (a.s.now > end - 3 * round) for (int l = 0; l < kLayers; ++l) apart = dmax(apart, dabs(double(va.gain[l] - vb.gain[l])));
            same += a.beat;
        }
        check(same > round && apart < 0.02, "deux voisins n'entendent pas la même chose", apart);
    }
    // Six heures au même endroit : la musique laisse la place, et de plus en plus.
    Player p(d, kStart, "orea_quay");
    p.s.indoors = true;
    p.beat = 0.1;
    double heard = 0, silence = 0, longest = 0, shortest = 1e9, first_hour = 0, started = -1;
    int silences = 0;
    for (double end = p.s.now + 6 * 3600; p.s.now < end;) {
        p.step();
        if (p.loud() > 0.02) {
            if (started < 0) started = p.s.now - kStart;
            if (silence > 5) { ++silences; longest = dmax(longest, silence); shortest = dmin(shortest, silence); }
            silence = 0;
            heard += p.beat;
            if (p.s.now < kStart + 3600) first_hour += p.beat;
        } else silence += p.beat;
    }
    check(started < 8, "l'arrivée dans un lieu reste muette", started);
    check(shortest > 60, "un silence trop court", shortest);
    check(longest < 450, "un silence trop long", longest);
    check(heard < 0.5 * 6 * 3600 && heard > 0.25 * 6 * 3600, "la part de musique", heard / 6 / 3600);
    std::printf("    six heures au quai : musique %.0f %% du temps, %.0f %% la première heure ; %d silences, de %.0f à %.0f s\n", heard / 216, first_hour / 36, silences, shortest, longest);
}

void night(const Data& d) {
    g_about = "la nuit";
    Player p(d, kStart, "orea_quay");
    p.s.indoors = true;
    p.beat = 0.1;
    double by_night = 0, by_day = 0;
    for (double end = p.s.now + 3 * 1440; p.s.now < end;) {
        p.step();
        const double stir = dmax(p.gain(kPlace, "vie"), p.gain(kPlace, "chant")), dark = p.gain(kPlace, "nuit"), h = p.s.hour;
        if (h >= 21 || h < 5) { check(stir < 1e-3, "le violon du jour joue la nuit", stir); by_night = dmax(by_night, dark); }
        else if (h > 5.5 && h < 20.5) { check(dark < 1e-3, "la voix de la nuit chante le jour", dark); by_day = dmax(by_day, stir); }
        else check(stir * stir + dark * dark < 1.15, "le fondu de la nuit gonfle", stir * stir + dark * dark);
    }
    check(by_night > 0.5 && by_day > 0.5, "une des deux couleurs ne joue jamais", dmin(by_night, by_day));
}

void danger(const Data& d) {
    g_about = "le danger";
    Player p(d, kStart, "orea_quay");
    p.s.indoors = true;
    p.run(150);
    check(p.gain(kPlace, "ombre") == 0, "une ombre sans ennemi", p.gain(kPlace, "ombre"));
    p.foe(60, false);
    p.run(5);
    check(p.gain(kPlace, "ombre") == 0, "une bête lointaine fait déjà peur", p.gain(kPlace, "ombre"));
    p.s.foes[0].distance = 10;
    p.run(1.8);
    check(p.gain(kPlace, "ombre") > 0.55, "l'ombre tarde", p.gain(kPlace, "ombre"));       // à l'intérieur, tout est à 0,6
    p.s.foes[0].level = 4;
    p.run(6.5);
    check(p.gain(kPlace, "ombre") < 1e-3, "une bête bien plus faible fait encore peur", p.gain(kPlace, "ombre"));
}

// Un jour entier à un endroit : chaque passage tombe avec un vrai pied, dans le silence, et jamais deux dans l'heure.
void titans(const Data& d) {
    g_about = "les Titans";
    struct Spot { const char* name; const char* zone; double x, y; };
    for (const Spot& spot : {Spot{"au quai", "orea_quay", 1035, 330}, Spot{"aux Sentiers", "amber_paths", 110, 330}, Spot{"aux Sentiers, au nord", "amber_paths", 600, -560}}) {
        Player p(d, kStart, spot.zone);
        p.s.x = d.ronde.orea.x + spot.x;
        p.s.y = d.ronde.orea.y + spot.y;
        p.beat = 0.1;
        int near_ones = 0, far_ones = 0;
        double last = -1e9, met = -1e9, reach = 1e18, born = -1e9;
        unsigned serial = 0, air = 0;
        for (double end = p.s.now + 24 * 3600; p.s.now < end;) {
            const Director::Plan plan = p.chef.plan();
            p.step();
            const Voice& calm = p.chef.score().decks[kPlace];
            if (calm.piece >= 0 && calm.serial != air) { air = calm.serial; born = calm.from; }
            for (int deck : {kGestureA, kGestureB}) {
                const Voice& v = p.chef.score().decks[deck];
                if (v.piece < 0 || v.serial <= serial) continue;
                serial = v.serial;
                check(p.piece(v).genre == "passage", "un geste imprévu");
                check(plan.step.ever && dabs(p.chef.score().mark - plan.step.at) < 1e-6, "le pied écrit n'est pas le pied prévu", p.chef.score().mark - plan.step.at);
                check(landing_error(d.ronde, plan.step.walker, p.chef.score().mark) < 1e-3, "aucun pied de Titan ne tombe là", landing_error(d.ronde, plan.step.walker, p.chef.score().mark));
                check(v.from > p.s.now, "le passage part en retard", v.from - p.s.now);
                check(v.from - born > 45, "un calme à peine commencé se tait pour le Titan", v.from - born);
                check(v.from - last > (plan.far ? 3550 : 850) || last < 0, "deux passages trop rapprochés", v.from - last);
                last = v.from;
                if (plan.far) { ++far_ones; continue; }
                check(v.from - met > 3550, "deux Titans tout près dans l'heure", v.from - met);
                met = v.from;
                ++near_ones;
                reach = dmin(reach, plan.step.distance);
            }
            const double since = p.s.now - last;
            if (since > -1.5 && since < 60) check(p.loud(kPlace) < 0.02, "le calme joue sous le passage", p.loud(kPlace));
        }
        check(near_ones >= 11, "trop peu de passages", near_ones);
        std::printf("    vingt-quatre heures, %s : %d passages tout près (au mieux %.0f m), %d au loin\n", spot.name, near_ones, reach, far_ones);
    }
}

void fights(const Data& d) {
    g_about = "le combat";
    world::Rng rng(11);
    double slowest = 0;
    for (int i = 0; i < 60; ++i) {
        Player p(d, kStart + rng.range(0, 7200), i % 2 ? "orea_quay" : "amber_paths");
        p.s.indoors = true;
        p.run(20 + rng.range(0, 200));
        const bool music = p.loud(kPlace) > 0.06;
        const Voice under = p.chef.score().decks[kPlace];
        const double met = p.s.now;
        const int foes = 1 + int(rng.below(5));
        for (int f = 0; f < foes; ++f) p.foe(4, true);
        p.step();
        const Voice v = p.chef.score().decks[kFight];
        check(v.piece >= 0 && v.from - met <= 1.3 && v.from > met, "le combat entre trop tard", v.from - met);
        slowest = dmax(slowest, v.from - met);
        const Piece& c = p.piece(v);
        check(off_line(v.from, v.origin, c.bar) < 1e-5, "la boucle est prise au milieu d'une mesure", off_line(v.from, v.origin, c.bar));
        if (music && v.from - met < 1.2 && dabs(v.from - met - kBeat - 0.25) > 1e-6) check(off_line(v.from, under.origin, p.piece(under).beat) < 1e-5, "le combat n'entre pas sur le temps", off_line(v.from, under.origin, p.piece(under).beat));
        p.run(6);
        check(p.gain(kFight, "pouls") > 0.95, "le pouls manque", p.gain(kFight, "pouls"));
        check((p.gain(kFight, "combat") > 0.9) == (foes >= 2), "la couche du combat", foes);
        check((p.gain(kFight, "chant") > 0.9) == (foes >= 4), "le chant du combat", foes);
        check(p.loud(kPlace) < 0.01, "le calme joue encore", p.loud(kPlace));
        check(p.gain(kFight, "peril") < 0.01, "un péril sans blessure", p.gain(kFight, "peril"));
        p.s.life = 0.3;
        p.run(1);
        check(p.gain(kFight, "peril") > 0.9, "le péril tarde", p.gain(kFight, "peril"));
        p.s.life = 1;
        p.s.foes_seen = 0;
        double out = 0;
        while (p.loud(kFight) > 0.01 && out < 20) { p.step(); out += kBeat; }
        check(out > 4 && out < 9.5, "la sortie du combat", out);
        const double left = p.s.now;
        p.run(18, [&] { check(p.loud() < 0.02, "pas de silence après le combat", p.loud()); });
        (void)left;
    }
    // Un ennemi qui va et vient ne fait pas bégayer la musique.
    Player p(d, kStart, "amber_paths");
    p.s.indoors = true;
    p.run(30);
    unsigned launches = 0, serial = p.chef.score().decks[kFight].serial;
    for (int i = 0; i < 120; ++i) {
        p.s.foes_seen = 0;
        if (rng.u() < 0.5) p.foe(4, true);
        p.run(rng.range(0.3, 3));
        if (p.chef.score().decks[kFight].serial != serial) { ++launches; serial = p.chef.score().decks[kFight].serial; }
    }
    check(launches <= 3, "la musique de combat bégaie", launches);
    // Le même combat reprend à l'instant où sa platine, muette depuis dix secondes, allait être rendue : la musique est toujours là.
    Player quiet(d, kStart, "amber_paths");
    quiet.s.indoors = true;
    quiet.run(10);
    quiet.foe(3, true);
    quiet.run(6);
    quiet.s.foes_seen = 0;
    while (quiet.loud(kFight) > 1e-4) quiet.step();
    const double silent = quiet.s.now;
    for (double late = 9.9; late < 10.1; late += 0.0007)
        for (double last : {1e-5, 1e-4, 1e-3, 0.015, 1.0 / 30, 0.1}) {
            Player q = quiet;
            const double target = silent + late - last;
            while (q.s.now + kBeat < target) q.step();
            q.step(dmax(target - q.s.now, 1e-6));
            q.foe(3, true);
            q.step(last);
            check(q.chef.score().decks[kFight].piece >= 0, "le combat reprend sans sa musique", late);
            q.run(1.6);
            check(q.gain(kFight, "pouls") > 0.95, "le pouls n'est pas revenu", q.gain(kFight, "pouls"));
        }
    std::printf("    soixante combats : entrée au plus tard %.2f s après le premier coup\n", slowest);
}

void guards(const Data& d) {
    g_about = "le gardien";
    for (int team : {0, 3}) {
        Player p(d, kStart + 1000, "orea_underways");
        p.s.dungeon = p.chef.dungeon("dg_underways");
        p.step();
        check(p.loud() == 0 && p.chef.score().mark - p.s.now > 1.9 && p.chef.score().mark - p.s.now < 2.1, "le titre du donjon", p.chef.score().mark - p.s.now);
        p.run(40);
        p.s.allies = team;
        p.foe(5, true);
        p.run(10);
        p.s.foes_seen = 0;
        p.s.guard.ward = p.chef.ward("red_helm");
        p.s.guard.phases = 2;
        p.s.guard.fighting = true;
        p.step();
        const double rise = p.s.now + 0.05;
        p.run(8);
        const Voice v = p.chef.score().decks[kFight];
        const Piece& c = p.piece(v);
        check(c.id == "heaume_rouge" && dabs(v.from - rise - p.chef.pieces()[size_t(p.chef.piece("maillons_leve"))].hit) < 1e-6, "la boucle n'entre pas à la fin du lever", v.from - rise);
        p.run(20);
        check(p.gain(kFight, "phase1") > 0.95 && p.gain(kFight, "phase2") < 0.01 && p.gain(kFight, "chant") < 0.01, "la première phase", p.gain(kFight, "phase2"));
        p.chef.tell(p.chef.news("accord"));
        p.chef.tell(p.chef.news("interrupt"));
        p.run(4);
        check((p.gain(kFight, "chant") > 0.9) == (team > 0), "le chant de l'équipe", p.gain(kFight, "chant"));
        p.s.guard.phase = 2;
        p.s.guard.life = 0.5;
        p.step();
        const double turn = p.chef.score().mark, asked = p.s.now;
        check(off_line(turn, v.origin, c.bar) < 1e-5 && turn - asked > 1 && turn - asked < 1.2 + c.bar, "la mue ne tombe pas sur la mesure", turn - asked);
        double hollow = 1;
        while (p.s.now < turn - 0.03) { p.step(); if (p.s.now > turn - 0.1) hollow = dmin(hollow, p.loud(kFight)); if (p.s.now < turn - 0.02) check(p.gain(kFight, "phase2") < 0.02, "la deuxième phase avant son coup", p.gain(kFight, "phase2")); }
        check(hollow < 0.05, "le silence avant le coup", hollow);
        p.run(0.35);
        check(p.gain(kFight, "phase2") > 0.9 && p.gain(kFight, "phase1") > 0.9, "la deuxième phase", p.gain(kFight, "phase2"));
        p.s.guard.life = 0.15;
        p.run(2.5);
        check(p.gain(kFight, "phase3") > 0.9, "le dernier souffle", p.gain(kFight, "phase3"));
        p.s.guard.down = true;
        p.s.guard.fighting = false;
        p.step();
        const double now = p.s.now;
        check(p.chef.score().decks[kFight].until - now < 0.15, "la boucle n'est pas coupée", p.chef.score().decks[kFight].until - now);
        double fall = 0;
        for (int g : {kGestureA, kGestureB}) { const Voice& q = p.chef.score().decks[g]; if (q.piece >= 0 && p.piece(q).id == "maillons_fin") fall = q.from; }
        check(fall > now && fall - now < 0.1, "la fin du gardien", fall - now);
        p.chef.tell(p.chef.news("first_victory"));
        p.run(0.5);
        check(p.loud(kFight) < 0.01, "la boucle survit au gardien", p.loud(kFight));
        double fanfare = 0;
        p.run(25, [&] { for (const Shot& shot : p.chef.score().shots) if (shot.piece == p.chef.piece("premiere_victoire")) fanfare = shot.at; });
        check(fanfare > fall + 12 && fanfare < fall + 20, "la fanfare de la première victoire", fanfare - fall);
    }
    // Celui qui arrive au milieu du combat n'entend pas le lever ; une équipe tombée laisse partir la musique.
    Player p(d, kStart, "orea_underways");
    p.run(5);
    p.s.guard = {p.chef.ward("red_helm"), 2, 2, 0.4, true, false};
    p.step();
    const Voice v = p.chef.score().decks[kFight];
    check(v.piece == p.chef.piece("heaume_rouge") && v.from - p.s.now < 1.25, "l'arrivée en plein combat", v.from - p.s.now);
    p.run(5);
    check(p.gain(kFight, "phase2") > 0.9, "la phase en cours", p.gain(kFight, "phase2"));
    p.s.guard.fighting = false;
    p.run(3.2 + 2.6);
    check(p.loud(kFight) < 0.02, "la musique reste sans gardien", p.loud(kFight));
}

void signals(const Data& d) {
    g_about = "les signaux";
    world::Rng rng(5);
    Player p(d, kStart, "orea_quay");
    p.s.indoors = true;
    double until = 0;
    unsigned seen = 0;
    int played = 0;
    const char* const facts[] = {"quest_accepted", "quest_done", "level_up", "zone_found", "loot_rare", "loot_legendary", "party_formed", "first_victory"};
    for (int i = 0; i < 4000; ++i) {
        if (rng.u() < 0.02) p.chef.tell(p.chef.news(facts[rng.below(8)]));
        p.step(0.1);
        for (const Shot& shot : p.chef.score().shots) {
            if (shot.serial <= seen) continue;
            seen = shot.serial;
            ++played;
            check(shot.at >= until, "deux signaux l'un sur l'autre", until - shot.at);
            check(shot.at > p.s.now && shot.at - p.s.now < 0.7, "un signal en retard", shot.at - p.s.now);
            until = shot.at + 0.8 * p.chef.pieces()[size_t(shot.piece)].length;
        }
    }
    check(played > 15, "trop peu de signaux", played);
    // Le plus important passe devant, et un signal de ville se tait pendant un combat.
    Player q(d, kStart, "orea_quay");
    q.run(1);
    q.chef.tell(q.chef.news("quest_accepted"));
    q.chef.tell(q.chef.news("level_up"));
    q.step();
    bool first = false;
    for (const Shot& shot : q.chef.score().shots) first = first || shot.piece == q.chef.piece("niveau_gagne");
    check(first, "le rang n'est pas respecté");
    q.run(20);
    q.foe(3, true);
    q.run(2);
    q.chef.tell(q.chef.news("vote_open"));
    q.run(8);
    for (const Shot& shot : q.chef.score().shots) check(shot.piece != q.chef.piece("vote_ouvert"), "un vote annoncé en plein combat");
}

void heroes(const Data& d) {
    g_about = "le choix du héros";
    world::Rng rng(3);
    for (int i = 0; i < 40; ++i) {
        Player p(d, kStart + rng.range(0, 1000));
        p.s.stage = Stage::Choice;
        p.s.entry = i % 4 != 0;
        p.step();
        const double foot = p.chef.score().tread;
        const double skip = i % 4 == 1 ? 1e9 : rng.range(0, 14);
        const double began = p.s.now;
        while (p.s.now < began + 26) { if (p.s.now - began > skip) p.s.entry = false; p.step(); }
        const Voice v = p.chef.score().decks[kPlace];
        check(v.piece == p.chef.piece("choix_du_heros"), "la musique du choix manque");
        check(off_line(v.from + 1, foot, 8) < 1e-5, "le pied n'est pas dans la musique", off_line(v.from + 1, foot, 8));
        if (i % 4 == 1) check(dabs(v.from - foot - 15) < 1e-6, "la musique n'entre pas à quinze secondes", v.from - foot);
        check(p.loud(kGestureA) + p.loud(kGestureB) < 0.02, "l'entrée traîne", p.loud(kGestureA) + p.loud(kGestureB));
        const int hero = int(rng.below(5));
        const char* const names[] = {"blade", "axe", "staff", "necromancer", "bow"};
        p.s.watched = hero;
        p.run(0.5);
        check(p.gain(kPlace, names[hero]) > 0.95, "la couche du héros tarde", p.gain(kPlace, names[hero]));
        const int other = (hero + 1 + int(rng.below(4))) % 5;
        p.s.watched = other;
        p.run(1.3);
        check(p.gain(kPlace, names[hero]) < 0.01 && p.gain(kPlace, names[other]) > 0.95, "l'ancien héros reste", p.gain(kPlace, names[hero]));
        int halts = 0;
        for (int h : {kHaltA, kHaltB}) { const Voice& q = p.chef.score().decks[h]; if (p.loud(h) > 0.5) { ++halts; check(p.piece(q).id == std::string("halte_") + names[other] && off_line(q.origin, v.origin, 8) < 1e-5, "le lieu du héros"); } }
        check(halts == 1, "un seul lieu à la fois", halts);
        p.s.greeted++;
        p.step();
        check(p.chef.score().shots[0].piece == p.chef.piece(std::string("choix_") + names[other] + "_salut"), "le salut");
        p.run(rng.range(0.5, 9));
        p.s.leaving = true;
        p.step();
        const Shot call = p.chef.score().shots[1], rest = p.chef.score().shots[2];
        check(call.layer == 0 && call.at - p.s.now < 0.1 && rest.layer == 1 && off_line(rest.at, foot, 8) < 1e-5 && rest.at - p.s.now > 0.9 && rest.at - p.s.now < 9.1, "le départ", rest.at - p.s.now);
        check(rest.at - p.chef.score().decks[kPlace].until > 0 && rest.at - p.chef.score().decks[kPlace].until < 0.1, "le silence avant le départ");
        check(dabs(p.chef.score().zero - rest.at - 8) < 1e-6, "la scène suivante", p.chef.score().zero - rest.at);
        p.run(rest.at - p.s.now + 1);
        check(p.loud() < 0.02, "la musique du choix survit au départ", p.loud());
        // La fête commence à l'instant promis.
        const double zero = p.chef.score().zero;
        p.s.stage = Stage::Feast;
        p.s.closeness = 0.5;
        p.run(3);
        const Voice f = p.chef.score().decks[kPlace];
        check(p.piece(f).id == "arrivee_fete" && f.origin == zero, "la fête part d'un autre instant", f.origin - zero);
        p.run(12);
        check(p.gain(kPlace, "luth") > 0.9 && p.gain(kPlace, "choeur") < 0.01, "les musiciens de la fête", p.gain(kPlace, "choeur"));
        p.s.closeness = 1;
        p.run(3);
        check(p.gain(kPlace, "choeur") > 0.55, "tout le quai chante", p.gain(kPlace, "choeur"));
    }
}

// Une situation qui change au hasard ; `mad` : et des nombres que le jeu ne devrait jamais donner.
void stir(Player& p, world::Rng& rng, bool mad) {
    const Data& d = p.data;
    Situation& s = p.s;
    constexpr int places = 3, news = 23;
    if (rng.u() < 0.002) s.stage = rng.u() < 0.85 ? Stage::World : Stage(rng.below(6));
    if (rng.u() < 0.003) s.place = int(rng.below(uint32_t(places + 1))) - 1;
    if (rng.u() < 0.002) s.dungeon = rng.u() < 0.3 ? 0 : -1;
    // Un seul tirage par instruction : l'ordre des arguments d'un appel dépend du compilateur.
    if (rng.u() < 0.01) {
        s.foes_seen = 0;
        for (uint32_t i = rng.below(5); i > 0; --i) {
            const double far = rng.range(2, 60);
            const bool fighting = rng.u() < 0.5;
            const int level = int(rng.below(20));
            p.foe(far, fighting, level, Rank(rng.below(3)));
        }
    }
    if (rng.u() < 0.003) {
        s.guard.ward = rng.u() < 0.5 ? 0 : -1;
        s.guard.phase = 1 + int(rng.below(3));
        s.guard.phases = 1 + int(rng.below(3));
        s.guard.life = rng.u();
        s.guard.fighting = rng.u() < 0.6;
        s.guard.down = rng.u() < 0.2;
    }
    if (rng.u() < 0.02) { s.life = rng.u(); s.allies = int(rng.below(6)); s.closeness = rng.u(); }
    if (rng.u() < 0.01) { s.indoors = rng.u() < 0.3; s.dead = rng.u() < 0.1; s.third = rng.u() < 0.2; }
    if (rng.u() < 0.02) { s.watched = int(rng.below(6)) - 1; s.greeted += rng.u() < 0.3; s.entry = rng.u() < 0.5; s.leaving = rng.u() < 0.1; }
    if (rng.u() < 0.004) { s.x = d.ronde.orea.x + rng.range(-1500, 1500); s.y = d.ronde.orea.y + rng.range(-1500, 1500); }
    if (rng.u() < 0.01) p.chef.tell(int(rng.below(uint32_t(news + 3))) - 1);
    if (mad && rng.u() < 0.01) {
        const double odd[] = {kNan, kInf, -kInf, -1e300, 1e300, 0};
        double* const fields[] = {&s.x, &s.y, &s.life, &s.closeness, &s.zero, &s.guard.life, &s.foes[0].distance};
        *fields[rng.below(7)] = odd[rng.below(6)];
        s.place = int(rng.next() % 40) - 20;
        s.guard.ward = int(rng.next() % 9) - 4;
        s.foes_seen = int(rng.next() % 99) - 40;
        s.guard.phase = int(rng.next() % 2000000000u) - 1000000000;
        s.guard.phases = int(rng.next() % 9) - 4;
        s.allies = int(rng.next() % 2000000000u) - 1000000000;
        s.level = int(rng.next() % 2000000000u) - 1000000000;
    }
}

// Des parties folles : n'importe quoi, n'importe quand, des nombres indéfinis, des trous dans le temps.
uint64_t wild(const Data& d, uint64_t seed, double hours, bool mad, long long* asked = nullptr) {
    world::Rng rng(seed);
    Player p(d, kStart + double(seed % 1000) * 60);
    uint64_t print = 0xCBF29CE484222325ull;
    const auto note = [&](double v) { print = (print ^ uint64_t(int64_t(std::floor(v * 1e6 + 0.5)))) * 0x100000001B3ull; };
    long long count = 0;
    for (double end = p.s.now + hours * 3600; p.s.now < end;) {
        Situation& s = p.s;
        stir(p, rng, mad);
        if (mad && rng.u() < 0.0005) { s.now += rng.range(-500, 500); p.both = p.twice = 0; p.before = Score(); }
        const long long had = g_asked;
        const Score& score = p.step(rng.range(0.008, 0.06));
        if (++count > 2000 && asked) *asked += g_asked - had;
        for (const Voice& v : score.decks) { note(v.piece); note(v.from - s.now < 1e6 ? v.from - kStart : 0); for (float g : v.gain) note(double(g)); }
        for (const Shot& shot : score.shots) note(shot.at > 0 ? shot.at - kStart : 0);
    }
    return print;
}

void wilds(const Data& d) {
    g_about = "les parties folles";
    long long asked = 0;
    for (uint64_t seed = 1; seed <= 24; ++seed) wild(d, seed, 1, seed % 2 == 0, &asked);
    check(asked == 0, "de la mémoire demandée en jouant", double(asked));
}

// Ce que le chef garde d'une situation folle, nombre par nombre : une partie folle peut passer malgré un calcul faux.
void numbers(const Data& d) {
    g_about = "un nombre fou";
    Player p(d, kStart, "orea_quay");
    p.step();
    const Situation sane = p.s;
    struct Real { const char* name; double& (*of)(Situation&); double low, high, other; };
    const Real reals[] = {
        {"l'heure du serveur", [](Situation& s) -> double& { return s.now; }, 0, 1e12, sane.now}, {"l'heure du ciel", [](Situation& s) -> double& { return s.hour; }, 0, 24, 12},
        {"x", [](Situation& s) -> double& { return s.x; }, -1e7, 1e7, 0}, {"y", [](Situation& s) -> double& { return s.y; }, -1e7, 1e7, 0},
        {"la vie", [](Situation& s) -> double& { return s.life; }, 0, 1, 1}, {"la foule", [](Situation& s) -> double& { return s.closeness; }, 0, 1, 0},
        {"l'instant zéro", [](Situation& s) -> double& { return s.zero; }, 0, 1e12, 0}, {"la vie du gardien", [](Situation& s) -> double& { return s.guard.life; }, 0, 1, 1},
        {"le premier ennemi", [](Situation& s) -> double& { return s.foes[0].distance; }, 0, 1e9, 1e9}, {"le dernier ennemi", [](Situation& s) -> double& { return s.foes[kFoes - 1].distance; }, 0, 1e9, 1e9}};
    for (const Real& r : reals) {
        const double middle = (r.low + r.high) / 2;
        const double given[] = {kNan, kInf, 1e300, -kInf, -1e300, middle, r.low, r.high}, kept[] = {r.other, r.high, r.high, r.low, r.low, middle, r.low, r.high};
        for (int i = 0; i < 8; ++i) {
            Situation s = sane;
            s.foes_seen = kFoes;
            r.of(s) = given[i];
            p.chef.clean(s);
            check(r.of(s) == kept[i], r.name, given[i]);
        }
    }
    struct Whole { const char* name; int& (*of)(Situation&); int last; bool index; };      // un numéro hors liste devient -1 ; un nombre est ramené entre 0 et `last`
    int guards = 0;
    for (const Json& j : d.rules["donjons"].items) guards += int(j["gardiens"].items.size());
    const Whole wholes[] = {
        {"le lieu", [](Situation& s) -> int& { return s.place; }, int(d.rules["lieux"].items.size()) - 1, true}, {"le donjon", [](Situation& s) -> int& { return s.dungeon; }, int(d.rules["donjons"].items.size()) - 1, true},
        {"le gardien", [](Situation& s) -> int& { return s.guard.ward; }, guards - 1, true}, {"le héros regardé", [](Situation& s) -> int& { return s.watched; }, kHeroes - 1, true},
        {"les compagnons", [](Situation& s) -> int& { return s.allies; }, 100, false}, {"les ennemis", [](Situation& s) -> int& { return s.foes_seen; }, kFoes, false}};
    for (const Whole& w : wholes)
        for (int given : {-2147483647 - 1, -7, -1, 0, w.last, w.last + 1, 2147483647}) {
            Situation s = sane;
            w.of(s) = given;
            p.chef.clean(s);
            check(w.of(s) == (given >= 0 && given <= w.last ? given : w.index ? -1 : given < 0 ? 0 : w.last), w.name, given);
        }
}

// Deux chefs décident-ils la même chose ? Aux numéros de série près, qui ne font que grandir, et deux platines jumelles se valent.
bool alike(const Voice& a, const Voice& b) {
    if (a.piece != b.piece) return false;
    if (a.piece >= 0 && (a.origin != b.origin || a.from != b.from || a.until != b.until)) return false;
    for (int l = 0; l < kLayers; ++l) if (a.gain[l] != b.gain[l]) return false;
    return true;
}
// Rend ce qui diffère, ou rien.
const char* apart(const Player& a, const Player& b, unsigned shots_a, unsigned shots_b) {
    const Score &x = a.chef.score(), &y = b.chef.score();
    if (!alike(x.decks[kPlace], y.decks[kPlace])) return "le calme";
    if (!alike(x.decks[kFight], y.decks[kFight])) return "le combat";
    for (int d : {int(kGestureA), int(kHaltA)})
        if (!(alike(x.decks[d], y.decks[d]) && alike(x.decks[d + 1], y.decks[d + 1])) && !(alike(x.decks[d], y.decks[d + 1]) && alike(x.decks[d + 1], y.decks[d]))) return d == kHaltA ? "les haltes" : "les gestes";
    for (const Shot& s : x.shots) {
        bool found = s.serial <= shots_a;
        for (const Shot& t : y.shots) found = found || (t.serial > shots_b && t.piece == s.piece && t.layer == s.layer && t.at == s.at);
        if (!found) return "les signaux";
    }
    if (x.mark != y.mark || x.tread != y.tread || x.zero != y.zero) return "les instants";
    if (x.carried != y.carried || x.foot.at != y.foot.at || a.chef.plan().origin != b.chef.plan().origin) return "le Titan";
    return a.chef.heat() != b.chef.heat() || a.chef.danger() != b.chef.danger() || a.chef.bond() != b.chef.bond() ? "la tension" : nullptr;
}
unsigned last_shot(const Player& p) { unsigned last = 0; for (const Shot& s : p.chef.score().shots) last = s.serial > last ? s.serial : last; return last; }

// Un chef qui a vécu et un chef neuf, devant la même suite : ils doivent décider la même chose, à chaque battement.
void together(Player& a, Player& b, uint64_t seed, double seconds) {
    const bool still = seed % 2 == 0;             // rien ne bouge : assez longtemps pour qu'un Titan passe
    world::Rng one(seed), two(seed);
    const unsigned shots_a = last_shot(a), shots_b = last_shot(b);
    const double start = a.s.now;
    a.beat = b.beat = 0.1;
    while (a.s.now < start + seconds) {
        if (!still && a.s.now > start + 1) { stir(a, one, false); stir(b, two, false); }
        a.step();
        b.step();
        const char* what = apart(a, b, shots_a, shots_b);
        check(!what, what, a.s.now - start);
        if (what) return;
    }
}

// Après un saut d'horloge, et après une scène, rien d'avant ne revient : le chef se conduit comme un chef neuf.
void departures(const Data& d) {
    enum { kWalk, kFighting, kGuardian, kGate, kLeaving, kFeasting, kTitle, kJustFought, kLate, kLives };
    const double lap = d.ronde.lap, close = kStart + 116.6 * 60;      // Aumelin au plus près des Sentiers, à chaque tour
    // Le même lieu dans les dernières secondes de sa musique : le calme y attend le tour d'après.
    const Player any(d, close);
    const Piece& walk = any.chef.pieces()[size_t(any.chef.piece("sentiers_ambre_calme"))];
    const double base = close + 20 * lap, round = walk.length, late = std::ceil(base / (3 * round)) * 3 * round + 2 * round - 60;
    const auto stand = [&](Player& p) {
        p.s.place = p.chef.place("amber_paths");
        p.s.x = d.ronde.orea.x + 110;
        p.s.y = d.ronde.orea.y + 330;
    };
    // Une vie d'avant, qui s'arrête au pire moment : un passage prévu, un combat, un gardien, l'entrée d'un donjon, un départ donné…
    const auto live = [&](Player& p, int kind) {
        world::Rng rng(uint64_t(kind) + 1);
        p.beat = 0.1;
        p.run(40, [&] { if (kind != kLate) stir(p, rng, false); });
        const double now = p.s.now;
        p.s = Situation();
        p.s.now = now;
        p.s.level = 10;
        stand(p);
        p.step();
        p.s.stage = kind == kLeaving ? Stage::Choice : kind == kFeasting ? Stage::Feast : kind == kTitle ? Stage::Title : Stage::World;
        p.s.watched = 2;
        p.s.closeness = 1;
        if (kind == kFighting || kind == kJustFought) { p.foe(8, true); p.foe(9, true, 12, Rank::Elite); p.foe(15, false); }
        if (kind == kGuardian) { p.s.guard = {0, 2, 2, 0.4, true, false}; p.s.allies = 3; }
        p.run(26, [&] { if (kind == kGuardian) p.chef.tell(p.chef.news("accord")); });
        if (kind == kGate) { p.s.dungeon = 0; p.s.indoors = true; }
        if (kind == kLeaving) p.s.leaving = true;
        if (kind == kJustFought) p.s.foes_seen = 0;
        p.run(4);
        for (const char* fact : {"level_up", "loot_rare", "quest_done"}) p.chef.tell(p.chef.news(fact));
        p.run(1);
    };
    const auto blank = [&](Player& p, int kind, Stage first) {
        const double now = p.s.now;
        p.s = Situation();
        p.s.now = now;
        p.s.level = 10;
        p.s.stage = first;
        p.s.watched = 2;
        p.s.closeness = 0.7;
        stand(p);
        if (kind % 2) p.foe(6, true);                 // aussitôt un combat, ou le calme et un Titan
    };
    const Stage firsts[] = {Stage::World, Stage::Feast, Stage::Title, Stage::Choice};
    for (int turn = 0; turn < 8 * kLives; ++turn) {      // chaque vie, chaque nouveau départ, immobile puis remuant
        const int kind = turn / 8;
        const Stage first = firsts[turn / 2 % 4];
        const double from = kind == kLate ? late : base, calm = kind == kLate ? 2000 : 75, seconds = kind == kLate ? 400 : 150;      // un Titan passera, ou aucun
        for (double leap : {7.0, -7.0}) {
            g_about = leap > 0 ? "après un saut en avant" : "après un saut en arrière";
            Player a(d, from);
            live(a, kind);
            a.s.now = base + leap * lap - calm;
            Player b(d, a.s.now);
            blank(a, kind, first);
            blank(b, kind, first);
            together(a, b, uint64_t(turn), seconds);
        }
        g_about = "après une longue scène";
        Player a(d, from);
        live(a, kind);
        a.s.stage = Stage::Scene;
        a.beat = 4.9;
        while (a.s.now < base + 2 * lap - calm) a.step();
        Player b(d, a.s.now);
        b.s.stage = Stage::Scene;
        b.step();
        a.beat = b.beat;
        a.step();
        const double zero = a.chef.score().zero;
        blank(a, kind, first);
        blank(b, kind, first);
        if (kind != kLeaving || first != Stage::Feast) { together(a, b, uint64_t(turn), seconds); continue; }
        a.step();                                     // une seule chose traverse la scène : le départ du choix date la fête
        check(zero > 0 && a.chef.score().decks[kPlace].origin == zero, "la fête a perdu l'instant zéro", zero);
    }
    g_about = "une scène";
    for (int kind = 0; kind < kLives; ++kind) {
        Player a(d, close - 130 + 97 * kind);
        live(a, kind);
        check(a.chef.plan().origin > 0 || kind != kWalk, "aucun Titan n'était prévu");
        const unsigned shots = last_shot(a);
        a.s.stage = Stage::Scene;
        a.run(2);
        a.run(6, [&] { check(a.loud() == 0 && last_shot(a) == shots && a.chef.plan().origin == 0, "la musique du jeu continue pendant la scène", kind); });
        blank(a, 0, Stage::World);
        a.run(11.5, [&] { check(a.loud() == 0 && last_shot(a) == shots, "elle ne laisse pas un silence derrière elle", kind); });
    }
    // Dans un donjon : son entrée se joue en y entrant, et seulement alors.
    g_about = "l'entrée d'un donjon";
    Player p(d, kStart + 50, "orea_quay");
    const int entry = p.chef.piece("maillons_entree");
    const auto entries = [&](double seconds) {
        int count = 0;
        p.run(seconds, [&] { for (int g : {int(kGestureA), int(kGestureB)}) count += p.chef.score().decks[g].piece == entry && p.chef.score().decks[g].serial != p.before.decks[g].serial; });
        return count;
    };
    p.run(2);
    p.s.dungeon = 0;
    check(entries(40) == 1, "elle manque");
    p.s.stage = Stage::Scene;
    p.run(15);
    p.s.stage = Stage::World;
    check(entries(40) == 0, "une scène la rejoue");
    p.s.now += 500;
    check(entries(40) == 0, "un saut d'horloge la rejoue");
    p.s.dungeon = -1;
    p.run(5);
    p.s.dungeon = 0;
    check(entries(40) == 1, "elle manque au retour");
    p.s.stage = Stage::Title;
    p.run(5);
    p.s.stage = Stage::World;
    check(entries(40) == 1, "elle manque en revenant du titre");
}

// Chaque nombre, chaque mot et chaque liste des deux tables est abîmé à son tour : refusé, ou sans danger.
void spoil(Json& j, std::vector<Json*>& leaves) {
    if (j.kind == Json::Array) for (Json& i : j.items) spoil(i, leaves);
    if (j.kind == Json::Object) for (auto& f : j.fields) spoil(f.second, leaves);
    leaves.push_back(&j);
}
// Une table refusée dit pourquoi. Acceptée, elle se joue partout sans se figer : chaque lieu et chaque donjon, en paix, au combat, face au gardien.
bool tour(const Data& d, const Json& pieces, const Json& rules) {
    Director chef;
    if (!chef.load(pieces, rules, &d.ronde)) { check(!chef.error.empty(), "un refus sans raison"); return false; }
    Situation s;
    s.now = kStart;
    for (int spot = 0; spot < int(d.rules["lieux"].items.size()); ++spot) {
        s.place = spot;
        s.dungeon = spot - 1;
        s.guard.ward = spot;
        for (int k = 0; k < 90; ++k) {
            s.now += 0.5;
            s.stage = k < 80 ? Stage::World : Stage::Feast;
            s.foes_seen = k > 15 && k < 40;
            s.foes[0].fighting = true;
            s.guard.fighting = k > 50 && k < 70;
            for (const Voice& v : chef.tick(s).decks) for (float g : v.gain) check(g >= 0 && g <= 1, "un gain fou", double(g));
        }
    }
    return true;
}
void strip(Json& j, std::vector<Json*>& objects) {
    for (Json& i : j.items) strip(i, objects);
    for (auto& f : j.fields) strip(f.second, objects);
    if (j.kind == Json::Object) objects.push_back(&j);
}
void hostile(const Data& d) {
    g_about = "les tables abîmées";
    int refused = 0, kept = 0;
    for (int table = 0; table < 2; ++table) {
        Json copy = table ? d.rules : d.pieces;
        std::vector<Json*> objects;
        strip(copy, objects);
        for (Json* o : objects) {
            const Json was = *o;
            for (size_t i = 0; i <= was.fields.size(); ++i) {
                // Un champ manque ; puis, au dernier tour, les trois qui font d'une pièce une boucle.
                if (i < was.fields.size()) o->fields.erase(o->fields.begin() + long(i));
                else for (const char* k : {"echantillons", "temps", "temps_par_mesure"}) for (size_t f = o->fields.size(); f-- > 0;) if (o->fields[f].first == k) o->fields.erase(o->fields.begin() + long(f));
                if (o->fields.size() == was.fields.size()) continue;
                ++(tour(d, table ? d.pieces : copy, table ? copy : d.rules) ? kept : refused);
                *o = was;
            }
        }
    }
    check(refused > 400 && kept > 50, "trop peu de champs manquants essayés", refused);
    std::printf("    un champ manque : %d tables refusées avec leur raison, %d jouées sans se figer\n", refused, kept);
    refused = kept = 0;
    for (int table = 0; table < 2; ++table) {
        Json copy = table ? d.rules : d.pieces;
        std::vector<Json*> leaves;
        spoil(copy, leaves);
        for (size_t i = 0; i < leaves.size(); i += table ? 1 : 7) {
            const Json was = *leaves[i];
            std::vector<Json> bad(6);
            bad[1].kind = Json::Number; bad[1].number = was.kind == Json::Number ? -was.number - 1 : 1e12;
            bad[2].kind = Json::Number; bad[2].number = kInf;
            bad[3].kind = Json::String; bad[3].text = "inconnu";
            bad[4].kind = Json::Array;
            bad[5].kind = Json::Object;
            for (const Json& b : bad) {
                *leaves[i] = b;
                Director chef;
                if (!chef.load(table ? d.pieces : copy, table ? copy : d.rules, &d.ronde)) { ++refused; check(!chef.error.empty(), "un refus sans raison"); continue; }
                ++kept;
                Situation s;
                s.now = kStart;
                s.place = 0;
                for (int k = 0; k < 40; ++k) { s.now += 1; s.foes_seen = k % 2; s.foes[0].fighting = true; for (const Voice& v : chef.tick(s).decks) for (float g : v.gain) check(g >= 0 && g <= 1, "un gain fou", double(g)); }
            }
            *leaves[i] = was;
        }
    }
    check(refused > 800, "trop peu de refus", refused);
    std::printf("    tables abîmées : %d refusées avec leur raison, %d sans effet\n", refused, kept);
}

void speed(const Data& d) {
    Player p(d, kStart, "amber_paths");
    p.s.x = d.ronde.orea.x + 110;
    p.s.y = d.ronde.orea.y + 330;
    for (int f = 0; f < 12; ++f) p.foe(20 + f, f % 3 == 0);
    const auto t0 = std::chrono::steady_clock::now();
    constexpr int kTicks = 200000;
    for (int i = 0; i < kTicks; ++i) { p.s.now += kBeat; if (i % 3000 == 0) p.s.foes_seen = p.s.foes_seen ? 0 : 12; p.chef.tick(p.s); }
    const double us = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - t0).count() / kTicks;
    std::printf("un battement : %.2f microsecondes, soit %.4f %% d'une image à 60 par seconde\n", us, us / 16667 * 100);
}

// Un scénario : des changements datés. Écrit une ligne par changement de la feuille, assez pour la rejouer à l'échantillon près.
int play(const Data& d, const char* path) {
    Json script;
    if (!slurp(path, script)) return 1;
    Player p(d, script["depart"].num(kStart));
    p.fixed_hour = script.find("heure") != nullptr;
    p.s.hour = script["heure"].num(12);
    const double start = p.s.now, length = script["duree"].num(60);
    size_t next = 0;
    std::printf("{\"depart\": %.6f, \"duree\": %.3f, \"pas\": %.6f, \"feuille\": [", start, length, kBeat);
    bool first = true;
    while (p.s.now < start + length) {
        for (; next < script["faits"].items.size() && script["faits"].items[next]["t"].num() <= p.s.now - start; ++next) {
            const Json& e = script["faits"].items[next];
            Situation& s = p.s;
            for (auto& f : e.fields) {
                const Json& v = f.second;
                if (f.first == "zone") s.place = p.chef.place(v.str());
                if (f.first == "donjon") s.dungeon = p.chef.dungeon(v.str());
                if (f.first == "x") s.x = d.ronde.orea.x + v.num();
                if (f.first == "y") s.y = d.ronde.orea.y + v.num();
                if (f.first == "heure") s.hour = v.num();
                if (f.first == "vie") s.life = v.num();
                if (f.first == "allies") s.allies = int(v.num());
                if (f.first == "dedans") s.indoors = v.truthy();
                if (f.first == "fait") p.chef.tell(p.chef.news(v.str()));
                if (f.first == "ennemis") {          // [[distance, au combat, rang], …]
                    s.foes_seen = 0;
                    for (const Json& q : v.items) p.foe(q.items[0].num(), q.items[1].truthy(), s.level, Rank(int(q.items[2].num())));
                }
                if (f.first == "gardien") s.guard = {p.chef.ward(v["creature"].str()), int(v["phase"].num(1)), int(v["phases"].num(1)), v["vie"].num(1), v["combat"].truthy(), v["abattu"].truthy()};
            }
        }
        p.step();
        const Score& score = p.chef.score();
        std::printf("%s\n[%.6f, [", first ? "" : ",", p.s.now - start);
        first = false;
        for (int k = 0; k < kDecks; ++k) {
            const Voice& v = score.decks[k];
            if (v.piece < 0) { std::printf("%snull", k ? ", " : ""); continue; }
            std::printf("%s[\"%s\", %u, %.6f, %.6f, %.6f, [", k ? ", " : "", p.piece(v).id.c_str(), v.serial, v.origin - start, v.from - start, v.until > 1e17 ? 1e9 : v.until - start);
            for (size_t l = 0; l < p.piece(v).layers.size(); ++l) std::printf("%s%.5g", l ? ", " : "", double(v.gain[l]));
            std::printf("]]");
        }
        std::printf("], [");
        bool comma = false;
        for (const Shot& shot : score.shots) if (shot.piece >= 0) { std::printf("%s[\"%s\", %d, %u, %.6f]", comma ? ", " : "", p.chef.pieces()[size_t(shot.piece)].id.c_str(), shot.layer, shot.serial, shot.at - start); comma = true; }
        std::printf("], %.4f, %.4f, %.6f]", p.chef.heat(), p.chef.danger(), score.mark - start);
    }
    std::printf("\n]}\n");
    return 0;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 3) { std::printf("essai DONNEES verifier|empreinte|vitesse|jouer [FICHIER]\n"); return 2; }
    Data d;
    if (!d.load(argv[1])) return 1;
    const std::string order = argv[2];
    if (order == "vitesse") { speed(d); return 0; }
    if (order == "jouer" && argc > 3) return play(d, argv[3]);
    if (order == "empreinte") { std::printf("%016llx\n", static_cast<unsigned long long>(wild(d, 813, 6, false))); return g_failed ? 1 : 0; }
    struct { const char* name; void (*run)(const Data&); } const proofs[] = {
        {"Les pas des Titans", feet}, {"Le calme et ses silences", calm}, {"La nuit", night}, {"Le danger", danger}, {"Les passages", titans}, {"Le combat", fights},
        {"Le gardien d'un donjon", guards}, {"Les signaux", signals}, {"Le choix du héros et la fête", heroes}, {"Les parties folles", wilds}, {"Les nombres fous", numbers}, {"Les départs", departures}, {"Les tables abîmées", hostile}};
    for (auto& proof : proofs) {
        if (argc > 3 && std::string(proof.name).find(argv[3]) == std::string::npos) continue;
        const int failed = g_failed, checks = g_checks;
        proof.run(d);
        std::printf("%s %s : %d contrôles\n", g_failed == failed ? "OK  " : "RATÉ", proof.name, g_checks - checks);
    }
    std::printf("%d contrôles, %d ratés\n", g_checks, g_failed);
    return g_failed ? 1 : 0;
}
