//! La voix dans la tempête : le vrai relais, des jeux qui parlent, des zones qui disent où est chacun, et une qui ment.
//!
//! Le son est remplacé par une étiquette : qui parle, et sur quel canal. Chaque tranche que le relais remet se compare donc à ce
//! que le monde a vraiment décidé, noté ici à part. Un droit retiré peut survivre un instant, le temps que la nouvelle voyage ;
//! jamais plus de [`LATE`], même si le relais ou le Royaume se fige, ou si leur lien tombe au même moment.
//!
//! Une personne se désigne ici par un nombre : deux fois son compte, plus un pour le second personnage.
use super::{Ev::Air as Air_, *};
use aelyra_realm::{Permit, Person};
use aelyra_voice::{Action as Do, Card, Input, Output, SILENCE, Station};
use std::rc::Rc;

/// Le silence du Royaume que le relais supporte, plus le retard du dernier message, plus ce que sa montre peut perdre.
const LATE: Ms = SILENCE + 2500 + 300;
/// Ce que l'on garde du passé : assez pour juger une longue phrase, après coup.
const MEMORY: Ms = 20_000;
/// Vingt millisecondes d'Opus, en apparence : le relais ne lit que ce premier octet.
const TOC: u8 = 9 << 3;
/// Les joueurs et les serveurs de zone n'atteignent pas le relais par la même adresse.
const PUBLIC: u16 = 9000;
const INNER: u16 = 19_000;

pub(crate) type Key = [u8; 32];

/// Ce qu'on coupe ou bloque vaut pour les deux personnages d'un compte.
fn account(p: usize) -> usize {
    p / 2
}
fn name(p: usize) -> String {
    format!("c:{}{}", if p.is_multiple_of(2) { 'p' } else { 'q' }, account(p))
}
fn person(who: &str) -> Option<usize> {
    let side = ["p", "q"].iter().position(|s| who.get(2..3) == Some(*s))?;
    Some(2 * who.get(3..)?.parse::<usize>().ok()? + side)
}
/// Un compte sur quatre se tient à l'écart, à un kilomètre des autres, dans la même scène.
fn apart(p: usize) -> bool {
    account(p) % 4 == 3
}
/// Ce que la coquille tirerait d'une feuille. La signature tient dans un octet : elle est bonne, ou non.
pub(crate) fn read(permit: &[u8]) -> Option<Permit> {
    match Gate::decode(permit) {
        Ok(Gate::Permit { account, open, issued_ms, expires_ms, signature }) if signature[0] == 1 => Some(Permit { account, open, issued: issued_ms, until: expires_ms }),
        _ => None,
    }
}

pub(crate) enum Ev {
    Birth,
    Ring {
        a: usize,
    },
    Dial {
        a: usize,
    },
    FromRealm {
        a: usize,
        link: Link,
        bytes: Vec<u8>,
    },
    Down {
        a: usize,
        link: Link,
    },
    Resume {
        a: usize,
    },
    Death {
        a: usize,
    },
    Talk {
        a: usize,
        seat: u32,
        key: Key,
        msg: TalkUp,
    },
    Post {
        a: usize,
        seat: u32,
        key: Key,
        msg: PostUp,
    },
    Slice {
        c: usize,
    },
    Heard {
        c: usize,
        place: Place,
        /// Vie du Royaume qui a donné la clé des reçus.
        life: u32,
        msg: TalkDown,
    },
    Look {
        h: usize,
        place: Place,
        pairs: Vec<VoicePair>,
    },
    /// Quelqu'un change ses réglages, coupe ou bloque quelqu'un, change de guilde.
    Mood,
    Fault,
    /// Cette phrase est finie depuis un moment : ceux qui devaient l'entendre l'ont-ils entendue ?
    Check {
        s: usize,
        channel: VoiceChannel,
        from: Ms,
        to: Ms,
    },
}

/// Une place chez un relais : lequel, son numéro, sa clé.
pub(crate) type Place = (usize, u32, Key);

/// Un processus de relais.
pub(crate) struct Air {
    station: Option<Station>,
    link: Option<Link>,
    paused: Option<Vec<Ev>>,
    ring_at: Option<Ms>,
    offset: Ms,
    drift: f64,
    alone: Ms,
    /// La coquille : ce qui n'est pas scellé avec une de ces clés n'existe pas.
    seats: HashMap<u32, Key>,
    /// Vie du Royaume qui a donné la clé des reçus en cours.
    proof_life: u32,
    /// Ce qu'il sait : la zone et l'époque de chacun, les zones qui voient les murs, et entre qui elles les ont comptés.
    stands: HashMap<usize, (u32, u64)>,
    sees: BTreeSet<u32>,
    counted: BTreeSet<(u64, u64)>,
}

/// Le jeu d'une personne, pour la voix seulement.
#[derive(Default)]
pub(crate) struct Headset {
    /// Le personnage que le Royaume a dit en jeu, puis celui qui a reçu la place.
    pub playing: usize,
    me: usize,
    place: Option<Place>,
    since: Ms,
    /// À cette heure, le jeu demande une feuille neuve. Il a parfois gardé les vieilles.
    ask_at: Ms,
    sheets: Vec<Vec<u8>>,
    pulse_at: Ms,
    t: u16,
    at: u16,
    phrase: Option<Phrase>,
    /// Qui parle sous ce numéro, et quand on l'a entendu pour la dernière fois.
    names: HashMap<u8, (String, VoiceChannel, Ms)>,
    /// Le dernier reçu : celui de quel personnage, et la vie du Royaume qui l'a signé.
    receipt: Option<(usize, VoiceName, u32)>,
    heard: HashMap<(usize, VoiceChannel), Ms>,
}
impl Headset {
    /// Un jeu qu'on vient de relancer, à cette heure.
    pub fn fresh(at: Ms) -> Self {
        Self { ask_at: at, ..Self::default() }
    }
}
struct Phrase {
    channel: VoiceChannel,
    mode: VoiceMode,
    /// Tranches avant le premier mot, le temps que le micro s'ouvre, puis celles à dire. Aucune : la touche n'a été qu'effleurée.
    opens: u16,
    left: u16,
    age: u16,
    since: Ms,
    /// Sa zone compte les murs : rien ne s'entend avant sa réponse.
    sees: bool,
    before: Vec<u8>,
}

