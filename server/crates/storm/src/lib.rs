//! Tempête : un monde entier dans un seul fil, avec le vrai Royaume et le vrai relais vocal (Rust), et les vrais liens de zone (C++).
//!
//! Le réseau, l'horloge et les pannes sont simulés et tirés d'une graine : un échec se rejoue à l'identique. Des joueurs
//! au hasard entrent, se battent, passent des portes, forment des groupes et coupent leur jeu, pendant que les liens
//! tombent, que des processus meurent, se figent ou redémarrent. Après chaque événement, on vérifie ce qui doit rester vrai.
mod air;
pub mod toy;

use aelyra_realm::{
    Action, Birth, Event, Link, Ms, Passport, Realm, Scene, Seat,
    rules::{Promise, Rules},
};
use aelyra_wire::*;
use std::{
    cmp::Reverse,
    collections::{BTreeMap, BTreeSet, BinaryHeap, HashMap},
    sync::Arc,
};
use toy::Toy;

/// Générateur minuscule et rejouable.
pub struct Rng(pub u64);
impl Rng {
    pub fn draw(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    pub fn below(&mut self, n: u64) -> u64 {
        self.draw() % n.max(1)
    }
    pub fn within(&mut self, low: u64, high: u64) -> u64 {
        low + self.below(high - low + 1)
    }
    pub fn chance(&mut self, p: f64) -> bool {
        (self.draw() >> 11) as f64 / (1u64 << 53) as f64 <= p
    }
    pub fn pick<'a, T>(&mut self, rows: &'a [T]) -> Option<&'a T> {
        if rows.is_empty() { None } else { rows.get(self.below(rows.len() as u64) as usize) }
    }
}

#[derive(Clone, Copy)]
pub struct Config {
    pub people: usize,
    pub hosts: usize,
    pub slots: u8,
    pub soft: usize,
    pub hard: usize,
    pub storm: Ms,
    pub calm: Ms,
    /// Une panne toutes les tant de millisecondes, en moyenne. 0 : aucune.
    pub fault_every: Ms,
}
impl Default for Config {
    fn default() -> Self {
        Self { people: 20, hosts: 4, slots: 5, soft: 4, hard: 6, storm: 15 * 60_000, calm: 5 * 60_000, fault_every: 12_000 }
    }
}

#[derive(Clone, Copy, Debug, Default)]
pub struct Score {
    pub events: u64,
    pub arrivals: u64,
    pub transfers: u64,
    pub cuts: u64,
    pub zone_crashes: u64,
    pub zone_pauses: u64,
    pub realm_crashes: u64,
    pub splits: u64,
    pub ledger_cuts: u64,
    pub facts: u64,
    pub acts: u64,
    pub setbacks: u64,
    pub runs: u64,
    pub relay_cuts: u64,
    pub relay_pauses: u64,
    pub relay_crashes: u64,
    pub phrases: u64,
    /// Tranches de voix remises, et phrases dont on a vérifié qu'elles étaient bien arrivées à quelqu'un.
    pub clips: u64,
    pub promised: u64,
    pub reports: u64,
    /// Le plus long moment où une voix a survécu au droit de l'entendre, en millisecondes.
    pub voice_late: Ms,
}
impl Score {
    pub fn add(&mut self, o: &Score) {
        self.events += o.events;
        self.arrivals += o.arrivals;
        self.transfers += o.transfers;
        self.cuts += o.cuts;
        self.zone_crashes += o.zone_crashes;
        self.zone_pauses += o.zone_pauses;
        self.realm_crashes += o.realm_crashes;
        self.splits += o.splits;
        self.ledger_cuts += o.ledger_cuts;
        self.facts += o.facts;
        self.acts += o.acts;
        self.setbacks += o.setbacks;
        self.runs += o.runs;
        self.relay_cuts += o.relay_cuts;
        self.relay_pauses += o.relay_pauses;
        self.relay_crashes += o.relay_crashes;
        self.phrases += o.phrases;
        self.clips += o.clips;
        self.promised += o.promised;
        self.reports += o.reports;
        self.voice_late = self.voice_late.max(o.voice_late);
    }
}

enum Ev {
    Ring,
    RealmBirth,
    ToRealm {
        link: Link,
        bytes: Vec<u8>,
    },
    RealmDown {
        link: Link,
    },
    HostBirth {
        h: usize,
    },
    HostTick {
        h: usize,
        life: u32,
    },
    HostDial {
        h: usize,
        life: u32,
    },
    HostResume {
        h: usize,
        life: u32,
    },
    ToHost {
        h: usize,
        link: Link,
        bytes: Vec<u8>,
    },
    HostDown {
        h: usize,
        link: Link,
    },
    HangUp {
        h: usize,
        life: u32,
        conn: u32,
        politely: bool,
    },
    LedgerDial,
    ToLedger {
        link: Link,
        bytes: Vec<u8>,
    },
    LedgerDown {
        link: Link,
    },
    OldDial,
    ToOld {
        link: Link,
        bytes: Vec<u8>,
    },
    Step {
        c: usize,
    },
    ToClient {
        c: usize,
        link: Link,
        bytes: Vec<u8>,
    },
    ClientDown {
        c: usize,
        link: Link,
    },
    Resend {
        c: usize,
        key: String,
    },
    Login {
        c: usize,
        port: u16,
        ticket: [u8; 16],
        conn: u32,
    },
    GameLost {
        c: usize,
        conn: u32,
    },
    Fault,
    Quiet,
    /// Tout ce qui touche au relais vocal.
    Air(air::Ev),
}

/// Une connexion entre le Royaume et un pair : deux files qui gardent l'ordre, et le moment où chacune cesse de livrer.
struct Pipe {
    peer: PeerId,
    up_last: Ms,
    down_last: Ms,
    up_until: Ms,
    down_until: Ms,
    dead: bool,
}
#[derive(Clone, Copy, PartialEq)]
enum PeerId {
    Client(usize),
    Host(usize),
    Ledger,
    /// Un grand livre d'avant, resté allumé sur une autre machine. Il rappelle, et rien de vrai ne doit lui parvenir.
    Old,
    Voice(usize),
}

struct Host {
    toy: Option<Toy>,
    life: u32,
    boot: u64,
    link: Option<Link>,
    paused: Option<Vec<Ev>>,
    /// Horloge propre : départ et dérive.
    offset: Ms,
    drift: f64,
    keep_at: Ms,
    /// Jusqu'à cette heure, le réseau entre ce serveur et le Royaume est coupé. Les joueurs, eux, passent toujours.
    alone: Ms,
}

#[derive(Default)]
struct Client {
    who: String,
    link: Option<Link>,
    dial_at: Ms,
    enter_at: Ms,
    want: bool,
    rest_until: Ms,
    /// Connexion de jeu : (hôte, vie de l'hôte, numéro).
    game: Option<(usize, u32, u32)>,
    login: Option<u32>,
    region: String,
    acts: BTreeMap<String, (String, bool)>,
    invited: Option<String>,
    fighting: bool,
    headset: air::Headset,
}

/// Le grand livre de l'essai : il n'exécute une clé qu'une fois, comme le vrai.
#[derive(Default)]
struct Books {
    link: Option<Link>,
    done: HashMap<(String, String), String>,
    /// Demandes refusées : elles le restent, même si la même clé revient quand elle aurait pu passer.
    turned: BTreeSet<(String, String)>,
    deeds: HashMap<String, u32>,
    party: HashMap<String, u64>,
    place: HashMap<String, (String, String)>,
    runs: BTreeMap<String, BTreeSet<String>>,
    /// Tous ceux qui ont fait partie d'une expédition, même finie.
    ever: BTreeMap<String, BTreeSet<String>>,
    seen_in: BTreeSet<(String, String)>,
    count: u64,
    moods: HashMap<String, air::Mood>,
}

