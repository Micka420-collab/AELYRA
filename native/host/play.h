// Produit par `python -m server.contract` à partir de tests/net/play.json. Ne pas modifier à la main.
#pragma once
#include <array>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "../net/contract.h"

namespace aelyra::net {

enum class Kin : uint8_t { Hero, Beast, Summon };
inline void put(Writer& w, Kin v) { w.put(uint8_t(v)); }
inline void get(Reader& r, Kin& v) { uint8_t n = 0; r.get(n); if (n >= 3) r.fail(); else v = Kin(n); }

struct Door { std::string id; float x = 0; float y = 0; };
inline void put(Writer& w, const Door& m) { w.text(m.id, 32); w.put(m.x); w.put(m.y); }
inline void get(Reader& r, Door& m) { r.text(m.id, 32); r.get(m.x); r.get(m.y); }

struct Seen { uint32_t id = 0; Kin kin = {}; float x = 0; float y = 0; uint8_t hp = 0; };
inline void put(Writer& w, const Seen& m) { w.put(m.id); put(w, m.kin); w.put(m.x); w.put(m.y); w.put(m.hp); }
inline void get(Reader& r, Seen& m) { r.get(m.id); get(r, m.kin); r.get(m.x); r.get(m.y); r.get(m.hp); }

// Du joueur simulé vers l'hôte. Le ticket voyage en clair ; `mac` prouve que l'on tient aussi sa clé. Ensuite, `token` désigne la connexion.
namespace play_up {

struct Enter { static constexpr uint8_t kTag = 0; std::array<uint8_t, 16> ticket = {}; std::array<uint8_t, 16> nonce = {}; std::array<uint8_t, 32> mac = {}; std::string class_id; };
inline void put(Writer& w, const Enter& m) { w.raw(m.ticket); w.raw(m.nonce); w.raw(m.mac); w.text(m.class_id, 24); }
inline void get(Reader& r, Enter& m) { r.raw(m.ticket); r.raw(m.nonce); r.raw(m.mac); r.text(m.class_id, 24); }

struct Move { static constexpr uint8_t kTag = 1; uint64_t token = 0; uint32_t seq = 0; float dx = 0; float dy = 0; bool sprint = false; };
inline void put(Writer& w, const Move& m) { w.put(m.token); w.put(m.seq); w.put(m.dx); w.put(m.dy); w.put(m.sprint); }
inline void get(Reader& r, Move& m) { r.get(m.token); r.get(m.seq); r.get(m.dx); r.get(m.dy); r.get(m.sprint); }

struct Cast { static constexpr uint8_t kTag = 2; uint64_t token = 0; uint8_t slot = 0; uint32_t target = 0; };
inline void put(Writer& w, const Cast& m) { w.put(m.token); w.put(m.slot); w.put(m.target); }
inline void get(Reader& r, Cast& m) { r.get(m.token); r.get(m.slot); r.get(m.target); }

struct Ask { static constexpr uint8_t kTag = 3; uint64_t token = 0; uint32_t n = 0; std::string verb; std::vector<Value> args; };
inline void put(Writer& w, const Ask& m) { w.put(m.token); w.put(m.n); w.text(m.verb, 24); w.count(m.args.size(), 4); for (auto& x : m.args) { w.put(x); } }
inline void get(Reader& r, Ask& m) { r.get(m.token); r.get(m.n); r.text(m.verb, 24); for (size_t n = r.count(4); n && r.ok; --n) { m.args.emplace_back(); r.get(m.args.back()); } }

struct Bye { static constexpr uint8_t kTag = 4; uint64_t token = 0; };
inline void put(Writer& w, const Bye& m) { w.put(m.token); }
inline void get(Reader& r, Bye& m) { r.get(m.token); }

// Lit un message entier et appelle `h` avec son type. Rend false si un seul octet ne va pas.
template <class H> bool decode(std::string_view bytes, H&& h) {
    Reader r(bytes);
    uint8_t tag = 0;
    r.get(tag);
    if (!r.ok) return false;
    switch (tag) {
        case Enter::kTag: { Enter m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Move::kTag: { Move m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Cast::kTag: { Cast m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Ask::kTag: { Ask m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Bye::kTag: { Bye m; get(r, m); if (!r.done()) return false; h(m); return true; }
        default: return false;
    }
}
}  // namespace play_up

// De l'hôte vers le joueur simulé. `state` part à chaque pas ; `told` répond à `ask`, et se redit si on le redemande.
namespace play_down {

struct Inside { static constexpr uint8_t kTag = 0; uint64_t token = 0; uint32_t id = 0; std::string region; std::string run; std::vector<Door> doors; };
inline void put(Writer& w, const Inside& m) { w.put(m.token); w.put(m.id); w.text(m.region, 24); w.text(m.run, 24); w.count(m.doors.size(), 24); for (auto& x : m.doors) { put(w, x); } }
inline void get(Reader& r, Inside& m) { r.get(m.token); r.get(m.id); r.text(m.region, 24); r.text(m.run, 24); for (size_t n = r.count(24); n && r.ok; --n) { m.doors.emplace_back(); get(r, m.doors.back()); } }

struct Refused { static constexpr uint8_t kTag = 1; std::string why; };
inline void put(Writer& w, const Refused& m) { w.text(m.why, 120); }
inline void get(Reader& r, Refused& m) { r.text(m.why, 120); }

struct State { static constexpr uint8_t kTag = 2; uint32_t tick = 0; uint32_t seq = 0; float x = 0; float y = 0; uint8_t hp = 0; bool fighting = false; std::string zone; std::vector<Seen> seen; };
inline void put(Writer& w, const State& m) { w.put(m.tick); w.put(m.seq); w.put(m.x); w.put(m.y); w.put(m.hp); w.put(m.fighting); w.text(m.zone, 32); w.count(m.seen.size(), 48); for (auto& x : m.seen) { put(w, x); } }
inline void get(Reader& r, State& m) { r.get(m.tick); r.get(m.seq); r.get(m.x); r.get(m.y); r.get(m.hp); r.get(m.fighting); r.text(m.zone, 32); for (size_t n = r.count(48); n && r.ok; --n) { m.seen.emplace_back(); get(r, m.seen.back()); } }

struct Told { static constexpr uint8_t kTag = 3; uint32_t n = 0; bool ok = false; Value result; std::string why; };
inline void put(Writer& w, const Told& m) { w.put(m.n); w.put(m.ok); w.put(m.result); w.text(m.why, 240); }
inline void get(Reader& r, Told& m) { r.get(m.n); r.get(m.ok); r.get(m.result); r.text(m.why, 240); }

struct Out { static constexpr uint8_t kTag = 4; std::string why; };
inline void put(Writer& w, const Out& m) { w.text(m.why, 120); }
inline void get(Reader& r, Out& m) { r.text(m.why, 120); }

// Lit un message entier et appelle `h` avec son type. Rend false si un seul octet ne va pas.
template <class H> bool decode(std::string_view bytes, H&& h) {
    Reader r(bytes);
    uint8_t tag = 0;
    r.get(tag);
    if (!r.ok) return false;
    switch (tag) {
        case Inside::kTag: { Inside m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Refused::kTag: { Refused m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case State::kTag: { State m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Told::kTag: { Told m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Out::kTag: { Out m; get(r, m); if (!r.done()) return false; h(m); return true; }
        default: return false;
    }
}
}  // namespace play_down

}  // namespace aelyra::net
