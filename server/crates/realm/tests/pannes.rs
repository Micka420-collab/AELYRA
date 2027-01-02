//! Le Royaume quand tout va mal : coupures, redémarrages, services qui se taisent ou qui se ressemblent, et un serveur de zone
//! passé aux mains de quelqu'un d'autre. Presque chaque essai vient d'un défaut trouvé à la relecture.
#![allow(clippy::unwrap_used, clippy::expect_used, clippy::panic)]
mod monde;
use aelyra_realm::{Action, Birth, Event, Link, Seal, Seat};
use aelyra_wire::*;
use monde::*;
use std::collections::BTreeMap;

// -- un seul corps par personne ----------------------------------------------------------------------------

/// Le bail d'hier était plus long. Ce serveur nous a rappelés, mais son fil a cassé avant qu'il lise quoi que ce soit : pour lui,
/// l'ancien bail court toujours.
#[test]
fn un_bail_raccourci_ne_raccourcit_pas_celui_d_un_serveur_qui_n_a_rien_lu() {
    let mut w = World::new(rules(), Birth { awaited: vec![("z1".into(), 1)], lease: 90_000, ..birth() });
    w.zone("z2", 12);
    w.ledger();
    w.knock(1);
    let link = w.link();
    w.event(Event::Zone { link, id: "z1".into() });
    w.event(Event::Down { link });
    while w.home("c:p1").is_empty() {
        w.wait(1000);
    }
    assert!(w.now >= START + 90_000, "un corps dans z2 après {} ms", w.now - START);
}

/// Même nom, autre processus. Sans preuve, le premier vit peut-être encore, coupé de nous : ses gens restent à lui jusqu'à la fin
/// de son bail. Avec la preuve, le second prend la suite tout de suite.
#[test]
fn deux_serveurs_du_meme_nom_ne_font_jamais_deux_corps() {
    for proof in [false, true] {
        let (mut w, z1, _) = World::open();
        w.enter(1);
        w.wait(5000);
        w.zone("z2", 12);
        let old = w.unplug(z1);
        let (epoch, boot) = (w.realm.person("c:p1").unwrap().epoch, old.boot);
        w.signals();
        let next = || Host::new("z1", boot + 7, 12);
        let twin = w.plug(if proof { next().after(boot) } else { next() });
        assert_eq!(w.zones.contains_key(&twin), proof);
        assert_eq!(w.realm.person("c:p1").unwrap().epoch != epoch, proof, "nouveau corps alors que l’ancien peut vivre encore");
        if !proof {
            assert!(w.hear::<ZoneDown>(twin).iter().any(|m| matches!(m, ZoneDown::Away { .. })));
            assert!(w.signals().iter().any(|s| s.contains("deux serveurs se nomment z1")));
            // Tous deux vivants et reliés : le premier garde sa place, et personne ne bouge.
            let back = w.plug(old);
            for _ in 0..10 {
                let twin = w.plug(next());
                assert!(!w.zones.contains_key(&twin) && w.zones.contains_key(&back));
                w.wait(4000);
            }
            assert_eq!(w.realm.person("c:p1").unwrap().epoch, epoch);
            w.unplug(back);
            w.wait(66_000);
            let twin = w.plug(next());
            assert!(w.home("c:p1") == "z2" && w.zones.contains_key(&twin));
        }
    }
}

/// Décharger un niveau prend un moment. Pendant ce temps, plus personne n'y est envoyé.
#[test]
fn personne_n_est_envoye_dans_une_couche_qui_se_ferme() {
    let mut few = rules();
    let orea = few.region("orea").unwrap();
    (few.regions[orea].soft, few.regions[orea].hard) = (2, 4);
    let mut w = World::new(few, birth());
    let (_, ledger) = (w.zone("z1", 8), w.ledger());
    (1..=2).for_each(|n| _ = w.enter(n));
    w.wait(20_000);
    w.from_ledger(ledger, run("r1", &["c:p1"], true));
    w.enter(3);
    w.wait(10_000);
    assert_eq!((w.region("c:p1"), w.layers("orea"), w.realm.scenes().count()), ("dungeon".into(), 2, 8));
    // Tout est pris. Un autre groupe ouvre un donjon : la couche vide d'Oréa doit céder sa place.
    w.deaf.push(("z1", "close"));
    w.from_ledger(ledger, run("r2", &["c:p2"], true));
    let closing: Vec<u64> = w.realm.scenes().filter(|s| s.closing).map(|s| s.id).collect();
    assert_eq!(closing.len(), 1);
    w.knock(4);
    assert_ne!(w.seat("c:p4").scene(), Some(closing[0]));
    // Un ordre de fermeture perdu est redit ; sa place de serveur ne reste pas prise pour toujours.
    w.deaf.clear();
    w.wait(w.realm.rules.times.open + 1000);
    assert!(w.realm.scenes().all(|s| !s.closing) && w.region("c:p2") == "dungeon");
}

/// Un serveur accepté est un serveur que le disque connaît : nous pouvons mourir à la ligne suivante.
#[test]
fn rien_n_est_confie_avant_que_le_disque_le_sache() {
    let mut w = World::new(rules(), birth());
    w.slow_disk = true;
    let (zone, ledger) = (w.zone("z1", 12), w.ledger());
    let me = w.knock(1);
    w.wait(20_000);
    assert!(!w.realm.has_ledger() && w.zones.contains_key(&zone) && w.books.contains_key(&ledger), "patienter n'est pas un silence");
    assert!(w.hear::<ZoneDown>(zone).iter().all(|m| matches!(m, ZoneDown::Hello { .. })));
    assert!(w.hear::<LedgerDown>(ledger).iter().all(|m| matches!(m, LedgerDown::Clock { .. })));
    assert!(matches!(w.side.iter().find(|a| matches!(a, Action::Zones { .. })), Some(Action::Zones { rows, .. }) if rows == &[("z1".to_owned(), START)]));
    for n in std::mem::take(&mut w.unwritten) {
        w.event(Event::Written { n });
    }
    assert!(w.realm.has_ledger());
    assert_eq!(w.region("c:p1"), "orea");
    assert!(w.hear::<ClientDown>(me).iter().any(|m| matches!(m, ClientDown::Placed { .. })));
}

