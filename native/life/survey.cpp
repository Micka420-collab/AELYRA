#include "survey.h"

#include <algorithm>
#include <cstdio>

namespace aelyra::life {
namespace {

using namespace world;

constexpr double kCell = 0.5, kBody = 0.5;                 // pas de la grille ; rayon du corps, avec l'arrondi d'une case
constexpr double kStep = 0.45, kHop = 0.9, kHead = 1.7;    // marche franchie d'une case à l'autre, et pour monter sur un plancher ; hauteur d'un passant
constexpr int kCap = 12;                                   // au-delà de six mètres, « de la place » suffit

int32_t mm(double v) { return int32_t(std::floor(v * 1000 + 0.5)); }
uint16_t turn(double yaw) { return uint16_t(int64_t(std::floor(yaw / kTau * 65536 + 0.5)) & 65535); }
V2 place(V2 o, double yaw, double x, double y) { double s, c; sincos(yaw, s, c); return {o.x + x * c - y * s, o.y + x * s + y * c}; }
double toward(V2 from, V2 to) { return datan2(to.y - from.y, to.x - from.x); }

// Un endroit en préparation, en mètres.
struct Seat { V2 p; double yaw = 0; Role role = Role::Any; };
struct Draft {
    Kind kind = Kind::Circle;
    std::string tag;
    V2 p;
    double yaw = 0, z = 0, radius = 0;
    bool roof = false, lenient = false;                    // lenient : une place posée sur un meuble, pas sur le sol
    int piece = -1, size = 0, needs = -1;                  // needs : le terrain dont l'endroit dépend, dans la liste des brouillons
    std::vector<Seat> seats;
};

class Surveyor {
public:
    Surveyor(const Scene& s, const Order& o) : scene(s), order(o) {}
    bool run(Plan& out, std::string& error);

private:
    const Scene& scene;
    const Order& order;
    int nx = 0, ny = 0;
    std::vector<float> h;                                  // hauteur où l'on marche
    std::vector<uint8_t> open, room, taken, deck;          // case atteinte depuis la place ; jeu en cases ; réservée par un meuble ; sur un plancher
    std::vector<Draft> drafts;
    std::vector<Node> nodes;
    std::vector<Edge> edges;
    std::vector<std::vector<uint32_t>> bins;               // nœuds par dalle de 8 m
    int bx = 0, by = 0;

    size_t at(int i, int j) const { return size_t(j) * size_t(nx) + size_t(i); }
    V2 where(int i, int j) const { return {order.lo.x + i * kCell, order.lo.y + j * kCell}; }
    bool cell(V2 p, int& i, int& j) const {
        i = int(std::floor((p.x - order.lo.x) / kCell + 0.5)); j = int(std::floor((p.y - order.lo.y) / kCell + 0.5));
        return i >= 0 && j >= 0 && i < nx && j < ny;
    }
    bool walkable(V2 p) const { int i, j; return cell(p, i, j) && open[at(i, j)]; }
    double height(V2 p) const { int i, j; return cell(p, i, j) ? double(h[at(i, j)]) : City::kNowhere; }
    double jeu(V2 p) const { int i, j; return cell(p, i, j) ? room[at(i, j)] * kCell : 0; }
    double gap(V2 p, double reach) const {                 // distance au mur le plus proche
        double best = reach;
        for (auto& s : order.solids) if (dabs(s.p.x - p.x) < reach + 12 && dabs(s.p.y - p.y) < reach + 12) best = dmin(best, gap_to(s, p));
        return best;
    }
    uint64_t salt(int64_t a, int64_t b = 0) const { return key(order.seed, 9100, a, b); }

