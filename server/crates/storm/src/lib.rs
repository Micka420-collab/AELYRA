//! Tempête : un monde entier dans un seul fil, avec le vrai Royaume et le vrai relais vocal (Rust), les vrais liens de zone et les
//! vrais liens de jeu (C++, ceux qu'Unreal reprendra).
//!
//! Le réseau, les horloges, le disque et les pannes sont simulés et tirés d'une graine : un échec se rejoue à l'identique. Des
//! joueurs au hasard entrent, se battent, passent des portes, forment des groupes, changent de personnage et coupent leur jeu,
//! pendant que les liens tombent et que des processus meurent, se figent, s'arrêtent, se dédoublent ou mentent. Après chaque
//! événement, on vérifie ce qui doit rester vrai.
mod air;
mod banks;
mod faults;
mod hosts;
mod people;
mod settled;
pub mod toy;

use aelyra_realm::{
    Action, Birth, Event, Link, Ms, Realm,
    rules::{Promise, Rules},
};
use aelyra_wire::*;
use banks::Bank;
use hosts::{Forger, Host, Title};
use people::Client;
use std::{
    cmp::Reverse,
    collections::{BTreeMap, BTreeSet, BinaryHeap, HashMap, VecDeque},
    sync::Arc,
};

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
    /// Doubles : des processus au nom d'un autre, sur une autre machine, que l'on allume par erreur.
    pub twins: usize,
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
        Self { people: 20, hosts: 4, twins: 2, slots: 5, soft: 4, hard: 6, storm: 15 * 60_000, calm: 5 * 60_000, fault_every: 12_000 }
    }
}

macro_rules! score {
    ($($name:ident),* ; le_pire : $($worst:ident),*) => {
        /// Ce qui s'est passé. Une tempête sans panne ne prouverait rien.
        #[derive(Clone, Copy, Debug, Default)]
        pub struct Score { $(pub $name: u64,)* $(pub $worst: u64),* }
        impl Score {
            pub fn add(&mut self, o: &Score) {
                $(self.$name += o.$name;)*
                $(self.$worst = self.$worst.max(o.$worst);)*
            }
        }
    };
}
// `clips` : tranches de voix remises ; `promised` : phrases dont on a vérifié, au calme, qu'elles sont arrivées à quelqu'un ;
// `renewals` : permis renouvelés sans perdre sa place ; `voice_late` : le plus long moment où une voix a survécu au droit de l'entendre.
score!(
    events,
    arrivals,
    transfers,
    swaps,
    facts,
    acts,
    runs,
    setbacks,
    cuts,
    splits,
    zone_crashes,
    zone_stops,
    zone_pauses,
    twins,
    lies,
    realm_crashes,
    realm_pauses,
    disk_stalls,
    ledger_cuts,
    ledger_crashes,
    ledger_pauses,
    ledger_changes,
    relay_cuts,
    relay_pauses,
    relay_crashes,
    phrases,
    clips,
    promised,
    renewals,
    reports;
    le_pire: voice_late
);