pub struct Storm {
    cfg: Config,
    rng: Rng,
    rules: Arc<Rules>,
    now: Ms,
    seq: u64,
    heap: BinaryHeap<Reverse<(Ms, u64)>>,
    todo: HashMap<u64, Ev>,
    realm: Option<Realm>,
    awaited: Vec<String>,
    promise: Option<Promise>,
    ledger_boot: u64,
    barred: Vec<(String, Ms)>,
    births: u64,
    pipes: HashMap<Link, Pipe>,
    links: Link,
    conns: u32,
    deeds: u64,
    hosts: Vec<Host>,
    clients: Vec<Client>,
    books: Books,
    calm_at: Ms,
    ring_at: Option<Ms>,
    // ce que l'on surveille
    /// Pas faits par chaque personnage, et dernier serveur à l'avoir fait vivre.
    peak: HashMap<String, u64>,
    /// Ce qu'il avait fait avant une vraie perte : un vieux dossier peut resurgir quand toutes les copies récentes ont disparu.
    former: HashMap<String, (u64, u64)>,
    holder: HashMap<String, usize>,
    /// Personnages dont la dernière copie s'est vraiment perdue : eux seuls ont le droit de revenir en arrière.
    excused: BTreeSet<String>,
    owed: HashMap<String, (String, usize, u32)>,
    refused: BTreeSet<String>,
    acked: BTreeSet<String>,
    /// Portes que l'équipe a fermées, et jusqu'à quand.
    shut: HashMap<String, Ms>,
    // la voix
    voice_rules: aelyra_voice::rules::Rules,
    airs: Vec<air::Air>,
    truth: Vec<air::Truth>,
    receipts: air::Receipts,
    pub score: Score,
    pub faults: Vec<String>,
    pub trace: Option<Vec<String>>,
}

const OPENED: Ms = 1_800_000_000_000;

/// Les vraies données du jeu, pour le Royaume et pour le relais vocal.
pub struct Data {
    pub realm: Rules,
    pub voice: aelyra_voice::rules::Rules,
}

impl Storm {
    pub fn new(seed: u64, cfg: Config, data: &Data) -> Self {
        let cfg = Config { slots: cfg.slots - (seed % 2) as u8, ..cfg }; // une graine sur deux manque de place
        let mut rules = data.realm.clone();
        for r in &mut rules.regions {
            (r.soft, r.hard) = if r.kind == aelyra_realm::rules::Kind::Instance { (8, 8) } else { (cfg.soft, cfg.hard) };
            r.max = 6;
        }
        let mut rng = Rng(seed);
        let now = OPENED + rng.below(rules.lap);
        let mut s = Self {
            cfg,
            now,
            seq: 0,
            heap: BinaryHeap::new(),
            todo: HashMap::new(),
            realm: None,
            awaited: vec![],
            promise: None,
            ledger_boot: 0,
            barred: vec![],
            births: seed << 20,
            pipes: HashMap::new(),
            links: 0,
            conns: 0,
            deeds: 0,
            hosts: vec![],
            clients: vec![],
            books: Books::default(),
            calm_at: now + cfg.storm,
            ring_at: None,
            peak: HashMap::new(),
            former: HashMap::new(),
            holder: HashMap::new(),
            excused: BTreeSet::new(),
            owed: HashMap::new(),
            refused: BTreeSet::new(),
            acked: BTreeSet::new(),
            shut: HashMap::new(),
            voice_rules: data.voice.clone(),
            airs: vec![],
            truth: vec![],
            receipts: air::Receipts::default(),
            score: Score::default(),
            faults: vec![],
            trace: None,
            rules: Arc::new(rules),
            rng,
        };
        s.push(0, Ev::RealmBirth);
        s.push(100, Ev::LedgerDial);
        for h in 0..cfg.hosts {
            let (offset, drift) = (s.rng.below(1 << 40), 1.0 + (s.rng.below(4001) as f64 - 2000.0) / 100_000.0);
            s.hosts.push(Host { toy: None, life: 0, boot: 0, link: None, paused: None, offset, drift, keep_at: 0, alone: 0 });
            let at = s.rng.below(3000);
            s.push(at, Ev::HostBirth { h });
        }
        for c in 0..cfg.people {
            s.clients.push(Client { who: format!("c:p{c}"), want: true, ..Default::default() });
            let at = s.rng.below(20_000);
            s.push(at, Ev::Step { c });
        }
        if cfg.fault_every > 0 {
            s.push(30_000, Ev::Fault);
        }
        s.push(cfg.storm + cfg.calm / 2, Ev::Quiet);
        s.air_start();
        s
    }

    fn push(&mut self, after: Ms, ev: Ev) {
        self.push_at(self.now + after, ev);
    }
    fn push_at(&mut self, at: Ms, ev: Ev) {
        self.seq += 1;
        self.heap.push(Reverse((at.max(self.now), self.seq)));
        self.todo.insert(self.seq, ev);
    }
    fn note(&mut self, line: impl FnOnce() -> String) {
        if let Some(t) = &mut self.trace {
            let line = line();
            t.push(format!("{:>9} {line}", self.now - OPENED));
        }
    }
    fn fail(&mut self, why: String) {
        if self.faults.len() < 20 {
            self.note(|| format!("!!! {why}"));
            self.faults.push(format!("[{} ms] {why}", self.now - OPENED));
        }
    }

    /// Joue la tempête puis le calme. Rend la liste des promesses rompues.
    pub fn run(&mut self) -> &[String] {
        let mut end = self.calm_at + self.cfg.calm;
        self.until(end);
        // Le monde continue de vivre : un passage peut être en route à cet instant précis. Il doit exister un moment proche
        // où tout le monde est d'accord sur tout.
        for _ in 0..30 {
            if !self.faults.is_empty() || self.unsettled().is_empty() {
                return &self.faults;
            }
            end += 1000;
            self.until(end);
        }
        for why in self.unsettled() {
            self.fail(why);
        }
        &self.faults
    }
    fn until(&mut self, end: Ms) {
        while let Some(Reverse((at, seq))) = self.heap.peek().copied() {
            if at > end || !self.faults.is_empty() {
                break;
            }
            self.heap.pop();
            self.now = at;
            let Some(ev) = self.todo.remove(&seq) else { continue };
            self.score.events += 1;
            self.play(ev);
        }
    }

