//! Le Royaume seul, sans réseau : ce que chacun peut demander, et ce qu'il obtient. Les pannes au hasard sont dans `aelyra-storm`.
#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]
mod monde;
use aelyra_realm::{Action, Birth, Event, Link, clean, rules::Rules};
use aelyra_wire::*;
use monde::*;

// -- portes et horaires -------------------------------------------------------------------

#[test]
fn une_porte_ne_s_ouvre_que_d_ici_et_a_l_heure() {
    let (mut w, _, _) = World::open();
    w.enter(1);
    for (door, why) in [
        ("lift_cindre", "Cette porte n’est pas ici."),
        ("nulle_part", "Cette porte n’existe pas."),
        ("hand:cindre", "Cette ville ne marche pas."),
        ("hand:atlantide", "Cette ville n’existe pas."),
        ("exit", "Il n’y a rien à quitter ici."),
        ("run", "Tu ne participes à aucun donjon."),
        ("layer", "Cette porte n’existe pas."),
    ] {
        assert_eq!(w.door("c:p1", door).as_deref(), Some(why), "{door}");
    }
    assert_eq!(w.region("c:p1"), "orea");
    assert_eq!(w.door("c:p1", "jetty"), None);
    assert_eq!(w.region("c:p1"), "furrow");
    assert_eq!(w.door("c:p1", "lift_ostrelle"), None);
    // La main n'est tendue que pendant le croisement, et seulement entre les deux villes qui se croisent.
    let (a, b) = (w.realm.rules.region("ostrelle").unwrap(), w.realm.rules.region("cindre").unwrap());
    let walker = |r: usize| w.realm.rules.regions[r].walker.unwrap();
    let m = w.realm.rules.meeting(walker(a), walker(b), w.now).unwrap();
    assert!(m.open > w.now);
    assert_eq!(w.door("c:p1", "hand:cindre").as_deref(), Some("La main n’est pas tendue vers Cindre en ce moment."));
    w.wait(m.open - w.now - 1);
    assert!(w.door("c:p1", "hand:cindre").is_some(), "une milliseconde trop tôt");
    w.wait(1);
    let others = ["vesperine", "aumelin"].into_iter().filter(|c| w.door("c:p1", &format!("hand:{c}")).is_none()).count();
    assert_eq!(others, 0, "une autre ville s'est ouverte en même temps");
    assert_eq!(w.door("c:p1", "hand:cindre"), None);
    assert_eq!(w.region("c:p1"), "cindre");
    w.wait(m.close - w.now + 1);
    assert!(w.door("c:p1", "hand:ostrelle").is_some(), "une milliseconde trop tard");
}

#[test]
fn les_croisements_sont_ceux_de_la_carte() {
    let r = rules();
    // La carte calcule ses horaires en Python, à partir de la même table. Les deux doivent tomber d'accord à la seconde.
    let script = "
import json
from tools.world.ronde import Ronde
r = Ronde.load()
ids = {w.city: w.id for w in r.walkers}
print(json.dumps([[ids[m.a], ids[m.b], round(m.start * 1000), round(m.end * 1000)] for m in r.meetings(1800000000, 1800086400)]))
";
    let out = std::process::Command::new("python3").args(["-c", script]).current_dir(data().join("../..")).output().expect("python3 est nécessaire");
    assert!(out.status.success(), "{}", String::from_utf8_lossy(&out.stderr));
    let rows: Vec<serde_json::Value> = serde_json::from_slice(&out.stdout).unwrap();
    assert!(rows.len() >= 20, "{} croisements en un jour", rows.len());
    let walker = |j: &serde_json::Value| r.walkers.iter().position(|w| w.id == j.as_str().unwrap()).unwrap();
    for row in &rows {
        let (a, b, start, end) = (walker(&row[0]), walker(&row[1]), row[2].as_u64().unwrap(), row[3].as_u64().unwrap());
        for (x, y) in [(a, b), (b, a)] {
            let m = r.meeting(x, y, (start + end) / 2).unwrap();
            assert_eq!((m.open, m.close), (start, end), "{row}");
            assert!(r.meeting(x, y, end + 1).unwrap().open > end);
        }
    }
    // Deux villes d'une même piste ne se croisent jamais.
    let same = r.walkers.iter().enumerate().flat_map(|(i, a)| r.walkers.iter().enumerate().filter(move |(j, b)| i != *j && a.inner == b.inner).map(move |(j, _)| (i, j)));
    assert!(same.clone().count() > 0 && same.into_iter().all(|(i, j)| r.meeting(i, j, START).is_none()));
}

#[test]
fn on_ne_monte_pas_en_ville_en_sortant_d_une_zone_de_combat() {
    let (mut w, zone, ledger) = World::open();
    w.enter(1);
    let danger =
        w.realm.rules.pvp_zones.iter().find(|z| w.realm.rules.zone_region[*z] == w.realm.rules.region("orea").unwrap()).cloned().expect("une zone de combat à Oréa");
    let mut n = 0;
    let mut go = |w: &mut World, to: &str| {
        n += 1;
        let (_, epoch, _) = w.held("c:p1");
        let asked = w.fact(zone, ledger, n, ("c:p1", epoch), "zone", &[to]);
        if let Some(n) = asked {
            w.did(ledger, n);
        }
        asked.is_some()
    };
    assert!(!go(&mut w, "cindre"), "une zone d'une autre région n'est pas un lieu possible");
    assert!(go(&mut w, &danger));
    assert!(w.door("c:p1", "boat_cindre").unwrap().starts_with("Tu sors d’une zone de combat"));
    assert!(go(&mut w, "orea_quay"));
    assert!(w.door("c:p1", "boat_cindre").unwrap().starts_with("Tu sors d’une zone de combat"));
    w.wait(w.realm.rules.pvp_lock);
    assert_eq!(w.door("c:p1", "boat_cindre"), None);
}

// -- époques -------------------------------------------------------------------------------

#[test]
fn une_epoque_revolue_ne_vaut_plus_rien() {
    let (mut w, zone, _) = World::open();
    let me = w.enter(1);
    let (_, old, scene) = w.held("c:p1");
    assert_eq!(w.door("c:p1", "jetty"), None);
    let (_, new, _) = w.held("c:p1");
    assert!(new > old);
    let who = || "c:p1".to_owned();
    let false_one = || Dossier { epoch: old, rev: 99, state: b"faux".to_vec() };
    let before = format!("{:?}", w.realm.person("c:p1"));
    // Un serveur figé puis réveillé répète ce qu'il croyait vrai. Rien n'en reste.
    for msg in [
        ZoneUp::Ready { who: who(), epoch: old },
        ZoneUp::Arrived { who: who(), epoch: old },
        ZoneUp::Door { who: who(), epoch: old, door: "jetty".into() },
        ZoneUp::Stays { who: who(), epoch: old, why: "Tu te bats encore.".into() },
        ZoneUp::Keep { who: who(), dossier: false_one() },
        ZoneUp::Gone { who: who(), epoch: old, exit: Exit::Lost, dossier: false_one() },
    ] {
        w.from_zone(zone, msg);
        assert_eq!(format!("{:?}", w.realm.person("c:p1")), before);
    }
    // Un autre serveur ne parle pas non plus pour quelqu'un qu'il ne tient pas, même à la bonne époque.
    let z2 = w.zone("z2", 4);
    w.hear::<ZoneDown>(z2);
    let id = fact_id(&w.zones[&z2], 5);
    for msg in [
        ZoneUp::Fact { n: 5, id, who: who(), epoch: new, kind: "slain".into(), args: vec![] },
        ZoneUp::Arrived { who: who(), epoch: new },
        ZoneUp::Gone { who: who(), epoch: new, exit: Exit::Quit, dossier: Dossier { epoch: new, rev: 99, state: b"faux".to_vec() } },
        ZoneUp::Closed { scene },
    ] {
        w.from_zone(z2, msg);
        assert_eq!(format!("{:?}", w.realm.person("c:p1")), before);
    }
    let said = w.hear::<ZoneDown>(z2);
    assert!(said.iter().any(|m| matches!(m, ZoneDown::Noted { n: 5, ok: false, .. })) && said.iter().any(|m| matches!(m, ZoneDown::Drop { .. })));
    assert_eq!(w.region("c:p1"), "furrow");
    assert!(!w.hear::<ClientDown>(me).iter().any(|m| matches!(m, ClientDown::Wait { why: Delay::Outside, .. })));
}