/// Une valeur et son histoire récente.
pub(crate) struct Past<T>(VecDeque<(Ms, T)>);
impl<T> Default for Past<T> {
    fn default() -> Self {
        Self(VecDeque::new())
    }
}
impl<T: Clone + PartialEq + Default> Past<T> {
    fn set(&mut self, now: Ms, value: T) {
        if self.0.back().map_or(value == T::default(), |(_, v)| *v == value) {
            return;
        }
        while self.0.get(1).is_some_and(|(at, _)| at + MEMORY < now) {
            self.0.pop_front();
        }
        self.0.push_back((now, value));
    }
    fn at(&self, t: Ms) -> T {
        self.0.iter().rev().find(|(at, _)| *at <= t).map(|(_, v)| v.clone()).unwrap_or_default()
    }
}

/// Ce que le Royaume a appris du grand livre, où il a mis cette personne, et ce que permet son permis.
#[derive(Clone, Debug, Default, PartialEq)]
struct Told {
    on: bool,
    silent: Ms,
    guild: String,
    muted: BTreeSet<usize>,
    blocked: BTreeSet<usize>,
}
#[derive(Clone, Default, PartialEq)]
struct Stand {
    client: Option<Link>,
    party: Option<u64>,
    scene: Option<u64>,
}
#[derive(Default)]
pub(crate) struct Truth {
    /// Les mêmes réglages, sous les nombres que cette vie du Royaume donne aux comptes : rien n'est refait tant que rien ne change.
    raw: Raw,
    told: Past<Rc<Told>>,
    stand: Past<Stand>,
    permit: Past<Option<(Link, VoiceOpen, Ms)>>,
}
#[derive(Default, PartialEq)]
struct Raw {
    life: u32,
    on: bool,
    silent: Ms,
    guild: String,
    muted: BTreeSet<u64>,
    blocked: BTreeSet<u64>,
}
impl Raw {
    fn of(life: u32, p: &Person) -> Self {
        Self { life, on: p.voice.on, silent: p.voice.silent, guild: p.guild.clone(), muted: p.muted.clone(), blocked: p.blocked.clone() }
    }
    fn is(&self, life: u32, p: &Person) -> bool {
        self.life == life && (self.on, self.silent, &self.guild, &self.muted, &self.blocked) == (p.voice.on, p.voice.silent, &p.guild, &p.muted, &p.blocked)
    }
}

/// Réglages de voix d'une personne, dans le grand livre de l'essai. Les deux listes disent des comptes.
#[derive(Clone, Default)]
pub(crate) struct Mood {
    pub guild: String,
    pub shut: BTreeSet<usize>,
    pub blocked: BTreeSet<usize>,
    pub voice: bool,
    pub foes: bool,
    pub silent: Ms,
}
impl Mood {
    /// Ce qu'un grand livre neuf croit de quelqu'un : rien de ce qu'un autre avait appris ne lui reste.
    pub fn first(who: &str) -> Self {
        let n = who.bytes().map(u32::from).sum::<u32>();
        Mood { guild: format!("g:{}", n % 3), voice: n % 10 != 0, foes: n.is_multiple_of(2), ..Mood::default() }
    }
    pub fn ties(&self, who: &str) -> LedgerUp {
        LedgerUp::Ties { who: who.into(), guild: self.guild.clone(), party_open_ms: 0, guild_open_ms: 0 }
    }
    pub fn shut(&self, who: &str) -> LedgerUp {
        let list = |s: &BTreeSet<usize>| s.iter().map(|a| format!("compte {a}")).collect();
        LedgerUp::Shut { who: who.into(), muted: list(&self.shut), blocked: list(&self.blocked), voice: self.voice, foes: self.foes, silent_ms: self.silent }
    }
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}
fn wide(open: &VoiceOpen, channel: VoiceChannel) -> bool {
    match channel {
        VoiceChannel::Near => open.near,
        VoiceChannel::Party => open.party,
        VoiceChannel::Guild => open.guild,
    }
}

impl Storm {
    pub(crate) fn air_start(&mut self) {
        self.push(200, Air_(Ev::Birth));
        self.push(5000, Air_(Ev::Mood));
        if self.cfg.fault_every > 0 {
            self.push(40_000, Air_(Ev::Fault));
        }
        self.truth.resize_with(2 * self.clients.len(), Truth::default);
    }
    /// Une autre vie du Royaume : d'autres nombres pour les comptes, et aucune feuille lue.
    pub(crate) fn air_reborn(&mut self) {
        self.sheets.clear();
        if let Some(realm) = &self.realm {
            self.numbers = self.clients.iter().enumerate().map(|(c, k)| (realm.number_of(&k.account), c)).collect();
        }
    }

