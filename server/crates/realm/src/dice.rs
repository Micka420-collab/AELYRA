//! Hasard du Royaume : des tickets et des clés que personne ne peut deviner, mais qu'une simulation peut rejouer.
use aws_lc_rs::hmac;

/// HMAC-SHA-256 d'un compteur, sous un secret tiré par le système au démarrage.
#[derive(Clone)]
pub struct Dice {
    key: hmac::Key,
    count: u64,
}
impl Dice {
    pub fn new(seed: &[u8; 32]) -> Self {
        Self { key: hmac::Key::new(hmac::HMAC_SHA256, seed), count: 0 }
    }
    pub fn block(&mut self) -> [u8; 32] {
        self.count += 1;
        let mut out = [0; 32];
        out.copy_from_slice(hmac::sign(&self.key, &self.count.to_le_bytes()).as_ref());
        out
    }
    pub fn ticket(&mut self) -> [u8; 16] {
        let mut out = [0; 16];
        out.copy_from_slice(&self.block()[..16]);
        out
    }
    pub fn number(&mut self) -> u64 {
        let mut out = [0; 8];
        out.copy_from_slice(&self.block()[..8]);
        u64::from_le_bytes(out)
    }
}
