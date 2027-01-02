//! L'état du relais et ses décisions.
//!
//! Une tranche de voix suit toujours le même chemin : [`Relay::sound`] vérifie que cette personne a le droit de parler ainsi,
//! ici et maintenant ; [`Relay::remix`] dit qui l'entend et à quel volume ; la tournée la remet à chacun, puis elle disparaît.
//! Un réglage qui change vaut dès la tournée suivante, donc aussi pour les tranches déjà arrivées.
use crate::{
    Ms, receipt,
    rules::{Mode, Place, Rules},
};
use VoiceChannel::{Guild, Near, Party};
use aelyra_wire::*;
use aws_lc_rs::hmac;
use std::{
    collections::{BTreeSet, HashMap},
    sync::Arc,
};

pub type Seat = u32;

/// Une tournée au plus toutes les dix millisecondes : les voix arrivées ensemble repartent ensemble.
const TOUR: Ms = 10;
/// Sans nouvelle tranche depuis ce temps, la phrase est finie, même si sa fin s'est perdue en route.
const GAP: Ms = 300;
/// Une tranche dure vingt millisecondes. Elle en coûte dix-neuf, pour les horloges qui avancent.
const SLICE: Ms = 19;
/// Voix qu'un réseau qui se débouche peut livrer d'un coup. Plus vieille, elle ne vaudrait plus rien.
const RUSH: Ms = 500;
/// Une position plus vieille ne dit plus où se trouve quelqu'un.
const STALE: Ms = 2000;
/// Les murs se redemandent à ce rythme, et seulement entre une voix et ceux qu'elle peut atteindre. Si personne n'a bougé d'un
/// pas, seule une porte a pu changer : quatre fois moins souvent.
const LOOK: Ms = 500;
const STEP: f64 = 0.5;
/// Une question à la fois. Sans réponse après ce temps, elle s'est perdue, ou la zone est débordée.
const RETRY: Ms = 2000;
/// Une voix que l'on entend déjà garde ce temps au plus les murs d'il y a quelques pas.
const HOLD: Ms = 3000;
/// Un compte de murs s'oublie après ce temps.
const KEEP: Ms = 30_000;
/// Un numéro de voix ne désigne pas quelqu'un d'autre avant ce délai.
const REST: Ms = 30_000;
/// Phrases nouvelles d'une même personne : cinq d'avance, puis une par cinquième de seconde. Chacune oblige à revoir tous ceux
/// d'alentour : un jeu modifié qui en ouvrirait une à chaque tranche le ferait payer à tout le monde.
const BREATH: Ms = 200;
const QUICK: Ms = 5 * BREATH;
/// Octets d'un message : avec l'en-tête et le sceau, il passe entier dans le plus petit paquet IPv6 (1280 octets).
const ROOM: usize = 1180;
const CLIPS: usize = 12;
const PAIRS: usize = 64;

#[derive(Debug)]
pub enum Event {
    Realm(VoiceDown),
    /// Le lien avec le Royaume est perdu : plus personne ne dirait qui bloque qui. Toutes les places se ferment.
    Lost,
    /// Message d'une personne ou d'une zone, dont le sceau est vérifié. `lost` : part de ses paquets perdus en route, sur 255.
    Talk {
        seat: Seat,
        msg: TalkUp,
        lost: u8,
    },
    Post {
        seat: Seat,
        msg: PostUp,
    },
    Tick,
}

#[derive(Clone, Debug, PartialEq)]
pub enum Action {
    /// Une place s'ouvre ou se ferme : la coquille accepte, ou oublie, ce qui est scellé avec cette clé. `post` : celle d'un
    /// serveur de zone, qui a bien plus à dire qu'une personne.
    Open {
        seat: Seat,
        key: [u8; 32],
        post: bool,
    },
    Close {
        seat: Seat,
    },
    Talk {
        seat: Seat,
        msg: TalkDown,
    },
    Post {
        seat: Seat,
        msg: PostDown,
    },
}

/// Ceux entre qui un canal s'entend.
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
enum Circle {
    Scene(u64),
    Party(u64),
    Guild(Arc<str>),
}
#[derive(Default)]
struct Round {
    people: Vec<usize>,
    voices: Vec<usize>,
}

#[derive(Clone, Copy, Debug)]
struct Spot {
    at: [f64; 3],
    told: Ms,
}
struct Talk {
    channel: VoiceChannel,
    mode: VoiceMode,
    since: Ms,
    last: Ms,
    /// Numéro de sa première tranche, dans le compte de son jeu, puis dans celui que reçoivent les autres.
    first: u16,
    base: u64,
    /// La dernière tranche est arrivée : la phrase se ferme après la tournée qui la remet.
    over: bool,
}
struct Clip {
    at: u16,
    end: bool,
    opus: Vec<u8>,
}
/// Une voix que cette personne entend en ce moment.
struct Heard {
    from: usize,
    who: Arc<str>,
    channel: VoiceChannel,
    mode: VoiceMode,
    gain: f64,
    number: u8,
    sent: u32,
    at: u16,
    ended: bool,
}
struct Found {
    from: usize,
    channel: VoiceChannel,
    gain: f64,
}