    fn play(&mut self, ev: Ev) {
        // Un processus figé ne lit rien : ce qui lui arrive attend son réveil.
        if let Ev::ToHost { h, .. } | Ev::HostDown { h, .. } | Ev::HangUp { h, .. } | Ev::HostTick { h, .. } | Ev::HostDial { h, .. } = &ev
            && let Some(waiting) = &mut self.hosts[*h].paused
        {
            waiting.push(ev);
            return;
        }
        match ev {
            Ev::Ring => {
                if self.ring_at == Some(self.now) {
                    self.ring_at = None;
                    self.realm_event(Event::Tick);
                }
            }
            Ev::RealmBirth => self.realm_birth(),
            Ev::ToRealm { link, bytes } => self.to_realm(link, &bytes),
            Ev::RealmDown { link } => self.realm_event(Event::Down { link }),
            Ev::HostBirth { h } => self.host_birth(h),
            Ev::HostTick { h, life } => {
                if self.hosts[h].life == life && self.hosts[h].toy.is_some() {
                    let keep = self.now >= self.hosts[h].keep_at;
                    if keep {
                        self.hosts[h].keep_at = self.now + 30_000;
                    }
                    self.host(h, |t, now| {
                        t.tick(now);
                        if keep {
                            t.keep(now);
                        }
                    });
                    self.spots(h);
                    self.push(500, Ev::HostTick { h, life });
                }
            }
            Ev::HostDial { h, life } => self.host_dial(h, life),
            Ev::HostResume { h, life } => self.host_resume(h, life),
            Ev::ToHost { h, link, bytes } => {
                if self.hosts[h].link == Some(link) {
                    self.host(h, |t, now| t.receive(now, &bytes));
                }
            }
            Ev::HostDown { h, link } => {
                if self.hosts[h].link == Some(link) {
                    self.hosts[h].link = None;
                    self.host(h, |t, now| t.disconnected(now));
                    let (life, wait) = (self.hosts[h].life, self.rng.within(200, 4000));
                    self.push(wait, Ev::HostDial { h, life });
                }
            }
            Ev::HangUp { h, life, conn, politely } => {
                if self.hosts[h].life == life {
                    self.host(h, |t, now| t.hangup(now, conn, politely));
                }
            }
            Ev::LedgerDial => self.ledger_dial(),
            Ev::ToLedger { link, bytes } => self.to_ledger(link, &bytes),
            Ev::OldDial => {
                if self.realm.is_some() {
                    let link = self.pipe(PeerId::Old);
                    self.realm_event(Event::Ledger { link });
                }
            }
            Ev::ToOld { link, bytes } => match LedgerDown::decode(&bytes) {
                Ok(LedgerDown::Hello { .. }) => {
                    if let Ok(bytes) = (LedgerUp::Here { contract: CONTRACT, boot: OPENED - 1 }).encode() {
                        self.up_send(link, bytes);
                    }
                }
                Ok(m @ (LedgerDown::Act { .. } | LedgerDown::Fact { .. } | LedgerDown::Ask { .. })) => self.fail(format!("un grand livre périmé a reçu {m:?}")),
                _ => {}
            },
            Ev::LedgerDown { link } => {
                if self.books.link == Some(link) {
                    self.books.link = None;
                    let wait = self.rng.within(100, 8000);
                    self.push(wait, Ev::LedgerDial);
                }
            }
            Ev::Step { c } => self.client_step(c),
            Ev::ToClient { c, link, bytes } => self.to_client(c, link, &bytes),
            Ev::ClientDown { c, link } => {
                if self.clients[c].link == Some(link) {
                    self.clients[c].link = None;
                    self.clients[c].dial_at = self.now + self.rng.within(200, 5000);
                }
            }
            Ev::Resend { c, key } => {
                if let Some((deed, _)) = self.clients[c].acts.get(&key).cloned() {
                    self.tell(c, ClientUp::Act { key, command: "essai".into(), args: vec![deed.as_str().into()] });
                }
            }
            Ev::Login { c, port, ticket, conn } => self.login(c, port, ticket, conn),
            Ev::GameLost { c, conn } => {
                let k = &mut self.clients[c];
                if k.game.is_some_and(|g| g.2 == conn) {
                    k.game = None;
                }
                if k.login == Some(conn) {
                    k.login = None;
                }
            }
            Ev::Fault => self.fault(),
            // L'équipe a fini ses mises à jour : tous les serveurs accueillent de nouveau.
            Ev::Quiet => (0..self.hosts.len()).for_each(|h| self.realm_event(Event::Drain { zone: format!("z{h}"), on: false })),
            Ev::Air(ev) => self.air_play(ev),
        }
    }

    // -- le Royaume ----------------------------------------------------------------------
    fn realm_birth(&mut self) {
        self.births += 1;
        let mut seed = [7; 32];
        seed[..8].copy_from_slice(&self.births.to_le_bytes());
        self.note(|| "Royaume : démarrage".into());
        self.ring_at = None;
        // L'équipe change parfois la durée du bail entre deux vies. Ce qu'un vrai disque aurait gardé dit combien attendre.
        let mut rules = (*self.rules).clone();
        rules.times.lease = [60_000, 45_000, 2 * rules.times.zone_silence][self.births as usize % 3];
        let lease = self.promise.map_or(0, |p| p.longest(self.now.saturating_sub(60_000)));
        self.promise = Some(Promise::new(lease, rules.times.lease, self.now));
        let (awaited, ledger_boot, barred) = (self.awaited.clone(), self.ledger_boot, self.barred.clone());
        self.realm = Some(Realm::new(Arc::new(rules), Birth { now: self.now, opened: OPENED, seed, awaited, lease, ledger_boot, barred }));
        self.realm_event(Event::Tick);
    }
    fn realm_event(&mut self, ev: Event) {
        let Some(realm) = &mut self.realm else { return };
        let before = realm.tally.transfers;
        let books = matches!(ev, Event::FromLedger { .. });
        let mut out = vec![];
        realm.handle(self.now, ev, &mut out);
        let bad = realm.audit();
        let next = realm.deadline();
        self.score.transfers += realm.tally.transfers - before;
        if realm.tally.broken > 0 {
            self.fail("un message n’a pas pu être écrit".into());
        }
        if let Some(why) = bad.into_iter().next() {
            self.fail(format!("royaume : {why}"));
        }
        self.witness(books);
        for a in out {
            match a {
                Action::Send { to, bytes, .. } => to.into_iter().for_each(|l| self.down_send(l, bytes.to_vec())),
                Action::Close { link } => self.realm_closes(link),
                Action::Zones { ids } => {
                    // Un serveur disparu de cette liste a gardé le silence plus longtemps que son bail : le Royaume l'a abandonné.
                    self.note(|| format!("serveurs vivants : {}", ids.join(" ")));
                    let gone: Vec<usize> = self.awaited.iter().filter(|z| !ids.contains(z)).filter_map(|z| z[1..].parse().ok()).collect();
                    self.awaited = ids;
                    gone.into_iter().for_each(|h| self.abandoned(h));
                }
                Action::Ledger { boot } => self.ledger_boot = boot,
                Action::Barred { rows } => self.barred = rows,
                Action::Signal { who, kind, detail } => self.note(|| format!("signal {kind} {who} {detail}")),
                Action::Report { by, who, blame: Blame::Voice, heard, .. } => {
                    self.score.reports += 1;
                    let at = heard.first().map_or(0, |(at, _)| *at);
                    if !self.receipts.given.contains(&(by.clone(), who.clone(), at)) {
                        self.fail(format!("{by} signale {who}, que personne ne lui a fait entendre"));
                    }
                }
                Action::Report { .. } => {}
            }
        }
        if let Some(at) = next.map(|at| at.max(self.now))
            && self.ring_at.is_none_or(|r| at < r)
        {
            self.ring_at = Some(at);
            self.push_at(at, Ev::Ring);
        }
    }
    fn to_realm(&mut self, link: Link, bytes: &[u8]) {
        let Some(peer) = self.pipes.get(&link).map(|p| p.peer) else { return };
        let ev = match peer {
            PeerId::Client(c) => ClientUp::decode(bytes).map(|msg| match msg {
                ClientUp::Voice { permit } => self.permit_shown(link, c, &permit),
                msg => Event::FromClient { link, msg },
            }),
            PeerId::Voice(_) => VoiceUp::decode(bytes).map(|msg| Event::FromVoice { link, msg }),
            PeerId::Host(_) => ZoneUp::decode(bytes).map(|msg| Event::FromZone { link, msg }),
            PeerId::Ledger | PeerId::Old => LedgerUp::decode(bytes).map(|msg| Event::FromLedger { link, msg }),
        };
        match ev {
            Ok(ev) => {
                self.note(|| {
                    let text = format!("{ev:?}");
                    if text.contains("Beat") { String::new() } else { format!("-> {}", text.chars().take(6000).collect::<String>()) }
                });
                self.realm_event(ev);
            }
            Err(why) => self.fail(format!("message illisible pour le Royaume : {why}")),
        }
    }

