// Le lien du jeu avec le Royaume : choix du personnage, place dans le monde, achats, discussion, voix. C++17, sans exception,
// sans Unreal, sans fil et sans réseau.
//
// L'hôte (Unreal, un robot ou un essai) donne l'heure, les octets reçus et l'état de la connexion de jeu. Le lien rend des
// octets à envoyer et ce que l'écran doit savoir. Il tient ce qu'un écran oublierait :
// - après une coupure il revient seul, en laissant de l'air entre deux essais, et redit qui joue ;
// - une demande garde sa clé jusqu'à sa réponse : renvoyée dix fois, elle ne compte qu'une fois. Elle ne part jamais au nom
//   d'un autre personnage que celui qui l'a faite, et si personne ne sait ce qu'elle est devenue, il le dit ;
// - le passeport est renouvelé avant sa fin ;
// - la voix se tait dès que la liaison tombe ou que personne ne joue plus, et son permis est remontré au retour ;
// - il parle moins vite que la limite du Royaume : un jeu honnête n'est jamais pris pour un robot.
//
// Règle d'emploi : un seul fil. Après chaque appel, l'hôte envoie `out`, lit `events`, puis regarde `cut` et `dial`. L'heure
// donnée ne recule jamais. Ni les tickets, ni les clés, ni le passeport, ni le permis ne s'écrivent dans un journal.
#pragma once
#include <string>
#include <vector>

#include "contract.h"

namespace aelyra::net {

struct Event {
    enum Kind : uint8_t {
        Online,    // relié : l'heure du monde est connue, et la page « heroes » peut être demandée
        Offline,   // coupé, ou pas de réponse. Le lien réessaie seul à l'heure `until` ; `text` : pourquoi, si le Royaume l'a dit
        Ended,     // coupé pour de bon, pour la raison `end` : seul `open` fait revenir
        Passport,  // il faut un passeport neuf : appeler `passport`. Redit tant qu'il manque
        Playing,   // `who`, appelé `name`, est en jeu, aussi au retour d'une coupure : les pages affichées sont à relire
        Seat,      // rejoindre `address`:`port` avec `ticket` et `key` avant l'heure `until`, puis dire `game_up(n)` ou `game_down(n)`
        Wait,      // sa place n'est pas prête, pour la raison `delay` ; `place` : son rang dans la file, 0 s'il n'y en a pas
        Placed,    // son corps est dans `region`, couche `layer`
        Lobby,     // plus personne en jeu, pour la raison `text` : retour au choix du personnage
        Done,      // la demande `id`, de commande `what`, est finie : `ok`, `value`, `text`. Si `sure` est faux, elle est peut-être faite
        Answer,    // la page `what` demandée sous le numéro `n`, de même
        Heard,     // `who`, appelé `name`, a dit `text` sur `channel`, à `to` si c'est un murmure, à l'heure `at_ms` du Royaume
        Party,     // le groupe, mené par `who`, compte `members`
        Invited,   // `who`, appelé `name`, invite dans son groupe
        Notice,    // une phrase à montrer, sur le ton `tone`
        News,      // `what` vient de changer et vaut `value`
        Refused,   // `what` n'a pas été fait, pour la raison `text`
        Voice,     // sa place chez le relais vocal : `address`:`port`, sous le numéro `n` et la clé `key`. Elle efface la précédente
        Voiceless  // plus de voix, pour la raison `off` : fermer le micro. Si c'est `Closed`, il faut un autre permis ; sinon elle reviendra seule
    } kind = Online;
    std::string id, who, name, what, to, text, region, address;
    uint64_t n = 0, until = 0, at_ms = 0;
    uint32_t place = 0;
    uint16_t layer = 0, port = 0;
    bool ok = false, sure = true;
    Channel channel = Channel::Near;
    Tone tone = Tone::Info;
    Delay delay = Delay::Waking;
    End end = End::Bye;
    VoiceOff off = VoiceOff::Away;
    std::array<uint8_t, 16> ticket = {};
    std::array<uint8_t, 32> key = {};
    Value value;
    std::vector<Member> members;
};

class ClientLink {
public:
    // Ce qui a sa propre limite de débit, comme dans le Royaume.
    enum Class : uint8_t { Act, Ask, Say, Trade, Party, Enter, Join, Report, Ping, Name, Create, Voice, kClasses };
    struct Rate { uint32_t every, burst; };  // un message toutes les `every` ms, `burst` d'affilée au plus
    static Rate rate(Class c);

