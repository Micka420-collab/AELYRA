//! La voix, du Royaume jusqu'aux oreilles : le vrai Royaume et le vrai relais, sans réseau entre les deux.
//!
//! Chaque essai regarde ce que reçoivent les jeux, les zones et le grand livre. Les pannes au hasard sont dans `aelyra-storm`, et
//! les portées dans `aelyra-voice`.
#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]
mod monde;
use aelyra_realm::{Action, Birth, Event, LONGEST, Link, Ms, Permit};
use aelyra_voice::{Action as Do, Card, Input, Output, Station};
use aelyra_wire::{
    VoiceChannel::{Guild, Near, Party},
    *,
};
use monde::{Host, START, World as Ground, birth, data, fact_id, party, refusals, rules};
use std::{
    collections::{BTreeMap, BTreeSet, HashMap, HashSet, VecDeque},
    ops::{Deref, DerefMut},
};

const HOUR: Ms = 3_600_000;
const ALL: VoiceOpen = VoiceOpen { near: true, party: true, guild: true };
/// Vingt millisecondes d'Opus, en apparence : le relais ne lit que le premier octet.
const VOICE: [u8; 40] = [9 << 3; 40];
const NOBODY: [u32; 0] = [];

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
    foes: bool,
    silent: Ms,
    muted: Vec<u32>,
    blocked: Vec<u32>,
    guild: String,
}

/// Le monde d'essai commun, avec ce qui porte la voix : des relais, et la place que chaque jeu et chaque serveur de zone croit avoir.
struct World {
    ground: Ground,
    todo: VecDeque<Event>,
    games: BTreeMap<Link, Game>,
    /// Par serveur de zone et par naissance : un fil coupé ne fait pas oublier sa place à un processus.
    posts: BTreeMap<(String, u64), Place>,
    airs: BTreeMap<Link, Air>,
    ledger: Link,
    asked: Vec<LedgerDown>,
    moods: BTreeMap<u32, Mood>,
    /// Toutes les clés jamais données. Aucune ne sert deux fois.
    keys: HashSet<[u8; 32]>,
}
impl Deref for World {
    type Target = Ground;
    fn deref(&self) -> &Ground {
        &self.ground
    }
}
impl DerefMut for World {
    fn deref_mut(&mut self) -> &mut Ground {
        &mut self.ground
    }
}
impl World {
    fn new(birth: Birth) -> Self {
        Self {
            ground: Ground::new(rules(), birth),
            todo: VecDeque::new(),
            games: BTreeMap::new(),
            posts: BTreeMap::new(),
            airs: BTreeMap::new(),
            ledger: 0,
            asked: vec![],
            moods: BTreeMap::new(),
            keys: HashSet::new(),
        }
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
    /// Le Royaume meurt d'un coup et repart. Rend les serveurs de zone : ils vivent toujours, avec leurs gens.
    fn reborn(&mut self) -> Vec<Host> {
        let now = self.now + 1000;
        (self.games, self.airs, self.ledger) = (BTreeMap::new(), BTreeMap::new(), 0);
        self.ground.reborn(now)
    }

    // -- liens ----------------------------------------------------------------------------------
    fn zone(&mut self, id: &str) {
        let host = Host::new(id, self.now, 12);
        self.back(host);
    }
    /// Ce serveur de zone se présente, avec tout ce qu'il tient déjà.
    fn back(&mut self, host: Host) {
        self.ground.plug(host);
        self.settle();
    }
    /// Le fil de ce serveur de zone est coupé. Il garde ce qu'il tient.
    fn cut(&mut self, id: &str) -> Host {
        let link = *self.zones.iter().find(|(_, h)| h.id == id).unwrap().0;
        let host = self.ground.unplug(link);
        self.settle();
        host
    }
    fn book(&mut self) {
        self.ledger = if self.book == 0 { self.ground.ledger() } else { self.ground.ledger_back() };
        self.settle();
    }
    fn from_book(&mut self, msg: LedgerUp) {
        self.event(Event::FromLedger { link: self.ledger, msg });
    }
    /// Un relais. `n` distingue les adresses de deux relais.
    fn relay(&mut self, boot: Ms, n: u16) -> Link {
        let link = self.link();
        let card = Card { boot, address: ("voix.dehors".into(), 7100 + n), inner: ("voix.dedans".into(), 7200 + n) };
        let rules = aelyra_voice::rules::Rules::read(&data()).unwrap();
        self.airs.insert(link, Air { station: Station::new(rules, card), port: n, seats: HashMap::new() });
        self.air(link, Input::Up);
        self.event(Event::Voice { link });
        link
    }

    // -- ce qui circule -------------------------------------------------------------------------
    fn event(&mut self, event: Event) {
        self.todo.push_back(event);
        self.settle();
    }
    /// Porte ce qui vient d'être dit jusqu'au relais, et ses réponses jusqu'au Royaume ; puis aux jeux et aux zones.
    fn settle(&mut self) {
        loop {
            for link in self.airs.keys().copied().collect::<Vec<_>>() {
                let raw = self.heard().get(&link).into_iter().flatten().any(|b| b.windows(7).any(|w| w == b"compte "));
                assert!(!raw, "le relais n’a pas à savoir à qui sont les comptes");
                for msg in self.hear::<VoiceDown>(link) {
                    self.air(link, Input::Realm(msg));
                }
                if self.closed.remove(&link) {
                    self.air(link, Input::Down);
                }
            }
            let Some(event) = self.todo.pop_front() else { break };
            self.ground.event(event);
        }
        for (link, id) in self.zones.iter().map(|(link, h)| (*link, (h.id.clone(), h.boot))).collect::<Vec<_>>() {
            for msg in self.hear::<ZoneDown>(link) {
                match msg {
                    ZoneDown::Voice { seat, key, address, port } => {
                        self.keys.insert(key);
                        self.posts.insert(id.clone(), Place { address, port, seat, key });
                    }
                    ZoneDown::Voiceless {} => drop(self.posts.remove(&id)),
                    _ => {}
                }
            }
        }
        for link in self.games.keys().copied().collect::<Vec<_>>() {
            for msg in self.hear::<ClientDown>(link) {
                let game = self.games.get_mut(&link).unwrap();
                match msg {
                    ClientDown::Voice { seat, key, address, port } => {
                        assert!(self.keys.insert(key), "une clé a servi deux fois");
                        game.told.push(Ok(Place { address, port, seat, key }));
                    }
                    ClientDown::Voiceless { why } => game.told.push(Err(why)),
                    other => game.rest.push(other),
                }
            }
            if self.closed.contains(&link) {
                self.games.remove(&link);
            }
        }
        let asked = self.ground.hear::<LedgerDown>(self.ledger);
        self.asked.extend(asked);
    }
    fn air(&mut self, link: Link, input: Input) {
        let now = self.now - START + 77; // sa montre n'est pas la nôtre
        let Some(air) = self.airs.get_mut(&link) else { return };
        let mut out = vec![];
        air.station.handle(now, input, &mut out);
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
            self.alive();
            self.tick();
        }
    }
    fn tick(&mut self) {
        for link in self.airs.keys().copied().collect::<Vec<_>>() {
            self.air(link, Input::Tick);
        }
        self.event(Event::Tick);
    }