    // -- tuyaux --------------------------------------------------------------------------
    fn pipe(&mut self, peer: PeerId) -> Link {
        self.links += 1;
        self.pipes.insert(self.links, Pipe { peer, up_last: 0, down_last: 0, up_until: Ms::MAX, down_until: Ms::MAX, dead: false });
        self.links
    }
    fn lag(&mut self) -> Ms {
        if self.rng.chance(0.02) { self.rng.within(100, 2500) } else { self.rng.within(1, 60) }
    }
    fn up_send(&mut self, link: Link, bytes: Vec<u8>) {
        let lag = self.lag();
        let now = self.now;
        let Some(p) = self.pipes.get_mut(&link).filter(|p| !p.dead) else { return };
        let at = (now + lag).max(p.up_last);
        p.up_last = at;
        if at <= p.up_until {
            self.push_at(at, Ev::ToRealm { link, bytes });
        }
    }
    fn down_send(&mut self, link: Link, bytes: Vec<u8>) {
        if let Some(PeerId::Host(h)) = self.pipes.get(&link).map(|p| p.peer)
            && let Ok(msg) = ZoneDown::decode(&bytes)
            && !matches!(msg, ZoneDown::Beat { .. })
        {
            self.note(|| format!("<- z{h} {msg:?}"));
            if let ZoneDown::Expect { who, .. } = &msg
                && self.realm.as_ref().is_some_and(|r| !r.awake())
            {
                self.fail(format!("{who} est placé dans z{h} alors qu’un serveur encore muet le tient peut-être"));
            }
        }
        if let Some(PeerId::Client(c)) = self.pipes.get(&link).map(|p| p.peer)
            && self.shut.get(&self.clients[c].who).is_some_and(|until| *until > self.now)
            && let Ok(ClientDown::Welcome { who, .. }) = ClientDown::decode(&bytes)
        {
            self.fail(format!("{who} entre alors que l’équipe lui ferme la porte"));
        }
        let lag = self.lag();
        let now = self.now;
        let Some(p) = self.pipes.get_mut(&link).filter(|p| !p.dead) else { return };
        let at = (now + lag).max(p.down_last);
        p.down_last = at;
        if at > p.down_until {
            return;
        }
        let ev = match p.peer {
            PeerId::Client(c) => Ev::ToClient { c, link, bytes },
            PeerId::Host(h) => Ev::ToHost { h, link, bytes },
            PeerId::Ledger => Ev::ToLedger { link, bytes },
            PeerId::Old => Ev::ToOld { link, bytes },
            PeerId::Voice(a) => Ev::Air(air::Ev::FromRealm { a, link, bytes }),
        };
        self.push_at(at, ev);
    }
    fn peer_down(peer: PeerId, link: Link) -> Ev {
        match peer {
            PeerId::Client(c) => Ev::ClientDown { c, link },
            PeerId::Host(h) => Ev::HostDown { h, link },
            PeerId::Ledger | PeerId::Old => Ev::LedgerDown { link },
            PeerId::Voice(a) => Ev::Air(air::Ev::Down { a, link }),
        }
    }
    /// Le Royaume ferme : ce qu'il a déjà écrit arrive encore, puis le pair apprend la fin.
    fn realm_closes(&mut self, link: Link) {
        let Some(p) = self.pipes.get_mut(&link).filter(|p| !p.dead) else { return };
        p.dead = true;
        let (peer, at) = (p.peer, p.down_last);
        self.push_at(at + 1, Self::peer_down(peer, link));
    }
    /// Le pair ferme : même chose dans l'autre sens.
    fn peer_closes(&mut self, link: Link) {
        let Some(p) = self.pipes.get_mut(&link).filter(|p| !p.dead) else { return };
        p.dead = true;
        let at = p.up_last;
        self.push_at(at + 1, Ev::RealmDown { link });
    }
    /// Le fil est coupé : chaque côté perd la fin de ce qu'il attendait, et l'apprend à son heure, parfois très tard.
    fn cut(&mut self, link: Link) {
        let (up, down) = (self.rng.below(2500), self.rng.below(2500));
        let late = |r: &mut Rng| if r.chance(0.3) { r.within(5000, 40_000) } else { r.below(1500) };
        let (a, b) = (late(&mut self.rng), late(&mut self.rng));
        let now = self.now;
        let Some(p) = self.pipes.get_mut(&link).filter(|p| !p.dead) else { return };
        (p.dead, p.up_until, p.down_until) = (true, now + up, now + down);
        let peer = p.peer;
        self.score.cuts += 1;
        self.push(up + a, Ev::RealmDown { link });
        self.push(down + b, Self::peer_down(peer, link));
        // Ce qui était en vol au-delà de la coupure n'arrive pas.
        let lost: Vec<u64> = self
            .heap
            .iter()
            .filter(|Reverse((at, seq))| {
                matches!(self.todo.get(seq), Some(Ev::ToRealm { link: l, .. }) if *l == link && *at > now + up)
                    || matches!(self.todo.get(seq), Some(Ev::ToClient { link: l, .. } | Ev::ToHost { link: l, .. } | Ev::ToLedger { link: l, .. } | Ev::Air(air::Ev::FromRealm { link: l, .. })) if *l == link && *at > now + down)
            })
            .map(|Reverse((_, seq))| *seq)
            .collect();
        for seq in lost {
            self.todo.remove(&seq);
        }
    }

    // -- serveurs de zone -----------------------------------------------------------------
    fn host_now(&self, h: usize) -> Ms {
        let host = &self.hosts[h];
        host.offset + ((self.now - OPENED) as f64 * host.drift) as Ms
    }
    fn host_birth(&mut self, h: usize) {
        let load = self.rng.within(200, 9000);
        let boot = self.now;
        let slots = self.cfg.slots;
        let host = &mut self.hosts[h];
        host.life += 1;
        host.boot = boot;
        host.toy = Some(Toy::new(&format!("z{h}"), boot, 7000 + h as u16, slots, load));
        (host.link, host.paused) = (None, None);
        let life = host.life;
        self.note(|| format!("z{h} : démarrage {life}"));
        self.push(1, Ev::HostTick { h, life });
        self.push(50, Ev::HostDial { h, life });
    }
    fn host_dial(&mut self, h: usize, life: u32) {
        if self.hosts[h].life != life || self.hosts[h].toy.is_none() || self.hosts[h].link.is_some() {
            return;
        }
        if self.realm.is_none() || self.now < self.hosts[h].alone {
            let wait = self.rng.within(500, 3000);
            self.push(wait, Ev::HostDial { h, life });
            return;
        }
        let link = self.pipe(PeerId::Host(h));
        self.hosts[h].link = Some(link);
        self.host(h, |t, now| t.connected(now));
        self.realm_event(Event::Zone { link, id: format!("z{h}") });
    }
    fn host_resume(&mut self, h: usize, life: u32) {
        if self.hosts[h].life != life {
            return;
        }
        let Some(waiting) = self.hosts[h].paused.take() else { return };
        self.note(|| format!("z{h} : réveil"));
        let mut ticked = false;
        // Un hôte peut lire ses messages avant ou après son premier battement : les deux doivent être sûrs.
        if self.rng.chance(0.5) {
            self.host(h, |t, now| t.tick(now));
            ticked = true;
        }
        for ev in waiting {
            self.play(ev);
        }
        if !ticked {
            self.host(h, |t, now| t.tick(now));
        }
        self.push(500, Ev::HostTick { h, life });
        let mine: Vec<String> = self.hosts[h].toy.as_ref().map(|t| t.living().into_iter().map(|l| l.who).collect()).unwrap_or_default();
        for who in mine {
            self.alone(h, &who);
        }
    }