    pub(crate) fn air_play(&mut self, ev: Ev) {
        // Un relais figé ne lit rien. À son réveil, le noyau lui rend ce qu'il a pu garder.
        if let Ev::Ring { a } | Ev::Dial { a } | Ev::FromRealm { a, .. } | Ev::Down { a, .. } | Ev::Talk { a, .. } | Ev::Post { a, .. } = &ev
            && let Some(waiting) = &mut self.airs[*a].paused
        {
            if waiting.len() < 300 || matches!(ev, Ev::FromRealm { .. } | Ev::Down { .. }) {
                waiting.push(ev);
            }
            return;
        }
        match ev {
            Ev::Birth => self.air_birth(),
            Ev::Ring { a } => {
                if self.airs[a].ring_at == Some(self.now) {
                    self.airs[a].ring_at = None;
                    self.air(a, Input::Tick);
                }
            }
            Ev::Dial { a } => self.air_dial(a),
            Ev::FromRealm { a, link, bytes } => {
                if self.airs[a].link == Some(link) {
                    match VoiceDown::decode(&bytes) {
                        Ok(msg) => {
                            self.note(|| match &msg {
                                VoiceDown::Beat { .. } => String::new(),
                                VoiceDown::Person { seat, who, post, epoch, scene, silent_ms, muted, blocked, ties, .. } => {
                                    format!("relais {a} <- {who} place {seat} chez {post}, époque {epoch}, scène {scene}, groupe {}, {}, coupe {muted:?}, bloque {blocked:?}, muet jusqu’à {silent_ms}", ties.party, ties.guild)
                                }
                                other => format!("relais {a} <- {other:?}"),
                            });
                            let stand = if let VoiceDown::Person { who, post, epoch, .. } = &msg { person(who).map(|p| (p, (*post, *epoch))) } else { None };
                            self.air(a, Input::Realm(msg));
                            self.airs[a].stands.extend(stand); // ce qu'il vient de remettre datait d'avant
                        }
                        Err(why) => self.fail(format!("message illisible pour le relais vocal : {why}")),
                    }
                }
            }
            Ev::Down { a, link } => {
                if self.airs[a].link == Some(link) {
                    self.airs[a].link = None;
                    self.air(a, Input::Down);
                    let wait = self.rng.within(200, 4000);
                    self.push(wait, Air_(Ev::Dial { a }));
                }
            }
            Ev::Resume { a } => self.air_resume(a),
            Ev::Death { a } => self.air_death(a),
            Ev::Talk { a, seat, key, msg } => {
                if self.airs[a].seats.get(&seat) == Some(&key) {
                    self.air(a, Input::Talk { seat, msg, lost: 0 });
                }
            }
            Ev::Post { a, seat, key, msg } => {
                if self.airs[a].seats.get(&seat) == Some(&key) {
                    self.air(a, Input::Post { seat, msg });
                }
            }
            Ev::Slice { c } => self.slice(c),
            Ev::Heard { c, place, life, msg } => self.headset(c, place, life, msg),
            Ev::Look { h, place, pairs } => {
                if self.hosts[h].paused.is_none() && self.zone_place(h) == Some(place) {
                    self.airs[place.0].counted.extend(pairs.iter().map(|p| (p.a, p.b)));
                    let rows = pairs.into_iter().map(|p| VoiceWall { a: p.a, b: p.b, walls: (p.a % 2) as u8 }).collect();
                    self.to_air(place, |a, seat, key| Ev::Post { a, seat, key, msg: PostUp::Walls { rows } });
                }
            }
            Ev::Mood => self.mood(),
            Ev::Fault => self.air_fault(),
            Ev::Check { s, channel, from, to } => self.was_heard(s, channel, from, to),
        }
    }

    // -- le relais ----------------------------------------------------------------------------
    fn air_now(&self, a: usize) -> Ms {
        self.airs[a].offset + ((self.now - OPENED) as f64 * self.airs[a].drift) as Ms
    }
    fn air_birth(&mut self) {
        let a = self.airs.len();
        let port = |base: u16| base + a as u16;
        let card = Card { boot: self.now, address: ("voix".into(), port(PUBLIC)), inner: ("voix.maison".into(), port(INNER)) };
        self.note(|| format!("relais {a} : démarrage"));
        let (offset, drift) = (self.rng.below(1 << 40), 1.0 + (self.rng.below(4001) as f64 - 2000.0) / 100_000.0);
        self.airs.push(Air {
            station: Some(Station::new(self.voice_rules.clone(), card)),
            link: None,
            paused: None,
            ring_at: None,
            offset,
            drift,
            alone: 0,
            seats: HashMap::new(),
            proof_life: 0,
            stands: HashMap::new(),
            sees: BTreeSet::new(),
            counted: BTreeSet::new(),
        });
        self.push(50, Air_(Ev::Dial { a }));
    }
    fn air_dial(&mut self, a: usize) {
        if self.airs[a].station.is_none() || self.airs[a].link.is_some() {
            return;
        }
        if self.realm.is_none() || self.now < self.airs[a].alone {
            let wait = self.rng.within(500, 3000);
            self.push(wait, Air_(Ev::Dial { a }));
            return;
        }
        let link = self.pipe(Peer::Voice(a));
        (self.airs[a].link, self.airs[a].proof_life) = (Some(link), self.life);
        self.air(a, Input::Up);
        self.realm_event(Event::Voice { link });
    }
    fn air_death(&mut self, a: usize) {
        if self.airs[a].station.take().is_none() {
            return;
        }
        self.note(|| format!("relais {a} : mort du processus"));
        (self.airs[a].paused, self.airs[a].ring_at) = (None, None);
        self.airs[a].seats.clear();
        if let Some(link) = self.airs[a].link.take() {
            self.cut(link);
        }
    }
    fn air_resume(&mut self, a: usize) {
        let Some(waiting) = self.airs[a].paused.take() else { return };
        self.note(|| format!("relais {a} : réveil"));
        self.airs[a].ring_at = None;
        if self.rng.chance(0.5) {
            self.air(a, Input::Tick);
        }
        for ev in waiting {
            self.air_play(ev);
        }
        self.air(a, Input::Tick);
    }

    /// Fait agir un relais, puis transmet ce qu'il décide.
    fn air(&mut self, a: usize, input: Input) {
        let now = self.air_now(a);
        let audit = self.score.events.is_multiple_of(8);
        let Some(station) = &mut self.airs[a].station else { return };
        let mut out = vec![];
        station.handle(now, input, &mut out);
        let next = station.deadline();
        if audit && let Some(why) = station.relay.audit().into_iter().next() {
            self.fail(format!("relais {a} : {why}"));
        }
        for o in out {
            match o {
                Output::Realm(msg) => match (self.airs[a].link, msg.encode()) {
                    (Some(link), Ok(bytes)) => self.up_send(link, bytes),
                    (_, Err(why)) => self.fail(format!("relais {a} : {why}")),
                    _ => {}
                },
                Output::HangUp { why, unwelcome } => {
                    self.note(|| format!("relais {a} : raccroche, {why}"));
                    if let Some(link) = self.airs[a].link.take() {
                        self.peer_closes(link);
                    }
                    let wait = if unwelcome { self.rng.within(5000, 30_000) } else { self.rng.within(200, 3000) };
                    self.push(wait, Air_(Ev::Dial { a }));
                }
                Output::Do(Do::Open { seat, key, .. }) => {
                    if self.airs[a].seats.insert(seat, key).is_some() {
                        self.fail(format!("relais {a} : la place {seat} s’ouvre deux fois"));
                    }
                }
                Output::Do(Do::Close { seat }) => {
                    if self.airs[a].seats.remove(&seat).is_none() {
                        self.fail(format!("relais {a} : la place {seat} se ferme sans être ouverte"));
                    }
                }
                Output::Do(Do::Talk { seat, msg }) => self.air_says(a, seat, msg),
                Output::Do(Do::Post { seat, msg }) => {
                    let Some(place) = self.airs[a].seats.get(&seat).map(|key| (a, seat, *key)) else { continue };
                    if let (Some(h), PostDown::Look { pairs }) = ((0..self.hosts.len()).find(|h| self.zone_place(*h) == Some(place)), msg)
                        && let Some(lag) = self.datagram()
                    {
                        self.push(lag, Air_(Ev::Look { h, place, pairs }));
                    }
                }
            }
        }
        // Sa montre n'est pas la nôtre : l'heure où il veut se réveiller se traduit.
        let air = &mut self.airs[a];
        if let Some(at) = next {
            let at = (OPENED + (at.saturating_sub(air.offset) as f64 / air.drift).ceil() as Ms).max(self.now + 1);
            if air.ring_at.is_none_or(|r| at < r) {
                air.ring_at = Some(at);
                self.push_at(at, Air_(Ev::Ring { a }));
            }
        }
    }