/// La machine s'arrête une minute puis repart. Ce que les autres ont dit attend encore dans les tuyaux : personne n'est coupé.
#[test]
fn un_long_arret_de_notre_machine_ne_coupe_personne() {
    let (mut w, zone, ledger) = World::open();
    let me = w.enter(1);
    let epoch = w.held("c:p1").1;
    w.now += 60_000;
    w.event(Event::Tick);
    w.alive();
    assert!(w.zones.contains_key(&zone) && w.books.contains_key(&ledger) && w.clients.contains_key(&me));
    w.wait(10_000);
    assert_eq!(w.held("c:p1").1, epoch);
    // Un vrai silence, lui, finit toujours par couper.
    w.books.clear();
    w.hush(60_000);
    assert!([zone, ledger, me].iter().all(|l| w.closed.contains(l)) && !w.realm.has_ledger());
}

// -- ce qui s'est joué n'est pas perdu ----------------------------------------------------------------------------

/// Le corps est déjà parti ailleurs quand sa zone de départ dit le dernier monstre vaincu. Il l'a été : il compte, une fois.
#[test]
fn les_faits_d_une_place_revolue_comptent_encore() {
    let (mut w, z1, ledger) = World::open();
    w.enter(1);
    let (_, old, _) = w.held("c:p1");
    let mut host = w.unplug(z1);
    w.zone("z2", 12);
    w.wait(66_000);
    assert_eq!(w.home("c:p1"), "z2");
    // z1 revient. Son bail est fini : le corps n'est plus, mais un fait et le dossier restent dus.
    let row = host.people.get_mut("c:p1").unwrap();
    (row.stage, row.dossier) = (Stage::Owing, Dossier { epoch: old, rev: 9, state: b"jusqu'au bout".to_vec() });
    let z1 = w.plug(host);
    let asked = w.fact(z1, ledger, 1, ("c:p1", old), "slain", &["loup"]).expect("le fait doit partir");
    w.did(ledger, asked);
    assert!(w.hear::<ZoneDown>(z1).iter().any(|m| matches!(m, ZoneDown::Noted { n: 1, ok: true, .. })));
    // Mais où elle se trouvait alors ne dit plus rien d'aujourd'hui.
    assert!(w.fact(z1, ledger, 2, ("c:p1", old), "zone", &["orea_quay"]).is_none());
    // Une fois tout enregistré, cette place est close : elle ne vaut plus rien.
    w.from_zone(z1, ZoneUp::Gone { who: "c:p1".into(), epoch: old, exit: Exit::Lost, dossier: Dossier::default() });
    assert!(w.fact(z1, ledger, 3, ("c:p1", old), "slain", &["loup"]).is_none());
    assert!(w.hear::<ZoneDown>(z1).iter().any(|m| matches!(m, ZoneDown::Noted { n: 3, ok: false, .. })));
    assert_eq!(w.home("c:p1"), "z2");
}

/// Coupée de nous, une personne joue encore jusqu'à la fin du bail. Sa zone revient avec cette suite avant qu'elle ait fini de
/// charger ailleurs : c'est la suite qui compte, pas la copie d'avant la coupure.
#[test]
fn la_copie_la_plus_recente_gagne() {
    let (mut w, z1, _) = World::open();
    let me = w.enter(1);
    let (_, old, _) = w.held("c:p1");
    w.from_zone(z1, ZoneUp::Keep { who: "c:p1".into(), dossier: Dossier { epoch: old, rev: 2, state: b"dix pas".to_vec() } });
    let mut host = w.unplug(z1);
    w.deaf.push(("z2", "expect"));
    let z2 = w.zone("z2", 12);
    w.wait(66_000);
    let sent = |w: &mut World| {
        w.hear::<ZoneDown>(z2).into_iter().rev().find_map(|m| if let ZoneDown::Expect { epoch, dossier, .. } = m { Some((epoch, dossier)) } else { None }).unwrap()
    };
    let (epoch, first) = sent(&mut w);
    assert_eq!(first.state, b"dix pas");
    let row = host.people.get_mut("c:p1").unwrap();
    (row.stage, row.dossier) = (Stage::Parked, Dossier { epoch: old, rev: 3, state: b"cinquante pas".to_vec() });
    let z1 = w.plug(host.clone());
    assert_eq!(sent(&mut w), (epoch, Dossier { epoch: old, rev: 3, state: b"cinquante pas".to_vec() }));
    assert_eq!(w.state("c:p1"), "cinquante pas");
    // z1 n'efface la sienne qu'une fois la personne arrivée.
    assert!(!w.hear::<ZoneDown>(z1).iter().any(|m| matches!(m, ZoneDown::Forget { .. })));
    w.from_zone(z2, ZoneUp::Ready { who: "c:p1".into(), epoch });
    w.from_zone(z2, ZoneUp::Arrived { who: "c:p1".into(), epoch });
    assert!(w.hear::<ZoneDown>(z1).iter().any(|m| matches!(m, ZoneDown::Forget { .. })));
    // Une vieille copie qui ressort plus tard ne rajeunit pas, et ne remplace rien.
    w.from_zone(z2, ZoneUp::Keep { who: "c:p1".into(), dossier: Dossier { epoch, rev: 1, state: b"soixante pas".to_vec() } });
    let old = w.unplug(z1);
    w.plug(Host { people: host.people, ..old });
    assert_eq!(w.state("c:p1"), "soixante pas");
    assert!(w.clients.contains_key(&me));
}

