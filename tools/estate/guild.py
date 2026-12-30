"""Guildes : rangs, trésor et salle des victoires."""
import unicodedata

from .world import Refused, need, whole


def clean_name(name, low=3, high=24):
    """Nom affichable : lettres, chiffres, espaces simples, tirets et apostrophes."""
    need(type(name) is str, "Nom invalide")
    name = unicodedata.normalize("NFC", name)
    need(low <= len(name) <= high and name == " ".join(name.split()) and
         all(c.isalnum() or c in " -’'" for c in name) and any(c.isalpha() for c in name), "Nom invalide")
    return name


def folded(name):
    """Clé d'unicité : sans accents ni casse, pour éviter les noms trompeurs."""
    return "".join(c for c in unicodedata.normalize("NFKD", name).casefold() if c.isalnum())


class Guild:
    def __init__(self, gid, name, founder, now):
        self.id, self.name = gid, name
        self.ranks = {founder: "founder"}
        self.joined = {founder: now}
        self.invites = {}           # personnage -> heure limite
        self.withdrawn = {}         # personnage -> (jour, or retiré)
        self.asked = {}             # retrait en attente d'une deuxième personne -> demande
        self.hq = None              # identifiant du domaine
        self.victories = {}         # boss -> relevé de victoires
        self.display = ()           # boss exposés, dans l'ordre des socles

    @property
    def holder(self):
        return "g:" + self.id


