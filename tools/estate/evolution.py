"""Évolution visible : ce que chaque personnage a vécu, et ce que les autres en voient.

Un seul guichet, `fact`, reçoit ce que le serveur constate : une quête finie, un donjon
vaincu, une fête, une naissance. Aucune demande de client n'y mène. Les points, les plaques,
le fil, les nœuds, les pièces des villes et les titres s'en déduisent, et rien ne
redescend : tomber ne retire ni un niveau, ni une marque.
"""
from ..evolution import rules as R
from .world import need

DAY, WEEK = 24, 168


class Evolution:
    def __init__(self, world, truces, guilds, ref):
        self.w, self.truces, self.guilds, self.ref = world, truces, guilds, ref
        raw = world.rules.raw
        self.r, self.x = raw["evolution"], raw["experience"]
        self.gains = {row["id"]: row for row in self.x["gains"]}
        self.floor = {row["quest_id"]: row["points"] for row in self.x["lift"]}
        self.top = R.needed(self.x, self.x["rules"]["cap_level"])
        self.titles = {t["id"]: t for t in self.r["titles"]}
        self.quests = {q["id"]: q for q in raw["quests"]["records"]}
        self.known = {"quest": set(self.quests), **{kind: {row["id"] for row in raw[name]["records"]} for kind, name in (("vote", "server_choices"), ("ruin", "ruins"), ("crossing", "crossings"))}}
        self.patch_of = {zone: p["id"] for p in self.r["patches"]["records"] if p["source"]["kind"] == "city" for zone in p["source"]["ids"]}
        self.start = world.rules.estate["cities"][0]["zone_ids"][0]      # qui n'a encore bougé nulle part est au point de départ
        self.account = lambda who: who             # posé par Game : personnage -> compte
        self.heard = lambda who, kind: None        # posé par Game : les tenues écoutent
        self.dressed = lambda who: {}              # posé par Game : tenue gagnée que l'on voit
        self.points = {}                           # personnage -> points d'expérience
        self.opened = {}                           # personnage -> heure où chaque plaque s'est ouverte
        self.deeds = {}                            # (personnage, sorte de fait) -> identifiants, ou un nombre
        self.tally = {}                            # (personnage, gain) -> (jour ou semaine, fois payées, identifiants payés)
        self.patches = {}                          # personnage -> pièces des villes, dans l'ordre du voyage
        self.days, self.knots = {}, {}             # compte -> (marée, jours actifs) ; compte -> marées vécues
        self.doors = {}                            # donjon -> déjà vaincu sur ce serveur
        self.solo, self.crowns = {}, {}            # (marée, personnage) -> {donjon: meilleur temps} ; marée finie -> personnage
        self.whorls, self.drawn = {}, {}           # personnage -> dessin de sa neuvième plaque ; dessin -> personnage
        self.title_on, self.tier_on, self.hidden = {}, {}, {}      # choix du joueur : titre, plaque la plus haute, champs cachés
        self.played = {}                           # personnage -> ce que ses petites scènes ont déjà montré

    # -- faits du serveur -------------------------------------------------------
    def tell(self, who, kind, what):
        """Fait constaté hors du domaine : quête finie, voix donnée, stèle lue, croisement vécu."""
        need(what in self.known.get(kind, ()), "Fait inconnu")
        self.w.within(self.fact, who, kind, what)

    def fact(self, who, kind, what):
        """Le guichet. Toujours dans l'opération qui a produit le fait : si elle échoue, rien n'en reste."""
        if kind == "fall":
            self.w.assign(self.deeds, (who, kind), self.deeds.get((who, kind), 0) + what)
        else:
            done = self.deeds.get((who, kind), frozenset())
            new = what not in done
            if new:
                self.w.assign(self.deeds, (who, kind), done | {what})
            points = self._worth(who, kind, what, new)
            self._climb(who, points, self.floor.get(what, 0) if kind == "quest" else 0)
            if kind in self.r["rules"]["finished"]:
                self._finished(who)
        self.heard(who, kind)

    def creature(self, who, creature_id):
        """Une créature sauvage vaincue, une fois par personne qui a droit au butin. Posé sur `Hunt.beaten`."""
        row = self.w.rules.creatures.get(creature_id)
        need(row is not None, "Créature inconnue")
        if not R.too_easy(self.x, self.level(who), row["level"]):
            self.w.within(lambda: self._climb(who, self._paid(who, self.gains["creature"], creature_id, False)))

    def run(self, run):
        """Un donjon vient d'être vaincu : ce que cela prouve, pour chaque personne encore là. Posé sur `Expeditions.ended`."""
        self.w.within(self._run, run)

    def _run(self, run):
        alone = len(run.members) == 1 and not run.story
        proofs = ["recited"] if run.story else ["dungeon"] + ["alone"] * alone + ["unbroken"] * (run.defeats == 0)
        if self._raid(run.dungeon) and len(run.members) <= self.r["rules"]["raid_small_group"]:
            proofs.append("six")
        if not run.story and run.dungeon not in self.doors:
            self.w.assign(self.doors, run.dungeon, True)
            proofs.append("first")
        for who in sorted(run.present):
            for kind in proofs:
                self.fact(who, kind, run.dungeon)
            if alone:
                key, took = (self.tide(), who), self.w.now - run.at
                best = self.solo.get(key, {})
                self.w.assign(self.solo, key, {**best, run.dungeon: min(took, best.get(run.dungeon, took))})

    def turn(self):
        """À lancer une fois par jour. Grave les marées finies et oublie leurs temps."""
        self.w.within(self._turn)

    def _turn(self):
        for tide in {t for t, _ in self.solo if t < self.tide()}:
            self.w.assign(self.crowns, tide, self.winner(tide) or "")
        for key in [k for k in self.solo if k[0] in self.crowns]:
            self.w.assign(self.solo, key, None)

    # -- points et niveaux ------------------------------------------------------
    def level(self, who):
        return self.w.levels.get(who, 1)

    def points_of(self, who):
        """Au moins ce que demande le niveau tenu par le serveur."""
        return max(self.points.get(who, 0), min(self.top, R.needed(self.x, self.level(who))))

    def _raid(self, dungeon_id):
        return self.ref.dungeons[dungeon_id]["group_min"] > 1

    def _worth(self, who, kind, what, new):
        """Points que vaut ce fait maintenant : une première fois, une fois de plus, ou rien."""
        if kind == "quest":
            return self.gains["main" if self.quests[what]["mandatory"] else "side"]["points"] if new else 0
        if kind == "recited" and what in self.done(who, "dungeon"):
            return 0
        row = self.gains.get("raid" if kind == "dungeon" and self._raid(what) else kind)
        if row is None or kind == "dungeon" and not new and R.too_easy(self.x, self.level(who), self.ref.dungeons[what]["recommended_level"]):
            return 0
        return self._paid(who, row, what, new)

    def _paid(self, who, row, what, new):
        """Applique la limite du jour ou de la semaine, et la compte."""
        points = row["points"] if new else row.get("again", 0)
        limit = row.get("per_day") or row.get("per_week")
        if not limit or not points:
            return points
        period = int(self.w.now // (DAY if "per_day" in row else WEEK))
        at, used, ids = self.tally.get((who, row["id"]), (period, 0, frozenset()))
        used, ids = (used, ids) if at == period else (0, frozenset())
        if used >= limit or what in ids:
            return 0
        self.w.assign(self.tally, (who, row["id"]), (period, used + 1, ids | {what} if "once" in row else ids))
        return points

    def _climb(self, who, points, floor=0):
        """Ajoute des points, sans dépasser le dernier niveau. Rien ici ne sait redescendre."""
        have, before = self.points_of(who), self.level(who)
        total = min(self.top, max(have + points, floor))
        if total <= have:
            return
        opened = self._opened(who)
        self.w.assign(self.points, who, total)
        level = R.level_of(self.x, total)
        if level <= before:
            return
        self.w.assign(self.w.levels, who, level)
        new = [p for p in self.r["plates"] if before < p["level"] <= level]
        if new:
            self.w.assign(self.opened, who, opened + (self.w.now,) * len(new))
        if any("pattern" in p for p in new):
            self._draw(who)

    def _draw(self, who):
        """Les lignes de la neuvième plaque, tirées une fois. Deux personnes n'ont jamais les mêmes."""
        n, bits = 0, next(p["pattern"]["bits"] for p in self.r["plates"] if "pattern" in p)
        while (value := int(self.w.rng.at("whorl|%s|%d" % (who, n)).next() * 2 ** bits)) in self.drawn:
            n += 1
        self.w.assign(self.whorls, who, value)
        self.w.assign(self.drawn, value, who)

    # -- ce qui pousse, se noue et se coud --------------------------------------
    def _opened(self, who):
        """Heures d'ouverture des plaques, dans l'ordre. Un niveau posé sans passer par ici compte depuis l'ouverture du serveur."""
        known = self.opened.get(who, ())
        return known + (0.0,) * (sum(p["level"] <= self.level(who) for p in self.r["plates"]) - len(known))

    def plates(self, who):
        """Plaques entières, puis part de celle qui pousse, ou None."""
        return R.growth(self._opened(who), self.w.now, self.r["rules"]["grow_days"] * DAY)

    def tide(self):
        return int(self.w.now // (DAY * self.r["knots"]["tide_days"])) + 1

    def _finished(self, who):
        """Finir quelque chose : un jour de plus pour le nœud de la marée, et la pièce de la ville où l'on se trouve."""
        account, tide = self.account(who), self.tide()
        if tide not in self.knots.get(account, ()):
            at, days = self.days.get(account, (tide, frozenset()))
            days = (days if at == tide else frozenset()) | {int(self.w.now // DAY)}
            if len(days) < self.r["knots"]["days_needed"]:
                self.w.assign(self.days, account, (tide, days))
            else:
                self.w.assign(self.days, account, None)
                self.w.assign(self.knots, account, (*self.knots.get(account, ()), tide))
        here = self.patch_of.get(self.truces.entered.get(who, (self.start,))[0])
        for patch in (here, *(p["id"] for p in self.r["patches"]["records"] if p["source"]["kind"] != "city" and self.meets(who, p["source"]))):
            if patch and patch not in self.patches.get(who, ()):
                self.w.assign(self.patches, who, (*self.patches.get(who, ()), patch))

    def winner(self, tide):
        """Qui a fini sans aide le plus de donjons différents pendant cette marée. À égalité, le plus petit temps total."""
        if tide in self.crowns:
            return self.crowns[tide] or None
        rows = [(-len(best), sum(best.values()), who) for (t, who), best in self.solo.items() if t == tide and len(best) >= self.r["champion"]["dungeons_min"]]
        return min(rows)[2] if rows else None

    def holder(self):
        """Qui porte « Pleine mer » en ce moment : la marée d'avant l'a décidé."""
        return self.winner(self.tide() - 1)

    # -- ce qui est atteint -----------------------------------------------------
    def done(self, who, kind):
        """Ce que cette personne a fait dans ce genre : des identifiants, ou un nombre."""
        if kind == "feat":
            return frozenset(f["id"] for f in self.r["feats"] if self.meets(who, f["source"]))
        if kind == "plate":
            return self.plates(who)[0]
        if kind == "knot":
            return frozenset(map(str, self.knots.get(self.account(who), ())))
        if kind == "patch":
            return frozenset(self.patches.get(who, ()))
        if kind == "holder":
            return int(self.holder() == who)
        if kind == "champion":
            return frozenset(str(t) for t in {*self.crowns, *(t for t, _ in self.solo)} if t < self.tide() and self.winner(t) == who)
        return self.deeds.get((who, kind), frozenset())

    def have(self, who, source):
        return R.have(source, self.done(who, source["kind"]), self.r["rules"]["groups"])

    def meets(self, who, source):
        return self.have(who, source) >= source["count"]

    def rank(self, who):
        return R.reached(self.r["ranks"], "feats", len(self.done(who, "feat")))

    def age(self, who):
        return R.reached(self.r["ages"], "knots", len(self.knots.get(self.account(who), ())))

    def title(self, who):
        """Titre porté. « Pleine mer » passe à la personne suivante : qui l'a tenue garde le souvenir."""
        champion, chosen = self.r["champion"], self.title_on.get(who)
        if chosen == champion["title_id"] and self.holder() != who:
            chosen = champion["past_title_id"]
        return chosen

    def tier(self, who):
        """Plaque la plus haute que l'on montre, ou None avant la première."""
        plates = self.r["plates"][:len(self._opened(who))]
        return self.tier_on.get(who) or (plates[-1]["id"] if plates else None)

    # -- demandes du client -----------------------------------------------------
    def wear_tier(self, actor, plate_id):
        """Montre ses plaques jusqu'à celle-ci. Choisir la plus haute, c'est montrer aussi les suivantes, le jour venu."""
        mine = [p["id"] for p in self.r["plates"][:len(self._opened(actor))]]
        need(plate_id in mine, "Cette plaque n’a pas encore poussé")
        self.w.assign(self.tier_on, actor, None if plate_id == mine[-1] else plate_id)

    def wear_title(self, actor, title_id):
        need(title_id is None or title_id in self.titles and self.meets(actor, self.titles[title_id]["source"]), "Ce titre n’est pas à toi")
        self.w.assign(self.title_on, actor, title_id)

    def show(self, actor, field, on):
        """Cache ou montre un titre, une ancienneté, une guilde. Le niveau et le fil des exploits se voient toujours."""
        need(field in self.r["rules"]["may_hide"], "Cela se voit toujours")
        rest = self.hidden.get(actor, frozenset()) - {field}
        self.w.assign(self.hidden, actor, (rest if on else rest | {field}) or None)

    # -- ce que l'on montre -----------------------------------------------------
    def seen(self, who):
        """Ce que tout le monde voit de cette personne. Jamais son or, son lieu ni ce qu'il lui reste à faire."""
        hidden, guild = self.hidden.get(who, ()), self.guilds.guild_of(who)
        full, part = self.plates(who)
        tier, mine = self.tier(who), self.r["plates"][:len(self._opened(who))]
        shown = mine[:next((i + 1 for i, p in enumerate(mine) if p["id"] == tier), 0)]
        size = lambda i: 1 if i < full else part if i == full else 0
        knots = self.knots.get(self.account(who), ())
        return {
            "name": who[2:], "level": self.level(who), "rank": self.rank(who)["id"], "tier": tier,
            "stage": R.reached(self.r["stages"], "from_level", shown[-1]["level"] if shown else 1)["id"],
            "plates": {p["id"]: R.reached(self.r["rules"]["growth"], "from", size(i))["id"] for i, p in enumerate(shown) if i <= full},
            "notches": min(full, sum(p["titan_id"] is not None for p in self.r["plates"])), "whorl": self.whorls.get(who),
            "patches": self.patches.get(who, ()), "high_sea": self.holder() == who, **self.dressed(who),
            "title": None if "title" in hidden else self.title(who), "guild": None if "guild" in hidden or guild is None else guild.name,
            "age": None if "seniority" in hidden else self.age(who)["id"], "knots": 0 if "seniority" in hidden else len(knots), "first_tide": "seniority" not in hidden and 1 in knots}

    def page(self, who):
        """Où en est cette personne, pour ses écrans à elle : ce qui est atteint, et ce qui manque. Les phrases se lisent dans la table."""
        level, points, mine = self.level(who), self.points_of(who), self._opened(who)
        full, part = self.plates(who)
        ends, tier, worn = R.ripe(mine, self.r["rules"]["grow_days"] * DAY), self.tier(who), self.title(who)
        at, days = self.days.get(self.account(who), (self.tide(), ()))
        feats, knots = len(self.done(who, "feat")), len(self.done(who, "knot"))
        after = lambda rows, key, value: next(({"id": row["id"], "need": row[key]} for row in rows if row[key] > value), None)
        base, top = R.needed(self.x, level), level == self.x["rules"]["cap_level"]
        return {
            "level": level, "points": None if top else {"have": points - base, "need": R.needed(self.x, level + 1) - base},
            "tiers": [{"id": p["id"], "level": p["level"], "reached": i < len(mine), "worn": p["id"] == tier, "share": 1 if i < full else part if i == full and i < len(mine) else 0, "ends_at": ends[i] if full <= i < len(mine) else None}
                      for i, p in enumerate(self.r["plates"])],
            "feats": [{"id": f["id"], "have": self.have(who, f["source"]), "need": f["source"]["count"], "reached": self.meets(who, f["source"])} for f in self.r["feats"]],
            "rank": {"id": self.rank(who)["id"], "have": feats, "next": after(self.r["ranks"], "feats", feats)},
            "age": {"id": self.age(who)["id"], "have": knots, "next": after(self.r["ages"], "knots", knots), "tied": self.tide() in self.knots.get(self.account(who), ()),
                    "days": len(days) if at == self.tide() else 0, "days_needed": self.r["knots"]["days_needed"], "ends_at": self.tide() * self.r["knots"]["tide_days"] * DAY},
            "titles": [{"id": t["id"], "have": self.have(who, t["source"]), "need": t["source"]["count"], "owned": self.meets(who, t["source"]), "worn": t["id"] == worn} for t in self.r["titles"]],
            "hidden": sorted(self.hidden.get(who, ()))}

    def moments(self, who):
        """Petites scènes à jouer au prochain endroit calme, puis ce qu'il faut rendre à `witness`. Rien ne se perd, rien ne se joue deux fois."""
        full = self.plates(who)[0]
        now = (full, self.r["ranks"].index(self.rank(who)), len(self.knots.get(self.account(who), ())))
        plates, rank, knots = self.played.get(who, (0, 0, 0))
        out = ["moment_plate"] * (plates < min(full, len(self.r["plates"]) - 1)) + ["moment_own"] * (plates < full == len(self.r["plates"])) + ["moment_thread"] * (rank < now[1]) + ["moment_knot"] * (knots < now[2])
        return out, now

    def witness(self, who, now):
        """Le serveur a joué ces scènes."""
        self.w.note(self.played, who, now)
