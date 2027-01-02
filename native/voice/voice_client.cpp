// Un joueur sans Unreal, pour le banc d'essai de la voix.   voice_client
//
// Il tient une vraie place chez un vrai relais, avec le même code que le jeu : `Headset`, et tout ce qu'il réunit. Son micro est une voyelle de synthèse, à la hauteur
// qu'on lui donne, ou un fichier WAV. Son casque est un calcul : il dit quelles hauteurs on y entend, à quelle force, et depuis
// quand. Le réseau peut tarder et perdre, dans les deux sens.
//
// Ordres sur l'entrée, un objet JSON par ligne :
//   {"do":"open","seat":7,"key":"64 chiffres hexadécimaux","address":"127.0.0.1","port":7100}   {"do":"close"}
//   {"do":"press","channel":"near|party|guild","mode":"whisper|speech|shout","held":true}   {"do":"release"}   {"do":"cut"}
//   {"do":"listen","channels":7}   {"do":"adjust","who":"c:…","volume":1}   {"do":"aim","who":"c:…","pan":-1}
//   {"do":"voice","hertz":120,"size":0.15}   {"do":"wav","path":"voix.wav"}   {"do":"record","path":"entendu.wav"}
//   {"do":"network","delay":50,"jitter":5,"loss":0.02,"seed":1}   {"do":"seek","hertz":[120,150]}   {"do":"quit"}
// Réponses sur la sortie : « state » dix fois par seconde, « sound » quand un son commence ou finit. L'heure, en millisecondes, est
// celle de la machine : deux joueurs lancés côte à côte ont la même.
#include <arpa/inet.h>
#include <fcntl.h>
#include <netdb.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>

#include <chrono>
#include <cinttypes>
#include <cstring>
#include <sstream>

#include "../combat/json.h"
#include "headset.h"
#include "table_test.h"

namespace {

constexpr size_t kStep = 480;              // dix millisecondes de son
constexpr size_t kWindow = kRate * 2 / 5;  // de quoi séparer deux hauteurs voisines de cinq hertz

uint64_t steady() { return uint64_t(std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now().time_since_epoch()).count()); }

std::string quote(const std::string& s) {
    std::string out = "\"";
    for (char c : s) {
        if (c == '"' || c == '\\') out += '\\';
        if (uint8_t(c) >= 32) out += c;
    }
    return out + '"';
}
template <size_t N> std::string hex(const std::array<uint8_t, N>& v) {
    std::string out;
    for (uint8_t b : v) { out += "0123456789abcdef"[b >> 4]; out += "0123456789abcdef"[b & 15]; }
    return out;
}
bool unhex(const std::string& text, Key& key) {
    if (text.size() != 2 * key.size() || text.find_first_not_of("0123456789abcdef") != std::string::npos) return false;
    for (size_t i = 0; i < key.size(); ++i) key[i] = uint8_t(std::strtoul(text.substr(2 * i, 2).c_str(), nullptr, 16));
    return true;
}

const std::vector<std::string> kChannels = {"near", "party", "guild"}, kModes = {"whisper", "speech", "shout"},
                               kHeld = {"free", "silenced", "breath", "place", "nowhere", "alone", "closed"}, kLinks = {"closed", "calling", "ready"};
template <class E> bool pick(const std::vector<std::string>& names, const std::string& word, E& out) {
    const auto it = std::find(names.begin(), names.end(), word);
    if (it == names.end()) return false;
    out = E(it - names.begin());
    return true;
}

