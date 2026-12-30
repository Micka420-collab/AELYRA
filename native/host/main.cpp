// Hôte de zone d'essai.   zone_host réglages.json
//
// Réglages : {"realm": 7102, "id": "z1", "keys": "keys", "design": "design/data", "port": 7201, "slots": 4,
//             "regions": [], "beasts": 300, "level": 1, "walls": []}. Les chemins partent du dossier du fichier.
// Tout reste sur la machine, la voix comprise.
#include <poll.h>
#include <signal.h>
#include <sys/random.h>
#include <sys/stat.h>

#include <algorithm>
#include <chrono>
#include <cinttypes>
#include <cstdio>

#include "../net/greeting.h"
#include "host.h"
#include "line.h"
#include "zone/tables.h"

using namespace aelyra;

namespace {

volatile sig_atomic_t stopping = 0;

uint64_t steady() { return uint64_t(std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now().time_since_epoch()).count()); }
uint64_t wall() { return uint64_t(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::system_clock::now().time_since_epoch()).count()); }

// Le générateur du système, par paquets : un appel noyau pour 512 tirages.
uint64_t dice() {
    static uint64_t pool[512];
    static size_t left = 0;
    if (!left) {
        if (::getrandom(pool, 256, 0) != 256) std::abort();
        for (size_t at = 256; at < sizeof pool; at += 256) if (::getrandom(reinterpret_cast<char*>(pool) + at, 256, 0) != 256) std::abort();
        left = 512;
    }
    return pool[--left];
}
net::Digest nonce() {
    net::Digest d;
    if (::getrandom(d.data(), d.size(), 0) != ssize_t(d.size())) std::abort();
    return d;
}

bool read_key(const std::filesystem::path& path, net::Digest& key) {
    struct stat s = {};
    if (::stat(path.c_str(), &s) || (s.st_mode & 077)) return false;  // lisible par d'autres comptes : refusée, comme le fait SSH
    const std::string text = slurp(path);
    const auto digit = [](char c) { return c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1; };
    if (text.size() < 64) return false;
    for (size_t i = 0; i < 32; ++i) {
        const int a = digit(text[2 * i]), b = digit(text[2 * i + 1]);
        if (a < 0 || b < 0) return false;
        key[i] = uint8_t(a << 4 | b);
    }
    return true;
}

std::map<std::string, host::Land> read_lands(const Json& network) {
    std::map<std::string, host::Land> out;
    for (auto& r : network["regions"].items) {
        host::Land& land = out[r["id"].str()];
        for (auto& z : r["zones"].items) land.zones.push_back(z.str());
        for (auto& d : network["doors"].items) if (d["a"].str() == r["id"].str() || d["b"].str() == r["id"].str()) land.doors.push_back(d["id"].str());
        // La main tendue : une porte par autre ville, fermée hors des croisements.
        if (r["kind"].str() == "titan")
            for (auto& o : network["regions"].items) if (o["kind"].str() == "titan" && o["id"].str() != r["id"].str()) land.doors.push_back("hand:" + o["id"].str());
    }
    return out;
}

// Le fil vers le relais vocal, là où le Royaume l'a dit. Ailleurs que sur cette machine : refusé.
struct Phone {
    int fd = -1;
    uint16_t port = 0;
    ~Phone() { close(); }
    void close() { if (fd >= 0) ::close(fd); fd = -1; port = 0; }
    bool dial(const net::VoicePost& post) {
        if (!post.seat) { close(); return true; }
        if (post.port == port) return true;
        close();
        sockaddr_in to = {};
        to.sin_family = AF_INET;
        to.sin_port = htons(post.port);
        if (::inet_pton(AF_INET, post.address.c_str(), &to.sin_addr) != 1 || ntohl(to.sin_addr.s_addr) >> 24 != 127) return false;
        fd = ::socket(AF_INET, SOCK_DGRAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
        port = post.port;
        return fd >= 0 && ::connect(fd, reinterpret_cast<sockaddr*>(&to), sizeof to) == 0;
    }
};

int fail(const std::string& why) { std::printf("%s\n", why.c_str()); return 1; }

}  // namespace

