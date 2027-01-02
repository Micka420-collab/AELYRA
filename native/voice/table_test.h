// Banc commun des essais de la voix : un son que l'on reconnaît, un relais réduit à ses réponses, un réseau qui perd et qui tarde.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <functional>
#include <map>
#include <set>
#include <string>
#include <vector>

#include "opus_codec.h"
#include "post.h"
#include "voice.h"

using namespace aelyra;
using namespace aelyra::voice;

static int failures = 0;
static const char* chapter = "";
static void expect(bool ok, const std::string& what) {
    if (ok || ++failures > 40) return;
    std::printf("ECHEC %s : %s\n", chapter, what.c_str());
    std::fflush(stdout);  // l'échec se lit même si la suite s'arrête net
}
[[maybe_unused]] static void near(double got, double want, double gap, const std::string& what) {
    if (!(std::fabs(got - want) <= gap)) expect(false, what + " : " + std::to_string(got) + " au lieu de " + std::to_string(want));
}
[[maybe_unused]] static void act(const char* name, const std::function<void()>& run) {
    chapter = name;
    const int before = failures;
    run();
    std::printf("%s %s\n", failures == before ? "ok   " : "RATÉ ", name);
}

struct Dice {
    uint64_t s = 0x9E3779B97F4A7C15ull;
    explicit Dice(uint64_t seed = 1) { s ^= seed * 0xD1B54A32D192ED03ull; for (int i = 0; i < 8; ++i) next(); }
    uint64_t next() { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s; }
    size_t below(size_t n) { return n ? size_t(next() % n) : 0; }
    double part() { return double(next() >> 11) / 9007199254740992.0; }
};

constexpr double kTurn = 6.283185307179586;

// Une note, qui reprend où elle s'était arrêtée.
struct Note {
    double hertz = 440, size = .2;
    uint64_t at = 0;
    std::vector<float> take(size_t n, double rate = kRate) {
        std::vector<float> v(n);
        for (float& x : v) x = float(size * std::sin(kTurn * hertz * double(at++) / rate));
        return v;
    }
};
// Une voix de synthèse : une corde vocale qui monte et descend, trois résonances, des syllabes. Pour ce qu'une note ne montre pas.
struct Speech {
    double phase = 0, size = .2;
    uint64_t at = 0;
    std::vector<float> take(size_t n) {
        std::vector<float> v(n);
        for (float& x : v) {
            const double t = double(at++) / kRate, hertz = 130 + 25 * std::sin(kTurn * .7 * t);
            phase += hertz / kRate;
            double sum = 0;
            for (int k = 1; k <= 24; ++k) {
                const double f = hertz * k;
                double w = 0;
                for (double form : {600 + 200 * std::sin(kTurn * 1.3 * t), 1500 + 300 * std::sin(kTurn * .9 * t), 2600.0}) w += 1 / (1 + std::pow((f - form) / 120, 2));
                sum += w * std::sin(kTurn * k * phase);
            }
            const double syllable = .5 - .5 * std::cos(kTurn * 4 * t);
            x = float(size * .4 * sum * syllable);
        }
        return v;
    }
};

// Une voyelle tenue, à hauteur et à force constantes : le codec y reconnaît une voix, ce qu'il ne fait pas d'une note pure.
struct Vowel {
    double hertz = 120, size = .15;
    uint64_t at = 0;
    std::vector<float> take(size_t n) {
        double weight[31] = {}, sum = 0;
        for (int k = 1; k <= 30; ++k) {
            for (double form : {650., 1100., 2500.}) weight[k] += 1 / (1 + std::pow((hertz * k - form) / 150, 2));
            weight[k] += .03;
            sum += weight[k] * weight[k] / 2;
        }
        std::vector<float> v(n);
        for (float& x : v) {
            double s = 0;
            for (int k = 1; k <= 30; ++k) s += weight[k] * std::sin(kTurn * std::fmod(hertz * k * double(at) / kRate + .37 * k * k, 1));
            x = float(s * size / std::sqrt(sum));                                        // `size` : sa valeur efficace
            ++at;
        }
        return v;
    }
};

// Force d'une note dans un son : son amplitude, quelle que soit sa phase.
[[maybe_unused]] static double strength(const float* x, size_t n, double hertz, size_t step = 1) {
    double re = 0, im = 0, sum = 0;
    for (size_t i = 0; i < n; ++i) {
        const double a = kTurn * hertz * double(i) / kRate, w = .5 - .5 * std::cos(kTurn * (double(i) + .5) / double(n));  // fenêtre de Hann
        re += w * x[i * step] * std::cos(a);
        im += w * x[i * step] * std::sin(a);
        sum += w;
    }
    return 2 * std::hypot(re, im) / sum;
}
[[maybe_unused]] static double power(const std::vector<float>& x) { double s = 0; for (float v : x) s += double(v) * v; return std::sqrt(s / double(std::max<size_t>(1, x.size()))); }

[[maybe_unused]] static Key key_of(uint8_t first) { Key k; for (size_t i = 0; i < k.size(); ++i) k[i] = uint8_t(first + i); return k; }

// Le relais en face d'une personne : il ouvre ses paquets et dit ce qu'on lui demande de dire. Les règles, elles, sont en Rust.
struct Facing {
    Seal seal;
    std::vector<net::talk_up::Pulse> pulses;
    std::vector<net::talk_up::Sound> sounds, comings;   // les tranches, et les annonces d'une phrase qui vient
    int bad = 0;
    explicit Facing(const Key& key, uint32_t seat) : seal(key, seat, Seal::RelayOfPerson) {}
    void take(std::vector<std::string>& packets) {
        for (auto& p : packets) {
            std::string m;
            if (!seal.open(p, m) || !net::talk_up::decode(m, [this](const auto& x) { keep(x); })) ++bad;
        }
        packets.clear();
    }
    void keep(const net::talk_up::Pulse& p) { pulses.push_back(p); }
    void keep(const net::talk_up::Sound& s) { (s.opus.empty() && s.before.empty() && !s.end ? comings : sounds).push_back(s); }
    template <class M> std::string say(const M& m) { return seal.shut(net::encode(m)); }
    std::string held(net::VoiceHeld h, uint8_t lost = 0) {
        net::talk_down::Pulse p;
        p.t = pulses.empty() ? 0 : pulses.back().t;
        p.lost = lost;
        p.held = h;
        return say(p);
    }
};
[[maybe_unused]] static net::VoiceClip clip(uint8_t voice, uint16_t at, std::string opus, bool end = false, uint8_t gain = 255) {
    net::VoiceClip c;
    c.voice = voice;
    c.at = at;
    c.gain = gain;
    c.end = end;
    c.opus = std::move(opus);
    return c;
}
[[maybe_unused]] static net::VoiceName name(uint8_t voice, const std::string& who, net::VoiceChannel channel = net::VoiceChannel::Near) {
    net::VoiceName n;
    n.voice = voice;
    n.who = who;
    n.channel = channel;
    n.mode = net::VoiceMode::Speech;
    n.at_ms = 1000;
    n.proof.fill(7);
    return n;
}
