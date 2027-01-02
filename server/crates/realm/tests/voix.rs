//! La voix, du Royaume jusqu'aux oreilles : le vrai Royaume et le vrai relais, sans réseau entre les deux.
//!
//! Chaque essai regarde ce que reçoivent les jeux, les zones et le grand livre. Les pannes au hasard sont dans `aelyra-storm`, et
//! les portées dans `aelyra-voice`.
#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]
use aelyra_realm::{Action, Birth, Event, Link, Ms, Passport, Permit, Realm, rules::Rules};
use aelyra_voice::{Action as Do, Card, Input, Output, Station};
use aelyra_wire::{
    VoiceChannel::{Guild, Near, Party},
    *,
};
use std::{
    collections::{BTreeMap, BTreeSet, HashMap, HashSet, VecDeque},
    path::PathBuf,
    sync::Arc,
};

/// Une heure où aucune ville n'en croise une autre.
const START: Ms = 1_800_002_400_000;
const HOUR: Ms = 3_600_000;
const ALL: VoiceOpen = VoiceOpen { near: true, party: true, guild: true };
/// Vingt millisecondes d'Opus, en apparence : le relais ne lit que le premier octet.
const VOICE: [u8; 40] = [9 << 3; 40];
const NOBODY: [u32; 0] = [];

fn data() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../design/data")
}
fn birth() -> Birth {
    Birth { now: START, opened: START, seed: [7; 32], awaited: vec![], lease: 0, ledger_boot: 0, barred: vec![] }
}
fn who(n: u32) -> String {
    format!("c:p{n}")
}
fn number(who: &str) -> u32 {
    who[3..].parse().unwrap()
}
/// Son compte. `c:p102` est l'autre personnage de la personne qui joue `c:p2`.
fn account(n: u32) -> String {
    format!("compte {}", n % 100)
}
fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

/// Une place chez un relais, telle que le Royaume l'a dite.
#[derive(Clone, Debug, PartialEq)]
struct Place {
    address: String,
    port: u16,
    seat: u32,
    key: [u8; 32],
}
/// Le jeu d'une personne.
#[derive(Default)]
struct Game {
    n: u32,
    /// Ce que le Royaume lui a dit de la voix, dans l'ordre.
    told: Vec<Result<Place, VoiceOff>>,
    names: HashMap<u8, VoiceName>,
    heard: Vec<(String, VoiceChannel)>,
    receipts: Vec<VoiceName>,
    at: u16,
    rest: Vec<ClientDown>,
}
impl Game {
    fn place(&self) -> Option<Place> {
        self.told.last()?.clone().ok()
    }
}
/// Un serveur de zone : ses lieux, les corps qu'il tient, et sa place chez le relais.
#[derive(Clone)]
struct Host {
    id: String,
    boot: Ms,
    place: Option<Place>,
    scenes: BTreeMap<u64, SceneRow>,
    bodies: BTreeMap<String, (u64, u64, Bonds)>,
}
/// Un relais, et la coquille qui tient ses clés : ce qui n'est pas scellé avec l'une d'elles n'existe pas.
struct Air {
    station: Station,
    port: u16,
    seats: HashMap<u32, [u8; 32]>,
}
/// Réglages d'une personne dans le grand livre. Les listes disent des comptes.
#[derive(Clone, Default)]
struct Mood {
    voice: bool,
    silent: Ms,
    muted: Vec<u32>,
    blocked: Vec<u32>,
}

struct World {
    realm: Realm,
    now: Ms,
    links: Link,
    todo: VecDeque<Event>,
    games: BTreeMap<Link, Game>,
    hosts: BTreeMap<Link, Host>,
    airs: BTreeMap<Link, Air>,
    ledger: Link,
    asked: Vec<LedgerDown>,
    moods: BTreeMap<u32, Mood>,
    side: Vec<Action>,
    /// Toutes les clés jamais données. Aucune ne sert deux fois.
    keys: HashSet<[u8; 32]>,
}
impl World {
    fn new(birth: Birth) -> Self {
        let now = birth.now;
        let realm = Realm::new(Arc::new(Rules::read(&data()).unwrap()), birth);
        let mut w = Self {
            realm,
            now,
            links: 0,
            todo: VecDeque::new(),
            games: BTreeMap::new(),
            hosts: BTreeMap::new(),
            airs: BTreeMap::new(),
            ledger: 0,
            asked: vec![],
            moods: BTreeMap::new(),
            side: vec![],
            keys: HashSet::new(),
        };
        w.run(Event::Tick);
        w
    }
    /// Un serveur de zone et le grand livre. Pas encore de relais.
    fn mute() -> Self {
        let mut w = Self::new(birth());
        w.zone("z1");
        w.book();
        w
    }
    fn open() -> Self {
        let mut w = Self::mute();
        w.relay(START, 1);
        w
    }
    fn link(&mut self) -> Link {
        self.links += 1;
        self.links
    }
    fn zone(&mut self, id: &str) {
        self.back(Host { id: id.into(), boot: self.now, place: None, scenes: BTreeMap::new(), bodies: BTreeMap::new() });
    }
    /// Ce serveur de zone se présente, avec tout ce qu'il tient déjà.
    fn back(&mut self, host: Host) {
        let link = self.link();
        let people = host.bodies.iter().map(|(who, (epoch, scene, ties))| PersonRow {
            who: who.clone(),
            name: format!("Joueur {}", number(who)),
            epoch: *epoch,
            scene: *scene,
            stage: Stage::Held,
            zone: String::new(),
            ties: ties.clone(),
            state: vec![1],
        });
        let here = ZoneUp::Here {
            contract: CONTRACT,
            boot: host.boot,
            address: "127.0.0.1".into(),
            port: 7001,
            slots: 12,
            regions: vec![],
            scenes: host.scenes.values().cloned().collect(),
            people: people.collect(),
        };
        let id = host.id.clone();
        self.hosts.insert(link, host);
        self.run(Event::Zone { link, id });
        self.run(Event::FromZone { link, msg: here });
    }
    /// Le fil de ce serveur de zone est coupé. Il garde ce qu'il tient.
    fn cut(&mut self, id: &str) -> Host {
        let link = *self.hosts.iter().find(|(_, h)| h.id == id).unwrap().0;
        let host = self.hosts.remove(&link).unwrap();
        self.run(Event::Down { link });
        host
    }
    fn book(&mut self) {
        self.ledger = self.link();
        self.run(Event::Ledger { link: self.ledger });
        self.run(Event::FromLedger { link: self.ledger, msg: LedgerUp::Here { contract: CONTRACT, boot: START } });
    }
    fn from_book(&mut self, msg: LedgerUp) {
        self.run(Event::FromLedger { link: self.ledger, msg });
    }
    /// Un relais. `n` distingue les adresses de deux relais.
    fn relay(&mut self, boot: Ms, n: u16) -> Link {
        let link = self.link();
        let card = Card { boot, address: ("voix.dehors".into(), 7100 + n), inner: ("voix.dedans".into(), 7200 + n) };
        let rules = aelyra_voice::rules::Rules::read(&data()).unwrap();
        self.airs.insert(link, Air { station: Station::new(rules, card), port: n, seats: HashMap::new() });
        self.air(link, Input::Up);
        self.run(Event::Voice { link });
        link
    }

