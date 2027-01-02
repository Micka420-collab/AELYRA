#include "client_link.h"

#include <algorithm>

namespace aelyra::net {

namespace {

// Liaison, en ms.
constexpr uint64_t kPing = 10000, kSilence = 30000, kDial = 15000, kGreet = 10000;
constexpr uint64_t kSteady = 10000;             // une connexion qui a tenu aussi longtemps fait oublier les échecs d'avant
constexpr uint64_t kNear = 200, kFar = 15000;   // entre deux essais : au hasard, et jusqu'à deux fois plus loin après chaque échec
constexpr uint64_t kFlood = 30000;              // pris pour un robot : on se fait oublier
constexpr uint64_t kGap = 1000;                 // l'hôte n'a pas appelé pendant ce temps : il dormait, ce n'est pas le Royaume qui se tait
constexpr uint64_t kRenew = 12000;              // entre deux passeports montrés en cours de partie : le Royaume en veut 10 s au moins
constexpr uint64_t kBeg = 30000;                // un passeport demandé à l'hôte ne vient pas : on le redemande
constexpr uint64_t kClock = 60000;              // la meilleure mesure de l'heure vieillit
// Personnage.
constexpr uint64_t kEnter = 12000;              // sans nouvelle de sa place, on la redemande
constexpr uint64_t kHeld = 60000;               // « attends » : le Royaume garde la demande, inutile de la redire si tôt
constexpr uint64_t kLeaving = 60000;            // le personnage d'avant met au pire ce temps à sortir du monde
constexpr uint64_t kPatience = 120000;          // refus répétés avant de rendre la main à la personne
// Demandes.
constexpr uint64_t kAct = 180000, kPage = 12000;  // combien de temps on attend une réponse
constexpr uint64_t kDeaf = 10000;               // sans réponse aussi longtemps, la demande repart avec la même clé
constexpr size_t kKept = 16;                    // sans réponse, au plus : la limite du Royaume
constexpr size_t kFlight = 12;                  // en route à la fois : il en compte aussi pour le choix du personnage
constexpr size_t kBytes = 8192;                 // un message plus gros ferme la connexion

// Un peu moins que « limits » dans design/data/network.json : le réseau resserre parfois deux messages. Un essai compare les deux.
constexpr ClientLink::Rate kRates[ClientLink::kClasses] = {
    {280, 15}, {280, 15}, {2200, 5}, {22000, 2}, {2200, 8}, {2200, 5}, {220000, 2}, {110000, 5}, {550, 8}, {2200, 10}, {22000, 4}, {11000, 6}};

std::string base36(uint64_t n) {
    std::string s;
    do s.insert(s.begin(), "0123456789abcdefghijklmnopqrstuvwxyz"[n % 36]); while (n /= 36);
    return s;
}
// Ce qui parle des personnages du compte se demande sans être en jeu. Même règle que `of_account` dans le Royaume.
bool of_account(const std::string& what) { return what == "heroes" || what.compare(0, 5, "hero.") == 0; }
// Une adresse finit dans une URL de voyage : rien d'autre qu'un nom ou des chiffres ne passe.
bool plain(const std::string& s) {
    for (char c : s) if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '.' || c == ':' || c == '-' || c == '[' || c == ']')) return false;
    return !s.empty();
}

}  // namespace

ClientLink::Rate ClientLink::rate(Class c) { return kRates[c]; }

ClientLink::ClientLink(const std::array<uint8_t, 16>& seed) {
    uint64_t half[2] = {0, 0};
    for (size_t i = 0; i < 16; ++i) half[i / 8] |= uint64_t(seed[i]) << (8 * (i % 8));
    random_ = half[0];
    salt_ = half[1];
}

// splitmix64 : il ne sert qu'à répartir les retours dans le temps.
uint64_t ClientLink::spread(uint64_t low, uint64_t high) {
    uint64_t z = random_ += 0x9E3779B97F4A7C15ull;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBull;
    return low + (z ^ (z >> 31)) % (high - low + 1);
}

