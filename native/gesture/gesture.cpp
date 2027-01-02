#include "gesture/gesture.h"

#include <algorithm>

#include "combat/combat.h"
#include "combat/json.h"

namespace aelyra {
namespace gesture {
namespace {

using body::angle;
using body::around;
using body::clamp;
using body::cross;
using body::dot;
using body::kPi;
using body::kRad;
using body::kUp;
using body::length;
using body::unit;

constexpr double kTall = 1.86;              // les fiches sont écrites pour un corps de cette taille
constexpr double kPalm = .068;              // du poignet au creux de la main
constexpr Vec kFront{1, 0, 0}, kSide{0, 1, 0};

struct Row { const char* name; int size; int turn; double rest[5]; };  // `turn` : rang de l'angle qui suit un tour complet du corps, -1 sans
const Row kRows[kVoices] = {
    {"bassin", 3, -1, {0, 0, .97}}, {"tour", 3, 0, {}}, {"buste", 3, -1, {}}, {"tete", 3, 0, {}},
    {"main", 3, 0, {60, -60, .5}}, {"arme", 2, 0, {90, -30}}, {"gauche", 3, 0, {-60, -60, .5}}, {"prise", 1, -1, {}}, {"ecart", 1, -1, {1}}, {"glisse", 1, -1, {}},
    {"coude_d", 2, 0, {150, -55}}, {"coude_g", 2, 0, {-150, -55}},
    {"pied_d", 5, 3, {0, .11, 0, 8, 0}}, {"pied_g", 5, 3, {0, -.11, 0, -8, 0}}, {"racine", 4, -1, {}}, {"bascule", 2, -1, {}},
};
const struct { const char* name; Joint parent; } kBones[kJoints] = {
    {"pelvis", PelvisJ}, {"spine_01", PelvisJ}, {"spine_02", Spine1}, {"spine_03", Spine2}, {"neck_01", Spine3}, {"head", Neck},
    {"clavicle_r", Spine3}, {"upperarm_r", ClavicleR}, {"lowerarm_r", UpperArmR}, {"hand_r", LowerArmR}, {"thigh_r", PelvisJ}, {"calf_r", ThighR}, {"foot_r", CalfR}, {"ball_r", FootJR},
    {"clavicle_l", Spine3}, {"upperarm_l", ClavicleL}, {"lowerarm_l", UpperArmL}, {"hand_l", LowerArmL}, {"thigh_l", PelvisJ}, {"calf_l", ThighL}, {"foot_l", CalfL}, {"ball_l", FootJL},
};

Vec toward(double side, double up) { const double a = side * kRad, e = up * kRad; return {std::cos(e) * std::cos(a), std::cos(e) * std::sin(a), std::sin(e)}; }
Quat yaw(double d) { return around(kUp, d * kRad); }
Quat pitch(double d) { return around(kSide, d * kRad); }   // vers l'avant
Quat roll(double d) { return around(kFront, -d * kRad); }  // vers la droite
Quat turned(const std::array<double, 5>& v) { return yaw(v[0]) * pitch(v[1]) * roll(v[2]); }

// La rotation dont les axes X et Y sont `x`, et `y` redressé à son équerre.
Quat frame(const Vec& x, const Vec& y) {
    const Vec b = unit(y - x * dot(x, y), body::beside(x)), c = cross(x, b);
    const double t = x.x + b.y + c.z;
    Quat q;
    if (t > 0) { const double s = 2 * std::sqrt(t + 1); q = {(b.z - c.y) / s, (c.x - x.z) / s, (x.y - b.x) / s, s / 4}; }
    else if (x.x >= b.y && x.x >= c.z) { const double s = 2 * std::sqrt(1 + x.x - b.y - c.z); q = {s / 4, (b.x + x.y) / s, (c.x + x.z) / s, (b.z - c.y) / s}; }
    else if (b.y >= c.z) { const double s = 2 * std::sqrt(1 + b.y - x.x - c.z); q = {(b.x + x.y) / s, s / 4, (c.y + b.z) / s, (c.x - x.z) / s}; }
    else { const double s = 2 * std::sqrt(1 + c.z - x.x - b.y); q = {(c.x + x.z) / s, (c.y + b.z) / s, s / 4, (x.y - b.x) / s}; }
    return q;
}

Quat part(const Quat& q, double k) {        // la fraction k d'une rotation, au plus court
    const Vec axis{q.x, q.y, q.z};
    const double s = length(axis);
    if (s < 1e-9) return {};
    return around(axis * ((q.w < 0 ? -1 : 1) / s), 2 * std::atan2(s, std::fabs(q.w)) * k);
}

struct Limb { Quat upper, lower; Vec middle, end; double missing; };
Limb bend(const Vec& a, const Vec& b, const Vec& c, const Vec& from, const Vec& goal, const Vec& pole, const Vec& fold) {
    const Vec o1 = b - a, o2 = c - b, chord = goal - from;
    const double l1 = length(o1), l2 = length(o2), far = length(chord);
    const Vec d = unit(chord, -kUp);
    const double span = clamp(far, std::fabs(l1 - l2) * 1.02 + .02, (l1 + l2) * .9985);
    const Vec side = unit(pole - d * dot(pole, d), body::beside(d));
    const double k = clamp((l1 * l1 + span * span - l2 * l2) / (2 * l1 * span), -1, 1);
    const Vec middle = from + d * (l1 * k) + side * (l1 * std::sqrt(1 - k * k)), end = from + d * span;
    const Vec hinge = cross(d, -side), hinge0 = cross(unit(o1, kUp), fold);
    return {frame(unit(middle - from, d), hinge) * -frame(unit(o1, kUp), hinge0), frame(unit(end - middle, d), hinge) * -frame(unit(o2, kUp), hinge0), middle, end, std::max(far - (l1 + l2), 0.)};
}

// Main qui tient l'arme : le poing suit l'avant-bras, le manche peut pencher de trente degrés dans la paume.
Quat hold(const Vec& open, const Vec& blade, const Vec& forearm) {
    const double k = dot(blade, forearm);
    Vec f = forearm - blade * k;
    if (length(f) <= .15) f += cross(blade, kSide) * .3;
    f = unit(unit(f, body::beside(blade)) + blade * clamp(k, -.5, .5), forearm);
    return frame(f, blade) * -frame(open, kFront);
}

bool same(const std::string& a, const char* b) { return a == b; }

// Tranchant d'une arme à un seul fil : il se tourne d'avance vers le coup qui vient et ne frappe jamais du dos.
// Les autres suivent la coupe, sans jamais se retourner d'un coup. Un arc regarde là où le bras le pointe.
void hone(const Arm& arm, const std::vector<Vec>& blade, const std::vector<Vec>& speed, const std::vector<Vec>& forearm, std::vector<Vec>& out) {
    const int n = int(blade.size());
    out.resize(size_t(n));
    Vec front = cross(blade[0], kSide);
    if (arm.single) front = cross(kSide, blade[0]);
    std::vector<double> force(blade.size());
    for (int i = 0; i < n; ++i) {
        const Vec v = speed[size_t(i)] - blade[size_t(i)] * dot(speed[size_t(i)], blade[size_t(i)]);
        const double f = std::max(length(v) - 12, 0.);  // ni l'armé ni le retour ne font rouler le manche
        force[size_t(i)] = f * f;
    }
    // Le calcul d'origine tourne à 120 images par seconde ; les constantes sont ramenées à la nôtre.
    const double pace = 120. / kRate;
    for (int i = 0; i < n; ++i) {
        const Vec& l = blade[size_t(i)];
        if (arm.left) { out[size_t(i)] = unit(forearm[size_t(i)] - l * dot(forearm[size_t(i)], l), kFront); continue; }
        if (!arm.single) {
            Vec v = speed[size_t(i)] - l * dot(speed[size_t(i)], l);
            const double s = length(v);
            if (dot(v, front) < 0) v = -v;
            const double w = std::min(s / 9, 1.), keep = std::pow(1 - w * w * .5, pace);
            const Vec f = unit(front - l * dot(front, l), body::beside(l)) * keep + unit(v, {}) * (1 - keep);
            front = unit(f - l * dot(f, l), front);
            out[size_t(i)] = front;
            continue;
        }
        front = unit(front - l * dot(front, l), body::beside(l));
        const int first = std::max(i - int(3 / pace), 0), last = std::min(i + int(22 / pace), n);
        Vec goal;
        for (int k = first; k < last; ++k) {
            const Vec& b = blade[size_t(k)];
            const Vec v = speed[size_t(k)] - b * dot(speed[size_t(k)], b);
            const double w = force[size_t(k)] * (1 - .7 * (k - first) / std::max(last - first - 1, 1));
            goal += (v - (b + l) * (dot(v, l) / (1.0001 + dot(b, l)))) * w;  // ramené au manche d'à présent
        }
        goal = goal - l * dot(goal, l);
        if (length(goal) > 1) {
            const double a = std::atan2(dot(cross(front, goal), l), dot(front, goal));
            const double step = clamp(a * (1 - std::pow(.65, pace)), -11 * kRad * pace, 11 * kRad * pace);
            front = unit(front * std::cos(step) + cross(l, front) * std::sin(step), front);
        }
        out[size_t(i)] = front;
    }
}

bool numbers(const Json& j, int size, double* out) {
    if (size == 1 && j.kind == Json::Number && std::isfinite(j.number)) { out[0] = j.number; return true; }
    if (j.kind != Json::Array || int(j.items.size()) != size) return false;
    for (int i = 0; i < size; ++i) {
        const Json& v = j.items[size_t(i)];
        if (v.kind != Json::Number || !(std::fabs(v.number) <= 1e4)) return false;
        out[i] = v.number;
    }
    return true;
}

bool spans(const Json& j, std::map<std::string, std::pair<double, double>>& out) {
    for (auto& f : j.fields) {
        double v[2];
        if (f.second.kind == Json::Array && f.second.items.size() != 2) { if (f.second.items.empty() || !numbers(f.second.items[0], 1, v)) return false; v[1] = v[0]; }
        else if (f.second.kind == Json::Number) v[0] = v[1] = f.second.number;
        else if (!numbers(f.second, 2, v)) return false;
        out[f.first] = {v[0], v[1]};
    }
    return true;
}

}  // namespace

Pose rest() {
    Pose p{};
    for (int i = 0; i < kVoices; ++i) for (int k = 0; k < 5; ++k) p[size_t(i)][size_t(k)] = kRows[i].rest[k];
    return p;
}
const char* name(Joint j) { return kBones[j].name; }
Joint parent(Joint j) { return kBones[j].parent; }

Build::Build(const Vec (&joints)[kJoints]) {
    for (int i = 0; i < kJoints; ++i) at[i] = joints[i];
    scale = (at[Head].z + .23) / kTall;
}

Placed place(const Build& build, const Pose& p, const Arm& arm, bool root) {
    Placed out;
    const double e = build.scale;
    const auto& j = build.at;
    auto& r = out.turn;
    auto& x = out.at;
    const auto sit = [&](Joint n, Joint on) { x[n] = x[on] + r[on] * (j[n] - j[on]); };

    const Vec pelvis = Vec{p[Pelvis][0], p[Pelvis][1], p[Pelvis][2]} * e;
    x[PelvisJ] = pelvis;
    r[PelvisJ] = turned(p[Hips]);
    const Quat trunk = turned(p[Chest]);
    const struct { Joint n, on; double k; } spine[3] = {{Spine1, PelvisJ, .28}, {Spine2, Spine1, .62}, {Spine3, Spine2, 1}};
    for (const auto& s : spine) { sit(s.n, s.on); r[s.n] = r[PelvisJ] * part(trunk, s.k); }
    const Quat chest = r[Spine3], gaze = turned(p[Gaze]);
    sit(Neck, Spine3);
    r[Neck] = chest * part(-chest * gaze, .45);
    sit(Head, Neck);
    r[Head] = gaze;

    const Vec pivot = x[Spine3] + chest * (Vec{0, 0, 1.44 * e} - j[Spine3]);
    const Vec blade = toward(p[Weapon][0], p[Weapon][1]);
    Vec grip = pivot + toward(p[Hand][0], p[Hand][1]) * (p[Hand][2] * e), loose = pivot + toward(p[Free][0], p[Free][1]) * (p[Free][2] * e);
    if (arm.left) std::swap(grip, loose);   // l'arc : la main gauche tient, la droite tire la corde
    const double both = clamp(p[Grip][0], 0, 1);
    loose = loose * (1 - both) + (grip - blade * (arm.apart * p[Apart][0] * e)) * both;
    for (int pass = 0; pass < 2; ++pass) {
        const bool holds = pass == 0, left = holds == arm.left;
        const Joint shoulder = left ? ClavicleL : ClavicleR, upper = Joint(shoulder + 1), lower = Joint(shoulder + 2), hand = Joint(shoulder + 3);
        const Vec goal = holds ? grip : loose, pole = toward(p[left ? ElbowL : ElbowR][0], p[left ? ElbowL : ElbowR][1]);
        const double s = left ? -1 : 1;
        sit(shoulder, Spine3);
        const Vec local = -chest * (goal - x[shoulder]);
        const double far = length(goal - x[shoulder]), high = local.z / (far + 1e-6), ahead = local.x / (far + 1e-6), reach = clamp((far / e - .45) / .3, 0, 1);
        r[shoulder] = chest * yaw(-s * (ahead * 24 * reach + 4)) * roll(-s * clamp(high * 30 * reach + 6, -6, 32));
        sit(upper, shoulder);
        Vec forearm = unit(goal - x[upper], kFront);
        Limb limb{};
        Quat wrist;
        const Vec palm = build.palm[left] * (kPalm * e);
        for (int i = 0; i < 4; ++i) {       // la place du poignet dépend de l'avant-bras, qui dépend du poignet
            wrist = hold(build.palm[left], blade, forearm);
            if (!holds && both < 1) {
                const Vec b = unit(j[hand] - j[lower], -kUp);
                const Quat free = frame(forearm, cross(forearm, chest * kFront)) * -frame(b, cross(b, kFront));
                wrist = free * part(-free * wrist, both);
            }
            limb = bend(j[upper], j[lower], j[hand], x[upper], goal - wrist * palm, pole, kFront);
            forearm = unit(limb.end - limb.middle, forearm);
        }
        r[upper] = limb.upper; r[lower] = limb.lower; r[hand] = wrist;
        x[lower] = limb.middle; x[hand] = limb.end;
        out.missing = std::max(out.missing, limb.missing);
        if (holds) { out.grip = limb.end + wrist * palm; out.forearm = forearm; }
    }
    for (int side = 0; side < 2; ++side) {
        const Joint thigh = side ? ThighL : ThighR, calf = Joint(thigh + 1), foot = Joint(thigh + 2), ball = Joint(thigh + 3);
        const auto& f = p[side ? FootL : FootR];
        const Quat way = yaw(f[3]), sole = way * pitch(f[4]);
        sit(thigh, PelvisJ);
        const Vec toe = Vec{f[0], f[1], f[2]} * e + Vec{0, 0, j[ball].z}, goal = toe + sole * (j[foot] - j[ball]);
        const Limb leg = bend(j[thigh], j[calf], j[foot], x[thigh], goal, way * kFront * .75 + r[PelvisJ] * kFront * .5 + Vec{0, 0, .25}, -kFront);
        r[thigh] = leg.upper; r[calf] = leg.lower; r[foot] = sole;
        x[calf] = leg.middle; x[foot] = leg.end;
        sit(ball, foot);
        r[ball] = f[4] > 0 ? way : sole;
        out.missing = std::max(out.missing, leg.missing);
    }
    out.grip += blade * (p[Slide][0] * e);

    // Le corps entier : roulade autour du bassin, puis place du geste.
    const Quat tumble = pitch(p[Roll][0]) * roll(p[Roll][1]), whole = root ? yaw(p[Root][3]) : Quat{};
    const Vec moved = root ? Vec{p[Root][0], p[Root][1], p[Root][2]} * e : Vec{0, 0, p[Root][2] * e};
    const Vec shift = moved + whole * (pelvis - tumble * pelvis);
    const Quat all = whole * tumble;
    for (int i = 0; i < kJoints; ++i) { r[i] = all * r[i]; x[i] = all * x[i] + shift; }
    out.grip = all * out.grip + shift;
    out.blade = all * blade;
    out.forearm = all * out.forearm;
    return out;
}

void smooth(Track& k) {
    for (Key& key : k) for (double& s : key.slope) s = 0;
    for (size_t i = 1; i + 1 < k.size(); ++i) {
        if (k[i].hold) continue;
        const double before = k[i].t - k[i - 1].t, after = k[i + 1].t - k[i].t;
        for (int c = 0; c < 5; ++c) {
            const double a = (k[i].v[c] - k[i - 1].v[c]) / before, b = (k[i + 1].v[c] - k[i].v[c]) / after;
            if (a * b > 0) k[i].slope[c] = 3 * (before + after) / ((2 * after + before) / a + (after + 2 * before) / b);
        }
    }
}

void read(const Track& k, double t, double (&out)[5]) {
    if (k.empty()) return;
    size_t i = 0;
    while (i + 1 < k.size() && k[i + 1].t <= t) ++i;
    const bool still = t <= k[0].t || i + 1 >= k.size();
    const double h = still ? 1 : k[i + 1].t - k[i].t, s = still ? 0 : (t - k[i].t) / h, s2 = s * s, s3 = s2 * s;
    for (int c = 0; c < 5; ++c)
        out[c] = still ? k[i].v[c] : (2 * s3 - 3 * s2 + 1) * k[i].v[c] + (s3 - 2 * s2 + s) * h * k[i].slope[c] + (3 * s2 - 2 * s3) * k[i + 1].v[c] + (s3 - s2) * h * k[i + 1].slope[c];
}

bool Book::load(const std::map<std::string, std::string>& files, std::string& error) {
    Book next;
    const auto fail = [&](const std::string& where, const std::string& why) { error = where + " : " + why; return false; };
    Json sheet;
    const auto skeleton = files.find("squelette");
    if (skeleton == files.end() || !JsonReader::parse(skeleton->second, sheet)) return fail("squelette", "absent ou illisible");
    Vec joints[kJoints];
    for (int i = 0; i < kJoints; ++i) {
        double v[3];
        if (!numbers(sheet["repos"][kBones[i].name], 3, v)) return fail("squelette", std::string("articulation « ") + kBones[i].name + " » absente ou fausse");
        joints[i] = {v[0], v[1], v[2]};
    }
    next.build_ = Build(joints);
    if (!(next.build_.scale > .2 && next.build_.scale < 5)) return fail("squelette", "taille impossible");
    for (auto& a : sheet["armes"].fields) {
        Arm arm;
        double tip[3], heel[3];
        const std::string& by = a.second["porte"].str();
        arm.left = by == "l";
        arm.apart = a.second["ecart"].num(-1);
        arm.length = a.second["longueur"].num(-1);
        if ((!arm.left && by != "r") || !(arm.apart >= 0 && arm.apart < 3) || !(arm.length > 0 && arm.length < 5) || !numbers(a.second["pointe"], 3, tip) || !numbers(a.second["talon"], 3, heel)) return fail("squelette", "arme « " + a.first + " » fausse");
        arm.single = !arm.left && tip[0] > .05;  // tête déportée : un seul tranchant
        arm.heel = {heel[0], 0, heel[2]};
        arm.tip = {tip[0], 0, tip[2]};
        next.arms_[a.first] = arm;
    }
    Json rules;
    const auto abilities = files.find("abilities");
    if (abilities == files.end() || !JsonReader::parse(abilities->second, rules)) return fail("abilities", "absent ou illisible");
    for (auto& file : files) {
        if (file.first == "squelette" || file.first == "abilities") continue;
        Json j;
        if (!JsonReader::parse(file.second, j) || j["cles"].items.empty()) return fail(file.first, "illisible, ou sans pose");
        Gesture g;
        g.id = file.first;
        g.guard = j["garde"].str();
        g.weapon = j["arme"].str();
        if (!g.weapon.empty() && !next.arms_.count(g.weapon)) return fail(g.id, "arme inconnue « " + g.weapon + " »");
        if (j.find("boucle") && (!numbers(j["boucle"], 2, g.loop) || !g.loops() || g.loop[0] < 0)) return fail(g.id, "boucle fausse");
        if (!spans(j["reperes"], g.marks) || !spans(j["coupes"], g.cuts)) return fail(g.id, "repère ou coupe faux");
        for (const Json& c : j["cles"].items) {
            const double t = c["t"].num(-1);
            if (!(t >= 0 && t < 60)) return fail(g.id, "instant faux");
            for (auto& f : c.fields) {
                if (same(f.first, "t") || same(f.first, "tenir")) continue;
                int voice = 0;
                while (voice < kVoices && !same(f.first, kRows[voice].name)) ++voice;
                if (voice == kVoices) return fail(g.id, "voie inconnue « " + f.first + " »");
                Key key;
                key.t = t;
                if (!numbers(f.second, kRows[voice].size, key.v)) return fail(g.id, f.first + " attend " + std::to_string(kRows[voice].size) + " valeurs");
                const Json& hold = c["tenir"];
                key.hold = hold.truthy();
                for (const Json& h : hold.items) key.hold |= h.str() == f.first;
                Track& track = g.track[voice];
                if (!track.empty() && t <= track.back().t) return fail(g.id, f.first + " : clés dans le désordre");
                track.push_back(key);
            }
            g.end = std::max(g.end, t);
        }
        for (Track& track : g.track) smooth(track);
        next.gestures_[g.id] = std::move(g);
    }
    for (auto& entry : next.gestures_) {
        Gesture& g = entry.second;
        if (!g.guard.empty() && !next.gestures_.count(g.guard)) return fail(g.id, "garde inconnue « " + g.guard + " »");
        // La garde d'une classe est celle d'où partent ses techniques.
        if (!g.guard.empty() && g.id.compare(0, 3, "ab_") == 0) next.guards_.emplace(g.weapon, g.guard);
    }
    if (!next.gestures_.count("garde_neutre")) return fail("garde_neutre", "absente");
    for (const Json& row : rules["records"].items) {
        const auto g = next.gestures_.find(row["id"].str());
        if (g == next.gestures_.end()) continue;
        bool lands = false;  // un bond qui frappe à l'arrivée : la fiche dessine aussi le saut avant le coup
        for (const Json& e : row["effects"].items) lands |= e["lands"].truthy();
        g->second.drawn = clamp(row["cast_s"].num() + (lands ? kLeap : 0), 0, 20);
        if (!row["class_id"].str().empty()) next.schools_.emplace(row["class_id"].str(), g->second.weapon);
    }
    for (auto& entry : next.gestures_) {
        Gesture& g = entry.second;
        // Le tranchant se calcule une fois, en partant de la garde : il doit savoir d'avance où va le coup.
        const Arm& arm = next.arm(g.weapon);
        Player player;
        player.play(next, g, g.weapon);
        const int n = int(std::ceil(g.end * kRate)) + 2;
        std::vector<Vec> blade, forearm, tip, speed(static_cast<size_t>(n));
        for (int i = 0; i < n; ++i) {
            const Placed placed = place(next.build_, player.at(double(i) / kRate), arm);
            blade.push_back(placed.blade);
            forearm.push_back(placed.forearm);
            tip.push_back(placed.grip + placed.blade * (arm.length * next.build_.scale));
        }
        for (int i = 0; i < n; ++i) {
            const int a = std::max(i - 1, 0), b = std::min(i + 1, n - 1);
            speed[size_t(i)] = (tip[size_t(b)] - tip[size_t(a)]) * (double(kRate) / (b - a));
        }
        hone(arm, blade, speed, forearm, g.edge);
    }
    *this = std::move(next);
    return true;
}

Pose read(const Gesture& g, double t, const Pose& other) {
    Pose p = other;
    for (int i = 0; i < kVoices; ++i) {
        if (g.track[i].empty()) continue;
        double v[5];
        read(g.track[i], t, v);
        for (int c = 0; c < 5; ++c) p[size_t(i)][size_t(c)] = v[c];
    }
    return p;
}

Pose gap(const Pose& from, const Pose& to) {
    Pose d;
    for (int i = 0; i < kVoices; ++i) for (int c = 0; c < 5; ++c) d[size_t(i)][size_t(c)] = from[size_t(i)][size_t(c)] - to[size_t(i)][size_t(c)];
    const auto turns = [](double v) { return std::round(v / 360) * 360; };
    const double whole = turns(d[Hips][0]);
    for (int i = 0; i < kVoices; ++i) if (kRows[i].turn >= 0) d[size_t(i)][size_t(kRows[i].turn)] -= whole;
    // L'arme et les mains passent par devant, sauf si elles ont vraiment fait un tour de plus.
    for (Voice v : {Hand, Weapon, Free}) if (std::fabs(d[v][0]) > 300) d[v][0] -= turns(d[v][0]);
    for (double& c : d[Roll]) c -= turns(c);
    return d;
}

Pose add(const Pose& p, const Pose& d, double k) {
    Pose out = p;
    for (int i = 0; i < kVoices; ++i) for (int c = 0; c < 5; ++c) out[size_t(i)][size_t(c)] += d[size_t(i)][size_t(c)] * k;
    return out;
}

const Gesture* Book::find(const std::string& id) const {
    const auto i = gestures_.find(id);
    return i == gestures_.end() ? nullptr : &i->second;
}
const Arm& Book::arm(const std::string& weapon) const {
    const auto i = arms_.find(weapon);
    return i == arms_.end() ? bare_ : i->second;
}

const Gesture* Book::guard(const std::string& weapon) const {
    const auto i = guards_.find(weapon);
    return find(i == guards_.end() ? "garde_neutre" : i->second);
}

const std::string& Book::weapon(const std::string& school) const {
    static const std::string none;
    const auto i = schools_.find(school);
    return i == schools_.end() ? none : i->second;
}

const Gesture* Book::like(const std::string& weapon, double drawn) const {
    const Gesture* best = nullptr;
    for (const auto& row : gestures_) {
        const Gesture& g = row.second;
        if (g.weapon != weapon || g.cuts.empty() || g.id.compare(0, 3, "ab_") != 0) continue;
        if (!best || std::fabs(g.drawn - drawn) < std::fabs(best->drawn - drawn)) best = &g;
    }
    return best;
}

void Player::play(const Book& book, const Gesture& g, const std::string& weapon, double fade) {
    const Gesture* guard = g.guard.empty() ? nullptr : g.weapon == weapon ? book.find(g.guard) : book.guard(weapon);
    gesture_ = &g;
    arm_ = book.arm(weapon);
    fade_ = fresh_ ? 0 : fade;
    fresh_ = false;
    t_ = 0;
    for (int i = 0; i < kVoices; ++i) {
        Track& track = track_[i];
        track = g.track[i];
        // Un coup reçu se prend dans n'importe quelle posture : il part de sa première pose, pas d'une garde.
        if (!track.empty() && (!guard || track.front().t <= 0)) continue;
        Key start;
        start.hold = true;
        const Track* from = guard && !guard->track[i].empty() ? &guard->track[i] : nullptr;
        for (int c = 0; c < 5; ++c) start.v[c] = from ? from->front().v[c] : pose_[size_t(i)][size_t(c)];
        track.insert(track.begin(), start);
        smooth(track);
    }
    Pose first;
    for (int i = 0; i < kVoices; ++i) for (int c = 0; c < 5; ++c) first[size_t(i)][size_t(c)] = track_[i].front().v[c];
    apart_ = gap(pose_, first);
}

const Pose& Player::at(double t) {
    if (!gesture_ || !(t >= 0)) return pose_;
    const double left = t < fade_ ? (1 - t / fade_) * (1 - t / fade_) : 0;
    const double* loop = gesture_->loop;
    if (gesture_->loops() && t > loop[1]) t = loop[0] + std::fmod(t - loop[0], loop[1] - loop[0]);
    t_ = t;
    for (int i = 0; i < kVoices; ++i) {
        double v[5];
        read(track_[i], t, v);
        for (int c = 0; c < 5; ++c) pose_[size_t(i)][size_t(c)] = v[c] + apart_[size_t(i)][size_t(c)] * left;
    }
    return pose_;
}

Vec Player::edge(const Placed& placed) const {
    const Vec& l = placed.blade;
    if (arm_.left) return edge_ = unit(placed.forearm - l * dot(placed.forearm, l), kFront);
    Vec goal = edge_;
    if (gesture_ && !gesture_->edge.empty()) {
        const double at = clamp(t_ * kRate, 0, double(gesture_->edge.size() - 1));
        const size_t i = size_t(at), k = std::min(i + 1, gesture_->edge.size() - 1);
        goal = gesture_->edge[i] * (1 - (at - double(i))) + gesture_->edge[k] * (at - double(i));
    }
    goal = unit(goal - l * dot(goal, l), body::beside(l));
    const Vec old = unit(edge_ - l * dot(edge_, l), goal);
    // Le manche roule dans la main sans à-coup au passage d'un geste à l'autre.
    const double k = clamp(t_ / .06, 0, 1);
    return edge_ = unit(old * (1 - k) + goal * k, goal);
}

double sheet(double since, double drawn, double cast) {
    if (!(since > 0)) return 0;
    if (!(drawn > 0)) return since;
    const double lead = std::max(cast, std::min(drawn, .08));
    return since < lead ? since * drawn / lead : drawn + since - lead;
}

}  // namespace gesture
}  // namespace aelyra
