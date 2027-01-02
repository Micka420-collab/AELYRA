//! La chaîne entière sur de vraies connexions : Royaume chiffré, grand livre, serveur de zone, relais, et des jeux en UDP.
#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]
use aelyra_realmd::{
    config::Listen,
    dial::{Dial, Trust},
    keys::{self, Issuer},
};
use aelyra_voiced::{Server, config::Config, session::Session, start};
use aelyra_wire::*;
use std::{
    collections::BTreeMap,
    net::SocketAddr,
    path::{Path, PathBuf},
    sync::{Arc, Mutex},
    time::{Duration, Instant},
};
use tokio::{
    io::{AsyncReadExt, AsyncWriteExt},
    net::{TcpStream, UdpSocket},
    time::{sleep, timeout},
};

const LOCAL: SocketAddr = SocketAddr::new(std::net::IpAddr::V4(std::net::Ipv4Addr::LOCALHOST), 0);
const ALL: VoiceOpen = VoiceOpen { near: true, party: true, guild: true };

fn design() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../design/data")
}
fn now() -> u64 {
    aelyra_realmd::clock::wall() as u64
}
async fn soon<T>(f: impl Future<Output = T>) -> T {
    timeout(Duration::from_secs(20), f).await.expect("trop long")
}

struct Home {
    dir: PathBuf,
    issuer: Issuer,
    trust: Trust,
}
impl Drop for Home {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.dir);
    }
}
impl Home {
    fn new() -> Self {
        let dir = std::env::temp_dir().join(format!("aelyra-voix-{}", keys::hex(&keys::random::<8>().unwrap())));
        std::fs::create_dir_all(dir.join("keys")).unwrap();
        let (private, public) = keys::new_issuer().unwrap();
        std::fs::write(dir.join("passports.pub"), keys::hex(&public)).unwrap();
        for (role, id) in [(Role::Zone, "z1"), (Role::Ledger, "livre"), (Role::Voice, "voix")] {
            keys::write_secret(&keys::key_path(&dir.join("keys"), role, id), &keys::random::<32>().unwrap()).unwrap();
        }
        let made = rcgen::generate_simple_self_signed(vec!["royaume.essai".to_owned()]).unwrap();
        std::fs::write(dir.join("cert.pem"), made.cert.pem()).unwrap();
        std::fs::write(dir.join("key.pem"), made.signing_key.serialize_pem()).unwrap();
        let mut roots = rustls::RootCertStore::empty();
        roots.add(made.cert.der().clone()).unwrap();
        Self { issuer: Issuer::new(&private).unwrap(), trust: Trust::new(roots, "royaume.essai").unwrap(), dir }
    }
    /// `services` : le port déjà connu du relais, quand ce Royaume en remplace un autre.
    async fn realm(&self, services: SocketAddr) -> aelyra_realmd::Server {
        let listen = |address| Listen { address, cert: Some(self.dir.join("cert.pem")), key: Some(self.dir.join("key.pem")) };
        let config = aelyra_realmd::config::Config {
            design: design(),
            data: self.dir.join("data"),
            keys: self.dir.join("keys"),
            passports: self.dir.join("passports.pub"),
            players: listen(LOCAL),
            services: listen(services),
            admin: LOCAL,
        };
        aelyra_realmd::start(config).await.unwrap()
    }
    fn config(&self, realm: SocketAddr) -> Config {
        Config {
            realm: realm.to_string(),
            name: "royaume.essai".into(),
            ca: Some(self.dir.join("cert.pem")),
            id: "voix".into(),
            keys: self.dir.join("keys"),
            design: design(),
            listen: LOCAL,
            address: "voix.dehors:7100".into(),
            inner: Some("voix.dedans:7100".into()),
            admin: LOCAL,
        }
    }
    async fn service(&self, realm: &aelyra_realmd::Server, role: Role, id: &str) -> Dial {
        let key = keys::service_key(&self.dir.join("keys"), role, id).unwrap();
        Dial::service(realm.services, Some(&self.trust), role, id, &key).await.unwrap()
    }
}