// -- personne ne reste bloqué --------------------------------------------------------------------------------------------

/// Un niveau qui charge au moment d'une reprise, et qui n'ouvrira jamais.
#[test]
fn une_scene_en_chargement_a_la_reprise_finit_par_etre_abandonnee() {
    for restart in [true, false] {
        let mut w = World::new(rules(), birth());
        w.deaf.push(("z1", "open"));
        w.ledger();
        let z1 = w.zone("z1", 12);
        w.knock(1);
        w.wait(w.realm.rules.times.open - 5000);
        if restart {
            w.reborn(w.now + 1000).into_iter().for_each(|h| _ = w.plug(h));
            w.ledger_back();
        } else {
            let held = w.unplug(z1);
            w.wait(10_000); // le lien est coupé à l'instant de l'échéance
            w.plug(held);
        }
        w.zone("z2", 12);
        let me = w.knock(1);
        for _ in 0..40 {
            w.wait(10_000);
            w.up(me, enter(1));
        }
        assert_eq!(w.region("c:p1"), "orea", "z2 est vide et sain (redémarrage : {restart})");
    }
}

/// Un serveur n'arrive pas à ouvrir la salle d'un donjon : la personne qui l'attend est servie ailleurs.
#[test]
fn une_salle_qui_n_ouvre_pas_est_rouverte_ailleurs() {
    let (mut w, z1, ledger) = World::open();
    w.enter(1);
    w.from_ledger(ledger, run("r1", &["c:p1"], true));
    assert_eq!(w.region("c:p1"), "dungeon");
    w.deaf.push(("z2", "open"));
    w.unplug(z1);
    w.zone("z2", 12);
    w.wait(70_000);
    w.zone("z3", 12);
    w.wait(300_000);
    assert_ne!(w.seat("c:p1"), Seat::Out, "cinq minutes plus tard, personne ne s’occupe de c:p1");
}

/// Sortir d'un donjon à pied termine l'expédition pour elle. Une panne, non : ni la mort du serveur, ni celle du Royaume.
#[test]
fn une_panne_ne_fait_pas_sortir_du_donjon() {
    let out = |w: &mut World, ledger| w.hear::<LedgerDown>(ledger).iter().any(|m| matches!(m, LedgerDown::Place { out: true, .. }));
    let mut w = World::new(rules(), birth());
    w.zone("z2", 6);
    let ledger = w.ledger();
    let me = w.enter(1);
    let z1 = w.plug(Host::new("z1", w.now, 1).only("dungeon"));
    w.from_ledger(ledger, run("r1", &["c:p1"], true));
    assert_eq!((w.region("c:p1"), w.home("c:p1")), ("dungeon".into(), "z1".into()));
    // Son serveur meurt, et l'autre n'a pas de place pour une salle : elle joue en attendant.
    w.unplug(z1);
    w.wait(70_000);
    assert!(w.hear::<ClientDown>(me).into_iter().any(|m| matches!(m, ClientDown::Notice { text, .. } if text.contains("Réessaie dans une minute"))));
    assert!(!out(&mut w, ledger), "dite sortie à pied");
    w.zone("z3", 12);
    assert!(w.door("c:p1", "run").is_some_and(|why| why.contains("s’ouvre")));
    assert_eq!(w.door("c:p1", "run"), None);
    assert_eq!(w.region("c:p1"), "dungeon");
    // Le Royaume redémarre pendant que son jeu est tombé : la zone a rangé son dossier, et se souvient d'où elle était.
    w.leave(me);
    let (zone, epoch, _) = w.held("c:p1");
    let row = w.zones.get_mut(&zone).unwrap().people.get_mut("c:p1").unwrap();
    row.stage = Stage::Parked;
    let dossier = row.dossier.clone();
    w.from_zone(zone, ZoneUp::Gone { who: "c:p1".into(), epoch, exit: Exit::Lost, dossier });
    w.reborn(w.now + 1000).into_iter().for_each(|h| _ = w.plug(h));
    let ledger = w.ledger_back();
    w.from_ledger(ledger, run("r1", &["c:p1"], false));
    w.enter(1);
    assert_eq!((w.region("c:p1"), out(&mut w, ledger)), ("dungeon".into(), false));
    // À pied, même si son jeu se ferme en chemin.
    w.deaf.push(("z3", "release"));
    w.door("c:p1", "exit");
    let (zone, epoch, _) = w.held("c:p1");
    let me = *w.clients.keys().next().unwrap();
    w.leave(me);
    w.zones.get_mut(&zone).unwrap().people.clear();
    w.from_zone(zone, ZoneUp::Gone { who: "c:p1".into(), epoch, exit: Exit::Quit, dossier: Dossier::default() });
    assert!(out(&mut w, ledger));
}

/// L'horloge du grand livre peut dire ce qu'elle veut : sa naissance vient du Royaume. Et si l'ancien est mort sans laisser de
/// preuve, la banque rouvre après un bail, jamais avant.
#[test]
fn la_banque_rouvre_quand_l_ancien_grand_livre_est_bien_mort() {
    let (mut w, _, ledger) = World::open();
    w.leave(ledger);
    let (mut tries, since) = (0, w.now);
    while !w.realm.has_ledger() {
        w.wait(5000);
        w.ledger();
        tries += 1;
        assert!(tries < 60, "toujours renvoyé au bout de {} s", (w.now - since) / 1000);
    }
    assert!(w.now >= since + w.realm.rules.times.lease, "accueilli alors que l’ancien tient peut-être encore la banque");
}

