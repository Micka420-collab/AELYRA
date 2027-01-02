// La Ronde : où se trouve chaque Titan en marche, à n'importe quelle heure du serveur.
// Tout est une fonction pure du temps. Rien à enregistrer, rien à répliquer : le serveur, le client et l'éditeur
// posent la même question et reçoivent la même réponse, y compris après un redémarrage.
#pragma once
#include <string>
#include <vector>

#include "../combat/json.h"
#include "grid.h"

namespace aelyra::world {

struct Check;

// Courbe fermée : B-spline cubique uniforme. Position, vitesse et accélération continues.
struct Loop {
    std::vector<double> c;
    double value(double u, double* d1 = nullptr, double* d2 = nullptr) const;  // u en nombre de points de contrôle
};

// L'anneau : une ligne médiane, et deux pistes décalées le long de sa normale. À un arrêt, les deux pistes sont donc
// parallèles et les deux villes se font face exactement.
struct Ring {
    Loop radius, half_gap, ground;
    // `side` : 0 pour la ligne médiane, +1 pour la piste extérieure, -1 pour l'intérieure. `d` reçoit la dérivée selon l'angle.
    V2 at(double angle, double side, V2* d = nullptr) const;
    double z(double angle) const;
    double gap(double angle) const;
};

// Une piste, parcourue à l'abscisse s, en mètres, toujours dans le sens de la marche. s = 0 à l'est.
class Lane {
public:
    void build(const Ring& ring, int side, int turn);  // turn : +1 dans le sens des aiguilles d'une montre
    double length() const { return length_; }
    double wrap(double s) const { return s - std::floor(s / length_) * length_; }
    double angle(double s) const;                      // angle autour du centre du monde
    V3 at(double s, V2* dir = nullptr) const;
    double abscissa(double angle) const;               // l'inverse de angle()
    int turn() const { return turn_; }
    int side() const { return side_; }

private:
    double speed(double progress) const;
    double span(double a, double b) const;
    static constexpr int kSamples = 4096;
    Ring ring_;
    int side_ = 1, turn_ = 1;
    double length_ = 1;
    std::vector<double> cum_, progress_, rate_;
};

struct Track { double lateral = 0, radius = 45, depth = 10, offset = 0, lead = 0, stance = 0.75; };  // une file d'empreintes
struct Hip { double x = 0, y = 0, z = 0, thigh = 0, shank = 0, ankle = 0; int knee = 1; };           // knee : +1 le genou plie vers l'avant

// Un arrêt : un grand croisement, ou une halte entre deux croisements.
struct Stop { std::string id, name; bool crossing = false; int lane = -1; double angle = 0; V2 p, along; double z = 0; };
// Le même arrêt, vu par un Titan : quand, et à quelle abscisse. `shift` avance ou retarde chaque patte pour qu'elle soit posée.
struct Call { int stop = 0; double from = 0, to = 0, s = 0; std::vector<double> shift; };

struct Walker {
    std::string id, city, zone, name, gait;
    int lane = 0, quarter = 0;
    double stride = 250, jitter = 0, ramp = 50, meet_ramp = 50, bob = 1, roll = 0, deck = 400, length = 1400, half_width = 190, wheelbase = 340;
    // Le contour qu'aucune terrasse, aucun toit ni aucun ponton ne dépasse : `reach` à bâbord et à tribord sur `broad` mètres de long, puis la cité s'amincit jusqu'à `tip` au bout du museau et de la queue.
    double reach[2] = {245, 245}, broad = 800, tip = 110;
    bool coughs = false;
    Track tracks[2];                        // 0 à gauche, 1 à droite
    std::vector<Hip> hips;                  // côté droit, de l'avant vers l'arrière ; le côté gauche est son miroir
    std::vector<double> prints[2];          // abscisses, croissantes, un tour complet
    std::vector<Call> calls;                // huit par tour, dans l'ordre
    int legs() const { return int(hips.size()) * 2; }  // patte 2i : paire i à gauche ; 2i + 1 : à droite
};

struct Pose {
    V3 p;                                    // sous le milieu du corps, au niveau du sol
    double yaw = 0, pitch = 0, roll = 0;     // cap de x vers y ; nez vers le haut ; penché à droite
    double s = 0, speed = 0;
    int call = 0;                            // arrêt en cours, sinon le prochain
    bool halted = false;
    double left = 0;                         // secondes avant le départ, ou avant l'arrivée
    double cough = 0;                        // 0 à 1
};
struct Foot {
    V3 hip, knee, ankle, sole;
    double yaw = 0, pitch = 0;               // orientation du pied
    double swing = 0, lands = 0;             // avancée du pas, 0 à 1, et secondes avant qu'il se pose
    int print = 0;                           // empreinte tenue, ou visée pendant le pas
    bool down = true;
};
struct Meeting { bool ever = false; int stop = 0; double from = 0, to = 0; };  // main tendue : ouverte de from à to, en secondes du serveur
struct Footprint { V2 p; double z = 0, r = 0, depth = 0, yaw = 0; int walker = 0, track = 0, index = 0; };
// Un reviens-vite : barque volante qui relie l'Embarcadère d'Oréa à une ville.
struct Ferry { V3 p; double yaw = 0; int leg = 0; double u = 0, left = 0; };  // leg : 0 à quai, 1 vers la ville, 2 en ville, 3 vers le quai

class Ronde {
public:
    std::string error;
    double lap = 14400, gangway = 45, gangway_warning = 60, footfall_warning = 12, lift_ride = 28, lift_wait = 26;
    double pier_root = 150, pier_reach = 245, pier_width = 24, pvp_margin = 250;
    V2 lift{17, 236};                        // nacelle avant, dans le repère du corps ; l'autre est à -x
    double ferry_every = 720, ferry_wait = 120, ferry_flight = 240, ferry_height = 640, ferry_step = 34;
    V3 ferry_quay;                           // dans le monde
    V2 berth;                                // où un reviens-vite accoste, dans le repère de la ville
    V2 orea;                                 // centre de la carte d'Oréa dans le monde
    double size = 16128;
    Ring ring;
    Lane lanes[2];                           // 0 : extérieure, 1 : intérieure
    std::vector<Stop> stops;                 // quatre croisements, puis quatre haltes par piste
    std::vector<Walker> walkers;