Event& ClientLink::tell(Event::Kind kind, std::string text) {
    events.emplace_back();
    events.back().kind = kind;
    events.back().text = std::move(text);
    return events.back();
}

// ---------------------------------------------------------------- débit

uint64_t ClientLink::late(uint64_t now, Class c) const {
    const uint64_t next = std::max(full_[c], now) + kRates[c].every, allowed = now + uint64_t(kRates[c].every) * kRates[c].burst;
    return next > allowed ? next - allowed : 0;
}
void ClientLink::spend(uint64_t now, Class c) { full_[c] = std::max(full_[c], now) + kRates[c].every; }

// ---------------------------------------------------------------- vie du lien

void ClientLink::open(uint64_t now) {
    if (wanted_) return;
    wanted_ = true;
    dial_at_ = beg_at_ = now;
    pump(now);
}
void ClientLink::close(uint64_t now) {
    leave(now, "");
    drop(nullptr);
    if (phase_ != Down) cut = soon_ = true;
    wanted_ = false;
}
void ClientLink::passport(uint64_t now, std::string bytes, uint64_t lives_ms) {
    if (bytes.empty() || bytes.size() > 512) return;
    passport_ = std::move(bytes);
    passport_until_ = lives_ms ? now + lives_ms : UINT64_MAX;
    renew_at_ = lives_ms ? now + lives_ms / 4 * 3 : UINT64_MAX;
    show_ = true;
    pump(now);
}
void ClientLink::voice(uint64_t now, std::string permit) {
    if (permit.empty() || permit.size() > 256) return;
    permit_ = std::move(permit);
    voice_due_ = true;
    pump(now);
}

bool ClientLink::dial(uint64_t now) {
    if (!wanted_ || phase_ != Down || now < dial_at_ || passport_.empty() || now >= passport_until_) return false;
    phase_ = Dialing;
    heard_at_ = called_at_ = now;
    return true;
}
void ClientLink::connected(uint64_t now) {
    if (phase_ != Dialing || cut) return;
    phase_ = Greeting;
    heard_at_ = now;
    hello_at_ = now + kRenew;
    show_ = false;
    client_up::Hello m;
    m.contract = kContract;
    m.passport = passport_;
    out.push_back(encode(m));
}
void ClientLink::disconnected(uint64_t now) {
    if (phase_ == Down) return;
    if (phase_ == Up && now >= up_at_ + kSteady) tries_ = 0;
    // Tout le monde revient en même temps quand le Royaume redémarre : chacun tire son moment au hasard.
    const uint64_t rest = soon_ ? 0 : spread(kNear, std::min(kFar, uint64_t(2000) << std::min(tries_, 3u)));
    if (!soon_) ++tries_;
    dial_at_ = now + rest + pause_;
    hush();
    if (wanted_ && !soon_) tell(Event::Offline, reason_).until = dial_at_;
    phase_ = Down;
    cut = entered_ = playing_ = soon_ = false;
    pause_ = 0;
    reason_.clear();
    out.clear();
    for (auto& r : asked_) r.flying = false, r.due = 0;
}

struct ClientLink::Ear {
    ClientLink& link;
    uint64_t now;
    template <class M> void operator()(const M& m) { link.on(now, m); }
};

void ClientLink::receive(uint64_t now, std::string_view bytes) {
    if (phase_ < Greeting || cut) return;
    heard_at_ = now;
    const uint8_t tag = bytes.empty() ? 255 : uint8_t(bytes[0]);
    if ((phase_ == Greeting) != (tag == client_down::Welcome::kTag) && tag != client_down::Closed::kTag) cut = true;
    else if (!client_down::decode(bytes, Ear{*this, now})) cut = true;
    pump(now);
}

