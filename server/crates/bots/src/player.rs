//! Un joueur simulé : le vrai lien du jeu avec le Royaume (`native/net/client_link`), une connexion de jeu à son serveur de zone,
//! et quelqu'un qui s'en sert.
use crate::{
    World,
    play::*,
    road::{Load, Road, Weather},
};
use aelyra_link::{Event, Link};
use aelyra_realmd::{clock, dial::Dial, keys};
use aelyra_wire::*;
use aws_lc_rs::hmac;
use serde::Deserialize;
use std::{
    collections::{HashMap, VecDeque},
    time::Duration,
};
use tokio::{
    net::UdpSocket,
    task::JoinHandle,
    time::{Instant, MissedTickBehavior, interval, sleep, sleep_until},
};

const PLAY: &[u8] = b"aelyra/1 partie.";
const REACH: f32 = 1.8;

#[derive(Clone, Copy, Debug, PartialEq, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Role {
    /// Se bat, puis va vendre et acheter en ville, puis repart.
    Adventurer,
    /// Reste en ville : pages, marché, banque, discussion.
    Citizen,
    /// Passe d'une région à l'autre sans arrêt.
    Traveler,
    /// Tous au même endroit, en train de se battre : la foule la plus dense possible.
    Crowd,
    /// Attend dans une ville que la main tendue s'ouvre, puis traverse aussitôt.
    Crossing,
    /// Client malveillant ou cassé : envoie bien au-delà des débits permis, et revient quand on le ferme.
    Noisy,
}

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let z = (self.0 ^ (self.0 >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        let z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        z ^ (z >> 31)
    }
    fn unit(&mut self) -> f64 {
        (self.next() >> 11) as f64 / (1u64 << 53) as f64
    }
    fn below(&mut self, n: usize) -> usize {
        (self.next() % n.max(1) as u64) as usize
    }
    fn span(&mut self, low: f64, high: f64) -> f64 {
        low + (high - low) * self.unit()
    }
}
fn secs(s: f64) -> Duration {
    Duration::from_secs_f64(s.max(0.0))
}

/// La place tenue sur un serveur de zone.
struct Place {
    sock: UdpSocket,
    /// Ce qui part au prochain tour de boucle.
    out: Vec<Vec<u8>>,
    hello: Vec<u8>,
    born: Instant,
    again: Instant,
    inside: Option<Inside>,
    state: Option<State>,
    seen_at: Option<Instant>,
    moves: VecDeque<(u32, Instant)>,
    seq: u32,
    n: u32,
}
struct Inside {
    token: u64,
    region: String,
    doors: Vec<Door>,
}
struct State {
    x: f32,
    y: f32,
    hp: u8,
    seen: Vec<Seen>,
}
impl Place {
    async fn open(address: &str, port: u16, ticket: [u8; 16], key: &[u8; 32]) -> Result<Self, String> {
        let sock = UdpSocket::bind("0.0.0.0:0").await.map_err(|e| e.to_string())?;
        sock.connect((address, port)).await.map_err(|e| e.to_string())?;
        sock.writable().await.map_err(|e| e.to_string())?;
        let nonce = keys::random::<16>()?;
        let tag = hmac::sign(&hmac::Key::new(hmac::HMAC_SHA256, key), &[PLAY, &ticket, &nonce].concat());
        let mut mac = [0; 32];
        mac.copy_from_slice(tag.as_ref());
        let hello = PlayUp::Enter { ticket, nonce, mac }.encode().map_err(|e| e.to_string())?;
        let now = Instant::now();
        Ok(Self {
            sock,
            out: vec![hello.clone()],
            hello,
            born: now,
            again: now + Duration::from_millis(250),
            inside: None,
            state: None,
            seen_at: None,
            moves: VecDeque::new(),
            seq: 0,
            n: 0,
        })
    }
    fn up(&mut self, m: &PlayUp) {
        self.out.extend(m.encode());
    }
    fn step(&mut self, dx: f32, dy: f32) {
        let Some(token) = self.inside.as_ref().map(|i| i.token) else { return };
        self.seq += 1;
        self.moves.push_back((self.seq, Instant::now()));
        self.moves.truncate(200);
        self.up(&PlayUp::Move { token, seq: self.seq, dx, dy, sprint: false });
    }
    fn ask(&mut self, verb: &str, args: Vec<Value>) {
        let Some(token) = self.inside.as_ref().map(|i| i.token) else { return };
        self.n += 1;
        self.up(&PlayUp::Ask { token, n: self.n, verb: verb.into(), args });
    }
}

