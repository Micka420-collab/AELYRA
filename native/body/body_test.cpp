// Le corps visible, essayé sans Unreal. Un marcheur fabriqué ici traverse plats, pentes et escaliers à des vitesses que son animation
// n'a pas, tourne, s'arrête, saute, esquive, se téléporte : on mesure ce que l'œil verrait, sur la jambe une fois pliée. Puis chaque
// ressort, chaque réaction, chaque volume ; des données folles ; et ce que coûte un corps.
//   body_test [-v]   (-v : une ligne de mesures par trajet)
#include "body/body.h"

#include <algorithm>
#include <cstdio>
#include <ctime>
#include <functional>
#include <initializer_list>
#include <random>
#include <string>
#include <vector>

using namespace aelyra::body;

static int failures = 0;
static bool talk = false;
static std::string chapter, said;

static void check(bool ok, const std::string& what, double got = 0, double bound = 0) {
    if (ok) return;
    ++failures;
    const std::string line = chapter + " : " + what;
    if (line == said || failures > 300) return;  // une même faute, image après image, ne se dit qu'une fois
    said = line;
    std::printf("ECHEC %s (%.5g pour %.5g)\n", line.c_str(), got, bound);
}
// Écrits pour qu'une valeur NaN échoue toujours.
static void most(double got, double bound, const std::string& what) { check(got <= bound, what, got, bound); }
static void least(double got, double bound, const std::string& what) { check(got >= bound, what, got, bound); }
static void same(double got, double wanted, double slack, const std::string& what) { check(std::fabs(got - wanted) <= slack, what, got, wanted); }
static double off(const Vec& a, const Vec& b) { return length(a - b); }
static bool finite(const Vec& v) { return std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z); }
static bool whole(const Quat& q) { return std::fabs(q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w - 1) < 1e-9; }  // une vraie rotation

// Trois cadences régulières, et une qui saute du simple au quintuple d'une image à l'autre.
struct Clock {
    const char* name;
    double rate;
    std::mt19937 dice{5};
    double next() { return rate > 0 ? 1 / rate : std::uniform_real_distribution<double>(1 / 150., 1 / 28.)(dice); }
};
static std::vector<Clock> clocks() { return {{"30 images", 30}, {"60 images", 60}, {"144 images", 144}, {"pas irreguliers", 0}}; }

// ---------------------------------------------------------------- le terrain et le marcheur

static const double kSole = 9, kBone = 44, kHip = 78;  // cheville à plat, os, hanches au-dessus de la cheville

struct Land {
    std::string name;
    double slope = 0, rise = 0, run = 0;               // degrés, ou marches ; monte vers X à partir de 0, plat après 600
    double crate = 0;                                  // une caisse de cette hauteur, de 300 à 360
    double at(double x) const {
        const double in = clamp(x, 0, 600);
        return (rise > 0 ? rise * std::ceil(in / run) : in * std::tan(slope * kRad)) + (x > 300 && x < 360 ? crate : 0);
    }
    Ground ray(const Vec& p) const { return {true, {p.x, p.y, at(p.x)}, p.x > 0 && p.x < 600 ? unit({-std::sin(slope * kRad), 0, std::cos(slope * kRad)}, kUp) : kUp}; }
    // Comme le moteur : un rayon parti de l'intérieur ne touche rien ; à plat, il rend la face qu'il rencontre, et sa normale.
    Ground cast(const Ray& r) const {
        if (r.idle() || at(r.from.x) > r.from.z) return {};
        if (std::fabs(r.to.z - r.from.z) > 1) { const Ground g = ray(r.from); return g.point.z >= r.to.z ? g : Ground{}; }
        if (std::max(at(r.from.x), at(r.to.x)) <= r.from.z && crate <= 0) return {};
        const Vec way = r.to - r.from;
        const int steps = int(length(way)) + 1;
        for (int i = 1; i <= steps; ++i) {
            if (at(r.from.x + way.x * i / steps) <= r.from.z) continue;
            double in = double(i) / steps, out = double(i - 1) / steps;
            for (int k = 0; k < 20; ++k) (at(r.from.x + way.x * (in + out) / 2) > r.from.z ? in : out) = (in + out) / 2;
            const Vec hit = r.from + way * in;
            return {true, hit, at(hit.x) - at(r.from.x + way.x * out) > .5 ? Vec{way.x > 0 ? -1. : 1., 0, 0} : ray(hit).normal};
        }
        return {};
    }
    // De combien la pointe d'un pied à plat est entrée dans ce qui se dresse devant lui, à 3 cm près.
    double stubbed(const Vec& ankle, const Vec& face) const { return at(ankle.x + 13 * face.x) - (ankle.z - kSole); }
    // De combien la cheville est entrée dans le sol, au plus court : par le dessus, ou par le devant de la marche.
    double buried(const Vec& ankle) const {
        const Ground g = ray(ankle);
        const double deep = g.point.z + kSole / g.normal.z - ankle.z;
        if (rise <= 0 || deep <= 0) return deep;
        double edge = run * std::floor(std::min(ankle.x, 600.) / run);
        while (edge > 0 && at(edge) + kSole > ankle.z) edge -= run;
        return std::min(deep, ankle.x - edge);
    }
};
static std::vector<Land> lands() { return {{"plat"}, {"pente 10", 10}, {"pente 25", 25}, {"pente 40", 40}, {"marches 17x30", 0, 17, 30}, {"marches 30x35", 0, 30, 35}}; }

// L'appui recule à la vitesse de l'animation, puis le pied revient devant en l'air.
struct Gait { double speed, cycle, stance, high; };
static const Gait kWalk{150, .95, .6, 12}, kRun{500, .62, .3, 22};

struct Pose { Vec hip[2], knee[2], ankle[2]; bool down[2]; };
// `amount` fond la marche dans la pose au repos ; `way` : direction de la marche dans le repère du corps.
static Pose pose(const Gait& g, double phase, double amount, const Vec& way) {
    Pose p;
    for (int i = 0; i < 2; ++i) {
        const double side = i ? 10 : -10, t = phase + i * .5 - std::floor(phase + i * .5), reach = g.speed * g.cycle * g.stance / 2;
        double along, up = 0;
        p.down[i] = t < g.stance;
        if (t < g.stance) {
            along = reach - 2 * reach * t / g.stance;
        } else {  // raccord de Hermite : même vitesse aux deux bouts que pendant l'appui
            const double u = (t - g.stance) / (1 - g.stance), m = -2 * reach / g.stance * (1 - g.stance);
            along = reach * (-4 * u * u * u + 6 * u * u - 1) + m * (2 * u * u * u - 3 * u * u + u);
            up = g.high * std::pow(std::sin(kPi * u), 2);
        }
        p.hip[i] = {0, side, kSole + kHip};
        p.ankle[i] = p.hip[i] + limit(Vec{0, 0, up * amount - kHip} + way * (along * amount), 2 * kBone * .999);
        const Vec line = unit(p.ankle[i] - p.hip[i], -kUp), front{1, 0, 0};
        const double half = off(p.ankle[i], p.hip[i]) / 2;
        p.knee[i] = p.hip[i] + line * half + unit(front - line * dot(front, line), front) * std::sqrt(kBone * kBone - half * half);
    }
    return p;
}

// Ce que le joueur demande à cet instant : vitesse, sens de la marche et lacet en degrés, vitesse que joue l'animation.
struct Order { double speed = 0, way = 0, yaw = 0, rhythm = 0; bool dash = false, jump = false, blink = false; };
struct Frame { double t, dt; const Order& order; const Pace& pace; const Stance& stance; bool air; };
struct Trip {
    Land land;
    Vec from;
    Gait gait;
    double length;
    std::function<Order(double)> order;
    std::function<void(const Frame&)> watch;
    bool rays = true;                                  // faux : aucun rayon devant le pied
    double stop = 1e9;                                 // le corps bute là, et court toujours
};
struct Seen {
    double slip = 0, buried = 0, extra = 0, hover = 0, missing = 0, sag = 0, drop = 0, drift = 0, pivot = 0, spin = 0;
    int plants = 0, frames = 0, planted = 0, loose = 0;
    // Pendant que l'animation garde le pied au sol : chemin qu'il parcourt à plat, et part de ce temps où il est planté.
    double skid = 0, kept = 0;
    int stances = 0, steady = 0;
    // Hauteur de la cheville : plus grand tremblement (monte, descend, monte en trois images), au-dessus de l'animation, baisse quand elle monte.
    double shake = 0, above = 0, dip = 0;
    int shakes = 0;
    double stub = 0, stub_air = 0;                     // pointe entrée dans une contremarche, à la pose et en l'air
};

