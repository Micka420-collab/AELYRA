//! Le Royaume seul, sans réseau : ce que chacun peut demander, et ce qu'il obtient. Les pannes au hasard sont dans `aelyra-storm`.
#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]
use aelyra_realm::{Action, Birth, Event, Link, Ms, Passport, Realm, clean, rules::Rules};
use aelyra_wire::*;
use std::{collections::BTreeMap, path::PathBuf, sync::Arc};

/// Une heure où aucune ville n'en croise une autre.
const START: Ms = 1_800_002_400_000;

fn data() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../design/data")
}
fn rules() -> Rules {
    Rules::read(&data()).unwrap()
}
fn birth() -> Birth {
    Birth { now: START, opened: START, seed: [7; 32], awaited: vec![], lease: 0, ledger_boot: 0, barred: vec![] }
}

/// Un monde sans panne : les serveurs de zone répondent tout de suite, et le grand livre note ce qu'il reçoit.
struct World {
    realm: Realm,
    now: Ms,
    links: Link,
    heard: BTreeMap<Link, Vec<Arc<[u8]>>>,
    zones: BTreeMap<Link, String>,
    /// Personne tenue par une zone -> (lien de la zone, époque, scène).
    held: BTreeMap<String, (Link, u64, u64)>,
    clients: BTreeMap<Link, String>,
    side: Vec<Action>,
    /// Une zone qui ne répond plus aux ordres, pour les essais qui regardent entre deux étapes.
    mute: bool,
}
impl World {
    fn new(rules: Rules, birth: Birth) -> Self {
        let now = birth.now;
        let realm = Realm::new(Arc::new(rules), birth);
        let mut w =
            Self { realm, now, links: 0, heard: BTreeMap::new(), zones: BTreeMap::new(), held: BTreeMap::new(), clients: BTreeMap::new(), side: vec![], mute: false };
        w.event(Event::Tick);
        w
    }
    /// Un monde ouvert : un serveur de zone à douze places et le grand livre.
    fn open() -> (Self, Link, Link) {
        let mut w = Self::new(rules(), birth());
        let zone = w.zone("z1", 12);
        let ledger = w.ledger(START);
        (w, zone, ledger)
    }

    fn event(&mut self, event: Event) {
        let mut todo = vec![event];
        while let Some(event) = todo.pop() {
            let mut out = vec![];
            self.realm.handle(self.now, event, &mut out);
            assert_eq!(self.realm.audit(), Vec::<String>::new());
            for action in out {
                match action {
                    Action::Send { to, bytes, .. } => {
                        for link in to {
                            if let Some(id) = self.zones.get(&link).cloned()
                                && !self.mute
                            {
                                todo.extend(self.zone_answers(link, &id, ZoneDown::decode(&bytes).unwrap()).into_iter().map(|msg| Event::FromZone { link, msg }));
                            }
                            self.heard.entry(link).or_default().push(bytes.clone());
                        }
                    }
                    Action::Close { link } => {
                        self.clients.remove(&link);
                        self.zones.remove(&link);
                    }
                    other => self.side.push(other),
                }
            }
        }
    }
    fn zone_answers(&mut self, link: Link, _: &str, msg: ZoneDown) -> Vec<ZoneUp> {
        match msg {
            ZoneDown::Open { scene, .. } => vec![ZoneUp::Opened { scene }],
            ZoneDown::Close { scene } => vec![ZoneUp::Closed { scene }],
            ZoneDown::Expect { who, epoch, scene, .. } => {
                self.held.insert(who.clone(), (link, epoch, scene));
                vec![ZoneUp::Arrived { who: who.clone(), epoch }, ZoneUp::Ready { who, epoch }] // lus du dernier au premier
            }
            ZoneDown::Release { who, epoch, .. } => {
                self.held.remove(&who);
                vec![ZoneUp::Gone { who, epoch, exit: Exit::Asked, state: vec![1] }]
            }
            _ => vec![],
        }
    }
    fn link(&mut self) -> Link {
        self.links += 1;
        self.links
    }
    fn zone(&mut self, id: &str, slots: u8) -> Link {
        let link = self.link();
        self.zones.insert(link, id.into());
        self.event(Event::Zone { link, id: id.into() });
        let here = ZoneUp::Here { contract: CONTRACT, boot: self.now, address: "127.0.0.1".into(), port: 7001, slots, regions: vec![], scenes: vec![], people: vec![] };
        self.event(Event::FromZone { link, msg: here });
        link
    }
    fn ledger(&mut self, boot: Ms) -> Link {
        let link = self.link();
        self.event(Event::Ledger { link });
        self.event(Event::FromLedger { link, msg: LedgerUp::Here { contract: CONTRACT, boot } });
        link
    }
    fn client(&mut self, n: u32) -> Link {
        self.client_as(n, &format!("compte {n}"))
    }
    fn client_as(&mut self, n: u32, account: &str) -> Link {
        let link = self.link();
        let passport = Passport { account: account.into(), who: format!("c:p{n}"), name: format!("Joueur {n}") };
        self.clients.insert(link, passport.who.clone());
        self.event(Event::Client { link, passport });
        link
    }
    fn up(&mut self, link: Link, msg: ClientUp) {
        self.event(Event::FromClient { link, msg });
    }
    /// Une personne dans le monde, à la région de départ.
    fn enter(&mut self, n: u32) -> Link {
        let link = self.client(n);
        self.up(link, ClientUp::Enter);
        assert!(self.hear::<ClientDown>(link).iter().any(|m| matches!(m, ClientDown::Placed { .. })), "c:p{n} n'est pas entré");
        link
    }
    /// Ce que ce lien a reçu depuis la dernière fois.
    fn hear<T: Wire>(&mut self, link: Link) -> Vec<T> {
        self.heard.remove(&link).unwrap_or_default().iter().map(|b| T::decode(b).unwrap()).collect()
    }
    /// Le temps passe ; chacun donne signe de vie.
    fn wait(&mut self, ms: Ms) {
        let end = self.now + ms;
        while self.now < end {
            self.now = (self.now + 5000).min(end);
            for link in self.zones.keys().copied().collect::<Vec<_>>() {
                self.event(Event::FromZone { link, msg: ZoneUp::Beat { n: 0, tick_p95_us: 0, players: 0 } });
            }
            for link in self.clients.keys().copied().collect::<Vec<_>>() {
                self.up(link, ClientUp::Ping { t: 0 });
            }
            self.event(Event::Tick);
        }
    }
    /// Une porte prise dans la zone qui tient cette personne. Rend le refus, s'il y en a un.
    fn door(&mut self, who: &str, door: &str) -> Option<String> {
        let (link, epoch, _) = self.held[who];
        self.hear::<ZoneDown>(link);
        self.event(Event::FromZone { link, msg: ZoneUp::Door { who: who.into(), epoch, door: door.into() } });
        self.hear::<ZoneDown>(link).into_iter().find_map(|m| if let ZoneDown::Refused { why, .. } = m { Some(why) } else { None })
    }
    fn region(&self, who: &str) -> String {
        let scene = self.realm.person(who).and_then(|p| p.seat.here()).and_then(|s| self.realm.scenes().find(|x| x.id == s));
        scene.map(|s| self.realm.rules.regions[s.region].id.clone()).unwrap_or_default()
    }
    fn did(&mut self, ledger: Link, n: u64) {
        self.event(Event::FromLedger { link: ledger, msg: LedgerUp::Did { n, ok: true, result: Value::Null, why: String::new() } });
    }
}
fn act(key: &str, command: &str) -> ClientUp {
    ClientUp::Act { key: key.into(), command: command.into(), args: vec![] }
}
fn say(channel: Channel, to: &str, text: &str) -> ClientUp {
    ClientUp::Say { channel, to: to.into(), text: text.into() }
}
fn party(act: PartyAct, who: &str) -> ClientUp {
    ClientUp::Party { act, who: who.into() }
}
/// Les phrases entendues, dans l'ordre.
fn phrases(all: Vec<ClientDown>) -> Vec<String> {
    all.into_iter().filter_map(|m| if let ClientDown::Heard { text, .. } = m { Some(text) } else { None }).collect()
}
fn refusals(all: Vec<ClientDown>) -> Vec<String> {
    all.into_iter().filter_map(|m| if let ClientDown::Refused { why, .. } = m { Some(why) } else { None }).collect()
}

