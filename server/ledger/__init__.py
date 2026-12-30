"""Le grand livre en service : les règles de `tools/estate`, inchangées, derrière un lien avec le Royaume.

Un seul programme tient le marché, la banque, les guildes, les domaines, les animaux et les donjons, parce que tous
touchent le même or : une vente, sa taxe et le reçu réussissent ensemble ou pas du tout. Les séparer demanderait des
transactions entre services, donc des pannes où l'or n'est nulle part.

- `books.py`  le livre : ce que l'on fait de chaque message du Royaume, sans réseau ni horloge
- `town.py`   ce que toute la ville partage : compteurs, bulletins et votes clos
- `views.py`  ce qu'un joueur a le droit de lire
- `link.py`   le fil : WebSocket, preuve de clé, reprise
"""