/// Un pseudo par joueur, que personne ne confondra avec un autre : aucune de ces syllabes ne ressemble à une autre.
fn name(n: usize) -> String {
    const SOUNDS: [&str; 16] = ["ba", "ce", "du", "fo", "ga", "he", "ju", "ko", "me", "na", "pe", "ru", "sa", "to", "va", "ze"];
    let n = n.wrapping_mul(40_503) % 65_536;
    let text: String = (0..4).map(|i| SOUNDS[(n >> (4 * i)) & 15]).collect();
    text[..1].to_uppercase() + &text[1..]
}

pub struct Player {
    n: usize,
    role: Role,
    city: String,
    rng: Rng,
    link: Link,
    dial: Option<Dial>,
    dialing: Option<JoinHandle<Result<Dial, String>>>,
    dialed: Instant,
    road: Road,
    /// Le client malveillant n'attend pas ce que son lien lui dit d'attendre : il le jette et en prend un autre.
    reborn: Option<Instant>,
    /// Ce que le client malveillant envoie sans passer par son lien.
    raw: Vec<ClientUp>,

    /// Son personnage, une fois trouvé dans la liste du compte ou créé.
    who: Option<String>,
    list: Option<u32>,
    birth: Option<String>,
    births: usize,
    pick: Option<Instant>,

    /// En route pour la ville, ou déjà là-bas ; sinon, au combat.
    trading: bool,
    change: Instant,
    spot: (f32, f32),
    place: Option<Place>,
    seat: u64,
    /// Porte demandée, et depuis quand : le passage se mesure jusqu'à l'arrivée de l'autre côté.
    leaving: Option<Instant>,
    asked_seat: Option<Instant>,
    next_door: Instant,
    next_cast: Instant,
    next_wish: Instant,
    next_say: Instant,
    acts: HashMap<String, Instant>,
    /// Ce que le Royaume a répondu, tel quel : deux réponses différentes à une même demande seraient une promesse rompue.
    done: HashMap<String, (bool, String)>,
    asks: HashMap<u32, Instant>,
    gold: i64,
    items: Vec<String>,
    offers: Vec<(String, i64)>,
}

/// Ce qui réveille un joueur.
enum Got<B> {
    Said(Option<B>),
    Dialed(Result<Box<Dial>, String>),
    Game(usize),
    Late,
    Beat,
    Cut,
    Over,
}

impl Player {
    pub fn new(n: usize, seed: u64, role: Role, city: &str, weather: Weather) -> Self {
        let mut rng = Rng(seed.wrapping_mul(0x1_0000_0001).wrapping_add(n as u64));
        let now = Instant::now();
        let cities = ["ostrelle", "cindre", "vesperine", "aumelin"];
        let city = if city.is_empty() { cities[rng.below(4)] } else { city };
        Self {
            n,
            role,
            city: city.into(),
            link: fresh(&mut rng),
            dial: None,
            dialing: None,
            dialed: now,
            road: Road::new(weather, now),
            reborn: None,
            raw: vec![],
            who: None,
            list: None,
            birth: None,
            births: 0,
            pick: None,
            trading: matches!(role, Role::Citizen | Role::Crossing),
            change: now + secs(rng.span(30.0, 90.0)),
            spot: (0.0, 0.0),
            place: None,
            seat: 0,
            leaving: None,
            asked_seat: None,
            next_door: now,
            next_cast: now,
            next_wish: now + secs(rng.span(0.0, 4.0)),
            next_say: now + secs(rng.span(2.0, 20.0)),
            acts: HashMap::new(),
            done: HashMap::new(),
            asks: HashMap::new(),
            gold: 0,
            items: vec![],
            offers: vec![],
            rng,
        }
    }
    fn account(&self) -> String {
        format!("banc{}", self.n)
    }