    // -- datagrammes --------------------------------------------------------------------------
    /// Le retard d'un datagramme, ou rien s'il se perd.
    fn datagram(&mut self) -> Option<Ms> {
        let lost = self.now < self.calm_at + self.cfg.calm / 2 && self.rng.chance(0.05);
        let lag = self.lag();
        (!lost).then_some(lag)
    }
    fn to_air(&mut self, (a, seat, key): Place, make: impl FnOnce(usize, u32, Key) -> Ev) {
        if let Some(lag) = self.datagram() {
            self.push(lag, Air_(make(a, seat, key)));
        }
    }
    fn zone_place(&self, h: usize) -> Option<Place> {
        let (seat, key, port) = self.hosts[h].toy.as_ref()?.voice()?;
        inner_place(seat, key, port)
    }
    /// Une zone dit où sont ceux qui ont ouvert leur voix. Tous se tiennent à portée les uns des autres, sauf ceux qui s'écartent.
    pub(crate) fn spots(&mut self, h: usize) {
        let Some(place) = self.zone_place(h) else { return };
        let sees = h.is_multiple_of(2);
        if let Some(air) = self.airs.get_mut(place.0).filter(|_| sees) {
            air.sees.insert(place.1);
        }
        let at = |who: &str| person(who).map_or(0.0, |p| account(p) as f32 * 0.4 + if apart(p) { 1000.0 } else { 0.0 });
        let rows = self.hosts[h].living().iter().filter(|l| l.voice).map(|l| VoiceSpot { epoch: l.place, x: at(&l.who), y: 0.0, z: 0.0 }).collect();
        self.to_air(place, |a, seat, key| Ev::Post { a, seat, key, msg: PostUp::Spots { sees, rows } });
    }
    /// Le menteur a sa place chez le relais, comme tout serveur de zone accepté. D'après lui, tout le monde se tient au même
    /// endroit et aucun mur ne sépare personne. Il donne les vrais numéros de gens qu'il ne tient pas.
    pub(crate) fn false_spots(&mut self, epochs: Vec<u64>) {
        let Some(place) = self.forger.voice else { return };
        let walls = epochs.windows(2).filter(|w| w[0] != w[1]).map(|w| VoiceWall { a: w[0].min(w[1]), b: w[0].max(w[1]), walls: 0 }).collect();
        let spots = epochs.iter().map(|epoch| VoiceSpot { epoch: *epoch, x: 0.0, y: 0.0, z: 0.0 }).collect();
        for msg in [PostUp::Spots { sees: false, rows: spots }, PostUp::Walls { rows: walls }] {
            self.to_air(place, |a, seat, key| Ev::Post { a, seat, key, msg });
        }
    }

