//! Mesures et commandes de l'équipe, en HTTP, sur la machine elle-même et nulle part ailleurs.
//!
//! ```text
//! GET  /sante                      200 quand le monde peut accueillir des joueurs, 503 sinon, avec la raison
//! GET  /mesures                    pour Prometheus
//! POST /annonce    {"text": …}
//! POST /vidage     {"zone": …, "on": true}   404 si ce serveur de zone n'est pas connu
//! POST /expulsion  {"who": "c:…" ou "@compte", "hours": …}   200 une fois la décision sur le disque
//! POST /ordre      {"command": "first.annul", "args": […]}    409 avec la raison si le grand livre refuse
//! ```
//!
//! Les commandes demandent l'en-tête « Authorization: Bearer <jeton> » ; le jeton est dans `admin.key`.
use crate::{
    core::{Line, Msg},
    keys,
    stats::{Stats, World},
};
use aelyra_realm::Event;
use aelyra_wire::Value;
use serde_json::Value as Json;
use std::{
    net::IpAddr,
    sync::{Arc, atomic::Ordering::Relaxed},
    time::Duration,
};
use tokio::{
    io::{AsyncReadExt, AsyncWriteExt},
    net::{TcpListener, TcpStream},
    sync::oneshot,
    time::timeout,
};

const LIMIT: usize = 16 * 1024;
/// Une question tient en un paquet, sur la même machine : qui met plus d'une seconde à la poser ne la pose pas.
const ASKING: Duration = Duration::from_secs(1);
/// Le Royaume répond en microsecondes. S'il lui faut plus que cela, il ne tourne plus.
const ALIVE: Duration = Duration::from_secs(2);
/// Le disque aussi a une limite, plus large : il a pu refuser un premier essai.
const DURABLE: Duration = Duration::from_secs(5);
/// Le Royaume dit de lui-même, en huit secondes au plus, que le grand livre s'est tu.
const DECIDED: Duration = Duration::from_secs(15);

pub async fn listen(listener: TcpListener, line: Line, stats: Arc<Stats>, token: Vec<u8>) {
    let shared = Arc::new((line, stats, token));
    let turns = Arc::new(tokio::sync::Semaphore::new(32));
    loop {
        let Ok((mut tcp, _)) = listener.accept().await else {
            tokio::time::sleep(Duration::from_millis(50)).await;
            continue;
        };
        let Ok(turn) = turns.clone().acquire_owned().await else { return };
        let shared = shared.clone();
        tokio::spawn(async move {
            let _turn = turn;
            let Ok(Some(r)) = timeout(ASKING, read(&mut tcp)).await else { return };
            let (code, text) = answer(r, &shared.0, &shared.1, &shared.2).await;
            let head = format!("HTTP/1.1 {code} -\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: {}\r\nConnection: close\r\n\r\n", text.len());
            let say = async {
                tcp.write_all(&[head.as_bytes(), text.as_bytes()].concat()).await?;
                tcp.shutdown().await
            };
            let _ = timeout(ASKING, say).await;
        });
    }
}

struct Request {
    verb: String,
    path: String,
    host: String,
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
    let (mut token, mut size, mut host) = (None, 0usize, String::new());
    for line in lines {
        let (name, value) = line.split_once(':')?;
        match name.to_ascii_lowercase().as_str() {
            "authorization" => token = value.trim().strip_prefix("Bearer ").map(str::to_owned),
            "content-length" => size = value.trim().parse().ok().filter(|n| *n <= LIMIT)?,
            "host" => host = value.trim().to_owned(),
            _ => {}
        }
    }
    let mut body = buf.split_off(head + 4);
    while body.len() < size {
        let n = tcp.read(&mut part).await.ok().filter(|n| *n > 0)?;
        body.extend_from_slice(&part[..n]);
    }
    body.truncate(size);
    Some(Request { verb, path, host, token, body })
}
/// Une page web ouverte sur cette machine peut viser 127.0.0.1 sous un nom à elle. Ce nom la trahit.
fn local(host: &str) -> bool {
    let name = match host.strip_prefix('[') {
        Some(v6) => v6.split(']').next().unwrap_or_default(),
        None => host.split(':').next().unwrap_or_default(),
    };
    name.eq_ignore_ascii_case("localhost") || name.parse::<IpAddr>().is_ok_and(|ip| ip.is_loopback())
}

async fn world(line: &Line) -> Option<World> {
    let (to, from) = oneshot::channel();
    let ask = async {
        line.send(Msg::World { to }).await;
        from.await.ok()
    };
    timeout(ALIVE, ask).await.ok().flatten()
}

