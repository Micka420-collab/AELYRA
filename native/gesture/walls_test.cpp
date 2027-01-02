// Le corps complet contre des murs, dans un couloir, devant un pilier et sous un plafond, sans Unreal.
//
//     walls_test design/vfx
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iterator>

#include "combat/json.h"
#include "gesture/performer.h"

using namespace aelyra;
using namespace aelyra::gesture;
using body::Ground;
using body::kRad;
using body::kUp;
using body::Ray;

static int failures = 0;
static void check(bool ok, const std::string& what) {
    if (ok || ++failures > 60) return;
    std::printf("ECHEC %s\n", what.c_str());
}
static std::string text(double v) { char b[32]; std::snprintf(b, sizeof b, "%.2f", v); return b; }
static std::string slurp(const std::filesystem::path& p) { std::ifstream f(p, std::ios::binary); return {std::istreambuf_iterator<char>(f), {}}; }

struct Box { Vec low, high; };                  // centimètres, dans le monde
struct Room {
    const char* name;
    std::vector<Box> boxes;
    // Comme un rayon d'Unreal : la première face touchée, rien si l'on part de dedans.
    Ground operator()(const Ray& r) const {
        Ground g;
        double first = 2;
        const Vec way = r.to - r.from;
        if (way.z < 0 && r.from.z >= 0 && r.to.z < 0) { first = r.from.z / -way.z; g.hit = true; g.point = r.from + way * first; g.normal = kUp; }
        for (const Box& b : boxes) {
            const double from[] = {r.from.x, r.from.y, r.from.z}, d[] = {way.x, way.y, way.z}, lo[] = {b.low.x, b.low.y, b.low.z}, hi[] = {b.high.x, b.high.y, b.high.z};
            double in = -1e9, out = 1e9;
            int axis = 0;
            bool miss = false;
            for (int k = 0; k < 3; ++k) {
                if (std::fabs(d[k]) < 1e-12) { miss |= from[k] < lo[k] || from[k] > hi[k]; continue; }
                const double a = (lo[k] - from[k]) / d[k], c = (hi[k] - from[k]) / d[k];
                if (std::min(a, c) > in) { in = std::min(a, c); axis = k; }
                out = std::min(out, std::max(a, c));
            }
            if (miss || in > out || in < 0 || in > 1 || in >= first) continue;
            first = in;
            g.hit = true;
            g.point = r.from + way * in;
            g.normal = {axis == 0 ? (d[0] > 0 ? -1. : 1.) : 0, axis == 1 ? (d[1] > 0 ? -1. : 1.) : 0, axis == 2 ? (d[2] > 0 ? -1. : 1.) : 0};
        }
        return g;
    }
    double depth(const Vec& p) const {          // de combien un point est dans un volume, au plus court
        double most = 0;
        for (const Box& b : boxes) most = std::max(most, std::min({p.x - b.low.x, b.high.x - p.x, p.y - b.low.y, b.high.y - p.y, p.z - b.low.z, b.high.z - p.z}));
        return most;
    }
};

struct Tally {
    double arm = 0, weapon = 0, fastest = 0, clip = -99, stretch = 0;
    double scrape = 0, off = 0;
    long frames = 0, hands = 0, blades = 0, deep = 0, rubs = 0, through3 = 0, press1 = 0, press5 = 0;
    double press = -99;
    std::string pressed;
    std::string quick, through, buried, reached, grind, spark;
};

