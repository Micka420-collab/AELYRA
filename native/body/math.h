// Vecteurs et rotations du corps visible, dans le repère d'Unreal : centimètres, X devant, Y à droite, Z en haut.
//
// Une rotation est un FQuat : mêmes x, y, z, w, même produit (a * b applique b, puis a) et même sens. Tourner de +90 degrés autour
// de Z mène donc X sur Y : un lacet positif tourne à droite. Tous les angles sont en radians ; seuls les réglages sont en degrés.
#pragma once
#include <cmath>

namespace aelyra {
namespace body {

constexpr double kPi = 3.14159265358979323846, kRad = kPi / 180;

struct Vec {
    double x = 0, y = 0, z = 0;
    Vec operator+(const Vec& o) const { return {x + o.x, y + o.y, z + o.z}; }
    Vec operator-(const Vec& o) const { return {x - o.x, y - o.y, z - o.z}; }
    Vec operator-() const { return {-x, -y, -z}; }
    Vec operator*(double k) const { return {x * k, y * k, z * k}; }
    Vec& operator+=(const Vec& o) { return *this = *this + o; }
};
constexpr Vec kUp{0, 0, 1};

inline double clamp(double v, double low, double high) { return v > low ? (v < high ? v : high) : low; }  // une valeur NaN rend `low`
inline double dot(const Vec& a, const Vec& b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline Vec cross(const Vec& a, const Vec& b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
inline double length(const Vec& v) { return std::sqrt(dot(v, v)); }
inline Vec flat(const Vec& v) { return {v.x, v.y, 0}; }
inline Vec unit(const Vec& v, const Vec& spare) { const double l = length(v); return l > 1e-9 ? v * (1 / l) : spare; }
inline Vec limit(const Vec& v, double most) { const double l = length(v); return l > most ? v * (most / l) : v; }
inline Vec beside(const Vec& axis) { return unit(cross(axis, std::fabs(axis.x) < .7 ? Vec{1, 0, 0} : Vec{0, 1, 0}), kUp); }  // un travers quelconque
inline double wrap(double turn) { return std::remainder(turn, 2 * kPi); }  // entre -pi et pi, au plus court
// Un monde tient dans 10 000 km ; au-delà, ou sans valeur, une donnée est fausse. Faux aussi pour NaN.
inline bool sane(double v) { return std::fabs(v) < 1e9; }
inline bool sane(const Vec& v) { return sane(v.x) && sane(v.y) && sane(v.z); }

struct Quat {
    double x = 0, y = 0, z = 0, w = 1;
    Quat operator*(const Quat& o) const {
        return {w * o.x + x * o.w + y * o.z - z * o.y, w * o.y - x * o.z + y * o.w + z * o.x, w * o.z + x * o.y - y * o.x + z * o.w, w * o.w - x * o.x - y * o.y - z * o.z};
    }
    Quat operator-() const { return {-x, -y, -z, w}; }                 // l'inverse, pour une rotation unitaire
    Vec operator*(const Vec& v) const { const Vec q{x, y, z}, t = cross(q, v) * 2; return v + t * w + cross(q, t); }
};
inline Quat around(const Vec& axis, double turn) { const double s = std::sin(turn / 2); return {axis.x * s, axis.y * s, axis.z * s, std::cos(turn / 2)}; }
inline double angle(const Quat& q) { return 2 * std::atan2(length({q.x, q.y, q.z}), std::fabs(q.w)); }

// La plus courte rotation qui mène une direction unitaire sur une autre ; `spare` sert d'axe quand elles s'opposent.
inline Quat between(const Vec& from, const Vec& to, const Vec& spare) {
    const Vec c = cross(from, to);
    const double w = 1 + dot(from, to), l = std::sqrt(dot(c, c) + w * w);
    if (l < 1e-6) return {spare.x, spare.y, spare.z, 0};
    return {c.x / l, c.y / l, c.z / l, w / l};
}

// Roulis, tangage et lacet d'un FRotator, en radians : roulis positif, le côté droit descend ; tangage positif, on regarde en haut.
struct Angles { double roll = 0, pitch = 0, yaw = 0; };
inline Quat quat(const Angles& a) { return around(kUp, a.yaw) * around({0, 1, 0}, -a.pitch) * around({1, 0, 0}, -a.roll); }

}  // namespace body
}  // namespace aelyra
