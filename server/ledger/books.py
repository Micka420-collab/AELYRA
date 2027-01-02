"""Ce que le grand livre fait de chaque message du Royaume, sans réseau ni horloge : on lui dit l'heure et on lit ses réponses.

Trois sortes de messages changent quelque chose :
- `act`, la demande d'un joueur : `Game.do`, donc la liste fermée de `COMMANDS`, une seule fois par clé ;
- `fact`, ce qu'un serveur de zone a vu : la liste fermée `FACTS` ci-dessous, une seule fois par numéro ;
- `clock`, l'heure : envois de la banque, marées, votes, sceaux.

Une règle peut refuser : sa phrase va au joueur. Une panne inattendue ne sort jamais telle quelle : tout est défait, la
personne lit « erreur interne », l'équipe lit le reste.
"""
from hashlib import sha256
import hmac
import json
import math
import re
import time

from tools.combat.reference import RuleError
from tools.estate.game import CHECKS, COMMANDS, Game
from tools.estate.world import DATA, Refused, World, need
from tools.world.ronde import Ronde

from ..wire import Bad, Contract
from .town import Town
from .views import VIEWS, Board, Follower

HOUR = 3_600_000                                   # une heure du monde, en millisecondes
SEAL_H, SUMS_H = 1 / 12, 1 / 60                    # un sceau toutes les cinq minutes, un compte des soldes chaque minute
KEEP_DAYS = 3                                      # au-delà, une demande ou un fait renvoyé est refusé, jamais rejoué
REFUSALS = 64                                      # derniers refus gardés par personne : bien plus qu'un jeu n'en a en route à la fois
PERSON = re.compile(r"c:[A-Za-z0-9_-]{1,22}")      # comme `keys::good_who` du Royaume
LETTERS = {**CHECKS, "f": lambda v: type(v) in (int, float) and math.isfinite(v) and 0 <= v < 1e6,
           "w": lambda v: type(v) is str and PERSON.fullmatch(v) is not None, "p": lambda v: type(v) is list and len(v) <= 100 and all(LETTERS["w"](x) for x in v),
           "t": lambda v: type(v) is list and len(v) <= 40 and all(CHECKS["s"](x) for x in v), "v": lambda v: type(v) is list and len(v) <= 8,
           "m": lambda v: type(v) is dict and len(v) <= 100 and all(LETTERS["w"](p) and LETTERS["t"](items) for p, items in v.items())}
FACTS = {}                                         # genre -> (lettres, méthode, clé d'une vie ou None)


def fact(form, once=None):
    """Déclare un fait. `once` : ce qui ne doit arriver qu'une fois dans la vie d'un personnage, quel que soit son dossier."""
    def keep(method):
        FACTS[method.__name__.removeprefix("on_")] = (form, method, once)
        return method
    return keep


def fits(form, args):
    need_, letters = len(form.partition("/")[0]), form.replace("/", "")
    return need_ <= len(args) <= len(letters) and all(LETTERS[c](v) for c, v in zip(letters, args))


def clip(text, limit):
    """Coupe entre deux lettres, jamais au milieu."""
    raw = text.encode("utf-8", "replace")
    return raw[:limit].decode("utf-8", "ignore")


def plain(v, depth=6):
    """Valeur qu'un message sait porter."""
    if v is None or type(v) in (bool, int, float, str):
        return v
    if depth and isinstance(v, (list, tuple)):
        return [plain(x, depth - 1) for x in v]
    if depth and isinstance(v, (set, frozenset)):
        return sorted(plain(x, depth - 1) for x in v)
    if depth and isinstance(v, dict):
        return {str(k): plain(x, depth - 1) for k, x in v.items()}
    return clip(str(v), 200)