/// Une place chez le relais : une prise UDP, et la clé donnée par le Royaume.
struct Line {
    socket: UdpSocket,
    session: Session,
    token: u64,
}
impl Line {
    /// L'adresse annoncée est celle du dehors : ici, on va droit au relais.
    async fn open(seat: u32, key: &[u8; 32], relay: SocketAddr, post: bool) -> Self {
        let socket = UdpSocket::bind(LOCAL).await.unwrap();
        socket.connect(relay).await.unwrap();
        Self { socket, session: Session::game(key, seat, post).unwrap(), token: 0 }
    }
    async fn send(&mut self, msg: &impl Wire) {
        let mut packet = vec![];
        assert!(self.session.seal(msg, &mut packet));
        let _ = self.socket.send(&packet).await; // un relais arrêté refuse le paquet : c'est à l'essai de le voir au silence
    }
    /// Prouve son adresse au relais. Il apprend cette place du Royaume, parfois un peu après nous : comme le vrai jeu, on insiste.
    async fn call(&mut self) {
        soon(async {
            loop {
                let token = self.token;
                self.send(&TalkUp::Pulse { t: 0, token, ears: 7 }).await;
                match self.read(Duration::from_millis(100)).await {
                    Some(TalkDown::Check { token }) => self.token = token,
                    Some(TalkDown::Pulse { .. }) => return,
                    _ => {}
                }
            }
        })
        .await;
    }
    async fn read<T: Wire>(&mut self, wait: Duration) -> Option<T> {
        let mut packet = [0; 2048];
        loop {
            let n = timeout(wait, self.socket.recv(&mut packet)).await.ok()?.ok()?;
            if let Ok(clear) = self.session.open(&mut packet[..n]) {
                return Some(T::decode(clear).unwrap());
            }
        }
    }
}

/// Ce que partagent l'essai et son serveur de zone.
#[derive(Default)]
struct Land {
    /// Où est chacun, sur une ligne.
    at: BTreeMap<String, f32>,
    ties: BTreeMap<String, Bonds>,
    /// La place de ce serveur chez le relais.
    voice: Option<u32>,
}
/// Un serveur de zone qui accepte tout ce qu'on lui confie, et dit au relais où sont ceux qui ont ouvert leur voix.
async fn zone(mut dial: Dial, relay: SocketAddr, land: Arc<Mutex<Land>>) {
    let here =
        ZoneUp::Here { contract: CONTRACT, boot: now(), past: vec![], address: "127.0.0.1".into(), port: 7001, slots: 12, regions: vec![], scenes: vec![], people: 0 };
    dial.send(&here).await.unwrap();
    let mut epochs: BTreeMap<String, u64> = BTreeMap::new();
    let mut line: Option<Line> = None;
    let mut turn = tokio::time::interval(Duration::from_millis(50));
    loop {
        let msg = tokio::select! {
            msg = dial.hear::<ZoneDown>() => msg,
            _ = turn.tick() => {
                let Some(line) = &mut line else { continue };
                while let Some(PostDown::Check { token }) = line.read(Duration::from_millis(1)).await {
                    line.token = token;
                }
                let token = line.token;
                line.send(&PostUp::Pulse { token }).await;
                let rows: Vec<_> = {
                    let land = land.lock().unwrap();
                    let aired = epochs.iter().filter(|(who, _)| land.ties.get(*who).is_some_and(|t| t.voice));
                    aired.map(|(who, epoch)| VoiceSpot { epoch: *epoch, x: land.at.get(who).copied().unwrap_or(0.0), y: 0.0, z: 0.0 }).collect()
                };
                if !rows.is_empty() {
                    line.send(&PostUp::Spots { sees: false, rows }).await;
                }
                continue;
            }
        };
        let answers = match msg {
            None => return,
            Some(ZoneDown::Open { scene, .. }) => vec![ZoneUp::Opened { scene }],
            Some(ZoneDown::Expect { who, epoch, ties, .. }) => {
                epochs.insert(who.clone(), epoch);
                land.lock().unwrap().ties.insert(who.clone(), ties);
                vec![ZoneUp::Ready { who: who.clone(), epoch }, ZoneUp::Arrived { who, epoch }]
            }
            Some(ZoneDown::Ties { who, ties }) => {
                land.lock().unwrap().ties.insert(who, ties);
                vec![]
            }
            Some(ZoneDown::Voice { seat, key, address, port }) => {
                assert_eq!((address.as_str(), port), ("voix.dedans", 7100), "un serveur de zone reste dans la maison");
                line = Some(Line::open(seat, &key, relay, true).await);
                land.lock().unwrap().voice = Some(seat);
                vec![]
            }
            Some(ZoneDown::Voiceless) => {
                line = None;
                land.lock().unwrap().voice = None;
                vec![]
            }
            Some(ZoneDown::Beat { .. }) => vec![],
            Some(_) => vec![ZoneUp::Beat { n: 0, tick_p95_us: 0, players: 0 }],
        };
        for msg in answers {
            dial.send(&msg).await.unwrap();
        }
    }
}