#[test]
fn chaque_place_a_son_ticket() {
    let (mut w, _, _) = World::open();
    let mut seen = std::collections::BTreeSet::new();
    let me = w.knock(1);
    for door in ["jetty", "lift_cindre", "boat_cindre", "jetty"] {
        w.door("c:p1", door);
    }
    let seats: Vec<_> =
        w.hear::<ClientDown>(me).into_iter().filter_map(|m| if let ClientDown::Seat { ticket, key, .. } = m { Some((ticket, key)) } else { None }).collect();
    assert_eq!(seats.len(), 5);
    assert!(seats.iter().all(|(t, k)| seen.insert(t.to_vec()) && seen.insert(k.to_vec())), "un ticket ou une clé a servi deux fois");
}

// -- comptes ---------------------------------------------------------------------------------

/// Le message que reçoit une personne dont le choix est refusé.
fn refused(w: &mut World, link: Link, who: &str) -> Vec<String> {
    w.hear::<ClientDown>(link);
    w.up(link, ClientUp::Enter { who: who.into() });
    refusals(w.hear(link))
}

#[test]
fn un_compte_ne_joue_que_ses_personnages_et_un_seul_a_la_fois() {
    let (mut w, zone, ledger) = World::open();
    let me = w.enter(1);
    w.hero("c:deux", "compte 1", "Deuxième");
    // Le personnage d'un autre compte : refusé, et la personne en place ne sent rien.
    let thief = w.client(2);
    w.hear::<ZoneDown>(zone);
    assert_eq!(refused(&mut w, thief, "c:p1"), ["Ce personnage n’existe pas."]);
    assert_eq!(refused(&mut w, thief, "c:inconnu"), ["Ce personnage n’existe pas."]);
    assert!(w.hear::<ZoneDown>(zone).is_empty() && w.hear::<ClientDown>(me).is_empty());
    // Sans personnage, tout ce qui parle en son nom attend ; ce qui parle au nom du compte passe.
    for msg in [ClientUp::Join, say(Channel::Zone, "", "bonjour"), party(PartyAct::Invite, "c:p1")] {
        w.up(thief, msg);
    }
    assert_eq!(refusals(w.hear(thief)), ["Choisis d’abord un personnage."; 3]);
    w.hear::<LedgerDown>(ledger);
    w.up(thief, act("1:a", "bank.deposit"));
    assert!(matches!(w.hear::<ClientDown>(thief)[..], [ClientDown::Again { .. }]));
    w.up(thief, act("1:b", "hero.create"));
    w.up(thief, ClientUp::Ask { n: 1, view: "heroes".into(), args: vec![] });
    let asked: Vec<String> = w
        .hear::<LedgerDown>(ledger)
        .into_iter()
        .filter_map(|m| if let LedgerDown::Act { who, .. } | LedgerDown::Ask { who, .. } = m { Some(who) } else { None })
        .collect();
    assert_eq!(asked, ["@compte 2", "@compte 2"]);
    // Changer de personnage : d'abord sortir, puis attendre que le corps du premier ait quitté le monde.
    assert_eq!(refused(&mut w, me, "c:deux"), ["Tu joues déjà un autre personnage."]);
    let (_, epoch, _) = w.held("c:p1");
    w.up(me, ClientUp::Leave);
    let me = w.client(1);
    assert_eq!(refused(&mut w, me, "c:deux"), ["Ton autre personnage quitte encore le monde. Réessaie dans un instant."]);
    w.zones.get_mut(&zone).unwrap().people.remove("c:p1");
    w.from_zone(zone, ZoneUp::Gone { who: "c:p1".into(), epoch, exit: Exit::Quit, dossier: Dossier { epoch, rev: 2, state: b"sorti".to_vec() } });
    assert_eq!(refused(&mut w, me, "c:deux"), Vec::<String>::new());
    assert_eq!((w.region("c:deux"), w.region("c:p1")), ("orea".into(), String::new()));
}

#[test]
fn chaque_demande_d_entree_a_sa_reponse() {
    let (mut w, _, _) = World::open();
    let me = w.knock(1);
    for _ in 0..3 {
        // Le jeu redemande tant qu'il n'a pas entendu « oui » : un refus venu d'une autre demande a pu couvrir la première réponse.
        let said = w.hear::<ClientDown>(me);
        assert!(said.iter().any(|m| matches!(m, ClientDown::Playing { who, name } if who == "c:p1" && name == "Joueur 1")), "{said:?}");
        assert!(said.iter().any(|m| matches!(m, ClientDown::Seat { .. })), "{said:?}");
        w.up(me, ClientUp::Enter { who: "c:p1".into() });
    }
}

#[test]
fn un_choix_fait_sans_grand_livre_aboutit_des_son_retour() {
    let mut w = World::new(rules(), birth());
    w.zone("z1", 12);
    let me = w.knock(1);
    assert!(matches!(w.hear::<ClientDown>(me)[..], [ClientDown::Welcome { .. }, ClientDown::Wait { why: Delay::Waking, .. }]));
    w.ledger();
    let said = w.hear::<ClientDown>(me);
    assert!(said.iter().any(|m| matches!(m, ClientDown::Playing { who, name } if who == "c:p1" && name == "Joueur 1")), "{said:?}");
    assert_eq!(w.region("c:p1"), "orea");
}

#[test]
fn un_personnage_supprime_ne_laisse_rien() {
    let (mut w, zone, ledger) = World::open();
    let (me, friend) = (w.enter(1), w.enter(2));
    w.up(me, party(PartyAct::Invite, "c:p2"));
    w.up(friend, party(PartyAct::Accept, "c:p1"));
    // Dans le monde, il ne se supprime pas ; sa phrase dit pourquoi.
    let delete = |key: &str| ClientUp::Act { key: key.into(), command: "hero.delete".into(), args: vec![Value::Text("c:p1".into()), Value::Text("Joueur 1".into())] };
    w.hear::<ClientDown>(me);
    w.hear::<LedgerDown>(ledger);
    w.up(me, delete("1:a"));
    let said = w.hear::<ClientDown>(me);
    let busy = |r: &Value| matches!(r, Value::Map(m) if m[0] == ("code".into(), Value::Text("busy".into())));
    assert!(matches!(&said[..], [ClientDown::Done { ok: false, result, why, .. }] if busy(result) && why.contains("encore dans le monde")), "{said:?}");
    assert!(w.hear::<LedgerDown>(ledger).is_empty());
    // Le grand livre l'efface quand même, par exemple à la demande de l'équipe : ni corps, ni place dans un groupe.
    w.hear::<ZoneDown>(zone);
    w.from_ledger(ledger, LedgerUp::Erased { who: "c:p1".into() });
    assert!(w.hear::<ZoneDown>(zone).iter().any(|m| matches!(m, ZoneDown::Drop { who, .. } if who == "c:p1")));
    assert!(w.realm.person("c:p1").is_none() && w.realm.party_of("c:p2").is_none());
    assert_eq!(w.realm.bonds("c:p2").party, 0);
}

