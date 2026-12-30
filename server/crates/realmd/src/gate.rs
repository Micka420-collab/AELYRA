//! Les portes : accepter une connexion, vérifier qui est là, puis faire passer ses messages.
//!
//! Tout ce qui précède une identité prouvée est borné : nombre de connexions par adresse, temps, octets, mémoire. Une
//! connexion tient dans une seule tâche ; la fermer libère tout ce qu'elle tenait.
use crate::{
    config::Doors,
    core::{Line, Msg},
    keys::{self, Side},
    outbox::Outbox,
    slow::Slow,
    stats::Stats,
};
use aelyra_realm::{Event, Link, Permit};
use aelyra_wire::*;
use bytes::Bytes;
use futures_util::{Sink, SinkExt, Stream, StreamExt};
use std::{
    collections::HashMap,
    net::IpAddr,
    path::PathBuf,
    pin::pin,
    sync::{
        Arc, Mutex,
        atomic::{AtomicU32, AtomicUsize, Ordering::Relaxed},
    },
    time::{Duration, Instant},
};
use tokio::{
    io::{AsyncRead, AsyncReadExt, AsyncWrite, AsyncWriteExt},
    net::{TcpListener, TcpStream},
    sync::Semaphore,
    time::timeout,
};
use tokio_rustls::{LazyConfigAcceptor, TlsAcceptor, rustls::server::Acceptor};
use tokio_tungstenite::{WebSocketStream, accept_async_with_config, tungstenite::Message, tungstenite::protocol::WebSocketConfig};

/// Le plus gros message d'un service : la liste complète de ce que tient un serveur de zone.
const SERVICE_BYTES: usize = 64 << 20;
const SERVICE_OUTBOX: usize = 256 << 20;
/// Avant sa preuve, un service n'a rien à dire de plus long.
const PROOF_BYTES: usize = 256;
/// Permis de voix différents qu'une même connexion peut montrer. Un jeu honnête en montre un par jour.
const PERMITS: u8 = 16;
/// Le temps laissé à quelqu'un pour entendre nos derniers mots.
const FAREWELL: Duration = Duration::from_secs(2);

// -- qui entre --------------------------------------------------------------------------

/// Une adresse, ou un réseau domestique en IPv6 : un particulier y dispose de milliards d'adresses.
#[derive(Clone, Copy, PartialEq, Eq, Hash)]
pub enum Origin {
    V4([u8; 4]),
    V6([u8; 8]),
}
impl From<IpAddr> for Origin {
    fn from(ip: IpAddr) -> Self {
        match ip.to_canonical() {
            IpAddr::V4(a) => Origin::V4(a.octets()),
            IpAddr::V6(a) => {
                let o = a.octets();
                Origin::V6([o[0], o[1], o[2], o[3], o[4], o[5], o[6], o[7]])
            }
        }
    }
}
struct Visitor {
    open: u32,
    left: f64,
    at: Instant,
}
pub struct Porter {
    doors: Doors,
    visitors: Mutex<HashMap<Origin, Visitor>>,
    open: AtomicUsize,
}
/// Une place prise à la porte. Rendue quand la connexion se ferme, quelle que soit la façon.
pub struct Pass {
    porter: Arc<Porter>,
    origin: Origin,
}
impl Drop for Pass {
    fn drop(&mut self) {
        self.porter.open.fetch_sub(1, Relaxed);
        let mut all = self.porter.visitors.lock().unwrap_or_else(|e| e.into_inner());
        if let Some(v) = all.get_mut(&self.origin) {
            v.open -= 1;
        }
    }
}
impl Porter {
    pub fn new(doors: Doors) -> Arc<Self> {
        Arc::new(Self { doors, visitors: Mutex::default(), open: AtomicUsize::new(0) })
    }
    pub fn admit(self: &Arc<Self>, ip: IpAddr, now: Instant) -> Option<Pass> {
        let (d, origin) = (&self.doors, Origin::from(ip));
        let mut all = self.visitors.lock().unwrap_or_else(|e| e.into_inner());
        if all.len() >= 4096 && all.len().is_power_of_two() {
            all.retain(|_, v| v.open > 0 || v.left + (now - v.at).as_secs_f64() * d.new_per_s < d.new_burst); // les autres repartiraient de zéro à l'identique
        }
        let v = all.entry(origin).or_insert(Visitor { open: 0, left: d.new_burst, at: now });
        v.left = (v.left + (now - v.at).as_secs_f64() * d.new_per_s).min(d.new_burst);
        v.at = now;
        if v.left < 1.0 || v.open >= d.per_address || self.open.load(Relaxed) >= d.max {
            return None;
        }
        v.left -= 1.0;
        v.open += 1;
        self.open.fetch_add(1, Relaxed);
        Some(Pass { porter: self.clone(), origin })
    }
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
}
#[derive(Clone, Copy, PartialEq)]
pub enum Kind {
    Players,
    Services,
}