    // -- ce qui circule -------------------------------------------------------------------------
    fn run(&mut self, event: Event) {
        self.todo.push_back(event);
        while let Some(event) = self.todo.pop_front() {
            let mut out = vec![];
            self.realm.handle(self.now, event, &mut out);
            assert_eq!(self.realm.audit(), Vec::<String>::new());
            for action in out {
                match action {
                    Action::Send { to, bytes, .. } => to.into_iter().for_each(|link| self.deliver(link, &bytes)),
                    Action::Close { link } => {
                        self.games.remove(&link);
                        self.hosts.remove(&link);
                        self.air(link, Input::Down);
                    }
                    other => self.side.push(other),
                }
            }
        }
    }
    fn deliver(&mut self, link: Link, bytes: &[u8]) {
        if link == self.ledger {
            self.asked.push(LedgerDown::decode(bytes).unwrap());
        } else if self.airs.contains_key(&link) {
            assert!(!bytes.windows(7).any(|w| w == b"compte "), "le relais n’a pas à savoir à qui sont les comptes");
            self.air(link, Input::Realm(VoiceDown::decode(bytes).unwrap()));
        } else if let Some(host) = self.hosts.get_mut(&link) {
            let answers = host.reads(ZoneDown::decode(bytes).unwrap());
            if let Some(place) = &host.place {
                self.keys.insert(place.key);
            }
            self.todo.extend(answers.into_iter().map(|msg| Event::FromZone { link, msg }));
        } else if let Some(game) = self.games.get_mut(&link) {
            match ClientDown::decode(bytes).unwrap() {
                ClientDown::Voice { seat, key, address, port } => {
                    assert!(self.keys.insert(key), "une clé a servi deux fois");
                    game.told.push(Ok(Place { address, port, seat, key }));
                }
                ClientDown::Voiceless { why } => game.told.push(Err(why)),
                other => game.rest.push(other),
            }
        }
    }
    fn air(&mut self, link: Link, input: Input) {
        let Some(air) = self.airs.get_mut(&link) else { return };
        let mut out = vec![];
        air.station.handle(self.now - START + 77, input, &mut out); // sa montre n'est pas la nôtre
        assert_eq!(air.station.relay.audit(), Vec::<String>::new());
        for output in out {
            match output {
                Output::Do(Do::Open { seat, key, .. }) => assert!(air.seats.insert(seat, key).is_none(), "la place {seat} était déjà ouverte"),
                Output::Do(Do::Close { seat }) => assert!(air.seats.remove(&seat).is_some(), "la place {seat} n'était pas ouverte"),
                Output::Do(Do::Post { .. }) => {} // des murs à compter, que personne n'essaie ici
                Output::Do(Do::Talk { seat, msg }) => {
                    let (port, key) = (7100 + air.port, air.seats[&seat]);
                    let mine = |g: &&mut Game| g.place().is_some_and(|p| (p.port, p.seat, p.key) == (port, seat, key));
                    if let (Some(game), TalkDown::Mix { clips, names }) = (self.games.values_mut().find(mine), msg) {
                        for name in names {
                            game.receipts.push(name.clone());
                            game.names.insert(name.voice, name);
                        }
                        game.heard.extend(clips.iter().map(|c| &game.names[&c.voice]).map(|n| (n.who.clone(), n.channel)));
                    }
                }
                Output::Realm(msg) => self.todo.push_back(Event::FromVoice { link, msg }),
                Output::HangUp { .. } => self.todo.push_back(Event::Down { link }),
            }
        }
    }
    /// Le temps passe, et chacun donne signe de vie.
    fn wait(&mut self, ms: Ms) {
        let end = self.now + ms;
        while self.now < end {
            self.now = (self.now + 500).min(end);
            for link in self.hosts.keys().copied().collect::<Vec<_>>() {
                self.run(Event::FromZone { link, msg: ZoneUp::Beat { n: 0, tick_p95_us: 0, players: 0 } });
            }
            for link in self.games.keys().copied().collect::<Vec<_>>() {
                self.run(Event::FromClient { link, msg: ClientUp::Ping { t: 0 } });
            }
            self.tick();
        }
    }
    fn tick(&mut self) {
        for link in self.airs.keys().copied().collect::<Vec<_>>() {
            self.air(link, Input::Tick);
        }
        self.run(Event::Tick);
    }

