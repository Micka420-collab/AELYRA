//! Groupes et discussion.
//!
//! Le Royaume choisit qui entend quoi : un client ne reçoit jamais une phrase qui ne lui est pas destinée, et les
//! blocages s'appliquent dans les deux sens. Rien ne dit jamais « cette personne t'a coupé, ou bloqué » : ce que tu lui envoies part
//! comme le reste, et n'arrive pas. Un refus le dirait, puisque tout le monde voit qu'elle est là.
use crate::{Ms, SceneId, realm::*};
use aelyra_wire::*;
use std::{
    collections::{BTreeMap, BTreeSet},
    sync::Arc,
};

const GONE: &str = "Cette personne n’est pas joignable.";
const STALE: &str = "Cette invitation n’est plus valable.";
const SOON: &str = "La discussion privée se réveille. Réessaie dans un instant.";
const OUTSIDE: &str = "Entre d’abord dans le monde.";
const BY_RECEIPT: &str = "Signale une voix depuis la liste de celles que tu viens d’entendre.";
/// Une oreille tarde : la phrase est perdue plutôt que répétée hors de propos.
const EARS: Ms = 2000;

/// Texte affichable : sans caractère invisible, sans sens d'écriture retourné, sans empilement d'accents.
pub fn clean(text: &str) -> String {
    let (mut out, mut marks, mut gap) = (String::with_capacity(text.len()), 0, false);
    for c in text.chars() {
        let mark = matches!(c as u32, 0x300..=0x36F | 0x483..=0x489 | 0x1AB0..=0x1AFF | 0x1DC0..=0x1DFF | 0x20D0..=0x20FF | 0xFE20..=0xFE2F);
        marks = if mark { marks + 1 } else { 0 };
        let blank = c.is_whitespace() || matches!(c as u32, 0x115F | 0x1160 | 0x2800 | 0x3164 | 0xFFA0);
        let hidden = c.is_control()
            || matches!(c as u32, 0xAD | 0x34F | 0x61C | 0x180B..=0x180F | 0x200B..=0x200F | 0x202A..=0x202E | 0x2060..=0x206F | 0xFEFF | 0xFFF0..=0xFFFB | 0xE0000..=0xE0FFF);
        if blank {
            gap = true;
        } else if !hidden && marks <= 2 {
            if gap && !out.is_empty() {
                out.push(' ');
            }
            gap = false;
            out.push(c);
        }
    }
    out
}

impl Person {
    /// Elle accepte d'entendre quelqu'un de ce compte, qui a lui-même bloqué ceux-là. Couper vaut pour celle qui coupe, bloquer
    /// pour les deux, et toujours de compte à compte.
    fn hears(&self, number: u64, blocked: &BTreeSet<u64>) -> bool {
        !self.muted.contains(&number) && !self.blocked.contains(&number) && !blocked.contains(&self.number)
    }
}

impl Realm {
    /// Une personne citée par son identifiant ou par son nom affiché.
    fn find(&self, text: &str) -> Option<String> {
        if self.people.contains_key(text) { Some(text.to_owned()) } else { self.names.get(&text.to_lowercase()).cloned() }
    }
    fn online(&self, who: &str) -> bool {
        self.people.get(who).is_some_and(|p| p.client.is_some())
    }
    /// `listener` accepte d'entendre `speaker`. Ne sert jamais à choisir une réponse : elle dirait qui a coupé qui.
    fn hears(&self, listener: &str, speaker: &str) -> bool {
        let (Some(l), Some(s)) = (self.people.get(listener), self.people.get(speaker)) else { return false };
        l.hears(s.number, &s.blocked)
    }
    /// Le grand livre a dit qui ces deux personnes bloquent. Sans lui, un message privé pourrait passer malgré un blocage.
    fn guarded(&self, a: &str, b: &str) -> bool {
        [a, b].iter().all(|who| self.people.get(*who).is_some_and(|p| p.shut))
    }

