// Le micro, le chiffrement, le codec et la place chez le relais. Une règle, un essai.   voice_test [paquets.txt]
#include "monocypher.h"
#include "rate.h"
#include "table_test.h"

namespace mono = MONOCYPHER_CPP_NAMESPACE;
using net::VoiceChannel;
using net::VoiceHeld;
using net::VoiceMode;

static std::string bytes(const std::string& hex) {
    std::string b;
    for (size_t i = 0; i + 1 < hex.size(); i += 2) b += char(std::stoi(hex.substr(i, 2), nullptr, 16));
    return b;
}
static std::string hex(std::string_view b) {
    std::string s;
    for (char c : b) { s += "0123456789abcdef"[uint8_t(c) >> 4]; s += "0123456789abcdef"[uint8_t(c) & 15]; }
    return s;
}

// ---------------------------------------------------------------- chiffrement

static void rfc() {   // RFC 8439, partie 2.8.2
    const std::string key = bytes("808182838485868788898a8b8c8d8e8f909192939495969798999a9b9c9d9e9f"), nonce = bytes("070000004041424344454647"),
                      ad = bytes("50515253c0c1c2c3c4c5c6c7"),
                      text = "Ladies and Gentlemen of the class of '99: If I could offer you only one tip for the future, sunscreen would be it.";
    const auto u = [](const std::string& s) { return reinterpret_cast<const uint8_t*>(s.data()); };
    std::string to(text.size(), 0), tag(16, 0);
    mono::crypto_aead_ctx ctx;
    mono::crypto_aead_init_ietf(&ctx, u(key), u(nonce));
    mono::crypto_aead_write(&ctx, reinterpret_cast<uint8_t*>(&to[0]), reinterpret_cast<uint8_t*>(&tag[0]), u(ad), ad.size(), u(text), text.size());
    expect(hex(to) == "d31a8d34648e60db7b86afbc53ef7ec2a4aded51296e08fea9e2b5a736ee62d63dbea45e8ca9671282fafb69da92728b1a71de0a9e060b2905d6a5b67ecd3b36"
                      "92ddbd7f2d778b8c9803aee328091b58fab324e4fad675945585808b4831d7bc3ff4def08e4b7a9de576d26586cec64b6116", "texte chiffré");
    expect(hex(tag) == "1ae10b594f09e26a7e902ecbd0600691", "sceau");
}

static void same_packets(const std::string& path) {
    std::ifstream f(path);
    std::string group, count, clear, packet;
    std::map<std::string, std::pair<Seal::Side, Seal::Side>> sides = {{"talk_up", {Seal::Person, Seal::RelayOfPerson}}, {"talk_down", {Seal::RelayOfPerson, Seal::Person}},
                                                                      {"post_up", {Seal::Post, Seal::RelayOfPost}}, {"post_down", {Seal::RelayOfPost, Seal::Post}}};
    std::map<std::string, std::unique_ptr<Seal>> says, hears;
    int rows = 0;
    while (f >> group >> count >> clear >> packet) {
        expect(sides.count(group) == 1, "groupe " + group);
        if (!says[group]) {
            says[group] = std::make_unique<Seal>(key_of(0), 0x01020304, sides[group].first);
            hears[group] = std::make_unique<Seal>(key_of(0), 0x01020304, sides[group].second);
        }
        expect(hex(says[group]->shut(bytes(clear))) == packet, group + " " + count + " : autres octets que la référence");
        std::string back;
        expect(hears[group]->open(bytes(packet), back) && hex(back) == clear, group + " " + count + " : paquet de référence refusé");
        ++rows;
    }
    expect(rows == 8, "huit paquets attendus, " + std::to_string(rows) + " lus dans " + path);
}

static void forgeries() {
    const Key key = key_of(3);
    Seal me(key, 77), relay(key, 77, Seal::RelayOfPerson);
    std::string out;
    const std::string good = me.shut("bonjour"), told = relay.shut("salut");
    for (size_t i = 0; i < good.size() * 8; ++i) {
        std::string bad = good;
        bad[i / 8] = char(uint8_t(bad[i / 8]) ^ (1 << (i % 8)));
        expect(!relay.open(bad, out) && out.empty(), "un bit changé passe : " + std::to_string(i));
    }
    for (size_t n = 0; n < good.size(); ++n) expect(!relay.open(good.substr(0, n), out), "un paquet coupé passe : " + std::to_string(n));
    expect(!relay.open(good + "x", out), "un paquet rallongé passe");
    expect(!me.open(good, out), "son propre paquet lui revient");
    Seal other(key_of(4), 77, Seal::RelayOfPerson), seat(key, 78, Seal::RelayOfPerson), post(key, 77, Seal::RelayOfPost);
    expect(!other.open(good, out) && !seat.open(good, out) && !post.open(good, out), "autre clé, autre place ou autre rôle");
    expect(relay.open(good, out) && out == "bonjour", "le vrai passe");
    expect(!relay.open(good, out), "une seconde fois, non");
    expect(me.open(told, out) && out == "salut" && !me.open(told, out), "dans l'autre sens aussi");
    expect(me.shut("").empty() && me.shut(std::string(Seal::kMost - 24, 'x')).empty(), "vide ou trop long : rien ne part");
    expect(me.shut(std::string(Seal::kMost - 25, 'x')).size() == Seal::kMost, "le plus long passe");
    Seal worn(key, 77, Seal::Person, 0, 2);
    expect(!worn.shut("un").empty() && !worn.shut("deux").empty() && worn.shut("trois").empty(), "clé usée : il faut une autre place");
    Dice dice(5);
    for (int i = 0; i < 200000; ++i) {
        std::string junk(dice.below(80), 0);
        for (char& c : junk) c = char(dice.next());
        if (!junk.empty()) junk[0] = 2;
        expect(!me.open(junk, out), "du bruit passe");
    }
}