    // -- les gens ---------------------------------------------------------------------------------
    fn game(&mut self, n: u32) -> &mut Game {
        self.games.values_mut().find(|g| g.n == n).unwrap()
    }
    fn link_of(&self, n: u32) -> Link {
        *self.games.iter().find(|(_, g)| g.n == n).unwrap().0
    }
    fn up(&mut self, n: u32, msg: ClientUp) {
        self.run(Event::FromClient { link: self.link_of(n), msg });
    }
    fn connect(&mut self, n: u32) {
        let link = self.link();
        self.games.insert(link, Game { n, ..Game::default() });
        self.run(Event::Client { link, passport: Passport { account: account(n), who: who(n), name: format!("Joueur {n}") } });
    }
    fn enter(&mut self, n: u32) {
        self.connect(n);
        self.up(n, ClientUp::Enter);
        assert!(self.ties(n).is_some(), "{} n'est pas entré", who(n));
    }
    /// Ce que sa zone sait de ses liens. Rien si aucune zone ne la tient.
    fn ties(&self, n: u32) -> Option<Bonds> {
        self.hosts.values().find_map(|h| h.bodies.get(&who(n))).map(|(_, _, ties)| ties.clone())
    }
    fn permit(&self, n: u32, open: VoiceOpen, left: i64) -> Option<Permit> {
        Some(Permit { account: account(n), open, until: self.now.saturating_add_signed(left) })
    }
    /// Le jeu de `n` montre ce permis. Rend ce que le Royaume répond.
    fn show(&mut self, n: u32, permit: Option<Permit>) -> Vec<Result<Place, VoiceOff>> {
        let before = self.game(n).told.len();
        self.run(Event::Permit { link: self.link_of(n), permit });
        self.game(n).told[before..].to_vec()
    }
    fn mood(&mut self, n: u32, change: impl FnOnce(&mut Mood)) {
        let mood = self.moods.entry(n).or_default();
        change(mood);
        let (m, list) = (mood.clone(), |l: &[u32]| l.iter().map(|n| account(*n)).collect());
        let msg = LedgerUp::Shut { who: who(n), muted: list(&m.muted), blocked: list(&m.blocked), voice: m.voice, foes: false, silent_ms: m.silent };
        self.from_book(msg);
    }
    fn guild(&mut self, people: &[u32], guild: &str) {
        for n in people {
            self.from_book(LedgerUp::Ties { who: who(*n), guild: guild.into(), party_open_ms: 0, guild_open_ms: 0 });
        }
    }
    fn party(&mut self, n: u32, act: PartyAct, other: &str) {
        self.up(n, ClientUp::Party { act, who: other.into() });
    }
    /// Dans le monde, voix ouverte partout.
    fn voiced(&mut self, people: &[u32]) {
        for n in people.iter().copied() {
            self.enter(n);
            self.mood(n, |m| m.voice = true);
            let permit = self.permit(n, ALL, 10 * HOUR as i64);
            assert!(matches!(self.show(n, permit)[..], [Ok(_)]));
        }
    }
    fn door(&mut self, n: u32, door: &str) {
        let (link, epoch) = self.hosts.iter().find_map(|(l, h)| Some((*l, h.bodies.get(&who(n))?.0))).unwrap();
        self.run(Event::FromZone { link, msg: ZoneUp::Door { who: who(n), epoch, door: door.into() } });
    }

