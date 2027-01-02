// Les gestes dans le jeu : aucun à-coup en les enchaînant ou en les coupant, des membres qui gardent leur longueur, et l'arme là où
// les effets la dessinent. « pose » rend des poses à comparer avec tools/vfx/gestes.py.
//
//     gesture_test design/vfx                         les essais
//     gesture_test design/vfx pose <taille>           lit « geste seconde » par ligne, rend prise, lame, avant-bras et os
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <random>

#include "combat/json.h"
#include "gesture/gait.h"
#include "gesture/gesture.h"

using namespace aelyra;
using namespace aelyra::gesture;
using body::kRad;
using body::kUp;

static int failures = 0;
static void check(bool ok, const std::string& what) {
    if (ok || ++failures > 40) return;
    std::printf("ECHEC %s\n", what.c_str());
    std::fflush(stdout);
}
static std::string text(double v) { char b[32]; std::snprintf(b, sizeof b, "%.3f", v); return b; }
static std::string slurp(const std::filesystem::path& p) { std::ifstream f(p, std::ios::binary); return {std::istreambuf_iterator<char>(f), {}}; }

static const Joint kLimbs[][2] = {{UpperArmR, LowerArmR}, {LowerArmR, HandR}, {ThighR, CalfR}, {CalfR, FootJR}, {UpperArmL, LowerArmL}, {LowerArmL, HandL}, {ThighL, CalfL}, {CalfL, FootJL},
                                  {PelvisJ, Spine1}, {Spine1, Spine2}, {Spine2, Spine3}, {Spine3, Neck}, {Neck, Head}, {FootJR, BallR}, {FootJL, BallL}};

static bool sound(const Placed& p) {
    for (int i = 0; i < kJoints; ++i) {
        const Quat& q = p.turn[i];
        if (!body::sane(p.at[i]) || !(std::fabs(q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w - 1) < 1e-6)) return false;
    }
    return body::sane(p.grip) && std::fabs(length(p.blade) - 1) < 1e-6;
}

// Un corps d'une autre taille et d'autres proportions : bras plus longs, jambes plus courtes.
static Build other(const Build& from, double scale, double arms) {
    Vec at[kJoints];
    for (int i = 0; i < kJoints; ++i) at[i] = from.at[i] * scale;
    for (int s : {int(UpperArmR), int(UpperArmL)}) for (int k = 1; k < 3; ++k) at[s + k] = at[s + k - 1] + (from.at[s + k] - from.at[s + k - 1]) * (scale * arms);
    return Build(at);
}

