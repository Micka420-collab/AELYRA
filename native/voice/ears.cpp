#include "ears.h"

#include <algorithm>
#include <cmath>
#include <cstring>

namespace aelyra::voice {

namespace {

constexpr int64_t kSlots = 64;                       // tranches gardées d'avance, au plus
constexpr int kHold = 5;                             // tranches devinées sans nouvelles, avant de se taire
constexpr float kMs = float(kRate) / 1000;           // échantillons d'une milliseconde
constexpr float kLeast = 30, kMost = 200;            // retard voulu, en millisecondes
constexpr size_t kShort = 120, kLong = 480;          // une période de la voix : de 400 à 100 Hz
constexpr float kLoudest = .2f;                      // au-delà, une voix est ramenée à ce niveau : -14 dB
constexpr uint64_t kSpeaking = 300;                  // comme le relais : sans tranche depuis ce temps, la phrase est finie

float rms(const float* x, size_t n) {
    float sum = 0;
    for (size_t i = 0; i < n; ++i) sum += x[i] * x[i];
    return std::sqrt(sum / float(n));
}
float fit(float v, float low, float high) { return std::isfinite(v) ? std::clamp(v, low, high) : low; }

// La période de cette voix, d'après ce qui se répète le mieux dans la tranche. Zéro si rien ne se répète assez.
size_t period(const float* x, float want) {
    const auto like = [&](size_t lag, size_t step) {
        float ab = 0, aa = 1e-9f, bb = 1e-9f;
        for (size_t i = 0; i < kLong; i += step) { ab += x[i] * x[i + lag]; aa += x[i] * x[i]; bb += x[i + lag] * x[i + lag]; }
        return ab / std::sqrt(aa * bb);
    };
    if (rms(x, kFrame) < .0015f) return kLong;       // un silence se coupe n'importe où
    float best = 0;
    size_t lag = 0;
    for (size_t l = kShort; l <= kLong; l += 4) if (const float v = like(l, 3); v > best) { best = v; lag = l; }
    if (!lag) return 0;
    for (size_t l = std::max(kShort, lag - 3), end = std::min(kLong, lag + 3); l <= end; ++l) if (const float v = like(l, 1); v > best) { best = v; lag = l; }
    return best >= want ? lag : 0;
}

}  // namespace

struct Ears::Track {
    struct Slice { int64_t at = -1; uint8_t gain = 0, size = 0; bool end = false; std::array<char, kMostOpus> opus = {}; };

    std::string who;
    std::unique_ptr<Decoder> decoder;
    Taste taste;
    uint64_t heard = 0;                              // dernière tranche, à notre horloge
    std::array<Slice, size_t(kSlots)> slots;
    int64_t top = 0, next = 0, over = -1;            // la plus haute reçue, la prochaine à jouer, la dernière de la phrase
    bool any = false, playing = false, start = true; // `start` : la prochaine tranche ouvre une phrase
    size_t waited = 0;                               // échantillons passés à attendre assez d'avance
    int owed = 0, calm = 0;                          // tranches devinées en attendant ; repos entre deux étirements
    double base = 0;                                 // le trajet le plus court de cette phrase
    std::array<float, 41> lateness = {};             // part des tranches par retard, de cinq en cinq millisecondes
    float missing = 0, depth = 0, chunk = 10;        // part de perdues ; avance moyenne et taille d'une lecture, en millisecondes
    float gain = 0, tame = 1, level = 0, left = 0, right = 0;
    uint8_t told = 0;                                // le volume dit par le serveur, avec la dernière tranche jouée
    std::array<float, kFrame * 4> fifo = {};
    size_t head = 0, held = 0;                       // ce qui est prêt : début et longueur

    Track() { lateness[4] = 1; }                     // sans rien savoir encore, on compte sur vingt millisecondes d'écart

    Slice* find(int64_t at) { Slice& s = slots[size_t(at % kSlots)]; return s.at == at ? &s : nullptr; }
    int64_t first() { for (int64_t at = next; at <= top; ++at) if (find(at)) return at; return -1; }
    bool stocked() { return any && first() >= 0; }
    float ahead() const { return float(any ? std::max<int64_t>(0, top - next + 1) : 0) * kSliceMs + float(held) / kMs; }

    // Le retard qu'il faut : celui des tranches lentes, une lecture d'avance, et de quoi attendre la copie d'une tranche perdue.
    float want() const {
        float sum = 0;
        size_t i = 0;
        for (; i + 1 < lateness.size() && (sum += lateness[i]) < .97f; ++i) {}
        return std::clamp(float(i + 1) * 5 + chunk + 10 + (missing > .004f ? kSliceMs : 0), kLeast, kMost);
    }

