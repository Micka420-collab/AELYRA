// La caméra dans des escaliers, des couloirs, derrière des mâts et face à des géants : ce que l'œil du joueur subit, mesuré.
#include "camera/rig.h"

#include <chrono>
#include <cstdio>
#include <random>
#include <string>
#include <vector>

using namespace aelyra;
using body::Vec, body::clamp, body::flat, body::kRad, body::kUp, body::length, body::sane;
using camera::Rig;
using camera::Settings;

static int failures = 0;
static void check(bool ok, const std::string& what) { if (!ok) { std::printf("ECHEC %s\n", what.c_str()); ++failures; } }
static std::string text(double v) { char b[32]; std::snprintf(b, sizeof b, "%.2f", v); return b; }

struct Box { Vec low, high; };
constexpr double kBall = 12;

// Une bille contre des boîtes, comme le ferait le moteur : la boîte grossie du rayon, un peu large aux coins.
static double sweep(const std::vector<Box>& walls, const Vec& from, const Vec& to, double ball = kBall) {
    double best = 1;
    const double a[3] = {from.x, from.y, from.z}, d[3] = {to.x - from.x, to.y - from.y, to.z - from.z};
    for (const Box& w : walls) {
        const double low[3] = {w.low.x - ball, w.low.y - ball, w.low.z - ball}, high[3] = {w.high.x + ball, w.high.y + ball, w.high.z + ball};
        double in = 0, out = 1;
        for (int i = 0; i < 3; ++i) {
            if (std::fabs(d[i]) < 1e-9) { if (a[i] <= low[i] || a[i] >= high[i]) { in = 2; break; } continue; }
            const double p = (low[i] - a[i]) / d[i], q = (high[i] - a[i]) / d[i];
            in = std::max(in, std::min(p, q));
            out = std::min(out, std::max(p, q));
        }
        if (in < out && in < best) best = in;
    }
    return best;
}
static bool inside(const std::vector<Box>& walls, const Vec& p, double ball) {
    for (const Box& w : walls) if (p.x > w.low.x - ball && p.x < w.high.x + ball && p.y > w.low.y - ball && p.y < w.high.y + ball && p.z > w.low.z - ball && p.z < w.high.z + ball) return true;
    return false;
}

struct Walk {
    std::vector<Box> walls;
    Settings s;
    camera::Scene now;
    Rig rig;
    Vec eye;
    double rate = 60, fastest = 0, jerk = 0, up = 0, buried = 0;
    std::string worst{};
    bool begun = false;
    explicit Walk(double fps = 60) : rate(fps) { now.at = {0, 0, 90}; now.dt = 1 / fps; }
    const camera::View& step(const Vec& velocity) {
        now.at += velocity * now.dt;
        const Vec was = eye;
        const camera::View& v = rig.step(s, now, [this](const Vec& a, const Vec& b) { return sweep(walls, a, b); });
        eye = v.eye;
        if (begun) { fastest = std::max(fastest, length(eye - was) * rate); up = std::max(up, std::fabs(eye.z - was.z)); }
        if (inside(walls, eye, kBall * .9)) { ++buried; worst = "recul " + text(rig.arm()) + ", coup " + text(length(now.jolt)); }
        begun = true;
        return v;
    }
    double back() const { return rig.arm(); }
};