    // -- groupes -------------------------------------------------------------------------
    pub(crate) fn party(&mut self, who: &str, act: PartyAct, other: &str) {
        let done = match act {
            PartyAct::Invite => self.invite(who, other),
            PartyAct::Accept => self.accept(who, other),
            PartyAct::Decline => self.decline(who, other),
            PartyAct::Leave if self.leave_party(who) => Ok(()),
            PartyAct::Leave => Err("Tu n’es dans aucun groupe.".into()),
            PartyAct::Kick => self.led(who, other).map(|(_, other)| {
                self.leave_party(&other);
                self.notice(&other, Tone::Party, "Tu ne fais plus partie du groupe.");
            }),
            PartyAct::Lead => self.led(who, other).map(|(id, other)| {
                if let Some(p) = self.parties.get_mut(&id) {
                    p.leader = other;
                }
                self.party_changed(id);
            }),
        };
        if let Err(why) = done {
            self.tell(who, &ClientDown::Refused { what: "party".into(), why: clip(&why, 240) });
        }
    }

    /// Vérifie que `who` mène un groupe dont `other` est membre.
    fn led(&self, who: &str, other: &str) -> Result<(u64, String), String> {
        let id = self.people.get(who).and_then(|p| p.party).ok_or("Tu n’es dans aucun groupe.")?;
        let party = self.parties.get(&id).filter(|p| p.leader == who).ok_or("Seule la personne qui mène le groupe peut faire cela.")?;
        let other = self.find(other).filter(|o| o != who && party.members.contains(o)).ok_or("Cette personne n’est pas dans ton groupe.")?;
        Ok((id, other))
    }

    fn invite(&mut self, who: &str, other: &str) -> Result<(), String> {
        let other = self.find(other).filter(|o| o != who).ok_or(GONE)?;
        if !self.online(&other) {
            return Err(GONE.into());
        }
        if !self.guarded(who, &other) {
            return Err(SOON.into());
        }
        if self.bonds(&other).party != 0 {
            return Err("Cette personne a déjà un groupe.".into());
        }
        let me = self.people.get(who).ok_or("Inconnu")?;
        let (name, mine) = (me.hero.name.clone(), me.party);
        if let Some(p) = mine.and_then(|id| self.parties.get(&id)) {
            if p.leader != who {
                return Err("Seule la personne qui mène le groupe peut inviter.".into());
            }
            if p.invited.contains_key(&other) {
                return Err("Ton invitation est déjà partie.".into());
            }
            if p.members.len() + p.invited.len() >= self.rules.party_max {
                return Err("Ton groupe est complet.".into());
            }
        }
        let id = mine.unwrap_or_else(|| self.next());
        let until = self.now + self.rules.invite;
        let fresh = || Party { leader: who.to_owned(), members: vec![who.to_owned()], invited: BTreeMap::new(), formed: false };
        self.parties.entry(id).or_insert_with(fresh).invited.insert(other.clone(), until);
        if let Some(p) = self.people.get_mut(who) {
            p.party = Some(id);
        }
        self.arm(self.rules.invite, Timer::Invite { party: id, who: other.clone() });
        if self.hears(&other, who) {
            self.tell(&other, &ClientDown::Invited { who: who.to_owned(), name });
        }
        Ok(())
    }

