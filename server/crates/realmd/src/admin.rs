//! Mesures et commandes de l'équipe, en HTTP, sur la machine elle-même et nulle part ailleurs.
//!
//! ```text
//! GET  /sante                      200 quand le monde peut accueillir des joueurs, 503 sinon
//! GET  /mesures                    pour Prometheus
//! POST /annonce    {"text": …}
//! POST /vidage     {"zone": …, "on": true}   404 si ce serveur de zone n'est pas connu
//! POST /expulsion  {"who": …, "hours": …}
//! POST /voix       {"who": …, "hours": …}    coupe sa voix autour d'elle, 0 la rend ; la suite se lit dans les signaux
//! ```
//!
//! Les commandes demandent l'en-tête « Authorization: Bearer <jeton> » ; le jeton est dans `admin.key`.
use crate::{core::Line, keys, stats::Stats};
use aelyra_realm::Event;
use serde_json::Value as Json;
use std::{sync::Arc, time::Duration};
use tokio::{
    io::{AsyncReadExt, AsyncWriteExt},
    net::{TcpListener, TcpStream},
    time::timeout,
};

const LIMIT: usize = 16 * 1024;

pub async fn listen(listener: TcpListener, line: Line, stats: Arc<Stats>, token: Vec<u8>) {
    let shared = Arc::new((line, stats, token));
    let turns = Arc::new(tokio::sync::Semaphore::new(32));
    loop {
        let Ok((tcp, _)) = listener.accept().await else {
            tokio::time::sleep(Duration::from_millis(50)).await;
            continue;
        };
        let Ok(turn) = turns.clone().acquire_owned().await else { return };
        let shared = shared.clone();
        tokio::spawn(async move {
            let _turn = turn;
            let _ = timeout(Duration::from_secs(5), one(tcp, &shared.0, &shared.1, &shared.2)).await;
        });
    }
}

struct Request {
    verb: String,
    path: String,
    token: Option<String>,
    body: Vec<u8>,
}
async fn read(tcp: &mut TcpStream) -> Option<Request> {
    let (mut buf, mut part) = (vec![], [0; 2048]);
    let head = loop {
        if let Some(at) = buf.windows(4).position(|w| w == b"\r\n\r\n") {
            break at;
        }
        let n = tcp.read(&mut part).await.ok().filter(|n| *n > 0 && buf.len() + n <= LIMIT)?;
        buf.extend_from_slice(&part[..n]);
    };
    let text = std::str::from_utf8(&buf[..head]).ok()?;
    let mut lines = text.split("\r\n");
    let mut first = lines.next()?.split(' ');
    let (verb, path) = (first.next()?.to_owned(), first.next()?.to_owned());
    let (mut token, mut size) = (None, 0usize);
    for line in lines {
        let (name, value) = line.split_once(':')?;
        match name.to_ascii_lowercase().as_str() {
            "authorization" => token = value.trim().strip_prefix("Bearer ").map(str::to_owned),
            "content-length" => size = value.trim().parse().ok().filter(|n| *n <= LIMIT)?,
            _ => {}
        }
    }
    let mut body = buf.split_off(head + 4);
    while body.len() < size {
        let n = tcp.read(&mut part).await.ok().filter(|n| *n > 0)?;
        body.extend_from_slice(&part[..n]);
    }
    body.truncate(size);
    Some(Request { verb, path, token, body })
}