static void order() {
    const Key key = key_of(9);
    Seal me(key, 1), relay(key, 1, Seal::RelayOfPerson);
    std::vector<std::string> sent;
    for (int i = 1; i <= 400; ++i) sent.push_back(relay.shut(std::to_string(i)));
    std::string out;
    const auto take = [&](int n) { return me.open(sent[size_t(n - 1)], out) && out == std::to_string(n); };
    expect(take(5) && take(1) && take(4) && !take(5) && !take(1) && take(2), "en désordre, chacun une fois");
    expect(take(200) && !take(200) && take(73) && !take(72) && !take(5), "cent vingt-huit de retard au plus");
    expect(take(400) && take(273) && !take(272) && take(399), "après un grand saut");
    Seal far(key, 1);
    int lost = 0;
    for (int i = 1; i <= 100; ++i) if (i % 4) { std::string packet = sent[size_t(i - 1)]; far.open(packet, out); } else ++lost;
    near(far.lost(), .25, .03, "un quart de pertes");
    expect(lost == 25, "compte de l'essai");

    // Le compte part de l'heure : il repasse par zéro tous les quarante-neuf jours.
    Seal late(key, 1, Seal::Person, UINT32_MAX - 200), peer(key, 1, Seal::RelayOfPerson);
    sent.clear();
    for (int i = 1; i <= 400; ++i) sent.push_back(late.shut(std::to_string(i)));
    const auto hears = [&](int n) { return peer.open(sent[size_t(n - 1)], out) && out == std::to_string(n); };
    expect(hears(190) && hears(1 + 190 - 128) && !hears(190 - 128), "juste avant zéro");
    expect(hears(210) && hears(199) && hears(200) && hears(201) && hears(202) && !hears(200) && !hears(190), "en le passant, chacun une fois");
    expect(hears(400) && !hears(210) && !hears(1) && !hears(400), "et après");
    peer.lost();
    for (int i = 1; i <= 100; ++i) if (i % 2) { const std::string packet = late.shut("x"); peer.open(packet, out); } else late.shut("x");
    expect(peer.lost() > .05f, "les pertes se comptent encore");
    Seal fresh(key, 1, Seal::Person, 700000), there(key, 1, Seal::RelayOfPerson);
    for (int i = 0; i < 40; ++i) there.open(fresh.shut("x"), out);
    expect(there.lost() == 0, "les comptes d'avant le premier paquet ne se sont pas perdus en route");
}

// ---------------------------------------------------------------- codec et fréquence

static void codec() {
    auto e = opus_encoder();
    auto d = opus_decoder();
    if (!e || !d) return expect(false, "libopus absente ou trop ancienne");
    Speech talk;
    Note note;
    size_t octets = 0, most = 0;
    float pcm[kFrame];
    std::vector<float> heard;
    for (int i = 0; i < 250; ++i) {
        const std::string s = e->encode((i < 200 ? talk.take(kFrame) : note.take(kFrame)).data());
        if (s.empty()) { expect(false, "tranche vide"); return; }
        const uint8_t toc = uint8_t(s[0]), config = toc >> 3;
        const bool twenty = config == 1 || config == 5 || config == 9 || config == 13 || config == 15 || config == 19 || config == 23 || config == 27 || config == 31;
        expect(!(toc & 7) && twenty, "le relais refuserait cette tranche : " + std::to_string(toc));
        octets += s.size();
        most = std::max(most, s.size());
        expect(d->decode(s, pcm), "décodage");
        if (i >= 230) heard.insert(heard.end(), pcm, pcm + kFrame);
    }
    const double bits = double(octets) * 8 * 50 / 250;
    std::printf("      %.1f kb/s en moyenne, %zu octets au plus\n", bits / 1000, most);
    expect(bits < 27000 && most <= kMostOpus, "débit au-delà du budget : " + std::to_string(bits));
    near(strength(heard.data(), heard.size(), 440), .2, .02, "la note revient à la même force");
    const std::string s = e->encode(note.take(kFrame).data());
    std::string stereo = s, twice = s, two = s;
    stereo[0] = char(uint8_t(stereo[0]) | 4);
    two[0] = char((uint8_t(two[0]) & 0xFC) | 1);
    expect(!d->decode("", pcm) && !d->decode(std::string(kMostOpus + 1, 'x'), pcm) && !d->decode(two + two, pcm), "tranche vide, trop longue, ou double");
    Dice dice(3);
    for (int i = 0; i < 20000; ++i) {   // le son des autres peut être n'importe quoi : rien ne casse, et rien ne dépasse
        std::string junk(1 + dice.below(kMostOpus), 0);
        for (char& c : junk) c = char(dice.next());
        if (dice.below(2)) junk[0] = s[0];
        const bool ok = dice.below(3) ? d->decode(junk, pcm) : d->rescue(junk, pcm);
        if (ok) for (float x : pcm) if (!(std::fabs(x) <= 1)) { expect(false, "son illisible"); break; }
    }
    d->reset();
    d->guess(pcm);
    expect(std::fabs(pcm[0]) <= 1, "deviner sans rien savoir");
    expect(opus_recent("libopus 1.4") && opus_recent("libopus 1.1.4") && opus_recent("libopus 1.6.1-dirty") && opus_recent("libopus 2.0") && opus_recent("libopus 1.12"), "versions sûres");
    expect(!opus_recent("libopus 1.1") && !opus_recent("libopus 1.1.3-fixed") && !opus_recent("libopus 0.9.14") && !opus_recent("libopus unknown") && !opus_recent(nullptr), "versions trop anciennes");
}

