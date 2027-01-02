//! Le lien avec le Royaume : le relais appelle, prouve sa clé, écoute, et rappelle si le fil casse.
//!
//! Pendant une coupure, le relais n'a plus personne : sans le Royaume, rien ne dirait qui a bloqué qui. Le jeu, lui, continue.
use crate::{config::Config, desk::Errand};
use aelyra_realmd::{
    dial::{Dial, Trust},
    keys,
};
use aelyra_wire::*;
use rustls::{
    RootCertStore,
    pki_types::{CertificateDer, pem::PemObject},
};
use std::time::Duration;
use tokio::{
    net::lookup_host,
    sync::mpsc::{Receiver, Sender, channel},
    time::{Instant, sleep, timeout},
};

/// Première attente avant de rappeler ; elle double à chaque échec. La plus longue sert aussi quand le Royaume nous a renvoyés.
const FIRST: Duration = Duration::from_millis(500);
const LONGEST: Duration = Duration::from_secs(8);
const UNWELCOME: Duration = Duration::from_secs(30);
/// Temps laissé au Royaume pour répondre à un appel, ou pour prendre un message.
const PATIENCE: Duration = Duration::from_secs(5);

/// Ce que le fil apprend, dans l'ordre.
pub enum News {
    /// Un lien neuf, et par où lui parler. Le précédent n'existe plus.
    Up(Sender<Errand>),
    Heard(Box<VoiceDown>),
    Down,
}

/// De quoi reconnaître le vrai Royaume.
pub fn trust(c: &Config) -> Result<Option<Trust>, String> {
    let Some(ca) = &c.ca else { return Ok(None) };
    let say = |e: &dyn std::fmt::Display| format!("{} : {e}", ca.display());
    let mut roots = RootCertStore::empty();
    for cert in CertificateDer::pem_file_iter(ca).map_err(|e| say(&e))? {
        roots.add(cert.map_err(|e| say(&e))?).map_err(|e| say(&e))?;
    }
    if roots.is_empty() {
        return Err(say(&"aucun certificat"));
    }
    Trust::new(roots, &c.name).map(Some)
}

/// Appelle le Royaume, et recommence tant que quelqu'un écoute les nouvelles.
pub async fn keep(c: Config, trust: Option<Trust>, news: Sender<News>, journal: fn(&str)) {
    let mut wait = FIRST;
    let mut quiet = String::new();
    while !news.is_closed() {
        let start = Instant::now();
        let (why, unwelcome) = match call(&c, trust.as_ref()).await {
            Ok(dial) => {
                journal("lien ouvert avec le Royaume");
                quiet.clear();
                let end = talk(dial, &news).await;
                let _ = news.send(News::Down).await;
                end
            }
            Err(why) => (why, false),
        };
        if quiet != why {
            journal(&format!("pas de lien avec le Royaume : {why}")); // la même raison ne s'écrit qu'une fois
            quiet = why;
        }
        wait = if unwelcome {
            UNWELCOME
        } else if start.elapsed() > UNWELCOME {
            FIRST
        } else {
            wait.min(LONGEST)
        };
        // Un quart de hasard : plusieurs services ne rappellent pas tous au même instant.
        let share = keys::random::<1>().map_or(0.5, |b| b[0] as f64 / 255.0);
        tokio::select! {
            () = sleep(wait.mul_f64(0.75 + share / 4.0)) => {}
            () = news.closed() => {}
        }
        wait *= 2;
    }
}

async fn call(c: &Config, trust: Option<&Trust>) -> Result<Dial, String> {
    // La clé est relue à chaque appel : on peut la changer sans arrêter le relais.
    let key = keys::service_key(&c.keys, Role::Voice, &c.id)?;
    let known = timeout(PATIENCE, lookup_host(&c.realm)).await.map_err(|_| "nom introuvable à temps")?.map_err(|e| e.to_string())?;
    let mut why = "nom sans adresse".to_owned();
    for to in known {
        match timeout(PATIENCE, Dial::service(to, trust, Role::Voice, &c.id, &key)).await {
            Ok(Ok(dial)) => return Ok(dial),
            Ok(Err(e)) => why = e,
            Err(_) => why = "aucune réponse".into(),
        }
    }
    Err(why)
}

/// Fait passer les messages jusqu'à ce que l'un des deux raccroche. Rend la raison, et si rappeler tout de suite serait vain.
async fn talk(mut dial: Dial, news: &Sender<News>) -> (String, bool) {
    let (to, mut errands): (_, Receiver<Errand>) = channel(256);
    if news.send(News::Up(to)).await.is_err() {
        return ("arrêt".into(), false);
    }
    loop {
        tokio::select! {
            msg = dial.hear::<VoiceDown>() => match msg {
                Some(msg) => {
                    if news.send(News::Heard(Box::new(msg))).await.is_err() {
                        return ("arrêt".into(), false);
                    }
                }
                None => return ("le fil est coupé".into(), false),
            },
            errand = errands.recv() => match errand {
                Some(Errand::Realm(msg)) => match timeout(PATIENCE, dial.send(&msg)).await {
                    Ok(Ok(())) => {}
                    Ok(Err(e)) => return (e, false),
                    Err(_) => return ("le Royaume ne lit plus".into(), false),
                },
                Some(Errand::HangUp { why, unwelcome }) => return (why, unwelcome),
                None => return ("le Royaume ne lit plus".into(), false), // trop de messages en attente : le relais a lâché ce lien
            },
        }
    }
}
