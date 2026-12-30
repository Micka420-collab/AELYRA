//! Le vrai serveur, sur de vraies connexions : ce qu'un inconnu, un tricheur ou un service mal configuré peut tenter.
#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]
use aelyra_realmd::{
    Server,
    config::{Config, Listen},
    dial::{Dial, Trust},
    keys::{self, Issuer, Side},
    start,
};
use aelyra_wire::*;
use futures_util::SinkExt;
use std::{
    net::SocketAddr,
    path::{Path, PathBuf},
    time::Duration,
};
use tokio::{
    io::{AsyncReadExt, AsyncWriteExt},
    net::TcpStream,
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
        self.issuer.passport(&format!("compte {n}"), &format!("c:p{n}"), &format!("Joueur {n}"), now() + 60_000).unwrap()
    }
    fn key(&self, role: Role, id: &str) -> keys::Key {
        let key = keys::random().unwrap();
        keys::write_secret(&keys::key_path(&self.dir.join("keys"), role, id), &key).unwrap();
        key
    }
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
    ZoneUp::Here { contract: CONTRACT, boot, address: "127.0.0.1".into(), port: 7000 + id, slots: 12, regions: vec![], scenes: vec![], people: vec![] }
}
async fn http(at: SocketAddr, request: &str) -> String {
    let mut tcp = TcpStream::connect(at).await.unwrap();
    tcp.write_all(request.as_bytes()).await.unwrap();
    let mut text = String::new();
    soon(tcp.read_to_string(&mut text)).await.unwrap();
    text
}