static Seen travel(const Trip& trip, Clock clock) {
    const Settings s;
    Footing footing(s);
    Lift lift(s);
    Seen seen;
    Vec at = trip.from, velocity, course{1, 0, 0};    // `course` : sens joué par l'animation, qui se fond d'un sens à l'autre
    at.z = trip.land.at(at.x);
    double vz = 0, phase = 0, amount = 0, hips = 0, held[2] = {0, 0}, heading[2] = {0, 0}, faced[2] = {0, 0}, yaw = 0;
    bool air = false, cut = true, was[2] = {false, false}, wished = false;
    Vec first[2], last[2], shown[2];
    double path[2] = {0, 0}, rose[2][2] = {}, meant[2][2] = {};
    int steps[2] = {0, 0};
    bool down[2] = {false, false};
    for (double t = 0; t < trip.length;) {
        const double dt = clock.next();
        t += dt;
        const Order o = trip.order(t);
        const Vec want = around(kUp, o.way * kRad) * Vec{o.speed, 0, 0};
        velocity = o.dash ? want : velocity + limit(want - velocity, 2000 * dt);
        if (o.jump && !wished && !air) { air = true; vz = 420; }
        if (o.blink && !wished) { at += {0, 900, 0}; footing.reset(); cut = true; }  // comme l'appelant ; `rules` essaie l'oubli
        wished = o.jump || o.blink;
        at += velocity * dt;
        at.x = std::min(at.x, trip.stop);
        // La capsule se tient sur la plus haute des marches qu'elle touche, et change de hauteur d'un coup.
        const double floor = trip.land.rise > 0 ? std::max(trip.land.at(at.x - 12), trip.land.at(at.x + 12)) : trip.land.at(at.x);
        if (air) {
            vz -= 980 * dt;
            at.z += vz * dt;
            if (at.z <= floor) air = false;            // même en montant : elle ne traverse pas une marche
        }
        if (!air) { at.z = floor; vz = 0; }
        phase += dt * o.rhythm / trip.gait.speed / trip.gait.cycle;
        amount += clamp((o.rhythm > 0) - amount, -dt / .2, dt / .2);

        const Quat turn = around(kUp, o.yaw * kRad);
        course += limit(-turn * unit(velocity, turn * course) - course, dt / .1);
        const Pose p = pose(trip.gait, phase, amount, course);
        Pace pace;
        pace.dt = dt;
        pace.grounded = !air;
        pace.dashing = o.dash;
        pace.lift = lift.step(dt, !air, at, trip.land.ray(at).normal);
        pace.at = at + kUp * pace.lift;
        pace.velocity = velocity + kUp * vz;
        pace.yaw = o.yaw * kRad;
        pace.sole = kSole;
        for (int i = 0; i < 2; ++i) {
            Tread& f = pace.foot[i];
            f.hip = pace.at + turn * p.hip[i];
            f.ankle = pace.at + turn * p.ankle[i];
            f.length = 2 * kBone;
        }
        for (int i = 0; i < 2; ++i) {
            const auto probe = footing.probe(i, pace);
            Tread& f = pace.foot[i];
            f.ground = trip.land.cast(probe.under);
            if (trip.rays) { f.ahead = trip.land.cast(probe.ahead); f.front = trip.land.cast(probe.front); }
        }
        const Stance stance = footing.step(pace);
        if (trip.watch) trip.watch({t, dt, o, pace, stance, air});
        for (int i = 0; i < 2; ++i) {
            const Vec up = kUp * stance.hips, goal = -turn * (stance.foot[i].ankle - pace.at);
            const Leg leg{p.hip[i] + up, p.knee[i] + up, p.ankle[i] + up};
            const Reach r = reach(leg, goal, pole(leg, {1, 0, 0}), s);
            const Vec thigh = r.thigh * (leg.knee - leg.hip), calf = r.calf * (leg.ankle - leg.knee), world = pace.at + turn * (leg.hip + thigh + calf);
            most(std::max(std::fabs(length(thigh) - kBone), std::fabs(length(calf) - kBone)), 1e-6, "un os change de longueur");
            most(off(leg.hip + thigh + calf, r.ankle), 1e-6, "la cheville annoncee n'est pas celle des rotations");
            // Une cheville plus haute que la hanche n'a plus de genou « devant » : seule la charnière, juste après, dit encore quelque chose.
            if (r.ankle.z < leg.hip.z) least(cross(thigh, calf).y, -1e-6 * kBone * kBone, "genou retourne");
            least(dot(unit(r.thigh * Vec{0, 1, 0}, {}), unit(cross(thigh, calf), {0, 1, 0})), .6, "cuisse tordue sur elle-meme");
            const Plant& plant = stance.foot[i];
            const Vec& ankle = pace.foot[i].ankle;
            if (talk && !cut && (off(world, last[i]) - off(ankle, shown[i])) / dt > 1800) std::printf("   bond t=%.3f pied %d %.0f anim (%.1f %.1f) de (%.1f %.1f) a (%.1f %.1f) plante %d->%d hips %.1f base %.1f %.1f yaw %.0f v %.0f\n", t, i, (off(world, last[i]) - off(ankle, shown[i])) / dt, ankle.x, ankle.z, last[i].x, last[i].z, world.x, world.z, was[i], plant.planted, stance.hips, pace.at.x, pace.at.z, o.yaw, velocity.x);
            if (!cut) seen.extra = std::max(seen.extra, (off(world, last[i]) - off(ankle, shown[i])) / dt);
            const double facing = wrap(2 * std::atan2(plant.tilt.z, plant.tilt.w) + pace.yaw);
            const bool level = trip.land.slope <= 0 && world.z < trip.land.at(world.x) + kSole + 1;  // ailleurs, le talon ou la pente s'en mêlent
            if (!cut && level) seen.spin = std::max(seen.spin, (std::fabs(wrap(facing - faced[i])) - std::fabs(wrap(pace.yaw - yaw))) / dt);
            faced[i] = facing;
            // L'appui de l'animation, une fois la marche lancée : le pied devrait y rester immobile, et planté.
            const bool rest = p.down[i] && amount >= 1 && !air && !o.dash;
            if (rest && down[i]) { path[i] += length(flat(world - last[i])); if (steps[i] > 2) { ++seen.steady; seen.kept += plant.planted; } }
            if (!rest && down[i] && ++steps[i] > 3) { seen.skid += path[i]; ++seen.stances; }
            if (!rest) path[i] = 0;
            down[i] = rest;
            const double climb = world.z - last[i].z, wanted = ankle.z - shown[i].z, tremble = std::min({std::fabs(climb), std::fabs(rose[i][0]), std::fabs(rose[i][1])});
            const bool own = wanted * meant[i][0] < 0 || meant[i][0] * meant[i][1] < 0;  // l'animation fait déjà ce va-et-vient
            if (t > 1 && !own && climb * rose[i][0] < 0 && rose[i][0] * rose[i][1] < 0 && tremble > .5) { ++seen.shakes; seen.shake = std::max(seen.shake, tremble); }
            if (t > 1) { seen.above = std::max(seen.above, world.z - ankle.z); if (wanted > .5) seen.dip = std::max(seen.dip, -climb); }
            rose[i][1] = rose[i][0];
            rose[i][0] = climb;
            meant[i][1] = meant[i][0];
            meant[i][0] = wanted;
            if (!air && !o.dash) { double& stub = plant.planted ? seen.stub : seen.stub_air; if (!plant.planted || !was[i]) stub = std::max(stub, trip.land.stubbed(world, turn * Vec{1, 0, 0})); }
            if (plant.planted) {
                ++seen.planted;
                if (!was[i]) { first[i] = world; held[i] = 0; heading[i] = facing; ++seen.plants; }
                held[i] += dt;
                seen.slip = std::max(seen.slip, length(flat(world - first[i])));
                seen.drift = std::max(seen.drift, length(flat(world - ankle)));
                seen.missing = std::max(seen.missing, r.missing);
                if (level) seen.pivot = std::max(seen.pivot, std::fabs(wrap(facing - heading[i])));
                // Posé depuis un moment, devant le bassin : il touche, à ce que l'animation lève près.
                if (held[i] > .15 && dot(world - pace.at, velocity) >= 0) seen.hover = std::max(seen.hover, -trip.land.buried(world) - std::max(0., ankle.z - pace.at.z - kSole));
            }
            if (talk && !air && !o.dash && trip.land.buried(world) > 1) std::printf("   sous le sol %.1f t=%.3f pied %d x=%.1f z=%.1f but %.1f %.1f manque %.1f\n", trip.land.buried(world), t, i, world.x, world.z, plant.ankle.x, plant.ankle.z, r.missing);
            if (!air && !o.dash) seen.buried = std::max(seen.buried, trip.land.buried(world));
            was[i] = plant.planted;
            last[i] = world;
            shown[i] = ankle;
        }
        if (!cut) seen.sag = std::max(seen.sag, std::fabs(stance.hips - hips) / dt);
        hips = stance.hips;
        yaw = pace.yaw;
        seen.drop = std::min(seen.drop, hips);
        seen.loose += !was[0] && !was[1];
        ++seen.frames;
        cut = false;
    }
    seen.skid /= std::max(1, seen.stances);
    seen.kept /= std::max(1, seen.steady);
    if (talk) std::printf("   par appui %.2f cm, plante %.2f ; tremble %d fois, %.1f cm ; au-dessus %.1f, baisse %.1f ; pointe %.1f, en l'air %.1f\n", seen.skid, seen.kept, seen.shakes, seen.shake, seen.above, seen.dip, seen.stub, seen.stub_air);
    if (talk) std::printf("%-58s glisse %.3f enfonce %5.2f flotte %4.1f bond %4.0f bassin %5.1f a %3.0f ecart %4.1f appuis %d\n", chapter.c_str(), seen.slip, seen.buried, seen.hover, seen.extra, seen.drop, seen.sag, seen.drift, seen.plants);
    return seen;
}

// Ce que tout trajet doit tenir. `extra` : vitesse que la correction peut ajouter à celle de l'animation, cm/s.
static Seen worst;
static void sound(const Seen& s, bool steps, double extra, double deep = 1) {
    most(s.slip, 1, "un appui glisse");
    most(s.pivot, 2 * kRad, "un appui pivote");
    most(s.spin, 16, "un pied tourne d'un coup");
    most(s.buried, deep, "cheville sous son sol");
    most(s.extra, extra, "un pied saute");
    most(s.sag, 401, "le bassin saute");
    most(-s.drop, Settings().drop, "bassin trop bas");
    most(s.drift, steps ? 2 * Settings().slip : 1.5 * Settings().slip + 1, "appui trop loin de l'animation");  // une pose se cale aussi sur la marche
    worst.slip = std::max(worst.slip, s.slip);
    if (deep <= 1) worst.buried = std::max(worst.buried, s.buried);
    worst.extra = std::max(worst.extra, s.extra);
    worst.frames += s.frames;
    worst.plants += s.plants;
}