    pub async fn live(&mut self, w: &World) {
        let mut beat = interval(Duration::from_millis(50));
        beat.set_missed_tick_behavior(MissedTickBehavior::Delay);
        let (mut buf, mut cut) = ([0; 2048], self.next_cut(w));
        self.link.open(ms(w));
        loop {
            self.serve(w).await;
            let late = self.road.due().unwrap_or(w.end);
            let got = {
                let (dial, dialing, place) = (&mut self.dial, &mut self.dialing, &self.place);
                let said = async {
                    match dial {
                        Some(d) => d.hear_bytes().await,
                        None => std::future::pending().await,
                    }
                };
                let opened = async {
                    match dialing {
                        Some(d) => d.await.unwrap_or_else(|e| Err(e.to_string())),
                        None => std::future::pending().await,
                    }
                };
                let game = async {
                    match place {
                        Some(p) => p.sock.recv(&mut buf).await.unwrap_or(0),
                        None => std::future::pending().await,
                    }
                };
                tokio::select! {
                    m = said => Got::Said(m),
                    d = opened => Got::Dialed(d.map(Box::new)),
                    n = game => Got::Game(n),
                    _ = sleep_until(late) => Got::Late,
                    _ = beat.tick() => Got::Beat,
                    _ = sleep_until(cut) => Got::Cut,
                    _ = sleep_until(w.end) => Got::Over,
                }
            };
            match got {
                Got::Said(Some(bytes)) if w.set.weather.fair() => self.said(w, &bytes),
                Got::Said(Some(bytes)) => self.post(Load::Said(bytes.into())),
                Got::Said(None) => {
                    for load in self.road.clear(true, Instant::now()) {
                        if let Load::Said(bytes) = load {
                            self.said(w, &bytes); // dit avant de raccrocher
                        }
                    }
                    self.hung_up(w);
                }
                Got::Dialed(Ok(d)) => {
                    (self.dial, self.dialing) = (Some(*d), None);
                    self.link.connected(ms(w));
                }
                Got::Dialed(Err(why)) => {
                    w.tally.count(format!("connexion ratée : {why}"));
                    self.hung_up(w);
                }
                Got::Game(0) => {}
                Got::Game(n) if w.set.weather.fair() => self.zone(w, &buf[..n]),
                Got::Game(n) => self.post(Load::Game(buf[..n].to_vec())),
                Got::Late => {
                    while let Some(load) = self.road.arrived(Instant::now()) {
                        self.arrive(w, load).await;
                    }
                }
                Got::Beat => {
                    self.link.tick(ms(w));
                    self.beat(w);
                }
                Got::Cut => {
                    w.tally.count("coupures nettes");
                    self.lose_place(w);
                    self.hung_up(w);
                    cut = self.next_cut(w);
                }
                Got::Over => {
                    self.link.close(ms(w));
                    self.serve(w).await;
                    return;
                }
            }
        }
    }
    fn said(&mut self, w: &World, bytes: &[u8]) {
        self.witness(w, bytes);
        self.link.receive(ms(w), bytes);
    }
    fn post(&mut self, load: Load) {
        let luck = [self.rng.unit(), self.rng.unit()];
        self.road.send(Instant::now(), load, luck);
    }
    /// Ce qui arrive au bout d'un chemin long.
    async fn arrive(&mut self, w: &World, load: Load) {
        match load {
            Load::Said(bytes) => self.said(w, &bytes),
            Load::Game(bytes) => self.zone(w, &bytes),
            Load::Say(bytes) => {
                if let Some(d) = &mut self.dial {
                    _ = d.send_bytes(bytes).await; // une connexion morte se voit à la lecture
                }
            }
            Load::Play(bytes) => {
                if let Some(p) = &self.place {
                    let _ = p.sock.try_send(&bytes); // un datagramme perdu est perdu, comme en vrai
                }
            }
        }
    }
    fn next_cut(&mut self, w: &World) -> Instant {
        match w.set.cut_per_min {
            r if r > 0.0 => Instant::now() + secs(-self.rng.unit().max(1e-9).ln() * 60.0 / r),
            _ => w.end + secs(3600.0),
        }
    }
    fn hung_up(&mut self, w: &World) {
        (self.dial, self.dialing) = (None, None);
        self.road.clear(true, Instant::now());
        self.link.disconnected(ms(w));
    }
    fn lose_place(&mut self, w: &World) {
        if self.place.take().is_some() {
            self.road.clear(false, Instant::now());
            self.link.game_down(ms(w), self.seat);
        }
    }

