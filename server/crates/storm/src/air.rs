//! La voix dans la tempête : le vrai relais, des jeux qui parlent, des zones qui disent où est chacun.
//!
//! Le son est remplacé par une étiquette : qui parle, et sur quel canal. Chaque tranche que le relais remet se compare donc à ce
//! que le monde a vraiment décidé, noté ici à part. Un droit retiré peut survivre un instant, le temps que la nouvelle voyage ;
//! jamais plus de [`LATE`], même si le relais se fige ou si son lien tombe au même moment.
use super::{Ev::Air as Air_, *};
use aelyra_realm::Permit;
use aelyra_voice::{Action as Do, Card, Input, Output, SILENCE, Station};
use std::{collections::VecDeque, rc::Rc};

/// Le silence du Royaume que le relais supporte, plus le retard du dernier message, plus ce que sa montre peut perdre.
const LATE: Ms = SILENCE + 2500 + 300;
/// Vingt millisecondes d'Opus, en apparence : le relais ne lit que ce premier octet.
const TOC: u8 = 9 << 3;
/// Les joueurs et les serveurs de zone n'atteignent pas le relais par la même adresse.
const PUBLIC: u16 = 9000;
const INNER: u16 = 19_000;

pub(crate) type Key = [u8; 32];

/// Le compte de chaque jeu. Deux personnages par compte : ce qu'on coupe ou bloque vaut pour les deux.
fn account(c: usize) -> usize {
    c / 2
}
pub(crate) fn account_name(c: usize) -> String {
    format!("compte {}", account(c))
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
type Place = (usize, u32, Key);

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
    proof_life: u64,
    /// Ce qu'il sait : la zone et l'époque de chacun, les zones qui voient les murs, et entre qui elles les ont comptés.
    stands: HashMap<String, (u32, u64)>,
    sees: BTreeSet<u32>,
    counted: BTreeSet<(u64, u64)>,
}

