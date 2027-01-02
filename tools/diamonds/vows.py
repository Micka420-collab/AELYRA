"""Paroles : ce qu'un groupe promet devant un donjon, et qui durcit en diamant s'il le tient.

Le client ne fait que nommer une parole en se disant prêt, puis en entrant. Tout le
reste est constaté par le serveur, dans l'opération même qui finit le donjon :
défaites, chutes, fioles bues, durée des combats, et qui est encore là.

Ce qui rend une parole difficile sans la rendre injuste :
- on ne promet rien devant une porte que l'on n'a jamais finie ;
- une parole par jour, gardée trois jours : elle a du poids, et aucun robot ne peut
  essayer jusqu'à ce que cela passe. Tant qu'aucun combat n'a commencé, sortir la reprend ;
- une parole tenue ne se donne plus deux fois au même endroit ;
- on se bat avec la force du lieu : ni l'équipement ni l'or n'aident, et les points
  de compétence comptent comme pour une personne du lieu ;
- la moitié du groupe au moins doit avoir quelque chose à gagner : une équipe
  d'experts ne peut pas porter un acheteur ;
- on ne vient pas plus nombreux que prévu : une quatrième personne rendait
  certaines paroles deux fois plus faciles ;
- on entre ensemble, on finit ensemble.
"""
from ..combat.talents import SHEET, dress, technique
from ..estate.world import Refused, need

WEEK_H = 168
PARTS = ("no_defeat", "no_fall", "no_drink", "one_less", "alone", "in_time")


def tempered(ref, stats, level, weight=1.0):
    """La force du lieu : sous une parole, personne n'est plus fort qu'une personne du niveau conseillé à l'équipement ordinaire.

    Ni une arme rare et son effet, ni un plat, ni une garde n'y changent rien : ce qui s'achète avec de l'or n'aide pas. Reste
    ce que l'on a appris : les techniques connues à ce niveau, avec leurs rangs et leurs mutations, et autant de points de la
    Trame qu'une personne du lieu. `weight` : part de cette force que la parole laisse.

    La fiche est refaite à partir de ce que l'on a appris, jamais recopiée, et reste au plus celle de la personne. Une
    statistique inventée demain ne manquera donc pas au combat, et ne passera pas en douce non plus."""
    class_id, here, learned = stats["class_id"], min(stats["level"], level), stats["learned"]
    base, cls, grown = ref.combat["base"], ref.classes[class_id], ref.curve(level) * weight
    sheet = ref.character(class_id, stats["voie"], here)
    sheet.update(hp=base["hp"] * cls["hp_mult"] * grown, power=base["power"] * cls["power_mult"] * grown)
    woven = ref.trame.weave(class_id, awake(ref.trame, class_id, stats.get("talents", {}).get("code", ""), here))
    for a in sheet["abilities"]:
        if a in ref.abilities:
            known = ref.ability(a, learned["ranks"].get(a, 1), learned["mutations"].get(a))
            sheet["abilities"][a] = technique(known, woven) if woven else known
    if woven:
        dress(sheet, woven)
    return {**sheet, **{k: min(sheet[k], stats[k]) for k in (*SHEET, "gauge_max")}}


def awake(trame, class_id, code, level):
    """Les points d'une personne qui comptent à ce niveau : autant qu'une personne du lieu en a. Les étages les plus hauts dorment les premiers."""
    rules, nodes, ranks = trame.rules, trame.tree(class_id)["nodes"], trame.decode(class_id, code)
    opens = [(rules["seam"] if n["kind"] == "seam" else rules["strata"][n["stratum"] - 1])["level"] for n in nodes]
    extra = sum(ranks) - trame.points(level)
    for i in sorted(range(len(nodes)), key=lambda i: (opens[i], nodes[i]["kind"] == "seam", i), reverse=True):
        off = ranks[i] if opens[i] > level else min(ranks[i], max(0, extra))
        ranks[i], extra = ranks[i] - off, extra - off
    return ranks


