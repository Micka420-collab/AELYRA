// L'écoute, sur de bons et de mauvais réseaux. Le temps y est joué, pas attendu.   ears_test
#include <atomic>
#include <chrono>
#include <thread>

#include "table_test.h"

using net::VoiceChannel;
using net::VoiceMode;

// Un réseau entre le relais et une personne. Les temps en millisecondes, les pertes de 0 à 1.
struct Net {
    double delay = 20, jitter = 0;     // trajet, puis retard moyen en plus
    double loss = 0, burst = 0;        // part perdue ; combien de suite, en moyenne
    double pace = 20;                  // une tranche toutes les… : l'horloge de celui qui parle n'est pas la nôtre
    size_t chunk = 1024;               // ce que la carte son demande d'un coup
};

// Des voix, un réseau, une paire d'oreilles : tout ce qu'elle entend reste dans `heard`.
struct Room {
    Ears ears{opus_decoder};
    Net net;
    Dice dice{11};
    double now = 1000;
    size_t channels = 1;
    bool bad = false;
    std::multimap<double, net::talk_down::Mix> wire;
    std::vector<float> heard;
    std::vector<double> delays;
    explicit Room(Net n = {}) : net(n) {}

    void send(double at, net::talk_down::Mix m) {
        const double p = net.burst > 1 ? (bad ? 1 - 1 / net.burst : net.loss / net.burst / (1 - net.loss)) : net.loss;
        bad = dice.part() < p;
        if (bad) return;
        at += net.delay - net.jitter * std::log(1 - dice.part());
        wire.emplace(std::ceil(at / 10) * 10, std::move(m));                    // le relais fait sa tournée toutes les dix millisecondes
    }
    void listen(double ms) {
        std::vector<float> pcm(net.chunk * channels);
        for (const double end = now + ms; now < end; now += double(net.chunk) / 48) {
            while (!wire.empty() && wire.begin()->first <= now) { ears.hear(uint64_t(wire.begin()->first), wire.begin()->second); wire.erase(wire.begin()); }
            ears.tick(uint64_t(now));
            ears.play(pcm.data(), net.chunk, channels);
            heard.insert(heard.end(), pcm.begin(), pcm.end());
            if (const float d = ears.health().delay; d > 0) delays.push_back(d);
        }
    }
    double loud(size_t from, size_t to) const { to = std::min(to, heard.size()); return from < to ? power({heard.begin() + long(from), heard.begin() + long(to)}) : 0; }
    double delay() const { double s = 0; for (double d : delays) s += d; return delays.empty() ? 0 : s / double(delays.size()); }
};

// Une personne qui tient une voyelle. `from` : l'heure de sa première tranche.
struct Mouthful {
    std::unique_ptr<Encoder> codec = opus_encoder();
    Vowel vowel;
    std::string who = "c:ana";
    uint8_t number = 1, gain = 255;
    uint16_t at = 100;
    void say(Room& room, double from, int slices, bool finish = true) {
        codec->reset();
        for (int i = 0; i < slices; ++i, ++at) {
            net::talk_down::Mix m;
            const bool end = finish && i + 1 == slices;
            m.clips = {clip(number, at, codec->encode(vowel.take(kFrame).data()), end, gain)};
            if (i < 3 || end) m.names = {name(number, who)};
            room.send(from + (i + 1) * room.net.pace, std::move(m));
        }
    }
};

// Ce que le codec rend de cette voyelle, sans réseau : environ un décibel de moins qu'à l'entrée.
static double through(double hertz = 120, double size = .15) {
    auto e = opus_encoder();
    auto d = opus_decoder();
    Vowel v;
    v.hertz = hertz;
    v.size = size;
    std::vector<float> out(kFrame * 60);
    for (size_t i = 0; i < 60; ++i) d->decode(e->encode(v.take(kFrame).data()), &out[i * kFrame]);
    return power({out.begin() + 9600, out.end()});
}

