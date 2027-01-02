// Le lien de zone, pris à part : ce que le Royaume, l'hôte, les joueurs et les pannes peuvent lui faire, et ce qu'il doit tenir.
// Les enchaînements viennent pour la plupart de trois relectures : chacun était un défaut.
#include <cstdio>
#include <cstring>
#include <type_traits>

#include "toy_zone.h"

using namespace aelyra::net;

static int failed = 0, checked = 0;
static const char* story = "";
static void check(bool ok, const char* what) {
    ++checked;
    if (!ok) ++failed, std::printf("échec : %s : %s\n", story, what);
}
static double not_a_number() { const uint64_t bits = 0x7FF8000000000000ull; double v; std::memcpy(&v, &bits, 8); return v; }

// Ce que la zone dit au Royaume, décodé.
struct Seen {
    std::vector<zone_up::Gone> gone;
    std::vector<zone_up::Fact> facts;
    std::vector<zone_up::Here> here;
    std::vector<PersonRow> rows;
    std::vector<zone_up::Keep> keeps;
    std::vector<uint64_t> opened, closed;
    std::vector<uint32_t> beats;
    std::string order;  // première lettre de chaque message, dans l'ordre
    int people = 0, arrived = 0, stays = 0, ready = 0, doors = 0, signals = 0, stops = 0;
    template <class M> void operator()(const M& m) {
        using namespace zone_up;
        if constexpr (std::is_same_v<M, Gone>) gone.push_back(m), order += 'g';
        if constexpr (std::is_same_v<M, Fact>) facts.push_back(m), order += 'f';
        if constexpr (std::is_same_v<M, Here>) here.push_back(m), order += 'h';
        if constexpr (std::is_same_v<M, People>) rows.insert(rows.end(), m.rows.begin(), m.rows.end()), ++people, order += 'p';
        if constexpr (std::is_same_v<M, Keep>) keeps.push_back(m);
        if constexpr (std::is_same_v<M, Opened>) opened.push_back(m.scene);
        if constexpr (std::is_same_v<M, Closed>) closed.push_back(m.scene), order += 'c';
        if constexpr (std::is_same_v<M, Beat>) beats.push_back(m.n), order += 'b';
        if constexpr (std::is_same_v<M, Ready>) ++ready, order += 'r';
        if constexpr (std::is_same_v<M, Arrived>) ++arrived, order += 'a';
        if constexpr (std::is_same_v<M, Stays>) ++stays;
        if constexpr (std::is_same_v<M, Door>) ++doors;
        if constexpr (std::is_same_v<M, Signal>) ++signals;
        if constexpr (std::is_same_v<M, Stop>) ++stops, order += 's';
    }
};

// Un Royaume réduit à ce que l'essai lui fait dire, devant une vraie zone.
struct Bench {
    uint64_t now = 1'000'000, realm = 5'000'000'000ull;  // l'heure de la zone, et l'avance du Royaume
    ToyZone zone;
    Seen seen;
    bool answers = true, bank = false;                   // répond aux battements ; enregistre chaque fait dès qu'il arrive
    size_t counted = 0;