#[test]
fn la_porte_fermee_a_un_compte_l_est_a_tous_ses_personnages() {
    let (mut w, zone, _) = World::open();
    w.hero("c:deux", "compte 1", "Deuxième");
    let (me, other) = (w.enter(1), w.enter(2));
    w.hear::<ZoneDown>(zone);
    let until = w.now + 3_600_000;
    w.event(Event::Expel { who: "@compte 1".into(), until });
    assert!(matches!(w.hear::<ClientDown>(me).last(), Some(ClientDown::Closed { why: End::Expelled, .. })));
    assert!(w.hear::<ZoneDown>(zone).iter().any(|m| matches!(m, ZoneDown::Release { who, now: true, .. } if who == "c:p1")));
    assert_eq!((w.region("c:p1"), w.region("c:p2")), (String::new(), "orea".into()));
    let back = w.client(1);
    assert!(matches!(w.hear::<ClientDown>(back)[..], [ClientDown::Closed { why: End::Expelled, .. }]));
    // Une heure plus tard, la porte est rouverte d'elle-même. Un seul personnage peut aussi être visé : le compte garde les autres.
    w.wait(3_600_000);
    w.event(Event::Expel { who: "c:p1".into(), until: w.now + 1000 });
    let back = w.client(1);
    assert_eq!(refused(&mut w, back, "c:p1"), ["L’équipe a fermé l’accès à ce personnage pour un temps."]);
    assert_eq!(refused(&mut w, back, "c:deux"), Vec::<String>::new());
    assert!(w.hear::<ClientDown>(other).iter().all(|m| !matches!(m, ClientDown::Closed { .. })));
}

// -- débits ----------------------------------------------------------------------------------

#[test]
fn le_debit_de_chacun_est_borne_et_le_voisin_ne_sent_rien() {
    let (mut w, _, ledger) = World::open();
    let (me, other) = (w.enter(1), w.enter(2));
    let limits = w.realm.rules.limits.clone();
    // Une demande au grand livre refusée pour son débit n'est jamais dite « refusée » : elle a pu être faite avant.
    w.hear::<LedgerDown>(ledger);
    for i in 0..limits.act.burst as u32 + 5 {
        w.up(me, act(&format!("1:a{i}"), "bank.deposit"));
        for m in w.hear::<LedgerDown>(ledger) {
            if let LedgerDown::Act { n, .. } = m {
                w.did(ledger, n);
            }
        }
    }
    let said = w.hear::<ClientDown>(me);
    let (done, again) =
        (said.iter().filter(|m| matches!(m, ClientDown::Done { ok: true, .. })).count(), said.iter().filter(|m| matches!(m, ClientDown::Again { .. })).count());
    assert_eq!((done, again, said.len()), (limits.act.burst as usize, 5, limits.act.burst as usize + 5));
    for i in 0..limits.say.burst as u32 + 2 {
        w.up(me, say(Channel::Zone, "", &format!("phrase {i}")));
    }
    assert_eq!(refusals(w.hear(me)), ["Doucement : réessaie dans 2 s."; 2]);
    assert_eq!(phrases(w.hear(other)).len(), limits.say.burst as usize);
    // Les seaux se remplissent avec le temps, chacun à son rythme.
    w.wait(2000);
    w.hear::<ClientDown>(me);
    w.up(me, say(Channel::Zone, "", "me revoilà"));
    assert_eq!(phrases(w.hear(me)), ["me revoilà"]);
    // Insister coupe la connexion, et le dit. L'autre personne continue.
    for _ in 0..200 {
        w.up(me, ClientUp::Ask { n: 1, view: "me".into(), args: vec![] });
    }
    assert!(matches!(w.hear::<ClientDown>(me).last(), Some(ClientDown::Closed { why: End::Flood, .. })));
    assert!(matches!(w.side.last(), Some(Action::Signal { kind: "débit", .. })));
    w.up(other, ClientUp::Ping { t: 1 });
    assert!(w.hear::<ClientDown>(other).iter().any(|m| matches!(m, ClientDown::Pong { .. })));
}

// -- grand livre -------------------------------------------------------------------------------

#[test]
fn seul_le_grand_livre_dit_qu_une_demande_est_faite_ou_refusee() {
    let (mut w, zone, ledger) = World::open();
    let me = w.enter(1);
    w.hear::<LedgerDown>(ledger);
    let only = |all: Vec<ClientDown>| {
        assert_eq!(all.len(), 1, "{all:?}");
        all.into_iter().next().unwrap()
    };
    // Ce qui n'a jamais pu être fait est refusé pour de bon, sans déranger le grand livre.
    for (key, command) in
        [("", "bank.deposit"), ("1", "bank.deposit"), ("1:a b", "bank.deposit"), ("x:1", "bank.deposit"), ("1:1", "dungeon.enter"), ("1:2", "tide.haul")]
    {
        w.up(me, act(key, command));
        assert!(matches!(only(w.hear(me)), ClientDown::Done { ok: false, .. }), "{key} {command}");
    }
    assert!(w.hear::<LedgerDown>(ledger).is_empty());
    // Sans réponse à temps : « renvoie », puis la vraie réponse, trop tardive, ne dit plus rien.
    w.up(me, act("1:x", "bank.deposit"));
    let LedgerDown::Act { n, recall: false, .. } = w.hear::<LedgerDown>(ledger).remove(0) else { panic!() };
    w.hush(w.realm.rules.times.ledger);
    assert!(matches!(only(w.hear(me)), ClientDown::Again { key, .. } if key == "1:x"));
    w.did(ledger, n);
    assert!(w.hear::<ClientDown>(me).is_empty());
    // Hors du monde, la demande part comme un simple rappel : le grand livre redit, il ne fait rien de neuf.
    w.deaf.push(("z1", "expect"));
    let out = w.knock(9);
    w.hear::<LedgerDown>(ledger);
    w.up(out, act("1:y", "bank.deposit"));
    assert!(matches!(w.hear::<LedgerDown>(ledger)[..], [LedgerDown::Act { recall: true, .. }]));
    w.leave(out);
    w.deaf.clear();
    // Trop de demandes en attente : la suivante attend aussi.
    w.wait(10_000);
    w.hear::<ClientDown>(me);
    w.hear::<LedgerDown>(ledger);
    for i in 0..=w.realm.rules.in_flight {
        w.up(me, act(&format!("1:f{i}"), "bank.deposit"));
    }
    assert_eq!(w.hear::<LedgerDown>(ledger).len(), w.realm.rules.in_flight as usize);
    assert!(matches!(only(w.hear(me)), ClientDown::Again { .. }));
    // Le grand livre meurt : chaque demande en cours reçoit « renvoie », et chaque fait « plus tard ».
    let (_, epoch, _) = w.held("c:p1");
    assert!(w.fact(zone, ledger, 77, ("c:p1", epoch), "slain", &[]).is_some());
    w.hear::<ZoneDown>(zone);
    w.leave(ledger);
    assert_eq!(w.hear::<ClientDown>(me).iter().filter(|m| matches!(m, ClientDown::Again { .. })).count(), w.realm.rules.in_flight as usize);
    assert!(matches!(w.hear::<ZoneDown>(zone)[..], [ZoneDown::Later { n: 77 }]));
}

