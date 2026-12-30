"""La caisse de la revente, du côté du jeu : l'or d'un acheteur y attend, puis va au vendeur ou revient.

Elle ne passe que par `World.pay` : aucun or n'est créé, et une part est détruite. Chaque achat porte une référence qui ne sert
qu'une fois. La boutique peut donc redemander après une panne : la réponse est la même, et rien ne se paie deux fois.
"""
from .words import gold as written


class Till:
    def __init__(self, bank):
        self.bank, self.w = bank, bank.w
        self.slips = {}                    # référence -> (état, personnage qui paie, or)

    @staticmethod
    def holder(ref):
        return "r:" + ref

    def purse(self, who):
        """Or de ce personnage au Comptoir des Marées. Celui qu'il porte sur lui ne paie pas à distance."""
        return self.w.gold.get(self.bank.account(who), 0)

    def bar(self, who, amount=0):
        """Ce qui empêche ce personnage de vendre, ou de payer cette somme. Les règles sont celles d'un envoi de la banque."""
        least = self.bank.r["transfer"]["min_level"]
        if self.w.levels.get(who, 1) < least:
            return "La revente s’ouvre au niveau %d, comme les envois" % least
        if self.w.now < self.bank.guarded.get(who, 0):
            return "Ton compte au Comptoir est verrouillé"
        if self.purse(who) < amount:
            return "Il te manque %s au Comptoir" % written(amount - self.purse(who))
        if self.bank.left(who) < amount:
            return "Cet achat passe ta limite d’envoi : il te reste %s aujourd’hui" % written(self.bank.left(who))
        return None

    def _once(self, ref, begins, act):
        """Fait ce geste si la référence en est là, et le note dans la même transaction."""
        def step():
            slip = self.slips.get(ref)
            if (slip[0] if slip else None) == begins:
                self.w.assign(self.slips, ref, act(slip))
            return self.slips[ref][0]
        return self.w.apply(step)

    def take(self, ref, who, amount):
        """Met l'or de côté, ou refuse. Le refus est noté aussi : redemandé plus tard, il reste un refus."""
        def act(_):
            if self.bar(who, amount):
                return "refused", who, 0
            self.w.pay(self.bank.account(who), self.holder(ref), amount, "resale_in")
            self.bank._count(who, amount)
            return "taken", who, amount
        return self._once(ref, None, act) != "refused"

    def pay(self, ref, who, net):
        """Verse au vendeur ce qui lui revient. Le reste, ce sont les frais : ils sont détruits."""
        def act(slip):
            self.w.pay(self.holder(ref), self.bank.account(who), net, "resale_sale")
            self.w.pay(self.holder(ref), None, slip[2] - net, "resale_fee")
            self.bank.sold(slip[1], who, slip[2])
            return "paid", slip[1], 0
        return self._once(ref, "taken", act) == "paid"

    def back(self, ref):
        """Rend tout à l'acheteur. La part de sa limite d'envoi déjà comptée ne revient pas, comme pour un envoi annulé."""
        def act(slip):
            self.w.pay(self.holder(ref), self.bank.account(slip[1]), slip[2], "resale_back")
            return "back", slip[1], 0
        return self._once(ref, "taken", act) == "back"

    def escrow(self):
        """Or qui attend, par référence, tel que le grand livre du jeu le compte."""
        return {holder[2:]: amount for holder, amount in self.w.gold.items() if holder.startswith("r:") and amount}

    def audit(self):
        return ["%s : or en attente différent de ce qui a été noté" % ref for ref in {**self.slips, **self.escrow()}
                if self.escrow().get(ref, 0) != self.slips.get(ref, (None, None, 0))[2]]
