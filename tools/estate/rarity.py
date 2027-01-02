"""Ce qui est rare : la nacre de l'année un, les apparences et les montures uniques.

Rien ici ne rend plus fort. Les emplacements et les tirages dépendent d'un
secret gardé par le serveur : un client modifié ne peut ni les prévoir ni les
influencer, et chaque tirage de monture unique se vérifie après coup.
"""
import hashlib
import hmac

from .world import need

DAY = 24
SECOND = 1 / 3600


def fair_index(secret, label, total):
    """Nombre de 0 à total - 1, sans biais, reproductible par qui connaît le secret."""
    limit, n = 2 ** 64 - 2 ** 64 % total, 0
    while True:
        value = int.from_bytes(hmac.new(secret, ("%s|%d" % (label, n)).encode(), hashlib.sha256).digest()[:8], "big")
        if value < limit:
            return value % total
        n += 1


class Tides:
    """Treize marées en un an. Après la treizième, plus aucune nacre n'est créée."""

    def __init__(self, world, truces, secret):
        self.w, self.truces, self.r, self.secret = world, truces, world.rules.rarities["tide"], secret
        self.active = 0                            # personnes actives de niveau suffisant, compté par le serveur
        self.nests = {}                            # jeton -> (marée, basse mer, ancre)
        self.stock = {}                            # (marée, basse mer) -> nacres réservées à la barque
        self.opened = {}                           # (marée, basse mer) -> nacres prévues en tout
        self.taken = {}                            # (compte, marée) -> nacres prises
        self.account = lambda who: who             # posé par Game : personnage -> compte
        self.busy = lambda who: False              # posé par Game : est dans un donjon
        self.channel = {}                          # personnage -> (jeton, heure de fin)
        self.boats = {}                            # personnage -> (marée, basse mer, heure de fin)
        self.told = {}                             # personnage -> nacres de Contrelise reçues
        self.found = 0
        self.near = lambda who, anchor, metres: False   # posé par le serveur de zone

    # -- calendrier -------------------------------------------------------------
    def water(self):
        """Marée et basse mer en cours, ou None."""
        day, hour = divmod(self.w.now, DAY)
        n, rest = divmod(int(day) + 1 - self.r["first_day"], self.r["every_days"])
        if rest or not 0 <= n < self.r["tides"]:
            return None
        k = next((i for i, h in enumerate(self.r["waters_h"]) if h <= hour < h + self.r["water_h"]), None)
        return None if k is None else (n + 1, k)

    def _planned(self, k):
        total = self.r["nests_base"] + int(self.active * self.r["nests_per_active"])
        waters = len(self.r["waters_h"])
        return total // waters + (k < total % waters)

    def rise(self):
        """Ouvre la basse mer en cours, une seule fois. Appelé par le serveur."""
        now = self.water()
        need(now is not None, "La mer est haute")
        if now in self.opened:
            return
        count = self._planned(now[1])
        boat = int(count * self.r["boat_share"] + .5)
        for token in [t for t, row in self.nests.items() if row[:2] != now]:
            self.w.assign(self.nests, token, None)
        free = list(range(self.r["anchors"]))
        for i in range(count - boat):
            label = "nest|%d|%d|%d" % (*now, i)
            if not free:
                free = list(range(self.r["anchors"]))
            anchor = free.pop(fair_index(self.secret, label, len(free)))
            token = hmac.new(self.secret, ("token|" + label).encode(), hashlib.sha256).hexdigest()[:32]
            self.w.assign(self.nests, token, (*now, anchor))
        self.w.assign(self.stock, now, boat)
        self.w.assign(self.opened, now, count)

    def visible(self, who):
        """Seuls nids que le serveur envoie à ce client : les plus proches."""
        if self.truces.entered.get(who, (None,))[0] != self.r["zone_id"] or self.water() is None:
            return []
        return [t for t, (n, k, anchor) in self.nests.items() if (n, k) == self.water() and self.near(who, anchor, self.r["reveal_m"])]

    # -- récolte sur les toits --------------------------------------------------
    def _allowed(self, who, zones=None):
        now = self.water()
        need(now is not None, "La mer est haute")
        need(zones is None or self.truces.entered.get(who, (None,))[0] in zones, "Il n’y a pas de barque ici")
        need(not self.busy(who), "Impossible depuis un donjon")
        need(self.w.levels.get(who, 1) >= self.r["min_level"], "Niveau insuffisant")
        need(self.taken.get((self.account(who), now[0]), 0) < self.r["per_person"], "Laisse les autres : c’est assez pour cette marée")
        return now

    def reach(self, actor, token):
        """Commence à décrocher une nacre. Un coup reçu interrompt."""
        self._allowed(actor)
        need(token in self.visible(actor), "Il n’y a pas de nacre ici")
        need(self.truces.calm(actor, self.r["out_of_combat_s"]), "Impossible en combat")
        self.w.assign(self.channel, actor, (token, self.w.now + self.r["gather_s"] * SECOND))

    def gather(self, actor):
        now = self._allowed(actor)
        token, end = self.channel.get(actor, (None, 0))
        need(token in self.visible(actor), "Il n’y a plus de nacre ici")
        need(self.w.now >= end - 1e-9, "Elle ne s’est pas encore décrochée")
        need(self.truces.fighting.get(actor, -9) < end - self.r["gather_s"] * SECOND, "Le combat t’a interrompu")
        self.w.assign(self.nests, token, None)
        self.w.assign(self.channel, actor, None)
        self._take(actor, now[0], self.pouch(actor))

    # -- récolte en barque ------------------------------------------------------
    def _aboard(self, who):
        now = self._allowed(who, self.r["boat_zone_ids"])
        need(self.truces.calm(who, self.r["out_of_combat_s"]), "Impossible en combat")
        return now

    def row(self, actor):
        now = self._aboard(actor)
        need(actor not in self.boats or self.boats[actor][:2] != now, "Ta perche est déjà à l’eau")
        self.w.assign(self.boats, actor, (*now, self.w.now + self.r["boat_min"] / 60))

    def haul(self, actor):
        now = self._aboard(actor)
        n, k, end = self.boats.get(actor, (0, 0, 0))
        need((n, k) == now, "Tu n’as pas de perche à l’eau")
        need(self.w.now >= end - 1e-9, "Laisse-lui le temps de venir")
        self.w.assign(self.boats, actor, None)
        if self.stock.get(now, 0) < 1:
            return False                           # la mer n'a plus rien à donner cette fois
        self.w.assign(self.stock, now, self.stock[now] - 1)
        self._take(actor, now[0], actor)           # la barque rentre au port : rien à risquer
        return True

    def _take(self, who, tide, holder):
        mine = (self.account(who), tide)
        self.w.assign(self.taken, mine, self.taken.get(mine, 0) + 1)
        self.w.move(None, holder, self.r["item_id"], 1, "tide")
        self.w.put(self, "found", self.found + 1)

    # -- risque -------------------------------------------------------------------
    def pouch(self, who):
        """Bourse non mise à l'abri : elle se perd entre joueurs consentants."""
        return "p:" + who[2:]

    def bank(self, who):
        """Le serveur met la bourse à l'abri quand la personne quitte les toits."""
        need(self.truces.entered.get(who, (None,))[0] != self.r["zone_id"], "Quitte d’abord les toits")
        qty = self.w.count(self.pouch(who), self.r["item_id"])
        if qty:
            self.w.move(self.pouch(who), who, self.r["item_id"], qty, "tide_bank")
        return qty

    def defeated(self, loser, winner=None):
        """Défaite sur les toits : une nacre change de bourse, ou retourne à la mer."""
        if not self.w.count(self.pouch(loser), self.r["item_id"]):
            return
        fair = winner is not None and self.truces.may_hurt(winner, loser)
        self.w.move(self.pouch(loser), self.pouch(winner) if fair else None, self.r["item_id"], 1, "tide_loss")

    def lisane(self, who):
        """Les trois nacres de l'histoire : liées, une seule fois par personnage, l'année un seulement."""
        need(self.w.now < 365 * DAY, "La porte est fermée")
        need(not self.told.get(who), "Contrelise t’a déjà donné les tiennes")
        self.w.assign(self.told, who, self.r["story_qty"])
        self.w.move(None, who, self.r["story_item"], self.r["story_qty"], "story")

    def audit(self):
        made = self.w.born[self.r["item_id"]]
        bad = []
        if made != self.found or self.found > sum(self.opened.values()):
            bad.append("nacre créée hors marée")
        if any(v > self.r["per_person"] for v in self.taken.values()):
            bad.append("limite de nacres dépassée")
        return bad


