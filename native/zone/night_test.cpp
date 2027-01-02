// La nuit dans la zone : une règle, un essai. Les meutes sortent à l'heure, marchent, s'appellent, et rentrent à l'aube.
#include <algorithm>

#include "zone/table_test.h"

namespace {

constexpr double kSky = 60;                 // une heure du ciel, en secondes réelles
const char* const kWild = "ash_ravine";

// Le premier soir où la zone connaît ce niveau à cette heure, à partir de la nuit 1000. En secondes, comme `epoch`.
double when(const Library& lib, const char* zone, int level, int hour, int64_t from = 1000) {
    for (int64_t night = from; night < from + 400; ++night) {
        const life::Ms t = (night + (hour < 12)) * life::kDay + hour * life::kHour;
        if (lib.nights.prowling(zone, t) == level) return double(t) / 1000;
    }
    check(false, std::string("aucune nuit de niveau ") + std::to_string(level) + " dans " + zone);
    return 0;
}

Camp pack(const char* key = "meute", const char* zone = kWild, int level = 7, double side = 200) {
    Camp c;
    c.key = key;
    c.zone = zone;
    c.level = level;
    c.loop = {{0, 0, 0}, {side, 0, 4}, {side, side, 8}, {0, side, 4}};
    return c;
}

std::vector<Id> beasts(const Table& t) {
    std::vector<Id> out;
    for (auto& b : t.realm.bodies()) if (b.second.kin == Kin::Beast && t.realm.unit(b.first)) out.push_back(b.first);
    return out;
}
double gap(const Spot& a, const Spot& b) { return std::hypot(a.x - b.x, a.y - b.y); }

// Une blessure de ce personnage emporte la bête au pas suivant, comme le ferait un vrai coup.
void fell(Table& t, Id beast, Id by) {
    Unit& u = raw(t, beast);
    finish(u);
    u.threat[raw(t, by).uid] = 1;
    u.statuses.push_back(StatusRow{St::Bleed, 100, t.realm.now() + 60, raw(t, by).uid, t.realm.now(), t.realm.now()});
}

// Garde une bête au combat contre quelqu'un, sur place, aussi longtemps que l'essai le veut.
void brawl(Table& t, Id beast, Id foe) {
    if (!t.realm.unit(beast)) return check(false, "la bête qui se bat n'est plus là");
    raw(t, beast).stats.speed = 0;
    raw(t, beast).threat[raw(t, foe).uid] = 1;
    RealmProbe::beast(t.realm, beast).stirred = t.realm.now();
}

// Une zone la nuit, et quelqu'un qui suit la meute à bonne distance pour la garder éveillée.
struct Vigil : Table {
    Id hero = 0;
    Vigil(const Library& lib, double epoch, Host host = {}, int level = 7, const char* zone = kWild, uint32_t seed = 5) : Table(lib, seed, std::move(host), nullptr) {
        realm.epoch = epoch;
        put(*this, pack("meute", zone, level));
        hero = join("guetteur", "axe", "Kwang", {1000, 1000, 0}, true, level);
    }
    Spot center() const { const auto all = realm.packs(); return all.empty() ? Spot{} : all[0].at; }
    void stand(double away) {
        const Spot c = center();
        realm.steer(hero, {c.x + away, c.y, c.z}, -1, 0, 0, 0);
    }
    void follow(double seconds, double away = 50) {
        for (int n = int(std::ceil(seconds * 20)); n > 0; --n) { stand(away); turn(); }
    }
    Id first() const { const auto all = beasts(*this); return all.empty() ? 0 : all[0]; }
};

// Une graine où la première bête d'un camp a cet âge.
uint32_t aged(const Library& lib, const std::string& age) {
    for (uint32_t seed = 2; seed < 3000; ++seed) {
        Table t(lib, seed, {}, nullptr);
        put(t, Camp{"gueules", "ash_maw", kWild, 0, 0, 0, 0, 0, 1, 7});
        t.join("passant", "axe", "Kwang", {30, 0, 0});
        t.turn();
        if (t.realm.beast(only(t))->age == age) return seed;
    }
    check(false, "aucune bête de cet âge : " + age);
    return 2;
}

void hours(const Library& lib) {
    chapter = "heures";
    {
        Vigil t(lib, 0);
        t.wait(3);
        check(beasts(t).empty() && t.realm.packs().empty() && t.realm.watch() == night::Watch::Day && !t.count("watch"), "sans calendrier, il fait jour");
    }
    for (int hour : {6, 12, 19, 20}) {
        Vigil t(lib, when(lib, kWild, 0, hour));
        t.follow(2);
        check(beasts(t).empty() && t.realm.packs().empty(), "aucune meute à " + std::to_string(hour) + " h");
    }
    for (int hour : {21, 23, 3}) {
        Vigil t(lib, when(lib, kWild, 1, hour));
        t.turn();
        t.follow(2);
        check(beasts(t).size() == 4 && t.realm.packs().size() == 1 && t.realm.prowling(kWild) == 1, "une meute de quatre à " + std::to_string(hour) + " h : " + std::to_string(beasts(t).size()));
    }
    {
        Vigil t(lib, when(lib, kWild, 1, 21));
        t.realm.sky = false;
        t.wait(2);
        check(beasts(t).empty() && t.realm.prowling(kWild) == 0 && t.realm.watch() == night::Watch::Day, "la nuit n'entre pas sous un toit");
    }
    {
        Table t(lib, 1, {}, nullptr);
        t.realm.epoch = when(lib, kWild, 1, 21) - 1.5 * kSky;  // 19 h 30
        t.wait(11 * kSky);
        std::string told;
        for (auto& n : t.seen) if (n.kind == "watch") { told += n.what + " "; check(!n.who, "l'annonce parle à toute la zone"); }
        check(told == "dusk first heart last dawn day ", "les moments s'annoncent dans l'ordre, une fois chacun : " + told);
    }
}

void safe(const Library& lib) {
    chapter = "zones sûres";
    std::string error;
    for (auto& z : lib.zones) {
        const bool wild = lib.nights.wild(z.first) && !lib.nights.wild(z.first)->pack.empty();
        check(lib.valid(pack("meute", z.first.c_str()), error) == wild, z.first + (wild ? " accepte une meute : " + error : " refuse les meutes"));
    }
    check(lib.nights.prowling("orea_quay", life::Ms(when(lib, "suture_border", 3, 23) * 1000)) == 0, "le quai reste calme");
    Table day(lib, 2, {}, nullptr), night(lib, 2, {}, nullptr);
    night.realm.epoch = when(lib, "suture_border", 3, 23);
    for (Table* t : {&day, &night}) {
        put(*t, Camp{"crabes", "keel_crab", "orea_quay", 0, 0, 0, 3, 0, 3, 0});
        t->join("passant");
        t->turn();
    }
    check(raw(day, only(day)).stats.hp == raw(night, only(night)).stats.hp && raw(day, only(day)).power == raw(night, only(night)).power, "les bêtes des zones sûres ne changent pas la nuit");
}

void strength(const Library& lib) {
    chapter = "force";
    for (int level = 1; level <= 3; ++level) {
        const uint32_t seed = aged(lib, "adult");
        Table day(lib, seed, {}, nullptr), night(lib, seed, {}, nullptr);
        night.realm.epoch = when(lib, kWild, level, 23);
        for (Table* t : {&day, &night}) { put(*t, Camp{"gueules", "ash_maw", kWild, 0, 0, 0, 0, 0, 1, 7}); t->join("passant", "axe", "Kwang", {30, 0, 0}); t->turn(); }
        const Unit &a = raw(day, only(day)), &b = raw(night, only(night));
        const night::Vigor& v = lib.nights.vigor(level);
        const std::string where = ", niveau " + std::to_string(level);
        check(v.hp > 1 && v.power > 1 && v.pause < 1 && v.senses > 1 && v.loot > 1, "la nuit durcit tout" + where);
        check(a.stats.variant == b.stats.variant, "même tirage de jour et de nuit" + where);
        same(b.hp_max, a.hp_max * v.hp, 1e-6, "vie" + where);
        same(b.hp, b.hp_max, 1e-6, "pleine santé" + where);
        same(b.power, a.power * v.power, 1e-6, "puissance" + where);
        same(b.stats.speed, a.stats.speed, 1e-9, "même allure" + where);
        same(b.stats.armor, a.stats.armor, 1e-9, "même armure" + where);
        same(b.stats.aggro, a.stats.aggro * v.senses, 1e-9, "elle flaire de plus loin" + where);
        check(a.stats.abilities.size() == b.stats.abilities.size() && !a.stats.abilities.empty(), "mêmes techniques" + where);
        for (size_t i = 0; i < a.stats.abilities.size(); ++i) {
            const Ability &x = a.stats.abilities[i], &y = b.stats.abilities[i];
            same(y.cooldown, x.cooldown * v.pause, 1e-9, x.id + ", pause plus courte" + where);
            check(y.cast == x.cast && y.recover == x.recover && y.range == x.range && y.power == x.power, x.id + " s'annonce autant" + where);
        }
        check(day.realm.beast(only(day))->moons == 0 && night.realm.beast(only(night))->moons == level, "niveau retenu" + where);
    }
    // Un flair plus long que la laisse ferait renoncer la bête à peine partie.
    for (auto& s : lib.creatures) {
        Stats stats;
        std::string error;
        if (!lib.reference.creature(s.first, "base", 0, 1, 1, stats, error) || !s.second.hunts() || lib.nights.wild(s.second.zone) == nullptr) continue;
        Table t(lib, 2, {}, nullptr);
        t.realm.epoch = when(lib, "suture_border", 3, 23);
        put(t, Camp{"test", s.first, "suture_border", 0, 0, 0, 0, 0, 1, 0});
        t.join("passant", "axe", "Kwang", {50, 0, 0});
        t.turn();
        const Stats& now = raw(t, only(t)).stats;
        check(now.aggro >= stats.aggro && (now.aggro == stats.aggro || now.aggro <= now.leash - lib.nights.leash_keep + 1e-9), s.first + " ne flaire pas plus loin que sa laisse");
    }
}

void spared(const Library& lib) {
    chapter = "bêtes épargnées";
    for (const char* kind : {"strata_burrower", "plate_breaker"}) {  // paisible, puis boss
        Table day(lib, 2, {}, nullptr), night(lib, 2, {}, nullptr);
        night.realm.epoch = when(lib, "suture_border", 3, 23);
        for (Table* t : {&day, &night}) { put(*t, Camp{"lieu", kind, "suture_border", 0, 0, 0, 0, 0, 1, 0}); t->join("passant", "axe", "Kwang", {40, 0, 0}); t->turn(); }
        const Unit &a = raw(day, only(day)), &b = raw(night, only(night));
        check(a.hp_max == b.hp_max && a.power == b.power && a.stats.aggro == b.stats.aggro, std::string(kind) + " reste le même la nuit");
        check(night.realm.beast(only(night))->moons == 0 && night.realm.beast(only(night))->loot_mult == day.realm.beast(only(day))->loot_mult, std::string(kind) + " ne rapporte pas plus");
    }
}

// Une invocation n'est jamais une bête de la zone, et un renfort garde sa force du jour.
void summoned(const Library& lib) {
    chapter = "invocations et renforts";
    for (bool dark : {false, true}) {
        const std::string where = dark ? ", la nuit" : ", le jour";
        Table t(lib, 2, {}, nullptr);
        if (dark) t.realm.epoch = when(lib, "suture_border", 3, 23);
        const Id who = t.join("maître", "necromancer");
        Stats stats;
        std::string error;
        check(lib.reference.creature("ash_maw", "base", 0, 1, 1, stats, error), error);
        Combat& fight = RealmProbe::fight(t.realm);
        fight.add_creature(stats, 2, 0, raw(t, who).team).owner = raw(t, who).uid;
        fight.add_creature(stats, 30, 0);
        t.turn();
        int echoes = 0, wild = 0;
        for (auto& b : t.realm.bodies()) {
            echoes += b.second.kin == Kin::Summon;
            wild += b.second.kin == Kin::Beast;
            check(b.second.kin != Kin::Summon || !t.realm.beast(b.first), "une invocation n'entre pas au registre des bêtes" + where);
        }
        check(echoes == 1 && wild == 1, "une invocation et un renfort" + where);
        const Id ally = only(t);
        check(t.realm.beast(ally) && t.realm.beast(ally)->camp < 0 && raw(t, ally).hp_max == stats.hp && raw(t, ally).power == stats.power, "un renfort garde sa force du jour" + where);
        t.wait(2);
        check(raw(t, ally).hp_max == stats.hp, "et la garde" + where);
    }
}

void turning(const Library& lib) {
    chapter = "la nuit avance";
    // La Frontière des Sutures chasse toutes les nuits : deux lunes, puis trois à 23 h, puis deux à 3 h.
    const double epoch = when(lib, "suture_border", 2, 22) + .98 * kSky;
    Table t(lib, 2, puppets(), nullptr);
    t.realm.epoch = epoch;
    put(t, Camp{"couple", "stitch_widow", "suture_border", 0, 0, 0, 0, 0, 2, 0});
    const Id who = t.join("guetteur", "axe", "Kwang", {40, 0, 0}, true, 12);
    t.turn();
    std::vector<Id> all = beasts(t);
    check(all.size() == 2, "deux veuves");
    const Id calm = all[0], angry = all[1];
    const int uid = t.realm.body(calm)->uid;
    const double full = raw(t, calm).hp_max;
    raw(t, calm).hp *= .5;
    raw(t, angry).threat[raw(t, who).uid] = 10;
    t.wait(4);
    check(t.realm.watch() == night::Watch::Heart, "il est passé 23 h");
    const double grow = lib.nights.vigor(3).hp / lib.nights.vigor(2).hp;
    check(t.realm.body(calm)->uid == uid && t.realm.beast(calm)->moons == 3, "au repos, elle se durcit sur place");
    same(raw(t, calm).hp_max, full * grow, 1e-6, "sa vie grandit");
    same(raw(t, calm).hp / raw(t, calm).hp_max, .5, .02, "ses blessures restent");
    check(t.realm.beast(angry)->moons == 2 && raw(t, angry).hp_max == full, "en plein combat, rien ne change");
    RealmProbe::send_home(t.realm, angry);
    t.wait(2);
    check(t.realm.beast(angry)->moons == 3, "rentrée chez elle, elle prend la force de l'heure");
}

void sizes(const Library& lib) {
    chapter = "taille des meutes";
    for (int level = 1; level <= 3; ++level) {
        Vigil t(lib, when(lib, kWild, level, 23));
        t.turn();
        t.follow(3);
        check(int(beasts(t).size()) == lib.nights.levels[level].beasts, "bêtes au niveau " + std::to_string(level) + " : " + std::to_string(beasts(t).size()));
    }
    // Les bêtes de trop se rangent derrière les premières, et s'en vont sans qu'on les voie quand la nuit s'adoucit.
    Vigil t(lib, when(lib, "suture_border", 3, 2) + .9 * kSky, {}, 12, "suture_border");
    t.turn();
    t.follow(3);
    const size_t deep = beasts(t).size();
    t.follow(8);
    check(t.realm.watch() == night::Watch::Last && int(deep) == lib.nights.levels[3].beasts && int(beasts(t).size()) == lib.nights.levels[2].beasts, "à 3 h, la meute passe de " + std::to_string(deep) + " à " + std::to_string(beasts(t).size()));
    check(t.count("pack") == 0, "partir n'est pas tomber");
    // Combien de meutes sortent dans une zone qui en compte sept.
    for (int level = 1; level <= 3; ++level) {
        Table z(lib, 5, {}, nullptr);
        z.realm.epoch = when(lib, kWild, level, 23);
        for (int i = 0; i < 7; ++i) put(z, pack(("meute_" + std::to_string(i)).c_str()));
        z.turn();
        const int want = (7 * lib.nights.levels[level].packs + 99) / 100;
        check(int(z.realm.packs().size()) == want, "meutes dehors au niveau " + std::to_string(level) + " : " + std::to_string(z.realm.packs().size()) + " au lieu de " + std::to_string(want));
    }
}

void walk(const Library& lib) {
    chapter = "marche";
    Vigil t(lib, when(lib, kWild, 1, 21) + 5);
    t.turn();
    t.follow(4);
    const Spot before = t.center();
    std::map<Id, Spot> from;
    for (Id b : beasts(t)) from[b] = t.realm.body(b)->at;
    t.follow(20);
    const night::Loop loop(pack().loop);
    const int64_t night = night::Night::night_of(t.realm.clock());
    const night::Step want = lib.nights.pack_at(lib.nights.seed, night, "meute", loop, double(t.realm.clock() - lib.nights.nightfall(night)) / 1000);
    same(gap(t.center(), {want.at.x, want.at.y, 0}), 0, .1, "la meute est où la carte et les habitants l'attendent");
    check(gap(before, t.center()) > 15 && gap(before, t.center()) <= 20 * lib.nights.pace + .1, "elle avance au pas");
    size_t den = 0;
    for (Id b : beasts(t)) {
        const Spot& at = t.realm.body(b)->at;
        check(gap(at, from[b]) > 10, "chaque bête marche");
        const night::Point place = lib.nights.station(want, den++);
        check(gap(at, {place.x, place.y, 0}) < 2.5, "chacune à sa place : " + std::to_string(gap(at, {place.x, place.y, 0})) + " m");
        check(at.z > 0 && std::fabs(at.z - place.z) < .5, "à la hauteur du sol : " + std::to_string(at.z) + " au lieu de " + std::to_string(place.z));
        check(t.realm.pace(b) < 3, "sans courir");
    }
    // Deux serveurs à la même heure voient la même nuit ; un autre monde en voit une autre.
    Vigil twin(lib, t.realm.epoch + t.realm.now()), other(lib, t.realm.epoch + t.realm.now());
    other.realm.world_seed = 99;
    twin.turn();
    other.turn();
    check(!twin.realm.packs().empty() && gap(twin.center(), t.center()) < .2, "même heure, même meute, même endroit");
    check(other.realm.packs().empty() || gap(other.center(), t.center()) > 1, "un autre monde a d'autres nuits");
}

void shy(const Library& lib) {
    chapter = "apparition";
    for (double away : {0.0, 20.0, 39.0}) {
        Vigil t(lib, when(lib, kWild, 1, 21));
        t.turn();
        for (int n = 0; n < 60; ++n) {
            t.stand(away);
            t.turn();
            for (auto& s : t.seen) check(s.kind != "appear" || gap(s.at, t.realm.body(t.hero)->at) >= lib.nights.shy - 1, "rien ne surgit à moins de quarante mètres de quelqu'un");
        }
        check(beasts(t).size() < 4, "à " + std::to_string(int(away)) + " m, la meute attend");
        t.follow(3, 55);
        check(beasts(t).size() == 4, "elle sort dès qu'on s'éloigne : " + std::to_string(beasts(t).size()));
    }
}

void call(const Library& lib) {
    chapter = "appel";
    Vigil t(lib, when(lib, kWild, 1, 21), puppets());
    t.turn();
    t.follow(2);
    std::vector<Id> all = beasts(t);
    check(all.size() == 4, "quatre bêtes");
    const Spot c = t.center();
    const double side = lib.nights.call / 2 + 1;
    for (size_t i = 0; i < all.size(); ++i) t.realm.steer(all[i], {c.x - side + 6.0 * double(i), c.y, 0}, 1, 0, 0, 0);
    t.realm.steer(all[3], {c.x + side, c.y, 0}, 1, 0, 0, 0);                          // hors de portée du cri
    t.realm.steer(t.hero, {c.x - side - 45, c.y, 0}, 1, 0, 0, 0);                     // trop loin pour être flairé, assez près pour être poursuivi
    raw(t, all[0]).threat[raw(t, t.hero).uid] = 1;
    t.turn();
    const Note* cry = t.last("call");
    check(cry && cry->who == all[0] && cry->by == t.hero && cry->what == "meute", "celle qui repère quelqu'un appelle");
    const auto fights = [&](Id b) { return t.realm.unit(b) && !raw(t, b).threat.empty(); };
    for (double s = .1; s < lib.nights.call_after - .1; s += .05) { t.turn(); check(!fights(all[1]) && !fights(all[2]), "le cri précède toujours les autres"); }
    t.wait(.3);
    check(fights(all[1]) && fights(all[2]), "puis les autres viennent");
    check(!fights(all[3]), "trop loin, on n'entend pas le cri");
    check(t.count("call") == 1, "un seul cri par combat");
}

void pause(const Library& lib) {
    chapter = "la meute attend les siens";
    Vigil t(lib, when(lib, kWild, 1, 21) + 20);
    t.turn();
    t.follow(3);
    const Spot before = t.center();
    const std::vector<Id> all = beasts(t);
    for (int n = 0; n < 200; ++n) { brawl(t, all[1], t.hero); t.stand(50); t.turn(); }
    check(gap(before, t.center()) < .2, "un combat arrête la marche : " + std::to_string(gap(before, t.center())));
    for (Id b : all) if (t.realm.unit(b)) raw(t, b).threat.clear();
    t.follow(30);
    check(beasts(t).size() == 4 && t.realm.packs().size() == 1, "tout le monde est revenu");
    for (Id b : beasts(t)) check(gap(t.realm.body(b)->at, t.center()) < 12 && raw(t, b).hp == raw(t, b).hp_max && raw(t, b).threat.empty(), "remise, dans la meute : " + std::to_string(gap(t.realm.body(b)->at, t.center())) + " m");
    const Spot after = t.center();
    t.follow(10);
    check(gap(after, t.center()) > 8, "et la marche reprend");

    // L'hôte n'arrive pas à mener une bête : la meute l'attend, puis renonce et la fait rentrer.
    Vigil stuck(lib, when(lib, kWild, 1, 21) + 20, puppets());
    stuck.turn();
    stuck.follow(1);
    const std::vector<Id> four = beasts(stuck);
    const Spot hole = stuck.realm.body(four[2])->at;
    const auto led = [&](double seconds) {
        for (int n = int(seconds * 20); n > 0; --n) {
            for (Id b : four) if (b != four[2] && stuck.realm.beast(b)) stuck.realm.steer(b, stuck.realm.beast(b)->home, 1, 0, 0, 0);
            stuck.stand(50);
            stuck.turn();
        }
    };
    led(25);
    check(stuck.realm.body(four[2]) && gap(stuck.realm.body(four[2])->at, hole) < .1 && gap(stuck.center(), hole) < 25, "la meute n'abandonne pas une bête coincée : " + std::to_string(gap(stuck.center(), hole)) + " m");
    check(stuck.count("return") == 1 && stuck.last("return")->who == four[2], "puis elle la fait rentrer");
    led(20);
    check(stuck.count("home") >= 1 && stuck.last("home")->flag, "et l'hôte la pose à sa place");
}

// L'âge et la nuit ensemble. La fiche de l'âge porte déjà sa part : la nuit n'ajoute que ce que `power_max` laisse.
void ages(const Library& lib) {
    chapter = "âge et nuit";
    const night::Night& law = lib.nights;
    for (auto& old : lib.loot.ages) for (int level = 1; level <= 3; ++level) {
        const std::string where = ", " + old.id + ", niveau " + std::to_string(level);
        const uint32_t seed = aged(lib, old.id);
        Table day(lib, seed, {}, nullptr), night(lib, seed, {}, nullptr);
        night.realm.epoch = when(lib, kWild, level, 23);
        for (Table* t : {&day, &night}) { put(*t, Camp{"gueules", "ash_maw", kWild, 0, 0, 0, 0, 0, 1, 7}); t->join("passant", "axe", "Kwang", {30, 0, 0}); t->turn(); }
        const Unit &a = raw(day, only(day)), &b = raw(night, only(night));
        const Beast &da = *day.realm.beast(only(day)), &ni = *night.realm.beast(only(night));
        check(da.age == old.id && ni.age == old.id && a.stats.age == old.id && b.stats.size == a.stats.size, "même âge de jour et de nuit" + where);
        same(da.gold_mult, old.gold_mult, 1e-9, "l'or suit l'âge" + where);
        same(ni.gold_mult, old.gold_mult, 1e-9, "la nuit ne change pas l'or" + where);
        const Variant* rare = lib.loot.variant("ash_maw", da.variant);
        same(da.loot_mult, (rare ? rare->loot_mult : 1) * old.loot_mult, 1e-9, "le butin suit l'âge" + where);
        check(ni.loot_mult >= da.loot_mult && ni.loot_mult <= std::max(da.loot_mult, law.loot_max), "butin de nuit plafonné" + where);
        const double force = b.power / a.power * old.power_mult;
        check(force <= std::max(law.power_max, old.power_mult) + 1e-9, "aucun âge ne dépasse la nuit la plus dure" + where);
        if (old.power_mult >= law.power_max) check(b.hp_max == a.hp_max && b.power == a.power && b.stats.aggro == a.stats.aggro && ni.loot_mult == da.loot_mult, "déjà plus forte que la nuit, elle n'y change pas" + where);
        else {
            same(force, std::min(law.power_max, old.power_mult * law.vigor(level).power), 1e-9, "puissance" + where);
            same(b.hp_max, a.hp_max * law.vigor(level).hp, 1e-6, "vie" + where);
        }
    }
    // L'or versé est bien celui de l'âge. La bourse du jour plafonne toujours ce qu'une personne en reçoit.
    {
        Table t(lib, aged(lib, "doyen"), {}, nullptr);
        put(t, Camp{"gueules", "ash_maw", kWild, 0, 0, 0, 0, 0, 1, 7});
        const Id who = t.join("passant", "axe", "Kwang", {30, 0, 0}, true, 7), prey = (t.turn(), only(t));
        fell(t, prey, who);
        for (int n = 0; n < 20; ++n) { t.realm.steer(who, {5, 0, 0}, -1, 0, 0, 0); t.turn(); }
        const auto left = t.realm.remains().find(prey);
        check(left != t.realm.remains().end() && left->second.shares.count("passant") && left->second.shares.at("passant").gold > lib.loot.tables.at("ash_maw").gold_max, "l'or de la plus vieille");
    }
    // Une meute sort adulte, quel que soit le tirage.
    for (uint32_t seed = 1; seed <= 12; ++seed) {
        Vigil v(lib, when(lib, kWild, 3, 23), {}, 7, kWild, seed);
        v.turn();
        v.follow(2);
        check(!beasts(v).empty(), "une meute dehors");
        for (Id id : beasts(v)) check(v.realm.beast(id)->age == "adult", "une meute sort adulte");
    }
}

// Un camp endormi puis réveillé garde l'âge de ses bêtes : s'éloigner et revenir ne retire rien au sort.
void kept(const Library& lib) {
    chapter = "âge gardé";
    Table t(lib, aged(lib, "elder"), {}, nullptr);
    put(t, Camp{"gueules", "ash_maw", kWild, 0, 0, 0, 0, 0, 1, 7});
    const Id who = t.join("passant", "axe", "Kwang", {30, 0, 0}, true);
    t.turn();
    check(t.realm.beast(only(t))->age == "elder", "âge attendu");
    for (int i = 0; i < 4; ++i) {
        for (int n = 0; n < 400; ++n) { t.realm.steer(who, {900, 0, 0}, -1, 0, 0, 0); t.turn(); }
        check(beasts(t).empty(), "le camp dort");
        for (int n = 0; n < 60; ++n) { t.realm.steer(who, {30, 0, 0}, -1, 0, 0, 0); t.turn(); }
        check(beasts(t).size() == 1 && t.realm.beast(only(t))->age == "elder", "le même âge au réveil");
    }
    std::set<std::string> met;
    for (int i = 0; i < 20; ++i) {
        for (Id id : beasts(t)) if (t.realm.unit(id)) { met.insert(t.realm.beast(id)->age); fell(t, id, who); }
        for (int n = 0; n < 60; ++n) { t.realm.steer(who, {30, 0, 0}, -1, 0, 0, 0); t.turn(); }
    }
    check(met.size() > 1, "vaincue, la suivante a un autre âge");
}

void fallen(const Library& lib) {
    chapter = "bêtes vaincues";
    Vigil t(lib, when(lib, kWild, 1, 21));
    t.turn();
    t.follow(2);
    const std::vector<Id> all = beasts(t);
    fell(t, all[0], t.hero);
    t.follow(90);
    check(beasts(t).size() == 3 && !t.count("pack"), "une bête vaincue ne revient pas de la nuit : " + std::to_string(beasts(t).size()));
    for (size_t i = 1; i < all.size(); ++i) fell(t, all[i], t.hero);
    t.follow(1);
    check(beasts(t).empty() && t.count("pack") == 1 && t.last("pack")->what == "meute", "la dernière tombée, la meute a fini sa nuit");
    check(t.realm.packs().empty(), "elle ne rôde plus");
    // Le cœur de la nuit appellerait une bête de plus : elle ne sort pas seule.
    Vigil next(lib, when(lib, "suture_border", 2, 22), {}, 12, "suture_border");
    next.turn();
    next.follow(2);
    for (Id b : beasts(next)) fell(next, b, next.hero);
    next.follow(1);
    check(next.count("pack") == 1 && next.realm.watch() == night::Watch::First, "meute vaincue avant 23 h");
    next.follow(80);
    check(next.realm.watch() == night::Watch::Heart && beasts(next).empty() && next.count("pack") == 1, "rien ne la remplace avant la nuit suivante");
    next.realm.epoch = when(lib, "suture_border", 2, 21, night::Night::night_of(next.realm.clock()) + 1) - next.realm.now();
    next.wait(1);
    next.follow(3);
    check(int(beasts(next).size()) == lib.nights.levels[2].beasts, "la nuit suivante, la meute est entière : " + std::to_string(beasts(next).size()));
}

void dawn(const Library& lib) {
    chapter = "aube";
    Vigil t(lib, when(lib, kWild, 1, 4) + .9 * kSky);
    t.turn();
    t.follow(3);
    check(beasts(t).size() == 4, "une meute à l'aube");
    t.follow(6, 25);                                                                  // quelqu'un la regarde : 5 h sont passées
    check(t.realm.watch() == night::Watch::Dawn && beasts(t).size() == 4, "elle ne s'efface pas sous les yeux de quelqu'un : " + std::to_string(beasts(t).size()));
    for (Id b : beasts(t)) check(t.realm.beast(b)->moons == 0 && raw(t, b).stats.power == raw(t, b).power, "sa force de nuit est passée");
    const Id fighter = beasts(t)[0];
    for (int n = 0; n < 50 * 20; ++n) { brawl(t, fighter, t.hero); t.stand(25); t.turn(); }
    check(t.realm.watch() == night::Watch::Dawn, "encore l'aube");
    for (int n = 0; n < 12 * 20; ++n) { brawl(t, fighter, t.hero); t.stand(25); t.turn(); }
    check(t.realm.watch() == night::Watch::Day && beasts(t).size() == 1 && beasts(t)[0] == fighter, "au grand jour, seules restent celles qui se battent : " + std::to_string(beasts(t).size()));
    raw(t, fighter).threat.clear();
    for (int n = 0; n < 20 * 20; ++n) { t.realm.steer(t.hero, t.realm.body(fighter) ? t.realm.body(fighter)->at : Spot{}, 1, 0, 0, 0); t.turn(); if (t.realm.unit(fighter)) raw(t, fighter).threat.clear(); }
    check(beasts(t).empty(), "et elles partent ensuite");

    Vigil far(lib, when(lib, kWild, 1, 4) + .9 * kSky);
    far.turn();
    far.follow(3, 55);
    far.follow(6, 55);
    check(far.realm.watch() == night::Watch::Dawn && beasts(far).empty(), "dès l'aube, loin des regards, elle est partie");
    check(far.count("pack") == 0, "partir n'est pas tomber");
}

void loot(const Library& lib) {
    chapter = "butin";
    const night::Night& law = lib.nights;
    Table t(lib, aged(lib, "adult"), {}, nullptr);
    t.realm.epoch = when(lib, kWild, 3, 23);
    put(t, Camp{"gueules", "ash_maw", kWild, 0, 0, 0, 0, 0, 1, 7});
    t.join("passant", "axe", "Kwang", {30, 0, 0});
    t.turn();
    Beast& b = RealmProbe::beast(t.realm, only(t));
    const Variant* rare = lib.loot.variant("ash_maw", b.variant);
    same(b.loot_mult, (rare ? rare->loot_mult : 1) * law.vigor(3).loot, 1e-9, "la variante rare et la nuit se multiplient");
    for (auto& s : lib.creatures) for (const char* id : {"base", "lit"}) if (const Variant* v = lib.loot.variant(s.first, id)) for (int level = 0; level <= 3; ++level) {
        const double mult = law.loot(v->loot_mult, level);
        check(mult >= v->loot_mult && mult <= std::max(v->loot_mult, law.loot_max), "jamais plus que les plus vieilles bêtes : " + s.first);
    }
}

void slumber(const Library& lib) {
    chapter = "sommeil";
    Vigil t(lib, when(lib, kWild, 1, 21) + 10);
    t.turn();
    t.follow(2);
    const size_t awake = beasts(t).size();
    t.realm.steer(t.hero, {5000, 5000, 0}, 1, 0, 0, 0);
    t.wait(2);
    check(awake == 4 && beasts(t).empty() && t.realm.packs().size() == 1 && t.realm.packs()[0].alive == 4, "sans personne autour, la meute ne coûte rien mais rôde toujours");
    t.wait(60);
    t.follow(2);
    const int64_t night = night::Night::night_of(t.realm.clock());
    const night::Step want = lib.nights.pack_at(lib.nights.seed, night, "meute", night::Loop(pack().loop), double(t.realm.clock() - lib.nights.nightfall(night)) / 1000);
    check(beasts(t).size() == 4 && gap(t.center(), {want.at.x, want.at.y, 0}) < .2, "on la retrouve plus loin, où sa marche l'a menée");
}

// De jour, la nuit ne prend aucun tirage : la même graine donne la même journée avec ou sans calendrier.
void untouched(const Library& lib) {
    chapter = "le jour ne change pas";
    std::string told[2];
    for (int dated : {0, 1}) {
        Table t(lib, 77, {}, nullptr);
        if (dated) t.realm.epoch = when(lib, kWild, 0, 8);
        put(t, Camp{"gueules", "ash_maw", kWild, 12, 0, 0, 6, 0, 4, 5});
        put(t, pack());
        const Id who = t.join("chasseur", "axe", "Kwang", {}, false, 9);
        t.turn();
        for (int i = 0; i < 4; ++i) if (Id target = t.prey(who)) t.slay(who, target, 40);
        for (auto& n : t.seen) if (n.kind != "watch") told[dated] += n.kind + std::to_string(n.who) + ":" + std::to_string(n.amount) + " ";
    }
    size_t at = 0;
    while (at < told[0].size() && at < told[1].size() && told[0][at] == told[1][at]) ++at;
    check(told[0].size() > 1000, "un vrai combat : " + told[0]);
    check(told[0] == told[1], "mêmes notes, coup pour coup ; écart : « " + told[0].substr(at > 60 ? at - 60 : 0, 120) + " » et « " + told[1].substr(at > 60 ? at - 60 : 0, 120) + " »");
}

void refusals(const Library& lib) {
    chapter = "meutes refusées";
    std::string error;
    const auto worse = [&](const Camp& c, const char* says) { check(!lib.valid(c, error) && error.find(says) != std::string::npos, std::string(says) + " attendu : « " + error + " »"); };
    check(lib.valid(pack(), error), error);
    { Camp c = pack(); c.loop = {{0, 0, 0}, {5, 0, 0}}; worse(c, "boucle trop courte"); }
    { Camp c = pack(); c.loop = {{3, 3, 0}}; worse(c, "boucle trop courte"); }
    { Camp c = pack(); c.loop.assign(600, {0, 0, 0}); c.loop[0].x = 50; worse(c, "trop détaillée"); }
    { Camp c = pack(); c.loop[1].y = kNan; worse(c, "boucle invalide"); }
    { Camp c = pack(); c.loop[2].z = kInf; worse(c, "boucle invalide"); }
    { Camp c = pack(); c.members = {"ash_maw", "nobody"}; worse(c, "créature inconnue"); }
    for (const char* kind : {"plate_breaker", "strata_burrower", "pod_spitter"}) { Camp c = pack(); c.members = {"ash_maw", kind}; worse(c, "ni boss"); }
    { Camp c = pack(); c.members.assign(lib.nights.formation.size() + 1, "ash_maw"); worse(c, "trop nombreuse"); }
    { Camp c = pack("meute", "titan_furrow"); worse(c, "créature inconnue"); }
    { Camp c = pack("meute", "nulle_part"); worse(c, "zone inconnue"); }
    { Camp c = pack(); c.level = 999; worse(c, "niveau invalide"); }
    Table t(lib, 1, {}, nullptr);
    put(t, pack());
    check(!t.realm.add(pack(), error), "deux meutes ne portent pas le même nom");
    chapter = "table abîmée";
    const auto spoiled = [&](const char* from, const char* to, const char* says) {
        auto tables = read_tables("design/data");
        std::string& text = tables["night"];
        const size_t at = text.find(from);
        check(at != std::string::npos, std::string("introuvable : ") + from);
        if (at == std::string::npos) return;
        text.replace(at, std::string(from).size(), to);
        Library other;
        check(!other.load(tables, error) && error.find(says) != std::string::npos, std::string(says) + " attendu : « " + error + " »");
    };
    spoiled("\"zone_id\": \"ash_ravine\"", "\"zone_id\": \"orea_quay\"", "zone");
    spoiled("\"orea_underways\", ", "", "zone dangereuse oubliée");
    spoiled("\"zone_id\": \"titan_furrow\"", "\"zone_id\": \"titan_furow\"", "titan_furrow");
    spoiled("[\"ash_maw\", ", "[\"nobody\", ", "créature inconnue");
    spoiled("[\"ash_maw\", ", "[\"plate_breaker\", ", "ni boss");
    spoiled("\"power\": 1.9", "\"power\": 2.5", "power");
}

struct Lived { size_t beasts = 0, calls = 0, loots = 0, packs = 0; };

// Une nuit entière, du crépuscule au matin : cinq joueurs vont ensemble vers la bête la plus proche. Rien ne doit jamais se contredire.
void whole_night(const Library& lib, int level, uint32_t seed, Lived& lived) {
    Table t(lib, seed, {}, nullptr);
    t.realm.epoch = when(lib, kWild, level, 23) - 3.2 * kSky;
    Rng dice(4242 + seed);
    for (int i = 0; i < 6; ++i) {
        Camp c = pack(("meute_" + std::to_string(i)).c_str());
        for (auto& p : c.loop) { p.x += 90 * (i % 3); p.y += 90 * (i / 3); }
        put(t, c);
    }
    put(t, Camp{"gueules", "ash_maw", kWild, -40, -40, 0, 8, 0, 4, 7});
    std::vector<Id> who;
    for (const char* cls : {"blade", "axe", "staff", "necromancer", "bow"}) who.push_back(t.join(cls, cls, "Kwang", {120 + 2.0 * double(who.size()), 120, 0}, false, level == 1 ? 12 : 20));  // ces robots jouent mal : pour tuer pendant une chasse, il leur faut de l'avance
    double heading = 0;
    size_t most = 0;
    while (t.realm.now() < 11 * kSky) {
        const Spot lead = t.realm.body(who[0])->at;
        if (dice.next() < .005) heading = dice.next() * 6.2832;
        if (gap(lead, {200, 200, 0}) > 200) heading = std::atan2(200 - lead.y, 200 - lead.x);
        if (const Id seen = t.prey(who[0]); seen && gap(lead, t.realm.body(seen)->at) < 70) heading = std::atan2(t.realm.body(seen)->at.y - lead.y, t.realm.body(seen)->at.x - lead.x);
        for (Id h : who) {
            const Unit* u = t.realm.unit(h);
            if (!u->alive) { t.realm.request(h, "rise", {}); continue; }
            const Spot a = t.realm.body(h)->at;
            const Id prey = t.prey(h);
            const bool near = prey && gap(lead, t.realm.body(prey)->at) < 25;
            const Spot goal = near ? t.realm.body(prey)->at : Spot{lead.x + 4 * std::cos(heading), lead.y + 4 * std::sin(heading), 0};
            const bool far = gap(a, goal) > (near ? 1.4 : .5);
            t.realm.walk(h, far ? goal.x - a.x : 0, far ? goal.y - a.y : 0);
            if (near) for (auto& ab : u->stats.abilities) if (t.realm.cast(h, ab.id, prey).ok) break;
        }
        t.turn();
        most = std::max(most, beasts(t).size());
        for (auto& b : t.realm.bodies()) check(std::isfinite(b.second.at.x) && std::isfinite(b.second.at.y) && std::isfinite(b.second.at.z), "position perdue");
    }
    for (Id h : who) t.realm.leave(h);
    t.wait(30);
    lived.beasts = std::max(lived.beasts, most);
    lived.calls += size_t(t.count("call"));
    lived.loots += size_t(t.count("loot"));
    lived.packs += size_t(t.count("pack"));
    check(t.realm.watch() == night::Watch::Day && beasts(t).empty() && t.realm.packs().empty(), "au matin, plus rien ne rôde");
}

// Douze nuits et non une seule : le sort d'une nuit tient à quelques coups de dés, et il en faut plusieurs pour voir des cris, du butin et des meutes vaincues.
void whole_nights(const Library& lib, int level) {
    chapter = level == 1 ? "nuits calmes entières" : "nuits de chasse entières";
    Lived all;
    for (uint32_t seed = 1; seed <= 12; ++seed) whole_night(lib, level, seed, all);
    const std::string lived = std::to_string(all.beasts) + " bêtes à la fois, " + std::to_string(all.calls) + " cris, " + std::to_string(all.loots) + " butins, meutes vaincues : " + std::to_string(all.packs);
    check(all.beasts >= 8 && all.calls > 12 && all.loots > 120 && all.packs > 1, "les nuits ont vécu : " + lived);
    std::printf("%s : %s\n", chapter, lived.c_str());
}

}  // namespace

int main(int argc, char** argv) {
    Library lib;
    std::string error;
    if (argc != 2 || !lib.load(read_tables(argv[1]), error)) { std::printf("données refusées : %s\n", error.c_str()); return 2; }
    for (auto run : {hours, safe, strength, ages, kept, spared, summoned, turning, sizes, walk, shy, call, pause, fallen, dawn, loot, slumber, untouched, refusals}) run(lib);
    for (int level : {1, 3}) whole_nights(lib, level);
    if (failures) { std::printf("%d echec(s)\n", failures); return 1; }
    std::printf("OK nuit : heures, zones sûres, force, âges, renforts, taille, marche, apparition, appel, attente, vaincues, aube, butin, sommeil, refus, nuit entière\n");
    return 0;
}