int main() {
    const Settings s;
    const Vec ahead{1, 0, 0};

    // ---- le regard n'a jamais de retard : tourner déplace l'œil à l'image même
    for (double yaw : {0., 40., 170., -90.}) for (double pitch : {-60., 0., 35.}) {
        Walk w;
        for (int i = 0; i < 30; ++i) w.step({});
        w.now.yaw = yaw * kRad; w.now.pitch = pitch * kRad;
        const Vec eye = w.step({}).eye;
        const double cp = std::cos(pitch * kRad), sp = std::sin(pitch * kRad), cy = std::cos(yaw * kRad), sy = std::sin(yaw * kRad);
        const Vec want = w.now.at + Vec{-sy, cy, 0} * s.aside + Vec{-sp * cy, -sp * sy, cp} * s.above - Vec{cp * cy, cp * sy, sp} * s.arm;
        check(length(eye - want) < 1e-6, "le regard est en retard de " + text(length(eye - want)) + " cm");
    }

    // ---- un escalier : le corps saute de marche en marche, l'œil glisse
    for (double rate : {30., 60., 144.}) for (double way : {1., -1.}) for (double speed : {250., 500., 750.}) {
        Walk w(rate);
        double x = 0, most = 0, last = 0, bump = 0;
        for (int i = 0; i < int(rate * 3); ++i) {
            x += speed / rate;
            const double floor = way * 16.7 * std::floor(x / 30);
            w.now.at.z = 90 + floor;
            const Vec eye = w.step(ahead * speed).eye;
            most = std::max(most, std::fabs(eye.z - w.now.at.z - s.above));
            const double rise = eye.z;
            if (i > int(rate)) bump = std::max(bump, std::fabs(rise - last) * rate);
            last = rise;
        }
        const double slope = speed * 16.7 / 30;      // ce que monterait une rampe de même pente
        const std::string what = "escalier à " + text(speed) + " cm/s et " + text(rate) + " images/s";
        check(bump < slope * 1.9 + 60, what + " : l'œil monte à " + text(bump) + " cm/s, une rampe à " + text(slope));
        check(most <= s.step_most + 1e-6, what + " : l'œil en retard de " + text(most) + " cm");
    }

    // ---- courir, s'arrêter, esquiver : l'œil ne saute pas, et rattrape
    for (double rate : {30., 60., 144.}) {
        Walk w(rate);
        for (int i = 0; i < int(rate); ++i) w.step(ahead * 650);
        const double late = w.now.at.x - s.arm - w.eye.x;
        check(late > 5 && late < 40, "en courant, le corps a " + text(late) + " cm d'avance");
        for (int i = 0; i < int(rate * .25); ++i) { w.now.dashing = true; w.step(ahead * 1600); }
        check(w.now.at.x - s.arm - w.eye.x <= s.trail_most + 1e-6, "l'esquive laisse l'œil trop loin");
        check(w.rig.step(s, w.now, nullptr).widen > 2, "l'élan ne se voit pas dans le champ");
        w.now.dashing = false;
        for (int i = 0; i < int(rate); ++i) w.step({});
        check(length(w.now.at + Vec{-s.arm, s.aside, s.above} - w.eye) < .5, "à l'arrêt, l'œil ne revient pas à sa place");
        check(w.rig.step(s, w.now, nullptr).widen < .1, "le champ ne revient pas");
    }

    // ---- la même marche à toute cadence
    Vec ends[3];
    int k = 0;
    for (double rate : {30., 60., 120.}) {
        Walk w(rate);
        w.walls = {{{-900, -80, 0}, {-150, 10, 400}}};
        for (int i = 0; i < int(rate * 2); ++i) { w.now.yaw = .5 * (i + 1) / rate; w.step(Vec{300, 120, 0}); }
        ends[k++] = w.eye;
    }
    check(length(ends[0] - ends[2]) < 9 && length(ends[1] - ends[2]) < 4, "l'œil dépend de la cadence : " + text(length(ends[0] - ends[2])) + " et " + text(length(ends[1] - ends[2])) + " cm");

    // ---- un mur dans le dos : jamais dedans, et elle repart doucement
    {
        Walk w;
        w.walls = {{{-260, -1000, 0}, {-230, 1000, 600}}};
        for (int i = 0; i < 60; ++i) w.step({});
        check(w.buried == 0 && w.back() < 230, "mur dans le dos : recul de " + text(w.back()));
        w.fastest = 0;
        w.walls.clear();
        for (int i = 0; i < 90; ++i) w.step({});
        check(w.fastest < 2600 && w.back() > s.arm - 2, "le mur parti, l'œil recule à " + text(w.fastest) + " cm/s, jusqu'à " + text(w.back()));
    }

    // ---- un mur de côté : elle avance avant qu'il n'arrive, de la moitié de ce qu'il prendra, d'après le côté le plus gêné
    {
        const auto ahead_of = [](const Walk& w, double way) {  // la part du recul libre, en regardant de `way` degrés à côté
            const double yaw = w.now.yaw + way * kRad;
            const Vec shoulder = w.now.at + Vec{-std::sin(w.now.yaw), std::cos(w.now.yaw), 0} * w.s.aside + kUp * w.s.above;
            return sweep(w.walls, shoulder, shoulder - Vec{std::cos(yaw), std::sin(yaw), 0} * w.s.arm);
        };
        for (const double side : {1., -1.}) for (const bool both : {false, true}) {
            Walk w;
            const auto wall = [&](double way, double off) { const double y = s.aside + way * (off + 50); w.walls.push_back({{-1000, y - 50, 0}, {1000, y + 50, 600}}); };
            wall(side, 130);
            if (both) wall(-side, 90);
            for (int i = 0; i < 90; ++i) w.step({});
            const double part = std::min(ahead_of(w, s.whisker), ahead_of(w, -s.whisker));
            check(part < .95 && ahead_of(w, 0) >= 1, "le mur devait se voir du coin de l'œil seulement : " + text(part));
            check(std::fabs(w.back() - s.arm * (1 + part) / 2) < 1, "un mur de côté : recul de " + text(w.back()) + " au lieu de " + text(s.arm * (1 + part) / 2));
        }
        // En se tournant vers lui : déjà avancée au moment où il arrive, donc moins de saut.
        double speed[2] = {0, 0}, arm[2] = {0, 0};
        for (const int with : {0, 1}) {
            Walk w;
            w.s.whisker = with ? s.whisker : 0;
            w.walls = {{{-1000, 170, 0}, {1000, 270, 600}}};
            for (int i = 0; i < 60; ++i) w.step({});
            w.fastest = 0;
            for (int i = 0; i < 90; ++i) {
                const double was = w.back();
                w.now.yaw -= kRad;
                w.step({});
                speed[with] = std::max(speed[with], (was - w.back()) * w.rate);
                if (!arm[with] && ahead_of(w, 0) < 1) arm[with] = was;
            }
            check(w.buried == 0, "en se tournant, l'œil entre dans le mur");
        }
        check(arm[0] > s.arm - 1 && arm[1] < s.arm * .88, "quand le mur arrive, elle est encore à " + text(arm[1]) + " cm");
        check(speed[1] < speed[0] * .8, "l'œil saute autant avec le coin de l'œil que sans : " + text(speed[1]) + " contre " + text(speed[0]) + " cm/s");
        // Un mât du coin de l'œil n'est pas un mur.
        Walk pole;
        pole.walls = {{{-345, -135, 0}, {-335, -125, 600}}};
        check(ahead_of(pole, s.whisker) < 1 || ahead_of(pole, -s.whisker) < 1, "le mât devait être sur le côté");
        for (int i = 0; i < 90; ++i) pole.step({});
        check(pole.back() > s.arm - 1, "un mât de côté ramène la caméra à " + text(pole.back()));
    }

    // ---- un obstacle qui s'écarte pendant qu'elle avance : elle repart de là, sans finir son élan
    {
        Walk w;
        for (int i = 0; i < 30; ++i) w.step({});
        w.walls = {{{-5000, -160, 0}, {5000, -150, 600}}, {{-330, -5000, 0}, {-300, 5000, 600}}};
        w.now.yaw = 0;
        w.step({});
        w.step({});
        w.walls.clear();
        const double then = w.back();
        double least = then;
        for (int i = 0; i < 20; ++i) { w.step({}); least = std::min(least, w.back()); }
        check(then < s.arm - 1 && least >= then - 1e-9, "l'obstacle parti, elle avance encore de " + text(then - least) + " cm");
    }

    // ---- poussé d'un coup, en hauteur ou de côté : l'œil suit, jamais plus loin que permis, jamais à travers un mur
    {
        Walk w;
        for (int i = 0; i < 30; ++i) w.step({});
        w.now.at.z += 200;
        double late = w.now.at.z + s.above - w.step({}).eye.z;
        check(late > 20 && late <= s.step_most + 1e-6, "monté de deux mètres, l'œil a " + text(late) + " cm de retard");
        for (int i = 0; i < 30; ++i) w.step({});
        for (int i = 0; i < 18; ++i) { w.step(ahead * 4000); late = w.now.at.x - s.arm - w.eye.x; check(late <= s.trail_most + 1e-6, "lancé à 40 m/s, l'œil a " + text(late) + " cm de retard"); }
        check(late > s.trail_most - 5, "il devait être au bout de son retard");
        for (int i = 0; i < 30; ++i) w.step({});
        w.now.at.x += 320;                  // un grand pas n'est pas une téléportation : elle glisse ; au-delà, elle y est tout de suite
        check(w.now.at.x - s.arm - w.step({}).eye.x > 20, "trois mètres d'un coup, et l'œil a sauté avec le corps");
        w.now.at.x += 400;
        check(std::fabs(w.now.at.x - s.arm - w.step({}).eye.x) < 1e-6, "posé ailleurs, et l'œil traîne");

        double after[2] = {0, 0};           // en l'air, elle suit de plus près qu'au pied d'une marche
        for (const bool grounded : {false, true}) {
            Walk fall;
            for (int i = 0; i < 30; ++i) fall.step({});
            fall.now.grounded = grounded;
            fall.now.at.z -= 40;
            for (int i = 0; i < 6; ++i) after[grounded] = fall.step({}).eye.z - fall.now.at.z - s.above;
        }
        check(after[0] > 0 && after[0] < after[1] * .7, "en l'air, l'œil a " + text(after[0]) + " cm de retard, contre " + text(after[1]) + " au sol");

        Walk through;
        through.now.yaw = body::kPi;
        for (int i = 0; i < 30; ++i) through.step({});
        through.walls = {{{-1000, 60, 0}, {1000, 70, 600}}};
        through.now.at.y = 130;             // de l'autre côté de la cloison, en une image
        for (int i = 0; i < 10; ++i) { const Vec eye = through.step({}).eye; check(sweep(through.walls, through.now.at, eye, 1) >= 1, "poussé à travers une cloison, l'œil est resté derrière"); }
        check(through.buried == 0, "et il ne reste pas dans la cloison");
    }

    // ---- un adversaire à peine trop grand, à mi-chemin : elle ne recule que de ce qu'il faut
    for (const double apart : {600., 2100., 3600.}) {
        Walk w;
        w.now.foe = s.giant + 200;
        w.now.apart = apart;
        for (int i = 0; i < 600; ++i) w.step({});
        const double want = s.arm + 200 * s.back * (apart < 1200 ? 1 : apart < 3000 ? .5 : 0);
        check(std::fabs(w.back() - want) < .5, "à " + text(apart) + " cm de lui, recul de " + text(w.back()) + " au lieu de " + text(want));
    }

    // ---- une valeur abîmée, une seule : la vue d'avant reste
    for (const int which : {0, 1, 2}) {
        Walk w;
        for (int i = 0; i < 30; ++i) w.step({});
        const Vec eye = w.eye;
        (which == 0 ? w.now.at.y : which == 1 ? w.now.yaw : w.now.pitch) = std::nan("");
        check(length(w.step({}).eye - eye) == 0, "une valeur abîmée a bougé l'œil");
    }

    // ---- un couloir étroit : l'œil reste à l'épaule, hors de la tête
    {
        Walk w;
        w.walls = {{{-60, -1000, 0}, {-50, 1000, 400}}};
        const camera::View v = w.step({});
        check(!v.hide && w.buried == 0, "dos au mur, l'épaule devait suffire");
        w.walls = {{{-60, -1000, 0}, {-28, 1000, 400}}};        // un autre corps, une porte qui se ferme : plus près que les murs
        w.walls.push_back({{-1000, 30, 0}, {1000, 60, 400}});
        w.walls.push_back({{-1000, -1000, 150}, {1000, 1000, 170}});
        for (int i = 0; i < 20; ++i) w.step({});
        check(w.step({}).hide && w.buried == 0, "coincé partout, le corps devait s'effacer");
    }
    // ---- entre deux distances, le corps garde l'état qu'il avait, au lieu de clignoter
    {
        double edge[2] = {0, 0};
        for (const bool away : {false, true}) {
            Walk w;
            w.s.aside = w.s.above = w.s.step = w.s.trail = 0;
            for (int i = 0; i <= 120; ++i) {
                w.s.arm = away ? i : 120 - i;
                for (int wait = 0; wait < 60; ++wait) w.step({});
                if (w.rig.step(w.s, w.now, nullptr).hide != away) { edge[away] = w.s.arm; break; }
            }
        }
        check(edge[0] < s.hide && edge[1] >= s.hide + 11, "il s'efface à " + text(edge[0]) + " cm et revient à " + text(edge[1]));
    }

    // ---- un mât passe entre l'œil et le corps : elle l'attend ; il reste : elle passe devant
    {
        Walk w;
        w.walls = {{{-200, 200, 0}, {-180, 220, 600}}};
        for (int i = 0; i < 20; ++i) w.step({});
        double least = 1e9;
        for (int i = 0; i < 120; ++i) { w.walls[0].low.y -= 4; w.walls[0].high.y -= 4; w.step({}); least = std::min(least, w.back()); }
        check(least > s.arm * .8, "un mât qui passe ramène la caméra à " + text(least) + " cm");
        w.walls = {{{-200, 30, 0}, {-180, 50, 600}}};
        for (int i = 0; i < 15; ++i) w.step({});
        check(w.back() > s.arm * .8, "le mât n'est pas attendu");
        for (int i = 0; i < 30; ++i) w.step({});
        check(w.back() < 190 && w.buried == 0, "le mât qui reste cache le corps : recul de " + text(w.back()));
    }

    // ---- une cloison est mince, mais ce n'est pas un mât : l'œil ne passe jamais derrière, même un instant
    for (const Box& wall : {Box{{-210, -1000, 0}, {-190, 1000, 600}}, Box{{-210, -1000, 0}, {-190, 200, 600}}}) {
        Walk w;
        for (int i = 0; i < 20; ++i) w.step({});
        w.walls = {wall};
        w.step({});
        check(w.back() < 190 && w.buried == 0, "l'œil reste derrière une cloison : recul de " + text(w.back()));
        // Et en se tournant vers elle depuis le côté.
        Walk turn;
        turn.walls = {wall};
        turn.now.yaw = -90 * kRad;
        double behind = 0;
        for (int i = 0; i < 90; ++i) { turn.now.yaw += kRad; const Vec eye = turn.step({}).eye; if (sweep(turn.walls, turn.now.at, eye, 1) < 1) ++behind; }
        check(behind == 0 && turn.buried == 0, "en se tournant, l'œil passe " + text(behind) + " images derrière la cloison");
    }
    // ---- un garde-corps, lui, se contourne par-dessus
    {
        Walk w;
        for (int i = 0; i < 20; ++i) w.step({});
        w.walls = {{{-205, -1000, 145}, {-195, 1000, 153}}};
        for (int i = 0; i < 10; ++i) w.step({});
        check(w.back() > s.arm * .8, "un garde-corps ramène la caméra à " + text(w.back()) + " cm");
    }

    // ---- un géant se regarde de plus loin, à ses pieds seulement ; un crabe n'y change rien
    {
        const auto at = [&](double tall, double apart) { Walk w; w.now.foe = tall; w.now.apart = apart; for (int i = 0; i < 240; ++i) w.step({}); return w.back(); };
        check(std::fabs(at(160, 300) - s.arm) < .5, "une petite créature déplace la caméra");
        check(at(1000, 400) > s.arm + 400, "un géant ne tient pas dans l'image");
        check(at(9000, 400) < s.arm + s.back_most + 1, "trop loin");
        check(std::fabs(at(1000, 4000) - s.arm) < .5, "un géant au loin déplace la caméra");
    }

    // ---- « réduire les mouvements » : rien ne tremble ni ne respire, le corps reste à sa place
    {
        Walk w;
        w.now.calm = true;
        w.now.sprinting = true;
        for (int i = 0; i < 60; ++i) check(std::fabs(w.step(ahead * 650).widen) < 1e-9, "le champ bouge malgré le réglage");
        check(std::fabs(w.now.at.x - s.arm - w.eye.x) < 1e-6, "l'œil traîne malgré le réglage");
    }

    // ---- posé ailleurs, par les yeux, et retour
    {
        Walk w;
        for (int i = 0; i < 30; ++i) w.step({});
        w.now.at = {90000, -4000, 2090};
        check(length(w.step({}).eye - (w.now.at + Vec{-s.arm, s.aside, s.above})) < 1e-6, "la caméra traverse le monde après une téléportation");
        w.now.eyes = true;
        const camera::View v = w.step({});
        check(v.hide && length(v.eye - w.now.at - kUp * 64) < 1e-6, "les yeux ne sont pas à leur place");
        w.now.eyes = false;
        w.fastest = 0;
        for (int i = 0; i < 60; ++i) w.step({});
        check(w.back() > s.arm - 3 && w.fastest < 5200, "de retour à l'épaule : " + text(w.back()) + " cm, à " + text(w.fastest) + " cm/s");
    }

    // ---- un coup pousse l'œil, jamais dans un mur
    {
        Walk w;
        w.walls = {{{-460, -1000, 0}, {-440, 1000, 600}}};
        for (int i = 0; i < 30; ++i) w.step({});
        for (int i = 0; i < 60; ++i) { w.now.jolt = {-30, 0, 20}; w.step({}); }
        check(w.buried == 0, "un coup pousse l'œil dans le mur");
        const Vec before = w.eye;
        w.now.jolt = {20, 0, 0};
        check(length(w.step({}).eye - before) > 5, "le coup ne se voit pas");
    }

    // ---- des mondes au hasard : jamais dans un mur, aucune valeur folle, et le recul n'est jamais brusque
    constexpr int kWorlds = 400;
    std::mt19937 dice(2027);
    const auto roll = [&](double low, double high) { return std::uniform_real_distribution<double>(low, high)(dice); };
    long frames = 0;
    double out = 0;
    for (int run = 0; run < kWorlds; ++run) {
        Walk w(run % 3 == 0 ? 30 : run % 3 == 1 ? 60 : 144);
        for (int i = 0; i < 14; ++i) {
            const Vec low{roll(-900, 900), roll(-900, 900), roll(0, 260) * (i % 2)};
            const Box b{low, low + Vec{roll(4, 400), roll(4, 400), roll(20, 500)}};
            if (!inside({b}, w.now.at, 60)) w.walls.push_back(b);
        }
        w.walls.push_back({{-5000, -5000, -50}, {5000, 5000, 0}});
        Vec v;
        for (int i = 0; i < 400; ++i, ++frames) {
            if (i % 30 == 0) v = {roll(-700, 700), roll(-700, 700), 0};
            w.now.yaw += roll(-.1, .1); w.now.pitch = clamp(w.now.pitch + roll(-.05, .05), -1.4, 1.2);
            w.now.sprinting = i % 50 < 20; w.now.dashing = i % 90 < 8; w.now.foe = i % 200 < 60 ? 900 : 0; w.now.apart = 500;
            w.now.jolt = i % 40 < 6 ? Vec{roll(-30, 30), roll(-30, 30), roll(-30, 30)} : Vec{};
            // Le corps ne traverse pas les murs non plus : 35 cm de rayon, 90 de demi-hauteur.
            const Vec next = w.now.at + v * w.now.dt;
            bool blocked = false;
            for (std::size_t b = 0; b + 1 < w.walls.size(); ++b) { const Box& x = w.walls[b]; blocked |= next.x > x.low.x - 36 && next.x < x.high.x + 36 && next.y > x.low.y - 36 && next.y < x.high.y + 36 && next.z > x.low.z - 91 && next.z < x.high.z + 91; }
            const double was = w.back();
            const camera::View& seen = w.step(blocked ? Vec{} : v);
            check(sane(seen.eye) && sane(seen.widen), "valeur folle");
            if (i) out = std::max(out, (w.back() - was) * w.rate);
        }
        check(w.buried == 0, "monde " + std::to_string(run) + " : " + text(w.buried) + " images dans un mur, " + w.worst);
    }
    check(out < 5500, "le recul part à " + text(out) + " cm/s");

    // ---- des données fausses ne cassent rien
    {
        Walk w;
        for (int i = 0; i < 10; ++i) w.step({});
        const double nan = std::nan("");
        const Vec good = w.eye;
        camera::Scene bad = w.now;
        bad.at.x = nan;
        check(length(w.rig.step(s, bad, nullptr).eye - good) < 1e-9, "une place fausse déplace l'œil");
        bad = w.now; bad.dt = nan; bad.jolt = {nan, 0, 0}; bad.foe = nan; bad.apart = nan;
        check(sane(w.rig.step(s, bad, [&](const Vec&, const Vec&) { return nan; }).eye), "un nombre faux passe dans l'œil");
        for (int i = 0; i < 90; ++i) w.step({});
        check(length(w.eye - good) < .5, "la caméra ne se remet pas d'une donnée fausse");
    }

    Walk w;
    w.walls = {{{-260, -1000, 0}, {-230, 1000, 600}}};
    const auto start = std::chrono::steady_clock::now();
    for (int i = 0; i < 200000; ++i) w.step(ahead * (i % 200 < 100 ? 300 : -300));
    const double cost = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - start).count() / 200000;
    if (failures) { std::printf("%d échecs\n", failures); return 1; }
    std::printf("OK camera : %ld images dans %d mondes au hasard, jamais dans un mur ; recul à %.0f cm/s au plus ; %.2f us par image\n", frames, kWorlds, out, cost);
}
