// Essais de la visée : ce que chaque technique demande, qui elle touche, où elle tombe.
#include <cmath>
#include <cstdio>
#include <map>
#include <random>
#include <set>
#include <string>

#include "aim/aim.h"
#include "zone/library.h"
#include "zone/tables.h"

using namespace aelyra;
using namespace aelyra::aim;

static int failures = 0;
static const char* chapter = "";
static void check(bool ok, const std::string& what) {
    if (ok || ++failures > 40) return;
    std::printf("ECHEC %s : %s\n", chapter, what.c_str());
}
static bool near(double a, double b, double by = 1e-6) { return std::fabs(a - b) <= by; }

// Caméra d'épaule : quatre mètres derrière, deux au-dessus ; `yaw` et `pitch` en degrés, le lacet du regard autour du personnage.
static Sight sight(double yaw = 0, double pitch = 0, Point feet = {}) {
    const double y = yaw * 3.14159265358979 / 180, p = pitch * 3.14159265358979 / 180;
    Sight s;
    s.look = {std::cos(y) * std::cos(p), std::sin(y) * std::cos(p), std::sin(p)};
    s.feet = feet;
    s.eyes = {feet.x - 4 * std::cos(y), feet.y - 4 * std::sin(y), feet.z + 2};
    return s;
}
static const Seen kAll = [](const Mark&) { return true; };
static const Seen kNone = [](const Mark&) { return false; };
static Seen except(uint32_t key) { return [key](const Mark& m) { return m.key != key; }; }

static std::map<std::string, Ability> abilities(const char* folder) {
    Library lib;
    std::string error;
    if (!lib.load(read_tables(folder), error)) { std::printf("donnees : %s\n", error.c_str()); std::exit(1); }
    std::map<std::string, Ability> out;
    for (const char* school : {"blade", "axe", "staff", "necromancer", "bow"}) for (auto& voie : lib.voies) {
        Stats stats;
        if (!lib.reference.character({school, voie.second, lib.reference.rules.level_max, {}, {}, {}}, stats, error)) { std::printf("%s : %s\n", school, error.c_str()); std::exit(1); }
        for (auto& ab : stats.abilities) out[ab.id] = ab;
    }
    return out;
}

static void needs(const std::map<std::string, Ability>& all) {
    chapter = "besoins";
    check(all.size() == 46, "quarante techniques d'école et six de voie, pas " + std::to_string(all.size()));
    const std::map<std::string, Need> special{
        {"ab_sword_3", Need::Turn}, {"ab_bow_4", Need::Turn}, {"ab_staff_4", Need::Flee}, {"ab_bell_4", Need::Flee}};
    int ahead = 0, nothing = 0;
    for (auto& row : all) {
        const Need n = need(row.second);
        auto it = special.find(row.first);
        if (it != special.end()) check(n == it->second, row.first + " : besoin " + std::to_string(int(n)));
        else if (row.second.shape == Shape::Self) check(n == Need::Nothing || n == Need::Ahead, row.first + " : besoin " + std::to_string(int(n)));
        if (row.second.shape == Shape::Target) check(n == Need::Foe, row.first);
        if (row.second.shape == Shape::Ally) check(n == Need::Friend, row.first);
        if (row.second.shape == Shape::Circle) check(n == Need::Ground, row.first);
        ahead += n == Need::Ahead;
        nothing += n == Need::Nothing;
        check(reach(row.second) > 0 || n == Need::Nothing || n == Need::Turn || n == Need::Flee || n == Need::Ahead, row.first + " : porte quelque part");
    }
    check(ahead == 1 && nothing == 8, "élan seul : " + std::to_string(ahead) + ", rien à viser : " + std::to_string(nothing));
    Ability spin;
    spin.shape = Shape::Around;
    spin.radius = 5;
    check(need(spin) == Need::Front && reach(spin) == 5, "autour de soi : portée de son rayon");
    spin.shape = Shape::AlliesAround;
    check(need(spin) == Need::Nothing && reach(spin) == 5, "aide autour de soi : rien à viser");
    Ability dash;
    dash.shape = Shape::Self;
    dash.effects.resize(1);
    dash.effects[0].type = Fx::Dash;
    dash.effects[0].distance = 6;
    check(need(dash) == Need::Ahead, "élan seul");
    dash.effects[0].distance = -6;
    check(need(dash) == Need::Turn, "recul : la face reste vers la menace");
}

