"""Grands Travaux : la ville change chaque mois grâce aux dons, sans rien vendre."""
from .world import need, whole


class Works:
    def __init__(self, world):
        self.w, self.r = world, world.rules.economy["works"]
        self.projects = {p["id"]: p for p in self.r["projects"]}
        self.goal, self.raised, self.gifts = {}, {}, {}      # gifts : par personnage, pour graver les noms
        self.given = {}                            # (chantier, compte) -> or : la part la plus grande se compte par personne
        self.account = lambda who: who             # posé par Game

    def current(self):
        """Chantier du mois ; les mois comptent trente jours, le dernier va jusqu'à la fin de l'année."""
        month = min(12, int(self.w.now // 720) + 1)
        return next(p for p in self.r["projects"] if p["month"] == month) if self.w.now < 365 * 24 else None

    def open(self, active):
        """Le serveur fixe l'objectif une fois, d'après les personnes actives."""
        p = self.current()
        need(p is not None and p["id"] not in self.goal and type(active) is int and active >= 0, "Chantier déjà ouvert")
        self.w.assign(self.goal, p["id"], int(self.r["goal_per_active_gold"] * p.get("goal_mult", 1) * max(self.r["active_min"], active)))
        return p["id"]

    def share(self, work_id):
        """Don le plus grand permis à une personne. Plus haut sur un petit serveur, où il y a moins de mains."""
        goal = self.goal[work_id]
        small = goal <= self.r["goal_per_active_gold"] * self.projects[work_id].get("goal_mult", 1) * self.r["small_below_active"]
        return int(goal * self.r["small_max_share" if small else "max_share"])

    def give(self, actor, work_id, gold):
        """Donne au chantier du mois. Une personne seule ne peut pas acheter la ville."""
        p = self.current()
        need(p is not None and p["id"] == work_id and work_id in self.goal, "Ce chantier n’est pas ouvert")
        done, goal, mine = self.raised.get(work_id, 0), self.goal[work_id], self.given.get((work_id, self.account(actor)), 0)
        need(done < goal, "Ce chantier est terminé")
        gold = min(whole(gold), goal - done)               # on ne prend jamais plus que nécessaire
        need(mine + gold <= self.share(work_id), "Laisse aussi les autres y contribuer")
        self.w.pay(actor, None, gold, "works")
        self.w.assign(self.raised, work_id, done + gold)
        self.w.assign(self.given, (work_id, self.account(actor)), mine + gold)
        self.w.assign(self.gifts, (work_id, actor), self.gifts.get((work_id, actor), 0) + gold)
        if self.gifts[(work_id, actor)] >= self.r["name_from_gold"]:
            self.w.fact(actor, "work", work_id)
        return gold

    def finished(self, work_id):
        return work_id in self.goal and self.raised.get(work_id, 0) >= self.goal[work_id]

    def wall(self, work_id):
        """Noms gravés, par ordre alphabétique : aucun montant, aucun classement."""
        return sorted(who for (w, who), gold in self.gifts.items() if w == work_id and gold >= self.r["name_from_gold"])