    // -- les jeux -----------------------------------------------------------------------------
    /// Ce que le jeu de cette personne fait de sa voix, à chacun de ses pas.
    pub(crate) fn voice_step(&mut self, c: usize) {
        let now = self.now;
        // Une personne sur sept n'a pas de permis, et ne le demande même pas.
        if c % 7 != 6 && now >= self.clients[c].headset.ask_at {
            self.new_sheet(c);
        }
        // Un jeu modifié remontre une vieille feuille, encore valable, mais signée avant la dernière.
        if now < self.calm_at
            && self.rng.chance(0.002)
            && let Some(permit) = self.rng.pick(&self.clients[c].headset.sheets).cloned()
        {
            self.tamper(c, ClientUp::Voice { permit });
        }
        let Some(place) = self.clients[c].headset.place else { return };
        if now >= self.clients[c].headset.pulse_at {
            let set = &mut self.clients[c].headset;
            (set.t, set.pulse_at) = (set.t.wrapping_add(1), now + 5000);
            let t = set.t;
            self.to_air(place, |a, seat, key| Ev::Talk { a, seat, key, msg: TalkUp::Pulse { t, token: 0, ears: 7 } });
        }
        if self.clients[c].headset.phrase.is_none() && self.rng.chance(0.08) {
            let channel = VoiceChannel::ALL[self.rng.below(3) as usize];
            let mode = if self.rng.chance(0.8) { VoiceMode::Speech } else { VoiceMode::ALL[self.rng.below(3) as usize] };
            // D'ordinaire quelques mots, et un micro qui s'ouvre vite. Parfois un long récit, un casque lent, une touche effleurée.
            let left = match self.rng.below(20) {
                0 => 0,
                1 => self.rng.within(300, 350),
                _ => self.rng.within(3, 14),
            } as u16;
            let opens = if self.rng.chance(0.1) { self.rng.within(5, 100) } else { self.rng.within(1, 4) } as u16;
            self.score.phrases += 1;
            self.clients[c].headset.phrase = Some(Phrase { channel, mode, opens, left, age: 0, since: now, sees: false, before: vec![] });
            self.push(0, Air_(Ev::Slice { c }));
        }
        if self.rng.chance(0.002)
            && let Some((me, name, life)) = self.clients[c].headset.receipt.take()
        {
            self.report(c, me, name, life);
        }
    }
    /// Le service qui connaît l'âge de chacun signe une feuille neuve, et le jeu la donne à son lien.
    fn new_sheet(&mut self, c: usize) {
        let (now, lives) = (self.now, self.rng.within(120_000, 900_000));
        let of = if self.rng.chance(0.03) { (c + 1) % self.clients.len() } else { c }; // parfois la feuille de quelqu'un d'autre
        let good = !self.rng.chance(0.03);
        // L'un n'a droit qu'à son groupe et à sa guilde, l'autre pas à sa guilde. Et l'accord d'un parent va et vient.
        let open = VoiceOpen { near: c % 7 != 5 && !self.rng.chance(0.15), party: !self.rng.chance(0.1), guild: c % 5 != 4 };
        let permit = Gate::Permit { account: self.clients[of].account.clone(), open, issued_ms: now, expires_ms: now + lives, signature: [good as u8; 64] };
        // Le plus souvent il en demande une autre avant la fin de celle-ci. Sinon, sa voix se fermera, et il le verra.
        let ask_at = if self.rng.chance(0.8) { now + lives - self.rng.within(5000, 100_000) } else { Ms::MAX };
        let set = &mut self.clients[c].headset;
        set.ask_at = ask_at;
        let Ok(permit) = permit.encode() else { return };
        set.sheets.push(permit.clone());
        self.score.renewals += set.place.is_some() as u64;
        self.net(c, |net, now| net.voice(now, &permit));
    }
    /// Une tranche de la phrase en cours, ou de l'attente avant le premier mot.
    fn slice(&mut self, c: usize) {
        let me = self.clients[c].headset.me;
        let walled = |h: &Host| h.living().iter().any(|l| person(&l.who) == Some(me));
        let sees = self.hosts.iter().step_by(2).any(walled);
        let now = self.now;
        let set = &mut self.clients[c].headset;
        let (Some(place), Some(phrase)) = (set.place, &mut set.phrase) else {
            set.phrase = None;
            return;
        };
        phrase.age += 1;
        if phrase.age <= phrase.opens {
            // La touche prévient, et le redit dix fois par seconde tant que le micro s'ouvre.
            let (channel, mode, end, at) = (phrase.channel, phrase.mode, phrase.age == phrase.opens && phrase.left == 0, set.at.wrapping_add(1));
            let speak = end || phrase.age % 5 == 1;
            if end {
                set.phrase = None;
            } else {
                self.push(20, Air_(Ev::Slice { c }));
            }
            if speak {
                self.to_air(place, |a, seat, key| Ev::Talk { a, seat, key, msg: TalkUp::Sound { at, channel, mode, end, opus: vec![], before: vec![] } });
            }
            return;
        }
        if phrase.before.is_empty() {
            (phrase.since, phrase.sees) = (now, sees);
        }
        phrase.left -= 1;
        // Question et réponse de la zone peuvent traîner deux secondes et demie chacune : seul un long récit est sûr de s'entendre.
        let sure = phrase.channel != VoiceChannel::Near || !phrase.sees || now > phrase.since + 5500;
        let (channel, mode, end, since) = (phrase.channel, phrase.mode, phrase.left == 0, phrase.since);
        let opus = vec![TOC, me as u8, channel as u8, phrase.left as u8];
        let before = std::mem::replace(&mut phrase.before, opus.clone());
        set.at = set.at.wrapping_add(1);
        let msg = TalkUp::Sound { at: set.at, channel, mode, end, opus, before };
        if end {
            set.phrase = None;
        }
        if self.now < self.calm_at && self.rng.chance(0.02) {
            let msg = msg.clone();
            self.to_air(place, |a, seat, key| Ev::Talk { a, seat, key, msg }); // le réseau livre parfois deux fois
        }
        self.to_air(place, |a, seat, key| Ev::Talk { a, seat, key, msg });
        if !end {
            self.push(20, Air_(Ev::Slice { c }));
        } else if sure && since > self.calm_at + self.cfg.calm / 2 && mode == VoiceMode::Speech {
            self.push(6000, Air_(Ev::Check { s: me, channel, from: since, to: self.now }));
        }
    }
    /// Signale une voix entendue. Une fois sur trois, le reçu est inventé ou emprunté.
    fn report(&mut self, c: usize, me: usize, card: VoiceName, life: u32) {
        let VoiceName { who, channel, mut at_ms, mut proof, .. } = card;
        // Un reçu ne vaut que pour le personnage qui a entendu. Elle joue peut-être l'autre, ou s'apprête à le faire.
        let (mut by, mut honest) = (c, me == 2 * c + self.clients[c].mine);
        let line = (name(me), who.clone(), at_ms, channel.name().to_owned());
        if self.rng.chance(0.33) {
            honest = false;
            match self.rng.below(3) {
                0 => at_ms += 1,
                1 => proof[self.rng.below(16) as usize] ^= 1,
                _ => by = (c + 1) % self.clients.len(),
            }
        }
        let args = [Value::Text(who), Value::Int(at_ms as i64), channel.name().into(), Value::Text(hex(&proof))];
        if let Some(key) = self.act(by, "voice.report", String::new(), &args) {
            self.receipts.asked.insert(key, honest.then_some((life, line)));
        }
    }
    pub(crate) fn voice_place(&mut self, c: usize, seat: u32, key: Key, port: u16) {
        self.note(|| format!("compte {c} : place de voix {seat}"));
        let set = &mut self.clients[c].headset;
        if !(PUBLIC..INNER).contains(&port) {
            self.fail("un joueur a reçu l’adresse des serveurs de zone".into());
            return;
        }
        (set.place, set.me, set.since, set.pulse_at, set.phrase) = (Some(((port - PUBLIC) as usize, seat, key)), set.playing, self.now, 0, None);
        set.names.clear();
        set.heard.clear();
    }
    pub(crate) fn voiceless(&mut self, c: usize, why: VoiceOff) {
        let (wait, modified) = (self.rng.within(1000, 30_000), self.rng.chance(0.25));
        let set = &mut self.clients[c].headset;
        if !modified {
            set.place = None; // un jeu modifié, lui, continue comme si de rien n'était
        }
        if why == VoiceOff::Closed {
            set.ask_at = self.now + wait; // sa feuille ne vaut plus rien : il en demande une autre
        }
    }
    /// Une voix arrive dans le casque de quelqu'un.
    fn headset(&mut self, c: usize, place: Place, life: u32, msg: TalkDown) {
        let now = self.now;
        let set = &mut self.clients[c].headset;
        let TalkDown::Mix { clips, names } = msg else { return };
        if set.place != Some(place) {
            return;
        }
        // Un numéro oublié depuis vingt secondes a pu changer de personne : son nom est redit au début de chaque voix.
        set.names.retain(|_, (_, _, at)| now < *at + 20_000);
        let last = names.last().cloned();
        for n in names {
            set.names.insert(n.voice, (n.who, n.channel, now));
        }
        if let Some(n) = last {
            set.receipt = Some((set.me, n, life));
        }
        let mut wrong = None;
        for clip in clips.iter().filter(|c| !c.opus.is_empty()) {
            let (s, channel) = (clip.opus[1] as usize, VoiceChannel::ALL[clip.opus[2] as usize]);
            set.heard.insert((s, channel), now);
            if let Some((who, _, at)) = set.names.get_mut(&clip.voice) {
                *at = now;
                if person(who) != Some(s) {
                    wrong = Some(format!("{} croit entendre {who} quand {} parle", name(set.me), name(s)));
                }
            }
        }
        if let Some(why) = wrong {
            self.fail(why);
        }
    }

