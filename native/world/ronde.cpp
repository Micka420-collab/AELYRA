#include "ronde.h"

#include <algorithm>
#include <cstdarg>
#include <cstdio>

#include "world.h"

namespace aelyra::world {
namespace {

double wrap_unit(double u) { return u - std::floor(u); }
double wrap_angle(double a) { return a - std::floor(a / kTau) * kTau; }
double turn_toward(double from, double to, double t) {
    double d = wrap_angle(to - from);
    if (d > kPi) d -= kTau;
    return from + d * t;
}
double ease5(double t) { t = sat(t); return t * t * t * (t * (t * 6 - 15) + 10); }
// Distance parcourue, en fraction de la durée, par un mobile qui accélère pendant `r` puis file à vitesse 1.
double ease_in(double x, double r) { if (x >= r) return x - r / 2; const double k = x / r; return r * (k * k * k - k * k * k * k / 2); }

bool read(const Json& j, const char* key, double& out, std::string& error) {
    const Json* f = j.find(key);
    if (!f || f->kind != Json::Number) { error = std::string("ronde.json : nombre attendu dans « ") + key + " »"; return false; }
    out = f->number;
    return true;
}
bool read(const Json& j, Loop& out, const char* key, std::string& error) {
    const Json& a = j[key];
    if (a.kind != Json::Array || a.items.size() < 8) { error = std::string("ronde.json : « ") + key + " » demande au moins huit valeurs"; return false; }
    for (auto& v : a.items) out.c.push_back(v.num());
    return true;
}

}  // namespace

double Loop::value(double u, double* d1, double* d2) const {
    const int n = int(c.size());
    const double f = std::floor(u);
    const double t = u - f;
    int i = int(f - std::floor(f / n) * n);
    if (i >= n) i = n - 1;
    const double a = c[size_t((i + n - 1) % n)], b = c[size_t(i)], e = c[size_t((i + 1) % n)], g = c[size_t((i + 2) % n)];
    const double q = 1 - t, t2 = t * t;
    if (d1) *d1 = (-q * q * a + (3 * t2 - 4 * t) * b + (-3 * t2 + 2 * t + 1) * e + t2 * g) / 2;
    if (d2) *d2 = q * a + (3 * t - 2) * b + (1 - 3 * t) * e + t * g;
    return (q * q * q * a + (3 * t2 * t - 6 * t2 + 4) * b + (-3 * t2 * t + 3 * t2 + 3 * t + 1) * e + t2 * t * g) / 6;
}

V2 Ring::at(double angle, double side, V2* d) const {
    const double per = double(radius.c.size()) / kTau, per_gap = double(half_gap.c.size()) / kTau;
    double r1, r2, g1;
    const double r = radius.value(angle * per, &r1, &r2), g = half_gap.value(angle * per_gap, &g1);
    r1 *= per; r2 *= per * per; g1 *= per_gap;
    const V2 e = polar(angle), f{-e.y, e.x};
    const V2 c1 = e * r1 + f * r, c2 = e * (r2 - r) + f * (2 * r1);
    const double l = len(c1);
    const V2 t = c1 * (1 / l), n{t.y, -t.x};
    if (d) {
        const V2 t1 = (c2 - t * dot(t, c2)) * (1 / l), n1{t1.y, -t1.x};
        *d = c1 + (n * g1 + n1 * g) * side;
    }
    return e * r + n * (side * g);
}
double Ring::z(double angle) const { return ground.value(angle * double(ground.c.size()) / kTau); }
double Ring::gap(double angle) const { return half_gap.value(angle * double(half_gap.c.size()) / kTau); }

double Lane::speed(double progress) const {
    V2 d;
    ring_.at(progress * turn_, side_, &d);
    return len(d);
}
double Lane::span(double a, double b) const { return (b - a) / 6 * (speed(a) + 4 * speed((a + b) / 2) + speed(b)); }

void Lane::build(const Ring& ring, int side, int turn) {
    ring_ = ring; side_ = side; turn_ = turn;
    const double h = kTau / kSamples;
    cum_.assign(kSamples + 1, 0);
    for (int i = 0; i < kSamples; ++i) cum_[size_t(i) + 1] = cum_[size_t(i)] + span(i * h, (i + 1) * h);
    length_ = cum_.back();
    progress_.assign(kSamples + 1, 0); rate_.assign(kSamples + 1, 0);
    int i = 0;
    for (int k = 0; k <= kSamples; ++k) {
        const double want = length_ * k / kSamples;
        while (i + 1 < kSamples && cum_[size_t(i) + 1] < want) ++i;
        double p = (i + (want - cum_[size_t(i)]) / (cum_[size_t(i) + 1] - cum_[size_t(i)])) * h;
        for (int n = 0; n < 3; ++n) p -= (cum_[size_t(i)] + span(i * h, p) - want) / speed(p);
        progress_[size_t(k)] = p;
        rate_[size_t(k)] = 1 / speed(p);
    }
}
double Lane::angle(double s) const {
    const double x = wrap(s) / length_ * kSamples;
    int k = int(x);
    if (k >= kSamples) k = kSamples - 1;
    const double t = x - k, ds = length_ / kSamples, t2 = t * t, t3 = t2 * t;
    const double a = progress_[size_t(k)], b = progress_[size_t(k) + 1], da = rate_[size_t(k)] * ds, db = rate_[size_t(k) + 1] * ds;
    return turn_ * (a * (2 * t3 - 3 * t2 + 1) + da * (t3 - 2 * t2 + t) + b * (3 * t2 - 2 * t3) + db * (t3 - t2));
}
V3 Lane::at(double s, V2* dir) const {
    const double a = angle(s);
    V2 d;
    const V2 p = ring_.at(a, side_, &d);
    if (dir) *dir = unit_of(d * double(turn_));
    return {p.x, p.y, ring_.z(a)};
}
double Lane::abscissa(double angle) const {
    const double p = wrap_angle(angle * turn_), h = kTau / kSamples;
    int i = int(p / h);
    if (i >= kSamples) i = kSamples - 1;
    return cum_[size_t(i)] + span(i * h, p);
}

bool Ronde::load(const Json& j, const Json& zones) {
    const Json &clock = j["clock"], &map = j["map"], &rules = j["rules"], &pier = j["pier"], &boats = j["ferries"];
    double lap_min, cross_min, halt_at, halt_min, start_min;
    if (!read(clock, "lap_min", lap_min, error) || !read(clock, "crossing_min", cross_min, error) || !read(clock, "halt_at_min", halt_at, error) ||
        !read(clock, "halt_min", halt_min, error) || !read(clock, "start_offset_min", start_min, error) || !read(clock, "gangway_s", gangway, error) ||
        !read(clock, "gangway_warning_s", gangway_warning, error) || !read(clock, "lift_ride_s", lift_ride, error) || !read(clock, "lift_wait_s", lift_wait, error) ||
        !read(clock, "cough_every_s", cough_every_, error) || !read(map, "size_m", size, error) || !read(rules, "footfall_warning_s", footfall_warning, error) ||
        !read(rules, "pvp_margin_m", pvp_margin, error) || !read(pier, "reach_m", pier_reach, error) || !read(pier, "width_m", pier_width, error) ||
        !read(pier, "root_m", pier_root, error) || !read(pier, "lift_x_m", lift.x, error) || !read(pier, "lift_y_m", lift.y, error)) return false;
    double every, wait, flight, quay_z;
    if (!read(boats, "every_min", every, error) || !read(boats, "wait_min", wait, error) || !read(boats, "flight_min", flight, error) ||
        !read(boats, "height_m", ferry_height, error) || !read(boats, "quay_z_m", quay_z, error) || !read(boats, "quay_step_m", ferry_step, error)) return false;
    lap = lap_min * 60; offset_ = start_min * 60;
    ferry_every = every * 60; ferry_wait = wait * 60; ferry_flight = flight * 60;
    if (dabs(2 * (ferry_wait + ferry_flight) - ferry_every) > 1e-9) { error = "ronde.json : un aller-retour des passeurs ne remplit pas « every_min »"; return false; }
    const Json &at = map["orea_at_m"], &quay = boats["quay_m"], &dock = boats["berth_m"];
    if (at.items.size() != 2 || quay.items.size() != 2 || dock.items.size() != 2) { error = "ronde.json : une position demande deux nombres"; return false; }
    orea = {at.items[0].num(), at.items[1].num()};
    ferry_quay = {orea.x + quay.items[0].num(), orea.y + quay.items[1].num(), quay_z};
    berth = {dock.items[0].num(), dock.items[1].num()};
    const Json& r = j["ring"];
    if (!read(r, ring.radius, "radius_m", error) || !read(r, ring.half_gap, "half_gap_m", error) || !read(r, ring.ground, "ground_m", error)) return false;
    // Dehors, on tourne dans le sens des aiguilles d'une montre ; dedans, dans l'autre sens.
    lanes[0].build(ring, 1, 1);
    lanes[1].build(ring, -1, -1);

    const Json& stations = j["stations"];
    if (stations.items.size() != 4) { error = "ronde.json : il faut quatre croisements"; return false; }
    for (int q = 0; q < 4; ++q) {
        Stop s;
        s.id = stations.items[size_t(q)]["id"].str(); s.name = stations.items[size_t(q)]["name"].str();
        s.crossing = true; s.angle = kTau * q / 4;
        V2 d;
        s.p = ring.at(s.angle, 0, &d); s.along = unit_of(d); s.z = ring.z(s.angle);
        stops.push_back(s);
    }
    // La halte tombe là où un Titan arrive après `halt_at` minutes : même vitesse avant et après.
    const double before = halt_at - cross_min, after = lap_min / 4 - halt_at - halt_min;
    if (!(before > 2 && after > 2 && cross_min * 60 > 2 * gangway + gangway_warning)) { error = "ronde.json : horaires impossibles"; return false; }
    for (int l = 0; l < 2; ++l) {
        const Json& halts = j["halts"][l ? "inner" : "outer"];
        if (halts.items.size() != 4) { error = "ronde.json : il faut quatre haltes par piste"; return false; }
        for (int q = 0; q < 4; ++q) {
            const double a = lanes[l].length() * 0, s0 = a + lanes[l].abscissa(lanes[l].turn() * kTau * q / 4);
            const double s1 = q == 3 ? lanes[l].length() : lanes[l].abscissa(lanes[l].turn() * kTau * (q + 1) / 4);
            Stop s;
            s.id = halts.items[size_t(q)]["id"].str(); s.name = halts.items[size_t(q)]["name"].str(); s.lane = l;
            const V3 p = lanes[l].at(mix(s0, s1, before / (before + after)), &s.along);
            s.angle = lanes[l].angle(mix(s0, s1, before / (before + after))); s.p = {p.x, p.y}; s.z = p.z;
            stops.push_back(s);
        }
    }

    for (auto& o : j["walkers"].items) {
        Walker w;
        w.id = o["id"].str(); w.city = o["city"].str(); w.zone = o["zone"].str(); w.gait = o["gait"].str(); w.name = w.zone;
        for (auto& z : zones["records"].items) if (z["id"].str() == w.zone) w.name = z["name"].str();
        const std::string& side = o["lane"].str();
        if (side != "outer" && side != "inner") { error = w.id + " : piste inconnue"; return false; }
        w.lane = side == "inner";
        double quarter;
        if (!read(o, "quarter", quarter, error) || !read(o, "stride_m", w.stride, error) || !read(o, "jitter", w.jitter, error) || !read(o, "ramp_s", w.ramp, error) ||
            !read(o, "meet_ramp_s", w.meet_ramp, error) || !read(o, "bob_m", w.bob, error) || !read(o, "roll_deg", w.roll, error) || !read(o, "deck_m", w.deck, error) ||
            !read(o, "length_m", w.length, error) || !read(o, "half_width_m", w.half_width, error)) { error = w.id + " : " + error; return false; }
        w.quarter = int(quarter) & 3; w.coughs = o["cough"].truthy(); w.roll *= kPi / 180;
        const Json &tracks = o["tracks"], &hips = o["hips"];
        if (tracks.items.size() != 2 || hips.items.size() < 2) { error = w.id + " : deux files d'empreintes et deux paires de pattes au moins"; return false; }
        const Lane& lane = lanes[w.lane];
        const int count = int(std::floor(lane.length() / w.stride + 0.5));  // un tour est un nombre entier de pas
        w.stride = lane.length() / count;
        for (int t = 0; t < 2; ++t) {
            Track& k = w.tracks[t];
            const Json& a = tracks.items[size_t(t)];
            if (!read(a, "lateral_m", k.lateral, error) || !read(a, "radius_m", k.radius, error) || !read(a, "depth_m", k.depth, error) || !read(a, "offset", k.offset, error) ||
                !read(a, "lead", k.lead, error) || !read(a, "stance", k.stance, error)) { error = w.id + " : " + error; return false; }
            if (!(k.offset >= 0 && k.offset < 1 && k.stance > 0.5 && k.stance + 2 * w.jitter < 0.95)) { error = w.id + " : allure impossible"; return false; }
            for (int n = 0; n < count; ++n) {
                const double wobble = 2 * unit(key(0x57E9, uint64_t(w.lane * 2 + t), w.quarter, n)) - 1;
                w.prints[t].push_back((n + k.offset + w.jitter * wobble) * w.stride);
            }
        }
        double base = 0;
        for (auto& h : hips.items) {
            Hip p;
            double strides, knee;
            if (!read(h, "strides", strides, error) || !read(h, "y_m", p.y, error) || !read(h, "z_m", p.z, error) || !read(h, "thigh_m", p.thigh, error) ||
                !read(h, "shank_m", p.shank, error) || !read(h, "ankle_m", p.ankle, error) || !read(h, "knee", knee, error)) { error = w.id + " : " + error; return false; }
            p.x = strides * w.stride; p.knee = knee < 0 ? -1 : 1;
            base = dmax(base, dabs(p.x));
            w.hips.push_back(p);
        }
        w.wheelbase = base;
        for (int i = 0; i < 8; ++i) {
            const int q = (w.quarter + i / 2) & 3;                       // rang de l'arrêt, dans le sens de cette piste
            Call c;
            c.stop = i & 1 ? 4 + w.lane * 4 + q : (w.lane ? (4 - q) & 3 : q);
            c.from = (i / 2) * lap / 4 + (i & 1 ? halt_at * 60 : 0);
            c.to = c.from + (i & 1 ? halt_min : cross_min) * 60;
            c.s = lane.abscissa(stops[size_t(c.stop)].angle);
            // Une patte encore en l'air à l'arrivée finit son pas un peu plus tôt, ou ne le commence qu'après le départ.
            for (int leg = 0; leg < w.legs(); ++leg) {
                const Track& k = w.tracks[leg & 1];
                double swing;
                const double here = c.s + w.hips[size_t(leg / 2)].x;
                const int64_t n = phase(w, leg & 1, here, swing);
                double give = 0;
                if (swing > 0) {
                    const auto& x = w.prints[leg & 1];
                    const int64_t m = int64_t(x.size());
                    const auto spot = [&](int64_t v) { const int64_t r2 = ((v % m) + m) % m; return x[size_t(r2)] + double((v - r2) / m) * lane.length(); };
                    const double a = k.stance * w.stride / 2, off = k.lead * w.stride;
                    const double back = spot(n) + off + a - 2 - here, on = spot(n + 1) + off - a + 2 - here;
                    give = -back < on ? back : on;
                }
                c.shift.push_back(give);
            }
            w.calls.push_back(std::move(c));
        }
        walkers.push_back(std::move(w));
    }
    if (walkers.empty()) { error = "ronde.json : aucun Titan"; return false; }
    return true;
}

int Ronde::find(const std::string& id) const {
    for (size_t i = 0; i < walkers.size(); ++i) if (walkers[i].id == id || walkers[i].city == id || walkers[i].zone == id) return int(i);
    return -1;
}

// Où en est-elle de son tour ? Elle accélère en douceur, file à vitesse constante, puis ralentit.
Ronde::Going Ronde::going(const Walker& w, double t) const {
    Going g;
    const int n = int(w.calls.size());
    const Lane& lane = lanes[w.lane];
    for (int i = 0; i < n; ++i) {
        const Call &c = w.calls[size_t(i)], &e = w.calls[size_t((i + 1) % n)];
        const double end = i + 1 < n ? e.from : lap + e.from;
        if (t >= end && i + 1 < n) continue;
        const double span = lane.wrap(e.s - c.s), time = end - c.to;
        const double r0 = w.ramp / time, r1 = (stops[size_t(e.stop)].crossing ? w.meet_ramp : w.ramp) / time;
        g.cruise = span / (time * (1 - r0 / 2 - r1 / 2));
        if (t < c.to) { g.s = c.s; g.call = i; g.halted = true; g.left = c.to - t; return g; }
        const double x = (t - c.to) / time;
        g.call = (i + 1) % n;
        g.left = end - t;
        if (x < 1 - r1) { g.s = c.s + g.cruise * time * ease_in(x, r0); g.speed = g.cruise * smooth(0, r0, x); }
        else { g.s = c.s + span - g.cruise * time * ease_in(1 - x, r1); g.speed = g.cruise * smooth(0, r1, 1 - x); }
        return g;
    }
    return g;
}

double Ronde::shift(const Walker& w, int leg, double t) const {
    double sum = 0;
    for (const Call& c : w.calls) {
        const double give = c.shift[size_t(leg)];
        if (give == 0) continue;
        double from = c.from, to = c.to;
        if (t - to > lap / 2) { from += lap; to += lap; }
        if (from - t > lap / 2) { from -= lap; to -= lap; }
        // Le retard se prend avant de freiner et l'avance à la fin : une patte ne recule donc jamais.
        const double in = give < 0 ? smooth(from - 120, from - 35, t) : smooth(from - 60, from, t);
        const double out = give < 0 ? smooth(to, to + 60, t) : smooth(to + 35, to + 120, t);
        sum += give * in * (1 - out);
    }
    return sum;
}
double Ronde::reach(const Walker& w, int leg, double t) const { return going(w, t).s + w.hips[size_t(leg / 2)].x + shift(w, leg, t); }

int64_t Ronde::phase(const Walker& w, int side, double at, double& swing) const {
    const Track& k = w.tracks[side];
    const auto& x = w.prints[side];
    const double a = k.stance * w.stride / 2, y = at - k.lead * w.stride + a, whole = lanes[w.lane].length();
    double turns = std::floor(y / whole);
    double local = y - turns * whole;
    int64_t i = int64_t(std::upper_bound(x.begin(), x.end(), local) - x.begin()) - 1;
    double from, next;
    if (i < 0) { i = int64_t(x.size()) - 1; turns -= 1; local += whole; }
    from = x[size_t(i)];
    next = size_t(i) + 1 < x.size() ? x[size_t(i) + 1] : x[0] + whole;
    const double held = local - from;
    swing = held <= 2 * a ? 0 : (held - 2 * a) / (next - from - 2 * a);
    return i + int64_t(turns) * int64_t(x.size());
}
V3 Ronde::print_at(const Walker& w, int side, int64_t k, double& yaw) const {
    const auto& x = w.prints[side];
    const int64_t n = int64_t(x.size());
    V2 dir;
    const V3 p = lanes[w.lane].at(x[size_t(((k % n) + n) % n)], &dir);
    yaw = datan2(dir.y, dir.x);
    const double d = w.tracks[side].lateral;
    return {p.x - dir.y * d, p.y + dir.x * d, p.z - w.tracks[side].depth};
}

Pose Ronde::pose(int walker, double server_s) const {
    const Walker& w = walkers[size_t(walker)];
    const Lane& lane = lanes[w.lane];
    const Going g = going(w, lap_time(server_s));
    Pose p;
    p.s = lane.wrap(g.s); p.speed = g.speed; p.call = g.call; p.halted = g.halted; p.left = g.left;
    const V3 a = lane.at(g.s + w.wheelbase), b = lane.at(g.s - w.wheelbase);
    const double gait = g.speed / g.cruise, step = kTau * wrap_unit(p.s / w.stride);
    p.yaw = datan2(a.y - b.y, a.x - b.x);
    p.pitch = datan2(a.z - b.z, hypot2(a.x - b.x, a.y - b.y));
    p.roll = w.roll * gait * dsin(step);
    // Le corps est droit et la piste tourne : il se place à mi-chemin entre la corde de ses pattes et la courbe.
    const V3 on = lane.at(g.s);
    p.p = {(a.x + b.x) / 4 + on.x / 2, (a.y + b.y) / 4 + on.y / 2, (a.z + b.z) / 2};
    p.p.z -= w.bob * gait * (0.5 + 0.5 * dcos(2 * step));
    p.p.z += 0.3 * (1 - gait) * dsin(kTau * wrap_unit(server_s / 11));  // à l'arrêt, elle reprend son souffle
    if (w.coughs) {
        // Une quinte par tranche de cinq minutes, jamais au même moment, jamais pendant une halte.
        const double window = std::floor(server_s / cough_every_);
        const double since = server_s - window * cough_every_ - 20 - unit(key(0xC0, uint64_t(int64_t(window)))) * (cough_every_ - 60);
        if (since > 0 && since < 6) p.cough = gait * dabs(dsin(kPi * since / 1.5)) * (1 - since / 6);
        p.p.z -= 2.4 * p.cough;
        p.pitch -= 0.004 * p.cough;
    }
    return p;
}

V3 Ronde::to_world(const Pose& p, V3 v) {
    double s, c;
    sincos(p.roll, s, c);
    const double y = v.y * c + v.z * s, z = v.z * c - v.y * s;
    sincos(p.pitch, s, c);
    const double x = v.x * c - z * s, h = v.x * s + z * c;
    sincos(p.yaw, s, c);
    return {p.p.x + x * c - y * s, p.p.y + x * s + y * c, p.p.z + h};
}
V3 Ronde::to_local(const Pose& p, V3 v) {
    const double X = v.x - p.p.x, Y = v.y - p.p.y, h = v.z - p.p.z;
    double s, c;
    sincos(p.yaw, s, c);
    const double x = X * c + Y * s, y = Y * c - X * s;
    sincos(p.pitch, s, c);
    const double fx = x * c + h * s, z = h * c - x * s;
    sincos(p.roll, s, c);
    return {fx, y * c - z * s, z * c + y * s};
}

void Ronde::feet(int walker, double server_s, std::vector<Foot>& out) const {
    const Walker& w = walkers[size_t(walker)];
    const Pose body = pose(walker, server_s);
    const double t = lap_time(server_s);
    out.clear();
    for (int leg = 0; leg < w.legs(); ++leg) {
        const int side = leg & 1;
        const Hip& h = w.hips[size_t(leg / 2)];
        const Track& k = w.tracks[side];
        Foot f;
        double swing, yaw0, yaw1 = 0;
        const int64_t n = phase(w, side, reach(w, leg, t), swing), count = int64_t(w.prints[side].size());
        const V3 a = print_at(w, side, n, yaw0);
        f.down = swing <= 0; f.swing = swing;
        f.print = int((((n + (f.down ? 0 : 1)) % count) + count) % count);
        f.sole = a; f.yaw = yaw0;
        if (!f.down) {
            const V3 b = print_at(w, side, n + 1, yaw1);
            // Elle se lève droit hors de l'empreinte, avance, puis tombe : le pas s'entend.
            const double go = ease5((swing - 0.08) / 0.84), lift = 0.11 * w.stride + k.depth;
            const double up = swing < 0.6 ? smooth(0, 0.4, swing) : 1 - sq((swing - 0.6) / 0.4);
            f.sole = {mix(a.x, b.x, go), mix(a.y, b.y, go), mix(a.z, b.z, go) + lift * up};
            f.yaw = turn_toward(yaw0, yaw1, go);
            f.pitch = -0.42 * smooth(0.02, 0.25, swing) * (1 - smooth(0.3, 0.65, swing)) + 0.18 * smooth(0.5, 0.8, swing) * (1 - smooth(0.85, 1, swing));
            // L'instant où elle se pose : la hanche avance toujours, une dichotomie suffit.
            double lo = 0, hi = 60;
            const auto landed = [&](double later) {
                double s2;
                const double u = t + later;
                const int64_t m = phase(w, side, reach(w, leg, u >= lap ? u - lap : u), s2);
                return m != n && m != n - count;  // au passage d'un tour, les numéros reculent d'un tour entier
            };
            while (hi < 3600 && !landed(hi)) { lo = hi; hi *= 2; }
            for (int i = 0; i < 24; ++i) { const double mid = (lo + hi) / 2; (landed(mid) ? hi : lo) = mid; }
            f.lands = hi;
        }
        double s, c, sp, cp;
        sincos(f.yaw, s, c); sincos(f.pitch, sp, cp);
        f.ankle = {f.sole.x - sp * h.ankle * c, f.sole.y - sp * h.ankle * s, f.sole.z + cp * h.ankle};
        f.hip = to_world(body, {h.x, side ? h.y : -h.y, h.z});
        // Deux os et un genou qui plie toujours du même côté.
        const V3 d{f.ankle.x - f.hip.x, f.ankle.y - f.hip.y, f.ankle.z - f.hip.z};
        const double l = std::sqrt(d.x * d.x + d.y * d.y + d.z * d.z), r = clamp(l, dabs(h.thigh - h.shank) + 1, h.thigh + h.shank - 0.01);
        const V3 u{d.x / l, d.y / l, d.z / l};
        double bs, bc;
        sincos(body.yaw, bs, bc);
        const V3 ahead{bc * h.knee, bs * h.knee, 0};
        const double along = ahead.x * u.x + ahead.y * u.y;
        V3 bend{ahead.x - u.x * along, ahead.y - u.y * along, -u.z * along};
        const double bl = std::sqrt(bend.x * bend.x + bend.y * bend.y + bend.z * bend.z);
        const double x = (h.thigh * h.thigh + r * r - h.shank * h.shank) / (2 * r), y = std::sqrt(dmax(0, h.thigh * h.thigh - x * x)) / (bl > 1e-9 ? bl : 1);
        f.knee = {f.hip.x + u.x * x + bend.x * y, f.hip.y + u.y * x + bend.y * y, f.hip.z + u.z * x + bend.z * y};
        out.push_back(f);
    }
}

Meeting Ronde::next_meeting(int a, int b, double server_s) const {
    Meeting best;
    if (a < 0 || b < 0 || a == b || a >= int(walkers.size()) || b >= int(walkers.size())) return best;
    const double t = lap_time(server_s), start = server_s - t;
    for (const Call& c : walkers[size_t(a)].calls) for (const Call& e : walkers[size_t(b)].calls) {
        if (c.stop != e.stop || !stops[size_t(c.stop)].crossing || c.from != e.from) continue;
        double from = start + c.from + gangway, to = start + c.to - gangway;
        if (to <= server_s) { from += lap; to += lap; }
        if (!best.ever || from < best.from) { best.ever = true; best.stop = c.stop; best.from = from; best.to = to; }
    }
    return best;
}

V3 Ronde::ferry_dock(int walker) const {
    // Les quatre passeurs s'amarrent côte à côte au ponton de l'Embarcadère.
    return {ferry_quay.x, ferry_quay.y + (walker - (double(walkers.size()) - 1) / 2) * ferry_step, ferry_quay.z};
}
Ferry Ronde::ferry(int walker, double server_s) const {
    Ferry f;
    const double shifted = server_s + ferry_every * walker / double(walkers.size());
    const double t = shifted - std::floor(shifted / ferry_every) * ferry_every;
    const V3 quay = ferry_dock(walker);
    const Pose body = pose(walker, server_s);
    const V3 city = to_world(body, {berth.x, berth.y, walkers[size_t(walker)].deck});
    const double half = ferry_wait + ferry_flight;
    const bool back = t >= half;
    const double in = back ? t - half : t;
    if (in < ferry_wait) {
        f.leg = back ? 2 : 0; f.left = ferry_wait - in;
        f.p = back ? city : quay;
        f.yaw = back ? body.yaw + kPi : kPi / 2;
        return f;
    }
    f.leg = back ? 3 : 1; f.u = (in - ferry_wait) / ferry_flight; f.left = half - in;
    const double out = back ? 1 - f.u : f.u;                          // 0 au quai, 1 à la ville
    const double x = clamp((out - 0.06) / 0.88, 0, 1), r = 0.2;       // il monte droit, file, puis descend droit
    const double go = (x < 1 - r ? ease_in(x, r) : 1 - r - ease_in(1 - x, r)) / (1 - r);
    const double climb = smooth(0, 0.3, out) * (1 - smooth(0.7, 1, out)), low = mix(quay.z, city.z, go);
    f.p = {mix(quay.x, city.x, go), mix(quay.y, city.y, go), low + (ferry_height - low) * climb};
    const double course = datan2(city.y - quay.y, city.x - quay.x) + (back ? kPi : 0);
    const double at_quay = turn_toward(kPi / 2, course, smooth(0.02, 0.14, out));
    f.yaw = turn_toward(at_quay, body.yaw + kPi, smooth(0.86, 0.98, out));
    return f;
}

std::vector<Footprint> Ronde::footprints() const {
    std::vector<Footprint> out;
    for (size_t i = 0; i < walkers.size(); ++i) for (int side = 0; side < 2; ++side) {
        const Walker& w = walkers[i];
        for (size_t k = 0; k < w.prints[side].size(); ++k) {
            Footprint f;
            const V3 p = print_at(w, side, int64_t(k), f.yaw);
            f.p = {p.x, p.y}; f.z = p.z; f.r = w.tracks[side].radius; f.depth = w.tracks[side].depth;
            f.walker = int(i); f.track = side; f.index = int(k);
            out.push_back(f);
        }
    }
    return out;
}

std::vector<Check> Ronde::prove() const {
    std::vector<Check> out;
    const auto say = [&](const char* id, const std::string& text, bool ok, double value) { out.push_back({id, text, ok, value}); };
    const size_t n = walkers.size();
    double seam = 0, late = 0, fast = 0, back = 0, long_leg = 0, short_leg = 1, clash = 1e9, corridor = 1e9, slide = 0, outside = 0;
    int airborne = 0, wrong_print = 0;
    // La ligne médiane autour de chaque croisement, tous les 10 m.
    std::vector<V2> middle;
    for (int q = 0; q < 4; ++q) for (int i = -42; i <= 42; ++i) middle.push_back(ring.at(stops[size_t(q)].angle + i * 10 / len(stops[size_t(q)].p), 0));
    const double kStep = 3;
    std::vector<std::vector<Foot>> feet_now(n), feet_was(n);
    std::vector<std::vector<double>> was(n);
    for (size_t i = 0; i < n; ++i) {
        const Pose a = pose(int(i), lap * 0.5 - 1e-6), b = pose(int(i), lap * 0.5), c = pose(int(i), 7 * lap + 1234), d = pose(int(i), 1234);
        seam = dmax(seam, dmax(dist({a.p.x, a.p.y}, {b.p.x, b.p.y}), dist({c.p.x, c.p.y}, {d.p.x, d.p.y})));
        const Pose e = pose(int(i), lap - 1e-6), f = pose(int(i), lap);
        seam = dmax(seam, dist({e.p.x, e.p.y}, {f.p.x, f.p.y}));
        for (const Call& k : walkers[i].calls) for (double t : {k.from, (k.from + k.to) / 2, k.to - 1e-6}) {
            const Pose p = pose(int(i), t - offset_ + lap);
            late = dmax(late, dabs(p.s - k.s) + (p.halted ? 0 : 1000));
        }
        for (int leg = 0; leg < walkers[i].legs(); ++leg) was[i].push_back(reach(walkers[i], leg, 0));
    }
    for (double t = 0; t < lap; t += kStep) {
        std::vector<Pose> p(n);
        const double at = t - offset_ + lap;
        for (size_t i = 0; i < n; ++i) {
            const Walker& w = walkers[i];
            p[i] = pose(int(i), at);
            fast = dmax(fast, p[i].speed);
            feet(int(i), at, feet_now[i]);
            for (int leg = 0; leg < w.legs(); ++leg) {
                const Foot& f = feet_now[i][size_t(leg)];
                const Hip& h = w.hips[size_t(leg / 2)];
                const double r = reach(w, leg, t);
                double ahead = r - was[i][size_t(leg)];
                if (ahead < -lanes[w.lane].length() / 2) ahead += lanes[w.lane].length();  // elle vient de repasser à l'est
                back = dmax(back, -ahead);
                was[i][size_t(leg)] = r;
                const double l = std::sqrt(sq(f.ankle.x - f.hip.x) + sq(f.ankle.y - f.hip.y) + sq(f.ankle.z - f.hip.z)) / (h.thigh + h.shank);
                long_leg = dmax(long_leg, l); short_leg = dmin(short_leg, l);
                if (p[i].halted && !f.down) ++airborne;
                if (!feet_was[i].empty()) {
                    const Foot& g = feet_was[i][size_t(leg)];
                    if (f.down && g.down && f.print == g.print) slide = dmax(slide, hypot2(f.sole.x - g.sole.x, f.sole.y - g.sole.y));
                    // Une patte levée se pose bien dans l'empreinte annoncée, à l'instant annoncé.
                    if (!g.down && f.down && (f.print != g.print || g.lands > kStep + 0.01)) ++wrong_print;
                    if (!g.down && !f.down && g.lands < kStep - 0.01) ++wrong_print;
                }
                outside = dmax(outside, dmax(dabs(f.sole.x), dabs(f.sole.y)) + w.tracks[leg & 1].radius);
                // Le couloir du milieu reste libre à chaque croisement : c'est là qu'on attend, sur le môle.
                for (int q = 0; q < 4; ++q) {
                    if (dist({f.sole.x, f.sole.y}, stops[size_t(q)].p) > 700) continue;
                    for (int m = q * 85; m < q * 85 + 85; ++m) corridor = dmin(corridor, dist({f.sole.x, f.sole.y}, middle[size_t(m)]) - w.tracks[leg & 1].radius);
                }
            }
            feet_was[i] = feet_now[i];
        }
        for (size_t i = 0; i < n; ++i) for (size_t k = i + 1; k < n; ++k) {
            const Walker &a = walkers[i], &b = walkers[k];
            if (dist({p[i].p.x, p[i].p.y}, {p[k].p.x, p[k].p.y}) > (a.length + b.length) / 2 + 800) continue;
            // Deux capsules dans le plan : l'écart le plus petit est à un bout de l'une d'elles.
            const V2 da = polar(p[i].yaw, a.length / 2 - a.half_width), db = polar(p[k].yaw, b.length / 2 - b.half_width);
            const V2 pa{p[i].p.x, p[i].p.y}, pb{p[k].p.x, p[k].p.y};
            const double d = dmin(dmin(seg_dist(pa - da, pb - db, pb + db), seg_dist(pa + da, pb - db, pb + db)), dmin(seg_dist(pb - db, pa - da, pa + da), seg_dist(pb + db, pa - da, pa + da)));
            clash = dmin(clash, d - a.half_width - b.half_width);
        }
    }
    // Chaque paire qui doit se croiser le fait, et les deux pontons se font face.
    int crossings = 0;
    double hand_min = 1e9, hand_max = 0, skew = 0;
    for (size_t i = 0; i < n; ++i) for (size_t k = i + 1; k < n; ++k) {
        double t = 0;
        for (Meeting m = next_meeting(int(i), int(k), t); m.ever && m.from < lap; m = next_meeting(int(i), int(k), t)) {
            ++crossings;
            const double mid = (m.from + m.to) / 2;
            const Pose a = pose(int(i), mid), b = pose(int(k), mid);
            const V3 ha = to_world(a, {0, pier_reach, walkers[i].deck}), hb = to_world(b, {0, pier_reach, walkers[k].deck});
            const double gap = hypot2(ha.x - hb.x, ha.y - hb.y);
            hand_min = dmin(hand_min, gap); hand_max = dmax(hand_max, gap);
            for (double yaw : {a.yaw, b.yaw}) skew = dmax(skew, dabs(cross(unit_of(V2{hb.x - ha.x, hb.y - ha.y}), {-dsin(yaw), dcos(yaw)})));
            t = m.to;
        }
    }
    double bend = 1e9, steep = 0, far_out = 0;
    for (const Lane& lane : lanes) for (double s = 0; s < lane.length(); s += 20) {
        V2 a, b;
        const V3 p = lane.at(s, &a), q = lane.at(s + 20, &b);
        const double turn = dabs(cross(a, b));
        if (turn > 1e-9) bend = dmin(bend, 20 / turn);
        steep = dmax(steep, dabs(q.z - p.z) / 20);
        far_out = dmax(far_out, dmax(dabs(p.x), dabs(p.y)));
    }
    char line[200];
    const auto words = [&](const char* format, auto... v) { std::snprintf(line, sizeof line, format, v...); return std::string(line); };
    say("ronde_closed", "Chaque Titan boucle son tour et repart exactement du même endroit", seam < 1e-3, seam);
    say("ronde_on_time", "Les huit arrêts de chaque Titan ont lieu à l'heure dite", late < 1e-6, late);
    say("ronde_meetings", words("%d croisements par tour ; entre deux pontons, %.0f à %.0f m", crossings, hand_min, hand_max),
        crossings == 8 && hand_min > 40 && hand_max < 130 && skew < 0.08, crossings);
    say("ronde_no_clash", words("Deux Titans ne passent jamais à moins de %.0f m l'un de l'autre", clash), clash >= 120, clash);
    say("ronde_free_middle", words("Aucun pied n'approche à moins de %.0f m du milieu d'un croisement", corridor), corridor >= 55, corridor);
    say("ronde_planted", "Pendant une halte, tous les pieds sont au sol", airborne == 0, airborne);
    say("ronde_legs", words("Aucune patte trop courte : de %.0f à %.0f %% de sa longueur", short_leg * 100, long_leg * 100), long_leg < 0.995 && short_leg > 0.45, long_leg);
    say("ronde_forward", "Aucune patte ne recule jamais", back < 1e-6, back);
    say("ronde_footfalls", "Chaque pied se pose dans l'empreinte annoncée, à l'instant annoncé, sans glisser", wrong_print == 0 && slide < 1e-6, wrong_print);
    say("ronde_catch_up", words("On peut toujours rattraper un Titan en courant : il marche à %.1f m/s au plus", fast), fast < 5, fast);
    say("ronde_curves", words("Virages doux (rayon d'au moins %.0f m) et pente de %.1f %% au plus", bend, steep * 100), bend > 1500 && steep < 0.03, bend);
    say("ronde_in_world", "Aucun pied ne sort de la carte", outside < size / 2 - 60, outside);
    return out;
}

namespace {
void put(std::string& o, const char* format, ...) __attribute__((format(printf, 2, 3)));
void put(std::string& o, const char* format, ...) {
    char line[512];
    va_list args;
    va_start(args, format);
    std::vsnprintf(line, sizeof line, format, args);
    va_end(args);
    o += line;
}
void quote(std::string& o, const std::string& s) {
    o += '"';
    for (char c : s) { if (c == '"' || c == '\\') o += '\\'; o += c; }
    o += '"';
}
}  // namespace

std::string describe(const Ronde& r) {
    std::string o = "{\n";
    put(o, "\"lap_s\":%.0f,\"size_m\":%.0f,\"orea_m\":[%.0f,%.0f],\"gangway_s\":%.0f,\"gangway_warning_s\":%.0f,\"footfall_warning_s\":%.0f,", r.lap, r.size, r.orea.x, r.orea.y, r.gangway, r.gangway_warning, r.footfall_warning);
    put(o, "\"lift_ride_s\":%.0f,\"lift_wait_s\":%.0f,\"pier\":{\"root_m\":%.0f,\"reach_m\":%.0f,\"width_m\":%.0f,\"lift\":[%.0f,%.0f]},", r.lift_ride, r.lift_wait, r.pier_root, r.pier_reach, r.pier_width, r.lift.x, r.lift.y);
    put(o, "\"ferry\":{\"every_s\":%.0f,\"wait_s\":%.0f,\"flight_s\":%.0f,\"quay\":[%.1f,%.1f,%.1f],\"step_m\":%.0f,\"berth\":[%.1f,%.1f]},\n", r.ferry_every, r.ferry_wait, r.ferry_flight, r.ferry_quay.x, r.ferry_quay.y, r.ferry_quay.z, r.ferry_step, r.berth.x, r.berth.y);
    o += "\"lanes\":[";
    for (int l = 0; l < 2; ++l) {
        put(o, "%s{\"length_m\":%.2f,\"points\":[", l ? ",\n" : "\n", r.lanes[l].length());
        const int n = 240;
        for (int i = 0; i < n; ++i) { const V3 p = r.lanes[l].at(r.lanes[l].length() * i / n); put(o, "%s[%.1f,%.1f,%.1f]", i ? "," : "", p.x, p.y, p.z); }
        o += "]}";
    }
    o += "],\n\"stops\":[";
    for (size_t i = 0; i < r.stops.size(); ++i) {
        const Stop& s = r.stops[i];
        o += i ? ",\n{\"id\":" : "\n{\"id\":"; quote(o, s.id); o += ",\"name\":"; quote(o, s.name);
        put(o, ",\"crossing\":%s,\"lane\":%d,\"p\":[%.1f,%.1f,%.1f],\"along\":[%.5f,%.5f]}", s.crossing ? "true" : "false", s.lane, s.p.x, s.p.y, s.z, s.along.x, s.along.y);
    }
    o += "],\n\"walkers\":[";
    for (size_t i = 0; i < r.walkers.size(); ++i) {
        const Walker& w = r.walkers[i];
        o += i ? ",\n{\"id\":" : "\n{\"id\":"; quote(o, w.id); o += ",\"city\":"; quote(o, w.city); o += ",\"zone\":"; quote(o, w.zone); o += ",\"name\":"; quote(o, w.name); o += ",\"gait\":"; quote(o, w.gait);
        put(o, ",\"lane\":%d,\"stride_m\":%.3f,\"deck_m\":%.1f,\"length_m\":%.0f,\"half_width_m\":%.0f,\"legs\":%d,\"calls\":[", w.lane, w.stride, w.deck, w.length, w.half_width, w.legs());
        for (size_t k = 0; k < w.calls.size(); ++k) put(o, "%s{\"stop\":%d,\"from\":%.0f,\"to\":%.0f,\"s\":%.2f}", k ? "," : "", w.calls[k].stop, w.calls[k].from, w.calls[k].to, w.calls[k].s);
        o += "]}";
    }
    o += "],\n\"meetings\":[";
    bool first = true;
    for (int a = 0; a < int(r.walkers.size()); ++a) for (int b = a + 1; b < int(r.walkers.size()); ++b) {
        double t = 0;
        for (Meeting m = r.next_meeting(a, b, t); m.ever && m.from < r.lap; m = r.next_meeting(a, b, t)) {
            put(o, "%s{\"a\":%d,\"b\":%d,\"stop\":%d,\"from\":%.0f,\"to\":%.0f}", first ? "" : ",", a, b, m.stop, m.from, m.to);
            first = false; t = m.to;
        }
    }
    o += "]\n}";
    return o;
}

}  // namespace aelyra::world