    // -- la voix ------------------------------------------------------------------------------------
    /// Envoie un message scellé avec cette place, s'il se trouve un relais pour l'ouvrir.
    fn sealed(&mut self, place: &Place, input: Input) {
        let port = place.port - if place.address == "voix.dehors" { 7100 } else { 7200 };
        let to = self.airs.iter().find(|(_, a)| a.port == port && a.seats.get(&place.seat) == Some(&place.key)).map(|(l, _)| *l);
        if let Some(link) = to {
            self.air(link, input);
        }
    }
    /// Chaque zone dit où sont ceux dont la voix est ouverte : à un mètre les uns des autres.
    fn spots(&mut self) {
        for host in self.hosts.values().cloned().collect::<Vec<_>>() {
            let Some(place) = host.place else { continue };
            let rows: Vec<_> =
                host.bodies.iter().filter(|(_, b)| b.2.voice).map(|(who, b)| VoiceSpot { epoch: b.0, x: (number(who) % 100) as f32, y: 0.0, z: 0.0 }).collect();
            if !rows.is_empty() {
                self.sealed(&place, Input::Post { seat: place.seat, msg: PostUp::Spots { sees: false, rows } });
            }
        }
    }
    /// `n` dit une courte phrase. Rend ceux qui l'ont entendue sur ce canal.
    fn say(&mut self, n: u32, channel: VoiceChannel) -> Vec<u32> {
        let place = self.game(n).place();
        self.say_as(n, channel, place)
    }
    fn say_as(&mut self, n: u32, channel: VoiceChannel, place: Option<Place>) -> Vec<u32> {
        self.spots();
        for place in self.games.values().filter_map(Game::place).collect::<Vec<_>>() {
            self.sealed(&place, Input::Talk { seat: place.seat, msg: TalkUp::Pulse { t: 0, token: 0, ears: 7 }, lost: 0 });
        }
        self.games.values_mut().for_each(|g| g.heard.clear());
        for end in [false, false, true] {
            self.game(n).at += 1;
            let at = self.game(n).at;
            if let Some(place) = &place {
                let msg = TalkUp::Sound { at, channel, mode: VoiceMode::Speech, end, opus: VOICE.to_vec(), before: vec![] };
                self.sealed(place, Input::Talk { seat: place.seat, msg, lost: 0 });
            }
            for _ in 0..4 {
                self.now += 5;
                self.tick();
            }
        }
        let heard: BTreeSet<u32> = self.games.values().filter(|g| g.heard.contains(&(who(n), channel))).map(|g| g.n).collect();
        heard.into_iter().collect()
    }
}
impl Host {
    fn reads(&mut self, msg: ZoneDown) -> Vec<ZoneUp> {
        match msg {
            ZoneDown::Open { scene, region, layer, map, run, .. } => {
                self.scenes.insert(scene, SceneRow { scene, region, layer, map, run, open: true });
                return vec![ZoneUp::Opened { scene }];
            }
            ZoneDown::Close { scene } => {
                self.scenes.remove(&scene);
                return vec![ZoneUp::Closed { scene }];
            }
            ZoneDown::Expect { who, epoch, scene, ties, .. } => {
                self.bodies.insert(who.clone(), (epoch, scene, ties));
                return vec![ZoneUp::Ready { who: who.clone(), epoch }, ZoneUp::Arrived { who, epoch }];
            }
            ZoneDown::Release { who, epoch, .. } => {
                self.bodies.remove(&who);
                return vec![ZoneUp::Gone { who, epoch, exit: Exit::Asked, state: vec![1] }];
            }
            ZoneDown::Drop { who, epoch } => {
                if self.bodies.get(&who).is_some_and(|b| b.0 == epoch) {
                    self.bodies.remove(&who);
                }
            }
            ZoneDown::Ties { who, ties } => self.bodies.get_mut(&who).unwrap().2 = ties,
            ZoneDown::Voice { seat, key, address, port } => self.place = Some(Place { address, port, seat, key }),
            ZoneDown::Voiceless => self.place = None,
            _ => {}
        }
        vec![]
    }
}

// -- avoir une place --------------------------------------------------------------------------

#[test]
fn une_place_demande_un_permis_un_reglage_et_un_relais() {
    let mut w = World::mute();
    w.enter(1);
    w.wait(5000);
    assert!(w.game(1).told.is_empty(), "le jeu n'a rien demandé, on ne lui dit rien");
    // Sans permis valable : fermée. La raison n'est pas dite, seulement que c'est fermé.
    let closed = [Err(VoiceOff::Closed)];
    let nothing = VoiceOpen { near: false, party: false, guild: false };
    for permit in [None, w.permit(2, ALL, HOUR as i64), w.permit(1, ALL, 0), w.permit(1, ALL, -1), w.permit(1, nothing, HOUR as i64)] {
        assert_eq!(w.show(1, permit.clone()), closed, "{permit:?}");
    }
    w.wait(60_000);
    // Avec un permis, il manque encore le réglage de la personne : coupée par défaut. Puis le relais.
    let good = w.permit(1, ALL, HOUR as i64);
    assert_eq!(w.show(1, good.clone()), [Err(VoiceOff::Off)]);
    w.mood(1, |m| m.voice = true);
    assert_eq!(w.game(1).told.last(), Some(&Err(VoiceOff::Away)));
    assert!(w.hosts.values().all(|h| h.place.is_none()) && !w.ties(1).unwrap().voice);
    let air = w.relay(START, 1);
    let Ok(place) = w.game(1).told.last().unwrap().clone() else { panic!() };
    let post = w.hosts.values().next().unwrap().place.clone().unwrap();
    // Le jeu et la zone n'atteignent pas le relais par la même adresse, et n'ont pas la même clé.
    assert_eq!((place.address.as_str(), place.port), ("voix.dehors", 7101));
    assert_eq!((post.address.as_str(), post.port), ("voix.dedans", 7201));
    assert!(place.seat != post.seat && place.key != post.key && w.airs[&air].seats == HashMap::from([(place.seat, place.key), (post.seat, post.key)]));
    assert!(w.ties(1).unwrap().voice, "sa zone doit maintenant dire où elle est");
    // Elle coupe tout : sa place disparaît partout, et sa zone n'a plus rien à dire.
    w.mood(1, |m| m.voice = false);
    assert_eq!(w.game(1).told.last(), Some(&Err(VoiceOff::Off)));
    assert!(!w.airs[&air].seats.contains_key(&place.seat) && !w.ties(1).unwrap().voice);
}