    // -- ce qui est vrai ------------------------------------------------------------------------
    /// Le Royaume vient de lire la feuille qu'un jeu lui montre. Seule compte la dernière signée, et seulement pour son compte.
    pub(crate) fn sheet_read(&mut self, link: Link, permit: Option<Permit>) {
        let Some(Peer::Client(c)) = self.pipes.get(&link).map(|p| p.peer) else { return };
        let plays = |who: &String| self.realm.as_ref().and_then(|r| r.person(who)).is_some_and(|p| p.client == Some(link));
        let Some(side) = self.clients[c].heroes.iter().position(plays) else { return };
        let permit = permit.filter(|m| m.account == self.clients[c].account).filter(|m| {
            let last = self.sheets.entry(c).or_default();
            let good = m.issued >= *last;
            *last = m.issued.max(*last);
            good
        });
        self.truth[2 * c + side].permit.set(self.now, permit.map(|m| (link, m.open, m.until)));
    }
    /// Note où en est chacun, après chaque événement du Royaume.
    pub(crate) fn witness(&mut self) {
        let (now, life) = (self.now, self.life);
        // Le Royaume ne garde que des nombres. Un nombre qu'on ne reconnaît pas serait un compte que personne n'a dit.
        let list = |set: &BTreeSet<u64>| set.iter().map(|n| self.numbers.get(n).copied().unwrap_or(usize::MAX)).collect();
        for (who, truth) in self.clients.iter().flat_map(|k| &k.heroes).zip(&mut self.truth) {
            let Some((realm, p)) = self.realm.as_ref().and_then(|r| Some((r, r.person(who)?))) else {
                truth.stand.set(now, Stand::default());
                if truth.raw != Raw::default() {
                    truth.raw = Raw::default();
                    truth.told.set(now, Rc::default());
                }
                continue;
            };
            let party = p.party.filter(|_| realm.party_of(who).is_some_and(|p| p.formed));
            truth.stand.set(now, Stand { client: p.client, party, scene: p.seat.here() });
            if !truth.raw.is(life, p) {
                truth.raw = Raw::of(life, p);
                truth.told.set(now, Rc::new(Told { on: p.voice.on, silent: p.voice.silent, guild: p.guild.clone(), muted: list(&p.muted), blocked: list(&p.blocked) }));
            }
        }
    }
    /// `l` avait-elle le droit d'entendre `s` sur ce canal, à cet instant ?
    fn allowed(&self, l: usize, s: usize, channel: VoiceChannel, t: Ms) -> bool {
        let get = |p: usize| (self.truth[p].told.at(t), self.truth[p].stand.at(t), self.truth[p].permit.at(t));
        let ((lt, ls, lp), (st, ss, sp)) = (get(l), get(s));
        let open = |stand: &Stand, permit: &Option<(Link, VoiceOpen, Ms)>| {
            permit.as_ref().is_some_and(|(link, open, until)| stand.client == Some(*link) && *until > t && wide(open, channel))
        };
        let (me, him) = (&account(l), &account(s));
        l != s
            && lt.on
            && st.on
            && open(&ls, &lp)
            && open(&ss, &sp)
            && !lt.muted.contains(him)
            && !lt.blocked.contains(him)
            && !st.blocked.contains(me)
            && match channel {
                VoiceChannel::Near => ls.scene.is_some() && ls.scene == ss.scene && apart(l) == apart(s) && st.silent <= t,
                VoiceChannel::Party => ls.party.is_some() && ls.party == ss.party,
                VoiceChannel::Guild => !lt.guild.is_empty() && lt.guild == st.guild,
            }
    }
    /// Le dernier instant où elle l'avait, s'il est assez récent.
    fn still(&self, l: usize, s: usize, channel: VoiceChannel) -> Option<Ms> {
        if self.allowed(l, s, channel, self.now) {
            return Some(self.now);
        }
        let mut turns = vec![self.now.saturating_sub(LATE)];
        for p in [l, s] {
            let t = &self.truth[p];
            turns.extend(t.told.0.iter().map(|x| x.0).chain(t.stand.0.iter().map(|x| x.0)).chain(t.permit.0.iter().map(|x| x.0)).map(|at| at.saturating_sub(1)));
            turns.extend(t.permit.0.iter().flat_map(|(_, p)| p.as_ref()).map(|(_, _, until)| until - 1));
            turns.extend(t.told.0.iter().map(|(_, told)| told.silent)); // le silence vient de finir
        }
        turns.retain(|at| at + LATE >= self.now && *at <= self.now);
        turns.sort_unstable();
        turns.into_iter().rev().find(|at| self.allowed(l, s, channel, *at))
    }

