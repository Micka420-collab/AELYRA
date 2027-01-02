// Le casque et le micro d'une personne, de la touche au son qu'elle entend, sans réseau : le relais d'essai lui rend sa propre voix.
//   headset_test [essai]
#include <atomic>
#include <chrono>
#include <thread>

#include "echo.h"
#include "headset.h"
#include "table_test.h"

using net::VoiceChannel;
using net::VoiceHeld;
using net::VoiceMode;

static size_t phrases_in(const std::vector<std::string>& sent, Seal& relay) {   // tranches de voix parmi les paquets partis
    size_t n = 0;
    struct Count { size_t& n; void operator()(const net::talk_up::Pulse&) {} void operator()(const net::talk_up::Sound&) { ++n; } };
    for (auto& p : sent) if (std::string m; relay.open(p, m)) net::talk_up::decode(m, Count{n});
    return n;
}

// Un jeu sur une table : l'heure avance à la main, le micro et le casque sont des calculs.
struct Desk : Host {
    uint64_t now = 50000;
    Key key = key_of(3);
    std::unique_ptr<Echo> echo;              // rien : le relais ne répond pas
    Seal spy{key_of(3), 7, Seal::RelayOfPerson};
    std::vector<std::string> sent;
    std::vector<uint64_t> dials;
    std::string where;
    bool reachable = true, deaf = false, mic = false, rude = false, mute = false;   // `deaf` : le relais ne répond plus ; `mute` : le micro non plus
    uint64_t search = 0;                     // ce que dure la recherche d'une adresse : pendant ce temps, rien d'autre n'avance
    bool overheard = false;                  // micro ouvert pendant une recherche
    Voice::Link seen = Voice::Closed;        // ce que le jeu voit pendant qu'on cherche l'adresse
    int opened = 0, rate = kRate;
    size_t channels = 1;
    Note note;
    std::vector<float> left, right;
    Headset set{*this, opus_encoder(), opus_decoder};

    bool dial(const std::string& address, uint16_t port) override {
        seen = set.view()->link;
        dials.push_back(now);
        overheard |= mic;
        now += search;
        where = address + ":" + std::to_string(port);
        return reachable;
    }
    void hang_up() override { where.clear(); }
    void send(std::string_view packet) override { sent.emplace_back(packet); if (echo && !deaf) echo->take(now, packet); }
    bool receive(std::string& packet) override { return echo && !deaf && echo->give(now, packet); }
    void microphone(bool open) override { mic = open; opened += open; }

    void answer() { echo = std::make_unique<Echo>(7, key); }
    void sit() { answer(); set.open(7, key, "voix.exemple", 7100); pass(300); }
    void pass(uint64_t ms) {
        for (uint64_t end = now + ms; now < end; now += 10) {
            if ((mic && !mute) || rude) {    // `rude` : une carte son qui n'écoute pas quand on lui dit de se taire
                const size_t n = size_t(rate) / 100;
                std::vector<float> pcm(n * channels);
                const auto one = note.take(n, rate);
                for (size_t i = 0; i < n; ++i) for (size_t c = 0; c < channels; ++c) pcm[i * channels + c] = one[i];
                set.sound(pcm.data(), n, channels, rate);
            }
            while (!set.turn(now)) {}
            float out[960];
            set.play(out, 480, 2);
            for (size_t i = 0; i < 480; ++i) { left.push_back(out[2 * i]); right.push_back(out[2 * i + 1]); }
        }
    }
    double tone(double hertz, size_t from_ms, size_t ms, bool on_right = false) const {
        const auto& side = on_right ? right : left;
        return strength(side.data() + from_ms * 48, ms * 48, hertz);
    }
    size_t at() const { return left.size() / 48; }
};

