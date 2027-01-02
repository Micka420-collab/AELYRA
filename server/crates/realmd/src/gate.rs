//! Les portes : accepter une connexion, vérifier qui est là, puis faire passer ses messages.
//!
//! Tout ce qui précède une identité prouvée est borné : nombre de connexions par adresse, temps, octets, mémoire, calcul. Une
//! connexion tient dans une seule tâche ; la fermer libère tout ce qu'elle tenait.
use crate::{
    clock::wall,
    config::Doors,
    core::{Line, Msg},
    keys::{self, Side},
    outbox::Outbox,
    slow::Slow,
    stats::Stats,
};
use aelyra_realm::{Event, Link, Ms, Permit};
use aelyra_wire::*;
use bytes::Bytes;
use futures_util::{Sink, SinkExt, Stream, StreamExt};
use std::{
    collections::{BTreeMap, HashMap},
    future::poll_fn,
    net::IpAddr,
    path::PathBuf,
    pin::pin,
    sync::{
        Arc, Mutex, MutexGuard, Weak,
        atomic::{AtomicU32, AtomicUsize, Ordering::Relaxed},
    },
    task::ready,
    time::{Duration, Instant},
};
use tokio::{
    io::{AsyncRead, AsyncReadExt, AsyncWrite, AsyncWriteExt},
    net::{TcpListener, TcpStream},
    sync::{Notify, Semaphore},
    time::{sleep, timeout},
};
use tokio_rustls::TlsAcceptor;
use tokio_tungstenite::{WebSocketStream, accept_async_with_config, tungstenite::Message, tungstenite::protocol::WebSocketConfig};

const SERVICE_OUTBOX: usize = 64 << 20;
/// Ce qu'un même service peut avoir dans la file du Royaume, tous liens confondus : mille messages, ou deux très gros. Un serveur
/// de zone emballé, ou volé, se ralentit alors tout seul au lieu de faire attendre les autres.
const SHARE: u32 = 1024;
const SHARE_BYTES: usize = 16 * 1024;
/// Avant sa preuve, un service n'a rien à dire de plus long.
const PROOF_BYTES: usize = 256;
/// Permis de voix différents qu'une même connexion peut montrer. Un jeu honnête en montre un par jour.
const PERMITS: u8 = 16;
/// Le temps laissé à quelqu'un pour entendre nos derniers mots.
const FAREWELL: Duration = Duration::from_secs(2);
/// Un passeport neuf se vérifie en quelques dizaines de microsecondes : on ne le redonne pas à chaque seconde.
const RENEWAL: Duration = Duration::from_secs(10);

// -- qui entre --------------------------------------------------------------------------