async fn answer(r: Request, line: &Line, stats: &Stats, token: &[u8]) -> (u16, String) {
    if !local(&r.host) {
        return (403, "cette adresse ne répond qu’à la machine elle-même\n".into());
    }
    match (r.verb.as_str(), r.path.as_str()) {
        ("GET", "/mesures" | "/metrics") => {
            let world = world(line).await;
            let answers = format!("# HELP aelyra_answers vaut 1 quand le fil du Royaume répond\n# TYPE aelyra_answers gauge\naelyra_answers {}\n", world.is_some() as u8);
            (200, stats.render() + &answers + &world.map(|w| w.text).unwrap_or_default())
        }
        ("GET", "/sante") => {
            let Some(w) = world(line).await else { return (503, "le Royaume ne répond pas\n".into()) };
            let disk = !stats.disk_refuses.load(Relaxed);
            let all = [
                (w.awake, "il attend encore des serveurs de zone d’avant son redémarrage"),
                (w.zones > 0, "aucun serveur de zone n’est prêt"),
                (w.ledger, "le grand livre n’est pas relié"),
                (disk, "le disque refuse les écritures"),
            ];
            let wrong: Vec<&str> = all.iter().filter(|(ok, _)| !ok).map(|(_, why)| *why).collect();
            if wrong.is_empty() { (200, "ouvert\n".into()) } else { (503, format!("{}\n", wrong.join(" ; "))) }
        }
        ("POST", path) => {
            if !r.token.is_some_and(|t| same(t.as_bytes(), token)) {
                return (401, "jeton refusé\n".into());
            }
            let event = match command(path, &r.body, crate::clock::wall() as u64) {
                Ok(event) => event,
                Err(why) => return (400, format!("{why}\n")),
            };
            let (no, wait) = match event {
                Event::Order { .. } => (409, DECIDED),
                _ => (404, DURABLE),
            };
            let (done, told) = oneshot::channel();
            let order = async {
                line.send(Msg::Order { event, done, note: format!("{path} {}", String::from_utf8_lossy(&r.body)) }).await;
                told.await
            };
            match timeout(wait, order).await {
                Ok(Ok(Ok(()))) => (200, "fait\n".into()),
                Ok(Ok(Err(why))) => (no, format!("{why}\n")),
                Ok(Err(_)) => (503, "le Royaume s’arrête : rien n’est sûr, redis-le au prochain\n".into()),
                Err(_) => (503, "pas encore sur le disque : un redémarrage l’oublierait. Redis-le quand /sante va mieux\n".into()),
            }
        }
        _ => (404, "rien ici\n".into()),
    }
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
            let known = |w: &String| w.strip_prefix('@').map_or_else(|| keys::good_who(w), keys::good_account);
            let who = text("who").filter(known).ok_or("« who » manque : c:… pour un personnage, @… pour un compte")?;
            let hours = j["hours"].as_f64().filter(|h| (0.0..=24.0 * 365.0).contains(h)).ok_or("« hours » manque : de 0 à 8760")?;
            Ok(Event::Expel { who, until: now + (hours * 3_600_000.0) as u64 })
        }
        "/ordre" => {
            let word = |c: &String| c.len() <= 32 && c.bytes().all(|b| b.is_ascii_lowercase() || b == b'.');
            let command = text("command").filter(word).ok_or("« command » manque")?;
            let args = j["args"].as_array().and_then(|all| all.iter().map(plain).collect());
            Ok(Event::Order { ask: 0, command, args: args.filter(|a: &Vec<_>| a.len() <= 8).ok_or("« args » manque : huit textes ou nombres au plus")? })
        }
        _ => Err("commande inconnue"),
    }
}
fn plain(j: &Json) -> Option<Value> {
    match j {
        Json::String(t) => Some(Value::Text(t.clone())),
        Json::Number(n) => n.as_i64().map(Value::Int),
        Json::Bool(b) => Some(Value::Bool(*b)),
        _ => None,
    }
}

#[cfg(test)]
#[allow(clippy::unwrap_used, clippy::expect_used, clippy::panic, clippy::type_complexity)]
mod tests {
    use super::*;
    use crate::core::Post;
    use std::{net::SocketAddr, time::Instant};
    use tokio::sync::mpsc;

