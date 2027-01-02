// Dit la valeur de la marche aux instants demandés sur l'entrée : « halt(ou nan) t x longueur retard rayon », une ligne par demande.
#include <cstdio>

#include "gait.h"

int main() {
  double halt, t, x, length, late, radius;
  while (std::scanf("%lf %lf %lf %lf %lf %lf", &halt, &t, &x, &length, &late, &radius) == 6) {
    const aelyra::scenes::Gait g = std::isnan(halt) ? aelyra::scenes::Gait() : aelyra::scenes::Gait(halt);
    const auto a = aelyra::scenes::ring(late, radius, true), b = aelyra::scenes::ring(late, radius, false);
    std::printf("%.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g %.17g\n", g.age(t), g.wave(x), g.swing(t, length), g.height(t), g.roll(t), g.knees(t, late), g.breath(t), a.radius, a.strength, b.radius, b.strength);
  }
  return 0;
}
