// Le lien d'un serveur de zone avec le Royaume. C++17, sans exception, sans Unreal, sans fil et sans réseau.
//
// L'hôte (Unreal, ou un essai) donne l'heure, les octets reçus et ce qui arrive aux corps. Le lien rend des octets à
// envoyer et des ordres à exécuter. Il tient les promesses que le Royaume attend d'une zone :
// - un corps n'existe ici que sous une époque en cours, et il a disparu avant la fin du bail si le Royaume se tait ;
// - un fait constaté est répété jusqu'à ce qu'il soit enregistré, et dans l'ordre pour chaque personne ;
// - un personnage n'est rendu qu'une fois ses faits enregistrés, avec son dossier ;
// - un ticket ne sert qu'une fois.
//
// Règle d'emploi : un seul fil, et l'hôte exécute tous les `orders` avant l'appel suivant. À `Leave`, il fige le corps, le
// retire du jeu et répond `left` avec son dossier, ou répond `stays` si ce n'est pas le moment.
#pragma once
#include <deque>
#include <map>
#include <string>
#include <vector>

#include "contract.h"

namespace aelyra::net {

struct Order {
    enum Kind : uint8_t {
        Open,     // charger `region` (ou la carte `map` pour une expédition), puis appeler `opened`
        Close,    // décharger la scène, puis appeler `closed`
        Leave,    // rendre `who` : répondre `left` ou `stays`. Si `forced`, répondre `left`
        Remove,   // retirer ce corps sans rien rendre : il vit ailleurs, ou sa place est perdue
        Refused,  // le passage demandé ne se fera pas, pour la raison `why` ; le Royaume l'a déjà dite à la personne
        Ties,     // groupe, guilde ou trêve de `who` ont changé
        Noted,    // le fait `n`, de genre `what`, a sa réponse
        Listen,   // qui est à portée de voix de `who` ? Répondre `ears`
        World     // `what` vaut maintenant `value`
    } kind = Open;
    std::string who, what, why, region, map, run;
    uint64_t scene = 0, seed = 0, n = 0;
    uint16_t layer = 0;
    Exit exit = Exit::Asked;
    bool forced = false, ok = false;
    Value value;
};

struct Body {
    enum Life : uint8_t {
        Waiting,  // un ticket est sorti, personne n'est encore là
        Playing,  // un corps existe dans le jeu
        Frozen,   // retiré du jeu, ses derniers faits partent encore
        Parked    // rendu ; son dossier reste ici au cas où le Royaume l'aurait perdu
    } life = Waiting;
    std::string name, door, zone, state;
    uint64_t epoch = 0, scene = 0;
    uint64_t state_epoch = 0;  // époque sous laquelle `state` a été écrit : entre deux copies, la plus récente gagne
    Bonds ties;
    bool linked = false;       // une connexion de jeu le tient
    bool ticketed = false;     // un ticket attend
    bool leaving = false, ordered = false;
    bool evicted = false;      // doit sortir maintenant, même au milieu d'un combat
    Exit exit = Exit::Asked;
    uint64_t ticket_until = 0, leave_at = 0, leave_by = 0, lost_at = 0, parked_until = 0, door_at = 0;
    std::array<uint8_t, 16> ticket = {};
    std::array<uint8_t, 32> key = {};
};

// Notre place chez le relais vocal, pour y dire où sont ceux dont `ties.voice` est vrai. `seat` nul : il n'y en a pas.
struct VoicePost { uint32_t seat = 0; std::array<uint8_t, 32> key = {}; std::string address; uint16_t port = 0; };

struct Scene { std::string region, map, run; uint16_t layer = 0; uint64_t seed = 0; bool open = false; };

// Ce que l'hôte apprend quand un ticket est bon. `fresh` faux : le corps est déjà là, seule la connexion change.
struct Arrival { std::string who; const Body* body = nullptr; bool fresh = true; };

class ZoneLink {
public:
    // `boot` : un nombre qui grandit à chaque démarrage de ce serveur, par exemple l'heure en millisecondes.
    ZoneLink(std::string zone, uint64_t boot, std::string address, uint16_t port, uint8_t slots, std::vector<std::string> regions);

    // -- à vider par l'hôte après chaque appel
    std::vector<std::string> out;  // messages, dans l'ordre
    std::vector<Order> orders;
    bool cut = false;              // le Royaume se tait ou parle une autre langue : fermer la connexion, puis en ouvrir une autre
    std::string broken;            // raison définitive : inutile de réessayer sans mise à jour

    // -- transport
    void connected(uint64_t now);
    void disconnected(uint64_t now);
    void receive(uint64_t now, std::string_view bytes);
    void tick(uint64_t now, uint32_t tick_p95_us = 0);

    // -- scènes
    void opened(uint64_t now, uint64_t scene);
    void closed(uint64_t now, uint64_t scene);

    // -- arrivées. Le numéro du ticket voyage en clair, la clé jamais : elle chiffre la connexion de jeu.
    bool key_of(uint64_t now, const std::array<uint8_t, 16>& ticket, std::array<uint8_t, 32>& key) const;
    bool arrive(uint64_t now, const std::array<uint8_t, 16>& ticket, Arrival& who);

