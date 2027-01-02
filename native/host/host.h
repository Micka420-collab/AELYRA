// Hôte de zone sans Unreal, pour le banc d'essai.
//
// Il réunit le vrai moteur de règles (native/zone), le vrai lien avec le Royaume (native/net) et, à la place d'Unreal, une
// couche de jeu réduite à quelques datagrammes (play.h). Il n'a ni carte, ni collisions, ni réplication d'Unreal : ce qu'il
// mesure est le prix des règles et du protocole. Il montre aussi, appel par appel, ce qu'un hôte doit faire de ZoneLink.
#pragma once
#include <functional>
#include <map>
#include <memory>
#include <string>
#include <vector>

#include "../net/zone_link.h"
#include "../voice/post.h"
#include "play.h"
#include "zone/realm.h"

namespace aelyra::host {

using Address = uint64_t;  // d'où vient un datagramme : adresse IPv4 et port, sur la machine elle-même

struct Datagram { Address to; std::string bytes; };

// Une région telle que l'essai la pose : ses zones côte à côte, ses portes près de l'arrivée.
struct Land { std::vector<std::string> zones, doors; };

struct Settings {
    std::string zone;
    uint16_t port = 0;
    uint8_t slots = 1;
    std::vector<std::string> regions;
    std::vector<uint64_t> past;  // naissances d'avant, lues dans le fichier que ce processus tient verrouillé
    int beasts = 300;            // créatures par scène
    bool sky = true;             // faux : toujours le jour, pour qu'un essai ne dépende pas de l'heure
    bool arsenal = false;        // chacun reçoit l'arme de départ de chaque école, pour essayer d'en changer
    std::vector<double> walls;   // murs droits en travers de la carte : leur place sur x. Aucun : cette zone ne sait pas les compter
};

class Host {
public:
    // `dice` : 64 bits du générateur du système. Personne ne doit pouvoir prévoir une connexion ni un butin.
    Host(const Library& library, const std::map<std::string, Land>& lands, const Settings& settings, uint64_t boot, std::function<uint64_t()> dice);

    net::ZoneLink link;
    voice::Post voice;  // sa place chez le relais vocal, tenue comme le fera le serveur Unreal
    std::vector<Datagram> out;

    void receive(uint64_t now, std::string_view bytes);                 // du Royaume
    void datagram(uint64_t now, Address from, std::string_view bytes);  // d'un joueur
    void step(uint64_t now, uint32_t tick_p95_us);                      // vingt fois par seconde
    void obey(uint64_t now);                                            // après tout autre appel à `link`

    size_t players() const { return players_.size(); }
    size_t bodies() const;
    struct Count { uint64_t kills = 0, facts = 0, noted = 0, refused = 0, entered = 0, forged = 0, fights = 0, falls = 0; } count;
    std::vector<std::string> errors;                                    // ce qui ne devrait jamais arriver

private:
    struct Player {
        Id id = 0;
        uint64_t scene = 0, token = 0, heard = 0, fact = 0, kills = 0;
        Address at = 0;
        std::array<uint8_t, 16> nonce = {};
        std::string class_id, voie, zone, told, doing;  // `told` : dernière réponse, pour la redire ; `doing` : la commande du fait `fact`
        int level = 0;
        uint32_t seq = 0, asked = 0;
        double dx = 0, dy = 0;
        std::map<std::string, std::vector<std::string>> picks;  // quête -> options choisies en route
        uint64_t busy = 0, blow = 0;              // début du combat en cours, ou dernière prise ; dernier coup
        uint64_t gave = 0, took = 0;              // derniers rappels au grand livre : coup donné, coup reçu
        bool door = false;                        // attend une réponse du Royaume à une porte
        bool still = false;                       // ses mains dénouent, ou son sable coule : bouger arrête tout
        Spot spot;                                // où elle est tombée, ou doit rester immobile
        uint64_t fell = 0, fall = 0;              // à terre hors donjon, depuis quand ; puis le fait qui l'a dit
        // Une règle l'emmène dans cette zone : son refuge, ou devant une fusée. La porte du Royaume reste ouverte jusqu'à `road`.
        std::string wake;
        uint64_t road = 0, retry = 0;
        bool led = false;
    };
    struct Field {
        std::string region, run;
        std::unique_ptr<Realm> realm;
        std::vector<std::string> zones;
        std::vector<net::Door> doors;
        // Une expédition : un combat à la fois, demandé puis réglé auprès du grand livre par la voix d'une personne présente.
        enum Stage : uint8_t { Idle, Asking, Fighting, Settling, Over } stage = Idle;
        std::string fight;
        uint64_t at = 0, fact = 0, serial = 0, turn = 0;
        int foes = 0;
        bool won = false;
        std::map<std::string, int> falls;         // chutes de chacun pendant ce combat
    };

    const Library& library_;
    const std::map<std::string, Land>& lands_;
    Settings settings_;
    uint64_t boot_, tick_ = 0;
    int64_t ledger_ = 0;  // naissance du grand livre à qui tout le monde a été présenté
    std::function<uint64_t()> dice_;
    std::map<std::string, std::string> voies_;  // identifiant de la fiche (« kwang ») -> nom de l'histoire (« Kwang »)
    std::map<std::string, Player> players_;
    std::map<uint64_t, std::string> tokens_;
    std::map<uint64_t, Field> fields_;

    template <class M> void say(Address to, const M& m) { out.push_back({to, net::encode(m)}); }
    void tell(Player& p, uint32_t n, bool ok, net::Value result, const std::string& why);
    void refuse(Player& p, const std::string& why);
    void enter(uint64_t now, Address from, const net::play_up::Enter& m);
    void ask(uint64_t now, const std::string& who, Player& p, const net::play_up::Ask& m);
    void introduce(uint64_t now, const std::string& who, Player& p);
    void sheet(uint64_t now, const std::string& who, Player& p);
    void inside(const Player& p);
    void order(uint64_t now, const net::Order& o);
    bool open(uint64_t now, uint64_t scene, const net::Order& o);
    void remove(const std::string& who, const char* why);
    std::string dossier(const Player& p) const;
    std::string zone_at(const Field& f, double x) const;
    static Spot place(const Field& f, const std::string& zone);
    Id join(Field& f, std::string key, Player& p, const std::string& name, const Spot& at);
    void put(Player& p, const Spot& at);
    uint64_t fact(uint64_t now, const std::string& who, const char* kind, std::vector<net::Value> args);
    void notes(uint64_t now, uint64_t scene, Field& f);
    void struck(uint64_t now, const std::string& who, Player& p, bool gave);
    void fall(uint64_t now, const std::string& who, Player& p);
    void lead(uint64_t now, const std::string& who, Player& p);
    void watch(uint64_t now, const std::string& who, Player& p);
    void delve(uint64_t now, uint64_t scene, Field& f);
    static void clear(Field& f);
    void noted(uint64_t now, const net::Order& o);
    void fought(uint64_t now, uint64_t scene, Field& f, const net::Order& o);
    void show(uint64_t scene, const Field& f);
    void speak(uint64_t now);
    std::vector<std::string> crowd(uint64_t scene) const;
};

}  // namespace aelyra::host
