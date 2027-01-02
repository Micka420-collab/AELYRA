//! Le vrai serveur, sur de vraies connexions : ce qu'un inconnu, un tricheur ou un service mal configuré peut tenter.
#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]
use aelyra_realmd::{
    Server,
    config::{Config, Listen},
    core::Line,
    dial::{Dial, Trust},
    gate::{self, Kind},
    keys::{self, Issuer, Side},
    start,
};
use aelyra_wire::*;
use futures_util::SinkExt;
use std::{
    net::SocketAddr,
    path::{Path, PathBuf},
    sync::{Arc, Mutex, atomic::AtomicU32, atomic::AtomicUsize},
    time::{Duration, Instant},
};
use tokio::{
    io::{AsyncReadExt, AsyncWriteExt},
    net::{TcpListener, TcpStream},
    sync::Semaphore,
    time::{sleep, timeout},
};
use tokio_tungstenite::tungstenite::Message;

const LOCAL: SocketAddr = SocketAddr::new(std::net::IpAddr::V4(std::net::Ipv4Addr::LOCALHOST), 0);

struct Home {
    dir: PathBuf,
    issuer: Issuer,
    cert: Option<(PathBuf, PathBuf)>,
}
impl Drop for Home {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.dir);
    }
}
impl Home {
    /// Un dossier neuf, avec les vraies données du jeu et des délais de porte raccourcis.
    fn new(change: &[(&str, &str)]) -> Self {
        let dir = std::env::temp_dir().join(format!("aelyra-portes-{}", keys::hex(&keys::random::<8>().unwrap())));
        std::fs::create_dir_all(dir.join("keys")).unwrap();
        std::fs::create_dir_all(dir.join("design/world")).unwrap();
        let real = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../design/data");
        for name in ["zones.json", "dungeons.json", "world/ronde.json"] {
            std::fs::copy(real.join(name), dir.join("design").join(name)).unwrap();
        }
        let mut net = std::fs::read_to_string(real.join("network.json")).unwrap();
        for (from, to) in change {
            assert_eq!(net.matches(from).count(), 1, "{from}");
            net = net.replace(from, to);
        }
        std::fs::write(dir.join("design/network.json"), net).unwrap();
        let (private, public) = keys::new_issuer().unwrap();
        std::fs::write(dir.join("passports.pub"), keys::hex(&public)).unwrap();
        Self { issuer: Issuer::new(&private).unwrap(), dir, cert: None }
    }
    fn config(&self) -> Config {
        let listen = || Listen { address: LOCAL, cert: self.cert.as_ref().map(|c| c.0.clone()), key: self.cert.as_ref().map(|c| c.1.clone()) };
        Config {
            design: self.dir.join("design"),
            data: self.dir.join("data"),
            keys: self.dir.join("keys"),
            passports: self.dir.join("passports.pub"),
            players: listen(),
            services: listen(),
            admin: LOCAL,
        }
    }
    /// Donne un certificat à ce serveur, et rend de quoi le reconnaître.
    fn certify(&mut self) -> (Trust, rustls::RootCertStore) {
        let made = rcgen::generate_simple_self_signed(vec!["royaume.essai".to_owned()]).unwrap();
        let (cert, key) = (self.dir.join("cert.pem"), self.dir.join("key.pem"));
        std::fs::write(&cert, made.cert.pem()).unwrap();
        std::fs::write(&key, made.signing_key.serialize_pem()).unwrap();
        self.cert = Some((cert, key));
        let mut roots = rustls::RootCertStore::empty();
        roots.add(made.cert.der().clone()).unwrap();
        (Trust::new(roots.clone(), "royaume.essai").unwrap(), roots)
    }
    async fn open(&self) -> Server {
        start(self.config()).await.unwrap()
    }
    fn passport(&self, n: u32) -> Vec<u8> {
        self.lasting(n, 60_000)
    }
    fn lasting(&self, n: u32, ms: u64) -> Vec<u8> {
        self.issuer.passport(&format!("compte-{n}"), now() + ms).unwrap()
    }
    fn key(&self, role: Role, id: &str) -> keys::Key {
        let key = keys::random().unwrap();
        keys::write_secret(&keys::key_path(&self.dir.join("keys"), role, id), &key).unwrap();
        key
    }
}
/// Un grand livre réduit à l'essentiel : le personnage « c:pN » appartient au compte « compte-N ».
async fn books(s: &Server, key: &keys::Key, past: Vec<u64>) -> u64 {
    let mut l = Dial::service(s.services, None, Role::Ledger, "books", key).await.unwrap();
    let Some(LedgerDown::Hello { birth, .. }) = soon(l.hear()).await else { panic!() };
    l.send(&LedgerUp::Here { contract: CONTRACT, boot: birth, past }).await.unwrap();
    tokio::spawn(async move {
        while let Some(msg) = l.hear::<LedgerDown>().await {
            let (n, ok) = match msg {
                LedgerDown::Pick { n, account, who } => {
                    let ok = account.strip_prefix("compte-") == who.strip_prefix("c:p");
                    if ok {
                        let hero = Hero {
                            name: format!("Héros de {account}"),
                            body: "blade".into(),
                            school: "blade".into(),
                            voie: "yin".into(),
                            look: vec![],
                            level: 1,
                            seen: Value::Null,
                        };
                        l.send(&LedgerUp::Hero { who, account, hero }).await.unwrap();
                    }
                    (n, ok)
                }
                LedgerDown::Act { n, .. } | LedgerDown::Fact { n, .. } | LedgerDown::Ask { n, .. } => (n, true),
                LedgerDown::Order { n, args, .. } => (n, args == [Value::Int(1)]),
                _ => continue,
            };
            let why = if ok { "" } else { "Non." };
            if l.send(&LedgerUp::Did { n, ok, result: Value::Null, why: why.into() }).await.is_err() {
                return;
            }
        }
    });
    birth
}
fn now() -> u64 {
    aelyra_realmd::clock::wall() as u64
}
async fn soon<T>(f: impl Future<Output = T>) -> T {
    timeout(Duration::from_secs(10), f).await.expect("trop long")
}
/// Lit jusqu'au message voulu.
async fn until(d: &mut Dial, want: impl Fn(&ClientDown) -> bool) -> ClientDown {
    soon(async {
        loop {
            let m = d.hear::<ClientDown>().await.expect("connexion fermée trop tôt");
            if want(&m) {
                return m;
            }
        }
    })
    .await
}
fn here(id: u16, boot: u64) -> ZoneUp {
    ZoneUp::Here { contract: CONTRACT, boot, past: vec![], address: "127.0.0.1".into(), port: 7000 + id, slots: 12, regions: vec![], scenes: vec![], people: 0 }
}
async fn http(at: SocketAddr, request: &str) -> String {
    let mut tcp = TcpStream::connect(at).await.unwrap();
    tcp.write_all(request.replacen("HTTP/1.1\r\n", "HTTP/1.1\r\nHost: 127.0.0.1\r\n", 1).as_bytes()).await.unwrap();
    let mut text = String::new();
    soon(tcp.read_to_string(&mut text)).await.unwrap();
    text
}

