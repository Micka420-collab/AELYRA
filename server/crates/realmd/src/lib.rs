//! La coquille du Royaume : le réseau, l'heure, le disque. Toutes les décisions sont dans `aelyra-realm`.
//!
//! Un fil tient le Royaume et ne fait que cela. Les connexions vivent dans d'autres fils : elles vérifient, lisent et
//! écrivent, et ne partagent avec lui que des files bornées.
mod admin;
pub mod clock;
pub mod config;
pub mod core;
pub mod dial;
pub mod gate;
pub mod journal;
pub mod keys;
pub mod outbox;
pub mod slow;
pub mod stats;

use aelyra_realm::{Birth, Ms, Realm, rules::Rules};
use config::{Config, Doors, Listen};
use rustls::{
    ServerConfig,
    pki_types::{CertificateDer, PrivateKeyDer, pem::PemObject},
};
use std::io::Write as _;
use std::{
    net::SocketAddr,
    sync::{
        Arc, Mutex,
        atomic::{AtomicU32, AtomicUsize, Ordering::Relaxed},
    },
    time::{Duration, Instant},
};
use tokio::{net::TcpListener, sync::mpsc};
use tokio_rustls::TlsAcceptor;

/// Une ligne pour qui surveille le service. « eprintln! » arrêterait le programme si plus personne ne lisait.
pub fn say(text: impl std::fmt::Display) {
    let _ = writeln!(std::io::stderr().lock(), "{text}");
}

pub struct Server {
    pub players: SocketAddr,
    pub services: SocketAddr,
    pub admin: SocketAddr,
    pub stats: Arc<stats::Stats>,
    line: core::Line,
    gate: Arc<gate::Gate>,
    realm: Option<std::thread::JoinHandle<()>>,
    tasks: Vec<tokio::task::JoinHandle<()>>,
}

fn tls(l: &Listen) -> Result<Option<TlsAcceptor>, String> {
    let (Some(cert), Some(key)) = (&l.cert, &l.key) else { return Ok(None) };
    let say = |p: &std::path::Path, e: &dyn std::fmt::Display| format!("{} : {e}", p.display());
    let chain = CertificateDer::pem_file_iter(cert).map_err(|e| say(cert, &e))?.collect::<Result<Vec<_>, _>>().map_err(|e| say(cert, &e))?;
    let secret = PrivateKeyDer::from_pem_file(key).map_err(|e| say(key, &e))?;
    let config = ServerConfig::builder_with_provider(Arc::new(rustls::crypto::aws_lc_rs::default_provider()))
        .with_safe_default_protocol_versions()
        .and_then(|b| b.with_no_client_auth().with_single_cert(chain, secret))
        .map_err(|e| say(cert, &e))?;
    Ok(Some(TlsAcceptor::from(Arc::new(config))))
}