async fn one(mut tcp: TcpStream, line: &Line, stats: &Stats, token: &[u8]) {
    let Some(r) = read(&mut tcp).await else { return };
    let (code, text) = match (r.verb.as_str(), r.path.as_str()) {
        ("GET", "/mesures" | "/metrics") => (200, stats.render()),
        ("GET", "/sante") => {
            let world = world(stats);
            let says = |what: &str| world.lines().any(|l| l == what);
            let (awake, zone) = (says("aelyra_awake 1"), world.lines().any(|l| l.starts_with("aelyra_zone_up{") && l.ends_with(" 1")));
            if awake && zone && says("aelyra_ledger_up 1") {
                (200, "ouvert\n".into())
            } else {
                (503, format!("réveillé {awake}, une zone prête {zone}, grand livre {}\n", says("aelyra_ledger_up 1")))
            }
        }
        ("POST", path) => {
            if !r.token.is_some_and(|t| same(t.as_bytes(), token)) {
                (401, "jeton refusé\n".into())
            } else {
                match command(path, &r.body, crate::clock::wall() as u64) {
                    // Une faute de frappe dirait « fait », et quelqu'un arrêterait un serveur encore plein.
                    Ok(Event::Drain { zone, .. }) if !world(stats).contains(&format!("aelyra_zone_up{{zone=\"{zone}\"}}")) => (404, "serveur de zone inconnu\n".into()),
                    Ok(Event::Quiet { .. }) if !world(stats).lines().any(|l| l == "aelyra_ledger_up 1") => (503, "le grand livre est absent\n".into()),
                    Ok(event) => (if line.event(event).await { 200 } else { 503 }, "fait\n".into()),
                    Err(why) => (400, format!("{why}\n")),
                }
            }
        }
        _ => (404, "rien ici\n".into()),
    };
    let head = format!("HTTP/1.1 {code} -\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n", text.len());
    let _ = tcp.write_all(&[head.as_bytes(), text.as_bytes()].concat()).await;
    let _ = tcp.shutdown().await;
}
fn world(stats: &Stats) -> std::sync::MutexGuard<'_, String> {
    stats.world.lock().unwrap_or_else(|e| e.into_inner())
}
/// Compare deux jetons sans dire où ils diffèrent.
fn same(a: &[u8], b: &[u8]) -> bool {
    use aws_lc_rs::hmac;
    let key = hmac::Key::new(hmac::HMAC_SHA256, b"aelyra admin");
    hmac::verify(&key, a, hmac::sign(&key, b).as_ref()).is_ok()
}

fn command(path: &str, body: &[u8], now: u64) -> Result<Event, &'static str> {
    let j: Json = serde_json::from_slice(body).map_err(|_| "corps JSON attendu")?;
    let text = |key: &str| j[key].as_str().map(str::trim).filter(|t| !t.is_empty()).map(str::to_owned);
    match path {
        "/annonce" => Ok(Event::Announce { text: aelyra_realm::clean(&text("text").ok_or("« text » manque")?) }),
        "/vidage" => {
            let zone = text("zone").filter(|z| keys::good_id(z)).ok_or("« zone » manque")?;
            Ok(Event::Drain { zone, on: j["on"].as_bool().ok_or("« on » manque : true ou false")? })
        }
        "/expulsion" => {
            let who = text("who").filter(|w| keys::good_who(w)).ok_or("« who » manque : c:…")?;
            let hours = j["hours"].as_f64().filter(|h| (0.0..=24.0 * 365.0).contains(h)).ok_or("« hours » manque : de 0 à 8760")?;
            Ok(Event::Expel { who, until: now + (hours * 3_600_000.0) as u64 })
        }
        "/voix" => {
            let who = text("who").filter(|w| keys::good_who(w)).ok_or("« who » manque : c:…")?;
            let hours = j["hours"].as_u64().filter(|h| *h <= 720).ok_or("« hours » manque : de 0 à 720, sans virgule")?;
            Ok(Event::Quiet { who, hours: hours as u16 })
        }
        _ => Err("commande inconnue"),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn une_commande_mal_formee_est_refusee_avec_sa_raison() {
        for (path, body, why) in [
            ("/annonce", "", "corps JSON attendu"),
            ("/annonce", "{}", "« text » manque"),
            ("/vidage", r#"{"zone":"../z","on":true}"#, "« zone » manque"),
            ("/vidage", r#"{"zone":"z1"}"#, "« on » manque : true ou false"),
            ("/expulsion", r#"{"who":"lisane","hours":1}"#, "« who » manque : c:…"),
            ("/expulsion", r#"{"who":"c:lisane","hours":-1}"#, "« hours » manque : de 0 à 8760"),
            ("/voix", r#"{"who":"c:lisane","hours":0.5}"#, "« hours » manque : de 0 à 720, sans virgule"),
            ("/voix", r#"{"who":"c:lisane"}"#, "« hours » manque : de 0 à 720, sans virgule"),
            ("/tout-effacer", "{}", "commande inconnue"),
        ] {
            assert_eq!(command(path, body.as_bytes(), 0).err(), Some(why), "{path} {body}");
        }
        assert!(matches!(command("/expulsion", br#"{"who":"c:lisane","hours":0.5}"#, 1000), Ok(Event::Expel { who, until: 1_801_000 }) if who == "c:lisane"));
        assert!(matches!(command("/vidage", br#"{"zone":"z1","on":false}"#, 0), Ok(Event::Drain { on: false, .. })));
        assert!(matches!(command("/voix", br#"{"who":"c:lisane","hours":0}"#, 0), Ok(Event::Quiet { who, hours: 0 }) if who == "c:lisane"));
        assert!(same(b"abc", b"abc") && !same(b"abc", b"abd") && !same(b"", b"abc"));
    }
}