// -- portes et horaires -------------------------------------------------------------------

#[test]
fn une_porte_ne_s_ouvre_que_d_ici_et_a_l_heure() {
    let (mut w, _, _) = World::open();
    w.enter(1);
    for (door, why) in [
        ("lift_cindre", "Cette porte n’est pas ici."),
        ("nulle_part", "Cette porte n’existe pas."),
        ("hand:cindre", "Cette ville ne marche pas."),
        ("hand:atlantide", "Cette ville n’existe pas."),
        ("exit", "Il n’y a rien à quitter ici."),
        ("run", "Tu ne participes à aucun donjon."),
        ("layer", "Cette porte n’existe pas."),
    ] {
        assert_eq!(w.door("c:p1", door).as_deref(), Some(why), "{door}");
    }
    assert_eq!(w.region("c:p1"), "orea");
    assert_eq!(w.door("c:p1", "jetty"), None);
    assert_eq!(w.region("c:p1"), "furrow");
    assert_eq!(w.door("c:p1", "lift_ostrelle"), None);
    // La main n'est tendue que pendant le croisement, et seulement entre les deux villes qui se croisent.
    let (a, b) = (w.realm.rules.region("ostrelle").unwrap(), w.realm.rules.region("cindre").unwrap());
    let walker = |r: usize| w.realm.rules.regions[r].walker.unwrap();
    let m = w.realm.rules.meeting(walker(a), walker(b), w.now).unwrap();
    assert!(m.open > w.now);
    assert_eq!(w.door("c:p1", "hand:cindre").as_deref(), Some("La main n’est pas tendue vers Cindre en ce moment."));
    w.wait(m.open - w.now - 1);
    assert!(w.door("c:p1", "hand:cindre").is_some(), "une milliseconde trop tôt");
    w.wait(1);
    let others = ["vesperine", "aumelin"].into_iter().filter(|c| w.door("c:p1", &format!("hand:{c}")).is_none()).count();
    assert_eq!(others, 0, "une autre ville s'est ouverte en même temps");
    assert_eq!(w.door("c:p1", "hand:cindre"), None);
    assert_eq!(w.region("c:p1"), "cindre");
    w.wait(m.close - w.now + 1);
    assert!(w.door("c:p1", "hand:ostrelle").is_some(), "une milliseconde trop tard");
}