struct Score { double hole = 0, start = 0, last = 0; };
// Part des fenêtres de vingt millisecondes où la voix manque, entre son début et sa fin.
static Score score(const std::vector<float>& x, double want) {
    Score s;
    size_t a = 0, b = x.size();
    while (a < b && std::fabs(x[a]) < want * .1) ++a;
    while (b > a && std::fabs(x[b - 1]) < want * .1) --b;
    s.start = double(a) / 48;
    s.last = double(b) / 48;
    int holes = 0, all = 0;
    for (size_t i = a + 2400; i + 960 < b - std::min<size_t>(b, 2400); i += 480, ++all) holes += power({x.begin() + long(i), x.begin() + long(i) + 960}) < want / 2;
    s.hole = all ? double(holes) / all : 1;
    return s;
}

static void networks() {
    struct Case { const char* what; Net net; double hole, delay; uint64_t guessed; };
    const Case cases[] = {
        {"parfait", {}, 0, 60, 0},
        {"celui du GDD : 100 ms et 2 % de pertes", {100, 5, .02}, .004, 80, 0},
        {"wifi", {30, 15, .01}, .004, 115, 12},
        {"pertes par rafales", {30, 5, .05, 3}, .02, 90, 140},
        {"très mauvais", {60, 30, .10, 2}, .03, 185, 180},
    };
    const double normal = through();
    for (auto& c : cases) {
        Room room(c.net);
        Mouthful ana;
        ana.say(room, 1000, 50 * 30);
        room.listen(31500);
        const Score s = score(room.heard, .15);
        const auto h = room.ears.health();
        std::printf("      %-40s voix absente %.2f %%, copies %d, devinées %d, avance moyenne %.0f ms\n", c.what, s.hole * 100, int(h.rescued), int(h.guessed), room.delay());
        expect(s.hole <= c.hole && h.guessed <= c.guessed, std::string(c.what) + " : la voix se troue");
        expect(room.delay() <= c.delay, std::string(c.what) + " : trop en retard");
        near(s.last - s.start, 30000, 300, std::string(c.what) + " : la phrase garde sa durée");
        near(room.loud(48000, 48000 * 28), normal, normal * .04, std::string(c.what) + " : et sa force");
        expect(room.loud(room.heard.size() - 9600, room.heard.size()) == 0, "puis le silence");
    }
}

static void disorder() {
    Room room;
    Mouthful ana;
    std::vector<net::talk_down::Mix> sent;
    for (int i = 0; i < 100; ++i) {
        net::talk_down::Mix m;
        m.names = {name(1, "c:ana")};
        m.clips = {clip(1, uint16_t(65500 + i), ana.codec->encode(ana.vowel.take(kFrame).data()), i == 99)};   // le compte passe par zéro
        sent.push_back(m);
    }
    for (int i = 0; i < 100; ++i) {
        const int j = i % 10 == 4 ? i + 1 : i % 10 == 5 ? i - 1 : i;                                          // une sur dix échangée avec la suivante
        room.wire.emplace(1000 + i * 20, sent[size_t(j)]);
        if (i % 7 == 0) room.wire.emplace(1005 + i * 20, sent[size_t(j)]);                                     // d'autres en double
    }
    room.listen(2600);
    auto h = room.ears.health();
    expect(h.played == 100 && !h.rescued && !h.guessed, "chaque tranche une fois, dans l'ordre : " + std::to_string(h.played));
    expect(score(room.heard, .15).hole == 0, "aucun trou");
    room.heard.clear();
    for (int i = 60; i < 100; ++i) room.wire.emplace(room.now, sent[size_t(i)]);
    room.listen(500);
    expect(room.loud(0, room.heard.size()) == 0, "les doubles d'une phrase finie ne la rouvrent pas");
}

