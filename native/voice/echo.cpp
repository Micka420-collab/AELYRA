#include "echo.h"

namespace aelyra::voice {

struct Echo::Ear {
    Echo& echo;
    uint64_t now;
    template <class M> void operator()(const M& m) { echo.on(now, m); }
};

void Echo::take(uint64_t now, std::string_view packet) {
    std::string message;
    if (seal_.open(packet, message)) net::talk_up::decode(message, Ear{*this, now});
}

void Echo::on(uint64_t, const net::talk_up::Pulse& m) {
    net::talk_down::Pulse back;
    back.t = m.t;
    soon_ = net::encode(back);      // un seul pouls à la fois : le dernier répond pour tous
}

void Echo::on(uint64_t now, const net::talk_up::Sound& m) {
    if (late_.size() > 500) return;
    net::VoiceClip clip;
    clip.gain = 255;
    clip.at = m.at;
    clip.end = m.end;
    clip.opus = m.opus;
    net::VoiceName name;
    name.who = kWho;
    name.channel = m.channel;
    name.mode = m.mode;
    name.at_ms = now;
    net::talk_down::Mix mix;
    mix.clips.push_back(std::move(clip));
    mix.names.push_back(std::move(name));
    late_.push_back({now + delay_, net::encode(mix)});
}

bool Echo::give(uint64_t now, std::string& packet) {
    if (!soon_.empty()) {
        packet = seal_.shut(soon_);
        soon_.clear();
        return true;
    }
    if (late_.empty() || late_.front().at > now) return false;
    packet = seal_.shut(late_.front().message);
    late_.pop_front();
    return true;
}

}  // namespace aelyra::voice