void ClientLink::tick(uint64_t now) {
    if (now > called_at_ + kGap) heard_at_ += now - called_at_;
    called_at_ = now;
    if (phase_ != Down && now >= heard_at_ + (phase_ == Dialing ? kDial : phase_ == Greeting ? kGreet : kSilence)) cut = true;
    pump(now);
}

// ---------------------------------------------------------------- ce qui part

// Tout ce qui attend son heure. Appelé après chaque nouvelle et à chaque battement.
void ClientLink::pump(uint64_t now) {
    for (size_t i = 0; i < asked_.size();) {
        if (now < asked_[i].until) { ++i; continue; }
        const Request r = std::move(asked_[i]);
        asked_.erase(asked_.begin() + ptrdiff_t(i));
        give_up(r);
    }
    if (wanted_ && now >= beg_at_ && (passport_.empty() || now >= renew_at_)) {
        beg_at_ = now + kBeg;
        tell(Event::Passport);
    }
    if (phase_ != Up || cut) return;
    if (show_ && now >= hello_at_) {
        client_up::Hello m;
        m.contract = kContract;
        m.passport = passport_;
        out.push_back(encode(m));
        hello_at_ = now + kRenew;
        show_ = false;
    }
    if (now >= ping_at_) {
        client_up::Ping m;
        m.t = uint32_t(now);
        out.push_back(encode(m));
        ping_at_ = now + kPing;
    }
    // Sur une connexion neuve, redire qui joue. Ensuite, demander une place tant que rien ne tient le corps.
    landing_ = landing_ && now < landing_until_;
    if (!who_.empty() && !(playing_ && (game_ || landing_)) && now >= enter_at_ && !late(now, Enter)) {
        spend(now, Enter);
        client_up::Enter m;
        m.who = who_;
        out.push_back(encode(m));
        enter_at_ = now + kEnter + spread(0, kEnter / 4);
        entered_ = true;
    }
    if (voice_due_ && playing_ && !late(now, Voice)) {
        spend(now, Voice);
        client_up::Voice m;
        m.permit = permit_;
        out.push_back(encode(m));
        voice_due_ = false;
    }
    size_t flying = 0;
    for (auto& r : asked_) flying += r.flying;
    for (auto& r : asked_) {
        const bool mine = r.hero.empty() || (playing_ && r.hero == who_);
        if (!mine || now < r.due || (!r.flying && flying >= kFlight) || late(now, r.pace)) continue;
        spend(now, r.pace);
        out.push_back(r.bytes);
        flying += !r.flying;
        r.flying = r.sent = true;
        r.due = now + kDeaf;
    }
}

// ---------------------------------------------------------------- demandes

