// Les bêtes : le coup tombe à l'heure, les pattes ne glissent pas, un geste brisé ne touche jamais, un corps vaincu reste à terre.
//
//     beast_test design/data
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <iterator>
#include <random>
#include <string>

#include "combat/json.h"
#include "gesture/beast.h"

using namespace aelyra::gesture;

static int failures = 0;
static void check(bool ok, const std::string& what) {
    if (ok || ++failures > 60) return;
    std::printf("ECHEC %s\n", what.c_str());
}
static std::string text(double v) { char b[32]; std::snprintf(b, sizeof b, "%.3f", v); return b; }

// Le Crabe de quille, tel qu'il est livré.
static const Paces kCrab{4.8, .6, .9, .3, 2.6, .45, 3.0};
constexpr double kDt = 1. / 60;

static double stride(const Prowling& s) { return s.walk.weight * kCrab.walk * kCrab.walk_speed + s.run.weight * kCrab.run * kCrab.run_speed; }

static void paws() {
    for (double v : {.02, .1, .25, .45, .9, 1.4, 2.0, 2.6, 3.6, -.9}) {
        Beast b;
        Prowl now;
        now.speed = v;
        now.dt = kDt;
        for (int i = 0; i < 60; ++i) b.step(kCrab, now);
        double gone = 0, slid = 0, was = b.show().walk.time / kCrab.walk;
        for (int i = 0; i < 600; ++i) {
            const Prowling& s = b.step(kCrab, now);
            const double phase = s.walk.time / kCrab.walk;
            double turned = phase - was;
            turned -= std::round(turned);
            was = phase;
            gone += turned * stride(s);
            slid = std::max(slid, std::abs(turned * stride(s) - v * kDt));
            check(std::abs(s.walk.time / kCrab.walk - s.run.time / kCrab.run) < 1e-9, "marche et course au même pas");
        }
        check(std::abs(gone - v * 10) < .02 * std::abs(v * 10) + 1e-6, "à " + text(v) + " m/s, les pattes parcourent " + text(gone) + " m au lieu de " + text(v * 10));
        check(slid < .002, "à " + text(v) + " m/s, une patte glisse de " + text(slid) + " m en une image");
    }
    // Elle pivote sur place : elle déplace ses pattes au lieu de tourner comme une toupie.
    Beast b;
    Prowl now;
    now.dt = kDt;
    now.turn = .8;
    for (int i = 0; i < 60; ++i) b.step(kCrab, now);
    check(b.show().walk.weight > .9, "elle marche pour pivoter");
    now.grounded = false;
    for (int i = 0; i < 60; ++i) b.step(kCrab, now);
    check(b.show().idle.weight > .99, "en l'air, elle ne marche pas");
}

// Chaque attaque du jeu, aux vitesses que les règles permettent, avec une horloge de serveur qui tremble.
static int blows(const aelyra::Json& creatures) {
    int seen = 0;
    std::mt19937 dice(7);
    for (const aelyra::Json& c : creatures["records"].items) {
        for (const aelyra::Json& a : c["attacks"].items) {
            ++seen;
            const std::string id = a["id"].str();
            const double cast = a["cast_s"].num(), recover = a["recover_s"].num(.6);
            for (double haste : {1., .6, 1.5}) {
                for (bool touched : {false, true}) {
                    Beast b;
                    Prowl now;
                    now.dt = kDt;
                    now.serial = 3;
                    now.live = true;
                    now.prepare = cast * haste;
                    now.swing = {cast + recover, cast};
                    double last = 0, clock = 0;
                    for (; clock < now.prepare; clock += kDt) {
                        now.since = std::max(0., clock + std::uniform_real_distribution<>(-.02, .02)(dice));
                        const Prowling& s = b.step(kCrab, now);
                        check(s.swing.time >= last, id + " : le geste ne revient pas en arrière");
                        check(s.swing.time <= cast + .03 / haste, id + " : rien ne touche avant l'heure");
                        last = s.swing.time;
                    }
                    now.since = now.prepare;
                    now.touched = touched;
                    b.step(kCrab, now);
                    check(std::abs(b.show().swing.time - cast) < .03 * std::max(1., 1 / haste) + 1e-9, id + " : touche à " + text(b.show().swing.time) + " s, la règle frappe à " + text(cast));
                    check(cast < .1 || b.show().swing.weight > .99, id + " : le coup se voit en entier (" + text(b.show().swing.weight) + ")");
                    now.since += touched ? .04 : 0;
                    if (touched) check(b.step(kCrab, now).swing.time < cast + .03 * std::max(1., 1 / haste) + 1e-9, id + " : le geste s'arrête sur ce qu'il touche");
                    now.live = false;
                    now.touched = false;
                    double left = 0;
                    for (; left < 3 && b.show().swing.weight > 0; left += kDt) b.step(kCrab, now);
                    check(left <= recover + .1, id + " : retour en garde fini (" + text(left) + " s)");
                }
            }
            // Brisé aux deux tiers de la préparation.
            if (cast < .1) continue;
            Beast b;
            Prowl now;
            now.dt = kDt;
            now.serial = 1;
            now.live = true;
            now.prepare = cast;
            now.swing = {cast + recover, 0};  // sans instant écrit : celui de la règle
            for (; now.since < cast * .66; now.since += kDt) b.step(kCrab, now);
            now.live = false;
            double top = 0;
            for (int i = 0; i < 12; ++i) top = std::max(top, b.step(kCrab, now).swing.time);
            check(top < cast, id + " : un geste brisé ne touche pas");
            check(b.show().swing.weight <= 0, id + " : un geste brisé s'efface en moins d'un cinquième de seconde");
        }
    }
    return seen;
}

