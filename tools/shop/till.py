"""La caisse de la revente, du côté du jeu : l'or d'un acheteur y attend, puis va au vendeur ou revient.

Le vendeur est payé en « or de style ». Cet or dort dans un coffre à part, un par personne, que seule cette caisse connaît. Il ne paie que
de l'apparence et du décor : ni la banque, ni le marché, ni une guilde, ni un artisan n'y puisent, et il ne tombe pas à la mort. Il en
sort de deux façons : vers l'achat d'une autre apparence, ou détruit en payant un décor qui ne se revend pas.

Elle ne passe que par `World.pay` : aucun or n'est créé, et une part est détruite. Chaque achat porte un bon, dont le numéro tiré au
hasard ne sert qu'une fois. La boutique peut donc redemander après une panne : la réponse est la même, et rien ne se paie deux fois.
"""
from collections import Counter
from typing import NamedTuple

from .words import gold as written

TAKEN, PAID, BACK, REFUSED = "taken", "paid", "back", "refused"
# Ce que l'or de style paie dans le jeu. Un motif n'entre ici que si la chose payée ne se revend pas, ne se rembourse pas et ne sert à rien d'autre qu'à être vue.
DECOR = ("estate_style",)


class Slip(NamedTuple):
    state: str
    payer: str                             # personnage qui paie
    gold: int                              # prix entier
    style: int                             # part de ce prix payée en or de style
    payee: str                             # personnage du vendeur
    copy: str                              # exemplaire acheté
    net: int                               # or de style versé au vendeur
    at: float                              # heure du jeu