#[tokio::test(flavor = "multi_thread")]
async fn un_joueur_entre_et_une_seconde_connexion_remplace_la_premiere() {
    let home = Home::new(&[]);
    let s = home.open().await;
    let mut a = Dial::player(s.players, None, home.passport(1)).await.unwrap();
    let ClientDown::Welcome { server_ms, opened_ms } = soon(a.hear()).await.unwrap() else { panic!() };
    assert!(server_ms.abs_diff(now()) < 2000 && opened_ms <= server_ms);
    a.send(&ClientUp::Ping { t: 42 }).await.unwrap();
    assert!(matches!(until(&mut a, |m| matches!(m, ClientDown::Pong { .. })).await, ClientDown::Pong { t: 42, .. }));
    let mut b = Dial::player(s.players, None, home.passport(1)).await.unwrap();
    until(&mut b, |m| matches!(m, ClientDown::Welcome { .. })).await;
    until(&mut a, |m| matches!(m, ClientDown::Closed { why: End::Elsewhere, .. })).await;
    assert!(soon(a.hear::<ClientDown>()).await.is_none());
    // Une autre personne, elle, ne dérange pas celle qui est en place.
    let mut c = Dial::player(s.players, None, home.passport(2)).await.unwrap();
    until(&mut c, |m| matches!(m, ClientDown::Welcome { .. })).await;
    b.send(&ClientUp::Ping { t: 7 }).await.unwrap();
    until(&mut b, |m| matches!(m, ClientDown::Pong { t: 7, .. })).await;
    s.stop().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn les_mauvaises_entrees_sont_refusees_avec_la_bonne_raison() {
    let home = Home::new(&[("\"hello_ms\": 5000", "\"hello_ms\": 700")]);
    let s = home.open().await;
    let refused = async |first: Message| {
        let mut d = Dial::open(s.players, None).await.unwrap();
        d.ws.send(first).await.unwrap();
        soon(d.hear::<ClientDown>()).await
    };
    let hello = |contract, passport| Message::binary(ClientUp::Hello { contract, passport }.encode().unwrap());
    assert!(matches!(refused(hello(CONTRACT ^ 1, home.passport(1))).await, Some(ClientDown::Closed { why: End::Contract, .. })));
    assert!(matches!(refused(hello(CONTRACT, vec![0; 200])).await, Some(ClientDown::Closed { why: End::Passport, .. })));
    let old = home.issuer.passport("a", now() - 1).unwrap();
    assert!(matches!(refused(hello(CONTRACT, old)).await, Some(ClientDown::Closed { why: End::Passport, .. })));
    let forged = Issuer::new(&keys::new_issuer().unwrap().0).unwrap().passport("a", now() + 9999).unwrap();
    assert!(matches!(refused(hello(CONTRACT, forged)).await, Some(ClientDown::Closed { why: End::Passport, .. })));
    assert!(matches!(refused(Message::binary(vec![255, 1, 2])).await, Some(ClientDown::Closed { why: End::Malformed, .. })));
    // Un autre message avant « hello » n'est pas écouté non plus.
    assert!(matches!(refused(Message::binary(ClientUp::Enter { who: "c:p1".into() }.encode().unwrap())).await, Some(ClientDown::Closed { why: End::Malformed, .. })));
    assert!(refused(Message::text("bonjour")).await.is_none());
    assert!(refused(Message::binary(vec![0; 9000])).await.is_none(), "trop gros");
    // Se taire, ou parler très lentement, ne retient pas une place.
    let mut mute = TcpStream::connect(s.players).await.unwrap();
    let mut slow = TcpStream::connect(s.players).await.unwrap();
    let start = std::time::Instant::now();
    let drip = async {
        while slow.write_all(b"G").await.is_ok() {
            sleep(Duration::from_millis(100)).await;
        }
    };
    let mut nothing = [0; 16];
    let (silent, ()) = soon(async { tokio::join!(mute.read(&mut nothing), drip) }).await;
    assert!(silent.map_or(true, |n| n == 0) && start.elapsed() < Duration::from_secs(3));
    // Tout cela n'a dérangé personne.
    let mut d = Dial::player(s.players, None, home.passport(1)).await.unwrap();
    until(&mut d, |m| matches!(m, ClientDown::Welcome { .. })).await;
    s.stop().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn un_message_illisible_ou_une_rafale_ferme_la_connexion_du_seul_fautif() {
    let home = Home::new(&[]);
    let s = home.open().await;
    let mut calm = Dial::player(s.players, None, home.passport(1)).await.unwrap();
    until(&mut calm, |m| matches!(m, ClientDown::Welcome { .. })).await;

    let mut bad = Dial::player(s.players, None, home.passport(2)).await.unwrap();
    until(&mut bad, |m| matches!(m, ClientDown::Welcome { .. })).await;
    let mut cut = ClientUp::Say { channel: Channel::Zone, to: String::new(), text: "bonjour".into() }.encode().unwrap();
    cut.pop();
    bad.ws.send(Message::binary(cut)).await.unwrap();
    until(&mut bad, |m| matches!(m, ClientDown::Closed { why: End::Malformed, .. })).await;

    // Deux façons d'inonder : des demandes que le Royaume compte, et des messages que la porte garde pour elle, mais compte aussi.
    let ping = ClientUp::Ping { t: 0 }.encode().unwrap();
    let hello = ClientUp::Hello { contract: CONTRACT, passport: vec![] }.encode().unwrap();
    for (n, flood) in [(3, ping), (4, hello)] {
        let mut noisy = Dial::player(s.players, None, home.passport(n)).await.unwrap();
        until(&mut noisy, |m| matches!(m, ClientDown::Welcome { .. })).await;
        for _ in 0..400 {
            if noisy.ws.send(Message::binary(flood.clone())).await.is_err() {
                break;
            }
        }
        let end = soon(async {
            let mut last = None;
            while let Some(m) = noisy.hear::<ClientDown>().await {
                last = Some(m);
            }
            last
        })
        .await;
        assert!(matches!(end, Some(ClientDown::Closed { why: End::Flood, .. })), "{end:?}");
    }

    // Quelqu'un qui parle encore pendant qu'on le coupe entend quand même pourquoi : sa connexion n'est pas tranchée.
    let mut loud = Dial::player(s.players, None, home.passport(5)).await.unwrap();
    until(&mut loud, |m| matches!(m, ClientDown::Welcome { .. })).await;
    let ping = Message::binary(ClientUp::Ping { t: 0 }.encode().unwrap());
    for _ in 0..400 {
        loud.ws.send(ping.clone()).await.unwrap();
    }
    for _ in 0..20 {
        sleep(Duration::from_millis(50)).await;
        loud.ws.send(ping.clone()).await.expect("coupé avant d'avoir pu entendre la raison");
    }
    until(&mut loud, |m| matches!(m, ClientDown::Closed { why: End::Flood, .. })).await;

    calm.send(&ClientUp::Ping { t: 5 }).await.unwrap();
    until(&mut calm, |m| matches!(m, ClientDown::Pong { t: 5, .. })).await;
    assert!(s.stats.malformed.get() == 1 && s.stats.flooded.get() >= 1);
    s.stop().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn un_service_prouve_sa_cle_et_une_preuve_ne_sert_qu_une_fois() {
    let home = Home::new(&[]);
    let (z1, z2) = (home.key(Role::Zone, "z1"), home.key(Role::Zone, "z2"));
    let s = home.open().await;
    let mut d = Dial::service(s.services, None, Role::Zone, "z1", &z1).await.unwrap();
    assert!(matches!(soon(d.hear::<ZoneDown>()).await, Some(ZoneDown::Hello { contract: CONTRACT, .. })));
    // Mauvaise clé, clé d'un autre, autre rôle, service inconnu, nom qui sort du dossier.
    assert!(Dial::service(s.services, None, Role::Zone, "z1", &[0; 32]).await.is_err());
    assert!(Dial::service(s.services, None, Role::Zone, "z1", &z2).await.is_err());
    assert!(Dial::service(s.services, None, Role::Ledger, "z1", &z1).await.is_err());
    assert!(Dial::service(s.services, None, Role::Zone, "z9", &[0; 32]).await.is_err());
    assert!(Dial::service(s.services, None, Role::Zone, "../keys/zone-z1", &z1).await.is_err());
    // Une preuve enregistrée puis rejouée répond à une autre question : refusée.
    let mut one = Dial::open(s.services, None).await.unwrap();
    let Some(Gate::Challenge { nonce: q1 }) = soon(one.hear()).await else { panic!() };
    let (nonce, mac) = ([9; 32], keys::prove(&z1, Side::Service, Role::Zone, "z1", &q1, &[9; 32]));
    let mut two = Dial::open(s.services, None).await.unwrap();
    let Some(Gate::Challenge { nonce: q2 }) = soon(two.hear()).await else { panic!() };
    assert_ne!(q1, q2);
    two.send(&Gate::Proof { role: Role::Zone, id: "z1".into(), nonce, mac }).await.unwrap();
    assert!(soon(two.hear::<Gate>()).await.is_none());
    assert_eq!(s.stats.bad_key.get(), 6);
    // Rien de tout cela n'a pris la place du vrai serveur.
    d.send(&here(1, 1)).await.unwrap();
    d.send(&ZoneUp::Beat { n: 1, tick_p95_us: 0, players: 0 }).await.unwrap();
    soon(async { while !matches!(d.hear::<ZoneDown>().await.unwrap(), ZoneDown::Beat { n: 1, .. }) {} }).await;
    // Retirer la clé ferme la porte pour la prochaine fois.
    std::fs::remove_file(home.dir.join("keys/zone-z1.key")).unwrap();
    assert!(Dial::service(s.services, None, Role::Zone, "z1", &z1).await.is_err());
    s.stop().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn le_chiffrement_est_moderne_et_le_certificat_verifie() {
    let mut home = Home::new(&[]);
    let (trust, roots) = home.certify();
    let zone = home.key(Role::Zone, "z1");
    let s = home.open().await;
    let mut d = Dial::player(s.players, Some(&trust), home.passport(1)).await.unwrap();
    until(&mut d, |m| matches!(m, ClientDown::Welcome { .. })).await;
    // Un service garde son débit de service même chiffré : un gros message passe sans attendre.
    let mut z = Dial::service(s.services, Some(&trust), Role::Zone, "z1", &zone).await.unwrap();
    let hero = Hero { name: "Lisane".into(), body: "bow".into(), school: "bow".into(), voie: "yin".into(), look: vec![1; 64], level: 7, seen: Value::Null };
    let rows = (0..256)
        .map(|n| PersonRow {
            who: format!("c:q{n}"),
            owner: [1; 16],
            hero: hero.clone(),
            epoch: n + 1,
            scene: 0,
            deed: [0; 16],
            stage: Stage::Parked,
            zone: String::new(),
            ties: Bonds { party: 0, leads: false, guild: String::new(), party_open_ms: 0, guild_open_ms: 0, voice: false },
            dossier: Dossier { epoch: n + 1, rev: 1, state: vec![7; 16_000] },
        })
        .collect();
    let (mut list, start) = (here(1, 1), Instant::now());
    if let ZoneUp::Here { people, .. } = &mut list {
        *people = 256;
    }
    for msg in [list, ZoneUp::People { rows }, ZoneUp::Beat { n: 1, tick_p95_us: 0, players: 0 }] {
        z.send(&msg).await.unwrap();
    }
    soon(async { while !matches!(z.hear::<ZoneDown>().await.unwrap(), ZoneDown::Beat { .. }) {} }).await;
    assert!(start.elapsed() < Duration::from_secs(3), "{:?} pour quatre millions d'octets", start.elapsed());
    // Mauvais nom, ou certificat inconnu : le client n'envoie pas son passeport.
    assert!(Dial::open(s.players, Some(&Trust::new(roots, "ailleurs.essai").unwrap())).await.is_err());
    assert!(Dial::open(s.players, Some(&Trust::new(rustls::RootCertStore::empty(), "royaume.essai").unwrap())).await.is_err());
    // Un client sans chiffrement n'obtient rien.
    assert!(timeout(Duration::from_secs(8), Dial::open(s.players, None)).await.is_ok_and(|r| r.is_err()));
    // La version et l'échange de clé réellement négociés.
    let tcp = TcpStream::connect(s.players).await.unwrap();
    let tls = tokio_rustls::TlsConnector::from(trust.config.clone()).connect("royaume.essai".try_into().unwrap(), tcp).await.unwrap();
    let seen = tls.get_ref().1;
    assert_eq!(seen.protocol_version(), Some(rustls::ProtocolVersion::TLSv1_3));
    assert_eq!(seen.negotiated_key_exchange_group().map(|g| g.name()), Some(rustls::NamedGroup::X25519MLKEM768));
    s.stop().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn un_passeport_se_prolonge_et_finit() {
    let home = Home::new(&[]);
    let s = home.open().await;
    let enter = async |n: u32| {
        let mut d = Dial::player(s.players, None, home.lasting(n, 1500)).await.unwrap();
        until(&mut d, |m| matches!(m, ClientDown::Welcome { .. })).await;
        d
    };
    let (mut ends, mut lasts, mut steals) = (enter(1).await, enter(2).await, enter(3).await);
    let again = |passport| ClientUp::Hello { contract: CONTRACT, passport };
    lasts.send(&again(home.passport(2))).await.unwrap();
    // Le passeport d'un autre, valable et bien signé, ne prolonge rien et ne change pas qui parle.
    steals.send(&again(home.passport(2))).await.unwrap();
    until(&mut steals, |m| matches!(m, ClientDown::Refused { what, .. } if what == "hello")).await;
    // Redonner son passeport sans cesse ne fait pas travailler le serveur.
    lasts.send(&again(home.passport(2))).await.unwrap();
    until(&mut lasts, |m| matches!(m, ClientDown::Refused { what, why } if what == "hello" && why.contains("Trop vite"))).await;
    for d in [&mut ends, &mut steals] {
        until(d, |m| matches!(m, ClientDown::Closed { why: End::Passport, .. })).await;
    }
    sleep(Duration::from_millis(600)).await;
    lasts.send(&ClientUp::Ping { t: 9 }).await.unwrap();
    until(&mut lasts, |m| matches!(m, ClientDown::Pong { t: 9, .. })).await;
    assert_eq!(s.stats.bad_passport.get(), 1);
    s.stop().await;
}

/// « Une ruée laisse l'autre moitié des cœurs aux personnes déjà là » : tout calcul d'une poignée de main attend donc son tour.
#[tokio::test(flavor = "multi_thread")]
async fn aucun_calcul_de_poignee_de_main_ne_se_fait_hors_de_son_tour() {
    use rustls::crypto::aws_lc_rs::{
        default_provider,
        kx_group::{MLKEM768, X25519MLKEM768},
    };
    let made = rcgen::generate_simple_self_signed(vec!["royaume.essai".to_owned()]).unwrap();
    let mut roots = rustls::RootCertStore::empty();
    roots.add(made.cert.der().clone()).unwrap();
    let config = rustls::ServerConfig::builder_with_provider(Arc::new(default_provider()))
        .with_safe_default_protocol_versions()
        .unwrap()
        .with_no_client_auth()
        .with_single_cert(vec![made.cert.der().clone()], rustls::pki_types::PrivateKeyDer::Pkcs8(made.signing_key.serialize_der().into()))
        .unwrap();
    let (to, _inbox) = tokio::sync::mpsc::channel(64);
    let gate = Arc::new(gate::Gate {
        doors: aelyra_realmd::config::Doors::read(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../design/data")).unwrap(),
        line: Line(to),
        stats: Arc::default(),
        links: AtomicU32::new(1),
        greeting: Semaphore::new(1),
        passports: vec![0; 32],
        keys: PathBuf::new(),
        shares: Mutex::default(),
        live: AtomicUsize::new(0),
        grumbled: Mutex::default(),
    });
    let listener = TcpListener::bind(LOCAL).await.unwrap();
    let at = listener.local_addr().unwrap();
    tokio::spawn(gate::listen(gate.clone(), Kind::Players, listener, Some(Arc::new(config).into())));
    // Mène la poignée de main pas à pas. `second` est appelé juste avant d'envoyer un deuxième message.
    let shake = async |groups: Vec<&'static dyn rustls::crypto::SupportedKxGroup>, second: &mut dyn FnMut()| {
        let mut provider = default_provider();
        provider.kx_groups = groups;
        let config = rustls::ClientConfig::builder_with_provider(Arc::new(provider))
            .with_protocol_versions(&[&rustls::version::TLS13])
            .unwrap()
            .with_root_certificates(roots.clone())
            .with_no_client_auth();
        let mut c = rustls::ClientConnection::new(Arc::new(config), "royaume.essai".try_into().unwrap()).unwrap();
        let mut tcp = TcpStream::connect(at).await.unwrap();
        let (mut buf, mut flights) = (vec![0; 16384], 0);
        while c.is_handshaking() {
            let mut out = vec![];
            while c.wants_write() {
                c.write_tls(&mut out).unwrap();
            }
            if !out.is_empty() {
                flights += 1;
                if flights == 2 {
                    second();
                }
                tcp.write_all(&out).await.unwrap();
            }
            if !c.is_handshaking() {
                break;
            }
            match timeout(Duration::from_millis(1000), tcp.read(&mut buf)).await {
                Ok(Ok(n)) if n > 0 => c.read_tls(&mut &buf[..n]).unwrap(),
                _ => return false,
            };
            c.process_new_packets().unwrap();
        }
        true
    };
    assert!(shake(vec![X25519MLKEM768], &mut || ()).await, "le tour est rendu entre deux calculs");
    let turn = gate.greeting.acquire().await.unwrap();
    assert!(!shake(vec![X25519MLKEM768], &mut || ()).await, "tous les tours pris, le calcul attend");
    drop(turn);
    // Un client qui propose d'abord une clé que le serveur ne parle pas : c'est alors son second message qui coûte.
    let mut turn = None;
    let through = shake(vec![MLKEM768, X25519MLKEM768], &mut || turn = Some(gate.greeting.try_acquire().unwrap())).await;
    assert!(turn.is_some() && !through, "échange de clé et signature calculés alors que tous les tours étaient pris");
}

#[tokio::test(flavor = "multi_thread")]
async fn des_inconnus_muets_ne_retardent_personne() {
    let mut home = Home::new(&[("\"unknown\": 2000", "\"unknown\": 100"), ("\"per_address\": 64", "\"per_address\": 600"), ("\"new_burst\": 80", "\"new_burst\": 600")]);
    let (trust, _) = home.certify();
    let s = home.open().await;
    let enter = async |n| {
        let start = Instant::now();
        let mut d = Dial::player(s.players, Some(&trust), home.passport(n)).await.unwrap();
        until(&mut d, |m| matches!(m, ClientDown::Welcome { .. })).await;
        assert!(start.elapsed() < Duration::from_secs(2), "{:?} pour entrer", start.elapsed());
        d
    };
    let mut first = enter(1).await;
    let mut mute = vec![];
    for n in 0..300 {
        let mut tcp = TcpStream::connect(s.players).await.unwrap();
        if n % 2 == 0 {
            // Une moitié commence la poignée de main, puis se tait.
            let mut hello = rustls::ClientConnection::new(trust.config.clone(), "royaume.essai".try_into().unwrap()).unwrap();
            let mut bytes = vec![];
            hello.write_tls(&mut bytes).unwrap();
            tcp.write_all(&bytes).await.unwrap();
        }
        mute.push(tcp);
    }
    let _second = enter(2).await;
    // Les plus anciens muets ont cédé leur place ; une personne connue garde la sienne, même plus ancienne qu'eux.
    assert!(s.stats.yielded.get() >= 200, "{}", s.stats.yielded.get());
    first.send(&ClientUp::Ping { t: 3 }).await.unwrap();
    until(&mut first, |m| matches!(m, ClientDown::Pong { t: 3, .. })).await;
    s.stop().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn apres_un_redemarrage_le_royaume_attend_les_serveurs_qu_il_connaissait() {
    let home = Home::new(&[]);
    let (z1, z2, key) = (home.key(Role::Zone, "z1"), home.key(Role::Zone, "z2"), home.key(Role::Ledger, "books"));
    let s = home.open().await;
    let admin = s.admin;
    let health = async || http(admin, "GET /sante HTTP/1.1\r\n\r\n").await;
    assert!(health().await.starts_with("HTTP/1.1 503"));
    let join = async |s: &Server, id: u16, key: &keys::Key| {
        let mut z = Dial::service(s.services, None, Role::Zone, &format!("z{id}"), key).await.unwrap();
        z.send(&here(id, 77)).await.unwrap();
        z.send(&ZoneUp::Beat { n: 1, tick_p95_us: 0, players: 0 }).await.unwrap();
        // Il n'a de réponse, et ne reçoit du monde, qu'une fois son nom sur le disque.
        soon(async { while !matches!(z.hear::<ZoneDown>().await.unwrap(), ZoneDown::Beat { .. }) {} }).await;
        z
    };
    let (_z, _y) = (join(&s, 1, &z1).await, join(&s, 2, &z2).await);
    let birth = books(&s, &key, vec![]).await;
    let mut a = Dial::player(s.players, None, home.passport(1)).await.unwrap();
    let ClientDown::Welcome { opened_ms: opened, .. } = soon(a.hear()).await.unwrap() else { panic!() };
    soon(async {
        while !health().await.starts_with("HTTP/1.1 200") {
            sleep(Duration::from_millis(50)).await
        }
    })
    .await;
    a.send(&ClientUp::Enter { who: "c:p1".into() }).await.unwrap();
    until(&mut a, |m| matches!(m, ClientDown::Playing { who, name } if who == "c:p1" && name == "Héros de compte-1")).await;
    until(&mut a, |m| matches!(m, ClientDown::Wait { why: Delay::Opening, .. })).await;
    // Le personnage d'un autre compte ne se choisit pas.
    a.send(&ClientUp::Enter { who: "c:p2".into() }).await.unwrap();
    until(&mut a, |m| matches!(m, ClientDown::Refused { what, .. } if what == "enter")).await;
    s.stop().await;
    soon(async { while a.hear::<ClientDown>().await.is_some() {} }).await;

    // Deuxième vie, arrêtée avant que le second serveur ait eu le temps de rappeler : il tient peut-être encore du monde.
    let s = home.open().await;
    let _z = Dial::service(s.services, None, Role::Zone, "z1", &z1).await.unwrap();
    s.stop().await;
    let awaited = std::fs::read_to_string(home.dir.join("data/zones.json")).unwrap();
    assert_eq!(awaited, r#"[["z1",77],["z2",77]]"#, "deux redémarrages rapprochés n'oublient personne");

    let s = home.open().await;
    let mut a = Dial::player(s.players, None, home.passport(1)).await.unwrap();
    let ClientDown::Welcome { opened_ms, .. } = soon(a.hear()).await.unwrap() else { panic!() };
    assert_eq!(opened_ms, opened, "le calendrier du monde ne repart pas de zéro");
    books(&s, &key, vec![birth]).await;
    sleep(Duration::from_millis(200)).await;
    a.send(&ClientUp::Enter { who: "c:p1".into() }).await.unwrap();
    until(&mut a, |m| matches!(m, ClientDown::Wait { why: Delay::Waking, .. })).await;
    let back = async |id: u16, key| {
        let mut z = Dial::service(s.services, None, Role::Zone, &format!("z{id}"), key).await.unwrap();
        z.send(&here(id, 77)).await.unwrap();
        z
    };
    let (_z, _y) = (back(1, &z1).await, back(2, &z2).await);
    until(&mut a, |m| matches!(m, ClientDown::Wait { why: Delay::Opening, .. })).await;
    s.stop().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn les_commandes_de_l_equipe_demandent_un_jeton() {
    let home = Home::new(&[]);
    let s = home.open().await;
    let post = |path: &str, token: &str, body: &str| format!("POST {path} HTTP/1.1\r\nAuthorization: Bearer {token}\r\nContent-Length: {}\r\n\r\n{body}", body.len());
    let mut a = Dial::player(s.players, None, home.passport(1)).await.unwrap();
    until(&mut a, |m| matches!(m, ClientDown::Welcome { .. })).await;
    let body = r#"{"text":"Mise à jour dans dix minutes."}"#;
    assert!(http(s.admin, &post("/annonce", "0000", body)).await.starts_with("HTTP/1.1 401"));
    assert!(http(s.admin, "POST /annonce HTTP/1.1\r\nContent-Length: 2\r\n\r\n{}").await.starts_with("HTTP/1.1 401"));
    let token = std::fs::read_to_string(home.dir.join("keys/admin.key")).unwrap();
    assert!(http(s.admin, &post("/annonce", &token, body)).await.starts_with("HTTP/1.1 200"));
    let said = until(&mut a, |m| matches!(m, ClientDown::Notice { .. })).await;
    assert!(matches!(said, ClientDown::Notice { text, .. } if text == "Mise à jour dans dix minutes."));
    assert!(http(s.admin, &post("/vidage", &token, r#"{"zone":"z7","on":true}"#)).await.starts_with("HTTP/1.1 404"));
    let m = http(s.admin, "GET /mesures HTTP/1.1\r\n\r\n").await;
    for line in [
        "aelyra_connections_opened_total 1",
        "aelyra_answers 1",
        "aelyra_awake 1",
        "aelyra_ledger_up 0",
        "aelyra_clients 1",
        "aelyra_places 20000",
        "aelyra_disk_refuses 0",
    ] {
        // Le nombre de places dépend des fichiers ouverts que la machine accorde à l'essai.
        assert!(m.lines().any(|l| l == line || line.starts_with("aelyra_places") && l.starts_with("aelyra_places ")), "{line} manque dans {m}");
    }
    assert!(m.contains("aelyra_handle_seconds_count") && !m.contains("compte"), "{m}");

    // Une décision du grand livre : lui seul dit si elle est faite, et chacune laisse une trace.
    let order = |n: u8| post("/ordre", &token, &format!(r#"{{"command":"essai","args":[{n}]}}"#));
    let alone = http(s.admin, &order(1)).await;
    assert!(alone.starts_with("HTTP/1.1 409") && alone.contains("grand livre"), "{alone}");
    books(&s, &home.key(Role::Ledger, "books"), vec![]).await;
    while !http(s.admin, "GET /mesures HTTP/1.1\r\n\r\n").await.lines().any(|l| l == "aelyra_ledger_up 1") {
        sleep(Duration::from_millis(10)).await;
    }
    let yes = http(s.admin, &order(1)).await;
    assert!(yes.starts_with("HTTP/1.1 200"), "{yes}");
    let no = http(s.admin, &order(2)).await;
    assert!(no.starts_with("HTTP/1.1 409") && no.ends_with("Non.\n"), "{no}");
    let trace = || {
        let days = std::fs::read_dir(home.dir.join("data")).unwrap().flatten().filter(|f| f.file_name().to_string_lossy().starts_with("equipe-"));
        days.map(|f| std::fs::read_to_string(f.path()).unwrap()).collect::<String>()
    };
    soon(async {
        while trace().matches("/ordre").count() < 3 {
            sleep(Duration::from_millis(10)).await;
        }
    })
    .await;
    assert!(trace().contains("/vidage") && !trace().contains(token.as_str()));

    // Une expulsion agit tout de suite, mais l'équipe n'entend « fait » qu'une fois la décision sur le disque.
    let out = post("/expulsion", &token, r#"{"who":"@compte-1","hours":1}"#);
    let wall = home.dir.join("data/expulsions.json.new");
    std::fs::create_dir(&wall).unwrap(); // un dossier à la place du fichier : le disque refuse, même à l'administrateur
    let (answer, _) = tokio::join!(http(s.admin, &out), until(&mut a, |m| matches!(m, ClientDown::Closed { why: End::Expelled, .. })));
    assert!(answer.starts_with("HTTP/1.1 503") && answer.contains("pas encore sur le disque"), "{answer}");
    assert!(http(s.admin, "GET /sante HTTP/1.1\r\n\r\n").await.contains("le disque refuse"));
    std::fs::remove_dir(&wall).unwrap();
    assert!(http(s.admin, &out).await.starts_with("HTTP/1.1 200"));
    // La porte se ferme aussi à une personne jamais vue, et un redémarrage ne rouvre rien.
    assert!(http(s.admin, &post("/expulsion", &token, r#"{"who":"@compte-2","hours":1}"#)).await.starts_with("HTTP/1.1 200"));
    let mut s = s;
    for _ in 0..2 {
        for n in [1, 2] {
            let mut b = Dial::player(s.players, None, home.passport(n)).await.unwrap();
            until(&mut b, |m| matches!(m, ClientDown::Closed { why: End::Expelled, .. })).await;
        }
        s.stop().await;
        s = home.open().await;
    }
    assert!(http(s.admin, &post("/expulsion", &token, r#"{"who":"@compte-2","hours":0}"#)).await.starts_with("HTTP/1.1 200"));
    let mut b = Dial::player(s.players, None, home.passport(2)).await.unwrap();
    until(&mut b, |m| matches!(m, ClientDown::Welcome { .. })).await;
    s.stop().await;
}

/// Un permis de voix passe par la porte, qui le lit, puis par le Royaume, qui retient le dernier signé.
#[tokio::test(flavor = "multi_thread")]
async fn un_permis_de_voix_passe_la_porte_et_un_plus_ancien_ne_revient_pas() {
    let home = Home::new(&[]);
    let (voice, zone, key) = (home.key(Role::Voice, "voix"), home.key(Role::Zone, "z1"), home.key(Role::Ledger, "books"));
    let s = home.open().await;
    books(&s, &key, vec![]).await;
    let mut z = Dial::service(s.services, None, Role::Zone, "z1", &zone).await.unwrap();
    z.send(&here(1, 1)).await.unwrap();
    let mut v = Dial::service(s.services, None, Role::Voice, "voix", &voice).await.unwrap();
    assert!(matches!(soon(v.hear()).await, Some(VoiceDown::Hello { contract: CONTRACT, .. })));
    v.send(&VoiceUp::Here { contract: CONTRACT, boot: 1, address: "192.0.2.9".into(), port: 7100, inner: "127.0.0.1".into(), inner_port: 7101 }).await.unwrap();

    let mut a = Dial::player(s.players, None, home.passport(1)).await.unwrap();
    a.send(&ClientUp::Enter { who: "c:p1".into() }).await.unwrap();
    until(&mut a, |m| matches!(m, ClientDown::Playing { .. })).await;
    let (now, minute) = (now(), 60_000);
    let paper = |n: u32, issued: u64, until: u64| {
        let open = VoiceOpen { near: true, party: true, guild: true };
        ClientUp::Voice { permit: home.issuer.permit(&format!("compte-{n}"), open, issued, until).unwrap() }
    };
    let voice = |m: &ClientDown| matches!(m, ClientDown::Voice { .. } | ClientDown::Voiceless { .. });
    // Ce grand livre d'essai ne dit rien des réglages : voix éteinte, et c'est lui qui l'éteint, pas le permis.
    a.send(&paper(1, now, now + 10 * minute)).await.unwrap();
    assert_eq!(until(&mut a, voice).await, ClientDown::Voiceless { why: VoiceOff::Off });
    assert_eq!(s.stats.bad_permit.get(), 0);
    // Plus ancien, prêté, signé dans l'avenir, valable trop longtemps, ou fabriqué : la porte ou le Royaume l'écarte.
    let day = 24 * 60 * minute;
    let forged = Issuer::new(&keys::new_issuer().unwrap().0).unwrap().permit("compte-1", VoiceOpen { near: true, party: true, guild: true }, now, now + minute).unwrap();
    for (bad, seen) in [
        (paper(1, now - 1, now + 10 * minute), 0),
        (paper(2, now, now + 10 * minute), 0),
        (paper(1, now + 5 * minute, now + 10 * minute), 1),
        (paper(1, now, now + 3 * day), 2),
        (ClientUp::Voice { permit: forged }, 3),
    ] {
        a.send(&bad).await.unwrap();
        assert_eq!(until(&mut a, voice).await, ClientDown::Voiceless { why: VoiceOff::Closed });
        assert_eq!(s.stats.bad_permit.get(), seen);
    }
    // Le bon marche encore : rien de ce qui précède ne lui a pris sa valeur.
    a.send(&paper(1, now, now + 10 * minute)).await.unwrap();
    assert_eq!(until(&mut a, voice).await, ClientDown::Voiceless { why: VoiceOff::Off });
    s.stop().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn un_reglage_dangereux_empeche_de_demarrer() {
    let home = Home::new(&[]);
    let refused = async |change: fn(&mut Config)| {
        let mut c = home.config();
        change(&mut c);
        start(c).await.err().expect("aurait dû refuser")
    };
    assert!(refused(|c| c.players.address = "0.0.0.0:0".parse().unwrap()).await.contains("sans chiffrement"));
    assert!(refused(|c| c.services.address = "[::]:0".parse().unwrap()).await.contains("sans chiffrement"));
    assert!(refused(|c| c.admin = "0.0.0.0:0".parse().unwrap()).await.contains("joignable de l’extérieur"));
    assert!(refused(|c| c.players.cert = Some("x.pem".into())).await.contains("vont ensemble"));
    keys::write_secret(&home.dir.join("keys/admin.key"), &[7; 31]).unwrap();
    assert!(refused(|_| ()).await.contains("au moins 32 octets"));
    std::fs::remove_file(home.dir.join("keys/admin.key")).unwrap();
    // Le même monde ne peut pas tourner deux fois, même sur d'autres ports.
    let s = home.open().await;
    assert!(refused(|_| ()).await.contains("un autre Royaume"));
    s.stop().await;
    std::fs::write(home.dir.join("passports.pub"), "zz").unwrap();
    assert!(refused(|_| ()).await.contains("clé publique illisible"));
}