static void hearing_oneself() {
    struct Card { int rate; size_t channels; };
    for (Card card : {Card{48000, 1}, Card{44100, 2}, Card{16000, 1}, Card{96000, 4}}) {
        const std::string name = std::to_string(card.rate) + " Hz, " + std::to_string(card.channels) + " voies";
        Desk d;
        d.rate = card.rate;
        d.channels = card.channels;
        d.sit();
        expect(d.set.view()->link == Voice::Ready && !d.mic && !d.opened, "relié, et le micro n'a jamais été ouvert : " + name);
        d.set.press(VoiceChannel::Party, VoiceMode::Speech);
        d.pass(1000);
        const auto v = d.set.view();
        expect(d.mic && v->open && v->talking && v->channel == VoiceChannel::Party && v->level > .3f, "touche tenue : le micro est ouvert et la jauge bouge, " + name);
        d.set.release(VoiceChannel::Party);
        d.pass(150);
        expect(!d.mic && !d.set.view()->open && d.set.view()->level == 0, "touche levée : le vrai micro se ferme, " + name);
        d.pass(1000);
        // Trois cents millisecondes pour se relier, six cents d'écho.
        expect(power({d.left.begin(), d.left.begin() + 850 * 48}) < .001, "rien avant l'écho, " + name);
        near(d.tone(440, 1100, 600), .2 / std::sqrt(2), .03, "ma voix me revient, à la bonne hauteur et à la bonne force, " + name);
        expect(power({d.left.end() - 300 * 48, d.left.end()}) < .001, "puis le silence, " + name);
        const auto& s = d.set.view()->speakers;
        expect(s.size() == 1 && s[0].who == Echo::kWho && s[0].channel == VoiceChannel::Party && !s[0].talking, "la personne entendue est nommée, " + name);
        Speaker found;
        expect(d.set.receipt(d.now, Echo::kWho, found) && !d.set.receipt(d.now, "c:autre", found), "un reçu pour la signaler, " + name);
    }
}

static void nothing_before_the_key() {
    Desk d;
    d.rude = true;
    d.note.hertz = 1000;
    d.sit();
    d.pass(2000);
    expect(!phrases_in(d.sent, d.spy), "touche levée, rien ne part, même si la carte son insiste");
    const size_t from = d.at();
    d.note.hertz = 300;
    d.set.press(VoiceChannel::Near, VoiceMode::Speech);
    d.pass(400);
    d.set.release(VoiceChannel::Near);
    d.pass(100);
    d.note.hertz = 2000;
    d.pass(1500);
    expect(d.tone(300, from, 2000) > .01, "la phrase, elle, s'entend");
    expect(d.tone(1000, from, 2000) < .0005 && d.tone(2000, from, 2000) < .0005, "ni ce qui s'est dit avant la touche, ni après : " + std::to_string(d.tone(1000, from, 2000)) + ", " + std::to_string(d.tone(2000, from, 2000)));
}

static void keys() {
    Desk d;
    d.sit();
    const auto open = [&] { d.pass(100); return d.set.view()->open; };
    d.set.press(VoiceChannel::Near, VoiceMode::Shout);
    d.set.release(VoiceChannel::Guild);
    expect(open(), "lever une autre touche ne ferme pas la phrase");
    d.set.press(VoiceChannel::Guild, VoiceMode::Shout);
    expect(open() && d.set.view()->channel == VoiceChannel::Guild && d.set.view()->mode == VoiceMode::Speech, "une autre touche : une autre phrase, et un canal ne se crie pas");
    d.set.release(VoiceChannel::Near);
    expect(open(), "la première touche, levée ensuite, ne la ferme pas");
    d.set.release(VoiceChannel::Guild);
    expect(!open(), "la bonne touche la ferme");

    d.set.press(VoiceChannel::Near, VoiceMode::Speech, false);
    d.set.release(VoiceChannel::Near);
    expect(open(), "en une pression, lever le doigt ne ferme rien");
    d.set.press(VoiceChannel::Party, VoiceMode::Speech, false);
    expect(open() && d.set.view()->channel == VoiceChannel::Party, "une autre pression change de canal");
    d.set.press(VoiceChannel::Party, VoiceMode::Speech, false);
    expect(!open(), "la même pression ferme");
    d.set.press(VoiceChannel::Near, VoiceMode::Speech, false);
    d.note.size = 0;
    d.pass(59000);
    expect(open(), "presque une minute de silence");
    d.pass(1500);
    expect(!open() && !d.mic, "une minute de silence referme le micro");
    d.note.size = .2;
    d.set.press(VoiceChannel::Near, VoiceMode::Speech);
    expect(open(), "de nouveau");
    d.set.cut();
    expect(!open() && !d.mic, "fenêtre quittée : tout de suite");
}