/// Une personne : sa connexion au Royaume, puis sa place chez le relais.
struct Player {
    n: u32,
    dial: Dial,
    line: Option<Line>,
    at: u16,
    names: BTreeMap<u8, VoiceName>,
}
impl Player {
    async fn enter(home: &Home, realm: &aelyra_realmd::Server, n: u32) -> Self {
        let passport = home.issuer.passport(&format!("compte-{n}"), now() + 60_000).unwrap();
        let dial = Dial::player(realm.players, Some(&home.trust), passport).await.unwrap();
        let mut p = Self { n, dial, line: None, at: 0, names: BTreeMap::new() };
        p.dial.send(&ClientUp::Enter { who: format!("c:p{n}") }).await.unwrap();
        p.until(|m| matches!(m, ClientDown::Playing { .. })).await;
        p.until(|m| matches!(m, ClientDown::Seat { .. })).await;
        p
    }
    async fn until(&mut self, want: impl Fn(&ClientDown) -> bool) -> ClientDown {
        soon(async {
            loop {
                let m = self.dial.hear::<ClientDown>().await.expect("connexion fermée trop tôt");
                assert!(!matches!(m, ClientDown::Closed { .. } | ClientDown::Refused { .. }), "{m:?}");
                if want(&m) {
                    return m;
                }
            }
        })
        .await
    }
    /// Montre son permis, prouve son adresse, et peut parler.
    async fn tune(&mut self, home: &Home, relay: SocketAddr) -> [u8; 32] {
        let permit = home.issuer.permit(&format!("compte-{}", self.n), ALL, now(), now() + 3_600_000).unwrap();
        self.dial.send(&ClientUp::Voice { permit }).await.unwrap();
        let ClientDown::Voice { seat, key, address, port } = self.until(|m| matches!(m, ClientDown::Voice { .. })).await else { panic!() };
        assert_eq!((address.as_str(), port), ("voix.dehors", 7100));
        self.line.insert(Line::open(seat, &key, relay, false).await).call().await;
        key
    }
    async fn say(&mut self, channel: VoiceChannel, mark: u8, end: bool) {
        self.at += 1;
        let opus = [vec![0x48], vec![mark; 59]].concat();
        let msg = TalkUp::Sound { at: self.at, channel, mode: VoiceMode::Speech, end, opus, before: vec![] };
        self.line.as_mut().unwrap().send(&msg).await;
    }
    /// Les voix reçues pendant ce temps : de qui, et la marque de leur son.
    async fn listen(&mut self, wait: Duration) -> Vec<(String, u8)> {
        let (end, mut got) = (Instant::now() + wait, vec![]);
        while let Some(left) = end.checked_duration_since(Instant::now()) {
            let Some(msg) = self.line.as_mut().unwrap().read(left).await else { break };
            if let TalkDown::Mix { clips, names } = msg {
                self.names.extend(names.into_iter().map(|n| (n.voice, n)));
                got.extend(clips.iter().filter(|c| c.gain > 0).filter_map(|c| Some((self.names[&c.voice].who.clone(), *c.opus.get(1)?))));
            }
        }
        got
    }
}

async fn http(at: SocketAddr, path: &str) -> String {
    let mut tcp = TcpStream::connect(at).await.unwrap();
    tcp.write_all(format!("GET {path} HTTP/1.1\r\n\r\n").as_bytes()).await.unwrap();
    let mut text = String::new();
    soon(tcp.read_to_string(&mut text)).await.unwrap();
    text
}
async fn healthy(relay: &Server, want: bool) {
    let code = if want { "HTTP/1.1 200" } else { "HTTP/1.1 503" };
    soon(async {
        while !http(relay.admin, "/sante").await.starts_with(code) {
            sleep(Duration::from_millis(50)).await;
        }
    })
    .await;
}
fn shut(n: u32, blocked: &[u32]) -> LedgerUp {
    LedgerUp::Shut { who: format!("c:p{n}"), muted: vec![], blocked: blocked.iter().map(|n| format!("compte-{n}")).collect(), voice: true, foes: false, silent_ms: 0 }
}