static void foes() {
    chapter = "cible";
    const Sight s = sight();
    const Mark wolf{1, {3, 0, 0}, .5, false}, crab{2, {12, 1, 0}, .8, false}, behind{3, {-3, 0, 0}, .5, false}, side{4, {3, 3, 0}, .5, false};
    check(foe(s, {}, 4, 0, false, kAll).key == 0, "personne");
    Choice c = foe(s, {crab, wolf}, 4, 0, false, kAll);
    check(c.key == 1 && c.within, "la plus proche devant");
    c = foe(s, {crab, wolf}, 4, 2, true, kAll);
    check(c.key == 1 && c.within, "celle qui mord, même si une autre est choisie au loin");
    c = foe(s, {crab, behind}, 4, 2, true, kAll);
    check(c.key == 2 && !c.within, "choisie, hors d'atteinte : on le dit");
    c = foe(s, {crab, side, wolf}, 4, 4, false, kAll);
    check(c.key == 4 && c.within, "la cible affichée le reste tant qu'elle est à portée");
    c = foe(s, {wolf, side}, 4, 0, false, except(1));
    check(c.key == 4 && c.within, "un mur devant la première");
    c = foe(s, {wolf, side}, 4, 1, true, except(1));
    check(c.key == 4, "un mur devant la choisie, une autre à portée");
    c = foe(s, {wolf}, 4, 1, true, except(1));
    check(c.key == 1 && !c.within, "un mur devant la seule : elle reste choisie, et le serveur dit pourquoi");
    c = foe(s, {crab}, 4, 0, false, kAll);
    check(c.key == 2 && !c.within, "hors d'atteinte : celle que l'on regarde");
    Mark down = wolf;
    down.down = true;
    check(foe(s, {down}, 4, 1, true, kAll).key == 0, "à terre, on ne la vise plus");
    check(foe(s, {behind}, 4, 0, false, kAll).key == 0, "dans le dos, on ne la choisit pas");
    check(foe(s, {behind}, 4, 3, true, kAll).key == 3, "sauf si c'est elle qu'on tient");
    const Mark hug{5, {-.6, 0, 0}, .5, false};
    check(foe(s, {hug}, 4, 0, false, kAll).key == 5, "au contact, même si la caméra passe au-dessus");
    const Mark past{6, {45, 0, 0}, .5, false}, gone{7, {47, 0, 0}, .5, false};
    check(foe(s, {past}, 4, 0, false, kAll).key == 0 && foe(s, {past}, 4, 6, true, kAll).key == 6, "on garde un peu plus loin qu'on ne choisit");
    check(foe(s, {gone}, 4, 7, true, kAll).key == 0, "puis on lâche");
    // Affichée mais pas choisie, dans le dos et loin : on passe à celle que l'on regarde.
    const Mark back{8, {-20, 0, 0}, .5, false};
    check(foe(s, {back, crab}, 4, 8, false, kAll).key == 2 && foe(s, {back, crab}, 4, 8, true, kAll).key == 8, "le regard l'emporte, sauf sur un choix");
    check(foe(s, {crab, wolf}, 4, 2, false, kNone).key == 2, "tout est masqué : l'affichée reste");
    check(foe(s, {wolf}, 4, 0, false, kNone).key == 0, "masquée, jamais choisie d'office");
    // Aucune à portée.
    const Mark mid{10, {8, 0, 0}, .5, false};
    check(foe(s, {crab, mid}, 4, 0, false, kAll).key == 10, "la plus évidente des lointaines");
    check(foe(s, {crab, mid}, 4, 2, false, kAll).key == 2, "l'affichée reste si on la regarde encore");
    check(foe(s, {back}, 4, 8, false, kAll).key == 8, "même dans le dos, faute d'autre");
    // De côté et un peu plus près, ou en face et un peu plus loin.
    const Mark aside{11, {1, 3, 0}, .5, false}, ahead{12, {3.6, 0, 0}, .5, false}, twin{13, {3.6, 0, 0}, .5, false};
    check(foe(s, {aside, ahead}, 4, 0, false, kAll).key == 12, "à distance voisine, celle que l'on regarde");
    check(foe(s, {twin, ahead}, 4, 0, false, kAll).key == 12 && foe(s, {ahead, twin}, 4, 0, false, kAll).key == 12, "à égalité, toujours la même");
    std::vector<Mark> wall;
    for (uint32_t i = 20; i < 32; ++i) wall.push_back({i, {5.2, (i - 26) * .1, 0}, .5, false});
    wall.push_back(aside);
    check(foe(s, wall, 4, 0, false, kAll).key == 11, "une foule trop loin ne cache pas celle qui est à portée");
    // La taille compte : un titan dont le flanc est à portée l'est aussi.
    const Mark titan{9, {10, 0, 0}, 7, false};
    check(foe(s, {titan}, 4, 0, false, kAll).within, "le flanc d'un titan");

    chapter = "suivante";
    const auto list = order(s, {crab, behind, side, wolf}, kAll);
    check(list.size() == 3 && list[0] == 1 && list[1] == 4 && list[2] == 2, "de la plus évidente à la moins évidente, sans celles du dos");
    const auto masked = order(s, {crab, side, wolf}, except(1));
    check(masked.size() == 3 && masked[2] == 1, "les masquées en dernier");
    check(holds(s, {1, {46.3, 0, 0}, .4, false}) && !holds(s, {1, {46.5, 0, 0}, .4, false}), "limite de la cible tenue");
    int asked = 0;
    std::vector<Mark> crowd;
    for (uint32_t i = 1; i <= 200; ++i) crowd.push_back({i, {2 + i * .1, 0, 0}, .4, false});
    foe(s, crowd, 1, 0, false, [&asked](const Mark&) { ++asked; return false; });
    check(asked <= 7, "une foule ne coûte pas un rayon par corps : " + std::to_string(asked));
    asked = 0;
    check(order(s, crowd, [&asked](const Mark&) { ++asked; return true; }).size() == 200 && asked <= 13, "ni pour passer à la suivante : " + std::to_string(asked));
}

