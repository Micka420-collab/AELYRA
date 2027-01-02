"""Premières victoires : la stèle devant chaque donjon, et ce qu'elle promet.

La première équipe d'un serveur à finir un donjon y grave ses noms pour toujours.
Rien ici ne vient d'un client : c'est `Expeditions.settle` qui constate la fin.

La gravure sèche trois jours. Les noms paraissent tout de suite, « à confirmer » ;
le butin unique n'est remis qu'ensuite. Un message arrivé en retard, ou une
victoire annulée par une personne chargée du serveur, se corrige donc avant que
rien ne soit donné, et l'équipe suivante hérite de la place.
"""
from .world import need

RARITY_ORDER = ("common", "uncommon", "rare", "epic", "legendary", "mythic")


class Firsts:
    def __init__(self, world, ref):
        self.w, self.ref = world, ref
        self.r = ref.raw["dungeons"]["first_rules"]
        self.teams = {}                            # donjon -> équipes arrivées pendant le séchage, la plus rapide d'abord
        self.alone = {}                            # donjon -> (heure, personnage) : première personne à l'avoir fini seule
        self.stones = {}                           # donjon -> gravure définitive
        self.after = {}                            # donjon -> nombre d'équipes venues ensuite
        self.won = {}                              # compte -> butins uniques déjà reçus
        self.news = ()                             # faits à annoncer à tout le serveur, le plus récent en dernier
        self.struck_out = ()                       # victoires annulées : (heure, donjon, expédition, raison)
        self.account = lambda who: who             # posé par Game : personnage -> compte
        self.guild_of = lambda who: None           # posé par Game

    # -- faits du serveur -------------------------------------------------------
    def record(self, run, at, classes):
        """Une expédition ordinaire vient de finir. `at` : heure du dernier coup. `classes` : personnage -> classe."""
        d = run.dungeon
        self.w.assign(self.after, d, self.after.get(d, 0) + 1)
        if d in self.stones:
            return
        old = self.teams.get(d, ())
        guilds = {self.guild_of(p) for p in run.present}
        row = {"at": at, "run": run.id, "names": tuple(sorted(run.present)), "minutes": round((at - run.at) * 60, 1),
               "guild": guilds.pop() if len(guilds) == 1 else None, "heirs": self._heirs(run, classes)}
        rows = tuple(sorted((*old, row), key=lambda x: (x["at"], int(x["run"][1:]))))[:self.r["keep"]]
        self.w.assign(self.teams, d, rows)
        if len(run.members) == 1 and (d not in self.alone or at < self.alone[d][0]):
            self.w.assign(self.alone, d, (at, *run.members))
        if row in self.leaders(d):
            self._tell("dungeon.first", d, row)

    def _heirs(self, run, classes):
        """Qui, dans cette équipe, peut recevoir le butin unique : une personne une seule fois, et de taille à se battre ici."""
        least = self.ref.dungeons[run.dungeon]["recommended_level"] - self.r["level_margin"]
        seen, out = set(), []
        for p in sorted(run.present):
            if self.w.levels.get(p, 1) >= least and self.account(p) not in seen:
                seen.add(self.account(p))
                out.append((p, classes[p]))
        return tuple(out)

    def leaders(self, d):
        """Équipes premières : la plus rapide, et celles qui l'ont suivie de si près que l'ordre ne veut rien dire."""
        rows = self.teams.get(d, ())
        return tuple(x for x in rows if x["at"] <= rows[0]["at"] + self.r["tie_s"] / 3600 + 1e-9)

    def dry(self):
        """À lancer chaque heure. Rend définitives les gravures assez vieilles, puis remet ce qu'elles promettent."""
        done = []
        for d in sorted(self.teams):
            if self.w.now >= self.teams[d][0]["at"] + self.r["dry_h"]:
                self.w.within(self._engrave, d)
                done.append(d)
        return done

    def _engrave(self, d):
        teams = self.leaders(d)
        solo = self.alone.get(d)
        self.w.assign(self.stones, d, {"teams": tuple({k: x[k] for k in ("at", "names", "minutes", "guild")} for x in teams), "alone": solo})
        for team in teams:
            for who in team["names"]:
                self.w.fact(who, "first", d)       # le titre dit la même chose que la pierre : rien après une victoire annulée, et les deux équipes arrivées ensemble
            for who, class_id in team["heirs"]:
                account = self.account(who)
                if self.won.get(account, 0) >= self.r["per_account"]:
                    continue
                self.w.assign(self.won, account, self.won.get(account, 0) + 1)
                for item_id in self.prize(d, who, class_id):
                    self.w.move(None, who, item_id, 1, "first")
            self._tell("dungeon.engraved", d, team)
        self.w.assign(self.teams, d, None)

    def prize(self, d, who, class_id):
        """La relique du donjon, et une pièce que son boss peut déjà donner : la chance est offerte, jamais une force que les autres n'auraient pas."""
        row = self.ref.dungeons[d]
        boss = self.ref.encounters(d)[-1]["spawn"][0]["creature_id"]
        found = {}
        for table in self.ref.loot_tables.values():
            if table["creature_id"] == boss:
                for roll in table["rolls"]:
                    for e in roll["entries"]:
                        gear = self.ref.equipment.get(e["item_id"])
                        if gear is None or gear["class_id"] in (None, class_id):
                            found.setdefault(self.ref.items[e["item_id"]]["rarity"], set()).add(e["item_id"])
        best = sorted(found[max(found, key=RARITY_ORDER.index)])
        pick = best[int(self.w.rng.at("first|%s|%s" % (d, who)).next() * len(best))]
        return row["first"]["item_id"], pick

    def annul(self, dungeon_id, run_id, reason):
        """Décision d'une personne chargée du serveur, avant la fin du séchage seulement : après, une gravure ne bouge plus."""
        rows = self.teams.get(dungeon_id, ())
        need(any(x["run"] == run_id for x in rows), "Cette victoire n’est plus en attente")
        need(type(reason) is str and 0 < len(reason) <= 200, "Il faut une raison")
        gone = next(x for x in rows if x["run"] == run_id)
        before = self.leaders(dungeon_id)
        self.w.assign(self.teams, dungeon_id, tuple(x for x in rows if x is not gone) or None)
        if self.alone.get(dungeon_id, (0, None))[1] in gone["names"] and len(gone["names"]) == 1:
            alone = [(x["at"], *x["names"]) for x in rows if x is not gone and len(x["names"]) == 1]
            self.w.assign(self.alone, dungeon_id, min(alone, default=None))
        self.w.put(self, "struck_out", (*self.struck_out, (self.w.now, dungeon_id, run_id, reason)))
        for x in self.leaders(dungeon_id):
            if x not in before:
                self._tell("dungeon.first", dungeon_id, x)

    def _tell(self, fact, d, row):
        self.w.put(self, "news", (*self.news, {"fact": fact, "dungeon": d, "names": row["names"], "guild": row["guild"], "at": self.w.now})[-self.r["news"]:])

    # -- lecture ----------------------------------------------------------------
    def stone(self, d):
        """Ce que lit toute personne qui passe devant le donjon."""
        final = self.stones.get(d)
        teams = final["teams"] if final else tuple({k: x[k] for k in ("at", "names", "minutes", "guild")} for x in self.leaders(d))
        alone = final["alone"] if final else self.alone.get(d)
        dry_at = None if final or not teams else self.teams[d][0]["at"] + self.r["dry_h"]
        return {"dungeon": d, "teams": teams, "alone": alone, "sure": final is not None, "sure_at": dry_at, "after": max(0, self.after.get(d, 0) - len(teams))}

    def honors(self, who):
        """Donjons dont cette personne porte la première empreinte, gravée pour de bon."""
        return sorted(d for d, s in self.stones.items() if any(who in t["names"] for t in s["teams"]))