static void walks() {
    for (auto& land : lands()) for (const Gait& gait : {kWalk, kRun}) for (double ratio : {.6, .8, 1., 1.3, 1.6}) for (int way = 0; way < 3; ++way) for (auto& c : clocks()) {
        const double speed = gait.speed * ratio, heading = way == 0 ? 0 : way == 1 ? 180 : 90;
        chapter = land.name + (gait.speed > 200 ? ", course" : ", marche") + " a " + std::to_string(int(speed)) + " cm/s" + (way == 0 ? ", en montant, " : way == 1 ? ", en descendant, " : ", de travers, ") + c.name;
        const Trip trip{land, {way == 0 ? -150. : way == 1 ? 750. : 300., 0, 0}, gait, way == 2 ? 3 : land.rise + land.slope > 0 ? 900 / speed + .5 : 6, [&](double) { return Order{speed, heading, heading, gait.speed}; }, {}};
        const Seen s = travel(trip, c);
        // Au-delà de 6 m/s dans des marches de 30 cm, il en passe vingt par seconde : aucune jambe ne suit. On borne ce qui dépasse.
        const bool mad = land.rise > 20 && speed > 600 && way == 0;
        sound(s, land.rise > 0, mad ? 6000 : land.rise > 0 && way < 2 ? 1200 : land.slope > 30 ? 900 : 750, mad ? 6 : 1);
        most(s.missing, .5, "un appui hors d'atteinte");
        // Descendre des marches de 30 cm deux par deux demande une jambe plus longue : le pied tendu reste au-dessus.
        if (speed < 300) most(s.hover, land.rise <= 20 ? 2.5 : ratio < 1.5 ? 14 : 22, "un appui flotte");
        // Des appuis, il y en a : sans quoi rien n'aurait glissé non plus.
        least(s.plants, trip.length * speed / 1000, "trop peu d'appuis");
        // L'animation pose le pied : il reste où il s'est posé, quelle que soit l'allure du corps. À 1,6 fois, il refait un pas en route.
        const bool steps = land.rise > 0, run = gait.speed > 200, far = ratio > 1.5, coarse = c.rate <= 30;
        if (s.stances > 1) {
            least(s.kept, steps ? far ? .5 : run ? .7 : .8 : far ? .7 : .9, "pas plante quand l'animation se pose");
            // Sans correction, il glisserait de `free` à chaque appui. Dans des marches, la pose se rattrape aussi sur la contremarche.
            const double free = std::fabs(1 - ratio) * gait.speed * gait.cycle * gait.stance;
            if (!far) most(s.skid, steps ? 2.5 + .4 * free : 2 + .2 * free, "le pied glisse pendant l'appui de l'animation");
        }
        // À 30 images par seconde, le pied court 15 cm entre deux images : on ne lui demande pas la même finesse.
        if (steps && !mad) most(s.stub, coarse && run && ratio < .9 ? 10 : 3, "pointe posee dans une contremarche");
        if (!far) { most(s.shakes, coarse ? 6 : 2, "le pied tremble"); most(s.shake, !coarse ? 3 : land.rise > 20 && ratio > 1.1 ? 9 : 5, "le pied tremble fort"); }
        if (land.rise + land.slope <= 0) most(s.dip, coarse ? 2.5 : 1, "le talon fait une bosse en partant");
        if (ratio < 1.1 && ratio > .9 && land.rise <= 0) least(s.planted / 2. / s.frames, gait.stance * .9, "l'appui ne dure pas");
    }
}

// Une caisse n'est pas une marche, même quand le corps court contre elle.
static void crates() {
    for (double tall : {60., 80., 150.}) for (const Gait& gait : {kWalk, kRun}) for (auto& c : clocks()) {
        chapter = "caisse de " + std::to_string(int(tall)) + " cm, " + (gait.speed > 200 ? "course, " : "marche, ") + c.name;
        Trip trip{{"caisse", 0, 0, 0, tall}, {0, 0, 0}, gait, 5, [&](double) { return Order{gait.speed, 0, 0, gait.speed}; }, {}};
        trip.stop = 266;
        trip.watch = [&](const Frame& f) { for (const Plant& p : f.stance.foot) most(p.ankle.x, 300, "un pied dans la caisse"); };
        const Seen s = travel(trip, c);
        most(s.above, 12, "un pied attire par la caisse");
        most(s.slip, 1, "un appui glisse");
        most(s.extra, 900, "un pied saute");
    }
    // En garde, le pied avant à 42 cm et la caisse à 36 : il se pose devant elle, pas dessus.
    for (double tall : {60., 80.}) {
        chapter = "garde devant une caisse";
        const Land land{"caisse", 0, 0, 0, tall};
        Footing f;
        Pace p;
        p.dt = 1 / 60.;
        p.at = {264, 0, 0};
        for (int i = 0; i < 2; ++i) { p.foot[i].length = 88; p.foot[i].hip = {264, i ? 10. : -10., 84}; p.foot[i].ankle = {i ? 306. : 254., i ? 10. : -10., 9}; }
        Stance o;
        for (int n = 0; n < 60; ++n) {
            for (int i = 0; i < 2; ++i) {
                const auto probe = f.probe(i, p);
                p.foot[i].ground = land.cast(probe.under);
                p.foot[i].ahead = land.cast(probe.ahead);
                p.foot[i].front = land.cast(probe.front);
            }
            o = f.step(p);
        }
        most(o.foot[1].ankle.x, 300 - 13, "pied avant dans la caisse");
        most(o.foot[1].ankle.z, 10, "pied avant sur la caisse");
        check(o.foot[0].planted && o.foot[1].planted, "garde sans appui");
    }
}

static void manners() {
    struct Way { const char* name; Gait gait; double length, extra; std::function<Order(double)> order; };
    const auto stroll = [](double way, double yaw) { return Order{150, way, yaw, 150}; };
    const std::vector<Way> ways = {
        {"arrets et departs", kWalk, 6, 900, [=](double t) { return std::fmod(t, 1.5) < .8 ? stroll(0, 0) : Order{}; }},
        {"course, arrets et departs", kRun, 6, 900, [](double t) { return std::fmod(t, 1.4) < .7 ? Order{500, 0, 0, 500} : Order{}; }},
        {"demi-tours", kWalk, 6, 1100, [=](double t) { const double yaw = clamp((std::fmod(t, 3) - 1) * 540, 0, 180) + clamp((std::fmod(t, 3) - 2.4) * 540, 0, 180); return stroll(yaw, yaw); }},
        {"course, demi-tours", kRun, 6, 1100, [](double t) { const double yaw = std::fmod(t, 2) < 1 ? 0 : 180; return Order{500, yaw, clamp((std::fmod(t, 2) - 1) * 720, 0, 180) - clamp((.25 - std::fmod(t, 2)) * 720, 0, 180), 500}; }},
        {"en rond", kWalk, 6, 750, [=](double t) { return stroll(90 * t, 90 * t); }},
        {"combat : tourne autour d'une cible", kWalk, 6, 900, [=](double t) { return stroll(90 * t + 90, 90 * t); }},
        {"combat : a reculons et de biais", kWalk, 6, 900, [=](double t) { return stroll(t < 2 ? 180 : t < 4 ? 135 : -60, 0); }},
        {"sauts en courant", kRun, 6, 1500, [](double t) { Order o{500, t < 3 ? 0. : 180., t < 3 ? 0. : 180., 500}; o.jump = std::fmod(t, 1.2) > .8; return o; }},
        {"sauts sur place", kWalk, 6, 900, [](double t) { Order o; o.jump = std::fmod(t, 1.2) > .6; return o; }},
        {"esquives", kWalk, 6, 1500, [=](double t) { const double u = std::fmod(t, 1.5); Order o = stroll(0, 0); if (u > .7 && u < 1.05) { o.dash = true; o.speed = 1100; o.way = t < 3 ? 90 : 180; } return o; }},
        {"teleportations", kWalk, 6, 750, [=](double t) { Order o = stroll(90, 90); o.blink = std::fmod(t, 1) > .7; return o; }},
        {"debout", kWalk, 3, 400, [](double) { return Order{}; }},
        {"debout, tourne doucement", kWalk, 6, 600, [](double t) { Order o; o.yaw = 90 * t; return o; }},
        {"debout, tourne vite", kWalk, 6, 1100, [](double t) { Order o; o.yaw = 360 * std::sin(t); return o; }},
    };
    for (auto& land : lands()) for (auto& way : ways) for (auto& c : clocks()) {
        chapter = land.name + ", " + way.name + ", " + c.name;
        double flying = 0, clear[2] = {0, 0};
        Trip trip{land, {way.gait.speed > 200 ? 20. : 250., 0, 0}, way.gait, way.length, way.order, {}};
        trip.watch = [&](const Frame& f) {
            const bool away = f.air || f.order.dash;
            flying = away ? flying + f.dt : 0;
            for (int i = 0; i < 2; ++i) {
                const Plant& p = f.stance.foot[i];
                check(!away || !p.planted, "un pied en l'air garde son appui");
                // En l'air, l'animation reprend ses jambes, sauf si le sol est déjà sous le pied.
                clear[i] = f.air && f.pace.at.z > land.at(f.pace.foot[i].ankle.x) + 3 ? clear[i] + f.dt : 0;
                if (flying > .25) { most(p.weight, .1, "le sol pese encore en l'air"); most(angle(p.tilt), 5 * kRad, "pied incline par un sol qu'il ne touche pas"); }
                if (clear[i] > .25) most(off(p.ankle, f.pace.foot[i].ankle), 2, "la jambe n'est pas rendue a l'animation");
                if (f.order.blink && f.stance.foot[i].planted) most(off(p.ankle, f.pace.foot[i].ankle), 60, "un pied reste derriere la teleportation");
            }
        };
        const Seen s = travel(trip, c);
        const bool hard = land.rise > 20 || land.slope > 30;
        sound(s, land.rise > 0, hard ? 2 * way.extra : land.rise > 0 ? 1.5 * way.extra : way.extra, land.rise > 0 && way.gait.speed > 200 ? 2 : 1);
        if (std::string(way.name).compare(0, 6, "debout") == 0) least(s.planted, s.frames, "debout sans appui");
        if (std::string(way.name) == "debout") most(s.plants, 2, "un pied hesite au repos");
        if (std::string(way.name) == "debout, tourne doucement") {
            most(s.loose, 2, "les deux pieds en l'air a la fois");       // la première image ne sait pas encore
            least(s.plants, 2 * 540 / 60, "les pieds ne suivent pas le corps");
        }
    }
}