#[test]
fn les_croisements_sont_ceux_de_la_carte() {
    let r = rules();
    // La carte calcule ses horaires en Python, à partir de la même table. Les deux doivent tomber d'accord à la seconde.
    let script = "
import json
from tools.world.ronde import Ronde
r = Ronde.load()
ids = {w.city: w.id for w in r.walkers}
print(json.dumps([[ids[m.a], ids[m.b], round(m.start * 1000), round(m.end * 1000)] for m in r.meetings(1800000000, 1800086400)]))
";
    let out = std::process::Command::new("python3").args(["-c", script]).current_dir(data().join("../..")).output().expect("python3 est nécessaire");
    assert!(out.status.success(), "{}", String::from_utf8_lossy(&out.stderr));
    let rows: Vec<serde_json::Value> = serde_json::from_slice(&out.stdout).unwrap();
    assert!(rows.len() >= 20, "{} croisements en un jour", rows.len());
    let walker = |j: &serde_json::Value| r.walkers.iter().position(|w| w.id == j.as_str().unwrap()).unwrap();
    for row in &rows {
        let (a, b, start, end) = (walker(&row[0]), walker(&row[1]), row[2].as_u64().unwrap(), row[3].as_u64().unwrap());
        for (x, y) in [(a, b), (b, a)] {
            let m = r.meeting(x, y, (start + end) / 2).unwrap();
            assert_eq!((m.open, m.close), (start, end), "{row}");
            assert!(r.meeting(x, y, end + 1).unwrap().open > end);
        }
    }
    // Deux villes d'une même piste ne se croisent jamais.
    let same = r.walkers.iter().enumerate().flat_map(|(i, a)| r.walkers.iter().enumerate().filter(move |(j, b)| i != *j && a.inner == b.inner).map(move |(j, _)| (i, j)));
    assert!(same.clone().count() > 0 && same.into_iter().all(|(i, j)| r.meeting(i, j, START).is_none()));
}

#[test]
fn on_ne_monte_pas_en_ville_en_sortant_d_une_zone_de_combat() {
    let (mut w, zone, ledger) = World::open();
    w.enter(1);
    let danger =
        w.realm.rules.pvp_zones.iter().find(|z| w.realm.rules.zone_region[*z] == w.realm.rules.region("orea").unwrap()).cloned().expect("une zone de combat à Oréa");
    let mut n = 0;
    let mut go = |w: &mut World, to: &str| {
        n += 1;
        let (_, epoch, _) = w.held["c:p1"];
        w.hear::<LedgerDown>(ledger);
        w.event(Event::FromZone {
            link: zone,
            msg: ZoneUp::Fact { n, id: format!("0:f:z1:1:{n}"), who: "c:p1".into(), epoch, kind: "zone".into(), args: vec![Value::Text(to.into())] },
        });
        let asked = w.hear::<LedgerDown>(ledger).into_iter().find_map(|m| if let LedgerDown::Fact { n, .. } = m { Some(n) } else { None });
        if let Some(n) = asked {
            w.did(ledger, n);
        }
        asked.is_some()
    };
    assert!(!go(&mut w, "cindre"), "une zone d'une autre région n'est pas un lieu possible");
    assert!(go(&mut w, &danger));
    assert!(w.door("c:p1", "boat_cindre").unwrap().starts_with("Tu sors d’une zone de combat"));
    assert!(go(&mut w, "orea_quay"));
    assert!(w.door("c:p1", "boat_cindre").unwrap().starts_with("Tu sors d’une zone de combat"));
    w.wait(w.realm.rules.pvp_lock);
    assert_eq!(w.door("c:p1", "boat_cindre"), None);
}

// -- époques -------------------------------------------------------------------------------

#[test]
fn une_epoque_revolue_ne_vaut_plus_rien() {
    let (mut w, zone, ledger) = World::open();
    let me = w.enter(1);
    let (_, old, scene) = w.held["c:p1"];
    assert_eq!(w.door("c:p1", "jetty"), None);
    let (_, new, _) = w.held["c:p1"];
    assert!(new > old);
    w.hear::<LedgerDown>(ledger);
    let who = || "c:p1".to_owned();
    let before = format!("{:?}", w.realm.person("c:p1"));
    // Un serveur figé puis réveillé répète ce qu'il croyait vrai. Rien n'en reste, et on lui dit de lâcher ce corps.
    let fact = ZoneUp::Fact { n: 1, id: "0:f:z1:1:1".into(), who: who(), epoch: old, kind: "slain".into(), args: vec![] };
    for msg in [
        ZoneUp::Ready { who: who(), epoch: old },
        ZoneUp::Arrived { who: who(), epoch: old },
        ZoneUp::Door { who: who(), epoch: old, door: "jetty".into() },
        ZoneUp::Stays { who: who(), epoch: old, why: "Tu te bats encore.".into() },
        ZoneUp::Keep { who: who(), epoch: old, state: vec![9; 9] },
        ZoneUp::Gone { who: who(), epoch: old, exit: Exit::Lost, state: vec![9; 9] },
        fact,
    ] {
        w.event(Event::FromZone { link: zone, msg });
        assert_eq!(format!("{:?}", w.realm.person("c:p1")), before);
    }
    assert!(!w.hear::<LedgerDown>(ledger).iter().any(|m| matches!(m, LedgerDown::Fact { .. })));
    // Un autre serveur ne parle pas non plus pour quelqu'un qu'il ne tient pas, même à la bonne époque.
    let z2 = w.zone("z2", 4);
    w.hear::<ZoneDown>(z2);
    for msg in [
        ZoneUp::Fact { n: 5, id: "0:f:z2:1:1".into(), who: who(), epoch: new, kind: "slain".into(), args: vec![] },
        ZoneUp::Gone { who: who(), epoch: new, exit: Exit::Quit, state: vec![9; 9] },
        ZoneUp::Closed { scene },
    ] {
        w.event(Event::FromZone { link: z2, msg });
    }
    let said = w.hear::<ZoneDown>(z2);
    assert!(said.iter().any(|m| matches!(m, ZoneDown::Noted { n: 5, ok: false, .. })) && said.iter().any(|m| matches!(m, ZoneDown::Drop { .. })));
    assert_eq!(w.region("c:p1"), "furrow");
    assert!(!w.hear::<ClientDown>(me).iter().any(|m| matches!(m, ClientDown::Wait { why: Delay::Outside, .. })));
}

