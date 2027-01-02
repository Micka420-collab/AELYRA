//! `aelyra-bots réglages.json` : des joueurs simulés, puis un rapport en JSON sur la sortie.
//!
//! ```json
//! {"players": "127.0.0.1:7101", "issuer": "issuer.key", "seconds": 60, "ramp_per_s": 20, "cut_per_min": 0.1, "seed": 1, "first": 1,
//!  "crowd": [{"role": "adventurer", "count": 60}, {"role": "citizen", "count": 20, "city": "ostrelle"}]}
//! ```
//!
//! `issuer` est la clé des passeports d'un banc d'essai : la clé du vrai service des comptes n'a rien à faire ici.
//! Chacun se crée un personnage s'il n'en a pas, comme à un premier lancement du jeu.
//! Pour un Royaume chiffré, « ca » donne le certificat qui signe le sien et « name » le nom qu'il porte.
#[rustfmt::skip]
#[allow(dead_code)] // écrit par le contrat, noms compris
mod play;
mod player;
mod road;
mod tally;

use aelyra_realmd::{dial::Trust, keys};
use player::{Player, Role};
use rustls::pki_types::{CertificateDer, pem::PemObject};
use serde::Deserialize;
use std::{
    net::SocketAddr,
    path::PathBuf,
    sync::{Arc, Mutex},
    time::Duration,
};
use tally::Tally;
use tokio::time::{Instant, sleep, sleep_until, timeout};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Settings {
    pub players: SocketAddr,
    issuer: PathBuf,
    ca: Option<PathBuf>,
    #[serde(default)]
    name: String,
    seconds: f64,
    #[serde(default = "twenty")]
    ramp_per_s: f64,
    /// Coupures nettes par joueur et par minute : le jeu disparaît sans un mot, puis revient.
    #[serde(default)]
    pub cut_per_min: f64,
    /// Un réseau long ou mauvais, dans les deux sens : `{"lag_ms": 100, "jitter_ms": 20, "loss": 0.02}`.
    #[serde(default)]
    pub weather: road::Weather,
    #[serde(default)]
    seed: u64,
    #[serde(default)]
    first: usize,
    crowd: Vec<Crowd>,
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Crowd {
    role: Role,
    count: usize,
    #[serde(default)]
    city: String,
}
fn twenty() -> f64 {
    20.0
}

pub struct World {
    pub set: Settings,
    pub issuer: keys::Issuer,
    pub trust: Option<Trust>,
    pub tally: Tally,
    pub start: Instant,
    pub end: Instant,
    /// Les personnages déjà entrés : ceux à qui l'on peut envoyer de l'or.
    pub people: Mutex<Vec<String>>,
}

#[tokio::main]
async fn main() -> Result<(), String> {
    let path = PathBuf::from(std::env::args().nth(1).ok_or("usage : aelyra-bots réglages.json")?);
    let home = path.parent().map(PathBuf::from).unwrap_or_default();
    let text = std::fs::read_to_string(&path).map_err(|e| format!("{} : {e}", path.display()))?;
    let set: Settings = serde_json::from_str(&text).map_err(|e| format!("{} : {e}", path.display()))?;
    let trust = match &set.ca {
        None => None,
        Some(ca) => {
            let mut roots = rustls::RootCertStore::empty();
            for cert in CertificateDer::pem_file_iter(home.join(ca)).map_err(|e| e.to_string())? {
                roots.add(cert.map_err(|e| e.to_string())?).map_err(|e| e.to_string())?;
            }
            Some(Trust::new(roots, &set.name)?)
        }
    };
    let (start, total) = (Instant::now(), set.crowd.iter().map(|c| c.count).sum::<usize>());
    let issuer = keys::Issuer::new(&keys::read_secret(&home.join(&set.issuer))?)?;
    let world = Arc::new(World { start, end: start + Duration::from_secs_f64(set.seconds), issuer, trust, tally: Tally::default(), people: Mutex::default(), set });

    let (mut lives, ramp) = (Vec::with_capacity(total), world.set.ramp_per_s.max(0.1));
    // Les genres se mélangent à l'entrée : personne n'attend que tous les autres soient là.
    let mut order: Vec<(f64, &Crowd)> = world.set.crowd.iter().flat_map(|c| (0..c.count).map(move |i| ((i as f64 + 0.5) / c.count as f64, c))).collect();
    order.sort_by(|a, b| a.0.total_cmp(&b.0));
    for (i, (_, crowd)) in order.into_iter().enumerate() {
        let mut p = Player::new(world.set.first + i, world.set.seed, crowd.role, &crowd.city, world.set.weather);
        let world = world.clone();
        lives.push(tokio::spawn(async move { p.live(&world).await }));
        sleep(Duration::from_secs_f64(1.0 / ramp)).await;
    }
    sleep_until(world.end).await;
    for life in lives {
        // Un joueur simulé bloqué au-delà de la fin est un défaut, à dire plutôt qu'à attendre.
        if timeout(Duration::from_secs(30), life).await.is_err() {
            world.tally.broken("un joueur simulé est resté bloqué".into());
        }
    }
    let mut out = world.tally.report();
    out["players"] = total.into();
    out["seconds"] = ((start.elapsed().as_secs_f64() * 10.0).round() / 10.0).into();
    println!("{out:#}");
    Ok(())
}