    // `zones` : zones.json, pour ne pas écrire deux fois le nom d'une ville.
    bool load(const Json& ronde, const Json& zones);
    double lap_time(double server_s) const { const double t = server_s + offset_; return t - std::floor(t / lap) * lap; }
    int find(const std::string& id) const;   // par identifiant de titan, de ville ou de zone ; -1 si inconnu
    Pose pose(int walker, double server_s) const;
    void feet(int walker, double server_s, std::vector<Foot>& out) const;
    // La main tendue entre deux villes : celle qui est ouverte, sinon la prochaine.
    Meeting next_meeting(int a, int b, double server_s) const;
    Ferry ferry(int walker, double server_s) const;
    std::vector<Footprint> footprints() const;
    // Un point du corps vers le monde, et l'inverse.
    static V3 to_world(const Pose& p, V3 local);
    static V3 to_local(const Pose& p, V3 world);
    // Les preuves : jamais de choc, jamais de patte trop courte, tous les pieds au sol pendant une halte.
    std::vector<Check> prove() const;

private:
    struct Going { double s = 0, speed = 0, cruise = 1; int call = 0; bool halted = false; double left = 0; };
    Going going(const Walker& w, double lap_t) const;
    double shift(const Walker& w, int leg, double lap_t) const;
    double reach(const Walker& w, int leg, double lap_t) const;            // abscisse de la hanche, retard ou avance compris
    int64_t phase(const Walker& w, int side, double at, double& swing) const;  // empreinte tenue ou quittée, et avancée du pas
    V3 print_at(const Walker& w, int side, int64_t k, double& yaw) const;
    V3 ferry_dock(int walker) const;
    double offset_ = 0, cough_every_ = 300;
};

std::string describe(const Ronde& r);

}  // namespace aelyra::world