// La copie portée par la tranche suivante vaut mieux que deviner : c'est elle qui rend une perte inaudible.
static void rescue() {
    auto e = opus_encoder();
    std::vector<std::string> sent;
    Speech talk;
    for (int i = 0; i < 400; ++i) sent.push_back(e->encode(talk.take(kFrame).data()));
    double saved = 0, guessed = 0, sum = 0;
    int count = 0;
    for (size_t lost = 20; lost + 1 < sent.size(); lost += 7) {
        auto whole = opus_decoder(), a = opus_decoder(), b = opus_decoder();
        float want[kFrame], x[kFrame], y[kFrame];
        for (size_t i = lost - 20; i < lost; ++i) { whole->decode(sent[i], want); a->decode(sent[i], x); b->decode(sent[i], y); }
        whole->decode(sent[lost], want);
        expect(a->rescue(sent[lost + 1], x), "secours");
        b->guess(y);
        const auto spectrum = [](const float* p) { std::vector<double> v; for (double f = 150; f < 4000; f *= 1.12) v.push_back(strength(p, kFrame, f)); return v; };
        const auto w = spectrum(want), u = spectrum(x), g = spectrum(y);
        for (size_t i = 0; i < w.size(); ++i) { saved += std::pow(u[i] - w[i], 2); guessed += std::pow(g[i] - w[i], 2); sum += w[i] * w[i]; }
        ++count;
    }
    std::printf("      écart du spectre après une perte : %.0f %% avec la copie, %.0f %% en devinant (%d pertes)\n", 100 * std::sqrt(saved / sum), 100 * std::sqrt(guessed / sum), count);
    expect(saved < guessed * .5, "la copie n'apporte rien");
}

static void rates() {
    for (int from : {8000, 16000, 32000, 44100, 48000, 96000, 192000}) {
        Rate rate(from, kRate), other(from, kRate);
        Note note{1000, .5};
        const auto in = note.take(size_t(from), from);
        std::vector<float> out, bits;
        rate.run(in.data(), in.size(), out);
        Dice dice(7);
        for (size_t at = 0; at < in.size();) { const size_t n = std::min(in.size() - at, 1 + dice.below(700)); other.run(&in[at], n, bits); at += n; }
        expect(out == bits, "le découpage change le son");
        near(double(out.size()), kRate, 40, "une seconde reste une seconde");
        // Ce qui reste une fois la note retirée.
        const size_t n = 9600;
        double re = 0, im = 0, rest = 0;
        const float* x = &out[2400];
        for (size_t i = 0; i < n; ++i) { re += x[i] * std::cos(kTurn * 1000 * double(i) / kRate); im += x[i] * std::sin(kTurn * 1000 * double(i) / kRate); }
        re *= 2. / double(n), im *= 2. / double(n);
        for (size_t i = 0; i < n; ++i) rest += std::pow(x[i] - re * std::cos(kTurn * 1000 * double(i) / kRate) - im * std::sin(kTurn * 1000 * double(i) / kRate), 2);
        const double clean = 10 * std::log10(double(n) * (re * re + im * im) / 2 / rest);
        near(std::hypot(re, im), .5, .005, "force gardée à " + std::to_string(from));
        expect(clean > 65, "bruit à " + std::to_string(from) + " : " + std::to_string(clean) + " dB");
    }
    Rate rate(96000, kRate);
    Note shrill{30000, .5};
    std::vector<float> out;
    const auto in = shrill.take(96000, 96000);
    rate.run(in.data(), in.size(), out);
    expect(power({out.begin() + 500, out.end()}) < .001, "un son trop aigu se replierait dans la voix");
    expect(!Rate(0, 48000).ok() && !Rate(48000, 1 << 30).ok() && !Rate(-5, 48000).ok(), "fréquences impossibles");
}

// ---------------------------------------------------------------- micro

static std::vector<Mouth::Said> drain(Mouth& m) { auto v = std::move(m.out); m.out.clear(); return v; }

