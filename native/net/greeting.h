// Première conversation d'un service avec le Royaume : chacun prouve à l'autre qu'il connaît la clé, sans jamais l'envoyer.
//
// Le Royaume pose une question au hasard ; le service signe cette question et la sienne ; le Royaume signe les deux à son
// tour. Tant que l'état n'est pas `Proven`, rien de ce qui arrive ne doit aller plus loin. Voir server/crates/realmd/src/keys.rs.
#pragma once
#include <string>

#include "contract.h"
#include "sha256.h"

namespace aelyra::net {

class Greeting {
public:
    enum State : uint8_t { Waiting, Answered, Proven, Refused };

    // `nonce` : 32 octets tirés par le générateur du système, neufs à chaque connexion.
    Greeting(Role role, std::string id, const Digest& key, const Digest& nonce) : role_(role), id_(std::move(id)), key_(key), nonce_(nonce) {}

    State state() const { return state_; }
    // Lit un message du Royaume. Rend celui qu'il faut lui envoyer, ou une chaîne vide.
    std::string hear(std::string_view bytes) {
        std::string reply;
        const State before = state_;
        state_ = Refused;
        gate::decode(bytes, [&](const auto& m) { this->on(before, m, reply); });
        return reply;
    }

private:
    Role role_;
    std::string id_;
    Digest key_, nonce_, challenge_ = {};
    State state_ = Waiting;

    Digest sign(std::string_view side) const {
        const char head[2] = {char(role_), char(id_.size())};
        return hmac(key_, {side, {head, 2}, id_, view(challenge_), view(nonce_)});
    }
    void on(State before, const gate::Challenge& m, std::string& reply) {
        if (before != Waiting) return;
        challenge_ = m.nonce;
        gate::Proof p;
        p.role = role_;
        p.id = id_;
        p.nonce = nonce_;
        p.mac = sign({"aelyra/1 service\0", 17});
        reply = encode(p);
        if (!reply.empty()) state_ = Answered;
    }
    void on(State before, const gate::Accept& m, std::string&) {
        if (before == Answered && same(m.mac, sign({"aelyra/1 realm..\0", 17}))) state_ = Proven;
    }
    template <class M> void on(State, const M&, std::string&) {}
};

// Ce qu'un joueur montre au serveur de zone avec son ticket. Le numéro du ticket voyage en clair : sans cette preuve qu'il en tient aussi
// la clé, qui l'a vu passer entrerait à la place d'un autre. `nonce` : 16 octets au hasard.
inline Digest entry(const Digest& key, const std::array<uint8_t, 16>& ticket, const std::array<uint8_t, 16>& nonce) {
    return hmac(key, {{"aelyra/1 partie.", 16}, view(ticket), view(nonce)});
}

}  // namespace aelyra::net
