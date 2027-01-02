// Le corps complet, essayé sans Unreal : gestes, marche, esquives, sauts et coups reçus sur plat, pentes et escaliers.
//
//     performer_test design/vfx
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <limits>
#include <random>

#include "combat/json.h"
#include "gesture/performer.h"

using namespace aelyra;
using namespace aelyra::gesture;
using body::flat;
using body::Ground;
using body::kPi;
using body::kRad;
using body::kUp;
using body::Ray;
using body::unit;

static int failures = 0;
static void check(bool ok, const std::string& what) {
    if (ok || ++failures > 400) return;
    std::printf("ECHEC %s\n", what.c_str());
    std::fflush(stdout);
}
static std::string text(double v) { char b[32]; std::snprintf(b, sizeof b, "%.2f", v); return b; }
static std::string slurp(const std::filesystem::path& p) { std::ifstream f(p, std::ios::binary); return {std::istreambuf_iterator<char>(f), {}}; }

static const Joint kLimbs[][2] = {{UpperArmR, LowerArmR}, {LowerArmR, HandR}, {ThighR, CalfR}, {CalfR, FootJR}, {UpperArmL, LowerArmL}, {LowerArmL, HandL}, {ThighL, CalfL}, {CalfL, FootJL},
                                  {PelvisJ, Spine1}, {Spine1, Spine2}, {Spine2, Spine3}, {Spine3, Neck}, {Neck, Head}, {FootJR, BallR}, {FootJL, BallL}, {PelvisJ, ThighR}, {PelvisJ, ThighL}};

// Un terrain qui ne change que le long de X, en centimètres : plat, puis une pente ou des marches, puis plat.
struct Land {
    const char* name;
    double slope = 0, rise = 0, run = 30;       // degrés, ou marches ; négatif, il descend
    static constexpr double kFrom = 200, kLong = 360;
    double at(double x) const {
        const double in = body::clamp(x - kFrom, 0, kLong);
        if (rise != 0) return rise * (in <= 0 ? 0 : std::ceil(in / run));
        return in * std::tan(slope * kRad);
    }
    // De combien un point est dans le sol, au plus court : vers le haut, ou à côté d'une marche.
    double depth(const Vec& p) const {
        const double up = at(p.x) - p.z;
        if (up <= 0) return 0;
        for (double d = .5; d < up; d += .5) if (at(p.x - d) <= p.z || at(p.x + d) <= p.z) return d;
        return up;
    }
    bool inside(double x) const { return x > kFrom && x < kFrom + kLong; }
    Vec normal(double x) const { return rise == 0 && inside(x) ? unit({-std::sin(slope * kRad), 0, std::cos(slope * kRad)}, kUp) : kUp; }
    // La capsule monte une marche dès que son bord la touche, et n'en descend qu'une fois qu'il l'a quittée.
    double capsule(double x) const { double z = at(x); if (rise != 0) for (double d : {-25., 25.}) z = std::max(z, at(x + d)); return z; }
    Ground operator()(const Ray& r) const {
        const Vec way = r.to - r.from;
        Ground g;
        if (r.from.z < at(r.from.x)) return g;
        const int n = std::max(1, int(length(way) / .5));
        for (int i = 1; i <= n; ++i) {
            const Vec p = r.from + way * (double(i) / n);
            if (p.z > at(p.x)) continue;
            g.hit = true;
            const bool riser = rise != 0 && std::fabs(way.x) > std::fabs(way.z);
            g.point = riser ? p : Vec{p.x, p.y, at(p.x)};
            g.normal = riser ? Vec{way.x > 0 ? -1. : 1., 0, 0} : normal(p.x);
            return g;
        }
        return g;
    }
};

struct Trip {
    const Book& book;
    const Build& build;
    Land land;
    std::string weapon;
    double rate = 120;
    Scene s{};
    Performer who{[] { body::Settings c; c.tilt = 42; return c; }()};
    Show last{};
    Vec base{};                                 // bas du corps à l'image d'avant
    bool held[2] = {false, false}, begun = false, chaos = false, rolls = false;
    double x = 0, y = 0, up = 0, rise = 0;      // hauteur et vitesse d'un saut
    // Mesures
    double slide = 0, sink = 0, hop = 0, fastest = 0, stretch = 0, clip = -99, press = -99, low = 9, buried = 0, dug = 0, wrung = 0;
    long frames = 0, planted = 0, twisted = 0;