static void closed_by_default() {
    Mouth m(opus_encoder());
    Note note;
    const auto pcm = note.take(kFrame * 100);
    m.hear(pcm.data(), pcm.size());
    expect(m.out.empty() && !m.open() && m.level() == 0, "sans appuyer, rien ne sort et rien n'est encodé");
    m.release();
    m.cut();
    expect(m.out.empty(), "relâcher sans avoir appuyé ne dit rien");
    expect(m.measure(pcm.data(), kFrame) > .7f && m.out.empty() && !m.open(), "la jauge mesure sans rien envoyer");
}

static void a_phrase() {
    Mouth m(opus_encoder());
    Note note;
    const auto say = [&](size_t n) { const auto pcm = note.take(n); m.hear(pcm.data(), n); };
    m.press(VoiceChannel::Party, VoiceMode::Speech);
    expect(m.open() && m.talking(), "appuyer ouvre le micro");
    say(kFrame * 10 + 100);
    expect(m.level() > .7f, "la jauge monte");
    m.release();
    expect(m.open() && !m.talking(), "le micro reste ouvert le temps de la fin du mot");
    say(kFrame * 10);
    const auto out = drain(m);
    expect(!m.open() && m.level() == 0, "puis il se ferme");
    expect(out.size() == 14, "dix tranches, puis soixante millisecondes : " + std::to_string(out.size()));
    for (size_t i = 0; i < out.size(); ++i)
        expect(out[i].first == !i && out[i].end == (i + 1 == out.size()) && out[i].channel == VoiceChannel::Party && !out[i].opus.empty(), "début, fin et canal de la tranche " + std::to_string(i));
    say(kFrame * 5);
    expect(m.out.empty(), "rien ne part ensuite");

    m.press(VoiceChannel::Near, VoiceMode::Shout);
    say(kFrame * 2 + 500);
    m.cut();
    const auto cut = drain(m);
    expect(cut.size() == 3 && cut.back().end && !m.open(), "coupé tout de suite, avec sa fin");
    m.press(VoiceChannel::Near, VoiceMode::Speech);
    m.cut();
    expect(m.out.empty() && !m.open(), "une phrase sans un son n'existe pas");

    m.press(VoiceChannel::Near, VoiceMode::Speech);
    say(kFrame * 3);
    m.press(VoiceChannel::Guild, VoiceMode::Speech);
    say(kFrame * 2);
    const auto two = drain(m);
    expect(two.size() == 6 && two[3].end && two[3].channel == VoiceChannel::Near && two[4].first && two[4].channel == VoiceChannel::Guild, "une autre touche finit la phrase et en ouvre une autre");
    m.release();
    say(kFrame);
    m.press(VoiceChannel::Guild, VoiceMode::Speech);
    say(kFrame * 5);
    bool ended = false;
    for (auto& s : drain(m)) ended = ended || s.end || s.first;
    expect(!ended && m.talking(), "relâchée puis reprise aussitôt : la même phrase");

    Mouth none(nullptr);
    none.press(VoiceChannel::Near, VoiceMode::Speech);
    expect(!none.open(), "sans codec, pas de micro");
}

static void left_open() {
    Mouth m(opus_encoder());
    Note note;
    std::vector<float> silence(kFrame, 0.f);
    m.press(VoiceChannel::Near, VoiceMode::Speech, false);
    for (int i = 0; i < 50 * 55; ++i) m.hear(silence.data(), kFrame);
    expect(m.talking(), "cinquante-cinq secondes de silence");
    m.hear(note.take(kFrame).data(), kFrame);
    for (int i = 0; i < 50 * 59; ++i) m.hear(silence.data(), kFrame);
    expect(m.talking(), "un mot, et la minute repart");
    for (int i = 0; i < 50 * 2; ++i) m.hear(silence.data(), kFrame);
    expect(!m.open() && m.out.back().end, "une minute sans rien dire referme le micro");
    m.out.clear();
    m.press(VoiceChannel::Near, VoiceMode::Speech, true);
    for (int i = 0; i < 50 * 61; ++i) m.hear(silence.data(), kFrame);
    expect(m.talking(), "touche tenue : c'est elle qui décide");
}

static void clean_sound() {
    struct Plain final : Encoder {
        std::vector<float>* to;
        explicit Plain(std::vector<float>* v) : to(v) {}
        std::string encode(const float* pcm) override { to->insert(to->end(), pcm, pcm + kFrame); return "x"; }
        void expect_loss(float) override {}
        void reset() override {}
    };
    std::vector<float> got;
    const auto pass = [&](const std::vector<float>& in, float gain) {
        got.clear();
        Mouth m(std::make_unique<Plain>(&got));
        m.gain(gain);
        m.press(VoiceChannel::Near, VoiceMode::Speech);
        m.hear(in.data(), in.size());
        return std::vector<float>(got.begin() + std::ptrdiff_t(got.size() / 2), got.end());
    };
    Note hum{30, .2}, voice{300, .2}, loud{300, 3};
    expect(power(pass(hum.take(48000), 1)) < .02, "un grondement de trente hertz traverse");
    near(power(pass(voice.take(48000), 1)), .2 / std::sqrt(2), .003, "la voix garde sa force");
    near(power(pass(voice.take(48000), 2)), .4 / std::sqrt(2), .006, "réglage du micro");
    for (float x : pass(loud.take(48000), 4)) if (std::fabs(x) > 1) { expect(false, "un micro trop fort dépasse"); break; }
    expect(power(pass(std::vector<float>(48000, .5f), 1)) < .0001, "un micro décentré se recentre");
    std::vector<float> mad = voice.take(9600);
    mad[2000] = NAN;
    mad[2001] = INFINITY;
    for (float x : pass(mad, NAN)) if (!std::isfinite(x)) { expect(false, "un micro fou rend tout illisible"); break; }
    pass(voice.take(9600), 1);
    expect(std::fabs(got[0]) < 1e-6 && std::fabs(got[1]) < .01, "la phrase commence doucement");
}