#[test]
fn chaque_place_a_son_ticket_et_un_personnage_reste_a_son_compte() {
    let (mut w, zone, _) = World::open();
    let mut seen = std::collections::BTreeSet::new();
    let me = w.client(1);
    w.up(me, ClientUp::Enter);
    for door in ["jetty", "lift_cindre", "boat_cindre", "jetty"] {
        w.door("c:p1", door);
    }
    let seats: Vec<_> =
        w.hear::<ClientDown>(me).into_iter().filter_map(|m| if let ClientDown::Seat { ticket, key, .. } = m { Some((ticket, key)) } else { None }).collect();
    assert_eq!(seats.len(), 5);
    assert!(seats.iter().all(|(t, k)| seen.insert(t.to_vec()) && seen.insert(k.to_vec())), "un ticket ou une clé a servi deux fois");
    // Le même personnage présenté par un autre compte : refusé, signalé, et la personne en place ne sent rien.
    let thief = w.client_as(1, "autre compte");
    assert!(matches!(w.hear::<ClientDown>(thief)[..], [ClientDown::Closed { why: End::Passport, .. }]));
    assert!(matches!(w.side.last(), Some(Action::Signal { kind: "passeport", .. })));
    w.hear::<ZoneDown>(zone);
    w.up(me, ClientUp::Ping { t: 3 });
    assert!(matches!(w.hear::<ClientDown>(me)[..], [ClientDown::Pong { t: 3, .. }]));
    assert!(w.hear::<ZoneDown>(zone).is_empty());
}

// -- débits ----------------------------------------------------------------------------------

#[test]
fn le_debit_de_chacun_est_borne_et_le_voisin_ne_sent_rien() {
    let (mut w, _, ledger) = World::open();
    let (me, other) = (w.enter(1), w.enter(2));
    let limits = w.realm.rules.limits.clone();
    // Une demande au grand livre refusée pour son débit n'est jamais dite « refusée » : elle a pu être faite avant.
    w.hear::<LedgerDown>(ledger);
    for i in 0..limits.act.burst as u32 + 5 {
        w.up(me, act(&format!("1:a{i}"), "bank.deposit"));
        for m in w.hear::<LedgerDown>(ledger) {
            if let LedgerDown::Act { n, .. } = m {
                w.did(ledger, n);
            }
        }
    }
    let said = w.hear::<ClientDown>(me);
    let (done, again) =
        (said.iter().filter(|m| matches!(m, ClientDown::Done { ok: true, .. })).count(), said.iter().filter(|m| matches!(m, ClientDown::Again { .. })).count());
    assert_eq!((done, again, said.len()), (limits.act.burst as usize, 5, limits.act.burst as usize + 5));
    for i in 0..limits.say.burst as u32 + 2 {
        w.up(me, say(Channel::Zone, "", &format!("phrase {i}")));
    }
    let said = w.hear::<ClientDown>(me);
    assert_eq!(refusals(said), ["Doucement : réessaie dans 2 s."; 2]);
    assert_eq!(phrases(w.hear(other)).len(), limits.say.burst as usize);
    // Les seaux se remplissent avec le temps, chacun à son rythme.
    w.wait(2000);
    w.hear::<ClientDown>(me);
    w.up(me, say(Channel::Zone, "", "me revoilà"));
    assert_eq!(phrases(w.hear(me)), ["me revoilà"]);
    // Insister coupe la connexion, et le dit. L'autre personne continue.
    for _ in 0..200 {
        w.up(me, ClientUp::Ask { n: 1, view: "me".into(), args: vec![] });
    }
    assert!(matches!(w.hear::<ClientDown>(me).last(), Some(ClientDown::Closed { why: End::Flood, .. })));
    assert!(matches!(w.side.last(), Some(Action::Signal { kind: "débit", .. })));
    w.up(other, ClientUp::Ping { t: 1 });
    assert!(w.hear::<ClientDown>(other).iter().any(|m| matches!(m, ClientDown::Pong { .. })));
}

// -- grand livre -------------------------------------------------------------------------------

#[test]
fn seul_le_grand_livre_dit_qu_une_demande_est_faite_ou_refusee() {
    let (mut w, zone, ledger) = World::open();
    let me = w.enter(1);
    w.hear::<LedgerDown>(ledger);
    let only = |all: Vec<ClientDown>| {
        assert_eq!(all.len(), 1, "{all:?}");
        all.into_iter().next().unwrap()
    };
    // Ce qui n'a jamais pu être fait est refusé pour de bon, sans déranger le grand livre.
    for (key, command) in
        [("", "bank.deposit"), ("1", "bank.deposit"), ("1:a b", "bank.deposit"), ("x:1", "bank.deposit"), ("1:1", "dungeon.enter"), ("1:2", "tide.haul")]
    {
        w.up(me, act(key, command));
        assert!(matches!(only(w.hear(me)), ClientDown::Done { ok: false, .. }), "{key} {command}");
    }
    assert!(w.hear::<LedgerDown>(ledger).is_empty());
    // Sans réponse à temps : « renvoie », puis la vraie réponse, trop tardive, ne dit plus rien.
    w.up(me, act("1:x", "bank.deposit"));
    let LedgerDown::Act { n, recall: false, .. } = w.hear::<LedgerDown>(ledger).remove(0) else { panic!() };
    w.now += w.realm.rules.times.ledger;
    w.event(Event::Tick);
    assert!(matches!(only(w.hear(me)), ClientDown::Again { key, .. } if key == "1:x"));
    w.did(ledger, n);
    assert!(w.hear::<ClientDown>(me).is_empty());
    // Hors du monde, la demande part comme un simple rappel : le grand livre redit, il ne fait rien de neuf.
    let out = w.client(9);
    w.hear::<ClientDown>(out);
    w.hear::<LedgerDown>(ledger);
    w.up(out, act("1:y", "bank.deposit"));
    assert!(matches!(w.hear::<LedgerDown>(ledger)[..], [LedgerDown::Act { recall: true, .. }]));
    // Trop de demandes en attente : la suivante attend aussi.
    w.wait(10_000);
    w.hear::<ClientDown>(me);
    w.hear::<LedgerDown>(ledger);
    for i in 0..=w.realm.rules.in_flight {
        w.up(me, act(&format!("1:f{i}"), "bank.deposit"));
    }
    assert_eq!(w.hear::<LedgerDown>(ledger).len(), w.realm.rules.in_flight as usize);
    assert!(matches!(only(w.hear(me)), ClientDown::Again { .. }));
    // Le grand livre meurt : chaque demande en cours reçoit « renvoie », et chaque fait « plus tard ».
    let (_, epoch, _) = w.held["c:p1"];
    w.event(Event::FromZone { link: zone, msg: ZoneUp::Fact { n: 77, id: "1:f:z1:1:1".into(), who: "c:p1".into(), epoch, kind: "slain".into(), args: vec![] } });
    w.hear::<ZoneDown>(zone);
    w.event(Event::Down { link: ledger });
    assert_eq!(w.hear::<ClientDown>(me).iter().filter(|m| matches!(m, ClientDown::Again { .. })).count(), w.realm.rules.in_flight as usize);
    assert!(matches!(w.hear::<ZoneDown>(zone)[..], [ZoneDown::Later { n: 77 }]));
}