static void lost_relay() {
    Desk d;
    d.reachable = false;
    d.set.press(VoiceChannel::Near, VoiceMode::Speech);
    d.pass(100);
    expect(d.set.view()->link == Voice::Closed && !d.opened, "sans place, la touche n'ouvre rien");
    d.set.open(7, d.key, "voix.exemple", 7100);
    d.pass(5000);
    expect(d.dials.size() == 3 && d.sent.empty() && d.set.view()->link == Voice::Calling, "pas de réseau : on cherche une prise toutes les deux secondes, " + std::to_string(d.dials.size()));
    expect(d.seen == Voice::Calling, "pendant la recherche, le jeu sait déjà qu'on essaie");
    d.reachable = true;
    d.pass(25000);
    expect(d.dials.size() == 6 && d.sent.size() > 20 && d.where == "voix.exemple:7100", "une prise, mais pas de réponse : une neuve toutes les dix secondes, " + std::to_string(d.dials.size()));
    d.set.press(VoiceChannel::Near, VoiceMode::Speech);
    d.pass(100);
    expect(!d.opened && !d.set.view()->open, "le micro ne s'ouvre pas pour un relais qui ne répond pas");
    d.answer();
    d.pass(1500);
    expect(d.set.view()->link == Voice::Ready, "il répond : relié");
    d.pass(60000);
    expect(d.dials.size() <= 7 && d.set.view()->link == Voice::Ready, "et plus aucune prise neuve, " + std::to_string(d.dials.size()));
    d.set.press(VoiceChannel::Near, VoiceMode::Speech);
    d.pass(200);
    expect(d.mic, "on parle");
    d.deaf = true;
    d.pass(13000);
    expect(!d.mic && d.set.view()->link == Voice::Calling, "le relais s'est tu : le micro se ferme");
    d.deaf = false;
    d.pass(3000);
    expect(d.set.view()->link == Voice::Ready && !d.mic && d.opened == 1, "il revient : le micro, lui, attend la touche");
}

// Le fil de la voix attend la réponse, et c'est lui qui ferme le micro : jamais l'un pendant l'autre.
static void slow_address() {
    Desk d;
    d.reachable = false;
    d.search = 3000;
    d.set.meter(true);
    d.pass(100);
    d.set.open(7, d.key, "voix.exemple", 7100);
    d.pass(5000);
    expect(d.mic && d.dials.empty(), "jauge ouverte : on ne cherche pas encore");
    d.set.meter(false);
    d.pass(10);
    expect(!d.mic && d.dials.empty(), "elle se ferme tout de suite");
    d.pass(30000);
    size_t close = 0;
    for (size_t i = 1; i < d.dials.size(); ++i) close += d.dials[i] - d.dials[i - 1] < d.search + Headset::kRetry;
    expect(d.dials.size() >= 5 && !close && !d.overheard, "puis deux secondes de vie entre deux recherches : " + std::to_string(d.dials.size()));

    // On parle, et le Royaume donne une place ailleurs : le micro se ferme avant toute recherche.
    Desk e;
    e.sit();
    e.set.press(VoiceChannel::Near, VoiceMode::Speech);
    e.pass(200);
    expect(e.mic, "on parle");
    e.search = 3000;
    e.reachable = false;
    e.set.open(7, e.key, "ailleurs.exemple", 7100);
    e.pass(20000);
    expect(!e.mic && e.dials.size() > 2 && !e.overheard, "une autre adresse, introuvable : le micro n'attend pas");
    e.search = 0;
    e.reachable = true;
    e.set.open(7, e.key, "encore.exemple", 7100);
    e.pass(20);
    expect(e.where == "encore.exemple:7100", "une adresse neuve se cherche aussitôt");

    Desk f;
    f.reachable = false;
    f.set.open(7, f.key, "voix.exemple", 7100);
    f.set.turn(f.now);
    f.set.open(7, f.key, "ailleurs.exemple", 7100);
    f.set.turn(f.now);
    expect(f.dials.size() == 2, "même quand une recherche vient de finir : " + std::to_string(f.dials.size()));
}