// Le détail des règles d'appui, une à une.
static void rules() {
    chapter = "appuis";
    const Settings s;
    const auto stand = [](double dt) {
        Pace p;
        p.dt = dt;
        for (int i = 0; i < 2; ++i) {
            Tread& f = p.foot[i];
            f.hip = {0, i ? 10. : -10., 87};
            f.ankle = {0, i ? 10. : -10., 9};
            f.length = 88;
            f.ground = {true, {0, i ? 10. : -10., 0}, kUp};
        }
        return p;
    };
    const double dt = 1 / 60.;
    {   // Un trottoir sous un seul pied : il s'y pose, l'autre garde son sol, le bassin ne bouge pas.
        Footing f;
        Pace p = stand(dt);
        p.foot[1].ground.point.z = 12;
        Stance o;
        for (int n = 0; n < 60; ++n) o = f.step(p);
        same(o.foot[1].ankle.z, 21, 1e-6, "pied sur le trottoir");
        same(o.foot[0].ankle.z, 9, 1e-6, "pied sur la chaussee");
        most(-o.hips, 1, "bassin descendu pour rien");
        p.foot[1].ground.point.z = -20;
        f.reset();
        for (int n = 0; n < 120; ++n) o = f.step(p);
        same(o.foot[1].ankle.z, -11, 1e-6, "pied dans le creux");
        least(-o.hips, 10, "le bassin doit descendre vers le pied le plus bas");
        // Le vide : le pied reste à hauteur du corps au lieu de chercher le fond.
        p.foot[1].ground.hit = false;
        f.reset();
        for (int n = 0; n < 60; ++n) o = f.step(p);
        same(o.foot[1].ankle.z, 9, 1e-6, "pied au-dessus du vide");
        check(!o.foot[1].planted && o.foot[0].planted, "appui pris sur du vide");
    }
    {   // La pente incline le pied, jusqu'à la borne.
        for (double slope : {0., 15., 29., 50.}) {
            Footing f;
            Pace p = stand(dt);
            for (Tread& t : p.foot) t.ground.normal = unit({-std::sin(slope * kRad), 0, std::cos(slope * kRad)}, kUp);
            Stance o;
            for (int n = 0; n < 90; ++n) o = f.step(p);
            const Vec sole = o.foot[0].tilt * Vec{1, 0, 0};
            same(std::asin(sole.z) / kRad, std::min(slope, s.tilt), 1e-3, "inclinaison du pied face a la pente");
            check(whole(o.foot[0].tilt), "inclinaison qui n'est pas une rotation");
        }
    }
    {   // Le corps tourne sur un pied planté dans la pente : la semelle reste à plat sur elle, et le pied garde son cap.
        Footing f;
        Pace p = stand(dt);
        const Vec n = unit({-std::sin(20 * kRad), 0, std::cos(20 * kRad)}, kUp);
        for (Tread& t : p.foot) { t.ankle.y = t.ground.point.y = t.hip.y = 0; t.ground.normal = n; }
        Stance o;
        for (int k = 0; k < 120; ++k) { p.yaw = clamp((k - 30) * .5, 0, 30) * kRad; o = f.step(p); }
        check(o.foot[0].planted, "appui perdu a trente degres");
        most(off(o.foot[0].tilt * kUp, n), 1e-3, "semelle decollee de la pente quand le corps tourne");
        // Animée au lacet des hanches, la pointe montre encore X une fois corrigée.
        const Vec toe = o.foot[0].tilt * (around(kUp, p.yaw) * Vec{1, 0, 0});
        most(std::fabs(toe.y), 1e-3, "le pied plante suit le corps");
    }
    {   // Retombé de travers sur un trou : le bassin n'y descend pas d'un coup, il attend que le sol reprenne son poids.
        Footing f;
        Pace p = stand(1 / 30.);
        p.foot[1].ground.point.z = -40;
        p.grounded = false;
        for (int k = 0; k < 30; ++k) f.step(p);
        p.grounded = true;
        double deep = 0;
        for (int k = 0; k < 60; ++k) {
            const double last = deep;
            deep = -f.step(p).hips;
            most((deep - last) * 30, k ? .95 * Settings().climb : 30, "le bassin tombe a la reception");  // moins vite que sa limite : le poids le retient
        }
        least(deep, 25, "le bassin n'accompagne pas le pied dans le trou");
    }
    {   // La pente tourne sous le pied : il suit en douceur. Et un pied levé garde sa hauteur au-dessus d'elle.
        Footing f;
        Pace p = stand(dt);
        double last = 0, turned = 0;
        for (int n = 0; n < 90; ++n) {
            for (Tread& t : p.foot) t.ground.normal = n < 30 ? kUp : unit({0, std::sin(25 * kRad), std::cos(25 * kRad)}, kUp);
            p.foot[0].ankle.z = n < 45 ? 9 : 29;
            const Stance o = f.step(p);
            const double now = angle(o.foot[1].tilt);
            most(std::fabs(now - last), 8 * dt, "le pied change d'inclinaison d'un coup");
            turned = last = now;
            if (n == 30) { Footing g; same(angle(g.step(p).foot[1].tilt), 25 * kRad, 1e-3, "premiere image a plat sur une pente"); }
            if (n == 89) same(o.foot[0].ankle.z, 20 + 9 / std::cos(25 * kRad), 1e-3, "pied leve au-dessus d'une pente");
        }
        same(turned, 25 * kRad, 1e-3, "inclinaison finale");
    }
    {   // Un plancher qui monte emporte le pied ; un plancher qui disparaît le libère.
        Footing f;
        Pace p = stand(dt);
        Stance o;
        for (int n = 0; n < 120; ++n) {
            p.at.z = n * 2.;
            for (Tread& t : p.foot) { t.ground.point.z = p.at.z; t.hip.z = p.at.z + 87; t.ankle.z = p.at.z + 9; }
            o = f.step(p);
            if (n > 2) check(o.foot[0].planted, "appui perdu sur un plancher qui monte");
            same(o.foot[0].ankle.z, p.at.z + 9, 1e-6, "pied enfonce dans le plancher qui monte");
        }
        p.foot[0].ground.hit = false;
        o = f.step(p);
        check(!o.foot[0].planted && o.foot[1].planted, "appui garde sur du vide");
    }
    {   // Téléporté plus bas, avec des rayons partis de l'ancienne place : le pied suit le corps, sans rien garder d'avant.
        Footing f;
        Pace p = stand(dt);
        for (int n = 0; n < 20; ++n) f.step(p);
        p.at = {900, 0, -40};
        for (Tread& t : p.foot) { t.hip += p.at; t.ankle += p.at; }
        const Stance o = f.step(p);
        most(off(o.foot[0].ankle, p.foot[0].ankle), 1e-9, "pied reste a l'ancienne place");
        check(!o.foot[0].planted, "appui garde apres une teleportation");
        same(f.probe(0, p).under.from.x, 900, 1e-9, "rayon lance de l'ancienne place");
    }
    {   // Écart : sur place, neuf centimètres ; en marche, dix-huit.
        for (double speed : {0., 150.}) {
            Footing f;
            Pace p = stand(dt);
            p.velocity = {speed, 0, 0};
            const double bound = speed > 0 ? s.slip : s.slip / 2;
            double away = 0, kept = 0;
            for (int n = 0; n < 200; ++n) {
                const double shift = n < 20 ? 0 : std::min(30., (n - 20) * .5);
                // L'animation garde le pied presque immobile au sol, et s'en éloigne peu à peu.
                p.at = {speed * n * dt, 0, 0};
                for (Tread& t : p.foot) { t.hip.x = p.at.x; t.ankle.x = shift; t.ground.point.x = shift; }
                const Stance o = f.step(p);
                if (n < 15) continue;
                if (o.foot[0].planted) kept = std::max(kept, std::fabs(o.foot[0].ankle.x - shift));
                away = std::max(away, std::fabs(o.foot[0].ankle.x - shift));
                if (speed > 0 && p.at.x > 60) break;
            }
            most(kept, bound + .6, "un pied trop loin reste plante");
            if (speed <= 0) least(away, bound - .6, "un pied lache trop tot");
        }
    }
    {   // Rotation sur place : rien avant trente-cinq degrés, puis un pied, puis l'autre.
        Footing f;
        Pace p = stand(dt / 4);
        for (Tread& t : p.foot) { t.ankle.y = t.ground.point.y = 0; t.hip.y = 0; }  // pieds sous l'axe : seul l'angle compte
        double first = -1, second = -1, faced = 0;
        for (int n = 0; n < 1600; ++n) {
            p.yaw = std::max(0, n - 10) * .05 * kRad;
            const Stance o = f.step(p);
            if (n < 5) continue;
            check(o.foot[0].planted || o.foot[1].planted, "aucun pied au sol pendant la rotation");
            const double facing = 2 * std::atan2(o.foot[0].tilt.z, o.foot[0].tilt.w) + p.yaw;
            if (n > 5) most(std::fabs(facing - faced), 3 * kRad, "un pied qui reprend appui tourne d'un coup");
            faced = facing;
            const double degrees = p.yaw / kRad;
            if (first < 0 && !o.foot[0].planted) first = degrees;
            if (second < 0 && !o.foot[1].planted) second = degrees;
        }
        same(first, s.twist, .5, "premier pied qui se replace");
        least(second, first + .2, "second pied trop tot");
        most(second, first + 5, "second pied trop tard");
    }
    {   // Seul pied au sol, l'autre levé par l'animation : il tient plus longtemps, mais pas à n'importe quel prix.
        for (double degrees : {60., 80.}) for (double shift : {0., 15., 30.}) {
            Footing f;
            Pace p = stand(dt);
            p.foot[1].ankle.z = 40;
            Stance o;
            for (int n = 0; n < 130; ++n) {
                const double part = clamp((n - 10) / 110., 0, 1);
                p.yaw = shift > 0 ? 0 : degrees * part * kRad;
                p.foot[0].ankle = Vec{shift * part, 0, 9} + around(kUp, p.yaw) * Vec{0, -10, 0};
                o = f.step(p);
                if (n == 5) check(o.foot[0].planted, "appui sur un seul pied");
                if (!o.foot[0].planted && n > 5) break;
            }
            check(o.foot[0].planted == (shift > 0 ? shift < 20 : degrees < 70), "seul pied au sol, ecart ou angle", shift, degrees);
        }
    }
    {   // Un pied que l'animation traîne vers l'avant au ras du sol n'est pas un appui.
        Footing f;
        Pace p = stand(dt);
        p.velocity = {150, 0, 0};
        for (int n = 0; n < 20; ++n) {
            p.at.x = 150 * n * dt;
            for (Tread& t : p.foot) { t.hip.x = p.at.x; t.ankle.x = 400 * n * dt - 60; t.ankle.z = 10; }
            check(!f.step(p).foot[0].planted, "pied traine pris pour un appui");
        }
    }
    {   // Le corps avance, le pied reste : le talon se lève, la pointe garde le sol. Tourné d'un quart, pour que les axes comptent.
        Footing f;
        Pace p = stand(dt);
        const Quat turn = around(kUp, p.yaw = 90 * kRad);
        p.velocity = turn * Vec{150, 0, 0};
        double heel = 0;
        for (int n = 0; n < 60; ++n) {
            const double ahead = std::min(64., n * 2.5);
            p.at = turn * Vec{ahead, 0, 0};
            for (int i = 0; i < 2; ++i) { p.foot[i].hip = p.at + turn * Vec{0, i ? 10. : -10., 87}; p.foot[i].ankle = turn * Vec{std::max(0., ahead - 45), i ? 10. : -10., 9}; p.foot[i].ground.point = flat(p.foot[i].ankle); }
            const Stance o = f.step(p);
            if (!o.foot[0].planted) continue;
            const double up = o.foot[0].ankle.z - 9;
            const Vec toe = o.foot[0].ankle + o.foot[0].tilt * (turn * Vec{16, 0, -9});
            heel = std::max(heel, up);
            if (up > 1) most(std::fabs(toe.z), .5, "la pointe quitte le sol ou y entre");
        }
        least(heel, 2.5, "le talon ne se leve pas");
    }
    {   // Un pied qui se replace se lève au lieu de traîner.
        Footing f;
        Pace p = stand(dt);
        double top = 0;
        for (int n = 0; n < 120; ++n) {
            p.yaw = (n < 20 ? 0 : 80) * kRad;
            for (int i = 0; i < 2; ++i) p.foot[i].ankle = around(kUp, p.yaw) * Vec{0, i ? 10. : -10., 9};
            const Stance o = f.step(p);
            for (const Plant& foot : o.foot) if (!foot.planted) top = std::max(top, foot.ankle.z - 9);
        }
        least(top, 2, "pied replace sans se lever");
    }
    {   // Le pied passe au-dessus du nez de marche, et sans rayon devant il attend contre la marche au lieu d'y entrer.
        for (bool rays : {true, false}) for (auto& c : clocks()) {
            chapter = std::string("nez de marche ") + (rays ? "vu, " : "non vu, ") + c.name;
            Trip trip{{"marches", 0, 17, 30}, {-100, 0, 0}, kWalk, 6, [](double) { return Order{150, 0, 0, 150}; }, {}};
            trip.rays = rays;
            const Seen seen = travel(trip, c);
            most(seen.slip, 1, "un appui glisse");
            most(seen.buried, rays ? 1 : 3, "pied dans la marche");
            most(seen.extra, 1300, "un pied saute");
        }
    }
}