    explicit Bench(uint8_t slots = 4, uint64_t unload = 0) : zone("z0", 42, 7000, slots, 100, unload) {}
    static std::array<uint8_t, 16> ticket(uint8_t n) { std::array<uint8_t, 16> t; t.fill(n); return t; }
    void pump() {
        while (!zone.link.out.empty()) {
            std::vector<std::string> out;
            out.swap(zone.link.out);
            for (auto& b : out) check(zone_up::decode(b, seen), "le Royaume sait lire tout ce que dit la zone");
            auto beats = std::move(seen.beats);
            seen.beats.clear();
            for (; bank && counted < seen.facts.size(); ++counted) noted(seen.facts[counted].n);
            if (answers) for (uint32_t n : beats) { zone_down::Beat m; m.n = n; m.server_ms = realm + now; say(m); }
        }
    }
    template <class M> void say(const M& m) {
        const std::string b = encode(m);
        check(!b.empty(), "message d'essai bien formé");
        zone.receive(now, b);
        pump();
    }
    void hello() {
        seen = Seen();
        counted = 0;
        zone.link.connected(now);
        zone_down::Hello m;
        m.contract = kContract, m.server_ms = realm + now, m.opened_ms = realm;
        m.pace = {60000, 15000, 10000, 30000, 600000, 15000};
        say(m);
    }
    void run(uint64_t ms) { for (const uint64_t end = now + ms; now < end;) now += 100, zone.tick(now), pump(); }
    void open(uint64_t scene) { zone_down::Open m; m.scene = scene, m.region = "orea", m.deed = ticket(uint8_t(scene)); say(m); run(300); }
    void start(uint8_t slots = 1) { hello(); for (uint8_t s = 1; s <= slots; ++s) open(s); }
    void expect(const std::string& who, uint64_t epoch, uint8_t t, Dossier d = {}, uint64_t scene = 1) {
        zone_down::Expect m;
        m.who = who, m.hero.name = "Nom " + std::to_string(epoch), m.epoch = epoch, m.scene = scene, m.ticket = ticket(t), m.deed = ticket(uint8_t(epoch));
        m.key.fill(t), m.lives_ms = 90000, m.dossier = std::move(d);
        say(m);
    }
    template <class M> void place(const std::string& who, uint64_t epoch, M m = {}) { m.who = who, m.epoch = epoch; say(m); }
    void release(const std::string& who, uint64_t epoch, bool at_once = false) { zone_down::Release m; m.now = at_once; place(who, epoch, m); }
    void drop(const std::string& who, uint64_t epoch) { place<zone_down::Drop>(who, epoch); }
    void noted(uint64_t n) { zone_down::Noted m; m.n = n, m.ok = true; say(m); }
    bool login(uint8_t t, uint32_t connection) { const bool ok = zone.login(now, ticket(t), connection); pump(); return ok; }
    void hangup(uint32_t connection, bool politely) { zone.hangup(now, connection, politely); pump(); }
    uint64_t fact(const std::string& who, std::vector<Value> args = {Value::of("crabe")}, const char* kind = "slain") {
        const uint64_t n = zone.link.fact(now, who, kind, std::move(args));
        zone.obey(now);
        pump();
        return n;
    }
    const Body* body(const std::string& who) const { return zone.link.find(who); }
    Toy& toy(const std::string& who) { return zone.toys[who]; }
    int said(const std::string& start) const { int n = 0; for (auto& e : zone.events) n += e.compare(0, start.size(), start) == 0; return n; }
    bool sound() const { return !said("bug"); }
};

static Dossier copy(uint64_t epoch, uint32_t rev, const char* state) { Dossier d; d.epoch = epoch, d.rev = rev, d.state = state; return d; }
static bool dated(const Dossier& d, uint64_t epoch, uint32_t rev, const char* state) { return d.epoch == epoch && d.rev == rev && d.state == state; }

// -- départs ------------------------------------------------------------------------------
static void door_and_second_ticket() {
    story = "porte demandée, puis second ticket";
    for (bool second : {false, true}) {
        Bench b;
        b.start();
        b.expect("c:x", 1, 1);
        b.login(1, 11);
        b.expect("c:x", 1, 2);           // le client revient alors que son corps est là : nouveau ticket, même séjour
        b.toy("c:x").fighting = true;
        const uint64_t n = b.fact("c:x");
        b.fact("c:x");
        b.release("c:x", 1);
        if (second) check(b.login(2, 22), "le second ticket ouvre");
        b.zone.events.clear();
        b.noted(n);                      // il reste un fait à enregistrer
        b.run(500);
        check(!b.said("left"), "personne ne part tant qu'un fait est dû");
        b.run(40000);                    // la banque ne répond plus
        check(b.seen.stays == 1, "le Royaume apprend que la personne reste");
        check(b.said("refused") == 1, "et l'hôte aussi");
        std::string why;
        check(b.zone.link.door(b.now, "c:x", "jetty", why), "elle peut redemander un passage");
        check(b.sound(), "l'hôte n'a reçu que des ordres sensés");
    }
}

static void lost_while_leaving() {
    story = "connexion perdue pendant un départ refusé par l'hôte";
    Bench b;
    b.start();
    b.expect("c:x", 1, 1);
    b.login(1, 11);
    b.toy("c:x").fighting = true;
    b.release("c:x", 1);
    check(b.seen.stays == 1, "refus dit au Royaume");
    b.hangup(11, false);
    b.run(29000);
    check(b.zone.toys.count("c:x"), "le corps reste trente secondes en combat");
    b.run(3000);
    check(!b.zone.toys.count("c:x") && b.seen.gone.size() == 1, "puis il est rendu");
}