    void step(const Vec& velocity, const char* what) {
        const double dt = 1 / rate;
        s.dt = dt;
        s.weapon = &weapon;
        const double tilt = land.rise == 0 && s.grounded && land.inside(x) ? std::cos(land.slope * kRad) : 1;
        x += velocity.x * tilt * dt;
        y += velocity.y * dt;
        if (!s.grounded) { rise -= 980 * dt; up += rise * dt; if (up <= 0) { up = rise = 0; s.grounded = true; } }
        s.at = {x, y, land.capsule(x) + up};
        s.velocity = {velocity.x * tilt, velocity.y, s.grounded ? 0 : rise};
        s.floor = land.normal(x);
        const Show& o = who.step(book, build, s, land);
        const Quat turned = body::around(kUp, s.yaw);
        const auto world = [&](const Vec& v) { return s.at + turned * (v * 100); };
        ++frames;
        for (int i = 0; i < kJoints; ++i) {
            const Quat& q = o.body.turn[i];
            check(body::sane(o.body.at[i]) && std::fabs(q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w - 1) < 1e-6, std::string(what) + " : pose folle");
        }
        for (const auto& l : kLimbs) stretch = std::max(stretch, std::fabs(length(o.body.at[l[0]] - o.body.at[l[1]]) - length(build.at[l[0]] - build.at[l[1]])) * 100);
        const bool free = o.act == Act::Dodge || o.act == Act::Thrown || o.act == Act::Dead || o.act == Act::Rise || s.lunging;
        for (int f = 0; f < 2; ++f) {
            const Vec ankle = world(o.body.at[f ? FootJL : FootJR]), ball = world(o.body.at[f ? BallL : BallR]);
            const bool down = o.down[f] && s.grounded && !free;
            planted += down;
            if (down && held[f]) { if (const double by = length(flat(ankle - foot[f])); by > slide) { slide = by; slid = std::string(what) + " " + (o.gesture ? o.gesture->id : "-") + " " + text(o.time); } hop = std::max(hop, std::fabs(ankle.z - foot[f].z) * rate); }
            foot[f] = ankle;
            held[f] = down;
            const double in = s.grounded && !free ? land.depth({ball.x, ball.y, ball.z - build.at[BallR].z * 100}) : 0;
            sink = std::max(sink, in);
        }
        if (begun) for (Joint j : {HandR, HandL, FootJR, FootJL, Head, PelvisJ}) {
            const double v = length(o.body.at[j] - last.body.at[j]) * rate;
            if (v > fastest) { fastest = v; quick = std::string(what) + " " + name(j) + " " + (o.gesture ? o.gesture->id : "-") + " " + text(o.time); }
        }
        if (const Vec hips = world(o.body.at[PelvisJ]); (hips.z - land.at(hips.x)) * .01 < low) { low = (hips.z - land.at(hips.x)) * .01; lowest = std::string("acte ") + std::to_string(int(o.act)) + " " + text(o.time) + " s" + (s.lunging ? " élan" : "") + (s.grounded ? "" : " en l'air"); }
        const double deep = inside(bulk(build, o.body, book.arm(weapon)), shaft(o.body, o.edge, book.arm(weapon))) * 100;
        if (deep > clip) { clip = deep; through = std::string(what) + " " + (o.gesture ? o.gesture->id : "-") + " " + text(o.time); }
        // Les mains et les avant-bras, mesurés sans la marge que le corps se donne.
        const Bulk trunk = bulk(build, o.body, book.arm(weapon));
        for (Joint hand : {HandR, HandL}) for (int v = 0; v < 7; ++v) {
            const double into = (body::depth(o.body.at[hand - 1] + (o.body.at[hand] - o.body.at[hand - 1]) * .5, o.body.at[hand], trunk.part[v]) + .025) * 100;
            if (into > press) { press = into; pressed = std::string(what) + " " + (o.gesture ? o.gesture->id : "-") + " " + text(o.time) + " partie " + std::to_string(v); }
        }
        // Ce qu'une main a tourné de plus que son avant-bras, autour de lui.
        for (Joint hand : {HandR, HandL}) {
            const Quat q = -o.body.turn[hand - 1] * o.body.turn[hand];
            const Vec along = unit(build.at[hand] - build.at[hand - 1], kUp);
            const double by = std::fabs(body::wrap(2 * std::atan2(q.x * along.x + q.y * along.y + q.z * along.z, q.w))) / kRad;
            twisted += by > 100;
            if (by > wrung) { wrung = by; wrings = std::string(what) + " " + name(hand) + " " + (o.gesture ? o.gesture->id : "-") + " " + text(o.time); }
        }
        // Genoux, coudes, mains, dos et tête, puis les deux bouts de l'arme : rien ne passe sous le sol, couché, en roulant ou en frappant bas.
        for (int j = 0; j < kJoints; ++j) {
            if (j == BallR || j == BallL || ((j == FootJR || j == FootJL) && !free)) continue;  // un pied debout se mesure plus haut
            const double in = land.depth(world(o.body.at[j]));
            if (in > buried) { buried = in; under = std::string(what) + " " + name(Joint(j)) + " " + (o.gesture ? o.gesture->id : "-") + " " + text(o.time); }
        }
        const Shaft arm = shaft(o.body, o.edge, book.arm(weapon));
        for (int i = 0; i < arm.count; ++i) for (const Vec& end : arm.end[i]) {
            const double in = land.depth(world(end));
            if (in > dug) { dug = in; digs = std::string(what) + " " + (o.gesture ? o.gesture->id : "-") + " " + text(o.time); }
        }
        last = o;
        begun = true;
    }
    void cast(const Gesture& g, double prepare) { ++s.serial; s.cast = &g; s.since = 0; s.prepare = prepare; s.live = true; s.touched = false; }
    Vec foot[2]{};
    std::string quick{}, lowest{}, through{}, pressed{}, under{}, digs{}, slid{}, wrings{};
};

