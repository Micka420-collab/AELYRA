// La journée d'une ville : où est chacun, ce qu'il fait, à la milliseconde. Elle se calcule d'un coup à partir du plan, d'une
// graine publique et des faits annoncés par le serveur (pluie, alerte, fête, chantier, caravane). Rien d'autre ne voyage sur le
// réseau : tous les joueurs voient les mêmes gestes au même instant. Un fait nouveau ne change jamais ce qui s'est déjà passé.
#pragma once
#include "folk.h"

namespace aelyra::life {

enum class What : uint8_t { Rain, Alarm, Feast, Caravan, Site, Shut, Built, Count };
extern const char* const kWhatNames[];
int what_of(const std::string& name);                      // -1 si inconnu
constexpr Ms kOpen = Ms(1) << 60;                          // on ne sait pas encore quand cela finira
struct Fact {
    int32_t id = 0;
    What what = What::Rain;
    Ms from = 0, until = kOpen;
    int32_t spot = -1;                                     // la porte d'une alerte ou d'une caravane, la ronde d'une fête, le terrain d'un chantier, l'endroit fermé
    int32_t amount = 1;                                    // force de la pluie, 1 à 3 ; nombre de caravaniers
};

enum Flag : uint8_t { kWalk = 1, kRun = 2, kInside = 4, kRing = 8, kGone = 16, kPass = 32 };  // kPass : il ne fait que passer une porte, sans y retenir de place
enum class Why : uint8_t { Life, Work, Meal, Leisure, School, Rain, Alarm, Feast, Site, Habit, Count };
struct Way { int32_t node = 0, far = 0, half = 0; };       // un nœud du trajet, son éloignement du départ, le jeu libre à cet endroit
struct Leg {                                               // un trajet ou une halte
    Ms from = 0, until = 0;
    P3 at;                                                 // d'où l'on part
    int32_t spot = -1;                                     // où l'on est, ou là où l'on va
    int32_t way = 0, steps = 0, length = 0, full = 0;      // le trajet : ses nœuds, ses millimètres, sa durée s'il n'est pas interrompu
    int16_t slot = -1, side = -1;                          // la place, et celle de l'autre quand on marche à deux
    uint8_t act = 0, prop = 0, flags = 0;
    Why why = Why::Life;
    int16_t habit = -1;
};
struct Lamp { Ms at = 0; int32_t spot = -1; bool on = false; };
struct Day {
    int64_t number = 0;
    std::vector<Person> people;                            // habitants, nouveaux venus, puis gens de passage
    std::vector<Leg> legs;
    std::vector<int32_t> first;                            // les étapes de la personne p : de first[p] à first[p + 1]
    std::vector<Way> way;
    std::vector<Lamp> lamps;                               // dans l'ordre du temps
    int32_t hurried = 0, stranded = 0;                     // rentrés en courant avant l'aube, après une alerte ; restés dehors, ce que les essais refusent
    uint64_t fingerprint() const;
};

enum class Talk : uint8_t { None, Speaks, Listens, Waves };
struct State {                                             // mètres et radians, prêts à afficher
    double x = 0, y = 0, z = 0, yaw = 0, speed = 0;
    uint8_t act = 0, prop = 0, flags = 0;
    Why why = Why::Life;
    Talk talk = Talk::None;
    int32_t spot = -1, leg = -1, with = -1;                // with : à qui l'on parle
};

class Town {
public:
    Plan plan;
    PlaceRow place;
    std::vector<Named> named;                              // les personnages d'ici, avec leurs habitudes
    uint64_t seed = 0;
    std::string error;

    bool open(const Plan& plan, const Trades& trades, const PlaceRow& place, uint64_t world_seed);
    void tell(const std::vector<Fact>& facts);             // la liste complète ; seules les journées touchées se refont
    const std::vector<Fact>& facts() const { return facts_; }
    const Trades& trades() const { return *trades_; }
    const Day& day(int64_t number);
    const Day& at(Ms t) { return day(day_of(t)); }

    int leg_at(const Day& d, int person, Ms t) const;      // l'étape en cours, -1 hors de la journée
    State pose(const Day& d, int person, Ms t) const;
    // Tout le monde d'un coup, avec les conversations et les saluts.
    void snapshot(Ms t, std::vector<State>& out);
    bool lit(int spot, Ms t);                              // cette lampe brûle-t-elle ?
    const Fact* active(What what, Ms t, int spot = -1) const;
    int64_t computed() const { return computed_; }         // journées calculées depuis l'ouverture

private:
    const Trades* trades_ = nullptr;
    Routes routes_;
    std::vector<Fact> facts_;
    std::vector<Day> days_;                                // les dernières journées demandées
    std::vector<std::pair<std::vector<int32_t>, Folk>> folk_;
    int64_t computed_ = 0;
    const Folk& folk(int64_t number);
};

// Un habitant que l'on retient pour lui parler vit un instant à son propre rythme, puis rattrape la ville en pressant le pas.
struct Hold { Ms from = 0, until = 0; };
constexpr Ms private_time(Ms t, Hold h) {
    if (t <= h.from) return t;
    if (t <= h.until) return h.from;
    const Ms caught = h.from + (t - h.until) * 11 / 5;
    return caught < t ? caught : t;
}

}  // namespace aelyra::life