static void stubborn_host() {
    story = "un hôte qui refuse un départ forcé";
    Bench b;
    b.start();
    b.expect("c:x", 1, 1);
    b.login(1, 11);
    ZoneLink& link = b.zone.link;
    zone_down::Release m;
    m.who = "c:x", m.epoch = 1, m.now = true;
    link.receive(b.now, encode(m));
    for (int i = 0; i < 3; ++i) {
        check(link.orders.size() == 1 && link.orders[0].kind == Order::Leave && link.orders[0].forced, "l'ordre repart, toujours forcé");
        link.orders.clear();
        link.stays(b.now, "c:x", "non");
        link.tick(b.now += 100);
    }
    check(b.seen.stays == 0, "le Royaume n'entend pas que la personne reste");
}

static void fresh_state_on_every_way_out() {
    story = "chaque sortie rend le dossier du moment";
    for (int way = 0; way < 5; ++way) {
        Bench b;
        b.start();
        b.expect("c:x", 7, 1, copy(3, 4, "10"));
        b.login(1, 11);
        b.toy("c:x").steps = 25;
        b.toy("c:x").fighting = way < 4;
        if (way == 0) b.release("c:x", 7, true);
        if (way == 1) b.drop("c:x", 7);
        if (way == 2) { zone_down::Close m; m.scene = 1; b.say(m); }
        if (way == 3) b.zone.link.closed(b.now, 1), b.zone.obey(b.now), b.pump();
        if (way == 4) b.release("c:x", 7);
        check(b.seen.gone.size() == 1 && dated(b.seen.gone[0].dossier, 7, 1, "25"), "daté par la place où il fut écrit, au premier rang");
        const Exit exits[] = {Exit::Quit, Exit::Lost, Exit::Asked, Exit::Asked, Exit::Asked};
        check(!b.seen.gone.empty() && b.seen.gone[0].exit == exits[way], "et la raison du départ");
        check(b.zone.toys.empty() && b.sound(), "le corps n'est plus dans le jeu");
        if (way == 2 || way == 3) check(b.seen.closed.size() == 1, "la scène est dite fermée, une fois");
    }
}

// -- dossiers -----------------------------------------------------------------------------
static void versions() {
    story = "rang des copies";
    Bench b;
    b.start();
    b.expect("c:x", 5, 1, copy(4, 9, "1"));
    b.login(1, 11);
    b.zone.link.keep(b.now, "c:x", "2"), b.zone.link.keep(b.now, "c:x", "3"), b.pump();
    check(b.seen.keeps.size() == 2 && dated(b.seen.keeps[0].dossier, 5, 1, "2") && dated(b.seen.keeps[1].dossier, 5, 2, "3"), "chaque copie avance d'un rang");
    b.expect("c:x", 5, 2, copy(5, 1, "2"));
    check(dated(b.body("c:x")->dossier, 5, 2, "3"), "une copie plus vieille n'efface pas la nôtre");
    b.release("c:x", 5, true);
    b.expect("c:x", 8, 3, copy(5, 1, "2"));
    check(dated(b.seen.gone.at(0).dossier, 5, 3, "1") && dated(b.body("c:x")->dossier, 5, 3, "1"), "pas même au séjour suivant");
    check(b.login(3, 12), "il recommence");
    b.zone.link.keep(b.now, "c:x", "4"), b.pump();
    check(dated(b.seen.keeps.back().dossier, 8, 1, "4"), "sous une place nouvelle, le rang repart de un");
    b.zone.link.keep(b.now, "c:x", std::string(16385, 'x')), b.pump();
    check(b.seen.keeps.size() == 3 && b.seen.signals == 1, "un dossier trop gros ne part pas, et se signale");
    b.zone.link.keep(b.now, "c:x", ""), b.pump();
    check(b.seen.keeps.size() == 3 && dated(b.body("c:x")->dossier, 8, 1, "4"), "un dossier vide n'efface pas celui d'avant");
}

