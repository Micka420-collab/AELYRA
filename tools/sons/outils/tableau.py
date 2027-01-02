"""Tableau de mesures des candidats d'un ou plusieurs besoins.

Usage : python -I tableau.py <besoin,besoin> <manifeste.json>...
"""
import concurrent.futures as cf, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from mesurer import lire, mesure
def un(a):
    m, d = a
    return m, mesure(lire(m['local'], 0, 420))
if __name__ == '__main__':
    besoins = sys.argv[1].split(',')
    L = [m for r in sys.argv[2:] for m in json.load(open(r)) if m['besoin'] in besoins]
    with cf.ProcessPoolExecutor(4) as ex:
        for m, r in ex.map(un, [(m, 0) for m in L]):
            print(f"{m['besoin'][:9]:<9} {m['objet']:<20} rms {r['rms']:5.0f} crête {r['crete']:5.1f} var {r['variation']:4.1f} pics {r['pics']:4.0f} centre {r['centre']:5.0f} plafond {r['plafond']/1000:4.1f}k cor {r['correlation']:5.2f} | <80 {r['inf80']:4.0f} 80-250 {r['80-250']:4.0f} 250-2k {r['250-2k']:4.0f} 2-8k {r['2k-8k']:4.0f} 8-16k {r['8k-16k']:4.0f} | {m['titre'][-42:]}")
