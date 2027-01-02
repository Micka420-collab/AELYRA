// Ce qu'une personne entend : chaque voix remise dans l'ordre et au bon rythme, puis toutes mêlées.
//
// Le réseau livre les tranches en retard, en double, en désordre, ou pas du tout. Chaque voix attend donc un peu avant de se faire
// entendre, le moins possible : le retard suit ce que le réseau fait vraiment, et la voix s'étire ou se resserre d'un rien pour le
// rejoindre, sans changer de hauteur. Une tranche perdue se refait d'après la copie que porte la suivante, sinon d'après la
// précédente.
//
// Le volume dû à la distance vient du serveur, avec chaque tranche. Ici, on ne fait que le suivre en douceur.
//
// Deux fils : `play` depuis celui du son, tout le reste depuis celui de la voix. Un verrou les sépare, tenu moins d'une milliseconde.
#pragma once
#include <array>
#include <cstdint>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

#include "../net/contract.h"
#include "codec.h"

namespace aelyra::voice {

// Quelqu'un que l'on entend, ou que l'on vient d'entendre.
struct Speaker {
    std::string who;
    net::VoiceChannel channel = {};
    net::VoiceMode mode = {};
    bool talking = false;                   // sa phrase est en cours
    float force = 0;                        // volume dû à la distance et aux murs, de 0 à 1
    float level = 0;                        // niveau de sa voix en ce moment, de 0 à 1
    uint64_t heard = 0;                     // dernière tranche reçue, à notre horloge
    uint64_t at_ms = 0;                     // le dernier reçu, à montrer pour la signaler : heure du Royaume et signature
    std::array<uint8_t, 16> proof = {};
};

class Ears {
public:
    static constexpr uint64_t kForget = 20000;    // un numéro de voix muet depuis ce temps ne désigne plus personne
    static constexpr uint64_t kReceipt = 120000;  // un reçu ne sert plus ensuite : design/data/voice.json, report_window_s

    explicit Ears(Decoders make);
    ~Ears();

    void hear(uint64_t now, const net::talk_down::Mix& mix);
    void tick(uint64_t now);
    void clear();                                        // plus de place chez le relais : tout se tait
    void volume(float all);                              // de 0 à 2
    void adjust(const std::string& who, float volume);   // pour une personne, de 0 à 2. Zéro : muette ici, tout de suite
    void aim(const std::string& who, float pan);         // d'où vient sa voix, à redire tant qu'elle parle : -1 à gauche, 1 à droite

    std::vector<Speaker> speakers(uint64_t now) const;
    bool receipt(uint64_t now, const std::string& who, Speaker& found) const;

    // Ce que valent le réseau et la remise en ordre. Des tranches, sauf le retard, en millisecondes : celui de la voix la plus lente.
    struct Health { uint64_t played = 0, rescued = 0, guessed = 0, late = 0, skipped = 0, stretched = 0; float delay = 0; };
    Health health() const;

    void play(float* pcm, size_t frames, size_t channels);  // remplit, 48 kHz, voies entrelacées

private:
    struct Track;
    struct Taste { float volume = 1, pan = 0; };

    mutable std::mutex mutex_;
    Decoders make_;
    std::map<uint8_t, std::unique_ptr<Track>> tracks_;
    std::map<std::string, Speaker> people_;
    std::map<std::string, float> volumes_;               // réglés pour une personne, même avant qu'elle parle
    Health health_;
    float volume_ = 1, limit_ = 1;
};

}  // namespace aelyra::voice
