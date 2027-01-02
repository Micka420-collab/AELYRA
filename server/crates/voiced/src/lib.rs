//! Le relais vocal en service : une prise UDP, le lien avec le Royaume, et l'heure. Les décisions sont dans `aelyra-voice`.
//!
//! Un seul fil tient le relais. Il lit ce qui arrive, décide, envoie, et n'attend jamais personne : une voix en retard ne vaut plus
//! rien, un paquet que le système ne prend pas tout de suite est perdu, et compté. Rien n'est écrit sur le disque.
pub mod config;
pub mod desk;
pub mod link;
pub mod session;
pub mod stats;

use aelyra_realmd::{clock::wall, keys};
use aelyra_voice::{Input, Ms, rules::Rules};
use config::Config;
use desk::{Desk, Errand};
use link::News;
use socket2::{Domain, Protocol, Socket, Type};
use std::{
    net::{SocketAddr, UdpSocket},
    sync::Arc,
    time::{Duration, Instant},
};
use tokio::{
    net::TcpListener,
    sync::mpsc::{Receiver, Sender, channel},
};

/// Paquets lus d'affilée avant de regarder ce que dit le Royaume.
const BATCH: usize = 256;
/// Tampon demandé au système, dans chaque sens : une seconde de voix pour des centaines de personnes.
const BUFFER: usize = 4 << 20;
/// Les mesures se réécrivent à ce rythme.
const NOTE: Duration = Duration::from_millis(500);

pub struct Server {
    pub voice: SocketAddr,
    pub admin: SocketAddr,
    pub stats: Arc<stats::Stats>,
    /// Tampons vraiment obtenus du système, à la réception puis à l'envoi.
    pub buffers: (usize, usize),
    relay: Option<std::thread::JoinHandle<()>>,
    tasks: Vec<tokio::task::JoinHandle<()>>,
}

/// Une ligne sur la vie du relais. Jamais un nom, jamais une adresse.
pub fn journal(line: &str) {
    eprintln!("{line}");
}

fn socket(at: SocketAddr) -> Result<(UdpSocket, (usize, usize)), String> {
    let open = || -> std::io::Result<_> {
        let s = Socket::new(Domain::for_address(at), Type::DGRAM, Some(Protocol::UDP))?;
        if at.is_ipv6() {
            s.set_only_v6(false)?; // une seule prise pour IPv4 et IPv6
        }
        let _ = (s.set_recv_buffer_size(BUFFER), s.set_send_buffer_size(BUFFER)); // moins si la machine ne le permet pas
        s.bind(&at.into())?;
        s.set_nonblocking(true)?;
        let got = (s.recv_buffer_size()?, s.send_buffer_size()?);
        Ok((s.into(), got))
    };
    open().map_err(|e| format!("{at} : {e}"))
}

/// Ouvre tout, puis rend la main. Une donnée, une clé ou un réglage douteux empêche de démarrer.
pub async fn start(config: Config) -> Result<Server, String> {
    let card = config.card(wall() as u64)?;
    let rules = Rules::read(&config.design)?;
    let trust = link::trust(&config)?;
    keys::service_key(&config.keys, aelyra_wire::Role::Voice, &config.id)?;
    let (voice, buffers) = socket(config.listen)?;
    let admin = TcpListener::bind(config.admin).await.map_err(|e| format!("{} : {e}", config.admin))?;
    let (at_voice, at_admin) = (voice.local_addr().map_err(|e| e.to_string())?, admin.local_addr().map_err(|e| e.to_string())?);

    let stats = Arc::new(stats::Stats::default());
    let desk = Desk::new(rules, card, keys::random()?);
    stats.note(&desk);
    let (to, news) = channel(1024);
    let runtime = tokio::runtime::Builder::new_current_thread().enable_all().build().map_err(|e| e.to_string())?;
    let counts = stats.clone();
    let relay = std::thread::Builder::new().name("relais".into()).spawn(move || {
        if let Err(why) = runtime.block_on(run(desk, voice, news, counts)) {
            journal(&format!("le relais s’arrête : {why}"));
        }
    });
    let relay = relay.map_err(|e| e.to_string())?;
    let tasks = vec![tokio::spawn(link::keep(config, trust, to, journal)), tokio::spawn(stats::listen(admin, stats.clone()))];
    Ok(Server { voice: at_voice, admin: at_admin, stats, buffers, relay: Some(relay), tasks })
}

