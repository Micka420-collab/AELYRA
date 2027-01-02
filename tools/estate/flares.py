"""Fusées de détresse : appeler des renforts devant un donjon.

La fusée se trouve en jeu. Elle quitte le sac quand on la tire et attend chez
« q:id » : quelqu'un arrive, elle est brûlée ; personne ne répond, elle revient.

Un appel ne doit pas servir de piège. Il ne se lance ni ne s'entend depuis un
endroit où l'on se bat entre joueurs, les personnes bloquées ne le voient pas,
et l'on lit avant de répondre le danger du donjon et ce qu'a fait des autres
la personne qui appelle. Entrer demande toujours l'accord de chacun.
"""
from .world import need


class Flares:
    def __init__(self, world, truces, expeditions, belt):
        self.w, self.truces, self.x, self.belt, self.r = world, truces, expeditions, belt, world.rules.falls["flare"]
        self.calls = {}                            # appel -> donjon, zone, fusée, réponses, renforts
        self.by = {}                               # qui appelle -> appel ouvert
        self.said = {}                             # qui répond -> appel
        self.fired = {}                            # compte -> heure du dernier tir
        self.came = {}                             # personnage -> heure du dernier voyage par la lumière
        self.runs = {}                             # expédition -> (qui a appelé, renforts)
        self.kept = {}                             # compte -> (expéditions menées avec des renforts, abandonnées avant la fin)
        self.helped = {}                           # compte -> comptes aidés à finir un donjon
        self.account = lambda who: who             # posés par Game
        self.blocked = lambda a, b: False

    def _zone(self, who):
        return self.truces.entered.get(who, (None,))[0]

    def _quiet(self, who):
        need(who not in self.x.inside, "Impossible depuis un donjon")
        need(self.belt._peaceful(who), "Impossible là où l’on se bat entre joueurs")
        need(self.truces.calm(who, self.r["calm_s"]), "Impossible en combat")

    def _live(self, qid):
        call = self.calls.get(qid)
        need(call is not None and self.w.now < call["until"], "Cette fusée s’est éteinte")
        return call

    def _seats(self, call):
        return self.x.ref.dungeons[call["dungeon"]]["group_max"] - len(self.x._party(call["who"]))

    # -- appeler --------------------------------------------------------------------
    def fire(self, actor, item_id, dungeon_id):
        tube, d = self.r["tubes"].get(item_id), self.x.ref.dungeons.get(dungeon_id)
        need(tube is not None and d is not None, "Demande mal formée")
        self._quiet(actor)
        need(self._zone(actor) in d["entrance_zone_ids"], "Tire-la devant l’entrée du donjon")
        need(self.x.rooms(dungeon_id) is not None, "La ville n’a pas encore décidé de ce qu’il y aurait ici")
        party = self.x._party(actor)
        need(not self.x.barred(dungeon_id, party), "Cette porte ne s’ouvrirait pas à ton groupe")
        need(len(party) < d["group_max"], "Ton groupe est déjà complet")
        need(not any(p in self.by for p in party), "Ton groupe a déjà une fusée au ciel")
        need(self.w.now - self.fired.get(self.account(actor), float("-inf")) >= self.r["every_min"] / 60 - 1e-9, "Laisse le ciel se vider un peu")
        need(self.w.count(actor, item_id) > 0, "Tu n’en as pas")
        qid = self.w.serial("q")
        self.w.move(actor, "q:" + qid, item_id, 1, "flare")
        self.w.assign(self.calls, qid, {"who": actor, "dungeon": dungeon_id, "zone": self._zone(actor), "item": item_id, "until": self.w.now + self.r["minutes"] / 60, "answers": (), "friends": (), "burnt": False})
        self.w.assign(self.by, actor, qid)
        self.w.assign(self.fired, self.account(actor), self.w.now)
        return qid

    def welcome(self, actor, who):
        """Accepte un renfort : il rejoint le groupe, et la fusée est brûlée pour de bon."""
        qid = self.by.get(actor)
        call = self._live(qid)
        need(who in call["answers"] and self.truces.party_of.get(who) is None and not self.blocked(actor, who), "Cette personne n’est plus disponible")
        need(self._seats(call) > 0, "Ton groupe est complet")
        party = self.truces.party_of.get(actor)
        if party is None:
            party = self.w.serial("p")
            self.w.assign(self.truces.party_of, actor, party)
        self.w.assign(self.truces.party_of, who, party)
        if not call["burnt"]:
            self.w.move("q:" + qid, None, call["item"], 1, "flare")
        self.w.assign(self.calls, qid, {**call, "answers": tuple(p for p in call["answers"] if p != who), "friends": (*call["friends"], who), "burnt": True})
        return party

    def douse(self, actor):
        """Éteint sa fusée."""
        need(actor in self.by, "Tu n’as pas de fusée au ciel")
        self._out(self.by[actor])

    # -- répondre --------------------------------------------------------------------
    def sky(self, who):
        """Fusées que cette personne voit, avec tout ce qu'il faut savoir avant de répondre."""
        out, here = [], self._zone(who)
        for qid, call in self.calls.items():
            tube, d = self.r["tubes"][call["item"]], self.x.ref.dungeons[call["dungeon"]]
            seen = tube["seen"] == "all" or here == call["zone"] or here is not None and self.w.rules.zones[here]["risk"] == "safe"
            if call["who"] == who or self.w.now >= call["until"] or not seen or self.blocked(who, call["who"]):
                continue
            party = self.x._party(call["who"])
            danger, missing = self.x.danger(call["dungeon"], party)
            led, left = self.kept.get(self.account(call["who"]), (0, 0))
            out.append({"id": qid, "who": call["who"], "dungeon": call["dungeon"], "zone": call["zone"], "until": call["until"], "carries": tube["carries"], "level": d["recommended_level"], "size": len(party), "seats": self._seats(call),
                        "danger": danger, "missing": missing, "barred": bool(self.x.barred(call["dungeon"], [who])), "paid": not self.x.locked(who, call["dungeon"]), "led": led, "abandoned": left})
        return out

    def answer(self, actor, qid):
        call = self._live(qid)
        need(any(row["id"] == qid for row in self.sky(actor)), "Cette fusée s’est éteinte")
        need(actor not in self.x.inside and actor not in self.by, "Impossible en ce moment")
        need(self.truces.party_of.get(actor) is None, "Quitte d’abord ton groupe")
        need(not self.x.barred(call["dungeon"], [actor]), "Cette porte ne s’ouvrirait pas pour toi")
        need(self._seats(call) > 0 and len(call["answers"]) < self.r["answers_max"], "Il y a déjà assez de monde")
        self.hush(actor)
        call = self.calls[qid]
        self.w.assign(self.calls, qid, {**call, "answers": (*call["answers"], actor)})
        self.w.assign(self.said, actor, qid)

    def hush(self, actor):
        """Retire sa réponse."""
        qid = self.said.get(actor)
        if qid in self.calls:
            call = self.calls[qid]
            self.w.assign(self.calls, qid, {**call, "answers": tuple(p for p in call["answers"] if p != actor)})
        self.w.assign(self.said, actor, None)

    def come(self, actor):
        """Rejoint la porte par la lumière d'un Pousse-soleil. Rend la zone où le serveur pose le personnage."""
        qid = self.said.get(actor)
        call = self._live(qid)
        need(actor in call["friends"] and self.truces.party_of.get(actor) == self.truces.party_of.get(call["who"]) is not None, "On ne t’attend pas encore")
        need(self.r["tubes"][call["item"]]["carries"], "Cette fusée montre le chemin, elle ne porte personne")
        self._quiet(actor)
        need(self._zone(actor) != call["zone"], "Tu y es déjà")
        need(self.w.now - self.came.get(actor, float("-inf")) >= self.r["come_every_min"] / 60 - 1e-9, "La lumière t’a déjà porté il y a peu")
        self.w.assign(self.came, actor, self.w.now)
        return call["zone"]

    # -- faits du serveur --------------------------------------------------------------
    def _out(self, qid):
        call = self.calls[qid]
        if not call["burnt"]:
            self.w.move("q:" + qid, call["who"], call["item"], 1, "flare_back")
        for p in (*call["answers"], *call["friends"]):
            if self.said.get(p) == qid:
                self.w.assign(self.said, p, None)
        self.w.assign(self.by, call["who"], None)
        self.w.assign(self.calls, qid, None)

    def crossed(self, who, zone_id):
        """Qui appelle reste devant la porte : partir éteint sa fusée."""
        qid = self.by.get(who)
        if qid is not None and self.calls[qid]["zone"] != zone_id:
            self.w.within(self._out, qid)

    def gone(self, who):
        """Déconnexion : ni appel, ni réponse."""
        if who in self.by:
            self.w.within(self._out, self.by[who])
        if who in self.said:
            self.w.within(self.hush, who)

    def sweep(self):
        for qid in [k for k, c in self.calls.items() if self.w.now >= c["until"]]:
            self.w.within(self._out, qid)

    # -- ce que devient l'appel --------------------------------------------------------
    def entered(self, run):
        """L'expédition commence : on retient qui avait appelé, et qui est venu."""
        for who in run.members:
            qid = self.by.get(who)
            if qid is not None:
                friends = tuple(p for p in self.calls[qid]["friends"] if p in run.members)
                if friends:
                    self.w.assign(self.runs, run.id, (who, friends))
                self._out(qid)
            elif who in self.said:
                self.hush(who)

    def _count(self, who, led, left):
        key = self.account(who)
        a, b = self.kept.get(key, (0, 0))
        self.w.assign(self.kept, key, (a + led, b + left))

    def left(self, run, who):
        """Quelqu'un sort. Si c'est la personne qui avait appelé, et que ses renforts y sont encore, cela se saura."""
        caller, friends = self.runs.get(run.id, (None, ()))
        if who == caller:
            if any(p in run.present for p in friends):
                self._count(who, 1, 1)
            self.w.assign(self.runs, run.id, None)

    def over(self, run, cleared):
        """L'expédition est finie, gagnée ou perdue."""
        caller, friends = self.runs.get(run.id, (None, ()))
        if caller is None:
            return
        self.w.assign(self.runs, run.id, None)
        self._count(caller, 1, 0)
        if cleared:
            for p in friends:
                if p in run.present and self.account(p) != self.account(caller):
                    key = self.account(p)
                    self.w.assign(self.helped, key, self.helped.get(key, frozenset()) | {self.account(caller)})

    def thanks(self, who):
        """Nombre de personnes différentes aidées, et titre mérité."""
        n = len(self.helped.get(self.account(who), ()))
        return {"rescues": n, "title": next((t["title"] for t in reversed(self.r["thanks"]) if n >= t["rescues"]), None)}
