"""Garde-robe : ce que le serveur de jeu fait des apparences achetées.

Il ne reçoit de la boutique qu'une liste d'identifiants : ni commande, ni prix, ni
carte, ni âge. Une pièce retirée de cette liste cesse d'être montrée aussitôt.

Une apparence est notée pour une classe d'arme, jamais sur l'arme elle-même : quand
une arme tombe à la mort ou passe à un autre, son apparence n'y est pas.
"""
from .catalog import need


class Wardrobe:
    def __init__(self, catalog, looks):
        self.catalog, self.looks = catalog, looks      # looks(compte) -> identifiants possédés
        self.playing = {}                              # compte -> personnage en jeu
        self.owner, self.class_of = {}, {}             # personnage -> compte, personnage -> classe du moment
        self.fighting = set()
        self.worn = {}                                 # personnage -> emplacement -> pièce
        self.base = set()                              # comptes qui préfèrent voir les apparences de base

    # -- faits du serveur de jeu ---------------------------------------------------
    def enter(self, account, character, class_id, fighting=False):
        """Personnage en jeu, sa classe et s'il se bat. Rappelé à chaque changement ; jamais demandé par un client."""
        self.playing[account], self.owner[character], self.class_of[character] = character, account, class_id
        (self.fighting.add if fighting else self.fighting.discard)(character)

    def calm(self, account):
        """Personnage en jeu, s'il ne se bat pas. Changer d'apparence, en vendre ou en acheter une attend la fin du combat."""
        character = self.playing.get(account)
        need(character, "Entre d’abord en jeu avec un personnage")
        need(character not in self.fighting, "Pas pendant un combat")
        return character

    def slot(self, product_id):
        """Un emplacement par classe pour les armes, un par moment pour les effets."""
        p = self.catalog.products[product_id]
        return ":".join(filter(None, (p["kind"], p.get("class"), p.get("moment"))))

    # -- demandes du joueur ----------------------------------------------------------
    def wear(self, account, product_id):
        character = self.calm(account)
        need(product_id in self.looks(account), "Cette pièce n’est pas à toi")
        p = self.catalog.products[product_id]
        need(p["kind"] != "house", "Cet objet se pose dans la maison, il ne se porte pas")
        need(p.get("class") in (None, self.class_of[character]), "Cette apparence va à une autre arme que la tienne")
        self.worn.setdefault(character, {})[self.slot(product_id)] = product_id
        return self.shown(character)

    def remove(self, account, product_id):
        character = self.calm(account)
        need(product_id in self.shown(character).values(), "Tu ne portes pas cette pièce")
        del self.worn[character][self.slot(product_id)]
        return self.shown(character)

    def base_looks(self, account, on):
        """Ne plus voir les apparences achetées, chez soi comme chez les autres."""
        (self.base.add if on else self.base.discard)(account)
        return {"base_looks": on}

    # -- affichage --------------------------------------------------------------------
    def shown(self, character):
        """Pièces à montrer sur ce personnage : encore possédées, et faites pour l'arme qu'il tient."""
        mine, class_id = self.looks(self.owner.get(character)), self.class_of.get(character)
        return {slot: p for slot, p in self.worn.get(character, {}).items() if p in mine and self.catalog.products[p].get("class") in (None, class_id)}

    def seen(self, viewer, character):
        """Ce qu'un joueur voit en regardant ce personnage. L'origine est toujours dite."""
        if viewer in self.base:
            return []
        return [{"slot": slot, "look": p, "name": self.catalog.products[p]["name"], "origin": self.catalog.labels["origin"]} for slot, p in sorted(self.shown(character).items())]

    def effect(self, viewer, character, moment):
        """Effet que ce joueur voit à ce moment, ou rien. Qui se bat n'en montre pas, et n'en voit pas : un passant ne peut pas gêner un combat."""
        busy = character in self.fighting or self.playing.get(viewer) in self.fighting
        return None if busy or viewer in self.base else self.shown(character).get("effect:" + moment)
