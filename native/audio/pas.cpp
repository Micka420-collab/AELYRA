#include "pas.h"

namespace aelyra::audio {
namespace {

constexpr double kGlance = 10;    // secondes entre deux regards sur chaque Titan : il fait quarante mètres entre-temps
constexpr double kSwing = 4;      // un pied reste en l'air au moins neuf secondes : à ce pas, aucun ne se pose sans être vu
constexpr double kLast = 60;      // un Titan qui s'arrête a posé son dernier pied moins d'une minute avant
constexpr double kFar = 1e18;

double ground(world::V3 p, double x, double y) { return world::hypot2(p.x - x, p.y - y); }

}  // namespace

Steps::Steps(const world::Ronde& ronde) : ronde_(ronde) {
    size_t most = 0;
    for (const world::Walker& w : ronde.walkers) most = most < size_t(w.legs()) ? size_t(w.legs()) : most;
    feet_.reserve(most);
}

double Steps::away(int walker, double x, double y, double at) const { return ground(ronde_.pose(walker, at).p, x, y); }

Step Steps::landing(int walker, double when, double from, double to) const {
    Step best;
    for (double t = from - 2 * kSwing; t <= to; t += kSwing) {
        ronde_.feet(walker, t, feet_);
        for (const world::Foot& f : feet_) {
            const double at = t + f.lands;
            if (f.down || at < from || at > to) continue;
            if (!best.ever || world::dabs(at - when) < world::dabs(best.at - when)) best = {true, walker, at, 0};
        }
    }
    return best;
}

Step Steps::closest(double x, double y, double from, double to, double reach) const {
    Step best;
    for (int w = 0; w < int(ronde_.walkers.size()); ++w) {
        double near = kFar, when = from;
        int at = 0, count = 0;
        for (double t = from; t <= to; t += kGlance, ++count) {
            const double d = away(w, x, y, t);
            if (d < near) { near = d; when = t; at = count; }
        }
        // Au bord de la fenêtre, on ne sait pas s'il s'approche encore ou s'il est déjà passé.
        if (near > reach || at == 0 || at == count - 1 || (best.ever && near >= best.distance)) continue;
        Step foot = landing(w, when, when - kLast, when + kLast);
        if (!foot.ever) continue;
        foot.distance = near;
        best = foot;
    }
    return best;
}

Step Steps::halt(double x, double y, double from, double to, double reach) const {
    Step best;
    for (int w = 0; w < int(ronde_.walkers.size()); ++w) {
        const world::Pose now = ronde_.pose(w, from);
        if (now.halted || from + now.left > to) continue;      // `left` : secondes avant l'arrivée
        const double stops = from + now.left;
        const double d = away(w, x, y, stops);
        if (d > reach || (best.ever && d >= best.distance)) continue;
        Step foot = landing(w, stops, stops - kLast, stops + 1);
        if (!foot.ever) continue;
        foot.distance = d;
        best = foot;
    }
    return best;
}

Step Steps::first(double x, double y, double from, double to, double reach) const {
    Step best;
    for (int w = 0; w < int(ronde_.walkers.size()); ++w) {
        if (away(w, x, y, (from + to) / 2) > reach) continue;
        Step foot = landing(w, from, from, to);
        if (!foot.ever || (best.ever && foot.at >= best.at)) continue;
        foot.distance = away(w, x, y, foot.at);
        if (foot.distance <= reach) best = foot;
    }
    return best;
}

Step Steps::under(double x, double y, double now, double ahead, double reach) const {
    Step best;
    for (int w = 0; w < int(ronde_.walkers.size()); ++w) {
        if (away(w, x, y, now) > reach + ronde_.walkers[size_t(w)].length) continue;
        ronde_.feet(w, now, feet_);
        for (const world::Foot& f : feet_) {
            const double d = ground(f.sole, x, y);
            if (!f.down && f.lands <= ahead && d <= reach && (!best.ever || now + f.lands < best.at)) best = {true, w, now + f.lands, d};
        }
    }
    return best;
}

}  // namespace aelyra::audio
