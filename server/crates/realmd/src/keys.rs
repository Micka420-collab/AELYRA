//! Clés des services et passeports des joueurs.
//!
//! Un service prouve sa clé sans jamais l'envoyer, et le Royaume prouve la sienne en retour. Un joueur présente un
//! passeport signé par le service des comptes : le Royaume sait le vérifier, il ne sait pas en fabriquer. Le passeport dit
//! quel compte joue, jamais quel personnage : celui-là se choisit ensuite, parmi ceux du compte. Le permis de voix se signe
//! avec la même clé, sous une autre étiquette : l'un ne peut pas passer pour l'autre.
use aelyra_realm::{LONGEST, Ms, Permit};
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
/// Deux horloges ne sont jamais tout à fait d'accord : un permis signé « dans un instant » vaut déjà.
const AHEAD: Ms = 60_000;
const PASSPORT: &[u8] = b"aelyra/1 passport\0";
const PERMIT: &[u8] = b"aelyra/1 permis de voix\0";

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
    if !t.len().is_multiple_of(2) || !t.iter().all(u8::is_ascii_hexdigit) {
        return None; // « from_str_radix » accepterait « +f »
    }
    t.chunks(2).map(|c| u8::from_str_radix(std::str::from_utf8(c).ok()?, 16).ok()).collect()
}

/// Lit un secret. Comme SSH, refuse un fichier que d'autres comptes de la machine peuvent lire. Un secret remis par systemd
/// (« LoadCredential ») est lisible par le groupe du service, et c'est normal : lui seul y entre.
pub fn read_secret(path: &Path) -> Result<Vec<u8>, String> {
    read_secret_from(path, std::env::var_os("CREDENTIALS_DIRECTORY").map(PathBuf::from).as_deref())
}
fn read_secret_from(path: &Path, lent: Option<&Path>) -> Result<Vec<u8>, String> {
    let at = path.display();
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let mode = std::fs::metadata(path).map_err(|e| format!("{at} : {e}"))?.permissions().mode();
        let lent = lent.is_some_and(|folder| !folder.as_os_str().is_empty() && path.parent() == Some(folder));
        if mode & (if lent { 0o037 } else { 0o077 }) != 0 {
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

// -- passeports et permis de voix --------------------------------------------------------

fn plain(text: &str, longest: usize) -> bool {
    (1..=longest).contains(&text.len()) && text.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'_' || b == b'-')
}
/// Identifiant de personnage, tel que le grand livre le donne : « c: », puis de quoi l'écrire dans un journal.
pub fn good_who(who: &str) -> bool {
    who.strip_prefix("c:").is_some_and(|r| plain(r, 22))
}
/// Identifiant de compte, tel que le service des comptes le donne. Jamais une adresse ni un nom : il finit dans des journaux.
pub fn good_account(account: &str) -> bool {
    plain(account, 64)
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
    pub fn passport(&self, account: &str, expires_ms: Ms) -> Result<Vec<u8>, Bad> {
        self.sign(PASSPORT, &Gate::Passport { account: account.into(), expires_ms, signature: [0; 64] })
    }
    /// Les canaux de voix ouverts à un compte. Le service des comptes connaît l'âge et l'accord d'un parent ; le permis n'en dit rien.
    /// Le plus récemment signé remplace les autres : c'est ainsi qu'un accord se retire.
    pub fn permit(&self, account: &str, open: VoiceOpen, issued_ms: Ms, expires_ms: Ms) -> Result<Vec<u8>, Bad> {
        self.sign(PERMIT, &Gate::Permit { account: account.into(), open, issued_ms, expires_ms, signature: [0; 64] })
    }
    /// La signature occupe toujours les 64 derniers octets.
    fn sign(&self, label: &[u8], blank: &Gate) -> Result<Vec<u8>, Bad> {
        let mut bytes = blank.encode()?;
        let body = bytes.len() - 64;
        let signed = [label, &bytes[..body]].concat();
        bytes[body..].copy_from_slice(self.0.sign(&signed).as_ref());
        Ok(bytes)
    }
}

/// Rien n'est cru avant que la signature ne soit vérifiée.
fn signed(public: &[u8], label: &[u8], bytes: &[u8]) -> Result<Gate, &'static str> {
    let body = bytes.len().checked_sub(64).ok_or("message trop court")?;
    let said = [label, &bytes[..body]].concat();
    UnparsedPublicKey::new(&ED25519, public).verify(&said, &bytes[body..]).map_err(|_| "signature refusée")?;
    Gate::decode(bytes).map_err(|_| "message illisible")
}

pub fn permit(public: &[u8], bytes: &[u8], now: Ms) -> Result<Permit, &'static str> {
    let Gate::Permit { account, open, issued_ms, expires_ms, .. } = signed(public, PERMIT, bytes)? else { return Err("ce n’est pas un permis") };
    if expires_ms <= now {
        return Err("permis périmé");
    }
    if issued_ms > now + AHEAD {
        return Err("permis signé dans l’avenir"); // il l'emporterait sur tous ceux d'ici là
    }
    if expires_ms > issued_ms.saturating_add(LONGEST) {
        return Err("permis valable trop longtemps");
    }
    Ok(Permit { account, open, issued: issued_ms, until: expires_ms })
}