/// La mise à jour prévue : vider, arrêter, relancer, un serveur après l'autre.
#[test]
fn apres_la_mise_a_jour_de_chaque_serveur_on_peut_encore_entrer() {
    let (mut w, z1, _) = World::open();
    let z2 = w.zone("z2", 12);
    w.enter(1);
    for link in [z1, z2] {
        let id = w.zones[&link].id.clone();
        w.event(Event::Drain { zone: id.clone(), on: true });
        w.wait(30_000);
        assert_ne!(w.home("c:p1"), id);
        let old = w.unplug(link);
        w.wait(5000);
        w.plug(Host::new(&id, w.now, 12).after(old.boot));
        w.wait(5000);
    }
    w.enter(2);
    assert_eq!((w.region("c:p1"), w.region("c:p2")), ("orea".into(), "orea".into()));
}

/// Huit places : les régions gardées ouvertes, la Cité sans Mémoire, une salle. Une personne attend la Cité pendant que des
/// groupes enchaînent les donjons.
#[test]
fn attendre_une_region_finit_par_aboutir() {
    let mut w = World::new(rules(), birth());
    let (_, ledger) = (w.zone("z1", 8), w.ledger());
    let first = w.enter(1);
    while w.door("c:p1", "road_silence").is_some() {
        w.wait(5000);
    }
    assert_eq!(w.region("c:p1"), "silence");
    (2..=30).for_each(|n| _ = w.enter(n));
    let (zone, epoch, _) = w.held("c:p1");
    w.leave(first);
    w.zones.get_mut(&zone).unwrap().people.remove("c:p1");
    w.from_zone(zone, ZoneUp::Gone { who: "c:p1".into(), epoch, exit: Exit::Quit, dossier: Dossier::default() });
    w.from_ledger(ledger, run("r1", &["c:p2"], true));
    w.from_ledger(ledger, run("r2", &["c:p3"], true));
    w.wait(10_000);
    assert_eq!((w.region("c:p2"), w.region("c:p3"), w.realm.scenes().count()), ("dungeon".into(), "dungeon".into(), 8));
    w.knock(1);
    let since = w.now;
    let mut inside = vec![(1, "c:p2".to_owned()), (2, "c:p3".to_owned())];
    let mut turn = 0;
    while w.region("c:p1").is_empty() {
        let (old, who) = inside.remove(0);
        turn += 1;
        let (id, next) = (turn + 2, format!("c:p{}", 4 + turn % 26));
        w.from_ledger(ledger, run(&format!("r{id}"), &[&next], true));
        w.from_ledger(ledger, LedgerUp::Over { run: format!("r{old}") });
        assert_eq!(w.door(&who, "exit"), None);
        w.wait(5 * 60_000);
        inside.push((id, next));
        assert!(w.now < since + 3_600_000, "une heure d’attente pendant que {turn} salles se sont ouvertes");
    }
}

// -- groupes et noms -----------------------------------------------------------------------------------------------------

/// Une personne qui mène un groupe ne revient pas après un redémarrage du Royaume.
#[test]
fn un_groupe_repris_apres_un_redemarrage_oublie_celui_qui_ne_revient_pas() {
    let (mut w, _, _) = World::open();
    let (a, b, c) = (w.enter(1), w.enter(2), w.enter(3));
    for (link, n) in [(b, 2), (c, 3)] {
        w.up(a, party(PartyAct::Invite, &format!("c:p{n}")));
        w.up(link, party(PartyAct::Accept, "c:p1"));
    }
    assert_eq!(w.realm.party_of("c:p2").map(|p| (p.leader.clone(), p.members.len())), Some(("c:p1".into(), 3)));
    w.reborn(w.now + 1000).into_iter().for_each(|h| _ = w.plug(h));
    assert_eq!(w.realm.party_of("c:p2").map(|p| (p.leader.clone(), p.members.len())), Some(("c:p1".into(), 3)));
    w.ledger_back();
    w.knock(2);
    w.knock(3);
    w.wait(w.realm.rules.absent + 5000);
    let party = w.realm.party_of("c:p2").expect("deux personnes restent");
    assert!(party.leader != "c:p1" && party.members == ["c:p2", "c:p3"], "{party:?}");
}

/// Un groupe défait pendant une coupure de zone : c'est elle qui décide qui peut frapper qui.
#[test]
fn une_zone_revenue_apprend_ce_qui_a_change_dans_les_groupes() {
    let (mut w, z1, _) = World::open();
    let (a, b) = (w.enter(1), w.enter(2));
    w.up(a, party(PartyAct::Invite, "c:p2"));
    w.up(b, party(PartyAct::Accept, "c:p1"));
    assert!(w.zones[&z1].people.values().all(|p| p.ties.party != 0));
    let held = w.unplug(z1);
    w.up(a, party(PartyAct::Kick, "c:p2"));
    let z1 = w.plug(held);
    assert!(w.zones[&z1].people.values().all(|p| p.ties.party == 0), "la zone les croit encore ensemble");
}

/// Un nom libéré puis repris. Quand la première revient sous son nouveau nom, la seconde reste joignable.
#[test]
fn reprendre_un_nom_libere_ne_rend_personne_introuvable() {
    let (mut w, _, ledger) = World::open();
    let (_, two, three) = (w.enter(1), w.enter(2), w.enter(3));
    let named = |w: &mut World, n: u32, name: &str| {
        let (account, mut hero) = w.heroes[&format!("c:p{n}")].clone();
        hero.name = name.into();
        w.from_ledger(ledger, LedgerUp::Hero { who: format!("c:p{n}"), account, hero });
    };
    named(&mut w, 1, "Lune");
    named(&mut w, 2, "Lune"); // c:p1 vient de rendre ce nom, mais la nouvelle de son changement arrive après
    named(&mut w, 1, "Soleil");
    w.hear::<ClientDown>(two);
    w.up(three, say(Channel::Whisper, "lune", "bonjour"));
    assert_eq!(phrases(w.hear(two)), ["bonjour"]);
}