    /// L'invitation reçue de cette personne, ou la plus récente si aucune n'est nommée.
    fn invitation(&self, who: &str, from: &str) -> Result<u64, String> {
        let from = if from.is_empty() { None } else { Some(self.find(from).ok_or(STALE)?) };
        // Une invitation tue attend la fin de son délai comme une autre, mais personne ne peut l'accepter.
        let fits = |p: &Party| from.as_ref().is_none_or(|f| p.leader == *f) && self.hears(who, &p.leader);
        let best = self.parties.iter().filter(|(_, p)| fits(p)).filter_map(|(id, p)| p.invited.get(who).map(|until| (*until, *id))).max();
        Ok(best.ok_or(STALE)?.1)
    }
    fn accept(&mut self, who: &str, from: &str) -> Result<(), String> {
        let id = self.invitation(who, from)?;
        if self.bonds(who).party != 0 {
            return Err("Quitte d’abord ton groupe.".into());
        }
        self.leave_party(who); // ses propres invitations, restées sans réponse
        let Some(party) = self.parties.get_mut(&id) else { return Err("Ce groupe n’existe plus.".into()) };
        party.invited.remove(who);
        party.members.push(who.to_owned());
        party.formed = true;
        if let Some(p) = self.people.get_mut(who) {
            p.party = Some(id);
        }
        self.party_changed(id);
        Ok(())
    }
    /// La règle vient de réunir deux personnes : une fusée a trouvé son renfort. Les groupes se tiennent ici ; si ce n'est plus
    /// possible, le grand livre apprend ce qui est vrai.
    pub(crate) fn unite(&mut self, who: &str, with: &str) {
        let here = [who, with].iter().all(|w| self.people.get(*w).is_some_and(|p| p.client.is_some()));
        let id = self.people.get(with).and_then(|p| p.party);
        let party = id.and_then(|id| self.parties.get(&id));
        let full = party.is_some_and(|p| p.members.len() >= self.rules.party_max);
        if who == with || !here || full || self.bonds(who).party != 0 {
            self.tell_bonds(who);
            self.tell_bonds(with);
            return;
        }
        // Qui arrive prend la place de l'invitation la plus récente, si elles l'occupaient toutes.
        if let Some((id, p)) = id.zip(party).filter(|(_, p)| p.members.len() + p.invited.len() >= self.rules.party_max && !p.invited.contains_key(who))
            && let Some(last) = p.invited.iter().max_by_key(|(_, until)| **until).map(|(w, _)| w.clone())
        {
            self.uninvite(id, &last, "n’a plus de place dans ton groupe.");
        }
        self.leave_party(who); // ses propres invitations, restées sans réponse
        let id = self.people.get(with).and_then(|p| p.party).unwrap_or_else(|| self.next());
        let fresh = || Party { leader: with.to_owned(), members: vec![with.to_owned()], invited: BTreeMap::new(), formed: false };
        let party = self.parties.entry(id).or_insert_with(fresh);
        party.invited.remove(who);
        party.members.push(who.to_owned());
        party.formed = true;
        for w in [who, with] {
            if let Some(p) = self.people.get_mut(w) {
                p.party = Some(id);
            }
        }
        self.party_changed(id);
    }
    fn decline(&mut self, who: &str, from: &str) -> Result<(), String> {
        let id = self.invitation(who, from)?;
        self.uninvite(id, who, "ne vient pas pour l’instant.");
        Ok(())
    }
    pub(crate) fn invite_over(&mut self, party: u64, who: &str) {
        if self.parties.get(&party).and_then(|p| p.invited.get(who)).is_some_and(|until| *until <= self.now) {
            self.uninvite(party, who, "n’a pas répondu.");
        }
        self.party_trim(party);
    }
    fn uninvite(&mut self, id: u64, who: &str, why: &str) {
        let Some(p) = self.parties.get_mut(&id) else { return };
        p.invited.remove(who);
        let leader = p.leader.clone();
        let name = self.people.get(who).map(|p| p.hero.name.clone()).unwrap_or_default();
        self.notice(&leader, Tone::Party, &format!("{name} {why}"));
        self.party_trim(id);
    }

    pub(crate) fn leave_party(&mut self, who: &str) -> bool {
        let Some(id) = self.people.get_mut(who).and_then(|p| p.party.take()) else { return false };
        if let Some(p) = self.parties.get_mut(&id) {
            p.members.retain(|m| m != who);
            if p.leader == who {
                let online = p.members.iter().find(|m| self.people.get(*m).is_some_and(|p| p.client.is_some()));
                p.leader = online.or(p.members.first()).cloned().unwrap_or_default();
            }
        }
        self.alone(who);
        // Une personne seule n'a plus de groupe, même si une invitation court encore.
        let last = self.parties.get_mut(&id).filter(|p| p.formed && p.members.len() == 1).and_then(|p| {
            p.formed = false;
            p.members.first().cloned()
        });
        match last {
            Some(last) => self.alone(&last),
            None => self.party_changed(id),
        }
        self.party_trim(id);
        true
    }

