//! Les messages témoins, écrits par la référence Python : mêmes acceptations, mêmes refus, mêmes octets.
#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]
use aelyra_wire::*;

fn again(group: &str, bytes: &[u8]) -> Option<Vec<u8>> {
    fn go<M: Wire>(b: &[u8]) -> Option<Vec<u8>> {
        M::decode(b).ok().map(|m| m.encode().expect("un message lu doit pouvoir se réécrire"))
    }
    match group {
        "gate" => go::<Gate>(bytes),
        "client_up" => go::<ClientUp>(bytes),
        "client_down" => go::<ClientDown>(bytes),
        "zone_up" => go::<ZoneUp>(bytes),
        "zone_down" => go::<ZoneDown>(bytes),
        "ledger_up" => go::<LedgerUp>(bytes),
        "ledger_down" => go::<LedgerDown>(bytes),
        "voice_up" => go::<VoiceUp>(bytes),
        "voice_down" => go::<VoiceDown>(bytes),
        "talk_up" => go::<TalkUp>(bytes),
        "talk_down" => go::<TalkDown>(bytes),
        "post_up" => go::<PostUp>(bytes),
        "post_down" => go::<PostDown>(bytes),
        _ => panic!("groupe inconnu : {group}"),
    }
}

fn rows() -> Vec<(String, bool, Vec<u8>)> {
    let text = std::fs::read_to_string(concat!(env!("CARGO_MANIFEST_DIR"), "/../../../tests/net/witness.txt")).unwrap();
    text.lines()
        .map(|l| {
            let mut p = l.split(' ');
            let (g, k, h) = (p.next().unwrap(), p.next().unwrap(), p.next().unwrap());
            (g.to_owned(), k == "ok", (0..h.len() / 2).map(|i| u8::from_str_radix(&h[2 * i..2 * i + 2], 16).unwrap()).collect())
        })
        .collect()
}

#[test]
fn same_answers_as_python() {
    let rows = rows();
    assert!(rows.iter().filter(|r| r.1).count() > 150);
    for (i, (group, ok, bytes)) in rows.iter().enumerate() {
        match again(group, bytes) {
            Some(out) => assert!(*ok && out == *bytes, "ligne {} : lu alors que Python refuse, ou réécrit autrement", i + 1),
            None => assert!(!ok, "ligne {} : refusé alors que Python accepte", i + 1),
        }
    }
}

/// Des millions d'octets abîmés : jamais de panique, et tout ce qui se lit se réécrit à l'identique.
#[test]
fn mangled_messages_never_panic() {
    let rows = rows();
    let mut s = 0x9E37_79B9_7F4A_7C15u64;
    let mut dice = move |n: usize| {
        s ^= s << 13;
        s ^= s >> 7;
        s ^= s << 17;
        (s % n.max(1) as u64) as usize
    };
    let rounds = std::env::var("AELYRA_FUZZ").ok().and_then(|v| v.parse().ok()).unwrap_or(200_000);
    let mut read = 0;
    for _ in 0..rounds {
        let (group, _, bytes) = &rows[dice(rows.len())];
        let mut b = bytes.clone();
        for _ in 0..1 + dice(4) {
            match dice(4) {
                0 if !b.is_empty() => {
                    let i = dice(b.len());
                    b[i] = dice(256) as u8;
                }
                1 => b.truncate(dice(b.len() + 1)),
                2 => b.insert(dice(b.len() + 1), dice(256) as u8),
                _ if b.len() > 2 => {
                    let i = dice(b.len() - 1);
                    let j = i + dice((b.len() - i).min(12));
                    let part = b[i..j].to_vec();
                    let at = dice(b.len());
                    b.splice(at..at, part);
                }
                _ => {}
            }
        }
        if let Some(out) = again(group, &b) {
            assert_eq!(out, b, "deux écritures pour une même valeur dans {group}");
            read += 1;
        }
    }
    assert!(read > rounds / 100, "l'essai n'abîme pas assez finement pour être utile");
}

#[test]
fn free_values_stay_bounded() {
    let mut deep = Value::Null;
    for _ in 0..DEPTH {
        deep = Value::List(vec![deep]);
    }
    assert!(deep.encode().is_ok());
    assert_eq!(Value::List(vec![deep]).encode(), Err(Bad::Long));
    assert_eq!(Value::List(vec![Value::Null; NODES]).encode(), Err(Bad::Long));
    assert!(Value::List(vec![Value::Null; NODES - 1]).encode().is_ok());
    // Mille listes qui annoncent chacune quatre mille cases : refusé sans réserver la mémoire annoncée.
    let mut bomb = vec![6u8, 0xE8, 0x03];
    for _ in 0..1000 {
        bomb.extend_from_slice(&[6, 0x00, 0x10]);
    }
    assert!(Value::decode(&bomb).is_err());
    assert_eq!(clip("héhé", 2), "h");
}