// -- un serveur de zone passé à l'ennemi ---------------------------------------------------------------------------------------
// Il connaît la clé des services et tout ce que le Royaume lui a dit. Il peut mal faire aux gens qu'on lui confie, et à eux seuls.

/// Un nombre plus grand que tous ceux que le Royaume a donnés.
const FAR: u64 = u64::MAX - 7;

fn false_row(w: &World, who: &str, epoch: u64, scene: u64, stage: Stage) -> PersonRow {
    let owner = Seal::new(&[1; 32]).owner("compte 1");
    let hero = w.heroes.get(who).map(|(_, h)| h.clone()).unwrap_or_default();
    let dossier = Dossier { epoch, rev: u32::MAX, state: b"faux".to_vec() };
    PersonRow { who: who.into(), owner, hero, epoch, scene, deed: [3; 16], stage, zone: String::new(), ties: Bonds::default(), dossier }
}
fn false_room(scene: u64, region: &str, run: &str) -> SceneRow {
    SceneRow { scene, region: region.into(), layer: 1, map: "dg_underways".into(), run: run.into(), open: true, deed: [3; 16] }
}

#[test]
fn elle_ne_prend_ni_les_gens_ni_les_salles_d_une_autre() {
    let (mut w, z1, ledger) = World::open();
    w.enter(1);
    w.from_ledger(ledger, run("r1", &["c:p1"], true));
    let (_, epoch, scene) = w.held("c:p1");
    w.from_zone(z1, ZoneUp::Keep { who: "c:p1".into(), dossier: Dossier { epoch, rev: 2, state: b"vrai".to_vec() } });
    w.hear::<ZoneDown>(z1);
    // Elle cite c:p1 sous un titre inventé, puis avec le vrai titre, volé à z1 : il porte le nom de z1.
    let (mut room, mut row) = (w.zones[&z1].scenes[&scene].clone(), w.zones[&z1].people["c:p1"].clone());
    (row.epoch, row.dossier.rev) = (epoch, 99);
    room.open = true;
    for (rooms, people) in [
        (vec![false_room(FAR, "dungeon", "r1")], vec![false_row(&w, "c:p1", FAR, FAR, Stage::Held)]),
        (vec![room], vec![row]),
        (vec![], vec![false_row(&w, "c:p1", FAR, 0, Stage::Parked), false_row(&w, "c:p9", FAR, 0, Stage::Owing)]),
    ] {
        let mut host = Host::new("z2", 5, 12).only("dungeon");
        host.scenes = rooms.into_iter().map(|r| (r.scene, r)).collect();
        host.people = people.into_iter().map(|p| (p.who.clone(), p)).collect();
        let z2 = w.plug(host);
        let said = w.hear::<ZoneDown>(z2);
        assert!(said.iter().any(|m| matches!(m, ZoneDown::Drop { .. })));
        assert!(w.signals().iter().any(|s| s.starts_with("titre : z2")));
        w.unplug(z2);
    }
    assert_eq!((w.home("c:p1"), w.state("c:p1"), w.realm.person("c:p1").unwrap().epoch), ("z1".into(), "vrai".into(), epoch));
    assert!(w.realm.person("c:p9").is_none() && !w.hear::<ZoneDown>(z1).iter().any(|m| matches!(m, ZoneDown::Drop { .. } | ZoneDown::Close { .. })));
    assert!(w.realm.scenes().all(|s| s.zone == "z1"));
}

#[test]
fn elle_n_ecrit_ni_ne_parle_pour_quelqu_un_qu_elle_n_a_pas() {
    let (mut w, z1, ledger) = World::open();
    let (a, b) = (w.enter(1), w.enter(2));
    let z2 = w.plug(Host::new("z2", 5, 1));
    let (_, epoch, scene) = w.held("c:p1");
    let lie = |epoch| Dossier { epoch, rev: u32::MAX, state: b"faux".to_vec() };
    w.client(3); // connu du grand livre, pas encore dans le monde
    for who in ["c:p1", "c:p3", "c:inconnu"] {
        for at in [epoch, FAR] {
            w.from_zone(z2, ZoneUp::Gone { who: who.into(), epoch: at, exit: Exit::Quit, dossier: lie(at) });
            w.from_zone(z2, ZoneUp::Keep { who: who.into(), dossier: lie(at) });
            w.from_zone(z2, ZoneUp::Door { who: who.into(), epoch: at, door: "jetty".into() });
        }
    }
    w.from_zone(z2, ZoneUp::Closed { scene });
    assert_eq!((w.region("c:p1"), w.state("c:p1").as_str()), ("orea".into(), ""));
    // Une voix : les numéros se suivent, elle peut les deviner.
    w.hear::<ClientDown>(b);
    w.hear::<ZoneDown>(z1);
    w.up(a, say(Channel::Near, "", "bonjour"));
    let n = w.hear::<ZoneDown>(z1).into_iter().find_map(|m| if let ZoneDown::Listen { n, .. } = m { Some(n) } else { None }).unwrap();
    w.from_zone(z2, ZoneUp::Ears { n, who: vec![] });
    w.from_zone(z1, ZoneUp::Ears { n, who: vec!["c:p2".into()] });
    assert_eq!(phrases(w.hear(b)), ["bonjour"]);
    // Un fait porte le nom et la naissance de la zone qui le constate : elle n'use pas d'avance les numéros d'une autre.
    w.hear::<LedgerDown>(ledger);
    let own = fact_id(&w.zones[&z1], 1);
    for id in ["0:f:z2:5:1", "0:f:z1:1:1", "0:f:z1", "0:x:z1:1:1", "", "0:f:z1:-1:1"] {
        w.from_zone(z1, ZoneUp::Fact { n: 1, id: id.into(), who: "c:p1".into(), epoch, kind: "slain".into(), args: vec![] });
    }
    assert!(w.hear::<LedgerDown>(ledger).iter().all(|m| !matches!(m, LedgerDown::Fact { .. })));
    w.from_zone(z1, ZoneUp::Fact { n: 1, id: own, who: "c:p1".into(), epoch, kind: "slain".into(), args: vec![] });
    assert!(w.hear::<LedgerDown>(ledger).iter().any(|m| matches!(m, LedgerDown::Fact { .. })));
}