int main(int argc, char** argv) {
    const std::filesystem::path root = argc > 1 ? argv[1] : "design/vfx";
    std::map<std::string, std::string> files{{"squelette", slurp(root / "squelette.json")}, {"abilities", slurp(root / "../data/abilities.json")}};
    for (auto& f : std::filesystem::directory_iterator(root / "gestes")) if (f.path().extension() == ".json") files[f.path().stem().string()] = slurp(f.path());
    Book book;
    std::string error;
    const auto began = std::chrono::steady_clock::now();
    if (!book.load(files, error)) { std::printf("ECHEC %s\n", error.c_str()); return 1; }
    const double loading = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - began).count();

    if (argc > 2 && std::string(argv[2]) == "pose") {
        const Build build = argc > 3 ? other(book.build(), std::atof(argv[3]), 1) : book.build();
        std::string id;
        for (double t; std::cin >> id >> t;) {
            const Gesture* g = book.find(id);
            if (!g) return 1;
            Pose p = rest();
            for (int v = 0; v < kVoices; ++v) { double out[5]; if (!g->track[v].empty()) { read(g->track[v], t, out); std::copy(out, out + 5, p[size_t(v)].begin()); } }
            const Placed at = place(build, p, book.arm(g->weapon.empty() ? "epee" : g->weapon));
            const auto say = [](const Vec& v) { std::printf("%.6f %.6f %.6f ", v.x, v.y, v.z); };
            say(at.grip); say(at.blade); say(at.forearm);
            for (int j = 0; j < kJoints; ++j) { say(at.at[j]); say(at.at[j] + at.turn[j] * Vec{.1, .2, .3}); }
            std::printf("\n");
        }
        return 0;
    }

    // ---- données fausses : refusées, et le livre d'avant reste
    const auto refuses = [&](const std::string& file, const std::string& was, const std::string& now, const char* what) {
        auto bad = files;
        const size_t at = bad[file].find(was);
        check(at != std::string::npos, std::string("essai périmé : ") + what);
        if (at == std::string::npos) return;
        bad[file].replace(at, was.size(), now);
        std::string why;
        const size_t before = book.all().size();
        check(!book.load(bad, why) && !why.empty() && book.all().size() == before, std::string("accepte ") + what);
    };
    refuses("ab_sword_1", "\"cles\"", "\"clefs\"", "un geste sans pose");
    refuses("ab_sword_1", "\"bassin\"", "\"bassine\"", "une voie inconnue");
    refuses("ab_sword_1", "\"garde_epee\"", "\"garde_epi\"", "une garde inconnue");
    refuses("ab_sword_1", "\"epee\"", "\"epieu\"", "une arme inconnue");
    refuses("garde_epee", "\"bassin\": [", "\"bassin\": [0, ", "une valeur de trop");
    refuses("garde_epee", "\"t\": 0", "\"t\": 1e9", "un instant absurde");
    refuses("squelette", "\"pelvis\"", "\"pelvi\"", "un squelette sans bassin");
    { auto bad = files; bad.erase("abilities"); std::string why; check(!book.load(bad, why), "accepte des gestes sans les règles"); }
    { auto bad = files; bad.erase("squelette"); std::string why; check(!book.load(bad, why), "accepte des gestes sans squelette"); }

    // ---- les quarante techniques et les six des voies ont leur geste, et chaque école son arme
    Json rules;
    check(JsonReader::parse(files["abilities"], rules), "abilities.json illisible");
    int told = 0;
    for (const Json& row : rules["records"].items) {
        const std::string& school = row["class_id"].str();
        if (school.empty() && row["id"].str().compare(0, 8, "ab_voie_") != 0) continue;
        const Gesture* g = book.find(row["id"].str());
        check(g, row["id"].str() + " n'a pas de geste");
        if (!g) continue;
        ++told;
        double leap = 0;
        for (const Json& e : row["effects"].items) if (e["lands"].truthy()) leap = .25;  // le coup tombe avec le corps
        check(g->drawn == row["cast_s"].num() + leap, g->id + " ne connaît pas sa préparation");
        if (!school.empty()) check(book.weapon(school) == g->weapon && book.guard(g->weapon) == book.find(g->guard), g->id + " change l'arme ou la garde de son école");
        for (auto& cut : g->cuts) check(cut.second.second <= g->end && cut.second.first < cut.second.second, g->id + " : coupe hors du geste");
    }
    check(told >= 40, "seulement " + std::to_string(told) + " techniques ont un geste");

    // ---- l'arme suit le croissant que les effets dessinent, sur le chemin que le joueur emprunte vraiment
    Json cuts;
    check(JsonReader::parse(slurp(root / "coupes.json"), cuts), "coupes.json illisible");
    double worst = 0;
    int measured = 0;
    for (auto& entry : cuts["gestes"].fields) {
        const Gesture* g = book.find(entry.first);
        check(g, "coupe sans geste : " + entry.first);
        if (!g) continue;
        const Arm& arm = book.arm(g->weapon);
        for (const Json& cut : entry.second.items) {
            const auto window = g->cuts.find(cut["nom"].str());
            check(window != g->cuts.end(), entry.first + " : coupe inconnue « " + cut["nom"].str() + " »");
            if (window == g->cuts.end()) continue;
            Player player;
            player.play(book, *g, g->weapon);
            const auto& c = cut["centre"].items;
            const Vec centre{c[0].number, c[1].number, c[2].number};
            const double radius = cut["rayon"].num();
            for (double t = window->second.first; t <= window->second.second; t += .004) {
                const Placed at = place(book.build(), player.at(t), arm);
                const double far = length(at.grip + at.blade * (arm.length * book.build().scale) - centre);
                worst = std::max(worst, std::fabs(far - radius) / radius);
                ++measured;
            }
        }
    }
    check(measured > 500 && worst < .35, "la pointe s'écarte du croissant des effets de " + text(worst * 100) + " %");

    // ---- au moment du coup, une arme qui coupe va vite ; et le tranchant mène la coupe
    for (auto& entry : book.all()) {
        const Gesture& g = entry.second;
        const Arm& arm = book.arm(g.weapon);
        if (g.cuts.empty() || arm.left) continue;
        for (auto& cut : g.cuts) {
            double lead = 0, sum = 0, fastest = 0;
            Player player;
            player.play(book, g, g.weapon);
            Vec before;
            bool first = true;
            for (double t = 0; t <= cut.second.second; t += 1. / 120) {
                const Placed at = place(book.build(), player.at(t), arm);
                const Vec edge = player.edge(at), tip = at.grip + at.blade * arm.length;
                const Vec v = (tip - before) * 120, across = v - at.blade * dot(v, at.blade);
                if (!first && t >= cut.second.first) {
                    const double speed = length(across);
                    fastest = std::max(fastest, speed);
                    lead += speed * std::fabs(dot(body::unit(across, kUp), edge)) * (arm.single && dot(across, edge) < 0 ? -1 : 1);
                    sum += speed;
                }
                before = tip;
                first = false;
            }
            check(fastest > 4, g.id + "." + cut.first + " : l'arme ne dépasse pas " + text(fastest) + " m/s");
            check(lead > .55 * sum, g.id + "." + cut.first + " : le tranchant ne mène pas la coupe (" + text(lead / sum) + ")");
        }
    }

    // ---- une fiche ne demande jamais à un bras ou à une jambe d'aller plus loin qu'il ne peut
    for (auto& entry : book.all()) {
        const Gesture& g = entry.second;
        Player player;
        player.play(book, *book.guard(g.weapon), g.weapon);
        player.at(.5);
        player.play(book, g, g.weapon);
        double out = 0;
        for (double t = .1; t <= g.end; t += .01) out = std::max(out, place(book.build(), player.at(t), player.arm()).missing);
        check(out < .2, g.id + " : il manque " + text(out * 100) + " cm à un membre");
    }

    // ---- enchaîner, couper, recommencer au hasard : pas de saut, membres entiers, jamais un tour de trop
    std::mt19937 dice(7);
    std::vector<const Gesture*> all;
    for (auto& e : book.all()) all.push_back(&e.second);
    const Build big = other(book.build(), 1.13, 1.06), small = other(book.build(), .82, .95);
    size_t frames = 0;
    double fastest = 0, missing = 0;
    for (const Build* build : {&book.build(), &big, &small}) {
        for (int trip = 0; trip < 60; ++trip) {
            Player player;
            const Gesture* now = all[dice() % all.size()];
            // On ne change pas d'arme au milieu d'un geste : les fiches sans arme vont à toutes.
            std::string weapon = now->weapon;
            const auto any = [&] { const Gesture* g; do g = all[dice() % all.size()]; while (!g->weapon.empty() && !weapon.empty() && g->weapon != weapon); if (weapon.empty()) weapon = g->weapon; return g; };
            Placed last;
            bool first = true;
            for (int act = 0; act < 12; ++act) {
                const std::string held = weapon.empty() ? "epee" : weapon;
                const Arm& arm = book.arm(held);
                const double ease = dice() % 3 ? .1 : .22, until = (dice() % 3 ? 1.1 : .35 * double(dice() % 100) / 100) * now->end + .02, dt = 1. / (dice() % 2 ? 60 : 144);
                player.play(book, *now, held, ease);
                for (double t = 0; t < until; t += dt) {
                    const Placed at = place(*build, player.at(t), arm, false);
                    const Vec edge = player.edge(at);
                    ++frames;
                    if (!sound(at) || !(std::fabs(length(edge) - 1) < 1e-6) || !(std::fabs(dot(edge, at.blade)) < 1e-6)) { check(false, now->id + " à " + text(t) + " : pose folle"); break; }
                    for (auto& l : kLimbs) check(std::fabs(length(at.at[l[1]] - at.at[l[0]]) - length(build->at[l[1]] - build->at[l[0]])) < 2e-3, now->id + " : " + name(l[1]) + " change de longueur à " + text(t));
                    for (int j = 0; j < kJoints; ++j) if (parent(Joint(j)) == PelvisJ || j == Head) check(length(at.at[j] - at.at[parent(Joint(j))]) < 1, now->id + " : corps éclaté");
                    if (!first) for (Joint j : {HandR, HandL, FootJR, FootJL, Head, PelvisJ}) fastest = std::max(fastest, length(at.at[j] - last.at[j]) / dt);
                    missing = std::max(missing, at.missing);
                    last = at;
                    first = false;
                }
                // Après un geste mené à son terme, la pose ne garde aucun tour : sinon le suivant déroulerait le corps.
                now = now->guard.empty() || dice() % 4 == 0 ? any() : book.find(now->guard);
            }
        }
    }
    check(fastest < 60, "un membre part à " + text(fastest) + " m/s");

    // ---- revenir en garde après chaque geste : personne ne fait un tour de plus
    for (auto& e : book.all()) {
        const Gesture& g = e.second;
        if (g.guard.empty()) continue;
        Player player;
        const Arm& arm = book.arm(g.weapon);
        player.play(book, *book.find(g.guard), g.weapon);
        player.at(.9);
        player.play(book, g, g.weapon);
        for (double t = 0; t < g.end; t += .01) player.at(t);
        player.at(g.end);
        player.play(book, *book.find(g.guard), g.weapon, .22);
        double swept = 0;
        Placed last = place(book.build(), player.at(0), arm);
        for (double t = .005; t < .5; t += .005) {
            const Placed at = place(book.build(), player.at(t), arm);
            swept += body::angle(at.turn[PelvisJ] * -last.turn[PelvisJ]);
            last = at;
        }
        check(swept < 140 * kRad, g.id + " : le bassin tourne de " + text(swept / kRad) + " degrés pour revenir en garde");
    }

    // ---- une boucle ne saute pas, et l'horloge fait tomber le coup au bon moment
    for (auto& e : book.all()) if (e.second.loops()) {
        Player player;
        player.play(book, e.second, e.second.weapon);
        for (double t = 0; t < e.second.loop[0]; t += .01) player.at(t);
        const Placed a = place(book.build(), player.at(e.second.loop[1] - 1e-4), player.arm()), b = place(book.build(), player.at(e.second.loop[1] + 1e-4), player.arm());
        for (int j = 0; j < kJoints; ++j) check(length(a.at[j] - b.at[j]) < .02, e.first + " : la boucle saute de " + text(length(a.at[j] - b.at[j]) * 100) + " cm à " + name(Joint(j)));
    }
    check(std::fabs(sheet(.3, .5, .3) - .5) < 1e-12 && std::fabs(sheet(.15, .5, .3) - .25) < 1e-12 && std::fabs(sheet(.5, .5, .3) - .7) < 1e-12, "le coup ne tombe pas à la fin de la préparation");
    check(sheet(.2, 0, 0) == .2 && sheet(-1, .5, .5) == 0 && std::fabs(sheet(.08, .6, 0) - .6) < 1e-12 && sheet(.04, .6, 0) < .31, "un coup immédiat saute sa préparation");
    for (double cast : {0., .1, .25, .5, 1.4}) { double was = -1; for (double t = 0; t < 3; t += .01) { const double s = sheet(t, .5, cast); check(s > was || t == 0, "l'horloge recule"); was = s; } }

    // ---- marcher, courir, changer d'allure et de sens : le pied qui porte ne glisse pas, la jambe y arrive
    double slides = 0, short_by = 0, quickest = 0;
    for (const char* weapon : {"epee", "hache", "arc"}) for (double rate : {30., 60., 144.}) for (double aim : {0., 40., 90., 180., -130.}) for (double speed : {.8, 1.5, 2.6, 4.7, 7.9}) {
        const Arm& arm = book.arm(weapon);
        Pose stance = rest();
        for (int v = 0; v < kVoices; ++v) { double out[5]; if (!book.guard(weapon)->track[v].empty()) { read(book.guard(weapon)->track[v], 0, out); std::copy(out, out + 5, stance[size_t(v)].begin()); } }
        Gait gait;
        const Vec v{speed * std::cos(aim * kRad), speed * std::sin(aim * kRad), 0};
        const bool back = std::fabs(aim) > 105;
        const double hips = std::max(-75., std::min(75., back ? aim - (aim > 0 ? 180 : -180) : aim));
        Placed last;
        bool was[2] = {false, false};
        int held[2] = {0, 0}, steps = 0;
        const double cycle = Gait::period(speed);
        const int whole = int(rate * (1 + cycle * std::floor(2 / cycle)) + .5);  // des foulées entières, pour comparer les deux jambes
        for (int i = 0; i <= whole; ++i) {
            const Placed at = place(book.build(), gait.step(1 / rate, v, stance, hips), arm, false);
            check(sound(at), "marche folle");
            for (int side = 0; side < 2; ++side) {
                const Joint ball = side ? BallL : BallR;
                const bool down = gait.down(side);
                if (i > rate && down && was[side]) { slides = std::max(slides, length(body::flat(at.at[ball] - last.at[ball]) + v * (1 / rate)) * 100); ++held[side]; }
                if (i > rate && down && !was[side]) ++steps;
                if (i > rate) for (Joint j : {HandR, HandL, ball, Head}) quickest = std::max(quickest, length(at.at[j] - last.at[j]) * rate);
                was[side] = down;
            }
            if (i > rate) short_by = std::max(short_by, at.missing * 100);
            last = at;
        }
        const double pace = 2 * std::floor(2 / cycle);
        check(std::fabs(steps - pace) <= 1, "à " + text(speed) + " m/s : " + std::to_string(steps) + " pas au lieu de " + text(pace));
        check(std::abs(held[0] - held[1]) <= 2 + rate * .02, "il boite à " + text(speed) + " m/s : " + std::to_string(held[0]) + " images sur un pied, " + std::to_string(held[1]) + " sur l'autre");
    }
    check(slides < 1.2, "le pied qui porte glisse de " + text(slides) + " cm par image");
    check(short_by < 14, "il manque " + text(short_by) + " cm à une jambe qui marche");
    check(quickest < 26, "un membre de la marche part à " + text(quickest) + " m/s");

    // ---- le prix
    Player player;
    const Gesture& g = *book.find("ab_axe_8");
    player.play(book, *book.find(g.guard), g.weapon);
    player.play(book, g, g.weapon);
    double sum = 0;
    const auto start = std::chrono::steady_clock::now();
    const int rounds = 20000;
    for (int i = 0; i < rounds; ++i) { const Placed at = place(book.build(), player.at(1.8 * i / rounds), player.arm(), false); sum += at.grip.x + player.edge(at).x; }
    const double cost = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - start).count() / rounds;
    if (sum == 12345) std::printf("\n");
    if (failures) { std::printf("%d échecs\n", failures); return 1; }
    std::printf("OK gestes : %zu fiches lues en %.1f ms, %zu images, membre le plus rapide %.1f m/s, bras trop court de %.1f cm au plus, croissant tenu à %.0f %% près, %.1f us par corps ; marche : glissement %.2f cm, jambe trop courte de %.1f cm\n", book.all().size(), loading, frames, fastest, missing * 100, worst * 100, cost, slides, short_by);
}