/// Ouvre tout, puis rend la main. Une donnée ou une clé douteuse empêche de démarrer.
pub async fn start(config: Config) -> Result<Server, String> {
    config.check()?;
    let rules = Arc::new(Rules::read(&config.design)?);
    let mut doors = Doors::read(&config.design)?;
    let (wanted, files) = (doors.max, config::files());
    if !doors.fit(files) {
        say(format!(
            "Le système n’accorde que {} fichiers ouverts à ce programme : {} joueurs au plus, au lieu de {wanted}. Augmente « LimitNOFILE » du service, ou « ulimit -n ».",
            files.unwrap_or(0),
            doors.max
        ));
    }
    let public = keys::unhex(&std::fs::read_to_string(&config.passports).map_err(|e| format!("{} : {e}", config.passports.display()))?)
        .filter(|k| k.len() == 32)
        .ok_or(format!("{} : clé publique illisible", config.passports.display()))?;
    let token = {
        let path = config.keys.join("admin.key");
        if !path.exists() {
            keys::write_secret(&path, &keys::random::<32>()?)?;
        }
        let key = keys::read_secret(&path)?;
        if key.len() < 32 {
            return Err(format!("{} : il faut au moins 32 octets, soit 64 chiffres. Efface-le pour en refaire un", path.display()));
        }
        keys::hex(&key).into_bytes()
    };
    let (tls_players, tls_services) = (tls(&config.players)?, tls(&config.services)?);
    let bind = async |at: SocketAddr| TcpListener::bind(at).await.map_err(|e| format!("{at} : {e}"));
    let (players, services, admin) = (bind(config.players.address).await?, bind(config.services.address).await?, bind(config.admin).await?);
    let at = |l: &TcpListener| l.local_addr().map_err(|e| e.to_string());
    let (at_players, at_services, at_admin) = (at(&players)?, at(&services)?, at(&admin)?);

    // Une fois les ports pris, personne d'autre ne tient ce monde : on peut relire ce que la dernière vie a laissé.
    let stats = Arc::new(stats::Stats::default());
    stats.places.store(doors.max, Relaxed);
    let (to, inbox) = mpsc::channel(8192);
    let line = core::Line(to);
    let (journal, past) = journal::Journal::open(&config.data, clock::wall() as Ms, rules.times.lease, stats.clone(), line.clone())?;
    let mut clock = clock::Clock::new(past.last);
    let journal::Past { opened, awaited, lease, ledger_boot, barred, secret, .. } = past;
    let birth = Birth { now: clock.now(), opened, seed: keys::random()?, secret, awaited, lease, ledger_boot, barred };
    let state = core::Core { realm: Realm::new(rules, birth), clock, journal, stats: stats.clone(), inbox };
    // Son propre fil : même pendant une ruée de connexions, le système lui donne sa part de processeur.
    let runtime = tokio::runtime::Builder::new_current_thread().enable_time().build().map_err(|e| e.to_string())?;
    let realm = std::thread::Builder::new().name("royaume".into()).spawn(move || runtime.block_on(core::run(state))).map_err(|e| e.to_string())?;

    let gate = Arc::new(gate::Gate {
        greeting: tokio::sync::Semaphore::new(std::thread::available_parallelism().map_or(1, |n| n.get().div_ceil(2))),
        doors,
        line: line.clone(),
        stats: stats.clone(),
        links: AtomicU32::new(1),
        passports: public,
        keys: config.keys,
        shares: Mutex::default(),
        live: AtomicUsize::new(0),
        grumbled: Mutex::default(),
    });
    let tasks = vec![
        tokio::spawn(gate::listen(gate.clone(), gate::Kind::Services, services, tls_services)),
        tokio::spawn(gate::listen(gate.clone(), gate::Kind::Players, players, tls_players)),
        tokio::spawn(admin::listen(admin, line.clone(), stats.clone(), token)),
    ];
    Ok(Server { players: at_players, services: at_services, admin: at_admin, stats, line, gate, realm: Some(realm), tasks })
}

impl Server {
    /// Arrêt propre. Les serveurs de zone continuent de faire jouer tout le monde pendant leur bail : une mise à jour du
    /// Royaume ne coupe personne si elle dure moins d'une minute.
    pub async fn stop(mut self) {
        self.tasks.iter().for_each(|t| t.abort());
        self.line.send(core::Msg::Stop).await;
        if let Some(realm) = self.realm.take() {
            let _ = tokio::task::spawn_blocking(move || realm.join()).await;
        }
        let end = Instant::now() + Duration::from_secs(3); // le temps d'envoyer les derniers mots à tout le monde
        while self.gate.live.load(Relaxed) > 0 && Instant::now() < end {
            tokio::time::sleep(Duration::from_millis(20)).await;
        }
    }
    /// Se termine si le fil du Royaume s'arrête, ce qui n'arrive que s'il a échoué.
    pub async fn failed(&self) {
        while self.realm.as_ref().is_some_and(|r| !r.is_finished()) {
            tokio::time::sleep(Duration::from_millis(200)).await;
        }
    }
}