#[test]
fn une_place_finit_avec_son_permis_ou_sa_connexion() {
    let mut w = World::open();
    w.voiced(&[1, 2]);
    let end = w.now + 60_000;
    let first = w.show(1, w.permit(1, ALL, 60_000)).remove(0).unwrap();
    assert_eq!(w.say(1, Near), [2]);
    w.wait(end - w.now - 1);
    assert_eq!(w.game(1).place().as_ref(), Some(&first), "une milliseconde trop tôt");
    w.wait(1);
    assert_eq!(w.game(1).told.last(), Some(&Err(VoiceOff::Closed)));
    assert_eq!(w.say_as(1, Near, Some(first.clone())), NOBODY, "l'ancienne clé n'ouvre plus rien");
    // Redemander donne toujours une place neuve : l'ancienne ne marche plus.
    let second = w.show(1, w.permit(1, ALL, HOUR as i64)).remove(0).unwrap();
    let third = w.show(1, w.permit(1, ALL, HOUR as i64)).remove(0).unwrap();
    assert!(first.key != second.key && second.key != third.key);
    assert_eq!((w.say_as(1, Near, Some(second)), w.say(1, Near)), (vec![], vec![2]));
    // Partie, sa place se ferme tout de suite. Revenue, elle doit remontrer son permis.
    let gone = w.game(2).place().unwrap();
    let link = w.link_of(2);
    w.games.remove(&link);
    w.run(Event::Down { link });
    assert!(w.airs.values().all(|a| !a.seats.contains_key(&gone.seat)));
    assert_eq!((w.say(1, Near), w.realm.voices()), (vec![], 1));
    w.connect(2);
    w.up(2, ClientUp::Enter);
    assert!(w.game(2).told.is_empty() && w.realm.voices() == 1);
    assert!(matches!(w.show(2, w.permit(2, ALL, HOUR as i64))[..], [Ok(_)]));
    assert_eq!(w.say(1, Near), [2]);
}

#[test]
fn un_jeu_qui_redemande_sans_cesse_est_freine() {
    let mut w = World::open();
    w.voiced(&[1, 2]);
    let burst = w.realm.rules.limits.voice.burst as usize;
    let given = (0..burst + 20).filter(|_| w.show(1, w.permit(1, ALL, HOUR as i64)).last().is_some_and(Result::is_ok)).count();
    assert_eq!(given, burst - 1, "la première place comptait déjà");
    assert_eq!((w.realm.voices(), w.say(1, Near)), (2, vec![2]), "la dernière place donnée marche encore, et le voisin n'a rien senti");
}

// -- qui entend qui, vu de bout en bout ----------------------------------------------------------

#[test]
fn seuls_les_canaux_des_deux_permis_s_ouvrent() {
    let mut w = World::open();
    w.voiced(&[1, 2]);
    w.guild(&[1, 2], "g:1");
    w.party(1, PartyAct::Invite, "c:p2");
    w.party(2, PartyAct::Accept, "c:p1");
    let heard = |w: &mut World| [Near, Party, Guild].map(|c| w.say(1, c) == [2]);
    assert_eq!(heard(&mut w), [true; 3]);
    for (n, open) in [(1, [false, true, false]), (2, [true, true, false])] {
        // Le canal qui manque à l'une manque aux deux, qu'elle parle ou qu'elle écoute.
        let permit = w.permit(n, VoiceOpen { near: open[0], party: open[1], guild: open[2] }, HOUR as i64);
        assert!(matches!(w.show(n, permit)[..], [Ok(_)]));
        assert_eq!(heard(&mut w), open, "permis réduit de {n}");
        let permit = w.permit(n, ALL, HOUR as i64);
        w.show(n, permit);
    }
    assert_eq!(heard(&mut w), [true; 3]);
}

#[test]
fn on_n_entend_que_les_gens_du_meme_lieu_et_son_groupe_partout() {
    let mut w = World::open();
    w.voiced(&[1, 2, 3]);
    w.party(1, PartyAct::Invite, "c:p2");
    w.party(2, PartyAct::Accept, "c:p1");
    assert_eq!((w.say(1, Near), w.say(1, Party)), (vec![2, 3], vec![2]));
    w.door(2, "jetty");
    assert_eq!((w.say(1, Near), w.say(1, Party), w.say(2, Near)), (vec![3], vec![2], vec![]));
    w.door(1, "jetty");
    assert_eq!((w.say(1, Near), w.say(3, Near)), (vec![2], vec![]));
    // Hors du monde, devant l'écran d'accueil, le groupe s'entend encore.
    w.connect(4);
    w.mood(4, |m| m.voice = true);
    assert!(matches!(w.show(4, w.permit(4, ALL, HOUR as i64))[..], [Ok(_)]));
    w.party(1, PartyAct::Invite, "c:p4");
    w.party(4, PartyAct::Accept, "c:p1");
    assert_eq!((w.say(4, Party), w.say(4, Near), w.say(1, Near)), (vec![1, 2], vec![], vec![2]));
    // Quitter le groupe coupe tout de suite, dans les deux sens.
    w.party(2, PartyAct::Leave, "");
    assert_eq!((w.say(1, Party), w.say(2, Party)), (vec![4], vec![]));
    // La guilde aussi, sur l'ordre du grand livre.
    w.guild(&[1, 3], "g:1");
    assert_eq!((w.say(1, Guild), w.say(3, Guild)), (vec![3], vec![1]));
    w.guild(&[3], "");
    assert_eq!((w.say(1, Guild), w.say(3, Guild)), (vec![], vec![]));
}

