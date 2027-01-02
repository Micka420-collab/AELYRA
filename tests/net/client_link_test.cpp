// Le lien du jeu, pris à part : ce que le Royaume, l'écran, le réseau et les pannes peuvent lui faire, et ce qu'il doit tenir.
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <map>
#include <set>
#include <type_traits>

#include "../../native/net/client_link.h"

using namespace aelyra::net;

static int failed = 0, checked = 0;
static const char* story = "";
static void check(bool ok, const char* what) {
    ++checked;
    if (!ok) ++failed, std::printf("échec : %s : %s\n", story, what);
}
static std::array<uint8_t, 16> seed(uint8_t n) { std::array<uint8_t, 16> s; s.fill(n); return s; }

// Ce que le jeu dit au Royaume, décodé.
struct Said {
    struct Act { std::string key, command, who; uint64_t at; };
    std::vector<std::string> hellos, enters, says, permits;
    std::vector<Act> acts;
    std::vector<uint32_t> asks, pings;
    int leaves = 0, parties = 0, joins = 0, reports = 0;
    std::string who;    // le dernier personnage annoncé sur cette connexion
    uint64_t now = 0;
    template <class M> void operator()(const M& m) {
        using namespace client_up;
        if constexpr (std::is_same_v<M, Hello>) hellos.push_back(m.passport), check(m.contract == kContract, "la version du contrat est dite");
        if constexpr (std::is_same_v<M, Enter>) enters.push_back(m.who), who = m.who;
        if constexpr (std::is_same_v<M, client_up::Act>) acts.push_back({m.key, m.command, who, now});
        if constexpr (std::is_same_v<M, Ask>) asks.push_back(m.n);
        if constexpr (std::is_same_v<M, Ping>) pings.push_back(m.t);
        if constexpr (std::is_same_v<M, Say>) says.push_back(m.text);
        if constexpr (std::is_same_v<M, Leave>) ++leaves;
        if constexpr (std::is_same_v<M, client_up::Party>) ++parties;
        if constexpr (std::is_same_v<M, Join>) ++joins;
        if constexpr (std::is_same_v<M, Report>) ++reports;
        if constexpr (std::is_same_v<M, client_up::Voice>) permits.push_back(m.permit), check(!who.empty(), "un permis ne se montre que si quelqu'un joue");
    }
};

// Un jeu, et un Royaume réduit à ce que l'essai lui fait dire.
struct Bench {
    uint64_t now = 1'000'000, ahead = 5'000'000'000ull;  // l'heure du jeu, et l'avance du Royaume
    ClientLink link;
    Said said;
    std::vector<Event> seen;
    bool pongs = true, linked = false;
    uint64_t dials = 0;

    explicit Bench(uint8_t s = 7) : link(seed(s)) {}
    void pump() {
        for (bool again = true; again;) {
            again = false;
            auto out = std::move(link.out);
            link.out.clear();
            said.now = now;
            for (auto& b : out) check(client_up::decode(b, said), "le Royaume sait lire tout ce que dit le jeu");
            for (auto& e : link.events) seen.push_back(std::move(e));
            link.events.clear();
            auto pings = std::move(said.pings);
            said.pings.clear();
            if (pongs && !link.cut) for (uint32_t t : pings) { client_down::Pong m; m.t = t; m.server_ms = now + ahead; link.receive(now, encode(m)); again = true; }
        }
    }
    template <class M> void say(const M& m) {
        const std::string b = encode(m);
        check(!b.empty(), "message d'essai bien formé");
        link.receive(now, b);
        pump();
    }
    void step(uint64_t ms, uint64_t by = 100) {
        for (const uint64_t end = now + ms; now < end;) { now += std::min(by, end - now); link.tick(now); pump(); }
    }
    void hang() { link.disconnected(now); linked = false; said.who.clear(); pump(); }
    void welcome() { client_down::Welcome m; m.server_ms = now + ahead; m.opened_ms = ahead - 86'400'000ull * 3; say(m); }
    // Laisse passer le temps jusqu'à ce que le jeu ouvre une connexion, au plus `most` ms. Rend l'attente, ou -1.
    int64_t redial(uint64_t most = 60'000) {
        const uint64_t from = now;
        for (; !link.dial(now); now += 10) { if (now >= from + most) return -1; link.tick(now); pump(); }
        ++dials;
        check(!link.dial(now), "une seule connexion à la fois");
        link.connected(now);
        linked = true;
        pump();
        return int64_t(now - from);
    }
    void up(uint64_t passport_ms = 0) { link.open(now); link.passport(now, "passeport", passport_ms); pump(); redial(); welcome(); }
    void playing(const std::string& who) { client_down::Playing m; m.who = who; m.name = "Nom " + who; say(m); }
    void seat(const std::string& address = "127.0.0.1", uint32_t lives = 90'000) {
        client_down::Seat m; m.region = "orea"; m.layer = 2; m.address = address; m.port = 7200; m.ticket.fill(9); m.key.fill(8); m.lives_ms = lives;
        say(m);
    }
    void placed() { client_down::Placed m; m.region = "orea"; m.layer = 2; say(m); }
    void wait(Delay why, uint32_t place = 0) { client_down::Wait m; m.why = why; m.place = place; say(m); }
    void refuse(const char* what, const char* why) { client_down::Refused m; m.what = what; m.why = why; say(m); }
    void done(const std::string& key, bool ok = true) { client_down::Done m; m.key = key; m.ok = ok; m.result = Value::of(7); say(m); }
    void voice(const std::string& address = "voix.aelyra.test", uint32_t seat = 41) { client_down::Voice m; m.seat = seat; m.key.fill(6); m.address = address; m.port = 7300; say(m); }
    void voiceless(VoiceOff why) { client_down::Voiceless m; m.why = why; say(m); }
    void closed(End why) { client_down::Closed m; m.why = why; m.text = "Au revoir."; say(m); }
    size_t count(Event::Kind k) const { return size_t(std::count_if(seen.begin(), seen.end(), [&](const Event& e) { return e.kind == k; })); }
    const Event& last(Event::Kind k) const {
        static const Event none;
        for (size_t i = seen.size(); i--;) if (seen[i].kind == k) return seen[i];
        check(false, "la nouvelle attendue est arrivée");
        return none;
    }
    // En jeu, relié à sa zone, sans rien qui attende.
    void settle(const std::string& who = "c:a") {
        link.enter(now, who); pump();
        playing(who); seat(); placed();
        link.game_up(now, last(Event::Seat).n); pump();
        seen.clear(); said.enters.clear();
    }
};