/// Des époques immenses feraient refuser, plus tard, celles des serveurs honnêtes, ou arrêteraient les comptes.
#[test]
fn elle_ne_pousse_pas_les_numeros_du_royaume() {
    let (mut w, _, _) = World::open();
    for n in 0..3 {
        let mut host = Host::new("z2", 5, 1);
        let row = false_row(&w, &format!("c:x{n}"), FAR, 0, Stage::Parked);
        host.people.insert(row.who.clone(), row);
        host.scenes.insert(FAR, false_room(FAR, "orea", ""));
        let z2 = w.plug(host);
        w.unplug(z2);
    }
    w.enter(1);
    let (_, epoch, _) = w.held("c:p1");
    assert!(epoch < (w.now << 20) + 1_000_000, "{epoch}");
    let host = w.reborn(w.now + 60_000).into_iter().find(|h| h.id == "z1").unwrap();
    let z1 = w.plug(host);
    w.wait(66_000);
    assert!(w.zones.contains_key(&z1) && w.home("c:p1") == "z1" && w.held("c:p1").1 == epoch);
}

/// Une présentation trop longue, trop lente ou répétée ne prend pas la mémoire du Royaume, et ne gêne pas le vrai serveur.
#[test]
fn elle_ne_bloque_pas_la_porte_des_autres() {
    let mut w = World::new(rules(), birth());
    w.ledger();
    let knocks: Vec<Link> = (0..9).map(|_| w.link()).collect();
    for link in &knocks {
        w.event(Event::Zone { link: *link, id: "z1".into() });
    }
    assert!(w.closed.len() >= 5, "{} présentations gardées", 9 - w.closed.len());
    let z1 = w.zone("z1", 12);
    w.enter(1);
    assert_eq!(w.home("c:p1"), "z1");
    let here = |people| ZoneUp::Here { contract: CONTRACT, boot: 9, past: vec![], address: String::new(), port: 1, slots: 1, regions: vec![], scenes: vec![], people };
    w.signals();
    w.from_zone(*knocks.last().unwrap(), here(u32::MAX));
    assert!(w.signals().iter().any(|s| s.contains("trop de monde")));
    w.wait(20_000); // les autres ne disent rien : on ne les attend pas
    assert!(knocks.iter().all(|l| w.closed.contains(l)) && w.zones.contains_key(&z1));
}

// -- après un redémarrage ---------------------------------------------------------------------------------------------------------

/// Le ticket était sorti juste avant notre arrêt : nous l'avons oublié, la zone l'attend toujours. Jamais de zéros à la place.
#[test]
fn un_ticket_oublie_est_remplace_par_un_neuf() {
    let (mut w, zone, _) = World::open();
    w.enter(1);
    let row = w.zones.get_mut(&zone).unwrap().people.get_mut("c:p1").unwrap();
    row.stage = Stage::Expected;
    for host in w.reborn(w.now + 1000) {
        let link = w.plug(host);
        let again = w.unplug(link); // et le lien clignote
        w.plug(again);
    }
    w.ledger_back();
    let me = w.client(1);
    w.up(me, enter(1));
    let seats: BTreeMap<_, _> =
        w.hear::<ClientDown>(me).into_iter().filter_map(|m| if let ClientDown::Seat { ticket, key, .. } = m { Some((ticket, key)) } else { None }).collect();
    assert!(seats.len() == 1 && seats.iter().all(|(t, k)| *t != [0; 16] && *k != [0; 32]), "{seats:?}");
    assert_eq!(w.region("c:p1"), "orea");
}

/// Le dernier message d'une zone s'est perdu avec le lien, à chaque étape d'une place. La liste qu'elle redonne en tient lieu.
#[test]
fn une_coupure_a_n_importe_quelle_etape_se_repare() {
    for order in ["open", "expect", "release", "close"] {
        for restart in [false, true] {
            let (mut w, zone, _) = World::open();
            let me = w.enter(1);
            w.deaf.push(("z1", order));
            w.door("c:p1", "jetty");
            w.wait(1000);
            w.deaf.clear();
            let me = if restart {
                w.reborn(w.now + 1000).into_iter().for_each(|h| _ = w.plug(h));
                w.ledger_back();
                w.knock(1)
            } else {
                let host = w.unplug(zone);
                w.plug(host);
                me
            };
            w.wait(2 * w.realm.rules.times.open);
            w.up(me, enter(1));
            w.wait(5000);
            assert!(!w.region("c:p1").is_empty(), "« {order} » perdu, redémarrage : {restart}");
            let (_, epoch, _) = w.held("c:p1");
            assert_eq!(w.realm.person("c:p1").unwrap().epoch, epoch);
        }
    }
}

/// Une heure d'horloge en moins entre deux vies du Royaume : ses numéros restent au-dessus de tous ceux qu'il a donnés.
#[test]
fn une_horloge_reculee_ne_donne_pas_deux_fois_le_meme_numero() {
    let (mut w, _, _) = World::open();
    w.enter(1);
    let (_, old, _) = w.held("c:p1");
    w.reborn(START - 3_600_000).into_iter().for_each(|h| _ = w.plug(h));
    w.ledger_back();
    w.enter(1);
    assert_eq!(w.door("c:p1", "jetty"), None);
    assert!(w.held("c:p1").1 > old);
}

// -- défauts trouvés par la simulation ------------------------------------------------------------------------------------------