/// Royaume, grand livre et serveur de zone, puis `n` personnes dans le monde. Le relais s'ajoute à côté.
struct World {
    realm: aelyra_realmd::Server,
    ledger: Dial,
    land: Arc<Mutex<Land>>,
}
impl World {
    async fn open(home: &Home, realm: aelyra_realmd::Server, relay: &Server) -> Self {
        let mut ledger = home.service(&realm, Role::Ledger, "livre").await;
        let Some(LedgerDown::Hello { birth, .. }) = soon(ledger.hear()).await else { panic!() };
        ledger.send(&LedgerUp::Here { contract: CONTRACT, boot: birth, past: vec![] }).await.unwrap();
        let land = Arc::new(Mutex::new(Land::default()));
        tokio::spawn(zone(home.service(&realm, Role::Zone, "z1").await, relay.voice, land.clone()));
        Self { realm, ledger, land }
    }
    /// Le grand livre reconnaît ce personnage à ce compte, et dit que sa voix est ouverte.
    async fn ledger_says_yes(ledger: &mut Dial, n: u32) {
        soon(async {
            loop {
                let Some(LedgerDown::Pick { n: ask, account, who }) = ledger.hear().await else { continue };
                assert_eq!((account.as_str(), who.as_str()), (format!("compte-{n}").as_str(), format!("c:p{n}").as_str()));
                let [body, school, voie] = ["blade", "blade", "yin"].map(String::from);
                let hero = Hero { name: format!("Joueur {n}"), body, school, voie, look: vec![], level: 10, seen: Value::Null };
                ledger.send(&LedgerUp::Hero { who, account, hero }).await.unwrap();
                ledger.send(&LedgerUp::Did { n: ask, ok: true, result: Value::Null, why: String::new() }).await.unwrap();
                return ledger.send(&shut(n, &[])).await.unwrap();
            }
        })
        .await;
    }
    async fn player(&mut self, home: &Home, n: u32, x: f32) -> Player {
        self.land.lock().unwrap().at.insert(format!("c:p{n}"), x);
        let (p, ()) = tokio::join!(Player::enter(home, &self.realm, n), Self::ledger_says_yes(&mut self.ledger, n));
        p
    }
}

