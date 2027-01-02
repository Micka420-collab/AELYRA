//! Banc d'essai du Royaume seul, sans réseau : des serveurs de zone et un grand livre qui répondent tout de suite, sauf aux
//! ordres qu'on leur dit d'ignorer. Après chaque événement, le Royaume relit tout son état et ne doit rien y trouver d'impossible.
#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic, dead_code)]
use aelyra_realm::{Action, Birth, Event, Link, Ms, Realm, Seat, rules::Rules};
use aelyra_wire::*;
use std::{
    collections::{BTreeMap, BTreeSet, VecDeque},
    path::PathBuf,
    sync::Arc,
};

/// Une heure où aucune ville n'en croise une autre.
pub const START: Ms = 1_800_002_400_000;

pub fn data() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../design/data")
}
pub fn rules() -> Rules {
    Rules::read(&data()).unwrap()
}
pub fn birth() -> Birth {
    Birth { now: START, opened: START, seed: [7; 32], secret: [9; 32], awaited: vec![], lease: 0, ledger_boot: 0, barred: vec![] }
}

/// Un serveur de zone : ce qu'il tient, avec les titres qu'on lui a donnés.
#[derive(Clone, Debug)]
pub struct Host {
    pub id: String,
    pub boot: u64,
    pub past: Vec<u64>,
    pub slots: u8,
    pub regions: Vec<String>,
    pub scenes: BTreeMap<u64, SceneRow>,
    pub people: BTreeMap<String, PersonRow>,
}
impl Host {
    pub fn new(id: &str, boot: u64, slots: u8) -> Self {
        Self { id: id.into(), boot, past: vec![], slots, regions: vec![], scenes: BTreeMap::new(), people: BTreeMap::new() }
    }
    /// Ne sert que cette région-là ; sans cela, toutes.
    pub fn only(mut self, region: &str) -> Self {
        self.regions = vec![region.into()];
        self
    }
    pub fn after(mut self, boot: u64) -> Self {
        self.past.push(boot);
        self
    }
    pub fn here(&self) -> [ZoneUp; 2] {
        let (scenes, rows): (Vec<_>, Vec<_>) = (self.scenes.values().cloned().collect(), self.people.values().cloned().collect());
        let here = ZoneUp::Here {
            contract: CONTRACT,
            boot: self.boot,
            past: self.past.clone(),
            address: "127.0.0.1".into(),
            port: 7001,
            slots: self.slots,
            regions: self.regions.clone(),
            scenes,
            people: rows.len() as u32,
        };
        [here, ZoneUp::People { rows }]
    }
    fn obey(&mut self, msg: ZoneDown, deaf: bool, fights: impl Fn(&str) -> bool) -> Vec<ZoneUp> {
        let gone = |who: String, epoch, dossier| vec![ZoneUp::Gone { who, epoch, exit: Exit::Asked, dossier }];
        match msg {
            ZoneDown::Open { scene, region, layer, map, run, deed, .. } => {
                self.scenes.insert(scene, SceneRow { scene, region, layer, map, run, open: !deaf, deed });
                vec![ZoneUp::Opened { scene }]
            }
            _ if deaf => return vec![],
            ZoneDown::Close { scene } => {
                self.scenes.remove(&scene);
                self.people.retain(|_, p| p.scene != scene || p.stage == Stage::Parked);
                vec![ZoneUp::Closed { scene }]
            }
            ZoneDown::Expect { who, owner, hero, epoch, scene, deed, ties, dossier, .. } => {
                let dossier = Dossier { epoch, rev: 1, state: if dossier.state.is_empty() { b"neuf".to_vec() } else { dossier.state } };
                let row = PersonRow { who: who.clone(), owner, hero, epoch, scene, deed, stage: Stage::Held, zone: String::new(), ties, dossier };
                self.people.insert(who.clone(), row);
                vec![ZoneUp::Ready { who: who.clone(), epoch }, ZoneUp::Arrived { who, epoch }]
            }
            ZoneDown::Release { who, epoch, now: false } if fights(&who) => vec![ZoneUp::Stays { who, epoch, why: "Tu te bats encore.".into() }],
            ZoneDown::Release { who, epoch, .. } => match self.people.get_mut(&who) {
                Some(row) => {
                    row.stage = Stage::Parked;
                    gone(who, epoch, row.dossier.clone())
                }
                None => gone(who, epoch, Dossier::default()),
            },
            ZoneDown::Drop { who, epoch } => {
                self.people.retain(|w, p| *w != who || p.epoch > epoch);
                gone(who, epoch, Dossier::default())
            }
            ZoneDown::Forget { who, epoch } => {
                self.people.retain(|w, p| *w != who || p.epoch > epoch || p.stage != Stage::Parked);
                vec![]
            }
            ZoneDown::Ties { who, ties } => {
                self.people.entry(who).and_modify(|p| p.ties = ties);
                vec![]
            }
            ZoneDown::Hero { who, hero } => {
                self.people.entry(who).and_modify(|p| p.hero = hero);
                vec![]
            }
            _ => vec![],
        }
        .into_iter()
        .filter(|_| !deaf)
        .collect()
    }
}

