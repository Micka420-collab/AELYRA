// Le temps du monde vivant. Un jour du ciel dure 24 minutes réelles : une heure du ciel fait une minute, une minute du ciel
// une seconde. Ce n'est pas le jour de 24 heures réelles de tools/estate et du registre : les deux ne se mêlent jamais.
#pragma once
#include <cstdint>

namespace aelyra::life {

using Ms = int64_t;                                       // millisecondes UTC, données par le serveur
constexpr Ms kMinute = 1000, kHour = 60 * kMinute, kDay = 24 * kHour, kService = 6 * kHour;
constexpr Ms kDawn = 3 * kHour;                           // une journée d'habitant commence à 3 h, quand les rues sont vides

constexpr int64_t floor_div(int64_t a, int64_t b) { return a / b - (a % b != 0 && (a < 0) != (b < 0) ? 1 : 0); }
constexpr int64_t floor_mod(int64_t a, int64_t b) { return a - floor_div(a, b) * b; }
constexpr int64_t day_of(Ms t) { return floor_div(t - kDawn, kDay); }
constexpr Ms day_start(int64_t day) { return day * kDay + kDawn; }
constexpr Ms clock_of(Ms t) { return floor_mod(t, kDay); }                       // depuis minuit
constexpr int hour_of(Ms t) { return int(clock_of(t) / kHour); }
// L'instant où l'horloge marque `clock` dans la journée `day`. De 0 h à 3 h, c'est la fin de cette journée-là.
constexpr Ms at_clock(int64_t day, Ms clock) { return day * kDay + (clock < kDawn ? clock + kDay : clock); }

}  // namespace aelyra::life