static void phrases() {
    Room room;
    Mouthful ana;
    ana.say(room, 1000, 25);
    room.listen(630);                     // cinq cents de voix, vingt de trajet, et l'avance prise contre le réseau
    expect(room.loud(room.heard.size() - 960, room.heard.size()) == 0 && !room.ears.speakers(uint64_t(room.now))[0].talking, "son nom s'éteint avec sa voix");
    room.listen(370);
    expect(room.loud(room.heard.size() - 4800, room.heard.size()) == 0 && !room.ears.speakers(uint64_t(room.now))[0].talking, "la phrase finie, plus personne ne parle");
    // Elle a parlé longtemps ailleurs : son compte a fait plus de la moitié d'un tour.
    ana.at = uint16_t(ana.at + 40000);
    room.heard.clear();
    ana.say(room, room.now, 50);
    room.listen(300);
    expect(room.ears.speakers(uint64_t(room.now))[0].talking, "elle reparle");
    room.listen(1200);
    expect(score(room.heard, .15).hole == 0 && room.loud(9600, 38400) > .13, "après quarante mille tranches dites à d'autres");
    // Deux phrases qui se touchent : la seconde commence avant que la première soit finie de jouer.
    room.heard.clear();
    const double from = room.now;
    ana.say(room, from, 25);
    ana.say(room, from + 25 * 20, 25);
    room.listen(1500);
    near(room.loud(9600, 38400), through(), .01, "deux phrases collées");
    expect(room.ears.health().guessed == 0, "sans rien deviner");
    // Une seule tranche, et une fin sans son.
    room.heard.clear();
    ana.say(room, room.now, 1);
    room.listen(400);
    expect(room.loud(0, room.heard.size()) > .01, "un mot très court s'entend");
}

static void stops() {
    // Le relais arrête une voix : celle qu'on vient de bloquer, ou qui s'éloigne. Une fin sans son, et sans claquement.
    Room room;
    Mouthful ana;
    ana.say(room, 1000, 50, false);
    net::talk_down::Mix m;
    m.clips = {clip(1, ana.at, "", true, 0)};
    room.send(1000 + 51 * 20, m);
    room.listen(2000);
    const auto& x = room.heard;
    size_t end = x.size();
    while (end && std::fabs(x[end - 1]) < 1e-6f) --end;
    float inside = 0, tail = 0;
    for (size_t i = 24000; i < 43200; ++i) inside = std::max(inside, std::fabs(x[i] - x[i - 1]));
    for (size_t i = end - 960; i < std::min(end + 10, x.size()); ++i) tail = std::max(tail, std::fabs(x[i] - x[i - 1]));
    expect(tail < inside * 1.2f, "la voix claque en s'arrêtant");
    expect(double(end) / 48 < 51 * 20 + 150, "elle s'arrête en moins de cent cinquante millisecondes");

    // Le réseau se tait une seconde, puis revient.
    Room cut;
    Mouthful bob;
    bob.say(cut, 1000, 50, false);
    cut.listen(2000);
    const uint64_t guessed = cut.ears.health().guessed;
    expect(guessed == 5, "cent millisecondes devinées, pas plus : " + std::to_string(guessed));
    expect(cut.loud(cut.heard.size() - 24000, cut.heard.size()) == 0, "puis le silence");
    cut.heard.clear();
    bob.say(cut, cut.now, 50);
    cut.listen(1500);
    expect(score(cut.heard, .15).hole == 0, "et la voix repart d'un bloc");

    // Trois secondes de voix arrivent d'un coup : on saute au présent.
    Room burst;
    Mouthful cyr;
    burst.net.delay = 0;
    cyr.say(burst, 1000, 25, false);
    burst.listen(500);
    for (int i = 0; i < 150; ++i) {
        net::talk_down::Mix late;
        late.clips = {clip(1, cyr.at++, cyr.codec->encode(cyr.vowel.take(kFrame).data()))};
        burst.wire.emplace(4500, late);
    }
    burst.listen(3000);
    cyr.say(burst, 4500, 100, false);
    burst.listen(1500);
    expect(burst.ears.health().delay < 250, "l'écoute garde trois secondes de retard : " + std::to_string(burst.ears.health().delay));
}