#[test]
fn couper_et_bloquer_valent_sur_tous_les_canaux() {
    let mut w = World::open();
    let all = [1, 2, 3, 102, 103]; // deux personnes ont chacune deux personnages
    w.voiced(&all);
    w.guild(&all, "g:1");
    for n in &all[1..] {
        w.party(1, PartyAct::Invite, &who(*n));
        w.party(*n, PartyAct::Accept, "c:p1");
    }
    let but = |out: &[u32]| all.into_iter().filter(|n| !out.contains(n)).collect::<Vec<_>>();
    for channel in [Near, Party, Guild] {
        assert_eq!(all.map(|n| w.say(n, channel)), all.map(|n| but(&[n])), "{channel:?}");
        // 1 coupe 2 : il ne l'entend plus, mais 2 l'entend encore et n'en sait rien. 1 bloque 3 : le silence vaut des deux côtés.
        // Changer de personnage n'y change rien.
        w.mood(1, |m| (m.muted, m.blocked) = (vec![2], vec![3]));
        let want = all.map(|n| if n == 1 { vec![2, 102] } else { but(&[n, 1]) });
        assert_eq!(all.map(|n| w.say(n, channel)), want, "{channel:?}");
        w.mood(1, |m| (m.muted, m.blocked) = (vec![], vec![]));
    }
    // La coupure d'une heure ne vaut que pour la proximité : des inconnus ne font pas taire quelqu'un dans son propre groupe.
    let end = w.now + HOUR;
    w.mood(2, |m| m.silent = end);
    assert_eq!([Near, Party, Guild].map(|c| w.say(2, c)), [vec![], but(&[2]), but(&[2])]);
    w.wait(end - w.now);
    assert_eq!(w.say(2, Near), but(&[2]), "l'heure est finie, sans que personne n'ait rien eu à faire");
}

// -- pannes -----------------------------------------------------------------------------------------

#[test]
fn un_relais_perdu_rend_toutes_les_places_et_le_suivant_en_donne_d_autres() {
    let mut w = World::open();
    w.voiced(&[1, 2]);
    let old = [1, 2].map(|n| w.game(n).place().unwrap());
    let first = *w.airs.keys().next().unwrap();
    w.airs.remove(&first);
    w.run(Event::Down { link: first });
    assert_eq!([1, 2].map(|n| w.game(n).told.last().unwrap().clone()), [Err(VoiceOff::Away), Err(VoiceOff::Away)]);
    assert!(w.hosts.values().all(|h| h.place.is_none()) && !w.realm.has_relay() && w.realm.voices() == 0);
    // Le même processus qui rappelle, ou un autre : dans les deux cas, d'autres numéros et d'autres clés.
    let second = w.relay(START, 1);
    let new = [1, 2].map(|n| w.game(n).place().unwrap());
    assert!(old.iter().all(|o| new.iter().all(|n| n.key != o.key)));
    assert_eq!((w.say(1, Near), w.say_as(1, Near, Some(old[0].clone()))), (vec![2], vec![]));
    // Un relais plus ancien est renvoyé sans que personne ne sente rien. Un plus récent prend la voix, et l'ancien se tait.
    let told = [1, 2].map(|n| w.game(n).told.len());
    let older = w.relay(START - 1, 2);
    assert!(!w.airs[&older].station.on_air() && w.airs[&older].seats.is_empty() && w.airs[&second].station.on_air());
    assert_eq!(([1, 2].map(|n| w.game(n).told.len()), w.say(1, Near)), (told, vec![2]));
    let newer = w.relay(START + 1, 3);
    assert!(!w.airs[&second].station.on_air() && w.airs[&second].seats.is_empty() && w.airs[&newer].seats.len() == 3);
    assert_eq!((w.game(1).place().unwrap().port, w.say(1, Near)), (7103, vec![2]));
    assert_eq!(w.side.iter().filter(|a| matches!(a, Action::Signal { kind: "relais vocal", .. })).count(), 1);
}

#[test]
fn un_relais_d_une_autre_version_est_renvoye_sans_rien_apprendre() {
    let mut w = World::mute();
    w.enter(1);
    w.mood(1, |m| m.voice = true);
    assert_eq!(w.show(1, w.permit(1, ALL, HOUR as i64)), [Err(VoiceOff::Away)], "elle attend un relais");
    let link = w.link();
    w.run(Event::Voice { link });
    let here = VoiceUp::Here { contract: CONTRACT ^ 1, boot: START, address: "voix.dehors".into(), port: 7101, inner: "voix.dedans".into(), inner_port: 7201 };
    let mut out = vec![];
    w.realm.handle(w.now, Event::FromVoice { link, msg: here }, &mut out);
    let said = |a: &Action| if let Action::Send { to, bytes, .. } = a { to.contains(&link).then(|| VoiceDown::decode(bytes).unwrap()) } else { None };
    assert!(matches!(&out.iter().filter_map(said).collect::<Vec<_>>()[..], [VoiceDown::Away { .. }]));
    assert!(out.iter().any(|a| matches!(a, Action::Close { link: l } if *l == link)) && !w.realm.has_relay() && w.realm.voices() == 0);
}