static void seats() {
    Desk d;
    d.sit();
    d.set.open(7, d.key, "voix.exemple", 7100);
    d.pass(100);
    expect(d.dials.size() == 1 && d.set.view()->link == Voice::Ready, "la même place, redite, ne change rien");
    d.set.open(8, key_of(5), "voix.exemple", 7100);
    d.pass(50);
    expect(d.dials.size() == 1 && d.set.view()->link == Voice::Calling, "une autre place chez le même relais : la prise reste, la clé change");
    d.echo = std::make_unique<Echo>(8, key_of(5));
    d.pass(500);
    expect(d.set.view()->link == Voice::Ready, "et l'on est relié");
    d.echo = std::make_unique<Echo>(9, key_of(6));
    d.set.open(9, key_of(6), "ailleurs.exemple", 7200);
    d.pass(500);
    expect(d.dials.size() == 2 && d.where == "ailleurs.exemple:7200" && d.set.view()->link == Voice::Ready, "un autre relais : une autre prise");
    d.set.close();
    d.pass(100);
    const size_t before = d.sent.size();
    d.pass(20000);
    expect(d.where.empty() && d.set.view()->link == Voice::Closed && d.sent.size() == before && d.dials.size() == 2, "fermée : plus de prise, plus un paquet");
}

static void broken_mic() {
    Desk d;
    d.sit();
    d.set.press(VoiceChannel::Near, VoiceMode::Speech);
    d.pass(20);
    d.set.opened(Mic::Refused);
    d.pass(60);
    expect(!d.mic && !d.set.view()->open && d.set.view()->mic == Mic::Refused, "Windows refuse : la phrase s'arrête, et on sait pourquoi");
    d.pass(1000);
    expect(!d.mic && d.opened == 1, "rien ne réessaie tout seul");
    d.set.press(VoiceChannel::Near, VoiceMode::Speech);
    d.pass(60);
    expect(d.mic && d.opened == 2 && d.set.view()->mic == Mic::Fine, "la touche suivante réessaie");
    d.set.opened(Mic::Fine);
    d.pass(200);
    expect(d.set.view()->open, "et le micro marche");
    d.mute = true;
    d.pass(200);
    expect(d.set.view()->open && d.set.view()->mic == Mic::Fine, "un trou de deux cents millisecondes ne coupe pas la phrase");
    d.pass(200);
    expect(!d.mic && !d.set.view()->open && d.set.view()->mic == Mic::Missing, "débranché en pleine phrase : elle s'arrête, et on sait pourquoi");
    d.mute = false;
    d.pass(1000);
    expect(!d.mic && d.set.view()->mic == Mic::Missing, "rebranché : rien ne reprend tout seul");
    d.set.meter(true);
    d.pass(300);
    expect(d.mic && d.set.view()->mic == Mic::Fine && d.set.view()->level > .3f, "la jauge, elle, remarche");
}

