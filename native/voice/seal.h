// Une extrémité d'une place chez le relais vocal : elle scelle dans un sens, et ouvre dans l'autre.
//
//   vers le relais   genre u8 | place u32 | compte u32 | message scellé | sceau de 16 octets
//   vers le jeu      genre u8 |             compte u32 | message scellé | sceau de 16 octets
//
// ChaCha20-Poly1305 (RFC 8439), calculé par Monocypher. Le Royaume donne à chaque place une clé neuve, qui sert dans les deux
// sens : le genre, écrit dans le nonce à côté du compte, les sépare. Un compte ne sert qu'une fois.
//
// Pendant C++ de server/crates/voiced/src/session.rs. Les deux écrivent les mêmes octets : tests/voice/paquets.txt le vérifie.
#pragma once
#include <array>
#include <bitset>
#include <cstdint>
#include <string>
#include <string_view>

namespace aelyra::voice {

using Key = std::array<uint8_t, 32>;

class Seal {
public:
    // Qui tient ce bout : une personne, un serveur de zone, ou le relais en face de l'une ou de l'autre (pour les essais).
    enum Side : uint8_t { Person, Post, RelayOfPerson, RelayOfPost };
    static constexpr size_t kMost = 1205;  // le plus gros paquet, dans les deux sens

    Seal(const Key& key, uint32_t seat, Side side = Person);
    ~Seal();                               // la clé s'efface de la mémoire avec la place
    Seal(const Seal&) = delete;
    Seal& operator=(const Seal&) = delete;

    bool is(uint32_t seat, const Key& key) const { return seat == seat_ && key == key_; }
    // Le paquet à envoyer. Vide si rien ne peut partir : message vide ou trop long, ou clé usée jusqu'au bout.
    std::string shut(std::string_view message);
    // Ouvre un paquet reçu. Le compte n'est noté qu'une fois le sceau vérifié : un faux ne peut pas en user un vrai.
    bool open(std::string_view packet, std::string& message);
    // Part des paquets perdus en route depuis la dernière question, de 0 à 1, adoucie.
    float lost();

private:
    Key key_;
    uint32_t seat_, sent_ = 0, top_ = 0, base_ = 0, got_ = 0;
    uint8_t says_, hears_;
    float lost_ = -1;
    std::bitset<128> seen_;                // les comptes déjà reçus, `top_` en premier

    bool known(uint32_t count) const { return !count || (count <= top_ && (top_ - count >= seen_.size() || seen_[top_ - count])); }
};

}  // namespace aelyra::voice
