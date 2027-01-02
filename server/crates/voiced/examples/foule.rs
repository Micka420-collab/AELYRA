//! Une foule de jeux simulés, contre un relais déjà en marche : de vrais paquets scellés, un port par personne.
//!
//! Lancé par `tests/voice/load.py`, qui joue le Royaume et mesure le relais. Le plan arrive sur l'entrée, le compte repart sur la
//! sortie, en JSON. L'heure d'envoi voyage dans le son lui-même : le retard se lit donc à l'arrivée, sur la même horloge.
#![allow(clippy::unwrap_used, clippy::expect_used)]
use aelyra_voiced::session::Session;
use aelyra_wire::*;
use serde::Deserialize;
use std::{net::SocketAddr, sync::Arc, time::Duration};
use tokio::{
    net::UdpSocket,
    sync::Barrier,
    time::{Instant, MissedTickBehavior, interval_at, sleep_until, timeout},
};

#[derive(Deserialize)]
struct Seat {
    seat: u32,
    key: String,
}
#[derive(Deserialize)]
struct Person {
    seat: u32,
    key: String,
    epoch: u64,
    /// Le rang de son serveur de zone.
    post: usize,
    x: f32,
    y: f32,
    talks: bool,
    channel: String,
}
#[derive(Deserialize)]
struct Plan {
    relay: SocketAddr,
    seconds: f64,
    posts: Vec<Seat>,
    people: Vec<Person>,
    /// Faux paquets par seconde, envoyés par quelqu'un qui veut gêner.
    junk: u64,
}

const LOCAL: SocketAddr = SocketAddr::new(std::net::IpAddr::V4(std::net::Ipv4Addr::LOCALHOST), 0);
const SLICE: Duration = Duration::from_millis(20);
/// Un paquet Opus de soixante octets, soit 24 kb/s : le budget de design/data/voice.json.
const OPUS: usize = 60;
const BINS: usize = 5000;

/// Ce qu'une personne a reçu : retards par dixième de milliseconde, tranches, paquets et octets.
struct Tally {
    late: Vec<u32>,
    clips: u64,
    packets: u64,
    bytes: u64,
    sent: u64,
}
impl Tally {
    fn new() -> Self {
        Self { late: vec![0; BINS + 1], clips: 0, packets: 0, bytes: 0, sent: 0 }
    }
    fn add(&mut self, other: &Tally) {
        self.late.iter_mut().zip(&other.late).for_each(|(a, b)| *a += b);
        self.clips += other.clips;
        self.packets += other.packets;
        self.bytes += other.bytes;
        self.sent += other.sent;
    }
    fn at(&self, part: f64) -> f64 {
        let mut left = (self.clips as f64 * part) as u64;
        for (i, n) in self.late.iter().enumerate() {
            if left < u64::from(*n) {
                return i as f64 / 10.0;
            }
            left -= u64::from(*n);
        }
        0.0
    }
}

fn key(hex: &str) -> [u8; 32] {
    std::array::from_fn(|i| u8::from_str_radix(&hex[2 * i..2 * i + 2], 16).unwrap())
}
async fn dial(relay: SocketAddr) -> UdpSocket {
    let socket = UdpSocket::bind(LOCAL).await.unwrap();
    socket.connect(relay).await.unwrap();
    socket
}
async fn send(socket: &UdpSocket, session: &mut Session, msg: &impl Wire) {
    let mut packet = Vec::with_capacity(300);
    assert!(session.seal(msg, &mut packet));
    let _ = socket.send(&packet).await;
}

/// Le temps d'un essai : la mesure commence une seconde après les premiers mots, et finit avec eux.
#[derive(Clone, Copy)]
struct Span {
    zero: Instant,
    from: Instant,
    to: Instant,
}

async fn live(plan: Arc<Plan>, n: usize, gate: Arc<Barrier>, clock: Arc<tokio::sync::OnceCell<Span>>) -> Tally {
    let me = &plan.people[n];
    let channel = VoiceChannel::ALL.into_iter().find(|c| c.name() == me.channel).unwrap();
    let (socket, mut session, mut got, mut buf) = (dial(plan.relay).await, Session::game(&key(&me.key), me.seat, false).unwrap(), Tally::new(), vec![0; 2048]);
    let mut token = 0;
    loop {
        send(&socket, &mut session, &TalkUp::Pulse { t: 0, token, ears: 7 }).await;
        let Ok(Ok(size)) = timeout(Duration::from_millis(500), socket.recv(&mut buf)).await else { continue };
        match session.open(&mut buf[..size]).ok().and_then(|clear| TalkDown::decode(clear).ok()) {
            Some(TalkDown::Check { token: asked }) => token = asked,
            Some(TalkDown::Pulse { .. }) => break,
            _ => {}
        }
    }
    gate.wait().await;
    let span = *clock
        .get_or_init(|| async {
            let zero = Instant::now() + Duration::from_millis(600); // la zone a dit où est chacun
            Span { zero, from: zero + Duration::from_secs(1), to: zero + Duration::from_secs_f64(plan.seconds) }
        })
        .await;
    let phase = SLICE * (n as u32 * 7 % 20) / 20;
    let (mut slice, mut pulse) = (interval_at(span.zero + phase, SLICE), interval_at(span.zero + phase * 9, Duration::from_secs(if me.talks { 1 } else { 5 })));
    slice.set_missed_tick_behavior(MissedTickBehavior::Burst);
    let mut at = 0u16;
    let end = sleep_until(span.to + Duration::from_millis(300));
    tokio::pin!(end);
    loop {
        tokio::select! {
            () = &mut end => return got,
            size = socket.recv(&mut buf) => {
                let Ok(size) = size else { continue };
                let now = Instant::now();
                let Ok(clear) = session.open(&mut buf[..size]) else { continue };
                let clips = match TalkDown::decode(clear) {
                    Ok(TalkDown::Mix { clips, .. }) => clips,
                    Ok(TalkDown::Check { token: asked }) => {
                        token = asked; // sans réponse, le relais croirait cette adresse morte
                        send(&socket, &mut session, &TalkUp::Pulse { t: 1, token, ears: 7 }).await;
                        continue;
                    }
                    _ => continue,
                };
                if now >= span.from && now < span.to {
                    got.packets += 1;
                    got.bytes += size as u64 + 28; // avec les en-têtes IP et UDP
                }
                for clip in clips.iter().filter(|c| c.opus.len() == OPUS) {
                    let then = span.zero + Duration::from_micros(u64::from_le_bytes(clip.opus[1..9].try_into().unwrap()));
                    if then >= span.from && then < span.to {
                        got.clips += 1;
                        got.late[(now.saturating_duration_since(then).as_micros() as usize / 100).min(BINS)] += 1;
                    }
                }
            }
            _ = slice.tick(), if me.talks => {
                let now = Instant::now();
                if now >= span.to { continue }
                let mut opus = vec![0x55; OPUS];
                opus[0] = 0x48;
                opus[1..9].copy_from_slice(&(now.saturating_duration_since(span.zero).as_micros() as u64).to_le_bytes());
                at = at.wrapping_add(1);
                got.sent += u64::from(now >= span.from);
                send(&socket, &mut session, &TalkUp::Sound { at, channel, mode: VoiceMode::Speech, end: false, opus, before: vec![] }).await;
            }
            _ = pulse.tick() => send(&socket, &mut session, &TalkUp::Pulse { t: 1, token, ears: 7 }).await,
        }
    }
}