// ---------------------------------------------------------------- jambe

static void legs() {
    chapter = "jambe";
    const Settings s;
    const Leg leg{{0, 0, 87}, {12, 0, 47}, {0, 0, 8}};
    const double a = off(leg.knee, leg.hip), b = off(leg.ankle, leg.knee);
    Reach r = reach(leg, leg.ankle, pole(leg, {1, 0, 0}), s);
    most(angle(r.thigh) + angle(r.calf), 1e-6, "rien a corriger, et pourtant");
    r = reach(leg, {20, 5, 25}, pole(leg, {1, 0, 0}), s);
    most(r.missing, 1e-9, "but manque");
    same(r.ankle.x, 20, 1e-9, "cheville");
    least(r.knee.x, 20, "genou du mauvais cote");
    r = reach(leg, {0, 0, -60}, pole(leg, {1, 0, 0}), s);
    same(off(r.ankle, leg.hip), s.stretch * (a + b), 1e-9, "jambe tendue");
    same(r.missing, 147 - s.stretch * (a + b), 1e-9, "ce qui manque");
    r = reach(leg, {0, 0, 86}, pole(leg, {1, 0, 0}), s);
    same(off(r.ankle, leg.hip), s.fold * (a + b), 1e-9, "jambe repliee");
    // Le but fait le tour de la jambe : le genou suit sans claquer.
    Vec knee;
    for (int n = 0; n <= 720; ++n) {
        const double t = n * .5 * kRad;
        r = reach(leg, {35 * std::cos(t), 35 * std::sin(t), 25}, pole(leg, {1, 0, 0}), s);
        if (n) most(off(r.knee, knee), 1.5, "le genou claque");
        knee = r.knee;
        most(r.missing, 1e-9, "but manque en rond");
    }
    // Animation presque droite : un cheveu de travers ne décide pas du côté du genou.
    for (double hair : {-.2, 0., .2}) {
        const Leg straight{{0, 0, 88}, {hair, hair, 44}, {0, 0, 0}};
        r = reach(straight, {0, 0, 20}, pole(straight, {1, 0, 0}), s);
        least(r.knee.x, 20, "genou parti au hasard");
        most(std::fabs(r.knee.y), 5, "genou de travers");
    }
    // Des jambes et des buts impossibles.
    const Vec odd[] = {{0, 0, 0}, {0, 0, 1e-12}, {0, 0, -50}, {3, 1, -80}, {1e8, 0, 0}, {0, 0, 1e300}, {5, 5, 5}, {INFINITY, 0, 0}, {0, NAN, 0}};
    for (auto& hip : odd) for (auto& k : odd) for (auto& ankle : odd) for (auto& goal : odd) for (auto& p : {Vec{}, Vec{1, 0, 0}, Vec{0, 0, -1}, Vec{NAN, 0, 0}}) {
        const Leg l{hip, k, ankle};
        r = reach(l, goal, p, s);
        check(whole(r.thigh) && whole(r.calf), "rotation fausse");
        if (!sane(hip) || !sane(k) || !sane(ankle)) continue;
        check(finite(r.knee) && finite(r.ankle) && std::isfinite(r.missing), "jambe impossible, valeur sans fin");
        const double size = 1 + off(hip, k) + off(k, ankle);
        most(std::fabs(length(r.thigh * (k - hip)) - off(hip, k)), 1e-9 * size, "cuisse impossible allongee");
    }
}

// ---------------------------------------------------------------- ressort

static void springs() {
    chapter = "ressort";
    for (double halflife : {.02, .07, .3}) {
        Spring1 a{1, 0};
        a.step(0, halflife, halflife);
        same(a.at, .5, 1e-9, "demi-vie");
        // Une seconde d'un coup, ou en mille pas inégaux : le même endroit.
        Spring big{{3, -2, 8}, {40, 0, -900}}, small = big;
        std::mt19937 dice(3);
        double left = .2;
        big.step({1, 1, 1}, halflife, left);
        while (left > 1e-9) { const double dt = std::min(left, std::uniform_real_distribution<double>(0, .001)(dice)); small.step({1, 1, 1}, halflife, dt); left -= dt; }
        most(off(big.at, small.at) + off(big.speed, small.speed), 1e-5, "le pas change le chemin");
        Spring1 rest{1, 0};
        for (int n = 0; n < 200; ++n) { const double before = rest.at; rest.step(0, halflife, .005); check(rest.at >= 0 && rest.at <= before, "rebond", rest.at, before); }
        Spring1 pushed;
        pushed.kick(Spring1::impulse(4, halflife));
        double top = 0;
        for (int n = 0; n < 4000; ++n) { pushed.step(0, halflife, halflife / 1000); top = std::max(top, pushed.at); }
        same(top, 4, 1e-3, "elan");
    }
    Spring1 s{5, 2};
    s.step(0, .1, 0);
    check(s.at == 5 && s.speed == 2, "un pas nul bouge");
    s.step(0, .1, 1);
    most(std::fabs(s.at) + std::fabs(s.speed), 1e-3, "une seconde d'un coup");
    s = {5, 2};
    s.step(7, 0, .01);
    check(s.at == 7 && s.speed == 0, "demi-vie nulle");
}