#[test]
fn un_seul_grand_livre_et_jamais_un_plus_ancien() {
    let (mut w, zone, first) = World::open();
    let away = |w: &mut World, link| w.hear::<LedgerDown>(link).iter().any(|m| matches!(m, LedgerDown::Away { .. }));
    let boot = w.books[&first];
    // Un second démarre pendant que le premier vit : ce serait une deuxième banque, vide. Il attend.
    let second = w.ledger();
    assert!(away(&mut w, second) && !away(&mut w, first));
    // Il tient le verrou du premier, donc le premier est mort : il prend sa place aussitôt, et les zones l'apprennent.
    let heir = w.ledger_born(None, vec![boot]);
    let new = w.books[&heir];
    assert!(new > boot && away(&mut w, first) && !away(&mut w, heir) && !w.books.contains_key(&first));
    assert!(w.hear::<ZoneDown>(zone).iter().any(|m| matches!(m, ZoneDown::World { topic, value: Value::Int(b) } if topic == "ledger" && *b == new as i64)));
    // Même quand le bon est coupé, l'ancien ne reprend pas la banque. Le Royaume suivant s'en souvient aussi.
    w.leave(heir);
    let back = w.ledger_born(Some(boot), vec![]);
    assert!(away(&mut w, back) && !w.realm.has_ledger());
    w.reborn(w.now + 1000);
    let back = w.ledger_born(Some(boot), vec![]);
    assert!(away(&mut w, back) && !w.realm.has_ledger());
    // Une naissance que le Royaume n'a jamais donnée ferait renvoyer tous les suivants.
    let future = w.ledger_born(Some(new + (3_600_000 << 20)), vec![new]);
    assert!(away(&mut w, future) && !w.realm.has_ledger());
    let same = w.ledger_back();
    assert!(!away(&mut w, same) && w.realm.has_ledger());
}

// -- réveil ----------------------------------------------------------------------------------------

#[test]
fn rien_ne_bouge_avant_le_reveil() {
    let lease = 90_000;
    let mut w = World::new(rules(), Birth { awaited: vec![("z1".into(), 1), ("z2".into(), 1)], lease, ..birth() });
    let ledger = w.ledger();
    let me = w.knock(1);
    assert!(w.hear::<ClientDown>(me).iter().any(|m| matches!(m, ClientDown::Wait { why: Delay::Waking, .. })));
    w.up(me, act("1:a", "bank.deposit"));
    assert!(matches!(w.hear::<ClientDown>(me)[..], [ClientDown::Again { .. }]));
    // Un serveur sur deux a parlé : l'autre tient peut-être cette personne. Son bail, plus long hier qu'aujourd'hui, compte encore.
    let z1 = w.plug(Host::new("z1", 1, 12));
    w.wait(lease);
    assert!(!w.realm.awake());
    assert!(!w.hear::<ZoneDown>(z1).iter().any(|m| matches!(m, ZoneDown::Expect { .. } | ZoneDown::Open { .. })));
    assert!(w.hear::<LedgerDown>(ledger).iter().all(|m| !matches!(m, LedgerDown::Act { .. } | LedgerDown::Place { .. })));
    w.wait(w.realm.rules.times.lease_margin);
    assert!(w.realm.awake());
    assert_eq!(w.region("c:p1"), "orea");
}

// -- couches et donjons --------------------------------------------------------------------------------

#[test]
fn un_donjon_passe_avant_les_places_de_reserve() {
    // Six régions gardent une couche en permanence. Avec huit places, une seule est libre pour un donjon après la réserve d'Oréa.
    let mut few = rules();
    let orea = few.region("orea").unwrap();
    (few.regions[orea].soft, few.regions[orea].hard) = (2, 4);
    let mut w = World::new(few, birth());
    let (_, ledger) = (w.zone("z1", 8), w.ledger());
    let team: Vec<Link> = (1..=2).map(|n| w.enter(n)).collect();
    w.wait(20_000);
    let layers = |w: &World, region: &str| w.realm.scenes().filter(|s| w.realm.rules.regions[s.region].id == region).count();
    assert_eq!((layers(&w, "orea"), layers(&w, "dungeon"), w.realm.scenes().count()), (2, 0, 7), "Oréa pleine jusqu'à son confort ouvre une couche de plus");
    let from = |w: &mut World, msg| w.event(Event::FromLedger { link: ledger, msg });
    from(&mut w, run("r1", &["c:p1"], true));
    assert_eq!((w.region("c:p1"), w.region("c:p2")), ("dungeon".into(), "orea".into()));
    // Plus rien de libre : la couche de réserve d'Oréa, vide, cède sa place, et personne n'a rien eu à redemander.
    w.enter(3);
    w.wait(10_000);
    assert_eq!((layers(&w, "orea"), w.realm.scenes().count()), (2, 8));
    from(&mut w, run("r2", &["c:p2"], true));
    assert_eq!((w.region("c:p2"), layers(&w, "orea"), layers(&w, "dungeon")), ("dungeon".into(), 1, 2));
    // Cette fois tout est vraiment pris : la personne est prévenue, puis conduite dès qu'une salle se libère.
    let third = w.clients.iter().find(|(_, who)| *who == "c:p3").map(|(l, _)| *l).unwrap();
    w.hear::<ClientDown>(third);
    from(&mut w, run("r3", &["c:p3"], true));
    assert!(w.hear::<ClientDown>(third).iter().any(|m| matches!(m, ClientDown::Notice { text, .. } if text.starts_with("Toutes les salles sont prises"))));
    assert_eq!((w.region("c:p3"), w.realm.expecting()), ("orea".into(), 1));
    from(&mut w, LedgerUp::Over { run: "r1".into() });
    assert_eq!(w.door("c:p1", "exit"), None);
    w.wait(w.realm.rules.scaling.empty_instance + 10_000);
    assert_eq!((w.region("c:p1"), w.region("c:p3"), w.realm.expecting()), ("orea".into(), "dungeon".into(), 0));
    assert_eq!(team.len(), 2);
}

#[test]
fn un_serveur_qui_arrive_prend_sa_part() {
    let mut w = World::new(rules(), birth());
    let (_, _) = (w.zone("z1", 8), w.ledger());
    let first = w.enter(1);
    w.wait(6_000);
    let held = |w: &World, zone: &str| w.realm.scenes().filter(|s| s.zone == zone && s.open && !s.closing).count();
    assert_eq!(held(&w, "z1"), 6, "le premier arrivé ouvre tout");
    w.hear::<ClientDown>(first);
    w.zone("z2", 8);
    for _ in 0..60 {
        w.wait(500);
        assert!(w.realm.scenes().filter(|s| !s.open || s.closing).count() <= 2, "une région vide à la fois : l'une se ferme pendant que l'autre s'ouvre");
    }
    assert_eq!((held(&w, "z1"), held(&w, "z2")), (3, 3));
    let moved: Vec<ClientDown> = w.hear::<ClientDown>(first).into_iter().filter(|m| !matches!(m, ClientDown::Pong { .. })).collect();
    assert!(moved.is_empty(), "personne n'est déplacé : {moved:?}");
    assert_eq!(w.region("c:p1"), "orea");
    // Puis plus rien ne bouge : l'écart qui reste ne vaut pas un détour.
    let before: Vec<_> = w.realm.scenes().map(|s| (s.id, s.zone.clone())).collect();
    w.wait(300_000);
    assert_eq!(w.realm.scenes().map(|s| (s.id, s.zone.clone())).collect::<Vec<_>>(), before);
}

