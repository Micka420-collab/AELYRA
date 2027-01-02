#include "zone_link.h"

#include <algorithm>

#include "sha256.h"

namespace aelyra::net {

namespace {

constexpr size_t kState = 16384;         // dossier le plus gros que le contrat accepte
constexpr size_t kRows = 256;            // personnes par message de présentation
constexpr uint8_t kSlots = 64;           // scènes qu'une présentation sait citer
constexpr size_t kPast = 16;             // naissances passées, de même
constexpr size_t kOwed = 2048;           // faits en attente par personne, au plus
constexpr size_t kFact = 65536;          // octets d'un fait, au plus
constexpr uint64_t kBeat = 2000, kRetry = 500, kAway = 5000;
constexpr uint64_t kDeaf = 20000;        // un fait sans réponse aussi longtemps repart, sous le même identifiant

std::string base36(uint64_t n) {
    std::string s;
    do s.insert(s.begin(), "0123456789abcdefghijklmnopqrstuvwxyz"[n % 36]); while (n /= 36);
    return s;
}
bool newer(const Dossier& a, const Dossier& b) { return a.epoch != b.epoch ? a.epoch > b.epoch : a.rev > b.rev; }

}  // namespace

ZoneLink::ZoneLink(std::string zone, uint64_t boot, std::string address, uint16_t port, uint8_t slots, std::vector<std::string> regions, std::vector<uint64_t> past)
    : zone_(std::move(zone)), address_(std::move(address)), boot_(boot), port_(port), slots_(std::min(slots, kSlots)), regions_(std::move(regions)), past_(std::move(past)) {
    if (past_.size() > kPast) past_.erase(past_.begin(), past_.end() - kPast);
    bool named = !zone_.empty() && zone_.size() <= 24;
    for (char c : zone_) named = named && ((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_' || c == '-');
    if (!named) broken = "Nom de serveur : 1 à 24 lettres minuscules, chiffres, « _ » ou « - »";
    else if (!boot_) broken = "Ce serveur n’a pas de numéro de naissance";
    else if (encode(card()).empty()) broken = "Adresse ou régions : le contrat ne sait pas les écrire";
}

// ---------------------------------------------------------------- écrire

template <class M> bool ZoneLink::send(const M& message) {
    if (phase_ != Up) return false;
    std::string bytes = encode(message);
    if (bytes.empty()) return false;
    out.push_back(std::move(bytes));
    return true;
}
template <class M> void ZoneLink::tell(const std::string& who, uint64_t epoch) {
    M m;
    m.who = who;
    m.epoch = epoch;
    send(m);
}
template <class M> void ZoneLink::tell(uint64_t scene) {
    M m;
    m.scene = scene;
    send(m);
}
void ZoneLink::gone(const std::string& who, uint64_t epoch, Exit exit, const Dossier& dossier) {
    zone_up::Gone m;
    m.who = who;
    m.epoch = epoch;
    m.exit = exit;
    m.dossier = dossier;
    send(m);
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

void ZoneLink::disconnected(uint64_t) {
    phase_ = Down;
    cut = false;
    out.clear();
    beats_.clear();
    sent_.clear();
    for (auto& row : owed_) for (auto& f : row.second) f.again_at = 0;
    farewell_ = 0;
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
    if (overdue(now)) {
        lapse(now);
        cut = true;
        return;
    }
    heard_at_ = now;
    // Le premier message est le salut du Royaume, ou son refus. Avant lui rien n'a de sens, et il ne vient qu'une fois.
    const uint8_t tag = bytes.empty() ? 255 : uint8_t(bytes[0]);
    const bool first = tag == zone_down::Hello::kTag;
    if ((phase_ == Greeting) != first && tag != zone_down::Away::kTag) {
        cut = cut || first;
        return;
    }
    if (!zone_down::decode(bytes, Ear{*this, now})) cut = true;
}

void ZoneLink::on(uint64_t now, const zone_down::Hello& m) {
    if (m.contract != kContract) {
        broken = "Le Royaume parle une autre version du contrat";
        cut = true;
        return;
    }
    clock_ = m.server_ms - now;
    opened_ = m.opened_ms;
    pace_ = m.pace;
    expire(now);
    phase_ = Up;
    // Le battement passe devant : sa réponse renouvelle le bail avant qu'une nouvelle arrivée ne soit annoncée.
    beat(now, 0);
    greet();
    for (auto& row : owed_) flush(now, row.first);
}

void ZoneLink::on(uint64_t now, const zone_down::Away&) {
    cut = true;
    call_at = now + kAway;
}

zone_up::Here ZoneLink::card() const {
    zone_up::Here here;
    here.contract = kContract;
    here.boot = boot_;
    here.past = past_;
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
        s.deed = row.second.deed;
        here.scenes.push_back(std::move(s));
    }
    here.people = uint32_t(people_.size());
    return here;
}

// Dit tout ce que nous tenons. Le Royaume compare, et règle les différences.
void ZoneLink::greet() {
    bool written = send(card());
    zone_up::People some;
    for (auto& row : people_) {
        const Body& b = row.second;
        PersonRow p;
        p.who = row.first;
        p.owner = b.owner;
        p.hero = b.hero;
        p.epoch = b.epoch;
        p.scene = b.scene;
        p.deed = b.deed;
        p.stage = b.life == Body::Parked ? Stage::Parked : b.life == Body::Frozen ? Stage::Owing : b.ticketed ? Stage::Expected : Stage::Held;
        p.zone = b.zone;
        p.ties = b.ties;
        p.dossier = b.dossier;
        some.rows.push_back(std::move(p));
        if (some.rows.size() == kRows) {
            written = send(some) && written;
            some.rows.clear();
        }
    }
    if (!some.rows.empty()) written = send(some) && written;
    // Un ticket les attend, mais ils sont déjà là par une autre connexion : le Royaume peut s'adresser à eux tout de suite.
    for (auto& row : people_) if (row.second.ticketed && row.second.linked) tell<zone_up::Arrived>(row.first, row.second.epoch);
    if (stopping_) send(zone_up::Stop());
    if (!written) {
        broken = "Ce que tient ce serveur ne s’écrit pas dans le contrat";
        cut = true;
    }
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
    clock_ = m.server_ms - now;
    parted_ = parted_ || (farewell_ && m.n >= farewell_);
}

void ZoneLink::tick(uint64_t now, uint32_t tick_p95_us) {
    if (overdue(now)) lapse(now);
    const bool last = stopping_ && !farewell_ && returned();
    if (phase_ == Up && (last || now >= beat_at_)) {
        beat(now, tick_p95_us);
        if (last) farewell_ = beat_;
    }
    if (phase_ != Down && now >= heard_at_ + pace_.silence) cut = true;
    expire(now);
    for (auto& row : owed_) flush(now, row.first);
}

void ZoneLink::expire(uint64_t now) {
    for (auto it = people_.begin(); it != people_.end();) {
        const std::string& who = it->first;
        Body& b = it->second;
        if (b.ticketed && now >= b.ticket_until) {
            tear(b);
            if (b.life == Body::Waiting) evict(now, who, b, Exit::Lost);
        }
        if (b.life == Body::Playing) {
            if (b.leaving && must(now, b)) {
                settle(now, who, b);
            } else if (b.leaving && b.exit == Exit::Asked && now >= b.leave_by) {
                // Tout ce qui est constaté doit être enregistré avant de partir. La banque tarde : on reste.
                const std::string why = "La banque ne répond pas. Réessaie dans un instant.";
                stays(now, who, why);
                order(Order::Refused, who).why = why;
            } else if (!b.leaving && !b.linked && !b.ticketed && now >= b.leave_at) {
                b.leaving = true;
                b.exit = b.exit == Exit::Quit ? Exit::Quit : Exit::Lost;
                settle(now, who, b);
            }
        }
        if (b.life == Body::Parked && now >= b.parked_until) it = people_.erase(it);
        else ++it;
    }
}

// Le Royaume se tait depuis tout un bail : il donnera bientôt nos places à d'autres. Tout le monde s'arrête, dossier en main.
void ZoneLink::lapse(uint64_t now) {
    lapsed_ = true;
    for (auto& row : people_) evict(now, row.first, row.second, Exit::Lost);
}

// ---------------------------------------------------------------- scènes

void ZoneLink::on(uint64_t, const zone_down::Open& m) {
    auto found = scenes_.find(m.scene);
    if (found != scenes_.end()) {
        if (found->second.open) tell<zone_up::Opened>(m.scene);
        return;  // elle charge encore, ou elle se ferme : `opened` ou `closed` le dira
    }
    if (scenes_.size() >= slots_) {
        tell<zone_up::Closed>(m.scene);
        return;
    }
    Scene& s = scenes_[m.scene];
    s.region = m.region;
    s.map = m.map;
    s.run = m.run;
    s.layer = m.layer;
    s.seed = m.seed;
    s.deed = m.deed;
    Order& o = order(Order::Open);
    o.scene = m.scene;
    o.region = m.region;
    o.map = m.map;
    o.run = m.run;
    o.layer = m.layer;
    o.seed = m.seed;
}

void ZoneLink::on(uint64_t now, const zone_down::Close& m) {
    if (scenes_.count(m.scene)) close(now, m.scene);
    else tell<zone_up::Closed>(m.scene);
}

void ZoneLink::close(uint64_t now, uint64_t scene) {
    if (scenes_[scene].closing) return;  // l'hôte y travaille déjà
    shut(now, scene);
    order(Order::Close).scene = scene;
}

// Plus personne n'entre, et ceux qui s'y trouvent sortent avec leur dossier.
void ZoneLink::shut(uint64_t now, uint64_t scene) {
    Scene& s = scenes_[scene];
    s.open = false;
    s.closing = true;
    for (auto& row : people_) if (row.second.scene == scene) evict(now, row.first, row.second, Exit::Asked);
}

void ZoneLink::opened(uint64_t, uint64_t scene) {
    auto it = scenes_.find(scene);
    if (it == scenes_.end() || it->second.open || it->second.closing) return;
    it->second.open = true;
    tell<zone_up::Opened>(scene);
}

void ZoneLink::closed(uint64_t now, uint64_t scene) {
    if (!scenes_.count(scene)) return;
    shut(now, scene);
    scenes_[scene].unloaded = true;
    vacate(scene);
}

// Une scène n'est finie qu'une fois rendus tous ceux qui s'y trouvaient : le Royaume doit avoir leurs dossiers avant d'apprendre
// qu'elle n'existe plus, sinon il les replacerait avec des copies plus vieilles.
void ZoneLink::vacate(uint64_t scene) {
    auto it = scenes_.find(scene);
    if (it == scenes_.end() || !it->second.unloaded) return;
    for (auto& row : people_) if (row.second.scene == scene && row.second.life != Body::Parked) return;
    scenes_.erase(it);
    tell<zone_up::Closed>(scene);
}

void ZoneLink::stop(uint64_t now) {
    slots_ = 0;
    stopping_ = true;
    send(zone_up::Stop());
    for (auto& row : scenes_) close(now, row.first);
}

// Tout est rendu : plus un corps, plus un fait dû, plus une scène.
bool ZoneLink::returned() const {
    for (auto& row : people_) if (row.second.life != Body::Parked) return false;
    return scenes_.empty();
}

// Rendu ne suffit pas : ce qui est écrit peut se perdre avec le lien. Le Royaume répond à un battement parti après le dernier
// dossier : il les a donc tous lus.
bool ZoneLink::empty() const { return parted_ || (people_.empty() && returned()); }

// ---------------------------------------------------------------- arrivées

// Des zéros ne sont pas un ticket : ils disent « garde celui que tu as ».
static bool blank(const std::array<uint8_t, 16>& ticket) { return same(ticket, std::array<uint8_t, 16>{}); }

void ZoneLink::on(uint64_t now, const zone_down::Expect& m) {
    auto found = people_.find(m.who);
    if (found != people_.end() && found->second.epoch == m.epoch) {
        // Le même séjour : l'annonce redite, une copie plus récente du dossier retrouvée ailleurs, ou un nouveau ticket pour une
        // autre connexion. Un corps qui s'en va ne se rattrape pas : `gone` suivra, avec son dernier fait, et sinon le Royaume
        // redemandera.
        Body& b = found->second;
        if (b.leaving || b.life == Body::Frozen) return;
        if (b.life == Body::Waiting && newer(m.dossier, b.dossier)) b.dossier = m.dossier;
        if (b.life != Body::Parked && !blank(m.ticket) && !same(m.ticket, b.ticket) && !same(m.ticket, b.spent)) {
            b.ticket = m.ticket;
            b.key = m.key;
            b.ticketed = true;
            b.ticket_until = now + m.lives_ms;
        }
        answer(m.who, b);
        return;
    }
    const auto scene = scenes_.find(m.scene);
    bool able = !lapsed_ && scene != scenes_.end() && scene->second.open && !blank(m.ticket);
    if (found != people_.end()) {
        Body& b = found->second;
        // Un corps d'un séjour révolu vit encore : il part d'abord, et le Royaume redemandera.
        const bool lives = b.life == Body::Playing;
        if (b.epoch < m.epoch && (lives || !able)) evict(now, m.who, b, Exit::Lost);
        able = able && !lives && b.epoch < m.epoch;
    }
    if (!able) {
        gone(m.who, m.epoch, Exit::Asked, {});
        return;
    }
    // Les faits que l'ancienne place devait encore partent désormais avec celle-ci.
    Body& b = people_[m.who];
    const uint64_t left = b.scene;
    if (newer(m.dossier, b.dossier)) b.dossier = m.dossier;
    b.life = Body::Waiting;
    b.linked = false;
    b.zone.clear();
    b.owner = m.owner;
    b.hero = m.hero;
    b.epoch = m.epoch;
    b.scene = m.scene;
    b.deed = m.deed;
    b.ties = m.ties;
    b.door = m.door;
    b.ticket = m.ticket;
    b.key = m.key;
    b.ticketed = true;
    b.ticket_until = now + m.lives_ms;
    b.leaving = b.ordered = b.evicted = false;
    b.exit = Exit::Lost;
    answer(m.who, b);
    vacate(left);
}

// Où en est cette place, telle que nous la tenons. Pour un corps figé, `gone` partira avec son dernier fait.
void ZoneLink::answer(const std::string& who, const Body& b) {
    if (b.life == Body::Parked) gone(who, b.epoch, b.exit, b.dossier);
    if (b.ticketed) tell<zone_up::Ready>(who, b.epoch);
    // Déjà dans le jeu, par un ticket plus ancien ou par une connexion qui tient encore : le Royaume n'a pas à attendre celui-ci.
    if (b.life == Body::Playing && (b.linked || !b.ticketed)) tell<zone_up::Arrived>(who, b.epoch);
}

void ZoneLink::tear(Body& b) {
    if (b.ticketed) b.spent = b.ticket;
    b.ticketed = false;
    b.ticket.fill(0);
    b.key.fill(0);
}

const Body* ZoneLink::ticketed(uint64_t now, const std::array<uint8_t, 16>& ticket) const {
    if (lapsed_ || overdue(now)) return nullptr;  // notre place est peut-être déjà à un autre serveur
    const Body* hit = nullptr;
    for (auto& row : people_) {
        const Body& b = row.second;
        if (b.ticketed && now < b.ticket_until && same(b.ticket, ticket)) hit = &b;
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
        if (!b.leaving) b.exit = Exit::Lost;  // un passage déjà demandé suit son cours, quelle que soit la connexion
        tell<zone_up::Arrived>(row.first, b.epoch);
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
    if (overdue(now)) lapse(now);
    auto it = people_.find(who);
    if (it == people_.end() || it->second.life != Body::Playing || !it->second.linked) { why = "Personnage absent"; return false; }
    if (phase_ != Up || lapsed_) { why = "Le passage est fermé un instant. Réessaie."; return false; }
    if (it->second.leaving) { why = "Un passage est déjà en cours."; return false; }
    if (now < it->second.door_at) { why = "Encore un instant."; return false; }
    it->second.door_at = now + 1000;  // un client insistant ne fait pas travailler le Royaume
    zone_up::Door m;
    m.who = who;
    m.epoch = it->second.epoch;
    m.door = clip(door, 32);
    if (send(m)) return true;
    why = "Cette porte n’existe pas.";
    return false;
}

// Le corps de cette place exacte. Sinon il n'en reste rien ici, et une place plus ancienne encore ne vaut plus rien non plus.
Body* ZoneLink::held(uint64_t now, const std::string& who, uint64_t epoch) {
    auto it = people_.find(who);
    if (it != people_.end() && it->second.epoch == epoch) return &it->second;
    gone(who, epoch, Exit::Lost, {});
    if (it != people_.end() && it->second.epoch < epoch) evict(now, who, it->second, Exit::Lost);
    return nullptr;
}

void ZoneLink::on(uint64_t now, const zone_down::Release& m) {
    Body* b = held(now, m.who, m.epoch);
    if (!b) return;
    if (b->life == Body::Parked) answer(m.who, *b);
    else if (m.now) evict(now, m.who, *b, Exit::Quit);
    else if (b->life == Body::Playing && !b->leaving) {
        b->leaving = true;
        b->exit = Exit::Asked;
        b->leave_by = now + pace_.leave;
        settle(now, m.who, *b);
    }
}

void ZoneLink::on(uint64_t now, const zone_down::Drop& m) {
    Body* b = held(now, m.who, m.epoch);
    if (b && b->life == Body::Parked) answer(m.who, *b);
    else if (b) evict(now, m.who, *b, Exit::Lost);
}

void ZoneLink::on(uint64_t, const zone_down::Forget& m) {
    auto it = people_.find(m.who);
    if (it != people_.end() && it->second.life == Body::Parked && it->second.epoch <= m.epoch) people_.erase(it);
}

// Vrai si l'hôte n'a pas le choix : ce corps doit sortir.
bool ZoneLink::must(uint64_t now, const Body& b) const {
    return lapsed_ || b.evicted || (b.exit != Exit::Asked && now >= b.lost_at + pace_.linger_fight);
}

// Plus rien ne doit vivre ici sous cette place. Le dossier, lui, ne se perd pas : hors de la mémoire du Royaume, c'est
// peut-être la seule copie, et sa date dit ce qu'elle vaut.
void ZoneLink::evict(uint64_t now, const std::string& who, Body& b, Exit exit) {
    if (b.life != Body::Waiting && b.life != Body::Playing) return;
    tear(b);
    b.exit = exit;
    if (b.life == Body::Waiting) b.life = Body::Frozen;
    else b.leaving = b.evicted = true, b.ordered = false;
    settle(now, who, b);
}

// Fait avancer un départ autant que possible.
void ZoneLink::settle(uint64_t now, const std::string& who, Body& b) {
    const auto debt = owed_.find(who);
    const bool clear = debt == owed_.end() || debt->second.empty();
    if (b.life == Body::Playing && b.leaving && !b.ordered && (clear || b.evicted || b.exit != Exit::Asked)) {
        b.ordered = true;
        Order& o = order(Order::Leave, who);
        o.exit = b.exit;
        o.scene = b.scene;
        o.forced = must(now, b);
    }
    if (b.life == Body::Frozen && clear) {
        b.life = Body::Parked;
        b.parked_until = now + pace_.parked;
        b.leaving = b.ordered = b.evicted = b.linked = false;
        answer(who, b);
        vacate(b.scene);
    }
}

void ZoneLink::left(uint64_t now, const std::string& who, std::string state) {
    auto it = people_.find(who);
    if (it == people_.end() || it->second.life != Body::Playing || !it->second.ordered) return;
    Body& b = it->second;
    write(who, b, std::move(state));
    tear(b);  // un ticket resté en poche n'ouvre plus rien : le corps n'est plus ici
    b.life = Body::Frozen;
    b.ordered = false;
    settle(now, who, b);
}

void ZoneLink::stays(uint64_t now, const std::string& who, const std::string& why) {
    auto it = people_.find(who);
    if (it == people_.end() || it->second.life != Body::Playing || !it->second.leaving) return;
    Body& b = it->second;
    b.ordered = false;
    if (must(now, b)) return;  // l'hôte n'a pas ce droit : l'ordre repart au prochain battement
    b.leaving = false;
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

// Une copie est datée par la place où elle est écrite : aucune autre main ne peut en écrire de plus récente sous cette place.
bool ZoneLink::write(const std::string& who, Body& b, std::string state) {
    if (state.size() > kState || (state.empty() && !b.dossier.state.empty())) {
        signal(who, "state", 1, state.empty() ? "dossier vide, dernière copie gardée" : "dossier trop gros, dernière copie gardée");
        return false;
    }
    b.dossier.rev = b.dossier.epoch == b.epoch ? b.dossier.rev + 1 : 1;
    b.dossier.epoch = b.epoch;
    b.dossier.state = std::move(state);
    return true;
}

// ---------------------------------------------------------------- faits

zone_up::Fact ZoneLink::fact_of(const std::string& who, const Body& b, const Owed& f) const {
    zone_up::Fact m;
    m.n = f.n;
    m.id = f.id;
    m.who = who;
    m.epoch = b.epoch;
    m.kind = f.kind;
    m.args = f.args;
    return m;
}

uint64_t ZoneLink::fact(uint64_t now, const std::string& who, const std::string& kind, std::vector<Value> args) {
    if (overdue(now)) lapse(now);
    auto it = people_.find(who);
    if (lapsed_ || it == people_.end() || it->second.life != Body::Playing) return 0;
    Owed f;
    f.n = facts_ + 1;
    f.kind = kind;
    f.args = std::move(args);
    // Daté, donc oubliable par le grand livre ; unique, donc jamais compté deux fois.
    f.id = std::to_string(day(now)) + ":f:" + zone_ + ":" + base36(boot_) + ":" + base36(f.n);
    // Un fait illisible boucherait la file pour toujours : il est refusé ici, devant l'hôte.
    const size_t size = encode(fact_of(who, it->second, f)).size();
    auto& debt = owed_[who];
    if (!size || size > kFact || debt.size() >= kOwed) {
        signal(who, "fact", 1, debt.size() >= kOwed ? "trop de faits en attente" : "fait impossible à écrire");
        if (debt.empty()) owed_.erase(who);
        return 0;
    }
    facts_ = f.n;
    debt.push_back(std::move(f));
    flush(now, who);
    return facts_;
}

void ZoneLink::flush(uint64_t now, const std::string& who) {
    auto debt = owed_.find(who);
    auto it = people_.find(who);
    if (phase_ != Up || debt == owed_.end() || debt->second.empty() || it == people_.end()) return;
    Owed& f = debt->second.front();
    if (now < f.again_at) return;
    f.again_at = now + kDeaf;
    sent_[f.n] = who;
    send(fact_of(who, it->second, f));
}

void ZoneLink::on(uint64_t now, const zone_down::Noted& m) {
    auto sent = sent_.find(m.n);
    if (sent == sent_.end()) return;
    const std::string who = sent->second;
    sent_.erase(sent);
    auto debt = owed_.find(who);
    auto it = people_.find(who);
    if (it == people_.end() || debt == owed_.end() || debt->second.empty() || debt->second.front().n != m.n) return;
    const Owed f = std::move(debt->second.front());
    debt->second.pop_front();
    if (debt->second.empty()) owed_.erase(debt);
    if (m.ok && f.kind == "zone" && !f.args.empty()) it->second.zone = clip(f.args[0].text, 32);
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
    if (debt != owed_.end() && !debt->second.empty() && debt->second.front().n == m.n) debt->second.front().again_at = now + kRetry;
    sent_.erase(sent);
}

// ---------------------------------------------------------------- le reste

void ZoneLink::keep(uint64_t, const std::string& who, std::string state) {
    auto it = people_.find(who);
    if (it == people_.end() || it->second.life != Body::Playing) return;
    if (!write(who, it->second, std::move(state))) return;
    zone_up::Keep m;
    m.who = who;
    m.dossier = it->second.dossier;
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
    m.score = finite(score) ? score : 0;
    m.detail = utf8(detail) ? clip(detail, 240) : "détail illisible";
    send(m);
}

void ZoneLink::on(uint64_t, const zone_down::Refused& m) {
    auto it = people_.find(m.who);
    if (it == people_.end() || it->second.life != Body::Playing || it->second.epoch != m.epoch) return;
    Order& o = order(Order::Refused, m.who);
    o.what = m.door;
    o.why = m.why;
}

void ZoneLink::on(uint64_t, const zone_down::Hero& m) {
    auto it = people_.find(m.who);
    if (it == people_.end()) return;
    it->second.hero = m.hero;
    if (it->second.life == Body::Playing) order(Order::Hero, m.who);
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
