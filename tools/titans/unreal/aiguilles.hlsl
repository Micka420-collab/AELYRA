// Les aiguilles des horloges d'Ostrelle, à l'heure du jeu. Corps d'un nœud Custom (sortie : CMOT Float 1).
// Entrées : UV (TexCoord 0 du maillage de la ville), Heure (réel de 0 à 24). Rend 1 sur une aiguille, 0 ailleurs.
// Couleur : lerp(couleur, (0.012, 0.009, 0.007), aiguille) ; émission : émission * (1 - aiguille). Hors des cadrans, la sortie vaut 0.
float2 p = (UV - float2(0.5625, 0.9375)) / 0.057421875;
float pixel = max(length(ddx(p)), length(ddy(p)));
float rendu = 0;
for (int i = 0; i < 2; i++)
{
    float tour = 6.2831853 * frac(i == 0 ? Heure / 12 : Heure);
    float longueur = i == 0 ? 0.50 : 0.76;
    float demi = i == 0 ? 0.052 : 0.034;
    float2 sens = float2(sin(tour), -cos(tour));
    float t = dot(p, sens);
    float ecart = abs(p.x * sens.y - p.y * sens.x);
    float large = t < 0 ? demi * lerp(0.5, 1.0, saturate(t / 0.14 + 1))
                : t < 0.7 * longueur ? demi * lerp(1.0, 0.7, t / (0.7 * longueur))
                : demi * 0.7 * saturate((longueur - t) / (0.3 * longueur));
    float dedans = (t > -0.14 && t < longueur) ? saturate((large - ecart) / max(pixel, 1e-4) + 0.5) : 0;
    rendu = max(rendu, dedans);
}
return rendu * step(length(p), 0.95);