static void opening() {
    story = "ouverture";
    Bench b;
    b.step(5000);
    check(b.seen.empty() && b.redial(1000) == -1, "sans `open`, rien ne se passe");
    b.link.open(b.now); b.pump();
    check(b.count(Event::Passport) == 1 && b.redial(1000) == -1, "sans passeport, on le demande et on attend");
    b.step(29'000);
    check(b.count(Event::Passport) == 2, "on redemande un passeport qui ne vient pas, sans insister");
    b.link.passport(b.now, "mien", 0); b.pump();
    check(b.redial() == 0 && b.said.hellos == std::vector<std::string>{"mien"}, "avec lui, on se présente aussitôt");
    check(!b.link.up() && b.link.act(b.now, "hero.create", {}).empty(), "rien ne part avant l'accueil");
    b.welcome();
    check(b.link.up() && b.count(Event::Online) == 1 && b.said.enters.empty(), "accueilli, sans personnage en jeu");
    check(b.link.day(b.now) == 3, "le jour du monde est celui du Royaume");
    b.step(120'000);
    check(b.link.up() && !b.link.cut && b.count(Event::Offline) == 0, "les battements tiennent la connexion");

    story = "clé sûre même avec un mauvais hasard";
    Bench c(0), d(0);
    d.now += 5;
    c.up(); d.up();
    check(c.link.act(c.now, "hero.create", {}) != d.link.act(d.now, "hero.create", {}), "deux lancements n'ont jamais la même clé");
}

static void entering() {
    story = "entrer dans le monde";
    Bench b;
    b.up();
    check(b.link.ask(b.now, "heroes", {}) == 1 && b.link.ask(b.now, "bank", {}) == 0 && b.link.act(b.now, "market.buy", {}).empty(), "au choix du personnage, seul le compte parle");
    b.seat();
    check(b.count(Event::Seat) == 0 && !b.link.say(b.now, Channel::Zone, "", "coucou") && b.said.says.empty(), "ni place ni parole sans personnage");
    b.link.enter(b.now, "c:a"); b.pump();
    check(b.said.enters == std::vector<std::string>{"c:a"}, "le choix part");
    const std::string early = b.link.act(b.now, "market.buy", {Value::of(3)});
    b.pump();
    check(!early.empty() && b.said.acts.empty(), "une demande attend que le personnage soit accepté");
    b.playing("c:a");
    check(b.last(Event::Playing).name == "Nom c:a" && b.said.acts.size() == 1, "accepté : ce qui attendait part");
    b.seat();
    const Event s = b.last(Event::Seat);
    check(s.address == "127.0.0.1" && s.port == 7200 && s.layer == 2 && s.ticket[0] == 9 && s.key[31] == 8 && s.until == b.now + 90'000, "la place est complète");
    b.step(89'000);
    check(b.said.enters.size() == 1, "tant que le ticket vaut quelque chose, on laisse le jeu charger");
    b.step(2000);
    check(b.said.enters.size() == 2, "ticket perdu : on redemande une place");
    b.seat();
    b.link.game_up(b.now, s.n); b.pump();
    check(!b.link.placed(), "l'ancienne place ne compte plus");
    b.link.game_up(b.now, b.last(Event::Seat).n); b.pump();
    b.placed();
    b.step(600'000);
    check(b.link.placed() && b.said.enters.size() == 2, "en jeu, on ne demande plus rien");

    story = "passer d'un serveur de zone à l'autre";
    const uint64_t old = b.last(Event::Seat).n;
    b.seat("10.0.0.2");
    b.link.game_down(b.now, old); b.pump();
    b.step(20'000);
    check(b.said.enters.size() == 2, "la chute de l'ancienne connexion n'annule pas la nouvelle place");
    b.link.game_down(b.now, b.last(Event::Seat).n); b.pump();
    b.step(1100);
    check(b.said.enters.size() == 3, "la chute de la nouvelle, si");
    b.seat(); b.link.game_up(b.now, b.last(Event::Seat).n); b.link.game_down(b.now, b.last(Event::Seat).n); b.pump();
    check(b.said.enters.size() == 3, "cent personnes tombées ensemble ne redemandent pas au même instant");
    b.step(1100);
    check(b.said.enters.size() == 4, "mais aucune n'attend");
    b.seat(); b.link.game_up(b.now, b.last(Event::Seat).n); b.seat("192.0.2.3");
    b.step(91'000);
    check(b.said.enters.size() == 5, "une nouvelle place jamais rejointe : on redemande, même si l'ancienne tenait encore");
    b.placed();
    check(b.said.enters.size() == 6, "un corps que personne ne tient : on demande tout de suite à le reprendre");

    story = "attendre";
    b.wait(Delay::Full, 12);
    check(b.last(Event::Wait).delay == Delay::Full && b.last(Event::Wait).place == 12, "le rang dans la file se voit");
    b.step(59'000);
    check(b.said.enters.size() == 6, "on ne redemande pas ce que le Royaume garde");
    b.step(2000);
    check(b.said.enters.size() == 7, "mais on ne l'oublie pas");
    b.seat(); b.link.game_up(b.now, b.last(Event::Seat).n); b.pump();
    b.wait(Delay::Outside);
    b.step(1600);
    check(!b.link.placed() && b.said.enters.size() == 8, "sorti du monde : on y retourne");

    story = "adresse piégée";
    const size_t seats = b.count(Event::Seat);
    b.seat("127.0.0.1?listen");
    check(b.link.cut && b.count(Event::Seat) == seats, "une adresse qui cache autre chose ne sort pas d'ici");
}

static void cuts() {
    story = "coupure";
    Bench b;
    b.up();
    b.settle();
    b.step(20'000);
    const std::string key = b.link.act(b.now, "market.buy", {Value::of(3)});
    const uint32_t page = b.link.ask(b.now, "bank", {});
    b.pump();
    check(b.said.acts.size() == 1 && b.said.asks.size() == 1, "partis une première fois");
    b.hang();
    const Event off = b.last(Event::Offline);
    check(off.until >= b.now + 200 && off.until <= b.now + 2000 && b.link.placed(), "on revient vite, et la partie continue");
    check(!b.link.say(b.now, Channel::Zone, "", "coucou"), "on ne parle pas dans le vide");
    b.pump();
    check(b.last(Event::Refused).what == "say", "et on le dit");
    check(b.redial() >= 190 && b.said.acts.size() == 1, "rien ne part avant l'accueil");
    b.welcome();
    check(b.said.enters == std::vector<std::string>{"c:a"} && b.said.acts.size() == 1, "on redit qui joue, puis on attend la réponse");
    b.playing("c:a"); b.placed();
    check(b.said.acts.size() == 2 && b.said.acts[1].key == key && b.said.asks == (std::vector<uint32_t>{page, page}), "tout repart avec la même clé");
    check(b.count(Event::Seat) == 0 && b.said.enters.size() == 1 && b.link.placed(), "le jeu n'a pas changé de place");
    b.done(key); b.done(key);
    check(b.count(Event::Done) == 1 && b.last(Event::Done).ok && b.last(Event::Done).sure && b.last(Event::Done).value.integer == 7 && b.last(Event::Done).what == "market.buy", "une seule réponse compte");

    story = "essais espacés";
    b.hang();
    int64_t longest = 0, sum = 0;
    for (int i = 0; i < 40; ++i) {
        uint64_t from = b.now;
        while (!b.link.dial(b.now)) { b.now += 10; b.link.tick(b.now); b.pump(); }
        b.link.disconnected(b.now); b.pump();
        longest = std::max(longest, int64_t(b.now - from)); sum += int64_t(b.now - from);
    }
    b.redial(); b.welcome(); b.playing("c:a");
    b.step(11'000);
    b.hang();
    check(b.last(Event::Offline).until <= b.now + 2000, "une connexion qui a tenu fait oublier les échecs d'avant");
    check(longest <= 15'010 && longest > 8'000 && sum > 40 * 4000 && sum < 40 * 11'000, "un Royaume absent n'est pas harcelé, et personne n'attend plus de 15 s");

    story = "retour pendant qu'une porte s'ouvre";
    Bench c;
    c.up();
    c.link.enter(c.now, "c:a"); c.pump(); c.playing("c:a"); c.seat();
    c.hang(); c.redial(); c.welcome(); c.playing("c:a"); c.placed();
    const size_t enters = c.said.enters.size();
    c.step(30'000);
    check(enters == 2 && c.said.enters.size() == 2, "le ticket d'avant la coupure sert encore : on n'en demande pas un autre");
    c.link.game_up(c.now, c.last(Event::Seat).n); c.pump();
    check(c.link.placed(), "et la porte s'ouvre");

    story = "silence";
    Bench d;
    d.up();
    d.pongs = false;
    d.step(29'000);
    check(!d.link.cut, "trente secondes de patience");
    d.step(13'000);
    check(d.link.cut, "puis on raccroche");
    d.hang();
    d.pongs = true;
    d.redial(); d.welcome();
    d.now += 300'000; d.link.tick(d.now); d.pump();
    check(!d.link.cut, "un jeu resté figé cinq minutes n'accuse pas le Royaume");
    d.hang();
    while (!d.link.dial(d.now)) { d.now += 10; d.link.tick(d.now); }
    d.step(14'500); check(!d.link.cut, "une connexion a le temps de s'ouvrir"); d.step(1000); check(d.link.cut, "mais pas tout son temps");
    d.hang(); d.redial();
    d.step(9'500); check(!d.link.cut, "l'accueil peut tarder"); d.step(1000); check(d.link.cut, "mais pas trop");
    d.welcome();
    check(!d.link.up(), "ce qui arrive après qu'on a raccroché ne compte plus");
}

static void requests() {
    story = "demandes";
    Bench b;
    b.up(); b.settle();
    std::set<std::string> keys;
    for (int i = 0; i < 16; ++i) keys.insert(b.link.act(b.now, "bank.put", {Value::of(i)}));
    check(keys.size() == 16 && !keys.count("") && b.link.act(b.now, "bank.put", {}).empty(), "seize sans réponse, jamais dix-sept");
    for (auto& k : keys) {
        const size_t colon = k.find(':');
        bool good = colon != std::string::npos && colon >= 1 && colon <= 6 && k.size() <= 40 && k.size() - colon - 1 <= 32 && k.size() > colon + 1;
        for (size_t i = 0; i < k.size(); ++i) good = good && (i == colon || (k[i] >= '0' && k[i] <= '9') || (i > colon && ((k[i] >= 'a' && k[i] <= 'z') || k[i] == '-')));
        check(good && k.substr(0, colon) == "3", "forme de clé que le Royaume accepte, datée du jour du monde");
    }
    b.step(3000);
    check(b.said.acts.size() == 12, "douze en route à la fois");
    b.done(b.said.acts[0].key);
    b.step(100);
    check(b.said.acts.size() == 13, "une réponse libère une place");
    for (int i = 2; i < 6; ++i) b.done(b.said.acts[size_t(i)].key);
    b.step(3000);
    client_down::Again m; m.key = b.said.acts[1].key; m.wait_ms = 2000;
    b.say(m);
    b.step(1900);
    const auto times = [&](const std::string& k) { return std::count_if(b.said.acts.begin(), b.said.acts.end(), [&](auto& a) { return a.key == k; }); };
    check(times(m.key) == 1, "« renvoie » dans deux secondes : pas avant");
    b.step(600);
    check(times(m.key) == 2, "puis la même clé repart");
    check(b.link.act(b.now, "bank.put", {Value::of(std::string(4000, 'a')), Value::of(std::string(4000, 'a')), Value::of(std::string(4000, 'a'))}).empty(), "une demande trop grosse pour le Royaume ne part pas");

    b.step(20'000);
    check(times(b.said.acts[6].key) >= 2, "sans réponse, elle repart d'elle-même");

    story = "pages";
    const uint32_t one = b.link.ask(b.now, "bank", {}), two = b.link.ask(b.now, "market", {});
    client_down::Answer first; first.n = two; first.ok = true;
    b.pump(); b.say(first);
    check(one && two && b.last(Event::Answer).n == two && b.last(Event::Answer).what == "market", "chaque réponse va à sa page");

    story = "un grand livre absent";
    Bench c;
    c.up(); c.settle();
    for (int i = 0; i < 16; ++i) c.link.act(c.now, "bank.put", {Value::of(i)});
    c.pump();
    for (int i = 0; i < 12; ++i) { client_down::Again a; a.key = c.said.acts[size_t(i)].key; a.wait_ms = 60'000; c.say(a); }
    c.step(2000);
    check(c.said.acts.size() == 16, "ce qui doit attendre laisse passer le reste");

    story = "sans réponse";
    b.seen.clear();
    for (int i = 0; i < 5; ++i) b.link.act(b.now, "bank.put", {Value::of(i)});
    b.step(200'000, 1000);
    check(b.count(Event::Done) == 16 && b.count(Event::Answer) == 1 && b.link.pending() == 0, "chaque demande finit par avoir une issue");
    size_t doubts = 0;
    bool honest = true;
    for (auto& e : b.seen) if (e.kind == Event::Done) honest = honest && !e.ok && !e.text.empty() && e.sure == !times(e.id), doubts += !e.sure;
    check(honest && doubts >= 12, "celles qui sont parties sont peut-être faites, les autres sûrement pas, et cela se dit");
    const uint32_t n = b.link.ask(b.now, "market", {});
    b.step(12'100);
    check(b.last(Event::Answer).n == n && !b.last(Event::Answer).ok && b.last(Event::Answer).what == "market", "une page aussi");
    client_down::Answer late; late.n = n; late.ok = true;
    const size_t answers = b.count(Event::Answer);
    b.say(late);
    check(b.count(Event::Answer) == answers, "une page arrivée trop tard ne surprend personne");

    story = "une demande ne change pas de personnage";
    const std::string mine = b.link.act(b.now, "bank.put", {Value::of(1)});
    b.pump(); b.seen.clear();
    b.link.enter(b.now, "c:b"); b.pump();
    check(b.seen.size() == 2 && b.seen[0].kind == Event::Done && b.seen[0].id == mine && !b.seen[0].sure && b.seen[1].kind == Event::Lobby, "la réponse ne viendra plus : on le dit avant de quitter le personnage");
    check(b.said.leaves == 1 && b.link.cut, "au revoir, puis une connexion neuve");
    b.hang();
    check(b.count(Event::Offline) == 0 && b.redial() == 0, "ce départ n'est pas une panne : on revient aussitôt");
    b.welcome();
    check(b.said.enters.back() == "c:b", "avec l'autre personnage");
    b.playing("c:b");
    b.step(30'000);
    check(times(mine) == 1, "et rien de ce que le premier voulait");
    b.link.disconnected(b.now); b.pump();
    const std::string unsent = b.link.act(b.now, "bank.put", {Value::of(2)});
    b.link.lobby(b.now); b.pump();
    check(b.last(Event::Done).id == unsent && b.last(Event::Done).sure && !b.last(Event::Done).ok, "jamais partie : c'est sûr, rien n'est fait");
}

static void refusals() {
    story = "personnage refusé";
    Bench b;
    b.up();
    b.link.enter(b.now, "c:x"); b.pump();
    b.refuse("enter", "Ce personnage n’est pas à toi.");
    check(b.count(Event::Lobby) == 1 && b.last(Event::Lobby).text == "Ce personnage n’est pas à toi." && b.link.who().empty() && !b.link.cut, "non, c'est non : retour au choix, sans se déconnecter");
    b.step(60'000);
    check(b.said.enters.size() == 1, "on n'insiste pas");
    for (int i = 0; i < 40; ++i) { b.link.enter(b.now, "c:x"); b.step(250); if (b.said.enters.size() > 1) b.refuse("enter", "Non."); }
    check(b.said.enters.size() <= 1 + 5 + 5, "quelqu'un qui s'acharne sur le bouton reste sous la limite");
    b.link.lobby(b.now); b.step(10'000); b.seen.clear(); b.said.enters.clear();

    story = "l'autre personnage sort encore du monde";
    b.settle("c:a");
    b.link.enter(b.now, "c:b"); b.pump(); b.hang(); b.redial(); b.welcome();
    b.seen.clear();
    for (int i = 0; i < 4; ++i) { b.refuse("enter", "Ton autre personnage quitte encore le monde."); b.step(5100); }
    check(b.count(Event::Lobby) == 0 && b.count(Event::Refused) == 4 && b.said.enters.size() == 5, "on le dit, et on redemande");
    b.playing("c:b");
    check(b.count(Event::Playing) == 1, "jusqu'à ce que ça passe");

    story = "un refus qui dure";
    b.seen.clear();
    for (int i = 0; i < 200 && !b.count(Event::Lobby); ++i) { b.refuse("enter", "Non."); b.step(1000); }
    check(b.count(Event::Lobby) == 1 && b.link.cut && b.said.leaves == 2, "on ne laisse pas la personne devant une porte fermée");

    story = "un accord arrivé après un refus";
    Bench c;
    c.up();
    c.link.enter(c.now, "c:x"); c.pump();
    c.refuse("enter", "Non."); c.playing("c:x");
    check(c.count(Event::Playing) == 0 && c.said.leaves == 1 && c.link.cut, "le Royaume apprend que personne ne joue ce personnage");
    c.hang();
    check(c.redial(2100) >= 0, "et l'on revient");
    c.welcome();
    c.link.enter(c.now, "c:y"); c.pump(); c.playing("c:z");
    check(c.count(Event::Playing) == 0 && c.said.leaves == 2 && c.link.cut, "un autre personnage que le mien est rendu aussi");
    c.hang(); c.redial(); c.welcome();
    check(c.said.enters.back() == "c:y" && !c.link.cut, "et le mien est redemandé");
    c.playing("c:y"); c.playing("c:y");
    check(c.count(Event::Playing) == 1 && c.link.playing() && !c.link.cut, "redit, il n'est annoncé qu'une fois");
}

static void ends() {
    story = "fins";
    for (End why : {End::Contract, End::Elsewhere, End::Expelled}) {
        Bench b;
        b.up(); b.settle();
        b.link.act(b.now, "bank.put", {Value::of(1)}); b.link.act(b.now, "hero.create", {}); b.pump();
        b.closed(why);
        check(b.link.cut && b.last(Event::Ended).end == why && b.last(Event::Ended).text == "Au revoir." && b.link.pending() == 0, "la raison se voit, et plus rien n'attend");
        b.hang();
        check(b.count(Event::Offline) == 0 && b.redial(600'000) == -1, "on ne revient pas de soi-même");
        b.link.open(b.now); b.pump();
        check(b.redial() == 0, "sauf si la personne le demande");
    }
    for (End why : {End::Silent, End::Closing, End::Malformed, End::Flood}) {
        Bench b;
        b.up();
        b.step(20'000);
        b.closed(why); b.hang();
        check(b.last(Event::Offline).text == "Au revoir.", "la raison se voit");
        const int64_t rest = b.redial();
        check(why == End::Flood ? rest >= 30'000 && rest <= 32'000 : rest >= 190 && rest <= 2010, "on revient seul, plus tard si on a trop parlé");
        b.welcome(); b.step(20'000); b.hang();
        check(b.redial() <= 2010, "une seule fois");
    }
    story = "au revoir";
    Bench b;
    b.up(); b.settle();
    b.link.close(b.now); b.pump();
    check(b.link.cut && b.said.leaves == 1, "le Royaume est prévenu");
    b.hang();
    check(b.count(Event::Offline) == 0 && b.redial(600'000) == -1, "et c'est fini");

    story = "passeport";
    Bench c;
    c.up(3'600'000); c.seen.clear();
    c.step(2'699'000, 1000);
    check(c.count(Event::Passport) == 0, "encore bon");
    c.step(2000, 1000);
    check(c.count(Event::Passport) == 1, "aux trois quarts de sa vie, on en demande un autre");
    c.link.passport(c.now, "neuf", 3'600'000); c.pump();
    check(c.said.hellos.size() == 2 && c.said.hellos[1] == "neuf", "montré sans couper la connexion");
    c.link.passport(c.now, "encore", 3'600'000); c.pump();
    c.step(11'000);
    check(c.said.hellos.size() == 2, "deux à la suite : le Royaume les refuserait");
    c.step(1100);
    check(c.said.hellos.size() == 3 && c.said.hellos[2] == "encore", "le second attend son tour");
    c.refuse("hello", "Ce passeport ne prolonge pas cette connexion.");
    check(c.count(Event::Refused) == 0 && c.link.up(), "l'écran n'a rien à en faire");
    c.step(18'000);
    check(c.count(Event::Passport) == 2, "on en demande un meilleur, sans harceler");
    c.closed(End::Passport); c.hang();
    check(c.redial(20'000) == -1 && c.count(Event::Passport) == 3, "fini : on attend le suivant");
    c.link.passport(c.now, "dernier", 1000); c.pump();
    check(c.redial() == 0 && c.said.hellos.back() == "dernier", "et on revient avec");
    c.link.passport(c.now, "juste à temps", 3'600'000); c.pump();
    c.closed(End::Passport); c.hang();
    check(c.redial(20'000) >= 0 && c.said.hellos.back() == "juste à temps", "celui qui arrive pendant le refus du précédent n'est pas jeté avec lui");
    c.welcome(); c.hang();
    c.link.passport(c.now, "court", 50); c.pump();
    c.now += 100;
    check(c.redial(20'000) == -1, "un passeport fini ne se montre pas");
}

// Le même compte que dans le Royaume : un seau par limite, rempli à `per_s`, plein à `burst`.
struct Pail {
    double per_s, burst, level; uint64_t at = 0;
    Pail(double p, double b) : per_s(p), burst(b), level(b) {}
    bool take(uint64_t now) { level = std::min(burst, level + double(now - at) * per_s / 1000); at = now; if (level < 1) return false; level -= 1; return true; }
};
static void pace() {
    story = "débit";
    Bench b;
    b.up(); b.settle();
    Pail acts(4, 20), asks(4, 20), says(.5, 6);
    size_t act = 0, page = 0, word = 0, late = 0;
    acts.at = asks.at = says.at = b.now;
    for (int i = 0; i < 3000; ++i) {
        b.link.act(b.now, "bank.put", {Value::of(i)});
        b.link.ask(b.now, "bank", {});
        b.link.say(b.now, Channel::Zone, "", "gg");
        b.pump();
        b.step(20, 20);
        // Le réseau garde tout une seconde, puis le rend d'un coup.
        if (i % 50) continue;
        for (; act < b.said.acts.size(); ++act) late += !acts.take(b.now), b.done(b.said.acts[act].key);
        for (; page < b.said.asks.size(); ++page) { late += !asks.take(b.now); client_down::Answer m; m.n = b.said.asks[page]; m.ok = true; b.say(m); }
        for (; word < b.said.says.size(); ++word) late += !says.take(b.now);
    }
    check(late == 0 && act > 100 && page > 100 && word > 20, "un jeu qui demande sans arrêt reste sous la limite du Royaume, même par un réseau qui retient tout");
    check(b.last(Event::Refused).text.rfind("Doucement : réessaie dans ", 0) == 0, "celui qui parle trop vite le sait");
    for (int i = 0; i < 8; ++i) b.link.party(b.now, PartyAct::Invite, "Nom");
    check(!b.link.party(b.now, PartyAct::Invite, "Nom") && b.link.join(b.now) && b.link.report(b.now, "c:z", Blame::Spam, "trop"), "chaque limite est à part");
    check(!b.link.say(b.now + 10'000, Channel::Zone, "", std::string(961, 'a')) && !b.link.say(b.now + 10'000, Channel::Zone, "", "\xff"), "un texte que le contrat ne sait pas écrire ne part pas");
}

static void voices() {
    story = "voix";
    Bench b;
    b.up();
    for (const std::string& bad : {std::string(), std::string(257, 'p')}) b.link.voice(b.now, bad);
    b.link.enter(b.now, "c:a"); b.pump(); b.playing("c:a");
    check(b.said.permits.empty(), "rien à montrer");
    b.link.voice(b.now, "permis"); b.pump();
    check(b.said.permits == std::vector<std::string>{"permis"}, "donné en jeu, il part aussitôt");
    b.voice();
    const Event v = b.last(Event::Voice);
    check(v.n == 41 && v.key[31] == 6 && v.address == "voix.aelyra.test" && v.port == 7300, "la place est complète");
    b.playing("c:a"); b.step(60'000);
    check(b.said.permits.size() == 1, "il ne se montre qu'une fois");
    b.voiceless(VoiceOff::Off); b.voice();
    check(b.last(Event::Voiceless).off == VoiceOff::Off && b.count(Event::Voice) == 2 && b.said.permits.size() == 1, "coupée puis rouverte par le Royaume, sans rien redemander");
    b.link.voice(b.now, "plus récent"); b.pump();
    check(b.said.permits.back() == "plus récent", "un permis renouvelé part pendant la partie");
    b.link.voice(b.now, ""); b.pump();
    check(b.said.permits.size() == 2, "un permis vide ne vaut rien, et n'efface pas le précédent");

    story = "la voix ne survit pas à la liaison";
    b.seen.clear();
    b.hang();
    check(b.seen.size() == 2 && b.seen[0].kind == Event::Voiceless && b.seen[0].off == VoiceOff::Away && b.seen[1].kind == Event::Offline, "coupé : le micro se ferme avant tout le reste");
    b.seen.clear(); b.redial(); b.hang();
    check(b.count(Event::Voiceless) == 0, "une seule fois");
    b.redial(); b.welcome();
    check(b.said.permits.size() == 2, "pas avant que le personnage soit accepté");
    b.playing("c:a");
    check(b.said.permits.size() == 3 && b.said.permits.back() == "plus récent", "puis le dernier permis se remontre tout seul");
    b.voice(); b.voiceless(VoiceOff::Closed); b.seen.clear(); b.hang();
    check(b.count(Event::Voiceless) == 0, "ce que le Royaume a fermé garde son motif");
    b.redial(); b.welcome(); b.playing("c:a"); b.voice(); b.seen.clear();
    b.link.enter(b.now, "c:b"); b.pump();
    check(b.seen.size() == 2 && b.seen[0].kind == Event::Voiceless && b.seen[1].kind == Event::Lobby, "changer de personnage la ferme aussi");
    b.voice();
    check(b.count(Event::Voice) == 0, "une place arrivée après le départ ne rouvre rien");
    b.hang(); b.redial(); b.welcome(); b.playing("c:b"); b.voice(); b.seen.clear();
    b.closed(End::Elsewhere);
    check(b.seen.size() == 3 && b.seen[0].kind == Event::Voiceless && b.seen[1].kind == Event::Lobby && b.seen[2].kind == Event::Ended, "et une fin sans retour");

    story = "voix sans personnage, ou à une adresse piégée";
    Bench c;
    c.up();
    c.link.voice(c.now, "permis"); c.pump();
    c.voice(); c.voiceless(VoiceOff::Closed);
    check(c.said.permits.empty() && c.count(Event::Voice) + c.count(Event::Voiceless) == 0, "au choix du personnage, la voix n'existe pas");
    c.link.enter(c.now, "c:a"); c.pump(); c.playing("c:a");
    check(c.said.permits.size() == 1, "le permis donné trop tôt a attendu");
    c.voice("voix.test/../x");
    check(c.link.cut && c.count(Event::Voice) == 0, "une adresse qui cache autre chose ne sort pas d'ici");

    story = "un écran qui redonne son permis sans arrêt";
    Bench d;
    d.up(); d.settle();
    Pail shown(.1, 8);
    shown.at = d.now;
    size_t late = 0, seen = 0;
    for (int i = 0; i < 2000; ++i) {
        d.link.voice(d.now, "permis " + std::to_string(i)); d.pump(); d.step(100);
        for (; seen < d.said.permits.size(); ++seen) late += !shown.take(d.now);
    }
    check(late == 0 && seen > 10 && seen < 30, "reste sous la limite du Royaume");
    d.step(12'000);
    check(d.said.permits.back() == "permis 1999", "et le dernier finit par partir");
}

static void clocks() {
    story = "heure";
    Bench b;
    b.pongs = false;
    b.link.open(b.now); b.link.passport(b.now, "p", 0); b.pump(); b.redial();
    client_down::Welcome w; w.server_ms = b.now + b.ahead - 400; w.opened_ms = 5;  // parti il y a 400 ms
    b.say(w);
    auto pong = [&](uint64_t up, uint64_t down) {
        client_down::Pong m; m.t = uint32_t(b.now); b.now += up; m.server_ms = b.now + b.ahead; b.now += down; b.say(m);
    };
    auto off = [&] { const int64_t d = int64_t(b.link.server_now(b.now) - b.now - b.ahead); return d < 0 ? -d : d; };
    check(off() == 400, "au départ, à un trajet près");
    pong(50, 50); check(off() == 0 && b.link.rtt() == 100, "un aller-retour suffit");
    pong(10, 900); check(off() == 0, "une mesure plus lente ne la gâte pas");
    b.now += 61'000; pong(300, 340); check(off() == 20, "une mesure trop vieille se remplace");
    for (uint32_t t : {uint32_t(b.now) + 5, uint32_t(b.now) - 100'000}) { client_down::Pong lie; lie.t = t; lie.server_ms = 1; b.say(lie); }
    check(off() == 20 && b.link.rtt() < 1000, "une réponse à une question jamais posée ne compte pas");
}

static void nonsense() {
    story = "n'importe quoi";
    for (int first = 0; first < 2; ++first) {
        Bench b;
        b.link.open(b.now); b.link.passport(b.now, "p", 0); b.pump(); b.redial();
        if (first) b.welcome(), b.welcome(); else b.playing("c:a");
        check(b.link.cut, "le salut vient d'abord, et une seule fois");
    }
    Bench b;
    b.up();
    b.link.receive(b.now, ""); check(b.link.cut, "un message vide coupe");
    b.hang(); b.redial(); b.welcome();
    b.link.receive(b.now, std::string(1, char(client_down::Seat::kTag)) + "abc"); check(b.link.cut, "un message abîmé aussi");

    // Un monde au hasard : l'écran appuie partout, le réseau tombe, le Royaume répond juste, de travers, ou pas du tout.
    uint64_t z = 1;
    auto dice = [&](uint64_t n) { z ^= z << 13; z ^= z >> 7; z ^= z << 17; return z % n; };
    for (int world = 0; world < 60; ++world) {
        Bench w{uint8_t(world)};
        w.pongs = dice(4) != 0;
        std::map<std::string, int> open;   // demandes faites, sans issue
        std::set<std::string> all;
        std::map<std::string, std::string> owner;
        size_t read = 0, sent = 0;
        bool mic = false;
        w.link.open(w.now);
        w.link.passport(w.now, "p", dice(2) ? 0 : 400'000);
        for (int i = 0; i < 2500; ++i) {
            w.step(dice(8) ? dice(300) : dice(20'000), 250);
            if (w.link.cut || (w.linked && !dice(60))) w.hang();
            if (!w.linked && w.link.dial(w.now)) { if (dice(4)) w.link.connected(w.now), w.linked = true, w.pump(); else w.link.disconnected(w.now); }
            if (w.linked && !w.link.up() && dice(3)) w.welcome();
            const std::string who = "c:" + std::string(1, char('a' + dice(3)));
            switch (dice(27)) {
                case 0: w.link.enter(w.now, who); break;
                case 1: if (!dice(6)) w.link.lobby(w.now); break;
                case 2: case 3: case 4: case 5: {
                    const bool mine = dice(4);
                    const std::string k = w.link.act(w.now, mine ? "bank.put" : "hero.create", {Value::of(int(dice(9)))});
                    if (!k.empty()) { check(all.insert(k).second, "jamais deux fois la même clé"); open[k] = 1; owner[k] = mine ? w.link.who() : ""; }
                    break;
                }
                case 6: w.link.ask(w.now, dice(2) ? "bank" : "heroes", {}); break;
                case 7: w.link.game_up(w.now, dice(4)); break;
                case 8: w.link.game_down(w.now, dice(4)); break;
                case 9: case 10: if (!w.link.who().empty() && !w.said.who.empty()) w.playing(w.said.who); break;
                case 11: w.seat(); break;
                case 12: w.placed(); break;
                case 13: w.wait(Delay(dice(4))); break;
                case 14: if (!dice(3)) w.refuse(dice(5) ? "enter" : "hello", "Non."); break;
                case 15: case 16: case 17: if (!w.said.acts.empty()) w.done(w.said.acts[dice(w.said.acts.size())].key, dice(2)); break;
                case 18: if (!w.said.acts.empty()) { client_down::Again m; m.key = w.said.acts.back().key; m.wait_ms = uint32_t(dice(90'000)); w.say(m); } break;
                case 19: w.link.say(w.now, Channel::Near, "", "oui"); break;
                case 20: if (!dice(20)) w.closed(End(dice(9))); break;
                case 21: w.link.passport(w.now, "q", 300'000); break;
                case 24: w.link.voice(w.now, "permis"); break;
                case 25: w.voice(); break;
                case 26: w.voiceless(VoiceOff(dice(3))); break;
                case 22: if (!dice(20)) w.link.close(w.now); else w.link.open(w.now); break;
                case 23: {
                    client_down::Playing m; m.who = who; m.name = "N";
                    std::string bytes = encode(m);
                    bytes[dice(bytes.size())] = char(dice(256));
                    w.link.receive(w.now, bytes);
                    break;
                }
            }
            w.pump();
            for (; sent < w.said.acts.size(); ++sent) {
                const Said::Act& a = w.said.acts[sent];
                check(owner.count(a.key) && (owner[a.key].empty() || owner[a.key] == a.who), "une demande ne part qu'au nom de celui qui l'a faite");
                check(open.count(a.key), "une demande finie ne repart pas");
            }
            for (; read < w.seen.size(); ++read) {
                const Event::Kind kind = w.seen[read].kind;
                if (kind == Event::Voice || kind == Event::Voiceless) mic = kind == Event::Voice;
                if (kind == Event::Offline || kind == Event::Lobby || kind == Event::Ended) check(!mic, "jamais de micro ouvert sans liaison ni personnage");
                if (kind != Event::Done) continue;
                check(open.erase(w.seen[read].id) == 1, "une demande a une issue, et une seule");
            }
            check(open.size() <= 16 && w.link.pending() <= 32, "jamais plus que le Royaume n'accepte");
        }
        w.link.close(w.now); w.pump();
        for (; read < w.seen.size(); ++read) if (w.seen[read].kind == Event::Done) open.erase(w.seen[read].id);
        check(open.empty() && w.link.pending() == 0, "rien ne reste sans réponse");
    }
}

int main() {
    opening();
    entering();
    cuts();
    requests();
    refusals();
    ends();
    pace();
    voices();
    clocks();
    nonsense();
    std::printf("%d contrôles, %d échecs\n", checked, failed);
    return failed ? 1 : 0;
}