#[test]
fn un_seul_grand_livre_et_jamais_un_plus_ancien() {
    let (mut w, zone, first) = World::open();
    let away = |w: &mut World, link| w.hear::<LedgerDown>(link).iter().any(|m| matches!(m, LedgerDown::Away { .. }));
    let old = w.ledger(START - 1);
    assert!(away(&mut w, old) && !away(&mut w, first));
    let new = w.ledger(START + 1);
    assert!(away(&mut w, first) && !away(&mut w, new));
    assert!(w.hear::<ZoneDown>(zone).iter().any(|m| matches!(m, ZoneDown::World { topic, value: Value::Int(b) } if topic == "ledger" && *b == START as i64 + 1)));
    // Même quand le bon est coupé, l'ancien ne reprend pas la banque. Le Royaume suivant s'en souvient aussi.
    w.event(Event::Down { link: new });
    let back = w.ledger(START);
    assert!(away(&mut w, back) && !w.realm.has_ledger());
    let mut w = World::new(rules(), Birth { ledger_boot: START + 1, ..birth() });
    let back = w.ledger(START);
    assert!(away(&mut w, back) && !w.realm.has_ledger());
    // Une horloge trop en avance ferait renvoyer tous les suivants.
    let future = w.ledger(START + 3_600_000);
    assert!(away(&mut w, future) && !w.realm.has_ledger());
    let same = w.ledger(START + 1);
    assert!(!away(&mut w, same) && w.realm.has_ledger());
}

// -- réveil ----------------------------------------------------------------------------------------

#[test]
fn rien_ne_bouge_avant_le_reveil() {
    let lease = 90_000;
    let mut w = World::new(rules(), Birth { awaited: vec!["z1".into(), "z2".into()], lease, ..birth() });
    let ledger = w.ledger(START);
    let me = w.client(1);
    w.up(me, ClientUp::Enter);
    assert!(w.hear::<ClientDown>(me).iter().any(|m| matches!(m, ClientDown::Wait { why: Delay::Waking, .. })));
    w.up(me, act("1:a", "bank.deposit"));
    assert!(matches!(w.hear::<ClientDown>(me)[..], [ClientDown::Again { .. }]));
    // Un serveur sur deux a parlé : l'autre tient peut-être cette personne. Son bail, plus long hier qu'aujourd'hui, compte encore.
    let z1 = w.zone("z1", 12);
    w.wait(lease);
    assert!(!w.realm.awake());
    assert!(!w.hear::<ZoneDown>(z1).iter().any(|m| matches!(m, ZoneDown::Expect { .. } | ZoneDown::Open { .. })));
    assert!(w.hear::<LedgerDown>(ledger).iter().all(|m| !matches!(m, LedgerDown::Act { .. } | LedgerDown::Place { .. })));
    w.wait(w.realm.rules.times.lease_margin);
    assert!(w.realm.awake());
    assert_eq!(w.region("c:p1"), "orea");
}

// -- couches et donjons --------------------------------------------------------------------------------

fn run(id: &str, members: &[&str]) -> LedgerUp {
    LedgerUp::Run { run: id.into(), dungeon: "dg_underways".into(), members: members.iter().map(|m| m.to_string()).collect(), fresh: true }
}

