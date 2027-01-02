#include "gesture/beast.h"

#include <algorithm>
#include <cmath>

namespace aelyra {
namespace gesture {
namespace {

constexpr double kIn = .12, kOut = .2, kBreak = .15, kFall = .12;  // secondes pour entrer dans un geste, en sortir, le perdre, tomber
constexpr double kAmble = .5;       // sous cette part de la marche, elle raccourcit ses pas au lieu de les ralentir encore
constexpr double kSettle = .07;     // secondes pour changer d'allure
constexpr double kAgain = .12;      // un second coup ne relance pas un sursaut à peine commencé

double clamp(double v, double low, double high) { return std::min(high, std::max(low, v)); }
double sane(double v, double low, double high) { return std::isfinite(v) ? clamp(v, low, high) : low; }
double toward(double from, double to, double most) { return from + clamp(to - from, -most, most); }

}  // namespace

void Beast::hit(double force, bool heavy) {
    force_ = std::max(force_, sane(force, 0, 1));
    heavy_ = heavy_ || heavy;
}

// Une patte posée recule d'un pas entier à chaque tour de la phase, et de moins si la pose se mêle au repos. Le tour dure donc ce que
// met le corps à parcourir ce pas-là : la patte reste où elle est, de la marche la plus lente à une course plus vive que l'animation.
void Beast::legs(const Paces& p, const Prowl& now) {
    const double dt = now.dt, walk = p.walk * p.walk_speed, run = p.run * p.run_speed;
    const double speed = sane(now.speed, -60, 60), pivot = sane(now.turn, 0, 10), v = now.grounded ? std::max(std::abs(speed), pivot) : 0;
    const double slow = walk > 0 ? p.walk_speed : p.run_speed;
    double going = 0, running = walk > 0 ? 0 : 1;
    if (walk > 0 || run > 0) going = clamp(v / (slow * kAmble), 0, 1);
    if (walk > 0 && run > 0 && p.run_speed > p.walk_speed) running = clamp((v - p.walk_speed) / (p.run_speed - p.walk_speed), 0, 1);
    const double ease = fresh_ ? 1 : 1 - std::exp(-dt / kSettle);
    going_ += (going - going_) * ease;
    running_ += (running - running_) * ease;

    const double stride = walk + (run - walk) * running_;
    if (stride > 0 && v > 0) {
        // Au départ, la marche n'est pas encore entrée dans la pose : sans ce plancher, les pattes s'emballeraient un instant.
        phase_ += (speed < 0 && std::abs(speed) >= pivot ? -v : v) * dt / (stride * std::max(going_, std::max(.02, std::min(.35, going))));
        phase_ -= std::floor(phase_);
    }
    out_.walk = {going_ * (1 - running_), phase_ * p.walk};
    out_.run = {going_ * running_, phase_ * p.run};
    out_.idle.weight = 1 - out_.walk.weight - out_.run.weight;
    if (p.idle > 0) out_.idle.time = std::fmod(out_.idle.time + dt, p.idle);
}

void Beast::strike(const Prowl& now) {
    Layer& on = out_.swing;
    if (now.live && now.swing.length > 0 && (!swinging_ || now.serial != serial_)) {
        serial_ = now.serial;
        swing_ = now.swing;
        swinging_ = true;
        broken_ = false;
        on.time = 0;
        const double prepare = sane(now.prepare, 0, 60);
        blow_ = clamp(swing_.strike > 0 ? swing_.strike : prepare, 0, swing_.length);
        haste_ = prepare > 1e-3 ? clamp(blow_ / prepare, .05, 20) : 1;
    }
    if (!swinging_) return;
    const bool mine = now.live && now.serial == serial_;
    if (mine) {
        // L'horloge du serveur se corrige sans cesse de quelques millisecondes : le geste, lui, ne revient jamais en arrière.
        const double since = sane(now.since, 0, 3600), prepare = sane(now.prepare, 0, 60);
        const double after = since - prepare - (now.touched ? sane(now.stop, 0, .3) : 0);
        on.time = std::max(on.time, since < prepare ? blow_ * since / prepare : blow_ + std::max(0., after) * std::max(1., haste_));
    } else if (on.time < blow_) {
        broken_ = true;  // brisé avant de toucher : il s'arrête là et s'efface
    } else {
        on.time += now.dt * std::max(1., haste_);
    }
    on.time = std::min(on.time, swing_.length);
    if (broken_) {
        on.weight = toward(on.weight, 0, now.dt / kBreak);
    } else {
        // Après le coup, des pattes qui repartent valent mieux qu'une fin de geste qui glisse.
        const bool leaving = !mine && now.grounded && std::abs(sane(now.speed, -60, 60)) > .3;
        const double left = std::min(kOut, (swing_.length - blow_) / 2);
        const double most = left > 0 ? clamp((swing_.length - on.time) / left, 0, 1) : (mine ? 1 : 0);
        on.weight = std::min(most, toward(on.weight, leaving ? 0 : 1, now.dt / (leaving ? kOut : std::max(.03, std::min(kIn, blow_ / haste_ / 3)))));
    }
    if (!mine && (on.weight <= 0 || on.time >= swing_.length)) {
        swinging_ = false;
        on = {};
    }
}

const Prowling& Beast::step(const Paces& p, const Prowl& given) {
    Prowl now = given;
    now.dt = sane(now.dt, 0, .5);
    if (p.death > 0 && !now.alive) {
        // Vue pour la première fois déjà à terre : elle ne retombe pas devant nous.
        out_.death.time = fresh_ ? p.death : std::min(p.death, out_.death.time + now.dt);
        out_.death.weight = fresh_ ? 1 : toward(out_.death.weight, 1, now.dt / kFall);
        now.live = false;
        now.speed = now.turn = 0;
    } else if (out_.death.weight > 0) {
        out_.death = {};
    }
    legs(p, now);
    strike(now);

    Layer& jolt = out_.hit;
    if (jolt.weight > 0 && (jolt.time += now.dt) >= p.hit) jolt = {};
    if (force_ > 0 && p.hit > 0 && now.alive && (jolt.weight <= 0 || jolt.time > kAgain)) {
        // Par-dessus une attaque lancée, le sursaut se voit sans la rendre illisible.
        const bool busy = swinging_ && !broken_ && !heavy_;
        jolt = {(heavy_ ? 1 : .4 + .6 * force_) * (busy ? .5 : 1), 0};
    }
    force_ = 0;
    heavy_ = false;
    fresh_ = false;
    return out_;
}

}  // namespace gesture
}  // namespace aelyra
