// Tomber : ce qui reste là-bas, ce qui reste sur soi, qui peut le reprendre, et ce qu'une ruse ne donne pas.
#include <algorithm>

#include "zone/table_test.h"

static const char *kWild = "seed_fold", *kDuel = "suture_border", *kTown = "orea_refuge";
static std::string ground = kWild;                             // zone où tout se passe, dite par l'hôte
static Host told() { Host h; h.zone = [](const Spot&) { return ground; }; return h; }

static std::string first(const Table& t) { return t.realm.bundles().empty() ? "" : t.realm.bundles().begin()->second.holder; }
static int64_t held(Table& t, const std::string& holder, const std::string& item) { return t.realm.ledger.count(holder, item); }
static void sound(Table& t, const char* what) { for (auto& bad : t.realm.ledger.audit()) check(false, std::string(what) + " : " + bad); }

static void down(Table& t, Id id) {
    Unit& u = raw(t, id);
    u.hp = 0;
    u.alive = false;
    hero(t, id).fell = t.realm.now();
}
static void die(Table& t, Id id) {
    down(t, id);
    t.wait(t.realm.library.rules.rise_wait + .1);
    accepted(t.realm.request(id, "rise", {}), "se réveiller au refuge");
    t.turn();
}
static void calm(Table& t) { t.wait(t.realm.library.falls.calm + .1); }

static void falling(const Library& lib) {
    chapter = "tomber";
    ground = kWild;
    Table t(lib, 1, told(), nullptr);
    t.realm.shrine = {100, 0, 0};
    const Id me = t.join("lune", "axe", "Kwang", {5, 5, 0}, false, 14);
    give(t, "lune", "strata_axe", 1);
    give(t, "lune", "ore_fragment", 7);
    accepted(t.realm.request(me, "equip", {"strata_axe"}), "porter une belle hache");
    check(t.realm.ledger.apply({{"", "v:lune", "gallery_boots", 1, "test"}}, t.error), t.error);
    t.turn();
    const double strong = raw(t, me).power;
    const int64_t gold = t.gold("lune");
    const Risk before = t.realm.risk(me);
    check(before.loses && !before.others && !before.young && before.goods.at("strata_axe") == 1 && before.goods.at("ore_fragment") == 7 && !before.goods.count("tide_axe"), "ce que l'on risque se lit avant");
    same(before.keep, 72 * 3600, 0, "trois jours");

    die(t, me);
    check(t.realm.bundles().size() == 1 && t.count("bundle") == 1, "un baluchon, annoncé une fois");
    const std::string k = first(t);
    const Bundle& left = t.realm.bundles().begin()->second;
    check(std::hypot(left.at.x - 5, left.at.y - 5) < 1e-6 && left.zone == kWild && left.owner == "lune" && !left.others, "là où l'on est tombé, et non au refuge");
    check(std::hypot(t.realm.body(me)->at.x - 100, t.realm.body(me)->at.y) < 1e-6, "réveil au refuge");
    check(held(t, k, "strata_axe") == 1 && held(t, k, "ore_fragment") == 7 && !t.bag("lune", "ore_fragment"), "porté ou dans le sac, tout y est");
    check(held(t, "w:lune", "tide_axe") == 1 && !t.bag("lune", "tide_axe") && held(t, "w:lune", "travel_cloak") == 1, "l'arme de départ reprend sa place dans la main");
    check(raw(t, me).power < strong && raw(t, me).stats.key == "axe", "on se réveille moins fort, mais de la même école");
    check(t.gold("lune") == gold && t.realm.record("lune")->level == 14 && held(t, "v:lune", "gallery_boots") == 1, "or, niveau et coffre ne risquent rien");
    sound(t, "après la chute");

    // Relevée avant de renoncer : rien ne tombe.
    calm(t);
    give(t, "lune", "ore_fragment", 2);
    down(t, me);
    t.wait(1);
    raw(t, me).alive = true;
    raw(t, me).hp = 10;
    t.wait(lib.rules.rise_auto + 1);
    check(t.realm.bundles().size() == 1 && t.bag("lune", "ore_fragment") == 2, "qui est relevée ne perd rien");

    // Attendre à terre finit par compter aussi.
    down(t, me);
    t.wait(lib.rules.rise_auto + .2);
    check(raw(t, me).alive && t.realm.bundles().size() == 2, "sans rien demander, on se réveille au refuge et le baluchon reste");

    // Une fois son arme de départ donnée, on tombe vraiment sans arme, et la zone tient debout.
    check(t.realm.ledger.apply({{"w:lune", "", "tide_axe", 1, "test"}}, t.error), t.error);
    give(t, "lune", "strata_axe", 1);
    accepted(t.realm.request(me, "equip", {"strata_axe"}), "porter la seconde hache");
    t.turn();
    die(t, me);
    check(t.realm.bundles().size() == 3 && !held(t, "w:lune", "strata_axe") && raw(t, me).alive && raw(t, me).power > 0, "les mains vides, mais debout");
    give(t, "lune", "tide_axe", 1);
    accepted(t.realm.request(me, "equip", {"tide_axe"}), "et l'on peut reprendre une arme");
    sound(t, "mains vides");
}

