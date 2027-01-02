"""Porte d'entrée : la seule liste d'actions qu'un client peut demander.

Tout le reste (récompenses, voyages, victoires, zones, groupes, niveaux) est
constaté par le serveur et n'a pas de commande ici.
"""
from functools import lru_cache
from hashlib import sha256
from secrets import token_bytes

from ..combat import temper
from ..combat.dice import Dice
from ..combat.reference import Reference
from .bank import Bank
from .barter import Barter
from .belt import Belt
from .careful import Careful
from .cities import Cities
from .evolution import Evolution
from .expedition import Expeditions
from .falls import Falls
from .feast import Feast
from .flares import Flares
from .forge import Forge
from .guild import Guilds
from .herd import Herd
from .housing import Estates
from .hunt import Hunt
from .keepsakes import Keepsakes
from .kitchen import Kitchen
from .lost import Lost
from .market import Market
from .missions import Missions
from .orders import Orders
from .outfits import Outfits
from .rarity import Tides, Trails, Wardrobe
from .signs import Signs
from .stalls import Stalls
from .truce import Truces
from .voice import Voice
from .works import Works
from .workshop import Workshop
from .world import MAX_AMOUNT, Rules, World, need

# Une lettre par argument : s texte, i entier, b booléen, o texte ou rien, n entier ou rien, l liste.
# Les lettres après « / » sont facultatives.
COMMANDS = {
    "animal.tame": ("herd", "tame", "ss"), "animal.name": ("herd", "rename", "ss"), "animal.care": ("herd", "care", "s"),
    "animal.feed": ("herd", "feed", "ss"), "animal.collect": ("herd", "collect", "s"), "animal.move": ("herd", "stable", "so"),
    "animal.evolve": ("herd", "evolve", "ss"), "animal.revert": ("herd", "revert", "s"), "animal.equip": ("herd", "equip", "ss"),
    "animal.unequip": ("herd", "unequip", "ss"), "animal.breed": ("herd", "breed", "ss/bn"), "animal.birth": ("herd", "birth", "s"),
    "animal.stud": ("herd", "offer_stud", "sn"), "animal.release": ("herd", "release", "s"), "pen.object": ("herd", "place_object", "ss"),
    "estate.buy": ("estates", "buy", "s/n"), "estate.upgrade": ("estates", "upgrade", "s/n"), "estate.room": ("estates", "add_room", "ss/n"),
    "estate.sell": ("estates", "sell", "s"), "estate.style": ("estates", "style", "ssss"), "estate.furnish": ("estates", "furnish", "ssl/l"),
    "estate.access": ("estates", "set_access", "ss"), "estate.friend": ("estates", "set_friend", "ssb"),
    "home.show": ("keepsakes", "show", "ssl"), "home.name": ("keepsakes", "rename", "so"), "home.sign": ("keepsakes", "sign", "ss"),
    "home.erase": ("keepsakes", "erase", "ss"), "home.notch": ("keepsakes", "notch", "s"),
    "guild.create": ("guilds", "create", "s"), "guild.invite": ("guilds", "invite", "s"), "guild.accept": ("guilds", "accept", "s"),
    "guild.leave": ("guilds", "leave", ""), "guild.kick": ("guilds", "kick", "s"), "guild.promote": ("guilds", "promote", "ss"),
    "guild.disband": ("guilds", "disband", ""), "guild.deposit_gold": ("guilds", "deposit_gold", "i"), "guild.deposit_item": ("guilds", "deposit_item", "si"),
    "guild.withdraw": ("guilds", "withdraw", "i"), "guild.take": ("guilds", "take", "si"), "guild.exhibit": ("guilds", "exhibit", "l"),
    "guild.ask": ("guilds", "ask", "i"), "guild.sign": ("guilds", "sign", "si"), "guild.refuse": ("guilds", "refuse", "s"),
    "bank.deposit": ("bank", "deposit", "i"), "bank.withdraw": ("bank", "withdraw", "i"), "bank.guard": ("bank", "guard", "b"),
    "bank.send": ("bank", "send", "siis"), "bank.cancel": ("bank", "cancel", "s"),
    "coffer.open": ("bank", "open", "ss/n"), "coffer.put": ("bank", "put", "ssi"), "coffer.take": ("bank", "take", "ssi"),
    "coffer.share": ("bank", "share", "sso"), "coffer.grow": ("bank", "grow", "s/n"), "coffer.close": ("bank", "close", "s"),
    "truce.damage": ("truces", "set_damage", "sb"), "meal.eat": ("kitchen", "eat", "s"),
    "belt.pick": ("belt", "pick", "so"), "belt.use": ("belt", "use", "s"), "belt.arrive": ("belt", "arrive", ""),
    "market.sell_item": ("market", "sell_item", "sii"), "market.sell_animal": ("market", "sell_animal", "si"), "market.cancel": ("market", "cancel", "s"),
    "market.buy": ("market", "buy", "si/i"), "market.buyback": ("market", "buyback", "si/n"),
    "market.shop": ("market", "shop", "si/n"),
    "barter.invite": ("barter", "invite", "s"), "barter.accept": ("barter", "accept", "s"), "barter.offer": ("barter", "offer", "li"),
    "barter.agree": ("barter", "agree", "i"), "barter.leave": ("barter", "leave", ""),
    "barter.refuse": ("barter", "refuse", "s"), "barter.withdraw": ("barter", "withdraw", ""),
    "barter.post": ("barter", "post", "sisi"), "barter.take": ("barter", "take", "s/i"), "barter.cancel": ("barter", "cancel", "s"),
    "craft.make": ("workshop", "craft", "si"), "animal.dress": ("herd", "dress", "ss"), "animal.undress": ("herd", "undress", "s"),
    "dungeon.ready": ("expeditions", "ready", "s/s"), "dungeon.unready": ("expeditions", "unready", ""), "dungeon.enter": ("expeditions", "enter", "sb/s"), "dungeon.leave": ("expeditions", "leave", ""),
    "fall.reach": ("falls", "reach", "s"), "fall.untie": ("falls", "untie", "s"),
    "flare.fire": ("flares", "fire", "ss"), "flare.welcome": ("flares", "welcome", "s"), "flare.douse": ("flares", "douse", ""),
    "flare.answer": ("flares", "answer", "s"), "flare.hush": ("flares", "hush", ""), "flare.come": ("flares", "come", ""),
    "forge.temper": ("forge", "temper", "si"), "forge.undo": ("forge", "undo", "si"),
    "work.start": ("careful", "start", "si"), "work.play": ("careful", "play", "s"), "work.finish": ("careful", "finish", ""),
    "stall.swap": ("stalls", "swap", "si"), "stall.gift": ("stalls", "gift", "s"), "lost.try": ("lost", "attempt", "sl"), "lost.learn": ("lost", "learn", "si"),
    "order.seek": ("orders", "seek", "sii/o"), "order.make": ("orders", "make", "sii/o"), "order.fill": ("orders", "fill", "sii/i"),
    "order.take": ("orders", "take", "s/i"), "order.cancel": ("orders", "cancel", "s/i"),
    "tide.reach": ("tides", "reach", "s"), "tide.gather": ("tides", "gather", ""), "tide.row": ("tides", "row", ""), "tide.haul": ("tides", "haul", ""),
    "works.give": ("works", "give", "si"), "gear.repair": ("hunt", "repair", ""),
    "feast.fit": ("feast", "fit", "s"), "feast.light": ("feast", "light", "i"),
    "trail.claim": ("trails", "claim", "s"),
    "voice.set": ("voice", "set_voice", "bb"), "voice.mute": ("voice", "set_mute", "sb"), "voice.block": ("voice", "set_block", "sb"),
    "voice.talk": ("voice", "talk", "s"), "voice.hush": ("voice", "hush", ""), "voice.report": ("voice", "report", "s"),
    "outfit.wear": ("outfits", "wear", "ss"), "outfit.remove": ("outfits", "remove", ""), "outfit.open": ("outfits", "open", "s"),
    "outfit.sew": ("outfits", "sew", "si"), "outfit.mend": ("outfits", "mend", "si"), "outfit.tier": ("evolution", "wear_tier", "s"),
    "title.wear": ("evolution", "wear_title", "o"), "look.show": ("evolution", "show", "sb"),
}
CHECKS = {
    "s": lambda v: type(v) is str and 0 < len(v) <= 80, "i": lambda v: type(v) is int and abs(v) <= MAX_AMOUNT, "b": lambda v: type(v) is bool,
    "o": lambda v: v is None or CHECKS["s"](v), "n": lambda v: v is None or CHECKS["i"](v),
    # Une liste contient des textes ou des lignes courtes de textes et de nombres : rien de plus profond, rien de démesuré.
    "l": lambda v: type(v) in (list, tuple) and len(v) <= 200 and all(
        CHECKS["s"](x) or type(x) in (list, tuple) and len(x) <= 8 and all(CHECKS["s"](y) or CHECKS["i"](y) or type(y) is float for y in x) for x in v),
}