// ---------------------------------------------------------------- marches, poids, coups, hanches

static void lifts() {
    for (auto& c : clocks()) {
        chapter = std::string("marches avalees, ") + c.name;
        const Settings s;
        Lift lift;
        double x = -50, shown = 0, low = 0;
        const Land stairs{"", 0, 17, 30};
        for (bool first = true; x < 700; first = false) {
            const double dt = c.next(), v = 300;
            x += v * dt;
            const double d = lift.step(dt, true, {x, 0, stairs.at(x)}, kUp), z = stairs.at(x) + d;
            if (!first) most(std::fabs(z - shown), 400 * dt, "le corps visible saute");
            if (!first) least(z, shown - 1e-9, "le corps visible redescend");
            shown = z;
            low = std::min(low, d);
        }
        least(low, -s.step, "decalage trop grand");
        least(-low, 5, "marche non adoucie");
        for (double t = 0; t < .4; t += .01) low = lift.step(.01, true, {x, 0, stairs.at(x)}, kUp);
        most(std::fabs(low), .05, "decalage qui reste");

        // Une pente n'est pas une marche, même raide, même à pleine vitesse ; un saut non plus.
        for (double slope : {10., 40., -40.}) {
            lift.reset();
            const Vec n = unit({-std::sin(slope * kRad), 0, std::cos(slope * kRad)}, kUp);
            x = -100;
            for (int i = 0; i < 100; ++i) {
                x += 700 * c.next();
                const double in = clamp(x, 0, 400);
                most(std::fabs(lift.step(.016, true, {x, 0, in * std::tan(slope * kRad)}, in > 0 && in < 400 ? n : kUp)), 1e-9, "pente prise pour une marche");
            }
        }
        lift.reset();
        for (int i = 0; i < 30; ++i) most(std::fabs(lift.step(.016, i == 0 || i > 20, {0, 0, i < 20 ? i * 7. : 40.}, kUp)), 1e-9, "saut absorbe");
        lift.step(.016, true, {0, 0, 80}, kUp);
        most(std::fabs(lift.step(.016, true, {900, 0, 120}, kUp)), 1e-9, "teleportation adoucie");
        // Un étage d'un coup, à la verticale, n'est pas une marche ; quarante centimètres, si.
        most(std::fabs(lift.step(.016, true, {900, 0, 270}, kUp)), 1e-9, "etage adouci");
        same(lift.step(.016, true, {900, 0, 310}, kUp), -40, 1e-9, "marche avalee par la capsule");
        lift.step(.016, false, {900, 0, 311}, kUp);
        most(std::fabs(lift.step(.016, false, {900, 900, 311}, kUp)), 1e-9, "teleporte en l'air, un decalage reste");
        // Exact : la même marche, le même temps, en un pas ou en cent.
        Lift once, often;
        for (Lift* l : {&once, &often}) { l->step(.01, true, {}, kUp); l->step(.01, true, {0, 0, 30}, kUp); }
        const double one = once.step(.1, true, {0, 0, 30}, kUp);
        double many = 0;
        for (int i = 0; i < 100; ++i) many = often.step(.001, true, {0, 0, 30}, kUp);
        same(many, one, 1e-9, "le pas change le decalage");
    }
}

static void weights() {
    const Settings s;
    for (auto& c : clocks()) {
        chapter = std::string("poids, ") + c.name;
        for (double yaw : {0., 2.5}) {
            const Quat turn = around(kUp, yaw);
            Weight w;
            Heft h;
            double top = 0;
            // Départ, allure constante, virage à droite, arrêt : le haut du corps va toujours du côté de l'accélération.
            for (double t = 0; t < 4;) {
                const double dt = c.next();
                t += dt;
                const double around_z = t < 2 ? 0 : std::min(t - 2, 1.) * 3, speed = t < 3.2 ? std::min(500., t * 1500) : std::max(0., 500 - (t - 3.2) * 2000);
                h = w.step(dt, true, turn * (around(kUp, around_z) * Vec{speed, 0, 0}), yaw + around_z);
                const Vec head = quat(h.lean) * kUp;
                top = std::max(top, std::acos(clamp(head.z, -1, 1)));
                if (t > .15 && t < .3) least(head.x, .03, "ne se penche pas en partant");
                if (t > 1.5 && t < 2) most(std::acos(clamp(head.z, -1, 1)), .1 * kRad, "penche a vitesse constante");
                if (t > 2.4 && t < 3) least(head.y, .03, "ne se penche pas dans le virage");
                if (t > 3.35 && t < 3.44) most(head.x, -.03, "ne se retient pas en s'arretant");
            }
            most(top, s.lean * 1.0001 * kRad, "trop penche");
            least(top, 3 * kRad, "a peine penche");
        }
        // Réception : rien pour un pas, un peu après un saut, tout après une grande chute, et l'on se relève.
        double last = 0;
        for (double fall : {200., 420., 800., 3000.}) {
            Weight w;
            for (int i = 0; i < 10; ++i) w.step(.016, false, {0, 0, -fall * i / 9}, 0);
            double deep = 0, t = 0, end = 0;
            while (t < .6) { const double dt = c.next(); t += dt; end = w.step(dt, true, {}, 0).dip; deep = std::min(deep, end); check(end <= 0, "rebond a la reception", end); }
            most(-deep, s.dip + 1e-9, "trop ecrase");
            least(-deep, last * (fall > 2000 ? 1 : 1.5), "une chute plus haute ne pese pas plus");
            if (fall < 250) most(-deep, 1e-9, "ecrase par un simple pas");
            most(-end, .1, "ne se releve pas");
            last = std::max(.5, -deep);
        }
        Weight w;
        for (int i = 0; i < 60; ++i) least(w.step(.016, i % 2, {0, 0, i % 2 ? 0. : -3000.}, 0).dip, -s.dip, "ecrase par des chutes a la file");
        least(last, s.dip * .8, "grande chute sans effet");
    }
}

static void blows() {
    const Settings s;
    for (auto& c : clocks()) for (double yaw : {0., 1.9}) {
        chapter = std::string("coups recus, ") + c.name;
        // D'où vient le coup, dans le repère du corps, et ce que le dos doit faire.
        struct Row { const char* name; Vec way; };
        std::vector<Angles> peaks;
        for (const Row& row : {Row{"de face", {-1, 0, 0}}, Row{"de dos", {1, 0, 0}}, Row{"de gauche", {0, 1, 0}}, Row{"de droite", {0, -1, 0}}}) {
            Flinch f;
            f.hit(around(kUp, yaw) * row.way, 1);
            Angles peak;
            Vec hips;
            double tilt = 0, last = 0;
            for (double t = 0; t < .6;) {
                const double dt = c.next();
                t += dt;
                const Jolt j = f.step(dt, yaw, 0);
                const double now = std::acos(clamp((quat(j.back) * kUp).z, -1, 1));
                most(std::fabs(now - last), 20 * dt, "le dos saute");
                last = now;
                if (now > tilt) { tilt = now; peak = j.back; hips = j.hips; }
            }
            least(dot(quat(peak) * kUp, row.way), .1, std::string("le dos ne part pas avec le coup ") + row.name);
            if (row.way.y != 0) same(peak.yaw > 0, row.way.y > 0, 0, std::string("les epaules tournent a l'envers, coup ") + row.name);  // vers où va le coup
            least(dot(hips, row.way), 2, std::string("le bassin ne recule pas, coup ") + row.name);
            most(length(hips), s.recoil, "bassin trop loin");
            most(last, .1 * kRad, "ne revient pas");
            for (auto& p : peaks) least(std::fabs(p.pitch - peak.pitch) + std::fabs(p.roll - peak.roll), 5 * kRad, "deux coups opposes, meme reponse");
            peaks.push_back(peak);
        }
        // Vingt coups par seconde, de partout.
        Flinch f;
        std::mt19937 dice(9);
        std::uniform_real_distribution<double> any(-1, 1);
        double next = 0, left = 0;
        Jolt j;
        for (double t = 0; t < 3.6;) {
            const double dt = c.next();
            t += dt;
            for (; next < 3 && next < t; next += .05) f.hit(std::fmod(t, 1) < .5 ? Vec{-1, 0, 0} : Vec{any(dice), any(dice), any(dice)}, 1);
            j = f.step(dt, 0, 0);
            left = std::fabs(j.back.pitch) + std::fabs(j.back.roll) + std::fabs(j.back.yaw);
            most(std::max({std::fabs(j.back.pitch), std::fabs(j.back.roll), std::fabs(j.back.yaw)}), s.flinch * kRad, "dos trop plie sous une volee");
            most(length(j.hips), s.recoil, "bassin trop loin sous une volee");
        }
        most(left, .2 * kRad, "ne revient pas apres la volee");
        for (int i = 0; i < 20000; ++i) f.hit({1, 0, 0}, 1);
        for (double t = 0; t < .6; t += .01) j = f.step(.01, 0, 0);
        most(std::fabs(j.back.pitch), .2 * kRad, "ne revient pas apres une pluie de coups");
        // En plein geste, un quart de la réaction, sans marche d'escalier quand le geste commence.
        Flinch calm, busy;
        for (int i = 0; i < 60; ++i) { calm.step(.016, 0, 0); busy.step(.016, 0, 1); }
        calm.hit({-1, 0, 0}, 1);
        busy.hit({-1, 0, 0}, 1);
        same(busy.step(.05, 0, 1).back.pitch / calm.step(.05, 0, 0).back.pitch, s.busy, 1e-3, "reaction en plein geste");
        const double before = calm.step(0, 0, 0).back.pitch;
        same(calm.step(1e-4, 0, 1).back.pitch, before, .01, "le geste coupe la reaction");
    }
}