#[test]
fn un_relais_fige_est_quitte_et_se_tait_de_lui_meme() {
    let mut w = World::open();
    w.voiced(&[1, 2]);
    let link = *w.airs.keys().next().unwrap();
    // Le relais ne tourne plus : le Royaume s'en rend compte, et le dit à chacun.
    let mut frozen = w.airs.remove(&link).unwrap();
    w.wait(w.realm.rules.times.zone_silence + 1000);
    assert!(!w.realm.has_relay() && w.game(1).told.last() == Some(&Err(VoiceOff::Away)));
    // Il se réveille avec un paquet : personne ne l'entend, et toutes ses places se ferment avant même qu'il le lise.
    let (seat, mut out) = (*frozen.seats.keys().min().unwrap(), vec![]);
    let msg = TalkUp::Sound { at: 1, channel: Near, mode: VoiceMode::Speech, end: false, opus: VOICE.to_vec(), before: vec![] };
    frozen.station.handle(w.now - START + 77, Input::Talk { seat, msg, lost: 0 }, &mut out);
    assert_eq!(out.iter().filter(|o| matches!(o, Output::Do(Do::Close { .. }))).count(), 3);
    assert!(out.iter().any(|o| matches!(o, Output::HangUp { unwelcome: false, .. })) && !out.iter().any(|o| matches!(o, Output::Do(Do::Talk { .. }))));
}

#[test]
fn rien_ne_s_ouvre_avant_le_reveil() {
    let lease = 90_000;
    let mut w = World::new(Birth { awaited: vec!["z1".into(), "z2".into()], lease, ..birth() });
    w.book();
    w.relay(START, 1);
    w.connect(1);
    w.mood(1, |m| m.voice = true);
    assert_eq!(w.show(1, w.permit(1, ALL, HOUR as i64)), [Err(VoiceOff::Away)], "un serveur encore muet tient peut-être cette personne");
    w.zone("z1");
    w.wait(lease);
    assert!(!w.realm.awake() && w.realm.voices() == 0 && w.hosts.values().all(|h| h.place.is_none()));
    w.wait(w.realm.rules.times.lease_margin);
    assert!(w.realm.awake() && w.game(1).place().is_some() && w.hosts.values().all(|h| h.place.is_some()));
}

#[test]
fn un_serveur_de_zone_coupe_garde_sa_place_et_un_mort_la_perd() {
    let mut w = World::open();
    w.voiced(&[1, 2]);
    let post = |w: &World| w.hosts.values().next().unwrap().place.clone().unwrap();
    let first = post(&w);
    let host = w.cut("z1");
    w.wait(2000);
    w.back(host);
    assert_eq!((post(&w), w.say(1, Near)), (first.clone(), vec![2]), "le fil est revenu : la même place, sans rien perdre");
    // Un nouveau processus sous le même nom repart de zéro : il lui faut une autre clé.
    w.cut("z1");
    w.now += 10;
    w.zone("z1");
    assert!(post(&w).key != first.key && w.airs.values().all(|a| !a.seats.contains_key(&first.seat)));
    // Le relais meurt pendant une autre coupure : à son retour, la zone apprend que sa place ne vaut plus rien.
    let host = w.cut("z1");
    let link = *w.airs.keys().next().unwrap();
    w.airs.remove(&link);
    w.run(Event::Down { link });
    assert!(host.place.is_some());
    w.back(host);
    assert!(w.hosts.values().all(|h| h.place.is_none()));
}

#[test]
fn un_groupe_change_pendant_la_coupure_d_une_zone_lui_est_redit() {
    let mut w = World::open();
    w.voiced(&[1, 2]);
    assert_eq!(w.ties(1).unwrap().party, 0);
    let host = w.cut("z1");
    w.party(1, PartyAct::Invite, "c:p2");
    w.party(2, PartyAct::Accept, "c:p1");
    w.guild(&[1], "g:1");
    w.mood(2, |m| m.voice = false);
    w.back(host);
    // La zone croyait encore ce qu'elle savait avant la coupure : des alliés s'y seraient blessés, et une voix fermée suivie.
    let (one, two) = (w.ties(1).unwrap(), w.ties(2).unwrap());
    assert!(one.party != 0 && one.party == two.party && one.leads && !two.leads, "{one:?} {two:?}");
    assert_eq!((one.guild.as_str(), one.voice, two.voice), ("g:1", true, false));
}

#[test]
fn une_guilde_quittee_ne_revient_pas_avec_une_vieille_zone() {
    let mut w = World::open();
    w.voiced(&[1, 2]);
    w.guild(&[1, 2], "g:1");
    let host = w.cut("z1");
    // Le Royaume redémarre. Le grand livre dit que 1 n'a plus de guilde ; la zone, revenue après, croit encore l'inverse.
    let again = |spoken: &[u32]| {
        let mut w = World::new(Birth { now: w.now, awaited: vec!["z1".into()], lease: 30_000, ..birth() });
        w.book();
        w.connect(1);
        w.connect(2);
        w.guild(spoken, "");
        w.back(host.clone());
        [1, 2].map(|n| (w.realm.bonds(&who(n)).guild, w.ties(n).unwrap().guild))
    };
    let (none, old) = ((String::new(), String::new()), ("g:1".to_owned(), "g:1".to_owned()));
    assert_eq!(again(&[]), [old.clone(), old.clone()], "personne n'a parlé : la zone fait foi");
    assert_eq!(again(&[1]), [none, old]);
}

// -- signaler ------------------------------------------------------------------------------------------