#[test]
fn un_donjon_passe_avant_les_places_de_reserve() {
    // Six régions gardent une couche en permanence. Avec huit places, une seule est libre pour un donjon après la réserve d'Oréa.
    let mut few = rules();
    let orea = few.region("orea").unwrap();
    (few.regions[orea].soft, few.regions[orea].hard) = (2, 4);
    let mut w = World::new(few, birth());
    let (_, ledger) = (w.zone("z1", 8), w.ledger(START));
    let team: Vec<Link> = (1..=2).map(|n| w.enter(n)).collect();
    w.wait(20_000);
    let layers = |w: &World, region: &str| w.realm.scenes().filter(|s| w.realm.rules.regions[s.region].id == region).count();
    assert_eq!((layers(&w, "orea"), layers(&w, "dungeon"), w.realm.scenes().count()), (2, 0, 7), "Oréa pleine jusqu'à son confort ouvre une couche de plus");
    let from = |w: &mut World, msg| w.event(Event::FromLedger { link: ledger, msg });
    from(&mut w, run("r1", &["c:p1"]));
    assert_eq!((w.region("c:p1"), w.region("c:p2")), ("dungeon".into(), "orea".into()));
    // Plus rien de libre : la couche de réserve d'Oréa, vide, cède sa place, et personne n'a rien eu à redemander.
    w.enter(3);
    w.wait(10_000);
    assert_eq!((layers(&w, "orea"), w.realm.scenes().count()), (2, 8));
    from(&mut w, run("r2", &["c:p2"]));
    assert_eq!((w.region("c:p2"), layers(&w, "orea"), layers(&w, "dungeon")), ("dungeon".into(), 1, 2));
    // Cette fois tout est vraiment pris : la personne est prévenue, puis conduite dès qu'une salle se libère.
    let third = w.clients.iter().find(|(_, who)| *who == "c:p3").map(|(l, _)| *l).unwrap();
    w.hear::<ClientDown>(third);
    from(&mut w, run("r3", &["c:p3"]));
    assert!(w.hear::<ClientDown>(third).iter().any(|m| matches!(m, ClientDown::Notice { text, .. } if text.starts_with("Toutes les salles sont prises"))));
    assert_eq!((w.region("c:p3"), w.realm.expecting()), ("orea".into(), 1));
    from(&mut w, LedgerUp::Over { run: "r1".into() });
    assert_eq!(w.door("c:p1", "exit"), None);
    w.wait(w.realm.rules.scaling.empty_instance + 10_000);
    assert_eq!((w.region("c:p1"), w.region("c:p3"), w.realm.expecting()), ("orea".into(), "dungeon".into(), 0));
    assert_eq!(team.len(), 2);
}

#[test]
fn une_salle_n_accueille_que_son_groupe() {
    let (mut w, _, ledger) = World::open();
    let (a, b) = (w.enter(1), w.enter(2));
    w.up(a, party(PartyAct::Invite, "c:p2"));
    w.up(b, party(PartyAct::Accept, "c:p1"));
    w.event(Event::FromLedger { link: ledger, msg: run("r1", &["c:p1"]) });
    assert_eq!((w.region("c:p1"), w.region("c:p2")), ("dungeon".into(), "orea".into()));
    // Même en groupe, celle qui n'est pas de l'expédition n'entre ni par la porte, ni en rejoignant.
    assert_eq!(w.door("c:p2", "run").as_deref(), Some("Tu ne participes à aucun donjon."));
    w.hear::<ClientDown>(b);
    w.up(b, ClientUp::Join);
    assert_eq!(refusals(w.hear(b)), ["Ton groupe est ailleurs : Donjon."]);
    // Une nouvelle liste du grand livre l'accepte.
    w.event(Event::FromLedger {
        link: ledger,
        msg: LedgerUp::Run { run: "r1".into(), dungeon: "dg_underways".into(), members: vec!["c:p1".into(), "c:p2".into()], fresh: false },
    });
    assert_eq!(w.door("c:p2", "run"), None);
    assert_eq!(w.region("c:p2"), "dungeon");
}

// -- discussion et groupes ----------------------------------------------------------------------------------

#[test]
fn les_blocages_valent_dans_les_deux_sens_et_ne_se_devinent_pas() {
    let (mut w, zone, ledger) = World::open();
    let links: Vec<Link> = (1..=4).map(|n| w.enter(n)).collect();
    let (a, b, c) = (links[0], links[1], links[2]);
    w.event(Event::FromLedger {
        link: ledger,
        msg: LedgerUp::Shut { who: "c:p2".into(), muted: vec!["compte 3".into()], blocked: vec!["compte 1".into()], voice: false, foes: false, silent_ms: 0 },
    });
    for n in 1..=3 {
        w.event(Event::FromLedger { link: ledger, msg: LedgerUp::Ties { who: format!("c:p{n}"), guild: "g:1".into(), party_open_ms: 0, guild_open_ms: 0 } });
    }
    links.iter().for_each(|l| drop(w.hear::<ClientDown>(*l)));
    // c:p2 a bloqué c:p1 et mis c:p3 en sourdine. Le blocage vaut aussi dans l'autre sens, la sourdine non.
    for channel in [Channel::Zone, Channel::Guild, Channel::Trade] {
        for (link, text, heard) in [(a, "de a", [true, false, true]), (b, "de b", [false, true, true]), (c, "de c", [true, false, true])] {
            w.up(link, say(channel, "", text));
            let got = [a, b, c].map(|l| phrases(w.hear(l)) == [text]);
            assert_eq!(got, heard, "{channel:?} {text}");
        }
    }
    // De près, seule la zone sait qui entend ; elle ne peut nommer que des gens de la même scène.
    w.door("c:p4", "jetty");
    w.hear::<ZoneDown>(zone);
    links.iter().for_each(|l| drop(w.hear::<ClientDown>(*l)));
    w.up(a, say(Channel::Near, "", "tout bas"));
    let Some(ZoneDown::Listen { n, .. }) = w.hear::<ZoneDown>(zone).into_iter().find(|m| matches!(m, ZoneDown::Listen { .. })) else { panic!() };
    w.event(Event::FromZone { link: zone, msg: ZoneUp::Ears { n, who: vec!["c:p2".into(), "c:p3".into(), "c:p4".into(), "c:inconnu".into()] } });
    assert_eq!([0, 1, 2, 3].map(|i| phrases(w.hear(links[i])).len()), [1, 0, 1, 0]);
    // Absente, inconnue, bloquante ou en sourdine : le même refus, au mot près.
    w.event(Event::Down { link: links[3] });
    w.wait(20_000);
    let why = |w: &mut World, from: Link, msg: ClientUp| {
        w.hear::<ClientDown>(from);
        w.up(from, msg);
        refusals(w.hear(from))
    };
    let gone = ["Cette personne n’est pas joignable."];
    for to in ["c:p2", "Joueur 2", "c:p4", "personne"] {
        assert_eq!(why(&mut w, a, say(Channel::Whisper, to, "psst")), gone, "{to}");
        assert_eq!(why(&mut w, a, party(PartyAct::Invite, to)), gone, "{to}");
        w.wait(10_000);
    }
    assert_eq!(why(&mut w, c, say(Channel::Whisper, "c:p2", "psst")), gone);
    assert_eq!(why(&mut w, b, say(Channel::Whisper, "c:p1", "psst")), gone);
    // Un mot à une amie arrive aux deux, et à personne d'autre. Le nom affiché suffit, sans tenir compte des majuscules.
    links.iter().for_each(|l| drop(w.hear::<ClientDown>(*l)));
    w.up(a, say(Channel::Whisper, "joueur 3", "bonjour"));
    assert_eq!([a, b, c].map(|l| phrases(w.hear(l)).len()), [1, 0, 1]);
}