    /// Fait ce que le lien demande, jusqu'à ce qu'il n'ait plus rien à dire : envoyer, apprendre, raccrocher, rappeler.
    async fn serve(&mut self, w: &World) {
        loop {
            let mut quiet = true;
            let mut out: Vec<Vec<u8>> = std::iter::from_fn(|| self.link.out()).collect();
            out.extend(std::mem::take(&mut self.raw).iter().filter_map(|m| m.encode().ok()));
            for bytes in out {
                self.leave(w, Load::Say(bytes)).await;
            }
            while let Some(e) = self.link.event() {
                quiet = false;
                self.news(w, e).await;
            }
            if self.link.cut() {
                quiet = false;
                let rest = self.road.clear(true, Instant::now());
                if let Some(mut d) = self.dial.take() {
                    for load in rest {
                        if let Load::Say(bytes) = load {
                            _ = d.send_bytes(bytes).await; // dit avant de raccrocher
                        }
                    }
                    _ = d.ws.close(None).await;
                }
                self.hung_up(w);
            }
            if self.link.dial(ms(w)) {
                quiet = false;
                self.dialed = Instant::now();
                let (to, trust, far) = (w.set.players, w.trust.clone(), w.set.weather.round_trip() * 2);
                self.dialing = Some(tokio::spawn(async move {
                    sleep(far).await; // ouvrir la connexion, puis demander la WebSocket
                    Dial::open(to, trust.as_ref()).await
                }));
            }
            if quiet {
                break;
            }
        }
        for bytes in self.place.as_mut().map(|p| std::mem::take(&mut p.out)).unwrap_or_default() {
            self.leave(w, Load::Play(bytes)).await;
        }
    }
    /// Part tout de suite, ou prend la route.
    async fn leave(&mut self, w: &World, load: Load) {
        if w.set.weather.fair() { self.arrive(w, load).await } else { self.post(load) }
    }

    /// Ce que le Royaume dit vraiment, avant que le lien ne le range.
    fn witness(&mut self, w: &World, bytes: &[u8]) {
        match ClientDown::decode(bytes) {
            Ok(ClientDown::Done { key, ok, why, .. }) => {
                let answer = (ok, why);
                let first = self.done.entry(key.clone()).or_insert_with(|| answer.clone()).clone();
                if first != answer {
                    w.tally.broken(format!("{} : deux réponses pour {key} : {first:?} puis {answer:?}", self.account()));
                }
            }
            Ok(ClientDown::Again { .. }) => w.tally.count("à redemander"),
            Ok(ClientDown::Closed { why, .. }) => w.tally.count(format!("fermé : {}", why.name())),
            Ok(_) => {}
            Err(why) => w.tally.broken(format!("{} : message illisible du Royaume : {why:?}", self.account())),
        }
    }