class Wardrobe:
    """Apparences du calendrier et montures de l'histoire."""

    def __init__(self, world, herd):
        self.w, self.herd = world, herd
        self.days, self.given, self.mounts = {}, {}, {}

    def attended(self, who, event_id):
        """Le serveur constate une participation. Rend l'apparence gagnée, s'il y en a une."""
        event = self.w.rules.events.get(event_id)
        day = int(self.w.now // DAY)
        year, today = day // 365, day % 365 + 1
        need(event is not None and event["start_day"] <= today <= event["end_day"], "Cet événement n’a pas lieu aujourd’hui")
        key = (who, event_id, year)
        days = self.days.get(key, frozenset()) | {day}
        self.w.assign(self.days, key, days)
        self.w.fact(who, "event", "%s:%d" % (event_id, day))
        for skin in self.w.rules.skins.values():
            s = skin["source"]
            if s["kind"] == "event" and s["event_id"] == event_id and len(days) >= s["days"] and not self.given.get((who, skin["id"])) and (year == 0 or not s["first_year_only"]):
                self.w.assign(self.given, (who, skin["id"]), True)
                self.w.move(None, who, skin["id"], 1, "event")
                return skin["id"]
        return None

    def story_mount(self, who, reward_id):
        """Récompense spéciale d'une quête : une monture ordinaire, liée, une seule fois."""
        row = self.w.rules.story_mounts.get(reward_id)
        need(row is not None, "Récompense inconnue")
        need((who, reward_id) not in self.mounts, "Il t’a déjà suivi")
        a = self.herd.follow(who, row["family"], row["coat"], row["name"])
        self.w.assign(self.mounts, (who, reward_id), a.id)
        return a.id


class Trails:
    """Quatre montures uniques par an : une piste ouverte à tous, puis un tirage vérifiable."""

    def __init__(self, world, herd, secret):
        self.w, self.herd, self.r, self.secret = world, herd, world.rules.rarities["rules"], secret
        self.account = lambda who: who             # posé par le serveur : personnage -> compte
        self.steps = {}                            # (compte, piste) -> (étape, heure)
        self.entrants = {}                         # piste -> {compte: personnage}
        self.published = {}                        # piste -> engagement, puis résultat

    def _key(self, uid):
        """Secret propre à une piste : révéler l'un ne révèle pas les autres."""
        return hmac.new(self.secret, ("trail|" + uid).encode(), hashlib.sha256).digest()

    def _open(self, uid):
        row = self.w.rules.uniques.get(uid)
        need(row is not None, "Piste inconnue")
        start = (row["open_day"] - 1) * DAY
        return row, start <= self.w.now < start + self.r["trail_h"], self.w.now >= start + self.r["trail_h"]

    def announce(self, uid):
        """Publie l'empreinte du secret avant que quiconque ne participe."""
        row, during, _ = self._open(uid)
        need(during, "Cette piste n’est pas ouverte")
        if uid not in self.published:
            self.w.assign(self.published, uid, {"commitment": hashlib.sha256(self._key(uid)).hexdigest()})
        return self.published[uid]["commitment"]

    def follow(self, who, uid, zone_id):
        """Le serveur constate une étape. Rend True quand la piste est finie."""
        row, during, _ = self._open(uid)
        need(during and uid in self.published, "Cette piste n’est pas ouverte")
        account = self.account(who)
        need(account not in self.entrants.get(uid, {}), "Tu as déjà fini cette piste")
        step, at = self.steps.get((account, uid), (0, -10 ** 6))
        need(row["trail_zone_ids"][step] == zone_id, "La piste ne passe pas ici")
        need(self.w.now - at >= self.r["trail_step_min_h"], "La trace suivante n’est pas encore fraîche")
        self.w.assign(self.steps, (account, uid), (step + 1, self.w.now))
        if step + 1 < len(row["trail_zone_ids"]):
            return False
        self.w.assign(self.entrants, uid, {**self.entrants.get(uid, {}), account: who})
        self.w.move(None, who, row["skin_id"], 1, "trail")
        self.w.fact(who, "trail", uid)
        return True

    def draw(self, uid):
        """Tire la personne que la monture choisit, et publie de quoi le vérifier."""
        row, _, after = self._open(uid)
        need(after and uid in self.published, "La piste n’est pas terminée")
        need("winner" not in self.published[uid], "Elle a déjà choisi")
        names = sorted(self.entrants.get(uid, {}))
        proof = {**self.published[uid], "secret": self._key(uid).hex(), "entrants": tuple(names), "winner": None}
        if names:
            proof["winner"] = names[draw_index(self._key(uid), uid, names)]
        self.w.assign(self.published, uid, proof)
        return proof

    def claim(self, actor, uid):
        """La personne choisie accueille la monture quand elle a de la place."""
        proof = self.published.get(uid, {})
        need(proof.get("winner") is not None and proof["winner"] == self.account(actor), "Elle a choisi quelqu’un d’autre")
        need(not any(a.unique == uid for a in self.herd.animals.values()), "Elle est déjà avec toi")
        row = self.w.rules.uniques[uid]
        a = self.herd.follow(actor, row["family"], ("%s_s1" % row["family"],) * 2, row["name"])
        a.unique = uid
        a.litters = self.w.rules.families[row["family"]]["litters_max"]      # unique : elle n'a pas de petits
        return a.id


def draw_index(key, uid, names):
    digest = hashlib.sha256("\n".join(names).encode()).hexdigest()
    return fair_index(key, "draw|%s|%s" % (uid, digest), len(names))


def verify(uid, proof):
    """Contrôle public d'un tirage : engagement tenu, liste annoncée, gagnant exact."""
    key, names = bytes.fromhex(proof["secret"]), list(proof["entrants"])
    if hashlib.sha256(key).hexdigest() != proof["commitment"] or names != sorted(set(names)):
        return False
    return proof["winner"] == (names[draw_index(key, uid, names)] if names else None)