pub struct World {
    pub realm: Realm,
    pub now: Ms,
    links: Link,
    heard: BTreeMap<Link, Vec<Arc<[u8]>>>,
    pub zones: BTreeMap<Link, Host>,
    /// Grands livres reliés, et leur naissance.
    pub books: BTreeMap<Link, u64>,
    /// Naissance du dernier que nous avons entendu accepter.
    pub book: u64,
    pub clients: BTreeMap<Link, String>,
    pub closed: BTreeSet<Link>,
    /// Personnages connus du grand livre : leur compte et leur fiche.
    pub heroes: BTreeMap<String, (String, Hero)>,
    /// Ce que le grand livre dit de qui se connecte. Ni guilde, ni blocage, ni voix pour qui n'est pas ici.
    pub told: BTreeMap<String, Vec<LedgerUp>>,
    pub side: Vec<Action>,
    /// Ordres qu'un serveur laisse sans réponse : (« z1 », « open »).
    pub deaf: Vec<(&'static str, &'static str)>,
    /// Personnes en plein combat : leur zone refuse de les rendre.
    pub fighting: Vec<String>,
    /// Écritures demandées au disque et pas encore faites. Sans ce réglage, elles se font tout de suite.
    pub slow_disk: bool,
    pub unwritten: Vec<u64>,
}
impl World {
    pub fn new(rules: Rules, birth: Birth) -> Self {
        let now = birth.now;
        let mut w = Self {
            realm: Realm::new(Arc::new(rules), birth),
            now,
            links: 0,
            heard: BTreeMap::new(),
            zones: BTreeMap::new(),
            books: BTreeMap::new(),
            book: 0,
            closed: BTreeSet::new(),
            clients: BTreeMap::new(),
            heroes: BTreeMap::new(),
            told: BTreeMap::new(),
            side: vec![],
            deaf: vec![],
            fighting: vec![],
            slow_disk: false,
            unwritten: vec![],
        };
        w.event(Event::Tick);
        w
    }
    /// Un monde ouvert : un serveur de zone à douze places et le grand livre.
    pub fn open() -> (Self, Link, Link) {
        let mut w = Self::new(rules(), birth());
        let zone = w.zone("z1", 12);
        let ledger = w.ledger();
        (w, zone, ledger)
    }
    /// Le Royaume meurt d'un coup et repart, à cette heure. Rend les serveurs de zone : ils vivent toujours, coupés de nous.
    pub fn reborn(&mut self, now: Ms) -> Vec<Host> {
        let hosts: Vec<Host> = std::mem::take(&mut self.zones).into_values().collect();
        self.now = now;
        let awaited = hosts.iter().map(|h| (h.id.clone(), h.boot)).collect();
        let birth = Birth { now, awaited, lease: self.realm.rules.times.lease, ledger_boot: self.book, seed: [8; 32], ..birth() };
        self.realm = Realm::new(self.realm.rules.clone(), birth);
        (self.books, self.clients) = (BTreeMap::new(), BTreeMap::new());
        self.event(Event::Tick);
        hosts
    }

