"""La maison se souvient : trophées exposés, livre d'or, encoches et façade qui pousse.

Une preuve est un texte « sorte:référence » qui se déduit de ce que le serveur a
déjà constaté : aucune commande n'en crée, elle ne se vend pas, ne se perd pas à
la mort et ne rend pas plus fort. Ce que la maison garde vit dans `Estate` : la
vendre l'efface, jamais les preuves. Ici, seules les premières fois sont notées.
"""
from .guild import clean_name
from .world import need

CLOSED = "Cette porte est fermée"          # une seule réponse : rien ne dit si la maison existe, ni pourquoi elle refuse


def fits(holds, size):
    """Une petite place refuse un grand souvenir ; une grande prend les deux ; une carte ne prend que la carte."""
    return holds == size or (holds, size) == ("large", "small")


def carry(old, new, rows):
    """Lignes exposées d'une pièce après un nouvel aménagement. Fonction pure, à reproduire telle quelle à l'écran.

    `old` et `new` sont des aménagements normalisés, `rows` des lignes dont la première case est la place. D'abord, un meuble
    retrouvé exactement en place garde ce qu'il porte, même rien. Puis, type par type, le premier meuble restant reprend la charge
    du premier ancien non retrouvé, le deuxième celle du deuxième, et ainsi de suite, meubles vides compris. S'il reste moins de
    meubles que d'anciens, les anciens vides s'effacent d'abord, à partir du premier, puis les derniers chargés : leur charge est
    rangée. L'ordre des lignes ne change pas."""
    free, seat = list(range(len(new))), {}
    for i, piece in enumerate(old):
        j = next((j for j in free if new[j] == piece), None)
        if j is not None:
            seat[i] = j
            free.remove(j)
    loaded = {row[0] for row in rows}
    for item_id in {new[j][0] for j in free}:
        here = [j for j in free if new[j][0] == item_id]
        left = [i for i, piece in enumerate(old) if piece[0] == item_id and i not in seat]
        for i in [i for i in left if i not in loaded][:max(0, len(left) - len(here))]:
            left.remove(i)
        seat.update(zip(left, here))
    return tuple((seat.get(row[0], row[0]), *row[1:]) for row in rows if type(row[0]) is str or row[0] in seat)