// ---------------------------------------------------------------- la place chez le relais

struct Table {
    uint64_t now = 100000;
    Voice v{opus_encoder(), opus_decoder};
    Facing relay{key_of(1), 7};
    Note note;
    Table() { v.open(now, 7, key_of(1)); }
    void pass(uint64_t ms, bool mic = true) {   // dix millisecondes à la fois, micro branché
        for (uint64_t end = now + ms; now < end; now += 10) {
            if (mic && v.mouth.open()) { const auto pcm = note.take(480); v.capture(now, pcm.data(), pcm.size()); }
            v.tick(now);
            relay.take(v.out);
        }
    }
    void hear(const std::string& packet) { v.receive(now, packet); relay.take(v.out); }
    void welcome() {
        relay.take(v.out);
        net::talk_down::Check c;
        c.token = 99;
        hear(relay.say(c));
        hear(relay.held(VoiceHeld::Free));
        relay.pulses.clear();
    }
};

static void calling() {
    Table t;
    expect(t.v.link() == Voice::Calling, "une place, pas encore de réponse");
    t.pass(1000);
    expect(t.relay.pulses.size() >= 4 && t.relay.pulses[0].ears == 7 && !t.relay.pulses[0].token, "on insiste : le relais apprend la place un peu après nous");
    const size_t before = t.relay.pulses.size();
    net::talk_down::Check c;
    c.token = 0xABCDEF;
    t.hear(t.relay.say(c));
    expect(t.relay.pulses.size() == before + 1 && t.relay.pulses.back().token == 0xABCDEF, "la question a sa réponse aussitôt");
    t.now += 40;
    t.hear(t.relay.held(VoiceHeld::Free));
    expect(t.v.link() == Voice::Ready && t.v.trip() == 40, "relié, quarante millisecondes aller-retour : " + std::to_string(t.v.trip()));
    t.now += 500;
    t.hear(t.relay.held(VoiceHeld::Free));
    expect(t.v.trip() == 40, "la même heure redite plus tard ne mesure rien");
    t.relay.pulses.clear();
    t.pass(10000);
    expect(t.relay.pulses.size() == 2, "un pouls toutes les cinq secondes : " + std::to_string(t.relay.pulses.size()));
    t.pass(4000);
    expect(t.v.link() == Voice::Calling, "sans réponse, la place n'est plus sûre");
    t.relay.pulses.clear();
    t.pass(3000);
    expect(t.relay.pulses.size() == 3, "et l'on rappelle chaque seconde");
    t.hear(t.relay.held(VoiceHeld::Free));
    expect(t.v.link() == Voice::Ready && !t.relay.bad, "de nouveau relié, et tout ce qui est parti se lisait");
}

static void same_seat() {
    Table t;
    t.welcome();
    t.v.open(t.now, 7, key_of(1));
    t.v.press(t.now, VoiceChannel::Near, VoiceMode::Speech);
    t.pass(100);
    expect(!t.relay.bad && t.relay.sounds.size() == 5, "la même place redite garde son compte : sinon le relais refuserait tout");
    t.v.open(t.now, 8, key_of(2));
    expect(!t.v.mouth.open() && t.v.link() == Voice::Calling, "une autre place : tout recommence");
    Facing other(key_of(2), 8);
    t.v.press(t.now, VoiceChannel::Near, VoiceMode::Speech);
    expect(!t.v.mouth.open(), "le micro ne s'ouvre pas pour un relais qui n'a pas répondu");
    other.take(t.v.out);
    t.v.receive(t.now, other.held(VoiceHeld::Free));
    t.v.press(t.now, VoiceChannel::Near, VoiceMode::Speech);
    const auto pcm = t.note.take(kFrame);
    t.v.capture(t.now, pcm.data(), pcm.size());
    other.take(t.v.out);
    expect(!other.bad && other.sounds.size() == 1, "avec sa clé et son compte");
    expect(uint16_t(other.sounds[0].at - t.relay.sounds.back().at) < 64, "le compte des tranches avance encore : " + std::to_string(other.sounds[0].at) + " après " + std::to_string(t.relay.sounds.back().at));
    t.v.close();
    t.v.press(t.now, VoiceChannel::Near, VoiceMode::Speech);
    t.v.capture(t.now, pcm.data(), pcm.size());
    t.v.tick(t.now + 60000);
    expect(t.v.out.empty() && !t.v.mouth.open() && t.v.link() == Voice::Closed, "sans place, le micro ne s'ouvre pas et rien ne part");
}