#[test]
fn couper_ou_bloquer_vaut_pour_tous_les_personnages_d_un_compte() {
    let (mut w, _, ledger) = World::open();
    let (a, b, c) = (w.enter(1), w.enter(2), w.client_as(3, "compte 1")); // a et c : deux personnages de la même personne
    w.up(c, ClientUp::Enter);
    let one = || vec!["compte 1".to_string()];
    for (muted, blocked, there, back) in [(vec![], vec![], true, true), (one(), vec![], false, true), (vec![], one(), false, false)] {
        w.event(Event::FromLedger { link: ledger, msg: LedgerUp::Shut { who: "c:p2".into(), muted, blocked, voice: false, foes: false, silent_ms: 0 } });
        for (from, to, name, want) in [(a, b, "c:p2", there), (c, b, "c:p2", there), (b, a, "c:p1", back), (b, c, "c:p3", back)] {
            w.hear::<ClientDown>(to);
            w.up(from, say(Channel::Whisper, name, "psst"));
            w.up(from, say(Channel::Zone, "", "à tous"));
            assert_eq!(phrases(w.hear(to)), if want { vec!["psst", "à tous"] } else { vec![] }, "de {from} à {to}");
            w.wait(5000);
        }
    }
    w.hear::<ClientDown>(c);
    w.up(c, party(PartyAct::Invite, "c:p2"));
    assert_eq!(refusals(w.hear(c)), ["Cette personne n’est pas joignable."]);
}

#[test]
fn un_groupe_se_forme_se_transmet_et_se_defait() {
    let (mut w, _, ledger) = World::open();
    let links: Vec<Link> = (1..=4).map(|n| w.enter(n)).collect();
    let who = |n: usize| format!("c:p{}", n + 1);
    let members = |w: &World, n: usize| w.realm.party_of(&who(n)).map(|p| (p.leader.clone(), p.members.clone()));
    w.up(links[1], party(PartyAct::Accept, "c:p1"));
    assert_eq!(refusals(w.hear(links[1])), ["Cette invitation n’est plus valable."], "personne ne s'invite soi-même");
    w.up(links[0], party(PartyAct::Invite, "c:p2"));
    assert!(w.realm.bonds("c:p1").party == 0, "une invitation sans réponse ne fait pas un groupe");
    w.up(links[1], party(PartyAct::Accept, ""));
    let id = w.realm.bonds("c:p1").party;
    assert!(id != 0 && id == w.realm.bonds("c:p2").party && w.realm.bonds("c:p1").leads && !w.realm.bonds("c:p2").leads);
    assert!(w.hear::<LedgerDown>(ledger).iter().any(|m| matches!(m, LedgerDown::Party { who, party } if who == "c:p2" && *party == id)));
    // Seule la personne qui mène invite et renvoie.
    w.hear::<ClientDown>(links[1]);
    w.up(links[1], party(PartyAct::Invite, "c:p3"));
    w.up(links[1], party(PartyAct::Kick, "c:p1"));
    assert_eq!(refusals(w.hear(links[1])).len(), 2);
    w.up(links[0], party(PartyAct::Invite, "c:p3"));
    w.up(links[0], party(PartyAct::Invite, "c:p4"));
    w.up(links[2], party(PartyAct::Accept, "c:p1"));
    w.up(links[3], party(PartyAct::Decline, "c:p1"));
    assert_eq!(members(&w, 0), Some((who(0), vec![who(0), who(1), who(2)])));
    // Le groupe parle, et lui seul entend.
    links.iter().for_each(|l| drop(w.hear::<ClientDown>(*l)));
    w.up(links[2], say(Channel::Party, "", "on y va"));
    assert_eq!([0, 1, 2, 3].map(|i| phrases(w.hear(links[i])).len()), [1, 1, 1, 0]);
    // La meneuse part : la suivante présente mène. Absente dix minutes, elle est oubliée à son tour.
    w.event(Event::Down { link: links[1] });
    w.up(links[0], party(PartyAct::Leave, ""));
    assert_eq!(members(&w, 1), Some((who(2), vec![who(1), who(2)])));
    assert_eq!(w.realm.bonds("c:p1").party, 0);
    w.wait(w.realm.rules.absent + 5000);
    assert_eq!((members(&w, 1), members(&w, 2)), (None, None));
    // Une invitation s'éteint seule.
    w.up(links[0], party(PartyAct::Invite, "c:p4"));
    w.wait(w.realm.rules.invite + 1);
    w.hear::<ClientDown>(links[3]);
    w.up(links[3], party(PartyAct::Accept, ""));
    assert_eq!(refusals(w.hear(links[3])).len(), 1);
}