/// Le compte, et l'heure où ce passeport ne vaudra plus rien.
pub fn passport(public: &[u8], bytes: &[u8], now: Ms) -> Result<(String, Ms), &'static str> {
    let Gate::Passport { account, expires_ms, .. } = signed(public, PASSPORT, bytes)? else { return Err("ce n’est pas un passeport") };
    if expires_ms <= now {
        return Err("passeport périmé");
    }
    if expires_ms > now + LONGEST {
        return Err("passeport valable trop longtemps");
    }
    if !good_account(&account) {
        return Err("passeport au compte impossible");
    }
    Ok((account, expires_ms))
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
        let good = i.passport("compte-7", NOW + 1000).unwrap();
        assert_eq!(passport(&i.public(), &good, NOW), Ok(("compte-7".into(), NOW + 1000)));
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
        assert_eq!(passport(&i.public(), &i.passport("a", NOW + LONGEST + 1).unwrap(), NOW), Err("passeport valable trop longtemps"));
        for account in ["", "a b", "a@b", "é", "a\n", "c:x"] {
            assert_eq!(passport(&i.public(), &i.passport(account, NOW + 1).unwrap(), NOW), Err("passeport au compte impossible"), "{account}");
        }
        // Signé par la bonne clé, mais pour autre chose qu'un passeport.
        let body = good.len() - 64;
        let mut other = good.clone();
        other[body..].copy_from_slice(i.0.sign(&good[..body]).as_ref());
        assert_eq!(passport(&i.public(), &other, NOW), Err("signature refusée"));
    }

    #[test]
    fn l_hexadecimal_n_accepte_que_des_chiffres() {
        assert_eq!(unhex(" 0aFf\n"), Some(vec![10, 255]));
        for bad in ["+f", "0x", "a", "-1", "é"] {
            assert_eq!(unhex(bad), None, "{bad}");
        }
    }

    #[test]
    fn un_permis_de_voix_ne_vaut_que_ce_qu_il_dit() {
        let (i, open) = (issuer(), VoiceOpen { near: false, party: true, guild: true });
        let good = i.permit("compte", open.clone(), NOW - 5, NOW + 1000).unwrap();
        assert!(good.len() <= 256, "il doit tenir dans le message qui le porte : {}", good.len());
        assert_eq!(permit(&i.public(), &good, NOW).unwrap(), Permit { account: "compte".into(), open: open.clone(), issued: NOW - 5, until: NOW + 1000 });
        assert_eq!(permit(&i.public(), &good, NOW + 1000), Err("permis périmé"));
        assert_eq!(permit(&issuer().public(), &good, NOW), Err("signature refusée"));
        // Ni signé trop loin dans l'avenir, ni valable trop longtemps après sa signature.
        let at = |issued: Ms, until: Ms| permit(&i.public(), &i.permit("compte", open.clone(), issued, until).unwrap(), NOW).map(|p| p.issued);
        for issued in [0, NOW - LONGEST + 1, NOW, NOW + AHEAD] {
            let last = issued + LONGEST;
            assert_eq!(at(issued, last), if last > NOW { Ok(issued) } else { Err("permis périmé") });
            assert_eq!(at(issued, last.max(NOW) + 1), Err("permis valable trop longtemps"));
        }
        for issued in [NOW + AHEAD + 1, Ms::MAX] {
            assert_eq!(at(issued, Ms::MAX), Err("permis signé dans l’avenir"));
        }
        // Le nom de compte le plus long tient aussi.
        assert!(i.permit(&"x".repeat(64), open, NOW, NOW + 1).unwrap().len() <= 256);
        for at in 0..good.len() {
            for bit in 0..8 {
                let mut bad = good.clone();
                bad[at] ^= 1 << bit;
                assert!(permit(&i.public(), &bad, NOW).is_err(), "octet {at}, bit {bit}");
            }
        }
        for n in 0..good.len() {
            assert!(permit(&i.public(), &good[..n], NOW).is_err());
        }
        // Un passeport n'est pas un permis, et un permis n'est pas un passeport.
        let who = i.passport("compte", NOW + 1000).unwrap();
        assert!(permit(&i.public(), &who, NOW).is_err() && passport(&i.public(), &good, NOW).is_err());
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
            let mode = |m| std::fs::set_permissions(&path, std::fs::Permissions::from_mode(m)).unwrap();
            mode(0o644);
            assert!(service_key(&dir, Role::Zone, "z1").unwrap_err().contains("chmod 600"));
            // Remis par systemd, le secret peut être lisible par son groupe, jamais par tous, et seulement dans ce dossier-là.
            mode(0o440);
            assert!(read_secret_from(&path, None).is_err() && read_secret_from(&path, Some(Path::new("/run/ailleurs"))).is_err());
            assert!(read_secret_from(&path, Some(Path::new(""))).is_err());
            assert_eq!(read_secret_from(&path, Some(&dir)).unwrap(), [5; 32]);
            for open in [0o444, 0o460] {
                mode(open);
                assert!(read_secret_from(&path, Some(&dir)).is_err(), "{open:o}");
            }
        }
        std::fs::remove_dir_all(&dir).unwrap();
    }
}