static void turns() {
    const Settings s;
    for (auto& c : clocks()) {
        chapter = std::string("hanches, ") + c.name;
        struct Row { double way, hips; bool back; };
        for (const Row& r : {Row{0, 0, false}, Row{45, 45, false}, Row{-45, -45, false}, Row{90, 75, false}, Row{-90, -75, false}, Row{135, -45, true}, Row{-135, 45, true}, Row{180, 0, true}, Row{-180, 0, true}}) {
            Turn turn;
            Swing o;
            for (double t = 0; t < 1.5;) { const double dt = c.next(); t += dt; o = turn.step(dt, around(kUp, r.way * kRad) * Vec{300, 0, 0}); }
            same(o.hips / kRad, r.hips, .1, "hanches pour une marche a " + std::to_string(int(r.way)) + " degres");
            same(o.hips + o.back, 0, 1e-12, "le buste quitte la cible");
            check(o.backward == r.back, "marche a reculons", r.way);
            // Les jambes vont bien vers la marche, ou exactement à l'opposé.
            least(dot(around(kUp, o.hips) * Vec{1, 0, 0}, around(kUp, r.way * kRad) * Vec{r.back ? -1. : 1., 0, 0}), .96, "les jambes ne suivent pas");
            for (double t = 0; t < 1.5; t += .01) o = turn.step(.01, {});
            most(std::fabs(o.hips), .01, "arrete, le bassin ne revient pas");
            check(!o.backward, "a reculons sans marcher");
        }
        Turn slow;
        double half = 0;
        for (int i = 0; i < 100; ++i) half = slow.step(.016, {0, 30, 0}).hips;
        same(half / kRad, s.hips / 2, .1, "petite allure, petite rotation");
        // Deux tours complets de la direction, dans les deux sens : rien ne saute, rien ne tourne d'un tour.
        Turn turn;
        double last = 0;
        int flips = 0;
        bool back = false;
        for (double t = 0; t < 8;) {
            const double dt = c.next();
            t += dt;
            const Swing o = turn.step(dt, around(kUp, (t < 4 ? t : 8 - t) * kPi) * Vec{300, 0, 0});
            most(std::fabs(o.hips), s.hips * kRad + 1e-9, "hanches trop tournees");
            most(std::fabs(o.hips - last), 20 * dt, "les hanches sautent");
            last = o.hips;
            flips += o.backward != back;
            back = o.backward;
        }
        check(flips == 8, "changements de sens", flips, 8);
        // Autour du seuil, la marche ne change pas de sens à chaque image.
        flips = 0;
        for (double t = 0; t < 3;) {
            const double dt = c.next();
            t += dt;
            const Swing o = turn.step(dt, around(kUp, (105 + 7 * std::sin(t * 40)) * kRad) * Vec{300, 0, 0});
            flips += o.backward != back;
            back = o.backward;
        }
        most(flips, 1, "hesite au seuil");
        // Près de l'arrêt non plus, quand la vitesse tremble.
        for (double shake : {.5, 2.}) {
            Turn near;
            flips = 0;
            back = false;
            for (double t = 0; t < 5;) {
                const double dt = c.next();
                t += dt;
                const Swing o = near.step(dt, {-20 + shake * std::sin(t * 90), 0, 0});
                flips += o.backward != back;
                back = o.backward;
            }
            most(flips, 1, "hesite pres de l'arret");
        }
        // Un corps qui recule de biais et s'arrête : les hanches reviennent avant que la marche ne change de sens.
        Turn halt;
        for (double t = 0; t < 1; t += .01) halt.step(.01, {-200, 200, 0});
        bool kept = true;
        for (double t = 0; t < 1.5;) {
            const double dt = c.next();
            t += dt;
            const Swing o = halt.step(dt, {});
            check(o.backward || std::fabs(o.hips) < 6 * kRad, "la marche se retourne sous un corps qui s'arrete", o.hips / kRad);
            check(kept || !o.backward, "la marche se retourne encore a l'arret");
            kept = o.backward;
        }
        check(!kept, "a reculons pour toujours");
    }
}

// ---------------------------------------------------------------- repères et volumes

static void frames() {
    chapter = "repere d'Unreal";
    const Vec x{1, 0, 0}, y{0, 1, 0};
    most(off(around(kUp, 90 * kRad) * x, y), 1e-12, "un lacet positif tourne a droite");
    most(off(quat({0, 0, 90 * kRad}) * x, y), 1e-12, "lacet");
    most(off(quat({0, 90 * kRad, 0}) * x, kUp), 1e-12, "un tangage positif leve le nez");
    most(off(quat({90 * kRad, 0, 0}) * y, -kUp), 1e-12, "un roulis positif baisse la droite");
    // FRotator(30, 40, 50).Quaternion() : formule du moteur, recopiée.
    const double p = 15 * kRad, w = 20 * kRad, r = 25 * kRad, sp = std::sin(p), cp = std::cos(p), sy = std::sin(w), cy = std::cos(w), sr = std::sin(r), cr = std::cos(r);
    const Quat q = quat({50 * kRad, 30 * kRad, 40 * kRad});
    same(q.x, cr * sp * sy - sr * cp * cy, 1e-12, "FRotator x");
    same(q.y, -cr * sp * cy - sr * cp * sy, 1e-12, "FRotator y");
    same(q.z, cr * cp * sy - sr * sp * cy, 1e-12, "FRotator z");
    same(q.w, cr * cp * cy + sr * sp * sy, 1e-12, "FRotator w");
    const Quat a = around(kUp, .7), b = around(x, 1.1);
    most(off((a * b) * Vec{1, 2, 3}, a * (b * Vec{1, 2, 3})), 1e-12, "a * b applique b d'abord");
    std::mt19937 dice(4);
    std::uniform_real_distribution<double> any(-1, 1);
    for (int i = 0; i < 2000; ++i) {
        const Vec from = unit({any(dice), any(dice), any(dice)}, x), to = i % 5 == 0 ? -from : i % 5 == 1 ? unit(-from + Vec{1e-8, 0, 1e-9}, x) : unit({any(dice), any(dice), any(dice)}, y);
        const Quat t = between(from, to, beside(from));
        check(whole(t), "rotation au plus court");
        most(off(t * from, to), 2e-6, "rotation qui manque son but");
    }
}

static void volumes() {
    chapter = "volumes";
    const Volume ball = sphere({10, 0, 0}, 5), limb = capsule({0, 0, 0}, {0, 0, 40}, 8), chest = box({0, 0, 100}, {10, 20, 30}, around(kUp, 90 * kRad));
    same(depth({12, 0, 0}, ball), 3, 1e-12, "sphere");
    same(depth({10, 0, 9}, ball), -4, 1e-12, "sphere, dehors");
    same(depth({5, 0, 20}, limb), 3, 1e-12, "capsule");
    same(depth({0, 0, 50}, limb), -2, 1e-12, "capsule, bout");
    same(depth({18, 0, 100}, chest), 2, 1e-12, "boite tournee");
    same(depth({0, 18, 100}, chest), -8, 1e-12, "boite tournee, dehors");
    same(depth({-50, 3, 20}, {50, 3, 20}, limb), 5, 1e-9, "lame dans une cuisse");
    same(depth({-50, 11, 20}, {50, 11, 20}, limb), -3, 1e-9, "lame a cote");
    same(depth({-50, 0, 100}, {50, 0, 100}, chest), 10, 1e-6, "lame dans une boite");
    std::mt19937 dice(8);
    std::uniform_real_distribution<double> any(-40, 40), part(0, 1);
    const auto spot = [&] { return Vec{any(dice), any(dice), any(dice)}; };
    for (int i = 0; i < 3000; ++i) {
        // Segments quelconques, parallèles, réduits à un point, confondus.
        Vec p = spot(), q = spot(), a = spot(), b = spot();
        if (i % 7 == 1) b = a + (q - p) * .5;
        if (i % 7 == 2) q = p;
        if (i % 7 == 3) b = a;
        if (i % 7 == 4) { q = p; b = a; }
        if (i % 7 == 5) { a = p; b = q; }
        if (i % 7 == 6) { a = p + (q - p) * .3; b = p + (q - p) * 2; }
        const Near n = nearest(p, q, a, b);
        double brute = 1e9;
        for (int k = 0; k < 400; ++k) brute = std::min(brute, off(p + (q - p) * part(dice), a + (b - a) * part(dice)));
        for (const Vec& e : {p, q}) for (const Vec& f : {a, b}) brute = std::min(brute, off(e, f));
        most(n.distance, brute + 1e-9, "deux segments plus proches que dit");
        same(off(n.on, n.at), n.distance, 1e-9, "points les plus proches");
        most(nearest(n.on, n.on, p, q).distance + nearest(n.at, n.at, a, b).distance, 1e-6, "point hors de son segment");

        const double margin = part(dice) * 3;
        const Volume all[] = {sphere(a, 20), capsule(a, b, 15), box(a, {20, 12, 30}, unit(b, kUp).x > 0 ? around(unit(b, kUp), 1) : around(kUp, .5))};
        for (const Volume& v : all) {
            const Vec point = i % 11 == 0 ? v.a : p, r = out(point, v, margin);
            check(finite(r), "sortie sans fin");
            if (depth(point, v) > -margin) { same(depth(r, v), -margin, 1e-6, "sorti a la marge"); same(off(r, point), depth(point, v) + margin, v.box && depth(point, v) > 0 ? 1e-6 : 1e-5, "sorti par le plus court"); }
            else most(off(r, point), 0, "point dehors deplace");
            double deep = -1e9;
            for (int k = 0; k <= 60; ++k) deep = std::max(deep, depth(p + (q - p) * (k / 60.), v));
            least(depth(p, q, v), deep - 1e-6, "lame plus enfoncee que dit");
            most(depth(p, q, v), deep + off(p, q) / 60, "lame moins enfoncee que dit");
        }
    }
}