/// Une adresse, ou un réseau domestique en IPv6 : un particulier y dispose de milliards d'adresses. Un hébergeur donne même à
/// chacun de ses clients un réseau de soixante-cinq mille réseaux : celui-là a sa propre limite.
#[derive(Clone, Copy, PartialEq, Eq, Hash)]
enum Origin {
    V4([u8; 4]),
    V6([u8; 8]),
    Net([u8; 6]),
}
/// Ce que vaut un tel réseau, en adresses.
const NETWORK: u32 = 4;
impl Origin {
    /// Du plus large au plus étroit, avec ce que chacun vaut.
    fn of(ip: IpAddr) -> [Option<(Self, u32)>; 2] {
        match ip.to_canonical() {
            IpAddr::V4(a) => [Some((Self::V4(a.octets()), 1)), None],
            IpAddr::V6(a) => {
                let [a, b, c, d, e, f, g, h, ..] = a.octets();
                [Some((Self::Net([a, b, c, d, e, f]), NETWORK)), Some((Self::V6([a, b, c, d, e, f, g, h]), 1))]
            }
        }
    }
}
struct Visitor {
    open: u32,
    left: f64,
    at: Instant,
}
struct Hall {
    visitors: HashMap<Origin, Visitor>,
    open: usize,
    swept: Instant,
    /// Ceux qui n'ont pas encore prouvé qui ils sont, du plus ancien au plus récent.
    strangers: BTreeMap<u64, Arc<Notify>>,
    count: u64,
}
pub struct Porter {
    doors: Doors,
    hall: Mutex<Hall>,
}
/// Une place prise à la porte. Rendue quand la connexion se ferme, quelle que soit la façon.
pub struct Pass {
    porter: Arc<Porter>,
    origins: [Option<(Origin, u32)>; 2],
    n: u64,
    bell: Arc<Notify>,
}
impl Pass {
    /// Son identité est prouvée : plus personne ne lui demandera sa place.
    pub fn known(&self) {
        self.porter.hall().strangers.remove(&self.n);
    }
    /// Se termine quand un nouveau venu a besoin de cette place.
    pub async fn wanted(&self) {
        self.bell.notified().await;
    }
}
impl Drop for Pass {
    fn drop(&mut self) {
        let mut hall = self.porter.hall();
        hall.open -= 1;
        hall.strangers.remove(&self.n);
        for (origin, _) in self.origins.iter().flatten() {
            if let Some(v) = hall.visitors.get_mut(origin) {
                v.open -= 1;
            }
        }
    }
}
impl Porter {
    pub fn new(doors: Doors) -> Arc<Self> {
        let hall = Hall { visitors: HashMap::new(), open: 0, swept: Instant::now(), strangers: BTreeMap::new(), count: 0 };
        Arc::new(Self { doors, hall: Mutex::new(hall) })
    }
    fn hall(&self) -> MutexGuard<'_, Hall> {
        self.hall.lock().unwrap_or_else(|e| e.into_inner())
    }
    pub fn admit(self: &Arc<Self>, ip: IpAddr, now: Instant) -> Option<Pass> {
        let (d, origins, mut guard) = (&self.doors, Origin::of(ip), self.hall());
        let hall = &mut *guard;
        let filled = |v: &Visitor, worth: f64| (v.left + now.saturating_duration_since(v.at).as_secs_f64() * d.new_per_s * worth).min(d.new_burst * worth);
        if hall.visitors.len() >= 4096 && now.saturating_duration_since(hall.swept) >= Duration::from_secs(10) {
            hall.swept = now;
            hall.visitors.retain(|o, v| {
                let worth = if matches!(o, Origin::Net(_)) { NETWORK } else { 1 } as f64;
                v.open > 0 || filled(v, worth) < d.new_burst * worth // les autres repartiraient de zéro à l'identique
            });
        }
        if hall.open >= d.max {
            return None;
        }
        for (origin, worth) in origins.iter().flatten() {
            let v = hall.visitors.entry(*origin).or_insert(Visitor { open: 0, left: d.new_burst * *worth as f64, at: now });
            (v.left, v.at) = (filled(v, *worth as f64), now);
            if v.left < 1.0 || v.open >= d.per_address * worth {
                return None;
            }
        }
        for (origin, _) in origins.iter().flatten() {
            if let Some(v) = hall.visitors.get_mut(origin) {
                v.left -= 1.0;
                v.open += 1;
            }
        }
        // Refuser les nouveaux venus quand la salle d'attente est pleine laisserait deux mille muets fermer la porte à tous. Faire
        // céder le plus ancien ne gêne personne : une vraie personne n'y reste qu'un dixième de seconde.
        if hall.strangers.len() >= d.unknown
            && let Some((_, oldest)) = hall.strangers.pop_first()
        {
            oldest.notify_one();
        }
        let (n, bell) = (hall.count, Arc::new(Notify::new()));
        hall.count += 1;
        hall.open += 1;
        hall.strangers.insert(n, bell.clone());
        drop(guard);
        Some(Pass { porter: self.clone(), origins, n, bell })
    }
}

/// Mène un travail en ne prenant un tour que le temps de chaque calcul. Le garder en attendant le réseau laisserait quelques
/// inconnus muets fermer la porte à tout le monde ; calculer sans lui laisserait une ruée prendre tous les cœurs.
async fn by_turns<F: Future>(turns: &Semaphore, work: F) -> F::Output {
    let (mut work, mut turn) = (pin!(work), pin!(turns.acquire()));
    poll_fn(|cx| {
        let held = ready!(turn.as_mut().poll(cx));
        turn.set(turns.acquire());
        let done = work.as_mut().poll(cx);
        drop(held);
        done
    })
    .await
}