static void slow_mic() {
    Desk d;
    d.sit();
    d.mute = true;
    d.set.press(VoiceChannel::Near, VoiceMode::Speech);
    d.pass(1500);
    expect(d.mic && d.set.view()->opening && !d.set.view()->open && d.set.view()->mic == Mic::Fine, "un casque sans fil s'ouvre : l'écran ne dit pas encore de parler");
    d.mute = false;
    d.pass(100);
    expect(!d.set.view()->opening && d.set.view()->open, "il donne du son : maintenant oui");
    d.set.press(VoiceChannel::Party, VoiceMode::Speech);
    d.pass(10);
    expect(!d.set.view()->opening && d.set.view()->open, "une autre phrase, le micro déjà ouvert : le signe ne clignote pas");
    d.set.release(VoiceChannel::Party);
    d.pass(200);
    d.mute = true;
    d.set.press(VoiceChannel::Near, VoiceMode::Speech);
    d.pass(3100);
    expect(!d.mic && !d.set.view()->opening && !d.set.view()->open && d.set.view()->mic == Mic::Missing, "trois secondes sans un son : ce micro ne marche pas, et on le dit");
}

static void gauge() {
    Desk d;
    d.pass(50);
    d.set.meter(true);
    d.pass(300);
    expect(d.mic && d.set.view()->level > .3f && !d.set.view()->open, "la jauge ouvre le micro, même voix fermée");
    d.sit();
    expect(!phrases_in(d.sent, d.spy), "et n'envoie rien");
    d.set.gain(0);
    d.pass(1000);
    expect(d.set.view()->level < .01f, "elle suit le réglage du micro");
    d.set.meter(false);
    d.pass(50);
    expect(!d.mic, "refermée avec les réglages");
    d.set.meter(true);
    d.pass(50);
    expect(d.mic, "rouverte");
    d.set.cut();
    d.pass(1000);
    expect(!d.mic, "fenêtre quittée : elle se ferme comme le reste, et attend qu'on la redemande");
}

static void tastes() {
    Desk d;
    d.sit();
    const auto from = [&](float pan) { for (int i = 0; i < 100; ++i) { d.set.aim(Echo::kWho, pan); d.pass(10); } };   // le jeu le redit à chaque image
    d.set.press(VoiceChannel::Near, VoiceMode::Speech);
    d.pass(700);
    from(-1);
    expect(d.tone(440, d.at() - 300, 300) > .1 && d.tone(440, d.at() - 300, 300, true) < .001, "elle vient de la gauche");
    from(1);
    expect(d.tone(440, d.at() - 300, 300) < .001 && d.tone(440, d.at() - 300, 300, true) > .1, "puis de la droite");
    d.set.adjust(Echo::kWho, 0);
    d.pass(500);
    expect(d.tone(440, d.at() - 300, 300, true) < .001, "muette ici");
    d.set.adjust(Echo::kWho, 1);
    d.pass(500);
    expect(d.tone(440, d.at() - 300, 300) < .001, "son volume réglé, sa voix reste à droite, même quand le relais redit son nom");
    d.set.volume(.5f);
    d.pass(500);
    const double half = d.tone(440, d.at() - 300, 300, true);
    d.set.volume(1);
    d.pass(500);
    near(d.tone(440, d.at() - 300, 300, true) / half, 2, .1, "le volume des voix");
    d.set.listen(0);
    d.pass(500);
    expect(d.tone(440, d.at() - 300, 300, true) < .001, "n'entendre personne");
}

// Le fil de la voix s'arrête un moment : le micro continue, et rien ne déborde.
static void a_pause() {
    Desk d;
    d.sit();
    d.set.press(VoiceChannel::Near, VoiceMode::Speech);
    d.pass(500);
    d.sent.clear();
    const auto pcm = d.note.take(480);
    for (int i = 0; i < 3000; ++i) d.set.sound(pcm.data(), 480, 1, kRate);
    d.now += 200;
    d.set.turn(d.now);
    expect(d.sent.size() <= 15, "trente secondes de retard ne partent pas d'un coup : " + std::to_string(d.sent.size()) + " paquets");
    d.set.sound(nullptr, 480, 1, kRate);
    d.set.sound(pcm.data(), 480, 0, kRate);
    d.set.sound(pcm.data(), 480, 1, 0);
    d.set.sound(pcm.data(), 480, 1, 7);
    d.pass(300);
    expect(d.set.view()->open, "un son sans forme ne casse rien");
}

