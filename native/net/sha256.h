// SHA-256 et HMAC (FIPS 180-4, RFC 2104) : de quoi prouver une clé sans dépendre d'une bibliothèque. C++17, sans exception.
#pragma once
#include <array>
#include <cstdint>
#include <cstring>
#include <initializer_list>
#include <string_view>

namespace aelyra::net {

using Digest = std::array<uint8_t, 32>;

// Compare sans s'arrêter à la première différence : le temps de réponse ne dit rien d'un secret.
template <size_t N> bool same(const std::array<uint8_t, N>& a, const std::array<uint8_t, N>& b) {
    uint8_t diff = 0;
    for (size_t i = 0; i < N; ++i) diff = uint8_t(diff | (a[i] ^ b[i]));
    return diff == 0;
}

class Sha256 {
public:
    void add(std::string_view data) {
        size_ += data.size();
        while (!data.empty()) {
            const size_t n = data.size() < 64 - held_ ? data.size() : 64 - held_;
            std::memcpy(block_ + held_, data.data(), n);
            held_ += n;
            data.remove_prefix(n);
            if (held_ == 64) turn();
        }
    }
    Digest end() {
        const uint64_t bits = size_ * 8;
        block_[held_++] = 0x80;
        if (held_ > 56) { std::memset(block_ + held_, 0, 64 - held_); turn(); }
        std::memset(block_ + held_, 0, 56 - held_);
        for (size_t i = 0; i < 8; ++i) block_[56 + i] = uint8_t(bits >> (56 - 8 * i));
        turn();
        Digest out;
        for (size_t i = 0; i < 32; ++i) out[i] = uint8_t(h_[i / 4] >> (24 - 8 * (i % 4)));
        return out;
    }

private:
    uint32_t h_[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
    uint8_t block_[64] = {};
    size_t held_ = 0;
    uint64_t size_ = 0;

    static uint32_t spin(uint32_t x, unsigned n) { return (x >> n) | (x << (32 - n)); }
    void turn() {
        static constexpr uint32_t k[64] = {
            0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74,
            0x80deb1fe, 0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d,
            0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e,
            0x92722c85, 0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5,
            0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
        uint32_t w[64], v[8];
        for (size_t i = 0; i < 16; ++i) w[i] = uint32_t(block_[4 * i]) << 24 | uint32_t(block_[4 * i + 1]) << 16 | uint32_t(block_[4 * i + 2]) << 8 | block_[4 * i + 3];
        for (size_t i = 16; i < 64; ++i) {
            const uint32_t a = w[i - 15], b = w[i - 2];
            w[i] = w[i - 16] + (spin(a, 7) ^ spin(a, 18) ^ (a >> 3)) + w[i - 7] + (spin(b, 17) ^ spin(b, 19) ^ (b >> 10));
        }
        std::memcpy(v, h_, sizeof v);
        for (size_t i = 0; i < 64; ++i) {
            const uint32_t a = v[0], e = v[4];
            const uint32_t up = v[7] + (spin(e, 6) ^ spin(e, 11) ^ spin(e, 25)) + ((e & v[5]) ^ (~e & v[6])) + k[i] + w[i];
            const uint32_t down = (spin(a, 2) ^ spin(a, 13) ^ spin(a, 22)) + ((a & v[1]) ^ (a & v[2]) ^ (v[1] & v[2]));
            for (size_t j = 7; j; --j) v[j] = v[j - 1];
            v[4] += up;
            v[0] = up + down;
        }
        for (size_t i = 0; i < 8; ++i) h_[i] += v[i];
        held_ = 0;
    }
};

// Signature des morceaux mis bout à bout.
inline Digest hmac(const Digest& key, std::initializer_list<std::string_view> parts) {
    char pad[64];
    const auto wrap = [&](uint8_t mask) {
        for (size_t i = 0; i < 64; ++i) pad[i] = char(uint8_t((i < key.size() ? key[i] : 0) ^ mask));
        return std::string_view(pad, 64);
    };
    Sha256 in, out;
    in.add(wrap(0x36));
    for (auto& p : parts) in.add(p);
    const Digest inner = in.end();
    out.add(wrap(0x5c));
    out.add({reinterpret_cast<const char*>(inner.data()), inner.size()});
    return out.end();
}

template <size_t N> std::string_view view(const std::array<uint8_t, N>& a) { return {reinterpret_cast<const char*>(a.data()), N}; }

}  // namespace aelyra::net