static void nothing(const Library& lib) {
    chapter = "ne rien perdre";
    for (auto& c : {std::make_pair(kWild, 7), std::make_pair(kTown, 20), std::make_pair("echo_arena", 20), std::make_pair("", 20)}) {
        ground = c.first;
        Table t(lib, 1, told(), nullptr);
        const Id me = t.join("lune", "blade", "Yin", {}, false, c.second);
        give(t, "lune", "ore_fragment", 3);
        check(!t.realm.risk(me).loses && t.realm.risk(me).young == (c.second == 7), std::string("rien à craindre : ") + c.first);
        die(t, me);
        check(t.realm.bundles().empty() && t.bag("lune", "ore_fragment") == 3, std::string("rien n'est tombé : ") + c.first);
    }
    ground = kWild;
    Table t(lib, 1, told(), nullptr);
    const Id me = t.join("lune", "blade", "Yin", {}, false, 20);
    die(t, me);
    check(t.realm.bundles().empty(), "avec ses seules pièces de départ, aucun baluchon vide");
    std::string quest, bought;
    for (auto& i : lib.items) if (!i.second.falls) (i.second.tradable ? bought : quest) = i.first;
    give(t, "lune", "ore_fragment", 1);
    give(t, "lune", quest, 1);
    give(t, "lune", bought, 1);
    die(t, me);
    check(t.realm.bundles().size() == 1 && t.bag("lune", quest) == 1 && t.bag("lune", bought) == 1, "ni objet de quête, ni achat : " + quest + ", " + bought);

    // Le Sceau se brise à la place du reste, une fois, et seulement s'il sauve quelque chose.
    give(t, "lune", lib.falls.seal, 1);
    give(t, "lune", "ore_fragment", 4);
    check(t.realm.risk(me).seals == 1, "le Sceau se voit avant");
    die(t, me);
    check(t.realm.bundles().size() == 1 && t.bag("lune", "ore_fragment") == 4 && !t.bag("lune", lib.falls.seal) && t.count("seal") == 1, "le Sceau a tout sauvé");
    die(t, me);
    check(t.realm.bundles().size() == 2 && !t.bag("lune", "ore_fragment"), "mais une seule fois");
    sound(t, "sceau");
}