    /// Fait agir un serveur de zone, puis envoie ses messages et lit ce qui s'y est passé.
    fn host<R>(&mut self, h: usize, act: impl FnOnce(&mut Toy, Ms) -> R) -> Option<R> {
        let now = self.host_now(h);
        let toy = self.hosts[h].toy.as_mut()?;
        let result = act(toy, now);
        let mut out = vec![];
        while let Some(bytes) = toy.out() {
            out.push(bytes);
        }
        let mut events = vec![];
        while let Some(line) = toy.event() {
            events.push(line);
        }
        let cut = toy.cut();
        for line in events {
            self.host_event(h, &line);
        }
        if let Some(link) = self.hosts[h].link {
            for bytes in out {
                self.up_send(link, bytes);
            }
            if cut {
                self.peer_closes(link);
                self.hosts[h].link = None;
                self.hosts[h].toy.as_mut()?.disconnected(now);
                let (life, wait) = (self.hosts[h].life, self.rng.within(200, 3000));
                self.push(wait, Ev::HostDial { h, life });
            }
        }
        Some(result)
    }

    /// Personne d'autre ne doit faire vivre ce personnage. Un processus figé ne fait rien vivre : on le vérifie à son réveil.
    fn alone(&mut self, h: usize, who: &str) {
        for o in 0..self.hosts.len() {
            let host = &self.hosts[o];
            if o != h && host.paused.is_none() && host.toy.as_ref().is_some_and(|t| t.living().iter().any(|l| l.who == who)) {
                self.fail(format!("{who} vit à la fois dans z{h} et z{o}"));
            }
        }
    }

    fn host_event(&mut self, h: usize, line: &str) {
        self.note(|| format!("z{h} : {line}"));
        let mut w = line.split(' ');
        let (kind, who) = (w.next().unwrap_or_default(), w.next().unwrap_or_default().to_owned());
        match kind {
            "bug" => self.fail(format!("z{h} : {line}")),
            "spawn" => {
                self.score.arrivals += 1;
                self.alone(h, &who);
                let steps: u64 = w.next().and_then(|s| s.parse().ok()).unwrap_or(0);
                let peak = self.peak.get(&who).copied().unwrap_or(0);
                if steps < peak {
                    self.score.setbacks += 1;
                    let former = self.former.entry(who.clone()).or_default();
                    *former = (former.0.max(peak), steps);
                    if !self.excused.contains(&who) {
                        self.fail(format!("{who} revient à {steps} pas au lieu de {peak}, sans qu’aucune copie n’ait été perdue"));
                    }
                }
                // Un dossier plus avancé peut revenir d'un serveur qu'on croyait perdu, si rien de plus récent n'a été écrit depuis.
                let (former, since) = self.former.get(&who).copied().unwrap_or((0, u64::MAX));
                if steps > peak && !(steps <= former && (peak == since || self.excused.contains(&who))) {
                    self.fail(format!("{who} arrive avec {steps} pas alors qu’il n’en a fait que {peak}"));
                }
                let scene = self.hosts[h].toy.iter().flat_map(|t| t.living()).find(|l| l.who == who).map(|l| l.scene);
                let run = self.realm.iter().flat_map(|r| r.scenes()).find(|s| Some(s.id) == scene).map(|s| s.run.clone()).unwrap_or_default();
                if !run.is_empty() && !self.books.ever.get(&run).is_some_and(|m| m.contains(&who)) {
                    self.fail(format!("{who} entre dans l’expédition {run} d’un autre groupe"));
                }
                self.peak.insert(who.clone(), steps);
                self.excused.remove(&who);
                self.holder.insert(who, h);
            }
            "close" => {
                let conn: u32 = who.parse().unwrap_or(0);
                if let Some(c) = self.clients.iter().position(|k| k.game.is_some_and(|g| g.2 == conn)) {
                    let lag = self.rng.within(1, 300);
                    self.push(lag, Ev::GameLost { c, conn });
                }
            }
            _ => {}
        }
    }
    /// Ce serveur ne parlera plus pour ceux qu'il tenait : ce qu'il n'a pas eu le temps de dire est perdu. Seules trois
    /// pannes y mènent : sa mort, un silence plus long que son bail, ou la mort du Royaume avec la seule copie.
    fn abandoned(&mut self, h: usize) {
        let life = self.hosts[h].life;
        self.owed.retain(|_, (_, host, l)| !(*host == h && *l == life));
        let held: Vec<String> = self.holder.iter().filter(|(_, x)| **x == h).map(|(w, _)| w.clone()).collect();
        for who in held {
            let known = self.realm.as_ref().and_then(|r| r.person(&who)).and_then(|p| std::str::from_utf8(&p.state).ok()?.parse().ok()).unwrap_or(0u64);
            if known != self.peak.get(&who).copied().unwrap_or(0) {
                self.excused.insert(who);
            }
        }
    }

    // -- grand livre ----------------------------------------------------------------------
    fn ledger_dial(&mut self) {
        if self.books.link.is_some() {
            return;
        }
        if self.realm.is_none() {
            self.push(1000, Ev::LedgerDial);
            return;
        }
        let link = self.pipe(PeerId::Ledger);
        self.books.link = Some(link);
        self.realm_event(Event::Ledger { link });
    }
    fn to_ledger(&mut self, link: Link, bytes: &[u8]) {
        if self.books.link != Some(link) {
            return;
        }
        let Ok(msg) = LedgerDown::decode(bytes) else {
            self.fail("message illisible pour le grand livre".into());
            return;
        };
        let mut out = vec![];
        let now = self.now;
        let b = &mut self.books;
        match msg {
            LedgerDown::Hello { .. } => {
                out.push(LedgerUp::Here { contract: CONTRACT, boot: OPENED });
                // Ce qu'il sait déjà des expéditions en cours, sans rouvrir ce qui est fini.
                for run in b.ever.keys() {
                    out.push(match b.runs.get(run) {
                        Some(members) => LedgerUp::Run { run: run.clone(), dungeon: "essai".into(), members: members.iter().cloned().collect(), fresh: false },
                        None => LedgerUp::Over { run: run.clone() },
                    });
                }
            }
            LedgerDown::Act { n, who, key, command, args, recall } if command == "voice.report" => {
                // Le Royaume ne laisse passer que ce qu'un reçu prouve.
                let heard = matches!(args.as_slice(), [Value::Text(him), Value::Int(at)] if self.receipts.given.contains(&(who.clone(), him.clone(), *at as Ms)));
                if !recall && !heard {
                    self.fail(format!("un reçu inventé par {who} a passé"));
                    return;
                }
                if recall && self.receipts.asked.get(&key) == Some(&Some(self.births)) {
                    self.fail(format!("un vrai reçu de {who} a été refusé"));
                    return;
                }
                out.push(LedgerUp::Did { n, ok: !recall, result: Value::Bool(!recall), why: String::new() });
            }
            LedgerDown::Quiet { who, hours } => {
                if let Some(m) = b.moods.get_mut(&who) {
                    m.silent = if hours == 0 { 0 } else { now + hours as Ms * 3_600_000 };
                    out.push(m.shut(&who));
                }
            }
            LedgerDown::Act { n, who, key, args, recall, .. } => {
                let deed = args.first().and_then(Value::text).unwrap_or_default().to_owned();
                let poor = self.rng.within(0, 9) == 0; // comme une bourse vide : la même demande passerait peut-être un instant plus tard
                let one = (who, key);
                let ok = b.done.contains_key(&one) || !(recall || poor || b.turned.contains(&one));
                if ok {
                    b.done.entry(one).or_insert_with(|| {
                        *b.deeds.entry(deed.clone()).or_default() += 1;
                        deed
                    });
                } else {
                    b.turned.insert(one);
                }
                out.push(LedgerUp::Did { n, ok, result: Value::Null, why: String::new() });
            }
            LedgerDown::Fact { n, id, who, kind, args } => {
                let deed = args.first().and_then(Value::text).unwrap_or_default().to_owned();
                let mut ok = true;
                let mut fresh = None;
                if kind == "slain" {
                    b.done.entry((who.clone(), id)).or_insert_with(|| {
                        *b.deeds.entry(deed.clone()).or_default() += 1;
                        deed
                    });
                } else if kind == "enter" {
                    let party = b.party.get(&who).copied().unwrap_or(0);
                    let mut team: BTreeSet<String> = b.party.iter().filter(|(_, p)| party != 0 && **p == party).map(|(w, _)| w.clone()).take(8).collect();
                    team.insert(who.clone());
                    ok = !b.done.contains_key(&(who.clone(), id.clone())) && !b.runs.values().any(|m| m.iter().any(|w| team.contains(w)));
                    if ok {
                        b.count += 1;
                        let run = format!("r{}", b.count);
                        b.done.insert((who, id), run.clone());
                        b.runs.insert(run.clone(), team.clone());
                        b.ever.insert(run.clone(), team.clone());
                        fresh = Some((run, team));
                    }
                }
                out.push(LedgerUp::Did { n, ok, result: Value::Null, why: String::new() });
                if let Some((run, team)) = fresh {
                    self.score.runs += 1;
                    out.push(LedgerUp::Run { run, dungeon: "essai".into(), members: team.into_iter().collect(), fresh: true });
                }
            }
            LedgerDown::Ask { n, .. } => out.push(LedgerUp::Did { n, ok: true, result: Value::Null, why: String::new() }),
            LedgerDown::Party { who, party } => {
                b.party.insert(who, party);
            }
            LedgerDown::Place { who, region, run } => {
                if !run.is_empty() {
                    b.seen_in.insert((run.clone(), who.clone()));
                }
                b.place.insert(who.clone(), (region.clone(), run.clone()));
                // Entré, puis ressorti vers une région ordinaire : l'expédition est finie pour cette personne.
                let left: Vec<String> = b.runs.keys().filter(|r| !region.is_empty() && **r != run && b.seen_in.contains(&((*r).clone(), who.clone()))).cloned().collect();
                for r in left {
                    if let Some(m) = b.runs.get_mut(&r) {
                        m.remove(&who);
                        out.push(LedgerUp::Run { run: r.clone(), dungeon: "essai".into(), members: m.iter().cloned().collect(), fresh: false });
                        if m.is_empty() {
                            b.runs.remove(&r);
                            out.push(LedgerUp::Over { run: r });
                        }
                    }
                }
            }
            LedgerDown::Online { who, .. } => {
                if let Some(m) = b.moods.get(&who) {
                    out.extend([m.ties(&who), m.shut(&who)]);
                }
            }
            LedgerDown::Clock { .. } => {}
            LedgerDown::Away { why } => self.fail(format!("le bon grand livre a été renvoyé : {why}")),
        }
        for m in out {
            match m.encode() {
                Ok(bytes) => self.up_send(link, bytes),
                Err(why) => self.fail(format!("grand livre : {why}")),
            }
        }
    }

