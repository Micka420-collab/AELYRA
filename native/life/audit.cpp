#include "audit.h"

#include <algorithm>
#include <map>

#include "../world/dmath.h"

namespace aelyra::life {

namespace {

std::string clock_text(Ms t) {
    char b[32];
    const Ms c = clock_of(t);
    std::snprintf(b, sizeof b, "%02d:%02d:%03d", int(c / kHour), int(c % kHour / kMinute), int(c % kMinute));
    return b;
}

}  // namespace

Audit audit(Town& town, int64_t number, Ms step) {
    Audit a;
    const Day& d = town.day(number);
    const Trades& tb = town.trades();
    const Ms start = day_start(number), end = day_start(number + 1);
    const auto fault = [&](const std::string& what, int p, Ms t) { if (a.faults.size() < 40) a.faults.push_back(town.plan.id + " " + clock_text(t) + " " + tb.trades[size_t(d.people[size_t(p)].trade)].id + " " + std::to_string(p) + " : " + what); };
    bool alarmed = false;
    for (auto& f : town.facts()) alarmed = alarmed || (f.what == What::Alarm && f.from < end && f.until > start);
    if (d.stranded) a.faults.push_back(town.plan.id + " : " + std::to_string(d.stranded) + " habitants restent dehors à l'aube");
    if (d.hurried && !alarmed) a.faults.push_back(town.plan.id + " : " + std::to_string(d.hurried) + " habitants courent pour rentrer sans qu'une alerte l'explique");

    struct Stand { Ms from, until; int32_t who; };
    std::map<std::pair<int32_t, int32_t>, std::vector<Stand>> stands;
    for (size_t p = 0; p < d.people.size(); ++p) {
        const Person& me = d.people[p];
        const int first = d.first[p], last = d.first[p + 1];
        if (me.twin >= 0) { if (first != last) fault("suit quelqu'un et a pourtant ses propres étapes", int(p), start); continue; }
        if (first == last) { fault("n'a pas de journée", int(p), start); continue; }
        if (d.legs[size_t(first)].from != start) fault("sa journée ne commence pas à l'aube", int(p), d.legs[size_t(first)].from);
        if (d.legs[size_t(last) - 1].until != end) fault("sa journée ne finit pas à l'aube", int(p), d.legs[size_t(last) - 1].until);
        for (int i = first; i < last; ++i) {
            const Leg& l = d.legs[size_t(i)];
            ++a.legs;
            if (l.until <= l.from) fault("une étape sans durée", int(p), l.from);
            if (i > first && d.legs[size_t(i) - 1].until != l.from) fault("un trou entre deux étapes", int(p), l.from);
            a.acts[l.act] += (l.until - l.from) / 1000;
            if (l.flags & kWalk) { ++a.walks; a.metres += l.length / 1000; }
            else if (!(l.flags & (kInside | kGone | kPass))) {
                // Dans une ronde, la même place compte deux fois : au bord en attendant, et sur le cercle.
                const bool rim = l.spot >= 0 && town.plan.spots[size_t(l.spot)].kind == Kind::Ring && !(l.flags & kRing) && town.plan.spots[size_t(l.spot)].slots[size_t(l.slot)].role == Role::Any;
                if (rim) continue;
                stands[{l.spot, l.slot}].push_back({l.from, l.until, int32_t(p)});
                if (l.side >= 0) stands[{l.spot, l.side}].push_back({l.from, l.until, int32_t(p)});
            }
        }
        // À l'aube, chacun est chez soi, à son poste de nuit, ou hors de la ville.
        for (int i : {first, last - 1}) {
            const Leg& l = d.legs[size_t(i)];
            const bool night = tb.trades[size_t(me.trade)].night && tb.trades[size_t(me.trade)].keep && me.post_slot >= 0;
            const bool night_leaves = i == first && (l.flags & kWalk);   // il se met en route à l'instant même
            const Spot& home = town.plan.spots[size_t(night ? me.post : me.home)];
            bool fine = (l.flags & kGone) || (night ? l.spot == me.post && l.slot == me.post_slot : (l.flags & kInside) && l.spot == me.home);
            if (night_leaves) { fine = false; for (auto& s : home.slots) fine = fine || (s.p.x == l.at.x && s.p.y == l.at.y); }
            if (!fine) fault("n'est pas à sa place à l'aube", int(p), i == first ? start : end - 1);
        }
    }
    for (auto& s : stands) {
        std::sort(s.second.begin(), s.second.end(), [](const Stand& x, const Stand& y) { return x.from < y.from; });
        for (size_t i = 1; i < s.second.size(); ++i) if (s.second[i].from < s.second[i - 1].until) fault("partage une place avec l'habitant " + std::to_string(s.second[i - 1].who) + " à " + town.plan.spots[size_t(s.first.first)].id, s.second[i].who, s.second[i].from);
    }

    // Images : pas de saut, pas de course folle, personne sous la pluie pour le plaisir, rue vide pendant l'alerte.
    std::vector<State> now, before;
    int64_t seen = 0, close = 0, count[24] = {}, out[24] = {};
    std::vector<int> crossed;
    for (Ms t = start; t < end; t += step) {
        town.snapshot(t, now);
        const Fact* alarm = town.active(What::Alarm, t);
        const Fact* rain = town.active(What::Rain, t);
        const int h = hour_of(t);
        for (size_t p = 0; p < now.size(); ++p) {
            const State& s = now[p];
            const bool hidden = s.flags & (kInside | kGone);
            const Trade& job = tb.trades[size_t(d.people[p].trade)];
            if (!job.animal) { ++count[h]; out[h] += !hidden; }
            if (!hidden && !before.empty() && !(before[p].flags & kGone) && !(now[p].flags & kGone)) {
                const double v = world::hypot2(s.x - before[p].x, s.y - before[p].y);
                a.jump = std::max(a.jump, v);
                if (v > (d.people[p].twin >= 0 ? 5.4 : 4.2) * double(step) / 1000 + 0.3) fault("saute de " + std::to_string(v) + " m", int(p), t);
                a.fastest = std::max(a.fastest, s.speed);
            }
            if (hidden) continue;
            ++seen;
            if (alarm && !job.animal && !job.brave && t - alarm->from > 45000 && s.why != Why::Alarm) fault("est encore dehors pendant l'alerte", int(p), t);
            if (rain && s.why == Why::Leisure && t - rain->from > 14000 && !(s.flags & kWalk) && !town.plan.spots[size_t(s.spot)].roof && (s.act == tb.sit || s.act == tb.talk || s.act == tb.gesture("watch") || s.act == tb.gesture("chase"))) fault("flâne sous la pluie", int(p), t);
            if (t % 2000 == 0) for (size_t q = p + 1; q < now.size(); ++q) if (!(now[q].flags & (kInside | kGone)) && !job.animal && d.people[q].age != Age::Animal && world::sq(now[q].x - s.x) + world::sq(now[q].y - s.y) < 0.09) {
                ++close;
                const auto kind = [&](const State& x) { return std::string(x.flags & kWalk ? "marche" : x.flags & kPass ? "porte" : x.flags & kRing ? "ronde" : kKindNames[size_t(town.plan.spots[size_t(x.spot)].kind)]); };
                const std::string u = kind(s), v = kind(now[q]);
                ++a.where[u < v ? u + "/" + v : v + "/" + u];
            }
        }
        before = now;
    }
    a.brushing = seen ? double(close) * (2000.0 / double(step)) * 2 / double(seen) : 0;
    for (int h = 0; h < 24; ++h) a.outdoors[h] = count[h] ? double(out[h]) / double(count[h]) : 0;
    return a;
}

}  // namespace aelyra::life
