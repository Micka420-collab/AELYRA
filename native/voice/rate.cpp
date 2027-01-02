#include "rate.h"

#include <algorithm>
#include <cmath>

namespace aelyra::voice {

Rate::Rate(int from, int to) : from_(from), to_(to) {
    if (std::min(from, to) < 4000 || std::max(from, to) > 384000) return;
    const double pi = 3.14159265358979323846, cut = from > to ? .93 * to / from : .97;  // rien au-dessus de ce que porte la sortie
    table_.resize(size_t(kPhases + 1) * kTaps);
    for (int p = 0; p <= kPhases; ++p) {
        double sum = 0;
        for (int t = 0; t < kTaps; ++t) {
            const double x = t - (kTaps / 2 - 1) - double(p) / kPhases, w = x / (kTaps / 2);
            const double window = std::fabs(w) >= 1 ? 0 : .42 + .5 * std::cos(pi * w) + .08 * std::cos(2 * pi * w);
            const double v = (x == 0 ? cut : std::sin(pi * cut * x) / (pi * x)) * window;
            table_[size_t(p * kTaps + t)] = float(v);
            sum += v;
        }
        for (int t = 0; t < kTaps; ++t) table_[size_t(p * kTaps + t)] /= float(sum);  // un son constant reste constant
    }
    reset();
}

void Rate::reset() {
    past_.assign(size_t(kTaps - 1), 0.f);
    at_ = 0;
    part_ = 0;
}

void Rate::run(const float* in, size_t n, std::vector<float>& out) {
    if (!ok()) return;
    past_.insert(past_.end(), in, in + n);
    while (at_ + kTaps <= past_.size()) {
        const double phase = double(part_) * kPhases / double(to_);
        const int p = int(phase);
        const float mix = float(phase - p);
        const float *a = &table_[size_t(p * kTaps)], *b = a + kTaps, *x = &past_[at_];
        float sum = 0;
        for (int t = 0; t < kTaps; ++t) sum += x[t] * (a[t] + (b[t] - a[t]) * mix);
        out.push_back(sum);
        part_ += from_;
        at_ += size_t(part_ / to_);
        part_ %= to_;
    }
    const size_t used = std::min(at_, past_.size());
    past_.erase(past_.begin(), past_.begin() + std::ptrdiff_t(used));
    at_ -= used;
}

}  // namespace aelyra::voice