// -- une porte ----------------------------------------------------------------------------

pub struct Gate {
    pub doors: Doors,
    pub line: Line,
    pub stats: Arc<Stats>,
    pub links: AtomicU32,
    /// Calculs de poignée de main menés en même temps, la moitié des cœurs : une ruée laisse l'autre aux personnes déjà là.
    pub greeting: Semaphore,
    pub passports: Vec<u8>,
    pub keys: PathBuf,
    /// Part de chaque service dans la file du Royaume.
    pub shares: Mutex<HashMap<(u8, String), Weak<Semaphore>>>,
    /// Connexions en cours, derniers mots compris.
    pub live: AtomicUsize,
    /// Dernière plainte écrite à propos d'une clé : qui frappe sans cesse ne remplit pas le journal du système.
    pub grumbled: Mutex<Option<Instant>>,
}
#[derive(Clone, Copy, PartialEq)]
pub enum Kind {
    Players,
    Services,
}
struct Live(Arc<Gate>);
impl Live {
    fn new(gate: &Arc<Gate>) -> Self {
        gate.live.fetch_add(1, Relaxed);
        Self(gate.clone())
    }
}
impl Drop for Live {
    fn drop(&mut self) {
        self.0.live.fetch_sub(1, Relaxed);
    }
}

pub async fn listen(gate: Arc<Gate>, kind: Kind, listener: TcpListener, tls: Option<TlsAcceptor>) {
    let mut doors = gate.doors.clone();
    if kind == Kind::Services {
        // Quelques serveurs de confiance, qui reviennent tous d'un coup après une panne.
        (doors.max, doors.unknown, doors.per_address, doors.new_per_s, doors.new_burst) = (1024, 256, 1024, 50.0, 200.0);
    }
    let porter = Porter::new(doors);
    loop {
        let (tcp, peer) = match listener.accept().await {
            Ok(x) => x,
            Err(_) => {
                sleep(Duration::from_millis(50)).await; // plus de descripteurs libres : cela passera
                continue;
            }
        };
        let Some(pass) = porter.admit(peer.ip(), Instant::now()) else {
            gate.stats.turned_away.one();
            continue;
        };
        gate.stats.opened.one();
        let (gate, tls, live) = (gate.clone(), tls.clone(), Live::new(&gate));
        tokio::spawn(async move {
            let (_live, pass) = (live, pass);
            let _ = tcp.set_nodelay(true);
            let slow = Slow::new(tcp, gate.doors.bytes_per_s, gate.doors.bytes_burst);
            match tls {
                Some(tls) => {
                    let shake = async { by_turns(&gate.greeting, tls.accept(slow)).await.ok() };
                    if let Some(s) = gate.soon(&pass, shake).await {
                        gate.serve(kind, s, |s| s.get_mut().0.free(), &pass).await;
                    }
                }
                None => gate.serve(kind, slow, Slow::<TcpStream>::free, &pass).await,
            }
        });
    }
}

/// Vérifier une signature coûte : le même permis de voix ne se vérifie qu'une fois, et une connexion n'en montre pas sans fin.
#[derive(Default)]
struct Permits {
    last: Vec<u8>,
    good: Option<Permit>,
    read: u8,
}

/// Fermer sans effacer nos derniers mots. S'il reste des octets non lus au moment de fermer, le noyau coupe net, et la
/// personne perd ce qui était en route, dont la raison de la coupure. On se tait donc, puis on lit le reste un instant.
async fn farewell<S: AsyncRead + AsyncWrite + Unpin>(mut s: S) {
    let quiet = async {
        s.shutdown().await?;
        let mut bin = [0; 4096];
        while s.read(&mut bin).await? > 0 {}
        std::io::Result::Ok(())
    };
    let _ = timeout(FAREWELL, quiet).await;
}

enum Who {
    /// Un compte, et l'heure où son passeport ne vaudra plus rien.
    Player {
        account: String,
        until: Ms,
    },
    Service {
        role: Role,
        share: Arc<Semaphore>,
    },
}
struct Peer {
    link: Link,
    outbox: Arc<Outbox>,
    who: Who,
}