static void clocks() {
    for (double pace : {19.9, 20.1}) {   // cinquante fois pire qu'une mauvaise carte son
        Room room;
        room.net.pace = pace;
        Mouthful ana;
        ana.vowel.hertz = 200;
        ana.say(room, 1000, 50 * 60);
        room.listen(60000);
        const auto h = room.ears.health();
        const size_t n = 9600;
        const float* x = &room.heard[48000 * 50];
        double best = 0, pitch = 0;
        for (double f = 180; f < 220; f += .5) { double s = 0; for (int k = 3; k < 8; ++k) s += strength(x, n, f * k); if (s > best) best = s, pitch = f; }
        near(pitch, 200, 1, "la voix garde sa hauteur");
        expect(h.guessed < 10 && h.skipped == 0 && score(room.heard, .15).hole < .002, "à " + std::to_string(pace) + " ms par tranche, la voix se troue : " + std::to_string(h.guessed));
        double last = 0;
        const size_t seconds = 47 * 5;    // autant de lectures de la carte son
        for (size_t i = room.delays.size() - seconds; i < room.delays.size(); ++i) last += room.delays[i] / seconds;
        expect(h.stretched > 20 && last < 95 && last > 25, "l'avance reste la même jusqu'au bout : " + std::to_string(last));
    }
}

static void volumes() {
    const double normal = through();
    Room room;
    Mouthful ana;
    ana.gain = 128;                       // racine du volume : un quart
    ana.say(room, 1000, 50, false);
    room.listen(1100);
    near(room.loud(24000, 48000), normal * .252, .002, "le volume dit par le serveur");
    room.heard.clear();
    ana.gain = 255;
    ana.say(room, room.now - 60, 50, false);
    room.listen(900);
    float jump = 0;
    for (size_t i = 1; i < room.heard.size(); ++i) jump = std::max(jump, std::fabs(room.heard[i] - room.heard[i - 1]));
    near(room.loud(28800, 43200), normal, .006, "puis plus fort");
    expect(jump < .12f, "le volume saute : " + std::to_string(jump));
    room.ears.volume(.5f);
    room.listen(20);
    room.heard.clear();
    ana.say(room, room.now, 40, false);
    room.listen(700);
    near(room.loud(14400, 28800), normal / 2, .004, "réglage de tout le monde");
    room.ears.volume(1);
    room.ears.adjust("c:ana", 0);
    room.heard.clear();
    ana.say(room, room.now, 40, false);
    room.listen(700);
    expect(room.loud(0, room.heard.size()) < .001, "couper quelqu'un ici, tout de suite : " + std::to_string(room.loud(0, room.heard.size())));
    room.ears.adjust("c:ana", 2);
    room.heard.clear();
    ana.gain = 100;
    ana.say(room, room.now, 40, false);
    room.listen(700);
    near(room.loud(19200, 28800), normal * .1538 * 2, .005, "puis plus fort pour cette personne");
    room.ears.volume(NAN);
    room.ears.adjust("c:ana", INFINITY);
    room.listen(20);

    // À gauche, à droite, au milieu.
    for (float pan : {-1.f, 0.f, 1.f}) {
        Room wide;
        wide.channels = 2;
        Mouthful bob;
        bob.say(wide, 1000, 40);
        wide.listen(100);
        wide.ears.aim("c:ana", pan);
        wide.listen(600);
        std::vector<float> l, r;
        for (size_t i = 48000 / 2; i + 1 < wide.heard.size(); i += 2) { l.push_back(wide.heard[i]); r.push_back(wide.heard[i + 1]); }
        near(power(l), normal * (pan < 0 ? 1 : pan > 0 ? 0 : .707), .006, "oreille gauche");
        near(power(r), normal * (pan > 0 ? 1 : pan < 0 ? 0 : .707), .006, "oreille droite");
    }
}

