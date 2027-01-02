// La ville haute d'Oréa : halles de bois à double toit relevé, maisons d'ivoire coiffées d'ardoise bleue, tours, palais,
// remparts à niches éclairées, Grande Cloche, port sur pilotis et pont rompu. Tout est construit ici, sans ressource tierce.
#include <algorithm>

#include "facade.h"
#include "kit.h"

namespace aelyra::world {
namespace {

const Ink kWarm[4] = {ink(0xdcc8a2, Mat::Stone), ink(0xcfb994, Mat::Stone), ink(0xe3d4b5, Mat::Stone), ink(0xc8b290, Mat::Stone)};
const Ink kPlinth = ink(0xa8977b, Mat::Stone), kPave = ink(0xbcae92, Mat::Stone), kLime = ink(0xe6d8ba, Mat::Plaster), kShade = ink(0x6d6353, Mat::Stone);
const Ink kBeam = ink(0x4b382a, Mat::Wood), kPost = ink(0x5d4534, Mat::Wood), kDeck = ink(0x86694a, Mat::Wood), kRust = ink(0x7a4631, Mat::Wood);
const Ink kGold = ink(0xd9a648, Mat::Copper), kBell = ink(0xf3b23f, Mat::Amber, 105), kIron = ink(0x46464c, Mat::Iron), kLead = ink(0x5d6b74, Mat::Copper);
const Ink kThread = ink(0xe6b257, Mat::Cloth), kSail = ink(0x9d4a35, Mat::Cloth), kRope = ink(0x8f7a55, Mat::Cloth);
const Ink kLantern = ink(0xffa03e, Mat::Amber, 255), kCandle = ink(0xffcf75, Mat::Amber, 240);
const uint32_t kSlate[4] = {0x4d6379, 0x43586e, 0x586d80, 0x3d5064};
const uint32_t kMoss[3] = {0x7d7a3a, 0x666c31, 0x948740};
const uint32_t kDye[4] = {0xb0382b, 0x47568c, 0x2f7f7a, 0xe2d6bb};  // rouge, indigo, vert de mer, écru
constexpr double kFront = kPi / 2;  // la façade regarde +y

Ink slate(Rng& r) { const uint32_t c = kSlate[r.below(4)]; return shade(ink(c, Mat::Tile), r.range(0.92, 1.1)); }
Ink stone_of(Rng& r) { const Ink k = kWarm[r.below(4)]; return shade(k, r.range(0.94, 1.05)); }

// Une vitre : le bas plus clair que le haut, et une sur quatre éteinte.
struct Glass { Ink low, high; };
Glass glass(Rng& r, double lit = 0.76) {
    const double on = r.u(), warm = r.u();
    if (on > lit) return {ink(0x24303c, Mat::Iron), ink(0x3b4b59, Mat::Iron)};
    const int glow = int(140 + 105 * warm);
    return {ink(warm > 0.5 ? 0xffcb6e : 0xffb653, Mat::Amber, glow), ink(0xe98a30, Mat::Amber, glow * 3 / 4)};
}

// Mousse drapée sur une arête : un coussin bombé sur le dessus, une nappe qui coule sur la face et s'effiloche, puis
// quelques mèches. `at` est un point de l'arête, `out` la direction du vide.
void moss(Builder& b, Rng& r, V3 at, double wide, double deep, double drop, V3 out, int detail) {
    const uint32_t tint = kMoss[r.below(3)];
    const V3 along{-out.y, out.x, 0};
    const double p1 = r.u() * kTau, p2 = r.u() * kTau, puff = 0.10 + 0.22 * dmin(1.0, deep), tone = r.range(0.84, 1.1);
    auto edge = [&](double u) { const double x = 2 * u - 1; return std::sqrt(dmax(0, 1 - x * x)); };
    auto fall = [&](double u) { const double x = 2 * u - 1; return drop * edge(u) * (0.52 + 0.27 * dsin(p1 + 4.7 * x) + 0.21 * dsin(p2 + 11.3 * x)); };
    auto at_of = [&](double u, double v) {
        const double x = (2 * u - 1) * wide, e = edge(u);
        if (v < 0.4) {  // sur le dessus, de l'arrière vers l'arête
            const double q = v / 0.4, lump = 1 + 0.35 * dsin(p2 + 7 * u);
            return at + along * x + out * mix(-deep * e, 0.08 + 0.5 * puff * e, q) + V3{0, 0, puff * e * lump * dsin(kPi * (0.12 + 0.62 * q))};
        }
        const double q = (v - 0.4) / 0.6;
        return at + along * x + out * (0.08 + puff * e * (0.5 + 0.55 * dsin(kPi * dmin(1, 1.25 * q)))) + V3{0, 0, mix(puff * e * 0.66, -fall(u), q)};
    };
    b.pen = shade(ink(tint, Mat::Leaf), tone);
    sheet(b, detail ? 4 : 9, detail ? 2 : 5, [&](double u, double v) { return at_of(u, 1 - v); }, 0);
    const int strands = detail ? 0 : 1 + int(r.below(4));
    for (int i = 0; i < strands; ++i) {
        const double u = r.range(0.15, 0.85), l = drop * r.range(0.25, 0.7), thick = r.range(0.05, 0.12);
        b.pen = shade(ink(tint, Mat::Leaf), tone * r.range(0.74, 0.95));
        const V3 p = at + along * ((2 * u - 1) * wide) + out * (0.1 + 0.6 * puff) + V3{0, 0, -0.7 * fall(u)};
        b.tube({p, p + out * 0.05 + V3{0, 0, -0.5 * l}, p + V3{0, 0, -l}}, {thick, thick * 0.8, 0.02}, 3, 0, 0.25, false, 0.6);
    }
}

// Lanterne de papier cerclée, pendue sous `at`.
void lantern(Builder& b, V3 at, double size, bool red, int detail) {
    b.pen = red ? ink(0xff6a36, Mat::Amber, 235) : kLantern;
    b.blob({at.x, at.y, at.z - 1.15 * size}, {size, 0.72 * size, 0.72 * size}, {0, 0, 1}, detail ? 5 : 8, detail ? 3 : 5);
    if (detail) return;
    b.pen = kBeam;
    b.tube({at, {at.x, at.y, at.z - 0.3 * size}}, {0.025, 0.025}, 3);
    for (double z : {-0.22, -2.1}) b.lathe({at.x, at.y, at.z + z * size}, {{0.42 * size, 0}, {0.42 * size, 0.12 * size}, {0.02, 0.16 * size}}, 6);
}

// Épi de faîtage : une vague qui s'enroule.
void curl(Builder& b, V3 at, double dir, double size) {
    b.tube({at, {at.x + dir * 0.7 * size, at.y, at.z + 0.35 * size}, {at.x + dir * 1.05 * size, at.y, at.z + 1.0 * size}, {at.x + dir * 0.75 * size, at.y, at.z + 1.5 * size}, {at.x + dir * 0.35 * size, at.y, at.z + 1.3 * size}},
           {0.24 * size, 0.2 * size, 0.15 * size, 0.1 * size, 0.04 * size}, 5);
}
// Fleuron : une hampe, une bague et une pointe.
void finial(Builder& b, V3 at, double size, int detail) {
    b.pen = kGold;
    b.lathe(at, {{0.16 * size, 0}, {0.1 * size, 0.3 * size}, {0.26 * size, 0.55 * size}, {0.1 * size, 0.8 * size}, {0.05 * size, 1.1 * size}, {0.0, 2.2 * size}}, detail ? 4 : 8);
}

// Fenêtre à petits carreaux, entre deux poteaux.
void lattice(const Pane& f, double x0, double x1, double z0, double z1, int cols, int rows, const Glass& g, int detail, double out = 0) {
    Builder& b = f.b;
    const double lift = out + (detail ? 0.5 : 0.05);
    const uint32_t a = uint32_t(b.m.mat.size());
    b.pen = g.low; b.vertex(f.at(x0, z0, lift), f.n, x0, z0); b.vertex(f.at(x1, z0, lift), f.n, x1, z0);
    b.pen = g.high; b.vertex(f.at(x1, z1, lift), f.n, x1, z1); b.vertex(f.at(x0, z1, lift), f.n, x0, z1);
    b.tri(a, a + 1, a + 2); b.tri(a, a + 2, a + 3);
    if (detail) return;
    b.pen = kBeam;
    const double t = 0.05;
    // Les petits bois restent de simples lattes : à deux mètres comme à vingt, on ne voit pas leur tranche.
    for (int i = 1; i < cols; ++i) { const double x = mix(x0, x1, double(i) / cols); f.rect(x - t, z0, x + t, z1, out + 0.13); }
    for (int i = 1; i < rows; ++i) { const double z = mix(z0, z1, double(i) / rows); f.rect(x0, z - t, x1, z + t, out + 0.12); }
    f.band(x0 - 0.1, x1 + 0.1, z0 - 0.18, z0, out + 0.26); f.band(x0 - 0.1, x1 + 0.1, z1, z1 + 0.16, out + 0.22);
}

// Baie éclairée posée sur un mur plein : de près avec son archivolte, de loin comme une simple tache de lumière.
void lancet(const Pane& f, Pane::Bay q, const Glass& g, const Ink& trim, int detail) {
    f.light(q, detail ? 4 : 8, detail ? 0.5 : 0.05, g.high, g.low);
    if (detail) return;
    f.hood(q, 6, 0.12 + 0.14 * q.half, 0.2, trim, q.half > 0.5);
    f.b.pen = trim;
    f.band(q.x - q.half - 0.3, q.x + q.half + 0.3, q.sill - 0.22, q.sill, 0.32);
    f.b.pen = kBeam;
    if (q.half > 0.5) f.rect(q.x - 0.05, q.sill, q.x + 0.05, Pane::head(q) - 0.05, 0.12);
    for (double z = q.sill + 1.1; z < q.spring + 0.2; z += 1.1) f.rect(q.x - q.half, z - 0.04, q.x + q.half, z + 0.04, 0.11);
}

// ---------------------------------------------------------------------------------------------- halles

// Halle de bois : rez-de-chaussée d'arches, galerie sous un premier toit, étage en retrait sous un second toit relevé.
// Bits de variant : 2 balcon en façade, 4 poteaux descendus jusqu'au rocher, 8 ardoise claire.
void hall(Builder& b, const Piece& p, Rng& r, int detail) {
    const double w = p.sx, d = p.sy, h = p.sz, hx = w / 2, hy = d / 2;
    const bool balcony = p.variant & 2, stilts = p.variant & 4;
    const Ink tile = p.variant & 8 ? shade(ink(kSlate[2], Mat::Tile), 1.12) : slate(r), stone = stone_of(r);
    const double g = clamp(0.34 * h, 4.2, 8), first = 0.62 * h, over = clamp(0.075 * w, 1.4, 3.6);
    b.pen = kPlinth;
    b.block({0, 0, -9}, w + 1.4, d + 1.4, 9.5, 0, 1, 0.12);
    // Rez-de-chaussée : arches de pierre, comptoirs éclairés derrière.
    for (int side = 0; side < 4; ++side) {
        const double l = side & 1 ? w : d, off = side & 1 ? hy : hx;
        const Pane f(b, {off * dcos(side * kFront), off * dsin(side * kFront), 0}, side * kFront);
        const int bays = std::max(1, int(l / 6.4 + 0.5));
        const double step = l / bays, x0 = -l / 2;
        if (detail) { b.pen = stone; f.rect(x0, 0, -x0, g); }
        for (int i = 0; i < bays; ++i) {
            Pane::Bay q{x0 + (i + 0.5) * step, 0.34 * step, 0.5, 0.5 + 0.44 * g, 1, 0.9};
            const Glass glow = glass(r, 0.86);
            if (detail) { q.deep = 0; f.light(q, 4, 0.5, glow.high, glow.low); continue; }
            const bool portal = side == 1 && i == bays / 2;
            if (portal) q.sill = 0.02;
            f.bay(q.x - step / 2, q.x + step / 2, 0, g, q, 9, stone);
            f.light(q, 9, -0.9, glow.high, glow.low);
            f.hood(q, 9, 0.34, 0.16, stone, false);
            if (portal) {
                // Le portail : deux vantaux ouverts sur la lumière, une marche, une lanterne de chaque côté.
                b.pen = kRust;
                for (int k = -1; k <= 1; k += 2) { f.band(q.x + k * q.half - (k > 0 ? 0.42 * q.half : 0), q.x + k * q.half + (k > 0 ? 0 : 0.42 * q.half), 0, q.spring, -0.45, -0.7); lantern(b, {-(q.x + k * (q.half + 0.75)), off + 0.55, 0.62 * g}, 0.34, false, detail); }
                b.pen = kPlinth; f.band(q.x - q.half - 0.7, q.x + q.half + 0.7, -0.5, 0.03, 1.5);
                continue;
            }
            b.pen = kBeam;
            for (int k = -1; k <= 1; ++k) f.band(q.x + k * 0.5 * q.half - 0.06, q.x + k * 0.5 * q.half + 0.06, q.sill, q.spring + 0.8 * q.half * q.point, -0.7, -0.9);
            f.band(q.x - q.half, q.x + q.half, q.spring - 0.1, q.spring + 0.1, -0.66, -0.9);
        }
        if (!detail) { b.pen = kPlinth; f.band(x0 - 0.2, -x0 + 0.2, g - 0.45, g, 0.32); }
        // Étage de bois : poteaux serrés, grandes baies d'ambre.
        b.pen = detail ? kPost : kRust;
        f.rect(x0, g, -x0, first);
        const int posts = std::max(2, int(l / 3.8 + 0.5));
        const double gap = l / posts;
        for (int i = 0; i < posts; ++i) {
            const double a = x0 + i * gap + 0.42, c = a + gap - 0.84;
            lattice(f, a, c, g + 1.0, first - 0.8, std::max(2, int(gap / 0.95)), std::max(2, int((first - g) / 1.1)), glass(r, 0.8), detail);
            if (!detail) { b.pen = kPost; f.band(x0 + i * gap - 0.2, x0 + i * gap + 0.2, g, first, 0.3); }
        }
        if (!detail) { b.pen = kPost; f.band(-x0 - 0.2, -x0 + 0.2, g, first, 0.3); f.band(x0, -x0, first - 0.5, first, 0.36); f.band(x0, -x0, g, g + 0.4, 0.34); }
    }
    // Premier toit : il ceinture la halle et couvre la galerie.
    const double ix = 0.76 * hx, iy = 0.70 * hy, low = clamp(0.16 * h, 1.6, 4.4), lift = clamp(0.055 * w, 0.8, 2.6);
    Roof skirt; skirt.hx = hx; skirt.hy = hy; skirt.over = over; skirt.ix = ix; skirt.iy = iy; skirt.z = first; skirt.rise = low; skirt.lift = lift; skirt.sag = 0.35;
    roof_mesh(b, skirt, detail ? 4 : 12, detail ? 1 : 4, tile, kBeam, detail ? 0.5 : 0.32, detail ? nullptr : &kLead);
    // Étage en retrait.
    const double base = first + low;
    for (int side = 0; side < 4; ++side) {
        const double l = 2 * (side & 1 ? ix : iy), off = side & 1 ? iy : ix;
        const Pane f(b, {off * dcos(side * kFront), off * dsin(side * kFront), 0}, side * kFront);
        b.pen = detail ? kPost : kRust;
        f.rect(-l / 2, base - 1.2, l / 2, h);
        const int posts = std::max(2, int(l / 3.4 + 0.5));
        const double gap = l / posts;
        for (int i = 0; i < posts; ++i) {
            const double a = -l / 2 + i * gap + 0.36, c = a + gap - 0.72;
            lattice(f, a, c, base + 0.45, h - 0.65, std::max(2, int(gap / 0.9)), std::max(1, int((h - base) / 1.1)), glass(r, 0.88), detail);
            if (!detail) { b.pen = kPost; f.band(-l / 2 + i * gap - 0.17, -l / 2 + i * gap + 0.17, base - 0.4, h, 0.26); }
        }
        if (!detail) { b.pen = kPost; f.band(l / 2 - 0.17, l / 2 + 0.17, base - 0.4, h, 0.26); }
    }
    // Second toit : plus haut, plus creusé, coins franchement relevés.
    Roof top; top.hx = ix; top.hy = iy; top.over = over * 1.2; top.ix = 0.62 * ix; top.iy = 0; top.z = h; top.rise = 0.92 * iy + 1.6; top.lift = lift * 1.25; top.sag = 0.55;
    roof_mesh(b, top, detail ? 6 : 14, detail ? 2 : 6, tile, kBeam, detail ? 0.6 : 0.36, detail ? nullptr : &kLead, 0.24);
    b.pen = kGold;
    if (!detail) for (int s = -1; s <= 1; s += 2) curl(b, {s * top.ix, 0, h + top.rise + 0.2}, s, clamp(0.03 * w, 0.8, 1.8));
    // Balcon en encorbellement, sur ses poteaux.
    if (balcony) {
        const double out = clamp(0.055 * w, 2.2, 3.8), z = g + 0.1, foot = stilts ? -34 : 0, wide = 0.94 * w;
        const int legs = std::max(3, int(wide / 7.5));
        b.pen = kDeck; b.block({0, hy + out / 2, z - 0.3}, wide, out, 0.3);
        for (int i = 0; i <= legs; ++i) {
            const double x = -wide / 2 + wide * i / legs;
            b.pen = kPost;
            b.tube({{x, hy + out - 0.3, foot}, {x, hy + out - 0.3, z - 0.2}}, {stilts ? 0.5 : 0.26, stilts ? 0.34 : 0.22}, detail ? 4 : 6);
            if (detail) continue;
            b.tube({{x, hy + 0.1, z - 2.4}, {x, hy + out - 0.4, z - 0.35}}, {0.13, 0.13}, 4);
            b.block({x, hy + out - 0.12, z}, 0.2, 0.2, 1.2);
            if (i < legs) lantern(b, {x + 0.5 * wide / legs, hy + out + 0.5, first - 0.6}, 0.42, i & 1, detail);
        }
        b.pen = kRust;
        b.block({0, hy + out - 0.12, z + 1.05}, wide, 0.16, 0.14);
        if (!detail) { const Pane rail(b, {0, hy + out - 0.12, z}, kFront), back(b, {0, hy + out - 0.12, z}, -kFront); for (double x = -wide / 2 + 0.6; x < wide / 2; x += 0.6) { rail.rect(x - 0.05, 0, x + 0.05, 1.05, 0.03); back.rect(-x - 0.05, 0, -x + 0.05, 1.05, 0.03); } }
        if (detail) for (int i = 0; i < legs; i += 2) lantern(b, {-wide / 2 + wide * (i + 0.5) / legs, hy + out + 0.5, first - 0.4}, 0.75, i & 2, detail);
    }
}

// ---------------------------------------------------------------------------------------------- maisons

// Maison de ville : pierre claire, étages marqués, toit d'ardoise raide, lucarnes, parfois une tourelle.
// variant >> 1 : 0 croupe, 1 pavillon, 2 brisis, 3 tourelle ; bit 8 étage à pans de bois.
void townhouse(Builder& b, const Piece& p, Rng& r, int detail) {
    const double w = p.sx, d = p.sy, h = p.sz, hx = w / 2, hy = d / 2;
    const int style = (p.variant >> 1) & 3;
    const bool timber = p.variant & 8;
    const Ink stone = stone_of(r), tile = slate(r), trim = shade(stone, 1.1);
    const int floors = std::max(1, int(h / 3.7 + 0.5));
    const double rise = h / floors;
    b.pen = kPlinth;
    b.block({0, 0, -7}, w + 0.5, d + 0.5, 7.7, 0, 1, 0.1);
    const double door = r.chance(0.5) ? -0.25 * w : 0.25 * w;
    for (int side = 0; side < 4; ++side) {
        const double l = side & 1 ? w : d, off = side & 1 ? hy : hx;
        const Pane f(b, {off * dcos(side * kFront), off * dsin(side * kFront), 0}, side * kFront);
        const double cut = timber ? h - rise : h;
        b.pen = stone; f.rect(-l / 2, 0, l / 2, cut);
        if (timber) { b.pen = kLime; f.rect(-l / 2, cut, l / 2, h); }
        const int bays = std::max(1, int(l / 3.1 + 0.3));
        for (int e = 0; e < floors; ++e) {
            for (int i = 0; i < bays; ++i) {
                const double x = (-0.5 + (i + 0.5) / bays) * l * 0.94;
                const Glass g = glass(r, side == 1 ? 0.8 : 0.66);
                if (side == 1 && e == 0 && dabs(x - door) < 1.6) continue;
                Pane::Bay q; q.x = x; q.half = 0.56; q.sill = e * rise + 1.05; q.spring = q.sill + 1.45; q.point = e == floors - 1 ? 1 : 0.55; q.deep = 0;
                lancet(f, q, g, trim, detail);
            }
            if (!detail && e) { b.pen = trim; f.band(-l / 2 - 0.1, l / 2 + 0.1, e * rise - 0.12, e * rise + 0.12, 0.16); }
        }
        if (timber && !detail) {
            b.pen = kPost;
            for (int i = 0; i <= bays; ++i) { const double x = (-0.5 + double(i) / bays) * l * 0.98; f.band(x - 0.12, x + 0.12, cut, h, 0.12); }
            f.band(-l / 2, l / 2, cut - 0.16, cut + 0.14, 0.24);
        }
        b.pen = trim;
        if (!detail) f.band(-l / 2 - 0.25, l / 2 + 0.25, h - 0.42, h, 0.32);
    }
    // Porte cintrée, marche et lanterne.
    const Pane face(b, {0, hy, 0}, kFront);
    Pane::Bay q; q.x = -door; q.half = 0.8; q.sill = 0; q.spring = 2.1; q.deep = 0;
    if (!detail) {
        face.light(q, 8, 0.05, kBeam, kBeam); face.hood(q, 8, 0.3, 0.26, trim);
        b.pen = kPlinth; face.band(-door - 1.3, -door + 1.3, -0.4, 0.02, 0.9);
        lantern(b, {door + 1.5, hy + 0.7, 3.4}, 0.3, false, detail);
        b.pen = kIron; b.tube({{door + 1.5, hy, 3.3}, {door + 1.5, hy + 0.7, 3.42}}, {0.05, 0.04}, 4);
    } else lantern(b, {door + 1.5, hy + 0.8, 3.6}, 0.6, false, detail);
    // Toit.
    const double small = dmin(hx, hy);
    Roof top; top.hx = hx; top.hy = hy; top.over = 0.6; top.z = h; top.sag = 0.22; top.lift = 0.22;
    double peak = h;
    if (style == 2) {
        // Brisis : un versant presque droit, puis un terrasson.
        top.ix = hx - 0.9; top.iy = hy - 0.9; top.rise = 1.05 * small + 0.8; top.sag = 0.1;
        roof_mesh(b, top, detail ? 2 : 4, detail ? 1 : 2, tile, kBeam, 0.25, detail ? nullptr : &kLead, 0.12);
        Roof cap; cap.hx = top.ix; cap.hy = top.iy; cap.over = 0; cap.z = h + top.rise; cap.rise = 0.45 * small; cap.ix = dmax(0, hx - hy); cap.sag = 0;
        roof_mesh(b, cap, 2, 1, shade(tile, 1.1), kBeam, 0.1, detail ? nullptr : &kLead, 0.1);
        peak = cap.z + cap.rise;
    } else {
        top.ix = style == 1 ? 0 : dmax(0, hx - 0.72 * hy); top.iy = 0; top.rise = (style == 1 ? 2.3 : 1.55) * small + 0.6;
        roof_mesh(b, top, detail ? 2 : 6, detail ? 2 : 4, tile, kBeam, 0.25, detail ? nullptr : &kLead, 0.12);
        peak = h + top.rise;
    }
    if (style == 1) finial(b, {0, 0, peak - 0.2}, 0.8, detail);
    // Lucarnes en façade et à l'arrière.
    const int dormers = std::max(1, int(w / 4.6));
    for (int s = -1; s <= 1; s += 2) for (int i = 0; i < dormers && style != 1; ++i) {
        const double x = (-0.5 + (i + 0.5) / dormers) * w * 0.8, z = h + (style == 2 ? 0.7 : 0.35), y = s * (hy - (style == 2 ? 0.05 : 0.5));
        const Glass g = glass(r, 0.7);
        b.pen = trim; b.block({x, y - s * 0.9, z}, 1.5, 2.4, 1.7);
        const Pane f(b, {x, y + s * 0.3, z}, s * kFront);
        Pane::Bay o; o.x = 0; o.half = 0.42; o.sill = 0.3; o.spring = 1.1; o.deep = 0;
        lancet(f, o, g, trim, detail);
        Roof hat; hat.hx = 0.85; hat.hy = 1.3; hat.over = 0.2; hat.z = 0; hat.rise = 1.25; hat.ix = 0.02; hat.iy = 1.3; hat.sag = 0;
        const V3 o0 = b.o; b.o = b.out({x, y - s * 0.9, z + 1.7});
        roof_mesh(b, hat, 1, 1, tile, kBeam, 0.12, nullptr);
        b.o = o0;
    }
    // Souches de cheminée, avec leur mitre.
    for (int i = 0; i < (detail ? 1 : 2); ++i) {
        const double x = (i ? -0.32 : 0.34) * w, y = (i ? 0.2 : -0.22) * d, z = h + 0.2 * (peak - h), tip = style == 1 ? mix(h, peak, 0.66) : peak + 0.7;
        b.pen = shade(stone, 0.86); b.block({x, y, z}, 1.15, 0.8, tip - z, 0, 0.94, 0.06);
        if (!detail) { b.pen = kLead; for (int k = -1; k <= 1; k += 2) b.lathe({x + k * 0.26, y, tip - 0.05}, {{0.16, 0}, {0.13, 0.5}, {0.2, 0.56}, {0.02, 0.7}}, 6); }
    }
    if (style == 3) {
        // Tourelle d'angle à poivrière.
        const double t = clamp(0.2 * w, 1.2, 2.4), x = -hx + 0.3 * t, y = hy - 0.3 * t, tall = h + 0.55 * rise;
        const int sides = detail ? 7 : 14;
        b.pen = stone; b.lathe({x, y, 0}, {{0.3 * t, rise - 1.6}, {t, rise + 0.2}, {t, tall}, {t + 0.3, tall + 0.15}, {t + 0.3, tall + 0.45}}, sides);
        for (int e = 1; e <= floors; ++e) for (int k = 0; k < 2; ++k) {
            const double a = kPi * (k ? 0.5 : 1);
            const Pane f(b, {x + t * dcos(a), y + t * dsin(a), 0}, a);
            Pane::Bay o; o.x = 0; o.half = 0.34; o.sill = e * rise + 0.9; o.spring = o.sill + 1.2; o.deep = 0;
            const Glass g = glass(r, 0.8);
            f.light(o, 4, detail ? 0.5 : 0.12, g.high, g.low);
        }
        b.pen = tile; b.lathe({x, y, tall + 0.4}, {{t + 0.75, 0}, {0.62 * t, 1.5 * t}, {0.25 * t, 2.9 * t}, {0.02, 4.2 * t}}, sides);
        finial(b, {x, y, tall + 0.3 + 4.1 * t}, 0.7, detail);
    }
}

// ---------------------------------------------------------------------------------------------- tours et palais

// Flèche carrée ou octogonale, creusée au pied, posée en z.
void steeple(Builder& b, V3 at, double half, double tall, const Ink& tile, int sides, int detail) {
    b.pen = tile;
    const double k = sides == 4 ? 1.4142135623730951 : 1.08;
    b.lathe(at, {{half * k * 1.18, 0}, {half * k * 0.80, 0.14 * tall}, {half * k * 0.46, 0.42 * tall}, {half * k * 0.20, 0.72 * tall}, {0.02, tall}}, sides, kPi / 4, kPi / 4 + kTau);
    finial(b, {at.x, at.y, at.z + tall - 0.35}, 0.16 * half + 0.5, detail);
}

// Tour en trois étages, retraites moulurées, chambre des cloches, pinacles d'angle et flèche d'ardoise.
void spire(Builder& b, const Piece& p, Rng& r, int detail) {
    const double w = p.sx, h = p.sz;
    const Ink stone = stone_of(r), tile = slate(r), trim = shade(stone, 1.1);
    const double cut[4] = {0, 0.44 * h, 0.76 * h, h}, wide[3] = {w, 0.88 * w, 0.78 * w};
    b.pen = kPlinth; b.block({0, 0, -9}, w + 1.2, w + 1.2, 10.4, 0, 1, 0.15);
    for (int k = 0; k < 3; ++k) {
        const double half = wide[k] / 2, z0 = cut[k], z1 = cut[k + 1], pier = 0.17 * wide[k];
        for (int side = 0; side < 4; ++side) {
            const Pane f(b, {half * dcos(side * kFront), half * dsin(side * kFront), 0}, side * kFront);
            Pane::Bay q; q.x = 0;
            if (k == 2) {
                // Chambre des cloches : une grande ouverture par face, le fond luit.
                q.half = 0.27 * wide[k]; q.sill = z0 + 0.14 * (z1 - z0); q.spring = z1 - 0.12 * (z1 - z0) - q.half; q.deep = 0.9;
                const Ink dim = ink(0x8a4f22, Mat::Amber, 120), low = ink(0xffb85a, Mat::Amber, 190);
                if (detail) { b.pen = stone; f.rect(-half, z0, half, z1); f.light(q, 4, 0.55, dim, low); }
                else {
                    f.bay(-half, half, z0, z1, q, 10, stone); f.light(q, 10, -0.9, dim, low); f.hood(q, 10, 0.35, 0.2, trim);
                    b.pen = kBeam; for (double z = q.sill + 0.5; z < q.spring; z += 0.62) f.band(q.x - q.half, q.x + q.half, z, z + 0.12, -0.25, -0.8);
                }
            } else {
                b.pen = stone; f.rect(-half, z0, half, z1);
                const int rows = k == 0 ? 2 : 1, cols = wide[k] > 9 ? 2 : 1;
                for (int j = 0; j < rows; ++j) for (int i = 0; i < cols; ++i) {
                    q.half = clamp(0.085 * wide[k], 0.5, 1.0); q.x = cols == 1 ? 0 : (i ? 1 : -1) * 0.17 * wide[k];
                    q.sill = mix(z0, z1, (j + 0.24) / rows); q.spring = mix(z0, z1, (j + 0.66) / rows); q.point = 1.6; q.deep = 0;
                    lancet(f, q, glass(r, 0.7), trim, detail);
                }
            }
            b.pen = trim;
            if (!detail) { f.band(-half - 0.12, -half + pier, z0, z1 - 0.5, 0.26); f.band(half - pier, half + 0.12, z0, z1 - 0.5, 0.26); f.band(-half + pier, half - pier, z1 - 1.7, z1 - 0.9, 0.2); }
            f.band(-half - 0.45, half + 0.45, z1 - 0.55, z1, 0.5);
        }
        if (k == 0 && !detail) { b.pen = kPlinth; b.block({0, 0, 0}, w + 0.8, w + 0.8, 1.6, 0, 0.98, 0.1); }
        b.pen = trim; const double t = half + 0.46; b.quad({-t, -t, z1}, {t, -t, z1}, {t, t, z1}, {-t, t, z1});
    }
    const double top = wide[2] / 2;
    for (int k = 0; k < 4; ++k) {
        const double x = (k & 1 ? 1 : -1) * (top + 0.05), y = (k & 2 ? 1 : -1) * (top + 0.05), s = 0.15 * wide[2];
        b.pen = trim; b.block({x, y, h}, s, s, 2.2 * s, 0, 0.92, 0);
        b.pen = tile; b.lathe({x, y, h + 2.2 * s}, {{0.85 * s, 0}, {0.35 * s, 1.5 * s}, {0.02, 3.4 * s}}, 4, kPi / 4, kPi / 4 + kTau);
        if (!detail) finial(b, {x, y, h + 5.4 * s}, 0.35, detail);
    }
    const double tall = clamp(2.3 * wide[2], 8, 30);
    steeple(b, {0, 0, h}, top * 0.92, tall, tile, p.variant & 2 ? 8 : 4, detail);
    if (p.variant & 8) {
        // Une oriflamme rouge à la pointe de la flèche.
        const double l = 0.95 * wide[2] + 2, high = 0.16 * l + 0.4, foot = h + tall + 0.4, phase = r.u() * kTau;
        b.pen = kIron; b.tube({{0, 0, foot - 0.8}, {0, 0, foot + high + 1.2}}, {0.09, 0.05}, 4);
        b.pen = shade(ink(kDye[(p.variant >> 4) & 1], Mat::Cloth), r.range(0.95, 1.1));
        auto at = [&](double u, double v) {
            const double fork = v < 0.5 ? 1 - v : v, x = u * l * (0.72 + 0.56 * (fork - 0.5));
            return V3{x, 0.08 * l * u * dsin(phase + 5 * u), foot + 0.5 + high / 2 + (2 * v - 1) * 0.5 * high * (1 - 0.5 * u) + 0.05 * l * u * dsin(phase + 1.3 + 4 * u) - 0.05 * l * u * u};
        };
        const int n = detail ? 3 : 10, m = detail ? 1 : 4;
        sheet(b, n, m, at, 0); sheet(b, n, m, [&](double u, double v) { return at(u, 1 - v); }, 0);
    }
}

// Palais : arcade ouverte, étage noble aux hautes baies, corniche, grand comble d'ardoise, tourelles d'angle.
void palace(Builder& b, const Piece& p, Rng& r, int detail) {
    const double w = p.sx, d = p.sy, h = p.sz, hx = w / 2, hy = d / 2;
    const Ink stone = stone_of(r), tile = slate(r), trim = shade(stone, 1.1);
    const double g = 0.34 * h, noble = 0.80 * h;
    b.pen = kPlinth; b.block({0, 0, -10}, w + 1.6, d + 1.6, 10.6, 0, 1, 0.15);
    for (int side = 0; side < 4; ++side) {
        const double l = side & 1 ? w : d, off = side & 1 ? hy : hx;
        const Pane f(b, {off * dcos(side * kFront), off * dsin(side * kFront), 0}, side * kFront);
        const int bays = std::max(2, int(l / 5.6 + 0.4));
        const double step = l / bays;
        if (detail) { b.pen = stone; f.rect(-l / 2, 0, l / 2, h); }
        else { b.pen = stone; f.rect(-l / 2, g, l / 2, h); }
        for (int i = 0; i < bays; ++i) {
            const double x = -l / 2 + (i + 0.5) * step;
            Pane::Bay q; q.x = x; q.half = 0.33 * step; q.sill = 0; q.spring = g - 0.9 - q.half; q.deep = 1.6;
            const Glass low = glass(r, 0.9), high = glass(r, 0.84), attic = glass(r, 0.6);
            if (detail) f.light(q, 4, 0.5, low.high, low.low);
            else { f.bay(x - step / 2, x + step / 2, 0, g, q, 10, stone); f.light(q, 10, -1.6, low.high, low.low); f.hood(q, 10, 0.32, 0.18, trim); }
            q.half = 0.2 * step; q.sill = g + 1.1; q.spring = noble - 1.0 - 1.5 * q.half; q.point = 1.5; q.deep = 0;
            lancet(f, q, high, trim, detail);
            q.half = 0.12 * step; q.sill = noble + 0.5; q.spring = h - 1.1 - q.half; q.point = 1;
            if (q.spring > q.sill + 0.4) lancet(f, q, attic, trim, detail);
            // Contrefort entre deux travées.
            b.pen = trim;
            if (!detail) { f.band(x - step / 2 - 0.4, x - step / 2 + 0.4, 0, noble, 0.7); f.band(x - step / 2 - 0.3, x - step / 2 + 0.3, noble, h, 0.4); }
        }
        b.pen = trim;
        if (!detail) { f.band(l / 2 - 0.4, l / 2 + 0.4, 0, noble, 0.7); f.band(-l / 2, l / 2, g - 0.4, g + 0.1, 0.5); f.band(-l / 2, l / 2, noble - 0.3, noble + 0.1, 0.45); }
        f.band(-l / 2 - 0.6, l / 2 + 0.6, h - 0.8, h, 0.8);
        if (!detail) for (int i = 0; i <= bays * 3; ++i) { const double x = -l / 2 + l * i / (bays * 3); b.pen = trim; f.band(x - 0.28, x + 0.28, h, h + 1.0, 0.75, 0.35); }
    }
    Roof top; top.hx = hx; top.hy = hy; top.over = 0.2; top.z = h; top.ix = dmax(0.5, hx - 0.62 * hy); top.iy = 0; top.rise = 1.7 * hy; top.sag = 0.16;
    roof_mesh(b, top, detail ? 2 : 6, detail ? 2 : 6, tile, kBeam, 0.3, detail ? nullptr : &kLead, 0.2);
    for (int s = -1; s <= 1; s += 2) finial(b, {s * top.ix, 0, h + top.rise - 0.3}, 1.1, detail);
    // Deux rangs de lucarnes de pierre.
    const int dormers = std::max(2, int(w / 7));
    for (int s = -1; s <= 1; s += 2) for (int i = 0; i < dormers; ++i) {
        const double x = (-0.5 + (i + 0.5) / dormers) * w * 0.78, y = s * (hy - 0.9);
        b.pen = trim; b.block({x, y - s * 1.2, h}, 2.0, 3.0, 3.0);
        const Pane f(b, {x, y + s * 0.3, h}, s * kFront);
        Pane::Bay q; q.x = 0; q.half = 0.55; q.sill = 0.6; q.spring = 1.9; q.deep = 0;
        lancet(f, q, glass(r, 0.8), trim, detail);
        b.pen = tile; b.lathe({x, y - s * 0.4, h + 3.0}, {{1.55, 0}, {0.6, 1.5}, {0.02, 3.4}}, 4, kPi / 4, kPi / 4 + kTau);
    }
    // Tourelles : elles naissent en encorbellement et dépassent le comble.
    const double t = clamp(0.085 * w, 1.8, 3.4), tall = h + 0.42 * h;
    const int sides = detail ? 8 : 16;
    for (int k = 0; k < 4; ++k) {
        if ((p.variant & 2) && k < 2) continue;  // façade arrière nue
        const double x = (k & 1 ? 1 : -1) * hx, y = (k & 2 ? 1 : -1) * hy;
        b.pen = stone; b.lathe({x, y, 0}, {{t * 1.15, -4}, {t * 1.1, 1.2}, {t, 1.6}, {t, tall}, {t + 0.5, tall + 0.3}, {t + 0.5, tall + 1.2}, {t, tall + 1.2}}, sides);
        for (int e = 0; e < 4; ++e) for (int q = 0; q < 3; ++q) {
            const double a = datan2(y, x) + (q - 1) * 0.95, z = 0.12 * h + e * tall * 0.24;
            const Pane f(b, {x + t * dcos(a), y + t * dsin(a), 0}, a);
            Pane::Bay o; o.x = 0; o.half = 0.4; o.sill = z; o.spring = z + 1.6; o.deep = 0;
            const Glass g = glass(r, 0.72);
            f.light(o, 4, detail ? 0.5 : 0.14, g.high, g.low);
        }
        b.pen = tile; b.lathe({x, y, tall + 1.1}, {{t + 0.9, 0}, {0.66 * t, 1.6 * t}, {0.28 * t, 3.4 * t}, {0.02, 5.4 * t}}, sides);
        finial(b, {x, y, tall + 1.0 + 5.3 * t}, 0.9, detail);
    }
}

// La Grande Cloche. Quatre jambes portent un socle ajouré ; au-dessus, un tabernacle ouvert, sa cloche d'or, une coupole
// nervurée et un long fleuron. On passe dessous : trois cordes descendent jusqu'au dallage.
void belfry(Builder& b, const Piece& p, Rng& r, int detail) {
    const double w = p.sx, h = p.sz, half = w / 2;
    const Ink stone = kWarm[2], trim = shade(stone, 1.08), dark = shade(stone, 0.88);
    const double z1 = 0.27 * h, z2 = 0.36 * h, z3 = 0.62 * h, z4 = 0.68 * h, dome = 0.17 * h;
    const double leg = 0.26 * w;
    // Étage 1 : quatre jambes, quatre grandes arches ouvertes.
    for (int side = 0; side < 4; ++side) {
        const Pane f(b, {half * dcos(side * kFront), half * dsin(side * kFront), 0}, side * kFront);
        Pane::Bay q; q.x = 0; q.half = half - leg; q.sill = -0.2; q.spring = z1 - 0.10 * z1 - q.half; q.deep = leg;
        if (q.spring < 0.2 * z1) { q.point = (z1 * 0.7) / q.half; q.spring = 0.2 * z1; }
        f.bay(-half, half, -6, z1, q, detail ? 8 : 22, stone);
        f.hood(q, detail ? 8 : 22, 0.028 * w, 0.4, trim);
        // Le mur intérieur de l'arche, vu quand on lève la tête.
        const Pane in(b, {(half - leg) * dcos(side * kFront), (half - leg) * dsin(side * kFront), 0}, side * kFront + kPi);
        Pane::Bay back = q; back.deep = 0;
        in.bay(-(half - leg) - 0.05, half - leg + 0.05, -0.2, z1, back, detail ? 6 : 16, dark);
        // Chaque jambe : soubassement, niche éclairée, deux bandeaux.
        for (int s = -1; s <= 1; s += 2) {
            const double x = s * (half - leg / 2);
            Pane::Bay niche; niche.x = x; niche.half = 0.19 * leg; niche.sill = 0.16 * z1; niche.spring = 0.46 * z1; niche.point = 1.2; niche.deep = 0;
            const Glass g{kCandle, ink(0xe08a35, Mat::Amber, 170)};
            lancet(f, niche, g, trim, detail);
            niche.sill = 0.62 * z1; niche.spring = 0.76 * z1;
            lancet(f, niche, g, trim, detail);
            b.pen = kPlinth; f.band(x - leg / 2 - 0.5, x + leg / 2 + (s > 0 ? 0.5 : 0), -6, 0.06 * z1, 0.9);
            b.pen = trim; f.band(x - leg / 2, x + leg / 2, 0.54 * z1, 0.57 * z1, 0.5);
        }
        b.pen = trim; f.band(-half - 1, half + 1, z1 - 0.045 * h * 0.4, z1, 1.0);
    }
    b.pen = dark; b.quad({-half, half, z1 - 0.6}, {half, half, z1 - 0.6}, {half, -half, z1 - 0.6}, {-half, -half, z1 - 0.6});
    b.pen = kPave; b.quad({-half - 1, -half - 1, z1}, {half + 1, -half - 1, z1}, {half + 1, half + 1, z1}, {-half - 1, half + 1, z1});
    // Balustrade et urnes sur la terrasse.
    for (int side = 0; side < 4; ++side) {
        const Pane f(b, {half * dcos(side * kFront), half * dsin(side * kFront), z1}, side * kFront);
        b.pen = trim; f.band(-half, half, 1.3, 1.7, 0.7, 0.1); f.band(-half, half, 0, 0.3, 0.75, 0.05);
        const int n = detail ? 9 : int(w / 1.1);
        for (int i = 0; i <= n; ++i) { const double x = -half + w * i / n, t = detail ? 0.5 : 0.2; f.band(x - t, x + t, 0.3, 1.3, 0.55, 0.2); }
    }
    // Étage 2 : attique en retrait, arcature aveugle dont le fond luit.
    const double a2 = 0.40 * w, a3 = 0.335 * w;
    for (int side = 0; side < 4; ++side) {
        const Pane f(b, {a2 * dcos(side * kFront), a2 * dsin(side * kFront), 0}, side * kFront);
        b.pen = stone; f.rect(-a2, z1, a2, z2);
        const int bays = 7;
        for (int i = 0; i < bays; ++i) {
            Pane::Bay q; q.x = (-1 + 2 * (i + 0.5) / bays) * a2 * 0.92; q.half = 0.3 * 2 * a2 / bays; q.sill = z1 + 0.16 * (z2 - z1); q.spring = z1 + 0.6 * (z2 - z1); q.deep = 0;
            const Glass g = glass(r, 0.95);
            lancet(f, q, g, trim, detail);
        }
        b.pen = trim; f.band(-a2 - 0.8, a2 + 0.8, z2 - 1.1, z2, 0.9);
    }
    b.pen = kPave; b.quad({-a2 - 0.8, -a2 - 0.8, z2}, {a2 + 0.8, -a2 - 0.8, z2}, {a2 + 0.8, a2 + 0.8, z2}, {-a2 - 0.8, a2 + 0.8, z2});
    // Étage 3 : le tabernacle. À chaque angle, une pile et ses colonnes ; sur chaque face, un grand arc.
    const double pile = 0.24 * a3 * 2 * 0.5, span = a3 - 2 * pile;
    for (int side = 0; side < 4; ++side) {
        const Pane f(b, {a3 * dcos(side * kFront), a3 * dsin(side * kFront), 0}, side * kFront);
        Pane::Bay q; q.x = 0; q.half = span; q.sill = z2; q.spring = z3 - 0.06 * (z3 - z2) - span; q.deep = 2 * pile;
        if (q.spring < z2 + 0.35 * (z3 - z2)) { q.spring = z2 + 0.35 * (z3 - z2); q.point = (z3 - 0.06 * (z3 - z2) - q.spring) / q.half; }
        f.bay(-a3, a3, z2, z3, q, detail ? 8 : 20, stone);
        f.hood(q, detail ? 8 : 20, 0.12 * span, 0.45, trim);
        const Pane in(b, {(a3 - 2 * pile) * dcos(side * kFront), (a3 - 2 * pile) * dsin(side * kFront), 0}, side * kFront + kPi);
        Pane::Bay back = q; back.deep = 0;
        in.bay(-span - 0.05, span + 0.05, z2, z3, back, detail ? 6 : 14, ink(0xe0b878, Mat::Stone, 40));
        for (int s = -1; s <= 1; s += 2) for (int k = 0; k < (detail ? 1 : 2); ++k) {
            // Colonnes adossées, bagues et chapiteaux.
            const double x = s * (a3 - pile * (k ? 1.55 : 0.45)), rad = 0.2 * pile;
            const V3 foot = f.at(x, z2, rad * 1.1);
            b.pen = trim;
            b.lathe(foot, {{1.5 * rad, 0}, {1.5 * rad, 0.03 * h * 0.4}, {rad, 0.03 * h * 0.6}, {0.9 * rad, 0.78 * (z3 - z2)}, {1.4 * rad, 0.83 * (z3 - z2)}, {1.5 * rad, 0.87 * (z3 - z2)}}, detail ? 6 : 12);
        }
        b.pen = trim;
        f.band(-a3 - 0.9, a3 + 0.9, z3 - 0.6, z3, 1.0); f.band(-a3 - 0.3, a3 + 0.3, z3, z4 - 1.4, 0.4); f.band(-a3 - 1.3, a3 + 1.3, z4 - 1.4, z4, 1.6);
        if (!detail) { const int teeth = 17; for (int i = 0; i < teeth; ++i) { const double x = -a3 + 2 * a3 * (i + 0.5) / teeth; f.band(x - 0.35, x + 0.35, z4 - 2.2, z4 - 1.4, 1.1); } }
    }
    b.pen = dark; b.quad({-a3, a3, z3 - 0.4}, {a3, a3, z3 - 0.4}, {a3, -a3, z3 - 0.4}, {-a3, -a3, z3 - 0.4});
    b.pen = trim; { const double t = a3 + 1.4; b.quad({-t, -t, z4}, {t, -t, z4}, {t, t, z4}, {-t, t, z4}); }
    for (int k = 0; k < 4; ++k) {
        const double x = (k & 1 ? 1 : -1) * a3, y = (k & 2 ? 1 : -1) * a3, s = 0.045 * h * 0.5;
        b.pen = trim;
        b.lathe({x, y, z4}, {{1.0 * s, 0}, {1.0 * s, 0.6 * s}, {0.4 * s, 0.9 * s}, {0.95 * s, 1.9 * s}, {0.8 * s, 2.6 * s}, {0.3 * s, 3.0 * s}, {0.45 * s, 3.3 * s}, {0.02, 4.4 * s}}, detail ? 6 : 12);
    }
    // Coupole : tambour, nervures d'or, lanternon, fleuron.
    const double R = 0.93 * a3, drum = 0.03 * h;
    const int sides = detail ? 16 : 32;
    b.pen = stone; b.lathe({0, 0, z4}, {{R * 1.04, 0}, {R * 1.04, drum}, {R, drum + 0.5}}, sides);
    std::vector<V2> bowl;
    for (int i = 0; i <= (detail ? 6 : 12); ++i) { const double a = (kPi / 2) * i / (detail ? 6 : 12); bowl.push_back({dmax(0.13 * R, R * dcos(a) * 0.99), drum + 0.4 + dome * dsin(a)}); }
    b.pen = ink(0x6f7f86, Mat::Copper); b.lathe({0, 0, z4}, bowl, sides);
    b.pen = kGold;
    const int ribs = detail ? 8 : 16;
    for (int k = 0; k < ribs; ++k) {
        std::vector<V3> line; std::vector<double> rad;
        for (auto& q : bowl) { const double a = kTau * (k + 0.5) / ribs; line.push_back({(q.x + 0.12) * dcos(a), (q.x + 0.12) * dsin(a), z4 + q.y + 0.05}); rad.push_back(detail ? 0.42 : 0.3); }
        b.tube(line, rad, 4);
    }
    const double crown = z4 + drum + 0.4 + dome, s = 0.15 * R;
    b.pen = trim; b.lathe({0, 0, crown - 0.4}, {{1.3 * s, 0}, {1.2 * s, 0.6 * s}, {0.85 * s, 0.8 * s}, {0.8 * s, 2.6 * s}, {1.2 * s, 2.8 * s}, {1.2 * s, 3.2 * s}}, detail ? 8 : 16);
    b.pen = kGold; b.lathe({0, 0, crown - 0.4 + 3.2 * s}, {{1.0 * s, 0}, {0.75 * s, 1.2 * s}, {0.25 * s, 1.9 * s}, {0.42 * s, 2.3 * s}, {0.2 * s, 2.8 * s}, {0.1 * s, 0.4 * (h - crown)}, {0.0, dmax(6 * s, h - crown - 2 * s)}}, detail ? 6 : 12);
    // La cloche : or patiné, une lueur propre. Son joug, son battant, ses trois cordes.
    const double B = 0.60 * span, bz = z2 + 0.30 * (z3 - z2), bt = 0.46 * (z3 - z2);
    b.pen = kBell;
    b.lathe({0, 0, bz}, {{0.86 * B, -0.02 * bt}, {1.0 * B, 0}, {0.97 * B, 0.07 * bt}, {0.80 * B, 0.24 * bt}, {0.66 * B, 0.5 * bt}, {0.58 * B, 0.74 * bt}, {0.42 * B, 0.92 * bt}, {0.12 * B, 1.0 * bt}, {0.12 * B, 1.12 * bt}}, detail ? 14 : 28);
    if (!detail) { b.pen = shade(kBell, 1.12); for (double q : {0.1, 0.3, 0.72}) b.lathe({0, 0, bz + q * bt}, {{B * (0.96 - 0.5 * q), 0}, {B * (1.0 - 0.5 * q), 0.012 * bt}, {B * (0.96 - 0.52 * q), 0.03 * bt}}, 28); }
    b.pen = ink(0x3a2414, Mat::Copper); b.lathe({0, 0, bz}, {{0.001, 0.5 * bt}, {0.8 * B, 0.01 * bt}}, detail ? 10 : 20);
    b.pen = kBeam; b.block({0, 0, bz + 1.08 * bt}, 2 * (a3 - pile), 0.12 * B + 0.8, 0.09 * bt + 0.6);
    b.pen = kIron; b.blob({0, 0, bz - 0.02 * bt}, {0.13 * B, 0.13 * B, 0.16 * B}, {0, 0, 1}, 8, 6);
    b.pen = kRope;
    for (int k = 0; k < 3; ++k) { const double x = (k - 1) * 0.28 * B; b.tube({{x, 0, bz - 0.05 * bt}, {x, 0, z1}, {x * 1.3, 0.3 * (k - 1), 1.2}}, {0.12, 0.12, 0.1}, detail ? 3 : 5); }
}

// ---------------------------------------------------------------------------------------------- remparts, escaliers, garde-corps

// Mur de soutènement et sa terrasse : sx le long du mur, sy la profondeur du dallage, sz la hauteur. Bits : 2 niches
// éclairées, 4 mousse, 8 deux rangs d'arcs.
void rampart(Builder& b, const Piece& p, Rng& r, int detail) {
    const double w = p.sx, d = p.sy, h = p.sz, x0 = -w / 2;
    const bool lit = p.variant & 2, green = p.variant & 4, twice = p.variant & 8, open = p.variant & 16;
    const Ink stone = shade(kWarm[1], r.range(0.86, 1.0)), trim = shade(kWarm[0], r.range(0.96, 1.06));
    b.pen = kPave; b.quad({x0, -d / 2, h}, {-x0, -d / 2, h}, {-x0, d / 2, h}, {x0, d / 2, h});
    b.pen = shade(stone, 0.92);
    b.quad({x0, -d / 2, 0}, {x0, -d / 2, h}, {x0, d / 2, h}, {x0, d / 2, 0});
    b.quad({-x0, d / 2, 0}, {-x0, d / 2, h}, {-x0, -d / 2, h}, {-x0, -d / 2, 0});
    b.quad({x0, -d / 2, h}, {x0, -d / 2, 0}, {-x0, -d / 2, 0}, {-x0, -d / 2, h});
    const Pane f(b, {0, d / 2, 0}, kFront);
    const int orders = twice ? 2 : 1;
    // Plus l'ordre est haut, plus ses baies sont larges : une arcade garde ses proportions sur un mur de 8 m comme de 40 m.
    const int bays = std::max(1, int(w / clamp(0.46 * h / orders, 5.5, 15) + 0.5));
    const double step = w / bays;
    if (detail) { b.pen = stone; f.rect(x0, 0, -x0, h); }
    for (int o = 0; o < orders; ++o) {
        const double z0 = h * o / orders, z1 = h * (o + 1) / orders, tall = z1 - z0;
        for (int i = 0; i < bays; ++i) {
            const double x = x0 + (i + 0.5) * step;
            Pane::Bay q; q.x = x; q.half = dmin(0.31 * step, 0.3 * tall); q.sill = z0 + 0.13 * tall; q.spring = z0 + 0.86 * tall - q.half; q.deep = 1.5 + 0.12 * q.half;
            const bool dark = r.chance(lit ? 0.14 : 0.8);
            const Ink low = dark ? kShade : ink(0xffc460, Mat::Amber, 215), high = dark ? shade(kShade, 0.8) : ink(0xd97a2c, Mat::Amber, 110);
            if (detail) { q.deep = 0; f.light(q, 5, 0.55, high, low); }
            else { f.bay(x - step / 2, x + step / 2, z0, z1, q, 10, stone); f.light(q, 10, -q.deep, high, low); f.hood(q, 10, 0.42 + 0.03 * tall, 0.22, trim); }
            if (!detail && !dark) { b.pen = kCandle; b.blob(f.at(x, q.sill + 0.5, -0.6 * q.deep), {0.5, 0.3, 0.3}, {0, 0, 1}, 6, 4); }
            if (!detail && !dark && q.half > 2.4) {
                // Une grande niche se peuple : balcon de bois à mi-hauteur, colonnettes et lanternes suspendues.
                const double zb = mix(q.sill, q.spring, 0.46), half = q.half - 0.12;
                b.pen = kBeam; f.band(x - half, x + half, zb - 0.35, zb, -0.15, -q.deep);
                b.pen = kPost; f.band(x - half, x + half, zb + 0.95, zb + 1.08, -0.2, -0.34);
                const int posts = std::max(2, int(2 * half / 1.5));
                for (int k = 0; k <= posts; ++k) { const double u = mix(x - half + 0.08, x + half - 0.08, double(k) / posts); f.band(u - 0.05, u + 0.05, zb, zb + 0.95, -0.22, -0.32); }
                for (int s = -1; s <= 1; s += 2) { b.pen = trim; b.lathe(f.at(x + s * 0.52 * q.half, q.sill, -0.45 * q.deep), {{0.34, 0}, {0.34, 0.25}, {0.2, 0.4}, {0.17, zb - 0.75 - q.sill}, {0.34, zb - 0.45 - q.sill}, {0.34, zb - 0.35 - q.sill}}, 7); }
                for (int k = -1; k <= 1; ++k) lantern(b, f.at(x + k * 0.5 * q.half, q.spring + (k ? 0.45 : 0.72) * q.half, -0.4 * q.deep), 0.3 + 0.02 * q.half, k == 0, 0);
            }
            b.pen = trim; if (!detail) { const double fat = 0.4 + 0.006 * tall; f.band(x - step / 2 - fat, x - step / 2 + fat, z0, z1 - 0.5, 0.42); }
        }
        b.pen = trim; f.band(x0, -x0, z1 - 0.6, z1, detail ? 0.6 : 0.5);
        if (!detail) f.band(x0, -x0, z1 - 1.0, z1 - 0.6, 0.28);
    }
    b.pen = kPlinth; if (!detail) f.band(x0, -x0, 0, dmin(2.6, 0.09 * h), 0.55);
    if (!open) { b.pen = trim; b.block({0, d / 2 - 0.05, h}, w, 0.5, 1.1, 0, 1, detail ? 0 : 0.07); }
    if (green) {
        const int tufts = detail ? std::max(1, int(w / 6)) : std::max(2, int(w / 2.6));
        for (int i = 0; i < tufts; ++i) {
            const double x = x0 + w * (i + r.u()) / tufts, size = r.range(0.7, 2.0), drop = r.range(0.8, dmin(9, 0.42 * h));
            if (r.chance(0.28)) continue;
            const bool low = open || r.chance(0.5);
            moss(b, r, {x, d / 2 + (low ? 0.48 : 0.2), low ? h : h + 1.1}, size * (detail ? 1.7 : 1), 0.5 * size, drop, {0, 1, 0}, detail);
        }
    }
}

// Volée d'escalier : monte de sz le long de +x, large de sy. Limons pleins et rampe de pierre.
void steps(Builder& b, const Piece& p, Rng& r, int detail) {
    const double l = p.sx, w = p.sy, h = p.sz;
    const int n = detail ? std::max(3, int(h / 1.6)) : std::max(2, int(h / 0.18 + 0.5));
    const bool wood = p.variant & 2;                              // escalier de quai, en bois
    const Ink stone = shade(wood ? kDeck : kPave, r.range(0.94, 1.06));
    for (int i = 0; i < n; ++i) {
        const double x0 = -l / 2 + l * i / n, x1 = -l / 2 + l * (i + 1) / n, z0 = h * i / n, z1 = h * (i + 1) / n;
        b.pen = shade(stone, i & 1 ? 1.03 : 0.96);
        b.quad({x0, w / 2, z0}, {x0, -w / 2, z0}, {x0, -w / 2, z1}, {x0, w / 2, z1});
        b.quad({x0, -w / 2, z1}, {x1, -w / 2, z1}, {x1, w / 2, z1}, {x0, w / 2, z1});
    }
    for (int s = -1; s <= 1; s += 2) {
        const double y = s * (w / 2 + 0.2), t = 0.22;
        if (wood) {
            const V3 a{-l / 2, y, -0.45}, c{l / 2, y, h - 0.45}, o{0, 0.08, 0}, up{0, 0, 0.5};
            b.pen = kPost;
            b.quad(a - o, c - o, c - o + up, a - o + up); b.quad(c + o, a + o, a + o + up, c + o + up); b.quad(a - o + up, c - o + up, c + o + up, a + o + up);
            const int posts = std::max(2, int(l / 2.6));
            for (int k = 0; k <= posts; ++k) { const double x = -l / 2 + l * k / posts, z = h * k / posts; b.block({x, y, z}, 0.14, 0.14, 1.05); }
            b.tube({{-l / 2, y, 1.02}, {l / 2, y, h + 1.02}}, {0.07, 0.07}, detail ? 3 : 5);
            if (!detail) lantern(b, {l / 2, y, h + 1.5}, 0.26, s > 0, detail);
            continue;
        }
        b.pen = shade(kWarm[1], 0.92);
        const V3 a{-l / 2, y, -3}, c{l / 2, y, -3}, e{l / 2, y, h + 0.9}, g{-l / 2, y, 0.9}, o{0, t, 0};
        b.quad(a - o, c - o, e - o, g - o); b.quad(c + o, a + o, g + o, e + o); b.quad(g - o, e - o, e + o, g + o); b.quad(a + o, a - o, g - o, g + o); b.quad(c - o, c + o, e + o, e - o);
        b.pen = kWarm[2];
        for (int k = 0; k <= 1; ++k) { const double x = (k ? 1 : -1) * l / 2, z = k ? h : 0; b.block({x, y, z}, 0.7, 0.7, 1.5, 0, 1, detail ? 0 : 0.06); if (!detail) lantern(b, {x, y, z + 2.35}, 0.32, false, 0); }
    }
}

void parapet(Builder& b, const Piece& p, Rng& r, int detail) {
    const double w = p.sx, h = p.sz;
    const Ink stone = shade(kWarm[0], r.range(0.94, 1.06));
    b.pen = stone;
    b.block({0, 0, h - 0.24}, w, 0.5, 0.24, 0, 1, detail ? 0 : 0.05); b.block({0, 0, -0.6}, w, 0.46, 0.85, 0, 1, detail ? 0 : 0.04);
    if (detail) { b.block({0, 0, 0.2}, w, 0.2, h - 0.4); return; }
    const int n = std::max(2, int(w / 0.46));
    for (int i = 0; i < n; ++i) b.lathe({-w / 2 + w * (i + 0.5) / n, 0, 0.24}, {{0.09, 0}, {0.13, 0.2 * h}, {0.06, 0.42 * h}, {0.1, 0.6 * h}}, 5);
    for (int s = -1; s <= 1; s += 2) { b.pen = shade(stone, 1.05); b.block({s * (w / 2 - 0.3), 0, -0.6}, 0.7, 0.7, h + 0.9, 0, 1, 0.06); b.lathe({s * (w / 2 - 0.3), 0, h + 0.3}, {{0.2, 0}, {0.34, 0.25}, {0.28, 0.5}, {0.02, 0.66}}, 8); }
}

// ---------------------------------------------------------------------------------------------- toiles

// Bannière : elle pend de sa hampe et finit en pointe. L'emblème d'or : le cercle de l'œil, trois vagues.
void banner(Builder& b, const Piece& p, Rng& r, int detail) {
    const double w = p.sx, l = p.sz;
    const Ink cloth = shade(ink(kDye[(p.variant >> 1) & 3], Mat::Cloth), r.range(0.92, 1.08));
    const double phase = r.u() * kTau;
    b.pen = kPost; b.tube({{-w * 0.62, 0, 0}, {w * 0.62, 0, 0}}, {0.09 + 0.01 * w, 0.09 + 0.01 * w}, detail ? 3 : 6);
    auto at = [&](double u, double v, double lift) {
        const double x = (u - 0.5) * w, tail = 0.46 * w * (1 - dabs(2 * u - 1));
        return V3{x * (1 - 0.05 * v), 0.05 * w * v * dsin(phase + 5 * v + 2.2 * u) + lift, -v * (l + tail)};
    };
    const int nu = detail ? 2 : 6, nv = detail ? 2 : 10;
    b.pen = cloth;
    sheet(b, nu, nv, [&](double u, double v) { return at(1 - u, 1 - v, 0.02); }, -0.5);
    sheet(b, nu, nv, [&](double u, double v) { return at(u, 1 - v, -0.02); }, -0.5);
    for (int s = -1; s <= 1; s += 2) {
        const double lift = s * (detail ? 0.35 : 0.07);
        auto spot = [&](double x, double z) { return at(0.5 + x / w, z / l, lift); };
        auto patch = [&](V3 a, V3 c, V3 d, V3 e) { if (s > 0) b.quad(c, a, e, d); else b.quad(a, c, d, e); };
        b.pen = kThread;
        const double R = 0.31 * w, z = 0.40 * l, t = 0.075 * w;
        const int n = detail ? 6 : 18;
        for (int i = 0; i < n; ++i) {
            const double a0 = kTau * i / n, a1 = kTau * (i + 1) / n;
            patch(spot(R * dcos(a1), z + R * dsin(a1)), spot(R * dcos(a0), z + R * dsin(a0)), spot((R - t) * dcos(a0), z + (R - t) * dsin(a0)), spot((R - t) * dcos(a1), z + (R - t) * dsin(a1)));
        }
        if (detail) continue;
        for (int k = 0; k < 3; ++k) for (int i = 0; i < 8; ++i) {
            const double half = (0.19 - 0.03 * k) * w, u0 = -1 + 2.0 * i / 8, u1 = -1 + 2.0 * (i + 1) / 8, z0 = z + (k - 1) * 0.11 * w;
            const double w0 = 0.03 * w * dsin(u0 * 4.6), w1 = 0.03 * w * dsin(u1 * 4.6), fat = 0.035 * w;
            patch(spot(u0 * half, z0 + w0 + fat), spot(u1 * half, z0 + w1 + fat), spot(u1 * half, z0 + w1), spot(u0 * half, z0 + w0));
        }
        for (int e = -1; e <= 1; e += 2) for (int i = 0; i < nv; ++i) {
            const double z0 = l * mix(0.03, 0.97, double(i) / nv), z1 = l * mix(0.03, 0.97, double(i + 1) / nv), a = (e > 0 ? 0.42 : -0.47) * w, c = (e > 0 ? 0.47 : -0.42) * w;
            patch(spot(a, z1), spot(c, z1), spot(c, z0), spot(a, z0));
        }
    }
}

// Flamme : une longue langue fendue au bout d'un mât. sx la flamme, sz le mât.
void pennant(Builder& b, const Piece& p, Rng& r, int detail) {
    const double l = p.sx, h = p.sz, tall = 0.15 * l + 0.5, phase = r.u() * kTau;
    b.pen = kPost; b.tube({{0, 0, -1}, {0, 0, h * 0.6}, {0, 0, h}}, {0.16 + 0.006 * h, 0.1 + 0.004 * h, 0.06}, detail ? 4 : 7);
    finial(b, {0, 0, h - 0.1}, 0.5 + 0.01 * h, detail);
    const Ink cloth = shade(ink(kDye[(p.variant >> 1) & 3], Mat::Cloth), r.range(0.95, 1.1));
    auto at = [&](double u, double v) {
        const double fork = v < 0.5 ? 1 - v : v, reach = l * (0.72 + 0.56 * (fork - 0.5));
        const double x = u * reach, half = tall * (1 - 0.55 * u) * 0.5, z = h - 0.4 - tall / 2 + (2 * v - 1) * half;
        return V3{x, 0.07 * l * u * dsin(phase + 5.5 * u), z + 0.05 * l * u * dsin(phase + 1 + 4.2 * u) - 0.05 * l * u * u};
    };
    b.pen = cloth;
    const int n = detail ? 5 : 16, m = detail ? 2 : 6;
    sheet(b, n, m, at, 0);
    sheet(b, n, m, [&](double u, double v) { return at(u, 1 - v); }, 0);
}

// Guirlande de lanternes entre deux points à la même hauteur.
void garland(Builder& b, const Piece& p, Rng& r, int detail) {
    const double l = p.sx, sag = p.sz;
    const int n = std::max(2, int(l / (detail ? 5.0 : 2.4)));
    std::vector<V3> line; std::vector<double> rad;
    for (int i = 0; i <= n; ++i) { const double u = double(i) / n; line.push_back({(u - 0.5) * l, 0, -4 * sag * u * (1 - u)}); rad.push_back(0.025); }
    b.pen = kRope; if (!detail) b.tube(line, rad, 3);
    for (int i = 0; i < n; ++i) { const V3 m = (line[size_t(i)] + line[size_t(i) + 1]) * 0.5; const bool red = r.chance(0.34); lantern(b, m, detail ? 0.5 : 0.27, red, detail); }
}

// ---------------------------------------------------------------------------------------------- port

// Jonque : coque haute aux deux bouts, château de poupe, voiles lattées rouges.
void junk(Builder& b, const Piece& p, Rng& r, int detail) {
    const double l = p.sx, w = p.sy, h = p.sz;
    const int n = detail ? 6 : 16, m = detail ? 2 : 5;
    auto hull = [&](double t, double v, double side) {
        const double q = 2 * t - 1, full = dpow(1 - dpow(dabs(q), 3.2), 0.6), sheer = 0.09 * l * (0.55 + 0.9 * q * q + (q < 0 ? 0.55 * q * q : 0));
        const double half = 0.5 * w * (0.14 + 0.86 * full) * dpow(v, 0.42);
        return V3{q * l / 2 * (1 + 0.06 * v), side * half, mix(-0.05 * l + 0.06 * l * q * q, sheer, v)};
    };
    for (int s = -1; s <= 1; s += 2) {
        b.pen = shade(kBeam, 0.95);
        sheet(b, n, m, [&](double u, double v) { return hull(s > 0 ? 1 - u : u, v, s); });
        b.pen = kGold; std::vector<V3> rail; std::vector<double> rr;
        for (int i = 0; i <= n; ++i) { V3 q = hull(double(i) / n, 1, s); rail.push_back(q); rr.push_back(0.012 * l * 0.5); }
        b.tube(rail, rr, 4);
        if (!detail) { b.pen = kRust; for (double v : {0.62, 0.8}) { rail.clear(); rr.clear(); for (int i = 0; i <= n; ++i) { V3 q = hull(double(i) / n, v, s * 1.02); rail.push_back(q); rr.push_back(0.07); } b.tube(rail, rr, 4); } }
    }
    // Étrave et étambot : sans eux, la coque resterait ouverte aux deux bouts.
    b.pen = shade(kRust, 0.9);
    sheet(b, 2, m, [&](double u, double v) { return hull(1, v, 2 * u - 1); });
    sheet(b, 2, m, [&](double u, double v) { return hull(0, v, 1 - 2 * u); });
    b.pen = kDeck;
    sheet(b, n, 1, [&](double u, double v) { V3 q = hull(u, 0.86, 1); return V3{q.x, (2 * v - 1) * q.y, q.z}; });
    // Tableau arrière et château.
    const V3 a = hull(0, 0.86, 1), c = hull(0, 1, 1);
    b.pen = kRust; b.quad({a.x, a.y, a.z - 1.2}, {a.x, -a.y, a.z - 1.2}, {c.x, -c.y, c.z}, {c.x, c.y, c.z});
    const double cx = -0.34 * l, cz = hull(0.16, 0.86, 1).z;
    b.pen = kPost; b.block({cx, 0, cz - 0.4}, 0.2 * l, 0.62 * w, 0.085 * l + 0.4, 0, 0.94);
    for (int side = 0; side < 4; ++side) {
        const double off = side & 1 ? 0.3 * w : 0.098 * l, half = side & 1 ? 0.08 * l : 0.22 * w;
        const Pane f(b, {cx + off * dcos(side * kFront), off * dsin(side * kFront), cz}, side * kFront);
        lattice(f, -half, half, 0.02 * l, 0.06 * l, 4, 2, Glass{kCandle, kLantern}, detail);
    }
    Roof cover; cover.hx = 0.1 * l; cover.hy = 0.31 * w; cover.over = 0.022 * l; cover.ix = 0.05 * l; cover.z = 0; cover.rise = 0.05 * l; cover.lift = 0.02 * l;
    { const V3 o0 = b.o; b.o = b.out({cx, 0, cz + 0.085 * l}); roof_mesh(b, cover, detail ? 2 : 6, detail ? 1 : 3, ink(kSlate[1], Mat::Tile), kBeam, 0.15, nullptr); b.o = o0; }
    // Mâts et voiles : un éventail de lattes, gonflé.
    const int masts = l > 26 ? 3 : 2;
    const double mx[3] = {0.06, 0.34, -0.20}, mh[3] = {1, 0.72, 0.62};
    for (int k = 0; k < masts; ++k) {
        const double x = mx[k] * l, tall = mh[k] * h, z = hull(0.5 + mx[k], 0.86, 1).z, wide = 0.27 * l * mh[k];
        b.pen = kPost; b.tube({{x, 0, z - 1}, {x + 0.01 * tall, 0, z + tall}}, {0.011 * h + 0.08, 0.05 + 0.003 * h}, detail ? 4 : 7);
        const double belly = 0.16 * wide, foot = z + 0.14 * tall, head = z + 0.96 * tall;
        auto sail = [&](double u, double v) {
            const double lead = -0.32 * wide, reach = wide * (0.98 - 0.42 * v * v + 0.10 * dsin(kPi * v));
            return V3{x + lead + reach * u, 0.35 + belly * dsin(kPi * u) * (0.5 + 0.5 * dsin(kPi * v)), mix(foot + 0.05 * tall * u, head - 0.20 * tall * (1 - u) * (1 - u) + 0.02 * tall, v)};
        };
        const Ink cloth = shade(kSail, r.range(0.9, 1.12));
        const int bands = detail ? 4 : 7;
        for (int j = 0; j < bands; ++j) {
            b.pen = shade(cloth, j & 1 ? 0.94 : 1.05);
            const double v0 = double(j) / bands, v1 = double(j + 1) / bands;
            sheet(b, detail ? 3 : 8, detail ? 1 : 2, [&](double u, double v) { return sail(u, mix(v0, v1, v)); });
            sheet(b, detail ? 3 : 8, detail ? 1 : 2, [&](double u, double v) { return sail(1 - u, mix(v0, v1, v)); });
            b.pen = kBeam; std::vector<V3> lat; std::vector<double> rr;
            for (int i = 0; i <= 5; ++i) { V3 q = sail(i / 5.0, v1); q.y += 0.08; lat.push_back(q); rr.push_back(detail ? 0.12 : 0.07); }
            b.tube(lat, rr, 4);
        }
        if (!detail) { b.pen = kRope; for (int s = -1; s <= 1; s += 2) b.tube({{x, 0, z + 0.94 * tall}, {x - 0.05 * l, s * 0.46 * w, z}}, {0.035, 0.035}, 3); }
        b.pen = ink(kDye[0], Mat::Cloth);
        const double fz = z + tall; b.quad({x, 0.02, fz - 0.4}, {x - 0.09 * l, 0.5, fz - 0.1}, {x - 0.09 * l, 0.5, fz + 0.1}, {x, 0.02, fz + 0.5}); b.quad({x, -0.02, fz + 0.5}, {x - 0.09 * l, 0.46, fz + 0.1}, {x - 0.09 * l, 0.46, fz - 0.1}, {x, -0.02, fz - 0.4});
    }
    for (double t : {0.03, 0.97}) lantern(b, hull(t, 1, 0) + V3{0, 0, 2.0}, detail ? 0.7 : 0.45, false, detail);
    if (!detail) for (double t : {0.2, 0.42, 0.62, 0.82}) for (int s = -1; s <= 1; s += 2) lantern(b, hull(t, 1, s) + V3{0, 0, 1.1}, 0.24, true, detail);
}

// Quai de bois sur pilotis : `z` est le dessus du plancher, sz la hauteur des poteaux jusqu'au fond.
void stage(Builder& b, const Piece& p, Rng& r, int detail) {
    const double w = p.sx, d = p.sy, h = p.sz;
    if (detail) { b.pen = kDeck; b.block({0, 0, -0.5}, w, d, 0.5); }
    else {
        const int planks = std::max(2, int(w / 0.42));
        for (int i = 0; i < planks; ++i) { b.pen = shade(kDeck, r.range(0.8, 1.08)); const double lift = r.range(-0.015, 0.0); b.block({-w / 2 + w * (i + 0.5) / planks, 0, -0.12 + lift}, w / planks - 0.03, d, 0.12); }
        b.pen = kPost; for (double y : {-0.5, -0.17, 0.17, 0.5}) b.block({0, y * (d - 0.5), -0.55}, w, 0.34, 0.42);
    }
    const int nx = std::max(1, int(w / 4.8)), ny = std::max(1, int(d / 4.8));
    for (int i = 0; i <= nx; ++i) for (int j = 0; j <= ny; ++j) {
        const bool edge = i == 0 || j == 0 || i == nx || j == ny;
        if (!edge && (detail || ((i + j) & 1))) continue;
        const double x = -w / 2 + 0.35 + (w - 0.7) * i / nx, y = -d / 2 + 0.35 + (d - 0.7) * j / ny, lean = r.range(-0.12, 0.12);
        b.pen = shade(kPost, r.range(0.8, 1.05));
        b.tube({{x + lean, y - lean, -h}, {x, y, 0.1}}, {0.27, 0.22}, detail ? 4 : 7, 0, 0, true);
        if (!detail && h > 4 && j == ny && i < nx) { const double x1 = x + (w - 0.7) / nx; b.pen = kPost; b.tube({{x, y, -0.7}, {x1, y, -0.62 * h}}, {0.11, 0.11}, 4); b.tube({{x1, y, -0.7}, {x, y, -0.62 * h}}, {0.11, 0.11}, 4); }
    }
    b.pen = kPost; if (!detail) for (int s = -1; s <= 1; s += 2) b.block({0, s * d / 2, -0.5}, w + 0.1, 0.16, 0.5);
}

// Pavillon ouvert, toit relevé, une lanterne au milieu.
void pavilion(Builder& b, const Piece& p, Rng& r, int detail) {
    const double w = p.sx, d = p.sy, h = p.sz, hx = w / 2, hy = d / 2;
    const Ink tile = slate(r);
    b.pen = kPlinth; b.block({0, 0, -1.2}, w + 0.5, d + 0.5, 1.45, 0, 1, detail ? 0 : 0.06);
    const int nx = std::max(1, int(w / 3.6)), ny = std::max(1, int(d / 3.6));
    for (int i = 0; i <= nx; ++i) for (int j = 0; j <= ny; ++j) {
        if (i && i < nx && j && j < ny) continue;
        const double x = -hx + 0.3 + (w - 0.6) * i / nx, y = -hy + 0.3 + (d - 0.6) * j / ny;
        b.pen = ink(0x8a3b2c, Mat::Wood); b.tube({{x, y, 0.2}, {x, y, h + 0.2}}, {0.19, 0.16}, detail ? 4 : 8);
        if (!detail) { b.pen = kPost; for (int s = -1; s <= 1; s += 2) b.tube({{x, y, h - 0.9}, {x + s * 0.8, y, h - 0.1}}, {0.07, 0.07}, 4); }
    }
    b.pen = kPost; for (int s = -1; s <= 1; s += 2) { b.block({0, s * (hy - 0.3), h - 0.1}, w, 0.28, 0.4); b.block({s * (hx - 0.3), 0, h - 0.1}, 0.28, d, 0.4); }
    Roof top; top.hx = hx; top.hy = hy; top.over = 1.1; top.z = h + 0.3; top.ix = dmax(0, 0.55 * (hx - hy)); top.rise = 0.85 * dmin(hx, hy) + 0.9; top.lift = 0.85; top.sag = 0.55;
    roof_mesh(b, top, detail ? 4 : 10, detail ? 2 : 5, tile, kBeam, 0.22, detail ? nullptr : &kLead, 0.12);
    finial(b, {0, 0, top.z + top.rise - 0.15}, 0.7, detail);
    lantern(b, {0, 0, h - 0.2}, detail ? 0.7 : 0.42, false, detail);
    if (!detail) for (int k = 0; k < 4; ++k) lantern(b, {(k & 1 ? 1 : -1) * (hx + 0.8), (k & 2 ? 1 : -1) * (hy + 0.8), h + 0.55}, 0.24, true, detail);
}

// ---------------------------------------------------------------------------------------------- le pont rompu

// Le Pont coupé, depuis la culée (x = -sx/2) jusqu'à la cassure (x = +sx/2). z est le dessus du dallage, sz la hauteur
// jusqu'au rocher. Une arche entière, une pile, puis le début d'une arche qui n'arrive nulle part.
void broken_bridge(Builder& b, const Piece& p, Rng& r, int detail) {
    const double l = p.sx, w = p.sy, h = p.sz, x0 = -l / 2, thick = 1.15;
    const Ink stone = ink(0x8c8069, Mat::Stone), pale = ink(0xa99c83, Mat::Stone);
    const double span = 0.56 * l, pier = 0.10 * l, xp = x0 + 0.04 * l + span, stub = l / 2 - xp - pier;
    // Voûte : claveaux un à un, un peu désaccordés.
    auto vault = [&](double from, double wide, double start, double stop, int count) {
        const double half = wide / 2, rise = dmin(half * 0.86, h - 1), cx = from + half;
        for (int i = 0; i < count; ++i) {
            const double t0 = mix(start, stop, double(i) / count), t1 = mix(start, stop, double(i + 1) / count);
            auto in = [&](double t, double grow) { return V3{cx - (half + grow) * dcos(kPi * t), 0, -thick - rise + (rise + grow) * dsin(kPi * t)}; };
            const double grow = 0.95 + r.range(-0.08, 0.16), jut = r.range(-0.05, 0.12), t2 = t1 - 0.12 * (t1 - t0) * (detail ? 0 : 1);
            const V3 a = in(t0, 0), c = in(t2, 0), d = in(t2, grow), e = in(t0, grow), y{0, w / 2 + jut, 0};
            b.pen = shade(i & 1 ? stone : pale, r.range(0.86, 1.08));
            b.quad(a - y, c - y, d - y, e - y); b.quad(c + y, a + y, e + y, d + y); b.quad(c - y, a - y, a + y, c + y); b.quad(e - y, d - y, d + y, e + y);
            b.quad(a + y, a - y, e - y, e + y); b.quad(c - y, c + y, d + y, d - y);
        }
        // Tympans : le mur entre la voûte et la chaussée.
        const int m = detail ? 6 : 14;
        for (int i = 0; i < m; ++i) {
            const double t0 = mix(start, stop, double(i) / m), t1 = mix(start, stop, double(i + 1) / m);
            // Le mur descend derrière les claveaux : leurs joints montrent du mortier, jamais le ciel.
            const double in = 0.22, xa = cx - (half + in) * dcos(kPi * t0), xc = cx - (half + in) * dcos(kPi * t1), za = -thick - rise + (rise + in) * dsin(kPi * t0), zc = -thick - rise + (rise + in) * dsin(kPi * t1);
            const double y = w / 2 - 0.12;
            b.pen = shade(stone, 0.62); b.quad({xc, -y, zc}, {xa, -y, za}, {xa, y, za}, {xc, y, zc});
            b.pen = shade(stone, r.range(0.9, 1.04));
            b.quad({xa, -y, za}, {xc, -y, zc}, {xc, -y, -0.3}, {xa, -y, -0.3}); b.quad({xc, y, zc}, {xa, y, za}, {xa, y, -0.3}, {xc, y, -0.3});
        }
    };
    vault(x0 + 0.04 * l, span, 0, 1, detail ? 10 : 27);
    vault(xp + pier, span, 0, 0.30, detail ? 4 : 9);
    // Culée et pile.
    b.pen = stone; b.block({x0 - 1.6, 0, -h}, 0.08 * l + 3.4, w + 0.5, h - 0.3, 0, 1, 0.15);
    b.block({xp + pier / 2, 0, -h - 4}, pier + 1.2, w + 1.4, h + 4 - 0.3, 0, 0.86, 0.2);
    b.pen = pale; b.block({xp + pier / 2, 0, -0.45 * h}, pier + 0.9, w + 1.2, 0.5, 0, 1, 0.1);
    for (int s = -1; s <= 1; s += 2) { b.pen = shade(stone, 0.95); b.lathe({xp + pier / 2, s * (w / 2 + 0.4), -h - 4}, {{0.5 * pier, 0}, {0.42 * pier, 0.62 * h}, {0.06, 0.78 * h}}, detail ? 6 : 12); }
    // Dallage : pierres inégales, joints d'herbe, le bout en dents.
    b.pen = ink(0x4c4a2c, Mat::Earth); b.block({x0 + (l - stub * 0.4) / 2 - 1.2, 0, -0.42}, l - stub * 0.4 + 2.4, w - 0.2, 0.36);
    const int cols = detail ? 14 : int((l + 2) / 1.05), rows = detail ? 2 : std::max(3, int(w / 0.92));
    for (int i = 0; i < cols; ++i) for (int j = 0; j < rows; ++j) {
        const double sx = (l + 2) / cols, sy = w / rows, x = x0 - 2 + (i + 0.5) * sx, y = -w / 2 + (j + 0.5) * sy, end = l / 2 - stub * (0.12 + 0.55 * r.u());
        const double tone = r.range(0.72, 1.12), sink = r.range(-0.10, 0.02), twist = r.range(-0.09, 0.09), cutx = r.range(0.78, 0.97), cuty = r.range(0.78, 0.97);
        if (x > end || r.chance(0.035)) continue;
        b.pen = shade(r.chance(0.3) ? ink(0x7b7358, Mat::Stone) : pale, tone);
        b.block({x, y + ((i & 1) ? 0.12 : -0.1) * sy, -0.24 + sink}, sx * cutx, sy * cuty, 0.26, twist, 0.96, detail ? 0 : 0.07);
    }
    // Garde-corps : des blocs restent, d'autres sont tombés.
    for (int s = -1; s <= 1; s += 2) for (double x = x0 - 1; x < l / 2 - 0.45 * stub;) {
        const double sx = r.range(0.8, 1.9), tall = r.range(0.45, 0.95), keep = r.u(), turn = r.range(-0.1, 0.1), tone = r.range(0.8, 1.08);
        if (keep > 0.24) { b.pen = shade(pale, tone); b.block({x + sx / 2, s * (w / 2 - 0.12), -0.05}, sx - 0.06, 0.5, keep > 0.8 ? 0.5 * tall : tall, turn, 0.94, detail ? 0 : 0.09); }
        x += sx;
    }
    // Mousses, fougères en touffes, mèches pendantes et feuilles rouges tombées.
    const int tufts = detail ? 10 : 46;
    for (int i = 0; i < tufts; ++i) {
        const double x = x0 + r.u() * (l - 0.6 * stub), side = r.chance(0.5) ? 1.0 : -1.0, size = r.range(0.35, 1.15), drop = r.range(0.6, 4.2);
        moss(b, r, {x, side * (w / 2 - 0.1 * r.u()), r.chance(0.5) ? 0.05 : 0.55}, size, 0.55 * size, drop, {0, side, 0}, detail);
    }
    if (detail) return;
    for (int i = 0; i < 260; ++i) {
        const double x = x0 - 1 + r.u() * (l - 0.7 * stub), y = r.range(-0.48, 0.48) * w, a = r.u() * kTau, size = r.range(0.07, 0.16), tilt = r.range(-0.3, 0.3);
        const uint32_t tint = r.chance(0.5) ? 0x9c2f22 : r.chance(0.5) ? 0xc0502c : 0x7c2219;
        double s, c; sincos(a, s, c);
        b.pen = shade(ink(tint, Mat::Leaf), r.range(0.8, 1.15));
        const V3 o{x, y, 0.08}, u{c * size, s * size, tilt * size}, v{-s * size * 0.8, c * size * 0.8, 0};
        b.quad(o - u, o - v, o + u, o + v);
    }
}

}  // namespace

// Un viaduc de pierre, d'une pile à l'autre. Les arches s'appuient sur les piles que le générateur a descendues au sol.
void stone_span(Builder& b, const Crossing& c, V3 slope_to, int detail) {
    const double l = dmax(0.5, hypot2(slope_to.x, slope_to.y)), w = c.width;
    auto deck = [&](double x) { return slope_to.z * x / l; };
    Rng r(key(93, int64_t(c.a.x * 4), int64_t(c.a.y * 4), int64_t(c.b.x * 4)));
    const Ink stone = shade(kWarm[1], r.range(0.86, 1.0)), trim = shade(kWarm[0], r.range(0.96, 1.05));
    const double over = 0.6, half = w / 2 + 0.55, thick = 1.0;
    // Dallage, avec sa pente et ses emmarchements quand elle est raide.
    const double grade = dabs(slope_to.z) / l;
    const int slabs = detail ? std::max(1, int(l / 8)) : std::max(2, int(l / (grade > 0.32 ? 0.9 : 1.5)));
    for (int i = 0; i < slabs; ++i) {
        const double x0 = mix(-over, l + over, double(i) / slabs), x1 = mix(-over, l + over, double(i + 1) / slabs), zm = deck((x0 + x1) / 2);
        const bool tread = !detail && grade > 0.32;
        const double z0 = tread ? zm : deck(x0), z1 = tread ? zm : deck(x1);
        b.pen = shade(kPave, r.range(0.86, 1.06));
        b.quad({x0, -half, z0}, {x1, -half, z1}, {x1, half, z1}, {x0, half, z0});
        if (tread) { const double up = slope_to.z > 0 ? 1 : -1, rise = dabs(slope_to.z) * (x1 - x0) / l, xe = up > 0 ? x0 : x1; const V3 a{xe, half, zm - rise}, e{xe, -half, zm - rise}, t{0, 0, rise}; if (up > 0) b.quad(a, e, e + t, a + t); else b.quad(e, a, a + t, e + t); }
    }
    const size_t bays = c.piers.size() > 1 ? c.piers.size() - 1 : 1;
    const double step = l / double(bays);
    for (size_t i = 0; i < bays; ++i) {
        const double xa = step * double(i), xb = xa + step;
        const double foot0 = i < c.piers.size() ? c.piers[i].z - c.a.z : -4, foot1 = i + 1 < c.piers.size() ? c.piers[i + 1].z - c.a.z : -4;
        const double body = clamp(0.13 * step, 0.7, 1.7), xl = xa + body, xr = xb - body, mid = (xl + xr) / 2, open = (xr - xl) / 2;
        const double crown = dmin(deck(xl), deck(xr)) - thick, deep = crown - dmax(foot0, foot1), rise = dmin(open, dmax(0, 0.86 * deep));
        const bool arched = rise > 0.9 && open > 1.2;
        const int n = detail ? 6 : 12;
        for (int s = -1; s <= 1; s += 2) {
            const double y = s * (half - 0.15);
            auto wall = [&](double x0, double z0, double x1, double z1) {  // du bas donné jusqu'à la chaussée
                const V3 a{x0, y, z0}, d{x1, y, z1}, e{x1, y, deck(x1) - 0.05}, f{x0, y, deck(x0) - 0.05};
                if (s < 0) b.quad(a, d, e, f); else b.quad(d, a, f, e);
            };
            b.pen = stone;
            if (!arched) { wall(xa, foot0, xb, foot1); continue; }
            wall(xa - (i ? 0 : over), foot0, xl, foot0); wall(xr, foot1, xb + (i + 1 == bays ? over : 0), foot1);
            for (int k = 0; k < n; ++k) {
                const double a0 = kPi * k / n, a1 = kPi * (k + 1) / n;
                b.pen = stone;
                wall(mid - open * dcos(a0), crown - rise + rise * dsin(a0), mid - open * dcos(a1), crown - rise + rise * dsin(a1));
                // Claveaux en saillie : on lit chaque arche de loin.
                const double g = clamp(0.09 * open, 0.35, 0.9), yo = y + s * (detail ? 0.45 : 0.18);
                b.pen = shade(trim, k & 1 ? 0.96 : 1.06);
                const V3 p0{mid - open * dcos(a0), yo, crown - rise + rise * dsin(a0)}, p1{mid - open * dcos(a1), yo, crown - rise + rise * dsin(a1)};
                const V3 q0{mid - (open + g) * dcos(a0), yo, crown - rise + (rise + g) * dsin(a0)}, q1{mid - (open + g) * dcos(a1), yo, crown - rise + (rise + g) * dsin(a1)};
                if (s < 0) b.quad(p0, p1, q1, q0); else b.quad(p1, p0, q0, q1);
            }
        }
        if (arched) {
            // Intrados et flancs des piles.
            b.pen = shade(stone, 0.82);
            for (int k = 0; k < n; ++k) {
                const double a0 = kPi * k / n, a1 = kPi * (k + 1) / n, y = half - 0.15;
                const V3 p0{mid - open * dcos(a0), 0, crown - rise + rise * dsin(a0)}, p1{mid - open * dcos(a1), 0, crown - rise + rise * dsin(a1)}, o{0, y, 0};
                b.quad(p1 - o, p0 - o, p0 + o, p1 + o);
            }
            const double y = half - 0.15, zs = crown - rise;
            b.quad({xl, y, foot0}, {xl, -y, foot0}, {xl, -y, zs}, {xl, y, zs}); b.quad({xr, -y, foot1}, {xr, y, foot1}, {xr, y, zs}, {xr, -y, zs});
            // Imposte et éperon de chaque pile.
            for (int e = 0; e <= 1; ++e) {
                const double x = e ? xb : xa, f = e ? foot1 : foot0;
                if (e && i + 1 < bays) continue;
                b.pen = trim; b.block({x, 0, zs - 0.35}, 2 * body + 0.5, 2 * half + 0.35, 0.5);
                if (zs - f > 6) for (int s = -1; s <= 1; s += 2) { b.pen = shade(stone, 0.95); b.block({x, s * (half + 0.1), f}, 1.3 * body, 1.5, 0.8 * (zs - f), 0, 0.72, detail ? 0 : 0.1); }
            }
        }
    }
    // Garde-corps de pierre, dés et lanternes.
    for (auto& rail : c.rails) {
        const double y = rail.side * (w / 2 + 0.28);
        const int posts = std::max(1, int((rail.to - rail.from) / (detail ? 14 : 7)));
        const V3 a{rail.from, y, deck(rail.from)}, e{rail.to, y, deck(rail.to)}, t{0, 0.2, 0}, up{0, 0, 1.02};
        b.pen = trim;
        b.quad(a - t, e - t, e - t + up, a - t + up); b.quad(e + t, a + t, a + t + up, e + t + up); b.quad(a - t + up, e - t + up, e + t + up, a + t + up);
        for (int i = 0; i <= posts; ++i) {
            const double x = mix(rail.from, rail.to, double(i) / posts);
            b.pen = shade(trim, 1.05); b.block({x, y, deck(x) - 0.1}, 0.62, 0.62, 1.45, 0, 1, detail ? 0 : 0.06);
            if (i % 2 == 0) lantern(b, {x, y, deck(x) + 2.2}, detail ? 0.55 : 0.32, false, detail);
        }
        const int tufts = int((rail.to - rail.from) / (detail ? 9 : 4));
        for (int i = 0; i < tufts; ++i) {
            const double x = mix(rail.from, rail.to, r.u()), size = r.range(0.6, 1.5), drop = r.range(0.8, 5);
            if (r.chance(0.35)) continue;
            moss(b, r, {x, rail.side * (half + 0.05), deck(x) - 0.1}, size * (detail ? 1.5 : 1), 0.5 * size, drop, {0, double(rail.side), 0}, detail);
        }
    }
}

bool city_piece(Builder& b, const Piece& p, Rng& r, int detail) {
    switch (Part(p.kind)) {
        case Part::Hall: hall(b, p, r, detail); return true;
        case Part::Townhouse: townhouse(b, p, r, detail); return true;
        case Part::Spire: spire(b, p, r, detail); return true;
        case Part::Palace: palace(b, p, r, detail); return true;
        case Part::Belfry: belfry(b, p, r, detail); return true;
        case Part::Rampart: rampart(b, p, r, detail); return true;
        case Part::Steps: steps(b, p, r, detail); return true;
        case Part::Parapet: parapet(b, p, r, detail); return true;
        case Part::Banner: banner(b, p, r, detail); return true;
        case Part::Pennant: pennant(b, p, r, detail); return true;
        case Part::Garland: garland(b, p, r, detail); return true;
        case Part::Junk: junk(b, p, r, detail); return true;
        case Part::Stage: stage(b, p, r, detail); return true;
        case Part::Pavilion: pavilion(b, p, r, detail); return true;
        case Part::BrokenBridge: broken_bridge(b, p, r, detail); return true;
        default: return false;
    }
}

}  // namespace aelyra::world
