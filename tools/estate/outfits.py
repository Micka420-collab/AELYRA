"""Tenues gagnées en jeu : l'armoire, l'essayage, la chute et la couture.

Une tenue ne change aucune statistique, ne s'achète pas et ne s'échange pas. Celle que
l'on porte peut rester sur place quand on tombe. Le droit de la porter, lui, ne se perd
jamais : Faufiline a gardé le patron, et la recoud.
"""
from ..story.engine import State, World as Tale, matches
from .world import need

DAY = 24
FALLEN, LOST = "fallen", "lost"


class Outfits:
    def __init__(self, world, truces, cities, evolution):
        self.w, self.truces, self.cities, self.evolution = world, truces, cities, evolution
        raw = world.rules.raw["outfits"]
        self.r, self.rows = raw["rules"], {row["id"]: row for row in raw["records"]}
        self.story = lambda who: (State("Voyageur"), Tale())      # posé par le serveur d'histoire : ce que ses choix ont laissé
        self.owned = {}                            # (personnage, tenue) -> heure où elle a été gagnée
        self.trouble = {}                          # (personnage, tenue) -> à terre, perdue, ou l'heure où elle sera recousue
        self.on = {}                               # personnage -> (tenue, allure)
        self.fresh = {}                            # personnage -> tenues gagnées, pas encore regardées
        self.mended = {}                           # (personnage, tenue) -> fois où elle a été recousue

    # -- gagner -----------------------------------------------------------------
    def closed(self, outfit):
        """Vrai quand la première année est passée pour une tenue qui n'existe qu'elle."""
        return bool(self.rows[outfit].get("first_year_only")) and self.w.now >= self.r["year_days"] * DAY

    def heard(self, who, kind):
        """Un fait vient d'être compté : donne les tenues qu'il complète. Posé sur `Evolution.heard`."""
        for outfit, row in self.rows.items():
            if row["source"]["kind"] == kind and (who, outfit) not in self.owned and not self.closed(outfit) and self.evolution.meets(who, row["source"]):
                self._give(who, outfit)

    def _give(self, who, outfit):
        self.w.assign(self.owned, (who, outfit), self.w.now)
        self.w.assign(self.fresh, who, self.fresh.get(who, frozenset()) | {outfit})

    # -- porter -----------------------------------------------------------------
    def state(self, who, outfit):
        """None si elle est entière, sinon ce qui empêche de la porter : à terre, perdue, ou l'heure de sa dernière couture."""
        trouble = self.trouble.get((who, outfit))
        return None if type(trouble) is float and self.w.now >= trouble else trouble

    def _mine(self, who, outfit):
        need(outfit in self.rows, "Tenue inconnue")
        need((who, outfit) in self.owned, "Cette tenue n’est pas encore à toi")

    def _calm(self, who):
        need(self.truces.calm(who, self.r["calm_s"]), "Impossible en combat")

    def wear(self, actor, outfit, look):
        self._mine(actor, outfit)
        state = self.state(actor, outfit)
        need(state != FALLEN, "Elle t’attend dans ton baluchon, là-bas")
        need(state != LOST, "Elle est perdue. Faufiline peut la recoudre")
        need(state is None, "Faufiline n’a pas fini de la recoudre")
        row = next((x for x in self.rows[outfit]["looks"] if x["id"] == look), None)
        need(row is not None, "Allure inconnue")
        need(matches(row.get("when"), *self.story(actor)), row.get("hint") or "Cette allure suit un autre choix que le tien")
        self._calm(actor)
        self.w.assign(self.on, actor, (outfit, look))
        self._look_at(actor, outfit)

    def remove(self, actor):
        need(actor in self.on, "Tu ne portes aucune tenue")
        self._calm(actor)                          # sinon on la rangerait juste avant de tomber
        self.w.assign(self.on, actor, None)

    def open(self, actor, outfit):
        """Regarder une tenue dans son armoire : elle n'est plus nouvelle."""
        self._mine(actor, outfit)
        self._look_at(actor, outfit)

    def _look_at(self, who, outfit):
        self.w.assign(self.fresh, who, self.fresh.get(who, frozenset()) - {outfit} or None)

    # -- coudre -----------------------------------------------------------------
    def _away(self, who, city):
        return None if self.cities.of(who) == city and not self.cities.busy(who) else "Faufiline coud au port d’Oréa"

    def cannot_sew(self, who, outfit):
        """Ce qui manque pour la faire coudre, ou None. Les matières et l'or se vérifient en payant."""
        source = self.rows.get(outfit, {}).get("source", {})
        if source.get("kind") != "sewn":
            return "Cette tenue ne se commande pas : elle se gagne"
        if (who, outfit) in self.owned:
            return "Elle est déjà dans ton armoire"
        if source["quest"] not in self.evolution.done(who, "quest"):
            return "Termine d’abord « %s »" % self.evolution.quests[source["quest"]]["title"]
        return self._away(who, source["city"])

    def sew(self, actor, outfit, gold):
        """Fait coudre une tenue contre ses matières et de l'or. La demande répète le prix que la personne a lu."""
        why = self.cannot_sew(actor, outfit)
        need(why is None, why)
        source = self.rows[outfit]["source"]
        need(gold == source["gold"], "Ce n’est plus le prix")
        for row in source["items"]:
            self.w.move(actor, None, row["item_id"], row["qty"], "outfit")
        self.w.pay(actor, None, gold, "outfit")
        self._give(actor, outfit)

    def cannot_mend(self, who, outfit):
        if self.trouble.get((who, outfit)) != LOST:
            return "Il n’y a rien à recoudre"
        return self._away(who, self.r["mend"]["city"])

    def mend(self, actor, outfit, gold):
        """Fait recoudre une tenue perdue. Elle revient quelques jours plus tard, avec un point de travers."""
        why = self.cannot_mend(actor, outfit)
        need(why is None, why)
        rarity = self.rows[outfit]["rarity"]
        need(gold == self.r["mend"]["gold"][rarity], "Ce n’est plus le prix")
        self.w.pay(actor, None, gold, "outfit")
        self.w.assign(self.trouble, (actor, outfit), float(self.w.now + self.r["mend"]["days"][rarity] * DAY))
        self.w.assign(self.mended, (actor, outfit), self.mended.get((actor, outfit), 0) + 1)

    # -- tomber : appelé par le système de mort, dans son opération -------------
    def worn(self, who):
        """Tenue gagnée que l'on porte, ou None."""
        return self.on.get(who, (None,))[0]

    def fall(self, who):
        """La tenue portée reste sur place, dans le baluchon. Rend son identifiant, ou None."""
        outfit = self.worn(who)
        if outfit is not None:
            self.w.note(self.trouble, (who, outfit), FALLEN)
            self.w.note(self.on, who, None)
        return outfit

    def recover(self, who, outfit):
        """La personne a dénoué elle-même son baluchon : la tenue revient entière dans l'armoire, sans être remise d'office."""
        return self._pick_up(who, outfit, None)

    def lose(self, who, outfit):
        """Le temps a passé, ou quelqu'un d'autre a pris le baluchon. Personne ne gagne la tenue d'un autre : elle est à recoudre."""
        lost = self._pick_up(who, outfit, LOST)
        if lost:
            self.w.within(self.evolution.fact, who, "outfit_lost", outfit)
        return lost

    def _pick_up(self, who, outfit, then):
        if self.trouble.get((who, outfit)) != FALLEN:
            return False                           # un baluchon rendu deux fois ne change rien
        self.w.note(self.trouble, (who, outfit), then)
        return True

    # -- montrer ----------------------------------------------------------------
    def seen(self, who):
        """Ce que les autres voient de la tenue portée. Posé sur `Evolution.dressed`."""
        outfit, look = self.on.get(who, (None, None))
        if outfit is None:
            return {"outfit": None, "look": None, "year": None, "stitches": 0}
        return {"outfit": outfit, "look": look, "year": self.year(who, outfit), "stitches": self.stitches(who, outfit)}

    def year(self, who, outfit):
        return 1 + int(self.owned[(who, outfit)] // (self.r["year_days"] * DAY))

    def stitches(self, who, outfit):
        return min(self.mended.get((who, outfit), 0), self.r["mark"]["max"])

    def page(self, who):
        """L'armoire de cette personne, pour son écran à elle. Les textes et les formes se lisent dans la table."""
        tale, year, week = self.story(who), self.r["year_days"] * DAY, int(self.w.now // (7 * DAY)) + 1
        out = []
        for outfit, row in self.rows.items():
            source, mine, state = row["source"], (who, outfit) in self.owned, self.state(who, outfit)
            sewn = source["kind"] == "sewn"
            out.append({
                "id": outfit, "known": mine or week >= row["opens_week"], "owned": mine, "worn": self.on.get(who, (None, None))[1] if self.worn(who) == outfit else None, "fresh": outfit in self.fresh.get(who, ()),
                "have": int(mine) if sewn else source["count"] if mine else self.evolution.have(who, source), "need": 1 if sewn else source["count"],
                "ends_at": year if row.get("first_year_only") and not mine else None, "closed": not mine and self.closed(outfit),
                "state": "sewing" if type(state) is float else state, "until": state if type(state) is float else None,
                "year": self.year(who, outfit) if mine else None, "stitches": self.stitches(who, outfit),
                "sew": {"gold": source["gold"], "items": source["items"], "refusal": self.cannot_sew(who, outfit)} if sewn and not mine else None,
                "mend": {"gold": self.r["mend"]["gold"][row["rarity"]], "days": self.r["mend"]["days"][row["rarity"]], "refusal": self.cannot_mend(who, outfit)} if state == LOST else None,
                "looks": {x["id"]: matches(x.get("when"), *tale) for x in row["looks"]}})
        return out
