//! Quelques mondes à chaque essai. Pour en jouer des centaines : `cargo run --release -p aelyra-storm -- 1 1000 60`.
use aelyra_storm::{Config, Storm, rules, sweep};
use std::time::Duration;

#[test]
fn quelques_tempetes_sans_promesse_rompue() {
    let (played, score) = sweep(1, 12, Duration::from_secs(60), Config::default(), &rules().unwrap()).unwrap_or_else(|(seed, bad)| panic!("graine {seed} : {bad:#?}"));
    assert!(played >= 4, "{played} mondes en une minute : la machine est trop lente pour conclure");
    // Une tempête sans panne ne prouverait rien.
    let faults = [
        score.realm_crashes,
        score.realm_pauses,
        score.disk_stalls,
        score.zone_crashes,
        score.zone_stops,
        score.zone_pauses,
        score.twins,
        score.lies,
        score.splits,
        score.ledger_cuts,
        score.ledger_crashes,
        score.ledger_changes,
        score.relay_cuts,
        score.relay_pauses,
        score.relay_crashes,
        score.renewals,
        score.reports,
    ];
    assert!(faults.iter().all(|n| *n > 0) && score.transfers > 100 && score.swaps > 10 && score.promised > 100, "{score:?}");
}

#[test]
fn une_graine_se_rejoue_a_l_identique() {
    let rules = rules().unwrap();
    let play = || {
        let mut s = Storm::new(5, Config { people: 6, storm: 120_000, calm: 120_000, ..Config::default() }, &rules); // plus long que le bail d'un grand livre disparu
        s.trace = Some(vec![]);
        assert_eq!(s.run(), Vec::<String>::new());
        s.trace
    };
    assert!(play() == play());
}
