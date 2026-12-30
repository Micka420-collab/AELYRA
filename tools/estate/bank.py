"""Le Comptoir des Marées : comptes, coffres, envois et frais de garde.

Un guichet dans chaque ville, un seul livre : rien ici ne tient son propre
solde. Tout passe par `World.pay` et `World.move`, donc un objet ou une pièce
n'est jamais à deux endroits, et une demande rejouée ne refait rien.

La banque ne prête pas, ne verse pas d'intérêts et n'autorise aucun découvert.
"""
from heapq import heappop, heappush

from .guild import clean_name
from .world import need, whole

RIGHTS = ("look", "put", "take")                   # chaque droit contient les précédents


class Coffer:
    def __init__(self, vid, owner, name, stacks):
        self.id, self.owner, self.name, self.stacks = vid, owner, name, stacks
        self.shared = {}                           # personnage -> droit ; pour une guilde : rang -> droit
        self.taken = {}                            # personnage -> (jour, piles sorties)

    @property
    def holder(self):
        return "v:" + self.id


class Bank:
    def __init__(self, world, guilds, cities):
        self.w, self.guilds, self.cities, self.r = world, guilds, cities, world.rules.economy["bank"]
        self.coffers = {}
        self.pending = {}                          # envoi -> {"from","to","gold","fee","motive","at","due"}
        self.routes = {}                           # personnage -> ses envois en route
        self.clock = []                            # tas (heure, envoi) ; une entrée périmée est ignorée
        self.sent = {}                             # personnage -> (jour, or du jour, semaine, or de la semaine)
        self.known = {}                            # personnage -> destinataires déjà servis
        self.arrivals = {}                         # personnage -> envois reçus ces derniers jours (heure, de qui, or)
        self.guarded = {}                          # personnage -> None si verrouillé, sinon heure d'ouverture
        self.kept = {}                             # porteur -> dernière semaine de garde comptée
        self.blocked = lambda a, b: False          # branché sur les blocages du salon vocal
        guilds.bank = self

    @staticmethod
    def account(who):
        return "b:" + who

    # -- compte --------------------------------------------------------------
    def deposit(self, actor, gold):
        self.cities.here(actor)
        self.w.pay(actor, self.account(actor), whole(gold), "bank_deposit")

    def withdraw(self, actor, gold):
        self._free(actor)
        self.w.pay(self.account(actor), actor, whole(gold), "bank_withdraw")

    def guard(self, actor, on):
        """Verrou de compte : immédiat à la pose, un jour d'attente à l'ouverture."""
        need(on != self.locked(actor), "C’est déjà fait")
        self.w.assign(self.guarded, actor, float("inf") if on else self.w.now + self.r["guard"]["release_h"])

    def locked(self, who):
        """Vrai tant que personne n'a demandé l'ouverture : c'est ce que l'écran montre."""
        return self.guarded.get(who, 0) == float("inf")

    def _free(self, actor):
        self.cities.here(actor)
        need(self.w.now >= self.guarded.get(actor, 0), "Ton compte est verrouillé")

    # -- envois --------------------------------------------------------------
    def fee(self, gold):
        return (whole(gold) * self.r["transfer"]["fee_bps"] + 9999) // 10000

    def left(self, who):
        """Ce que cette personne peut encore envoyer aujourd'hui, dans la limite de la semaine."""
        t, day, week = self.r["transfer"], int(self.w.now // 24), int(self.w.now // 168)
        full = t["daily_per_level_gold"] * self.w.levels.get(who, 1)
        d, today, k, total = self.sent.get(who, (day, 0, week, 0))
        return max(0, min(full - (today if d == day else 0), full * t["days_per_week"] - (total if k == week else 0)))

    def send(self, actor, target, gold, fee, motive):
        """Envoie de l'or d'un compte à un autre. `fee` est le prix lu à l'écran."""
        self._free(actor)
        t = self.r["transfer"]
        need(self.w.levels.get(actor, 1) >= t["min_level"], "Les envois s’ouvrent au niveau %d" % t["min_level"])
        need(target.startswith("c:") and target in self.w.levels and target != actor, "Destinataire introuvable")
        need(not self.blocked(actor, target), "Destinataire introuvable")       # même réponse : un blocage ne se devine pas
        need(motive in t["motives"], "Motif inconnu")
        need(self.fee(gold) == fee, "Les frais ont changé")
        need(gold <= self.left(actor), "Limite d’envoi atteinte")
        need(len(self.routes.get(actor, ())) < t["pending_max"], "Trop d’envois en route")
        sid, now = self.w.serial("t"), self.w.now
        slow = gold > t["long_above_gold"] or target not in self.known.get(actor, ())
        self.w.pay(self.account(actor), "t:" + sid, gold + fee, "transfer_out")
        self._count(actor, gold)
        due = now + t["long_delay_h" if slow else "delay_h"]
        self.w.assign(self.pending, sid, {"from": actor, "to": target, "gold": gold, "fee": fee, "motive": motive, "at": now, "due": due})
        self.w.assign(self.routes, actor, (*self.routes.get(actor, ()), sid))
        heappush(self.clock, (due, sid))
        return sid

    def _close(self, sid):
        who = self.pending[sid]["from"]
        self.w.assign(self.pending, sid, None)
        self.w.assign(self.routes, who, tuple(x for x in self.routes[who] if x != sid) or None)

    def _count(self, who, gold):
        day, week = int(self.w.now // 24), int(self.w.now // 168)
        d, today, k, total = self.sent.get(who, (day, 0, week, 0))
        self.w.assign(self.sent, who, (day, (today if d == day else 0) + gold, week, (total if k == week else 0) + gold))

    def cancel(self, actor, sid):
        """Reprend un envoi pas encore arrivé, frais compris. La limite du jour, elle, reste entamée."""
        row = self.pending.get(sid)
        need(row is not None and row["from"] == actor and self.w.now < row["due"], "Cet envoi est déjà arrivé")
        self.w.pay("t:" + sid, self.account(actor), row["gold"] + row["fee"], "transfer_back")
        self._close(sid)

    def deliver(self):
        """Fait du serveur, à chaque battement : remet les envois arrivés à l'heure. Le rejouer ne remet rien deux fois."""
        done = {}                                  # sans doublon : un envoi annulé en cours de route laisse une entrée au tas
        while self.clock and self.clock[0][0] <= self.w.now:
            entry = heappop(self.clock)
            self.w.undo(lambda entry=entry: heappush(self.clock, entry))
            if entry[1] in self.pending and self.pending[entry[1]]["due"] == entry[0]:
                done[entry[1]] = None
        since = self.w.now - 24 * self.r["watch"]["days"]
        for sid in done:
            row = self.pending[sid]
            self.w.pay("t:" + sid, self.account(row["to"]), row["gold"], "transfer_in")
            self.w.pay("t:" + sid, None, row["fee"], "transfer_fee")
            self._close(sid)
            self.w.assign(self.known, row["from"], self.known.get(row["from"], frozenset()) | {row["to"]})
            recent = tuple(x for x in self.arrivals.get(row["to"], ()) if x[0] > since)
            self.w.assign(self.arrivals, row["to"], (*recent, (self.w.now, row["from"], row["gold"])))
        return list(done)

    # -- frais de garde ---------------------------------------------------------
    def fortune(self, who):
        """Tout l'or d'une personne : bourse, compte et envois en route. Le ranger ailleurs ne change pas les frais."""
        way = sum(self.pending[sid]["gold"] + self.pending[sid]["fee"] for sid in self.routes.get(who, ()))
        return self.w.gold.get(who, 0) + self.w.gold.get(self.account(who), 0) + way

    def custody_due(self, holder):
        rule, extra = self.r["custody"], 0
        if holder.startswith("g:"):
            total, steps = self.w.gold.get(holder, 0), rule["guild"]
            extra = rule["guild_free_per_member_gold"] * len(self.guilds.guilds[holder[2:]].ranks)
        else:
            total, steps = self.fortune(holder), rule["person"]
        edges = [s["above_gold"] + extra for s in steps] + [float("inf")]
        return int(sum(max(0, min(total, high) - low) * s["bps"] / 10000 for s, low, high in zip(steps, edges, edges[1:])))

    def keep(self, holder):
        """Fait du serveur, à la première connexion de la semaine. Une semaine au plus est comptée : s'absenter ne coûte rien."""
        week = int(self.w.now // 168)
        last = self.kept.get(holder, week)
        self.w.assign(self.kept, holder, week)
        if last >= week:
            return 0
        due = left = self.custody_due(holder)
        for pot in (self.account(holder), holder):
            part = min(left, self.w.gold.get(pot, 0))
            self.w.pay(pot, None, part, "custody")
            left -= part
        return due - left

    # -- coffres ---------------------------------------------------------------
    def of(self, owner):
        return [c for c in self.coffers.values() if c.owner == owner]

    def open(self, actor, owner, name):
        """Ouvre un coffre, pour soi (« me ») ou pour sa guilde (« guild »)."""
        self.cities.here(actor)
        need(owner in ("me", "guild"), "Propriétaire inconnu")
        holder = actor if owner == "me" else self.guilds.require(actor, "build").holder
        prices, mine = self.r["coffers"]["person_open_gold" if owner == "me" else "guild_open_gold"], self.of(holder)
        need(len(mine) < len(prices), "Tu as déjà tous tes coffres")
        name = clean_name(name)
        self.w.pay(holder, None, prices[len(mine)], "coffer_open")
        c = Coffer(self.w.serial("v"), holder, name, self.r["coffers"]["stacks"])
        if owner == "guild":                       # tout le monde voit et dépose, ceux qui bâtissent sortent
            c.shared = {rank: "take" if "build" in row["permissions"] else "put" if "deposit" in row["permissions"] else "look" for rank, row in self.w.rules.ranks.items()}
        self.w.assign(self.coffers, c.id, c)
        return c.id

    def right(self, who, c):
        """Droit de cette personne sur ce coffre : « own », un des trois droits, ou None."""
        if c.owner == who or (c.owner.startswith("g:") and self.guilds.allowed(who, "promote", c.owner[2:])):
            return "own"
        if c.owner.startswith("g:"):
            g = self.guilds.guilds[c.owner[2:]]
            return c.shared.get(g.ranks[who]) if who in g.ranks else None
        return c.shared.get(who)

    def _coffer(self, actor, vid, right):
        self.cities.here(actor)
        c = self.coffers.get(vid)
        got = c and self.right(actor, c)
        need(got is not None and (got == "own" or (right in RIGHTS and RIGHTS.index(got) >= RIGHTS.index(right))), "Tu n’as pas accès à ce coffre")
        return c

    def content(self, actor, vid):
        c = self._coffer(actor, vid, "look")
        return {item_id: qty for item_id in self.w.rules.items if (qty := self.w.count(c.holder, item_id))}

    def _piles(self, content):
        return sum(-(-qty // self.w.rules.items[i]["stack_limit"]) for i, qty in content.items())

    def put(self, actor, vid, item_id, qty):
        c = self._coffer(actor, vid, "put")
        need(item_id in self.w.rules.items and (self.w.rules.items[item_id]["tradable"] or c.owner == actor), "Cet objet est lié à toi")
        self.w.move(actor, c.holder, item_id, qty, "coffer_put")
        need(self._piles(self.content(actor, vid)) <= c.stacks, "Ce coffre est plein")

    def take(self, actor, vid, item_id, qty):
        self._free(actor)
        c = self._coffer(actor, vid, "take")
        need(item_id in self.w.rules.items and (self.w.rules.items[item_id]["tradable"] or c.owner == actor), "Cet objet est lié à son propriétaire")
        if self.right(actor, c) != "own":
            piles, today = self._piles({item_id: whole(qty)}), int(self.w.now // 24)
            day, used = c.taken.get(actor, (today, 0))
            used = (used if day == today else 0) + piles
            need(used <= self.r["coffers"]["takes_per_day"], "Tu as assez pris dans ce coffre aujourd’hui")
            self.w.assign(c.taken, actor, (today, used))
        self.w.move(c.holder, actor, item_id, qty, "coffer_take")

    def share(self, actor, vid, who, right):
        """Donne ou retire un droit : à une personne pour son coffre, à un rang pour celui de la guilde."""
        c = self._coffer(actor, vid, "own")
        need(right is None or right in RIGHTS, "Droit inconnu")
        if c.owner.startswith("g:"):
            need(who in self.w.rules.ranks, "Rang inconnu")
        else:
            need(who.startswith("c:") and who in self.w.levels and who != actor, "Personnage introuvable")
        self.w.assign(c.shared, who, right)
        need(len(c.shared) <= max(self.r["coffers"]["shared_with_max"], len(self.w.rules.ranks)), "Trop de personnes ont accès à ce coffre")

    def grow(self, actor, vid):
        c = self._coffer(actor, vid, "own")
        after = next((g for g in self.r["coffers"]["growth"] if g["stacks"] > c.stacks), None)
        need(after is not None, "Ce coffre a déjà sa plus grande taille")
        self.w.pay(c.owner, None, after["price_gold"], "coffer_grow")
        self.w.put(c, "stacks", after["stacks"])
        return c.stacks

    def close(self, actor, vid):
        c = self._coffer(actor, vid, "own")
        need(not self.content(actor, vid), "Vide d’abord ce coffre")
        self.w.assign(self.coffers, vid, None)

    # -- lecture ------------------------------------------------------------------
    def statement(self, who, rows=50):
        """Relevé d'une personne : ses mouvements de banque à elle, du plus récent au plus ancien."""
        out, mine = [], self.account(who)
        for row in reversed(self.w.log):
            if len(out) >= rows:
                break
            if row[1] == "gold" and mine in (row[2], row[3]):
                out.append({"at": row[0], "gold": row[4] * (1 if row[3] == mine else -1), "why": row[5]})
        return out

    def ledger(self, actor, vid, rows=50):
        """Qui a mis ou pris quoi dans un coffre. Réservé à qui en voit le contenu."""
        c, out = self._coffer(actor, vid, "look"), []
        for row in reversed(self.w.log):
            if len(out) >= rows:
                break
            if row[1] == "item" and c.holder in (row[2], row[3]):
                out.append({"at": row[0], "who": row[3] if row[2] == c.holder else row[2], "item": row[4], "qty": row[5] if row[3] == c.holder else -row[5]})
        return out

    def signals(self):
        """Comptes à regarder par une personne : beaucoup d'envois reçus, de l'or venu de jeunes personnages, ou un simple passage."""
        r, out = self.r["watch"], []
        for who, rows in sorted(self.arrivals.items()):
            rows = [x for x in rows if x[0] > self.w.now - 24 * r["days"]]
            why = []
            if len({x[1] for x in rows}) >= r["senders"]:
                why.append("many_senders")
            if sum(x[2] for x in rows if self.w.levels.get(x[1], 1) < r["young_below_level"]) >= r["young_gold"]:
                why.append("young_senders")
            fresh = sum(x[2] for x in rows if x[0] > self.w.now - r["pass_through_h"])
            gone = sum(self.pending[sid]["gold"] for sid in self.routes.get(who, ())) + \
                sum(x[2] for other in self.arrivals.values() for x in other if x[1] == who and x[0] > self.w.now - r["pass_through_h"])
            if fresh >= r["pass_through_min_gold"] and gone >= fresh * r["pass_through_ratio"]:
                why.append("pass_through")
            if why:
                out.append({"who": who, "why": why})
        return out