impl Gate {
    fn config(&self, bytes: usize) -> WebSocketConfig {
        // Les réserves par défaut (128 Kio par connexion) coûteraient plus d'un gigaoctet pour dix mille personnes.
        WebSocketConfig::default().read_buffer_size(4096).write_buffer_size(4096).max_message_size(Some(bytes)).max_frame_size(Some(bytes))
    }
    /// Ce qu'un inconnu doit réussir à temps, et avant qu'un autre ait besoin de sa place.
    async fn soon<T>(&self, pass: &Pass, step: impl Future<Output = Option<T>>) -> Option<T> {
        tokio::select! {
            done = timeout(Duration::from_millis(self.doors.hello_ms), step) => {
                let done = done.ok().flatten();
                if done.is_none() {
                    self.stats.bad_hello.one();
                }
                done
            }
            () = pass.wanted() => {
                self.stats.yielded.one();
                None
            }
        }
    }

    async fn serve<S: AsyncRead + AsyncWrite + Unpin + Send>(self: &Arc<Self>, kind: Kind, stream: S, free: impl Fn(&mut S), pass: &Pass) {
        let greeted = match kind {
            Kind::Players => self.soon(pass, self.greet_player(stream)).await,
            Kind::Services => self.soon(pass, self.greet_service(stream, free)).await,
        };
        let Some((ws, peer, event)) = greeted else { return };
        pass.known();
        let link = peer.link;
        if self.line.send(Msg::Open { link, outbox: peer.outbox.clone(), event }).await {
            let rest = self.talk(ws, &peer).await;
            self.line.event(Event::Down { link }, None).await;
            if let Some(s) = rest {
                farewell(s).await;
            }
        }
    }
    /// Une ligne pour l'équipe, au plus toutes les cinq secondes ; les mesures, elles, comptent tout.
    fn grumble(&self, why: impl FnOnce() -> String) {
        let mut last = self.grumbled.lock().unwrap_or_else(|e| e.into_inner());
        if last.is_none_or(|at| at.elapsed() >= Duration::from_secs(5)) {
            *last = Some(Instant::now());
            crate::say(why());
        }
    }
    fn next_link(&self) -> Link {
        self.links.fetch_add(1, Relaxed)
    }
    fn share(&self, role: Role, id: &str) -> Arc<Semaphore> {
        let mut all = self.shares.lock().unwrap_or_else(|e| e.into_inner());
        all.retain(|_, s| s.strong_count() > 0);
        let mine = all.entry((role as u8, id.to_owned())).or_default();
        mine.upgrade().unwrap_or_else(|| {
            let new = Arc::new(Semaphore::new(SHARE as usize));
            *mine = Arc::downgrade(&new);
            new
        })
    }

    /// Un joueur : version du contrat, puis passeport.
    async fn greet_player<S: AsyncRead + AsyncWrite + Unpin>(&self, stream: S) -> Option<(WebSocketStream<S>, Peer, Event)> {
        let mut ws = accept_async_with_config(stream, Some(self.config(self.doors.message_bytes))).await.ok()?;
        let hello = loop {
            match ws.next().await?.ok()? {
                Message::Binary(b) => break b,
                Message::Ping(_) | Message::Pong(_) => {}
                _ => return None,
            }
        };
        let refuse = match ClientUp::decode(&hello) {
            Ok(ClientUp::Hello { contract, .. }) if contract != CONTRACT => (End::Contract, "Ton jeu et le serveur n’ont pas la même version. Mets ton jeu à jour."),
            Ok(ClientUp::Hello { passport, .. }) => match keys::passport(&self.passports, &passport, wall() as Ms) {
                Ok((account, until)) => {
                    let link = self.next_link();
                    let outbox = Arc::new(Outbox::new(self.doors.soft_bytes, self.doors.hard_bytes));
                    return Some((ws, Peer { link, outbox, who: Who::Player { account: account.clone(), until } }, Event::Client { link, account }));
                }
                Err(_) => {
                    self.stats.bad_passport.one();
                    (End::Passport, "Connexion refusée. Reconnecte-toi à ton compte.")
                }
            },
            _ => (End::Malformed, "Message illisible."),
        };
        let closed = ClientDown::Closed { why: refuse.0, text: refuse.1.into() }.encode().ok()?;
        ws.send(Message::binary(closed)).await.ok()?;
        ws.close(None).await.ok()?;
        farewell(ws.into_inner()).await;
        None
    }

