"""La ville entière : compteurs que les quêtes font monter, bulletins et votes clos.

Un serveur de zone voit une personne finir une quête ; aucun ne voit toute la ville. Les règles viennent de
docs/narration/ETAT_DU_MONDE.md : une contribution par personnage et par quête, validée avec la récompense, un bulletin
qui se remplace jusqu'à la clôture, une issue qui ne se réécrit jamais.
"""
import json

from tools.estate.world import DATA, need
from tools.story.engine import resolve_choice


class Town:
    def __init__(self, world, expeditions, folder=DATA):
        def rows(name):
            return json.loads((folder / name).read_text("utf-8"))["records"]
        self.w, self.x = world, expeditions
        self.quests = {q["id"]: q for q in world.rules.raw["quests"]["records"]}
        self.scripts = {r["id"]: r for path in sorted((folder / "quest_scripts").glob("*.json")) for r in rows("quest_scripts/" + path.name)}
        self.choices = {c["id"]: c for c in rows("server_choices.json")}
        self.bounds = {c["id"]: (c["min"], c["max"]) for c in rows("world_state.json")}
        self.counters = {c["id"]: c["default"] for c in rows("world_state.json")}
        self.ballots = {c: {} for c in self.choices}        # choix -> personnage -> option, vide pour une abstention
        self.efforts = {c: {} for c in self.choices}        # choix -> personnage -> préparation

    def _ends(self, choice):
        """Heure de clôture : la fin de l'événement qui porte ce choix."""
        return self.w.rules.events[choice["event_id"]]["end_day"] * 24

    def _open(self, choice_id):
        c = self.choices.get(choice_id)
        need(c is not None, "Choix inconnu")
        start = (self.w.rules.events[c["event_id"]]["start_day"] - 1) * 24
        need(choice_id not in self.x.outcomes and start <= self.w.now < self._ends(c), "Ce vote n’est pas ouvert")
        return c

    # -- quêtes ------------------------------------------------------------------
    def finish(self, who, quest_id, variant, picks):
        """Paie une quête finie et ajoute sa part aux compteurs. Le montant se lit ici, jamais dans le message de la zone.

        `variant` : rang de la variante de récompense retenue, -1 s'il n'y en a pas. `picks` : options choisies en route."""
        q, script = self.quests.get(quest_id), self.scripts.get(quest_id, {})
        need(q is not None, "Quête inconnue")
        variants = script.get("reward_variants") or []
        need(-1 <= variant < len(variants) and (variant < 0) == (not variants), "Variante de récompense inconnue")
        items = [*q["reward_items"], *(variants[variant]["items"] if variants else ())]
        self.w.pay(None, who, q["reward_gold"], "quest")
        for item_id in items:
            self.w.move(None, who, item_id, 1, "quest")
        self._count(script.get("world") or {})
        options = {o["id"]: (s["id"], o.get("world") or {}) for s in script.get("steps", ()) for o in s.get("options") or ()}
        need(all(p in options for p in picks) and len({options[p][0] for p in picks}) == len(picks), "Une option connue par étape, pas plus")
        for pick in picks:
            self._count(options[pick][1])
        return {"gold": q["reward_gold"], "items": items}

    def _count(self, deltas):
        for key, delta in deltas.items():
            low, high = self.bounds[key]
            self.w.assign(self.counters, key, min(high, max(low, self.counters[key] + delta)))

    # -- votes -----------------------------------------------------------------------
    def vote(self, who, choice_id, option):
        """`option` est celle de la quête (« vote_hold ») : elle dit aussi l'abstention."""
        c = self._open(choice_id)
        ballot = c["ballot"]["options"]
        need(option in ballot, "Option inconnue")
        self.w.assign(self.ballots[choice_id], who, ballot[option] or "")

    def prepare(self, who, choice_id):
        """Une tâche faite avant le vote. Au-delà du plafond, elle ne compte plus."""
        c, done = self._open(choice_id), self.efforts[choice_id]
        self.w.assign(done, who, min(c["contribution_cap"], done.get(who, 0) + 1))

    def close(self):
        """Tranche les votes terminés. Rend ceux qui viennent de l'être."""
        done = []
        for cid, c in self.choices.items():
            if cid not in self.x.outcomes and self.w.now >= self._ends(c):
                people = sorted({*self.ballots[cid], *self.efforts[cid]})
                result = resolve_choice(c, [(p, self.ballots[cid].get(p) or None, self.efforts[cid].get(p, 0)) for p in people])
                self.w.apply(self.x.decide, cid, result["outcome"])
                done.append((cid, result["outcome"]))
        return done

    def public(self):
        """Ce que les serveurs de zone et les écrans peuvent savoir."""
        return {"week": min(52, int(self.w.now // 168) + 1), "outcomes": dict(self.x.outcomes), "counters": dict(self.counters)}