int main(int argc, char** argv) {
    if (argc != 2) return fail("usage : zone_host réglages.json");
    std::setvbuf(stdout, nullptr, _IOLBF, 0);
    const std::filesystem::path path = argv[1], home = path.parent_path();
    Json raw, network;
    if (!JsonReader::parse(slurp(path), raw)) return fail("réglages illisibles");
    const std::filesystem::path design = home / raw["design"].str();
    if (!JsonReader::parse(slurp(design / "network.json"), network)) return fail("network.json illisible");
    host::Settings s;
    s.zone = raw["id"].str();
    s.port = uint16_t(raw["port"].num());
    s.slots = uint8_t(raw["slots"].num(1));
    s.beasts = int(raw["beasts"].num(300));
    s.level = int(raw["level"].num(1));
    for (auto& r : raw["regions"].items) s.regions.push_back(r.str());
    for (auto& w : raw["walls"].items) s.walls.push_back(w.num());
    net::Digest key;
    if (!read_key(home / raw["keys"].str() / ("zone-" + s.zone + ".key"), key)) return fail("clé absente, illisible ou lisible par d’autres comptes");
    Library library;
    std::string error;
    if (!library.load(read_tables(design), error)) return fail(error);

    const int udp = ::socket(AF_INET, SOCK_DGRAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
    sockaddr_in at = {};
    at.sin_family = AF_INET;
    at.sin_port = htons(s.port);
    at.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    const int room = 4 << 20;
    ::setsockopt(udp, SOL_SOCKET, SO_RCVBUF, &room, sizeof room);
    ::setsockopt(udp, SOL_SOCKET, SO_SNDBUF, &room, sizeof room);
    if (udp < 0 || ::bind(udp, reinterpret_cast<sockaddr*>(&at), sizeof at) < 0) return fail("port déjà pris");
    struct sigaction quit = {};
    quit.sa_handler = [](int) { stopping = 1; };
    ::sigaction(SIGTERM, &quit, nullptr);
    ::sigaction(SIGINT, &quit, nullptr);

    const auto lands = read_lands(network);
    host::Host host(library, lands, s, wall(), dice);
    host::Line line;
    Phone phone;
    std::unique_ptr<net::Greeting> greeting;
    bool proven = false;
    const auto now = [] { return steady() / 1000; };
    uint64_t next = steady(), redial = 0, wait = 250, told_at = now(), out_bytes = 0, out_count = 0, dropped = 0, late = 0;
    std::vector<uint32_t> cost, minute;
    std::vector<std::string> heard;
    std::printf("{\"kind\":\"prêt\",\"zone\":\"%s\",\"port\":%u}\n", s.zone.c_str(), s.port);
    const auto totals = [&] {
        std::printf(",\"kills\":%" PRIu64 ",\"facts\":%" PRIu64 ",\"noted\":%" PRIu64 ",\"refused\":%" PRIu64 ",\"owed\":%zu,\"entered\":%" PRIu64 ",\"forged\":%" PRIu64 ",\"fights\":%" PRIu64 "}\n",
                    host.count.kills, host.count.facts, host.count.noted, host.count.refused, host.link.owed(), host.count.entered, host.count.forged, host.count.fights);
    };

    while (!stopping) {
        if (line.fd() < 0 && now() >= redial && line.dial(uint16_t(raw["realm"].num()))) {
            greeting = std::make_unique<net::Greeting>(net::Role::Zone, s.zone, key, nonce());
            proven = false;
        }
        pollfd fds[2] = {{udp, POLLIN, 0}, {line.fd(), short(line.writing() ? POLLIN | POLLOUT : POLLIN), 0}};
        const uint64_t t = steady();
        ::poll(fds, line.fd() < 0 ? 1 : 2, next > t ? int((next - t + 999) / 1000) : 0);

        if (line.fd() >= 0) {
            heard.clear();
            bool alive = line.pump(heard);
            for (auto& m : heard) {
                if (proven) { host.receive(now(), m); continue; }
                const std::string reply = greeting->hear(m);
                if (!reply.empty()) line.send(reply);
                if (greeting->state() == net::Greeting::Proven) { proven = true; host.link.connected(now()); std::printf("{\"kind\":\"relié\"}\n"); }
                if (greeting->state() == net::Greeting::Refused) alive = false;
            }
            if (!host.link.broken.empty()) return fail(host.link.broken);
            if (!phone.dial(host.link.voice())) return fail("relais vocal hors de cette machine, ou injoignable");
            if (!alive || host.link.cut) {
                line.close();
                if (proven) { host.link.disconnected(now()); wait = 250; }
                proven = false;
                redial = now() + wait * (80 + dice() % 41) / 100;
                std::printf("{\"kind\":\"lien perdu\",\"retry_ms\":%" PRIu64 "}\n", wait);
                wait = std::min<uint64_t>(4000, wait * 2);
            }
        }
        char buf[2048];
        for (int i = 0; i < 4096; ++i) {
            sockaddr_in from = {};
            socklen_t size = sizeof from;
            const ssize_t n = ::recvfrom(udp, buf, sizeof buf, 0, reinterpret_cast<sockaddr*>(&from), &size);
            if (n < 0) break;
            host.datagram(now(), uint64_t(ntohl(from.sin_addr.s_addr)) << 16 | ntohs(from.sin_port), {buf, size_t(n)});
        }
        for (ssize_t n; phone.fd >= 0 && (n = ::recv(phone.fd, buf, sizeof buf, 0)) >= 0;) host.voice.receive(now(), {buf, size_t(n)});
        if (steady() >= next) {
            next += 50000;
            if (steady() > next + 500000) { late += (steady() - next) / 50000; next = steady(); }  // après un long arrêt, on ne rattrape pas
            const uint64_t start = steady();
            uint32_t p95 = 0;
            if (cost.size() >= 100) { auto sorted = cost; std::nth_element(sorted.begin(), sorted.begin() + long(sorted.size() * 95 / 100), sorted.end()); p95 = sorted[sorted.size() * 95 / 100]; cost.erase(cost.begin(), cost.begin() + 20); }
            host.step(now(), p95);
            const uint32_t spent = uint32_t(steady() - start);
            cost.push_back(spent);
            minute.push_back(spent);
        }
        for (auto& m : host.link.out) line.send(m);
        host.link.out.clear();
        for (auto& p : host.voice.out) if (phone.fd >= 0 && ::send(phone.fd, p.data(), p.size(), 0) < 0) ++dropped;
        host.voice.out.clear();
        for (auto& d : host.out) {
            sockaddr_in to = {};
            to.sin_family = AF_INET;
            to.sin_port = htons(uint16_t(d.to));
            to.sin_addr.s_addr = htonl(uint32_t(d.to >> 16));
            const ssize_t n = ::sendto(udp, d.bytes.data(), d.bytes.size(), 0, reinterpret_cast<sockaddr*>(&to), sizeof to);
            if (n < 0) ++dropped; else { out_bytes += uint64_t(n); ++out_count; }
        }
        host.out.clear();
        if (line.fd() >= 0 && line.writing()) { heard.clear(); line.pump(heard); for (auto& m : heard) if (proven) host.receive(now(), m); }
        for (auto& e : host.errors) std::printf("{\"kind\":\"défaut\",\"text\":\"%s\"}\n", e.c_str());
        host.errors.clear();
        if (now() >= told_at + 10000 && !minute.empty()) {
            std::sort(minute.begin(), minute.end());
            const auto q = [&](double x) { return double(minute[size_t(x * double(minute.size() - 1))]) / 1000; };
            const double span = double(now() - told_at) / 1000;
            std::printf("{\"kind\":\"mesure\",\"players\":%zu,\"bodies\":%zu,\"steps\":%zu,\"p50_ms\":%.3f,\"p95_ms\":%.3f,\"p99_ms\":%.3f,\"worst_ms\":%.3f,\"late\":%" PRIu64 ",\"out_kbit_s\":%.1f,\"out_per_s\":%.0f,\"dropped\":%" PRIu64,
                        host.players(), host.bodies(), minute.size(), q(.5), q(.95), q(.99), q(1), late, double(out_bytes) * 8 / 1000 / span, double(out_count) / span, dropped);
            totals();
            minute.clear();
            told_at = now();
            out_bytes = out_count = late = 0;
        }
    }
    std::printf("{\"kind\":\"fin\",\"players\":%zu", host.players());
    totals();
    return 0;
}