class Vows:
    def __init__(self, world, expeditions, purse, catalog):
        self.w, self.x, self.purse, self.c, self.r = world, expeditions, purse, catalog, catalog.rules
        self.account = lambda who: who             # posé par Desk : personnage -> compte
        self.full_at = {}                          # compte -> heure où sa réserve de paroles sera pleine
        self.given = {}                            # expédition en cours -> porte, parole, compte -> personnage, comptes qui ont à y gagner
        self.held = {}                             # (compte, porte, parole) -> exploit
        self.feats = {}                            # exploit -> ce qui s'est passé, qui était là, et le diamant de chacun
        self.record = {}                           # compte -> (paroles données, tenues, tenues pour les autres)
        self.decisions = ()                        # reprises et retours décidés par une personne : (heure, exploit, quoi, raison)
        self.news = ()                             # diamants nés, le plus récent en dernier : l'écran les montre

    # -- ce que l'on peut promettre -------------------------------------------------
    def week(self):
        """Semaines pleines depuis l'ouverture du serveur."""
        return int(self.w.now // WEEK_H)

    def offered(self, door):
        """Paroles qu'on peut donner devant cette porte. Celles des semaines passées restent : rien n'est perdu pour qui n'était pas là."""
        always = [word for word in self.c.pays.get(door, {}) if not self.c.words[word]["weekly"]]
        return (*always, *(word for at, word in self.c.weeks[:self.week() + 1] if at == door))

    def limit(self, run):
        """Secondes de combat permises, selon que le groupe est au complet ou non."""
        size = "full" if len(run.members) >= self.x.ref.dungeons[run.dungeon]["group_target"] else "less"
        return self.c.doors[run.dungeon]["in_time_s"][size]

    def reserve(self, account):
        """Paroles que ce compte peut encore donner, et l'heure de la prochaine ou None si la réserve est pleine."""
        every, most = self.r["word_every_h"], self.r["words_kept"]
        full = max(self.full_at.get(account, 0), self.w.now)
        n = int((self.w.now + most * every - full) / every + 1e-9)
        return n, None if n >= most else full - (most - 1 - n) * every

    def _spend(self, account, words):
        every = self.r["word_every_h"]
        self.w.assign(self.full_at, account, max(self.full_at.get(account, 0), self.w.now) + every if words > 0 else self.full_at.get(account, 0) - every)

    # -- faits du serveur -------------------------------------------------------------
    def entering(self, who):
        """Appelé pour chaque personne qui entre. Refuser ici annule toute l'entrée : personne n'a rien donné."""
        run = self.x.runs[self.x.inside[who]]
        if run.oath is None or who != run.members[0]:
            return                                 # une parole se donne à plusieurs, en une fois
        self.sweep()
        people = self.allowed(run.dungeon, run.oath, run.members)
        for a in people:
            self._spend(a, 1)
            self._count(a, 1, 0, 0)
        self.w.assign(self.given, run.id, {"door": run.dungeon, "word": run.oath, "people": people, "gain": tuple(sorted(a for a in people if (a, run.dungeon, run.oath) not in self.held))})

    def allowed(self, door, word, members):
        """Refuse si ces personnes ne peuvent pas donner cette parole ici. Sinon, rend compte -> personnage."""
        parts, n, target = self.c.words[word]["parts"], len(members), self.x.ref.dungeons[door]["group_target"]
        people = {self.account(p): p for p in members}
        need(len(people) == n, "Une même personne ne compte pas deux fois")
        size = 1 if "alone" in parts else target - 1 if "one_less" in parts else min(n, target)
        need(n == size, "Cette parole se donne seul" if size == 1 else "Cette parole se donne à %d%s, pas à %d" % (size, "" if "one_less" in parts else " au plus", n))
        need(all(door in self.x.cleared.get(p, ()) for p in members), "Chacun doit déjà avoir fini ce donjon une fois")
        need(sum((a, door, word) not in self.held for a in people) * 100 >= n * self.r["least_new_percent"], "Trop de personnes ici ont déjà tenu cette parole" if n > 1 else "Tu as déjà tenu cette parole ici")
        need(all(self.reserve(a)[0] for a in people), "Quelqu’un ici n’a plus de parole à donner aujourd’hui" if n > 1 else "Tu n’as plus de parole à donner aujourd’hui")
        return people

    def bar(self, door, word, members):
        """La phrase qui dit pourquoi ce groupe ne peut pas donner cette parole ici, ou None. La même à l'écran et au refus."""
        try:
            self.allowed(door, word, members)
        except Refused as why:
            return str(why)

    def facts(self, run):
        """Chaque partie de la parole : tenue jusqu'ici, rompue, ou None si une panne en a caché une partie."""
        said = lambda count: None if count is None else not any(count.values())
        known = {"no_defeat": run.defeats == 0, "no_fall": run.defeats == 0 and said(run.fallen), "no_drink": said(run.drunk), "one_less": True, "alone": True, "in_time": None if run.fought is None else run.fought <= self.limit(run)}
        return {"together": run.present == frozenset(run.members), **{part: known[part] for part in self.c.words[run.oath]["parts"]}}

    def ended(self, run):
        """Donjon fini. La parole durcit, elle est rompue, ou le serveur ne sait pas et la rend."""
        row = self.given.get(run.id)
        if row is None:
            return
        self.w.assign(self.given, run.id, None)
        facts = self.facts(run)
        if run.over == "cleared" and all(facts.values()):
            return self._harden(run, row)
        together = facts.pop("together")
        doubt = (run.fought is None or None in facts.values()) and False not in facts.values()      # une panne n'est la faute de personne
        if run.begun == 0 or doubt and (together if run.over == "cleared" else run.over == "left"):
            for a in row["people"]:
                self._spend(a, -1)
                self._count(a, -1, 0, 0)

    def _harden(self, run, row):
        feat, count = self.w.serial("p"), self.c.pays[row["door"]][row["word"]]
        # Relu maintenant, pas à l'entrée : la même parole a pu être tenue par un autre personnage du compte, ou rendue par une décision, pendant ce temps.
        lots = {a: self.purse.earn(a, count, feat) for a in row["gain"] if (a, row["door"], row["word"]) not in self.held}
        for a in row["people"]:
            self._count(a, 0, 1, a not in lots)
            if a in lots:
                self.w.assign(self.held, (a, row["door"], row["word"]), feat)
        if not lots:                               # parole tenue, mais chacun l'avait déjà : aucun diamant, rien à annoncer
            return
        self.w.assign(self.feats, feat, {"run": run.id, "door": row["door"], "word": row["word"], "at": self.w.now, "names": tuple(sorted(row["people"].values())), "count": count, "lots": lots, "struck": ()})
        self.w.put(self, "news", (*self.news, {"fact": "diamond.born", "feat": feat, "at": self.w.now, "door": row["door"], "word": row["word"], "names": tuple(sorted(row["people"].values())),
                                               "earned": tuple(sorted(row["people"][a] for a in lots)), "count": count, "engraving": self.engraving(feat)})[-self.r["news"]:])

    def _count(self, account, given, kept, helped):
        a, b, c = self.record.get(account, (0, 0, 0))
        self.w.assign(self.record, account, (a + given, b + kept, c + helped))

    def sweep(self):
        """Range les expéditions abandonnées ou perdues, qui ne préviennent personne. Chaque heure, et dès que quelqu'un regarde une porte."""
        for rid in [rid for rid in self.given if self.x.runs[rid].over is not None]:
            self.w.within(self.ended, self.x.runs[rid])

    # -- décisions d'une personne chargée du serveur ---------------------------------------
    def annul(self, feat, reason):
        """Triche établie par une personne, jamais par un programme : les diamants et ce qu'ils ont payé sont repris. Rend les objets repris, par compte."""
        row = self._case(feat, reason)
        now = [a for a in row["lots"] if a not in row["struck"]]
        need(bool(now), "Rien à décider ici")
        taken = {a: self.purse.strike(row["lots"][a]) for a in now}
        for a in now:
            self.w.assign(self.held, (a, row["door"], row["word"]), None)
        self._decide(feat, {**row, "struck": tuple(row["lots"])}, "annulled", reason)
        return taken

    def restore(self, feat, reason):
        """Contestation acceptée : tout revient, sauf à qui a tenu la même parole au même endroit depuis, et l'a donc déjà."""
        row = self._case(feat, reason)
        late = tuple(a for a in row["struck"] if (a, row["door"], row["word"]) in self.held)
        need(len(late) < len(row["struck"]), "Rien à décider ici")
        for a in row["struck"]:
            if a not in late:
                self.purse.restore(row["lots"][a])
                self.w.assign(self.held, (a, row["door"], row["word"]), feat)
        self._decide(feat, {**row, "struck": late}, "restored", reason)

    def _case(self, feat, reason):
        need(feat in self.feats, "Rien à décider ici")
        need(type(reason) is str and 0 < len(reason.strip()) <= 200, "Il faut une raison")
        return self.feats[feat]

    def _decide(self, feat, row, what, reason):
        self.w.assign(self.feats, feat, row)
        self.w.put(self, "decisions", (*self.decisions, (self.w.now, feat, what, reason)))

    # -- lecture ------------------------------------------------------------------------
    def engraving(self, feat):
        row = self.feats[feat]
        return "%s · %s" % (self.c.words[row["word"]]["name"], self.x.ref.dungeons[row["door"]]["name"])

    def text(self, door, word, size="full"):
        """La parole telle qu'on la lit devant la porte, avec le temps de cette porte-ci."""
        return self.c.words[word]["text"].replace("{temps}", clock(self.c.doors[door]["in_time_s"]["less" if "one_less" in self.c.words[word]["parts"] else size]))

    def watch(self, least=20):
        """Ce qui mérite le regard d'une personne. Ne punit jamais rien : un groupe d'amis très fort ressemble à un robot.

        « regular » : tient bien plus souvent parole que nos meilleurs joueurs artificiels. « carrier » : tient surtout pour les autres."""
        out = []
        for account, (given, kept, helped) in sorted(self.record.items()):
            if given >= least and kept * 100 >= given * self.r["watch_percent"]:
                out.append({"account": account, "why": "regular", "given": given, "kept": kept})
            if helped >= least:
                out.append({"account": account, "why": "carrier", "given": given, "helped": helped})
        return out

    def audit(self):
        """Invariants des paroles. Vide si tout est juste."""
        bad = []
        born = {}
        for feat, row in self.feats.items():
            for a, lot in row["lots"].items():
                born[lot] = (a, row["count"], feat)
                if a not in row["struck"] and self.held.get((a, row["door"], row["word"])) != feat:
                    bad.append("diamant sans parole tenue : " + feat)
        earned = {lot: (x["account"], x["count"], x["from"]) for lot, x in self.purse.lots.items() if x["kind"] == "earned"}
        if born != earned:
            bad.append("diamant gagné sans exploit, ou exploit sans diamant")
        if any(a not in self.feats[feat]["lots"] or a in self.feats[feat]["struck"] for (a, _, _), feat in self.held.items()):
            bad.append("parole tenue sans exploit")
        most = self.r["words_kept"] * self.r["word_every_h"]
        bad += ["plus de paroles données que permis : " + a for a, at in self.full_at.items() if at > self.w.now + most + 1e-6]
        return bad


def clock(seconds):
    """150 -> « 2 min 30 »."""
    m, s = divmod(int(seconds), 60)
    return "%d s" % s if not m else "%d min" % m + (" %02d" % s if s else "")
