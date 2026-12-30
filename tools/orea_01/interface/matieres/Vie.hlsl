// Oréa • jauge de vie. Une perte s'efface en or, un soin balaie la barre, la vie basse bat.
// Entrées : UV, Temps, Vie, Traine, Alerte, Choc, Soin. Couleurs composées en sRGB, rendues en linéaire.
float2 px = max(float2(abs(ddx(UV.x)) + abs(ddy(UV.x)), abs(ddx(UV.y)) + abs(ddy(UV.y))), float2(0.00001, 0.00001));
float r = px.y / px.x;
float2 q = float2(UV.x * r, UV.y);
float d = length(float2(max(max(0.5 - q.x, q.x - (r - 0.5)), 0.0), q.y - 0.5));
float masque = saturate((0.5 - d) / px.y / 1.2);
float plein = saturate((Vie - UV.x) / px.x / 1.2 + 0.5) * step(0.0005, Vie);
float perdu = saturate((Traine - UV.x) / px.x / 1.2 + 0.5) * step(0.0005, Traine);
float b = (UV.y - 0.30) / 0.20;
float galbe = 0.62 + 0.55 * exp(-b * b) - 0.30 * UV.y;
float onde = 1.0 + 0.045 * sin(q.x * 1.9 - Temps * 1.4) * sin(q.x * 0.7 + Temps * 0.8);
float pouls = Alerte * (0.5 + 0.5 * sin(Temps * 6.2));
float3 sang = float3(0.80, 0.17, 0.14) * (galbe * onde) + float3(0.10, 0.02, 0.02);
sang = lerp(sang + pouls * float3(0.26, 0.07, 0.04), float3(1.0, 0.90, 0.80), 0.62 * Choc);
float s = (UV.x - (1.0 - Soin) * max(Vie, 0.02)) / 0.09;
sang += Soin * float3(0.05, 0.17, 0.08) + step(0.001, Soin) * exp(-s * s) * float3(0.30, 0.50, 0.28);
float front = exp(-abs(UV.x - Vie) / px.x * 0.45) * step(0.004, Vie) * step(Vie, 0.996);
sang += front * float3(0.30, 0.17, 0.12);
float3 or_ = float3(0.98, 0.72, 0.45) * galbe + float3(0.05, 0.0, 0.0);
float3 c = float3(0.05, 0.03, 0.045) + pouls * float3(0.15, 0.01, 0.01);
c = saturate(lerp(lerp(c, or_, perdu), sang, plein));
c = lerp(pow((c + 0.055) / 1.055, float3(2.4, 2.4, 2.4)), c / 12.92, step(c, float3(0.04045, 0.04045, 0.04045)));
return float4(c, masque);
