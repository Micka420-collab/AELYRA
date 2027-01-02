//! Réglages d'un serveur : où écouter, où lire, où écrire. Les règles du jeu, elles, viennent de `design/data`.
use serde::Deserialize;
use std::{
    net::SocketAddr,
    path::{Path, PathBuf},
};

/// Les chemins relatifs partent du dossier du fichier de réglages.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Config {
    /// `design/data` du dépôt.
    pub design: PathBuf,
    /// Ce que le Royaume écrit : serveurs vivants, date d'ouverture du monde, journaux.
    pub data: PathBuf,
    /// Un fichier par service : `zone-<nom>.key`, `ledger-<nom>.key`, `voice-<nom>.key`. Jamais dans Git.
    pub keys: PathBuf,
    /// Clé publique du service des comptes. Le Royaume ne détient jamais la clé qui fabrique les passeports.
    pub passports: PathBuf,
    pub players: Listen,
    pub services: Listen,
    /// Mesures et commandes de l'équipe. Toujours sur la machine elle-même.
    pub admin: SocketAddr,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Listen {
    pub address: SocketAddr,
    /// Certificat et clé TLS au format PEM. Obligatoires dès que l'adresse n'est pas locale.
    #[serde(default)]
    pub cert: Option<PathBuf>,
    #[serde(default)]
    pub key: Option<PathBuf>,
}

/// Limites des connexions, lues dans `connections` de `design/data/network.json`.
#[derive(Clone, Debug, Deserialize)]
pub struct Doors {
    pub max: usize,
    /// Places pour ceux qui n'ont pas encore prouvé qui ils sont. Au-delà, le plus ancien cède la sienne.
    pub unknown: usize,
    pub per_address: u32,
    pub new_per_s: f64,
    pub new_burst: f64,
    pub hello_ms: u64,
    pub message_bytes: usize,
    pub bytes_per_s: f64,
    pub bytes_burst: f64,
    pub frames_per_s: f64,
    pub frames_burst: f64,
    pub soft_bytes: usize,
    pub hard_bytes: usize,
    pub write_ms: u64,
}

impl Config {
    pub fn read(path: &Path) -> Result<Self, String> {
        let at = path.display();
        let text = std::fs::read_to_string(path).map_err(|e| format!("{at} : {e}"))?;
        let mut c: Config = serde_json::from_str(&text).map_err(|e| format!("{at} : {e}"))?;
        let home = path.parent().unwrap_or(Path::new("."));
        for p in [&mut c.design, &mut c.data, &mut c.keys, &mut c.passports] {
            *p = home.join(&*p);
        }
        for l in [&mut c.players, &mut c.services] {
            for p in [&mut l.cert, &mut l.key].into_iter().flatten() {
                *p = home.join(&*p);
            }
        }
        c.check()?;
        Ok(c)
    }

    /// Ce qui rendrait un serveur dangereux empêche de démarrer.
    pub fn check(&self) -> Result<(), String> {
        for (name, l) in [("players", &self.players), ("services", &self.services)] {
            if l.cert.is_some() != l.key.is_some() {
                return Err(format!("{name} : « cert » et « key » vont ensemble"));
            }
            if l.cert.is_none() && !l.address.ip().is_loopback() {
                return Err(format!("{name} : {} est joignable de l’extérieur sans chiffrement. Donne « cert » et « key »", l.address));
            }
        }
        if !self.admin.ip().is_loopback() {
            return Err(format!("admin : {} serait joignable de l’extérieur. Utilise 127.0.0.1 et un tunnel", self.admin));
        }
        Ok(())
    }
}

impl Doors {
    pub fn read(design: &Path) -> Result<Self, String> {
        let text = std::fs::read_to_string(design.join("network.json")).map_err(|e| format!("network.json : {e}"))?;
        Self::load(&text)
    }
    pub fn load(network: &str) -> Result<Self, String> {
        #[derive(Deserialize)]
        struct File {
            connections: Doors,
        }
        let d = serde_json::from_str::<File>(network).map_err(|e| format!("network.json : {e}"))?.connections;
        for (name, ok) in [
            ("max", d.max > 0),
            ("unknown", (1..=d.max).contains(&d.unknown)),
            ("per_address", d.per_address > 0),
            ("new_per_s", d.new_per_s.is_finite() && d.new_per_s > 0.0),
            ("new_burst", d.new_burst.is_finite() && d.new_burst >= 1.0),
            ("hello_ms", (100..=60_000).contains(&d.hello_ms)),
            ("message_bytes", (1024..=1 << 20).contains(&d.message_bytes)),
            ("bytes_per_s", d.bytes_per_s.is_finite() && d.bytes_per_s >= 1024.0),
            ("bytes_burst", d.bytes_burst.is_finite() && d.bytes_burst >= d.message_bytes as f64),
            ("frames_per_s", d.frames_per_s.is_finite() && d.frames_per_s > 0.0),
            ("frames_burst", d.frames_burst.is_finite() && d.frames_burst >= 1.0),
            ("soft_bytes", d.soft_bytes >= 4096),
            ("hard_bytes", d.hard_bytes > d.soft_bytes),
            ("write_ms", d.write_ms >= 1000),
        ] {
            if !ok {
                return Err(format!("network.json : « connections.{name} » n’a pas de sens"));
            }
        }
        Ok(d)
    }
    /// Chaque connexion prend un descripteur. Quand le système n'en accorde pas assez pour `max`, mieux vaut refuser poliment les
    /// dernières que ne plus pouvoir ouvrir un fichier, ni laisser entrer un serveur de zone.
    pub fn fit(&mut self, files: Option<usize>) -> bool {
        let Some(files) = files else { return true };
        let room = files - (files / 4).min(1200);
        let enough = room >= self.max;
        self.max = self.max.min(room);
        self.unknown = self.unknown.min(self.max);
        enough
    }
}
/// Descripteurs que le système accorde à ce programme, s'il le dit.
pub fn files() -> Option<usize> {
    allowed(&std::fs::read_to_string("/proc/self/limits").ok()?)
}
fn allowed(limits: &str) -> Option<usize> {
    limits.lines().find_map(|l| l.strip_prefix("Max open files"))?.split_whitespace().next()?.parse().ok()
}

#[cfg(test)]
#[allow(clippy::unwrap_used)]
mod tests {
    use super::*;

    #[test]
    fn les_places_suivent_les_descripteurs_accordes() {
        let text = "Limit                     Soft Limit           Hard Limit           Units\nMax cpu time              unlimited            unlimited            seconds\nMax open files            1024                 1048576              files\n";
        assert_eq!(allowed(text), Some(1024));
        assert_eq!(allowed("Max open files            unlimited            unlimited            files"), None);
        let doors = Doors::load(include_str!("../../../../design/data/network.json")).unwrap();
        for (files, max, enough) in [(Some(1024), 768, false), (Some(20_000), 18_800, false), (Some(65_536), doors.max, true), (None, doors.max, true)] {
            let mut d = doors.clone();
            assert_eq!((d.fit(files), d.max), (enough, max), "{files:?}");
            assert!(d.unknown <= d.max);
        }
    }
}