static void untying(const Library& lib) {
    chapter = "dénouer";
    ground = kWild;
    Table t(lib, 1, told(), nullptr);
    const Id me = t.join("lune", "axe", "Kwang", {}, false, 14), other = t.join("brune", "axe", "Kwang", {1, 0, 0}, false, 14);
    t.realm.shrine = {20, 0, 0};
    give(t, "lune", "ore_fragment", 5);
    die(t, me);
    const std::string k = first(t);
    refused(t.realm.request(me, "use", {k}), "Trop loin", "de loin");
    refused(t.realm.request(other, "use", {k}), "Il n’y a rien ici pour toi", "celui d'une autre, en frontière");
    refused(t.realm.request(me, "use", {"k:999"}), "Il n’y a rien ici pour toi", "un baluchon inventé");
    refused(t.realm.request(me, "use", {"k:-1"}), "Cible inconnue", "un nom mal écrit");
    refused(t.realm.request(me, "use", {"k:99999999999999"}), "Cible inconnue", "un nombre trop long");
    check(t.go(me, 1, 0), "y revenir");
    hero(t, me).fought = t.realm.now();
    refused(t.realm.request(me, "use", {k}), "Impossible en combat", "en combat");
    calm(t);

    accepted(t.realm.request(me, "use", {k}), "commencer");
    refused(t.realm.request(me, "use", {k}), "Tes mains sont déjà sur le nœud", "recommencer ne remet pas le temps à zéro");
    t.wait(lib.falls.untie - .2);
    check(!t.bag("lune", "ore_fragment"), "le nœud tient encore");
    t.wait(.3);
    check(t.bag("lune", "ore_fragment") == 5 && t.realm.bundles().empty() && t.count("untied") == 1 && t.last("untied")->flag, "tout revient d'un bloc");

    // Ce qui fait lâcher le nœud.
    die(t, me);
    const std::string again = first(t);
    const auto begin = [&](const char* what) {
        if (!raw(t, me).alive) die(t, me);
        check(t.go(me, 1, 0), what);
        calm(t);
        fresh(t, me);
        accepted(t.realm.request(me, "use", {again}), what);
        t.wait(2);
        check(hero(t, me).knot != 0, std::string(what) + " : les mains sur le nœud");
    };
    const auto lost = [&](const char* why, const char* what) {
        t.turn();
        t.turn();
        check(!hero(t, me).knot && t.last("loosen") && t.last("loosen")->why == why, std::string(what) + " : " + (t.last("loosen") ? t.last("loosen")->why : "rien"));
        t.wait(lib.falls.untie);
        check(t.realm.bundles().count(Id(std::stoul(again.substr(2)))) == 1, std::string(what) + " : rien n'est pris");
    };
    begin("frappée");
    hero(t, me).fought = t.realm.now();
    lost("Le combat t’a interrompu", "frappée");
    begin("esquive");
    accepted(t.realm.dodge(me, 1, 0), "esquiver");
    lost("Le combat t’a interrompu", "esquive");
    begin("marche");
    for (int n = 0; n < 6; ++n) { t.realm.walk(me, 1, 0); t.turn(); }
    t.realm.walk(me, 0, 0);
    lost("Tu as bougé", "marche");
    begin("départ");
    t.realm.leave(me);
    t.wait(lib.falls.untie);
    check(t.realm.bundles().size() == 1, "partir en dénouant ne prend rien");
    sound(t, "dénouer");
}

static void raiders(const Library& lib) {
    chapter = "au premier qui le dénoue";
    ground = kDuel;
    Table t(lib, 1, told(), nullptr);
    const Id me = t.join("lune", "axe", "Kwang", {}, false, 1), a = t.join("alix", "axe", "Kwang", {1, 0, 0}), b = t.join("brune", "axe", "Kwang", {0, 1, 0});
    t.realm.shrine = {50, 0, 0};
    give(t, "lune", "ore_fragment", 5);
    check(t.realm.risk(me).others, "et cela se lit avant d'entrer");
    die(t, me);
    const std::string k = first(t);
    check(t.last("bundle")->flag && t.realm.unties(a, t.realm.bundles().begin()->second), "à tout niveau, il est à qui le dénoue");
    accepted(t.realm.request(a, "use", {k}), "alix commence");
    t.wait(1);
    accepted(t.realm.request(b, "use", {k}), "brune aussi");
    t.wait(lib.falls.untie + .1);
    check(t.bag("alix", "ore_fragment") == 5 && !t.bag("brune", "ore_fragment") && t.realm.bundles().empty(), "la première prend tout");
    check(!t.last("untied")->flag && t.last("loosen")->who == b && t.last("loosen")->why == "Il n’y a plus rien ici", "et la seconde l'apprend");
    sound(t, "à deux sur le même nœud");
}