static void falls() {
    Beast b;
    Prowl now;
    now.dt = kDt;
    now.serial = 1;
    now.live = true;
    now.prepare = .6;
    now.swing = {1.2, .6};
    for (int i = 0; i < 20; ++i, now.since += kDt) b.step(kCrab, now);
    now.alive = false;
    double last = 0;
    for (int i = 0; i < 300; ++i) {
        const Prowling& s = b.step(kCrab, now);
        check(s.death.time >= last, "la chute avance");
        last = s.death.time;
    }
    check(last == kCrab.death && b.show().death.weight == 1, "elle garde sa dernière image");
    now.alive = true;
    now.live = false;
    b.step(kCrab, now);
    check(b.show().death.weight == 0, "relevée");

    Beast late;
    now.alive = false;
    late.step(kCrab, now);
    check(late.show().death.time == kCrab.death && late.show().death.weight == 1, "vue déjà à terre, elle ne retombe pas");
}

static void jolts() {
    Beast b;
    Prowl now;
    now.dt = kDt;
    b.step(kCrab, now);
    b.hit(.5, false);
    b.step(kCrab, now);
    const double first = b.show().hit.weight;
    check(first > .5 && b.show().hit.time == 0, "un coup se voit");
    b.hit(1, false);
    b.step(kCrab, now);
    check(b.show().hit.time > 0 && b.show().hit.weight == first, "deux coups collés ne font pas trembler l'image");
    for (int i = 0; i < 30; ++i) b.step(kCrab, now);
    check(b.show().hit.weight == 0, "le sursaut finit");
    now.live = true;
    now.serial = 1;
    now.prepare = 1;
    now.swing = {2, 1};
    for (int i = 0; i < 15; ++i, now.since += kDt) b.step(kCrab, now);
    b.hit(1, false);
    b.step(kCrab, now);
    check(b.show().hit.weight <= .5, "par-dessus une attaque, le sursaut reste discret");
    Beast none;
    none.hit(1, true);
    check(none.step({}, now).hit.weight == 0, "sans animation de sursaut, rien");
}

// N'importe quoi, dans n'importe quel ordre : les poids restent des poids, et rien ne saute.
static void anything() {
    std::mt19937 dice(11);
    auto pick = [&](double low, double high) { return std::uniform_real_distribution<>(low, high)(dice); };
    for (int run = 0; run < 400; ++run) {
        Beast b;
        const Paces p{pick(-1, 4) > 0 ? pick(.1, 5) : 0, run % 3 ? pick(.2, 2) : 0, pick(.1, 3), run % 5 ? pick(.2, 1) : 0, pick(.5, 8), run % 2 ? .4 : 0, run % 7 ? pick(.2, 4) : 0};
        Prowl now;
        double was = 0;
        for (int i = 0; i < 600; ++i) {
            now.dt = pick(0, 1) < .05 ? pick(0, .4) : kDt;
            if (pick(0, 1) < .03) now.speed = pick(-4, 9);
            if (pick(0, 1) < .02) now.turn = pick(0, 3);
            if (pick(0, 1) < .01) now.alive = !now.alive;
            if (pick(0, 1) < .02) now.grounded = !now.grounded;
            if (pick(0, 1) < .03) { now.live = !now.live; now.serial += now.live; now.since = 0; now.prepare = pick(-.5, 2); now.swing = {pick(0, 3), pick(-.5, 4)}; }
            if (pick(0, 1) < .05) b.hit(pick(-1, 3), pick(0, 1) < .3);
            if (pick(0, 1) < .005) now.speed = std::nan("");
            now.since += now.dt;
            const Prowling& s = b.step(p, now);
            check(std::abs(s.idle.weight + s.walk.weight + s.run.weight - 1) < 1e-9, "repos, marche et course font un");
            for (const Layer* l : {&s.idle, &s.walk, &s.run, &s.swing, &s.hit, &s.death})
                check(l->weight > -1e-9 && l->weight < 1 + 1e-9 && l->time >= 0 && l->time <= 5, "poids et seconde dans leurs bornes");
            check(s.swing.weight - was <= now.dt / .03 + 1e-9, "un geste n'apparaît pas d'un coup");
            was = s.swing.weight;
        }
    }
}

int main(int argc, char** argv) {
    std::ifstream f(std::string(argc > 1 ? argv[1] : "design/data") + "/creature_combat.json", std::ios::binary);
    const std::string raw{std::istreambuf_iterator<char>(f), {}};
    aelyra::Json creatures;
    check(aelyra::JsonReader::parse(raw, creatures), "creature_combat.json se lit");
    paws();
    const int seen = blows(creatures);
    check(seen > 100, "toutes les attaques des créatures sont passées");
    falls();
    jolts();
    anything();
    std::printf(failures ? "%d échecs\n" : "Bêtes : %d attaques à l'heure, pattes posées, gestes brisés, chutes et sursauts.\n", failures ? failures : seen);
    return failures != 0;
}
