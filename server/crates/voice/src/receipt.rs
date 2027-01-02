//! Le reçu d'une voix entendue : ce qu'on montre pour la signaler.
//!
//! Garder côté serveur qui a entendu qui, ce serait garder la trace de toutes les conversations. Le relais donne donc à chaque
//! personne un reçu signé, sans aucun son, pour les seules voix qu'il lui envoie. Elle seule le garde, et ne le montre que si
//! elle signale. Le Royaume refait la signature : un reçu inventé, ou celui de quelqu'un d'autre, ne vaut rien.
use crate::Ms;
use aelyra_wire::VoiceChannel;
use aws_lc_rs::{constant_time::verify_slices_are_equal, hmac};

pub fn key(secret: &[u8; 32]) -> hmac::Key {
    hmac::Key::new(hmac::HMAC_SHA256, secret)
}
/// « `listener` a reçu la voix de `speaker` à cette heure, sur ce canal. »
pub fn sign(key: &hmac::Key, listener: &str, speaker: &str, at: Ms, channel: VoiceChannel) -> [u8; 16] {
    let mut said = Vec::with_capacity(96);
    said.extend_from_slice(b"aelyra/1 voix\0");
    for name in [listener, speaker] {
        said.extend_from_slice(&(name.len() as u32).to_le_bytes()); // la longueur d'abord : deux noms ne peuvent pas se mélanger
        said.extend_from_slice(name.as_bytes());
    }
    said.extend_from_slice(&at.to_le_bytes());
    said.push(channel as u8);
    let mut out = [0; 16];
    out.copy_from_slice(&hmac::sign(key, &said).as_ref()[..16]);
    out
}
/// En temps constant.
pub fn good(key: &hmac::Key, listener: &str, speaker: &str, at: Ms, channel: VoiceChannel, proof: &[u8]) -> bool {
    verify_slices_are_equal(&sign(key, listener, speaker, at, channel), proof).is_ok()
}

#[cfg(test)]
mod tests {
    use super::*;
    use VoiceChannel::*;

    #[test]
    fn un_recu_ne_vaut_que_pour_ce_qu_il_dit() {
        let k = key(&[7; 32]);
        let proof = sign(&k, "c:ana", "c:bob", 1000, Near);
        assert!(good(&k, "c:ana", "c:bob", 1000, Near, &proof));
        for (listener, speaker, at, channel) in [
            ("c:bob", "c:ana", 1000, Near),
            ("c:cyr", "c:bob", 1000, Near),
            ("c:ana", "c:cyr", 1000, Near),
            ("c:ana", "c:bob", 1001, Near),
            ("c:ana", "c:bob", 1000, Party),
            ("c:anac", ":bob", 1000, Near),
        ] {
            assert!(!good(&k, listener, speaker, at, channel, &proof), "{listener} {speaker} {at}");
        }
        assert!(!good(&key(&[8; 32]), "c:ana", "c:bob", 1000, Near, &proof));
        assert!(!good(&k, "c:ana", "c:bob", 1000, Near, &proof[..15]) && !good(&k, "c:ana", "c:bob", 1000, Near, &[]));
    }
}