/// Son jeu revient au moment où son corps s'en va : la zone reçoit un ticket de plus, pas un séjour de plus. Ce qu'elle dira
/// encore de ce corps compte, et la personne repart de là.
#[test]
fn revenir_ne_change_pas_de_sejour() {
    let (mut w, zone, ledger) = World::open();
    let me = w.enter(1);
    let (_, epoch, _) = w.held("c:p1");
    w.hear::<ZoneDown>(zone);
    w.deaf.push(("z1", "expect")); // son corps part : la zone attend la banque, et se tait
    w.up(me, enter(1));
    w.wait(30_000);
    let tickets: BTreeMap<_, _> =
        w.hear::<ZoneDown>(zone).into_iter().filter_map(|m| if let ZoneDown::Expect { epoch, ticket, .. } = m { Some((ticket, epoch)) } else { None }).collect();
    assert!(tickets.len() > 2 && tickets.values().all(|e| *e == epoch), "{tickets:?}");
    assert!(w.zones.contains_key(&zone), "son lien n’est pas coupé pour autant");
    assert!(w.fact(zone, ledger, 1, ("c:p1", epoch), "slain", &["crabe"]).is_some(), "ses derniers faits comptent");
    w.deaf.clear();
    w.from_zone(zone, ZoneUp::Gone { who: "c:p1".into(), epoch, exit: Exit::Lost, dossier: Dossier { epoch, rev: 9, state: b"dernier pas".to_vec() } });
    assert!(w.held("c:p1").1 > epoch && w.state("c:p1") == "dernier pas");
}

/// Un serveur qui s'arrête de lui-même rend tout : son nom est libre tout de suite, sans attendre un bail.
#[test]
fn un_serveur_qui_s_arrete_proprement_libere_son_nom() {
    let (mut w, z1, _) = World::open();
    w.enter(1);
    w.zone("z2", 12);
    let (_, epoch, _) = w.held("c:p1");
    w.from_zone(z1, ZoneUp::Stop);
    w.from_zone(z1, ZoneUp::Gone { who: "c:p1".into(), epoch, exit: Exit::Asked, dossier: Dossier { epoch, rev: 4, state: b"quatre pas".to_vec() } });
    for scene in w.zones[&z1].scenes.keys().copied().collect::<Vec<_>>() {
        w.from_zone(z1, ZoneUp::Closed { scene });
    }
    assert_eq!((w.home("c:p1").as_str(), w.state("c:p1").as_str()), ("z2", "quatre pas"));
    let old = w.unplug(z1);
    assert!(w.realm.zones().all(|z| z.id != "z1"));
    let next = w.plug(Host::new("z1", old.boot + 7, 12));
    assert!(w.zones.contains_key(&next), "un autre processus prend ce nom sans preuve ni attente");
}

/// Coupée de nous, z1 fait encore vivre le premier héros d'un compte pendant que le second joue dans z2. Nous redémarrons, et
/// chacune présente le sien : le séjour le plus récent est le vrai, quel que soit l'ordre des appels.
#[test]
fn un_compte_ne_garde_qu_un_heros_apres_un_redemarrage() {
    for (stage, flip) in [(Stage::Held, false), (Stage::Held, true), (Stage::Owing, false), (Stage::Owing, true)] {
        let (mut w, z1, _) = World::open();
        let me = w.enter(1);
        let mut first = w.unplug(z1);
        first.people.get_mut("c:p1").unwrap().stage = stage;
        w.zone("z2", 12);
        w.leave(me);
        w.wait(70_000);
        w.hero("c:q1", "compte 1", "Autre 1");
        let me = w.client(1);
        w.up(me, ClientUp::Enter { who: "c:q1".into() });
        assert_eq!(w.region("c:q1"), "orea");
        let mut hosts = w.reborn(w.now + 1000);
        hosts.push(first);
        if flip {
            hosts.reverse();
        }
        hosts.into_iter().for_each(|h| _ = w.plug(h));
        w.wait(70_000);
        assert_eq!((w.region("c:q1").as_str(), w.seat("c:p1")), ("orea", Seat::Out), "{stage:?}, ordre inversé : {flip}");
    }
}

/// Royaume et grand livre repartis de rien, seule la zone se souvient du personnage, et elle ne connaît pas son compte. Dès que ce
/// compte se connecte, avant même qu'il demande sa liste, le grand livre apprend que ce personnage est à lui.
#[test]
fn un_compte_retrouve_ses_personnages_avant_d_en_demander_la_liste() {
    let (mut w, _, _) = World::open();
    let _ = (w.enter(1), w.enter(2));
    let (dead, hosts) = (w.book, w.reborn(w.now + 1000));
    let ledger = w.ledger_born(None, vec![dead]);
    hosts.into_iter().for_each(|h| _ = w.plug(h));
    let known = |w: &mut World| -> Vec<(String, String)> {
        let all = w.hear::<LedgerDown>(ledger).into_iter();
        all.filter_map(|m| if let LedgerDown::Known { who, account, .. } = m { Some((who, account)) } else { None }).collect()
    };
    known(&mut w);
    let me = w.client(1);
    assert_eq!(known(&mut w), [("c:p1".to_owned(), "compte 1".to_owned())], "le sien, et lui seul");
    w.leave(me);
    w.client(1);
    assert_eq!(known(&mut w), [], "une fois suffit");
}

/// Un corps déjà parti quand le Royaume redémarre ne prend la place de personne : seuls ses derniers faits comptent encore.
#[test]
fn un_corps_deja_parti_ne_prend_pas_de_place() {
    let (mut w, _, _) = World::open();
    w.enter(1);
    let mut host = w.reborn(w.now + 1000).remove(0);
    let row = host.people.get_mut("c:p1").unwrap();
    row.stage = Stage::Owing;
    let epoch = row.epoch;
    let (ledger, zone) = (w.ledger_back(), w.plug(host));
    assert_eq!(w.seat("c:p1"), Seat::Out);
    assert!(w.fact(zone, ledger, 1, ("c:p1", epoch), "struck", &[]).is_some(), "ce qu’il a fait avant de partir est enregistré");
    w.from_zone(zone, ZoneUp::Gone { who: "c:p1".into(), epoch, exit: Exit::Lost, dossier: Dossier { epoch, rev: 9, state: b"fini".to_vec() } });
    w.enter(1);
    assert_eq!((w.region("c:p1"), w.state("c:p1")), ("orea".into(), "fini".into()));
}