static void unused_ticket() {
    story = "un ticket qui n'a jamais servi";
    Bench b;
    b.start();
    b.expect("c:x", 7, 1, copy(3, 2, "10"));
    b.run(80000);
    b.expect("c:x", 7, 1, copy(4, 1, "12"));  // le Royaume a retrouvé une meilleure copie, même place
    check(b.seen.ready == 2 && b.body("c:x")->dossier.state == "12", "la meilleure copie est prise avant l'arrivée");
    b.expect("c:x", 7, 1, copy(3, 2, "10"));
    check(b.body("c:x")->dossier.state == "12", "jamais une moins bonne");
    b.expect("c:x", 7, 0, copy(5, 1, "13"));
    check(b.seen.ready == 4 && b.body("c:x")->dossier.state == "13" && !b.login(0, 11), "sans ticket, le dossier seul est changé");
    b.expect("c:y", 9, 0);
    check(!b.body("c:y") && b.seen.gone.size() == 1 && !b.login(0, 11), "et personne ne naît sans ticket");
    b.seen.gone.clear();
    b.run(11000);
    check(b.seen.gone.size() == 1 && dated(b.seen.gone[0].dossier, 5, 1, "13"), "la place est rendue, et le dossier garde sa date");
    check(!b.login(1, 11), "le ticket ne vaut plus rien");
    b.expect("c:x", 7, 1);
    b.drop("c:x", 7);
    b.release("c:x", 7);
    check(b.seen.gone.size() == 4 && dated(b.seen.gone[3].dossier, 5, 1, "13"), "redemandé, il redit la même chose");
    b.place<zone_down::Forget>("c:x", 6);
    check(b.body("c:x"), "oublier une place plus ancienne ne touche pas à celle-ci");
    b.place<zone_down::Forget>("c:x", 7);
    check(!b.body("c:x"), "oubliée quand le Royaume le dit");
}

// -- places que le Royaume et la zone ne voient pas pareil ------------------------------------
static void unknown_places() {
    story = "places inconnues ou dépassées";
    Bench b;
    b.start(2);
    b.drop("c:x", 4), b.drop("c:x", 0), b.release("c:x", 5);
    check(b.seen.gone.size() == 3 && b.seen.gone[0].epoch == 4 && b.seen.gone[0].dossier.epoch == 0, "rien ici : c'est dit, sans dossier");
    b.expect("c:x", 9, 1);
    b.login(1, 11);
    b.drop("c:x", 8), b.expect("c:x", 8, 2);
    check(b.seen.gone.size() == 5 && b.seen.gone[4].epoch == 8 && b.zone.toys.size() == 1, "une place dépassée ne touche pas au corps présent");
    b.toy("c:x").steps = 3;
    b.expect("c:x", 12, 3, {}, 2);       // le Royaume l'attend dans l'autre scène, alors que son corps vit toujours ici
    check(b.zone.toys.empty() && b.sound(), "l'ancien corps part d'abord");
    check(b.seen.gone.size() == 7 && dated(b.seen.gone[6].dossier, 9, 1, "3"), "la nouvelle place est refusée, l'ancienne rendue avec son dossier");
    b.expect("c:x", 13, 4, {}, 2);
    check(b.login(4, 12) && b.toy("c:x").steps == 3, "redemandée, elle est bonne, et rien n'est perdu");
    b.drop("c:x", 20);
    check(b.zone.toys.empty(), "lâcher une place plus récente que la nôtre la lâche aussi");
}

static void closing_scene() {
    story = "une scène qui se ferme";
    Bench b(4, 5000);
    b.start();
    b.expect("c:x", 7, 1, copy(2, 1, "4"));
    zone_down::Close m;
    m.scene = 1;
    b.say(m);
    check(!b.login(1, 11), "ne donne plus de ticket");
    check(b.seen.gone.size() == 1 && b.seen.gone[0].exit == Exit::Asked && dated(b.seen.gone[0].dossier, 2, 1, "4"), "rend l'arrivée attendue, pour que le Royaume la place ailleurs");
    b.expect("c:x", 8, 2);
    check(b.seen.gone.size() == 2 && b.seen.gone[1].epoch == 8 && b.seen.ready == 1, "n'en accepte plus");
    b.say(m);
    b.run(6000);
    check(b.seen.closed.size() == 1 && b.said("unload") == 1, "se ferme et se dit fermée une seule fois, même redemandée");
    b.say(m);
    check(b.seen.closed.size() == 2, "et le redit si on le lui redemande après");
}