struct Person {
    seat: Seat,
    key: [u8; 32],
    who: Arc<str>,
    // Ce que dit le Royaume. Les comptes ne sont que des nombres.
    account: u64,
    open: [bool; 3],
    ties: Bonds,
    foes: bool,
    silent: Ms,
    post: Seat,
    epoch: u64,
    place: Place,
    muted: BTreeSet<u64>,
    blocked: BTreeSet<u64>,
    circles: [Option<Circle>; 3],
    // Ce que dit la zone, puis son jeu.
    spot: Option<Spot>,
    ears: u8,
    talk: Option<Talk>,
    seen: Window,
    /// Jusqu'où la voix reçue remplit le temps. Trop loin devant, ce n'est plus quelqu'un qui parle.
    filled: Ms,
    /// Jusqu'où ses phrases remplissent ce qu'on lui accorde, puis le premier numéro jamais remis à personne.
    phrases: Ms,
    given: u64,
    fresh: Vec<Clip>,
    held: VoiceHeld,
    held_at: Ms,
    told: VoiceHeld,
    t: u16,
    lost: u8,
    // Ce qu'elle entend, et les numéros des voix qui viennent de se taire.
    mix: Vec<Heard>,
    ends: Vec<(u8, u16)>,
    rest: Vec<(Arc<str>, u8, Ms)>,
    next: u8,
    dirty: bool,
    hearing: bool,
}
impl Person {
    fn here(&self, now: Ms) -> Option<[f64; 3]> {
        self.spot.filter(|s| now <= s.told + STALE).map(|s| s.at)
    }
    fn listens(&self, channel: VoiceChannel) -> Option<&Circle> {
        let wants = self.ears & (1 << channel as u8) != 0 && self.open[channel as usize];
        self.circles[channel as usize].as_ref().filter(|_| wants)
    }
    /// Couper vaut pour celle qui coupe, bloquer pour les deux, sur tous les canaux, et quel que soit le personnage.
    fn accepts(&self, him: &Person) -> bool {
        !self.muted.contains(&him.account) && !self.blocked.contains(&him.account) && !him.blocked.contains(&self.account)
    }
    /// Un numéro pour cette voix : le sien si elle vient de parler, sinon un qui a eu le temps de se faire oublier.
    fn number(&mut self, who: &str, now: Ms) -> u8 {
        self.rest.retain(|(_, _, at)| now < at + REST);
        if let Some(i) = self.rest.iter().position(|(w, _, _)| **w == *who) {
            return self.rest.swap_remove(i).1;
        }
        for _ in 0..=u8::MAX {
            let n = self.next;
            self.next = n.wrapping_add(1);
            if self.rest.iter().all(|r| r.1 != n) && self.mix.iter().all(|h| h.number != n) {
                return n;
            }
        }
        self.next // deux cent cinquante-six voix en trente secondes : le nom envoyé avec la voix lève le doute
    }
}
/// Vrai si rien ne les protège l'un de l'autre là où on se bat entre joueurs : `Truces.opponents`.
fn opponents(a: &Person, b: &Person, realm: Ms) -> bool {
    let open = |at: Ms| at != 0 && realm >= at;
    let party = a.ties.party != 0 && a.ties.party == b.ties.party;
    let guild = !a.ties.guild.is_empty() && a.ties.guild == b.ties.guild;
    (a.place.consent || b.place.consent)
        && (!party || open(a.ties.party_open_ms) && open(b.ties.party_open_ms))
        && (!guild || open(a.ties.guild_open_ms) && open(b.ties.guild_open_ms))
}

/// Vrai si `a` vient après `b`, même quand le compte est revenu à zéro entre les deux.
fn after(a: u16, b: u16) -> bool {
    a.wrapping_sub(b) as i16 > 0
}
/// Tranches déjà reçues : chacune compte une fois, même envoyée deux fois. Leur numéro ne recule jamais, d'une phrase à l'autre.
#[derive(Default)]
struct Window {
    top: u16,
    bits: u64,
}
impl Window {
    /// Une tranche de cette phrase finie, arrivée après sa fin.
    fn late(&self, at: u16) -> bool {
        self.bits != 0 && !after(at, self.top)
    }
    fn fresh(&mut self, at: u16) -> bool {
        let ahead = at.wrapping_sub(self.top) as i16;
        if self.bits == 0 || ahead > 0 {
            self.bits = if self.bits == 0 || ahead >= 64 { 1 } else { self.bits << ahead | 1 };
            self.top = at;
            return true;
        }
        let bit = 1u64.checked_shl(-(ahead as i32) as u32).unwrap_or(0);
        let new = bit != 0 && self.bits & bit == 0;
        self.bits |= bit;
        new
    }
}

#[derive(Default)]
struct Watch {
    key: [u8; 32],
    /// Cette zone sait compter les murs.
    sees: bool,
    asks: Vec<VoicePair>,
}
/// Les murs entre deux personnes. Seule leur zone sait les compter, et sa réponse ne vaut que pour là où elles étaient. Tant
/// qu'on ne sait pas, on n'entend pas : ni la voix, ni le nom, ni le reçu.
#[derive(Default)]
struct Wall {
    count: u8,
    at: [[f64; 3]; 2],
    /// Dernière question, dernière réponse. Zéro : jamais.
    asked: Ms,
    told: Ms,
}
impl Wall {
    /// Ce compte a été fait là où elles sont encore.
    fn here(&self, at: &[[f64; 3]; 2]) -> bool {
        self.told != 0 && self.at.iter().zip(at).all(|(old, new)| between(*old, *new) <= STEP)
    }
    /// Le compte, s'il vaut encore, et s'il faut le redemander. `heard` : cette voix s'entend déjà, marcher ne la coupe pas.
    fn read(&self, at: &[[f64; 3]; 2], heard: bool, now: Ms) -> (Option<u8>, bool) {
        let here = self.here(at);
        let known = here || heard && self.told != 0 && now <= self.told + HOLD;
        let wait = match (self.told < self.asked, known) {
            (true, _) => RETRY,
            (_, false) => 0,
            _ => LOOK * if here { 4 } else { 1 },
        };
        (known.then_some(self.count), self.asked == 0 || now >= self.asked + wait)
    }
}
struct Shout {
    since: Ms,
    over: bool,
    /// Au moins un mot en est parti.
    said: bool,
}

/// Des nombres, jamais des noms.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Tally {
    pub sounds: u64,
    /// Tranches retenues par une règle : cri trop long, voix coupée, personne nulle part.
    pub held: u64,
    /// Tranches qui ne sont pas du son comme le jeu en produit, ou qui vont plus vite que le temps.
    pub odd: u64,
    pub clips: u64,
    pub phrases: u64,
    pub looks: u64,
}

