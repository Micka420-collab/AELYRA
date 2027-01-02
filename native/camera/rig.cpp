#include "camera/rig.h"

#include <algorithm>

namespace aelyra {
namespace camera {
using namespace body;

namespace {
// Vers un but plus proche, vite ; vers un but plus loin, doucement ; jamais au-delà de ce qui est libre.
void settle(Spring1& v, double goal, double most, double enter, double leave, double dt) {
    if (goal >= v.at) v.speed = std::max(v.speed, 0.);  // ce qui reste d'un élan vers l'avant la mènerait dans ce qu'elle vient de passer
    v.step(goal, goal < v.at ? enter : leave, dt);
    if (v.at > most) v = {most, std::min(v.speed, 0.)};
    if (v.at < 0) v = {0, 0};
}
}  // namespace

const View& Rig::step(const Settings& s, const Scene& now, const Free& free) {
    if (!sane(now.at) || !sane(now.yaw) || !sane(now.pitch)) return view_;
    const double dt = clamp(now.dt, 0, .1);
    const auto open = [&](const Vec& from, const Vec& to) { return free && length(to - from) > 1e-3 ? clamp(free(from, to), 0, 1) : 1; };
    // Plus loin qu'aucun élan ne va en une image : le corps a été posé ailleurs.
    const bool cut = first_ || length(now.at - was_) > 300 + 3000 * dt;
    if (cut) { *this = Rig(); first_ = false; side_.at = 1; }

    // Le corps d'abord : à plat il prend un peu d'avance, en hauteur les marches se fondent.
    const Vec moved = cut ? Vec{} : now.at - was_;
    was_ = now.at;
    rise_.at -= moved.z;
    rise_.step(0, now.grounded ? s.step : s.step * .6, dt);
    if (std::fabs(rise_.at) > s.step_most) rise_ = {clamp(rise_.at, -s.step_most, s.step_most), 0};
    if (now.calm || now.eyes) trail_ = {};
    else {
        trail_.at = trail_.at - flat(moved);
        trail_.step({}, s.trail, dt);
        trail_.at = limit(trail_.at, s.trail_most);
    }
    Vec late = trail_.at + kUp * rise_.at;
    // Le corps est passé par là, sauf si on l'a poussé de côté : au-delà de son propre volume, on vérifie.
    if (length(trail_.at) > 20) late = late * open(now.at, now.at + late);
    at_ = now.at + late;

    widen_.step(now.calm ? 0 : now.dashing ? s.dash : now.sprinting ? s.sprint : 0, s.widen, dt);
    view_.widen = widen_.at;

    const double cp = std::cos(now.pitch), sp = std::sin(now.pitch), cy = std::cos(now.yaw), sy = std::sin(now.yaw);
    const Vec ahead{cp * cy, cp * sy, sp}, right{-sy, cy, 0}, up{-sp * cy, -sp * sy, cp};
    if (now.eyes) {
        view_.eye = at_ + kUp * now.eyes_up;
        view_.hide = true;
        arm_ = {};                          // en revenant à l'épaule, elle recule depuis les yeux
        return view_;
    }

    // Un adversaire immense se regarde de plus loin, tant qu'on est à ses pieds.
    const double near = 1 - clamp((now.apart - 1200) / 1800, 0, 1);
    far_.step(clamp((now.foe - s.giant) * s.back, 0, s.back_most) * near, s.frame, dt);
    const double whole = s.arm + std::max(0., far_.at);

    // L'épaule, puis le recul : dans un couloir, la caméra reste à côté de la tête au lieu de s'y cacher.
    const Vec lean = right * s.aside + up * s.above;
    const double beside = open(at_, at_ + lean);
    settle(side_, beside, beside, s.enter, s.leave, dt);
    const Vec shoulder = at_ + lean * side_.at, goal = shoulder - ahead * whole;
    double most = open(shoulder, goal) * whole, wanted = most;
    // Un mât, un hauban ou un garde-corps n'est pas un mur : peu épais, et l'on en fait le tour de près, par les côtés ou par le haut et
    // le bas. Une cloison est mince aussi, mais rien ne la contourne.
    const auto slim = [&](const Vec& end, double reached, double& other) {
        other = open(end, shoulder) * whole;
        const double deep = whole - reached - other;
        if (other <= 0 || deep >= s.thin) return false;
        const Vec way = unit(end - shoulder, ahead * -1.), before = shoulder + way * std::max(reached - s.thin / 2, 0.);
        for (const Vec& axis : {unit(cross(way, kUp), right), kUp}) {
            bool round = true;
            for (const double side : {s.thin, -s.thin}) {
                const Vec beside_it = before + axis * side;
                round = round && open(before, beside_it) >= 1 && open(beside_it, beside_it + way * (deep + s.thin)) >= 1;
            }
            if (round) return true;
        }
        return false;
    };
    double other = 0;
    bool waits = false;
    if (most < whole) {
        // Entre l'œil et le corps, on l'attend un peu. Un mur, jamais.
        behind_ += dt;
        waits = slim(goal, most, other) && behind_ < s.patience && arm_.at >= whole - other;
        if (waits) most = wanted = whole;
    } else behind_ = 0;
    // Un mur vu du coin de l'œil : elle avance déjà un peu, et n'a plus à sauter quand il arrive.
    if (most >= whole && !waits) {
        double soft = 1;
        for (const double way : {s.whisker, -s.whisker}) {
            const Vec end = shoulder - around(kUp, way * kRad) * ahead * whole;
            const double part = open(shoulder, end);
            if (part < soft && !slim(end, part * whole, other)) soft = part;
        }
        wanted = whole * (1 - (1 - soft) * .5);
    }
    if (cut) arm_ = {std::min(wanted, most), 0};
    settle(arm_, wanted, most, s.enter, s.leave, dt);
    view_.eye = shoulder - ahead * arm_.at;
    if (sane(now.jolt) && length(now.jolt) > 1e-3) view_.eye += now.jolt * open(view_.eye, view_.eye + now.jolt);

    const Vec off = view_.eye - at_, trunk = off - kUp * clamp(off.z, -55, 55);
    view_.hide = length(trunk) < s.hide + (view_.hide ? 12 : 0);
    return view_;
}

}  // namespace camera
}  // namespace aelyra