class Books:
    def __init__(self, contract=None, rules=None, seed=None, secret=None, folder=DATA, log=None):
        """`seed` rend une partie rejouable : pour les essais. Un vrai serveur donne seulement `secret`, ses 32 octets à lui."""
        self.c = contract or Contract()
        self.game = g = Game(rules, seed, secret)
        self.w, self.x = g.world, g.expeditions
        self.town = Town(self.w, self.x, folder)
        self.ronde = Ronde.load(folder / "world" / "ronde.json")
        self.secret = secret or b""
        self.log = log or (lambda kind, **row: None)
        self.attested = frozenset(json.loads((folder / "network.json").read_text("utf-8"))["attested"])
        self.boot = self.w._serial = int(time.time() * 1000)   # une vente ou un donjon ne reprend jamais le nom d'un d'avant l'arrêt
        self.opened = None                         # heure d'ouverture du monde, donnée par le Royaume
        self.stopped = ""                          # raison pour laquelle plus rien ne s'écrit
        self.away = ""                             # raison pour laquelle le Royaume ne veut pas de ce livre-ci
        self.out = []                              # messages pour le Royaume, déjà écrits, dans l'ordre

        self.sheets = {}                           # personnage -> {"class_id", "level"}, dit par la zone
        self.names, self.accounts = {}, {}         # ce que le Royaume sait d'un passeport
        self.folk = {}                             # compte, sous son pseudonyme -> ses personnages connus
        self.days = {}                             # personnage -> dernier jour où on l'a vu
        self.present = set()                       # personnages dans le monde en ce moment
        self.told = {}                             # personnage -> derniers liens envoyés au Royaume
        self.noted = {}                            # personnage -> origine d'un fait -> (numéro, jour, réponse)
        self.turned = {}                           # personnage -> clé -> réponse, pour ses derniers refus
        self.within = {}                           # personnage -> donjon où on l'a vu
        self.live, self.ended = set(), set()       # donjons annoncés ; ceux dont la fin a été dite
        self.board, self.follower, self.kept = Board(g.market), Follower(self.w), {}
        self.near = None                           # équipiers proches, dits par la zone pendant une commande faite sur place
        self.topics = {}                           # sujet -> dernière valeur diffusée
        self.count = dict.fromkeys(("acts", "facts", "asks", "refused", "errors", "again"), 0)
        self.day, self.sealed_h, self.summed_h, self.proved = -1, 0.0, 0.0, 0

        self.x.sheet = lambda who: self.sheets.get(who) or need(False, "La zone n’a pas encore présenté ce personnage")
        g.kitchen.near = lambda a, b, metres: self.near is not None and b in self.near
        g.tides.near = lambda who, anchor, metres: self.near is not None      # la zone a mesuré la distance avant de transmettre
        g.trails.account = self.pseudonym
        g.voice.folk = lambda who: self.folk.get(self.pseudonym(who)) or (who,)

    # -- messages --------------------------------------------------------------------
    def hear(self, name, m):
        """Traite un message du Royaume. Les réponses s'ajoutent à `out`."""
        getattr(self, "_" + name)(**m)

    def drain(self):
        out, self.out = self.out, []
        return out

    def say(self, name, **fields):
        """Un message qui ne s'écrit pas se signale et se jette : il ne coupe pas le fil de toute la ville."""
        try:
            self.out.append(self.c.encode("ledger_up", name, fields))
            return True
        except Bad as e:
            self.count["errors"] += 1
            self.log("message impossible", name=name, why=str(e))
            return False

    def _hello(self, contract, server_ms, opened_ms):
        if contract != self.c.hash:
            raise Bad("le Royaume parle une autre version du contrat")
        self.opened = opened_ms
        self._advance(server_ms)
        self.say("here", contract=self.c.hash, boot=self.boot)
        self.present.clear()
        self.told.clear()
        self.ended.clear()                         # la dernière annonce s'est peut-être perdue avec le lien
        for run in self.x.runs.values():
            self._tell_run(run, False)
        for topic, value in self.topics.items():
            self.say("world", topic=topic, value=value)
        self._work(server_ms)

    def _away(self, why):
        self.away = why

    def _act(self, n, who, key, command, args, recall):
        """Une réponse ne change plus. Une demande faite le redit, même quand rien de neuf n'est permis. Une demande refusée le
        reste : sa copie, partie avant que la personne lise « refusé », pourrait sinon passer un instant plus tard."""
        self.count["acts"] += 1
        known = key in self.w.done.get(World.day_of(key), {}).get(who, {})
        turned, blame = self.turned.setdefault(who, {}), command == "voice.report"
        if known or not (recall or self.stopped or key in turned):
            answer = self._try(command, lambda: self._report(key, who, *args) if blame else self.game.do(key, who, command, *args))
            if not (blame and known):              # l'équipe a déjà été prévenue de ce signalement
                self._after(command, who, args, answer)
            if blame and answer[0]:                # le Royaume note ce qui est neuf ; « c'était le cinquième » ne sort pas d'ici
                answer = (True, not known, "")
        else:
            far = "Tu ne l’as pas entendue récemment" if blame else "Entre d’abord dans le monde."
            answer = turned.get(key) or (False, None, far if recall else "Le comptoir est fermé un moment, pour vérification.")
        if not (answer[0] or known):
            turned[key] = answer
            if len(turned) > REFUSALS:
                del turned[next(iter(turned))]
        self._did(n, answer)

    def _report(self, key, who, speaker=None, at_ms=0, *_):
        """Le Royaume a vérifié le reçu du relais vocal : cette voix a bien été envoyée à cette personne, à cette heure. La règle
        le lit comme sa propre note, puis tout est oublié : personne ne tient la liste de qui a entendu qui."""
        heard = self.game.voice.heard
        if type(speaker) is str and type(at_ms) is int:
            heard[who] = {speaker: min(self.w.now, (at_ms - self.opened) / HOUR)}
        try:
            return self.game.do(key, who, "voice.report", speaker)
        finally:
            heard.pop(who, None)

    def _ask(self, n, who, view, args):
        self.count["asks"] += 1

        def read():
            form, method = VIEWS.get(view) or need(False, "Page inconnue")
            need(fits(form, args), "Demande mal formée")
            return method(self, who, *args)
        self._did(n, self._try(view, read))

    def _fact(self, n, id, who, kind, args):
        """Un fait est renvoyé tant qu'il n'a pas de réponse. Chaque zone les numérote et n'en a qu'un en route par personne :
        le dernier numéro et sa réponse suffisent donc pour ne jamais compter deux fois."""
        if self.stopped:
            return                                 # sans réponse, la zone le garde et le renverra
        day, origin, number = self._number(id)
        last, today = self.noted.get(who, {}).get(origin), int(self.w.now // 24)
        if day is None or not today - KEEP_DAYS <= day <= today + 1:
            answer = (False, None, "Fait sans date valable")
        elif last and number <= last[0]:
            self.count["again"] += 1
            answer = last[2] if number == last[0] else (True, None, "")
        else:
            self.count["facts"] += 1
            errors = self.count["errors"]
            answer = self._try("fait " + kind, lambda: self._apply(id, who, kind, args))
            if self.count["errors"] > errors:
                self.log("fait perdu", id=id, who=who, fact=kind, args=args)     # la zone ne le renverra pas : à reprendre à la main
            self.noted.setdefault(who, {})[origin] = (number, day, answer)
            self._after(kind, who, args, answer)
        self._did(n, answer)

    @staticmethod
    def _number(text):
        """« jour:f:zone:démarrage:numéro » : sa date permet de l'oublier, son origine de le reconnaître."""
        parts = text.split(":")
        if len(parts) != 5 or parts[1] != "f" or not text.isascii() or not parts[0].isdigit() or not parts[4].isalnum():
            return None, "", 0
        return int(parts[0]), parts[2] + ":" + parts[3], int(parts[4], 36)

    def _apply(self, id, who, kind, args):
        form, method, once = FACTS.get(kind) or need(False, "Fait inconnu")
        need(fits(form, args), "Fait mal formé")
        if once:
            key = once(self, *args)
            paid = self.w.done.get(None, {}).get(who, {}).get(key)
            # Un dossier revenu en arrière peut finir la même quête par un autre chemin : la première fois compte seule.
            return paid[1] if paid else self.w.run(key, who, lambda actor, *a: method(self, actor, *a), *args)
        if kind == "do":
            return self.on_do(id, who, *args)      # `Game.do` ouvre lui-même la transaction
        return self.w.apply(method, self, who, *args)

    def _party(self, who, party):
        self.game.truces.set_party(who, party or None)

    def _online(self, who, name, account):
        self.names[who], known = name, self.accounts.get(who) == account
        if not known:
            self.folk.get(self.pseudonym(who), set()).discard(who)
            self.accounts[who] = account
            self.folk.setdefault(self.pseudonym(who), set()).add(who)
        self.w.levels.setdefault(who, 1)
        self.days[who] = int(self.w.now // 24)
        guild = self.game.guilds.of.get(who)
        for holder in (who, guild and "g:" + guild):
            if holder:
                self._try("garde", lambda holder=holder: self.w.apply(self.game.bank.keep, holder))
        self.told.pop(who, None)
        self._tell_ties(who)
        self._tell_shut(who)
        if not known:                              # coupée ou bloquée avant qu'on sache son compte : le Royaume ne compare que des comptes
            v = self.game.voice
            for me in {me for table in (v.muted, v.blocked) for me, listed in table.items() if who in listed}:
                self._tell_account(me)

    def _place(self, who, region, run):
        """Où se trouve cette personne, vu du Royaume. Sortir d'un donjon à pied termine l'expédition pour elle ; une panne, non."""
        if region:
            self.present.add(who)
            if run:
                self.within[who] = run
            elif self.within.pop(who, None):
                self._try("sortie", lambda: self.w.apply(self._walk_out, who))
        else:
            self.present.discard(who)

    def _quiet(self, who, hours):
        """Décision d'une personne de l'équipe sur une voix. Elle lit dans son journal que c'est fait, ou pourquoi non."""
        if who not in self.accounts:
            return self.say("alarm", text="Voix de %s : personnage inconnu, rien n’a changé." % who)
        ok, _, why = self._try("voix", lambda: self.w.apply(self.game.voice.decide, who, hours))
        self._tell_account(self.pseudonym(who))
        self.say("alarm", text="Voix de %s : %s." % (who, why if not ok else "coupée autour d’elle pour %d h" % hours if hours else "rendue"))

    def _clock(self, server_ms):
        self._advance(server_ms)
        self._work(server_ms)

    # -- réponses ----------------------------------------------------------------------
    def _did(self, n, answer):
        ok, result, why = answer
        try:
            self.out.append(self.c.encode("ledger_up", "did", {"n": n, "ok": ok, "result": result, "why": why}))
        except Bad:                                # c'est fait, mais le résultat ne tient pas dans un message
            self.log("réponse trop longue", n=n)
            self.say("did", n=n, ok=ok, result=None, why=why)

    def _try(self, what, job):
        """Exécute, et rend (réussi, résultat, raison). Rien d'inattendu ne remonte plus haut."""
        try:
            return True, plain(job()), ""
        except (Refused, RuleError) as e:
            self.count["refused"] += 1
            return False, None, clip(str(e), 240)
        except Exception as e:                     # une panne : la transaction est défaite, la suite continue
            self.count["errors"] += 1
            self.log("panne", what=what, error=type(e).__name__, text=clip(str(e), 400))
            self.say("alarm", text=clip("Le grand livre a refusé « %s » par erreur : %s" % (what, type(e).__name__), 400))
            return False, None, "Erreur interne. Rien n’a changé."

    # -- suites d'un changement ------------------------------------------------------------
    def _after(self, what, who, args, answer):
        """Prévient le Royaume de ce qu'un changement réussi modifie ailleurs."""
        ok, result, _ = answer
        if not ok:
            return
        if what == "do":                           # la commande que la zone a transmise
            what, args = args[0], args[1]
        g = self.game
        if what.startswith("guild.") or what == "truce.damage":
            for p in {who, *(a for a in args if type(a) is str and a in self.names)}:
                self._tell_ties(p)
        elif what == "voice.set":
            self._tell_shut(who)
        elif what in ("voice.mute", "voice.block"):
            self._tell_account(self.pseudonym(who))
        elif what == "voice.report" and result:
            self._tell_account(self.pseudonym(args[0]))
            self.say("alarm", text="Voix de %s coupée autour d’elle pour %d h, après des signalements sans lien entre eux. Une personne doit relire." % (args[0], g.voice.r["silence_h"]))
        elif what.startswith("market.sell_"):
            self.board.touch(result)
        elif what in ("market.buy", "market.cancel"):
            self.board.touch(args[0])
        elif what == "dungeon.enter":
            self._tell_run(self.x.runs[result], True)
        elif what in ("dungeon.leave", "settle", "zone"):      # quitter la zone de l'entrée fait aussi quitter le donjon
            for rid in [rid for rid in self.live if self.x.runs[rid].over is not None]:
                self._tell_run(self.x.runs[rid], False)
        elif what.startswith("tide."):
            self._topic("tide", self._nests())
        elif what in ("works.give", "quest"):
            self._news(g)

    def lately(self, name, seconds, job):
        """Une lecture coûteuse se refait au plus toutes les `seconds` : la demander en boucle ne ralentit personne."""
        at, value = self.kept.get(name, (-math.inf, None))
        if self.w.now - at >= seconds / 3600:
            value = job()
            self.kept[name] = (self.w.now, value)
        return value

    def _ms(self, hour):
        return self.opened + int(hour * HOUR) if hour is not None else 0

    def _tell_ties(self, who):
        g = self.game
        guild = g.guilds.of.get(who)
        opened = [self._ms(g.truces.open.get((who, scope))) for scope in ("party", "guild")]
        ties = {"guild": "g:" + guild if guild else "", "party_open_ms": opened[0], "guild_open_ms": opened[1]}
        if self.told.get(who) != ties:
            self.told[who] = ties
            self.say("ties", who=who, **ties)

    def _tell_shut(self, who):
        """Les comptes que cette personne n'entend pas, et ce qu'il faut savoir de sa voix : ouverte ou non, aux adversaires, coupée
        jusqu'à quand."""
        v, me = self.game.voice, self.pseudonym(who)
        lists = {name: sorted({self.accounts[p] for p in table.get(me, ()) if p in self.accounts}) for name, table in (("muted", v.muted), ("blocked", v.blocked))}
        self.say("shut", who=who, **lists, voice=who in v.on, foes=who in v.foes, silent_ms=self._ms(v.silenced.get(me)))

    def _tell_account(self, me):
        """Une voix coupée ou rendue, une personne que l'on coupe ou bloque : cela vaut pour tous les personnages du compte."""
        for p in sorted(self.folk.get(me, ())):
            self._tell_shut(p)

    def _tell_run(self, run, fresh):
        if run.over is None or fresh:
            self.live.add(run.id)
            self.say("run", run=run.id, dungeon=run.dungeon, members=sorted(run.present), fresh=fresh)
        elif run.id not in self.ended:
            self.live.discard(run.id)
            self.ended.add(run.id)
            self.say("over", run=run.id)

    def _topic(self, topic, value):
        value = plain(value)
        if self.topics.get(topic) != value:
            self.topics[topic] = value
            self.say("world", topic=topic, value=value)

    def pseudonym(self, who):
        """Compte d'un personnage, sans le nommer : la preuve d'un tirage est publique, le compte de quelqu'un ne l'est pas."""
        account = self.accounts.get(who, who)
        return "a:" + hmac.new(self.secret, b"compte|" + account.encode(), sha256).hexdigest()[:20]

    # -- faits d'un serveur de zone -----------------------------------------------------------
    @fact("si")
    def on_sheet(self, who, class_id, level):
        """Classe et niveau, présentés à chaque arrivée et à chaque progrès."""
        need(class_id in self.x.ref.classes and 1 <= level <= 100, "Fiche invalide")
        self.w.assign(self.sheets, who, {"class_id": class_id, "level": level})
        self.w.assign(self.w.levels, who, level)

    @fact("sb")
    def on_zone(self, who, zone_id, confirmed):
        """Entrée dans une zone. Le Royaume a vérifié qu'elle est bien dans la région où vit cette personne."""
        self.game.truces.enter(who, zone_id, confirmed)
        if zone_id != self.game.tides.r["zone_id"]:
            self.game.tides.bank(who)              # quitter les toits met les nacres à l'abri

    @fact("b")
    def on_struck(self, who, gave):
        """Un coup donné, ou reçu, met cette personne en combat. La zone le redit toutes les quelques secondes, pas à chaque coup."""
        self.game.truces.struck(*((who, None) if gave else (None, who)))

    @fact("ss/f")
    def on_slain(self, who, creature_id, instance, seconds=None):
        """Une créature vaincue paie une fois chaque personne qui l'a combattue. `instance` est daté, comme un fait. `seconds` :
        temps de combat de cette personne depuis sa dernière prise, pour l'usure."""
        need(World.day_of(instance) is not None, "Créature sans date")
        gold, items = self.game.hunt.slain(who, self.x.sheet(who)["class_id"], creature_id, instance, seconds)
        return {"gold": gold, "items": items}

    @fact("si")
    def on_gather(self, who, item_id, qty):
        return self.game.hunt.gather(who, item_id, qty)

    @fact("")
    def on_fell(self, who):
        """À terre hors d'un donjon. Dans un donjon, `settle` compte déjà la défaite."""
        self.game.hunt.fell(who)

    @fact("s/it", once=lambda self, quest_id, *_: self.town.quests[quest_id]["reward_key"] if quest_id in self.town.quests else need(False, "Quête inconnue"))
    def on_quest(self, who, quest_id, variant=-1, picks=()):
        found = self.town.finish(who, quest_id, variant, picks)
        self.game.hunt.served(who)
        gift = self.town.quests[quest_id]["special_reward"]
        if gift in self.w.rules.story_mounts:
            found["mount"] = self.game.wardrobe.story_mount(who, gift)
        if quest_id == self.game.tides.r["story_quest_id"] and self.w.now < 365 * 24:
            self.game.tides.lisane(who)
        return found

    @fact("si")
    def on_mission(self, who, mission_id, size):
        return self.game.missions.finish(who, mission_id, size)

    @fact("ss")
    def on_vote(self, who, choice_id, option):
        self.town.vote(who, choice_id, option)

    @fact("s")
    def on_prepare(self, who, choice_id):
        self.town.prepare(who, choice_id)

    @fact("ss")
    def on_trail(self, who, uid, zone_id):
        return self.game.trails.follow(who, uid, zone_id)

    @fact("s")
    def on_event(self, who, event_id):
        return self.game.wardrobe.attended(who, event_id)

    @fact("sf")
    def on_ride(self, who, aid, hours):
        need(hours <= 24, "Durée impossible")
        self.game.herd.rode(who, aid, hours)

    @fact("ssi")
    def on_lived(self, who, aid, deed, count):
        self.game.herd.mine(who, aid)
        self.game.herd.lived(aid, deed, count)

    @fact("/w")
    def on_defeat(self, who, winner=None):
        """Défaite sur les toits de Halmyre : une nacre change de bourse."""
        self.game.tides.defeated(who, winner)

    @fact("sspf")
    def on_victory(self, who, encounter, boss, members, seconds):
        need(who in members, "Relevé invalide")
        return self.game.guilds.record_victory(encounter, boss, members, seconds)

    @fact("sv/p")
    def on_do(self, id, who, command, args, near=()):
        """Commande d'un joueur qui dépend d'un lieu : la zone l'a vu au bon endroit, avec qui, et la transmet."""
        need(command in self.attested, "Cette commande ne passe pas par une zone")
        self.near = frozenset(near)
        try:
            return self.game.do(id, who, command, *args)
        finally:
            self.near = None

    # -- repas, fioles et sablier, hors donjon ------------------------------------------------------
    def _effects(self, who):
        """Ce que le repas et la garde changent, en facteurs : les règles les calculent, la zone les multiplie à ses statistiques."""
        return self.game.prepare(who, dict.fromkeys(self.game.kitchen.effects(who), 1.0))

    @fact("")
    def on_belt(self, who):
        """À demander quand un combat commence : ce que cette personne porte vraiment ici, et ses effets du moment."""
        return {**self.game.belt.carried(who), "effects": self._effects(who)}

    @fact("s")
    def on_drank(self, who, item_id):
        self.game.belt.drank(who, item_id)

    @fact("")
    def on_stirred(self, who):
        """A bougé pendant que son sablier coulait : le retour s'annule."""
        self.game.belt.stirred(who)

    @fact("i")
    def on_offer(self, who, chapter):
        """Soignerude donne sa dose de la semaine. `chapter` : dernier chapitre fini, selon le dossier."""
        self.game.belt.offer(who, chapter)

    # -- donjons --------------------------------------------------------------------------------
    def _run(self, who, rid):
        need(self.x.inside.get(who) == rid and rid in self.x.runs, "Cette personne n’est pas de cette expédition")
        return self.x.runs[rid]

    @fact("s")
    def on_fight(self, who, rid):
        """Le combat suivant : ce que la zone doit créer. Si le précédent est resté sans issue, son serveur est mort : il n'a pas eu
        lieu, et rien de ce qu'on y portait n'a été bu. `effects` : ce que le repas et la garde changent à chacun."""
        run = self._run(who, rid)
        if run.fight is not None:
            self.w.touch(run)
            for p, items in sorted(run.belts.items()):
                self.x.belt.unpack(self.x.holder(run), p, items, ())
            run.fight, run.belts = None, {}
        found = self.x.begin(rid, True)
        return {**found, "effects": {p: self._effects(p) for p in found["players"]}}

    @fact("ssbfp/m")
    def on_settle(self, who, rid, fight_id, won, seconds, present, drunk=None):
        """L'issue d'un combat. `present` : les corps qui s'y trouvaient. Être ailleurs ne paie pas, mais on peut revenir. `drunk` :
        ce que chacun a bu de sa ceinture, {personnage: [objets]}, à dire dès que quelqu'un en portait une, même si rien n'a été bu."""
        run = self._run(who, rid)
        here = run.present & frozenset(present)
        need(who in here, "Relevé invalide")
        away, boss = run.present - here, [r["creature_id"] for r in run.rooms[run.index]["spawn"]]
        self.w.touch(run)
        run.present = here
        found = self.x.settle(rid, fight_id, won, seconds, drunk)
        if run.over is None:
            run.present = here | away
        for p in away if run.over else ():
            self.w.assign(self.x.inside, p, None)
        for creature_id in boss if won and seconds > 0 else ():
            if self.w.rules.creatures[creature_id]["disposition"] in ("boss", "raid"):
                self.game.guilds.record_victory("%s:%s" % (rid, fight_id), creature_id, sorted(here), seconds)
                break
        return {"over": run.over, "next": run.index, "loot": {p: {"gold": g, "items": i} for p, (g, i) in found.items()}}

    def _walk_out(self, who):
        run = self.x.runs.get(self.x.inside.get(who))
        if run is not None:
            self.x.moved(who, None)                # aucune zone : dehors, même si les autres se battent encore
            self._tell_run(run, False)

    # -- horloge --------------------------------------------------------------------------------
    def _advance(self, server_ms):
        hours = (server_ms - self.opened) / HOUR - self.w.now
        if hours > 0:
            self.w.advance(hours)

    def _work(self, server_ms):
        """Ce que le serveur fait de lui-même. Chaque tâche échoue seule."""
        if self.stopped:
            return
        g, w = self.game, self.w
        jobs = [("envois", lambda: w.apply(g.bank.deliver)), ("croisements", lambda: self._crossings(server_ms / 1000)), ("marée", self._tide),
                ("pistes", self._trails), ("chantier", self._works), ("votes", self.town.close), ("nouvelles", lambda: self._news(g))]
        today = int(w.now // 24)
        if today != self.day:
            self.day = today
            jobs.append(("ménage", self._tidy))
        if w.now - self.sealed_h >= SEAL_H:
            self.sealed_h = w.now
            jobs.append(("sceau", w.seal))
        jobs.append(("contrôle", self._prove))
        for name, job in jobs:
            self._try(name, job)

    def _crossings(self, now_s):
        """Quand deux villes se croisent, leurs marchés se touchent : même table que la carte et que le Royaume."""
        for m in self.ronde.meetings(now_s, now_s + 1):
            until = (m.end * 1000 - self.opened) / HOUR
            if until > self.w.now and not self.game.cities.touching(m.a, m.b):
                self.w.apply(self.game.cities.meet, m.a, m.b, until)

    def _active(self, days, level=1):
        limit = self.w.now // 24 - days
        return sum(day > limit and self.w.levels.get(who, 1) >= level for who, day in self.days.items())

    def _tide(self):
        t = self.game.tides
        now = t.water()
        if now is not None and now not in t.opened:
            t.active = self._active(t.r["every_days"], t.r["min_level"])
            self.w.apply(t.rise)
        self._topic("tide", self._nests())

    def _nests(self):
        """Nids en place, pour les serveurs de zone : eux seuls disent à un joueur ceux qui sont à sa portée."""
        t = self.game.tides
        now = t.water()
        return {"water": now, "nests": [[token, anchor] for token, (n, k, anchor) in t.nests.items() if (n, k) == now]}

    def _trails(self):
        t = self.game.trails
        for uid in self.w.rules.uniques:
            _, during, after = t._open(uid)
            if during and uid not in t.published:
                self.w.apply(t.announce, uid)
            elif after and uid in t.published and "winner" not in t.published[uid]:
                self.w.apply(t.draw, uid)
        if t.published:
            self._topic("trails", t.published)

    def _works(self):
        p = self.game.works.current()
        if p is not None and p["id"] not in self.game.works.goal:
            self.w.apply(self.game.works.open, self._active(30))

    def _news(self, g):
        p = g.works.current()
        if p is not None and p["id"] in g.works.goal:
            self._topic("works", {"id": p["id"], "goal": g.works.goal[p["id"]], "raised": g.works.raised.get(p["id"], 0)})
        self._topic("story", self.town.public())

    def _tidy(self):
        """Une fois par jour : ce qui ne peut plus resservir s'oublie, pour tourner des mois sans grossir."""
        w, old = self.w, int(self.w.now // 24) - KEEP_DAYS
        w.forget(KEEP_DAYS)
        w.apply(self.game.voice.forget)
        self.follower.catch_up()
        gone = w.archive(30)                       # à ranger ailleurs le jour où l'on gardera quelque chose
        self.follower.shorter(len(gone["rows"]))
        self.log("archive", rows=len(gone["rows"]), seal=gone["seals"][-1][1])
        self.kept.clear()
        self.turned = {who: rows for who, rows in self.turned.items() if rows and who in self.present}
        for who, rows in list(self.noted.items()):
            self.noted[who] = rows = {o: r for o, r in rows.items() if r[1] >= old}
            if not rows:
                del self.noted[who]
        claims = self.x.ledger.claims
        for key in [k for k in claims if k[0].startswith("w:") and (World.day_of(k[0][2:]) or 0) < old]:
            del claims[key]
        for rid in [r for r, run in self.x.runs.items() if run.over is not None and w.now - run.at > 24 * KEEP_DAYS]:
            del self.x.runs[rid]
            self.ended.discard(rid)
        watched = self.game.bank.signals()
        if watched:
            self.log("à regarder", accounts=watched)    # reste ici : ni les zones ni les joueurs ne doivent le savoir

    def _prove(self):
        """Relit le journal scellé, un morceau par battement, et compte tout l'or chaque minute. Au moindre écart, plus rien ne s'écrit."""
        w, bad = self.w, []
        if len(w.seals) > 1:
            at = self.proved % (len(w.seals) - 1)
            (a, mark), (b, after) = w.seals[at], w.seals[at + 1]
            self.proved = at + 1
            if World._hash(w.log[a:b], mark) != after:
                bad.append("journal modifié après coup")
        if w.now - self.summed_h >= SUMS_H:
            self.summed_h = w.now
            bad += self.sums() + self.game.tides.audit()
        if bad:
            self.stopped = " ; ".join(bad)
            self.log("arrêt", why=self.stopped)
            self.say("alarm", text=clip("Le grand livre ne s’écrit plus : " + self.stopped, 400))

    def sums(self):
        """Les invariants de `World.audit`, sans relire tout le journal : l'or et les objets se retrouvent tous."""
        w, held, bad = self.w, {}, []
        if sum(w.gold.values()) != w.minted - w.burned or min(w.gold.values(), default=0) < 0:
            bad.append("or créé ou perdu hors journal")
        for (_, item_id), qty in w.items.items():
            held[item_id] = held.get(item_id, 0) + qty
        if min(w.items.values(), default=0) < 0 or any(held.get(i, 0) != w.made.get(i, 0) for i in {*held, *w.made}):
            bad.append("objet doublé ou perdu")
        return bad


__all__ = ["Books", "COMMANDS", "FACTS"]
