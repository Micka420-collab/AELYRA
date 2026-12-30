#include "zone_link.h"

#include <algorithm>

#include "sha256.h"

namespace aelyra::net {

namespace {

constexpr size_t kState = 16384;         // dossier le plus gros que le contrat accepte
constexpr uint64_t kBeat = 2000, kRetry = 500;
constexpr uint64_t kDeaf = 20000;        // un fait sans réponse aussi longtemps repart, sous le même identifiant

std::string base36(uint64_t n) {
    std::string s;
    do s.insert(s.begin(), "0123456789abcdefghijklmnopqrstuvwxyz"[n % 36]); while (n /= 36);
    return s;
}

}  // namespace

ZoneLink::ZoneLink(std::string zone, uint64_t boot, std::string address, uint16_t port, uint8_t slots, std::vector<std::string> regions)
    : zone_(std::move(zone)), address_(std::move(address)), boot_(boot), port_(port), slots_(slots), regions_(std::move(regions)) {}

template <class M> void ZoneLink::send(const M& message) {
    if (phase_ != Up) return;
    std::string bytes = encode(message);
    if (!bytes.empty()) out.push_back(std::move(bytes));
}

Order& ZoneLink::order(Order::Kind kind, const std::string& who) {
    orders.emplace_back();
    orders.back().kind = kind;
    orders.back().who = who;
    return orders.back();
}

const Body* ZoneLink::find(const std::string& who) const {
    auto it = people_.find(who);
    return it == people_.end() ? nullptr : &it->second;
}

size_t ZoneLink::owed() const {
    size_t n = 0;
    for (auto& row : owed_) n += row.second.size();
    return n;
}

// ---------------------------------------------------------------- transport

void ZoneLink::connected(uint64_t now) {
    phase_ = Greeting;
    heard_at_ = now;
    cut = false;
}

void ZoneLink::disconnected(uint64_t now) {
    (void)now;
    phase_ = Down;
    cut = false;
    out.clear();
    beats_.clear();
    sent_.clear();
    for (auto& row : owed_) for (auto& f : row.second) f.sent = false, f.again_at = 0;
}

struct ZoneLink::Ear {
    ZoneLink& link;
    uint64_t now;
    template <class M> void operator()(const M& m) { link.on(now, m); }
};

void ZoneLink::receive(uint64_t now, std::string_view bytes) {
    if (phase_ == Down) return;
    // Après un long arrêt du processus, le bail passe avant les messages restés en attente : ils datent d'un monde qui a
    // continué sans nous. On arrête tout, et une nouvelle connexion remettra les choses d'accord.
    if (!lapsed_ && now >= lease_from_ + pace_.lease) {
        lapse(now);
        cut = true;
        return;
    }
    heard_at_ = now;
    // Tant que le Royaume n'a pas salué, rien d'autre n'a de sens.
    if (phase_ == Greeting && (bytes.empty() || uint8_t(bytes[0]) != zone_down::Hello::kTag)) return;
    if (!zone_down::decode(bytes, Ear{*this, now})) cut = true;
}

void ZoneLink::on(uint64_t now, const zone_down::Hello& m) {
    if (m.contract != kContract) {
        broken = "Le Royaume parle une autre version du contrat";
        cut = true;
        return;
    }
    clock_ = int64_t(m.server_ms) - int64_t(now);
    opened_ = m.opened_ms;
    pace_ = m.pace;
    expire(now);
    phase_ = Up;
    // Le battement passe devant : sa réponse renouvelle le bail avant qu'une nouvelle arrivée ne soit annoncée.
    beat(now, 0);
    greet();
    for (auto& row : owed_) flush(now, row.first);
}

// Dit tout ce que nous tenons. Le Royaume compare, et règle les différences.
void ZoneLink::greet() {
    zone_up::Here here;
    here.contract = kContract;
    here.boot = boot_;
    here.address = address_;
    here.port = port_;
    here.slots = slots_;
    here.regions = regions_;
    for (auto& row : scenes_) {
        SceneRow s;
        s.scene = row.first;
        s.region = row.second.region;
        s.layer = row.second.layer;
        s.map = row.second.map;
        s.run = row.second.run;
        s.open = row.second.open;
        here.scenes.push_back(std::move(s));
    }
    for (auto& row : people_) {
        const Body& b = row.second;
        PersonRow p;
        p.who = row.first;
        p.name = b.name;
        p.epoch = b.epoch;
        p.scene = b.scene;
        // Un personnage figé compte comme présent : ses derniers faits ne valent que tant qu'il est à nous.
        p.stage = b.life == Body::Parked ? Stage::Parked : b.ticketed ? Stage::Expected : Stage::Held;
        p.zone = b.zone;
        p.ties = b.ties;
        p.state = b.state;
        here.people.push_back(std::move(p));
    }
    send(here);
}

void ZoneLink::beat(uint64_t now, uint32_t tick_p95_us) {
    beat_at_ = now + kBeat;
    beats_.emplace_back(++beat_, now);
    zone_up::Beat b;
    b.n = beat_;
    b.tick_p95_us = tick_p95_us;
    size_t players = 0;
    for (auto& row : people_) players += row.second.life == Body::Playing;
    b.players = uint16_t(std::min<size_t>(players, 65535));
    send(b);
}

void ZoneLink::on(uint64_t now, const zone_down::Beat& m) {
    // Le bail court depuis l'envoi du battement, pas depuis sa réponse : le Royaume, lui, ne peut nous croire vivants que plus tard.
    while (!beats_.empty() && beats_.front().first <= m.n) {
        if (beats_.front().first == m.n) {
            lease_from_ = std::max(lease_from_, beats_.front().second);
            lapsed_ = false;
        }
        beats_.pop_front();
    }
    clock_ = int64_t(m.server_ms) - int64_t(now);
}

void ZoneLink::tick(uint64_t now, uint32_t tick_p95_us) {
    if (phase_ == Up && now >= beat_at_) beat(now, tick_p95_us);
    if (phase_ != Down && now >= heard_at_ + pace_.silence) cut = true;
    if (!lapsed_ && now >= lease_from_ + pace_.lease) lapse(now);
    expire(now);
    for (auto& row : owed_) flush(now, row.first);
}

void ZoneLink::expire(uint64_t now) {
    for (auto it = people_.begin(); it != people_.end();) {
        const std::string& who = it->first;
        Body& b = it->second;
        if (b.ticketed && now >= b.ticket_until) {
            tear(b);
            if (b.life == Body::Waiting) {
                b.exit = Exit::Lost;
                b.life = Body::Frozen;
                settle(now, who, b);
            } else if (b.linked) {
                // Le ticket n'a pas servi parce que l'ancienne connexion tenait encore : la personne est toujours là.
                zone_up::Arrived m;
                m.who = who;
                m.epoch = b.epoch;
                send(m);
            }
        }
        if (b.life == Body::Playing && b.leaving && b.exit == Exit::Asked && now >= b.leave_by) {
            // Tout ce qui est constaté doit être enregistré avant de partir. La banque tarde : on reste.
            const std::string why = "La banque ne répond pas. Réessaie dans un instant.";
            stays(now, who, why);
            order(Order::Refused, who).why = why;
        }
        if (b.life == Body::Playing && !b.linked && !b.ticketed && !b.leaving && now >= b.leave_at) {
            b.leaving = true;
            b.exit = b.exit == Exit::Quit ? Exit::Quit : Exit::Lost;
            settle(now, who, b);
        }
        if (b.life == Body::Parked && now >= b.parked_until) {
            it = erase(it);
            continue;
        }
        ++it;
    }
}

// Le Royaume se tait depuis tout un bail : il donnera bientôt nos places à d'autres. Tout le monde s'arrête, dossier en main.
void ZoneLink::lapse(uint64_t now) {
    lapsed_ = true;
    for (auto& row : people_) {
        Body& b = row.second;
        tear(b);
        if (b.life == Body::Waiting) {
            b.exit = Exit::Lost;
            b.life = Body::Frozen;
            settle(now, row.first, b);
        } else if (b.life == Body::Playing) {
            b.leaving = true;
            b.exit = Exit::Lost;
            b.lost_at = 0;
            b.ordered = false;
            settle(now, row.first, b);
        }
    }
}

// ---------------------------------------------------------------- scènes

void ZoneLink::on(uint64_t, const zone_down::Open& m) {
    auto found = scenes_.find(m.scene);
    if (found != scenes_.end()) {
        if (found->second.open) {
            zone_up::Opened done;
            done.scene = m.scene;
            send(done);
        }
        return;
    }
    Scene s;
    s.region = m.region;
    s.map = m.map;
    s.run = m.run;
    s.layer = m.layer;
    s.seed = m.seed;
    scenes_.emplace(m.scene, s);
    Order& o = order(Order::Open);
    o.scene = m.scene;
    o.region = m.region;
    o.map = m.map;
    o.run = m.run;
    o.layer = m.layer;
    o.seed = m.seed;
}

void ZoneLink::on(uint64_t now, const zone_down::Close& m) {
    if (!scenes_.count(m.scene)) {
        zone_up::Closed done;
        done.scene = m.scene;
        send(done);
        return;
    }
    for (auto it = people_.begin(); it != people_.end();) {
        if (it->second.scene != m.scene || it->second.life == Body::Parked) ++it;
        else it = drop(now, it);
    }
    order(Order::Close).scene = m.scene;
}

void ZoneLink::opened(uint64_t, uint64_t scene) {
    auto it = scenes_.find(scene);
    if (it == scenes_.end() || it->second.open) return;
    it->second.open = true;
    zone_up::Opened m;
    m.scene = scene;
    send(m);
}

void ZoneLink::closed(uint64_t, uint64_t scene) {
    scenes_.erase(scene);
    zone_up::Closed m;
    m.scene = scene;
    send(m);
}

// ---------------------------------------------------------------- arrivées

void ZoneLink::on(uint64_t now, const zone_down::Expect& m) {
    auto found = people_.find(m.who);
    if (found != people_.end() && found->second.epoch > m.epoch) return;
    if (found != people_.end() && found->second.epoch == m.epoch) {
        // Redite après une reprise du lien : on répond la même chose.
        const Body& b = found->second;
        if (b.life == Body::Parked) {
            zone_up::Gone gone;
            gone.who = m.who;
            gone.epoch = b.epoch;
            gone.exit = b.exit;
            gone.state = b.state;
            send(gone);
        } else if (b.ticketed) {
            zone_up::Ready ready;
            ready.who = m.who;
            ready.epoch = b.epoch;
            send(ready);
        } else {
            zone_up::Arrived arrived;
            arrived.who = m.who;
            arrived.epoch = b.epoch;
            send(arrived);
        }
        return;
    }
    auto scene = scenes_.find(m.scene);
    if (scene == scenes_.end() || !scene->second.open) {
        if (found != people_.end() && found->second.life == Body::Playing) {  // le Royaume ne le croit plus ici : il a raison
            order(Order::Remove, m.who);
            erase(found);
        }
        zone_up::Gone gone;
        gone.who = m.who;
        gone.epoch = m.epoch;
        gone.exit = Exit::Asked;
        send(gone);
        return;
    }
    Body& b = people_[m.who];
    const bool playing = b.life == Body::Playing && b.scene == m.scene;
    if (b.life == Body::Playing && !playing) order(Order::Remove, m.who);
    if (b.state_epoch < m.state_epoch) b.state = m.state, b.state_epoch = m.state_epoch;
    if (!playing) {
        b.life = Body::Waiting;
        b.linked = false;
        b.zone.clear();
    }
    b.name = m.name;
    b.epoch = m.epoch;
    b.scene = m.scene;
    b.ties = m.ties;
    b.door = m.door;
    b.ticket = m.ticket;
    b.key = m.key;
    b.ticketed = true;
    b.ticket_until = now + m.lives_ms;
    b.leaving = b.ordered = b.evicted = false;
    if (playing) b.exit = Exit::Lost;
    zone_up::Ready ready;
    ready.who = m.who;
    ready.epoch = m.epoch;
    send(ready);
    if (playing && b.linked) {
        // Déjà dans le jeu, par un ticket plus ancien ou par une connexion qui tient encore : le Royaume n'a pas à attendre celui-ci.
        zone_up::Arrived here;
        here.who = m.who;
        here.epoch = m.epoch;
        send(here);
    }
}

void ZoneLink::tear(Body& b) {
    b.ticketed = false;
    b.ticket.fill(0);
    b.key.fill(0);
}

const Body* ZoneLink::ticketed(uint64_t now, const std::array<uint8_t, 16>& ticket) const {
    const Body* hit = nullptr;
    for (auto& row : people_) {
        const Body& b = row.second;
        if (b.ticketed && (b.life == Body::Waiting || b.life == Body::Playing) && now < b.ticket_until && same(b.ticket, ticket)) hit = &b;
    }
    return hit;
}

bool ZoneLink::key_of(uint64_t now, const std::array<uint8_t, 16>& ticket, std::array<uint8_t, 32>& key) const {
    const Body* b = ticketed(now, ticket);
    if (b) key = b->key;
    return b != nullptr;
}

bool ZoneLink::arrive(uint64_t now, const std::array<uint8_t, 16>& ticket, Arrival& who) {
    const Body* hit = ticketed(now, ticket);
    if (!hit) return false;
    for (auto& row : people_) {
        if (&row.second != hit) continue;
        Body& b = row.second;
        who = {row.first, &b, b.life == Body::Waiting};
        tear(b);
        b.life = Body::Playing;
        b.linked = true;
        b.lost_at = 0;
        b.exit = Exit::Lost;
        zone_up::Arrived m;
        m.who = row.first;
        m.epoch = b.epoch;
        send(m);
    }
    return true;
}

// ---------------------------------------------------------------- départs

void ZoneLink::lost(uint64_t now, const std::string& who, bool fighting) {
    auto it = people_.find(who);
    if (it == people_.end() || it->second.life != Body::Playing || !it->second.linked) return;
    Body& b = it->second;
    b.linked = false;
    b.lost_at = now;
    b.leave_at = now + (fighting ? pace_.linger_fight : pace_.linger);
    if (!b.leaving) b.exit = Exit::Lost;
}

void ZoneLink::quit(uint64_t now, const std::string& who) {
    lost(now, who, false);
    auto it = people_.find(who);
    if (it == people_.end() || it->second.life != Body::Playing || it->second.leaving) return;
    it->second.exit = Exit::Quit;
    it->second.leave_at = now;
}

bool ZoneLink::door(uint64_t now, const std::string& who, const std::string& door, std::string& why) {
    auto it = people_.find(who);
    if (it == people_.end() || it->second.life != Body::Playing || !it->second.linked) { why = "Personnage absent"; return false; }
    if (phase_ != Up) { why = "Le passage est fermé un instant. Réessaie."; return false; }
    if (it->second.leaving) { why = "Un passage est déjà en cours."; return false; }
    if (now < it->second.door_at) { why = "Encore un instant."; return false; }
    it->second.door_at = now + 1000;  // un client insistant ne fait pas travailler le Royaume
    zone_up::Door m;
    m.who = who;
    m.epoch = it->second.epoch;
    m.door = clip(door, 32);
    send(m);
    return true;
}

void ZoneLink::on(uint64_t now, const zone_down::Release& m) {
    auto it = people_.find(m.who);
    if (it == people_.end() || it->second.epoch != m.epoch) return;
    Body& b = it->second;
    if (m.now && (b.life == Body::Waiting || b.life == Body::Playing)) {
        tear(b);
        b.exit = Exit::Quit;
        if (b.life == Body::Waiting) b.life = Body::Frozen;
        else b.leaving = b.evicted = true;
        settle(now, m.who, b);
        return;
    }
    if (b.life != Body::Playing || b.leaving) return;
    b.leaving = true;
    b.exit = Exit::Asked;
    b.leave_by = now + pace_.leave;
    settle(now, m.who, b);
}

// Fait avancer un départ autant que possible.
void ZoneLink::settle(uint64_t now, const std::string& who, Body& b) {
    const auto debt = owed_.find(who);
    const bool clear = debt == owed_.end() || debt->second.empty();
    if (b.life == Body::Playing && b.leaving && !b.ordered && (clear || b.exit != Exit::Asked)) {
        b.ordered = true;
        Order& o = order(Order::Leave, who);
        o.exit = b.exit;
        o.scene = b.scene;
        o.forced = lapsed_ || b.evicted || (b.exit != Exit::Asked && now >= b.lost_at + pace_.linger_fight);
    }
    if (b.life == Body::Frozen && clear) {
        b.life = Body::Parked;
        if (!b.state.empty()) b.state_epoch = b.epoch;
        b.parked_until = now + pace_.parked;
        b.leaving = b.ordered = b.evicted = b.linked = false;
        zone_up::Gone gone;
        gone.who = who;
        gone.epoch = b.epoch;
        gone.exit = b.exit;
        gone.state = b.state;
        send(gone);
    }
}

void ZoneLink::left(uint64_t now, const std::string& who, std::string state) {
    auto it = people_.find(who);
    if (it == people_.end() || it->second.life != Body::Playing || !it->second.ordered) return;
    Body& b = it->second;
    if (state.size() <= kState) write(b, std::move(state));
    else signal(who, "state", 1, "dossier trop gros, dernière copie gardée");
    tear(b);  // un ticket resté en poche n'ouvre plus rien : le corps n'est plus ici
    b.life = Body::Frozen;
    b.ordered = false;
    settle(now, who, b);
}

void ZoneLink::stays(uint64_t now, const std::string& who, const std::string& why) {
    auto it = people_.find(who);
    if (it == people_.end() || it->second.life != Body::Playing || !it->second.leaving) return;
    Body& b = it->second;
    b.leaving = b.ordered = false;
    if (b.exit == Exit::Asked) {
        b.exit = Exit::Lost;
        zone_up::Stays m;
        m.who = who;
        m.epoch = b.epoch;
        m.why = clip(why, 240);
        send(m);
    } else {
        b.leave_at = now + 1000;
    }
}

void ZoneLink::on(uint64_t now, const zone_down::Drop& m) {
    auto it = people_.find(m.who);
    if (it != people_.end() && it->second.epoch <= m.epoch) drop(now, it);
}

void ZoneLink::on(uint64_t, const zone_down::Forget& m) {
    auto it = people_.find(m.who);
    if (it != people_.end() && it->second.life == Body::Parked && it->second.epoch <= m.epoch) erase(it);
}

void ZoneLink::write(Body& b, std::string state) {
    b.state = std::move(state);
    b.state_epoch = b.epoch;
}

// Retire un corps que le Royaume ne veut plus ici. Le dossier d'une arrivée qui n'a pas eu lieu reste en dépôt, sous l'époque
// où il a été écrit : hors de la mémoire du Royaume, c'est peut-être la seule copie.
std::map<std::string, Body>::iterator ZoneLink::drop(uint64_t now, std::map<std::string, Body>::iterator it) {
    Body& b = it->second;
    if (b.life == Body::Playing) order(Order::Remove, it->first);
    if (b.life != Body::Waiting || b.state.empty()) return erase(it);
    b.life = Body::Parked;
    b.epoch = b.state_epoch;
    b.parked_until = now + pace_.parked;
    b.exit = Exit::Lost;
    tear(b);
    return std::next(it);
}

std::map<std::string, Body>::iterator ZoneLink::erase(std::map<std::string, Body>::iterator it) {
    unsend(it->first);
    owed_.erase(it->first);
    return people_.erase(it);
}

// ---------------------------------------------------------------- faits

uint64_t ZoneLink::fact(uint64_t now, const std::string& who, const std::string& kind, std::vector<Value> args) {
    auto it = people_.find(who);
    if (it == people_.end() || it->second.life != Body::Playing) return 0;
    Owed f;
    f.n = ++facts_;
    f.kind = kind;
    f.args = std::move(args);
    // Daté, donc oubliable par le grand livre ; unique, donc jamais compté deux fois.
    f.id = std::to_string(day(now)) + ":f:" + zone_ + ":" + base36(boot_) + ":" + base36(f.n);
    owed_[who].push_back(std::move(f));
    flush(now, who);
    return facts_;
}

void ZoneLink::unsend(const std::string& who) {
    for (auto it = sent_.begin(); it != sent_.end();) it = it->second == who ? sent_.erase(it) : std::next(it);
}

void ZoneLink::flush(uint64_t now, const std::string& who) {
    auto debt = owed_.find(who);
    auto it = people_.find(who);
    if (phase_ != Up || debt == owed_.end() || debt->second.empty() || it == people_.end()) return;
    Owed& f = debt->second.front();
    if (now < f.again_at) return;
    f.sent = true;
    f.again_at = now + kDeaf;
    sent_[f.n] = who;
    zone_up::Fact m;
    m.n = f.n;
    m.id = f.id;
    m.who = who;
    m.epoch = it->second.epoch;
    m.kind = f.kind;
    m.args = f.args;
    send(m);
}

void ZoneLink::on(uint64_t now, const zone_down::Noted& m) {
    auto sent = sent_.find(m.n);
    if (sent == sent_.end()) return;
    const std::string who = sent->second;
    sent_.erase(sent);
    auto debt = owed_.find(who);
    if (debt == owed_.end() || debt->second.empty() || debt->second.front().n != m.n) return;
    const Owed f = std::move(debt->second.front());
    debt->second.pop_front();
    auto it = people_.find(who);
    if (it == people_.end()) return;
    if (m.ok && f.kind == "zone" && !f.args.empty()) it->second.zone = f.args[0].text;
    Order& o = order(Order::Noted, who);
    o.n = m.n;
    o.what = f.kind;
    o.ok = m.ok;
    o.value = m.result;
    o.why = m.why;
    flush(now, who);
    settle(now, who, it->second);
}

void ZoneLink::on(uint64_t now, const zone_down::Later& m) {
    auto sent = sent_.find(m.n);
    if (sent == sent_.end()) return;
    auto debt = owed_.find(sent->second);
    if (debt != owed_.end() && !debt->second.empty() && debt->second.front().n == m.n) {
        debt->second.front().sent = false;
        debt->second.front().again_at = now + kRetry;
    }
    sent_.erase(sent);
}

// ---------------------------------------------------------------- le reste

void ZoneLink::keep(uint64_t, const std::string& who, std::string state) {
    auto it = people_.find(who);
    if (it == people_.end() || it->second.life != Body::Playing) return;
    if (state.size() > kState) { signal(who, "state", 1, "dossier trop gros, copie ignorée"); return; }
    write(it->second, std::move(state));
    zone_up::Keep m;
    m.who = who;
    m.epoch = it->second.epoch;
    m.state = it->second.state;
    send(m);
}

void ZoneLink::ears(uint32_t n, std::vector<std::string> near) {
    if (near.size() > 128) near.resize(128);
    zone_up::Ears m;
    m.n = n;
    m.who = std::move(near);
    send(m);
}

void ZoneLink::signal(const std::string& who, const std::string& kind, float score, const std::string& detail) {
    zone_up::Signal m;
    m.who = who;
    m.kind = clip(kind, 24);
    m.score = score;
    m.detail = clip(detail, 240);
    send(m);
}

void ZoneLink::on(uint64_t, const zone_down::Refused& m) {
    auto it = people_.find(m.who);
    if (it == people_.end() || it->second.life != Body::Playing || it->second.epoch != m.epoch) return;
    Order& o = order(Order::Refused, m.who);
    o.what = m.door;
    o.why = m.why;
}

void ZoneLink::on(uint64_t, const zone_down::Ties& m) {
    auto it = people_.find(m.who);
    if (it == people_.end()) return;
    it->second.ties = m.ties;
    if (it->second.life == Body::Playing) order(Order::Ties, m.who);
}

void ZoneLink::on(uint64_t, const zone_down::Listen& m) {
    Order& o = order(Order::Listen, m.who);
    o.n = m.n;
}

void ZoneLink::on(uint64_t, const zone_down::World& m) {
    Order& o = order(Order::World);
    o.what = m.topic;
    o.value = m.value;
}

void ZoneLink::on(uint64_t, const zone_down::Voice& m) { voice_ = {m.seat, m.key, m.address, m.port}; }
void ZoneLink::on(uint64_t, const zone_down::Voiceless&) { voice_ = {}; }

}  // namespace aelyra::net
