//! Réglages du relais : qui appeler, où écouter, ce qu'il annonce. Les règles de la voix, elles, viennent de `design/data`.
use aelyra_realmd::keys;
use aelyra_voice::Card;
use serde::Deserialize;
use std::{
    net::{IpAddr, SocketAddr},
    path::{Path, PathBuf},
};

/// Les chemins relatifs partent du dossier du fichier de réglages.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Config {
    /// La porte « services » du Royaume, et le nom écrit dans son certificat.
    pub realm: String,
    pub name: String,
    /// Certificat qui signe celui du Royaume, au format PEM. Obligatoire dès que le Royaume n'est pas sur cette machine.
    #[serde(default)]
    pub ca: Option<PathBuf>,
    /// Le nom de ce relais. Sa clé est dans `voice-<nom>.key`, comme chez le Royaume. Jamais dans Git.
    pub id: String,
    pub keys: PathBuf,
    /// `design/data` du dépôt.
    pub design: PathBuf,
    /// Le seul port ouvert : UDP, pour les joueurs et les serveurs de zone.
    pub listen: SocketAddr,
    /// Où les joueurs atteignent ce port, puis où l'atteignent les serveurs de zone. Souvent la box de quelqu'un sépare les deux.
    pub address: String,
    #[serde(default)]
    pub inner: Option<String>,
    /// Santé et mesures. Toujours sur la machine elle-même.
    pub admin: SocketAddr,
}

/// « nom:port », ou « [::1]:port ». Le nom part tel quel chez les joueurs, qui le chercheront eux-mêmes.
fn place(what: &str, text: &str) -> Result<(String, u16), String> {
    let bad = || format!("{what} : « {text} » n’est pas une adresse suivie d’un port");
    let (host, port) = text.rsplit_once(':').ok_or_else(bad)?;
    let bare = host.strip_prefix('[').and_then(|h| h.strip_suffix(']'));
    let fine = match bare {
        Some(v6) => v6.parse::<std::net::Ipv6Addr>().is_ok(),
        None => !host.is_empty() && host.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'-' || b == b'.'),
    };
    let host = bare.unwrap_or(host);
    let port = port.parse().ok().filter(|p| *p != 0).ok_or_else(bad)?;
    if fine && host.len() <= 64 { Ok((host.to_owned(), port)) } else { Err(bad()) }
}

impl Config {
    pub fn read(path: &Path) -> Result<Self, String> {
        let at = path.display();
        let text = std::fs::read_to_string(path).map_err(|e| format!("{at} : {e}"))?;
        let mut c: Config = serde_json::from_str(&text).map_err(|e| format!("{at} : {e}"))?;
        let home = path.parent().unwrap_or(Path::new("."));
        for p in [&mut c.keys, &mut c.design].into_iter().chain(&mut c.ca) {
            *p = home.join(&*p);
        }
        c.card(0)?;
        Ok(c)
    }

    /// Ce que le relais dit de lui au Royaume. Un réglage douteux empêche de démarrer.
    pub fn card(&self, boot: u64) -> Result<Card, String> {
        let (host, _) = place("realm", &self.realm)?;
        let near = host == "localhost" || host.parse::<IpAddr>().is_ok_and(|ip| ip.is_loopback());
        if self.ca.is_none() && !near {
            return Err(format!("realm : {host} est joint par le réseau sans chiffrement. Donne « ca »"));
        }
        if !self.admin.ip().is_loopback() {
            return Err(format!("admin : {} serait joignable de l’extérieur. Utilise 127.0.0.1 et un tunnel", self.admin));
        }
        if !keys::good_id(&self.id) {
            return Err(format!("id : « {} » ne convient pas : minuscules, chiffres et tirets", self.id));
        }
        let address = place("address", &self.address)?;
        let inner = self.inner.as_deref().map_or(Ok(address.clone()), |t| place("inner", t))?;
        Ok(Card { boot, address, inner })
    }
}

#[cfg(test)]
#[allow(clippy::unwrap_used)]
mod tests {
    use super::*;

    const GOOD: &str = r#"{"realm": "royaume.lan:7102", "name": "royaume.lan", "ca": "ca.pem", "id": "voix", "keys": "keys", "design": "/data",
        "listen": "[::]:7100", "address": "voix.exemple.fr:7100", "inner": "192.0.2.12:7100", "admin": "127.0.0.1:7110"}"#;

    fn load(text: &str) -> Result<Card, String> {
        serde_json::from_str::<Config>(text).map_err(|e| e.to_string())?.card(5)
    }

    #[test]
    fn les_reglages_donnes_en_exemple_se_lisent() {
        let card = load(GOOD).unwrap();
        assert_eq!(card, Card { boot: 5, address: ("voix.exemple.fr".into(), 7100), inner: ("192.0.2.12".into(), 7100) });
        // Sans adresse interne, une seule sert à tous. Une adresse IPv6 s'écrit entre crochets.
        let card = load(&GOOD.replace(r#""inner": "192.0.2.12:7100", "#, "").replace("voix.exemple.fr:7100", "[2001:db8::1]:7100")).unwrap();
        assert_eq!((card.address.clone(), card.inner), (("2001:db8::1".into(), 7100), card.address));
        assert!(load(&GOOD.replace(r#""ca": "ca.pem", "#, "").replace("royaume.lan:7102", "127.0.0.1:7102")).is_ok());
    }

    #[test]
    fn un_reglage_dangereux_empeche_de_demarrer() {
        for (from, to, why) in [
            (r#""ca": "ca.pem", "#, "", "sans chiffrement"),
            ("127.0.0.1:7110", "0.0.0.0:7110", "joignable de l’extérieur"),
            ("\"voix\"", "\"../voix\"", "ne convient pas"),
            ("voix.exemple.fr:7100", "voix.exemple.fr", "address"),
            ("voix.exemple.fr:7100", "voix.exemple.fr:0", "address"),
            ("voix.exemple.fr:7100", "voix exemple:7100", "address"),
            ("voix.exemple.fr:7100", "[voix]:7100", "address"),
            ("192.0.2.12:7100", ":7100", "inner"),
            ("\"id\"", "\"autre\"", "autre"),
        ] {
            assert!(GOOD.contains(from), "{from}");
            let said = load(&GOOD.replace(from, to)).unwrap_err();
            assert!(said.contains(why), "{to} : {said}");
        }
        assert!(load(&GOOD.replace("voix.exemple.fr", &"v".repeat(65))).is_err());
    }
}
