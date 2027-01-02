// Le micro d'une personne : fermé tant qu'elle n'appuie pas, puis découpé en tranches prêtes à partir.
//
// Rien de ce qui est dit touche levée n'est encodé, gardé ni envoyé. L'hôte ouvre le vrai micro quand `open()` devient vrai, et le
// referme dès qu'il devient faux : la petite lumière du système dit alors la vérité.
#pragma once
#include <array>
#include <memory>
#include <string>
#include <vector>

#include "../net/contract.h"
#include "codec.h"

namespace aelyra::voice {

class Mouth {
public:
    struct Said {
        net::VoiceChannel channel = {};
        net::VoiceMode mode = {};
        bool first = false, end = false;      // début et fin d'une phrase
        std::string opus;
    };
    std::vector<Said> out;                    // à vider après chaque appel

    explicit Mouth(std::unique_ptr<Encoder> encoder);

    // Une autre touche pendant une phrase la termine et en commence une autre. `held` faux : une pression ouvre, une autre ferme ;
    // alors une minute de silence referme le micro toute seule.
    void press(net::VoiceChannel channel, net::VoiceMode mode, bool held = true);
    void release();                           // touche levée : la fin du mot, déjà dans la carte son, part encore
    void cut();                               // tout de suite : fenêtre quittée, voix fermée, micro débranché
    void hear(const float* pcm, size_t n);    // le micro, en 48 kHz, une voix. Sans effet touche levée

    bool open() const { return state_ != Shut; }
    bool talking() const { return state_ == Open; }
    net::VoiceChannel channel() const { return channel_; }
    net::VoiceMode mode() const { return mode_; }
    float level() const { return level_; }    // de 0 à 1, pour la jauge
    void gain(float g);                       // réglage du micro, de 0 à 4
    void expect_loss(float part) { if (encoder_) encoder_->expect_loss(part); }

    // La jauge des réglages : mesure un micro d'essai, sans rien encoder. Rend le niveau.
    float measure(const float* pcm, size_t n);

private:
    enum State : uint8_t { Shut, Open, Closing } state_ = Shut;

    std::unique_ptr<Encoder> encoder_;
    net::VoiceChannel channel_ = {};
    net::VoiceMode mode_ = {};
    std::array<float, kFrame> frame_ = {};
    size_t fill_ = 0, age_ = 0, quiet_ = 0, left_ = 0;  // échantillons
    bool held_ = true, first_ = true;
    float gain_ = 1, level_ = 0, z1_ = 0, z2_ = 0;

    float clean(float x);
    void flush(bool end);
    void meter(const float* pcm, size_t n);
};

}  // namespace aelyra::voice
