#include "host.h"

#include <algorithm>
#include <cmath>
#include <sstream>

#include "../net/sha256.h"

namespace aelyra::host {

using net::Value;

namespace {

constexpr double kCell = 120, kReach = 4, kVoice = 15, kSight = 60, kParty = 30;
constexpr uint64_t kSilence = 5000, kLull = 5000, kRecall = 4000;
constexpr const char* kPlay = "aelyra/1 partie.";

std::string base36(uint64_t n) {
    std::string s;
    do s.insert(s.begin(), "0123456789abcdefghijklmnopqrstuvwxyz"[n % 36]); while (n /= 36);
    return s;
}
double apart(double ax, double ay, double bx, double by) { return std::hypot(ax - bx, ay - by); }
Value texts(const std::vector<std::string>& list) {
    std::vector<Value> out;
    for (auto& s : list) out.push_back(Value::of(s));
    return Value::list(std::move(out));
}

}  // namespace

Host::Host(const Library& library, const std::map<std::string, Land>& lands, const Settings& s, uint64_t boot, std::function<uint64_t()> dice)
    : link(s.zone, boot, "127.0.0.1", s.port, s.slots, s.regions), library_(library), lands_(lands), settings_(s), boot_(boot), dice_(std::move(dice)) {}

size_t Host::bodies() const {
    size_t n = 0;
    for (auto& f : fields_) n += f.second.realm->bodies().size();
    return n;
}

std::vector<std::string> Host::present(uint64_t scene) const {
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
            if (open(o.scene, o)) link.opened(now, o.scene);
            return;
        case Kind::Close:
            fields_.erase(o.scene);
            link.closed(now, o.scene);
            return;
        case Kind::Leave: {
            if (me == players_.end()) { errors.push_back("départ sans corps : " + o.who); return; }
            Field& f = fields_.at(me->second.scene);
            if (!o.forced && (f.realm->fighting(me->second.id) || f.stage == Field::Fighting)) {
                const std::string why = "Tu te bats encore.";
                link.stays(now, o.who, why);
                refuse(me->second, why);
                return;
            }
            std::string state = dossier(me->second);
            remove(o.who, o.exit == net::Exit::Asked ? "passage" : "départ");
            link.left(now, o.who, std::move(state));
            return;
        }
        case Kind::Remove:
            if (me == players_.end()) errors.push_back("retrait sans corps : " + o.who);
            else remove(o.who, "retiré");
            return;
        case Kind::Refused:
            if (me != players_.end()) refuse(me->second, o.why);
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

bool Host::open(uint64_t scene, const net::Order& o) {
    Field f;
    f.region = o.region;
    f.run = o.run;
    aelyra::Host engine;
    engine.dice = [this] { return uint32_t(dice_()); };
    f.realm = std::make_unique<Realm>(library_, uint32_t(o.seed), std::move(engine));
    f.realm->epoch = double(boot_) / 1000;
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
    // Une moitié près de l'arrivée, où se presse la foule d'un essai ; l'autre partout ailleurs.
    for (int i = 0; i < settings_.beasts / 3 && !wild.empty(); ++i) {
        const auto& kinds = i % 2 && !close.empty() ? close : wild;
        Camp c = kinds[size_t(i / 2) % kinds.size()];
        c.key += "_" + std::to_string(i);
        c.x += (25 + 3 * (i % 10)) * std::cos(2.4 * i);
        c.y += (25 + 3 * (i % 10)) * std::sin(2.4 * i);
        if (!f.realm->add(c, error)) errors.push_back(error);
    }
    fields_[scene] = std::move(f);
    return true;
}

// ---------------------------------------------------------------- arriver, partir

std::string Host::dossier(const Player& p) const {
    const Field& f = fields_.at(p.scene);
    const Body* b = f.realm->body(p.id);
    const Hero* h = f.realm->hero(p.id);
    std::ostringstream s;
    s << "1 " << p.class_id << ' ' << p.voie << ' ' << (h ? h->record->level : settings_.level) << ' ' << p.kills << ' ' << (f.run.empty() ? f.region : "-") << ' ' << (b ? b->at.x : 0) << ' ' << (b ? b->at.y : 0);
    return s.str();
}

void Host::enter(uint64_t now, Address from, const net::play_up::Enter& m) {
    for (auto& p : players_)
        if (p.second.at == from && p.second.nonce == m.nonce) return inside(p.first, p.second);  // la première réponse s'est perdue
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
        std::string version, region;
        int level = settings_.level;
        double x = 0, y = 0;
        p = Player();
        p.scene = a.body->scene;
        std::istringstream s(a.body->state);
        if (!(s >> version >> p.class_id >> p.voie >> level >> p.kills >> region >> x >> y) || version != "1") {
            p.class_id = library_.starters.count(m.class_id) ? m.class_id : library_.starters.begin()->first;
            p.voie = "Kwang";
        }
        // Par une porte, on arrive devant elle ; sinon là où l'on était, si c'est la même région.
        Spot at;
        const auto way = std::find_if(f.doors.begin(), f.doors.end(), [&](const net::Door& d) { return d.id == a.body->door; });
        if (way != f.doors.end()) at = {way->x + 2.0, way->y, 0};
        else if (region == f.region && f.run.empty()) at = {x, y, 0};
        else at = {double(dice_() % 1600) / 100 - 8, double(dice_() % 1600) / 100 - 8, 0};
        std::string error;
        p.id = f.realm->join({a.who.substr(2), a.body->name, p.class_id, p.voie, level}, at, false, error);
        if (!p.id) errors.push_back(a.who + " : " + error);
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
    inside(a.who, p);
    obey(now);
}

// Le grand livre ne devine rien : on lui dit la classe et le niveau d'abord, puis la zone au prochain relevé.
void Host::introduce(uint64_t now, const std::string& who, Player& p) {
    const Hero* h = fields_.at(p.scene).realm->hero(p.id);
    fact(now, who, "sheet", {Value::of(p.class_id), Value::of(h ? h->record->level : settings_.level)});
    p.zone.clear();
}

void Host::inside(const std::string&, const Player& p) {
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
        p.fact = fact(now, who, "do", {Value::of(text(0)), m.args.size() > 1 ? m.args[1] : Value::list({}), texts(near)});
        return;
    }
    if (m.verb == "fiche") {  // ce que ce serveur croit savoir de la personne : les essais le comparent d'un serveur à l'autre
        const Hero* h = f.realm->hero(p.id);
        return tell(p, m.n, true, texts({p.class_id, p.voie, std::to_string(h ? h->record->level : 0), std::to_string(p.kills)}), "");
    }
    std::vector<std::string> args;
    for (size_t i = 0; i < m.args.size(); ++i) args.push_back(text(i));
    const Reply r = f.realm->request(p.id, m.verb, args);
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
            link.lost(now, p.first, fields_.at(me.scene).realm->fighting(me.id));  // sans effet s'il l'est déjà
        }
        fields_.at(me.scene).realm->walk(me.id, me.dx, me.dy);
    }
    for (auto& f : fields_) {
        f.second.realm->step();
        notes(now, f.first, f.second);
        if (!f.second.run.empty()) delve(now, f.first, f.second);
    }
    if (tick_ % 10 == 0) {
        for (auto& p : players_) {
            const Field& f = fields_.at(p.second.scene);
            const Body* b = f.realm->body(p.second.id);
            const std::string zone = b ? zone_at(f, b->at.x) : std::string();
            if (zone.empty() || zone == p.second.zone) continue;
            p.second.zone = zone;
            fact(now, p.first, "zone", {Value::of(zone), Value::of(true)});
        }
    }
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