/// Le jeu d'une personne, pour la voix seulement.
#[derive(Default)]
pub(crate) struct Headset {
    place: Option<Place>,
    since: Ms,
    shown: Option<Link>,
    show_at: Ms,
    pulse_at: Ms,
    t: u16,
    at: u16,
    phrase: Option<Phrase>,
    /// Qui parle sous ce numéro, et quand on l'a entendu pour la dernière fois.
    names: HashMap<u8, (String, VoiceChannel, Ms)>,
    receipt: Option<(VoiceName, u64)>,
    heard: HashMap<(usize, VoiceChannel), Ms>,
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
        while self.0.get(1).is_some_and(|(at, _)| at + LATE < now) {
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
    told: Past<Rc<Told>>,
    stand: Past<Stand>,
    permit: Past<Option<(Link, VoiceOpen, Ms)>>,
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
        for c in 0..self.clients.len() {
            let who = self.clients[c].who.clone();
            let guild = format!("g:{}", c % 3);
            self.books.moods.insert(who, Mood { guild, voice: self.rng.chance(0.9), foes: self.rng.chance(0.5), ..Mood::default() });
            self.truth.push(Truth::default());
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
                            let stand = if let VoiceDown::Person { who, post, epoch, .. } = &msg { Some((who.clone(), (*post, *epoch))) } else { None };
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
            Ev::Heard { c, place, msg } => self.headset(c, place, msg),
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
        let link = self.pipe(PeerId::Voice(a));
        (self.airs[a].link, self.airs[a].proof_life) = (Some(link), self.births);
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
        Some((port.checked_sub(INNER)? as usize, seat, key))
    }
    /// Une zone dit où sont ceux qui ont ouvert leur voix. Tous se tiennent à portée les uns des autres.
    pub(crate) fn spots(&mut self, h: usize) {
        let Some(place) = self.zone_place(h) else { return };
        let sees = h.is_multiple_of(2);
        if let Some(air) = self.airs.get_mut(place.0).filter(|_| sees) {
            air.sees.insert(place.1);
        }
        let living = self.hosts[h].toy.as_ref().map(|t| t.living()).unwrap_or_default();
        let step = |who: &str| who.get(3..).and_then(|n| n.parse().ok()).unwrap_or(0.0f32) * 0.4;
        let rows = living.iter().filter(|l| l.voice).map(|l| VoiceSpot { epoch: l.epoch, x: step(&l.who), y: 0.0, z: 0.0 }).collect();
        self.to_air(place, |a, seat, key| Ev::Post { a, seat, key, msg: PostUp::Spots { sees, rows } });
    }

    // -- les jeux -----------------------------------------------------------------------------
    /// Ce que le jeu de cette personne fait de sa voix, à chacun de ses pas.
    pub(crate) fn voice_step(&mut self, c: usize) {
        let now = self.now;
        let set = &self.clients[c].headset;
        // Une personne sur sept n'a pas de permis, et ne le demande même pas.
        if let Some(link) = self.clients[c].link
            && c % 7 != 6
            && now >= set.show_at
            && set.shown != Some(link)
        {
            let near = c % 7 != 5; // une autre n'a droit qu'à son groupe et à sa guilde
            let until = now + self.rng.within(120_000, 900_000);
            let account = account_name(if self.rng.chance(0.03) { c + 2 } else { c }); // parfois le permis de quelqu'un d'autre
            let good = !self.rng.chance(0.03);
            let open = VoiceOpen { near, party: true, guild: c % 5 != 4 };
            let permit = Gate::Permit { account, open, expires_ms: until, signature: [good as u8; 64] };
            self.clients[c].headset.shown = Some(link);
            if let Ok(permit) = permit.encode() {
                self.tell(c, ClientUp::Voice { permit });
            }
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
            && let Some((name, life)) = self.clients[c].headset.receipt.take()
        {
            self.report(c, name, life);
        }
    }
    /// Une tranche de la phrase en cours, ou de l'attente avant le premier mot.
    fn slice(&mut self, c: usize) {
        let walled = |h: &Host| h.toy.as_ref().is_some_and(|t| t.living().iter().any(|l| l.who == self.clients[c].who));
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
        let opus = vec![TOC, c as u8, channel as u8, phrase.left as u8];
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
            self.push(6000, Air_(Ev::Check { s: c, channel, from: since, to: self.now }));
        }
    }
    /// Signale une voix entendue. Une fois sur trois, le reçu est inventé ou emprunté.
    fn report(&mut self, c: usize, name: VoiceName, life: u64) {
        self.deeds += 1;
        let key = format!("{}:v{}", (self.now - OPENED) / 86_400_000, self.deeds);
        let VoiceName { who, channel, mut at_ms, mut proof, .. } = name;
        let honest = !self.rng.chance(0.33);
        let mut by = c;
        if !honest {
            match self.rng.below(3) {
                0 => at_ms += 1,
                1 => proof[self.rng.below(16) as usize] ^= 1,
                _ => by = (c + 1) % self.clients.len(),
            }
        }
        self.receipts.asked.insert(key.clone(), honest.then_some(life));
        let args = vec![Value::Text(who), Value::Int(at_ms as i64), channel.name().into(), Value::Text(hex(&proof))];
        self.tell(by, ClientUp::Act { key, command: "voice.report".into(), args });
    }
    pub(crate) fn voice_place(&mut self, c: usize, seat: u32, key: Key, port: u16) {
        self.note(|| format!("c:p{c} : place de voix {seat}"));
        let set = &mut self.clients[c].headset;
        if !(PUBLIC..INNER).contains(&port) {
            self.fail("un joueur a reçu l’adresse des serveurs de zone".into());
            return;
        }
        (set.place, set.since, set.pulse_at, set.phrase) = (Some(((port - PUBLIC) as usize, seat, key)), self.now, 0, None);
        set.names.clear();
        set.heard.clear();
    }
    pub(crate) fn voiceless(&mut self, c: usize, why: VoiceOff) {
        let wait = self.rng.within(1000, 30_000);
        let set = &mut self.clients[c].headset;
        if !self.now.is_multiple_of(4) {
            set.place = None; // une fois sur quatre, un jeu modifié continue comme si de rien n'était
        }
        if why == VoiceOff::Closed {
            (set.shown, set.show_at) = (None, self.now + wait); // son permis a expiré : il en demande un autre
        }
    }
    /// Une voix arrive dans le casque de quelqu'un.
    fn headset(&mut self, c: usize, place: Place, msg: TalkDown) {
        let (now, life) = (self.now, self.airs[place.0].proof_life);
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
            set.receipt = Some((n, life));
        }
        let mut wrong = None;
        for clip in clips.iter().filter(|c| !c.opus.is_empty()) {
            let (s, channel) = (clip.opus[1] as usize, VoiceChannel::ALL[clip.opus[2] as usize]);
            set.heard.insert((s, channel), now);
            if let Some((who, _, at)) = set.names.get_mut(&clip.voice) {
                *at = now;
                if *who != format!("c:p{s}") {
                    wrong = Some(format!("c:p{c} croit entendre {who} quand c:p{s} parle"));
                }
            }
        }
        if let Some(why) = wrong {
            self.fail(why);
        }
    }

