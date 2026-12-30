// Pont entre la simulation en Rust et la vraie classe ZoneLink en C++. Pour les essais seulement.
#include "../../../tests/net/toy_zone.h"

using namespace aelyra::net;

namespace {
size_t give(const std::string& s, uint8_t* out, size_t cap) {
    if (s.size() <= cap) std::memcpy(out, s.data(), s.size());
    return s.size();
}
std::array<uint8_t, 16> ticket_of(const uint8_t* t) { std::array<uint8_t, 16> x; std::memcpy(x.data(), t, 16); return x; }
}  // namespace

extern "C" {
ToyZone* toy_new(const char* id, uint64_t boot, uint16_t port, uint8_t slots, uint64_t load_ms) { return new ToyZone(id, boot, port, slots, load_ms); }
ToyZone* toy_clone(const ToyZone* z) { return new ToyZone(*z); }
void toy_free(ToyZone* z) { delete z; }
void toy_connected(ToyZone* z, uint64_t now) { z->link.connected(now); }
void toy_disconnected(ToyZone* z, uint64_t now) { z->link.disconnected(now); }
void toy_receive(ToyZone* z, uint64_t now, const uint8_t* p, size_t n) { z->receive(now, {reinterpret_cast<const char*>(p), n}); }
void toy_tick(ToyZone* z, uint64_t now) { z->tick(now); }
bool toy_cut(const ToyZone* z) { return z->link.cut; }
bool toy_login(ToyZone* z, uint64_t now, const uint8_t* ticket, uint32_t c) { return z->login(now, ticket_of(ticket), c); }
void toy_hangup(ToyZone* z, uint64_t now, uint32_t c, bool politely) { z->hangup(now, c, politely); }
bool toy_door(ToyZone* z, uint64_t now, uint32_t c, const char* door) {
    std::string* who = z->holder(c);
    std::string why;
    const bool ok = who && z->link.door(now, *who, door, why);
    z->obey(now);
    return ok;
}
uint64_t toy_fact(ToyZone* z, uint64_t now, uint32_t c, const char* kind, const char* arg) {
    std::string* who = z->holder(c);
    const uint64_t n = who ? z->link.fact(now, *who, kind, {Value::of(arg)}) : 0;
    z->obey(now);
    return n;
}
void toy_work(ToyZone* z, uint32_t c, bool fighting) {
    if (std::string* who = z->holder(c)) { ++z->toys[*who].steps; z->toys[*who].fighting = fighting; }
}
void toy_keep(ToyZone* z, uint64_t now) {
    for (auto& row : z->toys) z->link.keep(now, row.first, std::to_string(row.second.steps));
    z->obey(now);
}
size_t toy_out(ToyZone* z, uint8_t* p, size_t cap) {
    if (z->link.out.empty()) return 0;
    const size_t n = give(z->link.out.front(), p, cap);
    if (n <= cap) z->link.out.erase(z->link.out.begin());
    return n;
}
size_t toy_event(ToyZone* z, uint8_t* p, size_t cap) {
    if (z->events.empty()) return 0;
    const size_t n = give(z->events.front(), p, cap);
    if (n <= cap) z->events.erase(z->events.begin());
    return n;
}
// Notre place chez le relais vocal, s'il y en a une.
uint32_t toy_voice(const ToyZone* z, uint8_t* key, uint16_t* port) {
    const VoicePost& v = z->link.voice();
    std::memcpy(key, v.key.data(), v.key.size());
    *port = v.port;
    return v.seat;
}
// Une ligne par corps vivant : nom, époque, scène, pas, connexion, voix ouverte.
size_t toy_list(const ToyZone* z, uint8_t* p, size_t cap) {
    std::string s;
    for (auto& row : z->toys) {
        const Body* b = z->link.find(row.first);
        s += row.first + " " + std::to_string(b ? b->epoch : 0) + " " + std::to_string(row.second.scene) + " " + std::to_string(row.second.steps) + " " + std::to_string(row.second.connection) + " " + std::to_string(b && b->ties.voice) + "\n";
    }
    return give(s, p, cap);
}
size_t toy_owed(const ToyZone* z) { return z->link.owed(); }
// Empreinte de l'état, pour l'exploration exhaustive.
size_t toy_image(const ToyZone* z, uint8_t* p, size_t cap) {
    std::string s = std::to_string(z->link.up());
    for (auto& row : z->link.people()) {
        const Body& b = row.second;
        s += "|" + row.first + "," + std::to_string(b.life) + "," + std::to_string(b.epoch) + "," + std::to_string(b.linked) + std::to_string(b.ticketed) + std::to_string(b.leaving) + "," + b.state;
    }
    for (auto& row : z->link.scenes()) s += "/" + std::to_string(row.first) + (row.second.open ? "o" : "f");
    return give(s + "#" + std::to_string(z->link.owed()), p, cap);
}
}