    // `seed` : 16 octets tirés par le générateur du système, neufs à chaque lancement du jeu.
    explicit ClientLink(const std::array<uint8_t, 16>& seed);

    // -- à vider par l'hôte après chaque appel
    std::vector<std::string> out;  // messages, dans l'ordre
    std::vector<Event> events;
    bool cut = false;              // `out` envoyé, fermer la connexion, ne plus rien écouter d'elle, puis appeler `disconnected`

    // -- vie du lien
    void open(uint64_t now);       // se relier, et le rester
    void close(uint64_t now);      // dire au revoir et ne plus revenir
    void passport(uint64_t now, std::string bytes, uint64_t lives_ms);  // `lives_ms` : ce qu'il lui reste à vivre, 0 si on l'ignore
    // Le permis de voix, du même service que le passeport : les redemander ensemble. Il part dès que quelqu'un joue, et repart à
    // chaque retour. Plus récent, il prolonge la place qui tient ; le même, redonné, en demande une neuve.
    void voice(uint64_t now, std::string permit);

    // -- transport
    bool dial(uint64_t now);       // vrai une seule fois : ouvrir une connexion, puis appeler `connected`, ou `disconnected` si elle échoue
    void connected(uint64_t now);
    void disconnected(uint64_t now);
    void receive(uint64_t now, std::string_view bytes);
    void tick(uint64_t now);       // plusieurs fois par seconde, aussi pendant un chargement : 45 s sans rien dire et le Royaume raccroche

    // -- personnage. `enter` pendant qu'un autre joue vaut `lobby` puis `enter`. À `lobby`, l'hôte ferme aussi la connexion de jeu.
    void enter(uint64_t now, const std::string& who);
    void lobby(uint64_t now);
    // La connexion de jeu, désignée par le numéro de sa place : ce qui arrive à une place dépassée ne compte plus.
    void game_up(uint64_t now, uint64_t seat);
    void game_down(uint64_t now, uint64_t seat);

    // -- demandes. `act` rend la clé que `Done` reprendra, et `ask` le numéro que `Answer` reprendra. Rien (chaîne vide, 0) : la
    // demande ne peut pas partir, parce que personne n'est en jeu, qu'elle est trop grosse, ou que 16 attendent déjà.
    std::string act(uint64_t now, const std::string& command, std::vector<Value> args);
    uint32_t ask(uint64_t now, const std::string& view, std::vector<Value> args);
    // Ceux-là partent tout de suite ou pas du tout : `Refused` dit alors pourquoi.
    bool say(uint64_t now, Channel channel, const std::string& to, const std::string& text);
    bool party(uint64_t now, PartyAct act, const std::string& who);
    bool report(uint64_t now, const std::string& who, Blame blame, const std::string& text);
    bool join(uint64_t now);

    // -- lecture
    bool up() const { return phase_ == Up; }
    bool playing() const { return playing_; }      // le Royaume a dit, sur cette connexion, que ce personnage est en jeu
    bool placed() const { return game_; }          // une connexion de jeu le tient
    const std::string& who() const { return who_; }
    size_t pending() const { return asked_.size(); }
    uint64_t dial_at() const { return dial_at_; }  // prochain essai de connexion, pour un compte à rebours
    uint32_t rtt() const { return rtt_; }          // aller-retour avec le Royaume, en ms
    uint64_t server_now(uint64_t now) const { return now + clock_; }
    uint64_t day(uint64_t now) const { const uint64_t t = server_now(now); return t > opened_ ? (t - opened_) / 86400000 : 0; }

private:
    struct Request {
        std::string id, hero, what, bytes;  // `hero` vide : elle parle du compte, pas d'un personnage
        uint32_t n = 0;
        Class pace = Act;
        uint64_t due = 0, until = 0;        // pas avant, pas après
        bool flying = false, sent = false;  // en route sur cette connexion ; partie au moins une fois
    };
    enum Phase : uint8_t { Down, Dialing, Greeting, Up } phase_ = Down;

