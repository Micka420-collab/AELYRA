// Le pas d'Oréa : ce que sa marche fait au quai, calculé depuis l'heure, sans rien retenir.
//
// Un pied se pose toutes les huit secondes. Tout ce qui pend, flotte ou tient debout lit le même nombre : le temps passé
// depuis le dernier pas. Quand Oréa s'arrête, aucun cas spécial : le dernier pas vieillit, et tout s'éteint.
// C++17 seul : ni Unreal, ni allocation, ni exception. Jumeau de tools/scenes/pas.py ; tests/scenes/test_pas.py les compare.
// Unités : secondes, mètres, degrés. Repère : x vers l'est, y vers le nord, z en haut. Oréa marche vers l'ouest.
#pragma once

#include <algorithm>
#include <cmath>

namespace aelyra::scenes {

constexpr double kPi = 3.14159265358979323846;
constexpr double kPeriod = 8.0;      // un pied toutes les huit secondes
constexpr double kMemory = 10.0;     // au-delà, une chose qui balançait est tout à fait immobile
constexpr double kFriction = .45;    // par seconde, au crochet
constexpr double kStepKick = .20;    // m/s rendus au quai par un pied qui se pose
constexpr double kHaltKick = .42;    // m/s perdus d'un coup quand la marche cesse
constexpr double kDip = .35;         // m, de la mer au quai, de part et d'autre du milieu
constexpr double kRoll = .35;        // degrés
constexpr double kWave = 90.0;       // m/s : le pas traverse le quai d'ouest en est
constexpr double kWest = -175.0;     // m, là où l'onde commence

class Gait {
 public:
  // Oréa marche toujours.
  constexpr Gait() = default;

  // Oréa s'arrête à « halt », l'instant d'un pas qui ne viendra pas. Un autre instant est ramené au pas dû le plus proche.
  explicit Gait(double halt) : halts_(std::isfinite(halt)), step_(halts_ ? std::round(halt / kPeriod) : 0.0) {}

  bool halts() const { return halts_; }
  double halt() const { return step_ * kPeriod; }
  bool still(double t) const { return halts_ && t >= halt(); }

  // Secondes depuis le dernier pas posé.
  double age(double t) const {
    const double k = std::floor(t / kPeriod);
    return t - (halts_ ? std::min(k, step_ - 1.0) : k) * kPeriod;
  }

  // Retard du pas à cet endroit du quai.
  static double wave(double x) { return (x - kWest) / kWave; }

  // Angle d'une chose pendue, en degrés, positif vers l'ouest. « length » : du crochet au centre de la chose.
  double swing(double t, double length, double friction = kFriction) const {
    if (!(length > 0.0)) return 0.0;
    const double w = std::sqrt(9.81 / length);
    const double rest = std::exp(-friction * kMemory);
    const auto one = [&](double s, double kick) {
      return kick / (length * w) * (std::exp(-friction * s) - rest) / (1.0 - rest) * std::sin(w * s);
    };
    double a = 0.0;
    for (double s = age(t); s < kMemory; s += kPeriod) a += one(s, kStepKick);
    if (still(t) && t - halt() < kMemory) a += one(t - halt(), kHaltKick);
    return a * 180.0 / kPi;
  }

  // Hauteur du quai au-dessus de son milieu, vue de la mer. Le pied se pose au plus bas.
  double height(double t) const { return still(t) ? -kDip : -kDip * std::cos(2.0 * kPi * t / kPeriod); }

  // Inclinaison du quai, en degrés : un pas à gauche, un pas à droite.
  double roll(double t) const {
    if (!still(t)) return kRoll * std::sin(kPi * t / kPeriod);
    const double u = t - halt();
    return kRoll * kPi / kPeriod * std::cos(kPi * step_) * u * std::exp(-u / .5);
  }

  // De 0 à 1 : la flexion qui avale le pas. Ceux d'Oréa partent 0,35 s avant lui, les nouveaux venus 0,30 s trop tard.
  // Le corps attend le pas suivant : il plie aussi pour celui qui ne viendra pas.
  double knees(double t, double late = 0.0) const {
    const double u = t - late;
    const double due = nearest(u / kPeriod);
    const double s = u - due * kPeriod;
    if ((halts_ && due > step_) || s < -.35 || s > .70) return 0.0;
    const double k = s < .10 ? (s + .35) / .45 : 1.0 - (s - .10) / .60;
    return k * k * (3.0 - 2.0 * k);
  }

  // Le vent de la marche, de 0 à 1 et un peu plus : c'est lui qui gonfle la voile.
  double breath(double t) const {
    if (still(t)) {
      const double u = t - halt();
      return u < 1.0 ? (1.0 - u) * (1.0 - u) * (1.0 + 2.0 * u) : 0.0;
    }
    return 1.0 - .12 * std::cos(2.0 * kPi * t / kPeriod - .9) * (halts_ ? std::min(1.0, (halt() - t) / 1.5) : 1.0);
  }

 private:
  // L'entier le plus proche ; à égale distance, le pair, comme round() en Python.
  static double nearest(double v) {
    const double f = std::floor(v), d = v - f;
    if (d != .5) return d < .5 ? f : f + 1.0;
    return std::fmod(f, 2.0) == 0.0 ? f : f + 1.0;
  }

  bool halts_ = false;
  double step_ = 0.0;
};

struct Ring {
  double radius;    // mètres
  double strength;  // de 0 à 1
};

// Un rond dans un verre, une flaque ou un seau. Un coup vient d'en dessous : il part du centre. Un pas secoue le verre : il part du bord.
inline Ring ring(double age, double radius, bool from_center, double speed = .34) {
  if (!(age >= 0.0) || age > 1.6 || !(radius > 0.0)) return {0.0, 0.0};
  const double way = std::fmod(age * speed / radius, 2.0);
  const double r = way <= 1.0 ? way : 2.0 - way;
  const double f = 1.0 - age / 1.6;
  return {radius * (from_center ? r : 1.0 - r), f * f};
}

}  // namespace aelyra::scenes
