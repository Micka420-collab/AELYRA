// La voix d'une personne, côté jeu : sa place chez le relais, son micro, et ce qu'elle entend. C++17, sans exception, sans Unreal,
// sans prise réseau et sans horloge : l'hôte donne l'heure, les paquets reçus et le son du micro.
//
// Rien n'est permis ici de sa propre autorité. Le serveur donne la place, dit qui l'on entend et à quel volume, et retient une voix
// qui n'a pas le droit de sortir. Un jeu modifié peut ignorer ce fichier : il n'entendra pas une voix de plus.
//
// Règle d'emploi : un seul fil, sauf `ears.play`, que le fil du son appelle. Après chaque appel, envoyer `out` au relais.
#pragma once
#include <memory>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "../net/contract.h"
#include "ears.h"
#include "mouth.h"
#include "seal.h"

namespace aelyra::voice {

class Voice {
public:
    enum Link : uint8_t {
        Closed,   // le serveur n'a pas donné de place : voix coupée, permis refusé ou relais absent
        Calling,  // une place, mais le relais n'a pas encore répondu, ou plus
        Ready
    };

    Voice(std::unique_ptr<Encoder> encoder, Decoders decoders);

    std::vector<std::string> out;  // paquets pour le relais, dans l'ordre
    Mouth mouth;                   // jauge, réglage du micro, et `open()` : quand ouvrir le vrai micro
    Ears ears;

    // -- le Royaume : messages `voice` et `voiceless`
    void open(uint64_t now, uint32_t seat, const Key& key);   // la même place, redite, ne change rien
    void close();

    // -- le réseau et le temps
    void receive(uint64_t now, std::string_view packet);
    bool tick(uint64_t now);       // toutes les dix millisecondes environ. Vrai : le micro ne donne plus rien, la phrase s'arrête là

    // -- la personne
    // La touche prévient le relais avant que le micro ne donne rien. Sans effet tant que `link` n'est pas Ready.
    void press(uint64_t now, net::VoiceChannel channel, net::VoiceMode mode, bool held = true);
    void release() { mouth.release(); }
    void cut(uint64_t now);        // tout de suite : fenêtre quittée, micro débranché
    void listen(uint64_t now, uint8_t channels);              // 1 autour, 2 groupe, 4 guilde. Zéro : n'entendre personne
    void capture(uint64_t now, const float* pcm, size_t n);   // le micro, en 48 kHz, une voix

    // -- lecture
    Link link() const { return !seal_ ? Closed : ready_ ? Ready : Calling; }
    bool live() const { return mouth.open() && mic_at_; }     // le vrai micro donne du son. Un casque sans fil met parfois une seconde à s'ouvrir
    net::VoiceHeld held() const { return held_; }             // ce qui a retenu ma dernière phrase
    uint32_t trip() const { return trip_; }                   // aller-retour jusqu'au relais, en millisecondes
    float lost_up() const { return lost_; }                   // part de mes paquets perdus en route
    float lost_down() { return seal_ ? seal_->lost() : 0; }   // part des paquets perdus en venant

private:
    struct Ear;

    std::optional<Seal> seal_;
    uint32_t spent_ = 0;           // dernier compte de la place d'avant : avec la même clé, la suivante repart plus loin
    uint8_t channels_ = 7;
    uint16_t at_ = 0;              // compte des tranches, qui ne recule jamais tant que dure la place
    std::string before_;           // la tranche d'avant, pour l'envoyer deux fois quand le réseau en perd
    std::string last_;             // la fin de la phrase, à redire une fois
    uint64_t last_at_ = 0, said_at_ = 0;   // `said_at_` : la dernière annonce d'une phrase
    bool coming_ = false;                  // une phrase annoncée, sans un mot encore
    // Le pouls : il prouve notre adresse, garde ouvert le passage de la box, et mesure le trajet.
    uint64_t pulse_at_ = 0, wait_ = 0, answer_at_ = 0, mic_at_ = 0, press_at_ = 0, swept_at_ = 0;
    uint16_t t_ = 0, since_ = 0;   // heure du dernier pouls ; celle à partir de laquelle un refus parle de cette phrase
    bool ready_ = false, timed_ = false, asked_ = false, twice_ = true;
    uint32_t trip_ = 0;
    float lost_ = 0;
    net::VoiceHeld held_ = net::VoiceHeld::Free;

    template <class M> void send(const M& message);
    void pulse(uint64_t now, uint64_t token);
    void announce(uint64_t now, bool coming);
    void speak(uint64_t now);
    void on(uint64_t now, const net::talk_down::Check& m);
    void on(uint64_t now, const net::talk_down::Pulse& m);
    void on(uint64_t now, const net::talk_down::Mix& m);
};

}  // namespace aelyra::voice