    struct Ear;
    void on(uint64_t now, const client_down::Welcome& m);
    void on(uint64_t now, const client_down::Playing& m);
    void on(uint64_t now, const client_down::Seat& m);
    void on(uint64_t now, const client_down::Wait& m);
    void on(uint64_t now, const client_down::Placed& m);
    void on(uint64_t now, const client_down::Done& m);
    void on(uint64_t now, const client_down::Again& m);
    void on(uint64_t now, const client_down::Answer& m);
    void on(uint64_t now, const client_down::Heard& m);
    void on(uint64_t now, const client_down::Party& m);
    void on(uint64_t now, const client_down::Invited& m);
    void on(uint64_t now, const client_down::Notice& m);
    void on(uint64_t now, const client_down::News& m);
    void on(uint64_t now, const client_down::Refused& m);
    void on(uint64_t now, const client_down::Pong& m);
    void on(uint64_t now, const client_down::Closed& m);
    void on(uint64_t now, const client_down::Voice& m);
    void on(uint64_t now, const client_down::Voiceless& m);

    Event& tell(Event::Kind kind, std::string text = {});
    void finish(const Request& r, bool sure, bool ok, Value value, std::string text);
    void give_up(const Request& r);
    bool keep(uint64_t now, Request r);
    bool send(uint64_t now, Class pace, const char* what, std::string bytes);
    uint64_t late(uint64_t now, Class pace) const;  // ms à attendre avant d'avoir droit à un message de plus
    void spend(uint64_t now, Class pace);
    uint64_t spread(uint64_t low, uint64_t high);
    void drop(const std::string* hero);             // les demandes de ce personnage, ou toutes : personne n'attend plus leur réponse
    void leave(uint64_t now, std::string why);
    void hush();                                    // la place de voix ne vaut plus rien
    void pump(uint64_t now);

    std::vector<Request> asked_;
    std::string passport_, permit_, who_, session_, reason_;
    std::array<uint64_t, kClasses> full_{};         // par limite, l'heure où sa réserve sera de nouveau pleine
    uint64_t random_, salt_;
    uint64_t passport_until_ = 0, renew_at_ = 0, beg_at_ = 0, hello_at_ = 0;
    uint64_t dial_at_ = 0, up_at_ = 0, heard_at_ = 0, ping_at_ = 0, called_at_ = 0, pause_ = 0;
    uint64_t clock_ = 0, opened_ = 0, best_at_ = 0;
    uint64_t seat_ = 0, enter_at_ = 0, landing_until_ = 0, leaving_until_ = 0, patience_ = 0;
    uint64_t made_ = 0;
    uint32_t pages_ = 0, tries_ = 0, rtt_ = 0, best_ = 0;
    bool wanted_ = false, soon_ = false;            // on veut être relié ; revenir sans attendre
    bool show_ = false;                             // le dernier passeport reçu n'a pas encore été montré
    bool entered_ = false, playing_ = false;        // sur cette connexion : `enter` est parti, et le Royaume l'a accepté
    bool confirmed_ = false;                        // ce personnage a déjà été accepté une fois
    bool game_ = false, landing_ = false;           // la connexion de jeu tient, ou est en train de s'ouvrir
    bool voice_due_ = false, voiced_ = false;       // le permis est à montrer ; une place de voix est tenue
};

}  // namespace aelyra::net
