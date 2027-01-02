//! `aelyra-storm [première graine] [nombre de graines] [secondes au plus]`, ou `aelyra-storm rejouer <graine>` pour lire le
//! détail d'un échec.
use aelyra_storm::{Config, Storm, rules, sweep};

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let number = |i: usize, default: u64| args.get(i).and_then(|a| a.parse().ok()).unwrap_or(default);
    let rules = match rules() {
        Ok(r) => r,
        Err(why) => {
            eprintln!("{why}");
            std::process::exit(2);
        }
    };
    if args.first().is_some_and(|a| a == "rejouer") {
        let mut storm = Storm::new(number(1, 1), Config::default(), &rules);
        storm.trace = Some(vec![]);
        let bad = storm.run().to_vec();
        for line in storm.trace.iter().flatten().filter(|l| l.len() > 11) {
            println!("{line}");
        }
        println!("{}{:?}\n{bad:#?}", storm.picture(), storm.score);
        std::process::exit(!bad.is_empty() as i32);
    }
    let start = std::time::Instant::now();
    match sweep(number(0, 1), number(1, 400), std::time::Duration::from_secs(number(2, 3600)), Config::default(), &rules) {
        Ok((played, score)) => println!("{played} graines en {:.1} s, aucune promesse rompue\n{score:#?}", start.elapsed().as_secs_f64()),
        Err((seed, bad)) => {
            println!("graine {seed} : {bad:#?}");
            std::process::exit(1);
        }
    }
}