// Les quatre fils pour de vrai, chacun à son rythme, avec des gestes au hasard.
static void four_threads() {
    struct Live : Host {
        std::unique_ptr<Echo> echo;
        std::atomic<bool> mic{false};
        static uint64_t clock() { return uint64_t(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count()); }
        bool dial(const std::string&, uint16_t) override { return true; }
        void hang_up() override {}
        void send(std::string_view packet) override { if (echo) echo->take(clock(), packet); }
        bool receive(std::string& packet) override { return echo && echo->give(clock(), packet); }
        void microphone(bool open) override { mic = open; }
    } host;
    host.echo = std::make_unique<Echo>(7, key_of(3), 20);
    Headset set(host, opus_encoder(), opus_decoder);
    std::atomic<bool> over{false};
    std::atomic<size_t> loud{0};
    std::thread voice([&] { while (!over) if (const uint32_t wait = set.turn(Live::clock())) std::this_thread::sleep_for(std::chrono::milliseconds(std::min(wait, 2u))); });
    std::thread mic([&] {
        Note note;
        while (!over) {
            if (host.mic) { const auto pcm = note.take(480); set.sound(pcm.data(), 240, 2, 48000); }
            std::this_thread::sleep_for(std::chrono::milliseconds(5));
        }
    });
    std::thread phones([&] {
        std::vector<float> pcm(960);
        while (!over) { set.play(pcm.data(), 480, 2); loud += power(pcm) > .01; std::this_thread::sleep_for(std::chrono::milliseconds(10)); }
    });
    Dice dice(5);
    set.open(7, key_of(3), "ici", 1);
    size_t heard = 0;
    for (int i = 0; i < 300; ++i) {
        const auto channel = VoiceChannel(dice.below(3));
        switch (dice.below(24)) {
            case 0: case 1: case 2: case 3: set.press(channel, VoiceMode::Speech, dice.below(4)); break;
            case 4: set.release(channel); break;
            case 5: set.cut(); break;
            case 6: set.meter(dice.below(2)); break;
            case 7: set.gain(float(dice.part() * 2)); break;
            case 8: set.volume(float(dice.part() * 2)); break;
            case 9: set.listen(uint8_t(dice.below(8)) | 1); break;
            case 10: if (!dice.below(8)) set.opened(Mic::Missing); break;
            default: set.aim(Echo::kWho, float(dice.part() * 2 - 1));
        }
        const auto v = set.view();
        heard += !v->speakers.empty();
        Speaker found;
        set.receipt(Live::clock(), Echo::kWho, found);
        std::this_thread::sleep_for(std::chrono::milliseconds(5));
    }
    over = true;
    for (std::thread* t : {&voice, &mic, &phones}) t->join();
    expect(heard > 20 && loud > 10, "on s'est entendu : " + std::to_string(heard) + " vues, " + std::to_string(loud) + " sons");
}

int main(int argc, char** argv) {
    const std::map<std::string, std::function<void()>> all = {{"s'écouter", hearing_oneself}, {"rien avant la touche", nothing_before_the_key}, {"touches", keys}, {"relais perdu", lost_relay}, {"adresse lente", slow_address}, {"places", seats},
                                                              {"micro refusé", broken_mic}, {"micro lent", slow_mic}, {"jauge", gauge}, {"réglages", tastes}, {"pause", a_pause}, {"quatre fils", four_threads}};
    for (auto& row : all) if (argc < 2 || row.first == argv[1]) act(row.first.c_str(), row.second);
    std::printf(failures ? "%d ÉCHECS\n" : "tout passe\n", failures);
    return failures != 0;
}
