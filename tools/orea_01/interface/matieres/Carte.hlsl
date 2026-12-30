// Oréa • mini-carte ronde, nord en haut : plan peint, regard, personnage et repère de la piste.
// Entrées : UV, Temps, Plan et Fleche (textures), Centre (u, v, portée), Caps (personnage, caméra) en tours,
// Repere (est, sud, état) où l'état vaut 0 sans piste, 1 dans la carte, 2 au bord.
float2 p = (UV - 0.5) * 2.0;
float d = length(p);
float px = max(abs(ddx(p.x)) + abs(ddy(p.x)), 0.00001);
float masque = saturate((1.0 - d) / px / 1.2);
float2 uv = Centre.xy + p * Centre.z;
float3 c = Texture2DSampleGrad(Plan, PlanSampler, uv, ddx(uv), ddy(uv)).rgb;
float2 hors = max(-uv, uv - 1.0);
c = lerp(c, float3(0.010, 0.040, 0.055), saturate(max(hors.x, hors.y) * 40.0));
float t = Caps.y * 6.2831853;
float angle = dot(p, float2(sin(t), -cos(t))) / max(d, 0.0001);
float cone = smoothstep(0.76, 0.90, angle) * smoothstep(0.78, 0.10, d) * smoothstep(0.02, 0.12, d);
c = lerp(c, float3(1.0, 0.89, 0.62), cone * 0.30);
float v = saturate((d - 0.60) / 0.40);
c *= pow(1.0 - 0.58 * v * v, 2.2);
float2 m = p - Repere.xy;
float vu = step(0.5, Repere.z);
float loin = step(1.5, Repere.z);
float2 n = Repere.xy / max(length(Repere.xy), 0.0001);
float le = dot(m, n);
float tr = abs(m.x * n.y - m.y * n.x);
float losange = (abs(m.x) + abs(m.y)) - 0.085;
float fleche = max(tr * 0.925 + le * 0.381 - 0.042, 0.6 * (0.070 - tr) - le - 0.060);
float forme = lerp(losange, fleche, loin);
c = lerp(c, float3(0.030, 0.012, 0.004), vu * saturate((0.036 - forme) / px + 0.5) * 0.90);
c = lerp(c, float3(0.92, 0.66, 0.26), vu * saturate(-forme / px + 0.5));
float tour = frac(Temps * 0.55);
float rond = (length(m) - 0.07 - tour * 0.20) / 0.018;
c += vu * (1.0 - loin) * (1.0 - tour) * exp(-rond * rond) * float3(0.80, 0.55, 0.20);
float h = Caps.x * 6.2831853;
float2 w = float2(p.x * cos(h) + p.y * sin(h), p.y * cos(h) - p.x * sin(h)) / 0.205;
float2 fuv = w * 0.5 + 0.5;
float4 f = Texture2DSampleGrad(Fleche, FlecheSampler, fuv, ddx(fuv), ddy(fuv));
float dedans = step(abs(w.x), 1.0) * step(abs(w.y), 1.0);
c = lerp(c, f.rgb, f.a * dedans);
return float4(c, masque);