// Un WAV à une voie, seize bits, à n'importe quelle fréquence.
bool read_wav(const std::string& path, std::vector<float>& out) {
    std::ifstream file(path, std::ios::binary);
    const std::string s((std::istreambuf_iterator<char>(file)), {});
    const auto number = [&](size_t at, size_t bytes) { uint32_t v = 0; for (size_t i = bytes; i--;) v = v << 8 | uint8_t(s[at + i]); return v; };
    if (s.size() < 44 || s.compare(0, 4, "RIFF") || s.compare(8, 4, "WAVE")) return false;
    int rate = 0;
    for (size_t at = 12; at + 8 <= s.size();) {
        const size_t size = std::min<size_t>(number(at + 4, 4), s.size() - at - 8);
        if (!s.compare(at, 4, "fmt ") && size >= 16) {
            if (number(at + 8, 2) != 1 || number(at + 10, 2) != 1 || number(at + 22, 2) != 16) return false;
            rate = int(number(at + 12, 4));
        }
        if (!s.compare(at, 4, "data") && rate) {
            std::vector<float> in(size / 2);
            for (size_t i = 0; i < in.size(); ++i) in[i] = float(int16_t(number(at + 8 + 2 * i, 2))) / 32768;
            Rate change(rate, kRate);
            if (!change.ok()) return false;
            out.clear();
            change.run(in.data(), in.size(), out);
            return true;
        }
        at += 8 + size + (size & 1);
    }
    return false;
}
void write_wav(const std::string& path, const std::vector<float>& pcm, uint32_t channels) {
    std::ofstream file(path, std::ios::binary);
    const auto put = [&](uint32_t v, int bytes) { for (int i = 0; i < bytes; ++i) file.put(char(v >> (8 * i))); };
    const uint32_t size = uint32_t(pcm.size() * 2);
    file << "RIFF"; put(36 + size, 4); file << "WAVEfmt "; put(16, 4); put(1, 2); put(channels, 2); put(kRate, 4); put(kRate * 2 * channels, 4); put(2 * channels, 2); put(16, 2); file << "data"; put(size, 4);
    for (float x : pcm) put(uint32_t(int32_t(std::lround(std::clamp(x, -1.f, 1.f) * 32767))), 2);
}

// Un sens du réseau : ce qui part maintenant arrive plus tard, dans un autre ordre, ou jamais.
struct Way {
    static constexpr size_t kPlain = 30;           // la question du relais, et son pouls : plus long, un paquet porte une voix ou un nom
    std::multimap<uint64_t, std::string> flying;   // microsecondes
    double delay = 0, jitter = 0, loss = 0;
    uint64_t count = 0, voices = 0;
    void send(uint64_t now, std::string packet, Dice& dice) {
        ++count;
        voices += packet.size() > kPlain;
        if (dice.part() < loss) return;
        flying.emplace(now + uint64_t(1000 * (delay - jitter * std::log(1 - dice.part()))), std::move(packet));
    }
    bool land(uint64_t now, std::string& packet) {
        if (flying.empty() || flying.begin()->first > now) return false;
        packet = std::move(flying.begin()->second);
        flying.erase(flying.begin());
        return true;
    }
};

struct Client : Host {
    Headset set{*this, opus_encoder(), opus_decoder};
    Vowel vowel;
    std::vector<float> file, heard, seek_in;       // le micro s'il est un fichier ; tout ce que le casque a joué ; ses 400 dernières millisecondes
    size_t file_at = 0;
    std::string record;
    std::map<std::string, float> pans;             // d'où vient chaque voix : le jeu le redit sans cesse
    net::VoiceChannel channel = {};                // de la dernière touche
    std::vector<double> seek;
    Way up, down;
    Dice dice{1};
    int udp = -1;
    uint64_t clock = 0, loud_at = 0, quiet = 0, steps = 0;
    bool loud = false, mic = false, quit = false;

    ~Client() override { Client::hang_up(); }