    // -- les gens ---------------------------------------------------------------------------------
    fn game(&mut self, n: u32) -> &mut Game {
        self.games.values_mut().find(|g| g.n == n).unwrap()
    }
    fn link_of(&self, n: u32) -> Link {
        *self.games.iter().find(|(_, g)| g.n == n).unwrap().0
    }
    fn up(&mut self, n: u32, msg: ClientUp) {
        self.event(Event::FromClient { link: self.link_of(n), msg });
    }
    /// Son jeu se connecte et choisit ce personnage. Il n'entre dans le monde que si sa zone le prend.
    fn connect(&mut self, n: u32) {
        self.ground.hero(&who(n), &account(n), &format!("Joueur {n}"));
        let link = self.ground.client(n % 100);
        self.games.insert(link, Game { n, ..Game::default() });
        self.up(n, ClientUp::Enter { who: who(n) });
    }
    fn enter(&mut self, n: u32) {
        self.connect(n);
        assert!(self.ties(n).is_some(), "{} n'est pas entré", who(n));
    }
    /// Sa connexion tombe. Son corps reste à sa zone.
    fn drops(&mut self, n: u32) {
        let link = self.link_of(n);
        self.games.remove(&link);
        self.ground.leave(link);
        self.settle();
    }
    /// Elle quitte le monde pour de bon : sa connexion, puis son corps.
    fn quits(&mut self, n: u32) {
        let (zone, epoch, _) = self.held(&who(n));
        self.drops(n);
        self.zones.get_mut(&zone).unwrap().people.remove(&who(n));
        let dossier = Dossier { epoch, rev: 2, state: b"sortie".to_vec() };
        self.event(Event::FromZone { link: zone, msg: ZoneUp::Gone { who: who(n), epoch, exit: Exit::Quit, dossier } });
    }
    /// Ce que sa zone sait de ses liens. Rien si aucune zone ne la tient.
    fn ties(&self, n: u32) -> Option<Bonds> {
        self.zones.values().find_map(|h| h.people.get(&who(n)).filter(|p| p.stage == Stage::Held)).map(|p| p.ties.clone())
    }
    fn permit(&self, n: u32, open: VoiceOpen, left: i64) -> Option<Permit> {
        Some(Permit { account: account(n), open, issued: self.now, until: self.now.saturating_add_signed(left) })
    }
    /// Le jeu de `n` montre ce permis. Rend ce que le Royaume répond.
    fn show(&mut self, n: u32, permit: Option<Permit>) -> Vec<Result<Place, VoiceOff>> {
        let before = self.game(n).told.len();
        self.event(Event::Permit { link: self.link_of(n), permit });
        self.game(n).told[before..].to_vec()
    }
    /// Change ce que le grand livre tient d'une personne. Il le dit tout de suite, et le redira à chacune de ses connexions.
    fn mood(&mut self, n: u32, change: impl FnOnce(&mut Mood)) {
        let mood = self.moods.entry(n).or_default();
        change(mood);
        let (m, who, list) = (mood.clone(), who(n), |l: &[u32]| l.iter().map(|n| account(*n)).collect());
        let ties = LedgerUp::Ties { who: who.clone(), guild: m.guild, party_open_ms: 0, guild_open_ms: 0 };
        let (muted, blocked) = (list(&m.muted), list(&m.blocked));
        let shut = LedgerUp::Shut { who: who.clone(), muted, blocked, voice: m.voice, foes: m.foes, silent_ms: m.silent };
        self.ground.told.insert(who, vec![ties.clone(), shut.clone()]);
        [ties, shut].into_iter().for_each(|msg| self.from_book(msg));
    }
    fn guild(&mut self, people: &[u32], guild: &str) {
        people.iter().for_each(|n| self.mood(*n, |m| m.guild = guild.into()));
    }
    fn party(&mut self, n: u32, act: PartyAct, other: &str) {
        self.up(n, party(act, other));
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
    /// Sa zone la dit passée dans cette partie de la carte, et le grand livre est d'accord.
    fn walks(&mut self, n: u32, to: &str) {
        let (link, epoch, _) = self.held(&who(n));
        let id = fact_id(&self.zones[&link], n.into());
        self.asked.clear();
        self.event(Event::FromZone { link, msg: ZoneUp::Fact { n: n.into(), id, who: who(n), epoch, kind: "zone".into(), args: vec![Value::Text(to.into())] } });
        let asked = self.asked.iter().find_map(|m| if let LedgerDown::Fact { n, .. } = m { Some(*n) } else { None });
        self.from_book(LedgerUp::Did { n: asked.expect("le fait n'est pas allé au grand livre"), ok: true, result: Value::Null, why: String::new() });
    }
    fn door(&mut self, n: u32, door: &str) {
        self.ground.door(&who(n), door);
        self.settle();
    }
    /// La place chez le relais du seul serveur de zone relié, s'il en a une.
    fn post(&self) -> Option<Place> {
        let host = self.zones.values().next().unwrap();
        self.posts.get(&(host.id.clone(), host.boot)).cloned()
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
        for host in self.zones.values().cloned().collect::<Vec<_>>() {
            let Some(place) = self.posts.get(&(host.id.clone(), host.boot)).cloned() else { continue };
            let here = host.people.values().filter(|p| p.stage == Stage::Held && p.ties.voice);
            let rows: Vec<_> = here.map(|p| VoiceSpot { epoch: p.epoch, x: (number(&p.who) % 100) as f32, y: 0.0, z: 0.0 }).collect();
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

// -- avoir une place --------------------------------------------------------------------------

#[test]
fn une_place_demande_un_personnage_un_permis_un_reglage_et_un_relais() {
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
    assert!(w.post().is_none() && !w.ties(1).unwrap().voice);
    let air = w.relay(START, 1);
    let Ok(place) = w.game(1).told.last().unwrap().clone() else { panic!() };
    let post = w.post().unwrap();
    // Le jeu et la zone n'atteignent pas le relais par la même adresse, et n'ont pas la même clé.
    assert_eq!((place.address.as_str(), place.port), ("voix.dehors", 7101));
    assert_eq!((post.address.as_str(), post.port), ("voix.dedans", 7201));
    assert!(place.seat != post.seat && place.key != post.key && w.airs[&air].seats == HashMap::from([(place.seat, place.key), (post.seat, post.key)]));
    assert!(w.ties(1).unwrap().voice, "sa zone doit maintenant dire où elle est");
    // Elle coupe tout : sa place disparaît partout, et sa zone n'a plus rien à dire.
    w.mood(1, |m| m.voice = false);
    assert_eq!(w.game(1).told.last(), Some(&Err(VoiceOff::Off)));
    assert!(!w.airs[&air].seats.contains_key(&place.seat) && !w.ties(1).unwrap().voice);
    // La voix est celle d'un personnage : sur l'écran d'accueil, il n'y en a pas encore.
    let link = w.ground.client(2);
    w.games.insert(link, Game { n: 2, ..Game::default() });
    assert_eq!(w.show(2, w.permit(2, ALL, HOUR as i64)), []);
    assert_eq!(refusals(std::mem::take(&mut w.game(2).rest)), ["Choisis d’abord un personnage."]);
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
    // Remontrer le même permis donne une place neuve : l'ancienne ne marche plus.
    let permit = w.permit(1, ALL, HOUR as i64);
    let second = w.show(1, permit.clone()).remove(0).unwrap();
    let third = w.show(1, permit).remove(0).unwrap();
    assert!(first.key != second.key && second.key != third.key);
    assert_eq!((w.say_as(1, Near, Some(second)), w.say(1, Near)), (vec![], vec![2]));
    // Partie, sa place se ferme tout de suite. Revenue, elle doit remontrer son permis.
    let gone = w.game(2).place().unwrap();
    w.drops(2);
    assert!(w.airs.values().all(|a| !a.seats.contains_key(&gone.seat)));
    assert_eq!((w.say(1, Near), w.realm.voices()), (vec![], 1));
    w.enter(2);
    assert!(w.game(2).told.is_empty() && w.realm.voices() == 1);
    assert!(matches!(w.show(2, w.permit(2, ALL, HOUR as i64))[..], [Ok(_)]));
    assert_eq!(w.say(1, Near), [2]);
}

/// Un permis vit moins longtemps qu'une soirée de jeu. Le renouveler ne doit couper personne au milieu d'une phrase.
#[test]
fn un_permis_renouvele_garde_la_place_et_suit_ses_canaux() {
    let mut w = World::open();
    w.voiced(&[1, 2]);
    w.guild(&[1, 2], "g:1");
    let first = w.show(1, w.permit(1, ALL, 60_000)).remove(0).unwrap();
    w.wait(45_000);
    assert_eq!(w.show(1, w.permit(1, ALL, HOUR as i64)), [], "rien à redire : la place tient");
    w.wait(20_000);
    assert_eq!((w.game(1).place(), w.say(1, Near)), (Some(first.clone()), vec![2]), "passée la fin du premier permis");
    // Un accord réduit prend effet tout de suite, sans changer de place.
    assert_eq!(w.show(1, w.permit(1, VoiceOpen { near: false, party: true, guild: true }, HOUR as i64)), []);
    assert_eq!((w.game(1).place(), w.say(1, Near), w.say(1, Guild)), (Some(first.clone()), vec![], vec![2]));
    // Un accord retiré la ferme, et un permis illisible aussi, même quand un bon la tenait.
    for bad in [w.permit(1, VoiceOpen { near: false, party: false, guild: false }, HOUR as i64), None] {
        w.wait(1000);
        assert_eq!(w.show(1, bad), [Err(VoiceOff::Closed)]);
        assert_eq!((w.realm.voices(), w.say_as(1, Guild, Some(first.clone()))), (1, vec![]));
        w.wait(1000);
        assert!(matches!(w.show(1, w.permit(1, ALL, HOUR as i64))[..], [Ok(_)]));
    }
    assert_eq!(w.say(1, Near), [2]);
}

/// L'accord d'un parent se retire. Le portail signe alors un permis plus étroit, mais l'ancien reste signé, et valable des heures :
/// un jeu modifié qui l'a gardé ne doit plus rien en tirer.
#[test]
fn un_permis_remplace_ne_revient_pas() {
    let mut w = World::open();
    w.voiced(&[1, 2]);
    for n in [1, 2] {
        w.guild(&[n], "g:1");
    }
    let wide = w.permit(1, ALL, 10 * HOUR as i64);
    assert!(matches!(w.show(1, wide.clone())[..], [Ok(_)]));
    w.wait(60_000);
    let narrow = w.permit(1, VoiceOpen { near: false, party: true, guild: true }, HOUR as i64);
    assert_eq!(w.show(1, narrow.clone()), []);
    assert_eq!((w.say(1, Near), w.say(1, Guild)), (vec![], vec![2]));
    let closed = [Err(VoiceOff::Closed)];
    assert_eq!(w.show(1, wide.clone()), closed);
    // Ni une autre connexion, ni un autre personnage du même compte ne lui rend sa valeur.
    w.drops(1);
    w.enter(1);
    assert_eq!(w.show(1, wide.clone()), closed);
    w.quits(1);
    w.enter(101);
    w.mood(101, |m| (m.voice, m.guild) = (true, "g:1".into()));
    assert_eq!(w.show(101, wide), closed);
    // Le dernier permis se remontre autant qu'on veut, et n'ouvre que ce qu'il dit.
    w.wait(30_000);
    assert!((0..2).all(|_| matches!(w.show(101, narrow.clone())[..], [Ok(_)])));
    assert_eq!((w.say(101, Near), w.say(101, Guild)), (vec![], vec![2]));
    // Un permis plus récent redonne tout, et personne d'autre n'a rien senti.
    w.wait(30_000);
    assert_eq!(w.show(101, w.permit(101, ALL, HOUR as i64)), []);
    assert_eq!((w.say(101, Near), w.say(2, Near)), (vec![2], vec![101]));
}

/// Le Royaume ne retient pas chaque permis à jamais : passé la plus longue vie d'un permis, l'heure du dernier ne sert plus à rien.
/// L'oublier trop tôt rendrait sa valeur à un vieux permis.
#[test]
fn l_heure_du_dernier_permis_est_retenue_aussi_longtemps_qu_un_permis_peut_valoir() {
    let mut w = World::open();
    w.voiced(&[1, 2]);
    let start = w.now;
    let permit = |n: u32, issued: Ms| Some(Permit { account: account(n), open: ALL, issued, until: issued + LONGEST });
    assert_eq!(w.show(1, permit(1, start + 1)), []);
    // D'autres comptes en montrent ensuite, jusqu'au dernier instant où le vieux permis de 1 vaut encore.
    w.now = start + LONGEST - 1;
    w.show(2, permit(2, w.now));
    assert_eq!(w.show(1, permit(1, start)), [Err(VoiceOff::Closed)]);
}

#[test]
fn un_jeu_qui_redemande_sans_cesse_est_freine() {
    let mut w = World::open();
    w.voiced(&[1, 2]);
    let burst = w.realm.rules.limits.voice.burst as usize;
    let permit = w.permit(1, ALL, HOUR as i64);
    let given = (0..burst + 20).filter(|_| w.show(1, permit.clone()).last().is_some_and(Result::is_ok)).count();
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
    let heard = |w: &mut World| {
        w.wait(1000); // le relais n'accepte que cinq phrases par seconde
        [Near, Party, Guild].map(|c| w.say(1, c) == [2])
    };
    assert_eq!(heard(&mut w), [true; 3]);
    for (n, open) in [(1, [false, true, false]), (2, [true, true, false])] {
        // Le canal qui manque à l'une manque aux deux, qu'elle parle ou qu'elle écoute.
        let permit = w.permit(n, VoiceOpen { near: open[0], party: open[1], guild: open[2] }, HOUR as i64);
        assert!(w.show(n, permit).iter().all(Result::is_ok));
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
    // Hors du monde, tant qu'aucune zone ne l'a prise, le groupe s'entend déjà.
    w.deaf = vec![("z1", "expect")];
    w.connect(4);
    w.mood(4, |m| m.voice = true);
    assert!(w.ties(4).is_none() && matches!(w.show(4, w.permit(4, ALL, HOUR as i64))[..], [Ok(_)]));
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
fn couper_et_bloquer_valent_sur_tous_les_canaux_et_pour_tous_les_personnages() {
    let mut w = World::open();
    w.voiced(&[1, 2, 3]);
    for all in [[1, 2, 3], [1, 102, 103]] {
        let [one, two, three] = all;
        if two == 102 {
            // Les deux autres reviennent avec leur second personnage, pendant que 1 les a toujours coupé et bloqué.
            w.party(1, PartyAct::Leave, "");
            [2, 3].into_iter().for_each(|n| w.quits(n));
            w.voiced(&[two, three]);
        }
        w.guild(&all, "g:1");
        for n in [two, three] {
            w.party(one, PartyAct::Invite, &who(n));
            w.party(n, PartyAct::Accept, "c:p1");
        }
        // Quand 1 bloque 3, aucun des deux ne peut entrer dans le groupe de l'autre : c'est 2 qui l'invite.
        w.party(one, PartyAct::Lead, &who(two));
        w.party(two, PartyAct::Invite, &who(three));
        w.party(three, PartyAct::Accept, &who(two));
        // 1 coupe 2 : il ne l'entend plus, mais 2 l'entend encore et n'en sait rien. 1 bloque 3 : le silence vaut des deux côtés.
        let marked = [vec![two], vec![three], vec![two]];
        if two == 102 {
            assert_eq!(all.map(|n| w.say(n, Near)), marked, "changer de personnage n'y change rien");
        }
        for channel in [Near, Party, Guild] {
            w.mood(one, |m| (m.muted, m.blocked) = (vec![], vec![]));
            assert_eq!(all.map(|n| w.say(n, channel)), [vec![two, three], vec![one, three], vec![one, two]], "{channel:?}");
            w.mood(one, |m| (m.muted, m.blocked) = (vec![2], vec![3]));
            assert_eq!(all.map(|n| w.say(n, channel)), marked, "{channel:?}");
        }
    }
    // La coupure d'une heure ne vaut que pour la proximité : des inconnus ne font pas taire quelqu'un dans son propre groupe.
    w.mood(1, |m| (m.muted, m.blocked) = (vec![], vec![]));
    let end = w.now + HOUR;
    w.mood(102, |m| m.silent = end);
    assert_eq!([Near, Party, Guild].map(|c| w.say(102, c)), [vec![], vec![1, 103], vec![1, 103]]);
    w.wait(end - w.now);
    assert_eq!(w.say(102, Near), [1, 103], "l'heure est finie, sans que personne n'ait rien eu à faire");
}

// -- pannes -----------------------------------------------------------------------------------------

#[test]
fn des_adversaires_ne_s_entendent_que_si_les_deux_l_acceptent() {
    let mut w = World::open();
    w.voiced(&[1, 2]);
    assert_eq!((w.say(1, Near), w.say(2, Near)), (vec![2], vec![1]), "ici, personne n'est l'adversaire de personne");
    let rules = w.realm.rules.clone();
    let fight = rules.pvp_zones.iter().find(|z| rules.zone_region[*z] == rules.region("orea").unwrap()).expect("une zone de combat à Oréa");
    for n in [1, 2] {
        w.walks(n, fight);
    }
    for (one, two) in [(false, false), (true, false), (false, true), (true, true), (false, true)] {
        w.mood(1, |m| m.foes = one);
        w.mood(2, |m| m.foes = two);
        let want = if one && two { (vec![2], vec![1]) } else { (vec![], vec![]) };
        assert_eq!((w.say(1, Near), w.say(2, Near)), want, "{one} {two}");
    }
}

#[test]
fn un_relais_perdu_rend_toutes_les_places_et_le_suivant_en_donne_d_autres() {
    let mut w = World::open();
    w.voiced(&[1, 2]);
    let old = [1, 2].map(|n| w.game(n).place().unwrap());
    let first = *w.airs.keys().next().unwrap();
    w.airs.remove(&first);
    w.event(Event::Down { link: first });
    assert_eq!([1, 2].map(|n| w.game(n).told.last().unwrap().clone()), [Err(VoiceOff::Away), Err(VoiceOff::Away)]);
    assert!(w.post().is_none() && !w.realm.has_relay() && w.realm.voices() == 0);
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
    w.event(Event::Voice { link });
    w.hear::<VoiceDown>(link);
    let here = VoiceUp::Here { contract: CONTRACT ^ 1, boot: START, address: "voix.dehors".into(), port: 7101, inner: "voix.dedans".into(), inner_port: 7201 };
    w.event(Event::FromVoice { link, msg: here });
    assert!(matches!(w.hear::<VoiceDown>(link)[..], [VoiceDown::Away { .. }]));
    assert!(w.closed.contains(&link) && !w.realm.has_relay() && w.realm.voices() == 0);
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
    let mut w = World::new(Birth { awaited: vec![("z1".into(), START), ("z2".into(), START)], lease, ..birth() });
    w.book();
    w.relay(START, 1);
    w.connect(1);
    w.mood(1, |m| m.voice = true);
    assert_eq!(w.show(1, w.permit(1, ALL, HOUR as i64)), [Err(VoiceOff::Away)], "un serveur encore muet tient peut-être cette personne");
    w.zone("z1");
    w.wait(lease);
    assert!(!w.realm.awake() && w.realm.voices() == 0 && w.post().is_none());
    w.wait(w.realm.rules.times.lease_margin);
    assert!(w.realm.awake() && w.game(1).place().is_some() && w.post().is_some());
}

/// Le Royaume est mort d'un coup. Les serveurs de zone reviennent avec leurs gens avant que personne ne se reconnecte : il ne sait
/// d'eux qu'un compte sans nom. Il doit déjà les compter sous le bon nombre, sinon un blocage viserait quelqu'un d'autre.
#[test]
fn un_blocage_vaut_des_le_premier_mot_apres_un_redemarrage_du_royaume() {
    let mut w = World::open();
    w.voiced(&[1, 2, 3]);
    w.mood(1, |m| (m.muted, m.blocked) = (vec![2], vec![3]));
    let marked = [vec![2], vec![3], vec![2]];
    assert_eq!([1, 2, 3].map(|n| w.say(n, Near)), marked);
    let (veil, hosts) = (w.realm.number_of("compte 1"), w.reborn());
    w.relay(START, 1);
    w.book();
    hosts.into_iter().for_each(|host| w.back(host));
    for n in [1, 2, 3] {
        let p = w.realm.person(&who(n)).unwrap();
        assert_eq!((p.account.as_str(), p.client, p.number), ("", None, w.realm.number_of(&account(n))), "{}", p.who);
    }
    assert_ne!(w.realm.number_of("compte 1"), veil, "une vie du Royaume ne reconnaît pas les nombres d'une autre");
    for n in [3, 2, 1] {
        w.enter(n);
        assert!(matches!(w.show(n, w.permit(n, ALL, HOUR as i64))[..], [Ok(_)]));
    }
    assert_eq!([1, 2, 3].map(|n| w.say(n, Near)), marked);
}

#[test]
fn un_serveur_de_zone_coupe_garde_sa_place_et_un_mort_la_perd() {
    let mut w = World::open();
    w.voiced(&[1, 2]);
    let first = w.post().unwrap();
    let host = w.cut("z1");
    w.wait(2000);
    w.back(host);
    assert_eq!((w.post().as_ref(), w.say(1, Near)), (Some(&first), vec![2]), "le fil est revenu : la même place, sans rien perdre");
    // Un nouveau processus sous le même nom repart de zéro : il lui faut une autre clé.
    let dead = w.cut("z1");
    w.now += 10;
    let heir = Host::new("z1", w.now, 12).after(dead.boot);
    w.back(heir);
    assert!(w.post().unwrap().key != first.key && w.airs.values().all(|a| !a.seats.contains_key(&first.seat)));
    // Le relais meurt pendant une autre coupure : à son retour, la zone apprend que sa place ne vaut plus rien.
    let host = w.cut("z1");
    let link = *w.airs.keys().next().unwrap();
    w.airs.remove(&link);
    w.event(Event::Down { link });
    assert!(w.posts.contains_key(&(host.id.clone(), host.boot)));
    w.back(host);
    assert!(w.post().is_none());
}

/// Son jeu a perdu son serveur de zone et redemande sa place. Son corps y est resté, mais tant que la zone ne l'a pas rendu à
/// quelqu'un, personne ne parle ni n'écoute depuis là.
#[test]
fn qui_attend_de_retrouver_son_corps_n_est_nulle_part() {
    let mut w = World::open();
    w.voiced(&[1, 2]);
    w.party(1, PartyAct::Invite, "c:p2");
    w.party(2, PartyAct::Accept, "c:p1");
    assert_eq!((w.say(1, Near), w.say(2, Near)), (vec![2], vec![1]));
    w.deaf = vec![("z1", "expect")];
    w.up(1, ClientUp::Enter { who: who(1) });
    assert_eq!((w.say(1, Near), w.say(2, Near)), (vec![], vec![]));
    assert_eq!((w.say(1, Party), w.say(2, Party)), (vec![2], vec![1]), "son groupe l'entend partout");
    let host = w.cut("z1");
    w.deaf.clear();
    w.back(host);
    assert_eq!((w.say(1, Near), w.say(2, Near)), (vec![2], vec![1]), "la zone l'a rattaché");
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
    let hosts = w.reborn();
    w.book();
    // 1 a quitté sa guilde. Le grand livre le dit dès son retour ; sa zone, revenue après, croit encore l'inverse.
    w.guild(&[1], "");
    w.connect(1);
    hosts.into_iter().for_each(|host| w.back(host));
    let guilds = [1, 2].map(|n| (w.realm.bonds(&who(n)).guild, w.ties(n).unwrap().guild));
    assert_eq!(guilds, [(String::new(), String::new()), ("g:1".into(), "g:1".into())], "pour 2, personne n'a parlé : la zone fait foi");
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
    // Vrai : le grand livre apprend qui, quand et par quel canal. La signature ne lui sert à rien.
    let (n, args, recall) = report(&mut w, 2, show(&card));
    assert_eq!((args, recall), (show(&card)[..3].to_vec(), false));
    w.game(2).rest = vec![];
    w.from_book(LedgerUp::Did { n, ok: true, result: Value::Null, why: String::new() });
    assert!(w.game(2).rest.iter().any(|m| matches!(m, ClientDown::Done { ok: true, result: Value::Null, .. })));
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

/// Le grand livre redit un signalement à chaque nouveau lien, au cas où le fil aurait cassé juste avant. L'équipe le lit une fois.
#[test]
fn l_equipe_recoit_chaque_signalement_une_fois() {
    let mut w = World::open();
    w.voiced(&[1, 2, 3]);
    let at = w.now;
    let blame = |by: u32, who: u32, at_ms: u64| LedgerUp::Blame { by: format!("c:p{by}"), who: format!("c:p{who}"), at_ms, channel: Party };
    let read = |w: &mut World, said: Vec<LedgerUp>| -> Vec<(String, String, u64)> {
        w.ground.side = vec![];
        said.into_iter().for_each(|m| w.from_book(m));
        let team = w.side.iter().filter_map(|a| match a {
            Action::Report { by, who, blame: Blame::Voice, text, heard } if text.is_empty() && heard.len() == 1 && heard[0].1 == "party" => {
                Some((by.clone(), who.clone(), heard[0].0))
            }
            _ => None,
        });
        team.collect()
    };
    let row = |by: u32, who: u32, at: u64| (format!("c:p{by}"), format!("c:p{who}"), at);
    assert_eq!(read(&mut w, vec![blame(2, 1, at), blame(2, 1, at)]), [row(2, 1, at)]);
    assert_eq!(
        read(&mut w, vec![blame(3, 1, at), blame(2, 3, at), blame(2, 1, at + 1)]),
        [row(3, 1, at), row(2, 3, at), row(2, 1, at + 1)],
        "une autre personne, ou une autre fois"
    );
    // Le fil casse. Le même livre revient et redit tout ; puis un autre, né après lui, fait de même.
    w.book();
    assert_eq!(read(&mut w, vec![blame(2, 1, at), blame(3, 1, at), blame(2, 3, at)]), []);
    w.now += 25 * 3_600_000;
    w.event(Event::Tick);
    w.book();
    let late = w.now;
    assert_eq!(read(&mut w, vec![blame(1, 2, late), blame(2, 1, at)]), [row(1, 2, late)], "un jour plus tard, le livre pouvait encore le redire");
}

#[test]
fn la_parole_ne_passe_pas_par_le_grand_livre_et_les_reglages_y_passent_toujours() {
    let mut w = World::open();
    w.deaf = vec![("z1", "expect")];
    w.connect(1); // un personnage choisi, mais aucune zone ne l'a encore pris
    (w.asked, w.game(1).rest) = (vec![], vec![]);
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

/// Une personne de l'équipe écoute ce qu'on lui raconte, et décide. Le grand livre tient sa décision ; ici, elle doit s'entendre.
#[test]
fn l_equipe_coupe_une_voix_par_le_grand_livre() {
    let mut w = World::open();
    w.voiced(&[1, 2]);
    (w.asked, w.ground.side) = (vec![], vec![]);
    let args = vec![Value::Text("c:p1".into()), Value::Int(24)];
    w.event(Event::Order { ask: 7, command: "voice.decide".into(), args: args.clone() });
    let n = match &w.asked[..] {
        [LedgerDown::Order { n, command, args: sent }] if command == "voice.decide" && *sent == args => *n,
        other => panic!("{other:?}"),
    };
    assert_eq!(w.say(1, Near), [2], "rien n'est décidé tant que le grand livre ne l'a pas écrit");
    w.from_book(LedgerUp::Did { n, ok: true, result: Value::Null, why: String::new() });
    let end = w.now + 24 * HOUR;
    w.mood(1, |m| m.silent = end);
    assert!(w.side.iter().any(|a| matches!(a, Action::Ordered { ask: 7, ok: true, .. })));
    assert_eq!((w.say(1, Near), w.say(2, Near)), (vec![], vec![1]));
}
