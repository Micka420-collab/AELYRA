#include "ronde.h"

#include "fields.h"
#include "text.h"

#include <algorithm>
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

bool read(const Fields& f, const Json& j, const char* key, double lo, double hi, Loop& out) {
    const Json& a = j[key];
    if (a.kind != Json::Array || a.items.size() < 8 || a.items.size() > 360) return f.refuse(std::string(key) + " : de 8 à 360 valeurs sont attendues");
    for (auto& v : a.items) { double x; if (!f.value(v, key, lo, hi, x)) return false; out.c.push_back(x); }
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
    const Json &clock = j["clock"], &map = j["map"], &rules = j["rules"], &pier = j["pier"], &boats = j["ferries"], &r = j["ring"];
    const Fields f{"ronde.json", error};
    double lap_min, cross_min, halt_at, halt_min, start_min, every, wait, flight, quay_z;
    V2 quay;
    if (!f.only(j, {"schema_version", "status", "notes", "clock", "map", "rules", "ring", "stations", "halts", "walkers", "pier", "ferries"}) ||
        !f.only(clock, {"note", "lap_min", "crossing_min", "halt_at_min", "halt_min", "start_offset_min", "gangway_s", "gangway_warning_s", "lift_ride_s", "lift_wait_s", "cough_every_s"}) || !f.only(map, {"note", "size_m", "orea_at_m"}) ||
        !f.only(rules, {"note", "boarding_blocked_in_combat", "boarding_blocked_after_pvp_s", "damage_between_city_and_ground", "disconnected_return_aboard", "house_moves_with_city", "arch_links_two_titans", "footfall_warning_s", "footfall_deals_damage", "pvp_margin_m", "fall_rescue"}) ||
        !f.only(r, {"note", "radius_m", "half_gap_m", "ground_m"}) || !f.only(pier, {"note", "root_m", "reach_m", "width_m", "lift_x_m", "lift_y_m"}) || !f.only(j["halts"], {"note", "outer", "inner"}) ||
        !f.only(boats, {"note", "every_min", "wait_min", "flight_min", "height_m", "quay_m", "quay_z_m", "quay_step_m", "berth_m"}) || !f.list(j, "walkers", 1, 8)) return false;
    if (!f.number(clock, "lap_min", 30, 1440, lap_min) || !f.number(clock, "crossing_min", 2, 60, cross_min) || !f.number(clock, "halt_at_min", 1, 720, halt_at) ||
        !f.number(clock, "halt_min", 1, 60, halt_min) || !f.number(clock, "start_offset_min", 0, 1440, start_min) || !f.number(clock, "gangway_s", 5, 600, gangway) ||
        !f.number(clock, "gangway_warning_s", 0, 600, gangway_warning) || !f.number(clock, "lift_ride_s", 5, 300, lift_ride) || !f.number(clock, "lift_wait_s", 5, 300, lift_wait) ||
        !f.number(clock, "cough_every_s", 10, 3600, cough_every_) || !f.number(map, "size_m", 4096, 16384, size) || !f.point(map["orea_at_m"], "orea_at_m", 8064, 8064, orea) ||
        !f.number(rules, "footfall_warning_s", 0, 60, footfall_warning) || !f.number(rules, "pvp_margin_m", 0, 2000, pvp_margin) ||
        !f.number(pier, "reach_m", 40, 248, pier_reach) || !f.number(pier, "width_m", 4, 60, pier_width) || !f.number(pier, "root_m", 20, 240, pier_root) ||
        !f.number(pier, "lift_x_m", 2, 100, lift.x) || !f.number(pier, "lift_y_m", 20, 250, lift.y) ||
        !f.number(boats, "every_min", 2, 120, every) || !f.number(boats, "wait_min", 0.2, 60, wait) || !f.number(boats, "flight_min", 0.5, 60, flight) ||
        !f.number(boats, "height_m", 50, 2000, ferry_height) || !f.number(boats, "quay_z_m", -20, 500, quay_z) || !f.number(boats, "quay_step_m", 5, 200, ferry_step) ||
        !f.point(boats["quay_m"], "quay_m", 2016, 2016, quay) || !f.point(boats["berth_m"], "berth_m", 300, 300, berth) ||
        !read(f, r, "radius_m", 2000, 7800, ring.radius) || !read(f, r, "half_gap_m", 250, 1200, ring.half_gap) || !read(f, r, "ground_m", -50, 500, ring.ground)) return false;
    lap = lap_min * 60; offset_ = start_min * 60;
    ferry_every = every * 60; ferry_wait = wait * 60; ferry_flight = flight * 60;
    if (dabs(2 * (ferry_wait + ferry_flight) - ferry_every) > 1e-9) return f.refuse("un aller-retour des barques ne remplit pas « every_min »");
    ferry_quay = {orea.x + quay.x, orea.y + quay.y, quay_z};
    // Dehors, on tourne dans le sens des aiguilles d'une montre ; dedans, dans l'autre sens.
    lanes[0].build(ring, 1, 1);
    lanes[1].build(ring, -1, -1);

    const Json& stations = j["stations"];
    if (stations.items.size() != 4) { return f.refuse("il faut quatre croisements"); }
    for (int q = 0; q < 4; ++q) {
        if (!f.only(stations.items[size_t(q)], {"id", "name", "note"})) return false;
        Stop s;
        s.id = stations.items[size_t(q)]["id"].str(); s.name = stations.items[size_t(q)]["name"].str();
        s.crossing = true; s.angle = kTau * q / 4;
        V2 d;
        s.p = ring.at(s.angle, 0, &d); s.along = unit_of(d); s.z = ring.z(s.angle);
        stops.push_back(s);
    }
    // La halte tombe là où un Titan arrive après `halt_at` minutes : même vitesse avant et après.
    const double before = halt_at - cross_min, after = lap_min / 4 - halt_at - halt_min;
    if (!(before > 2 && after > 2 && cross_min * 60 > 2 * gangway + gangway_warning)) { return f.refuse("horaires impossibles"); }
    for (int l = 0; l < 2; ++l) {
        const Json& halts = j["halts"][l ? "inner" : "outer"];
        if (halts.items.size() != 4) { return f.refuse("il faut quatre haltes par piste"); }
        for (int q = 0; q < 4; ++q) {
            if (!f.only(halts.items[size_t(q)], {"id", "name", "note"})) return false;
            const double s0 = lanes[l].abscissa(lanes[l].turn() * kTau * q / 4);
            const double s1 = q == 3 ? lanes[l].length() : lanes[l].abscissa(lanes[l].turn() * kTau * (q + 1) / 4);
            Stop s;
            s.id = halts.items[size_t(q)]["id"].str(); s.name = halts.items[size_t(q)]["name"].str(); s.lane = l;
            const V3 p = lanes[l].at(mix(s0, s1, before / (before + after)), &s.along);
            s.angle = lanes[l].angle(mix(s0, s1, before / (before + after))); s.p = {p.x, p.y}; s.z = p.z;
            stops.push_back(s);
        }
    }

    for (size_t a = 0; a < stops.size(); ++a) {
        if (stops[a].id.empty()) return f.refuse("arrêt sans identifiant");
        for (size_t b = 0; b < a; ++b) if (stops[a].id == stops[b].id) return f.refuse("arrêt en double : " + stops[a].id);
    }

    for (auto& o : j["walkers"].items) {
        Walker w;
        w.id = o["id"].str(); w.city = o["city"].str(); w.zone = o["zone"].str(); w.gait = o["gait"].str(); w.name = w.zone;
        for (auto& z : zones["records"].items) if (z["id"].str() == w.zone) w.name = z["name"].str();
        const Fields g{"ronde.json : " + (w.id.empty() ? std::string("Titan sans identifiant") : w.id), error};
        if (w.id.empty() || w.city.empty() || w.zone.empty()) return g.refuse("id, city et zone sont attendus");
        if (!g.only(o, {"id", "city", "zone", "lane", "quarter", "gait", "stride_m", "jitter", "ramp_s", "meet_ramp_s", "bob_m", "roll_deg", "cough", "tracks", "hips", "deck_m", "length_m", "half_width_m", "reach_m", "broad_m", "tip_m", "note"}) || !g.flag(o, "cough", w.coughs)) return false;
        const std::string& side = o["lane"].str();
        if (side != "outer" && side != "inner") return g.refuse("piste inconnue");
        w.lane = side == "inner";
        if (!g.whole(o, "quarter", 0, 3, w.quarter) || !g.number(o, "stride_m", 40, 1000, w.stride) || !g.number(o, "jitter", 0, 0.1, w.jitter) || !g.number(o, "ramp_s", 5, 600, w.ramp) ||
            !g.number(o, "meet_ramp_s", 5, 600, w.meet_ramp) || !g.number(o, "bob_m", 0, 10, w.bob) || !g.number(o, "roll_deg", 0, 5, w.roll) || !g.number(o, "deck_m", 50, 1000, w.deck) ||
            !g.number(o, "length_m", 100, 3000, w.length) || !g.number(o, "half_width_m", 20, 400, w.half_width) || !g.pair(o, "reach_m", 20, 400, w.reach[0], w.reach[1]) || !g.number(o, "broad_m", 50, 3000, w.broad) || !g.number(o, "tip_m", 5, 400, w.tip)) return false;
        if (w.reach[0] < w.half_width || w.reach[1] < dmax(w.half_width, pier_reach)) return g.refuse("reach_m est plus étroit que la carapace ou que son ponton");
        if (w.broad >= w.length || w.tip > dmin(w.reach[0], w.reach[1])) return g.refuse("broad_m dépasse la longueur, ou tip_m la largeur");
        for (auto& v : walkers) {
            if (v.id == w.id || v.city == w.city || v.zone == w.zone) return g.refuse("Titan, ville ou zone en double");
            if (v.lane == w.lane && v.quarter == w.quarter) return g.refuse("deux Titans au même endroit à la même heure");
        }
        w.roll *= kPi / 180;
        const Json &tracks = o["tracks"], &hips = o["hips"];
        if (tracks.items.size() != 2 || hips.items.size() < 2 || hips.items.size() > 8) return g.refuse("deux files d'empreintes, et de deux à huit paires de pattes, sont attendues");
        const Lane& lane = lanes[w.lane];
        const int count = int(std::floor(lane.length() / w.stride + 0.5));  // un tour est un nombre entier de pas
        w.stride = lane.length() / count;
        for (int t = 0; t < 2; ++t) {
            Track& k = w.tracks[t];
            const Json& a = tracks.items[size_t(t)];
            if (!g.only(a, {"lateral_m", "radius_m", "depth_m", "offset", "lead", "stance", "note"}) || !g.number(a, "lateral_m", -400, 400, k.lateral) || !g.number(a, "radius_m", 5, 120, k.radius) || !g.number(a, "depth_m", 0.5, 40, k.depth) || !g.number(a, "offset", 0, 0.999, k.offset) ||
                !g.number(a, "lead", -0.5, 0.5, k.lead) || !g.number(a, "stance", 0.51, 0.94, k.stance)) return false;
            if (k.stance + 2 * w.jitter >= 0.95) return g.refuse("allure impossible");
            for (int n = 0; n < count; ++n) {
                const double wobble = 2 * unit(key(0x57E9, uint64_t(w.lane * 2 + t), w.quarter, n)) - 1;
                w.prints[t].push_back((n + k.offset + w.jitter * wobble) * w.stride);
            }
        }
        double base = 0;
        for (auto& h : hips.items) {
            Hip p;
            double strides, knee;
            if (!g.only(h, {"strides", "y_m", "z_m", "thigh_m", "shank_m", "ankle_m", "knee", "note"}) || !g.number(h, "strides", -6, 6, strides) || !g.number(h, "y_m", 1, 400, p.y) || !g.number(h, "z_m", 20, 1000, p.z) || !g.number(h, "thigh_m", 5, 600, p.thigh) ||
                !g.number(h, "shank_m", 5, 600, p.shank) || !g.number(h, "ankle_m", 1, 300, p.ankle) || !g.number(h, "knee", -1, 1, knee)) return false;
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
    if (walkers.empty()) { return f.refuse("aucun Titan"); }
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
            const double go = ease5((swing - 0.08) / 0.84), raised = 0.11 * w.stride + k.depth;
            const double up = swing < 0.6 ? smooth(0, 0.4, swing) : 1 - sq((swing - 0.6) / 0.4);
            f.sole = {mix(a.x, b.x, go), mix(a.y, b.y, go), mix(a.z, b.z, go) + raised * up};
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
    // Les quatre reviens-vite s'amarrent côte à côte au ponton de l'Embarcadère.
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

// L'écart entre les contours de deux cités, dans le plan. Zéro si elles se mordent.
static double apart(const Pose& at, const Walker& a, const Pose& to, const Walker& b) {
    V2 c[2][8];
    for (int k = 0; k < 2; ++k) {
        const Pose& p = k ? to : at;
        const Walker& w = k ? b : a;
        const V2 along = polar(p.yaw, 1), side = {-along.y, along.x};
        const double x[8] = {w.length / 2, w.broad / 2, -w.broad / 2, -w.length / 2, -w.length / 2, -w.broad / 2, w.broad / 2, w.length / 2};
        const double y[8] = {w.tip, w.reach[1], w.reach[1], w.tip, -w.tip, -w.reach[0], -w.reach[0], -w.tip};
        for (int i = 0; i < 8; ++i) c[k][i] = V2{p.p.x, p.p.y} + along * x[i] + side * y[i];
    }
    double best = 1e9;
    bool split = false;   // deux contours sans creux, s'ils sont disjoints, ont toujours un côté qui les sépare
    for (int k = 0; k < 2; ++k) for (int i = 0; i < 8; ++i) {
        const V2 from = c[k][i], edge = c[k][(i + 1) % 8] - from;
        const double inner = cross(edge, c[k][(i + 4) % 8] - from);
        bool beyond = true;
        for (const V2& q : c[1 - k]) {
            beyond = beyond && cross(edge, q - from) * inner < 0;
            best = dmin(best, seg_dist(q, from, from + edge));
        }
        split = split || beyond;
    }
    return split ? best : 0;
}

std::vector<Check> Ronde::prove() const {
    std::vector<Check> out;
    const auto say = [&](const char* id, const std::string& text, bool ok, double value) { out.push_back({id, text, ok, value}); };
    const size_t n = walkers.size();
    double seam = 0, late = 0, fast = 0, back = 0, long_leg = 0, short_leg = 1, clash = 1e9, real = 1e9, corridor = 1e9, slide = 0, outside = 0;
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
            real = dmin(real, apart(p[i], a, p[k], b));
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
    say("ronde_real_width", words("Terrasses, toits et pontons compris, il reste toujours %.0f m entre deux cités", real), real >= 25, real);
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
