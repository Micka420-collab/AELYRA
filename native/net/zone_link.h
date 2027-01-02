// Le lien d'un serveur de zone avec le Royaume. C++17, sans exception, sans Unreal, sans fil et sans réseau.
//
// L'hôte (Unreal, ou un essai) donne l'heure, les octets reçus et ce qui arrive aux corps. Le lien rend des octets à
// envoyer et des ordres à exécuter. Il tient les promesses que le Royaume attend d'une zone :
// - un corps n'existe ici que sous un bail en cours, et il a disparu avant la fin du bail si le Royaume se tait ;
// - un fait constaté est répété jusqu'à ce qu'il soit enregistré, et dans l'ordre pour chaque personne ;
// - un personnage n'est rendu qu'une fois ses faits enregistrés, avec son dossier, daté par la place où il fut écrit ;
// - un ticket ne sert qu'une fois ;
// - une place annoncée ou reprise par le Royaume finit toujours par un `gone`.
//
// Règle d'emploi : un seul fil, et l'hôte exécute tous les `orders` avant l'appel suivant. À `Leave`, il fige le corps, le
// retire du jeu et répond `left` avec son dossier, ou répond `stays` si ce n'est pas le moment. L'heure donnée ne recule
// jamais, et elle compte le temps où la machine dort : sous Linux, CLOCK_BOOTTIME.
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
        Refused,  // le passage demandé ne se fera pas, pour la raison `why` ; le Royaume l'a déjà dite à la personne
        Hero,     // le nom, l'école, la voie ou l'apparence de `who` ont changé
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
    Hero hero;
    Dossier dossier;           // dernière copie. Entre deux, la plus récente gagne : par place (`epoch`), puis par rang (`rev`)
    std::string door, zone;
    uint64_t epoch = 0, scene = 0;
    Bonds ties;
    bool linked = false;       // une connexion de jeu le tient
    bool ticketed = false;     // un ticket attend
    bool leaving = false, ordered = false;
    bool evicted = false;      // doit sortir maintenant, même au milieu d'un combat
    Exit exit = Exit::Lost;
    uint64_t ticket_until = 0, leave_at = 0, leave_by = 0, lost_at = 0, parked_until = 0, door_at = 0;
    std::array<uint8_t, 16> owner = {}, deed = {}, ticket = {}, spent = {};  // `spent` : le dernier ticket qui ne vaut plus rien
    std::array<uint8_t, 32> key = {};
};

// Notre place chez le relais vocal, pour y dire où sont ceux dont `ties.voice` est vrai. `seat` nul : il n'y en a pas.
struct VoicePost { uint32_t seat = 0; std::array<uint8_t, 32> key = {}; std::string address; uint16_t port = 0; };

struct Scene {
    std::string region, map, run;
    uint16_t layer = 0;
    uint64_t seed = 0;
    bool open = false, closing = false;
    bool unloaded = false;  // l'hôte n'a plus rien en mémoire, mais quelqu'un n'est pas encore rendu
    std::array<uint8_t, 16> deed = {};
};

// Ce que l'hôte apprend quand un ticket est bon. `fresh` faux : le corps est déjà là, seule la connexion change.
struct Arrival { std::string who; const Body* body = nullptr; bool fresh = true; };

class ZoneLink {
public:
    // `boot` : un nombre qui grandit à chaque démarrage de ce serveur. `past` : les naissances d'avant, notées dans le fichier
    // que ce processus tient verrouillé. Elles prouvent au Royaume que ces serveurs-là sont morts. `slots` : 64 au plus.
    ZoneLink(std::string zone, uint64_t boot, std::string address, uint16_t port, uint8_t slots, std::vector<std::string> regions,
             std::vector<uint64_t> past = {});

    // -- à vider par l'hôte après chaque appel
    std::vector<std::string> out;  // messages, dans l'ordre
    std::vector<Order> orders;
    bool cut = false;              // le Royaume se tait, nous renvoie ou parle une autre langue : fermer la connexion, puis en ouvrir une autre
    uint64_t call_at = 0;          // pas avant cette heure
    std::string broken;            // raison définitive : inutile de réessayer sans corriger

    // -- transport
    void connected(uint64_t now);
    void disconnected(uint64_t now);
    void receive(uint64_t now, std::string_view bytes);
    void tick(uint64_t now, uint32_t tick_p95_us = 0);