static const Joint kLimbs[][2] = {{UpperArmR, LowerArmR}, {LowerArmR, HandR}, {UpperArmL, LowerArmL}, {LowerArmL, HandL}};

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

    // Une capsule de 35 cm s'arrête contre un mur : c'est le plus près que l'on puisse en être.
    const auto wall = [](double at) { return Box{{at, -3000, -50}, {at + 40, 3000, 400}}; };
    const std::vector<Room> rooms = {{"mur à 35", {wall(35)}}, {"mur à 60", {wall(60)}}, {"mur à 100", {wall(100)}}, {"couloir", {wall(50), wall(-90)}},
                                     {"pilier", {{{45, -15, -50}, {75, 15, 400}}}}, {"angle", {wall(40), {{-3000, 40, -50}, {3000, 80, 400}}}}, {"plafond", {{{-3000, -3000, 250}, {3000, 3000, 300}}}}};
    const auto play = [&](const Room& room, const std::string& weapon, const Gesture* g, double yaw, double speed, double rate, bool walls, Tally& sum) {
        Performer who;
        Scene s;
        s.dt = 1 / rate;
        s.weapon = &weapon;
        s.yaw = yaw * kRad;
        s.walls = walls;
        Show last;
        const std::string what = std::string(room.name) + ", " + (g ? g->id : weapon) + ", tourné de " + text(yaw) + (speed > 0 ? ", en marchant" : "");
        const int lead = int(rate * .7), n = lead + int(rate * (g ? g->end + .8 : 1.5));
        for (int i = 0; i < n; ++i) {
            s.fighting = g || i > lead;
            if (g && i == lead) { ++s.serial; s.cast = g; s.since = 0; s.prepare = g->drawn * .8; s.live = true; }
            s.velocity = {0, speed, 0};         // le long du mur
            s.at += s.velocity * s.dt;
            if (std::string(room.name) == "pilier" && s.at.y > 200) { s.at.y -= 400; who.reset(); last = {}; }
            const Show& o = who.step(book, build, s, room);
            const bool begun = i > 2 && s.at.y > -194;
            const Quat turned = body::around(kUp, s.yaw);
            const auto world = [&](const Vec& v) { return s.at + turned * (v * 100); };
            ++sum.frames;
            double hand = 0, blade = 0;
            for (Joint end : {HandR, HandL}) for (double k : {.5, 1.}) hand = std::max(hand, room.depth(world(o.body.at[end - 1] + (o.body.at[end] - o.body.at[end - 1]) * k)));
            const Shaft all = shaft(o.body, o.edge, book.arm(weapon));
            for (int k = 0; k < all.count; ++k) for (int j = 0; j <= 8; ++j) blade = std::max(blade, room.depth(world(all.end[k][0] + (all.end[k][1] - all.end[k][0]) * (j / 8.))));
            const std::string at = what + " à " + text(o.time) + " s";
            if (hand > sum.arm) { sum.arm = hand; sum.reached = at; }
            if (blade > sum.weapon) { sum.weapon = blade; sum.buried = at; }
            if (std::getenv("VOIR") && walls && (hand > 2 || blade > 2)) {
                const Vec h = world(o.body.at[book.arm(weapon).left ? HandL : HandR]), e = world(o.body.at[(book.arm(weapon).left ? HandL : HandR) - 1]), c = world(o.body.at[Spine3]), t = world(all.end[0][1]);
                std::printf("VOIR %s | main %.0f arme %.0f | buste %.0f,%.0f coude %.0f,%.0f main %.0f,%.0f,%.0f bout %.0f,%.0f,%.0f\n", at.c_str(), hand, blade, c.x, c.y, e.x, e.y, h.x, h.y, h.z, t.x, t.y, t.z);
            }
            if (o.rub.on) {                     // les étincelles partent du mur, et de l'arme
                ++sum.rubs;
                if (o.rub.speed > sum.scrape) { sum.scrape = o.rub.speed; sum.grind = at; }
                if (blade <= 2) if (const double d = std::fabs(room.depth(world(o.rub.at - o.rub.out * .03)) - 3); d > sum.off) { sum.off = d; sum.spark = at; }
            }
            sum.hands += hand > 2; sum.blades += blade > 2; sum.deep += blade > 10;
            if (begun) for (Joint j : {HandR, HandL}) if (const double v = length(o.body.at[j] - last.body.at[j]) * rate; v > sum.fastest) { sum.fastest = v; sum.quick = at; }
            if (const double in = inside(bulk(build, o.body, book.arm(weapon)), all) * 100; in > sum.clip) { sum.clip = in; sum.through = at; }
            {
                const Bulk trunk = bulk(build, o.body, book.arm(weapon));
                double worst = -99;
                for (Joint end : {HandR, HandL}) for (int v = 0; v < 7; ++v)
                    worst = std::max(worst, (body::depth((o.body.at[end - 1] + o.body.at[end]) * .5, o.body.at[end], trunk.part[v]) + .025) * 100);
                sum.press1 += worst > 1; sum.press5 += worst > 5; sum.through3 += inside(trunk, all) * 100 > 3;
                if (worst > sum.press) { sum.press = worst; sum.pressed = at; }
            }
            for (const auto& l : kLimbs) sum.stretch = std::max(sum.stretch, std::fabs(length(o.body.at[l[0]] - o.body.at[l[1]]) - length(build.at[l[0]] - build.at[l[1]])) * 100);
            for (const Vec& v : o.body.at) check(body::sane(v), at + " : pose folle");
            last = o;
            s.since += s.dt;
            if (g && s.since > s.prepare + .5) s.live = false;
        }
    };
    const auto tell = [](const char* what, const Tally& t) {
        std::printf("%s : %ld images ; main dans le mur %.1f %% (%.1f cm, %s) ; arme de plus de 2 cm %.1f %%, de plus de 10 cm %.1f %% (%.1f cm, %s) ; main à %.1f m/s (%s) ; arme dans le corps %.1f cm (%s), plus de 3 cm %.2f %% ; bras dans le corps %.1f cm (%s), plus de 1 cm %.2f %%, de 5 cm %.2f %% ; racle %.1f %%, jusqu'à %.1f m/s (%s), à %.1f cm du mur (%s) ; os %.3f\n", what, t.frames,
                    100. * t.hands / t.frames, t.arm, t.reached.c_str(), 100. * t.blades / t.frames, 100. * t.deep / t.frames, t.weapon, t.buried.c_str(), t.fastest, t.quick.c_str(), t.clip, t.through.c_str(), 100. * t.through3 / t.frames, t.press, t.pressed.c_str(), 100. * t.press1 / t.frames, 100. * t.press5 / t.frames, 100. * t.rubs / t.frames, t.scrape, t.grind.c_str(), t.off, t.spark.c_str(), t.stretch);
    };
    Tally sum[2][2];                            // sans et avec, au calme et en frappant
    for (const bool walls : {false, true}) {
        for (const Room& room : rooms) {
            const bool corner = std::string(room.name) == "angle";          // on n'y marche pas : on sortirait du coin
            for (const char* weapon : {"epee", "hache", "baton", "cloche", "arc"}) for (double yaw = -180; yaw < 180; yaw += 30) for (double speed : {0., 250.}) if (speed == 0 || !corner) play(room, weapon, nullptr, yaw, speed, 60, walls, sum[walls][0]);
            for (const Gesture* g : moves) for (double yaw = -180; yaw < 180; yaw += 45) play(room, g->weapon, g, yaw, 0, 60, walls, sum[walls][1]);
        }
        tell(walls ? "avec, au repos et en marche" : "sans, au repos et en marche", sum[walls][0]);
        if (std::getenv("PAR")) for (const Room& room : rooms) { Tally one; for (const Gesture* g : moves) for (double yaw = -180; yaw < 180; yaw += 45) play(room, g->weapon, g, yaw, 0, 60, walls, one); tell(room.name, one); }
        tell(walls ? "avec, en frappant" : "sans, en frappant", sum[walls][1]);
    }
    const auto share = [](long part, const Tally& t) { return 100. * part / t.frames; };
    const auto most = [&](const char* what, double got, double limit) { check(got <= limit, std::string(what) + " : " + text(got) + ", limite " + text(limit)); };
    const Tally &calm = sum[1][0], &strikes = sum[1][1];
    most("au calme, mains dans un mur, %", share(calm.hands, calm), .5);
    most("au calme, arme dans un mur, %", share(calm.blades, calm), 1.5);
    most("au calme, arme à plus de 10 cm, %", share(calm.deep, calm), .4);
    most("au calme, vitesse d'une main, m/s", calm.fastest, 22);
    most("au calme, arme dans le corps, cm", calm.clip, 1);
    most("en frappant, mains dans un mur, %", share(strikes.hands, strikes), 1.5);
    most("en frappant, arme dans un mur, %", share(strikes.blades, strikes), 2.5);
    most("en frappant, arme à plus de 10 cm, %", share(strikes.deep, strikes), 1.2);
    most("en frappant, vitesse d'une main, m/s", strikes.fastest, 62);
    // Coincé dans un angle, un grand coup n'a pas la place : l'arme ou le bras mordent un peu sur le corps, une image sur mille.
    most("en frappant, arme à plus de 3 cm dans le corps, %", share(strikes.through3, strikes), .05);
    most("en frappant, arme dans le corps, cm", strikes.clip, 12);
    most("en frappant, bras à plus de 1 cm dans le corps, %", share(strikes.press1, strikes), 1);
    most("en frappant, bras à plus de 5 cm dans le corps, %", share(strikes.press5, strikes), .2);
    most("au calme, bras à plus de 1 cm dans le corps, %", share(calm.press1, calm), 1);
    for (const Tally* t : {&calm, &strikes}) { most("longueur des os, cm", t->stretch, .01); check(t->rubs > 0, "l'arme racle les murs"); most("le point qui racle, cm du mur", t->off, 3.1); }
    check(sum[0][0].blades > calm.blades * 5 && sum[0][1].blades > strikes.blades * 5, "sans la règle, l'arme traverse");
    check(!sum[0][0].rubs && !sum[0][1].rubs, "sans murs, rien ne racle");
    if (failures) { std::printf("%d échecs\n", failures); return 1; }
    return 0;
}
