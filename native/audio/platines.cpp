#include "platines.h"

#include <cmath>

namespace aelyra::audio {
namespace {

constexpr int64_t kEndless = int64_t(1) << 60;
constexpr int64_t kEdge = kRate / 50;        // deux centièmes : une pièce s'ouvre ou se ferme sans claquer
constexpr int64_t kLead = kRate * 3 / 100;   // une boucle part trois centièmes avant l'heure : ses attaques restent entières
constexpr int64_t kGlide = kRate / 20;       // un gain rejoint la feuille en un vingtième de seconde
constexpr int64_t kSoftly = kRate / 2;       // en retard, une pièce s'ouvre d'autant plus doucement, jusqu'à une demi-seconde
constexpr int64_t kDrift = kRate / 50;       // une boucle à plus de deux centièmes de sa place y est remise
constexpr int64_t kCross = kRate / 20;       // en un vingtième de seconde, l'ancienne place fondue dans la nouvelle
constexpr double kTooLate = 0.5;             // un signal en retard d'une demi-seconde ne veut plus rien dire

constexpr int64_t kWarm = 2048;              // après un saut, un décodeur repart ces images plus tôt, qu'on jette

constexpr double kMemory = 4;                // l'horloge est une moyenne des quatre dernières secondes
constexpr double kSlack = 0.002;             // en deçà de deux millièmes, elle ne bouge pas
constexpr double kJump = 0.25, kSure = 0.2;  // un écart d'un quart de seconde qui dure deux dixièmes est une vraie saute

int64_t least(int64_t a, int64_t b) { return a < b ? a : b; }
int64_t most(int64_t a, int64_t b) { return a > b ? a : b; }

// L'image qui s'entend à l'heure `t`. Jamais, ou n'importe quoi, tombe très loin.
int64_t frame_of(double t, double epoch) {
    const double f = std::floor((t - epoch) * kRate + 0.5);
    return f >= 1e15 ? kEndless : f > -1e15 ? int64_t(f) : -kEndless;
}

}  // namespace

void FileTape::read(float* out, int frames) {
    const int sounding = int(most(0, least(frames_ - head_, frames)));
    if (sounding > 0) {
        if (next_ != head_) {
            float lost[512];
            const int64_t warm = least(kWarm, margin_ + head_);
            decoder_.jump(margin_ + head_ - warm);
            for (int64_t left = warm; left > 0; left -= 256) decoder_.decode(lost, int(least(left, 256)));
        }
        decoder_.decode(out, sounding);
        next_ = head_ + sounding;
    }
    for (int i = 2 * sounding; i < 2 * frames; ++i) out[i] = 0;
    head_ += frames;
}

float Mixer::Gain::at(int64_t frame) const {
    const int64_t k = frame - since;
    return k >= kGlide ? to : from + (to - from) * (float(k) / float(kGlide));
}
void Mixer::Gain::aim(float target, int64_t frame) {
    if (target == to) return;
    from = at(frame);
    to = target;
    since = frame;
}

Mixer::Mixer(const std::vector<Piece>& pieces, Shelf& shelf, double latency) : pieces_(pieces), shelf_(shelf), latency_(latency) {}

// ---- Le fil du jeu ----

// L'heure du serveur à la première image. Le son avance par blocs et le jeu par images : une seule lecture se trompe de deux
// centièmes, la moyenne des dernières secondes est juste. Une vraie saute, elle, est suivie dès qu'elle est sûre.
void Mixer::watch(double now) {
    const int64_t played = rendered();
    const double seen = now - double(played) / kRate + latency_, since = now - watched_;
    watched_ = now;
    if (played == 0 || !known_) {            // le son n'a pas commencé, ou le jeu donne l'heure pour la première fois
        known_ = true;
        epoch_ = mean_ = seen;
        views_ = 0;
        astray_ = false;
        return;
    }
    if (std::fabs(seen - mean_) > kJump) {
        if (!astray_) { astray_ = true; lost_ = now; }
        if (now >= lost_ && now - lost_ < kSure) return;
        mean_ = seen;
        views_ = 0;
    }
    astray_ = false;
    if (views_ < 1000000) ++views_;
    const double share = std::fmax(1.0 / views_, std::fmin(1, since / kMemory));
    mean_ += (seen - mean_) * share;
    if (std::fabs(mean_ - epoch_) > kSlack) epoch_ = mean_;
}

void Mixer::follow(const Score& score, double now) {
    if (stopped_.load(std::memory_order_relaxed) || !std::isfinite(now)) return;
    for (Reel& r : reels_) if (r.state.load(std::memory_order_acquire) == kSpent) empty(r);
    watch(now);
    Sheet& sheet = sheets_[back_];
    for (int d = 0; d < kDecks; ++d) sheet.decks[d] = score.decks[d];
    sheet.epoch = epoch_;
    back_ = middle_.exchange(back_ | kNew, std::memory_order_acq_rel) & ~kNew;
    // La feuille d'abord, les bobines ensuite : le fil du son ne peut pas recevoir une bobine que sa feuille ignore encore.
    for (int d = 0; d < kDecks; ++d) {
        const Voice& v = score.decks[d];
        if (v.piece >= 0 && v.serial != given_[d] && v.until > now && give(v.piece, -1, d, v.serial, v.origin, v.from)) given_[d] = v.serial;
    }
    for (int i = 0; i < kShots; ++i) {
        const Shot& shot = score.shots[i];
        if (shot.piece < 0 || shot.serial == fired_[i]) continue;
        if (!(now <= shot.at + kTooLate) || give(shot.piece, shot.layer, -1, shot.serial, shot.at, shot.at)) fired_[i] = shot.serial;
    }
}

// Une bobine et ses bandes pour le fil du son. Non si une bande n'est pas prête : on redemandera au battement suivant.
bool Mixer::give(int piece, int layer, int deck, unsigned serial, double origin, double from) {
    if (piece >= int(pieces_.size()) || !shelf_.ready(piece)) return false;
    Reel* reel = nullptr;
    for (Reel& r : reels_) if (r.state.load(std::memory_order_relaxed) == kFree) { reel = &r; break; }
    if (!reel) return false;
    const Piece& p = pieces_[size_t(piece)];
    const bool shot = deck < 0;
    reel->length = 0;
    for (int l = shot ? layer : 0; l < int(p.layers.size()) && l < kLayers; ++l) {
        Tape* tape = shelf_.open(piece, l);
        if (!tape) { empty(*reel); return false; }
        reel->tapes[reel->layers++] = tape;
        reel->length = most(reel->length, tape->frames());
        if (shot) break;
    }
    reel->loops = !shot && p.bar > 0;
    if (reel->loops) reel->length = most(1, int64_t(p.length * kRate + 0.5));      // un tour, à l'image près
    reel->deck = deck;
    reel->serial = serial;
    reel->origin = origin;
    reel->from = from;
    reel->state.store(kHanded, std::memory_order_release);
    return true;
}

void Mixer::empty(Reel& reel) {
    while (reel.layers > 0) shelf_.close(reel.tapes[--reel.layers]);
    reel.state.store(kFree, std::memory_order_relaxed);
}

void Mixer::stop() {
    stopped_.store(true);
    while (rendering_.load()) {}             // au plus la fin du bloc en cours : ensuite, render() ne touche plus à rien
    for (Reel& r : reels_) empty(r);
}

// ---- Le fil du son ----

void Mixer::render(float* out, int frames) {
    for (int i = 0; i < 2 * frames; ++i) out[i] = 0;
    rendering_.store(true);                  // avant de lire stopped_, comme stop() écrit stopped_ avant de lire ceci : l'un des deux voit l'autre
    if (!stopped_.load()) {
        listen();
        for (int n; frames > 0; out += 2 * n, frames -= n) {
            n = frames < kBlock ? frames : kBlock;
            for (int i = 0; i < kReels; ++i) {
                if (!playing_[i] || play(reels_[i], out, n)) continue;
                playing_[i] = false;
                reels_[i].state.store(kSpent, std::memory_order_release);
            }
            // Un nombre insensé venu d'un fichier abîmé ne passe pas : il resterait pris dans les échos du jeu.
            for (int i = 0; i < 2 * n; ++i) out[i] = out[i] > -16 && out[i] < 16 ? out[i] : 0;
            cursor_ += n;
        }
        rendered_.store(cursor_, std::memory_order_release);
    }
    rendering_.store(false);
}

void Mixer::listen() {
    // Les bobines d'abord, la feuille ensuite, à l'envers du fil du jeu.
    bool met[kReels];
    for (int i = 0; i < kReels; ++i) met[i] = !playing_[i] && reels_[i].state.load(std::memory_order_acquire) == kHanded;
    const bool news = (middle_.load(std::memory_order_relaxed) & kNew) != 0;
    if (news) front_ = middle_.exchange(front_, std::memory_order_acq_rel) & ~kNew;
    const Sheet& sheet = sheets_[front_];
    for (int i = 0; i < kReels; ++i) {
        Reel& r = reels_[i];
        if (met[i]) {
            playing_[i] = true;
            r.begin = r.end = kEndless;
            r.left = r.shifting = false;
            for (int l = 0; l < kLayers; ++l) {
                const float gain = r.deck < 0 ? 1 : sheet.decks[r.deck].gain[l];
                r.gains[l] = {gain, gain, cursor_};
                r.heads[l] = -1;
            }
        }
        if (met[i] || (news && playing_[i])) heed(r, sheet);
    }
}

// Pose sur la ligne des images une bobine qui n'a pas commencé. En retard, elle entre à sa place ; un signal part de son début.
void Mixer::settle(Reel& r, double epoch) const {
    r.zero = frame_of(r.origin, epoch);
    r.begin = r.loops ? frame_of(r.from, epoch) - kLead : most(r.zero, frame_of(r.from, epoch));
    r.opening = r.loops ? kEdge : 0;
    const int64_t late = cursor_ - r.begin;
    if (late <= 0) return;
    r.begin = cursor_;
    if (r.deck < 0) r.zero = cursor_;
    else r.opening = most(kEdge, least(late, kSoftly));
}

// Ce que la feuille dit d'une bobine.
void Mixer::heed(Reel& r, const Sheet& sheet) {
    const bool begun = cursor_ > r.begin;
    if (!begun) settle(r, sheet.epoch);
    if (r.deck < 0) return;
    const Voice& v = sheet.decks[r.deck];
    if (v.piece < 0 || v.serial != r.serial) {
        if (r.left) return;
        r.left = true;
        r.end = begun ? least(r.end, cursor_ + kGlide) : cursor_;       // pas encore partie, elle ne part pas
        for (Gain& g : r.gains) g.aim(0, cursor_);
        return;
    }
    for (int l = 0; l < kLayers; ++l) r.gains[l].aim(v.gain[l], cursor_);
    // L'heure où elle se tait. Dite trop tard, il reste deux centièmes pour se fermer ; déjà en train de se fermer, c'est fini.
    if (r.end - cursor_ > kEdge) r.end = most(frame_of(v.until, sheet.epoch), cursor_ + kEdge);
    // La carte son n'a pas tout à fait la même seconde que le serveur : une boucle longue dérive, et se recale.
    const int64_t zero = frame_of(r.origin, sheet.epoch);
    if (!r.loops || !begun || r.shifting || r.end - cursor_ <= kCross || (zero - r.zero <= kDrift && r.zero - zero <= kDrift)) return;
    r.shifting = true;
    r.shift = cursor_;
    r.moved = zero;
}

// Joue la bobine pendant ce bloc. Non quand elle est finie.
bool Mixer::play(Reel& r, float* out, int frames) {
    const int64_t last = least(r.end, r.loops ? kEndless : r.zero + r.length), stop = least(cursor_ + frames, last);
    for (int64_t at = most(cursor_, r.begin); at < stop;) {
        if (r.shifting && at >= r.shift + kCross) { r.shifting = false; r.zero = r.moved; }
        const int64_t to = r.shifting ? least(r.shift + kCross, stop) : stop;
        float* const here = out + 2 * (at - cursor_);
        blend(r, r.zero, r.shifting ? -1 : 0, at, int(to - at), here);
        if (r.shifting) blend(r, r.moved, 1, at, int(to - at), here);
        at = to;
    }
    return cursor_ + frames < last;
}

// Ajoute la bobine à la sortie, son début posé à l'image `zero`. `cross` : pendant un recalage, la place qui s'en va (-1) ou celle qui vient (1).
void Mixer::blend(Reel& r, int64_t zero, int cross, int64_t at, int frames, float* out) {
    const bool near = cross != 0 || at < r.begin + r.opening || at + frames > r.end - kEdge;
    if (near) for (int i = 0; i < frames; ++i) {
        const int64_t f = at + i;
        const float opening = f < r.begin + r.opening ? float(f - r.begin) / float(r.opening) : 1;
        const float closing = float(least(r.end - f, kEdge)) / float(kEdge), crossed = float(f - r.shift) / float(kCross);
        edge_[i] = (closing < opening ? closing : opening) * (cross > 0 ? crossed : cross < 0 ? 1 - crossed : 1);
    }
    for (int l = 0; l < r.layers; ++l) {
        const Gain& g = r.gains[l];
        if (g.to == 0 && g.at(at) == 0) continue;      // une couche muette n'est pas décodée ; elle reprendra à sa place
        int64_t k = at - zero;
        if (r.loops) k = (k % r.length + r.length) % r.length;
        for (int done = 0; done < frames;) {
            const int n = int(least(frames - done, r.loops ? r.length - k : frames));
            if (r.heads[l] != k) r.tapes[l]->seek(k);
            r.tapes[l]->read(tape_ + 2 * done, n);
            r.heads[l] = k + n;
            done += n;
            k = r.loops ? 0 : k + n;
        }
        for (int i = 0; i < frames; ++i) level_[i] = g.at(at + i);
        if (near) for (int i = 0; i < frames; ++i) level_[i] *= edge_[i];
        for (int i = 0; i < frames; ++i) {
            out[2 * i] += tape_[2 * i] * level_[i];
            out[2 * i + 1] += tape_[2 * i + 1] * level_[i];
        }
    }
}

}  // namespace aelyra::audio
