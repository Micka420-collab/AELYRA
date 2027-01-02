// Une marche, une course et un sprint calculés, dans les mêmes voies que les gestes.
//
// Ils servent quand un corps n'a pas d'animations à lui. Le pied posé recule exactement à la vitesse du corps : il ne glisse pas,
// quelle que soit l'allure. Mètres et secondes ; la vitesse est donnée dans le repère du corps, X devant et Y à droite.
#pragma once
#include "body/body.h"
#include "gesture/gesture.h"

namespace aelyra {
namespace gesture {

class Gait {
public:
    // `stance` : la pose tenue à l'arrêt, garde ou repos. `hips` : lacet du bassin en degrés et sens de la marche (voir body::Turn).
    // `grade` : montée par mètre parcouru ; sur une pente ou des marches, le pas se raccourcit.
    Pose step(double dt, const Vec& velocity, const Pose& stance, double hips = 0, double scale = 1, double grade = 0);
    bool down(int side) const { return down_[side]; }   // ce pied porte le corps ; 0 le droit, 1 le gauche
    double phase() const { return phase_; }
    void reset() { *this = Gait(); }

    static double period(double speed);     // secondes pour deux pas
    static double duty(double speed);       // part de ce temps où un pied porte

private:
    double phase_ = 0;
    double steep_ = 0;
    body::Spring flow_;                     // la vitesse vue par les jambes, un souffle après celle du corps
    bool down_[2] = {true, true};
    bool fresh_ = true;
};

}  // namespace gesture
}  // namespace aelyra
