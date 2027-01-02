// Le casque et le micro d'une personne, entre les fils du jeu. C++17, sans exception, sans Unreal.
//
// Quatre fils s'y croisent, et chacun n'appelle que ses fonctions :
//   le jeu      demande, regarde, et n'attend jamais ;
//   la voix     fait les tours : ordres, réseau, micro, paquets. Lui seul touche à `Voice`, et rien ne l'arrête, sauf `dial` ;
//   le micro    apporte ce qu'il entend, dans la forme que donne la carte son ;
//   le casque   vient chercher le son à jouer.
//
// L'hôte prête le reste : une prise vers le relais, et un vrai micro qu'il ouvre et ferme quand on le lui dit.
#pragma once
#include <array>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "rate.h"
#include "voice.h"

namespace aelyra::voice {

// Tout est appelé depuis le fil de la voix.
struct Host {
    virtual ~Host() = default;
    // Une prise neuve. Peut tarder : le nom se cherche sur le réseau. Jamais appelé pendant que le micro est ouvert.
    virtual bool dial(const std::string& address, uint16_t port) = 0;
    virtual void hang_up() = 0;
    virtual void send(std::string_view packet) = 0;
    virtual bool receive(std::string& packet) = 0;                     // faux : plus rien pour l'instant
    virtual void microphone(bool open) = 0;                            // ouvrir ou fermer le vrai micro, sans attendre ici
};

enum class Mic : uint8_t { Fine, Refused, Missing };                   // le dernier essai. `Missing` : aucun son, pas de micro ou débranché

class Headset {
public:
    static constexpr uint64_t kRedial = 10000;                         // sans réponse depuis ce temps, l'adresse ou le réseau ont pu changer
    static constexpr uint64_t kRetry = 2000;                           // aucune prise : on réessaie, tant après la fin de la recherche
    static constexpr uint64_t kShow = 50;                              // entre deux vues

    // Ce que le jeu peut montrer.
    struct View {
        Voice::Link link = Voice::Closed;
        net::VoiceHeld held = net::VoiceHeld::Free;                    // ce qui a retenu ma dernière phrase
        bool opening = false;                                          // le micro s'ouvre : parler maintenant ne servirait à rien
        bool open = false;                                             // le micro prend ce que je dis : le signe à l'écran suit ceci, jamais la touche
        bool talking = false;                                          // la phrase continue. Faux et `open` vrai : elle finit
        net::VoiceChannel channel = {};
        net::VoiceMode mode = {};
        Mic mic = Mic::Fine;
        float level = 0;                                               // niveau de mon micro, de 0 à 1
        uint32_t trip = 0;                                             // aller-retour jusqu'au relais, en millisecondes
        float lost_up = 0, lost_down = 0;
        Ears::Health health;
        std::vector<Speaker> speakers;
    };

    Headset(Host& host, std::unique_ptr<Encoder> encoder, Decoders decoders);

    // -- le jeu
    void open(uint32_t seat, const Key& key, const std::string& address, uint16_t port);  // la même place, redite, ne change rien
    void close();
    // `hold` : tenir la touche. Sinon une pression ouvre et la suivante ferme, et une minute de silence ferme aussi.
    void press(net::VoiceChannel channel, net::VoiceMode mode, bool hold = true);
    void release(net::VoiceChannel channel);                           // lever une autre touche que celle de la phrase ne fait rien
    void cut();                                                        // plus de micro, tout de suite, jauge comprise : fenêtre quittée, autre carte
    void listen(uint8_t channels);                                     // 1 autour, 2 groupe, 4 guilde. Zéro : n'entendre personne
    void gain(float mine);                                             // réglage de mon micro, de 0 à 4
    void volume(float all);                                            // voix des autres, de 0 à 2
    void adjust(const std::string& who, float volume);
    void aim(const std::string& who, float pan);                       // d'où vient sa voix, à redire tant qu'elle parle
    void meter(bool on);                                               // la jauge des réglages : ouvre le micro, n'envoie rien
    std::shared_ptr<const View> view() const;
    bool receipt(uint64_t now, const std::string& who, Speaker& found) const { return voice_.ears.receipt(now, who, found); }

    // -- le micro. Le son n'est pris que si `microphone(true)` a été demandé
    void sound(const float* pcm, size_t frames, size_t channels, int rate);
    void opened(Mic state);                                            // ce qu'a donné l'ouverture, ou un micro débranché en route

    // -- le casque
    void play(float* pcm, size_t frames, size_t channels) { voice_.ears.play(pcm, frames, channels); }

    // -- la voix. Rend le temps, en millisecondes, pendant lequel on peut attendre un paquet
    uint32_t turn(uint64_t now);

private:
    struct Seat { uint32_t seat; Key key; std::string address; uint16_t port; };
    using Order = std::function<void(uint64_t now)>;

    Host& host_;
    Voice voice_;

    mutable std::mutex door_;                                          // entre le jeu et la voix
    std::vector<Order> orders_;
    std::map<std::string, float> aims_;
    std::shared_ptr<const View> view_ = std::make_shared<View>();
    std::mutex ear_;                                                   // entre le micro et la voix
    std::vector<float> inbox_;
    int inbox_rate_ = 0;
    bool wanted_ = false;

    // Le fil de la voix, et lui seul.
    std::optional<Seat> seat_;
    bool dialed_ = false, sought_ = false, hold_ = true, meter_ = false, mic_ = false;   // `sought_` : une recherche vient de finir
    Mic mic_state_ = Mic::Fine;
    uint64_t dial_at_ = 0, tick_at_ = 0, show_at_ = 0;
    std::vector<Order> doing_;
    std::vector<float> heard_, pcm_;
    std::unique_ptr<Rate> rate_;
    int rate_from_ = 0;
    std::string packet_;

    void order(Order what);
    bool connect(uint64_t now);
    void listen_to_mic(uint64_t now);
    void forget_mic();
    void show(uint64_t now);
};

}  // namespace aelyra::voice