#[test]
fn un_signalement_porte_ce_que_le_royaume_a_entendu() {
    let (mut w, _, _) = World::open();
    let (a, b, _) = (w.enter(1), w.enter(2), w.enter(3));
    w.up(b, say(Channel::Zone, "", "bonjour"));
    w.up(b, say(Channel::Whisper, "c:p1", "des mots\u{202e} durs"));
    w.up(a, ClientUp::Report { who: "c:p2".into(), blame: Blame::Insult, text: "il a dit bien pire".into() });
    let Some(Action::Report { by, who, text, heard, .. }) = w.side.last() else { panic!() };
    assert_eq!((by.as_str(), who.as_str(), text.as_str()), ("c:p1", "c:p2", "il a dit bien pire"));
    assert_eq!(heard.iter().map(|(_, t)| t.as_str()).collect::<Vec<_>>(), ["bonjour", "des mots durs"]);
    // Se signaler soi-même, ou quelqu'un qui n'existe pas, ne dit rien de plus que « inconnu ».
    let n = w.side.len();
    for who in ["c:p1", "c:p77"] {
        w.up(a, ClientUp::Report { who: who.into(), blame: Blame::Other, text: String::new() });
    }
    assert_eq!((w.side.len(), refusals(w.hear(a))), (n, vec!["Personne inconnue.".to_owned(); 2]));
}

#[test]
fn un_texte_ne_cache_rien() {
    for (raw, want) in [
        ("  bonjour \t\n à  tous ", "bonjour à tous"),
        ("ad\u{200b}min\u{2060}", "admin"),
        ("\u{202e}neiv\u{202c}", "neiv"),
        ("a\u{0301}\u{0301}\u{0301}\u{0301}\u{0301}", "a\u{0301}\u{0301}"),
        ("\u{3164}\u{2800}", ""),
        ("été 🦀 œuvre", "été 🦀 œuvre"),
        ("a\u{e0041}b\u{feff}", "ab"),
    ] {
        assert_eq!(clean(raw), want, "{raw:?}");
        assert_eq!(clean(&clean(raw)), clean(raw));
    }
}

// -- réglages ---------------------------------------------------------------------------------------------------

#[test]
fn un_reglage_dangereux_empeche_de_demarrer() {
    let read = |name: &str| std::fs::read_to_string(data().join(name)).unwrap();
    let files = [read("network.json"), read("world/ronde.json"), read("zones.json"), read("dungeons.json")];
    let load = |f: &[String; 4]| Rules::load(&f[0], &f[1], &f[2], &f[3]);
    assert!(load(&files).is_ok());
    for (file, from, to, why) in [
        (0, r#""act": {"per_s": 4,"#, r#""act": {"per_s": 0,"#, "ne laisserait rien passer"),
        (0, r#""act": {"per_s": 4,"#, r#""act": {"per_s": -4,"#, "nombre positif"),
        (0, r#""ping": {"per_s": 2, "burst": 10}"#, r#""ping": {"per_s": 2, "burst": 0.5}"#, "ne laisserait rien passer"),
        (0, r#""zone_silence": 15000"#, r#""zone_silence": 2000"#, "deux silences de zone"),
        (0, r#""zone_silence": 15000"#, r#""zone_silence": 40000"#, "deux silences de zone"),
        (0, r#""lease_margin": 5000"#, r#""lease_margin": 0"#, "durées impossibles"),
        (0, r#""every_ms": 5000"#, r#""every_ms": 0"#, "ne peut pas être nul"),
        (0, r#""party": {"max": 8"#, r#""party": {"max": 3"#, "un donjon demande"),
        (0, r#""a": "furrow", "b": "cindre"}"#, r#""a": "furrow", "b": "nulle_part"}"#, "inconnue"),
        (0, r#"{"id": "jetty""#, r#"{"id": "hand:jetty""#, "invalide"),
        (0, r#"{"id": "boat_cindre""#, r#"{"id": "jetty""#, "invalide"),
        (0, r#""kind": "open", "start": true"#, r#""kind": "open""#, "aucune région de départ"),
        (0, r#""zones": ["titan_furrow"]"#, r#""zones": ["titan_furrow", "orea_quay"]"#, "deux régions"),
        (0, r#""zones": ["titan_furrow"]"#, r#""zones": []"#, "dans aucune région"),
        (0, r#""layers": {"soft": 80, "hard": 100"#, r#""layers": {"soft": 80, "hard": 50"#, "places impossibles"),
        (0, r#""titan": "titan_cindre""#, r#""titan": "titan_perdu""#, "ne marche pas"),
    ] {
        let mut f = files.clone();
        assert_eq!(f[file].matches(from).count(), 1, "{from}");
        f[file] = f[file].replace(from, to);
        let said = load(&f).err().unwrap_or_else(|| panic!("« {to} » est accepté"));
        assert!(said.contains(why), "{to} : {said}");
    }
    let mut f = files.clone();
    f[1] = f[1].replacen("\"crossing_min\": 12", "\"crossing_min\": 90", 1);
    assert_ne!(f[1], files[1]);
    assert!(load(&f).is_err_and(|e| e.contains("horaires impossibles")));
}

// -- rejouer ------------------------------------------------------------------------------------------------------

#[test]
fn les_memes_evenements_donnent_les_memes_actions() {
    let play = |seed: u8| {
        let mut w = World::new(rules(), Birth { seed: [seed; 32], ..birth() });
        let (_, ledger) = (w.zone("z1", 12), w.ledger(START));
        let links: Vec<Link> = (1..=6).map(|n| w.client(n)).collect();
        for l in &links {
            w.up(*l, ClientUp::Enter);
            w.up(*l, say(Channel::Zone, "", "bonjour"));
        }
        w.door("c:p1", "jetty");
        w.event(Event::FromLedger { link: ledger, msg: run("r1", &["c:p2", "c:p3"]) });
        w.wait(30_000);
        w.heard
    };
    assert!(play(1) == play(1));
    assert!(play(1) != play(2), "les tickets doivent dépendre du secret tiré au démarrage");
}