    /// Un service : chacun prouve à l'autre qu'il connaît la clé, sans jamais l'envoyer.
    async fn greet_service<S: AsyncRead + AsyncWrite + Unpin>(&self, stream: S, free: impl Fn(&mut S)) -> Option<(WebSocketStream<S>, Peer, Event)> {
        let mut ws = accept_async_with_config(stream, Some(self.config(PROOF_BYTES))).await.ok()?;
        let challenge = keys::random::<32>().ok()?;
        ws.send(Message::binary(aelyra_wire::Gate::Challenge { nonce: challenge }.encode().ok()?)).await.ok()?;
        let Message::Binary(proof) = ws.next().await?.ok()? else { return None };
        let Ok(aelyra_wire::Gate::Proof { role, id, nonce, mac }) = aelyra_wire::Gate::decode(&proof) else { return None };
        // Service inconnu ou mauvaise clé : même calcul, même réponse, même durée.
        let (key, unknown) = match keys::service_key(&self.keys, role, &id) {
            Ok(key) => (key, None),
            Err(why) => ([0; 32], Some(why)),
        };
        if !keys::proven(&key, Side::Service, role, &id, &challenge, &nonce, &mac) || unknown.is_some() {
            self.stats.bad_key.one();
            self.grumble(|| format!("{} {id:?} : {}", role.name(), unknown.as_deref().unwrap_or("sa clé n’est pas la nôtre")));
            return None;
        }
        // Rien n'est arrivé après la preuve : le service attend notre réponse. On peut donc changer ses limites.
        let mut stream = ws.into_inner();
        free(&mut stream);
        let mut ws = WebSocketStream::from_raw_socket(stream, tokio_tungstenite::tungstenite::protocol::Role::Server, Some(self.config(SERVICE_MESSAGE))).await;
        let mac = keys::prove(&key, Side::Realm, role, &id, &challenge, &nonce);
        ws.send(Message::binary(aelyra_wire::Gate::Accept { mac }.encode().ok()?)).await.ok()?;
        let (link, share) = (self.next_link(), self.share(role, &id));
        let event = match role {
            Role::Zone => Event::Zone { link, id },
            Role::Ledger => Event::Ledger { link },
            Role::Voice => Event::Voice { link },
        };
        Some((ws, Peer { link, outbox: Arc::new(Outbox::new(SERVICE_OUTBOX / 2, SERVICE_OUTBOX)), who: Who::Service { role, share } }, event))
    }

    /// Lit et écrit en même temps, jusqu'à ce que l'un des deux s'arrête. Rend la connexion, qui reste à fermer.
    async fn talk<S: AsyncRead + AsyncWrite + Unpin>(&self, ws: WebSocketStream<S>, peer: &Peer) -> Option<S> {
        let (mut sink, mut stream) = ws.split();
        {
            let write = pin!(self.write(&mut sink, &peer.outbox));
            let mut write = write;
            let silent = match &peer.who {
                Who::Player { account, until } => tokio::select! {
                    () = &mut write => false,
                    () = self.read_player(&mut stream, peer, account, *until) => true,
                },
                Who::Service { role, share } => tokio::select! {
                    () = &mut write => false,
                    () = self.read_service(&mut stream, peer.link, *role, share) => true,
                },
            };
            if silent {
                // Le pair est parti, ou nous ne l'écoutons plus : ce qui reste à dire part encore, sans s'éterniser.
                peer.outbox.close();
                let _ = timeout(FAREWELL, write).await;
            }
        }
        Some(sink.reunite(stream).ok()?.into_inner())
    }

