//! Clés des services et passeports des joueurs.
//!
//! Un service prouve sa clé sans jamais l'envoyer, et le Royaume prouve la sienne en retour. Un joueur présente un
//! passeport signé par le service des comptes : le Royaume sait le vérifier, il ne sait pas en fabriquer.
use aelyra_realm::{Ms, Passport};
use aelyra_wire::*;
use aws_lc_rs::{
    hmac,
    rand::{SecureRandom, SystemRandom},
    signature::{ED25519, Ed25519KeyPair, KeyPair, UnparsedPublicKey},
};
use std::{
    io::Write,
    path::{Path, PathBuf},
};

pub type Key = [u8; 32];
/// Un passeport valable plus longtemps serait une erreur du service des comptes.
const LONGEST: Ms = 48 * 3_600_000;
const PASSPORT: &[u8] = b"aelyra/1 passport\0";

pub fn random<const N: usize>() -> Result<[u8; N], String> {
    let mut out = [0; N];
    SystemRandom::new().fill(&mut out).map_err(|_| "le système ne donne pas de hasard")?;
    Ok(out)
}

pub fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}
pub fn unhex(text: &str) -> Option<Vec<u8>> {
    let t = text.trim().as_bytes();
    if !t.len().is_multiple_of(2) {
        return None;
    }
    t.chunks(2).map(|c| u8::from_str_radix(std::str::from_utf8(c).ok()?, 16).ok()).collect()
}

/// Lit un secret. Comme SSH, refuse un fichier que d'autres comptes de la machine peuvent lire.
pub fn read_secret(path: &Path) -> Result<Vec<u8>, String> {
    let at = path.display();
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let mode = std::fs::metadata(path).map_err(|e| format!("{at} : {e}"))?.permissions().mode();
        if mode & 0o077 != 0 {
            return Err(format!("{at} : lisible par d’autres comptes. Fais « chmod 600 »"));
        }
    }
    let text = std::fs::read_to_string(path).map_err(|e| format!("{at} : {e}"))?;
    unhex(&text).ok_or(format!("{at} : clé illisible"))
}
/// Écrit un secret neuf, lisible par son seul propriétaire. N'écrase jamais une clé.
pub fn write_secret(path: &Path, bytes: &[u8]) -> Result<(), String> {
    let mut open = std::fs::OpenOptions::new();
    open.write(true).create_new(true);
    #[cfg(unix)]
    std::os::unix::fs::OpenOptionsExt::mode(&mut open, 0o600);
    let mut f = open.open(path).map_err(|e| format!("{} : {e}", path.display()))?;
    f.write_all(hex(bytes).as_bytes()).and_then(|()| f.sync_all()).map_err(|e| format!("{} : {e}", path.display()))
}

// -- services --------------------------------------------------------------------------

/// Nom de service sûr dans un chemin de fichier.
pub fn good_id(id: &str) -> bool {
    (1..=24).contains(&id.len()) && id.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-')
}
pub fn key_path(folder: &Path, role: Role, id: &str) -> PathBuf {
    folder.join(format!("{}-{id}.key", role.name()))
}
/// La clé est relue à chaque connexion : retirer le fichier suffit à fermer la porte à un service.
pub fn service_key(folder: &Path, role: Role, id: &str) -> Result<Key, String> {
    if !good_id(id) {
        return Err("nom de service invalide".into());
    }
    let path = key_path(folder, role, id);
    read_secret(&path)?.try_into().map_err(|_| format!("{} : il faut 32 octets", path.display()))
}

