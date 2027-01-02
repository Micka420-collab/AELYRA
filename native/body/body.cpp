#include "body/body.h"

// En calcul rapide, le compilateur suppose qu'une valeur n'est jamais NaN et retire les contrôles qui la cherchent.
#if defined(__FAST_MATH__) || defined(_M_FP_FAST)
#error "Le corps se compile en calcul flottant précis : pas de -ffast-math ni de /fp:fast"
#endif

namespace aelyra {
namespace body {
namespace {

constexpr double kStill = 20;    // en dessous, cm/s, un corps ou un pied ne marche pas
constexpr double kRiser = 3;     // un sol qui monte de plus d'un coup est une marche, cm
constexpr double kHop = 5;       // un pied qui se replace se lève d'autant, cm
constexpr double kSquat = .45;   // le bassin ne descend pas au point de plier une jambe à moins de cette part
constexpr double kToe = 16;      // de la cheville à la pointe du pied, cm
constexpr double kRush = 1500;   // vitesse de cheville la plus grande que l'on prolonge, cm/s
constexpr double kTrend = .1;    // demi-vie de la pente moyenne du chemin, s
constexpr double kBrake = .02;   // temps d'un pied pour freiner devant une contremarche, s
constexpr double kSoon = .25;    // on ne prévoit pas une pose plus de ce temps d'avance, s

double low(double a, double b) { return a < b ? a : b; }
double high(double a, double b) { return a > b ? a : b; }
double flat_length(const Vec& v) { return std::hypot(v.x, v.y); }
Vec soft(const Vec& v) { return v * (1 / std::sqrt(1 + dot(v, v))); }  // borne sans coupure : ne dépasse jamais 1

// Le plan du sol, prolongé jusqu'à cet endroit.
double plane(const Ground& g, const Vec& at) { return g.point.z - (g.normal.x * (at.x - g.point.x) + g.normal.y * (at.y - g.point.y)) / g.normal.z; }
// Presque un mur : le rayon a accroché une arête, sa normale ne dit rien de la pente.
Vec upright(const Vec& n) { const Vec u = sane(n) ? unit(n, kUp) : kUp; return u.z > .35 ? u : kUp; }
// Un sol utilisable, ou rien : un rayon parti d'avant une téléportation ne dit rien d'ici.
Ground firm(Ground g, const Vec& at, double low_z, double high_z, double most) {
    g.normal = upright(g.normal);
    g.hit = g.hit && sane(g.point) && flat_length(g.point - at) <= most;
    const double z = g.hit ? plane(g, at) : 0;
    g.hit = g.hit && z >= low_z && z <= high_z;
    return g;
}

}  // namespace

// ---------------------------------------------------------------- jambe à deux os

Vec pole(const Leg& leg, const Vec& front) {
    const Vec line = unit(leg.ankle - leg.hip, -kUp), knee = leg.knee - leg.hip, side = knee - line * dot(knee, line);
    return side + front * high(0, 3 - length(side));  // à plus de 3 cm de pli, l'animation décide seule
}

Reach reach(const Leg& leg, const Vec& goal, const Vec& side, const Settings& s) {
    Reach r;
    r.knee = leg.knee;
    r.ankle = leg.ankle;
    if (!sane(leg.hip) || !sane(leg.knee) || !sane(leg.ankle)) return r;
    const Vec to = sane(goal) ? goal : leg.ankle, thigh = leg.knee - leg.hip, calf = leg.ankle - leg.knee;
    const double a = length(thigh), b = length(calf), most = high(s.stretch * (a + b), std::fabs(a - b)), least = low(high(s.fold * (a + b), std::fabs(a - b)), most);
    r.missing = length(to - leg.ankle);
    if (a < 1e-6 || b < 1e-6) return r;
    const Vec line = unit(leg.ankle - leg.hip, unit(thigh, -kUp)), way = unit(to - leg.hip, line);
    // Le côté du genou suit la jambe quand elle pivote : il ne peut pas passer derrière elle.
    Vec bend = sane(side) ? side : thigh;
    bend = bend - line * dot(bend, line);
    if (length(bend) < 1e-6) bend = thigh - line * dot(thigh, line);
    bend = unit(bend, beside(line));
    const Vec axis = cross(line, bend), knee_side = between(line, way, axis) * bend, hinge = cross(way, knee_side);
    const double d = clamp(length(to - leg.hip), least, most), c = d > 1e-9 ? clamp((a * a + d * d - b * b) / (2 * a * d), -1, 1) : 0;
    const Vec knee = (way * c + knee_side * std::sqrt(1 - c * c)) * a, shin = unit(way * d - knee, way);
    // Chaque os : d'abord sa direction, au plus court, puis un tour sur lui-même pour que la charnière du genou reste à sa place.
    const auto turn = [&](const Vec& bone, const Vec& toward) {
        const Quat q = between(bone, toward, beside(bone));
        const Vec h = q * axis;
        return between(unit(h - toward * dot(h, toward), hinge), hinge, toward) * q;
    };
    r.thigh = turn(thigh * (1 / a), knee * (1 / a));
    r.calf = turn(calf * (1 / b), shin);
    r.knee = leg.hip + r.thigh * thigh;
    r.ankle = r.knee + r.calf * calf;
    r.missing = length(to - r.ankle);
    return r;
}

// ---------------------------------------------------------------- appuis

double Footing::height(const Floor& f, const Vec& at, double lift, const Pace& pace) const {
    if (!f.ground.hit) return pace.at.z;
    const double h = plane(f.ground, at) + pace.sole * (1 / f.ground.normal.z - 1);  // sur une pente, la cheville est à `sole` du plan, pas à la verticale
    // Le genou ne monte pas deux fois : la levée de l'animation compte dans ce qu'il faut pour passer une marche.
    return f.air ? high(h, pace.at.z) : h + high(f.over - .4 * high(lift - pace.sole, 0), 0);
}

// Le plus haut sol où ce pied peut se poser : une enjambée au-dessus du corps ou de lui-même ; plus loin devant, autant que monte
// l'escalier que le corps est déjà en train de gravir. Une caisse n'a pas cet élan.
double Footing::ceiling(const Vec& at, double base, double mine, const Pace& p) const {
    return high(base + clamp(climb_.at, 0, 1) * low(flat_length(at - p.at), 2 * s_.ahead), mine) + s_.step;
}

// Le sol que ce pied a déjà sous lui, prolongé jusque-là sans s'emballer ; sinon, celui du corps.
double Footing::own(const Foot& f, const Vec& at, double base) const {
    return f.under.hit ? clamp(plane(f.under, at), base - s_.reach - s_.step, base + s_.reach + s_.step) : base;
}

// Le pied rejoint l'écart voulu avant de toucher : plus vite quand la pose approche, sauf pour refaire un appui usé.
Spring Footing::follow(const Foot& f, double dt) const {
    Spring gap = f.gap;
    gap.step(f.goal, f.spent ? s_.foot : low(high(f.fly.left / 4, s_.foot / 2), s_.foot), dt);
    gap.at = limit(gap.at, 3 * s_.slip);
    return gap;
}

// De combien la pose s'écarte de celle de l'animation, le long du pied, pour se caler sur la contremarche.
double Footing::aside(const Foot& f, const Vec& land, const Vec& face) const {
    const double to = f.spot == Spot::Free ? 0 : dot(flat(f.edge - land), face);
    return f.spot == Spot::Free ? 0 : clamp(f.spot == Spot::Nose ? to + 1 : low(to - kToe - 1.5, 0), -2 * kToe, kToe);
}

// Le vol de ce pied à cette image, et où il finira. `probe` et `step` le calculent pareil : le rayon tombe là où la pose est attendue.
Footing::Flight Footing::flight(const Foot& f, const Vec& ankle, const Pace& p) const {
    const double dt = clamp(p.dt, 0, 1);
    if (!(dt > 0)) return f.fly;
    Flight a;
    a.local = -around(kUp, p.yaw) * flat(ankle - p.at);
    a.lift = ankle.z - p.at.z;
    // Vitesse du pied au sol, sans la part due au corps qui tourne : un appui recule à la vitesse du corps, donc ne bouge presque pas.
    a.flow = limit(around(kUp, p.yaw) * (a.local - f.fly.local) * (1 / dt) + flat(p.velocity), 2 * kRush);
    a.sink = (f.fly.lift - a.lift) / dt;
    // Un pied qui tombe se pose dans deux fois sa hauteur sur sa vitesse, et freine en chemin.
    const double tall = high(a.lift - p.sole, 0), speed = flat_length(p.velocity);
    a.left = a.sink > 0 || tall < 1 ? low(2 * tall / high(a.sink, kStill), kSoon) : kSoon;
    a.plan = (speed < kStill ? Vec{} : flat(p.velocity) * (lead_ / speed)) + limit(a.flow * (.45 * a.left), s_.ahead);
    return a;
}

Footing::Probe Footing::probe(int side, const Pace& p) const {
    const Foot& f = foot_[side & 1];
    const Tread& t = p.foot[side & 1];
    const Vec& ankle = t.ankle;
    if (!sane(ankle) || !sane(t.hip) || !sane(p.at) || !sane(p.lift) || !sane(p.yaw) || !sane(p.velocity) || !sane(p.sole)) return {{ankle, ankle}, {ankle, ankle}, {ankle, ankle}};
    const bool held = !fresh_ && f.planted;
    const Vec here = held ? f.hold : fresh_ ? ankle : ankle + follow(f, clamp(p.dt, 0, 1)).at, face = around(kUp, p.yaw) * Vec{1, 0, 0};
    const double base = p.at.z - p.lift, mine = fresh_ ? base : own(f, here, base), bottom = low(base, mine) - s_.reach;
    const auto down = [&](const Vec& at) { return Ray{{at.x, at.y, ceiling(at, base, mine, p)}, {at.x, at.y, bottom}}; };
    if (held) return {down(here), {here, here}, {here, here}};
    const Flight fly = fresh_ ? Flight() : flight(f, ankle, p);
    const Vec land = ankle + fly.plan;
    // À hauteur de semelle, ou du sol à venir s'il est plus bas, depuis ce qui est le plus en arrière : le pied ou la hanche.
    const double sole = fresh_ ? base : fly.left < kSoon ? low(f.out.z - p.sole, f.aim) : f.out.z - p.sole;
    const double back = high(low(0, low(dot(flat(t.hip - land), face), fresh_ ? 0 : dot(flat(f.out - land), face))), -2 * s_.reach);
    const Vec level{land.x, land.y, sole + 2};
    return {down(here), down(land + face * (fresh_ ? 0 : aside(f, land, face))), {level + face * back, level + face * (high(dot(flat(here - land), face), 0) + kToe + .5)}};
}

Stance Footing::step(const Pace& p) {
    Stance o;
    bool sound = sane(p.dt) && sane(p.at) && sane(p.velocity) && sane(p.yaw) && sane(p.lift) && p.sole >= 0 && p.sole < 100;
    for (const Tread& t : p.foot) sound = sound && sane(t.hip) && sane(t.ankle) && t.length >= 0 && t.length < 1000;
    if (!sound) {
        reset();
        for (int i = 0; i < 2; ++i) if (sane(p.foot[i].ankle)) o.foot[i].ankle = p.foot[i].ankle;
        return o;
    }
    const double dt = clamp(p.dt, 0, 1), speed = flat_length(p.velocity), twist = s_.twist * kRad;
    const bool on = p.grounded && !p.dashing, still = speed < kStill;
    const bool fresh = fresh_ || length(p.at - at_) > s_.teleport + length(p.velocity) * dt;
    if (fresh) weight_ = {on ? 1. : 0., 0};
    if (fresh || still || !on) lead_ = 0;
    weight_.step(on, s_.leave, dt);
    const double w = clamp(weight_.at, 0, 1), base = p.at.z - p.lift;
    // Pente moyenne que gravit le corps, marches comprises.
    if (fresh || !on) climb_ = {};
    else if (!still) climb_.step(clamp((base - base_) / high(speed * dt, 1e-3), -99, 99), kTrend, dt);
    const Quat turn = around(kUp, p.yaw);
    const Vec face = turn * Vec{1, 0, 0}, way = still ? Vec{} : flat(p.velocity) * (1 / speed);

    for (int i = 0; i < 2; ++i) {
        Foot& f = foot_[i];
        const Tread& t = p.foot[i];
        const double lift = t.ankle.z - p.at.z;
        Vec rush;
        if (fresh) {
            f = Foot();
            f.fly.local = -turn * flat(t.ankle - p.at);
            f.fly.lift = lift;
            f.normal.at = kUp;
            f.out = t.ankle;
            f.edge = t.ankle - face * 1e4;
        } else if (dt > 0) {
            f.fly = flight(f, t.ankle, p);
            rush = limit(flat(t.ankle - f.ankle) * (1 / dt), kRush);
            f.rise.step(0, f.rise.at < 0 && !f.planted ? .6 * s_.foot : s_.foot, dt);
            f.turn.step(0, s_.foot, dt);
            f.gap = follow(f, dt);
        }
        if (fresh || dt > 0) f.ankle = t.ankle;
        // Une animation qui joue de 0,6 à 1,6 fois l'allure du corps laisse à l'appui 0,67 fois sa vitesse vers l'arrière, 0,38 vers l'avant.
        const double flow = length(f.fly.flow) / (dot(f.fly.flow, way) > 0 ? .65 : 1);
        const bool near = lift < p.sole + s_.low, touch = near && flow < .7 * speed + kStill;
        if (touch && !still) {
            f.slide += dot(f.fly.flow, way) * dt;
            f.span += dt;
        } else {
            if (f.span > .08) lead_ = clamp(f.slide / 2, -s_.slip, s_.slip);
            f.slide = f.span = 0;
            f.spent = false;
        }

        Vec want = f.planted ? f.hold : t.ankle + f.gap.at;
        const double mine = own(f, want, base), bottom = low(base, mine) - s_.reach;
        Floor next;
        next.air = !on;
        next.ground = firm(t.ground, want, bottom, ceiling(want, base, mine, p), s_.reach);
        if (f.planted) {
            const double away = flat_length(f.hold - t.ankle - face * f.shift), turned = std::fabs(wrap(f.yaw - p.yaw));
            const bool lifted = lift > p.sole + s_.high || flow > .85 * speed + 2 * kStill;
            const bool gone = t.length >= 1 && flat_length(f.hold - t.hip) > .8 * s_.stretch * t.length;  // la jambe ne l'atteint plus
            const bool strained = away > (still ? s_.slip / 2 : s_.slip) || turned > twist;
            // Sur place, un pied à la fois, sauf s'il n'en peut plus.
            const bool free = !still || foot_[1 - i].planted || away > 1.5 * s_.slip || turned > 2 * twist;
            if (!on || !next.ground.hit || lifted || gone || (strained && free)) {
                f.planted = false;
                f.spot = Spot::Free;
                f.edge = f.hold - face * 1e4;
                f.spent = !still && touch;
                f.shift = 0;
                f.gap = {limit(flat(f.hold - t.ankle), 3 * s_.slip), -rush};  // il part de l'arrêt, là où il est
                f.goal = way * lead_;
                f.turn = {wrap(f.yaw - p.yaw), 0};
                f.rise.at += f.heel;
                want = t.ankle + f.gap.at;
            }
        }

        Vec at = want;
        bool stuck = false;
        // Il s'arrête là, à portée de laisse de l'animation.
        const auto halt = [&](const Vec& there) {
            const Vec pull = limit(flat(there - t.ankle), 3 * s_.slip);
            at = {t.ankle.x + pull.x, t.ankle.y + pull.y, there.z};
            f.gap = {pull, dt > 0 ? limit(flat(at - f.out) * (1 / dt), kRush) - rush : Vec{}};
            stuck = true;
        };
        if (!f.planted && on) {
            const Vec land = t.ankle + f.fly.plan;
            const Vec place_at = land + face * aside(f, land, face);
            const Ground ahead = firm(t.ahead, place_at, bottom, ceiling(place_at, base, mine, p), s_.reach);
            const bool wall = t.front.hit && sane(t.front.point) && std::fabs(unit(t.front.normal, kUp).z) < .35;
            const double edge = wall ? dot(flat(t.front.point - land), face) : 0;
            // La pose se décale devant une contremarche, au plus court : juste derrière son nez, ou assez en arrière pour la pointe.
            // Sans contremarche en vue, le pied est au-dessus de la dernière. Un sol refusé : on essaie le nez, et s'il l'est aussi, c'est un mur.
            const bool was = f.spot == Spot::Nose;
            const double nose = dot(flat(f.edge - land), face), next_up = wall ? edge : nose;
            if (f.fly.left >= kSoon) f.spot = Spot::Free;
            else if (f.spot == Spot::Nose) f.spot = nose > .7 * kToe || nose < -2 * kToe ? Spot::Free : wall && !ahead.hit && std::fabs(edge - nose) < 2 ? Spot::Wall : Spot::Nose;
            else if (f.spot != Spot::Wall || !wall) {
                if (next_up <= 0 || next_up > kToe + .5) f.spot = wall && !ahead.hit ? Spot::Nose : Spot::Free;
                else f.spot = next_up < (f.spot == Spot::Short ? .2 : .45) * kToe && (!wall || f.fly.left >= .05) ? Spot::Nose : Spot::Short;
            }
            if (wall && (f.spot != Spot::Nose || f.shift <= 0)) f.edge = t.front.point;
            f.shift = aside(f, land, face);
            if (next.ground.hit) {
                // Sans réponse devant (trop haut, le vide, ou un nez que le rayon n'a pas encore visé), on garde la hauteur déjà visée.
                const bool told = ahead.hit && (was || f.spot != Spot::Nose);
                const Vec spot = told ? ahead.point : land;
                const double goal = told ? spot.z : fresh || !f.floor.ground.hit ? plane(next.ground, spot) : plane(f.floor.ground, spot) + f.floor.over;
                next.over = clamp(goal - plane(next.ground, spot), 0, 2 * s_.step);
                f.aim = plane(next.ground, spot) + next.over;
            }
            // Trop bas pour passer, le pied ralentit devant et monte : il ne parcourt à chaque instant qu'une part de ce qui le sépare du mur.
            if (wall && !fresh) {
                const Vec in = -unit(flat(t.front.normal), {});
                const double room = high(dot(t.front.point - f.out, in) - kToe * high(dot(face, in), 0), 0), step = dot(want - f.out, in), past = step - room * (1 - std::exp(-dt / kBrake));
                if (step > 0 && past > 0) halt(want - in * past);
            }
        }
        if (fresh) f.floor = next;
        const auto place = [&] { return clamp(f.rise.at + height(f.floor, at, lift, p) + f.floor.hop - height(next, at, lift, p) - next.hop, -s_.reach - s_.step, s_.reach + s_.step); };
        // Un pied qui se replace alors que l'animation le garde au sol fait un petit pas au lieu de glisser.
        next.hop = on && !f.planted && near && (f.spent || (touch && length(f.gap.at - f.goal) > s_.settle) || std::fabs(f.turn.at) > twist / 3) ? kHop : 0;
        double rise = place(), z = height(next, at, lift, p) + next.hop + rise + lift;
        Ground under = stuck ? f.under : next.ground;
        if (on && !fresh && !f.planted && !stuck && under.hit && f.under.hit && plane(under, at) - plane(f.under, at) > kRiser && z < plane(under, at) + p.sole - .5) {
            halt(f.out);
            under = f.under;
            rise = place();
            z = height(next, at, lift, p) + next.hop + rise + lift;
        }
        if (!f.planted && !fresh && on && touch && !f.spent && under.hit && next.over < kRiser && f.fly.sink < .2 * speed + kStill && length(f.gap.at - f.goal) < s_.settle && std::fabs(f.turn.at) < twist / 3) {
            f.planted = true;
            f.hold = at;
            f.yaw = p.yaw + f.turn.at;
            f.gap = Spring();
            f.turn = Spring1();
            next.over = next.hop = 0;
            next.ground = under;
            rise = place();
            z = height(next, at, lift, p) + rise + lift;
        }
        f.rise.at = rise;
        f.floor = next;
        f.under = under;
        if (on && under.hit) {
            const double least = plane(under, at) + p.sole / under.normal.z;
            if (z < least) { f.rise.at += least - z; z = least; }
        }
        if (!f.planted) f.goal = on ? way * lead_ + face * f.shift : Vec{};

        Vec n = under.hit ? under.normal : kUp;
        if (n.z < std::cos(s_.tilt * kRad)) n = unit(flat(n), {}) * std::sin(s_.tilt * kRad) + kUp * std::cos(s_.tilt * kRad);
        f.normal.step(n, s_.foot, fresh ? 1 : dt);
        n = unit(kUp + (f.normal.at - kUp) * w, kUp);
        Plant& foot = o.foot[i];
        foot.ankle = f.out = {at.x, at.y, z};
        foot.tilt = between(kUp, n, {1, 0, 0}) * around(kUp, f.planted ? wrap(f.yaw - p.yaw) : f.turn.at);
        foot.weight = w;
        foot.planted = f.planted;
    }

    // Le bassin ne descend que de ce qu'il faut pour que chaque jambe atteigne son but, et jamais au point d'en replier une tout entière.
    // Le pied resté derrière aide d'abord, en levant le talon ; un pied en l'air loin de sa pose ne demande rien.
    double want = 0, must = 0, ease = -s_.drop, bottom = -s_.drop;
    for (int i = 0; on && i < 2; ++i) {
        const Tread& t = p.foot[i];
        if (t.length < 1) continue;
        const Vec to = flat(o.foot[i].ankle - t.hip);
        const double high_up = o.foot[i].ankle.z - t.hip.z, shown = length(t.hip - t.ankle), heel = s_.heel * clamp(-dot(to, p.velocity) / high(speed, kStill) / 20, 0, 1);
        const double most = s_.stretch * t.length, away = low(length(to), .8 * most);
        // Hauteur du bassin où la jambe a cette longueur.
        const auto at = [&](double span) { return high_up + std::sqrt(high(span * span - away * away, 0)); };
        if (foot_[i].planted || foot_[i].fly.left < kSoon) {
            want = low(want, heel + at(high(s_.ease * t.length, low(most, shown))));
            must = low(must, heel + at(most));
        }
        ease = high(ease, at(low(kSquat * t.length, shown)));
        bottom = high(bottom, at(s_.fold * t.length));
    }
    want = low(high(want, ease), 0);
    must = low(high(must, ease), 0);
    if (fresh) hips_ = {want, 0};
    const double before = hips_.at, rush = s_.climb * dt;
    hips_.step(want, s_.pelvis, dt);
    hips_.at = clamp(clamp(low(hips_.at, must * w), low(bottom, 0), 0), before - rush, before + rush);
    o.hips = hips_.at;
    // Ce qui manque encore à la jambe en appui, le talon le prend : la cheville monte à l'aplomb, la pointe reste au sol. Une fois le
    // pied en l'air, le talon retombe ; la jambe tire derrière elle un pied en retard, qui continue de là où elle l'a mis.
    for (int i = 0; i < 2; ++i) {
        const Tread& t = p.foot[i];
        Foot& f = foot_[i];
        Plant& foot = o.foot[i];
        const Vec hip = t.hip + kUp * o.hips, from = flat(foot.ankle - hip);
        const double most = s_.stretch * t.length;
        const bool leg = on && t.length >= 1 && length(t.hip - t.ankle) < 1.5 * t.length, behind = dot(from, way) < 0;
        // Hauteur où la jambe tendue atteint cet endroit.
        const auto hang = [&](const Vec& at) { const double away = low(flat_length(at - hip), .8 * most); return hip.z - std::sqrt(most * most - away * away); };
        if (f.planted) {
            // Derrière le corps, il ne retombe pas à l'instant où le bassin peut enfin descendre : il le suit.
            f.heel = leg ? clamp(high(hang(foot.ankle) - foot.ankle.z, behind ? f.heel * std::exp2(-dt / (2 * s_.pelvis)) : 0), 0, s_.reach) : 0;
            foot.ankle.z += f.heel;
        } else {
            f.heel *= std::exp2(-dt / s_.foot);
            if (leg && length(foot.ankle - hip) > most) {
                // Faute de rayon pour dire ce qui se dresse devant, droit vers le haut dans une montée.
                const bool open = t.front.hit || t.ahead.hit || climb_.at < .1;
                const Vec out = foot.ankle - hip;
                // Sur un sol uni, tout à plat : un pied qui part ne fait pas de bosse. Ailleurs, droit vers la hanche.
                const double even = f.under.hit && !t.front.hit ? clamp(1 - high(std::fabs(climb_.at) * 20, std::fabs(f.under.point.z - base) / kRiser), 0, 1) : 0;
                const Vec along = flat(limit(out, most) - out), level = limit(flat(out), std::sqrt(high(most * most - out.z * out.z, 0))) - flat(out);
                const Vec pull = !behind ? limit(level * even, s_.slip / 4) : open ? limit(along + (level - along) * even, s_.slip) : Vec{};
                const double up = clamp(hang(foot.ankle + pull) - foot.ankle.z, 0, s_.reach);
                foot.ankle += pull + kUp * up;
                if (behind) {
                    f.out = foot.ankle;
                    f.gap.at = limit(f.gap.at + pull, 3 * s_.slip);
                    f.rise.at = low(f.rise.at + up, s_.reach);
                }
            }
        }
        if (f.heel > 0) foot.tilt = around(turn * Vec{0, 1, 0}, std::asin(low(f.heel / kToe, .9))) * foot.tilt;
    }
    at_ = p.at;
    base_ = base;
    fresh_ = false;
    return o;
}

// ---------------------------------------------------------------- marches

double Lift::step(double dt, bool grounded, const Vec& at, const Vec& normal) {
    if (!sane(at)) { reset(); return 0; }
    rise_.step(0, s_.lift, dt);
    rise_.at = clamp(rise_.at, -s_.step, s_.step);
    const Vec n = upright(normal), move = at - at_;
    if (grounded && grounded_) {
        // Ce que la pente explique n'est pas une marche, que l'on entre dessus ou qu'on la quitte.
        const double a = -dot(flat(normal_), move) / normal_.z, b = -dot(flat(n), move) / n.z, jump = move.z - clamp(move.z, low(a, b), high(a, b));
        if (flat_length(move) > s_.teleport || std::fabs(jump) > 2 * s_.step) rise_ = Spring1();
        else rise_.at = clamp(rise_.at - jump, -s_.step, s_.step);
    } else if (length(move) > 4 * s_.teleport) {
        rise_ = Spring1();
    }
    at_ = at;
    normal_ = n;
    grounded_ = grounded;
    return rise_.at;
}

// ---------------------------------------------------------------- poids

Heft Weight::step(double dt, bool grounded, const Vec& velocity, double yaw) {
    if (!sane(velocity) || !sane(yaw)) { reset(); return {}; }
    if (fresh_) flow_ = {flat(velocity), {}};
    fresh_ = false;
    flow_.step(flat(velocity), s_.weight, dt);           // le ressort suit la vitesse : sa propre vitesse est l'accélération, sans à-coup
    if (!grounded) {
        fall_ = high(-velocity.z, 0);
    } else if (fall_ > 0) {
        dip_.kick(-Spring1::impulse(s_.dip * clamp((fall_ - s_.dip_from) / (s_.dip_at - s_.dip_from), 0, 1), s_.weight));
        fall_ = 0;
    }
    dip_.step(0, s_.weight, dt);
    const Vec pull = soft(around(kUp, -yaw) * flow_.speed * (1 / s_.lean_at)) * (s_.lean * kRad);
    return {{pull.y, -pull.x, 0}, clamp(dip_.at, -s_.dip, 0)};
}

// ---------------------------------------------------------------- coups reçus

void Flinch::hit(const Vec& way, double force) {
    if (!sane(way)) return;
    push_.kick(Spring::impulse(unit(way, -kUp) * clamp(force, 0, 1), s_.blow));
    push_.speed = limit(push_.speed, Spring1::impulse(3, s_.blow));
}

Jolt Flinch::step(double dt, double yaw, double busy) {
    push_.step({}, s_.blow, dt);
    busy_.step(clamp(busy, 0, 1), s_.blow, dt);
    const Vec b = soft(around(kUp, sane(yaw) ? -yaw : 0) * push_.at) * (1 - (1 - s_.busy) * clamp(busy_.at, 0, 1));
    const double back = s_.flinch * kRad;
    return {{b.y * back, -b.x * back, .6 * b.y * back}, b * s_.recoil};
}

// ---------------------------------------------------------------- hanches

Swing Turn::step(double dt, const Vec& velocity) {
    const double speed = sane(velocity) ? flat_length(velocity) : 0, most = s_.hips * kRad;
    moving_ = speed > (moving_ ? kStill / 2 : kStill);
    const double way = moving_ ? std::atan2(velocity.y, velocity.x) : 0;
    // À l'arrêt, le sens tient tant que les hanches reviennent : l'animation ne se retourne pas sous un corps qui freine.
    backward_ = moving_ ? std::fabs(way) > (backward_ ? s_.back - 15 : s_.back) * kRad : backward_ && std::fabs(hips_.at) > 5 * kRad;
    hips_.step(clamp(backward_ ? wrap(way - kPi) : way, -most, most) * clamp(speed / (3 * kStill), 0, 1), s_.turn, dt);
    return {hips_.at, -hips_.at, backward_};
}

// ---------------------------------------------------------------- ce qui traverse

Near nearest(const Vec& p, const Vec& q, const Vec& a, const Vec& b) {
    const Vec u = q - p, v = b - a, w = p - a;
    const double uu = dot(u, u), vv = dot(v, v), uv = dot(u, v), uw = dot(u, w), vw = dot(v, w), area = uu * vv - uv * uv;
    double s = uu > 1e-12 && area > 1e-9 * uu * vv ? clamp((uv * vw - uw * vv) / area, 0, 1) : 0;  // parallèles : n'importe lequel convient
    const double t = vv > 1e-12 ? clamp((uv * s + vw) / vv, 0, 1) : 0;
    s = uu > 1e-12 ? clamp((uv * t - uw) / uu, 0, 1) : 0;
    const Vec on = p + u * s, at = a + v * t;
    return {length(on - at), on, at};
}

double depth(const Vec& point, const Volume& v) {
    if (!v.box) return v.radius - nearest(point, point, v.a, v.b).distance;
    const Vec p = -v.turn * (point - v.a), q{std::fabs(p.x) - v.half.x, std::fabs(p.y) - v.half.y, std::fabs(p.z) - v.half.z};
    const double most = high(q.x, high(q.y, q.z));
    return most <= 0 ? -most : -length({high(q.x, 0), high(q.y, 0), high(q.z, 0)});
}

double depth(const Vec& p, const Vec& q, const Volume& v) {
    if (!v.box) return v.radius - nearest(p, q, v.a, v.b).distance;
    // La profondeur dans un volume convexe n'a qu'un sommet le long d'une droite : on resserre autour.
    double a = 0, b = 1;
    for (int i = 0; i < 48; ++i) {
        const double c = a + (b - a) / 3, d = b - (b - a) / 3;
        if (depth(p + (q - p) * c, v) < depth(p + (q - p) * d, v)) a = c;
        else b = d;
    }
    return depth(p + (q - p) * ((a + b) / 2), v);
}

Vec out(const Vec& point, const Volume& v, double margin) {
    if (depth(point, v) <= -margin) return point;
    if (!v.box) {
        const Vec on = nearest(point, point, v.a, v.b).at;
        return on + unit(point - on, beside(v.b - v.a)) * (v.radius + margin);
    }
    const Vec p = -v.turn * (point - v.a), q{std::fabs(p.x) - v.half.x, std::fabs(p.y) - v.half.y, std::fabs(p.z) - v.half.z};
    const Vec side{p.x < 0 ? -1. : 1., p.y < 0 ? -1. : 1., p.z < 0 ? -1. : 1.}, past{high(q.x, 0), high(q.y, 0), high(q.z, 0)};
    Vec r = p;
    if (length(past) > 1e-9) {                    // dehors, mais trop près
        const Vec away = past * (margin / length(past) - 1);
        r += {side.x * away.x, side.y * away.y, side.z * away.z};
    } else if (q.x >= q.y && q.x >= q.z) {
        r.x = side.x * (v.half.x + margin);
    } else if (q.y >= q.z) {
        r.y = side.y * (v.half.y + margin);
    } else {
        r.z = side.z * (v.half.z + margin);
    }
    return v.a + v.turn * r;
}

}  // namespace body
}  // namespace aelyra