static void allies() {
    chapter = "allié";
    const Sight s = sight();
    const Mark front{1, {8, 1, 0}, .4, false}, left{2, {5, 5, 0}, .4, false}, back{3, {-2, 0, 0}, .4, true}, fallen{4, {6, 0, 0}, .4, true};
    check(ally(s, {left, front}, 20, false, kAll) == 1, "celui que l'on regarde");
    check(ally(s, {left}, 20, false, kAll) == 0, "personne dans le regard : soi");
    check(ally(s, {front}, 5, false, kAll) == 0, "hors de portée : soi");
    check(ally(s, {front}, 20, false, kNone) == 0, "derrière un mur : soi");
    check(ally(s, {fallen}, 20, false, kAll) == 0, "un soin ne relève pas");
    check(ally(s, {back, front}, 20, true, kAll) == 3, "une relève trouve la personne à terre, même dans le dos");
    check(ally(s, {back, fallen}, 20, true, kAll) == 4, "entre deux, celle que l'on regarde");
    const Mark near_by{5, {3, 0, 0}, .4, true};
    check(ally(s, {fallen, near_by}, 20, true, kAll) == 5 && ally(s, {near_by, fallen}, 20, true, kAll) == 5, "sur la même ligne, la plus proche");
    check(ally(s, {back}, 20, true, kNone) == 3, "derrière un mur : au serveur de refuser, pas une relève perdue");
    check(ally(s, {back, fallen}, 20, true, except(4)) == 3, "celle que l'on voit d'abord");
    check(ally(s, {front}, 20, true, kAll) == 1, "personne à terre : un soin comme un autre");
    check(ally(s, {back}, 1, true, kAll) == 0, "trop loin pour relever");
}