#[derive(Clone, Copy)]
pub enum Side {
    Service,
    Realm,
}
fn said(side: Side, role: Role, id: &str, theirs: &[u8; 32], ours: &[u8; 32]) -> Vec<u8> {
    let mut m = Vec::with_capacity(128);
    m.extend_from_slice(match side {
        Side::Service => b"aelyra/1 service\0",
        Side::Realm => b"aelyra/1 realm..\0",
    });
    m.extend_from_slice(&[role as u8, id.len() as u8]);
    m.extend_from_slice(id.as_bytes());
    m.extend_from_slice(theirs);
    m.extend_from_slice(ours);
    m
}
/// `challenge` vient du Royaume, `nonce` du service. Chaque sens a son étiquette : renvoyer une preuve ne sert à rien.
pub fn prove(key: &Key, side: Side, role: Role, id: &str, challenge: &[u8; 32], nonce: &[u8; 32]) -> [u8; 32] {
    let mut out = [0; 32];
    out.copy_from_slice(hmac::sign(&hmac::Key::new(hmac::HMAC_SHA256, key), &said(side, role, id, challenge, nonce)).as_ref());
    out
}
/// En temps constant.
pub fn proven(key: &Key, side: Side, role: Role, id: &str, challenge: &[u8; 32], nonce: &[u8; 32], mac: &[u8; 32]) -> bool {
    hmac::verify(&hmac::Key::new(hmac::HMAC_SHA256, key), &said(side, role, id, challenge, nonce), mac).is_ok()
}

// -- passeports --------------------------------------------------------------------------

/// Identifiant de personnage, tel que le grand livre l'accepte : « c: », puis de quoi l'écrire dans un journal.
pub fn good_who(who: &str) -> bool {
    who.strip_prefix("c:").is_some_and(|r| (1..=22).contains(&r.len()) && r.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_' || b == b'-'))
}
fn good_name(name: &str) -> bool {
    (2..=24).contains(&name.chars().count()) && name.trim() == name && aelyra_realm::clean(name) == name
}

pub fn new_issuer() -> Result<(Vec<u8>, Vec<u8>), String> {
    let private = Ed25519KeyPair::generate_pkcs8(&SystemRandom::new()).map_err(|_| "le système ne donne pas de hasard")?;
    let public = Ed25519KeyPair::from_pkcs8(private.as_ref()).map_err(|e| e.to_string())?.public_key().as_ref().to_vec();
    Ok((private.as_ref().to_vec(), public))
}
/// Rôle du service des comptes. Ici pour les essais et le développement.
pub struct Issuer(Ed25519KeyPair);
impl Issuer {
    pub fn new(pkcs8: &[u8]) -> Result<Self, String> {
        Ok(Self(Ed25519KeyPair::from_pkcs8(pkcs8).map_err(|e| format!("clé des passeports : {e}"))?))
    }
    pub fn public(&self) -> Vec<u8> {
        self.0.public_key().as_ref().to_vec()
    }
    pub fn passport(&self, account: &str, who: &str, name: &str, expires_ms: Ms) -> Result<Vec<u8>, Bad> {
        let blank = Gate::Passport { account: account.into(), who: who.into(), name: name.into(), expires_ms, signature: [0; 64] };
        let mut bytes = blank.encode()?;
        let body = bytes.len() - 64;
        let signed = [PASSPORT, &bytes[..body]].concat();
        bytes[body..].copy_from_slice(self.0.sign(&signed).as_ref());
        Ok(bytes)
    }
}

/// Lit un passeport. Rien n'est cru avant que la signature ne soit vérifiée.
pub fn passport(public: &[u8], bytes: &[u8], now: Ms) -> Result<Passport, &'static str> {
    let body = bytes.len().checked_sub(64).ok_or("passeport illisible")?;
    let signed = [PASSPORT, &bytes[..body]].concat();
    UnparsedPublicKey::new(&ED25519, public).verify(&signed, &bytes[body..]).map_err(|_| "signature refusée")?;
    let Ok(Gate::Passport { account, who, name, expires_ms, .. }) = Gate::decode(bytes) else { return Err("passeport illisible") };
    if expires_ms <= now {
        return Err("passeport périmé");
    }
    if expires_ms > now + LONGEST {
        return Err("passeport valable trop longtemps");
    }
    if account.is_empty() || !good_who(&who) || !good_name(&name) {
        return Err("passeport au nom impossible");
    }
    Ok(Passport { account, who, name })
}

#[cfg(test)]
#[allow(clippy::unwrap_used)]
mod tests {
    use super::*;
    const NOW: Ms = 1_800_000_000_000;