    // -- ce qu'apprend l'écran ----------------------------------------------------------------
    async fn news(&mut self, w: &World, e: Event) {
        let now = Instant::now();
        match e {
            Event::Passport => {
                let life = 3_600_000;
                match w.issuer.passport(&self.account(), clock::wall() as u64 + life) {
                    Ok(p) => self.link.passport(ms(w), &p, life),
                    Err(why) => w.tally.broken(format!("passeport impossible : {why:?}")),
                }
            }
            Event::Online => {
                w.tally.wait("connexion", self.dialed.elapsed());
                w.tally.count("connexions");
                match self.who {
                    Some(_) => self.asked_seat = Some(now),
                    None => self.pick = Some(now),
                }
            }
            Event::Offline { .. } | Event::Ended { .. } if self.role == Role::Noisy => self.reborn = Some(now + secs(self.rng.span(0.5, 2.0))),
            Event::Offline { .. } => {}
            Event::Ended { end, why } => {
                w.tally.broken(format!("{} : le lien a renoncé : {} : {why}", self.account(), end.name()));
                self.reborn = Some(now + secs(5.0));
            }
            Event::Playing { .. } => w.tally.count("personnages acceptés"),
            Event::Lobby { why } => {
                w.tally.count(format!("retour au choix : {why}"));
                self.pick = Some(now + secs(self.rng.span(1.0, 4.0)));
            }
            Event::Seat { n, address, port, ticket, key, .. } => {
                if let Some(t) = self.asked_seat.take() {
                    w.tally.wait("place", t.elapsed());
                }
                self.seat = n;
                self.road.clear(false, now);
                match Place::open(&address, port, ticket, &key).await {
                    Ok(p) => self.place = Some(p),
                    Err(why) => {
                        w.tally.count(format!("place impossible : {why}"));
                        self.place = None;
                        self.link.game_down(ms(w), n);
                    }
                }
            }
            Event::Wait { why, .. } => w.tally.count(format!("attente : {}", why.name())),
            Event::Done { key, sure, ok, result, why, command } => {
                if self.birth.take_if(|b| *b == key).is_some() {
                    return self.born(w, ok, &result, &why);
                }
                let Some(sent) = self.acts.remove(&key) else {
                    return w.tally.broken(format!("{} : réponse à une demande jamais faite, {key}", self.account()));
                };
                if !sure {
                    return w.tally.count(format!("sans réponse : {command}"));
                }
                w.tally.wait("demande", sent.elapsed());
                w.tally.count(if ok { format!("réussi : {command}") } else { format!("refusé : {command} : {why}") });
            }
            Event::Answer { n, sure, ok, result, .. } => {
                if self.list.take_if(|l| *l == n).is_some() {
                    return self.listed(w, ok, &result);
                }
                if let Some(t) = self.asks.remove(&n).filter(|_| sure) {
                    w.tally.wait("page", t.elapsed());
                }
                if ok {
                    self.learn(&result);
                }
            }
            Event::Heard { who, text, .. } => {
                let said = text.rsplit(' ').next().and_then(|t| t.parse::<u64>().ok());
                if let Some(t) = said.filter(|_| Some(&who) == self.who.as_ref()) {
                    w.tally.wait("parole", Duration::from_micros(micros(w).saturating_sub(t)));
                }
                w.tally.count("phrases entendues");
            }
            Event::Refused { what, why } => w.tally.count(format!("refusé : {what} : {why}")),
            Event::Notice { tone: Tone::Travel, text } => {
                w.tally.count(format!("voyage : {text}"));
                self.leaving = None;
            }
            _ => {}
        }
    }