#[tokio::test(flavor = "multi_thread")]
async fn du_permis_aux_oreilles_puis_jusqu_au_blocage() {
    let home = Home::new();
    let realm = home.realm(LOCAL).await;
    let relay = start(home.config(realm.services)).await.unwrap();
    healthy(&relay, true).await;
    let mut w = World::open(&home, realm, &relay).await;
    let (mut ana, mut bob, mut cyr) = (w.player(&home, 1, 0.0).await, w.player(&home, 2, 2.0).await, w.player(&home, 3, 40.0).await);
    for p in [&mut ana, &mut bob, &mut cyr] {
        p.tune(&home, relay.voice).await;
    }
    // Ana parle jusqu'à ce que la zone ait dit où est chacun, puis on écoute vraiment.
    soon(async {
        loop {
            ana.say(VoiceChannel::Near, 1, true).await;
            if !bob.listen(Duration::from_millis(60)).await.is_empty() {
                return;
            }
        }
    })
    .await;
    let mut late = vec![];
    for mark in 10..60 {
        let start = Instant::now();
        ana.say(VoiceChannel::Near, mark, mark == 59).await;
        loop {
            match bob.line.as_mut().unwrap().read(Duration::from_millis(500)).await.expect("une tranche perdue sur la même machine") {
                TalkDown::Mix { clips, .. } if clips.iter().any(|c| c.opus.get(1) == Some(&mark)) => break,
                _ => {}
            }
        }
        late.push(start.elapsed());
        sleep(Duration::from_millis(20)).await;
    }
    late.sort();
    println!("traversée du relais, sur la même machine : {:?} au milieu, {:?} au pire de 50", late[25], late[49]);
    assert!(late[25] < Duration::from_millis(40));
    assert!(cyr.listen(Duration::from_millis(100)).await.is_empty(), "à quarante mètres, rien");

    // Le reçu que bob a reçu suffit au Royaume pour croire son signalement.
    let name = bob.names.values().find(|n| n.who == "c:p1").unwrap().clone();
    let args = vec![Value::Text(name.who), Value::Int(name.at_ms as i64), Value::Text("near".into()), Value::Text(keys::hex(&name.proof))];
    let act = ClientUp::Act { key: "0:signaler".into(), command: "voice.report".into(), args };
    bob.dial.send(&act).await.unwrap();
    let n = soon(async {
        loop {
            if let Some(LedgerDown::Act { n, command, args, recall, .. }) = w.ledger.hear().await {
                assert_eq!((command.as_str(), args.len(), recall), ("voice.report", 2, false), "le grand livre ne reçoit que qui et quand");
                return n;
            }
        }
    })
    .await;
    w.ledger.send(&LedgerUp::Did { n, ok: true, result: Value::Bool(false), why: String::new() }).await.unwrap();
    bob.until(|m| matches!(m, ClientDown::Done { ok: true, result: Value::Null, .. })).await;

    // Bob bloque ana. Le temps qu'il faut au monde entier pour obéir, sur la même machine.
    let start = Instant::now();
    w.ledger.send(&shut(2, &[1])).await.unwrap();
    let mut last = start;
    for mark in 100..150 {
        ana.say(VoiceChannel::Near, mark, false).await;
        if bob.listen(Duration::from_millis(20)).await.iter().any(|(_, m)| *m == mark) {
            last = Instant::now();
        }
    }
    println!("blocage obéi en {:?} au plus", last - start);
    assert!(last - start < Duration::from_millis(500));

    let measures = http(relay.admin, "/mesures").await;
    for want in ["aelyra_voice_link_up 1", "aelyra_voice_people 3", "aelyra_voice_broken 0", "aelyra_voice_unsent 0", "aelyra_voice_round_seconds_count"] {
        assert!(measures.contains(want), "{want}\n{measures}");
    }
    assert!(!measures.contains("c:p") && !measures.contains("Joueur") && !measures.contains("127.0.0.1"), "ni nom, ni adresse");
    relay.stop().await;
    w.realm.stop().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn un_relais_arrete_le_dit_a_chacun_et_le_suivant_donne_des_cles_neuves() {
    let home = Home::new();
    let realm = home.realm(LOCAL).await;
    let relay = start(home.config(realm.services)).await.unwrap();
    let mut w = World::open(&home, realm, &relay).await;
    let mut ana = w.player(&home, 1, 0.0).await;
    let first = ana.tune(&home, relay.voice).await;
    let start_at = Instant::now();
    relay.stop().await;
    assert!(start_at.elapsed() < Duration::from_secs(1), "l’arrêt a pris {:?}", start_at.elapsed());
    ana.until(|m| matches!(m, ClientDown::Voiceless { why: VoiceOff::Away })).await;
    soon(async {
        while w.land.lock().unwrap().voice.is_some() {
            sleep(Duration::from_millis(10)).await
        }
    })
    .await;

    let relay = start(home.config(w.realm.services)).await.unwrap();
    // Sans rien redemander, elle reçoit une place dès que le relais revient.
    let ClientDown::Voice { seat, key, .. } = ana.until(|m| matches!(m, ClientDown::Voice { .. })).await else { panic!() };
    assert_ne!(key, first);
    Line::open(seat, &key, relay.voice, false).await.call().await;
    relay.stop().await;
    w.realm.stop().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn sans_royaume_le_relais_ne_sert_personne_puis_il_le_retrouve_seul() {
    let home = Home::new();
    let realm = home.realm(LOCAL).await;
    let services = realm.services;
    let relay = start(home.config(services)).await.unwrap();
    let mut w = World::open(&home, realm, &relay).await;
    let mut ana = w.player(&home, 1, 0.0).await;
    ana.tune(&home, relay.voice).await;
    w.realm.stop().await;
    healthy(&relay, false).await;
    let line = ana.line.as_mut().unwrap();
    let token = line.token;
    line.send(&TalkUp::Pulse { t: 0, token, ears: 7 }).await;
    assert!(line.read::<TalkDown>(Duration::from_millis(200)).await.is_none(), "sa place est fermée");
    // Le Royaume revient au même endroit. Personne ne touche au relais.
    let realm = home.realm(services).await;
    healthy(&relay, true).await;
    relay.stop().await;
    realm.stop().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn une_mauvaise_cle_ou_un_faux_royaume_n_ouvre_rien() {
    let home = Home::new();
    let realm = home.realm(LOCAL).await;
    // Une clé que ce Royaume ne connaît pas : le lien ne s'ouvre jamais.
    let mut config = home.config(realm.services);
    config.keys = home.dir.join("ailleurs");
    let why = start(config.clone()).await.err().expect("sans clé, il ne démarre pas");
    assert!(why.contains("voice-voix.key"), "{why}");
    std::fs::create_dir_all(&config.keys).unwrap();
    keys::write_secret(&keys::key_path(&config.keys, Role::Voice, "voix"), &[7; 32]).unwrap();
    let relay = start(config).await.unwrap();
    sleep(Duration::from_millis(1500)).await;
    healthy(&relay, false).await;
    assert!(realm.stats.bad_key.get() >= 1);
    relay.stop().await;
    // Un Royaume dont le certificat est signé par quelqu'un d'autre : le relais ne lui dit pas même son nom.
    let other = Home::new();
    let mut config = home.config(realm.services);
    config.ca = Some(other.dir.join("cert.pem"));
    let (relay, tried) = (start(config).await.unwrap(), realm.stats.bad_key.get());
    sleep(Duration::from_millis(1500)).await;
    healthy(&relay, false).await;
    assert_eq!(realm.stats.bad_key.get(), tried);
    relay.stop().await;
    realm.stop().await;
}
