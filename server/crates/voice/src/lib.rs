//! Le relais vocal : qui entend qui, et à quel volume.
//!
//! Comme le Royaume, tout tient dans une machine à états sans réseau, sans horloge et sans disque : [`Relay::handle`] reçoit
//! l'heure et un événement, et rend des actions. Rien ici ne sait écrire un fichier : une voix entre, repart vers ceux qui
//! doivent l'entendre, et disparaît.
//!
//! Trois règles tiennent l'ensemble :
//! - **le serveur choisit** : une personne ne reçoit que les voix que les règles lui donnent, un jeu modifié n'en tire pas plus ;
//! - le Royaume dit qui est là, avec qui et dans quelle zone ; les serveurs de zone disent où ; le jeu ne dit que ce qu'il envoie ;
//! - au moindre doute, silence : place inconnue, position ancienne, lien perdu, réglage non dit.

pub mod receipt;
mod relay;
pub mod rules;
mod station;

pub use relay::*;
pub use station::*;

/// Millisecondes d'une horloge qui n'a pas besoin d'être à l'heure : le Royaume donne la sienne.
pub type Ms = u64;