#[test]
fn une_salle_n_accueille_que_son_groupe() {
    let (mut w, _, ledger) = World::open();
    let (a, b) = (w.enter(1), w.enter(2));
    w.up(a, party(PartyAct::Invite, "c:p2"));
    w.up(b, party(PartyAct::Accept, "c:p1"));
    w.event(Event::FromLedger { link: ledger, msg: run("r1", &["c:p1"], true) });
    assert_eq!((w.region("c:p1"), w.region("c:p2")), ("dungeon".into(), "orea".into()));
    // Même en groupe, celle qui n'est pas de l'expédition n'entre ni par la porte, ni en rejoignant.
    assert_eq!(w.door("c:p2", "run").as_deref(), Some("Tu ne participes à aucun donjon."));
    w.hear::<ClientDown>(b);
    w.up(b, ClientUp::Join);
    assert_eq!(refusals(w.hear(b)), ["Ton groupe est ailleurs : Donjon."]);
    // Une nouvelle liste du grand livre l'accepte.
    w.event(Event::FromLedger {
        link: ledger,
        msg: LedgerUp::Run { run: "r1".into(), dungeon: "dg_underways".into(), members: vec!["c:p1".into(), "c:p2".into()], fresh: false },
    });
    assert_eq!(w.door("c:p2", "run"), None);
    assert_eq!(w.region("c:p2"), "dungeon");
    // Elle quitte l'expédition par la commande, sans prendre la porte : la salle la reconduit, les autres continuent.
    w.event(Event::FromLedger { link: ledger, msg: run("r1", &["c:p1"], false) });
    assert_eq!((w.region("c:p1"), w.region("c:p2")), ("dungeon".into(), "orea".into()));
}

// -- discussion et groupes ----------------------------------------------------------------------------------

#[test]
fn les_blocages_valent_dans_les_deux_sens_et_ne_se_devinent_pas() {
    let (mut w, zone, ledger) = World::open();
    let links: Vec<Link> = (1..=4).map(|n| w.enter(n)).collect();
    let (a, b, c) = (links[0], links[1], links[2]);
    w.from_ledger(ledger, shut("c:p2", &["compte 3"], &["compte 1"]));
    for n in 1..=3 {
        w.event(Event::FromLedger { link: ledger, msg: LedgerUp::Ties { who: format!("c:p{n}"), guild: "g:1".into(), party_open_ms: 0, guild_open_ms: 0 } });
    }
    links.iter().for_each(|l| drop(w.hear::<ClientDown>(*l)));
    // c:p2 a bloqué c:p1 et mis c:p3 en sourdine. Le blocage vaut aussi dans l'autre sens, la sourdine non.
    for channel in [Channel::Zone, Channel::Guild, Channel::Trade] {
        for (link, text, heard) in [(a, "de a", [true, false, true]), (b, "de b", [false, true, true]), (c, "de c", [true, false, true])] {
            w.up(link, say(channel, "", text));
            let got = [a, b, c].map(|l| phrases(w.hear(l)) == [text]);
            assert_eq!(got, heard, "{channel:?} {text}");
        }
    }
    // De près, seule la zone sait qui entend ; elle ne peut nommer que des gens de la même scène.
    w.door("c:p4", "jetty");
    w.hear::<ZoneDown>(zone);
    links.iter().for_each(|l| drop(w.hear::<ClientDown>(*l)));
    w.up(a, say(Channel::Near, "", "tout bas"));
    let Some(ZoneDown::Listen { n, .. }) = w.hear::<ZoneDown>(zone).into_iter().find(|m| matches!(m, ZoneDown::Listen { .. })) else { panic!() };
    w.event(Event::FromZone { link: zone, msg: ZoneUp::Ears { n, who: vec!["c:p2".into(), "c:p3".into(), "c:p4".into(), "c:inconnu".into()] } });
    assert_eq!([0, 1, 2, 3].map(|i| phrases(w.hear(links[i])).len()), [1, 0, 1, 0]);
    // Absente ou inconnue : le même refus, au mot près.
    w.leave(links[3]);
    w.wait(20_000);
    let asks = |w: &mut World, from: Link, msg: ClientUp| {
        links.iter().for_each(|l| drop(w.hear::<ClientDown>(*l)));
        w.up(from, msg);
        w.hear::<ClientDown>(from)
    };
    for to in ["c:p4", "personne"] {
        for msg in [say(Channel::Whisper, to, "psst"), party(PartyAct::Invite, to)] {
            assert_eq!(refusals(asks(&mut w, a, msg)), ["Cette personne n’est pas joignable."], "{to}");
        }
        w.wait(10_000);
    }
    // Bloquée ou coupée : tout part comme d'habitude, et rien n'arrive. Un refus dirait qui a bloqué qui, à tous les amis de ses amis.
    for (from, to, name) in [(a, b, "Joueur 2"), (c, b, "c:p2"), (b, a, "c:p1")] {
        let said = asks(&mut w, from, say(Channel::Whisper, name, "psst"));
        assert!(matches!(&said[..], [ClientDown::Heard { channel: Channel::Whisper, text, to, .. }] if text == "psst" && to.starts_with("Joueur")), "{said:?}");
        assert_eq!(w.hear::<ClientDown>(to), [], "de {from} à {to}");
        w.wait(5000);
    }
    // Un mot à une amie arrive aux deux, et à personne d'autre. Le nom affiché suffit, sans tenir compte des majuscules.
    links.iter().for_each(|l| drop(w.hear::<ClientDown>(*l)));
    w.up(a, say(Channel::Whisper, "joueur 3", "bonjour"));
    assert_eq!([a, b, c].map(|l| phrases(w.hear(l)).len()), [1, 0, 1]);
}

/// Une invitation tue se voit comme une invitation restée sans réponse : même silence, puis la même phrase, à la même heure.
#[test]
fn une_invitation_tue_ressemble_a_une_invitation_sans_reponse() {
    let mut seen = vec![];
    for lists in [[&[][..], &[][..]], [&["compte 1"], &[]], [&[], &["compte 1"]]] {
        let (mut w, _, ledger) = World::open();
        let (a, b) = (w.enter(1), w.enter(2));
        w.from_ledger(ledger, shut("c:p2", lists[0], lists[1]));
        w.hear::<ClientDown>(a);
        w.up(a, party(PartyAct::Invite, "c:p2"));
        w.up(a, party(PartyAct::Invite, "c:p2"));
        let silent = lists.iter().any(|l| !l.is_empty());
        assert_eq!(w.hear::<ClientDown>(b).iter().filter(|m| matches!(m, ClientDown::Invited { .. })).count(), usize::from(!silent));
        if silent {
            // Elle ne peut pas l'accepter non plus, même en devinant qu'elle existe.
            for from in ["c:p1", ""] {
                w.up(b, party(PartyAct::Accept, from));
                assert_eq!(refusals(w.hear(b)), ["Cette invitation n’est plus valable."]);
            }
        }
        w.wait(w.realm.rules.invite + 1000);
        seen.push(w.hear::<ClientDown>(a));
        assert_eq!(w.realm.bonds("c:p1").party, 0);
    }
    assert!(seen[0].iter().any(|m| matches!(m, ClientDown::Notice { text, .. } if text == "Joueur 2 n’a pas répondu.")), "{:?}", seen[0]);
    assert!(seen[1] == seen[0] && seen[2] == seen[0], "{seen:?}");
}