    pub fn event(&mut self, event: Event) {
        let mut todo = VecDeque::from([event]);
        while let Some(event) = todo.pop_front() {
            let mut out = vec![];
            self.realm.handle(self.now, event, &mut out);
            assert_eq!(self.realm.audit(), Vec::<String>::new());
            for action in out {
                match action {
                    Action::Send { to, bytes, .. } => {
                        for link in to {
                            self.heard.entry(link).or_default().push(bytes.clone());
                            todo.extend(self.answers(link, &bytes));
                        }
                    }
                    Action::Close { link } => {
                        self.closed.insert(link);
                        self.clients.remove(&link);
                        self.zones.remove(&link);
                        self.books.remove(&link);
                    }
                    Action::Zones { n, .. } | Action::Ledger { n, .. } => {
                        if let Action::Ledger { boot, .. } = action {
                            self.book = boot;
                        }
                        if self.slow_disk {
                            self.unwritten.push(n);
                        } else {
                            todo.push_back(Event::Written { n });
                        }
                        self.side.push(action);
                    }
                    other => self.side.push(other),
                }
            }
        }
    }
    fn answers(&mut self, link: Link, bytes: &[u8]) -> Vec<Event> {
        if let Some(host) = self.zones.get_mut(&link) {
            let msg = ZoneDown::decode(bytes).unwrap();
            let deaf = self.deaf.iter().any(|(z, order)| *z == host.id && *order == msg.name());
            let fights = |who: &str| self.fighting.iter().any(|w| w == who);
            return host.obey(msg, deaf, fights).into_iter().map(|msg| Event::FromZone { link, msg }).collect();
        }
        if !self.books.contains_key(&link) {
            return vec![];
        }
        let (null, none) = (Value::Null, String::new);
        let said = match LedgerDown::decode(bytes).unwrap() {
            LedgerDown::Clock { .. } => vec![LedgerUp::Beat],
            LedgerDown::Pick { n, account, who } => match self.heroes.get(&who) {
                Some((owner, hero)) if *owner == account => {
                    vec![LedgerUp::Hero { who, account, hero: hero.clone() }, LedgerUp::Did { n, ok: true, result: null, why: none() }]
                }
                _ => vec![LedgerUp::Did { n, ok: false, result: null, why: "Ce personnage n’existe pas.".into() }],
            },
            LedgerDown::Online { who } => {
                let nothing = || vec![LedgerUp::Ties { who: who.clone(), guild: none(), party_open_ms: 0, guild_open_ms: 0 }, shut(&who, &[], &[])];
                self.told.get(&who).cloned().unwrap_or_else(nothing)
            }
            _ => vec![],
        };
        said.into_iter().map(|msg| Event::FromLedger { link, msg }).collect()
    }