// Une même clé ne scelle jamais deux messages sous le même compte : qui les verrait passer y lirait, puis écrirait à notre place.
static void reopened() {
    Table t;
    std::set<std::string> heads;
    size_t sent = 0;
    const auto pass = [&](uint64_t ms) {
        for (uint64_t end = t.now + ms; t.now < end; t.now += 10) {
            if (t.v.mouth.open()) { const auto pcm = t.note.take(480); t.v.capture(t.now, pcm.data(), pcm.size()); }
            t.v.tick(t.now);
            for (auto& p : t.v.out) { heads.insert(p.substr(0, 9)); ++sent; }   // genre, place, compte
            t.relay.take(t.v.out);
        }
    };
    for (uint64_t gap : {500, 10, 0, 0}) {
        t.v.receive(t.now, t.relay.held(VoiceHeld::Free));
        t.v.press(t.now, VoiceChannel::Near, VoiceMode::Speech);
        pass(gap == 10 ? 1000 : 300);
        for (int i = 0; i < (gap ? 40 : 900); ++i) t.v.listen(t.now, uint8_t(1 + i % 2));   // un déluge, plus rapide que l'heure
        for (auto& p : t.v.out) { heads.insert(p.substr(0, 9)); ++sent; }
        t.relay.take(t.v.out);
        t.v.close();
        t.now += gap;
        t.v.open(t.now, 7, key_of(1));
        pass(gap ? 50 : 10);
    }
    expect(heads.size() == sent && sent > 200, "un compte a servi deux fois : " + std::to_string(sent - heads.size()) + " sur " + std::to_string(sent));
    expect(!t.relay.bad && t.relay.sounds.size() > 80, "et le relais entend tout, sans attendre que le compte rattrape l'ancien");
}

// La touche prévient le relais avant que le micro ne donne rien : il dit tout de suite si la phrase est permise, et la zone
// compte les murs avant le premier mot.
static void coming() {
    Table t;
    t.welcome();
    auto &sounds = t.relay.sounds, &comings = t.relay.comings;
    t.v.press(t.now, VoiceChannel::Near, VoiceMode::Shout);
    t.relay.take(t.v.out);
    expect(comings.size() == 1 && comings[0].channel == VoiceChannel::Near && comings[0].mode == VoiceMode::Shout && sounds.empty() && t.relay.pulses.size() == 1, "dès la touche, avant tout son");
    t.hear(t.relay.held(VoiceHeld::Breath));
    expect(!t.v.mouth.open() && t.v.held() == VoiceHeld::Breath && sounds.size() == 1 && sounds[0].end && sounds[0].opus.empty(), "refusée avant le premier mot, et rien n'en est parti");

    // Un casque sans fil met du temps à s'ouvrir : l'annonce se répète, sinon le relais croirait la phrase finie.
    sounds.clear(), comings.clear();
    t.v.press(t.now, VoiceChannel::Near, VoiceMode::Speech);
    t.pass(1000, false);
    expect(comings.size() >= 10 && comings.size() <= 11 && sounds.empty(), "dix fois par seconde : " + std::to_string(comings.size()));
    t.pass(20);
    const size_t said = comings.size();
    t.pass(180);
    expect(comings.size() == said && sounds.size() == 10 && sounds[0].at == comings[0].at && sounds[0].at == comings.back().at, "puis les mots, sous le numéro annoncé, et plus une annonce");
    t.v.cut(t.now);
    t.pass(100);

    // Une touche effleurée, le micro pas encore ouvert : rien ne part, même s'il s'ouvre après coup.
    sounds.clear(), comings.clear();
    t.v.press(t.now, VoiceChannel::Near, VoiceMode::Speech);
    t.v.release();
    t.pass(20, false);
    expect(!t.v.mouth.open() && comings.size() == 1 && sounds.size() == 1 && sounds[0].end && sounds[0].opus.empty(), "touche effleurée : la phrase ne viendra pas");
    t.pass(1000);
    expect(sounds.size() == 1, "et rien ne suit");

    // Une autre touche avant le premier mot : une autre phrase, sous le même numéro.
    sounds.clear(), comings.clear();
    t.v.press(t.now, VoiceChannel::Near, VoiceMode::Speech);
    t.v.press(t.now, VoiceChannel::Party, VoiceMode::Speech);
    t.pass(100);
    expect(comings.size() == 2 && comings[1].channel == VoiceChannel::Party && comings[1].at == comings[0].at && sounds.size() == 5 && sounds[0].channel == VoiceChannel::Party && sounds[0].at == comings[0].at, "une autre touche avant le premier mot");
    expect(!t.relay.bad, "tout se lisait");
}