pub struct Relay {
    rules: Rules,
    now: Ms,
    /// Heure du Royaume moins la nôtre.
    ahead: i64,
    proof: hmac::Key,
    people: Vec<Option<Box<Person>>>,
    free: Vec<usize>,
    seats: HashMap<Seat, usize>,
    names: HashMap<Arc<str>, usize>,
    epochs: HashMap<u64, usize>,
    posts: HashMap<Seat, Watch>,
    circles: HashMap<Circle, Round>,
    walls: HashMap<(u64, u64), Wall>,
    /// Survit à une reconnexion : changer de place ne rend pas son souffle.
    shouts: HashMap<Arc<str>, Shout>,
    // Ce qui attend la prochaine tournée.
    dirty: Vec<usize>,
    talking: Vec<usize>,
    hearing: Vec<usize>,
    news: Vec<usize>,
    work: bool,
    toured: Ms,
    swept: Ms,
    pub tally: Tally,
}

/// Vingt millisecondes d'Opus, une seule trame, une seule voix (RFC 6716, tableau 2). Le relais n'ouvre pas le son, mais il refuse
/// de remettre à quelqu'un ce qu'un jeu honnête n'envoie jamais : durées longues, trames groupées, bourrage.
fn plain(opus: &[u8]) -> bool {
    opus.first().is_some_and(|toc| toc & 0b111 == 0 && matches!(toc >> 3, 1 | 5 | 9 | 13 | 15 | 19 | 23 | 27 | 31))
}

/// Volume dû à la seule distance, arrondi comme en Python : `Voice._loud`.
fn loud(mode: &Mode, mult: f64, far: f64) -> f64 {
    let (reach, full) = (mode.reach * mult, mode.full * mult);
    if far <= full {
        1.0
    } else if far < reach {
        round(((reach - far) / (reach - full)).powi(2))
    } else {
        0.0 // une distance illisible n'est jamais plus petite
    }
}
fn round(x: f64) -> f64 {
    (x * 1e4).round_ties_even() / 1e4
}
fn between(a: [f64; 3], b: [f64; 3]) -> f64 {
    (a[0] - b[0]).hypot(a[1] - b[1]).hypot(a[2] - b[2])
}

impl Relay {
    pub fn new(rules: Rules) -> Self {
        Self {
            rules,
            now: 0,
            ahead: 0,
            proof: receipt::key(&[0; 32]),
            people: vec![],
            free: vec![],
            seats: HashMap::new(),
            names: HashMap::new(),
            epochs: HashMap::new(),
            posts: HashMap::new(),
            circles: HashMap::new(),
            walls: HashMap::new(),
            shouts: HashMap::new(),
            dirty: vec![],
            talking: vec![],
            hearing: vec![],
            news: vec![],
            work: false,
            toured: 0,
            swept: 0,
            tally: Tally::default(),
        }
    }
    fn person(&self, ix: usize) -> Option<&Person> {
        self.people.get(ix)?.as_deref()
    }
    fn person_mut(&mut self, ix: usize) -> Option<&mut Person> {
        self.people.get_mut(ix)?.as_deref_mut()
    }
    fn realm(&self) -> Ms {
        self.now.saturating_add_signed(self.ahead)
    }
    pub fn people(&self) -> usize {
        self.seats.len()
    }
    pub fn talking(&self) -> usize {
        self.talking.len()
    }
    /// Ce qu'entend cette personne : la voix, son canal, son volume. Pour les essais et la comparaison avec Python.
    pub fn mix(&self, who: &str) -> Vec<(&str, VoiceChannel, f64)> {
        let me = self.names.get(who).and_then(|ix| self.person(*ix));
        me.map(|p| p.mix.iter().map(|h| (&*h.who, h.channel, h.gain)).collect()).unwrap_or_default()
    }

    /// Prochaine heure où quelque chose doit se faire, même si personne n'écrit.
    pub fn deadline(&self) -> Option<Ms> {
        let sweep = (!self.talking.is_empty()).then_some(self.swept + self.rules.update);
        self.work.then_some(self.toured + TOUR).into_iter().chain(sweep).min()
    }

    // -- entrée unique ---------------------------------------------------------------
    pub fn handle(&mut self, now: Ms, event: Event, out: &mut Vec<Action>) {
        self.now = self.now.max(now);
        if self.deadline().is_some_and(|at| at <= self.now) {
            self.tour(out);
        }
        match event {
            Event::Realm(msg) => self.from_realm(msg, out),
            Event::Lost => self.lost(out),
            Event::Talk { seat, msg, lost } => {
                let Some(&ix) = self.seats.get(&seat) else { return };
                match msg {
                    TalkUp::Pulse { t, ears, token: _ } => self.pulse(ix, t, ears, lost, out),
                    TalkUp::Sound { at, channel, mode, end, opus, before } => {
                        let mode = if channel == Near { mode } else { VoiceMode::Speech }; // un canal se parle toujours pareil
                        // Une autre phrase commence avant que la tournée ait remis la fin de celle-ci : elle part d'abord, à ceux
                        // qui l'écoutaient. Mêlées, la fin d'un mot dit tout près irait à toute la guilde.
                        let other = |p: &Person| !p.fresh.is_empty() && p.talk.as_ref().is_some_and(|t| t.over || (t.channel, t.mode) != (channel, mode));
                        if self.now > self.toured && self.person(ix).is_some_and(other) {
                            self.tour(out);
                        }
                        self.sound(ix, at, channel, mode, end, opus, before);
                    }
                }
            }
            Event::Post { seat, msg } => match msg {
                PostUp::Pulse { .. } => {}
                PostUp::Spots { sees, rows } => self.spots(seat, sees, rows),
                PostUp::Walls { rows } => self.counted(seat, rows),
            },
            Event::Tick => {}
        }
    }

    // -- le Royaume --------------------------------------------------------------------
    fn from_realm(&mut self, msg: VoiceDown, out: &mut Vec<Action>) {
        match msg {
            VoiceDown::Hello { server_ms, proof, contract: _ } => {
                self.lost(out);
                self.set_clock(server_ms);
                self.proof = receipt::key(&proof);
            }
            VoiceDown::Away { .. } => self.lost(out),
            VoiceDown::Beat { server_ms, n: _ } => self.set_clock(server_ms),
            VoiceDown::Person { .. } => self.told(msg, out),
            VoiceDown::Post { seat, key } => {
                if self.posts.get(&seat).is_none_or(|w| w.key != key) {
                    self.leave(seat, out);
                    self.posts.insert(seat, Watch { key, ..Watch::default() });
                    out.push(Action::Open { seat, key, post: true });
                }
            }
            VoiceDown::Leave { seat } => self.leave(seat, out),
        }
    }
    fn set_clock(&mut self, server_ms: Ms) {
        self.ahead = server_ms as i64 - self.now as i64;
    }
    fn lost(&mut self, out: &mut Vec<Action>) {
        for seat in self.seats.keys().chain(self.posts.keys()).copied().collect::<BTreeSet<_>>() {
            self.leave(seat, out);
        }
        self.walls.clear();
    }