    /// Personne à jouer : la liste du compte d'abord, puis un nouveau personnage si elle est vide.
    fn choose(&mut self, w: &World) {
        if let Some(who) = self.who.clone() {
            self.asked_seat = Some(Instant::now());
            return self.link.enter(ms(w), &who);
        }
        if self.list.is_none() && self.birth.is_none() {
            self.list = self.link.ask(ms(w), "heroes", &[]);
            self.pick = self.list.is_none().then(|| Instant::now() + secs(1.0));
        }
    }
    fn listed(&mut self, w: &World, ok: bool, page: &Value) {
        let first = |v: &Value| if let Some(Value::List(all)) = v.field("heroes") { all.first().and_then(|h| h.field("id")?.text().map(str::to_owned)) } else { None };
        match first(page) {
            Some(who) => self.found(w, who),
            None if ok => {
                let text = |s: &str| Value::Text(s.into());
                let (school, voie) = (["blade", "axe", "staff", "necromancer", "bow"][self.n % 5], ["kwang", "yin", "voyageur"][self.n / 5 % 3]);
                let args = [text(&name(self.n + 10_000 * self.births)), text(school), text(voie), text("")];
                self.birth = self.link.act(ms(w), "hero.create", &args);
                self.pick = self.birth.is_none().then(|| Instant::now() + secs(1.0));
            }
            None => self.pick = Some(Instant::now() + secs(1.0)),
        }
    }
    fn born(&mut self, w: &World, ok: bool, result: &Value, why: &str) {
        match result.field("hero").and_then(|h| h.field("id")?.text().map(str::to_owned)) {
            Some(who) if ok => {
                w.tally.count("personnages créés");
                self.found(w, who);
            }
            _ => {
                w.tally.count(format!("création refusée : {why}"));
                self.births += 1;
                self.pick = Some(Instant::now() + secs(self.rng.span(2.0, 6.0)));
            }
        }
    }
    fn found(&mut self, w: &World, who: String) {
        w.people.lock().unwrap_or_else(|e| e.into_inner()).push(who.clone());
        self.who = Some(who);
        self.choose(w);
    }

    /// Retient d'une page ce qui servira à la prochaine envie.
    fn learn(&mut self, v: &Value) {
        let whole = |v: &Value, key| v.field(key).and_then(Value::int).unwrap_or(0);
        if let Some(Value::Map(items)) = v.field("items") {
            self.gold = whole(v, "gold");
            self.items = items.iter().map(|(k, _)| k.clone()).collect();
        }
        if let Some(Value::List(rows)) = v.field("rows") {
            self.offers = rows.iter().filter_map(|r| Some((r.field("id")?.text()?.to_owned(), whole(r, "price")))).collect();
        }
    }

    // -- ce que dit le serveur de zone --------------------------------------------------------
    fn zone(&mut self, w: &World, bytes: &[u8]) {
        w.tally.heard(bytes.len());
        let (Some(p), Ok(m)) = (&mut self.place, PlayDown::decode(bytes)) else { return };
        match m {
            PlayDown::Inside { token, region, doors, .. } => {
                if p.inside.as_ref().is_some_and(|i| i.token == token) {
                    return;
                }
                self.link.game_up(ms(w), self.seat);
                w.tally.wait("entrée", p.born.elapsed());
                if let Some(t) = self.leaving.take() {
                    w.tally.wait("passage", t.elapsed());
                }
                w.tally.count(format!("entrées : {region}"));
                p.inside = Some(Inside { token, region, doors });
                self.spot = (0.0, 0.0);
                self.next_door = Instant::now() + secs(2.0);
            }
            PlayDown::State { tick: _, seq, x, y, hp, seen, .. } => {
                let now = Instant::now();
                if let Some(t) = p.seen_at.replace(now) {
                    w.tally.wait("écart entre deux images", now - t);
                }
                while let Some(&(n, t)) = p.moves.front()
                    && n <= seq
                {
                    p.moves.pop_front();
                    if n == seq {
                        w.tally.wait("geste", now - t);
                    }
                }
                if hp == 0 && p.state.as_ref().is_some_and(|s| s.hp > 0) {
                    w.tally.count("tombés au combat");
                }
                p.state = Some(State { x, y, hp, seen });
            }
            PlayDown::Refused { why } => {
                w.tally.count(format!("zone : {why}"));
                self.lose_place(w);
            }
            PlayDown::Told { ok: false, why, .. } => {
                if self.leaving.take().is_some() {
                    w.tally.count(format!("porte : {why}"));
                }
            }
            PlayDown::Told { .. } => {}
            PlayDown::Out { why } => {
                w.tally.count(format!("sorties : {why}"));
                self.lose_place(w);
            }
        }
    }