static void crowd() {
    // Douze personnes ensemble, chacune à sa hauteur : toutes s'entendent, et rien ne dépasse.
    Room room;
    std::vector<Mouthful> people(12);
    for (size_t i = 0; i < people.size(); ++i) {
        people[i].number = uint8_t(i);
        people[i].who = "c:p" + std::to_string(i);
        people[i].vowel.hertz = 101 + 13.7 * double(i);
        people[i].vowel.size = .35;       // des micros bien trop forts
        people[i].say(room, 1000, 100, false);
    }
    const auto start = std::chrono::steady_clock::now();
    room.listen(2000);
    const double spent = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - start).count();
    std::printf("      douze voix à la fois : %.1f %% d'un cœur\n", spent / 20);
    float peak = 0;
    for (float x : room.heard) peak = std::max(peak, std::fabs(x));
    expect(peak <= 1 && peak > .5f, "crête : " + std::to_string(peak));
    int found = 0;
    for (auto& s : room.ears.speakers(uint64_t(room.now))) found += s.talking && s.level > .5f && s.force == 1;
    expect(found == 12, "douze noms à l'écran : " + std::to_string(found));
    for (auto& p : people) {
        // Ses harmoniques, là où personne d'autre n'en a.
        double mine = 0, beside = 0;
        for (int k = 2; k < 20; ++k) {
            const double f = p.vowel.hertz * k;
            bool alone = true;
            for (auto& q : people) { const double r = std::fmod(f, q.vowel.hertz); alone = alone && (&q == &p || std::min(r, q.vowel.hertz - r) > 9); }
            if (!alone) continue;
            mine += strength(&room.heard[48000], 38400, f);
            beside += strength(&room.heard[48000], 38400, f + 4.5);
        }
        expect(mine > beside * 4 && mine > .003, p.who + " ne s'entend pas dans la foule : " + std::to_string(mine) + " contre " + std::to_string(beside));
    }
    // Un micro trop fort seul : ramené à une force supportable.
    Room one;
    Mouthful bob;
    bob.vowel.size = .5;
    bob.say(one, 1000, 60, false);
    one.listen(1200);
    near(one.loud(24000, 52000), .2, .03, "une voix qui hurle dans son micro");
}

static void numbers() {
    Room room;
    Mouthful ana, bob;
    ana.say(room, 1000, 30, false);
    room.listen(900);
    bob.who = "c:bob";
    bob.at = 5;
    room.heard.clear();
    bob.say(room, room.now, 40);          // le relais a redonné ce numéro
    room.listen(300);
    std::string talking;
    for (auto& s : room.ears.speakers(uint64_t(room.now))) if (s.talking) talking += s.who;
    expect(talking == "c:bob", "ce numéro désigne maintenant : " + talking);
    room.listen(700);
    const Score s = score(room.heard, .15);
    expect(s.hole == 0, "et sa voix s'entend dès le début : " + std::to_string(s.hole) + ", de " + std::to_string(s.start) + " à " + std::to_string(s.last));

    // Son nom s'est perdu en route : la voix s'entend, et le nom viendra.
    Room lost;
    net::talk_down::Mix m;
    Mouthful cyr;
    for (int i = 0; i < 40; ++i) {
        m.clips = {clip(9, uint16_t(i), cyr.codec->encode(cyr.vowel.take(kFrame).data()))};
        m.names.clear();
        if (i == 25) m.names = {name(9, "c:cyr", VoiceChannel::Party)};
        lost.send(1000 + i * 20, m);
    }
    lost.listen(400);
    expect(lost.ears.speakers(uint64_t(lost.now)).empty() && lost.loud(9600, 19200) > .13, "sans nom, on l'entend quand même");
    lost.listen(400);
    const auto who = lost.ears.speakers(uint64_t(lost.now));
    expect(who.size() == 1 && who[0].channel == VoiceChannel::Party && who[0].talking, "puis son nom arrive");
    expect(lost.ears.health().guessed == 0, "sans couper sa voix");
}