    fn issuer() -> Issuer {
        Issuer::new(&new_issuer().unwrap().0).unwrap()
    }

    #[test]
    fn passeport_accepte_puis_refuse_pour_chaque_defaut() {
        let i = issuer();
        let good = i.passport("compte", "c:lisane", "Lisane d’Orée", NOW + 1000).unwrap();
        assert_eq!(passport(&i.public(), &good, NOW).unwrap(), Passport { account: "compte".into(), who: "c:lisane".into(), name: "Lisane d’Orée".into() });
        assert_eq!(passport(&i.public(), &good, NOW + 1000), Err("passeport périmé"));
        assert_eq!(passport(&issuer().public(), &good, NOW), Err("signature refusée"));
        // Chaque octet compte : aucune version modifiée ne passe.
        for at in 0..good.len() {
            for bit in [1, 128] {
                let mut bad = good.clone();
                bad[at] ^= bit;
                assert!(passport(&i.public(), &bad, NOW).is_err(), "octet {at}");
            }
        }
        for n in 0..good.len() {
            assert!(passport(&i.public(), &good[..n], NOW).is_err());
        }
        assert_eq!(passport(&i.public(), &i.passport("a", "c:x", "Nom", NOW + LONGEST + 1).unwrap(), NOW), Err("passeport valable trop longtemps"));
        for (account, who, name) in [
            ("", "c:x", "Nom"),
            ("a", "x", "Nom"),
            ("a", "g:x", "Nom"),
            ("a", "c:", "Nom"),
            ("a", "c:a b", "Nom"),
            ("a", "c:x", "N"),
            ("a", "c:x", " Nom"),
            ("a", "c:x", "No\u{202e}m"),
        ] {
            assert_eq!(passport(&i.public(), &i.passport(account, who, name, NOW + 1).unwrap(), NOW), Err("passeport au nom impossible"), "{account} {who} {name}");
        }
    }

    #[test]
    fn preuve_liee_au_sens_au_role_au_nom_et_aux_deux_nombres() {
        let (key, a, b) = ([7; 32], [1; 32], [2; 32]);
        let mac = prove(&key, Side::Service, Role::Zone, "z1", &a, &b);
        assert!(proven(&key, Side::Service, Role::Zone, "z1", &a, &b, &mac));
        assert!(!proven(&[8; 32], Side::Service, Role::Zone, "z1", &a, &b, &mac));
        assert!(!proven(&key, Side::Realm, Role::Zone, "z1", &a, &b, &mac));
        assert!(!proven(&key, Side::Service, Role::Ledger, "z1", &a, &b, &mac));
        assert!(!proven(&key, Side::Service, Role::Zone, "z2", &a, &b, &mac));
        assert!(!proven(&key, Side::Service, Role::Zone, "z1", &b, &a, &mac));
        assert!(!proven(&key, Side::Service, Role::Zone, "z1", &a, &a, &mac));
    }

    #[test]
    fn noms_de_service_sans_chemin_detourne() {
        for bad in ["", "../z", "a/b", "A", "z.key", "é", "zone_1", &"a".repeat(25)] {
            assert!(!good_id(bad) && service_key(Path::new("/"), Role::Zone, bad).is_err(), "{bad}");
        }
        assert!(good_id("orea-1"));
    }

    #[test]
    fn un_secret_n_est_ni_ecrase_ni_lisible_par_tous() {
        let dir = std::env::temp_dir().join(format!("aelyra-cles-{}", hex(&random::<8>().unwrap())));
        std::fs::create_dir(&dir).unwrap();
        let path = key_path(&dir, Role::Zone, "z1");
        write_secret(&path, &[5; 32]).unwrap();
        assert!(write_secret(&path, &[6; 32]).is_err());
        assert_eq!(service_key(&dir, Role::Zone, "z1").unwrap(), [5; 32]);
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o644)).unwrap();
            assert!(service_key(&dir, Role::Zone, "z1").unwrap_err().contains("chmod 600"));
        }
        std::fs::remove_dir_all(&dir).unwrap();
    }
}
