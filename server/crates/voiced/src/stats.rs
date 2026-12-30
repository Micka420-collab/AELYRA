//! Santé et mesures, en HTTP, sur la machine elle-même et nulle part ailleurs. Des nombres : aucun nom, aucune adresse.
//!
//! ```text
//! GET /sante     200 quand le Royaume est là, 503 sinon
//! GET /mesures   pour Prometheus
//! ```
use crate::desk::Desk;
use aelyra_realmd::stats::{Count, Spread};
use std::{
    fmt::Write,
    sync::{Arc, Mutex},
    time::Duration,
};
use tokio::{
    io::{AsyncReadExt, AsyncWriteExt},
    net::{TcpListener, TcpStream},
    time::{sleep, timeout},
};

#[derive(Default)]
pub struct Stats {
    pub packets_in: Count,
    pub bytes_in: Count,
    pub packets_out: Count,
    pub bytes_out: Count,
    /// Paquets que le système n'a pas pris : tampon plein, ou réseau injoignable.
    pub unsent: Count,
    pub round: Spread,
    /// Le reste, réécrit de temps en temps par le fil du relais.
    pub world: Mutex<(bool, String)>,
}

impl Stats {
    pub fn note(&self, desk: &Desk) {
        let (relay, up) = (&desk.station().relay, desk.station().on_air());
        let mut out = String::with_capacity(2048);
        let mut row = |name: &str, help: &str, kind: &str, rows: &[(&str, u64)]| {
            let _ = writeln!(out, "# HELP aelyra_voice_{name} {help}\n# TYPE aelyra_voice_{name} {kind}");
            for (label, n) in rows {
                let _ = writeln!(out, "aelyra_voice_{name}{label} {n}");
            }
        };
        row("link_up", "1 quand le Royaume répond", "gauge", &[("", up as u64)]);
        row("people", "Personnes qui ont une place", "gauge", &[("", relay.people() as u64)]);
        row("talking", "Phrases en cours", "gauge", &[("", relay.talking() as u64)]);
        let (r, u, t) = (desk.refused, desk.unsent, relay.tally);
        let refused = [
            ("{why=\"shape\"}", r.shape),
            ("{why=\"unknown\"}", r.unknown),
            ("{why=\"seal\"}", r.seal),
            ("{why=\"replay\"}", r.replay),
            ("{why=\"flood\"}", r.flood),
            ("{why=\"garbled\"}", r.garbled),
            ("{why=\"held\"}", t.held),
            ("{why=\"odd\"}", t.odd),
        ];
        row("refused", "Paquets, puis tranches de voix, ignorés", "counter", &refused);
        row("unaddressed", "Paquets retenus faute d’adresse prouvée", "counter", &[("", u.nowhere)]);
        row("broken", "Messages impossibles à sceller, toujours zéro", "counter", &[("", u.broken)]);
        row("sounds", "Tranches de voix reçues", "counter", &[("", t.sounds)]);
        row("clips", "Tranches de voix remises, une par personne qui l’entend", "counter", &[("", t.clips)]);
        row("phrases", "Phrases commencées", "counter", &[("", t.phrases)]);
        *self.world.lock().unwrap_or_else(|e| e.into_inner()) = (up, out);
    }

    fn render(&self) -> String {
        let mut out = String::with_capacity(4096);
        for (name, help, c) in [
            ("packets_in", "Paquets reçus", &self.packets_in),
            ("bytes_in", "Octets reçus", &self.bytes_in),
            ("packets_out", "Paquets envoyés", &self.packets_out),
            ("bytes_out", "Octets envoyés", &self.bytes_out),
            ("unsent", "Paquets que le système n’a pas pris", &self.unsent),
        ] {
            let _ = writeln!(out, "# HELP aelyra_voice_{name} {help}\n# TYPE aelyra_voice_{name} counter\naelyra_voice_{name} {}", c.get());
        }
        self.round.write("aelyra_voice_round_seconds", "Tout lire, tout décider, tout envoyer", &mut out);
        out + &self.world.lock().unwrap_or_else(|e| e.into_inner()).1
    }
}

pub async fn listen(listener: TcpListener, stats: Arc<Stats>) {
    let turns = Arc::new(tokio::sync::Semaphore::new(16));
    loop {
        let Ok((tcp, _)) = listener.accept().await else {
            sleep(Duration::from_millis(50)).await;
            continue;
        };
        let Ok(turn) = turns.clone().acquire_owned().await else { return };
        let stats = stats.clone();
        tokio::spawn(async move {
            let _turn = turn;
            let _ = timeout(Duration::from_secs(5), one(tcp, &stats)).await;
        });
    }
}
async fn one(mut tcp: TcpStream, stats: &Stats) {
    let (mut buf, mut part) = (vec![], [0; 1024]);
    while !buf.windows(4).any(|w| w == b"\r\n\r\n") {
        match tcp.read(&mut part).await {
            Ok(n) if n > 0 && buf.len() + n <= 8192 => buf.extend_from_slice(&part[..n]),
            _ => return,
        }
    }
    let line = buf.split(|b| *b == b'\r').next().unwrap_or_default();
    let (code, text) = match line {
        b"GET /mesures HTTP/1.1" | b"GET /metrics HTTP/1.1" | b"GET /mesures HTTP/1.0" => (200, stats.render()),
        b"GET /sante HTTP/1.1" | b"GET /sante HTTP/1.0" => {
            if stats.world.lock().unwrap_or_else(|e| e.into_inner()).0 {
                (200, "ouvert\n".into())
            } else {
                (503, "le Royaume n’est pas là\n".into())
            }
        }
        _ => (404, "rien ici\n".into()),
    };
    let head = format!("HTTP/1.1 {code} -\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n", text.len());
    let _ = tcp.write_all(&[head.as_bytes(), text.as_bytes()].concat()).await;
    let _ = tcp.shutdown().await;
}