class Guilds:
    def __init__(self, world):
        self.w, self.r = world, world.rules.estate["guild"]
        self.guilds, self.of, self.left = {}, {}, {}   # left : personnage -> {guilde: heure de départ}
        self.recorded = {}                             # rencontre -> guilde
        self.estates = None                            # posé par Estates
        self.bank = None                               # posé par Bank

    def guild_of(self, who):
        return self.guilds.get(self.of.get(who))

    def rank(self, who):
        g = self.guild_of(who)
        return self.w.rules.ranks[g.ranks[who]] if g else None

    def allowed(self, who, permission, gid=None):
        rank = self.rank(who)
        return bool(rank) and permission in rank["permissions"] and (gid is None or self.of[who] == gid)

    def require(self, who, permission):
        g = self.guild_of(who)
        need(g is not None, "Tu n’as pas de guilde")
        need(self.allowed(who, permission), "Ton rang ne le permet pas")
        return g

    def capacity(self, g):
        hq = self.estates and self.estates.owned.get(g.hq)
        return self.w.rules.offers[hq.offer]["members_max"] if hq else self.r["members_max_without_hq"]

    def _order(self, rank_id):
        return list(self.w.rules.ranks).index(rank_id)

    # -- vie de la guilde -------------------------------------------------------
    def create(self, actor, name):
        name = clean_name(name)
        need(actor not in self.of, "Tu as déjà une guilde")
        need(folded(name) not in {folded(g.name) for g in self.guilds.values()}, "Ce nom est déjà pris")
        self.w.pay(actor, None, self.r["create_gold"], "guild_create")
        g = Guild(self.w.serial("guild"), name, actor, self.w.now)
        self.w.assign(self.guilds, g.id, g)
        self.w.assign(self.of, actor, g.id)
        return g.id

    def invite(self, actor, who):
        g = self.require(actor, "invite")
        need(type(who) is str and who.startswith("c:") and who not in self.of, "Invitation impossible")
        self.w.assign(g.invites, who, self.w.now + self.r["invite_expires_h"])

    def accept(self, actor, gid):
        g = self.guilds.get(gid)
        need(g is not None and g.invites.get(actor, -1) >= self.w.now, "Aucune invitation valable")
        need(actor not in self.of, "Tu as déjà une guilde")
        need(len(g.ranks) < self.capacity(g), "La guilde est complète")
        self.w.assign(g.invites, actor, None)
        self.w.assign(g.ranks, actor, "recruit")
        self.w.assign(g.joined, actor, self.w.now)
        self.w.assign(self.of, actor, g.id)

    def _remove(self, g, who):
        self.w.assign(g.ranks, who, None)
        self.w.assign(g.joined, who, None)
        self.w.assign(self.of, who, None)
        self.w.assign(self.left, who, {**self.left.get(who, {}), g.id: self.w.now})

    def leave(self, actor):
        g = self.guild_of(actor)
        need(g is not None, "Tu n’as pas de guilde")
        need(g.ranks[actor] != "founder", "Transmets d’abord la guilde")
        self._remove(g, actor)

    def kick(self, actor, who):
        g = self.require(actor, "kick")
        need(who in g.ranks and self._order(g.ranks[who]) > self._order(g.ranks[actor]), "Tu ne peux exclure qu’un rang inférieur")
        self._remove(g, who)

    def promote(self, actor, who, rank_id):
        g = self.require(actor, "promote")
        need(who in g.ranks and who != actor, "Ce personnage n’est pas concerné")
        need(rank_id in self.w.rules.ranks, "Rang inconnu")
        if rank_id == "founder":
            self.w.assign(g.ranks, actor, "officer")
        self.w.assign(g.ranks, who, rank_id)

    def disband(self, actor):
        """Le dernier membre dissout la guilde et reprend ce qui reste au coffre."""
        g = self.require(actor, "promote")
        need(len(g.ranks) == 1, "Il reste des membres")
        need(not any(e.owner == g.holder for e in self.estates.owned.values()), "Vends d’abord les domaines de la guilde")
        need(not any(a.owner == g.holder for a in self.estates.herd.animals.values()), "Il reste des animaux de guilde")
        need(not (self.bank and self.bank.of(g.holder)), "Vide puis ferme d’abord les coffres de la guilde")
        self.w.pay(g.holder, actor, self.w.gold[g.holder], "guild_disband")
        for (holder, item_id), qty in list(self.w.items.items()):
            if holder == g.holder and qty:
                self.w.move(g.holder, actor, item_id, qty, "guild_disband")
        self._remove(g, actor)
        self.w.assign(self.guilds, g.id, None)

    # -- trésor --------------------------------------------------------------
    def deposit_gold(self, actor, gold):
        self.w.pay(actor, self.require(actor, "deposit").holder, whole(gold), "guild_deposit")

    def deposit_item(self, actor, item_id, qty):
        need(item_id in self.w.rules.items and self.w.rules.items[item_id]["tradable"], "Cet objet est lié à toi")
        self.w.move(actor, self.require(actor, "deposit").holder, item_id, qty, "guild_deposit")

    def withdraw(self, actor, gold):
        g = self.require(actor, "withdraw")
        whole(gold)
        limit, today = self.rank(actor)["withdraw_per_day"], int(self.w.now // 24)
        day, taken = g.withdrawn.get(actor, (today, 0))
        used = (taken if day == today else 0) + gold
        need(limit is None or used <= limit, "Limite de retrait du jour atteinte")
        need(used <= self.w.rules.economy["bank"]["guild_two_keys"]["above_gold_per_day"] or not self.signers(g, actor), "Demande l’accord d’une deuxième personne")
        self.w.pay(g.holder, actor, gold, "guild_withdraw")
        self.w.assign(g.withdrawn, actor, (today, used))

    def signers(self, g, actor):
        """Qui peut approuver un gros retrait de cette personne : l'une des deux doit avoir un rang sans limite, pour que deux officiers ne vident pas la guilde."""
        rows = {who: self.w.rules.ranks[rank] for who, rank in g.ranks.items() if "withdraw" in self.w.rules.ranks[rank]["permissions"]}
        free = actor in rows and rows[actor]["withdraw_per_day"] is None
        return [who for who, rank in rows.items() if who != actor and (free or rank["withdraw_per_day"] is None)]

    def ask(self, actor, gold):
        """Demande un gros retrait. Rien ne bouge avant l'accord de quelqu'un d'autre."""
        g = self.require(actor, "withdraw")
        need(whole(gold) <= self.w.gold[g.holder], "Or insuffisant")
        need(self.signers(g, actor), "Personne d’autre ne peut signer : retire directement")
        need(not any(row["by"] == actor and row["until"] >= self.w.now for row in g.asked.values()), "Tu as déjà une demande en attente")
        rid = self.w.serial("ask")
        self.w.assign(g.asked, rid, {"by": actor, "gold": gold, "until": self.w.now + self.w.rules.economy["bank"]["guild_two_keys"]["expires_h"]})
        return rid

    def sign(self, actor, rid, gold):
        """Approuve la demande de quelqu'un d'autre, au montant lu à l'écran."""
        g = self.require(actor, "withdraw")
        row = g.asked.get(rid)
        need(row is not None and row["until"] >= self.w.now, "Cette demande n’est plus valable")
        need(row["gold"] == gold, "Le montant a changé")
        need(row["by"] in g.ranks and self.allowed(row["by"], "withdraw", g.id), "Cette personne n’a plus ce droit")
        need(actor in self.signers(g, row["by"]), "Il faut l’accord d’une autre personne, dont une sans limite de retrait")
        self.w.assign(g.asked, rid, None)
        self.w.pay(g.holder, row["by"], gold, "guild_withdraw")
        self.w.log.append((self.w.now, "signed", g.holder, actor, rid))

    def refuse(self, actor, rid):
        g = self.require(actor, "withdraw")
        need(rid in g.asked, "Cette demande n’est plus valable")
        self.w.assign(g.asked, rid, None)

    def take(self, actor, item_id, qty):
        """Sort un objet du coffre de guilde : réservé à ceux qui bâtissent."""
        g = self.require(actor, "build")
        self.w.move(g.holder, actor, item_id, qty, "guild_take")

    # -- salle des victoires -------------------------------------------------------
    def record_victory(self, encounter, boss, members, seconds):
        """Appelé par le serveur de combat, une fois par rencontre gagnée."""
        need(type(encounter) is str and encounter not in self.recorded, "Victoire déjà inscrite")
        need(boss in self.w.rules.creatures and self.w.rules.creatures[boss]["disposition"] in ("boss", "raid"), "Pas un boss")
        need(members and len(set(members)) == len(members) and type(seconds) in (int, float) and seconds > 0, "Relevé invalide")
        counts = {}
        for who in members:
            if who in self.of:
                counts[self.of[who]] = counts.get(self.of[who], 0) + 1
        gid = max(counts, key=lambda k: (counts[k], k), default=None)
        # La victoire revient à une guilde seulement si elle formait la majorité du groupe.
        if gid is None or counts[gid] <= len(members) * self.r["trophy_min_share"]:
            self.recorded[encounter] = None
            return None
        g, old = self.guilds[gid], self.guilds[gid].victories.get(boss)
        row = old or {"first": self.w.now, "party": tuple(members), "count": 0, "best_s": seconds}
        g.victories[boss] = {**row, "count": row["count"] + 1, "best_s": min(row["best_s"], seconds)}
        self.recorded[encounter] = gid
        return gid

    def exhibit(self, actor, bosses):
        """Choisit les victoires exposées, dans l'ordre des socles du quartier général."""
        g = self.require(actor, "trophies")
        hq = self.estates and self.estates.owned.get(g.hq)
        need(hq is not None, "Il faut un quartier général")
        need(type(bosses) in (list, tuple) and len(set(bosses)) == len(bosses) and set(bosses) <= set(g.victories), "Victoire inconnue")
        need(len(bosses) <= self.w.rules.offers[hq.offer]["plinths"], "Il n’y a pas assez de socles")
        self.w.put(g, "display", tuple(bosses))

    def hall(self, gid):
        """Contenu de la salle, pour l'affichage. Seuls les noms de jeu y figurent."""
        g = self.guilds[gid]
        return [{"boss": b, "name": self.w.rules.creatures[b]["name"], **g.victories[b]} for b in g.display]


__all__ = ["Guild", "Guilds", "Refused", "clean_name"]