impl Server {
    /// Arrêt propre : le lien se ferme, et le Royaume le dit aussitôt à chacun. Il n'y a rien à sauvegarder.
    pub async fn stop(mut self) {
        self.tasks.iter().for_each(|t| t.abort());
        for t in self.tasks.drain(..) {
            let _ = t.await; // le fil du relais s'arrête quand plus personne ne peut lui donner de nouvelles
        }
        if let Some(relay) = self.relay.take() {
            let _ = tokio::task::spawn_blocking(move || relay.join()).await;
        }
    }
    /// Se termine si le fil du relais s'arrête, ce qui n'arrive que s'il a échoué.
    pub async fn failed(&self) {
        while self.relay.as_ref().is_some_and(|r| !r.is_finished()) {
            tokio::time::sleep(Duration::from_millis(200)).await;
        }
    }
}

async fn run(mut desk: Desk, voice: UdpSocket, mut news: Receiver<News>, stats: Arc<stats::Stats>) -> std::io::Result<()> {
    let start = Instant::now();
    let now = || start.elapsed().as_millis() as Ms;
    let readable = tokio::net::UdpSocket::from_std(voice.try_clone()?)?;
    let mut send = |to: SocketAddr, bytes: &[u8]| match voice.send_to(bytes, to) {
        Ok(_) => {
            stats.packets_out.one();
            stats.bytes_out.add(bytes.len() as u64);
        }
        Err(_) => stats.unsent.one(),
    };
    let mut line: Option<Sender<Errand>> = None;
    let (mut packet, mut noted) = ([0; 2048], Instant::now());
    loop {
        let due = desk.deadline().map_or(NOTE, |at| Duration::from_millis(at.saturating_sub(now()))).min(NOTE);
        // Le Royaume d'abord : un blocage dit avant une voix vaut pour elle.
        let mut first = tokio::select! {
            biased;
            said = news.recv() => match said {
                Some(said) => Some(said),
                None => return Ok(()),
            },
            ready = readable.readable() => { ready?; None }
            () = tokio::time::sleep(due) => None,
        };
        let round = Instant::now();
        while let Some(said) = first.take().or_else(|| news.try_recv().ok()) {
            let input = match said {
                News::Up(to) => {
                    line = Some(to);
                    Input::Up
                }
                News::Heard(msg) => Input::Realm(*msg),
                News::Down => {
                    line = None;
                    Input::Down
                }
            };
            desk.input(now(), input, &mut send);
            pass(&mut desk, &mut line);
        }
        for _ in 0..BATCH {
            match readable.try_recv_from(&mut packet) {
                Ok((n, from)) => {
                    stats.packets_in.one();
                    stats.bytes_in.add(n as u64);
                    desk.packet(now(), from, &mut packet[..n], &mut send);
                }
                Err(e) if e.kind() == std::io::ErrorKind::WouldBlock => break,
                Err(_) => continue, // un refus d'un paquet passé, rapporté par le réseau : il ne dit rien du suivant
            }
        }
        desk.input(now(), Input::Tick, &mut send);
        pass(&mut desk, &mut line);
        stats.round.add(round.elapsed());
        if noted.elapsed() >= NOTE {
            noted = Instant::now();
            stats.note(&desk);
        }
    }
}
/// Transmet au Royaume. S'il ne lit plus, le lien se ferme : mieux vaut plus de voix que des droits périmés.
fn pass(desk: &mut Desk, line: &mut Option<Sender<Errand>>) {
    for errand in desk.errands() {
        let last = matches!(errand, Errand::HangUp { .. });
        if line.as_ref().is_some_and(|to| to.try_send(errand).is_err()) || last {
            *line = None;
        }
    }
}