    #[test]
    fn une_commande_mal_formee_est_refusee_avec_sa_raison() {
        const WHO: &str = "« who » manque : c:… pour un personnage, @… pour un compte";
        for (path, body, why) in [
            ("/annonce", "", "corps JSON attendu"),
            ("/annonce", "{}", "« text » manque"),
            ("/vidage", r#"{"zone":"../z","on":true}"#, "« zone » manque"),
            ("/vidage", r#"{"zone":"z1"}"#, "« on » manque : true ou false"),
            ("/expulsion", r#"{"who":"lisane","hours":1}"#, WHO),
            ("/expulsion", r#"{"who":"@","hours":1}"#, WHO),
            ("/expulsion", r#"{"who":"@a b","hours":1}"#, WHO),
            ("/expulsion", r#"{"who":"c:lisane","hours":-1}"#, "« hours » manque : de 0 à 8760"),
            ("/ordre", r#"{"args":[]}"#, "« command » manque"),
            ("/ordre", r#"{"command":"first.annul"}"#, "« args » manque : huit textes ou nombres au plus"),
            ("/ordre", r#"{"command":"first.annul","args":[{}]}"#, "« args » manque : huit textes ou nombres au plus"),
            ("/ordre", r#"{"command":"Tout\nEffacer","args":[]}"#, "« command » manque"),
            ("/tout-effacer", "{}", "commande inconnue"),
        ] {
            assert_eq!(command(path, body.as_bytes(), 0).err(), Some(why), "{path} {body}");
        }
        assert!(matches!(command("/expulsion", br#"{"who":"c:lisane","hours":0.5}"#, 1000), Ok(Event::Expel { who, until: 1_801_000 }) if who == "c:lisane"));
        assert!(matches!(command("/expulsion", br#"{"who":"@compte-7","hours":1}"#, 0), Ok(Event::Expel { who, .. }) if who == "@compte-7"));
        assert!(matches!(command("/vidage", br#"{"zone":"z1","on":false}"#, 0), Ok(Event::Drain { on: false, .. })));
        let Ok(Event::Order { command: word, args, .. }) = command("/ordre", br#"{"command":"first.annul","args":["d",3,true]}"#, 0) else { panic!() };
        assert_eq!((word.as_str(), args), ("first.annul", vec![Value::Text("d".into()), Value::Int(3), Value::Bool(true)]));
        assert!(same(b"abc", b"abc") && !same(b"abc", b"abd") && !same(b"", b"abc"));
    }

    #[test]
    fn une_page_web_ne_parle_pas_a_l_equipe() {
        for host in ["127.0.0.1", "127.0.0.1:7103", "localhost:9000", "LOCALHOST", "[::1]:7103", "[::1]"] {
            assert!(local(host), "{host}");
        }
        for host in ["", "royaume.exemple:7103", "127.0.0.1.exemple", "localhost.exemple:7103", "10.0.0.4:7103", "[2001:db8::1]:7103", "exemple@127.0.0.1:x"] {
            assert!(!local(host), "{host}");
        }
    }

    /// Un Royaume dont le fil est figé : sa file accepte, et personne n'y répond.
    async fn frozen() -> (SocketAddr, mpsc::Receiver<Post>) {
        let (to, from) = mpsc::channel(8);
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let at = listener.local_addr().unwrap();
        tokio::spawn(listen(listener, Line(to), Arc::default(), b"jeton".to_vec()));
        (at, from)
    }
    async fn http(at: SocketAddr, request: &str) -> String {
        let mut tcp = TcpStream::connect(at).await.unwrap();
        tcp.write_all(request.as_bytes()).await.unwrap();
        let mut text = String::new();
        timeout(Duration::from_secs(8), tcp.read_to_string(&mut text)).await.unwrap().unwrap();
        text
    }

    #[tokio::test]
    async fn un_royaume_fige_ne_passe_pas_pour_un_royaume_en_bonne_sante() {
        let (at, _from) = frozen().await;
        let get = |path: &str| format!("GET {path} HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n");
        let post = "POST /expulsion HTTP/1.1\r\nHost: localhost\r\nAuthorization: Bearer jeton\r\nContent-Length: 24\r\n\r\n{\"who\":\"c:p1\",\"hours\":1}";
        let (health, numbers) = (get("/sante"), get("/mesures"));
        let (health, numbers, order) = tokio::join!(http(at, &health), http(at, &numbers), http(at, post));
        assert!(health.starts_with("HTTP/1.1 503") && health.contains("ne répond pas"), "{health}");
        assert!(numbers.contains("aelyra_answers 0") && !numbers.contains("aelyra_awake"), "rien de périmé ne doit passer pour vrai : {numbers}");
        assert!(order.starts_with("HTTP/1.1 503") && order.contains("pas encore sur le disque"), "{order}");
    }

    #[tokio::test]
    async fn qui_ne_pose_pas_sa_question_ne_bloque_pas_les_autres() {
        let (at, mut from) = frozen().await;
        tokio::spawn(async move {
            while let Some(post) = from.recv().await {
                drop(post); // le Royaume tourne, mais refuse de répondre : la réponse vient tout de suite
            }
        });
        let mut mute = vec![];
        for _ in 0..64 {
            mute.push(TcpStream::connect(at).await.unwrap());
        }
        let start = Instant::now();
        assert!(http(at, "GET /sante HTTP/1.1\r\nHost: localhost\r\n\r\n").await.starts_with("HTTP/1.1 503"));
        assert!(start.elapsed() < Duration::from_millis(3500), "{:?}", start.elapsed());
        assert!(http(at, "GET /sante HTTP/1.1\r\n\r\n").await.starts_with("HTTP/1.1 403"), "sans « Host »");
    }
}