    /// Ferme un groupe qui n'a plus lieu d'être : une personne seule, et plus d'invitation en attente.
    pub(crate) fn party_trim(&mut self, id: u64) {
        if self.parties.get(&id).is_some_and(|p| p.members.is_empty() || p.members.len() == 1 && p.invited.is_empty())
            && let Some(p) = self.parties.remove(&id)
        {
            for who in p.members {
                if let Some(p) = self.people.get_mut(&who) {
                    p.party = None;
                }
                self.alone(&who);
            }
        }
    }
    /// Dit à tous que cette personne n'a plus de groupe.
    fn alone(&mut self, who: &str) {
        self.tell_bonds(who);
        self.tell(who, &ClientDown::Party { leader: String::new(), members: vec![] });
    }

    fn party_changed(&mut self, id: u64) {
        for who in self.parties.get(&id).map(|p| p.members.clone()).unwrap_or_default() {
            self.tell_bonds(&who);
        }
        self.tell_party(id);
    }
    pub(crate) fn party_changed_for(&mut self, who: &str) {
        if let Some(id) = self.people.get(who).and_then(|p| p.party) {
            self.tell_party(id);
        }
    }
    fn tell_party(&mut self, id: u64) {
        let Some(party) = self.parties.get(&id).filter(|p| p.formed) else { return };
        let members: Vec<Member> = party
            .members
            .iter()
            .filter_map(|m| self.people.get(m))
            .map(|p| {
                let scene = p.seat.here().and_then(|s| self.scenes.get(&s));
                let (region, layer) = scene.map_or((String::new(), 0), |s| (self.rules.regions[s.region].id.clone(), s.layer));
                Member { who: p.who.clone(), name: p.hero.name.clone(), online: p.client.is_some(), region, layer }
            })
            .collect();
        let to = party.members.iter().filter_map(|m| self.people.get(m)?.client).collect();
        let msg = ClientDown::Party { leader: party.leader.clone(), members };
        self.fan(to, &msg, false);
    }

    /// Ce que la zone doit savoir pour décider si un coup porte entre deux personnes.
    pub fn bonds(&self, who: &str) -> Bonds {
        let p = self.people.get(who);
        let party = p.and_then(|p| p.party).and_then(|id| Some((id, self.parties.get(&id)?))).filter(|(_, p)| p.formed);
        Bonds {
            party: party.map_or(0, |(id, _)| id),
            leads: party.is_some_and(|(_, p)| p.leader == who),
            guild: p.map(|p| p.guild.clone()).unwrap_or_default(),
            party_open_ms: p.map_or(0, |p| p.party_open),
            guild_open_ms: p.map_or(0, |p| p.guild_open),
            voice: p.is_some_and(|p| p.voice.open()),
        }
    }
    /// Groupe, guilde et réglages de trêve : la zone et le grand livre les reçoivent, jamais les autres joueurs.
    pub(crate) fn tell_bonds(&mut self, who: &str) {
        let ties = self.bonds(who);
        if let Some(link) = self.ledger {
            self.send(link, &LedgerDown::Party { who: who.to_owned(), party: ties.party }, false);
        }
        self.retune(who);
        self.tell_ties(who, ties);
    }
    /// La zone seule : elle tient ou attend cette personne.
    pub(crate) fn tell_ties(&mut self, who: &str, ties: Bonds) {
        if let Some(p) = self.people.get_mut(who) {
            p.voice.aired = ties.voice;
        }
        if let Some(zone) = self.people.get(who).and_then(|p| p.seat.scene()).and_then(|s| self.scenes.get(&s)).map(|s| s.zone.clone()) {
            self.to_zone(&zone, &ZoneDown::Ties { who: who.to_owned(), ties });
        }
    }
    pub(crate) fn join_guild(&mut self, who: &str, guild: &str) {
        let Some(p) = self.people.get_mut(who) else { return };
        let old = std::mem::replace(&mut p.guild, guild.to_owned());
        if old == guild {
            return;
        }
        self.retune(who);
        if let Some(g) = self.guilds.get_mut(&old) {
            g.remove(who);
            if g.is_empty() {
                self.guilds.remove(&old);
            }
        }
        if !guild.is_empty() {
            self.guilds.entry(guild.to_owned()).or_default().insert(who.to_owned());
        }
    }