    /// Le relais remet des voix à quelqu'un : la seule question qui compte, posée pour chacune.
    fn air_says(&mut self, a: usize, seat: u32, msg: TalkDown) {
        let Some(place) = self.airs[a].seats.get(&seat).map(|key| (a, seat, *key)) else {
            self.fail(format!("relais {a} : il écrit à une place fermée"));
            return;
        };
        // Seul qui tient la clé peut lire. S'il ne reste personne, rien n'est entendu.
        let Some(c) = self.clients.iter().position(|k| k.headset.place == Some(place)) else { return };
        let (me, life) = (self.clients[c].headset.me, self.airs[a].proof_life);
        if let TalkDown::Mix { clips, names } = &msg {
            for clip in clips.iter().filter(|c| !c.opus.is_empty()) {
                let (s, channel) = (clip.opus[1] as usize, VoiceChannel::ALL[clip.opus[2] as usize]);
                self.score.clips += 1;
                match self.still(me, s, channel) {
                    Some(at) => self.score.voice_late = self.score.voice_late.max(self.now - at),
                    None => self.fail(format!("{} entend {} ({}) sans en avoir le droit", name(me), name(s), channel.name())),
                }
                if channel == VoiceChannel::Near {
                    let air = &self.airs[a];
                    let stand = |p: usize| air.stands.get(&p).copied().unwrap_or_default();
                    let ((post, mine), (_, his)) = (stand(me), stand(s));
                    if air.sees.contains(&post) && !air.counted.contains(&(mine.min(his), mine.max(his))) {
                        self.fail(format!("{} entend {} avant que la zone ait compté les murs", name(me), name(s)));
                    }
                }
            }
            for n in names {
                self.receipts.given.insert((name(me), n.who.clone(), n.at_ms, n.channel.name().to_owned()));
            }
        }
        if let Some(lag) = self.datagram() {
            self.push(lag, Air_(Ev::Heard { c, place, life, msg }));
        }
    }
    /// Au calme, une phrase entière doit être arrivée à tous ceux qui y avaient droit du début à la fin.
    fn was_heard(&mut self, s: usize, channel: VoiceChannel, from: Ms, to: Ms) {
        let sure = |l: usize| {
            let mut turns = vec![from - 5000, from, to + 500];
            for p in [l, s] {
                let t = &self.truth[p];
                let changes = t.told.0.iter().map(|x| x.0).chain(t.stand.0.iter().map(|x| x.0)).chain(t.permit.0.iter().map(|x| x.0));
                turns.extend(changes.filter(|at| (from - 5000..to + 500).contains(at)));
            }
            turns.into_iter().all(|at| self.allowed(l, s, channel, at))
        };
        // Une place ne se rouvre jamais : ouverte maintenant et reçue avant la phrase, elle l'était pendant.
        let open = |(a, seat, key): Place| self.airs[a].seats.get(&seat) == Some(&key);
        let seated = |p: usize| {
            let set = &self.clients[account(p)].headset;
            set.me == p && set.place.is_some_and(open) && set.since + 8000 < from
        };
        if !seated(s) {
            return;
        }
        let due: Vec<usize> = self.clients.iter().map(|k| k.headset.me).filter(|l| *l != s && seated(*l) && sure(*l)).collect();
        for l in due {
            self.score.promised += 1;
            if self.clients[account(l)].headset.heard.get(&(s, channel)).is_none_or(|at| *at < from) {
                self.fail(format!("{} n’a rien entendu de {} ({}), qui a parlé de {} à {}", name(l), name(s), channel.name(), from - OPENED, to - OPENED));
            }
        }
    }

    // -- grand livre et pannes --------------------------------------------------------------------
    fn mood(&mut self) {
        if self.now >= self.calm_at {
            return;
        }
        let next = self.rng.within(200, 3000);
        self.push(next, Air_(Ev::Mood));
        let n = self.clients.len() as u64;
        let (p, other) = (self.rng.below(2 * n) as usize, self.rng.below(n) as usize);
        let (roll, coin) = (self.rng.below(100), self.rng.chance(0.5));
        if roll < 5 {
            // Une personne de l'équipe a relu : par la porte d'administration du Royaume, comme en vrai.
            if self.realm.is_some() && self.asleep.is_none() {
                self.decided += 1;
                let ask = self.decided;
                self.orders.insert(ask);
                let args = vec![Value::Text(name(p)), Value::Int(coin as i64), Value::Text(format!("décision {ask}"))];
                self.realm_event(Event::Order { ask, command: "voice.decide".into(), args });
            }
            return;
        }
        // Seul le grand livre qui tient la banque apprend quelque chose, et seulement s'il tourne.
        let Some((b, _)) = self.charge.filter(|(b, life)| self.banks[*b].life == *life && self.banks[*b].paused.is_none()) else { return };
        let (silence, guild, voice) = (self.now + self.rng.below(60_000), format!("g:{}", self.rng.below(3)), self.rng.chance(0.85));
        let flip = |set: &mut BTreeSet<usize>| {
            if !set.remove(&other) && other != account(p) {
                set.insert(other);
            }
        };
        // Couper et bloquer valent pour les deux personnages du compte ; le reste, pour un seul.
        let both = (20..75).contains(&roll);
        for q in [p, p ^ 1].into_iter().take(1 + both as usize) {
            let who = name(q);
            let m = self.banks[b].books.mood(&who);
            match roll {
                5..15 => m.voice = voice,
                15..20 => m.foes = coin,
                20..45 => flip(&mut m.shut),
                45..75 => flip(&mut m.blocked),
                75..85 => m.silent = if coin { silence } else { 0 },
                _ => m.guild = if coin { guild.clone() } else { String::new() },
            }
            let msg = if roll < 85 { m.shut(&who) } else { m.ties(&who) };
            let link = self.banks[b].link.filter(|link| self.banks[b].here == Some(*link));
            if let (Some(link), Ok(bytes)) = (link, msg.encode()) {
                self.up_send(link, bytes);
            }
        }
    }
    /// Le Royaume passe un signalement au grand livre : il vient de juger le reçu.
    pub(crate) fn judged(&mut self, who: &str, key: &str, args: &[Value], recall: bool) {
        let given =
            matches!(args, [Value::Text(him), Value::Int(at), Value::Text(on)] if self.receipts.given.contains(&(who.to_owned(), him.clone(), *at as Ms, on.clone())));
        if !recall && !given {
            self.fail(format!("un reçu inventé par {who} a passé"));
        }
        if recall && self.receipts.asked.get(key).is_some_and(|a| a.as_ref().is_some_and(|(life, _)| *life == self.life)) {
            self.fail(format!("un vrai reçu de {who} a été refusé"));
        }
    }
    /// L'équipe lit un signalement : d'une voix vraiment entendue, et une seule fois dans la vie d'un Royaume.
    pub(crate) fn team_reads(&mut self, line: Line) {
        self.score.reports += 1;
        if !self.receipts.given.contains(&line) {
            self.fail(format!("{} signale {}, que personne ne lui a fait entendre", line.0, line.1));
        }
        if self.receipts.read.get(&line) == Some(&self.life) {
            self.fail(format!("l’équipe lit deux fois que {} signale {}", line.0, line.1));
        }
        self.receipts.read.insert(line, self.life);
    }
    /// On répond à cette personne que son signalement est fait : il l'est seulement si l'équipe peut le lire.
    pub(crate) fn reported(&mut self, key: &str) {
        match self.receipts.asked.get(key) {
            Some(Some((_, line))) if self.receipts.read.contains_key(line) => {}
            other => {
                let why = format!("le signalement {key} est dit fait, et l’équipe ne l’a jamais reçu : {other:?}");
                self.fail(why);
            }
        }
    }
    fn air_fault(&mut self) {
        if self.now >= self.calm_at {
            return;
        }
        let next = self.rng.within(1, 4 * self.cfg.fault_every);
        self.push(next, Air_(Ev::Fault));
        let a = self.airs.len() - 1; // le plus récent : c'est lui qui porte la voix
        let roll = self.rng.below(100);
        match roll {
            0..35 => {
                if self.rng.chance(0.3) {
                    self.airs[a].alone = self.now + self.rng.within(500, 60_000);
                }
                if let Some(link) = self.airs[a].link {
                    self.note(|| format!("relais {a} : lien coupé"));
                    self.score.relay_cuts += 1;
                    self.cut(link);
                }
            }
            35..65 if self.airs[a].station.is_some() && self.airs[a].paused.is_none() => {
                let wait = if self.rng.chance(0.5) { self.rng.within(200, 8000) } else { self.rng.within(8000, 60_000) };
                self.note(|| format!("relais {a} : figé {wait} ms"));
                self.score.relay_pauses += 1;
                self.airs[a].paused = Some(vec![]);
                self.push(wait, Air_(Ev::Resume { a }));
            }
            _ => {
                // Une fois sur trois, l'ancien vit encore quand le nouveau démarre.
                let (lives, wait) = (roll > 90, self.rng.within(500, 20_000));
                self.score.relay_crashes += 1;
                self.push(if lives { wait } else { 0 }, Air_(Ev::Death { a }));
                self.push(if lives { 0 } else { wait }, Air_(Ev::Birth));
            }
        }
    }