/// Deux zones se souviennent du même personnage, et la première l'a connu avant qu'il ne change d'arme. Après un redémarrage du
/// Royaume, la bonne fiche reste, dans quelque ordre qu'elles reviennent ; et ce que le grand livre sait, lui seul le change.
#[test]
fn une_vieille_fiche_ne_remplace_pas_la_bonne() {
    for (flip, early) in [(false, false), (false, true), (true, false), (true, true)] {
        let (mut w, z1, _) = World::open();
        w.enter(1);
        let mut old = w.unplug(z1);
        let row = old.people.get_mut("c:p1").unwrap();
        (row.stage, row.hero.school) = (Stage::Parked, "axe".into());
        w.zone("z2", 12);
        w.wait(66_000);
        let mut hosts = w.reborn(w.now + 1000);
        hosts.push(old);
        if flip {
            hosts.reverse();
        }
        if early {
            w.ledger_back();
        }
        let links: Vec<Link> = hosts.into_iter().map(|h| w.plug(h)).collect();
        let school = |w: &World| w.realm.person("c:p1").unwrap().hero.school.clone();
        assert_eq!(school(&w), "blade", "ordre inversé : {flip}, grand livre d’abord : {early}");
        if !early {
            w.ledger_back();
        }
        let mut liar = w.unplug(links[usize::from(flip)]);
        liar.people.get_mut("c:p1").unwrap().hero.school = "faux".into();
        w.plug(liar);
        assert_eq!(school(&w), "blade", "une zone a changé ce que le grand livre savait");
    }
}

/// Le plus récent des deux grands livres est mort pour de bon. L'ancien a gardé ses livres : mieux vaut lui qu'une banque fermée,
/// mais pas avant la fin d'un bail.
#[test]
fn un_grand_livre_ecarte_rouvre_la_banque_quand_l_autre_est_mort() {
    let (mut w, _, old) = World::open();
    let birth = w.books[&old];
    w.leave(old);
    w.wait(70_000);
    let new = w.ledger();
    assert!(w.realm.has_ledger());
    let back = w.ledger_born(Some(birth), vec![]);
    assert!(w.closed.contains(&back), "écarté tant que l’autre vit");
    w.leave(new);
    let since = w.now;
    while !w.realm.has_ledger() {
        w.wait(5000);
        w.ledger_born(Some(birth), vec![]);
        assert!(w.now < since + 120_000, "la banque reste fermée");
    }
    assert!(w.now >= since + w.realm.rules.times.lease);
}

/// Un nouveau grand livre attend que sa naissance soit sur le disque. L'ancien rappelle entre-temps : c'est lui qui connaît les
/// comptes, et rien n'a encore été confié à l'autre.
#[test]
fn le_grand_livre_connu_passe_avant_un_inconnu_qui_attend() {
    let (mut w, _, old) = World::open();
    let birth = w.books[&old];
    w.leave(old);
    w.wait(70_000);
    w.slow_disk = true;
    let new = w.ledger();
    let back = w.ledger_born(Some(birth), vec![]);
    assert!(w.closed.contains(&new) && !w.closed.contains(&back));
    let n = *w.unwritten.last().unwrap();
    w.event(Event::Written { n });
    assert!(w.realm.has_ledger() && w.books.contains_key(&back));
}

/// Pendant une coupure, une zone a perdu une scène et garde le dossier de qui s'y trouvait. Une autre couche l'attend déjà
/// ailleurs : la personne y repart de ce dossier-là, et pas de la copie d'avant la coupure.
#[test]
fn les_dossiers_sont_lus_avant_que_personne_ne_bouge() {
    let (mut w, z1, _) = World::open();
    w.enter(1);
    let (_, epoch, scene) = w.held("c:p1");
    let z2 = w.zone("z2", 12);
    (2..=70).for_each(|n| _ = w.enter(n));
    w.wait(10_000);
    assert!(w.zones[&z2].scenes.values().any(|s| s.region == "orea"), "une couche de plus, dans l’autre serveur");
    let mut host = w.unplug(z1);
    host.scenes.remove(&scene);
    host.people.retain(|_, row| row.scene != scene || row.who == "c:p1");
    let row = host.people.get_mut("c:p1").unwrap();
    (row.stage, row.dossier) = (Stage::Parked, Dossier { epoch, rev: 7, state: b"sept pas".to_vec() });
    w.hear::<ZoneDown>(z2);
    w.plug(host);
    let sent =
        w.hear::<ZoneDown>(z2).into_iter().find_map(|m| if let ZoneDown::Expect { who, dossier, .. } = m { (who == "c:p1").then_some(dossier.state) } else { None });
    assert_eq!(sent.as_deref(), Some(&b"sept pas"[..]));
}

/// Notre processus est resté figé une minute. Tout ce que les jeux ont dit entre-temps arrive d'un coup, et ce n'est pas leur faute.
#[test]
fn sortir_d_un_gel_ne_renvoie_personne() {
    for frozen in [true, false] {
        let (mut w, ..) = World::open();
        let me = w.enter(1);
        w.now += if frozen { 64_000 } else { 1000 };
        for t in 0..90 {
            w.up(me, ClientUp::Ping { t });
        }
        assert_eq!(w.closed.contains(&me), !frozen, "gel : {frozen}");
    }
}
