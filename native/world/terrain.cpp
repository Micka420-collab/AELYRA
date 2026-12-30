#include "terrain.h"

namespace aelyra::world {

void route_flow(const Grid<float>& h, const std::vector<uint8_t>& sink, uint32_t wobble, Flow& out) {
    const int n = h.n;
    const size_t total = h.v.size();
    out.down.assign(total, -1);
    out.filled.assign(total, 0);
    out.order.clear();
    out.order.reserve(total);
    // File à seaux de 1/16 m : même résultat à chaque exécution, et temps linéaire au lieu d'un tas.
    constexpr double kScale = 16, kFloor = -128;
    constexpr int kBuckets = 24 * 1024;
    std::vector<int32_t> head(kBuckets, -1), tail(kBuckets, -1), next(total, -1);
    std::vector<uint8_t> state(total, 0);  // 0 inconnu, 1 en file, 2 sorti
    auto bucket = [](double z) {
        const double b = std::floor((z - kFloor) * kScale);
        return b < 0 ? 0 : (b >= kBuckets ? kBuckets - 1 : int(b));
    };
    auto push = [&](int32_t k, int b) {
        next[size_t(k)] = -1;
        if (tail[size_t(b)] < 0) head[size_t(b)] = k; else next[size_t(tail[size_t(b)])] = k;
        tail[size_t(b)] = k;
        state[size_t(k)] = 1;
    };
    for (size_t k = 0; k < total; ++k) {
        const int i = int(k % size_t(n)), j = int(k / size_t(n));
        if (sink[k] || i == 0 || j == 0 || i == n - 1 || j == n - 1) {
            out.filled[k] = h.v[k];
            push(int32_t(k), bucket(h.v[k]));
        }
    }
    for (int b = 0; b < kBuckets; ++b) {
        while (head[size_t(b)] >= 0) {
            const int32_t k = head[size_t(b)];
            head[size_t(b)] = next[size_t(k)];
            if (head[size_t(b)] < 0) tail[size_t(b)] = -1;
            state[size_t(k)] = 2;
            const int i = k % n, j = k / n;
            const bool is_sink = sink[size_t(k)] || i == 0 || j == 0 || i == n - 1 || j == n - 1;
            double best = -1;
            for (int d = 0; d < 8; ++d) {
                const int x = i + kDx[d], y = j + kDy[d];
                if (!h.in(x, y)) continue;
                const size_t m = size_t(y) * size_t(n) + size_t(x);
                if (state[m] == 2) {
                    // Aval : le voisin déjà sorti le plus pentu. Toujours antérieur, donc jamais de boucle.
                    if (!is_sink) {
                        double slope = (double(out.filled[size_t(k)]) - out.filled[m]) / kDl[d] + 1e-9;
                        if (wobble) slope *= 0.45 + 1.1 * double(hash2(k, d, wobble) >> 8) * (1.0 / 16777216.0);
                        if (slope > best) { best = slope; out.down[size_t(k)] = int32_t(m); }
                    }
                } else if (state[m] == 0) {
                    const double z = dmax(h.v[m], double(out.filled[size_t(k)]) + 0.0008 * kDl[d]);
                    out.filled[m] = float(z);
                    const int bz = bucket(z);
                    push(int32_t(m), bz < b ? b : bz);
                }
            }
            out.order.push_back(k);
        }
    }
    out.area.assign(total, float(h.cell * h.cell));
    for (size_t r = out.order.size(); r-- > 0;) {
        const int32_t k = out.order[r], d = out.down[size_t(k)];
        if (d >= 0) out.area[size_t(d)] += out.area[size_t(k)];
    }
}

void erode(Grid<float>& h, const Grid<float>& target, const Grid<float>& hard, const std::vector<uint8_t>& keep, const ErodeParams& p) {
    const size_t total = h.v.size();
    std::vector<uint8_t> sink(total);
    Flow flow;
    for (int it = 0; it < p.iterations; ++it) {
        for (size_t k = 0; k < total; ++k) sink[k] = h.v[k] <= 0;
        route_flow(h, sink, p.seed + uint32_t(it) * 131u, flow);
        for (int32_t kk : flow.order) {
            const size_t k = size_t(kk);
            const int32_t d = flow.down[k];
            if (d < 0 || h.v[k] <= 0) continue;
            if (keep[k]) { h.v[k] = target.v[k]; continue; }  // une cuvette voulue garde son seuil
            double z = dmax(h.v[k], flow.filled[k]);
            z += p.relax * (target.v[k] - z);
            const double hr = h.v[size_t(d)];
            const bool diag = (kk % h.n != d % h.n) && (kk / h.n != d / h.n);
            const double run = h.cell * (diag ? 1.41421356237309504880 : 1);
            if (z > hr) {
                const double f = p.strength * (1.25 - 0.95 * hard.v[k]) * std::sqrt(double(flow.area[k])) / run * 4;
                z = (z + f * hr) / (1 + f);
                const double talus = mix(p.talus_soft, p.talus_hard, sq(hard.v[k]));
                z = dmin(z, hr + talus * run);
            }
            h.v[k] = float(dmax(z, 0.05));
        }
    }
}

void widen_valleys(Grid<float>& h, const Flow& flow, const std::vector<uint8_t>& keep, double from_area) {
    const std::vector<float> before = h.v;
    for (int32_t kk : flow.order) {
        const size_t k = size_t(kk);
        if (flow.area[k] < from_area || before[k] <= 0.5 || keep[k]) continue;
        const double w = dmin(46, 9 + 9 * std::sqrt(flow.area[k] / from_area)), z = before[k];
        const int r = int(w / h.cell) + 1, ci = kk % h.n, cj = kk / h.n;
        for (int j = cj - r; j <= cj + r; ++j) for (int i = ci - r; i <= ci + r; ++i) {
            if (!h.in(i, j)) continue;
            const double d = hypot2(i - ci, j - cj) * h.cell;
            if (d > w) continue;
            // Le fond reste presque plat, puis rejoint le versant par un arrondi.
            const double lid = z + 0.05 * d + 1.1 * w * sq(sq(d / w)) * 0.5;
            float& q = h.at(i, j);
            if (q > lid) q = float(mix(lid, q, smooth(0.55 * w, w, d)));
        }
    }
}

Grid<float> refine(const Grid<float>& coarse, const Grid<float>& coarse_target, const Grid<float>& fine_target) {
    Grid<float> delta = coarse, out = fine_target;
    for (size_t k = 0; k < delta.v.size(); ++k) delta.v[k] -= coarse_target.v[k];
    for (int j = 0; j < out.n; ++j) for (int i = 0; i < out.n; ++i) {
        const float t = fine_target.at(i, j);
        // La mer garde son fond : l'érosion ne travaille qu'à terre.
        out.at(i, j) = t <= 0 ? t : float(dmax(0.05, t + delta.cubic(out.pos(i), out.pos(j))));
    }
    return out;
}

void StripIndex::build(std::vector<Strip> strips, double reach) {
    strips_ = std::move(strips);
    reach_ = reach;
    auto tile = [](double v) { const int t = int(std::floor(v / 16)) + kTiles / 2; return t < 0 ? 0 : (t >= kTiles ? kTiles - 1 : t); };
    auto each = [&](auto go) {
        for (size_t i = 0; i < strips_.size(); ++i) {
            const Strip& s = strips_[i];
            for (int y = tile(dmin(s.a.y, s.b.y) - reach); y <= tile(dmax(s.a.y, s.b.y) + reach); ++y)
                for (int x = tile(dmin(s.a.x, s.b.x) - reach); x <= tile(dmax(s.a.x, s.b.x) + reach); ++x) go(size_t(y) * kTiles + size_t(x), uint32_t(i));
        }
    };
    start_.assign(size_t(kTiles) * kTiles + 1, 0);
    each([&](size_t c, uint32_t) { ++start_[c + 1]; });
    for (size_t c = 1; c < start_.size(); ++c) start_[c] += start_[c - 1];
    ids_.assign(start_.back(), 0);
    std::vector<uint32_t> at(start_.begin(), start_.end() - 1);
    each([&](size_t c, uint32_t i) { ids_[at[c]++] = i; });
}

bool StripIndex::nearest(double x, double y, double& d, double& z, double& w) const {
    if (strips_.empty()) return false;
    const int tx = int(std::floor(x / 16)) + kTiles / 2, ty = int(std::floor(y / 16)) + kTiles / 2;
    if (tx < 0 || ty < 0 || tx >= kTiles || ty >= kTiles) return false;
    const size_t c = size_t(ty) * kTiles + size_t(tx);
    double best = reach_;
    bool found = false;
    for (uint32_t k = start_[c]; k < start_[c + 1]; ++k) {
        const Strip& s = strips_[ids_[k]];
        double t;
        const double q = seg_dist({x, y}, {s.a.x, s.a.y}, {s.b.x, s.b.y}, &t);
        if (q < best) { best = q; z = mix(s.a.z, s.b.z, t); w = mix(s.wa, s.wb, t); found = true; }
    }
    d = best;
    return found;
}

}  // namespace aelyra::world