class Till:
    def __init__(self, bank, estates):
        self.bank, self.w = bank, bank.w
        self.slips = {}                    # bon -> Slip ; rien ne s'en efface
        self.spent = {}                    # coffre de style -> or dépensé en décor depuis toujours
        estates.spend = self.decor

    # -- les coffres ----------------------------------------------------------------------------
    @staticmethod
    def holder(ref):
        return "r:" + ref

    def chest(self, who):
        """Coffre de style de la personne qui joue ce personnage : tous ses personnages ont le même."""
        return "o:" + self.bank.account_of(who)

    def style(self, who):
        return self.w.gold.get(self.chest(who), 0)

    def purse(self, who):
        """Tout ce qui peut payer une apparence : l'or de style et l'or du Comptoir des Marées. Celui qu'il porte sur lui ne paie pas à distance."""
        return self.style(who) + self.w.gold.get(self.bank.account(who), 0)

    def split(self, who, amount):
        """Comment ce prix se paie : l'or de style d'abord, puisqu'il sert à moins de choses, puis celui du Comptoir."""
        style = min(self.style(who), amount)
        return style, amount - style

    def bar(self, who, amount=0):
        """Ce qui empêche ce personnage de vendre, ou de payer cette somme.

        Le niveau et le verrou sont ceux d'un envoi de la banque. Sa limite du jour, elle, ne compte pas : personne ne reçoit d'or ordinaire."""
        least = self.bank.r["transfer"]["min_level"]
        if self.w.levels.get(who, 1) < least:
            return "La revente s’ouvre au niveau %d, comme les envois" % least
        if self.w.now < self.bank.guarded.get(who, 0):
            return "Ton compte au Comptoir est verrouillé"
        return "Il te manque %s au Comptoir" % written(amount - self.purse(who)) if self.purse(who) < amount else None

    # -- une vente -----------------------------------------------------------------------------
    def _once(self, ref, begins, act):
        """Fait ce geste si le bon en est là, et le note dans la même transaction."""
        def step():
            slip = self.slips.get(ref)
            if (slip.state if slip else None) == begins:
                self.w.assign(self.slips, ref, act(slip))
            return self.slips[ref]
        return self.w.apply(step)

    def take(self, ref, payer, payee, amount, copy):
        """Met le prix de côté et rend la part payée en or de style, ou None si c'est refusé. Redemandé plus tard, un refus reste un refus.

        Un bon déjà servi ne répond qu'au même achat : il ne peut pas en payer un autre, même si la boutique se trompe."""
        def act(_):
            if self.bar(payer, amount):
                return Slip(REFUSED, payer, amount, 0, payee, copy, 0, self.w.now)
            style, rest = self.split(payer, amount)
            self.w.pay(self.chest(payer), self.holder(ref), style, "resale_in")
            self.w.pay(self.bank.account(payer), self.holder(ref), rest, "resale_in")
            return Slip(TAKEN, payer, amount, style, payee, copy, 0, self.w.now)
        slip = self._once(ref, None, act)
        if (slip.payer, slip.payee, slip.gold, slip.copy) != (payer, payee, amount, copy):
            raise RuntimeError("ce bon a déjà servi à un autre achat")
        return None if slip.state == REFUSED else slip.style

    def pay(self, ref, net):
        """Verse au vendeur ce qui lui revient, toujours en or de style, même si l'acheteur a payé en or ordinaire. Le reste, ce sont les frais : ils sont détruits."""
        def act(slip):
            self.w.pay(self.holder(ref), self.chest(slip.payee), net, "resale_sale")
            self.w.pay(self.holder(ref), None, slip.gold - net, "resale_fee")
            return slip._replace(state=PAID, net=net)
        return self._once(ref, TAKEN, act).state == PAID

    def back(self, ref):
        """Rend tout à l'acheteur, chaque part là d'où elle venait : annuler un achat ne change pas un or en l'autre."""
        def act(slip):
            self.w.pay(self.holder(ref), self.chest(slip.payer), slip.style, "resale_back")
            self.w.pay(self.holder(ref), self.bank.account(slip.payer), slip.gold - slip.style, "resale_back")
            return slip._replace(state=BACK)
        return self._once(ref, TAKEN, act).state == BACK

    # -- le décor --------------------------------------------------------------------------------
    def decor(self, who, target, amount, why):
        """Prend la place de `World.pay` pour une dépense de maison. L'or de style paie d'abord un décor ; il n'aide à payer rien d'autre, et il est toujours détruit."""
        style = self.split(who, amount)[0] if why in DECOR and target is None else 0
        if style:
            chest = self.chest(who)
            self.w.pay(chest, None, style, why)
            self.w.assign(self.spent, chest, self.spent.get(chest, 0) + style)
        self.w.pay(who, target, amount - style, why)

    # -- pour l'équipe et la preuve -----------------------------------------------------------------
    def gifts(self, days):
        """Ventes de ces derniers jours dont l'acheteur a aussi donné de l'or ordinaire au vendeur, hors de la revente.

        C'est le détour que la caisse ne peut pas fermer : deux complices se paient autrement. Un signal à lire par une personne ; il ne bloque
        rien et ne prouve rien, car deux amis s'envoient aussi de l'or."""
        person, now, out = self.bank.account_of, self.w.now, {}
        for ref, slip in self.slips.items():
            if slip.state in (TAKEN, PAID) and slip.at > now - 24 * days:
                buyer, seller = person(slip.payer), person(slip.payee)
                sent = sum(gold for who, rows in self.bank.arrivals.items() if person(who) == seller for at, source, gold in rows if person(source) == buyer and at > now - 24 * days)
                over = sum(row[2] for row in self.bank.market.between((buyer, seller)))
                if sent or over:
                    out[ref] = {"payer": slip.payer, "payee": slip.payee, "gold": slip.gold, "sent": sent, "over": over}
        return out

    def escrow(self):
        """Or qui attend, par bon, tel que le grand livre du jeu le compte."""
        return {holder[2:]: amount for holder, amount in self.w.gold.items() if holder.startswith("r:") and amount}

    def audit(self):
        """Refait les deux comptes à partir des bons : l'or qui attend, et ce que chaque coffre de style doit contenir."""
        waits, due, chests = self.escrow(), {}, Counter()
        for ref, slip in self.slips.items():
            if slip.state == TAKEN:
                due[ref] = slip.gold
            if slip.state == PAID:
                chests[self.chest(slip.payee)] += slip.net
            if slip.state in (TAKEN, PAID):
                chests[self.chest(slip.payer)] -= slip.style
        chests.subtract(self.spent)
        held = {holder: amount for holder, amount in self.w.gold.items() if holder.startswith("o:")}
        return ["%s : or en attente différent de ce qui a été noté" % ref for ref in {**self.slips, **waits} if waits.get(ref, 0) != due.get(ref, 0)] + \
            ["%s : or de style différent de ce qui a été gagné et dépensé" % chest for chest in {**chests, **held} if held.get(chest, 0) != chests[chest]]
