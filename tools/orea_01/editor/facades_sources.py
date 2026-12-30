"""Trois surfaces complémentaires, à préparer avec Python et Pillow dans le cache d'Oréa."""
from pathlib import Path
import sys,json
import polyhaven_quai as ph

SOURCES={'rustic_stone_wall_02':'Moellon','clay_plaster':'Chaux','weathered_brown_planks':'Lattes'}
def prepare(cache):
    folder='Textures & Materials'
    ph.CHOIX.update({k:(v,folder) for k,v in SOURCES.items()})
    rows=[ph.prepare(cache,k) for k in SOURCES]
    dest=cache/'Licenses & Credits'
    dest.mkdir(exist_ok=True,parents=True)
    ph.record(dest/'sources-facades.json',json.dumps(rows,indent=2).encode())
    print('Octets contrôlés',sum(i['bytes'] for a in rows for i in a['files']))
if __name__=='__main__':prepare(Path(sys.argv[1]).resolve())
