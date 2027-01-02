//! Le relais vocal en service.
use aelyra_voiced::{config::Config, journal, start};
use std::path::Path;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let done = match &args[..] {
        [config] if !config.starts_with('-') => serve(Path::new(config)),
        _ => Err("aelyra-voiced <réglages.json>    démarre le relais vocal ; sa clé se fabrique avec « aelyra-realmd cle voice-<nom>.key »".into()),
    };
    if let Err(why) = done {
        eprintln!("{why}");
        std::process::exit(1);
    }
}

fn serve(path: &Path) -> Result<(), String> {
    keep_nothing()?;
    let config = Config::read(path)?;
    let runtime = tokio::runtime::Builder::new_multi_thread().worker_threads(2).enable_all().build().map_err(|e| e.to_string())?;
    runtime.block_on(async {
        let server = start(config).await?;
        journal(&format!("voix {}, mesures {}, tampons {} et {} octets", server.voice, server.admin, server.buffers.0, server.buffers.1));
        let failed = tokio::select! {
            () = stop_signal() => false,
            () = server.failed() => true,
        };
        if failed {
            return Err("le fil du relais s’est arrêté".to_owned());
        }
        server.stop().await;
        journal("arrêté");
        Ok(())
    })
}

/// Une panne écrit d'ordinaire toute la mémoire sur le disque. Celle du relais contient des voix : elle ne s'écrit nulle part, et
/// aucun autre programme du même compte ne peut la lire.
fn keep_nothing() -> Result<(), String> {
    #[cfg(target_os = "linux")]
    {
        use rustix::process::{DumpableBehavior, Resource, Rlimit, set_dumpable_behavior, setrlimit};
        let none = Rlimit { current: Some(0), maximum: Some(0) };
        setrlimit(Resource::Core, none).and_then(|()| set_dumpable_behavior(DumpableBehavior::NotDumpable)).map_err(|e| format!("mémoire à protéger : {e}"))?;
    }
    Ok(())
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
