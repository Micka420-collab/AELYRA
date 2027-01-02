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
    const bool dashes = s.lunging && !lunging_, casts = s.cast && s.live && s.serial != serial_;
    lunging_ = s.lunging;
    const bool heavy = heavy_, light = light_, parry = parry_;
    heavy_ = light_ = parry_ = false;
    if (s.serial != serial_ && (casts || !s.cast)) serial_ = s.serial;

    // Ce qui s'impose au corps, du plus fort au plus faible.
    if (!s.alive) { if (act_ != Act::Dead) { const Gesture* g = book.find("mort"); start(Act::Dead, g ? g : book.find("projete"), .12); } return; }
    if (s.thrown) { if (act_ != Act::Thrown) start(Act::Thrown, book.find("projete"), .06); return; }
    if (act_ == Act::Thrown && gesture_ && clock_ < gesture_->end && !casts && !dashes) return;  // il se relève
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
    const bool whole = act_ == Act::Dodge || act_ == Act::Thrown || act_ == Act::Dead;  // le geste a tout le corps, jambes comprises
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
        const double free = whole ? (act_ == Act::Dodge && !s.lunging ? ramp(.25, .6, t) : 0) : s.lunging ? 0 : spins;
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
    if (under) {
        const double up = ease(over_, gesture_ ? 1 : ready, gesture_ ? .03 : .08), low = ease(legs_, gesture_ && !s.lunging && !whole ? 1 - moving : whole || (gesture_ && s.lunging) ? 1 : 0, .035);
        p = layer(build, *under, p, arm, up, low);
    }
    show_.act = act_;
    show_.gesture = gesture_;
    show_.hips = hips;
    show_.backward = swing.backward;
    stand(build, s, look, s.yaw + (moving > .5 ? swing.hips : 0), arm, p);
    // La main qui tient l'arme serre ; l'autre, selon sa prise, la corde qu'elle tire, ou ses poings levés quand il n'y a pas d'arme.
    const double loose = std::max({.2, clamp(pose[Grip][0], 0, 1), ready * (arm.left ? .75 : weapon.empty() ? 1. : 0.)});
    show_.fist[arm.left] = weapon.empty() ? loose : 1;
    show_.fist[!arm.left] = loose;
    show_.edge = player_.edge(p);
    clear(build, arm, dt, p, show_.edge);
    show_.body = p;
    return show_;
}

// Ni les bras ni l'arme ne traversent celui qui les porte. Un poignet trop près du corps s'en écarte, douze centimètres au plus ; puis
// la main tourne de ce qu'il faut à l'arme, quinze degrés au plus, et l'autre main suit le manche.
void Performer::clear(const Build& build, const Arm& arm, double dt, Placed& p, Vec& edge) {
    constexpr double kTurn = 15 * kRad, kAway = .12, kSlack = .01, kWrist = .035;
    const Joint hand = arm.left ? HandL : HandR, other = arm.left ? HandR : HandL;
    const Placed old = p;
    const Vec sharp = edge;
    const Bulk body = bulk(build, p, arm);
    // Un bras dont le poignet est poussé, le coude où il était.
    const auto reached = [&](Joint end, const Vec& goal, const Quat& turn) {
        const Joint top = Joint(end - 2), mid = Joint(end - 1);
        const body::Leg pose{old.at[top] * 100, old.at[mid] * 100, old.at[end] * 100};
        const body::Reach r = reach(pose, goal * 100, pole(pose, Vec{0, 0, -1}), s_);
        p.at[mid] = r.knee * .01;
        p.at[end] = r.ankle * .01;
        p.turn[top] = r.thigh * old.turn[top];
        p.turn[mid] = r.calf * old.turn[mid];
        p.turn[end] = turn * old.turn[end];
    };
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
            if (worst <= -kSlack * .5) break;
            move = body::limit(move + push * (worst + kSlack * .5), kAway);
        }
        away_[end == HandL].step(move, .006, dt);
        move = away_[end == HandL].at;
    }

    const bool armed = !weapon_.empty() && arm.tip.z > 0;
    // L'autre main tient-elle le manche ? Elle reste dessus, et ce qui la repousse repousse aussi l'arme.
    const Vec apart = old.at[other] - old.grip;
    const double off = length(apart - old.blade * dot(apart, old.blade)), holds = armed ? 1 - ramp(.12 * build.scale, .2 * build.scale, off) : 0;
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
    for (int i = 0; i < 5 && armed; ++i) {
        Vec push, at;
        const double deep = inside(body, shaft(p, edge, arm), &push, &at) + kSlack;
        if (deep <= 0) break;
        const Vec axis = body::cross(at - old.at[hand] - carried, push);
        const double turn = length(axis);
        const Vec turned = turn < .03 ? by : body::limit(by + axis * (std::min(deep / turn, .2) / turn), kTurn);
        // Ce que la main ne peut pas donner en tournant, elle le donne en reculant.
        const double left = clamp(deep - length(turned - by) * turn, 0, .03);
        carried = body::limit(carried + push * left, kAway);
        by = turned;
        bend(by);
    }
    shift_.step(carried, .006, dt);
    carried = shift_.at;
    const Vec wrist = old.at[hand] + carried;
    aside_.step(by, .004, dt);
    const bool still = length(aside_.at) < 1e-5;
    if (still && length(away[0]) < 1e-6 && length(away[1]) < 1e-6) { p = old; edge = sharp; return; }
    const Quat q = bend(still ? Vec{} : aside_.at);
    reached(hand, wrist, q);
    const Vec alone = old.at[other] + away[!arm.left], along = wrist + q * (old.at[other] - old.at[hand]);
    reached(other, alone * (1 - holds) + along * holds, blend({}, q, holds));
    // Le poignet n'a pas pu aller tout à fait là où on l'envoyait : l'arme reste dans la main.
    p.grip += p.at[hand] - wrist;
}

// Le poids, le coup reçu et les pieds : ce que le sol et l'élan changent à la pose.
void Performer::stand(const Build& build, const Scene& s, const Look& look, double yaw, const Arm& arm, Placed& p) {
    const double dt = clamp(s.dt, 0, .1);
    const bool rolls = act_ == Act::Dodge || act_ == Act::Thrown || act_ == Act::Dead;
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
    for (int i = Spine1; i < kJoints; ++i) if (!leg(i)) p.turn[i] = lean * part(back, i == Spine1 ? .33 : i == Spine2 ? .67 : 1) * p.turn[i];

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
            if (s.grounded && steady > 0) {
                const body::Ground under = look({tip + Vec{0, 0, 30}, tip - sole});
                if (under.hit && body::sane(under.point)) need = clamp(under.point.z + sole.z - tip.z, 0, 20) * steady;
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
        const Vec from = hip[i] + Vec{0, 0, stance.hips * .01}, goal = feet ? local(stance.foot[i].ankle) : old.at[f];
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
    rebuild(build, old, arm, p);
    const Vec up{0, 0, lift * .01};
    for (Vec& v : p.at) v += up;
    p.grip += up;
}

}  // namespace gesture
}  // namespace aelyra
