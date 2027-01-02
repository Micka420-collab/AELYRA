#include "post.h"

#include <algorithm>

namespace aelyra::voice {

namespace {

constexpr uint64_t kPulse = 5000;
constexpr size_t kSpots = 56, kWalls = 64, kAsked = 4096;  // bornes du contrat ; questions gardées en attendant

}  // namespace

struct Post::Ear {
    Post& post;
    uint64_t now;
    void operator()(const net::post_down::Check& m) { post.pulse(now, m.token); }
    void operator()(const net::post_down::Look& m) {
        const size_t room = kAsked - std::min(kAsked, post.asked.size());  // une question oubliée revient une demi-seconde plus tard
        post.asked.insert(post.asked.end(), m.pairs.begin(), m.pairs.begin() + std::ptrdiff_t(std::min(room, m.pairs.size())));
    }
};

template <class M> void Post::send(const M& message) {
    if (!seal_) return;
    std::string packet = seal_->shut(net::encode(message));
    if (!packet.empty()) out.push_back(std::move(packet));
}

void Post::pulse(uint64_t now, uint64_t token) {
    net::post_up::Pulse m;
    m.token = token;
    pulse_at_ = now;
    send(m);
}

bool Post::open(uint64_t now, uint32_t seat, const Key& key) {
    if (seal_ && seal_->is(seat, key)) return false;     // un nouveau départ reprendrait des comptes déjà servis
    close();
    seal_.emplace(key, seat, Seal::Post);
    pulse(now, 0);
    return true;
}
void Post::close() {
    seal_.reset();
    out.clear();
    asked.clear();
    told_at_ = 0;
}

void Post::receive(uint64_t now, std::string_view packet) {
    std::string message;
    if (seal_ && seal_->open(packet, message)) net::post_down::decode(message, Ear{*this, now});
}

void Post::tell(uint64_t now, const std::vector<net::VoiceSpot>& people, bool sees) {
    told_at_ = now;
    for (size_t at = 0; at < people.size(); at += kSpots) {
        net::post_up::Spots m;
        m.sees = sees;
        m.rows.assign(people.begin() + std::ptrdiff_t(at), people.begin() + std::ptrdiff_t(std::min(people.size(), at + kSpots)));
        send(m);
    }
}

void Post::walls(const std::vector<net::VoiceWall>& counted) {
    for (size_t at = 0; at < counted.size(); at += kWalls) {
        net::post_up::Walls m;
        m.rows.assign(counted.begin() + std::ptrdiff_t(at), counted.begin() + std::ptrdiff_t(std::min(counted.size(), at + kWalls)));
        send(m);
    }
}

void Post::tick(uint64_t now) {
    if (seal_ && now >= pulse_at_ + kPulse) pulse(now, 0);
}

}  // namespace aelyra::voice