static void clean_stop() {
    story = "arrêt demandé";
    Bench b;
    b.start(2);
    b.expect("c:x", 1, 1);
    b.login(1, 11);
    b.toy("c:x").steps = 7, b.toy("c:x").fighting = true;
    b.fact("c:x");
    b.expect("c:y", 2, 2, copy(1, 1, "3"), 2);
    b.seen.order.clear();
    b.zone.link.stop(b.now), b.zone.obey(b.now), b.pump();
    check(b.zone.toys.empty() && b.said("unload") == 2 && !b.zone.link.empty(), "tout le monde sort ; un fait dû retient encore l'arrêt");
    check(b.seen.order == "sgc" && b.seen.closed.at(0) == 2, "il le dit, puis rend la scène dont plus personne ne dépend");
    b.expect("c:x", 1, 3);
    check(b.seen.ready == 2 && b.seen.gone.size() == 1, "qui revient à cet instant attend que son dossier soit rendu");
    b.noted(b.seen.facts.at(0).n);
    check(b.seen.gone.size() == 2 && dated(b.seen.gone[1].dossier, 1, 1, "7") && b.seen.gone[1].exit == Exit::Asked, "puis le dernier dossier part");
    check(b.seen.order == "sgcgc" && b.seen.closed.at(1) == 1, "et sa scène ne se dit fermée qu'après");
    b.answers = false;
    b.run(1000);
    check(!b.zone.link.empty(), "rendu n'est pas reçu : il attend que le Royaume l'ait lu");
    b.zone.link.disconnected(b.now);
    b.hello();
    check(b.seen.stops == 1 && b.seen.rows.size() == 2, "le lien coupé, il redit tout");
    b.answers = true;
    b.run(200);
    check(b.zone.link.empty(), "le serveur peut s'éteindre");
    b.open(3);
    check(b.seen.closed.size() == 1 && b.zone.link.scenes().empty(), "rien ne s'ouvre plus");
}

static void too_many_scenes() {
    story = "plus de scènes que de places";
    Bench b(200);
    b.hello();
    check(b.seen.here.at(0).slots == 64, "un serveur n'annonce jamais plus que le contrat ne sait citer");
    for (uint64_t s = 1; s <= 65; ++s) b.open(s);
    check(b.seen.opened.size() == 64 && b.seen.closed.size() == 1 && b.seen.closed[0] == 65, "la soixante-cinquième est refusée");
    b.zone.link.disconnected(b.now);
    b.hello();
    check(b.seen.here.size() == 1 && b.seen.here[0].scenes.size() == 64 && b.zone.link.broken.empty(), "après une coupure, elle se présente encore");
    check(b.seen.here.size() == 1 && b.seen.here[0].scenes[6].deed == Bench::ticket(7), "chaque scène avec son titre");
}

// -- faits --------------------------------------------------------------------------------
static void unwritable_facts() {
    story = "faits que le contrat ne sait pas écrire";
    Bench b;
    b.bank = true;
    b.start();
    b.expect("c:x", 1, 1);
    b.login(1, 11);
    check(!b.fact("c:x", {Value::of(not_a_number())}), "un réel qui n'en est pas un");
    check(!b.fact("c:x", {Value::of("cr\xe2ne")}), "un texte mal codé");
    check(!b.fact("c:x", std::vector<Value>(9, Value::of(1))), "neuf arguments");
    check(!b.fact("c:x", {Value::of(1)}, "abcdefghijklmnopqrstuvwxy"), "un genre trop long");
    check(!b.fact("c:x", {Value::list(std::vector<Value>(40, Value::of(std::string(4000, 'a'))))}), "un fait énorme");
    check(!b.fact("c:y"), "quelqu'un qui n'est pas là");
    check(b.seen.signals == 5, "l'hôte et le Royaume le savent");
    check(b.fact("c:x") == 1 && b.seen.facts.size() == 1 && b.zone.link.owed() == 0, "le suivant part, rien ne le bloque");
    b.hangup(11, true);
    b.run(200);
    check(b.seen.gone.size() == 1, "la personne est rendue");
}