    /// Tout ce que le relais doit savoir de quelqu'un, dit d'un seul coup : rien ne vaut à moitié entre deux messages.
    fn told(&mut self, msg: VoiceDown, out: &mut Vec<Action>) {
        let VoiceDown::Person { seat, key, who, account, open, ties, foes, silent_ms, post, epoch, scene, zone, muted, blocked } = msg else { return };
        let same = self.seats.get(&seat).and_then(|ix| self.person(*ix)).is_some_and(|p| *p.who == *who && p.key == key);
        if !same {
            self.leave(seat, out);
            if let Some(other) = self.names.get(who.as_str()).and_then(|ix| self.person(*ix)).map(|p| p.seat) {
                self.leave(other, out); // une seule place par personne
            }
            self.sit(seat, key, who.into());
            out.push(Action::Open { seat, key, post: false });
        }
        let Some(&ix) = self.seats.get(&seat) else { return };
        let place = self.rules.zones.get(&zone).copied().unwrap_or(self.rules.unknown);
        let guild = (!ties.guild.is_empty()).then(|| Circle::Guild(ties.guild.as_str().into()));
        let circles = [(post != 0).then_some(Circle::Scene(scene)), (ties.party != 0).then_some(Circle::Party(ties.party)), guild];
        self.shift(ix, circles);
        let Some(p) = self.person_mut(ix) else { return };
        let old = (p.post, p.epoch);
        (p.open, p.ties, p.foes, p.silent) = ([open.near, open.party, open.guild], ties, foes, silent_ms);
        (p.post, p.epoch, p.place) = (post, epoch, place);
        (p.account, p.muted, p.blocked) = (account, muted.into_iter().collect(), blocked.into_iter().collect());
        if old != (post, epoch) {
            p.spot = None; // la zone qui la tient maintenant dira où elle est
            if old.0 != 0 {
                self.epochs.remove(&old.1);
            }
            if post != 0 {
                self.epochs.insert(epoch, ix);
            }
        }
        if self.person(ix).is_some_and(|p| p.talk.as_ref().is_some_and(|t| !p.open[t.channel as usize])) {
            self.hush(ix); // un permis retiré vaut aussi en pleine phrase
        }
        self.mark(ix);
        self.mark_hearers(ix);
    }
    fn sit(&mut self, seat: Seat, key: [u8; 32], who: Arc<str>) {
        let person = Box::new(Person {
            seat,
            key,
            who: who.clone(),
            account: 0,
            open: [false; 3],
            ties: Bonds { party: 0, leads: false, guild: String::new(), party_open_ms: 0, guild_open_ms: 0, voice: true },
            foes: false,
            silent: 0,
            post: 0,
            epoch: 0,
            place: self.rules.unknown,
            muted: BTreeSet::new(),
            blocked: BTreeSet::new(),
            circles: [None, None, None],
            spot: None,
            ears: 0, // rien n'est envoyé tant que son jeu n'a pas dit ce qu'il veut entendre
            talk: None,
            seen: Window::default(),
            filled: 0,
            phrases: 0,
            given: 0,
            fresh: vec![],
            held: VoiceHeld::Free,
            held_at: 0,
            told: VoiceHeld::Free,
            t: 0,
            lost: 0,
            mix: vec![],
            ends: vec![],
            rest: vec![],
            next: 0,
            dirty: false,
            hearing: false,
        });
        let ix = self.free.pop().unwrap_or_else(|| {
            self.people.push(None);
            self.people.len() - 1
        });
        self.people[ix] = Some(person);
        self.seats.insert(seat, ix);
        self.names.insert(who, ix);
    }
    fn leave(&mut self, seat: Seat, out: &mut Vec<Action>) {
        if self.posts.remove(&seat).is_some() {
            out.push(Action::Close { seat });
            // Plus personne ne dit où sont ceux qu'elle tenait : ils ne sont plus nulle part, et ceux qui les entendaient sont revus.
            for ix in 0..self.people.len() {
                if let Some(p) = self.person_mut(ix).filter(|p| p.post == seat) {
                    p.spot = None;
                    self.mark(ix);
                }
            }
        }
        let Some(ix) = self.seats.remove(&seat) else { return };
        self.hush(ix); // ceux qui l'entendaient seront revus avant la prochaine tranche
        self.shift(ix, [None, None, None]);
        if let Some(p) = self.people[ix].take() {
            self.names.remove(&p.who);
            if p.post != 0 {
                self.epochs.remove(&p.epoch);
            }
        }
        for list in [&mut self.dirty, &mut self.hearing, &mut self.news] {
            list.retain(|other| *other != ix);
        }
        self.free.push(ix);
        out.push(Action::Close { seat });
    }
    /// Change les cercles de quelqu'un. Une phrase dans un cercle quitté s'arrête aussitôt.
    fn shift(&mut self, ix: usize, to: [Option<Circle>; 3]) {
        for (i, new) in to.into_iter().enumerate() {
            let Some(p) = self.person_mut(ix) else { return };
            if p.circles[i] == new {
                continue;
            }
            if p.talk.as_ref().is_some_and(|t| t.channel as usize == i) {
                self.hush(ix);
            }
            let Some(p) = self.person_mut(ix) else { return };
            if let Some(old) = std::mem::replace(&mut p.circles[i], new.clone())
                && let Some(round) = self.circles.get_mut(&old)
            {
                round.people.retain(|other| *other != ix);
                if round.people.is_empty() {
                    self.circles.remove(&old);
                }
            }
            if let Some(new) = new {
                self.circles.entry(new).or_default().people.push(ix);
            }
        }
    }

