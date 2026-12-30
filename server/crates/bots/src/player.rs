//! Un joueur simulé : une connexion au Royaume, une connexion de jeu à son serveur de zone, et quelqu'un qui s'en sert.
use crate::{World, play::*};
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
    time::{Instant, MissedTickBehavior, interval, sleep, sleep_until, timeout},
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
    async fn open(address: &str, port: u16, ticket: [u8; 16], key: &[u8; 32], class_id: &str) -> Result<Self, String> {
        let sock = UdpSocket::bind("0.0.0.0:0").await.map_err(|e| e.to_string())?;
        sock.connect((address, port)).await.map_err(|e| e.to_string())?;
        sock.writable().await.map_err(|e| e.to_string())?;
        let nonce = keys::random::<16>()?;
        let tag = hmac::sign(&hmac::Key::new(hmac::HMAC_SHA256, key), &[PLAY, &ticket, &nonce].concat());
        let mut mac = [0; 32];
        mac.copy_from_slice(tag.as_ref());
        let hello = PlayUp::Enter { ticket, nonce, mac, class_id: class_id.into() }.encode().map_err(|e| e.to_string())?;
        let now = Instant::now();
        let _ = sock.try_send(&hello);
        Ok(Self { sock, hello, born: now, again: now + Duration::from_millis(250), inside: None, state: None, seen_at: None, moves: VecDeque::new(), seq: 0, n: 0 })
    }
    fn up(&self, m: &PlayUp) {
        if let Ok(bytes) = m.encode() {
            let _ = self.sock.try_send(&bytes); // un datagramme perdu est perdu, comme en vrai
        }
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

struct Act {
    sent: Instant,
    /// Sans réponse à cette heure, elle repart.
    again: Instant,
    command: &'static str,
    args: Vec<Value>,
}

pub struct Player {
    n: usize,
    who: String,
    role: Role,
    city: String,
    rng: Rng,
    /// En route pour la ville, ou déjà là-bas ; sinon, au combat.
    trading: bool,
    change: Instant,
    spot: (f32, f32),
    day: u64,
    place: Option<Place>,
    /// Porte demandée, et depuis quand : le passage se mesure jusqu'à l'arrivée de l'autre côté.
    leaving: Option<Instant>,
    asked_seat: Option<Instant>,
    next_door: Instant,
    next_cast: Instant,
    next_wish: Instant,
    next_say: Instant,
    /// Demandes sans réponse : elles survivent aux coupures et repartent avec la même clé.
    acts: HashMap<String, Act>,
    done: HashMap<String, (bool, String)>,
    asks: HashMap<u32, Instant>,
    asked: u32,
    gold: i64,
    items: Vec<String>,
    offers: Vec<(String, i64)>,
}

enum End {
    Over,
    Cut,
    Closed(String),
}

impl Player {
    pub fn new(n: usize, seed: u64, role: Role, city: &str) -> Self {
        let mut rng = Rng(seed.wrapping_mul(0x1_0000_0001).wrapping_add(n as u64));
        let now = Instant::now();
        let cities = ["ostrelle", "cindre", "vesperine", "aumelin"];
        let city = if city.is_empty() { cities[rng.below(4)] } else { city };
        Self {
            n,
            who: format!("c:b{n}"),
            role,
            city: city.into(),
            trading: matches!(role, Role::Citizen | Role::Crossing),
            change: now + secs(rng.span(30.0, 90.0)),
            spot: (0.0, 0.0),
            day: 0,
            place: None,
            leaving: None,
            asked_seat: None,
            next_door: now,
            next_cast: now,
            next_wish: now + secs(rng.span(0.0, 4.0)),
            next_say: now + secs(rng.span(2.0, 20.0)),
            acts: HashMap::new(),
            done: HashMap::new(),
            asks: HashMap::new(),
            asked: 0,
            gold: 0,
            items: vec![],
            offers: vec![],
            rng,
        }
    }

    pub async fn live(&mut self, w: &World) {
        let mut wait = 0.5;
        while Instant::now() < w.end {
            let born = Instant::now();
            let end = self.session(w).await;
            self.place = None;
            self.asks.clear();
            (self.leaving, self.asked_seat) = (None, None);
            match end {
                Ok(End::Over) => return,
                Ok(End::Cut) => w.tally.count("coupures nettes"),
                Ok(End::Closed(why)) => w.tally.count(format!("fermé : {why}")),
                Err(why) => w.tally.count(format!("connexion ratée : {why}")),
            }
            // Comme le vrai jeu : l'attente double tant que rien ne tient, et personne ne revient en même temps que tout le monde.
            wait = if born.elapsed() > secs(20.0) { 0.5 } else { f64::min(wait * 2.0, 8.0) };
            let pause = secs(wait * self.rng.span(0.5, 1.5));
            tokio::select! { _ = sleep(pause) => {}, _ = sleep_until(w.end) => {} }
        }
    }

    async fn session(&mut self, w: &World) -> Result<End, String> {
        let start = Instant::now();
        let wall = clock::wall() as u64;
        let passport = w.issuer.passport(&format!("banc{}", self.n), &self.who, &format!("Essai {}", self.n), wall + 3_600_000).map_err(|e| e.to_string())?;
        let mut dial = timeout(secs(10.0), Dial::player(w.set.players, w.trust.as_ref(), passport)).await.map_err(|_| "personne à la porte")??;
        let welcome = timeout(secs(10.0), dial.hear::<ClientDown>()).await.map_err(|_| "entré, mais sans accueil")?;
        match welcome {
            Some(ClientDown::Welcome { server_ms, opened_ms, .. }) => self.day = (server_ms - opened_ms) / 86_400_000,
            Some(ClientDown::Closed { why, .. }) => return Ok(End::Closed(why.name().into())),
            other => return Err(other.map_or("fermée sans un mot".into(), |m| format!("« {} » avant l’accueil", m.name()))),
        }
        w.tally.wait("connexion", start.elapsed());
        w.tally.count("connexions");
        self.enter(&mut dial).await?;
        for (key, act) in &self.acts {
            dial.send(&ClientUp::Act { key: key.clone(), command: act.command.into(), args: act.args.clone() }).await?;
        }
        let cut = match w.set.cut_per_min {
            r if r > 0.0 => Instant::now() + secs(-self.rng.unit().max(1e-9).ln() * 60.0 / r),
            _ => w.end + secs(3600.0),
        };
        let mut beat = interval(Duration::from_millis(50));
        beat.set_missed_tick_behavior(MissedTickBehavior::Delay);
        let mut buf = [0; 2048];
        loop {
            let game = async {
                match &self.place {
                    Some(p) => p.sock.recv(&mut buf).await,
                    None => std::future::pending().await,
                }
            };
            tokio::select! {
                m = dial.hear::<ClientDown>() => match m {
                    None => return Ok(End::Closed("sans un mot".into())),
                    Some(ClientDown::Closed { why, .. }) => return Ok(End::Closed(why.name().into())),
                    Some(m) => self.realm(w, m).await?,
                },
                n = game => if let Ok(n) = n { self.zone(w, &buf[..n]) },
                _ = beat.tick() => self.beat(w, &mut dial).await?,
                _ = sleep_until(cut) => return Ok(End::Cut),
                _ = sleep_until(w.end) => {
                    let _ = dial.send(&ClientUp::Leave {}).await;
                    return Ok(End::Over);
                }
            }
        }
    }
    async fn enter(&mut self, dial: &mut Dial) -> Result<(), String> {
        self.asked_seat = Some(Instant::now());
        dial.send(&ClientUp::Enter {}).await
    }

    // -- ce que dit le Royaume ----------------------------------------------------------------
    async fn realm(&mut self, w: &World, m: ClientDown) -> Result<(), String> {
        match m {
            ClientDown::Seat { address, port, ticket, key, .. } => {
                if let Some(t) = self.asked_seat.take() {
                    w.tally.wait("place", t.elapsed());
                }
                self.place = Some(Place::open(&address, port, ticket, &key, ["blade", "axe", "staff"][self.n % 3]).await?);
            }
            ClientDown::Done { key, ok, why, .. } => {
                let answer = (ok, why);
                if let Some(first) = self.done.get(&key) {
                    if *first != answer {
                        w.tally.broken(format!("{} : deux réponses pour {key} : {first:?} puis {answer:?}", self.who));
                    }
                } else if let Some(act) = self.acts.remove(&key) {
                    w.tally.wait("demande", act.sent.elapsed());
                    w.tally.count(if answer.0 { format!("réussi : {}", act.command) } else { format!("refusé : {} : {}", act.command, answer.1) });
                    self.done.insert(key, answer);
                } else {
                    w.tally.broken(format!("{} : réponse à une demande jamais faite, {key}", self.who));
                }
            }
            ClientDown::Again { key, wait_ms } => {
                w.tally.count("à redemander");
                if let Some(act) = self.acts.get_mut(&key) {
                    act.again = Instant::now() + Duration::from_millis(wait_ms.into());
                    self.next_wish = act.again;
                }
            }
            ClientDown::Answer { n, ok, result, .. } => {
                if let Some(t) = self.asks.remove(&n) {
                    w.tally.wait("page", t.elapsed());
                }
                if ok {
                    self.learn(&result);
                }
            }
            ClientDown::Heard { who, text, .. } => {
                let said = text.rsplit(' ').next().and_then(|t| t.parse::<u64>().ok());
                if let Some(t) = said.filter(|_| who == self.who) {
                    w.tally.wait("parole", Duration::from_micros(micros(w).saturating_sub(t)));
                }
                w.tally.count("phrases entendues");
            }
            ClientDown::Pong { t, .. } => w.tally.wait("aller-retour", Duration::from_micros(u64::from((micros(w) as u32).wrapping_sub(t)))),
            ClientDown::Refused { what, why } => w.tally.count(format!("refusé : {what} : {why}")),
            ClientDown::Wait { why, .. } => w.tally.count(format!("attente : {}", why.name())),
            ClientDown::Notice { kind: Tone::Travel, text } => {
                w.tally.count(format!("voyage : {text}"));
                self.leaving = None;
            }
            _ => {}
        }
        Ok(())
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
                p.inside = None;
            }
            PlayDown::Told { ok: false, why, .. } => {
                if self.leaving.take().is_some() {
                    w.tally.count(format!("porte : {why}"));
                }
            }
            PlayDown::Told { .. } => {}
            PlayDown::Out { why } => {
                w.tally.count(format!("sorties : {why}"));
                self.place = None;
            }
        }
    }

    // -- ce que fait le joueur, vingt fois par seconde ------------------------------------------
    async fn beat(&mut self, w: &World, dial: &mut Dial) -> Result<(), String> {
        let now = Instant::now();
        let Some(p) = &mut self.place else { return self.lost(now, dial).await };
        let Some(inside) = &p.inside else {
            if now >= p.again {
                p.again = now + Duration::from_millis(250);
                let _ = p.sock.try_send(&p.hello);
            }
            if now > p.born + secs(10.0) {
                self.place = None; // ce serveur ne répond pas : redemander une place
                w.tally.count("place jamais ouverte");
            }
            return Ok(());
        };
        let (token, region) = (inside.token, inside.region.clone());
        let Some(s) = &p.state else { return Ok(()) };
        if p.seen_at.is_some_and(|t| now > t + secs(8.0)) {
            w.tally.count("serveur de zone muet");
            self.place = None;
            return Ok(());
        }
        let (x, y, dead) = (s.x, s.y, s.hp == 0);
        let near = s.seen.iter().filter(|b| b.kin == Kin::Beast && b.hp > 0).map(|b| (b.id, b.x - x, b.y - y)).min_by(|a, b| a.1.hypot(a.2).total_cmp(&b.1.hypot(b.2)));

        if self.role == Role::Noisy {
            for _ in 0..20 {
                p.up(&PlayUp::Cast { token, slot: 0, target: 1 });
                p.step(1.0, 0.0);
            }
            for _ in 0..10 {
                self.asked += 1;
                dial.send(&ClientUp::Ask { n: self.asked, view: "me".into(), args: vec![] }).await?;
            }
            return Ok(());
        }
        if dead {
            if now >= self.next_cast {
                self.next_cast = now + secs(1.0);
                p.ask("rise", vec![]);
            }
            return Ok(());
        }
        // Où aller : la ville quand on a de quoi vendre, le combat quand on n'a plus rien.
        if self.role == Role::Adventurer && now >= self.change {
            self.change = now + secs(self.rng.span(40.0, 90.0));
            self.trading = !self.trading && !self.items.is_empty();
        }
        let want = match self.role {
            Role::Traveler => Some(String::new()),
            Role::Crossing if region == self.city => Some("hand:".into()),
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
        self.wish(w, now, region == self.city, dial).await
    }
    /// Plus de place : soit un passage est en route et le Royaume en donnera une autre, soit il faut la redemander.
    async fn lost(&mut self, now: Instant, dial: &mut Dial) -> Result<(), String> {
        if self.asked_seat.is_none_or(|t| now > t + secs(12.0)) && self.leaving.is_none_or(|t| now > t + secs(12.0)) {
            self.leaving = None;
            self.enter(dial).await?;
        }
        Ok(())
    }

    /// Une page, une demande ou une phrase, au rythme d'une vraie personne devant ses menus.
    async fn wish(&mut self, w: &World, now: Instant, town: bool, dial: &mut Dial) -> Result<(), String> {
        if now >= self.next_say {
            self.next_say = now + secs(self.rng.span(8.0, 40.0));
            let channel = [Channel::Near, Channel::Zone][self.rng.below(2)];
            dial.send(&ClientUp::Say { channel, to: String::new(), text: format!("bonjour {}", micros(w)) }).await?;
            return dial.send(&ClientUp::Ping { t: micros(w) as u32 }).await;
        }
        if now < self.next_wish {
            return Ok(());
        }
        self.next_wish = now + secs(if town { self.rng.span(1.0, 4.0) } else { self.rng.span(10.0, 25.0) });
        // Une demande restée sans réponse repart avec la même clé : elle ne peut pas compter deux fois.
        let old = self.acts.iter_mut().find(|(_, a)| now >= a.again);
        if let Some((key, act)) = old {
            act.again = now + secs(10.0);
            w.tally.count("redemandé");
            return dial.send(&ClientUp::Act { key: key.clone(), command: act.command.into(), args: act.args.clone() }).await;
        }
        let some = |rng: &mut Rng, list: &[String]| (!list.is_empty()).then(|| list[rng.below(list.len())].clone());
        let item = some(&mut self.rng, &self.items);
        let act: Option<(&'static str, Vec<Value>)> = match self.rng.below(if town { 10 } else { 3 }) {
            0 | 1 => None,
            3 if self.gold > 0 => Some(("bank.deposit", vec![Value::Int(1)])),
            4 => Some(("bank.withdraw", vec![Value::Int(1)])),
            5 if self.gold > 1 => {
                Some(("bank.send", vec![Value::Text(format!("c:b{}", self.rng.below(self.n + 5))), Value::Int(1), Value::Int(0), Value::Text("essai".into())]))
            }
            6 | 7 if item.is_some() => item.map(|i| ("market.sell_item", vec![Value::Text(i), Value::Int(1), Value::Int(1 + self.rng.below(3) as i64)])),
            8 | 9 if !self.offers.is_empty() => {
                let (id, price) = self.offers[self.rng.below(self.offers.len())].clone();
                Some(("market.buy", vec![Value::Text(id), Value::Int(price), Value::Int(1)]))
            }
            _ => Some(("voice.mute", vec![Value::Text(format!("c:b{}", self.rng.below(self.n + 5))), Value::Bool(true)])),
        };
        if let Some((command, args)) = act {
            let key = format!("{}:{:x}", self.day, self.rng.next());
            dial.send(&ClientUp::Act { key: key.clone(), command: command.into(), args: args.clone() }).await?;
            self.acts.insert(key, Act { sent: now, again: now + secs(10.0), command, args });
            return Ok(());
        }
        self.asked += 1;
        self.asks.insert(self.asked, now);
        let (view, args) = match self.rng.below(if town { 4 } else { 1 }) {
            1 => ("bank", vec![]),
            2 => ("market", vec![Value::Text(some(&mut self.rng, &self.items).unwrap_or("keel_plate".into()))]),
            3 => ("town", vec![]),
            _ => ("me", vec![]),
        };
        dial.send(&ClientUp::Ask { n: self.asked, view: view.into(), args }).await
    }
}
/// Microsecondes depuis le début du banc : tous les joueurs partagent la même horloge.
fn micros(w: &World) -> u64 {
    w.start.elapsed().as_micros() as u64
}