    // -- ce que fait le joueur, vingt fois par seconde ------------------------------------------
    fn beat(&mut self, w: &World) {
        let now = Instant::now();
        if self.reborn.take_if(|t| now >= *t).is_some() {
            self.hung_up(w);
            self.link = fresh(&mut self.rng);
            self.link.open(ms(w));
            if let Some(who) = self.who.clone() {
                self.link.enter(ms(w), &who);
            }
        }
        if self.pick.take_if(|t| now >= *t).is_some() {
            self.choose(w);
        }
        let Some(p) = &mut self.place else { return };
        let Some(inside) = &p.inside else {
            if now >= p.again {
                p.again = now + Duration::from_millis(250);
                p.out.push(p.hello.clone());
            }
            if now > p.born + secs(10.0) {
                w.tally.count("place jamais ouverte");
                self.lose_place(w); // ce serveur ne répond pas : le lien redemande une place
            }
            return;
        };
        let (token, region) = (inside.token, inside.region.clone());
        let Some(s) = &p.state else { return };
        if p.seen_at.is_some_and(|t| now > t + secs(8.0)) {
            w.tally.count("serveur de zone muet");
            return self.lose_place(w);
        }
        let (x, y, dead) = (s.x, s.y, s.hp == 0);
        let near = s.seen.iter().filter(|b| b.kin == Kin::Beast && b.hp > 0).map(|b| (b.id, b.x - x, b.y - y)).min_by(|a, b| a.1.hypot(a.2).total_cmp(&b.1.hypot(b.2)));

        if self.role == Role::Noisy {
            for _ in 0..20 {
                p.up(&PlayUp::Cast { token, slot: 0, target: 1 });
                p.step(1.0, 0.0);
            }
            self.raw.extend((0..10).map(|i| ClientUp::Ask { n: u32::MAX - i, view: "me".into(), args: vec![] }));
            return;
        }
        if dead {
            if now >= self.next_cast {
                self.next_cast = now + secs(1.0);
                p.ask("rise", vec![]);
            }
            return;
        }
        // Où aller : la ville quand on a de quoi vendre, le combat quand on n'a plus rien.
        if self.role == Role::Adventurer && now >= self.change {
            self.change = now + secs(self.rng.span(40.0, 90.0));
            self.trading = !self.trading && !self.items.is_empty();
        }
        let want = match self.role {
            Role::Traveler => Some(String::new()),
            Role::Crossing if region == self.city => Some(if region == "cindre" { "hand:ostrelle" } else { "hand:cindre" }.into()),
            _ if self.trading => (region != self.city).then(|| if region == "orea" { format!("boat_{}", self.city) } else { "jetty".into() }),
            Role::Adventurer if region != "orea" && region != "furrow" => Some(format!("boat_{region}")),
            _ => None,
        };
        let door = want.and_then(|id| {
            let doors: Vec<&Door> = inside.doors.iter().filter(|d| d.id.starts_with(&id) && !(id.is_empty() && d.id.starts_with("hand:"))).collect();
            doors.get(self.n % doors.len().max(1)).map(|d| (d.id.clone(), d.x, d.y))
        });
        let (mut dx, mut dy) = (0.0, 0.0);
        if let Some((id, tx, ty)) = door {
            (dx, dy) = (tx - x, ty - y);
            if dx.hypot(dy) < 2.5 {
                (dx, dy) = (0.0, 0.0);
                if now >= self.next_door {
                    self.next_door = now + secs(1.5);
                    self.leaving.get_or_insert(now);
                    p.ask("door", vec![Value::Text(id)]);
                }
            }
        } else if self.role == Role::Crowd {
            (dx, dy) = (12.0 - x, -y);
            if dx.hypot(dy) < 6.0 {
                (dx, dy) = ((self.n as f32).sin(), (self.n as f32).cos());
            }
        } else if let Some((_, bx, by)) = near.filter(|_| region != self.city) {
            if bx.hypot(by) > REACH {
                (dx, dy) = (bx, by);
            }
        } else {
            (dx, dy) = (self.spot.0 - x, self.spot.1 - y);
            if dx.hypot(dy) < 2.0 {
                let (turn, far) = (self.rng.span(0.0, std::f64::consts::TAU), if region == self.city { self.rng.span(2.0, 14.0) } else { self.rng.span(20.0, 50.0) });
                self.spot = ((turn.cos() * far) as f32, (turn.sin() * far) as f32);
            }
        }
        p.step(dx, dy);
        if now >= self.next_cast {
            self.next_cast = now + Duration::from_millis(300);
            if let Some((id, bx, by)) = near.filter(|b| b.1.hypot(b.2) < 20.0) {
                let slot = if bx.hypot(by) < 3.0 { self.rng.below(5) } else { 1 + self.rng.below(4) } as u8;
                p.up(&PlayUp::Cast { token, slot, target: id });
            }
        }
        self.wish(w, now, region == self.city);
    }

