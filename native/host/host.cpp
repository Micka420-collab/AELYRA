#include "host.h"

#include <algorithm>
#include <cmath>
#include <sstream>

#include "../net/sha256.h"

namespace aelyra::host {

using net::Value;

namespace {

constexpr double kCell = 120, kReach = 4, kVoice = 15, kSight = 60, kParty = 30, kStir = .5;
constexpr uint64_t kSilence = 5000, kLull = 5000, kRecall = 4000;
// Qui se débranche après un coup reste vingt secondes dans le monde. À terre, on attend cinq secondes avant de renoncer, et l'on
// renonce de soi-même à quarante-cinq. La route vers un refuge reste ouverte une minute au Royaume : un peu moins, vue d'ici.
constexpr uint64_t kLinger = 20000, kRise = 5000, kGiveUp = 45000, kRoad = 55000, kAgain = 3000;
constexpr const char* kPlay = "aelyra/1 partie.";

std::string base36(uint64_t n) {
    std::string s;
    do s.insert(s.begin(), "0123456789abcdefghijklmnopqrstuvwxyz"[n % 36]); while (n /= 36);
    return s;
}
double apart(double ax, double ay, double bx, double by) { return std::hypot(ax - bx, ay - by); }
Value point(const Spot& at) { return Value::list({Value::of(at.x), Value::of(at.y), Value::of(at.z)}); }
Value texts(const std::vector<std::string>& list) {
    std::vector<Value> out;
    for (auto& s : list) out.push_back(Value::of(s));
    return Value::list(std::move(out));
}

}  // namespace

Host::Host(const Library& library, const std::map<std::string, Land>& lands, const Settings& s, uint64_t boot, std::function<uint64_t()> dice)
    : link(s.zone, boot, "127.0.0.1", s.port, s.slots, s.regions, s.past), library_(library), lands_(lands), settings_(s), boot_(boot), dice_(std::move(dice)) {
    for (auto& voie : library.voies) voies_[voie.second] = voie.first;
}

size_t Host::bodies() const {
    size_t n = 0;
    for (auto& f : fields_) n += f.second.realm->bodies().size();
    return n;
}

std::vector<std::string> Host::crowd(uint64_t scene) const {
    std::vector<std::string> names;
    for (auto& p : players_) if (p.second.scene == scene) names.push_back(p.first);
    return names;
}

// ---------------------------------------------------------------- le Royaume

void Host::receive(uint64_t now, std::string_view bytes) {
    link.receive(now, bytes);
    if (const net::VoicePost& post = link.voice(); post.seat) voice.open(now, post.seat, post.key);
    else voice.close();
    obey(now);
}

void Host::obey(uint64_t now) {
    while (!link.orders.empty()) {
        std::vector<net::Order> todo;
        todo.swap(link.orders);
        for (auto& o : todo) order(now, o);
    }
}

void Host::order(uint64_t now, const net::Order& o) {
    using Kind = net::Order::Kind;
    auto me = players_.find(o.who);
    switch (o.kind) {
        case Kind::Open:
            if (open(now, o.scene, o)) link.opened(now, o.scene);
            return;
        case Kind::Close:
            fields_.erase(o.scene);
            link.closed(now, o.scene);
            return;
        case Kind::Leave: {
            if (me == players_.end()) {  // le moteur n'en a pas voulu : son dossier repart comme il est venu
                errors.push_back("départ sans corps : " + o.who);
                if (const net::Body* b = link.find(o.who)) link.left(now, o.who, b->dossier.state);
                return;
            }
            Player& p = me->second;
            Field& f = fields_.at(p.scene);
            // À terre, seule la règle emmène ailleurs ; mais qui ferme son jeu s'en va quand même.
            const bool busy = p.fell ? o.exit == net::Exit::Asked && !p.led : f.realm->fighting(p.id) || f.stage == Field::Fighting;
            if (!o.forced && busy) {
                const std::string why = p.fell ? "Tu es à terre." : "Tu te bats encore.";
                link.stays(now, o.who, why);
                refuse(p, why);
                return;
            }
            if (p.fell && !p.fall) fall(now, o.who, p);  // partir à terre ne sauve pas ses affaires
            std::string state = dossier(p);
            remove(o.who, o.exit == net::Exit::Asked ? "passage" : "départ");
            link.left(now, o.who, std::move(state));
            return;
        }
        case Kind::Refused:
            if (me == players_.end()) return;
            if (me->second.led) { me->second.led = false; me->second.retry = now + kAgain; }
            else refuse(me->second, o.why);
            return;
        case Kind::Hero:  // sa fiche revient du grand livre
            if (const net::Body* b = me == players_.end() ? nullptr : link.find(o.who)) {
                Player& p = me->second;
                // Le niveau se gagne là-bas et s'applique ici, sans rien répondre : un niveau que ce moteur refuserait se redirait sans fin.
                std::string error;
                if (b->hero.level > p.level) {
                    const Hero* h = fields_.at(p.scene).realm->hero(p.id);
                    if (h && fields_.at(p.scene).realm->raise(h->record->key, b->hero.level, error)) p.level = b->hero.level;
                    if (!error.empty()) errors.push_back(o.who + " : " + error);
                }
                // Ce que la personne tient en main, lui, l'emporte sur la fiche : on le redit.
                if (b->hero.school != p.class_id || b->hero.voie != library_.voies.at(p.voie)) sheet(now, o.who, p);
            }
            return;
        case Kind::Listen: {
            std::vector<std::string> near;
            if (me != players_.end()) {
                const Field& f = fields_.at(me->second.scene);
                const Body* a = f.realm->body(me->second.id);
                for (auto& p : players_) {
                    const Body* b = p.second.scene == me->second.scene ? f.realm->body(p.second.id) : nullptr;
                    if (a && b && apart(a->at.x, a->at.y, b->at.x, b->at.y) <= kVoice) near.push_back(p.first);
                }
            }
            link.ears(uint32_t(o.n), std::move(near));
            return;
        }
        case Kind::Noted: noted(now, o); return;
        case Kind::World:
            if (o.what == "ledger" && o.value.integer != ledger_) {
                ledger_ = o.value.integer;
                for (auto& p : players_) introduce(now, p.first, p.second);
            }
            return;
        case Kind::Ties: return;
    }
}

bool Host::open(uint64_t now, uint64_t scene, const net::Order& o) {
    Field f;
    f.region = o.region;
    f.run = o.run;
    aelyra::Host engine;
    engine.dice = [this] { return uint32_t(dice_()); };
    f.realm = std::make_unique<Realm>(library_, uint32_t(o.seed), std::move(engine));
    // L'heure du Royaume, la même pour toutes les couches : la nuit y tombe partout au même instant, et n'entre pas dans un donjon.
    f.realm->epoch = double(link.server_now(now)) / 1000;
    f.realm->sky = settings_.sky && o.run.empty();
    std::string error;
    if (auto land = lands_.find(o.region); land != lands_.end()) {
        f.zones = land->second.zones;
        for (size_t i = 0; i < land->second.doors.size(); ++i) f.doors.push_back({land->second.doors[i], -15, float(7 * (int(i) - int(land->second.doors.size() / 2)))});
    }
    // La première tranche jouable du fil C++ : Tovan, le coffre, la porte et trois crabes.
    if (!f.zones.empty() && f.zones[0] == "orea_quay" && !f.realm->settle("first_steps", error)) errors.push_back(error);
    std::vector<Camp> wild, close;  // toutes les espèces de la région, et celles de la zone d'arrivée
    for (auto& row : library_.creatures) {
        const auto cell = std::find(f.zones.begin(), f.zones.end(), row.second.zone);
        Camp c;
        c.key = "camp";
        c.creature = row.first;
        c.zone = row.second.zone;
        c.x = kCell * double(cell - f.zones.begin());
        c.radius = 6;
        c.count = 3;
        std::string peaceful;
        if (cell == f.zones.end() || row.second.disposition == "friendly" || !library_.valid(c, peaceful)) continue;
        wild.push_back(c);
        if (cell == f.zones.begin()) close.push_back(c);
    }
    // Une moitié près de l'arrivée, où se presse la foule d'un essai ; l'autre partout ailleurs. Jamais du côté des portes : on doit
    // pouvoir semer une bête pour partir.
    for (int i = 0; i < settings_.beasts / 3 && !wild.empty(); ++i) {
        const auto& kinds = i % 2 && !close.empty() ? close : wild;
        Camp c = kinds[size_t(i / 2) % kinds.size()];
        c.key += "_" + std::to_string(i);
        const double turn = 3.1416 * (std::fmod(.618 * i, 1) - .5);
        c.x += (25 + 3 * (i % 10)) * std::cos(turn);
        c.y += (25 + 3 * (i % 10)) * std::sin(turn);
        if (!f.realm->add(c, error)) errors.push_back(error);
    }
    fields_[scene] = std::move(f);
    return true;
}

// ---------------------------------------------------------------- arriver, partir

std::string Host::dossier(const Player& p) const {
    const Field& f = fields_.at(p.scene);
    const Body* b = f.realm->body(p.id);
    std::ostringstream s;
    s << "2 " << p.class_id << ' ' << p.voie << ' ' << p.kills << ' ' << (f.run.empty() && !p.fell ? f.region : "-") << ' ' << (b ? b->at.x : 0) << ' ' << (b ? b->at.y : 0);
    return s.str();
}

void Host::enter(uint64_t now, Address from, const net::play_up::Enter& m) {
    for (auto& p : players_)
        if (p.second.at == from && p.second.nonce == m.nonce) return inside(p.second);  // la première réponse s'est perdue
    net::Digest key;
    const bool known = link.key_of(now, m.ticket, key);
    if (!known || !net::same(m.mac, net::hmac(key, {{kPlay, 16}, net::view(m.ticket), net::view(m.nonce)}))) {
        ++count.forged;
        return say(from, net::play_down::Refused{"Ticket inconnu, périmé ou déjà servi."});
    }
    net::Arrival a;
    if (!link.arrive(now, m.ticket, a)) return;
    Player& p = players_[a.who];
    if (!a.fresh) say(p.at, net::play_down::Out{"Une autre connexion a pris la place."});
    tokens_.erase(p.token);
    if (a.fresh) {
        Field& f = fields_.at(a.body->scene);
        const net::Hero& card = a.body->hero;
        std::string version, region;
        double x = 0, y = 0;
        p = Player();
        p.scene = a.body->scene;
        // Son dossier dit ce qu'elle tenait en main au dernier moment. Sans dossier, elle commence : sa fiche dit avec quoi. Le niveau
        // ne vient que de la fiche : aucune zone ne se le passe à une autre.
        std::istringstream s(a.body->dossier.state);
        if (!(s >> version >> p.class_id >> p.voie >> p.kills >> region >> x >> y) || version != "2") {
            p.class_id = card.school;
            p.voie = voies_[card.voie];
            p.kills = 0;
            region.clear();
        }
        p.level = std::max<int>(1, card.level);
        // Par une porte, on arrive devant elle ; par une règle, dans la zone qu'elle dit ; sinon là où l'on était, dans la même région.
        Spot at;
        const std::string& door = a.body->door;
        const auto way = std::find_if(f.doors.begin(), f.doors.end(), [&](const net::Door& d) { return d.id == door; });
        if (way != f.doors.end()) at = {way->x + 2.0, way->y, 0};
        else if (door.compare(0, 7, "refuge:") == 0) at = place(f, door.substr(7));
        else if (region == f.region && f.run.empty()) at = {x, y, 0};
        else at = {double(dice_() % 1600) / 100 - 8, double(dice_() % 1600) / 100 - 8, 0};
        p.id = join(f, a.who.substr(2), p, card.name, at);
        if (!p.id) {
            players_.erase(a.who);
            return link.quit(now, a.who);
        }
        introduce(now, a.who, p);
        link.keep(now, a.who, dossier(p));  // une première copie tout de suite : une panne dans la minute ne rend pas à zéro
        ++count.entered;
    }
    p.at = from;
    p.nonce = m.nonce;
    p.heard = now;
    p.token = dice_();
    p.asked = p.seq = 0;
    p.told.clear();
    p.door = false;
    p.dx = p.dy = 0;
    tokens_[p.token] = a.who;
    inside(p);
    obey(now);
}

// Le moteur garde la fiche de qui est déjà passé dans cette scène. Si la personne a changé d'arme ou de voie ailleurs entre-temps,
// cette fiche-là est fausse : son dossier fait foi, et on en ouvre une autre.
Id Host::join(Field& f, std::string key, Player& p, const std::string& name, const Spot& at) {
    Realm& realm = *f.realm;
    const Record* old = realm.record(key);
    while (old && (old->class_id != p.class_id || old->story.voie != p.voie || old->level > p.level)) old = realm.record(key += '\'');
    realm.shrine = at;  // partie à terre, elle se relève ici
    std::string error;
    const Id id = realm.join({key, name, p.class_id, p.voie, p.level}, at, false, error);
    if (id && old && old->level < p.level) realm.raise(key, p.level, error);
    if (id && settings_.arsenal) {
        const Record& r = *realm.hero(id)->record;
        for (auto& kit : library_.starters)
            if (auto arm = kit.second.find("weapon"); arm != kit.second.end() && !realm.ledger.count(r.bag(), arm->second) && !realm.ledger.count(r.worn(), arm->second))
                realm.ledger.apply({{"", r.bag(), arm->second, 1, "arsenal"}}, error);
    }
    realm.shrine = {};
    if (!error.empty()) errors.push_back(key + " : " + error);
    return id;
}

// Pose quelqu'un ailleurs dans sa scène, debout. Le moteur ne déplace personne d'un coup : on l'en retire, puis on l'y remet.
void Host::put(Player& p, const Spot& at) {
    Field& f = fields_.at(p.scene);
    const Record& r = *f.realm->hero(p.id)->record;
    const std::string key = r.key, name = r.name;
    f.realm->leave(p.id);
    p.id = join(f, key, p, name, at);
    p.fell = p.fall = 0;
    p.dx = p.dy = 0;
    inside(p);
}

// Le grand livre ne devine rien : on lui dit l'école, le niveau et la voie d'abord, puis la zone au prochain relevé.
void Host::introduce(uint64_t now, const std::string& who, Player& p) {
    sheet(now, who, p);
    p.zone.clear();
}

void Host::sheet(uint64_t now, const std::string& who, Player& p) {
    fact(now, who, "sheet", {Value::of(p.class_id), Value::of(p.level), Value::of(library_.voies.at(p.voie))});
}

void Host::inside(const Player& p) {
    const Field& f = fields_.at(p.scene);
    say(p.at, net::play_down::Inside{p.token, p.id, f.region, f.run, f.doors});
}

void Host::remove(const std::string& who, const char* why) {
    auto it = players_.find(who);
    say(it->second.at, net::play_down::Out{why});
    fields_.at(it->second.scene).realm->leave(it->second.id);
    tokens_.erase(it->second.token);
    players_.erase(it);
}

// ---------------------------------------------------------------- ce que demande un joueur

void Host::datagram(uint64_t now, Address from, std::string_view bytes) {
    // Un joueur ne nomme que sa connexion, jamais son personnage : le nom vient du ticket.
    const auto mine = [&](uint64_t token) -> std::pair<const std::string, Player>* {
        auto t = tokens_.find(token);
        if (t == tokens_.end()) return nullptr;
        auto p = players_.find(t->second);
        if (p == players_.end() || p->second.at != from) return nullptr;
        p->second.heard = now;
        return &*p;
    };
    struct Ear {
        Host& host;
        uint64_t now;
        Address from;
        const decltype(mine)& find;
        void operator()(const net::play_up::Enter& m) { host.enter(now, from, m); }
        void operator()(const net::play_up::Move& m) {
            auto p = find(m.token);
            if (!p || int32_t(m.seq - p->second.seq) <= 0) return;  // un datagramme en retard ne ramène pas en arrière
            p->second.seq = m.seq;
            p->second.dx = m.dx;
            p->second.dy = m.dy;
        }
        void operator()(const net::play_up::Cast& m) {
            auto p = find(m.token);
            if (!p) return;
            Realm& realm = *host.fields_.at(p->second.scene).realm;
            const Unit* u = realm.unit(p->second.id);
            if (u && m.slot < u->stats.abilities.size()) realm.cast(p->second.id, u->stats.abilities[m.slot].id, m.target);
        }
        void operator()(const net::play_up::Ask& m) { if (auto p = find(m.token)) host.ask(now, p->first, p->second, m); }
        void operator()(const net::play_up::Bye& m) { if (auto p = find(m.token)) host.link.quit(now, p->first); }
    };
    net::play_up::decode(bytes, Ear{*this, now, from, mine});
    obey(now);
}

void Host::tell(Player& p, uint32_t n, bool ok, Value result, const std::string& why) {
    net::play_down::Told m{n, ok, std::move(result), net::clip(why, 240)};
    std::string bytes = net::encode(m);
    if (bytes.empty() || bytes.size() > 1200) bytes = net::encode(net::play_down::Told{n, ok, Value(), m.why});  // tient dans un datagramme
    if (n == p.asked) p.told = bytes;
    out.push_back({p.at, std::move(bytes)});
}

void Host::refuse(Player& p, const std::string& why) {
    if (p.door) tell(p, p.asked, false, Value(), why);
    p.door = false;
}

void Host::ask(uint64_t now, const std::string& who, Player& p, const net::play_up::Ask& m) {
    if (int32_t(m.n - p.asked) < 0 || !m.n) return;
    if (m.n == p.asked) {  // redemandé : la réponse s'est perdue, ou n'est pas encore là
        if (!p.told.empty()) out.push_back({p.at, p.told});
        return;
    }
    p.asked = m.n;
    p.told.clear();
    Field& f = fields_.at(p.scene);
    const Body* me = f.realm->body(p.id);
    const auto text = [&](size_t i) { return i < m.args.size() && m.args[i].kind == Value::Text ? m.args[i].text : std::string(); };
    if (m.verb == "door") {
        if (p.fell || !p.wake.empty()) return tell(p, m.n, false, Value(), p.fell ? "Tu es à terre." : "Un passage est déjà en cours.");
        const std::string door = text(0);
        const auto at = std::find_if(f.doors.begin(), f.doors.end(), [&](const net::Door& d) { return d.id == door; });
        std::string why;
        if (at != f.doors.end() && (!me || apart(me->at.x, me->at.y, at->x, at->y) > kReach)) return tell(p, m.n, false, Value(), "Trop loin de la porte.");
        p.door = link.door(now, who, door, why);
        if (!p.door) tell(p, m.n, false, Value(), why);
        return;
    }
    if (m.verb == "do") {
        const auto ties = link.find(who);
        std::vector<std::string> near;
        for (auto& o : players_) {
            const auto other = o.second.scene == p.scene && o.first != who ? link.find(o.first) : nullptr;
            const Body* b = other && ties && ties->ties.party && other->ties.party == ties->ties.party ? f.realm->body(o.second.id) : nullptr;
            if (b && me && apart(me->at.x, me->at.y, b->at.x, b->at.y) <= kParty) near.push_back(o.first);
        }
        p.doing = text(0);
        p.fact = fact(now, who, "do", {Value::of(p.doing), m.args.size() > 1 ? m.args[1] : Value::list({}), texts(near), point(me ? me->at : Spot())});
        if (!p.fact) tell(p, m.n, false, Value(), "Ce serveur ne peut pas le transmettre. Réessaie.");
        return;
    }
    if (m.verb == "rise") {  // on ne se relève pas sur place : dans un donjon le combat décide, ailleurs c'est renoncer à être relevé
        const char* why = !f.run.empty() ? "Le combat n’est pas fini." : !p.fell ? "Tu es déjà debout." : now < p.fell + kRise ? "Encore un instant." : nullptr;
        if (!why && !p.fall) fall(now, who, p);
        return tell(p, m.n, !why, Value(), why ? why : "");
    }
    if (m.verb == "fiche") {  // ce que ce serveur croit savoir de la personne : les essais le comparent d'un serveur à l'autre
        const Hero* h = f.realm->hero(p.id);
        return tell(p, m.n, true, texts({p.class_id, library_.voies.at(p.voie), std::to_string(h ? h->record->level : 0), std::to_string(p.kills)}), "");
    }
    if (m.verb == "regard") {  // ce que l'on voit de quelqu'un que l'on a sous les yeux. Dans Unreal, cela se réplique avec le corps
        const Body* there = m.args.empty() ? nullptr : f.realm->body(Id(m.args[0].integer));
        for (auto& o : players_) {
            const net::Body* b = there && o.second.scene == p.scene && o.second.id == there->id ? link.find(o.first) : nullptr;
            if (!b || !me || apart(me->at.x, me->at.y, there->at.x, there->at.y) > kSight) continue;
            return tell(p, m.n, true, Value::map({{"name", Value::of(b->hero.name)}, {"body", Value::of(b->hero.body)}, {"school", Value::of(o.second.class_id)}, {"level", Value::of(o.second.level)}, {"seen", b->hero.seen}}), "");
        }
        return tell(p, m.n, false, Value(), "Tu ne vois personne là.");
    }
    std::vector<std::string> args;
    for (size_t i = 0; i < m.args.size(); ++i) args.push_back(text(i));
    const Reply r = f.realm->request(p.id, m.verb, args);
    if (r.ok && m.verb == "answer" && args.size() == 3) p.picks[args[0]].push_back(args[2]);
    tell(p, m.n, r.ok, Value::of(r.what), r.why);
}

// ---------------------------------------------------------------- un pas de jeu

void Host::step(uint64_t now, uint32_t tick_p95_us) {
    ++tick_;
    link.tick(now, tick_p95_us);
    obey(now);
    for (auto& p : players_) {
        Player& me = p.second;
        if (me.token && now >= me.heard + kSilence) {
            me.dx = me.dy = 0;
            // Sans effet s'il l'est déjà. Couper son jeu en plein combat, ou juste après un coup, n'est pas une fuite.
            link.lost(now, p.first, me.fell || (me.blow && now < me.blow + kLinger) || fields_.at(me.scene).realm->fighting(me.id));
        }
        fields_.at(me.scene).realm->walk(me.id, me.dx, me.dy);
    }
    for (auto& f : fields_) {
        f.second.realm->step();
        notes(now, f.first, f.second);
        if (!f.second.run.empty()) delve(now, f.first, f.second);
    }
    for (auto& p : players_) lead(now, p.first, p.second);
    if (tick_ % 10 == 0) for (auto& p : players_) watch(now, p.first, p.second);
    if (tick_ % 20 == 0) {  // chacun son tour : un trentième des dossiers chaque seconde
        size_t i = 0;
        for (auto& p : players_) if (i++ % 30 == tick_ / 20 % 30) link.keep(now, p.first, dossier(p.second));
    }
    for (auto& f : fields_) show(f.first, f.second);
    speak(now);
    obey(now);
}

std::string Host::zone_at(const Field& f, double x) const {
    if (f.zones.empty()) return "";
    const double cell = std::floor(x / kCell + .5);
    return f.zones[size_t(std::clamp(cell, 0.0, double(f.zones.size() - 1)))];
}

Spot Host::place(const Field& f, const std::string& zone) {
    const auto at = std::find(f.zones.begin(), f.zones.end(), zone);
    return {at == f.zones.end() ? 0 : kCell * double(at - f.zones.begin()), 0, 0};
}

// Zéro : la personne s'en va, ou notre bail est fini. Ce qu'on n'a pas le droit de dire n'a pas eu lieu.
uint64_t Host::fact(uint64_t now, const std::string& who, const char* kind, std::vector<Value> args) {
    const uint64_t n = link.fact(now, who, kind, std::move(args));
    const net::Body* b = n ? nullptr : link.find(who);
    if (b && b->life == net::Body::Playing && link.up()) errors.push_back(std::string("fait refusé : ") + kind);
    count.facts += n > 0;
    return n;
}

// Deux fois par seconde : où elle est, ce qu'elle tient en main, et si elle a bougé quand il ne fallait pas.
void Host::watch(uint64_t now, const std::string& who, Player& p) {
    const Field& f = fields_.at(p.scene);
    const Body* b = f.realm->body(p.id);
    const Hero* h = f.realm->hero(p.id);
    if (!b || !h) return;
    const Record& r = *h->record;
    if (r.class_id != p.class_id || r.story.voie != p.voie) {
        p.class_id = r.class_id;
        p.voie = r.story.voie;
        sheet(now, who, p);
        link.keep(now, who, dossier(p));
    }
    if (p.still && apart(b->at.x, b->at.y, p.spot.x, p.spot.y) > kStir) {
        p.still = false;
        fact(now, who, "stirred", {});
    }
    const std::string zone = zone_at(f, b->at.x);
    if (zone.empty() || zone == p.zone) return;
    p.zone = zone;
    fact(now, who, "zone", {Value::of(zone), Value::of(true)});
}

// ---------------------------------------------------------------- tomber, puis se réveiller au refuge

// Personne ne l'a relevée à temps, ou elle y renonce. Le grand livre fait son baluchon là où elle est tombée, et dit où elle se réveille.
void Host::fall(uint64_t now, const std::string& who, Player& p) {
    p.fall = fact(now, who, "fell", {point(p.spot)});
    count.falls += p.fall > 0;
}

void Host::lead(uint64_t now, const std::string& who, Player& p) {
    if (p.fell && !p.fall && now >= p.fell + kGiveUp) fall(now, who, p);
    if (p.wake.empty() || now < p.retry) return;
    const Field& f = fields_.at(p.scene);
    const bool here = std::count(f.zones.begin(), f.zones.end(), p.wake) > 0;
    if (here || now >= p.road) {  // c'est dans cette région ; ou la route s'est refermée, et l'on se relève à l'arrivée de celle-ci
        if (here || p.fell) put(p, place(f, p.wake));
        p.wake.clear();
        p.led = false;
    } else if (!p.led) {
        std::string why;
        p.led = link.door(now, who, "refuge", why);
        p.retry = now + kAgain;
    }
}

// Un coup met en combat qui le donne et qui le reçoit. Le grand livre n'a pas besoin de chacun : un rappel suffit de temps en
// temps, tout de suite pour le premier coup donné, qui retire la protection d'arrivée.
void Host::struck(uint64_t now, const std::string& who, Player& p, bool gave) {
    if (now - p.blow > kLull) p.busy = now;
    p.blow = now;
    uint64_t& last = gave ? p.gave : p.took;
    if (last && now - last < kRecall) return;
    p.took = last = now;
    fact(now, who, "struck", {Value::of(gave)});
}

void Host::notes(uint64_t now, uint64_t scene, Field& f) {
    std::vector<Note> notes;
    notes.swap(f.realm->notes);
    std::map<Id, std::pair<const std::string, Player>*> here;
    if (!notes.empty()) for (auto& p : players_) if (p.second.scene == scene) here[p.second.id] = &p;
    for (auto& n : notes) {
        if (n.kind == "damage" || n.kind == "guard" || n.kind == "evade") {
            if (n.who == n.by) continue;
            if (auto p = here.find(n.by); p != here.end()) struck(now, p->second->first, p->second->second, true);
            if (auto p = here.find(n.who); p != here.end()) struck(now, p->second->first, p->second->second, false);
        } else if (n.kind == "death") {
            if (const Beast* beast = f.realm->beast(n.who)) {
                if (beast->camp < 0) continue;  // un renfort ne laisse rien
                ++count.kills;
                if (!f.run.empty()) { --f.foes; continue; }  // le grand livre paie un donjon combat par combat
                const std::string instance = std::to_string(link.day(now)) + ":" + settings_.zone + ":" + base36(boot_) + ":" + std::to_string(scene & 0xFFFFFF) + "." + std::to_string(n.who);
                for (auto& key : beast->helpers) {
                    auto p = players_.find("c:" + key);
                    if (p == players_.end() || p->second.scene != scene) continue;
                    Player& me = p->second;
                    ++me.kills;
                    std::vector<Value> args = {Value::of(beast->creature), Value::of(instance)};
                    if (now - me.blow <= kLull) args.push_back(Value::of(double(now - me.busy) / 1000));  // qui a soigné sans frapper : la durée habituelle
                    me.busy = now;
                    fact(now, p->first, "slain", std::move(args));
                }
            } else if (auto p = here.find(n.who); p != here.end()) {
                Player& me = p->second->second;
                me.dx = me.dy = 0;
                if (!f.run.empty()) { ++f.falls[p->second->first]; continue; }  // dans un donjon, l'issue du combat compte la défaite
                me.fell = now;  // rien n'est perdu tant que quelqu'un peut la relever
                me.fall = 0;
                me.spot = n.at;
                me.still = false;
            }
        } else if (n.kind == "rise" || n.kind == "revive") {
            if (auto p = here.find(n.who); p != here.end()) p->second->second.fell = p->second->second.fall = 0;
        } else if (n.kind == "quest_done") {
            auto p = here.find(n.who);
            if (p == here.end()) continue;
            std::vector<std::string> picks;
            p->second->second.picks[n.what].swap(picks);
            fact(now, p->second->first, "quest", {Value::of(n.what), Value::of(-1), texts(picks)});
        }
    }
}

// ---------------------------------------------------------------- donjons

void Host::delve(uint64_t now, uint64_t scene, Field& f) {
    const auto here = crowd(scene);
    const auto stands = [&](const std::string& who) { const Unit* u = f.realm->unit(players_.at(who).id); return u && u->alive; };
    switch (f.stage) {
        case Field::Asking: case Field::Settling: return;  // la réponse viendra même si cette voix s'en va : ses faits partent avant elle
        case Field::Idle: case Field::Over:
            for (auto& who : here) if (!stands(who)) put(players_.at(who), {});  // entre deux combats, chacun se relève à l'entrée
            if (here.empty() || f.stage == Field::Over) { f.at = 0; return; }
            if (!f.at) f.at = now + 4000;  // le temps que le groupe arrive
            if (now < f.at) return;
            // Une autre voix à chaque essai : la première a pu quitter l'expédition sans être encore sortie de la salle.
            f.fact = fact(now, here[f.turn++ % here.size()], "fight", {Value::of(f.run)});
            if (f.fact) f.stage = Field::Asking; else f.at = now + 1000;
            return;
        case Field::Fighting: {
            if (here.empty()) {  // tout le monde est parti : ce combat n'a pas eu lieu, et se redemandera
                clear(f);
                f.stage = Field::Idle;
                f.at = 0;
                return;
            }
            f.won = f.foes <= 0;
            if (!f.won && std::any_of(here.begin(), here.end(), stands)) return;
            std::vector<std::pair<std::string, Value>> tally;  // ici, personne ne boit de sa ceinture
            for (auto& who : here) tally.emplace_back(who, Value::list({Value::of(f.falls[who]), Value::of(0)}));
            f.fact = fact(now, here[f.turn++ % here.size()], "settle", {Value::of(f.run), Value::of(f.fight), Value::of(f.won), Value::of(double(now - f.at) / 1000), texts(here), Value::map({}), Value::map(std::move(tally))});
            if (!f.fact) return;  // cette voix s'en va : une autre le dira au pas suivant
            f.stage = Field::Settling;
            clear(f);
            return;
        }
    }
}

// Ce qui reste d'un combat s'en va.
void Host::clear(Field& f) {
    std::vector<Id> left;
    for (auto& b : f.realm->bodies()) if (b.second.kin == aelyra::Kin::Beast) left.push_back(b.first);
    for (Id id : left) f.realm->leave(id);
}

void Host::noted(uint64_t now, const net::Order& o) {
    ++count.noted;
    count.refused += !o.ok;
    if (o.what == "fight" || o.what == "settle") {  // la réponse est à la salle, pas à la voix qui a parlé pour elle
        for (auto& f : fields_) if (f.second.fact == o.n) return fought(now, f.first, f.second, o);
        return;
    }
    auto me = players_.find(o.who);
    if (me == players_.end()) return;
    Player& p = me->second;
    const auto led = [&](const Value& to) { p.wake = to.text; p.road = now + kRoad; p.retry = now; };
    if (o.what == "do") {
        if (o.n != p.fact) return;
        if (o.ok && (p.doing == "belt.use" || p.doing == "fall.reach")) {  // le sable coule, les mains dénouent : bouger arrête tout
            p.still = true;
            const Body* b = fields_.at(p.scene).realm->body(p.id);
            p.spot = b ? b->at : Spot();
        } else if (o.ok && (p.doing == "belt.arrive" || p.doing == "flare.come")) {
            p.still = false;
            led(o.value);
        } else if (p.doing == "fall.untie") p.still = false;
        return tell(p, p.asked, o.ok, o.value, o.why);
    }
    if (o.what == "fell") {
        if (o.n != p.fall || !p.fell) return;  // relevée entre-temps
        const Value* wake = o.value.find("wake");
        led(wake ? *wake : Value());
        if (!o.ok || p.wake.empty()) p.wake = p.zone;  // la règle n'en dit rien : on se relève dans la zone où l'on est
        return;
    }
    if (!o.ok && o.what != "slain") errors.push_back(o.what + " refusé à " + o.who + " : " + o.why);
}

void Host::fought(uint64_t now, uint64_t scene, Field& f, const net::Order& o) {
    for (auto& who : crowd(scene)) tell(players_.at(who), 0, o.ok, o.value, o.what + " " + o.why);
    const Value *fight = o.value.find("fight"), *spawn = o.value.find("spawn"), *over = o.value.find("over");
    if (o.what == "settle") {
        f.stage = o.ok && over && over->kind != Value::Null ? Field::Over : Field::Idle;
        f.at = now + (f.won ? 2000 : 12000);  // après une défaite, le temps de souffler
    } else if (o.ok && fight && spawn) {
        f.fight = fight->text;
        f.at = now;
        f.foes = 0;
        f.falls.clear();
        f.stage = Field::Fighting;
        ++count.fights;
        bool whole = true;
        std::string error;
        for (auto& row : spawn->items) {
            Camp c;
            c.key = "salle_" + std::to_string(++f.serial);
            c.creature = row.items.size() == 2 ? row.items[0].text : "";
            c.count = row.items.size() == 2 ? int(row.items[1].integer) : 0;
            c.zone = library_.creatures.count(c.creature) ? library_.creatures.at(c.creature).zone : "";
            c.x = 12;
            c.radius = 4;
            c.respawn = 86400;
            if (f.realm->add(c, error)) f.foes += c.count;
            else whole = false, errors.push_back(error);
        }
        if (!whole || !f.foes) clear(f), f.stage = Field::Idle, f.at = now + 60000;  // une salle incomplète ne se gagne pas
    } else {
        f.stage = Field::Idle;
        f.at = now + 5000;
    }
}

// ---------------------------------------------------------------- la voix

// Où sont ceux qui ont ouvert leur voix, et combien de murs les séparent. Le relais décide du reste.
void Host::speak(uint64_t now) {
    voice.tick(now);
    if (!voice.due(now) && voice.asked.empty()) return;
    std::vector<net::VoiceSpot> spots;
    std::map<uint64_t, double> place;
    for (auto& row : players_) {
        const net::Body* body = link.find(row.first);
        const Body* at = fields_.at(row.second.scene).realm->body(row.second.id);
        if (!body || !body->ties.voice || !at) continue;
        spots.push_back({body->epoch, float(at->at.x), float(at->at.y), 0});
        place[body->epoch] = at->at.x;
    }
    if (voice.due(now)) voice.tell(now, spots, !settings_.walls.empty());
    std::vector<net::VoiceWall> walls;
    for (auto& pair : voice.asked) {
        const auto a = place.find(pair.a), b = place.find(pair.b);
        if (a == place.end() || b == place.end()) continue;
        const auto between = [&](double wall) { return (wall < a->second) != (wall < b->second); };
        walls.push_back({pair.a, pair.b, uint8_t(std::count_if(settings_.walls.begin(), settings_.walls.end(), between))});
    }
    voice.asked.clear();
    voice.walls(walls);
}

// ---------------------------------------------------------------- ce que chacun voit

void Host::show(uint64_t scene, const Field& f) {
    static thread_local std::vector<net::Seen> all;
    static thread_local std::vector<std::pair<double, uint32_t>> near;
    all.clear();
    for (auto& row : f.realm->bodies()) {
        const Body& b = row.second;
        const Unit* u = b.uid ? f.realm->unit(row.first) : nullptr;
        const double hp = u && u->alive && u->hp_max > 0 ? u->hp / u->hp_max : 0;
        all.push_back({b.id, net::Kin(uint8_t(b.kin)), float(b.at.x), float(b.at.y), uint8_t(hp > 0 ? std::max(1.0, 255 * hp) : 0)});
    }
    for (auto& row : players_) {
        const Player& p = row.second;
        if (p.scene != scene || !p.token) continue;
        const Body* me = f.realm->body(p.id);
        if (!me) continue;
        near.clear();
        net::play_down::State s;
        for (uint32_t i = 0; i < all.size(); ++i) {
            const double d = apart(all[i].x, all[i].y, me->at.x, me->at.y);
            if (all[i].id == p.id) s.hp = all[i].hp;
            else if (d <= kSight) near.emplace_back(d, i);
        }
        const size_t n = std::min<size_t>(near.size(), 48);
        std::partial_sort(near.begin(), near.begin() + long(n), near.end());
        for (size_t i = 0; i < n; ++i) s.seen.push_back(all[near[i].second]);
        s.tick = uint32_t(tick_);
        s.seq = p.seq;
        s.x = float(me->at.x);
        s.y = float(me->at.y);
        s.fighting = f.realm->fighting(p.id);
        s.zone = p.zone;
        say(p.at, s);
    }
}

}  // namespace aelyra::host
