"""Porte d'entrée : la seule liste d'actions qu'un client peut demander.

Tout le reste (récompenses, voyages, victoires, zones, groupes, niveaux) est
constaté par le serveur et n'a pas de commande ici.
"""
from .guild import Guilds
from .herd import Herd
from .housing import Estates
from .kitchen import Kitchen
from .market import Market
from .truce import Truces
from .world import Rules, World, need

# Une lettre par argument : s texte, i entier, b booléen, o texte ou rien, n entier ou rien, l liste.
# Les lettres après « / » sont facultatives.
COMMANDS = {
    "animal.tame": ("herd", "tame", "ss"), "animal.name": ("herd", "rename", "ss"), "animal.care": ("herd", "care", "s"),
    "animal.feed": ("herd", "feed", "ss"), "animal.collect": ("herd", "collect", "s"), "animal.move": ("herd", "stable", "so"),
    "animal.evolve": ("herd", "evolve", "ss"), "animal.revert": ("herd", "revert", "s"), "animal.equip": ("herd", "equip", "ss"),
    "animal.unequip": ("herd", "unequip", "ss"), "animal.breed": ("herd", "breed", "ss/bn"), "animal.birth": ("herd", "birth", "s"),
    "animal.stud": ("herd", "offer_stud", "sn"), "animal.release": ("herd", "release", "s"), "pen.object": ("herd", "place_object", "ss"),
    "estate.buy": ("estates", "buy", "s"), "estate.upgrade": ("estates", "upgrade", "s"), "estate.room": ("estates", "add_room", "ss"),
    "estate.sell": ("estates", "sell", "s"), "estate.style": ("estates", "style", "ssss"), "estate.furnish": ("estates", "furnish", "ssl"),
    "estate.access": ("estates", "set_access", "ss"), "estate.friend": ("estates", "set_friend", "ssb"),
    "guild.create": ("guilds", "create", "s"), "guild.invite": ("guilds", "invite", "s"), "guild.accept": ("guilds", "accept", "s"),
    "guild.leave": ("guilds", "leave", ""), "guild.kick": ("guilds", "kick", "s"), "guild.promote": ("guilds", "promote", "ss"),
    "guild.disband": ("guilds", "disband", ""), "guild.deposit_gold": ("guilds", "deposit_gold", "i"), "guild.deposit_item": ("guilds", "deposit_item", "si"),
    "guild.withdraw": ("guilds", "withdraw", "i"), "guild.take": ("guilds", "take", "si"), "guild.exhibit": ("guilds", "exhibit", "l"),
    "truce.damage": ("truces", "set_damage", "sb"), "meal.eat": ("kitchen", "eat", "s"),
    "market.sell_item": ("market", "sell_item", "sii"), "market.sell_animal": ("market", "sell_animal", "si"), "market.cancel": ("market", "cancel", "s"),
    "market.buy": ("market", "buy", "si"), "market.buyback": ("market", "buyback", "si"),
}
CHECKS = {
    "s": lambda v: type(v) is str and 0 < len(v) <= 80, "i": lambda v: type(v) is int, "b": lambda v: type(v) is bool,
    "o": lambda v: v is None or CHECKS["s"](v), "n": lambda v: v is None or type(v) is int,
    "l": lambda v: type(v) in (list, tuple) and len(v) <= 200 and all(CHECKS["s"](x) or type(x) in (list, tuple) for x in v),
}


class Game:
    def __init__(self, rules=None, seed=1):
        self.world = World(rules or Rules.load(), seed)
        self.guilds = Guilds(self.world)
        self.herd = Herd(self.world, self.guilds)
        self.estates = Estates(self.world, self.guilds, self.herd)
        self.truces = Truces(self.world, self.guilds)
        self.kitchen = Kitchen(self.world, self.truces)
        self.market = Market(self.world, self.guilds, self.herd)

    def do(self, key, actor, command, *args):
        """Demande d'un client : forme vérifiée, puis exécution atomique et unique."""
        need(type(command) is str and command in COMMANDS, "Action inconnue")
        part, method, form = COMMANDS[command]
        required = form.partition("/")[0]
        letters = form.replace("/", "")
        need(len(required) <= len(args) <= len(letters) and all(CHECKS[c](v) for c, v in zip(letters, args)), "Demande mal formée")
        return self.world.run(key, actor, getattr(getattr(self, part), method), *args)