static void debts_follow() {
    story = "faits dus par une place révolue";
    Bench b;
    b.start();
    b.expect("c:x", 1, 1);
    b.login(1, 11);
    for (int i = 0; i < 3; ++i) b.fact("c:x");
    b.drop("c:x", 1);
    check(b.seen.gone.empty() && b.body("c:x")->life == Body::Frozen, "le corps part, mais rien n'est rendu avant le dernier fait");
    b.drop("c:x", 1), b.expect("c:x", 1, 1);
    check(b.seen.gone.empty() && b.zone.link.owed() == 3, "insister n'efface rien");
    b.noted(b.seen.facts[0].n);
    check(b.seen.facts.size() == 2 && b.seen.facts[1].epoch == 1, "l'ancienne place continue de les dire");
    b.expect("c:x", 6, 2, {}, 9);
    check(b.seen.gone.size() == 1 && b.seen.gone[0].epoch == 6 && b.zone.link.owed() == 2, "une nouvelle place impossible n'y touche pas");
    b.expect("c:x", 7, 3);
    check(b.seen.ready == 2, "une nouvelle place possible est prête");
    zone_down::Later later;
    later.n = b.seen.facts[1].n;
    b.say(later);
    b.run(600);
    check(b.seen.facts.size() == 3 && b.seen.facts[2].n == later.n && b.seen.facts[2].id == b.seen.facts[1].id && b.seen.facts[2].epoch == 7,
          "le même fait repart sous la nouvelle place, et sous le même identifiant");
    b.bank = true, b.counted = 2;
    b.run(21000);
    check(b.zone.link.owed() == 0 && b.body("c:x")->life == Body::Waiting, "tout est enregistré, l'arrivée attend toujours");
}

static void crowded_debts() {
    story = "banque fermée très longtemps";
    Bench b;
    b.start();
    b.expect("c:x", 1, 1);
    b.login(1, 11);
    int taken = 0;
    for (int i = 0; i < 3000; ++i) taken += b.fact("c:x") != 0;
    check(taken == 2048 && b.zone.link.owed() == 2048, "la mémoire a une borne, et l'hôte la connaît");
}

// -- bail et temps --------------------------------------------------------------------------
static void long_cut() {
    story = "coupure plus longue que le bail";
    for (bool debt : {false, true}) {
        Bench b;
        b.start();
        b.expect("c:x", 1, 1, copy(0, 0, ""));
        b.login(1, 11);
        b.toy("c:x").steps = 20;
        if (debt) b.fact("c:x");
        b.zone.link.disconnected(b.now);
        b.run(59000);
        check(b.zone.toys.size() == 1, "le corps vit tant que le bail court");
        b.run(3000);
        check(b.zone.toys.empty(), "et disparaît avant que le Royaume ne donne la place");
        b.hello();
        check(b.seen.rows.size() == 1 && b.seen.rows[0].stage == (debt ? Stage::Owing : Stage::Parked), "annoncé comme parti");
        check(b.seen.rows.size() == 1 && dated(b.seen.rows[0].dossier, 1, 1, "20") && b.seen.rows[0].deed == Bench::ticket(1), "avec son dossier et son titre");
        b.drop("c:x", 1);
        if (debt) {
            check(b.seen.facts.size() == 1 && b.seen.gone.empty(), "le fait dû est redit d'abord");
            b.noted(b.seen.facts.at(0).n);
        }
        check(b.seen.gone.size() == 1 && dated(b.seen.gone[0].dossier, 1, 1, "20"), "puis le dossier est rendu");
    }
}

static void frozen_process() {
    story = "processus figé plus d'un bail";
    for (int first = 0; first < 5; ++first) {
        Bench b;
        b.start();
        b.expect("c:x", 1, 1);
        b.login(1, 11);
        b.expect("c:y", 2, 2);           // ticket de 90 s, encore valable au réveil
        b.run(1000);
        b.now += 80000;
        std::array<uint8_t, 32> key;
        std::string why;
        if (first == 0) check(!b.zone.link.key_of(b.now, Bench::ticket(2), key), "aucune clé n'est donnée");
        if (first == 1) check(!b.login(2, 22), "aucun corps ne naît");
        if (first == 2) check(!b.fact("c:x"), "aucun fait ne compte");
        if (first == 3) check(!b.zone.link.door(b.now, "c:x", "jetty", why), "aucun passage ne se demande"), b.zone.obey(b.now);
        if (first == 4) { zone_down::Beat m; m.n = 1; b.say(m); check(b.zone.link.cut, "un vieux message n'est pas écouté"); }
        b.zone.tick(b.now), b.pump();
        check(b.zone.toys.empty() && b.sound(), "et tout le monde est sorti au premier battement");
    }
}