#[test]
fn rien_de_prive_avant_de_savoir_qui_bloque_qui() {
    let (mut w, _, ledger) = World::open();
    w.told.insert("c:p2".into(), vec![]); // le grand livre n'a encore rien dit de cette personne
    let (a, b) = (w.enter(1), w.enter(2));
    let asks = |w: &mut World| {
        [(a, "c:p2"), (b, "c:p1")].map(|(from, to)| {
            w.wait(5000);
            [a, b].iter().for_each(|link| drop(w.hear::<ClientDown>(*link)));
            w.up(from, say(Channel::Whisper, to, "psst"));
            w.up(from, party(PartyAct::Invite, to));
            w.up(from, party(PartyAct::Leave, ""));
            let there: Vec<ClientDown> = w.hear(if from == a { b } else { a });
            let invited = there.iter().any(|m| matches!(m, ClientDown::Invited { .. }));
            (refusals(w.hear(from)).into_iter().filter(|why| why.starts_with("La discussion privée")).count(), phrases(there).len(), invited)
        })
    };
    assert_eq!(asks(&mut w), [(2, 0, false); 2], "dans les deux sens");
    w.from_ledger(ledger, shut("c:p2", &[], &[]));
    assert_eq!(asks(&mut w), [(0, 1, true); 2]);
}

#[test]
fn couper_ou_bloquer_vaut_pour_tous_les_personnages_d_un_compte() {
    let (mut w, zone, ledger) = World::open();
    let (mut a, b) = (w.enter(1), w.enter(2));
    w.hero("c:deux", "compte 1", "Deuxième");
    for name in ["c:p1", "c:deux"] {
        for (muted, blocked, there, back) in [(&[][..], &[][..], true, true), (&["compte 1"], &[], false, true), (&[], &["compte 1"], false, false)] {
            w.from_ledger(ledger, shut("c:p2", muted, blocked));
            for (from, to, name, want) in [(a, b, "c:p2", there), (b, a, name, back)] {
                w.hear::<ClientDown>(to);
                w.up(from, say(Channel::Whisper, name, "psst"));
                w.up(from, say(Channel::Zone, "", "à tous"));
                assert_eq!(phrases(w.hear(to)), if want { vec!["psst", "à tous"] } else { vec![] }, "{name}, de {from} à {to}");
                w.wait(5000);
            }
        }
        // La même personne revient avec son autre personnage : rien à refaire pour qui l'avait bloquée.
        if name == "c:p1" {
            let (_, epoch, _) = w.held(name);
            w.leave(a);
            w.zones.get_mut(&zone).unwrap().people.remove(name);
            w.from_zone(zone, ZoneUp::Gone { who: name.into(), epoch, exit: Exit::Quit, dossier: Dossier { epoch, rev: 2, state: b"sorti".to_vec() } });
            a = w.client(1);
            w.up(a, ClientUp::Enter { who: "c:deux".into() });
            assert_eq!(w.region("c:deux"), "orea");
        }
    }
}

#[test]
fn un_groupe_se_forme_se_transmet_et_se_defait() {
    let (mut w, _, ledger) = World::open();
    let links: Vec<Link> = (1..=4).map(|n| w.enter(n)).collect();
    let who = |n: usize| format!("c:p{}", n + 1);
    let members = |w: &World, n: usize| w.realm.party_of(&who(n)).map(|p| (p.leader.clone(), p.members.clone()));
    w.up(links[1], party(PartyAct::Accept, "c:p1"));
    assert_eq!(refusals(w.hear(links[1])), ["Cette invitation n’est plus valable."], "personne ne s'invite soi-même");
    w.up(links[0], party(PartyAct::Invite, "c:p2"));
    assert!(w.realm.bonds("c:p1").party == 0, "une invitation sans réponse ne fait pas un groupe");
    w.up(links[1], party(PartyAct::Accept, ""));
    let id = w.realm.bonds("c:p1").party;
    assert!(id != 0 && id == w.realm.bonds("c:p2").party && w.realm.bonds("c:p1").leads && !w.realm.bonds("c:p2").leads);
    assert!(w.hear::<LedgerDown>(ledger).iter().any(|m| matches!(m, LedgerDown::Party { who, party } if who == "c:p2" && *party == id)));
    // Seule la personne qui mène invite et renvoie.
    w.hear::<ClientDown>(links[1]);
    w.up(links[1], party(PartyAct::Invite, "c:p3"));
    w.up(links[1], party(PartyAct::Kick, "c:p1"));
    assert_eq!(refusals(w.hear(links[1])).len(), 2);
    w.up(links[0], party(PartyAct::Invite, "c:p3"));
    w.up(links[0], party(PartyAct::Invite, "c:p4"));
    w.up(links[2], party(PartyAct::Accept, "c:p1"));
    w.up(links[3], party(PartyAct::Decline, "c:p1"));
    assert_eq!(members(&w, 0), Some((who(0), vec![who(0), who(1), who(2)])));
    // Le groupe parle, et lui seul entend.
    links.iter().for_each(|l| drop(w.hear::<ClientDown>(*l)));
    w.up(links[2], say(Channel::Party, "", "on y va"));
    assert_eq!([0, 1, 2, 3].map(|i| phrases(w.hear(links[i])).len()), [1, 1, 1, 0]);
    // La meneuse part : la suivante présente mène. Absente dix minutes, elle est oubliée à son tour.
    w.leave(links[1]);
    w.up(links[0], party(PartyAct::Leave, ""));
    assert_eq!(members(&w, 1), Some((who(2), vec![who(1), who(2)])));
    assert_eq!(w.realm.bonds("c:p1").party, 0);
    w.wait(w.realm.rules.absent + 5000);
    assert_eq!((members(&w, 1), members(&w, 2)), (None, None));
    // Une invitation s'éteint seule.
    w.up(links[0], party(PartyAct::Invite, "c:p4"));
    w.wait(w.realm.rules.invite + 1);
    w.hear::<ClientDown>(links[3]);
    w.up(links[3], party(PartyAct::Accept, ""));
    assert_eq!(refusals(w.hear(links[3])).len(), 1);
}

/// Une fusée trouve un renfort : la règle les réunit, et les numéros de groupe restent ceux du Royaume.
#[test]
fn le_grand_livre_reunit_mais_le_royaume_tient_les_groupes() {
    let (mut w, _, ledger) = World::open();
    let links: Vec<Link> = (1..=11).map(|n| w.enter(n)).collect();
    let bond = |w: &World, n: usize| w.realm.bonds(&format!("c:p{n}")).party;
    let told = |w: &mut World| -> Vec<(String, u64)> {
        w.hear::<LedgerDown>(ledger).into_iter().filter_map(|m| if let LedgerDown::Party { who, party } = m { Some((who, party)) } else { None }).collect()
    };
    let join = |w: &mut World, who: &str, with: &str| {
        w.hear::<LedgerDown>(ledger);
        w.from_ledger(ledger, LedgerUp::Join { who: who.into(), with: with.into() });
    };
    // Une invitation restée sans réponse ne retient pas qui arrive.
    w.up(links[1], party(PartyAct::Invite, "c:p3"));
    join(&mut w, "c:p2", "c:p1");
    let id = bond(&w, 1);
    assert!(id != 0 && id == bond(&w, 2) && w.realm.bonds("c:p1").leads);
    let truth = told(&mut w);
    assert!(truth.contains(&("c:p1".into(), id)) && truth.last() == Some(&("c:p2".into(), id)), "{truth:?}");
    assert!(w.hear::<ClientDown>(links[1]).iter().any(|m| matches!(m, ClientDown::Party { members, .. } if members.len() == 2)));
    w.up(links[2], party(PartyAct::Accept, ""));
    assert_eq!(bond(&w, 3), 0, "l'invitation est partie avec le groupe d'avant");
    // Ce qui n'est plus possible ne se fait pas, et le grand livre apprend ce qui est vrai.
    join(&mut w, "c:p4", "c:p3");
    for (who, with) in [("c:p2", "c:p3"), ("c:p1", "c:p2"), ("c:inconnu", "c:p2"), ("c:p2", "c:p2")] {
        join(&mut w, who, with);
        let truth = told(&mut w);
        assert!(truth.contains(&(with.into(), w.realm.bonds(with).party)) && truth.contains(&(who.into(), w.realm.bonds(who).party)), "{who} {truth:?}");
    }
    assert!(bond(&w, 2) == id && bond(&w, 3) == bond(&w, 4) && bond(&w, 3) != id);
    for n in 5..=9 {
        join(&mut w, &format!("c:p{n}"), "c:p1");
    }
    // Sept, et la dernière place est promise à une invitation : qui arrive par la règle la prend, et l'invitation s'éteint.
    w.up(links[0], party(PartyAct::Invite, "c:p11"));
    w.leave(links[9]);
    join(&mut w, "c:p10", "c:p1");
    assert_eq!(bond(&w, 10), 0, "qui vient de partir n'entre dans aucun groupe");
    w.enter(10);
    join(&mut w, "c:p10", "c:p1");
    assert_eq!(w.realm.party_of("c:p1").unwrap().members.len(), 8);
    w.hear::<ClientDown>(links[10]);
    w.up(links[10], party(PartyAct::Accept, "c:p1"));
    assert_eq!(refusals(w.hear(links[10])), ["Cette invitation n’est plus valable."]);
    join(&mut w, "c:p4", "c:p1");
    assert!(bond(&w, 4) == bond(&w, 3), "un groupe plein le reste");
}

