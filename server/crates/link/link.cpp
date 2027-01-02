// Pont entre Rust et la vraie classe ClientLink en C++. Pour le simulateur et les robots : Unreal appelle la classe lui-même.
#include <cstring>

#include "../../../native/net/client_link.h"

using namespace aelyra::net;

namespace {
constexpr size_t kText = 4096;
size_t give(const std::string& s, uint8_t* out, size_t cap) {
    if (s.size() <= cap) std::memcpy(out, s.data(), s.size());
    return s.size();
}
std::string text(const uint8_t* p, size_t n) { return n ? std::string(reinterpret_cast<const char*>(p), n) : std::string(); }
std::vector<Value> values(const uint8_t* p, size_t n) {
    const std::string bytes = text(p, n);
    Reader r(bytes);
    std::vector<Value> v;
    for (size_t k = r.count(255); k && r.ok; --k) { v.emplace_back(); r.get(v.back()); }
    return r.done() ? v : std::vector<Value>();
}
// Même ordre que `Event::read` dans src/lib.rs.
std::string pack(const Event& e) {
    Writer w;
    w.put(uint8_t(e.kind));
    for (const std::string* s : {&e.id, &e.who, &e.name, &e.what, &e.to, &e.text, &e.region, &e.address}) w.text(*s, kText);
    w.put(e.n); w.put(e.until); w.put(e.at_ms); w.put(e.place); w.put(e.layer); w.put(e.port); w.put(e.ok); w.put(e.sure);
    put(w, e.channel); put(w, e.tone); put(w, e.delay); put(w, e.end); put(w, e.off);
    w.raw(e.ticket); w.raw(e.key); w.put(e.value);
    w.count(e.members.size(), 8);
    for (auto& m : e.members) put(w, m);
    return w.ok ? w.out : std::string();
}
}  // namespace

extern "C" {
ClientLink* link_new(const uint8_t* seed) { std::array<uint8_t, 16> s; std::memcpy(s.data(), seed, 16); return new ClientLink(s); }
void link_free(ClientLink* l) { delete l; }
void link_open(ClientLink* l, uint64_t now) { l->open(now); }
void link_close(ClientLink* l, uint64_t now) { l->close(now); }
void link_passport(ClientLink* l, uint64_t now, const uint8_t* p, size_t n, uint64_t lives) { l->passport(now, text(p, n), lives); }
void link_voice(ClientLink* l, uint64_t now, const uint8_t* p, size_t n) { l->voice(now, text(p, n)); }
bool link_dial(ClientLink* l, uint64_t now) { return l->dial(now); }
void link_connected(ClientLink* l, uint64_t now) { l->connected(now); }
void link_disconnected(ClientLink* l, uint64_t now) { l->disconnected(now); }
void link_receive(ClientLink* l, uint64_t now, const uint8_t* p, size_t n) { l->receive(now, {reinterpret_cast<const char*>(p), n}); }
void link_tick(ClientLink* l, uint64_t now) { l->tick(now); }
void link_enter(ClientLink* l, uint64_t now, const uint8_t* p, size_t n) { l->enter(now, text(p, n)); }
void link_lobby(ClientLink* l, uint64_t now) { l->lobby(now); }
void link_game(ClientLink* l, uint64_t now, uint64_t seat, bool up) { up ? l->game_up(now, seat) : l->game_down(now, seat); }
size_t link_act(ClientLink* l, uint64_t now, const uint8_t* c, size_t cn, const uint8_t* a, size_t an, uint8_t* out, size_t cap) {
    return give(l->act(now, text(c, cn), values(a, an)), out, cap);
}
uint32_t link_ask(ClientLink* l, uint64_t now, const uint8_t* v, size_t vn, const uint8_t* a, size_t an) { return l->ask(now, text(v, vn), values(a, an)); }
bool link_say(ClientLink* l, uint64_t now, uint8_t channel, const uint8_t* to, size_t tn, const uint8_t* p, size_t n) { return l->say(now, Channel(channel), text(to, tn), text(p, n)); }
bool link_party(ClientLink* l, uint64_t now, uint8_t act, const uint8_t* who, size_t n) { return l->party(now, PartyAct(act), text(who, n)); }
bool link_join(ClientLink* l, uint64_t now) { return l->join(now); }
size_t link_out(ClientLink* l, uint8_t* p, size_t cap) {
    if (l->out.empty()) return 0;
    const size_t n = give(l->out.front(), p, cap);
    if (n <= cap) l->out.erase(l->out.begin());
    return n;
}
size_t link_event(ClientLink* l, uint8_t* p, size_t cap) {
    if (l->events.empty()) return 0;
    const size_t n = give(pack(l->events.front()), p, cap);
    if (n <= cap) l->events.erase(l->events.begin());
    return n;
}
bool link_cut(const ClientLink* l) { return l->cut; }
// 1 : relié au Royaume ; 2 : en jeu ; 4 : tenu par une connexion de jeu.
uint8_t link_state(const ClientLink* l) { return uint8_t(l->up() | l->playing() << 1 | l->placed() << 2); }
size_t link_pending(const ClientLink* l) { return l->pending(); }
uint32_t link_rtt(const ClientLink* l) { return l->rtt(); }
uint64_t link_server_now(const ClientLink* l, uint64_t now) { return l->server_now(now); }
void link_rate(uint8_t c, uint32_t* every, uint32_t* burst) { const auto r = ClientLink::rate(ClientLink::Class(c)); *every = r.every; *burst = r.burst; }
}