static void leaving(const Library& lib) {
    chapter = "couper sa connexion";
    ground = kWild;
    Table t(lib, 1, told(), nullptr);
    t.realm.shrine = {50, 0, 0};
    Id me = t.join("lune", "bow", "Voyageur", {3, 0, 0}, false, 14);
    give(t, "lune", "ore_fragment", 5);
    same(t.realm.lingers(me), 0, 0, "au calme, on part tout de suite");
    hero(t, me).fought = t.realm.now();
    same(t.realm.lingers(me), lib.falls.linger, 1e-9, "en combat, le personnage reste");
    t.wait(5);
    same(t.realm.lingers(me), lib.falls.linger - 5, .1, "le temps du calme");
    hero(t, me).fought = t.realm.now();
    ground = kTown;
    same(t.realm.lingers(me), 0, 0, "en ville, rien ne retient");
    ground = kWild;
    same(t.realm.lingers(999), 0, 0, "personne");
    down(t, me);
    t.turn();
    same(t.realm.lingers(me), 0, 0, "à terre, il n'y a plus rien à attendre");
    t.realm.leave(me);
    check(t.realm.bundles().size() == 1 && !t.bag("lune", "ore_fragment"), "partir à terre, c'est renoncer");
    me = t.join("lune", "bow", "Voyageur", {3, 0, 0}, false, 14);
    check(std::hypot(t.realm.body(me)->at.x - 50, t.realm.body(me)->at.y) < 1e-6 && raw(t, me).alive, "et l'on revient au refuge");
    t.turn();
    t.realm.leave(me);
    check(t.realm.bundles().size() == 1, "sans rien perdre de plus");
    sound(t, "départs");
}

static void ageing(const Library& lib) {
    chapter = "le temps passe";
    ground = kWild;
    Table t(lib, 1, told(), nullptr);
    const Id me = t.join("lune", "axe", "Kwang", {}, false, 14);
    std::string relic;                                         // une chose unique, qui tombe
    for (auto& i : lib.items) if (i.second.falls && lib.falls.back.count(i.second.rarity)) relic = i.first;
    check(!relic.empty(), "aucune chose unique dans les données");
    for (int n = 1; n <= lib.falls.open; ++n) { give(t, "lune", "ore_fragment", n); if (n == 1) give(t, "lune", relic, 1); die(t, me); }
    check(int(t.realm.bundles().size()) == lib.falls.open, "trois baluchons attendent");
    const std::string old = first(t);
    give(t, "lune", "ore_fragment", 9);
    die(t, me);
    check(int(t.realm.bundles().size()) == lib.falls.open && first(t) != old && !held(t, old, "ore_fragment"), "le quatrième fait perdre le plus ancien");
    check(t.bag("lune", relic) + held(t, t.realm.bundles().rbegin()->second.holder, relic) == 1, "mais la chose unique n'est pas perdue");
    sound(t, "quatrième chute");

    for (auto& b : RealmProbe::bundles(t.realm)) b.second.until = t.realm.now() + .5;
    t.wait(lib.rules.scan + 1);
    check(t.realm.bundles().empty() && t.bag("lune", relic) == 1 && !t.bag("lune", "ore_fragment"), "après trois jours, seul l'unique revient");
    sound(t, "temps passé");

    // Parti dans une autre zone : la chose unique l'attend ici, au lieu de disparaître avec le reste.
    die(t, me);
    t.realm.leave(me);
    Passage away;
    check(t.realm.depart("lune", away, t.error), t.error);
    for (auto& b : RealmProbe::bundles(t.realm)) b.second.until = t.realm.now();
    t.wait(lib.rules.scan + 1);
    check(t.realm.bundles().size() == 1 && held(t, first(t), relic) == 1, "elle attend");
    check(t.realm.settle(away, t.error), t.error);
    t.wait(lib.rules.scan + 1);
    check(t.realm.bundles().empty() && t.bag("lune", relic) == 1, "et le rejoint à son retour");
    sound(t, "ailleurs");
}

static void places(const Library& lib) {
    chapter = "où l'on tombe";
    Table t(lib, 1, {}, nullptr);
    check(t.realm.zone_at({}).empty(), "une carte vide n'a pas de zone");
    put(t, thing("well", "clue", kTown, {0, 0, 0}));
    Camp camp;
    camp.key = "crabs";
    camp.creature = lib.creatures.begin()->first;
    camp.zone = kWild;
    camp.x = 100;
    camp.radius = 5;
    put(t, camp);
    check(t.realm.zone_at({10, 0, 0}) == kTown && t.realm.zone_at({90, 0, 0}) == kWild, "sans réponse de l'hôte, le lieu ou le camp le plus proche");
    Host lost;
    lost.zone = [](const Spot&) { return std::string("nulle_part"); };
    Table u(lib, 1, std::move(lost), nullptr);
    put(u, thing("well", "clue", kTown, {0, 0, 0}));
    check(u.realm.zone_at({}) == kTown, "une zone inconnue ne compte pas");
}