    // -- les zones -----------------------------------------------------------------------
    fn spots(&mut self, seat: Seat, sees: bool, rows: Vec<VoiceSpot>) {
        let Some(watch) = self.posts.get_mut(&seat) else { return };
        watch.sees = sees;
        let now = self.now;
        for VoiceSpot { epoch, x, y, z } in rows {
            // Une zone ne parle que de ceux que le Royaume lui confie, sous l'époque en cours. Un serveur figé puis réveillé ne
            // place donc personne.
            let Some(&ix) = self.epochs.get(&epoch) else { continue };
            let Some(p) = self.person_mut(ix).filter(|p| p.post == seat) else { continue };
            let at = [x as f64, y as f64, z as f64];
            let moved = p.here(now) != Some(at);
            p.spot = Some(Spot { at, told: now });
            if moved {
                let circle = self.person(ix).and_then(|p| p.circles[Near as usize].as_ref());
                if circle.and_then(|c| self.circles.get(c)).is_some_and(|r| !r.voices.is_empty()) {
                    self.mark(ix);
                }
                if self.person(ix).and_then(|p| p.talk.as_ref()).is_some_and(|t| t.channel == Near) {
                    self.mark_hearers(ix);
                }
            }
        }
    }
    fn counted(&mut self, seat: Seat, rows: Vec<VoiceWall>) {
        let now = self.now;
        for VoiceWall { a, b, walls } in rows {
            let pair = (a.min(b), a.max(b));
            let held = |e: u64| {
                let ix = *self.epochs.get(&e)?;
                Some((ix, self.person(ix).filter(|p| p.post == seat)?.here(now)?))
            };
            let (Some((one, here)), Some((two, there))) = (held(pair.0), held(pair.1)) else { continue };
            // Seulement ce que nous avons demandé : une réponse ne crée rien.
            let Some(w) = self.walls.get_mut(&pair) else { continue };
            let at = [here, there];
            let news = w.count != walls || !w.here(&at);
            (w.count, w.at, w.told) = (walls, at, now.max(1));
            if news {
                self.mark(one);
                self.mark(two);
            }
        }
    }

    // -- les jeux ------------------------------------------------------------------------
    fn pulse(&mut self, ix: usize, t: u16, ears: u8, lost: u8, out: &mut Vec<Action>) {
        let now = self.now;
        let Some(p) = self.person_mut(ix) else { return };
        let changed = std::mem::replace(&mut p.ears, ears) != ears;
        if now > p.held_at + 1000 {
            p.held = VoiceHeld::Free;
        }
        (p.t, p.lost, p.told) = (t, lost, p.held);
        out.push(Action::Talk { seat: p.seat, msg: TalkDown::Pulse { t, lost, held: p.held } });
        if changed {
            self.mark(ix);
        }
    }

    fn sound(&mut self, ix: usize, at: u16, channel: VoiceChannel, mode: VoiceMode, end: bool, opus: Vec<u8>, before: Vec<u8>) {
        let now = self.now;
        self.tally.sounds += 1;
        let Some(p) = self.person(ix) else { return };
        if ![&opus, &before].into_iter().all(|o| o.is_empty() || plain(o)) {
            self.tally.odd += 1;
            return;
        }
        // Une tranche d'avant la phrase en cours, une tranche en retard ou une fin seule n'ouvrent pas une phrase de plus.
        let (open, empty, late) = (p.talk.as_ref().filter(|t| !t.over), opus.is_empty() && before.is_empty(), p.seen.late(at));
        if open.map_or(late, |t| after(t.first, at) || empty && !end && late) {
            return;
        }
        // Une tranche vide annonce une phrase : la touche vient de descendre, le micro s'ouvre encore. Son jeu apprend tout de suite
        // si elle est permise, et la zone compte les murs avant le premier mot. Personne n'entend encore rien.
        let held = (open.is_some() || !(empty && end)).then(|| self.admit(ix, channel, mode, if before.is_empty() { at } else { at.wrapping_sub(1) }));
        let loud = self.rules.modes[mode as usize].cooldown > 0;
        if (end || loud)
            && let Some(p) = self.people.get_mut(ix).and_then(Option::as_deref_mut)
            && let Some(shout) = self.shouts.get_mut(&p.who)
        {
            shout.over |= end; // la touche est relâchée, même si le cri ne portait plus
            if loud && !empty && !shout.said && held == Some(VoiceHeld::Free) {
                // Un cri commence à son premier mot : ni un micro lent, ni une touche effleurée ne coûtent son souffle.
                (shout.since, shout.said) = (now, true);
                if let Some(talk) = &mut p.talk {
                    talk.since = now;
                }
            }
        }
        if empty && end && held == Some(VoiceHeld::Free) && self.person(ix).is_some_and(|p| p.talk.as_ref().is_some_and(|t| t.base == p.given)) {
            return self.hush(ix); // elle n'a rien dit : personne ne l'apprend
        }
        let (Some(held), Some(p)) = (held, self.people.get_mut(ix).and_then(Option::as_deref_mut)) else { return };
        (p.held, p.held_at) = (held, now);
        let news = p.told != held;
        if held == VoiceHeld::Free {
            let (first, base) = p.talk.as_ref().map_or((at, 0), |t| (t.first, t.base));
            // La tranche d'avant voyage deux fois : perdue seule, elle arrive avec celle-ci.
            for (at, end, opus) in [(at.wrapping_sub(1), false, before), (at, end, opus)] {
                if (end || !opus.is_empty()) && p.seen.fresh(at) {
                    if p.filled > now + RUSH {
                        self.tally.odd += 1; // plus de voix que de temps : chacun de ses auditeurs la recevrait
                        continue;
                    }
                    p.filled = p.filled.max(now) + SLICE;
                    let at = base + at.wrapping_sub(first) as u64;
                    p.given = p.given.max(at + 1);
                    p.fresh.push(Clip { at: at as u16, end, opus });
                    self.work = true;
                }
            }
            if let Some(talk) = p.talk.as_mut().filter(|_| end) {
                talk.over = true;
            }
        } else {
            self.tally.held += 1;
            self.hush(ix);
        }
        if news {
            self.news.push(ix);
            self.work = true;
        }
    }