static void ways() {
    chapter = "direction";
    const Sight s = sight(90);
    check(near(ahead(s).x, 0) && near(ahead(s).y, 1) && near(ahead(s).z, 0), "vers le regard");
    Sight top = sight(90);
    top.look = {0, 0, -1};
    check(near(ahead(top).y, 1), "à la verticale : de la caméra vers le personnage");
    Sight odd;
    odd.look = {0, 0, -1};
    check(near(ahead(odd).x, 1), "sans rien pour décider : une direction quand même");

    const Mark north{1, {0, 4, 0}, .5, false}, east{2, {4, 0, 0}, .5, false}, far{3, {0, 30, 0}, .5, false};
    Point p = away(s, {north});
    check(near(p.y, -1), "à l'opposé de la menace");
    p = away(s, {north, east});
    check(p.x < -.6 && p.y < -.6, "entre deux, à l'opposé des deux");
    check(near(away(s, {}).y, 1) && near(away(s, {far}).y, 1), "sans menace, vers le regard");
    Mark down = north;
    down.down = true;
    check(near(away(s, {down}).y, 1), "un corps à terre ne menace pas");
    const Mark south{4, {0, -4, 0}, .5, false}, close{5, {0, 2, 0}, .5, false};
    p = away(s, {north, south});
    check(near(std::fabs(p.y), 1), "cerné : s'écarter au moins d'une");
    p = away(s, {close, south});
    check(near(p.y, -1), "cerné : plutôt de la plus proche");
    p = away(s, {{9, {0, 10.5, 0}, .5, false}, {10, {0, -10.9, 0}, .5, false}});
    check(near(p.y, -1), "pris en tenaille : plutôt de la plus proche, même de peu");
    check(near(std::hypot(away(s, {{6, {0, 0, 0}, .5, false}}).x, away(s, {{6, {0, 0, 0}, .5, false}}).y), 1), "au même endroit : une direction quand même");

    p = facing(s, {north, east}, 2);
    check(near(p.x, 1), "face à la cible tenue");
    p = facing(s, {north, east}, 0);
    check(near(p.y, 1), "sinon à la plus évidente");
    check(near(facing(s, {far}, 3).y, 1) && near(facing(s, {{7, {30, 0, 0}, .5, false}}, 7).y, 1), "trop loin pour menacer : vers le regard");
    check(near(facing(s, {{7, {10, 30, 0}, .5, false}}, 0).y, 1), "une bête au loin n'attire pas la garde");
    check(near(facing(s, {{8, {0, -3, 0}, .5, false}}, 0).y, 1), "dans le dos et pas choisie : vers le regard");
    check(near(facing(s, {{8, {0, -3, 0}, .5, false}}, 8).y, -1), "tenue : on se retourne");
}

static void lands() {
    chapter = "sol";
    const Point up{0, 0, 1};
    Sight s = sight(0, -20);
    const Point from = start(s);
    check(near(from.x, 0) && near(from.y, 0) && from.z < 2 && from.z > 0, "le regard part à hauteur du personnage");
    Sight level = sight(0, 0);
    check(near(start(level).z, 2), "regard à plat");
    Sight down = sight();
    down.look = {0, 0, -1};
    check(near(start(down).x, -4), "regard vertical : depuis la caméra");

    Sight mirror = sight(0, -20);
    mirror.eyes.x = 1;
    check(near(start(mirror).x, 1), "caméra devant le personnage : depuis elle");

    Point hit{10, 0, 0};
    Landing l = ground(s, &hit, up, 20, 3);
    check(!l.probe && near(l.at.x, 10), "là où le regard tombe");
    hit = {30, 0, 0};
    l = ground(s, &hit, up, 20, 3);
    check(l.probe && near(std::hypot(l.at.x, l.at.y), 20), "trop loin : au bout de la portée");
    l = ground(level, nullptr, {}, 20, 3);
    check(l.probe && near(l.at.x, 20) && near(l.at.z, 2), "regard à l'horizon : au bout de la portée, à la hauteur du regard");
    Sight sky = sight(0, 60);
    l = ground(sky, nullptr, {}, 20, 3);
    check(l.probe && near(l.at.x, 20) && near(l.at.z, 13), "vers le ciel : pas plus haut que le dénivelé permis");
    Sight pit = sight(0, -70);
    l = ground(pit, nullptr, {}, 20, 3);
    check(l.probe && near(l.at.x, 20) && near(l.at.z, -13), "dans un gouffre : pas plus bas");
    l = ground(down, nullptr, {}, 20, 3);
    check(l.probe && near(l.at.x, 20), "à la verticale : devant soi");
    hit = {8, 0, 1};
    l = ground(s, &hit, {-1, 0, 0}, 20, 3);
    check(l.probe && near(l.at.x, 7.7) && near(l.at.z, 1), "contre un mur : à son pied, de ce côté");
    check(ground(s, &hit, {-.95, 0, .3}, 20, 3).probe, "un mur penché reste un mur");
    l = ground(s, &hit, {0, 0, -1}, 20, 3);
    check(l.probe && near(l.at.x, 8), "contre un plafond : dessous");
    hit = {8, 0, 1};
    check(!ground(s, &hit, {-.6, 0, .8}, 20, 3).probe, "une rampe est un sol");
    // Du haut d'une tour, le regard vers le bas touche le sol ; la portée compte à plat, comme au serveur.
    Sight tower = sight(0, -45, {0, 0, 20});
    hit = {18, 0, 0};
    check(!ground(tower, &hit, up, 20, 3).probe, "du haut d'une tour");

    chapter = "regard sur un corps";
    const Mark wolf{1, {10, 0, 0}, .5, false};
    Sight eye = sight(0, -5.7);  // passe à un mètre de haut à dix mètres
    check(onto(eye, {20, 0, 0}, wolf), "en plein dessus");
    check(!onto(eye, {20, 0, 0}, {1, {10, 4, 0}, .5, false}), "à quatre mètres de côté");
    check(onto(eye, {20, 0, 0}, {1, {10, 1.4, 0}, .5, false}), "frôlée");
    check(!onto(eye, {3, 0, 0}, wolf), "le regard s'arrête avant elle");
    check(!onto(eye, {20, 0, 0}, {1, {-3, 0, 0}, .5, false}), "derrière soi, jamais, même entre la caméra et soi");
    check(onto(eye, {39, 0, -3}, {1, {30, 3.5, 0}, .5, false}) && !onto(eye, {39, 0, -3}, {1, {30, 6, 0}, .5, false}), "de loin, l'angle compte");
}