// Au hasard : recevoir, tomber, dénouer, partir, revenir. Rien ne se double ni ne se perd.
static void chaos(const Library& lib) {
    chapter = "au hasard";
    std::vector<std::string> goods;
    for (auto& i : lib.items) goods.push_back(i.first);
    const std::vector<std::string> grounds = {kWild, kDuel, kTown, "echo_arena"};
    Rng dice(7);
    const auto pick = [&](size_t n) { return size_t(dice.next() * double(n)); };
    for (int life = 0; life < 6; ++life) {
        Table t(lib, uint32_t(life + 1), told(), nullptr);
        const std::vector<const char*> names = {"alix", "brune", "cleo"};
        for (auto key : names) t.join(key, "staff", "Yin", {}, false, 5 + 5 * life);
        for (int n = 0; n < 500; ++n) {
            const char* key = names[pick(3)];
            const Id id = t.realm.record(key)->online;
            switch (pick(8)) {
                case 0: case 1: give(t, key, goods[pick(goods.size())], int64_t(1 + pick(3))); break;
                case 2: ground = grounds[pick(4)]; break;
                case 3: if (id && raw(t, id).alive) { raw(t, id).hp = 0; raw(t, id).alive = false; hero(t, id).fell = t.realm.now(); } break;
                case 4: if (id) t.realm.request(id, "rise", {}); break;
                case 5: if (id && !t.realm.bundles().empty()) { auto k = t.realm.bundles().begin(); std::advance(k, pick(t.realm.bundles().size())); t.realm.request(id, "use", {k->second.holder}); } break;
                case 6: if (id) t.realm.leave(id); else t.join(key, "staff", "Yin", {}, false, 5); break;
                default: t.wait(double(pick(5)));
            }
            t.turn();
            std::map<std::string, int> waiting;
            for (auto& b : t.realm.bundles()) { ++waiting[b.second.owner]; check(!t.realm.ledger.content(b.second.holder).empty(), "baluchon vide"); }
            for (auto& w : waiting) check(w.second <= lib.falls.open, "trop de baluchons");
            sound(t, "au hasard");
            if (failures) return;
        }
    }
}

static void tables(const std::map<std::string, std::string>& texts) {
    chapter = "données abîmées";
    struct Case { const char *table, *from, *to, *says; };
    const Case cases[] = {
        {"falls", "\"from_level\": 8", "\"from_level\": 0", "frontier_pve"},
        {"falls", "\"keep_h\": 24", "\"keep_h\": 0", "opt_in_pvp"},
        {"falls", "\"arena\": null", "\"arene\": null", "arena"},
        {"falls", "\"open_max\": 3", "\"open_max\": 0", "chute"},
        {"falls", "\"untie_s\": 8", "\"untie_s\": -8", "chute"},
        {"falls", "\"linger_s\": 20", "\"linger\": 20", "chute"},
        {"falls", "\"seal_item\": \"rebirth_seal\"", "\"seal_item\": \"rebirth\"", "chute"},
    };
    for (auto& c : cases) {
        auto copy = texts;
        const size_t at = copy[c.table].find(c.from);
        check(at != std::string::npos, std::string("texte à abîmer absent : ") + c.from);
        if (at == std::string::npos) continue;
        copy[c.table].replace(at, std::string(c.from).size(), c.to);
        Library lib;
        std::string error;
        check(!lib.load(copy, error) && error.find(c.says) != std::string::npos, std::string(c.to) + " : « " + error + " »");
    }
}

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    const auto texts = read_tables(argv[1]);
    Library lib;
    std::string error;
    if (!lib.load(texts, error)) { std::printf("ECHEC lecture : %s\n", error.c_str()); return 1; }
    falling(lib);
    nothing(lib);
    untying(lib);
    raiders(lib);
    leaving(lib);
    ageing(lib);
    places(lib);
    chaos(lib);
    tables(texts);
    if (failures) { std::printf("%d echec(s)\n", failures); return 1; }
    std::printf("OK chutes : ce qui tombe, ce qui reste, denouer, rester la, le temps qui passe, 3000 gestes au hasard\n");
    return 0;
}
