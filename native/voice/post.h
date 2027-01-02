// La place d'un serveur de zone chez le relais vocal : il y dit où sont ceux qui ont ouvert leur voix, et combien de murs les
// séparent. Une personne n'y est désignée que par son époque. C++17, sans exception, sans Unreal, sans prise réseau.
//
// Règle d'emploi : un seul fil. Après chaque appel, envoyer `out` au relais, puis compter les murs de `asked` et répondre `walls`.
#pragma once
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "../net/contract.h"
#include "seal.h"

namespace aelyra::voice {

class Post {
public:
    std::vector<std::string> out;                      // paquets pour le relais, dans l'ordre
    std::vector<net::VoicePair> asked;                 // entre qui compter les murs, quand le temps le permet

    // `every` : temps entre deux annonces de positions, 1000 / update_hz de design/data/voice.json.
    explicit Post(uint64_t every = 250) : every_(every) {}

    bool open(uint64_t now, uint32_t seat, const Key& key);  // faux : la même place, redite, ne change rien
    void close();
    bool is_open() const { return seal_.has_value(); }

    void receive(uint64_t now, std::string_view packet);
    bool due(uint64_t now) const { return seal_ && now >= told_at_ + every_; }   // l'heure de redire les positions
    // Tous ceux dont `Body.ties.voice` est vrai, en mètres. `sees` : cette zone sait compter les murs.
    void tell(uint64_t now, const std::vector<net::VoiceSpot>& people, bool sees);
    void walls(const std::vector<net::VoiceWall>& counted);
    void tick(uint64_t now);

private:
    struct Ear;

    std::optional<Seal> seal_;
    uint64_t every_, told_at_ = 0, pulse_at_ = 0;

    template <class M> void send(const M& message);
    void pulse(uint64_t now, uint64_t token);
};

}  // namespace aelyra::voice