#[tokio::test(flavor = "multi_thread")]
async fn un_joueur_entre_et_une_seconde_connexion_remplace_la_premiere() {
    let home = Home::new(&[]);
    let s = home.open().await;
    let mut a = Dial::player(s.players, None, home.passport(1)).await.unwrap();
    let ClientDown::Welcome { who, name, server_ms, opened_ms } = soon(a.hear()).await.unwrap() else { panic!() };
    assert_eq!((who.as_str(), name.as_str()), ("c:p1", "Joueur 1"));
    assert!(server_ms.abs_diff(now()) < 2000 && opened_ms <= server_ms);
    a.send(&ClientUp::Ping { t: 42 }).await.unwrap();
    assert!(matches!(until(&mut a, |m| matches!(m, ClientDown::Pong { .. })).await, ClientDown::Pong { t: 42, .. }));
    let mut b = Dial::player(s.players, None, home.passport(1)).await.unwrap();
    until(&mut b, |m| matches!(m, ClientDown::Welcome { .. })).await;
    until(&mut a, |m| matches!(m, ClientDown::Closed { why: End::Elsewhere, .. })).await;
    assert!(soon(a.hear::<ClientDown>()).await.is_none());
    // Le même personnage, présenté par un autre compte, est refusé sans déranger la personne en place.
    let thief = home.issuer.passport("autre compte", "c:p1", "Joueur 1", now() + 60_000).unwrap();
    let mut c = Dial::player(s.players, None, thief).await.unwrap();
    until(&mut c, |m| matches!(m, ClientDown::Closed { why: End::Passport, .. })).await;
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
    let old = home.issuer.passport("a", "c:p1", "Joueur 1", now() - 1).unwrap();
    assert!(matches!(refused(hello(CONTRACT, old)).await, Some(ClientDown::Closed { why: End::Passport, .. })));
    let forged = Issuer::new(&keys::new_issuer().unwrap().0).unwrap().passport("a", "c:p1", "Joueur 1", now() + 9999).unwrap();
    assert!(matches!(refused(hello(CONTRACT, forged)).await, Some(ClientDown::Closed { why: End::Passport, .. })));
    assert!(matches!(refused(Message::binary(vec![255, 1, 2])).await, Some(ClientDown::Closed { why: End::Malformed, .. })));
    // Un autre message avant « hello » n'est pas écouté non plus.
    assert!(matches!(refused(Message::binary(ClientUp::Enter.encode().unwrap())).await, Some(ClientDown::Closed { why: End::Malformed, .. })));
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

    // Deux façons d'inonder : des demandes que le Royaume compte, et des messages qu'il ignore mais que la porte compte.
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
    let state = vec![7u8; 16_000];
    let people = (0..300)
        .map(|n| PersonRow {
            who: format!("c:q{n}"),
            name: format!("Joueur {n}"),
            epoch: n + 1,
            scene: 0,
            stage: Stage::Parked,
            zone: String::new(),
            ties: Bonds { party: 0, leads: false, guild: String::new(), party_open_ms: 0, guild_open_ms: 0, voice: false },
            state: state.clone(),
        })
        .collect();
    let start = std::time::Instant::now();
    z.send(&ZoneUp::Here { contract: CONTRACT, boot: 1, address: "127.0.0.1".into(), port: 7001, slots: 1, regions: vec![], scenes: vec![], people }).await.unwrap();
    z.send(&ZoneUp::Beat { n: 1, tick_p95_us: 0, players: 0 }).await.unwrap();
    soon(async { while !matches!(z.hear::<ZoneDown>().await.unwrap(), ZoneDown::Beat { .. }) {} }).await;
    assert!(start.elapsed() < Duration::from_secs(3), "{:?} pour 4,8 Mo", start.elapsed());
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
async fn des_inconnus_muets_ne_retardent_personne() {
    let mut home = Home::new(&[("\"per_address\": 64", "\"per_address\": 400"), ("\"new_burst\": 80", "\"new_burst\": 400")]);
    let (trust, _) = home.certify();
    let s = home.open().await;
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
    let start = std::time::Instant::now();
    let mut d = Dial::player(s.players, Some(&trust), home.passport(1)).await.unwrap();
    until(&mut d, |m| matches!(m, ClientDown::Welcome { .. })).await;
    assert!(start.elapsed() < Duration::from_secs(2), "{:?} pour entrer", start.elapsed());
    s.stop().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn apres_un_redemarrage_le_royaume_attend_les_serveurs_qu_il_connaissait() {
    let home = Home::new(&[]);
    let (z1, books) = (home.key(Role::Zone, "z1"), home.key(Role::Ledger, "books"));
    let s = home.open().await;
    let admin = s.admin;
    assert!(http(admin, "GET /sante HTTP/1.1\r\n\r\n").await.starts_with("HTTP/1.1 503"));
    let mut z = Dial::service(s.services, None, Role::Zone, "z1", &z1).await.unwrap();
    z.send(&here(1, 77)).await.unwrap();
    let mut l = Dial::service(s.services, None, Role::Ledger, "books", &books).await.unwrap();
    l.send(&LedgerUp::Here { contract: CONTRACT, boot: 1 }).await.unwrap();
    let mut a = Dial::player(s.players, None, home.passport(1)).await.unwrap();
    let ClientDown::Welcome { opened_ms: opened, .. } = soon(a.hear()).await.unwrap() else { panic!() };
    a.send(&ClientUp::Enter).await.unwrap();
    until(&mut a, |m| matches!(m, ClientDown::Wait { why: Delay::Opening, .. })).await;
    soon(async {
        while !http(admin, "GET /sante HTTP/1.1\r\n\r\n").await.starts_with("HTTP/1.1 200") {
            sleep(Duration::from_millis(100)).await;
        }
    })
    .await;
    s.stop().await;
    soon(async { while a.hear::<ClientDown>().await.is_some() {} }).await;

    let s = home.open().await;
    let mut a = Dial::player(s.players, None, home.passport(1)).await.unwrap();
    let ClientDown::Welcome { opened_ms, .. } = soon(a.hear()).await.unwrap() else { panic!() };
    assert_eq!(opened_ms, opened, "le calendrier du monde ne repart pas de zéro");
    a.send(&ClientUp::Enter).await.unwrap();
    until(&mut a, |m| matches!(m, ClientDown::Wait { why: Delay::Waking, .. })).await;
    let mut z = Dial::service(s.services, None, Role::Zone, "z1", &z1).await.unwrap();
    z.send(&here(1, 77)).await.unwrap();
    until(&mut a, |m| matches!(m, ClientDown::Wait { why: Delay::Opening, .. })).await;
    s.stop().await;
}

#[tokio::test(flavor = "multi_thread")]
async fn les_commandes_de_l_equipe_demandent_un_jeton() {
    let home = Home::new(&[]);
    let s = home.open().await;
    let mut a = Dial::player(s.players, None, home.passport(1)).await.unwrap();
    until(&mut a, |m| matches!(m, ClientDown::Welcome { .. })).await;
    let post = |path: &str, token: &str, body: &str| format!("POST {path} HTTP/1.1\r\nAuthorization: Bearer {token}\r\nContent-Length: {}\r\n\r\n{body}", body.len());
    let body = r#"{"text":"Mise à jour dans dix minutes."}"#;
    assert!(http(s.admin, &post("/annonce", "0000", body)).await.starts_with("HTTP/1.1 401"));
    assert!(http(s.admin, "POST /annonce HTTP/1.1\r\nContent-Length: 2\r\n\r\n{}").await.starts_with("HTTP/1.1 401"));
    let token = std::fs::read_to_string(home.dir.join("keys/admin.key")).unwrap();
    assert!(http(s.admin, &post("/annonce", &token, body)).await.starts_with("HTTP/1.1 200"));
    let said = until(&mut a, |m| matches!(m, ClientDown::Notice { .. })).await;
    assert!(matches!(said, ClientDown::Notice { text, .. } if text == "Mise à jour dans dix minutes."));
    assert!(http(s.admin, &post("/expulsion", &token, r#"{"who":"c:p1","hours":1}"#)).await.starts_with("HTTP/1.1 200"));
    until(&mut a, |m| matches!(m, ClientDown::Closed { why: End::Expelled, .. })).await;
    // La porte se ferme aussi à une personne jamais vue, et un redémarrage ne rouvre rien.
    assert!(http(s.admin, &post("/expulsion", &token, r#"{"who":"c:p2","hours":1}"#)).await.starts_with("HTTP/1.1 200"));
    assert!(http(s.admin, &post("/vidage", &token, r#"{"zone":"z7","on":true}"#)).await.starts_with("HTTP/1.1 404"));
    let m = http(s.admin, "GET /mesures HTTP/1.1\r\n\r\n").await;
    assert!(m.contains("aelyra_connections_opened_total 1") && m.contains("aelyra_handle_seconds_count") && !m.contains("c:p1"), "{m}");
    let mut s = s;
    for _ in 0..2 {
        for n in [1, 2] {
            let mut b = Dial::player(s.players, None, home.passport(n)).await.unwrap();
            until(&mut b, |m| matches!(m, ClientDown::Closed { why: End::Expelled, .. })).await;
        }
        s.stop().await;
        s = home.open().await;
    }
    assert!(http(s.admin, &post("/expulsion", &token, r#"{"who":"c:p2","hours":0}"#)).await.starts_with("HTTP/1.1 200"));
    let mut b = Dial::player(s.players, None, home.passport(2)).await.unwrap();
    until(&mut b, |m| matches!(m, ClientDown::Welcome { .. })).await;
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
    std::fs::write(home.dir.join("passports.pub"), "zz").unwrap();
    assert!(refused(|_| ()).await.contains("clé publique illisible"));
}
