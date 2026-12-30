//! Le Royaume en service, et les quelques commandes qui fabriquent ses clés.
use aelyra_realmd::{config::Config, keys, start};
use std::path::Path;

const HELP: &str = "\
aelyra-realmd <réglages.json>                              démarre le Royaume
aelyra-realmd cle <fichier>                                fabrique la clé d’un service, à copier chez lui
aelyra-realmd emetteur <clé privée> <clé publique>         fabrique la paire de clés des passeports
aelyra-realmd passeport <clé privée> <compte> <c:perso> <nom> <heures>
                                                           signe un passeport, pour le développement";

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let args: Vec<&str> = args.iter().map(String::as_str).collect();
    let done = match args[..] {
        ["cle", path] => keys::random::<32>().and_then(|k| keys::write_secret(Path::new(path), &k)),
        ["emetteur", private, public] => keys::new_issuer().and_then(|(secret, open)| {
            keys::write_secret(Path::new(private), &secret)?;
            std::fs::write(public, keys::hex(&open)).map_err(|e| format!("{public} : {e}"))
        }),
        ["passeport", private, account, who, name, hours] => passport(private, account, who, name, hours),
        [config] if !config.starts_with('-') => serve(Path::new(config)),
        _ => Err(HELP.into()),
    };
    if let Err(why) = done {
        eprintln!("{why}");
        std::process::exit(1);
    }
}

fn passport(private: &str, account: &str, who: &str, name: &str, hours: &str) -> Result<(), String> {
    let issuer = keys::Issuer::new(&keys::read_secret(Path::new(private))?)?;
    let hours: f64 = hours.parse().ok().filter(|h| (0.0..=48.0).contains(h)).ok_or("durée : de 0 à 48 heures")?;
    let now = aelyra_realmd::clock::wall() as u64;
    let bytes = issuer.passport(account, who, name, now + (hours * 3_600_000.0) as u64).map_err(|e| e.to_string())?;
    keys::passport(&issuer.public(), &bytes, now)?;
    println!("{}", keys::hex(&bytes));
    Ok(())
}

fn serve(path: &Path) -> Result<(), String> {
    let config = Config::read(path)?;
    let runtime = tokio::runtime::Builder::new_multi_thread().enable_all().build().map_err(|e| e.to_string())?;
    runtime.block_on(async {
        let server = start(config).await?;
        println!("joueurs {}, services {}, équipe {}", server.players, server.services, server.admin);
        let failed = tokio::select! {
            () = stop_signal() => false,
            () = server.failed() => true,
        };
        if failed {
            return Err("le fil du Royaume s’est arrêté".to_owned());
        }
        server.stop().await;
        Ok(())
    })
}

async fn stop_signal() {
    #[cfg(unix)]
    {
        use tokio::signal::unix::{SignalKind, signal};
        if let Ok(mut term) = signal(SignalKind::terminate()) {
            tokio::select! {
                _ = term.recv() => {}
                _ = tokio::signal::ctrl_c() => {}
            }
            return;
        }
    }
    let _ = tokio::signal::ctrl_c().await;
}
