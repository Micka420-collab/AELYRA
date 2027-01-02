#include "seal.h"

#include <algorithm>

#include "monocypher.h"

namespace aelyra::voice {

namespace {

namespace mono = MONOCYPHER_CPP_NAMESPACE;

constexpr size_t kTag = 16;
constexpr bool up(uint8_t kind) { return kind & 1; }                       // 1 et 3 vont vers le relais, et portent la place
constexpr size_t head(uint8_t kind) { return up(kind) ? 9 : 5; }

void write(std::string& to, uint32_t v) { for (int i = 0; i < 4; ++i) to += char(uint8_t(v >> (8 * i))); }
uint32_t read(std::string_view from, size_t at) {
    uint32_t v = 0;
    for (size_t i = 0; i < 4; ++i) v |= uint32_t(uint8_t(from[at + i])) << (8 * i);
    return v;
}
const uint8_t* raw(std::string_view s) { return reinterpret_cast<const uint8_t*>(s.data()); }
uint8_t* raw(std::string& s) { return reinterpret_cast<uint8_t*>(&s[0]); }

// Le chiffre d'un seul paquet. Il s'efface en sortant.
struct Cipher {
    mono::crypto_aead_ctx ctx;
    Cipher(const Key& key, uint8_t kind, uint32_t count) {
        uint8_t nonce[12] = {kind};
        for (int i = 0; i < 4; ++i) nonce[8 + i] = uint8_t(count >> (8 * i));
        mono::crypto_aead_init_ietf(&ctx, key.data(), nonce);
    }
    ~Cipher() { mono::crypto_wipe(&ctx, sizeof ctx); }
    Cipher(const Cipher&) = delete;
    Cipher& operator=(const Cipher&) = delete;
};

constexpr uint8_t kSays[] = {1, 3, 2, 4}, kHears[] = {2, 4, 1, 3};

}  // namespace

Seal::Seal(const Key& key, uint32_t seat, Side side, uint32_t start, uint32_t most) : key_(key), seat_(seat), sent_(start), left_(most), says_(kSays[side]), hears_(kHears[side]) {}
Seal::~Seal() { mono::crypto_wipe(key_.data(), key_.size()); }

std::string Seal::shut(std::string_view message) {
    const size_t start = head(says_);
    if (message.empty() || start + message.size() + kTag > kMost || !left_) return {};
    --left_;
    ++sent_;
    std::string packet;
    packet.reserve(start + message.size() + kTag);
    packet += char(says_);
    if (up(says_)) write(packet, seat_);
    write(packet, sent_);
    packet.resize(start + message.size() + kTag);
    uint8_t* const p = raw(packet);
    Cipher cipher(key_, says_, sent_);
    mono::crypto_aead_write(&cipher.ctx, p + start, p + start + message.size(), p, start, raw(message), message.size());
    return packet;
}

bool Seal::open(std::string_view packet, std::string& message) {
    const size_t start = head(hears_);
    message.clear();
    if (packet.size() <= start + kTag || packet.size() > kMost || uint8_t(packet[0]) != hears_) return false;
    if (up(hears_) && read(packet, 1) != seat_) return false;
    const uint32_t count = read(packet, start - 4);
    if (known(count)) return false;
    const size_t size = packet.size() - start - kTag;
    message.resize(size);
    Cipher cipher(key_, hears_, count);
    if (mono::crypto_aead_read(&cipher.ctx, raw(message), raw(packet) + start + size, raw(packet), start, raw(packet) + start, size)) {
        message.clear();
        return false;
    }
    if (seen_.none()) base_ = count - 1;                                   // les pertes se comptent à partir du premier arrivé
    if (newer(count)) {
        seen_ <<= std::min<size_t>(count - top_, seen_.size());
        top_ = count;
    }
    seen_.set(top_ - count);
    ++got_;
    return true;
}

float Seal::lost() {
    const uint32_t due = top_ - base_;
    if (due >= 8) {
        const float now = 1 - std::min(1.f, float(got_) / float(due));     // un paquet en retard compte dans la mesure suivante
        lost_ = lost_ < 0 ? now : (lost_ + now) / 2;
        base_ = top_;
        got_ = 0;
    }
    return std::max(0.f, lost_);
}

}  // namespace aelyra::voice