    // -- joueurs --------------------------------------------------------------------------
    fn tell(&mut self, c: usize, msg: ClientUp) {
        if let (Some(link), Ok(bytes)) = (self.clients[c].link, msg.encode()) {
            self.up_send(link, bytes);
        }
    }
    fn client_step(&mut self, c: usize) {
        let calm = self.now >= self.calm_at;
        let pause = if calm { self.rng.within(300, 1500) } else { self.rng.within(100, 2500) };
        self.push(pause, Ev::Step { c });
        self.voice_step(c);
        if self.clients[c].link.is_none() {
            if self.now >= self.clients[c].dial_at && self.realm.is_some() {
                let link = self.pipe(PeerId::Client(c));
                self.clients[c].link = Some(link);
                self.clients[c].enter_at = 0;
                let who = self.clients[c].who.clone();
                let name = format!("Nom {}", &who[2..]);
                self.realm_event(Event::Client { link, passport: Passport { account: format!("compte {c}"), who, name } });
                // Tout ce qui n'a pas eu de réponse repart avec la même clé.
                let again: Vec<(String, String)> = self.clients[c].acts.iter().map(|(k, (d, _))| (k.clone(), d.clone())).collect();
                for (key, deed) in again {
                    self.tell(c, ClientUp::Act { key, command: "essai".into(), args: vec![deed.as_str().into()] });
                }
            }
            return;
        }
        if !self.clients[c].want {
            if calm || self.now >= self.clients[c].rest_until {
                self.clients[c].want = true;
            }
            self.tell(c, ClientUp::Ping { t: 0 });
            return;
        }
        let Some((h, life, conn)) = self.clients[c].game else {
            if self.clients[c].login.is_none() && self.now >= self.clients[c].enter_at {
                self.clients[c].enter_at = self.now + self.rng.within(4000, 9000);
                self.tell(c, ClientUp::Enter);
            } else {
                self.tell(c, ClientUp::Ping { t: 0 });
            }
            return;
        };
        if self.hosts[h].life != life || self.hosts[h].paused.is_some() {
            self.tell(c, ClientUp::Ping { t: 0 });
            return; // son jeu ne reçoit plus rien ; il le saura bientôt
        }
        let fighting = !calm && self.rng.chance(0.2);
        self.clients[c].fighting = fighting;
        self.host(h, |t, _| t.work(conn, fighting));
        let who = self.clients[c].who.clone();
        if let Some(l) = self.hosts[h].toy.as_ref().and_then(|t| t.living().into_iter().find(|l| l.who == who && l.connection == conn)) {
            let peak = self.peak.entry(who.clone()).or_default();
            *peak = (*peak).max(l.steps);
        }
        let quiet = self.now >= self.calm_at + self.cfg.calm / 2;
        match self.rng.below(if quiet { 12 } else { 100 }) {
            0..12 => self.tell(c, ClientUp::Ping { t: 1 }),
            12..40 => {
                self.deeds += 1;
                let deed = format!("f{}", self.deeds);
                if self.host(h, |t, now| t.fact(now, conn, "slain", &deed)).is_some_and(|n| n > 0) {
                    self.score.facts += 1;
                    self.owed.insert(deed, (who, h, life));
                }
            }
            40..58 => self.through_a_door(c, h, conn),
            58..72 if self.clients[c].acts.len() < self.rules.in_flight as usize => {
                self.deeds += 1;
                let (deed, key) = (format!("a{}", self.deeds), format!("{}:{}", (self.now - OPENED) / 86_400_000, self.deeds));
                self.score.acts += 1;
                self.clients[c].acts.insert(key.clone(), (deed.clone(), false));
                self.tell(c, ClientUp::Act { key, command: "essai".into(), args: vec![deed.as_str().into()] });
            }
            72..76 => {
                let other = self.rng.below(self.clients.len() as u64);
                self.tell(c, ClientUp::Party { act: PartyAct::Invite, who: format!("nom P{other}") });
            }
            76..79 => {
                if let Some(from) = self.clients[c].invited.take() {
                    let act = if self.rng.chance(0.8) { PartyAct::Accept } else { PartyAct::Decline };
                    self.tell(c, ClientUp::Party { act, who: from });
                }
            }
            79 => self.tell(c, ClientUp::Party { act: PartyAct::Leave, who: String::new() }),
            80 => self.tell(c, ClientUp::Join),
            81..86 => {
                let channel = [Channel::Near, Channel::Zone, Channel::Party, Channel::Guild, Channel::Trade][self.rng.below(5) as usize];
                self.tell(c, ClientUp::Say { channel, to: String::new(), text: "Bonjour à toutes et à tous".into() });
            }
            86 => {
                self.host(h, |t, now| t.fact(now, conn, "enter", "essai"));
            }
            87..89 if !calm => {
                // Quitte le jeu proprement, puis revient plus tard.
                self.clients[c].want = false;
                self.clients[c].rest_until = self.now + self.rng.within(1000, 90_000);
                self.clients[c].game = None;
                let lag = self.rng.within(1, 100);
                self.push(lag, Ev::HangUp { h, life, conn, politely: true });
            }
            89..92 if !calm => {
                // La connexion de jeu tombe seule : le serveur ne l'apprend qu'après un moment.
                self.clients[c].game = None;
                let lag = self.rng.within(1, 12_000);
                self.push(lag, Ev::HangUp { h, life, conn, politely: false });
            }
            92 if !calm => {
                if let Some(link) = self.clients[c].link {
                    self.cut(link);
                }
            }
            93 if !calm => {
                // Le jeu plante : tout tombe d'un coup.
                self.clients[c].game = None;
                let lag = self.rng.within(1000, 15_000);
                self.push(lag, Ev::HangUp { h, life, conn, politely: false });
                if let Some(link) = self.clients[c].link {
                    self.cut(link);
                }
            }
            94 => self.tell(c, ClientUp::Enter), // redemande une place alors qu'il en a une
            _ => {}
        }
    }
    fn through_a_door(&mut self, c: usize, h: usize, conn: u32) {
        let here = self.clients[c].region.clone();
        let Some(r) = self.rules.region(&here) else { return };
        let mut doors: Vec<String> = self.rules.doors.iter().filter(|d| d.a == r || d.b == r).map(|d| d.id.clone()).collect();
        doors.push("run".into());
        if r == self.rules.instance {
            doors = vec!["exit".into()];
        }
        if self.rules.regions[r].walker.is_some() {
            doors.extend(self.rules.regions.iter().filter(|x| x.walker.is_some() && x.id != here).map(|x| format!("hand:{}", x.id)));
        }
        if let Some(door) = self.rng.pick(&doors).cloned() {
            self.host(h, |t, now| t.door(now, conn, &door));
        }
    }
    fn to_client(&mut self, c: usize, link: Link, bytes: &[u8]) {
        if self.clients[c].link != Some(link) {
            return;
        }
        let Ok(msg) = ClientDown::decode(bytes) else {
            self.fail("message illisible pour un joueur".into());
            return;
        };
        match msg {
            ClientDown::Seat { port, ticket, .. } if self.clients[c].want => {
                self.conns += 1;
                let conn = self.conns;
                self.clients[c].login = Some(conn);
                let lag = if self.now < self.calm_at && self.rng.chance(0.05) { self.rng.within(1000, 100_000) } else { self.rng.within(20, 400) };
                self.push(lag, Ev::Login { c, port, ticket, conn });
            }
            ClientDown::Placed { region, .. } => self.clients[c].region = region,
            ClientDown::Done { key, ok, .. } => {
                if let Some((deed, _)) = self.clients[c].acts.remove(&key) {
                    if ok {
                        self.acked.insert(deed);
                    } else {
                        self.refused.insert(deed); // on lui a dit que rien n'avait changé
                    }
                }
            }
            ClientDown::Again { key, wait_ms } => self.push(wait_ms.into(), Ev::Resend { c, key }),
            ClientDown::Invited { who, .. } => self.clients[c].invited = Some(who),
            ClientDown::Voice { seat, key, port, .. } => self.voice_place(c, seat, key, port),
            ClientDown::Voiceless { why } => self.voiceless(c, why),
            ClientDown::Closed { why: End::Flood, .. } => self.fail(format!("{} pris pour un robot", self.clients[c].who)),
            _ => {}
        }
    }
    fn login(&mut self, c: usize, port: u16, ticket: [u8; 16], conn: u32) {
        if self.clients[c].login != Some(conn) {
            return; // un ticket plus récent est arrivé entre-temps
        }
        self.clients[c].login = None;
        let h = (port - 7000) as usize;
        if !self.clients[c].want || self.hosts[h].paused.is_some() || self.hosts[h].toy.is_none() || self.rng.chance(0.04) {
            return;
        }
        let life = self.hosts[h].life;
        let ok = self.host(h, |t, now| t.login(now, &ticket, conn)) == Some(true);
        if ok {
            self.clients[c].game = Some((h, life, conn));
            self.clients[c].enter_at = self.now + 5000;
            // Le même ticket ne doit jamais servir deux fois.
            if self.host(h, |t, now| t.login(now, &ticket, u32::MAX)) == Some(true) {
                self.fail("un ticket a servi deux fois".into());
            }
        }
    }