    // -- liens ------------------------------------------------------------------------------
    pub fn link(&mut self) -> Link {
        self.links += 1;
        self.links
    }
    pub fn zone(&mut self, id: &str, slots: u8) -> Link {
        self.plug(Host::new(id, self.now, slots))
    }
    /// Un serveur de zone se connecte et dit ce qu'il tient.
    pub fn plug(&mut self, host: Host) -> Link {
        let (link, here) = (self.link(), host.here());
        self.event(Event::Zone { link, id: host.id.clone() });
        self.zones.insert(link, host);
        here.into_iter().filter(|m| !matches!(m, ZoneUp::People { rows } if rows.is_empty())).for_each(|msg| self.event(Event::FromZone { link, msg }));
        link
    }
    /// Le fil casse ; le serveur, lui, continue.
    pub fn unplug(&mut self, link: Link) -> Host {
        let host = self.zones.remove(&link).unwrap();
        self.event(Event::Down { link });
        host
    }
    pub fn from_zone(&mut self, link: Link, msg: ZoneUp) {
        self.event(Event::FromZone { link, msg });
    }
    /// Un grand livre qui démarre : il prend le numéro de naissance que le Royaume lui donne.
    pub fn ledger(&mut self) -> Link {
        self.ledger_born(None, vec![])
    }
    pub fn ledger_born(&mut self, boot: Option<u64>, past: Vec<u64>) -> Link {
        let link = self.link();
        self.books.insert(link, 0);
        self.event(Event::Ledger { link });
        let given = self.hear::<LedgerDown>(link).into_iter().find_map(|m| if let LedgerDown::Hello { birth, .. } = m { Some(birth) } else { None }).unwrap();
        let boot = boot.unwrap_or(given);
        self.books.insert(link, boot);
        self.event(Event::FromLedger { link, msg: LedgerUp::Here { contract: CONTRACT, boot, past } });
        link
    }
    /// Le même grand livre rappelle après une coupure.
    pub fn ledger_back(&mut self) -> Link {
        self.ledger_born(Some(self.book), vec![])
    }
    pub fn from_ledger(&mut self, link: Link, msg: LedgerUp) {
        self.event(Event::FromLedger { link, msg });
    }
    /// « compte 1 » se connecte ; son personnage s'appelle « c:p1 », « Joueur 1 ».
    pub fn client(&mut self, n: u32) -> Link {
        let (account, link) = (format!("compte {n}"), self.link());
        self.hero(&format!("c:p{n}"), &account, &format!("Joueur {n}"));
        self.clients.insert(link, format!("c:p{n}"));
        self.event(Event::Client { link, account });
        link
    }
    /// Un personnage de plus, connu du grand livre.
    pub fn hero(&mut self, who: &str, account: &str, name: &str) {
        let hero = Hero { name: name.into(), body: "blade".into(), school: "blade".into(), voie: "kwang".into(), look: vec![], level: 1, seen: Value::Null };
        self.heroes.entry(who.into()).or_insert((account.into(), hero));
    }
    pub fn up(&mut self, link: Link, msg: ClientUp) {
        self.event(Event::FromClient { link, msg });
    }
    /// Une personne qui choisit son personnage, sans dire si elle entre tout de suite.
    pub fn knock(&mut self, n: u32) -> Link {
        let link = self.client(n);
        self.up(link, enter(n));
        link
    }
    /// Une personne dans le monde, à la région de départ.
    pub fn enter(&mut self, n: u32) -> Link {
        let link = self.knock(n);
        let said = self.hear::<ClientDown>(link);
        assert!(said.iter().any(|m| matches!(m, ClientDown::Placed { .. })), "c:p{n} n'est pas entré : {said:?}");
        link
    }
    pub fn leave(&mut self, link: Link) {
        self.clients.remove(&link);
        self.books.remove(&link);
        self.event(Event::Down { link });
    }
    /// Ce que ce lien a reçu depuis la dernière fois.
    pub fn hear<T: Wire>(&mut self, link: Link) -> Vec<T> {
        self.heard.remove(&link).unwrap_or_default().iter().map(|b| T::decode(b).unwrap()).collect()
    }
    pub fn heard(&self) -> &BTreeMap<Link, Vec<Arc<[u8]>>> {
        &self.heard
    }
    pub fn signals(&mut self) -> Vec<String> {
        std::mem::take(&mut self.side)
            .into_iter()
            .filter_map(|a| if let Action::Signal { kind, detail, .. } = a { Some(format!("{kind} : {detail}")) } else { None })
            .collect()
    }

    // -- temps --------------------------------------------------------------------------------
    /// Le temps passe ; chacun donne signe de vie.
    pub fn wait(&mut self, ms: Ms) {
        let end = self.now + ms;
        while self.now < end {
            self.now = (self.now + 1000).min(end);
            if self.now % 5000 < 1000 || self.now == end {
                self.alive();
            }
            self.event(Event::Tick);
        }
    }
    pub fn alive(&mut self) {
        for link in self.zones.keys().copied().collect::<Vec<_>>() {
            self.from_zone(link, ZoneUp::Beat { n: 0, tick_p95_us: 0, players: 0 });
        }
        for link in self.clients.keys().copied().collect::<Vec<_>>() {
            self.up(link, ClientUp::Ping { t: 0 });
        }
    }
    /// Le temps passe et personne ne dit rien.
    pub fn hush(&mut self, ms: Ms) {
        let end = self.now + ms;
        while self.now < end {
            self.now = (self.now + 1000).min(end);
            self.event(Event::Tick);
        }
    }

