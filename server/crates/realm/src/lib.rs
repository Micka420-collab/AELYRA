//! Le Royaume : qui est où, qui passe où, qui parle à qui.
//!
//! Tout le module tient dans une seule machine à états, sans réseau, sans horloge et sans hasard caché :
//! [`Realm::handle`] reçoit l'heure et un événement, et rend des actions. Les mêmes événements donnent toujours
//! les mêmes actions. C'est ce qui permet de rejouer des milliers d'heures de pannes en quelques secondes.
//!
//! Quatre règles tiennent l'ensemble :
//! - une **époque** par place donnée : tout ce qui arrive avec une époque ancienne est refusé ;
//! - un **titre** signé par place et par scène : après une panne, une zone ne peut citer que ce que nous lui avons confié ;
//! - le serveur de zone décide seul de ce qui arrive à un corps qu'il tient ; le Royaume demande, et attend sa réponse ;
//! - après une coupure, personne ne rejoue d'historique : chacun dit ce qu'il a, et le Royaume règle les différences.

mod account;
mod audit;
mod books;
mod dice;
mod knock;
mod rate;
mod realm;
pub mod rules;
mod scene;
mod seal;
mod seat;
mod social;
mod voice;

pub use account::Account;
pub use realm::*;
pub use seal::{Deed, Seal};
pub use social::clean;
pub use voice::{LONGEST, Permit, Singer};

/// Millisecondes depuis 1970, ou depuis le début d'une simulation.
pub type Ms = u64;
/// Numéro d'une connexion. La coquille n'en réutilise jamais.
pub type Link = u32;
pub type SceneId = u64;
