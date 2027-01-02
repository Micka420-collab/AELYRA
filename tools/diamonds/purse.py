"""Bourse de diamants : des lots qui gardent leur origine, jamais un simple nombre.

Un diamant naît de deux façons seulement : une parole tenue (`earn`), ou une
commande payée à la boutique (`credit`). Il n'existe aucune autre fonction pour en
ajouter, ni pour en donner, en échanger ou en changer contre de l'or.

Chaque lot sait d'où il vient, et chaque achat sait quels diamants l'ont payé. On
peut donc toujours rendre exactement ce qui a été payé, reprendre ce qui a été
triché, et dire d'un objet s'il est mérité ou acheté.

Pour chaque lot, à tout instant :
    nombre = reste + dépensé dans des objets encore possédés + remboursé + repris
"""
from collections import defaultdict

from ..estate.world import need, whole

KINDS = ("earned", "bought")


def named(value, longest=80):
    """Identifiant donné par un autre service : court, sans espace ni caractère invisible."""
    need(type(value) is str and 0 < len(value) <= longest and value.isascii() and value.isprintable() and " " not in value, "Identifiant invalide")
    return value


class Purse:
    def __init__(self, world, rules):
        self.w, self.r = world, rules
        self.lots = {}                             # lot -> compte, origine, nombre, reste, remboursé, repris, heure, prêt à
        self.of = {}                               # compte -> ses lots, du plus ancien au plus récent
        self.vouchers = {}                         # numéro de commande -> lot, nombre rendu une fois fermé, compte rendu d'une contestation
        self.undo_purchases = lambda lot: ()       # posé par Showcase : défait les achats payés avec ce lot, rend les objets repris
        self.paid_with = lambda lot: {}            # posé par Showcase : objet encore possédé -> diamants venus de ce lot

    # -- écriture ------------------------------------------------------------------
    def _open(self, account, kind, count, ready, source):
        lot = self.w.serial("l")
        self.w.assign(self.lots, lot, {"account": account, "kind": kind, "count": count, "left": count, "refunded": 0, "struck": 0, "at": self.w.now, "ready": ready, "from": source})
        self.w.assign(self.of, account, (*self.of.get(account, ()), lot))
        self.w.log.append((self.w.now, "diamond", kind, account, lot, count, source))
        return lot

    def _change(self, lot, what, **delta):
        """Déplace des diamants à l'intérieur d'un lot. Un nombre négatif n'existe pas, même une seconde."""
        row = self.lots[lot]
        new = {**row, **{k: row[k] + n for k, n in delta.items()}}
        need(all(new[k] >= 0 for k in ("left", "refunded", "struck")) and new["left"] + new["refunded"] + new["struck"] <= row["count"], "Diamants insuffisants")
        self.w.assign(self.lots, lot, new)
        self.w.log.append((self.w.now, "diamond", what, row["account"], lot, tuple(sorted(delta.items()))))

    def earn(self, account, count, feat):
        """Une parole tenue durcit. Appelé par Vows seulement, dans l'opération qui constate la fin du donjon."""
        return self._open(account, "earned", whole(count), self.w.now + self.r["dry_h"], feat)

    def take(self, account, kind, count):
        """Sort `count` diamants prêts, les plus anciens d'abord. Rend les parts exactes : (lot, nombre)."""
        whole(count, 0)
        parts, missing = [], count
        for lot in self.ready(account, kind):
            if missing == 0:
                break
            n = min(missing, self.lots[lot]["left"])
            self._change(lot, "spent", left=-n)
            parts.append((lot, n))
            missing -= n
        need(missing == 0, "Il te manque %d diamant%s" % (missing, "s" if missing > 1 else ""))
        return tuple(parts)

    def put_back(self, parts):
        """Chaque diamant revient dans son lot, avec son origine et son âge. Un lot repris ne récupère rien."""
        for lot, n in parts:
            row = self.lots[lot]
            self._change(lot, "back", **({"struck": n} if row["struck"] else {"left": n}))

    def strike(self, lot):
        """Reprend un lot entier, et les objets qu'il a payés. Rend les objets repris."""
        objects = self.undo_purchases(lot)
        if self.lots[lot]["left"]:
            self._change(lot, "struck", left=-self.lots[lot]["left"], struck=self.lots[lot]["left"])
        return objects

    def restore(self, lot):
        """Reprise levée : tous les diamants repris reviennent. Les objets se rachètent, leur prix n'a pas pu monter."""
        n = self.lots[lot]["struck"]
        if n:
            self._change(lot, "restored", left=n, struck=-n)
        return n

    # -- porte de la boutique : un bon par commande ------------------------------------
    def _voucher(self, voucher):
        row = self.vouchers.get(named(voucher))
        need(row is not None, "Bon inconnu")
        return row

    def credit(self, voucher, account, count):
        """Commande payée. Rejouée, elle ne change rien ; le même bon avec un autre contenu est refusé."""
        named(voucher), named(account), whole(count, 1, self.r["voucher_max"])
        seen = self.vouchers.get(voucher)
        if seen is None:
            lot = self._open(account, "bought", count, self.w.now, voucher)
            self.w.assign(self.vouchers, voucher, {"lot": lot, "back": None, "voided": None})
        else:
            need((self.lots[seen["lot"]]["account"], self.lots[seen["lot"]]["count"]) == (account, count), "Ce bon dit déjà autre chose")
        return count

    def left(self, voucher):
        """Combien de diamants de ce bon peuvent encore être rendus contre leur prix."""
        row = self._voucher(voucher)
        return 0 if row["back"] is not None or row["voided"] else self.lots[row["lot"]]["left"]

    def held(self, voucher):
        """Objets encore possédés que ce bon a payés, et pour combien : les rendre d'abord à la vitrine rend aussi ces diamants."""
        return dict(self.paid_with(self._voucher(voucher)["lot"]))

    def recall(self, voucher):
        """Rétractation : reprend ce qui n'est pas dépensé, ferme le bon, rend le nombre. Rejouée, elle rend le même nombre."""
        row = self._voucher(voucher)
        if row["back"] is None:
            n = self.left(voucher)
            if n:
                self._change(row["lot"], "refunded", left=-n, refunded=n)
            row = {**row, "back": n}
            self.w.assign(self.vouchers, voucher, row)
        return row["back"]

    def void(self, voucher):
        """Paiement contesté : reprend le reste et les objets payés avec ce bon. Rend ce qu'une personne doit vérifier."""
        row = self._voucher(voucher)
        if row["voided"] is None:
            lot = self.lots[row["lot"]]
            objects = self.strike(row["lot"])
            row = {**row, "voided": {"account": lot["account"], "bought": lot["count"], "struck": self.lots[row["lot"]]["struck"], "refunded": lot["refunded"], "objects": objects}}
            self.w.assign(self.vouchers, voucher, row)
        return dict(row["voided"])

    # -- lecture ---------------------------------------------------------------------
    def ready(self, account, kind):
        """Lots de cette origine où il reste des diamants secs, du plus ancien au plus récent."""
        return [lot for lot in self.of.get(account, ()) if (row := self.lots[lot])["kind"] == kind and row["left"] and row["ready"] <= self.w.now]

    def balance(self, account):
        """Ce que l'on peut dépenser tout de suite, par origine, et ce qui sèche encore : (heure, nombre)."""
        out = {kind: sum(self.lots[lot]["left"] for lot in self.ready(account, kind)) for kind in KINDS}
        out["drying"] = tuple((row["ready"], row["left"]) for row in (self.lots[lot] for lot in self.of.get(account, ())) if row["left"] and row["ready"] > self.w.now)
        return out

    def audit(self):
        """Invariants de la bourse. Vide si tout est juste."""
        bad, listed = [], defaultdict(int)
        for account, lots in self.of.items():
            for lot in lots:
                listed[lot] += 1
                if self.lots.get(lot, {}).get("account") != account:
                    bad.append("lot rangé chez quelqu’un d’autre : " + lot)
        for lot, row in self.lots.items():
            spent = sum(self.paid_with(lot).values())
            if row["count"] != row["left"] + row["refunded"] + row["struck"] + spent or min(row["left"], row["refunded"], row["struck"], spent) < 0 or row["count"] < 1:
                bad.append("diamants créés ou perdus : " + lot)
            if listed[lot] != 1 or row["kind"] not in KINDS:
                bad.append("lot sans propriétaire : " + lot)
            if row["refunded"] and row["kind"] != "bought":
                bad.append("diamants gagnés remboursés en euros : " + lot)
        bought = {lot for lot, row in self.lots.items() if row["kind"] == "bought"}
        if sorted(v["lot"] for v in self.vouchers.values()) != sorted(bought) or any(self.lots[v["lot"]]["from"] != voucher for voucher, v in self.vouchers.items()):
            bad.append("diamants achetés sans commande")
        bad += ["bon mal remboursé : " + voucher for voucher, v in self.vouchers.items() if (v["back"] or 0) != self.lots[v["lot"]]["refunded"]]
        return bad