// Au hasard : jamais de direction sans longueur, de point hors de portée ni de cible invalide.
static void chance() {
    chapter = "hasard";
    std::mt19937 dice(11);
    auto real = [&dice](double low, double high) { return low + (high - low) * (dice() / 4294967296.); };
    for (int run = 0; run < 40000; ++run) {
        Sight s = sight(real(-180, 180), real(-89, 89), {real(-50, 50), real(-50, 50), real(-5, 5)});
        if (run % 7 == 0) s.eyes = s.feet;
        std::vector<Mark> marks;
        const int n = int(real(0, 9));
        for (int i = 0; i < n; ++i) marks.push_back({uint32_t(i + 1), {s.feet.x + real(-30, 30), s.feet.y + real(-30, 30), s.feet.z + real(-3, 3)}, real(.3, 4), real(0, 1) < .2});
        const double range = real(2, 30);
        const uint32_t held = uint32_t(real(0, 11)), hidden = uint32_t(real(0, 10));
        const Seen seen = except(hidden);
        for (const Point& p : {ahead(s), away(s, marks), facing(s, marks, held)}) check(near(std::hypot(p.x, p.y), 1, 1e-9) && p.z == 0, "une direction");
        const Choice c = foe(s, marks, range, held, run % 2, seen);
        if (c.key) {
            const Mark* m = nullptr;
            for (auto& one : marks) if (one.key == c.key) m = &one;
            check(m && !m->down, "une cible debout");
            if (m && c.within) check(std::hypot(m->feet.x - s.feet.x, m->feet.y - s.feet.y) - m->radius <= range && c.key != hidden, "à portée et vue");
        } else check(!c.within, "personne n'est pas à portée");
        std::set<uint32_t> once;
        for (uint32_t k : order(s, marks, seen)) check(once.insert(k).second && !marks[k - 1].down, "chacune une fois");
        if (const uint32_t a = ally(s, marks, range, run % 3 == 0, seen)) check(a <= marks.size() && (run % 3 == 0 || !marks[a - 1].down), "un allié que l'on peut aider");
        Point hit{s.feet.x + real(-40, 40), s.feet.y + real(-40, 40), s.feet.z + real(-10, 10)};
        const double tilt = real(0, 3.1);
        const Landing l = ground(s, run % 5 ? &hit : nullptr, {std::sin(tilt), 0, std::cos(tilt)}, range, 3);
        check(std::isfinite(l.at.x + l.at.y + l.at.z) && std::hypot(l.at.x - s.feet.x, l.at.y - s.feet.y) <= range + .3 + 1e-6, "un point à portée");
    }
}

int main(int argc, char** argv) {
    if (argc < 2) return std::printf("usage : aim_test <dossier design/data>\n"), 2;
    needs(abilities(argv[1]));
    foes();
    allies();
    ways();
    lands();
    chance();
    if (failures) return std::printf("%d echecs\n", failures), 1;
    std::printf("OK visee : 40 techniques, cibles, allies, directions, sol, 40000 situations au hasard\n");
}