enum Ev {
    Ring,
    RealmBirth,
    RealmResume {
        life: u32,
    },
    Disk {
        life: u32,
    },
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
    Lie,
    ForgerDown {
        link: Link,
    },
    BankBirth {
        b: usize,
    },
    BankDial {
        b: usize,
        life: u32,
    },
    BankResume {
        b: usize,
        life: u32,
    },
    ToBank {
        b: usize,
        link: Link,
        bytes: Vec<u8>,
    },
    BankDown {
        b: usize,
        link: Link,
    },
    Step {
        c: usize,
    },
    Pulse {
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

#[derive(Clone, Copy, PartialEq)]
enum Peer {
    Client(usize),
    Host(usize),
    Forger,
    Bank(usize),
    Voice(usize),
}
/// Une connexion entre le Royaume et un pair : deux files qui gardent l'ordre, et le moment où chacune cesse de livrer.
struct Pipe {
    peer: Peer,
    up_last: Ms,
    down_last: Ms,
    up_until: Ms,
    down_until: Ms,
    dead: bool,
}

/// Le disque du Royaume : ce qu'un redémarrage y lirait, et ce qui n'y est pas encore.
#[derive(Default)]
struct Disk {
    zones: Vec<(String, u64)>,
    ledger: u64,
    barred: Vec<(String, Ms)>,
    todo: VecDeque<(u64, Write)>,
    /// Plein ou débranché jusqu'à cette heure.
    stuck: Ms,
}
enum Write {
    Zones(Vec<(String, u64)>),
    Ledger(u64),
    Barred(Vec<(String, Ms)>),
}
impl Disk {
    /// Fait les `n` premières écritures. Rend le numéro de la dernière.
    fn flush(&mut self, n: usize) -> u64 {
        let mut last = 0;
        for (id, w) in self.todo.drain(..n) {
            last = last.max(id);
            match w {
                Write::Zones(rows) => self.zones = rows,
                Write::Ledger(boot) => self.ledger = boot,
                Write::Barred(rows) => self.barred = rows,
            }
        }
        last
    }
}

/// Un fait constaté par une zone et pas encore enregistré : sur qui, par quel processus.
type Debt = (String, usize, u32);

pub struct Storm {
    cfg: Config,
    rng: Rng,
    rules: Arc<Rules>,
    now: Ms,
    seq: u64,
    heap: BinaryHeap<Reverse<(Ms, u64)>>,
    todo: HashMap<u64, Ev>,
    realm: Option<Realm>,
    /// Vie du Royaume : ce qui s'adressait à la précédente ne compte plus.
    life: u32,
    /// Figé : ce qui lui arrive attend son réveil.
    asleep: Option<Vec<Event>>,
    disk: Disk,
    /// Serveurs que le Royaume attendrait s'il tombait, d'après son dernier mot.
    counted: Vec<(String, u64)>,
    promise: Option<Promise>,
    births: u64,
    /// Début de la vie en cours du Royaume.
    realm_since: Ms,
    /// Dernier départ de chaque corps.
    left: BTreeMap<String, Ms>,
    pipes: HashMap<Link, Pipe>,
    links: Link,
    conns: u32,
    deeds: u64,
    hosts: Vec<Host>,
    forger: Forger,
    /// Derniers titres sortis du Royaume pour chaque personne. Le menteur les a volés.
    titles: HashMap<String, Title>,
    banks: Vec<Bank>,
    /// Le grand livre que le Royaume écoute, sa vie, et la dernière fois qu'il l'a entendu.
    charge: Option<(usize, u32)>,
    heard_at: Ms,
    clients: Vec<Client>,
    calm_at: Ms,
    ring_at: Option<Ms>,
    // ce que l'on surveille
    /// Ce que chaque personnage a fait.
    peak: BTreeMap<String, hosts::Peak>,
    /// Ce qu'il avait fait avant une vraie perte : un vieux dossier peut resurgir quand toutes les copies récentes ont disparu.
    former: HashMap<String, (u64, u64)>,
    /// Personnages dont la dernière copie s'est vraiment perdue : eux seuls ont le droit de revenir en arrière.
    excused: BTreeSet<String>,
    owed: HashMap<String, Debt>,
    refused: BTreeSet<String>,
    acked: BTreeSet<String>,
    /// Tout ce qu'un grand livre, même mort depuis, a enregistré.
    recorded: BTreeSet<String>,
    /// Tous ceux qui ont fait partie d'une expédition, même finie.
    teams: BTreeMap<String, BTreeSet<String>>,
    /// Portes que l'équipe a fermées, jusqu'à quand, et si le disque le sait.
    shut: HashMap<String, (Ms, bool)>,
    /// Décisions de l'équipe qui attendent leur réponse, et combien ont été prises.
    orders: BTreeSet<u64>,
    decided: u64,
    /// Serveurs mis en vidage, et la vie qu'avait alors leur processus.
    drained: BTreeMap<String, u64>,
    // la voix
    voice_rules: aelyra_voice::rules::Rules,
    airs: Vec<air::Air>,
    truth: Vec<air::Truth>,
    receipts: air::Receipts,
    /// Le nombre que cette vie du Royaume donne à chaque compte, et la dernière feuille qu'elle a lue de chacun.
    numbers: HashMap<u64, usize>,
    sheets: HashMap<usize, Ms>,
    pub score: Score,
    pub faults: Vec<String>,
    pub trace: Option<Vec<String>>,
}

const OPENED: Ms = 1_800_000_000_000;
/// Marque des faits inventés par le menteur, et des dossiers qu'il voudrait faire croire.
const FORGED: &str = "faux";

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
            life: 0,
            asleep: None,
            disk: Disk::default(),
            counted: vec![],
            promise: None,
            births: seed << 20,
            realm_since: 0,
            left: BTreeMap::new(),
            pipes: HashMap::new(),
            links: 0,
            conns: 0,
            deeds: 0,
            hosts: vec![],
            forger: Forger::default(),
            titles: HashMap::new(),
            banks: vec![Bank::default(), Bank::default()],
            charge: None,
            heard_at: 0,
            clients: vec![],
            calm_at: now + cfg.storm,
            ring_at: None,
            peak: BTreeMap::new(),
            former: HashMap::new(),
            excused: BTreeSet::new(),
            owed: HashMap::new(),
            refused: BTreeSet::new(),
            acked: BTreeSet::new(),
            recorded: BTreeSet::new(),
            teams: BTreeMap::new(),
            shut: HashMap::new(),
            orders: BTreeSet::new(),
            decided: 0,
            drained: BTreeMap::new(),
            voice_rules: data.voice.clone(),
            airs: vec![],
            truth: vec![],
            receipts: air::Receipts::default(),
            numbers: HashMap::new(),
            sheets: HashMap::new(),
            score: Score::default(),
            faults: vec![],
            trace: None,
            rules: Arc::new(rules),
            rng,
        };
        s.push(0, Ev::RealmBirth);
        s.push(100, Ev::BankBirth { b: 0 });
        // Les derniers sont des doubles : le même nom, allumé par erreur sur une autre machine.
        for h in 0..cfg.hosts + cfg.twins {
            s.hosts.push(Host::new(format!("z{}", h % cfg.hosts), &mut s.rng));
            if h < cfg.hosts {
                let at = s.rng.below(3000);
                s.push(at, Ev::HostBirth { h });
            }
        }
        for c in 0..cfg.people {
            let client = Client::new(c, &mut s.rng);
            s.clients.push(client);
            let at = s.rng.below(20_000);
            s.push(at, Ev::Step { c });
            s.push(at, Ev::Pulse { c });
        }
        if cfg.fault_every > 0 {
            s.push(30_000, Ev::Fault);
            s.push(40_000, Ev::Lie);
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
        match &ev {
            Ev::ToHost { h, .. } | Ev::HostDown { h, .. } | Ev::HangUp { h, .. } | Ev::HostTick { h, .. } | Ev::HostDial { h, .. } => {
                if let Some(waiting) = &mut self.hosts[*h].paused {
                    return waiting.push(ev);
                }
            }
            Ev::ToBank { b, .. } | Ev::BankDown { b, .. } | Ev::BankDial { b, .. } => {
                if let Some(waiting) = &mut self.banks[*b].paused {
                    return waiting.push(ev);
                }
            }
            _ => {}
        }
        match ev {
            Ev::Ring => {
                if self.ring_at == Some(self.now) {
                    self.ring_at = None;
                    self.realm_event(Event::Tick);
                }
            }
            Ev::RealmBirth => self.realm_birth(),
            Ev::RealmResume { life } => self.realm_resume(life),
            Ev::Disk { life } => self.disk_works(life),
            Ev::ToRealm { link, bytes } => self.to_realm(link, &bytes),
            Ev::RealmDown { link } => self.realm_event(Event::Down { link }),
            Ev::HostBirth { h } => self.host_birth(h),
            Ev::HostTick { h, life } => self.host_tick(h, life),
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
                    self.host_redial(h, 200, 4000);
                }
            }
            Ev::HangUp { h, life, conn, politely } => {
                if self.hosts[h].life == life {
                    self.host(h, |t, now| t.hangup(now, conn, politely));
                }
            }
            Ev::Lie => self.lie(),
            Ev::ForgerDown { link } => {
                if self.forger.link == Some(link) {
                    self.forger.link = None;
                }
            }
            Ev::BankBirth { b } => self.bank_birth(b),
            Ev::BankDial { b, life } => self.bank_dial(b, life),
            Ev::BankResume { b, life } => self.bank_resume(b, life),
            Ev::ToBank { b, link, bytes } => self.to_bank(b, link, &bytes),
            Ev::BankDown { b, link } => {
                if self.banks[b].link == Some(link) {
                    self.banks[b].link = None;
                    self.bank_redial(b, 100, 8000);
                }
            }
            Ev::Step { c } => self.client_step(c),
            Ev::Pulse { c } => self.client_pulse(c),
            Ev::ToClient { c, link, bytes } => self.to_client(c, link, &bytes),
            Ev::ClientDown { c, link } => {
                if self.clients[c].link == Some(link) {
                    self.clients[c].link = None;
                    self.net(c, |net, now| net.disconnected(now));
                }
            }
            Ev::Login { c, port, ticket, conn } => self.login(c, port, ticket, conn),
            Ev::GameLost { c, conn } => self.game_lost(c, conn),
            Ev::Fault => self.fault(),
            Ev::Quiet => self.quiet(),
            Ev::Air(ev) => self.air_play(ev),
        }
    }

    // -- le Royaume ----------------------------------------------------------------------
    fn realm_birth(&mut self) {
        self.births += 1;
        self.life += 1;
        self.realm_since = self.now;
        let mut seed = [7; 32];
        seed[..8].copy_from_slice(&self.births.to_le_bytes());
        self.note(|| "Royaume : démarrage".into());
        (self.ring_at, self.asleep) = (None, None);
        // L'équipe change parfois la durée du bail entre deux vies. Ce qu'un vrai disque aurait gardé dit combien attendre.
        let mut rules = (*self.rules).clone();
        rules.times.lease = [60_000, 45_000, 2 * rules.times.zone_silence][self.births as usize % 3];
        let lease = self.promise.map_or(0, |p| p.longest(self.now.saturating_sub(60_000)));
        self.promise = Some(Promise::new(lease, rules.times.lease, self.now));
        let (awaited, ledger_boot, barred) = (self.disk.zones.clone(), self.disk.ledger, self.disk.barred.clone());
        self.counted = awaited.clone();
        self.realm = Some(Realm::new(Arc::new(rules), Birth { now: self.now, opened: OPENED, seed, secret: [9; 32], awaited, lease, ledger_boot, barred }));
        self.air_reborn();
        self.realm_event(Event::Tick);
    }
    fn realm_event(&mut self, ev: Event) {
        if let Some(waiting) = &mut self.asleep {
            return waiting.push(ev);
        }
        let Some(realm) = &mut self.realm else { return };
        let before = realm.tally.transfers;
        let sheet = if let Event::Permit { link, permit } = &ev { Some((*link, permit.clone(), realm.tally.refused)) } else { None };
        let mut out = vec![];
        realm.handle(self.now, ev, &mut out);
        let bad = realm.audit();
        let next = realm.deadline();
        // Une feuille renvoyée à plus tard, faute de débit, n'a pas été lue.
        let sheet = sheet.filter(|(_, _, refused)| realm.tally.refused == *refused);
        self.score.transfers += realm.tally.transfers - before;
        if realm.tally.broken > 0 {
            self.fail("un message n’a pas pu être écrit".into());
        }
        if let Some(why) = bad.into_iter().next() {
            self.fail(format!("royaume : {why}"));
        }
        if let Some((link, permit, _)) = sheet {
            self.sheet_read(link, permit);
        }
        self.witness();
        for a in out {
            match a {
                Action::Send { to, bytes, .. } => to.into_iter().for_each(|l| self.down_send(l, bytes.to_vec())),
                Action::Close { link } => self.realm_closes(link),
                Action::Zones { n, rows } => {
                    // Un serveur disparu de cette liste a gardé le silence plus longtemps que son bail : le Royaume l'a abandonné.
                    self.note(|| format!("serveurs vivants : {rows:?}"));
                    let gone: Vec<(String, u64)> = self.counted.iter().filter(|z| !rows.contains(z)).cloned().collect();
                    self.counted = rows.clone();
                    gone.iter().for_each(|(name, boot)| self.abandoned(name, *boot));
                    self.disk_asked(n, Write::Zones(rows));
                }
                Action::Ledger { n, boot } => self.disk_asked(n, Write::Ledger(boot)),
                Action::Barred { rows } => self.disk_asked(0, Write::Barred(rows)),
                Action::Signal { who, kind, detail } => self.note(|| format!("signal {kind} {who} {detail}")),
                Action::Report { by, who, blame: Blame::Voice, heard, .. } => {
                    let (at, on) = heard.into_iter().next().unwrap_or_default();
                    self.team_reads((by, who, at, on));
                }
                Action::Report { .. } => {}
                Action::Ordered { ask, ok, .. } => {
                    if !self.orders.remove(&ask) {
                        self.fail(format!("la décision {ask} a deux réponses"));
                    }
                    if ok && !self.recorded.contains(&format!("décision {ask}")) {
                        self.fail(format!("la décision {ask} est dite faite sans l’être"));
                    }
                }
            }
        }
        if let Some(at) = next.map(|at| at.max(self.now))
            && self.ring_at.is_none_or(|r| at < r)
        {
            self.ring_at = Some(at);
            self.push_at(at, Ev::Ring);
        }
    }
    /// Un Royaume figé reprend là où il en était. Sa minuterie sonne avant ou après la lecture de ce qui l'attendait.
    fn realm_resume(&mut self, life: u32) {
        if self.life != life {
            return;
        }
        let Some(waiting) = self.asleep.take() else { return };
        self.note(|| "Royaume : réveil".into());
        let first = self.rng.chance(0.5);
        if first {
            self.realm_event(Event::Tick);
        }
        waiting.into_iter().for_each(|ev| self.realm_event(ev));
        if !first {
            self.realm_event(Event::Tick);
        }
    }
    fn to_realm(&mut self, link: Link, bytes: &[u8]) {
        let Some(peer) = self.pipes.get(&link).map(|p| p.peer) else { return };
        let ev = match peer {
            Peer::Client(_) => ClientUp::decode(bytes).map(|msg| match msg {
                ClientUp::Voice { permit } => Event::Permit { link, permit: air::read(&permit) },
                msg => Event::FromClient { link, msg },
            }),
            Peer::Voice(_) => VoiceUp::decode(bytes).map(|msg| Event::FromVoice { link, msg }),
            Peer::Host(_) | Peer::Forger => ZoneUp::decode(bytes).map(|msg| Event::FromZone { link, msg }),
            Peer::Bank(_) => LedgerUp::decode(bytes).map(|msg| Event::FromLedger { link, msg }),
        };
        if let Peer::Bank(b) = peer
            && self.charge == Some((b, self.banks[b].life))
        {
            self.heard_at = self.now;
        }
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

    // -- son disque -----------------------------------------------------------------------
    fn disk_asked(&mut self, n: u64, w: Write) {
        self.disk.todo.push_back((n, w));
        let (life, wait) = (self.life, if self.rng.chance(0.03) { self.rng.within(300, 6000) } else { self.rng.within(1, 40) });
        self.push(wait, Ev::Disk { life });
    }
    fn disk_works(&mut self, life: u32) {
        if self.life != life || self.realm.is_none() || self.disk.todo.is_empty() {
            return;
        }
        if self.now < self.disk.stuck {
            self.push(1000, Ev::Disk { life });
            return;
        }
        let all = self.disk.todo.len();
        let n = self.disk.flush(if self.rng.chance(0.5) { all } else { 1 });
        self.expelled_for_good();
        if !self.disk.todo.is_empty() {
            self.push(1, Ev::Disk { life });
        }
        if n > 0 {
            self.realm_event(Event::Written { n });
        }
    }
    /// L'équipe n'a la réponse « c'est fait » qu'une fois son geste sur le disque : à partir de là, il tient.
    fn expelled_for_good(&mut self) {
        for (who, until) in &self.disk.barred {
            self.shut.insert(who.clone(), (*until, true));
        }
    }

    // -- tuyaux --------------------------------------------------------------------------
    fn pipe(&mut self, peer: Peer) -> Link {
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
        match self.pipes.get(&link).map(|p| p.peer) {
            Some(Peer::Host(h)) => self.told_host(h, &bytes),
            Some(Peer::Forger) => self.told_forger(&bytes),
            // Ce qui part encore vers un processus mort ne lui confie rien.
            Some(Peer::Bank(b)) if self.banks[b].link == Some(link) => self.told_bank(b, &bytes),
            Some(Peer::Bank(_)) => {}
            Some(Peer::Client(c)) => self.told_client(c, &bytes),
            Some(Peer::Voice(_)) | None => {}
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
            Peer::Client(c) => Ev::ToClient { c, link, bytes },
            Peer::Host(h) => Ev::ToHost { h, link, bytes },
            Peer::Bank(b) => Ev::ToBank { b, link, bytes },
            Peer::Voice(a) => Ev::Air(air::Ev::FromRealm { a, link, bytes }),
            Peer::Forger => return, // il n'écoute pas
        };
        self.push_at(at, ev);
    }
    fn peer_down(peer: Peer, link: Link) -> Ev {
        match peer {
            Peer::Client(c) => Ev::ClientDown { c, link },
            Peer::Host(h) => Ev::HostDown { h, link },
            Peer::Bank(b) => Ev::BankDown { b, link },
            Peer::Forger => Ev::ForgerDown { link },
            Peer::Voice(a) => Ev::Air(air::Ev::Down { a, link }),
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
                    || matches!(self.todo.get(seq), Some(Ev::ToClient { link: l, .. } | Ev::ToHost { link: l, .. } | Ev::ToBank { link: l, .. } | Ev::Air(air::Ev::FromRealm { link: l, .. })) if *l == link && *at > now + down)
            })
            .map(|Reverse((_, seq))| *seq)
            .collect();
        for seq in lost {
            self.todo.remove(&seq);
        }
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