#[test]
fn une_nouvelle_va_a_une_personne_ou_a_tous() {
    let (mut w, _, ledger) = World::open();
    let links = [w.enter(1), w.enter(2), w.client(3)];
    links.iter().for_each(|l| drop(w.hear::<ClientDown>(*l)));
    let heard = |w: &mut World, msg: LedgerUp| {
        w.from_ledger(ledger, msg);
        links.map(|l| w.hear::<ClientDown>(l).into_iter().filter(|m| matches!(m, ClientDown::News { kind, value: Value::Int(7) } if kind == "barter")).count())
    };
    let kind = || "barter".to_owned();
    assert_eq!(heard(&mut w, LedgerUp::Tell { who: "c:p2".into(), kind: kind(), value: Value::Int(7) }), [0, 1, 0]);
    assert_eq!(heard(&mut w, LedgerUp::Tell { who: "c:inconnu".into(), kind: kind(), value: Value::Int(7) }), [0, 0, 0]);
    assert_eq!(heard(&mut w, LedgerUp::Cry { kind: kind(), value: Value::Int(7) }), [1, 1, 1], "même à qui n'a pas encore choisi son personnage");
}

/// Sablier, réveil au refuge, lumière d'une fusée : la règle dit où, et la porte n'y mène qu'une minute.
#[test]
fn la_regle_ouvre_une_route_et_la_referme() {
    let (mut w, zone, ledger) = World::open();
    w.enter(1);
    let wake = |zone: &str| Value::Map(vec![("bundle".into(), Value::Null), ("wake".into(), Value::Text(zone.into()))]);
    let mut n = 0;
    let mut ask = |w: &mut World, kind: &str, args: &[&str], ok: bool, result: Value| {
        n += 1;
        let (_, epoch, _) = w.held("c:p1");
        let asked = w.fact(zone, ledger, n, ("c:p1", epoch), kind, args).unwrap();
        w.from_ledger(ledger, LedgerUp::Did { n: asked, ok, result, why: String::new() });
    };
    assert_eq!(w.door("c:p1", "refuge").unwrap(), "Rien ne t’emmène ailleurs pour l’instant.");
    ask(&mut w, "fell", &[], false, wake("cindre"));
    ask(&mut w, "do", &["market.buy"], true, Value::Text("cindre".into()));
    assert!(w.door("c:p1", "refuge").is_some(), "un refus, ou une autre demande, n'ouvre aucune route");
    ask(&mut w, "fell", &[], true, wake("orea_refuge"));
    assert_eq!(w.door("c:p1", "refuge").unwrap(), "C’est dans cette région.", "le serveur de zone l'y mène lui-même");
    ask(&mut w, "fell", &[], true, wake("cindre"));
    w.wait(60_000);
    assert!(w.door("c:p1", "refuge").is_some(), "la route s'est refermée");
    for (kind, args, result, region) in [
        ("fell", &[][..], wake("cindre"), "cindre"),
        ("do", &["flare.come"], Value::Text("titan_furrow".into()), "furrow"),
        ("do", &["belt.arrive"], Value::Text("orea_refuge".into()), "orea"),
    ] {
        ask(&mut w, kind, args, true, result);
        assert_eq!(w.door("c:p1", "refuge"), None, "{kind} {args:?}");
        assert_eq!(w.region("c:p1"), region);
        assert!(w.door("c:p1", "refuge").is_some(), "une route ne sert qu'une fois");
    }
}

#[test]
fn partir_a_terre_fait_reprendre_au_refuge() {
    let (mut w, zone, ledger) = World::open();
    // Tombée ; la règle l'emmène ailleurs. Son jeu se ferme avant la porte, ou bien après qu'elle est restée sur place trop longtemps.
    for (n, stays, region, door) in [(1, 0, "cindre", "refuge:cindre"), (2, 60_000, "orea", "")] {
        let (me, who) = (w.enter(n), format!("c:p{n}"));
        let (_, epoch, _) = w.held(&who);
        let asked = w.fact(zone, ledger, u64::from(n), (&who, epoch), "fell", &[]).unwrap();
        w.from_ledger(ledger, LedgerUp::Did { n: asked, ok: true, result: Value::Map(vec![("wake".into(), Value::Text("cindre".into()))]), why: String::new() });
        w.wait(stays);
        w.leave(me);
        w.zones.get_mut(&zone).unwrap().people.remove(&who);
        w.from_zone(zone, ZoneUp::Gone { who: who.clone(), epoch, exit: Exit::Quit, dossier: Dossier { epoch, rev: 2, state: b"sortie".to_vec() } });
        w.wait(300_000);
        w.hear::<ZoneDown>(zone);
        w.enter(n);
        assert_eq!(w.region(&who), region);
        let doors: Vec<String> = w.hear::<ZoneDown>(zone).into_iter().filter_map(|m| if let ZoneDown::Expect { door, .. } = m { Some(door) } else { None }).collect();
        assert_eq!(doors, [door]);
        assert!(w.door(&who, "refuge").is_some(), "la route ne sert qu'une fois");
    }
}

#[test]
fn une_decision_de_l_equipe_a_toujours_une_reponse_et_une_seule() {
    let (mut w, _, ledger) = World::open();
    let answers = |w: &mut World| -> Vec<(u64, bool, String)> {
        std::mem::take(&mut w.side).into_iter().filter_map(|a| if let Action::Ordered { ask, ok, why } = a { Some((ask, ok, why)) } else { None }).collect()
    };
    let order = |w: &mut World, ask: u64| {
        w.hear::<LedgerDown>(ledger);
        w.event(Event::Order { ask, command: "first.annul".into(), args: vec![Value::Text("dg_underways".into())] });
        let heard = w.hear::<LedgerDown>(ledger);
        heard.into_iter().find_map(|m| if let LedgerDown::Order { n, command, args } = m { Some((n, command, args)) } else { None })
    };
    let (n, command, args) = order(&mut w, 1).unwrap();
    assert_eq!((command.as_str(), args), ("first.annul", vec![Value::Text("dg_underways".into())]));
    assert!(answers(&mut w).is_empty(), "rien n'est dit fait avant que ce le soit");
    w.did(ledger, n);
    w.did(ledger, n);
    let (n, ..) = order(&mut w, 2).unwrap();
    w.from_ledger(ledger, LedgerUp::Did { n, ok: false, result: Value::Null, why: "Trop tard.".into() });
    assert_eq!(answers(&mut w), [(1, true, String::new()), (2, false, "Trop tard.".into())]);
    // Il se tait, puis sa connexion tombe : l'équipe sait que c'est peut-être fait.
    order(&mut w, 3).unwrap();
    w.hush(w.realm.rules.times.answer + 1000);
    let said = answers(&mut w);
    assert!(matches!(&said[..], [(3, false, why)] if why.contains("peut-être")), "{said:?}");
    w.leave(ledger);
    assert!(order(&mut w, 4).is_none());
    assert!(matches!(&answers(&mut w)[..], [(4, false, why)] if !why.contains("peut-être")), "sans grand livre, rien n'est parti");
}