    bool take(uint64_t now, const net::VoiceClip& c);
    bool more(Health& h);
    void mix(float* pcm, size_t frames, size_t channels, Health& h);
    void stretch(float* pcm, size_t& n, Health& h);
};

// Range une tranche. Faux si elle arrive trop tard, ou en double.
bool Ears::Track::take(uint64_t now, const net::VoiceClip& c) {
    int64_t at = any ? top + int16_t(uint16_t(c.at - uint16_t(top))) : int64_t(c.at) + 65536;
    if (any && at <= top - kSlots) at += 65536;      // ce compte a fait un tour depuis sa dernière phrase
    if (!playing && !stocked()) {
        if (any && at < next) return false;          // le double d'une phrase finie ne rouvre rien
        if (c.opus.empty()) return false;            // une fin seule non plus
        next = top = at;
        over = -1;
        waited = 0;
        start = true;
        base = double(now) - double(at) * kSliceMs;
    } else if (at >= next + kSlots) {                // un trou plus long que ce que l'on garde : on repart d'ici
        next = top = at;
        over = -1;
        playing = false;
        start = true;
        waited = 0;
        owed = 0;
    } else if (!playing && at < next && !start) {
        return false;
    }
    const double trip = double(now) - double(at) * kSliceMs;
    if ((over >= 0 && at > over) || trip - base > double(kSpeaking)) {   // une autre phrase : entre deux, le compte ne suit pas le temps
        base = trip;
        over = -1;
    }
    base = std::min(base, trip);
    const double late = trip - base;
    base += late * .002;                             // les deux horloges n'avancent pas tout à fait pareil
    if (!c.opus.empty()) {
        for (float& part : lateness) part *= .995f;
        lateness[std::min(lateness.size() - 1, size_t(late / 5))] += .005f;
    }
    if (at < next) {
        if (playing) return false;
        next = at;                                   // la première de la phrase, arrivée après la deuxième
    }
    Slice& s = slots[size_t(at % kSlots)];
    if (s.at == at) return false;
    s.at = at;
    s.gain = c.gain;
    s.end = c.end;
    s.size = uint8_t(std::min(c.opus.size(), kMostOpus));
    std::memcpy(s.opus.data(), c.opus.data(), s.size);
    if (c.end) over = at;
    top = any ? std::max(top, at) : at;
    any = true;
    heard = now;
    return true;
}

// Rapproche l'avance de ce qu'il faut, en retirant ou en répétant une période de la voix.
void Ears::Track::stretch(float* pcm, size_t& n, Health& h) {
    if (calm > 0) { --calm; return; }
    const float off = depth - want();
    if (std::fabs(off) < 12) return;
    const size_t lag = period(pcm, std::fabs(off) > 60 ? .35f : .65f);
    if (!lag) return;
    calm = 3;
    ++h.stretched;
    if (off > 0) {
        for (size_t i = 0; i < lag; ++i) { const float t = float(i) / float(lag); pcm[i] = pcm[i] * (1 - t) + pcm[i + lag] * t; }
        std::memmove(pcm + lag, pcm + 2 * lag, (kFrame - 2 * lag) * sizeof(float));
        n = kFrame - lag;
        depth -= float(lag) / kMs;
    } else {
        std::memmove(pcm + 2 * lag, pcm + lag, (kFrame - lag) * sizeof(float));
        // De `lag` à `2 lag` : la période suivante, qui redevient peu à peu celle qu'on vient d'entendre.
        for (size_t i = 0; i < lag; ++i) { const float t = float(i) / float(lag); pcm[lag + i] = pcm[2 * lag + i] * (1 - t) + pcm[i] * t; }
        n = kFrame + lag;
        depth += float(lag) / kMs;
    }
}

// Vingt millisecondes de plus dans la file. Faux s'il n'y a plus rien à dire.
bool Ears::Track::more(Health& h) {
    float pcm[kFrame + kLong];
    size_t n = kFrame;
    bool real = false, end = false, fade = false;
    depth += (ahead() - depth) * (start ? 1.f : .08f);
    if (const float extra = ahead() - want(); extra > 300) {             // mieux vaut perdre un mot qu'entendre tout en retard
        const int64_t skip = int64_t(extra) / kSliceMs;
        next += skip;
        h.skipped += uint64_t(skip);
        depth -= float(skip) * kSliceMs;
    }
    Slice* s = find(next);
    if (!s && top >= next) {                                              // perdue : une plus récente est déjà là
        const int64_t gap = std::max(next, first()) - next, paid = std::min<int64_t>(gap, owed);
        next += paid;                                                     // ce qu'on a deviné en l'attendant compte déjà
        s = find(next);
    }
    if (s) {
        owed = 0;
        end = s->end;
        told = s->gain ? s->gain : told;                                  // une fin voulue par le relais ne porte pas de volume
        real = s->size && decoder->decode({s->opus.data(), s->size}, pcm);
        if (!real) { decoder->guess(pcm); fade = true; }
        ++next;
        ++h.played;
        missing *= .98f;
    } else if (top >= next) {
        owed = 0;
        const Slice* after = find(next + 1);
        if (after && after->size && decoder->rescue({after->opus.data(), after->size}, pcm)) ++h.rescued;
        else { decoder->guess(pcm); ++h.guessed; }
        ++next;
        missing = missing * .98f + .02f;
    } else {
        if (owed >= kHold) {
            playing = false;
            start = true;
            owed = 0;
            waited = 0;
            return false;
        }
        decoder->guess(pcm);
        ++h.guessed;
        fade = ++owed == kHold;                                           // la voix s'éteint au lieu de claquer
    }

    const float now = rms(pcm, kFrame);
    level = std::max(now, level * .8f);
    const float aim = std::min(1.f, kLoudest / std::max(now, 1e-6f));
    tame = aim < tame ? aim : tame + (aim - tame) * .02f;                 // se calme aussitôt, se rassure en une seconde
    if (real && !end) stretch(pcm, n, h);
    const size_t out = 480;                                               // dix millisecondes
    if (start) for (size_t i = 0; i < kShort; ++i) pcm[i] *= float(i) / float(kShort);
    if (fade) for (size_t i = 0; i < n; ++i) pcm[i] *= i < out ? 1 - float(i) / float(out) : 0.f;
    const float amp = float(told) / 255, to = amp * amp * tame * taste.volume;
    if (start) gain = to;
    start = false;
    for (size_t i = 0; i < n; ++i) {
        gain += (to - gain) * .0004f;                                     // cinquante millisecondes : on marche, le volume glisse
        fifo[(head + held + i) % fifo.size()] = pcm[i] * gain;
    }
    held += n;
    if (end) {                                                            // la phrase est dite ; une autre attend peut-être déjà
        playing = false;
        start = true;
        waited = 0;
        if (const int64_t at = first(); at >= 0) next = at;
    }
    return true;
}

void Ears::Track::mix(float* pcm, size_t frames, size_t channels, Health& h) {
    chunk = std::max(float(frames) / kMs, chunk * .99f);
    const float turn = (std::clamp(taste.pan, -1.f, 1.f) + 1) * .7853981634f, l = channels > 1 ? std::cos(turn) : 1, r = std::sin(turn);
    if (!playing && !held) {
        left = l;
        right = r;
        if (!stocked()) { level = 0; return; }
        const float ready = want();
        if (ahead() < ready && float(waited) / kMs < ready && over < next) { waited += frames; return; }
        next = first();
        decoder->reset();
        playing = true;
        depth = ahead();
    }
    const float dl = (l - left) / float(frames), dr = (r - right) / float(frames);
    for (size_t i = 0; i < frames; ++i) {
        if (!held && !(playing && more(h))) break;
        const float x = fifo[head];
        head = (head + 1) % fifo.size();
        --held;
        left += dl;
        right += dr;
        pcm[i * channels] += x * left;
        if (channels > 1) pcm[i * channels + 1] += x * right;
    }
}

Ears::Ears(Decoders make) : make_(std::move(make)) {}
Ears::~Ears() = default;

void Ears::hear(uint64_t now, const net::talk_down::Mix& mix) {
    std::lock_guard<std::mutex> lock(mutex_);
    for (auto& n : mix.names) {
        auto& track = tracks_[n.voice];
        if (track && !track->who.empty() && track->who != n.who) track.reset();   // ce numéro désigne maintenant quelqu'un d'autre
        if (!track) track = std::make_unique<Track>();
        track->who = n.who;
        if (auto it = volumes_.find(n.who); it != volumes_.end()) track->taste.volume = it->second;   // son nom est redit : sa place, elle, n'a pas changé
        Speaker& p = people_[n.who];
        p.who = n.who;
        p.channel = n.channel;
        p.mode = n.mode;
        p.at_ms = n.at_ms;
        p.proof = n.proof;
        p.heard = now;
    }
    for (auto& c : mix.clips) {
        auto& track = tracks_[c.voice];
        if (!track) track = std::make_unique<Track>();                             // son nom s'est perdu : il sera redit bientôt
        if (!track->decoder && !(track->decoder = make_())) continue;
        if (!track->take(now, c)) { ++health_.late; continue; }
        if (auto it = people_.find(track->who); it != people_.end()) {
            it->second.heard = now;
            if (c.gain) it->second.force = float(c.gain) / 255 * float(c.gain) / 255;
        }
    }
}

void Ears::tick(uint64_t now) {
    std::lock_guard<std::mutex> lock(mutex_);
    for (auto it = tracks_.begin(); it != tracks_.end();) it = now > it->second->heard + kForget ? tracks_.erase(it) : std::next(it);
    for (auto it = people_.begin(); it != people_.end();) it = now > it->second.heard + kReceipt ? people_.erase(it) : std::next(it);
}

void Ears::clear() {
    std::lock_guard<std::mutex> lock(mutex_);
    tracks_.clear();
}

void Ears::volume(float all) {
    std::lock_guard<std::mutex> lock(mutex_);
    volume_ = fit(all, 0, 2);
}
void Ears::adjust(const std::string& who, float volume) {
    std::lock_guard<std::mutex> lock(mutex_);
    const float fresh = volumes_[who] = fit(volume, 0, 2);
    for (auto& row : tracks_) if (row.second->who == who) {
        row.second->taste.volume = fresh;
        if (row.second->taste.volume <= 0) row.second->gain = 0, row.second->head = row.second->held = 0;   // muette : pas même la fin de ce mot
    }
}
void Ears::aim(const std::string& who, float pan) {
    std::lock_guard<std::mutex> lock(mutex_);
    for (auto& row : tracks_) if (row.second->who == who) row.second->taste.pan = fit(pan, -1, 1);
}

std::vector<Speaker> Ears::speakers(uint64_t now) const {
    std::lock_guard<std::mutex> lock(mutex_);
    std::vector<Speaker> out;
    for (auto& row : people_) {
        if (now > row.second.heard + kReceipt) continue;
        out.push_back(row.second);
        for (auto& t : tracks_) if (t.second->who == row.first) {
            out.back().talking = now <= t.second->heard + kSpeaking && (t.second->playing || t.second->held || t.second->stocked());
            out.back().level = std::min(1.f, t.second->level / kLoudest);
        }
    }
    return out;
}

bool Ears::receipt(uint64_t now, const std::string& who, Speaker& found) const {
    std::lock_guard<std::mutex> lock(mutex_);
    auto it = people_.find(who);
    if (it == people_.end() || now > it->second.heard + kReceipt) return false;
    found = it->second;
    return true;
}

Ears::Health Ears::health() const {
    std::lock_guard<std::mutex> lock(mutex_);
    Health h = health_;
    for (auto& row : tracks_) if (row.second->playing) h.delay = std::max(h.delay, row.second->depth);
    return h;
}

void Ears::play(float* pcm, size_t frames, size_t channels) {
    std::fill(pcm, pcm + frames * channels, 0.f);
    if (!frames || !channels) return;
    std::lock_guard<std::mutex> lock(mutex_);
    for (auto& row : tracks_) if (row.second->decoder) row.second->mix(pcm, frames, channels, health_);
    // Douze voix ensemble dépasseraient la pleine échelle : le tout baisse d'un coup, et remonte en une demi-seconde.
    float peak = 0;
    for (size_t i = 0; i < frames * channels; ++i) { pcm[i] *= volume_; peak = std::max(peak, std::fabs(pcm[i])); }
    const float safe = std::min(1.f, .95f / std::max(peak, 1e-6f)), slow = 1 - std::exp(-float(frames) / (.2f * kRate));
    const float to = safe < limit_ ? safe : limit_ + (safe - limit_) * slow, step = (to - limit_) / float(std::min<size_t>(frames, 48));
    for (size_t i = 0; i < frames; ++i) {
        if (i < 48) limit_ += step;
        for (size_t c = 0; c < channels; ++c) pcm[i * channels + c] = std::clamp(pcm[i * channels + c] * limit_, -1.f, 1.f);
    }
    limit_ = to;
}

}  // namespace aelyra::voice