    async fn read_player<E>(&self, mut stream: impl Stream<Item = Result<Message, E>> + Unpin, peer: &Peer, account: &str, mut until: Ms) {
        let (mut left, mut at, mut renewed) = (self.doors.frames_burst, Instant::now(), None::<Instant>);
        let mut permits = Permits::default();
        // L'heure de la machine peut changer : on la relit au moins chaque minute, au lieu de croire un seul long sommeil.
        let rest = |until: Ms| Duration::from_millis(until.saturating_sub(wall() as Ms).min(60_000));
        let mut end = pin!(sleep(rest(until)));
        loop {
            let msg = tokio::select! {
                biased;
                () = &mut end => {
                    if wall() as Ms >= until {
                        return self.closed(peer, End::Passport, "Ton passeport a expiré. Reconnecte-toi à ton compte.");
                    }
                    end.as_mut().reset(tokio::time::Instant::now() + rest(until));
                    continue;
                }
                msg = stream.next() => match msg {
                    Some(Ok(msg)) => msg,
                    _ => return,
                },
            };
            let now = Instant::now();
            left = (left + (now - at).as_secs_f64() * self.doors.frames_per_s).min(self.doors.frames_burst) - 1.0;
            at = now;
            if left < 0.0 {
                self.stats.flooded.one();
                return self.closed(peer, End::Flood, "Trop de messages à la fois.");
            }
            let bytes = match msg {
                Message::Binary(b) => b,
                Message::Ping(_) | Message::Pong(_) => continue,
                Message::Close(_) => return,
                _ => return self.unreadable(peer),
            };
            self.heard(&bytes);
            let msg = match ClientUp::decode(&bytes) {
                Ok(ClientUp::Hello { passport, .. }) => {
                    let why = if renewed.is_some_and(|at| at.elapsed() < RENEWAL) {
                        Some("Trop vite. Attends un instant.")
                    } else {
                        renewed = Some(Instant::now());
                        match keys::passport(&self.passports, &passport, wall() as Ms) {
                            Ok((same, later)) if same == account => {
                                until = until.max(later);
                                end.as_mut().reset(tokio::time::Instant::now() + rest(until));
                                None
                            }
                            _ => {
                                self.stats.bad_passport.one();
                                Some("Ce passeport ne prolonge pas cette connexion.")
                            }
                        }
                    };
                    if let Some(why) = why
                        && let Ok(bytes) = (ClientDown::Refused { what: "hello".into(), why: why.into() }).encode()
                    {
                        peer.outbox.push(bytes.into(), false);
                    }
                    continue;
                }
                Ok(msg) => msg,
                Err(_) => return self.unreadable(peer),
            };
            let event = match msg {
                ClientUp::Voice { permit } => Event::Permit { link: peer.link, permit: self.permit(&mut permits, permit) },
                msg => Event::FromClient { link: peer.link, msg },
            };
            if !self.line.event(event, None).await {
                return;
            }
        }
    }
    fn permit(&self, known: &mut Permits, bytes: Vec<u8>) -> Option<Permit> {
        if bytes != known.last {
            known.read = known.read.saturating_add(1);
            let good = (known.read <= PERMITS).then(|| keys::permit(&self.passports, &bytes, wall() as Ms).ok()).flatten();
            (known.last, known.good) = (bytes, good);
        }
        if known.good.is_none() {
            self.stats.bad_permit.one();
        }
        known.good.clone()
    }

    async fn read_service<E>(&self, mut stream: impl Stream<Item = Result<Message, E>> + Unpin, link: Link, role: Role, share: &Arc<Semaphore>) {
        while let Some(Ok(msg)) = stream.next().await {
            let bytes = match msg {
                Message::Binary(b) => b,
                Message::Ping(_) | Message::Pong(_) => continue,
                _ => return,
            };
            self.heard(&bytes);
            let event = match role {
                Role::Zone => ZoneUp::decode(&bytes).map(|msg| Event::FromZone { link, msg }),
                Role::Ledger => LedgerUp::decode(&bytes).map(|msg| Event::FromLedger { link, msg }),
                Role::Voice => VoiceUp::decode(&bytes).map(|msg| Event::FromVoice { link, msg }),
            };
            let Ok(event) = event else { return self.stats.malformed.one() };
            let size = 1 + (bytes.len() / SHARE_BYTES) as u32;
            let Ok(held) = share.clone().acquire_many_owned(size.min(SHARE)).await else { return };
            if !self.line.event(event, Some(held)).await {
                return;
            }
        }
    }