static void talking() {
    Table t;
    t.welcome();
    t.v.press(t.now, VoiceChannel::Guild, VoiceMode::Shout);
    t.pass(1000);
    t.v.release();
    t.pass(200);
    auto& s = t.relay.sounds;
    expect(s.size() == 54, "une seconde, la fin du mot, et la fin redite : " + std::to_string(s.size()));
    for (size_t i = 0; i + 1 < s.size(); ++i) {
        expect(s[i].at == uint16_t(s[0].at + i) && s[i].channel == VoiceChannel::Guild && s[i].mode == VoiceMode::Speech && !s[i].opus.empty(), "tranche " + std::to_string(i));
        expect(s[i].before.empty(), "réseau sans perte : rien ne part deux fois");
        expect(s[i].end == (i + 2 == s.size()), "une seule fin");
    }
    expect(s.back().at == s[s.size() - 2].at && s.back().end && s.back().opus == s[s.size() - 2].opus, "la fin part deux fois, sous le même compte");
    expect(t.relay.pulses.size() == 2, "en parlant, un pouls par seconde : " + std::to_string(t.relay.pulses.size()));
    const uint16_t last = s.back().at;
    s.clear();
    t.v.press(t.now, VoiceChannel::Near, VoiceMode::Shout);
    t.pass(100);
    expect(s[0].at == uint16_t(last + 1) && s[0].mode == VoiceMode::Shout, "le compte continue d'une phrase à l'autre");
    s.clear();
    t.hear(t.relay.held(VoiceHeld::Free, 20));
    t.pass(100);
    expect(!s.empty() && s[1].before == s[0].opus && s[2].before == s[1].opus, "quand des paquets se perdent, chaque tranche part deux fois");
    t.v.cut(t.now);
    s.clear();
    t.v.press(t.now, VoiceChannel::Near, VoiceMode::Speech);
    t.pass(60);
    const auto first = std::find_if(s.begin(), s.end(), [](auto& x) { return x.mode == VoiceMode::Speech; });
    expect(first != s.end() && first->before.empty(), "jamais la fin d'une phrase au début d'une autre : elle n'a pas les mêmes auditeurs");
}

static void refusals() {
    for (VoiceHeld why : {VoiceHeld::Silenced, VoiceHeld::Breath, VoiceHeld::Place, VoiceHeld::Alone, VoiceHeld::Closed}) {
        Table t;
        t.welcome();
        t.v.press(t.now, VoiceChannel::Near, VoiceMode::Speech);
        t.pass(100);
        t.hear(t.relay.held(why));
        expect(!t.v.mouth.open() && t.v.held() == why, "refusée : le micro se ferme, et l'on sait pourquoi");
        t.pass(100);
        const size_t before = t.relay.sounds.size();
        t.pass(500);
        expect(t.relay.sounds.size() == before, "plus rien ne part");
        // Un vieux refus, encore en route, ne coupe pas la phrase suivante.
        const std::string late = t.relay.held(why);
        t.v.press(t.now, VoiceChannel::Near, VoiceMode::Speech);
        t.hear(late);
        expect(t.v.mouth.open() && t.v.held() == VoiceHeld::Free, "refus arrivé avant la première tranche");
        t.pass(60);
        net::talk_down::Pulse old;
        old.t = uint16_t(t.relay.pulses.back().t - 300);
        old.held = why;
        t.hear(t.relay.say(old));
        expect(t.v.mouth.open(), "refus d'avant cette phrase");
    }
    {   // Un mot plus court que le trajet : le refus arrive micro déjà fermé, et se dit quand même.
        Table t;
        t.welcome();
        t.v.press(t.now, VoiceChannel::Near, VoiceMode::Speech);
        t.pass(40);
        t.v.release();
        t.pass(200);
        t.hear(t.relay.held(VoiceHeld::Silenced));
        expect(!t.v.mouth.open() && t.v.held() == VoiceHeld::Silenced, "refus après un mot très court");
        t.hear(t.relay.held(VoiceHeld::Free));
        expect(t.v.held() == VoiceHeld::Silenced, "il reste lisible jusqu'à la phrase suivante");
    }
    Table t;
    t.welcome();
    t.v.press(t.now, VoiceChannel::Near, VoiceMode::Speech);
    t.pass(100);
    t.hear(t.relay.held(VoiceHeld::Nowhere));
    expect(t.v.mouth.open() && t.v.held() == VoiceHeld::Nowhere, "entre deux zones, la phrase attend");
}

static void broken_mic() {
    Table t;
    t.welcome();
    t.v.press(t.now, VoiceChannel::Near, VoiceMode::Speech);
    t.pass(2900, false);
    expect(t.v.mouth.open(), "un micro met parfois du temps à s'ouvrir");
    t.pass(200, false);
    expect(!t.v.mouth.open() && t.relay.sounds.size() == 1 && t.relay.sounds[0].end && t.relay.sounds[0].opus.empty(), "aucun son : on renonce, et le relais le sait");
    t.v.press(t.now, VoiceChannel::Near, VoiceMode::Speech);
    t.pass(500);
    t.pass(300, false);
    expect(!t.v.mouth.open() && t.relay.sounds.back().end, "micro débranché en pleine phrase : elle se termine");
}