#[test]
fn un_signalement_porte_ce_que_le_royaume_a_entendu() {
    let (mut w, _, _) = World::open();
    let (a, b, _) = (w.enter(1), w.enter(2), w.enter(3));
    w.up(b, say(Channel::Zone, "", "bonjour"));
    w.up(b, say(Channel::Whisper, "c:p1", "des mots\u{202e} durs"));
    w.up(a, ClientUp::Report { who: "c:p2".into(), blame: Blame::Insult, text: "il a dit bien pire".into() });
    let Some(Action::Report { by, who, text, heard, .. }) = w.side.last() else { panic!() };
    assert_eq!((by.as_str(), who.as_str(), text.as_str()), ("c:p1", "c:p2", "il a dit bien pire"));
    assert_eq!(heard.iter().map(|(_, t)| t.as_str()).collect::<Vec<_>>(), ["bonjour", "des mots durs"]);
    // Quelqu'un que le Royaume ne connaît pas : rien ne part, et la réponse n'apprend pas qu'il n'existe pas.
    let n = w.side.len();
    for who in ["c:p2", "c:p1", "c:p77"] {
        w.hear::<ClientDown>(a);
        w.up(a, ClientUp::Report { who: who.into(), blame: Blame::Other, text: String::new() });
        assert!(matches!(w.hear::<ClientDown>(a)[..], [ClientDown::Notice { kind: Tone::Info, .. }]), "{who}");
    }
    assert_eq!(w.side.len(), n + 1);
}

/// Une voix ne s'écrit nulle part. Sans le reçu du relais, l'équipe lirait une accusation que rien ne montre.
#[test]
fn une_voix_ne_se_signale_pas_comme_un_message() {
    let (mut w, _, _) = World::open();
    let (a, _) = (w.enter(1), w.enter(2));
    w.side.clear();
    for who in ["c:p2", "c:p77"] {
        w.hear::<ClientDown>(a);
        w.up(a, ClientUp::Report { who: who.into(), blame: Blame::Voice, text: "il crie".into() });
        assert_eq!(refusals(w.hear(a)), ["Signale une voix depuis la liste de celles que tu viens d’entendre."], "{who}");
    }
    assert!(!w.side.iter().any(|a| matches!(a, Action::Report { .. })));
}

#[test]
fn un_texte_ne_cache_rien() {
    for (raw, want) in [
        ("  bonjour \t\n à  tous ", "bonjour à tous"),
        ("ad\u{200b}min\u{2060}", "admin"),
        ("\u{202e}neiv\u{202c}", "neiv"),
        ("a\u{0301}\u{0301}\u{0301}\u{0301}\u{0301}", "a\u{0301}\u{0301}"),
        ("\u{3164}\u{2800}", ""),
        ("été 🦀 œuvre", "été 🦀 œuvre"),
        ("a\u{e0041}b\u{feff}", "ab"),
    ] {
        assert_eq!(clean(raw), want, "{raw:?}");
        assert_eq!(clean(&clean(raw)), clean(raw));
    }
}

// -- réglages ---------------------------------------------------------------------------------------------------

#[test]
fn un_reglage_dangereux_empeche_de_demarrer() {
    let read = |name: &str| std::fs::read_to_string(data().join(name)).unwrap();
    let files = [read("network.json"), read("world/ronde.json"), read("zones.json"), read("dungeons.json")];
    let load = |f: &[String; 4]| Rules::load(&f[0], &f[1], &f[2], &f[3]);
    assert!(load(&files).is_ok());
    for (file, from, to, why) in [
        (0, r#""act": {"per_s": 4,"#, r#""act": {"per_s": 0,"#, "ne laisserait rien passer"),
        (0, r#""act": {"per_s": 4,"#, r#""act": {"per_s": -4,"#, "nombre positif"),
        (0, r#""ping": {"per_s": 2, "burst": 10}"#, r#""ping": {"per_s": 2, "burst": 0.5}"#, "ne laisserait rien passer"),
        (0, r#""zone_silence": 15000"#, r#""zone_silence": 2000"#, "deux silences de zone"),
        (0, r#""zone_silence": 15000"#, r#""zone_silence": 40000"#, "deux silences de zone"),
        (0, r#""lease_margin": 5000"#, r#""lease_margin": 0"#, "durées impossibles"),
        (0, r#""every_ms": 5000"#, r#""every_ms": 0"#, "ne peut pas être nul"),
        (0, r#""party": {"max": 8"#, r#""party": {"max": 3"#, "un donjon demande"),
        (0, r#""a": "furrow", "b": "cindre"}"#, r#""a": "furrow", "b": "nulle_part"}"#, "inconnue"),
        (0, r#"{"id": "jetty""#, r#"{"id": "hand:jetty""#, "invalide"),
        (0, r#"{"id": "boat_cindre""#, r#"{"id": "jetty""#, "invalide"),
        (0, r#""kind": "open", "start": true"#, r#""kind": "open""#, "aucune région de départ"),
        (0, r#""zones": ["titan_furrow"]"#, r#""zones": ["titan_furrow", "orea_quay"]"#, "deux régions"),
        (0, r#""zones": ["titan_furrow"]"#, r#""zones": []"#, "dans aucune région"),
        (0, r#""layers": {"soft": 80, "hard": 100"#, r#""layers": {"soft": 80, "hard": 50"#, "places impossibles"),
        (0, r#""titan": "titan_cindre""#, r#""titan": "titan_perdu""#, "ne marche pas"),
    ] {
        let mut f = files.clone();
        assert_eq!(f[file].matches(from).count(), 1, "{from}");
        f[file] = f[file].replace(from, to);
        let said = load(&f).err().unwrap_or_else(|| panic!("« {to} » est accepté"));
        assert!(said.contains(why), "{to} : {said}");
    }
    let mut f = files.clone();
    f[1] = f[1].replacen("\"crossing_min\": 12", "\"crossing_min\": 90", 1);
    assert_ne!(f[1], files[1]);
    assert!(load(&f).is_err_and(|e| e.contains("horaires impossibles")));
}

// -- rejouer ------------------------------------------------------------------------------------------------------

#[test]
fn les_memes_evenements_donnent_les_memes_actions() {
    let play = |seed: u8| {
        let mut w = World::new(rules(), Birth { seed: [seed; 32], ..birth() });
        let (_, ledger) = (w.zone("z1", 12), w.ledger());
        for n in 1..=6 {
            let link = w.knock(n);
            w.up(link, say(Channel::Zone, "", "bonjour"));
        }
        w.door("c:p1", "jetty");
        w.event(Event::FromLedger { link: ledger, msg: run("r1", &["c:p2", "c:p3"], true) });
        w.wait(30_000);
        w.heard().clone()
    };
    assert!(play(1) == play(1));
    assert!(play(1) != play(2), "les tickets doivent dépendre du secret tiré au démarrage");
}