    // -- départs. `lost` et `quit` ne valent que pour la connexion qui tient le corps en ce moment.
    void lost(uint64_t now, const std::string& who, bool fighting);
    void quit(uint64_t now, const std::string& who);
    bool door(uint64_t now, const std::string& who, const std::string& door, std::string& why);
    void left(uint64_t now, const std::string& who, std::string state);
    void stays(uint64_t now, const std::string& who, const std::string& why);

    // -- pendant le jeu
    void keep(uint64_t now, const std::string& who, std::string state);  // copie du dossier, toutes les 30 s environ
    // Fait constaté par le serveur. Rend son numéro, 0 si cette personne n'est pas là. Ce qui n'arrive qu'une fois dans une vie,
    // comme la récompense d'une quête, est reconnu par le grand livre : un dossier revenu en arrière ne le touche pas deux fois.
    uint64_t fact(uint64_t now, const std::string& who, const std::string& kind, std::vector<Value> args);
    void ears(uint32_t n, std::vector<std::string> near);
    void signal(const std::string& who, const std::string& kind, float score, const std::string& detail);

    // -- lecture
    const Body* find(const std::string& who) const;
    const std::map<std::string, Body>& people() const { return people_; }
    const std::map<uint64_t, Scene>& scenes() const { return scenes_; }
    const VoicePost& voice() const { return voice_; }   // à relire après chaque `receive` ; elle survit à une coupure du lien
    size_t owed() const;                                // faits pas encore enregistrés
    bool up() const { return phase_ == Up; }
    uint64_t server_now(uint64_t now) const { return uint64_t(int64_t(now) + clock_); }
    uint64_t day(uint64_t now) const { const uint64_t t = server_now(now); return t > opened_ ? (t - opened_) / 86400000 : 0; }

private:
    struct Owed { uint64_t n = 0, again_at = 0; std::string id, kind; std::vector<Value> args; bool sent = false; };
    enum Phase : uint8_t { Down, Greeting, Up } phase_ = Down;

    std::string zone_, address_;
    uint64_t boot_;
    uint16_t port_;
    uint8_t slots_;
    std::vector<std::string> regions_;
    Pace pace_{60000, 15000, 10000, 30000, 600000, 10000};  // jusqu'au premier salut du Royaume, qui dicte les siennes
    std::map<std::string, Body> people_;
    std::map<uint64_t, Scene> scenes_;
    VoicePost voice_;
    std::map<std::string, std::deque<Owed>> owed_;      // par personne : un seul fait en route à la fois, pour garder l'ordre
    std::map<uint64_t, std::string> sent_;              // fait en route -> personne
    std::deque<std::pair<uint32_t, uint64_t>> beats_;   // battements sans réponse, avec l'heure de leur envoi
    uint64_t facts_ = 0, opened_ = 0, heard_at_ = 0, beat_at_ = 0, lease_from_ = 0;
    int64_t clock_ = 0;                                 // heure du Royaume moins la nôtre
    uint32_t beat_ = 0;
    bool lapsed_ = true;                                // pas de bail tant que le Royaume n'a pas répondu à un battement

    template <class M> void send(const M& message);
    Order& order(Order::Kind kind, const std::string& who = {});
    void beat(uint64_t now, uint32_t tick_p95_us);
    void expire(uint64_t now);
    void greet();
    void settle(uint64_t now, const std::string& who, Body& body);
    void flush(uint64_t now, const std::string& who);
    void unsend(const std::string& who);
    void lapse(uint64_t now);
    const Body* ticketed(uint64_t now, const std::array<uint8_t, 16>& ticket) const;
    void write(Body& body, std::string state);
    static void tear(Body& body);
    std::map<std::string, Body>::iterator drop(uint64_t now, std::map<std::string, Body>::iterator it);
    std::map<std::string, Body>::iterator erase(std::map<std::string, Body>::iterator it);

    struct Ear;
    void on(uint64_t now, const zone_down::Hello& m);
    void on(uint64_t now, const zone_down::Open& m);
    void on(uint64_t now, const zone_down::Close& m);
    void on(uint64_t now, const zone_down::Expect& m);
    void on(uint64_t now, const zone_down::Release& m);
    void on(uint64_t now, const zone_down::Drop& m);
    void on(uint64_t now, const zone_down::Forget& m);
    void on(uint64_t now, const zone_down::Refused& m);
    void on(uint64_t now, const zone_down::Ties& m);
    void on(uint64_t now, const zone_down::Noted& m);
    void on(uint64_t now, const zone_down::Later& m);
    void on(uint64_t now, const zone_down::Listen& m);
    void on(uint64_t now, const zone_down::World& m);
    void on(uint64_t now, const zone_down::Beat& m);
    void on(uint64_t now, const zone_down::Voice& m);
    void on(uint64_t now, const zone_down::Voiceless& m);
};

}  // namespace aelyra::net