    // -- pannes ----------------------------------------------------------------------------
    fn fault(&mut self) {
        if self.now >= self.calm_at {
            return;
        }
        let next = self.rng.within(1, 2 * self.cfg.fault_every);
        self.push(next, Ev::Fault);
        let h = self.rng.below(self.hosts.len() as u64) as usize;
        match self.rng.below(100) {
            0..30 => {
                if self.rng.chance(0.3) {
                    let wait = if self.rng.chance(0.5) { self.rng.within(20_000, 90_000) } else { self.rng.within(500, 20_000) };
                    self.note(|| format!("z{h} : réseau coupé pendant {wait} ms"));
                    self.score.splits += 1;
                    self.hosts[h].alone = self.now + wait;
                }
                if let Some(link) = self.hosts[h].link {
                    self.note(|| format!("z{h} : lien coupé"));
                    self.cut(link);
                }
            }
            30..45 if self.hosts[h].toy.is_some() && self.hosts[h].paused.is_none() => {
                let wait = if self.rng.chance(0.4) { self.rng.within(20_000, 120_000) } else { self.rng.within(200, 14_000) };
                self.note(|| format!("z{h} : figé {wait} ms"));
                self.score.zone_pauses += 1;
                self.hosts[h].paused = Some(vec![]);
                let life = self.hosts[h].life;
                self.push(wait, Ev::HostResume { h, life });
            }
            45..58 if self.hosts[h].toy.is_some() => self.host_crash(h),
            58..68 => self.realm_crash(),
            68..80 => {
                if let Some(link) = self.books.link {
                    self.note(|| "grand livre : lien coupé".into());
                    self.score.ledger_cuts += 1;
                    self.cut(link);
                    if self.rng.chance(0.4) {
                        let wait = self.rng.within(1, 3000);
                        self.push(wait, Ev::OldDial);
                    }
                }
            }
            80..90 => {
                let c = self.rng.below(self.clients.len() as u64) as usize;
                if let Some(link) = self.clients[c].link {
                    self.cut(link);
                }
            }
            90..96 => {
                let on = self.rng.chance(0.6);
                self.realm_event(Event::Drain { zone: format!("z{h}"), on });
            }
            _ => {
                let (c, until) = (self.rng.below(self.clients.len() as u64), self.now + self.rng.within(0, 30_000));
                self.note(|| format!("expulsion de c:p{c}"));
                if self.realm.is_some() {
                    self.shut.insert(format!("c:p{c}"), until);
                }
                self.realm_event(Event::Expel { who: format!("c:p{c}"), until });
            }
        }
    }
    fn host_crash(&mut self, h: usize) {
        self.note(|| format!("z{h} : mort du processus"));
        self.score.zone_crashes += 1;
        self.abandoned(h);
        self.hosts[h].toy = None;
        self.hosts[h].paused = None;
        self.hosts[h].life += 1; // plus rien d'adressé à l'ancien processus ne compte
        if let Some(link) = self.hosts[h].link.take() {
            self.cut(link);
        }
        for c in 0..self.clients.len() {
            if let Some((host, _, conn)) = self.clients[c].game
                && host == h
            {
                let lag = self.rng.within(1000, 12_000);
                self.push(lag, Ev::GameLost { c, conn });
            }
        }
        let wait = self.rng.within(2000, 90_000);
        self.push(wait, Ev::HostBirth { h });
    }
    fn realm_crash(&mut self) {
        if self.realm.take().is_none() {
            return;
        }
        self.note(|| "Royaume : mort du processus".into());
        self.score.realm_crashes += 1;
        // Un personnage n'existait plus que dans la mémoire du Royaume si son dernier serveur n'a plus de dossier, ou si ce
        // serveur se taisait depuis si longtemps que le Royaume ne l'attendra pas en revenant.
        let records: Vec<BTreeSet<String>> = self.hosts.iter().map(|h| h.toy.iter().flat_map(|t| t.records()).collect()).collect();
        for (who, h) in &self.holder {
            if !records[*h].contains(who) || !self.awaited.contains(&format!("z{h}")) {
                self.excused.insert(who.clone());
            }
        }
        self.witness(true);
        for link in self.pipes.iter().filter(|(_, p)| !p.dead).map(|(l, _)| *l).collect::<BTreeSet<_>>() {
            self.cut(link);
        }
        let wait = self.rng.within(500, 25_000);
        self.push(wait, Ev::RealmBirth);
    }

