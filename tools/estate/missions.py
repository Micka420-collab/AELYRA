"""Missions du tableau : le serveur constate qu'une équipe a fini, puis paie chacun.

Le texte, le tirage du tableau et les montants vivent dans `missions.json` (tools/story).
Ici, seulement l'or, les objets et la limite de missions payées par semaine.
"""
from .world import need


class Missions:
    def __init__(self, world, hunt):
        self.w, self.hunt = world, hunt
        self.r, self.rows = world.rules.raw["missions"]["rules"], {m["id"]: m for m in world.rules.raw["missions"]["records"]}
        self.paid = {}                             # personnage -> (semaine, missions déjà payées)

    def paid_this_week(self, who):
        week, done = self.paid.get(who, (None, ()))
        return done if week == int(self.w.now // 168) else ()

    def finish(self, who, mission_id, size):
        """Paie une personne de l'équipe. Le tableau, le niveau et l'imprévu ont déjà été vérifiés par l'histoire. Refaire la même mission dans la semaine, ou une de trop, ne paie plus."""
        m, done = self.rows.get(mission_id), self.paid_this_week(who)
        need(m is not None and type(size) is int and size >= m.get("party", 1), "Mission inconnue ou équipe trop petite")
        self.hunt.served(who)
        self.w.fact(who, "mission", mission_id)
        if mission_id in done or len(done) >= self.r["paid_per_week"]:
            return 0
        self.w.assign(self.paid, who, (int(self.w.now // 168), (*done, mission_id)))
        gold = self.r["gold"][str(m.get("party", 1))]      # la taille demandée par la mission, jamais celle qu'on amène
        self.w.pay(None, who, gold, "mission")
        for item_id in m["reward_items"]:
            self.w.move(None, who, item_id, 1, "mission")
        return gold