    // -- ce que le jeu prête au casque
    void hang_up() override {
        if (udp >= 0) ::close(udp);
        udp = -1;
        up.flying.clear();
        down.flying.clear();
    }
    void microphone(bool open) override {
        mic = open;
        std::printf("{\"kind\":\"sound\",\"at\":%" PRIu64 ",\"mine\":true,\"on\":%s}\n", clock / 1000, open ? "true" : "false");
    }
    void send(std::string_view packet) override { up.send(clock, std::string(packet), dice); }
    bool receive(std::string& packet) override {
        char buf[2048];
        for (ssize_t n; udp >= 0 && (n = ::recv(udp, buf, sizeof buf, 0)) >= 0;) down.send(clock, {buf, size_t(n)}, dice);
        return down.land(clock, packet);
    }
    bool dial(const std::string& address, uint16_t port) override {
        addrinfo want = {}, *list = nullptr;
        want.ai_socktype = SOCK_DGRAM;
        if (::getaddrinfo(address.c_str(), std::to_string(port).c_str(), &want, &list)) return false;
        for (addrinfo* a = list; a && udp < 0; a = a->ai_next) {
            udp = ::socket(a->ai_family, SOCK_DGRAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
            if (udp >= 0 && ::connect(udp, a->ai_addr, a->ai_addrlen) < 0) hang_up();
        }
        ::freeaddrinfo(list);
        return udp >= 0;
    }

    // Un ordre. Faux s'il ne se comprend pas.
    bool obey(const std::string& line) {
        Json m;
        if (!JsonReader::parse(line, m)) return false;
        const std::string& what = m["do"].str();
        if (what == "open") {
            Key key;
            if (!unhex(m["key"].str(), key)) return false;
            set.open(uint32_t(m["seat"].num()), key, m["address"].str(), uint16_t(m["port"].num()));
        } else if (what == "close") set.close();
        else if (what == "press" || what == "release") {
            net::VoiceMode mode = net::VoiceMode::Speech;
            if ((m.find("channel") && !pick(kChannels, m["channel"].str(), channel)) || (m.find("mode") && !pick(kModes, m["mode"].str(), mode))) return false;
            if (what == "press") set.press(channel, mode, !m.find("held") || m["held"].truthy());
            else set.release(channel);
        } else if (what == "cut") set.cut();
        else if (what == "listen") set.listen(uint8_t(m["channels"].num(7)));
        else if (what == "adjust") set.adjust(m["who"].str(), float(m["volume"].num(1)));
        else if (what == "aim") pans[m["who"].str()] = float(m["pan"].num());
        else if (what == "voice") vowel.hertz = m["hertz"].num(120), vowel.size = m["size"].num(.15), file.clear();
        else if (what == "wav") { file_at = 0; return read_wav(m["path"].str(), file); }
        else if (what == "record") record = m["path"].str();
        else if (what == "network") {
            for (Way* w : {&up, &down}) w->delay = m["delay"].num(), w->jitter = m["jitter"].num(), w->loss = m["loss"].num();
            dice = Dice(uint64_t(m["seed"].num(1)));
        } else if (what == "seek") {
            seek.clear();
            for (auto& f : m["hertz"].items) seek.push_back(f.num());
        } else if (what == "quit") quit = true;
        else return false;
        return true;
    }

    void turn(uint64_t now) {
        clock = now;
        for (auto& [who, pan] : pans) set.aim(who, pan);
        while (!set.turn(clock / 1000)) clock = steady();
        for (std::string p; up.land(clock, p);) if (udp >= 0 && ::send(udp, p.data(), p.size(), 0) < 0) ++quiet;
    }

    // Dix millisecondes de micro et de casque.
    void step(uint64_t now) {
        const uint64_t ms = now / 1000;
        if (mic) {
            std::vector<float> pcm(kStep, 0.f);
            if (file.empty()) pcm = vowel.take(kStep);
            else for (float& x : pcm) if (file_at < file.size()) x = file[file_at++];
            set.sound(pcm.data(), kStep, 1, kRate);
        }
        float pcm[kStep * 2];
        set.play(pcm, kStep, 2);
        if (!record.empty()) heard.insert(heard.end(), pcm, pcm + kStep * 2);
        float sum = 0;
        for (size_t i = 0; i < kStep; ++i) {
            sum += pcm[2 * i] * pcm[2 * i] + pcm[2 * i + 1] * pcm[2 * i + 1];
            seek_in.push_back((pcm[2 * i] + pcm[2 * i + 1]) * .70710678f);                 // au milieu, chaque oreille en reçoit autant
        }
        if (seek_in.size() > 2 * kWindow) seek_in.erase(seek_in.begin(), seek_in.end() - kWindow);
        const bool on = std::sqrt(sum / kStep) > .002f;
        if (on) loud_at = ms;
        if (on != loud && (on || ms > loud_at + 60)) {
            loud = on;
            std::printf("{\"kind\":\"sound\",\"at\":%" PRIu64 ",\"mine\":false,\"on\":%s}\n", loud_at, on ? "true" : "false");
        }
        if (++steps % 10 == 0) tell(ms);
    }

    // La force de chaque hauteur cherchée, d'après ses harmoniques que nulle autre hauteur cherchée ne couvre.
    double force(double hertz) const {
        if (seek_in.size() < kWindow) return 0;
        const float* x = seek_in.data() + seek_in.size() - kWindow;
        double sum = 0;
        for (int k = 1; k <= 30; ++k) {
            const auto covered = [&](double other) { const double r = std::fmod(hertz * k, other); return other != hertz && std::min(r, other - r) < 8; };
            if (std::none_of(seek.begin(), seek.end(), covered)) sum += std::pow(strength(x, kWindow, hertz * k), 2) / 2;
        }
        return std::sqrt(sum);
    }

    void tell(uint64_t ms) {
        const auto v = set.view();
        const auto& h = v->health;
        std::ostringstream s;
        s << "{\"kind\":\"state\",\"at\":" << ms << ",\"link\":" << quote(kLinks[v->link]) << ",\"held\":" << quote(kHeld[size_t(v->held)]) << ",\"open\":" << (v->open ? "true" : "false")
          << ",\"trip\":" << v->trip << ",\"lost_up\":" << v->lost_up << ",\"lost_down\":" << v->lost_down << ",\"sent\":" << up.count << ",\"got\":" << down.count << ",\"voices\":" << down.voices << ",\"unsent\":" << quiet
          << ",\"power\":" << power({seek_in.end() - std::ptrdiff_t(std::min(seek_in.size(), kWindow)), seek_in.end()}) << ",\"heard\":{";
        for (size_t i = 0; i < seek.size(); ++i) s << (i ? "," : "") << '"' << seek[i] << "\":" << force(seek[i]);
        s << "},\"speakers\":[";
        bool more = false;
        for (auto& p : v->speakers) {
            s << (more ? "," : "") << "{\"who\":" << quote(p.who) << ",\"channel\":" << quote(kChannels[size_t(p.channel)]) << ",\"mode\":" << quote(kModes[size_t(p.mode)]) << ",\"talking\":" << (p.talking ? "true" : "false")
              << ",\"force\":" << p.force << ",\"level\":" << p.level << ",\"at_ms\":" << p.at_ms << ",\"proof\":\"" << hex(p.proof) << "\"}";
            more = true;
        }
        s << "],\"played\":" << h.played << ",\"rescued\":" << h.rescued << ",\"guessed\":" << h.guessed << ",\"late\":" << h.late << ",\"skipped\":" << h.skipped << ",\"stretched\":" << h.stretched << ",\"delay\":" << h.delay << "}\n";
        std::fputs(s.str().c_str(), stdout);
    }
};

}  // namespace