class Keepsakes:
    def __init__(self, world, estates, expeditions, trails):
        self.w, self.estates, self.guilds, self.herd = world, estates, estates.guilds, estates.herd
        self.expeditions, self.trails, self.r = expeditions, trails, world.rules.raw["keepsakes"]
        rules = world.rules
        self.tables = {"dungeon": expeditions.ref.dungeons, "boss": rules.creatures, "unique": rules.uniques, "trail": rules.uniques, "family": rules.families, "zone": rules.zones}
        self.kinds = {k["id"]: k for k in self.r["kinds"]}
        self.fixed = {f["id"]: f for f in self.r["fixture_kinds"]}
        self.signs = {s["id"] for s in self.r["guestbook"]["signs"]}
        self.account = lambda who: who             # posé par Game : personnage -> compte
        self.noted = {}                            # personnage -> {preuve: heure de la première fois}, borné par les données
        estates.keepsakes, self.herd.gained = self, self.gained

    # -- preuves ----------------------------------------------------------------
    def _note(self, who, proof):
        mine = self.noted.get(who, {})
        if who.startswith("c:") and proof not in mine:
            self.w.assign(self.noted, who, {**mine, proof: self.w.now})

    def crossed(self, who, zone_id):
        """Appelé à chaque changement de zone : seule la première entrée compte."""
        self._note(who, "zone:" + zone_id)

    def gained(self, who, family):
        """Appelé par l'élevage et le marché quand un animal entre chez quelqu'un. Une guilde n'a pas de souvenirs d'élevage."""
        self._note(who, "family:" + family)

    def won(self, party, boss):
        """Appelé à chaque victoire de guilde : le relevé ne garde que le premier groupe, alors que chaque personne présente a la sienne."""
        for who in party:
            self._note(who, "boss:" + boss)

    def _known(self, proof):
        kind, _, ref = proof.partition(":")
        return kind in self.kinds and ref in self.tables[kind]

    def facts(self, who):
        """Ce que le serveur a constaté pour cette personne : preuve -> heure du jeu, ou None s'il n'a pas gardé l'heure.

        Ne regarde que ce qui est à elle : le coût ne dépend ni du nombre de guildes, ni du nombre de personnes."""
        found = {"dungeon:" + d: None for d in self.expeditions.cleared.get(who, ())}            # jamais le mode récit
        found.update(("trail:" + uid, None) for uid, people in self.trails.entrants.items() if people.get(self.account(who)) == who)
        found.update(("unique:" + a.unique, None) for a in self.herd.of(who) if a.unique)
        found.update(self.noted.get(who, {}))
        return {proof: at for proof, at in found.items() if self._known(proof)}

    def proofs(self, who):
        """Tout ce que cette personne peut exposer, toujours dans le même ordre."""
        return sorted(self.facts(who))

    def label(self, proof):
        """Nom, sorte et taille d'une preuve, pour l'écran."""
        if proof == self.r["map_proof"]:
            return {"name": self.fixed["map"]["name"], "kind": "map", "size": "map"}
        kind, _, ref = proof.partition(":")
        return {"name": self.tables[kind][ref]["name"], "kind": kind, "size": self.kinds[kind]["size"]}

    # -- droits -----------------------------------------------------------------
    def _home(self, actor, eid, permission):
        e = self.estates.mine(actor, eid, permission)
        need(e.rooms, "Un enclos ne garde pas de souvenirs")
        return e

    def _visit(self, who, eid):
        e = self.estates.owned.get(eid)
        need(e is not None and e.rooms and self.estates.can_enter(who, eid), CLOSED)
        return e

    def at_home(self, who, e):
        return self.estates.may(who, e, "enter")

    def _ours(self, who, e):
        """Chez soi, avec ce personnage ou un autre du même compte."""
        people = self.guilds.guilds[e.owner[2:]].ranks if e.owner.startswith("g:") else (e.owner,)
        return any(self.account(p) == self.account(who) and self.at_home(p, e) for p in people)

    # -- exposer ----------------------------------------------------------------
    def places(self, e, room_id):
        """Où l'on peut exposer dans cette pièce : place -> (ce qu'elle tient, nombre)."""
        fixed = self.r["fixtures"].get(e.offer, {}).get(room_id, {})
        out = {f: (self.fixed[f]["holds"], n) for f, n in fixed.items() if self.fixed[f]["holds"] != "notches"}
        for i, (item_id, *_) in enumerate(e.rooms[room_id]["layout"]):
            if item_id in self.r["supports"]:
                row = self.r["supports"][item_id]
                out[i] = (row["holds"], row["places"])
        return out

    def _source(self, actor, e):
        """Ce que cette personne peut accrocher ici : preuve -> (qui la prête, heure). Chez une guilde, les victoires sont celles de la guilde."""
        mine = {**self.facts(actor), self.r["map_proof"]: None}
        if not e.owner.startswith("g:"):
            return {proof: (None, at) for proof, at in mine.items()}
        won = {"boss:" + boss: (None, row.get("first")) for boss, row in self.guilds.guilds[e.owner[2:]].victories.items() if self._known("boss:" + boss)}
        return {**{proof: (actor, at) for proof, at in mine.items() if not proof.startswith("boss:")}, **won}

    def show(self, actor, eid, room_id, rows):
        """Remplace tout ce qu'une pièce expose, ligne par ligne : [place, rang, preuve]. Accepté en entier, ou refusé avec la raison.

        Un souvenir déjà au mur de cette pièce y reste au nom de la personne qui l'a prêté, même si une autre range."""
        e = self._home(actor, eid, "decorate")
        need(room_id in e.rooms, "Cette pièce n’est pas construite")
        places, asked = self.places(e, room_id), {}
        for row in rows:                           # la forme et la place d'abord : une ligne illisible ne coûte rien
            need(type(row) in (list, tuple) and len(row) == 3 and type(row[0]) in (str, int) and type(row[1]) is int and type(row[2]) is str, "Exposition illisible")
            place, rank, proof = row
            need(place in places and 0 <= rank < places[place][1], "Rien ne peut être posé à cet endroit")
            need((place, rank) not in asked, "Deux souvenirs à la même place")
            asked[place, rank] = proof
        source = self._source(actor, e) if asked else {}
        source.update((row[2], row[3:]) for row in e.shown.get(room_id, ()))
        seen, out = {row[2] for room, kept in e.shown.items() if room != room_id for row in kept}, []
        for (place, rank), proof in asked.items():
            need(proof in source, "Ce souvenir n’est pas à toi")
            need(proof not in seen, "Ce souvenir est déjà exposé dans la maison")
            need(fits(places[place][0], self.label(proof)["size"]), "Ce souvenir ne tient pas ici")
            seen.add(proof)
            out.append((place, rank, proof, *source[proof]))
        if out:
            self._first(e, "shown", out[0][3], out[0][2])
        self._hang(e, room_id, tuple(out))

    @staticmethod
    def _hang(e, room_id, rows):
        e.shown = {**{room: kept for room, kept in e.shown.items() if room != room_id}, **({room_id: rows} if rows else {})}

    def refurnished(self, e, room_id, new):
        """Appelé par l'aménagement, juste avant qu'il ne remplace l'ancien."""
        self._hang(e, room_id, carry(e.rooms[room_id]["layout"], new, e.shown.get(room_id, ())))

    def _take_down(self, e, who):
        for room, rows in e.shown.items():
            self._hang(e, room, tuple(row for row in rows if row[3] != who))

    def sent_away(self, g, who):
        """Une personne quitte sa guilde : ce qu'elle y avait accroché part avec elle. Ses encoches et sa signature restent, elle peut les effacer."""
        for e in self.estates.owned.values():
            if e.owner == g.holder:
                self.w.touch(e)
                self._take_down(e, who)
                e.journal = tuple(m for m in e.journal if (m[0], m[2]) != ("shown", who))

    # -- s'attacher ---------------------------------------------------------------
    def rename(self, actor, eid, name):
        """Nom de la maison, ou None pour l'effacer. Deux maisons peuvent porter le même."""
        self._home(actor, eid, "build").name = None if name is None else clean_name(name)

    def sign(self, actor, eid, sign):
        """Livre d'or : un signe par personne, choisi dans une liste. Signer à nouveau remplace.

        Un autre personnage du même compte est refusé, jamais remplacé : sinon, tout le monde lirait qui est derrière."""
        need(sign in self.signs, "Signe inconnu")
        e = self._visit(actor, eid)
        need(not self._ours(actor, e), "C’est chez toi : laisse cette page à tes visiteurs")
        need(all(row[0] == actor or self.account(row[0]) != self.account(actor) for row in e.book), "Un autre de tes personnages a déjà signé ici")
        self.w.touch(e)
        self._first(e, "signed", actor, sign)
        e.book = (*(row for row in e.book if row[0] != actor), (actor, sign, self.w.now))[-self.r["guestbook"]["max"]:]

    def notch(self, actor, eid):
        """Grave son niveau dans le montant de la porte. Rend le niveau gravé."""
        e, r = self._visit(actor, eid), self.r["notches"]
        need(self.at_home(actor, e) or actor in e.friends, "Ici, seuls les gens de la maison et leurs amis gravent leur niveau")
        level, mine = self.w.levels.get(actor, 1), [row for row in e.notches if row[0] == actor]
        need(all(row[1] != level for row in mine), "Ton niveau est déjà gravé ici")
        rows = e.notches if len(mine) < r["per_person"] else tuple(row for row in e.notches if row != mine[-1])
        need(len(rows) < r["per_home"], "Il n’y a plus de place sur le montant")
        self.w.touch(e)
        e.notches = (*rows, (actor, level, self.w.now))
        if level % r["round_every"] == 0:
            self._remember(e, "notch", actor, level)
        return level

    def erase(self, actor, eid, who):
        """Retire tout ce qui nomme quelqu'un : signature, encoches, lignes du journal et souvenirs prêtés. Chacun peut effacer son nom, même si la porte s'est refermée."""
        need(who.startswith("c:"), "Personnage inconnu")
        e = self.estates.owned.get(eid) if actor == who else self._home(actor, eid, "build")
        need(e is not None and any(who in row for row in (*e.book, *e.notches, *e.journal, *(row for rows in e.shown.values() for row in rows))), "Il n’y a rien à effacer ici")
        self.w.touch(e)
        e.book, e.notches = (tuple(row for row in rows if row[0] != who) for rows in (e.book, e.notches))
        e.journal = tuple(m for m in e.journal if m[2] != who)
        self._take_down(e, who)

    def built(self, e, room_id):
        """Appelé quand une pièce vient d'être bâtie."""
        self._remember(e, "room", None, room_id)

    def _first(self, e, kind, who, ref):
        """Une première fois ne se réécrit pas, même effacée. Seule sa sorte est retenue, jamais un nom."""
        if kind not in e.firsts:
            e.firsts += (kind,)
            self._remember(e, kind, who, ref)

    def _remember(self, e, kind, who, ref):
        """Page pleine : la plus vieille encoche cède sa ligne, et le premier soir reste."""
        rows = (*e.journal, (kind, self.w.now, who, ref))
        gone = next((i for i, m in enumerate(rows) if m[0] == "notch"), 0) if len(rows) > self.r["journal"]["max"] else len(rows)
        e.journal = rows[:gone] + rows[gone + 1:]

    # -- lecture ------------------------------------------------------------------
    def _house(self, eid):
        e = self.estates.owned.get(eid)
        need(e is not None and e.rooms, "Maison inconnue")
        return e

    def growth(self, eid):
        """Étage de la plante sur la façade. Les jours comptent, que l'on joue ou non ; une maison visitée prend un étage d'avance."""
        e, r = self._house(eid), self.r["growth"]
        days = (self.w.now - e.at) / 24 + 1e-9
        lively = max(len(e.book), len(e.notches)) >= r["lively_from"]
        return min(len(r["days"]), sum(days >= d for d in r["days"]) + lively) - 1

    def journal(self, eid):
        """Souvenirs de la maison, du plus ancien au plus récent. Le serveur ne les envoie qu'aux personnes de la maison."""
        return [dict(zip(("kind", "at", "who", "ref"), m)) for m in self._house(eid).journal]

    def _chart(self, who):
        """Carte des découvertes : les lieux trouvés et un total par région. Une région jamais touchée n'est pas dite."""
        zones = {proof[5:] for proof in self.noted.get(who, ()) if proof.startswith("zone:") and self._known(proof)}
        return {"zones": sorted(zones), "regions": [{"id": r["id"], "name": r["name"], "found": n, "total": len(r["zone_ids"])} for r in self.r["regions"] if (n := len(zones & set(r["zone_ids"])))]}

    def showcase(self, viewer, eid):
        """Ce que voit une personne qui a le droit d'entrer. Ni or, ni sac, ni souvenir resté rangé.

        Dans une maison de guilde, chacun prête ses souvenirs : qui a bloqué un visiteur ne lui montre plus rien qui porte son nom, sa carte d'abord."""
        e = self._visit(viewer, eid)
        hidden = lambda who: who is not None and not self.at_home(viewer, e) and self.estates.blocked(viewer, who)
        guild = self.guilds.guilds[e.owner[2:]] if e.owner.startswith("g:") else None
        rooms = {room: [{**dict(zip(("place", "rank", "proof", "by", "at"), row)), **self.label(row[2])} for row in e.shown.get(room, ()) if not hidden(row[3])] for room in e.rooms}
        hung = next((row for rows in e.shown.values() for row in rows if row[2] == self.r["map_proof"] and not hidden(row[3])), None)
        return {"id": e.id, "offer": e.offer, "name": e.name, "owner": e.owner, "guild": guild and guild.name, "growth": self.growth(eid), "rooms": rooms,
                "map": hung and self._chart(hung[3] or e.owner), "book": [dict(zip(("who", "sign", "at"), row)) for row in e.book if not hidden(row[0])],
                "notches": [dict(zip(("who", "level", "at"), row)) for row in e.notches if not hidden(row[0])], "journal": self.journal(eid) if self.at_home(viewer, e) else None}
