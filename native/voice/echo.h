// Un relais qui ne rend à chacun que sa propre voix, un instant plus tard. Sans réseau ni serveur : pour s'écouter avant de parler
// aux autres, et pour les essais. Il passe par les mêmes paquets, le même codec et la même écoute que les voix des autres.
#pragma once
#include <deque>
#include <string>
#include <string_view>

#include "../net/contract.h"
#include "seal.h"

namespace aelyra::voice {

class Echo {
public:
    static constexpr const char* kWho = "c:echo";   // sous ce nom revient sa propre voix

    Echo(uint32_t seat, const Key& key, uint64_t delay = 600) : seal_(key, seat, Seal::RelayOfPerson), delay_(delay) {}

    void take(uint64_t now, std::string_view packet);   // ce que le jeu enverrait au relais
    bool give(uint64_t now, std::string& packet);       // ce que le relais lui enverrait. Faux : plus rien pour l'instant

private:
    struct Ear;
    struct Late { uint64_t at; std::string message; };

    Seal seal_;
    uint64_t delay_;
    std::deque<Late> late_;                             // par heure de départ
    std::string soon_;

    void on(uint64_t now, const net::talk_up::Pulse& m);
    void on(uint64_t now, const net::talk_up::Sound& m);
};

}  // namespace aelyra::voice