    /// Une page, une demande ou une phrase, au rythme d'une vraie personne devant ses menus.
    fn wish(&mut self, w: &World, now: Instant, town: bool) {
        if now >= self.next_say {
            self.next_say = now + secs(self.rng.span(8.0, 40.0));
            let channel = [Channel::Near, Channel::Zone][self.rng.below(2)];
            self.link.say(ms(w), channel, "", &format!("bonjour {}", micros(w)));
            return;
        }
        if now < self.next_wish {
            return;
        }
        self.next_wish = now + secs(if town { self.rng.span(1.0, 4.0) } else { self.rng.span(10.0, 25.0) });
        let some = |rng: &mut Rng, list: &[String]| (!list.is_empty()).then(|| list[rng.below(list.len())].clone());
        let item = some(&mut self.rng, &self.items);
        let other = some(&mut self.rng, &w.people.lock().unwrap_or_else(|e| e.into_inner())).unwrap_or_default();
        let act: Option<(&'static str, Vec<Value>)> = match self.rng.below(if town { 10 } else { 3 }) {
            0 | 1 => None,
            3 if self.gold > 0 => Some(("bank.deposit", vec![Value::Int(1)])),
            4 => Some(("bank.withdraw", vec![Value::Int(1)])),
            5 if self.gold > 1 => Some(("bank.send", vec![Value::Text(other), Value::Int(1), Value::Int(0), Value::Text("essai".into())])),
            6 | 7 if item.is_some() => item.map(|i| ("market.sell_item", vec![Value::Text(i), Value::Int(1), Value::Int(1 + self.rng.below(3) as i64)])),
            8 | 9 if !self.offers.is_empty() => {
                let (id, price) = self.offers[self.rng.below(self.offers.len())].clone();
                Some(("market.buy", vec![Value::Text(id), Value::Int(price), Value::Int(1)]))
            }
            _ => Some(("voice.mute", vec![Value::Text(other), Value::Bool(true)])),
        };
        if let Some((command, args)) = act {
            // Le lien garde la demande, la redit après une coupure avec la même clé, et ne rend qu'une réponse.
            if let Some(key) = self.link.act(ms(w), command, &args) {
                self.acts.insert(key, now);
            }
            return;
        }
        let (view, args) = match self.rng.below(if town { 4 } else { 1 }) {
            1 => ("bank", vec![]),
            2 => ("market", vec![Value::Text(some(&mut self.rng, &self.items).unwrap_or("keel_plate".into()))]),
            3 => ("town", vec![]),
            _ => ("me", vec![]),
        };
        if let Some(n) = self.link.ask(ms(w), view, &args) {
            self.asks.insert(n, now);
        }
    }
}
/// Un lien neuf, comme au lancement du jeu.
fn fresh(rng: &mut Rng) -> Link {
    let (a, b) = (rng.next().to_le_bytes(), rng.next().to_le_bytes());
    Link::new(&std::array::from_fn(|i| if i < 8 { a[i] } else { b[i - 8] }))
}
/// Microsecondes depuis le début du banc : tous les joueurs partagent la même horloge.
fn micros(w: &World) -> u64 {
    w.start.elapsed().as_micros() as u64
}
/// L'heure du lien, en millisecondes : elle ne recule jamais et ne vaut jamais zéro.
fn ms(w: &World) -> u64 {
    1000 + micros(w) / 1000
}