    // -- où en est chacun --------------------------------------------------------------------------
    /// La zone qui fait vivre cette personne, puis son époque et sa scène.
    pub fn held(&self, who: &str) -> (Link, u64, u64) {
        let row = |h: &Host| h.people.get(who).filter(|p| p.stage == Stage::Held).map(|p| (p.epoch, p.scene));
        let found: Vec<_> = self.zones.iter().filter_map(|(link, h)| row(h).map(|(epoch, scene)| (*link, epoch, scene))).collect();
        assert_eq!(found.len(), 1, "{who} a {} corps", found.len());
        found[0]
    }
    /// Une porte prise dans la zone qui tient cette personne. Rend le refus, s'il y en a un.
    pub fn door(&mut self, who: &str, door: &str) -> Option<String> {
        let (link, epoch, _) = self.held(who);
        self.hear::<ZoneDown>(link);
        self.from_zone(link, ZoneUp::Door { who: who.into(), epoch, door: door.into() });
        self.hear::<ZoneDown>(link).into_iter().find_map(|m| if let ZoneDown::Refused { why, .. } = m { Some(why) } else { None })
    }
    pub fn region(&self, who: &str) -> String {
        let scene = self.realm.person(who).and_then(|p| p.seat.here());
        self.realm.scenes().find(|s| Some(s.id) == scene).map(|s| self.realm.rules.regions[s.region].id.clone()).unwrap_or_default()
    }
    /// Serveur de zone où cette personne se trouve, ou va.
    pub fn home(&self, who: &str) -> String {
        let scene = self.realm.person(who).and_then(|p| p.seat.scene());
        self.realm.scenes().find(|s| Some(s.id) == scene).map(|s| s.zone.clone()).unwrap_or_default()
    }
    pub fn seat(&self, who: &str) -> Seat {
        self.realm.person(who).unwrap().seat.clone()
    }
    pub fn state(&self, who: &str) -> String {
        String::from_utf8_lossy(&self.realm.person(who).unwrap().dossier.state).into_owned()
    }
    pub fn layers(&self, region: &str) -> usize {
        self.realm.scenes().filter(|s| self.realm.rules.regions[s.region].id == region).count()
    }
    pub fn did(&mut self, ledger: Link, n: u64) {
        self.from_ledger(ledger, LedgerUp::Did { n, ok: true, result: Value::Null, why: String::new() });
    }
    /// Un fait au nom de la zone qui le dit. Rend la question telle que le grand livre l'a reçue, s'il l'a reçue.
    pub fn fact(&mut self, zone: Link, ledger: Link, n: u64, (who, epoch): (&str, u64), kind: &str, args: &[&str]) -> Option<u64> {
        let args = args.iter().map(|a| Value::Text(a.to_string())).collect();
        self.hear::<LedgerDown>(ledger);
        let id = fact_id(&self.zones[&zone], n);
        self.from_zone(zone, ZoneUp::Fact { n, id, who: who.into(), epoch, kind: kind.into(), args });
        self.hear::<LedgerDown>(ledger).into_iter().find_map(|m| if let LedgerDown::Fact { n, .. } = m { Some(n) } else { None })
    }
}

/// « jour:f:zone:naissance:numéro », les deux derniers en base 36.
pub fn fact_id(host: &Host, n: u64) -> String {
    let base36 = |mut n: u64| {
        let mut out = vec![];
        loop {
            out.push(char::from_digit((n % 36) as u32, 36).unwrap());
            n /= 36;
            if n == 0 {
                break out.iter().rev().collect::<String>();
            }
        }
    };
    format!("0:f:{}:{}:{}", host.id, base36(host.boot), base36(n))
}
pub fn enter(n: u32) -> ClientUp {
    ClientUp::Enter { who: format!("c:p{n}") }
}
pub fn act(key: &str, command: &str) -> ClientUp {
    ClientUp::Act { key: key.into(), command: command.into(), args: vec![] }
}
/// Ce que le grand livre dit des blocages d'une personne, de compte à compte. Sa voix reste fermée.
pub fn shut(who: &str, muted: &[&str], blocked: &[&str]) -> LedgerUp {
    let [muted, blocked] = [muted, blocked].map(|list| list.iter().map(|account| account.to_string()).collect());
    LedgerUp::Shut { who: who.into(), muted, blocked, voice: false, foes: false, silent_ms: 0 }
}
pub fn say(channel: Channel, to: &str, text: &str) -> ClientUp {
    ClientUp::Say { channel, to: to.into(), text: text.into() }
}
pub fn party(act: PartyAct, who: &str) -> ClientUp {
    ClientUp::Party { act, who: who.into() }
}
pub fn run(id: &str, members: &[&str], fresh: bool) -> LedgerUp {
    LedgerUp::Run { run: id.into(), dungeon: "dg_underways".into(), members: members.iter().map(|m| m.to_string()).collect(), fresh }
}
/// Les phrases entendues, dans l'ordre.
pub fn phrases(all: Vec<ClientDown>) -> Vec<String> {
    all.into_iter().filter_map(|m| if let ClientDown::Heard { text, .. } = m { Some(text) } else { None }).collect()
}
pub fn refusals(all: Vec<ClientDown>) -> Vec<String> {
    all.into_iter().filter_map(|m| if let ClientDown::Refused { why, .. } = m { Some(why) } else { None }).collect()
}