shared_reference = lru_cache(maxsize=1)(Reference.load)        # lecture seule, partagée


class Game:
    def __init__(self, rules=None, seed=None, secret=None, ref=None):
        """`secret` vient du coffre du serveur. Sans lui, un secret aléatoire est tiré.

        `seed` rend une partie rejouable à l'identique : pour les tests et les simulations, jamais pour un vrai serveur.
        Sans graine, deux parties ouvertes avec le même secret ne tirent pas les mêmes nombres."""
        secret = secret or (token_bytes(32) if seed is None else sha256(b"partie rejouable|%d" % seed).digest())
        need(type(secret) is bytes and len(secret) >= 32, "Secret de serveur trop court")
        self.world = World(rules or Rules.load(), Dice(secret, "server|" + token_bytes(16).hex() if seed is None else "replay|%d" % seed))
        self.guilds = Guilds(self.world)
        self.herd = Herd(self.world, self.guilds)
        self.truces = Truces(self.world, self.guilds)
        self.cities = Cities(self.world, self.truces)
        self.estates = Estates(self.world, self.guilds, self.herd, self.cities)
        self.kitchen = Kitchen(self.world, self.truces)
        self.market = Market(self.world, self.guilds, self.herd, self.cities)
        self.workshop = Workshop(self.world)
        self.works = Works(self.world)
        self.feast = Feast(self.world)
        ref = ref or shared_reference()
        starters = {i for c in ref.classes for i in ref.starter_gear(c).values()}
        self.forge = Forge(self.world, self.cities, self.truces, self.workshop, starters)
        self.careful = Careful(self.world, self.workshop, self.cities, self.estates, self.forge)
        self.stalls = Stalls(self.world, self.cities, secret)
        self.lost = Lost(self.world, self.cities, self.workshop, secret)
        self.signs = Signs(self.world, self.workshop, self.careful)
        self.orders = Orders(self.world, self.cities, self.market, self.workshop, self.signs)
        self.careful.more = self.signs.works
        self.forge.fee_pct = self.stalls.fee_pct
        self.expeditions = Expeditions(self.world, self.truces, ref)
        self.belt = self.expeditions.belt = Belt(self.world, self.truces, ref.combat)
        self.belt.busy = lambda who: who in self.expeditions.inside
        self.truces.moved = self._crossed
        self.hunt = self.expeditions.hunt = Hunt(self.world, self.expeditions.ledger)
        self.missions = Missions(self.world, self.hunt)
        self.falls = self.expeditions.falls = Falls(self.world, self.truces, self.belt)
        self.falls.kept = {i for i in self.world.rules.items if temper.split(i)[0] in starters}      # trempée ou non, elle reste
        self.falls.wear, self.falls.room = self.hunt.fell, self.expeditions.room
        self.flares = self.expeditions.flares = Flares(self.world, self.truces, self.expeditions, self.belt)
        self.market.welcome = self.hunt.welcome
        self.tides = Tides(self.world, self.truces, secret)
        self.wardrobe = Wardrobe(self.world, self.herd)
        self.trails = Trails(self.world, self.herd, secret)
        self.voice = Voice(self.world, self.truces)
        self.keepsakes = Keepsakes(self.world, self.estates, self.expeditions, self.trails)
        self.bank = Bank(self.world, self.guilds, self.cities)
        self.evolution = Evolution(self.world, self.truces, self.guilds, self.expeditions.ref)
        self.outfits = Outfits(self.world, self.truces, self.cities, self.evolution)
        self.world.fact, self.evolution.heard, self.evolution.dressed = self.evolution.fact, self.outfits.heard, self.outfits.seen
        self.expeditions.ended, self.hunt.beaten = self.evolution.run, self.evolution.creature
        self.market.bank, self.bank.market = self.bank, self.market
        self.barter = self.bank.barter = Barter(self.world, self.cities, self.market)
        self.expeditions.entering = self.barter.crossed
        self.falls.outfits = self.outfits
        self.falls.worth = self.barter.worth
        self.falls.gift = lambda a, b, worth: self.barter._gift(a, b, worth, 0)
        # Un seul branchement donne le compte d'un personnage : celui des pistes. Tout ce qui se limite par personne passe par lui.
        account = lambda who: self.trails.account(who)
        for part in (self.tides, self.works, self.voice, self.flares, self.forge, self.careful, self.stalls, self.lost, self.signs, self.orders, self.keepsakes, self.evolution):
            part.account = account
        self.bank.account_of = self.expeditions.firsts.account = account
        self.expeditions.firsts.guild_of = self.guilds.of.get
        self.bank.elsewhere = self.orders.gold_of
        self.tides.busy = self.cities.busy = lambda who: who in self.expeditions.inside
        self.bank.blocked = self.barter.blocked = self.flares.blocked = self.orders.blocked = self.estates.blocked = lambda a, b: a in self.voice.blocked.get(b, ()) or b in self.voice.blocked.get(a, ())

    def _crossed(self, who, zone_id):
        self.expeditions.moved(who, zone_id)
        self.belt.crossed(who, zone_id)
        self.barter.crossed(who)
        self.falls.stirred(who)
        self.flares.crossed(who, zone_id)
        self.keepsakes.crossed(who, zone_id)

    def absent(self, who):
        """Déconnexion. Rend les heures pendant lesquelles le personnage doit rester dans le monde."""
        self.barter.crossed(who)
        self.falls.stirred(who)
        self.flares.gone(who)
        return self.falls.lingers(who)

    def hourly(self):
        """Tout ce que le serveur range chaque heure, ou plus souvent."""
        self.expeditions.firsts.dry()
        self.barter.sweep()
        self.falls.sweep()
        self.flares.sweep()
        self.evolution.turn()

    def prepare(self, who, stats):
        """Statistiques de Reference.character avec le repas et la garde du moment. À appeler une fois, à l'entrée du combat."""
        return self.belt.prepare(who, self.kitchen.prepare(who, stats))

    def do(self, key, actor, command, *args):
        """Demande d'un client : forme vérifiée, puis exécution atomique et unique.

        La clé s'écrit « jour:suite ». Sans date, elle resterait en mémoire pour toujours."""
        need(type(key) is str and World.day_of(key) is not None, "Clé de demande sans date")
        need(type(command) is str and command in COMMANDS, "Action inconnue")
        part, method, form = COMMANDS[command]
        required = form.partition("/")[0]
        letters = form.replace("/", "")
        need(len(required) <= len(args) <= len(letters) and all(CHECKS[c](v) for c, v in zip(letters, args)), "Demande mal formée")
        return self.world.run(key, actor, getattr(getattr(self, part), method), *args)
