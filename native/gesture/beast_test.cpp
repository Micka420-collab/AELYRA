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

// Un monde de hauteurs : la bête y marche, et on regarde ses quatre pattes.
template <class World>
static Soil soil(const Stand& s, World world) {
    Soil out;
    double at[4][2];
    Beast::corners(s, at);
    for (int i = 0; i < 4; ++i) out.hit[i] = world(at[i][0], at[i][1], out.height[i]) && std::abs(out.height[i] - s.z) <= Beast::reach(s);
    return out;
}
// De combien une patte entre dans le sol ou flotte, le corps une fois penché autour de son milieu.
template <class World>
static double off(const Stand& s, const Lean& l, World world) {
    double at[4][2], most = 0, h = 0;
    Beast::corners(s, at);
    for (int i = 0; i < 4; ++i)
        if (world(at[i][0], at[i][1], h)) most = std::max(most, std::abs(s.z + l.lift + (i < 2 ? l.ahead : -l.ahead) * s.ahead + (i % 2 ? -l.aside : l.aside) * s.aside - h));
    return most;
}

static void slopes() {
    // Une pente, prise dans tous les sens et à toute allure : les pattes restent dessus, sans retard, même en tournant.
    for (double steep : {0., .2, .5, .7}) for (double way = 0; way < 6.28; way += .7) for (double speed : {0., 1., 6.}) for (double spin : {0., 1.5}) {
        const double ex = steep * std::cos(way), ey = steep * std::sin(way);
        const auto world = [&](double x, double y, double& h) { h = ex * x + ey * y; return true; };
        Beast b;
        Stand s;
        s.dt = kDt;
        s.ahead = 1.1;
        s.aside = .6;
        double worst = 0;
        for (int i = 0; i < 240; ++i) {
            s.x += std::cos(s.yaw) * speed * kDt;
            s.y += std::sin(s.yaw) * speed * kDt;
            s.yaw += spin * kDt;
            s.z = ex * s.x + ey * s.y;
            worst = std::max(worst, off(s, b.settle(s, soil(s, world)), world));
        }
        check(worst < .002, "pente de " + text(steep) + " à " + text(speed) + " m/s : patte à " + text(worst) + " m du sol");
    }
    // Du plat à une rampe puis à un palier, en courant : elle prend la pente sans à-coup et ne s'y enfonce pas.
    {
        const auto world = [](double x, double, double& h) { h = std::min(2., std::max(0., (x - 3) * .5)); return true; };
        Beast b;
        Stand s;
        s.dt = kDt;
        double worst = 0, jerk = 0, was = 0;
        for (int i = 0; i < 300; ++i) {
            s.x += 4 * kDt;
            world(s.x, 0, s.z);
            const Lean& l = b.settle(s, soil(s, world));
            worst = std::max(worst, off(s, l, world));
            jerk = std::max(jerk, std::abs(l.ahead - was));
            was = l.ahead;
        }
        check(worst < .16 && jerk < .08, "plat, rampe, palier : " + text(worst) + " m, " + text(jerk) + " par image");
        check(std::abs(was) < 1e-3 && std::abs(b.lean().lift) < 1e-3, "de nouveau droite sur le palier");
    }
    // Un escalier : le jeu pose la bête d'une marche à l'autre en une image, son corps monte comme sur une rampe.
    {
        const auto world = [](double x, double, double& h) { h = .16 * std::min(20., std::max(0., std::floor((x - 3) / .3))); return true; };
        Beast b;
        Stand s;
        s.dt = kDt;
        s.ahead = .9;
        double jump = 0, was = 0, steepest = 0, snap = 0, before = 0;
        for (int i = 0; i < 260; ++i) {
            s.x += 2 * kDt;
            world(s.x, 0, s.z);
            const Lean& l = b.settle(s, soil(s, world));
            jump = std::max(jump, std::abs(s.z + l.lift - was));
            was = s.z + l.lift;
            snap = std::max(snap, s.z - before);
            before = s.z;
            steepest = std::max(steepest, l.ahead);
        }
        check(snap > .15 && jump < .045, "escalier : le corps saute de " + text(jump) + " m en une image");
        check(steepest > .4 && steepest < .75, "escalier : penchée de " + text(steepest));
    }
    // Au bord du quai : une patte dans le vide suit les trois autres, deux la laissent droite.
    const auto quay = [](double x, double y, double& h) { h = 0; return x + y < 5; };
    Beast b;
    Stand s;
    s.dt = kDt;
    s.x = 2;
    s.y = 2.5;
    check(soil(s, quay).hit[3] && !soil(s, quay).hit[0] && off(s, b.settle(s, soil(s, quay)), quay) < 1e-9, "trois pattes sur le quai");
    for (int gone = 0; gone < 4; ++gone) {  // et sur une pente, quelle que soit celle qui manque
        const auto bank = [](double x, double y, double& h) { h = .3 * x - .2 * y; return true; };
        Beast e;
        Stand at;
        at.dt = kDt;
        at.yaw = .8;
        Soil three = soil(at, bank);
        three.hit[gone] = false;
        three.height[gone] = -7;
        check(off(at, e.settle(at, three), bank) < 1e-9, "sur trois pattes, à flanc de talus");
    }
    s.y = 2.9;
    for (int i = 0; i < 60; ++i) b.settle(s, soil(s, quay));
    check(std::abs(b.lean().ahead) + std::abs(b.lean().aside) + std::abs(b.lean().lift) < 1e-9, "deux pattes dans le vide : droite");
    // Un mur devant elle n'est pas une pente ; un sol abîmé ne la renverse pas.
    Soil wall;
    for (int i = 0; i < 4; ++i) wall.hit[i] = true, wall.height[i] = i < 2 ? 40 : 0;
    for (int i = 0; i < 60; ++i) b.settle(s, wall);
    check(std::abs(b.lean().ahead) < 1e-9, "un mur n'est pas une pente");
    const Lean kept = b.lean();
    Stand bad = s;
    bad.z = NAN;
    b.settle(bad, wall);
    check(b.lean().lift == kept.lift && b.lean().ahead == kept.ahead, "une place illisible ne change rien");
    // En l'air, elle se redresse ; posée ailleurs d'un coup, elle y est tout de suite à plat sur la pente.
    const auto hill = [](double x, double, double& h) { h = .5 * x; return true; };
    Beast c;
    s = Stand();
    s.dt = kDt;
    c.settle(s, soil(s, hill));
    check(std::abs(c.lean().ahead - .5) < 1e-9, "apparue sur une pente : déjà penchée");
    s.grounded = false;
    for (int i = 0; i < 60; ++i) s.z += .002, c.settle(s, soil(s, hill));
    check(std::abs(c.lean().ahead) < .01 && std::abs(c.lean().lift) < .01, "en l'air : droite, même tout près du sol");
    s.grounded = true;
    for (int i = 0; i < 60; ++i) s.z = .1, c.settle(s, soil(s, hill));
    const double low = c.lean().lift;
    s.grounded = false;
    check(low < -.05 && std::abs(c.settle(s, Soil()).lift - low) < .02, "quitter le sol ne la fait pas sauter");
    s.grounded = true;
    s.x = 50;
    s.z = 25;
    check(off(s, c.settle(s, soil(s, hill)), hill) < 1e-9, "posée ailleurs : à plat tout de suite");

    // Sur une pente, ses pattes font plus de chemin que son ombre.
    Beast e;
    s = Stand();
    s.dt = kDt;
    Prowl now;
    now.dt = kDt;
    now.speed = .9;
    double gone = 0, last = 0;
    for (int i = 0; i < 660; ++i) {
        s.x += now.speed * kDt;
        s.z = .5 * s.x;
        e.settle(s, soil(s, hill));
        const Prowling& seen = e.step(kCrab, now);
        const double phase = seen.walk.time / kCrab.walk;
        if (i >= 60) gone += (phase - last - std::round(phase - last)) * stride(seen);
        last = phase;
    }
    check(std::abs(gone - 9 * std::sqrt(1.25)) < .02, "sur la pente, ses pattes font " + text(gone) + " m");

    std::mt19937 dice(11);
    std::uniform_real_distribution<double> any(-1, 1);
    for (int run = 0; run < 300; ++run) {
        Beast d;
        Stand at;
        at.ahead = std::abs(any(dice)) * 6;
        at.aside = std::abs(any(dice)) * 6;
        for (int i = 0; i < 100; ++i) {
            at.dt = i % 17 ? kDt : any(dice);
            at.x += any(dice) * .2;
            at.y += any(dice) * .2;
            at.z += any(dice) * .2;
            at.yaw += any(dice);
            at.grounded = any(dice) > -.6;
            Soil ground;
            for (int k = 0; k < 4; ++k) ground.hit[k] = any(dice) > -.5, ground.height[k] = i % 13 ? at.z + any(dice) * 3 : INFINITY;
            const Lean& l = d.settle(at, ground);
            check(std::hypot(l.ahead, l.aside) < .81 && std::abs(l.lift) <= Beast::reach(at) + 1e-9, "penchée dans ses bornes");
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
    slopes();
    std::printf(failures ? "%d échecs\n" : "Bêtes : %d attaques à l'heure, pattes posées, gestes brisés, chutes, sursauts et pentes.\n", failures ? failures : seen);
    return failures != 0;
}