static void hearing() {
    Table t;
    t.welcome();
    auto e = opus_encoder();
    net::talk_down::Mix m;
    m.names = {name(3, "c:ana")};
    m.clips = {clip(3, 10, e->encode(t.note.take(kFrame).data()), false, 128)};
    t.hear(t.relay.say(m));
    auto who = t.v.ears.speakers(t.now);
    expect(who.size() == 1 && who[0].who == "c:ana" && who[0].talking, "la voix a un nom");
    near(who[0].force, .252, .002, "et sa force");
    t.v.listen(t.now, 0);
    t.relay.take(t.v.out);
    expect(t.relay.pulses.back().ears == 0, "n'entendre personne : le serveur le sait");
    t.hear(t.relay.say(m));
    std::vector<float> pcm(9600);
    t.v.ears.play(pcm.data(), 4800, 2);
    expect(power(pcm) == 0, "et le silence se fait ici tout de suite");
    Speaker found;
    expect(t.v.ears.receipt(t.now, "c:ana", found) && found.at_ms == 1000 && found.proof[0] == 7, "le reçu reste, pour signaler");
    expect(!t.v.ears.receipt(t.now + 121000, "c:ana", found) && !t.v.ears.receipt(t.now, "c:bob", found), "deux minutes, et pour elle seule");
    t.v.tick(t.now + 121000);
    expect(t.v.ears.speakers(t.now).empty(), "puis il est effacé");
    t.v.listen(t.now, 5);
    t.relay.take(t.v.out);
    expect(t.relay.pulses.back().ears == 5, "autour et la guilde, sans le groupe");
}

static void post() {
    const Key key = key_of(5);
    Seal relay(key, 9, Seal::RelayOfPost);
    Post p;
    std::vector<net::post_up::Spots> spots;
    std::vector<net::post_up::Walls> walls;
    std::vector<uint64_t> tokens;
    int bad = 0;
    struct Keep {
        std::vector<net::post_up::Spots>& s; std::vector<net::post_up::Walls>& w; std::vector<uint64_t>& t;
        void operator()(const net::post_up::Pulse& m) { t.push_back(m.token); }
        void operator()(const net::post_up::Spots& m) { s.push_back(m); }
        void operator()(const net::post_up::Walls& m) { w.push_back(m); }
    };
    const auto take = [&] {
        for (auto& packet : p.out) { std::string m; if (!relay.open(packet, m) || !net::post_up::decode(m, Keep{spots, walls, tokens})) ++bad; }
        p.out.clear();
    };
    uint64_t now = 5000;
    p.tell(now, {{}}, true);
    p.tick(now);
    expect(p.out.empty() && !p.due(now), "sans place, rien ne part");
    p.open(now, 9, key);
    take();
    expect(tokens.size() == 1 && p.due(now), "une place : on se présente");
    std::vector<net::VoiceSpot> people(130);
    for (size_t i = 0; i < people.size(); ++i) people[i].epoch = i + 1, people[i].x = float(i);
    p.tell(now, people, true);
    take();
    expect(spots.size() == 3 && spots[0].rows.size() == 56 && spots[2].rows.size() == 18 && spots[2].rows.back().epoch == 130 && spots[0].sees, "cent trente personnes en trois paquets");
    expect(!p.due(now + 249) && p.due(now + 250), "quatre fois par seconde");
    p.tell(now, {}, true);
    expect(p.out.empty(), "personne : pas de paquet vide");
    net::post_down::Check c;
    c.token = 5;
    p.receive(now, relay.shut(net::encode(c)));
    take();
    expect(tokens.back() == 5, "la question a sa réponse aussitôt");
    net::post_down::Look l;
    l.pairs.resize(64);
    l.pairs[0].a = 1;
    l.pairs[0].b = 2;
    for (int i = 0; i < 100; ++i) p.receive(now, relay.shut(net::encode(l)));
    expect(p.asked.size() == 4096 && p.asked[0].b == 2, "les questions s'arrêtent à une borne : " + std::to_string(p.asked.size()));
    std::vector<net::VoiceWall> counted(100);
    counted[99].walls = 3;
    p.walls(counted);
    take();
    expect(walls.size() == 2 && walls[1].rows.size() == 36 && walls[1].rows.back().walls == 3, "cent réponses en deux paquets");
    p.open(now, 9, key);
    p.tick(now + 5000);
    take();
    expect(!bad && tokens.size() == 3 && !tokens.back(), "la même place redite garde son compte, et le pouls suit");
    p.close();
    p.tick(now + 50000);
    expect(p.out.empty() && !p.is_open() && p.asked.empty(), "place perdue : plus rien");
    p.open(now + 50000, 9, key);
    take();
    expect(!bad && tokens.size() == 4, "rendue avec la même clé : aucun compte ne ressert, le relais entend");
}

int main(int argc, char** argv) {
    act("RFC 8439", rfc);
    act("mêmes paquets que la référence", [&] { same_packets(argc > 1 ? argv[1] : "tests/voice/paquets.txt"); });
    act("faux paquets", forgeries);
    act("désordre et pertes", order);
    act("codec", codec);
    act("tranche perdue", rescue);
    act("fréquences", rates);
    act("micro fermé par défaut", closed_by_default);
    act("une phrase", a_phrase);
    act("micro laissé ouvert", left_open);
    act("propreté du son", clean_sound);
    act("appeler le relais", calling);
    act("la même place, puis une autre", same_seat);
    act("place rouverte", reopened);
    act("la touche prévient", coming);
    act("parler", talking);
    act("voix refusée", refusals);
    act("micro en panne", broken_mic);
    act("entendre", hearing);
    act("place d'une zone", post);
    std::printf(failures ? "%d ÉCHECS\n" : "tout passe\n", failures);
    return failures != 0;
}