// La tête suit qui compte : devant et de côté elle le trouve, derrière elle renonce sans battre, et la nuque ne se dévisse jamais.
static std::string eyes(const Book& book, const Build& build, const std::vector<const Gesture*>& moves) {
    const auto level = [](const Ray&) { Ground g; g.hit = true; g.normal = kUp; return g; };
    const auto sight = [](const Placed& p) { return p.turn[Head] * Vec{1, 0, 0}; };
    const auto apart = [](const Vec& a, const Vec& b) { return std::acos(body::clamp(body::dot(unit(a, kUp), unit(b, kUp)), -1, 1)) / kRad; };
    const auto neck = [](const Placed& p) { const Vec v = -p.turn[Spine3] * (p.turn[Head] * Vec{1, 0, 0}); return std::fabs(std::atan2(v.y, v.x)) / kRad; };
    const std::string sword = "epee";
    double off = 0, most = 0, quick = 0;
    int found = 0;
    for (const bool fights : {false, true}) for (int side = -60; side <= 60; side += 20) for (const double high : {60., 165., 260.}) {
        Performer who;
        Scene s;
        s.dt = 1. / 60; s.weapon = &sword; s.fighting = fights; s.minding = true;
        s.focus = around(kUp, side * kRad) * Vec{300, 0, high};
        for (int i = 0; i < 90; ++i) who.step(book, build, s, level);
        const Placed& p = who.show().body;
        const Vec to = -p.turn[Spine3] * (s.focus * .01 - p.at[Head]);
        const double needs = std::fabs(std::atan2(to.y, to.x)) / kRad;
        if (needs < 70) { ++found; off = std::max(off, apart(sight(p), s.focus * .01 - p.at[Head])); }
        else if (needs < 98) check(neck(p) > 60 && neck(p) < 80, "au bout de sa course, la nuque est à " + text(neck(p)) + " degrés");
    }
    check(found > 30, "trop peu de cibles à portée de regard");
    check(off < 9, "la tête manque sa cible de " + text(off) + " degrés");
    // Elle tourne autour de lui, tout près, plusieurs fois : pas un saut, même quand elle passe dans son dos.
    for (const double pace : {1.2, -3.5}) for (const double far : {60., 400.}) {
        Performer who;
        Scene s;
        s.dt = 1. / 60; s.weapon = &sword; s.fighting = pace < 0; s.minding = true;
        Vec last;
        for (int i = 0; i < 900; ++i) {
            s.focus = around(kUp, pace * i * s.dt) * Vec{far, 0, 160};
            const Placed& p = who.step(book, build, s, level).body;
            most = std::max(most, neck(p));
            if (i) quick = std::max(quick, apart(sight(p), last) / s.dt);
            last = sight(p);
        }
        s.focus = {std::nan(""), 0, 0};
        who.step(book, build, s, level);
        check(body::sane(sight(who.show().body)), "une cible perdue casse la tête");
    }
    check(most < 88, "la nuque tourne de " + text(most) + " degrés");
    check(quick < 1100, "la tête saute, " + text(quick) + " degrés par seconde");
    // Pendant les techniques : combien de temps ses yeux sont sur celui qu'il frappe, à trente degrés sur le côté.
    long seen[2] = {0, 0}, all = 0;
    double twist[2] = {0, 0};
    for (const bool minds : {false, true}) for (const Gesture* g : moves) for (const int side : {-30, 30}) {
        Performer who;
        Scene s;
        s.dt = 1. / 60; s.weapon = &g->weapon; s.fighting = true; s.minding = minds;
        s.focus = around(kUp, side * kRad) * Vec{250, 0, 150};
        for (int i = 0; i < 30; ++i) who.step(book, build, s, level);
        s.cast = g; s.live = true; s.serial = 1; s.prepare = g->drawn;
        for (; s.since < .9; s.since += s.dt) {
            const Placed& p = who.step(book, build, s, level).body;
            seen[minds] += apart(sight(p), s.focus * .01 - p.at[Head]) < 20;
            all += minds;
            twist[minds] = std::max(twist[minds], neck(p));
        }
    }
    const double with = 100. * seen[1] / all, without = 100. * seen[0] / all;
    check(with > 2 * without && with > 60, "les yeux sur la cible : " + text(with) + " % des images au lieu de " + text(without));
    check(twist[1] < std::max(78., twist[0] + 1), "en frappant, la nuque tourne de " + text(twist[1]) + " degrés, le geste seul de " + text(twist[0]));
    return "regard : à " + text(off) + " degrés près, nuque " + text(most) + " puis " + text(twist[1]) + " degrés au plus, " + text(quick) + " degrés/s ; en frappant, yeux sur la cible " + text(with) + " % des images au lieu de " + text(without) + " %";
}

