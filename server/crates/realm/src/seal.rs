//! Titres : la preuve, rendue par une zone après une panne, que nous lui avions bien confié cette scène ou cette personne.
//!
//! Le secret vit dans le dossier de données du Royaume et survit à ses redémarrages. Une zone ne le connaît pas : elle peut
//! rendre un titre, jamais en fabriquer un pour quelqu'un d'autre.
use crate::SceneId;
use aws_lc_rs::{constant_time::verify_slices_are_equal, hmac};

pub type Deed = [u8; 16];

#[derive(Clone)]
pub struct Seal {
    key: hmac::Key,
}
impl Seal {
    pub fn new(secret: &[u8; 32]) -> Self {
        Self { key: hmac::Key::new(hmac::HMAC_SHA256, secret) }
    }
    fn sign(&self, kind: u8, parts: &[&[u8]]) -> Deed {
        let mut pen = hmac::Context::with_key(&self.key);
        pen.update(&[kind]);
        // La longueur devant chaque morceau : deux suites différentes ne donnent jamais les mêmes octets.
        for part in parts {
            pen.update(&(part.len() as u32).to_le_bytes());
            pen.update(part);
        }
        let mut out = [0; 16];
        out.copy_from_slice(&pen.sign().as_ref()[..16]);
        out
    }
    /// Le compte, sous une forme que nous reconnaissons sans qu'une zone puisse le lire.
    pub fn owner(&self, account: &str) -> Deed {
        self.sign(b'a', &[account.as_bytes()])
    }
    pub fn person(&self, zone: &str, who: &str, epoch: u64, scene: SceneId, owner: &Deed) -> Deed {
        self.sign(b'p', &[zone.as_bytes(), who.as_bytes(), &epoch.to_le_bytes(), &scene.to_le_bytes(), owner])
    }
    pub fn scene(&self, zone: &str, scene: SceneId, region: &str, map: &str, run: &str) -> Deed {
        self.sign(b's', &[zone.as_bytes(), &scene.to_le_bytes(), region.as_bytes(), map.as_bytes(), run.as_bytes()])
    }
    pub fn same(a: &Deed, b: &Deed) -> bool {
        verify_slices_are_equal(a, b).is_ok()
    }
}