    fn heard(&self, bytes: &Bytes) {
        self.stats.heard.one();
        self.stats.heard_bytes.add(bytes.len() as u64);
    }
    fn unreadable(&self, peer: &Peer) {
        self.stats.malformed.one();
        self.closed(peer, End::Malformed, "Message illisible.");
    }
    fn closed(&self, peer: &Peer, why: End, text: &str) {
        if let Ok(bytes) = (ClientDown::Closed { why, text: text.into() }).encode() {
            peer.outbox.last(bytes.into());
        }
    }

    async fn write<E>(&self, mut sink: impl Sink<Message, Error = E> + Unpin, outbox: &Outbox) {
        let mut batch: Vec<Bytes> = Vec::with_capacity(16);
        while outbox.take(&mut batch).await {
            let send = async {
                for bytes in batch.drain(..) {
                    self.stats.sent.one();
                    self.stats.sent_bytes.add(bytes.len() as u64);
                    sink.feed(Message::Binary(bytes)).await?;
                }
                sink.flush().await
            };
            // Une personne qui ne lit plus rien depuis si longtemps est partie sans le dire.
            if !matches!(timeout(Duration::from_millis(self.doors.write_ms), send).await, Ok(Ok(()))) {
                return;
            }
        }
        let _ = timeout(Duration::from_secs(1), sink.send(Message::Close(None))).await;
    }
}

#[cfg(test)]
#[allow(clippy::unwrap_used, clippy::expect_used, clippy::panic, clippy::type_complexity)]
mod tests {
    use super::*;
    use std::net::Ipv6Addr;

    fn doors() -> Doors {
        Doors::load(include_str!("../../../../design/data/network.json")).unwrap()
    }

    #[test]
    fn la_porte_compte_par_adresse_et_par_reseau_ipv6() {
        let p = Porter::new(Doors { max: 5, per_address: 2, new_per_s: 1.0, new_burst: 3.0, ..doors() });
        let (t, a, b) = (Instant::now(), "203.0.113.7".parse().unwrap(), "2001:db8:1:2::1".parse().unwrap());
        let one = p.admit(a, t).unwrap();
        let two = p.admit(a, t).unwrap();
        assert!(p.admit(a, t).is_none(), "deux connexions au plus par adresse");
        drop(one);
        let _three = p.admit(a, t).unwrap();
        // Trois essais d'un coup, puis un par seconde.
        drop(two);
        assert!(p.admit(a, t).is_none());
        assert!(p.admit(a, t + Duration::from_secs(1)).is_some());
        let _x = p.admit(b, t).unwrap();
        let _y = p.admit("2001:db8:1:2:ffff::9".parse().unwrap(), t).unwrap();
        assert!(p.admit("2001:db8:1:2::77".parse().unwrap(), t).is_none(), "même réseau domestique");
        assert!(p.admit("::ffff:203.0.113.7".parse().unwrap(), t).is_none(), "la même adresse écrite en IPv6");
        let _z = p.admit("2001:db8:1:3::1".parse().unwrap(), t).unwrap();
        let _w = p.admit("198.51.100.1".parse().unwrap(), t).unwrap();
        assert!(p.admit("198.51.100.2".parse().unwrap(), t).is_none(), "cinq en tout");
    }

    /// Un hébergeur, ou un courtier de tunnels, donne soixante-cinq mille réseaux domestiques à un seul client.
    #[test]
    fn un_seul_reseau_ipv6_ne_prend_pas_toutes_les_places() {
        let (p, t, mut held) = (Porter::new(doors()), Instant::now(), vec![]);
        for net in 0..2000 {
            for host in 1..=20 {
                held.extend(p.admit(IpAddr::V6(Ipv6Addr::new(0x2001, 0xdb8, 0x51, net, 0, 0, 0, host)), t));
            }
        }
        assert_eq!(held.len() as u32, NETWORK * doors().per_address);
        assert!(p.hall().visitors.len() < 400, "et la mémoire de la porte ne grandit pas à chaque réseau refusé");
        for other in ["203.0.113.9", "2001:db8:52::1"] {
            assert!(p.admit(other.parse().unwrap(), t).is_some(), "{other}");
        }
        // Il revient au même rythme que quatre adresses, pas soixante-cinq mille fois plus vite.
        drop(held);
        let come = |t| (0..500u16).filter(|n| p.admit(IpAddr::V6(Ipv6Addr::new(0x2001, 0xdb8, 0x51, 9000 + n, 0, 0, 0, 1)), t).is_some()).count();
        assert_eq!((come(t), come(t + Duration::from_secs(1))), (64, 16));
    }

