#include "gesture/gait.h"

namespace aelyra {
namespace gesture {
namespace {

using body::clamp;
using body::kPi;
using body::kRad;
using body::length;

constexpr double kFront = .44, kToe = .1;   // part de l'appui devant la hanche ; la voie place l'avant-pied, devant la cheville
double mix(double a, double b, double k) { return a + (b - a) * k; }
double ramp(double a, double b, double v) { const double u = clamp((v - a) / (b - a), 0, 1); return u * u * (3 - 2 * u); }

// Un pied le long de la marche. `p` de 0 à 1 depuis la pose du talon.
struct Sole { double along, up, heel; bool down; };
Sole sole(double p, double duty, double stride, double speed, bool back) {
    const double ground = stride * duty, run = ramp(1.6, 3, speed);
    if (p < duty) {
        const double u = p / duty;
        if (back) return {ground * (kFront - u), 0, 34 * (1 - ramp(0, .5, u)), true};  // à reculons, la pointe se pose d'abord
        const double strike = -mix(16, 4, run) * (1 - ramp(0, .18, u)), push = mix(38, 62, run) * ramp(.55, 1, u) * ramp(.55, 1, u);
        return {ground * (kFront - u), 0, strike + push, true};
    }
    // En l'air : il part et revient presque à la vitesse du sol, sans heurt.
    const double u = (p - duty) / (1 - duty), air = stride * (1 - duty), u2 = u * u, u3 = u2 * u;
    const double from = ground * (kFront - 1), to = ground * kFront, pull = .6 * air;
    const double along = (2 * u3 - 3 * u2 + 1) * from + (u3 - 2 * u2 + u) * -pull + (3 * u2 - 2 * u3) * to + (u3 - u2) * -pull;
    const double high = .05 + .055 * clamp(speed - 1, 0, 7), lifted = std::sin(kPi * std::pow(u, mix(.9, .75, run)));
    const double heel = back ? 34 * ramp(0, .8, u) : u < .3 ? mix(mix(38, 62, run), mix(45, 88, run), ramp(0, .3, u)) : mix(mix(45, 88, run), -mix(16, 4, run), ramp(.3, .92, u));
    return {along, high * lifted * lifted, heel, false};
}

}  // namespace

double Gait::period(double speed) { const double v = clamp(speed, 0, 10); return mix(1.22 - .15 * v, .78 - .03 * v, ramp(1.6, 3, v)); }
double Gait::duty(double speed) { const double v = clamp(speed, 0, 10); return mix(.66 - .04 * v, .39 - .021 * v, ramp(1.6, 3, v)); }

Pose Gait::step(double dt, const Vec& velocity, const Pose& stance, double hips, double scale, double grade) {
    const Vec wanted = body::sane(velocity) ? body::flat(velocity) * (1 / scale) : Vec{};
    if (fresh_) flow_ = {wanted, {}};
    fresh_ = false;
    flow_.step(wanted, .03, clamp(dt, 0, .1));
    const double speed = length(flow_.at), walks = ramp(.05, .7, speed), run = ramp(1.6, 3, speed), fast = clamp(speed / 8, 0, 1.2);
    steep_ += (clamp(std::fabs(grade) / .55, 0, 1) - steep_) * (1 - std::exp(-clamp(dt, 0, .1) / .15));
    const double turn = period(speed) * (1 - .38 * steep_), part = duty(speed), stride = speed * turn;
    phase_ = std::fmod(phase_ + clamp(dt, 0, .1) / turn * (speed > .02 ? 1 : 0), 1);
    Pose p = stance;
    down_[0] = down_[1] = true;
    if (walks <= 0) return p;

    const Vec way = body::unit(flow_.at, {1, 0, 0});
    const bool back = way.x * std::cos(hips * kRad) + way.y * std::sin(hips * kRad) < -.2;
    const double toe = back ? .04 : kToe;
    const double wave = 2 * kPi * phase_;   // le pied droit se pose à 0, le gauche à un demi-tour
    for (int side = 0; side < 2; ++side) {
        const Sole s = sole(std::fmod(phase_ + .5 * side, 1), part, stride, speed, back);
        auto& f = p[side ? FootL : FootR];
        const double out = (side ? -1 : 1) * mix(.10, .055, run), a = hips * kRad;
        const double to[5] = {way.x * s.along - std::sin(a) * out + std::cos(a) * toe, way.y * s.along + std::cos(a) * out + std::sin(a) * toe, s.up, hips + (side ? -1 : 1) * mix(7, 3, run), s.heel};
        for (int c = 0; c < 5; ++c) f[size_t(c)] = mix(f[size_t(c)], to[c], walks);
        down_[side] = s.down;
    }
    // Le bassin passe au-dessus du pied qui porte : au plus haut à mi-appui en marchant, au plus bas en courant.
    const double over = std::cos(2 * wave - 4 * kPi * (part * .45)), bob = mix(.018, -.032, run) * over;
    const double high = mix(.925, .865, ramp(.8, 4, speed)) + bob, sway = -.022 * (1 - run) * std::cos(wave - 2 * kPi * part * .5);
    p[Pelvis][0] = mix(p[Pelvis][0], .01 + .03 * fast, walks);
    p[Pelvis][1] = mix(p[Pelvis][1], -sway, walks);
    p[Pelvis][2] = mix(p[Pelvis][2], high, walks);
    const double twist = mix(5, 9, run) * std::cos(wave);
    const double lean = mix(2, 9, fast) * (way.x > -.3 ? 1 : -.4);
    p[Hips][0] = mix(p[Hips][0], hips - twist, walks);
    p[Hips][1] = mix(p[Hips][1], lean * .5, walks);
    p[Hips][2] = mix(p[Hips][2], -mix(3, 1.5, run) * std::cos(wave - 2 * kPi * part * .5), walks);
    p[Chest][0] = mix(p[Chest][0], -hips + twist * 2 + stance[Hips][0] * .35, walks);
    p[Chest][1] = mix(p[Chest][1], lean * .8 + stance[Chest][1] * .3, walks);
    p[Chest][2] = mix(p[Chest][2], 0, walks);
    p[Gaze][1] = mix(p[Gaze][1], lean * .3, walks);
    // Les bras balancent contre les jambes ; une arme tenue à deux mains, à peine.
    const double free = 1 - .75 * clamp(stance[Grip][0], 0, 1), swing = mix(9, 34, clamp(speed / 6, 0, 1)) * free * walks;
    for (int side = 0; side < 2; ++side) {
        auto& h = p[side ? Free : Hand];
        const double out = side ? -1 : 1, ahead = (side ? 1 : -1) * std::cos(wave), bent = run * free;
        // En marchant, le bras pend et passe à côté de la cuisse ; en courant, le coude plie et le poing va de la hanche au sternum.
        h[0] += out * swing * .35 * -ahead;
        h[1] += swing * .55 * ahead + 4 * free * walks;
        const double to[3] = {out * (70 - 32 * ahead), -44 + 17 * ahead, .45 - .03 * ahead};
        for (size_t c = 0; c < 3; ++c) h[c] = mix(h[c], to[c], .85 * bent);
    }
    p[Weapon][1] += swing * .25 * -std::cos(wave);
    return p;
}

}  // namespace gesture
}  // namespace aelyra