    /// Après un redémarrage du Royaume, les groupes reviennent avec leurs membres : chaque zone connaît les liens des siens.
    pub(crate) fn adopt_party(&mut self, who: &str, ties: &Bonds) {
        let Some(p) = self.people.get_mut(who) else { return };
        // Le grand livre a parlé depuis notre démarrage : il en sait plus que la zone.
        if p.guild.is_empty() && !p.tied {
            (p.party_open, p.guild_open) = (ties.party_open_ms, ties.guild_open_ms);
            self.join_guild(who, &ties.guild);
        }
        if ties.party == 0 || self.people.get(who).is_none_or(|p| p.party.is_some()) {
            return;
        }
        let max = self.rules.party_max;
        let fresh = || Party { leader: who.to_owned(), members: vec![], invited: BTreeMap::new(), formed: true };
        let party = self.parties.entry(ties.party).or_insert_with(fresh);
        if party.members.len() >= max {
            return;
        }
        party.members.push(who.to_owned());
        if ties.leads {
            party.leader = who.to_owned();
        }
        if let Some(p) = self.people.get_mut(who) {
            p.party = Some(ties.party);
        }
        self.arm(self.rules.absent, Timer::Invite { party: ties.party, who: String::new() }); // si personne d'autre ne revient
        self.arm(self.rules.absent, Timer::Absent { who: who.to_owned() }); // si elle ne revient pas elle-même
        self.party_changed(ties.party);
    }

    /// Partie depuis trop longtemps : le groupe ne l'attend plus. Son personnage, lui, est gardé.
    pub(crate) fn absent(&mut self, who: &str) {
        if self.people.get(who).is_some_and(|p| p.client.is_none() && self.now >= p.seen + self.rules.absent) {
            self.leave_party(who);
        }
    }

    // -- discussion ------------------------------------------------------------------------
    pub(crate) fn say(&mut self, who: &str, channel: Channel, to: &str, text: &str) {
        if let Err(why) = self.speak(who, channel, to, text) {
            self.tell(who, &ClientDown::Refused { what: "say".into(), why: clip(&why, 240) });
        }
    }
    fn speak(&mut self, who: &str, channel: Channel, to: &str, text: &str) -> Result<(), String> {
        let text: Arc<str> = clean(text).into();
        if text.is_empty() {
            return Err("Ce message est vide.".into());
        }
        if text.chars().count() > self.rules.chat_chars {
            return Err(format!("{} caractères au plus.", self.rules.chat_chars));
        }
        let p = self.people.get(who).ok_or("Inconnu")?;
        let scene = p.seat.here().and_then(|s| self.scenes.get(&s));
        let hearers: Vec<String> = match channel {
            Channel::Near => {
                // Seule la zone sait qui se trouve à portée de voix.
                let zone = scene.ok_or(OUTSIDE)?.zone.clone();
                let n = self.next() as u32;
                self.ears.insert(n, (who.to_owned(), text));
                self.arm(EARS, Timer::Ears { n });
                return if self.to_zone(&zone, &ZoneDown::Listen { n, who: who.to_owned() }) { Ok(()) } else { Err("Ton serveur ne répond pas.".into()) };
            }
            Channel::Zone => {
                let same = |w: &&String| self.people.get(*w).is_some_and(|o| o.zone == p.zone);
                scene.ok_or(OUTSIDE)?.people.iter().filter(same).cloned().collect()
            }
            Channel::Trade => {
                let region = scene.ok_or(OUTSIDE)?.region;
                self.scenes.values().filter(|s| s.region == region).flat_map(|s| s.people.iter().cloned()).collect()
            }
            Channel::Party => p.party.and_then(|id| self.parties.get(&id)).filter(|p| p.formed).ok_or("Tu n’es dans aucun groupe.")?.members.clone(),
            Channel::Guild => self.guilds.get(&p.guild).ok_or("Tu n’as pas de guilde.")?.iter().cloned().collect(),
            Channel::Whisper => {
                let other = self.find(to).filter(|o| o != who).ok_or(GONE)?;
                if !self.online(&other) {
                    return Err(GONE.into());
                }
                if !self.guarded(who, &other) {
                    return Err(SOON.into());
                }
                vec![who.to_owned(), other]
            }
        };
        self.deliver(who, channel, text, hearers);
        Ok(())
    }