    // -- fin -------------------------------------------------------------------------------
    /// Une place libre, ou tenue par une couche vide dont sa région se passerait. Un croisement de Titans justifie une marge.
    fn wasteful(&self, realm: &Realm) -> bool {
        let regions = &self.rules.regions;
        let crossing = |region: usize| {
            let soon = |a, b| self.rules.meeting(a, b, self.now).is_some_and(|m| m.open.saturating_sub(self.rules.scaling.crossing_lead) <= self.now);
            regions[region].walker.is_some_and(|a| regions.iter().filter_map(|r| r.walker).any(|b| a != b && soon(a, b)))
        };
        let slot = realm.zones().any(|z| z.ready && realm.scenes().filter(|s| s.zone == z.id).count() < z.slots);
        let idle = |s: &Scene| s.open && s.count() == 0 && s.run.is_empty() && !crossing(s.region);
        let other = |s: &Scene| realm.scenes().any(|o| o.region == s.region && o.id != s.id && o.open && !o.draining && o.count() < regions[o.region].hard);
        slot || realm.scenes().any(|s| idle(s) && other(s))
    }
    /// Le calme est revenu : tout doit s'être remis en place, sans aide. Rend ce qui ne l'est pas encore.
    fn unsettled(&self) -> Vec<String> {
        let mut bad = vec![];
        let Some(realm) = &self.realm else { return vec!["le Royaume n’est pas revenu".into()] };
        let mut living = BTreeMap::new();
        for (h, host) in self.hosts.iter().enumerate() {
            for l in host.toy.as_ref().map(|t| t.living()).unwrap_or_default() {
                living.insert(l.who.clone(), (h, l));
            }
            if host.toy.as_ref().is_some_and(|t| t.owed() > 3) {
                bad.push(format!("z{h} doit encore {} faits", host.toy.as_ref().map_or(0, |t| t.owed())));
            }
        }
        for k in &self.clients {
            let who = &k.who;
            let seat = realm.person(who).map(|p| p.seat.clone());
            match (&k.game, living.get(who), &seat) {
                (Some((h, _, conn)), Some((host, l)), Some(Seat::Here { scene })) if h == host && l.connection == *conn && l.scene == *scene => {}
                (game, body, seat) => {
                    bad.push(format!("{who} n’a pas retrouvé sa place : jeu {game:?}, corps {:?}, Royaume {seat:?}", body.map(|(h, l)| (*h, l.scene, l.connection))))
                }
            }
            if k.acts.len() > 2 {
                bad.push(format!("{who} attend encore {} réponses", k.acts.len()));
            }
            let (told, real) = (
                self.books.place.get(who),
                seat.as_ref().and_then(Seat::here).and_then(|s| realm.scenes().find(|x| x.id == s)).map(|s| self.rules.regions[s.region].id.clone()),
            );
            if told.map(|t| t.0.clone()) != real.or(Some(String::new())) {
                bad.push(format!("le grand livre croit {who} ailleurs : {told:?}"));
            }
            let party = realm.bonds(who).party;
            if self.books.party.get(who).copied().unwrap_or(0) != party {
                bad.push(format!("le grand livre a un autre groupe pour {who}"));
            }
        }
        if realm.expecting() > 0 && self.wasteful(realm) {
            bad.push(format!("{} groupes attendent encore que leur donjon s’ouvre", realm.expecting()));
        }
        for (deed, n) in &self.books.deeds {
            if *n != 1 {
                bad.push(format!("{deed} compté {n} fois"));
            }
        }
        for deed in &self.acked {
            if !self.books.deeds.contains_key(deed) {
                bad.push(format!("{deed} annoncé fait sans l’être"));
            }
        }
        for deed in &self.refused {
            if self.books.deeds.contains_key(deed) {
                bad.push(format!("{deed} annoncé refusé alors qu’il est fait"));
            }
        }
        // Un fait constaté par un serveur qui n'a rien perdu est toujours enregistré.
        let late = self.hosts.iter().filter_map(|h| h.toy.as_ref()).map(|t| t.owed()).sum::<usize>();
        let missing: Vec<&String> = self.owed.keys().filter(|d| !self.books.deeds.contains_key(*d)).collect();
        if missing.len() > late {
            bad.push(format!("{} faits perdus alors que leur serveur n’est jamais tombé, dont {}", missing.len() - late, missing[0]));
        }
        self.voice_unsettled(&mut bad);
        bad
    }
}

impl Storm {
    /// Une vue d'ensemble pour comprendre un échec : serveurs, couches et leur remplissage.
    pub fn picture(&self) -> String {
        let Some(r) = &self.realm else { return "pas de Royaume".into() };
        let mut text = String::new();
        for z in r.zones() {
            text += &format!("{} prêt {} en vidage {} boude {}\n", z.id, z.ready, z.draining, z.sulk_until.saturating_sub(self.now));
            for s in r.scenes().filter(|s| s.zone == z.id) {
                let name = &self.rules.regions[s.region].id;
                text += &format!(
                    "   {name} {} {} ouverte {} en vidage {} ferme {} : {} dedans, {} retenues {}\n",
                    s.layer,
                    s.id,
                    s.open,
                    s.draining,
                    s.closing,
                    s.people.len(),
                    s.booked.len(),
                    s.run
                );
            }
        }
        text + &format!("en file : {}\n", r.waiting())
    }
}

/// Lit les vraies données du jeu.
pub fn rules() -> Result<Data, String> {
    let folder = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../design/data");
    Ok(Data { realm: Rules::read(&folder)?, voice: aelyra_voice::rules::Rules::read(&folder)? })
}

/// Joue plusieurs graines sur plusieurs fils, pendant `budget` au plus. S'arrête à la première promesse rompue.
/// Rend le nombre de graines jouées et leur bilan, ou la première graine fautive.
pub fn sweep(from: u64, seeds: u64, budget: std::time::Duration, cfg: Config, rules: &Data) -> Result<(u64, Score), (u64, Vec<String>)> {
    use std::sync::{
        Mutex,
        atomic::{AtomicBool, AtomicU64, Ordering::Relaxed},
    };
    let (next, stop) = (AtomicU64::new(from), AtomicBool::new(false));
    let total = Mutex::new((Score::default(), None::<(u64, Vec<String>)>, 0));
    let start = std::time::Instant::now();
    std::thread::scope(|s| {
        for _ in 0..std::thread::available_parallelism().map_or(2, |n| n.get()) {
            s.spawn(|| {
                while !stop.load(Relaxed) && start.elapsed() < budget {
                    let seed = next.fetch_add(1, Relaxed);
                    if seed >= from + seeds {
                        break;
                    }
                    let mut storm = Storm::new(seed, cfg, rules);
                    let bad = storm.run().to_vec();
                    let mut t = total.lock().unwrap_or_else(|e| e.into_inner());
                    t.0.add(&storm.score);
                    t.2 += 1;
                    if !bad.is_empty() && t.1.as_ref().is_none_or(|(s, _)| seed < *s) {
                        t.1 = Some((seed, bad));
                        stop.store(true, Relaxed);
                    }
                }
            });
        }
    });
    let (score, bad, played) = total.into_inner().unwrap_or_else(|e| e.into_inner());
    bad.map_or(Ok((played, score)), Err)
}