    // -- scènes. `closed` sans ordre `Close` : la scène est perdue, ceux qui s'y trouvaient partent aussi.
    void opened(uint64_t now, uint64_t scene);
    void closed(uint64_t now, uint64_t scene);
    // Arrêt demandé : plus rien ne s'ouvre, et tout le monde sort avec son dossier du moment, pour être replacé ailleurs. L'hôte
    // continue de tourner jusqu'à `empty`, qui veut dire que le Royaume a tout lu, ou tant qu'il en a le temps.
    void stop(uint64_t now);
    bool empty() const;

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
    // Copie du dossier, toutes les 30 s environ, et dès que quelque chose compte. Ici comme dans `left`, un dossier vide ou trop gros ne
    // remplace rien : la dernière copie reste, et le Royaume le note.
    void keep(uint64_t now, const std::string& who, std::string state);
    // Fait constaté par le serveur. Rend son numéro, ou 0 s'il ne peut pas compter : la personne n'est pas là, le bail est fini,
    // ou le contrat ne sait pas l'écrire. Ce qui n'arrive qu'une fois dans une vie, comme la récompense d'une quête, est reconnu
    // par le grand livre : un dossier revenu en arrière ne le touche pas deux fois.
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
    uint64_t server_now(uint64_t now) const { return now + clock_; }
    uint64_t day(uint64_t now) const { const uint64_t t = server_now(now); return t > opened_ ? (t - opened_) / 86400000 : 0; }

private:
    struct Owed { uint64_t n = 0, again_at = 0; std::string id, kind; std::vector<Value> args; };
    enum Phase : uint8_t { Down, Greeting, Up } phase_ = Down;

    std::string zone_, address_;
    uint64_t boot_;
    uint16_t port_;
    uint8_t slots_;
    bool stopping_ = false, parted_ = false;
    uint32_t farewell_ = 0;  // le battement parti après le dernier dossier rendu
    std::vector<std::string> regions_;
    std::vector<uint64_t> past_;
    Pace pace_{60000, 15000, 10000, 30000, 600000, 10000};  // jusqu'au premier salut du Royaume, qui dicte les siennes
    std::map<std::string, Body> people_;
    std::map<uint64_t, Scene> scenes_;
    VoicePost voice_;
    std::map<std::string, std::deque<Owed>> owed_;      // par personne : un seul fait en route à la fois, pour garder l'ordre
    std::map<uint64_t, std::string> sent_;              // fait en route -> personne
    std::deque<std::pair<uint32_t, uint64_t>> beats_;   // battements sans réponse, avec l'heure de leur envoi
    uint64_t facts_ = 0, opened_ = 0, heard_at_ = 0, beat_at_ = 0, lease_from_ = 0;
    uint64_t clock_ = 0;                                // heure du Royaume moins la nôtre, modulo 2^64
    uint32_t beat_ = 0;
    bool lapsed_ = true;                                // pas de bail tant que le Royaume n'a pas répondu à un battement

    template <class M> bool send(const M& message);
    template <class M> void tell(const std::string& who, uint64_t epoch);
    template <class M> void tell(uint64_t scene);
    void gone(const std::string& who, uint64_t epoch, Exit exit, const Dossier& dossier);
    Order& order(Order::Kind kind, const std::string& who = {});
    zone_up::Here card() const;
    void greet();
    void beat(uint64_t now, uint32_t tick_p95_us);
    void expire(uint64_t now);
    bool overdue(uint64_t now) const { return !lapsed_ && now >= lease_from_ + pace_.lease; }
    void lapse(uint64_t now);
    void shut(uint64_t now, uint64_t scene);
    void close(uint64_t now, uint64_t scene);
    void vacate(uint64_t scene);
    bool returned() const;
    void answer(const std::string& who, const Body& body);
    const Body* ticketed(uint64_t now, const std::array<uint8_t, 16>& ticket) const;
    static void tear(Body& body);
    bool write(const std::string& who, Body& body, std::string state);
    Body* held(uint64_t now, const std::string& who, uint64_t epoch);
    bool must(uint64_t now, const Body& body) const;
    void evict(uint64_t now, const std::string& who, Body& body, Exit exit);
    void settle(uint64_t now, const std::string& who, Body& body);
    zone_up::Fact fact_of(const std::string& who, const Body& body, const Owed& owed) const;
    void flush(uint64_t now, const std::string& who);

    struct Ear;
    void on(uint64_t now, const zone_down::Hello& m);
    void on(uint64_t now, const zone_down::Away& m);
    void on(uint64_t now, const zone_down::Open& m);
    void on(uint64_t now, const zone_down::Close& m);
    void on(uint64_t now, const zone_down::Expect& m);
    void on(uint64_t now, const zone_down::Hero& m);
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
