"""Villes portées par les titans : où l'on est, qui se croise, ce que coûte un coursier.

La carte (autre système) fait marcher les titans et annonce leurs croisements.
Ici, seulement le commerce et le logement : une ville avance avec son titan,
ses maisons avec elle, et aucune absence ne fait perdre quoi que ce soit.
"""
from .world import need


class Cities:
    def __init__(self, world, truces):
        self.w, self.truces = world, truces
        self.r = {c["id"]: c for c in world.rules.estate["cities"]}
        self.home = world.rules.estate["cities"][0]["id"]
        self.of_zone = {z: c["id"] for c in self.r.values() for z in c["zone_ids"]}
        self.busy = lambda who: False              # posé par Game : est dans un donjon
        self.met = {}                              # deux villes, triées -> heure de fin du croisement

    def of(self, who):
        """Ville où se trouve cette personne, ou None. Qui n'a encore bougé nulle part est au point de départ."""
        at = self.truces.entered.get(who)
        return self.home if at is None else self.of_zone.get(at[0])

    def outside(self, who):
        need(not self.busy(who), "Impossible depuis un donjon")

    def here(self, who):
        """Ville où cette personne peut faire ses affaires. Un donjon dont la porte est en ville n'en fait pas partie."""
        self.outside(who)
        city = self.of(who)
        need(city is not None, "Il faut être dans une ville")
        return city

    def meet(self, a, b, until):
        """Fait du serveur : deux titans se croisent jusqu'à cette heure. Leurs marchés se touchent."""
        need(a in self.r and b in self.r and a != b and type(until) in (int, float) and until >= self.w.now, "Croisement invalide")
        self.w.assign(self.met, tuple(sorted((a, b))), until)

    def touching(self, a, b):
        return a == b or self.met.get(tuple(sorted((a, b))), float("-inf")) > self.w.now

    def courier(self, who, row):
        """Prix du transport d'une vente jusqu'à cette personne. Rien si l'on est sur place."""
        fee = self.w.rules.economy["courier"]
        return 0 if self.touching(self.here(who), row["city"]) else fee["animal_gold" if "animal" in row else "item_gold"]
