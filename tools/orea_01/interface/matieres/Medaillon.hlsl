// Oréa • médaillon rond : portrait ou technique. Le voile de recharge se retire dans le sens horaire.
// Entrées : UV, Couleur (image, déjà linéaire), Recharge (part restante), Eclat (retour), Gris (non choisi).
float2 p = (UV - 0.5) * 2.0;
float d = length(p);
float px = max(abs(ddx(p.x)) + abs(ddy(p.x)), 0.00001);
float masque = saturate((1.0 - d) / px / 1.2);
float3 c = Couleur;
float lum = dot(c, float3(0.2126, 0.7152, 0.0722));
float3 terne = lerp(c, float3(lum, lum, lum), 0.45) * float3(0.50, 0.55, 0.62);
c = lerp(c, terne, Gris);
float a = frac(atan2(p.x, -p.y) / 6.2831853 + 1.0);
float grain = px / (6.2831853 * max(d, 0.04));
float bord = (a - (1.0 - Recharge)) / grain;
float actif = step(0.0005, Recharge);
float voile = actif * max(saturate(bord + 0.5), step(0.999, Recharge));
c = lerp(c, lerp(c, float3(lum, lum, lum), 0.55) * float3(0.075, 0.085, 0.105), voile);
float trait = actif * step(Recharge, 0.998) * exp(-abs(bord) * 0.55) * saturate(d * 4.0);
c += trait * float3(0.72, 0.52, 0.22);
float v = saturate((d - 0.72) / 0.28);
c *= pow(1.0 - 0.35 * v * v, 2.2);
float an = (d - 0.84) / 0.10;
c = c * (1.0 + 1.2 * Eclat) + Eclat * exp(-an * an) * float3(0.95, 0.68, 0.30);
return float4(c, masque);
