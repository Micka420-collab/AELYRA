//! Rejoue une partie écrite par `tests/voice/test_parity.py`, et dit après chaque pas qui entend qui.
//!
//! Une ligne par événement sur l'entrée : l'heure en millisecondes, un mot, puis un message du contrat en hexadécimal. Le son
//! n'existe pas ici, seulement son en-tête : ce qu'on compare, c'est la décision.
#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]
use aelyra_voice::{Action, Event, Relay, Seat, rules::Rules};
use aelyra_wire::{PostDown, PostUp, TalkDown, TalkUp, VoiceDown, VoiceHeld, VoiceWall, Wire};
use serde_json::{Map, Value, json};
use std::{
    collections::{BTreeMap, HashMap},
    io::{BufRead, Write},
};

fn unhex(text: &str) -> Vec<u8> {
    text.as_bytes().chunks(2).map(|two| u8::from_str_radix(std::str::from_utf8(two).unwrap(), 16).unwrap()).collect()
}

fn main() {
    let data = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../design/data");
    let mut relay = Relay::new(Rules::read(&data).unwrap());
    let mut walls: HashMap<(u64, u64), u8> = HashMap::new();
    let mut people: BTreeMap<Seat, String> = BTreeMap::new();
    let mut held: HashMap<Seat, VoiceHeld> = HashMap::new();
    let mut screen = std::io::stdout().lock();
    for line in std::io::stdin().lock().lines() {
        let line = line.unwrap();
        let words: Vec<&str> = line.split(' ').collect();
        let now: u64 = words[0].parse().unwrap();
        let mut events = vec![match words[1] {
            "realm" => {
                let msg = VoiceDown::decode(&unhex(words[2])).unwrap();
                match &msg {
                    VoiceDown::Person { seat, who, .. } => drop(people.insert(*seat, who.clone())),
                    VoiceDown::Leave { seat } => drop(people.remove(seat)),
                    VoiceDown::Hello { .. } => {
                        relay = Relay::new(Rules::read(&data).unwrap());
                        walls.clear();
                        people.clear();
                        held.clear();
                    }
                    _ => {}
                }
                Event::Realm(msg)
            }
            "talk" => Event::Talk { seat: words[2].parse().unwrap(), msg: TalkUp::decode(&unhex(words[3])).unwrap(), lost: 0 },
            "post" => Event::Post { seat: words[2].parse().unwrap(), msg: PostUp::decode(&unhex(words[3])).unwrap() },
            "walls" => {
                walls.insert((words[2].parse().unwrap(), words[3].parse().unwrap()), words[4].parse().unwrap());
                continue;
            }
            "mix" => {
                let bad = relay.audit();
                assert!(bad.is_empty(), "{bad:?}");
                let all: Map<String, Value> = people
                    .iter()
                    .map(|(seat, who)| {
                        let mix: Vec<Value> = relay.mix(who).into_iter().map(|(from, channel, gain)| json!([from, channel.name(), gain])).collect();
                        (who.clone(), json!({ "mix": mix, "held": held.get(seat).unwrap_or(&VoiceHeld::Free).name() }))
                    })
                    .collect();
                writeln!(screen, "{}", Value::Object(all)).unwrap();
                continue;
            }
            _ => Event::Tick,
        }];
        while let Some(event) = events.pop() {
            let mut out = vec![];
            relay.handle(now, event, &mut out);
            for action in out {
                match action {
                    Action::Post { seat, msg: PostDown::Look { pairs } } => {
                        let rows = pairs.into_iter().map(|p| VoiceWall { a: p.a, b: p.b, walls: walls.get(&(p.a, p.b)).copied().unwrap_or(0) }).collect();
                        events.push(Event::Post { seat, msg: PostUp::Walls { rows } });
                    }
                    Action::Talk { seat, msg: TalkDown::Pulse { held: why, .. } } => drop(held.insert(seat, why)),
                    _ => {}
                }
            }
        }
    }
}