    void measure();
    bool flood(std::string& error);
    void clearances();
    bool sight(V2 a, V2 b, bool soft, double* least = nullptr) const;
    bool vacant(V2 p, double yaw, double w, double d, double margin, double max_rise) const;
    void take(V2 p, double yaw, double w, double d, double margin);
    void take(V2 p, double r);
    void furniture();
    void openings();
    void lots();
    void promise(int lot, double w, double d);
    void exits();
    void lay_nodes();
    int near_node(V2 p, double reach, const std::vector<int32_t>* kept = nullptr) const;  // kept : seulement les nœuds gardés
    int add_node(V2 p, bool force);
    void lay_edges();
    void lay(int32_t a, int32_t b, int32_t half, int depth);
    int32_t groups(std::vector<int32_t>& group) const;
    void join();
    bool finish(Plan& out, std::string& error);
};

void Surveyor::measure() {
    nx = int((order.hi.x - order.lo.x) / kCell) + 1; ny = int((order.hi.y - order.lo.y) / kCell) + 1;
    h.assign(size_t(nx) * size_t(ny), float(City::kNowhere));
    open.assign(h.size(), 0); room.assign(h.size(), 0); taken.assign(h.size(), 0); deck.assign(h.size(), 0);
    for (int j = 0; j < ny; ++j) for (int i = 0; i < nx; ++i) {
        const double z = scene.ground(where(i, j));
        if (z > scene.dry) h[at(i, j)] = float(z);
    }
    // Les planchers portent au-dessus de l'eau et du vide. On reste à trente centimètres du bord.
    for (auto& f : order.floors) {
        double s, c;
        sincos(f.yaw, s, c);
        const double reach = 0.5 * hypot2(f.w, f.d) + 1;
        int i0, j0, i1, j1;
        cell({f.p.x - reach, f.p.y - reach}, i0, j0); cell({f.p.x + reach, f.p.y + reach}, i1, j1);
        for (int j = std::max(0, j0); j <= std::min(ny - 1, j1); ++j) for (int i = std::max(0, i0); i <= std::min(nx - 1, i1); ++i) {
            const V2 v = where(i, j) - f.p;
            const double x = v.x * c + v.y * s, y = v.y * c - v.x * s;
            if (dabs(x) > f.w / 2 || dabs(y) > f.d / 2) continue;
            const double z = mix(f.z0, f.z1, x / f.w + 0.5);
            float& now = h[at(i, j)];
            const bool edge = dabs(y) > f.d / 2 - 0.3 || dabs(x) > f.w / 2 - 0.3;
            if (z > double(now) && !(edge && double(now) < z - kHop)) { now = float(z); deck[at(i, j)] = 1; }
        }
    }
    for (auto& s : order.solids) {
        const double reach = (s.w > 0 ? 0.5 * hypot2(s.w, s.d) : s.r) + kBody + kCell;
        int i0, j0, i1, j1;
        cell({s.p.x - reach, s.p.y - reach}, i0, j0); cell({s.p.x + reach, s.p.y + reach}, i1, j1);
        for (int j = std::max(0, j0); j <= std::min(ny - 1, j1); ++j) for (int i = std::max(0, i0); i <= std::min(nx - 1, i1); ++i) {
            const size_t k = at(i, j);
            const double z = double(h[k]);
            if (z < -1e8 || s.z1 < z + kStep || s.z0 > z + kHead) continue;
            if (gap_to(s, where(i, j)) < kBody) open[k] = 2;   // 2 : fermé par un mur
        }
    }
}

bool Surveyor::flood(std::string& error) {
    int ci, cj;
    if (!cell(order.centre, ci, cj)) { error = order.id + " : la place sort du relevé"; return false; }
    // Le point de départ : la case libre la plus proche de la place, qui peut porter un puits ou une tour.
    size_t from = SIZE_MAX;
    double best = 20;
    const int k = int(20 / kCell);
    for (int j = std::max(0, cj - k); j <= std::min(ny - 1, cj + k); ++j) for (int i = std::max(0, ci - k); i <= std::min(nx - 1, ci + k); ++i) {
        const double d = dist(where(i, j), order.centre);
        if (d < best && open[at(i, j)] == 0 && double(h[at(i, j)]) > -1e8) { best = d; from = at(i, j); }
    }
    if (from == SIZE_MAX) { error = order.id + " : aucune place où marcher"; return false; }
    std::vector<uint8_t> seen(open.size(), 0);
    std::vector<size_t> queue{from};
    seen[from] = 1;
    for (size_t q = 0; q < queue.size(); ++q) {
        const size_t c = queue[q];
        const int i = int(c % size_t(nx)), j = int(c / size_t(nx));
        for (int d = 0; d < 8; d += 2) {
            const int a = i + kDx[d], b = j + kDy[d];
            if (a < 0 || b < 0 || a >= nx || b >= ny) continue;
            const size_t n = at(a, b);
            if (seen[n] || open[n] || double(h[n]) < -1e8 || dabs(double(h[n]) - double(h[c])) > (deck[n] != deck[c] ? kHop : kStep)) continue;
            seen[n] = 1;
            queue.push_back(n);
        }
    }
    open.swap(seen);
    return true;
}

// Jeu autour d'une case : la distance à la case fermée la plus proche, comptée en cases entières et plafonnée.
void Surveyor::clearances() {
    std::vector<int> d2(open.size(), kCap * kCap);
    for (int j = 0; j < ny; ++j) for (int i = 0; i < nx; ++i) {
        if (open[at(i, j)]) continue;
        bool rim = false;
        for (int d = 0; d < 8 && !rim; ++d) { const int a = i + kDx[d], b = j + kDy[d]; rim = a >= 0 && b >= 0 && a < nx && b < ny && open[at(a, b)]; }
        if (!rim) continue;
        for (int b = std::max(0, j - kCap); b <= std::min(ny - 1, j + kCap); ++b) for (int a = std::max(0, i - kCap); a <= std::min(nx - 1, i + kCap); ++a) {
            int& v = d2[at(a, b)];
            v = std::min(v, (a - i) * (a - i) + (b - j) * (b - j));
        }
    }
    for (size_t k = 0; k < open.size(); ++k) room[k] = open[k] ? uint8_t(std::max<int64_t>(0, isqrt(int64_t(d2[k])) - 1)) : 0;
}

// Peut-on marcher droit de a à b, sans marche trop haute ? `soft` : les endroits réservés arrêtent aussi. `least` reçoit le jeu
// le plus étroit.
bool Surveyor::sight(V2 a, V2 b, bool soft, double* least) const {
    const int n = std::max(1, int(dist(a, b) / 0.25));
    double narrow = kCap * kCell;
    size_t before = SIZE_MAX;
    for (int k = 0; k <= n; ++k) {
        int i, j;
        if (!cell(a + (b - a) * (double(k) / n), i, j)) return false;
        const size_t c = at(i, j);
        if (!open[c] || (soft && taken[c])) return false;
        if (before != SIZE_MAX && dabs(double(h[c]) - double(h[before])) > (deck[c] != deck[before] ? kHop : 1.5 * kStep)) return false;
        before = c;
        narrow = dmin(narrow, room[c] * kCell);
    }
    if (least) *least = narrow;
    return true;
}
// Un rectangle libre, marge comprise, sur un sol presque plat.
bool Surveyor::vacant(V2 p, double yaw, double w, double d, double margin, double max_rise) const {
    double lo = 1e9, hi = -1e9;
    const double hx = w / 2 + margin, hy = d / 2 + margin;
    for (double y = -hy; y <= hy + 1e-9; y += dmin(kCell, hy)) for (double x = -hx; x <= hx + 1e-9; x += dmin(kCell, hx)) {
        int i, j;
        if (!cell(place(p, yaw, x, y), i, j) || !open[at(i, j)] || taken[at(i, j)]) return false;
        lo = dmin(lo, double(h[at(i, j)])); hi = dmax(hi, double(h[at(i, j)]));
    }
    return hi - lo <= max_rise;
}
void Surveyor::take(V2 p, double yaw, double w, double d, double margin) {
    const Solid box{p, 0, w, d, yaw, 0, 0};
    const double reach = 0.5 * hypot2(w, d) + margin + kCell;
    int i0, j0, i1, j1;
    cell({p.x - reach, p.y - reach}, i0, j0); cell({p.x + reach, p.y + reach}, i1, j1);
    for (int j = std::max(0, j0); j <= std::min(ny - 1, j1); ++j) for (int i = std::max(0, i0); i <= std::min(nx - 1, i1); ++i) if (gap_to(box, where(i, j)) <= margin) taken[at(i, j)] = 1;
}
void Surveyor::take(V2 p, double r) {
    int i0, j0, i1, j1;
    cell({p.x - r, p.y - r}, i0, j0); cell({p.x + r, p.y + r}, i1, j1);
    for (int j = std::max(0, j0); j <= std::min(ny - 1, j1); ++j) for (int i = std::max(0, i0); i <= std::min(nx - 1, i1); ++i) if (dist(where(i, j), p) <= r) taken[at(i, j)] = 1;
}

// ---- Ce que chaque module bâti permet de faire ----

void Surveyor::furniture() {
    const auto& all = order.pieces;
    std::vector<int> houses;
    for (size_t k = 0; k < all.size(); ++k) if (Part(all[k].kind) == Part::House && !(all[k].variant & 1)) houses.push_back(int(k));
    // Les boutiques prennent les maisons les plus proches de la place, dans l'ordre demandé.
    std::vector<int> central = houses;
    std::sort(central.begin(), central.end(), [&](int a, int b) {
        const double da = dist({all[size_t(a)].x, all[size_t(a)].y}, order.centre), db = dist({all[size_t(b)].x, all[size_t(b)].y}, order.centre);
        return da != db ? da < db : a < b;
    });
    std::vector<std::string> shop_of(all.size());
    size_t given = 0;
    for (int k : central) {
        if (given >= order.shops.size()) break;
        const Piece& q = all[size_t(k)];
        const V2 front = place({q.x, q.y}, q.yaw, ((q.variant >> 1) & 1) ? -0.2 * double(q.sx) : 0.18 * double(q.sx), double(q.sy) / 2 + 0.6);
        bool reach = false;
        for (double a : {0.0, 0.4, 0.8}) reach = reach || walkable(place(front, q.yaw, 0, a));
        if (reach) shop_of[size_t(k)] = order.shops[given++];
    }
    for (int k : houses) {
        const Piece& q = all[size_t(k)];
        const V2 o{q.x, q.y};
        const double w = q.sx, d = q.sy, yaw = q.yaw, door = ((q.variant >> 1) & 1) ? -0.2 * w : 0.18 * w, front = d / 2 + 0.55;
        const std::string& shop = shop_of[size_t(k)];
        Draft home;
        home.kind = Kind::Home; home.piece = k; home.yaw = yaw + kPi / 2; home.size = std::max(1, int(double(q.sz) / 3.05 + 0.4));
        home.p = place(o, yaw, door, d / 2);
        const double step = shop.empty() ? 0 : (door > 0 ? -1.1 : 1.1);
        home.seats.push_back({place(o, yaw, door + step, front), yaw - kPi / 2, Role::Door});
        const double left = -0.4 * w, right = 0.42 * w;
        for (double x : {left, right}) if (dabs(x - door) > 1) home.seats.push_back({place(o, yaw, x, front - 0.05), yaw + kPi / 2, Role::Any});
        drafts.push_back(home);
        if (!shop.empty()) {
            Draft s;
            s.kind = Kind::Shop; s.tag = shop; s.piece = k; s.yaw = home.yaw; s.p = home.p; s.size = home.size;
            s.seats.push_back({place(o, yaw, door, front), yaw - kPi / 2, Role::Door});
            s.seats.push_back({place(o, yaw, door, front + 0.5), yaw + kPi / 2, Role::Keep});
            // La terrasse : quatre tabourets deux par deux, là où la rue laisse la place.
            for (double x : {-0.42 * w, 0.42 * w}) for (double e : {-0.55, 0.55}) {
                const V2 p = place(o, yaw, x + e, d / 2 + 1.7);
                if (dabs(x + e - door) < 1) continue;
                s.seats.push_back({p, yaw + (e < 0 ? 0 : kPi), Role::Front});
            }
            drafts.push_back(s);
        } else if (key(order.seed, 9101, k) % 3 == 0) {
            Draft s;
            s.kind = Kind::Shelter; s.roof = true; s.piece = k; s.yaw = home.yaw; s.p = home.p;
            for (double x : {door + (door > 0 ? -1.2 : 1.2), door + (door > 0 ? -1.9 : 1.9)}) s.seats.push_back({place(o, yaw, x, d / 2 + 0.5), yaw + kPi / 2, Role::Any});
            drafts.push_back(s);
        }
    }
    int crates = 0;
    std::vector<uint8_t> stacked(all.size(), 0);
    for (size_t k = 0; k < all.size(); ++k) {
        const Piece& q = all[k];
        const V2 o{q.x, q.y};
        const double w = q.sx, d = q.sy, yaw = q.yaw;
        Draft s;
        s.piece = int(k); s.p = o; s.yaw = yaw;
        switch (Part(q.kind)) {
            case Part::Stall: {
                bool counter = false;                      // l'étal d'un guichet se tient plus bas, avec son nom
                for (auto& c : order.counters) counter = counter || dist(c.p, o) < 0.5;
                if (counter) break;
                s.kind = Kind::Stall; s.roof = true; s.p = place(o, yaw, 0, 0.16 * d);
                s.seats.push_back({place(o, yaw, 0, -d / 2 - 0.5), yaw + kPi / 2, Role::Keep});
                for (double x : {0.0, -0.95, 0.95}) s.seats.push_back({place(o, yaw, x, d / 2 + 0.6), yaw - kPi / 2, Role::Front});
                break;
            }
            case Part::Bench: {
                s.kind = Kind::Bench; s.lenient = true;
                // Un banc sans dossier : on s'assoit du côté de la place, ou face au large quand il est au bord.
                const V2 side = place({0, 0}, yaw, 0, 1);
                const double to = dot(order.centre - o, side) >= 0 ? 1 : -1;
                for (double x : {-0.62, 0.62, 0.0}) s.seats.push_back({place(o, yaw, x, 0.08 * to), yaw + to * kPi / 2, Role::Any});
                s.yaw = yaw + to * kPi / 2;
                break;
            }
            case Part::Well:
                s.kind = Kind::Well;
                for (int e = 0; e < 5; ++e) { const V2 p = o + polar(e * kTau / 5 + 0.3, w / 2 + 0.6); s.seats.push_back({p, toward(p, o), Role::Any}); }
                break;
            case Part::Lamp:
                s.kind = Kind::Lamp;
                for (int e = 0; e < 4 && s.seats.empty(); ++e) { const V2 p = place(o, yaw + e * kPi / 2, 0.95, 0); if (walkable(p)) s.seats.push_back({p, toward(p, o), Role::Any}); }
                break;
            case Part::Dock: {
                s.kind = Kind::Dock;
                s.seats.push_back({place(o, yaw, w / 2 - 1.1, -0.7), yaw, Role::Any});
                s.seats.push_back({place(o, yaw, w / 2 - 1.1, 0.7), yaw, Role::Any});
                s.seats.push_back({place(o, yaw, w / 2 - 6, d / 2 - 0.6), yaw + kPi / 2, Role::Any});
                s.seats.push_back({place(o, yaw, w / 2 - 8.5, -d / 2 + 0.6), yaw - kPi / 2, Role::Any});
                break;
            }
            case Part::Boat: {
                s.kind = Kind::Boat;
                for (size_t e = 0; e < all.size() && s.seats.empty(); ++e) {
                    if (Part(all[e].kind) != Part::Dock) continue;
                    double sn, cs;
                    sincos(double(all[e].yaw), sn, cs);
                    const V2 v = o - V2{all[e].x, all[e].y};
                    const double x = v.x * cs + v.y * sn, y = v.y * cs - v.x * sn;
                    if (dabs(x) > double(all[e].sx) / 2 || dabs(y) > 7) continue;
                    const double sx = double(all[e].sx) / 2 - 1.2, side = y > 0 ? 1 : -1;
                    for (double t : {-0.8, 0.8}) s.seats.push_back({place({all[e].x, all[e].y}, all[e].yaw, clamp(x + t, -sx, sx), side * (double(all[e].sy) / 2 - 0.55)), double(all[e].yaw) + side * kPi / 2, Role::Any});
                }
                break;
            }
            case Part::Crate: {
                if (stacked[k]) break;
                // Les caisses voisines font une seule pile.
                V2 mid = o;
                int n = 1;
                for (size_t e = k + 1; e < all.size(); ++e) if (Part(all[e].kind) == Part::Crate && !stacked[e] && dist(o, {all[e].x, all[e].y}) < 2.6) { stacked[e] = 1; mid = mid + V2{all[e].x, all[e].y}; ++n; }
                if (++crates > 14) break;
                s.kind = Kind::Crate; s.p = mid * (1.0 / n); s.size = n;
                for (int e = 0; e < 8 && s.seats.size() < 3; ++e) { const V2 p = o + polar(e * kTau / 8 + yaw, 0.5 * hypot2(w, d) + 0.6); if (walkable(p) && gap(p, 1) > 0.4) s.seats.push_back({p, toward(p, o), Role::Any}); }
                break;
            }
            case Part::Mast: case Part::Anchor:
                s.kind = Kind::Mast; s.tag = Part(q.kind) == Part::Anchor ? "anchor" : "mast";
                for (int e = 0; e < 8 && s.seats.size() < 3; ++e) { const V2 p = o + polar(e * kTau / 8, (Part(q.kind) == Part::Anchor ? 0.5 * hypot2(w, d) : w / 2) + 0.65); if (walkable(p)) s.seats.push_back({p, toward(p, o), Role::Any}); }
                break;
            case Part::Sign:
                s.kind = Kind::Sign;
                for (double t : {-0.45, 0.45}) s.seats.push_back({place(o, yaw, t, 1.0), yaw - kPi / 2, Role::Any});
                break;
            case Part::Brazier: case Part::Kiln:
                s.kind = Kind::Hearth;
                for (int e = 0; e < 5; ++e) { const V2 p = o + polar(e * kTau / 5, 0.5 * dmax(w, d) + 0.9); s.seats.push_back({p, toward(p, o), Role::Any}); }
                break;
            case Part::Tent:
                s.kind = Kind::Shelter; s.roof = true;
                for (double t : {-0.5, 0.5}) s.seats.push_back({place(o, yaw, w / 2 + 0.6, t), yaw, Role::Any});
                break;
            default: break;
        }
        if (!s.seats.empty()) drafts.push_back(s);
    }
    for (auto& c : order.counters) {
        Draft s;
        s.kind = Kind::Shop; s.tag = c.tag; s.p = c.p; s.yaw = c.yaw + kPi / 2;
        for (double x : {0.0, -1.0, 1.0}) s.seats.push_back({place(c.p, c.yaw, x, 1.8), c.yaw - kPi / 2, Role::Front});
        s.seats.push_back({place(c.p, c.yaw, 0, -1.75), c.yaw + kPi / 2, Role::Keep});
        drafts.push_back(s);
    }
    for (auto& s : drafts) for (auto& t : s.seats) if (walkable(t.p)) take(t.p, 0.45);
}

// ---- Les places à ciel ouvert : rondes, cercles de parole, points de vue ----

void Surveyor::openings() {
    struct Spotting { double score; int i, j; };
    std::vector<Spotting> wide;
    for (int j = 1; j < ny - 1; ++j) for (int i = 1; i < nx - 1; ++i) {
        const size_t k = at(i, j);
        if (!open[k] || room[k] < 5) continue;
        const double away = dist(where(i, j), order.centre);
        if (away > order.r + 30) continue;
        wide.push_back({room[k] * 4.0 - away * 0.12 + unit(salt(i, j)) * 1.5, i, j});
    }
    std::sort(wide.begin(), wide.end(), [](const Spotting& a, const Spotting& b) { return a.score != b.score ? a.score > b.score : (a.j != b.j ? a.j < b.j : a.i < b.i); });
    auto level = [&](V2 p, double r) {                     // le sol d'un disque : libre, et presque plat
        double lo = 1e9, hi = -1e9;
        for (double y = -r; y <= r; y += kCell) for (double x = -r; x <= r; x += kCell) {
            if (x * x + y * y > r * r) continue;
            int i, j;
            if (!cell({p.x + x, p.y + y}, i, j) || !open[at(i, j)] || taken[at(i, j)]) return false;
            lo = dmin(lo, double(h[at(i, j)])); hi = dmax(hi, double(h[at(i, j)]));
        }
        return hi - lo < 0.22 * r + 0.2;
    };
    // Une grande ronde pour danser, une petite pour jouer.
    int rings = 0;
    std::vector<V2> centres;
    for (double r : {4.2, 3.4, 2.7, 2.7}) {
        if (rings >= 2) break;
        for (auto& c : wide) {
            const V2 p = where(c.i, c.j);
            bool far = true;
            for (auto& q : centres) far = far && dist(p, q) > 16;
            if (!far || !level(p, r + 1.6)) continue;
            Draft s;
            s.kind = Kind::Ring; s.tag = rings ? "play" : "dance"; s.p = p; s.radius = r;
            const int n = r > 3 ? 10 : 6;
            for (int e = 0; e < n; ++e) s.seats.push_back({p + polar(e * kTau / n, r), e * kTau / n + kPi / 2, Role::Any});
            for (int e = 0; e < 8; ++e) { const V2 q = p + polar((e + 0.5) * kTau / 8, r + 1.1); s.seats.push_back({q, toward(q, p), Role::Front}); }
            drafts.push_back(s);
            take(p, r + 1.5);
            centres.push_back(p);
            ++rings;
            break;
        }
    }
    int circles = 0;
    std::vector<V2> talks;
    const int wanted = std::min(12, 4 + int(order.r / 9));
    for (auto& c : wide) {
        if (circles >= wanted) break;
        const V2 p = where(c.i, c.j);
        bool far = true;
        for (auto& q : talks) far = far && dist(p, q) > 8.5;
        if (!far || !level(p, 1.9)) continue;
        Draft s;
        s.kind = Kind::Circle; s.p = p; s.radius = 0.8;
        const double first = unit(salt(c.i, c.j + 77)) * kTau;
        for (int e = 0; e < 4; ++e) { const V2 q = p + polar(first + e * kTau / 4, 0.8); s.seats.push_back({q, toward(q, p), Role::Any}); }
        drafts.push_back(s);
        take(p, 1.35);
        talks.push_back(p);
        ++circles;
    }
    // Le bord du monde : là où, trois mètres plus loin, il n'y a plus que l'eau ou le vide.
    std::vector<V2> views;
    std::vector<Spotting> rim;
    for (int j = 2; j < ny - 2; ++j) for (int i = 2; i < nx - 2; ++i) if (open[at(i, j)] && room[at(i, j)] == 1 && !taken[at(i, j)]) rim.push_back({unit(salt(i, j + 5000)), i, j});
    std::sort(rim.begin(), rim.end(), [](const Spotting& a, const Spotting& b) { return a.score != b.score ? a.score > b.score : (a.j != b.j ? a.j < b.j : a.i < b.i); });
    for (auto& c : rim) {
        if (views.size() >= 12) break;
        const V2 p = where(c.i, c.j);
        if (dist(p, order.centre) > order.r + 70) continue;
        bool far = true;
        for (auto& q : views) far = far && dist(p, q) > 13;
        if (!far) continue;
        double best = 0, yaw = 0;
        for (int d = 0; d < 16; ++d) {
            double empty = 0;
            for (double a = 1.5; a <= 13; a += 1) {
                int x, y;
                const V2 q = p + polar(d * kTau / 16, a);
                if (!cell(q, x, y) || double(h[at(x, y)]) < -1e8) empty += 1; else if (a < 4) break;
            }
            if (empty > best) { best = empty; yaw = d * kTau / 16; }
        }
        if (best < 9 || gap(p + polar(yaw, 2), 3) < 0.6 || jeu(p - polar(yaw, 2)) < 1.5) continue;   // jamais en travers d'un ponton
        Draft s;
        s.kind = Kind::View; s.p = p + polar(yaw, 12); s.yaw = yaw;
        for (double e : {-0.45, 0.45}) { const V2 q = place(p, yaw, 0, e); if (walkable(q)) s.seats.push_back({q, yaw, Role::Any}); }
        if (s.seats.size() < 2) continue;
        drafts.push_back(s);
        take(p, 0.9);
        views.push_back(p);
    }
    // Cours et coins de maison : lessive, bois à fendre, plates-bandes.
    int yards = 0;
    for (size_t k = 0; k < order.pieces.size() && yards < 16; ++k) {
        const Piece& q = order.pieces[k];
        if (Part(q.kind) != Part::House || (q.variant & 1)) continue;
        const uint64_t dice = key(order.seed, 9102, int64_t(k));
        for (int e = 0; e < 3; ++e) {
            const int side = int((dice + uint64_t(e)) % 3);    // à gauche, à droite, derrière
            const V2 p = side == 2 ? place({q.x, q.y}, q.yaw, 0, -double(q.sy) / 2 - 1.75) : place({q.x, q.y}, q.yaw, (side ? 1 : -1) * (double(q.sx) / 2 + 1.75), 0);
            const double yaw = double(q.yaw) + (side == 2 ? 0 : kPi / 2);
            if (!vacant(p, yaw, 2.6, 1.6, 0.5, 0.7)) continue;
            Draft s;
            static const char* const kinds[] = {"laundry", "wood", "garden"};
            s.kind = Kind::Yard; s.tag = kinds[(dice >> 8) % 3]; s.p = p; s.yaw = yaw; s.piece = int(k);
            for (double x : {-0.7, 0.7}) s.seats.push_back({place(p, yaw, x, 0.75), yaw - kPi / 2, Role::Any});
            drafts.push_back(s);
            take(p, yaw, 2.6, 1.6, 0.3);
            ++yards;
            break;
        }
    }
}

// ---- Là où la ville pourra changer ----

void Surveyor::lots() {
    struct Wish { const char* tag; int count; double w, d, margin, rise, near_lo, near_hi, apart; };
    const double r = order.r;
    static constexpr int kHouse = 0;
    const Wish wishes[] = {
        {"house", 6, 7.6, 6.8, 1.1, 1.3, 0.4 * r, r + 60, 15}, {"stall", 5, 3, 2, 1.0, 0.7, 8, 0.75 * r, 9}, {"garden", 5, 4.2, 3, 0.9, 0.9, 0.35 * r, r + 40, 11},
        {"bench", 7, 2, 0.6, 0.9, 0.5, 6, r + 25, 12}, {"lamp", 8, 0.4, 0.4, 0.8, 0.5, 0.3 * r, r + 60, 17}, {"mast", 3, 0.8, 0.8, 1.0, 0.6, 8, r + 10, 22}, {"sign", 3, 0.5, 0.5, 0.9, 0.6, 0.5 * r, r + 40, 25},
    };
    std::vector<V2> cells;
    for (int j = 0; j < ny; j += 2) for (int i = 0; i < nx; i += 2) if (open[at(i, j)] && !taken[at(i, j)] && room[at(i, j)] >= 1) cells.push_back(where(i, j));
    // Les lieux déjà là attirent leurs semblables : on bâtit près des maisons, on éclaire là où il fait noir.
    std::vector<V2> houses, lamps;
    for (auto& q : order.pieces) { if (Part(q.kind) == Part::House) houses.push_back({q.x, q.y}); if (Part(q.kind) == Part::Lamp) lamps.push_back({q.x, q.y}); }
    int index = 0;
    for (auto& wish : wishes) {
        struct Bid { double score; V2 p; double yaw; };
        std::vector<Bid> bids;
        for (size_t c = 0; c < cells.size(); ++c) {
            const V2 p = cells[c];
            const double away = dist(p, order.centre);
            if (away < wish.near_lo || away > wish.near_hi || jeu(p) < dmin(4, 0.5 * dmin(wish.w, wish.d) + wish.margin) - 0.8) continue;
            double near_house = 1e9, near_lamp = 1e9;
            for (auto& q : houses) near_house = dmin(near_house, dist(p, q));
            if (near_house > 26) continue;
            double score = unit(salt(int64_t(c), 40 + index)) * 6;
            if (wish.tag[0] == 'l') { for (auto& q : lamps) near_lamp = dmin(near_lamp, dist(p, q)); if (near_lamp < 13) continue; score += dmin(near_lamp, 30) * 0.3 - near_house * 0.2; }
            else if (index == kHouse || wish.tag[0] == 'g') score -= near_house * 0.35;
            else score -= away * 0.08;
            bids.push_back({score, p, toward(p, order.centre) - kPi / 2});
        }
        std::sort(bids.begin(), bids.end(), [](const Bid& a, const Bid& b) { return a.score != b.score ? a.score > b.score : (a.p.y != b.p.y ? a.p.y < b.p.y : a.p.x < b.p.x); });
        int placed = 0;
        std::vector<V2> mine;
        for (auto& b : bids) {
            if (placed >= wish.count) break;
            bool far = true;
            for (auto& q : mine) far = far && dist(b.p, q) > wish.apart;
            if (!far) continue;
            // Quatre orientations : la façade vers la place d'abord, puis les autres.
            for (int e = 0; e < 4; ++e) {
                const double yaw = b.yaw + (e == 1 ? 0.5 : e == 2 ? -0.5 : 0) * kPi + (e == 3 ? kPi : 0);
                if (!vacant(b.p, yaw, wish.w, wish.d, wish.margin, wish.rise)) continue;
                Draft s;
                s.kind = Kind::Lot; s.tag = wish.tag; s.p = b.p; s.yaw = yaw; s.size = int(wish.w * wish.d * 100);
                // L'équipe travaille autour : devant d'abord, puis sur les côtés.
                const double hx = wish.w / 2 + 0.55, hy = wish.d / 2 + 0.55;
                std::vector<V2> around{{0, hy}, {hx, 0}, {-hx, 0}, {0, -hy}};
                if (index == kHouse) around = {{0.18 * wish.w, hy}, {-0.3 * wish.w, hy}, {hx, 0.2 * wish.d}, {-hx, -0.2 * wish.d}, {0.25 * wish.w, -hy}, {-0.25 * wish.w, -hy}};
                for (auto& q : around) { const V2 at_p = place(b.p, yaw, q.x, q.y); if (walkable(at_p)) s.seats.push_back({at_p, dabs(q.x) > wish.w / 2 ? yaw + (q.x > 0 ? kPi : 0) : yaw + (q.y > 0 ? -kPi / 2 : kPi / 2), Role::Any}); }
                if (s.seats.size() < 2) continue;
                drafts.push_back(s);
                promise(int(drafts.size()) - 1, wish.w, wish.d);
                take(b.p, yaw, wish.w, wish.d, dmin(0.75, wish.margin));
                mine.push_back(b.p);
                ++placed;
                break;
            }
        }
        ++index;
    }
}

// Ce que le terrain deviendra : les places où l'on s'assoira, vendra, dormira une fois l'ouvrage fini.
void Surveyor::promise(int lot, double w, double d) {
    const V2 o = drafts[size_t(lot)].p;
    const double yaw = drafts[size_t(lot)].yaw;
    const std::string tag = drafts[size_t(lot)].tag;
    Draft s;
    s.needs = lot; s.p = o; s.yaw = yaw;
    if (tag == "house") {
        s.kind = Kind::Home; s.yaw = yaw + kPi / 2; s.size = 2; s.p = place(o, yaw, 0.18 * w, d / 2);
        s.seats.push_back({place(o, yaw, 0.18 * w, d / 2 + 0.55), yaw - kPi / 2, Role::Door});
        s.seats.push_back({place(o, yaw, -0.4 * w, d / 2 + 0.5), yaw + kPi / 2, Role::Any});
    } else if (tag == "stall") {
        s.kind = Kind::Stall; s.roof = true; s.p = place(o, yaw, 0, 0.16 * d);
        s.seats.push_back({place(o, yaw, 0, -d / 2 - 0.5), yaw + kPi / 2, Role::Keep});
        for (double x : {0.0, -0.95, 0.95}) s.seats.push_back({place(o, yaw, x, d / 2 + 0.6), yaw - kPi / 2, Role::Front});
    } else if (tag == "bench") {
        s.kind = Kind::Bench; s.lenient = true; s.yaw = yaw + kPi / 2;
        for (double x : {-0.62, 0.62, 0.0}) s.seats.push_back({place(o, yaw, x, 0.08), yaw + kPi / 2, Role::Any});
    } else if (tag == "garden") {
        s.kind = Kind::Yard; s.tag = "garden";
        for (double x : {-0.9, 0.9}) s.seats.push_back({place(o, yaw, x, d / 2 + 0.55), yaw - kPi / 2, Role::Any});
    } else {
        s.kind = tag == "lamp" ? Kind::Lamp : tag == "mast" ? Kind::Mast : Kind::Sign;
        if (tag == "mast") s.tag = "mast";
        for (double x : {0.95, -0.95}) { const V2 p = tag == "sign" ? place(o, yaw, x * 0.5, 1) : place(o, yaw, 0, x); s.seats.push_back({p, toward(p, o), Role::Any}); }
    }
    drafts.push_back(s);
}

void Surveyor::exits() {
    // Une route quitte la ville là où les maisons s'arrêtent, au plus loin où le relevé la suit encore.
    for (auto& e : order.exits) {
        double along = 0, best = -1;
        V2 p, ahead;
        for (size_t k = 0; k + 1 < e.pts.size(); ++k) {
            const V2 a{e.pts[k].x, e.pts[k].y}, b{e.pts[k + 1].x, e.pts[k + 1].y};
            if (k && walkable(a) && dist(a, order.centre) > 12) { best = along; p = a; ahead = unit_of(b - a); }
            along += hypot2(dist(a, b), 0);
            if (along > order.r + 48) break;
        }
        if (best < 0) continue;
        // Deux routes qui partent ensemble passent la même porte : son étiquette les nomme toutes.
        Draft* shared = nullptr;
        for (auto& d : drafts) if (d.kind == Kind::Gate && dist(d.seats[0].p, p) < 9) shared = &d;
        if (shared) { shared->tag += "|" + e.road; continue; }
        Draft s;
        s.kind = Kind::Gate; s.tag = e.road; s.p = p + ahead * 8; s.yaw = datan2(ahead.y, ahead.x); s.size = int(best * 10);
        s.seats.push_back({p, s.yaw, Role::Front});
        for (double side : {-1.0, 1.0}) for (double a : {1.9, 2.6, 1.3}) { const V2 q = place(p, s.yaw, -0.6, side * a); if (walkable(q) && gap(q, 1) > 0.35) { s.seats.push_back({q, s.yaw + (side > 0 ? -0.35 : 0.35), Role::Keep}); break; } }
        drafts.push_back(s);
    }
    for (auto& d : order.doors) {
        Draft s;
        s.kind = Kind::Gate; s.tag = d.tag; s.p = d.p; s.yaw = toward(d.inward, d.p);
        const V2 in = unit_of(d.inward - d.p);
        V2 p = d.p;
        for (double a = 1; a < 9 && !walkable(p); a += 0.5) p = d.p + in * a;
        if (!walkable(p)) continue;
        s.seats.push_back({p, s.yaw, Role::Front});
        for (double side : {-1.8, 1.8}) { const V2 q = place(p, s.yaw, -0.8, side); if (walkable(q)) s.seats.push_back({q, s.yaw, Role::Keep}); }
        drafts.push_back(s);
    }
}

// ---- Le réseau ----

int Surveyor::near_node(V2 p, double reach, const std::vector<int32_t>* kept) const {
    int best = -1;
    double d = reach;
    const int i0 = std::max(0, int((p.x - reach - order.lo.x) / 8)), i1 = std::min(bx - 1, int((p.x + reach - order.lo.x) / 8));
    const int j0 = std::max(0, int((p.y - reach - order.lo.y) / 8)), j1 = std::min(by - 1, int((p.y + reach - order.lo.y) / 8));
    for (int j = j0; j <= j1; ++j) for (int i = i0; i <= i1; ++i) for (uint32_t n : bins[size_t(j) * size_t(bx) + size_t(i)]) {
        if (kept && (*kept)[n] < 0) continue;
        const V2 q{nodes[n].p.x / 1000.0, nodes[n].p.y / 1000.0};
        const double far = dist(p, q);
        if (far < d && sight(q, p, false)) { d = far; best = int(n); }
    }
    return best;
}
int Surveyor::add_node(V2 p, bool force) {
    int i, j;
    if (!cell(p, i, j) || !open[at(i, j)] || (!force && taken[at(i, j)])) return -1;
    const V2 q = where(i, j);
    nodes.push_back({{mm(q.x), mm(q.y), mm(double(h[at(i, j)]))}, int32_t(room[at(i, j)] * kCell * 1000)});
    bins[size_t(int((q.y - order.lo.y) / 8)) * size_t(bx) + size_t(int((q.x - order.lo.x) / 8))].push_back(uint32_t(nodes.size() - 1));
    return int(nodes.size()) - 1;
}

void Surveyor::lay_nodes() {
    bx = int((order.hi.x - order.lo.x) / 8) + 1; by = int((order.hi.y - order.lo.y) / 8) + 1;
    bins.assign(size_t(bx) * size_t(by), {});
    // Le milieu des rues d'abord : les cases au plus grand jeu, espacées selon la place qu'elles ont.
    struct Seed { int room; uint64_t dice; int i, j; };
    std::vector<Seed> seeds;
    std::vector<uint8_t> lived(h.size(), 0);               // à moins de treize mètres de quelque chose
    auto live = [&](V2 p, double r) {
        int i0, j0, i1, j1;
        cell({p.x - r, p.y - r}, i0, j0); cell({p.x + r, p.y + r}, i1, j1);
        for (int j = std::max(0, j0); j <= std::min(ny - 1, j1); ++j) for (int i = std::max(0, i0); i <= std::min(nx - 1, i1); ++i) if (dist(where(i, j), p) < r) lived[at(i, j)] = 1;
    };
    for (auto& q : order.pieces) live({q.x, q.y}, 13);
    for (auto& d : drafts) live(d.p, 9);
    for (auto& e : order.exits) for (auto& p : e.pts) if (dist({p.x, p.y}, order.centre) < order.r + 60) live({p.x, p.y}, 7);
    for (int j = 0; j < ny; ++j) for (int i = 0; i < nx; ++i) if (open[at(i, j)] && !taken[at(i, j)] && lived[at(i, j)]) seeds.push_back({std::min<int>(8, room[at(i, j)]), salt(i, j + 100000), i, j});
    std::sort(seeds.begin(), seeds.end(), [](const Seed& a, const Seed& b) { return a.room != b.room ? a.room > b.room : a.dice < b.dice; });
    for (auto& s : seeds) {
        const V2 p = where(s.i, s.j);
        const double apart = 2.3 + 0.42 * s.room;
        bool far = true;
        const int i0 = std::max(0, int((p.x - apart - order.lo.x) / 8)), i1 = std::min(bx - 1, int((p.x + apart - order.lo.x) / 8));
        const int j0 = std::max(0, int((p.y - apart - order.lo.y) / 8)), j1 = std::min(by - 1, int((p.y + apart - order.lo.y) / 8));
        for (int j = j0; j <= j1 && far; ++j) for (int i = i0; i <= i1 && far; ++i) for (uint32_t n : bins[size_t(j) * size_t(bx) + size_t(i)])
            if (dist(p, {nodes[n].p.x / 1000.0, nodes[n].p.y / 1000.0}) < apart) { far = false; break; }
        if (far) add_node(p, false);
    }
}

void Surveyor::lay_edges() {
    // Toutes les droites praticables de moins de quatorze mètres, de la plus courte à la plus longue. On n'en garde une que si
    // elle épargne un vrai détour : le réseau reste clairsemé, et aucun trajet ne dépasse le plus court de plus d'un dixième.
    struct Line { int32_t a, b; int64_t length; double room; };
    std::vector<Line> lines;
    for (size_t a = 0; a < nodes.size(); ++a) {
        const V2 p{nodes[a].p.x / 1000.0, nodes[a].p.y / 1000.0};
        const int i0 = std::max(0, int((p.x - 14 - order.lo.x) / 8)), i1 = std::min(bx - 1, int((p.x + 14 - order.lo.x) / 8));
        const int j0 = std::max(0, int((p.y - 14 - order.lo.y) / 8)), j1 = std::min(by - 1, int((p.y + 14 - order.lo.y) / 8));
        for (int j = j0; j <= j1; ++j) for (int i = i0; i <= i1; ++i) for (uint32_t b : bins[size_t(j) * size_t(bx) + size_t(i)]) {
            if (b <= a) continue;
            const V2 q{nodes[b].p.x / 1000.0, nodes[b].p.y / 1000.0};
            double least = 0;
            if (dist(p, q) > 14 || !sight(p, q, true, &least)) continue;
            lines.push_back({int32_t(a), int32_t(b), span(nodes[a].p, nodes[b].p), least});
        }
    }
    std::sort(lines.begin(), lines.end(), [](const Line& x, const Line& y) { return x.length != y.length ? x.length < y.length : (x.a != y.a ? x.a < y.a : x.b < y.b); });
    std::vector<std::vector<std::pair<int32_t, int64_t>>> next(nodes.size());
    std::vector<int64_t> d(nodes.size(), INT64_MAX);
    std::vector<int32_t> touched;
    std::vector<std::pair<int64_t, int32_t>> heap;
    const auto later = [](const std::pair<int64_t, int32_t>& x, const std::pair<int64_t, int32_t>& y) { return x > y; };
    for (auto& l : lines) {
        const int64_t limit = l.length * 111 / 100;
        for (int32_t t : touched) d[size_t(t)] = INT64_MAX;
        touched.assign(1, l.a);
        heap.assign(1, {0, l.a});
        d[size_t(l.a)] = 0;
        bool known = false;
        while (!heap.empty() && !known) {
            std::pop_heap(heap.begin(), heap.end(), later);
            const auto [far, n] = heap.back();
            heap.pop_back();
            if (far != d[size_t(n)]) continue;
            if (n == l.b) { known = true; break; }
            for (auto& e : next[size_t(n)]) {
                const int64_t through = far + e.second;
                if (through > limit || through >= d[size_t(e.first)]) continue;
                if (d[size_t(e.first)] == INT64_MAX) touched.push_back(e.first);
                d[size_t(e.first)] = through;
                heap.push_back({through, e.first});
                std::push_heap(heap.begin(), heap.end(), later);
            }
        }
        if (known || next[size_t(l.a)].size() > 11 || next[size_t(l.b)].size() > 11) continue;
        next[size_t(l.a)].push_back({l.b, l.length});
        next[size_t(l.b)].push_back({l.a, l.length});
        // Le jeu d'une rue compte aussi les meubles à venir : on ne longe pas un chantier de trop près.
        const V2 p{nodes[size_t(l.a)].p.x / 1000.0, nodes[size_t(l.a)].p.y / 1000.0}, q{nodes[size_t(l.b)].p.x / 1000.0, nodes[size_t(l.b)].p.y / 1000.0}, n{-(q.y - p.y) / dmax(0.1, dist(p, q)), (q.x - p.x) / dmax(0.1, dist(p, q))};
        double half = dmin(1.2, l.room);
        for (bool shut = true; shut && half > 0.05;) {
            shut = false;
            for (double t = 0; t <= 1.0001 && !shut; t += 0.1) for (double s : {-1.0, 1.0}) { int i, j; const V2 e = p + (q - p) * t + n * (s * half); if (!cell(e, i, j) || !open[at(i, j)] || taken[at(i, j)]) { shut = true; break; } }
            if (shut) half -= 0.2;
        }
        lay(l.a, l.b, int32_t(dmax(0, half) * 1000), 0);
    }
}
// Un lien suit le terrain : là où la droite s'en écarte de plus de vingt-cinq centimètres, un nœud de plus.
void Surveyor::lay(int32_t a, int32_t b, int32_t half, int depth) {
    const P3 p = nodes[size_t(a)].p, q = nodes[size_t(b)].p;
    const int64_t l = span(p, q);
    double worst = 0.25, where_t = 0;
    for (double t = 0.1; t < 0.95 && l > 1200 && depth < 5; t += 0.1) {
        const double z = height({mix(p.x, q.x, t) / 1000, mix(p.y, q.y, t) / 1000}), off = dabs(z - mix(p.z, q.z, t) / 1000);
        if (z > -1e8 && off > worst) { worst = off; where_t = t; }
    }
    if (where_t <= 0) { edges.push_back({a, b, int32_t(l), half}); return; }
    const V2 m{mix(p.x, q.x, where_t) / 1000, mix(p.y, q.y, where_t) / 1000};
    nodes.push_back({{mm(m.x), mm(m.y), mm(height(m))}, half});
    const int32_t n = int32_t(nodes.size()) - 1;
    bins[size_t(int((m.y - order.lo.y) / 8)) * size_t(bx) + size_t(int((m.x - order.lo.x) / 8))].push_back(uint32_t(n));
    lay(a, n, half, depth + 1);
    lay(n, b, half, depth + 1);
}

// Numérote les morceaux du réseau et rend celui qui a le plus de nœuds.
int32_t Surveyor::groups(std::vector<int32_t>& group) const {
    std::vector<std::vector<int32_t>> next(nodes.size());
    for (auto& e : edges) { next[size_t(e.a)].push_back(e.b); next[size_t(e.b)].push_back(e.a); }
    group.assign(nodes.size(), -1);
    int32_t count = 0, best = -1;
    size_t most = 0;
    for (size_t n = 0; n < nodes.size(); ++n) {
        if (group[n] >= 0) continue;
        std::vector<int32_t> queue{int32_t(n)};
        group[n] = count;
        for (size_t q = 0; q < queue.size(); ++q) for (int32_t m : next[size_t(queue[q])]) if (group[size_t(m)] < 0) { group[size_t(m)] = count; queue.push_back(m); }
        if (queue.size() > most) { most = queue.size(); best = count; }
        ++count;
    }
    return best;
}
// Une rampe nue ou un long ponton n'ont rien autour d'eux, donc pas de nœuds : on va chercher, case par case, les morceaux du
// réseau qui restent à part, et l'on pose des nœuds le long du chemin trouvé.
void Surveyor::join() {
    std::vector<int32_t> group, from(open.size()), node_at(open.size());
    for (int round = 0; round < 60; ++round) {
        const int32_t best = groups(group);
        std::fill(from.begin(), from.end(), -2);
        std::fill(node_at.begin(), node_at.end(), -1);
        std::vector<int32_t> queue;
        for (size_t n = 0; n < nodes.size(); ++n) {
            int i, j;
            if (!cell({nodes[n].p.x / 1000.0, nodes[n].p.y / 1000.0}, i, j)) continue;
            const size_t c = at(i, j);
            if (group[n] != best) { if (node_at[c] < 0) node_at[c] = int32_t(n); }
            else if (from[c] == -2) { from[c] = -1; queue.push_back(int32_t(c)); }
        }
        int32_t found = -1;
        for (size_t q = 0; q < queue.size() && found < 0; ++q) {
            const int32_t c = queue[q];
            const int i = c % nx, j = c / nx;
            for (int d = 0; d < 8; d += 2) {
                const int a = i + kDx[d], b = j + kDy[d];
                if (a < 0 || b < 0 || a >= nx || b >= ny) continue;
                const size_t n = at(a, b);
                if (from[n] != -2 || !open[n] || (taken[n] && node_at[n] < 0) || dabs(double(h[n]) - double(h[size_t(c)])) > (deck[n] != deck[size_t(c)] ? kHop : kStep)) continue;
                from[n] = c;
                queue.push_back(int32_t(n));
                if (node_at[n] >= 0) { found = int32_t(n); break; }
            }
        }
        if (found < 0) return;
        std::vector<V2> line;                              // du morceau trouvé vers la place
        for (int32_t c = found; c >= 0; c = from[size_t(c)]) line.push_back(where(c % nx, c / nx));
        int32_t last = node_at[size_t(found)];
        size_t anchor = 0;
        while (anchor + 1 < line.size()) {
            size_t to = anchor + 1;
            for (size_t k = std::min(line.size() - 1, anchor + 16); k > anchor + 1; --k) if (sight(line[anchor], line[k], false)) { to = k; break; }
            int32_t n = -1;
            if (to + 1 == line.size()) {                   // l'arrivée est un nœud de la place
                double near = 1;
                for (size_t m = 0; m < nodes.size(); ++m) if (group[m] == best) { const double d = dist({nodes[m].p.x / 1000.0, nodes[m].p.y / 1000.0}, line[to]); if (d < near) { near = d; n = int32_t(m); } }
            }
            if (n < 0) n = add_node(line[to], true);
            if (n < 0) return;
            if (group.size() < nodes.size()) group.resize(nodes.size(), -1);
            double least = 0;
            sight(line[anchor], line[to], false, &least);
            lay(last, n, int32_t(dmin(1.2, least) * 500), 0);
            last = n; anchor = to;
        }
    }
}

bool Surveyor::finish(Plan& out, std::string& error) {
    // On ne garde que le morceau qui contient la place.
    std::vector<int32_t> group;
    const int32_t best = groups(group);
    if (best < 0 || std::count(group.begin(), group.end(), best) < 8) { error = order.id + " : aucun réseau de chemins"; return false; }
    std::vector<int32_t> renamed(nodes.size(), -1);
    out = Plan();
    out.id = order.id; out.name = order.name; out.zone = order.zone; out.kind = order.kind;
    for (size_t n = 0; n < nodes.size(); ++n) if (group[n] == best) { renamed[n] = int32_t(out.nodes.size()); out.nodes.push_back(nodes[n]); }
    for (auto& e : edges) if (renamed[size_t(e.a)] >= 0 && renamed[size_t(e.b)] >= 0) out.edges.push_back({renamed[size_t(e.a)], renamed[size_t(e.b)], e.length, e.half});
    int count[size_t(Kind::Count)] = {};
    std::vector<int32_t> spot_of(drafts.size(), -1);
    for (auto& d : drafts) {
        if (d.needs >= 0 && spot_of[size_t(d.needs)] < 0) continue;
        Spot s;
        if (d.needs >= 0) s.needs = spot_of[size_t(d.needs)];
        s.kind = d.kind; s.tag = d.tag; s.roof = d.roof; s.piece = d.piece; s.size = d.size; s.radius = mm(d.radius); s.yaw = turn(d.yaw);
        for (auto& t : d.seats) {
            // La place se rejoint tout droit depuis un nœud ; posée sur un meuble, depuis la case libre voisine.
            V2 foot = t.p;
            if (!walkable(foot)) {
                double d2 = d.lenient ? 1.3 : 0.75;
                bool found = false;
                int i, j;
                if (!cell(t.p, i, j)) continue;
                for (int b = std::max(0, j - 3); b <= std::min(ny - 1, j + 3); ++b) for (int a = std::max(0, i - 3); a <= std::min(nx - 1, i + 3); ++a)
                    if (open[at(a, b)] && dist(where(a, b), t.p) < d2) { d2 = dist(where(a, b), t.p); foot = where(a, b); found = true; }
                if (!found) continue;
            }
            if (!d.lenient && gap(t.p, 1) < 0.3) continue;
            // Deux endroits voisins ne posent pas deux personnes au même pas.
            bool crowded = false;
            if (d.kind != Kind::Home && d.kind != Kind::Ring && d.needs < 0) for (auto& o : out.spots) if (o.needs < 0) for (auto& q : o.slots) crowded = crowded || (q.role != Role::Door && dist({q.p.x / 1000.0, q.p.y / 1000.0}, t.p) < 0.55);
            if (crowded) continue;
            const int n = near_node(foot, d.kind == Kind::Ring ? 11 : 7.5, &renamed);
            if (n < 0) continue;
            s.slots.push_back({{mm(t.p.x), mm(t.p.y), mm(height(foot))}, turn(t.yaw), t.role, renamed[size_t(n)]});
        }
        if (s.slots.empty()) continue;
        // Une maison sans porte, un étal sans vendeur ou une sortie sans passage ne servent à rien.
        const Role first = d.kind == Kind::Home || (d.kind == Kind::Shop && d.piece >= 0) ? Role::Door : d.kind == Kind::Shop ? Role::Front : d.kind == Kind::Stall ? Role::Keep : d.kind == Kind::Gate ? Role::Front : Role::Any;
        if (s.slots[0].role != first) continue;
        if (d.kind == Kind::Stall && s.slots.size() < 2) continue;
        // Une ronde tourne d'une place à la suivante : il les lui faut toutes.
        if (d.kind == Kind::Ring && size_t(std::count_if(s.slots.begin(), s.slots.end(), [](const Slot& a) { return a.role == Role::Any; })) != size_t(std::count_if(d.seats.begin(), d.seats.end(), [](const Seat& a) { return a.role == Role::Any; }))) continue;
        char id[80];
        std::snprintf(id, sizeof id, "%s_%02d", kKindNames[size_t(d.kind)], ++count[size_t(d.kind)]);
        s.id = id;
        const double z = height(d.p);
        s.p = {mm(d.p.x), mm(d.p.y), z > -1e8 ? mm(z) : s.slots[0].p.z};
        spot_of[size_t(&d - drafts.data())] = int32_t(out.spots.size());
        out.spots.push_back(s);
    }
    if (!out.index()) { error = order.id + " : " + out.error; return false; }
    if (out.of[size_t(Kind::Home)].empty()) { error = order.id + " : aucune maison ne s'atteint à pied"; return false; }
    return true;
}

bool Surveyor::run(Plan& out, std::string& error) {
    if (!(order.hi.x > order.lo.x + 20 && order.hi.y > order.lo.y + 20) || order.hi.x - order.lo.x > 900 || order.hi.y - order.lo.y > 900) { error = order.id + " : rectangle refusé"; return false; }
    measure();
    if (!flood(error)) return false;
    clearances();
    furniture();
    exits();
    for (auto& d : drafts) if (d.kind == Kind::Gate) for (auto& t : d.seats) take(t.p, t.role == Role::Front ? 0 : 0.5);
    openings();
    lots();
    lay_nodes();
    // Une place que rien ne voit reçoit son propre nœud, avant de tisser les liens.
    for (auto& d : drafts) for (auto& t : d.seats) {
        V2 foot = t.p;
        if (!walkable(foot)) {
            double near = 1.3;
            int i, j;
            if (!cell(t.p, i, j)) continue;
            for (int b = std::max(0, j - 3); b <= std::min(ny - 1, j + 3); ++b) for (int a = std::max(0, i - 3); a <= std::min(nx - 1, i + 3); ++a)
                if (open[at(a, b)] && dist(where(a, b), t.p) < near) { near = dist(where(a, b), t.p); foot = where(a, b); }
            if (near >= 1.3) continue;
        }
        if (near_node(foot, 5.5) < 0) add_node(foot, true);
    }
    lay_edges();
    join();
    return finish(out, error);
}

struct WorldScene : Scene {
    const World& w;
    explicit WorldScene(const World& world) : w(world) { dry = w.recipe.tide_high - 0.15; }  // à marée haute, on traverse une flaque, pas un bras de mer
    double ground(V2 p) const override { return w.height(p.x, p.y); }
};
struct CityScene : Scene {
    const City& c;
    explicit CityScene(const City& city) : c(city) {}
    double ground(V2 p) const override { return c.deck(p); }
};

std::vector<std::string> shops_of(const Json& row) {
    std::vector<std::string> out;
    for (auto& s : row["shops"].items) out.push_back(s["tag"].str());
    return out;
}
const Json* row_of(const Json& places, const std::string& id) {
    for (auto& r : places["records"].items) if (r["id"].str() == id) return &r;
    return nullptr;
}

}  // namespace

bool survey(const Scene& scene, const Order& order, Plan& out, std::string& error) { return Surveyor(scene, order).run(out, error); }

bool survey_world(const World& w, const Json& places, std::vector<Surveyed>& out, std::string& error) {
    const WorldScene scene(w);
    const std::vector<Solid> solids = w.solids();
    const std::vector<Floor> floors = w.floors();
    for (auto& t : w.towns) {
        const Json* row = row_of(places, t.id);
        if (!row) continue;
        // Une ville noyée n'a plus d'habitants : son visage le dit.
        bool empty = false;
        for (auto& f : (*row)["empty_faces"].items) empty = empty || f.str() == t.variant;
        if (empty) continue;
        Surveyed s;
        Order& o = s.order;
        o.id = t.id; o.name = (*row)["name"].str(); o.kind = (*row)["kind"].str(); o.zone = w.recipe.zones[size_t(t.zone)].id;
        o.centre = t.p; o.r = t.r; o.seed = key(w.seed, 9000, int64_t(t.p.x), int64_t(t.p.y));
        double reach = t.r + 40;
        for (auto& p : t.pieces) reach = dmax(reach, dmin(230, dmax(dabs(double(p.x) - t.p.x), dabs(double(p.y) - t.p.y)) + 16));
        o.lo = t.p - V2{reach, reach}; o.hi = t.p + V2{reach, reach};
        o.pieces = t.pieces; o.shops = shops_of(*row);
        for (auto& b : solids) if (dabs(b.p.x - t.p.x) < reach + 12 && dabs(b.p.y - t.p.y) < reach + 12) o.solids.push_back(b);
        for (auto& b : floors) if (dabs(b.p.x - t.p.x) < reach + 30 && dabs(b.p.y - t.p.y) < reach + 30) o.floors.push_back(b);
        for (auto& p : w.paths) {
            if (p.from != t.id && p.to != t.id) continue;
            Exit e{p.id, p.pts};
            if (p.from != t.id) std::reverse(e.pts.begin(), e.pts.end());
            o.exits.push_back(e);
        }
        if (!survey(scene, o, s.plan, error)) return false;
        out.push_back(std::move(s));
    }
    return true;
}

bool survey_cities(const std::vector<City>& cities, const City* lauze, const Json& places, std::vector<Surveyed>& out, std::string& error) {
    std::vector<const City*> all;
    for (auto& c : cities) all.push_back(&c);
    if (lauze) all.push_back(lauze);
    for (const City* c : all) {
        const Json* row = row_of(places, c->id);
        if (!row) continue;
        Surveyed s;
        Order& o = s.order;
        o.id = c->id; o.name = (*row)["name"].str(); o.kind = (*row)["kind"].str(); o.zone = c->zone;
        o.centre = c->squares.empty() ? V2{} : c->squares[0].p; o.r = c->squares.empty() ? 40 : dmax(40, c->squares[0].r + 30);
        o.lo = {-c->half_x - 4, -c->half_y - (c->aloft ? 24 : 4)}; o.hi = {c->half_x + 4, c->aloft ? c->pier_reach + 2 : c->half_y + 4};
        o.pieces = c->pieces; o.solids = c->solids(); o.shops = shops_of(*row);
        o.seed = key(uint64_t(c->pieces.size()), 9001, int64_t(c->half_x), int64_t(c->half_y));
        for (auto& p : c->spots) o.counters.push_back({p.id, p.p, p.yaw});
        if (c->aloft) for (auto& g : c->gates()) { const V2 m = (g.a + g.b) * 0.5; o.doors.push_back({g.id, m, {m.x * 0.5, m.y * 0.8}}); }
        else for (auto& st : c->streets) if (!st.pts.empty()) for (V2 p : {st.pts.front(), st.pts.back()}) if (dabs(p.x) > c->half_x * 0.75 || dabs(p.y) > c->half_y * 0.75) o.doors.push_back({"street_" + st.id, p, {0, 0}});
        const CityScene scene(*c);
        if (!survey(scene, o, s.plan, error)) return false;
        out.push_back(std::move(s));
    }
    return true;
}

}  // namespace aelyra::life