void ClientLink::finish(const Request& r, bool sure, bool ok, Value value, std::string text) {
    Event& e = tell(r.n ? Event::Answer : Event::Done, std::move(text));
    e.id = r.id;
    e.n = r.n;
    e.what = r.what;
    e.ok = ok;
    e.sure = sure;
    e.value = std::move(value);
}
// Partie au moins une fois, elle est peut-être faite : l'écran doit relire avant de proposer de recommencer.
void ClientLink::give_up(const Request& r) {
    finish(r, !r.sent, false, {}, r.sent ? "Pas de réponse du royaume. Vérifie avant de recommencer." : "La demande n’est pas partie.");
}
void ClientLink::drop(const std::string* hero) {
    std::vector<Request> gone;
    for (auto& r : asked_) if (!hero || r.hero == *hero) gone.push_back(r);
    asked_.erase(std::remove_if(asked_.begin(), asked_.end(), [&](const Request& r) { return !hero || r.hero == *hero; }), asked_.end());
    for (auto& r : gone) give_up(r);
}
bool ClientLink::keep(uint64_t now, Request r) {
    const bool account = of_account(r.what);
    if (r.bytes.empty() || r.bytes.size() > kBytes || (!account && who_.empty())) return false;
    if (!account) r.hero = who_;
    asked_.push_back(std::move(r));
    pump(now);
    return true;
}
std::string ClientLink::act(uint64_t now, const std::string& command, std::vector<Value> args) {
    size_t acts = 0;
    for (auto& r : asked_) acts += !r.n;
    if (!opened_ || acts >= kKept) return {};
    client_up::Act m;
    m.key = std::to_string(day(now)) + ":" + session_ + "-" + base36(++made_);
    m.command = command;
    m.args = std::move(args);
    Request r;
    r.id = m.key;
    r.what = command;
    r.bytes = encode(m);
    r.pace = command == "hero.create" ? Create : Act;
    r.until = now + kAct;
    return keep(now, std::move(r)) ? m.key : std::string();
}
uint32_t ClientLink::ask(uint64_t now, const std::string& view, std::vector<Value> args) {
    size_t pages = 0;
    for (auto& r : asked_) pages += r.n != 0;
    if (pages >= kKept) return 0;
    client_up::Ask m;
    m.n = ++pages_ ? pages_ : ++pages_;
    m.view = view;
    m.args = std::move(args);
    Request r;
    r.n = m.n;
    r.what = view;
    r.bytes = encode(m);
    r.pace = view == "hero.name" ? Name : Ask;
    r.until = now + kPage;
    return keep(now, std::move(r)) ? m.n : 0;
}

bool ClientLink::send(uint64_t now, Class c, const char* what, std::string bytes) {
    std::string why;
    if (phase_ != Up || cut || !playing_) why = "Le royaume ne répond pas encore. Réessaie dans un instant.";
    else if (bytes.empty() || bytes.size() > kBytes) why = "Ce message est trop long, ou illisible.";
    else if (const uint64_t ms = late(now, c)) why = "Doucement : réessaie dans " + std::to_string((ms + 999) / 1000) + " s.";
    if (!why.empty()) {
        tell(Event::Refused, std::move(why)).what = what;
        return false;
    }
    spend(now, c);
    out.push_back(std::move(bytes));
    return true;
}
bool ClientLink::say(uint64_t now, Channel channel, const std::string& to, const std::string& text) {
    client_up::Say m;
    m.channel = channel;
    m.to = to;
    m.text = text;
    return send(now, channel == Channel::Trade ? Trade : Say, "say", encode(m));
}
bool ClientLink::party(uint64_t now, PartyAct act, const std::string& who) {
    client_up::Party m;
    m.act = act;
    m.who = who;
    return send(now, Party, "party", encode(m));
}
bool ClientLink::report(uint64_t now, const std::string& who, Blame blame, const std::string& text) {
    client_up::Report m;
    m.who = who;
    m.blame = blame;
    m.text = text;
    return send(now, Report, "report", encode(m));
}
bool ClientLink::join(uint64_t now) { return send(now, Join, "join", encode(client_up::Join{})); }

// ---------------------------------------------------------------- personnage

void ClientLink::enter(uint64_t now, const std::string& who) {
    if (who.empty() || who.size() > 24 || who == who_) return;
    leave(now, "");
    who_ = who;
    confirmed_ = false;
    patience_ = 0;
    enter_at_ = now;
    pump(now);
}
void ClientLink::lobby(uint64_t now) { leave(now, ""); }

// Un compte ne change pas de personnage en cours de connexion : il dit au revoir, et la suivante s'ouvre aussitôt.
void ClientLink::leave(uint64_t now, std::string why) {
    if (who_.empty()) return;
    const std::string who = std::move(who_);
    who_.clear();
    drop(&who);
    if (confirmed_) leaving_until_ = now + kLeaving;
    if (phase_ == Up && !cut && (entered_ || playing_)) {
        out.push_back(encode(client_up::Leave{}));
        cut = soon_ = true;
    }
    confirmed_ = playing_ = game_ = landing_ = false;
    hush();
    tell(Event::Lobby, std::move(why));
}
// Le Royaume a repris la place, ou va le faire : l'écran n'a pas à y penser pour que le micro se ferme.
void ClientLink::hush() {
    if (voiced_) tell(Event::Voiceless).off = VoiceOff::Away;
    voiced_ = false;
}
void ClientLink::game_up(uint64_t, uint64_t seat) {
    if (seat != seat_ || who_.empty()) return;
    game_ = true;
    landing_ = false;
}
void ClientLink::game_down(uint64_t now, uint64_t seat) {
    if (seat != seat_ || who_.empty() || !(game_ || landing_)) return;
    game_ = landing_ = false;
    enter_at_ = now + spread(100, 1000);
}

