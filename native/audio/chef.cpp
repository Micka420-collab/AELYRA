#include "chef.h"

namespace aelyra::audio {
namespace {

using world::clamp;
using world::dexp;
using world::dmax;
using world::dmin;
using world::sat;

constexpr double kSoon = 0.1;        // « tout de suite » : le temps qu'un battement arrive jusqu'aux oreilles, attaque comprise
constexpr double kAhead = 2;         // une pièce à venir est donnée deux secondes d'avance, pour que le jeu la prépare
constexpr double kEarly = 0.12;      // une couche s'ouvre juste avant la barre de mesure : son attaque est entière
constexpr double kTail = 4;          // ce qui résonne après la dernière note écrite
constexpr double kLinger = 10;       // une platine muette depuis dix secondes est rendue
constexpr double kAfterScene = 12;   // une scène animée laisse un silence derrière elle
constexpr double kListened = 30;     // un passage compte comme entendu au bout de trente secondes
constexpr double kCut = 0.06;        // une coupe nette

// La première barre qui tombe à `t`, ou juste après.
double line_after(double t, double origin, double unit) { return origin + std::ceil((t - origin) / unit - 1e-9) * unit; }
// Un nombre du jeu ramené dans ses bornes ; un nombre indéfini devient `other`.
double tame(double v, double lo, double hi, double other) { return v >= lo && v <= hi ? v : v < lo ? lo : v > hi ? hi : other; }
int within(int v, size_t count) { return v >= 0 && v < int(count) ? v : -1; }

}  // namespace

void Director::clean(Situation& s) const {
    s.now = tame(s.now, 0, 1e12, last_);
    s.hour = tame(s.hour, 0, 24, 12);
    s.x = tame(s.x, -1e7, 1e7, 0);
    s.y = tame(s.y, -1e7, 1e7, 0);
    s.life = tame(s.life, 0, 1, 1);
    s.closeness = tame(s.closeness, 0, 1, 0);
    s.zero = tame(s.zero, 0, 1e12, 0);
    s.allies = s.allies < 0 ? 0 : s.allies > 100 ? 100 : s.allies;
    s.place = within(s.place, places_.size());
    s.dungeon = within(s.dungeon, dungeons_.size());
    s.guard.ward = within(s.guard.ward, wards_.size());
    s.guard.life = tame(s.guard.life, 0, 1, 1);
    s.watched = within(s.watched, size_t(kHeroes));
    s.foes_seen = s.foes_seen < 0 ? 0 : s.foes_seen > kFoes ? kFoes : s.foes_seen;
    for (int i = 0; i < s.foes_seen; ++i) s.foes[i].distance = tame(s.foes[i].distance, 0, 1e9, 1e9);
}

// Plus rien de ce qui se passait ne compte : ni combat, ni passage prévu, ni signal en attente. Ce qui a été entendu reste su.
void Director::blank() {
    for (Wait& w : queue_) w.news = -1;
    mode_ = Mode::Calm;
    plan_ = Plan();
    here_ = coming_ = watched_ = -1;
    heat_ = bond_ = quiet_ = hold_ = 0;
    fear_.at = 0;
    ended_ = -kNever;
    score_.mark = 0;
}

// L'heure a sauté, ou le jeu a dormi : ce qui jouait n'est plus à sa place. On repart du silence, comme d'un changement de scène.
void Director::forget(double now) {
    for (int d = 0; d < kDecks; ++d) { score_.decks[d] = Voice(); tables_[d] = Table(); }
    stage_ = Stage::Quiet;
    next_shot_ = duck_.at = 0;
    score_.tread = score_.zero = 0;
    // L'heure a reculé : une musique entendue plus tard que maintenant ne compte plus.
    for (std::vector<double>* when : {&heard_, &crossed_, &met_, &tired_, &told_})
        for (double& t : *when) if (t > now) t = -kNever;
}

const Score& Director::tick(const Situation& raw) {
    Situation s = raw;
    clean(s);
    double dt = started_ ? s.now - last_ : 0;
    if (dt < -1 || dt > 5) { forget(s.now); dt = 0; }
    if (dt < 0) return score_;
    started_ = true;
    last_ = s.now;
    for (Table& t : tables_) { t.want = t.on ? 1 : 0; t.up = 1; t.down = t.rest; }
    if (s.stage != stage_) enter(s);
    switch (stage_) {
        case Stage::Title: title(s); break;
        case Stage::Choice: choice(s, dt); break;
        case Stage::Feast: feast(s, dt); break;
        case Stage::World: worldly(s, dt); break;
        case Stage::Scene: case Stage::Quiet: break;
    }
    signals(s);
    finish(s.now, dt);
    return score_;
}

void Director::enter(const Situation& s) {
    const double now = s.now;
    const Stage before = stage_;
    stage_ = s.stage;
    halt_gestures(1);
    blank();
    if (before == Stage::Title || before == Stage::Choice) dungeon_ = -1;      // une scène dans un donjon n'en rejoue pas l'entrée
    if (stage_ != Stage::Scene && stage_ != Stage::Feast) score_.tread = score_.zero = 0;      // le départ du choix date la scène suivante
    if (stage_ == Stage::World && before == Stage::Scene) quiet_ = now + kAfterScene;
    if (stage_ == Stage::Title) next_theme_ = now + 0.5;
    if (stage_ == Stage::Choice) {
        // L'horloge de la scène : le Titan pose un pied maintenant, puis toutes les huit secondes.
        greeted_ = s.greeted;
        suite_ = score_.zero = 0;
        score_.tread = now + 0.3;
        entry_ = s.entry;
        choir_ = score_.tread + (entry_ ? pieces_[size_t(r_.entry)].hit : r_.stride - r_.tread);
        if (entry_) gesture(r_.entry, score_.tread, 1);
    }
}

// ---- Les platines ----

void Director::launch(int deck, int piece, double origin, double from) {
    Voice& v = score_.decks[deck];
    v.piece = piece;
    v.serial = ++serial_;
    v.origin = origin;
    v.from = from;
    v.until = kNever;
    Table& t = tables_[deck];
    t = Table();
    t.up = 1;
    t.heard = from;
}

// Libre pour cette pièce ? Sinon, ce qui joue s'éteint d'abord, en `down` secondes : jamais deux musiques l'une sur l'autre.
bool Director::clear(int deck, int piece, double down) {
    Voice& v = score_.decks[deck];
    if (v.piece < 0 || v.piece == piece) return true;
    if (tables_[deck].open.at <= 0) { v.piece = -1; return true; }
    tables_[deck].down = down;
    return false;
}

bool Director::sounding(int deck) const {
    const Voice& v = score_.decks[deck];
    if (v.piece < 0 || last_ < v.from) return false;
    for (float g : v.gain) if (g > 0.05f) return true;
    return false;
}

// Un geste : une pièce écrite d'un trait, avec un instant que le jeu attend. Le précédent finit de s'éteindre sur l'autre platine.
void Director::gesture(int piece, double origin, double cut, const double* gains) {
    halt_gestures(cut);
    gesture_ = gesture_ == kGestureA ? kGestureB : kGestureA;
    launch(gesture_, piece, origin, origin);
    Table& t = tables_[gesture_];
    t.on = true;
    t.want = t.open.at = 1;
    for (int l = 0; l < kLayers; ++l) t.level[l] = gains ? gains[l] : 1;
    score_.mark = origin + pieces_[size_t(piece)].hit;
    carried_ = false;
}
void Director::halt_gestures(double down) {
    for (int d : {kGestureA, kGestureB}) {
        Table& t = tables_[d];
        if (!t.on) continue;
        t.on = false;
        t.want = 0;
        t.rest = t.down = down;
        if (last_ < score_.decks[d].from) score_.decks[d].piece = -1;      // pas encore parti : il ne part pas
    }
}
// Un geste parle encore : sa dernière seconde et demie ne compte plus.
bool Director::gesturing() const {
    const Voice& v = score_.decks[gesture_];
    return tables_[gesture_].on && v.piece >= 0 && last_ < v.origin + pieces_[size_t(v.piece)].length - 1.5;
}

void Director::shoot(int piece, int layer, double at) {
    Shot& shot = score_.shots[shots_++ % kShots];
    shot.piece = piece;
    shot.layer = layer;
    shot.serial = ++serial_;
    shot.at = at;
}

// Le prochain temps (ou la prochaine part de temps) de la musique qu'on entend ; `t` lui-même dans le silence.
double Director::next_beat(double t, double share) const {
    for (int d : {kFight, kPlace}) {
        if (!sounding(d)) continue;
        const Voice& v = score_.decks[d];
        return line_after(t, v.origin, pieces_[size_t(v.piece)].beat * share);
    }
    return t;
}

void Director::finish(double now, double dt) {
    duck_.go(now >= duck_from_ && now < ducked_ ? 1 : 0, 0.25, 1.5, dt);
    const double under = 1 - (1 - r_.duck) * duck_.out();
    for (int d = 0; d < kDecks; ++d) {
        Table& t = tables_[d];
        Voice& v = score_.decks[d];
        const bool gesture = d == kGestureA || d == kGestureB;
        t.open.go(t.want, t.up, t.down, dt);
        const double all = t.open.out() * (gesture ? 1 : under);
        bool heard = false;
        for (int l = 0; l < kLayers; ++l) {
            const double g = v.piece < 0 ? 0 : sat(all * t.level[l]);
            v.gain[l] = float(g);
            heard = heard || g > 1e-4;
        }
        if (v.piece < 0) continue;
        if (heard || now < v.from) t.heard = now;
        const Piece& p = pieces_[size_t(v.piece)];
        const bool written = p.bar <= 0 && now > v.origin + p.length + kTail;
        if (written || now > v.until + 0.5 || now - t.heard > (gesture ? 0.5 : kLinger)) {
            v.piece = -1;
            t.on = false;
            for (float& g : v.gain) g = 0;
        }
    }
    score_.carried = carried_ && tables_[gesture_].on && now < score_.mark + 1;
}

// ---- L'écran titre, le choix du héros, la fête ----

void Director::title(const Situation& s) {
    if (s.now < next_theme_ || gesturing()) return;
    gesture(r_.theme, s.now + kSoon, 1);
    next_theme_ = s.now + pieces_[size_t(r_.theme)].length + r_.theme_rest;
}

void Director::choice(const Situation& s, double dt) {
    const double now = s.now, feet = score_.tread;
    if (entry_ && !s.entry) {
        // L'entrée est passée : la musique du choix entre une seconde avant le prochain pied.
        entry_ = false;
        if (now < choir_ - kSoon) { halt_gestures(0.5); choir_ = line_after(now + r_.tread + kSoon, feet, r_.stride) - r_.tread; }
    }
    Table& t = tables_[kPlace];
    Voice& v = score_.decks[kPlace];
    const Piece& p = pieces_[size_t(r_.choice)];
    if (!clear(kPlace, r_.choice, 1)) return;
    if (suite_ <= 0 && now >= choir_ - kAhead && (v.piece < 0 || (now < v.from && v.origin != choir_))) {
        launch(kPlace, r_.choice, choir_, choir_);
        t.open.at = 1;
    }
    t.want = 1;

    const bool away = s.leaving || suite_ > 0;
    for (size_t l = 0; l < p.layers.size(); ++l) {
        const int role = p.roles[l];
        const bool open = role == kHeroes || (role == kHeroes + 1 && s.third) || (role >= 0 && role == s.watched && !away);
        t.layers[l].go(open ? 1 : 0, r_.look, away ? 1 : r_.farewell, dt);
        t.level[l] = role == kHeroes ? 1 : t.layers[l].out();
    }
    if (s.greeted != greeted_) {
        greeted_ = s.greeted;
        if (s.watched >= 0 && !away) shoot(r_.greets[s.watched], 0, now + kSoon);
    }
    if (s.leaving && suite_ <= 0) {
        // Le départ : l'appel tout de suite, la suite sur un pied, et le silence juste avant lui.
        suite_ = line_after(now + 1, feet, r_.stride);
        if (s.watched >= 0) {
            shoot(r_.leaves[s.watched], 0, now + kSoon);
            shoot(r_.leaves[s.watched], 1, suite_);
        }
        v.until = suite_ - 0.02;
        score_.zero = suite_ + r_.stride;
    }

    // Les lieux des cinq héros, sur la même horloge que la musique.
    if (s.watched != watched_) {
        watched_ = s.watched;
        halt_ = halt_ == kHaltA ? kHaltB : kHaltA;
        if (watched_ >= 0) {
            launch(halt_, r_.halts[watched_], choir_, now + kSoon);
            for (double& g : tables_[halt_].level) g = 1;
        }
    }
    for (int d : {kHaltA, kHaltB}) {
        tables_[d].want = d == halt_ && watched_ >= 0 && !away ? 1 : 0;
        tables_[d].up = 2 * r_.look;
        tables_[d].down = r_.farewell;
    }
}

// La fête : plus on s'approche des musiciens, plus ils sont nombreux à jouer.
void Director::feast(const Situation& s, double dt) {
    if (!clear(kPlace, r_.feast, 1)) return;
    Table& t = tables_[kPlace];
    if (score_.decks[kPlace].piece < 0) {
        const double soon = s.now + kSoon, zero = s.zero > 0 ? s.zero : score_.zero > 0 ? score_.zero : soon;
        launch(kPlace, r_.feast, zero, dmax(zero, soon));
        t.open.at = 1;
    }
    t.want = 1;
    const double all = double(r_.feast_order.size());
    for (size_t i = 0; i < r_.feast_order.size(); ++i) {
        const int l = r_.feast_order[i];
        t.layers[l].go(sat(s.closeness * all - double(i) + 0.6), 1.5, 2.5, dt);
        t.level[l] = t.layers[l].out();
    }
}

// ---- Le monde ----

void Director::worldly(const Situation& s, double dt) {
    weigh(s, dt);
    if (s.dungeon != dungeon_) {
        dungeon_ = s.dungeon;
        const int entry = dungeon_ >= 0 ? dungeons_[size_t(dungeon_)].entry : -1;
        if (entry >= 0 && mode_ == Mode::Calm && !s.dead) {
            gesture(entry, s.now + kSoon, 1);
            quiet_ = s.now + pieces_[size_t(entry)].length + r_.after_fight;
        }
    }
    if (s.dead && tables_[gesture_].on) halt_gestures(1);
    boss(s, dt);
    fight(s, dt);
    arrive(s);
    passage(s);
    calm(s, dt);
    score_.foot = steps_.empty() ? Step() : steps_[0].under(s.x, s.y, s.now, 12, 400);
}

// Ce que pèsent les ennemis. La peur : ceux qui rôdent près de nous sans nous avoir vus.
void Director::weigh(const Situation& s, double dt) {
    double threat = 0, fear = 0;
    facing_ = false;
    for (int i = 0; i < s.foes_seen; ++i) {
        const Foe& f = s.foes[i];
        const double gap = double(f.level) - s.level;
        if (f.fighting) {
            facing_ = true;
            threat += r_.weight[f.rank == Rank::Boss ? 2 : f.rank == Rank::Elite ? 1 : 0] * clamp(1 + r_.per_level * gap, 0.2, 2.5);
        } else if (gap > -r_.fearless) {
            fear = dmax(fear, sat((r_.far_m - f.distance) / (r_.far_m - r_.close_m)));
        }
    }
    if (facing_) engaged_ = s.now;
    threat /= 1 + r_.per_ally * s.allies;
    const double target = threat / (threat + r_.half);
    heat_ = facing_ && mode_ == Mode::Calm ? target : heat_ + (target - heat_) * (1 - dexp(-dt / (target > heat_ ? 0.5 : 2.5)));
    fear_.go(s.dead ? 0 : fear, r_.fear_up, r_.fear_down, dt);
    bond_ *= dexp(-dt * 0.69314718055994530942 / r_.bond_half);
}

// La forme d'un passage : chaque forme est dans le sac autant de fois que son poids, et le sac se vide avant d'être rempli.
int Director::form(int piece, int64_t pass) const {
    constexpr int kMost = 72;
    const int count = int(r_.bag.size());
    int order[kMost];
    for (int i = 0; i < count; ++i) order[i] = r_.bag[size_t(i)];
    const int64_t bag = pass / count;
    world::Rng rng(world::key(uint64_t(piece) + 1, 0xCA1E, bag));
    for (int i = count - 1; i > 0; --i) {
        const int j = int(rng.below(uint32_t(i + 1)));
        const int kept = order[i];
        order[i] = order[j];
        order[j] = kept;
    }
    return order[pass - bag * count];
}

// L'ouverture d'une couche à `at` secondes du début du passage. Une phrase ne commence ni ne finit dans un fondu : la couche
// s'ouvre avant son premier temps, et se ferme avant la phrase suivante. Au bout du passage, tous tombent ensemble sur le premier
// temps du tour d'après, puis s'éteignent : l'accord d'arrivée, et le silence.
double Director::gate(const Span& s, double at, double eighth) const {
    if (s.to <= s.from) return 0;
    const double a = s.from * eighth, b = s.to * eighth;
    const double in = s.from <= 0 ? at / r_.enter : (at - a) / r_.open + 0.9;
    const double out = s.to >= 8 ? 1 - (at - b - r_.settle) / r_.fade : (b - at) / r_.close;
    return sat(dmin(in, out));
}

// Après trois passages entendus dans l'heure, un sur deux suffit.
bool Director::skips(int64_t pass, double now) const {
    if (pass % 2 == 0) return false;
    for (int i = 0; i < r_.weary; ++i) if (tired_[size_t(here_ * r_.weary + i)] < now - r_.weary_over) return false;
    return true;
}

// Un lieu compte après trois secondes : longer une frontière ne fait pas bégayer la musique.
void Director::arrive(const Situation& s) {
    const double now = s.now;
    if (s.place != coming_) { coming_ = s.place; since_ = now; }
    if (coming_ == here_ || now - since_ < r_.steady) return;
    here_ = coming_;
    arrived_ = now;
    look_ = look_far_ = now;
    pass_ = -1;
    hushed_ = true;
    welcome_ = here_ >= 0 && now - heard_[size_t(here_)] > r_.back;
}

void Director::calm(const Situation& s, double dt) {
    const double now = s.now;
    inside_.go(s.indoors ? 1 : 0, 2, 2, dt);
    const int piece = here_ >= 0 ? places_[size_t(here_)].calm : -1;
    if (!clear(kPlace, piece, mode_ == Mode::Calm ? r_.move : r_.drop) || piece < 0) return;

    Table& t = tables_[kPlace];
    Voice& v = score_.decks[kPlace];
    const Piece& p = pieces_[size_t(piece)];
    const double played = p.length * r_.rounds, cycle = played + p.length * r_.rests;
    const int64_t pass = int64_t(std::floor(now / cycle));
    const double base = double(pass) * cycle, at = now - base;
    if (pass != pass_) {
        linked_ = pass_ >= 0 && welcome_;      // l'accueil se fond dans le passage qui commence
        if (linked_) welcome_ = false;
        pass_ = pass;
        listened_ = 0;
        form_ = form(piece, pass);
        skipped_ = !linked_ && skips(pass, now);
    }

    const bool coming = plan_.step.ever && now >= plan_.origin - r_.hush_before - r_.fade;
    const bool hushed = now < quiet_ || mode_ != Mode::Calm || s.dead || coming;
    if (!hushed && hushed_ && at > played - r_.join && at < played + r_.settle + r_.fade) hold_ = base + played + r_.settle + r_.fade;
    hushed_ = hushed;
    t.want = hushed || now < hold_ ? 0 : 1;
    t.up = r_.move;
    t.down = mode_ != Mode::Calm || s.dead ? r_.drop : r_.fade;

    const Form& f = r_.forms[size_t(form_)];
    const double eighth = played / 8, from = linked_ ? dmax(at, r_.enter) : at;
    double open[kParts];
    for (int part = 0; part < kParts; ++part) {
        Span span = f.spans[part];
        if (linked_ && r_.welcome[part]) span.from = 0;
        open[part] = skipped_ ? 0 : gate(span, from, eighth);
        if (welcome_ && at > played && r_.welcome[part]) open[part] = 1;
    }
    open[kShade] = fear_.at;
    open[kThird] = s.third ? open[kSong] : 0;
    bool needed = false;
    for (double o : open) needed = needed || o > 0;
    const bool next = at > cycle - kAhead && !skips(pass + 1, now);
    // Un Titan vient : la nature garde la parole jusqu'à lui, plutôt qu'un air coupé au bout de dix secondes.
    if (t.want > 0 && v.piece < 0 && (needed || next) && !plan_.step.ever) {
        const bool early = next && !needed;
        launch(kPlace, piece, early ? base + cycle : base, early ? base + cycle : now + kSoon);
        t.want = 1;
        t.up = r_.move;
        t.open.at = early || (at > played && !welcome_) ? 1 : 0;
    }
    if (v.piece < 0) return;

    const double dark = s.hour >= 12 ? sat((s.hour - r_.dusk) / (r_.night - r_.dusk)) : 1 - sat((s.hour - r_.dawn) / (r_.day - r_.dawn));
    const double day = p.has(kNight) ? std::sqrt(1 - dark) : 1, fear = fear_.out(), room = world::mix(1, r_.indoors, inside_.out());
    for (size_t l = 0; l < p.layers.size(); ++l) {
        const int part = p.roles[l];
        if (part < 0) continue;
        t.layers[l].go(open[part], part == kShade ? 0.01 : 1, part == kShade ? 0.01 : 1.5, dt);
        double g = t.layers[l].out() * room;
        if (part == kStir) g *= day * (1 - r_.fear_stir * fear);
        if (part == kSong || part == kThird) g *= day * (1 - r_.fear_song * fear);
        if (part == kNight) g *= std::sqrt(dark) * (1 - r_.fear_stir * fear);
        t.level[l] = g;
    }
    if (sounding(kPlace) && t.open.at > 0.5) {
        heard_[size_t(here_)] = now;
        if (at < played) listened_ += dt;
        if (listened_ > kListened) {
            listened_ = -kNever;
            double* oldest = &tired_[size_t(here_ * r_.weary)];
            for (int i = 1; i < r_.weary; ++i) if (tired_[size_t(here_ * r_.weary + i)] < *oldest) oldest = &tired_[size_t(here_ * r_.weary + i)];
            *oldest = now;
        }
    }
}

// Un Titan passera : on le sait une minute avant. La nature se tait, et le pied écrit dans la musique tombe avec le sien.
void Director::passage(const Situation& s) {
    const double now = s.now;
    const Place* p = here_ >= 0 && here_ == s.place ? &places_[size_t(here_)] : nullptr;
    if (!p || p->passage < 0 || steps_.empty() || s.dungeon >= 0 || s.indoors || s.dead || mode_ != Mode::Calm) { plan_ = Plan(); return; }
    const double hit = pieces_[size_t(p->passage)].hit, close = r_.hush_before + r_.fade;
    if (plan_.step.ever) {
        if (now >= plan_.origin - kAhead) {
            gesture(p->passage, plan_.origin, 1, plan_.far ? p->distant : nullptr);
            carried_ = true;
            crossed_[size_t(here_)] = now;
            if (!plan_.far) met_[size_t(here_)] = now;
            quiet_ = plan_.origin + pieces_[size_t(p->passage)].length + r_.hush_after;
            plan_ = Plan();
            return;
        }
        // Décidé : on n'y touche plus, sauf si le joueur s'en est allé.
        if (steps_[0].away(plan_.step.walker, s.x, s.y, plan_.step.at) <= (plan_.far ? p->far : p->near)) return;
        plan_ = Plan();
    }
    if (now < look_) return;
    look_ = now + 2;
    // Le plus tôt que la musique puisse partir : après ce qui se joue, après le silence qui suit, après le dernier passage.
    const double soon = now + close + 1, free = dmax(soon, dmax(quiet_, ended_ + r_.calm_since)), crossed = crossed_[size_t(here_)];
    const double near_from = dmax(free, dmax(met_[size_t(here_)] + r_.passage_rest, crossed + r_.passage_gap)) + hit, near_to = soon + hit + 80;
    if (near_from < near_to) {
        const Step near = p->halt ? steps_[0].halt(s.x, s.y, near_from, near_to, p->near) : steps_[0].closest(s.x, s.y, near_from, near_to, p->near);
        if (near.ever) { plan_ = {near, near.at - hit, false}; return; }
    }
    // Un passage au loin vaut mieux que rien, mais pas s'il en vient un tout proche avant une demi-heure.
    const double far_from = dmax(free + 4, dmax(arrived_ + r_.far_after, crossed + r_.passage_rest)) + hit, far_to = soon + hit + 40;
    if (p->far <= 0 || far_from >= far_to) return;
    if (now >= look_far_) { look_far_ = now + 60; better_ = steps_[0].closest(s.x, s.y, soon + hit, soon + hit + r_.better, p->near).ever; }
    if (better_) return;
    const Step far = steps_[0].first(s.x, s.y, far_from, far_to, p->far);
    if (far.ever) plan_ = {far, far.at - hit, true};
}

// ---- Le combat ----

void Director::fight(const Situation& s, double dt) {
    if (mode_ == Mode::Boss || mode_ == Mode::Leave) return;
    const double now = s.now;
    Table& t = tables_[kFight];
    Voice& v = score_.decks[kFight];
    if (mode_ == Mode::Calm) {
        int piece = s.dungeon >= 0 ? dungeons_[size_t(s.dungeon)].fight : here_ >= 0 ? places_[size_t(here_)].fight : -1;
        if (piece < 0) piece = r_.elsewhere;
        if (!facing_ || s.dead) return;
        halt_gestures(r_.drop);
        mode_ = Mode::Fight;
        began_ = now;
        if (v.piece == piece && now - ended_ < r_.resume) {      // le même combat reprend : la musique aussi, où elle en serait
            bar_ = line_after(now, v.origin, pieces_[size_t(piece)].bar);
            beat_ = line_after(now, v.origin, pieces_[size_t(piece)].beat);
            t.heard = now;                                       // muette depuis dix secondes, elle allait être rendue
        } else {
            const Piece& p = pieces_[size_t(piece)];
            double at = next_beat(now + 2 * kSoon, 1);
            if (at > now + r_.wait) at = now + 0.25;
            const double door = double(world::mix64(uint64_t(now) ^ 1) % uint64_t(r_.doors));
            launch(kFight, piece, at - door * std::floor(p.length / p.bar / r_.doors) * p.bar, at);
            t.open.at = 1;
            bar_ = beat_ = at;
            for (bool& w : wants_) w = false;
        }
    }
    if (v.piece < 0) { mode_ = Mode::Calm; return; }             // sa platine n'est plus là : elle est relancée au battement suivant
    const Piece& p = pieces_[size_t(v.piece)];
    if (s.dead) { mode_ = Mode::Calm; ended_ = now; quiet_ = now + r_.after_fight; t.want = 0; t.rest = t.down = r_.drop; return; }
    if (mode_ == Mode::Fight && now - engaged_ > r_.hold) { mode_ = Mode::Exit; out_ = bar_ + p.bar; }
    if (mode_ == Mode::Exit && facing_) mode_ = Mode::Fight;
    // Les couches changent à la mesure, et le péril au temps : la musique ne trébuche jamais.
    for (; now >= bar_ - kEarly; bar_ += p.bar) {
        const auto latch = [&](bool was, double on) { return heat_ >= (was ? on - r_.margin : on); };
        const bool lively = mode_ == Mode::Fight;
        wants_[0] = true;
        wants_[1] = lively && latch(wants_[1], r_.fight);
        wants_[2] = lively && wants_[1] && (latch(wants_[2], r_.song) || now - began_ > r_.song_after);
    }
    for (; now >= beat_ - kEarly; beat_ += p.beat) wants_[3] = mode_ == Mode::Fight && s.life <= (wants_[3] ? r_.safe : r_.peril);
    for (size_t l = 0; l < p.layers.size(); ++l) {
        const int role = p.roles[l];
        t.layers[l].go(role >= 0 && wants_[role] ? 1 : 0, kEarly, 1.2, dt);
        t.level[l] = t.layers[l].out();
    }
    t.want = 1;
    t.up = 0.3;
    if (mode_ == Mode::Exit && now >= out_) {
        t.want = 0;
        t.down = r_.exit;
        if (t.open.at <= 0) { mode_ = Mode::Calm; ended_ = now; quiet_ = now + r_.after_fight; }
    }
}

// ---- Le gardien d'un donjon ----

int Director::level_of(const Guard& g) const {
    if (g.phases <= 1) return g.life <= r_.one_phase[1] ? 3 : g.life <= r_.one_phase[0] ? 2 : 1;
    const int level = 1 + int(std::floor(2.0 * (g.phase - 1) / dmax(2, g.phases - 1) + 0.5));
    return g.phases == 2 && g.phase >= 2 && g.life <= r_.two_phases ? 3 : level < 1 ? 1 : level > 3 ? 3 : level;
}

void Director::boss(const Situation& s, double dt) {
    const double now = s.now;
    const Guard& g = s.guard;
    Table& t = tables_[kFight];
    Voice& v = score_.decks[kFight];
    if (mode_ == Mode::Leave) {                       // abandonné : la musique s'en va
        t.down = s.dead ? r_.drop : r_.boss_exit;
        if (t.open.at <= 0 || v.piece < 0) { mode_ = Mode::Calm; ended_ = now; quiet_ = now + r_.after_boss; v.piece = -1; }
        return;
    }
    if (mode_ != Mode::Boss) {
        if (g.ward < 0 || !g.fighting || g.down || s.dead) return;
        const Ward& w = wards_[size_t(g.ward)];
        ward_ = g.ward;
        phase_ = g.phase;
        level_ = level_of(g);
        turn_ = bond_ = 0;
        seen_ = now;
        mode_ = Mode::Boss;
        for (bool& x : wants_) x = false;
        // Le lever du gardien, puis sa musique à la dernière seconde écrite. Qui arrive en plein combat entre sur le prochain temps.
        if (w.rise >= 0 && g.phase <= 1 && g.life >= r_.late) {
            gesture(w.rise, now + kSoon, 0.5);
            loop_at_ = now + kSoon + pieces_[size_t(w.rise)].hit;
        } else {
            halt_gestures(0.5);
            loop_at_ = dmin(next_beat(now + 0.4, 1), now + r_.wait);
        }
    }
    const Ward& w = wards_[size_t(ward_)];
    const Piece& p = pieces_[size_t(w.loop)];
    if (v.piece != w.loop || v.origin != loop_at_) {
        const bool tight = loop_at_ - now < 1;
        if (v.piece >= 0 && t.open.at > 0 && now < loop_at_ - 0.1) { t.down = tight ? 0.25 : 1; if (now < loop_at_ - kAhead || tight) return; }
        launch(kFight, w.loop, loop_at_, loop_at_);
        t.open.at = 1;
        bar_ = loop_at_;
    }
    if (g.ward == ward_ && g.down) {                  // abattu : tout s'arrête au même instant, et sa fin commence
        mode_ = Mode::Calm;
        ended_ = now;
        quiet_ = now + r_.after_boss;
        v.until = now + kSoon + kCut;
        t.rest = t.down = kCut;
        if (w.fall >= 0) { gesture(w.fall, now + kSoon, kCut); quiet_ += pieces_[size_t(w.fall)].length; }
        return;
    }
    if (g.ward == ward_ && g.fighting) seen_ = now;
    if (s.dead || now - seen_ > r_.give_up) { mode_ = Mode::Leave; t.down = s.dead ? r_.drop : r_.boss_exit; return; }
    if (g.phase > phase_) {
        phase_ = g.phase;
        if (w.turn >= 0) {                            // la mue : son coup tombe sur une barre de mesure
            const double hit = pieces_[size_t(w.turn)].hit;
            turn_ = line_after(now + hit + kSoon, loop_at_, p.bar);
            gesture(w.turn, turn_ - hit, 0.5);
        }
    }
    for (; now >= bar_ - kEarly; bar_ += p.bar) {
        if (bar_ > turn_ - kEarly) level_ = level_of(g);
        wants_[0] = true;
        wants_[1] = level_ >= 2;
        wants_[2] = level_ >= 3;
        wants_[3] = s.allies > 0 && bond_ >= (wants_[3] ? r_.unbond : r_.bond);
    }
    for (size_t l = 0; l < p.layers.size(); ++l) {
        const int role = p.roles[l];
        t.layers[l].go(role >= 0 && wants_[role] ? 1 : 0, kEarly, 1.2, dt);
        t.level[l] = t.layers[l].out();
    }
    const bool dip = now >= turn_ - r_.dip && now < turn_ - 0.02;
    t.want = dip ? 0 : 1;
    t.up = 0.05;
    t.down = dmax(r_.dip - 0.1, 0.05);
}

// ---- Les signaux ----

void Director::tell(int news) {
    if (news < 0 || news >= int(news_.size())) return;
    const News& n = news_[size_t(news)];
    if (n.piece < 0) { bond_ = dmin(1, bond_ + n.bond); return; }
    if (last_ - told_[size_t(news)] < 4) return;
    told_[size_t(news)] = last_;
    Wait* slot = nullptr;
    for (Wait& w : queue_) {
        if (w.news < 0) { slot = &w; break; }
        if (news_[size_t(w.news)].rank < n.rank && (!slot || news_[size_t(w.news)].rank < news_[size_t(slot->news)].rank)) slot = &w;
    }
    if (slot) *slot = {news, last_};
}

void Director::signals(const Situation& s) {
    const double now = s.now;
    Wait* best = nullptr;
    for (Wait& w : queue_) {
        if (w.news < 0) continue;
        const News& n = news_[size_t(w.news)];
        if (now - w.since > n.patience || (stage_ != Stage::World && stage_ != Stage::Feast)) { w.news = -1; continue; }
        if (mode_ != Mode::Calm && !n.in_fight) continue;
        if (!best || n.rank > news_[size_t(best->news)].rank) best = &w;
    }
    if (!best || now < next_shot_ || (gesturing() && !s.dead)) return;
    const int piece = news_[size_t(best->news)].piece;
    best->news = -1;
    double at = next_beat(now + kSoon, 0.5);
    if (at > now + r_.snap) at = now + kSoon;
    shoot(piece, 0, at);
    const double length = pieces_[size_t(piece)].length;
    duck_from_ = at - 0.15;
    ducked_ = at + 0.7 * length;
    next_shot_ = at + 0.85 * length + r_.shot_gap;
}

int Director::wanted(const Situation& raw, int* out, int most) const {
    Situation s = raw;
    clean(s);
    int count = 0;
    const auto add = [&](int piece) {
        if (piece < 0 || count >= most) return;
        for (int i = 0; i < count; ++i) if (out[i] == piece) return;
        out[count++] = piece;
    };
    if (s.stage == Stage::Title) add(r_.theme);
    if (s.stage == Stage::Choice) {
        add(r_.choice);
        if (s.entry) add(r_.entry);
        for (int h = 0; h < kHeroes; ++h) { add(r_.halts[h]); add(r_.greets[h]); add(r_.leaves[h]); }
    }
    if (s.stage == Stage::Feast || s.stage == Stage::Scene) add(r_.feast);
    if (s.stage != Stage::World && s.stage != Stage::Feast) return count;
    if (s.guard.ward >= 0) { const Ward& w = wards_[size_t(s.guard.ward)]; add(w.rise); add(w.loop); add(w.turn); add(w.fall); }
    if (s.dungeon >= 0) { add(dungeons_[size_t(s.dungeon)].entry); add(dungeons_[size_t(s.dungeon)].fight); }
    if (s.place >= 0) { const Place& p = places_[size_t(s.place)]; add(p.calm); add(p.fight); if (plan_.step.ever) add(p.passage); }
    add(r_.elsewhere);
    for (const News& n : news_) add(n.piece);
    return count;
}

}  // namespace aelyra::audio
