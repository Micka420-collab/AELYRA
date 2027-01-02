// Les platines : le mélangeur qui joue la feuille du chef d'orchestre, à l'échantillon près.
//
// Le fil du jeu donne chaque feuille avec follow(), le fil du son demande ses échantillons avec render(). Aucun n'attend l'autre :
// ni verrou, ni mémoire demandée ou rendue par le fil du son. C'est le même code hors du jeu, où ses preuves tournent, et dans
// Unreal, qui ne prête que ses fichiers et ses décodeurs (Shelf et Tape).
//
// Toutes les pièces sont posées sur une seule ligne d'images : ce qui est écrit ensemble tombe ensemble, ce que deux lecteurs
// lancés l'un après l'autre ne promettent pas. C++17, sans exception ni RTTI.
#pragma once
#include <atomic>
#include <cstdint>
#include <vector>

#include "chef.h"

namespace aelyra::audio {

constexpr int kRate = 48000;                         // images par seconde ; une image, c'est une paire gauche et droite

// Une couche d'une pièce. Ouverte et rendue par le fil du jeu, lue par le fil du son seul.
class Tape {
public:
    virtual ~Tape() = default;
    virtual int64_t frames() const = 0;              // sa longueur ; pour une boucle, au moins un tour
    virtual void seek(int64_t frame) = 0;            // la prochaine lecture commence à cette image exacte
    virtual void read(float* out, int frames) = 0;   // gauche, droite, gauche… Toujours rempli : passé la fin, du silence
};

// Un décodeur tel qu'un moteur le prête. Il lit droit devant lui ; juste après un saut et tout au bord du fichier, il peut se tromper.
class Decoder {
public:
    virtual ~Decoder() = default;
    virtual void jump(int64_t frame) = 0;            // image du fichier, marges comprises
    virtual void decode(float* out, int frames) = 0; // toujours rempli
};

// Un fichier du jeu vu comme une bande. Ses deux marges restent cachées : les fautes du décodeur y tombent, et rien n'en sort.
class FileTape : public Tape {
public:
    FileTape(Decoder& decoder, int64_t frames, int margin) : decoder_(decoder), frames_(frames), margin_(margin) {}
    int64_t frames() const override { return frames_; }
    void seek(int64_t frame) override { head_ = frame; }
    void read(float* out, int frames) override;

private:
    Decoder& decoder_;
    const int64_t frames_, margin_;
    int64_t head_ = 0, next_ = -1;                   // l'image demandée, et celle que le décodeur donnerait
};

// Le magasin des bandes, tenu par le jeu. Appelé par le fil du jeu seul.
class Shelf {
public:
    virtual ~Shelf() = default;
    virtual bool ready(int piece) = 0;               // toutes ses couches sont en mémoire ; sinon on repassera au battement suivant
    virtual Tape* open(int piece, int layer) = 0;    // une bande neuve, ou nullptr
    virtual void close(Tape* tape) = 0;
};

class Mixer {
public:
    // `pieces` et `shelf` vivent plus longtemps que lui. `latency` : ce qu'une image rendue met à sortir des haut-parleurs, en secondes.
    Mixer(const std::vector<Piece>& pieces, Shelf& shelf, double latency = 0);
    ~Mixer() { stop(); }
    Mixer(const Mixer&) = delete;
    Mixer& operator=(const Mixer&) = delete;

    // Le fil du jeu, à chaque battement, juste après Director::tick. `now` : la même heure que celle donnée au chef.
    void follow(const Score& score, double now);
    // Le fil du jeu, avant de partir. Au retour, toutes les bandes sont rendues, et render() ne donne plus que du silence.
    void stop();

    // Le fil du son : `frames` images de plus, gauche et droite mêlées.
    void render(float* out, int frames);

    // Vu du fil du jeu : l'heure du serveur à la première image, et les images déjà rendues.
    double epoch() const { return epoch_; }
    int64_t rendered() const { return rendered_.load(std::memory_order_acquire); }

private:
    static constexpr int kReels = 24, kBlock = 512, kNew = 4;
    enum State : int { kFree, kHanded, kSpent };     // au jeu ; au son ; finie, à reprendre par le jeu

    // Un gain qui rejoint la feuille : une rampe droite de `from` à `to`, partie à l'image `since`.
    struct Gain {
        float from = 0, to = 0;
        int64_t since = 0;
        float at(int64_t frame) const;
        void aim(float target, int64_t frame);
    };
    // Une bobine : une pièce qui joue, toutes ses couches ensemble. Un seul fil la tient à la fois, et `state` dit lequel.
    struct Reel {
        std::atomic<int> state{kFree};
        // Écrit par le fil du jeu avant de la donner.
        int deck = -1, layers = 0;                   // sans platine (-1) : un son joué une fois, en entier
        unsigned serial = 0;
        bool loops = false;
        double origin = 0, from = 0;                 // secondes du serveur
        int64_t length = 0;
        Tape* tapes[kLayers] = {};
        // Écrit par le fil du son. `zero` : l'image où tombe le début de la pièce ; on l'entend de `begin` à `end`.
        int64_t zero = 0, begin = 0, end = 0, opening = 0;
        int64_t shift = 0, moved = 0;                // une boucle qui a dérivé se recale : à partir de l'image `shift`, son début passe à `moved`
        int64_t heads[kLayers] = {};
        Gain gains[kLayers];
        bool left = false, shifting = false;         // la feuille ne la nomme plus ; elle se recale
    };
    struct Sheet { Voice decks[kDecks]; double epoch = 0; };

    // Le fil du jeu
    void watch(double now);
    bool give(int piece, int layer, int deck, unsigned serial, double origin, double from);
    void empty(Reel& reel);

    // Le fil du son
    void listen();
    void settle(Reel& reel, double epoch) const;
    void heed(Reel& reel, const Sheet& sheet);
    bool play(Reel& reel, float* out, int frames);
    void blend(Reel& reel, int64_t zero, int cross, int64_t at, int frames, float* out);

    const std::vector<Piece>& pieces_;
    Shelf& shelf_;
    const double latency_;
    Reel reels_[kReels];

    // La feuille passe d'un fil à l'autre par trois exemplaires : chacun tient le sien, et échange contre celui du milieu.
    Sheet sheets_[3];
    std::atomic<int> middle_{1};
    std::atomic<int64_t> rendered_{0};
    std::atomic<bool> stopped_{false}, rendering_{false};

    // Le fil du jeu
    int back_ = 0;
    unsigned given_[kDecks] = {}, fired_[kShots] = {};
    double epoch_ = 0, mean_ = 0, watched_ = 0, lost_ = 0;
    int views_ = 0;
    bool known_ = false, astray_ = false;

    // Le fil du son
    int front_ = 2;
    int64_t cursor_ = 0;
    bool playing_[kReels] = {};
    float tape_[2 * kBlock] = {}, level_[kBlock] = {}, edge_[kBlock] = {};
};

}  // namespace aelyra::audio