uint64_t Host::fact(uint64_t now, const std::string& who, const char* kind, std::vector<Value> args) {
    ++count.facts;
    const uint64_t n = link.fact(now, who, kind, std::move(args));
    if (!n) errors.push_back(std::string("fait refusé : ") + kind);
    return n;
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
            } else if (auto p = here.find(n.who); p != here.end() && f.run.empty()) {
                fact(now, p->second->first, "fell", {});  // dans un donjon, l'issue du combat compte déjà la défaite
            }
        } else if (n.kind == "quest_step") {
            auto p = here.find(n.who);
            const Hero* h = p != here.end() ? f.realm->hero(n.who) : nullptr;
            if (!h || h->record->story.done.size() == p->second->second.quests) continue;
            p->second->second.quests = h->record->story.done.size();
            if (h->record->story.done.count(n.what)) fact(now, p->second->first, "quest", {Value::of(n.what)});
        }
    }
}

// ---------------------------------------------------------------- donjons

void Host::delve(uint64_t now, uint64_t scene, Field& f) {
    const auto here = present(scene);
    const bool told = std::count(here.begin(), here.end(), f.teller) > 0;
    switch (f.stage) {
        case Field::Idle:
            if (here.empty()) { f.at = 0; return; }
            if (!f.at) f.at = now + 4000;  // le temps que le groupe arrive
            if (now < f.at) return;
            f.teller = here[0];
            f.fact = fact(now, f.teller, "fight", {Value::of(f.run)});
            f.stage = Field::Asking;
            return;
        case Field::Asking: case Field::Settling:
            if (!told) f.stage = Field::Idle, f.at = now + 1000;  // sa voix est partie : une autre personne redemandera
            return;
        case Field::Fighting: {
            bool standing = false;
            for (auto& who : here) { const Unit* u = f.realm->unit(players_.at(who).id); standing |= u && u->alive; }
            if (here.empty()) { f.stage = Field::Idle; f.at = 0; }
            else if (f.foes <= 0 || !standing) {
                f.won = f.foes <= 0;
                f.teller = here[0];
                f.fact = fact(now, f.teller, "settle", {Value::of(f.run), Value::of(f.fight), Value::of(f.won), Value::of(double(now - f.at) / 1000), texts(here), Value::map({})});  // ici, personne ne boit de sa ceinture
                f.stage = Field::Settling;
            } else return;
            clear(f);
            return;
        }
        case Field::Over: return;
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
    auto me = players_.find(o.who);
    if (me == players_.end()) return;
    Player& p = me->second;
    if (o.what == "do") {
        if (o.n == p.fact) tell(p, p.asked, o.ok, o.value, o.why);
        return;
    }
    Field& f = fields_.at(p.scene);
    if (o.n != f.fact || (o.what != "fight" && o.what != "settle")) {
        if (!o.ok && o.what != "slain") errors.push_back(o.what + " refusé à " + o.who + " : " + o.why);
        return;
    }
    for (auto& who : present(p.scene)) tell(players_.at(who), 0, o.ok, o.value, o.what + " " + o.why);
    const Value *fight = o.value.find("fight"), *spawn = o.value.find("spawn"), *over = o.value.find("over");
    if (o.what == "settle") {
        f.stage = o.ok && over && over->kind != Value::Null ? Field::Over : Field::Idle;
        f.at = now + (f.won ? 2000 : 12000);  // après une défaite, le temps de se relever
    } else if (o.ok && fight && spawn) {
        f.fight = fight->text;
        f.at = now;
        f.foes = 0;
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