// ---------------------------------------------------------------- données folles

static void chaos() {
    chapter = "donnees folles";
    std::mt19937 dice(20270102);
    std::uniform_real_distribution<double> any(-1, 1), part(0, 1);
    const Settings s;
    Footing footing;
    Lift lift;
    Weight weight;
    Flinch flinch;
    Turn turn;
    Vec at;
    const auto wild = [&](double usual) {
        const double d = part(dice);
        return any(dice) * (d < .9 ? usual : d < .95 ? 1e5 : d < .98 ? 1e8 : d < .99 ? 1e12 : d < .995 ? 1e300 : 0) + (part(dice) < .0005 ? INFINITY : 0);
    };
    const auto vec = [&](double usual) { return Vec{wild(usual), wild(usual), wild(usual)}; };
    // Le plus souvent, un corps presque normal : sinon tout serait refusé à l'entrée et rien ne serait essayé.
    for (int n = 0; n < 200000; ++n) {
        const bool mad = part(dice) < .05;
        const double d = part(dice), dt = d < .1 ? 0 : d < .9 ? part(dice) * .05 : d < .98 ? part(dice) : d < .99 ? -1 : 1e9;
        if (part(dice) < .01) at = vec(5000);
        if (!sane(at)) at = {};
        Pace p;
        p.dt = dt;
        p.grounded = part(dice) < .9;
        p.dashing = part(dice) < .05;
        p.velocity = mad ? vec(500) : Vec{any(dice) * 500, any(dice) * 500, 0};
        if (sane(p.velocity) && dt < 1) at += p.velocity * dt + Vec{0, 0, any(dice) * (part(dice) < .1 ? 45 : 1)};
        p.at = mad ? at + vec(10) : at;
        p.yaw = mad ? wild(4) : any(dice) * 4;
        p.sole = mad ? wild(9) : 9;
        for (int i = 0; i < 2; ++i) {
            Tread& f = p.foot[i];
            f.hip = p.at + Vec{any(dice) * 5, any(dice) * 15, 87};
            f.ankle = p.at + Vec{any(dice) * 60, any(dice) * 20, 9 + part(dice) * (part(dice) < .5 ? 0 : 40)};
            if (mad && part(dice) < .3) f.ankle = vec(100);
            if (mad && part(dice) < .3) f.hip = vec(100);
            f.length = mad ? wild(88) : 88;
        }
        p.lift = mad ? wild(50) : any(dice) * 50;
        for (int i = 0; i < 2; ++i) {
            Tread& f = p.foot[i];
            const auto probe = footing.probe(i, p);
            if (sane(f.ankle)) for (const Ray* r : {&probe.under, &probe.ahead, &probe.front}) check(finite(r->from) && finite(r->to), "rayon lance nulle part");
            f.ground = {part(dice) < .85, probe.under.from, mad ? vec(1) : unit({any(dice), any(dice), 1.5}, kUp)};
            f.ahead = {part(dice) < .85, probe.ahead.from, mad ? vec(1) : unit({any(dice), any(dice), 1.5}, kUp)};
            f.front = {part(dice) < .5, probe.front.from + (probe.front.to - probe.front.from) * part(dice), mad ? vec(1) : unit({any(dice), any(dice), any(dice) * .2}, kUp)};
            f.ground.point.z = mad ? wild(100) : p.at.z + any(dice) * 50;
            f.ahead.point.z = mad ? wild(100) : p.at.z + any(dice) * 80;
        }
        const Stance o = footing.step(p);
        check(std::isfinite(o.hips) && o.hips <= 0 && o.hips >= -s.drop, "bassin hors bornes", o.hips, -s.drop);
        for (int i = 0; i < 2; ++i) {
            const Plant& f = o.foot[i];
            check(finite(f.ankle) && whole(f.tilt), "pied sans fin");
            check(f.weight >= 0 && f.weight <= 1, "poids hors bornes", f.weight);
            if (!sane(p.foot[i].ankle)) continue;
            most(length(flat(f.ankle - p.foot[i].ankle)), 5 * s.slip, "pied loin de l'animation");
            if (!mad) most(std::fabs(f.ankle.z - p.foot[i].ankle.z), 560, "pied loin en hauteur");
        }
        const Vec up = kUp * o.hips;
        const Leg leg{p.foot[0].hip + up, (p.foot[0].hip + p.foot[0].ankle) * .5 + up + Vec{wild(20), 0, 0}, p.foot[0].ankle + up};
        const Reach r = reach(leg, o.foot[0].ankle, pole(leg, vec(1)), s);
        check(whole(r.thigh) && whole(r.calf), "jambe folle");
        const double rise = lift.step(dt, p.grounded, p.at, p.foot[0].ground.normal);
        most(std::fabs(rise), s.step, "marche hors bornes");
        const Heft h = weight.step(dt, p.grounded, p.velocity, p.yaw);
        most(std::fabs(h.lean.pitch) + std::fabs(h.lean.roll), 2 * s.lean * kRad, "penche hors bornes");
        check(h.dip <= 0 && h.dip >= -s.dip, "ecrase hors bornes", h.dip);
        if (part(dice) < .3) flinch.hit(vec(1), wild(1));
        const Jolt j = flinch.step(dt, p.yaw, wild(1));
        most(std::fabs(j.back.pitch) + std::fabs(j.back.roll), 2 * s.flinch * kRad, "coup hors bornes");
        most(length(j.hips), s.recoil, "recul hors bornes");
        most(std::fabs(turn.step(dt, p.velocity).hips), s.hips * kRad + 1e-9, "hanches hors bornes");
    }
}

// ---------------------------------------------------------------- coût

// Tout ce qu'un corps demande à chaque image : poids, coups, hanches, marche, appuis, deux jambes, et huit points de cape sortis de quatre volumes.
static double cost() {
    chapter = "cout";
    const Settings s;
    const Pose p = pose(kWalk, .2, 1, {1, 0, 0});
    const int bodies = 200, frames_count = 100;
    std::vector<Footing> footing(bodies);
    std::vector<Lift> lift(bodies);
    std::vector<Weight> weight(bodies);
    std::vector<Flinch> flinch(bodies);
    std::vector<Turn> turn(bodies);
    double best = 1e9, sum = 0;
    for (int round = 0; round < 12; ++round) {
        const std::clock_t start = std::clock();
        for (int f = 0; f < frames_count; ++f) for (int i = 0; i < bodies; ++i) {
            const size_t n = size_t(i);
            const double dt = 1 / 60.;
            Pace pace;
            pace.dt = dt;
            pace.velocity = {150, 0, 0};
            pace.at = {150 * dt * f, 0, (f / 12) * 17.};
            pace.at.z += pace.lift = lift[n].step(dt, true, pace.at, kUp);
            const Heft h = weight[n].step(dt, true, pace.velocity, 0);
            const Jolt j = flinch[n].step(dt, 0, 0);
            pace.yaw = turn[n].step(dt, pace.velocity).hips;
            for (int k = 0; k < 2; ++k) {
                Tread& t = pace.foot[k];
                t.hip = pace.at + p.hip[k];
                t.ankle = pace.at + p.ankle[k];
                t.length = 2 * kBone;
            }
            for (int k = 0; k < 2; ++k) {
                Tread& t = pace.foot[k];
                const auto probe = footing[n].probe(k, pace);
                t.ground = {true, {probe.under.from.x, probe.under.from.y, 17}, kUp};
                t.ahead = {!probe.ahead.idle(), {probe.ahead.from.x, probe.ahead.from.y, 34}, kUp};
                t.front = {!probe.front.idle(), probe.front.to, {-1, 0, 0}};
            }
            const Stance o = footing[n].step(pace);
            for (int k = 0; k < 2; ++k) {
                const Leg leg{p.hip[k], p.knee[k], p.ankle[k]};
                sum += reach(leg, o.foot[k].ankle - pace.at, pole(leg, {1, 0, 0}), s).missing;
            }
            const Volume parts[] = {capsule(p.hip[0], p.knee[0], 9), capsule(p.hip[1], p.knee[1], 9), capsule(p.knee[0], p.ankle[0], 7), box({0, 0, 120}, {12, 18, 25}, Quat())};
            for (int k = 0; k < 8; ++k) { Vec point{-10, k * 4. - 16, 40. + k * 8}; for (const Volume& v : parts) point = out(point, v, 1); sum += point.x; }
            sum += h.dip + j.hips.x;
        }
        best = std::min(best, 1e6 * double(std::clock() - start) / CLOCKS_PER_SEC / (bodies * frames_count));
    }
    check(std::isfinite(sum), "calcul sans fin");
#if defined(__OPTIMIZE__) && !defined(__SANITIZE_ADDRESS__)
    most(best, 4, "trop lent, microsecondes par corps et par image");  // temps du processeur, large : la machine peut être occupée
#endif
    return best;
}

int main(int argc, char**) {
    talk = argc > 1;
    frames();
    springs();
    legs();
    rules();
    walks();
    crates();
    manners();
    lifts();
    weights();
    blows();
    turns();
    volumes();
    chaos();
    const double spent = cost();
    if (failures) { std::printf("%d echec(s)\n", failures); return 1; }
    std::printf("OK corps : %d images et %d appuis marches, glissement %.3f cm, enfoncement %.2f cm, 200000 images folles, %.2f us par corps\n", worst.frames, worst.plants, worst.slip, worst.buried, spent);
    return 0;
}