    /// Cette personne peut-elle parler ainsi, ici et maintenant ? Si oui, sa phrase est ouverte.
    fn admit(&mut self, ix: usize, channel: VoiceChannel, mode: VoiceMode, first: u16) -> VoiceHeld {
        let (now, realm) = (self.now, self.realm());
        let Some(p) = self.people.get(ix).and_then(Option::as_deref) else { return VoiceHeld::Closed };
        if !p.open[channel as usize] {
            return VoiceHeld::Closed;
        }
        if p.circles[channel as usize].is_none() {
            return if channel == Near { VoiceHeld::Nowhere } else { VoiceHeld::Alone };
        }
        let (rule, mut since) = (self.rules.modes[mode as usize], now);
        if channel == Near {
            if realm < p.silent {
                return VoiceHeld::Silenced;
            }
            if p.here(now).is_none() {
                return VoiceHeld::Nowhere;
            }
            if rule.cooldown > 0 {
                match self.shouts.get(&p.who) {
                    _ if !p.place.shout => return VoiceHeld::Place,
                    Some(s) if s.said && !s.over && now <= s.since + rule.longest => since = s.since, // le même cri, après un trou du réseau
                    Some(s) if s.said && now < s.since + rule.cooldown => return VoiceHeld::Breath,
                    _ => {
                        self.shouts.insert(p.who.clone(), Shout { since: now, over: false, said: false });
                    }
                }
            }
        }
        if rule.cooldown == 0
            && let Some(shout) = self.shouts.get_mut(&p.who)
        {
            shout.over = true; // parler autrement termine un cri
        }
        if let Some(talk) = self.person_mut(ix).and_then(|p| p.talk.as_mut()).filter(|t| t.channel == channel && t.mode == mode && !t.over) {
            talk.last = now;
            return VoiceHeld::Free;
        }
        if let Some(p) = self.person_mut(ix) {
            if p.phrases > now + QUICK - BREATH {
                return VoiceHeld::Breath;
            }
            p.phrases = p.phrases.max(now) + BREATH;
        }
        self.hush(ix);
        let Some(p) = self.person_mut(ix) else { return VoiceHeld::Closed };
        // Ce que reçoivent les autres se numérote à l'heure du relais, sans jamais reculer. Le compte de son jeu, lui, avance aussi
        // quand elle parle à son groupe : il dirait à n'importe quel voisin combien de temps.
        p.given = p.given.max(now / 20 + 1);
        p.talk = Some(Talk { channel, mode, since, last: now, first, base: p.given, over: false });
        if let Some(round) = p.circles[channel as usize].clone().and_then(|c| self.circles.get_mut(&c)) {
            round.voices.push(ix);
        }
        self.talking.push(ix);
        self.tally.phrases += 1;
        self.mark_hearers(ix);
        VoiceHeld::Free
    }
    /// Ferme la phrase en cours. Ce qui n'a pas encore été remis ne le sera jamais : la phrase suivante a d'autres auditeurs.
    fn hush(&mut self, ix: usize) {
        self.mark_hearers(ix);
        let Some(p) = self.person_mut(ix) else { return };
        p.fresh.clear();
        let Some(talk) = p.talk.take() else { return };
        if let Some(round) = p.circles[talk.channel as usize].clone().and_then(|c| self.circles.get_mut(&c)) {
            round.voices.retain(|other| *other != ix);
        }
        self.talking.retain(|other| *other != ix);
    }
    fn mark(&mut self, ix: usize) {
        if let Some(p) = self.person_mut(ix).filter(|p| !p.dirty) {
            p.dirty = true;
            self.dirty.push(ix);
            self.work = true;
        }
    }
    /// Tous ceux qui pourraient entendre la phrase en cours de cette personne.
    fn mark_hearers(&mut self, ix: usize) {
        let circle = self.person(ix).and_then(|p| p.circles[p.talk.as_ref()?.channel as usize].as_ref());
        for ix in circle.and_then(|c| self.circles.get(c)).map(|r| r.people.clone()).unwrap_or_default() {
            self.mark(ix);
        }
    }

    // -- la tournée ----------------------------------------------------------------------
    fn tour(&mut self, out: &mut Vec<Action>) {
        self.toured = self.now;
        self.work = false;
        if self.now >= self.swept + self.rules.update {
            self.sweep();
        }
        for ix in std::mem::take(&mut self.dirty) {
            self.remix(ix);
        }
        self.deliver(out);
        for ix in self.talking.clone() {
            let Some(p) = self.person_mut(ix) else { continue };
            p.fresh.clear();
            if p.talk.as_ref().is_some_and(|t| t.over) {
                self.hush(ix);
            }
        }
        for (seat, watch) in &mut self.posts {
            self.tally.looks += watch.asks.len() as u64;
            out.extend(watch.asks.chunks(PAIRS).map(|pairs| Action::Post { seat: *seat, msg: PostDown::Look { pairs: pairs.to_vec() } }));
            watch.asks.clear();
        }
        for ix in std::mem::take(&mut self.news) {
            if let Some(p) = self.person_mut(ix).filter(|p| p.told != p.held) {
                p.told = p.held;
                out.push(Action::Talk { seat: p.seat, msg: TalkDown::Pulse { t: p.t, lost: p.lost, held: p.held } });
            }
        }
    }

    /// Quatre fois par seconde, tout ce que le temps seul a pu changer : phrases sans suite, positions trop vieilles, cris
    /// trop longs, coupures finies, protections de groupe tombées.
    fn sweep(&mut self) {
        let now = self.now;
        self.swept = now;
        for ix in self.talking.clone() {
            if self.person(ix).and_then(|p| p.talk.as_ref()).is_none_or(|t| now > t.last + GAP) {
                self.hush(ix);
            } else {
                self.mark_hearers(ix);
            }
        }
        let rest = self.rules.modes.iter().map(|m| m.cooldown).max().unwrap_or(0);
        self.shouts.retain(|_, s| now < s.since + rest);
        self.walls.retain(|_, w| now < w.asked + KEEP);
    }