// ---------------------------------------------------------------- ce que dit le Royaume

void ClientLink::on(uint64_t now, const client_down::Welcome& m) {
    phase_ = Up;
    up_at_ = now;
    opened_ = std::max<uint64_t>(m.opened_ms, 1);
    clock_ = m.server_ms - now;  // à un demi-trajet près ; le premier `pong` corrige
    best_at_ = 0;
    ping_at_ = enter_at_ = now;
    // Un compte n'a qu'une connexion à la fois, et l'heure du Royaume ne recule pas : même avec un mauvais hasard, deux jeux du
    // même compte ne portent jamais le même numéro.
    if (session_.empty()) session_ = base36(m.server_ms) + "-" + base36(salt_ & 0xFFFFFFFF);
    tell(Event::Online);
}
void ClientLink::on(uint64_t, const client_down::Playing& m) {
    if (m.who != who_ || who_.empty()) {
        // Un accord arrivé après un refus : le Royaume tient quelqu'un que ce joueur ne joue pas. On le lui rend, et on revient.
        out.push_back(encode(client_up::Leave{}));
        cut = true;
        return;
    }
    if (playing_) return;  // redit : cette connexion le savait déjà
    playing_ = confirmed_ = true;
    voice_due_ = !permit_.empty();
    Event& e = tell(Event::Playing);
    e.who = m.who;
    e.name = m.name;
}
void ClientLink::on(uint64_t now, const client_down::Seat& m) {
    if (!playing_) return;
    if (!plain(m.address)) { cut = true; return; }
    game_ = false;
    landing_ = true;
    landing_until_ = now + m.lives_ms;  // d'ici là, c'est à l'hôte de dire si la porte s'est ouverte
    patience_ = 0;
    Event& e = tell(Event::Seat);
    e.n = ++seat_;
    e.until = landing_until_;
    e.region = m.region;
    e.layer = m.layer;
    e.address = m.address;
    e.port = m.port;
    e.ticket = m.ticket;
    e.key = m.key;
}
void ClientLink::on(uint64_t now, const client_down::Wait& m) {
    if (who_.empty()) return;
    if (m.why == Delay::Outside) game_ = landing_ = false;
    enter_at_ = now + (m.why == Delay::Outside ? spread(500, 1500) : kHeld);
    Event& e = tell(Event::Wait);
    e.delay = m.why;
    e.place = m.place;
}
void ClientLink::on(uint64_t now, const client_down::Placed& m) {
    if (!playing_) return;
    patience_ = 0;
    if (!game_ && !landing_) enter_at_ = now;  // son corps est là-bas, mais personne ne le tient
    Event& e = tell(Event::Placed);
    e.region = m.region;
    e.layer = m.layer;
}
void ClientLink::on(uint64_t, const client_down::Done& m) {
    for (size_t i = 0; i < asked_.size(); ++i) {
        if (asked_[i].n || asked_[i].id != m.key) continue;
        const Request r = std::move(asked_[i]);
        asked_.erase(asked_.begin() + ptrdiff_t(i));
        finish(r, true, m.ok, m.result, m.why);
        return;
    }
}
void ClientLink::on(uint64_t now, const client_down::Again& m) {
    for (auto& r : asked_) {
        if (r.n || r.id != m.key) continue;
        r.flying = false;
        r.due = now + m.wait_ms + spread(0, 250);
    }
}
void ClientLink::on(uint64_t, const client_down::Answer& m) {
    for (size_t i = 0; i < asked_.size(); ++i) {
        if (!m.n || asked_[i].n != m.n) continue;
        const Request r = std::move(asked_[i]);
        asked_.erase(asked_.begin() + ptrdiff_t(i));
        finish(r, true, m.ok, m.result, m.why);
        return;
    }
}
void ClientLink::on(uint64_t, const client_down::Heard& m) {
    Event& e = tell(Event::Heard, m.text);
    e.channel = m.channel;
    e.who = m.who;
    e.name = m.name;
    e.to = m.to;
    e.at_ms = m.at_ms;
}
void ClientLink::on(uint64_t, const client_down::Party& m) {
    Event& e = tell(Event::Party);
    e.who = m.leader;
    e.members = m.members;
}
void ClientLink::on(uint64_t, const client_down::Invited& m) {
    Event& e = tell(Event::Invited);
    e.who = m.who;
    e.name = m.name;
}
void ClientLink::on(uint64_t, const client_down::Notice& m) { tell(Event::Notice, m.text).tone = m.kind; }
void ClientLink::on(uint64_t, const client_down::News& m) {
    Event& e = tell(Event::News);
    e.what = m.kind;
    e.value = m.value;
}
void ClientLink::on(uint64_t now, const client_down::Refused& m) {
    if (m.what == "hello") {  // ce passeport ne prolonge rien : il en faut un autre
        renew_at_ = 0;
        beg_at_ = std::max(beg_at_, now + kRenew);
        return;
    }
    tell(Event::Refused, m.why).what = m.what;
    if (m.what != "enter" || who_.empty()) return;
    entered_ = false;
    // Déjà en jeu, ou l'autre personnage sort encore du monde : on insiste un moment. Sinon, la réponse est non.
    if (confirmed_ && !patience_) patience_ = now + kPatience;
    if (now < (confirmed_ ? patience_ : leaving_until_)) enter_at_ = now + spread(2000, 5000);
    else leave(now, m.why);
}
void ClientLink::on(uint64_t, const client_down::Voice& m) {
    if (!playing_) return;
    if (!plain(m.address)) { cut = true; return; }
    voiced_ = true;
    Event& e = tell(Event::Voice);
    e.n = m.seat;
    e.key = m.key;
    e.address = m.address;
    e.port = m.port;
}
void ClientLink::on(uint64_t, const client_down::Voiceless& m) {
    if (!playing_) return;
    voiced_ = false;
    tell(Event::Voiceless).off = m.why;
}
void ClientLink::on(uint64_t now, const client_down::Pong& m) {
    const uint32_t trip = uint32_t(now) - m.t;
    if (trip > 60000) return;
    rtt_ = rtt_ ? (rtt_ * 7 + trip) / 8 : trip;
    if (best_at_ && trip > best_ && now < best_at_ + kClock) return;
    best_ = trip;
    best_at_ = now;
    clock_ = m.server_ms + trip / 2 - now;
}
void ClientLink::on(uint64_t now, const client_down::Closed& m) {
    cut = true;
    reason_ = m.text;
    switch (m.why) {
        case End::Flood: pause_ = kFlood; break;
        case End::Passport:
            if (show_) break;  // un autre est arrivé entre-temps, et n'a pas encore servi
            passport_.clear();
            beg_at_ = now;
            break;
        // Revenir seul ne servirait à rien ; et deux appareils du même compte se chasseraient sans fin.
        case End::Contract: case End::Elsewhere: case End::Expelled: {
            wanted_ = false;
            leave(now, m.text);
            drop(nullptr);
            tell(Event::Ended, m.text).end = m.why;
            break;
        }
        default: break;
    }
}

}  // namespace aelyra::net