static void late_answer() {
    story = "réponse tardive à un battement";
    Bench b;
    b.start();
    b.expect("c:x", 1, 1);
    b.login(1, 11);
    b.answers = false;
    b.run(4000);
    const uint32_t last = b.seen.beats.empty() ? 0 : b.seen.beats.back();
    uint32_t n = 0;
    b.zone.link.disconnected(b.now);     // tout ce qui précède est perdu : seul compte le battement de la reprise
    b.seen = Seen();
    b.zone.link.connected(b.now);
    zone_down::Hello m;
    m.contract = kContract, m.server_ms = b.realm + b.now, m.pace = {60000, 60000, 10000, 30000, 600000, 15000};
    const uint64_t sent = b.now;
    b.zone.receive(b.now, encode(m));
    for (auto& o : b.zone.link.out) zone_up::decode(o, [&](const auto& x) { if constexpr (std::is_same_v<std::decay_t<decltype(x)>, zone_up::Beat>) n = x.n; });
    b.zone.link.out.clear();
    for (uint64_t end = b.now + 40000; b.now < end;) b.zone.tick(b.now += 100), b.zone.link.out.clear();
    zone_down::Beat answer;
    answer.n = n, answer.server_ms = b.realm + b.now;
    b.zone.receive(b.now, encode(answer));
    b.zone.link.disconnected(b.now);
    b.run(sent + 59000 - b.now);
    check(n > last && b.zone.toys.size() == 1, "le bail est renouvelé");
    b.run(2000);
    check(b.zone.toys.empty(), "depuis l'envoi du battement, jamais depuis sa réponse");
}

static void no_lease() {
    story = "avant le premier battement répondu";
    Bench b;
    b.answers = false;
    b.start();
    b.expect("c:x", 1, 1);
    check(b.seen.gone.size() == 1 && b.seen.gone[0].exit == Exit::Asked && !b.login(1, 11), "aucune place n'est acceptée sans bail");
}

static void far_clock() {
    story = "heure du Royaume au-delà de 2^63";
    Bench b;
    b.realm = 0xF000000000000000ull;
    b.start();
    check(b.zone.link.server_now(b.now) == b.realm + b.now && b.zone.link.day(b.now) == 0, "se calcule sans débordement");
}

// -- présentation ---------------------------------------------------------------------------
static void presentation() {
    story = "présentation";
    Bench b;
    b.zone = ToyZone("z0", 42, 7000, 4, 100, 0, {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18});
    b.start();
    check(b.seen.here.at(0).past.size() == 16 && b.seen.here[0].past.back() == 18, "les seize dernières naissances");
    for (int i = 0; i < 600; ++i) b.expect("c:" + std::to_string(i), uint64_t(i + 1), 9);
    b.zone.link.disconnected(b.now);
    b.hello();
    check(b.seen.order == "bhppp", "le battement d'abord, puis la carte, puis tout le monde");
    check(b.seen.here.at(0).people == 600 && b.seen.rows.size() == 600 && b.seen.people == 3, "le compte y est");
    check(b.seen.rows.at(0).stage == Stage::Expected && b.seen.rows[0].hero.name == "Nom 1", "chacun avec sa fiche");
    zone_down::Hello again;
    again.contract = kContract;
    b.say(again);
    check(b.zone.link.cut, "un second salut n'a pas de sens");

    Bench other;
    other.zone.link.connected(other.now);
    zone_down::Hello odd;
    odd.contract = kContract + 1;
    other.say(odd);
    check(other.zone.link.cut && !other.zone.link.broken.empty(), "une autre version du contrat est une raison définitive");

    Bench late;
    late.hello();
    zone_down::Away away;
    away.why = "occupé";
    late.say(away);
    check(late.zone.link.cut && late.zone.link.call_at == late.now + 5000 && late.zone.link.broken.empty(), "renvoyée, elle rappellera plus tard");
    check(!ZoneLink("Zone 1", 1, "h", 1, 1, {}).broken.empty() && !ZoneLink("z", 0, "h", 1, 1, {}).broken.empty(), "un nom ou une naissance impossibles se disent tout de suite");
    check(!ZoneLink("z", 1, std::string(65, 'h'), 1, 1, {}).broken.empty() && ZoneLink("z", 1, "h", 1, 1, {"orea"}).broken.empty(), "une adresse aussi");
}