    /// Refait la liste des voix qu'entend cette personne.
    fn remix(&mut self, ix: usize) {
        let Some(mut me) = self.people.get_mut(ix).and_then(Option::take) else { return };
        me.dirty = false;
        let mut left = std::mem::take(&mut me.mix);
        for Found { from, channel, gain } in self.choose(&me, &left) {
            let Some(him) = self.person(from) else { continue };
            let (who, mode) = (him.who.clone(), him.talk.as_ref().map_or(VoiceMode::Speech, |t| t.mode));
            let known = left.iter().position(|h| h.who == who).map(|i| left.swap_remove(i));
            let mut heard =
                known.unwrap_or_else(|| Heard { from, who: who.clone(), channel, mode, gain, number: me.number(&who, self.now), sent: 0, at: 0, ended: true });
            if (heard.channel, heard.mode) != (channel, mode) {
                heard.sent = 0; // le jeu doit apprendre que cette voix a changé
            }
            (heard.from, heard.channel, heard.mode, heard.gain) = (from, channel, mode, gain);
            me.mix.push(heard);
        }
        for h in left {
            if !h.ended {
                me.ends.push((h.number, h.at.wrapping_add(1))); // plus rien ne viendra : son jeu n'a pas à le deviner
            }
            me.rest.push((h.who, h.number, self.now));
        }
        if !me.hearing && !(me.mix.is_empty() && me.ends.is_empty()) {
            me.hearing = true;
            self.hearing.push(ix);
        }
        self.people[ix] = Some(me);
    }