    // -- ce qui est vrai ------------------------------------------------------------------------
    /// Le jeu montre un permis. Rend l'événement que la coquille en tirerait.
    pub(crate) fn permit_shown(&mut self, link: Link, c: usize, permit: &[u8]) -> Event {
        let Ok(Gate::Permit { account, open, expires_ms, signature }) = Gate::decode(permit) else { return Event::Permit { link, permit: None } };
        if signature[0] == 0 {
            return Event::Permit { link, permit: None };
        }
        let mine = account == account_name(c) && self.realm.as_ref().and_then(|r| r.person(&self.clients[c].who)).is_some_and(|p| p.client == Some(link));
        if mine {
            self.truth[c].permit.set(self.now, Some((link, open.clone(), expires_ms)));
        }
        Event::Permit { link, permit: Some(Permit { account, open, until: expires_ms }) }
    }
    /// Note où en est chacun, après chaque événement du Royaume. `books` : ses réglages ont pu changer aussi.
    pub(crate) fn witness(&mut self, books: bool) {
        // Le Royaume ne garde que des nombres. Un nombre qu'on ne reconnaît pas serait un compte que personne n'a dit.
        let names: HashMap<u64, usize> = match &self.realm {
            Some(r) if books => (0..self.clients.len()).map(|c| (r.number(&account_name(c)), account(c))).collect(),
            _ => HashMap::new(),
        };
        let list = |set: &BTreeSet<u64>| set.iter().map(|n| names.get(n).copied().unwrap_or(usize::MAX)).collect();
        for (c, k) in self.clients.iter().enumerate() {
            let p = self.realm.as_ref().and_then(|r| r.person(&k.who));
            let formed = |id: &u64| self.realm.as_ref().and_then(|r| r.party_of(&k.who)).is_some_and(|p| p.formed) && *id != 0;
            let stand = p.map(|p| Stand { client: p.client, party: p.party.filter(formed), scene: p.seat.here() }).unwrap_or_default();
            self.truth[c].stand.set(self.now, stand);
            if books || p.is_none() {
                let told = p.map(|p| Told { on: p.voice.on, silent: p.voice.silent, guild: p.guild.clone(), muted: list(&p.muted), blocked: list(&p.blocked) });
                self.truth[c].told.set(self.now, Rc::new(told.unwrap_or_default()));
            }
        }
    }
    /// `l` avait-elle le droit d'entendre `s` sur ce canal, à cet instant ?
    fn allowed(&self, l: usize, s: usize, channel: VoiceChannel, t: Ms) -> bool {
        let get = |c: usize| (self.truth[c].told.at(t), self.truth[c].stand.at(t), self.truth[c].permit.at(t));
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
                VoiceChannel::Near => ls.scene.is_some() && ls.scene == ss.scene && st.silent <= t,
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
        for c in [l, s] {
            let t = &self.truth[c];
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
        if let TalkDown::Mix { clips, names } = &msg {
            for clip in clips.iter().filter(|c| !c.opus.is_empty()) {
                let (s, channel) = (clip.opus[1] as usize, VoiceChannel::ALL[clip.opus[2] as usize]);
                self.score.clips += 1;
                match self.still(c, s, channel) {
                    Some(at) => self.score.voice_late = self.score.voice_late.max(self.now - at),
                    None => self.fail(format!("c:p{c} entend c:p{s} ({}) sans en avoir le droit", channel.name())),
                }
                if channel == VoiceChannel::Near {
                    let air = &self.airs[a];
                    let stand = |c: usize| air.stands.get(&self.clients[c].who).copied().unwrap_or_default();
                    let ((post, mine), (_, his)) = (stand(c), stand(s));
                    if air.sees.contains(&post) && !air.counted.contains(&(mine.min(his), mine.max(his))) {
                        self.fail(format!("c:p{c} entend c:p{s} avant que la zone ait compté les murs"));
                    }
                }
            }
            for n in names {
                self.receipts.given.insert((self.clients[c].who.clone(), n.who.clone(), n.at_ms));
            }
        }
        if let Some(lag) = self.datagram() {
            self.push(lag, Air_(Ev::Heard { c, place, msg }));
        }
    }
    /// Au calme, une phrase entière doit être arrivée à tous ceux qui y avaient droit du début à la fin.
    fn was_heard(&mut self, s: usize, channel: VoiceChannel, from: Ms, to: Ms) {
        let sure = |l: usize| {
            let mut turns = vec![from - 5000, from, to + 500];
            for c in [l, s] {
                let t = &self.truth[c];
                let changes = t.told.0.iter().map(|x| x.0).chain(t.stand.0.iter().map(|x| x.0)).chain(t.permit.0.iter().map(|x| x.0));
                turns.extend(changes.filter(|at| (from - 5000..to + 500).contains(at)));
            }
            turns.into_iter().all(|at| self.allowed(l, s, channel, at))
        };
        let seated = |c: usize| self.clients[c].headset.place.is_some() && self.clients[c].headset.since + 8000 < from;
        if !seated(s) {
            return;
        }
        let due: Vec<usize> = (0..self.clients.len()).filter(|l| *l != s && seated(*l) && sure(*l)).collect();
        for l in due {
            self.score.promised += 1;
            if self.clients[l].headset.heard.get(&(s, channel)).is_none_or(|at| *at < from) {
                self.fail(format!("c:p{l} n’a rien entendu de c:p{s} ({}), qui a parlé de {} à {}", channel.name(), from - OPENED, to - OPENED));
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
        let (c, other) = (self.rng.below(n) as usize, account(self.rng.below(n) as usize));
        let (who, roll, coin) = (self.clients[c].who.clone(), self.rng.below(100), self.rng.chance(0.5));
        if roll < 5 {
            // Une personne de l'équipe a relu : par le Royaume, comme en vrai.
            self.realm_event(Event::Quiet { who, hours: coin as u16 });
            return;
        }
        let (silence, guild, voice) = (self.now + self.rng.below(60_000), format!("g:{}", self.rng.below(3)), self.rng.chance(0.85));
        let flip = |set: &mut BTreeSet<usize>| {
            if !set.remove(&other) && other != account(c) {
                set.insert(other);
            }
        };
        // Couper et bloquer valent pour les deux personnages du compte ; le reste, pour un seul.
        let both = (20..75).contains(&roll);
        for k in (0..self.clients.len()).filter(|k| *k == c || both && account(*k) == account(c)) {
            let who = &self.clients[k].who;
            let Some(m) = self.books.moods.get_mut(who) else { continue };
            match roll {
                5..15 => m.voice = voice,
                15..20 => m.foes = coin,
                20..45 => flip(&mut m.shut),
                45..75 => flip(&mut m.blocked),
                75..85 => m.silent = if coin { silence } else { 0 },
                _ => m.guild = if coin { guild.clone() } else { String::new() },
            }
            let msg = if roll < 85 { m.shut(who) } else { m.ties(who) };
            self.books_say(msg);
        }
    }
    pub(crate) fn books_say(&mut self, msg: LedgerUp) {
        if let (Some(link), Ok(bytes)) = (self.books.link, msg.encode()) {
            self.up_send(link, bytes);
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
        for (c, k) in self.clients.iter().enumerate() {
            let (told, stand, permit) = (self.truth[c].told.at(self.now), self.truth[c].stand.at(self.now), self.truth[c].permit.at(self.now));
            let good = |at: Ms| permit.as_ref().is_some_and(|(link, _, until)| stand.client == Some(*link) && *until > at);
            if good(self.now) != good(self.now + 5000) || k.headset.since + 5000 > self.now {
                continue; // un permis qui expire à cet instant
            }
            if (told.on && good(self.now)) != known(k.headset.place) && self.now >= k.headset.show_at + 5000 {
                bad.push(format!("{} : voix {}, permis {permit:?}, place {:?}", k.who, told.on, k.headset.place.map(|p| (p.0, p.1))));
            }
            if realm.voice_open(&k.who).is_some() != (told.on && good(self.now)) {
                bad.push(format!("{} : le Royaume se trompe sur sa voix", k.who));
            }
            let mood = self.books.moods.get(&k.who).cloned().unwrap_or_default();
            if (mood.voice, &mood.shut, &mood.blocked, &mood.guild) != (told.on, &told.muted, &told.blocked, &told.guild) {
                bad.push(format!("{} : le Royaume n’a pas les réglages du grand livre : {:?}, {:?}", k.who, mood.shut(&k.who), told));
            }
        }
        for (h, host) in self.hosts.iter().enumerate() {
            if host.link.is_some() && !known(self.zone_place(h)) {
                bad.push(format!("z{h} n’a pas de place chez le relais"));
            }
            for l in host.toy.as_ref().map(|t| t.living()).unwrap_or_default() {
                if realm.person(&l.who).is_some_and(|p| p.epoch == l.epoch && p.voice.open() != l.voice) {
                    bad.push(format!("z{h} ne sait pas s’il faut dire où est {}", l.who));
                }
            }
        }
    }
}

/// Les reçus vraiment donnés, et les signalements envoyés : la vie du Royaume qui les a signés, ou rien s'ils sont faux.
#[derive(Default)]
pub(crate) struct Receipts {
    pub given: BTreeSet<(String, String, Ms)>,
    pub asked: HashMap<String, Option<u64>>,
}
