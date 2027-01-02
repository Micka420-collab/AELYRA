//! Seaux à jetons : un débit moyen et une réserve pour les petites rafales.
use crate::{Ms, rules::Rate};

#[derive(Clone, Copy, Debug)]
pub struct Bucket {
    left: f64,
    at: Ms,
}
impl Bucket {
    pub fn full(rate: &Rate, now: Ms) -> Self {
        Self { left: rate.burst, at: now }
    }
    /// Prend un jeton s'il en reste un. L'heure ne recule jamais ici : le Royaume s'en assure.
    pub fn take(&mut self, rate: &Rate, now: Ms) -> bool {
        self.left = (self.left + now.saturating_sub(self.at) as f64 / 1000.0 * rate.per_s).min(rate.burst);
        self.at = now;
        let ok = self.left >= 1.0;
        if ok {
            self.left -= 1.0;
        }
        ok
    }
    /// Secondes avant le prochain jeton, pour le dire à la personne.
    pub fn wait_s(&self, rate: &Rate) -> u64 {
        if rate.per_s > 0.0 { ((1.0 - self.left).max(0.0) / rate.per_s).ceil() as u64 } else { u64::MAX }
    }
}