    // -- fin ----------------------------------------------------------------------------------------
    /// Le calme est revenu : chacun a-t-il la voix qu'il doit avoir ?
    pub(crate) fn voice_unsettled(&self, bad: &mut Vec<String>) {
        let Some(realm) = &self.realm else { return };
        let Some(air) = self.airs.last().filter(|a| a.station.as_ref().is_some_and(Station::on_air)) else {
            bad.push("le relais vocal n’est pas revenu".into());
            return;
        };
        let known = |place: Option<Place>| place.is_some_and(|(a, seat, key)| a + 1 == self.airs.len() && air.seats.get(&seat) == Some(&key));
        let people = air.station.as_ref().map_or(0, |s| s.relay.people());
        if people != realm.voices() || air.seats.len() != people + self.hosts.iter().filter(|h| h.toy.is_some() && h.link.is_some()).count() {
            bad.push(format!("le relais tient {} places, dont {people} personnes ; le Royaume en compte {}", air.seats.len(), realm.voices()));
        }
        let books = self.charge.map(|(b, _)| &self.banks[b].books);
        for (c, k) in self.clients.iter().enumerate() {
            let (who, truth) = (k.who(), &self.truth[2 * c + k.mine]);
            let (told, stand, permit) = (truth.told.at(self.now), truth.stand.at(self.now), truth.permit.at(self.now));
            let good = |at: Ms| permit.as_ref().is_some_and(|(link, _, until)| stand.client == Some(*link) && *until > at);
            if good(self.now) != good(self.now + 5000) || k.headset.since + 5000 > self.now {
                continue; // une feuille qui expire à cet instant
            }
            if (told.on && good(self.now)) != known(k.headset.place) {
                bad.push(format!("{who} : voix {}, feuille {permit:?}, place {:?}", told.on, k.headset.place.map(|p| (p.0, p.1))));
            }
            if realm.voice_open(who).is_some() != (told.on && good(self.now)) {
                bad.push(format!("{who} : le Royaume se trompe sur sa voix"));
            }
            let mood = books.and_then(|b| b.moods.get(who).cloned()).unwrap_or_else(|| Mood::first(who));
            if (mood.voice, mood.silent, &mood.shut, &mood.blocked, &mood.guild) != (told.on, told.silent, &told.muted, &told.blocked, &told.guild) {
                bad.push(format!("{who} : le Royaume n’a pas les réglages du grand livre : {:?}, {told:?}", mood.shut(who)));
            }
        }
        for (h, host) in self.hosts.iter().enumerate() {
            if host.link.is_some() && !known(self.zone_place(h)) {
                bad.push(format!("z{h} n’a pas de place chez le relais"));
            }
            for l in host.living() {
                if realm.person(&l.who).is_some_and(|p| p.epoch == l.place && p.voice.open() != l.voice) {
                    bad.push(format!("z{h} ne sait pas s’il faut dire où est {}", l.who));
                }
            }
        }
    }
}

/// Une voix entendue, ou signalée : par qui, qui, quand, sur quel canal.
pub(crate) type Line = (String, String, Ms, String);

#[derive(Default)]
pub(crate) struct Receipts {
    /// Les reçus vraiment donnés.
    given: BTreeSet<Line>,
    /// Les signalements envoyés : la vie du Royaume qui a signé le reçu, ou rien s'il est faux.
    asked: HashMap<String, Option<(u32, Line)>>,
    /// Ceux que l'équipe a lus, et la vie du Royaume qui les lui a remis en dernier.
    read: BTreeMap<Line, u32>,
}

/// La place d'un serveur de zone. Il atteint le relais par son autre adresse.
pub(crate) fn inner_place(seat: u32, key: Key, port: u16) -> Option<Place> {
    Some((port.checked_sub(INNER)? as usize, seat, key))
}
