#include "gesture/performer.h"

#include <algorithm>

namespace aelyra {
namespace gesture {
namespace {

using body::around;
using body::clamp;
using body::flat;
using body::kRad;
using body::kUp;
using body::length;

constexpr double kKnee = .5;                // en se relevant, l'instant où un pied porte déjà
constexpr double kFade = .1;                // ce qu'un geste met à effacer la pose d'avant
double ramp(double a, double b, double v) { const double u = clamp((v - a) / (b - a), 0, 1); return u * u * (3 - 2 * u); }
double mix(double a, double b, double k) { return a + (b - a) * k; }
double heading(const Quat& q) { const Vec v = q * Vec{1, 0, 0}; return std::atan2(v.y, v.x); }

Quat blend(const Quat& a, const Quat& b, double k) {
    const double s = a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w < 0 ? -k : k, t = 1 - k;
    const Quat q{a.x * t + b.x * s, a.y * t + b.y * s, a.z * t + b.z * s, a.w * t + b.w * s};
    const double l = std::sqrt(q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w);
    return l > 1e-9 ? Quat{q.x / l, q.y / l, q.z / l, q.w / l} : b;
}
Quat part(const Quat& q, double k) { return blend({}, q, k); }
bool leg(int j) { return (j >= ThighR && j <= BallR) || j >= ThighL; }

// Une tenue respire : elle va de sa première à sa dernière pose, et en revient.
double breath(const Gesture& g, double clock) { return g.end * (.5 - .5 * std::cos(clock * body::kPi / std::max(g.end, .1))); }

// Un geste en marchant : les jambes restent à la marche, le buste et les bras au geste.
Pose walking(const Pose& g, const Pose& legs, double k) {
    Pose p = add(legs, gap(g, legs), 1);    // le geste, sans le tour entier qui le sépare de la marche
    if (k <= 0) return p;
    const double aim = .8 * (p[Hips][0] + p[Chest][0]), low = std::min(legs[Pelvis][2], mix(legs[Pelvis][2], p[Pelvis][2], .5));
    const double chest[3] = {clamp(aim - legs[Hips][0], -80, 80), p[Chest][1] + .5 * (p[Hips][1] - legs[Hips][1]), p[Chest][2] + .5 * p[Hips][2]};
    for (int c = 0; c < 3; ++c) p[Chest][size_t(c)] = mix(p[Chest][size_t(c)], chest[c], k);
    for (Voice v : {Hips, FootR, FootL}) for (size_t c = 0; c < 5; ++c) p[v][c] = mix(p[v][c], legs[v][c], k);
    for (size_t c = 0; c < 2; ++c) p[Pelvis][c] = mix(p[Pelvis][c], legs[Pelvis][c] + .5 * p[Pelvis][c], k);
    p[Pelvis][2] = mix(p[Pelvis][2], low, k);
    return p;
}

// Place à nouveau les articulations du haut du corps, quand leurs rotations ou le bassin ont changé. L'arme suit la main qui la tient.
void rebuild(const Build& build, const Placed& old, const Arm& arm, Placed& p) {
    for (int i = Spine1; i < kJoints; ++i) {
        if (leg(i)) continue;
        const Joint on = parent(Joint(i));
        p.at[i] = p.at[on] + p.turn[on] * (build.at[i] - build.at[on]);
    }
    const Joint hand = arm.left ? HandL : HandR;
    const Quat moved = p.turn[hand] * -old.turn[hand];
    p.grip = p.at[hand] + moved * (old.grip - old.at[hand]);
    p.blade = moved * old.blade;
    p.forearm = moved * old.forearm;
}

// Un genou ou un coude sous le sol tourne autour de son membre jusqu'à en sortir ; la hanche et la cheville, l'épaule et le poignet ne bougent pas.
template <class Floor> void free_joint(Placed& p, int top, const Floor& floor, double radius, body::Spring1& turn, double dt) {
    const Vec a = p.at[top], axis = unit(p.at[top + 2] - a, kUp), middle = a + axis * dot(p.at[top + 1] - a, axis), out = p.at[top + 1] - middle, side = body::cross(axis, out);
    // Hauteur au-dessus du sol, plan mais pas forcément plat : sur le cercle du genou, c'est un milieu et deux élans.
    const auto over = [&](const Vec& v) { return v.z - floor(v) - radius; };
    const double mid = over(middle), one_way = over(middle + out) - mid, other_way = over(middle + side) - mid, most = std::hypot(one_way, other_way);
    double goal = 0;
    if (mid + one_way < 0 && most > 1e-4) {
        const double high = std::atan2(other_way, one_way), swing = std::acos(clamp(-mid / most, -1, 1));
        const double one = body::wrap(high - swing), two = body::wrap(high + swing);
        goal = std::fabs(one - turn.at) < std::fabs(two - turn.at) ? one : two;
    }
    turn.step(goal, .006, dt);
    if (std::fabs(turn.at) < 1e-4) return;
    const Quat q = around(axis, turn.at);
    p.at[top + 1] = middle + q * out;
    p.turn[top] = q * p.turn[top];
    p.turn[top + 1] = q * p.turn[top + 1];
}

// Un avant-bras ne se tord pas plus loin que paume en l'air ou paume en bas : au-delà, c'est le coude qui tourne autour du bras, comme on
// le ferait, ou la main si elle ne tient rien. `grip` : ce que la main tient. Le poignet ne bouge pas, ni l'arme.
void wring(const Build& build, const Bulk& body, const Shaft& held, Placed& p, int top, double grip, double own, body::Spring1 (&turn)[2], bool first, double dt) {
    constexpr double kMost = 85 * kRad, kSame = 50 * kRad, kIn = 2.5;
    const int low = top + 1, end = top + 2;
    const Vec rest = unit(build.at[end] - build.at[low], -kUp), line = unit(p.at[end] - p.at[top], -kUp), out = p.at[low] - p.at[top] - line * dot(p.at[low] - p.at[top], line);
    const auto twist = [&](double by) {
        const Quat q = -(around(line, by) * p.turn[low]) * p.turn[end];
        return body::wrap(2 * std::atan2(q.x * rest.x + q.y * rest.y + q.z * rest.z, q.w));
    };
    const double now = twist(0), slope = std::max(.3, dot(line, unit(p.at[end] - p.at[low], line)));
    // Deux sens ramènent le poignet : le plus court, sauf si le coude entrait dans le corps, et sans changer d'avis pour un rien.
    const auto goal = [&](bool elbow, double was) {
        if (std::fabs(now) <= kMost) return 0.;
        double best = 0, least = 1e9;
        for (const double way : {1., -1.}) {
            const double most = way * kMost, full = now * way > 0 ? now : now + way * 2 * body::kPi;
            double by = (full - most) / (elbow ? slope : 1);
            if (elbow) for (int i = 0; i < 2; ++i) by += body::wrap(twist(by) - most) / slope;
            double cost = std::fabs(by) - (by * was > 0 ? std::min(kSame, std::fabs(was) * 2) : 0);
            if (elbow) {
                const Vec at = p.at[low] + around(line, by) * out - out;
                const double near = .2 * build.scale;
                cost += kIn * std::max(0., near - length(flat(at - p.at[Spine2]))) / near;
                for (int i = 0; i < held.count; ++i) cost += kIn * clamp(.08 - body::nearest(p.at[top], at, held.end[i][0], held.end[i][1]).distance, 0, .08) / .08;
            }
            if (cost < least) { least = cost; best = by; }
        }
        return best;
    };
    for (int i = 0; i < 2; ++i) {
        const double to = goal(i == 0, first ? 0 : turn[i].at) * (i ? 1 - grip : grip) * own;
        if (first) turn[i] = {to, 0}; else turn[i].step(to, .03, dt);
    }
    if (std::fabs(turn[0].at) > 1e-4) {
        // Le coude s'arrête où le bras toucherait l'arme ou le corps, s'il ne les touchait pas déjà.
        const auto deep = [&](double by) {
            const Vec at = p.at[low] + around(line, by) * out - out, half = (at + p.at[end]) * .5;
            double in = -1;
            for (int i = 0; i < held.count; ++i) in = std::max(in, .07 * build.scale - body::nearest(p.at[top], at, held.end[i][0], held.end[i][1]).distance);
            for (int v = 0; v < 7; ++v) in = std::max(in, body.part[v].radius + .035 * build.scale - body::nearest(half, p.at[end], body.part[v].a, body.part[v].b).distance);
            return in;
        };
        const double most = std::max(deep(0), 0.) + .002;
        const double whole = turn[0].at;
        const int steps = 1 + int(std::fabs(whole) / .26);
        double by = 0, far = whole;
        for (int i = 1; i <= steps; ++i) { far = whole * i / steps; if (deep(far) > most) break; by = far; }
        if (by != far) for (int i = 0; i < 4; ++i) { const double half = .5 * (by + far); (deep(half) > most ? far : by) = half; }
        const Quat q = around(line, by);
        p.at[low] += q * out - out;
        p.turn[top] = q * p.turn[top];
        p.turn[low] = q * p.turn[low];
    }
    if (std::fabs(turn[1].at) > 1e-4) p.turn[end] = around(unit(p.at[end] - p.at[low], line), -turn[1].at) * p.turn[end];
}

// Un bras dont le poignet est poussé, le coude où il était.
void bring(const Placed& old, Joint end, const Vec& goal, const Quat& turn, const body::Settings& s, Placed& p) {
    const Joint top = Joint(end - 2), mid = Joint(end - 1);
    const body::Leg pose{old.at[top] * 100, old.at[mid] * 100, old.at[end] * 100};
    const body::Reach r = reach(pose, goal * 100, pole(pose, Vec{0, 0, -1}), s);
    p.at[mid] = r.knee * .01;
    p.at[end] = r.ankle * .01;
    p.turn[top] = r.thigh * old.turn[top];
    p.turn[mid] = r.calf * old.turn[mid];
    p.turn[end] = turn * old.turn[end];
}

// De 0 à 1 : l'autre main tient-elle le manche ?
double hold(const Placed& p, Joint other, double scale) {
    const Vec apart = p.at[other] - p.grip;
    return 1 - ramp(.12 * scale, .2 * scale, length(apart - p.blade * dot(apart, p.blade)));
}

// Le geste posé sur un graphe d'animation : `up` pour le dos, la tête et les bras, `low` pour le bassin et les jambes.
Placed layer(const Build& build, const Placed& under, const Placed& over, const Arm& arm, double up, double low) {
    Placed p = under;
    const Vec to = over.at[PelvisJ];
    p.at[PelvisJ] = under.at[PelvisJ] * (1 - low) + to * low;
    // Le graphe garde ses jambes : le dos ne peut pas se tourner de plus de quatre-vingts degrés au-dessus d'elles.
    const double twist = body::wrap(heading(over.turn[Spine3]) - heading(under.turn[PelvisJ])) * (1 - low), most = 80 * kRad;
    const Quat back = around(kUp, clamp(twist, -most, most) - twist);
    for (int i = 0; i < kJoints; ++i) {
        const bool lower = i == PelvisJ || leg(i);
        p.turn[i] = blend(under.turn[i], lower ? over.turn[i] : back * over.turn[i], lower ? low : up);
    }
    for (int i : {ThighR, CalfR, FootJR, BallR, ThighL, CalfL, FootJL, BallL}) {
        const Joint on = parent(Joint(i));
        p.at[i] = p.at[on] + p.turn[on] * (build.at[i] - build.at[on]);
    }
    rebuild(build, over, arm, p);
    return p;
}

}  // namespace

Bulk bulk(const Build& build, const Placed& p, const Arm& arm) {
    const double k = build.scale;
    const Vec up = p.turn[Spine3] * Vec{0, 0, .08 * k}, wide = p.turn[Spine3] * Vec{0, .08 * k, 0}, crown = p.turn[Head] * Vec{0, 0, .09 * k};
    const Joint mine = arm.left ? UpperArmL : UpperArmR, other = arm.left ? UpperArmR : UpperArmL;
    return {{body::capsule(p.at[ThighR], p.at[CalfR], .075 * k), body::capsule(p.at[CalfR], p.at[FootJR], .05 * k), body::capsule(p.at[ThighL], p.at[CalfL], .075 * k), body::capsule(p.at[CalfL], p.at[FootJL], .05 * k),
             body::capsule(p.at[PelvisJ], p.at[Spine2], .12 * k), body::capsule(p.at[Spine3] + up + wide, p.at[Spine3] + up - wide, .115 * k), body::sphere(p.at[Head] + crown, .105 * k),
             body::capsule(p.at[mine], p.at[mine + 1], .045 * k), body::capsule(p.at[other], p.at[other + 1], .045 * k)}};
}

Shaft shaft(const Placed& p, const Vec& edge, const Arm& arm) {
    const auto at = [&](double x, double z) { return p.grip + edge * x + p.blade * z; };
    const Vec heel = at(arm.heel.x, arm.heel.z), tip = at(arm.tip.x, arm.tip.z);
    if (arm.heel.z < 0 && arm.tip.x != 0) return {{{at(0, -.06), heel}, {at(0, .06), tip}, {}}, 2};                          // arc : deux branches
    if (arm.heel.x != 0) return {{{at(0, -arm.apart * .9), at(0, arm.tip.z)}, {heel, tip}, {at(0, arm.tip.z - .2), at(arm.tip.x, arm.tip.z - .2)}}, 3};  // manche et tête déportée
    return {{{heel, tip}, {}, {}}, 1};
}

double inside(const Bulk& bulk, const Shaft& shaft, Vec* push, Vec* where) {
    double worst = -1e9;
    for (int i = 0; i < shaft.count; ++i)
        for (const body::Volume& v : bulk.part) {
            const body::Near n = body::nearest(shaft.end[i][0], shaft.end[i][1], v.a, v.b);
            if (v.radius - n.distance <= worst) continue;
            worst = v.radius - n.distance;
            if (push) *push = unit(n.on - n.at, body::cross(shaft.end[i][1] - shaft.end[i][0], v.b - v.a));
            if (where) *where = n.on;
        }
    return worst;
}

double held(double t, double at, double stop) {
    const double x = t - at, late = 2.4 * stop;
    if (!(x > 0) || !(stop > 0) || x >= stop + late) return t;
    if (x < stop) return at + x * .06;
    const double u = (x - stop) / late;
    return at + stop * .06 + (x - stop) + stop * .94 * u * u * (3 - 2 * u);
}

Performer::Performer(const body::Settings& s) : s_(s), lift_(s), turn_(s), weight_(s), flinch_(s), footing_(s) {}

void Performer::reset() {
    lift_.reset(); turn_.reset(); weight_.reset(); flinch_.reset(); footing_.reset(); gait_.reset();
    fresh_ = true;
    age_ = fade_;
}

void Performer::hit(const Vec& way, double force, bool heavy) {
    flinch_.hit(way, force);
    (heavy ? heavy_ : light_) = true;
}

void Performer::start(Act act, const Gesture* g, double fade) {
    act_ = g ? act : Act::None;
    gesture_ = g;
    clock_ = 0;
    pause_ = -1;
    fade_ = fade;
    age_ = -1;                              // l'écart se mesure une fois la nouvelle pose connue
}

void Performer::choose(const Book& book, const Scene& s, const std::string& weapon, const Vec& way) {
    // Relevé par un allié, ou de lui-même : le corps se remet debout. Ce qu'on lui demande attend qu'un genou soit sous lui.
    if (s.alive && !s.thrown) {
        if (act_ == Act::Dead) if (const Gesture* g = book.find("releve")) return start(Act::Rise, g, .12);
        if (act_ == Act::Rise && clock_ < kKnee) return;
    }
    const bool dashes = s.lunging && !lunging_, casts = s.cast && s.live && s.serial != serial_;
    lunging_ = s.lunging;
    const bool heavy = heavy_, light = light_, parry = parry_;
    heavy_ = light_ = parry_ = false;
    if (s.serial != serial_ && (casts || !s.cast)) serial_ = s.serial;

    // Ce qui s'impose au corps, du plus fort au plus faible.
    if (!s.alive) { if (act_ != Act::Dead) { const Gesture* g = book.find("mort"); start(Act::Dead, g ? g : book.find("projete"), .12); } return; }
    if (s.thrown) { if (act_ != Act::Thrown) start(Act::Thrown, book.find("projete"), .06); return; }
    if ((act_ == Act::Thrown || (act_ == Act::Rise && !s.stunned)) && gesture_ && clock_ < gesture_->end && !casts && !dashes) return;  // il se relève
    if (act_ == Act::Thrown && !casts && !dashes && !s.stunned) if (const Gesture* g = book.find("releve")) { start(Act::Rise, g, .12); clock_ = kKnee; return; }  // il était retombé sur un genou
    if (s.stunned) {
        if (act_ == Act::Stun) return;
        const Gesture* g = book.find("etourdi_" + weapon);
        return start(Act::Stun, g ? g : book.find("etourdi"), .14);
    }
    if (casts) return start(Act::Cast, s.cast, kFade);
    if (act_ == Act::Cast && gesture_ && s.cast == gesture_ && s.live) return;
    if (dashes && !heavy) {                 // un élan sans technique : une esquive, du côté où elle part
        const double side = std::atan2(way.y, way.x) / kRad;
        const char* id = length(way) < .5 || std::fabs(side) > 135 ? "esquive_arriere" : std::fabs(side) < 45 ? "esquive_avant" : side > 0 ? "esquive_droite" : "esquive_gauche";
        return start(Act::Dodge, book.find(id), .1);
    }
    if (heavy) return start(Act::Heavy, book.find("touche_lourd"), .05);
    const Gesture* up = book.find("garde_tenue");
    if (up && up->weapon != weapon) up = nullptr;
    if (parry && up) return start(Act::Parry, book.find("garde_parfaite"), .04);

    // Ce qui finit tout seul.
    const bool once = act_ == Act::Light || act_ == Act::Parry || act_ == Act::Heavy || act_ == Act::Dodge || act_ == Act::Cast;
    if (once && gesture_ && show_.time < gesture_->end && !(act_ == Act::Cast && s.cast == gesture_ && !s.live && show_.time < gesture_->drawn)) return;
    if (s.guarding && up) { if (act_ != Act::Guard) start(Act::Guard, up, kFade); return; }
    if (light && act_ == Act::None && length(flat(s.velocity)) < 60) return start(Act::Light, book.find("touche_leger"), .05);
    if (act_ != Act::None) start(Act::None, nullptr, .2);
}

const Show& Performer::step(const Book& book, const Build& build, const Scene& s, const Look& look, const Placed* under) {
    static const std::string bare;
    if (!(s.dt > 0) && !fresh_) return show_;
    if (s.dt > .25) reset();
    const double dt = clamp(s.dt, 0, .1);
    const std::string& weapon = s.weapon ? *s.weapon : bare;
    const bool first = fresh_, swap = weapon != weapon_;
    fresh_ = false;
    if (swap) { weapon_ = weapon; if (act_ == Act::None) start(Act::None, nullptr, .25); }

    const Quat turned = around(kUp, s.yaw);
    const Vec velocity = body::sane(s.velocity) ? s.velocity : Vec{}, way = -turned * flat(velocity) * .01;
    const double speed = length(way);
    const Act before = act_;
    choose(book, s, weapon, way);
    const bool whole = act_ == Act::Dodge || act_ == Act::Thrown || act_ == Act::Dead || act_ == Act::Rise;  // le geste a tout le corps, jambes comprises
    const auto ease = [&](body::Spring1& spring, double goal, double halflife) { if (first) spring = {goal, 0}; else spring.step(goal, halflife, dt); return clamp(spring.at, 0, 1); };
    const double ready = ease(ready_, s.fighting || act_ == Act::Cast || act_ == Act::Guard ? 1 : 0, s.fighting ? .07 : .22);
    const double air = ease(air_, !s.grounded && !s.lunging && !whole ? 1 : 0, s.grounded ? .035 : .06);

    // La tenue : la garde de l'arme, ou le repos.
    clock_ += dt;
    const Gesture* guard = book.guard(weapon);
    const Gesture* calm = book.find(weapon.empty() ? "repos_neutre" : "repos_" + weapon);
    Pose stance = guard ? read(*guard, breath(*guard, clock_), rest()) : rest();
    if (calm && ready < 1) stance = add(stance, gap(read(*calm, breath(*calm, clock_), rest()), stance), 1 - ready);

    // Les jambes : la marche, et le saut.
    const body::Swing swing = turn_.step(dt, s.grounded && !whole ? way * 100 : Vec{});
    const double hips = swing.hips / kRad;
    Pose legs = gait_.step(dt, s.grounded && !s.lunging ? way : way * .2, stance, hips, build.scale, grade_.at);
    const double climb = first ? velocity.z : (climb_.step(velocity.z, .04, dt), climb_.at);
    if (first) climb_ = {velocity.z, 0};
    if (air > 0) {
        const Gesture* rise = book.find("saut");
        const Gesture* fall = book.find("chute");
        if (rise && fall) {
            const Pose a = read(*rise, 0, legs), b = read(*fall, 0, legs);
            legs = add(legs, gap(add(a, gap(b, a), ramp(200, -250, climb)), legs), air);
        }
    }

    // Le geste.
    Pose pose = legs;
    double moving = 1;
    if (gesture_) {
        if (gesture_ != player_.gesture() || before != act_ || clock_ <= dt) { player_.show(pose_); player_.play(book, *gesture_, weapon, 0); }
        double t = clock_;
        if (act_ == Act::Cast && s.cast == gesture_) {
            t = sheet(s.since, gesture_->drawn, s.prepare);
            if (s.touched && pause_ < 0 && t >= gesture_->drawn) {
                pause_ = t;                 // l'arme s'arrête où elle touche : au milieu de sa coupe
                for (const auto& cut : gesture_->cuts) if (cut.second.second >= t) { pause_ = std::max(t, .5 * (cut.second.first + cut.second.second)); break; }
            }
            if (pause_ >= 0) t = held(t, pause_, s.stop);
        }
        else if (act_ == Act::Cast) t = show_.time + dt;  // le serveur n'en parle plus : il finit tout seul
        else if (act_ == Act::Dead && gesture_->id != "mort") t = std::min(t, .6);
        show_.time = t;
        const Pose& g = player_.at(t);
        const double spins = 1 - ramp(80, 140, std::fabs(g[Hips][0] - (g[Hips][0] > 300 ? 360 : g[Hips][0] < -300 ? -360 : 0)));
        const double free = whole ? (act_ == Act::Dodge && !s.lunging ? ramp(.25, .6, t) : act_ == Act::Rise ? ramp(kKnee, kKnee + .25, t) : 0) : s.lunging ? 0 : spins;
        moving = ease(moving_, std::max(ramp(.2, 1, speed) * (s.grounded ? 1 : 0), whole ? 0 : air) * free, .035);
        pose = walking(g, legs, moving);
    }
    else {
        moving_ = {1, 0};
        show_.time = clock_;
        if (guard && (guard != player_.gesture() || swap)) player_.play(book, *guard, weapon, 0);
        player_.at(.1);
    }

    // Un changement de geste ne saute jamais : ce qui sépare les deux poses s'efface.
    if (age_ < 0) { gap_ = first ? Pose{} : gap(pose_, pose); age_ = 0; }
    else age_ += dt;
    if (age_ < fade_) pose = add(pose, gap_, 1 - ramp(0, fade_, age_));
    pose_ = pose;

    const Arm& arm = book.arm(weapon);
    Placed p = place(build, pose, arm, false);
    double own = 1;                         // part des bras que le geste décide ; le reste vient d'un graphe d'animation
    if (under) {
        const double up = own = ease(over_, gesture_ ? 1 : ready, gesture_ ? .03 : .08), low = ease(legs_, gesture_ && !s.lunging && !whole ? 1 - moving : whole || (gesture_ && s.lunging) ? 1 : 0, .035);
        p = layer(build, *under, p, arm, up, low);
    }
    show_.act = act_;
    show_.gesture = gesture_;
    show_.hips = hips;
    show_.backward = swing.backward;
    const bool strikes = act_ == Act::Cast || act_ == Act::Guard || act_ == Act::Parry;
    shelter(build, s, look, first, p);
    lie(s, look, build.scale, strikes || ready > 0, first, p);
    if (first) aim_ = {strikes ? 1. : ready, 0};
    else aim_.step(whole ? 0 : strikes ? 1 : ready, .06, dt);
    stand(build, s, look, s.yaw + (moving > .5 ? swing.hips : 0), arm, p);
    // La main qui tient l'arme serre ; l'autre, selon sa prise, la corde qu'elle tire, ou ses poings levés quand il n'y a pas d'arme.
    const double loose = std::max({.2, clamp(pose[Grip][0], 0, 1), ready * (arm.left ? .75 : weapon.empty() ? 1. : 0.)});
    show_.fist[arm.left] = weapon.empty() ? loose : 1;
    show_.fist[!arm.left] = loose;
    show_.edge = player_.edge(p);
    face(build, s, whole, first, p);
    brace(build, s, look, arm, first, p, show_.edge);
    if (act_ == Act::Dead) own *= 1 - ramp(.5, .7, show_.time);  // étendu, un coude n'a plus la place de tourner
    const Shaft carried = shaft(p, show_.edge, arm);
    const Bulk trunk = bulk(build, p, arm);
    for (int side = 0; side < 2; ++side) {
        const bool holds = !weapon.empty() && (side == 1) == arm.left;
        wring(build, trunk, carried, p, side ? UpperArmL : UpperArmR, holds ? 1 : weapon.empty() ? 0 : clamp(pose[Grip][0], 0, 1), own, wring_[side], first, clamp(s.dt, 0, .1));
    }
    clear(build, s, look, arm, p, show_.edge);
    show_.body = p;
    return show_;
}

// La tête suit une cible : on voit qui va frapper qui avant que le coup parte. Le cou en prend sa part. Passé l'épaule elle renonce, et ne
// reprend qu'une fois la cible revenue un peu plus devant, pour ne pas battre d'un côté à l'autre.
void Performer::face(const Build& build, const Scene& s, bool whole, bool first, Placed& p) {
    constexpr double kSide = 75 * kRad, kUpDown = 32 * kRad, kLose = 116 * kRad, kFind = 100 * kRad, kShare = .4, kNear = .3;
    const Quat chest = p.turn[Spine3], own = -chest * p.turn[Head];
    const Vec ahead = own * Vec{1, 0, 0};
    const double side = std::atan2(ahead.y, ahead.x), high = std::asin(clamp(ahead.z, -1, 1));
    double goal[2] = {0, 0};
    const Vec to = -chest * (-around(kUp, s.yaw) * ((s.focus - s.at) * .01) - p.at[Head]);
    const double far = std::hypot(to.x, to.y), turn = std::atan2(to.y, to.x);
    minds_ = s.minding && !whole && act_ != Act::Stun && body::sane(s.focus) && far > kNear && std::fabs(turn) < (minds_ ? kLose : kFind);
    if (minds_) {
        goal[0] = clamp(turn, -kSide, kSide) - side;
        goal[1] = clamp(std::atan2(to.z, far), -kUpDown, kUpDown) - high;
    }
    for (int i = 0; i < 2; ++i) if (first) glance_[i] = {goal[i], 0}; else glance_[i].step(goal[i], s.fighting ? .07 : .14, clamp(s.dt, 0, .1));
    if (std::fabs(glance_[0].at) + std::fabs(glance_[1].at) < 1e-4) return;
    // Un buste qui fouette pendant un coup ne dévisse pas la nuque : elle ne va jamais plus loin que sa limite, ou que le geste lui-même.
    const double most = std::max(kSide, std::fabs(side)), yaw = clamp(side + glance_[0].at, -most, most) - side;
    const auto turned_by = [&](const Quat& joint, double k) {
        return chest * around(kUp, side + yaw * k) * around({0, 1, 0}, -glance_[1].at * k) * around(kUp, -side) * (-chest * joint);
    };
    p.turn[Neck] = turned_by(p.turn[Neck], kShare);
    p.turn[Head] = turned_by(p.turn[Head], 1);
    p.at[Head] = p.at[Neck] + p.turn[Neck] * (build.at[Head] - build.at[Neck]);
}

// La capsule reste droite quand le corps se penche : un buste ou une tête qui entrerait dans le mur recule, les pieds où ils étaient.
void Performer::shelter(const Build& build, const Scene& s, const Look& look, bool first, Placed& p) {
    constexpr double kMost = .32, kBody = .34;
    const bool on = s.walls && look && !s.lunging && act_ != Act::Dead && act_ != Act::Rise && act_ != Act::Dodge && act_ != Act::Thrown;
    Vec goal;
    if (on) for (Joint j : {Spine3, Head}) {
        const Vec at = p.at[j] + goal, out = unit(flat(at), Vec{1, 0, 0});
        const double wide = (j == Head ? .13 : .15) * build.scale, far = length(flat(at)) + wide;
        if (far < kBody * build.scale) continue;
        const Quat facing = around(kUp, s.yaw);
        const body::Ground g = look({s.at + facing * (Vec{0, 0, at.z} * 100), s.at + facing * ((Vec{0, 0, at.z} + out * far) * 100)});
        if (!g.hit || !body::sane(g.point) || !body::sane(g.normal)) continue;
        const Vec face = flat(-facing * g.normal);
        if (length(face) < .7) continue;
        const double deep = wide - dot(at - -facing * ((g.point - s.at) * .01), unit(face, out));
        if (deep > 0) goal = body::limit(goal + unit(face, out) * deep, kMost);
    }
    if (first) back_ = {goal, {}}; else back_.step(goal, dot(goal, goal) > dot(back_.at, back_.at) ? .015 : .08, clamp(s.dt, 0, .1));
    if (length(back_.at) < 1e-5) return;
    const Vec feet[2] = {p.at[FootJR], p.at[FootJL]}, toes[2] = {p.at[BallR], p.at[BallL]};
    for (Vec& v : p.at) v += back_.at;
    p.grip += back_.at;
    const Placed old = p;
    for (int i = 0; i < 2; ++i) {
        bring(old, i ? FootJL : FootJR, feet[i], {}, s_, p);
        p.at[i ? BallL : BallR] = toes[i] + p.at[i ? FootJL : FootJR] - feet[i];
    }
}

// Ni les mains ni l'arme n'entrent dans un mur, un pilier ou un plafond. Une main recule devant lui ; l'arme se couche le long de sa
// face, et y glisse si elle frappait. Droit devant, elle passe par le haut au lieu de sauter d'un côté à l'autre. Le sol et ce qui ne
// monte pas plus haut que le genou sont l'affaire de `clear`, qui lève l'arme au-dessus.
void Performer::brace(const Build& build, const Scene& s, const Look& look, const Arm& arm, bool first, Placed& p, Vec& edge) {
    constexpr double kSkin = .03, kPull = .35, kBody = .34, kSill = .5, kBelly = .27;
    const double dt = clamp(s.dt, 0, .1);
    const bool on = s.walls && look && act_ != Act::Dead && act_ != Act::Rise, armed = !weapon_.empty() && arm.tip.z > 0;
    const Joint hand = arm.left ? HandL : HandR, other = arm.left ? HandR : HandL;
    const Quat facing = around(kUp, s.yaw);
    show_.rub = {};
    if (first) scrape_ = -1;
    struct Face { Vec at, out; bool met = false; };
    const auto face = [&](const Vec& from, const Vec& to) {
        Face f;
        // La capsule tient déjà les murs à distance : ce qui reste au-dessus d'elle n'a rien à chercher.
        if (!on || (std::hypot(to.x, to.y) < kBody * build.scale && to.z < 1.9 * build.scale)) return f;
        const body::Ground g = look({s.at + facing * (from * 100), s.at + facing * (to * 100)});
        if (!g.hit || !body::sane(g.point) || !body::sane(g.normal)) return f;
        f.at = -facing * ((g.point - s.at) * .01);
        f.out = -facing * unit(g.normal, kUp);
        f.met = f.out.z < .5 && dot(f.out, to - from) < 0;
        if (f.met && f.at.z < 1.5) {            // un mur, une caisse ou un escalier ? Plus haut, le mur continue, la caisse s'arrête, l'escalier recule.
            const Vec eye{0, 0, f.at.z + .35}, way = unit(flat(f.at), -f.out), here = flat(f.at) + eye;
            const body::Ground up = look({s.at + facing * (eye * 100), s.at + facing * ((here + way * 1.2) * 100)});
            const bool hit = up.hit && body::sane(up.point), same = hit && dot(-facing * ((up.point - s.at) * .01) - here, way) < .25;
            f.met = same || (!hit && f.at.z > kSill);
        }
        return f;
    };

    Vec push[2];
    for (Joint end : {HandR, HandL}) {
        // Depuis l'axe du corps, que la capsule garde toujours hors des murs : une épaule penchée en avant peut déjà y être.
        const Vec top{0, 0, p.at[end - 2].z}, wrist = p.at[end], fingers = wrist + unit(wrist - p.at[end - 1], kUp) * (.09 * build.scale);
        const Face f = face(top, fingers + unit(fingers - top, kUp) * kSkin);
        if (f.met) push[end == HandL] = body::limit(f.out * std::max(0., kSkin - std::min(dot(fingers - f.at, f.out), dot(wrist - f.at, f.out))), .5);
    }
    const double holds = armed ? hold(p, other, build.scale) : 0;
    Vec& mine = push[arm.left];
    if (const Vec& also = push[!arm.left]; holds > 0 && length(also) > length(mine)) mine = mine * (1 - holds) + also * holds;

    Quat turn;
    Face touched, scraped;
    if (armed && on) {
        const Shaft all = shaft(p, edge, arm);
        Vec ends[2], tips[2][4];                // de part et d'autre de la main : le bout le plus loin, et tout ce qui dépasse
        double wide[2]{};
        int many[2]{};
        for (int i = 0; i < all.count; ++i) for (const Vec& v : all.end[i]) {
            const Vec r = v - p.at[hand];
            const int back = dot(r, p.blade) < 0;
            if (many[back] < 4) tips[back][many[back]++] = r;
            if (dot(r, r) > dot(ends[back], ends[back])) ends[back] = r;
        }
        for (int i = 0; i < 2; ++i) for (int j = 0; j < many[i]; ++j) wide[i] = std::max(wide[i], length(cross(tips[i][j], unit(ends[i], kUp))));
        for (int i = 0; i < 6; ++i) {           // trois fois chaque bout : dans un angle ou un couloir, quitter un mur mène à l'autre
            if (i >= 2 && i % 2 == 0 && !touched.met) break;
            if (i % 2 == 0) touched.met = false;
            const Vec& end = ends[i % 2];
            const double far = length(end);
            if (far < .15) continue;
            const Vec held = p.at[hand] + mine, aim = turn * end * (1 / far);
            const Face f = face(held, held + aim * (far + kSkin + wide[i % 2]));
            if (!f.met) continue;
            Vec low = aim * far;                // le fer d'une hache touche avant le bout de son manche
            for (int j = 0; j < many[i % 2]; ++j) if (const Vec r = turn * tips[i % 2][j]; dot(r, f.out) < dot(low, f.out)) low = r;
            const double reach = length(low);
            const Vec way = low * (1 / reach);
            const double square = clamp(-dot(way, f.out), 0, 1), room = dot(held - f.at, f.out) - kSkin, deep = reach * square - room;
            if (deep <= 0) continue;
            // De face, la main recule d'abord : une pointe qui bute ne se plie pas.
            double pull = std::min(deep, kPull) * square * square;
            if (held.z < 1.75 * build.scale) {  // sans rentrer les bras dans le ventre
                const Vec h = flat(held), away = unit(flat(f.out), kUp);
                const double ahead = -dot(h, away), beside = length(h + away * ahead), belly = kBelly * build.scale;
                if (ahead > 0 && beside < belly) pull = std::min(pull, std::max(0., ahead - std::sqrt(belly * belly - beside * beside)));
            }
            mine += f.out * pull;
            const double sine = clamp((room + pull) / reach, -.2, 1);
            const Vec high = unit(kUp - f.out * f.out.z, Vec{1, 0, 0});
            Vec along = unit(way + f.out * square + high * (.6 * ramp(.5, 1, square) * ramp(0, .25, deep)), high);
            // Le mur dans le dos, la lame ne passe pas par le corps : elle se dresse, ou pend, du côté de la main.
            const Vec side = unit(cross(kUp, f.out), Vec{1, 0, 0});
            const double run = dot(along, side), off = dot(held, side);
            double turned = 0;
            if (run * off < 0) {
                const double gap = -dot(held, f.out) - pull + sine * std::min(reach, std::abs(off / run));
                turned = (1 - ramp(.18, .32, gap / build.scale)) * ramp(0, .08, std::abs(off));
                along = unit(along - side * (run * 1.2 * turned) + high * ((along.z < -.2 ? -1 : 1) * std::abs(run) * turned), high);
            }
            // Plus longue que la main n'est haute, la lame traîne le long du mur au lieu de s'enfoncer dans le sol.
            if (const double most = clamp((held.z - bed(held) - .04) / reach, 0, 1); s.grounded && along.z < -most)
                along = side * (std::sqrt(1 - most * most) * ((turned > .5 || run * off >= 0 ? off : run) < 0 ? -1 : 1)) - kUp * most;
            turn = body::between(way, along * std::sqrt(1 - sine * sine) - f.out * sine, high) * turn;
            touched = scraped = f;
        }
    }
    const double quick = act_ == Act::Cast || act_ == Act::Parry ? .006 : .015;
    // Vite quand il faut, sans hâte pour revenir : une arme ne tremble pas contre un mur inégal.
    const auto ease = [&](body::Spring& at, const Vec& goal) { if (first) at = {goal, {}}; else at.step(goal, dot(goal, goal) > dot(at.at, at.at) ? quick : .06, dt); return at.at; };
    const double by = 2 * std::atan2(length({turn.x, turn.y, turn.z}), turn.w);
    const Vec lean = ease(lean_, unit({turn.x, turn.y, turn.z}, kUp) * by);
    for (int i = 0; i < 2; ++i) push[i] = ease(press_[i], push[i]);
    if (length(lean) < 1e-4 && length(push[0]) < 1e-5 && length(push[1]) < 1e-5) { scrape_ = -1; return; }
    const Placed old = p;
    const Quat q = around(unit(lean, kUp), length(lean));
    bring(old, hand, old.at[hand] + mine, q, s_, p);
    bring(old, other, (old.at[other] + push[!arm.left]) * (1 - holds) + (p.at[hand] + q * (old.at[other] - old.at[hand])) * holds, blend({}, q, holds), s_, p);
    p.grip = p.at[hand] + q * (old.grip - old.at[hand]);
    p.blade = q * old.blade;
    edge = q * edge;
    // Le bout qui racle, et sa vitesse le long du mur : deux images de suite, le même bout.
    if (!scraped.met) { scrape_ = -1; return; }
    const Shaft all = shaft(p, edge, arm);
    double least = .06;
    int which = -1;
    for (int i = 0; i < all.count; ++i) for (int j = 0; j < 2; ++j) if (const double d = dot(all.end[i][j] - scraped.at, scraped.out); d < least) { least = d; which = i * 2 + j; }
    if (which >= 0) {
        const Vec at = all.end[which / 2][which % 2] - scraped.out * least, where = s.at * .01 + facing * at;
        show_.rub = {true, at, scraped.out, which == scrape_ && dt > 1e-6 ? std::min(length(where - scraped_), 60 * dt) / dt : 0};
        scraped_ = where;
    }
    scrape_ = which;
}

// Ni les bras ni l'arme ne traversent celui qui les porte. Un poignet trop près du corps s'en écarte, douze centimètres au plus ; puis
// la main tourne de ce qu'il faut à l'arme, quinze degrés au plus, et l'autre main suit le manche.
void Performer::clear(const Build& build, const Scene& s, const Look& look, const Arm& arm, Placed& p, Vec& edge) {
    constexpr double kTurn = 15 * kRad, kAway = .12, kSlack = .01, kWrist = .035;
    const double dt = clamp(s.dt, 0, .1);
    const Joint hand = arm.left ? HandL : HandR, other = arm.left ? HandR : HandL;
    const Placed old = p;
    const Vec sharp = edge;
    const Bulk body = bulk(build, p, arm);
    Vec away[2];
    for (Joint end : {HandR, HandL}) {
        const Vec elbow = old.at[end - 1], wrist = old.at[end], fingers = unit(wrist - elbow, kUp) * (.06 * build.scale);
        Vec& move = away[end == HandL];
        for (int i = 0; i < 3; ++i) {
            double worst = -kSlack * .5;
            Vec push;
            for (int v = 0; v < 7; ++v) {       // jambes, ventre, poitrine, tête
                const body::Near n = body::nearest(elbow + (wrist + move - elbow) * .3, wrist + move + fingers, body.part[v].a, body.part[v].b);
                const double deep = body.part[v].radius + kWrist * build.scale - n.distance;
                if (deep > worst) { worst = deep; push = unit(n.on - n.at, flat(wrist - old.at[PelvisJ])); }
            }
            const Vec low = wrist + move + (fingers.z < 0 ? fingers : Vec{});
            if (const double deep = bed(low) + kWrist * build.scale - low.z; s.grounded && deep > worst) { worst = deep; push = kUp; }
            if (worst <= -kSlack * .5) break;
            move = body::limit(move + push * (worst + kSlack * .5), kAway);
        }
        away_[end == HandL].step(move, .003, dt);
        move = away_[end == HandL].at;
    }

    const bool armed = !weapon_.empty() && arm.tip.z > 0;
    // L'autre main tient-elle le manche ? Elle reste dessus, et ce qui la repousse repousse aussi l'arme.
    const double holds = armed ? hold(old, other, build.scale) : 0;
    Vec& carried = away[arm.left];
    carried = body::limit(carried + away[!arm.left] * holds, kAway);
    const auto bend = [&](const Vec& by) {
        const Quat q = around(unit(by, kUp), length(by));
        p.grip = old.at[hand] + carried + q * (old.grip - old.at[hand]);
        p.blade = q * old.blade;
        edge = q * sharp;
        return q;
    };
    Vec by;
    bend(by);
    // Le sol sous les deux bouts de l'arme : elle s'y arrête au lieu d'y entrer. De la main à chaque bout, le sol est pris droit.
    const Vec heart = flat(old.at[hand]), line = unit(flat(old.blade), flat(old.forearm));
    double reach[2]{}, rise[2]{};
    const auto ground = [&](const Vec& v) {
        const double along = dot(flat(v) - heart, line);
        const int side = along < 0;
        if (reach[side] < .05) return bed(v);
        const double part = std::fabs(along) / reach[side];
        return part < 1 ? mix(bed(heart), rise[side], part) : rise[side] + std::max(bed(v) - bed(heart + (flat(v) - heart) * (1 / part)), (rise[side] - bed(heart)) * (part - 1));
    };
    // Ce qu'il faut tourner (vers le haut pour la pointe) et lever pour que les deux côtés de la main sortent du sol, sans rien de plus. Une
    // arme presque droite se lève d'abord, et se couche du reste.
    const auto dig = [&](double& turn, double& lift) {
        const Shaft all = shaft(p, edge, arm);
        const Vec held = old.at[hand] + carried;
        struct End { double angle, length, height; bool back; } ends[6];
        int count = 0;
        double worst = -1e9, steep = 0;
        for (int i = 0; i < all.count; ++i) for (const Vec& end : all.end[i]) {
            const Vec r = end - held;
            const bool back = dot(r, p.blade) < 0;
            const double a = dot(r, line) * (back ? -1 : 1), far = std::hypot(a, r.z), in = ground(end) - end.z;
            if (far < .05) continue;
            ends[count++] = {std::atan2(r.z, a), far, r.z + in, back};
            if (in > worst) { worst = in; steep = std::fabs(r.z) / far; }
        }
        turn = lift = 0;
        if (worst <= 0) return worst;
        const auto room = [&](double up, double& least, double& most) {
            least = -body::kPi; most = body::kPi;
            for (int i = 0; i < count; ++i) {
                const double need = std::asin(clamp((ends[i].height - up) / ends[i].length, -1, 1)) - ends[i].angle;
                if (ends[i].back) most = std::min(most, -need); else least = std::max(least, need);
            }
            return least <= most;
        };
        double least, most, low = steep > .7 ? std::min(worst * .5, .2) : 0, high = .4;
        if (!room(low, least, most)) {
            for (int i = 0; i < 7; ++i) { const double half = .5 * (low + high); if (room(half, least, most)) high = half; else low = half; }
            room(low = high, least, most);
        }
        lift = low;
        turn = least <= most ? clamp(0, least, most) : .5 * (least + most);
        return worst;
    };
    const auto sound = [&](bool again) {
        Vec end[2] = {heart, heart};
        double wide[2]{};
        const Shaft all = shaft(p, edge, arm);
        for (int i = 0; i < all.count; ++i) for (const Vec& v : all.end[i])
            if (const double along = dot(flat(v) - heart, line); std::fabs(along) > wide[along < 0]) { wide[along < 0] = std::fabs(along); end[along < 0] = v; }
        for (int i = 0; i < 2; ++i) {
            if (again && wide[i] < reach[i] + .2) continue;
            reach[i] = wide[i];
            rise[i] = bed(end[i]);
            // Trop haute pour toucher même la plus raide des pentes : aucun rayon.
            const bool near = reach[i] > .05 && end[i].z < rise[i] + .25 + reach[i] * .9;
            if (near) {
                // Un fer large passe au-dessus de deux marches à la fois : l'autre bord compte autant que la pointe.
                Vec edges[2] = {end[i], end[i]};
                double wider = .1;
                for (int k = 0; k < all.count; ++k) for (const Vec& v : all.end[k])
                    if (const double gap = length(flat(v - end[i])); gap > wider && dot(flat(v) - heart, line) * (i ? -1 : 1) > reach[i] - .35) { wider = gap; edges[1] = v; }
                double top = -1e9;
                for (int k = 0; k < 1 + (wider > .1); ++k) {
                    const Vec w = s.at + around(kUp, s.yaw) * (edges[k] * 100);
                    const body::Ground g = look({{w.x, w.y, std::max(w.z + 5, s.at.z + 190)}, w - Vec{0, 0, 30}});  // plus bas qu'un plafond
                    top = std::max(top, g.hit && body::sane(g.point) ? (g.point.z - s.at.z) * .01 : std::min(rise[i], edges[k].z - .3));
                }
                rise[i] = top;
            }
            if (again) continue;
            if (near) under_[i].step(rise[i], rise[i] < under_[i].at ? .03 : .004, dt); else under_[i] = {rise[i], 0};
            rise[i] = under_[i].at;
        }
    };
    double buried = -1;
    if (armed && s.feet && look) {
        sound(false);
        double turn, lift;
        buried = dig(turn, lift);
    }
    const double turn_most = kTurn + clamp(buried / .9, 0, 1) * 90 * kRad + std::min(length(lean_.at), 60 * kRad);
    const double lift_most = kAway + clamp(buried, 0, .25);
    const auto unearth = [&](double spare) {
        double turn, lift;
        if (buried < 0 || dig(turn, lift) <= spare) return false;
        by = body::limit(by + body::cross(line, kUp) * turn, turn_most);
        carried = body::limit(carried + kUp * lift, lift_most);
        bend(by);
        return true;
    };
    // Un pas : hors du sol, puis hors du corps. Faux quand il n'y a plus rien à faire.
    const auto part = [&] {
        const bool dug = unearth(0);
        Vec push, at;
        const double deep = inside(body, shaft(p, edge, arm), &push, &at) + kSlack;
        if (deep <= 0) return dug;
        const Vec axis = body::cross(at - old.at[hand] - carried, push);
        const double lever = length(axis);
        const Vec turned = lever < .03 ? by : body::limit(by + axis * (std::min(deep / lever, .5) / lever), turn_most);
        // Ce que la main ne peut pas donner en tournant, elle le donne en reculant.
        const double left = clamp(deep - length(turned - by) * lever, 0, .03);
        carried = body::limit(carried + push * left, lift_most);
        by = turned;
        bend(by);
        return true;
    };
    for (int i = 0; i < 6 && armed && part(); ++i) if (i == 0 && buried > 0) sound(true);  // couchée, elle va plus loin que le sol qu'on avait regardé
    shift_.step(carried, .006, dt);
    aside_.step(by, .004, dt);
    carried = shift_.at;
    by = aside_.at;
    // Ce que l'arme a encore dans le sol parce qu'elle a tourné trop vite se rattrape tout de suite.
    bend(by);
    for (int i = 0; i < 3 && unearth(.01); ++i) {}
    const auto above = [&](Vec v) { if (s.grounded) v.z = std::max(v.z, bed(v) + kWrist * build.scale); return v; };
    const Vec wrist = above(old.at[hand] + carried);
    carried = wrist - old.at[hand];
    const bool still = length(by) < 1e-5;
    const auto elbows = [&] { if (s.grounded) for (Joint end : {HandR, HandL}) free_joint(p, end - 2, [&](const Vec& v) { return bed(v); }, .045 * build.scale, bend_[end == HandL ? 3 : 2], dt); };
    if (still && length(away[0]) < 1e-6 && length(away[1]) < 1e-6) { p = old; edge = sharp; return elbows(); }
    const Quat q = bend(still ? Vec{} : by);
    bring(old, hand, wrist, q, s_, p);
    const Vec alone = old.at[other] + away[!arm.left], along = wrist + q * (old.at[other] - old.at[hand]);
    bring(old, other, above(alone * (1 - holds) + along * holds), blend({}, q, holds), s_, p);
    elbows();
    // Le poignet n'a pas pu aller tout à fait là où on l'envoyait : l'arme reste dans la main.
    p.grip += p.at[hand] - wrist;
}

// Le poids, le coup reçu et les pieds : ce que le sol et l'élan changent à la pose.
// La pente sous le corps. Un corps étendu se couche dessus ; celui qui frappe vise plus haut en montée, plus bas en descente.
void Performer::lie(const Scene& s, const Look& look, double scale, bool ready, bool first, Placed& p) {
    const double dt = clamp(s.dt, 0, .1), goal = act_ == Act::Dodge ? 1 - ramp(.8, .95, p.at[PelvisJ].z / scale) : ramp(.44, .24, p.at[PelvisJ].z / scale);
    if (first) lying_ = {goal, 0};
    lying_.step(goal, .02, dt);
    const double flatness = lying_.at < .001 ? 0 : clamp(lying_.at, 0, 1), halflife = act_ == Act::Dodge ? .02 : .05;
    const Quat turned = around(kUp, s.yaw);
    double ahead = 0, aside = 0, raise = 0;
    const bool low = flatness > 0 || act_ == Act::Dead || act_ == Act::Thrown || act_ == Act::Rise || act_ == Act::Dodge;
    if (s.feet && look && (ready || low)) {
        const Vec middle = flat(p.at[PelvisJ]) * flatness;
        const auto height = [&](const Vec& v, bool& hit) {
            const Vec w = s.at + turned * (v * 100);
            const body::Ground g = look({w + Vec{0, 0, 100}, w - Vec{0, 0, 100}});
            hit = g.hit && body::sane(g.point);
            return hit ? clamp((g.point.z - s.at.z) * .01, -1, 1) : 0;
        };
        // Un mur ou le vide d'un côté : la pente se lit de l'autre.
        const auto slope = [&](const Vec& way, double far, double& mean) {
            bool one, two;
            double a = height(middle + way * far, one), b = height(middle - way * far, two);
            if (!one) a = -b;
            if (!two) b = -a;
            mean = .5 * (a + b);
            return clamp(.5 * (a - b) / far, -.9, .9);
        };
        double along = 0, across = 0;
        ahead = slope({1, 0, 0}, mix(1.1, .7, flatness), along);
        if (low) {
            aside = slope({0, 1, 0}, .3, across);
            bool hit;
            raise = std::max({0., along, across, height(middle, hit)}) * flatness;  // le nez d'une marche, sous le dos
        }
    }
    for (auto& way : {std::make_pair(&rise_, ahead), std::make_pair(&bank_, aside), std::make_pair(&raise_, raise)}) if (first) *way.first = {way.second, 0}; else way.first->step(way.second, halflife, dt);
    // Ni le bassin, ni le dos, ni la tête sous le sol, même quand un coup part d'un corps encore à terre.
    const auto clear = [&] {
        double lift = 0;
        for (Joint i : {PelvisJ, Spine1, Spine2, Spine3, Neck, Head}) lift = std::max(lift, bed(p.at[i]) + .07 * scale - p.at[i].z);
        if (lift <= 0) return;
        for (Vec& v : p.at) v.z += lift;
        p.grip.z += lift;
    };
    if (flatness <= 0) return clear();
    const Vec middle = flat(p.at[PelvisJ]);
    const Quat q = part(body::between(kUp, unit({-rise_.at, -bank_.at, 1}, kUp), {1, 0, 0}), flatness);
    const auto lay = [&](const Vec& v) { return middle + q * (v - middle) + Vec{0, 0, (bed(middle)) * flatness}; };
    for (Vec& v : p.at) v = lay(v);
    p.grip = lay(p.grip);
    for (Quat& t : p.turn) t = q * t;
    p.blade = q * p.blade;
    p.forearm = q * p.forearm;
    clear();
}

void Performer::stand(const Build& build, const Scene& s, const Look& look, double yaw, const Arm& arm, Placed& p) {
    const double dt = clamp(s.dt, 0, .1);
    const bool rolls = act_ == Act::Dodge || act_ == Act::Thrown || act_ == Act::Dead || (act_ == Act::Rise && clock_ < kKnee);
    steady_.step(rolls || s.lunging ? 0 : 1, .05, dt);
    const double steady = clamp(steady_.at, 0, 1);
    // Un élan dans un escalier va trop vite pour que le corps traîne derrière sa capsule.
    const double lift = std::max(lift_.step(dt, s.grounded, s.at, s.floor), mix(-5, -s_.step, steady * steady));
    const body::Heft heft = weight_.step(dt, s.grounded, s.velocity, s.yaw);
    const body::Jolt jolt = flinch_.step(dt, s.yaw, gesture_ ? 1 : 0);

    // Le corps penche autour de ses pieds ; le dos prend le coup, réparti sur trois vertèbres.
    const Placed old = p;
    const Quat lean = part(quat(heft.lean), steady), back = quat(jolt.back);
    const Vec push = Vec{jolt.hips.x, jolt.hips.y, jolt.hips.z + heft.dip} * (.01 * steady);
    p.at[PelvisJ] = lean * p.at[PelvisJ] + push;
    p.turn[PelvisJ] = lean * p.turn[PelvisJ];
    // En garde ou en frappant sur une pente, les bras suivent le sol ; le dos les y aide et la tête les suit à demi.
    const double aim = clamp(std::atan(rise_.at), -.4, .7) * aim_.at;  // plus bas, les bras entreraient dans les cuisses
    for (int i = Spine1; i < kJoints; ++i) {
        if (leg(i)) continue;
        const double share = i == Spine1 ? .15 : i == Spine2 ? .3 : i == Spine3 ? .45 : i <= Head ? .5 : 1;
        p.turn[i] = around({0, 1, 0}, -aim * share) * lean * part(back, i == Spine1 ? .33 : i == Spine2 ? .67 : 1) * p.turn[i];
    }

    const Quat turned = around(kUp, s.yaw);
    const Vec low{s.at.x, s.at.y, s.at.z + lift};
    const double went = length(flat(low - low_));
    if (s.grounded && went > .2 * dt * 100 && went < 100) grade_.step(clamp((low.z - low_.z) / went, -1, 1), .07, dt);
    else grade_.step(0, .1, dt);
    low_ = low;
    const auto world = [&](const Vec& v) { return low + turned * (v * 100); };
    const auto local = [&](const Vec& v) { return -turned * (v - low) * .01; };
    const Joint thigh[2] = {ThighR, ThighL};
    Vec hip[2];
    for (int i = 0; i < 2; ++i) hip[i] = p.at[PelvisJ] + p.turn[PelvisJ] * (-old.turn[PelvisJ] * (old.at[thigh[i]] - old.at[PelvisJ]));

    body::Stance stance;
    const bool feet = s.feet && look;
    if (feet) {
        body::Pace pace;
        pace.dt = dt;
        pace.grounded = s.grounded;
        pace.dashing = rolls || s.lunging;
        pace.at = low;
        pace.velocity = s.velocity;
        pace.lift = lift;
        pace.yaw = yaw;
        pace.sole = build.at[FootJR].z * 100;
        for (int i = 0; i < 2; ++i) {
            pace.foot[i].hip = world(hip[i]);
            pace.foot[i].ankle = world(old.at[thigh[i] + 2]);
            pace.foot[i].length = (length(build.at[thigh[i] + 1] - build.at[thigh[i]]) + length(build.at[thigh[i] + 2] - build.at[thigh[i] + 1])) * 100;
        }
        for (int i = 0; i < 2; ++i) {
            const body::Footing::Probe probe = footing_.probe(i, pace);
            if (!probe.under.idle()) pace.foot[i].ground = look(probe.under);
            if (!probe.ahead.idle()) pace.foot[i].ahead = look(probe.ahead);
            if (!probe.front.idle()) pace.foot[i].front = look(probe.front);
        }
        stance = footing_.step(pace);
        // La pointe est devant la cheville : le sol peut y être plus haut, au pied d'une pente ou d'une marche, ou quand elle pique vers lui.
        for (int i = 0; i < 2; ++i) {
            const int f = thigh[i] + 2, b = f + 1;
            const Vec tip = stance.foot[i].ankle + stance.foot[i].tilt * (turned * (old.turn[f] * ((build.at[b] - build.at[f]) * 100))), sole{0, 0, build.at[b].z * 100};
            double need = 0;
            if (s.grounded && !pace.dashing) {
                const body::Ground under = look({tip + Vec{0, 0, 30}, tip - sole});
                if (under.hit && body::sane(under.point)) need = clamp(under.point.z + sole.z - tip.z, 0, 20);
            }
            toe_[i].step(need, need > toe_[i].at ? .015 : .05, dt);
            stance.foot[i].ankle.z += std::max(toe_[i].at, 0.);
        }
    }
    else { footing_.reset(); toe_[0] = toe_[1] = {}; }

    stance.hips *= steady;                  // une roulade a déjà le bassin au sol
    p.at[PelvisJ].z += stance.hips * .01;
    for (int i = 0; i < 2; ++i) {
        const int a = thigh[i], k = a + 1, f = a + 2, b = a + 3;
        const Vec from = hip[i] + Vec{0, 0, stance.hips * .01}, ankle = feet ? local(stance.foot[i].ankle) : old.at[f], goal{ankle.x, ankle.y, rolls ? std::max(ankle.z, bed(ankle) + .05 * build.scale) : ankle.z};
        const body::Leg pose{from * 100, (from + old.at[k] - old.at[a]) * 100, (from + old.at[f] - old.at[a]) * 100};
        const body::Reach r = reach(pose, goal * 100, pole(pose, old.turn[f] * Vec{1, 0, 0}), s_);
        const Quat tilt = feet ? -turned * stance.foot[i].tilt * turned : Quat{};
        p.at[a] = from;
        p.at[k] = r.knee * .01;
        p.at[f] = r.ankle * .01;
        p.turn[a] = r.thigh * p.turn[a];
        p.turn[k] = r.calf * p.turn[k];
        p.turn[f] = tilt * p.turn[f];
        p.turn[b] = tilt * p.turn[b];
        p.at[b] = p.at[f] + p.turn[f] * (build.at[b] - build.at[f]);
        show_.down[i] = feet ? stance.foot[i].planted : gait_.down(i);
    }
    const auto floor = [&](const Vec& v) { return bed(v) - lift * .01; };
    if (s.grounded || rolls) for (int i = 0; i < 2; ++i) free_joint(p, thigh[i], floor, .055 * build.scale, bend_[i], dt);
    rebuild(build, old, arm, p);
    const Vec up{0, 0, lift * .01};
    for (Vec& v : p.at) v += up;
    p.grip += up;
}

}  // namespace gesture
}  // namespace aelyra