    fn deliver(&mut self, who: &str, channel: Channel, text: Arc<str>, hearers: Vec<String>) {
        let Some(me) = self.people.get(who) else { return };
        let (name, number, blocked) = (me.hero.name.clone(), me.number, me.blocked.clone());
        let to =
            if channel == Channel::Whisper { hearers.last().and_then(|o| self.people.get(o)).map(|o| o.hero.name.clone()).unwrap_or_default() } else { String::new() };
        let (mut links, from, now, keep) = (Vec::with_capacity(hearers.len()), Arc::<str>::from(who), self.now, self.rules.remember);
        for h in hearers {
            let Some(p) = self.people.get_mut(&h) else { continue };
            let Some(link) = p.client else { continue };
            if h != who {
                if !p.hears(number, &blocked) {
                    continue;
                }
                p.heard.push_back((now, from.clone(), text.clone()));
                while p.heard.len() > keep {
                    p.heard.pop_front();
                }
            }
            links.push(link);
        }
        self.tally.chat += links.len() as u64;
        let soft = matches!(channel, Channel::Near | Channel::Zone | Channel::Trade);
        self.fan(links, &ClientDown::Heard { channel, who: who.to_owned(), name, to, text: text.to_string(), at_ms: now }, soft);
    }

    /// La zone a dit qui est à portée de voix. On ne la croit que pour des personnes de la même scène.
    pub(crate) fn ears(&mut self, zone: &str, n: u32, near: Vec<String>) {
        // Les numéros se suivent et se devinent : seule la zone interrogée peut répondre.
        let Some((who, text)) = self.ears.get(&n).filter(|(who, _)| self.sits_in(zone, who)).cloned() else { return };
        self.ears.remove(&n);
        let place = |w: &str| -> Option<SceneId> { self.people.get(w)?.seat.here() };
        let here = place(&who);
        let mut hearers: Vec<String> = near.into_iter().filter(|h| *h != who && place(h) == here).collect();
        hearers.push(who.clone());
        self.deliver(&who, Channel::Near, text, hearers);
    }

    /// Un signalement part avec ce que la personne a réellement entendu, pris ici et non dans son jeu.
    pub(crate) fn report(&mut self, who: &str, other: &str, blame: Blame, text: &str) {
        // Une voix se signale avec le reçu du relais. Ici, rien ne prouverait qu'on l'a entendue.
        if blame == Blame::Voice {
            self.tell(who, &ClientDown::Refused { what: "report".into(), why: BY_RECEIPT.into() });
            return;
        }
        // Même réponse que la personne visée soit connue ou non : un signalement n'apprend rien sur elle.
        let thanks = "Merci. Une personne de l’équipe lira ton signalement.";
        if other == who || !self.people.contains_key(other) {
            self.notice(who, Tone::Info, thanks);
            return;
        }
        let since = self.now.saturating_sub(self.rules.remember_ms);
        let lines =
            self.people.get(who).map(|p| p.heard.iter().filter(|(at, from, _)| *at >= since && **from == *other).map(|(at, _, text)| (*at, text.to_string())).collect());
        self.out.push(Action::Report { by: who.to_owned(), who: other.to_owned(), blame, text: clean(text), heard: lines.unwrap_or_default() });
        self.notice(who, Tone::Info, thanks);
    }
}