pub async fn listen(gate: Arc<Gate>, kind: Kind, listener: TcpListener, tls: Option<TlsAcceptor>) {
    let mut doors = gate.doors.clone();
    if kind == Kind::Services {
        // Quelques serveurs de confiance, qui reviennent tous d'un coup après une panne.
        (doors.max, doors.per_address, doors.new_per_s, doors.new_burst) = (1024, 1024, 50.0, 200.0);
    }
    let porter = Porter::new(doors);
    loop {
        let (tcp, peer) = match listener.accept().await {
            Ok(x) => x,
            Err(_) => {
                tokio::time::sleep(Duration::from_millis(50)).await; // plus de descripteurs libres : cela passera
                continue;
            }
        };
        let Some(pass) = porter.admit(peer.ip(), Instant::now()) else {
            gate.stats.turned_away.one();
            continue;
        };
        gate.stats.opened.one();
        let (gate, tls) = (gate.clone(), tls.clone());
        tokio::spawn(async move {
            let _pass = pass;
            let _ = tcp.set_nodelay(true);
            let slow = Slow::new(tcp, gate.doors.bytes_per_s, gate.doors.bytes_burst);
            match tls {
                Some(tls) => {
                    let hello = async {
                        let start = LazyConfigAcceptor::new(Acceptor::default(), slow).await.ok()?;
                        // Seul le calcul prend un tour. Le garder en attendant le réseau laisserait quelques inconnus muets
                        // fermer la porte à tout le monde.
                        let turn = gate.greeting.acquire().await.ok()?;
                        let rest = start.into_stream(tls.config().clone());
                        drop(turn);
                        rest.await.ok()
                    };
                    match timeout(gate.patience(), hello).await {
                        Ok(Some(s)) => gate.serve(kind, s, |s| s.get_mut().0.free()).await,
                        _ => gate.stats.bad_hello.one(),
                    }
                }
                None => gate.serve(kind, slow, Slow::<TcpStream>::free).await,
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

struct Peer {
    kind: Kind,
    link: Link,
    outbox: Arc<Outbox>,
    role: Option<Role>,
}

impl Gate {
    fn patience(&self) -> Duration {
        Duration::from_millis(self.doors.hello_ms)
    }
    fn config(&self, bytes: usize) -> WebSocketConfig {
        // Les réserves par défaut (128 Kio par connexion) coûteraient plus d'un gigaoctet pour dix mille personnes.
        WebSocketConfig::default().read_buffer_size(4096).write_buffer_size(4096).max_message_size(Some(bytes)).max_frame_size(Some(bytes))
    }

    async fn serve<S: AsyncRead + AsyncWrite + Unpin + Send>(self: &Arc<Self>, kind: Kind, stream: S, free: impl Fn(&mut S)) {
        let greeted = match kind {
            Kind::Players => timeout(self.patience(), self.greet_player(stream)).await.ok().flatten(),
            Kind::Services => timeout(self.patience(), self.greet_service(stream, free)).await.ok().flatten(),
        };
        let Some((ws, peer, event)) = greeted else {
            self.stats.bad_hello.one();
            return;
        };
        let link = peer.link;
        if self.line.send(Msg::Open { link, outbox: peer.outbox.clone(), event }).await {
            let rest = self.talk(ws, &peer).await;
            self.line.event(Event::Down { link }).await;
            if let Some(s) = rest {
                farewell(s).await;
            }
        }
    }
    fn next_link(&self) -> Link {
        self.links.fetch_add(1, Relaxed)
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
            Ok(ClientUp::Hello { passport, .. }) => match keys::passport(&self.passports, &passport, crate::clock::wall() as u64) {
                Ok(passport) => {
                    let peer =
                        Peer { kind: Kind::Players, link: self.next_link(), outbox: Arc::new(Outbox::new(self.doors.soft_bytes, self.doors.hard_bytes)), role: None };
                    let link = peer.link;
                    return Some((ws, peer, Event::Client { link, passport }));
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
        let (key, known) = match keys::service_key(&self.keys, role, &id) {
            Ok(key) => (key, true),
            Err(why) => {
                eprintln!("{} {id:?} : {why}", role.name());
                ([0; 32], false)
            }
        };
        if !keys::proven(&key, Side::Service, role, &id, &challenge, &nonce, &mac) || !known {
            self.stats.bad_key.one();
            return None;
        }
        // Rien n'est arrivé après la preuve : le service attend notre réponse. On peut donc changer ses limites.
        let mut stream = ws.into_inner();
        free(&mut stream);
        let mut ws = WebSocketStream::from_raw_socket(stream, tokio_tungstenite::tungstenite::protocol::Role::Server, Some(self.config(SERVICE_BYTES))).await;
        let mac = keys::prove(&key, Side::Realm, role, &id, &challenge, &nonce);
        ws.send(Message::binary(aelyra_wire::Gate::Accept { mac }.encode().ok()?)).await.ok()?;
        let peer = Peer { kind: Kind::Services, link: self.next_link(), outbox: Arc::new(Outbox::new(SERVICE_OUTBOX / 2, SERVICE_OUTBOX)), role: Some(role) };
        let link = peer.link;
        let event = match role {
            Role::Zone => Event::Zone { link, id },
            Role::Ledger => Event::Ledger { link },
            Role::Voice => Event::Voice { link },
        };
        Some((ws, peer, event))
    }

    /// Lit et écrit en même temps, jusqu'à ce que l'un des deux s'arrête. Rend la connexion, qui reste à fermer.
    async fn talk<S: AsyncRead + AsyncWrite + Unpin>(&self, ws: WebSocketStream<S>, peer: &Peer) -> Option<S> {
        let (mut sink, mut stream) = ws.split();
        {
            let (mut read, mut write) = (pin!(self.read(&mut stream, peer)), pin!(self.write(&mut sink, &peer.outbox)));
            let silent = tokio::select! {
                () = &mut write => false,
                () = &mut read => true,
            };
            if silent {
                // Le pair est parti, ou nous ne l'écoutons plus : ce qui reste à dire part encore, sans s'éterniser.
                peer.outbox.close();
                let _ = timeout(FAREWELL, write).await;
            }
        }
        Some(sink.reunite(stream).ok()?.into_inner())
    }

    async fn read<E>(&self, mut stream: impl Stream<Item = Result<Message, E>> + Unpin, peer: &Peer) {
        let (mut left, mut at) = (self.doors.frames_burst, Instant::now());
        let mut permits = Permits::default();
        while let Some(Ok(msg)) = stream.next().await {
            if peer.kind == Kind::Players {
                let now = Instant::now();
                left = (left + (now - at).as_secs_f64() * self.doors.frames_per_s).min(self.doors.frames_burst) - 1.0;
                at = now;
                if left < 0.0 {
                    self.stats.flooded.one();
                    self.closed(peer, End::Flood, "Trop de messages à la fois.");
                    return;
                }
            }
            let bytes = match msg {
                Message::Binary(b) => b,
                Message::Ping(_) | Message::Pong(_) => continue,
                Message::Close(_) => return,
                _ => return self.unreadable(peer),
            };
            self.stats.heard.one();
            self.stats.heard_bytes.add(bytes.len() as u64);
            let link = peer.link;
            let event = match peer.role {
                None => ClientUp::decode(&bytes).map(|msg| match msg {
                    ClientUp::Voice { permit } => Event::Permit { link, permit: self.permit(&mut permits, permit) },
                    msg => Event::FromClient { link, msg },
                }),
                Some(Role::Zone) => ZoneUp::decode(&bytes).map(|msg| Event::FromZone { link, msg }),
                Some(Role::Ledger) => LedgerUp::decode(&bytes).map(|msg| Event::FromLedger { link, msg }),
                Some(Role::Voice) => VoiceUp::decode(&bytes).map(|msg| Event::FromVoice { link, msg }),
            };
            match event {
                Ok(event) => {
                    if !self.line.event(event).await {
                        return;
                    }
                }
                Err(_) => return self.unreadable(peer),
            }
        }
    }
    fn permit(&self, known: &mut Permits, bytes: Vec<u8>) -> Option<Permit> {
        if bytes != known.last {
            known.read = known.read.saturating_add(1);
            let good = (known.read <= PERMITS).then(|| keys::permit(&self.passports, &bytes, crate::clock::wall() as u64).ok()).flatten();
            (known.last, known.good) = (bytes, good);
        }
        if known.good.is_none() {
            self.stats.bad_permit.one();
        }
        known.good.clone()
    }
    fn unreadable(&self, peer: &Peer) {
        self.stats.malformed.one();
        self.closed(peer, End::Malformed, "Message illisible.");
    }
    fn closed(&self, peer: &Peer, why: End, text: &str) {
        if peer.kind == Kind::Players
            && let Ok(bytes) = (ClientDown::Closed { why, text: text.into() }).encode()
        {
            peer.outbox.push(bytes.into(), false);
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
#[allow(clippy::unwrap_used)]
mod tests {
    use super::*;

    fn doors() -> Doors {
        Doors::load(include_str!("../../../../design/data/network.json")).unwrap()
    }

    #[test]
    fn la_porte_compte_par_adresse_et_par_reseau_ipv6() {
        let p = Porter::new(Doors { max: 5, per_address: 2, new_per_s: 1.0, new_burst: 3.0, ..doors() });
        let (t, a, b) = (Instant::now(), "203.0.113.7".parse().unwrap(), "2001:db8:1:2::1".parse().unwrap());
        let one = p.admit(a, t).unwrap();
        let _two = p.admit(a, t).unwrap();
        assert!(p.admit(a, t).is_none(), "deux connexions au plus par adresse");
        drop(one);
        let _three = p.admit(a, t).unwrap();
        // Trois essais d'un coup, puis un par seconde.
        drop(_two);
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

    #[test]
    fn la_memoire_de_la_porte_ne_grandit_pas_sans_fin() {
        let p = Porter::new(Doors { new_per_s: 1.0, new_burst: 3.0, ..doors() });
        let t = Instant::now();
        for n in 0..200_000u32 {
            drop(p.admit(IpAddr::V4((n + 1).into()), t + Duration::from_millis(n as u64)));
        }
        assert!(p.visitors.lock().unwrap().len() < 10_000);
    }
}