int main() {
    std::setvbuf(stdout, nullptr, _IOLBF, 0);
    ::fcntl(0, F_SETFL, ::fcntl(0, F_GETFL) | O_NONBLOCK);
    Client c;
    std::string orders;
    uint64_t next = steady();
    while (!c.quit) {
        pollfd fds[2] = {{0, POLLIN, 0}, {c.udp, POLLIN, 0}};
        uint64_t now = steady(), wake = next;
        for (Way* w : {&c.up, &c.down}) if (!w->flying.empty()) wake = std::min(wake, w->flying.begin()->first);
        const uint64_t wait = wake > now ? wake - now : 0;
        const timespec t = {time_t(wait / 1000000), long(wait % 1000000 * 1000)};
        ::ppoll(fds, c.udp < 0 ? 1 : 2, &t, nullptr);
        if (fds[0].revents) {
            char buf[4096];
            const ssize_t n = ::read(0, buf, sizeof buf);
            if (n == 0) break;                                       // l'essai est mort : nous aussi
            if (n > 0) orders.append(buf, size_t(n));
            for (size_t end; (end = orders.find('\n')) != std::string::npos; orders.erase(0, end + 1)) {
                const std::string line = orders.substr(0, end);
                if (!c.obey(line)) std::printf("{\"kind\":\"error\",\"text\":%s}\n", quote("ordre refusé : " + line).c_str());
            }
        }
        now = steady();
        for (int i = 0; now >= next && i < 20; ++i, next += 10000) c.step(now);
        if (now > next + 200000) next = now;                         // après un long arrêt de la machine, on ne rattrape pas
        c.turn(now);
    }
    if (!c.record.empty()) write_wav(c.record, c.heard, 2);
    return 0;
}