#[test]
fn un_vrai_recu_accuse_et_un_faux_ne_fait_rien() {
    let mut w = World::open();
    w.voiced(&[1, 2, 3]);
    assert_eq!(w.say(1, Near), [2, 3]);
    let card = w.game(2).receipts.last().unwrap().clone();
    assert_eq!((card.who.as_str(), card.channel), ("c:p1", Near));
    assert!(w.now.abs_diff(card.at_ms) < 200, "l'heure du reçu est celle du Royaume, pas celle de la montre du relais");
    let show = |c: &VoiceName| vec![Value::Text(c.who.clone()), Value::Int(c.at_ms as i64), Value::Text(c.channel.name().into()), Value::Text(hex(&c.proof))];
    let mut key = 0;
    let mut report = |w: &mut World, n: u32, args: Vec<Value>| {
        (key, w.asked) = (key + 1, vec![]);
        w.wait(5000);
        w.up(n, ClientUp::Act { key: format!("1:r{key}"), command: "voice.report".into(), args });
        w.asked.drain(..).find_map(|m| if let LedgerDown::Act { n, args, recall, .. } = m { Some((n, args, recall)) } else { None }).unwrap()
    };
    let done = |w: &mut World, n: u64, new: bool| {
        (w.side, w.game(2).rest) = (vec![], vec![]);
        w.from_book(LedgerUp::Did { n, ok: true, result: Value::Bool(new), why: String::new() });
        let said = w.game(2).rest.iter().any(|m| matches!(m, ClientDown::Done { ok: true, result: Value::Null, .. }));
        let told = w.side.iter().find_map(|a| {
            if let Action::Report { by, who, blame, text, heard } = a { Some((by.clone(), who.clone(), *blame, text.clone(), heard.clone())) } else { None }
        });
        (said, told)
    };
    // Vrai : le grand livre n'apprend que qui et quand. L'équipe est prévenue si c'est neuf, et la réponse est la même sinon.
    let facts = vec![Value::Text("c:p1".into()), Value::Int(card.at_ms as i64)];
    let (n, args, recall) = report(&mut w, 2, show(&card));
    assert_eq!((args, recall), (facts, false));
    assert_eq!(done(&mut w, n, true), (true, Some(("c:p2".into(), "c:p1".into(), Blame::Voice, String::new(), vec![(card.at_ms, "near".into())]))));
    let (n, _, _) = report(&mut w, 2, show(&card));
    assert_eq!(done(&mut w, n, false), (true, None));
    // Faux : changé, abîmé, ou prêté. Le grand livre ne fait alors que redire ce qu'il aurait déjà fait sous cette clé.
    let bent = |change: &dyn Fn(&mut VoiceName)| {
        let mut c = card.clone();
        change(&mut c);
        show(&c)
    };
    let cut = |to: &str| [&show(&card)[..3], &[Value::Text(to.into())]].concat();
    let proof = hex(&card.proof);
    for (n, args) in [
        (3, show(&card)),
        (1, show(&card)),
        (2, bent(&|c| c.who = "c:p3".into())),
        (2, bent(&|c| c.at_ms += 1)),
        (2, bent(&|c| c.channel = Party)),
        (2, bent(&|c| c.proof[15] ^= 1)),
        (2, cut(&proof[..30])),
        (2, cut(&proof[..31])),
        (2, cut(&format!("{proof}00"))),
        (2, cut("")),
        (2, cut("é".repeat(16).as_str())),
        (2, show(&card)[..3].to_vec()),
        (2, vec![]),
        (2, vec![Value::Text("c:p1".into()), Value::Int(-1), Value::Text("near".into()), Value::Text(proof.clone())]),
    ] {
        let (_, sent, recall) = report(&mut w, n, args.clone());
        assert_eq!((&sent, recall), (&args, true));
    }
}

#[test]
fn la_parole_ne_passe_pas_par_le_grand_livre_et_les_reglages_y_passent_toujours() {
    let mut w = World::open();
    w.connect(1); // pas encore dans le monde
    w.asked.clear();
    for (i, command) in ["voice.talk", "voice.hush"].iter().enumerate() {
        w.up(1, ClientUp::Act { key: format!("1:t{i}"), command: (*command).into(), args: vec![] });
    }
    assert!(w.asked.is_empty() && w.game(1).rest.iter().filter(|m| matches!(m, ClientDown::Done { ok: false, .. })).count() == 2);
    for (i, command) in ["voice.set", "voice.mute", "voice.block", "bank.deposit"].iter().enumerate() {
        w.up(1, ClientUp::Act { key: format!("1:s{i}"), command: (*command).into(), args: vec![] });
    }
    let recalls: Vec<bool> = w.asked.iter().filter_map(|m| if let LedgerDown::Act { recall, .. } = m { Some(*recall) } else { None }).collect();
    assert_eq!(recalls, [false, false, false, true], "couper quelqu'un marche même hors du monde, déposer de l'or non");
}

#[test]
fn l_equipe_coupe_une_voix_par_le_grand_livre() {
    let mut w = World::open();
    w.asked.clear();
    w.run(Event::Quiet { who: "c:p1".into(), hours: 24 });
    assert!(matches!(&w.asked[..], [LedgerDown::Quiet { who, hours: 24 }] if who == "c:p1"));
    w.side.clear();
    w.run(Event::Down { link: w.ledger });
    w.run(Event::Quiet { who: "c:p1".into(), hours: 0 });
    assert!(matches!(&w.side[..], [Action::Signal { who, kind: "voix", .. }] if who == "c:p1"), "une décision perdue doit se voir");
}