// -- un séjour, plusieurs tickets -----------------------------------------------------------
static void one_stay() {
    story = "même séjour";
    Bench b;
    b.start(2);
    b.expect("c:x", 5, 1, {3, 1, "ici"});
    b.expect("c:x", 5, 0, {4, 1, "plus loin"});
    check(b.body("c:x")->dossier.state == "plus loin", "une copie plus récente passe");
    b.expect("c:x", 4, 7);
    check(b.seen.gone.size() == 1 && b.seen.gone[0].epoch == 4 && b.body("c:x")->epoch == 5, "une annonce périmée est rendue et ne touche à rien");
    check(b.login(1, 11), "des zéros ne remplacent pas le ticket déjà donné");
    b.expect("c:x", 5, 3);
    b.expect("c:x", 5, 0);
    check(!b.login(0, 12) && b.login(3, 13), "ni le suivant, et n'en sont jamais un");

    story = "une place ailleurs pour qui doit encore un fait";
    check(b.fact("c:x") == 1, "le fait part, la banque se tait");
    b.say(zone_down::Close{1});
    b.run(1000);
    check(b.seen.closed.empty() && b.body("c:x")->life == Body::Frozen, "la scène attend son dernier dossier");
    b.expect("c:x", 6, 2, {5, 1, "là-bas"}, 2);
    check(b.seen.closed == std::vector<uint64_t>{1} && b.login(2, 12), "la personne attendue ailleurs la libère");
}

static void silence() {
    story = "Royaume muet";
    Bench b;
    b.start();
    b.answers = false;
    b.run(14000);
    check(!b.zone.link.cut, "quatorze secondes de silence passent");
    b.run(2000);
    check(b.zone.link.cut, "pas seize");
}

static void hero_and_ties() {
    story = "fiche et liens";
    Bench b;
    b.start();
    b.expect("c:x", 1, 1);
    zone_down::Hero m;
    m.who = "c:x", m.hero.name = "Autre", m.hero.school = "bow";
    b.say(m);
    check(!b.said("hero") && b.body("c:x")->hero.name == "Autre", "avant l'arrivée, la fiche change sans bruit");
    b.login(1, 11);
    b.say(m);
    check(b.said("hero c:x Autre") == 1, "pendant le jeu, l'hôte l'apprend");
    b.expect("c:x", 1, 2);
    check(b.said("spawn") == 1 && b.zone.toys.size() == 1 && b.seen.arrived == 2, "un nouveau ticket ne touche pas au corps");
    check(b.login(2, 12) && !b.login(2, 13) && b.said("close 11") == 1, "un ticket sert une fois, et la connexion d'avant se ferme");
    b.expect("c:x", 1, 2);
    check(!b.login(2, 14), "pas deux, même redit");
    m.who = "c:inconnu";
    b.say(m);
    b.expect("c:x", 1, 3);
    b.zone.link.disconnected(b.now);
    b.hello();
    check(b.seen.order == "bhpa" && b.seen.rows.at(0).stage == Stage::Expected, "à la reprise, un ticket attend, mais le Royaume sait que la personne est là");
    b.run(95000);
    check(b.zone.toys.size() == 1 && b.seen.gone.empty(), "et le ticket peut finir sans servir");
}

int main() {
    door_and_second_ticket();
    lost_while_leaving();
    stubborn_host();
    fresh_state_on_every_way_out();
    versions();
    unused_ticket();
    unknown_places();
    closing_scene();
    clean_stop();
    too_many_scenes();
    unwritable_facts();
    debts_follow();
    crowded_debts();
    long_cut();
    frozen_process();
    late_answer();
    no_lease();
    far_clock();
    presentation();
    one_stay();
    silence();
    hero_and_ties();
    if (failed) std::printf("lien de zone : %d échecs sur %d contrôles\n", failed, checked);
    else std::printf("lien de zone : tout passe, %d contrôles\n", checked);
    return failed != 0;
}