/// Un serveur de zone : il dit quatre fois par seconde où sont les siens.
async fn zone(plan: Arc<Plan>, n: usize) {
    let Seat { seat, key: secret } = &plan.posts[n];
    let (socket, mut session, mut token, mut buf) = (dial(plan.relay).await, Session::game(&key(secret), *seat, true).unwrap(), 0, vec![0; 2048]);
    let rows: Vec<_> = plan.people.iter().filter(|p| p.post == n).map(|p| VoiceSpot { epoch: p.epoch, x: p.x, y: p.y, z: 0.0 }).collect();
    let mut turn = tokio::time::interval(Duration::from_millis(250));
    loop {
        tokio::select! {
            _ = turn.tick() => {
                send(&socket, &mut session, &PostUp::Pulse { token }).await;
                for rows in rows.chunks(56) {
                    send(&socket, &mut session, &PostUp::Spots { sees: false, rows: rows.to_vec() }).await;
                }
            }
            size = socket.recv(&mut buf) => {
                let Ok(size) = size else { continue };
                if let Some(PostDown::Check { token: asked }) = session.open(&mut buf[..size]).ok().and_then(|c| PostDown::decode(c).ok()) {
                    token = asked;
                }
            }
        }
    }
}

/// Quelqu'un qui n'a aucune place : du bruit, des places inventées, puis la vraie place d'une personne sous un faux sceau.
async fn nuisance(plan: Arc<Plan>) {
    let socket = dial(plan.relay).await;
    let mut turn = tokio::time::interval(Duration::from_millis(2));
    let mut n = 0u64;
    loop {
        turn.tick().await;
        for _ in 0..plan.junk / 500 {
            n = n.wrapping_add(1);
            let mut packet: Vec<u8> = (0..110u64).map(|i| (n.wrapping_mul(0x9e37_79b9_7f4a_7c15) >> (i % 57)) as u8).collect();
            if !n.is_multiple_of(3) {
                let seat = if n % 3 == 1 { n as u32 | 1 << 31 } else { plan.people[n as usize % plan.people.len()].seat };
                packet[0] = 1;
                packet[1..5].copy_from_slice(&seat.to_le_bytes());
                packet[5..9].copy_from_slice(&(n as u32 | 1 << 20).to_le_bytes());
            }
            let _ = socket.send(&packet).await;
        }
    }
}

#[tokio::main(flavor = "multi_thread", worker_threads = 2)]
async fn main() {
    let plan: Arc<Plan> = Arc::new(serde_json::from_reader(std::io::stdin()).unwrap());
    for n in 0..plan.posts.len() {
        tokio::spawn(zone(plan.clone(), n));
    }
    let (gate, clock) = (Arc::new(Barrier::new(plan.people.len() + 1)), Arc::new(tokio::sync::OnceCell::new()));
    let people: Vec<_> = (0..plan.people.len()).map(|n| tokio::spawn(live(plan.clone(), n, gate.clone(), clock.clone()))).collect();
    gate.wait().await;
    println!("{{\"ready\":true}}"); // le relais se mesure à partir d'ici
    if plan.junk > 0 {
        tokio::spawn(nuisance(plan.clone()));
    }
    let mut all = Tally::new();
    for p in people {
        all.add(&p.await.unwrap());
    }
    let seconds = plan.seconds - 1.0;
    println!(
        "{{\"sent\":{},\"clips\":{},\"packets_s\":{:.0},\"mbit_s\":{:.2},\"p50_ms\":{},\"p99_ms\":{},\"p999_ms\":{},\"worst_ms\":{}}}",
        all.sent,
        all.clips,
        all.packets as f64 / seconds,
        all.bytes as f64 * 8.0 / 1e6 / seconds,
        all.at(0.5),
        all.at(0.99),
        all.at(0.999),
        all.late.iter().rposition(|n| *n > 0).unwrap_or(0) as f64 / 10.0
    );
}