    #[test]
    fn la_memoire_de_la_porte_ne_grandit_pas_sans_fin() {
        let p = Porter::new(Doors { new_per_s: 1.0, new_burst: 3.0, ..doors() });
        let t = Instant::now();
        for n in 0..200_000u32 {
            drop(p.admit(IpAddr::V4((n + 1).into()), t + Duration::from_millis(n as u64)));
        }
        assert!(p.hall().visitors.len() < 20_000);
        assert!(p.hall().strangers.is_empty() && p.hall().open == 0);
    }

    #[tokio::test]
    async fn quand_la_salle_d_attente_est_pleine_le_plus_ancien_inconnu_cede() {
        let p = Porter::new(Doors { max: 10, unknown: 2, ..doors() });
        let (t, a) = (Instant::now(), "203.0.113.7".parse().unwrap());
        let asked = async |pass: &Pass| timeout(Duration::from_millis(20), pass.wanted()).await.is_ok();
        let (known, one, two) = (p.admit(a, t).unwrap(), p.admit(a, t), p.admit(a, t));
        // Le premier a cédé. Il prouve pourtant son identité juste à temps, puis plus personne ne lui demande rien.
        assert!(asked(&known).await);
        known.known();
        let three = p.admit(a, t).unwrap();
        assert!(!asked(&known).await && asked(&one.unwrap()).await && !asked(&three).await);
        two.unwrap().known();
        assert!(!asked(&three).await);
        // Qui s'est fait connaître avant que la salle se remplisse n'y est plus : il ne cède rien à personne.
        let p = Porter::new(Doors { max: 10, unknown: 2, ..doors() });
        let first = p.admit(a, t).unwrap();
        first.known();
        let (one, _two, _three) = (p.admit(a, t).unwrap(), p.admit(a, t), p.admit(a, t));
        assert!(!asked(&first).await && asked(&one).await);
    }

    #[tokio::test]
    async fn un_service_emballe_ne_remplit_pas_la_file_des_autres() {
        let (to, mut from) = tokio::sync::mpsc::channel(4096);
        let gate = Arc::new(Gate {
            doors: doors(),
            line: Line(to),
            stats: Arc::default(),
            links: AtomicU32::new(1),
            greeting: Semaphore::new(1),
            passports: vec![],
            keys: PathBuf::new(),
            shares: Mutex::default(),
            live: AtomicUsize::new(0),
            grumbled: Mutex::default(),
        });
        let beat = || Ok::<_, ()>(Message::binary(ZoneUp::Beat { n: 1, tick_p95_us: 0, players: 0 }.encode().unwrap()));
        // Deux liens portent le même nom : ils partagent la même part.
        for link in [1, 2] {
            let (gate, share) = (gate.clone(), gate.share(Role::Zone, "z1"));
            let flood = futures_util::stream::iter((0..3000).map(move |_| beat()));
            tokio::spawn(async move { gate.read_service(flood, link, Role::Zone, &share).await });
        }
        sleep(Duration::from_millis(50)).await;
        assert_eq!(from.len(), SHARE as usize);
        let other = gate.share(Role::Zone, "z2");
        let calm = futures_util::stream::iter([beat()]);
        timeout(Duration::from_secs(1), gate.read_service(calm, 3, Role::Zone, &other)).await.expect("l'autre service n'attend pas");
        // Chaque message traité rend sa place, et rien ne se perd.
        let mut seen = [0; 4];
        while let Ok(Some(post)) = timeout(Duration::from_millis(200), from.recv()).await {
            if let Msg::Event(Event::FromZone { link, .. }) = post.msg {
                seen[link as usize] += 1;
            }
        }
        assert_eq!(seen, [0, 3000, 3000, 1]);
    }
}
