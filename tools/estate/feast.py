"""La barque de la seconde fête : de quoi dépenser son or en fin d'année, sans rien acheter d'utile.

Chacun grée une barque, pièce après pièce, puis pose des lanternes sur l'eau.
Rien ici ne change un combat, un prix ou une chance : seulement ce que l'on voit
au port le soir de la fête.
"""
from .world import need, whole


class Feast:
    def __init__(self, world):
        self.w, self.r = world, world.rules.economy["feast"]
        self.steps = [p["id"] for p in self.r["parts"]]
        self.boats = {}                            # personnage -> nombre de pièces posées, dans l'ordre
        self.lanterns = {}                         # personnage -> (semaine, posées cette semaine, posées en tout)

    def _open(self):
        need(self.w.now >= self.r["opens_day"] * 24, "Le chantier des barques n’est pas encore ouvert")

    def next_part(self, who):
        done = self.boats.get(who, 0)
        return self.r["parts"][done] if done < len(self.steps) else None

    def fit(self, actor, part_id):
        """Pose la pièce suivante. Nommer la pièce évite de payer deux fois en cliquant trop vite."""
        self._open()
        part = self.next_part(actor)
        need(part is not None, "Ta barque est prête")
        need(part["id"] == part_id, "Cette pièce se pose à un autre moment")
        self.w.pay(actor, None, part["price_gold"], "boat")
        self.w.assign(self.boats, actor, self.boats.get(actor, 0) + 1)
        if self.next_part(actor) is None:
            self.w.fact(actor, "boat", "boat")
        return part["id"]

    def left(self, who):
        """Lanternes que cette personne peut encore poser cette semaine."""
        week, used, _ = self.lanterns.get(who, (None, 0, 0))
        return self.r["lanterns_per_week"] - (used if week == int(self.w.now // 168) else 0)

    def light(self, actor, qty):
        self._open()
        need(self.boats.get(actor, 0) > 0, "Il te faut d’abord une coque")
        need(whole(qty) <= self.left(actor), "Laisse de la place sur l’eau : reviens la semaine prochaine")
        self.w.pay(actor, None, qty * self.r["lantern_gold"], "lantern")
        _, _, total = self.lanterns.get(actor, (0, 0, 0))
        self.w.assign(self.lanterns, actor, (int(self.w.now // 168), self.r["lanterns_per_week"] - self.left(actor) + qty, total + qty))
        return total + qty

    def harbour(self):
        """Ce que tout le monde voit au port : aucune somme, aucun classement."""
        return {"boats": {who: self.steps[:n] for who, n in sorted(self.boats.items())}, "lanterns": sum(row[2] for row in self.lanterns.values())}
