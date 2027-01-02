#include "mouth.h"

#include <algorithm>
#include <cmath>

namespace aelyra::voice {

namespace {

constexpr size_t kTail = 3 * kFrame;             // soixante millisecondes : ce que la carte son n'avait pas encore donné
constexpr size_t kIn = 240, kOut = 480;          // cinq et dix millisecondes, pour ne pas claquer
constexpr size_t kSilence = 60 * size_t(kRate);  // une minute
constexpr float kFloor = .003f;                  // sous -50 dB, personne ne parle

}  // namespace

Mouth::Mouth(std::unique_ptr<Encoder> encoder) : encoder_(std::move(encoder)) {}

void Mouth::gain(float g) { gain_ = std::isfinite(g) ? std::clamp(g, 0.f, 4.f) : 1.f; }

// Coupe les coups et les grondements sous 90 Hz (Butterworth, second ordre), puis arrondit ce qui dépasse au lieu de le casser.
float Mouth::clean(float x) {
    constexpr float b0 = .991704f, b1 = -1.983408f, b2 = .991704f, a1 = -1.983339f, a2 = .983477f;
    if (!std::isfinite(x)) x = 0;
    const float y = b0 * x + z1_;
    z1_ = b1 * x - a1 * y + z2_;
    z2_ = b2 * x - a2 * y;
    const float v = y * gain_, size = std::fabs(v);
    return size <= .7f ? v : std::copysign(.7f + .3f * std::tanh((size - .7f) / .3f), v);
}

void Mouth::meter(const float* pcm, size_t n) {
    float sum = 0;
    for (size_t i = 0; i < n; ++i) sum += pcm[i] * pcm[i];
    const float rms = n ? std::sqrt(sum / float(n)) : 0;
    const float now = rms > .001f ? std::min(1.f, 1 + std::log10(rms) / 3) : 0;   // de -60 dB à 0
    level_ = std::max(now, level_ * .85f);                                        // monte d'un coup, redescend doucement
}

void Mouth::press(net::VoiceChannel channel, net::VoiceMode mode, bool held) {
    if (!encoder_) return;
    if (state_ != Shut && channel == channel_ && mode == mode_) {                 // la même touche, relâchée puis reprise aussitôt
        state_ = Open;
        held_ = held;
        return;
    }
    cut();
    encoder_->reset();
    channel_ = channel;
    mode_ = mode;
    held_ = held;
    first_ = true;
    fill_ = age_ = quiet_ = 0;
    z1_ = z2_ = 0;
    state_ = Open;
}

void Mouth::release() {
    if (state_ != Open) return;
    state_ = Closing;
    left_ = kTail;
}

void Mouth::cut() {
    if (state_ != Shut) flush(true);
}

void Mouth::hear(const float* pcm, size_t n) {
    for (size_t i = 0; i < n && state_ != Shut; ++i) {
        float x = clean(pcm[i]);
        if (age_ < kIn) x *= float(age_) / float(kIn);
        ++age_;
        frame_[fill_++] = x;
        quiet_ = std::fabs(x) > kFloor ? 0 : quiet_ + 1;
        if (state_ == Closing && left_) --left_;
        if (!held_ && quiet_ >= kSilence) release();
        if (fill_ == kFrame) flush(state_ == Closing && !left_);
    }
}

void Mouth::flush(bool end) {
    if (end) {
        const size_t fade = std::min(fill_, kOut);
        for (size_t i = 0; i < fade; ++i) frame_[fill_ - 1 - i] *= float(i) / float(fade);
        std::fill(frame_.begin() + std::ptrdiff_t(fill_), frame_.end(), 0.f);
    }
    meter(frame_.data(), kFrame);
    Said s;
    s.channel = channel_;
    s.mode = mode_;
    s.first = first_;
    s.end = end;
    if (fill_) s.opus = encoder_->encode(frame_.data());
    if (!(first_ && end && s.opus.empty())) out.push_back(std::move(s));          // une phrase vide n'existe pas
    first_ = false;
    fill_ = 0;
    if (end) {
        state_ = Shut;
        level_ = 0;
        frame_.fill(0);
    }
}

float Mouth::measure(const float* pcm, size_t n) {
    if (state_ == Shut) {
        std::vector<float> v(pcm, pcm + n);
        for (float& x : v) x = clean(x);
        meter(v.data(), n);
    }
    return level_;
}

}  // namespace aelyra::voice