    /// Les voix qu'une personne doit entendre, dans l'ordre où elles comptent : `Voice.mix`, en Python, sert de référence.
    fn choose(&mut self, me: &Person, kept: &[Heard]) -> Vec<Found> {
        let (now, realm, most) = (self.now, self.realm(), self.rules.speakers_max);
        let Self { rules, people, circles, walls, posts, .. } = self;
        let voices = |channel| me.listens(channel).and_then(|c| circles.get(c)).map(|r| r.voices.as_slice()).unwrap_or_default();
        let him = |ix: usize| people.get(ix).and_then(Option::as_deref).and_then(|p| Some((p, p.talk.as_ref()?)));

        // Groupe, puis guilde : ni distance, ni mur. Qui a commencé à parler garde la parole. Quelques places restent toujours à
        // celles d'autour : une guilde bavarde ne couvre pas la personne qu'on a devant soi.
        let (mut found, together) = (vec![], most - rules.near_min);
        for channel in [Party, Guild] {
            let mut rows: Vec<(Ms, &str, usize)> =
                voices(channel).iter().filter_map(|&ix| him(ix).filter(|(p, _)| me.accepts(p)).map(|(p, t)| (t.since, &*p.who, ix))).collect();
            rows.sort_unstable();
            rows.truncate(together - found.len());
            found.extend(rows.into_iter().map(|(_, _, from)| Found { from, channel, gain: 1.0 }));
        }

        // Autour : les plus fortes. Les murs coûtent cher à la zone : on ne les regarde que pour ce qui peut encore compter.
        struct Row<'a> {
            rank: f64,
            far: f64,
            who: &'a str,
            from: usize,
            gain: f64,
            /// Déjà parmi celles qu'on garde ; et un mot, au moins, en est parvenu.
            kept: bool,
            heard: bool,
            at: (u64, [f64; 3]),
        }
        let order = |a: &Row, b: &Row| b.rank.total_cmp(&a.rank).then(a.far.total_cmp(&b.far)).then(a.who.cmp(b.who));
        let rank = |gain: f64, kept: bool| gain * if kept { rules.hysteresis } else { 1.0 };
        let (Some(here), Some(watch), room) = (me.here(now), posts.get_mut(&me.post), most - found.len()) else { return found };
        let mut near: Vec<Row> = vec![];
        for &from in voices(Near) {
            let Some((p, talk)) = him(from) else { continue };
            let Some(there) = p.here(now) else { continue };
            let mode = &rules.modes[talk.mode as usize];
            let spent = mode.longest > 0 && (now > talk.since + mode.longest || !p.place.shout); // un cri trop long, ou en lieu sûr
            if spent || realm < p.silent || !me.accepts(p) || !(me.foes && p.foes) && opponents(me, p, realm) {
                continue;
            }
            let far = between(here, there);
            let gain = loud(mode, p.place.mult, far);
            if gain > rules.faintest {
                let old = kept.iter().find(|h| h.channel == Near && h.who == p.who);
                let (kept, heard) = (old.is_some(), old.is_some_and(|h| h.sent > 0));
                near.push(Row { rank: rank(gain, kept), far, who: &p.who, from, gain, kept, heard, at: (p.epoch, there) });
            }
        }
        near.sort_unstable_by(order);
        let (mut best, mut unsure): (Vec<Row>, _) = (vec![], 0);
        for mut row in near {
            if best.len() >= room && best.get(room.wrapping_sub(1)).is_none_or(|last| order(last, &row).is_lt()) {
                break; // même sans mur, celle-ci ne passerait pas devant les voix gardées
            }
            if watch.sees {
                let mine = (me.epoch, here);
                let ((a, one), (b, two)) = if mine.0 < row.at.0 { (mine, row.at) } else { (row.at, mine) };
                let wall = walls.entry((a, b)).or_default();
                let (count, ask) = wall.read(&[one, two], row.heard, now);
                unsure += count.is_none() as usize;
                // Dans une foule derrière des murs, les plus proches d'abord : jamais plus de questions ouvertes que de places.
                if ask && (count.is_some() || unsure <= most) {
                    wall.asked = now.max(1);
                    watch.asks.push(VoicePair { a, b });
                }
                let Some(count) = count else { continue };
                row.gain = round(row.gain * rules.wall_mult.powi(count.into()));
                row.rank = rank(row.gain, row.kept);
            }
            if row.gain > rules.faintest {
                best.insert(best.partition_point(|other| order(other, &row).is_lt()), row);
            }
        }
        best.truncate(room);
        found.extend(best.into_iter().map(|r| Found { from: r.from, channel: Near, gain: r.gain }));
        found
    }

    /// Remet à chacun les tranches qui viennent d'arriver, groupées dans un même paquet.
    fn deliver(&mut self, out: &mut Vec<Action>) {
        let realm = self.realm();
        let mut hearing = std::mem::take(&mut self.hearing);
        hearing.retain(|&ix| {
            let Some(mut me) = self.people.get_mut(ix).and_then(Option::take) else { return false };
            let mut pack = Pack { seat: me.seat, size: 0, clips: vec![], names: vec![], out };
            for (voice, at) in me.ends.drain(..) {
                pack.add(VoiceClip { voice, gain: 0, at, end: true, opus: vec![] }, None);
            }
            for h in &mut me.mix {
                let Some(him) = self.people.get(h.from).and_then(Option::as_deref) else { continue };
                for clip in &him.fresh {
                    // Le nom et le reçu, plusieurs fois au début au cas où un paquet se perd, puis toutes les dix secondes, et à la fin.
                    let name = (matches!(h.sent, 0 | 1 | 2 | 10 | 25) || h.sent % 500 == 0 || clip.end).then(|| VoiceName {
                        voice: h.number,
                        who: h.who.to_string(),
                        channel: h.channel,
                        mode: h.mode,
                        at_ms: realm,
                        proof: receipt::sign(&self.proof, &me.who, &h.who, realm, h.channel),
                    });
                    (h.sent, h.at, h.ended) = (h.sent + 1, clip.at, clip.end);
                    self.tally.clips += 1;
                    let gain = (h.gain.sqrt() * 255.0).round() as u8;
                    pack.add(VoiceClip { voice: h.number, gain, at: clip.at, end: clip.end, opus: clip.opus.clone() }, name);
                }
            }
            pack.send();
            me.hearing = !me.mix.is_empty();
            let keep = me.hearing;
            self.people[ix] = Some(me);
            keep
        });
        self.hearing = hearing;
    }

    /// Ce qui doit rester vrai à tout instant. Les essais le vérifient après chaque événement.
    pub fn audit(&self) -> Vec<String> {
        let mut bad = vec![];
        macro_rules! check {
            ($ok:expr, $($why:tt)*) => {
                if !$ok {
                    bad.push(format!($($why)*));
                }
            };
        }
        let flat = |list: &[usize]| list.iter().collect::<BTreeSet<_>>().len() == list.len();
        for (name, list) in [("à revoir", &self.dirty), ("qui parlent", &self.talking), ("qui entendent", &self.hearing)] {
            check!(flat(list) && list.iter().all(|ix| self.person(*ix).is_some()), "liste « {name} » fausse");
        }
        let seated = self.people.iter().flatten().count();
        check!(seated == self.seats.len() && seated == self.names.len() && self.people.len() == seated + self.free.len(), "places et noms ne s’accordent pas");
        for (ix, p) in self.people.iter().enumerate().filter_map(|(ix, p)| Some((ix, p.as_deref()?))) {
            let who = &p.who;
            check!(self.seats.get(&p.seat) == Some(&ix) && self.names.get(who) == Some(&ix), "{who} n’est pas à sa place");
            check!(p.post == 0 || self.epochs.get(&p.epoch) == Some(&ix), "{who} a une époque perdue");
            check!(p.dirty == self.dirty.contains(&ix), "{who} : à revoir, ou non ?");
            check!(p.talk.is_some() == self.talking.contains(&ix), "{who} : parle, ou non ?");
            check!(p.talk.is_some() || p.fresh.is_empty(), "{who} : des mots sans phrase");
            check!(p.mix.len() <= self.rules.speakers_max, "{who} entend trop de voix");
            for circle in p.circles.iter().flatten() {
                check!(self.circles.get(circle).is_some_and(|r| r.people.contains(&ix)), "{who} n’est pas dans son cercle");
            }
            if let Some(t) = &p.talk {
                let round = p.circles[t.channel as usize].as_ref().and_then(|c| self.circles.get(c));
                check!(round.is_some_and(|r| r.voices.contains(&ix)), "{who} parle hors de son cercle");
                check!(p.open[t.channel as usize], "{who} parle sur un canal fermé");
            }
            let numbers: BTreeSet<u8> = p.mix.iter().map(|h| h.number).chain(p.rest.iter().map(|r| r.1)).collect();
            check!(numbers.len() == p.mix.len() + p.rest.len(), "{who} : deux voix sous le même numéro");
            // Une liste à revoir le sera avant la prochaine tranche : elle seule peut être en retard.
            for h in p.mix.iter().filter(|_| !p.dirty) {
                let ok = self.person(h.from).is_some_and(|him| him.who == h.who && him.talk.is_some() && p.accepts(him));
                check!(ok && p.listens(h.channel).is_some(), "{who} entend {} à tort", h.who);
            }
        }
        for (circle, r) in &self.circles {
            check!(!r.people.is_empty() && flat(&r.people) && flat(&r.voices), "cercle {circle:?} mal tenu");
            check!(r.voices.iter().all(|ix| r.people.contains(ix)), "une voix dans {circle:?} n’y est pas");
        }
        check!(self.epochs.len() == self.people.iter().flatten().filter(|p| p.post != 0).count(), "des époques traînent");
        bad
    }
}

/// Remplit un paquet, l'envoie quand il est plein. Un nom voyage toujours avec sa voix.
struct Pack<'a> {
    seat: Seat,
    size: usize,
    clips: Vec<VoiceClip>,
    names: Vec<VoiceName>,
    out: &'a mut Vec<Action>,
}
impl Pack<'_> {
    fn add(&mut self, clip: VoiceClip, name: Option<VoiceName>) {
        let size = 6 + clip.opus.len() + name.as_ref().map_or(0, |n| 28 + n.who.len());
        if self.clips.len() == CLIPS || self.size + size + 3 > ROOM {
            self.send();
        }
        self.size += size;
        self.clips.push(clip);
        self.names.extend(name);
    }
    fn send(&mut self) {
        if !self.clips.is_empty() {
            self.size = 0;
            let msg = TalkDown::Mix { clips: std::mem::take(&mut self.clips), names: std::mem::take(&mut self.names) };
            self.out.push(Action::Talk { seat: self.seat, msg });
        }
    }
}
