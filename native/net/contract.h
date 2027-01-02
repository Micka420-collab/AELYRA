// Produit par `python -m server.contract` à partir de server/contract.json. Ne pas modifier à la main.
#pragma once
#include <array>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "wire.h"

namespace aelyra::net {

constexpr uint32_t kVersion = 1;
constexpr uint64_t kContract = 0x1f8b74a134c3a809ull;
constexpr size_t kServiceMessage = 8388608;

enum class Role : uint8_t { Zone, Ledger, Voice };
inline void put(Writer& w, Role v) { w.put(uint8_t(v)); }
inline void get(Reader& r, Role& v) { uint8_t n = 0; r.get(n); if (n >= 3) r.fail(); else v = Role(n); }

enum class Channel : uint8_t { Near, Zone, Party, Guild, Trade, Whisper };
inline void put(Writer& w, Channel v) { w.put(uint8_t(v)); }
inline void get(Reader& r, Channel& v) { uint8_t n = 0; r.get(n); if (n >= 6) r.fail(); else v = Channel(n); }

enum class PartyAct : uint8_t { Invite, Accept, Decline, Leave, Kick, Lead };
inline void put(Writer& w, PartyAct v) { w.put(uint8_t(v)); }
inline void get(Reader& r, PartyAct& v) { uint8_t n = 0; r.get(n); if (n >= 6) r.fail(); else v = PartyAct(n); }

enum class Delay : uint8_t { Waking, Full, Opening, Outside };
inline void put(Writer& w, Delay v) { w.put(uint8_t(v)); }
inline void get(Reader& r, Delay& v) { uint8_t n = 0; r.get(n); if (n >= 4) r.fail(); else v = Delay(n); }

enum class End : uint8_t { Contract, Passport, Elsewhere, Flood, Silent, Closing, Malformed, Bye, Expelled };
inline void put(Writer& w, End v) { w.put(uint8_t(v)); }
inline void get(Reader& r, End& v) { uint8_t n = 0; r.get(n); if (n >= 9) r.fail(); else v = End(n); }

enum class Stage : uint8_t { Expected, Held, Parked, Owing };
inline void put(Writer& w, Stage v) { w.put(uint8_t(v)); }
inline void get(Reader& r, Stage& v) { uint8_t n = 0; r.get(n); if (n >= 4) r.fail(); else v = Stage(n); }

enum class Exit : uint8_t { Asked, Lost, Quit };
inline void put(Writer& w, Exit v) { w.put(uint8_t(v)); }
inline void get(Reader& r, Exit& v) { uint8_t n = 0; r.get(n); if (n >= 3) r.fail(); else v = Exit(n); }

enum class Tone : uint8_t { Info, Travel, Party, Event, Warning };
inline void put(Writer& w, Tone v) { w.put(uint8_t(v)); }
inline void get(Reader& r, Tone& v) { uint8_t n = 0; r.get(n); if (n >= 5) r.fail(); else v = Tone(n); }

enum class Blame : uint8_t { Insult, Spam, Cheat, Name, Other, Voice };
inline void put(Writer& w, Blame v) { w.put(uint8_t(v)); }
inline void get(Reader& r, Blame& v) { uint8_t n = 0; r.get(n); if (n >= 6) r.fail(); else v = Blame(n); }

enum class VoiceChannel : uint8_t { Near, Party, Guild };
inline void put(Writer& w, VoiceChannel v) { w.put(uint8_t(v)); }
inline void get(Reader& r, VoiceChannel& v) { uint8_t n = 0; r.get(n); if (n >= 3) r.fail(); else v = VoiceChannel(n); }

enum class VoiceMode : uint8_t { Whisper, Speech, Shout };
inline void put(Writer& w, VoiceMode v) { w.put(uint8_t(v)); }
inline void get(Reader& r, VoiceMode& v) { uint8_t n = 0; r.get(n); if (n >= 3) r.fail(); else v = VoiceMode(n); }

enum class VoiceOff : uint8_t { Closed, Off, Away };
inline void put(Writer& w, VoiceOff v) { w.put(uint8_t(v)); }
inline void get(Reader& r, VoiceOff& v) { uint8_t n = 0; r.get(n); if (n >= 3) r.fail(); else v = VoiceOff(n); }

enum class VoiceHeld : uint8_t { Free, Silenced, Breath, Place, Nowhere, Alone, Closed };
inline void put(Writer& w, VoiceHeld v) { w.put(uint8_t(v)); }
inline void get(Reader& r, VoiceHeld& v) { uint8_t n = 0; r.get(n); if (n >= 7) r.fail(); else v = VoiceHeld(n); }

struct Member { std::string who; std::string name; bool online = false; std::string region; uint16_t layer = 0; };
inline void put(Writer& w, const Member& m) { w.text(m.who, 24); w.text(m.name, 40); w.put(m.online); w.text(m.region, 24); w.put(m.layer); }
inline void get(Reader& r, Member& m) { r.text(m.who, 24); r.text(m.name, 40); r.get(m.online); r.text(m.region, 24); r.get(m.layer); }

struct Bonds { uint64_t party = 0; bool leads = false; std::string guild; uint64_t party_open_ms = 0; uint64_t guild_open_ms = 0; bool voice = false; };
inline void put(Writer& w, const Bonds& m) { w.put(m.party); w.put(m.leads); w.text(m.guild, 24); w.put(m.party_open_ms); w.put(m.guild_open_ms); w.put(m.voice); }
inline void get(Reader& r, Bonds& m) { r.get(m.party); r.get(m.leads); r.text(m.guild, 24); r.get(m.party_open_ms); r.get(m.guild_open_ms); r.get(m.voice); }

struct Hero { std::string name; std::string body; std::string school; std::string voie; std::string look; uint16_t level = 0; Value seen; };
inline void put(Writer& w, const Hero& m) { w.text(m.name, 40); w.text(m.body, 16); w.text(m.school, 16); w.text(m.voie, 16); w.bytes(m.look, 64); w.put(m.level); w.put(m.seen); }
inline void get(Reader& r, Hero& m) { r.text(m.name, 40); r.text(m.body, 16); r.text(m.school, 16); r.text(m.voie, 16); r.bytes(m.look, 64); r.get(m.level); r.get(m.seen); }

struct Dossier { uint64_t epoch = 0; uint32_t rev = 0; std::string state; };
inline void put(Writer& w, const Dossier& m) { w.put(m.epoch); w.put(m.rev); w.bytes(m.state, 16384); }
inline void get(Reader& r, Dossier& m) { r.get(m.epoch); r.get(m.rev); r.bytes(m.state, 16384); }

struct SceneRow { uint64_t scene = 0; std::string region; uint16_t layer = 0; std::string map; std::string run; bool open = false; std::array<uint8_t, 16> deed = {}; };
inline void put(Writer& w, const SceneRow& m) { w.put(m.scene); w.text(m.region, 24); w.put(m.layer); w.text(m.map, 32); w.text(m.run, 24); w.put(m.open); w.raw(m.deed); }
inline void get(Reader& r, SceneRow& m) { r.get(m.scene); r.text(m.region, 24); r.get(m.layer); r.text(m.map, 32); r.text(m.run, 24); r.get(m.open); r.raw(m.deed); }

struct PersonRow { std::string who; std::array<uint8_t, 16> owner = {}; Hero hero; uint64_t epoch = 0; uint64_t scene = 0; std::array<uint8_t, 16> deed = {}; Stage stage = {}; std::string zone; Bonds ties; Dossier dossier; };
inline void put(Writer& w, const PersonRow& m) { w.text(m.who, 24); w.raw(m.owner); put(w, m.hero); w.put(m.epoch); w.put(m.scene); w.raw(m.deed); put(w, m.stage); w.text(m.zone, 32); put(w, m.ties); put(w, m.dossier); }
inline void get(Reader& r, PersonRow& m) { r.text(m.who, 24); r.raw(m.owner); get(r, m.hero); r.get(m.epoch); r.get(m.scene); r.raw(m.deed); get(r, m.stage); r.text(m.zone, 32); get(r, m.ties); get(r, m.dossier); }

struct Pace { uint32_t lease = 0; uint32_t silence = 0; uint32_t linger = 0; uint32_t linger_fight = 0; uint32_t parked = 0; uint32_t leave = 0; };
inline void put(Writer& w, const Pace& m) { w.put(m.lease); w.put(m.silence); w.put(m.linger); w.put(m.linger_fight); w.put(m.parked); w.put(m.leave); }
inline void get(Reader& r, Pace& m) { r.get(m.lease); r.get(m.silence); r.get(m.linger); r.get(m.linger_fight); r.get(m.parked); r.get(m.leave); }

struct VoiceOpen { bool near = false; bool party = false; bool guild = false; };
inline void put(Writer& w, const VoiceOpen& m) { w.put(m.near); w.put(m.party); w.put(m.guild); }
inline void get(Reader& r, VoiceOpen& m) { r.get(m.near); r.get(m.party); r.get(m.guild); }

struct VoiceClip { uint8_t voice = 0; uint8_t gain = 0; uint16_t at = 0; bool end = false; std::string opus; };
inline void put(Writer& w, const VoiceClip& m) { w.put(m.voice); w.put(m.gain); w.put(m.at); w.put(m.end); w.bytes(m.opus, 200); }
inline void get(Reader& r, VoiceClip& m) { r.get(m.voice); r.get(m.gain); r.get(m.at); r.get(m.end); r.bytes(m.opus, 200); }

struct VoiceName { uint8_t voice = 0; std::string who; VoiceChannel channel = {}; VoiceMode mode = {}; uint64_t at_ms = 0; std::array<uint8_t, 16> proof = {}; };
inline void put(Writer& w, const VoiceName& m) { w.put(m.voice); w.text(m.who, 24); put(w, m.channel); put(w, m.mode); w.put(m.at_ms); w.raw(m.proof); }
inline void get(Reader& r, VoiceName& m) { r.get(m.voice); r.text(m.who, 24); get(r, m.channel); get(r, m.mode); r.get(m.at_ms); r.raw(m.proof); }

struct VoiceSpot { uint64_t epoch = 0; float x = 0; float y = 0; float z = 0; };
inline void put(Writer& w, const VoiceSpot& m) { w.put(m.epoch); w.put(m.x); w.put(m.y); w.put(m.z); }
inline void get(Reader& r, VoiceSpot& m) { r.get(m.epoch); r.get(m.x); r.get(m.y); r.get(m.z); }

struct VoicePair { uint64_t a = 0; uint64_t b = 0; };
inline void put(Writer& w, const VoicePair& m) { w.put(m.a); w.put(m.b); }
inline void get(Reader& r, VoicePair& m) { r.get(m.a); r.get(m.b); }

struct VoiceWall { uint64_t a = 0; uint64_t b = 0; uint8_t walls = 0; };
inline void put(Writer& w, const VoiceWall& m) { w.put(m.a); w.put(m.b); w.put(m.walls); }
inline void get(Reader& r, VoiceWall& m) { r.get(m.a); r.get(m.b); r.get(m.walls); }

// Poignée de main d'un service, dans les deux sens, avant tout autre message. `passport` ne voyage pas seul : c'est ce que contient le champ du même nom, signé par le service des comptes. Il dit quel compte joue, jamais quel personnage. `permit`, de même : les canaux de voix ouverts à ce compte, sans dire pourquoi. Aucun âge n'y figure. Le plus récemment signé, `issued_ms`, remplace les autres : un accord retiré ne revient pas avec une vieille feuille.
namespace gate {

struct Challenge { static constexpr uint8_t kTag = 0; std::array<uint8_t, 32> nonce = {}; };
inline void put(Writer& w, const Challenge& m) { w.raw(m.nonce); }
inline void get(Reader& r, Challenge& m) { r.raw(m.nonce); }

struct Proof { static constexpr uint8_t kTag = 1; Role role = {}; std::string id; std::array<uint8_t, 32> nonce = {}; std::array<uint8_t, 32> mac = {}; };
inline void put(Writer& w, const Proof& m) { put(w, m.role); w.text(m.id, 24); w.raw(m.nonce); w.raw(m.mac); }
inline void get(Reader& r, Proof& m) { get(r, m.role); r.text(m.id, 24); r.raw(m.nonce); r.raw(m.mac); }

struct Accept { static constexpr uint8_t kTag = 2; std::array<uint8_t, 32> mac = {}; };
inline void put(Writer& w, const Accept& m) { w.raw(m.mac); }
inline void get(Reader& r, Accept& m) { r.raw(m.mac); }

struct Passport { static constexpr uint8_t kTag = 3; std::string account; uint64_t expires_ms = 0; std::array<uint8_t, 64> signature = {}; };
inline void put(Writer& w, const Passport& m) { w.text(m.account, 64); w.put(m.expires_ms); w.raw(m.signature); }
inline void get(Reader& r, Passport& m) { r.text(m.account, 64); r.get(m.expires_ms); r.raw(m.signature); }

struct Permit { static constexpr uint8_t kTag = 4; std::string account; VoiceOpen open; uint64_t issued_ms = 0; uint64_t expires_ms = 0; std::array<uint8_t, 64> signature = {}; };
inline void put(Writer& w, const Permit& m) { w.text(m.account, 64); put(w, m.open); w.put(m.issued_ms); w.put(m.expires_ms); w.raw(m.signature); }
inline void get(Reader& r, Permit& m) { r.text(m.account, 64); get(r, m.open); r.get(m.issued_ms); r.get(m.expires_ms); r.raw(m.signature); }

// Lit un message entier et appelle `h` avec son type. Rend false si un seul octet ne va pas.
template <class H> bool decode(std::string_view bytes, H&& h) {
    Reader r(bytes);
    uint8_t tag = 0;
    r.get(tag);
    if (!r.ok) return false;
    switch (tag) {
        case Challenge::kTag: { Challenge m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Proof::kTag: { Proof m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Accept::kTag: { Accept m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Passport::kTag: { Passport m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Permit::kTag: { Permit m; get(r, m); if (!r.done()) return false; h(m); return true; }
        default: return false;
    }
}
}  // namespace gate

// Du jeu vers le Royaume, par la WebSocket chiffrée. `hello`, redit pendant la partie avec un passeport neuf du même compte, prolonge la connexion. Avant `enter`, seules comptent les demandes `heroes` et `hero.*`, qui parlent des personnages du compte. `voice` montre le permis, après `playing` et à chaque connexion : signé plus tard que le dernier, il prolonge la place qui tient ; le même, redit, en demande une neuve.
namespace client_up {

struct Hello { static constexpr uint8_t kTag = 0; uint64_t contract = 0; std::string passport; };
inline void put(Writer& w, const Hello& m) { w.put(m.contract); w.bytes(m.passport, 512); }
inline void get(Reader& r, Hello& m) { r.get(m.contract); r.bytes(m.passport, 512); }

struct Enter { static constexpr uint8_t kTag = 1; std::string who; };
inline void put(Writer& w, const Enter& m) { w.text(m.who, 24); }
inline void get(Reader& r, Enter& m) { r.text(m.who, 24); }

struct Join { static constexpr uint8_t kTag = 2; };
inline void put([[maybe_unused]] Writer& w, [[maybe_unused]] const Join& m) {  }
inline void get([[maybe_unused]] Reader& r, [[maybe_unused]] Join& m) {  }

struct Leave { static constexpr uint8_t kTag = 3; };
inline void put([[maybe_unused]] Writer& w, [[maybe_unused]] const Leave& m) {  }
inline void get([[maybe_unused]] Reader& r, [[maybe_unused]] Leave& m) {  }

struct Act { static constexpr uint8_t kTag = 4; std::string key; std::string command; std::vector<Value> args; };
inline void put(Writer& w, const Act& m) { w.text(m.key, 40); w.text(m.command, 32); w.count(m.args.size(), 8); for (auto& x : m.args) { w.put(x); } }
inline void get(Reader& r, Act& m) { r.text(m.key, 40); r.text(m.command, 32); for (size_t n = r.count(8); n && r.ok; --n) { m.args.emplace_back(); r.get(m.args.back()); } }

struct Ask { static constexpr uint8_t kTag = 5; uint32_t n = 0; std::string view; std::vector<Value> args; };
inline void put(Writer& w, const Ask& m) { w.put(m.n); w.text(m.view, 32); w.count(m.args.size(), 4); for (auto& x : m.args) { w.put(x); } }
inline void get(Reader& r, Ask& m) { r.get(m.n); r.text(m.view, 32); for (size_t n = r.count(4); n && r.ok; --n) { m.args.emplace_back(); r.get(m.args.back()); } }

struct Say { static constexpr uint8_t kTag = 6; Channel channel = {}; std::string to; std::string text; };
inline void put(Writer& w, const Say& m) { put(w, m.channel); w.text(m.to, 40); w.text(m.text, 960); }
inline void get(Reader& r, Say& m) { get(r, m.channel); r.text(m.to, 40); r.text(m.text, 960); }

struct Party { static constexpr uint8_t kTag = 7; PartyAct act = {}; std::string who; };
inline void put(Writer& w, const Party& m) { put(w, m.act); w.text(m.who, 40); }
inline void get(Reader& r, Party& m) { get(r, m.act); r.text(m.who, 40); }

struct Report { static constexpr uint8_t kTag = 8; std::string who; Blame blame = {}; std::string text; };
inline void put(Writer& w, const Report& m) { w.text(m.who, 24); put(w, m.blame); w.text(m.text, 400); }
inline void get(Reader& r, Report& m) { r.text(m.who, 24); get(r, m.blame); r.text(m.text, 400); }

struct Ping { static constexpr uint8_t kTag = 9; uint32_t t = 0; };
inline void put(Writer& w, const Ping& m) { w.put(m.t); }
inline void get(Reader& r, Ping& m) { r.get(m.t); }

struct Voice { static constexpr uint8_t kTag = 10; std::string permit; };
inline void put(Writer& w, const Voice& m) { w.bytes(m.permit, 256); }
inline void get(Reader& r, Voice& m) { r.bytes(m.permit, 256); }

// Lit un message entier et appelle `h` avec son type. Rend false si un seul octet ne va pas.
template <class H> bool decode(std::string_view bytes, H&& h) {
    Reader r(bytes);
    uint8_t tag = 0;
    r.get(tag);
    if (!r.ok) return false;
    switch (tag) {
        case Hello::kTag: { Hello m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Enter::kTag: { Enter m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Join::kTag: { Join m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Leave::kTag: { Leave m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Act::kTag: { Act m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Ask::kTag: { Ask m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Say::kTag: { Say m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Party::kTag: { Party m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Report::kTag: { Report m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Ping::kTag: { Ping m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Voice::kTag: { Voice m; get(r, m); if (!r.done()) return false; h(m); return true; }
        default: return false;
    }
}
}  // namespace client_up

// Du Royaume vers le jeu. Une demande n'a que deux issues sûres : `done`, qui est définitif, et rien d'autre. `again`, ou une connexion perdue, veut dire « peut-être faite » : renvoyer la même clé après `wait_ms`, elle ne comptera qu'une fois. Un jeu garde au plus 16 demandes sans réponse. `playing` : ce personnage est choisi, sa place arrive. `news` : quelque chose vient de changer pour cette personne ou pour tout le monde, d'après le grand livre ; `value` est la page à jour, ou de quoi la redemander. Il peut se perdre avec la connexion : au retour, le jeu relit ses pages. `voice` : place chez le relais vocal, une clé neuve à chaque fois ; `voiceless` : pourquoi il n'y en a pas.
namespace client_down {

struct Welcome { static constexpr uint8_t kTag = 0; uint64_t server_ms = 0; uint64_t opened_ms = 0; };
inline void put(Writer& w, const Welcome& m) { w.put(m.server_ms); w.put(m.opened_ms); }
inline void get(Reader& r, Welcome& m) { r.get(m.server_ms); r.get(m.opened_ms); }

struct Playing { static constexpr uint8_t kTag = 1; std::string who; std::string name; };
inline void put(Writer& w, const Playing& m) { w.text(m.who, 24); w.text(m.name, 40); }
inline void get(Reader& r, Playing& m) { r.text(m.who, 24); r.text(m.name, 40); }

struct Seat { static constexpr uint8_t kTag = 2; std::string region; uint16_t layer = 0; std::string address; uint16_t port = 0; std::array<uint8_t, 16> ticket = {}; std::array<uint8_t, 32> key = {}; uint32_t lives_ms = 0; };
inline void put(Writer& w, const Seat& m) { w.text(m.region, 24); w.put(m.layer); w.text(m.address, 64); w.put(m.port); w.raw(m.ticket); w.raw(m.key); w.put(m.lives_ms); }
inline void get(Reader& r, Seat& m) { r.text(m.region, 24); r.get(m.layer); r.text(m.address, 64); r.get(m.port); r.raw(m.ticket); r.raw(m.key); r.get(m.lives_ms); }

struct Wait { static constexpr uint8_t kTag = 3; Delay why = {}; uint32_t place = 0; };
inline void put(Writer& w, const Wait& m) { put(w, m.why); w.put(m.place); }
inline void get(Reader& r, Wait& m) { get(r, m.why); r.get(m.place); }

struct Placed { static constexpr uint8_t kTag = 4; std::string region; uint16_t layer = 0; };
inline void put(Writer& w, const Placed& m) { w.text(m.region, 24); w.put(m.layer); }
inline void get(Reader& r, Placed& m) { r.text(m.region, 24); r.get(m.layer); }

struct Done { static constexpr uint8_t kTag = 5; std::string key; bool ok = false; Value result; std::string why; };
inline void put(Writer& w, const Done& m) { w.text(m.key, 40); w.put(m.ok); w.put(m.result); w.text(m.why, 240); }
inline void get(Reader& r, Done& m) { r.text(m.key, 40); r.get(m.ok); r.get(m.result); r.text(m.why, 240); }

struct Again { static constexpr uint8_t kTag = 6; std::string key; uint32_t wait_ms = 0; };
inline void put(Writer& w, const Again& m) { w.text(m.key, 40); w.put(m.wait_ms); }
inline void get(Reader& r, Again& m) { r.text(m.key, 40); r.get(m.wait_ms); }

struct Answer { static constexpr uint8_t kTag = 7; uint32_t n = 0; bool ok = false; Value result; std::string why; };
inline void put(Writer& w, const Answer& m) { w.put(m.n); w.put(m.ok); w.put(m.result); w.text(m.why, 240); }
inline void get(Reader& r, Answer& m) { r.get(m.n); r.get(m.ok); r.get(m.result); r.text(m.why, 240); }

struct Heard { static constexpr uint8_t kTag = 8; Channel channel = {}; std::string who; std::string name; std::string to; std::string text; uint64_t at_ms = 0; };
inline void put(Writer& w, const Heard& m) { put(w, m.channel); w.text(m.who, 24); w.text(m.name, 40); w.text(m.to, 40); w.text(m.text, 960); w.put(m.at_ms); }
inline void get(Reader& r, Heard& m) { get(r, m.channel); r.text(m.who, 24); r.text(m.name, 40); r.text(m.to, 40); r.text(m.text, 960); r.get(m.at_ms); }

struct Party { static constexpr uint8_t kTag = 9; std::string leader; std::vector<Member> members; };
inline void put(Writer& w, const Party& m) { w.text(m.leader, 24); w.count(m.members.size(), 8); for (auto& x : m.members) { put(w, x); } }
inline void get(Reader& r, Party& m) { r.text(m.leader, 24); for (size_t n = r.count(8); n && r.ok; --n) { m.members.emplace_back(); get(r, m.members.back()); } }

struct Invited { static constexpr uint8_t kTag = 10; std::string who; std::string name; };
inline void put(Writer& w, const Invited& m) { w.text(m.who, 24); w.text(m.name, 40); }
inline void get(Reader& r, Invited& m) { r.text(m.who, 24); r.text(m.name, 40); }

struct Notice { static constexpr uint8_t kTag = 11; Tone kind = {}; std::string text; };
inline void put(Writer& w, const Notice& m) { put(w, m.kind); w.text(m.text, 400); }
inline void get(Reader& r, Notice& m) { get(r, m.kind); r.text(m.text, 400); }

struct News { static constexpr uint8_t kTag = 12; std::string kind; Value value; };
inline void put(Writer& w, const News& m) { w.text(m.kind, 24); w.put(m.value); }
inline void get(Reader& r, News& m) { r.text(m.kind, 24); r.get(m.value); }

struct Refused { static constexpr uint8_t kTag = 13; std::string what; std::string why; };
inline void put(Writer& w, const Refused& m) { w.text(m.what, 24); w.text(m.why, 240); }
inline void get(Reader& r, Refused& m) { r.text(m.what, 24); r.text(m.why, 240); }

struct Pong { static constexpr uint8_t kTag = 14; uint32_t t = 0; uint64_t server_ms = 0; };
inline void put(Writer& w, const Pong& m) { w.put(m.t); w.put(m.server_ms); }
inline void get(Reader& r, Pong& m) { r.get(m.t); r.get(m.server_ms); }

struct Closed { static constexpr uint8_t kTag = 15; End why = {}; std::string text; };
inline void put(Writer& w, const Closed& m) { put(w, m.why); w.text(m.text, 240); }
inline void get(Reader& r, Closed& m) { get(r, m.why); r.text(m.text, 240); }

struct Voice { static constexpr uint8_t kTag = 16; uint32_t seat = 0; std::array<uint8_t, 32> key = {}; std::string address; uint16_t port = 0; };
inline void put(Writer& w, const Voice& m) { w.put(m.seat); w.raw(m.key); w.text(m.address, 64); w.put(m.port); }
inline void get(Reader& r, Voice& m) { r.get(m.seat); r.raw(m.key); r.text(m.address, 64); r.get(m.port); }

struct Voiceless { static constexpr uint8_t kTag = 17; VoiceOff why = {}; };
inline void put(Writer& w, const Voiceless& m) { put(w, m.why); }
inline void get(Reader& r, Voiceless& m) { get(r, m.why); }

// Lit un message entier et appelle `h` avec son type. Rend false si un seul octet ne va pas.
template <class H> bool decode(std::string_view bytes, H&& h) {
    Reader r(bytes);
    uint8_t tag = 0;
    r.get(tag);
    if (!r.ok) return false;
    switch (tag) {
        case Welcome::kTag: { Welcome m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Playing::kTag: { Playing m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Seat::kTag: { Seat m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Wait::kTag: { Wait m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Placed::kTag: { Placed m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Done::kTag: { Done m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Again::kTag: { Again m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Answer::kTag: { Answer m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Heard::kTag: { Heard m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Party::kTag: { Party m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Invited::kTag: { Invited m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Notice::kTag: { Notice m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case News::kTag: { News m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Refused::kTag: { Refused m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Pong::kTag: { Pong m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Closed::kTag: { Closed m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Voice::kTag: { Voice m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Voiceless::kTag: { Voiceless m; get(r, m); if (!r.done()) return false; h(m); return true; }
        default: return false;
    }
}
}  // namespace client_down

// D'un serveur de zone vers le Royaume. `here` ouvre la présentation : `people` annonce combien de lignes suivent, en autant de messages `people` qu'il en faut ; le Royaume ne croit rien avant la dernière. `past` : naissances des serveurs qui ont tenu le même verrou que celui-ci, mortes à coup sûr. `deed` : le titre reçu avec la scène ou la place, rendu tel quel ; sans titre valable, une ligne ne vaut rien. Un corps à qui l'on dit `expect` ou `drop` finit toujours par un `gone`. `owing` : plus de corps, seulement des faits à faire enregistrer.
namespace zone_up {

struct Here { static constexpr uint8_t kTag = 0; uint64_t contract = 0; uint64_t boot = 0; std::vector<uint64_t> past; std::string address; uint16_t port = 0; uint8_t slots = 0; std::vector<std::string> regions; std::vector<SceneRow> scenes; uint32_t people = 0; };
inline void put(Writer& w, const Here& m) { w.put(m.contract); w.put(m.boot); w.count(m.past.size(), 16); for (auto& x : m.past) { w.put(x); } w.text(m.address, 64); w.put(m.port); w.put(m.slots); w.count(m.regions.size(), 32); for (auto& x : m.regions) { w.text(x, 24); } w.count(m.scenes.size(), 64); for (auto& x : m.scenes) { put(w, x); } w.put(m.people); }
inline void get(Reader& r, Here& m) { r.get(m.contract); r.get(m.boot); for (size_t n = r.count(16); n && r.ok; --n) { m.past.emplace_back(); r.get(m.past.back()); } r.text(m.address, 64); r.get(m.port); r.get(m.slots); for (size_t n = r.count(32); n && r.ok; --n) { m.regions.emplace_back(); r.text(m.regions.back(), 24); } for (size_t n = r.count(64); n && r.ok; --n) { m.scenes.emplace_back(); get(r, m.scenes.back()); } r.get(m.people); }

struct People { static constexpr uint8_t kTag = 1; std::vector<PersonRow> rows; };
inline void put(Writer& w, const People& m) { w.count(m.rows.size(), 256); for (auto& x : m.rows) { put(w, x); } }
inline void get(Reader& r, People& m) { for (size_t n = r.count(256); n && r.ok; --n) { m.rows.emplace_back(); get(r, m.rows.back()); } }

struct Opened { static constexpr uint8_t kTag = 2; uint64_t scene = 0; };
inline void put(Writer& w, const Opened& m) { w.put(m.scene); }
inline void get(Reader& r, Opened& m) { r.get(m.scene); }

struct Closed { static constexpr uint8_t kTag = 3; uint64_t scene = 0; };
inline void put(Writer& w, const Closed& m) { w.put(m.scene); }
inline void get(Reader& r, Closed& m) { r.get(m.scene); }

struct Ready { static constexpr uint8_t kTag = 4; std::string who; uint64_t epoch = 0; };
inline void put(Writer& w, const Ready& m) { w.text(m.who, 24); w.put(m.epoch); }
inline void get(Reader& r, Ready& m) { r.text(m.who, 24); r.get(m.epoch); }

struct Arrived { static constexpr uint8_t kTag = 5; std::string who; uint64_t epoch = 0; };
inline void put(Writer& w, const Arrived& m) { w.text(m.who, 24); w.put(m.epoch); }
inline void get(Reader& r, Arrived& m) { r.text(m.who, 24); r.get(m.epoch); }

struct Door { static constexpr uint8_t kTag = 6; std::string who; uint64_t epoch = 0; std::string door; };
inline void put(Writer& w, const Door& m) { w.text(m.who, 24); w.put(m.epoch); w.text(m.door, 32); }
inline void get(Reader& r, Door& m) { r.text(m.who, 24); r.get(m.epoch); r.text(m.door, 32); }

struct Gone { static constexpr uint8_t kTag = 7; std::string who; uint64_t epoch = 0; Exit exit = {}; Dossier dossier; };
inline void put(Writer& w, const Gone& m) { w.text(m.who, 24); w.put(m.epoch); put(w, m.exit); put(w, m.dossier); }
inline void get(Reader& r, Gone& m) { r.text(m.who, 24); r.get(m.epoch); get(r, m.exit); get(r, m.dossier); }

struct Stays { static constexpr uint8_t kTag = 8; std::string who; uint64_t epoch = 0; std::string why; };
inline void put(Writer& w, const Stays& m) { w.text(m.who, 24); w.put(m.epoch); w.text(m.why, 240); }
inline void get(Reader& r, Stays& m) { r.text(m.who, 24); r.get(m.epoch); r.text(m.why, 240); }

struct Keep { static constexpr uint8_t kTag = 9; std::string who; Dossier dossier; };
inline void put(Writer& w, const Keep& m) { w.text(m.who, 24); put(w, m.dossier); }
inline void get(Reader& r, Keep& m) { r.text(m.who, 24); get(r, m.dossier); }

struct Fact { static constexpr uint8_t kTag = 10; uint64_t n = 0; std::string id; std::string who; uint64_t epoch = 0; std::string kind; std::vector<Value> args; };
inline void put(Writer& w, const Fact& m) { w.put(m.n); w.text(m.id, 64); w.text(m.who, 24); w.put(m.epoch); w.text(m.kind, 24); w.count(m.args.size(), 8); for (auto& x : m.args) { w.put(x); } }
inline void get(Reader& r, Fact& m) { r.get(m.n); r.text(m.id, 64); r.text(m.who, 24); r.get(m.epoch); r.text(m.kind, 24); for (size_t n = r.count(8); n && r.ok; --n) { m.args.emplace_back(); r.get(m.args.back()); } }

struct Ears { static constexpr uint8_t kTag = 11; uint32_t n = 0; std::vector<std::string> who; };
inline void put(Writer& w, const Ears& m) { w.put(m.n); w.count(m.who.size(), 128); for (auto& x : m.who) { w.text(x, 24); } }
inline void get(Reader& r, Ears& m) { r.get(m.n); for (size_t n = r.count(128); n && r.ok; --n) { m.who.emplace_back(); r.text(m.who.back(), 24); } }

struct Stop { static constexpr uint8_t kTag = 12; };
inline void put([[maybe_unused]] Writer& w, [[maybe_unused]] const Stop& m) {  }
inline void get([[maybe_unused]] Reader& r, [[maybe_unused]] Stop& m) {  }

struct Beat { static constexpr uint8_t kTag = 13; uint32_t n = 0; uint32_t tick_p95_us = 0; uint16_t players = 0; };
inline void put(Writer& w, const Beat& m) { w.put(m.n); w.put(m.tick_p95_us); w.put(m.players); }
inline void get(Reader& r, Beat& m) { r.get(m.n); r.get(m.tick_p95_us); r.get(m.players); }

struct Signal { static constexpr uint8_t kTag = 14; std::string who; std::string kind; float score = 0; std::string detail; };
inline void put(Writer& w, const Signal& m) { w.text(m.who, 24); w.text(m.kind, 24); w.put(m.score); w.text(m.detail, 240); }
inline void get(Reader& r, Signal& m) { r.text(m.who, 24); r.text(m.kind, 24); r.get(m.score); r.text(m.detail, 240); }

// Lit un message entier et appelle `h` avec son type. Rend false si un seul octet ne va pas.
template <class H> bool decode(std::string_view bytes, H&& h) {
    Reader r(bytes);
    uint8_t tag = 0;
    r.get(tag);
    if (!r.ok) return false;
    switch (tag) {
        case Here::kTag: { Here m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case People::kTag: { People m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Opened::kTag: { Opened m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Closed::kTag: { Closed m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Ready::kTag: { Ready m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Arrived::kTag: { Arrived m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Door::kTag: { Door m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Gone::kTag: { Gone m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Stays::kTag: { Stays m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Keep::kTag: { Keep m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Fact::kTag: { Fact m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Ears::kTag: { Ears m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Stop::kTag: { Stop m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Beat::kTag: { Beat m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Signal::kTag: { Signal m; get(r, m); if (!r.done()) return false; h(m); return true; }
        default: return false;
    }
}
}  // namespace zone_up

// Du Royaume vers un serveur de zone. `pace` : les durées que la zone doit tenir, en millisecondes. Écrites aussi dans la zone, elles pourraient différer, et deux corps vivraient en même temps. `hero` : la fiche vient de changer ; la zone joue avec ce niveau et montre `seen` à ceux qui regardent. `world`, sujet « ledger » : naissance du grand livre ; quand elle change, il ne connaît plus personne, et la zone lui redit la fiche et le lieu de chacun. `away` : un autre serveur porte ce nom et vit peut-être encore ; rappeler plus tard. `dossier` : la dernière copie connue, datée par la place où elle fut écrite (`epoch`) et son rang (`rev`) ; entre deux copies, la plus grande date gagne. `owner` : le compte, sous une forme que seul le Royaume sait reconnaître. `voice` : où dire les positions de ceux dont `ties.voice` est vrai, et d'eux seuls ; une autre place efface la précédente.
namespace zone_down {

struct Hello { static constexpr uint8_t kTag = 0; uint64_t contract = 0; uint64_t server_ms = 0; uint64_t opened_ms = 0; Pace pace; };
inline void put(Writer& w, const Hello& m) { w.put(m.contract); w.put(m.server_ms); w.put(m.opened_ms); put(w, m.pace); }
inline void get(Reader& r, Hello& m) { r.get(m.contract); r.get(m.server_ms); r.get(m.opened_ms); get(r, m.pace); }

struct Away { static constexpr uint8_t kTag = 1; std::string why; };
inline void put(Writer& w, const Away& m) { w.text(m.why, 240); }
inline void get(Reader& r, Away& m) { r.text(m.why, 240); }

struct Open { static constexpr uint8_t kTag = 2; uint64_t scene = 0; std::string region; uint16_t layer = 0; uint64_t seed = 0; std::string map; std::string run; std::array<uint8_t, 16> deed = {}; };
inline void put(Writer& w, const Open& m) { w.put(m.scene); w.text(m.region, 24); w.put(m.layer); w.put(m.seed); w.text(m.map, 32); w.text(m.run, 24); w.raw(m.deed); }
inline void get(Reader& r, Open& m) { r.get(m.scene); r.text(m.region, 24); r.get(m.layer); r.get(m.seed); r.text(m.map, 32); r.text(m.run, 24); r.raw(m.deed); }

struct Close { static constexpr uint8_t kTag = 3; uint64_t scene = 0; };
inline void put(Writer& w, const Close& m) { w.put(m.scene); }
inline void get(Reader& r, Close& m) { r.get(m.scene); }

struct Expect { static constexpr uint8_t kTag = 4; std::string who; std::array<uint8_t, 16> owner = {}; net::Hero hero; uint64_t epoch = 0; uint64_t scene = 0; std::array<uint8_t, 16> deed = {}; std::array<uint8_t, 16> ticket = {}; std::array<uint8_t, 32> key = {}; uint32_t lives_ms = 0; std::string door; Bonds ties; Dossier dossier; };
inline void put(Writer& w, const Expect& m) { w.text(m.who, 24); w.raw(m.owner); put(w, m.hero); w.put(m.epoch); w.put(m.scene); w.raw(m.deed); w.raw(m.ticket); w.raw(m.key); w.put(m.lives_ms); w.text(m.door, 32); put(w, m.ties); put(w, m.dossier); }
inline void get(Reader& r, Expect& m) { r.text(m.who, 24); r.raw(m.owner); get(r, m.hero); r.get(m.epoch); r.get(m.scene); r.raw(m.deed); r.raw(m.ticket); r.raw(m.key); r.get(m.lives_ms); r.text(m.door, 32); get(r, m.ties); get(r, m.dossier); }

struct Hero { static constexpr uint8_t kTag = 5; std::string who; net::Hero hero; };
inline void put(Writer& w, const Hero& m) { w.text(m.who, 24); put(w, m.hero); }
inline void get(Reader& r, Hero& m) { r.text(m.who, 24); get(r, m.hero); }

struct Release { static constexpr uint8_t kTag = 6; std::string who; uint64_t epoch = 0; bool now = false; };
inline void put(Writer& w, const Release& m) { w.text(m.who, 24); w.put(m.epoch); w.put(m.now); }
inline void get(Reader& r, Release& m) { r.text(m.who, 24); r.get(m.epoch); r.get(m.now); }

struct Drop { static constexpr uint8_t kTag = 7; std::string who; uint64_t epoch = 0; };
inline void put(Writer& w, const Drop& m) { w.text(m.who, 24); w.put(m.epoch); }
inline void get(Reader& r, Drop& m) { r.text(m.who, 24); r.get(m.epoch); }

struct Forget { static constexpr uint8_t kTag = 8; std::string who; uint64_t epoch = 0; };
inline void put(Writer& w, const Forget& m) { w.text(m.who, 24); w.put(m.epoch); }
inline void get(Reader& r, Forget& m) { r.text(m.who, 24); r.get(m.epoch); }

struct Refused { static constexpr uint8_t kTag = 9; std::string who; uint64_t epoch = 0; std::string door; std::string why; };
inline void put(Writer& w, const Refused& m) { w.text(m.who, 24); w.put(m.epoch); w.text(m.door, 32); w.text(m.why, 240); }
inline void get(Reader& r, Refused& m) { r.text(m.who, 24); r.get(m.epoch); r.text(m.door, 32); r.text(m.why, 240); }

struct Ties { static constexpr uint8_t kTag = 10; std::string who; Bonds ties; };
inline void put(Writer& w, const Ties& m) { w.text(m.who, 24); put(w, m.ties); }
inline void get(Reader& r, Ties& m) { r.text(m.who, 24); get(r, m.ties); }

struct Noted { static constexpr uint8_t kTag = 11; uint64_t n = 0; bool ok = false; Value result; std::string why; };
inline void put(Writer& w, const Noted& m) { w.put(m.n); w.put(m.ok); w.put(m.result); w.text(m.why, 240); }
inline void get(Reader& r, Noted& m) { r.get(m.n); r.get(m.ok); r.get(m.result); r.text(m.why, 240); }

struct Later { static constexpr uint8_t kTag = 12; uint64_t n = 0; };
inline void put(Writer& w, const Later& m) { w.put(m.n); }
inline void get(Reader& r, Later& m) { r.get(m.n); }

struct Listen { static constexpr uint8_t kTag = 13; uint32_t n = 0; std::string who; };
inline void put(Writer& w, const Listen& m) { w.put(m.n); w.text(m.who, 24); }
inline void get(Reader& r, Listen& m) { r.get(m.n); r.text(m.who, 24); }

struct World { static constexpr uint8_t kTag = 14; std::string topic; Value value; };
inline void put(Writer& w, const World& m) { w.text(m.topic, 24); w.put(m.value); }
inline void get(Reader& r, World& m) { r.text(m.topic, 24); r.get(m.value); }

struct Beat { static constexpr uint8_t kTag = 15; uint32_t n = 0; uint64_t server_ms = 0; };
inline void put(Writer& w, const Beat& m) { w.put(m.n); w.put(m.server_ms); }
inline void get(Reader& r, Beat& m) { r.get(m.n); r.get(m.server_ms); }

struct Voice { static constexpr uint8_t kTag = 16; uint32_t seat = 0; std::array<uint8_t, 32> key = {}; std::string address; uint16_t port = 0; };
inline void put(Writer& w, const Voice& m) { w.put(m.seat); w.raw(m.key); w.text(m.address, 64); w.put(m.port); }
inline void get(Reader& r, Voice& m) { r.get(m.seat); r.raw(m.key); r.text(m.address, 64); r.get(m.port); }

struct Voiceless { static constexpr uint8_t kTag = 17; };
inline void put([[maybe_unused]] Writer& w, [[maybe_unused]] const Voiceless& m) {  }
inline void get([[maybe_unused]] Reader& r, [[maybe_unused]] Voiceless& m) {  }

// Lit un message entier et appelle `h` avec son type. Rend false si un seul octet ne va pas.
template <class H> bool decode(std::string_view bytes, H&& h) {
    Reader r(bytes);
    uint8_t tag = 0;
    r.get(tag);
    if (!r.ok) return false;
    switch (tag) {
        case Hello::kTag: { Hello m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Away::kTag: { Away m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Open::kTag: { Open m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Close::kTag: { Close m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Expect::kTag: { Expect m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Hero::kTag: { Hero m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Release::kTag: { Release m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Drop::kTag: { Drop m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Forget::kTag: { Forget m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Refused::kTag: { Refused m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Ties::kTag: { Ties m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Noted::kTag: { Noted m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Later::kTag: { Later m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Listen::kTag: { Listen m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case World::kTag: { World m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Beat::kTag: { Beat m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Voice::kTag: { Voice m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Voiceless::kTag: { Voiceless m; get(r, m); if (!r.done()) return false; h(m); return true; }
        default: return false;
    }
}
}  // namespace zone_down

// Du grand livre vers le Royaume. `past` : naissances des livres qui ont tenu le même verrou que celui-ci, morts à coup sûr. `beat` : réponse à chaque `clock`. `hero` : la fiche d'un personnage, à sa demande ou quand elle change ; le livre seul décide du niveau (`level`) et de ce que les autres voient (`seen` : plaques, titre, tenue gagnée, guilde, ancienneté) ; `erased` : ce personnage n'existe plus. `join` : la règle vient de mettre ces deux personnes dans le même groupe ; le Royaume, qui tient les groupes, le fait ou redit le vrai. `tell` et `cry` : une nouvelle, pour une personne ou pour tout le monde. `shut` : les comptes que cette personne n'entend plus, et ses réglages de voix ; changer de personnage n'y change rien. `silent_ms`, heure où sa voix revient après des signalements. `blame` : une voix signalée, que l'équipe doit relire, dite avant le `did` de la demande, puis redite à chaque nouveau lien tant que l'équipe n'a pas tranché, un jour au plus ; le Royaume ne l'écrit qu'une fois.
namespace ledger_up {

struct Here { static constexpr uint8_t kTag = 0; uint64_t contract = 0; uint64_t boot = 0; std::vector<uint64_t> past; };
inline void put(Writer& w, const Here& m) { w.put(m.contract); w.put(m.boot); w.count(m.past.size(), 16); for (auto& x : m.past) { w.put(x); } }
inline void get(Reader& r, Here& m) { r.get(m.contract); r.get(m.boot); for (size_t n = r.count(16); n && r.ok; --n) { m.past.emplace_back(); r.get(m.past.back()); } }

struct Beat { static constexpr uint8_t kTag = 1; };
inline void put([[maybe_unused]] Writer& w, [[maybe_unused]] const Beat& m) {  }
inline void get([[maybe_unused]] Reader& r, [[maybe_unused]] Beat& m) {  }

struct Did { static constexpr uint8_t kTag = 2; uint64_t n = 0; bool ok = false; Value result; std::string why; };
inline void put(Writer& w, const Did& m) { w.put(m.n); w.put(m.ok); w.put(m.result); w.text(m.why, 240); }
inline void get(Reader& r, Did& m) { r.get(m.n); r.get(m.ok); r.get(m.result); r.text(m.why, 240); }

struct Hero { static constexpr uint8_t kTag = 3; std::string who; std::string account; net::Hero hero; };
inline void put(Writer& w, const Hero& m) { w.text(m.who, 24); w.text(m.account, 64); put(w, m.hero); }
inline void get(Reader& r, Hero& m) { r.text(m.who, 24); r.text(m.account, 64); get(r, m.hero); }

struct Erased { static constexpr uint8_t kTag = 4; std::string who; };
inline void put(Writer& w, const Erased& m) { w.text(m.who, 24); }
inline void get(Reader& r, Erased& m) { r.text(m.who, 24); }

struct Ties { static constexpr uint8_t kTag = 5; std::string who; std::string guild; uint64_t party_open_ms = 0; uint64_t guild_open_ms = 0; };
inline void put(Writer& w, const Ties& m) { w.text(m.who, 24); w.text(m.guild, 24); w.put(m.party_open_ms); w.put(m.guild_open_ms); }
inline void get(Reader& r, Ties& m) { r.text(m.who, 24); r.text(m.guild, 24); r.get(m.party_open_ms); r.get(m.guild_open_ms); }

struct Shut { static constexpr uint8_t kTag = 6; std::string who; std::vector<std::string> muted; std::vector<std::string> blocked; bool voice = false; bool foes = false; uint64_t silent_ms = 0; };
inline void put(Writer& w, const Shut& m) { w.text(m.who, 24); w.count(m.muted.size(), 500); for (auto& x : m.muted) { w.text(x, 64); } w.count(m.blocked.size(), 500); for (auto& x : m.blocked) { w.text(x, 64); } w.put(m.voice); w.put(m.foes); w.put(m.silent_ms); }
inline void get(Reader& r, Shut& m) { r.text(m.who, 24); for (size_t n = r.count(500); n && r.ok; --n) { m.muted.emplace_back(); r.text(m.muted.back(), 64); } for (size_t n = r.count(500); n && r.ok; --n) { m.blocked.emplace_back(); r.text(m.blocked.back(), 64); } r.get(m.voice); r.get(m.foes); r.get(m.silent_ms); }

struct Run { static constexpr uint8_t kTag = 7; std::string run; std::string dungeon; std::vector<std::string> members; bool fresh = false; };
inline void put(Writer& w, const Run& m) { w.text(m.run, 24); w.text(m.dungeon, 32); w.count(m.members.size(), 8); for (auto& x : m.members) { w.text(x, 24); } w.put(m.fresh); }
inline void get(Reader& r, Run& m) { r.text(m.run, 24); r.text(m.dungeon, 32); for (size_t n = r.count(8); n && r.ok; --n) { m.members.emplace_back(); r.text(m.members.back(), 24); } r.get(m.fresh); }

struct Over { static constexpr uint8_t kTag = 8; std::string run; };
inline void put(Writer& w, const Over& m) { w.text(m.run, 24); }
inline void get(Reader& r, Over& m) { r.text(m.run, 24); }

struct World { static constexpr uint8_t kTag = 9; std::string topic; Value value; };
inline void put(Writer& w, const World& m) { w.text(m.topic, 24); w.put(m.value); }
inline void get(Reader& r, World& m) { r.text(m.topic, 24); r.get(m.value); }

struct Join { static constexpr uint8_t kTag = 10; std::string who; std::string with; };
inline void put(Writer& w, const Join& m) { w.text(m.who, 24); w.text(m.with, 24); }
inline void get(Reader& r, Join& m) { r.text(m.who, 24); r.text(m.with, 24); }

struct Tell { static constexpr uint8_t kTag = 11; std::string who; std::string kind; Value value; };
inline void put(Writer& w, const Tell& m) { w.text(m.who, 24); w.text(m.kind, 24); w.put(m.value); }
inline void get(Reader& r, Tell& m) { r.text(m.who, 24); r.text(m.kind, 24); r.get(m.value); }

struct Cry { static constexpr uint8_t kTag = 12; std::string kind; Value value; };
inline void put(Writer& w, const Cry& m) { w.text(m.kind, 24); w.put(m.value); }
inline void get(Reader& r, Cry& m) { r.text(m.kind, 24); r.get(m.value); }

struct Alarm { static constexpr uint8_t kTag = 13; std::string text; };
inline void put(Writer& w, const Alarm& m) { w.text(m.text, 400); }
inline void get(Reader& r, Alarm& m) { r.text(m.text, 400); }

struct Blame { static constexpr uint8_t kTag = 14; std::string by; std::string who; uint64_t at_ms = 0; VoiceChannel channel = {}; };
inline void put(Writer& w, const Blame& m) { w.text(m.by, 24); w.text(m.who, 24); w.put(m.at_ms); put(w, m.channel); }
inline void get(Reader& r, Blame& m) { r.text(m.by, 24); r.text(m.who, 24); r.get(m.at_ms); get(r, m.channel); }

// Lit un message entier et appelle `h` avec son type. Rend false si un seul octet ne va pas.
template <class H> bool decode(std::string_view bytes, H&& h) {
    Reader r(bytes);
    uint8_t tag = 0;
    r.get(tag);
    if (!r.ok) return false;
    switch (tag) {
        case Here::kTag: { Here m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Beat::kTag: { Beat m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Did::kTag: { Did m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Hero::kTag: { Hero m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Erased::kTag: { Erased m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Ties::kTag: { Ties m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Shut::kTag: { Shut m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Run::kTag: { Run m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Over::kTag: { Over m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case World::kTag: { World m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Join::kTag: { Join m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Tell::kTag: { Tell m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Cry::kTag: { Cry m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Alarm::kTag: { Alarm m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Blame::kTag: { Blame m; get(r, m); if (!r.done()) return false; h(m); return true; }
        default: return false;
    }
}
}  // namespace ledger_up

// Du Royaume vers le grand livre. `birth` : numéro de naissance offert à un livre qui n'en a pas encore ; celui qui en a un garde le sien. `away` : un autre livre tient la banque ; rappeler plus tard. `who`, dans `act` et `ask` : un personnage, ou « @compte » pour les demandes `hero.*`. `recall` : la personne n'est pas dans le monde ; redire ce que cette demande a donné si elle a déjà été faite, sinon la refuser. Une clé refusée le reste : sa réponse ne change jamais. Un fait sur un personnage supprimé est refusé. `pick` : ce personnage est-il à ce compte ? Répondre `hero`, puis `did`. `known` : un personnage que le Royaume connaît, à reprendre s'il manque. `out` : cette personne vient de sortir du donjon par la porte ; une panne, elle, ne fait sortir personne. `order` : une décision de l'équipe, prise par la porte d'administration ; répondre `did`.
namespace ledger_down {

struct Hello { static constexpr uint8_t kTag = 0; uint64_t contract = 0; uint64_t server_ms = 0; uint64_t opened_ms = 0; uint64_t birth = 0; };
inline void put(Writer& w, const Hello& m) { w.put(m.contract); w.put(m.server_ms); w.put(m.opened_ms); w.put(m.birth); }
inline void get(Reader& r, Hello& m) { r.get(m.contract); r.get(m.server_ms); r.get(m.opened_ms); r.get(m.birth); }

struct Away { static constexpr uint8_t kTag = 1; std::string why; };
inline void put(Writer& w, const Away& m) { w.text(m.why, 240); }
inline void get(Reader& r, Away& m) { r.text(m.why, 240); }

struct Act { static constexpr uint8_t kTag = 2; uint64_t n = 0; std::string who; std::string key; std::string command; std::vector<Value> args; bool recall = false; };
inline void put(Writer& w, const Act& m) { w.put(m.n); w.text(m.who, 66); w.text(m.key, 40); w.text(m.command, 32); w.count(m.args.size(), 8); for (auto& x : m.args) { w.put(x); } w.put(m.recall); }
inline void get(Reader& r, Act& m) { r.get(m.n); r.text(m.who, 66); r.text(m.key, 40); r.text(m.command, 32); for (size_t n = r.count(8); n && r.ok; --n) { m.args.emplace_back(); r.get(m.args.back()); } r.get(m.recall); }

struct Fact { static constexpr uint8_t kTag = 3; uint64_t n = 0; std::string id; std::string who; std::string kind; std::vector<Value> args; };
inline void put(Writer& w, const Fact& m) { w.put(m.n); w.text(m.id, 64); w.text(m.who, 24); w.text(m.kind, 24); w.count(m.args.size(), 8); for (auto& x : m.args) { w.put(x); } }
inline void get(Reader& r, Fact& m) { r.get(m.n); r.text(m.id, 64); r.text(m.who, 24); r.text(m.kind, 24); for (size_t n = r.count(8); n && r.ok; --n) { m.args.emplace_back(); r.get(m.args.back()); } }

struct Ask { static constexpr uint8_t kTag = 4; uint64_t n = 0; std::string who; std::string view; std::vector<Value> args; };
inline void put(Writer& w, const Ask& m) { w.put(m.n); w.text(m.who, 66); w.text(m.view, 32); w.count(m.args.size(), 4); for (auto& x : m.args) { w.put(x); } }
inline void get(Reader& r, Ask& m) { r.get(m.n); r.text(m.who, 66); r.text(m.view, 32); for (size_t n = r.count(4); n && r.ok; --n) { m.args.emplace_back(); r.get(m.args.back()); } }

struct Pick { static constexpr uint8_t kTag = 5; uint64_t n = 0; std::string account; std::string who; };
inline void put(Writer& w, const Pick& m) { w.put(m.n); w.text(m.account, 64); w.text(m.who, 24); }
inline void get(Reader& r, Pick& m) { r.get(m.n); r.text(m.account, 64); r.text(m.who, 24); }

struct Party { static constexpr uint8_t kTag = 6; std::string who; uint64_t party = 0; };
inline void put(Writer& w, const Party& m) { w.text(m.who, 24); w.put(m.party); }
inline void get(Reader& r, Party& m) { r.text(m.who, 24); r.get(m.party); }

struct Known { static constexpr uint8_t kTag = 7; std::string who; std::string account; Hero hero; };
inline void put(Writer& w, const Known& m) { w.text(m.who, 24); w.text(m.account, 64); put(w, m.hero); }
inline void get(Reader& r, Known& m) { r.text(m.who, 24); r.text(m.account, 64); get(r, m.hero); }

struct Online { static constexpr uint8_t kTag = 8; std::string who; };
inline void put(Writer& w, const Online& m) { w.text(m.who, 24); }
inline void get(Reader& r, Online& m) { r.text(m.who, 24); }

struct Place { static constexpr uint8_t kTag = 9; std::string who; std::string region; std::string run; bool out = false; };
inline void put(Writer& w, const Place& m) { w.text(m.who, 24); w.text(m.region, 24); w.text(m.run, 24); w.put(m.out); }
inline void get(Reader& r, Place& m) { r.text(m.who, 24); r.text(m.region, 24); r.text(m.run, 24); r.get(m.out); }

struct Order { static constexpr uint8_t kTag = 10; uint64_t n = 0; std::string command; std::vector<Value> args; };
inline void put(Writer& w, const Order& m) { w.put(m.n); w.text(m.command, 32); w.count(m.args.size(), 8); for (auto& x : m.args) { w.put(x); } }
inline void get(Reader& r, Order& m) { r.get(m.n); r.text(m.command, 32); for (size_t n = r.count(8); n && r.ok; --n) { m.args.emplace_back(); r.get(m.args.back()); } }

struct Clock { static constexpr uint8_t kTag = 11; uint64_t server_ms = 0; };
inline void put(Writer& w, const Clock& m) { w.put(m.server_ms); }
inline void get(Reader& r, Clock& m) { r.get(m.server_ms); }

// Lit un message entier et appelle `h` avec son type. Rend false si un seul octet ne va pas.
template <class H> bool decode(std::string_view bytes, H&& h) {
    Reader r(bytes);
    uint8_t tag = 0;
    r.get(tag);
    if (!r.ok) return false;
    switch (tag) {
        case Hello::kTag: { Hello m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Away::kTag: { Away m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Act::kTag: { Act m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Fact::kTag: { Fact m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Ask::kTag: { Ask m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Pick::kTag: { Pick m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Party::kTag: { Party m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Known::kTag: { Known m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Online::kTag: { Online m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Place::kTag: { Place m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Order::kTag: { Order m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Clock::kTag: { Clock m; get(r, m); if (!r.done()) return false; h(m); return true; }
        default: return false;
    }
}
}  // namespace ledger_down

// Du relais vocal vers le Royaume. `here` donne deux adresses : celle des joueurs, puis `inner`, celle des serveurs de zone, qui passent par le réseau de la maison.
namespace voice_up {

struct Here { static constexpr uint8_t kTag = 0; uint64_t contract = 0; uint64_t boot = 0; std::string address; uint16_t port = 0; std::string inner; uint16_t inner_port = 0; };
inline void put(Writer& w, const Here& m) { w.put(m.contract); w.put(m.boot); w.text(m.address, 64); w.put(m.port); w.text(m.inner, 64); w.put(m.inner_port); }
inline void get(Reader& r, Here& m) { r.get(m.contract); r.get(m.boot); r.text(m.address, 64); r.get(m.port); r.text(m.inner, 64); r.get(m.inner_port); }

struct Beat { static constexpr uint8_t kTag = 1; uint32_t n = 0; };
inline void put(Writer& w, const Beat& m) { w.put(m.n); }
inline void get(Reader& r, Beat& m) { r.get(m.n); }

// Lit un message entier et appelle `h` avec son type. Rend false si un seul octet ne va pas.
template <class H> bool decode(std::string_view bytes, H&& h) {
    Reader r(bytes);
    uint8_t tag = 0;
    r.get(tag);
    if (!r.ok) return false;
    switch (tag) {
        case Here::kTag: { Here m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Beat::kTag: { Beat m; get(r, m); if (!r.done()) return false; h(m); return true; }
        default: return false;
    }
}
}  // namespace voice_up

// Du Royaume vers le relais vocal. `person` porte tout ce que le relais doit savoir d'une personne : chaque changement la redit en entier, et rien d'autre ne l'efface que `leave`. `post`, une place de serveur de zone ; `person.post`, celle qui tient cette personne, zéro si elle n'est nulle part ; ses positions ne comptent que sous `epoch`. `account`, `muted` et `blocked` : des comptes, sous des nombres tirés par ce Royaume, qui ne disent rien d'autre. `proof` : la clé des reçus, que le Royaume vérifie quand quelqu'un signale une voix.
namespace voice_down {

struct Hello { static constexpr uint8_t kTag = 0; uint64_t contract = 0; uint64_t server_ms = 0; std::array<uint8_t, 32> proof = {}; };
inline void put(Writer& w, const Hello& m) { w.put(m.contract); w.put(m.server_ms); w.raw(m.proof); }
inline void get(Reader& r, Hello& m) { r.get(m.contract); r.get(m.server_ms); r.raw(m.proof); }

struct Away { static constexpr uint8_t kTag = 1; std::string why; };
inline void put(Writer& w, const Away& m) { w.text(m.why, 240); }
inline void get(Reader& r, Away& m) { r.text(m.why, 240); }

struct Beat { static constexpr uint8_t kTag = 2; uint32_t n = 0; uint64_t server_ms = 0; };
inline void put(Writer& w, const Beat& m) { w.put(m.n); w.put(m.server_ms); }
inline void get(Reader& r, Beat& m) { r.get(m.n); r.get(m.server_ms); }

struct Person { static constexpr uint8_t kTag = 3; uint32_t seat = 0; std::array<uint8_t, 32> key = {}; std::string who; uint64_t account = 0; VoiceOpen open; Bonds ties; bool foes = false; uint64_t silent_ms = 0; uint32_t post = 0; uint64_t epoch = 0; uint64_t scene = 0; std::string zone; std::vector<uint64_t> muted; std::vector<uint64_t> blocked; };
inline void put(Writer& w, const Person& m) { w.put(m.seat); w.raw(m.key); w.text(m.who, 24); w.put(m.account); put(w, m.open); put(w, m.ties); w.put(m.foes); w.put(m.silent_ms); w.put(m.post); w.put(m.epoch); w.put(m.scene); w.text(m.zone, 32); w.count(m.muted.size(), 500); for (auto& x : m.muted) { w.put(x); } w.count(m.blocked.size(), 500); for (auto& x : m.blocked) { w.put(x); } }
inline void get(Reader& r, Person& m) { r.get(m.seat); r.raw(m.key); r.text(m.who, 24); r.get(m.account); get(r, m.open); get(r, m.ties); r.get(m.foes); r.get(m.silent_ms); r.get(m.post); r.get(m.epoch); r.get(m.scene); r.text(m.zone, 32); for (size_t n = r.count(500); n && r.ok; --n) { m.muted.emplace_back(); r.get(m.muted.back()); } for (size_t n = r.count(500); n && r.ok; --n) { m.blocked.emplace_back(); r.get(m.blocked.back()); } }

struct Post { static constexpr uint8_t kTag = 4; uint32_t seat = 0; std::array<uint8_t, 32> key = {}; };
inline void put(Writer& w, const Post& m) { w.put(m.seat); w.raw(m.key); }
inline void get(Reader& r, Post& m) { r.get(m.seat); r.raw(m.key); }

struct Leave { static constexpr uint8_t kTag = 5; uint32_t seat = 0; };
inline void put(Writer& w, const Leave& m) { w.put(m.seat); }
inline void get(Reader& r, Leave& m) { r.get(m.seat); }

// Lit un message entier et appelle `h` avec son type. Rend false si un seul octet ne va pas.
template <class H> bool decode(std::string_view bytes, H&& h) {
    Reader r(bytes);
    uint8_t tag = 0;
    r.get(tag);
    if (!r.ok) return false;
    switch (tag) {
        case Hello::kTag: { Hello m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Away::kTag: { Away m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Beat::kTag: { Beat m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Person::kTag: { Person m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Post::kTag: { Post m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Leave::kTag: { Leave m; get(r, m); if (!r.done()) return false; h(m); return true; }
        default: return false;
    }
}
}  // namespace voice_down

// Du jeu vers le relais vocal, un datagramme scellé par message. `pulse` : je suis là, toutes les cinq secondes, chaque seconde en parlant ; `token` rend celui de `check`, zéro sinon ; `ears`, les canaux que je veux entendre (1 autour, 2 groupe, 4 guilde). `sound` : une trame Opus de vingt millisecondes en mono, toute autre forme est jetée ; `at` compte ces tranches et ne revient jamais en arrière tant que dure la place, même d'une phrase à l'autre ; `before` répète la précédente, vide au début d'une phrase ; `end` la ferme.
namespace talk_up {

struct Pulse { static constexpr uint8_t kTag = 0; uint16_t t = 0; uint64_t token = 0; uint8_t ears = 0; };
inline void put(Writer& w, const Pulse& m) { w.put(m.t); w.put(m.token); w.put(m.ears); }
inline void get(Reader& r, Pulse& m) { r.get(m.t); r.get(m.token); r.get(m.ears); }

struct Sound { static constexpr uint8_t kTag = 1; uint16_t at = 0; VoiceChannel channel = {}; VoiceMode mode = {}; bool end = false; std::string opus; std::string before; };
inline void put(Writer& w, const Sound& m) { w.put(m.at); put(w, m.channel); put(w, m.mode); w.put(m.end); w.bytes(m.opus, 200); w.bytes(m.before, 200); }
inline void get(Reader& r, Sound& m) { r.get(m.at); get(r, m.channel); get(r, m.mode); r.get(m.end); r.bytes(m.opus, 200); r.bytes(m.before, 200); }

// Lit un message entier et appelle `h` avec son type. Rend false si un seul octet ne va pas.
template <class H> bool decode(std::string_view bytes, H&& h) {
    Reader r(bytes);
    uint8_t tag = 0;
    r.get(tag);
    if (!r.ok) return false;
    switch (tag) {
        case Pulse::kTag: { Pulse m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Sound::kTag: { Sound m; get(r, m); if (!r.done()) return false; h(m); return true; }
        default: return false;
    }
}
}  // namespace talk_up

// Du relais vocal vers le jeu. `check` : renvoie ce nombre depuis cette adresse, et les voix y viendront. `pulse` répond au pouls : `lost`, part de tes paquets perdus en route, sur 255 ; `held`, ce qui retient ta voix. `mix` : des tranches de voix, chacune sous un numéro propre à cette personne ; `gain`, racine du volume sur 255 ; `names` dit qui porte un numéro et donne le reçu à montrer pour le signaler.
namespace talk_down {

struct Check { static constexpr uint8_t kTag = 0; uint64_t token = 0; };
inline void put(Writer& w, const Check& m) { w.put(m.token); }
inline void get(Reader& r, Check& m) { r.get(m.token); }

struct Pulse { static constexpr uint8_t kTag = 1; uint16_t t = 0; uint8_t lost = 0; VoiceHeld held = {}; };
inline void put(Writer& w, const Pulse& m) { w.put(m.t); w.put(m.lost); put(w, m.held); }
inline void get(Reader& r, Pulse& m) { r.get(m.t); r.get(m.lost); get(r, m.held); }

struct Mix { static constexpr uint8_t kTag = 2; std::vector<VoiceClip> clips; std::vector<VoiceName> names; };
inline void put(Writer& w, const Mix& m) { w.count(m.clips.size(), 12); for (auto& x : m.clips) { put(w, x); } w.count(m.names.size(), 12); for (auto& x : m.names) { put(w, x); } }
inline void get(Reader& r, Mix& m) { for (size_t n = r.count(12); n && r.ok; --n) { m.clips.emplace_back(); get(r, m.clips.back()); } for (size_t n = r.count(12); n && r.ok; --n) { m.names.emplace_back(); get(r, m.names.back()); } }

// Lit un message entier et appelle `h` avec son type. Rend false si un seul octet ne va pas.
template <class H> bool decode(std::string_view bytes, H&& h) {
    Reader r(bytes);
    uint8_t tag = 0;
    r.get(tag);
    if (!r.ok) return false;
    switch (tag) {
        case Check::kTag: { Check m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Pulse::kTag: { Pulse m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Mix::kTag: { Mix m; get(r, m); if (!r.done()) return false; h(m); return true; }
        default: return false;
    }
}
}  // namespace talk_down

// D'un serveur de zone vers le relais vocal, un datagramme scellé par message. Une personne n'y est désignée que par son époque. `sees` : cette zone sait compter les murs.
namespace post_up {

struct Pulse { static constexpr uint8_t kTag = 0; uint64_t token = 0; };
inline void put(Writer& w, const Pulse& m) { w.put(m.token); }
inline void get(Reader& r, Pulse& m) { r.get(m.token); }

struct Spots { static constexpr uint8_t kTag = 1; bool sees = false; std::vector<VoiceSpot> rows; };
inline void put(Writer& w, const Spots& m) { w.put(m.sees); w.count(m.rows.size(), 56); for (auto& x : m.rows) { put(w, x); } }
inline void get(Reader& r, Spots& m) { r.get(m.sees); for (size_t n = r.count(56); n && r.ok; --n) { m.rows.emplace_back(); get(r, m.rows.back()); } }

struct Walls { static constexpr uint8_t kTag = 2; std::vector<VoiceWall> rows; };
inline void put(Writer& w, const Walls& m) { w.count(m.rows.size(), 64); for (auto& x : m.rows) { put(w, x); } }
inline void get(Reader& r, Walls& m) { for (size_t n = r.count(64); n && r.ok; --n) { m.rows.emplace_back(); get(r, m.rows.back()); } }

// Lit un message entier et appelle `h` avec son type. Rend false si un seul octet ne va pas.
template <class H> bool decode(std::string_view bytes, H&& h) {
    Reader r(bytes);
    uint8_t tag = 0;
    r.get(tag);
    if (!r.ok) return false;
    switch (tag) {
        case Pulse::kTag: { Pulse m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Spots::kTag: { Spots m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Walls::kTag: { Walls m; get(r, m); if (!r.done()) return false; h(m); return true; }
        default: return false;
    }
}
}  // namespace post_up

// Du relais vocal vers un serveur de zone. `look` : combien de murs entre ces deux personnes ?
namespace post_down {

struct Check { static constexpr uint8_t kTag = 0; uint64_t token = 0; };
inline void put(Writer& w, const Check& m) { w.put(m.token); }
inline void get(Reader& r, Check& m) { r.get(m.token); }

struct Look { static constexpr uint8_t kTag = 1; std::vector<VoicePair> pairs; };
inline void put(Writer& w, const Look& m) { w.count(m.pairs.size(), 64); for (auto& x : m.pairs) { put(w, x); } }
inline void get(Reader& r, Look& m) { for (size_t n = r.count(64); n && r.ok; --n) { m.pairs.emplace_back(); get(r, m.pairs.back()); } }

// Lit un message entier et appelle `h` avec son type. Rend false si un seul octet ne va pas.
template <class H> bool decode(std::string_view bytes, H&& h) {
    Reader r(bytes);
    uint8_t tag = 0;
    r.get(tag);
    if (!r.ok) return false;
    switch (tag) {
        case Check::kTag: { Check m; get(r, m); if (!r.done()) return false; h(m); return true; }
        case Look::kTag: { Look m; get(r, m); if (!r.done()) return false; h(m); return true; }
        default: return false;
    }
}
}  // namespace post_down

// Écrit un message. Rend une chaîne vide si un champ dépasse sa borne.
template <class M> std::string encode(const M& m) {
    Writer w;
    w.put(M::kTag);
    put(w, m);
    return w.ok ? std::move(w.out) : std::string();
}

}  // namespace aelyra::net