static void nonsense() {
    // Le relais ne dirait jamais cela. Une erreur de sa part ne doit pourtant rien casser ici.
    Dice dice(77);
    Ears ears(opus_decoder);
    auto e = opus_encoder();
    Vowel vowel;
    std::vector<std::string> real;
    for (int i = 0; i < 50; ++i) real.push_back(e->encode(vowel.take(kFrame).data()));
    std::vector<float> pcm(4096 * 2);
    uint64_t now = 0;
    for (int i = 0; i < 60000; ++i) {
        net::talk_down::Mix m;
        for (size_t k = dice.below(4); k; --k) {
            std::string opus = dice.below(4) ? real[dice.below(50)] : std::string(dice.below(201), char(dice.next()));
            if (!dice.below(5) && !opus.empty()) opus[dice.below(opus.size())] = char(dice.next());
            m.clips.push_back(clip(uint8_t(dice.below(5)), dice.below(3) ? uint16_t(i / 4 + dice.below(6)) : uint16_t(dice.next()), std::move(opus), !dice.below(9), uint8_t(dice.next())));
        }
        if (!dice.below(5)) m.names.push_back(name(uint8_t(dice.below(5)), "c:p" + std::to_string(dice.below(4))));
        ears.hear(now, m);
        now += dice.below(100) ? dice.below(12) : dice.below(40000);
        if (!dice.below(3)) ears.tick(now);
        if (!dice.below(50)) ears.adjust("c:p" + std::to_string(dice.below(4)), float(dice.below(3)));
        if (!dice.below(50)) ears.aim("c:p" + std::to_string(dice.below(4)), float(dice.part() * 4 - 2));
        if (!dice.below(3000)) ears.clear();
        const size_t frames = dice.below(20) ? dice.below(1100) : dice.below(4096), channels = 1 + dice.below(2);
        ears.play(pcm.data(), frames, channels);
        for (size_t s = 0; s < frames * channels; ++s) if (!(std::fabs(pcm[s]) <= 1)) return expect(false, "un son illisible ou trop fort");
    }
}

static void two_threads() {
    Ears ears(opus_decoder);
    std::vector<net::talk_down::Mix> sent;
    std::vector<Mouthful> people(4);
    for (int i = 0; i < 400; ++i) {
        net::talk_down::Mix m;
        for (size_t k = 0; k < people.size(); ++k) {
            m.clips.push_back(clip(uint8_t(k), uint16_t(i), people[k].codec->encode(people[k].vowel.take(kFrame).data()), i % 100 == 99));
            if (i % 100 < 3) m.names.push_back(name(uint8_t(k), "c:p" + std::to_string(k)));
        }
        sent.push_back(std::move(m));
    }
    std::atomic<bool> over{false};
    std::vector<float> pcm(960);
    std::thread sound([&] { while (!over) { ears.play(pcm.data(), 480, 2); std::this_thread::sleep_for(std::chrono::microseconds(200)); } });
    for (size_t i = 0; i < sent.size(); ++i) {
        ears.hear(i * 20, sent[i]);
        ears.tick(i * 20);
        ears.adjust("c:p1", float(i % 3));
        ears.aim("c:p2", float(i % 3) - 1);
        ears.speakers(i * 20);
        ears.health();
        if (i == 200) ears.clear();
        std::this_thread::sleep_for(std::chrono::microseconds(300));
    }
    over = true;
    sound.join();
    expect(ears.health().played > 100, "les deux fils se partagent l'écoute");
}

int main(int argc, char** argv) {
    const std::map<std::string, std::function<void()>> all = {{"réseaux", networks}, {"désordre", disorder}, {"phrases", phrases}, {"arrêts", stops}, {"horloges", clocks}, {"volumes", volumes},
                                                              {"foule", crowd}, {"numéros", numbers}, {"n'importe quoi", nonsense}, {"deux fils", two_threads}};
    for (auto& row : all) if (argc < 2 || row.first == argv[1]) act(row.first.c_str(), row.second);
    std::printf(failures ? "%d ÉCHECS\n" : "tout passe\n", failures);
    return failures != 0;
}