int main(int argc, char** argv) {
    const std::filesystem::path root = argc > 1 ? argv[1] : "design/vfx";
    std::map<std::string, std::string> files{{"squelette", slurp(root / "squelette.json")}, {"abilities", slurp(root / "../data/abilities.json")}};
    for (const char* set : {"gestes", "postures"})
        for (auto& f : std::filesystem::directory_iterator(root / set)) if (f.path().extension() == ".json") files[f.path().stem().string()] = slurp(f.path());
    Book book;
    std::string error;
    if (!book.load(files, error)) { std::printf("ECHEC %s\n", error.c_str()); return 1; }
    const Build& build = book.build();
    std::vector<const Gesture*> moves;
    for (const auto& g : book.all()) if (g.first.compare(0, 3, "ab_") == 0 && !g.second.weapon.empty()) moves.push_back(&g.second);
    check(moves.size() >= 46, "il manque des techniques");
    for (const char* weapon : {"epee", "hache", "baton", "cloche", "arc", "neutre"}) check(book.find(std::string("repos_") + weapon), std::string("pas de repos pour ") + weapon);
    for (const char* id : {"saut", "chute", "mort", "releve", "projete", "etourdi", "touche_leger", "touche_lourd", "garde_tenue", "garde_parfaite", "esquive_avant", "esquive_arriere", "esquive_droite", "esquive_gauche"}) check(book.find(id), std::string("pas de ") + id);

    const Land lands[] = {{"plat"}, {"pente 20", 20}, {"pente 38", 38}, {"descente 20", -20}, {"descente 38", -38}, {"marches", 0, 16.7}, {"marches descendues", 0, -16.7}, {"marches 20x35", 0, 20, 35}};
    double slide = 0, sink = 0, fastest = 0, stretch = 0, low = 9;
    long frames = 0, twisted = 0;
    std::string where;
    double clip = -99;
    const auto tally = [&](const Trip& t, const std::string& what) {
        clip = std::max(clip, t.clip);
        // Un genou levé sur une marche de vingt centimètres croise la main qui frappe bas, le temps d'une image.
        const double knee = what.find("20x35") != std::string::npos ? 5 : 0;
        const bool tumbles = t.chaos || t.rolls, level = t.land.slope == 0 && t.land.rise == 0;
        const double steep = what.find("38") != std::string::npos ? 3.6 : 3;  // une pente raide laisse moins de place au manche
        check(t.clip < (t.chaos ? 12 : t.rolls ? 9 : std::max(steep, knee)), what + " : l'arme entre de " + text(t.clip) + " cm dans le corps (" + t.through + ")");
        check(t.press < (t.chaos ? 99 : t.rolls ? 10 : 1 + knee), what + " : un bras entre de " + text(t.press) + " cm dans le corps (" + t.pressed + ")");
        if (std::getenv("BURY")) std::printf("BURY %.1f %.1f | %s | %s | %s\n", t.buried, t.dug, what.c_str(), t.under.c_str(), t.digs.c_str());
        if (std::getenv("TORD")) std::printf("TORD %.0f %ld %ld | %s | %s\n", t.wrung, t.twisted, t.frames, what.c_str(), t.wrings.c_str());
        twisted += t.twisted;
        slide = std::max(slide, t.slide); stretch = std::max(stretch, t.stretch); low = std::min(low, t.low); frames += t.frames;
        if (t.sink > sink) { sink = t.sink; where = what; }
        fastest = std::max(fastest, t.fastest);
        check(t.slide < .3, what + " : un pied posé glisse de " + text(t.slide) + " cm (" + t.slid + ")");
        check(t.stretch < .05, what + " : un os s'allonge de " + text(t.stretch) + " cm");
        check(t.fastest < 62, what + " : un membre saute, " + text(t.fastest) + " m/s (" + t.quick + ")");
        // À trente images par seconde, un pied avance de vingt centimètres par image : il peut croiser un nez de marche le temps d'une seule.
        check(t.sink < (t.rate < 60 ? 13 : t.rolls ? 11 : 7.5), what + " : un pied entre de " + text(t.sink) + " cm dans le sol");
        // Rien du corps ni de l'arme sous le sol : presque rien à plat ; sur une pente de 38 degrés ou un escalier, ce qu'un mouvement très vif laisse
        // passer le temps d'une image ou deux.
        check(t.buried < (tumbles ? 12 : 4.5), what + " : le corps entre de " + text(t.buried) + " cm dans le sol (" + t.under + ")");
        check(t.dug < (!level ? 20 : t.chaos ? 8 : tumbles ? 4 : 1), what + " : l'arme entre de " + text(t.dug) + " cm dans le sol (" + t.digs + ")");
        check(t.low > (t.chaos ? .02 : .07), what + " : bassin à " + text(t.low) + " m, " + t.lowest);
    };

    // ---- marcher partout, à toute allure, de face, de côté et à reculons
    for (const Land& land : lands)
        for (double speed : {120., 220., 350., 500., 650.})
            for (double side : {0., 90., 180.})
                for (bool fights : {false, true}) {
                    Trip t{book, build, land, "epee"};
                    t.s.fighting = fights;
                    t.s.yaw = side * kRad;
                    const int n = int(t.rate * (Land::kFrom + Land::kLong + 250) / speed);
                    for (int i = 0; i < n; ++i) t.step({speed, 0, 0}, "marche");
                    tally(t, std::string(land.name) + " à " + text(speed / 100) + " m/s, " + text(side) + " degrés");

                    check(t.planted > t.frames * (speed < 300 ? .3 : .12), std::string(land.name) + " à " + text(speed) + " : aucun appui");
                }

    // ---- chaque technique, debout puis en marchant, sur chaque terrain : elle frappe à l'heure et rend le corps à sa marche
    for (const Gesture* g : moves)
        for (const Land& land : lands)
            for (double speed : {0., 250.}) {
                Trip t{book, build, land, g->weapon};
                t.x = Land::kFrom - 60;
                t.s.fighting = true;
                for (int i = 0; i < 60; ++i) t.step({speed, 0, 0}, "approche");
                const double prepare = g->drawn * .8;       // la hâte raccourcit les préparations
                t.cast(*g, prepare);
                bool struck = g->cuts.empty();
                double least = 1e9;
                const auto& cut = g->cuts.empty() ? std::pair<double, double>{0, 0} : g->cuts.begin()->second;
                for (int i = 0; i < int(t.rate * (g->end + .8)); ++i) {
                    t.step({speed * (t.s.since < prepare ? .4 : 1), 0, 0}, g->id.c_str());
                    t.s.since += 1 / t.rate;
                    if (t.s.since > prepare) t.s.touched = true;
                    if (t.s.since > prepare + .5) t.s.live = false;
                    if (!struck && t.last.time >= .5 * (cut.first + cut.second)) { struck = true; least = t.s.since - prepare; }
                }
                // La coupe tombe quand le serveur compte le coup : au plus un cinquième de seconde après, le temps que l'arme passe.
                if (!g->cuts.empty() && cut.first >= g->drawn - .25) check(std::fabs(least - (.5 * (cut.first + cut.second) - g->drawn)) < .09, g->id + " frappe " + text(least) + " s après le coup");
                check(t.last.act == Act::None, g->id + " ne rend jamais le corps");
                tally(t, g->id + " sur " + land.name + (speed > 0 ? " en marchant" : " debout"));
            }

    // ---- tomber, se relever, être projeté, rouler, de face, de dos et de côté, sur chaque terrain
    for (const char* weapon : {"epee", "hache", "baton", "cloche", "arc"})
        for (const Land& land : lands)
            for (double yaw : {0., 90., 180., -90.}) {
                Trip t{book, build, land, weapon};
                t.x = Land::kFrom + 170;
                t.s.yaw = yaw * kRad;
                t.rolls = true;
                t.s.fighting = true;
                for (int i = 0; i < 60; ++i) t.step({}, "attente");
                t.slide = 0;  // il vient de se mettre en garde
                t.s.alive = false;
                for (int i = 0; i < 240; ++i) t.step({}, "mort");
                t.s.alive = true;
                for (int i = 0; i < 180; ++i) t.step({}, "relevé");
                t.s.thrown = true;
                for (int i = 0; i < 90; ++i) t.step({}, "projeté");
                t.s.thrown = false;
                for (int i = 0; i < 120; ++i) t.step({}, "debout");
                for (double side : {0., 90., 180., -90.}) {
                    const Vec way = body::around(kUp, t.s.yaw + side * kRad) * Vec{1, 0, 0};
                    t.s.lunging = true;
                    const double back = t.x;
                    for (int i = 0; i < 30; ++i) t.step(way * 1000, "esquive");
                    t.s.lunging = false;
                    for (int i = 0; i < 60; ++i) t.step({}, "après");
                    t.x = back;
                    t.who.reset();
                    t.begun = t.held[0] = t.held[1] = false;
                }
                tally(t, std::string(weapon) + " à terre sur " + land.name + ", tourné de " + text(yaw));
            }

    // ---- tout à la fois, au hasard : aucun à-coup, aucun os qui s'allonge, quoi qu'il arrive
    std::mt19937 dice(2027);
    const auto roll = [&](double a, double b) { return a + (b - a) * (double(dice() >> 5) / double(1u << 27)); };
    for (int run = 0; run < 60; ++run) {
        const Gesture* first = moves[dice() % moves.size()];
        Trip t{book, build, lands[size_t(run) % (sizeof lands / sizeof *lands)], first->weapon};
        t.chaos = true;
        t.rate = run % 3 == 0 ? 30 : run % 3 == 1 ? 60 : 144;
        t.s.fighting = true;
        Vec v, goal;
        double lunge = 0, state = 0, steer = 0;
        for (int i = 0; i < int(t.rate * 25); ++i) {
            const double dt = 1 / t.rate;
            if (roll(0, 1) < dt * 1.5) { goal = {roll(-1, 1), roll(-1, 1), 0}; goal = goal * roll(0, 650); }
            if (roll(0, 1) < dt) steer = roll(-4, 4);
            t.s.yaw = body::wrap(t.s.yaw + steer * dt);
            if (lunge > 0) { lunge -= dt; if (lunge <= 0) t.s.lunging = false; }
            else v += body::limit(goal - v, 2400 * dt);
            if (t.s.alive && roll(0, 1) < dt * 1.2) {
                std::vector<const Gesture*> mine;
                for (const Gesture* g : moves) if (g->weapon == t.weapon) mine.push_back(g);
                const Gesture* g = mine[dice() % mine.size()];
                t.cast(*g, g->drawn * roll(.6, 1));
            }
            t.s.since += dt;
            if (t.s.since > t.s.prepare + .6 || roll(0, 1) < dt * .3) t.s.live = false;
            t.s.touched = t.s.live && t.s.since > t.s.prepare;
            if (roll(0, 1) < dt * .5 && lunge <= 0 && t.s.grounded) { lunge = .28; t.s.lunging = true; t.s.live = false; v = unit({roll(-1, 1), roll(-1, 1), 0}, {1, 0, 0}) * 1100; }
            if (roll(0, 1) < dt * .4 && t.s.grounded && lunge <= 0) { t.s.grounded = false; t.rise = 420; }
            if (roll(0, 1) < dt) { const Vec way{roll(-1, 1), roll(-1, 1), 0}; const double force = roll(0, 1); t.who.hit(unit(way, {1, 0, 0}), force, roll(0, 1) < .3); }
            if (roll(0, 1) < dt * .3) t.who.parry();
            if (state > 0) { state -= dt; if (state <= 0) { t.s.stunned = t.s.thrown = t.s.guarding = false; t.s.alive = true; } }
            else if (roll(0, 1) < dt * .5) { state = roll(.4, 2); (dice() % 4 == 0 ? t.s.stunned : dice() % 3 == 0 ? t.s.thrown : dice() % 2 == 0 ? t.s.guarding : t.s.alive) = !(t.s.alive && state > 1.7); if (!t.s.alive) t.s.live = false; }
            if (roll(0, 1) < dt * .2) t.s.fighting = !t.s.fighting;
            t.step(v, "au hasard");
        }
        tally(t, std::string("au hasard ") + std::to_string(run) + " sur " + t.land.name + " à " + text(t.rate) + " images/s");
    }

    // ---- l'arrêt sur ce qu'on touche ralentit le geste puis le rend à l'heure
    check(held(1, 1, .05) == 1 && std::fabs(held(1.05, 1, .05) - 1.003) < 1e-9 && held(2, 1, .05) == 2 && held(1.02, 1, 0) == 1.02, "arrêt au contact faux");
    for (double t = .9, was = 0; t < 1.4; t += .001) { const double h = held(t, 1, .05); check(h >= was && h <= t + 1e-12, "le temps du geste recule"); was = h; }

    // ---- un geste deviné puis confirmé, un peu décalé, ne repart pas ; la mort l'emporte sur tout ; on se relève
    {
        Trip t{book, build, lands[0], "epee"};
        t.s.fighting = true;
        const Gesture& g = *book.find("ab_sword_7");
        for (int i = 0; i < 30; ++i) t.step({}, "attente");
        t.cast(g, g.drawn);
        for (int i = 0; i < 20; ++i) { t.step({}, "devine"); t.s.since += 1 / t.rate; }
        const double before = t.last.time;
        t.s.since += .03;
        t.step({}, "confirme");
        check(t.last.time > before && t.last.time < before + .08 && t.last.act == Act::Cast, "un geste confirmé repart du début");
        t.s.alive = false;
        t.s.live = false;
        t.s.lunging = t.s.stunned = true;
        for (int i = 0; i < 240; ++i) t.step({}, "mort");
        check(t.last.act == Act::Dead && t.last.body.at[Head].z < .35 && t.last.body.at[PelvisJ].z < .3, "un corps mort reste debout");
        t.s.alive = true;
        t.s.lunging = t.s.stunned = false;
        // Il pousse sur ses mains, pose un pied, se redresse. Un coup demandé trop tôt part dès que ce pied porte, sans être oublié.
        double high = t.last.body.at[PelvisJ].z, drop = 0;
        int up = 0, struck = 0;
        for (int i = 0; i < 240; ++i) {
            if (i == 12) t.cast(g, 1);
            t.step({}, "relevé");
            if (i >= 12) t.s.since += 1 / t.rate;
            if (!struck && t.last.act == Act::Cast) struck = i;
            if (struck) { t.s.live = t.s.since < 1.5; continue; }
            check(t.last.act == Act::Rise, "il se relève d'un coup");
            drop = std::max(drop, high - t.last.body.at[PelvisJ].z);
            high = t.last.body.at[PelvisJ].z;
            up += high > .45;
        }
        check(struck > .45 * t.rate && struck < .6 * t.rate && up > 0 && drop < .005, "il ne se relève pas pas à pas : coup à l'image " + std::to_string(struck) + ", recul du bassin " + text(drop * 100) + " cm");
        check(t.last.act == Act::None && t.last.body.at[Head].z > 1.3, "un corps relevé reste à terre");
        tally(t, "deviné, mort, relevé");
    }

    // ---- un graphe d'animation garde ce qu'on ne lui prend pas
    {
        Performer who;
        Scene s;
        s.dt = 1. / 60;
        const std::string sword = "epee";
        s.weapon = &sword;
        const Placed under = place(build, read(*book.find("saut"), 0, rest()), book.arm(sword), false);
        s.feet = false;
        double apart = 0;
        for (int i = 0; i < 60; ++i) { const Show& o = who.step(book, build, s, {}, &under); for (int j = 0; j < kJoints; ++j) apart = std::max(apart, length(o.body.at[j] - under.at[j])); }
        check(apart < 1e-6, "le graphe d'animation est changé de " + text(apart * 100) + " cm sans raison");
        s.cast = book.find("ab_sword_5"); s.serial = 1; s.live = true; s.prepare = s.cast->drawn;
        const Vec v{400, 0, 0};
        s.velocity = v;
        for (int i = 0; i < 40; ++i) { s.since = i * s.dt; s.at += v * s.dt; who.step(book, build, s, {}, &under); }
        check(length(who.show().body.at[CalfR] - under.at[CalfR]) < .12, "en courant, le geste prend les jambes du graphe");
        check(length(who.show().body.at[HandR] - under.at[HandR]) > .1, "le geste ne se voit pas sur le graphe");
    }

    // ---- rien de faux ne casse un corps : données absentes, temps à l'envers, vitesse folle
    {
        const double nan = std::numeric_limits<double>::quiet_NaN(), inf = std::numeric_limits<double>::infinity();
        const Book empty;
        Performer who;
        Scene s;
        for (const Book* b : {static_cast<const Book*>(&book), &empty})
            for (double bad : {nan, inf, -inf, 1e30, -1.})
                for (int field = 0; field < 9; ++field) {
                    s = Scene();
                    s.dt = .016;
                    s.cast = book.find("ab_sword_1");
                    s.live = true;
                    ++s.serial;
                    (field == 0 ? s.dt : field == 1 ? s.at.x : field == 2 ? s.velocity.y : field == 3 ? s.floor.z : field == 4 ? s.yaw : field == 5 ? s.since : field == 6 ? s.prepare : field == 7 ? s.stop : s.velocity.z) = bad;
                    who.step(*b, b == &book ? build : Build(build), s, lands[0]);
                    who.hit({bad, 0, 0}, bad, true);
                    s = Scene();
                    s.dt = .016;
                    for (int i = 0; i < 3; ++i) who.step(*b, build, s, lands[0]);
                    for (const Vec& v : who.show().body.at) check(body::sane(v), "champ " + std::to_string(field) + " = " + text(bad) + " laisse un corps fou");
                }
    }

    // ---- le prix, rayons compris
    Trip t{book, build, lands[0], "epee"};
    const auto start = std::chrono::steady_clock::now();
    const int rounds = 20000;
    const Look flat_ground = [](const Ray& r) { Ground g; g.hit = r.from.z > 0 && r.to.z <= 0; g.point = {r.from.x, r.from.y, 0}; return g; };
    t.s.fighting = true;
    t.s.dt = 1. / 60;
    t.s.weapon = &t.weapon;
    t.s.velocity = {400, 0, 0};
    for (int i = 0; i < rounds; ++i) {
        t.s.at.x += 400 * t.s.dt;
        if (i % 80 == 0) t.cast(*book.find("ab_sword_3"), .4);
        t.s.since += t.s.dt;
        t.who.step(book, build, t.s, flat_ground);
    }
    const double cost = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - start).count() / rounds;
    // Une main se tourne au bout de l'avant-bras de 90 degrés de chaque côté. Sans le coude qui suit, plus d'une image sur deux passerait 100.
    const double wrung = 50. * twisted / frames;
    check(wrung < 11, "un avant-bras est tordu de plus de 100 degrés sur " + text(wrung) + " % des images");
    const std::string looks = eyes(book, build, moves);
    if (failures) { std::printf("%s\n%d échecs\n", looks.c_str(), failures); return 1; }
    std::printf("%s\n", looks.c_str());
    std::printf("OK corps : %ld images sur %zu terrains, %zu techniques ; avant-bras tordu sur %.1f %% des images ; pied posé : glissement %.2f cm ; pied dans le sol %.1f cm (%s) ; membre le plus rapide %.1f m/s ; arme dans le corps %.1f cm ; os allongé de %.3f cm ; %.1f us par corps\n",
                frames, sizeof lands / sizeof *lands, moves.size(), wrung, slide, sink, where.c_str(), fastest, clip, stretch, cost);
}
